# Backing Up Manifests and Persistent Data of ACK Applications on Alibaba Cloud

## 1. Context: What Must Be Restored to Recover a Kubernetes Application?

A learning platform on **Alibaba Cloud Container Service for Kubernetes (ACK)** may combine a **Spring Boot** API Deployment, a report-generation Job worker, a StatefulSet using a PersistentVolumeClaim (PVC), an **ApsaraDB RDS** database, and student files in **Object Storage Service (OSS)**. If the cluster is accidentally deleted or a bad release corrupts data, merely redeploying the Java container image will not restore the system to its pre-incident state.

Two **independent questions** must be answered:

1. **Recovering Kubernetes application configuration:** Where are Namespaces, Deployments, StatefulSets, Services, Ingresses, ConfigMaps, ServiceAccounts, RBAC, PVCs, NetworkPolicies, and related objects recreated from?
2. **Recovering persistent data:** Where do the actual bytes in cloud disks, NAS, OSS, and RDS reside, how are they backed up, and to what point in time can they be restored?

And a third question: **Will the restored system actually run in the target environment?** You also need clusters, nodes, StorageClasses, CNI, CSI, RAM permissions, KMS keys, image registries, and network paths to RDS/OSS. Even a valid backup fails to recover the service if any prerequisite is missing.

This lesson belongs to the **Kubernetes Deployment and Operations** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, which teaches building secure applications on Alibaba Cloud across ECS, VPC, RAM, OSS, databases, containers, serverless, monitoring, and cost control.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

- Classify Kubernetes configuration, application state, and external out-of-cluster data.
- Distinguish **GitOps/IaC source of truth**, runtime YAML exports, **ACK Backup Center Application Backup**, and **Data Protection**.
- Explain how Backup Center uses **Velero + OSS** for resource YAML, **ECS disk snapshots** for cloud disks, and **Cloud Backup** for other volumes.
- Identify what is **not backed up automatically**: unmounted volumes in Application Backup, `emptyDir`, RDS as an independent service, and out-of-scope external resources.
- Define **RPO/RTO**, backup schedules, retention, and consistency guarantees per data tier.
- Design restores into another cluster (same-region or cross-region), knowing volume and StorageClass limitations.
- Configure RAM/Kubernetes RBAC permissions, secret security, KMS, auditing, and accidental-deletion protection for backups.
- Execute a Spring Boot + PVC lab, validate snapshot/manifest restores, verify checksums, readiness, and rollback in a test environment.

## 2. Classifying Assets That Need Backup

### 2.1. An ACK Application Is More Than Pods

~~~mermaid
flowchart TB
    USER["Students / Instructors"] --> LB["ALB / Ingress"]
    LB --> API["Spring Boot Deployment / Pods"]
    API --> WORK["Worker / Job"]
    API --> RDS[("RDS MySQL - business data")]
    API --> OSS[("OSS - documents, videos")]
    WORK --> PVC[("PVC / PV - cloud disk / NAS")]
    API --> CFG["ConfigMap, Secret references, ServiceAccount"]
    CFG -. "Kubernetes objects" .-> API
    BACKUP["Backup policies"] --> MAN["Manifests + object metadata"]
    BACKUP --> PVBACK["Volume snapshots / file backups"]
    BACKUP --> DBBACK["RDS backups / PITR"]
    BACKUP --> OBJBACK["OSS versioning / backups"]
    MAN -. "Restores" .-> API
    PVBACK -. "Restores" .-> PVC
    DBBACK -. "Restores" .-> RDS
    OBJBACK -. "Restores" .-> OSS
~~~

This is a **logical** diagram. A real service might omit PVCs or use multiple databases. There is no single "back up the entire cluster and every linked cloud resource" button covering every component in this diagram.

### 2.2. Asset-by-Asset Backup Matrix

| Asset | Examples | Primary Protection | Common Misconception |
|---|---|---|---|
| Team-owned Kubernetes manifests | Deployment, Service, HPA, RBAC, NetworkPolicy | Git + Helm/Kustomize/IaC with version control | Git does not capture runtime state created later |
| Point-in-time Kubernetes resource state | Deployment, StatefulSet, PVC/PV YAML, ConfigMap | ACK Backup Center Application Backup / Velero → OSS | PVC YAML contains no bytes from the underlying disk |
| Cloud disk backing a PVC | StatefulSet ESSD | ECS snapshot via CSI / Backup Center | Snapshots may be only crash-consistent |
| NAS, CPFS, OSS-mounted, or local file volumes | File-storage PVCs | Cloud Backup per supported volume type | Cross-region support via Backup Center has limits |
| RDS MySQL/PostgreSQL | Learner records, transactions | RDS managed backups, log backup/PITR where supported | Backing up API Pods does not back up RDS |
| Objects in business OSS buckets | PDFs, videos, images | OSS Versioning, Cloud Backup, policy-compliant replication | CORS, PVC YAML, and Velero do not back up bucket objects |
| Kubernetes Secrets | API tokens, DB credentials | External secret manager/KMS + controlled restore | Exporting plaintext/Base64 Secret YAML is high-risk |
| Container images | Spring Boot containers | ACR repository + image digests, retention/replication | Restoring a manifest whose image was deleted fails to pull |
| Cluster-wide configuration | CRDs, controllers, StorageClasses, Admission, CNI | IaC/add-on inventory + cluster bootstrap automation | Not all system namespaces are backed up/restored |
| Runtime caches, `emptyDir`, process memory | Temp caches, in-container files | Design to rebuild or checkpoint externally | `emptyDir` and writable layers are not persistent storage |

### 2.3. Three State Categories

**Group A — Reproducible from source and config.** Deployments, Services, non-secret ConfigMaps, NetworkPolicies, HPAs. Primary source should be GitOps/IaC, supplemented by runtime backups for rapid recovery and drift visibility.

**Group B — Persistent data inside ACK.** PVCs/PVs backed by cloud disks, NAS, or filesystems; back up **both Kubernetes metadata and underlying storage bytes**.

**Group C — External out-of-cluster data.** RDS, business OSS buckets, managed message brokers, KMS keys. Restore via **each service's native backup mechanism**, logically aligned in time with app backups.

## 3. RPO, RTO, and Data Consistency

### 3.1. Two Quantitative Targets

- **Recovery Point Objective (RPO):** Maximum tolerable data loss measured in time. A 15-minute RPO means the business can lose at most 15 minutes of changes in a worst-case failure if the backup strategy executes reliably.
- **Recovery Time Objective (RTO):** Maximum tolerable time from incident declaration until useful service is restored.

Illustrative **exercise targets**:

| Component | Assumed RPO | Assumed RTO | Strategy |
|---|---|---|---|
| Deployment/Service manifests | Last committed & deployed change | 1 hour | GitOps + ACK Application Backup |
| Student transaction RDS | 15 minutes | 2 hours | RDS backup + PITR/log backup if supported |
| Intermediate report PVC | 1 hour | 2 hours | Snapshots / Cloud Backup by volume type |
| Student submission OSS | ≤ 1 hour | 4 hours | Versioning + appropriate backup/replication |
| Rebuildable cache | Total cache loss acceptable | 30 minutes | Rebuild from authoritative data sources |

These numbers are **study assumptions**, not Alibaba Cloud SLAs. Scheduling hourly backups **does not guarantee** a 1-hour RPO if jobs silently fail or run for hours.

### 3.2. Real RPO Depends on Successful Backups

Suppose a PVC has a 60-minute RPO:

~~~text
01:00 Snapshot succeeds
02:00 Scheduled snapshot FAILS
03:00 Snapshot starts, not yet finished
03:20 Incident strikes

Latest usable restore point: 01:00
Potential data loss: 2 hours 20 minutes
=> Violates the 60-minute RPO.
~~~

Always alert on **age of the latest successful backup** (`last_successful_backup_age`), not merely whether a schedule exists.

### 3.3. Crash-Consistent vs. Application-Consistent

**Crash-consistent snapshots** capture block data at an instant roughly equivalent to a sudden power loss. Filesystems usually mount cleanly, yet multi-file writes or database transactions may be inconsistent.

**Application-consistent backups** coordinate with the app: pausing writes, flushing buffers, checkpointing, or using database-native backups. For RDS, managed backup/PITR is far better than snapshotting a PVC unaware of DB transactions.

If uploads go to OSS while metadata lands in RDS, restoring RDS to 10:00 and OSS to 09:00 leaves RDS rows pointing to missing OSS objects. Design **aligned timestamps, idempotency, and post-restore reconciliation**.

### 3.4. Applications Must Be Built to Recover

Spring Boot apps must:

- Avoid hard dependencies on single Pod or node IPs.
- Run safe, versioned DB migrations with rollback compatibility.
- Implement liveness/readiness probes, timeouts, and bounded retries.
- Separate authoritative state files from rebuildable caches.
- Read secrets/credentials cleanly in the restored target environment.
- Record app manifest versions and image digests alongside backups.

## 4. Backing Up Manifests: GitOps Does Not Replace Runtime Backups

### 4.1. Git as Desired-State Source of Truth

A GitOps repo layout might look like:

~~~text
learning-platform/
  base/
    deployment.yaml
    service.yaml
    hpa.yaml
    networkpolicy.yaml
  overlays/
    staging/
      kustomization.yaml
      patches.yaml
    production/
      kustomization.yaml
      patches.yaml
  infrastructure/
    ack-cluster.tf
    nodepools.tf
    rds-oss-references.tf
~~~

This tree is an **illustrative lecture example**, not generated files. Keep Git contents under peer review, CI validation, and secret scanning.

**Pros:** Auditable desired state, diffs, versioned rollbacks, reusable across new clusters.

**Limits:** Controllers/add-ons generate runtime objects absent from Git; CRD/API versions evolve; and PVC bytes, DB rows, and OSS objects **never live in manifests**.

### 4.2. Exporting Runtime YAML for Inventory

In an authorized cluster:

~~~bash
# Read-only inspection of application Kubernetes resources.
kubectl config current-context
kubectl get deploy,sts,ds,svc,ingress,hpa,configmap,pvc \
  -n learning-prod -o wide

# Inspect specs of a specific Deployment and PVC.
kubectl get deployment learning-api -n learning-prod -o yaml
kubectl get pvc reports-data -n learning-prod -o yaml

# Inspect StorageClasses and CSI provisioners.
kubectl get storageclass
kubectl get pv
~~~

**Never commit outputs containing secrets, tokens, or sensitive endpoints to public Git.** Even `ConfigMap` exports can contain sensitive infrastructure details. Never treat `kubectl get secret -A -o yaml` as a default backup strategy.

### 4.3. Why `kubectl get -o yaml` Is Not a Standard Backup

Live YAML contains server-generated fields:

- `metadata.uid`, `resourceVersion`, `managedFields`, `creationTimestamp`.
- `status` and controller conditions.
- `spec.nodeName`, scheduler bindings, and volume bindings.
- Controller annotations/checksums and cluster-specific IDs.

Applying raw exports blindly to another cluster causes errors, conflicts, or broken bindings. Use **clean GitOps manifests** or Backup Center restore workflows designed to sanitize Kubernetes object metadata rather than raw `kubectl get` dumps.

### 4.4. Preserve Helm/Kustomize and CRDs

Beyond app manifests, inventory:

- **Helm chart versions + values** or **Kustomize overlays**.
- **CustomResourceDefinitions (CRDs)** and their controllers (e.g., ALB Ingress, cert-manager, DB operators).
- **StorageClasses and CSI drivers**.
- **Namespaces, quotas, RBAC, NetworkPolicies**.
- **Container registries** and pull credentials.
- **IAM/RAM roles, KMS keys, VPCs/subnets/SGs**.
- **GitOps bootstrap** configs and repo access.

Restoring a Custom Resource before its CRD and controller exist in the target cluster either fails or creates inert objects.

## 5. Persistent Data: PVC, PV, StorageClass, and Where Bytes Live

### 5.1. Objects to Distinguish

- **PersistentVolumeClaim (PVC):** Namespace-scoped storage request, e.g., 20Gi, `ReadWriteOnce`.
- **PersistentVolume (PV):** Cluster-scoped volume representation bound to backend storage.
- **StorageClass:** Defines provisioner, zone topology, default reclaim policy, and driver options.
- **CSI driver:** Connects Kubernetes to ECS cloud disks, NAS, or storage backends.
- **VolumeSnapshot:** Kubernetes CSI snapshot object (when API and driver support it).

~~~mermaid
flowchart LR
    STS["StatefulSet / Pod"] --> CLAIM["PVC reports-data"]
    CLAIM --> PV["PV volume-xxx"]
    PV --> CSI["ACK CSI driver"]
    CSI --> DISK[("ECS cloud disk")]
    DISK --> SNAP[("ECS Snapshot")]
    POLICY["ACK Backup Center"] --> YAML[("OSS: YAML backups")]
    POLICY --> SNAP
~~~

**Key distinction:** PVC/PV YAML copies capture **references and metadata**, whereas snapshots/Cloud Backup protect **actual bytes**. Restoring PVC YAML alone does not restore filesystem files.

### 5.2. Matrix by Volume Type

| Workload Storage | What ACK Backup Center Uses | Conditions / Limits |
|---|---|---|
| Cloud disk (ECS ESSD) PVC | ECS disk snapshots via CSI (supported configs) | Requires snapshot service, CSI, and cloud API permissions |
| NAS / CNFS NAS | File-level Cloud Backup (supported configs) | Requires CNFS/CSI/Cloud Backup and internal network |
| CPFS | Cloud Backup | Verify regional and feature support |
| OSS-backed volume | Cloud Backup for mounted data volumes | **Does not** back up all objects in arbitrary OSS buckets |
| Backup-Center-supported local volumes | Cloud Backup per driver and conditions | Differs from portable disks; verify restore behavior |
| Off-tree drivers like NFS/Ceph | Cloud Backup for supported types | Requires compatible driver/endpoint |
| `emptyDir`, memory volumes | No persistent backup guarantee | Design data to be rebuildable |
| Managed RDS database | **Excluded from PVC backups** | Use RDS backup/PITR or dedicated DB backups |
| Unmounted business OSS buckets | **Excluded from volume backups** | Use OSS versioning/backup/replication independently |

Per the **ACK Backup Center overview updated September 9, 2026**, for **cross-region migrations including volume data**, Backup Center integration **only supports cloud disks**. Backing up NAS/OSS volumes within one region does not mean the same cross-region workflow can migrate their bytes.

### 5.3. Backup Center Application Backup Only Covers Mounted Volumes

An easily overlooked limitation:

- **Application Backup:** Backs up application resource YAML and can optionally enable **Mounted Volumes** to back up data attached to in-scope Pods.
- If a PVC is **not currently mounted to a Pod**, Application Backup may **skip backing up that PVC's data**.
- **Data Protection:** Focuses directly on **PVC/PV volume data**, letting you select **All Volumes**, storage types, or specific PVCs.

To protect **unmounted PVCs**, never rely solely on Application Backup; use Data Protection or dedicated volume backups and verify job records.

### 5.4. Zone Constraints, RWO, and Topology

Cloud disks are typically tied to an **availability zone**. Restoring disk data from snapshot into a same-region cluster may require:

- Node pools/vSwitches in a **compatible target zone**.
- A StorageClass supporting the disk type and zone.
- CSI provisioner and snapshot/restore permissions.
- Ensuring two Pods across two clusters never mount the same `ReadWriteOnce` disk improperly.
- Using new PVC names or detach/cutover steps to avoid resource conflicts.

For **NAS** with multiple writers, coordinate application-level consistency across Pods. Never assume restoring a NAS copy across clusters lets both clusters write independently without conflict.

## 6. ACK Backup Center: Architecture and Components

### 6.1. Mechanisms by Resource Type

Per Alibaba Cloud Backup Center architecture:

1. **Velero** serializes Kubernetes resources as YAML into an **OSS backup vault**.
2. For **ECS cloud disk PVs**, Backup Center triggers **ECS snapshots** for point-in-time data protection.
3. For **NAS, CPFS, OSS-mounted, local, or other supported sources**, **Cloud Backup** handles file-level backups where supported.
4. During restore, controllers and CSI recreate Kubernetes objects and hydrate volumes by type.

~~~mermaid
flowchart TB
    ACK["ACK managed cluster"] --> CTRL["migrate-controller / csdr"]
    CTRL --> VEL["Velero resource backup"]
    CTRL --> CSI["ECS CSI snapshots"]
    CTRL --> HBR["Cloud Backup"]
    VEL --> OSSB[("OSS backup bucket / vault")]
    CSI --> ES[("ECS disk snapshots")]
    HBR --> HBV[("Cloud Backup repositories")]
    OSSB --> REST["ACK restore workflow"]
    ES --> REST
    HBV --> REST
    REST --> NEWACK["Original or target ACK cluster"]
~~~

**Backup Center is an orchestrator**, not a single monolithic backup storage engine. This impacts **RAM permissions, billing, and restore failure modes**.

### 6.2. Components and System Namespace

In an ACK managed cluster, install **`migrate-controller`** via **Operations → Application Backup** if not already present. Installation creates namespace **`csdr`** housing controllers, Velero, and helper clients.

Never delete `csdr`, tamper with its finalizers, or back it up arbitrarily. Per ACK docs, Backup Center runs its own **sync mechanism** between the cluster and the vault.

Do not restore system namespaces like `kube-system`, `kube-public`, or `kube-node-lease` from another cluster as ordinary apps; provision system components cleanly on the target cluster.

### 6.3. Version and Storage Prerequisites

Some Backup Center feature pages mention Kubernetes 1.16+, while the **component installation guide updated September 29, 2026** requires **Kubernetes 1.18+**. Disk snapshot workflows also require **Kubernetes 1.18+, CSI**, and a compatible CSI version (e.g., 1.1.0+ per backup guides).

**Safe practice:** Check installation prerequisites for your **exact cluster type and version** rather than assuming "1.16+" enables every feature. Clusters using legacy **FlexVolume** are unsupported under current installation guides; plan a CSI migration first.

ACK Serverless/Edge editions have **specific volume backup limits**, so this lab targets an **ACK managed cluster with CSI support**.

### 6.4. RAM and Kubernetes RBAC Permissions

Backup Center operators need:

- Backup/restore rights on **Kubernetes APIs/CRDs** in `csdr` and target namespaces.
- Cloud API/service-role permissions to read/write the **OSS backup vault**.
- **ECS disk snapshot** permissions for cloud disks.
- **Cloud Backup** permissions for file volumes.
- Rights to recreate PVCs/PVs, StorageClass mappings, Ingresses, and app objects in target scopes.

In ACK managed clusters, prefer **service roles / console-managed authorization** rather than creating long-lived RAM AccessKeys or granting wildcard `AdministratorAccess` to silence errors. Official docs note that naming the bucket with prefix `cnfs-oss-` simplifies OSS permission setup.

Backup access **can read manifests containing Secrets**; guard backup operator accounts and the OSS backup bucket as sensitive assets.

## 7. Preparing a Backup Plan Before Scheduling

### 7.1. Inventory by Service and Namespace

Sample inventory for a learning app:

| Group | Resource | Owner | Backup Tool | Where Restored |
|---|---|---|---|---|
| App Kubernetes | Deployment `learning-api` | Platform team | GitOps + Application Backup | Target ACK cluster |
| App config | Service, Ingress, ConfigMap | Platform team | GitOps + Application Backup | Target ACK cluster |
| Identity | ServiceAccount, RBAC | Security team | IaC + controlled backup | After reviewing target RBAC |
| Persisted reports | PVC `reports-data` on ESSD | App team | ECS snapshot / ACK Data Protection | New PVC/disk |
| DB | ApsaraDB RDS MySQL | DBA | RDS managed backup + PITR | Restored RDS instance |
| Course files | OSS `learning-files` | Content team | Versioning / OSS backup / CRR | Restored bucket/versions |
| Images | ACR image by digest | DevOps | ACR retention/replication | Target region registry |
| Secrets | KMS / Secrets Manager | Security team | Governed key/secret policies | Target identity and secret store |

Record **resource IDs, account/region/zone, retention, encryption keys, backup status, RPO/RTO, owners, and restore test evidence**. An inventory spreadsheet aids operations, though it never replaces actual backups.

### 7.2. Choosing Backup Scopes

**Application Backup with volumes:** When manifests and mounted PVC data must recover together near the same point in time; useful for StatefulSets or stateful Deployments.

**Application Backup without volumes:** When snapshotting manifests/runtime objects while volumes are backed up independently or workloads are stateless.

**Data Protection:** When protecting unmounted PVCs/PVs or decoupling volume backups from application manifests.

**Separate RDS/OSS:** Always independent workflows when data lives in managed RDS or business OSS buckets not managed as Pod volumes.

### 7.3. Illustrative Backup Policy

~~~yaml
# Strategy specification document, NOT an ACK Backup Center CRD spec.
backupPolicy:
  environment: production
  namespaces:
    - learning-prod
  applicationManifests:
    source: "GitOps and ACK Application Backup"
    schedule: "every 6 hours"
    retentionDays: 30
  mountedCloudDisks:
    backup: "ACK Backup Center + ECS snapshots"
    schedule: "hourly where supported and verified"
    retentionDays: 14
  database:
    backup: "RDS managed full + log backup/PITR"
    rpoMinutes: 15
  oss:
    protection: "versioning and independent scheduled backup"
  recovery:
    testRestoreInterval: "monthly"
    regionDrillInterval: "quarterly"
~~~

This is a **hypothetical policy**. Never blindly configure hourly snapshots without checking product limits, data volume, and budgets. RDS and Cloud Backup retentions are configured in their respective consoles.

## 8. Creating a Backup Vault on OSS

### 8.1. What Is a Backup Vault?

Backup Center associates a **backup vault/repository** with an OSS bucket storing **Kubernetes resource YAML** backups. Volume bytes are protected via snapshot/Cloud Backup mechanisms.

Per 2026 console docs:

- In **ACK Console → Multi-cluster → Backup Center**, create a **Backup Vault**.
- Select region, vault name, OSS bucket, and optional subdirectory.
- For **ACK managed clusters**, prepare a bucket prefixed `cnfs-oss-...` in the matching region for streamlined permissions.
- A vault in the same region can be shared across ACK clusters per Backup Center rules.

**Important:** Per documentation, a vault/repository **cannot be modified after creation**—only deleted; never test-delete a vault holding active backups. Recreating the same name after deletion can also hit constraints, so enforce strict governance and ownership.

### 8.2. Protecting the Backup Bucket

- **Private bucket:** Never `public-read` or `public-write`.
- Least-privilege access limited to the backup service and authorized DR personnel.
- Enable access logging/auditing, deletion alerts, bucket policies, and encryption.
- Manage lifecycle/retention **strictly via Backup Center policies**—never add raw OSS lifecycle rules that delete backups prematurely.
- Deny `oss:DeleteObject` to routine deployment accounts on backup buckets.
- If using CMK/KMS, document key dependencies in the DR runbook; encrypted backups are useless without keys.
- Consider cross-account/WORM **ransomware-resistant copies** isolated from production credentials.

Never put YAML backups containing Secrets inside a bucket shared with public student uploads.

## 9. Running Application Backup in the ACK Console

### 9.1. Installing Components and Verifying

1. Open **ACK Console → Clusters → target cluster**.
2. Open **Operations → Application Backup**.
3. If uninstalled, click **Install** for `migrate-controller` and complete authorization prompts.
4. Confirm the vault is created and connected.
5. Verify Pods in `csdr` are healthy:

~~~bash
kubectl config current-context
kubectl get pods -n csdr
kubectl get deployments -n csdr
kubectl get backuplocation -n csdr
~~~

**If Backup Center is not installed**, these commands return `NotFound` or missing namespace—that does not indicate a broken Kubernetes cluster.

### 9.2. Creating an Instant Backup

In **Operations → Application Backup → Instant Backup**:

1. Select an accessible **Backup Vault**.
2. Select **Backup Type: Application Backup**.
3. Select `learning-prod` or your authorized test namespace.
4. Set **Backup Volume: Mounted Volumes** if mounted PVC data is needed; choose `Disable` for YAML-only backups.
5. Optionally filter by labels/resource types; review excluded types.
6. Set **Validity Period/retention** per policy and submit the job.
7. Monitor **Backup Records** for completion.

Per documentation, **resources being deleted when a backup runs may be excluded**. Never run backups mid-cleanup expecting a pristine snapshot.

### 9.3. Creating a Scheduled Backup Plan

Under **Create Backup Plan**:

- Choose **Application Backup** or **Data Protection**.
- Explicitly configure included/excluded namespaces.
- Select volume backup scope accurately.
- Set a supported cron schedule (e.g., `0 2 * * *` for 02:00 daily in the scheduler's timezone).
- Set backup retention duration.
- Verify the **first actual scheduled run succeeds**, not just that the plan is `Enabled`.

**Timezone check:** Before relying on production schedules, confirm the exact timezone used by the console/scheduler rather than assuming "02:00" is Vietnam time.

### 9.4. Distinguishing `Completed` from a Complete, Error-Free Backup

The Backup Center FAQ warns: **`Completed` does not guarantee every resource succeeded**. Jobs can finish with `Warnings`, `Errors`, or excluded resource types.

Inspect:

~~~bash
# Read job status and reasons from Kubernetes CRDs if authorized.
kubectl get applicationbackup -n csdr
kubectl describe applicationbackup <backup-name> -n csdr

# Verify PVCs exist in the source namespace.
kubectl get pvc -n learning-prod
kubectl get volumesnapshot -n learning-prod
~~~

Upon completion, verify **status, warnings/errors, resource counts, covered PVCs, ECS snapshots, and restore viability**—never rely on a screenshot saying `Completed`.

## 10. Data Protection: Backing Up Volumes Independently of Applications

### 10.1. When Is Data Protection Needed?

A PVC may exist while unmounted—for example, retained data after scaling a StatefulSet or Deployment down to 0.

Under **Application Backup → Mounted Volumes**, such unmounted PVCs can be skipped. **Data Protection** lets you back up:

- **All Volumes**.
- **Specified Types of Volumes** by storage tier.
- **Specified Volumes** by individual PVC.

Per ACK docs, Data Protection targets **PVC/PV data only**, not Deployments or Services. Recovering full apps still requires **Application Backup or GitOps manifests**.

### 10.2. Workflow

1. Inventory PVCs, PVs, StorageClasses, and Pod attachments.
2. Open **Data Protection** in Backup Center.
3. Select target PVCs or volume types.
4. Set schedule/retention and monitor jobs.
5. Confirm corresponding ECS snapshots or Cloud Backup jobs succeeded.
6. Test restoring **into a new PVC/disk**, never overwriting live production data.
7. Verify mount paths, UID/GID, file permissions, and data checksums.

### 10.3. Risks When Misselecting Volumes

- Backing up PVC metadata while omitting disk bytes.
- Backing up disposable cache volumes unnecessarily, inflating bills.
- Missing unmounted volumes.
- File-level backups on multi-writer NAS lacking application consistency.
- Restoring disks into an incompatible zone.
- Clashing with existing PVC names and overwriting/failing restores.

Attach clear labels and maintain an **app–volume–owner inventory** from day one.

## 11. Sample Spring Boot StatefulSet with PVC

### 11.1. Why Use StatefulSet in This Exercise?

Ideal Spring Boot APIs stay stateless and store final files in OSS. However, to **practice PVC backups**, we simulate a service storing **aggregated reports** on disk across Pod replacements.

The example uses **one replica** and a dedicated PVC. This is **not a recommendation** to replace RDS with a StatefulSet; it simply illustrates backing up a persistent filesystem in ACK.

### 11.2. Practice Manifest

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning-backup-lab
  labels:
    environment: backup-lab
    app.kubernetes.io/part-of: learning-platform
---
apiVersion: v1
kind: Service
metadata:
  name: report-worker
  namespace: learning-backup-lab
spec:
  clusterIP: None
  selector:
    app: report-worker
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: report-worker
  namespace: learning-backup-lab
spec:
  serviceName: report-worker
  replicas: 1
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      containers:
        - name: report-worker
          image: registry.example.com/learning/report-worker:1.0.0
          ports:
            - name: http
              containerPort: 8080
          volumeMounts:
            - name: reports
              mountPath: /data/reports
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
  volumeClaimTemplates:
    - metadata:
        name: reports
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: "<CSI-CLOUD-DISK-STORAGECLASS>"
        resources:
          requests:
            storage: 20Gi
~~~

**Prerequisites before running the lab:**

- Replace `registry.example.com/...` with a team-owned Spring Boot image.
- Replace `<CSI-CLOUD-DISK-STORAGECLASS>` with an actual cloud-disk CSI StorageClass valid in your zone/nodes.
- Ensure the image exposes the declared readiness path or update the probe.
- Verify namespace/StorageClass quotas and disk/snapshot costs.
- Use **synthetic files only**, never real student records.

Kubernetes StatefulSets name the generated PVC `reports-report-worker-0`; do not assume a fixed name like `reports-data` here.

### 11.3. Writing Test Data

Once the Pod is Running/Ready, write a synthetic file:

~~~bash
kubectl get pods,pvc -n learning-backup-lab
kubectl describe pvc reports-report-worker-0 -n learning-backup-lab

# Illustrative for a lab Pod whose image includes /bin/sh.
kubectl exec -n learning-backup-lab report-worker-0 -- \
  sh -c 'printf "report_id=demo-001\nstatus=ready\n" > /data/reports/demo.txt'

# Read back and compute checksum inside the container.
kubectl exec -n learning-backup-lab report-worker-0 -- \
  sh -c 'cat /data/reports/demo.txt; sha256sum /data/reports/demo.txt'
~~~

For distroless or non-root images lacking a shell or write permissions, write files through the app API or an authorized test Pod—never run `privileged` containers as a workaround.

### 11.4. Recording Pre-Backup Metadata

~~~bash
kubectl get statefulset report-worker -n learning-backup-lab -o wide
kubectl get pvc reports-report-worker-0 -n learning-backup-lab -o wide
kubectl get pv
kubectl get storageclass
kubectl get pods -n learning-backup-lab -o wide
~~~

Record `StorageClass`, PVC name, zone, Pod readiness, file checksum, and image digest as the **baseline evidence** for verifying restores.

## 12. Restoring Manifests and Volumes with Backup Center

### 12.1. Preparing the Target Cluster

Before restoring:

1. Confirm target **region, Kubernetes version, and ACK edition** support Backup Center.
2. Provision node pools/vSwitches, **CNI, CSI, StorageClasses**, IPs, and quotas.
3. Install **`migrate-controller`** in the target cluster and grant access to the OSS vault, snapshots, and Cloud Backup.
4. Pre-install app CRDs/controllers if backups include Custom Resources (e.g., ACR credential helper, ALB Ingress/ALBConfig).
5. Plan **namespace mapping**, image registry mapping, and PVC naming strategy.
6. Ensure cloud disks/snapshots/KMS keys are accessible in the target region/zone.
7. Prepare target RDS, OSS, secrets, and network policies.
8. Assign an approver and define rollback/abort criteria.

A YAML resource backup does not recreate VPCs, RAM roles, KMS keys, RDS instances, or an entire ACK cluster.

### 12.2. Selecting Backup and Restoring via Console

In the target cluster:

1. Open **Operations → Application Backup → Restore Instantly**.
2. Pick the backup vault (if missing, click **Initialize Backup Vault** and verify readiness).
3. Select the desired backup record with verified data and timestamp.
4. Configure target namespace mapping, e.g., `learning-prod:learning-recovery-test`.
5. If using a different registry, configure **Reset Image Repository**.
6. Review **StorageClass Conversion** if applicable; per docs, only certain Cloud-Backup-protected **non-disk filesystem volumes** support conversion—not every RWX/ROM volume converts to disk.
7. Trigger restore and inspect **Restore Records** for `Warnings`/`Errors`.
8. Validate Pods, PVCs/PVs, and Service endpoints before routing production traffic.

### 12.3. Critical Rule: Restores Do Not Overwrite Existing Objects

Per Backup Center docs: **restore only creates resources that do not yet exist; it does not overwrite same-named objects in the target cluster**.

Therefore:

- If `Deployment/learning-api` already exists, restore will not "roll it back" to the old spec.
- If a PVC with the same name already exists, restore may **skip** it to avoid data loss, yielding unexpected state.
- When testing backups, prefer a **brand-new namespace, new PVC**, or separate target cluster.
- For production recovery, follow a vetted runbook verifying ownership, current backups, downtime, cutover, and rollback—**never blindly delete production PVCs/PVs/namespaces** to "clear name collisions" without understanding reclaim policies.

Docs also warn that **disk volumes cannot be mounted concurrently where sharing is unsupported**; if restored manifests point to the exact same disk ID, conflicts occur. Use workflows that clone new disks from snapshots or follow supported detach/cutover steps.

### 12.4. Restored Files Do Not Mean a Healthy Application

After restore, verify:

~~~bash
kubectl get deploy,sts,ds,svc,ingress,pvc -n learning-recovery-test
kubectl get pods -n learning-recovery-test -o wide
kubectl get events -n learning-recovery-test --sort-by=.lastTimestamp

# With backup/restore CRDs present:
kubectl get applicationrestore -n csdr
kubectl describe applicationrestore <restore-name> -n csdr

# Confirm the PVC is actually Bound.
kubectl describe pvc <restored-pvc-name> -n learning-recovery-test
~~~

**`Running` ≠ `Ready` ≠ application-correct.** Verify file checksums, DB schemas, API responses, RBAC, TLS, Ingress/LB health checks, secret injection, and RDS/OSS connectivity.

### 12.5. Traffic Does Not Shift Automatically

The Backup Center FAQ notes **SLB listeners do not automatically switch traffic** during restores; depending on settings, listeners may be disabled or a new SLB created. Build a dedicated **cutover** workflow for DNS/ALB/SLB/Ingress, health checks, connection draining, and rollback.

For safe DR, route user traffic to the target cluster **only after validating data integrity and SLOs**.

## 13. Backing Up RDS and OSS Alongside ACK Applications

### 13.1. RDS Lives Outside the Cluster

Spring Boot connects to ApsaraDB RDS MySQL over a private endpoint. Backing up an ACK namespace **does not back up RDS**, because RDS is not a Pod PVC covered by `Mounted Volumes`.

Use native RDS features:

- Full/data backups per edition.
- Log backups and **Point-in-Time Recovery (PITR)** where supported by engine/edition/region.
- Retention matching RPO and compliance needs.
- Verified backup chains, restore permissions, and ability to launch a **restored RDS instance**.
- Plans to update Spring Boot connection strings/secrets.

For **RDS MySQL**, 2026 PITR docs describe maintaining a **pre-window full backup plus continuous log chain**, enabling recovery across the configured window while intact.

Never schedule hourly PVC backups assuming RDS transactions are captured at the same point.

### 13.2. Protecting OSS Objects Independently

Submissions and videos in business OSS buckets follow lifecycles independent of Pods:

- **Versioning:** Retains prior object versions on overwrites/deletes per bucket rules so earlier versions can be restored.
- **Cloud Backup for OSS:** Scheduled object backups per service config; verify support and restores.
- **Cross-region replication (CRR):** Replicates objects to another region per policy; understand how **deletions and delete markers replicate**.
- **Retention/WORM:** Protects against tampering/deletion for mandated periods where supported.
- **Lifecycle rules:** Manage old version costs, yet misconfigured rules can permanently purge needed restore points.

**Replication alone is not ransomware-proof backup.** If a policy replicates deletes and overwrites, corruption replicates too. Layer versioning, retention locks, and separated deletion rights.

### 13.3. When a Database Transaction References an OSS Object

Suppose RDS stores `assignment_submission` referencing an OSS `object_key`:

~~~text
10:01:00 Browser finishes uploading OSS object A.
10:01:03 Spring Boot inserts RDS row referencing A.
10:02:00 RDS backup completes.
10:02:30 OSS backup finishes, capturing data only up to 10:00.
10:10:00 Incident occurs; restore begins.
~~~

Restoring RDS to 10:02 and OSS to 10:00 leaves a dangling DB reference to missing object A. Implement **aligned backup windows, reconciliation jobs, object versioning/retention, and cross-service recovery runbooks**.

For critical data, restore to a **consistent business timestamp** rather than blindly picking the newest independent backup of each service.

### 13.4. Secret and KMS Dependencies

Even after RDS and OSS restore cleanly, apps can fail because:

- Workload RAM roles / STS sessions are invalid in the target cluster.
- Kubernetes Secrets or external secrets are missing.
- KMS keys needed to decrypt disks/OSS/backups are absent or disabled.
- Security Groups or NetworkPolicies block connectivity.
- DNS or endpoints changed in the target environment.

Backup Center is thus only one piece of an **end-to-end application recovery plan**.

## 14. Cross-Cluster, Cross-Zone, and Cross-Region Disaster Recovery

### 14.1. Three Scenarios with Distinct Scopes

| Scenario | Goal | Key Checks |
|---|---|---|
| Restore in same ACK cluster | Recover from accidental resource/volume deletion | PVC/Pod name collisions, newer data, rollbacks |
| Restore to another cluster **same region** | Cluster version upgrade, CNI/CSI migration, cluster loss | StorageClass/zone, KMS, controllers, namespace mapping |
| Restore to cluster **different region** | Full-region DR failover | Backup Center volume migration supports cloud disks only; handle RDS/OSS separately |

### 14.2. Cross-Region Limits You Cannot Ignore

Per **Migrate applications across regions and clusters** (June 23, 2026):

- Cross-region Backup Center supports **stateless apps** and **stateful apps using Alibaba Cloud disks only** for volume migration.
- **NAS, OSS-mounted, and non-disk file volumes** do not migrate volume bytes via this cross-region workflow.
- For stateful apps on other storage types, **deselect Backup Volume** so the job doesn't fail, and **replicate/restore target data** via dedicated tools.
- The target cluster needs **CSI** and a compatible Kubernetes version (e.g., 1.18+).
- Pre-install system dependencies like ACR credential helper and ALB Ingress/ALBConfig before restoring apps that rely on them.

**Never extrapolate "NAS supported by same-region Backup Center" to mean NAS replicates cross-region via Backup Center.** Those are two different capabilities.

### 14.3. Backup Vault Networking and DNS

Cross-region backup docs note:

- Same-region OSS buckets and ACK clusters connect over integrated paths for the backup vault.
- In some cross-region setups, accessing the backup vault uses a **public network path**; verify routes, NAT, and security controls.
- Never assume all cross-region backup transfers travel strictly over private VPC links.

Verify `BackupLocation` on the target cluster and network configs rather than tweaking Security Groups blindly.

### 14.4. DR Workflow with RDS and OSS

1. Provision the target ACK cluster using approved IaC and add-on versions.
2. Restore manifests and cloud disk volumes via Backup Center where supported.
3. Restore **RDS** in the target region using RDS cross-region backup/DR strategies.
4. Restore **OSS** from cross-region replicas/backups matching the recovery timestamp.
5. Ensure KMS keys and decryption/STS permissions exist in the target region.
6. Update ConfigMaps/Secrets/URLs, RDS endpoints, bucket/region names, and image registries.
7. Verify app consistency, health, latency, and data integrity.
8. Cut over DNS/LB traffic in a controlled manner and monitor metrics.

**RTO must include cluster provisioning and data-layer recovery time**, not just `kubectl apply`.

## 15. Security Strategy for Backups

### 15.1. Least Privilege and Separation of Duties

| Role | Needed Access | Should Not Have by Default |
|---|---|---|
| Backup scheduler/service | Write YAML backups to vault; trigger snapshots/Cloud Backup | Delete arbitrary buckets or RDS instances |
| Restore operator | Read vault, create target objects, restore data in approved envs | Overwrite production outside change windows |
| Application deployer | Deploy apps via GitOps | Delete backup vaults or CMKs |
| KMS administrator | Manage key lifecycle and permissions | Broad access to read all backup contents unnecessarily |
| Auditor | View configs, logs, and restore evidence | Edit/delete backups or business data |

Backup and restore carry high privilege: restoring a stale RoleBinding or Secret can grant excessive rights in the target cluster. Audit **RBAC and namespace mappings** when restoring into new clusters.

### 15.2. Secrets Inside Manifest Backups

Kubernetes Secrets use **Base64 encoding**, not secure encryption. If Application Backup includes Secrets, treat the backup bucket as a **sensitive credential vault**.

You can exclude Secrets from backups and rehydrate them from **KMS/Secrets Manager** or external secret controllers—provided your **secret recovery runbook and permissions** have been tested. Never exclude Secrets only to discover the restored app cannot boot.

**Never record:** RAM AccessKeys, STS SecurityTokens, DB passwords, OSS signed URLs, or decrypted Secrets in diagnostic logs or lab reports.

### 15.3. Encryption and KMS

Data may be encrypted at multiple layers:

- Backup OSS bucket: server-side encryption per bucket config.
- ECS disk snapshots: inherit encryption and keys from source disks per product rules.
- Cloud Backup vaults: service-managed encryption/retention.
- RDS backups: engine-level protection and dependent keys.
- App-level / field encryption: application-managed logic.

When using **customer-managed CMKs**, retain keys and permissions across the entire backup retention period and through restores. Disabling or deleting a CMK required by an encrypted snapshot or vault renders that backup unrecoverable.

### 15.4. Protecting Backups Against Same-Credential Deletion

Ransomware or compromised credentials able to delete both production and backups break DR. Safeguards:

- Separate backup operators from application deployers.
- Separate accounts/buckets or enable retention locks / WORM where appropriate.
- Alert on deletions or disabling of keys, backups, and policies.
- Retain multiple historical checkpoints rather than just the latest copy.
- Check whether cross-account snapshot copies resist deletion from the primary account.
- Rehearse restores using DR-team credentials, never everyday root accounts.

## 16. Backup Observability, Retention, and Cost

### 16.1. Metrics to Monitor

| Metric | Goal |
|---|---|
| Age of latest **successful** backup | Alert before exceeding target RPO |
| Job `Completed` / `PartiallyFailed` / `Failed` | Confirm backups actually cover all resources |
| Warning/error counts and skipped objects | Catch skipped PVCs, ConfigMaps, or CRDs |
| ECS snapshot `Ready`/`Available` | Ensure volumes have valid restore points |
| Cloud Backup client/vault health | Catch NAS/OSS/local backup failures |
| Backup storage size and growth rate | Control snapshot, OSS, and Cloud Backup spend |
| PVC size and age per namespace | Track backup scope and storage needs |
| Restore drill success rate | Prove backups actually restore |
| Restore elapsed time vs. RTO | Measure real DR speed, not guesses |
| KMS key state and service-role permissions | Prevent unreadable encrypted backups |
| Retention expiry / deletion events | Prevent losing needed restore points |
| DB PITR window and OSS version retention | Keep RDS/OSS restore windows aligned |

### 16.2. Backup Center Costs

Per 2026 Alibaba Cloud documentation, **the Backup Center feature itself has no separate fee**, yet underlying services still incur charges:

- **OSS storage/requests** storing YAML and backup metadata.
- **ECS disk snapshot storage**, snapshot copies, and cross-region transfer where used.
- **Cloud Backup** for NAS/OSS/CPFS/local volumes, billed by vault/data/feature.
- **RDS backups/PITR** outside the cluster.
- **OSS versioning/replication/backup** on business buckets.
- **KMS/CMKs**, networking, data transfer, and cross-region copies.
- **ACK clusters/compute** spun up during restore drills or dual-cluster runs.

~~~text
Monthly backup cost estimate =
  OSS YAML backups
  + ECS snapshots and copies
  + Cloud Backup volume repositories/operations
  + RDS backups/PITR
  + OSS business-data protection
  + DR test compute/cluster/network
  + logging/audit/KMS where charged
~~~

**Never estimate snapshot bills by multiplying snapshot count by full disk size.** Snapshots are incremental and service billing rules vary. Pull actual regional pricing and usage from your account's Billing Center.

### 16.3. Retention Aligned with Recovery Needs

Example multi-tier retention policy:

~~~text
Hourly backups:   retain 24-48 hours for rapid recovery.
Daily backups:    retain 14-30 days.
Weekly backups:   retain 8-12 weeks.
Monthly archives: per compliance policy, if required.

Drill cadence:    monthly for critical services.
DR region drill:  quarterly or per risk appetite.
~~~

This is a **discussion template**, not a promise that Backup Center automates grandfather-father-son tiers natively for every backup type. Where multi-tier retention isn't built in, configure separate plans/vaults or compliant tools—never hand-delete snapshots outside governed workflows.

Too-short retention loses restore points before silent corruption is noticed; too-long retention inflates bills, creates personal-data compliance risks, and complicates key management.

## 17. Comprehensive Lab: Backing Up and Restoring an App with a PVC

### 17.1. Safe Lab Scope

Run in an **authorized test ACK managed cluster**. Objectives:

- Back up a Spring Boot StatefulSet with a PVC holding a demo file.
- Protect **resource YAML + data disk volume** via Backup Center.
- Restore into a **separate test namespace/cluster**, never overwriting original data.
- Verify file checksums, PVC Bound status, app readiness, and resource specs.
- Measure actual RPO/RTO timings.

Never run on production and never delete namespaces, PVs, snapshots, or cloud disks holding real data.

### 17.2. Technical Prerequisites

- ACK managed cluster with working Backup Center / `migrate-controller`.
- Cloud-disk CSI StorageClass matching node zone and quotas.
- Configured OSS backup vault.
- ECS snapshot service enabled with valid permissions.
- Demo Spring Boot image pullable from the registry.
- Namespace `learning-backup-lab` containing zero sensitive data.
- Permissions to view jobs, PVCs/PVs, snapshots, and restore into the lab scope.
- Budget caps on cloud disks, snapshots, runtime, and cleanup.

### 17.3. Step A — Create Data and Record Baseline

1. Deploy the StatefulSet from Section 11.2 with a real image and StorageClass.
2. Wait for Pod Ready and PVC Bound.
3. Create `demo.txt` and record its `sha256sum`.
4. Record `image digest`, replicas, key annotations, StorageClass, and encryption keys if any.
5. Record UTC and local timestamps.

Example baseline table:

| Field | Illustrative Value |
|---|---|
| namespace | `learning-backup-lab` |
| StatefulSet | `report-worker`, `replicas=1` |
| PVC | `reports-report-worker-0` |
| Storage type | ECS cloud disk via CSI |
| File | `/data/reports/demo.txt` |
| Hash | `sha256sum` captured at T0 |
| Recovery namespace | `learning-recovery-test` |
| Database/OSS | Zero real data in lab |

### 17.4. Step B — Create a Backup

1. Open ACK Console and select the cluster.
2. Go to **Operations → Application Backup → Instant Backup**.
3. Select namespace `learning-backup-lab`.
4. Select **Application Backup** and **Backup Volume: Mounted Volumes**.
5. Pick the lab vault/retention—never a production bucket.
6. Launch and monitor **Backup Records**.
7. Check `Completed` **alongside** Warnings/Errors.
8. Confirm the volume snapshot for the right disk became Ready.

Verify via read-only CLI:

~~~bash
kubectl get applicationbackup -n csdr
kubectl describe applicationbackup <backup-name> -n csdr
kubectl get pvc -n learning-backup-lab
kubectl get volumesnapshot -n learning-backup-lab
kubectl get pods -n csdr
~~~

If `VolumeSnapshot` isn't listed, don't immediately assume bytes weren't backed up—controller CR/backend behavior varies. Verify via the **backup record + ECS snapshot / Cloud Backup job** per docs.

### 17.5. Step C — Restore into a New Namespace

1. Prepare target namespace `learning-recovery-test` with clear labels.
2. Open **Restore Instantly** and select the **backup vault**.
3. Pick the `learning-backup-lab` backup.
4. Set **Reset Namespace: `learning-backup-lab:learning-recovery-test`** per supported workflow.
5. Verify PVC names, snapshots, and data paths; **never mount the production disk simultaneously**.
6. Configure image registry mapping if needed.
7. Run the restore, wait for completion, and read warnings/errors.
8. If same-named objects exist or PVCs point to old disks, **stop** and check restore modes rather than patching finalizers or deleting objects recklessly.

**No restore step automatically points public DNS to the new cluster/namespace.** Traffic cutover is a separate operational step in production.

### 17.6. Step D — Verify Results

~~~bash
kubectl get pods,sts,svc,pvc -n learning-recovery-test
kubectl get events -n learning-recovery-test --sort-by=.lastTimestamp
kubectl get applicationrestore -n csdr
kubectl describe applicationrestore <restore-name> -n csdr

# Once the restored Pod is Ready, if image has shell and volume mounted:
kubectl exec -n learning-recovery-test report-worker-0 -- \
  sh -c 'cat /data/reports/demo.txt; sha256sum /data/reports/demo.txt'
~~~

Compare checksums against baseline; inspect file sizes, permissions, read/write behavior, metadata, and app health. **A Running Pod alone proves nothing about data recovery.**

For real databases, run read-only queries comparing row counts and checkpoints after restoring RDS separately.

### 17.7. Step E — Controlled Failure-Mode Tests

| Test Case | Expected Observation |
|---|---|
| YAML-only backup without Volumes | Restored app creates PVC refs, yet `demo.txt` bytes are missing |
| PVC unmounted at backup time | Application Backup may skip bytes; Data Protection is needed |
| Registry unreachable in target cluster | `ImagePullBackOff`; needs repository mapping/credentials |
| Missing StorageClass | PVC Pending; restore misses RTO |
| Target lacks Pod IPs or node capacity | Pods stay Pending despite restore job creating manifests |
| Backup vault uninitialized | Backup records not visible/selectable |
| CMK disabled/inaccessible | Encrypted disk/snapshot restore fails |
| Same-named resource exists at target | Backup Center does not overwrite; skips or conflicts |
| RDS not restored to matching point | API appears Ready yet business/DB queries fail |
| Restored checksum differs from baseline | Restore invalid; investigate snapshot consistency |

Run negative tests only with **synthetic resources**—never break production to simulate faults.

### 17.8. Drill Report Template

~~~yaml
# Report template, NOT an ACK API spec.
restoreDrill:
  service: "learning-report-worker-lab"
  sourceNamespace: "learning-backup-lab"
  targetNamespace: "learning-recovery-test"
  backupType: "Application Backup + mounted volumes"
  backupStatus: "Completed-with-no-unresolved-errors"
  sourceStorage: "ECS disk PVC"
  validation:
    manifestRestored: true
    pvcBoundToExpectedDisk: true
    fileChecksumMatched: true
    readinessHealthy: true
    networkAccessVerified: true
    rdsOssCheckedSeparately: true
  measuredRpoMinutes: "<record-from-actual>"
  measuredRtoMinutes: "<record-from-actual>"
  approver: "<authorized-owner>"
  cleanupConfirmed: false
~~~

If the lab has not actually been executed, `true` fields above represent **expected report fields**, not proof of execution. Fill in measured values and verify independently.

## 18. Troubleshooting Backup Center and Restores

### 18.1. Symptom and Cause Matrix

| Symptom | Likely Cause | Check |
|---|---|---|
| Cannot install Backup Center | Unsupported edition/version, FlexVolume, missing permissions | ACK version, CSI, service authorization |
| `csdr` Pods Pending/CrashLoop | Nodes lack CPU/RAM/Pod IPs, component error | `kubectl get/describe pods -n csdr` |
| `AddonRoleNotAuthorized` | Service role not authorized | RAM quick authorization / ACK console |
| `APISERVER.403` | Operator lacks K8s RBAC for backup CRDs | Role/ClusterRole per docs |
| `VaultError` | Missing OSS bucket, bad permissions, or network | `cnfs-oss-` bucket, `BackupLocation`, endpoints |
| Backup `PartiallyFailed` | Selected resources/PVCs failed | `ApplicationBackup` `Errors/Warnings` |
| `Completed` yet missing PVC data | YAML-only selected or PVC unmounted | `Backup Volume` setting, Data Protection |
| Snapshot not Ready | CSI provisioner, snapshot service, or ECS permissions | `VolumeSnapshot` + ECS snapshot console |
| Cloud Backup file backup fails | Cloud Backup disabled, vault/client/permissions error | HBR client in `csdr`, Cloud Backup console |
| Backup job stuck `InProgress` | Controller/Velero/client error, snapshot waiting | Pod logs, `describe applicationbackup` |
| Target cluster sees no backups | Backup vault not initialized or unavailable | `backuplocation` `Available` status |
| Restored PVC stays unbound | StorageClass/zone/disk quota/CSI issue | `kubectl describe pvc`, node topology |
| Restore reports conflict | Same-named resource/PVC exists at target | Backup Center does not overwrite; pick clean target |
| Ingress/LB gets no traffic | Missing controller/ALBConfig, listener not switched | LB/Ingress setup and cutover runbook |
| `ImagePullBackOff` | Missing registry access or deleted image | ACR credential helper, image digest |
| API returns 503 while Pod Running | Readiness/dependencies/RDS/OSS not ready | Probes, Secrets, network, DB restore |
| Cross-region NAS data not restored | Unsupported in cross-region Backup Center flow | Back up NAS/OSS separately; skip volume mode |
| CMK disabled/missing | Cannot decrypt disk/snapshot | Key state, RAM permissions, DR key plan |

### 18.2. Read-Only Diagnostic Commands

~~~bash
# Check Backup Center components.
kubectl get pods -n csdr
kubectl get deployments -n csdr
kubectl get backuplocation -n csdr
kubectl describe backuplocation <vault-name> -n csdr

# Inspect backup and restore records.
kubectl get applicationbackup,applicationrestore -n csdr
kubectl describe applicationbackup <backup-name> -n csdr
kubectl describe applicationrestore <restore-name> -n csdr

# Check restored workload status.
kubectl get pods,deployments,statefulsets,pvc -n learning-recovery-test
kubectl get events -n learning-recovery-test --sort-by=.lastTimestamp
~~~

If `csdr` namespace/CRDs are not installed, commands report missing resources; never invent CRDs manually just to make commands run.

### 18.3. Pitfalls to Avoid While Troubleshooting

- **Never delete `csdr`** to clear a stuck backup job outside vendor guidance.
- **Never strip finalizers blindly** from `ApplicationBackup`, `ApplicationRestore`, or PVCs.
- To clean up backup data via CLI, ACK docs specify **`DeleteRequest` CRs** rather than raw `kubectl delete` on records alone, avoiding orphaned snapshots or accidental deletion.
- **Never restore into a production namespace with existing objects** expecting an overwrite.
- **Never detach a disk mounted by a live production Pod** so another cluster can mount it.
- **Never fix KMS errors by granting `AdministratorAccess`** across the account.
- **Never flip StorageClass/PV reclaim policies** without checking data-deletion consequences.
- **Never ignore warnings** merely because job status says `Completed`.

## 19. Dependency-Ordered DR Runbook

### 19.1. Layered Recovery

~~~mermaid
flowchart TD
    INCIDENT["Declare incident / freeze changes"] --> POINT["Select RPO recovery timestamp"]
    POINT --> INFRA["Provision VPC / ACK / node pools / CNI / CSI"]
    INFRA --> IAM["RAM, KMS, Registry, Secrets"]
    IAM --> DATA["RDS PITR + OSS restore + PV snapshots"]
    DATA --> APP["Restore manifests / controllers / PVCs"]
    APP --> VALID["Validate readiness, data, Security, SLOs"]
    VALID --> DEC{"Recovery accepted?"}
    DEC -->|"No"| FIX["Investigate / pick another point / rollback"]
    DEC -->|"Yes"| TRAFFIC["DNS / ALB / SLB traffic cutover"]
    TRAFFIC --> MON["Monitor + audit + postmortem"]
    FIX --> POINT
~~~

Exact sequencing can adapt to the workload—for instance, some PVC manifests must exist before Cloud Backup hydrates files, or RDS restores in parallel with cluster creation. The invariant is **never route live users to a cluster missing consistent data**.

### 19.2. Incident Response Checklist

1. Classify the incident: accidental manifest delete, storage failure, region outage, IAM/KMS failure, or business corruption.
2. Freeze deployments and backup-retention edits during active emergencies.
3. Capture current snapshots or forensic evidence **before** any destructive recovery action.
4. Confirm RPO/RTO targets and pick backup records **verified free of critical warnings/errors**.
5. Target a clean cluster/namespace if needed to prevent collision skips.
6. Verify storage, RDS, OSS, secrets, and KMS keys are ready.
7. Restore and validate checksums, DB reconciliation, and app behavior.
8. Run positive/negative network and security checks.
9. Cut over traffic cleanly and monitor 5xx/p95/p99 and queue lag.
10. Verify ongoing sync, run postmortem, and refine backup/drill schedules.

### 19.3. Recovery Acceptance Matrix

| Area | Acceptance Criterion |
|---|---|
| Resource manifests | Correct image digests, replicas, HPA, ConfigMaps, and permissions |
| Storage | PVCs Bound, data checksums/checkpoints verified |
| Database | RDS at target recovery point; schema, row counts, transactions valid |
| OSS | Expected object keys/versions present with valid read/write ACLs |
| Security | RAM, RBAC, KMS, Secrets, NetworkPolicies/SGs verified |
| Application | Readiness healthy, API tests passing, zero lost recent transactions |
| SLO | p95/p99 and error rates within budget post-cutover |
| RPO | Actual data age within service target |
| RTO | Elapsed time from declaration to useful recovery within target |
| Audit | Approver, restore record, timestamps, and evidence archived |

## 20. Common Misconceptions

**"Having Deployment YAML in Git means the app is backed up."** That protects desired manifests only—not PVC bytes, RDS, OSS, or secret state.

**"Backing up PVC YAML saves cloud disk data."** False. PVC/PV YAML is metadata; snapshots or Cloud Backup protect actual bytes.

**"Application Backup protects every PVC even if unmounted."** False. `Mounted Volumes` covers Pod-mounted PVCs; use Data Protection for unmounted PVCs.

**"Backup Center supports NAS in the same region, so cross-region NAS restores just like cloud disks."** False under current cross-region Backup Center workflows; cross-region volume migration covers cloud disks only.

**"A cloud disk snapshot is an application-consistent backup for any database."** Not by default; use app quiescing/checkpoints or managed DB backups.

**"Kubernetes `emptyDir` is persistent because the Pod also has a PVC."** False. `emptyDir` is ephemeral storage tied to Pod lifetime.

**"`Completed` backup means all resources were protected cleanly."** False; inspect warnings, errors, scope filters, and run restore drills.

**"Restore overwrites same-named Deployments and PVCs."** False per Backup Center rules; it skips existing objects and creates missing ones.

**"Restoring a Service automatically cuts over production DNS/ALB traffic."** False. Cutover is a separate workflow.

**"RDS inside the VPC gets backed up alongside Spring Boot Pods."** False. RDS is an independent managed database.

**"OSS versioning always replaces backups."** False. Lifecycle rules, compromised permissions, or bucket deletion can defeat versioning; design threat models and retention locks.

**"Replication always protects against accidental deletion."** Not if the policy replicates deletions and destructive overwrites.

**"YAML backups contain no sensitive data."** False if Secrets or ConfigMaps holding credentials are included.

**"Deleting a CMK does not affect already-taken encrypted snapshots."** False; it can permanently block decryption.

**"Backing up right before a deploy is enough."** RPO gaps between deploys grow huge and one-off backups can fail; maintain schedules, alerts, and restore drills.

**"Backup Center being free means snapshots/NAS/OSS cost nothing."** False; OSS storage, ECS snapshots, and Cloud Backup carry separate bills.

## 21. Architecture Checklist and Review Questions

### 21.1. Mandatory Checklist

- [ ] Complete inventory of manifests, PVCs/PVs, StorageClasses, RDS, OSS, Secrets, images, and key dependencies.
- [ ] Distinct RPO/RTO targets defined per data store.
- [ ] Versioned GitOps/IaC, Helm values/Kustomize overlays, and pullable registry images.
- [ ] ACK Backup Center / `migrate-controller`, CSI, and snapshot services verified compatible.
- [ ] Private `cnfs-oss-` backup bucket with clear owner and least-privilege RAM permissions.
- [ ] Kubernetes RBAC restricts who creates/deletes/restores backup jobs.
- [ ] Application Backup scoped to target namespaces without accidentally backing up system namespaces.
- [ ] **Mounted Volumes** enabled in Application Backup when PVC bytes are needed.
- [ ] **Data Protection** or equivalent volume backup configured for unmounted PVCs.
- [ ] Cloud disk snapshots distinguished from Cloud Backup for NAS/OSS/CPFS/local volumes.
- [ ] RDS backup/PITR configured with independent restore drills.
- [ ] Business OSS buckets protected with versioning/backups/replication matching deletion policies.
- [ ] Independent restore procedure for Secrets and KMS keys without exposing plaintext in backup buckets.
- [ ] Decryption keys for encrypted disk snapshots verified intact and authorized.
- [ ] Zone, CSI, StorageClass, and PV reclaim policies accounted for prior to restores.
- [ ] Cross-region DR plans never assume Backup Center migrates NAS/OSS volumes like cloud disks.
- [ ] Runbook handles name collisions without reckless deletion of production PVCs/PVs.
- [ ] Plan exists to reinstall system controllers (ACR, ALB, CSI, CNI, CRDs) in target clusters.
- [ ] Regular restore drills verify data using checksums or business queries.
- [ ] Monitoring tracks `last_successful_backup_age`, warnings/errors, backup growth, DR cost, and expiry.
- [ ] Alignment table synchronizes backup timestamps across RDS, OSS, and volumes.
- [ ] Approved DNS/LB traffic cutover and rollback workflows ready.
- [ ] Cost tracking covers OSS vault, ECS snapshots, Cloud Backup, RDS, and cross-region transfer.

### 21.2. Self-Assessment Questions

1. Why is `kubectl get pvc -o yaml` insufficient to back up persistent data?
2. What distinct goals do GitOps and ACK Application Backup serve?
3. Which asset groups does Backup Center route to Velero, ECS snapshots, and Cloud Backup?
4. Distinguish Application Backup from Data Protection.
5. Why might an unmounted PVC miss data backup under Application Backup alone?
6. Can `emptyDir` be used for long-term student file retention?
7. When is an application-consistent backup required instead of a crash-consistent disk snapshot?
8. Is a 30-minute RPO met if backups are scheduled every 30 minutes yet frequently fail?
9. Why might Kubernetes Resource YAML backups contain Secrets and require locking down the OSS vault?
10. Why is RDS PITR still mandatory even when backing up the ACK namespace?
11. Why doesn't OSS replication always protect against accidental deletes?
12. What must you verify when restoring a PVC/cloud disk into another zone?
13. Does ACK Backup Center overwrite existing Deployments/PVCs in a target cluster?
14. What limitation arises when restoring a NAS-backed stateful app cross-region via Backup Center?
15. Why must ALB Ingress controller and ACR credential helper be installed before restoring workloads?
16. If a job shows `Completed` with Warnings/Errors, did it fully protect everything?
17. Why must Secrets, KMS keys, and RAM roles appear in recovery runbooks?
18. When should LB traffic switch over to a restored cluster?
19. Distinguish Backup Center feature fees from underlying OSS/snapshot/Cloud Backup charges.
20. How do you measure and report real RTO from a restore drill?

**Answer guide:** (1) YAML is metadata; snapshots/Cloud Backup capture bytes. (2) GitOps versions desired config; Application Backup snapshots live runtime resources and optional mounted volumes. (3) Velero → K8s YAML/OSS, ECS snapshots → cloud disks, Cloud Backup → NAS/OSS/CPFS/local volumes. (4) App Backup covers objects plus optional mounted PVCs; Data Protection protects volume data independently. (5) Unmounted PVCs fall outside `Mounted Volumes`. (6) No, `emptyDir` is ephemeral. (7) Active transactions needing quiesce/checkpoint or DB consistency. (8) No; track last successful backup age. (9) Secrets hold Base64-encoded sensitive values. (10) RDS is an out-of-cluster managed database. (11) Replication policies may propagate deletions; versioning/WORM add protection. (12) Disk topology/zone, CSI, StorageClass, ENIs, keys. (13) No, it skips existing resources by default. (14) Cross-region Backup Center volume migration supports cloud disks only. (15) Backup YAML doesn't automatically provision cloud add-ons/controllers. (16) No; inspect warnings and test restores. (17) Restored apps fail to decrypt or authenticate without them. (18) Only after data, health, SLOs, and security pass acceptance. (19) Backup Center orchestration is free; underlying storage/snapshots/Cloud Backup are billed. (20) Measure from incident/drill start until API/data pass validation and traffic can be served, backed by timestamps and logs.

## 22. Official Alibaba Cloud and Kubernetes References

ACK documentation evolves across Kubernetes versions, editions, CSI/CNI, and regions; verify live prerequisites before deploying. Relevant official 2026 sources:

- [ACK Backup Center overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/backup-center-overview/) — Velero/OSS, ECS snapshots, Cloud Backup architecture, regional volume matrix; updated September 9, 2026.
- [ACK: Back up and restore applications in a cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster) — backup vaults, plans/instant backups, mounted volumes, Data Protection, non-overwrite restores; updated August 28, 2026.
- [ACK: Install `migrate-controller` and configure permissions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/install-migrate-controller-and-grant-permissions) — CSI, versions, cloud permissions, `csdr` namespace; updated September 29, 2026.
- [ACK: FAQ about the backup center](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-the-backup-center) — Mounted Volumes vs. Data Protection, job status, vault errors, consistency, snapshots/restores; updated September 1, 2026.
- [ACK: Back up and restore with `kubectl`](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-kubectl-cli-to-backup-and-restore-data) — `BackupLocation`, `ApplicationBackup`, `BackupSchedule`, `ApplicationRestore`, `DeleteRequest`; updated October 10, 2026.
- [ACK: Cross-region application migration](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/migrate-applications-across-clusters-in-different-regions) — cloud-disk-only volume migration, CSI, image/controller prerequisites; updated June 23, 2026.
- [ACK: Same-region application migration](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/migrate-applications-across-clusters-in-the-same-region) — same-region restore and CSI prerequisites.
- [RDS MySQL: Configure point-in-time recovery policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection) — PITR, log/full backup chains, retention; updated June 8, 2026.
- [OSS: Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78) — recovering overwritten/deleted objects and version costs; updated September 9, 2026.
- [OSS: Data protection](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) — versioning, replication, object protection modes.
- [Cloud Backup: Cross-region data backup](https://www.alibabacloud.com/help/en/cloud-backup/use-cases/cross-region-data-backup) — separate backup strategies for RDS, OSS, ECS/EBS, and ACK; updated 2026.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/PV, access modes, reclaim policies, binding.
- [Kubernetes: Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — CSI snapshots and snapshot CRDs.
- [Kubernetes: StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — persistent identities, `volumeClaimTemplates`, volume lifecycle.

**Conclusion:** **Backing up manifests and persistent data for ACK applications** requires layered coordination: GitOps/IaC for desired config, ACK Backup Center/Velero for runtime resource YAML, ECS snapshots or Cloud Backup for PVCs/PVs, RDS backup/PITR for databases, and dedicated OSS protection for object stores. A backup only has value when decryption keys and permissions remain intact, data restores cleanly to a consistent point in time, Spring Boot recovers healthy, and the team has proven real RPO/RTO through restore drills on Alibaba Cloud.
