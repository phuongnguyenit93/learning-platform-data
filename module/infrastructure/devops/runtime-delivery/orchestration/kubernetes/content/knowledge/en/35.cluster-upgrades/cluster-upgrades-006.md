# Backing Up State and Preparing Recovery Plans Before Changes

Before upgrading Kubernetes, changing CNI, updating admission webhooks, or modifying storage configurations, a more important question than "do we have a backup file?" is: **if the change fails, which components can we recover, to what point in time, within what duration, and with how much data loss?** An etcd snapshot can rescue orchestration state, yet carries zero bytes from inside PVCs; a YAML backup can recreate a Deployment, yet does not necessarily restore Secrets, encryption keys, CRDs, and network configs. Complete backups must be paired with a **verified recovery procedure**.

This lesson belongs to the **Cluster Upgrades** chapter of the Kubernetes module: from Pods, Deployments, Services, scheduling, RBAC, and autoscaling to deployment, monitoring, and troubleshooting under **desired-state** principles. Here we focus on pre-change preparation, gathering evidence of current state, choosing backup mechanisms matching the cluster model, and rehearsing recovery paths so you never have to learn how to restore in the middle of a production outage.

> **Scope:** the read and inspection commands in this lesson support planning. Operations such as etcd restore, membership changes, encryption key rotation, deleting/rebinding PVCs, or rebuilding a control plane must follow platform runbooks with proper permissions and controls. Do not apply examples verbatim to production clusters.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify data requiring protection into **control plane state**, **declarative configuration**, **application data**, and **external dependencies**.
2. Explain what an etcd snapshot captures, what it omits, and why a successful snapshot alone does not confirm recoverability.
3. Distinguish between backups, replication, high availability (HA), rollbacks, restores, and disaster recovery (DR).
4. Define RPO/RTO and build a consistent backup plan for stateless and stateful workloads.
5. Prepare inventories, version/skew checks, access permissions, encryption keys, backup storage, and pre-change go/no-go criteria.
6. Describe procedures to recover etcd/control plane, rebuild clusters from GitOps/IaC, and restore PVCs/databases safely.
7. Build a preflight checklist, practice validating backups, and design measurable recovery drills.

## 2. First Identify Which "State" Needs Backing Up

Kubernetes involves multiple layers of state. They interact, yet rely on different recovery mechanisms.

| Layer | Examples | Typical Source of Truth | Primary Protection Strategy |
|---|---|---|---|
| **API/orchestration state** | Deployments, Pods, Services, EndpointSlices, ConfigMaps, Secrets, Leases, RBAC, CRDs, and custom resources | etcd behind kube-apiserver | etcd snapshot or API-level resource backup; depends on cluster model |
| **Declarative configuration and cluster provisioning** | Manifests, Helm values/charts, Kustomize overlays, Terraform, kubeadm config, policies, versions | Git, registries, IaC state, pipelines, and ops docs | Version control, artifact pinning, backing up IaC state, keys/credentials, and runbooks |
| **Application data** | Databases, persistent queues, user files, PV/PVCs, object storage | Dedicated DB/storage systems; CSI or external services | Volume snapshots, app-consistent backups, transaction logs, replication, and restore drills |
| **Dependent services, secrets, and keys** | KMS keys, encryption-at-rest config, CAs/certificates, DNS, registries, identity, secret managers | Infrastructure provider or org tooling | Platform backups/custody, multi-region copies, restore permission checks |
| **Operational evidence** | Cluster metrics, audits, change logs, SLOs, Node/zone inventories | Monitoring, logging, change management | Adequate retention, exporting key evidence, and recording timestamps |

**An etcd snapshot protects only etcd state at capture time.** It does not back up container images, data inside PVs, external databases, Node disk contents, provider DNS, or KMS keys stored outside etcd. Conversely, GitOps declares many resources, yet does not always hold runtime statuses, Secrets, or application data.

### Protection Layers Diagram

```mermaid
flowchart TB
    Change["Change: upgrade / CNI / policy / storage"] --> Plan["Runbook and recovery milestones"]
    Plan --> A["Control plane state<br/>etcd snapshot / API backup"]
    Plan --> B["Desired configuration<br/>Git / Helm / IaC state"]
    Plan --> C["Application data<br/>DB backup / CSI snapshot / logs"]
    Plan --> D["Dependencies & credentials<br/>CA / KMS / registry / DNS"]
    A --> Test["Restore drill in isolated environment"]
    B --> Test
    C --> Test
    D --> Test
    Test --> Gate["RPO / RTO / integrity criteria"]
```

A recovery plan is trustworthy only when all four main branches are tested together in a scenario meaningful for the live system.

## 3. Distinguishing HA, Replication, Backup, Rollback, and Restore

| Concept | Purpose | What It Does Not Solve |
|---|---|---|
| **HA** | Maintain service when a component fails, e.g., control plane and etcd with quorum | Does not undo accidental deletions or replicated bad deployments |
| **Replication** | Maintain near-sync data copies, potentially supporting failover | Can replicate corrupted data, accidental deletes, or bad changes |
| **Backup** | Retain one or more recoverable data points, typically under retention | Does not guarantee restore works until tested; does not shift traffic |
| **App/config rollback** | Revert to a previous artifact/manifest or version within compatibility limits | Does not necessarily roll back data schemas, API versions, or control-plane binaries |
| **Restore** | Load data from a backup point back into the system | May lose updates occurring after the backup; must consider consistency |
| **DR** | Recover service capacity after major outage per RTO/RPO | Requires people, permissions, docs, data, infra, and routing; backup is just one piece |

**"Reverting to an older Kubernetes version" is not a guaranteed reversible action.** Upgrades can alter schemas, etcd versions, CRDs, CNI, or storage state. Downgrading Kubernetes, merely swapping control-plane image tags, or loading an old snapshot onto a live cluster may be unsupported. When planning, prepare a **roll-forward** path (fixing forward) alongside explicit conditions for rollback/restore.

## 4. RPO and RTO Drive Backup Schedules

Two core metrics:

- **Recovery Point Objective (RPO):** acceptable data loss measured in time. For example, a 15-minute RPO means that in the designed scenario, at most roughly the last 15 minutes of data may be lost.
- **Recovery Time Objective (RTO):** maximum desired time to restore service after an outage, including detection, decision-making, infra provisioning/repair, data loading, routing, and verification.

The RPO of **Kubernetes configuration** may differ from the RPO of **transactional data**. Taking an etcd snapshot every 24 hours does not meet a goal of recovering objects modified 10 minutes ago, and hourly PV snapshots may still fail to achieve RPO 0 for a continuously writing database.

Illustrative enterprise-defined targets table:

| Item | Hypothetical Target | Verification Method |
|---|---|---|
 API object recovery after control plane failure | RPO 30 min, RTO 2 hr | Restore verified snapshot + reconcile workloads + time trial |
 Order database recovery | RPO 5 min, RTO 1 hr | Consistent DB backup + transaction logs/replica + replay/transaction test |
 GitOps config recovery | RPO near saved merge point, RTO per pipeline | Rebuild staging cluster from pinned commit/tag |
 HTTP serving capability recovery | RTO 45 min | End-to-end test across Service/Ingress, dependencies, and data |

These are **illustrative numbers only**, not default Kubernetes or etcd SLAs. RTO/RPO must be approved by the business, recorded in runbooks, and **measured through drills**, rather than inferred from the runtime of a single `snapshot save` command.

### Preliminary Estimation Formula

```text
Actual RTO ≈ detection time
           + assessment/authorization time
           + infra rebuild or repair time
           + data restore time
           + verification and traffic-shift time
```

These components can overlap, so summing them is a conservative planning model; real RTO must be measured via drills. With discrete backups, the age of the latest recovery point contributes to **maximum data loss**, whereas log shipping/replication/PITR mechanisms can make RPO smaller than the interval between two snapshots.

## 5. Pre-Upgrade Inventory

Before thinking about restores, record a **known-good state** for comparison:

1. **Cluster and versions:** provider/self-managed, API endpoint, API Server/kubelet/kubectl versions, feature gates, runtime, CNI, CSI, DNS, ingress.
2. **Control plane:** API Server count, etcd membership/quorum, AZ topology, health, disk space/latency, certificates, and encryption-at-rest configuration.
3. **Workloads:** namespaces, controllers, Available replicas, PDBs, HPAs, Pending Pods, active rollouts, health checks/SLOs.
4. **API extensions:** CRDs + CRs, APIServices, admission webhooks, cert-manager/operators, policy engines, conversion webhooks.
5. **Data:** PVCs/PVs, StorageClasses, VolumeSnapshotClasses, volume topology, DB/queue backups, log backups, and replication lag.
6. **Configuration sources:** GitOps commits/tags, Helm chart versions/values, image digests, IaC state, and cluster parameters.
7. **Dependencies:** DNS, load balancers, registries, secret managers, KMS keys, identity providers, offsite backup access.
8. **Operations:** maintenance window, blast radius, executor/verifier roles, communication channels, go/no-go criteria, and recovery plan.

Useful **read-only** commands while the API remains responsive:

```bash
# Ensure context points to the right cluster.
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

# Check API, workload health, and disruption constraints.
kubectl --request-timeout=10s get --raw='/readyz?verbose'
kubectl -n demo get deployments,statefulsets,daemonsets
kubectl -n demo get pods -o wide
kubectl -n demo get pdb,hpa

# Check storage layer and API extensions.
kubectl get storageclasses
kubectl -n demo get pvc
kubectl get crd
kubectl get apiservices
```

Replace `demo` with your actual namespace. On large clusters or under API load, avoid running `kubectl get all -A` in loops. Outputs can contain sensitive details; store only necessary inventory items in access-controlled repositories. Never treat a screenshot of one `kubectl get` call as your sole backup.

## 6. What Does an etcd Snapshot Protect?

In common Kubernetes deployments, **etcd stores API state**. An etcd snapshot captures committed key-values up to the snapshot's revision, enabling restoration of control-plane state to a prior point in time.

It can contain:

- Kubernetes objects and metadata stored in etcd, including Deployments, StatefulSets, Services, ConfigMaps, Secrets, RBAC, CRDs, custom resources, and their statuses.
- Valid writes made by controllers/operators via the API, not merely user-authored manifests.
- Sensitive configurations stored in Kubernetes Secrets; protecting a snapshot is equivalent to protecting cluster-wide privileges.

It does **not** contain:

- Actual filesystem data inside PVCs/PVs, blob/object storage, or external databases.
- `kube-apiserver`/kubelet binaries, packages, OS, host network configs, and plugins installed outside Kubernetes.
- Decryption keys/identities outside etcd, such as encryption provider config files, KMS keys, or IAM credentials in external services.
- Container images in registries, released artifacts, or external DNS/Load Balancer configs.

### Online Snapshots vs. Copying Data Files

In self-managed clusters, `etcdctl snapshot save` via the client API is the standard way to capture an online snapshot consistent with etcd semantics. `etcdutl snapshot status` inspects snapshot metadata. Arbitrarily copying a live etcd data directory or just copying `member/snap/db` is not equivalent to a verified online snapshot; WAL and metadata inconsistencies can break recovery.

Offline backups from the data directory must follow version-specific documentation and member-stop conditions. Never stop multiple voting members for a "synchronized backup" if doing so breaks quorum.

## 7. Self-Managed Cluster etcd Backup Example

This section illustrates an **intentional workflow** for operators holding etcd admin rights. On managed Kubernetes, providers may hide endpoints, credentials, or direct `etcdctl` access; see Section 8.

### 7.1. Safe Preparation

Verify beforehand:

- Choose **a healthy etcd endpoint** with valid permissions and certificates reachable under infra policy.
- `etcdctl`/`etcdutl` versions compatible with the running etcd version.
- Confirmed leader/quorum, no second failing member leaving zero redundancy; sufficient free disk space where the snapshot is written.
- Encrypted, access-controlled storage destination with retention and a copy outside the failure domain; never store the sole copy on the same control-plane Node.
- Never print private keys, tokens, or snapshot contents to terminals/chats/tickets; avoid leaking sensitive values in shell history.

### 7.2. Sample Procedure

Assume CA/certificate files and snapshot paths are prepared in a trusted shell. **All bracketed paths below are placeholders** and must reflect real architecture:

```bash
# Example for a self-managed environment with proper permissions and TLS.
# ETCDCTL_API=3 may be required on older etcd clients; for modern clients
# consult documentation for the exact version in use.

etcdctl \
  --endpoints=https://<etcd-endpoint>:2379 \
  --cacert=<path-to-ca.crt> \
  --cert=<path-to-client.crt> \
  --key=<path-to-client.key> \
  snapshot save <secure-backup-dir>/etcd-before-upgrade.db

# Read metadata only from the newly created snapshot.
etcdutl snapshot status \
  <secure-backup-dir>/etcd-before-upgrade.db \
  --write-out=table
```

**Syntax note:** `<...>` denotes variables to substitute, not literal copy-paste paths. On older releases, `etcdutl`/`etcdctl` syntax differs; use compatible binaries. If `snapshot save` errors or yields an empty file, halt and investigate—do not mark the backup complete.

Inspecting metadata confirms `HASH`, `REVISION`, `TOTAL KEYS`, and `TOTAL SIZE` (column names vary by version). **Checking hash/metadata does not prove restore succeeds**; you still must test restoring into an isolated environment.

### 7.3. Every Backup Needs an Operational Manifest

Record accompanying metadata in a controlled backup catalog, for example:

| Field | Details to Record |
|---|---|
 Backup ID | Unique identifier, never overwritten |
 Cluster ID / environment | Cluster ID and region/AZ; prevent staging/prod mix-ups |
 Timestamp | UTC timestamp, reporting timezone, and change window timestamp |
 Version | Kubernetes and etcd versions, cluster type, etcd deployment topology |
 Snapshot metadata | Hash, revision, size, save/status command results |
 Storage location | Encrypted store, offsite copy, retention/immutability |
 Data correlation | DB/PV backup points, application quiesce timestamp if applicable |
 Security | KMS key ID or custody reference, restore permissions, no plaintext secrets |
 Verification | Date of last restore drill, executor, duration, outcome |
 Procedure | Which runbook version and which change is being protected |

Maintain a full audit trail: who took it, which snapshot was used, whether it replicated to the restore target, and confirmation that it is **readable from the system performing the restore**.

## 8. Managed vs. Self-Managed Kubernetes: Different Control Boundaries

| Task | Self-Managed / kubeadm Cluster | Managed Kubernetes |
|---|---|---|
 Creating direct etcd snapshots | Typically executed by cluster ops with etcd credentials | Often completely hidden; use provider-supported backup/control-plane recovery |
 Controlling control-plane/etcd versions | Self-managed upgrades, quorum, and data directories | Provider dictates upgrade paths and HA/recovery mechanisms |
 Backing up resources/manifests | Self-designed via GitOps, API backups, IaC | Still required; providers do not necessarily protect all YAML/app configs |
 Backing up PVCs/DBs | Depends on CSI/backend/DB; requires separate backups | Still required, per volume/database service and matching backup tools |
 Gathering verification metadata | May use `etcdctl`, logs/metrics, and snapshots under admin access | Use provider console/API/metrics/audit depending on service |
 Recovering from control-plane failure | Member replacement/restore/control-plane bootstrap runbooks | Provider-supported process; may require provisioning a new cluster |

Do not assume "the provider backs it up" means you can restore to **any arbitrary point in time** or recover **every Secret/PVC** yourself. Verify current service terms: resource scope, frequency, retention, supported regions, access permissions, recovery time, costs, and exclusions. In managed environments, control-plane downgrades are often unsupported: in that case, the viable recovery path is usually **provisioning a new cluster** and restoring prepared configuration and data layers.

## 9. Backups via the Kubernetes API and GitOps/IaC

Etcd snapshots support restoring the state store as a whole. **Resource-level backups** or GitOps support selective recovery, building fresh clusters, and drift comparison.

Sources to store and version:

- **GitOps/IaC:** commits/tags, Helm chart versions, values, Kustomize overlays, Terraform state, provider configs, bootstrap parameters, and image provenance.
- **Cluster-scoped resources:** Namespaces, CRDs, ClusterRoles/ClusterRoleBindings, StorageClasses, PriorityClasses, webhook configurations, APIServices, and add-on configs.
- **Namespace-scoped resources:** Deployments, StatefulSets, DaemonSets, Services, Ingresses, NetworkPolicies, Roles/RoleBindings, ServiceAccounts, ConfigMaps, Secrets, and custom resources.
- **Resource ordering:** CRDs and conversion webhooks/operators must be ready before loading CRs; StorageClasses/CSI must be ready before restoring PVCs; ingress/Services need Ready backends.
- **API versions:** saved manifests/CRDs may use API versions removed in the target Kubernetes; check conversion compatibility before upgrading.

Never rely on `kubectl get all` as a full backup. It **does not list every resource type**; many RBAC objects, Secrets, PVCs, CRDs, or custom resources fall outside "all." When exporting YAML from the API, strip server-managed fields such as `status`, `resourceVersion`, `uid`, `managedFields`, and ephemeral fields before re-applying. Applying raw `kubectl get ... -o yaml` dumps onto a new cluster often errors out or corrupts desired state.

### Kubernetes Secrets and Encryption-at-Rest

`data` values in a Secret are typically only **base64-encoded**, not cryptographically protected when exported as YAML. Even when etcd uses encryption at rest, exports via the Kubernetes API return Secrets in easily decodable form. Never dump Secrets to stdout into CI logs or plain Git repositories.

If you restore an etcd snapshot without the matching **encryption provider config/keys**, the API Server will fail to decrypt encrypted data. Rotating KMS keys while older backups remain under retention also requires retaining decryption capability across the retention window. Manage keys and Secret backups under organizational secrets policy; never store keys right beside unprotected snapshots.

### Backing Up Controller/Operator State

For CRDs, CRs, and operators, backups cover more than user-created custom resources. Operators may rely on separate Secrets/ConfigMaps, external databases, finalizers, or remote resources outside etcd. Restoring controllers and CRs in the wrong order can trigger unintended reconciliation; consult each operator's restore docs. GitOps re-establishes desired state, **not external state**.

## 10. PVCs, PVs, and Databases: Application Consistency Matters More Than Snapshot Files

Stateful apps store data in PVs/PVCs, databases, or external systems. Upgrading CSI, StorageClasses, Node OS, volume provisioners, or shifting zones can directly impact that data.

### 10.1. Choosing Mechanisms by Data Type

| Data Type | Typical Protection | Verification Required |
|---|---|---|
 Transactional database | Native DB backups, transaction logs/PITR, replicas, and restore drills | Schema, tables/data, consistency, permissions, recovery point |
 Persistent filesystem | Storage backend snapshots/backups, copies in independent failure domains | Restore volume, remount, checksum/file integrity, app read/write |
 Object storage | Versioning, replication, retention/immutability, and service backups | Recover older objects, decrypt permissions, metadata |
 StatefulSet using PVCs | Per-volume data backups + StatefulSet identity/manifests | Pod ordinals, PVC mapping, topology, app/quorum |
 Queue/message broker | Broker-specific snapshot/replication/offset protection | No message loss or duplication beyond tolerance |

`VolumeSnapshot` is the Kubernetes API for volume snapshots via **CSI snapshot support**, provided the cluster has the snapshot controller, CRDs, `VolumeSnapshotClass`, and a supporting driver. A cluster lacking those components or backend support does not gain this capability automatically.

**Illustrative manifest** for PVC `db-data` in namespace `demo`; do not apply before verifying the driver/VolumeSnapshotClass and database state:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: db-pre-upgrade
  namespace: demo
spec:
  volumeSnapshotClassName: <snapshot-class-name>
  source:
    persistentVolumeClaimName: db-data
```

`<snapshot-class-name>` is a placeholder to replace with a real name. A point-in-time volume snapshot may be only **crash-consistent**, not guaranteeing transactions or data files were flushed as the database requires. For multi-volume databases or distributed transactions, use **application-consistent** mechanisms such as native backups, quiesce/flush, DB orchestration, or genuinely supported snapshot groups.

### 10.2. Read Commands to Check Storage Readiness

```bash
kubectl get storageclasses
kubectl -n demo get pvc
kubectl get pv

# Returns results only when snapshot CRDs are installed in the cluster.
kubectl get volumesnapshotclasses
kubectl -n demo get volumesnapshots
```

A `Bound` PVC does not guarantee data is backed up. A snapshot with `ReadyToUse=True` also does not prove the app can recover. Test provisioning a new PVC from the snapshot or restoring via your backup mechanism **in an isolated environment**, validate data, and clean up test resources properly.

### 10.3. Remember Topology and Reclaim Policies

Block storage PVs may be restricted to a single AZ; restoring a PV/PVC into another zone requires driver/backend support or data transfer. `ReadWriteOnce` access mode does not turn a volume into multi-cluster storage. When cleaning up test PVCs/PVs, check the reclaim policy: `Delete` destroys the backend volume, whereas `Retain` keeps data for manual handling. **Never delete real PVCs/PVs or alter reclaim policies to test backups.**

## 11. Coordinating Backups When Changes Span Multiple Layers

When modifying the control plane, CNI, or storage, changes across layers can desynchronize. For example, an etcd snapshot at `T1` holds newer PVC/Pod objects, while the latest database backup is from `T0` or a volume snapshot predates a schema migration. Restoring each layer to an arbitrary timestamp can leave the app running with metadata mismatched against data state.

```text
T0: application/DB backup with transaction logs and verified restore point
T1: etcd snapshot + inventory/Git commit + confirmed storage backup
T2: begin upgrade/configuration change
T3: error surfaces
T4: decide roll-forward, config rollback, or authorized restore
T5: verify API, controllers, storage, data, and business requests
```

With continuously writing systems, never promise **atomic snapshots across etcd and DB** without specialized coordination. Define a **recovery consistency point**, schema versions, and how Kubernetes state reconciles with application state. You may need schema freeze windows, brief write pauses, or PITR to align recovery points.

## 12. Where to Store Backups So They Survive Cluster Loss

A snapshot stored solely on the same Node/control-plane disk can be lost in the very outage you are guarding against. Design backup storage around risk:

1. **Failure domain independence:** copies on storage outside the Node/AZ; for cross-region DR requirements, store copies out-of-region and verify readability from the standby site.
2. **Encryption:** in transit and at rest, separate key management, test decryption permissions from the recovery environment.
3. **Least privilege:** only backup agents can write; restore access is tightly controlled; never expose plaintext Secrets or etcd snapshots to every pipeline.
4. **Retention:** keep multiple recovery points; factor in time to detect silent failures (e.g., a CRD deleted days before discovery) when sizing retention.
5. **Immutability / tamper protection:** use object lock/immutable backups or equivalent controls where appropriate; keep copies outside the IAM blast radius of potentially compromised systems.
6. **Integrity:** verify checksums, sizes, metadata, and download/decryption ability.
7. **Recoverability:** artifacts, binaries, CAs/KMS, and restore instructions must remain accessible even if the cluster API or primary GitOps fails.

Having **multiple copies across failure domains** helps, yet copy count never replaces restore testing. An encrypted backup whose decryption key is lost is just as unusable as having no backup.

## 13. Preparing Rollback vs. Preparing Restore

Before a change window, clearly identify which **return path** is genuinely supported.

| Change | Common Viable Rollback | When Is Restore or Rebuild Needed? |
|---|---|---|
 Deployment image/config | Revert to known-good image digest/manifest if API/schema compatible | When changes wrote incompatible data or schema |
 Helm release / operator | `helm rollback` or pinned manifest within chart/operator limits | If CRDs, finalizers, or external state changed irreversibly |
 Admission webhook | Restore verified configuration and backend version | If policy changes caused lost state or broke API processing |
 Control plane version | Per distro/provider **upgrade/downgrade support**, often favoring fix/roll-forward | If control plane/etcd state is corrupt or no safe rollback exists |
 etcd membership | Repair/reconnect member or replace failed member while quorum holds per runbook | Permanent majority loss, data corruption, or state recovery required |
 Storage/CSI/data schema | Compatible versions and reversible data migrations | When data is corrupted/deleted or volume/DB recovery is required |

**A pre-upgrade snapshot does not automatically authorize a Kubernetes downgrade.** Restoring etcd to an older revision while API Servers/controllers observed newer revisions can desynchronize watch/informer caches. Distros/providers impose specific rules around **revision bumps, compaction marking, version compatibility, and bootstrap** during restore; always use a runbook tested on the target version.

## 14. etcd / Control Plane Recovery Paths: Decision Branches

```mermaid
flowchart TD
    A["Change failed / API errors"] --> B["Gather evidence: API, etcd,<br/>network, webhook, storage, versions"]
    B --> C{"etcd state healthy<br/>and quorum intact?"}
    C -->|"Yes"| D["Prioritize fixing faulty component<br/>or supported roll-forward/rollback"]
    C -->|"No"| E{"Can quorum be restored<br/>with existing members/network?"}
    E -->|"Yes"| F["Recover peers, disks, Nodes,<br/>per membership runbook"]
    E -->|"No or state unrecoverable"| G["Trigger DR: snapshot/restore<br/>or controlled new cluster build"]
    D --> H["Verify API write/read,<br/>reconciliation, PVC/DB, SLOs"]
    F --> H
    G --> I["Verify snapshot, encryption keys,<br/>revisions, control plane compatibility"]
    I --> J["Isolate old paths and restore<br/>in controlled domain"]
    J --> H
```

### 14.1. When etcd Remains Healthy

If a control plane upgrade fails due to an admission webhook, certificate, network plugin, or kube-apiserver config while **etcd retains quorum**, fix the broken component and preserve existing state. This typically loses far fewer updates than loading an older snapshot.

Inspect metrics/logs to pinpoint root cause: `/readyz`, API latency/errors, etcd leader/quorum/disk, webhook timeouts, scheduler/controller status. Never jump to an etcd restore just because a `kubectl` command timed out.

### 14.2. When One Member Fails but Quorum Remains

In a 3-voting-member cluster, losing one member leaves 2/3 and write capability intact. Prioritize recovering or replacing the failed member **one step at a time**, verifying membership without shutting down remaining healthy members. Backups remain vital, yet performing a full cluster restore when member replacement works introduces unnecessary risk.

### 14.3. When Majority Is Lost or State Is Corrupted

If quorum cannot be recovered with existing members, activate DR. On modern etcd v3, `etcdutl snapshot restore` is the standard tool to rebuild data directories from a snapshot per version docs. An approved restore procedure generally covers:

- Selecting the snapshot matching the **exact cluster, timestamp, version, and integrity**.
- Stopping/isolating legacy members/endpoints to prevent **split-brain**.
- Preparing hosts, TLS, member names, peer URLs, initial cluster tokens/topology, and data directories as designed.
- Ensuring the API Server can decrypt Secrets in the snapshot via matching encryption/KMS config.
- Handling **revision bumps and mark-compacted** if required by Kubernetes/etcd runbooks so informers/watches do not depend on rolled-back revisions.
- Reconciling APIs, controllers, webhooks/CRDs, CSI/PVs, and apps post-restore; objects created after the snapshot may need re-creation.

Never run `--force-new-cluster`, delete data directories, or hack membership using internet shortcuts in production. On managed platforms, recovery may mean opening a provider support ticket or spinning up a new cluster from supported backups.

## 15. Testing Restores in an Isolated Environment

**Having a snapshot does not mean having a usable backup.** Rehearse restores regularly, especially before major upgrades or after changing backup pipelines, KMS, CSI, or databases.

A restore drill can include:

1. Provisioning an **isolated environment** regarding cluster identity, network, DNS, namespaces, and credentials so test workloads cannot call production services or process real jobs.
2. Pulling the snapshot from the **official backup store** and decrypting it with DR team permissions; log download time and hash.
3. Restoring etcd/control plane or building a cluster from pinned configs per runbook; verify leader/quorum, API Server readiness, and access.
4. Loading CRDs/operators/RBAC/manifests in order; verify admission and APIServices work without test controllers mutating production resources.
5. Restoring databases/PVCs/volumes from the exact recovery point; run integrity checks, row counts/checksums, schema checks, and access checks.
6. Verifying Deployments/StatefulSets reach Available/Ready, Services/Ingresses have endpoints; execute synthetic business requests rather than stopping at Pod `Running`.
7. Measuring actual RTO/RPO against targets; document gaps, update runbooks, and re-drill after fixes.
8. Properly tearing down test environment resources without touching real data/backups.

A snapshot can pass hash verification yet fail at step 3 due to missing certs/KMS, or pass step 3 yet leave the app broken at step 5 because PVC data was never backed up.

### Minimum Post-Restore Evidence

| Group | Verification |
|---|---|
 Etcd/control plane | Members/quorum/leader, API reads and **safe writes**, latency/error metrics |
 Kubernetes objects | Namespaces, CRDs/CRs, RBAC, decrypted Secrets, webhooks, controllers |
 Workloads | `spec.replicas`/available replicas, Pod Ready, Service endpoints |
 Storage | PVs/PVCs properly Bound, volume mounts, database health, test data |
 Dependencies | KMS/registries/DNS/identity/network from the recovery environment |
 Application | End-to-end success rate, errors, latency, synthetic business flows |
 Operations | Backup ID, restore duration, measured RPO/RTO, decisions, and issues hit |

## 16. Preflight Checklist for a Change Window

Use this checklist in change tickets/PRs, filling in owners and evidence; never mark items passed on assumptions.

- [ ] **Change scope:** components, before/after versions, APIs/CRDs, CNI/CSI, and dependencies listed.
- [ ] **Compatibility:** version skew, deprecated APIs, Helm/operators, admission webhooks, storage, and cluster-autoscaler checked.
- [ ] **Baseline health:** API Server/etcd hold quorum and are stable; Nodes Ready, PDBs, replicas, and SLOs acceptable.
- [ ] **State backup:** etcd snapshot or provider equivalent exists, hash/metadata verified, and backup ID logged.
- [ ] **Config backup:** Git commits/tags, Helm charts/values, IaC state, and artifact versions retrievable.
- [ ] **Data backup:** database/PVC/snapshots/logs have clear recovery points and compatibility-tested restores.
- [ ] **Security and keys:** backup read access, KMS/decryption keys, certificates, Secret custody, and offsite copies ready.
- [ ] **Recovery plan:** roll-forward/rollback/restore conditions chosen, downgrade limits and data impact documented.
- [ ] **Rehearsal:** recent restore drill sufficiently mirrors target environment; measured RTO/RPO meet requirements.
- [ ] **Change control:** maintenance window, approvers, on-call, stop signals, and decision authority clear.
- [ ] **Monitoring plan:** API, workload, storage, traffic dashboards, alerts, and synthetic checks ready.
- [ ] **Stop triggers:** defined when to halt rollout and how to preserve state for further triage.

A "No/Unknown" for decryption access, unbacked-up application data, or degraded quorum is normally **grounds to postpone a high-risk change**, unless compensating mitigations are formally accepted at the appropriate authority level.

## 17. Sample Pre-, During-, and Post-Upgrade Runbook

### Pre-Upgrade (T-1 Day to T-0)

1. Collect inventory, cluster versions, health, API extensions, storage classes, and workload baseline; document existing anomalies.
2. Verify backup stores, recovery credentials, and on-call personnel access. Having backups that the DR team cannot access is still a blocker.
3. Run planned backups: etcd/provider snapshot, DB/PVC data, configs/manifests, and artifacts. Record timestamps, revisions/hashes, backup IDs, and retention.
4. Review the latest restore drill, rollback criteria, compatibility, and decision owners.
5. Lock the change window; avoid mixing control-plane upgrades with DB migrations or major CNI/CSI swaps if they can be separated into independent stages.

### During Upgrade

1. Change **one risk domain at a time** in the distro/provider-supported upgrade order.
2. Monitor API Server/etcd health, webhooks, scheduler/controllers, Pod Ready, storage, ingress, and SLOs.
3. Keep backups and inputs in an isolated store, avoiding overwriting "pre-change" snapshots with snapshots taken after faults appear.
4. If errors exceed thresholds, halt the next wave; triage and choose evidence-based roll-forward/rollback. Do not trigger restore under time pressure while etcd state remains healthy.
5. If DR is required, follow the rehearsed runbook; log timestamps and all data-affecting actions.

### Post-Upgrade

```bash
kubectl config current-context
kubectl version
kubectl --request-timeout=10s get --raw='/readyz?verbose'
kubectl get nodes

# Example demo namespace; substitute critical workloads.
kubectl -n demo get deployments,statefulsets
kubectl -n demo get pods -o wide
kubectl -n demo get pvc
kubectl -n demo get events --sort-by=.lastTimestamp
```

Continue verifying **safe test** object creates/updates, controller rollouts, HPAs, pod scheduling, Service endpoints, transactional data, and user error rates. Once stable, capture a post-change baseline, update version/artifact records, and refresh backup schedules if version/storage paths changed.

## 18. Three Sample Scenarios Requiring Recovery Decisions

### Scenario A — API Errors After Webhook Update, etcd Still Healthy

**Symptom:** `kubectl get` responds fast, yet some `apply` calls time out calling a validating webhook. Etcd metrics look stable with intact quorum.

**Decision:** Prioritize restoring the webhook Service, EndpointSlice, TLS, or backend; remediate policy per procedure. **Do not** restore etcd merely because certain operations are blocked by admission. Restoring a snapshot could erase valid changes made after the backup while still failing to fix the network path to the webhook.

**Verification:** mutating requests succeed and policy denials still enforce properly; Deployments/Services reach healthy state.

### Scenario B — Control Plane Upgrade Fails, Cluster Left at 2/3 etcd

**Symptom:** In a 3-voting-member self-managed cluster, one member fails due to disk issues. The remaining two hold a leader and serve writes, yet operations is about to reboot another control-plane Node.

**Decision:** Halt further maintenance. Rebooting and losing another voting member will break quorum. Recover/replace the failed member per runbook first, verify backups and quorum, and only then resume step-by-step upgrades.

**Verification:** membership accurate, stable leader, healthy API read/write, stable disk/network metrics, and no stuck reconciliation tasks.

### Scenario C — Good etcd Snapshot, Unbacked-Up Database

**Symptom:** The entire cluster is accidentally deleted. The latest etcd snapshot passes hash verification; Git has all Helm values. However, a StatefulSet uses a PVC holding a database whose newest volume snapshot is a week old.

**Decision:** Do not claim database RPO is met. Kubernetes state can be rebuilt, yet **transactions newer than the volume backup risk loss**. Assess replication, transaction logs, native DB backups, and provider recovery options, then report the scope of unrecoverable data.

**Verification:** recover data to an explicit point, run integrity and business checks; record actual RPO/RTO and fix backup strategy.

## 19. Common Mistakes When Preparing Backups and Restores

| Misconception or Action | Problem | Right Practice |
|---|---|---|
 "HA etcd is enabled so backups aren't needed." | Quorum/replication does not protect against accidental deletes or permanent majority loss | Retained snapshots plus restore drills |
 "`kubectl get all -A -o yaml` is a full backup." | Misses many resources, contains zero PV data, and has runtime/metadata issues | GitOps + comprehensive resource backups + data backups |
 "Non-zero snapshot file size means it restores." | May lack keys, mismatch version, be corrupt, or lack bootstrap steps | Verify metadata, checksums, isolated restore, and app validation |
 "Bound PVC means there is a backup." | Only indicates volume binding, not a recovery point | Verify explicit backup/snapshot/DB restore points |
 "VolumeSnapshot is always application-consistent." | Files/transactions may be mid-flight | Native DB backups, quiesce/transaction logs, or consistency tooling |
 "Just revert to the old kube-apiserver image." | Version skew, API/CRD/etcd state may be incompatible | Follow supported upgrade/rollback paths |
 "Restoring an etcd snapshot onto a live cluster is a safe rollback." | Revision regression, stale watch caches, potential state loss | Complete restore runbook, isolation, revision handling, and verification |
 "Encrypted backups are safe without key management." | Missing keys prevent decryption; overly broad access leaks Secrets | Manage KMS/key custody and rehearse restore permissions |
 "Backups in the same Node/region are enough." | Same-domain outages wipe out both primary and backup | Offsite/cross-region copies per DR requirements |
 "A DB replica is a backup." | Replicates accidental deletes or data corruption | Historical backups, PITR, immutability, and restore drills |
 "Identical manifests rebuild an identical cluster." | Missing CNI/CSI, CRDs, operators, registries, secrets, KMS, external services | Reconstruct all dependencies and restore ordering |
 "Recovery is done when `kubectl get pods` shows Running." | May lack data, readiness, endpoints, or traffic | Check SLOs and end-to-end business flows |

## 20. Self-Check Exercises

**1.** A cluster has three etcd voting members across three AZs. One AZ goes down; the remaining two members communicate normally. Should you restore etcd immediately?  
**Answer:** No. 2/3 quorum holds; prioritize stability, recover/replace the lost member per runbook, and pause maintenance that could take down another member. Snapshots are insurance for worse failures.

**2.** An etcd snapshot was taken 5 minutes before an upgrade, yet a database on a PVC was not snapshotted. Which data can be recovered from etcd?  
**Answer:** Kubernetes API state in etcd—objects, configs, and metadata at backup time; **not** files/database data inside the PVC. DB RPO remains unproven.

**3.** A managed cluster denies `etcdctl` access. Does that mean operations cannot prepare backups?  
**Answer:** No. Identify provider-supported mechanisms, resource-level backups, GitOps/IaC, and application data backups. Evaluate RPO/RTO and test restores within real platform capabilities.

**4.** Why can't copying Secrets to YAML and committing them to plain Git count as a safe backup?  
**Answer:** Secret `data` is typically only base64-encoded and trivially decoded. Use encrypted backups, strict access controls, and policy-compliant key management.

**5.** An etcd snapshot reports valid hash and revision. What step is still missing to prove usability?  
**Answer:** Test restoring in an isolated environment with matching versions, certificates/KMS, membership, and verifying API/controllers/applications plus associated data.

**6.** After an API Server upgrade, an operator uses a CRD removed in the new Kubernetes version. Will `helm rollback` alone guarantee recovery?  
**Answer:** No. You must check API version compatibility, conversion webhooks, CRD/operator schemas, and supported downgrade/roll-forward paths.

**7.** Why can a DR plan with two clusters in two regions still fail despite complete backups?  
**Answer:** Missing KMS keys, DNS/global routing, registries, identity, quotas, or restore permissions in the standby region; test all dependencies and real RTO/RPO.

**8.** A team retains only the newest backup. A silent data deletion happens three days before detection, so the newest backup already reflects the deleted data. What is missing?  
**Answer:** Multi-point retention, immutability, and the ability to pick a recovery point predating the fault; keeping only the latest snapshot/replica does not replace history.

## 21. Operational Takeaways

- **Kubernetes backups span multiple layers:** etcd/API state, GitOps/IaC, Secrets/keys, PVCs/databases, and out-of-cluster dependencies.
- **A created snapshot is not proof of recovery.** You need hashes/metadata, decryption access, and a full restore drill in isolation.
- **RTO/RPO are business requirements**; account for detection, decision-making, infra provisioning, data loading, verification, and traffic shifting.
- **Quorum/HA does not replace backups**; replication can propagate mistakes. While etcd remains healthy, prioritize fixing the broken component before loading old state.
- **Etcd restores carry revision, version, watch-cache, and encryption risks.** Follow version-specific procedures, isolate old members, and never ad-hoc downgrade the control plane.
- **The finish line is a functioning service**, from API Server and controllers to Pods, Services, application data, and SLOs—never stop at Pod Running.

### Official References

- [Kubernetes — Operating etcd clusters](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/)
- [Kubernetes — Backup an etcd cluster](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/#backing-up-an-etcd-cluster)
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — API Deprecation Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/)
- [Kubernetes — Encryption at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/)
- [etcd — Disaster recovery](https://etcd.io/docs/v3.6/op-guide/recovery/)
- [etcd — Maintenance](https://etcd.io/docs/v3.6/op-guide/maintenance/)
