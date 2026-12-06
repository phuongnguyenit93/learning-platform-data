# Scheduler Node Filtering, Scoring, and Pod Binding Steps

When you create a Pod in Kubernetes, you declare the **desired state**: which containers need to run, how much CPU/memory they need, and whether there are requirements for nodes, geographic zones, volumes, or policies for placing Pods close to or apart from other Pods. Kubernetes must answer the question: **Which node will this Pod run on?**

The answer is not simply picking the node with the most free CPU. **kube-scheduler** must find nodes that **satisfy all mandatory conditions**, then compare eligible nodes using multiple **preference** criteria, and finally **bind the Pod to a node**. Only after that does the kubelet on the selected node execute the steps to create the sandbox, mount volumes, pull images, and start containers.

This lesson belongs to the **Pod Scheduling** chapter of the Kubernetes track, connecting knowledge of Pods/Deployments/Services, networking, storage, scheduling, RBAC, and autoscaling to workload deployment, monitoring, and troubleshooting. The focus is on the **Filter → Score → Bind** flow in the Scheduling Framework and how to use real evidence to diagnose `Pending` Pods.

After this lesson, you will be able to:

- Explain the difference between an **unscheduled Pod**, a **Pod bound to a node**, and a **Pod ready to serve**.
- Describe the main phases of a scheduling cycle, from the queue to `Filter`, `Score`, and `Bind`.
- Identify **hard** constraints such as requests, taints, node selector, required affinity, topology, and PVCs; distinguish them from **soft** preferences.
- Understand how the scheduler weighs scores, plugin weights, and real-world deployment constraints.
- Inspect `PodScheduled`, `spec.nodeName`, and Events; practice diagnosing `FailedScheduling` **without modifying production nodes**.
- Determine whether an issue lies in the scheduler, admission, storage, image pull, or kubelet, avoiding misdirected fixes.

## 1. Where Does the Scheduler Sit in the Kubernetes Architecture?

A Deployment requests three replicas, but it does not choose nodes itself. The Deployment controller manages a ReplicaSet, the ReplicaSet creates Pods, the scheduler decides **the appropriate node for each unassigned Pod**, and the kubelet on the selected node executes the Pod.

~~~mermaid
flowchart TB
    U["User/CI applies Deployment"] --> API["API server"]
    API --> D["Deployment controller"]
    D --> RS["ReplicaSet controller"]
    RS --> P["Pod without spec.nodeName"]
    P --> S["kube-scheduler"]
    S --> F["Filter: which nodes are eligible?"]
    F --> SC["Score: which node is preferred?"]
    SC --> B["Bind Pod to a node"]
    B --> K["kubelet on the node"]
    K --> R["Container runtime / CNI / CSI"]
    R --> C["Container runs, probes check health"]
~~~

Key points:

- The **API server** receives and stores object state, applying authentication, authorization, and admission.
- **Controllers** work to create resources to achieve the desired replica count or conditions.
- The **Scheduler** selects where to place the Pod; it does not run containers directly.
- The **Kubelet** on the assigned node implements the Pod spec, coordinating with the container runtime, network, and volumes.
- **CNI/CSI** and other controllers can cause a Pod to get stuck at container creation even after the scheduler has chosen a node.

By default, a Pod that does not specify a custom scheduler is usually handled by the scheduler named `default-scheduler`. If `spec.schedulerName` points to another scheduler, the default scheduler does not automatically take over that work.

### 1.1. Three Easily Confused States

| Status | Evidence | What Has Happened | What Is Not Guaranteed |
| --- | --- | --- | --- |
| **Unassigned to a node** | `spec.nodeName` is empty; `PodScheduled=False` with an appropriate reason | Pod exists in the API, but node selection/binding has not succeeded | Containers are not yet created |
| **Assigned to a node** | `spec.nodeName` has a value; `PodScheduled=True` | The scheduler (or another binding mechanism) has selected a node | Image might not be pulled yet, volume might not be mounted, Pod might not be Ready |
| **Ready** | `Ready=True`, container readiness satisfied | Pod has met readiness conditions reported by kubelet/probes | Does not automatically prove the application has no business-logic errors |

In `kubectl get pod`, the `STATUS` column—such as `Pending`, `ContainerCreating`, or `ImagePullBackOff`—is a useful summary, but it cannot replace `spec.nodeName`, Pod Conditions, and Events.

A Pod can be **Pending while already having a nodeName** due to image pull or volume mount errors. In that case, adding CPU or editing node affinity will not fix the error.

## 2. From Pod Object to the Scheduler Queue

When a Pod is created and configured to be handled by the scheduler, the normal condition is that the Pod **does not yet have `spec.nodeName`**. The scheduler watches Pods via the API/informer, keeps information about relevant nodes and Pods in cache, and places the Pod into the scheduling queue.

### 2.1. API Admission Happens Before the Scheduler

Before a Pod validly exists in the API, admission can apply policies:

- `ResourceQuota` limits total resources within a namespace.
- `LimitRange` applies defaults or validates resource limits.
- Pod Security Admission or ValidatingAdmissionPolicy rejects invalid configurations.
- Mutating admission can inject sidecars, requests, or scheduling constraints.
- RBAC can reject `create pods` requests from the very beginning.

**If Pod creation is rejected by the API**, there is no new Pod for the scheduler to filter or score. Admission/RBAC errors must be resolved first; do not investigate `FailedScheduling` on an object that does not exist.

### 2.2. QueueSort, Backoff, and Unschedulable Pods

The scheduler does not necessarily process Pods in simple creation-time order. The Scheduling Framework includes a **`QueueSort`** extension point; Pod priority and queueing strategies can affect ordering.

A Pod for which no node can be selected may be placed into an **unschedulable/backoff** mechanism and retried when relevant changes occur, such as a new node joining, another Pod being deleted, constraints updating, or the retry timer expiring.

Therefore:

- A `Pending` Pod does not mean the scheduler has forgotten it.
- A high-priority Pod may be evaluated before a low-priority Pod, though it still must satisfy constraints.
- Adding a suitable node can allow the Pod to be scheduled **without deleting/recreating the Pod**.
- Scheduler retries do not mean an invalid hard constraint will resolve itself.

In some versions and configurations, **`spec.schedulingGates`** can hold a Pod outside normal scheduling evaluation until the gates are removed. A gated Pod should not be diagnosed the same way as a Pod that went through `Filter` and found no suitable node.

### 2.3. Scheduling Cycle and Binding Cycle

The Kubernetes Scheduling Framework separates the **scheduling cycle** for finding a node from the **binding cycle** for completing Pod assignment.

~~~text
Pod not yet assigned to a node
    |
    v
Queue (QueueSort)
    |
    v
Scheduling cycle:
  PreFilter → Filter → PostFilter (if no node is found)
                  |
           Eligible node(s) found
                  |
          PreScore → Score
                  |
          Select preferred node
    |
    v
Binding cycle:
  Reserve → Permit → PreBind → Bind → PostBind
              |
          Kubelet executes
~~~

This is a conceptual diagram; plugins may not be enabled at every extension point, and there are special error/rollback paths. You should not interpret this as meaning every Pod necessarily runs through every listed plugin.

## 3. The Filter Step: Eliminating Nodes That Fail Mandatory Conditions

**Filter** is the step that determines whether a node is **feasible** for a Pod. If any mandatory condition is not met, the node does not proceed to the candidate set for scoring.

For example, consider a cluster with four nodes:

| Node | Remaining Allocatable CPU by **Requests** | Labels and Constraints | Result for Pod Requesting 1 CPU + zone A |
| --- | --- | --- | --- |
| node-a | 2 CPU | `zone=A`, allows regular Pods | **Passes Filter** |
| node-b | 0.5 CPU | `zone=A` | **Eliminated** due to insufficient CPU requests |
| node-c | 4 CPU | `zone=B` | **Eliminated** because it is not in the required zone |
| node-d | 8 CPU | `zone=A` but has taint `dedicated=system:NoSchedule` | **Eliminated** if Pod lacks a matching toleration |

In this scenario, the scheduler can choose node-a even though node-c or node-d has more CPU. **A high-scoring node cannot overcome a violated hard constraint.**

### 3.1. Common Filter Constraint Categories

| Category | Configuration or Symptom Example | Why Is the Node Eliminated? |
| --- | --- | --- |
| Resources | `resources.requests.cpu/memory`, ephemeral storage, max Pod count | Node lacks sufficient **allocatable minus accounted requests** |
| Node selector | `nodeSelector: {disktype: ssd}` | Node lacks the matching label |
| Required node affinity | `requiredDuringSchedulingIgnoredDuringExecution` | Node does not match label selector expressions |
| Taints and tolerations | Node has `NoSchedule` without a Pod toleration | Placement policy disallows selecting the node |
| Required Pod affinity/anti-affinity | Requires placement near/away from other Pods in a topology domain | Node fails Pod group and label conditions |
| Required topology spread | `whenUnsatisfiable: DoNotSchedule` | Placing on the node would violate spread skew |
| Volume/storage | PVC, PV node affinity, StorageClass topology | Volume cannot be used with the node or binding cannot be satisfied |
| Node condition/schedulability | Node `Unschedulable`, `NotReady`, condition/load reflected via taints | Node is unsuitable for receiving new Pods under the relevant mechanism |
| Host port | Pod requests a `hostPort` already in use on the node | Host port resource conflict according to the scheduler |

This list is not fixed across all versions/profiles. The Scheduling Framework organizes checks via plugins; a cluster can enable/disable or swap plugins, but **the concept of hard constraints filtering out nodes before Score** remains foundational.

### 3.2. Filter Evaluates CPU and Memory Using Requests, Not Instantaneous Usage Graphs

The default scheduler relies primarily on **resource requests** and the amount of resources already allocated by requests on a node, rather than looking solely at CPU/RAM usage over the last few seconds.

For example, a node has 4 allocatable CPUs:

~~~text
Node allocatable CPU:              4000m
Requests from accounted Pods:      3500m
New Pod requests:                   800m
Total requests if bound:           4300m

4300m > 4000m → node does not meet CPU requirement.
~~~

Even if `kubectl top node` shows actual CPU usage is only 15%, the node can still be eliminated by Filter because requests exceed allocatable capacity under the scheduler's model.

Conversely, a node accepted based on requests can still **run out of runtime resources** if multiple applications burst past requests, consume more memory than estimated, or if the node experiences traffic spikes. Filter does not guarantee a Pod will never face OOM, eviction, or throttling.

**Resource limits differ from requests:** CPU limits govern runtime throttling; memory limits can lead to OOM kills. The scheduler does not simply use `limits` to place Pods, though if a container specifies only a limit without a request and admission does not alter it, Kubernetes may default the request to match the limit. You must inspect the **post-admission Pod spec**, not just the original YAML.

### 3.3. Init Container Requests and Pod Overhead

A Pod with init containers also consumes resources accounted for by the scheduler. Under the standard init container model, the effective demand for each resource type can consider the **maximum** between the sum of app container requests and the requests of sequential init containers; Pod overhead may also be included when an appropriate RuntimeClass applies.

Native sidecar mechanisms using restartable init containers follow different calculation rules, so do not simply add or subtract when modern sidecars are present. When investigating resource shortages, inspect the Pod spec stored in the API and Events rather than summing only the main container's requests.

### 3.4. Node Selector: A Hard Condition, Not a Preference Score

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/arch: amd64
~~~

The Pod above only considers nodes with the label `kubernetes.io/arch=amd64`. If all nodes are `arm64`, the scheduler has no eligible nodes. Increasing a Deployment's `progressDeadlineSeconds` or restarting Pods **cannot fix** a mismatched label or architecture.

**Do not manually label nodes just to "make the lab work"** on a shared cluster. Placement labels may be used by many workloads; changing them can redirect scheduling for other Pods.

### 3.5. Required Node Affinity: More Expressive Than nodeSelector

~~~yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values: ["zone-a", "zone-b"]
              - key: kubernetes.io/arch
                operator: In
                values: ["amd64"]
~~~

Within **a single** `nodeSelectorTerm`, `matchExpressions` are combined as **AND**. Multiple `nodeSelectorTerms` are evaluated with **OR** logic across terms. A node must satisfy the Pod's hard constraints for the scheduler to select it.

The `IgnoredDuringExecution` suffix means that after a Pod has been bound/started, a change to node labels **does not normally evict the Pod immediately** just because the required affinity is no longer true. It does **not** mean the scheduler ignores the constraint when selecting a node.

### 3.6. Taints and Tolerations

A node may have a taint `dedicated=system:NoSchedule`. Pods without a matching toleration will not be placed on that node by the scheduler under normal evaluation.

~~~yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: system
      effect: NoSchedule
~~~

**A toleration only permits considering a tainted node; it does not force the scheduler to choose that node.** If you want a Pod to run exclusively on a specific group of nodes, it is typically combined with appropriate node affinity or `nodeSelector`.

| Taint Effect | Typical Impact |
| --- | --- |
| `NoSchedule` | Pods without a toleration are excluded from scheduling onto that node |
| `PreferNoSchedule` | Prefers to **avoid** the node, not an absolute constraint |
| `NoExecute` | Can also affect already-running Pods; Pods without a matching toleration may be evicted |

How taints and tolerations are handled across specific plugins and node conditions depends on cluster configuration. Do not use a broad toleration like `operator: Exists` for all taints just to resolve Pending without understanding the impact on protected nodes.

## 4. Pod Affinity, Anti-Affinity, and Topology Spread in the Filter Step

The scheduler must also evaluate **relationships between the new Pod and existing Pods** as well as node topology.

### 4.1. Pod Affinity: Placing Near Another Group of Pods

For example, a workload needs to run in the same zone as Pods labeled `app=cache`:

~~~yaml
affinity:
  podAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: cache
        topologyKey: topology.kubernetes.io/zone
~~~

This condition can force the Pod into the same topology domain (zone) as at least one matching Pod, depending on namespace selectors/labels and live state. If no matching `app=cache` Pod exists, a hard requirement can keep the Pod waiting to be scheduled.

### 4.2. Pod Anti-Affinity: Avoiding the Same Failure Domain

Example:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: payment-api
        topologyKey: kubernetes.io/hostname
~~~

The goal is not to place two `app=payment-api` Pods in the same hostname domain within the effective matching scope. If you request three replicas but the cluster only has two eligible nodes, the third replica can remain `Pending`. This may be **correct behavior of the anti-colocation policy**, not a stuck scheduler.

### 4.3. Topology Spread Constraints

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: payment-api
~~~

With `whenUnsatisfiable: DoNotSchedule`, the scheduler treats distribution skew across eligible topology domains as a hard constraint. With `ScheduleAnyway`, the constraint becomes a **scoring preference** signal and does not strictly force every Pod to balance evenly.

`maxSkew` and the set of eligible domains also depend on `minDomains`, node affinity policy, taints policy, and the cluster version/features. Do not deduce results solely by counting total nodes; inspect labels, existing Pods, and scheduler Events.

### 4.4. Storage Topology Can Determine Eligible Nodes

A Pod using a PVC can be restricted to certain nodes by:

- `PersistentVolume.spec.nodeAffinity`, especially with local PVs.
- StorageClass topology/`allowedTopologies` and CSI driver parameters.
- Access mode, attach/multi-attach constraints, and whether the volume is already attached elsewhere.
- `volumeBindingMode: Immediate` versus `WaitForFirstConsumer`.

With **`WaitForFirstConsumer`**, volume selection/binding can coordinate with the scheduler to pick a node that satisfies both **Pod constraints and storage topology**. A PVC that is `Pending` right after creation is not necessarily an error if no Pod is consuming it yet; however, if a Pod waits for a long time, check Events to see why a node/volume could not be selected.

**A `Bound` PVC also does not guarantee kubelet will succeed in mounting it.** If a Pod already has `spec.nodeName` but stays in `ContainerCreating` with `FailedMount`, that may be an attach/mount or CSI issue on the node after the scheduler already bound the Pod.

## 5. When Filter Finds No Nodes: PostFilter and Preemption

If **no feasible node exists**, the scheduler can run the `PostFilter` extension point. One mechanism used here is **preemption**: under suitable conditions, a high-priority Pod can cause lower-priority Pods to be evicted to free up resources and satisfy scheduling constraints.

That does **not** mean every Pending Pod can be fixed by preemption.

| Reason Pod Cannot Be Scheduled | Can Preemption Help? | Why |
| --- | --- | --- |
| Node lacks CPU requests due to low-priority Pods | **Possibly** | Evicting low-priority Pods frees up requests on the node |
| All nodes fail `nodeSelector` | **No** | Deleting other Pods does not change node labels |
| Pod lacks toleration for `NoSchedule` taint | **No** | Preemption does not remove taints |
| No node has the matching architecture | **No** | You need a matching node or a workload change |
| Anti-affinity conflict with a low-priority Pod | **Possibly**, depending on semantics and victim selection | Must ensure the resulting placement satisfies constraints |
| PVC only attaches in a zone with no eligible nodes | Usually **insufficient** | Topology/storage issues are not simply a lack of requests |

### 5.1. PriorityClass and preemptionPolicy

A `PriorityClass` assigns a numeric priority to Pods. The scheduler uses priority for queue ordering and preemption eligibility. A Pod with `preemptionPolicy: Never` can still be prioritized in the scheduling queue based on its priority, but it **will not actively preempt** other Pods under the default mechanism.

Preemption is **not an "instant node yield" command**: victim Pods must terminate; other Pods might claim resources once the node has room; constraints can change; kubelet can be slow. The scheduler may simply indicate that preemption is being considered.

PodDisruptionBudgets are considered by the scheduler when selecting victims in supported preemption scenarios, but **PDBs should not be treated as an absolute guarantee preventing all preemption**. Normal eviction rules and preemption behavior can differ.

Do not raise priority or create privileged PriorityClasses in a lab without administrator approval; this is a cluster-wide policy that can impact other workloads.

## 6. The Score Step: Comparing Nodes That Passed Filter

Once eligible nodes are found, the scheduler calculates **preference scores**. The Scheduling Framework uses multiple **Score plugins**, each evaluating a dimension, optionally normalizing scores, and then aggregating them using the scheduler profile's weights.

Common factors include:

- CPU and memory request utilization/allocation ratios to prefer spreading or bin-packing according to the configured strategy.
- **Preferred node affinity**: nodes matching preferred labels can receive bonus points.
- **Preferred Pod affinity/anti-affinity**: prefers placing near or away from corresponding Pods.
- **Soft topology spread**: prefers reducing distribution skew.
- **`PreferNoSchedule` taint**: can lower a node's preference score.
- **Image locality** and other plugins enabled in the scheduler profile.
- Organization-specific custom plugins, if any.

### 6.1. Preferred Is Not Required

For example, preferring nodes labeled `workload-tier=general` while still allowing other nodes:

~~~yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 70
        preference:
          matchExpressions:
            - key: workload-tier
              operator: In
              values: ["general"]
~~~

Here, `weight: 70` is the **weight of a preferred scheduling term**; it does not mean the node gets **exactly 70 final points**. A plugin may sum terms and normalize them, and the scheduler then combines scores from multiple plugins using its own configured weights.

A node without `workload-tier=general` **can still be chosen**, provided it passes all Filter constraints.

### 6.2. Illustrative Scoring Example

Suppose nodes A, B, and C all pass Filter. For simplicity, assume a scheduler profile has **only three scoring groups** with their own weights:

| Node | Resource Allocation Score | Node Affinity Score | Topology Spread Score |
| --- | ---: | ---: | ---: |
| A | 80 | 30 | 60 |
| B | 55 | 100 | 90 |
| C | 95 | 0 | 50 |

Assume the group weights are `2`, `1`, and `1` respectively:

\[
Score(node)=2 \times ResourceScore+1 \times AffinityScore+1 \times SpreadScore
\]

| Node | Hypothetical Total Score | Result |
| --- | ---: | --- |
| A | `2×80+30+60=250` | Lower than B |
| B | `2×55+100+90=300` | Highest |
| C | `2×95+0+50=240` | Lower than A and B |

Under this **hypothetical model**, the scheduler picks **node B**, even though C has the highest resource score. These numbers are **not a fixed default Kubernetes formula**; specific plugins and weights depend on the Kubernetes version and scheduler configuration.

### 6.3. A Node Can Win on Score Without Having the Most Free CPU

The scheduler balances multiple goals: avoiding packing replicas onto one node, encouraging locality, leveraging cached images, or using resources efficiently. Thus, assuming "Pods always land on the node with the lowest usage" is inaccurate.

**`kubectl top node` is not the scheduler's scorecard.** Metrics-server reports observed usage; Filter and many Score plugins rely primarily on requests, Pod/node labels, topology, and controller state caches. Only by knowing the active scheduler profile and each plugin's inputs can you fully explain why a particular node was chosen.

### 6.4. NormalizeScore, Plugin Weights, and Tie-Breaking

Score plugins can return scores within a defined range and implement `NormalizeScore` to normalize them. The scheduler combines scores according to configured plugin weights and picks a top-scoring node according to its implementation.

If multiple nodes tie with equivalent total scores, do not write applications that depend on **a fixed hostname order** for tie-breaking. Final decisions can vary across versions, configurations, or cluster states; this is not an API guarantee for workload distribution.

## 7. From Score to Bind: Selecting a Node Is Not Launching the Pod

After selecting a node, the scheduler executes the **binding cycle**, which can involve these extension points:

| Step | Purpose | Example Risk or Behavior |
| --- | --- | --- |
| `Reserve` | Marks selected resources as reserved in the scheduler cache | Prevents two concurrent cycles from consuming the same logical resources unchecked |
| `Permit` | Approves, denies, or holds before binding | Plugins/gang scheduling can hold a Pod waiting for a condition |
| `PreBind` | Performs necessary preparation before completing the bind | Volume binding or plugin integrations can fail |
| `Bind` | Sends a request to bind the Pod to the chosen node via the API | Binding can fail if state changed or a conflict occurred |
| `PostBind` | Executes post-bind hooks/notifications when applicable | Can record state or perform post-processing |
| `Unreserve` | Rolls back reservations if the binding cycle fails after Reserve | Releases previously reserved state |

Extension points allow plugins to coordinate with the scheduler. Not all of them perform visible work in every cluster.

### 7.1. What Does Bind Change in the Pod?

When binding succeeds, the Pod is assigned to a node and `spec.nodeName` holds the node's name.

~~~text
Before bind:
  Pod: api-7d8f...
  spec.nodeName: (empty)
  PodScheduled: False/Unknown depending on phase

After bind:
  Pod: api-7d8f...
  spec.nodeName: worker-2
  PodScheduled: True
~~~

Only after bind does the kubelet on `worker-2` attempt to:

1. Create or prepare the Pod sandbox and CNI networking.
2. Attach/mount volumes via kubelet/CSI and relevant storage plugins.
3. Pull images if needed and start containers via the runtime.
4. Run configured startup, readiness, and liveness probes.
5. Report Pod/Container status to the API server.

**`PodScheduled=True` does not guarantee `Ready=True`.** It only indicates the Pod has been assigned to a node.

### 7.2. Why Can a Pod With a nodeName Still Be Pending?

Example:

~~~text
PodScheduled: True
spec.nodeName: worker-2
Pod phase: Pending
Container state: Waiting
Reason: ImagePullBackOff
~~~

The scheduler has finished its main job. The current error belongs to image pull, registry, credentials, or node networking. Removing node labels or raising priority will not fix a nonexistent image tag.

Similarly, `FailedMount` after node assignment typically requires investigating CSI, PV/PVC, permissions, or storage backends.

### 7.3. What Happens If a Pod Is Created With spec.nodeName Manually Set?

You might see a manifest declaring directly:

~~~yaml
spec:
  nodeName: worker-2
~~~

When `spec.nodeName` is already set, the Pod typically **skips the default scheduler's node selection process**. This is not a way to prefer a node via Score; it bypasses most of the scheduler's Filter/Score/Binder decisions.

**Do not use `nodeName` arbitrarily to fix Pending Pods**: you could bind a Pod to an unsuitable or under-resourced node, bypass scheduler topology management logic, and run into runtime or security issues. For hard/soft placement, use `nodeSelector`, node affinity, taints/tolerations, and topology constraints properly.

## 8. Scheduling Framework: Complete Flow and Error Handling

To tie the concepts together, review the generalized flow:

~~~mermaid
flowchart TD
    A["Pod without nodeName"] --> Q["Queue / QueueSort"]
    Q --> PF["PreFilter"]
    PF --> F["Filter each node"]
    F --> D{"Any feasible node left?"}
    D -->|No| POST["PostFilter / preemption if applicable"]
    POST --> RET["Unschedulable/backoff/retry"]
    RET --> Q
    D -->|Yes| PS["PreScore"]
    PS --> S["Score + NormalizeScore"]
    S --> PICK["Pick node"]
    PICK --> RES["Reserve"]
    RES --> PER["Permit"]
    PER --> PB["PreBind"]
    PB --> B["Bind"]
    B --> DONE["PostBind / PodScheduled"]
    DONE --> K["Kubelet executes"]
    PER -->|Fail/Reject| UN["Unreserve"]
    PB -->|Fail| UN
    B -->|Fail| UN
    UN --> RET
~~~

This is a **pedagogical diagram**, not an exact representation of every branch in every Kubernetes version. Some steps can be skipped, special retry mechanisms exist, and queueing hints/events can change across versions. The invariant rules for diagnosis are:

- **Filter fails:** no eligible node exists.
- **Score:** compares eligible nodes; it does not make an ineligible node eligible.
- **Reserve/Permit/PreBind/Bind fails:** the Pod had a candidate, but assignment did not complete; inspect scheduler Events/logs/volume state.
- **Already Bound:** subsequent container/volume failures mostly belong to kubelet and post-scheduling components.

### 8.1. A Scheduling Cycle Can Pick a Node and Binding Can Still Fail

Cluster state changes constantly. Between the time the scheduler scores nodes and the API writes the binding, a resource may change, a plugin may reject it, the Pod may be deleted, or a volume binding step may fail.

The scheduler has mechanisms to roll back reservations and retry when appropriate. Therefore, when you see `FailedScheduling` Events, read **both the current message and related history** rather than assuming "the node is out of CPU."

### 8.2. Multiple Schedulers and Scheduler Profiles

A Pod can specify:

~~~yaml
spec:
  schedulerName: default-scheduler
~~~

On clusters with multiple schedulers, a Pod pointing to another `schedulerName` is handled by that corresponding scheduler. If that scheduler **is not running** or is misconfigured, the Pod can stay Pending even when nodes have plenty of resources. The Scheduling Framework supports multiple **profiles**/plugin weights and configurations; Score rules can differ across environments.

Do not change `schedulerName` on production workloads for experimentation without understanding how the organization manages schedulers and related policies.

## 9. Practice 1: Observing a Successfully Scheduled Pod

The lab runs in a **test namespace** without modifying node labels, taints, or cordon state. You only need a cluster with at least one node allowing regular Pods, sufficient requests, and access to pull `busybox:1.36` (or an admin-approved mirror).

### 9.1. Preflight

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl get namespace scheduling-lab
~~~

Reading the namespace may return `NotFound`. Create namespace `scheduling-lab` only if you own that name or are working on a dedicated lab cluster. If you lack permission to create Namespaces, use your assigned namespace and substitute its name in all subsequent commands.

~~~bash
kubectl create namespace scheduling-lab
kubectl auth can-i create pods -n scheduling-lab
kubectl auth can-i get pods -n scheduling-lab
kubectl auth can-i delete pods -n scheduling-lab
kubectl auth can-i create pods/exec -n scheduling-lab
~~~

If `create pods` or read permissions return `no`, do not escalate your privileges. Note that `auth can-i` does not replace admission; the cluster may still enforce policies blocking images or requiring specific `securityContext` settings.

### 9.2. Create an Easily Observable Pod Manifest

Save as `pod-scheduled.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: scheduled-demo
  labels:
    app: scheduling-demo
spec:
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo scheduler-lab-started; sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

This Pod has no custom `nodeSelector` or affinity. The scheduler automatically picks an eligible node under normal conditions, but **there is no guarantee** the Pod will land on the node with the lowest CPU usage.

Apply it:

~~~bash
kubectl -n scheduling-lab apply -f pod-scheduled.yaml
kubectl -n scheduling-lab get pod scheduled-demo -o wide
kubectl -n scheduling-lab describe pod scheduled-demo
~~~

### 9.3. Observe Node Assignment Milestones

~~~bash
kubectl -n scheduling-lab get pod scheduled-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl -n scheduling-lab get pod scheduled-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].status}{"\n"}'
kubectl -n scheduling-lab get pod scheduled-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].reason}{"\n"}'
kubectl -n scheduling-lab get events --sort-by=.lastTimestamp
~~~

For PowerShell, place each `kubectl ... -o jsonpath=...` command on **one line** instead of using Bash's `\` line continuation.

Once the scheduler successfully binds the Pod, `spec.nodeName` will contain a node name and the `PodScheduled` condition is usually `True`. The following commands wait for application readiness:

~~~bash
kubectl -n scheduling-lab wait --for=condition=Ready pod/scheduled-demo --timeout=120s
kubectl -n scheduling-lab get pod scheduled-demo -o wide
kubectl -n scheduling-lab logs scheduled-demo
~~~

**PASS:** The Pod has a `nodeName` and is Ready, and logs print `scheduler-lab-started`. If the Pod has a `nodeName` but is waiting in `ImagePullBackOff`, record **Scheduling PASS, Runtime BLOCKED**; image registry issues do not indicate Filter/Score failed.

### 9.4. Inspect Node Requests Without Guessing Score Points

To inspect resource allocation capacity:

~~~bash
kubectl describe nodes
~~~

The `Allocatable` and `Allocated resources` blocks show requests/limits and node conditions. On large clusters, filter to a specific node with `kubectl describe node NODE_NAME`.

Do not rely on node ordering in `kubectl get nodes` or a single `kubectl top nodes` value to conclude how many Score points the scheduler gave each node. To know the exact plugin profile and weights, you need the scheduler configuration and logs/metrics provided by cluster administrators.

## 10. Practice 2: Using a Mandatory nodeSelector to Observe FailedScheduling

This exercise **does not change any node labels**. We intentionally require a rare label absent from the cluster; the scheduler will find no eligible node and the Pod will stay `Pending`. Before running, verify that no node in the cluster **already has** the chosen label/value.

### 10.1. Confirm the Lab Selector Does Not Exist

~~~bash
kubectl get nodes -l training.example.com/scheduling-lesson=never-present
~~~

**Expected:** `No resources found`. If any node matches, **do not use this value**; change the value to a unique lab string verified not to exist. Do not delete/edit node labels to force a Pending state.

### 10.2. Pod With an Unsatisfiable Constraint

Save as `pod-unschedulable.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: unschedulable-demo
  labels:
    app: scheduling-demo
spec:
  nodeSelector:
    training.example.com/scheduling-lesson: never-present
  restartPolicy: Never
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo should-not-run; sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

Apply in the lab namespace:

~~~bash
kubectl -n scheduling-lab apply -f pod-unschedulable.yaml
kubectl -n scheduling-lab get pod unschedulable-demo -o wide
kubectl -n scheduling-lab describe pod unschedulable-demo
~~~

### 10.3. Verify Filter Eliminated All Nodes

~~~bash
kubectl -n scheduling-lab get pod unschedulable-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl -n scheduling-lab get pod unschedulable-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].reason}{"\n"}'
kubectl -n scheduling-lab get pod unschedulable-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].message}{"\n"}'
kubectl -n scheduling-lab get events --sort-by=.lastTimestamp
~~~

**Expected:**

- `spec.nodeName` remains empty.
- Pod is not `PodScheduled=True`; reason may be `Unschedulable`.
- `describe pod` shows a `FailedScheduling` Event stating no node matches, possibly containing a message like `node(s) didn't match Pod's node affinity/selector`.
- No `should-not-run` log exists, because the container was never handed off to a kubelet to run.

Event messages can vary by Kubernetes version, node count, and other active constraints. The goal is to recognize **the mismatched selector cause**, not to demand an exact string match with the example.

**Not a Score plugin failure:** because no feasible nodes remain after Filter, the scheduler **never had a candidate set to score**. Increasing preferred affinity weights, deleting old Pods, or raising priority will not turn a node missing the label into an eligible node.

### 10.4. Recover the Lab Without Modifying Nodes

Instead of labeling a real node, delete the unschedulable demo Pod and keep/use the valid Pod from Lab 1:

~~~bash
kubectl -n scheduling-lab delete pod unschedulable-demo --ignore-not-found
kubectl -n scheduling-lab get pods
~~~

Doing so preserves node state for other workloads. In production, to fix a bad selector, update the **Pod template on the Deployment/StatefulSet/Job** and perform a controlled rollout; editing a single controller-managed Pod is not a persistent configuration source.

## 11. Bonus Practice: Preferred Node Affinity Does Not Guarantee a Specific Node

If your cluster has at least two schedulable nodes with distinguishable labels, you can practice **soft preferences**. No new labels are needed: use the built-in hostname label `kubernetes.io/hostname`.

### 11.1. Choose a Target Hostname From Live Output

~~~bash
kubectl get nodes -L kubernetes.io/hostname
~~~

Pick a real hostname value from your cluster to replace `TARGET_HOSTNAME`. The following example is an **illustrative Pod spec snippet**, not a complete Pod manifest:

~~~yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - TARGET_HOSTNAME
~~~

If two nodes are eligible, the node matching the preferred hostname may be favored. However, if that node fails `Filter` (lacks CPU, has a taint, or violates volume constraints), the scheduler can choose another node. Even if both are eligible, the outcome still depends on **other Score plugins**; `weight: 80` is not an absolute guarantee.

### 11.2. Do Not Judge From a Single Pod Placement

Running a single Pod and seeing it land on your preferred node **does not prove** preferred affinity always dominates every decision. To evaluate behavior, you need to understand the profile plugins, weights, node labels, requests of other Pods, and cluster changes. In a lab, treat this purely as **observing the preference mechanism**, not benchmarking the algorithm.

## 12. When a Pod Is Pending: Identifying the Right Failure Layer

An effective diagnostic workflow starts with **whether the Pod was created in the API and whether it has a nodeName**:

~~~mermaid
flowchart TD
    A["Pod not Ready / slow rollout"] --> B{"Does Pod exist in API?"}
    B -->|No| C["RBAC/admission/Quota/manifest"]
    B -->|Yes| D{"Does spec.nodeName have a value?"}
    D -->|No| E{"Does Pod have schedulingGates?"}
    E -->|Yes| F["Inspect gates and owning controller"]
    E -->|No| G["PodScheduled, FailedScheduling Events"]
    G --> H["Filter hard constraints / schedulerName / capacity"]
    D -->|Yes| I{"Has container started?"}
    I -->|No| J["kubelet, image pull, CSI mount, CNI sandbox"]
    I -->|Yes| K["Readiness, liveness, app, Service/network"]
~~~

### 12.1. Safe Inspection Commands

~~~bash
kubectl config current-context
kubectl -n TARGET_NAMESPACE get pods -o wide
kubectl -n TARGET_NAMESPACE describe pod TARGET_POD
kubectl -n TARGET_NAMESPACE get pod TARGET_POD -o yaml
kubectl -n TARGET_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Take note of:

- Pod `metadata.uid`, namespace, `ownerReferences`, `schedulerName`, and `schedulingGates`.
- `spec.nodeName` and the `PodScheduled` condition.
- All effective `resources.requests`, affinity, `nodeSelector`, tolerations, and topology spread constraints.
- Referenced PVCs/volumes, StorageClass, and PV node affinity.
- `FailedScheduling` Events along with the **reason message** and timestamp.
- Node Conditions, taints, allocatable capacity, and allocated requests.

Do not rely on a single `kubectl get pods` screenshot to conclude the scheduler is broken: you need specific conditions and Event evidence.

### 12.2. Common Error Matrix

| Symptom / Event | Potential Root Cause | Recommended Action |
| --- | --- | --- |
| `0/N nodes are available: Insufficient cpu` | New requests exceed remaining allocatable capacity | Check actual requests, node capacity, other Pods; scale cluster or adjust requests based on measurements |
| `Insufficient memory` | Memory requests/Pod overhead, init containers, or node already full by allocation | Inspect resource requests, node capacity, and admission defaults |
| `didn't match Pod's node affinity/selector` | Wrong label or overly strict required affinity | Compare labels and Pod template; do not arbitrarily edit production nodes |
| `had untolerated taint` | Pod lacks toleration for a mandatory taint | Determine the taint's purpose and whether the Pod is allowed on that node |
| `node(s) were unschedulable` | Node is cordoned or not accepting new Pods | Check `kubectl get nodes` and maintenance policy; do not uncordon on your own |
| Pod anti-affinity unsatisfied | Insufficient nodes/topology domains to spread replicas | Review node count, labels, hard/soft affinity, and failure-domain design |
| Topology spread `DoNotSchedule` blocks | Insufficient topology domains to satisfy `maxSkew` | Compare zone labels, current Pod distribution, and spread limits |
| `pod has unbound immediate PersistentVolumeClaims` | PVC/PV cannot bind under Immediate mode | `describe pvc`, StorageClass/PV, backend provisioning |
| No node matches volume topology | Local PV/CSI zone or binding constraints | Compare PV affinity, Node labels, CSI/StorageClass |
| Scheduler ignores Pod, unfamiliar `schedulerName` | Custom scheduler not running or misconfigured | Check `schedulerName` and the controller managing that scheduler |
| `schedulingGates` still present | Pod intentionally held prior to scheduling | Find the controller/condition that removes the gate; do not arbitrarily delete gates |
| Event says `preemption is not helpful` | Evicting lower-priority Pods would not make constraints satisfiable | Identify conflicting hard constraints; do not raise priority blindly |
| `ContainerCreating` with a `nodeName` | Volume mount, CNI, runtime, or image setup after bind | Diagnose kubelet/Events/CSI; do not tweak Score |
| `ImagePullBackOff` with a `nodeName` | Image/tag, registry network, pull credentials | Check Events and `imagePullSecrets`; the scheduler already bound successfully |
| `Running` but `0/1 Ready` | Readiness/startup or application dependencies | Inspect probes/logs; do not confuse with `FailedScheduling` |

Event strings can vary across Kubernetes versions and scheduler plugins. Always rely on the specific reason reported in the cluster you operate.

### 12.3. How Requests and Quota Differ

If a namespace runs out of `ResourceQuota`, API admission can reject Pod creation. If quota allows creating the Pod but a node lacks CPU **by requests**, the Pod is created and then stays `Pending` at the scheduler.

| Layer | Example Error | Is the Pod Created? |
| --- | --- | --- |
| RBAC/admission/ResourceQuota | `exceeded quota`, `Forbidden`, Pod Security violation | **Possibly not** |
| Scheduler Filter | `Insufficient cpu`, selector/taint mismatch | **Yes**, but without a `nodeName` |
| Kubelet/CSI/CNI | `FailedMount`, `ImagePullBackOff` | **Yes**, and usually **already has a `nodeName`** |
| Application Readiness | Probe 503, DB connection unavailable | Pod is running but not Ready |

This layering prevents wrong reactions like raising a Deployment's `progressDeadlineSeconds` to fix a `FailedScheduling` error caused by missing eligible nodes.

## 13. The Scheduler and Autoscaling Mechanisms

**Horizontal Pod Autoscaler (HPA)** can increase a Deployment's `spec.replicas` based on metrics. The ReplicaSet creates more Pods, yet the scheduler still needs **eligible nodes**. HPA does not guarantee every new Pod is placed immediately.

When a **node autoscaling** system such as Cluster Autoscaler or an appropriate node provisioner is present, unschedulable Pods can serve as a signal to add capacity. However:

- The autoscaler can only help if it has a node group/node type that satisfies **requests and hard constraints**.
- A selector requiring a label that no node group provides can keep Pods Pending even when autoscaling is enabled.
- PVCs/local PVs/topology, cloud quotas, or max node limits can block adding useful nodes.
- Not every scheduler plugin or custom policy is simulated identically by the autoscaler.
- Once a Pod is bound to a node, container startup and readiness still take their own time.

### 13.1. Scheduling and Scaling Solve Different Problems

| Component | Responsibility |
| --- | --- |
| Deployment/ReplicaSet | Maintains the **desired number of Pods** |
| HPA | Adjusts **replica count** based on metrics |
| kube-scheduler | Selects **a node for each Pod** based on constraints and scores |
| Node autoscaler / provisioner | Adds or removes **node capacity** according to policy |
| Kubelet | Runs containers and reports status on the assigned node |

If ten Pods are Pending because hard affinity restricts them to one special node, spinning up ten more nodes without that label will not resolve the issue. You must align **workload constraint design** with **node group capabilities**.

## 14. Impact of Scheduling on Availability and Rollouts

During a Deployment rolling update:

1. The controller creates new Pods from the Pod template.
2. The scheduler must find eligible nodes for the new Pods.
3. Kubelet starts containers and readiness probes determine readiness.
4. Deployment evaluates rollout availability/progress and scales old/new ReplicaSets.

If `maxSurge: 1` is configured and the cluster has no node satisfying the surge Pod's requests, the new Pod can remain `Pending`. If `maxUnavailable: 0` is set, the Deployment tries to keep old Pods available, so the rollout cannot scale down old Pods yet.

**`minReadySeconds` and `progressDeadlineSeconds` do not replace the scheduler.** They are fields for evaluating Deployment stability/progress; they do not make an under-resourced node eligible.

For StatefulSets, required affinity or local PVCs can keep a Pod Pending on a specific node/zone. **Do not delete a PVC or force-delete a stateful Pod just to force the scheduler onto another node** without understanding the application's storage, replication, quorum, and fencing constraints.

### 14.1. Why Shouldn't You Arbitrarily Set nodeName on Production Workloads?

Manually assigning `nodeName` forfeits the benefits of Filter/Score and ties the workload to a static node. If that node is cordoned, lacks resources, or disconnects, the Pod can get stuck without normal node selection.

When a specific node is genuinely needed (e.g., specialized hardware), express the requirement through **labels/affinity, taints/tolerations, device plugins, and resource requests**, so the scheduler still validates all other constraints.

## 15. Common Misconceptions

**"The node with the most free RAM will be chosen."** Not necessarily. Filter relies on requests and hard constraints; Score combines multiple plugins and weights, not just RAM usage.

**"A Pending Pod is definitely a scheduler issue."** False. A Pod can already have a `nodeName` and still be Pending due to image pull, CNI, or CSI.

**"`PodScheduled=True` means the Service can serve traffic."** False. Readiness and EndpointSlice/Service come in the next layer.

**"Preferred affinity is a mandatory rule."** False. It is a scoring signal, not a hard Filter.

**"A toleration forces a Pod onto the tainted node."** False. It only permits the scheduler to consider that node if all other conditions pass.

**"Increasing the CPU limit helps the Pod get scheduled more easily."** Not directly. The scheduler considers effective requests; raising a limit can even raise a defaulted request depending on admission/configuration.

**"Preemption can fix any `FailedScheduling` error."** False. Preemption does not alter labels, taints, or storage topology.

**"Scaling up more nodes will fix a wrong selector."** No, if the new nodes also lack the required label.

**"`spec.nodeName` and `nodeSelector` are the same."** No. `nodeName` pins a node and usually bypasses the scheduler; `nodeSelector` is a constraint evaluated by the scheduler.

**"If a Score plugin picks a node, the Pod is guaranteed to run."** No. Binding can still fail, and kubelet/CNI/CSI/registry can still fail.

**"A `kubectl rollout status --timeout` error proves the scheduler is stuck."** No. You must distinguish client timeouts, Deployment progress deadlines, scheduling, and readiness.

## 16. Practice Exercises

1. A Pod has `requests.cpu=800m`. Node A has 500m remaining by requests with only 10% CPU usage; node B has 1200m remaining by requests with 70% CPU usage. Which node can pass the simple CPU Filter condition, and why?
2. A Pod requires `nodeSelector: {disktype: ssd}`. The cluster only has `disktype=hdd` nodes. Will adding `preferredDuringSchedulingIgnoredDuringExecution` for `disktype=hdd` get the Pod scheduled?
3. Node X has taint `dedicated=system:NoSchedule`, and Pod Y has a matching toleration. Does that force Pod Y to run on X? What additional mechanism is needed to enforce it?
4. A Deployment needs 3 replicas with required pod anti-affinity by hostname, but only two eligible nodes exist. Why is the third replica Pending? What are two safe ways to resolve this?
5. A Pod has `spec.nodeName=worker-a` and condition `PodScheduled=True`, yet shows `ImagePullBackOff`. Should you investigate the scheduler or the registry/kubelet first?
6. Compare `requiredDuringSchedulingIgnoredDuringExecution` with `preferredDuringSchedulingIgnoredDuringExecution` in node affinity.
7. Why is `Score(node) = free CPU score` not an accurate general model of kube-scheduler?
8. If a Pod has `schedulingGates`, why might it have no `FailedScheduling` Events even after waiting a long time?
9. With a PVC using `WaitForFirstConsumer`, why is it normal for the PVC to be Pending right after creation? When should you investigate further?
10. A high-priority Pod is Pending due to a node selector pointing to a nonexistent architecture. Is preemption helpful? Why or why not?
11. Explain the roles of `Reserve`, `Permit`, `PreBind`, and `Bind` after a node is selected.
12. A cluster's HPA just scaled from 4 to 8 replicas, and the four new Pods are Pending because requests are too high. Which three components need to align to achieve the desired replicas?
13. Why does `PodScheduled=True` not guarantee a volume will mount or a Service endpoint is Ready?
14. Suppose a node label changes after a Pod is already running, and node affinity is `requiredDuringSchedulingIgnoredDuringExecution`. Does Kubernetes always evict the Pod immediately? Why or why not?
15. When seeing `FailedScheduling`, list at least five information sources to inspect in order before deciding to edit the manifest or add nodes.

### Answer Guide

- **Question 1:** Node B passes the simple CPU condition because it has 1200m remaining requests; node A lacks 800m. Instantaneous usage is not the primary Filter input.
- **Question 2:** No. The hard `nodeSelector` must still pass before Score.
- **Question 3:** No. A toleration permits; enforcing requires a corresponding `nodeSelector` or required node affinity.
- **Question 4:** Not enough three hostname failure domains; either add an eligible node or change hard anti-affinity to soft if the availability risk is acceptable.
- **Question 5:** The Pod is already bound; inspect image/tag/pull credentials, DNS/registry, and kubelet Events first.
- **Question 6:** Required is a mandatory Filter condition at scheduling time; preferred is a Score signal that can be outweighed by other criteria.
- **Question 7:** Multiple plugins and weights are involved: affinity, topology, soft taints, resources, and scheduler configuration.
- **Question 8:** Gates keep the Pod out of the scheduling cycle; the owning controller must remove the gate as designed.
- **Question 9:** The scheduler coordinates node selection before provisioning/binding the volume; investigate if the Pod/PVC fails to progress and Events report errors.
- **Question 10:** No; preemption does not fix architecture labels or `nodeSelector`.
- **Question 11:** Reserving resources, waiting/approving, pre-bind preparation, and binding the node via the API; on failure, `Unreserve` runs.
- **Question 12:** HPA/Deployment creates the Pod count, the scheduler selects nodes, and the node autoscaler/provisioner adds capacity; the application/kubelet must still become Ready.
- **Question 13:** Binding happens before image pull, volume mount, and readiness checks.
- **Question 14:** It does not automatically evict merely because labels changed under `IgnoredDuringExecution` semantics; other mechanisms can still evict it.
- **Question 15:** Pod existence/`nodeName`, `PodScheduled` condition, `describe`/Events, requests/node allocatable, selector/affinity/taints, PVC/topology, `schedulerName`/gates, and owner controller.

## 17. Safe Scheduling Operations Checklist

| Item to Verify | Expected Evidence |
| --- | --- |
| Correct context and namespace | `kubectl config current-context`; explicit `-n` flag |
| Pod passed API admission | Pod exists and spec is stored; no RBAC/quota/admission errors |
| Appropriate scheduler is running | Correct `spec.schedulerName` with an active controller handling it |
| Not held by scheduling gates | `spec.schedulingGates` and the gate-managing controller |
| Reasonable requests/overhead | CPU, memory, ephemeral storage, extended resources, init containers |
| Valid hard affinity/selector | Current node labels and sufficient eligible nodes/failure domains |
| Approved taints/tolerations | Not inadvertently landing on protected or control-plane nodes |
| Satisfiable Pod affinity/topology spread | Sufficient eligible nodes/zones and replica count |
| Compatible storage topology | PVC/PV/StorageClass, CSI, node affinity, and attach rules |
| Score understood as preference, not guarantee | Clear plugin/profile and preferred terms |
| Bind distinguished from kubelet | `PodScheduled`, `nodeName`, Events/Container states |
| Capacity headroom for surge/scaling | Deployment/HPA, autoscaler, and node allocatable capacity |
| Preemption causes no unintended disruption | PriorityClass, PDB, critical workloads, and change approval |
| Observability tools available | Scheduler Events, Node Conditions, Pod status, and app metrics |
| Rollback/recovery plan ready | No need to delete stateful Pods/PVCs or alter production nodes recklessly |

## 18. Cleaning Up Both Labs

Only perform cleanup after confirming `scheduling-lab` is a namespace **you created or were dedicatedly assigned**, containing no other users' workloads:

~~~bash
kubectl -n scheduling-lab get pods
kubectl -n scheduling-lab delete pod scheduled-demo unschedulable-demo --ignore-not-found
kubectl -n scheduling-lab get pods
~~~

If the namespace was exclusively created for this lab and holds no resources to keep:

~~~bash
kubectl -n scheduling-lab get pvc
kubectl -n scheduling-lab get secrets,configmaps
kubectl delete namespace scheduling-lab
~~~

**Do not delete shared namespaces.** Deleting a namespace removes many types of namespaced resources (including PVCs and Secrets), and `kubectl get all` does not list every object. No node label deletion/modification, taint edits, `uncordon`, or PriorityClass changes are required to complete this lab.

## Takeaways

**The scheduler places a Pod without a `nodeName` into a queue, uses `Filter` to eliminate nodes violating hard constraints, uses `Score` to rank eligible nodes, and proceeds through reserve/permit/prebind steps to `Bind` the Pod to a node.** Filter evaluates requests, `nodeSelector`/required affinity, taints, Pod relationships, topology, and storage; Score weighs soft preferences and plugin weights, not merely CPU usage. If no eligible nodes remain, the Pod stays `Pending` with `FailedScheduling`, and preemption only helps in specific cases. **`PodScheduled=True` is the result of node binding, not a guarantee that containers have started or the application is Ready.** To troubleshoot properly, inspect Pod `spec.nodeName`, conditions, Events, and the boundary between API admission → scheduler → kubelet/CNI/CSI, then adjust manifests or cluster capacity following safe operational practices.
