# Backing Up Control-Plane State and Distinguishing It From Application Data Backup

A Kubernetes cluster can lose its ability to be controlled even when application servers and data volumes remain intact. Conversely, the control plane may function normally while databases, files, or objects used by applications have been deleted or corrupted. These two scenarios require two distinct recovery plans.

Control-plane state backup focuses on the data and configuration that tell Kubernetes which resources exist in the cluster, what the desired workloads look like, and which identities and permissions are present. In self-managed clusters, an etcd snapshot is a critical component of this backup type. Application data backup focuses on actual business contents such as databases, files on PersistentVolumes, object storage, messages, and data in external systems.

An etcd snapshot does not contain the contents of volumes or external databases. Likewise, a database backup cannot restore Deployments, RBAC, CRDs, Services, or cluster control state. A disaster recovery plan must define both scopes, store them securely, and test restoring them in the proper order.

In the **DevOps Orchestration Fundamentals** module, learners explore how Kubernetes orchestrates workloads through desired state, scheduling, discovery, storage, and resource lifecycles. This lesson focuses on backing up control-plane state and distinguishing it from application data backup, enabling backup/restore plans with clear RPO, RTO, and recovery evidence.

## Learning Objectives

After this lesson, learners can:

- Explain what types of Kubernetes state etcd stores.
- Distinguish between etcd snapshots, Kubernetes resource backups, and application data backups.
- Identify configurations, certificates, and encryption keys that must be protected alongside the control plane.
- Plan backups for PVCs, databases, object storage, and data outside the cluster.
- Select backup approaches matching consistency, RPO, RTO, and failure domain requirements.
- Describe the restoration sequence for control plane, resources, storage, and workloads.
- Verify backup integrity and conduct restore drills.

## 1. Two Types of State to Protect

A system running on Kubernetes has at least two categories of data requiring recovery:

1. **Control-plane state:** describes the cluster and the desired state of workloads. Kubernetes uses this data to decide which resources to create, update, schedule, or delete.
2. **Application data:** data that applications read and write to execute business logic. It typically lives in databases, volumes, object storage, message brokers, or external services.

Example of an e-commerce service:

- Deployments, Services, Ingress/Gateways, ConfigMaps, Secrets, ServiceAccounts, Roles, and PVCs are Kubernetes resources.
- etcd stores the corresponding API objects in self-managed clusters.
- The database holds customers, orders, and payments.
- A PersistentVolume may point to a disk or volume managed by a cloud/storage backend.
- Object storage holds product images and documents.
- The registry holds application container images.

If you restore etcd while the database has lost data, the cluster can recreate Pods, yet the application still lacks orders. If you restore the database while losing control-plane state, business data remains intact, yet cluster resources, credentials, and access paths must be recreated.

### Comparing Backup Scopes

| Scope | What Is Protected | Not Automatically Protected |
|---|---|---|
| etcd snapshot | Kubernetes objects and state stored in etcd | PVC contents, external databases, object storage, image registries |
| Kubernetes API resource backup | Selected manifests/resources, potentially including namespaced and cluster-scoped resources | Data inside volumes or external systems |
| Control-plane configuration | Control plane manifests, etcd config, PKI, encryption configuration, and required bootstrap details | Application business data |
| Volume/storage backup | Volume contents or snapshots at the storage backend | Deployments, Services, RBAC, and control state |
| Database-native backup | Database data, transaction logs/WAL, or dumps per database tools | Kubernetes resources and other volumes |
| Object storage backup | Objects, versions, or replication per bucket policy | Cluster resources and standalone databases |
| Image/artifact backup | Container images, packages, SBOMs, and provenance | Runtime state or application data |

Never treat one backup type as a replacement for the others. The plan must inventory assets, owners, data sources, and separate restore procedures.

## 2. What Does etcd Store in Kubernetes?

In many self-managed clusters, etcd is the distributed datastore holding Kubernetes API state. The API server reads and writes objects in etcd; controllers watch state through the API and reconcile workloads.

etcd can contain:

- Namespaces, Pods, Deployments, ReplicaSets, StatefulSets, DaemonSets, Jobs, and CronJobs.
- Services, EndpointSlices, Ingress/Gateway API resources, and NetworkPolicies.
- ConfigMaps, Secrets, ServiceAccounts, Roles, RoleBindings, and other RBAC resources.
- PersistentVolumeClaim, PersistentVolume, StorageClass, and VolumeSnapshot resource metadata.
- CustomResourceDefinitions and Custom Resources stored in the API.
- Node objects, Leases, Events, and many other API resources.
- Desired state, metadata, labels, annotations, and statuses saved by the API server.

Exact contents depend on installed APIs/resources and cluster version. An etcd snapshot reflects the datastore state at snapshot time, not a copy of every running component in the cluster.

### What etcd Does Not Contain

etcd is not where the following are stored:

- Actual files inside PersistentVolumes.
- Block data or object data on storage backends.
- External databases such as managed SQL/NoSQL services.
- Message payloads residing in independent brokers.
- Objects in S3-compatible/object storage.
- Container images in registries.
- Files on nodes or `hostPath`, unless their contents were saved as an API object (the files themselves are not in etcd).
- Runtime memory, process state, or caches sitting inside Pods.

A PV object may hold volume identification or references to a storage backend. Restoring that object does not mean the backend has restored the volume's contents.

### Secrets and Encryption at Rest

A Secret is a Kubernetes API object and is stored in etcd. Base64 in YAML is merely encoding, not encryption. If the API server is configured with encryption at rest, resource data is encrypted before being written to the datastore according to the configured encryption provider.

When backing up etcd, know whether Secrets are encrypted at the API layer. If encrypted, you must protect the encryption configuration and key/KMS dependencies so they can be decrypted after restore. If the key is lost or KMS access is unavailable, the snapshot may exist yet the Secrets inside become unreadable.

Encryption at rest does not replace RBAC. Anyone with permission to read Secrets via the Kubernetes API can still retrieve content decrypted by the API server.

## 3. Backing Up Control-Plane State With etcd Snapshots

For self-managed clusters, an etcd snapshot is the standard way to capture a datastore restore point. Use the snapshot mechanism supported by etcd rather than copying the data directory directly while etcd is running.

Example snapshot command with etcd v3 and TLS in a typical kubeadm setup:

~~~bash
export ETCDCTL_API=3

etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/apiserver-etcd-client.crt \
  --key=/etc/kubernetes/pki/apiserver-etcd-client.key \
  snapshot save /secure-backup/etcd-20261202.db
~~~

Certificate paths, endpoints, and access permissions vary by deployment. Clusters with external etcd or managed Kubernetes have separate procedures; do not copy this example verbatim without verifying your actual configuration.

After creating the snapshot:

~~~bash
etcdutl snapshot status /secure-backup/etcd-20261202.db -w table
~~~

`etcdutl` and restore/status syntax depend on the etcd version. Use tools compatible with your cluster version and follow instructions for the release in operation. A successful snapshot status check only verifies that the file can be read and snapshot metadata is valid; you still need to test restoring in an isolated environment.

### Principles When Taking Snapshots

- Use the supported etcd snapshot API/CLI; do not hot-copy the data directory like a plain file.
- Record the UTC timestamp, cluster identity, Kubernetes version, and etcd version.
- Verify reasonable snapshot size, valid status/checksum, and absence of truncation.
- Encrypt the backup file before transferring it to storage.
- Push snapshots off-cluster and outside the cluster's failure domain.
- Restrict who can create, read, delete, or restore snapshots.
- Store required encryption keys and credentials in a secure vault with an independent recovery procedure.
- Monitor storage capacity, snapshot age, creation duration, and backup outcomes.

A snapshot can contain the entire sensitive API state, including Secrets and RBAC. Protect it at least as strictly as sensitive configuration data.

### Back Up More Than Just etcd

For a self-managed control plane, protect additional configurations outside etcd:

- Static Pod manifests or deployment configs for the API server, scheduler, controller manager, and etcd.
- etcd configuration: member names, peer/client URLs, data directories, and TLS.
- PKI/certificate authorities, certificates, and private keys needed by the control plane.
- kubeadm configuration or corresponding bootstrap/IaC tools.
- API server encryption configuration and key/KMS provider dependencies.
- Service account signing keys and verifiers/public keys if required by the architecture.
- Admin kubeconfigs and necessary access configs, stored with strict permissions.
- Network, load balancer, DNS, firewall, storage, and node provisioning configurations.

Not every file in `/etc/kubernetes` needs to be copied verbatim to a new cluster. Identify which files are configuration sources, which are auto-generated, and which contain private keys. Private keys, admin kubeconfigs, and encryption keys must be encrypted, access-restricted, and audited.

### Managed Kubernetes

With managed Kubernetes services, the provider typically operates the control plane and etcd. Users may lack direct access to etcd snapshots or the control-plane filesystem.

In this case:

- Verify whether the provider backs up the control plane, along with frequency, retention, RPO/RTO, and restore procedures.
- Verify which resource metadata, Secrets, CRDs, and cluster-scoped resources are covered.
- Use a Kubernetes resource backup tool if an independent copy or portability is needed.
- Protect IaC configurations, GitOps repositories, identities, KMS, and organization-managed dependencies.
- Continue backing up application data independently; a managed control plane does not mean the provider backs up databases/PVCs on your behalf.

Do not assume every managed service shares the same policy. Actual responsibilities must be based on service documentation, contracts, and enabled configurations.

## 4. How Does Kubernetes API Resource Backup Differ From etcd Snapshots?

Resource-level backup reads objects via the Kubernetes API and saves selected manifests/metadata. Tools like Velero and similar solutions can back up namespaced resources, cluster-scoped resources, and coordinate volume snapshots depending on plugin configuration.

Advantages of resource-level backup:

- Can filter by namespace, label, resource type, or scope to back up.
- Easier to migrate an application or resource group to another cluster.
- Can strip or transform certain metadata during restore.
- Can coordinate with volume snapshots if drivers and plugins support it.

Limitations:

- Does not necessarily preserve all internal etcd state.
- May miss cluster-scoped resources or custom resources if include/exclude rules are misconfigured.
- Restore may depend on CRDs, controllers, admission webhooks, and API versions.
- Does not automatically back up data inside volumes unless a snapshot/data mover is configured.
- Dynamic resources like Pods/EndpointSlices or statuses may be recreated rather than restored verbatim.

`kubectl get all -A` is not a complete backup. The `all` resource group omits many Kubernetes resource types, such as Secrets, ConfigMaps, PVCs, RBAC, or CRDs. If exporting manifests manually, inventory API resources and check both namespaced and cluster-scoped objects.

### When to Choose Each Approach?

| Goal | Suitable Approach |
|---|---|
| Restore datastore state of a self-managed cluster after a control plane failure | etcd snapshot together with control-plane configuration |
| Migrate an application/namespace to another cluster | Resource-level backup, IaC/GitOps, and data backups |
| Recover a single PVC or database | Volume snapshot or database-native backup |
| Rebuild a cluster from versioned desired configuration | IaC/GitOps, policies, and resource manifests; old etcd snapshot not necessarily needed |
| Recover an entire system after region/account loss | Control-plane/resource backup, application data backup, and dependencies in another failure domain |

Both approaches complement each other. etcd snapshots typically serve point-in-time cluster recovery; resource-level backups and IaC/GitOps help rebuild workloads or migrate across clusters.

## 5. Backing Up Application Data

Application data must be categorized by storage location, write patterns, and consistency requirements. A PVC might hold files, a database, or just cache; each requires a different backup strategy.

### PersistentVolumes and Storage Backends

A PVC is a storage request from a workload; a PV represents storage resources managed by Kubernetes. Actual contents usually reside on cloud disks, SAN, NAS, distributed storage, or a CSI driver backend.

Options:

- CSI `VolumeSnapshot` if supported by the driver and storage backend.
- Snapshots at the cloud disk/storage array layer.
- Backups via agents or data movers copying files to independent storage.
- Replication to another region or account if DR requirements demand it.

`VolumeSnapshot` and `VolumeSnapshotContent` objects are orchestration metadata. Verify that snapshot data actually exists on the backend, is protected, and can be restored. Not every StorageClass or CSI driver supports snapshots.

### Databases

For databases, prioritize backup tools supported by the database engine:

- Logical dumps for schema- and data-level recovery/portability.
- Physical/base backups for full data-file recovery.
- Transaction logs, WAL, or binlogs for point-in-time recovery (PITR).
- Replicas or backup copies in another region for disaster recovery.

A crash-consistent volume snapshot may not be enough to guarantee application-consistent database state. Use database backup APIs, checkpoints, freeze/quiesce mechanisms, or snapshot coordination suited to the engine.

### Object Storage, Messaging, and External Systems

- Object storage: enable versioning, retention/immutability, replication, or backups per bucket and key policy.
- Message brokers: establish message retention, replication, consumer offsets, and replay capability; not every queue needs snapshots like a database.
- External databases/APIs: verify the provider's backups, PITR, exports, and SLA.
- Registries: protect images, digests, charts/packages, SBOMs, and provenance so exact artifacts can be redeployed.
- Secret managers/KMS: protect keys, versions, policies, and access permissions; never let backups depend on a single lost credential.

### Node-Local Data and hostPath

`hostPath` and local PersistentVolumes can store data directly on a node. They are not automatically backed up by etcd snapshots. If workloads use these storage types, record node placement, paths, volume mappings, and data recovery steps. On ephemeral nodes, replacing a node can lose local data without a separate backup.

## 6. Consistency Between Control-Plane Backups and Application Backups

An etcd snapshot at 02:00 and a database backup at 02:20 do not necessarily describe the same business state. If manifests in etcd specify a newer schema version while the database is restored to a point before migration, the application may fail to start or misread data.

Concepts to distinguish:

- **Crash-consistent:** a snapshot reflecting state as if the system stopped abruptly at a point in time; data may require database crash recovery.
- **Application-consistent:** a backup coordinated with the application/database to ensure transactionally or checkpoint-consistent data.
- **Point-in-time recovery:** restoring a database to a specific timestamp using a base backup and transaction logs.
- **Cross-system consistency:** multiple systems backed up at mutually compatible points or equipped with replay/reconciliation procedures.

For distributed applications, you may need to:

1. Record release versions, image digests, schema versions, and configurations at backup time.
2. Stop or pause write jobs if the business requires a consistency window.
3. Create database backups/snapshots using native mechanisms.
4. Create volume snapshots for needed data and verify backend completion.
5. Record watermarks, transaction positions, log sequences, or backup timestamps.
6. Create etcd snapshots/resource backups and store them with the backup batch's manifest metadata.
7. Run consistency checks or reconciliation after restore.

Not every application needs to pause writes during backup. Databases can support consistent online backups; the key is understanding tool semantics and verifying outcomes.

## 7. RPO, RTO, and Retention

Backups only matter if they meet recovery objectives.

- **RPO (Recovery Point Objective):** maximum acceptable amount of data loss, usually expressed in time.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore a service to its defined serving level.
- **Retention:** how long backup copies are kept.
- **Restore point:** specific point in time selectable for recovery.

Example:

| Component | Illustrative RPO | Illustrative RTO | Approach |
|---|---:|---:|---|
| etcd/control-plane state | 15 minutes | 2 hours | Scheduled snapshots, off-cluster, restore drills |
| Transactional database | 5 minutes | 1 hour | Base backup + WAL/binlog archive, PITR |
| File upload PVC | 1 hour | 4 hours | CSI snapshots/backup data mover |
| Object storage | 15 minutes | 2 hours | Versioning and replication/backups |
| Images and manifests | Per release | 30 minutes | Registry retention, digests, GitOps/IaC |

Numbers are illustrative only. Actual RPO/RTO must be agreed upon by service owners, the business, and the platform team based on criticality and cost.

Retention should span tiers: short-term backups for recent errors, long-term backups for audit/compliance, and off-site/off-account copies against wide-scale incidents. Do not retain every backup indefinitely if cost and data policies prohibit it.

## 8. Storing Backups Securely

Backups can contain sensitive data and system control access. Attackers often attempt to delete or encrypt backups too after compromising production.

Principles:

- Store copies off-cluster and outside the primary failure domain.
- Use encryption in transit and at rest.
- Use immutable/WORM retention or object lock where appropriate.
- Separate backup identities/credentials from production admin privileges.
- Apply least privilege for create, read, delete, and restore operations.
- Enable versioning and audit logging on backup repositories.
- Keep encryption keys, KMS recovery procedures, and break-glass credentials independent.
- Test backup accessibility when the production identity provider or primary network fails.
- Govern personal data and deletion requirements according to retention policies.

The 3-2-1 model is a useful reference: multiple copies, across more than one storage type/system, with at least one copy off-site/outside the primary failure domain. Critical environments also need immutable copies and restore drills.

## 9. Control-Plane and Application Restoration Sequence

Exact steps depend on self-managed vs. managed clusters, stacked vs. external etcd, storage drivers, and application deployment patterns. The workflow below is a planning framework, not a universal restore command set for every cluster.

### Phase 1: Identify Scope and Restore Point

1. Identify scope: control plane, a single namespace, node, storage backend, database, or full region.
2. Prevent writes or old controllers from causing split-brain when switching to a recovery cluster.
3. Select an etcd snapshot/resource backup and application data backups with compatible timestamps.
4. Confirm encryption keys, certificates, credentials, images, and needed configs remain accessible.
5. Record target RPO/RTO and restore approvers.

### Phase 2: Restore the Control Plane

For self-managed clusters:

1. Prepare control-plane hosts/nodes and compatible Kubernetes/etcd versions.
2. Restore deployment configs, networking, certificates, encryption configuration, and KMS access.
3. Restore the etcd snapshot following version- and topology-specific instructions.
4. For multi-member etcd, execute the restore workflow for the entire etcd cluster per etcd docs; never arbitrarily join a restored member into an active old cluster.
5. Start the API server and verify `/readyz`, etcd health, scheduler, and controller manager.
6. Verify Nodes, Namespaces, RBAC, CRDs, and critical resources.

Restoring etcd may require creating a new data directory, configuring member/cluster identity, and updating endpoints or static Pod manifests. Steps differ across stacked etcd, external etcd, and Kubernetes distributions. Never run restore commands against a data directory actively used by a running cluster.

With managed Kubernetes, use provider-supported restore/recreate workflows. If the provider does not expose etcd restore to customers, use IaC/GitOps and resource-level backups to rebuild the cluster as designed.

### Phase 3: Restore Resources and Storage

If restoring from an etcd snapshot, many Kubernetes resources already exist in the restored datastore state. Verify those resources reference valid current infrastructure, nodes, storage backends, and endpoints.

If rebuilding a cluster using resource-level backups:

1. Create namespaces, CRDs, and foundational components needed first.
2. Install controllers/operators, CSI, CNI, ingress/gateway, and admission dependencies in order.
3. Create StorageClasses and restore PV/PVC or `VolumeSnapshot` resources per driver requirements.
4. Confirm volume snapshot/backend data is restored and volumes can attach/mount.
5. Restore ConfigMaps, Secrets, RBAC, ServiceAccounts, and workload resources.

Custom Resources can generally be restored only after their corresponding CRDs and controllers are ready. Do not launch all workloads before their dependencies are in place.

### Phase 4: Restore Application Data

1. Restore databases from base/physical/logical backups and replay WAL/binlogs if PITR is needed.
2. Restore PVCs/files/object storage from snapshots or backup data movers.
3. Confirm encryption keys, ownership, permissions, volume topology, and consistency.
4. Restore queues or replay messages under deduplication/anti-duplication policies.
5. Verify schema versions and compatibility with images/configs to be run.

### Phase 5: Bring Services Back Online

1. Start workloads in dependency order.
2. Verify Pod readiness, Service endpoints, DNS, ingress/gateway, and egress.
3. Run smoke tests and synthetic transactions.
4. Compare business counts, row counts, checksums, watermarks, or transaction positions.
5. Open traffic incrementally if possible.
6. Monitor SLIs/SLOs, error rates, latency, queue lag, and abnormal logs.
7. Delete or decommission the old environment only after confirming no writers remain and rollback paths are decided.

## 10. Example Backup Plan for a Stateful Application

Suppose an Orders application consists of:

- Deployment/APIs and workers running on Kubernetes.
- PostgreSQL running in a StatefulSet with PVCs.
- Invoice files stored on object storage.
- Database Secrets stored in a Kubernetes Secret and backed up in a secret manager.

The backup plan must separate:

| Component | Backup | Restore Verification |
|---|---|---|
| etcd | Scheduled snapshots or provider-managed control-plane backup | Test cluster restore, API `/readyz`, and resource inventory |
| Kubernetes manifests | GitOps/IaC and resource-level backups | Recreate namespaces, RBAC, CRDs, Deployments, Services |
| PostgreSQL | Base backup + WAL archive or native tools | PITR into isolated environment, consistency queries |
| PostgreSQL PVCs | Database-coordinated snapshots if needed | Attach/restore volume and verify database recovery |
| Object storage | Versioning/replication or independent backup | Restore objects and verify checksums |
| Secrets/encryption keys | Secret manager backup, KMS key policies/recovery | Test decryption via break-glass procedure |
| Container images | Registry retention, digests, SBOM/provenance | Pull image by digest and test deploy |

A successful backup of each component individually does not guarantee the entire system can recover. Record timestamps and versions to verify whether databases, manifests, and object storage are mutually compatible.

## 11. Verifying Backups and Restore Drills

A backup job reporting Success is just one signal. The crucial evidence is that data can be read, decrypted, restored, and used to return services to a serving state.

A verification workflow should include:

- Checking snapshot file existence, size, checksum/status, and metadata.
- Verifying backups were replicated to the off-site/off-account repository.
- Verifying encryption and access permissions using recovery identities.
- Restoring etcd or resource backups into an isolated environment.
- Restoring databases and volumes into a non-production environment.
- Running consistency checks, business queries, and checksums.
- Measuring elapsed time from restore start until services meet serving criteria.
- Recording actual measured RPO, actual measured RTO, errors, and manual steps.
- Updating runbooks, automation, and owners after every drill.

### Metrics to Monitor

| Metric | Meaning |
|---|---|
| Last successful backup age | Age of the most recent successful backup |
| Backup duration | Time taken to complete a backup |
| Backup size/change rate | Detects snapshots suddenly too small or abnormally large |
| Backup failure rate | Rate of failed or missed jobs |
| Off-site replication lag | Delay in replicating to another failure domain |
| Restore test success | Success rate of restore drills |
| Measured RPO | Actual window of data potentially lost |
| Measured RTO | Actual time required to recover |

Alerts should catch backups older than RPO, stalled replication, nearly full repositories, expiring keys, or failed restore tests—not merely backup jobs exiting non-zero.

## 12. Common Backup/Restore Failures

| Symptom | Possible Cause | Remediation |
|---|---|---|
| etcd snapshot exists but Secrets fail to decrypt | Lost encryption key/config or KMS access | Restore matching key/config version, check KMS permissions |
| API server not Ready after etcd restore | Mismatched etcd endpoint/cert/member config | Check topology, TLS, data directory, and versions |
| Deployment exists but Pods fail to run | Nodes, CNI, CSI, image registry, or dependencies not restored | Restore platform dependencies before workloads |
| PVC is Bound but data is empty | Only PV/PVC metadata restored, not backend data | Restore snapshot/data on the storage backend |
| Database runs but misses recent transactions | Insufficient RPO or missing WAL/binlog archive | Check backup chain, archives, and PITR target |
| Custom Resources fail to restore | CRDs/controllers not installed or incompatible API versions | Install CRDs/operators first and check conversion webhooks |
| Workloads run with outdated Secrets | Out-of-sync secret manager/KMS or resource backups | Select compatible secret version and verify rotation |
| Restore succeeds yet app has wrong data | Systems backed up at incompatible timestamps | Reconcile by watermark, transaction log, or business key |
| Cannot access backups during production outage | Backups share the same account, IAM, or KMS dependency | Design independent recovery credentials and paths |
| Snapshot exists yet cannot be restored | Untested version/topology or corrupted file | Run regular restore drills in an isolated environment |

## 13. Backup Planning Checklist

Before taking a system into production, determine:

1. Which components store control-plane state? etcd, API resources, IaC, GitOps, and control-plane configs.
2. Which components store business data? Databases, PVCs, object storage, queues, files, and external services.
3. What are the RPO/RTO targets for each component?
4. Which tools create backups, where are they stored, and who owns them?
5. Are snapshots application-/database-consistent?
6. How are encryption keys, KMS, certificates, and credentials backed up and restored?
7. Are copies stored outside the primary cluster, account, region, or failure domain?
8. Who has permission to delete backups, and is immutable retention enabled?
9. Are restore order, dependencies, and runbooks clearly documented?
10. When did the last restore drill succeed, and what were measured RPO/RTO?
11. Are cluster-scoped resources, CRDs, and controllers included in resource backups?
12. Are image digests, schema versions, configurations, and secret versions recorded alongside restore points?

## 14. Common Misconceptions

**An etcd snapshot is a full cluster backup.** It stores datastore/API object state, not volume contents, external databases, image registries, or node filesystems.

**Backing up PV/PVC objects backs up volume data.** PVs/PVCs are metadata and storage references. You need backend snapshots or data backups.

**`kubectl get all -A` exports the entire cluster.** The `all` resource group excludes many resource types and is not a complete backup mechanism.

**Base64 Secrets are encrypted.** Base64 is only encoding. Encryption at rest and key/config protection are required.

**Managed Kubernetes automatically backs up all data.** Providers generally manage the control plane under service contracts; databases, PVCs, and object storage have separate backup responsibilities.

**A successful snapshot means restore is guaranteed to work.** Only restore drills verify procedures, keys, versions, and dependencies.

**etcd and database backups from any two timestamps are always compatible.** Releases, schemas, secrets, and transaction states can diverge; coordinate restore points or reconciliation.

**Having replication removes the need for backups.** Replication can propagate deletions, ransomware encryption, or corruption; independent versioned/retained backups are still needed.

## 15. Operational Principles

- **Separate control-plane state from application data:** maintain separate inventories and backup plans for each.
- **Back up etcd in supported ways:** use version-appropriate snapshot APIs/CLIs and protect snapshot files.
- **Protect configurations outside etcd:** PKI, encryption configs/keys, bootstrap configs, IaC, and control-plane configs.
- **Back up data at the right backend:** use database-native backups, CSI/storage snapshots, or data movers.
- **Coordinate restore points:** record releases, schemas, image digests, secret versions, and transaction watermarks.
- **Store independent copies:** off-cluster, off-account, or off-region matching the failure domains to survive.
- **Restrict access and prevent deletion:** encryption, immutable retention, auditing, and isolated credentials.
- **Set RPO/RTO by business needs:** measure via restore drills rather than relying solely on backup schedules.
- **Restore in dependency order:** control plane, platform, storage, data, workloads, traffic, and business validation.
- **Test regularly:** verify snapshots, keys, restores, consistency, and runbooks.

Control-plane state backup lets Kubernetes restore resources and desired cluster state; application data backup restores the business content workloads use. An etcd snapshot is an essential part of control-plane backup in self-managed clusters, yet it does not replace backups for databases, PVCs, object storage, images, and infrastructure configs. Only when backups are coordinated by RPO/RTO, stored outside primary failure domains, and proven through restore drills does an organization have evidence that both cluster and application data can recover.
