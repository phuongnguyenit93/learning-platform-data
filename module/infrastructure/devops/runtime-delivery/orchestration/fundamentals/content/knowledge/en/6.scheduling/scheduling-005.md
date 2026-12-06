# Spreading or Co-locating Workloads Using Affinity and Anti-Affinity

## Why Control Workload Placement?

The Kubernetes scheduler usually chooses a suitable node for a Pod on its own based on resources, constraints, and node scores. However, some workloads need to run on node groups with specific hardware or traits; some applications need to be co-located to reduce communication latency; and replicas of critical services need to be spread out to avoid depending on a single node or failure zone.

Kubernetes provides **affinity** and **anti-affinity** mechanisms to express these placement relationships. Affinity expresses a preference or requirement to place a Pod on nodes with matching attributes, or near other Pods meeting specific criteria. Anti-affinity expresses a preference or requirement to avoid certain nodes or topology domains containing selected Pods.

In the container orchestration module, these mechanisms complement regular scheduling: the scheduler still checks CPU, memory, taints, volumes, and other conditions; affinity merely adds rules about where the workload is allowed or preferred to be placed. A Pod can have a valid manifest and still remain `Pending` if placement constraints cannot be satisfied in the current cluster.

## Distinguishing the Three Relationship Types

Kubernetes has three main affinity groups in the Pod spec:

| Mechanism | Matched target | Purpose |
|---|---|---|
| `nodeAffinity` | Labels on nodes | Select nodes by traits such as hardware type, node pool, zone, or operational group |
| `podAffinity` | Labels of existing Pods in a topology domain | Place the new Pod in the same domain as selected Pods, e.g., same zone |
| `podAntiAffinity` | Labels of existing Pods in a topology domain | Avoid placing the new Pod in the same domain as selected Pods, e.g., avoid same hostname or zone |

`nodeAffinity` answers "what kind of node should the Pod run on?". `podAffinity` and `podAntiAffinity` answer "which group of Pods should this Pod stay close to or away from, evaluated across which topology domain?".

## Mandatory Conditions and Soft Preferences

Each affinity type can be declared in two ways:

- **Required** (`requiredDuringSchedulingIgnoredDuringExecution`): mandatory condition when the scheduler selects a node. If no node satisfies the condition, the Pod is not scheduled and typically stays `Pending`.
- **Preferred** (`preferredDuringSchedulingIgnoredDuringExecution`): preference condition. The scheduler adds points to nodes meeting the rule, but can still choose a non-matching node if other nodes rank higher in total score or no better option exists.

For preferred rules, the `weight` field takes a value from 1 to 100 to indicate the rule's relative priority. This score is combined with other scheduler scoring criteria; it is not a probability and does not guarantee the workload always lands in the preferred location.

The `IgnoredDuringExecution` name highlights an important point: these conditions are evaluated during scheduling. If node labels or Pod labels change after a Pod is assigned to a node, Kubernetes does not automatically move the running Pod simply because the original affinity condition no longer holds. Changing placement requires another orchestration action, such as creating new Pods through a rollout or controlled workload updates.

## Selecting Nodes with Node Affinity

Node affinity uses labels attached to nodes. Labels can describe machine type, geographic region, CPU architecture, GPU, disk type, or a node group reserved for a workload. The infrastructure team is responsible for applying and maintaining accurate labels.

For example, a node is labeled with its node pool and zone:

```bash
kubectl label node worker-a node-pool=general
kubectl label node worker-a topology.kubernetes.io/zone=zone-a
```

A Pod can require running on nodes in the `general` pool while preferring `zone-a`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: node-pool
                operator: In
                values:
                  - general
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 70
          preference:
            matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
  containers:
    - name: worker
      image: registry.example.com/report-worker:1.3.0
```

In this example, nodes without `node-pool=general` are filtered out from the eligible node set. Among qualifying nodes, the scheduler favors nodes labeled `zone-a`, though it can pick another zone if overall scoring favors that choice.

### Common Label Operators

Within `matchExpressions`, node affinity supports operators such as:

| Operator | Meaning |
|---|---|
| `In` | Label value must be in the `values` list |
| `NotIn` | Label value must not be in the `values` list |
| `Exists` | Label must exist; `values` is not needed |
| `DoesNotExist` | Label must not exist; `values` is not needed |
| `Gt` | Numeric label value must be greater than the comparison value |
| `Lt` | Numeric label value must be less than the comparison value |

Within a single `NodeSelectorTerm`, expressions are combined using AND logic: the node must satisfy all expressions in that term. Multiple `nodeSelectorTerms` are combined using OR logic: the node only needs to satisfy at least one term. This rule makes it easy to express multiple alternative node groups.

For example, you can allow a workload to run on nodes in either the `general` pool or the `compute` pool:

```yaml
requiredDuringSchedulingIgnoredDuringExecution:
  nodeSelectorTerms:
    - matchExpressions:
        - key: node-pool
          operator: In
          values: [general]
    - matchExpressions:
        - key: node-pool
          operator: In
          values: [compute]
```

`nodeSelector` is a simpler alternative when you only need exact matching against a set of key-value labels. Both `nodeSelector` and `nodeAffinity` can be used together; in that case, the node must satisfy both. Node affinity fits when you need operators, multiple alternatives, or flexible preferred rules.

## Co-locating Pods with Pod Affinity

Pod affinity selects placement based on existing Pods carrying matching labels. The `labelSelector` field identifies target Pods; `topologyKey` points to the node label used to divide the cluster into topology domains. With `topology.kubernetes.io/zone`, matching Pods are considered co-located when they are in the same zone. With `kubernetes.io/hostname`, they are considered co-located when they are on the same node.

For example, a cache-processing workload needs to be placed in the same zone as cache Pods to reduce access latency:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cache-client
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cache-client
  template:
    metadata:
      labels:
        app: cache-client
    spec:
      affinity:
        podAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: cache
              topologyKey: topology.kubernetes.io/zone
      containers:
        - name: client
          image: registry.example.com/cache-client:2.1.0
```

The scheduler can only place new Pods into a zone containing Pods labeled `app=cache` that match the selector. If no target Pods exist in current topology domains, or no node in that domain satisfies all other conditions, the Pod may fail to schedule.

Pod affinity is often useful when workloads exchange data over the network and sharing a zone reduces latency or data transfer costs. However, placing too many components on the same node or in the same zone can increase resource contention and create a single point of failure. Pick a topology matching the real goal: same node, same rack, same zone, or same region.

By default, Pod affinity selectors evaluate Pods in the same namespace as the Pod being scheduled. Scope can be expanded using `namespaces` or `namespaceSelector` when matching Pods in other namespaces is needed; when doing so, carefully verify scope and namespace label governance to avoid unintended workload coupling.

## Avoiding Co-location with Pod Anti-Affinity

Pod anti-affinity uses selectors and `topologyKey` similarly to Pod affinity, but designates areas to avoid. This mechanism is commonly used to spread service replicas across multiple nodes or zones, reducing the risk that a single failure disrupts all replicas.

The following example requires Pods of the `api` Deployment not to share the same hostname:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: api
              topologyKey: kubernetes.io/hostname
      containers:
        - name: api
          image: registry.example.com/api:3.2.0
          ports:
            - name: http
              containerPort: 8080
```

With this mandatory rule, each node can accept at most one Pod matching selector `app=api` within the corresponding hostname domain. If the cluster only has two eligible nodes while the Deployment asks for three replicas, the remaining replica will stay unscheduled. This is the correct behavior for the declared requirement: the scheduler must not break a hard constraint just to reach the replica count.

If you prefer spreading while still utilizing nodes when cluster capacity is tight, use preferred anti-affinity:

```yaml
podAntiAffinity:
  preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 100
      podAffinityTerm:
        labelSelector:
          matchLabels:
            app: api
        topologyKey: kubernetes.io/hostname
```

The scheduler will prefer nodes without `app=api` Pods, but can still place additional replicas on nodes already running matching Pods if needed to balance against other scheduling constraints. This is often a more flexible choice when cluster size fluctuates or multiple workloads compete for resources.

## Understanding topologyKey Properly

`topologyKey` is the node label name defining the boundary of a topology domain. Nodes sharing the same value for that label belong to the same domain for Pod affinity or anti-affinity matching.

| topologyKey | Relationship scope | Typical scenario |
|---|---|---|
| `kubernetes.io/hostname` | One node | Avoid placing two replicas on the same machine or prefer same node |
| `topology.kubernetes.io/zone` | One zone | Spread or co-locate workloads within the same availability zone |
| `topology.kubernetes.io/region` | One region | Control placement across broad geographic regions |
| Organization-defined rack label | One rack | Limit impact when a rack or power supply fails |

Nodes must carry the corresponding topology labels, and values must accurately reflect infrastructure. If labels are missing or inconsistent, the scheduler may not evaluate topology domains as expected. Operations teams should standardize node labels, update them when adding nodes, and verify them in infrastructure management processes.

## Combining Node Affinity with Pod Affinity and Anti-Affinity

A Pod can use multiple affinity types at once. For instance, a service may require running on nodes in the `compute` pool, prefer the same zone as a cache, and avoid sharing a hostname with its own replicas. All required conditions must be simultaneously satisfiable; preferred rules only influence priority scores.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: node-pool
                    operator: In
                    values: [compute]
        podAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 60
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: pricing-cache
                topologyKey: topology.kubernetes.io/zone
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: checkout
                topologyKey: kubernetes.io/hostname
      containers:
        - name: checkout
          image: registry.example.com/checkout:1.6.0
```

In this example, node pool `compute` is mandatory. The scheduler prefers zones containing `pricing-cache` and hostnames without `checkout` Pods, though these two preferences might not both be maximally met if cluster resources or topology are constrained. In that case, the scheduler picks placement based on total score and remaining constraints.

Do not add too many required conditions simply to express every operational preference. A workload constrained by many hard rules can become unschedulable during node loss, zone maintenance, or when the cluster scales with mismatched labels. Clearly separate mandatory functional requirements from performance optimization goals.

## When to Use Topology Spread Constraints?

Pod anti-affinity works well when expressing avoidance against a group of Pods within a topology domain. However, if the goal is relatively even distribution of replicas across nodes or zones, `topologySpreadConstraints` usually expresses that intent more directly.

The following example requires balancing `web` Pods across zones:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 6
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: web
      containers:
        - name: web
          image: registry.example.com/web:4.0.0
```

`maxSkew: 1` limits the allowed difference in Pod counts across eligible topology domains as calculated by the scheduler. `DoNotSchedule` turns this limit into a hard constraint; if the allowed skew cannot be maintained, new Pods will not be scheduled. Choosing `ScheduleAnyway` lets the scheduler continue placing Pods and simply prefer domains that reduce skew.

Topology spread constraints and pod anti-affinity have related goals but different expressions. Anti-affinity essentially says "do not place in the same domain as Pods with this label"; topology spread says "keep Pod counts relatively balanced across domains". When distributing many replicas across multiple zones or nodes, topology spread is usually easier to control. Both mechanisms can be combined, provided you check that they do not create conflicting hard constraints.

## Distinguishing Affinity from Taints and Tolerations

Affinity and anti-affinity are placement rules based on node or Pod labels. Taints and tolerations answer a different question: does a node repel Pods by default, and is a Pod permitted to run on that tainted node?

For example, GPU nodes can be tainted to keep regular workloads away:

```bash
kubectl taint nodes gpu-a dedicated=gpu:NoSchedule
```

Pods needing GPUs must carry a matching toleration to be permitted onto that node. However, a toleration only lets the Pod tolerate the taint; it does not automatically attract the Pod to GPU nodes. If you want a Pod to run only on GPU nodes, combine the toleration with node affinity or nodeSelector using appropriate labels.

| Mechanism | Role |
|---|---|
| Node affinity | Select or prefer nodes with matching labels |
| Pod affinity | Select or prefer topology domains containing matching Pods |
| Pod anti-affinity | Avoid or prefer avoiding topology domains containing matching Pods |
| Taint | Mark a node to repel Pods without a toleration |
| Toleration | Allow a Pod to be scheduled onto nodes carrying the matching taint; does not guarantee the Pod will be placed on that node |

Properly combining these mechanisms separates placement requirements, workload eligibility, and spreading goals.

## Monitoring and Diagnosing Unscheduled Pods

When a Pod is `Pending`, check events before modifying affinity rules. The following commands help inspect nodes, labels, and why the scheduler rejected placements:

```bash
# View Pods and whether nodes have been assigned
kubectl get pods -n production -o wide

# View Pod events and scheduling messages
kubectl describe pod checkout-7c8f5d9b6d-abcde -n production

# View node labels to verify nodeAffinity and topologyKey
kubectl get nodes --show-labels

# Inspect specific topology labels
kubectl get nodes -L node-pool,kubernetes.io/hostname,topology.kubernetes.io/zone

# View existing Pods and labels used in affinity
kubectl get pods -A --show-labels
```

Messages like `0/5 nodes are available` can list multiple reasons: nodes failing node affinity, unmet Pod affinity/anti-affinity, insufficient CPU/memory, tainted nodes, incompatible volumes, or unready nodes. A single Pod can fail multiple conditions simultaneously; read all events and verify each constraint group.

An inspection workflow can follow this order:

1. Confirm whether the Pod is Pending because the scheduler has not assigned a node yet or due to other preparation steps.
2. Check the workload's label selectors against actual labels on target nodes/Pods.
3. Verify `topologyKey` exists on nodes and partitions topology domains as expected.
4. Evaluate whether required conditions can be satisfied simultaneously alongside requests, taints, volumes, and other limits.
5. Check whether preferred rules are creating unrealistic expectations rather than serving as soft preferences.
6. If needed, relax conditions or add nodes/labels through controlled infrastructure changes; then observe scheduling events again.

## Design Limitations and Considerations

- **Required affinity can make workloads unschedulable:** if the number of nodes or topology domains is fewer than the replicas needing separation, some Pods will stay Pending. Account for node loss or maintenance scenarios.
- **Preferred is not a guarantee:** the scheduler can pick placements that do not match a preference if total scores or other constraints lead to that choice.
- **Labels are part of the operational contract:** node labels and Pod labels must be consistent, follow change processes, and never be applied arbitrarily.
- **Affinity does not move running Pods:** the `IgnoredDuringExecution` suffix means label changes after scheduling do not cause the kubelet to relocate Pods automatically.
- **Pod affinity can increase scheduling overhead:** matching Pods and topologies requires evaluating additional cluster state, especially with many Pods and complex inter-Pod rules.
- **Avoid creating single points of failure:** co-locating dependent components on the same node can lower latency, but also means one node failure impacts multiple components at once.
- **Do not use affinity as a security substitute:** affinity does not control API permissions, network access, file permissions, or Secret reads. Use RBAC, NetworkPolicy, and proper security controls.
- **Check interaction with autoscaling:** if Pods are Pending due to required affinity without a matching node pool or an autoscaler able to scale that node group, increasing replicas will not resolve the issue.

## Choosing Rules by Workload Goal

When designing placement for a workload, first identify what is mandatory: hardware, data region, node pool, or fault boundaries. Use node affinity to select nodes by infrastructure traits; use pod affinity when there is a clear reason to place workloads in the same domain as a group of Pods; use pod anti-affinity when avoiding replica concentration; and use topology spread constraints when the goal is relatively even distribution.

For services needing high availability, preferred pod anti-affinity by hostname or topology spread by zone typically preserves flexibility as the cluster changes. Use required anti-affinity only when separation is a strict requirement and the cluster has enough nodes/topology to satisfy it even in degraded scenarios. For latency-sensitive applications, pod affinity can keep components close, while weighing the impact of shared resources and shared infrastructure failure.

Affinity and anti-affinity help the scheduler understand the placement relationships an application needs. When combined with requests/limits, taints/tolerations, topology spread, volume topology, and autoscaling, operators can control workload distribution deliberately while keeping the cluster schedulable and resilient.
