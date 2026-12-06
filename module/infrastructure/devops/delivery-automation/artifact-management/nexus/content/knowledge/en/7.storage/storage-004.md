# Evaluating File-Based and Object Storage Blob Stores by Supportability in Sonatype Nexus Repository

## Lesson Objectives

In **Sonatype Nexus Repository**, the choice of artifact storage backend directly affects package download speed, scalability, cost, data protection, and disaster recovery. A learning environment can place all data on a single disk; when Nexus serves dozens of Maven, npm, and Docker pipelines, this decision must be validated against requirements and the **actual supportability of the version, edition, and deployment configuration**.

After completing this lesson in the **Storage** chapter, learners will be able to:

1. Distinguish **file-based blob stores** from **object storage blob stores**, and distinguish both from the Nexus metadata/datastore.
2. Build an availability and supportability evaluation table for each backend before selecting an architecture.
3. Compare I/O latency, throughput, scalability, network constraints, cost, backup/restore, and operational requirements.
4. Estimate preliminary capacity and cost from Maven, npm, Docker, proxy cache, retention, and CI/CD workloads.
5. Spot pitfalls: using unsupported backends, modifying blobs directly, bucket lifecycle rules deleting data outside Nexus, inconsistent blob/metadata backups, or mistaking object storage for HA.
6. Design a pilot and a safe backend transition path with checksum/digest verification and recoverability.

> **Scope:** Nexus Repository spans multiple versions, editions, and evolving backend support over time. This lesson provides an **evaluation framework and verification method**, without claiming that every installation includes S3, every "S3-compatible" service is supported, or every blob store migration can run online. Before configuring, consult the documentation for the **exact version, edition, and deployment architecture in use**.

## 1. Placing the Blob Store Properly in the Nexus Architecture

An artifact repository must safeguard two related groups of data:

- **Byte content (blobs):** JARs, WARs, npm tarballs, Docker manifests, configs/layers, POMs, or other assets managed by Nexus.
- **Metadata and configuration:** repositories, components, assets, paths, versions, checksums, blob references, state, permissions, policies, and required administrative data.

The **blob store** is where Nexus places asset contents using a supported storage mechanism. The **datastore/metadata** identifies which asset belongs to which repository, what name/path it has, and which content it points to. Datastore structure, backup components, and storage relationships depend on the Nexus version.

```mermaid
flowchart LR
    CI["Maven / npm / Docker client"]
    API["Nexus: repository endpoints, permissions, and format logic"]
    META["Supported metadata / datastore"]
    BS["Configured blob store"]
    FILE["File-based backend"]
    OBJ["Object backend, if supported"]

    CI <--> API
    API <--> META
    API <--> BS
    BS --> FILE
    BS --> OBJ
```

*The diagram shows two backend alternatives for comparison, not that a single blob store writes simultaneously to both. Actual behavior depends on the repository, blob store policies, and product version.*

Example:

```text
Maven request:
org/example/payment/2.1.0/payment-2.1.0.jar

Logical info needed to respond:
repository -> asset path/version -> blob reference -> JAR bytes

Docker request:
registry.example/team/api@sha256:<manifest-digest>

Logical/protocol info:
image/manifest -> config + layer digests -> blobs to read
```

**Important consequence:** Having files/blobs alone may not restore a repository, and having metadata without content still prevents clients from downloading artifacts. Backend decisions cannot be separated from consistent backup design across both parts.

## 2. What Is a File-Based Blob Store?

A file-based blob store uses a filesystem visible to Nexus to store content and blob management data. Depending on deployment, this filesystem can live on a VM disk, host-attached volume, or storage mounted in a **vendor-supported** configuration.

In a lab, a Docker named volume mounted to the Nexus data directory is an intuitive example. In production, you must separately review volume type, durability, filesystem, ownership, capacity, latency, IOPS, and snapshot/backup mechanisms.

### 2.1. Common Advantages

- **Simple to start:** easy to observe disk space, mount points, file permissions, disk alerts, and familiar operational workflows.
- **Short access path:** data can be read via the host filesystem; with properly performing storage and setup, access latency can be low.
- **Easy to build labs:** a single host/VM or container with its own volume suffices to practice Maven hosted, npm hosted, Docker registry, and proxies/groups.
- **Measurable with OS tools:** e.g., `df`, I/O monitoring, and filesystem health, though you must not directly edit Nexus-managed blob structures.

### 2.2. Limitations to Evaluate

- **Capacity bounded by volume:** requires expansion planning before disk exhaustion; numerous snapshot packages or Docker layers can grow data quickly.
- **Reliability tied to infrastructure:** disks, hosts, storage pools, and volume reachability can become points of failure.
- **Portability is not automatic:** moving hosts or moving the data directory requires a version-appropriate migration/restore strategy; copying continuously changing files can be inconsistent.
- **Concurrent access limits:** do not assume multiple Nexus nodes can share one filesystem simply because it can be mounted on each node. You must follow supported HA, datastore, and backend architectures.
- **Operational overhead:** requires tracking capacity, IOPS, snapshots, backups, restores, expansion, and access security.

> **Note on NFS or shared filesystems:** Successfully mounting a network share does not prove it is supported by Nexus for a blob store and specific deployment model. Filesystem, locking, HA, and performance requirements must be verified in the corresponding documentation. Never choose a backend based solely on OS mount capability.

## 3. What Is an Object Storage Blob Store?

**Object storage** manages data as objects, typically via an object storage service API. A representative option in the cloud ecosystem is **Amazon S3** when a specific Nexus version/edition supports it and configuration requirements are met. Vendors may also publish other backends or connectors; verify rather than inferring from technology names.

Unlike traditional filesystems, object storage services generally tie billing and I/O behavior to **capacity, request counts, data transfer, regional placement, and service tiers**.

### 3.1. Potential Value

- **Service-managed capacity scaling:** reduces management of fixed volumes as artifact volume grows.
- **Service/architecture durability:** some providers offer internal replication or protection; actual guarantees depend on service class, region, and chosen configuration.
- **Cloud governance integration:** IAM, encryption, request monitoring, bucket access policies, and backup mechanisms can align with existing infrastructure.
- **Decoupled compute and data lifecycles:** easier to plan application node replacement when the backend supports such operations; this alone does not equal HA.

### 3.2. Trade-Offs and Risks

- **Network/API dependency:** each read/write may incur extra network hops, DNS, TLS, request throttling, timeouts, or service errors.
- **Access and data transfer fees:** storing many small blobs with high request volume can drive up costs even when total capacity is modest.
- **Data locality:** a bucket/region far from runners or Nexus increases latency and egress/cross-region charges.
- **Complex bucket/IAM permissions:** overly broad policies create risk; overly restrictive policies break reads/writes or cleanup.
- **Service features can conflict with Nexus:** lifecycle rules that auto-delete objects, archival storage classes, or careless replication can leave Nexus referencing unreachable bytes.
- **Compatibility is not guaranteed by default:** "S3-compatible" only describes protocol similarity; versions, API behavior, and official Nexus support may differ.

Object storage **does not automatically make Nexus an HA service**. If the datastore or Nexus application has a single point of failure, moving blobs to S3 leaves that single point of failure intact.

## 4. Supportability Is the First Decision Gate

Before debating which backend is cheaper or faster, determine **which backend is permitted in your current deployment**. Product support documentation is an entry gate, not a post-check detail.

### 4.1. Mandatory Verification Matrix

| Question | File-Based | Object Storage |
| --- | --- | --- |
| Running Nexus version | Confirm filesystem/data directory requirements | Confirm specific backend is currently supported |
| Edition, license | Confirm configuration and support conditions | Confirm licensing/feature entitlement conditions, if applicable |
| OS/container/VM/Kubernetes | Check mounts, permissions, volumes, and supported limits | Check credentials, networking, endpoints, and runtime config |
| Datastore/metadata | Confirm matching backup/restore architecture | Must protect alongside metadata; object store does not replace datastore |
| Storage type | Confirm local/block/shared filesystem support | Confirm S3 or other backend **by name** and API/version |
| HA or multi-node | Use only a supported filesystem topology | Use only a supported app + datastore + blob topology |
| Backup/migration capability | Appropriate snapshot/backup and restore method | Appropriate backup, object versioning, replication, and restore method |
| Operational policies | Capacity/IOPS/file permissions | IAM/KMS, bucket policy, object lifecycle, request/egress costs |
| Version limits and caveats | Filesystem, capacity, upgrades | Region, API, compatibility, migration, and maintenance |

**Example assessment record:**

```text
Nexus version:              <exact version>
Edition / license:          <current edition>
Repository types:           Maven hosted, npm proxy, Docker hosted...
Candidate backend A:        File-based on supported volume
Candidate backend B:        <specific object storage service>
Confirmation source:        <official docs for exact version>
Conditions / constraints:   <list accurately>
Status:                     SUPPORTED / NOT SUPPORTED / UNVERIFIED
Confirmed by:               <platform owner>
Confirmation date:          <assessment date>
```

Never mark "SUPPORTED" merely because a UI option appears or someone posted a workaround on a forum. If a backend is only supported in a different version/edition, evaluate upgrading/licensing or choose another supported option.

### 4.2. Conclusions You Should Not Infer

- "Nexus supports S3" **does not imply** every self-proclaimed S3-compatible service, every other object storage, every bucket class, or every endpoint configuration is supported.
- "Bucket versioning is enabled" **does not imply** you have consistent metadata–blob backups.
- "Cloud stores multiple replicas" **does not imply** committed RPO/RTO targets are met or accidental app-level deletions can be recovered.
- "Containers run on Kubernetes" **does not imply** multi-node Nexus HA is in place.
- "Nexus stores blobs on disk" **does not imply** you can copy blob files into a bucket and immediately switch endpoints without a supported migration workflow.

For systems subject to data residency or enterprise support requirements, record verification evidence in the architecture dossier before deployment.

## 5. Comparing File-Based and Object Storage by Operational Criteria

| Criterion | File-Based Blob Store | Supported Object Storage |
| --- | --- | --- |
| Provisioning | Choose volume/filesystem and scale via infrastructure | Choose bucket/service, region, access configuration |
| I/O path | Through Nexus host filesystem or supported mount | Through network/API and object service layer |
| Latency | Depends on disk, IOPS, filesystem, host locality | Depends on network, object size, request latency, region |
| Capacity | Bounded by quota/volume; expansion requires operations | Service usually scales flexibly, still subject to quotas/policies |
| Monitoring | Free space, inodes, I/O wait, filesystem errors, volume health | Request latency/errors, bucket usage, quotas, egress, IAM |
| Backup | Coordinate consistent backups of data, metadata, config | Coordinate snapshots/versioning/backups with consistent metadata |
| Deletion and cleanup | Depends on Nexus cleanup/compact and filesystem | Depends on Nexus cleanup and service/request/lifecycle behavior |
| Access control | OS/volume/host and Nexus RBAC | IAM/bucket policy/KMS and Nexus RBAC |
| HA capability | Depends on full architecture, not filesystem alone | Depends on full architecture, not object store alone |
| Cost | Compute/storage, snapshots, backups, operations, IOPS | Capacity, requests, transfer, replication, backups, labor |
| Primary risks | Disk full, lost volume, wrong mount permissions, IOPS limits | Misconfigured IAM/endpoint, network issues, egress fees, lifecycle deletion |
| Suitable scenarios | Labs; small/medium production with stable volumes and ops practices | Scale/architecture needing object storage, with official support and cloud-skilled team |

This table serves as an **evaluation guide**, not a verdict that one type is always faster, cheaper, or safer. Small capacity with massive request counts can favor a different choice from large capacity with infrequent requests; even the same backend varies significantly with system tuning.

## 6. Performance: Testing with Maven, npm, and Docker Workloads

### 6.1. Each Format Generates Different Load Patterns

| Workload | Request Pattern | What to Measure |
| --- | --- | --- |
| Maven download | Many POMs, JARs, and metadata; some small files, some large | p50/p95 latency, request count, dependency resolution time |
| npm install | Package metadata and many tarballs, potentially concurrent requests | `npm ci` duration, cache hit/miss, HTTP errors, request count |
| Docker pull/push | Manifests/configs and potentially large layers, many concurrent connections | Layer throughput, large uploads, digests, timeouts, mid-transfer errors |
| Proxy cache | Download from cache or fetch fresh from upstream | Separate backend latency from upstream network and cache policy |
| Cleanup/retention | List, mark/delete assets, and reclaim blobs | Task duration, I/O activity, and actual space reclaimed |
| Restore | Read back metadata and required blobs | RTO, restored artifacts/digests, and usability from CI |

Benchmarking with a single 200 MB JAR can miss the **latency of thousands of small objects**. Conversely, benchmarking a small npm tarball does not capture streaming multi-GB Docker layers.

### 6.2. End-to-End Latency Breakdown

```text
Downloading one artifact
  ≈ Authentication + metadata resolution + backend content read
    + data transfer to client + intervening network/proxy layers
```

This is a conceptual decomposition, not an exact additive equation for concurrent streams. If a request traverses a **proxy repository** and misses the cache, upstream access is added. Therefore, do not attribute all download latency to the blob store.

**How to benchmark properly:**

1. Place runners in realistic network locations with real client versions and legally downloadable packages.
2. Separate **cold cache** (content not yet present) from **warm cache** (content already cached); avoid mixing results.
3. Measure both a single client and multiple concurrent runners simulating peak hours.
4. Collect throughput, p50/p95/p99 download times, HTTP errors, Nexus CPU/RAM, and IOPS or object request latency and egress.
5. Repeat in a test environment with equivalent infrastructure, verifying checksums/digests of downloaded artifacts.
6. Document test boundaries: runner network, upstream, proxy/CDN, TLS settings, Nexus version, and storage tier.

Do not take download results from an admin workstation next to the storage array and assume CI runners in another region will see the same speeds.

## 7. Capacity Sizing and Blob Lifecycle

The starting point is the rate of publishing or caching **net new actual data**, not just nominal image sizes.

```text
Preliminary retained capacity ≈
  Average net new blob data/day × Retention days

Estimated backend capacity required ≈
  Preliminary retained capacity
  + related metadata/overhead/temporary data
  + headroom for peaks and growth
```

Categories to estimate separately:

- **Hosted releases** must be kept long enough for rollback, compliance, and incident investigation.
- **Hosted snapshots** can have shorter retention depending on team policy.
- **Proxy cache** grows with previously uncached dependencies and cleanup policies.
- **Docker layers** can be shared across images, so sum of image sizes ≠ physical data growth.
- **Maven/npm metadata** and small objects still consume requests, inodes, or backend overhead.
- **Backup/replication/versioning** must be sized separately from primary capacity.

### 7.1. Sizing Example

Suppose a system sees the following daily data growth:

| Category | Net New Data/Day (Assumed Measurement) | Retention |
| --- | ---: | ---: |
| Docker hosted | 12 GB | 45 days |
| Maven/npm releases and snapshots | 3 GB | 60 days |
| Proxy cache after cleanup applied | 2 GB | 30 days |

Steady-state forecast:

```text
Docker:       12 × 45 = 540 GB
Maven/npm:     3 × 60 = 180 GB
Proxy cache:   2 × 30 =  60 GB
--------------------------------
Projected retained blobs  780 GB
Assumed 35% headroom      273 GB
--------------------------------
Initial planning target 1,053 GB
```

**1,053 GB is only an estimation exercise**, excluding full metadata, logs, temporary objects, retained older object versions, backups, and abnormal bursts. With cross-region replication or object versioning, total billed storage can be substantially higher.

For file-based stores, check both byte capacity and filesystem/volume limits. For object storage, review quotas, capacity charges, and request fees. Compare forecasts monthly against real measurements and release schedules.

### 7.2. Do Not Confuse "Cleanup Finished" with "Disk/Bucket Shrunk Immediately"

Logical asset deletion does not necessarily reclaim physical space instantaneously. Depending on version and backend, Nexus may require a blob compaction/cleanup task or background deletion. On object storage, **bucket versioning/retention** may retain logically deleted object versions and continue billing for them.

Never use OS commands or bucket lifecycle rules to directly purge "old" objects as a substitute for Nexus cleanup. Doing so can leave **metadata referencing missing blobs**, causing download or restore failures.

## 8. TCO: File-Based and Object Storage Have Different Cost Structures

**TCO (Total Cost of Ownership)** must include infrastructure costs, operational labor, and downtime risk.

### 8.1. File-Based

```text
File-based TCO
  = disk/volume + IOPS/throughput tier
  + compute and network
  + off-system snapshots/backups
  + monitoring, expansion, recovery
  + labor and incident cost
```

A low-capacity volume requiring a high-performance storage tier can cost more than expected. An older VM with plenty of free disk can still bottleneck on IOPS when multiple pipelines pull concurrently.

### 8.2. Object Storage

```text
Object storage TCO
  = GB-months by storage class
  + PUT/GET/LIST and related requests
  + data transfer/egress/cross-region
  + replication, versioning, and backup
  + network, IAM/KMS/monitoring
  + Nexus compute + datastore/metadata
  + labor and incident cost
```

**Illustrative arithmetic example, not a vendor price sheet:**

Assume **3,000 GB** stored, with **5,000,000 GETs**, **200,000 PUTs**, and **300 GB egress** per month. Hypothetical rates:

- 0.025 USD/GB-month for primary storage;
- 0.0004 USD/1,000 GETs;
- 0.005 USD/1,000 PUTs;
- 0.08 USD/GB egress.

Then:

```text
Storage:   3,000 × 0.025                  =  75.00 USD
GET:       5,000,000 / 1,000 × 0.0004     =   2.00 USD
PUT:       200,000 / 1,000 × 0.005        =   1.00 USD
Egress:    300 × 0.08                     =  24.00 USD
-----------------------------------------------------
Hypothetical subtotal for listed items    = 102.00 USD/month
```

**102 USD/month is not complete TCO:** it omits Nexus compute, datastore, backups, replication, KMS, other requests, internal/cross-region networking, logging, and operational labor. Real pricing varies by service, region, storage class, and date; always use current vendor quotes when budgeting.

### 8.3. Cost Comparison Mistakes

- Comparing object storage capacity fees against the **entire** VM cost of the file-based option.
- Omitting read/write/list requests, data transfer, or private network endpoint fees.
- Ignoring retained old object versions, replicas, and backup retention.
- Omitting labor for scaling, host management, upgrades, on-call, and restore drills.
- Omitting business impact when releases/rollbacks stall due to backend outages or lost access.

Compare **identical workloads, identical RPO/RTO, and identical compliance requirements** over a meaningful horizon, such as 12–36 months.

## 9. Security and Access Governance

Regardless of backend, **Maven/npm/Docker clients must go through Nexus and repository permissions**; never expose direct read/write blob store paths to ordinary pipelines.

### 9.1. For File-Based

- Use a dedicated service account and appropriate filesystem permissions for Nexus data access.
- Protect volumes against unauthorized users.
- Encrypt at rest if required; keys and key backups must follow governance procedures.
- Monitor mount changes, ownership, I/O errors, and capacity.
- Never place the data directory on a publicly shared folder or run unsupported two-way file sync tools.

### 9.2. For Object Storage

- Use a **dedicated identity with least privilege** for Nexus to interact with the bucket and required objects; never use root/admin cloud credentials.
- Block public bucket access and restrict network/endpoints per architecture and organizational policy.
- Configure encryption at rest and in transit, managing KMS keys/rotation per policy.
- Monitor `AccessDenied` errors, expired tokens, bucket policy changes, DNS/TLS errors, and credential lifetimes.
- Avoid lifecycle rules that auto-transition objects to archival tiers requiring asynchronous restore, or auto-delete objects by age, **unless explicitly supported by Nexus and your architecture**.
- Protect delete permissions, bucket policy edits, and encryption key changes with approval/audit controls.

**Concrete risk:** If a bucket lifecycle rule auto-deletes objects after 90 days, a release still has metadata in Nexus and is still referenced by deployments, yet its content is gone. The system cannot reconstruct bytes from metadata alone.

### 9.3. Object Permissions Do Not Replace Nexus Permissions

Granting CI runners direct bucket access does not make `mvn deploy` more secure; it usually opens a bypass around Nexus policies. CI jobs should receive Nexus accounts with appropriate publish/read privileges, while blob backend credentials are used solely by the Nexus service or authorized operations tooling.

## 10. Data Consistency and Backup/Restore

Metadata and blobs can reside in two different places. Backup/restore procedures must recover a **consistent logical state**, where assets recorded in the datastore point to existing blobs with intact content.

```mermaid
flowchart TD
    BACK["Backup plan per Nexus version"]
    DB["Metadata / datastore / required config"]
    BLOB["Blob content"]
    HOLD["Coordinate point-in-time/consistency per supported workflow"]
    TEST["Restore in an isolated environment"]
    VERIFY["Download artifacts, verify checksums/digests"]
    BACK --> HOLD
    DB --> HOLD
    BLOB --> HOLD
    HOLD --> TEST
    TEST --> VERIFY
```

**Backing up objects does not mean backing up all of Nexus.** Likewise, taking a file-based volume snapshot without metadata/datastore may fail to restore endpoints, components, and assets.

### 10.1. Backup Failure Scenarios

| Mistake | Risk on Restore |
| --- | --- |
| Backing up blobs without metadata/datastore | Bytes remain, but repositories, paths, and versions cannot be resolved |
| Backing up metadata at 14:00 and blobs at 13:45 while publishes run | Metadata points to blobs not yet backed up |
| Enabling only object versioning | Lacks a system-wide consistent restore point and metadata recovery process |
| Plainly copying a directory under continuous writes | May capture partial writes or an inconsistent state |
| Renaming bucket/path arbitrarily during restore | Backend mappings and permissions may mismatch |
| Storing backups in the same region and single admin account | Wide-area outage or credential compromise can destroy primary and backup together |
| Skipping artifact download tests after restore | UI boots, yet rollback content may be unreadable |

Proper procedures must come from the documentation for your **backend and deployed version**, coordinating active writes and required components. Never assume a plain copy command or standalone snapshot yields a valid recovery point.

### 10.2. RPO, RTO, and Acceptance Tests

- **RPO (Recovery Point Objective):** maximum acceptable data loss after an incident, e.g., the last 4 hours of publishes.
- **RTO (Recovery Time Objective):** maximum time to restore service within defined scope, e.g., releases readable within 2 hours.

**Minimum restore drill:**

1. Record 3 artifacts: one Maven release, one npm tarball, and one Docker image by manifest digest.
2. Record checksums/digests and corresponding CI run/commit details.
3. Run backups per the supported plan, covering both metadata and blobs.
4. Restore into an **isolated** environment using a compatible version/configuration.
5. Verify repositories, permissions, backend status, and endpoints.
6. Download the artifacts with real clients and compare checksums/digests against saved records.
7. Measure recovery time and data completeness against RTO/RPO; update the runbook if targets fail.

Cross-region object replication can form part of a DR strategy, but **replication usually does not replace backups**, because accidental deletions or unwanted changes may replicate depending on the mechanism.

## 11. High Availability (HA) and Architectural Requirements

The blob store decision is only **one** part of HA. Multiple CI pipelines depending on Nexus must consider:

```text
Client access path
   -> DNS / reverse proxy / ingress
   -> Nexus application node(s) per supported architecture
   -> supported metadata / datastore
   -> blob backend and associated network services
```

With file-based storage, verify how nodes access data, locking, filesystems, and metadata consistency under a supported topology. With object storage, the bucket service may keep data intact if a VM fails, yet Nexus will still go down if the **application, datastore, certificates, DNS, or credentials** fail.

Never argue "object storage is cloud-native so it's always HA" or "scaling Kubernetes replicas is enough." If HA is required, maintain an architecture record proving the entire application, datastore, storage, network, and failover stack is supported and tested.

Acceptance questions:

- When an application host stops, can clients still download artifacts?
- When a backend or availability zone degrades, is data intact and readable?
- What happens if object storage credentials expire or a KMS key becomes unavailable?
- Does failover cause duplicate requests, partial uploads, or broken asset paths?
- Are RPO/RTO targets met after restoring Maven/npm/Docker service?

## 12. Backend Transitions or Storage Expansion Must Be Planned

Suppose a system starts file-based, and after 18 months capacity growth prompts the team to consider object storage. This is a **data architecture change**, not changing a bucket URL field.

### 12.1. Steps Before Transitioning

1. **Verify support:** confirm the file-based → object storage migration path, steps, limits, and rollback options for your **exact Nexus version**. Do not assume every backend pair has a supported migration tool.
2. **Inventory:** repository types, blob stores, sizes, growth, asset counts, metadata, retention schedules, and production-serving artifacts.
3. **Evaluate target:** region, quotas, networking, object IAM, encryption/KMS, performance, cost, and lifecycle policies.
4. **Define window:** determine whether publishing/changes must be frozen; plan maintenance and CI/CD impact.
5. **Consistent backup:** establish a trusted recovery point beforehand following supported procedures.
6. **Rehearse on staging:** use representative data, measure duration, and verify asset counts/sizes using Nexus-supported mechanisms.
7. **Post-migration testing:** upload/download Maven, npm, Docker; compare checksums/digests, cleanup state, and permissions.
8. **Monitor cutover:** keep a tested rollback plan ready; watch HTTP errors, storage latency, and critical pipelines.

### 12.2. Actions to Avoid

- Do not drag-and-drop blob store files into a bucket and manually edit metadata.
- Do not swap mount points or bucket configurations while Nexus is writing without a supported migration workflow.
- Do not point two-way file/object sync tools at the Nexus data directory.
- Do not delete the old source the moment the UI accepts logins; **prove real artifacts download and checksums/digests match**.
- Do not treat rollback as "reversing a config edit" if metadata or content changed during migration.

**Note:** Some environments are better served by keeping the current backend, expanding capacity, or creating new repositories/blob stores via supported workflows instead of migrating all historical data. Choose based on real constraints, not technology trends.

## 13. Pilot Plan to Compare Both Options

Only benchmark object storage after confirming **SUPPORTED** in Section 4's matrix. If unsupported, focus the pilot on optimizing file-based storage or investigating an upgrade/licensing path.

| Test Group | Execution Method | Illustrative Acceptance Criterion |
| --- | --- | --- |
| Maven functionality | Publish JAR/POM, download via group, verify checksum | Bytes and version match published artifact |
| npm functionality | Publish internal package, `npm ci` via group | Metadata/tarball valid, lockfile honored |
| Docker functionality | Push/pull multi-layer image and pull by digest | Manifests/layers complete, digest matches |
| Concurrent load | Run representative workload from multiple runners | p95 and error rate meet organizational thresholds |
| Cache miss/upstream | First and repeated downloads through proxy | Evidence separating upstream time from backend |
| Permissions | Test read/publish accounts and auth failures | Least privilege behaves properly |
| Fault tolerance | Controlled network/backend fault injection on staging | Alerts and runbooks work with zero data loss |
| Retention | Delete eligible test artifacts per policy | Capacity and metadata remain consistent afterward |
| Backup/restore | Restore in isolated environment, download all 3 formats | RPO/RTO and checksums/digests meet targets |
| Cost | Sum storage/requests/egress/compute/labor | Estimated TCO modeled over 12–36 months |

**Example production criterion:** "During a load test of 30 concurrent runners on the defined workload, p95 JAR download time does not exceed the agreed threshold; backend error rate stays within target; restoring that test day's backup allows pulling the Docker image by recorded digest." Avoid generic thresholds across all system sizes; derive numbers from organizational needs.

### 13.1. Comparison Result Template

```text
Option: file-based / object storage
Nexus version and edition:
Support verification:
Workload and test date:
Runner/network region:
p50 / p95 download:
Throughput and concurrent clients:
HTTP / backend error rate:
Daily blob growth:
Assumed or measured cost:
Backup / restore / RPO / RTO:
Remaining risks:
Decision: select / reject / needs further assessment
```

When filling this out, explicitly mark which figures are measured vs. assumed; never use guesswork to make production commitments.

## 14. Troubleshooting by Blob Store Type

### 14.1. When Using File-Based

| Symptom | Hypothesis | Priority Check |
| --- | --- | --- |
| Nexus cannot upload and disk is nearly full | Out of space/quota, insufficient temporary space | Volume space, alerts, Nexus cleanup, backups |
| I/O errors appear | Storage/volume/filesystem issue | System logs, volume health, permissions, and mounts |
| Data "disappeared" after container restart | Data directory not persisted or wrong volume mounted | Actual mounts, runtime config, backups |
| Cleanup ran but disk usage did not drop | Compaction/physical reclaim not run or data still referenced | Task logs, blob store status, and version behavior |
| Second node fails to read artifacts properly | Shared storage/datastore topology misconfigured | Supported HA diagram, backend health, logs |

Read-only diagnostic commands on Linux may include:

```bash
df -h
df -i
```

These are **filesystem observations**, insufficient to conclude component/asset status inside Nexus. Never manually delete blob files in the data directory to free space.

### 14.2. When Using Object Storage

| Symptom | Hypothesis | Priority Check |
| --- | --- | --- |
| `AccessDenied` on blob read/write | IAM/bucket policy/credentials/KMS | Nexus runtime identity permissions, audit logs, key status |
| Timeouts or rising latency | Network, region, DNS, service/request throttling | Latency/error metrics, network path, endpoint, retries |
| Unusual cost spike | High request rate, egress, replication, versioning | Billing breakdown across storage/requests/transfer |
| Nexus still has metadata but artifact download fails | Object deleted/archived/inaccessible | Nexus logs, lifecycle/retention, backup/restore |
| Bucket still holds lots of data after cleanup | Versioning or delayed deletion; another asset shares the blob | Supported lifecycle rules, object versions, cleanup tasks |
| Errors after changing encryption policy | KMS key permissions or invalid encryption config | Decrypt/encrypt permissions and change history |

Do not hastily fix permissions by making a bucket public or disabling encryption/TLS. Test the Nexus identity and required permission scope in a test environment first.

### 14.3. General 5-Question Diagnosis

1. **Is the client calling the right endpoint?** Maven/npm URL or Docker registry hostname, TLS, and permissions.
2. **Can metadata resolve the asset?** Path/version/digest, hosted/proxy/group repository, and Nexus logs.
3. **Does the blob exist and read cleanly?** Use supported tools/APIs; avoid manual access to guess physical layout.
4. **Is the fault in the backend or upstream?** On proxy cache misses, the public upstream may be at fault while the backend is healthy.
5. **Which recovery point is verified?** If data loss is suspected, preserve evidence first and follow supported backup/restore procedures.

## 15. Selection Scenarios

### Scenario A — Docker Lab on a Laptop

**Need:** A learner wants to practice Maven hosted, npm proxy, and Docker push/pull on a personal machine.

**Reasonable choice:** File-based via a persistent Docker volume, modest capacity, and reproducible test data. This is not proof of production readiness. No need to adopt object storage just to learn how to publish a JAR.

**Lesson:** Favor repeatable configuration, avoid exposing public ports, record image tags, and test user permissions.

### Scenario B — Internal CI on a VM with Stable Storage

**Need:** 10–20 pipelines/day, storing internal Maven releases and small npm packages, with an existing VM ops and backup team.

**What to evaluate:** File-based may suffice if storage and backups meet requirements, with headroom, monitoring, RPO/RTO, and restore tests. As pipelines or capacity grow, measure load and scalability first rather than migrating backends without data.

**Lesson:** A simpler architecture operated properly often beats a complex, unverified one.

### Scenario C — Large Docker Images with Cloud CI

**Need:** Multiple runners in one region frequently push/pull large images; blobs grow by hundreds of GB weekly.

**Candidate:** Supported object storage is worth investigating given data growth and cloud integration. However, you must measure network latency, throughput, request/egress fees, IAM/KMS permissions, and consistency with datastore/backups.

**Lesson:** Choose the backend from workload, support matrix, and TCO—not nominal capacity alone.

### Scenario D — HA Requirement for a Critical Release Repository

**Need:** If Nexus goes down for an hour, the organization cannot ship emergency patches. The team proposes replacing file-based storage with S3 to "get HA."

**Assessment:** The blob store is only one piece; you must examine Nexus application nodes, datastore, DNS/TLS, networking, IAM, backup/DR, and supported HA topologies. Swapping storage alone does not eliminate every point of failure.

**Lesson:** Define RPO/RTO targets and run end-to-end failover tests before declaring HA met.

### Scenario E — Bucket Lifecycle Deletes Objects While Releases Still Need Them

**Need:** The platform team wants to auto-delete all objects older than 30 days to save money, while app teams retain production Docker images for 90 days.

**Risk:** Nexus still holds references to images whose blobs were deleted outside the app; scale-out or rollbacks may fail.

**Solution:** Align retention within Nexus and a supported storage strategy, inventory running images, preserve rollback capability, and design safe cleanup/backup/restore testing.

## 16. Applied Exercises

### Exercise 1 — Checking Support Conditions

A team wants to use an "S3-compatible" service with their current Nexus version because that storage already exists in-house. They have not checked edition, API version, or support documentation.

**Question:** Should they deploy to production immediately? What evidence is needed?

**Hint:** Not yet confirmed. Record exact Nexus version/edition, backend by name, compatibility, and deployment conditions; verify against official documentation/support policy, test in a representative environment, and log results before deciding.

### Exercise 2 — Sizing

Suppose a system adds 8 GB of blobs/day, with 60-day retention and 25% headroom. Exclude metadata and backups from the baseline calculation. What is the preliminary capacity?

**Solution:** `8 × 60 = 480 GB`; headroom `480 × 25% = 120 GB`; preliminary total **600 GB**. Metadata, temporary data, backups, caches, or out-of-scope data must be added separately.

### Exercise 3 — TCO Comparison

A cost sheet only lists "file-based 150 USD/month; object storage 90 USD/month." Identify at least five missing line items needed for a fair comparison.

**Hint:** Nexus compute, datastore, backups, GET/PUT/LIST requests, egress, IOPS/storage tier, replication, KMS, monitoring, operational labor, incident cost, and RPO/RTO. Confirm both figures reflect identical workloads and recovery requirements.

### Exercise 4 — Backup with Bucket Only

The platform team reports the bucket has versioning and replication, so Nexus is fully protected. After an incident, metadata/datastore data is lost. Explain why recovery remains difficult and propose a test.

**Hint:** Stored blobs alone do not reconstruct repositories, asset paths, and references. You need consistent metadata–blob–configuration backups per supported documentation, an isolated restore drill, Maven/npm/Docker downloads, and checksum/digest verification.

### Exercise 5 — Investigating a Docker Pull Error

Nexus uses supported object storage. The Nexus UI works, `docker pull` for one image returns 500, while `npm ci` succeeds. Outline an investigation sequence that avoids prematurely blaming "S3 is broken."

**Hint:** Verify Docker registry endpoint/hostname/TLS and permissions; inspect manifest/tag/digest alongside Nexus logs; check object read errors, IAM/KMS, network, and specific blobs; compare another image; check backup status. Working npm only proves one path is healthy and does not rule out Docker- or repository-specific faults.

## 17. Pre-Decision Backend Evaluation Checklist

| Item | Acceptance Question |
| --- | --- |
| Version/edition | Confirmed this backend is supported for your exact Nexus release and license? |
| Formats | Tested Maven, npm, Docker hosted/proxy/group on this backend? |
| Architecture | Do blob store, metadata, app nodes, DNS/TLS, and network form a supported topology? |
| Capacity | Measured net new data/day, retention, headroom, and growth? |
| Performance | Benchmarked from real runners, warm/cold cache, p95 latency, throughput, and errors? |
| Storage | For file: disk/IOPS/mount; for object: region/IAM/KMS/requests/egress? |
| Permissions | CI accesses Nexus only; backend credentials are not exposed externally? |
| Lifecycle | Cleanup managed by Nexus; no external rule auto-deleting referenced blobs? |
| Backup | Consistent blob–metadata–config backups stored in an independent location? |
| Restore | Rehearsed restore, re-downloaded packages, and verified matching checksums/digests? |
| HA/DR | Reviewed RPO/RTO and failure points across the entire system? |
| Migration | If switching backends, is the version-specific process and rollback plan clear? |
| Cost | 12–36 month TCO covering storage, requests, egress, compute, backups, labor? |
| Owner | Assigned operational owner, alerts, runbook, review schedule, and upgrade plan? |

## 18. Summary

**File-based blob stores** are often convenient for labs and environments with well-managed filesystems/volumes; **supported object storage** can fit when flexible capacity scaling or cloud infrastructure integration is needed. However, neither backend guarantees availability, integrity, or optimal cost without proper metadata, permission, backup, and operational design.

In Sonatype Nexus Repository, the sound evaluation order is: **confirm official support by version/edition → measure Maven/npm/Docker workloads → estimate TCO and retention → verify permissions, performance, and backup/restore → validate HA architecture and migration paths if needed**. Decide only with pilot evidence and real requirements; never manage blobs by manually deleting or editing outside Nexus-supported workflows.
