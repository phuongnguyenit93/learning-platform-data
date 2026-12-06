# Reconciling Usage, Ownership, Resource Lifecycles, and Cost Allocation

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners study how Kubernetes orchestrates Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling; and learn to deploy, update, monitor, and troubleshoot workloads using **desired state** while operating clusters safely.

In the **Isolation and Quotas** chapter, we move from “how much CPU and memory may each Pod use?” to the questions essential for multi-team operations:

- **Who is accountable** for a Deployment, Service, PVC, Job, namespace, and its associated spend?
- How much capacity did a workload **request**, **actually consume**, **reserve on nodes**, and **get billed for by the cloud**?
- Can Kubernetes data, telemetry, and cloud invoices actually **reconcile**?
- When a Pod or namespace is deleted, which storage volumes, snapshots, load balancers, IP addresses, node capacity, or cloud resources **may keep accruing charges**?
- Who should be allocated the cost of shared nodes, DNS, ingress, CNI, monitoring, and idle capacity so decisions remain **explainable and auditable**?

After this lesson, you will be able to:

1. Distinguish **resource requests**, **limits**, **usage**, **node allocatable/capacity**, **quotas**, and **actual billed charges**.
2. Design a minimal metadata schema for **owner, team, environment, cost center, application, and lifecycle/expiry**; explain why current labels alone cannot reconstruct ownership of deleted Pods.
3. Track lifecycles across Deployments/ReplicaSets/Pods/Jobs/CronJobs, LoadBalancer Services, PVCs/PVs, snapshots, and leftover cloud assets.
4. Build a reconciliation pipeline connecting Kubernetes API snapshots, metrics/time series, node inventories, cloud billing exports, and external resource inventories.
5. Calculate **CPU core-hours, memory GiB-hours, shared overhead, and idle/unallocated cost**, producing a cost-allocation table whose total matches the selected cost pool.
6. Distinguish **showback** (visibility of cost by team) from **chargeback** (financial billing accountability), and recognize when evidence is insufficient for chargeback.
7. Handle namespace owner transfers, Pod recreations, HPA/VPA request changes, node autoscaling, Spot/preemptible nodes, shared infrastructure, and missing metrics.
8. Use **read-only** `kubectl` commands to inventory ownership, requests/limits, quotas, and Pod/node/PVC lifecycles; practice allocations on **hypothetical figures** without needing billing access or workload edits.
9. Build checklists for cost, security, lifecycle, and safe orphan-resource remediation prior to rolling out or decommissioning a service.

> **Scope and warnings:** This lesson covers operational/FinOps concepts for Kubernetes; it is **not an AWS, GCP, or Azure price list or an official quoting tool**. All dollar amounts are **hypothetical for hand calculation**. Never delete real nodes, PVCs, PVs, snapshots, LoadBalancers, namespaces, buckets, or cloud resources just to save money without verified ownership, backup/retention review, and approval. Attaching an `expiry` label **does not automatically delete** Kubernetes resources.

## 1. Why Can Kubernetes Be “Running Properly” Yet Incur Hard-to-Explain Costs?

Kubernetes manages **desired state**: a Deployment with `replicas: 4` reconciles four Pods; HPA adjusts replicas; the scheduler places Pods on nodes; storage controllers provision PVs; Services can request cloud load balancers.

Yet Kubernetes **does not natively answer**:

```text
How much did product unit A cost on our shared cluster this month?
Of that total:
  how much was compute for workload A?
  how much was PVCs/volumes?
  how much was LoadBalancers and public IPs?
  how much was network egress / cross-zone traffic?
  how much was monitoring, ingress, and idle node capacity?
  which items still lack an identified owner?
```

A Pod can be deleted while PVC or cloud disk charges keep running. A `LoadBalancer` Service provisions cloud infrastructure outside the Pod object. An empty namespace can still leave behind `Retain` PVs, snapshots, or manually provisioned external resources.

### 1.1. A Multi-Team Example

```text
Production cluster
├── namespace orders-prod
│   ├── Deployment api (4 Pods)
│   ├── CronJob export
│   ├── Service LoadBalancer
│   └── PVC reports
├── namespace payments-prod
│   ├── StatefulSet ledger
│   ├── PVC data-ledger-0
│   └── Job reconciliation
├── namespace observability
│   ├── Prometheus/collector
│   └── log pipeline
└── nodes / network / disks / load balancers
    └── Shared and unallocated capacity
```

A report summing only `requests.cpu` in `orders-prod` cannot tell the **full cost of Orders**: shared observability, networking, storage, idle node capacity, and resources invisible in Pod specs all matter.

### 1.2. Four Questions Requiring Separate Data

| Question | Primary Data | Reasonable Output |
| --- | --- | --- |
| **Who owns it?** | Namespace/app labels, `ownerReferences`, service catalog, IAM/ownership records | Owner/team/cost center and confidence level |
| **How much was reserved?** | Pod requests, node allocatable, quotas | Requested CPU core-hours, memory GiB-hours |
| **How much was actually used?** | Time-series CPU/memory/network/disk metrics | Usage, saturation, over/under-provisioning |
| **How much was billed?** | Cloud billing export, pricing/discounts, resource inventory | Actual or estimated spend with source and status |

**Never use one metric to answer all four questions.** HPA uses CPU utilization to scale; quotas use requests for admission budgets; clouds bill nodes per contract/billing rules; accountability comes from metadata and organizational governance.

## 2. Data Dictionary: Request, Limit, Usage, Quota, Capacity, and Cost

### 2.1. Resource Request

In a Pod:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
```

This is **declared demand** for scheduling and related mechanisms. CPU `250m = 0.25 CPU core`; `256Mi = 0.25Gi` in binary units.

If a Pod has two containers each requesting `250m CPU` and `256Mi memory`, the sum for both app containers is typically:

```text
CPU = 250m + 250m = 500m = 0.5 core
Memory = 256Mi + 256Mi = 512Mi = 0.5Gi
```

With init containers, native sidecars, and Pod overhead, **effective Pod resources** are not always a simple sum across all containers. Official reporting must follow your running Kubernetes version's semantics.

### 2.2. Resource Limit

```yaml
resources:
  limits:
    cpu: "500m"
    memory: "512Mi"
```

Limits define runtime caps:

- Exceeding CPU limits normally causes **throttling** within a cgroups quota period.
- Exceeding memory limits can trigger an **OOM kill**.
- A limit is **not** guaranteed CPU/memory consumption.
- A limit is **not** a cloud bill unit automatically multiplied by a price.

For example, a container with a 500m CPU limit using 30m most of the time did not consume 500m continuously.

### 2.3. Resource Usage

Usage comes from runtime observation:

- **CPU usage** is typically derived from cumulative CPU-seconds counters converted into rates over time.
- **Memory usage/working set** is a point-in-time/time-series measurement whose exact definition varies across metrics.
- Network bytes, disk I/O, GPU utilization, and ephemeral storage require their own metrics/collectors.

`kubectl top` shows **current/recent samples** if Metrics Server is installed; it is **not** a complete historical ledger or a pricing source.

### 2.4. Node Capacity vs. Allocatable

`capacity` is the raw hardware/node capacity reported. `allocatable` is the slice Kubernetes permits for Pods after configured system/kube reservations, which may be less than total capacity.

Example:

```text
Node capacity.cpu     = 8
Node allocatable.cpu  = 7.5
Node capacity.memory  = 32Gi
Node allocatable.memory = 29Gi
```

If the cloud bills **the whole VM/node**, infrastructure spend does not vanish just because some CPU/memory is system-reserved or Pods use little CPU.

### 2.5. ResourceQuota and LimitRange

`LimitRange` governs min/max/default/ratio per **Container/Pod/PVC** in a namespace. `ResourceQuota` caps **namespace totals** such as `requests.cpu`, `limits.memory`, `pods`, `persistentvolumeclaims`, and `requests.storage`.

Example:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: orders-budget
  namespace: orders-prod
spec:
  hard:
    requests.cpu: "8"
    requests.memory: "16Gi"
    pods: "40"
    persistentvolumeclaims: "10"
    requests.storage: "100Gi"
```

This YAML is illustrative—**do not apply to production**. Quotas gate resource volumes at admission; **they do not calculate money**, mirror invoices, or cap cloud bills from egress, load balancers, snapshots, or managed services.

### 2.6. How Cloud Billing Works

Clouds usually bill by contract/service units:

- VM/node uptime or instance billing models, discounts/commitments.
- Managed control-plane fees where applicable.
- Provisioned/consumed block/object/file storage plus IOPS/throughput per service.
- Load balancers, IPs, traffic processing, data transfer, egress, and cross-zone traffic.
- NAT gateways, private endpoints, DNS, monitoring, logging, and backups.
- GPU accelerators, dedicated hardware, managed services, and support/taxes/fees where applicable.

**Kubernetes resource requests do not appear directly as CPU-core-hours on most cloud bills.** Many clusters run on node/VM billing: charges accrue for the node **even when no Pod uses 100% of its capacity**.

### 2.7. List Price, Effective Cost, and Allocated Cost

| Term | Meaning | Avoid Confusing With |
| --- | --- | --- |
| **List price** | Public / standard catalog price | Unlikely to match actual net spend |
| **Effective cost** | Cost after discounts/credits/commitments per accounting policy | May need commitment-fee amortization |
| **Allocated cost** | Slice of a cost pool assigned to a workload/owner by rule | An allocation model, not always a raw invoice line item |
| **Idle/unallocated** | Node/cost-pool spend unassigned to workloads or unused | Does not vanish from the bill |
| **Shared cost** | Ingress/monitoring/platform spend used by multiple teams | Needs transparent split rules |
| **Unit cost** | Cost per request, transaction, or business unit | Needs trustworthy business metrics |

A polished dashboard cannot replace a clear **accounting definition** of what was included, excluded, or allocated.

## 3. Ownership Must Be Established Before the Bill Arrives

### 3.1. Standard Workload Labels

Kubernetes recommends `app.kubernetes.io/*` labels to describe applications:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: order-api
    app.kubernetes.io/instance: order-api-prod
    app.kubernetes.io/component: api
    app.kubernetes.io/part-of: order-platform
    app.kubernetes.io/managed-by: gitops
```

These labels describe **workload lineage** yet often omit **cost center, responsible team/contact, or lifespan**. Organizations can add custom keys:

```yaml
metadata:
  labels:
    finops.example.invalid/team: orders
    finops.example.invalid/environment: prod
    finops.example.invalid/cost-center: cc-orders
    finops.example.invalid/service: order-api
  annotations:
    finops.example.invalid/owner-ref: "service-catalog:order-platform"
    finops.example.invalid/lifecycle: "long-lived"
```

`finops.example.invalid/*` is an **illustrative label prefix**, not a mandatory Kubernetes schema. In real deployments, pick an organization-owned prefix, validate allowed values, tie to an authoritative catalog, and never store secrets or PII in metadata.

### 3.2. Keep Ownership Taxonomy Minimal Yet Sufficient

| Field | Example | Purpose |
| --- | --- | --- |
| `team` | `orders` | Operational team accountable |
| `cost-center` | `cc-orders` | Financial unit receiving showback/chargeback |
| `environment` | `prod` / `staging` / `dev` | Distinguishes risk and budgets |
| `service` | `order-api` | Links app identity to spend |
| `owner-ref` | `service-catalog:order-platform` | Looks up live owner in service catalog |
| `lifecycle` | `long-lived` / `ephemeral` | Guides retention and cleanup |
| `expires-at` | ISO 8601 UTC in annotation per convention | Target expiry check date for temporary assets |
| `managed-by` | `gitops` | Controlled source of change |

**Warning:** Kubernetes has no built-in controller that deletes Pods or namespaces just because an `expires-at` annotation exists. Enforcing TTLs requires dedicated automation with an owner, scoped permissions, safety checks, and exception handling (or Job TTLs specifically for Jobs).

### 3.3. Assigning Owners at Namespace and Workload Level

A namespace is a clean showback/chargeback unit when it has **one clear owner**:

```yaml
# ILLUSTRATIVE ONLY; do not create this in production via lab steps.
apiVersion: v1
kind: Namespace
metadata:
  name: orders-prod
  labels:
    finops.example.invalid/team: orders
    finops.example.invalid/cost-center: cc-orders
    finops.example.invalid/environment: prod
  annotations:
    finops.example.invalid/owner-ref: "service-catalog:order-platform"
```

Yet a namespace **does not always equal one owner**. A shared namespace running 12 services from different teams requires workload-level labels or service-catalog mappings; conversely, one service may span multiple namespaces or clusters.

Establish crisp precedence rules:

1. If a **workload owner** is valid and platform-trusted, attribute to the workload.
2. If omitted on the workload, fall back to the **namespace owner** only when the namespace is genuinely single-owner.
3. If both are missing or conflicting, assign `unknown/unallocated` and open a verification ticket.
4. Never assign a random owner just to make a dashboard look tidy.
5. Protect **edit permissions on chargeback-affecting labels/annotations** via RBAC, admission, and GitOps.

### 3.4. Restricting Who Can Modify Cost Labels

Cost-allocation labels influence financial reporting, so never blindly trust labels freely editable by workloads.

Risk:

```text
A team changes finops.example.invalid/cost-center
  from cc-team-a to cc-team-b.
If the pipeline blindly trusts the current label,
  Team A's charges can be billed to Team B.
```

Safeguards:

- Service catalog / accounting mapping with designated owners and approvers.
- Admission policies verifying allowed cost centers per namespace/team or trusted binding.
- GitOps protected branches and audits on label edits.
- Recording **label validity intervals** over time rather than retroactively rewriting history.
- Routing conflicting entries to `unattributed` until reconciled.

Admission does not replace RBAC for reading billing data; likewise, never put personal emails, sensitive customer names, or account secrets into labels.

### 3.5. Deployment Labels Do Not Automatically Propagate to Pods

Suppose a Deployment has:

```yaml
metadata:
  labels:
    finops.example.invalid/team: orders
spec:
  template:
    metadata:
      labels:
        app: order-api
```

Labels placed only on `Deployment.metadata.labels` **do not automatically appear on Pods**. If cost tools group by Pod labels, the Pods may show up as `unknown`.

Instead, place cost-attribution metadata in the **Pod template** (while keeping Deployment metadata if desired):

```yaml
spec:
  template:
    metadata:
      labels:
        app: order-api
        finops.example.invalid/team: orders
        finops.example.invalid/cost-center: cc-orders
```

Verify manifest selector consistency: `Deployment.spec.selector.matchLabels` must match Pod labels, while cost-center labels can be added/updated per process without belonging to the selector.

### 3.6. Never Use Pod Name as the Sole Ownership Key

Deployments/ReplicaSets recreate Pods; Job reruns generate new Pod names; and an identical Pod name can be reused after an old object is deleted.

When analyzing history, prioritize:

```text
cluster_id
namespace_uid / namespace_name
pod_uid
pod_start_time / pod_deletion_time
ownerReferences → ReplicaSet → Deployment
labels with effective validity timestamps
node_uid / node_identity at execution time
```

**Pod UID** is far more reliable than `pod.name` for tracking object lifecycles. A Pod's `ownerReferences` normally points to its ReplicaSet rather than directly to its Deployment, so follow the ownership chain completely when attributing to services.

### 3.7. Ownership of Jobs, CronJobs, and Short-Lived Pods

Example:

```text
CronJob nightly-report
  → Job nightly-report-<run>
    → Pod nightly-report-<run>-<suffix>
```

Never bill both the `Job` and **the Pods created by that Job** as two separate compute charges; compute is attributed from Pod requests/usage and runtime. The controller object itself does not directly generate a VM bill, though Jobs can provision external storage, load balancers, or cloud assets.

When Job TTLs clean up completed Pods quickly, failing to capture metrics and lineage **before objects vanish** can erase ownership, runtimes, and requests from historical reports.

### 3.8. Ownership Transfers Mid-Month

Suppose service `billing-export` transfers from Team A to Team B on **15 Nov at 12:00 UTC**.

Wrong:

```text
Nov 29 monthly report:
  reads current label = Team B
  assigns 100% of November to B
```

Better:

```text
Hours before transfer timestamp: attributed to Team A
Hours after transfer timestamp:  attributed to Team B
Hours missing data/approval:     unknown/review
```

A cost ledger can store records like:

```text
resource_uid | owner_id | valid_from | valid_to | source | approved_by
```

This is a **FinOps data model**, not a Kubernetes API object. Use explicit UTC timestamps and preserve event/audit logs to reproduce reports during disputes.

## 4. Resource Lifecycles: “Deleting a Workload” Does Not Mean “Stopping All Spend”

### 4.1. Typical Lifecycle Graph

```mermaid
flowchart TD
    A["Deployment / StatefulSet / CronJob"]
    B["ReplicaSet / Job / Pod"]
    C["Service LoadBalancer / Ingress"]
    D["PVC"]
    E["PV / Cloud disk / Filesystem"]
    F["VolumeSnapshot / Backup"]
    G["Node / VM / GPU capacity"]
    H["External cloud LB / IP / Network"]
    I["Cloud billing export"]
    A --> B
    B --> G
    A --> C --> H
    A --> D --> E
    E --> F
    G --> I
    H --> I
    E --> I
    F --> I
```

Edges represent **operational/cost relationships**; not every link is a Kubernetes `ownerReferences` link. For instance, PVCs may not be owned by a Deployment, and cloud disks can outlive Kubernetes management objects under retention policies.

### 4.2. Lifecycle States Worth Tracking

A lifecycle table should track:

| State | Operational Definition | Cost Question |
| --- | --- | --- |
| **Requested** | Manifest/IaC proposed | Was budget/resource approved? |
| **Provisioning** | API/controller creating resource | Are cloud charges accruing while waiting? |
| **Active** | Pod running / Service active / PVC Bound | Who owns it and what is the cost rate? |
| **Idle** | Provisioned yet lightly used | Is it intentionally held for SLO/headroom? |
| **Terminating** | Deletion started; finalizer/cleanup running | Have cloud charges actually stopped? |
| **Retained** | Data/snapshot/PV kept under retention policy | Who pays and for how long? |
| **Orphaned** | No valid owner/references yet resource still exists | Needs triage, verification, safe reclamation |
| **Deprovisioned** | Cloud asset confirmed deleted/stopped billing | Does the billing export reflect this yet? |

**A `deletionTimestamp` on an object does not prove the external resource is gone.** Cost ledgers should record verification state across both Kubernetes and cloud inventories.

### 4.3. Deployment, ReplicaSet, and Pod

When deleting a Deployment under standard propagation policies:

- ReplicaSets and Pods can be garbage-collected via `ownerReferences`.
- Graceful termination, PodDisruptionBudgets, node failures, finalizers, and controller behavior add delays.
- Cloud VMs/nodes may keep running; deleting Pods **does not automatically scale down VMs** on every cluster.
- Cloud disks, Services, PVCs, and snapshots **do not necessarily** sit in the Deployment's `ownerReferences` chain.

Compute allocation must reflect **billed node/capacity time** and attribution windows, not simply “which Pods exist at report generation time.”

### 4.4. Jobs and CronJobs After Completion

`Complete` Jobs may linger to preserve status/log metadata; finished Pods may linger per cleanup/history rules. For Jobs, `ttlSecondsAfterFinished` enables the TTL controller to delete finished Jobs where supported.

```yaml
# DEMO JOB POLICY EXCERPT; DO NOT APPLY WITHOUT REVIEW.
apiVersion: batch/v1
kind: Job
metadata:
  name: one-time-report
  namespace: sandbox
spec:
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c", "echo report"]
          resources:
            requests:
              cpu: "50m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

This is a hypothetical `sandbox` example. `ttlSecondsAfterFinished` cleans up the **Kubernetes Job per TTL semantics**—it does not automatically delete objects the Job uploaded to object storage or external cloud resources.

CronJobs expose history caps (**`successfulJobsHistoryLimit`**/**`failedJobsHistoryLimit`**) for retained Jobs. History limits do not replace quotas/budgets for active Jobs or guarantee external costs vanish once Job objects are deleted.

### 4.5. PVCs, PVs, and `reclaimPolicy`

This is where hidden costs most commonly survive after an application “disappears.”

```text
Pod
  → PersistentVolumeClaim (PVC)
    → PersistentVolume (PV)
      → Cloud disk / network storage / CSI backend
```

Kubernetes distinguishes:

| Component | Meaning | Potential Costs |
| --- | --- | --- |
| PVC | Workload's capacity/access-mode claim | Triggers provisioned storage |
| PV | Allocated storage volume representation | Cloud disk or backend allocation |
| StorageClass | Provisioning, binding, expansion, and default reclaim rules for dynamic PVs | Performance tier drives unit price |
| VolumeSnapshot | Snapshot via CSI snapshot APIs if supported | Snapshot storage and retention |
| External backup | Data copies managed by another tool | Separate object-storage/backup billing |

`persistentVolumeReclaimPolicy` commonly uses:

- `Delete`: when the claim is released per lifecycle and driver support, controllers attempt to delete the PV and backend asset. **Do not assume instant cloud disk deletion** if CSI/controllers fail or finalizers remain.
- `Retain`: the PV and backend storage **are preserved** for manual data handling; billing can continue.

A PVC may remain when a StatefulSet is deleted or scaled down depending on **PVC retention policy**, `ownerReferences`, and Kubernetes version. Never equate `scale replicas=0` with “PVC is gone.”

### 4.6. StatefulSets and Per-Ordinal PVCs

`StatefulSet` commonly generates a PVC per ordinal replica via `volumeClaimTemplates`:

```text
StatefulSet ledger, replicas=3
  ledger-data-ledger-0
  ledger-data-ledger-1
  ledger-data-ledger-2
```

When scaling down from 3 to 1:

- Pods ordinal 2 and 1 may be deleted.
- Corresponding PVCs **may persist** if policies retain data.
- Cloud disks/PVs may keep accruing storage fees.

Newer Kubernetes versions support `persistentVolumeClaimRetentionPolicy` with options for scale-down vs. deletion; check the **exact StatefulSet policy**, StorageClass, and PV reclaim policy before cleanup.

**Never delete a database PVC simply because no Pod currently mounts it.** It may hold intentionally retained standby or recovery data.

### 4.7. VolumeSnapshots and Backups

Even after an app deletes its PVC, lingering:

```text
CSI VolumeSnapshots
Backup objects in S3/GCS/Azure storage
Cloud snapshots managed by another scheduler
```

can continue generating bills. Snapshots follow independent lifecycle/retention policies; in some setups, deleting a `VolumeSnapshot` object does not delete the backend snapshot if its deletion policy retains data.

Before deleting:

1. Who is the data owner?
2. What are legal/compliance/RPO/RTO retention rules?
3. Are snapshots/backups required for restore or DR?
4. When were the latest backup and restore test verified?
5. What happens on the backend when the Kubernetes object is deleted?
6. Will invoices/cloud inventories confirm billing stopped?

### 4.8. LoadBalancer Services and External Resources

```yaml
apiVersion: v1
kind: Service
metadata:
  name: edge-api
  namespace: orders-prod
spec:
  type: LoadBalancer
  selector:
    app: edge-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

This is an example—**do not apply**. On many managed clusters, a `LoadBalancer` Service causes the cloud controller to create or configure an external load balancer. Separate charges may include:

- Load balancer runtime hours.
- Capacity units / data processing per provider.
- Public IPs, private endpoints, or forwarding rules.
- Network egress and cross-zone transfer.
- TLS termination, certificates, and access logs depending on service.

Deleting a Deployment **does not delete its Service** when managed separately. Deleting the Service normally triggers external LB cleanup via controllers/finalizers, yet permission or API failures can strand orphaned LBs. Reconcile against **cloud inventory** rather than relying solely on `kubectl get svc`.

### 4.9. Ingress, Gateway API, and Shared Load Balancers

An Ingress or Gateway can:

- Share one L7 load balancer across many teams.
- Dedicate a load balancer to a single namespace.
- Run controller Pods on shared node pools.
- Incur separate domain, certificate, and network processing fees.

Never bill an entire shared LB to the namespace hosting the **Ingress Controller** while letting consumer teams pay nothing. Split shared LB charges by **hostnames, routes, traffic bytes, requests**, capacity share, or an explicit published business rule.

In shared infrastructure, the “Kubernetes object owner” and the “cost beneficiary” are often **two different entities**.

### 4.10. Nodes/VMs and Cluster Autoscaling

Cluster Autoscaler or a node provisioning controller can scale down eligible nodes, yet:

- Nodes hosting DaemonSets, strict PDBs, local storage, topology constraints, or unmovable Pods may stay up.
- Nodes idle for a few minutes can still incur minimum hourly/minute cloud charges.
- Reserved/committed capacity or dedicated host fees continue even if VMs are terminated; handle them under an explicit financial allocation rule.
- GPU and high-memory nodes carry high unit prices; idle capacity is never “free” simply because zero requests exist.

Running `kubectl delete node` **is not** safe cloud deprovisioning; it may delete only the Kubernetes Node object or leave controllers/schedulers inconsistent. Node cleanup must flow through the platform's cluster autoscaler, node pool, or cloud lifecycle.

### 4.11. Finalizers and Orphaned Resources

`metadata.finalizers` lets controllers finish external cleanup before Kubernetes deletes an object completely. When external cleanup fails, objects can stall in `Terminating`.

Never delete finalizers manually just because an object won't disappear:

```text
Kubernetes object stuck Terminating
   ↓
Finalizer waiting on cloud disk/LB cleanup
   ↓
Force-removing finalizer does not fix external cleanup failure
   ↓
Cloud resource can become orphaned and keep accruing charges
```

Workflow:

1. Identify the **controller owning the finalizer**.
2. Inspect Events, controller logs, and Cloud API errors within permissions.
3. Check the cloud inventory to see whether the external asset still exists.
4. Fix the underlying IAM, network, CSI, or cloud-controller failure.
5. Only platform owners should perform runbook overrides, recording an audit entry.

`ownerReferences` and Garbage Collection manage **Kubernetes objects**; they do not audit external cloud assets.

### 4.12. TTL/Expiry Is a Policy Convention, Not Instant Deletion

A lifecycle annotation:

```yaml
metadata:
  annotations:
    finops.example.invalid/expires-at: "2026-12-10T18:00:00Z"
    finops.example.invalid/cleanup-owner: "service-catalog:team-analytics"
```

is only **metadata by convention**. Automated preview cleanup requires dedicated tooling with safeguards:

- A TTL controller or CI job with permissions scoped to preview namespaces.
- Pre-deletion owner notifications.
- Approved renewal paths.
- Distinction between stateless workloads and retained PVCs/backups.
- Dry-runs and inventories of external assets.
- Strict protection against applying TTLs to namespaces holding production data.

**An expiry label/annotation is never a complete security or retention control** without an enforcing controller, policy, and cleanup verification.

## 5. Map of All Cost Pools Requiring Reconciliation

### 5.1. Cost Pool Categories

| Cost Pool | Common Billing / Usage Unit | Kubernetes Evidence | Additional Reconciliation Source |
| --- | --- | --- | --- |
| Compute node/VM | VM/node hours, instance type | Node metadata, Pod placement/requests | Cloud billing / instance inventory |
| GPU/specialized hardware | Accelerator/node time, SKU, sharing | Extended resource requests, node labels | Accelerator billing, plugin/MIG allocations |
| Block storage | Provisioned GiB-time, performance tier | PVC/PV/StorageClass/CSI | Cloud disk inventory and billing |
| File/object storage | GiB, operations, requests | Possible app metadata, rarely PVCs | Object/file service billing, bucket tags |
| Load balancers | Instance/capacity units/time | Service/Ingress/Gateway | Cloud LB resources and billing |
| Public IPs | Address reservation/time | Service status may expose IP | Cloud IP allocation inventory |
| Network egress | Bytes, region/zone path | CNI/flow metrics if available | Cloud network billing / flow logs |
| NAT/private endpoints | Gateway runtime/bytes | No mandatory Pod object | Cloud infrastructure / billing |
| Logs/metrics/traces | Ingest/storage/queries/retention | Agents, namespace metrics | Observability provider billing |
| Backups/snapshots | Snapshot bytes/retention | VolumeSnapshot objects if used | Cloud backup inventory / billing |
| Control plane/management | Cluster/service fee if applicable | Cluster inventory | Billing/accounting |
| Shared platform | DNS/CNI/CSI/ingress/monitoring | System namespaces, shared deployments | Approved cost pool rules |
| Discounts/taxes/support | Account-level adjustments | Absent from Pod manifests | Finance / billing export |

Not every provider breaks every item into a **separate invoice line**. Always ground models in **actual billing exports** and contracts, avoiding multiplying arbitrary list rates and double-counting overlapping pools.

### 5.2. Direct vs. Shared vs. Unallocated

Partition before computing:

```text
Cost pool 1: Directly attributable
  → Dedicated disks, dedicated LBs, dedicated node pools,
    with verifiable owner evidence.

Cost pool 2: Shared
  → Shared ingress, monitoring, control plane, base networking.
  → Requires approved cost-splitting rules.

Cost pool 3: Idle / unallocated
  → Node reserved capacity unassigned under request-weighted method.
  → Cloud assets lacking owners or missing metrics.
  → Must stay visible separately, never stuffed randomly onto teams.
```

An **allocation sum matching the invoice** does not automatically prove every workload received the right charge; verify ownership, allocation rules, and data provenance too.

### 5.3. Shared Resources and Baseline Overhead

Ways to split shared costs:

| Split Rule | Fits Best When | Limitation |
| --- | --- | --- |
| Equal split across teams/namespaces | Fixed baseline spend, few teams | Ignores load differences |
| Proportional to CPU/memory requested | Platform serves proportional workload footprint | Request-heavy teams pay more regardless of live usage |
| Proportional to CPU/memory usage | Reliable usage telemetry exists and workloads vary widely | Baseline/idle and bursty loads harder to smooth |
| Proportional to traffic requests/bytes | Shared LBs, gateways/networks | Needs tenant-attributed traffic telemetry |
| Proportional to business units | Strategic platform funding | Detached from technical consumption |
| Dedicated allocation | Clear proof a resource serves one team only | Invalid for shared infrastructure |

**Publish the methodology before enforcing chargeback**, define a change cadence, and give teams granular data to verify. Shared-cost splits are often governance policies rather than exact physical measurements.

### 5.4. Never Double-Count the Same Cost

Common mistake:

```text
Cloud VM node invoice = $100.
Report A adds $100 for the whole node.
Report B adds $70 of "CPU request cost" from that same node,
  summing to $170.
```

If that $70 CPU allocation is **a slice of the $100 node bill**, it is **not an extra charge**. Enforce the invariant:

```text
node_cost = allocated_workload_node_cost + idle_node_cost
```

Never add `node_cost` a second time after allocating it across workloads and idle. Likewise, never add block-disk estimates from PVCs on top of cloud disk invoices if both represent the exact same asset.

### 5.5. Cloud Billing Data Has Lag

Invoices finalize late, applying retroactive credits, commitments, or usage backfills. A dashboard checked at 10:00 today may show **estimates**, while the month-end finalized export shifts.

Every cost figure should carry metadata:

```text
source: billing_export | rate_card_estimate | allocation_model
period_start / period_end
currency
status: estimated | preliminary | finalized
data_freshness
allocation_method_version
coverage_percent
```

Never present request-based estimates as **finalized settled charges**.

## 6. Core Formulas: CPU Core-Hours, Memory GiB-Hours, and Node Cost

### 6.1. Time-Weighted Resource Units

For a container requesting `500m` CPU running for 2 hours:

```text
CPU request = 500m = 0.5 core
Time        = 2 hours
CPU requested core-hours = 0.5 × 2 = 1 core-hour
```

For memory request `256Mi = 0.25Gi` over 2 hours:

```text
Memory requested GiB-hours = 0.25 × 2 = 0.5 GiB-hour
```

These measure **requested capacity over time**, not **executed CPU** or **consumed RAM** from telemetry.

When requests change mid-window, integrate piecewise over intervals:

```text
09:00–10:00: CPU request 0.5 core → 0.5 core-hour
10:00–12:00: CPU request 1.0 core → 2.0 core-hours
Total across 3 hours = 2.5 requested core-hours
```

Never multiply the 12:00 request across all 3 hours assuming 1 core was held the entire time.

### 6.2. Request-Weighted Node Cost Allocation Method

Suppose we have **one node cost pool** over a uniform interval:

```text
Node price (hypothetical)       = $1.20 / hour
Node allocatable CPU            = 8 cores
Node allocatable memory         = 32Gi
CPU allocation cost weight      = 60%
Memory allocation cost weight   = 40%
```

To avoid double-counting, split the $1.20/hour into two buckets:

```text
CPU cost pool / hour    = $1.20 × 60% = $0.72
Memory cost pool / hour = $1.20 × 40% = $0.48
Total                   = $1.20
```

Compute **internal allocation rates**, not public cloud CPU/memory prices:

```text
Allocated CPU rate    = $0.72 / 8 cores  = $0.09 per core-hour
Allocated memory rate = $0.48 / 32Gi     = $0.015 per GiB-hour
```

A workload requesting `2 CPU` and `4Gi` for 10 hours receives:

```text
CPU allocated cost    = 2 cores × 10 h × $0.09  = $1.80
Memory allocated cost = 4 GiB × 10 h × $0.015   = $0.60
Total workload node allocation                = $2.40
```

**Important:** the $0.09 and $0.015 rates are **derived from the total node price**. Never add them on top of the $1.20/hour bill again.

### 6.3. A 10-Hour Window With Two Workloads

Assumptions:

| Attribute | Workload A (Orders) | Workload B (Payments) |
| --- | ---: | ---: |
| Owner/cost center | `cc-orders` | `cc-payments` |
| Continuous CPU requests | 2 cores | 1 core |
| Continuous memory requests | 4Gi | 8Gi |
| Duration | 10 hours | 10 hours |
| CPU core-hours | 20 | 10 |
| Memory GiB-hours | 40 | 80 |

Using the rates above:

**Orders/A**

```text
CPU    = 20 core-hours × $0.09   = $1.80
Memory = 40 GiB-hours × $0.015  = $0.60
Total A node allocation         = $2.40
```

**Payments/B**

```text
CPU    = 10 core-hours × $0.09  = $0.90
Memory = 80 GiB-hours × $0.015 = $1.20
Total B node allocation        = $2.10
```

**Total node spend**

```text
Node cost = $1.20/h × 10h = $12.00
Allocated A = $2.40
Allocated B = $2.10
Remaining unallocated/idle = $12.00 - $2.40 - $2.10
                            = $7.50
```

Cost ledger:

| Item | CPU Allocation | Memory Allocation | Total |
| --- | ---: | ---: | ---: |
| Orders A | $1.80 | $0.60 | $2.40 |
| Payments B | $0.90 | $1.20 | $2.10 |
| **Idle/unallocated pool** | $4.50 | $3.00 | **$7.50** |
| **Total node pool** | **$7.20** | **$4.80** | **$12.00** |

Verifying idle by resource:

```text
Total allocatable CPU-hours = 8 cores × 10h = 80
Requested CPU-hours         = 20 + 10 = 30
Unallocated CPU-hours       = 50
50 × $0.09 = $4.50

Total allocatable memory GiB-hours = 32Gi × 10h = 320
Requested memory GiB-hours         = 40 + 80 = 120
Unallocated memory GiB-hours       = 200
200 × $0.015 = $3.00

Idle total = $4.50 + $3.00 = $7.50
```

**Understanding “idle”:** this is **spend left unassigned under the request-weighted method**. It does not prove zero CPU cycles or RAM pages were touched by system processes, DaemonSets, kubelets, or applications. Here we simplified with 8 CPU/32Gi allocatable and two workloads. Real clusters must account for system overhead per policy and avoid calling “idle” a precise usage reading.

### 6.4. Adding Disks, LoadBalancers, and Shared Monitoring

Suppose in the same 10 hours we also have:

```text
Node pool                      = $12.00
Dedicated LoadBalancer Orders  = $2.00
Dedicated PVC storage Payments = $1.00
Shared monitoring/platform     = $3.00
--------------------------------------
Total cost pool                = $18.00
```

Published rules:

- `$2.00` LoadBalancer attributed directly to Orders with verified ownership.
- `$1.00` PVC attributed directly to Payments.
- `$3.00` shared monitoring split 50/50 across the two teams: `$1.50` each.
- `$7.50` node idle/unallocated **kept as a separate line item**, not forced onto the two teams.

Result:

| Item | Orders | Payments | Idle/Unallocated | Total |
| --- | ---: | ---: | ---: | ---: |
| Node CPU + memory allocation | $2.40 | $2.10 | $7.50 | $12.00 |
| Direct LB | $2.00 | $0.00 | $0.00 | $2.00 |
| Direct PVC | $0.00 | $1.00 | $0.00 | $1.00 |
| Shared monitoring (50/50) | $1.50 | $1.50 | $0.00 | $3.00 |
| **Total** | **$5.90** | **$4.60** | **$7.50** | **$18.00** |

Check:

```text
$5.90 + $4.60 + $7.50 = $18.00
```

**You do not need to force all idle onto Orders/Payments for totals to reconcile.** Finance/platform can adopt another idle rule, yet keeping **team usage** distinct from **shared/headroom** prevents misjudging application efficiency.

### 6.5. What If Policy Requires Charging Back All Idle?

Multiple models exist:

**Model 1 — Platform holds idle**

```text
Orders   = $5.90
Payments = $4.60
Platform idle budget = $7.50
```

Pro: app teams see clean request attribution. Con: platform needs a headroom budget and teams may feel less pressure to reduce overprovisioning.

**Model 2 — Split idle proportionally to requested node allocation**

Request allocation shares:

```text
A share = 2.40 / (2.40 + 2.10) ≈ 53.33%
B share = 2.10 / (2.40 + 2.10) ≈ 46.67%
```

Allocating `$7.50` idle proportionally under an approved rule:

```text
Orders added idle   ≈ $4.00
Payments added idle ≈ $3.50
```

Then:

```text
Orders charge   = 5.90 + 4.00 = $9.90
Payments charge = 4.60 + 3.50 = $8.10
Total = $18.00
```

**Both models sum identically to the cost pool, yet create different behavioral incentives.** Never switch policies mid-month without versioning or apply changes retroactively without notice.

### 6.6. Sanity-Checking Allocation Weights

To catch input bugs:

```text
cpu_weight + memory_weight = 1
0 ≤ allocated_resource_share ≤ 1 unless oversubscribed under method
allocated + idle + unassigned = node cost
direct + shared + node = selected total cost pool
```

In practice, CPU/memory requests can exceed total allocatable due to measurement bugs, mismatched time windows, stale snapshots, or administrative overcommit; **never clamp negatives to 0 and hide the discrepancy**. Emit a `reconciliation_error` metric and investigate data quality, overlaps, or pricing inputs.

### 6.7. How Usage-Based Cost Differs From Request-Based Cost

Consider Pod A:

```text
CPU request = 2 cores
average actual CPU usage ≈ 0.2 cores
```

Under **request-based** allocation, A pays for 2 reserved cores. Under **measured-usage** allocation, A pays for 0.2 cores while the remaining capacity sits in idle/shared per rules.

They answer different questions:

- **Request-based allocation:** Who **reserved** capacity so the scheduler could not give it to anyone else?
- **Usage-based allocation:** Who **actually consumed** measured cycles/memory at runtime?

A strong dashboard displays **both**:

```text
requested_cost_estimate
used_cost_proxy
request_to_usage_ratio
idle_allocated
actual_cloud_cost
```

Yet never label a `usage-based proxy` as the workload's standalone cloud bill if the cloud still bills the node by uptime.

### 6.8. The Difference Between Efficiency and Spend

Example:

```text
Day 1:
  8-core node pool, $12/day.
  Workloads average 1 core CPU.
  Low CPU efficiency.

Day 2:
  Workloads lower CPU requests, yet the node pool stays up 24h.
  Cloud node spend remains $12/day.
```

Right-sizing requests **improves bin-packing** yet only reduces cloud bills when it leads to **fewer nodes/smaller SKUs/shorter uptime**, or cuts usage/provisioned-capacity-billed services. Never report “estimated savings” as realized savings unless autoscalers/node pools actually deprovisioned capacity.

## 7. Building an Auditable Reconciliation Pipeline

### 7.1. Data Flow Diagram

```mermaid
flowchart TD
    K["Kubernetes API inventory\nnamespace, labels, Pod UID, ownerReferences,\nrequests/limits, node, PVC/PV"]
    M["Metrics/time series\nCPU, memory, network, disk,\nGPU over time"]
    B["Cloud billing exports\nnode/disk/LB/network/discounts"]
    C["Service catalog / IAM\nowner, cost-center, validity window"]
    N["Cloud asset inventory\nVMs, disks, snapshots, LBs, IPs"]
    T["Normalization\nunits, UTC, resource IDs, time windows"]
    J["Temporal joins\npod_uid + node_id + ownership history"]
    A["Allocation model\nrequest/usage/shared/idle"]
    R["Reconciliation\nallocated + residual = billed pools"]
    S["Showback / chargeback\nowner + confidence + source"]
    K --> T
    M --> T
    B --> T
    N --> T
    C --> T
    T --> J --> A --> R --> S
```

Each source has clear capabilities and limits:

| Source | Verifies | Does Not Prove Alone |
| --- | --- | --- |
| Kubernetes API snapshot | Live Pods/namespaces/owners/requests | Usage history of deleted Pods, real cloud prices |
| Metrics Server | Recent usage if available | Monthly billing, complete historical data |
| Prometheus/cAdvisor/OTel metrics | Usage over time if scrape/retention are complete | Cloud invoices after discounts |
| `kube-state-metrics` | Desired/current object state and resource metadata as metrics | Not an invoice and lacks authoritative business owners |
| Cloud billing export | Billed charges by account/project/subscription | Exact Pod UID/team without join mappings |
| Cloud inventory | Live external assets and metadata | Whether each asset was allocated accurately |
| Service catalog | Approved owner/on-call/team and cost center | Which Pods ran at hour X without history |

Never run a single `kubectl get pods` snapshot at month-end to allocate **an entire month's spend**: deleted Pods, scaled-down nodes, and ownership transfers vanish without continuous event/history capture.

### 7.2. Normalizing Time and Units

Store:

```text
period_start_utc
period_end_utc
cluster_id
namespace_uid
pod_uid
node_provider_id
resource_id
owner_id
source_system
currency
effective_cost
usage_quantity
unit
allocation_method_version
```

Convert CPU millicores to cores, `Mi/Gi` to GiB, bytes to invoice units per rules, and all timestamps to UTC or a single consistent accounting timezone.

Example bugs:

```text
500m CPU misread as 500 cores → cost inflated 1000×.
512Mi memory misread as 512Gi → inflated 1024×.
5-minute usage sample multiplied like 1 hour → inflated 12×.
```

Unit conversion is a mandatory validation step, not cosmetic display formatting.

### 7.3. Resource Join Keys

Prioritize:

- Pod `metadata.uid` + cluster ID.
- Node `spec.providerID` or verified cloud asset ID; node names can be reused.
- PVC UID, PV UID, and CSI `volumeHandle`/cloud disk ID where available.
- Service UID + cloud LB ID, public IP/forwarding resource ID.
- Namespace UID plus name/owner history.
- `ownerReferences` and the timestamps that chain existed.

When systems lack a shared ID, maintain an explicit **mapping table** with provenance. Joining purely on string names without time bounds misattributes recreated Pods or disks.

### 7.4. Temporal Joins, Not Latest-Label Joins

Pods change labels/teams mid-period, Nodes change instance types, LBs migrate, and namespaces change owners.

Approach:

```text
cost_record [10:00, 11:00)
  → find Pod/Node/Owner records valid within [10:00, 11:00)
  → split intervals at change timestamps if needed
  → allocate using state/price active in each sub-interval
```

Never join `November cost_record` against `Nov 29 namespace label` assuming that owner held the entire month. Use **`valid_from`/`valid_to`** intervals and track change history.

### 7.5. Deleted Pods and Metrics Retention

Short-lived Pods can finish faster than scrape intervals:

```text
Job Pod runs 20 seconds.
Metrics scrape every 60 seconds.
Pod starts and finishes between two scrapes.
→ usage may have zero samples.
```

Never default that Job's `usage=0`. Use:

- Kubernetes object/events/Job status durations.
- `requests × runtime` as a proxy **explicitly tagged as an estimate**.
- Higher-resolution metrics or traces if available.
- Authorized job execution logs/records without leaking secrets.

Uncertain lines should be flagged `confidence: low` or `unattributed`, never turning missing telemetry into zero cost.

### 7.6. Choosing Reconciliation Time Grains

Real data arrives at uneven cadences:

- Pod telemetry at 1-minute or 5-minute intervals.
- Cloud billing hourly/daily with delayed posting.
- IAM/owner mappings changing mid-day.
- Accounting month boundaries in differing timezones.

Pick a consistent internal **time grain** (e.g., 1 hour) while retaining raw source resolution. When finalized invoices arrive, post **reconciliation adjustments** rather than silently overwriting prior unversioned figures.

### 7.7. Confidence and Coverage

Ledgers should track:

```text
attribution_confidence = high | medium | low | unknown
metric_coverage_pct
owner_mapping_source
billing_data_status = estimate | preliminary | finalized
unallocated_reason
```

Example:

| Cost Line | Status | Reason |
| --- | --- | --- |
| Dedicated LB with cloud ID and approved owner | High | Audited 1:1 mapping |
| Pod CPU request from continuous snapshots | Medium/High | Complete time-series and UID |
| Unscraped 20s Job Pod | Low | Runtime/request proxy used |
| Cloud snapshot lacking owner tag | Unknown | Beneficiary unverified |

The goal is not forcing 100% of spend to be “attributed” on weak evidence, but **increasing the share backed by verifiable attribution**.

### 7.8. Reconciliation Invariants

For every cost pool and period:

```text
billed_pool =
    direct_allocated
  + shared_allocated
  + idle
  + unattributed
  + reconciliation_adjustments
```

Implementations naturally encounter positive/negative **adjustments** (credits, refunds, commitments), yet always record their source rather than treating adjustments as a “dumping ground” hiding math errors.

Monitor:

```text
absolute_reconciliation_error
relative_reconciliation_error
unattributed_percent
missing_telemetry_percent
unlabeled_pod_percent
stale_owner_mapping_count
orphan_cloud_resource_count
```

When totals fail to tie out:

1. Verify matching period, timezone, currency, and billing status.
2. Check asset IDs to ensure PVCs/VMs aren't joined twice.
3. Check where discounts, credits, and commitment fees were applied.
4. Inspect metrics gaps and deleted Pods.
5. Check owner transfers and relabeling.
6. Verify shared/idle pools were not added twice.

### 7.9. Request vs. Usage Models Must Be Versioned

Switching from 60% CPU / 40% memory by requests last month to 70% CPU / 30% memory by usage this month shifts team reports even when cloud spend didn't budge.

Tag reports with:

```text
allocation_method = requests-weighted-v1
cpu_weight = 0.60
memory_weight = 0.40
shared_overhead_method = equal-team-share-v1
idle_policy = separate-platform-pool
valid_from = YYYY-MM-DDTHH:MM:SSZ
```

Change rules only after review; **never retroactively “shift” money between teams** without a published adjustment process.

## 8. Showback, Chargeback, and Accountability

### 8.1. Showback: Visibility to Learn and Optimize

**Showback** shares estimated/allocated infrastructure spend with teams, normally **without executing internal financial transfers**.

A clean showback table:

| Team | Compute Allocated | Storage | Network/LB | Shared Overhead | Unallocated/Idle | Confidence |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Orders | Period figure | Period figure | Period figure | Per formula | Optionally separated | High/Medium |
| Payments | Period figure | Period figure | Period figure | Per formula | Optionally separated | High/Medium |
| Unknown | Unassigned | Unassigned | Unassigned | If undetermined | By reason | Low/Unknown |

Starting with showback uncovers:

- Workloads missing owners or cost centers.
- Oversized requests relative to live usage.
- HPA `maxReplicas` outgrowing budgets.
- Disks, snapshots, and LoadBalancers surviving service retirement.
- Unexplained idle spend from node pools or commitments.

**Never turn showback into a blame weapon** when data quality is weak. Publish the methodology, invite team corrections on ownership, and reconcile openly.

### 8.2. Chargeback: Tying Spend to Financial Budgets

**Chargeback** converts cost allocations into real budget responsibility for departments/business units. It requires:

1. **Rules published before** the billing period begins.
2. Governed owner mappings and service catalogs.
3. Finance-recognized accounts, currencies, and billing exports.
4. Accounting policies for discounts, credits, commitments, refunds, and taxes/support.
5. Approved rules for splitting idle and shared costs.
6. Formal workflows for ownership transfers and disputes.
7. Auditability and reproducibility from identical inputs and method version.
8. Close-out rules and period-end adjustments.

Many organizations need only **showback** alongside centralized budget governance; 100% chargeback is not mandatory for every Kubernetes namespace.

### 8.3. Ownership Disputes

Suppose Payments claims a PVC tagged `cc-payments` actually belongs to Orders.

Defensible workflow:

```text
1. Freeze original records: PVC UID, PV/cloud disk ID, timestamps,
   labels, and mapping source.
2. Verify who created, who mounted/used, ownerReferences/claimRef,
   volume attachments, and service catalog owner.
3. Inspect transfer history (valid_from/valid_to).
4. Obtain authorized approval for reclassification.
5. Record an adjustment / new report version rather than silently rewriting raw history.
```

A current app-team label **is insufficient** to reassign finalized charges when historical evidence conflicts.

### 8.4. Splitting Shared Platform Costs: Fairness vs. Incentives

Shared monitoring spend might be split by:

- **Equal split** for simplicity.
- **Log ingestion bytes**, since high log volume drives storage cost.
- **Active services count** when costs scale per service.
- **CPU/memory requests** when mirroring infrastructure reservations.
- **Business-weighted** splits when Finance chooses an executive funding model.

Each option has trade-offs. Billing by log bytes can discourage security logging unless minimum floors exist. Billing by requests can incentivize dangerous under-requesting. Therefore, **allocation rules must pair with safety guardrails and SLOs**, not just minimize bills.

### 8.5. Unit Economics Metrics

To judge cost vs. value, pair infrastructure spend with business throughput:

```text
cost_per_1k_successful_requests
cost_per_order_processed
cost_per_gib_processed
cost_per_active_tenant
cost_per_batch_completed
```

Purely hypothetical example:

```text
Month A: service allocated cost = $200, serving 2,000,000 requests.
Cost per 1,000 requests = $200 / 2000 = $0.10.
```

For unit costs:

- Define **successful requests** vs. total requests; are retries counted?
- Ensure traffic telemetry has complete coverage.
- Clarify whether shared/idle costs are included.
- Align cost and business-activity time windows.
- Track SLOs/quality: cutting spend while raising error rates is not optimization.

## 9. Using Tooling Properly to Avoid False Inferences

### 9.1. `kubectl` and Metrics

`kubectl get/describe` reveals live Kubernetes object state, quotas, labels, and requests. `kubectl top` queries Metrics Server for recent usage—it **produces neither invoices nor history**.

Example:

```bash
kubectl get pods -n YOUR_NAMESPACE
kubectl get resourcequota,limitrange -n YOUR_NAMESPACE
kubectl top pods -n YOUR_NAMESPACE --containers
```

If Metrics Server is missing or RBAC denies it, `kubectl top` fails. Use approved monitoring pipelines or mark `usage_missing` rather than filling `usage=0`.

### 9.2. `kube-state-metrics`

`kube-state-metrics` exposes metrics representing Kubernetes resource state—owners, labels, requests, and limits—as configured/version-supported. It helps retain metadata over time if Prometheus scrape and retention suffice.

However:

- It does not measure live container CPU usage.
- It carries no cloud prices or discounts automatically.
- Once Pods vanish and retention expires, history disappears.
- High-cardinality labels drive up Prometheus memory/storage spend.

**Never export sensitive labels** into metrics just for chargeback; enforce allowlists, tenant privacy, and cardinality limits.

### 9.3. Prometheus, OpenTelemetry, and CNI/Flow Metrics

Prometheus or equivalent pipelines can store:

- CPU counter rates.
- Memory working set/resident/usage per metric definition.
- Network ingress/egress bytes and packet counts.
- Disk I/O throughput/latency when exposed by collectors.
- Node/pod/container labels tied to owners under controlled cardinality.

OpenTelemetry standardizes trace/log/metric collection, yet **creates no cloud cost mapping** without billing inputs and attribution rules. Pod network bytes do not necessarily equal cloud-billed egress bytes (which include encapsulation overhead, zone boundaries, direction, NAT, peering, and egress tiers).

### 9.4. OpenCost and FinOps Platforms

Tools such as **OpenCost** or Kubernetes cost platforms estimate/allocate cluster costs across workloads/namespaces and connect pricing/billing data. They **do not replace**:

- Service-catalog owner mappings.
- Organizational idle/shared-cost/discount policies.
- Audited billing exports.
- Cloud asset lifecycle cleanup.
- Label governance and sensitive-data protections.

Capabilities, schemas, provider support, and accuracy vary across versions and configurations. **Never treat a dashboard's “cost” figure as a finalized cloud invoice** without reconciliation.

### 9.5. Cloud Billing and Cloud Inventory

Real spend requires authorized cloud data:

- Account/project/subscription and billing period.
- Resource ID, usage type, region/zone, instance/disk/LB class.
- Discounts/credits, commitments/Spot, invoiced amount, and currency.
- Kubernetes cluster mappings, node provider IDs, and volume IDs.
- Data transfer, storage, snapshot, and network usage.

Cloud invoice lines may lack Kubernetes labels, requiring **explicit joins**. Cloud assets provisioned outside Kubernetes must be attributed via cloud tags or service catalogs—or flagged `unknown`—never blindly assigned to a same-named namespace.

### 9.6. FinOps Data Security Rules

Cost and ownership metadata can be sensitive:

- Never send cloud billing exports, account IDs, or customer revenue to unapproved external services.
- Never embed access tokens, kubeconfig keys, or cloud IAM credentials in reports.
- Restrict showback/chargeback access by team and finance scope.
- Redact resource names containing confidential customer or project details.
- Apply retention and encryption to cost databases and audit logs.
- Collect only necessary labels; avoid exploding metric series with full Kubernetes metadata.

## 10. Read-Only Lab: Inventorying Owners, Resources, and Lifecycles in an Authorized Namespace

This lab **creates, modifies, or deletes zero Kubernetes resources**. Use only `kubectl get`/`describe`/`auth can-i`/`top` where permitted, plus hypothetical figures for cost math. You can run the hand calculations completely offline without cluster access.

### 10.1. Conditions and Safety

- Pick a **sandbox/test** namespace you are authorized to read; do not default to `default` or `kube-system`.
- Never request `cluster-admin`, and never read Secrets or service account tokens.
- Never run `kubectl get all -A -o yaml` to paste cluster-wide output externally; it can expose sensitive internal data.
- Mark resources blocked by RBAC as **“unauthorized/unverified”** rather than non-existent.
- Commands display metadata only; still avoid pasting raw outputs into public channels.

### 10.2. Verify Context, Namespace, and Permissions

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespaces

# Replace YOUR_NAMESPACE with your authorized sandbox namespace.
kubectl auth can-i get pods -n YOUR_NAMESPACE
kubectl auth can-i list deployments -n YOUR_NAMESPACE
kubectl auth can-i list persistentvolumeclaims -n YOUR_NAMESPACE
```

If you cannot list namespaces cluster-wide, use the specific namespace assigned to you by the platform; RBAC denial is never a reason to request elevated privileges for a lesson.

### 10.3. Inspect Ownership Labels

```bash
kubectl get namespace YOUR_NAMESPACE --show-labels
kubectl get deployments -n YOUR_NAMESPACE --show-labels
kubectl get pods -n YOUR_NAMESPACE --show-labels
```

Record in your personal audit table:

| Resource | UID / Name | Team Label | Cost Center Label | Owner Source | Confidence |
| --- | --- | --- | --- | --- | --- |
| Namespace | namespace ID | Present/missing | Present/missing | Namespace metadata | High if protected |
| Deployment | deployment UID | Present/missing | Present/missing | GitOps/service catalog | Per evidence |
| Pod | pod UID | Present/missing | Present/missing | Pod labels/`ownerReferences` | Per evidence |

If a Deployment carries a team label while its Pods do not, inspect **`spec.template.metadata.labels`** rather than assuming Pods inherit Deployment labels automatically.

### 10.4. Inspect Requests/Limits and Node Placement

```bash
kubectl get pods -n YOUR_NAMESPACE -o wide

# For a Pod you are permitted to read:
kubectl get pod POD_NAME -n YOUR_NAMESPACE \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'

kubectl get pod POD_NAME -n YOUR_NAMESPACE \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.resources.requests.cpu}{"\t"}{.resources.requests.memory}{"\t"}{.resources.limits.cpu}{"\t"}{.resources.limits.memory}{"\n"}{end}'
```

Column order in the last command:

```text
container-name  cpu-request  memory-request  cpu-limit  memory-limit
```

Missing fields yield empty columns—do not invent placeholder values. Verify post-admission Pod specs, LimitRange, and cluster defaulting semantics.

If permitted to view Nodes:

```bash
kubectl get nodes \
  -o custom-columns='NAME:.metadata.name,CPU_ALLOCATABLE:.status.allocatable.cpu,MEMORY_ALLOCATABLE:.status.allocatable.memory'
```

Node allocatable feeds the scheduler and certain cost-allocation models; it does not reveal cloud billing rates. Never treat Node names as stable cloud resource IDs if cloud inventories use distinct provider IDs.

### 10.5. Observe Quotas and LimitRanges

```bash
kubectl get resourcequota,limitrange -n YOUR_NAMESPACE
kubectl describe resourcequota QUOTA_NAME -n YOUR_NAMESPACE
kubectl describe limitrange LIMITRANGE_NAME -n YOUR_NAMESPACE
```

If the namespace lacks quotas/LimitRanges or you lack read permissions, note that explicitly; **do not create new policies** just to complete this lab.

Record:

```text
requests.cpu: used / hard
requests.memory: used / hard
limits.cpu: used / hard if declared
pods: used / hard if quota-tracked
PVC count and requested.storage if tracked
```

ResourceQuota `used` is **quota-accounted consumption**, neither live CPU cycles nor billed provider dollars.

### 10.6. Observe Storage and External-Facing Services

```bash
kubectl get pvc -n YOUR_NAMESPACE -o wide
kubectl get svc -n YOUR_NAMESPACE -o wide
kubectl get ingress -n YOUR_NAMESPACE
```

If the cluster lacks Ingress APIs or you lack permissions, skip accordingly. For PVCs, record:

```text
name
UID
status Pending/Bound/Lost
requested storage
volumeName/PV reference if present
StorageClass
owner per workload/service catalog
```

If platform grants read access to PVs:

```bash
kubectl get pv
```

**PVs are cluster-scoped** and may expose storage-backend details. Do not request this right if you don't already have it. Never assume an unmounted PVC is safe to delete.

For LoadBalancer Services, seeing an `EXTERNAL-IP` signals an external resource; actual LB/IP charges must be reconciled against **cloud inventory and billing**.

### 10.7. Observe Usage If Metrics Are Available

```bash
kubectl top pods -n YOUR_NAMESPACE --containers
```

When metrics are available, pick one Pod and record:

```text
cpu_request
memory_request
observed_cpu_usage
observed_memory_usage
sample timestamp/lag if shown by the tool
```

If you see `CPU: 50m` against a `200m` request:

```text
Instantaneous utilization proxy ≈ 50/200 = 25%
```

Never conclude the Pod ran at 25% CPU all month. A single `kubectl top` reading is one recent sample, not a chargeback-grade time series.

### 10.8. Calculate Core-Hours / GiB-Hours With **Hypothetical** Data

No cloud access required:

```text
Pod A:
  CPU request = 500m
  Memory request = 512Mi
  Runtime duration = 6h

CPU requested core-hours = 0.5 × 6 = 3
Memory requested GiB-hours = 0.5 × 6 = 3
```

Using **hypothetical internal allocation rates**:

```text
CPU rate = $0.09/core-hour
Memory rate = $0.015/GiB-hour

Pod A request allocation = 3 × $0.09 + 3 × $0.015
                         = $0.270 + $0.045
                         = $0.315
```

This is a **hypothetical unit-rate allocation**, not Pod A's actual provider invoice. Reconciliation requires the node cost pool, cloud bill, and idle pool.

### 10.9. Build a Hypothetical Two-Team Showback

Using **purely hypothetical** data:

| Column | Orders | Payments |
| --- | ---: | ---: |
| CPU request | 2 cores | 1 core |
| Memory request | 4Gi | 8Gi |
| Duration | 10h | 10h |
| CPU cost per core-hour | $0.09 | $0.09 |
| Memory cost per GiB-hour | $0.015 | $0.015 |

Calculate:

1. CPU core-hours and memory GiB-hours per team.
2. Node cost allocation per team.
3. Remaining idle if the total node pool is `$12.00`.
4. Add Orders LB `$2`, Payments PVC `$1`, and shared monitoring `$3` split evenly.
5. Verify the `$18` grand total.

**Answer:** Orders `$5.90`, Payments `$4.60`, idle/unallocated `$7.50`, total `$18.00`. Full arithmetic appears in Section 6.

### 10.10. Paper Exercise: Evaluating an Orphaned Resource

Scenario:

```text
An old preview namespace was deleted.
Cloud inventory still shows 1 × 100Gi disk and 1 snapshot.
No owner tag exists.
Neither PVC nor PV remains in the Kubernetes API.
```

**Do not delete immediately.** Propose a safe workflow:

1. Verify cloud resource IDs, creation timestamps, tags, and invoice lines.
2. Inspect preview pipeline records, backup/snapshot owners, and IaC state.
3. Trace PV `reclaimPolicy`/CSI cleanup logs, finalizer errors, and retention policies.
4. Contact data owners, security, and FinOps.
5. Once eligible for deletion, secure backup/recovery sign-off and a change ticket.
6. Delete via an owner-authorized tool and verify cloud inventory/billing afterward.

The safe default is **unknown owner → reconcile first**, never “no Pod seen → safe to delete.”

### 10.11. Lab Results Checklist

After the lab you should have:

- One authorized namespace with documented owner metadata.
- One or more Pods/Deployments with requests/limits/Pod UIDs/node placement where permitted.
- Quota/LimitRange state (or explicit note that none exist / read access denied).
- Inventory of PVCs/LoadBalancer Services within scope without guessing cloud charges without inventory data.
- Verified core-hour/GiB-hour and hypothetical showback calculations that tie out.
- List of missing metadata lowering attribution confidence.
- Zero created, modified, or deleted Kubernetes/cloud resources.

## 11. Detecting and Handling Orphan Resources

### 11.1. “Orphan” Is Not Simply “No Attached Pod”

A resource with **no running Pod** can still be completely legitimate:

- A StatefulSet PVC retained for data recovery on scale-up.
- A snapshot kept to meet retention/RPO requirements.
- A reserved public IP held for failover.
- Spare node capacity kept for traffic spikes or zone failures.
- A LoadBalancer for a service scaled temporarily to 0 yet returning to service.
- A cloud disk for a standby DR replica.

Only after verifying **owner, purpose, retention, and zero remaining dependencies** can an asset be classified as a **candidate for cleanup**.

### 11.2. Distinguishing Real Orphans From Intentionally Retained Assets

| Signal | Possibly Orphaned? | Must Verify |
| --- | --- | --- |
| PVC mounted by no Pod | Possibly | StatefulSet retention, backup/restore, owner |
| `Released` PV with `Retain` | Possibly lingering disk | Reclaim policy, data retention, underlying cloud ID |
| LB with no backend endpoints | Possibly | Maintenance, blue/green cutover, traffic, DNS |
| Unattached public IP | Possibly | Reserved IP for DR/failover, contract |
| Node with zero app Pods | Possibly idle | DaemonSets/system Pods, autoscaler blockers, HA buffer/SLO |
| `Complete` Job > 30 days | Metadata cleanup candidate | Log/audit retention, output artifacts |
| Snapshot with no Kubernetes owner | Insufficient info | External backup system and legal holds |
| Namespace `expires-at` label passed | Insufficient alone | TTL automation, approved renewals, exceptions |

**Any auto-delete script acting purely on “unmounted” or “missing owner label” risks wiping recovery data.**

### 11.3. Safe Six-Step Workflow

```mermaid
flowchart TD
    A["Discover candidate\nK8s + cloud inventory"]
    B["Classify owner, data sensitivity,\ncriticality, retention"]
    C["Correlate usage, billing,\ndependencies, backups"]
    D{"Sufficient evidence and\nowner approved?"}
    E["Keep / investigate\nunknown owner"]
    F["Plan change + rollback\nwith audit and backups"]
    G["Clean up via owner\ncontroller/cloud IaC"]
    H["Verify asset gone and\nbilling stopped/adjusted"]
    A --> B --> C --> D
    D -->|"No"| E
    D -->|"Yes"| F --> G --> H
```

Minimum ticket fields:

```text
resource_id / cloud_asset_id
cluster_id / namespace / PVC/PV/Service UID if present
owner/team/cost_center
last_seen_in_Kubernetes
last_seen_in_cloud
recent_traffic_or_attachment_evidence
estimated_monthly_cost (source + confidence)
retention / legal_hold / DR dependency
cleanup_approval / change_window
verification_time / billing_followup
```

Never delete a cloud disk before knowing **what data resides on it**; never strip finalizers to hide a Kubernetes object before external cleanup is verified.

### 11.4. When a Cloud Resource Survives After the Kubernetes Object Is Deleted

Possible causes:

1. Controller/CSI/cloud controller lacked IAM permissions to delete.
2. Network path to cloud API failed or retries haven't completed.
3. Reclaim policy was intentionally `Retain`.
4. Finalizer was force-removed, orphaning the backend asset.
5. IaC/cloud asset was created manually, unowned by Kubernetes.
6. Deletion propagation, tag updates, or provider reconciliation lag.

Verify the exact **asset ID** and creation/deletion path in every case rather than guessing from PVC/PV names or labels.

### 11.5. When the Kubernetes Object Remains While the Cloud Resource Disappeared

The reverse also occurs:

```text
Kubernetes PVC/PV still references disk.
Cloud disk was deleted outside the cluster.
→ Storage mount fails / PV lost / Pod Pending.
```

This is a data-integrity incident, not a “successful cost saving.” Engage the owner and storage platform to verify restore options and reconcile GitOps/cloud sources of truth.

### 11.6. Tracking Realized Cost Savings

Completing cleanup **does not guarantee** an immediate invoice drop because:

- Billing exports lag.
- Reserved/committed fees do not drop when instances terminate.
- Snapshots/backups may remain billed.
- Shared LBs/nodes keep running for other workloads.
- Cleanup may free node capacity without yet scaling down nodes.

Distinguish:

```text
potential_savings = pre-change estimate
realized_savings  = actual change in cost pool after invoice reconciliation,
                    adjusted for seasonality/traffic and discounts
```

Never report realized savings simply by multiplying `(requests_before - requests_after)` by list price.

## 12. Governing Budgets and Lifecycles With ResourceQuota, LimitRange, and Autoscaling

### 12.1. Quotas Protect Admission Budgets, Not Monetary Budgets

Example:

```yaml
# Illustrative config, DO NOT apply to production.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: dev-resource-budget
  namespace: orders-dev
spec:
  hard:
    requests.cpu: "4"
    requests.memory: "8Gi"
    limits.cpu: "8"
    limits.memory: "16Gi"
    pods: "20"
    requests.storage: "50Gi"
    persistentvolumeclaims: "10"
```

Quotas help prevent a namespace from claiming excessive requests/objects. Still:

- Real node/VM bills can accrue for idle capacity.
- LB/NAT/egress bills can climb without touching CPU request quotas.
- Object storage and external managed services sit outside Kubernetes quotas.
- HPA may try to scale past quota, leaving new Pods rejected at admission.
- A namespace with few Pods can still hold large PVCs or billed network services.

Therefore, combine **billing budget alerts**, resource quotas, and ownership metadata as three independent layers.

### 12.2. LimitRange Helps Govern Defaults Without Replacing Sizing

`LimitRange` can populate default CPU/memory requests/limits when containers omit resources:

```yaml
# Simple example configuration.
apiVersion: v1
kind: LimitRange
metadata:
  name: dev-container-limits
  namespace: orders-dev
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "1"
        memory: "1Gi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
```

Never apply this manifest to a live environment without an owner. Defaults make requests **appear on Pods** even when omitted in Git Deployment templates. If FinOps allocates by requests, changing LimitRange can raise or lower **allocated costs** even though physical usage hasn't changed.

### 12.3. HPA and Rising Replica Counts

Suppose:

```text
One Pod:
  request.cpu = 250m
  request.memory = 256Mi
HPA minReplicas=2, maxReplicas=20
```

When HPA scales from 2 to 20:

```text
CPU requested:
  2 × 250m = 500m
  20 × 250m = 5000m = 5 cores

Memory requested:
  2 × 256Mi = 512Mi
  20 × 256Mi = 5120Mi = 5Gi
```

**HPA desired replicas** does not mean 20 Pods passed admission or scheduled; quotas, node availability, PDBs, and rollout constraints still govern. Cost models must measure **actual running Pods and lifetimes**, never `maxReplicas` multiplied across the whole month.

If HPA adds demand and Cluster Autoscaler provisions new VMs/nodes, **real cloud spend** can rise. If HPA merely fills existing idle node capacity, VM compute bills may stay flat while **allocated costs** shift per requests and policy.

### 12.4. VPA Can Shift Cost Attribution While Replicas Stay Constant

VPA recommends/adjusts `requests.cpu` and `requests.memory` based on usage; when requests rise:

- The scheduler reserves more resources for new/recreated Pods per update mode.
- Request-based cost allocation rises for the workload.
- ResourceQuota can reject Pod updates/recreations.
- The node autoscaler may need extra capacity.
- HPA CPU utilization shifts because the CPU request denominator changed.

Cost records should capture:

```text
resource_request_changed_by
change_timestamp
vpa_update_mode (if applicable)
pod_uid / controller_uid
attribution_method_version
```

Never count a `VPA recommendation` as consumed resources if it hasn't actually been applied to Pods.

### 12.5. PodDisruptionBudget, Priority, and HA Headroom

Node idle capacity can represent **intentional investment**:

- Keeping headroom for node/zone failures.
- PDB/min-availability rules preventing easy Pod eviction.
- Priority classes or taints reserving nodes for critical workloads.
- Dedicated GPU nodes running scheduled/batch shifts.
- Cluster autoscaler scale-down delays or topology constraints.

Thus “idle cost” is not automatically waste. Classify it into:

```text
required_resilience_headroom
reserved_for_future_capacity
autoscaler_scale_down_blocked
oversized_node_or_workload
unattributed_telemetry
```

Only recommend shrinking capacity or changing node classes after understanding why the idle exists.

### 12.6. Spot/Preemptible Nodes and Commitments

Spot/preemptible pricing and availability differ from On-Demand; tie **node instance type/lifecycle and effective rate to time intervals**. When Pods move across node pools, one fixed monthly rate distorts allocations.

Discounts, Reserved Instances, Savings Plans, and CUDs require explicit policy choices:

- Who receives the discount benefit?
- Are commitment fees rolled into node pool rates or held as shared finance costs?
- Are unused commitments reported separately?
- Do terminated nodes still carry commitment obligations?

Never pull public list prices off the Internet and present them as net organizational spend.

### 12.7. Specialized Resources and GPUs

GPUs are typically requested via **extended resources** per node/driver/plugin. Special considerations:

- GPUs may be allocated as whole devices, slices, MIG, or shared per platform.
- Measuring per-workload GPU utilization can be hard when a GPU is shared.
- GPU request count does not equal percentage of time the GPU is actively computing.
- GPU nodes continue accruing bills even when zero Pods are scheduled.
- ResourceQuotas can cap extended resource requests when configured.
- DRA or device-allocation APIs vary across versions and feature gates.

Allocate GPU spend via an explicit policy based on **device occupancy/time/slots or requests**; if GPU telemetry is missing, label it an estimate rather than assuming 100% usage.

### 12.8. Dedicated Node Pools vs. Multi-Tenant Node Pools

**Dedicated node pool:** you can allocate **the entire node cost**—including idle—to the designated team under a capacity reservation agreement if approved.

**Shared node pool:** allocate by workload requests/usage while keeping shared/idle residuals explicit.

Never apply a single requests-only formula across both and call it “fair” without an explicit business policy. On dedicated pools, idle reflects the owner's reserved capacity; on shared pools, idle often belongs to platform headroom.

## 13. Change and Data Governance: Avoiding Misattributed Costs

### 13.1. Who Can Edit Owner/Cost-Center Metadata?

Segregate duties:

| Organizational Role | Appropriate Operational Rights | Mandatory Control |
| --- | --- | --- |
| App team | View showback, propose label/request edits | Cannot reassign cost center to another team without approval |
| Platform | Provision namespaces/policies, manage node pools and integrations | RBAC, GitOps, SLOs, audit |
| Finance/FinOps | Finalize allocation methods and billing reports | Reconciliation, disputes, versioning |
| Security | Audit access, metadata trust, secret exposure | Least privilege, retention, audit |
| Data owner | Approve data/backup/volume deletion | Data classification, legal hold, RPO/RTO |
| SRE/on-call | Mitigate capacity incidents, drift, and cost anomalies | Audited break-glass; never arbitrarily delete data |

If app teams can freely edit all namespace `metadata.labels`, cost-center labels cannot serve as trustworthy financial identities **without additional controls**.

### 13.2. GitOps Source of Truth

Manage as code:

```text
namespace ownership metadata
Deployment/StatefulSet/CronJob Pod template labels
LimitRange and ResourceQuota
HPA/VPA/scheduling/node pool policies
StorageClass/PVC retention policies
Service/Ingress/Gateway ownership
Budget alert thresholds and cleanup policies
```

Yet actual spend comes from **cloud billing**, not Git YAML. Truth has **two sides**:

- Kubernetes/IaC: desired resources, ownership, and policies.
- Cloud billing/inventory: actual live assets and billed spend.

Reconciliation must flag **cross-side drift**, such as a `Retain` PV deleted from a namespace whose cloud disk still exists.

### 13.3. Admission Validation of Metadata

`ValidatingAdmissionPolicy`/CEL, admission webhooks, or platform policies can require:

- Namespaces to carry team/cost-center labels.
- Pod templates to carry standard app/service/owner metadata.
- Production workloads to specify valid requests/limits.
- Ephemeral namespaces to declare approved TTLs/owners.
- Rejecting labels referencing cost centers outside the team's authorization.

Enforcement must check against a **trusted authority** (service catalog, RBAC, namespace owner) rather than trusting self-asserted strings.

Any policy requiring labels on every Pod in a cluster with controller-created Pods must **canary** first; flipping straight to cluster-wide Deny can break Deployments, Jobs, and system Pods.

### 13.4. Retention Controls by Resource Type

| Resource | Available Lifecycle Mechanism | Must Verify |
| --- | --- | --- |
| Job | `ttlSecondsAfterFinished` | Job finished; logs/outputs retained |
| CronJob | History limits + Job TTL if suitably configured | Active Jobs not deleted prematurely |
| Ephemeral Pod | Controller/namespace lifecycle workflow | Not deleted while serving traffic |
| Preview namespace | TTL controller/custom automation | Owner approval, Secrets/PVCs/DBs |
| StatefulSet PVC | `persistentVolumeClaimRetentionPolicy` where supported | Data survival, scale-down semantics |
| PV | `persistentVolumeReclaimPolicy` | Delete/Retain, CSI cleanup, backups |
| Snapshot/backup | Backup platform retention | Legal hold, RPO/RTO, restores |
| LoadBalancer Service | Cloud controller + finalizers | Resource ID and cleanup completion |
| Node pool | Autoscaler/provider node lifecycle | PDB/HA/reservations/commitments |
| Cloud public IP/disk | Provider/IaC lifecycle | External dependencies, charges, access |

No single standard TTL annotation replaces all lifecycle mechanisms in this table.

### 13.5. Ownership Transfer Workflow

Suppose `analytics-prod` moves from Team A to Team B:

1. Define effective timestamp and approvers.
2. Update service-catalog ownership.
3. Update namespace/workload labels via GitOps.
4. Update RBAC, IAM trust, on-call, alert routing, and budget owners.
5. Record the transfer timeline for historical chargeback splits.
6. Verify PVCs, LBs, and external cloud assets also receive updated owner tags/mappings.
7. Re-run reconciliation and publish the updated report version.

Never simply change one label on a Namespace assuming all cloud assets and billing exports automatically follow.

### 13.6. Service Decommission Workflow

A decommission checklist should cover:

```text
1. Business owner sign-off, downstream consumers, DNS/traffic cutover.
2. Backup/data retention/legal hold verification.
3. Deployment/StatefulSet/CronJob/Jobs/Pods cleanup plan.
4. Service/Ingress/Gateway/LB/IP cleanup plan.
5. PVC/PV/CSI volumes/snapshots/backup cleanup plan.
6. Cloud IAM roles, service accounts, Secrets, certificates.
7. Node pool/capacity/autoscaler adjustments, if dedicated.
8. Observability and audit retention.
9. Cloud inventory verification after deletion.
10. Billing export follow-up and realized savings calculation.
```

**Never execute steps 3–7 before approvals and data retention are clear.** Retaining data after stopping the service may still be mandatory.

### 13.7. Controlling Indirect Costs From Logging and Metrics

Aggressive “downsampling” can save observability dollars while erasing data needed to **investigate incidents or reconcile costs**.

For log/metrics pipelines:

- Match retention to operational and compliance value.
- Keep only necessary labels; avoid high cardinality from per-request/user IDs.
- Never log sensitive payloads or credentials for FinOps reports.
- Distinguish ingest-byte fees from long-term storage fees.
- Monitor the collection cost of the cost-monitoring pipeline itself.

A FinOps collector consuming substantial CPU/logs generates spend too; place it in the shared platform pool rather than pretending monitoring is free.

## 14. Runbook: Reconciling Cost Variances and Investigating Cost Spikes

### 14.1. Start With the Right Question

When a dashboard reads “Orders jumped 60% in cost this week,” at least four distinct explanations exist:

1. **Actual cloud spend rose:** higher node counts/VM uptime, LB traffic, storage, or network egress.
2. **Allocation shifted:** requests, labels, or weights changed while total cluster spend barely moved.
3. **Billing adjustment:** credits, discounts, commitment allocations, or retroactive export updates shifted.
4. **Data bug:** duplicate Pod UIDs, lost owner labels, wrong time windows, or missing metrics/pricing data.

Never jump straight to scaling down Pods because a chart spiked. Identify **which financial axis changed** first.

### 14.2. Layered Runbook

```mermaid
flowchart TD
    A["Cost spike / reconciliation gap"]
    B{"Source is actual billing\nor request-based estimate?"}
    C["Billing: filter resource ID,\nusage type, region, credits"]
    D["Allocation: check\nmethod version, weights, owners"]
    E{"Did cloud resource count/time\nactually increase?"}
    F["VMs, LBs, disks, snapshots,\ntraffic, and commitments"]
    G{"Did K8s footprint change?"}
    H["Pod UID/time, HPA/VPA,\nJob/CronJob, quota, requests"]
    I{"Did owner/namespace labels\nchange?"}
    J["Temporal joins, catalog,\nGitOps, group approval"]
    K["Review idle/shared,\nmissing metrics, duplicates"]
    L["Write finding/owner,\nconfirm with finance"]
    A --> B
    B -->|"Billing"| C --> E
    B -->|"Estimate"| D --> G
    E -->|"Yes"| F --> G
    E -->|"No"| K
    G -->|"Yes"| H --> I
    G -->|"No"| I
    I -->|"Yes"| J --> K
    I -->|"No"| K
    K --> L
```

### 14.3. Align Time Windows and Units

Before comparing two charts:

```text
cost_window_start / cost_window_end
UTC vs. accounting timezone
currency and exchange-rate assumptions
gross vs. net cost
invoice vs. provisional estimates
commitments/credits/refunds
selected cost pool
cluster_id/account/project
allocation_method_version
```

A 24-hour UTC report cannot be compared directly to a “local calendar day” report with shifted boundaries. A list-price chart and an effective post-commitment chart do not represent the same thing.

### 14.4. Catching Duplicate Attribution

One Pod appears across multiple objects:

```text
Deployment object
ReplicaSet object
Pod object
HPA targeting Deployment
```

If a report sums **Deployment template × replicas** AND also sums **live Pods**, compute requests are double-counted.

Clean separation:

- Workloads/controllers serve as **owner classification units**.
- Pod UIDs and active intervals serve as **resource observation units**.
- Node/provider resource IDs and billing periods serve as **actual billed units**.
- Each physical cost pool enters the ledger **once**, then gets allocated.

Likewise, a cloud disk referenced by a PVC is **one asset**, not two separate assets just because both a PVC object and a PV object exist.

### 14.5. HPA Scale-Up vs. Label Change?

Two charts:

```text
Orders allocated cost increased.
Total cluster cloud spend stayed flat.
```

Possibilities:

- Orders added Pods onto existing idle node capacity.
- Another team reduced requests, shifting proportional shares.
- Labels/cost centers updated, shifting attribution between teams.
- Allocation weights/method changed.

Never call this “cloud cost increased” when the cloud invoice didn't grow. It is an **allocation shift** or **usage redistribution**.

### 14.6. Node Pool Spend Rises While Pods Stay Flat

Check:

- Newly provisioned VMs/nodes sitting mostly empty due to taints/affinity.
- Raised node-group min size for capacity buffers or SLOs.
- Autoscaler blocked from scaling down by PDBs, DaemonSets, local storage, or topology.
- Changes in instance class, region, discounts, or Spot/On-Demand lifecycle.
- Worker nodes lingering after workloads were deleted.
- Metrics collector blind spots on system workloads.

Lowering node min capacity can jeopardize HA; involve SRE/on-call and capacity planning rather than Finance alone.

### 14.7. Storage Spend Rises Without New PVCs

Hypotheses:

- Existing PVCs were expanded.
- Snapshot retention grew.
- Backups/object storage grew.
- Storage tier/IOPS/throughput changed.
- Orphaned disks accumulated under `Retain` reclaim policy.
- Workload write amplification or log retention grew.
- Billing adjustments or historical backfills landed.

Audit actual storage assets and backup retention; never delete PVs/PVCs based solely on PVC counts.

### 14.8. Network Spend Rises While CPU Stays Steady

Network egress can climb from:

- Cross-zone or cross-region calls.
- Traffic routing over the public internet instead of private endpoints.
- Retry storms and larger response payloads.
- Load balancer data processing.
- NAT gateway data transfer.
- CDN/cache misses or data pipeline exports.

CPU/memory requests do not predict cloud-billed network bytes. Correlate cloud network billing/flow logs with app traffic rather than blaming the highest-CPU Pod for all egress.

### 14.9. Owner Label Missing After Deploy

When a Pod carries `app.kubernetes.io/name` yet lacks a cost center:

1. Check Deployment/StatefulSet/Job `spec.template.metadata.labels`.
2. Check namespace owner and allowed-team mapping.
3. Check whether Helm/Kustomize/GitOps templates placed the label on the right field.
4. Check platform admission mutation/validation if configured.
5. Trace `ownerReferences`, Pod UID, and the service catalog.
6. Record the timestamp when the mapping was verified; never backdate arbitrarily.

A collector displaying `unknown` is a signal to fix metadata, not a reason to assign the first team seen in the namespace.

### 14.10. Missing Metrics for Short-Lived Jobs

If a Job runs 10 seconds under a 60-second scrape interval, it may yield **zero usage samples**. Handle via:

- Job duration and controller events.
- Requested resource-hours as an explicitly labeled proxy.
- Higher-frequency scraping/retention where business value warrants it.
- Workflow execution records or batch job metrics if available.
- Tagging `estimated`; never recording workload cost as $0.

For frequent Jobs, aggregate by **`Job UID`/`CronJob owner`** rather than per-Pod names to prevent metric series explosion.

### 14.11. Invoice Rises Because Commitments/Credits Changed

Example:

```text
Last month node gross spend = $100, credit = -$30, net = $70.
This month gross spend = $100, credit = $0, net = $100.
```

Net spend jumped `$30` with **zero change in VM usage**. Never blame an application team simply because their labels occupy most of the nodes.

Finance/FinOps must decide whether credits/commitments adjust workload effective costs or sit as account-level adjustments.

### 14.12. What Must a Cost Incident Finding Include?

A strong finding:

```text
What changed?
  - Cost pool / actual vs. allocated / time window / currency
Why did it change?
  - Resource IDs, Pod UID, owner change, autoscaling, billing adjustment
Evidence:
  - Kubernetes + metrics + cloud billing timestamps
Confidence:
  - High/Medium/Low and missing evidence
Impact:
  - Spend, SLOs, capacity, data retention, cross-team allocations
Action:
  - Owner, due date, approval, safe rollback
Verification:
  - Billing reconciliation and post-change service health
```

Never report **“saved X USD”** before actual infrastructure deprovisioning and post-change billing/commitment reconciliation confirm it.

## 15. Analytical and Decision Scenarios

### 15.1. Namespace Has Prod Pods With GPUs Yet No Owner Labels

**Context:** namespace `ml-prod` runs GPUs and PVCs, yet owner and cost-center labels are blank.

**Risk:** expensive GPU compute lacks clear accountability; during an incident nobody knows who approves scaling down or deleting disks.

**Action:** trace via service catalog, GitOps commit authors, RBAC audits, and cloud assets. Until verified, mark `unknown` and open a remediation ticket; never dump everything onto the platform team if another group owns the service.

### 15.2. Deployment Renamed While Old Pods Drain

**Context:** a team renames a Deployment during a release while old Pods drain gradually.

**Risk:** keying by Deployment name splits one service into two or drops costs of old Pods.

**Action:** attribute by Pod UID/time and stable service-catalog ID; map both controller versions to the same service once evidenced.

### 15.3. HPA Scales Out for a 30-Minute Peak

**Context:** Pod count rises from 5 to 20 for half an hour, then drops.

**Wrong:** multiplying `20 Pods × request × 24h` for the whole day.

**Right:** integrate each Pod across its actual `start_time`/`end_time` and active request intervals; check whether the node autoscaler actually launched VMs. Remember HPA desired replicas can exceed Ready Pods if quotas/capacity blocked scaling.

### 15.4. Node Pool Has High Idle Yet Teams Are Billed 100%

**Context:** a shared node pool has 60% unallocated resource cost. Finance splits 100% across two teams by requests without publishing the rule.

**Risk:** teams cannot distinguish request inefficiency from platform HA buffers; chargeback disputes erupt.

**Action:** separate the idle pool first; if policy charges idle back to teams, publish the formula, version, approvals, and impacts. Evaluate bin-packing and scale-down before calling idle “waste.”

### 15.5. Deployment Deleted Yet LoadBalancer Still Exists

**Context:** the app Deployment was deleted, while a `LoadBalancer` Service remains in the namespace.

**Risk:** LB/IP/processing charges continue with zero endpoints.

**Action:** check Service owner, DNS/routes/dependencies, approval, and cloud LB ID. If formally decommissioned, clean up via the owning controller/IaC and confirm in billing afterward. Never delete a Service shared by other workloads.

### 15.6. StatefulSet Scaled to 0 Yet PVCs/PVs Remain

**Context:** StatefulSet `ledger` is scaled down while PVCs remain retained per data policy.

**Risk:** storage bills continue while Pod-only cost views show zero.

**Action:** keep owner charge records for the PVC/PV/cloud disk alongside retention reasons; review expiry and backup sign-offs. Never label assets “trash” just because Pod count is 0.

### 15.7. `Retain` PV After Namespace Deletion

**Context:** namespace was deleted, leaving a `Released` PV holding its cloud disk.

**Risk:** orphaned disk still holds data and lacks an active Kubernetes owner.

**Action:** link historical PVC/PV UID and cloud disk ID, data classification, and retention policy; delete only once owner/storage security confirm. Track cloud charges until deprovisioned.

### 15.8. Snapshots Created by an External Backup System

**Context:** zero Kubernetes `VolumeSnapshot` objects exist, yet a cloud backup service stores snapshots.

**Risk:** Kubernetes-only inventories miss them while backup spend climbs.

**Action:** reconcile external backup/cloud inventories and billing independently rather than relying solely on the `VolumeSnapshot` CRD. Honor legal holds and restore requirements.

### 15.9. Pod Repeatedly `OOMKilled` and Restarting

**Context:** CPU/memory requests stay constant while the app restarts repeatedly due to low memory limits.

**Risk:** request-based cost looks flat while service quality craters and retries spike logs/egress.

**Action:** review app memory, limits, QoS, SLOs, restart counts, and metrics; never brag about “cost efficiency” just because resource requests look small.

### 15.10. VPA Raises Requests Yet Node Bill Hasn't Changed

**Context:** VPA raises an app's memory request from 256Mi to 512Mi; Pods still fit on existing nodes.

**Outcome:** request-based cost allocation to the app rises while the provider VM invoice stays flat.

**Action:** report this as **reallocation of reserved capacity**, monitoring the autoscaler/node pool when real scaling occurs. Do not claim actual cloud spend jumped due to VPA alone.

### 15.11. Two Teams Share One Ingress/Gateway

**Context:** a shared L7 load balancer handles 90% Orders requests and 10% Payments requests.

**Options:** split shared LB by request count, bytes, reserved capacity, or 50/50—each shifts numbers. For network egress, bytes/route may fit better than request count when payload sizes differ.

**Action:** pick a rule matching the real cost driver, publish and check metric coverage, and never count the same LB twice.

### 15.12. GPU Node Sits Empty for 8 Hours

**Context:** a dedicated GPU node stays provisioned for scheduled training runs yet sits idle overnight.

**Action:** check training windows, reservations/commitments, node warm-up times, and deadlines. Evaluate autoscale-to-zero if safe; if kept running for SLOs, licensing, or HA, classify it as **planned idle** under a clear owner budget.

### 15.13. Resource Expired Yet Annotation Triggered No Cleanup

**Context:** a preview namespace has `finops.example.invalid/expires-at` set to yesterday, yet Pods are still running.

**Action:** check whether automation enforces that annotation; check exceptions, owner, data retention, and notification schedules. Never claim Kubernetes “has a broken TTL” when only passive metadata exists.

### 15.14. Invoice Dropped While Traffic Also Dropped

**Context:** weekly node spend dropped $100, yet traffic requests fell 80%.

**Warning:** efficiency may not have improved at all. Check unit cost per successful request, SLOs, utilization, and autoscaler behavior against demand-normalized baselines.

### 15.15. Cloud Credits Expired

**Context:** net bill jumped 40% while VM counts and usage stayed steady.

**Action:** separate gross vs. net cost and credit line items. Never tell app teams to delete workloads before confirming billing adjustments.

### 15.16. Missing Metrics Server Causes Dashboard to Assign $0 to a Job

**Context:** Job finished faster than the scrape interval.

**Risk:** missing usage is mistaken for zero usage; spend is under-attributed.

**Action:** use Pod/Job durations and requests as a low-confidence proxy, improve collection for critical workloads, and preserve `unallocated` integrity.

### 15.17. Cost-Center Label Changed at Period End

**Context:** cost center A switched to B on the 28th, and the dashboard applied the latest label to the whole month.

**Action:** temporally join ownership history; split spend by `valid_from`/`valid_to`; if closed books need correction, post approved adjustments rather than silently overwriting history.

### 15.18. Namespace Hosts Apps From Two Teams

**Context:** namespace `shared-apps` holds both A and B.

**Risk:** namespace-only allocation bills the entire namespace to one owner. Furthermore, anyone permitted to create Pods in a shared namespace may leverage ServiceAccounts with extra rights unless guardrails exist.

**Action:** use workload-level attribution + service catalog; consider splitting namespaces for security and cost clarity; enforce RBAC/admission controls over ServiceAccount usage.

### 15.19. No Real Node Cost Pool Yet Estimator Shows $100

**Context:** a dashboard prices VMs using public list prices without discounts or credits.

**Action:** label it `estimated_list_cost`, never actual. Only call it effective cost once backed by billing exports/contracts and discount-allocation rules.

### 15.20. Lowering Requests Cuts Allocatable Usage Without Dropping Node Count

**Context:** teams right-size CPU requests; idle cost rises while node count stays unchanged.

**Action:** do not claim immediate cash savings. Inspect packing, autoscaler scale-down eligibility, node-group min capacity, and node teardown delays; confirm realized savings only when the cloud bill drops accordingly.

### 15.21. ResourceQuota Blocks New HPA Pods

**Context:** HPA targets 30 replicas while hard CPU request quota fits only 20 Pods.

**Action:** inspect HPA events, ReplicaSet `FailedCreate`, quota `used/hard`, and node capacity; conduct capacity planning and approvals rather than “deleting ResourceQuota.” Cost models must count only actual Pods over their lifetimes.

### 15.22. Cloud Disk Deleted Outside Kubernetes

**Context:** disk spend dropped yet StatefulSet Pods fail to mount volumes.

**Risk:** data loss / outage cost far outweighs storage savings.

**Action:** restore from backup per runbook, reconcile PV/PVC/cloud inventory, block IaC drift, and audit the cloud actor; never treat this as successful cleanup.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Larger `requests.cpu` always makes the cloud charge more.” | Node-billed compute can stay flat; request-based attribution shifts without always changing actual spend. |
| “`kubectl top` is a Pod's cost invoice.” | It shows recent usage samples, not cloud billing. |
| “CPU limit = 1 means the Pod consumes 1 core continuously.” | Limits cap runtime bursts; usage must be measured. |
| “`ResourceQuota` is a USD budget per namespace.” | Quotas cap resource quantities/objects, not dollars. |
| “`LimitRange` blocks all cloud costs.” | It checks per-object min/max/defaults; it does not cap egress, LBs, or managed services. |
| “Once a Pod is deleted, all related costs drop to zero.” | PVCs, PVs, LBs, snapshots, backups, VMs, and commitments can keep billing. |
| “Scaling a StatefulSet to 0 always deletes its PVCs.” | Retention policies can keep PVCs and disks alive. |
| “A `Retain` PV deletes its cloud disk when the PVC vanishes.” | `Retain` is designed to preserve backend assets and data. |
| “Deleting finalizers always resolves orphans.” | It skips cleanup and leaves cloud assets billing as orphans. |
| “A snapshot without a Pod is garbage data.” | It may exist for valid retention, DR, or legal holds. |
| “The namespace's current owner is B, so all last month belonged to B.” | Requires ownership history and temporal joins. |
| “Namespace labels automatically copy down to Pod labels.” | Not automatic; Pod templates must declare them or admission must inject them. |
| “Pod name is stable enough as a billing key.” | Pod UID and active intervals are safer across recreations and name reuse. |
| “A 4-replica Deployment bills 4 fixed Pod names all month.” | Replicas, replacements, and time intervals change constantly. |
| “Permissions to edit `cost-center` labels don't matter.” | Can skew chargeback; requires trust and access controls. |
| “100% of costs must be forced onto teams.” | Idle, shared, and unknown should remain separate when evidence/rules are lacking. |
| “Sum of allocations matching invoice proves every team's total is right.” | Owner mappings, allocation methods, and data quality still matter. |
| “Missing CPU metrics means a Pod used 0 CPU.” | Telemetry/scraping may simply miss short-lived Jobs. |
| “Internal core-hour rates are direct cloud unit prices.” | They are often derived models splitting node VM bills. |
| “$100 billed node plus $70 CPU allocation = $170.” | If CPU allocation is a slice of the $100 node bill, never double-count it. |
| “Idle resources are always waste to delete immediately.” | May reflect HA headroom, commitments, or platform overhead. |
| “Deleting a Kubernetes Node object stops cloud billing.” | Node pool / VM lifecycles must be managed properly via the provider. |
| “HPA `maxReplicas=20` means 20 Pods are always billed.” | Measure actual Pods over time across scaling and scheduling. |
| “Higher VPA recommendations mean real usage climbed.” | Recommendations are not actual usage and may not even be applied. |
| “One `kubectl top` check suffices for monthly chargeback.” | Needs historical coverage, timestamps, and invoice reconciliation. |
| “A LoadBalancer in `ingress-controller` belongs to one team's bill.” | Often serves multiple teams and needs shared allocation. |
| “Exporting every Pod label to Prometheus is free.” | High cardinality/retention drives real cost and information leakage risk. |
| “Deleting a service and seeing 0 Kubernetes resources means realized savings.” | Reconcile cloud asset IDs, invoices, and retained items. |
| “Today's billing export is finalized for the period.” | Exports lag and receive retroactive credits/usage adjustments. |
| “Showback and chargeback are the same thing.” | Showback informs; chargeback executes financial accountability requiring strict governance. |
| “Public cloud list prices suffice for financial chargeback.” | Effective cost depends on contracts, discounts, credits, and accounting rules. |
| “`expires-at` automatically deletes Kubernetes resources.” | Metadata only; requires safeguarded automation/controllers. |
| “RBAC denying read access means a resource doesn't exist.” | Distinguish missing permissions from resource absence. |
| “Lowering CPU requests cuts bills immediately.” | Node pools must actually reduce billed capacity/uptime for cash savings in node-billed models. |
| “Assign `unknown` cost centers to Platform to keep reports clean.” | Keep them unattributed, investigate, and assign only with evidence. |

## 17. Checklist: Reconciliation, Ownership, Lifecycle, and Cost Allocation

### 17.1. Ownership and Metadata

- [ ] Every namespace has an approved owner/team and cost center, or is marked shared.
- [ ] Workloads carry `app.kubernetes.io/name`, `part-of`, `component`, and stable service-catalog IDs where appropriate.
- [ ] PodTemplates contain labels needed for Pod-level attribution, not just Deployment metadata.
- [ ] Financial governance labels/annotations contain no credentials or PII.
- [ ] Owner/cost-center values are validated against trusted sources rather than trusting any actor's edits.
- [ ] RBAC/admission/GitOps restrict who can modify owner labels and namespace ownership.
- [ ] Distinguishes current owner from **historical owner across validity timestamps**.
- [ ] Pod UID, namespace UID, and node/cloud resource IDs captured wherever possible.
- [ ] `ownerReferences` resolved accurately from Pods to ReplicaSets/Deployments or Jobs/CronJobs.
- [ ] Missing or conflicting owners reported separately rather than assigned by guesswork.

### 17.2. Resources and Time

- [ ] CPU `m` converted accurately to cores; `Mi/Gi` converted accurately to GiB.
- [ ] Requests, limits, usage, node capacity, and allocatable stored as **distinct fields**.
- [ ] Pod-level resources, init containers, native sidecars, and overhead follow exact version semantics.
- [ ] Pod resource-time uses actual active intervals rather than multiplying an end-of-month snapshot.
- [ ] HPA desired replicas are never mistaken for live running Pods.
- [ ] VPA recommendations are never mistaken for applied requests or live usage.
- [ ] ResourceQuota and LimitRange recorded as **admission constraints**, not USD budgets.
- [ ] Node pool instance types, lifecycles, and price rates carry validity windows.
- [ ] Metric coverage / scrape intervals handle short-lived Jobs or mark proxy estimates explicitly.
- [ ] Missing samples are never turned into zero usage or zero cost.
- [ ] All time windows use UTC or explicitly converted accounting timezones.

### 17.3. Cost Pools and Reconciliation

- [ ] Cloud billing export captures account/project/subscription, resource ID, currency, and period.
- [ ] Distinguishes actual billed/effective cost from list-price/estimated cost.
- [ ] Node VM bills are never double-counted alongside CPU/memory allocations carved from those nodes.
- [ ] A PVC/PV/cloud disk sharing one asset is never counted as multiple independent cost lines.
- [ ] Dedicated LBs, IPs, and storage mapped to owners with verifiable evidence.
- [ ] Shared ingress, monitoring, control plane, and networking follow approved allocation rules.
- [ ] Idle/unallocated separated clearly rather than stuffed arbitrarily onto teams.
- [ ] Discounts, credits, commitments/refunds, and adjustments handled consistently.
- [ ] `allocation_method_version` and effective dates tracked across formula updates.
- [ ] Verified invariant: `allocated + idle + unattributed + adjustments = billed cost pool`.
- [ ] Reconciliation gaps, attribution confidence, and data freshness surfaced clearly.
- [ ] Realized savings reported only after cloud assets and billing exports confirm them.

### 17.4. Lifecycle and Cleanup

- [ ] Preview namespaces/Jobs have explicit owners, retention, and expiry workflows.
- [ ] Expiry annotations have enforcing controllers/automation or are marked informational—**never assumed auto-deleting**.
- [ ] Deployment deletions check external Services/Ingresses/Gateways outside controller chains.
- [ ] StatefulSet `persistentVolumeClaimRetentionPolicy` and PVC ownership reviewed before scale-down/deletion.
- [ ] PV `reclaimPolicy`, CSI finalizers, and actual cloud disk cleanup verified.
- [ ] VolumeSnapshots, backups, legal holds, and RPO/RTO reconciled.
- [ ] Lingering public IPs, cloud LBs, and NAT/private endpoints inventoried.
- [ ] Node autoscaler/min size, PDB/HA buffers, and commitments evaluated before cutting compute.
- [ ] Never force-remove finalizers or delete PVCs/PVs/disks when ownership or data retention is unclear.
- [ ] Deprovisioned cloud assets carry verification timestamps and billing follow-up.
- [ ] Orphan candidates go through tickets, owners, approvals, and rollbacks—never blind heuristic auto-deletion.

### 17.5. Security and Operations

- [ ] Lab and investigation commands use read-only namespaces and RBAC when no edits are needed.
- [ ] Never request `cluster-admin` to read quotas/metrics for reporting.
- [ ] Never export Secrets, tokens, kubeconfig keys, or full Pod env values to FinOps dashboards.
- [ ] Cost collectors pull only necessary metadata to prevent high cardinality and customer-data leaks.
- [ ] Teams view cost data scoped to their authorized boundaries.
- [ ] Billing exports and cost databases have clear owners, retention, encryption, and access audits.
- [ ] SLOs and availability reviewed alongside right-sizing or scale-down proposals.
- [ ] GitOps drift detection spans both Kubernetes and external cloud resources.
- [ ] Runbooks cover cost spikes, billing mismatches, owner disputes, and decommissioning.
- [ ] Post-cleanup checks verify app health, data retention, and cloud invoice adjustments.

## 18. Self-Check Questions

1. How does a resource request differ from resource usage?
2. Does a 500m CPU limit mean a container consumes 500m continuously?
3. When a cloud bills VMs/nodes by uptime, does lowering CPU requests guarantee an immediate cloud bill drop?
4. Why is `ResourceQuota.requests.cpu` not a USD budget cap?
5. How do `LimitRange` and `ResourceQuota` complement each other?
6. Which cost pools can keep accruing spend after a Pod is deleted?
7. Which cloud resources can a `LoadBalancer` Service provision?
8. Why must you maintain a mapping table linking Service UIDs to cloud LB IDs?
9. Does deleting a Deployment automatically delete all PVCs and LBs for that application?
10. What cost implication does `persistentVolumeReclaimPolicy: Retain` carry?
11. Does a `Delete` reclaim policy guarantee a cloud disk vanishes instantaneously during failures?
12. When a StatefulSet scales to 0, are PVCs guaranteed to be deleted?
13. Can VolumeSnapshots and external backups have lifecycles separate from PVCs?
14. Why shouldn't you force-remove a finalizer with an unknown owner?
15. Does an `expires-at` annotation automatically trigger deletion in standard Kubernetes?
16. Which resource type does Kubernetes `ttlSecondsAfterFinished` apply to?
17. Why don't CronJob history limits replace storage retention for exported files?
18. Can a node running zero app Pods still incur costs? Why?
19. Is idle node cost always waste you should immediately delete?
20. What are the three main cost-pool categories to separate before allocating?
21. Why is `Pod UID` more reliable than `pod.name` in cost history?
22. Why are ownership history and temporal joins needed instead of current namespace labels?
23. If a Deployment carries a team label yet its Pod template does not, do Pods automatically inherit that label?
24. Who should be permitted to edit `cost-center` labels affecting chargeback?
25. Can a single-team namespace and a multi-team shared namespace use the exact same owner fallback rule?
26. A Pod requests 500m CPU for 2 hours—how many core-hours is that?
27. A Pod requests 256Mi memory for 2 hours—how many GiB-hours is that?
28. Why are `Gi` and `G` memory units not identical?
29. Node cost $1.20/hour, CPU weight 60%, 8 allocatable cores: what is the internal CPU rate?
30. For that same node, memory weight 40%, 32Gi: what is the internal memory rate?
31. Workload A requests 2 cores and 4Gi for 10 hours—what is its node allocation under those rates?
32. Workload B requests 1 core and 8Gi for 10 hours—what is its allocation?
33. If the node pool costs $12 over 10 hours, how much idle/unallocated remains after A and B?
34. Add Orders LB $2, Payments PVC $1, and shared monitoring $3 split 50/50: what does each team get?
35. Why don't you add the $12 node bill on top of the $2.40 + $2.10 allocations?
36. If policy charges back the $7.50 idle proportionally by allocation, what must be published?
37. What different questions do request-weighted allocation and usage-weighted allocation answer?
38. Is a single `kubectl top` sample enough for monthly chargeback?
39. Does missing CPU usage on a 10-second Job mean it consumed zero CPU?
40. Does `kube-state-metrics` automatically supply post-discount cloud invoices?
41. Does a cloud billing export inherently know Pod UIDs and Kubernetes owners?
42. Why use `node providerID` or cloud VM IDs when joining cost pools?
43. When cloud billing exports lag, what status must reports display?
44. What must `allocated + idle + unattributed + adjustment` reconcile against?
45. Does total allocated matching the invoice prove every team's owner mapping is right?
46. How do showback and chargeback differ?
47. If a team changes cost centers mid-month, who owns spend prior to the change date?
48. When HPA scales from 5 to 20 Pods for 30 minutes, why shouldn't you multiply 20 Pods across 24 hours?
49. When VPA raises CPU requests while Node count stays unchanged, is the actual cloud compute bill guaranteed to rise?
50. If ResourceQuota blocks new HPA Pods, can spend be billed based on `maxReplicas`?
51. Why do GPU nodes need dedicated attribution instead of treating GPU requests like CPU cores?
52. Is a cloud disk without a matching cluster PVC automatically an orphan safe to delete?
53. Is a Service with zero endpoints yet an external cloud LB always safe to delete immediately?
54. When network egress climbs while CPU requests stay flat, which sources should you inspect?
55. An expiring cloud credit raises the net bill—does that prove workloads consumed more?
56. Why include observability pipeline costs in shared platform pools?
57. Which conditions must be verified before claiming realized savings after cleanup?
58. Why prefer audited owner mappings over trusting Pod-supplied labels alone?
59. What are two reasons not to auto-delete expired namespaces based purely on an annotation?
60. Which resource groups and approvals must a minimal decommission runbook verify?

### 18.1. Suggested Answers

1. Request is declared/reserved capacity for scheduling; usage is live consumption measured at runtime.
2. No; 500m is a CPU cap, while live usage depends on load.
3. No; nodes may still be billed for uptime—cash bills drop only when billed capacity/uptime or usage-billed services change.
4. ResourceQuota caps quantities/objects in a namespace, not cloud dollar prices.
5. LimitRange enforces per-object defaults/min/max; ResourceQuota caps aggregate resources/objects.
6. PVCs/PVs/disks, snapshots/backups, LBs/IPs, egress, nodes, commitments, and related managed services.
7. External load balancers, forwarding resources, IPs, and network processing depending on provider.
8. To link the exact Kubernetes resource to billing lines and backend cleanup.
9. No; each type has independent lifecycles, `ownerReferences`, and external cleanup paths.
10. Data/backends are preserved, so storage charges can continue.
11. No; controller/CSI/IAM/network/finalizer issues can fail or delay deletion.
12. No; retention policies may preserve PVCs.
13. Yes, backup/snapshot backends and policies run independently.
14. Doing so can skip cleanup, stranding external assets as unowned orphans.
15. No; dedicated automation/controllers are required.
16. Finished `Job` objects managed by the TTL controller.
17. Job object retention does not manage files/object storage written by the Job.
18. Yes; clouds can still bill provisioned VMs/GPUs and commitments.
19. No; it may be HA buffers, DR, SLO headroom, or intentional reservations.
20. Direct, shared, and idle/unallocated.
21. UIDs distinguish object lifecycles across recreations and name reuse.
22. Owners can transfer mid-period; latest-label joins distort past periods.
23. Not automatically; PodTemplate labels must be explicitly declared or mutated.
24. Owners/platform/finance via RBAC, admission, GitOps, and approval workflows.
25. Not always; shared namespaces require workload-level attribution.
26. `0.5 core × 2h = 1 core-hour`.
27. `0.25Gi × 2h = 0.5 GiB-hour`.
28. `Gi` is binary, `G` is decimal.
29. `$1.20 × 0.60 / 8 = $0.09/core-hour`.
30. `$1.20 × 0.40 / 32 = $0.015/GiB-hour`.
31. `2×10×0.09 + 4×10×0.015 = $2.40`.
32. `1×10×0.09 + 8×10×0.015 = $2.10`.
33. `$12.00 - $2.40 - $2.10 = $7.50`.
34. Orders `$5.90`, Payments `$4.60`, idle `$7.50`, total `$18`.
35. Because allocations are **pieces of** the $12 node bill, not extra charges on top.
36. Idle allocation rule, method version, recipients, effective date, and approvals.
37. Who reserved capacity vs. who consumed measured resources.
38. No; it is one recent sample and lacks historical coverage.
39. No; missing metrics need confidence-tagged proxies/estimates.
40. No; `kube-state-metrics` exposes object state, not real invoices.
41. Not by default; requires Kubernetes-to-cloud ID mappings.
42. Stable identities avoid mismatches when instances/nodes recreate or rename.
43. `estimated`/`preliminary`/`finalized`, data freshness, and source.
44. The selected actual/effective billed cost pool for the exact same period and currency.
45. No; teams could still be misattributed or internally misbalanced if errors cancel out.
46. Showback creates visibility; chargeback enforces audited financial accountability.
47. Per `valid_from`/`valid_to` ownership history, spend prior to transfer belongs to the prior owner where evidenced.
48. Use actual Pod lifetimes and intervals rather than multiplying peak count across the whole day.
49. Not necessarily; it may merely reallocate reserved capacity within existing nodes.
50. No; count actual Pods over their active intervals and real cloud cost pools.
51. Device sharing/MIG, GPU node pricing, utilization, and idle differ from CPUs.
52. No; it may be held under retention, DR, backups, or a controller failure.
53. Not necessarily; inspect DNS, traffic, owners, shared dependencies, and maintenance.
54. Cloud network billing, flow logs, LB/NAT metrics, and app traffic.
55. No; gross usage may be flat while credits changed.
56. Observability consumes real compute, storage, and ingest spend.
57. Real deprovisioning, billing adjustments, commitments, traffic/SLO health, and elapsed billing time.
58. Self-declared labels can be modified to shift bills; ownership needs provenance.
59. Production/retained data may exist or owners may have pending renewals/approvals; safeguards are essential.
60. Business sign-off, traffic/DNS, workload controllers, Services/LBs/IPs, PVCs/PVs/backups, IAM, nodes, auditing, and billing follow-up.

## Summary

**Kubernetes cost reconciliation requires more than summing CPU/memory requests.** A reproducible report connects **owner identities and ownership history**, **Pod/resource UIDs across time**, **requests/usage/allocatable metrics**, **cloud asset IDs**, and **billing exports**. Requests measure reserved capacity; usage drives optimization; ResourceQuota/LimitRange enforce guardrails; and only **cloud billing/contracts** reveal actual charges per cost pool.

When allocating, separate **direct costs**, **shared overhead**, **idle/unallocated**, and **unknown-owner items**, publish approved versioned methods with confidence flags, and verify **`allocated + residual = cost pool`**. The 10-hour example spanning nodes + LB + PVC + monitoring totaled **$18.00**, allocating **$5.90 to Orders**, **$4.60 to Payments**, and **$7.50 idle/unallocated**; all figures are **hypothetical exercises**, not real cloud pricing.

Costs can continue after apps shut down because **`Retain` PVCs/PVs, snapshots, LoadBalancers, IPs, node capacity, and financial commitments** carry independent lifecycles. Always manage **owners, lifecycles, retention, expiry, finalizers, cloud inventories, and cleanup approvals**—never delete resources just because zero Pods appear right now. In safe operations, a cost optimization succeeds only when **workloads still meet SLOs, data remains protected, and savings are verified against real invoices and deprovisioned capacity**, rather than relying solely on request-based projections.
