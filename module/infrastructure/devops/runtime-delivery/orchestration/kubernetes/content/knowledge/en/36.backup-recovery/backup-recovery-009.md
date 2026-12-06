# Periodic Recovery Drills and Protecting Backups from Unauthorized Access

## 1. Why Does "Backup Succeeded" Not Mean "Recoverable"?

A Kubernetes cluster can run stably for months, then suffer an accidental namespace deletion, PersistentVolume (PV) loss, admission webhook misconfiguration, application data corruption, or control plane failure. When an incident strikes, operations teams must recover not only Kubernetes objects, but also **stateful data**, encryption keys, configurations, and external dependencies.

Backup jobs reporting `Succeeded` typically confirm only that a process executed under the tool's conditions. It **does not automatically prove** the copy holds enough data, will be readable later, has decryption permissions, restores cleanly on newer versions, or that the application can serve real requests.

In the **Backup and Recovery** chapter of the Kubernetes module, this lesson aims to build a **periodic recovery drill cycle** and protect backups as sensitive assets. This supports operating Pods, Deployments, Services, storage, networking, RBAC, and autoscaling toward **desired state** when clusters or workloads are disrupted.

**After this lesson, you can:**

- Accurately classify what must be backed up: etcd, Kubernetes objects, PVC data, off-cluster databases, keys, and infrastructure configs.
- Define RPO/RTO and design drill schedules by criticality rather than solely by backup frequency.
- Test restores in an **isolated environment** against verifiable checkpoints.
- Evaluate data integrity and whether applications truly work post-restore.
- Design least-privilege access, encryption, immutable copies, key protection, and access auditing.
- Write drill reports explicitly documenting failures and improvement actions for next time.

## 2. Identifying the Data Layers to Protect

Kubernetes spans multiple state layers. Backing up one layer does not automatically protect the others.

```mermaid
flowchart TD
    G["GitOps / IaC / Release artifacts"] --> K["Kubernetes API objects<br/>Deployment, Service, RBAC, CRD, Secret"]
    K --> E["etcd: Kubernetes API state"]
    K --> W["Workloads: Pods, StatefulSets,<br/>operators, controllers"]
    W --> V["PVC / PV / CSI backend"]
    W --> D["Databases / queues / object storage<br/>outside the cluster"]
    W --> C["External dependencies:<br/>DNS, certificates, KMS, registry"]
    E --> BR["Backup and recovery plan"]
    V --> BR
    D --> BR
    G --> BR
    C --> BR
```

| Layer | What to Consider | Copy Limitations |
| --- | --- | --- |
| **etcd** (self-managed cluster) | Kubernetes API object state at snapshot time | Does not contain all data bytes on PVCs or external databases |
| **Kubernetes resources** | Namespaces, Deployments, StatefulSets, Services, RBAC, CRDs, webhooks, operator CRs | YAML alone does not guarantee Secrets, volumes, dependencies, or reconcile order |
| **PV/PVC** | Filesystem/block data stored by CSI or backend | Snapshots may share failure domain with source volumes; consistency depends on workload |
| **Off-cluster DB / queues** | Transaction logs, DB backups, offsets/messages, object data | Outside etcd snapshot scope; usually requires application-specific tools |
| **Config artifacts** | Git commits, Helm values, chart versions, image digests, Terraform, scripts | Git HEAD may not match what was deployed; image registries may prune artifacts |
| **Keys and identities** | KMS, certificate CAs, TLS certs/keys, restore credentials, secret managers | Losing keys can render encrypted backups useless |
| **Recovery metadata** | Backup IDs, UTC timestamps, resource versions, checksums, manifest checksums, runbooks | Metadata must be verifiable and should not live solely on the failed system |

**Never confuse cluster snapshots with application backups.** For instance, etcd snapshots can restore StatefulSets and PVC objects, yet database data on disk may have changed, been deleted, or corrupted. Conversely, restoring data volumes without Secrets, ConfigMaps, images, CRDs, or ServiceAccounts can still prevent the app from booting.

A solid recovery strategy charts each workload's **dependency path**: which Secrets, storage backends, endpoints, certificates, and DNS/ingress it needs, and at which timestamps data consistency is required.

## 3. RPO, RTO, and Fault Tolerance Scope

Two critical targets to align with system owners:

- **RPO — Recovery Point Objective:** maximum acceptable data loss measured in time. For example, a 15-minute RPO means a strategy capable of restoring data no older than 15 minutes from the incident under defined scenarios.
- **RTO — Recovery Time Objective:** maximum desired time to restore defined service functionality, counted from the agreed incident/trigger timestamp until serving criteria pass.

RPO and RTO are **targets**, not automatic outcomes of scheduling backups.

### 3.1. Timeline Calculation Example

```text
12:00 UTC   Backup completed and verified
12:12 UTC   Data-loss incident occurs
12:17 UTC   Operations begins restore
12:42 UTC   Data and API restored successfully
12:49 UTC   App passes health checks and test transactions

Actual recovery point: 12:00
Observed maximum data loss: 12 minutes (12:00 → 12:12)
Service downtime duration: 37 minutes (12:12 → 12:49)
```

With a 15-minute RPO and 45-minute RTO target, this illustrative drill meets both **under the tested timing assumptions and dataset**. Still, if a database replica lost earlier transactions before 12:00, you cannot judge solely from the backup's timestamp.

Hourly backups cannot meet a 15-minute RPO alone. You may need snapshots, point-in-time recovery (PITR), transaction logs/WAL, or app-appropriate replication. **Replication does not replace backups:** accidental deletes, malicious encryption, or bad changes replicate to every replica.

### 3.2. Tiering by Criticality

| Illustrative Workload Tier | Examples | Drill Focus |
| --- | --- | --- |
| Tier A — critical transactions | Payments, ledgers, order placement | Tight RPO/RTO; transaction consistency, PITR, failover |
| Tier B — internal services | Content management, business systems | Namespace/app + PVC and dependency restores |
| Tier C — rebuildable data | Caches, batch jobs, rebuildable indexes | Rebuilding from source of truth, rebuild duration, and backlogs |

These tiers are **organizational examples**, not Kubernetes standards. Actual RPO/RTO must be set by data owners and risk-accountable teams.

## 4. Multi-Layer Backups and Failure Domain Independence

### 4.1. Where Do Backups and Snapshots Differ?

A **snapshot** is usually a point-in-time state image of a storage system. It can be very fast and useful as a restore point, yet may reside in the same account, region, storage cluster, or deletion-permission boundary as source data.

A **backup** in a recovery strategy is managed data with defined retention, verification, restorability, and failure-domain scope. It may originate from a snapshot and then be **exported/copied to independent storage**. Simply enabling CSI VolumeSnapshots does not guarantee copies exist outside the volume's failure domain.

```mermaid
flowchart LR
    PROD["Production cluster / namespace"] --> SNAP["Application-consistent backup<br/>or CSI/DB snapshot"]
    SNAP --> DEST1["Primary backup store<br/>encrypted + restricted permissions"]
    DEST1 --> DEST2["Cross-account/cross-region copy<br/>immutable retention"]
    DEST2 --> RESTORE["Isolated recovery cluster<br/>periodic drills"]
    AUDIT["Independent audit logs / alerts"] -. "monitors access and deletes" .-> DEST1
    AUDIT -. "monitors access and deletes" .-> DEST2
```

A common rule is keeping multiple copies across distinct media or failure domains, including an off-site copy and one resistant to easy modification/deletion. Models like **3-2-1** or variants work, provided you verify true independence across credentials, networking, KMS, and admin permissions—not merely bucket counts.

### 4.2. Stateful Applications Need Clear Consistency Levels

| Recovery Type | Meaning | When Appropriate? |
| --- | --- | --- |
| **Crash-consistent** | Snapshot matches sudden machine power loss | Filesystems or databases with tested journal/WAL self-recovery |
| **Application-consistent** | App coordinates flush/quiesce or uses DB backup APIs | Sensitive transactional data, multi-volume setups, or high consistency demands |
| **PITR** | Restores to a chosen timestamp via full backups + logs | Short RPOs needing minimal transaction loss |
| **Logical export** | Extracts objects/records via app tooling | Schema migrations, selective restores; doesn't preserve byte layout |

For databases on PVCs, filesystem snapshots taken during active writes are **not application-consistent by default**. Follow official backup/restore docs for PostgreSQL, MySQL, Cassandra, Kafka, or your engine; some require quiescing, checkpoints, or backup operators.

When data spans multiple PVCs, snapshots of each PVC taken at different times may fail to yield a valid transactional state. Verify group snapshot capability or app-level consistency mechanisms.

## 5. Selecting Backup and Periodic Drill Schedules

Backups and recovery drills follow **two different schedules**. Backups may run multiple times daily, whereas comprehensive recovery drills require environments, time, and evaluators.

### 5.1. Risk-Based Sample Schedule

| Activity | Example Frequency | Required Evidence |
| --- | --- | --- |
| Monitor backup jobs | Every run | Success/failure, size, duration, backup ID |
| Verify metadata/integrity | Daily or per batch | Checksums, manifests, object counts, archive structure |
| Restore a namespace/app | Monthly | Pods Ready, Service reachable, sample data matches |
| Restore stateful workloads | Monthly/quarterly by criticality | Transactions/checksums, PITR points, and latency |
| Cluster/zone outage drill | Quarterly/semi-annually per RTO/RPO | Complete runbook, DNS/ingress/KMS/secrets, recovery times |
| Review IAM and backup delete rights | Periodically and upon role/staff changes | Access reviews, audits, verified deny tests |
| Credential loss/revocation drill | Per DR plan | Break-glass, key recovery, audit trail |
| Update runbooks | After incidents, upgrades, and drills | Document version, list of unresolved findings |

Frequencies are **samples only**. Workloads with tight RPO/RTO or high ransomware exposure may need more frequent tests. When APIs, CSI, encryption/KMS, operators, or database versions change, run related drills **before** production rollout or right after controlled deployment.

### 5.2. Distinguishing Three Drill Levels

1. **Tabletop:** walk through scenarios and roles, checking contacts, permissions, recovery paths, and docs without running restores.
2. **Component restore:** restore a selected PVC, namespace, database, or configuration in a sandbox.
3. **End-to-end DR:** rebuild necessary infrastructure, control plane or alternate cluster, applications, and access paths, verifying live transactions with test data.

Tabletops are valuable, yet **cannot replace** actually reading back data. A passing component restore drill also does not prove DNS, ingress, IAM, or certificate failovers work.

## 6. Pre-Drill Preparation: Scope, Safety, and Change Control

### 6.1. Clear Goals for Every Test

Every drill must record:

- **Failure scenario:** namespace deletion, PVC corruption, wrong revision restore, region loss, credential loss, or ransomware modifying/deleting backups?
- **Copy source:** backup ID, UTC timestamp, app/version, schema, source cluster, and snapshot dependencies.
- **Restore target:** lab/DR cluster, test namespace, network isolation, storage class, test DNS.
- **RPO/RTO:** targets and measurement start/end markers; business test criteria.
- **Roles and permissions:** who reads backups, who runs restores, who approves actions, who monitors.
- **Stop criteria:** when to abort the drill due to production impact risks, bad data, or security faults.
- **Cleanup:** retention of drill environment and safe deletion of test data after verification.

### 6.2. Ensuring Zero Impact on Live Systems

Never assume naming a namespace `dr-test` provides isolation. Restored workloads can still:

- Use production Secrets/credentials to hit live databases or APIs.
- Send real emails, webhooks, payments, messages, or consume shared queues.
- Register external endpoints/DNS, receive live traffic, or contend for leases/locks.
- Mount production volumes accidentally if storage bindings aren't controlled.
- Run CronJobs alongside production and create duplicate effects.

**Controls:** use dedicated sandbox/DR clusters or lock down holistically with NetworkPolicies, cloud IAM, separate Secrets, mock endpoints, and test DNS/ingress; pause dangerous CronJobs; sanitize sensitive data; check PV/PVC bindings before starting app Pods.

With backups containing production data, even when restoring only to a lab, the lab **must still be protected proportionally to data sensitivity**, or use properly anonymized data via approved workflows.

## 7. Sample Recovery Runbook in an Isolated Cluster

Hypothetical example: restoring namespace `shop-prod` as `shop-restore` in cluster `dr-sandbox`. The backup tool supports Kubernetes API objects and, if configured properly, PV data. Commands below favor **read/inspect**; target-mutating restore steps run only after approval and isolation checks.

### Step 1 — Verify Cluster Identity and Scope

```bash
kubectl config get-contexts
kubectl --context dr-sandbox cluster-info
kubectl --context dr-sandbox get namespaces
kubectl --context dr-sandbox get storageclasses
```

Checking the right context is crucial: picking the wrong cluster can turn a drill into modifying production. `kubectl config current-context` only prints the default context; it **does not prove** a command with `--context dr-sandbox` targets the intended cluster. To check the API version on the target context:

```bash
kubectl config get-contexts
kubectl --context dr-sandbox get --raw='/version'
```

Record cluster identifier, target namespace, Kubernetes version, CNI/CSI, storage class, backup/restore tool versions, and operator per the runbook.

### Step 2 — Select a Restore Point with Evidence

Verify:

- Backup finished **before** the simulated incident timestamp and satisfies target RPO.
- Resource lists, namespaces, PVCs, and data structures are complete; backup does not report `PartiallyFailed`, `Failed`, or unresolved warnings.
- Decryption keys, object storage read permissions, and compatible tool versions are present.
- Copies sit in storage truly independent of the simulated failure domain.
- Checksums/manifests verified against trusted sources to detect missing or altered data.

Example when using Velero (**optional** tool, not a built-in Kubernetes component):

```bash
velero backup get
velero backup describe <backup-name> --details
velero backup logs <backup-name>
velero restore get
```

Supported commands and flags depend on Velero version. Seeing backups listed in a cluster does not itself prove backups sit in the right bucket/credentials and retention; inspect BackupStorageLocation config and underlying storage data.

### Step 3 — Restore Dependencies in Order

A common conceptual order:

1. Build **target cluster and isolated network**, provisioning matching storage classes/CSI drivers.
2. Install **CRDs, controllers/operators, and admission webhooks** needed for custom resources at compatible versions.
3. Create namespaces, RBAC/service accounts, and required configs, ensuring zero production credentials enter the test system.
4. Restore Kubernetes objects and PVC/database data per selected methods.
5. Start workloads only once volumes, data, test ConfigMaps/Secrets, and external dependencies are ready.
6. Check Services, EndpointSlices, test DNS/ingress, probes, jobs/queues, and business access permissions.

Exact order depends on restore tools: some include restore hooks or custom resource sorting. Avoid blindly running `kubectl apply` on unreviewed YAML bundles, especially when cluster-scoped RBAC, webhooks, StorageClasses, PVs, or namespace resources might clash with target settings.

### Step 4 — Execute Restore in the Sandbox

Illustrating **version- and plugin-dependent Velero syntax**:

```bash
# Run only when kubeconfig and Velero point to the isolated DR environment.
# Never run directly against live production data/configs.
velero restore create dr-restore-20261129 \
  --from-backup <backup-name> \
  --include-namespaces shop-prod \
  --namespace-mappings shop-prod:shop-restore
```

**Read warnings before running:**

- Depending on backups and plugins, this may restore cluster-scoped resources or volumes unexpectedly. Review included/excluded resources, PVs/PVCs, VolumeSnapshots, storage class mappings, and tool permissions beforehand.
- Namespace mapping does not rewrite hard-coded URLs, Secrets, Helm values, service DNS, ingress hosts, or app references.
- If the target namespace already holds resources, conflict/merge/skip policies must be explicit; never overwrite another environment's data or Secrets.
- Never use whole production namespace backups as test data without sensitive-data handling approvals.
- If tools/versions lack a flag, use their official equivalent syntax; **never disable isolation controls just to make a command pass**.

After restoring:

```bash
velero restore get
velero restore describe dr-restore-20261129 --details
velero restore logs dr-restore-20261129

kubectl --context dr-sandbox -n shop-restore get deployments,statefulsets,jobs,pods -o wide
kubectl --context dr-sandbox -n shop-restore get pvc
kubectl --context dr-sandbox -n shop-restore get events \
  --sort-by=.metadata.creationTimestamp
```

A restore showing `Completed` does not guarantee business workloads function, data is consistent, or network isolation holds. Further checks follow in subsequent steps.

### Step 5 — Verify Data and Transactions

Per workload type:

| Workload | Post-Restore Verification Checks |
| --- | --- |
| Stateless HTTP | Deployment available, Service endpoints Ready, right routes and responses |
| Database StatefulSet | Sample data/transaction IDs, schemas, checksums, WAL/PITR, read/write tests per runbook |
| File storage | File counts, sizes, checksums of representative datasets, POSIX/ACL permissions |
| Job/CronJob | Sample job runs cleanly, schedules do not duplicate, zero calls to real external services |
| Queue consumer | Message offsets or checkpoints restored cleanly, zero consumption of production queues |
| Operator/CRD | Custom resources reconcile cleanly, conditions valid, child resources created |
| Identity/RBAC | Right identities allowed/denied, zero unintended privilege escalation |
| Monitoring | Logs, metrics, traces, and alerts of test apps queryable |

Compare against trustworthy references **recorded prior to backup**. Computing checksums on files post-restore without source checksums only proves readability, not integrity.

### Step 6 — Measure RPO/RTO, Document Gaps, and Clean Up

Record UTC timestamps for:

```text
T0  Simulated incident begins
T1  Investigation/recovery workflow begins
T2  Restore point and decryption permissions verified
T3  API objects and data restore completed
T4  Test Pods/Services/Ingress ready
T5  Read/write transactions and integrity checks pass

Actual RTO = T5 - T0 (if recovery criteria require passing transactions)
Actual RPO = incident time T0 - latest recoverable data timestamp
```

In drills, if RTO targets start at another milestone, state it clearly; never shift definitions between runs to make numbers look better. Clean up test data per policy, revoke temporary accounts, and confirm neither source data nor canonical backups are deleted.

## 8. Restoring etcd: A Different Runbook from Namespace Restores

For **self-managed Kubernetes clusters**, etcd snapshots protect Kubernetes API state. Restoring etcd typically impacts the whole cluster, membership/quorum, and consistency between control plane and external systems. It is **not** equivalent to restoring a few Deployments.

### 8.1. What etcd Snapshots Have and Do Not Have

etcd snapshots capture Kubernetes API object state at a point in time; they may include Kubernetes Secrets (depending on at-rest encryption configs). Snapshots typically **do not contain**:

- PVC/PV file data residing on external backends.
- Off-cluster database/queue contents.
- Cloud resources and image registries.
- Private keys/certificates needed to stand up the cluster when stored outside etcd.

Example inspecting snapshot info with a version-matched tool **on a safe copy of the file**:

```bash
# Run only on lab/DR hosts holding the snapshot file and matching tools.
# For many modern etcd versions, use etcdutl to inspect snapshots.
etcdutl snapshot status /secure/dr/etcd-snapshot.db --write-out=table
```

File paths are examples. For clusters/kubeadm running other tool versions, verify the corresponding `snapshot status` command; never copy binaries/credentials directly from the internet onto control planes.

### 8.2. etcd Drills Require Separate Steps

1. Build an **isolated sandbox cluster** matching supported versions/recovery paths; prepare API Server, CAs, certificates, bootstrap configs, and networking.
2. Verify the snapshot, currency, integrity, version, and **decryption rights** if applicable.
3. Run restore per the official Kubernetes/etcd/kubeadm or provider runbook in the sandbox without overwriting production data directories.
4. Inspect etcd member health/quorum, kube-apiserver readiness, authn/authz, controllers/scheduler, and reconciliation.
5. Verify restoring namespaces, workloads, and matching PVC/database data **from independent backups**.
6. Review external resources created after the snapshot to prevent controllers from accidentally recreating/deleting cloud objects or losing sync.

**Warning:** real restore commands may require stopping etcd, swapping data directories, reconfiguring cluster membership, or editing static Pod manifests. Never run `etcdutl snapshot restore` or `force-new-cluster` on production as an experiment. Design and test aligned with recovery scope, RPO/RTO, and governance workflows.

With managed Kubernetes, many providers disallow direct customer access to etcd; use **provider-supported** backup/restore capabilities and APIs while keeping dedicated workload data backup plans.

## 9. Protecting Backups: Assume Accounts Can Be Compromised

Backups can hold data even more sensitive than logs: **Kubernetes Secrets, identities, customer data, databases, and full system configurations**. Thus, you must block not only unauthorized reads, but also **deletion/modification/re-encryption of copies using compromised credentials**.

### 9.1. Threat Model

| Threat | Potential Consequence | Controls to Verify |
| --- | --- | --- |
| Users with overly broad read rights | Exfiltrating Secrets, PII, schemas, topology | Least privilege, encryption, access audits |
| Backup tokens leaked in Pods/logs | Reading or wiping object storage | Workload identity, short-lived credentials, rotation |
| Production account compromised | Deleting/overwriting backups in same account | Cross-account copies, immutable storage, separated delete rights |
| Ransomware modifying backups | Zero clean restore points left | Immutability/Object Lock/WORM, versioning, integrity checks |
| Loss of KMS key or secret manager | Unable to decrypt backups | Key lifecycle/recovery, decryption drills from DR |
| Accidental deletion via automation | Losing older copies due to buggy retention/scripts | Soft delete/versioning, retention, and guardrails |
| Abused restore account | Restoring production data to unauthorized targets | Approvals, auditing, network/storage isolation |
| Insider with blanket admin rights | Can read, alter, wipe backups and audit trails | Separation of duties, multi-party approvals, independent audits |

**Realistic scope:** No system is immune to total compromise. If a single actor holds full power to alter IAM, KMS, retention, and storage infra, controls within the same trust domain can be bypassed. Designs must isolate administration and storage to reduce the likelihood of losing all copies together.

### 9.2. Least Privilege and Separation of Duties

Separate identities:

- **Backup writer:** only writes new backup objects to allowed paths/buckets, possibly reading metadata; **lacks bulk delete rights**.
- **Restore operator:** only reads/decrypts copies within scope and runs restores into approved targets; lacks default rights to delete original copies.
- **Retention administrator:** updates lifecycles/retention under controlled processes, separate from daily job service accounts.
- **Security auditor:** reads audit logs and metadata without decrypting every backup unnecessarily.
- **Break-glass:** emergency privileges with approvals, time limits, MFA, and logging; never used for routine jobs.

In cloud object storage, permissions akin to `PutObject`, `GetObject`, `ListBucket`, `DeleteObject`, KMS `Encrypt/Decrypt`, and policy modifications must be governed **separately**. Exact permission names vary by provider; never copy IAM policies from another system and assume least privilege holds.

**Kubernetes RBAC** governs API object operations inside the cluster, yet **does not replace cloud IAM** for backup buckets. Conversely, granting a ServiceAccount bucket access does not justify granting it `cluster-admin` in Kubernetes.

### 9.3. Workload Identities and Credentials

Prefer platform-supported **workload identity**/federated identity over long-lived access keys stored in Secrets. If long-lived credentials are unavoidable:

- Scope permissions, expirations, and regions/buckets; store in protected secret managers.
- Never print credentials into logs/traces, dumped env vars, Helm values in Git, or public shell commands.
- Maintain rotation and incident revocation workflows without halting backup jobs on rotation.
- Monitor credential usage from unusual networks/locations.
- Separate production backup writer credentials from sandbox restore reader credentials.

## 10. Encrypting Backups and Protecting Keys

### 10.1. Encryption at Rest and in Transit

- **In transit:** use TLS sending backups from clusters to object storage or DR systems; validate exact endpoints/certificates.
- **At rest:** encrypt backup objects/volumes via governed mechanisms controlling who can decrypt.
- **Client-side encryption:** if used, data is encrypted before hitting storage, requiring independent key backup/recovery plans.
- **Key management:** keep KMS keys in systems with RBAC, rotation, auditing, and dependency-exit recovery workflows.

**Important:** encrypting backups does not protect them if a compromised account holds both decryption and export rights. Control decryption paths, identity federation, access conditions, and audits.

etcd snapshots may contain Secrets encrypted at the Kubernetes API layer if encryption at rest is enabled; however, methods, keys, and metadata needed to decrypt can differ between backup and restore times. Never assume "etcd encryption at rest is enabled" means snapshot files in a bucket are fully protected or recoverable if KMS vanishes.

### 10.2. Drill **Decryption Capability**, Not Just Encryption

In an authorized DR environment:

1. Use the approved restore identity, never production admin accounts.
2. Access stored backups via the planned DR path.
3. Verify decryption succeeds and validate integrity.
4. Disable/rotate a test credential per runbook to verify recovery mechanics without risking production keys.
5. Record key IDs, permission grant policies, and procedures when the provider/KMS is unavailable.

Never put private keys or decrypted secrets into drill reports. Record **test outcomes** and references to access-controlled audit logs.

## 11. Immutability, Retention, and Anti-Deletion Controls

### 11.1. Why Versioning and "Immutable" Are Not Identical

- **Versioning** keeps old object versions on overwrites/deletes per provider mechanics; higher privileges can still delete versions or alter configs.
- **Soft delete** aids recovery within a set window; may not block actors authorized to permanently purge.
- **Object Lock/WORM/immutable retention** aims to block modifying/deleting copies for a configured term, depending on mode and backend support.
- **Cross-account/cross-region copies** shrink failure domains, yet require independent IAM, KMS, replication configs, and lifecycle rights.

A backup bucket with 30-day retention where the same service account can delete the bucket and disable retention may fail ransomware defenses.

### 11.2. Decisions Required Before Enabling

| Decision | Question |
| --- | --- |
| Retention | Which restore points are needed to meet RPO and data policies? |
| Immutability mode | Who can extend/shorten retention; is any override allowed? |
| Capacity/cost | How much will storage grow when early deletion is blocked? |
| Legal/privacy | Do data deletion rules conflict with retention, and how are conflicts resolved? |
| Cross-region/account | What happens if a region, identity provider, or KMS goes down? |
| Monitoring | Are there alerts on retention edits, deletions, policy edits, or copy-count drops? |

Some WORM modes **prohibit shortening retention** once locked; test in a sandbox and obtain approval before rolling out across all data. Never treat disabling lifecycles or cutting retention as routine capacity cleanup.

### 11.3. Deletion Permission Tests

Using **dummy objects holding zero real data** in a test bucket/namespace:

1. As backup writer, attempt deleting the test object: expected outcome is denial if designed that way.
2. As restore reader, read the test object and verify scoped access works.
3. As an unauthorized identity, verify listing/reading/decrypting fails.
4. With test immutable retention, confirm premature deletion or overwrite fails per provider mechanics.
5. Verify denied actions appear in independent audit logs.

Never run delete commands against production backups to "test if the policy blocks it". A blocked delete does not prove every other deletion vector (editing policies, root accounts, deleting KMS keys) is closed.

## 12. Auditing and Detecting Backup Tampering

### 12.1. Audit Trails to Preserve

- Who created/edited backup policies, retention, bucket ACLs, IAM roles, and KMS key policies?
- Which accounts read/exported/downloaded/decrypted backups, from where, and when?
- Which backups were deleted, marked for deletion, or replaced in versions?
- Are there unusual failures, sudden backup size drops, or disabled schedules?
- Were restores executed outside windows or into unapproved environments/accounts?
- Did anyone temporarily grant `cluster-admin`, object storage delete, or overly broad `kms:Decrypt`?

Store audit logs in read-only locations and **separate delete rights** from backup writers/restore operators. Audit trails only help when an actor performing risky actions cannot easily alter or erase tracks.

### 12.2. Alerts Worth Having

| Alert | Meaning |
| --- | --- |
| Latest backup exceeds RPO/schedule | Data-loss risk exceeds targets |
| Backup job failed or `PartiallyFailed` | Missing resources/volumes likely |
| Unusual drop in backup size/object count | Scope may have narrowed, leaving data unprotected |
| Zero copies outside failure domain | Cannot survive region/account loss |
| KMS decryption error or disabled key | Restore points may be unusable |
| Retention/IAM/backup location modified | Risk of bypassing protection policies |
| Bulk version/restore-point deletions | Potential mistake or attack |
| Anomalous restores | Risk of data exfiltration or unauthorized DR activity |

Backup success monitoring must track the **age of verified restore points**, not just `success=1` from the latest job run. A completed backup missing critical volumes must be flagged as failing coverage.

## 13. Monitoring Backups with Metrics, Logs, and Inventory Reconciliation

### 13.1. What to Export to Observability Systems

Monitor at minimum:

| Metric/Signal | Interpretation |
| --- | --- |
| Timestamp of completed and **verified** backup | Measures restore point freshness |
| Duration | Spots backups exceeding expected windows |
| Protected resource/volume count | Spots scope gaps |
| Total bytes and historical delta | Spots anomalous backups (does not prove integrity alone) |
| Export/copy status to independent location | Spots missing DR copies |
| Age of last passing **restore test** | Separates having backups from proven restores |
| Decrypt/restore errors | Spots KMS/credential/compatibility issues |
| IAM/retention/key change events | Alerts on unauthorized access risks |

Note that tools emit custom metrics; do not assume the sample metrics below exist out of the box.

### 13.2. PromQL Examples with Controlled Custom Metrics

Suppose the backup system exposes custom metrics:

```promql
# Age (seconds) of the latest verified backup.
time() - backup_last_verified_success_timestamp_seconds{
  backup_policy="orders-critical"
}
```

```promql
# Age (seconds) of the latest passing restore drill.
time() - backup_restore_test_last_success_timestamp_seconds{
  backup_policy="orders-critical"
}
```

```promql
# Number of failed backup jobs in 24 hours (assuming a counter).
increase(backup_job_failures_total{
  backup_policy="orders-critical"
}[24h])
```

Metric names here are **organization-defined examples**, not built-in Kubernetes/Velero metrics. If missing, pull signals from your real monitoring setup. Use bounded-cardinality labels like `backup_policy`; never embed tokens, Secret paths, random backup object IDs, or user data into metric labels.

### 13.3. Coverage Reconciliation

A backup job can report `Completed` while omitting newly created objects or missing namespaces due to wrong selectors. Reconcile:

- Approved inventory lists of namespaces/workloads needing backup.
- PVC lists and sizes, plus backup methods per volume type.
- Critical CRDs/Custom Resources and Secrets/ConfigMaps included in scope.
- Off-cluster databases and application artifacts backed up?
- Copies exported to independent locations and integrity-verified?

Run reconciliation **before** each drill and whenever workload topology changes, such as migrating from stateless Deployments to volume-backed StatefulSets.

## 14. Scenario 1: Namespace Backup Succeeded, Yet Pods Cannot Read Data

**Illustrative context:** Ops restores namespace `orders` into staging. Deployments, ConfigMaps, Secret references, and PVC objects appear, yet the app hits `I/O error` opening data.

**Possible evidence:**

```text
Restore status: Completed
Deployment: desired=2, available=0
PVC: Bound
Pod Event: FailedMount or application logs fail reading files
Filesystem: missing data files or wrong permissions
```

**Layered investigation:**

1. Did the backup include **volume data** or only PV/PVC metadata?
2. Are CSI driver, StorageClass, volume snapshot/content, and backend compatible with the target cluster?
3. Do access modes, `fsGroup`, UID/GID, and volume mounts match application requirements?
4. Did the source backup quiesce the database, or snapshot at an inconsistent moment?
5. Were pre-backup checksums/transaction markers recorded for comparison?
6. If the restore lacks data, is there a secondary backup in independent storage matching RPO?

**Lesson:** `PVC Bound` and `Restore Completed` are insufficient; tests must read valid data using the application itself or tooling built for that workload.

## 15. Scenario 2: Ransomware Wipes Snapshots Using Backup Job Credentials

**Illustrative context:** A backup-writer service account holds permissions to edit policies and delete entire buckets. Once credentials leak, attackers wipe multiple restore points; backup schedules may keep running, yet historical recovery points are gone.

**Root weaknesses:**

- Backup writer, backup administrator, and restore operator share one identity.
- Backups and production live in the same account, KMS key policy, and delete permission scope.
- Versioning enabled without independent immutable retention.
- Audit logs live in a bucket/account deletable by the same compromised credential.

**Risk-reducing design:**

1. Scope workload identities to writing new copies only; deny delete/policy-admin permissions.
2. Copy verified backups to a separate account/failure domain with separate read/decrypt rights.
3. Enable WORM/Object Lock/immutable retention per needs and reviewed policies.
4. Separate KMS key custody; restrict key deletion/disabling and test restores from DR.
5. Monitor audits/events for permission/retention edits and anomalous deletions.
6. Drill with **canary objects containing zero real data**, confirming deletions are blocked.

**Never conclude** a system resists ransomware just because multiple backups exist: if every copy shares one credential with delete rights, all can be wiped simultaneously.

## 16. Scenario 3: Recovery Takes Too Long Despite Fresh Snapshots

**Illustrative context:** A database has a 15-minute RPO and 60-minute RTO. The snapshot is 7 minutes prior to the outage, yet provisioning cluster, CSI volumes, certificates, and DNS takes 2 hours.

**Assessment:** Verified data RPO may pass, yet RTO **fails**. Causes are not necessarily snapshot download speeds; they may include:

- Missing runbooks/automation to rebuild networking, ingress, secret managers, storage, and endpoints.
- Restore operators lacking standby permissions, waiting on manual grants.
- KMS keys unreachable from the DR region.
- Container images pruned from registries or missing Helm charts.
- Database recovery/checksums taking longer than estimated.
- DNS cutover and client reconnect delays left unmeasured in prior drills.

**Remediation:** pre-provision needed capacity and dependencies, drill IaC provisioning, keep immutable artifacts, verify key access, automate repeatable steps, and time every checkpoint. **Never relax RTO on paper** just so drills pass; changing targets requires business owner agreement.

## 17. Drill Report: Prove Instead of Writing "Success"

Report template usable in internal tickets:

```text
Exercise ID: DR-K8S-2026-11-29-01
Owner / reviewer: <responsible-team>
Source: <production-cluster-id>, namespace/workload: <scope>
Target: <dr-sandbox-cluster-id>, isolation: <isolated>
Scenario: <namespace-deletion|pv-corruption|regional-outage|...>
Backup ID / restore point UTC: <id> / <timestamp>
Backup coverage: API objects, PVC data, DB, keys, artifacts: <evidence>
Backup immutable copy / failure domain: <evidence>
Tool and version: <velero|db-backup-tool|provider-API>
Kubernetes version / CSI / operator versions: <versions>
RPO target: <duration>
RTO target: <duration>

Timeline UTC:
  T0: Incident start
  T1: Restore authorized
  T2: Backup point verified / decrypted
  T3: API resources + data restore completed
  T4: Workload Ready / Service reachable
  T5: Integrity check and business transaction passed

RPO actual: <duration + source of truth>
RTO actual: <duration + starting/ending definition>
Tests:
  Kubernetes API objects: PASS | FAIL | BLOCKED
  Persistent data checksum: PASS | FAIL | BLOCKED
  Database transaction consistency: PASS | FAIL | BLOCKED
  Service/Ingress/DNS: PASS | FAIL | BLOCKED
  RBAC/Secret replacement: PASS | FAIL | BLOCKED
  Network isolation from production: PASS | FAIL | BLOCKED
  Backup access/decryption: PASS | FAIL | BLOCKED
  Backup delete-deny canary: PASS | FAIL | BLOCKED

Findings / cause / corrective actions: <list>
Unverified dependencies or risks: <list>
Evidence references: <private-access-controlled-location>
Result: PASS | PARTIAL | FAIL
Decision on DR readiness: <approved-or-not>
Next exercise date / owners: <plan>
```

A **PARTIAL** run may have restored resources yet failed to prove data/transactions passed. Record specific reasons; never flip `BLOCKED` to `PASS` just to inflate pass counts.

### 17.1. Timing Each Stage

| Stage | Start | End | Evidence |
| --- | --- | --- | --- |
| Access approval | T0 | T1 | Incident logs, audit |
| Select backup/decrypt | T1 | T2 | Backup ID, key audit, checksums |
| Build cluster/dependencies | T2 | T3a | IaC logs, API readiness |
| Restore state and data | T3a | T3 | Restore logs, PVC/data |
| Pods/Service ready | T3 | T4 | `kubectl`, EndpointSlices, probes |
| Business verification | T4 | T5 | Transaction checks, SLIs |

This table pinpoints RTO bottlenecks. Improvements often come from cutting permission wait times or pre-building dependencies, not necessarily speeding up backup tools.

## 18. Recovery Drill Checklist

| Question | Required Evidence |
| --- | --- |
| Are RPO/RTO confirmed by system owners? | Clear targets and calculation definitions |
| Do backups cover both API objects and workload data? | Inventory, PVC/DB artifacts, and backup scope |
| Does restore point predate simulated outage and meet target? | UTC timestamps, versions, and verification status |
| Do copies exist outside production failure domains? | Separated accounts/regions/storage paths and permissions |
| Can DR read/decrypt without production admins? | Restore identity and KMS access tests |
| Is the restore environment isolated from live data/traffic? | IAM, NetworkPolicy, mock endpoints, zero external side effects |
| Was an actual restore run, not just a tabletop? | Restore logs, resource statuses, volume data |
| Do databases/volumes have suitable consistency? | Checksums, transaction/PITR tests |
| Do Services run and serve test transactions? | Readiness, EndpointSlices, API tests, latency/errors |
| Do RBAC, webhooks, and CRDs/operators work? | Authorization, admission/reconciliation tests |
| Are CronJobs/queues/webhooks controlled? | Zero impact on workloads outside the lab |
| Do measured RPO/RTO meet targets? | Timelines and before/after metrics |
| Were access/delete-deny checks tested on dummy objects? | Policy logs and audit records |
| Are backups encrypted with protected keys? | KMS policies, decrypt tests, rotation plans |
| Are retention/immutability verified? | Provider configs and canary tests |
| Do alerts fire on backup failures, disabled keys, IAM/retention edits? | Independent monitoring and auditing |
| Were runbooks updated post-drill? | Owners, action items, residual risks, next date |

## 19. Summary

In Kubernetes, **backups are a necessary condition, yet drilled recoverability is the real proof**. etcd snapshots, Kubernetes resources, PVCs, databases, KMS, and artifacts can live in different failure domains; only with every component present and restored in proper order can workloads converge to desired state and serve users.

A reliable recovery program must **set clear RPO/RTO, drill in isolated environments, verify data and transactions, measure real timings**, while defending backups against loss and unauthorized access using **least privilege, encryption, key management, immutable retention, separated copies, and independent audits**. Drill outcomes must drive concrete improvements so operations teams never discover during a real production outage that backups lacked data, couldn't decrypt, or missed deadlines.
