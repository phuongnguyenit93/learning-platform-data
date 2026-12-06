# Understanding Why You Cannot Arbitrarily Scale Containers Sharing a Data Directory

## The Problem: Does Adding Replicas Make Nexus More Available?

Suppose a team runs Sonatype Nexus Repository in Kubernetes. As artifact downloads and pushes increase, the team scales `replicas` from `1` to `3` while mounting the same Persistent Volume Claim at `/nexus-data` across all three pods. This approach looks intuitive: more containers will handle more requests, and the shared volume lets all of them see the same artifact repository.

For Nexus Repository, that reasoning overlooks how the application manages state. Each container runs a separate Nexus process. The Nexus data directory contains several distinct types of state, including the metadata database, configuration, caches, temporary files, logs, and potentially the default blob store. Letting multiple processes share this entire directory does not turn them into a cluster capable of coordinating data writes. The processes can contend over files, locks, and background operations; consequences include startup failures, degraded performance, inconsistent metadata, or data loss.

The key takeaway is that **a storage system's ability to support shared mounts does not equate to safe concurrent writes by multiple application processes**. To run multiple Nexus nodes, you must use a Nexus-supported HA architecture with a clear boundary between per-node local data and shared data services.

## What Does the Nexus Data Directory Contain?

`$data-dir` is where Nexus stores state that must persist across restarts and upgrades. In a typical installation, this directory can contain:

| Component | Role | Why it matters when running multiple nodes |
|---|---|---|
| `db/` | Embedded H2 database storing metadata such as repository configs, users, roles, and internal information. This directory is unused when external PostgreSQL is configured. | The embedded database is bound to the Nexus process; DB files cannot be treated as a clustered database for arbitrary concurrent writes from multiple JVMs. |
| `blobs/` | Default filesystem-based blob store when repositories are configured with relative paths. Holds artifact content and related data. | Artifacts can live on shared storage in an HA architecture, but the blob store must be configured in a supported way; that does not mean sharing the entire `$data-dir`. |
| `etc/` | Runtime configuration and instance customizations. | Each node needs consistent configuration, yet config files and local state still belong to the node's lifecycle. |
| `cache/`, `tmp/`, `log/` | Application caches, temporary files, and logs. | This is per-instance operational data; sharing the same directory can scramble state and logs across processes. |

In containers, `/nexus-data` is commonly used as the mount point for the data directory. The path name does not change the nature of the data inside. If multiple containers mount the same volume at `/nexus-data`, they share that entire state structure—not merely artifact files.

## Why Scaling Containers by Sharing the Whole Directory Is Risky

### 1. Metadata Requires a Coordinated Write Mechanism

Nexus stores more than JAR files, npm packages, or Docker layers. The application also manages metadata tracking which repository, version, asset, checksum, and permissions apply to an artifact. When a client uploads, Nexus must update both the blob content and corresponding metadata. When a client searches or downloads, Nexus relies on the link between those two parts.

Under current default configurations, Nexus can use H2 in embedded mode. H2 runs inside the same Java process as Nexus and suits small, standalone workloads. Sonatype explicitly states that H2 does not provide HA; nor is it designed for heavy workloads or high concurrency. Launching additional JVMs and pointing them at the same data directory does not create transaction coordination between nodes.

A filesystem that allows multiple clients to open files only solves access at the filesystem layer. It does not give Nexus a mechanism to arbitrate metadata writes, coordinate background tasks, or guarantee that a blob update and a metadata update are observed consistently across nodes.

### 2. Blob Store and Database Are Two Coupled Parts of State

The blob store holds artifact content; the database stores metadata and configuration enabling Nexus to manage that content. Both parts must describe the exact same logical state. If a write is interrupted or two processes operate without coordination, the system can end up with metadata referencing an incompletely written blob, or a blob existing without matching metadata.

Never manually edit, move, or delete files inside a blob store using filesystem tools. Nexus renames and organizes blob files using internal mechanisms; use Nexus administrative functions and tasks to manage content.

### 3. Background Tasks Also Require Coordination

Nexus performs work such as indexing, component cleanup, blob store compaction, and other maintenance tasks. If multiple independent instances run against one set of files without participating in a supported cluster mechanism, they can contend for resources or process the same state unexpectedly. Scaling up container count in this scenario increases contention points rather than throughput.

### 4. A Shared Volume Does Not Create HA

High Availability (HA) means nodes are designed to coordinate, distribute requests, and continue serving when a node fails. A shared volume is merely a storage component. It does not provide load balancing, a shared database, inter-node coordination, health checks, or failover.

## Comparing Three Deployment Approaches

| Deployment approach | Data state | Outcome |
|---|---|---|
| One Nexus node, one persistent data directory | One process manages the instance's database, configuration, and blob store. | Simple model suitable when HA is not yet needed. CPU, RAM, IOPS, or storage capacity can be scaled as required. |
| Multiple Nexus nodes mounting the same full data directory | Multiple independent processes concurrently access embedded DB, config, caches, logs, temp files, and blob store in the same directory tree. | Not a supported HA topology. Risks contention, errors, and data corruption. Do not deploy this way. |
| Properly configured Nexus HA cluster | Each node has its own local storage area; nodes connect to external PostgreSQL and a shared blob store configured for HA. | Nodes can receive requests via a load balancer and coordinate according to Nexus HA architecture. |

### Kubernetes Anti-Pattern

The condensed example below illustrates the dangerous configuration: every replica of a Deployment mounts the same claim at `/nexus-data`.

~~~yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: nexus
          volumeMounts:
            - name: nexus-data
              mountPath: /nexus-data
      volumes:
        - name: nexus-data
          persistentVolumeClaim:
            claimName: nexus-data
~~~

Even if the storage class permits multiple pods to mount the volume simultaneously, that only indicates storage accessibility. It does not prove Nexus supports multiple instances writing to one data directory. Specifically, `ReadWriteMany` is not an application-layer transaction lock or cluster coordination mechanism.

## How Does the Supported HA Architecture Work?

In the Nexus Repository HA architecture, nodes participate in a cluster within a single data center. Each node runs a separate Nexus instance, while shared components reside in external data services:

~~~mermaid
flowchart TB
    CI[Build agents and users] --> LB[Load balancer]
    LB --> N1[Nexus node A - separate sonatype-work]
    LB --> N2[Nexus node B - separate sonatype-work]
    N1 --> DB[(Shared PostgreSQL)]
    N2 --> DB
    N1 --> BS[(Shared blob store)]
    N2 --> BS
~~~

Key components hold distinct responsibilities:

- **Load balancer:** checks whether nodes can serve and distributes requests to available nodes.
- **External PostgreSQL:** stores shared cluster metadata and state. The database must have high performance and low latency because all nodes depend on it.
- **Shared blob store:** stores artifacts so every active node can access them. Sonatype supports network storage or object storage backends depending on environment requirements; choose a low-latency configuration.
- **Per-node local storage:** each instance has its own `sonatype-work` area for node-specific data such as logs, caches, and temporary files. In Kubernetes HA deployments, each pod receives its own storage location.
- **Nexus nodes:** run the same version and identical `nexus.properties` configuration; each node requires sufficient CPU, RAM, and resources per system requirements.

HA requires a Nexus Repository Pro entitlement. Current Sonatype documentation specifies a minimum of two nodes, a load balancer, external PostgreSQL, and a blob store accessible to all active nodes. Nodes should run on separate hardware within the same region or data center to avoid excessive database latency.

Note: in HA, **the shared database is PostgreSQL; artifacts are shared via the blob store; the full data directory is never shared across all nodes**. This is the most critical boundary when designing volumes for Nexus.

## Why Scaling Out Still Has Limits

Even when HA is deployed properly, adding nodes does not increase throughput linearly. Nodes share several external resources:

- **Database:** every node sends queries and updates to PostgreSQL. Database CPU, RAM, IOPS, connection count, and latency can become bottlenecks.
- **Network:** requests from nodes to the database and blob store traverse the network. Insufficient bandwidth or high latency causes nodes to wait on one another.
- **Blob storage:** uploads and downloads depend on the throughput, IOPS, latency, and limits of the storage backend.
- **Load balancer:** requires proper health checks, timeouts, and load distribution; if misconfigured, requests may pile onto one node or route to an unready node.
- **Background tasks:** indexing, cleanup, and compaction still consume database, storage, and CPU resources. Monitor their impact as load increases.

Sonatype also notes that network bandwidth and database hardware are limiting factors when scaling cluster node count. Therefore, before adding nodes, measure where bottlenecks exist: Nexus CPU/RAM, PostgreSQL latency and connections, blob store access times, network bandwidth, and client response times.

HA also does not replace backups. A multi-node cluster can still be impacted by database failures, blob storage failures, misconfigurations, or accidental deletions. Recovery plans must protect both PostgreSQL and the blob store and verify their consistency after restore.

## Choosing a Scaling Path

1. **Identify the active database.** Check the Nexus version and data store configuration. If the instance uses embedded H2, treat it as a single-node model; do not increase replicas by sharing database files.
2. **Identify the real bottleneck.** Monitor CPU, heap, memory, disk I/O, database latency, blob store capacity and latency, network throughput, and request latency.
3. **If a single instance just needs more resources,** keep one Nexus node and scale CPU, RAM, IOPS, or storage capacity within recommended limits for the running version.
4. **If scale-out and HA are required,** verify entitlement and supported version; prepare external PostgreSQL, shared blob store, separate per-node local storage, and a load balancer per Sonatype guidance.
5. **Test before production.** Test uploads, downloads, search, cleanup, single-node restarts, failover, and backup restore in a test environment. Inspect logs and verify metadata consistency with the blob store.

When running a single standalone instance in Kubernetes, typically set `replicas: 1` and attach a persistent volume for the data directory. When HA is needed, deploy a Sonatype-supported HA chart or procedure and provision per-node storage; do not simply increase the replica count of a Deployment mounting a shared `/nexus-data`.

## Self-Check

1. Why is `ReadWriteMany` on a Persistent Volume insufficient proof that multiple Nexus containers can safely share `/nexus-data`?
2. Within the data directory, which component stores metadata and which stores artifact content?
3. In an HA architecture, which components are shared across nodes and which data areas must remain separate per node?
4. Why might increasing HA node count fail to improve response times if PostgreSQL or blob storage is already overloaded?

If you can answer these four questions, you can distinguish orchestrator-level container replication from scaling a stateful application with true clustering mechanisms.

## References

- [Sonatype: Directories](https://help.sonatype.com/en/directories.html) — installation directory and data directory structure.
- [Sonatype: Nexus Repository Database](https://help.sonatype.com/en/database-options.html) — embedded H2 and PostgreSQL options, H2 limits, and HA requirements.
- [Sonatype: Storage Guide](https://help.sonatype.com/en/storage-guide.html) — relationships between repositories, blob stores, and group blob stores.
- [Sonatype: High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html) — cluster topology, shared PostgreSQL, shared blob store, and scaling limits.
- [Sonatype: Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html) — version, configuration, infrastructure, and per-node storage requirements.
