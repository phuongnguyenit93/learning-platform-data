# Resource Requests, Limits, and Replica Planning

## Objectives and Scope

Kubernetes can recreate a Keycloak Pod when one fails, but does not by itself guarantee enough serving capacity while waiting for recovery. Requests set too low can cause scheduling to misrepresent real load. Limits set too tight can trigger CPU throttling or out-of-memory kills. A replica count sufficient for normal days can still fall short when a node or zone is lost.

This lesson in the **Kubernetes Deployment** chapter helps you:

- Distinguish requests, limits, and actual usage.
- Select CPU/memory from workload mix, cold starts, and latency targets.
- Calculate replica counts for steady state, N-1, zone loss, and maintenance.
- Coordinate replica counts with topology spread, PDBs, rollouts, and dependency budgets.
- Use HPA in line with Keycloak Operator capabilities without two controllers fighting over replicas.
- Verify plans through scheduling, load, failover, and recovery tests.

Examples illustrate Keycloak serving portals, APIs, and machine clients for the learning platform. Content focuses on general security infrastructure without delving into language- or framework-specific tuning. All numeric figures are illustrative assumptions for analysis, not default Keycloak sizing.

## 1. Requests and Limits Answer Different Questions

### 1.1. Meaning Table

| Concept | Role | Must Not Be Interpreted As |
|---|---|---|
| CPU request | Input for scheduling and CPU share allocation per platform mechanism | Always consuming that exact CPU or always able to burst to limit |
| CPU limit | Hard cap on CPU usage enforced by runtime controls | Resources pre-reserved exclusively on the node |
| Memory request | Input for placement and management per Kubernetes mechanisms | A memory ceiling or idle consumption |
| Memory limit | Memory cap on the configured scope | An auto-tuning mechanism for caches and queues |
| Actual usage | Resource consumption observed at a point or interval | Sufficient metric on its own to size all future scenarios |

Kubernetes details how the scheduler uses requests and how CPU/memory limits are enforced in [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

CPU gets throttled when hitting its limit. For memory, exceeding the limit can trigger OOM handling and terminate the container; there is no equivalent "safely run slower" degradation across all situations.

### 1.2. Units and Common Mistakes

```text
1000m CPU = 1 CPU in Kubernetes units
500m CPU  = 0.5 CPU
Mi/Gi     = binary memory units
M/G       = decimal units, not equal to Mi/Gi
```

Use exact, unambiguous units. Never confuse CPU `m` with memory units. Inspect objects after admission because LimitRanges, policies, or controllers may inject or adjust defaults.

### 1.3. Account for the Whole Pod, Not Just the Keycloak Container

Proxy sidecars, secret agents, logging containers, and other containers also consume resources. Account for the entire Pod/node per platform model, alongside Pod overhead and neighboring workloads.

Do not inspect only the main container's `resources` block and conclude the node has room. A Pod can stay Pending due to total requests, affinity, taints, or quotas even when node dashboards show spare actual utilization.

## 2. Selecting Resources from Load and SLOs

### 2.1. Operation Mix Drives Cost

| Load Type | What to Measure |
|---|---|
| Password login | CPU and credential-verification cost under configured policies |
| Refresh token | Frequency, session state, pools, and database impact |
| Client credentials | Client authentication, token issuance, and connections |
| Existing SSO | State reads and protocol handling |
| External LDAP/IdP | Dependency latency, connections, and queued requests |
| Admin/sync operations | Queries/transactions, object counts, and write load |
| Cold start/cold cache | CPU, memory, and database access spikes |
| Node/zone loss | Load shift onto surviving Pods and recovery |

Do not size solely from user account counts in a realm. Do not use a single grant-type benchmark to represent all login flows.

### 2.2. Measuring Steady State and Peaks

CPU requests should reflect capacity planned for placement and load, while CPU headroom must match real node capacity. If a plan relies on bursting to limits while all co-located workloads burst simultaneously, that burst capacity may not exist.

Memory must cover baseline overhead, caches/state, in-flight/queued requests, buffers/connections, and known spikes. Never take an idle snapshot as a tight memory limit.

Keycloak's [Concepts for sizing CPU and memory resources](https://www.keycloak.org/high-availability/single-cluster/concepts-memory-and-cpu-sizing) guide offers a starting point with specific load assumptions. Re-test on your own artifacts, credential policies, and topology.

### 2.3. Never Trade Away Security as Tuning

Keep TLS, MFA, password policies, and protocol checks active in representative benchmarks. Disabling them during tests invalidates sizing for the intended production setup.

To bound load, apply admission/rate limiting, bounded queues, and appropriate client policies. Never switch to accepting unverified tokens or skipping authentication checks to meet latency targets.

## 3. Example `resources` via Keycloak Operator

The Operator exposes main container resources via `spec.resources` and instance count via `spec.instances`. CR excerpt:

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: learning-sso
  namespace: identity-prod
spec:
  instances: 4
  resources:
    requests:
      cpu: "1"
      memory: 2Gi
    limits:
      cpu: "3"
      memory: 3Gi
```

This snippet is illustrative and omits database, TLS, and other required fields. `apiVersion` and fields must match installed CRDs. See [Keycloak Operator: Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

These numbers illustrate requests differing from limits, not proof that 1 CPU / 2 Gi suffices for your load. Planned capacity must be measured under resource contention rather than on an idle node where the Pod bursts freely to 3 CPU.

With the Operator, edit the CR or managed source rather than editing generated resources directly. For self-managed Pods, the `resources` block sits on containers in the Pod template per Kubernetes schema; never copy CR syntax into a StatefulSet expecting the controller to understand it.

## 4. Replica Count for Normal Load and N-1

### 4.1. Use Measured Sustainable Capacity

Let:

- `lambda_peak`: required peak arrival rate for the defined operation mix.
- `c_safe`: measured sustainable capacity per Pod still meeting SLOs under verified conditions.
- `N`: number of healthy/ready Pods actively able to serve traffic.

Basic normal-state condition:

```text
N × c_safe >= lambda_peak
```

This assumes reasonably balanced load distribution and that shared dependencies are not yet bottlenecks. Never use peak throughput right before collapse as `c_safe`.

### 4.2. Accounting for Losing One Pod

If committed to serving without interruption when one Pod is lost before a replacement is ready:

```text
(N - 1) × c_safe >= lambda_peak
```

Illustrative example assuming each Pod safely serves 120 ops/s and peak demand is 300 ops/s:

| Pod Count | Normal | Remaining After Losing 1 Pod | Assessment Under Assumptions |
|---:|---:|---:|---|
| 3 | 360 | 240 | Enough normally; short for N-1 |
| 4 | 480 | 360 | Satisfies both equations |

The result of 4 is a planning point within this example, not a universal optimal replica count. Test latency, pools, caches, and database behavior when real load shifts onto the three remaining Pods.

### 4.3. HPA Does Not Replace Immediate Redundancy

HPA takes time to observe metrics, decide, create a Pod, schedule, pass startup/readiness, and warm up. If incidents require immediate resilience, minimum running replicas must already meet the target.

Do not count Pending or newly created unready Pods as available capacity. Nor assume a node autoscaler will always provision machines quickly enough in the needed zone during an incident.

## 5. Failure Domains: Losing a Node or Zone Can Lose Multiple Pods

```mermaid
flowchart TB
    L[Load balancer] --> A[Zone A: K1, K2]
    L --> B[Zone B: K3]
    L --> C[Zone C: K4]
    A --> D[HA Database per architecture]
    B --> D
    C --> D
```

In this 2-1-1 placement of four Pods, losing Zone A removes two Pods. At an assumed capacity of 120 per Pod, only 240 remains—short of the 300 peak in the prior example.

### 5.1. Formula by Largest Failure Domain

```text
(N - max Pods lost in required failure domain) × c_safe >= lambda_peak
```

If five Pods sit 2-2-1 across three zones and one zone holding up to two Pods is lost, three Pods remain, yielding 360 under the assumptions. Yet the database, ingress, network, and secret sources must also survive that failure.

Simply spreading replicas does not constitute multi-zone HA. If the database writer lacks a recovery path, all surviving Pods can still lose ability to serve.

### 5.2. Anti-Affinity and Topology Spread

Kubernetes supports affinity/anti-affinity and topology spread constraints to control placement. Hard constraints enforce separation but can leave Pods Pending when nodes/zones lack capacity; soft constraints offer flexibility without hard isolation guarantees.

Verify label selectors, topology keys, eligible nodes, and actual placement. See [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/).

The Operator provides scheduling fields and certain version-dependent defaults. Use supported fields, inspect generated resources, and verify actual placement rather than assuming all Operator releases enforce the same policy.

### 5.3. Inter-Zone Networking Must Still Meet Requirements

Spreading Pods across zones must not violate latency or network requirements of the Keycloak and database topology. Separating failure domains must pair with consistency, replication, and recovery constraints of the supported architecture.

## 6. Maximum Replicas Are Bounded by Database and Infrastructure

### 6.1. Cluster-Wide Connection Budgeting

```text
Maximum expected DB connections
= sum of max pools across all concurrently existing Pods
+ other jobs/tools
+ admin/recovery reserve
```

Example with HPA max 6 Pods, +1 Pod during rollout, and pool max 25:

```text
7 × 25 = 175 connections, before jobs and reserve
```

If the database allocates only 150 connections for this scope, adjust Pod/pool counts or dependency capacity rather than discovering the limit during a rollout.

Include terminating Pods still holding connections if rollout behavior allows them to overlap with new Pods. Do not treat desired replicas plus a single surge count as an exact ceiling across all controllers and scenarios.

### 6.2. CPU/Memory Budget for Scheduling

With 4 Pods, each requesting 1 CPU and 2 Gi per example:

```text
Keycloak container requests: 4 CPU and 8 Gi total
```

That excludes sidecars, Pod overhead, node system reservations, and co-located workloads. Account for the highest concurrent footprint during rollouts and scale-outs.

Adequate aggregate allocatable capacity on paper still fails if resources are fragmented or hard affinity/taints prevent scheduling on nodes with space. Verify headroom per failure domain.

### 6.3. Quotas and Policies

ResourceQuotas, LimitRanges, admission webhooks, and security policies can alter effective values or block Pod creation. Inspect the namespace and admitted resources, not just source manifests.

Cap `maxReplicas` in alignment with DB, outbound services, networking, and node pool limits. Adding Pods can increase connections and synchronization overhead without lifting throughput once dependencies saturate.

## 7. PDBs and Maintenance Planning

### 7.1. Which Disruptions Does a PDB Control?

PodDisruptionBudgets help limit voluntary evictions processed through the eviction mechanism, such as during node drains. They do not prevent server crashes, OOMs, or zone outages, and they do not create capacity.

Controller rollout updates also follow their own rules; do not treat a PDB as a universal guard for every Pod stop. See [Kubernetes: Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

### 7.2. Example Based on Required Remaining Pods

With four Pods and at least three ready Pods needed to serve measured load, a PDB might specify `minAvailable: 3`. This expresses intent; match the exact selector to the server Pods and verify whether the controller/Operator manages its own PDB.

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: learning-sso-maintenance
  namespace: identity-prod
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: learning-sso-server
```

The label above is illustrative, not a guaranteed Operator default label. It must match actual managed Pods; never create a PDB with a wrong selector or duplicate controller PDB and assume protection is in place.

PDBs count Pods, not throughput. Three ready Pods can still be insufficient if throttled or behind a slow database. Conversely, setting `minAvailable` equal to total replicas can block maintenance without improving fault tolerance.

### 7.3. Drain, Readiness, and Graceful Shutdown

For controlled stops, stop routing new requests, allow load balancers to update, and drain per Keycloak/proxy mechanisms. Termination budgets must cover those wait intervals.

Killing Pods before drain finishes makes rollouts look like crashes. Marking new Pods ready too early routes traffic before dependencies are ready.

Practice draining a node while measuring logins and refreshes rather than merely checking that the drain command exited.

## 8. HPA: Choosing Signals and a Single Scaling Owner

### 8.1. Target the Correct Operator Resource

Current Keycloak guidance supports targeting a scalable Keycloak CR with HPA rather than independently adjusting replicas on Operator-generated resources. Confirm your installed CRD/release supports scaling. See [Keycloak: Scaling](https://www.keycloak.org/getting-started/getting-started-scaling-and-tuning).

Structural example:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: learning-sso
  namespace: identity-prod
spec:
  scaleTargetRef:
    apiVersion: k8s.keycloak.org/v2beta1
    kind: Keycloak
    name: learning-sso
  minReplicas: 4
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

Values `4`, `6`, `70`, and `300` are illustrative. Derive them from capacity math, startup time, dependencies, and load variability.

### 8.2. CPU Utilization Depends on Requests

With request-based CPU utilization, the same 500m usage yields:

```text
Request 1000m -> ~50%
Request  500m -> ~100%
```

Thus changing CPU requests shifts HPA scaling decisions even when the workload has not changed. Do not lower requests just to fit Pods onto nodes and then be surprised when the autoscaler scales aggressively.

HPA also handles missing metrics, unready Pods, and stabilization rules. Refer to [Kubernetes: Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) rather than treating a simple ratio formula as exact.

### 8.3. CPU Misses Many Bottlenecks

If Keycloak stalls waiting on database or LDAP, CPU may stay modest while latency and queues spike. Monitor SLOs, active/queued requests, pools, and dependencies; if using custom metrics, ensure they are meaningful and properly integrated.

Rising memory is not always solved by adding Pods. It can stem from queues, caches, payloads, or per-Pod settings; scaling out also adds cluster overhead. Diagnose the cause first.

### 8.4. Avoid Two Owners Setting Replicas

When HPA manages scaling, GitOps or another controller must not continuously reset `spec.instances` to a static count. Configure field ownership or ignore rules per tooling and policy so two reconciliation loops do not fight.

Scale-down must respect cluster/state handling per release and drain durations, avoiding Pod churn on noisy metrics. Base `minReplicas` on immediate HA needs rather than overnight average load.

## 9. Vertical Scaling and Changing Resources

### 9.1. When to Increase Resources per Pod?

Consider when Pod CPU/memory is the bottleneck and dependencies still have headroom. Changing resources may require rollouts/restarts per platform and supported methods; treat the impact as an operational change.

Do not allow automated tools to resize and restart multiple Pods concurrently without understanding effects on sessions, requests, and capacity. Monitor rollouts, scheduling, and warm-up.

### 9.2. When to Increase Pod Count?

Evaluate when needing greater throughput or HA and the chosen topology scales horizontally. Verify database, cluster network, secrets, storage/tasks, and node budgets.

Never assume throughput scales linearly with replicas. Communication overhead, load balancing, caches, and datastore contention can cap gains.

### 9.3. One Choice Constrains the Other

Larger Pods require larger contiguous node headroom; more smaller Pods raise connection counts and overhead. Choose requests, limits, replicas, and placement jointly rather than optimizing each independently.

Different environments can use different sizing, while keeping representative load evidence and never copying production secrets or data to test environments just for benchmarking.

## 10. Measurement and Acceptance Plan

### 10.1. Mandatory Conditions to Evaluate

| Condition | Verification Goal |
|---|---|
| Normal load | SLOs met under planned placement without relying on lucky idle nodes |
| Valid peak | CPU/memory/queues/pools stay within chosen thresholds |
| Short burst | No OOM or retry storm; controlled rejection if needed |
| Cold start/cold cache | New Pods have sufficient resources, accurate readiness, and do not shock DB |
| Loss of one Pod/node | Remaining Pods meet targets per N-1/failure domain |
| Zone loss if committed | Remaining capacity and dependencies match topology |
| Rolling update/secret rollout | Scheduling headroom exists, pool budget holds, drains cleanly |
| HPA scale-up/down | No oscillation; no Operator/GitOps conflict |
| Node/quota exhaustion | Pending alerts and clear recovery limits |
| Slow dependency | Low CPU does not mask latency/queue failures |

Test within authorized scope using synthetic/test data and explicit stop conditions. Never cause arbitrary production outages just because a PDB exists.

### 10.2. Metrics to Track

- Login, token/refresh SLOs, and errors/timeouts by flow.
- CPU usage/throttling, actual memory, OOMs, and restarts.
- Desired/current/ready/available replicas per actual controller.
- Pending reasons, scheduling events, quotas, and node/zone distribution.
- HPA current/desired replicas and metric availability.
- DB active/available/waiters, commit latency, and connection limits.
- Queues, cold cache/reconnects, and recovery time after bursts/failures.

Never put tokens, emails, or user IDs into metric labels. Check exact metric names and scrape support for your release and tooling.

### 10.3. Distinguishing Resource Health from Service Health

CPU below limit does not prove fast logins. Ready Pods do not prove every IdP flow works. Absence of OOMs does not prove failover headroom remains.

Acceptance requires both resource telemetry and user-facing results. Document known limits and untested states.

## 11. Applied Exercise

A team runs three Keycloak Pods. Each Pod was measured at 120 ops/s within SLOs under planned guaranteed resources; peak load is 300 ops/s. Their configuration sets:

- Very low CPU request with a high limit.
- Memory limit barely above idle consumption.
- All three Pods allowed on a single node.
- HPA min 2, max 8; DB pool max 30 per Pod.
- Database allocates 220 connections, with other jobs/tools needing 20.

**Task:** Assess fault tolerance and rebuild the budgets.

**Analysis Outline:**

1. Three Pods cover normal load under assumptions, yet losing one leaves 240—below the 300 peak. N-1 requires at least four Pods in the simple model.
2. HPA min 2 is even further from handling immediate loss. Autoscaling lags and cannot replace standing headroom.
3. Low CPU requests do not reflect the conditions used to measure capacity; test under resource contention and set justified requests.
4. Memory must be measured across bursts, cold starts, and failovers; idle usage cannot size limits.
5. Pod placement must spread across chosen nodes/zones so one node failure does not take down all instances.
6. Max 8 Pods yields `8 × 30 + 20 = 260` connections before rollout/terminating reserve, exceeding 220. Reduce pool/max replicas, expand budget, or resize based on measurements—never raise DB limits blindly if the DB lacks capacity.
7. If committing to survive a zone outage, size against the maximum Pods in the largest zone and surviving database/ingress capacity.

Capacity plan template:

```text
Release/Operator/CRD and topology:
Workload mix, peak, burst, and SLOs:
Safe capacity per Pod and measurement conditions:
CPU/memory requests/limits, sidecars, and overhead:
Replicas normal/min/max:
N-1, node/zone failure, and surviving Pods:
Placement/affinity/spread and scheduling headroom per domain:
PDB, drain, rollout, and terminating Pods:
DB/outbound/cluster budget at peak concurrency:
HPA target, signals, stabilization, and scaling owner:
Test results and re-evaluation triggers:
```

A sound plan solves requests, limits, and replicas as one system: sufficient resources can be scheduled, legitimate load is served, and required capacity persists through maintenance or failures. Kubernetes supplies orchestration primitives; capacity, failure-domain, and dependency evidence establishes what level of availability the identity service truly achieves.