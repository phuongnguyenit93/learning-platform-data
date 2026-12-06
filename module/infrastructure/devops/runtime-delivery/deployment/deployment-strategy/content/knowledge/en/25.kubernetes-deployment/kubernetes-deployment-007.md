# Understanding PodDisruptionBudget Scope and Distinguishing It from Rolling Update Limits

> **Lesson scope:** Kubernetes Deployment within module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson explains how PodDisruptionBudget (PDB) protects workloads against voluntary disruptions via the Eviction API, while distinguishing PDB from Deployment RollingUpdate parameters such as `maxUnavailable` and `maxSurge`. Learners practice configuring PDB, inspecting `disruptionsAllowed` status, simulating node drains, coordinating node maintenance with rollouts, and verifying the real limits of each mechanism.

## 1. Why Is PodDisruptionBudget Needed?

An application running multiple Pods can still suffer downtime when the cluster undergoes node maintenance, infrastructure upgrades, or workload rescheduling. If too many Pods are evicted concurrently, ready replicas can fall below what the application needs to serve traffic.

PodDisruptionBudget (PDB) sets a budget on how many Pods can be disrupted via the Kubernetes Eviction API at a given time. PDB helps controlled maintenance operations respect the minimum availability a workload requires.

For example, `checkout` runs three replicas. If the application needs at least two Ready Pods, a PDB can require keeping at least two healthy Pods while nodes are drained:

~~~text
Before maintenance:
  checkout-1  Ready
  checkout-2  Ready
  checkout-3  Ready
  PDB: minAvailable = 2
  disruptionsAllowed = 1

Evict checkout-1:
  checkout-1  Terminating
  checkout-2  Ready
  checkout-3  Ready
  PDB: disruptionsAllowed = 0

Replacement Pod created and Ready:
  checkout-2  Ready
  checkout-3  Ready
  checkout-4  Ready
  PDB: disruptionsAllowed = 1

Another Pod can now be evicted.
~~~

PDB does not create replacement Pods itself, does not guarantee new Pods will schedule, and does not decide how a Deployment swaps versions. It is an eviction gate evaluated against current healthy state and the declared budget.

## 2. Voluntary Disruption vs. Involuntary Disruption

To understand PDB properly, first distinguish the two categories of disruption.

| Type | Examples | Can PDB prevent it? |
| --- | --- | --- |
| **Voluntary disruption** | Intentional node drains, Pod movement tools using the Eviction API, maintenance operations using eviction | PDB can reject or delay evictions through the Eviction API when budget is exhausted |
| **Involuntary disruption** | Node crashes, power loss, kernel panics, hardware failures, OOMKilled Pods, process crashes | PDB cannot prevent these incidents |

Involuntary disruptions still reduce healthy Pod counts and therefore shrink the budget available for subsequent voluntary disruptions. For instance, if a PDB requires two healthy Pods while only two Pods are Ready and one node unexpectedly fails, PDB cannot save the lost Pod. `disruptionsAllowed` typically drops to 0 and subsequent node drains must wait.

### 2.1. Operations That Commonly Use the Eviction API

- `kubectl drain` typically requests eviction for Pods on the node.
- Node maintenance tools and Cluster Autoscaler use the Eviction API.
- Automation actively rebalancing workloads may use the Eviction API.

When budget is insufficient, the API rejects eviction requests and tooling waits or retries per policy.

### 2.2. Operations Not Governed by PDB

PDB is not a universal filter for every way Pods disappear. Examples:

- Deployment controller replacing Pods during a Rolling Update.
- ReplicaSet controller scaling down Pods.
- Operators deleting Pods directly via `delete` instead of eviction.
- Unexpected node or process crashes.

Therefore, do not treat PDB as a global cap on how many Pods may become unavailable across the cluster. Always trace the exact execution path of an operation.

## 3. How Does PDB Work Through the Eviction API?

When a client requests an eviction:

1. Kubernetes identifies the Pod targeted for eviction.
2. The API server checks whether the Pod matches any PDB.
3. If covered by a PDB, the system inspects current budget status.
4. If budget remains, eviction is accepted.
5. If no budget remains, eviction is rejected and the client can wait/retry.
6. The workload controller creates a replacement Pod per desired replicas.
7. Once the replacement Pod becomes Ready and PDB status updates, budget can recover.

~~~text
Operator / kubectl drain
          |
          v
      Eviction API
          |
          v
   PDB admission check
          |
       +--+--+
       |     |
   Budget   No budget
   remains  available
       |     |
       v     v
   Accept   Reject / wait
       |
       v
   Pod eviction
       |
       v
   Deployment / ReplicaSet
   creates replacement
       |
       v
   New Pod becomes Ready
       |
       v
   PDB budget recalculated
~~~

PDB checks budget at eviction time. It does not hold an exclusive lock over an entire maintenance workflow and does not guarantee every node has capacity to schedule replacement Pods.

## 4. Two Ways to Declare a Budget: `minAvailable` and `maxUnavailable`

PDB lets you specify one of two fields:

- **`minAvailable`:** minimum number or percentage of Pods that must remain healthy.
- **`maxUnavailable`:** maximum number or percentage of Pods that can be unavailable due to voluntary disruption.

Do not declare both fields in the same PDB.

Example with three replicas:

| Configuration | Meaning |
| --- | --- |
| `minAvailable: 2` | Must keep at least two healthy Pods |
| `maxUnavailable: 1` | Allows at most one Pod unavailable due to disruption |
| `minAvailable: 3` | Allows zero voluntary disruptions if only three Pods are healthy |
| `maxUnavailable: 0` | Allows zero Pods to undergo voluntary disruption |

### 4.1. Choosing Based on Business Availability

If a service needs at least two replicas to carry load, `minAvailable: 2` expresses that directly. If you want to allow one Pod disruption under normal conditions, `maxUnavailable: 1` may be clearer.

Do not pick values solely from replica count. Account for remaining capacity, peak traffic, dependencies, topology, and new Pod startup times.

### 4.2. Caution with Percentages

PDB accepts percentage values. Kubernetes rounds the required kept count or allowed disrupted count according to each field's rules. On small workloads, percentages can yield integer Pod counts different from intuition.

For instance, three replicas with a 50% threshold does not allow half a Pod. When teaching or operating small workloads, integers are usually easier to reason about. If using percentages, calculate effective Pod counts and observe actual status.

## 5. Reading PDB Status: `disruptionsAllowed`

PDB status reports whether additional Pods can currently be evicted.

| Field | Meaning |
| --- | --- |
| `expectedPods` | Expected number of Pods belonging to the workload tracked by the PDB |
| `currentHealthy` | Current number of Pods healthy per readiness condition |
| `desiredHealthy` | Number of Pods required healthy per PDB spec |
| `disruptionsAllowed` | Number of voluntary disruptions still permitted |
| `observedGeneration` | Spec generation observed by the controller |
| `disruptedPods` | Pods recorded as currently undergoing disruption |

Intuitively, remaining budget corresponds to healthy Pods above the required threshold. When `currentHealthy` equals `desiredHealthy`, `disruptionsAllowed` is 0.

Example:

~~~yaml
status:
  observedGeneration: 4
  expectedPods: 3
  currentHealthy: 3
  desiredHealthy: 2
  disruptionsAllowed: 1
~~~

After one Pod is evicted and two remaining Pods are Ready:

~~~yaml
status:
  expectedPods: 3
  currentHealthy: 2
  desiredHealthy: 2
  disruptionsAllowed: 0
~~~

Once the replacement Pod is created and becomes Ready, `currentHealthy` rises again and the budget recalculates.

Do not read only the spec. A PDB declaring `minAvailable: 2` while `currentHealthy` is only 1 has zero budget for further eviction.

## 6. Example PDB Configuration for a Deployment

Suppose `checkout` has three replicas and needs at least two Ready Pods during node maintenance.

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout
~~~

The Deployment must carry matching labels on its Pod template:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
~~~

In this example:

- The PDB selects Pods labeled `app: checkout` in namespace `production`.
- The Deployment creates three replicas.
- PDB `minAvailable: 2` protects voluntary evictions via the Eviction API.
- Deployment `maxUnavailable: 1` and `maxSurge: 1` govern Rolling Update.
- The readiness probe determines whether Pods count as healthy in the PDB.

The two sets of fields serve distinct purposes even when their numbers match.

### 6.1. Selectors Must Match Intended Pods Exactly

A PDB selector must select the exact Pod group of the workload. If it misses, the PDB protects nothing. If too broad, it merges multiple workloads and makes budgets unpredictable.

Under `policy/v1`, an empty selector matches all Pods in the namespace. Never leave a selector empty unintentionally. Avoid letting multiple PDBs match the same Pod, as evictions may be rejected and maintenance becomes unpredictable.

### 6.2. PDB Does Not Create Replicas

If Deployment replicas is 3 yet only two Pods are Ready, a PDB with `minAvailable: 2` has `disruptionsAllowed` equal to 0. PDB will not scale the Deployment to four replicas to create budget.

To provide disruption headroom, adjust `replicas`, HPA `minReplicas`, cluster capacity, and topology placement.

## 7. Distinguishing PDB from Rolling Update `maxUnavailable` and `maxSurge`

This is the core takeaway of the lesson.

**PDB and Deployment RollingUpdate are two independent mechanisms:**

- PDB governs voluntary evictions via the Eviction API.
- Deployment strategy governs how the Deployment controller replaces Pods when the Pod template changes.

| Attribute | PDB | Deployment RollingUpdate |
| --- | --- | --- |
| Purpose | Limits disruption through Eviction API | Controls pace and unavailability during rollout |
| Primary fields | `minAvailable` or `maxUnavailable` | `maxUnavailable` and `maxSurge` |
| Applies when | Node drain/eviction protected by PDB | Image, Pod template, or rollout revision changes |
| Controller/path | API server validates eviction budget | Deployment controller manages ReplicaSets |
| Blocks Rolling Update? | No | Is the mechanism controlling Rolling Update |
| Blocks node drain? | Can block/delay if budget exhausted | Does not replace PDB |
| Protects direct Pod delete? | No | No |
| Guarantees new Pods schedule? | No | No |

### 7.1. `maxUnavailable` in Deployment

`maxUnavailable` defines the maximum number of Pods that can be unavailable during a Rolling Update relative to desired replicas, under Deployment controller rules.

With `replicas: 4` and `maxUnavailable: 1`, the controller can let a rollout progress while keeping at least three Pods available, depending on rollout state and readiness.

If expressed as a percentage, Deployment's `maxUnavailable` rounds down. The default for Deployment RollingUpdate is typically 25% if unspecified.

### 7.2. `maxSurge` in Deployment

`maxSurge` defines the maximum extra Pods that can be created above desired replicas during a rollout.

With `replicas: 4` and `maxSurge: 1`, the controller can create at most one extra Pod during updates. With percentages, `maxSurge` rounds up.

If `maxUnavailable` is 0, `maxSurge` must be greater than 0 so the Deployment can create new Pods before removing old ones.

### 7.3. The Deployment Controller Does Not Use PDB as a Rollout Limit

During a Rolling Update, the Deployment controller adjusts replica counts across ReplicaSets using `maxSurge`/`maxUnavailable`. PDB is not used to govern this rollout.

Consequently, you cannot set PDB `minAvailable: 3` and expect a three-replica Deployment never to dip below three available Pods during a rollout. To control rollouts, configure the Deployment strategy and readiness; PDB governs the eviction path.

### 7.4. Both Mechanisms Can Affect the Same Workload Concurrently

Suppose:

- Deployment has four replicas.
- RollingUpdate `maxUnavailable: 1`.
- PDB `minAvailable: 3`.

During rollout, the Deployment controller may reduce available Pods to three per its strategy. If a node drain simultaneously requests evicting another Pod, the PDB sees `currentHealthy` equal to `desiredHealthy` and rejects the eviction.

This is the two mechanisms interacting, not the PDB blocking the rollout.

## 8. Numerical Example: Four Replicas and One Node Needing Maintenance

Suppose `checkout` has four replicas, all Ready:

| Time | Ready Pods | PDB `minAvailable` | `disruptionsAllowed` |
| --- | ---: | ---: | ---: |
| Initial | 4 | 3 | 1 |
| One Pod evicted | 3 | 3 | 0 |
| Replacement Pod not yet Ready | 3 | 3 | 0 |
| Replacement Pod Ready | 4 | 3 | 1 |
| Second Pod evicted | 3 | 3 | 0 |

If the replacement Pod fails to schedule due to missing CPU or memory, `disruptionsAllowed` can remain 0 indefinitely. The node drain may stall until healthy Pods recover or an operator changes the plan.

Now consider Deployment RollingUpdate `maxUnavailable: 1`. During rollout, the Deployment controller may also maintain as few as three available Pods. While the rollout leaves only three healthy Pods, node drain has zero PDB budget to evict another Pod.

Therefore, avoid running rollouts and node maintenance concurrently on the same workload when capacity is tight. If they must overlap, plan combined disruption budgets and track actual healthy counts.

## 9. PDB and `kubectl drain`

`kubectl drain` marks a node unschedulable, then requests eviction for eligible Pods on that node. By default, drain uses the Eviction API and therefore respects PDBs.

Pre-checks:

~~~bash
kubectl get pdb -n production
kubectl describe pdb checkout-pdb -n production
kubectl get pods -n production -l app=checkout -o wide
kubectl get nodes
~~~

Drain within an approved maintenance window:

~~~bash
kubectl drain worker-node-1 --ignore-daemonsets --timeout=10m
~~~

If a PDB has no remaining budget, drain waits or times out. That signals the need to check workload health, replica counts, node placement, and replacement scheduling capacity.

After node maintenance completes:

~~~bash
kubectl uncordon worker-node-1
~~~

### 9.1. Do Not Rush to Bypass PDB

Some tool flags bypass the Eviction API and delete Pods through other paths, stripping PDB protection from that operation. Only bypass with an explicit operational decision after evaluating downtime and blast radius.

Never bypass merely to make a drain command finish faster. If budget is 0, find the root cause: unready Pods, missing replicas, wrong selectors, another lost node, or exhausted cluster capacity.

### 9.2. Drain Does Not Guarantee Successful Rescheduling

An accepted eviction only permits stopping the Pod. Its replacement can still stay Pending due to:

- Insufficient CPU/memory.
- Node selector/affinity finding no matching node.
- Incompatible taint/toleration.
- PVC or topology constraints.
- Image pull/secret failures.
- Readiness failing.
- Exhausted zone/region capacity.

PDB is not a scheduler and does not validate full recovery conditions.

## 10. Readiness Directly Affects Budget

PDB relies on Pod healthy status, normally tied to the Ready condition. Readiness probes thus directly affect `disruptionsAllowed`.

### 10.1. Readiness Too Loose

If readiness succeeds before the app loads config, warms caches, or connects dependencies, Pods count as healthy before stabilizing. PDB may allow evicting another Pod too soon.

### 10.2. Readiness Too Strict

If readiness probes every transient dependency and flips false continuously, Pods may be marked unavailable even while still serving most requests. PDB keeps budget low and blocks drains.

### 10.3. Readiness Must Reflect Traffic-Serving Capability

Design readiness around real request handling: valid config, ready server, usable mandatory dependencies, and non-draining state. Never use liveness as readiness.

### 10.4. Unhealthy Pod Eviction Policy

PDB includes `unhealthyPodEvictionPolicy` specifying how unhealthy Pods are handled on eviction requests. Common values:

- `IfHealthyBudget`: default behavior; only permits evicting unhealthy Pods when the application still satisfies its healthy budget.
- `AlwaysAllow`: permits evicting unhealthy Pods even when budget is unmet, preventing node drains from getting stuck on Pods already not serving.

Optional example:

~~~yaml
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: checkout
~~~

Use only if supported by your cluster version/API and appropriate for the workload. `AlwaysAllow` does not allow arbitrary eviction of healthy Pods; it governs handling of unhealthy Pods. Test actual behavior in a lab environment before applying.

## 11. PDB Does Not Replace High Availability and Capacity Planning

PDB only limits certain voluntary evictions. To keep a service running through node maintenance, you need enough replicas and the ability to schedule Pods onto other nodes.

Coordinated practices:

- Run more replicas than the bare minimum needed for traffic.
- Spread Pods across multiple nodes.
- Use `topologySpreadConstraints` or appropriate Pod anti-affinity.
- Distribute across multiple zones when architecture supports it.
- Reserve spare capacity for surge Pods and replacement Pods.
- Configure HPA `minReplicas` appropriately for maintenance.
- Validate `requests`/`limits` so the scheduler can place new Pods.
- Implement readiness and graceful termination.
- Check PVCs, local storage, and stateful dependency constraints.

A PDB with `minAvailable: 2` helps nothing if all three replicas sit on the same node. Losing that node wipes out all three Pods at once; PDB cannot prevent node crashes.

### 11.1. PDB and Topology Spread

Topology spread distributes Pods; PDB sets the eviction budget. Both complement each other:

~~~text
Zone A              Zone B              Zone C
-------             -------             -------
checkout-1          checkout-2          checkout-3
checkout-4          checkout-5          checkout-6

PDB minAvailable = 4
One node/zone under maintenance:
  - Eviction accepted only while budget remains
  - Replacement Pod must schedule into compliant topology
  - Without capacity, rollout/drain may wait
~~~

Do not make topology constraints so rigid that replacement Pods cannot schedule while a zone is under maintenance.

### 11.2. PDB Does Not Guarantee Capacity During Scale-Down

HPA/ReplicaSet/Deployment controllers change desired replicas via their own mechanisms. PDB is not a general block against scale-downs performed by workload controllers. Set HPA `minReplicas` and scale-down behavior appropriately when capacity must be preserved during maintenance windows.

## 12. Coordinating PDB with Rolling Update

A safe release setup configures both layers:

1. PDB defines the budget for node maintenance/evictions.
2. Deployment RollingUpdate defines `maxUnavailable`/`maxSurge`.
3. Readiness reports Ready only when Pods can serve.
4. Resource requests suffice for surge and replacement Pods to schedule.
5. Rollout monitors health and halts if progress fails.
6. Node maintenance avoids overlapping rollouts when capacity is tight.
7. Post-rollout, confirm PDB status and replica availability.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:2.4.1
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: checkout
~~~

With four replicas, `maxUnavailable: 0` instructs the Deployment to create a surge Pod and wait until the new Pod is available before scaling down an old Pod. PDB `minAvailable: 3` still guards evictions via the Eviction API. If capacity is insufficient for the surge Pod, rollout can stall even though the PDB is healthy.

## 13. Effects of Overly Strict or Overly Loose PDBs

| Design | Outcome | Risk |
| --- | --- | --- |
| `minAvailable` equals `replicas` | Zero eviction budget whenever all Pods are healthy | Node drains/upgrades can be blocked |
| `minAvailable` below traffic needs | Multiple Pods evicted together | Latency/errors rise or service overloads |
| `maxUnavailable` too large | Faster maintenance | Multiple Pods can be unavailable together |
| Too few replicas | Little or no budget | Slow maintenance, zero redundancy |
| Mismatched selector | Pods unprotected | Evictions not capped as expected |
| Overly broad selector | Merges multiple workloads | One workload disrupts another's budget unpredictably |
| Faulty readiness | PDB miscounts healthy Pods | Evictions erroneously allowed or blocked |
| Missing capacity | Replacement Pods Pending | Drain stalls despite initial eviction succeeding |
| Overlapping PDBs | Evictions may be rejected | Unpredictable maintenance behavior |

### 13.1. Single Replica with PDB `minAvailable: 1`

With one replica, `minAvailable: 1` makes `disruptionsAllowed` equal 0 whenever the Pod is healthy. Node drains cannot complete until the PDB changes or an accepted downtime plan runs.

This is not automatically wrong: it expresses that the app tolerates zero voluntary downtime. However, for single-replica workloads, operations need a dedicated upgrade plan or must scale up replicas before maintenance.

### 13.2. Overly Loose PDB

If an application needs three Pods for peak traffic while its PDB only requires one healthy Pod, evictions can proceed while the service loses capacity. Base PDBs on real capacity and SLOs, not merely the minimum Pods needed for a process to stay alive.

## 14. Observing PDBs and Diagnosing Blocked Drains

Useful commands:

~~~bash
kubectl get pdb -A
kubectl describe pdb checkout-pdb -n production
kubectl get pdb checkout-pdb -n production -o yaml
kubectl get pods -n production -l app=checkout -o wide
kubectl get deployment checkout -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

When a drain is blocked, check in order:

1. Which PDB selects the Pod being evicted?
2. What is `disruptionsAllowed` currently?
3. Are `currentHealthy` and `desiredHealthy` as expected?
4. Which Pods are NotReady or terminating?
5. Has another node/zone lost capacity?
6. Are replacement Pods Pending due to scheduling constraints?
7. Is a rollout running concurrently?
8. Do multiple PDBs select the same Pod?
9. Is `unhealthyPodEvictionPolicy` appropriate?
10. Did drain time out or use bypass flags?

### 14.1. Alerts to Monitor

| Signal | Meaning |
| --- | --- |
| PDB `disruptionsAllowed = 0` | No voluntary disruption budget remaining |
| PDB `currentHealthy` below `desiredHealthy` | Workload is short of desired healthy count |
| Pods Pending long | Missing capacity or mismatched constraints |
| Increasing NotReady Pods | Readiness/dependency/startup issue |
| Rising drain duration | Blocked maintenance or slow replacements |
| Rising Deployment unavailable replicas | Rollout or workload health degradation |
| Node NotReady | Involuntary disruption may have occurred |
| Rising restarts/OOMs | App/resource errors affecting PDB |

Do not alert unconditionally every time `disruptionsAllowed` equals 0. That can be normal when a service operates right at `minAvailable`. Alerts should consider duration, maintenance state, and real impact.

## 15. Node Maintenance Runbook with PDB

### Before Maintenance

- List workloads on the node.
- Inspect PDBs applying to each workload.
- Check `disruptionsAllowed` and `currentHealthy`.
- Confirm no Deployment rollout is active.
- Confirm replicas and HPA `minReplicas` are sufficient.
- Check Pod spread across nodes/zones.
- Confirm cluster headroom exists for replacements.
- Check readiness and startup durations.
- Notify change window and owners.

### During Maintenance

1. Cordon the node so no new Pods schedule onto it.
2. Drain the node via the Eviction API.
3. If a PDB rejects eviction, inspect healthy counts and budget.
4. Wait for replacement Pods to become Ready before continuing if needed.
5. Monitor error rate, latency, and business SLIs.
6. Halt maintenance if the workload dips below safety thresholds.
7. Never bypass PDB without an approved risk decision.

### After Maintenance

- Confirm Pods scheduled and became Ready.
- Confirm the node is uncordoned when appropriate.
- Inspect PDB status and `disruptionsAllowed`.
- Check Deployment available replicas.
- Verify metrics/errors/latency and dependencies.
- Record drain duration and any issues encountered.
- Update PDB/capacity if actual budgets prove insufficient.

## 16. Application Rollout Runbook and Distinguishing PDB

Before updating a Deployment:

- Check replicas, `maxUnavailable`, and `maxSurge`.
- Check PDB while keeping in mind PDB does not govern rollouts.
- Ensure enough CPU/memory for `maxSurge`.
- Verify readiness, startup, and graceful shutdown.
- Confirm node maintenance is not running concurrently.
- Confirm rollback artifacts and data compatibility.

During rollout:

- Watch rollout status and available replicas.
- Observe Pod versions and readiness.
- Check PDB status to stay ready for other voluntary disruptions.
- Stop rollout per policy if health gates fail.
- Never expect PDB to stop the Deployment controller from replacing Pods.

After rollout:

- Confirm all Pods run the desired version.
- Confirm Ready replica count.
- Confirm PDB selector still matches.
- Confirm PDB status has stabilized.
- Begin node maintenance only when adequate budget and capacity exist.

## 17. Lab: Proving PDB Is Not Rolling Update's `maxUnavailable`

### Objective

- Create a three-replica Deployment.
- Create a PDB with `minAvailable: 2`.
- Observe `disruptionsAllowed`.
- Perform a node drain in a test namespace.
- Compare PDB against Deployment `maxUnavailable`/`maxSurge`.
- Simulate concurrent rollout and maintenance.
- Diagnose blocked drains caused by NotReady Pods or missing capacity.

### Lab Prerequisites

- Test Kubernetes cluster with at least two worker nodes.
- Dedicated namespace, e.g., `pdb-lab`.
- Stateless Deployment with three replicas.
- Working readiness probe.
- `policy/v1` PDB.
- Permissions to cordon/drain nodes in the lab cluster.
- Never run drain operations on production.

### Exercise A — Create Workload and PDB

1. Deploy `checkout` with `replicas: 3`.
2. Ensure Pod template carries label `app: checkout`.
3. Create PDB with `minAvailable: 2`.
4. Wait for all three Pods to become Ready.
5. Run `kubectl describe pdb`.
6. Record `expectedPods`, `currentHealthy`, `desiredHealthy`, and `disruptionsAllowed`.

### Exercise B — Drain a Node

1. Check which Pods sit on worker nodes.
2. Pick a lab node hosting a `checkout` Pod.
3. Run drain following maintenance procedure.
4. Observe whether eviction is accepted.
5. Observe the ReplicaSet creating a replacement Pod.
6. Wait for the new Pod to become Ready.
7. Verify PDB budget recovers.
8. Uncordon the node when finished if needed.

### Exercise C — Compare with Rolling Update

1. Configure Deployment `maxUnavailable: 1` and `maxSurge: 1`.
2. Update the image to a new version.
3. Observe old/new and available Pod counts.
4. Note that the Deployment controller drives rollout by its strategy.
5. Confirm PDB is not the mechanism limiting Pod replacement during rollout.
6. Change PDB `minAvailable` and observe its effect on node drain, without inferring that rollouts are likewise constrained by PDB.

### Exercise D — Drain with Zero Remaining Budget

1. Keep three replicas with `minAvailable: 3`.
2. Confirm `disruptionsAllowed` is 0.
3. Attempt to drain a node in the lab.
4. Observe eviction rejection or drain waiting.
5. Investigate root cause and tune PDB per availability requirements.
6. Never bypass budget just to finish the exercise.

### Exercise E — Unhealthy Pods and Insufficient Capacity

1. Simulate one NotReady Pod.
2. Observe `currentHealthy` and `disruptionsAllowed`.
3. Attempt to drain the node containing the unhealthy Pod.
4. If the cluster supports it, test `unhealthyPodEvictionPolicy` per policy in the lab namespace.
5. Create a scenario where replacement Pods sit Pending due to insufficient capacity.
6. Observe drain failing to progress even though the earlier eviction was accepted.
7. Restore capacity and verify PDB status.

### Lab Log

| Scenario | Replicas | PDB | Deployment strategy | Expected observation |
| --- | ---: | --- | --- | --- |
| Baseline | 3 Ready | `minAvailable: 2` | `maxUnavailable: 1` | `disruptionsAllowed` typically 1 |
| One Pod drained | 2 Ready | `minAvailable: 2` | Unchanged | `disruptionsAllowed = 0` |
| Replacement Ready | 3 Ready | `minAvailable: 2` | Unchanged | Budget recovers |
| Tight PDB | 3 Ready | `minAvailable: 3` | Unchanged | Drain blocked |
| Rolling Update | 3 desired | `minAvailable: 2` | `maxUnavailable: 1`, `maxSurge: 1` | Deployment controller manages rollout |
| Unhealthy Pod | 2 healthy | `minAvailable: 2` | Unchanged | Zero budget left |
| Missing capacity | 2 healthy + 1 Pending | `minAvailable: 2` | Unchanged | Replacement has not restored budget |

These states are illustrative. Record Pod names, nodes, versions, PDB status, Deployment revisions, events, and timestamps for reproducibility.

## 18. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Thinking PDB controls Rolling Update | Rollout still swaps Pods per Deployment strategy | Configure `maxUnavailable`/`maxSurge` separately |
| Thinking PDB blocks all Pod deletions | Direct deletes or controller actions may bypass Eviction API | Understand the eviction path |
| Setting `minAvailable` equal to total replicas | Node drains blocked | Choose budget balancing maintenance and availability |
| Setting budget too low | Service loses capacity during maintenance | Calculate from traffic/SLOs and replicas |
| Mismatched selector | Workload unprotected | Match selector against Pod template labels |
| Empty PDB selector in `policy/v1` | PDB matches every Pod in the namespace | Specify explicit selectors |
| Multiple PDBs matching the same Pod | Evictions may be rejected | Avoid overlapping selectors |
| Readiness reports Ready too early | PDB counts unready-to-serve Pods as healthy | Make readiness reflect traffic-serving capability |
| Relying solely on PDB for HA | Node crash still wipes out multiple replicas | Spread, capacity, and multi-zone |
| Omitting `maxSurge` capacity planning | New Pods stay Pending, rollout stalls | Capacity planning |
| Draining concurrently with rollout | Both mechanisms reduce healthy count simultaneously | Serialize maintenance and releases when needed |
| Bypassing PDB for faster drains | Can cause downtime | Bypass only under emergency decisions |
| Ignoring `disruptionsAllowed` | Unknown reason for waiting drain | Describe PDB and inspect `currentHealthy` |
| Treating created replacement Pod as recovered | Pod may be Pending/NotReady | Wait for Pod Ready and check SLIs |

## 19. Self-Check Questions

1. Which type of disruption does PDB protect against?
2. Why cannot PDB prevent node crashes or OOMKilled Pods?
3. Through which API does PDB evaluate evictions?
4. Distinguish PDB's `minAvailable` from Deployment's `maxUnavailable`.
5. What does `maxSurge` control in a Rolling Update?
6. Why can the Deployment controller replace Pods even when a PDB `minAvailable` is configured?
7. If three Pods are Ready and PDB `minAvailable` is 2, what is `disruptionsAllowed` typically?
8. What happens once one Pod is evicted and only two Pods remain Ready?
9. Why does PDB not guarantee replacement Pods will schedule?
10. How do readiness probes affect PDB?
11. Why should empty selectors in `policy/v1` be avoided?
12. When a node drain is blocked, which status fields should be checked?
13. Why should nodes not be drained concurrently with Rolling Updates when capacity is near limits?
14. When is setting PDB `minAvailable` equal to replicas reasonable?

**Reference answers:** (1) voluntary evictions via the Eviction API; (2) PDB does not govern involuntary incidents; (3) Eviction API; (4) PDB's `minAvailable`/`maxUnavailable` apply to evictions, whereas Deployment `maxUnavailable` governs rollouts; (5) number of surge Pods created above desired replicas; (6) the Deployment controller manages ReplicaSets per strategy and does not use PDB as a rollout gate; (7) one; (8) `disruptionsAllowed` drops to 0; (9) scheduling still depends on capacity, affinity, taints, PVCs, and topology; (10) Ready Pods count toward `currentHealthy`; (11) an empty `policy/v1` selector selects all Pods in the namespace; (12) `currentHealthy`, `desiredHealthy`, `expectedPods`, `disruptionsAllowed`, and `observedGeneration`; (13) both mechanisms can lower healthy counts concurrently and block drains or degrade capacity; (14) when voluntary downtime is unacceptable and a separate maintenance plan exists.

---

**Operational principle:** PDB is a budget for voluntary evictions through the Eviction API; Deployment `maxUnavailable` and `maxSurge` are separate Rolling Update limits. Safe maintenance combines accurate PDB selectors, reliable readiness probes, sufficient replicas/capacity, sound Pod distribution, and maintenance schedules that do not collide with rollouts. Always inspect `disruptionsAllowed` and actual Pod states before draining.
