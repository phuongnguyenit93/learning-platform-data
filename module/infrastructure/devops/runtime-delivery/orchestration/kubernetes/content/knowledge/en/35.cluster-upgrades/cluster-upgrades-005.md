# Testing Upgrades in a Verification Environment with Representative Workloads

## 1. Why Must You Test an Upgrade Before Modifying a Real Cluster?

Upgrading Kubernetes involves more than changing the versions of `kube-apiserver` and `kubelet`. A cluster also includes CNI, CSI, CoreDNS, kube-proxy or an equivalent dataplane mechanism, ingress/gateway, admission webhooks, CRDs/operators, autoscalers, observability systems, and stateful workloads. These components have their own version support schedules and dependencies.

If an upgrade command reports success yet afterward a Pod is stuck `Pending`, a PVC fails to attach, or a webhook rejects new Deployments, then **the upgrade has not met operational objectives**. Likewise, a Deployment retaining enough replicas while every request to the new version runs several times slower is still an issue that must be caught before production.

In the **Cluster Upgrades** chapter of the Kubernetes module, the goal is to build a verification environment (*staging/pre-production*) sufficiently representative of production, run a suite of representative workloads, and clearly measure compatibility, availability, and convergence toward **desired state** before and after upgrading.

**Learning outcomes:** After this lesson, you will be able to:

1. Define upgrade scope and the compatibility matrix requiring verification.
2. Select representative workloads for Deployments, StatefulSets, DaemonSets, Jobs/CronJobs, HPAs, Services, storage, RBAC, and admission.
3. Establish baselines for cluster health and application experience; design measurable pass/fail criteria.
4. Execute a checkpointed upgrade verifying scheduling, networking, volumes, probes, rollouts, and voluntary disruptions.
5. Produce an evidence-based *go/no-go* decision report and fallback plan rather than inferring readiness from a `Ready` status alone.

## 2. How Does a "Representative Workload" Differ from a Test Pod?

A single `nginx` Pod starting successfully only proves one slice of the container execution path. It does not validate StatefulSet synchronization, dynamic volume provisioning, PDBs during node drains, RBAC permissions, webhooks, or HPAs. A **representative workload** is a set of scenarios capable of exercising the critical technical paths production actually relies on.

| Representative Group | Examples Needed in the Lab | Risk Tested |
| --- | --- | --- |
| **Stateless API** | Multi-replica Deployment + Service + readiness/liveness/startup probes | RollingUpdate, endpoints, networking, zero/low downtime |
| **Stateful application** | StatefulSet + PVC, or test database with its own backup | CSI attach/mount, persistent data, startup ordering |
| **Short-lived tasks** | Job and CronJob | Job creation API, schedules, service accounts, image pulls |
| **Per-node agents** | CNI/log/monitoring DaemonSet or simulated agent | Pods on new nodes, runtime version, tolerations |
| **Autoscaling** | Deployment + HPA with active metrics API | Resource metrics, scale-out/scale-in, reconciliation latency |
| **Scheduling and policy** | Pods with requests/limits, affinity, taints/tolerations, PDB | Scheduler, drains, admission, quotas |
| **Network traffic** | HTTP/gRPC, DNS, ingress/gateway, NetworkPolicy, TLS | Service discovery, CNI/dataplane, north–south/east–west |
| **Permissions and extensions** | Active ServiceAccounts/RBAC, CRDs, operators, and webhooks | Authorization, API conversion, admission, reconciliation |
| **System observability** | Sample logs, Events, metrics, traces, and alerts | Fast fault detection and no signal loss after upgrade |

You do not need to duplicate every production application. Pick a **minimal sample** representing each risk mechanism: if you run stateful workloads, test persistence; if you use NetworkPolicies, test both allowed and blocked traffic; if you rely on CRDs/operators, test those directly.

### 2.1. Sample by Risk Instead of Pod Count

A service with 200 replicas that are all identical stateless HTTP Pods from one template may only need a few replicas with an appropriate traffic profile. Conversely, a single-replica StatefulSet using a specialized CSI driver requires deeper testing due to high data and attach/detach risk.

Ask:

- Which workloads have **low RTO/RPO**, critical data, transactions, or continuous traffic?
- Which workloads use **soon-to-be-removed APIs**, feature gates, custom CNI/CSI/ingress, or third-party operators?
- Are there **PodDisruptionBudgets**, topology spread constraints, quotas, affinity rules, taints, and specialized node pools?
- Are there **slow-starting workloads** requiring startup probes, init containers, secret/projected volumes, or service mesh sidecars?
- Are there **batch/CronJobs**, cross-namespace calls, and external service dependencies?

Samples should be diverse enough to expose defects while remaining repeatable with identical inputs and evaluation criteria.

## 3. Defining Scope and Upgrade Path

Before preparing the test environment, define **source → target** and what actually changes.

```text
Environment: staging
Source Kubernetes: v1.X
Target Kubernetes: v1.(X+1) — illustrative notation only
Control plane: kube-apiserver, controller-manager, scheduler, etcd (if self-managed)
Nodes: kubelet, kube-proxy (if used), container runtime, OS image
Add-ons: CNI, CSI, CoreDNS, ingress/gateway, metrics-server
Extensions: CRDs, operators, admission webhooks
Workloads: images, Helm charts/Kustomize, PDBs, HPAs, NetworkPolicies, PVCs
```

Do not treat `v1.X` literally as runnable values. A **supported upgrade path** depends on source/target versions, provider, tooling, removed APIs, and current *version skew* policy. Specifically, never assume you can skip multiple minor versions arbitrarily; always consult official Kubernetes and distribution docs at upgrade time.

### 3.1. Compatibility Matrix to Verify

| Component | Which Vendor/Doc to Consult | How to Verify in Staging |
| --- | --- | --- |
| Control plane, kubelet, and kube-proxy | Version skew policy, upgrade order | Verify actual API/node versions and workloads |
| Etcd | Supported version, quorum, snapshot/restore | Measure health/quorum, sequential upgrade plan |
| CNI/dataplane | Target Kubernetes support, kernel/OS, network policies | DNS, cross-node/cross-namespace, policies, traffic |
| CSI/storage backend | Kubelet/CSI API support, volume expansion/snapshots | PVC provisioning, mount, write/read, rescheduling |
| CoreDNS | Compatible version/add-on and Corefile config | Service DNS, external DNS, query latency |
| Ingress/Gateway/Load balancer | Controller release, API objects, and TLS | Routing, health probes, certificates, 4xx/5xx |
| Admission webhooks | AdmissionReview versions, TLS, `failurePolicy`, timeouts | Create/update sample objects and observe admission |
| CRDs/operators | `served/storage` versions, conversion webhooks, controller images | List/create/reconcile custom resources |
| Autoscaling/monitoring | Metrics API, Custom/External Metrics APIs, adapters | `kubectl top`, HPA scaling, dashboards, and alerts |

**Record explicit status per row:** `Supported` (with doc/test evidence), `Needs upgrade`, `Blocked`, or `Unknown`. "No error messages seen" is not proof of compatibility if the relevant execution path was never triggered.

### 3.2. Auditing Deprecated or Removed APIs

Kubernetes may remove legacy resource API versions or change default behaviors between releases. For every manifest actually managed by GitOps/Helm:

- Inspect `apiVersion`, deprecated fields, and used feature gates.
- Inspect **rendered manifests**, not only chart source values; a chart can emit different resources per environment values.
- Inspect live resources in the cluster and CRDs created by operators.
- Run **server-side dry run** against the target API, then perform real create/update operations on verification objects because dry run does not execute the full controller lifecycle.
- Observe admission webhooks and conversion webhooks; a webhook failure can block new Pod creation even while older Pods keep running.

Example:

```bash
kubectl --context staging get --raw /version
kubectl --context staging api-resources

# Test only with manifests rendered and reviewed in staging.
kubectl --context staging --namespace upgrade-test \
  apply --dry-run=server -f rendered-test.yaml
```

`rendered-test.yaml` is an illustrative filename and must exist beforehand. Dry-run sends requests to the API Server/admission; depending on whether webhooks declare side effects, requests may be rejected. **A passing dry-run does not prove the scheduler, CSI, or application will run properly.**

## 4. Designing a Sufficiently Similar Verification Environment

Do not copy production mechanically; preserve the **characteristics that drive upgrade risk**.

| Attribute | Desired Similarity Level |
| --- | --- |
| Kubernetes/distribution | Same distribution, upgrade path, API configuration, admission |
| Node pools | Same OS/architecture, runtime, kubelet, kernel/CNI mode when possible |
| Control plane/etcd | Same HA topology or faithful simulation of quorum/failover constraints |
| Network | CNI, kube-proxy/eBPF mode, DNS, ingress/gateway, NetworkPolicy |
| Storage | Same CSI driver/StorageClass/access mode/volume topology |
| Security | RBAC, Pod Security Admission, service accounts, webhooks/policies |
| Add-ons | Same family/compatible versions of metrics, autoscalers, log/trace agents |
| Workload manifests | Same Deployment/StatefulSet/PDB/HPA/probe patterns and key feature flags |
| Load profile | Intentionally scaled-down traffic, concurrency, replica count, and I/O characteristics |

For instance, if production spans three availability zones while staging has only one, tests cannot prove *topology spread* and zone failover. If production uses a network filesystem while staging uses `hostPath`, tests do not validate CSI attach/detach. Record differences as **evidence limitations**, rather than assuming they are harmless.

### 4.1. Test Data Must Be Safe

- Use **synthetic/dummy** data or properly anonymized data per approved process; never copy production Secrets into a lab.
- Use test tokens and accounts with least privilege; isolate real external APIs from test traffic.
- If external systems are needed, use sandboxes or fake dependencies replicating relevant latency/error behavior.
- Test PVCs must have separate backups/snapshots and lifecycles; never share production data volumes for failure testing.
- Lab logs, metrics, traces, reports, and screenshots must also contain no credentials.

Never use staging to test an operation whose effects could bleed into production via shared databases, queues, secret stores, or network routes.

## 5. Designing Verification Workloads and a Test Matrix

A balanced verification suite typically combines **smoke tests**, **functional/integration tests**, **disruption tests**, and **sustained-load tests**.

### 5.1. Business–Infrastructure Test Matrix

| ID | Workload/Path | Minimum Test | Pass Criteria |
| --- | --- | --- | --- |
| T01 | 3-replica API Deployment | HTTP success via Service, rolling update | All replicas Ready, error rate and p95 within preset thresholds |
| T02 | Startup/readiness/liveness | Controlled slow startup, readiness endpoint | Traffic routed only when Ready, no spurious restarts |
| T03 | PDB + drain | Evict a Pod in staging | Respects `minAvailable`/`maxUnavailable`, workload recovers |
| T04 | Scheduler | Pods with requests, affinity, tolerations | Scheduled onto valid Nodes; Events explain any Pending state |
| T05 | Network/DNS | Service DNS, cross-node, cross-namespace, ingress | Routing, TLS, and NetworkPolicy enforced properly |
| T06 | StatefulSet + PVC | Write checksum, restart/reschedule Pod, read back | No data loss/corruption; attach/mount works properly |
| T07 | Job/CronJob | Create Job, run expected completions, use ServiceAccount | Completes properly, no stuck Jobs |
| T08 | HPA | Increase test load, observe scale-out/scale-in | Metrics available, replica count adjusts per policy |
| T09 | RBAC/PSA/webhooks | Allowed and denied requests | Allow/deny behaves accurately, no admission timeouts |
| T10 | CRDs/operators | Create custom resource, observe reconciliation | Conditions converge, no conversion errors |
| T11 | Nodes/add-ons | New Node Ready, DaemonSets created | Agents/CNI/CSI present and functioning |
| T12 | Observability | Collect logs, Events, metrics, traces, sample alert | Signals intact with accurate timestamps |

You can extend this to match real applications—such as certificate rotation, private registry image pulls, GPU Pods, service mesh mTLS, or `ReadWriteOncePod` volumes. **Never collapse everything into a single "Pod Running" result.**

### 5.2. Result Recording Conventions

For each test case, record `TEST_ID`, source/target versions, manifest commit, image digest, namespace, UTC timestamp, command or tool used, evidence, and status `PASS/FAIL/BLOCKED/NOT_RUN`. A test that **cannot run** because staging lacks matching failure domains or storage must be recorded as `BLOCKED` with reason; never mark it `PASS`.

Define acceptance thresholds **before running**. For example, "HTTP 5xx does not exceed baseline beyond agreed threshold" is a requirement template; concrete numeric thresholds must be set by operations from service SLOs and test variance.

## 6. Representative Workload Example: Deployment, Service, and PDB

This example illustrates a three-replica stateless API. **The image is a placeholder** and must be replaced with a test image exposing `/ready` and `/health` on port 8080 before applying.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: upgrade-echo
  namespace: upgrade-test
spec:
  replicas: 3
  selector:
    matchLabels:
      app: upgrade-echo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: upgrade-echo
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: upgrade-echo
      containers:
        - name: api
          image: registry.example.test/upgrade-echo:replace-with-tested-image
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          startupProbe:
            httpGet:
              path: /health
              port: http
            failureThreshold: 30
            periodSeconds: 2
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: upgrade-echo
  namespace: upgrade-test
spec:
  selector:
    app: upgrade-echo
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: upgrade-echo
  namespace: upgrade-test
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: upgrade-echo
```

**Points to observe:**

- `RollingUpdate` tests controller creation/termination of Pods according to `maxSurge`/`maxUnavailable`.
- Startup probe provides initialization time before liveness/readiness checks take over normally. Readiness determines whether a Pod is added to ready endpoints.
- PDB `minAvailable: 2` governs **voluntary evictions** such as `kubectl drain`; PDB **does not block** Pod losses from node failure, crashes, or controller rollouts.
- `topologySpreadConstraints` with `ScheduleAnyway` is a soft preference, not a hard guarantee of spread; outcomes also depend on eligible Node counts.
- `requests` test scheduling; `limits` help test throttling/OOM under controlled load, though destructive load must not be run in shared clusters.

After substituting the image and creating the lab namespace per procedure, you can inspect:

```bash
kubectl --context staging -n upgrade-test get deployment,service,pdb
kubectl --context staging -n upgrade-test get pods -l app=upgrade-echo -o wide
kubectl --context staging -n upgrade-test rollout status deployment/upgrade-echo
kubectl --context staging -n upgrade-test describe pdb upgrade-echo
```

You must also observe HTTP requests through the Service using a test traffic generator; `rollout status` succeeding only indicates the controller reached rollout completion, not that the business API serves properly.

## 7. Stateful Workloads: Verifying Data Across Restarts and Rescheduling

For StatefulSets or PVC-backed apps, design a clear **data verification sequence**:

1. Write a test file/record on the staging volume; record transaction ID and checksum or verification value.
2. Confirm initial reads from the expected Pod and volume.
3. During the node upgrade per runbook, perform eviction/rescheduling **in the lab** when supported by the volume/access mode.
4. Wait for the PVC to attach/mount and the app to become Ready once the Pod returns.
5. Read back the file/record, checking checksum, schema version, and transaction result.
6. Repeat for workloads requiring volume expansion, snapshots/restores, or `ReadWriteOncePod` if production uses them.

Read commands:

```bash
kubectl --context staging -n upgrade-test get statefulsets,pods,pvc -o wide
kubectl --context staging -n upgrade-test describe pvc <test-pvc>
kubectl --context staging -n upgrade-test describe pod <stateful-pod>
kubectl --context staging -n upgrade-test get events --sort-by=.metadata.creationTimestamp
```

**Distinguish scope of proof:** PVC `Bound` indicates a volume is bound; it does not prove data is uncorrupted, filesystem space remains, write permissions are valid, or I/O meets SLOs. Tests must perform real reads/writes on a **test volume**, checking CSI Events and latency metrics where available.

Never force-reschedule a production database or alter real volume owners/permissions to manufacture a test. For databases, read/write verification must respect transactions/replication and use the application's own integrity tools.

## 8. Verifying Networking, Services, and API Access

During upgrades, CNI, kube-proxy/eBPF, CoreDNS, or ingress failures may appear only when new Pods spin up or move to another Node.

### 8.1. Traffic Directions to Test

| Path | Verification |
| --- | --- |
| Pod → Service in same namespace | Service DNS resolves, Ready endpoints receive traffic |
| Pod → Service in different namespace | FQDN and NetworkPolicy allow traffic as designed |
| Pod on Node A → Pod/Service on Node B | Cross-node dataplane functions |
| External → ingress/Gateway/LB | Routing, TLS, 4xx/5xx, health checks stable |
| Pod → sandboxed external dependency | DNS, egress rules, TLS, timeouts/retries |
| Client → Kubernetes API endpoint | kubeconfig, TLS trust, API readiness, and latency |
| Traffic that **must be blocked** | NetworkPolicy still denies prohibited paths after upgrade |

Do not just `curl` a ClusterIP once. Testing cross-node, through ingress, and against deny policies uncovers issues in different data paths. Tools inside test containers can be `curl`, `wget`, `nslookup`, or app clients; pick from available images rather than bloating minimal production images.

### 8.2. Questions When 503 or Timeouts Occur

- Does the Service selector match Pod labels? Does EndpointSlice contain Ready endpoints?
- Did the new Pod receive an IP, functioning CNI agent, and valid routes?
- Is CoreDNS Ready, resolving properly for namespace/search domains and upstreams?
- Did NetworkPolicy behavior change due to a different CNI version/mode?
- Are the ingress controller, certificates, LB health checks, and connection draining accurate?
- Does the new Pod use a different TLS trust store or sidecar version?

Inspect state:

```bash
kubectl --context staging -n upgrade-test get service upgrade-echo -o yaml
kubectl --context staging -n upgrade-test get endpointslices \
  -l kubernetes.io/service-name=upgrade-echo -o wide
kubectl --context staging -n kube-system get pods -o wide
kubectl --context staging -n upgrade-test get networkpolicy
```

Depending on the distribution, the dataplane may not use kube-proxy; check the actual plugin rather than assuming from component names.

## 9. Verifying Scheduling, Drains, PDBs, and Node Lifecycle

Upgrading workers usually involves moving Pods off old Nodes or replacing Nodes with new images. Exact steps and reversibility depend on managed node groups, kubeadm, and infrastructure.

### 9.1. Before Draining

```bash
kubectl --context staging get nodes -o wide
kubectl --context staging describe node <worker-test>
kubectl --context staging get pods -A -o wide \
  --field-selector spec.nodeName=<worker-test>
kubectl --context staging -n upgrade-test get pdb -o wide
kubectl --context staging get events -A --sort-by=.metadata.creationTimestamp
```

Inspect Node `Ready`, taints, capacity/allocatable, Pod requests, and special Pods. A PDB applies strictly to Pods matching its selector; a wrong selector leaves workloads unprotected, whereas an overly strict PDB with too few replicas blocks drains.

### 9.2. In the Lab, Testing Controlled Disruption

The commands below **modify cluster state**; use only when testing is authorized, capacity is sufficient, and data is safeguarded:

```bash
# Example on a worker Node dedicated to testing.
kubectl --context staging cordon <worker-test>

# Verify PDBs and Pod movability beforehand.
kubectl --context staging drain <worker-test> \
  --ignore-daemonsets \
  --timeout=10m

# Once the node is ready, on the target version, and verified:
kubectl --context staging uncordon <worker-test>
```

`drain` can be blocked by Pods without controllers, PDBs, volume attach/detach, or slow Pod shutdowns. It does not delete standard DaemonSet Pods when `--ignore-daemonsets` is set. **Do not blindly add** `--force`, `--disable-eviction`, or `--delete-emptydir-data` just to force the command through: those flags alter workload protections or discard ephemeral data.

Do not run multiple drains concurrently if the cluster only has capacity and PDB headroom for one Node under maintenance at a time. After each Node drain/upgrade, confirm workload stability before moving to the next Node.

### 9.3. Verifying Schedulability

Verify Pods moved to other Nodes, images are right, resource requests are met, DaemonSet agents appear on the new Node, and Pods are Ready. If a Pod is `Pending`:

```bash
kubectl --context staging -n upgrade-test get pods -o wide
kubectl --context staging -n upgrade-test describe pod <pending-pod>
kubectl --context staging describe node <candidate-node>
```

An `Insufficient cpu` Event compares **requests against allocatable**, not instantaneous CPU usage; `untolerated taint` and volume/topology constraints require separate investigation. Low `kubectl top` values do not guarantee the scheduler can place more Pods.

## 10. Verifying HPA, Metrics API, and Autoscaling

Kubernetes can upgrade successfully while HPA stops scaling because the metrics adapter is incompatible or fails to collect data from new Pods.

### 10.1. Pre-/Post-Upgrade Read Commands

```bash
kubectl --context staging top nodes
kubectl --context staging -n upgrade-test top pods
kubectl --context staging -n upgrade-test get hpa -o wide
kubectl --context staging -n upgrade-test describe hpa <test-hpa>
```

If `Metrics API not available` appears, inspect Metrics Server/Resource Metrics API, permissions, TLS, and networking. A failing `kubectl top` **does not imply** workload CPU is high or low.

### 10.2. Autoscaling Test

1. Use the staging traffic generator to ramp requests gradually within defined limits.
2. Record CPU/memory usage, `requests`, HPA current/desired replicas, Pod Pending/Ready, and application latency.
3. Verify HPA receives metrics, increases replicas when scaling criteria are met, and the scheduler has capacity for new Pods.
4. Ramp traffic down cleanly and observe scale-in per stabilization window/policy.
5. Compare error rate, p95 latency, and Service endpoint health throughout replica changes.

HPA resource CPU utilization is computed relative to **CPU requests**, not total Node CPU percentage. For custom/external metrics, test the corresponding adapter; Prometheus scraping an application metric does not automatically mean HPA can read it.

## 11. Verifying RBAC, API Extensions, and Admission

### 11.1. Allowed and Denied Permissions

The test suite needs at least one allowed action and one denied action using a test service account identity. Example authorization check (without creating new objects):

```bash
kubectl --context staging auth can-i get pods \
  -n upgrade-test \
  --as=system:serviceaccount:upgrade-test:upgrade-reader

kubectl --context staging auth can-i delete secrets \
  -n upgrade-test \
  --as=system:serviceaccount:upgrade-test:upgrade-reader
```

The account running `kubectl` must have appropriate impersonation privileges if `--as` is used; otherwise an impersonation error differs from an RBAC `no`. `auth can-i` tests one specific authorization decision and does not replace real workload and admission tests.

### 11.2. CRDs, Webhooks, and Operators

If production uses custom resources, test:

- `kubectl get` and updating sample resources via `served` API versions.
- Conversion webhooks when CRDs have multiple versions; test both reads and writes.
- Mutating/validating webhooks, CA bundles, `timeoutSeconds`, and `failurePolicy`.
- Operator reconciliation toward desired state; confirm conditions/events and child resources created.
- Pod Security Admission and other security policies do not inadvertently block current releases.

**Important:** successfully listing a CRD does not prove the operator controller is healthy; observe resources converging to desired conditions.

If a webhook breaks, `apply --dry-run=server` or new resource creation can time out or get rejected while pre-existing Pods continue running. Include this check before changing production.

## 12. Capturing a Pre-Upgrade Baseline

The baseline must be captured while staging is on the **source version** with workloads ready. Without a baseline, it is hard to distinguish upgrade-induced latency from normal test variance.

| Category | Metrics or Evidence | How It Is Used |
| --- | --- | --- |
| API/control plane | `/readyz`, request success/latency, etcd quorum if self-managed | Confirms cluster can reconcile |
| Nodes | Versions, Ready/Pressure, allocatable, runtime/CNI | Before/after comparison and new node pools |
| Workloads | Desired/available replicas, restarts, Pending, PDBs | Tracks rollout and eviction impact |
| Application | RPS, error rate, p50/p95/p99 latency, queue lag | Quantifies user experience |
| Networking | DNS resolution, ingress errors, cross-node latency | Detects dataplane changes |
| Storage | PVCs, attach/mount Events, read/write latency, checksums | Detects data and performance defects |
| Autoscaling | HPA metrics, desired/current replicas | Confirms scaling still works |
| Security/extensions | RBAC allow/deny, admission, CRD conditions | Verifies API/extension compatibility |
| Observability | Targets UP, logs/metrics/traces reaching backends | Prevents losing visibility post-upgrade |

### 12.1. Read-Only Collection Commands

```bash
kubectl --context staging get --raw='/version'
kubectl --context staging get --raw='/readyz?verbose'
kubectl --context staging get nodes -o wide
kubectl --context staging get pods -A -o wide
kubectl --context staging -n upgrade-test get deployments,statefulsets,daemonsets,jobs,cronjobs
kubectl --context staging -n upgrade-test get pdb,hpa,pvc
kubectl --context staging get events -A --sort-by=.metadata.creationTimestamp
```

Read permissions depend on RBAC. `get events -A` can return large volumes of Events with infrastructure metadata; filter by namespace/time range as needed. If a managed cluster restricts visibility into control-plane components, use provider-published health/metrics.

### 12.2. Baselines Must Include Measurable Load

Record the traffic profile and load generator version, for example:

```text
Test suite: upgrade-smoke-v3
Flows: GET /catalog, synthetic POST /orders, gRPC inventory, queue consumer
Concurrency: 20, 50, 100 (stepped ramp)
Duration per step: 10 minutes
Dataset: synthetic-dataset-2026-11
Metrics: request success, p95 latency, throughput, CPU, memory
```

Numbers here are lab examples, **not default thresholds**. Choose load levels reflecting real system concurrency, request sizes, and I/O ratios. When staging is smaller than production, analyze at proportional load and document extrapolation limits.

## 13. Checkpointed Upgrade Test Workflow

### 13.1. Overview of Stages

```mermaid
flowchart TD
  A["Lock scope, versions,<br/>compatibility matrix"] --> B["Build representative staging<br/>and representative workloads"]
  B --> C["Baseline + smoke/integration<br/>on source version"]
  C --> D{"Baseline passed?"}
  D -->|No| X["Fix staging/tests first"]
  D -->|Yes| E["Backup/checkpoint and<br/>upgrade control plane"]
  E --> F{"API, etcd, controllers<br/>pass gate?"}
  F -->|No| STOP["Halt, capture evidence,<br/>recover per runbook"]
  F -->|Yes| G["Upgrade add-ons/nodes<br/>sequentially per compatibility"]
  G --> H["Re-run full test suite:<br/>app, network, storage,<br/>RBAC, autoscaling"]
  H --> I{"SLO, functional,<br/>safety, and data gates pass?"}
  I -->|No| STOP
  I -->|Yes| J["Compare, sign off<br/>go/no-go for production"]
```

Not every distribution uses the exact same add-on and node order. The **actual order** must come from release and provider docs: some add-ons must upgrade before, during, or after the control plane. The diagram shows checkpoint logic and does not replace product runbooks.

### 13.2. Stage 0 — Preparation and Stop Triggers

Before acting, verify:

- Source/target versions, upgrade path, and CRI/CNI/CSI/ingress/operator support matrices are cross-checked.
- Staging cluster is isolated from production; verify current endpoints/kubeconfig.
- Baseline is `PASS`, test datasets, traffic models, and test scripts work.
- For self-managed: etcd backup/snapshot and restore procedure rehearsed in isolation; needed docs/certificates stored securely.
- Operational permissions, owners, maintenance window, escalation contacts, and stop criteria.
- List of stateful workloads/PDBs/single-replica Pods that could stall drains or lose ephemeral data.

If the baseline already shows crashing Pods, mount errors, or SLO-breaching service latency, do not run an upgrade test to guess the cause; resolve or document pre-existing issues before proceeding.

### 13.3. Stage 1 — Upgrading the Control Plane in Staging

In self-managed environments, upgrade **one control-plane node at a time** per release/distribution docs, preserving etcd quorum and API availability within agreed SLOs. On managed Kubernetes, use the provider upgrade flow and monitor exposed endpoints/status.

After each checkpoint, verify:

```bash
kubectl --context staging get --raw='/readyz?verbose'
kubectl --context staging get --raw='/version'
kubectl --context staging get nodes -o wide
kubectl --context staging -n upgrade-test get deployments -o wide
```

If self-managing etcd, verify leader/quorum/latency with approved tooling and privileges. **An open API TCP port does not prove etcd still has quorum.** When a checkpoint fails, halt further upgrades rather than risking additional quorum members.

### 13.4. Stage 2 — Add-ons, Workers, and Workload Tests

Proceed per your compatibility matrix:

1. Upgrade/sync add-ons in supported order; verify CNI/CSI/DNS/metrics/ingress readiness.
2. Upgrade or replace small groups of Nodes, draining each Node within PDB and capacity allowances.
3. On upgraded Nodes, check kubelet/runtime versions, `Ready` condition, taints, allocatable capacity, and DaemonSet agents.
4. Re-run traffic/integration tests after each group and evaluate errors, latency, and PVC operations.
5. Advance to the next batch only when every gate passes on the prior batch.

"Kubelet version changed" proves only one step and is not sufficient to declare a Node safe for all workloads.

## 14. Defining Pass/Fail Criteria and Decision Gates

There is no universal p95 or error-rate threshold for all clusters. Operations should define gates from **real SLOs, baselines, and risk budgets**.

| Gate | Example Criteria to Define Upfront | On Failure |
| --- | --- | --- |
| **G0 — Preflight** | Compatibility matrix has zero blockers; baseline healthy | Do not begin upgrade |
| **G1 — API/etcd** | API endpoint usable, readiness checks pass, etcd holds quorum | Halt control-plane upgrade, triage |
| **G2 — Node/add-on** | Target Nodes Ready, CNI/CSI/DNS functioning, no long-stuck Pods | Halt node/add-on rollout |
| **G3 — Functional** | T01–T12 pass or explicit exceptions approved | Fix issue, re-run tests |
| **G4 — SLI/Performance** | Error rate, p95/p99, throughput within service bounds | Investigate regression, hold production approval |
| **G5 — Data safety** | Checksum/transaction tests pass, no data loss/corruption | Halt, preserve evidence and data |
| **G6 — Operational** | Monitoring, alerts, audit, runbooks, and recovery available | Do not deploy to production |

Illustrative quantitative criteria **only showing how to write them**, not imposed on all systems:

```text
Measured under standardized load profile and time window.
HTTP success rate: >= 99.9% during steady state (if specified by test SLO)
p95 latency: <= 1.2x baseline at the same concurrency
Data checksum: 100% match across verification set
Unscheduled test Pods: 0 after defined convergence window
API/etcd: zero quorum loss during rolling upgrade
```

Statistical thresholds require sufficient request volume and observation duration. A brief multi-second spike during a Node drain may fit within an approved error budget, whereas a single data-loss event is a critical failure even if HTTP p95 looks normal.

### 14.1. Pre-Production Approval Gate

When a test case is `BLOCKED` because staging lacks matching topology/resources, the report must explicitly list the **unverified scope** and compensating controls (controlled production canary, official compatibility verification, staging improvements). Never mark an untested feature green.

## 15. Observing and Comparing Before vs. After Upgrade

Beyond application dashboards, compare control-plane, scheduler, node, and volume metrics across matching durations, environments, and loads.

### 15.1. Illustrative PromQL Queries

Assuming Prometheus scrapes the right metrics/labels:

```promql
# Available replicas below desired count in test namespace
kube_deployment_spec_replicas{namespace="upgrade-test"}
-
on(namespace, deployment)
kube_deployment_status_replicas_available{namespace="upgrade-test"}
```

```promql
# Container restarts increasing over 15 minutes per Pod
sum by (pod) (
  increase(kube_pod_container_status_restarts_total{
    namespace="upgrade-test"
  }[15m])
)
```

```promql
# Example application p95 latency (classic histogram, in seconds)
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="upgrade-echo"
    }[5m])
  )
)
```

Metric names from kube-state-metrics and application metric names/labels can vary by library version and scrape config. Do not assume Prometheus or these exact metrics exist in every cluster. `increase` on restart counters has caveats when Pods are deleted/recreated; cross-check logs, Events, and new Pod UID timestamps.

### 15.2. Measurements to Archive

| Stage | Evidence to Save |
| --- | --- |
| Pre-upgrade | Baseline metrics, node/API/add-on versions, manifests, image digests, Events |
| After control plane | API readiness/latency, etcd health, controller/scheduler activity |
| After add-ons | CNI/DNS/CSI/ingress target health, network and volume checks |
| After each node batch | Node Ready, evicted/Ready Pods, DaemonSets, PDBs, HPAs |
| After full tests | Pass/fail for T01–T12, p95/p99, success rate, checksums |
| After soak window | Metric trends, delayed issues, logs/traces, and alerts |

Never compare the p95 of 100 requests in staging against the p95 of millions of requests in production to conclude latency impact is identical. Keep load profiles and sample sizes representative when comparing before vs. after.

## 16. Scenario 1: API Server Upgraded, Legacy Admission Webhook Fails

**Illustrative context:** target API Server is Ready and new Nodes are `Ready=True`. However, a newly created Deployment repeatedly fails because an operator's admission webhook does not respond.

**Evidence:**

```text
kubectl apply:
  Error from server (InternalError):
  failed calling webhook ... context deadline exceeded

Existing Pods: still Running
New Deployments: cannot create new objects or updates rejected
API /readyz: passing
```

**Key lesson:** core API paths still work, yet admission extensions can block specific requests. Running only `kubectl get nodes` misses this failure entirely.

**Verification workflow:**

1. Inspect webhook logs/metrics and certificates; check Service, Endpoints/EndpointSlice, and DNS/NetworkPolicy between API Server and webhook.
2. Check operator release compatibility and supported admission API/webhook behavior on target Kubernetes.
3. Test creating/updating reviewed sample resources in the lab namespace; test both `mutating` and `validating` paths.
4. Update or reconfigure the webhook per vendor guidance in staging, re-test, and archive evidence.
5. Mark `PASS` only when controllers create workloads and reach desired state—not merely when `/readyz` is green.

Never disable all validating webhooks in production as a "skip error" workaround without analyzing security/policy risk.

## 17. Scenario 2: StatefulSet Stable Pre-Upgrade, PVC Fails to Mount After Reschedule

**Illustrative context:** single-replica StatefulSet `ledger` uses a specialized CSI driver. The Pod ran fine on the old Node; during worker upgrade and rescheduling, the new Pod remains stuck in `ContainerCreating`.

**Evidence:**

```text
PVC: Bound
Pod Event: FailedMount / CSI mount operation timeout
New Node: Ready=True
CSI node plugin: not Ready or driver incompatible with new kubelet
HTTP service: timing out because StatefulSet has not recovered
```

**Differential checks:**

1. Check CSI DaemonSet/Controller versions, Pods on the new Node, logs, and Events by timestamp.
2. Cross-check the CSI/kubelet support matrix and volume access mode permissions.
3. Inspect volume attachments/topology; never delete PVCs/PVs to "free" them without understanding data persistence mechanics.
4. After fixing the driver or compatible config in staging, reschedule per approved procedure and verify **data checksums**.
5. Check app latency/transaction health after recovery; Pod Ready is insufficient if data was just lost or corrupted.

**Conclusion:** a representative PVC-backed workload is mandatory whenever production uses persistent storage, because stateless HTTP Pods cannot uncover post-upgrade CSI breakages.

## 18. Failure Handling Sequence and Rollback Limits

For cluster upgrades, **rollback is rarely as simple as swapping a Deployment image**. Kubernetes/distributions enforce version skew constraints, API conversions, and etcd data changes; several providers **do not support downgrading the control plane** after an upgrade.

When a gate fails:

1. **Halt** the next upgrade wave; preserve Node and component versions/states at the moment of detection.
2. **Isolate**: is it API/etcd, add-on, kubelet/runtime, extension, or workload? Collect logs, Events, metrics, traces, versions, and timestamps.
3. **Prioritize service recovery** using tested runbook actions—such as reverting a faulty add-on, shifting workloads back to a healthy node pool, or applying supported manifest fixes.
4. **Never ad-hoc downgrade** control plane/etcd or restore an etcd snapshot onto a live cluster. Restoring etcd is a disaster recovery operation affecting cluster desired state and requires accounting for out-of-band data, RPO, and RTO.
5. Once root cause is fixed in staging, re-run **all affected test suites**; if a shared layer like CNI/CSI/admission changed, re-run both smoke and integration suites.
6. Update the compatibility matrix report and declare `NO-GO` if unresolved failures remain or no sufficiently safe recovery plan exists.

On managed Kubernetes, rely on node pool rollback/replacement mechanisms and provider-supported versions. Never assume every managed cluster lets you revert to a previous minor version.

### 18.1. Distinguishing Three Types of Changes

| Change Type | Typical Rollback Mechanism | Limits |
| --- | --- | --- |
| Application manifest | Roll back release/image/manifest | Data migrations may be irreversible |
| Node pool / worker image | Spin up old-version pool and shift Pods cleanly | CSI, PDBs, scheduling, local data, cost |
| Control plane/etcd | Dedicated support procedure or disaster recovery | Downgrades not supported by default; state risks |

Your "rollback plan" must match the change type and be rehearsed beforehand—not merely listed as a checkbox item.

## 19. Verification Report Template

```text
Upgrade rehearsal ID: K8S-STG-UPG-2026-11
Owner / reviewer: <responsible-team>
Cluster/context: staging
From version → target version: <source-version> → <target-version>
Distribution / provider: <name-and-version>
Control plane / etcd topology: <stacked|external|managed>
Node OS/runtime/CNI/CSI/CoreDNS: <versions>
Source manifests / Helm chart commit: <commit-or-digest>
Synthetic data set: <dataset-id>
Traffic test profile: <profile + duration + concurrency>
Baseline captured at UTC: <timestamp>
Upgrade checkpoints (UTC): <list>

Test results:
  T01 Deployment/Service/PDB: PASS | FAIL | BLOCKED
  T02 Probes/startup: PASS | FAIL | BLOCKED
  T03 Drain/eviction: PASS | FAIL | BLOCKED
  T04 Scheduling: PASS | FAIL | BLOCKED
  T05 Networking/DNS/Ingress: PASS | FAIL | BLOCKED
  T06 StatefulSet/PVC: PASS | FAIL | BLOCKED
  T07 Job/CronJob: PASS | FAIL | BLOCKED
  T08 HPA/metrics: PASS | FAIL | BLOCKED
  T09 RBAC/admission: PASS | FAIL | BLOCKED
  T10 CRD/operator: PASS | FAIL | BLOCKED
  T11 Node/DaemonSet: PASS | FAIL | BLOCKED
  T12 Observability: PASS | FAIL | BLOCKED

Application SLI before/after:
  RPS, success rate, p95/p99, queue lag: <measurements>
Data integrity: <checksum/transaction outcome>
Known differences from production: <list + impact>
Failures / exceptions / unresolved risk: <findings>
Recovery plan and tested restoration: <evidence>
Evidence links: <internal access-controlled URLs>
Decision: GO | NO-GO | CONDITIONAL
Approver and date: <approval>
```

When logging evidence, include UTC timestamps, Cluster UID/context, image digests, and Pod UIDs as needed; never include tokens, private keys, Secret values, or user data in reports. If any tests are `BLOCKED`, document which capabilities remain untested and who owns remediation.

## 20. Pre-Production Upgrade Approval Checklist

| Question | Expected Evidence |
| --- | --- |
| Is the version upgrade path supported? | Version-skew policy and matching distribution docs |
| Have deprecated/removed APIs been audited? | Manifest/CRD/webhook inventory and target API test results |
| Does staging mirror production's primary risks? | Difference matrix and documented extrapolation limits |
| Did the source-version baseline pass? | Metrics, traffic profile, health, and workload results |
| Were control plane/etcd verified at checkpoints? | Readiness, quorum, API error/latency, leaders/controllers |
| Are Nodes, CNI, CSI, CoreDNS, and ingress compatible? | Versions, node readiness, traffic/volume tests |
| Do Deployment/Service/Pod probes function? | Ready replicas and SLI thresholds met |
| Were PDBs and drains tested? | Clean evictions, preserved availability, Pod recovery |
| Did stateful workloads retain data without loss/corruption? | Read/write, checksum, and transaction tests |
| Do HPA and Metrics API work? | `kubectl top`, HPA metrics, and replica scaling |
| Do RBAC, admission, and CRDs/operators work? | Positive/negative auth and reconciliation tests |
| Are logs, Events, metrics, and traces intact? | Dashboards/alerts and post-upgrade queryability |
| Are stop triggers and tested recovery plans ready? | Runbooks, owners, rollback limits |
| Were results reviewed and approved? | `GO/NO-GO` report with transparent exceptions |

## 21. Key Takeaways

A successful Kubernetes upgrade rehearsal must prove that **the control plane continues reconciling**, **nodes and add-ons remain compatible**, **representative workloads continue serving requests**, **data remains uncorrupted**, and **operational mechanisms such as PDBs, HPAs, RBAC, networking, storage, and observability still behave properly**.

Start with a risk matrix, build a representative staging environment, capture a baseline, upgrade through checkpoints, and re-run tests with explicit pass/fail thresholds. Mark untested capabilities `BLOCKED`, halt when acceptance limits are breached, and maintain layer-appropriate recovery plans. This ensures production upgrade decisions rest on evidence rather than merely seeing the new version in `kubectl get nodes`.
