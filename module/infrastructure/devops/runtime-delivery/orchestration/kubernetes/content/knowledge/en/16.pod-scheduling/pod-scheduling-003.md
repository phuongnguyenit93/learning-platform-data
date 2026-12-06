# Node Affinity With Required or Preferred Conditions

## Lesson Objectives

When deploying workloads on Kubernetes, asking only to "run on any Node" is sometimes not enough. A real-time service may prefer high-performance Nodes; an app needing specialized hardware must run on Nodes labeled accordingly; while a batch job may run across multiple Node pools while favoring a lower-cost pool. **Node affinity** is the mechanism for expressing those requirements using **Node labels** and Pod scheduling rules.

The core distinction is:

- **Mandatory — `requiredDuringSchedulingIgnoredDuringExecution`:** Nodes that do not satisfy the rule are **ineligible** when the scheduler evaluates placement for the Pod.
- **Preferred — `preferredDuringSchedulingIgnoredDuringExecution`:** Nodes matching the rule receive **preference score points**; non-matching Nodes can still be chosen if they satisfy all mandatory constraints.
- **IgnoredDuringExecution:** after a Pod has been bound to a Node, changing that Node's labels **does not automatically evict or reschedule the Pod** solely because its node affinity no longer matches.

After this lesson, you will be able to:

1. Explain where Node affinity fits in the scheduler's **Filter → Score → Bind** pipeline.
2. Compare `nodeSelector`, required node affinity, preferred node affinity, and setting `nodeName` directly.
3. Write valid syntax for `spec.affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution.nodeSelectorTerms`.
4. Understand **OR logic across terms**, **AND logic within a term**, and operators `In`, `NotIn`, `Exists`, `DoesNotExist`, `Gt`, and `Lt`.
5. Assign `weight: 1..100` in `preferredDuringSchedulingIgnoredDuringExecution` and understand why a high weight still does not guarantee placement on a specific Node.
6. Combine affinity with Node labels, CPU/memory requests, taints/tolerations, storage topology, topology spread, and other constraints.
7. Diagnose `Pending`/`FailedScheduling`, bound Pods, and rollout failures related to placement constraints.
8. Practice on a multi-Node kind cluster, compare required vs. preferred, change labels after a Pod is running, restore them, and clean up safely.
9. Build clear, observable, and safe placement policies aligned with **desired state**.

**Module Context:** This lesson belongs to the *Pod Scheduling* chapter in the Kubernetes module covering Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. Any Node label changes or Pod creation/deletion in the examples must be performed only on a **dedicated lab cluster**. Never modify production Node labels just to observe scheduler behavior.

## 1. Real-World Scenario: "Prefer Fast Nodes" vs. "Require Fast Nodes"

A team manages two Node pools:

| Pool | Team-Managed Label | Capability |
|---|---|---|
| `blue` | `lab.example.com/pool=blue` | Nodes meeting special hardware or policy requirements |
| `green` | `lab.example.com/pool=green` | General-purpose Nodes with spare capacity |

Suppose there are two workloads:

**Workload A — worker requiring specialized hardware.** The binary only works properly on Nodes with verified hardware or configuration. Placing it on `green` could make the program fail. The placement rule must be **required**.

**Workload B — API favoring low-latency Nodes.** It runs fine on both `blue` and `green`, though latency is expected to be better on `blue`. If `blue` is full, running on `green` is still better than staying `Pending`. The right rule is usually **preferred**.

These two requirements can be expressed as:

```text
Worker A:
  pool = blue is a HARD constraint
  blue is full -> Pod stays Pending, does not fall back to green

API B:
  pool = blue is a PREFERENCE
  blue is full -> green can still be chosen if other constraints pass
```

Misdesigning this produces two opposite classes of incidents:

- Using **required** for a non-mandatory preference → Pods stay unscheduled even when other suitable Nodes exist.
- Using **preferred** for a true hard requirement like essential hardware → Pods can land on incompatible Nodes, leading to runtime errors or policy violations.

This also affects Deployment rollouts: a new version with an overly strict required rule can leave new Pods `Pending` and block `rollout status`, while old Pods keep running.

## 2. Where Does Node Affinity Sit in the Scheduling Mechanism?

When a Pod has not yet been assigned a location, `kube-scheduler` normally evaluates candidate Nodes against the PodSpec.

```mermaid
flowchart TD
    A["Pod not yet bound to a Node"] --> B["Scheduler finds candidate Nodes"]
    B --> C["Filter: mandatory constraints"]
    C --> D{"Any eligible Nodes?"}
    D -->|No| E["Pod Pending<br/>FailedScheduling / Unschedulable"]
    D -->|Yes| F["Score: rank among eligible Nodes"]
    F --> G["Select best Node per scheduler algorithm"]
    G --> H["Bind Pod to Node"]
    H --> I["kubelet/runtime starts containers"]
```

This is a simplified diagram of a typical scheduling cycle. In reality, there are scheduler plugins, reserve/permit/pre-bind steps, volume binding, scheduler profiles, priority, and other mechanisms. Key points to remember:

**Filter** answers: "Is this Node allowed to run the Pod?"  
**Score** answers: "Among allowed Nodes, which one should be preferred?"  
**Bind** records the Pod assignment to the Node.

### 2.1. Required Node Affinity Participates in Filter

Any Node failing `requiredDuringSchedulingIgnoredDuringExecution` is eliminated from the eligible Node list. Even if that Node has plenty of free CPU/RAM, the scheduler will not select it for the Pod.

You cannot offset a violated required constraint with a high-weight preferred rule. **Score points cannot rescue a Node already eliminated in Filter.**

### 2.2. Preferred Node Affinity Participates in Score

Once only Nodes meeting hard constraints remain, the scheduler evaluates **preference scores** from multiple sources, including preferred node affinity terms.

If a Node matches a preference, it can earn score points. However:

- The scheduler also computes scores from other plugins, such as resource and topology policies.
- Higher total-scoring Nodes are chosen according to configuration.
- A preference grants no exemption from taints, quotas, CPU, memory, volumes, or other hard rules.
- If only one Node passes Filter, preferences have no other Node to compare against.

### 2.3. Once a Pod Is Bound to a Node

Node affinity does not run as a continuous loop moving Pods to Nodes with "better labels." Once bound, kubelet runs containers on that Node; the scheduler does not relocate the Pod simply because another Node now offers a higher preference score.

Changing placement typically requires creating **new Pods** from an appropriate controller—such as rolling out a Deployment—or following an operational runbook. Do not delete stateful or critical Pods merely to refresh preference scores.

## 3. Node Labels: The Input Data for Affinity

Node affinity selects Nodes using key–value **labels**:

```yaml
metadata:
  labels:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
    lab.example.com/pool: blue
    lab.example.com/disk: ssd
```

This is a metadata snippet, not a full Node manifest to apply. A Node can carry many labels, both standard labels managed by Kubernetes/cloud providers and custom organization labels.

### 3.1. Common Labels

| Label | Example | Meaning to Verify |
|---|---|---|
| `kubernetes.io/os` | `linux` | Standard Node operating system label |
| `kubernetes.io/arch` | `amd64`, `arm64` | Standard CPU architecture label |
| `kubernetes.io/hostname` | `worker-01` | Hostname label; do not assume it always matches the Node name identically |
| `topology.kubernetes.io/zone` | `zone-a` | Topology zone when supplied by the environment |
| `topology.kubernetes.io/region` | `region-a` | Topology region |
| `lab.example.com/pool` | `blue` | Sample custom label set by operations |
| `lab.example.com/disk` | `ssd` | Classification label; must come from a reliable hardware inventory |

Never assume every kind cluster includes `topology.kubernetes.io/zone` or that every Node labeled `ssd` actually has an SSD. **Labels are metadata set by authorized actors; they do not measure or validate hardware on their own.**

### 3.2. Inspect Node Labels Before Writing Affinity

Read-only commands:

```bash
kubectl --context <CONTEXT> get nodes --show-labels

kubectl --context <CONTEXT> get nodes \
  -L kubernetes.io/os,kubernetes.io/arch,lab.example.com/pool

kubectl --context <CONTEXT> describe node <NODE_NAME>
```

Replace placeholders with your real context and Node names. If you write required affinity targeting a label absent from every Node, the Pod can stay `Pending` indefinitely.

### 3.3. Label Creation and Edits Must Be Controlled

On a lab cluster you own, you can label a Node:

```bash
kubectl --context <LAB_CONTEXT> label node <LAB_NODE_NAME> \
  lab.example.com/pool=blue --overwrite
```

Never do this in production without approval. Label changes can affect **many unscheduled Pods or new Pods during rollouts**, not just the Pod you are testing. A bad label change can break scale-ups, autoscaling, or failover.

When using labels for compliance or Node isolation, rely on trusted labeling sources, restricted RBAC permissions, and label protection mechanisms; never treat raw label text alone as a security boundary.

## 4. From nodeSelector to nodeAffinity

`nodeSelector` is the simplest form of Node selection: it requires the Node to contain **all** listed key–value pairs:

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
    lab.example.com/pool: blue
```

This means:

```text
os == linux
AND
pool == blue
```

When two conditions are both hard and equality-based, `nodeSelector` is concise. When you need **OR**, **NotIn**, **Exists**, numeric comparisons, or weighted preferences, `nodeAffinity` is far more expressive.

| Mechanism | Classification | Capabilities | Constraint Behavior |
|---|---|---|---|
| `nodeSelector` | Mandatory | Key–value equality, AND | Non-matching Nodes are eliminated |
| Node affinity `required...` | Mandatory | OR/AND logic, flexible operators | Non-matching Nodes are eliminated |
| Node affinity `preferred...` | Preference | Multiple weighted terms | Non-matching Nodes can still be selected |
| `nodeName` | Direct Node pin | Bypasses normal Node selection path | Not an affinity mechanism; avoid for normal workloads |

### 4.1. Using Both nodeSelector and nodeAffinity Together

If a Pod defines **both `nodeSelector` and required node affinity**, the Node must satisfy **both** sets of conditions. They are not alternatives that cancel each other out.

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
```

The Pod can only bind to Nodes carrying both Linux OS and `blue` pool labels (while still satisfying all other scheduling constraints).

### 4.2. Why Not Use nodeName to "Fix" a Pending Pod?

Example:

```yaml
spec:
  nodeName: some-node
```

`nodeName` specifies an exact Node and bypasses the default scheduler's placement decision; it also interacts differently with taints, kubelet, and volumes. It is **not a fallback** for broken affinity and can place a Pod on an unsuitable Node. In production systems, fix the labels, capacity, or policy causing `Unschedulable` rather than pinning the Node directly.

## 5. Required Node Affinity: Mandatory Conditions

Key syntax:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: required-blue
  namespace: affinity-lab
spec:
  restartPolicy: Never
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values:
                  - blue
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

With this expression, the scheduler considers only Nodes with `lab.example.com/pool=blue` as valid candidates (before applying other hard constraints).

If no Node carries the `blue` label, the Pod typically stays `Pending` and `FailedScheduling` Events describe why. **Kubernetes will not alter Node labels or relax required conditions** to make the Pod run.

### 5.1. Required Affinity Does Not Guarantee the Pod Can Run

A required rule is just **one of many filters**. A `blue` Node can still be eliminated due to:

- Insufficient CPU/memory request headroom as calculated by the scheduler.
- Untolerated `NoSchedule` taint.
- Occupied `hostPort`, `NotReady` Node status, or cordoned Node.
- PVC/PV topology constraints or incompatible volume attachment.
- Unsatisfied topology spread constraints.
- Other scheduler/admission policies, affinities, or admin configurations.

Therefore, "having a Node with the right label" is necessary for a required rule, yet **insufficient** to conclude the Pod will schedule.

## 6. Reading nodeSelectorTerms Logic Accurately: OR Outside, AND Inside

A common misconfiguration is assuming all required expressions are ANDed together. In reality:

1. Elements of `nodeSelectorTerms` are combined using **OR**.
2. Within a single term, `matchExpressions` are combined using **AND**.
3. If the same term has both `matchExpressions` and `matchFields`, both must be satisfied together.
4. If the Pod also defines `nodeSelector`, those conditions are **ANDed** with the required affinity result.

### 6.1. Example With OR Between Two Pools

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["blue"]
        - matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["green"]
```

Logic:

```text
(pool IN {blue})
OR
(pool IN {green})
```

The two terms represent two **valid options**, not "pool must equal blue and green simultaneously." When accepting multiple values for **the same key**, you can write this more concisely:

```yaml
nodeSelectorTerms:
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["blue", "green"]
```

Both forms are equivalent for this single-key example. When combining multiple intersecting conditions, term grouping becomes critical.

### 6.2. Example of AND Within One Term

```yaml
nodeSelectorTerms:
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["blue"]
      - key: lab.example.com/disk
        operator: In
        values: ["ssd"]
      - key: kubernetes.io/os
        operator: In
        values: ["linux"]
```

Logic:

```text
(pool == blue)
AND
(disk == ssd)
AND
(os == linux)
```

If a `blue` Node has `disk=hdd`, it **does not** satisfy this term. There is no "2 out of 3 criteria is enough" rule in required affinity.

### 6.3. Example of (A AND B) OR (C AND D)

Suppose you accept either `blue` Nodes with SSDs **or** `green` Nodes labeled `lab.example.com/approved=true`:

```yaml
nodeSelectorTerms:
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["blue"]
      - key: lab.example.com/disk
        operator: In
        values: ["ssd"]
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["green"]
      - key: lab.example.com/approved
        operator: In
        values: ["true"]
```

Expression:

```text
(pool=blue AND disk=ssd)
OR
(pool=green AND approved=true)
```

Putting all four expressions inside **one single term** would require a Node to be both blue and green if two separate `In` expressions are used for the same key, leaving no matching Nodes.

### 6.4. Empty nodeSelectorTerms Does Not Mean "No Constraints"

If you declare required node affinity without supplying any valid terms, do not assume it means "run on any Node." Kubernetes defines empty selectors/terms in required contexts to **match no Nodes**; depending on structure, validation may reject the manifest or Pods may stay unscheduled. If you want no required rule, **omit the field entirely**.

Conversely, omitting `requiredDuringSchedulingIgnoredDuringExecution` applies no required node affinity filter from that field, while other scheduling constraints still apply.

## 7. matchExpressions Operators

Each `NodeSelectorRequirement` contains:

```yaml
- key: lab.example.com/pool
  operator: In
  values: ["blue", "green"]
```

Basic operators:

| Operator | Label Evaluation Meaning | Example |
|---|---|---|
| `In` | Key exists and value is in the listed set | `pool In [blue,green]` |
| `NotIn` | Value is not in the listed set; missing key can also satisfy it | `pool NotIn [legacy]` |
| `Exists` | Key is present, regardless of value | `accelerator Exists` |
| `DoesNotExist` | Key is completely absent | `maintenance DoesNotExist` |
| `Gt` | Label value parsed as an **integer** is greater than threshold | `capacity-class Gt ["2"]` |
| `Lt` | Label value parsed as an **integer** is less than threshold | `capacity-class Lt ["5"]` |

### 7.1. In

```yaml
- key: lab.example.com/pool
  operator: In
  values: ["blue", "green"]
```

The Node must carry key `lab.example.com/pool` with value `blue` or `green`. Nodes missing that key do not match `In`.

### 7.2. NotIn

```yaml
- key: lab.example.com/pool
  operator: NotIn
  values: ["legacy"]
```

A Node with `pool=blue` satisfies this because `blue` is not `legacy`. **A Node missing the `pool` key can also satisfy `NotIn`** under Node selector semantics. This is an important trap if you intended to allow **only explicitly classified Nodes**.

If the key must exist **and** not equal `legacy`, combine two expressions in the same term:

```yaml
matchExpressions:
  - key: lab.example.com/pool
    operator: Exists
  - key: lab.example.com/pool
    operator: NotIn
    values: ["legacy"]
```

Then Nodes missing the `pool` key are eliminated by `Exists`. Still, if only two valid values (`blue`/`green`) exist, `In ["blue","green"]` is usually clearer than an implicit allowlist.

### 7.3. Exists and DoesNotExist

```yaml
matchExpressions:
  - key: lab.example.com/gpu-ready
    operator: Exists
```

If the key is present—even with an empty value or a non-"true" string—it counts as existing. If an exact value is required, use `In`.

```yaml
matchExpressions:
  - key: lab.example.com/decommissioning
    operator: DoesNotExist
```

The Node must not carry the `decommissioning` key. If a Node is marked with that key after the Pod is already running, `IgnoredDuringExecution` does not automatically evict the Pod; a separate drain/maintenance workflow is needed.

### 7.4. Gt and Lt

Suppose an organization applies integer-valued labels:

```text
lab.example.com/capacity-class=4
```

An expression:

```yaml
- key: lab.example.com/capacity-class
  operator: Gt
  values: ["2"]
```

Matches only if the key exists, its value parses as an appropriate integer, and it is greater than 2. `Lt` works in the opposite direction.

Upper-bound example using the same Node tiering label:

```yaml
matchExpressions:
  - key: lab.example.com/capacity-class
    operator: Lt
    values: ["5"]
```

A Node with `capacity-class=4` matches `Lt 5`; a Node with `capacity-class=5` does not. Do not use these string-parsed comparison operators to replace the scheduler's resource request calculations.

**Note:** Labels are **still strings**, not a CPU/memory accounting system. Labeling `capacity-class=4` does not mean a Node has 4 CPUs or 4 GiB RAM; the scheduler still checks `resources.requests` and `allocatable`. `Gt`/`Lt` require properly formatted integer strings—do not pass values like `"2Gi"` or `"500m"`.

### 7.5. Value Rules per Operator

| Operator | `values` in YAML |
|---|---|
| `In` and `NotIn` | List of one or more values |
| `Exists` and `DoesNotExist` | No values needed; leave empty or omit field per schema |
| `Gt` and `Lt` | Single string representing an integer |

Do not provide a list of values with `Exists`, or multiple thresholds with `Gt`. API server validation can reject malformed manifests.

### 7.6. matchFields: Selecting by Node Field

In addition to `matchExpressions` on labels, Node affinity supports `matchFields`. The commonly supported field in this context is the Node's `metadata.name`:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchFields:
        - key: metadata.name
          operator: In
          values: ["worker-01"]
```

**Do not treat `matchFields` as a general query language for arbitrary Node fields.** Supported fields are limited; verify against your cluster version and docs. Pinning a single Node name also easily causes `Pending` during Node maintenance; prefer Node pool labels when the requirement is policy-based rather than tied to one specific machine.

## 8. Preferred Node Affinity: Soft Constraints and Weights

A Pod might prefer running on `blue` while still allowing `green`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: preferred-blue
  namespace: affinity-lab
spec:
  restartPolicy: Never
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
```

Here:

- Nodes matching `pool=blue` receive preference score points.
- `pool=green` Nodes are **not eliminated merely for not matching**.
- The Pod must still satisfy resources, taints, storage, and other required constraints.
- `weight: 100` is a high preference weight, **not a 100% probability** or a promise to "always run on blue."

### 8.1. Weight and Preference Structure

A preferred entry consists of:

```yaml
- weight: 80
  preference:
    matchExpressions:
      - key: lab.example.com/disk
        operator: In
        values: ["ssd"]
```

`weight` is an integer from **1 to 100** used to add points for Nodes matching `preference`. Inside `preference`, expression logic works like a Node selector term: expressions within the term are ANDed.

### 8.2. Multiple Preferences Accumulate Points

Example preferring the `blue` pool more strongly than SSDs:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 80
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
  - weight: 20
    preference:
      matchExpressions:
        - key: lab.example.com/disk
          operator: In
          values: ["ssd"]
```

Illustrative **raw affinity points** before scheduler normalization and combination with other plugins:

| Node | pool | disk | Matches pool blue? | Matches SSD? | Illustrative Score Contribution |
|---|---|---|---|---|---:|
| A | blue | ssd | Yes (+80) | Yes (+20) | 100 |
| B | blue | hdd | Yes (+80) | No | 80 |
| C | green | ssd | No | Yes (+20) | 20 |
| D | green | hdd | No | No | 0 |

This is **not the final total score** of `kube-scheduler` and must not be treated as an absolute placement formula. Other scoring plugins and configured normalization also apply.

### 8.3. Preferred Does Not Create a "Fallback" for a Misconfigured Required Rule

Consider this Pod:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["blue"]
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        preference:
          matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["green"]
```

**`green` Nodes are still eliminated** because required allows only `blue`. A preferred-green weight cannot bring `green` Nodes back into the candidate set. To allow both `blue` and `green` while preferring `green`, required must permit **both**, or omit required if no hard allowlist is needed.

### 8.4. Preferences Do Not Replace SLAs or Application Configuration

An API that prefers SSD Nodes will not automatically see lower latency if the bottleneck is the database or network. A Pod preferring `blue` is not guaranteed to always run on `blue`, especially when `blue` Nodes are full or tainted.

Define **hard constraints** strictly from genuine technical/compliance requirements and **soft preferences** from optimization goals. Measure outcomes using latency, throughput, error rate, cost, and replica distribution after deployment.

## 9. IgnoredDuringExecution: Labels Changing After a Pod Starts

Both field names end with `IgnoredDuringExecution`. Read the timeline carefully:

```text
T0  Node A has pool=blue
T1  Scheduler binds Pod required-blue to Node A
T2  Kubelet starts container; Pod Running
T3  Operator changes Node A label to pool=green
T4  Old Pod is NOT automatically evicted just because node affinity no longer matches
T5  NEW Pods requiring pool=blue must be re-evaluated by the scheduler
```

**This does not mean the old Pod stays forever.** The Pod can still stop or be evicted due to Node failure, untolerated `NoExecute` taints, resource pressure, API deletion, rollouts, lifecycle events, or other reasons. Only a label change breaking affinity match **does not by itself trigger Pod relocation**.

### 9.1. Key Consequence During Scaling or Rollouts

A Deployment has two older Pods Running on Nodes labeled `blue`. An administrator relabels those Nodes to `green`. Existing Pods may keep serving; when HPA scales up or a Deployment rollout starts:

- New Pods use the **Pod template with `required-blue`**.
- The scheduler sees no Nodes left with `pool=blue`.
- New Pods stay Pending with `FailedScheduling`.
- The rollout or scale-up stalls, even though old Pods still look healthy.

This is why you must inspect **current Node labels** when diagnosing a failed rollout rather than looking only at existing Pods.

### 9.2. No Automatic Rebalancing Based on Preferences

A Pod lands on `green` because `blue` was full. Later, `blue` frees up capacity and offers a better preference score. The scheduler **does not automatically move the existing Pod** to `blue`. If rebalancing is needed, use designed operational/controller mechanisms (such as controlled Pod replacement) respecting PDBs, readiness, and data safety.

### 9.3. Do Not Mass-Delete Pods to "Study" This Mechanism

In our lab we will modify test Node labels and observe Pods. In production, changing Node labels or deleting Pods can affect resources owned by multiple teams. For StatefulSets or workloads with PVCs, moving Pods involves volume attach/detach, quorum, replication, and data consistency; always follow an approved runbook.

## 10. How Affinity Interacts With Other Scheduling Constraints

Node affinity is only one piece of placement. A Node must satisfy **all active hard constraints**.

### 10.1. Node Affinity and Taints/Tolerations

**Node affinity** describes which labeled Nodes a Pod wants or accepts.  
**Node taints** describe how a Node repels Pods lacking matching tolerations in relevant cases.

Suppose a Node carries:

```bash
# Illustrative command only; do not run on real Nodes without approval.
kubectl --context <LAB_CONTEXT> taint node <LAB_NODE_NAME> \
  dedicated=gpu:NoSchedule
```

A Pod with required affinity for `pool=gpu` can still be **rejected** if it lacks a toleration for `dedicated=gpu:NoSchedule`.

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: gpu
      effect: NoSchedule
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["gpu"]
```

A toleration only says the Pod **can** tolerate the taint; it **does not require** the scheduler to pick that tainted Node. To steer workloads onto dedicated pools, you usually combine affinity/selector with taints/tolerations. Conversely, Node affinity grants no exemption from taints.

| Node | pool label | Taint | Pod requiring pool=gpu, no toleration | With toleration |
|---|---|---|---|---|
| A | gpu | `dedicated=gpu:NoSchedule` | Ineligible | Eligible if other filters pass |
| B | general | None | Ineligible due to affinity | Ineligible due to affinity |
| C | gpu | None | Eligible | Eligible |

A `NoExecute` taint can also affect **already-running Pods** lacking tolerations, unlike node affinity's `IgnoredDuringExecution` semantics. These are two independent mechanisms.

### 10.2. CPU, Memory, and Extended Resources

An 8-CPU `blue` Node cannot always fit another Pod requesting 2 CPUs. The scheduler compares **requests** against **allocatable** capacity and already-requested resources; point-in-time CPU usage is not the sole Filter calculation.

```yaml
containers:
  - name: api
    image: example.invalid/api:1.0
    resources:
      requests:
        cpu: "2"
        memory: 4Gi
```

This snippet is illustrative only. If all `blue` Nodes lack 2 available CPU units based on allocated requests, a `required-blue` Pod can stay `Pending` even while `green` Nodes have spare capacity. A `preferred-blue` Pod can fall back to `green` if `green` passes Filter.

For GPUs or accelerators, node affinity helps select the **pool type**, yet the application must still declare extended resource/device requests when provided by the cluster, alongside verifying drivers, plugins, and image compatibility. A `"gpu=true"` label does not grant a container access to a device.

### 10.3. PVCs, Topology, and StorageClass

A StatefulSet or Pod with a PVC bound to a specific zone/Node may be unable to run on your desired Node even if node affinity matches.

Example:

```text
Pod required: zone-a
Bound PV: usable only in zone-b

Result:
  No Node satisfies both affinity
  and volume topology
```

With a `WaitForFirstConsumer` StorageClass, the scheduler and volume controller coordinate where to provision the PV based on Nodes eligible for the Pod. Even so, if selectors are too narrow or capacity does not exist, Pods/PVCs can still stall. Check `kubectl describe pod`, `kubectl get pvc,pv,storageclass`, and storage topology rather than blindly editing Node labels.

**Never alter a stateful database's node affinity to "force it into another zone" without understanding volume attach/detach, replication, and recovery.**

### 10.4. Pod Affinity, Anti-Affinity, and Topology Spread

Node affinity inspects **Node labels**. Other mechanisms answer different questions:

| Mechanism | Target Matched | Use Case |
|---|---|---|
| Node affinity | Node labels or fields | Run only on SSD pool; prefer Nodes in a zone |
| Pod affinity | Labels of other Pods in a topology domain | Co-locate near a cache/service in the same group |
| Pod anti-affinity | Labels of other Pods in a topology domain | Avoid placing replicas on the same Node/zone |
| Topology spread constraints | Counts of selector-matching Pods by topology | Balance replicas across Nodes/zones |
| Taint/toleration | Node taints and Pod tolerations | Reserve a Node pool for matching workloads |

A Deployment wanting three replicas spread across multiple Nodes may need **topology spread constraints**, not just preferred node affinity. If all replicas merely "prefer blue," they can still pile onto a single `blue` Node when other conditions permit.

Illustrative PodSpec snippet using topology spread to **prefer** distributing `app=web` Pods across Nodes:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: kubernetes.io/hostname
      whenUnsatisfiable: ScheduleAnyway
      labelSelector:
        matchLabels:
          app: web
```

Here, `whenUnsatisfiable: ScheduleAnyway` is a **preference** for even spreading, not a hard filter. If a hard requirement is needed, understand `DoNotSchedule`, `minDomains`, and eligible topology domains for your version. Node affinity continues to be evaluated alongside topology spread; spread does not make a Node eliminated by required affinity eligible.

### 10.5. When Multiple Hard Constraints Conflict

Suppose a Pod specifies:

```text
nodeSelector: os=linux
required nodeAffinity: pool=blue
required podAntiAffinity: not on same hostname as another replica
topologySpread: skew must stay within limit
PVC: zone-a
requests: cpu=2, memory=4Gi
```

Each rule makes sense individually, yet the **intersection of all eligible Node sets can be empty**. When that happens, a `Pending` Pod is not a random glitch; placement policy must be evaluated as a simultaneous system of constraints.

### 10.6. Autoscaling Cannot Eliminate Unsatisfiable Constraints

Cluster Autoscaler or other Node provisioners (if installed) can only add Nodes matching node group/provisioner configurations and limits. If required affinity demands a label no provisioned Node group supplies, scaling the cluster will not resolve it.

HPA increasing Deployment replicas also only creates more Pods with the same Pod template. If required Node affinity is too narrow, scaling replicas simply produces more `Pending` Pods. **Requesting more replicas does not increase eligible capacity.**

## 11. Designing a Resilient Placement Policy

### 11.1. Classify "Mandatory" vs. "Desired"

Before writing YAML, list each requirement:

| Requirement | Hard or Soft? | Implementation Example |
|---|---|---|
| OS/architecture compatibility with binary | Usually hard | `nodeSelector kubernetes.io/arch=arm64` when image only supports arm64 |
| Essential hardware device | Hard | Node affinity to verified pool + extended resource |
| Regulatory data compliance boundary | Hard if mandated by policy | Controlled topology labels + additional policies |
| Lower cost | Soft if running elsewhere is allowed | Preferred affinity |
| Better latency | Soft if fallback is acceptable | Preferred affinity + measured results |
| Spread replicas for availability | Weigh hard vs. soft topology spread | Topology spread / anti-affinity |
| Dedicate Nodes to authorized workloads | Combined policy | Taints/tolerations + affinity + RBAC/admission |

**Useful naming rule:** Labels should reflect verifiable Node attributes, such as `lab.example.com/cpu-family`, `lab.example.com/nodepool`, or `lab.example.com/storage-tier`; do not attach labels like `production-safe=true` without a process enforcing that meaning.

### 11.2. Choose Pools Over Fixed Nodes

Avoid:

```yaml
matchFields:
  - key: metadata.name
    operator: In
    values: ["worker-01"]
```

unless the task is genuinely tied to that exact Node. If that single Node enters maintenance, the Pod gets stuck. Prefer:

```yaml
matchExpressions:
  - key: lab.example.com/pool
    operator: In
    values: ["blue"]
```

and ensure **enough Nodes exist** in the pool to meet availability targets. `"Pool blue"` is only a classification name; if it contains just one Node, it remains a capacity single point of failure.

### 11.3. Avoid Overconstraining

Setting required when only one current Node matches—and later adding required `"ssd"` and `"zone-a"`—can shrink the eligible Node set to zero. Before each change, answer:

1. How many **current** Nodes satisfy the condition?
2. If one Node fails or drains, do backup Nodes remain?
3. Do new Nodes from the autoscaler carry the same labels?
4. Is there enough CPU/memory/GPU/PVC capacity for rollout `maxSurge`?
5. Do taints, PDBs, or topology spread shrink eligible Nodes further?
6. Which requirements can become preferred while still meeting SLOs?

### 11.4. Trust and Security of Node Labels

Do not treat Node labels as security proof if an untrusted component can set them. For workloads requiring strict placement controls:

- Restrict sensitive classification labels so only Node-management principals can apply them.
- Consider the Node authorizer and `NodeRestriction` admission plugin along with appropriate **protected label keys** to prevent kubelets from self-labeling their Nodes as eligible.
- Use Node pool separation, cloud IAM permissions, admission policies, runtime isolation, and network policies appropriately; **node affinity is neither encryption nor a sandbox**.
- Audit Node label changes and verify labels come from trusted sources.

Having `trusted` in a key name does not automatically protect that label. Real cluster configuration and permission boundaries are required.

### 11.5. Scheduler Profiles and addedAffinity

Some clusters configure **scheduler profiles** with `addedAffinity` on the NodeAffinity plugin. The scheduler can then enforce extra constraints not visible directly in the PodSpec. If a Pod stays `Pending` even though its YAML looks valid and Nodes have matching labels, operators should inspect the active profile/`schedulerName` and enabled scheduling plugins.

Do not assume every cluster runs a single identically configured default scheduler, and never tweak production scheduler settings just to unblock a test Pod.

## 12. Practical Example: Require Valid Pools, Prefer SSD

A data-processing system is allowed to run only on two approved pools: `blue` and `green`. Within them, SSDs speed up processing but are not mandatory.

PodSpec snippet:

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue", "green"]
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: lab.example.com/disk
                operator: In
                values: ["ssd"]
        - weight: 20
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
```

Read the policy in order:

1. **Filter:** Node must have pool `blue` or `green`; unlabeled or other-pool Nodes are eliminated.
2. **Score:** If the Node has `disk=ssd`, add weight 80 preference; if `blue`, add weight 20.
3. **Select:** The scheduler compares eligible Nodes using aggregate scoring and binds the Pod.
4. **Run:** Kubelet starts containers; labels can change later without automatically rescheduling existing Pods.

### 12.1. Manual Policy Verification Table

Assume all Nodes have equivalent resources and no taints:

| Node | pool | disk | Passes Required? | Illustrative Raw Affinity Score |
|---|---|---|---|---:|
| node-a | blue | ssd | Yes | 100 |
| node-b | green | ssd | Yes | 80 |
| node-c | blue | hdd | Yes | 20 |
| node-d | green | hdd | Yes | 0 |
| node-e | legacy | ssd | **No** | Not scored as a candidate |
| node-f | Missing pool key | ssd | **No** | Not scored as a candidate |

Do not conclude `node-a` is guaranteed to win, because the scheduler runs other scoring plugins and Nodes vary in resources and timing. What this table proves is that **`node-e`/`node-f` cannot be rescued by SSD preference**.

### 12.2. Broken Example: Expecting green as Fallback While Requiring Only blue

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 100
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["green"]
```

This policy **does not** use `green` as a fallback. If the goal is "prefer blue, but green is acceptable," update required to permit both and put preferred on `blue`, or drop required if no strict allowlist is needed.

## 13. Effects on Deployments, Services, and Multi-Zone Environments

### 13.1. Deployment Rollouts

A Deployment specifies required affinity in `spec.template.spec.affinity`. When the Pod template changes, the controller creates new Pods that must be bound to eligible Nodes. If the matching pool lacks capacity, the rollout can stall:

```text
Deployment desired replicas: 4
Old Pods: 4 Ready
New Pods: 2 Pending because required pool lacks capacity
Rollout: stalled
```

Do not blindly increase `progressDeadlineSeconds` as a primary fix. Inspect `describe pod`, `FailedScheduling` Events, requests, Node labels, placement policies, and capacity reserved for `maxSurge`.

### 13.2. Services Do Not Select Nodes

A Service normally routes to **Pod endpoints** based on selectors/EndpointSlices and readiness. Whether a Pod landed on `blue` or `green` was decided earlier by the scheduler; Services do not enforce `nodeAffinity` directly.

Node affinity can influence network locality and latency, yet it **does not replace** Services, DNS, NetworkPolicy, Ingress, or request-routing rules. If an API Pod on `green` is Ready, the Service can route traffic to it per its configuration semantics.

### 13.3. Zone Affinity and High Availability

`topology.kubernetes.io/zone` can be used as a Node label:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 50
    preference:
      matchExpressions:
        - key: topology.kubernetes.io/zone
          operator: In
          values: ["zone-a"]
```

This is a syntax example; not every cluster has `zone-a`. If DR/availability requires distributing replicas across zones, use topology spread constraints/anti-affinity and design availability accordingly. Placing a preference only on `zone-a` can pack too many Pods into one zone, increasing impact if that zone goes down.

### 13.4. Tainted Nodes and Sensitive Placement

If a pool is reserved for authorized workloads, **a toleration is not an access credential** and a `"secure=true"` label is not a security guarantee. Combine RBAC, admission policies, Node isolation, ServiceAccounts, Secret handling, NetworkPolicy, and infrastructure controls, especially for sensitive data processing.

## 14. Hands-On Lab: Required, Preferred, and Modifying Node Labels

This lab uses a **dedicated kind cluster with two worker Nodes**, requires no database, PVC, or Secret, and runs harmless `sleep` processes. Objectives:

1. Verify a **`required-blue`** Pod binds only to the `blue` Node.
2. Verify **`required-unmatched`** stays Pending when no Node satisfies it.
3. Observe **`preferred-blue`** can choose the matching Node, without a 100% guarantee.
4. Verify **`preferred-absent`** still runs when its preference matches no Node.
5. Test a combined **`required blue/green + preferred SSD`** Pod.
6. Change the label of the Node running a required Pod and observe **`IgnoredDuringExecution`**.
7. Restore the label so a newly Pending Pod schedules, then clean up lab resources safely.

**Safety:** Never alter Node labels on shared clusters. Node labels are **cluster-scoped metadata** that can affect multiple namespaces; in this lesson use only a kind cluster you created yourself. Never run label-changing scripts in production to test behavior.

### 14.1. Tools and Cluster Verification

Required:

- Compatible `kubectl` and `kind`.
- A container engine supported by kind (such as Docker/Podman depending on setup).
- Permission to create a local kind cluster, Namespaces, Pods, and edit Node labels within the **lab cluster**.
- Network access to pull `busybox:1.36` and sufficient CPU/RAM for two workers and a control-plane.

First check:

```bash
kubectl version --client
kind version
kind get clusters
```

If a kind cluster named `affinity-lab` already exists and you **are unsure you own it**, do not modify or delete it. Create a cluster with a different name and update all cluster/context names in the examples.

### 14.2. Kind Configuration With Two Workers

Create a local file `kind-affinity.yaml` on your lab machine:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

Only when `affinity-lab` does not exist and creation is permitted:

```bash
kind create cluster --name affinity-lab --config kind-affinity.yaml

kubectl config get-contexts
kubectl --context kind-affinity-lab cluster-info
kubectl --context kind-affinity-lab get nodes -o wide
```

In typical kind setups, the two workers are usually named:

```text
affinity-lab-worker
affinity-lab-worker2
```

**Verify the actual names from `get nodes` before labeling.** If names differ, substitute the actual returned Node names. Do not assume cloud-provider zone/region labels exist on kind.

### 14.3. Label the Two Lab Nodes

On your verified lab cluster, label the first worker `blue` + `ssd`, and the second worker `green` + `hdd`:

```bash
kubectl --context kind-affinity-lab label node affinity-lab-worker \
  lab.example.com/pool=blue lab.example.com/disk=ssd --overwrite

kubectl --context kind-affinity-lab label node affinity-lab-worker2 \
  lab.example.com/pool=green lab.example.com/disk=hdd --overwrite

kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk
```

Expected:

| Lab Node | lab.example.com/pool | lab.example.com/disk |
|---|---|---|
| `affinity-lab-worker` | `blue` | `ssd` |
| `affinity-lab-worker2` | `green` | `hdd` |
| Control-plane | No lab labels applied | No lab labels applied |

The `disk=ssd` label here is strictly a **mock scheduling label**; it does not imply the physical machine actually has an SSD. In real environments, never use test labels to assert hardware properties.

### 14.4. Create a Dedicated Namespace

Check namespace:

```bash
kubectl --context kind-affinity-lab get namespace affinity-lab
```

If it returns `NotFound` on your owned cluster:

```bash
kubectl --context kind-affinity-lab create namespace affinity-lab
```

If the namespace already holds someone else's resources, change the namespace name across **all YAML files and commands** rather than overwriting. Lab Pods use the label:

```yaml
app.kubernetes.io/part-of: affinity-lab
```

for easy filtering and cleanup.

### 14.5. Save affinity-pods.yaml

This file creates **five Pods** for comparison. In the lab, the Pods have no controller and run `sleep 3600` to give plenty of observation time. All containers use low CPU/memory requests and disable API token automounting.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: affinity-required
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: required
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: affinity-unmatched
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: required-impossible
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["purple"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: affinity-preferred
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: preferred
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: affinity-prefer-absent
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: preferred-unmatched
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["purple"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: affinity-combined
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: combined
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue", "green"]
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: lab.example.com/disk
                operator: In
                values: ["ssd"]
        - weight: 20
          preference:
            matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Pre-apply analysis:

| Pod | Hard Constraint | Soft Constraint | Expected Observation |
|---|---|---|---|
| `affinity-required` | `pool=blue` | None | Binds only to `blue` Node if resources suffice |
| `affinity-unmatched` | `pool=purple` | None | Pending because no `purple` Node exists |
| `affinity-preferred` | No required node affinity | Prefers `pool=blue`, weight 100 | Typically leans toward `blue` when eligible, not guaranteed |
| `affinity-prefer-absent` | No required node affinity | Prefers `pool=purple`, matching no Nodes | Can still schedule per other filters |
| `affinity-combined` | `pool=blue` or `green` | Prefers SSD and `blue` | Only `blue`/`green` workers eligible; `blue` earns higher affinity points |

**Conditional expectation:** If the cluster cannot pull images or runs out of Node resources, Pods may not reach Running even after binding. Always inspect the `NODE` column, Pod phase, and Events rather than assuming any mismatch with the table is an affinity error.

### 14.6. Server-Side Dry-Run, Diff, and Apply

With the namespace existing:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  apply --dry-run=server -f affinity-pods.yaml -o name

kubectl --context kind-affinity-lab -n affinity-lab \
  diff -f affinity-pods.yaml

# Run only after reviewing context, namespace, and YAML.
kubectl --context kind-affinity-lab -n affinity-lab \
  apply -f affinity-pods.yaml

kubectl --context kind-affinity-lab -n affinity-lab \
  get pods -l app.kubernetes.io/part-of=affinity-lab -o wide
```

`kubectl diff` may return **exit code 1** to indicate differences exist; not every non-zero exit code is a failure. Server-side dry-run validates schema/admission, **without guaranteeing the scheduler will find eligible Nodes**; thus `affinity-unmatched` passes dry-run yet remains Pending upon actual apply.

### 14.7. Verify required Lands Only on the blue Node

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  wait --for=condition=Ready pod/affinity-required --timeout=120s

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required -o wide

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}'

kubectl --context kind-affinity-lab \
  get node affinity-lab-worker \
  -o jsonpath='{.metadata.labels.lab\.example\.com/pool}{"\n"}'
```

**Note on JSONPath for labels with dots and slashes:** escaping syntax in the last command can depend on your shell and JSONPath usage; if reading the key fails, use this more reliable form:

```bash
kubectl --context kind-affinity-lab get node affinity-lab-worker \
  -L lab.example.com/pool,lab.example.com/disk
```

Expect `affinity-required` on the worker carrying `pool=blue`. If it stays Pending, inspect `describe pod` and Node conditions; if it fails during image pull, that does not mean Filter picked the wrong Node.

### 14.8. Read Why required-unmatched Failed to Schedule

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-unmatched -o wide

kubectl --context kind-affinity-lab -n affinity-lab \
  describe pod affinity-unmatched

kubectl --context kind-affinity-lab -n affinity-lab \
  get events --sort-by=.metadata.creationTimestamp
```

Expected:

- Pod `affinity-unmatched` stays in `Pending` phase.
- `spec.nodeName` is empty because it has not bound.
- Events report `FailedScheduling`, with text similar to "node(s) didn't match Pod's node affinity/selector".

Exact wording and Node counts vary by version and scheduler. Nodes without `pool=purple` **cannot become candidates simply because they have spare CPU/RAM**.

Do not use `kubectl wait --for=condition=Ready` on this Pod as a lab success check, because the exercise **intentionally creates an Unschedulable Pod**.

### 14.9. Verify Preferences Are Not Mandatory

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-preferred affinity-prefer-absent affinity-combined -o wide

kubectl --context kind-affinity-lab -n affinity-lab \
  describe pod affinity-preferred

kubectl --context kind-affinity-lab -n affinity-lab \
  describe pod affinity-prefer-absent
```

Record your observations:

| Pod | Observed Node | Does It Violate Any Rule? |
|---|---|---|
| `affinity-preferred` | Record from `-o wide` | Even if not on `blue`, still valid since soft |
| `affinity-prefer-absent` | Record from `-o wide` | Can still run despite no Node having `purple` |
| `affinity-combined` | Record from `-o wide` | Must belong to `blue`/`green` pool if bound per policy |

This is what the lab demonstrates: **hard rules eliminate Nodes; soft rules do not**. Do not expect `affinity-preferred` to land on `blue` in every cluster; taints, other scoring plugins, or resource conditions can change the result.

### 14.10. IgnoredDuringExecution Experiment: Removing a Label While a Pod Runs

**Precondition:** `affinity-required` is bound to the `pool=blue` worker, is `Running`, and you are certain the Node belongs to your **private kind lab**. If the Pod is not bound yet, stop and diagnose rather than removing labels.

Record the Pod's Node:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}'

kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk
```

On the **lab's blue worker**, remove only the `pool` key:

```bash
# Trailing '-' removes that label key.
kubectl --context kind-affinity-lab label node affinity-lab-worker \
  lab.example.com/pool-

kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required -o wide
```

Expect the already-bound Pod to **remain on the old Node**, because the required rule applies only at scheduling time and carries the `IgnoredDuringExecution` suffix. It does not automatically hop to `green` or get evicted simply because the `pool` key disappeared.

**Do not misunderstand** this as meaning Node labels no longer matter. For new Pods, the scheduler evaluates **current label state**; currently no worker carries `pool=blue` if the lab is configured as shown.

### 14.11. Create a New Pod When No blue Node Remains

Save `affinity-after-change.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: affinity-after-change
  namespace: affinity-lab
  labels:
    app.kubernetes.io/part-of: affinity-lab
    example.com/case: after-node-label-removal
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: lab.example.com/pool
                operator: In
                values: ["blue"]
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

After verifying the lab cluster and reviewing the YAML:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  apply --dry-run=server -f affinity-after-change.yaml -o name

kubectl --context kind-affinity-lab -n affinity-lab \
  apply -f affinity-after-change.yaml

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-required affinity-after-change -o wide

kubectl --context kind-affinity-lab -n affinity-lab \
  describe pod affinity-after-change
```

Expected:

| Pod | Creation Time | Expected State After Removing blue Label |
|---|---|---|
| `affinity-required` | Before label removal | Remains Running on old worker unless another issue occurs |
| `affinity-after-change` | After label removal | Pending/Unschedulable because no `blue` Node remains |

This explains the Deployment situation where **old Pods remain healthy while a new rollout fails to progress** after Node labels changed.

### 14.12. Restore the Label and Watch the Pending Pod Get Scheduled

Restore only **the label of the lab worker you just removed**:

```bash
kubectl --context kind-affinity-lab label node affinity-lab-worker \
  lab.example.com/pool=blue --overwrite

kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk

kubectl --context kind-affinity-lab -n affinity-lab \
  get pod affinity-after-change -w
```

Assuming the cluster has sufficient resources and image pulls succeed, the scheduler now has an eligible `blue` Node to bind the new Pod. Stop watching with `Ctrl+C`, then verify:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  wait --for=condition=Ready pod/affinity-after-change --timeout=120s

kubectl --context kind-affinity-lab -n affinity-lab \
  get pods -l app.kubernetes.io/part-of=affinity-lab -o wide
```

The Pod transitioning from Pending to bound/Running after restoring the label demonstrates **normal scheduling reconciliation**. No change to the PodSpec itself was required in this example. If the Pod remains Pending, inspect Events and check resources, taints, or other filters.

### 14.13. Controlled Variation Exercises

Once you understand the main results, you can **create new Pods with distinct names** on the same lab cluster to test expressions:

- Required `pool In [blue,green]` and `disk In [ssd]` in the same term: only the `blue+ssd` worker matches under the current setup.
- Two OR terms: one term `pool=blue`, one term `pool=green`: both workers are candidates.
- `pool NotIn [blue]`: the `green` worker and any Node lacking a `pool` label can match before taints/resources are checked.
- `pool Exists` combined with `pool NotIn [blue]`: Nodes without `pool` are excluded.
- Preferred `pool=purple` without required: the scheduler can pick another Node.

When testing variations, use **separate filenames and Pod names**, validate with server-side dry-run, and delete only your variation Pods. Never try to edit running Pods directly, since most scheduling-related PodSpec fields are immutable after creation.

### 14.14. Safe Cleanup

Before deleting, verify the target cluster:

```bash
kubectl --context kind-affinity-lab cluster-info
kubectl --context kind-affinity-lab -n affinity-lab \
  get pods -l app.kubernetes.io/part-of=affinity-lab
kubectl --context kind-affinity-lab get nodes \
  -L lab.example.com/pool,lab.example.com/disk
```

Only if you own **the Pods from both lab files**:

```bash
kubectl --context kind-affinity-lab -n affinity-lab \
  delete -f affinity-after-change.yaml

kubectl --context kind-affinity-lab -n affinity-lab \
  delete -f affinity-pods.yaml
```

If you want to **keep the lab cluster** for other lessons, remove only the test labels you applied (never delete infrastructure labels):

```bash
kubectl --context kind-affinity-lab label node affinity-lab-worker \
  lab.example.com/pool- lab.example.com/disk-

kubectl --context kind-affinity-lab label node affinity-lab-worker2 \
  lab.example.com/pool- lab.example.com/disk-
```

Only when the Namespace and cluster were created **exclusively for this lesson**, with no other user's data or resources remaining:

```bash
kubectl --context kind-affinity-lab delete namespace affinity-lab

# Deletes the entire local kind cluster; run last and only on an owned cluster.
kind delete cluster --name affinity-lab
```

**Warning:** `kind delete cluster` removes the **entire cluster**, not just the lab namespace. Never apply this cleanup step to staging/production or shared clusters.

## 15. Diagnosing Pending Pods Caused by Scheduling

When a Pod has no Node, gather **evidence from the Pod, Nodes, and scheduler Events** before removing constraints.

### 15.1. Outside-In Investigation Workflow

```mermaid
flowchart TD
    A["Pod Pending"] --> B["Verify cluster, namespace, Pod name"]
    B --> C{"Does Pod have spec.nodeName?"}
    C -->|No| D["describe pod and FailedScheduling Events"]
    C -->|Yes| E["Kubelet/runtime, image pull,<br/>volume mount, container startup"]
    D --> F{"Do any Nodes match required affinity?"}
    F -->|None| G["Check Node labels,<br/>selector, OR/AND, operators"]
    F -->|Yes| H["CPU/memory requests,<br/>taints, topology, PVC, policy"]
    G --> I["Fix labels or policy<br/>through approved process"]
    H --> I
    E --> J["Diagnose Node/runtime<br/>do not blame affinity"]
    I --> K["Re-observe Pod placement"]
```

Steps:

1. Verify `kubectl config current-context` or pass `--context` explicitly.
2. Run `kubectl get pod -o wide`: is a Node assigned or empty?
3. Inspect `kubectl describe pod` and Events, especially `FailedScheduling`.
4. Compare required affinity and `nodeSelector` against **current Node labels**.
5. If matching Nodes exist, check taints/tolerations, resource requests, PVCs, topology, `hostPort`, and scheduler profiles.
6. If the Pod is already bound to a Node but Waiting/`ContainerCreating`, pivot to kubelet, images, volumes, or app debugging.
7. Edit configurations only after identifying **which condition cannot be satisfied**.

### 15.2. Useful Read-Only Commands

```bash
kubectl --context <CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o wide

kubectl --context <CONTEXT> -n <NAMESPACE> \
  describe pod <POD_NAME>

kubectl --context <CONTEXT> -n <NAMESPACE> \
  get pod <POD_NAME> -o yaml

kubectl --context <CONTEXT> -n <NAMESPACE> \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context <CONTEXT> \
  get nodes -L lab.example.com/pool,lab.example.com/disk

kubectl --context <CONTEXT> \
  describe node <NODE_NAME>
```

Note that `get pod -o yaml` can reveal environment variables, volume references, and system metadata; do not paste raw output into public channels if the PodSpec holds sensitive info. `kubectl describe node` can also expose internal metadata; share only per policy.

### 15.3. Reading FailedScheduling Messages

An Event might look like:

```text
Warning  FailedScheduling  default-scheduler
0/3 nodes are available:
3 node(s) didn't match Pod's node affinity/selector.
```

This message is an **example**; Node counts and wording vary across clusters. It suggests checking:

- Does `nodeSelector` exist? Are any keys/values misspelled?
- Inside `nodeSelectorTerms`, did you intend OR yet accidentally put expressions in one ANDed term?
- Does `NotIn` allow Nodes missing the key when you did not intend that?
- Were Node labels modified after maintenance or autoscaling?
- Did you confuse namespace, Node name, `metadata.name` field, or label?

Another example message:

```text
0/3 nodes are available:
1 Insufficient cpu,
1 node(s) had untolerated taint,
1 node(s) didn't match Pod's node affinity/selector.
```

Here there are **multiple distinct Filter causes**. Changing a label on one Node will not resolve insufficient CPU on another Node or an untolerated taint.

### 15.4. Distinguishing FailedScheduling From Post-Binding States

| Pod State | Initial Diagnostic Layer |
|---|---|
| `Pending`, `spec.nodeName` empty, `FailedScheduling` | Scheduler and placement constraints |
| `Pending` yet already has `spec.nodeName` | Image, volume, kubelet/runtime, and startup |
| `ImagePullBackOff` | Registry/`imagePullSecret`/network to registry |
| `CreateContainerConfigError` | PodSpec, ConfigMap/Secret/key, container creation config |
| `CrashLoopBackOff` | Process crash, probe, config, and restarts; not Node Filter |
| `Running`, `READY 0/1` | Readiness, app/network; scheduler already completed binding |
| `Terminating` | Lifecycle, deletion, finalizers, Node/volume; not Node affinity evicting the Pod |

**Node affinity only explains which Nodes are considered during scheduling**, not every reason a Pod fails to become Ready.

### 15.5. Common Cause Reference Table

| Symptom | Common Trap | Right Action |
|---|---|---|
| `Required-blue` Pending even though `green` is free | `green` is outside the allowed set | Relax the hard rule only if `green` is genuinely safe |
| `Preferred-blue` runs on `green` | Preference is not a placement guarantee | Check Filter/Score and capacity; not an API bug |
| Preferred weight 100 yet `blue` Node not picked | Other scoring plugins or `blue` ineligible | Read Events/Node conditions and understand scheduler profile |
| Required OR matches no Nodes | Multiple expressions mistakenly placed in one term | Check AND inside terms, OR across terms |
| `NotIn` matches Nodes missing the label | `NotIn` semantics allow absent keys | Add `Exists` or use an `In` allowlist |
| Old Pod keeps running despite Node label change | `IgnoredDuringExecution` | Do not delete Pods merely for label drift; inspect next rollout |
| New Pods go Pending after label change | Scheduler evaluates current labels | Restore/fix labels or policy via approved process |
| Node has matching label yet Pod is Pending | Taints, CPU/memory, PVCs, topology, quota/placement | Read full Events |
| PVC exists only in another zone | Storage topology conflicts with required zone | Review PV node affinity/StorageClass and data migration plan |
| Image supports `amd64` only, Pod runs on `arm64` | Missing hard arch condition or multi-arch image | Use a compatible image and select the right architecture |
| Scale-up yields no new Pods | Node pool/autoscaler does not supply required label | Check Node pool templates and capacity |
| Rollout Pending while old Pods stay Ready | New Pod template, Node labels, or capacity changed | Compare revisions, Events, `maxSurge`, and labels |
| Pool name matches, wrong hardware underneath | Untrusted or out-of-sync labels | Build labeling workflow from authoritative inventory |

### 15.6. Avoid Reckless Production Changes Without Evidence

High-risk actions to avoid:

- Deleting required affinity "just to let the Pod run anywhere."
- Manually attaching fake labels to production Nodes to appease the scheduler.
- Hardcoding `nodeName` to force a Pod onto a specific host.
- Removing taints/cordons from maintenance Nodes without authorization.
- Scaling the cluster heavily without checking Node pool limits, StorageClass, and cost.
- Force-deleting StatefulSet Pods/PVCs to retry scheduling.

These actions can violate data policies or cause data loss/downtime. Fix root causes and deploy through reviewed GitOps/CI/CD pipelines.

## 16. Safe Placement Runbook for Production Deployments

When updating node affinity on a running Deployment, separate **policy design**, **preview**, **rollout**, **verification**, and **recovery**.

### 16.1. Before Editing the Pod Template

1. **Verify target:** context, namespace, workload, owner, dev/staging/prod environment, and change approval workflow.
2. **Determine true constraints:** which requirements are mandatory vs. cost/latency optimizations?
3. **Inventory Nodes:** labels, taints, taint effects, Ready/cordoned state, allocatable capacity, and current requests.
4. **Check other constraints:** CPU/memory, volumes/PVCs, topology spread, anti-affinity, scheduler profile, and node pools.
5. **Check failover headroom:** if a Node or zone fails, do enough eligible Nodes remain for minimum replicas and rollout surge?
6. **Verify image compatibility:** CPU/OS architecture, drivers, binaries, and target pool security posture.
7. **Plan recovery:** keep previous Pod template revision, rollback method, and note rollback limits if Node labels also changed.

### 16.2. Example Deployment Pod Template

The snippet below applies to a Linux application container able to run in both pools, preferring `blue`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: staging
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: lab.example.com/pool
                    operator: In
                    values: ["blue", "green"]
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 80
              preference:
                matchExpressions:
                  - key: lab.example.com/pool
                    operator: In
                    values: ["blue"]
      containers:
        - name: api
          image: example.invalid/orders-api:2.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
```

**Illustrative manifest, not usable as-is:** the placeholder image does not exist and `/ready` only works if the app implements it. Labels like `lab.example.com/pool` must be standardized by Node administrators; do not copy lab labels into production without verification.

`maxUnavailable: 0` and `maxSurge: 1` require spare capacity to create a new Pod before terminating an old one. If `blue`/`green` Nodes are full or new Pods fail readiness, the rollout still blocks; **`maxUnavailable=0` does not create new Nodes**.

### 16.3. Review and Rollout

Syntax example—**do not run directly on a real cluster without approval**:

```bash
# Inspect current state first
kubectl --context <APPROVED_CONTEXT> -n staging \
  get deployment orders-api -o wide

kubectl --context <APPROVED_CONTEXT> \
  get nodes -L lab.example.com/pool

# Validate reviewed manifest
kubectl --context <APPROVED_CONTEXT> -n staging \
  apply --dry-run=server -f orders-api.yaml -o name

kubectl --context <APPROVED_CONTEXT> -n staging \
  diff -f orders-api.yaml

# Only after change approval and Go criteria
kubectl --context <APPROVED_CONTEXT> -n staging \
  apply -f orders-api.yaml

kubectl --context <APPROVED_CONTEXT> -n staging \
  rollout status deployment/orders-api --timeout=300s
```

Server-side dry-run checks schema/admission, yet **does not guarantee the scheduler will find eligible Nodes at runtime**. After applying, still inspect Pending Pods, Events, replica readiness, and functional correctness.

### 16.4. Go/No-Go Criteria

| Check | Go When | No-Go When |
|---|---|---|
| Node labels | Applied from trusted management source, matching pool | Unstandardized labels or drift across clusters |
| Hard affinity | Sufficient Nodes/capacity under normal and planned failure states | Only one eligible Node with no redundancy |
| Soft affinity | Fallback Nodes meet security/capability rules | Preference accidentally used for mandatory compliance |
| Volume topology | PV/CSI supports target pool/zone | Pod and PV restricted to conflicting zones |
| Taint/toleration | Pod holds approved toleration when needed | Nodes have untolerated taints |
| Rollout | Capacity available for surge, stable readiness | New Pods Pending or missing image/credentials |
| Recovery | Prior template plus Node label/capacity plan ready | Relying solely on `rollout undo` when labels drifted outside Git |

### 16.5. Rollback and Recovery

`kubectl rollout undo deployment/orders-api` can restore a previous **Pod template revision** when an appropriate revision exists. However, it does not automatically restore:

- Node labels removed or changed outside the Pod template.
- Taints, cordons, topology/StorageClass, Node pools, or cloud permissions that changed.
- Reduced or reallocated Node capacity.

Therefore, rollback must include **restoring infrastructure/Node label state**, not just Deployment YAML. If the older Pod template no longer has eligible Nodes, rolling back the template can still produce Pending Pods.

### 16.6. Post-Change Monitoring

Do not check only `Deployment Ready=3/3`; also monitor:

- Pod distribution by `spec.nodeName` and Node pool labels.
- `Pending/Unschedulable` duration for new Pods.
- `FailedScheduling` counts broken down by cause.
- Rollout duration and Ready/Available Pod counts.
- Application SLOs: latency, throughput, error rate.
- Resource pressure, CPU throttling, memory/OOM, disk, and network.
- In multi-zone setups: replica distribution across zones and behavior during zone loss.

A Pod running on a `blue` Node can still be slow due to database bottlenecks; proper placement only solves the portion addressed by the scheduling policy.

## 17. Integrated Scenario: Deployment Pipeline Stuck Pending

A team deploys `payment-worker` onto a cluster with three Node pools:

```text
pool blue:  2 nodes, dedicated hardware
pool green: 4 nodes, general-purpose
pool batch: 5 nodes, lower cost
```

Previously, the worker used:

```yaml
nodeSelector:
  lab.example.com/pool: blue
```

After a change, the pipeline configures node affinity:

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["blue"]
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        preference:
          matchExpressions:
            - key: lab.example.com/pool
              operator: In
              values: ["green"]
```

The engineer assumed `green` would act as a fallback, yet new Pods stay Pending when `blue` fills up.

### 17.1. Analyzing What Went Wrong

**Required-blue** eliminates `green` and `batch` from the candidate set. **Preferred-green** only scores Nodes left after Filter; because no `green` Nodes remain in the candidate set, the preference provides no fallback.

If the worker binary **genuinely requires dedicated hardware**, keeping required-blue is right; add `blue` capacity, justify request reductions, or refactor the architecture **without relaxing onto `green`**.

If the worker **can run safely on `green`** and only prefers `blue` for performance, update to:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue", "green"]
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 100
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
```

However, **modify the YAML only after confirming `green` truly meets hardware, security, and data requirements**. If `green` is unsuitable, relaxing the rule turns a scheduling error into a business or security incident.

### 17.2. What If It Is Still Pending After Fixing the YAML?

Check:

1. Did the new Deployment Pod template actually roll out?
2. Are `green` Nodes currently labeled properly and `Ready`?
3. Do `green` Nodes carry an untolerated `NoSchedule` taint?
4. Do worker CPU/memory requests exceed capacity?
5. Is a PV mountable only on `blue` Nodes or another zone?
6. Are other required Pod affinity or topology spread constraints limiting placement?
7. Does a scheduler profile add `addedAffinity`?
8. Does the worker image support the OS/arch of `green`?

A `Pending` Pod can have **multiple causes**, and fixing one constraint can uncover the next.

### 17.3. Lessons Learned

- Required is a **feasibility/compliance contract**; relax it only after verifying safety.
- Preferred is an **optimization strategy**; it creates no fallback when hard filters exclude Nodes.
- Rollouts and scale-ups require **real capacity** on permitted Nodes.
- **Node label policies** must be stored and governed as part of infrastructure, not just Pod templates.

## 18. Self-Check Exercises

### 18.1. Foundational Questions

1. Whose labels does Node affinity inspect: Node or Pod?
2. Why is `requiredDuringSchedulingIgnoredDuringExecution` a hard constraint?
3. Why is `preferredDuringSchedulingIgnoredDuringExecution` not a placement guarantee?
4. In `nodeSelectorTerms`, are multiple terms ORed or ANDed?
5. How are `matchExpressions` combined **within a single term**?
6. When both `nodeSelector` and required node affinity are declared, which must the Node satisfy?
7. With `NotIn`, how are Nodes missing the key handled? When should you add `Exists`?
8. What value format do `Gt` and `Lt` expect? Do they measure real CPU/memory?
9. Does `weight: 100` mean the scheduler always chooses a matching Node?
10. When a Node label changes after a Pod starts running, is the Pod automatically evicted solely because affinity no longer matches?
11. How do a `NoSchedule` taint and required affinity act independently?
12. Can a PVC in another zone render an affinity-matching Node unusable?
13. Why does HPA increasing replicas not guarantee new Pods get scheduled?
14. When a Pod is `Running` with `READY 0/1`, should you immediately blame Node affinity?
15. Why can using `nodeName` to "fix" an affinity Pending error be dangerous?

### 18.2. OR/AND Logic Exercise

Given required:

```yaml
nodeSelectorTerms:
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["blue"]
      - key: lab.example.com/disk
        operator: In
        values: ["ssd"]
  - matchExpressions:
      - key: lab.example.com/pool
        operator: In
        values: ["green"]
```

Determine which Nodes pass Filter:

| Node | pool | disk | Eligible? |
|---|---|---|---|
| A | blue | ssd | ? |
| B | blue | hdd | ? |
| C | green | hdd | ? |
| D | green | ssd | ? |
| E | legacy | ssd | ? |
| F | Missing pool | ssd | ? |

**Suggested Answer:** A, C, and D are eligible because they satisfy `(blue AND ssd) OR green`. B lacks SSD; E/F are not in permitted pools.

### 18.3. Preference Score Exercise

Given:

```yaml
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 70
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
  - weight: 30
    preference:
      matchExpressions:
        - key: lab.example.com/disk
          operator: In
          values: ["ssd"]
```

Compute raw affinity points for four Nodes: `blue+ssd`, `blue+hdd`, `green+ssd`, `green+hdd`. Can you definitively predict which Node gets selected? Why or why not?

**Suggested Answer:** Raw scores of 100, 70, 30, 0; you **cannot** predict the final scheduling decision with certainty because other Filters and scoring plugins still apply.

### 18.4. NotIn Exercise

Required Pod:

```yaml
- key: lab.example.com/pool
  operator: NotIn
  values: ["legacy"]
```

There is a Node with no `pool` label. Can the Pod be assigned to that Node? Add an expression **requiring the key to exist** and not equal `legacy`. If the organization accepts only `blue`/`green`, why is `In ["blue","green"]` clearer?

### 18.5. Post-Scheduling Label Change Exercise

A `required-blue` Pod is already running on Node N. The operator removes `pool=blue` from N:

1. Does the old Pod automatically move to another Node?
2. Can a new Pod with the same `required-blue` be bound to N right after the change?
3. If the Deployment scales up, what can happen to new replicas?
4. Is adding a `NoExecute` taint to N the same mechanism as `IgnoredDuringExecution`?

### 18.6. Choosing Hard vs. Soft Exercise

Choose `nodeSelector`, required affinity, preferred affinity, or an appropriate complementary mechanism:

- Binary has only an `arm64` image; cluster mixes `amd64`/`arm64`.
- Workload runs on all Linux Nodes yet prefers SSDs.
- Job must be placed only on Nodes approved for sensitive data processing.
- API needs three replicas spread across multiple zones for higher availability.
- Dedicated Node carries a `NoSchedule` taint; only GPU workloads should enter.
- Database PVC can attach only within a specific topology.

Explain why using only preferred affinity can be wrong for some of these requirements.

### 18.7. YAML Fix Exercise

A team wants to allow pool `blue` **or** `green`, preferring `blue`. Current manifest:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["blue"]
preferredDuringSchedulingIgnoredDuringExecution:
  - weight: 100
    preference:
      matchExpressions:
        - key: lab.example.com/pool
          operator: In
          values: ["green"]
```

Fix it so the requirement works as intended, and explain what **hard** and **soft** mean after your fix.

### 18.8. Troubleshooting Exercise

A Pod shows Events:

```text
0/4 nodes are available:
1 node(s) didn't match Pod's node affinity/selector,
2 Insufficient memory,
1 node(s) had untolerated taint.
```

List the three root-cause groups and read-only commands to investigate. Should you delete required affinity immediately? If you raise the memory limit on the Pod while keeping requests unchanged, is the scheduler guaranteed to find a Node?

### 18.9. Hands-On Lab Review

On your dedicated kind cluster:

1. List `pool`/`disk` labels on the Nodes.
2. Inspect `spec.nodeName` of `affinity-required`.
3. Read `FailedScheduling` Events on `affinity-unmatched`.
4. Explain why `affinity-prefer-absent` can still run.
5. Remove the `blue` label on the lab worker after old Pods are running; verify the old Pod stays alive.
6. Create a new `required-blue` Pod after removing the label; observe Pending.
7. Restore the `blue` label and watch the scheduler bind the new Pod.
8. Clean up Pod files, Namespace, Node labels, and cluster within your owned scope.

### 18.10. Production Scenario Exercise

A Deployment runs exclusively on pool `blue`. Infrastructure plans to retire all `blue` Nodes and replace them with `green`. Design the migration plan:

- When must workload **compatibility** with `green` be proven?
- Should required affinity shift from `blue` to `blue`/`green` first before changing Nodes?
- How much capacity is available for Pod surge/replacement?
- Do any taints, PVC/zone rules, OS/arch differences, or policies block it?
- Is there an observation window while new Pods run on `green` before deleting `blue`?
- If the Deployment rolls back, how must Node labels and the `blue` pool be restored?

**Exercise Goal:** Do not jump to a single apply command; build a **phased change sequence with checkpoints and evidence**.

## 19. Quick Summary of Principles

| When You Need | Use | Key Point to Remember |
|---|---|---|
| Exact mandatory key–value match | `nodeSelector` | ANDs all key–value pairs |
| Mandatory set/negation/existence logic | `requiredDuringSchedulingIgnoredDuringExecution` | OR across terms, AND within a term |
| Node preference with fallback allowed | `preferredDuringSchedulingIgnoredDuringExecution` | Weight 1–100, does not guarantee target Node |
| Mandatory and preferred simultaneously | Both required and preferred | Filter first, Score second |
| Multiple simultaneous hard constraints | Combine `nodeSelector`, affinity, taints, resources, PVC, topology | Eligible Node intersection can be empty |
| Label changes after Pod starts | Understand `IgnoredDuringExecution` | Old Pods don't move automatically; new Pods use live labels |
| Spread replicas for higher HA | Appropriate topology spread / anti-affinity | Node affinity does not automatically spread replicas |
| Placement security requirements | Trusted labels + RBAC/admission + other security layers | Labels are neither a sandbox nor authentication |

## 20. Summary

**Node affinity** allows a Pod to express Node placement rules based on **labels and a limited set of supported fields**. With `requiredDuringSchedulingIgnoredDuringExecution`, the rule is **mandatory at scheduling time**: non-matching Nodes are eliminated and Pods remain `Pending` if none qualify. With `preferredDuringSchedulingIgnoredDuringExecution`, the rule is a **preference**: the scheduler awards points to matching Nodes yet can still pick another Node when appropriate.

Remember when reading YAML: **OR across `nodeSelectorTerms`, AND within each term**, and preferred weights only influence post-Filter scoring. `nodeSelector`, taints/tolerations, CPU/memory requests, storage topology, Pod affinity/topology spread, and scheduler profiles all combine into a larger constraint set—meaning a matching label alone never guarantees a Pod will run.

The **`IgnoredDuringExecution`** suffix emphasizes that Node affinity does not automatically evict or relocate a running Pod when Node labels change. **New** Pods created during rollouts, scale-ups, or recovery must pass through the scheduler against current labels, which explains why "old Pods stay Running while new Pods go Pending."

When using Node affinity in production, **separate hard requirements from soft preferences**, maintain trusted Node label sources, verify capacity and storage/network constraints, confirm cluster context before any mutation, inspect Events/rollouts, and prepare rollback plans that include Node pool configuration. This enables deploying and troubleshooting Kubernetes safely according to **desired-state principles** and concrete evidence.
