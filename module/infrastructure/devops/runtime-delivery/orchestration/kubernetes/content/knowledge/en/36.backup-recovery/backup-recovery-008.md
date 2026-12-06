# Rebuilding Infrastructure, Restoring Workloads, and Verifying Applications in Order

> **Chapter:** Backup and Recovery
>
> **Module scope:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Practice deploying, updating, monitoring, and troubleshooting workloads on clusters under desired-state principles and safe operations.

## 1. Why Must Recovery Follow an Order?

After a severe outage, having YAML copies or an etcd backup **does not automatically mean the service can be recovered**. Workloads need a running cluster, schedulers need nodes with resources, Pods need CNI and DNS, stateful applications need consistent data, and user traffic needs working Services, ingress/gateways, certificates, and network paths.

Restoring a Deployment before StorageClass/CSI is available can leave Pods stuck in `Pending` because PVCs cannot bind. Sending traffic before restoring the database can let Pods show `Ready` while business APIs return errors. Letting GitOps, HPA, or controllers reconcile automatically while restoring an old snapshot can alter state unexpectedly.

After this lesson, learners can:

1. Design a DR (disaster recovery) runbook driven by **technical dependencies** from infrastructure, control plane, platform, and data through workloads and user access.
2. Distinguish IaC infrastructure rebuilds, Kubernetes resource recovery from manifests/backups, etcd state recovery, and application/PVC data recovery.
3. Define RPO, RTO, recovery points, service priority order, and mechanisms preventing old systems from writing competing data.
4. Organize verification gates after each stage: API, Nodes/CNI/CSI, permissions, data, readiness, live requests, and business data.
5. Drill recovering a stateless workload in a dedicated namespace, observe errors when applying out of order, and record completion evidence.

**Practice scope:** Drill strictly on clusters designated for testing. Examples altering whole-cluster recovery, etcd, or underlying storage are **conceptual runbooks**, not commands to apply directly to production. Full control plane recovery, stateful data, and public routing require tailored plans for specific Kubernetes/CNI/CSI versions, providers, and applications.

## 2. Identify *What* Needs Recovery Before Choosing Tools

### 2.1. Distinct State Layers

| Layer to Protect | Examples | Rebuild / Recovery Source | What This Copy Does Not Guarantee |
|---|---|---|---|
| Infrastructure outside Kubernetes | VPC/subnets, firewalls, IAM, DNS, load balancers, node pools, KMS | Terraform/OpenTofu or equivalent IaC, provider config backups | Does not hold database data or PVC state |
| Control plane and cluster metadata | API resources, RBAC, ConfigMaps, Secrets, CRDs, controller state | etcd backups if self-managed; suitable Kubernetes backup tools for managed/self-managed | Usually **contains no data inside volumes/PVs** |
| Workload desired state | Namespaces, Deployments, Services, HPA, policies, Helm releases | GitOps repos, versioned manifests, Helm charts/values, release artifacts | Does not contain runtime Secrets or app data managed outside Git |
| Stateful data | Databases, object stores, PVCs, message brokers, persistent indexes | App-consistent backups, volume/CSI snapshots, PITR, managed service backups | Does not automatically guarantee schema/version compatibility with app |
| Keys and identities | Secrets, certificates, KMS keys, external-secrets, workload identity | Secret managers, PKI, KMS, and reissue/rotation procedures | Restores can be useless if decryption keys or IAM are lost |
| Platform services | CNI, CoreDNS, CSI, ingress controller, cert-manager, metrics, GitOps | Version-matched manifests/operators/Helm/IaC | Does not replace external end-to-end testing |

**Important note on etcd:** etcd snapshots capture control plane state at snapshot time, not a "full cluster backup". PVCs/PVs only hold metadata such as specs, bindings, and references; actual block/file data depends on storage backends and separate backup mechanisms. On managed Kubernetes, users may lack direct etcd access and must use official provider backup/restore features or resource/application-level backups.

### 2.2. RPO, RTO, and Recovery Points

- **Recovery Point Objective (RPO):** maximum acceptable data loss measured in time. A 15-minute RPO means backup/replication strategies must support matching recovery points, though not yet a guarantee until drilled.
- **Recovery Time Objective (RTO):** target time to restore defined functionality. RTO must cover **the full chain** from incident detection, failover decision, infrastructure initialization, to application verification and opening traffic.
- **Actual Recovery Point/Time:** measured during drills or incidents; may exceed targets due to data size, dependencies, startup speeds, and manual steps.
- **Recovery order:** order based on the dependency graph, business criticality, and controlled degradation capability. Not every Service must work before an essential service can receive traffic.

Example: System A needs a 60-minute RTO and 15-minute RPO. Daily backups fail the RPO even if cluster recovery takes 10 minutes. Conversely, having PITR close to the outage yet needing 3 hours to rebuild infrastructure still misses RTO.

### 2.3. Dependency-Driven Rules

A reference recovery flow:

```mermaid
flowchart TD
    D["Identify incident scope and recovery point"] --> I["Rebuild infra: network, IAM, nodes, base DNS"]
    I --> C["Control plane / API / etcd or managed cluster"]
    C --> P["Platform: CNI, DNS, CSI, admission, controllers"]
    P --> R["Resource prerequisites: CRDs, namespaces, RBAC, secrets, policies"]
    R --> V["Storage and data: PVCs, databases, PITR"]
    V --> W["Workloads: backends, workers, frontends"]
    W --> E["Services, ingress/gateways, certificates, external DNS"]
    E --> T["Test app and data along user paths"]
    T --> O["Open traffic controlledly and monitor"]
    T -->|Failed| F["Analyze, fix, or restore to consistent point"]
    F --> T
```

This is a **logical order**, not a strict requirement to run every step serially. Independent branches without dependencies can run in parallel (e.g., networking across zones or unrelated databases), yet each branch must pass its gate before dependent workloads run.

For a multi-tier system:

```text
Cluster/Nodes/CNI/CSI
  ├─ DNS + Service discovery
  ├─ Namespace + policies + ServiceAccount + Secrets
  ├─ Stateful databases / storage (verify data)
  │    └─ API/backend
  │         └─ Workers/consumers + frontend
  └─ Ingress / TLS / external DNS
       └─ Synthetic tests → open traffic
```

In some applications, workers/consumers **must stay paused** until databases and queues are mutually consistent; starting early lets workers consume messages and write duplicate data. Exact ordering must be designed with application owners.

## 3. Preflight Before Recovery

### 3.1. Identify the Incident Type

| Scenario | Scope to Recover | What to Avoid |
|---|---|---|
| Deployment/namespace deleted by mistake | Resources in namespace; Secrets, ConfigMaps, PVCs, and data if affected | Rebuilding whole cluster when API/platform remain healthy |
| Node pool failure with healthy control plane | Nodes/network/storage attachments, workload rescheduling | Unnecessary etcd restore |
| Cluster/control plane loss | Build new cluster or restore control plane per provider procedure; then resources and data | Two control planes writing concurrently to incompatible storage backends |
| Database/PV data loss | Restore consistent data point, schemas, permissions, related workloads | Re-applying Deployment alone and assuming data recovered |
| Zone/region loss | Rebuild network/IAM/cluster and accessible data sources in alternate region; shift traffic | Updating DNS/LB before verifying applications |
| Incident caused by new deploy/schema | Roll back app or restore compatible data after assessment | Running old app version against non-rollbackable schema |

**First decision:** Is this a recovery inside a healthy cluster, or rebuilding a new cluster? Never restore a whole control-plane snapshot just for one deleted Deployment; doing so can erase valid changes made after the snapshot.

### 3.2. Data, Security, and Ownership Checklist

Before any component writes data, the recovery commander must confirm:

1. **Timestamps:** when the incident began, chosen recovery point, whether backups completed/passed integrity checks; logs carry explicit timezones.
2. **Backup sources:** off-cluster/off-site copies reachable with checksums/inventories, compatible formats and versions; never trust "backup completed" status alone.
3. **Security:** encrypted copies, KMS keys/Secret managers, and access permissions available; operator accounts hold least privilege; never print Secret values into logs/reports.
4. **Prevent split-brain:** legacy systems, jobs/consumers, controllers, or apps able to write to the same data are isolated/fenced or confirmed stopped. Mandatory before allowing the new system to write.
5. **Off-cluster components:** managed databases, object storage, DNS, IAM, registries, certs, provider quotas, webhooks, and vendor endpoints still usable.
6. **Fallback paths:** stop criteria, who approves opening traffic, safe reversion steps, and preserving logs prior to intervention.

Record backup versions, Kubernetes version, API versions/CRDs, CNI/CSI versions, charts/operators, database schema, and artifact/image digests. Backups from older clusters may hold API resources or CRDs unsupported on newer Kubernetes versions.

### 3.3. Operational Checks (If the API Server Remains Reachable)

In Bash/WSL with `kubectl` configured, these **read-only** commands help confirm scope. If the incident took down the API, run them after rebuilding the control plane:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl get namespaces
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

`/readyz` may be restricted for certain API accounts/contexts in managed clusters; use official provider health status when needed. Never conclude "cluster healthy" solely because the API returns `200`: schedulers, CNI, CSI, or controllers may still be broken.

## 4. Gated Recovery Runbook

Each stage defines inputs, actions, and **exit criteria**. If a gate fails, stop recovering dependent components; save events and fix root causes before advancing. Already-healthy steps can pass faster when recovering within a living cluster.

### Gate 0 — Containment, Evidence Preservation, and Write Control

**Inputs:** incident details, SLO/RPO/RTO, prioritized service list, decision makers, and backup inventory.

- Declare incident start time and blast radius (cluster, namespace, storage, region, applications).
- Select data recovery point and align with schema, app, and queue/consumer recovery order.
- Capture logs, events, and states of reachable resources. Do not delete resources just to "clean up" before knowing dependencies.
- Prevent the old system from writing after failover. Where needed, isolate write paths at network, database, or app layers per approved runbook; verify old writers stopped before letting the new system write.
- Control automated reconciliation loops (GitOps, operators, HPA, Jobs/CronJobs) **within agreed scope and duration**. Record how to re-enable them without blindly halting essential cluster controllers.

**Gate passed:** **One** authoritative writable data source exists, backup/restore point is confirmed, and no uncontrolled automation modifies state during recovery.

### Gate 1 — Rebuild Base Infrastructure via IaC

**Inputs:** versioned IaC repositories, network/IAM/storage configs, provider quotas, pinned artifacts, and permissions.

Prioritize rebuilding components Kubernetes **depends on**: VPC/subnets, routes/firewalls, private endpoints, workload identity/IAM, key/Secret managers, node pools/machine templates, registry access, internal DNS, and connectivity to storage/backups. For managed clusters, provision the cluster/control plane via provider or IaC per workflow.

Verification checklist:

| Check | Consequence If Missing |
|---|---|
| Subnets/Pod IPs/Service CIDRs non-overlapping and sized sufficiently | Pods or Services fail to allocate addresses |
| Valid API endpoint and auth credentials | `kubectl` cannot manage the new cluster |
| Node bootstrap, image registry, DNS, and time sync | Nodes never become `Ready`, images fail to pull |
| IAM/KMS/Secret manager and backup storage permissions | Cannot read/decrypt data or Secrets |
| Region/zone and storage capacity | Volume restore fails due to incompatible zone/missing capacity |
| Cloud limits (nodes, volumes, LBs, IPs) | IaC partially creates resources then halts |

**Gate passed:** foundational infrastructure deployed per design, with verifiable connectivity and access to artifacts/backups. Simply getting a clean IaC plan is not enough; reconcile against actual cloud service states.

### Gate 2 — Usable Control Plane and Worker Nodes

For **managed Kubernetes**, use provider-supported cluster recovery or rebuild flows, then re-import kubeconfigs/identities. For **self-managed**, operate etcd/control plane recovery strictly per version-matched runbooks, ensuring quorum, certificates, API endpoints, and scheduler/controller-manager components; never merge an etcd snapshot into a live cluster without assessing conflicts against current data.

Example checks:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods
```

**Note:** the `STATUS` column of `kubectl get nodes` and the `Ready` condition in `kubectl describe node` determine whether nodes can accept workloads. The CPU/RAM/Pod columns above only reflect `allocatable`, not network quality or controller health.

```bash
NODE="worker-node-name-to-check"
kubectl describe node "$NODE"
kubectl get --raw='/readyz?verbose'
```

Also verify scheduler/controllers by scheduling a small Pod, not just node Ready status. For self-managed setups, inspect etcd health/quorum and control plane components via managed dashboards/health endpoints; omit sensitive details from incident records.

**Gate passed:** API reads/writes with proper auth, needed nodes are `Ready`, scheduler/controllers place new Pods, and resources suffice for platform steps and planned rollouts. If restoring a whole cluster from snapshot, confirm version compatibility before continuing.

### Gate 3 — Cluster Platform Components Operational

Restore platform components required by your cluster type:

- **CNI/kube-proxy or eBPF dataplane:** Pods receive IPs, Pod-to-Pod and Pod-to-Service traffic work; NetworkPolicies enforce properly.
- **CoreDNS:** resolves `*.svc.cluster.local` and required external names with sufficient replicas/upstream routes.
- **CSI/StorageClass/snapshot controller:** compatible drivers and storage classes exist before restoring PVCs/VolumeSnapshots.
- **Ingress/Gateway controller, cert-manager, external-dns:** can be installed early to prepare, without switching production traffic yet.
- **Metrics, auditing, and observability:** enough visibility to spot errors and recovery timings; avoid making them hard gates if non-essential for core business.
- **Admission webhooks/operators/cert-manager/CRDs:** install and verify in dependency order, avoiding webhooks rejecting resources before webhook backends run.

Reference read commands once the API stabilizes:

```bash
kubectl -n kube-system get pods -o wide
kubectl get storageclass
kubectl get apiservices
kubectl get crds
```

These commands show existing resources, **not proof that all functions work**. Probe DNS, launch a small Pod, test Service-to-Service calls, and test volume provisioning in a sandbox where appropriate. When default-deny NetworkPolicies exist, tests must align with real policies.

**Gate passed:** normal Pods run, DNS and Service networking work, storage/snapshots function if workloads need them, and admission components do not block valid recovery actions.

### Gate 4 — Restore Foundational Objects and Access Permissions

Logical order when restoring from Kubernetes manifests/backups:

1. **CRDs and corresponding operators/controllers** before creating custom resources of those CRDs; verify `Established` and ready controllers.
2. **Namespaces** and labels/annotations needed for policies, admission, and service meshes.
3. **ServiceAccounts/RBAC**, ConfigMaps, Secrets or ExternalSecrets, and accessible certificate/identity configs.
4. **Quotas, LimitRanges, NetworkPolicies, PodSecurity/admission policies** per evaluated workflows. If low quotas block restore, follow an approved temporary bump plan in a sandbox rather than silently disabling protections.
5. **Service discovery / headless Services** needed for StatefulSets; Service objects can be created before Pods even without Ready endpoints.

Ordering among these can branch: Secrets for an admission webhook must exist before the webhook runs; yet egress-blocking policies might prevent a controller from reaching the secret provider. Therefore, runbooks follow real dependencies rather than alphabetical Kind order.

In clusters with GitOps/controllers, agree on **one single owner** per object. Avoid manual restores fighting GitOps reconciling a different revision concurrently. Post-recovery, resume controlled sync and check for drift.

**Gate passed:** CRDs/custom controllers ready, namespaces exist, service accounts hold required permissions, Secrets/ConfigMaps provisioned safely, and policies do not block data or subsequent workloads.

### Gate 5 — Restore Data Before Data-Writing Components

Minimum sequence for stateful workloads:

1. Confirm matching backups/snapshots and **consistency points**, especially when databases, queues, and object storage share transactions.
2. Restore backend storage or data resources via CSI/provider methods; ensure locations/zones, encryption keys, StorageClasses, access modes, and volume attachments work.
3. Restore PVCs and right identities/bindings; never reuse PVs holding unrelated data.
4. Restore databases in an **isolated environment** or under controlled DBA/engine operations; restore PITR/WAL/binlog if RPO requires it.
5. Verify schemas, migrations, non-sensitive sample records, checksums/counts, access rights, lock states, and cross-store consistency.
6. Only once data passes this gate should write-capable APIs, workers, or jobs start.

Inspection commands in the restored namespace:

```bash
NS="namespace-to-restore"
kubectl get storageclass
kubectl -n "$NS" get pvc -o wide
kubectl get pv
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

If a PVC stays Pending, run `kubectl -n "$NS" describe pvc PVC_NAME` to distinguish missing StorageClasses, CSI errors, zone/volume affinity, quotas, and binding steps. `kubectl get pvc` showing `Bound` **only confirms binding**, not that data restored accurately.

**Warning on VolumeSnapshot:** Kubernetes VolumeSnapshot/CSI is just one part of the recovery path. It requires VolumeSnapshot CRDs, snapshot controller, CSI driver, and supporting `VolumeSnapshotClass`; cross-region retention/copying depends on the backend. Block-level snapshots may only be crash-consistent, not equivalent to application-consistent DB backups. Some data engines require quiescing, checkpointing, logical backups, or PITR before and after snapshotting.

**Gate passed:** storage accessible, databases/data stores at the selected recovery point, schemas compatible, sample reads succeed, and old sources no longer write concurrently.

### Gate 6 — Restore Workloads by Dependency and Startup Order

Start according to application topology. Example:

| Wave | Workload Group | Prerequisites | Verification |
|---|---|---|---|
| 1 | Database controllers/StatefulSets and base caches | CSI/PVC, credentials, storage endpoints | Data/schema healthy; replicas/leader accurate |
| 2 | Internal backends/APIs | Database, Secrets, configs, DNS | Readiness and sample data read requests pass |
| 3 | Workers/consumers and batch jobs | DB/queue consistency, idempotency/offsets, permissions | No duplicate processing, write errors within bounds |
| 4 | Frontends/public APIs | Backends, session/auth, internal routing | Test E2E read/write via Service passes |
| 5 | HPA, autoscalers/policies, and scheduled CronJobs | Stable baseline, working metrics pipeline | Scaling does not storm requests or race with restore |

Independent services without dependencies can run in parallel after the same gate. Conversely, applying all manifests simultaneously can send Pods into `CrashLoopBackOff` while backends aren't ready. Well-built apps use bounded retries and backoff, yet runbooks must still enforce proper ordering to avoid overloading recovering dependencies.

Example per-Deployment check:

```bash
NS="namespace-to-restore"
DEPLOY="deployment-name"
kubectl -n "$NS" rollout status deployment/"$DEPLOY" --timeout=180s
kubectl -n "$NS" get pods,services -o wide
kubectl -n "$NS" get endpointslices
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

`rollout status` reports the controller met rollout criteria; it **does not prove** business APIs or data are completely right. For StatefulSets, inspect startup order, matching PVCs, and database health before scaling replicas. Do not reset consumer offsets or Job history simply for a clean slate; doing so can reprocess data or lose unfinished work.

**Gate passed:** required workloads reach target Ready replicas, internal endpoints serve, jobs/workers avoid bad or duplicate writes, and Service test requests pass.

### Gate 7 — Controlled Opening of External Access

Once internal backends and frontends pass their gates:

- Verify certificates/TLS secrets, hostnames, ingress/gateway routes, WAF/policies, load balancers, and external DNS.
- Run synthetic requests against a **test address** or canary route where possible; verify auth, sample data, timeouts, and critical API paths.
- Where traffic splitting exists, ramp up gradually while watching 5xx rates, p95/p99, database saturation, queue lag, and logs. Never change public DNS without rollback/TTL plans and change authority.
- Document the final writable data source and which endpoints receive traffic; prevent two clusters from accepting writes to unsynchronized state.

**Gate passed:** external clients meet required SLOs on critical journeys, live traffic ramps without saturating the new system, and DR mode is formally closed.

### Summary of Gates and Evidence

| Gate | Evidence to Advance | If Not Met |
|---|---|---|
| 0. Incident control | Clear recovery point, backups, and single writable source | Block writes / halt failover |
| 1. Infrastructure | Network/IAM/registry/storage reachable | Fix IaC or provider quotas |
| 2. Cluster | API, nodes, scheduler/controllers can schedule | Diagnose control plane/nodes |
| 3. Platform | Essential CNI/DNS/CSI/admission active | Fix add-ons and drivers |
| 4. Base resources | CRDs, namespaces, identities, secrets, policies right | Fix resource order/owners |
| 5. Data | Integrity, recovery point, schema, auth verified | Halt write workloads |
| 6. Workloads | Ready and internal API + data tests pass | Diagnose app/dependencies |
| 7. Access | TLS/routes/synthetic tests and canary traffic pass | Do not open full traffic |

## 5. Lab: Recovering a Stateless Workload in a Dedicated Namespace

This lab simulates losing a set of application resources and **recovering in order**: namespace → config → workload/Service → app checks. This is a Kubernetes API-level simulation; it **does not** replace etcd, PVC, or database restore drills and **cannot** measure stateful app RPO.

### 5.1. Prerequisites Before Running

Requires a sandbox cluster, `kubectl` with permissions to create namespaces/Deployments/ConfigMaps/Services, and `curl` on the client host. Examples below are for Bash/WSL. Never use a namespace holding others' resources. Verify context and nodes:

```bash
kubectl config current-context
kubectl get nodes -o wide
```

Only run create/delete commands if practicing on the current cluster is **authorized**. Create these three files in your working directory, not inside the lesson content repository.

### 5.2. Step A — Create the Namespace Foundation

Create `lab-00-namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: k8s-recovery-lab
  labels:
    purpose: recovery-lab
```

This acts as mini "infrastructure" for the lab: the namespace is prepared before objects inside it. In full-cluster DR, this corresponds to VPC/IAM, control plane, Nodes, CNI, and CSI passing Gates 1–3.

### 5.3. Step B — Store Recoverable Application Configuration

Create `lab-10-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: recovery-page
  namespace: k8s-recovery-lab
data:
  index.html: |
    <!doctype html>
    <html lang="en">
      <head><meta charset="utf-8"><title>Recovery lab</title></head>
      <body>
        <h1>Kubernetes recovery lab</h1>
        <p>release=recovery-demo-v1</p>
        <p>recovery-point=config-version-1</p>
      </body>
    </html>
```

In the lab, the marker `recovery-point=config-version-1` confirms recovered configuration. It is **not a business data backup**; database/PV data must be verified independently at Gate 5. In real systems, Secrets must never sit as plaintext in public manifests: use secret managers/KMS and dedicated permission workflows.

### 5.4. Step C — Declare Workload and Access Path

Create `lab-20-workload.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: recovery-web
  namespace: k8s-recovery-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: recovery-web
  template:
    metadata:
      labels:
        app: recovery-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
          volumeMounts:
            - name: html-content
              mountPath: /usr/share/nginx/html/index.html
              subPath: index.html
              readOnly: true
      volumes:
        - name: html-content
          configMap:
            name: recovery-page
---
apiVersion: v1
kind: Service
metadata:
  name: recovery-web
  namespace: k8s-recovery-lab
spec:
  selector:
    app: recovery-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

The Deployment runs 2 Pods, becoming ready once NGINX reads the file from the ConfigMap and serves HTTP 200. The ClusterIP Service routes traffic to Ready Pods. In production services, readiness checking only a static page does not prove backend and data health; here it fits because the lab intentionally uses a small stateless app.

### 5.5. Establish the Baseline in Order

```bash
export NS=k8s-recovery-lab
kubectl apply -f lab-00-namespace.yaml
kubectl apply -f lab-10-config.yaml
kubectl apply -f lab-20-workload.yaml
kubectl -n "$NS" rollout status deployment/recovery-web --timeout=180s
kubectl -n "$NS" get deployment,pods,service,configmap -o wide
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=recovery-web
```

Minimum baseline: `Deployment READY 2/2`, Service has Ready endpoints, and ConfigMap contains the expected markers. Open another terminal to test via the Service:

```bash
kubectl -n k8s-recovery-lab port-forward service/recovery-web 8080:80
```

In another terminal (on a host with `curl`):

```bash
curl -fsS --max-time 5 http://127.0.0.1:8080/
```

HTTP output must include both `release=recovery-demo-v1` and `recovery-point=config-version-1`. After recording the baseline, stop `port-forward` with `Ctrl+C`. Port-forwarding can bind to a specific Pod and **breaks when that Pod is deleted**; start a new session post-restore rather than treating dropped port-forwards as sole proof of Service outage.

### 5.6. Simulate Loss of Application Resources

**Run only inside the newly created `k8s-recovery-lab` namespace** after confirming only lab resources exist. Commands below delete the lab's Deployment, Service, and ConfigMap, intentionally disrupting the sample app:

```bash
kubectl -n "$NS" get deployment,pods,service,configmap
kubectl -n "$NS" delete deployment/recovery-web service/recovery-web configmap/recovery-page
kubectl -n "$NS" get deployment,pods,service,configmap
```

Wait for old Pods to leave `Terminating` (recheck with `kubectl -n "$NS" get pods -l app=recovery-web`) before restoring. The namespace remains intact. Cluster, storage, and other namespaces stay untouched. Here, basic Gates 1–4 are **already met**; only configuration, workload, and Service need restoration.

### 5.7. Restore by Dependencies, Then Verify

```bash
# Base gate: namespace exists.
kubectl get namespace "$NS"

# Config must exist before Pods mounting the ConfigMap volume.
kubectl apply -f lab-10-config.yaml
kubectl -n "$NS" get configmap recovery-page

# Recreate Deployment and Service.
kubectl apply -f lab-20-workload.yaml
kubectl -n "$NS" rollout status deployment/recovery-web --timeout=180s
kubectl -n "$NS" get deployment,pods,service -o wide
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=recovery-web
```

Restart `port-forward` in one terminal:

```bash
kubectl -n k8s-recovery-lab port-forward service/recovery-web 8080:80
```

Verify from a separate terminal:

```bash
curl -fsS --max-time 5 http://127.0.0.1:8080/
```

Mark the lab **PASS** only when Deployment returns to `2/2 Ready`, Service has endpoints, HTTP succeeds, and configuration markers match. Having `READY 2/2` with wrong HTTP/markers means "Kubernetes resource restore" has not yet met application recovery criteria.

**Optional counterexample (still in sandbox):** If you try applying `lab-20-workload.yaml` before ConfigMap `recovery-page` exists, Pods may stick in `ContainerCreating` because mounting the ConfigMap fails. Inspect `kubectl -n "$NS" describe pod POD_NAME`, then apply the ConfigMap and watch Pods start. Do not repeat deletions on other environments; the counterexample illustrates why dependency order matters.

### 5.8. Cleanup and Lab Limits

Once metrics are saved and you verify this namespace holds only drill resources:

```bash
kubectl delete namespace k8s-recovery-lab
```

If keeping the lab to repeat, stop `port-forward` and leave the namespace. For real stateful workloads, never use namespace deletion as a drill method without checking `PersistentVolume.reclaimPolicy`, storage backend delete permissions, and backup recoverability; deleting PVCs/namespaces can permanently delete data depending on StorageClass/reclaim policies.

## 6. Realistic Scenario: API, PostgreSQL, and Queue

Suppose an e-commerce app on Kubernetes has:

- PostgreSQL storing orders; full backups and WAL/PITR, separate storage volume.
- Backend API reading/writing PostgreSQL and emitting events to a message broker.
- Workers consuming events to send notifications and update processing status.
- Frontend/Ingress receiving user requests.

After losing the cluster, you **cannot** simply re-apply all component `Deployment`s and open traffic. You must align on:

1. **DB recovery point:** pick the restore timestamp, ensure backup + WAL meet RPO; compare schemas and migrations against the backend image.
2. **Queue recovery point:** identify acked vs. unacked messages and replay capability; check whether the message broker has its own backup/replication. Never assume DB and broker backups share one transactional timestamp.
3. **Write state:** stop old APIs/workers from writing to the DB before bringing the new system online.
4. **Restore DB:** set up CSI/PVC or managed database endpoint, restore data, check integrity, connection permissions, and a non-sensitive identifier sample.
5. **Start backend in test mode:** verify DB connectivity, health, reading a sample order, migrations, and transaction rollback/readonly where appropriate.
6. **Start workers after proving idempotency:** confirm deduplication or business locks, consumer group offsets, and handling of partially processed events.
7. **Enable frontend/Ingress:** run business checks within permitted scope before shifting traffic, continuing to monitor database lag, queue backlog, and error budgets.

Example recovery order:

```mermaid
flowchart LR
    A["Backup + PITR + queue offset"] --> B["Storage + DB"]
    B --> C["Verify schema, data, permissions"]
    C --> D["Backend API (public traffic still closed)"]
    D --> E["Workers + retry/idempotency"]
    E --> F["Frontend, Ingress, synthetic tests"]
    F --> G["Ramp traffic gradually"]
```

**Why does the consistency point matter?** If the DB recovers to 10:00 while the broker holds messages up to 10:05, workers may consume events referencing nonexistent orders. If the DB holds recorded events while the queue rolled back earlier, some notifications may go missing. Applications can handle this via transactional outbox/inbox, idempotency keys, controlled replay, and reconciliation jobs. Kubernetes does not solve multi-datastore consistency on its own.

For databases, a dump/snapshot without verified checksums, versions, and transaction consistency is merely a **backup candidate**. Never run overwriting restore commands on a production DB in exercises; follow DBA/operator-verified runbooks with exact recovery targets.

## 7. Verifying Recovery: Do Not Stop at `Running` or `Ready`

### 7.1. Multi-Layer Verification Matrix

| Layer | Minimum Check | Passing Sign | Limitation |
|---|---|---|---|
| Infrastructure | IAM, subnets, DNS/routes, quotas, registry, storage zone | Nodes/drivers can reach dependencies | IaC apply succeeding does not guarantee dataplane runs |
| Control plane | API ready, Nodes Ready, schedule small Pod in sandbox | Can reconcile new Pods and read Events | API `readyz` does not prove app meets SLO |
| Platform | CNI Pod IP, DNS Service, CSI PVC, admission | Pods communicate, PVCs bind/volumes mount | PVC Bound does not prove data is right |
| Security/config | RBAC, service accounts, Secrets/ExternalSecrets, TLS | App authenticates, zero leaked Secrets | Existing Secret does not prove keys/credentials remain valid |
| Data | PITR point, schema, sample record counts/checksums, write rights | Data matches recovery point, consistency holds | Cannot be inferred from Pod Ready |
| Workloads | Deployment/StatefulSet, restarts/Ready, EndpointSlices | Replicas have serving endpoints, logs show no major errors | Does not reflect every API path |
| Application | Login, test reads/writes, background jobs, dependencies | Core user journeys and SLAs/SLOs pass | One 200 request does not represent all traffic |
| Public traffic | DNS, certs, LB, auth, synthetic canary, latency/5xx | Controlled traffic ramp-up | DNS cache/TTL and regional traffic may lag |

Useful read-only checks once the cluster returns:

```bash
NS="restored-namespace"
kubectl -n "$NS" get deployments,statefulsets,daemonsets -o wide
kubectl -n "$NS" get pods,services,endpointslices -o wide
kubectl -n "$NS" get pvc -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
kubectl -n "$NS" get hpa,pdb
```

Use `kubectl rollout status` per workload with explicit timeouts; for API checks, use authorized test endpoints and accounts without logging tokens or PII records.

### 7.2. Functional Verification by Confidence Level

Distinguish three tiers:

1. **Infrastructure recovered:** control plane, workers, DNS/CNI/CSI capable of running resources.
2. **Workload recovered:** replicas/StatefulSets/Services reach operational state, yet business behavior is unverified.
3. **Application recovered:** critical user flows and data verified, latency/error rates meet committed thresholds, app serves controlled traffic.

Use a **representative minimal test suite**: login, read one object from the database at the recovery point, perform an idempotent test transaction in a test tenant, verify async jobs, and watch queue lag. If the app disallows test writes, verify read paths and safe business flows while documenting evidence boundaries.

**DR completion gates** must be set prior to execution: e.g., "synthetic journeys A and B pass continuously for 10 minutes, 5xx below SLO threshold, database checksums and transaction counts match", rather than slogans like "all Pods green".

### 7.3. Measuring Actual RTO/RPO

Record unified timestamps (UTC or timezone with offset) for each gate and traffic resumption:

```text
Actual_RTO = timestamp_service_meets_recovery_criteria
             − timestamp_incident_started

Actual_RPO = timestamp_incident_started
             − timestamp_latest_recovered_commit
```

RPO is typically reported as the **age** of the recovery point relative to incident start, not how long the restore command took to run. If data up to 10:05 is preserved when an incident hits at 10:20, the recovery point lag is 15 minutes. Actual RPO should be confirmed via transactions/WAL/LSN or equivalent data sources, not solely by reading backup filenames.

Illustrative RTO budget:

| Phase | Planned (minutes) |
|---|---:|
| Detection, recovery point decision, and old-system isolation | 10 |
| Rebuild infra, API, workers, minimal add-ons | 20 |
| Data recovery and consistency verification | 25 |
| Workload startup, internal testing | 10 |
| Canary, external verification, and opening traffic | 5 |
| **Total** | **70** |

With a 60-minute RTO target, this sequential 70-minute plan **already misses on paper**. Shave duration via pre-provisioned standbys, automation, or controlled parallel independent branches; never skip data verification just to shrink numbers on reports.

## 8. Common Failures During Restore

| Symptom | Root Cause Check | Controlled Remediation |
|---|---|---|
| `kubectl` cannot reach API | Context, DNS endpoint, firewall, certs, managed control plane | Verify Gates 1–2 infra/API first |
| Node `NotReady` or Pod `Pending` | Kubelet/CNI, node conditions, taints, allocatable, image pulls | Fix platform and capacity before apps |
| `no matches for kind` applying manifest | Missing CRD/API version, uninstalled operator | Install supported CRD/version, verify `Established`, then restore CRs |
| `admission webhook` timeout | Webhook service lacks endpoints, wrong cert/network | Restore webhook dependencies; avoid disabling policies arbitrarily |
| Pod `CreateContainerConfigError` | Missing Secret/ConfigMap/env key | Restore configs and access rights in right order |
| Pod `CrashLoopBackOff` | DB/DNS/Secret not ready, incompatible schema | Check logs/events, verify dependencies and image versions |
| PVC `Pending`/volume attach failure | StorageClass/CSI, quotas, PV zone, access mode | Recover CSI/backend, align topology and claims |
| Recent data/records "vanish" | Older recovery point than expected, missing PITR | Halt writes, review backups and RPO; never mix datasets arbitrarily |
| Queue duplicates or drops messages | DB and broker at skewed recovery points, wrong consumer offsets | Reconcile via app logic, idempotency, and business review |
| Service has Ready Pods yet client gets 5xx | Missing right endpoints, broken dependencies, wrong ingress/TLS/routes | Inspect both EndpointSlices and HTTP paths |
| Restored state reverts unexpectedly | GitOps/operators/HPA reconcile different version or source of truth | Align owners, sync policy, and re-enablement timing |
| Client DNS still hits old cluster | TTL/caching or incomplete record cutover | Monitor traffic on both sides, confirm fencing and cutover |

**Troubleshooting sequence:** Keep the system safe, gather time-ordered Events/logs, find the earliest failing gate, fix at that layer, then re-verify. Avoid repeatedly deleting/recreating all resources; many stateful objects carry data/bindings that `kubectl apply` cannot trivially fix.

## 9. Drill and Handover Record Template

Complete the table for each drill/incident. Records must allow someone who did not run commands to know **how far the service has recovered**.

| Field | Value to Record |
|---|---|
| Incident/drill, detection time, lead owner | ... |
| Cluster/context, region/zone, affected namespaces and workloads | ... |
| RPO/RTO targets, failure scenario, user impact | ... |
| Backup sources, versions, recovery points, checksum/verify | ... |
| How old system was isolated, single writable source | ... |
| IaC/cluster version, CNI/CSI, GitOps/image/CRD versions | ... |
| Gates 0–7: start/end times, outcomes, evidence | ... |
| Data consistency: schema, counts, PITR, queues/offsets | ... |
| Synthetic tests and SLOs before/after cutover | ... |
| Measured RPO/RTO, variance vs. targets | ... |
| Conclusion PASS / FAIL / INCONCLUSIVE and action items | ... |
| Traffic-open approver, DR closure time, dashboard links | ... |

Mark **INCONCLUSIVE** if valid backup sources were absent, final data timestamps are missing, only `kubectl get pods` was checked, synthetic tests skipped user paths, or test data failed to prove consistency.

### Self-Check Questions

1. Why can you hold an etcd copy yet still fail to recover data inside PVCs?
2. During cluster loss, why must CNI/CSI and CRDs/operators usually be restored before dependent workloads?
3. A Deployment has full `Ready` replicas post-restore, yet the order-read API returns `500`. What does this tell you about recovery gates?
4. When PostgreSQL recovers to 10:00 and the message broker holds data up to 10:05, what risk arises if workers start immediately?
5. GitOps syncs new manifests while operators restore old manifests. How must ownership and reconciliation re-enablement be defined?
6. Why should external DNS not change before verifying TLS, backends, data, and synthetic journeys?
7. A team has a 15-minute RPO target with 24-hour backups, and a 60-minute RTO target with a 70-minute recovery estimate. Which parts miss and require adjustment?
8. In the lab, why check the `recovery-point=config-version-1` marker via HTTP instead of merely checking `Deployment READY 2/2`?

**Expected takeaway:** Learners understand Kubernetes recovery is a process of **rebuilding the orchestration foundation, restoring accurate data, and verifying functionality by dependency**, gated strictly before opening traffic. Success is proven by RPO/RTO, data integrity, access permissions, and user journeys, while minimizing split-brain, data loss, or duplicate writes during DR.
