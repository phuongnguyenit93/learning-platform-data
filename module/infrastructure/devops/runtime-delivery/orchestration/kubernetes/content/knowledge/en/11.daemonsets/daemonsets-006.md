# Tracking Desired, Ready Pods, and Uncovered Nodes

> **Chapter:** DaemonSet  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`
>
> Kubernetes maintains **desired state** through controllers. While a Deployment typically targets "N replicas for an application", a **DaemonSet** sets a different target: "on **every eligible node**, there should be one Pod of this agent". Therefore, monitoring a DaemonSet must answer not only *how many Pods are running*, but also *which nodes should have a Pod, which already have one, which have a Pod that is not yet Ready, and which have a Pod running out of scope*. This is an essential skill when operating log/metrics agents, networking, security, or node-management components.

## Learning Objectives

After completing this lesson, you can:

1. Explain the differences among **DaemonSet**, **Deployment**, **Pod**, scheduler, and kubelet.
2. Determine **eligible nodes** for running a DaemonSet using selectors/affinity, taints/tolerations, node conditions, and cluster policies.
3. Correctly interpret `status.desiredNumberScheduled`, `currentNumberScheduled`, `numberReady`, `numberAvailable`, `updatedNumberScheduled`, `numberUnavailable`, and `numberMisscheduled`.
4. Distinguish **missing a Pod on a node**, **Pod present but not Ready**, **old Pod not yet updated**, and **Pod on a node no longer selected**.
5. Use `kubectl get/describe`, Pod/node labels, Events, and logs to cross-check **node by node** rather than looking only at totals.
6. Understand the effects of RollingUpdate, `maxUnavailable`, `maxSurge`, `minReadySeconds`, taints, and resources on coverage.
7. Deploy a hands-on **non-privileged** DaemonSet targeting only labeled lab nodes, then simulate a controlled Pod NotReady state.
8. Establish how to interpret metrics/alerts and run troubleshooting workflows without disrupting system agents.

## 1. How Does DaemonSet Differ from Deployment on "How Many Pods?"

With a Deployment, the desired Pod count is usually governed by `spec.replicas` or a Horizontal Pod Autoscaler (HPA). You can request three replicas and the scheduler distributes them across nodes per scheduling rules.

With a DaemonSet, **there is no `spec.replicas`**. The controller determines the **eligible node set** and tries to maintain one DaemonSet Pod on **each node in that set**. When eligible nodes are added, the desired Pod count can increase; when nodes leave the eligible set, the desired Pod count can decrease.

~~~text
Cluster with 5 nodes:

  worker-a   eligible=yes   → agent-a  Ready
  worker-b   eligible=yes   → agent-b  Ready
  worker-c   eligible=yes   → agent-c  NotReady
  worker-d   eligible=yes   → no agent yet
  control-1  eligible=no    → agent not expected

DaemonSet:
  DESIRED = 4 nodes needing the agent
  CURRENT = 3 nodes currently with a matching agent Pod
  READY = 2 nodes with a Ready agent
  "Uncovered" items to investigate:
    worker-d: missing Pod
    worker-c: Pod present, but not Ready
~~~

**Important:** `DESIRED=4` does not mean "the cluster has four nodes" or "an operator set replicas=4"; it means **four nodes that the DaemonSet controller determined should have a Pod**. That node set can change with labels, affinity, taints, tolerations, node states, and infrastructure changes.

### 1.1. Control Architecture

~~~mermaid
flowchart TD
    A["DaemonSet spec: selector, template, node constraints"] --> B["DaemonSet controller"]
    N["Nodes, labels, taints, topology"] --> B
    B --> E["Set of nodes that should run the DaemonSet"]
    E --> PA["Pod for node A"]
    E --> PB["Pod for node B"]
    E --> PC["Pod for node C"]
    PA --> S["Scheduler / kubelet / runtime"]
    PB --> S
    PC --> S
    S --> R["Pod readiness, image, network, volume"]
    R --> ST["DaemonSet status: desired/current/ready/available/updated"]
~~~

The DaemonSet controller decides **which nodes need a Pod** and creates Pods destined for those nodes. In modern scheduling, the DaemonSet controller typically creates Pods with an appropriate node affinity constraint, after which the **scheduler** handles node binding and kubelet runs the containers. Do not equate controller behavior with directly launching containers.

### 1.2. DaemonSet Usage Examples

| Agent Type | Why Suitable for DaemonSet? | What to Watch Out For |
| --- | --- | --- |
| Per-node log collection agent | Needs one agent on every node requiring log collection | Host log read permissions, volumes, disk space, and data sensitivity |
| Node metrics exporter | One resource observation point per node | Agent resources, host network/ports, procfs access permissions |
| Network node agent | Configures or observes the dataplane/CNI on each node | May be critical infrastructure; do not delete/restart casually |
| Security/EDR agent | Needs monitoring on approved nodes | May require elevated privileges, affecting performance and security |
| Storage node plugin | Provides CSI or device/node integration | Depends on storage, hostPath, mounts, and driver versions |
| Node-local proxy/cache | Keeps an endpoint close to workloads on each node | May require `hostNetwork`, `hostPort`, or node constraints |

**Not every agent needs to run on every node.** For example, an image-node plugin might only be needed on Linux workers with specific disk types, rather than control-plane or Windows nodes.

### 1.3. Quick Comparison

| Characteristic | Deployment | DaemonSet |
| --- | --- | --- |
| Goal | Maintain N workload Pods | Maintain a Pod on each eligible node |
| Count field | `spec.replicas` | **No** `spec.replicas` |
| When a node is added | Replicas do not automatically increase just because a node joined | `DESIRED` can increase if the new node is eligible |
| When a Pod is deleted | ReplicaSet creates a replacement as needed | DaemonSet controller attempts to restore a Pod on that node |
| Pod ownership chain | Deployment → ReplicaSet → Pod | **DaemonSet → Pod**, without a ReplicaSet |
| Updates | Deployment `RollingUpdate`/`Recreate` | DaemonSet `RollingUpdate`/`OnDelete` |
| Typical use | HTTP APIs, stateless workers | Node agents, log/metric/network/storage plugins |

## 2. Understanding "Eligible Nodes" Before Counting Pods

If you simply take the **total cluster nodes** and compare it with DaemonSet Pods, you will easily trigger false alarms. A DaemonSet may select **only Linux workers**, **only accelerator nodes**, or **only a managed node group**.

### 2.1. `nodeSelector` and Node Affinity

Example:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        workload-pool: observability
~~~

The DaemonSet targets only nodes matching **all** label pairs. Windows nodes or nodes outside `observability` are not counted as needing the agent under this selector.

For more flexible requirements, the Pod template can use `affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution`. For a DaemonSet, the controller and scheduler coordinate this constraint when creating a Pod for a specific node. **Preferred** rules express preferences rather than **required** rules. Do not treat a single label as proof of complete eligibility logic if the template includes other constraints.

~~~bash
# Read-only: node labels and distribution.
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl get nodes -l kubernetes.io/os=linux -o wide

# Inspect actual constraints on the DaemonSet and Pod template.
kubectl -n kube-system get daemonset DAEMONSET_NAME -o yaml
~~~

`DAEMONSET_NAME` is a **placeholder**; replace it with an existing name in a namespace you are permitted to view. Do not apply/delete resources in `kube-system` to test theory.

### 2.2. Taints and Tolerations

**Taints** on a node can restrict which Pods may schedule onto it. **Tolerations** on a Pod indicate the Pod can accept a taint, but **do not force the Pod to run on that node**.

Example of a node having:

~~~text
node-role.kubernetes.io/control-plane:NoSchedule
~~~

If a DaemonSet lacks a matching toleration and no special policy permits it, Pods typically **do not run** on that control-plane node. Yet in real clusters, control-plane nodes vary in labels and taints; always **inspect actual data** rather than assuming every cluster is configured identically.

~~~bash
kubectl describe node NODE_NAME
kubectl -n demo get daemonset DAEMONSET_NAME -o yaml
kubectl -n demo get pod POD_NAME -o yaml
~~~

#### Special DaemonSet Tolerations

Kubernetes automatically injects several tolerations into DaemonSet-created Pods for node-status conditions such as `not-ready`, `unreachable`, `disk-pressure`, `memory-pressure`, `pid-pressure`, and `unschedulable` (with corresponding effects/semantics); `network-unavailable` has special rules for Pods using `hostNetwork`.

Therefore:

- **A cordoned node** does not necessarily stop a DaemonSet from creating/running a Pod there.
- **A NotReady node** may still have a DaemonSet Pod in the API or remain eligible under certain tolerations, even though the **Pod is unlikely to be Ready**.
- **Admin-set control-plane taints** do **not automatically** belong to the set DaemonSets tolerate on their own.
- The actual node set also depends on Kubernetes version, admission, policies, and template settings.

**Do not manually exclude every `NotReady` node from the denominator** when reconciling `desiredNumberScheduled`. The controller applies its own scheduling logic; inspect `status` and analyze node by node instead of guessing.

### 2.3. Cordon, Drain, and Node Ready

| Scenario | Key Point |
| --- | --- |
| `kubectl cordon` node | Marks the node unschedulable for regular scheduling; does not guarantee DaemonSet loses eligibility |
| `kubectl drain` node | Usually requires handling DaemonSet-managed Pods explicitly, e.g., `--ignore-daemonsets`; does not delete DaemonSet Pods like ordinary evicted workloads |
| Node `Ready=False/Unknown` | Kubelet/network may be down; the agent Pod may become NotReady even if the controller still counts the node as needing a Pod |
| Node newly added | DaemonSet may create the new Pod after discovery/controller/scheduler latency |
| Node removed from API | Eligible node set and counters may change |

**Never practice `cordon` or `drain` on production nodes** just to test DaemonSet counters. These actions affect many workloads beyond the DaemonSet under observation.

### 2.4. Other Conditions Preventing a Pod from Reaching a Node

Even when a node satisfies selectors and taints:

- Insufficient CPU/memory/ephemeral-storage requests.
- Admission policies, ResourceQuotas, or Pod Security policies rejecting the Pod.
- Image incompatible with architecture (amd64/arm64) or unpullable.
- Container runtime, CNI, CSI, host volumes, or ServiceAccount not ready.
- `hostPort`/`hostNetwork` conflicting with another process/Pod on the node.
- New node missing required add-ons.

These issues usually appear in DaemonSet/Pod Events or node conditions, and **cannot be diagnosed from the DESIRED column alone**.

## 3. Key Counters in DaemonSet Status

Initial observation commands:

~~~bash
kubectl get daemonsets -A
kubectl -n demo get daemonset DAEMONSET_NAME
kubectl -n demo get daemonset DAEMONSET_NAME -o yaml
~~~

An **illustrative output** table:

~~~text
NAME          DESIRED   CURRENT   READY   UP-TO-DATE   AVAILABLE   NODE SELECTOR          AGE
node-monitor  5         4         3       3            2           workload-pool=agent   24m
~~~

CLI columns are a summary display of status fields. Depending on versions/output, columns may be added or omitted; the API YAML/JSON is the authoritative place to read exact fields.

### 3.1. `desiredNumberScheduled` — Nodes That Should Be Covered

**Meaning:** the number of nodes the DaemonSet controller determines **should run** a DaemonSet Pod given the template, constraints, and observed cluster state.

Example:

~~~yaml
status:
  desiredNumberScheduled: 5
~~~

This means the controller identifies **5 nodes** in the target scope; it does not mean 5 Pods have already been created or are Ready.

**Common pitfall:** `desiredNumberScheduled: 0` can be completely valid if no node matches the selector—for example, an agent solely for a GPU pool when no GPU nodes currently exist. Yet it can also indicate a **misconfigured label or scope**, leaving critical nodes uncovered. Always cross-check operational intent to know whether 0 is an error.

### 3.2. `currentNumberScheduled` — Target Nodes That Already Have a Pod

**Meaning:** the number of nodes **in the set that should run the DaemonSet** currently having at least one DaemonSet Pod created/scheduled on them as tracked by the controller.

If `DESIRED=5`, `CURRENT=4`, there may be **one target node missing its DaemonSet Pod**. Still, this is an **aggregate**, not naming which node. Match the list of eligible nodes against `spec.nodeName` and Pod statuses.

Do not blindly add `CURRENT` and `MISSCHEDULED` to infer the total actual Pods in all situations: status aggregates by **node**, and more than one Pod may temporarily exist on a node during rollouts or transitions.

### 3.3. `numberReady` — Nodes with a Ready DaemonSet Pod

**Meaning:** the number of nodes that should run the DaemonSet and currently have at least one matching Pod meeting the **Ready** condition. This does not necessarily equal the number of `Running` Pods.

For instance, if an agent container is running but:

- Has not passed its readiness probe.
- Is in `CrashLoopBackOff`.
- Has not finished loading config or connecting to the log/metrics backend.

then the node may have a Pod yet **not count toward Ready**.

**Ready is a Kubernetes condition**, not a business guarantee. An agent Pod can be Ready while dropping logs due to an invalid ingest token; additional application metrics are needed.

### 3.4. `numberAvailable` — Nodes with an Available Pod

**Meaning:** the number of nodes with a DaemonSet Pod considered **Available**, tied to the Ready condition and the `minReadySeconds` threshold if configured.

With:

~~~yaml
spec:
  minReadySeconds: 10
~~~

a Pod that became Ready 2 seconds ago may already count toward `numberReady` but **not yet** toward `numberAvailable`. If a health probe flaps, continuous Ready time may never reach the threshold.

**Why does this matter?** During a rollout, a new Pod that briefly turns Ready and then fails should not immediately count as a stable replacement. Update strategies rely on Available semantics when tracking progress.

### 3.5. `updatedNumberScheduled` — Nodes Running the New Template

**Meaning:** the number of target nodes having a DaemonSet Pod matching the **updated Pod template** as evaluated by the controller.

Midway through a rolling update:

~~~text
DESIRED:     5
CURRENT:     5
READY:       5
UP-TO-DATE:  3
AVAILABLE:   5
~~~

You can have enough Ready agents while **two nodes are still running the old version**. `READY=DESIRED` is not enough to declare a rollout complete.

Conversely, `UP-TO-DATE=DESIRED` does not guarantee every agent is Ready: new-image Pods may exist on all nodes while readiness still fails.

### 3.6. `numberUnavailable` — Nodes Lacking an Available Pod

**Meaning:** the number of nodes that should run the DaemonSet yet **lack a corresponding Available Pod** per controller state.

Possible causes include:

- No Pod exists on the node yet.
- Pod is waiting on scheduling, image pull, mounts, or init containers.
- Pod is running but NotReady.
- Pod recently became Ready but has not met `minReadySeconds`.

Hence "unavailable" covers broader cases than "missing a Pod".

### 3.7. `numberMisscheduled` — Pods on Nodes No Longer in Scope

**Meaning:** the number of nodes **running a DaemonSet Pod** that, under current evaluation, **should not** have that DaemonSet Pod.

Example:

1. Initially node `worker-b` has label `workload-pool=agent`, so the DaemonSet creates a Pod.
2. An admin removes/changes that label on the node, making it ineligible for the DaemonSet.
3. While the controller processes the change, the old Pod may still exist on that node.
4. `numberMisscheduled` can be greater than 0 before the controller reclaims the out-of-scope Pod.

**Do not interpret `MISSCHEDULED=1` as "the scheduler put a Pod on the wrong node by bug" in every case.** It reflects **re-evaluating node eligibility at the time the controller writes status**, which can shift due to labels/taints/constraints, not solely scheduler mistakes.

### 3.8. `observedGeneration` — Which Spec Version Has the Controller Read?

When you edit a DaemonSet spec, `metadata.generation` increments. `status.observedGeneration` reflects the configuration generation the controller has observed/processed.

If `observedGeneration` is **lower than** `metadata.generation`, status may lag behind your recent change; do not conclude yet that counters reflect the current spec version.

Some statuses also track collision/history details, but for coverage monitoring, node counters and observed generation are central.

## 4. Reading Counters by Scenario, Not in Isolation

### 4.1. Example of an Incompletely Covered DaemonSet

Suppose:

~~~yaml
status:
  desiredNumberScheduled: 5
  currentNumberScheduled: 4
  numberReady: 3
  numberAvailable: 2
  updatedNumberScheduled: 3
  numberUnavailable: 3
  numberMisscheduled: 1
~~~

You can visualize an **illustrative snapshot**:

| Node | Selected to Run? | Pod Present? | Ready? | Available? | New Template? |
| --- | --- | --- | --- | --- | --- |
| `worker-a` | Yes | Yes | Yes | Yes | Yes |
| `worker-b` | Yes | Yes | Yes | Yes | Yes |
| `worker-c` | Yes | Yes | Yes | Not yet | Yes |
| `worker-d` | Yes | Yes | No | No | No |
| `worker-e` | Yes | No | No | No | No |
| `worker-f` | **No** | **Old Pod present** | Excluded from target Ready | No | No |

From the table:

- `DESIRED=5`: `worker-a` through `worker-e` form the target set.
- `CURRENT=4`: a, b, c, d have Pods; e does not.
- `READY=3`: a, b, c are Ready.
- `AVAILABLE=2`: a, b satisfy Available.
- `UPDATED=3`: a, b, c are on the new template.
- `UNAVAILABLE=3`: c, d, e are not Available.
- `MISSCHEDULED=1`: f still has a Pod despite no longer being a target node.

This is **a consistent conceptual state model for learning**, not live execution data. Status counters update asynchronously via the API, so never insist that all arithmetic identities hold across an instantaneous snapshot.

### 4.2. Three "Uncovered" Categories to Distinguish

**Category A — missing Pod on target node:** the node is in `DESIRED` but has no DaemonSet Pod running/scheduled there. Typically involves admission/quota, controller, scheduling, capacity, affinity, or Pod creation delay.

**Category B — Pod present but unhealthy:** the node has a Pod, but containers are Waiting, restarting, failing probes, or below `minReadySeconds`. Focus on kubelet, image, node conditions, and the application.

**Category C — healthy but on an old version:** `READY=DESIRED` or `AVAILABLE=DESIRED`, yet `UPDATED<DESIRED`. This is a **rollout coverage** issue, not necessarily a missing active agent.

A clear operational report separates **Coverage**, **Health**, and **Version Convergence**:

| Dimension | Question | First Indicator |
| --- | --- | --- |
| Coverage | Which target nodes lack a Pod? | `desiredNumberScheduled` vs. `currentNumberScheduled` and node list |
| Health | Which nodes have an agent not yet serving? | `numberReady`, `numberAvailable`, Pods/Events |
| Version | Which nodes have not received the new Pod template? | `updatedNumberScheduled`, image/ControllerRevision |
| Scope hygiene | Which nodes still host a Pod despite being out of scope? | `numberMisscheduled` and labels/taints |

### 4.3. Do Not Overlook `DESIRED=0`

If a DaemonSet targets `workload-pool=agent` yet no node has that label:

~~~text
DESIRED=0, CURRENT=0, READY=0, AVAILABLE=0
~~~

Counters can be **completely valid per the spec**, yet for a policy requiring "every worker must have a security agent", this is an alarming scope bug.

Therefore, combine two checks:

1. **Daemons across all eligible nodes have converged per controller state.**
2. **The eligible node set actually matches organizational operational policy.**

## 5. `kubectl` Command Set for Monitoring DaemonSets

### 5.1. Verify Context and Namespace First

~~~bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl get namespaces
kubectl get daemonsets -A
~~~

**Do not casually pick `kube-system` to edit:** many DaemonSets there are CNI, `kube-proxy`, or critical operational components. Authorized read commands are appropriate; modify/delete commands do not belong in this observation exercise.

### 5.2. Inspect Status Tables and YAML

~~~bash
NS="demo"
DS="node-monitor"

kubectl -n "$NS" get daemonset "$DS" -o wide
kubectl -n "$NS" describe daemonset "$DS"
kubectl -n "$NS" get daemonset "$DS" -o yaml
kubectl -n "$NS" get daemonset "$DS" -o json
~~~

In YAML/JSON output, look for:

~~~text
metadata.generation
spec.selector
spec.template.metadata.labels
spec.template.spec.nodeSelector
spec.template.spec.affinity
spec.template.spec.tolerations
spec.template.spec.containers
spec.updateStrategy
spec.minReadySeconds
status.observedGeneration
status.desiredNumberScheduled
status.currentNumberScheduled
status.numberReady
status.numberAvailable
status.numberUnavailable
status.updatedNumberScheduled
status.numberMisscheduled
~~~

These are field names to inspect, not a YAML configuration to apply to the cluster.

### 5.3. Print Key Numbers Explicitly

Use `-o custom-columns` on a single DaemonSet:

~~~bash
kubectl -n "$NS" get daemonset "$DS" \
  -o custom-columns=NAME:.metadata.name,DESIRED:.status.desiredNumberScheduled,CURRENT:.status.currentNumberScheduled,READY:.status.numberReady,AVAILABLE:.status.numberAvailable,UPDATED:.status.updatedNumberScheduled,UNAVAILABLE:.status.numberUnavailable,MISSCHEDULED:.status.numberMisscheduled
~~~

To check generations:

~~~bash
kubectl -n "$NS" get daemonset "$DS" \
  -o custom-columns=NAME:.metadata.name,GENERATION:.metadata.generation,OBSERVED:.status.observedGeneration
~~~

When running multi-line commands in Windows PowerShell, the Bash `\` line continuation does not work the same way. Write them on **one line** or use line continuation syntax suitable for your shell.

### 5.4. List Pods Together with Their Actual Nodes

Get the real selector from `spec.selector` instead of guessing from the DaemonSet name. For example, if the Pod label is `app=node-monitor`:

~~~bash
kubectl -n "$NS" get pods -l app=node-monitor -o wide
kubectl -n "$NS" get pods -l app=node-monitor --show-labels
kubectl -n "$NS" get pods -l app=node-monitor \
  -o custom-columns=POD:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase,READY:.status.containerStatuses[*].ready
~~~

The `NODE` column is the key link connecting **Pod** to **node**. A `Pending` Pod may lack `spec.nodeName`; `NODE=<none>` does not mean "a node named none".

To prove a Pod belongs to a DaemonSet, check `metadata.ownerReferences` on the Pod rather than relying on labels that multiple controllers might share:

~~~bash
kubectl -n "$NS" get pod POD_NAME -o yaml
kubectl -n "$NS" describe pod POD_NAME
~~~

DaemonSet Pods typically have an `ownerReference` pointing directly to the DaemonSet, without an intermediate ReplicaSet.

### 5.5. View the Node Set and Real Constraints

~~~bash
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl get nodes -l workload-pool=agent -o wide
kubectl describe node NODE_NAME
~~~

`get nodes -l ...` filters only by **labels**; it does not evaluate taints, tolerations, node affinity, admission, or node health. For important runbooks, evaluate against **the current template** rather than equating "node has label" with "eligible node".

### 5.6. Inspect Events, Logs, and DaemonSet Updates

~~~bash
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
kubectl -n "$NS" describe daemonset "$DS"
kubectl -n "$NS" describe pod POD_NAME
kubectl -n "$NS" logs POD_NAME -c CONTAINER_NAME --tail=100
kubectl -n "$NS" logs POD_NAME -c CONTAINER_NAME --previous --tail=100

# Monitor rollout progress if updating.
kubectl -n "$NS" rollout status daemonset/"$DS" --timeout=180s
kubectl -n "$NS" rollout history daemonset/"$DS"
~~~

`logs --previous` is available only when a prior container instance existed and logs remain; if a Pod never started due to image pull/volume issues, read Events first. `rollout status` reports API controller progress; **it does not guarantee the agent is properly delivering logs/metrics to the backend**.

## 6. Finding Uncovered Node Names: Cross-Check Workflow

DaemonSet status only reports **counts**, not an `uncoveredNodes[]` list. You must construct a per-node table from multiple sources.

### Step 1 — Define Intended Scope

Record constraints from the DaemonSet:

- Namespace and DaemonSet name.
- `spec.selector` and Pod template labels.
- `nodeSelector` / node affinity; node OS/architecture if specified.
- Taints/tolerations (including auto-injected tolerations where applicable).
- Specific policies: workers only, GPU group, node pool, zone, production/lab environment.

**If organizational policy requires every Linux worker to have the agent, define "Linux worker" using trusted labels/roles in that cluster.** You cannot infer all non-control-plane nodes merely by looking for "worker" in the node name.

### Step 2 — List Target Nodes

~~~bash
# Illustrative label filter only:
kubectl get nodes -l workload-pool=agent -o wide
kubectl get nodes -l workload-pool=agent --show-labels
~~~

If the DaemonSet also uses affinity/taints, cross-check `get daemonset -o yaml` and `describe node`. Use **controller DESIRED** as the authoritative total once `observedGeneration` catches up, and use the node list from labels/taints as input to identify specific node names.

### Step 3 — List DaemonSet Pods by Node

~~~bash
kubectl -n "$NS" get pods -l app=node-monitor -o wide
kubectl -n "$NS" get daemonset "$DS" -o yaml
~~~

Match each Pod's `spec.nodeName` against every target node. If a target node does not appear in the Pod list, mark it **MISSING**. If a Pod exists with `READY=0/N`, mark it **PRESENT_NOT_READY**. If a Pod sits on a node outside the target set, mark it **OUT_OF_SCOPE**.

### Step 4 — Inspect Root Causes on Specific Nodes/Pods

| Node Category | Inspection Commands | Signals |
| --- | --- | --- |
| **MISSING** | `describe ds`, `get events`, `describe node` | Admission, taint, capacity, policy, controller not yet converged |
| **PRESENT_NOT_READY** | `describe pod`, `logs -c`, `describe node` | ImagePull, CrashLoop, readiness, CNI, volume, disk pressure |
| **PRESENT_READY_NOT_AVAILABLE** | `get ds -o yaml`, `describe pod` | `minReadySeconds` or flapping readiness |
| **PRESENT_OLD_VERSION** | `rollout history`, Pod image/ControllerRevision | Unfinished rollout, node drain/taint/capacity |
| **OUT_OF_SCOPE** | `get node --show-labels`, `describe node` | Node labels/taints changed, controller reclaiming Pod |

### Step 5 — Produce a Per-Node Report

Example **report template**, not live execution output:

| Node | Eligible | Pod | Pod Ready | Image/Revision | Conclusion |
| --- | --- | --- | --- | --- | --- |
| worker-a | Yes | node-monitor-a12 | 1/1 | v2 | COVERED_UPDATED |
| worker-b | Yes | node-monitor-b13 | 0/1 | v2 | PRESENT_NOT_READY |
| worker-c | Yes | — | — | — | MISSING |
| worker-d | Yes | node-monitor-d14 | 1/1 | v1 | COVERED_OLD |
| control-1 | No | — | — | — | EXCLUDED_EXPECTED |
| worker-e | No | node-monitor-e15 | 1/1 | v1 | MISSCHEDULED |

**Do not lump** `MISSING`, `PRESENT_NOT_READY`, and `COVERED_OLD` into one generic "DaemonSet broken" label: each requires a different remediation path.

## 7. DaemonSet Updates Can Temporarily Reduce Coverage

When the Pod template changes (image, env, probe, resource requests, etc.), the DaemonSet controller can use `RollingUpdate` to gradually replace old Pods with new Pods on eligible nodes.

### 7.1. `RollingUpdate` and `OnDelete`

| Strategy | How Existing Pods Are Replaced | What to Watch |
| --- | --- | --- |
| `RollingUpdate` | Controller proactively replaces Pods within rollout limits | Availability, capacity, `hostPort`, image/CNI readiness |
| `OnDelete` | Controller does not automatically replace all old Pods after template changes; Pods are replaced on deletion or other events | Must orchestrate per-node updates via runbook |

Do not confuse a **DaemonSet update** with a Deployment update: a DaemonSet targets *each specific node*, not an interchangeable Pod pool that can shift to other nodes without affecting coverage goals.

### 7.2. `maxUnavailable` and `maxSurge`

On Kubernetes versions that support them, DaemonSet `RollingUpdate` can configure:

~~~yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
~~~

Explanation:

- **`maxUnavailable`** bounds how many target nodes are permitted to lack an **Available** DaemonSet Pod during an active controller rollout.
- **`maxSurge`** allows creating updated Pods on nodes before deleting old Pods within appropriate limits, carrying its own conditions/warnings.
- Never set both to 0 simultaneously.
- When using percentages, Kubernetes rounds per each field's semantics; for DaemonSets, percentage limits typically round up relative to desired nodes.

**`hostPort`/host networking warning:** If an agent binds a fixed host port or single-instance host resource, creating an extra Pod on the same node (`maxSurge > 0`) can cause conflicts. Before enabling surge, check application constraints and your Kubernetes version.

### 7.3. `minReadySeconds`, Readiness, and Update Coverage

A DaemonSet with:

~~~yaml
spec:
  minReadySeconds: 10
~~~

requires new Pods to stay steadily Ready for that duration before counting as **Available**. During a rollout:

~~~text
DESIRED = 4
CURRENT = 4
READY = 4
AVAILABLE = 3
UPDATED = 2
~~~

this can indicate one new Pod just became Ready without meeting the duration threshold yet, while two nodes still run the old revision. Therefore, completion criteria should check **both availability and updated node count**, not only the READY column.

### 7.4. ControllerRevision and Rollout History

DaemonSets use **ControllerRevision** objects to store Pod template change history for rollbacks. They **do not create ReplicaSets** like Deployments.

~~~bash
kubectl -n "$NS" rollout history daemonset/"$DS"
kubectl -n "$NS" get controllerrevisions
kubectl -n "$NS" describe daemonset "$DS"
~~~

Some `kubectl` versions support:

~~~bash
# Only with proper ownership/change process and retained revision:
# kubectl -n "$NS" rollout undo daemonset/"$DS"
~~~

Rolling back a template does not automatically fix broken nodes, CNI, disks, Secrets, or data outside the Pod. For CNI/CSI/system DaemonSets, roll back per runbook and control dependencies—**never test by running undo indiscriminately**.

### 7.5. New Nodes Joining During a Rollout

When a new node joins and is eligible:

- `DESIRED` can increase.
- The controller must create a DaemonSet Pod for the new node.
- The Pod may need time to pull the image and pass readiness, so `CURRENT/READY/AVAILABLE` lag temporarily.
- An ongoing template rollout makes `UPDATED` and `AVAILABLE` shift dynamically.

Thus, monitor over a **time window** and account for node inventory stability rather than firing overly sensitive alerts on a few-second snapshot.

## 8. Safe Hands-On Lab: Running the Agent Only on Selected Lab Nodes

Lab objectives:

1. Use a DaemonSet to create **one Pod on each lab node carrying a designated label**, without affecting all cluster nodes.
2. Observe `DESIRED/CURRENT/READY/AVAILABLE` and Pod placement.
3. Simulate an agent that is **NotReady while its container keeps running** via a temporary readiness file; observe why `CURRENT` can stay unchanged while `READY` drops.
4. Restore readiness **without deleting the Pod**.
5. Clean up strictly within scope.

### 8.1. Prerequisites and Warnings

The lab uses namespace `ds-observe` and dedicated node label `training.example.com/daemonset-lab=true`. Proceed only when:

- You have a **learning cluster** and permissions to create namespaces/DaemonSets/Pods.
- You have **dedicated lab nodes** where you are permitted to add/remove labels; never edit labels on production or shared nodes.
- The cluster can pull the BusyBox image, satisfies applicable Pod Security, and has available CPU/RAM.
- You recorded prior node state/labels and know how to clean up.

**If you lack `update/patch nodes` permissions, do not attempt to bypass access controls.** You can still complete the entire learning exercise **read-only** using Sections 5–6 against an existing DaemonSet, or ask an administrator to provision a lab node pool.

### 8.2. Non-Privileged DaemonSet Manifest

Save as `node-coverage-lab.yaml` on your workstation:

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-coverage-lab
  namespace: ds-observe
  labels:
    app: node-coverage-lab
spec:
  selector:
    matchLabels:
      app: node-coverage-lab
  minReadySeconds: 5
  revisionHistoryLimit: 3
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 0
  template:
    metadata:
      labels:
        app: node-coverage-lab
    spec:
      nodeSelector:
        training.example.com/daemonset-lab: "true"
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: agent
          image: busybox:1.36
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Start agent $POD_NAME on node $NODE_NAME"
              touch /health/ready
              while true; do
                echo "heartbeat: pod=$POD_NAME node=$NODE_NAME at=$(date -u)"
                sleep 20
              done
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /health/ready"]
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: health
              mountPath: /health
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: health
          emptyDir: {}
~~~

**Why not use privileged/hostPath/hostNetwork?** The lab agent only needs to print heartbeats and check a file inside `emptyDir`. It does not need to read the node filesystem or modify node networking. Real production agents may require elevated privileges, but never copy high privileges into a counter-observation lab.

**About `fsGroup`:** the container runs non-root; `fsGroup` gives the process group appropriate permissions on supported volumes (`emptyDir` here) to create and remove `/health/ready`. If cluster policies or a different image cause permission errors, check Events and mount permissions—never strip out the entire security context to "fix" an error.

### 8.3. Select and Label the Right Lab Node

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide

# Replace with the DEDICATED LAB NODE name you are authorized to label.
LAB_NODE="worker-lab-1"

# Read-only check before labeling:
kubectl get node "$LAB_NODE" --show-labels
kubectl describe node "$LAB_NODE"

# Only if you manage this node and the label does not already exist:
kubectl label node "$LAB_NODE" training.example.com/daemonset-lab=true
~~~

If the node already carries a label with the same key, **do not use `--overwrite`** without knowing its purpose and owner. `worker-lab-1` is a placeholder, not a default Kubernetes node name.

Create the dedicated lab namespace if it does not exist and you are permitted:

~~~bash
kubectl create namespace ds-observe
kubectl apply -f node-coverage-lab.yaml
~~~

If you created the namespace earlier, skip creating it again. If it belongs to someone else, do not apply manifests or delete it; pick another authorized namespace and update `metadata.namespace` in the file.

### 8.4. Inspect Coverage When One Node Is Selected

~~~bash
kubectl -n ds-observe get daemonset node-coverage-lab -o wide
kubectl -n ds-observe describe daemonset node-coverage-lab
kubectl -n ds-observe get pods -l app=node-coverage-lab -o wide
kubectl get nodes -l training.example.com/daemonset-lab=true -o wide
~~~

Once the controller/scheduler/kubelet converge, with **exactly one eligible node**, you should see:

~~~text
DESIRED=1  CURRENT=1  READY=1  UP-TO-DATE=1  AVAILABLE=1
~~~

If `DESIRED=0` despite the node carrying the label, check taints, selectors, affinity, and cluster conditions. If `CURRENT=1 READY=0`, inspect Pods/Events and probes.

### 8.5. Simulate an Agent Being NotReady Without Crashing

Fetch the **actual lab Pod name**:

~~~bash
kubectl -n ds-observe get pods -l app=node-coverage-lab -o wide
~~~

Set the variable from the output and run only after verifying the Pod belongs to **node-coverage-lab**:

~~~bash
LAB_POD="node-coverage-lab-REPLACE_REAL_NAME"

# Remove the check file inside the temp volume (not node data).
kubectl -n ds-observe exec "$LAB_POD" -c agent -- \
  rm -f /health/ready

# Wait a few readiness probe cycles and observe.
kubectl -n ds-observe get pods -l app=node-coverage-lab
kubectl -n ds-observe get daemonset node-coverage-lab -o wide
kubectl -n ds-observe describe pod "$LAB_POD"
~~~

While the file is missing:

- The container **keeps running** and printing heartbeats.
- The readiness probe fails, turning the Pod **NotReady** after the configured threshold.
- `CURRENT` typically stays 1 (the node still has the DaemonSet Pod).
- `READY`/`AVAILABLE` drop to 0.
- `restartCount` **does not necessarily increment** because the lab **has no liveness probe**; readiness failure does not directly restart a container.

This is a vital exercise to distinguish **coverage by presence** from **coverage by serviceability**.

### 8.6. Restore Readiness in Place

~~~bash
kubectl -n ds-observe exec "$LAB_POD" -c agent -- \
  touch /health/ready

kubectl -n ds-observe get pods -l app=node-coverage-lab -w
~~~

Press Ctrl+C once Ready returns. Then:

~~~bash
kubectl -n ds-observe get daemonset node-coverage-lab -o wide
kubectl -n ds-observe logs "$LAB_POD" -c agent --tail=10
~~~

`READY` may return to 1 before `AVAILABLE` because of `minReadySeconds: 5`. Recreating a readiness file does not mean production agents should fake readiness regardless of actual health; this is purely a **simulation** to understand DaemonSet counters.

### 8.7. Optional: Expand Coverage to Two Lab Nodes

Only if you have a **second node** you own and are permitted to label, attach the same label:

~~~bash
# Optional, only on a second approved lab node.
# SECOND_LAB_NODE="worker-lab-2"
# kubectl label node "$SECOND_LAB_NODE" training.example.com/daemonset-lab=true

# Observe as the target node set changes:
kubectl -n ds-observe get daemonset node-coverage-lab -o wide
kubectl -n ds-observe get pods -l app=node-coverage-lab -o wide
~~~

`DESIRED` can increase from 1 to 2, followed by `CURRENT/READY/AVAILABLE` converging. **Never use a control-plane or shared node** just to make the numbers look nice. If the cluster has only one lab node, skip this step.

### 8.8. Controlled Lab Cleanup

Before cleaning up, restore readiness (if not already done), verify the DaemonSet only owns lab Pods, then run:

~~~bash
# Delete only this lesson's DaemonSet.
kubectl -n ds-observe delete -f node-coverage-lab.yaml

# Confirm no Pods owned by this DaemonSet remain.
kubectl -n ds-observe get pods -l app=node-coverage-lab

# Remove ONLY the label YOU added on the lab node when unused elsewhere.
kubectl label node "$LAB_NODE" training.example.com/daemonset-lab-

# If you labeled a second lab node, remove that label there too.
# kubectl label node "$SECOND_LAB_NODE" training.example.com/daemonset-lab-
~~~

If namespace `ds-observe` was created solely by you and **contains no other objects**, you may delete the namespace per lab procedures; never delete shared namespaces.

**Never delete real DaemonSets in `kube-system`**, never run `kubectl delete ds --all -A`, and never remove labels on other nodes. This lesson **does not require** disrupting networking or security agents on a real cluster.

## 9. Tracking with Metrics and Alerts

`kubectl get` suits interactive diagnosis, whereas production needs time-series metrics. If the cluster runs **kube-state-metrics**, common metrics for DaemonSet status include:

~~~text
kube_daemonset_status_desired_number_scheduled
kube_daemonset_status_current_number_scheduled
kube_daemonset_status_number_ready
kube_daemonset_status_number_available
kube_daemonset_status_updated_number_scheduled
kube_daemonset_status_number_misscheduled
~~~

Metric names, labels, and completeness can vary by version/collector; **verify live data** before writing alert rules. `kube-state-metrics` reflects Kubernetes object status, not live log/metric throughput from agents to backends.

### 9.1. Coverage and Availability Ratios

When `DESIRED > 0`:

\[
\text{Presence coverage} =
\frac{\text{currentNumberScheduled}}{\text{desiredNumberScheduled}}
\]

\[
\text{Ready coverage} =
\frac{\text{numberReady}}{\text{desiredNumberScheduled}}
\]

\[
\text{Available coverage} =
\frac{\text{numberAvailable}}{\text{desiredNumberScheduled}}
\]

\[
\text{Version coverage} =
\frac{\text{updatedNumberScheduled}}{\text{desiredNumberScheduled}}
\]

For example, with `DESIRED=10`, `CURRENT=9`, `READY=8`, `AVAILABLE=7`, and `UPDATED=8`:

| Metric | Value |
| --- | --- |
| Presence coverage | 9/10 = **90%** |
| Ready coverage | 8/10 = **80%** |
| Available coverage | 7/10 = **70%** |
| Version coverage | 8/10 = **80%** |

**Watch out for division by zero:** when `DESIRED=0`, **do not divide by 0** or default to "100% healthy". Proper classification depends on policy: is having zero target nodes **EXPECTED_EMPTY** or **UNEXPECTED_ZERO_TARGETS**?

**Do not replace ratios with raw Pod counts** when node counts fluctuate via autoscaling. Eight Ready agents when 8 eligible nodes exist is very different from 8 Ready agents out of 20 eligible nodes.

### 9.2. Alert Design Patterns

Alerts can follow these patterns:

| Alert | Conceptual Condition | Why a Wait Window Is Needed |
| --- | --- | --- |
| **Coverage missing** | `desiredNumberScheduled > currentNumberScheduled` | New node joining cluster / controller converging |
| **Unhealthy agent** | `currentNumberScheduled > numberReady` or `desired > available` | Image pull / startup / `minReadySeconds` latency |
| **Rollout incomplete** | `desiredNumberScheduled > updatedNumberScheduled` persisting past rollout window | Normal update may be underway |
| **Out-of-scope Pod** | `numberMisscheduled > 0` persisting | Node labels/taints just changed; controller cleaning up |
| **Unexpected zero desired** | `desiredNumberScheduled = 0` in a pool requiring an agent | Misconfigured selector or accidentally empty node pool |
| **Agent not delivering** | Log/metric ingest rate or business heartbeat disappears | Pod Ready does not guarantee data reaches destination |

Not every `desired > ready` needs an urgent page: a security/CNI DaemonSet has a stricter SLO than an experimental log agent. Define **severity**, affected node count, failure duration, and real impact before setting thresholds.

### 9.3. Illustrative PromQL Queries

Assuming `kube-state-metrics` exposes those metrics with `namespace` and `daemonset` labels as commonly configured:

~~~promql
# Target nodes currently missing a Pod per status summary.
kube_daemonset_status_desired_number_scheduled{namespace="ds-observe",daemonset="node-coverage-lab"}
-
kube_daemonset_status_current_number_scheduled{namespace="ds-observe",daemonset="node-coverage-lab"}
~~~

~~~promql
# Target nodes without a Ready Pod yet.
kube_daemonset_status_desired_number_scheduled{namespace="ds-observe",daemonset="node-coverage-lab"}
-
kube_daemonset_status_number_ready{namespace="ds-observe",daemonset="node-coverage-lab"}
~~~

~~~promql
# Pods running on nodes outside the DaemonSet's scope.
kube_daemonset_status_number_misscheduled{namespace="ds-observe",daemonset="node-coverage-lab"} > 0
~~~

These are **query concepts** for learning. Production PromQL should verify actual labels, guard against missing series, account for multi-cluster setups, and set appropriate `for:` clauses in alert rules. Never treat a simple subtraction expression as absolute truth while status lags or metrics update asynchronously.

### 9.4. Monitoring by Node or by DaemonSet?

Aggregate DaemonSet metrics tell you **there is a problem**, whereas finding **which node** requires mapping Pods → `spec.nodeName` and Pod status. For a detailed dashboard, combine:

- Node readiness, taints, labels, and node inventory.
- Kubernetes Pod info/owner, Pod readiness, container waiting reasons, `restartCount`.
- DaemonSet status and rolled-out revision/image.
- Application metrics: log events forwarded, scrape success, backlog, buffer/queue size.

**Do not use `numberReady` as the sole proxy for collector success.** An agent can run healthily yet fail to ship data due to credentials, TLS, NetworkPolicy, or backend overload.

## 10. Troubleshooting: DaemonSet Not Covering Enough Nodes

### 10.1. Decision Flow

~~~mermaid
flowchart TD
    A["DESIRED/CURRENT/READY/AVAILABLE not met"] --> B["Check context, namespace, DaemonSet generation"]
    B --> C["Cross-check node selector, affinity, taints/tolerations"]
    C --> D{"Target node has DaemonSet Pod?"}
    D -->|No| E["Controller events, admission, quota, scheduler, capacity"]
    D -->|Yes| F{"Pod scheduled to the right node?"}
    F -->|Not yet| G["FailedScheduling events, constraints, resources"]
    F -->|Yes| H{"Pod/container Ready?"}
    H -->|No| I["Describe Pod, logs, image pull, probes, volume/CNI"]
    H -->|Yes| J{"Available and template updated?"}
    J -->|Not yet| K["minReadySeconds, rolling update, revision, hostPort conflict"]
    J -->|Yes| L["Verify agent is actually shipping/collecting data"]
~~~

### 10.2. Scenario A — `DESIRED=0` Despite Cluster Having Nodes

**Symptom:** DaemonSet shows 0 desired/current/ready; users think it "cannot run".

**Possibilities:**

- `nodeSelector` picks a nonexistent label or mismatched value.
- All current nodes fall outside affinity/taints/tolerations.
- The cluster has no nodes in the specified pool/OS/architecture.
- Current cluster/context points to the wrong environment.

**Checks:**

~~~bash
kubectl config current-context
kubectl -n "$NS" get daemonset "$DS" -o yaml
kubectl get nodes --show-labels
kubectl get nodes -o wide
~~~

**Resolution:** confirm **target scope per operational requirements** before editing labels or selectors; never label nodes indiscriminately just to force DESIRED up. If that pool is intentionally empty right now, 0 may be valid.

### 10.3. Scenario B — `DESIRED=6 CURRENT=5`

**Symptom:** one target node lacks an agent Pod.

**Approach:** compare the target node list against `pods -o wide` to identify the missing node. If a `Pending` Pod exists with no node assigned, inspect `describe pod` and Events. If no Pod exists at all for that node, inspect `describe daemonset` and Pod-creation/admission/quota errors.

Do not identify missing Pods by **counting index positions in the Pod list**, because DaemonSet Pod names do not embed readable node names by default.

### 10.4. Scenario C — `CURRENT=DESIRED` but `READY` Is Low

**Symptom:** Pods exist on all target nodes, yet some are not ready.

| Pod Signal | What to Investigate |
| --- | --- |
| `ImagePullBackOff` | Registry, tag/digest, credentials, DNS/network from node |
| `CrashLoopBackOff` | Process exit, config, OOM, liveness/startup, `logs --previous` |
| `Running` with `0/1 Ready` | Readiness probe, app dependencies, port/path/health command |
| `Pending`, `FailedMount` | CSI/host volume permissions, node disk |
| Prolonged `ContainerCreating` | Runtime, CNI, image pull, mounts |
| `Evicted` | Node memory/disk pressure, kubelet eviction |

Low `READY` is never fixed by changing `spec.replicas` (DaemonSet has no such field). Investigate **the Pod on the specific node** and runtime conditions.

### 10.5. Scenario D — `READY=DESIRED` but `AVAILABLE` Is Low

**Symptom:** All Pods are Ready, yet the DaemonSet is not fully Available.

**Common explanation:** `minReadySeconds` requires Pods to stay continuously Ready long enough; or status/controller/metrics have not finished syncing at the moment you looked. Check `spec.minReadySeconds`, Pod readiness transitions, and Events, and re-check after a reasonable interval.

Do not bump resources or mass-restart Pods when they just turned Ready during a rollout.

### 10.6. Scenario E — `UP-TO-DATE` Is Low

**Symptom:** agent v1 still runs on several nodes even though the DaemonSet template changed to v2.

Check:

~~~bash
kubectl -n "$NS" get daemonset "$DS" -o yaml
kubectl -n "$NS" rollout status daemonset/"$DS" --timeout=180s
kubectl -n "$NS" rollout history daemonset/"$DS"
kubectl -n "$NS" get pods -l app=node-monitor -o wide
~~~

Check `updateStrategy`: if set to `OnDelete`, the controller may be **waiting for operators to replace Pods selectively**. If `RollingUpdate`, check `maxUnavailable`, `maxSurge`, readiness, capacity, and `hostPort`. Never force-update CNI/security agents by deleting every Pod at once.

### 10.7. Scenario F — `MISSCHEDULED>0`

**Symptom:** an agent Pod exists on a node where the DaemonSet should no longer run.

Possibilities:

- The node's label just changed and no longer matches the selector.
- Node taints/policies changed; the controller is reclaiming the old Pod.
- Template and old Pod still differ in version/constraints, creating a transient state.

Identify **exactly which node holds the out-of-scope Pod**, inspect labels/taints, DaemonSet selector, and `ownerReferences`. If within convergence time, watch the controller. Never hastily delete Pods of critical infrastructure DaemonSets without knowing the impact.

### 10.8. Scenario G — Agent Not Running on Control-Plane Nodes

If control-plane nodes carry `node-role.kubernetes.io/control-plane:NoSchedule` or are excluded by `nodeSelector`, the DaemonSet may **intentionally exclude** those nodes. This may be by design.

Before adding a toleration, ask:

1. Does the agent truly need to run on the control plane?
2. Do its host read/`privileged`/`hostNetwork` rights pose a risk?
3. Do control-plane nodes have sufficient CPU/RAM capacity?
4. Does your managed Kubernetes provider allow scheduling Pods onto the control plane?

On many managed services, control-plane nodes are not exposed as schedulable worker nodes. You cannot "increase control-plane coverage" by patching a DaemonSet in those environments.

### 10.9. Scenario H — Frequent Node Autoscaling Causes Coverage Fluctuations

When Cluster Autoscaler or automatic node provisioning adds/removes nodes:

- `DESIRED` rises/falls with the eligible node set.
- The agent needs time to pull its image and become Ready.
- Drained/removed nodes can briefly put Pods into transitional states.

Alerts should include appropriate wait windows and track **agent convergence latency after Node Ready**. Do not alert solely on a single `desired != available` snapshot without considering node churn and SLOs.

## 11. Case Study: Security Agent Missing on One Linux Worker

A cluster has six nodes:

~~~text
linux-a  workload-pool=security  Ready
linux-b  workload-pool=security  Ready
linux-c  workload-pool=security  Ready
linux-d  workload-pool=security  Ready
linux-e  workload-pool=security  NotReady
control  role=control-plane, tainted
~~~

Policy requires the agent on **every worker with `workload-pool=security`**, not on the control plane. The DaemonSet reports:

~~~text
DESIRED=5 CURRENT=4 READY=3 UP-TO-DATE=4 AVAILABLE=3
~~~

### 11.1. Investigating Coverage

First map Pods to nodes:

| Node | Selected? | Agent Pod | Ready | Assessment |
| --- | --- | --- | --- | --- |
| linux-a | Yes | Yes | Yes | Covered |
| linux-b | Yes | Yes | Yes | Covered |
| linux-c | Yes | Yes | Yes | Covered |
| linux-d | Yes | Yes | **No** | Present but unhealthy |
| linux-e | Yes | **No** | No | Missing Pod |
| control | No | No | — | Excluded per policy |

### 11.2. Investigating Distinct Root Causes

**linux-d:** Pod Events show readiness probe failure because the agent has not connected to the backend. Check proxy, TLS, NetworkPolicy, credentials, and backend endpoint. No extra Pod needs to be created on this node.

**linux-e:** node is NotReady and has no agent Pod. Check Node conditions, taints, kubelet connectivity, and scheduling/Pod creation. Do not drop the node from your counts just because it is NotReady if the controller still considers it in scope for the agent.

**control:** excluded by policy, so no agent is needed. Increasing Pod counts just to match total cluster nodes would violate the design goal.

### 11.3. Clear Report Output

~~~text
DaemonSet: security-agent
Expected scope: 5 Linux workers (label workload-pool=security)
Desired: 5
Current: 4
Ready: 3
Available: 3
Missing on: linux-e (Node NotReady; investigating kubelet/network)
Unhealthy on: linux-d (Pod present; readiness/backend connection)
Excluded intentionally: control
Next actions:
  - Restore Node conditions and Pod execution capability on linux-e
  - Inspect agent -> backend connectivity on linux-d
  - Verify ingestion/heartbeat once READY and AVAILABLE converge
~~~

This is an **analysis template**, not live state from a learner's system. It illustrates how two incompletely covered nodes can require **two completely different fixes**.

## 12. Self-Check Exercises

### Exercise 1 — Why Doesn't a DaemonSet Have `replicas`?

A cluster has four nodes, of which three workers carry `node-pool=observability`. A DaemonSet selects that label. What is the desired Pod count, and who decides it?

**Suggested answer:** Once the controller converges and assuming no other constraints exclude nodes, **DESIRED=3**. The DaemonSet controller determines it from the target node set rather than `spec.replicas`.

### Exercise 2 — `CURRENT` and `READY`

A DaemonSet reports `DESIRED=6 CURRENT=6 READY=4`. Are two Pods definitely missing?

**Suggested answer:** No. Pods may already exist on all six target nodes, while two nodes have **NotReady** Pods. Check Pod/container readiness, logs, Events, and node health.

### Exercise 3 — `AVAILABLE` Lower Than `READY`

A DaemonSet has `minReadySeconds: 15` and reports `DESIRED=3 READY=3 AVAILABLE=2`. Why?

**Suggested answer:** One Pod may have just become Ready without staying Ready for 15 continuous seconds yet, or status has not synced. Observe readiness duration and Pod conditions instead of creating extra Pods.

### Exercise 4 — Low `UP-TO-DATE` While All Agents Are Ready

DaemonSet `DESIRED=10 READY=10 UPDATED=7`. What does this tell you about the rollout?

**Suggested answer:** All target nodes currently have Ready agents, but **three nodes are not yet recorded on the new Pod template**. Check update strategy, Pod images/revisions, and rollout progress.

### Exercise 5 — `MISSCHEDULED=2`

Two nodes recently had `workload-pool=agent` removed yet still host agent Pods for a few minutes. How might status behave?

**Suggested answer:** Nodes with Pods that are no longer in scope can temporarily raise `numberMisscheduled`. The controller needs time to re-evaluate and reclaim Pods; inspect labels/taints, ownership, and progress.

### Exercise 6 — Desired Equals 0

A security DaemonSet reports `DESIRED=0 CURRENT=0 READY=0`. Can you rate it 100% healthy?

**Suggested answer:** Not without context. You must check which nodes policy requires protecting; if no nodes qualify by design, it may be expected, whereas if Linux workers exist that require protection, this is a scope-coverage failure.

### Exercise 7 — Pods on Control-Plane Nodes

A DaemonSet does not run on control-plane nodes tainted `NoSchedule`, even though the container image is compatible. What should you do before adding a toleration?

**Suggested answer:** Confirm whether the agent is actually needed on the control plane, whether the provider allows scheduling there, permissions/performance impact, and selector/affinity rules. Never add tolerations solely to increase DESIRED.

### Exercise 8 — Does Pod NotReady Increment `restartCount`?

In the `node-coverage-lab` exercise, `/health/ready` is deleted; the container keeps printing heartbeats and `READY` drops. Must `restartCount` increase?

**Suggested answer:** No. **Readiness failure** does not directly restart a container; `CURRENT` may stay unchanged while `READY/AVAILABLE` drop. Liveness/startup failures or process exits trigger restarts per policy.

### Exercise 9 — New Node Joins Cluster

A DaemonSet is at `DESIRED=5 READY=5`. A sixth eligible worker joins and right then `DESIRED=6 READY=5`. Is this always a severe incident?

**Suggested answer:** Not necessarily. The controller must create the Pod, the scheduler assigns it, the runtime pulls the image, and probes run. Measure convergence time and SLOs rather than alerting immediately on a single snapshot.

### Exercise 10 — Two Pods of a DaemonSet on One Node During Rollout

During an update, you see two Pods belonging to the same DaemonSet on one node. Is the controller definitely malfunctioning?

**Suggested answer:** Not necessarily. If the strategy and Kubernetes version allow `maxSurge>0`, old and new Pods can coexist briefly on a node. Inspect `updateStrategy`, revisions, `hostPort` conflicts, and status. Never use raw Pod totals as the sole measure of covered nodes.

### Exercise 11 — Cordoning a Node

You cordon a worker for maintenance, yet the DaemonSet keeps running and later even gets a Pod created there. Is the DaemonSet ignoring the scheduler?

**Suggested answer:** No. DaemonSets have special tolerations, including for unschedulable nodes in modern Kubernetes; behavior depends on scheduling/node policies. Cordoning is not equivalent to removing/excluding a node from a DaemonSet.

### Exercise 12 — Finding the Node Missing an Agent

You see `DESIRED=4 CURRENT=3`, yet the DaemonSet table does not list the missing node's name. Which data sources must you combine?

**Suggested answer:** DaemonSet spec selector/affinity/tolerations, node list/labels/taints, Pod labels/ownerReferences, `spec.nodeName`, Pod readiness, and Events. Match each target node against Pod presence to locate **MISSING**.

### Exercise 13 — Agent Ready Yet No Data Arriving

All nodes have Ready agents (`AVAILABLE=DESIRED`), yet central logging receives no logs from three nodes. Conclusion?

**Suggested answer:** Kubernetes readiness only reflects the defined probe; inspect log/metric ingestion, buffers, TLS, NetworkPolicy, backend, and credentials. **Infrastructure coverage does not guarantee a collector's business outcome.**

### Exercise 14 — What Not to Do to a CNI DaemonSet

A CNI DaemonSet in `kube-system` has one NotReady Pod. A teammate proposes `kubectl delete ds cni-plugin -n kube-system` and recreating it. Why is that dangerous?

**Suggested answer:** CNI is foundational network infrastructure; deleting the entire DaemonSet can disrupt networking across many nodes. Follow the runbook, investigate the specific node/Pod, assess impact, and apply controlled fixes only.

## 13. Operational Checklist and Summary

### 13.1. Coverage Assessment Checklist

- [ ] Confirm context, namespace, DaemonSet name, and read permissions.
- [ ] Define policy for **which nodes must be covered**; never use total cluster nodes as denominator if exclusions apply.
- [ ] Inspect `nodeSelector`, affinity, tolerations, and node labels/taints.
- [ ] Check `metadata.generation` and `status.observedGeneration`.
- [ ] Record **DESIRED, CURRENT, READY, AVAILABLE, UPDATED, UNAVAILABLE, MISSCHEDULED**.
- [ ] Map Pods to nodes via `kubectl get pods -o wide` and `spec.nodeName`.
- [ ] Classify each node: **MISSING**, **PRESENT_NOT_READY**, **READY_NOT_AVAILABLE**, **COVERED_OLD**, **MISSCHEDULED**, or **COVERED_UPDATED**.
- [ ] Inspect Events, image pulls, container logs, node conditions, readiness, and resources.
- [ ] If rolling out, inspect `updateStrategy`, `minReadySeconds`, `maxUnavailable`, `maxSurge`, and Pod revisions.
- [ ] Allow convergence time after node autoscaling/rollouts before declaring an incident.
- [ ] Verify **the agent is actually performing its job** via metrics/heartbeats/log ingestion, not only Pod Ready.
- [ ] Do not delete/restart system DaemonSets or modify node labels/taints out of scope.

### 13.2. Four Decision Questions

| Question | Metric / Observation Needed | Meaning |
| --- | --- | --- |
| **Which nodes should have a Pod?** | Node policy + DaemonSet selector/taints/affinity + `DESIRED` | Establishes the valid denominator |
| **Which nodes already have a Pod?** | `CURRENT` + Pod `spec.nodeName`/owner | Identifies truly missing Pods |
| **Is that Pod working?** | `READY`, `AVAILABLE` + probes/logs/Events | Measures coverage health quality |
| **Is the node on the right version/scope?** | `UPDATED`, `MISSCHEDULED` + template/image/labels | Tracks rollout and placement hygiene |

**Core principle:** A DaemonSet wants a Pod on **every eligible node**, not a fixed replica count. Therefore, **`DESIRED`** defines target scope, **`CURRENT`** measures presence, **`READY/AVAILABLE`** measure Kubernetes-level health, **`UPDATED`** measures version convergence, and **`MISSCHEDULED`** flags out-of-scope Pods.

To find **uncovered nodes**, always trace **DaemonSet spec → eligible node set → Pod on each node → readiness/availability → actual agent health**. This gives verifiable desired-state tracking, avoids confusing a running Pod with a serving Pod, and ensures safe DaemonSet operation alongside networking, storage, scheduling, RBAC, autoscaling, and Kubernetes cluster troubleshooting.
