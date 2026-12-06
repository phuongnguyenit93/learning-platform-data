# Setting RTO, RPO, and the Scope of Data to Protect

> **Chapter:** Backup and Recovery
>
> **Context:** Kubernetes maintains the desired state of Pods, Deployments, and orchestration resources, but the ability to recreate Pods automatically does not mean the ability to recover data or an entire service after an outage. This lesson guides setting recovery time objectives, acceptable data loss, and choosing which assets must be backed up for workloads running on a cluster, including networking, storage, RBAC, autoscaling, and external dependencies.

## 1. Why Are RTO and RPO Needed Before Choosing a Backup Tool?

Suppose a **checkout-api** Deployment in the **shop** namespace has three Pods. When one Pod fails, the ReplicaSet can create another Pod. However, if the transactional database is accidentally deleted or the volume containing data is corrupted, creating more Pods only recreates **processes** rather than recovering transaction state.

Conversely, having complete backups but needing eight hours to download data, recreate secrets, and shift traffic still fails an organization's requirement to recover within thirty minutes. A system can only be evaluated as recoverable when it answers all of these together:

1. **How fast must it recover?** This is the **RTO** question.
2. **What is the maximum acceptable data loss?** This is the **RPO** question.
3. **Which assets and dependencies must be restored so the user journey works?** This is the **protection scope** question.
4. **Which incident scenarios must it withstand?** Accidental deletion of a single resource, losing a node, losing an entire cluster, losing a zone, losing a region, or account compromise are different problems.
5. **Is there test evidence proving the targets are met?** A successful backup job and Running Pods do not constitute a successful recovery.

### Recovery Timeline

~~~mermaid
flowchart LR
    B["Recoverable data point<br/>14:00"] --> F["Incident starts<br/>14:07"]
    F --> D["Detection and activation<br/>14:10"]
    D --> R["Service operational again<br/>14:32"]
    B -. "Actual RPO: 7 minutes of data" .-> F
    F -. "Actual RTO: 25 minutes" .-> R
~~~

The minute counts in the diagram are **examples only**. Actual RPO must be measured from a **verified consistent restorable point**, not necessarily when the backup job finished or when the backup object was created. RTO must be measured until **critical user actions work**, not stopping when the API server or Pods enter Ready state.

After this lesson, learners can define RTO/RPO per service, inventory Kubernetes and external data requiring protection, select backup mechanisms matching objectives, design runbooks, and conduct restore drills with evidence.

## 2. Precise Definitions of RTO and RPO

### RTO — Recovery Time Objective

**RTO** is the **maximum acceptable target time to restore committed functionality** after an incident under a defined scenario.

For example, the RTO of the checkout flow is **30 minutes** when a cluster becomes unavailable. The organization must agree on:

- **Start point:** from when the incident begins causing unavailability, or from when it is detected? Usually it should be counted from when the service is impacted, since customers suffer disruption before alerts fire.
- **End point:** when a user can complete a valid checkout via the real endpoint, at the agreed minimum quality. Simply creating Kubernetes objects or starting the DB is not enough.
- **Functional scope:** checkout may need to be restored first, while admin dashboards or batch reporting are restored later.
- **Incident type:** RTO for losing a Pod might be seconds or minutes, whereas RTO for losing a region is very different; state clearly which RTO applies to which scenario.

Actual total recovery time can be broken down into:

~~~text
Measured RTO =
  detection time
+ triage and decision time
+ alternative environment provisioning/routing time
+ data retrieval and restore time
+ dependency and workload startup/warm-up time
+ verification, traffic shift, and transaction check time
~~~

Steps can **run in parallel** and may overlap. When estimating RTO, do not blindly sum the maximum time of each step if the designed workflow runs in parallel; when measuring actual RTO, run the clock from the agreed start point to the end point.

### RPO — Recovery Point Objective

**RPO** is the **maximum acceptable data loss**, usually expressed as the time interval from the incident back to a **consistent recoverable data point**.

For example, checkout RPO is **5 minutes**. If live data is lost at **14:07**, a useful recovery point must reach **14:02 or newer** by the application's time measurement. Restoring to **14:00** means a 7-minute data loss gap and **fails the 5-minute RPO**, even if the backup job ran on schedule.

Distinguish between:

| Term | Meaning | Cannot Be Directly Inferred |
| --- | --- | --- |
| **Backup schedule** | How often a backup job starts | That RPO is guaranteed simply by that interval |
| **Backup completion time** | When the backup task ends | The latest consistent data timestamp contained in the backup |
| **Last recoverable point** | The latest point that can actually be restored consistently | That data has finished replay/business verification |
| **RPO objective** | Maximum acceptable data loss | That actual RPO always meets the target |
| **Actual RPO** | Difference between data loss time and usable restore point | Number of transactions lost if traffic rates vary |

If a database processes **50 transactions/second**, losing the last 5 minutes can represent a large number of transactions. Therefore, besides RPO in minutes, sometimes you must also track **lost transactions, events, or business records**.

### How RTO Differs from RPO and from SLA/SLO

| Metric | Answers | Example |
| --- | --- | --- |
| **Availability SLO** | For what percentage of time/requests does the service meet quality? | 99.9% of valid checkout requests succeed over 30 days |
| **RTO** | After a specific incident, how fast must it recover? | 30 minutes upon primary cluster loss |
| **RPO** | How much recent data may be lost? | At most 5 minutes of transaction data |
| **Retention** | How long are copies and history kept? | Keep backups for 30 days, regulatory archives longer |
| **Backup success rate** | How many jobs report completion? | 99% jobs completed; still requires restore capability checks |

A 99.9% SLO does not mean every incident has a 43.2-minute RTO. An SLO describes quality over a measurement window; RTO is the target for a recovery scenario. A 30-day retention does not mean a 30-day RPO.

### Zero RPO Requires Special Design

A target of **RPO = 0** requires mechanisms ensuring no loss of committed data when switching to the recovery system, such as synchronous replication / quorum commits appropriate **within the protected failure domain**, along with fencing and application consistency. Simply backing up frequently or using asynchronous replication **does not guarantee RPO = 0**. Synchronous configurations also carry latency and availability costs that must be weighed with business owners.

## 3. Set Objectives by Business Impact, Not Resource Type

RTO/RPO should not be decided simply because a PVC is 1 TiB or because a backup tool has a 6-hour cron. Start with a **Business Impact Analysis (BIA)**: what happens when a function is down or recent data is lost?

### Questions to Ask Service Owners

1. **Which functions are critical?** Checkout, authentication, order lookup, reporting, admin systems?
2. **What is the impact of 5, 30, or 60 minutes of downtime?** Revenue, orders, partner commitments, internal operations?
3. **Which data can be regenerated from other sources?** Caches, search indexes, build files; how long does regeneration take?
4. **Which data cannot be regenerated?** Committed transactions, user edits, encryption keys, or third-party data received.
5. **Are there legal or contractual requirements?** Storage location, retention period, deletion rights, encryption, access control?
6. **Which incidents must be guarded against?** Accidental deletion, ransomware, bad releases, silent corruption, cluster loss, or full cloud account loss?
7. **Who has authority to declare acceptable data loss and approve failover?**

### Example Target Classification for an E-Commerce Platform

| Function / Data | Illustrative RTO | Illustrative RPO | Rationale |
| --- | --- | --- | --- |
| **Checkout and order status** | 30 minutes | 5 minutes | Critical transactional data and purchasing experience |
| **Login / identity** | 1 hour | 15 minutes | Difficult to use the system without authentication |
| **Catalog and product pricing** | 2 hours | 1 hour | Can sync from admin source; wrong prices still pose risk |
| **Search and index cache** | 4 hours | Rebuildable | Must measure reindex and source data download times |
| **Periodic summary reports** | 24 hours | 24 hours | Can be recomputed from raw transactions |
| **GitOps / IaC manifests** | 1 hour | Per commit schedule and repo copy | Restores system definitions; does not replace business data |

**All numbers are learning examples**, not default standards. Product owners, data owners, platform, and security must approve targets, specify scenarios, and evaluate costs. Overly aggressive targets increase requirements for replication, standby capacity, security, synchronization, and drills.

### Linking Objectives to Scenarios

A service may need multiple target rows:

| Scenario | What May Still Be Working | Primary Strategy |
| --- | --- | --- |
| **Single Pod failure** | Other replicas and durable data | Readiness, replicas, controllers, retries |
| **Single node failure** | Replicas on other nodes, storage/network | Anti-affinity/topology, capacity, and rescheduling |
| **Accidental ConfigMap/Secret deletion** | Application data may remain intact | GitOps/config backups, key access procedures |
| **Database corruption** | Cluster and Pods still run, but data is wrong | Restore to clean point, WAL/PITR, data reconciliation |
| **Entire cluster loss** | External database/object store may still exist | IaC, Kubernetes object backups, cluster bootstrap, traffic shift |
| **Zone/region or account loss** | Part of storage, KMS, registry, DNS may be lost | Copies in another failure domain, independent IAM, replication, and DR site |
| **Ransomware/backup deletion** | Backups under the same admin permissions may be affected | Immutable/offsite copies, separation of duties, restore drills |

RTO/RPO targets must specify the **scenario**. A design meeting a 30-minute RTO for a Pod crash may completely miss it when an entire region is lost.

## 4. Mapping the Scope of Data to Protect

Kubernetes resilience spans multiple layers; not everything is stored in **etcd** or inside a **PVC**.

~~~mermaid
flowchart TB
    U["User journey: checkout"] --> APP["Workloads: Deployment / Service / HPA"]
    APP --> K["Kubernetes config: manifests, CRDs, RBAC, Secrets"]
    APP --> D["Business data: DB, PVC, object storage, queues"]
    APP --> EXT["Off-cluster dependencies: DNS, KMS, IAM, registry, payments"]
    K --> BK["Config backups + GitOps / IaC"]
    D --> BD["Data-consistent backups + WAL / snapshots / versioning"]
    EXT --> BR["Backups of configs, permissions, and dependency recovery plans"]
    BK --> TEST["Restore drills and RTO/RPO verification"]
    BD --> TEST
    BR --> TEST
~~~

### 4.1. Kubernetes Resources

| Group | Examples | How to Store / Recreate? |
| --- | --- | --- |
| **Workload declarations** | Deployment, StatefulSet, DaemonSet, Job, CronJob | GitOps/IaC or versioned API object backups |
| **Traffic/network** | Service, Ingress/Gateway API, NetworkPolicy, DNS settings | Manifests, external LB/DNS/cloud configs, certificates |
| **Scheduling/availability** | HPA, PDB, ResourceQuota, LimitRange, affinity, topology | Manifests, sizing decisions, and node pool configs |
| **Storage mapping** | StorageClass, PV, PVC, VolumeSnapshot/VolumeSnapshotClass | Recovery config and metadata + actual volume data |
| **Security/identity** | ServiceAccount, RBAC, NetworkPolicy, admission policies | Manifests, cloud IAM mapping, KMS, and Secret re-issuance procedures |
| **Extensions** | CRDs, custom resources, operators, webhook configs | CRD/CR backups and compatible operator/webhook install order |
| **Cluster bootstrap** | Node pools, CNI, CSI, DNS, ingress controller, autoscaler | Versioned IaC and runbooks, network/cloud resources |

**etcd** contains Kubernetes API state, but does not contain all data written inside applications, off-cluster databases, or bytes on PVs. Even with an etcd snapshot, control plane recovery is not a simple "restore one namespace" action, especially when moving to a new cluster or managed Kubernetes.

**GitOps/IaC** helps recreate resource definitions, but you must consider:

- Has Git synced up to the desired point?
- Were emergency changes made outside Git recorded or synced?
- Were CRDs/operators installed at the **compatible version** before applying custom resources?
- Are external resources (DNS, load balancers, networking, cloud IAM) recreated when the cluster is lost?
- Are Git repos/registries/CI/CD accessible when the source region or account suffers an outage?

### 4.2. Durable Data vs. Rebuildable Data

| Where Data Lives | Preserved When Pod Is Replaced? | Protection Direction |
| --- | --- | --- |
| **Container writable layer** | Usually lost when container is replaced | Do not store durable data here |
| **emptyDir** | Lives for Pod lifecycle, lost when Pod is deleted | Use for temp/cache; verify ability to regenerate |
| **PVC/PV** | Can persist independently of Pod lifecycle | Snapshots, volume backups, database-native backups, check topology/access modes |
| **External managed database** | Independent of Pods; per DB service SLA/backups | Backup/PITR, replication, export if needed, restore tests |
| **Object storage** | Usually durable independent of Pods | Versioning, replication, retention/immutability, recovery testing |
| **Queue/stream** | Depends on retention, durability, and broker architecture | Replication, replay, checkpoints, metadata backups, and ordering |
| **Cache/index/search** | Usually rebuildable, though time-consuming | Back up based on rebuild cost; measure warm-up/reindex time |

Do not treat a **PVC as a backup**. A PVC is a storage request interface; if data inside is deleted or wrongly encrypted, a new Pod mounting the volume still sees corrupted data. Likewise, **replication** can replicate deletes or corruption to replicas; independent restore points must be kept.

### 4.3. Secrets, Certificates, and Encryption Keys

Evaluate separately:

- **Kubernetes Secrets:** can reside in API/etcd and appear base64-encoded when exported to YAML; base64 **is not security encryption**. Avoid dumping Secrets to plain files or logs in backup workflows.
- **KMS keys:** if backups are encrypted with a key that the standby cluster cannot access, data may be un-restorable even if the backup file is intact.
- **Credentials/tokens:** distinguish what needs to be restored versus what must be **re-issued** because it expired or was revoked after an incident.
- **TLS certificates, DNS, and registry credentials:** if missing, the app may be Running yet unable to serve.
- **External Secrets/Vault/secret operators:** manifests are only references; the secret store and external decryption/permission handoff must be protected outside the cluster.

**Do not write Secret values into documentation, tickets, or test logs.** Backups can contain sensitive data, so permissions, encryption, auditing, and recovery tests must be designed as part of recoverability.

### 4.4. Dependencies and Recovery Order

A good data inventory records the dependency order:

~~~mermaid
flowchart TD
    I["Cloud account / IAM / KMS / network"] --> C["Cluster + CNI / CSI / DNS"]
    C --> O["CRDs / operators / admission policies"]
    O --> S["Secrets / config / StorageClass / PVC"]
    S --> D["Database / queue / persistent data"]
    D --> A["Applications / Deployments / Services"]
    A --> G["Ingress / DNS traffic switch / synthetic tests"]
    G --> V["Transaction acceptance + RPO/RTO"]
~~~

This is a **reference** order, adjustable or parallelizable when dependencies allow. For example, an external database can be restored before a new cluster; some secrets must be ready before installing an operator; DNS/LB can be created earlier, but traffic is only shifted once backends reach readiness and data is reconciled.

## 5. Choosing Backup Strategies by Data Type

A Kubernetes backup tool can save API resources and support volume snapshots/backups depending on plugins, but it does not automatically understand business consistency for every database. Choose mechanisms at the right layer.

| Mechanism | Suitable For | Strengths | Limits to Verify |
| --- | --- | --- | --- |
| **GitOps/IaC** | Workload definitions, cloud resources, policies | Recreates desired state, reviewed and versioned | Lacks PV/DB data; secrets usually reside elsewhere |
| **Kubernetes object backup** | Namespace/resource/CRD metadata and some configs | Restores resources after accidental deletion or across clusters | Not equal to DB/PV backup; CRD/operator ordering must be handled |
| **CSI VolumeSnapshot** | Driver-supported volume data | Fast snapshots, can shorten restore point creation time | Consistency and survival across region/account loss depend on storage backend |
| **File-level volume backup** | Files on volumes and suitable apps | Can move data to an independent backup object store | Large scan/transfer speeds, consistency while files are written |
| **Database-native backup** | PostgreSQL, MySQL, distributed databases | Transaction-aware, log backups/PITR per database | Requires log retention, permissions, backup verification, and engine-matched restore |
| **Replication** | Maintaining standby or DR site replicas | Shortens failover, reduces data lag | Can propagate accidental deletes/corruption; does not replace backups |
| **Object versioning/immutability** | Files, artifacts, backup objects | Version recovery, reduces deletion/modification risk | Retention, permissions, and lifecycles must be configured properly |
| **Event replay/checkpoint** | Stream/event-driven workloads | Rebuilds state from event logs | Depends on retention, ordering, schemas, and unlost data |

### Crash Consistency vs. Application Consistency

Suppose a database is processing a transaction writing across multiple pages/volumes:

- **Crash-consistent snapshot** equals disk state at a point in time as after power loss; the database may need to replay journals/WAL at startup. It does not guarantee every business transaction completed or that multiple volumes share the exact same timestamp.
- **Application-consistent backup** coordinates with the engine to create a valid recoverable data point. For example, a PostgreSQL physical base backup with required WAL, or a logical dump at a consistent snapshot.
- **Multi-volume consistency** requires group synchronization or application coordination; taking separate snapshots of PVCs minutes apart does not automatically form an atomic multi-volume checkpoint.
- **Distributed transaction consistency** may require saving checkpoints, event ordering, offsets, and state outside the database.

**RPO must be based on consistent restorable points.** An existing snapshot does not mean the app can start; a running database does not mean balances/orders and downstream events are consistent.

### Point-in-Time Recovery (PITR)

PITR usually uses a **base backup** plus **continuous change logs** (e.g., PostgreSQL WAL) to recover to a valid timestamp. For low RPO targets, ensure:

1. Base backups are restorable and compatible with the engine/version.
2. The log chain is complete, ordered, and gap-free.
3. Archiving/replication lag is monitored; do not treat backup schedule frequency as total RPO.
4. You can select a timestamp **before corruption/accidental deletion began**, not just the latest point.
5. Capacity, download/replay duration, and business verification fit within RTO.
6. Procedures exist to identify transactions acknowledged to clients outside the restore point and reconcile them with business rules.

PITR mechanisms depend on the specific database and managed service; do not directly apply restore commands from one engine to another.

## 6. Backup Frequency, Retention, Independent Copies, and Immutability

### Selecting Schedules by RPO and Operability

Suppose checkout has **RPO ≤ 5 minutes**. If the system only takes **hourly** snapshots, you cannot promise a 5-minute RPO simply by retaining snapshots for 30 days. Another protection stream is needed, such as WAL archiving/replication with verified actual lag.

Sample policy:

| Data | Illustrative Protection Cadence | Illustrative Retention | Quality Controls |
| --- | --- | --- | --- |
| Transactional DB | Daily base backup + continuous WAL | Base/WAL per 30-day policy | Monitor WAL archive lag, periodic PITR restores |
| Document PVCs | Snapshots/backups per change rate and RPO | 30 days + compliance copies | Restore sample files, checksums, app readability |
| Manifests/CRDs | GitOps per change + periodic object backups | Per versions and org policy | Rebuild cluster/namespace in staging |
| Object storage uploads | Versioning and replication/independent copies | Per data lifecycle | Restore object versions, verify permissions |
| Cache/indexes | May omit backup if rebuildable | As needed | Measure reindex duration to verify RTO |

These numbers are for learning design only; real choices depend on BIA, cost, permissions, and data-loss scenarios. For data subject to regulatory deletion requests, backup retention must also account for privacy and deletion workflows.

### Backups Must Survive the Failure Domain

If an application and its backups reside on the same volume or in an account with shared delete permissions, physical failure or security incidents can destroy both. Evaluate:

- **Failure domain separation:** different node/zone/region or storage system outside the target incident scope.
- **Permission separation:** the account/workload writing backups lacks arbitrary permissions to delete or alter retention on critical backups; restore permissions are separately controlled.
- **Immutability / object lock:** prevents modification/deletion during retention when supported and configured properly.
- **Encryption:** encryption in transit/at rest, key management, and decryption capability in the DR environment.
- **Copy durability:** checksums, corruption detection, object integrity, and restore tests.
- **Duration:** retention/lifecycle long enough to detect and recover from **late-detected corruption**.

The multiple-independent-copies principle (e.g., 3-2-1) is a defense guideline, not a formula guaranteeing RPO/RTO. You must verify explicitly whether losing a region or cloud account destroys both backup access and decryption keys.

### Do Not Confuse Completed Jobs with Recoverable Data

A backup job showing **Completed** can still miss PVCs, skip custom resources, lack needed WALs, or hold an inconsistent snapshot. Therefore, three types of checks are needed:

1. **Backup control plane:** scheduled jobs run without errors, have metadata, and backup age stays within thresholds.
2. **Integrity:** size, checksums, object inventory, continuous log streams, usable plugins and keys.
3. **Restore verification:** actually restore into an isolated environment, read data, and run business tests.

## 7. Designing a Recovery Plan Tied to RTO

A grounded RTO needs a **critical path** and timings measured from drills.

Suppose checkout needs a 30-minute RTO upon primary cluster loss. Proposed runbook:

| Stage | Assumed Duration | Conditions |
| --- | ---: | --- |
| Detect degradation and page right on-call | 3 minutes | Reliable SLIs and alerts |
| Determine scope, select DR plan | 4 minutes | Permissions and approvers ready |
| Provision/verify standby environment | 7 minutes | IaC, quotas, node pools, images, KMS prepared |
| Restore DB and required states | 12 minutes | Recent data/backup available, sufficient restore throughput |
| Start workloads and shift traffic | 6 minutes | Valid DNS/LB/Ingress, readiness, topology |
| Verify transactions and close failover step | 5 minutes | Synthetic checkout, data reconciliation, error rate |

The assumed sequential total is **37 minutes**, meaning it **fails** the 30-minute RTO if everything must run serially. To hit the target, you can pre-provision a standby cluster, run provisioning in parallel with data restore, reduce data transfer time, automate verification, and re-measure. **Do not report "RTO met" just because a design table adds up nicely**; results must come from drills.

### Recovery Must Prioritize Functions

When a system comprises checkout, notifications, reporting, and a data warehouse:

- Prioritize minimal dependencies so users can **confirm orders** accurately.
- Identify components that can **temporarily degrade** without losing consistency: e.g., delayed reports, emails sent later via a durable queue.
- Avoid starting dependent consumers before data/offsets are synchronized; that can cause duplicate processing and wrong notifications.
- Require **idempotency keys** and reconciliation if the payment gateway already confirmed payment while the database was restored backward in time.
- Distinguish **minimum viable service** (RTO) from **full restoration of all features** (which may have another target).

### Failover and Failback

**Failover** shifts workloads/traffic to a healthy site. **Failback** returns the service to the original site after verifying data and safety. This is not just changing DNS:

- **Fencing/quorum:** must prevent two database writers from accepting writes concurrently during network partitions or if the old primary unexpectedly returns.
- **Sessions and caching:** locally stored session data may be lost; use a shared session store or accept logouts per business rules.
- **DNS TTL, LB, certificates, hostnames, and NetworkPolicies:** must already be tested on the alternate traffic path.
- **KMS, registry, and service endpoints:** the DR site must be able to pull images and decrypt data.
- **Failback:** must clarify the authoritative data source, reverse replication, rollback plan, and handling of event skew.

A DR plan that merely says **"kubectl apply all YAML"** usually misses the conditions that determine RTO and data correctness.

## 8. Kubernetes Backup Policy Example with Velero

**Velero** is a popular solution for backing up/restoring Kubernetes API resources and supporting volume data via snapshot/backup mechanisms when configured. It is **not a default Kubernetes component**; the example only illustrates turning goals into policies. Before use, a compatible Velero installation, valid BackupStorageLocation, credentials, and matching plugins/CSI/data movers are required.

### Illustrative Schedule for Namespace Metadata

~~~yaml
apiVersion: velero.io/v1
kind: Schedule
metadata:
  name: shop-objects-every-6h
  namespace: velero
spec:
  schedule: "0 */6 * * *"
  template:
    includedNamespaces:
      - shop
    storageLocation: default
    ttl: 720h0m0s
    snapshotVolumes: false
~~~

Meaning:

- Runs **every 6 hours** per the cron schedule used by the system; check scheduler timezone in the real environment.
- Selects only the **shop** namespace. Cluster-scoped resources, cross-namespace dependencies, or excluded resources may not be included depending on actual configuration.
- **snapshotVolumes: false** explicitly states this example **does not ask Velero to snapshot volumes**. This is only a **resource/object backup** within the installed Velero's capabilities, and **cannot be used as proof that PVC/database data is protected**.
- **ttl: 720h0m0s** specifies backup lifespan in Velero's policy, not replacing retention/immutability on the underlying object storage.
- **storageLocation: default** is an illustrative name; the BackupStorageLocation must exist and be confirmed usable.

**The 6-hour frequency in this example does not meet a 5-minute RPO for checkout data.** To meet the data RPO, add database-native backup/PITR policies or an equivalent consistent mechanism. Do not rely on API-object backups to infer that the DB is backed up.

### Checking Status Before Trusting Backups

~~~bash
# Read-only: verify Velero CRDs and operational data if authorized
kubectl api-resources --api-group=velero.io
kubectl -n velero get schedules
kubectl -n velero get backups
kubectl -n velero get backupstoragelocations
kubectl -n shop get deployments,statefulsets,persistentvolumeclaims
~~~

Not every cluster has Velero; if CRDs do not exist, that is an environment boundary, **not a conclusion that the cluster has no backups**. Provider backups, database operators, or other chosen mechanisms may be used.

In production, dashboards/alerts are needed for **backup age, failed/partially failed backups, volume data coverage, restore failures, retention, backup storage accessibility, and keys**. When using Velero volume snapshots/file-system backups, verify the exact type of backup data handled by plugins, excluded volumes, and cross-cluster or cross-region restore capability.

## 9. Asset Inventory and Evidence via Read-Only Kubernetes Commands

Investigate the existing data scope before claiming the entire workload is protected.

~~~bash
# Verify context before collecting
kubectl config current-context
kubectl -n shop get deployments,statefulsets,daemonsets,cronjobs
kubectl -n shop get services,ingresses,networkpolicies
kubectl -n shop get persistentvolumeclaims
kubectl -n shop get serviceaccounts,roles,rolebindings
kubectl -n shop get configmaps
kubectl get storageclasses
kubectl get volumesnapshotclasses
~~~

Depending on the cluster, the **VolumeSnapshotClass** API may not be installed or readable; record observation gaps. Do not dump **Secret** contents to terminals or files due to credential exposure risks. To see which Secrets are referenced, review manifests in authorized repositories or secret manager configs without copying secret values.

For StatefulSets/volumes:

~~~bash
kubectl -n shop get statefulsets -o wide
kubectl -n shop get pvc -o wide
kubectl -n shop describe pvc PVC_NAME
kubectl get persistentvolumes
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

**PVC_NAME** is a placeholder only. From **PV reclaimPolicy, StorageClass, CSI driver, node affinity, and volume zone**, identify risks when losing a namespace, node, zone, or cluster. Do not infer that **reclaimPolicy: Retain** means data is backed up; it only describes behavior toward the PV when a PVC is deleted under corresponding conditions.

### Data Inventory Template

| Field to Record | Example checkout-api | Characteristics to Verify |
| --- | --- | --- |
| **Business owner / platform owner** | Checkout team / Platform team | Who approves targets and owns recovery? |
| **Dataset/asset** | Orders DB, invoice export PVC, checkout manifests | Where does data live and who manages it? |
| **Criticality** | Critical / Can recover later | Consequences of loss or corruption |
| **Recovery scenario** | DB corruption / cluster loss / accidental delete | Which scenario is it protected against? |
| **RTO / RPO** | 30 minutes / 5 minutes for DB | Were targets approved by the owner? |
| **Backup mechanism** | DB PITR / snapshot / GitOps | Does it support consistency? |
| **Last recoverable point** | Verified timestamp | Are there lag and gap alerts? |
| **Retention / location** | 30 days / standby region | Independent failure domain and permissions? |
| **Encryption / key owner** | Organizational KMS | Is the key usable at the DR site? |
| **Restore evidence** | Drill ID, restore point, checksum results | Has usability of the data been proven? |

A system with multiple data sources needs an **inventory per dataset**, avoiding claims like "whole cluster 5-minute RPO" when a queue or external object storage only recovers to the previous day.

## 10. Recovery Procedure: From Triage to Application Verification

### Runbook for Cluster Loss or Checkout Data Incident

**Step 1 — Declare incident and freeze assumptions**

- Record timestamps, customer symptoms (5xx, latency, failed payments), cluster/namespace, and blast radius.
- Distinguish Pod/network errors from data corruption, accidental resource deletion, PVC corruption, or cloud region loss.
- Identify **when unavailability started** for RTO and **when data became corrupted/lost** for RPO.
- Ensure technical and business owners share visibility into potential data loss; control changes that could overwrite evidence.

**Step 2 — Select strategy by failure domain**

- Pod/node error: prioritize **self-healing, rescheduling, rollback, or capacity** if underlying data remains consistent.
- Manifest/CRD error: restore from Git/IaC/API resource backups after verifying versions and dependencies.
- Data corruption: determine the **clean data point before the error occurred**, select PITR/snapshot, and prepare reconciliation.
- Cluster/zone/region loss: provision DR environment via IaC, verify keys/network/quotas, restore assets in order, and shift traffic.
- Compromise: trigger security incident, preserve evidence, use **trusted independent backups**, rotate permissions and keys per procedure before opening traffic.

**Step 3 — Prove backup usability**

- Backup belongs to the right dataset, has a consistent timestamp, and compatible engine and manifest/CRD versions.
- Connectivity and permissions to backup storage work at the DR site.
- Encryption keys, credentials, metadata, and required WAL/changelogs are intact.
- Integrity verified and at least partial data restorable in an isolated environment.
- Clean point meets target RPO; otherwise report the **expected data loss window** and seek business decision per procedure.

**Step 4 — Restore by dependency**

- Provision/verify IAM, DNS, networking, cluster, CNI/CSI, node pools, and quotas.
- Install required CRDs/operators before dependent CRs and workloads.
- Restore Secrets/configs and storage mappings per permissions, ensuring keys or secret values are not exposed.
- Restore databases, replay WAL if needed, then reconcile transactions/checkpoints.
- Deploy Deployments/StatefulSets/Services, wait for readiness, check EndpointSlices.
- Shift traffic via LB/DNS/gateway per failover plan; monitor client reconnects and retries.

**Step 5 — Accept based on user experience**

- Run **safe synthetic transactions** externally, e.g., simulated checkout without real payment charges.
- Check HTTP/gRPC error rates, latency, Ready replicas, and saturation.
- Confirm schema/database migrations, order data, event offsets, and no duplicate operations.
- Measure **actual RTO** and **actual RPO** per agreed start and recovery points; record if targets were missed.
- Monitor post-failover, determine failback actions, and update the incident timeline.

### The Runbook Must State Who Holds Permissions

| Task | Example Owner | Required Permissions |
| --- | --- | --- |
| Declare incident and decide targets | Incident commander / business owner | Confirm impact level and accept risk |
| Provision DR cluster and network | Platform / cloud team | IaC, cloud IAM, DNS/LB permissions |
| Decrypt or reissue secrets | Security / key owner | Controlled KMS/secret manager access |
| Restore database/PVC | DBA / data platform | Backup storage, storage controller, engine permissions |
| Deploy workloads | App/SRE | GitOps/CD and Kubernetes RBAC permissions |
| Verify transactions and reconcile | App owner / business operations | Controlled read access to sample data |
| Failback and close incident | Incident commander + owners | Approvals and audit trail |

With managed Kubernetes, the provider may be responsible for restoring the **control plane service** per contract; the customer team still owns data/application recovery processes and the ability to recreate the cluster. Do not assume access to the provider's etcd snapshots.

## 11. Safe Lab: Measuring RTO/RPO on Test Resources

Execute the lab in a **dedicated namespace** on an authorized cluster, preferably staging or a lab cluster. Do not delete production backups, modify real namespaces, or test corruption on business databases.

### Part A — Create a Test Dataset and Record Timestamps

Create a namespace and two simple ConfigMaps. They act as **application state metadata** to test the backup/restore path, **not transactional database data**.

~~~bash
kubectl create namespace recovery-lab
kubectl -n recovery-lab create configmap demo-state \
  --from-literal=order-sequence=100 \
  --from-literal=release=v1
kubectl -n recovery-lab get configmap demo-state -o yaml
~~~

**Record** the data creation timestamp T0 (in a consistent timezone), namespace name, object kind, and the value **order-sequence=100**. If the namespace already exists or holds non-lab resources, do not run create/delete commands until ownership scope is verified.

### Part B — Create a Backup Point If an Appropriate Tool Exists

If the cluster has **Velero** configured and permitted for lab use, you can create a **Backup** containing only ConfigMaps in the test namespace:

~~~yaml
apiVersion: velero.io/v1
kind: Backup
metadata:
  name: recovery-lab-objects
  namespace: velero
spec:
  includedNamespaces:
    - recovery-lab
  includedResources:
    - configmaps
  storageLocation: default
  ttl: 24h0m0s
  snapshotVolumes: false
~~~

Save as **recovery-lab-backup.yml** on the lab machine, verify the **BackupStorageLocation** and permissions before applying. If no backup tool is installed, use an organization-approved alternative; **do not install extra operators/CRDs onto a shared cluster just to run a lab**.

~~~bash
kubectl apply -f recovery-lab-backup.yml
kubectl -n velero get backup recovery-lab-objects -o yaml
~~~

Wait until the backup actually becomes **Completed** and confirm the saved items; with Velero CRs, merely seeing the Backup resource exist is not enough. Record the **consistency timestamp T1** from the tool's metadata/logs; do not treat the moment `kubectl apply` ran as the time data became protected.

### Part C — Introduce Post-Backup Changes to Measure RPO

Once the backup finishes, modify the **ConfigMap in the lab namespace**:

~~~bash
kubectl -n recovery-lab patch configmap demo-state \
  --type=merge -p '{"data":{"order-sequence":"105","release":"v2"}}'
kubectl -n recovery-lab get configmap demo-state -o yaml
~~~

Record T2 and the new values. Now simulate the scenario: **right after T2, data becomes corrupted and must revert to the T1 copy**.

For this simple lab, you can create a **Restore** from the backup into a **different target namespace** to avoid overwriting source resources:

~~~yaml
apiVersion: velero.io/v1
kind: Restore
metadata:
  name: recovery-lab-check
  namespace: velero
spec:
  backupName: recovery-lab-objects
  includedNamespaces:
    - recovery-lab
  includedResources:
    - configmaps
  namespaceMapping:
    recovery-lab: recovery-restore-lab
~~~

Create a dedicated target namespace before restoring (to control scope and permissions) and save the file **recovery-lab-restore.yml**:

~~~bash
kubectl create namespace recovery-restore-lab
kubectl apply -f recovery-lab-restore.yml
kubectl -n velero get restore recovery-lab-check -o yaml
kubectl -n recovery-restore-lab get configmap demo-state -o yaml
~~~

**Expected:** when Velero restores successfully and supports namespace mapping, the ConfigMap in the target namespace holds the old value **order-sequence=100** from the backup. If restore fails, inspect Restore status, warnings/errors, backup contents, namespace mapping, and permissions; do not modify production resources to "retry".

**Measured RPO in the lab:** T2 − T1 using confirmed consistency timestamps, where T2 is the simulated data loss time. **Measured RTO:** time when recovery is confirmed in the target namespace minus simulated incident start time. Because there is no real application, this only measures **ConfigMap recovery**, not checkout or PVC/database RTO.

### Part D — Analyze Lab Gaps

Answer with evidence:

1. If backups run **every 6 hours** while checkout RPO is **5 minutes**, what mechanism is needed to protect the DB?
2. Does restoring the ConfigMap guarantee **PVCs or transactional data** remain intact? Why?
3. If backups reside in the same account and an attacker has delete permissions, how do you protect the copies?
4. If the DR cluster lacks a KMS key or network route, what happens to RTO?
5. Why restore into an isolated namespace and check transactions before shifting DNS?
6. If the backup at T1 already held corrupted data and the issue was only detected at T2, how must the data point be chosen?

When finished, **only delete the two lab namespaces if created by this lab and verified to contain no other data to keep**. Test Backups/Restores should be cleaned up per backup tool policy and retention; do not delete or alter any production backups.

~~~bash
kubectl delete namespace recovery-lab
kubectl delete namespace recovery-restore-lab
~~~

## 12. Case Study: Pods Recovered Successfully, Orders Lost

**Hypothetical scenario:** checkout-api has four replicas spread across two zones. PostgreSQL runs off-cluster as a managed service. Operations has nightly Kubernetes resource backups and hourly database snapshots, but has never tested recovery.

At **14:07**, a bad migration deletes a batch of recently written transactions. Kubernetes quickly recreates failing Pods; all Pods return to Ready at **14:11**. Still, the API cannot process checkout due to inconsistent data. The team picks the latest database snapshot at **14:00**, restores the database, and shifts traffic at **14:42**.

**Analysis:**

- Counting incident start from **14:07**, time until verified functional recovery at **14:42** is **35 minutes**. Against a 30-minute RTO, **missed**.
- The latest snapshot restores to **14:00**, meaning **7 minutes of data** may be lost before the incident. Against a 5-minute RPO, **missed**; transactions between 14:00–14:07 must be reconciled rather than silently accepted.
- Nightly Kubernetes API backups do not resolve database data.
- Pods Ready at 14:11 is not the RTO end point because transactions had not recovered.
- If PostgreSQL had full **PITR** and selected a clean point right before the migration, data loss could be reduced compared to an hourly snapshot; WAL chains, corruption timestamps, and data validity must be verified.
- If the payment provider already processed transactions during the lost window, **reconciliation** between payment events and the restored DB is required to avoid double charges or duplicate orders.

### Improvements to Add to the Backlog

| Issue | Measure | How to Verify Effectiveness |
| --- | --- | --- |
| Hourly DB snapshots fail 5-minute RPO | Add PITR/WAL archiving and lag monitoring | Restore to chosen point, measure data delta |
| Late corruption detection | Business alerts, migration guards, and auditing | Simulate bad migration in staging |
| Restore took 35 minutes | Pre-provision partial DR, automate restore/validation | Drill with near-production data size |
| Missing reconciliation with payment provider | Idempotency keys, event ledger, recovery reconciliation | Check orders/transactions before and after restore |
| Backups share permission domain with cluster | Immutable/offsite copy and separate keys/access | Drill restore without access to primary cluster |
| No owner to decide recovery point | Incident commander + data/business owner | Runbook clearly states approval authority and loss bounds |

This scenario demonstrates that **a restore can be technically correct yet fail business objectives**. A complete RTO/RPO assessment must measure duration, clean data points, and the ability to resume valid transactions.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Equating multiple replicas or PVs with backups | Accidental deletion/corruption still propagates to primary data | Have independent restore points and test restores |
| Writing "5-minute RPO" because a cron runs every 5 minutes | Job failures, lag, or older consistency points | Measure actual **last recoverable point** |
| Measuring RTO until Pods are Running | Users still get 503 or wrong data | Measure until synthetic transactions and business acceptance |
| Backing up Kubernetes objects without backing up DB/PVC | YAML restores, data is lost | Inventory datasets and choose dedicated mechanisms |
| Treating volume snapshots as proof of app-consistency | Databases may need WAL or checkpoints | Use engine-aware backups and test consistency |
| Assuming replication replaces backups | Corruption/accidental deletes propagate | Maintain PITR and independent, immutable copies |
| Storing backups in the same zone/account as primary data | Shared outage destroys both | Choose separate failure domains and permissions |
| Not managing KMS for encrypted backups | Backups exist but cannot be decrypted | Test key access in the DR site |
| Retention too short | No clean point when corruption is detected late | Tie retention to detection latency and regulations |
| Relying on managed control plane SLAs to protect PVCs | Application data has no backup | Define shared responsibility accurately |
| Testing restores by overwriting production data | Expands blast radius and destroys evidence | Restore into isolated environments/namespaces |
| Forgetting CRDs, webhooks, DNS, registry, or cloud IAM | Data restores but apps fail to start | Dependency inventory and restore ordering |
| Skipping data reconciliation when payments succeeded | Duplicate transactions, lost orders, wrong balances | Idempotency, ledgers, and post-restore reconciliation |
| Not drilling with realistic data sizes | Overly optimistic RTO estimates | Measure restore throughput at representative scale |
| Monitoring only backup job Completed | Misses empty backups, plugin errors, missing WAL logs | Restore drills and integrity checks |

## 14. Acceptance Checklist for RTO, RPO, and Protection Scope

A complete recovery plan must answer:

- **Objectives:** RTO/RPO have owner approval per journey and scenario; distinguish minimal RTO from full recovery.
- **Inventory:** lists Kubernetes resources, CRDs/operators, PVCs, DBs, queues, objects, Secrets/KMS, DNS, registry, cloud IAM, and dependencies among them.
- **Data classification:** separates critical, rebuildable, and sensitive data; specifies retention and allowed storage regions.
- **Backups:** appropriate consistency mechanisms, frequencies, WAL/PITR or snapshots, independent copies, and immutability policies.
- **Evidence:** monitors backup age, last recoverable point, checksums/integrity, backup failures, missing volume coverage, and decryption capability.
- **RTO:** runbook with owners, permissions, restore order, stopwatch milestones, DR site provisioning, traffic cutover, and business acceptance.
- **RPO:** able to compute actual data loss, select clean points, and reconcile events/transactions with off-cluster systems.
- **Security:** properly separated backup/restore permissions, keys usable in DR, auditing, and zero exposed secrets.
- **Drills:** restore into isolated environments with representative data, recording durations, data timestamps, encountered errors, and updated lessons.
- **Operations:** dashboards/alerts aligned with RTO/RPO, on-call, escalation, failback/fencing, and scheduled reviews periodically or after architecture changes.

**Core principle:** Kubernetes can recreate **desired workloads**, but the organization must explicitly define **which data is protected, how much data loss is acceptable, and how fast the service must recover**. RTO/RPO only become meaningful operational commitments when backed by incident scenarios, consistent backups, complete dependencies, and measured restore drill results.
