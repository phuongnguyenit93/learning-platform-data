# Distinguishing Direct Node Assignment From Scheduler Node Selection

Suppose a Pod must run on a machine with a GPU, local disk, or specialized device. You can declare `spec.nodeName: worker-gpu-01` to pin a node directly, or declare constraints like `nodeSelector` and `nodeAffinity` and let the Kubernetes scheduler choose. Both approaches can land the Pod on the same node, yet they **differ sharply in mechanism and safety**.

**`spec.nodeName` is direct target assignment:** the Pod is bound to a specific Node object **without going through the scheduler's normal Filter/Score/Bind cycle**. **`nodeSelector` and `nodeAffinity` are constraints for the scheduler:** the scheduler still evaluates CPU/memory requests, taints, topology, volumes, and other conditions before choosing a node. Thus, "wanting to run on node A" does not automatically mean "hardcode `nodeName: A`."

This lesson belongs to the **Pod Scheduling** chapter of the Kubernetes orchestration track, connecting Pods/Deployments/Services with networking, storage, scheduling, RBAC, autoscaling, and safe workload troubleshooting under **desired state and safe operations** principles.

After this lesson, you will be able to:

- Accurately distinguish `nodeName`, `nodeSelector`, **required/preferred** node affinity, `schedulerName`, and the Binding API.
- Explain what the scheduler does when selecting a node, and which steps are skipped when `nodeName` is already set.
- Analyze impacts on resources, taints, topology, Pod anti-affinity, PVCs, and node autoscaling.
- Diagnose why a Pod with `nodeName` already set can still be `Pending` or not `Ready`.
- Practice comparing a scheduler-selected Pod against a directly assigned Pod **without modifying node labels or taints**.
- Choose appropriate placement approaches for Deployments, StatefulSets, Jobs, and specialized-device workloads.

## 1. Two Ways to Answer "Which Node Should It Run On?"

### 1.1. Let the Scheduler Choose

You describe **desired node traits**, for example:

~~~yaml
spec:
  nodeSelector:
    workload-tier: general
~~~

The scheduler inspects the node list, enforces mandatory constraints, and scores remaining feasible nodes. Even when multiple nodes carry `workload-tier=general`, the scheduler still considers requests, taints, affinity, topology, and cluster plugins.

~~~mermaid
flowchart TD
    P["Pod without spec.nodeName"] --> Q["Scheduler queue"]
    Q --> F["Filter: requests, selector,<br/>taints, volume, topology..."]
    F --> D{"Eligible node found?"}
    D -->|No| U["Pending / FailedScheduling<br/>wait for retry or condition change"]
    D -->|Yes| S["Score: rank eligible nodes"]
    S --> B["Reserve / Permit / PreBind / Bind"]
    B --> N["spec.nodeName assigned"]
    N --> K["Kubelet begins running Pod"]
~~~

**Benefit:** the scheduler can avoid unsuitable nodes and optimize placement per active cluster policies.

### 1.2. Direct Node Assignment

You specify the Node object name directly:

~~~yaml
spec:
  nodeName: worker-gpu-01
~~~

When a Pod is created with `spec.nodeName` already populated, **the default scheduler skips node selection** for that Pod. The kubelet on that named node—if the node exists and accepts the Pod—attempts to run it.

~~~mermaid
flowchart TD
    P["Pod already has spec.nodeName"] --> API["API server stores Pod"]
    API --> SKIP["Skip normal scheduler<br/>Filter / Score / Bind"]
    SKIP --> K["Kubelet at nodeName<br/>attempts execution"]
    K --> D{"Can it execute?"}
    D -->|Yes| R["Pod runs / readiness checks"]
    D -->|No| W["Pending, Waiting, or Failed<br/>depending on cause"]
~~~

**Trade-off:** bypassing scheduler selection puts far more responsibility on you for node suitability. The Pod can be aimed at an under-resourced node, wrong volume topology, a node in maintenance, or a nonexistent node name.

This **does not bypass all of Kubernetes**: API admission, RBAC, kubelet, container runtime, CNI, CSI, and other controls can still reject or fail execution.

## 2. Quick Comparison of Node Selection Approaches

| Approach | API Field | Who Picks the Final Node? | Runs Corresponding Scheduler Filter/Score? | When Appropriate |
| --- | --- | --- | --- | --- |
| **Direct pin** | `spec.nodeName` | Pod creator/tool | **No**, when `nodeName` is already set | Special controlled scenarios, deliberate debugging |
| **Mandatory label** | `spec.nodeSelector` | Scheduler | **Yes** | Selecting a node class with required traits |
| **Required node affinity** | `requiredDuringSchedulingIgnoredDuringExecution` | Scheduler | **Yes** | Complex conditions, multiple labels/values |
| **Preferred node affinity** | `preferredDuringSchedulingIgnoredDuringExecution` | Scheduler | **Yes** | Favoring certain nodes while permitting fallback |
| **Taint/toleration** | `spec.tolerations` paired with node taints | Scheduler evaluates eligibility | **Yes**, when scheduler chooses | Allowing Pod on restricted nodes; does not attract by itself |
| **Custom scheduler** | `spec.schedulerName` | Named scheduler | **Depends on implementation** of that scheduler | Clusters running dedicated custom schedulers/profiles |
| **Binding API** | `pods/binding` subresource | Principal authorized to bind | May be performed by scheduler or authorized controller | Scheduling infrastructure/controllers with explicit scope |

**`schedulerName` is not `nodeName`**: one picks the **scheduler** responsible for finding a node, while the other picks the **target node itself**.

### 2.1. Same Node, Different Guarantees

Suppose the scheduler picks `worker-a` because a Pod requires:

- Node label `disktype=ssd`.
- Enough CPU, memory, and ephemeral-storage requests.
- No untolerated `NoSchedule` taint.
- Compatible volume binding topology.
- Compliance with Pod anti-affinity / topology spread.

When you hardcode `nodeName: worker-a`, Kubernetes **does not run those Filter/Score checks to decide whether `worker-a` should be chosen**. The node may still run the Pod if lower layers allow, yet placement invariants were never verified by the scheduler.

## 3. What Does the Scheduler Actually Do When `nodeName` Is Unset?

Under the default mechanism, a valid unbound Pod enters the scheduler queue. The Scheduling Framework defines extension points such as `QueueSort`, `PreFilter`, `Filter`, `PostFilter`, `PreScore`, `Score`, `Reserve`, `Permit`, `PreBind`, `Bind`, and `PostBind`. Not every plugin runs at every extension point on every cluster.

### 3.1. Filter Enforces Hard Constraints

| Constraint Group | Example | If Unmet |
| --- | --- | --- |
| Allocatable resources | `resources.requests.cpu: 500m`, memory, max Pods, extended resources | Node eliminated for lacking request capacity under scheduler model |
| Node labels | `nodeSelector: {disktype: ssd}` | Node missing matching label eliminated |
| Required node affinity | `requiredDuringSchedulingIgnoredDuringExecution` | Node failing expressions eliminated |
| `NoSchedule` taint | Node `dedicated=gpu:NoSchedule` | Pod without matching toleration excluded |
| Required Pod affinity/anti-affinity | Spread replicas across distinct nodes or zones | Node violating topology eliminated |
| Hard topology spread | `whenUnsatisfiable: DoNotSchedule` | Node exceeding allowed skew eliminated |
| Storage | PV node affinity, PVC binding, StorageClass topology | Incompatible node eliminated |
| Host port | Requested `hostPort` already taken on node | Node can be eliminated |

If **no feasible nodes remain**, the scheduler can run `PostFilter` (including preemption when applicable) or return the Pod to the queue waiting for state changes. The Pod typically stays `Pending` with `FailedScheduling` Events.

### 3.2. Score Ranks Only Eligible Nodes

The scheduler adds points for preferred node affinity, request balance, topology spread, image locality, avoiding soft taints, and configured plugin weights.

**Hypothetical** example where both node A and B pass Filter:

| Illustrative Score Criterion | Node A | Node B |
| --- | ---: | ---: |
| Resource score | 80 | 60 |
| Zone preference score | 20 | 90 |
| Replica spread score | 40 | 80 |
| Hypothetical total (equal weights) | 140 | 230 |

Here node B wins despite A having higher resource points. **This is not a fixed formula of `kube-scheduler`**: active plugins, normalization, weights, and tie-breaking depend on cluster config and version.

### 3.3. Binding Finalizes Placement

After selecting a node, the scheduler runs `Reserve`, `Permit`, `PreBind`, and finally `Bind` via the API. On success, `spec.nodeName` holds the chosen node name, and kubelet takes over starting the Pod.

Thus, **seeing `spec.nodeName` on a Pod alone does not prove the scheduler chose it**. You must know whether the Pod was created with `nodeName` pre-populated or assigned via scheduling/binding.

For evidence, inspect:

- Source manifests or Pod templates.
- Pod Events, such as a `Scheduled` Event if emitted by the scheduler and not yet expired.
- `schedulerName`, scheduler metrics, or audit logs per permissions.
- Pod change/admission history and owning controller.

Not every directly bound Pod shows a default-scheduler `Scheduled` Event, and absence of that Event alone isn't absolute proof since Events expire over time.

## 4. `spec.nodeName`: Semantics and Limits

### 4.1. `nodeName` Must Match the Node Object Name

When declaring:

~~~yaml
spec:
  nodeName: worker-a
~~~

`worker-a` must match a Node object's **`metadata.name`**, not:

- A node IP address.
- A cloud worker pool or node group name.
- An environment label like `pool=high-memory`.
- A `kubernetes.io/hostname` value if it **differs** from the Node object name.

In many clusters, the hostname label and Node object name look identical, yet **never assume they always match**. Verify explicitly:

~~~bash
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/hostname
kubectl get node NODE_NAME -o jsonpath='{.metadata.name}{"\n"}'
~~~

If the node name is misspelled or the node no longer exists, a directly assigned Pod may never be picked up by any kubelet. The scheduler will not pick a substitute node just because `nodeName` does not exist.

### 4.2. `nodeName` Bypasses the Scheduler, Not API Admission

A Pod with `nodeName` can still be rejected **before creation** by:

- RBAC denying `create pods`.
- `ResourceQuota` or `LimitRange`.
- Pod Security Admission or `ValidatingAdmissionPolicy`.
- Admission webhooks enforcing image, ServiceAccount, namespace, or `securityContext` rules.

If the API server rejects the manifest, the Pod **is never created**—an admission/authorization failure, not node scheduling. Conversely, once accepted with `nodeName`, the default scheduler does not re-select the target node.

### 4.3. `nodeName` Does Not Reserve Resources

Suppose a node has 4 allocatable CPUs and existing Pods total 3.8 CPU requests. A new Pod requests 1 CPU:

~~~text
Node allocatable:        4000m
Accounted requests:      3800m
New Pod requests:        1000m
Total if added:          4800m
~~~

If scheduled normally, this node is eliminated because `4800m > 4000m` in simple CPU accounting. With `nodeName` set directly, the scheduler skips that Filter check during placement. **Never assume the Pod will start smoothly**: kubelet, runtime, cgroups, real resource pressure, and eviction can still block or kill the workload.

Potential fallout includes overload, OOM kills, CPU throttling, evictions, and unexpected contention. Thus `nodeName` is inappropriate for "forcing a Pod to run" when the scheduler reports `Insufficient cpu`.

### 4.4. `nodeName` and Unhealthy Nodes

If a node is `NotReady`, cordoned, has a dead kubelet, or lost contact with the API server, setting `nodeName` **will not heal that node**. The Pod sits waiting even though the API object lists the target node.

Node `spec.unschedulable` is respected by the scheduler for normal placement; setting `nodeName` directly skips **that scheduler selection check**. Still, controllers, taints, kubelet, and infrastructure systems continue handling the node per their policies.

### 4.5. `nodeName` Cannot Be Freely Changed After Assignment

An already-bound Pod normally **cannot be relocated by editing `spec.nodeName`**. Moving the workload to another node requires creating a replacement Pod through a controller or deployment workflow.

If the Pod belongs to a Deployment, editing the running Pod **is not a durable desired-state change**; the ReplicaSet recreates Pods from `spec.template`. Update the template and perform a controlled rollout instead.

## 5. `nodeSelector`: Requiring Node Traits Without Naming a Specific Machine

`spec.nodeSelector` is a mandatory label map:

~~~yaml
spec:
  nodeSelector:
    disktype: ssd
    kubernetes.io/arch: amd64
~~~

The scheduler considers only nodes carrying **both** matching labels/values. If several nodes match, the scheduler still checks all other constraints and scores candidates to pick one.

| Scenario | `nodeSelector` | `nodeName` |
| --- | --- | --- |
| Three nodes have `disktype=ssd` | Scheduler picks any qualifying node after Filter/Score | Targets **one** named Node object |
| Target node goes down | Scheduler can pick another matching node | Pod remains pinned to old `nodeName` |
| Cluster adds a new matching node | New node becomes a candidate | Does not alter pre-pinned target |
| Node lacks request headroom | Scheduler eliminates the node | Skips that Filter check during selection |
| Pod anti-affinity violated on node | Scheduler eliminates the node | Risks breaking Pod distribution intent |

### 5.1. What If Only One Node Matches the Selector?

Even when only a single node has `hardware.example.com/gpu-model: a100`, `nodeSelector` still **differs from `nodeName`**:

- The scheduler verifies **whether that node is feasible** against all other constraints.
- If the node lacks resources or carries an untolerated taint, the Pod stays Pending with `FailedScheduling`.
- If another matching node joins later, the scheduler can place Pods on it automatically.

This is the key advantage of **declaring capabilities rather than machine addresses**.

### 5.2. Why Shouldn't You Edit Node Labels to Fix a Lab?

Node labels govern many workloads. Running `kubectl label node` on a shared cluster can:

- Allow unintended workloads onto protected nodes.
- Alter Pod placement across future rollouts.
- Break topology/anti-affinity or storage rules.
- Be overwritten by cloud controllers or provisioners.

In our hands-on exercise, only **read existing labels** and pick an existing label. Do not edit node labels or taints.

## 6. Node Affinity: Required vs. Soft Preference

Node affinity offers two primary modes for the scheduler.

### 6.1. RequiredDuringSchedulingIgnoredDuringExecution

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
              - key: node.kubernetes.io/instance-type
                operator: In
                values: ["compute-large"]
~~~

Inside **one** `nodeSelectorTerm`, `matchExpressions` combine with **AND**. Multiple terms act like **OR** across terms. This is a **hard** constraint during scheduler node filtering.

`IgnoredDuringExecution` means label changes after the Pod starts **do not automatically evict the Pod solely because affinity no longer matches**, though other mechanisms like `NoExecute` taints or node failures still apply.

### 6.2. PreferredDuringSchedulingIgnoredDuringExecution

~~~yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: workload-tier
                operator: In
                values: ["general"]
~~~

Nodes with `workload-tier=general` are **preferred via scoring**, not mandated. A node lacking this label can still win if it passes Filter and achieves a higher total score across plugins and weights.

`weight: 80` is an affinity term weight, **not a guaranteed 80 points in the final Score**.

### 6.3. `nodeSelector` and `nodeAffinity` Can Co-Exist

If a Pod specifies both `nodeSelector` and `requiredDuringSchedulingIgnoredDuringExecution`, both must be satisfied under their combination rules. Preferred affinity **cannot compensate** for a node violating mandatory `nodeSelector`.

**Selection guidelines:**

- Use `nodeSelector` for a few exact key–value labels.
- Use required node affinity for value sets, richer operators, or multiple ORed terms.
- Use preferred node affinity to favor a node group while permitting fallback.
- Use `nodeName` only when intentionally **bypassing scheduler selection** with controlled risks.

## 7. Taints, Topology, and Storage: Three Hazards of Bypassing the Scheduler

### 7.1. `NoSchedule` Taints Differ From `NoExecute`

Suppose a node carries:

~~~text
dedicated=database:NoSchedule
~~~

The scheduler excludes that node for Pods without a matching toleration. However, a Pod created with `spec.nodeName` skips scheduler node selection, so **`NoSchedule` no longer protects placement the same way**.

Do not assume all taints become inactive:

| Effect | For Scheduler-Selected Pods | When `nodeName` Is Set Directly |
| --- | --- | --- |
| `NoSchedule` | Scheduler skips node without toleration | Not Filtered by scheduler; Pod may still be assigned to the node |
| `PreferNoSchedule` | Soft avoidance signal in Score | No Score phase runs to weigh it |
| `NoExecute` | Affects placement and running Pods via tolerations/eviction | Pod can still be **evicted** if it lacks a matching toleration |

A Pod pinned directly onto a `NoExecute` node without a matching toleration may not stay alive long enough to serve. **`nodeName` does not disable node taints or eviction.**

### 7.2. Pod Anti-Affinity and Topology Spread Are Bypassed in Selection

An app with three replicas needs three distinct nodes to survive single-node loss. Required Pod anti-affinity or `topologySpreadConstraints` guides the scheduler to maintain that spread.

If you hardcode `nodeName: worker-a` on **all three** Pods:

~~~text
worker-a: pod-0, pod-1, pod-2
worker-b: (empty)
worker-c: (empty)
~~~

you defeat the replica spread intent even if affinity/spread fields remain in the manifest. The scheduler has no opportunity to evaluate and choose different nodes for pre-bound Pods.

If `worker-a` fails, all three replicas drop together. Therefore **`nodeName` cannot replace** failure-domain distribution constraints.

### 7.3. PVCs With `WaitForFirstConsumer` Are Especially Vulnerable

In Kubernetes, a StorageClass can specify:

~~~yaml
volumeBindingMode: WaitForFirstConsumer
~~~

Here, volume selection/binding coordinates with the scheduler so the volume and node align topologically. **Directly setting `spec.nodeName` can skip the scheduler step required for volume binding**, leaving the PVC `Pending` and the Pod stalled.

Example:

~~~text
PVC: Pending (WaitForFirstConsumer)
Pod: spec.nodeName = worker-a

Scheduler skips Filter/VolumeBinding for Pod
→ Provisioner may never receive an eligible node selection
→ PVC stays Pending, Pod waits on volume
~~~

**Proper fix when needing `worker-a` while keeping storage coordination:** use `nodeSelector` matching the node's **`kubernetes.io/hostname`** label (or required node affinity) so the scheduler still coordinates Pod and volume placement. Always read the hostname label from the cluster rather than assuming it equals the Node name.

Never alter PVCs, StorageClasses, or delete PVs to "force" a Pod to run before diagnosing root causes and data impact.

### 7.4. Local PVs and Zonal Constraints

A PersistentVolume with `nodeAffinity` restricting data to one node—or a zonal volume—relies on the scheduler's volume binding plugin to pick compatible nodes. Hardcoding `nodeName` to another node causes mount failures or unavailable storage.

Especially with stateful workloads, never force-delete Pods or reattach volumes elsewhere before confirming the old node is safely stopped. Otherwise you risk mount conflicts, split-brain, or application data corruption.

## 8. `schedulerName`: Choosing the Scheduler, Not the Machine

A Pod can specify:

~~~yaml
spec:
  schedulerName: default-scheduler
~~~

This names the **scheduler** responsible for binding an unassigned Pod. On clusters running custom schedulers, Pods can target an alternative organization-managed scheduler.

| Field | Example Value | Meaning |
| --- | --- | --- |
| `spec.schedulerName` | `default-scheduler` | Selects the scheduler instance evaluating the Pod |
| `spec.nodeName` | `worker-a` | Selects the target Node object, bypassing normal selection |
| `spec.nodeSelector` | `workload-tier: general` | Instructs the scheduler to consider only labeled nodes |

### 8.1. If `schedulerName` Points to a Nonexistent Scheduler

The Pod remains `Pending` with empty `nodeName` even when nodes have ample capacity. Check `spec.schedulerName` and that scheduler's health rather than adding CPU.

Conversely, if `nodeName` is already set at creation, the default scheduler skips selecting a node; changing `schedulerName` does not re-trigger Filter/Score.

### 8.2. Does the Binding API Equal Setting `nodeName` Directly?

`pods/binding` is the API subresource used to record Pod-to-node assignment. The default scheduler normally executes its choice through binding. Authorized custom schedulers or controllers can also invoke the Binding API per their architecture.

**Externally on the Pod**, both result in a populated `spec.nodeName`, yet the **decision path differs**:

- A scheduler picks the node after checking constraints and scoring, then Binds.
- A privileged component binds according to its own logic.
- A manifest author setting `nodeName` upfront never gives the scheduler a chance to evaluate constraints.

Never grant broad Pod/binding privileges to apps that aren't schedulers. Node binding impacts placement and resource policies across workloads.

## 9. Decision Workflow for Choosing a Pod Placement Approach

When asked "Where should this Pod run?", start by asking **what is truly mandatory?**

~~~mermaid
flowchart TD
    A["Workload needs node condition"] --> B{"Must it run on one exact node?"}
    B -->|No| C{"Simple label match?"}
    C -->|Yes| D["nodeSelector + scheduler"]
    C -->|No| E{"Mandatory or preferred?"}
    E -->|Mandatory| F["required nodeAffinity + scheduler"]
    E -->|Preferred| G["preferred nodeAffinity + scheduler"]
    B -->|Yes| H{"Expressible via node label/affinity?"}
    H -->|Yes| I["Prefer specific node label + scheduler"]
    H -->|No| J["Consider nodeName under strict process"]
    J --> K["Verify requests, taints, PVC,<br/>node health, and lifecycle"]
~~~

### 9.1. Practical Recommendations

| Need | Recommended Approach | Why |
| --- | --- | --- |
| All web Pods on general node pool | `nodeSelector` or required node affinity on pool label | Scheduler still validates resources, topology, and taints |
| Prefer zone near dependency without hard lock | Preferred node affinity | Allows fallback if preferred zone fills up |
| GPU required, specific GPU model needed | Device-plugin GPU resource requests plus labels/affinity as needed | Scheduler tracks device capacity and feasible nodes |
| Keep two replicas off the same node | Pod anti-affinity or topology spread | Scheduler maintains failure-domain spreading |
| PVC locked to a zone or node | Matching affinity + scheduler/VolumeBinding | Coordinates placement with storage |
| Target one specific node for controlled debugging | Consider `nodeName` on a lab Pod | Accepts bypassing Filter/Score; not for broad use |
| Use an infra-managed independent scheduler | Appropriate `schedulerName` | Picks scheduling engine, not Node object |
| Node-specific agent on **every node** | Normally DaemonSet | Controller built for per-node placement without hardcoding `nodeName` lists |

**Prefer describing capabilities/traits over machine names.** Node object names change when autoscalers replace nodes, clusters upgrade, or workloads migrate.

## 10. Hands-On Practice: Comparing a Scheduler-Selected Pod vs. a `nodeName` Pod

This lab **never modifies any node configuration**. You create two BusyBox Pods in a test namespace:

1. **`selector-demo`**: uses `nodeSelector` matching an existing node label so the scheduler decides.
2. **`direct-demo`**: sets `nodeName` directly to the verified Node object name.

The goal is comparing **manifests, `spec.nodeName`, Events, scheduler involvement**, and runtime state. The lab applies tiny load and uses no `hostNetwork`, `hostPath`, or PVCs.

### 10.1. Preflight and Identifying a Safe Node

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/hostname
kubectl get namespace node-placement-lab
~~~

Reading the namespace may return `NotFound`. If the cluster is production or the namespace belongs to someone else, **do not create test Pods**.

Select a node that:

- Has `Ready=True` and is approved by admins for test workloads.
- Is not a dedicated control-plane node or protected critical-data node.
- Is not cordoned/under maintenance, and has no forbidden taints.
- Can pull `busybox:1.36` or an org-approved mirror.
- Has both its **Node object name** and **`kubernetes.io/hostname` label value** recorded separately.

Read details on that chosen node:

~~~bash
kubectl describe node NODE_NAME
kubectl get node NODE_NAME -o yaml
~~~

Both commands are read-only. On small clusters with no suitable node, record `BLOCKED: no permitted schedulable node` and study the manifests analytically. **Never edit taints, labels, or uncordon nodes just to run a lab.**

### 10.2. Prepare the Namespace

If context and permissions allow:

~~~bash
kubectl create namespace node-placement-lab
kubectl auth can-i create pods -n node-placement-lab
kubectl auth can-i get pods -n node-placement-lab
kubectl auth can-i delete pods -n node-placement-lab
kubectl auth can-i get pods/log -n node-placement-lab
~~~

If you cannot create namespaces, use an admin-assigned lab namespace and **substitute it across every command**. Never escalate RBAC arbitrarily.

### 10.3. Pod A: `nodeSelector` and the Scheduler

Save `selector-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: selector-demo
  labels:
    app: placement-lab
    placement-mode: selector
spec:
  restartPolicy: Never
  nodeSelector:
    kubernetes.io/hostname: REPLACE_WITH_HOSTNAME_LABEL
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "selector demo started"
          echo "hostname=$(hostname)"
          sleep 1800
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

**Before applying**, replace `REPLACE_WITH_HOSTNAME_LABEL` with the **actual** value from `KUBERNETES.IO/HOSTNAME` on your lab node. If that label is absent, choose another verified existing label from `kubectl get nodes --show-labels` and update both key and value.

Do not substitute the Node object name if the two differ. The value must match the actual label.

Apply and inspect:

~~~bash
kubectl -n node-placement-lab apply -f selector-demo.yaml
kubectl -n node-placement-lab get pod selector-demo -o wide
kubectl -n node-placement-lab describe pod selector-demo
kubectl -n node-placement-lab get events --sort-by=.lastTimestamp
~~~

If the target node passes all checks, the scheduler binds the Pod there. If it stays `Pending` with `FailedScheduling`, read the **Event message**; a matching label alone isn't enough if requests, taints, or other constraints fail.

### 10.4. Pod B: `nodeName` Pinning the Node Object Directly

Save `direct-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: direct-demo
  labels:
    app: placement-lab
    placement-mode: direct
spec:
  restartPolicy: Never
  nodeName: REPLACE_WITH_NODE_OBJECT_NAME
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "direct demo started"
          echo "hostname=$(hostname)"
          sleep 1800
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

**Before applying**, replace `REPLACE_WITH_NODE_OBJECT_NAME` with the verified **Node `metadata.name`**. This lab intentionally picks a **permitted, well-resourced** node rather than targeting an unhealthy node.

~~~bash
kubectl -n node-placement-lab apply -f direct-demo.yaml
kubectl -n node-placement-lab get pod direct-demo -o wide
kubectl -n node-placement-lab describe pod direct-demo
kubectl -n node-placement-lab get events --sort-by=.lastTimestamp
~~~

`spec.nodeName` is populated the instant the API persists the object because the manifest supplied it. **No `Scheduled` Event from the default scheduler is needed** for kubelet to pick up the Pod.

### 10.5. Compare the Results

~~~bash
kubectl -n node-placement-lab get pods -o wide
kubectl -n node-placement-lab get pod selector-demo \
  -o jsonpath='{.spec.schedulerName}{" scheduler; node="}{.spec.nodeName}{"\n"}'
kubectl -n node-placement-lab get pod direct-demo \
  -o jsonpath='{.spec.schedulerName}{" scheduler; node="}{.spec.nodeName}{"\n"}'
kubectl -n node-placement-lab get pod selector-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].status}{"\n"}'
kubectl -n node-placement-lab get pod direct-demo \
  -o jsonpath='{.status.conditions[?(@.type=="PodScheduled")].status}{"\n"}'
~~~

In PowerShell, put each `kubectl ... -o jsonpath=...` command on **one single line** rather than using Bash `\` line continuations.

Once containers start (assuming healthy image and node):

~~~bash
kubectl -n node-placement-lab wait --for=condition=Ready pod/selector-demo --timeout=120s
kubectl -n node-placement-lab wait --for=condition=Ready pod/direct-demo --timeout=120s
kubectl -n node-placement-lab logs pod/selector-demo
kubectl -n node-placement-lab logs pod/direct-demo
~~~

| Observation | `selector-demo` Pod | `direct-demo` Pod |
| --- | --- | --- |
| `spec.nodeName` in manifest file | **Unset** | Pre-populated |
| Node selection | Scheduler evaluates and chooses | Creator/tool chooses |
| Filter/Score | Applied per scheduler profile | **Bypassed** for normal selection |
| `spec.nodeName` once Pod exists | Populated after scheduling succeeds | Populated from creation |
| `Scheduled` Event | Typically emitted | Not emitted by default scheduler |
| `Ready` | Reached once kubelet/container pass | Also depends on kubelet/container |

**Main lab PASS:** demonstrating that the two methods differ in **when and who assigns the node**, not proving `nodeName` is faster or safer. Both Pods can end up on the same node while taking completely different decision paths.

If `direct-demo` has a `nodeName` yet hits `ImagePullBackOff`, record **node assigned directly; runtime failed**. If `selector-demo` hits `FailedScheduling`, record **selector may match yet another hard constraint failed**. Never force-delete or tweak nodes to fake a pass.

### 10.6. Bonus Lab: Mismatched `nodeSelector` and `FailedScheduling`

To watch the scheduler *reject* an unmet hard constraint, first confirm this mock label is **absent from all nodes**:

~~~bash
kubectl get nodes -l training.example.com/placement=absent-in-lab
~~~

Expect `No resources found`. If any node matches, choose another nonexistent value. Save `no-match-selector.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-match-selector
spec:
  restartPolicy: Never
  nodeSelector:
    training.example.com/placement: absent-in-lab
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 1800"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
~~~

~~~bash
kubectl -n node-placement-lab apply -f no-match-selector.yaml
kubectl -n node-placement-lab get pod no-match-selector -o wide
kubectl -n node-placement-lab describe pod no-match-selector
~~~

**Expected:** Pod has no `nodeName` and stays `Pending` with `FailedScheduling` citing node selector/affinity. **Never add `nodeName` to this Pod to "work around" the error**; that merely hides the bad constraint. Delete the lab Pod after inspecting:

~~~bash
kubectl -n node-placement-lab delete pod no-match-selector --ignore-not-found
~~~

## 11. Counterexample: How `nodeName` Can Silently Bypass Constraints You Thought Were Mandatory

Suppose a Pod spec simultaneously declares:

~~~yaml
spec:
  nodeName: worker-a
  nodeSelector:
    workload-tier: restricted
~~~

yet `worker-a` lacks `workload-tier=restricted`. If the Pod were unbound, the scheduler would reject nodes missing the selector. **Once `nodeName` is already set**, the default scheduler skips selector filtering for node selection; kubelet can try running the Pod on `worker-a` if other conditions allow.

This illustrates **divergence between placement intent and enforcement**, not a suggestion to combine both fields to dodge policy.

Likewise, `nodeName` can inadvertently bypass:

- `requiredDuringSchedulingIgnoredDuringExecution` during node choice.
- Hard Pod anti-affinity or topology spread intended to separate replicas.
- `NoSchedule` taint checks during scheduling.
- Storage topology / `WaitForFirstConsumer` coordination.
- Scheduler request accounting checks.

**Never run this experiment on real nodes hosting critical workloads.** If your org requires strict placement enforcement, pair RBAC/admission policies with node/workload controls; scheduler-only constraints cannot stop a principal authorized to set `nodeName` arbitrarily.

## 12. When `direct-demo` Fails to Run: Identifying the Failing Layer

Follow a decision tree instead of changing multiple settings at once:

~~~mermaid
flowchart TD
    A["Pod not Running/Ready"] --> B{"Does Pod exist in API?"}
    B -->|No| C["RBAC / admission / quota / YAML"]
    B -->|Yes| D{"Does spec.nodeName have a value?"}
    D -->|No| E["SchedulerName, Filter, Score,<br/>FailedScheduling, and scheduling gates"]
    D -->|Yes| F{"Does Node object exist and stay healthy?"}
    F -->|No| G["Wrong nodeName, node NotReady,<br/>kubelet unreachable"]
    F -->|Yes| H{"Container/volume error?"}
    H -->|Yes| I["Image pull, CNI, CSI, resources,<br/>NoExecute taint, runtime"]
    H -->|No| J["Readiness / app health / logs"]
~~~

### 12.1. Non-Destructive Investigation Commands

~~~bash
kubectl config current-context
kubectl -n TARGET_NAMESPACE get pod POD_NAME -o wide
kubectl -n TARGET_NAMESPACE describe pod POD_NAME
kubectl -n TARGET_NAMESPACE get pod POD_NAME -o yaml
kubectl -n TARGET_NAMESPACE get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

If the Pod already has a `nodeName`, inspect that Node:

~~~bash
kubectl get node NODE_NAME
kubectl describe node NODE_NAME
kubectl get node NODE_NAME -o jsonpath='{.spec.unschedulable}{"\n"}'
~~~

Also check images, pull Secrets, networking, CSI/PV/PVC, and security policies when relevant Events appear. `describe node` may be restricted by RBAC; never request cluster-wide privileges merely to debug your own Pod when proper tooling exists.

### 12.2. Matrix Distinguishing Direct Assignment vs. Scheduler

| Symptom | Layer | Common Cause | Recommended Action |
| --- | --- | --- | --- |
| Pod missing; API returns `Forbidden` | Pre-scheduler | RBAC/admission rejected | Inspect permissions, policies, manifest |
| Pod lacks `nodeName`, Event `FailedScheduling` | Scheduler tried and found no node | Requests, selector, affinity, taints, topology | Read Event, fix hard constraints/capacity |
| Pod lacks `nodeName`, unfamiliar `schedulerName` | Custom scheduler didn't handle | Scheduler down or not watching | Check `schedulerName` and infra owner |
| Pod has `nodeName` pointing to nonexistent node | Invalid direct assignment | Typo in Node name or deleted node | Fix source manifest, recreate valid Pod |
| Pod has `nodeName`, node `NotReady` | Node/kubelet failure | Node disconnected or runtime down | Notify infra team; don't force execution |
| Pod has `nodeName`, `ImagePullBackOff` | Post-scheduling | Wrong image/tag, registry auth/network | Read Pod Events, `imagePullSecrets`, logs |
| Pod has `nodeName`, `FailedMount` | Post-scheduling/binding | CSI/PV/PVC/topology/multi-attach | Read Events, PVC/PV, storage driver |
| Pod has `nodeName`, `CreateContainerError` | Post-scheduling | Runtime, permissions, container config | Describe Pod and inspect container state |
| Pod running yet `Ready=False` | App/probes | Broken readiness or unready dependency | Check logs, readiness probe, Services |
| Pod evicted via `NoExecute` | Taint/eviction | Missing toleration or expired `tolerationSeconds` | Review node and Pod policies |
| `WaitForFirstConsumer` PVC stalls with `nodeName` | Bypassed scheduler VolumeBinding | Scheduler never supplied node choice | Use selector/affinity instead of `nodeName` |
| Deployment keeps spawning Pods on a failed node | Template hardcodes `nodeName` | ReplicaSet repeats broken template | Update Deployment Pod template and roll out |

### 12.3. Reading `PodScheduled` and Events Properly

`PodScheduled=True` shows the Pod has a node assigned per the relevant controller/kubelet state; `spec.nodeName` is the direct proof of which node is targeted. However:

- If a Pod was created with `nodeName`, no default-scheduler `Scheduled` Event is expected.
- If a `Scheduled` Event vanished due to Event TTL, that **does not prove** direct assignment.
- If a Pod already has `nodeName` yet stays `Pending`, look at kubelet, images, CNI, CSI, or runtime resources.
- If a Pod lacks `nodeName` completely, check `schedulerName`, gating, and `FailedScheduling` first.

**Never glance only at the `NODE` column in `kubectl get pods -o wide` and assume the scheduler vetted placement.**

## 13. How `nodeName` Affects Controllers and Autoscaling

### 13.1. Deployments and ReplicaSets

Putting `nodeName` under `spec.template.spec` in a Deployment forces **every Pod stamped from that template** onto the exact same node until the template changes:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: bad-hardcoded-example
spec:
  replicas: 3
  selector:
    matchLabels:
      app: bad-hardcoded-example
  template:
    metadata:
      labels:
        app: bad-hardcoded-example
    spec:
      nodeName: worker-a
      containers:
        - name: app
          image: example.invalid/company/app:v1
~~~

**This is an anti-pattern for analysis, not a manifest to apply.** Image `example.invalid` does not exist. If `worker-a` fails, the controller keeps three Pods in the API all pinned to `worker-a` rather than letting the scheduler place them on healthy nodes.

Instead, for stateless apps needing a node pool:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: general
~~~

This is a snippet under Deployment, not a full manifest. The controller maintains replicas while the scheduler picks nodes using pool labels and other constraints.

### 13.2. StatefulSets and PVCs

StatefulSet manages Pod identities and PVCs by ordinal. Hardcoding `nodeName` in the template pins ordinals to one node and bypasses volume topology coordination. With local PVs or quorum databases, that jeopardizes **both availability and data safety**.

StatefulSets do not automatically replicate PVCs, fence nodes, or solve node placement simply by having stable Pod names. Coordinate node affinity, storage topology, Pod anti-affinity, application replication/quorum, and restore procedures.

### 13.3. Jobs/CronJobs

Jobs create Pods for finite tasks; CronJobs create Jobs on schedule. Hardcoding `nodeName` in a Job template ties every run to one node that might be replaced or under maintenance, growing batch backlogs.

Worse, if the Job uses a `WaitForFirstConsumer` PVC, bypassing the scheduler can keep the Job from ever starting. For specialized hardware needs, describe labels, device resources, and storage constraints rather than one node name.

### 13.4. HPA and Node Autoscalers

HPA scales desired Pods from metrics; Deployment creates more Pods, yet **never rewrites a hardcoded `nodeName`**. The scheduler is what normally places new Pods across available node capacity.

Node autoscalers/provisioners add matching nodes when Pods become unschedulable. If a Pod was pinned directly to a nonexistent or unsuitable node, that mechanism **no longer receives normal unschedulable signals as expected**. Never expect a node autoscaler to edit `nodeName` or migrate pre-pinned Pods.

| Component | Responsibility in Standard Deployments |
| --- | --- |
| Deployment/ReplicaSet | Maintains desired Pod count |
| HPA | Adjusts replica target from metrics |
| Scheduler | Finds constraint-satisfying nodes for unbound Pods |
| Node autoscaler | Adjusts node capacity per its own rules |
| Kubelet | Runs Pods assigned to its node |

Hardcoding `nodeName` in a Pod template disables a core piece of Kubernetes self-healing as replicas or nodes change.

## 14. RBAC, Admission, and Security When Using `nodeName`

### 14.1. `nodeName` Is Not an Admin-Only Feature

In many Kubernetes setups, any principal allowed to create Pods can set `spec.nodeName` in a manifest unless an admission policy restricts it. That lets them **sidestep scheduler-enforced policies**, such as `NoSchedule` taints or pool separation.

Therefore, when dedicating pools for sensitive workloads, never rely on a `NoSchedule` taint **alone** as a security fence against principals who can create arbitrary Pods.

### 14.2. Defense in Depth Across Multiple Layers

- **RBAC:** grant Pod/controller creation and edit access only to identities that truly need it.
- **Admission policy:** inspect and restrict `nodeName` and Pod properties per org policy; block direct `nodeName` assignment except for approved system principals.
- **Node isolation:** enforce taints, labels, runtime sandboxing, security boundaries, and node access controls.
- **Quota/LimitRange:** bound unreasonable requests/limits; remember quotas do not replace scheduler Filtering.
- **Audit:** monitor unusual Pod specs, controller template edits, and out-of-band node bindings.
- **ServiceAccounts/Secrets:** withhold unnecessary credentials and node-level permissions from untrusted workloads.

There is no need to "bypass `NoSchedule`" on control-plane or sensitive data nodes to prove this concept. The diagrams and analysis here suffice; any security testing must stay inside isolated, authorized environments.

## 15. Common Misconceptions

**"Setting `nodeName` is just a strict form of node affinity."** No. Strict affinity is still evaluated by the scheduler; `nodeName` is direct assignment.

**"`nodeSelector` always picks a single specific node."** No. It matches labels, which multiple nodes can share.

**"`nodeName` goes through scheduler Filter before kubelet runs."** Not in the scheduler's node-selection flow when `nodeName` is already populated upfront. API and kubelet checks still apply in their own layers.

**"`nodeName` lets a Pod overcome `Insufficient cpu`."** Not safely. It bypasses the scheduler's Filter check without adding physical CPU or RAM.

**"A Pod with `nodeName` is already Running."** False. It can stay Pending due to a nonexistent node, runtime, image pull, or volume issues.

**"`NoSchedule` completely shields a node from every Pod."** No. `NoSchedule` is enforced by the scheduler; admission and RBAC are required to stop users from setting `nodeName` directly.

**"`NoExecute` gets bypassed just like `NoSchedule`."** False. `NoExecute` eviction can still remove directly assigned Pods.

**"If a Pod specifies both `nodeName` and `nodeSelector`, the scheduler still enforces the selector."** No, when the scheduler is bypassed.

**"`schedulerName` is a node name."** False. It names the scheduler component.

**"The hostname label always equals Node `metadata.name`."** Not guaranteed; verify both separately.

**"`PodScheduled=True` means Ready."** False. Kubelet, CNI/CSI, image pulls, and health probes still run afterward.

**"Setting `nodeName` makes `WaitForFirstConsumer` PVCs bind faster."** Often the opposite: bypassing VolumeBinding can leave the PVC Pending forever.

**"Hardcoding `nodeName` in a Deployment keeps replicas stable."** It couples Pods to one static machine name and eliminates HA failover.

**"Adding more nodes fixes a Pod with a misspelled `nodeName`."** New nodes never rewrite an existing Pod's `nodeName`.

## 16. Self-Assessment Questions

1. Pod A uses `nodeSelector: {pool: batch}`, while Pod B uses `nodeName: worker-3`. Which checks still run via the scheduler for Pod A that are skipped for choosing a node for Pod B?
2. Three nodes all carry `pool=batch`. Why might a `nodeSelector` Pod land on different nodes at different times?
3. Node `worker-1` has taint `dedicated=database:NoSchedule`. What can happen with a Pod lacking the toleration yet setting `nodeName: worker-1`? Why shouldn't you use this to bypass policy?
4. How does a `NoExecute` taint behave differently from `NoSchedule` for a directly assigned Pod?
5. A Pod has `nodeName=worker-2` and shows `ImagePullBackOff`. Is this a Filter/Score error or a runtime issue? What evidence should you inspect?
6. A Pod has a `nodeSelector` matching one node, which lacks CPU requests. Can the scheduler place the Pod on another node missing the selector? If not, what happens?
7. Distinguish `schedulerName` from `nodeName`. If a custom scheduler isn't running, what symptoms appear on the Pod?
8. A PVC uses `WaitForFirstConsumer` and a Pod hardcodes `nodeName`. Why can the PVC stay `Pending`?
9. If the goal is "prefer `zone-a`, fall back to `zone-b`," should you use required or preferred affinity?
10. A Pod is pinned directly onto Node A despite required Pod anti-affinity forbidding two replicas on the same hostname. What scheduler safeguard was skipped?
11. Why does seeing `spec.nodeName` on a Pod **not** prove the scheduler scored the node?
12. In a 3-replica Deployment with `template.spec.nodeName=worker-x`, what happens if `worker-x` is replaced by a new node with another name?
13. When keeping workloads on GPU nodes, why prefer device-plugin resource requests and affinity instead of `nodeName` alone?
14. If your Pod is `Ready=True`, can you conclude the scheduler picked the node? Why or why not?
15. A user allowed to create Pods is forbidden from using protected nodes. What controls besides a `NoSchedule` taint does the org need?
16. List what you should verify before using `nodeName` on a test Pod without harming live systems.

### Answer Guide

- **Question 1:** Requests, taints, hard affinity/selectors, topology spread/anti-affinity, volume binding, and Score plugins.
- **Question 2:** The scheduler also checks capacity, scores, topology, and changing cluster state.
- **Question 3:** The scheduler skips `NoSchedule` filtering; the Pod can be handed to the node against policy intent, though kubelet/admission can still reject for other reasons.
- **Question 4:** `NoExecute` can evict a running or assigned Pod without a matching toleration.
- **Question 5:** Post-binding runtime issue; check image/tag, registry, `imagePullSecret`, and Pod Events.
- **Question 6:** No; `nodeSelector` is hard. The Pod stays `FailedScheduling` until an eligible node/capacity exists or constraints change.
- **Question 7:** `schedulerName` picks the scheduler; `nodeName` picks the node. A down custom scheduler leaves the Pod Pending with no `nodeName`.
- **Question 8:** PV/PVC binding relies on scheduler VolumeBinding coordinating with node topology; `nodeName` skips that flow.
- **Question 9:** Preferred affinity; required blocks other zones.
- **Question 10:** Hard anti-affinity/placement Filtering was bypassed.
- **Question 11:** `nodeName` could have come from the manifest directly or another binding component.
- **Question 12:** The controller keeps creating Pods pinned to the old `nodeName`, leaving them stranded instead of landing on the replacement node.
- **Question 13:** The scheduler understands device capacity, constraints, and node replacement; hardcoding a host name doesn't manage device allocation.
- **Question 14:** No; Pods assigned directly via `nodeName` can also run and become Ready.
- **Question 15:** Appropriate RBAC/admission policies and node isolation controls.
- **Question 16:** Context/namespace, Node name/Ready/taints, image pull ability, resources, RBAC policies, PVC risks, ownership, and cleanup steps.

## 17. Pre-Deployment Checklist for Node-Constrained Workloads

| Check | Expected Evidence |
| --- | --- |
| Right cluster and namespace | `kubectl config current-context`, explicit `-n` flag |
| Is `nodeName` genuinely needed? | Documented explanation why selectors/affinity cannot meet the need |
| Exact Node object name | `kubectl get node NODE_NAME -o yaml`, not confused with hostname label |
| Node healthy and approved for workload | `Ready` condition, taints, `spec.unschedulable` |
| Appropriate requests/limits | `Allocatable`, `Allocated resources`, and workload demand |
| Any hard constraints bypassed? | `nodeSelector`/affinity, taints, anti-affinity, topology spread |
| PVC/CSI compatibility | `WaitForFirstConsumer`, PV `nodeAffinity`, zones, attach modes |
| Device plugins / extended resources | Explicit device requests and verified node capabilities |
| `PodScheduled` distinct from `Ready` | Monitor `spec.nodeName`, Conditions, Events, logs |
| Controller supports failover | Deployments/StatefulSets/Jobs do not depend arbitrarily on static machines |
| Node autoscaling remains effective | Do not suppress unschedulable signals needed by autoscalers |
| RBAC/admission controls placement | Prevent unauthorized principals from hardcoding `nodeName` on sensitive nodes |
| Recovery plan ready | Update templates and roll out; never try mutating `nodeName` on bound Pods |
| Lab cleanup plan | Delete only your own Pods/namespace; never touch others' labels, taints, or PVCs |

## 18. Lab Cleanup

Before cleaning up:

~~~bash
kubectl -n node-placement-lab get pods
kubectl -n node-placement-lab get pvc
kubectl -n node-placement-lab get events --sort-by=.lastTimestamp
~~~

If the namespace is shared, delete **only the lab Pods you created**:

~~~bash
kubectl -n node-placement-lab delete pod selector-demo direct-demo no-match-selector --ignore-not-found
~~~

Only if you created `node-placement-lab` exclusively and verified **no other resources to preserve remain**, delete the namespace:

~~~bash
kubectl delete namespace node-placement-lab
~~~

**Never delete namespaces containing other people's workloads.** No edits to Node labels, taints, cordon/uncordon, PriorityClasses, or cluster storage are needed. `kubectl get all` does not list all object types, so never rely on it alone before deleting a namespace.

## Takeaways

**`spec.nodeName` directly pins a Node object, causing the Pod to skip normal scheduler Filter/Score/Bind selection; `nodeSelector` and node affinity express constraints or preferences for the scheduler to decide.** Pinning a node directly does not create CPU/RAM, heal unhealthy nodes, or guarantee volumes, images, or runtime succeed. It can also bypass hard protections including `NoSchedule` taints, anti-affinity, topology spread, and volume binding—which is especially hazardous with `WaitForFirstConsumer` PVCs. `schedulerName` chooses the **scheduler**, not the node. In production workloads, **prefer declaring node traits and resource demands** so Kubernetes orchestrates toward desired state; reserve `nodeName` for special controlled cases with verification and clear rollback plans.
