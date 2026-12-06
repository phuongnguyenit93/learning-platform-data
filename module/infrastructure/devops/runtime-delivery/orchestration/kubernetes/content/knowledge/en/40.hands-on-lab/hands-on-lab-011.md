# Backing Up, Test-Restoring, and Reconciling Data and Configuration

In Kubernetes, a Deployment can be recreated from manifests and a new Pod can inherit the same Service name, yet **data previously written by the application** does not automatically live inside those declarative files. Conversely, a PVC snapshot may hold every binary byte while lacking the Secrets, ConfigMaps, RBAC, StorageClass, CSI configuration, image version, or context required for the app to read that data. Therefore, backup verification cannot stop at "did the backup file get created?"—it must answer: **can we restore a functioning service and reconcile both its data and configuration?**

This **hands-on lab** builds a backup and test-restore scenario on Kubernetes, tying together Namespaces, Deployments, Services, PVC/PVs, scheduling, RBAC, networking, storage, and desired-state reconciliation controllers. You will deploy a lab workload with a ConfigMap and PVC, write sample data, back up configuration and data, restore into an **isolated namespace**, and verify checksums, config, availability, and request routing. Later sections explain scaling this approach to production databases, CSI VolumeSnapshots, Kubernetes backup tools, and full-cluster disaster recovery plans.

**Guiding principle:** a backup is *trustworthy* only after a test restore in a suitable environment verifies data correctness and measures real recovery time. A backup may succeed while restore fails because encryption keys were lost, volumes are zone-locked, CRDs are absent, or application credentials expired.

> **Safety:** all mutating commands in this lab target authorized lab clusters/namespaces only. Never test by deleting production PVCs, PVs, Namespaces, Secrets, StorageClasses, VolumeAttachments, or databases. The `orders.csv` file contains dummy data—never use real customer data. Example Linux commands assume Bash, `kubectl`, and `sha256sum`/`mkdir` on your workstation; adapt for other operating systems.

## 1. Learning Outcomes and Completion Criteria

After this lab, you should be able to:

1. Classify assets needed for recovery: **declarative configuration**, **application data**, **Secrets/keys**, **API state**, and **external dependencies**.
2. Define RPO, RTO, backup scope, consistency, and restore capability into an isolated failure domain.
3. Back up manifests/ConfigMaps as a **versioned source of truth** and PVC data using a lab-appropriate mechanism.
4. Create a separate target namespace, provision resources from manifests, and **restore data into a new PVC** without touching the source namespace.
5. Reconcile **data content**, **config files**, **image versions**, **PVC/StorageClass**, and **request serving**.
6. Distinguish `Running`, `Ready`, PVC `Bound`, Deployment `Available`, and **business checks**.
7. Inject a controlled discrepancy into the **restored target**, detect it via checksum/diff, and fix it without harming the source.
8. Document evidence, clearly state tested scope, and list gaps that must be closed before production adoption.

### 1.1. Lab Pass Criteria

| Item | Pass condition | Evidence |
| --- | --- | --- |
| Isolation | Source and restore live in different namespaces with distinct PVCs | `kubectl get pvc -A`, Pod/PVC UIDs |
| Data backup | Backup file exists and its hash matches source at checkpoint | `sha256sum` at source and on backup file |
| Config backup | Reviewed source manifests and live state records captured | Manifest files, `kubectl get ... -o json` |
| Data restore | File inside target volume matches checkpoint hash | `sha256sum` inside target Pod |
| Config restore | ConfigMap, image, mounts, Service, and declared specs match expectations | `kubectl get`/`exec`/manifest comparisons |
| Availability | Deployment Ready and Service serves the restored file | `rollout status`, controlled HTTP GET |
| Drift/corruption check | Altering **target** data breaks checksum; re-restoring repairs it | Before/after hashes, repair logs |
| Scope honesty | Report does not claim production DR, real DB, or multi-zone tests if unexecuted | Explicit "not tested" list |

A successful `kubectl apply` only confirms desired state reached the API. It is **not** enough to declare recovery complete if Pods are unready, volumes unmounted, or data unverified.

## 2. Map of What Needs Backing Up in Kubernetes

### 2.1. Five Distinct State Layers

```mermaid
flowchart TD
    G["Git / Helm / Kustomize / IaC: desired config"] --> API["Kubernetes API objects"]
    API --> D["Deployment / Service / ConfigMap / RBAC"]
    API --> C["CRD / CR / Operators"]
    API --> P["PVC -> PV -> CSI backend volume"]
    P --> DATA[("File / Database / Queue data")]
    EXT["External IAM, Registry, DNS, LB, KMS / CA"] --> D
    EXT --> P
    BK["Layered backup plan"] -.-> G
    BK -.-> API
    BK -.-> DATA
    BK -.-> EXT
    RS["Restore to isolated environment"] --> CHECK["Verify config + data + functionality"]
```

| Layer | Examples | Where stored and how to restore? |
| --- | --- | --- |
| **Source configuration** | Deployment, Service, ConfigMap, NetworkPolicy, HPA, RBAC, Helm values | Versioned Git/OCI artifact/IaC; reapply in dependency order |
| **API / object state** | CRDs, custom resources, controller status, Helm release metadata | Appropriate resource backup; retain CRDs/CRs and mind ownership |
| **Application data** | PostgreSQL, uploaded files, queues, PVC data | App-consistent backups, snapshots/replication, or verified file backups |
| **Secrets / keys** | DB credentials, Redis passwords, TLS private keys, encryption keys | Secret store/KMS and encrypted backups, RBAC, rotation, access control |
| **External dependencies** | IAM, cloud load balancers, DNS, object storage, registries, storage backends | IaC/provider recovery runbooks, configurations, and permissions |

**Do not "back up a Pod" expecting the old Pod to resume running.** Pods are replaceable processes; what matters are desired manifests, durable data, and external systems. Fields like `status`, `resourceVersion`, `uid`, and `managedFields` are API/controller-managed; exporting `kubectl get ... -o yaml` is great evidence, yet **is not automatically a clean restore file to re-apply verbatim**.

### 2.2. What Is Not Automatically Protected

- `emptyDir` disappears when a Pod vanishes; container writable layers are not durable storage.
- Backing up a `Deployment` does not capture files inside a PVC.
- Backing up PV/PVC **API objects** does not back up bytes on the backend volume.
- etcd snapshots mainly protect Kubernetes API state on self-managed clusters; **they do not include PV data, external databases, cloud IAM, or LoadBalancers**.
- Volume snapshots may be crash-consistent without guaranteeing database transactional consistency.
- A `pg_dump` file captures a single DB's schema and data, but misses instance-wide roles, app connections, or other databases.
- Backing up plaintext Secrets without key/permission controls creates a **security incident**.

This lab simulates two core layers: **manifests/config** and **files inside a PVC**. Production extensions cover the remaining layers.

## 3. Planning: RPO, RTO, Consistency, and Failure Domains

### 3.1. Two Measurable Objectives

- **RPO — Recovery Point Objective:** maximum acceptable data loss measured in time. For example, hourly backups do *not* guarantee an hour's RPO is always achievable—account for write flushing, backup job durations, and replication lag.
- **RTO — Recovery Time Objective:** allowed elapsed time to **restore the business service to proper operation**, not merely when a CLI prints "restore completed."

A plan must also answer:

| Question | Why it matters |
| --- | --- |
| When was the backup taken? | Aligns data with config revision so old code doesn't hit incompatible new schemas |
| What consistency level applies? | Static files copy safely with no writers; databases need consistent snapshots/dumps |
| Is it encrypted? | Prevents backups/Secrets from becoming data leaks |
| Is backup in the same cluster/zone? | If a cluster/zone fails, co-located backups can be lost too |
| Who can read/restore? | Restores access sensitive data and provision external resources |
| What is the restore target? | Same namespace, new namespace, new cluster, or another region |
| Do dependencies exist at target? | StorageClass, CSI, CRD/operators, image registries, NetworkPolicy, DNS, IAM |
| How is completion verified? | Hashes/row counts/transactions, HTTP smoke tests, health, logs, and SLOs |

### 3.2. Defining a Recovery Point

A **recovery point** needs enough metadata to be repeatable, e.g.:

```text
recovery-point: rp-lab-001
captured-at-utc: <ISO-8601 timestamp recorded during lab>
source-namespace: backup-lab-src
config-revision: <Git commit or manifest checksum>
data-artifact: dr-evidence/orders.csv
data-sha256: <hash recorded from source at checkpoint>
image-reference: busybox:1.36
storage-class: <actual StorageClass name>
source-pvc: lab-data
source-pvc-uid: <UID>
restore-target: backup-lab-dr
consistency: static file, writes stopped prior to copy
operator: <operator>
```

Fill `<...>` fields with **real observed outputs**. A recovery point should never be just a bare backup filename detached from configuration state and timestamps.

### 3.3. Consistency Windows and Proper Ordering

In this lab, we write the file once and **stop all writes** during backup. With zero active writers during the copy window, before/after checksums provide reliable proof.

Real applications may require:

- Engine-native logical/physical backups (WAL/binlog/checkpoint, transaction-consistent dumps).
- Quiescing/flushing or snapshot hooks coordinated between the storage driver and app.
- Multi-volume/DB coordination; snapping individual volumes independently does not create cross-volume transactional consistency.
- Transactional outboxes/checkpoints so messages or side effects are neither lost nor duplicated after restore.
- Clear definition of **data recovery point time** and reconciliation of subsequent transactions.

Never run `kubectl cp` against a volume actively written to by a database and claim an application-consistent backup.

## 4. Lab Architecture: Two Namespaces, Two PVCs, One Data Source

### 4.1. Components

```mermaid
flowchart LR
    subgraph SRC["backup-lab-src: source"]
      SC["ConfigMap lab-config"]
      SP["Deployment/Pod lab-store"]
      SV["Service lab-store"]
      SD[("PVC lab-data: orders.csv")]
      SC --> SP
      SP --> SD
      SV --> SP
    end
    subgraph LOCAL["Controlled backup"]
      MAN["app.yaml + revision"]
      FILE["dr-evidence/orders.csv"]
      EVID["Hashes and JSON snapshots for verification only"]
    end
    subgraph DST["backup-lab-dr: restore"]
      DC["ConfigMap lab-config"]
      DP["Deployment/Pod lab-store"]
      DV["Service lab-store"]
      DD[("New PVC lab-data")]
      DC --> DP
      DP --> DD
      DV --> DP
    end
    SC -.-> MAN
    SD --> FILE
    SP -.-> EVID
    MAN --> DC
    MAN --> DP
    FILE --> DD
```

Both PVCs share the **name** `lab-data` across **two distinct namespaces**, making them independent objects. Under normal dynamic provisioning, each PVC receives its own volume. Still, always **verify actual `spec.volumeName` / PV UID / CSI volume handle** before writing to the target so static PV bindings or special storage configurations never point to the same backend volume accidentally.

### 4.2. Prerequisites

- Working **lab** cluster and `kubectl`; confirm context before any mutating command.
- Permissions to create Namespaces, ConfigMaps, PVCs, Deployments, Services, and read Pods/Events within allowed scope.
- Cluster has a default StorageClass or an assigned StorageClass supporting dynamic PVC provisioning (`ReadWriteOnce`).
- Nodes can pull an org-approved BusyBox image containing `sh`, `cat`, `sha256sum`, `tar`, and `httpd`.
- Workstation has disk space for file copies, `sha256sum`, and protected artifact storage.
- No real data, real Secrets, or other Pods sharing the lab PVC.

`busybox:1.36` is illustrative; in air-gapped or supply-chain-controlled environments, substitute an approved mirrored image, pin its digest, and verify the `httpd` applet. **Do not** swap images while assuming identical behavior—record the exact image version in the recovery point.

### 4.3. Verify Context and Permissions

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclasses
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n backup-lab-src
kubectl auth can-i create persistentvolumeclaims -n backup-lab-src
kubectl auth can-i get pods -n backup-lab-src
```

Checking permissions on a non-existent namespace is only meaningful where RBAC evaluates pre-creation scope; results vary by identity and cluster rules. If you lack namespace creation permission, ask an admin for **two lab namespaces** per policy instead of requesting `cluster-admin`.

## 5. Step 1 — Creating Reusable Manifests and Source of Truth

### 5.1. Manifest `app.yaml` Usable Across Both Namespaces

Create `app.yaml` in your lab directory with **namespaced resources omitting `metadata.namespace`**. Pass target namespaces with `-n` during apply. Never apply manifests into `default` unintentionally.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-config
data:
  app.properties: |
    application.name=orders-lab
    data.format=csv-v1
    expected.rows=2
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lab-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-store
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: lab-store
  template:
    metadata:
      labels:
        app: lab-store
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: store
          image: busybox:1.36
          command:
            - sh
            - -c
            - exec httpd -f -p 8080 -h /data
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /orders.csv
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            tcpSocket:
              port: http
            periodSeconds: 10
            failureThreshold: 3
          volumeMounts:
            - name: data
              mountPath: /data
            - name: config
              mountPath: /etc/demo
              readOnly: true
      volumes:
        - name: data
          persistentVolumeClaim:
            claimName: lab-data
        - name: config
          configMap:
            name: lab-config
---
apiVersion: v1
kind: Service
metadata:
  name: lab-store
spec:
  selector:
    app: lab-store
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Design explanation:**

- ConfigMap stores demo app config, recreatable directly from manifest.
- PVC holds `orders.csv`, which lives outside Git and requires separate byte-level backup.
- `Recreate` with one replica minimizes risk of two lab Pods concurrently writing to one RWO PVC during rollouts. `ReadWriteOnce` is not an application-wide transaction lock.
- Readiness probes `GET /orders.csv`; before writing/restoring data, the Pod will be `Running` yet `NotReady`. This is **intentional**, illustrating the difference between a live process and ready data.
- Liveness checks only TCP so Kubernetes doesn't endlessly restart the Pod while the data file doesn't exist yet. These probes are simplified for the lab and do not replace production probes.
- BusyBox `httpd` serves `/data` over an internal Service without public Ingress.
- Secrets are omitted from the lab manifest to avoid modeling plaintext credentials in Git. Production must use Secrets/ExternalSecrets and proper keys.

### 5.2. StorageClass Considerations

The manifest omits `storageClassName` to use the cluster's default StorageClass if available. If the PVC stays Pending, inspect:

```bash
kubectl get storageclasses
kubectl -n backup-lab-src get pvc lab-data
kubectl -n backup-lab-src describe pvc lab-data
```

With `volumeBindingMode: WaitForFirstConsumer`, seeing the PVC Pending before the Deployment spawns a Pod **can be normal by design**; the scheduler needs the consumer Pod to pick topology. Never enforce a "PVC must be Bound before Deployment creation" gate in that case.

If the cluster lacks a default StorageClass, pick an approved test StorageClass per platform guidance and update the manifest **before creating the PVC** rather than hacking an already-Bound PVC. Never use `hostPath` in production or delete PV/CSI objects to force tests through.

## 6. Step 2 — Deploying Source and Generating Verification Data

### 6.1. Create Namespaces, Apply Manifest

**The commands below mutate the cluster; run only in an approved lab.**

```bash
kubectl create namespace backup-lab-src
kubectl create namespace backup-lab-dr

kubectl apply -n backup-lab-src -f app.yaml
kubectl -n backup-lab-src get configmap,pvc,deployment,service
kubectl -n backup-lab-src get pods -l app=lab-store -o wide
kubectl -n backup-lab-src get events \
  --sort-by=.metadata.creationTimestamp
```

The target namespace is created, yet **the app is not applied there yet**. If the source Pod isn't Running, diagnose `Pending`, `ImagePullBackOff`, `FailedCreatePodSandBox`, `FailedMount`, and Events. Because the file doesn't exist yet, `kubectl rollout status` **will not pass yet** due to readiness failing; do not delete the Deployment to bypass a designed state.

### 6.2. Write Sample Data Once

Wait until the Pod can accept `exec`: container running and PVC mounted. Then write two dummy transaction rows **containing zero sensitive data**:

```bash
# Synthetic lab data; never write into production PVCs.
printf 'order_id,amount\nORD-001,100\nORD-002,200\n' |
  kubectl -n backup-lab-src exec -i deployment/lab-store \
    -- sh -c 'cat > /data/orders.csv'
```

Stdin is piped through `kubectl exec -i` without needing TTY `-t`. Once done, **stop all writes to the file** to establish a stable backup point. If your lab Pod differs from the example, never write into a volume used by another app.

Read back and compute checksums:

```bash
kubectl -n backup-lab-src exec deployment/lab-store \
  -- cat /data/orders.csv

kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /data/orders.csv

kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /etc/demo/app.properties
```

Expect a header plus **two rows** matching what you wrote. `sha256sum` computes byte hashes; it doesn't prove complex DB transactional consistency, yet suffices for comparing static lab files.

### 6.3. Verify Source Workload Serves Requests

```bash
kubectl -n backup-lab-src rollout status \
  deployment/lab-store --timeout=180s

kubectl -n backup-lab-src get pods -l app=lab-store -o wide
kubectl -n backup-lab-src get pvc lab-data -o wide
kubectl -n backup-lab-src get endpointslices \
  -l kubernetes.io/service-name=lab-store -o yaml
```

From the running BusyBox container, test the Service path:

```bash
kubectl -n backup-lab-src exec deployment/lab-store -- \
  wget -qO- http://lab-store.backup-lab-src.svc.cluster.local/orders.csv
```

This assumes cluster DNS domain `cluster.local`; some clusters use another domain. If `wget` is unavailable or NetworkPolicy blocks it, use an **approved** debug pod/tool along the same HTTP path. Calling from inside the same Pod checks the ClusterIP Service path within that namespace, without proving cross-node or ingress routing.

## 7. Step 3 — Creating the Backup and Recording Config Fingerprints

### 7.1. Set Up Evidence Directory on Workstation

From the directory containing `app.yaml` on your `kubectl` host:

```bash
OUT=./dr-evidence
mkdir -p "$OUT"

# Save manifest checksum; in real setups attach Git revision.
sha256sum app.yaml > "$OUT/manifest.sha256"

# Save live state snapshots solely for comparison / investigation.
kubectl -n backup-lab-src get configmap lab-config -o json \
  > "$OUT/configmap-source.json"

kubectl -n backup-lab-src get deployment lab-store -o json \
  > "$OUT/deployment-source.json"

kubectl -n backup-lab-src get pvc lab-data -o json \
  > "$OUT/pvc-source.json"

kubectl -n backup-lab-src get service lab-store -o json \
  > "$OUT/service-source.json"
```

**Important:** JSON exports from `kubectl get` include server-generated metadata/status useful for comparison, yet **should not be re-applied verbatim for restores**. The reproducible configuration in this lab is the reviewed, versioned `app.yaml`. In production, Helm/Kustomize/GitOps/IaC may own configuration; restore using the owning tool rather than applying raw live-state dumps that cause drift.

`Secret` resources are not exported to this lab folder. For real data, store backups and logs in encrypted, access-controlled, retention-managed locations—a folder on a laptop is not production DR.

### 7.2. Back Up Bytes from PVC Using `kubectl cp`

Locate the running Pod and copy the file to your workstation:

```bash
SRC_POD=$(kubectl -n backup-lab-src get pod \
  -l app=lab-store \
  -o jsonpath='{.items[0].metadata.name}')

echo "Source Pod: $SRC_POD"

kubectl cp \
  "backup-lab-src/$SRC_POD:/data/orders.csv" \
  "$OUT/orders.csv"

sha256sum "$OUT/orders.csv" > "$OUT/orders.sha256"
```

`kubectl cp` typically requires `tar` inside the container, so the image must include it. It is not a production backup solution for live databases, nor does it preserve all permissions, xattrs, or symlinks across arbitrary filesystems. Here we copy **a single static file** at a clean checkpoint.

If copying fails, **do not proceed to restore** and mark success. Check Pod name, `pods/exec` permissions, file path, `tar`, API server connectivity, and local disk space.

### 7.3. Verify Backup Against Unchanged Source

Compare hashes in both places:

```bash
# Hash computed inside source PVC:
kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /data/orders.csv

# Hash of backup file on workstation:
sha256sum "$OUT/orders.csv"

# Hash of mounted ConfigMap:
kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /etc/demo/app.properties
```

Both `orders.csv` hashes must **match identically**. If they differ, check whether the file was modified mid-copy, truncated during transfer, or copied from the wrong Pod/namespace. Capture a fresh consistent recovery point rather than hand-editing backups to match hashes.

Record:

- Backup timestamp and verification timestamp.
- Hash of `app.yaml`.
- Hashes of source and backed-up data files.
- Hash of ConfigMap inside Pod, image name, StorageClass, and PV.
- PVC/Pod UIDs and Node to distinguish recreated resources.
- Consistency condition: **zero writers** during the measurement window.

### 7.4. Ensure No Sensitive Data or Config Was Copied Accidentally

Before storing into real backup repositories, scrub or encrypt credentials, access tokens, private keys, session cookies, and user data. Even `kubectl get deployment -o json` can expose plaintext env vars or sensitive configs if an app was misconfigured. Never upload entire `Secrets` into tickets or public repos just to "keep a complete backup."

Where compliance applies, protect data **in transit** and **at rest**, enforce KMS keys, restrict backup/restore RBAC, enforce retention, and keep audit trails.

## 8. Step 4 — Restoring to Another Namespace Without Harming Source

### 8.1. Why Restore to a New Namespace?

An isolated restore proves:

- Manifests can provision objects from scratch.
- The new PVC binds a valid volume without overwriting the source volume.
- ConfigMap, Service, Deployment, and image recreate cleanly.
- Backed-up files can be loaded into a fresh filesystem.
- Errors in the restore environment can be debugged without impacting the source service.

A different namespace **is not a full failure domain**: both namespaces share the control plane, Nodes, CSI backend, and likely the same zone. This is the first step of DR drills; real DR typically requires separate clusters, regions, or backup accounts depending on objectives.

### 8.2. Provision Target Resources from Original Config

```bash
# Apply only the reviewed manifest verified to omit hardcoded metadata.namespace.
kubectl apply -n backup-lab-dr -f app.yaml

kubectl -n backup-lab-dr get configmap,pvc,deployment,service
kubectl -n backup-lab-dr get pods -l app=lab-store -o wide
kubectl -n backup-lab-dr get events \
  --sort-by=.metadata.creationTimestamp
```

The target Pod should show `Running` yet `Ready=False` because `orders.csv` does not exist yet. That matches the readiness design. Never set a pipeline gate requiring "Deployment Available before restoring data," which creates a **deadlock**: readiness waits for the file, while the file waits for Deployment Ready.

Wait for **container Running and volume mounted** to copy data, and enforce the Ready gate **after** restoration.

### 8.3. Verify the Two Volumes Do Not Share a Backend

Before writing into the target:

```bash
kubectl -n backup-lab-src get pvc lab-data \
  -o jsonpath='{.metadata.uid}{" "}{.spec.volumeName}{"\n"}'

kubectl -n backup-lab-dr get pvc lab-data \
  -o jsonpath='{.metadata.uid}{" "}{.spec.volumeName}{"\n"}'

kubectl get pv
```

Normally the PVC UIDs and PV names across the two namespaces are **distinct**. If unbound due to `WaitForFirstConsumer`, check Pod/scheduler/CSI first. With custom storage or static PVs, confirm backend volume handles are distinct rather than relying solely on namespace-separated PVC names.

**If both PVCs unexpectedly point to the same underlying volume, halt immediately.** Do not copy files or alter permissions on the target until independence is verified.

### 8.4. Restore the File into the Target PVC

Identify the target Deployment's Pod:

```bash
DST_POD=$(kubectl -n backup-lab-dr get pod \
  -l app=lab-store \
  -o jsonpath='{.items[0].metadata.name}')

echo "Restore Pod: $DST_POD"
kubectl -n backup-lab-dr get pod "$DST_POD" -o wide
```

Proceed only once the container is running and the volume is mounted:

```bash
# THE ONLY WRITE operation on the lab PVC in the restore namespace.
kubectl cp \
  "$OUT/orders.csv" \
  "backup-lab-dr/$DST_POD:/data/orders.csv"

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /data/orders.csv

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- cat /data/orders.csv
```

**Consistency note:** here we restore a simple file into a PVC with no other writers, not a live running database. In production, you may need to halt app writes, restore into a fresh volume/database, and only then open traffic; ordering and locking must follow the backup tool and application requirements.

### 8.5. Wait for Healthy Post-Restore State

```bash
kubectl -n backup-lab-dr rollout status \
  deployment/lab-store --timeout=180s

kubectl -n backup-lab-dr get pods -l app=lab-store -o wide
kubectl -n backup-lab-dr get pvc lab-data
kubectl -n backup-lab-dr get endpointslices \
  -l kubernetes.io/service-name=lab-store -o yaml

kubectl -n backup-lab-dr exec deployment/lab-store -- \
  wget -qO- http://lab-store.backup-lab-dr.svc.cluster.local/orders.csv
```

After restore, HTTP readiness `/orders.csv` should succeed, Deployment reaches 1 Available replica, and the Service routes to the Ready endpoint. Keep the restore inside lab bounds; never create a public Ingress or point customer DNS at this namespace.

If `rollout status` fails, inspect Events and check readiness, permissions, file contents, CNI/Service, or HTTP server before modifying the manifest.

## 9. Step 5 — Reconciling Data, Configuration, and Behavior

### 9.1. Reconcile Data via Checksum and Row Count

```bash
echo "SOURCE"
kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /data/orders.csv

echo "BACKUP"
sha256sum "$OUT/orders.csv"

echo "RESTORE"
kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /data/orders.csv
```

Success requires **all three SHA-256 hashes matching** and the file containing the expected two data rows. Never rely on file size alone: two files with identical byte counts can still differ in content and break applications.

Inspect semantic contents as well:

```bash
kubectl -n backup-lab-src exec deployment/lab-store \
  -- cat /data/orders.csv

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- cat /data/orders.csv
```

For databases, also check **per-table row counts, constraints, sequences, schema versions, sample queries, and test transactions in an isolated environment**. A matching dump file hash does not prove the DB restored cleanly or app logic works.

### 9.2. Reconcile Mounted ConfigMap

```bash
echo "SOURCE CONFIG"
kubectl -n backup-lab-src exec deployment/lab-store \
  -- cat /etc/demo/app.properties

echo "RESTORE CONFIG"
kubectl -n backup-lab-dr exec deployment/lab-store \
  -- cat /etc/demo/app.properties

echo "SOURCE CONFIG HASH"
kubectl -n backup-lab-src exec deployment/lab-store \
  -- sha256sum /etc/demo/app.properties

echo "RESTORE CONFIG HASH"
kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /etc/demo/app.properties
```

Hashes must match. Different namespace names are **intentional environment differences**; never require every metadata field across two objects to match. With volume-mounted ConfigMaps, updates propagate asynchronously; for env-injected configs, apps usually require restarts to pick up new values.

### 9.3. Reconcile Workload Shape

```bash
kubectl -n backup-lab-src get deployment lab-store \
  -o jsonpath='{.spec.replicas}{" "}{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n backup-lab-dr get deployment lab-store \
  -o jsonpath='{.spec.replicas}{" "}{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n backup-lab-src get service lab-store \
  -o jsonpath='{.spec.ports[0].port}{" "}{.spec.ports[0].targetPort}{"\n"}'

kubectl -n backup-lab-dr get service lab-store \
  -o jsonpath='{.spec.ports[0].port}{" "}{.spec.ports[0].targetPort}{"\n"}'
```

Also verify:

- Namespace, owner, labels, selectors, resource requests/limits, image, ports, and volume mounts.
- PVC `accessModes`, `resources.requests.storage`, `storageClassName` (possibly defaulted), and PV status.
- Pod `Ready`, Deployment `observedGeneration`/`availableReplicas`, Service EndpointSlice.
- RBAC, NetworkPolicy, ServiceAccount, and ConfigMaps/Secrets needed by real apps.
- External backends and config: DB URLs, issuers, IAM roles, CA trust, DNS, and LoadBalancers.

Do not force UIDs, `resourceVersion`, Pod IPs, ClusterIPs, or PV names **to be identical** as pass criteria—those identifiers legitimately differ across environments.

### 9.4. Check Desired State vs. Live State

A safe check compares live resources against the **reviewed manifest**:

```bash
# Non-mutating; exit code may be non-zero when diffs exist.
kubectl diff -n backup-lab-dr -f app.yaml
```

`kubectl diff` can be affected by defaulting, server-side apply, mutating webhooks, and field ownership; it does not replace checking specific business fields. Any diff must be **classified**, not automatically treated as an error. If Helm/GitOps owns the manifests, use that tool's diff/sync status instead of manual applies just to zero out `kubectl diff`.

### 9.5. Restore Acceptance Matrix

| Evidence category | Source value | Restored value | Criterion |
| --- | --- | --- | --- |
| Data file hash | Source SHA-256 | Target SHA-256 | **Equal** at recovery point |
| Business data | Two dummy orders and amounts | Two dummy orders matching source | No missing/duplicate/corrupt rows |
| ConfigMap hash | Config SHA-256 | Target config SHA-256 | Equal, aside from intentional env differences |
| Image/replicas | Manifest/generation | Live Deployment | Matches configuration |
| PVC | Source namespace volume | Dedicated target namespace volume | No unintended shared backend |
| Application readiness | HTTP health and Pod Ready | HTTP health and Pod Ready | Meets conditions |
| Service | HTTP GET on source | HTTP GET on target | Serves accurate content |
| Security | Source permissions | Least-privilege restore permissions | No unjustified privilege escalation |
| Measured RTO | Restore start time | Final smoke test pass time | Within target window |
| RPO | Recovery point timestamp | Restored data state | Meets defined requirements |

## 10. Step 6 — Intentionally Injecting a Discrepancy Only in the Target

A good backup strategy doesn't just restore something that "looks right"—it **detects corrupted content**. Practice with dummy target data that can be immediately repaired.

### 10.1. Modify the File in the Target Namespace

```bash
# ONLY inside backup-lab-dr; never touch the source.
kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sh -c 'printf "ORD-999,999\n" >> /data/orders.csv'

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /data/orders.csv

sha256sum "$OUT/orders.csv"
```

Expected: the target file hash changed and **no longer matches** the backup. Readiness likely remains `True` because `/orders.csv` still exists and returns HTTP 200—highlighting that **health probes do not verify data integrity**.

### 10.2. Re-Restore from the Recovery Point

```bash
# Overwrite only the restored file in the lab.
kubectl cp \
  "$OUT/orders.csv" \
  "backup-lab-dr/$DST_POD:/data/orders.csv"

kubectl -n backup-lab-dr exec deployment/lab-store \
  -- sha256sum /data/orders.csv

sha256sum "$OUT/orders.csv"
```

Hashes must match again. For a static lab file, a simple replacement suffices. For production databases, **never overwrite underlying data files of a live running DB**; restore via proper database tools/protocols into an isolated instance and run consistency validation.

### 10.3. Observing Config Drift Conceptually

You can compare the live ConfigMap against `app.yaml` or run `kubectl diff` as in Section 9.4, and note what happens if someone alters `data.format` from `csv-v1` to an unsupported version. You do not need to break the real ConfigMap to grasp the lesson: **restored data can match byte-for-byte yet remain unreadable by the new app due to schema/config drift**.

An advanced sandbox exercise could update the ConfigMap **in the target namespace** via a reviewed change, run smoke tests, and restore from the source of truth. Under GitOps, edit Git/Helm values rather than leaving live edits that controllers will revert.

## 11. Upgrading the Lab to a Production Backup Strategy

### 11.1. Database Data Must Be Backed Up Using Engine-Aware Tools

For PostgreSQL, logical backups commonly use `pg_dump` with supported permissions and versions:

```bash
# COMMAND SHAPE ONLY: run from an authorized host/Job;
# never put passwords or sensitive URLs into CLI args or tickets.
pg_dump \
  --format=custom \
  --file=orders.dump \
  --dbname=<source-database-connection>

# Inspect archive structure:
pg_restore --list orders.dump

# Restore into an ISOLATED DATABASE; never overwrite source DB:
pg_restore \
  --dbname=<isolated-restore-database> \
  --no-owner \
  --no-acl \
  orders.dump
```

Placeholders are not real connection parameters; authenticate via approved environment/secret managers. Depending on PostgreSQL version, extensions, ownership, tablespaces, and cluster-wide objects need separate backups. `pg_dump` provides a consistent snapshot for the dumped database, yet omits **other databases on the instance, global roles, WAL/PITR settings, and external state**. For point-in-time recovery, use proper base backups + WAL archiving/replication rather than periodic dumps alone.

**DB verification tests:** restore succeeding is not enough. Query representative tables, row counts, unique constraints, indexes, sequences, schema migration versions, permissions, and app connectivity. On large DBs, apply selective checksums/row counts, transaction consistency checks, and policy-compliant handling of sensitive data—avoid heavy locking queries against production.

### 11.2. When to Use CSI VolumeSnapshots?

Kubernetes provides `VolumeSnapshot`, `VolumeSnapshotClass`, and `VolumeSnapshotContent` APIs when the snapshot controller, CRDs, and supporting CSI driver are installed. Example creating a snapshot **from the lab PVC**:

```yaml
# Use only if the cluster has VolumeSnapshot CRDs/controller and a real class.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: lab-data-snapshot
  namespace: backup-lab-src
spec:
  volumeSnapshotClassName: replace-with-supported-class
  source:
    persistentVolumeClaimName: lab-data
```

Before creating, inspect:

```bash
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get crd volumesnapshots.snapshot.storage.k8s.io
kubectl -n backup-lab-src get pvc lab-data -o yaml
```

After creating in an authorized lab, check `VolumeSnapshot.status.readyToUse` and controller status. **`readyToUse=true` does not prove data restores accurately.** Provision a test PVC from the snapshot via `dataSource`, mount it to another Pod, compare checksums, and test the application.

Important caveats:

- Snapshots often depend on driver/backend/zone and are not automatically standalone off-domain backups.
- Not all drivers support cross-cluster or cross-namespace clones; namespaced VolumeSnapshots cannot be directly referenced by PVCs in other namespaces by default without appropriate workflows.
- Block-level snapshots may be crash-consistent rather than transaction-consistent for databases.
- Snapshot retention/deletion policies and `VolumeSnapshotContent` are critical resources; accidental deletion destroys recovery points.
- Restorability across Nodes/zones depends on StorageClass, driver, and backend.

Never manually edit `VolumeSnapshotContent`, PV, or `VolumeAttachment` to force a restore; engage the storage team per runbook.

### 11.3. Kubernetes Backup Tools Like Velero

On clusters running Velero or similar tools, objects and PV data can be backed up via configured plugins/mechanisms: CSI snapshots, filesystem backups, or backend snapshots. **Never assume Velero backed up PVC bytes** just because the backup CR and Deployment succeeded.

Example commands **only when Velero is properly installed and configured**:

```bash
# Create backup of lab namespace per approved policy and location.
velero backup create lab-backup-001 \
  --include-namespaces backup-lab-src \
  --wait

# Inspect backup status, errors, and warnings.
velero backup describe lab-backup-001 --details
velero backup logs lab-backup-001
```

Before test-restoring, check Velero version, `BackupStorageLocation`, `VolumeSnapshotLocation` / CSI/FSB mechanism, included plugins, target permissions, volume policies, and cluster-scoped resource handling. When source and target share a cluster, plan namespace mapping, PVC/PV identities, and naming collisions carefully—never overwrite a production namespace just to test.

**Independent restore drills are essential:** build a separate lab environment, restore per tool docs, and reconcile data, config, and application health. Supplement "backup completed" / "restore completed" counters with checksum/DB checks and smoke tests.

### 11.4. GitOps/IaC, Helm, and Reproducible Configuration

Your source of truth should include:

- Helm chart/app versions, `values.yaml`, and release commits/revisions.
- Kustomize bases/overlays, resource transforms, Namespaces, and NetworkPolicies.
- CRDs/CRs and operator versions; conversion webhooks/certificates must be healthy before restoring CRs.
- StorageClasses/CSI drivers, namespaced resources, ServiceAccounts/RBAC, and image provenance.
- Secret references, external secret stores, and KMS key backups/rotation.
- Cloud IAM, DNS, load balancers, object storage, subnets/IPs, and registry connectivity.

Raw Kubernetes resource exports can fail to apply due to UIDs, `resourceVersion`, or field ownership. **Standard restore practice rebuilds desired state from reviewed declarative sources**, lets controllers reconcile, and restores durable data into the right locations.

### 11.5. What Role Do etcd Snapshots Play?

On **self-managed** clusters, etcd snapshots form part of control-plane and API-state recovery. However, etcd restores affect the entire cluster, certificates, API object UIDs, and controllers—requiring runbooks matching topology, quorum, and version. Never run `etcdctl snapshot restore` just to "recover one ConfigMap" in a small lab.

On **managed** clusters, users typically lack direct etcd access. Rely on provider API/backup capabilities, GitOps/IaC, resource backups, and storage backups. Even with an etcd snapshot, **PV data and cloud backends live outside the snapshot**.

## 12. Restoring Applications with Dependencies in the Right Order

A frequent restore failure: the app Deployment is created before Secrets, CRDs/operators, databases, or volumes are ready. Kubernetes does not wrap all manifests in an atomic transaction. Build a **dependency graph** and wait on the right conditions.

```mermaid
flowchart TD
    START["Prepare target cluster/namespace"] --> INFRA["CSI/CNI/DNS/IAM/Secret store ready"]
    INFRA --> API["Apply Namespace, CRD, RBAC, ConfigMap, Secret refs"]
    API --> CTRL["Wait for operators/webhooks/API discovery"]
    CTRL --> DATA["Provision PVC / restore consistent data"]
    DATA --> CHECKSUM["Compare hashes / DB consistency"]
    CHECKSUM --> APP["Deploy application and Service"]
    APP --> READY["Wait for Ready/Available and EndpointSlice"]
    READY --> TEST["Smoke test HTTP, auth, DB/queue, business flows"]
    TEST --> DEC{"Data + config + SLOs pass?"}
    DEC -->|No| STOP["Keep isolated, investigate, do not cut over traffic"]
    DEC -->|Yes| DONE["Record recovery evidence, RTO/RPO"]
```

### 12.1. Avoid Deadlocking Gates

With `WaitForFirstConsumer` StorageClasses, PVCs do not bind until a consuming Pod lets the scheduler pick topology. Never block Pod creation waiting for `PVC Bound` if doing so deadlocks both. Deploy a dedicated restore Pod allowed to mount the PVC, wait for scheduling, restore data, and then start the app.

Similarly, if app readiness requires data to be present first, **do not** wait for Deployment Available before restoring. This lab intentionally left the Pod Running yet NotReady until `orders.csv` was copied.

### 12.2. Wait Conditions Must Be Specific

| Resource | Condition to verify |
| --- | --- |
| CRD | `Established=True` and valid API discovery |
| Operator | Deployment Ready, cache sync/CR reconcile, webhooks active |
| PVC | Bound to expected PV/StorageClass **at the appropriate stage** |
| Restore/migration Job | `Complete=True` and valid data output |
| Deployment | Matching `observedGeneration`, Ready/available replicas |
| StatefulSet | Readiness/quorum/leader, PVCs, and accurate data |
| Service | Selector/port/EndpointSlice Ready and live network requests pass |
| Ingress/Gateway | Routes/certificates/LB/DNS tested from an appropriate client |
| Backup tool | Job/snapshot status, artifacts present, and restore tests passing |
| Application | Health/latency, transactions, and business data validation |

Never apply a blanket `kubectl wait --for=condition=Ready` to every kind—not all resources have a Ready condition. And **never equate resource Ready status with accurate data**.

## 13. Troubleshooting Common Failures During Restore Drills

### Scenario A: Target PVC Stuck Pending

**Observation:** Applied manifests to new namespace; PVC Pending, Pod not Running.

**Possible causes:** no default StorageClass; quota/CSI provisioner error; `WaitForFirstConsumer` waiting for consumer; unsatisfied PV topology/zone; insufficient Node capacity/IPs.

**Evidence:** `kubectl describe pvc`, Pod Events, StorageClass `volumeBindingMode`, authorized CSI/controller logs.

**Action:** fix environment conditions—never delete production PV/PVCs or force snapshots. With delayed binding, ensure a consumer Pod exists before concluding backup failure.

### Scenario B: Restore Completes Yet File Hash Mismatches

**Observation:** Source/backup file and target file both exist, yet SHA-256 differs.

**Possible causes:** source modified mid-copy; truncated backup transfer; wrong file/recovery point; encoding/line endings altered in transit; restored to wrong Pod/PVC.

**Evidence:** timestamps, pre/post-copy source hashes, backup hash, Pod/PVC UIDs, file sizes, and sample contents.

**Action:** block traffic cutover, capture a safe new checkpoint, re-copy into an isolated environment, and reconcile. Never hand-edit data to "make checksums match."

### Scenario C: File Matches Yet Application Not Ready

**Observation:** `sha256sum` matches, Pod Running, yet readiness fails and Service lacks Ready endpoints.

**Possible causes:** mismatched image, altered config format, wrong HTTP port/health path, file permissions, missing Secret, CNI/network policy, or unready dependency.

**Evidence:** `describe pod`, readiness probe Events, logs, ConfigMap hash, file modes, Service/EndpointSlice.

**Action:** align config/dependencies with source of truth—never disable readiness just to claim "restore succeeded."

### Scenario D: DB Restored Yet Schema/Roles Incompatible

**Observation:** Data exists, yet app throws SQL table/extension/permission errors.

**Possible causes:** app version mismatches backed-up schema; missing global roles/grants/extensions; incomplete DB restore step; missing or misordered migrations.

**Evidence:** schema migration history, DB roles/extensions, restored tables, app startup logs, sample sandbox queries.

**Action:** deploy the app version matching the recovery point or run planned safe migrations; include globals/IaC/roles in backups. Never hot-patch production DBs before verifying the recovery point.

### Scenario E: ConfigMap Restored Yet Old Secrets Fail

**Observation:** Pods fail connecting to DB/Redis after restoring into another cluster/region despite matching Deployment and ConfigMap.

**Possible causes:** Secrets excluded from backup per policy, inaccessible KMS key, different workload identity/IAM, changed CA/certificates, or rotated credentials.

**Evidence:** Pod Events like `CreateContainerConfigError`, secret references, credential lifecycles, audit logs, redacted IAM/KMS errors.

**Action:** restore/rotate credentials via an approved secret manager, update references and permissions, and re-test connectivity. Never put plaintext private keys in repos or grant broad admin access to bypass.

### Scenario F: Backup Tool Reports Success Yet No PV Bytes Exist

**Observation:** Velero or similar tool reports Completed and restores Deployment/PVC objects, yet Pods find empty files or mismatched data.

**Possible causes:** backup captured API resources without CSI snapshots/FSB enabled, unsupported storage provider, skipped volumes, or snapshot data not transferred to target environment.

**Evidence:** Backup details/logs, volume backup objects/artifacts, backup location, PV/CSI mapping, restore logs.

**Action:** configure proper volume protection and re-run restore tests in a sandbox. Never equate "API metadata backed up" with "application data backed up."

### Scenario G: Two PVCs Point to Same Volume or Old Writer Still Active

**Observation:** While restoring a StatefulSet, old Node turns `Unknown`, volume fails to detach, and new Pod reports `Multi-Attach` or split-brain writes appear.

**Possible causes:** old process still running, unresolved storage attach state, or force deletion bypassed confirmation.

**Evidence:** Node/PVC/PV/VolumeAttachment, storage backend state, Pod deletion timestamps, fencing/quorum, and app logs.

**Action:** **halt writes**, protect data, and follow stateful fencing/restore runbooks. Never force-detach, delete `VolumeAttachment`, or format filesystems to clear errors.

### Scenario H: GitOps Continuously Reverts Restore Edits

**Observation:** Direct ConfigMap edits fixed app reads until Argo CD/Flux overwrote them, or the next Helm upgrade restored old values.

**Possible causes:** live edits diverged from source of truth; pipeline/reconcile/prune policies govern the resources.

**Evidence:** Application/Kustomization/HelmRelease status, Git revision, drift/diff, and ownership annotations/labels.

**Action:** update configuration in the authoritative source and roll forward through approved pipelines. Never disable GitOps arbitrarily or fight controllers with repeated `kubectl edit`.

### Scenario I: Snapshot `readyToUse=true` Yet DB Restore Fails

**Observation:** VolumeSnapshot `readyToUse=true`; target Pod mounts it, yet DB requires WAL recovery, reports inconsistent tables, or fails checksums.

**Possible causes:** crash-consistent block snapshots taken while workload wrote across multiple volumes or lacked WAL logs needed for transactional recovery.

**Evidence:** snapshot timestamps, DB WAL/redo logs, DB consistency checks, multi-volume backups, post-restore sample data.

**Action:** use database-aware backups, checkpoints, coordinated snapshots, or PITR; test in isolated environments. Never claim RPO/RTO compliance solely from snapshot status.

## 14. RTO/RPO, Security, Automation, and Evidence Recording

### 14.1. Measuring Real RTO Through Verifiable Milestones

```text
T0 = restore procedure begins / decision to recover made
T1 = platform/namespace/CSI/Secrets ready
T2 = data restored and checksum/DB consistency verified
T3 = application Ready and Service has endpoints
T4 = representative client business smoke test passes
Measured RTO = T4 - T0
```

**Never** report `T2 - T0` as full service RTO when data is restored yet the app cannot serve. Real RTO may also include approval/cutover time, DNS TTLs, cache warming, replication catch-up, or syncing external systems per real SLOs.

### 14.2. RPO Must Account for Changes Lost After Checkpoint

If a recovery point was taken at `09:00` and an incident occurs at `09:45`, restoring `09:00` data loses up to 45 minutes of changes **unless WAL/replication/logs or replay sources exist**. For payment or queue systems, check:

- Which transactions committed before vs. after the checkpoint.
- Events/messages published/acked yet missing from restored state.
- Whether idempotency keys and outboxes restored consistently with business state.
- Whether external reconciliation is required to avoid duplicate payments/emails or dropped tasks.
- Whether PITR to a specific timestamp is possible or tighter RPO solutions are required.

RPO is not simply the CronJob backup period; measure the **actual latest recoverable data point** and post-restore business discrepancy.

### 14.3. Protecting Backup Repositories

- Encrypt backup data, keys, and credentials; separate permissions between backup creators and production restore operators.
- Use immutable/retention-locked backup storage where required by policy to reduce ransomware deletion/encryption risks.
- Never rely solely on PVCs in the same cluster or snapshots in the same zone if resilience against zone/cluster loss is required.
- Periodically audit backup artifacts, retention windows, decryption, and KMS/secret store health.
- Audit who read/restored backups, into which environment, and under what data classification.
- When restoring real data into sandboxes, isolate egress, email/webhooks/payments so restored apps cannot emit **real external side effects**.

Restoring a real database into staging can expose PII and production secrets; enforce masking, RBAC, and network isolation. This lab uses dummy data to avoid those risks.

### 14.4. Automation Should Separate Backup Success from Restore Verification

A mature operational pipeline needs two independent signals:

1. **Backup job succeeded:** schedule, artifacts, sizes, errors/warnings, encryption, and retention.
2. **Restore test passed:** new environment provisioned, data/config accurate, app Ready, smoke tests passing, and duration within threshold.

Without recent restore verification, never mark a system "DR validated" even if every backup job is green. Schedule restore drills commensurate with service criticality and schema/provider/CSI/CRD changes.

### 14.5. Lab Report Template

```text
LAB NAME: Backing Up, Test-Restoring, and Reconciling Data and Configuration
CLUSTER CONTEXT: <context>
SOURCE NS: backup-lab-src
RESTORE NS: backup-lab-dr
CONFIG SOURCE: app.yaml
CONFIG REVISION / SHA-256: <value>
IMAGE / APP VERSION: <value>
STORAGE CLASS / BACKEND: <value>
RECOVERY POINT TIME (UTC): <time>
SOURCE PVC UID / PV: <uid>/<pv>
RESTORE PVC UID / PV: <uid>/<pv>
DATA SHA-256 SOURCE: <hash>
DATA SHA-256 BACKUP: <hash>
DATA SHA-256 RESTORED: <hash>
CONFIG HASH SOURCE / RESTORED: <hash>/<hash>
DATA ROW COUNT: 2 / 2
POD READY / DEPLOYMENT AVAILABLE: PASS | FAIL
SERVICE HTTP SMOKE TEST: PASS | FAIL
ISOLATION (different PVC/backing volume): PASS | FAIL
CORRUPTION DETECTION AND REPAIR: PASS | FAIL
RTO MEASURED: <duration>
RPO EVALUATION: <result and limitation>
WARNINGS / BLOCKERS: <none or details>
NOT TESTED: <cross-cluster, real DB, CSI snapshot, actual secrets, etc.>
OWNER / APPROVER: <person or team>
FINAL: PASS | FAIL | INCOMPLETE
```

Mark **PASS** only when every criterion **within the stated lab scope** succeeds. Never stretch a single-cluster file-level lab result into "production multi-region DR with zero RPO verified."

## 15. Cleaning Up Without Accidentally Deleting Needed Data

Before cleaning up, save reports and backup artifacts per policy; if keeping the lab for further analysis, do not delete. Because manifests create PVCs whose StorageClass may enforce reclaim policy `Delete`, **deleting Namespaces/PVCs can erase backend volumes**. Clean up the two lab namespaces only after confirming no real workload data exists.

### 15.1. Cleanup Preflight

```bash
kubectl config current-context
kubectl -n backup-lab-src get deployments,pods,pvc,services,configmaps
kubectl -n backup-lab-dr get deployments,pods,pvc,services,configmaps

kubectl -n backup-lab-src get pvc lab-data \
  -o jsonpath='{.metadata.uid}{" "}{.spec.volumeName}{"\n"}'

kubectl -n backup-lab-dr get pvc lab-data \
  -o jsonpath='{.metadata.uid}{" "}{.spec.volumeName}{"\n"}'
```

If VolumeSnapshots, backup tool objects, external DNS/IAM, or cluster-scoped lab resources exist, maintain a separate list and cleanup rules; **never** assume deleting a Namespace removes external resources or backend snapshots.

### 15.2. Conditional Cleanup

The commands below **delete all namespaced resources in both lab namespaces**, including PVCs and potentially backend volumes. Run only after verifying both namespaces were created exclusively for this lab and hold no important data:

```bash
# DESTRUCTIVE: run only after verifying names/context
# and saving any reports/artifacts to keep.
kubectl delete namespace backup-lab-dr
kubectl delete namespace backup-lab-src
```

Never put this cleanup blindly into automated CI on shared clusters without guardrails and approvals. If a namespace sticks in `Terminating` with finalizers/PVCs, investigate owner/CSI/backend—never strip finalizers or force-delete just to "make it clean."

## 16. Summary and Self-Check Questions

### 16.1. Things Never to Forget

| Claim | Reality to verify |
| --- | --- |
| "I backed up the Deployment." | You have the manifest, not necessarily PVC/DB data |
| "PVC is Bound in the restore environment." | A volume is logically attached, not guaranteed to hold the right bytes |
| "Snapshot `readyToUse=true`." | Snapshot was created, yet mount/restore and data checks are still needed |
| "Helm/GitOps shows Synced." | Desired state matches, not proof app/business state works |
| "Pod Ready and Service has ClusterIP." | Live requests must still be tested along the real path |
| "Backup and source files have identical size." | Checksums and semantic validation are still needed |
| "I restored into another namespace." | Good for a lab, yet proves nothing about cluster/zone/region loss |
| "Hourly backups guarantee a 1-hour RPO." | Must account for artifact completion, logs/replication, and actual restorable points |
| "etcd backup protects databases and cloud LBs." | etcd does not replace storage backend or external infra backups |
| "With restored files, Secrets/CA/IAM don't matter." | Apps may fail to start or decrypt/read data without them |
| "Matching checksums mean business data is valid." | Schema, transactions, row counts/quorum, and smoke tests still apply |
| "Deleting a lab namespace hurts nothing." | PVC reclaim policies can destroy volumes; verify exact scope first |

### 16.2. Self-Check Questions

1. Distinguish backing up **ConfigMap/Deployment manifests** from backing up **PVC bytes**. Why are both required?
2. Which fields in `kubectl get deployment -o yaml` should not be applied verbatim when restoring to another cluster?
3. In this lab, why is the target Pod `Running` yet `Ready=False` prior to copying `orders.csv`? Is that a bug?
4. Why are `ReadWriteOnce` and identical PVC names in two namespaces **insufficient** to prove backend volumes are distinct?
5. What do matching SHA-256 hashes across source, backup, and restore prove? What additional checks apply to databases?
6. Under a `WaitForFirstConsumer` StorageClass, how can gating on "PVC Bound before Pod creation" cause a deadlock?
7. With CSI VolumeSnapshots, is `readyToUse=true` equivalent to an application-consistent backup or multi-region DR? Why?
8. A Kubernetes backup tool reports "Completed," yet restored Pods see empty volumes. Which components do you inspect?
9. Why must RTO be measured until business smoke tests succeed rather than when the restore job finishes?
10. For PostgreSQL, what configurations/roles/extensions or WAL/PITR settings must accompany logical backups depending on goals?
11. Why must restoring a production database into staging isolate egress to prevent real payments or emails?
12. If sessions/tokens/Secrets are incompatible after restore, what symptoms appear even when data files match?
13. When a user hot-edits a ConfigMap in the restore namespace and GitOps keeps reverting it, at which layer should the fix be made?
14. Why is deleting `VolumeAttachment`/finalizers or force-deleting StatefulSet Pods a dangerous "quick fix" for restore errors?
15. Which items must be marked **not tested** if you only ran a file-level same-cluster lab without CSI snapshots, real DBs, or cross-region restore?
16. Draft a recovery point record containing manifest revision, timestamp, image, PVC ID, data hash, encryption context, and owner so someone else could repeat the drill.

**Target takeaway:** learners must never equate having a backup file with having recoverability. A proper workflow protects **versioned configuration, consistent data, Secrets/keys, and external dependencies**; restores into an isolated environment; verifies via checksums and business checks; waits on exact controller/CSI conditions; and measures real RPO/RTO. Kubernetes can rebuild Pods from desired state, yet **only a verified test restore proving accurate data and configuration earns trust in a service's recovery plan**.
