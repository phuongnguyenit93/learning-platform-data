# Distinguishing API Object Backups, etcd State, and Application Data

> **Chapter:** Backup and Recovery
>
> **Context:** Kubernetes orchestrates Pods, Deployments, Services, networking, storage, scheduling, RBAC, and controllers toward a desired state. A safe recovery plan must clearly distinguish **declarative configuration**, **control plane state**, and **business data**: the three layers can be related to one another, but they are not protected by the same backup.

## 1. Why Is a Single Kubernetes Backup Not Necessarily Enough?

Suppose a retail system running on Kubernetes consists of:

- A `checkout-api` Deployment, Service, Ingress, ConfigMap, and Secret.
- An `orders-db` StatefulSet with a PersistentVolumeClaim (PVC) pointing to the volume containing the database.
- An operator managing the database, along with several CustomResourceDefinitions (CRDs) and custom resources.
- A control plane storing Kubernetes resources in **etcd**.
- A GitOps pipeline holding manifests, Helm charts, and deployment configuration parameters.

The next day, one of three incidents occurs:

1. An engineer accidentally deletes the `checkout-api` Deployment. The manifest and its dependencies must be restored.
2. The etcd quorum is lost, and the API server can no longer access cluster state. The control plane must be recovered.
3. An accidental SQL statement drops the orders table. Kubernetes still reports Pods and Services as healthy, yet business data has been lost.

**Three incidents require three different recovery approaches.** Recreating the Deployment does not restore the dropped database table. Restoring etcd does not automatically restore bytes on the database volume. Having source manifests in Git also does not guarantee that the dynamic state of resources or Secrets managed outside Git is still complete.

The goal of this lesson is to build the right mental model before writing a backup/recovery runbook.

### After This Lesson, You Will Be Able To

1. Explain accurately the scope of **API object backups**, **etcd snapshots**, and **application data backups**.
2. Distinguish **restoring desired state** from **recovering state that existed at a point in time**.
3. Choose an approach based on RPO, RTO, workload type, topology, and dependency paths.
4. Identify gaps in backups: Secrets, CRDs/CRs, PVCs, volumes, database logs, and encryption keys.
5. Design a recovery sequence, verify integrity, and test restores in an isolated environment.
6. Avoid dangerous operations such as overwriting production etcd or restoring a database onto a volume with an active writer.

## 2. Three Layers of Data to Protect

~~~mermaid
flowchart TB
    G["Git / Helm / Kustomize / IaC<br/>Deployment intent"] --> A["Kubernetes API objects<br/>Deployment, Service, ConfigMap, PVC, CRD..."]
    A --> E["etcd<br/>Stored API state"]
    A --> C["Controllers / Scheduler / Kubelet"]
    C --> P["Pods running the application"]
    P --> D["Application data<br/>DB, object store, PVC, files"]
    S["Snapshots / Backup systems"] --> E
    S --> D
    S --> A
~~~

This is a conceptual diagram: the arrows between backup tools and each layer do not imply that a single tool performs all three completely. Git is the configuration source; etcd is where API state is stored (in a typical Kubernetes architecture); application data usually resides on storage systems external to etcd.

| Layer | Main Contents | Common Tools/Sources | Does It Restore Database Data? |
|---|---|---|---|
| **API objects / desired state** | Deployment, Service, RBAC, Namespace, ConfigMap, CRD/CR, StorageClass, PVC metadata manifests | GitOps, Helm, Kustomize, selective API exports, resource backup tools | **No**, unless there is a separate procedure for the data |
| **etcd / control plane state** | Kubernetes resources and state written to etcd at snapshot time | `etcdctl snapshot save`, backups managed by distribution/cloud provider | **No** for bytes residing on a PV/database |
| **Application data / persistent storage** | Files, database pages, WAL/binlog, object store, data on PVs | Native DB backups, CSI VolumeSnapshots, storage snapshots, object backups | **Yes**, if the backup is appropriate and tested |

A sufficient backup for a service usually requires a **set of multiple components** with reconcilable recovery points. Do not ask "is Kubernetes backed up?"; ask "which parts can be recovered, to what point in time, and how is it verified?".

## 3. Backing Up API Objects: Preserving Kubernetes Configuration

### 3.1. What Do API Objects Include?

Kubernetes objects accessed through the API server span multiple scopes:

- **Namespaced:** Deployments, StatefulSets, DaemonSets, Services, ConfigMaps, Secrets, PVCs, Roles, RoleBindings, Jobs, namespaced custom resources...
- **Cluster-scoped:** Namespaces, Nodes, PersistentVolumes, StorageClasses, ClusterRoles, ClusterRoleBindings, CRDs, APIServices, and certain policies and other API components.
- **Operator-created resources:** CRDs defining new types and custom resources representing database clusters, certificates, workload policies...

Manifests describe how controllers should run the system: replicas, images, labels, selectors, configs, Service ports, storage requests, and access permissions. This is essential for recreating the desired state.

For example, a Deployment and PVC can be declared as:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: orders
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: app
          image: registry.example.invalid/checkout-api:1.8.3
          ports:
            - containerPort: 8080
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: orders
spec:
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 20Gi
~~~

The PVC manifest describes a **request to provision or bind storage**. It **does not contain the 20 GiB of data** currently existing in the volume. If applied to a new cluster with dynamic provisioning, Kubernetes may provision a new blank volume.

### 3.2. GitOps Is the Source of Desired State, Not a Complete Cluster Snapshot

If Git stores all manifests, the Git-managed configuration can be redeployed. However:

- Resources created manually outside Git may not be restored.
- Helm releases and chart values must still be compatible with the Kubernetes/API version.
- Secret data may come from External Secrets Operator, Vault, a cloud secret manager, or a separate encryption process; Git only holds references.
- Services may receive new ClusterIPs; LoadBalancer IPs, DNS, certificates, and external integrations need review.
- Runtime state, Events, Pod UIDs, Leases, and controller statuses are not necessarily recreated identically.
- Dynamic resources created by operators/controllers require both CRDs, custom resources, and an active operator.

**Git helps restore deployment intent.** It is not necessarily a point-in-time backup of every object or data source.

### 3.3. Exporting via kubectl: Useful, but Requires Processing

Example of reading a ConfigMap in the lab namespace:

~~~bash
kubectl -n lab-backup get configmap app-settings -o yaml
kubectl -n lab-backup get deployment sample-app -o yaml
~~~

Output from the API often contains server-generated metadata such as `uid`, `resourceVersion`, `creationTimestamp`, `managedFields`, and possibly `status`. These fields are used for control/concurrency or reflect current state; **they should not be used verbatim as a recovery manifest applicable to a new cluster**.

When building a resource backup, you need to:

1. Select the right set of resources, namespaces, and dependent cluster-scoped resources.
2. Separate fields describing desired state from runtime/status fields.
3. Preserve API versions, CRD schemas, and compatibility during restore.
4. Store objects in an appropriate recovery order.
5. Protect backup files containing Secrets or internal configuration.

Do not treat `kubectl get all -A -o yaml` as a full-cluster backup: `all` does not include every resource type; many types such as Secrets, ConfigMaps, PVCs, or CRDs are not guaranteed to appear in the output as expected.

### 3.4. Ordering and Dependencies When Restoring API Objects

A reference order:

~~~mermaid
flowchart TD
    A["Cluster/API operational,<br/>network and storage drivers ready"]
    --> B["Namespaces, CRDs, API extensions,<br/>RBAC and admission dependencies"]
    B --> C["Operators/controllers<br/>needed for custom resources"]
    C --> D["Secrets/ConfigMaps and<br/>workload configuration"]
    D --> E["PV/PVC + data restored<br/>per storage plan"]
    E --> F["Stateful workloads and<br/>Deployments/Services/Ingress"]
    F --> G["Readiness, endpoints, SLIs<br/>and data verification"]
~~~

The actual order depends on the architecture. For example, an operator requires CRDs before starting, while custom resources need the controller to process them; a CSI driver must be ready before new PVCs can be provisioned; a broken admission webhook can block object creation. Therefore, the recovery order must be tested in a similar environment.

### 3.5. Notes on Secrets

A Kubernetes Secret is an API object and can reside in etcd. When running `kubectl get secret -o yaml`, the `data` section is usually base64-encoded: **base64 is not security encryption**.

Risks:

- Exported files or etcd snapshots may contain enough information to retrieve credentials.
- Do not put real Secrets into CI logs, tickets, documentation, or unprotected repositories.
- If Secrets are encrypted at rest in etcd, decryption after restore also depends on the configuration and encryption keys.
- Secrets originating from systems external to Kubernetes also require backups or recoverability of the **source secret system**.

Protect backups with encryption, least privilege, access control, auditing, retention, and key rotation/restore procedures.

## 4. Backing Up etcd: Snapshots of Control Plane State

### 4.1. What Does etcd Store?

etcd is the consistent key-value store typically used by Kubernetes to store cluster API state. Examples of data in etcd include:

- Deployments, ReplicaSets, Pod objects, and state written to the API.
- Namespaces, Services, ConfigMaps, Secrets, RBAC, CRDs, and custom resources.
- PVC/PV metadata, bindings, and certain control plane states.
- Configuration information that controllers rely on to make decisions.

**etcd does not store the filesystem data itself inside a PVC/PV.** It does not contain millions of PostgreSQL table rows just because PostgreSQL runs in a StatefulSet. Network connection state and in-process caches are also not restored by a snapshot.

### 4.2. Snapshots Differ from Quorum Replicas

A multi-member etcd cluster uses quorum to maintain consistency and member fault tolerance. However, **replication does not replace backup**:

- Accidentally deleting a resource through the API is still replicated to the remaining members.
- Bugs, wrong admin operations, or compromised credentials can validly write bad state.
- The entire quorum can fail simultaneously or be affected by a shared outage.
- A snapshot creates a point that can be used to **revert to an older state**, if stored outside the failure domain and backed by an appropriate runbook.

Quorum keeps operations running when part of the members fail; backups protect against losing or corrupting state that needs to be rolled back.

### 4.3. How Does Taking an etcd Snapshot Differ from API Export?

In a self-managed cluster, with proper permissions and TLS configuration, an **illustrative example on a control plane node** is:

~~~bash
ETCDCTL_API=3 etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt \
  --key=/etc/kubernetes/pki/etcd/healthcheck-client.key \
  snapshot save /secure-backups/etcd-snapshot.db
~~~

The certificate paths and endpoint above are examples from some kubeadm clusters; managed Kubernetes may not grant access to etcd or may provide backup/restore through the provider's control plane. Only execute this when you have operational authorization and have verified the endpoint, certificates, topology, and secure storage destination. Do not export private keys or copy certificates/keys into documentation.

Inspect snapshot information using the version-appropriate tool, for example:

~~~bash
etcdutl snapshot status /secure-backups/etcd-snapshot.db -w table
~~~

**Snapshot status is not equivalent to a successful restore test.** It helps inspect metadata/hashes according to the tool's features; you still need to run an isolated restore drill and verify that the API and workloads function after restore.

### 4.4. Restoring etcd Is a Sensitive Control Plane Recovery Operation

General process mindset:

1. Confirm the incident and decide on the restore point according to the accepted RPO.
2. Preserve current evidence/datasets; isolate write traffic and avoid split-brain.
3. Verify the snapshot, version compatibility, certificates/keys, member/quorum architecture, and application data backups at the corresponding point in time.
4. Restore into a **separate** data directory using the version-appropriate etcd tool; set member/cluster identifiers according to the intended topology.
5. Configure etcd/control-plane components to use the new data per the distribution's runbook.
6. Bring the API server and controllers back up, check health/quorum and resource state.
7. Reconcile volumes, PVs/PVCs, operators, and actual workload state; resolve discrepancies before opening normal traffic.
8. Verify critical business functions and record any data loss window or objects affected per RPO.

With modern etcd, `etcdutl snapshot restore` is the appropriate tool for snapshot restore in many etcd versions; the exact syntax also depends on member name, initial cluster, advertise peer URLs, token, and data directory. **Do not run restore commands into an active production data directory**; this is not a "re-apply YAML" operation.

### 4.5. What Can Go Wrong When Restoring to the Past?

Suppose an etcd snapshot was taken at 10:00. By 10:20:

- A new Deployment rolled out from v1 to v2.
- A PVC was replaced or rebound with new metadata.
- An operator created additional resources.
- The database received transaction data from 10:00 to 10:20.

If etcd is restored to 10:00 while the database volume remains at 10:20, the cluster will have a **time skew between the control plane and application data**. The goal is not always to "revert everything to 10:00" if matching backups do not exist; exact reconciliation steps and transaction preservation must be decided carefully.

Risks:

- Objects created after 10:00 may vanish from the API while their corresponding cloud resources still exist.
- Objects deleted after 10:00 may reappear.
- PV/PVC bindings, VolumeAttachments, or external load balancer metadata may no longer match external systems.
- Rotated Secrets/certificates require checking decryption capability and client compatibility.
- Controllers may perform reconciliation on the restored state, creating further changes.

Therefore, etcd restore is a **control plane disaster recovery** activity, not a simple fix for business data errors.

### 4.6. At-Rest Encryption Keys and Data Outside etcd

If resources such as Secrets are encrypted when stored in etcd, snapshots may contain ciphertext. `EncryptionConfiguration` files and key providers/key material usually need to be preserved **outside etcd**.

After restore, if the old configuration or key is missing, the API server may fail to decrypt stored data. In addition, there are certificates, kubeconfigs, external KMS details, and control plane configs located on the filesystem or other secret managers.

Do not treat a single `etcd-snapshot.db` file as a complete backup for all control plane nodes. The runbook must list all dependencies outside etcd.

## 5. Backing Up Application Data: Protecting Bytes and Transactions

### 5.1. Where Can Data Reside?

Kubernetes workloads can write data to:

| Storage Location | Examples | Lifecycle and Risks |
|---|---|---|
| Container writable layer | Files written directly inside container filesystem | Easily lost when container is recreated; not durable storage |
| `emptyDir` | Cache, temporary processing files, workspace | Tied to Pod lifecycle, lost when Pod is deleted/replaced |
| PVC/PV | Database files, uploads, application state | Persistent per storage, but requires separate backup and recovery |
| External object storage | Images, log archives, artifacts | Has its own versioning/retention policies; not covered by Kubernetes backup |
| External managed database | Managed PostgreSQL, MySQL, Redis with configurable durability | Uses that service's snapshots/PITR/backups |
| Queue or streaming platform | Event logs, offsets, stream state | Requires specialized backup/replication and retention mechanisms |
| External secret system | Tokens, credentials, keys | Must have a recovery plan for the source secret system |

**A PersistentVolume does not mean "backed up".** A PV allows data to outlive a Pod's lifecycle. If a user or application deletes data inside the volume, that deletion can be permanent without a backup or historical version.

### 5.2. Storage Snapshots and Database Backups Differ

A **CSI VolumeSnapshot** can create a volume snapshot when supported by the CSI driver and snapshot controller. In Kubernetes, VolumeSnapshot is an API object; the actual snapshot bytes are handled by the storage provider/CSI.

Illustrative example:

~~~yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: orders-db-volume-snap
  namespace: orders
spec:
  volumeSnapshotClassName: csi-snapshot-class
  source:
    persistentVolumeClaimName: orders-db-data
~~~

Requirements to use it:

- The cluster has VolumeSnapshot CRDs and the snapshot controller.
- The CSI driver supports snapshots with an appropriate `VolumeSnapshotClass`.
- The PVC and CSI volume meet the storage provider's constraints.
- Backup storage and retention are designed to survive the failure domain being protected against.

**A VolumeSnapshot is not automatically an off-cluster backup.** The snapshot may live in the same account, region, or storage array as the source volume, and may suffer the same outage or be deleted by retention policies. You must verify replication, export, cross-region/cluster restore capabilities, and run actual tests.

### 5.3. Crash-Consistent vs. Application-Consistent

A storage snapshot taken while a database is writing usually only guarantees a state similar to a **machine losing power at snapshot time** (*crash-consistent*), depending on storage. The database may need to replay WAL/journals on recovery; distributed transactions across multiple volumes may be out of sync.

An **application-consistent backup** coordinates with the application/database to ensure the capture can be restored consistently:

- Quiesce or freeze the workload using an appropriate mechanism.
- Flush filesystem/database buffers when needed.
- Use the database's backup API, such as logical dumps or physical backups combined with WAL/binlog.
- If data spans multiple volumes, use consistency groups or coordinated checkpoints.
- After backup, resume writes and verify files/artifacts via a restore test.

For PostgreSQL/MySQL, a raw volume snapshot does not automatically replace a database recovery plan. You must examine transaction log recovery, replication setup, backup parameters, and PITR capabilities of the engine in use.

### 5.4. Point-in-Time Recovery (PITR)

PITR allows restoring a database to a specific point in time using a base backup and a continuous chain of transaction logs (such as WAL or binlog).

Suppose:

~~~text
10:00  Base backup completed.
10:01–10:29  WAL/binlog continuously archived.
10:30  An accidental data deletion occurs.
10:31  Operations team detects it.
~~~

If the log chain is complete and the backup is valid, you can recover to just before the deletion within a defined time window. The RPO of PITR depends on log shipping lag, backup integrity, and the restore cutoff point.

**Do not rush to apply it directly to the running production database.** Restore to an isolated instance, verify the data, and choose how to bring the correct data back (cutover, logical restore, or a separate procedure) to avoid losing valid transactions that occurred after the incident.

## 6. RPO and RTO Determine the Backup Strategy

### 6.1. RPO: How Much Data Loss Is Acceptable?

**Recovery Point Objective (RPO)** is the maximum acceptable data loss measured in time in a recovery scenario.

Hypothetical examples:

- Database backup once per day: if an incident occurs near the end of the day, nearly 24 hours of data could be lost if no logs or recoverable replicas exist.
- Hourly snapshots: nearly 1 hour maximum loss assuming snapshots complete without error and no better recovery source exists.
- Base backup + continuous WAL archiving: can significantly lower RPO, depending on log archiving latency and restore verification.

RPO must be chosen for **business data**, not inferred solely from how often Deployment YAML is exported. Note that the calculations above are illustrative; failures in the backup/log chain or upload delays can make actual loss larger.

### 6.2. RTO: How Long Until the Service Is Back?

**Recovery Time Objective (RTO)** is the target time to recover.

RTO depends on:

- How long it takes to rebuild the API/control plane, CNI, CSI, DNS, and registry access.
- Restoring a database of N TB, network speed, and storage throughput.
- Whether services can be restored in parallel or must follow a dependency order.
- Time to replay transaction logs, run database consistency checks, and warm caches.
- Time to update LoadBalancers, DNS, certificates, IAM, secrets, and connection info.
- User verification procedures before reopening traffic.

A perfect backup that has never been restore-tested may **fail to meet RTO** in a disaster.

### 6.3. Selection Matrix by Data Type

| Component | Primary Backup Source | RPO to Consider | RTO to Consider |
|---|---|---|---|
| Deployment, Service, RBAC | Git/manifests, API backup tools | Committed/synced config change point | Time to provision cluster and apply resources |
| CRD/CR/operator | API backup + operator chart/version | Custom resource update interval | Installing CRD/operator and reconciling |
| Control plane state | etcd snapshot / provider backup | Interval since last snapshot | Recovering members/quorum/API |
| Database | DB backup + WAL/binlog/PITR or managed solution | Acceptable transaction loss | Restore/replay and data verification |
| Persistent file volume | CSI/volume backup and safe off-failure-domain copy | Snapshot/backup frequency | Transfer/attach and filesystem check |
| Object storage | Versioning, replication, object backup | Replication lag and retention | Ability to restore objects/buckets and permissions |
| Secrets/keys | Secret manager, regulated key backup | Rotation and re-issuance capability | Granting access, decryption, and starting workloads |
| External DNS/LoadBalancer | IaC/cloud configuration and provider DR | Config update currency | Propagation, cutover, endpoint verification |

Do not set the same RPO for all resources when costs and criticality differ. A frontend can be restored quickly from Git, while orders need PITR as close to the incident time as possible.

## 7. Three Scenarios: Which Recovery Layer to Choose?

### 7.1. Scenario A: Deployment Deleted by Mistake, Data Intact

Symptoms:

- API server and etcd are still operational.
- The Deployment was deleted; Services or ConfigMaps may remain.
- PVC and database are not lost.

Strategy:

1. Confirm which resources were lost, who modified them, and whether dependent resources were affected.
2. Restore manifests from Git, a verified chart version, or an appropriate API backup.
3. Wait for controllers to create Pods; verify images/Secrets/ConfigMaps/PVCs.
4. Confirm readiness, EndpointSlices, traffic, and application behavior.

**Do not restore all of etcd** just to recover a single Deployment; that action is overly broad and could revert many other valid changes on the cluster.

### 7.2. Scenario B: etcd Quorum Lost, PVCs Intact

Symptoms:

- API server cannot serve requests normally because it cannot read/write storage.
- etcd quorum cannot be recovered via normal member repair procedures.
- Application volumes remain on the storage backend.

Strategy:

1. Evaluate whether quorum can be restored without rolling back to a snapshot.
2. If restore is unavoidable, select the right etcd snapshot, check compatibility, and verify required keys/certificates.
3. Recover the control plane according to the distribution/cloud provider's runbook.
4. Reconcile PV/PVC states with real volumes and external resources.
5. Resynchronize controllers/operators, verify workloads and application data.

Especially with StatefulSets, avoid creating new Pods using a volume still held by a writer Pod on an unreachable node. Check fencing, access modes, and storage topology.

### 7.3. Scenario C: Data Deleted by Mistake in PostgreSQL, Kubernetes Healthy

Symptoms:

- Deployments/StatefulSets/Pods/Services are Ready.
- API server and etcd are normal.
- Tables or records in the database have disappeared.

Strategy:

1. Stop or limit further write impact if necessary and aligned with incident procedures.
2. Select the backup + WAL/PITR from before the deletion timestamp.
3. Restore to an isolated database environment; verify schema/row counts, constraints, and actual data.
4. Decide on merge, cutover, or controlled recovery based on transaction needs.
5. Perform end-to-end checks and business reconciliation.

**Restoring etcd in this scenario will not bring back the SQL table**; it only changes Kubernetes object state.

### 7.4. Scenario D: Loss of an Entire Cluster or Region

Requires coordinating all three layers:

- Provision a new control plane/cluster via IaC or provider workflow.
- Install CNI, CSI, DNS, ingress, policies, registry access, and operators/CRDs.
- Restore manifests or control plane snapshots per a supported approach.
- Restore Secrets, certificates, external dependencies, and application data.
- Restore Service endpoints, external DNS/LB, and client access per cutover plan.
- Verify data and SLO/RPO/RTO before ramping up traffic.

If building a new cluster and applying manifests from Git, you do not necessarily have to restore old etcd; however, you must know **what dynamic data and state** existed only in the etcd snapshot and were not managed in Git.

## 8. Non-Equivalent Backup Pairs

| Comparison | Key Distinction |
|---|---|
| GitOps repository vs. API export | Git holds desired manifests; export shows live objects and runtime metadata, but requires filtering to restore |
| API export vs. etcd snapshot | Export is selective at the resource level via API; etcd snapshot is control plane storage state at a point in time |
| etcd snapshot vs. CSI VolumeSnapshot | One holds Kubernetes state; the other holds volume data handled by the storage driver |
| PVC vs. PVC backup | A PVC is a storage claim/attachment, not a data backup |
| StatefulSet vs. database backup | StatefulSet maintains Pod identity and PVC templates; it does not create transaction backups |
| Database replica vs. database backup | Replication provides node fault tolerance; accidental deletes or corruption can replicate to replicas |
| VolumeSnapshot vs. PITR | Snapshot captures one point in time of a volume; PITR uses backup + transaction logs for finer recovery points |
| Same-cluster backup vs. off-failure-domain backup | In-environment backups can be lost in the same region/account/cluster failure; location must be independent per risk |
| Having a backup file vs. successful restore | File existence does not prove integrity, decryption keys, version compatibility, or meeting RTO |

A safe strategy must consider **blast radius**: recovering a small resource must not accidentally roll back the whole cluster; restoring one database must not corrupt other valid data.

## 9. Off-Cluster Dependencies Often Forgotten

Kubernetes is only one part of the system. Components to list in a backup inventory:

### 9.1. External Identity and Secrets

- Cloud IAM Role / Workload Identity bindings.
- Service account credentials and key rotation policies.
- Certificate issuers/CAs, certificate private keys, trust stores, and KMS/secret managers.
- Credentials for registries, databases, message brokers, or backup storage.

Do not store plaintext secrets in runbooks. Document their management location, owner, and how to verify access during restore.

### 9.2. Networking and Ingress

- Provider-managed DNS zones/records, TTLs, and endpoint update plans.
- Public/private LoadBalancers, static IPs, firewalls, WAFs.
- Ingress/Gateway configurations, TLS certificates, routes, OAuth callbacks, and webhook endpoints.
- NetworkPolicies, CNI, service mesh, and API extensions.

A restored Service may receive a different ClusterIP or LoadBalancer address. Do not assume external load balancer data is restored along with etcd.

### 9.3. Storage and Databases

- Compatible StorageClasses and CSI drivers.
- Backup locations, VolumeSnapshotClasses, and retention policies.
- AccessModes, PV reclaim policies, volume topology, encryption keys.
- Plans to synchronize database state with transaction logs and object stores.

For example, a PV with `persistentVolumeReclaimPolicy: Delete` can cause the volume to be deleted when the PVC/PV is released under certain workflows; `Retain` leaves data behind for manual handling. **Do not use changing reclaim policy as a "backup".** It only governs volume lifecycle when the resource is released.

### 9.4. Operators and Custom Resources

For operator-managed workloads:

1. Must restore the matching CRD version/schema.
2. Controller/operator must be compatible with the saved CRs.
3. Secrets/ConfigMaps or external systems used by the operator must be available.
4. Prevent a new operator from reconciling old state and accidentally deleting still-valid resources.
5. Verify conversion webhooks/admission webhooks are operational if needed.

A custom resource YAML cannot be applied if the CRD does not exist yet or the API version is no longer supported.

## 10. Designing a Backup Policy: Frequency, Retention, Location, Verification

### 10.1. Asset Inventory and Owners

Maintain a table for each service:

| Field | Illustrative Example |
|---|---|
| Workload | `orders-api`, `orders-db` |
| Owner | Orders Operations Team |
| Namespace | `orders` |
| Desired state | GitOps repository and chart releases |
| Control plane backup | etcd snapshot / provider-managed |
| Application data | PostgreSQL on PVC + object storage |
| Backup method | Native DB backup + WAL archival; volume snapshot if appropriate |
| RPO | 15 minutes |
| RTO | 2 hours |
| Backup location | Separate account/storage with retention |
| Restore test | Isolated environment, periodic transaction checks |
| Secrets/keys | Secret manager and encryption key lifecycle |

RPO/RTO values are illustrative only; they must be agreed upon with business needs and actual technical capabilities.

### 10.2. What Does a Useful Backup Need?

- **Automated:** scheduled execution with error handling.
- **Observable:** detects overdue backups, missing backups, checksum/upload failures, unusual size spikes.
- **Isolated:** separated from the failure domain and delete permissions/account of the primary workload when risk requires.
- **Secure:** encrypted in transit and at rest, least privilege, auditing, secret rotation.
- **Recoverable:** restore-tested with matching versions, storage drivers, networks, and dependencies.
- **Timestamped:** clear capture times for API objects, etcd, and application data.
- **Appropriate retention/immutability:** prevents a bug or compromised account from deleting all backups.
- **Defined RPO/RTO:** with actual metrics measured from drills.

### 10.3. Cross-Layer Consistency

Suppose:

~~~text
09:55  etcd snapshot
10:00  Database volume snapshot
10:03  GitOps deploys image v2
10:05  Database schema migration v2
10:10  Incident
~~~

If etcd is restored to 09:55, DB to 10:00, and v2 is deployed from Git, a **mismatch between application version and schema** can occur. Therefore, the runbook must define:

- Target common point for API/configuration and database.
- Whether migrations are backward/forward compatible.
- If using a database snapshot from a different point than etcd, which linked info will mismatch.
- Whether to restore before or after deploying workloads, and whether writers must be disabled until data is ready.
- Whether a safe application or schema rollback exists.

A system may need to prioritize preserving the latest transaction data rather than rolling back every Kubernetes object to the exact same timestamp; this decision belongs to recovery objectives and business consistency.

## 11. Recovery Runbook: Choosing the Path Before Acting

~~~mermaid
flowchart TD
    I["Incident detected"] --> A{"API server/etcd<br/>still operational?"}
    A -- "Yes" --> B{"Error only in<br/>API objects?"}
    B -- "Yes" --> C["Restore manifests/API objects<br/>at required scope"]
    B -- "No" --> D{"Application data<br/>lost/corrupted?"}
    D -- "Yes" --> E["Recover DB/PV/object data<br/>per RPO, PITR, and integrity"]
    D -- "No" --> F["Investigate app/network/storage<br/>before restoring"]
    A -- "No" --> G["Identify control plane failure,<br/>quorum, and provider options"]
    G --> H{"Need etcd restore?"}
    H -- "Yes" --> J["Select snapshot and restore<br/>per supported runbook"]
    H -- "No" --> K["Repair quorum/member/API<br/>without rolling back state"]
    J --> L["Reconcile resources with<br/>storage/external dependencies"]
    K --> L
    C --> M["Verify desired state,<br/>Pods/Endpoints/SLIs"]
    E --> M
    L --> M
~~~

### 11.1. Step 1: Identify the True Scope

Ask these questions:

- What error are users seeing? Is data lost, or is the workload merely not serving?
- Is the Kubernetes API still responding, or is the control plane failing?
- Are PVCs/volumes still present? Is the database engine still running?
- Which timestamps exist for Git/Helm manifests and API/etcd/data backups?
- Are there signs of accidental deletion, ransomware, corruption, or account compromise?
- Was the detection time later than the incident start time?

**Record timestamps** in UTC or with an explicit timezone; when picking a PITR point, time zone confusion can cause larger data loss than intended.

### 11.2. Step 2: Preserve Current State and Select a Restore Point

Before overwriting:

1. Isolate write paths if necessary to prevent further changes.
2. Collect read-only evidence, logs, and relevant backup IDs.
3. Verify checksums, retention, accessibility, and decryption keys.
4. Choose the recovery point according to RPO and acceptable data loss.
5. Confirm target system, storage capacity, and topology readiness.
6. Prepare a fallback plan if restore fails.

In systems with suspected compromise, verify clean backups and ensure credentials were not exposed before reopening the system.

### 11.3. Step 3: Recover by Layer

- **API objects:** prefer recreating desired state from managed sources; handle namespaces, CRDs/operators, Secrets, and PVCs before dependent applications.
- **Control plane:** restore quorum or etcd snapshot per topology/distribution; keep appropriate keys/certificates and check external state.
- **Application data:** restore DB/volumes/objects in an isolated environment or per cutover plan; do not allow two writers to use the same state outside supported mechanisms.
- **Integrations:** DNS/LB, IAM, certificates, connection strings, queues, webhooks, and external dependencies.

If restoring partially, do not run bulk apply/delete commands without knowing the diff between the new state and the captured state. Restoring can trigger controllers to automatically create or delete resources.

### 11.4. Step 4: Verify Recovery

Cross-check across layers:

~~~bash
kubectl get nodes -o wide
kubectl get namespaces
kubectl -n orders get deployments,statefulsets,services,pvc
kubectl -n orders get pods -o wide
kubectl -n orders get endpointslices
kubectl -n orders get events --sort-by=.lastTimestamp
~~~

Namespace and resource names are examples. If the control plane is not healthy yet, `kubectl` commands may fail; use distribution/provider tools to assess etcd/API first.

Deeper checks:

- Replicas are Ready, PVCs point to the right volume/data, storage is not ReadOnly or FailedMount.
- Database schema, critical record counts, transaction integrity, and latest data meet RPO.
- API/Ingress/DNS queries and end-to-end transactions succeed.
- Error rates, latency, message lag, data reconciliation, and dependent systems are stable.
- No stale background jobs/controllers are still running and writing bad updates.

**A restore test must prove both data and functionality.** Having the database process running is not enough; having files copied successfully is also not enough.

## 12. Safe Practice: Desired State vs. Actual Data

This lab only creates a **ConfigMap without real Secrets** in a separate namespace. It proves that a manifest can recreate an API object. The etcd/volume portions are discussed via scenarios so there is no need to touch the control plane or delete production data.

### 12.1. Prepare the Namespace and Manifest

~~~bash
kubectl create namespace lab-backup
kubectl -n lab-backup create configmap app-settings \
  --from-literal=GREETING=hello \
  --dry-run=client -o yaml > app-settings.yaml
~~~

The file `app-settings.yaml` is a client-generated manifest, which may or may not include the namespace depending on how it was invoked or the `kubectl` version. Since the goal is controlled recovery, inspect the file and ensure `metadata.namespace: lab-backup` before applying. Expected example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: lab-backup
data:
  GREETING: hello
~~~

If the generated file does not have `namespace`, add the proper field in the **lab file** before applying. Do not apply to the default namespace unintentionally.

~~~bash
kubectl apply -f app-settings.yaml
kubectl -n lab-backup get configmap app-settings -o yaml
~~~

### 12.2. Observe Source Manifest vs. API Object

Compare the file and API output:

- The manifest file contains `apiVersion`, `kind`, `metadata.name/namespace`, and `data`.
- The API output may contain `uid`, `resourceVersion`, `creationTimestamp`, and `managedFields`.
- Server-generated metadata does not need to be preserved verbatim when recreating the same object in a new cluster.

Do not export real Secrets for this lab.

### 12.3. Delete and Recreate the Object Only in the Lab

~~~bash
kubectl -n lab-backup delete configmap app-settings
kubectl -n lab-backup get configmap app-settings
kubectl apply -f app-settings.yaml
kubectl -n lab-backup get configmap app-settings -o jsonpath='{.data.GREETING}{"\n"}'
~~~

Expected results:

- After deletion, the API reports `NotFound`.
- After re-applying, the `GREETING` value is `hello`.
- The new object may have a different UID/resourceVersion.
- This is **API object recovery from a manifest**, not etcd or application data restore.

### 12.4. PVC Scenario Discussion

Suppose the lab namespace also has a PVC named `data-pvc` containing a file `orders.csv`. You only save the manifest:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data-pvc
  namespace: lab-backup
spec:
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: 1Gi
~~~

Question: if the PVC and source volume are completely deleted, and then this YAML is re-applied, does `orders.csv` automatically return?

**No.** In a cluster with dynamic provisioning, you may get a new empty volume. To recover the file, you need a volume/file backup or data in another durable location. If the old PV still exists with `Retain` and has an appropriate rebind procedure, the outcome may differ, but you should not rely on that instead of backups.

### 12.5. Cleanup

Delete only the namespace created by the lab, once certain it contains no other resources:

~~~bash
kubectl delete namespace lab-backup
~~~

The manifest file on the practice machine can be kept for comparison; it contains no secret data. If you created a real PVC, check its reclaim policy and data before deleting the namespace because deletion can trigger releasing or deleting the volume per policy.

### 12.6. Lab Completion Criteria

- Explain why a ConfigMap can be recreated from a manifest while its UID is not preserved.
- Distinguish an API export from an etcd snapshot.
- Confirm that a PVC manifest does not contain the volume's bytes.
- Choose the approach for three incidents: lost Deployment, lost etcd, lost SQL data.
- List the evidence to check before declaring recovery successful.

## 13. Extended Scenario: Designing Recovery for a Stateful Service

Suppose `orders` consists of:

~~~text
orders-api Deployment (3 replicas)
    |
    v
orders-db StatefulSet (3 replicas)
    |
    v
PVC / CSI volumes

External object storage: PDF invoices
GitOps: Deployment, Service, StatefulSet, Ingress, RBAC
Secret manager: DB credentials and TLS keys
Control plane: etcd
~~~

Proposed recovery map:

| Component | Planned Backup/Recovery | Post-Restore Check |
|---|---|---|
| GitOps manifests | Repository/registry storing chart and image versions | Apply right version, readiness, endpoints |
| Secrets and certificates | Secret manager + key escrow per policy | Credentials work, TLS valid |
| Database CRD/operator | Compatible version and custom resource backup | Operator reconciles properly |
| etcd | Periodic snapshot per self-managed/provider method | API/etcd health, resources, and controllers |
| Database | Native backup + WAL/PITR + restore test | Schema, row count, transaction consistency |
| PVC/CSI snapshot | Supplemental storage snapshot plan if suitable | Attach/read works, data verified |
| PDF invoices | Object versioning and independent backup/replication | Object count, checksum, access paths |
| DNS/Ingress/LB | IaC/provider configuration | Domain, TLS, routing, and smoke test |
| Business outcomes | Order transaction verification runbook | Request success, consistency, RPO/RTO |

If the incident is only in the Deployment, restore from Git. If database data was accidentally deleted, use PITR. If etcd is lost, restore the control plane and then **reconcile storage/app data**. If the entire region is lost, all of the above sources may be needed in a new region/cluster.

### 13.1. Version and Migration Reconciliation

An older DB backup may contain schema v1 while the current image requires schema v2. The runbook must record:

- Image/Helm release version compatible with the database restore point.
- Migration execution order, idempotency, and backward compatibility.
- Driver version and how the operator manages the database.
- Credential and certificate change timestamps.

Do not return full traffic immediately when Pods become Ready without passing business and data smoke tests.

## 14. Common Mistakes

| Misconception | Why It Is Wrong | How to Fix |
|---|---|---|
| "We backed up all YAML so the database is safe." | YAML does not contain DB/PV data | Have separate data backups, transaction logs, and restore tests |
| "An etcd snapshot is a full-cluster backup." | etcd does not contain PV bytes, external DBs, or object stores | Coordinate both control plane and app data |
| "PVCs are persistent so they don't need backups." | Persistence prevents data loss on Pod replacement, not accidental deletion/corruption | Use backups/storage snapshots and off-failure-domain storage policies |
| "Three etcd members mean three backups." | Replication syncs bad changes too | Take periodic snapshots, keep independent copies, and test restores |
| "A VolumeSnapshot means an off-region copy." | Snapshots may share the same backend/failure domain | Verify replication/export and actual location |
| "A database backup completing is enough." | WAL might be missing, corrupt, or un-restorable | Test restores, checksums, and transaction consistency |
| "Just restore etcd to yesterday to get back one ConfigMap." | May roll back every other resource | Restore the specific object from Git/export with smaller blast radius |
| "Exporting `kubectl get all` is enough." | `all` does not cover every resource | Inventory all kinds that require backup |
| "Base64 Secrets in YAML are already secure." | Base64 can be decoded directly | Encrypt, apply RBAC, do not commit to unsuitable repos |
| "etcd backup automatically includes at-rest decryption keys." | Keys/configs may reside outside etcd | Back up and manage keys per policy, and test |
| "Restoring etcd and DB to any two points is consistent." | Different timestamps can misalign PVs/API/app | Design coordinated recovery points |
| "Database replicas replace PITR." | Accidental deletes can be applied immediately to replicas | Use independent backups, WAL/binlog, and retention |
| "Pod Running means recovery is complete." | App may have wrong schema/data or unready endpoints | Run smoke tests, check SLIs, and reconcile data |
| "Keeping a backup file on the same node is safe." | Losing the node/volume can lose the backup too | Store outside the failure domain with independent permissions |

## 15. Knowledge Check

**Scenario A:** You have Helm values files and StatefulSet manifests, but no MySQL data backup. The node storing the volume fails unrecoverably.

**Analysis:** You can recreate the workload, but **you cannot assume MySQL data is recovered**. You need a database/volume-level backup or a usable replica, followed by verification.

**Scenario B:** All three etcd members are healthy, but an account accidentally deletes hundreds of Namespaces and API objects.

**Analysis:** Replication does not protect against valid delete operations. Selectively restore from Git/API backup if sufficient; full etcd restore is a broader option whose impact must be evaluated.

**Scenario C:** etcd snapshot taken at 12:00, database volume snapshotted at 12:30, and the application updated the schema at 12:15.

**Analysis:** Restoring both directly can cause API/object and schema mismatches. Check version compatibility, migrations, and coordinated recovery point plans.

**Scenario D:** Secrets are encrypted at rest in etcd; the snapshot exists, but the old encryption key configuration file was lost.

**Analysis:** There is a risk of being unable to decrypt the data. Preserve keys/configs/provider dependencies outside etcd and test restores.

**Scenario E:** A VolumeSnapshot succeeds, but the storage account holding both the volume and the snapshot is deleted.

**Analysis:** The snapshot was not separated by failure domain, so it does not protect against this scenario. An independent backup or replication plan is required.

**Scenario F:** Restoring PostgreSQL to a new instance succeeds, yet the API reports Ready and generates invoices with wrong amounts.

**Analysis:** Requires data reconciliation and business smoke tests; never mark recovery complete just because containers are running.

**Scenario G:** GitOps applies Deployment, PVC, and Service on a new cluster. Pods run, but old data is gone.

**Analysis:** The cluster recreated the desired state, while the PVC may have been dynamically provisioned as a blank volume. Bytes must be restored from an app data backup source.

**Scenario H:** Backups run every 6 hours, while the application requires an RPO of 15 minutes.

**Analysis:** The current backup plan does not meet requirements unless additional logs/PITR or data sync sources meet the target. Adjust the plan, test restore, and measure actual RPO.

## 16. Practical Checklist Before Claiming "Backed Up and Recoverable"

### A. Scope

- [ ] Listed critical namespaced and cluster-scoped API objects.
- [ ] Have manifest/chart/image version sources and compatible CRDs/operators.
- [ ] Have etcd/provider backups along with required control plane dependencies.
- [ ] Have DB/PV/object data backups, including transaction logs if PITR is needed.
- [ ] Have a plan for Secrets/KMS/certificates/identities.
- [ ] Have mappings for PVC ↔ actual volume/snapshot/backend and external resources.

### B. Protection

- [ ] Backups have schedules, retention, and alerts on failure/overdue runs.
- [ ] Backups are stored independently from the failure domains being defended against.
- [ ] Encryption, RBAC, auditing, secret rotation, and protection against unauthorized deletion are in place.
- [ ] Checksum/integrity verification or equivalent checks exist.
- [ ] Recoverable with current Kubernetes, CSI, DB, and operator versions.

### C. Recoverability

- [ ] Selected and tested restore points per RPO.
- [ ] Measured cluster/control plane rebuild time and data recovery time per RTO.
- [ ] Clear ordering for Namespace/CRD/RBAC/Secret/Storage/Workload.
- [ ] Verified PV/PVC and data bytes after restore.
- [ ] Verified API availability, EndpointSlices, DNS/Ingress, and user SLIs.
- [ ] Reconciled data and tested critical transactions.
- [ ] Defined cutover/rollback decisions and accountable owners.

## 17. Key Takeaways

1. **API object backups** preserve configuration and desired state. A PVC manifest is only a storage request and does not contain volume data.
2. **etcd snapshots** store control plane state at a point in time, including many API resources, but do not contain database files on PVs.
3. **Application backups** protect bytes and transactions; they may require CSI snapshots, native database backups, WAL/binlog/PITR, or object store backups.
4. **Replicas are not backups.** Bad data or accidental deletions can propagate to replicas; independent restore points are required.
5. **RPO and RTO must be designed per service**, not inferred from having backup files or successful backup jobs.
6. **Cross-layer consistency matters.** Restoring etcd, PVCs, and databases to different timestamps can cause divergence.
7. **Secrets and encryption keys are part of the DR plan.** Backups containing Secrets must be protected; losing keys can render snapshots unusable.
8. **Safe restore drills in an isolated environment** verifying data, dependencies, readiness, and transactions are the standard for proving a backup's real value.

When an incident happens, start by asking: **"Did we lose API objects, control plane state, or application data?"**. Choosing the right backup layer, determining the restore point, and reconciling desired state against actual data enables safe, verifiable Kubernetes recovery that meets operational goals.
