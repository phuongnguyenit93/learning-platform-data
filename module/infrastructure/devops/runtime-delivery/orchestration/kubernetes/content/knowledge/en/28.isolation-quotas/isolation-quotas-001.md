# Choosing Isolation via Namespaces, Node Pools, or Dedicated Clusters

## 1. The Problem: Multiple Teams Sharing Kubernetes—Where Should You Separate?

A Kubernetes platform is running three workload groups:

- **The internal website team** needs a cost-effective, low-risk dev/test environment and frequently creates Deployments, Jobs, and Services.
- **The payments service** has strict stability requirements, must avoid CPU/memory contention, and needs strict control over who can deploy to the resources running the application.
- **External customers or independently managed workloads** require auditing, data boundaries, independent change management, and blast-radius reduction if a tenant is compromised.

If you use **one namespace for everything**, access permissions, quotas, and network policies become difficult to manage. If you use **a dedicated node pool per tenant**, costs increase while tenants still share the API server, CRDs, admission webhooks, and several cluster-level components. If you use **a dedicated cluster per workload**, operations become complex and you risk idle resource capacity.

The right question is not “is a namespace or a cluster better?” but rather:

> **What types of risk do you need to isolate against, between which principals, with what acceptable blast radius, and under what operational budget?**

This lesson belongs to the **Isolation and Quotas** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The content connects Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, and safe operations under the desired-state model.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **logical isolation** using namespaces, **compute placement isolation** using node pools, and **control-plane isolation** using dedicated clusters.
2. Identify which layer actually constrains **RBAC, networking, CPU/memory, data, kernel, API server, and blast radius**.
3. Explain why a namespace is **not an absolute security boundary** and a node pool **does not by itself prove hard multi-tenancy**.
4. Design a namespace policy set comprising RoleBindings, ServiceAccounts, ResourceQuotas, LimitRanges, Pod Security Admission, and NetworkPolicies where appropriate.
5. Use `nodeSelector`/`nodeAffinity` combined with taints and tolerations to express placement onto dedicated node pools.
6. Distinguish a **toleration** from a **scheduling guarantee**, and distinguish node labels from a controlled trust boundary.
7. Determine when dedicated clusters are required for compliance, untrusted tenants, control-plane ownership, or blast-radius containment.
8. Estimate trade-offs in cost, upgrades, cloud quotas, observability, incident response, and availability.
9. Practice read-only discovery of the current state and create a lab namespace with ResourceQuota/LimitRange, including safe admission testing.
10. Produce an architecture decision record, a phased rollout plan, and a runbook for when workloads hit Pending/Forbidden/QuotaExceeded.

> **Safety:** Only run labs on an approved dev/lab cluster; do not modify labels/taints on real nodes, do not create/delete cloud node pools or clusters, and do not modify ClusterRoleBindings or cluster-level admission policies. Node affinity manifests are **analytical examples or server dry-runs**, not for applying to production. Lab namespaces may only be deleted after verifying ownership and confirming no one else's resources reside in them.

## 2. Defining “Isolation” Before Choosing a Tool

### 2.1. Isolation Has Many Layers, Not a Single On/Off Switch

| Dimension | Questions to Answer |
| --- | --- |
| **Identity and API permissions** | Can tenant A `get/list/update` B's resources? Can it create a Pod using a privileged ServiceAccount? |
| **Networking** | Can A's Pod open connections to B, DNS, databases, metadata services, or the API server? |
| **Compute capacity** | Can A consume B's CPU/memory, leave B `Pending`, or trigger `DiskPressure`? |
| **Kernel and node** | Do Pods from A and B share the Linux kernel, kubelet, runtime, devices, or filesystem? |
| **Storage and data** | Do PVCs, Secrets, keys, snapshots, buckets, and backups share the same cloud IAM permissions? |
| **Control plane** | Can A impact the API server, CRDs, admission webhooks, scheduler, etcd, or upgrades affecting B? |
| **Operations and incidents** | How many tenants are impacted by upgrades, CNI/CSI bugs, the autoscaler, or cluster misconfiguration? |
| **Geography and compliance** | Are data/keys/logs in the right region, jurisdiction, governance system, and audit workflow? |
| **Cost** | Who pays for nodes, control plane fees, monitoring, networking, and reserve capacity? |

A namespace can separate **object names** and most namespaced RBAC, but it does not create a separate kernel. A node pool separates where Pods run, but it still typically resides within the **same cluster, same API server, and shared platform policies**. A dedicated cluster increases control-plane separation, but it does not automatically separate cloud accounts, VPCs, IAM, registries, or monitoring systems.

### 2.2. Three Option Tiers

```mermaid
flowchart TB
    ORG["One organization / multiple workloads"] --> A["Option A: Separate Namespaces"]
    ORG --> B["Option B: Namespace + Dedicated Node Pool"]
    ORG --> C["Option C: Dedicated Cluster"]
    A --> A1["Shared cluster, scheduler, nodes, control plane"]
    B --> B1["Shared control plane; prioritizes separating nodes"]
    C --> C1["Separate Kubernetes control plane and node fleets"]
    A1 --> POLICY["RBAC + Quota + PSA + NetworkPolicy"]
    B1 --> POOL["Taints/tolerations + affinity + policy + capacity"]
    C1 --> CLOUD["Separate IAM, networking, keys, data, and governance if needed"]
```

This is a **spectrum of options**, not three mutually exclusive models. A dedicated node pool model **should still use namespaces**, and a dedicated cluster still needs namespaces, RBAC, quotas, admission, and network policies to operate internally.

### 2.3. Soft Multi-Tenancy vs. Hard Multi-Tenancy

- **Soft multi-tenancy**: multiple teams belonging to one organization or similar trust level, sharing policies and operational processes. Namespaces + quotas + RBAC are usually a reasonable starting point.
- **Hard multi-tenancy**: tenants that may not trust one another or require independent security/compliance boundaries. Namespaces and node pools alone are **usually insufficient** if the threat model includes an attacker compromising a container, affecting a shared kernel/control plane, or another tenant's administrators.
- **Additional node isolation**: dedicated nodes reduce workload co-location and partially reduce node-level risk/blast radius, but do not separate the cluster API.
- **Additional cluster isolation**: reduces control-plane and node sharing; you still need to examine external cloud/IAM/network/KMS/observability systems outside the cluster.

Do not call a namespace or a node pool “absolute isolation.” You must describe **the specific resource types and actors being isolated**.

## 3. Namespace: Organizational and API Object Boundary

### 3.1. What Do Namespaces Do Well?

A namespace holds many namespaced resources such as:

- `Pod`, `Deployment`, `StatefulSet`, `DaemonSet`, `Job`, `CronJob`.
- `Service`, `Ingress`, `NetworkPolicy`.
- `ServiceAccount`, `Role`, `RoleBinding`.
- `Secret`, `ConfigMap`, `PersistentVolumeClaim`.
- `HorizontalPodAutoscaler`, `ResourceQuota`, `LimitRange`.

You can create namespaces `dev-team-a` and `dev-team-b`, then use RoleBindings to grant each team permissions on resources **within their managed namespace**. A ConfigMap named `app-config` can exist in both namespaces without colliding in resource identity.

Example read-only inspection:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespaces --show-labels
kubectl --context=kind-lab-k8s -n dev-team-a get deployments,pods,services
kubectl --context=kind-lab-k8s -n dev-team-b get deployments,pods,services
```

`kind-lab-k8s` is an example context and does not exist by default on the learner's machine. Always verify the actual context and permissions before running commands.

### 3.2. Namespaces Do **Not** Separate Everything

**Cluster-scoped** resources such as `Node`, `Namespace`, `PersistentVolume`, `StorageClass`, `ClusterRole`, `ClusterRoleBinding`, `CustomResourceDefinition`, and `APIService` do not belong to an application namespace.

Multiple namespaces in a single cluster typically share:

- The API server/control plane and API availability.
- Nodes, if the scheduler is not configured with separate placement.
- CNI/CSI, kube-proxy, or data-plane networking depending on architecture.
- Cluster-level admission webhooks and CRDs.
- Node autoscalers, telemetry pipelines, and infrastructure DNS.
- Cluster-wide change risks, and network/kernel/driver risks when shared.

**A namespace does not create an independent “mini cluster.”** A tenant with permissions to modify a cluster-level webhook or a controller running as `cluster-admin` can still affect multiple namespaces. Conversely, a tenant with only namespace-scoped permissions cannot by default view Secrets in another namespace under properly configured RBAC.

### 3.3. DNS and Services Are Not Automatically Restricted to a Namespace

A Service in another namespace can still be resolved via DNS in the form:

```text
api.team-b.svc.cluster.local
```

Names and namespaces **locate** a Service; they are not a mechanism that blocks connections. If the network path allows it, a Team A Pod can connect to a Team B Service, depending on NetworkPolicy/CNI/firewalls and application-level protections.

**Do not confuse** RBAC restricting `get services` with blocking TCP traffic to a Service ClusterIP. Reading Service metadata and sending traffic to a Service are two different kinds of access.

### 3.4. Namespaces and Data Security

`Secret` objects belong to a namespace, yet risks remain:

- Broad Role/RoleBinding/ClusterRoleBinding grants may allow reading Secrets.
- Anyone with permission to create/patch Pods to mount a Secret or use a privileged SA may create a path to extract data depending on platform constraints.
- External Secrets operators, KMS, cloud IAM, and backups can span beyond namespace scope.
- Centralized logs/metrics/traces may contain data from multiple tenants.

Therefore, namespace isolation is only **one layer**. You need least-privilege RBAC, dedicated ServiceAccounts, Pod Security, admission controls, separate cloud credentials, and auditing.

## 4. Protecting Namespaces with RBAC and Workload Identity

### 4.1. RoleBinding for Namespaces; ClusterRoleBinding Can Span the Whole Cluster

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: reader
    namespace: team-a
roleRef:
  kind: Role
  name: config-reader
  apiGroup: rbac.authorization.k8s.io
```

This sample only grants `get` on ConfigMap `team-a/public-settings` to SA `team-a/reader` if the real resources exist. **Do not apply samples into someone else's namespace**; the lab later uses dedicated manifests.

A `RoleBinding` can reference a shared `ClusterRole` while still scoping permissions **to namespaced resources within the binding's namespace**. A `ClusterRoleBinding` can grant broader permissions according to the ClusterRole's rules. Review bindings to groups such as `system:serviceaccounts` and `system:authenticated`; group-based bindings can unintentionally impact other tenants.

### 4.2. Choosing ServiceAccounts per Application

- Pods that do not specify `serviceAccountName` normally use the namespace's `ServiceAccount/default`.
- Do not grant broad application permissions to `default`, because any Pod using it will inherit those permissions.
- Applications that need the Kubernetes API should use a dedicated SA with Roles/RoleBindings scoped to exact verbs, resources, and names.
- Applications that do not call the API should consider `automountServiceAccountToken: false`.
- Do not store long-lived bearer tokens in images or ConfigMaps; use projected bound tokens and client rotation when needed.

A tenant with `create pods` permissions should have its ability to choose ServiceAccounts/volumes or access privileged workloads controlled. A namespace does not automatically prevent all credential misuse if a tenant is allowed to create arbitrary workloads.

### 4.3. Namespace Permissions Do Not Imply Cluster Permissions

For example:

```text
kubectl get pods -n team-a  # LIST pods scoped to team-a
kubectl get pods -n team-b  # LIST pods scoped to team-b
kubectl get pods -A         # LIST pods cluster-wide
kubectl get nodes           # LIST nodes cluster-scoped
```

A RoleBinding in `team-a` does not automatically allow the other commands. Even RoleBindings in two separate namespaces do not grant permission for a `list pods -A` request. Separate API scopes clearly when writing roles and designing monitoring collectors.

## 5. ResourceQuota and LimitRange: Namespace Caps, Not Kernel Firewalls

### 5.1. What Problem Does Quota Solve?

`ResourceQuota` is a **namespaced** policy checked at admission when creating/updating matching resources. It can restrict:

- The number of `pods` or namespaced objects by quota keys.
- Total `requests.cpu`, `requests.memory`.
- Total `limits.cpu`, `limits.memory`.
- Number of PVCs, storage requests, and certain object counts.
- Scopes/scopeSelectors according to Kubernetes capabilities and version.

Example:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-a
spec:
  hard:
    pods: "5"
    requests.cpu: "1"
    requests.memory: "1Gi"
    limits.cpu: "2"
    limits.memory: "2Gi"
    count/configmaps: "10"
```

This quota **does not reserve a dedicated node for team A**. It caps the total **resource requests or object counts** accepted in team A's namespace; the scheduler still must find actual node capacity afterward.

### 5.2. LimitRange Adds Default/Min/Max Constraints

`LimitRange` can require or default requests/limits for each container, Pod, or PVC by `type`, min/max, and supported rules.

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: team-a
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "50m"
        memory: "64Mi"
      default:
        cpu: "150m"
        memory: "192Mi"
      min:
        cpu: "10m"
        memory: "16Mi"
      max:
        cpu: "500m"
        memory: "512Mi"
```

Meaning:

- Missing requests/limits can be **filled with default values** by LimitRange.
- Requests/limits outside min/max can be **rejected at admission**.
- The aggregate quota can still reject a Pod even when each container satisfies LimitRange.
- Default limits do not replace sizing based on profiling and SLOs.

**Do not assume:** “Having LimitRange/ResourceQuota means CPU/RAM are reserved on a node.” Scheduling and runtime enforcement are separate stages.

### 5.3. How Do HPA and Quotas Interact?

HPA may propose scaling from 3 to 12 replicas based on CPU or custom metrics. If the namespace is already near `ResourceQuota.hard.pods` or total request quota, the ReplicaSet may hit **`FailedCreate` or `exceeded quota`** when creating new Pods.

Scenario:

```text
HPA desiredReplicas: 12
Deployment desiredReplicas: 12
ResourceQuota hard.pods: 5
Actual Pods created: capped within quota/other conditions
```

**HPA updates desired state without authority to bypass quota.** You must observe HPA conditions, Deployment/ReplicaSet Events, Quota used/hard, and Pod readiness. Do not resolve this by deleting quotas in production.

### 5.4. Quotas Do Not Measure All Consumption

- `requests.cpu` and `limits.cpu` are based on declared configuration; actual application CPU usage can fluctuate.
- Memory limits can lead to OOMKilled if a process exceeds its runtime enforcement limit.
- Local ephemeral storage, node disk/inodes, network bandwidth, and I/O require separate infrastructure mechanisms.
- Namespace quotas do not restrict all cluster-scoped resource types (for example, Nodes).
- Quotas do not guarantee control-plane “fair share” or prevent noisy neighbors across every I/O or network path.

Combine quotas with capacity planning, node-level requests/limits, QoS, governed priority/preemption, monitoring, and admission controls.

## 6. NetworkPolicy: In-Cluster Traffic Isolation When Supported by the CNI

### 6.1. By Default, Pods Are Not Automatically Isolated by NetworkPolicy

In Kubernetes, if no NetworkPolicy selects a Pod for a given direction, traffic is normally **not isolated by NetworkPolicy** in that direction. When policies select a Pod, their **allow rules are additive**; for a connection to succeed, both the **source's egress** and the **destination's ingress** must be allowed if they are isolated.

**Mandatory condition:** The CNI/network plugin must **enforce NetworkPolicy**. Merely creating a NetworkPolicy object without CNI enforcement support will not protect traffic.

### 6.2. What Does Default-Deny Ingress Do?

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: team-a
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

This sample, **if enforced by the CNI**, isolates Pods in `team-a` for **ingress** and allows no ingress under this policy unless another NetworkPolicy adds allow rules. It **does not automatically block egress**, does not prohibit API users from creating Pods, and does not establish TLS.

**Do not apply this blindly to real applications**: it can cut off traffic from Ingress/Gateway/Prometheus/health probes depending on the network path and CNI. In the lab, only server dry-run the sample to test admission; do not apply network policies without a connectivity test and rollback plan.

### 6.3. Allowing Selectively from Another Namespace

Design example:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend
  namespace: team-a
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              access-team-a: "approved"
          podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
```

**Combining `namespaceSelector` and `podSelector` within the same `from[]` item is an AND**: the source must belong to a namespace with the matching label **and** be a Pod with `role=frontend`. Splitting them into two separate `from[]` elements produces a broader OR meaning. Control who has permission to edit namespace labels; tenant-editable labels should not be the sole security trust anchor.

### 6.4. DNS, kube-apiserver, and External Dependencies

If you configure **default-deny egress**, Pods may no longer be able to reach DNS/CoreDNS, the Kubernetes API, service discovery, databases, or external endpoints. You need explicit egress policies for DNS and approved destinations, and an understanding of the CNI implementation and how Service IP/Node traffic is handled.

Standard Kubernetes NetworkPolicy focuses on Layer 3/4; it **does not replace** mTLS, application authorization, HTTP routing policy, WAF, or storage encryption. A Pod may have a valid network path yet receive HTTP 403 from the API app; that is **application auth**, not NetworkPolicy.

## 7. Pod Security, Admission, and Runtime Isolation for Namespaces

### 7.1. Pod Security Admission via Namespace Labels

A namespace can have:

```yaml
# Illustrative Namespace metadata; do not apply to shared namespaces
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

The `privileged`, `baseline`, and `restricted` policies are the Pod Security Standards. On Linux, Restricted typically requires non-root, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, and an appropriate seccomp profile. **`readOnlyRootFilesystem: true` is recommended hardening, not a default mandatory requirement of PSS Restricted**.

Do not change `enforce` on a namespace that already hosts workloads just to pass a lab; it can prevent new Pods from a Deployment/StatefulSet/Job from passing admission.

### 7.2. Namespaces Do Not Automatically Restrict Host Access

If a principal is allowed to create `privileged` Pods or use `hostPath`, `hostPID`, or dangerous host namespaces and runtime classes, the namespace boundary can become severely weakened.

Admission/policies are needed to control:

- `privileged` and Linux capabilities such as `SYS_ADMIN`.
- `hostNetwork`/`hostPID`/`hostIPC` and `hostPath`.
- Unsafe sysctls, device access, and proc mount according to the threat model.
- ServiceAccount tokens/credentials and the ability to exec into sensitive workloads.
- Image provenance, update policies, and resource limits.
- Exceptions with an owner, TTL, and audit trail.

**RBAC + NetworkPolicy + PSA + quotas** reduce risk, but the kernel/node/control plane remain shared unless infrastructure is separated.

### 7.3. Namespace Labels Need Governance

Labels used for PSA, NetworkPolicy `namespaceSelector`, admission policies, and billing/team ownership must be managed by principals with appropriate authorization. If tenants can freely alter `access-team-a=approved` or downgrade `pod-security.kubernetes.io/enforce`, label-based policy boundaries can be bypassed.

This is especially important in shared clusters: **a policy is only as trustworthy as the protection of the objects and labels it relies on**.

## 8. Dedicated Node Pools: Separating Where Workloads Are Placed

### 8.1. A Node Pool Is an Infrastructure-Managed Set of Nodes

A **node pool / node group** is typically a set of similarly configured nodes managed by the cloud provider or autoscaler: instance type, availability zone, AMI/node image, architecture, GPU, disk, taints/labels, autoscaling bounds, and maintenance policy.

The Kubernetes core API has `Node`, labels, taints, and the scheduler, whereas the concept of a **managed node pool** and node provisioning/deletion is provided by the cloud/cluster provisioning layer. There is no single standard `kind: NodePool` applicable across all Kubernetes clusters; any CRD name belongs to a specific system.

### 8.2. Why Use Dedicated Node Pools?

- **Reduce noisy neighbors** caused by CPU/memory/disk pressure from other workloads on the same node.
- Select appropriate hardware: GPU, high-memory, NVMe, architecture, or compliance configurations.
- Isolate maintenance/reboots/upgrades for specific sets of nodes.
- Reduce sharing of the Linux kernel and kubelet between separated workloads.
- Set cost attribution/capacity budgets per node group.
- Use dedicated node images/hardening and distinct network routing where supported by infrastructure.

However, nodes in the same cluster still share the control plane, admission, CRDs, and many controllers. Do not treat a dedicated node pool as equivalent to a dedicated cluster.

### 8.3. Three Tools That Often Work Together

1. **Node labels:** describe node attributes, used by `nodeSelector`/`nodeAffinity`.
2. **Taints:** require a Pod to have a matching toleration before the scheduler will select the node for `NoSchedule/PreferNoSchedule`; `NoExecute` also affects running Pods according to eviction rules.
3. **Tolerations:** allow a Pod *to be considered* for a tainted node; **they do not force the Pod onto that node**.

You must coordinate them both to direct workload A onto the right pool and to prevent other workloads from automatically scheduling onto that pool.

## 9. Taints, Tolerations, and Node Affinity: Placing Workloads Correctly

### 9.1. A Toleration Alone Is **Not Enough**

Suppose the payments node pool has the taint:

```text
dedicated=payments:NoSchedule
```

Pod:

```yaml
# Pod.spec excerpt
tolerations:
  - key: dedicated
    operator: Equal
    value: payments
    effect: NoSchedule
```

This Pod **is allowed to schedule onto nodes with that taint**, but it can still schedule onto untainted nodes if resources and other rules permit.

**Classic mistake:** “It has the toleration, so the Pod will run on payments nodes.” A toleration only removes a barrier; **it is not a target selector**.

### 9.2. Required Node Affinity Selects the Pool

```yaml
# Pod.spec excerpt
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: workload-pool
              operator: In
              values:
                - payments
```

This is a **hard requirement at scheduling time**: the scheduler only considers nodes with label `workload-pool=payments`, along with other constraints.

`requiredDuringSchedulingIgnoredDuringExecution` does not mean a running Pod will automatically be evicted if the node label changes. It defines the condition required **when scheduling**, and the `IgnoredDuringExecution` part does not handle runtime label drift.

`preferredDuringSchedulingIgnoredDuringExecution` is only a **soft preference** and does not guarantee isolation. For policies requiring a specific node pool, use required affinity/selector.

### 9.3. Combining Both in One Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-simulated
  namespace: workload-example
spec:
  nodeSelector:
    workload-pool: payments
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "echo planned; sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Illustrative only**; do not apply to shared or production clusters. The Pod must still satisfy resource quotas, image policies, and Pod Security policies. If no node pool has the matching label/taint, the Pod may remain Pending due to **no matching nodes**.

### 9.4. NodeSelector or NodeAffinity?

| Tool | Role | When Appropriate |
| --- | --- | --- |
| `nodeSelector` | Simple AND across label key/values | Selecting a fixed node pool label |
| `requiredDuringSchedulingIgnoredDuringExecution` | AND/OR via NodeSelectorTerms/MatchExpressions, supports multiple operators | Hard placement across multiple attributes |
| `preferredDuringSchedulingIgnoredDuringExecution` | Scores and prioritizes matching nodes | Optimization goal, not mandatory isolation |
| `taints: NoSchedule` | Prevents scheduling Pods without matching tolerations | Reserving a pool for intended workloads |
| `taints: NoExecute` | Can evict Pods without tolerations and block new Pods per semantics | Runtime enforcement scenarios; must consider disruption |
| `topologySpreadConstraints` | Spreads Pods across topology domains | Preventing replicas from piling onto one node/zone when capacity exists |

Taints/tolerations and affinity are **not by themselves an authorization/security boundary**. Anyone permitted to create Pods can declare different tolerations or `nodeSelector`s unless constrained by admission/policies.

### 9.5. `nodeName` Is a Tricky Corner in the Threat Model

If a Pod creator can set `spec.nodeName` directly, they can **bypass the scheduler**, and certain standard scheduling constraints (such as `NoSchedule`) are not processed along the same path. `NoExecute` taints have separate eviction mechanics; do not rely on them alone.

Therefore, for a node pool to act as a trustworthy boundary, **authorization/admission** must control who may specify `nodeName`, tolerations, affinity, and related fields. Do not treat scheduler policy as the sole defense against an active tenant attempting to cross boundaries.

## 10. Protecting Node Labels and Placement Integrity

### 10.1. Node Labels Are Claims That Require a Trusted Source

If a node carries the label `workload-pool=payments`, who is allowed to modify that label? If a compromised node can label itself “trusted,” the scheduler could route sensitive workloads onto the wrong node.

Kubernetes provides the **Node authorizer** and **NodeRestriction admission plugin** to restrict what a kubelet can modify; protected label prefixes can be used in an isolation strategy.

Reference example label key:

```text
example.com.node-restriction.kubernetes.io/isolated=payments
```

Verify that Node authorizer/NodeRestriction and provisioning workflows are actually functioning properly. A label prefix **does not by itself prove hardware integrity or administrative ownership**; platform admins can still modify labels according to their privileges and security posture. Nor is a label cryptographic attestation.

### 10.2. Required Node Affinity Pattern with a Protected Label

```yaml
# Pod.spec excerpt for discussion, do not apply
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: example.com.node-restriction.kubernetes.io/isolated
              operator: In
              values:
                - payments
```

The label in this example **does not exist by default** on a cluster. Do not attach it to nodes or create node pools in the lab. In production, the platform team must manage node provenance, permissions, autoscaler templates, scale up/down, and node posture.

### 10.3. Components That Can Still Co-Locate on a Node Pool

Even a dedicated node pool can run:

- CNI DaemonSets, log/metrics agents, CSI node plugins, and security agents.
- System components or Pods with broad tolerations.
- Pods assigned via privileged `nodeName` if governance permits.
- Runtime/kubelet processes and the node operating system.

Isolation must be measured by the **list of Pods actually running on the nodes**, not just the node pool name in a cloud console. In systems using sandboxed runtimes or per-Pod VMs, the threat model can change, but mechanisms and costs must be verified rather than assumed.

## 11. When Should You Use Dedicated Node Pools?

### 11.1. Workloads Needing Special Hardware Profiles

Examples:

- GPU inference/training requiring drivers/accelerators.
- ETL/batch needing high CPU or RAM that easily causes noisy-neighbor contention.
- Stateful/low-latency workloads using local NVMe disks with clear data designs.
- Data-processing workloads requiring separate node images, kernel settings, and maintenance schedules.

Dedicated node pools usually make sense when the **primary driver is placement, performance, or node hardening**, rather than a requirement to completely separate the Kubernetes control plane.

### 11.2. Capacity and Bin-Packing Issues

A dedicated pool does not guarantee Pods will always run:

- Nodes may be scarce, lack CPU/memory, or not belong to the topology/zone required by a PVC.
- The autoscaler must understand taints/labels/templates and have permission to scale the right node group.
- Cloud quotas, IP exhaustion, or instance availability can block scale-up.
- PodDisruptionBudgets can affect voluntary drains/upgrades.
- Oversized requests/limits can prevent Pods from fitting on a node even when current CPU usage is low.
- Mismatched taints and affinity produce `FailedScheduling`, not an admission error.

**Use measured requests/limits**, namespace quotas, node capacity planning, and SLOs; do not merely add a taint and conclude you have strong isolation.

### 11.3. Noisy Neighbors Can Still Exist at Other Layers

A separate node pool isolates node-level CPU/memory/disk kernel resources. Yet tenants can still share:

- Databases, queues, and backend services.
- VPC/NAT/gateways, load balancers, and network quotas.
- Cloud API quotas, IAM accounts, and registry rate limits.
- The API server/etcd, admission webhooks, and metrics pipelines.
- Shared external storage and observability backends.

If the real bottleneck is a shared database, creating a separate node pool will not solve the issue. Measure where contention actually occurs.

## 12. Dedicated Clusters: Control-Plane and Operational Boundaries

### 12.1. What Does a Dedicated Cluster Separate?

A dedicated Kubernetes cluster typically provides:

- A dedicated API server/control plane and Kubernetes management datastore.
- A dedicated set of Nodes, kubelets, and runtimes.
- Dedicated Namespaces/ServiceAccounts/RBAC objects.
- Per-cluster CRDs, admission webhooks/policies, scheduler, and controller-manager.
- Independently managed upgrade schedules, version changes, and rollout policies.
- Reduced blast radius for internal cluster component failures when other clusters do not share them.

This is a strong advantage when tenants do not trust each other, require crisp audit/compliance boundaries, or want to limit the impact of cluster-wide configuration mistakes.

### 12.2. A Dedicated Cluster Is **Not Enough** If Cloud Dependencies Remain Shared

Two clusters can still share:

| External Layer | Risk If Shared |
| --- | --- |
| Cloud account/subscription/project | Misconfigured IAM policies or cloud quotas can affect both |
| VPC/subnets/NAT/VPN/DNS | Network incidents or firewall misconfigurations spread broadly |
| KMS keys/Secret backends | Key leaks/over-permissioning, shared backups or tokens |
| Container registry/CI/CD | Image supply-chain attacks or compromised pipelines |
| Object storage/databases/queues | Cross-tenant data access and service rate limits |
| Central logging/metrics/traces | Data leakage, ingestion/cost noisy-neighbor effects |
| SSO/IdP and break-glass credentials | An overly broad organizational identity can administer both clusters |
| GitOps controllers/automation | Buggy automation can update multiple clusters simultaneously |

For strong isolation, examine **networking, IAM, cloud accounts, KMS, backups, data retention, and operator access**. A dedicated cluster is not automatically equivalent to a dedicated cloud account/VPC, nor does it guarantee dedicated physical hosts.

### 12.3. When Is a Dedicated Cluster Clearly Justified?

Signals include:

- External tenants have permission to deploy untrusted workloads and the threat model requires eliminating a shared Kubernetes control plane/kernel.
- Regulatory or contractual mandates require independent management infrastructure, data boundaries, keys, audits, and incident response.
- Upgrade cycles and API/CRD/admission changes must be independent due to high conflict risk.
- A workload group has an SLO/availability requirement extremely sensitive to control-plane or cluster-wide plugin failures.
- Regional/sovereignty/data-residency requirements do not fit a shared cluster.
- The security boundary must be independently audited by another team or customer.

Always verify with architecture and compliance owners; **never promise that a dedicated cluster alone satisfies every standard**.

### 12.4. Cost and Operational Overhead

Dedicated clusters typically increase:

- Managed service control-plane fees (provider-dependent).
- Baseline system nodes, spare capacity, and Autoscaler/Ingress/DNS/observability overhead.
- Management of CNI/CSI/CRDs/certificates/admission/backups.
- Number of clusters to upgrade and maintain.
- Secrets/keys workflows, GitOps, incident runbooks, release gates, and inventory.
- Cross-cluster networking, routing, replication, data egress, and multi-region operational costs.

Do not choose a dedicated cluster simply because it “looks safer” without a threat model, budget, and an owner ready to maintain it.

## 13. Decision Matrix: Namespace, Node Pool, or Dedicated Cluster?

### 13.1. Summary Comparison Table

| Criterion | Namespace in Shared Cluster | Namespace + Dedicated Node Pool | Dedicated Cluster |
| --- | --- | --- | --- |
| **API object name separation** | Yes, for namespaced resources | Yes | Yes, plus cluster API boundary |
| **Per-team RBAC** | Yes, via RoleBinding/SA | Yes, RBAC still required | Yes, managed independently per cluster |
| **Namespace quota** | Yes | Yes | Yes, plus per-cluster cloud capacity/quotas |
| **NetworkPolicy** | Requires CNI enforcement | Still requires CNI/policy | Still requires security/network controls |
| **Node CPU/RAM separation** | No, if co-located on shared nodes | Yes, when placement is genuinely enforced | Yes, per cluster node fleet |
| **Node Linux kernel separation** | No, if co-located | Yes across dedicated nodes; does not remove shared control plane | Yes, across each cluster's nodes |
| **API server/etcd separation** | No | No | Typically yes |
| **Cluster CRD/admission separation** | No | No | Yes, per cluster |
| **Node failure blast radius** | Can affect multiple tenants | Better isolated if placement is strict | Isolated per cluster, subject to external dependencies |
| **Policy/control-plane error blast radius** | Shared | Shared | Reduced if governance/automation are independent |
| **Cost** | Usually lowest | Medium; includes dedicated capacity | Usually higher |
| **Complexity** | Low to medium | Medium to high | High |
| **Untrusted tenants** | Needs additional threat modeling; usually insufficient | Better at node layer, not hard isolation | Often more appropriate; still needs IAM/network separation |

**Do not mark “100% secure” in any column.** Each choice only shifts specific boundaries; Cloud IAM, observability, networking, and application controls still require design.

### 13.2. Quick Selection Flow

```mermaid
flowchart TD
    START["Define tenant, data, permissions, and threat model"] --> TRUST{"Untrusted tenant / mandatory control-plane separation?"}
    TRUST -->|Yes| CL["Prioritize evaluating dedicated cluster + IAM/network/data isolation"]
    TRUST -->|No| PERF{"Noisy-neighbor or special node requirements?"}
    PERF -->|Yes| NP["Namespace + dedicated node pool + placement policies"]
    PERF -->|No| NS["Namespace + RBAC + Quota + PSA + NetworkPolicy"]
    CL --> REVIEW["Review compliance, cost, operations, rollback"]
    NP --> REVIEW
    NS --> REVIEW
    REVIEW --> TEST["Verify in practice with positive/negative tests"]
```

This is a heuristic to **start the evaluation**, not a replacement for security/compliance rules or audits. Some systems require dedicated clusters for independent operational lifecycles even when tenants belong to the same organization.

### 13.3. Qualitative Scorecard Before Deciding

Suggested **low/medium/high** rating:

| Question | Low | Medium | High |
| --- | --- | --- | --- |
| Tenant compromise risk | Only internal teams with equal trust | Multiple teams with differing API access | External tenants / untrusted code |
| Data sensitivity | Non-sensitive dev/test | Important internal data | Regulated/special data |
| Noisy-neighbor sensitivity | Tolerates latency variance | Stable SLO required | Ultra-sensitive latency / GPU / disk I/O |
| Independent control-plane changes needed | No | Some differing CRDs/operators | Conflicting upgrade/CRD/policy schedules |
| Tolerance for widespread downtime | High | Medium | Low |
| Budget & operations team | Very limited | Platform team available | Dedicated on-call team, multi-cluster capable |

Do not sum arbitrary scores like “> 10 means dedicated cluster” without approved weightings. For example, a mandatory legal requirement can **override** every cost criterion.

## 14. Lab A — Surveying Existing Boundaries (Read-Only)

### 14.1. Context and Permission Preflight

Run only on an approved dev/lab cluster. Replace `kind-lab-k8s` with your confirmed context; do not run on production without authorization.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s auth can-i list namespaces
kubectl --context=kind-lab-k8s auth can-i list nodes
kubectl --context=kind-lab-k8s auth can-i list networkpolicies -A
```

If you lack permission to read a resource type, record `Forbidden`; **do not grant `cluster-admin` to run the lab**. Here `auth can-i` checks the principal in your kubeconfig, not a Pod's ServiceAccount permissions.

### 14.2. Survey Namespace Policies

```bash
kubectl --context=kind-lab-k8s get namespaces --show-labels
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get resourcequotas,limitranges,networkpolicies
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get roles,rolebindings
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get serviceaccounts
```

Replace `APP_NAMESPACE` with a lab/app namespace you are permitted to read. Record:

- PSA labels `enforce`, `warn`, `audit`; any other admission policies.
- ResourceQuota `hard/used`, LimitRange defaults/min/max.
- NetworkPolicy `podSelector`, `policyTypes`, ingress/egress rules; **does the CNI enforce them**?
- RoleBindings and ServiceAccounts, especially grants to `default` or broad groups.
- Sensitive PVCs and Secrets present within the namespace scope (no need to read secret values).

Do not modify existing policies.

### 14.3. Survey Placement If Permitted

```bash
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get nodes --show-labels
kubectl --context=kind-lab-k8s describe node NODE_NAME
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pods -o wide
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.nodeName}{"\n"}{end}'
```

`NODE_NAME` must come from an actual node list; read only if permissions allow. Look for pool labels, taints, node capacity/allocatable, Pods running on the node, scheduler placement, and `topology.kubernetes.io/zone`.

**Do not run `kubectl taint nodes ...`, `kubectl label nodes ...`, or open the cloud console to create pools** in this lesson. Those modify shared infrastructure.

### 14.4. Findings Record

```text
Cluster/context:
Namespace/owner:
Risk classification: internal / external / regulated:
RBAC/ServiceAccount boundaries:
ResourceQuota hard/used and LimitRange:
PSA/enforcement and NetworkPolicy/CNI:
Node pool labels/taints:
Pod placements and noisy-neighbor evidence:
Shared cluster-wide components:
Cloud IAM/VPC/storage/logging dependencies:
Choice: namespace / node pool / dedicated cluster:
Gaps requiring platform/security verification:
```

**Lab A is complete** when you can clearly state “what is currently isolated and what is not” based on observation, not based on namespace or node pool names.

## 15. Lab B — Two Namespaces and Resource Quotas (Dev/Lab)

This lab creates **two dedicated namespaces** to observe namespace scope and ResourceQuota/LimitRange admission. Do not create nodes, cloud disks, privileged Pods, traffic-blocking NetworkPolicies, or cluster-level bindings.

### 15.1. Check Permissions and Ownership First

Example namespaces:

- `isolation-lab-team-a`: has a quota and LimitRange.
- `isolation-lab-team-b`: separate control namespace; **do not assume it has no policies** because the cluster may apply other defaults.

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get namespace isolation-lab-team-a
kubectl --context=kind-lab-k8s get namespace isolation-lab-team-b
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

Both GET namespace commands should return either `NotFound` or an existing object. **If they already exist, stop and check the owner**; do not reuse another team's namespace. Once you confirm both do not exist and you have approval:

```bash
kubectl --context=kind-lab-k8s create namespace isolation-lab-team-a
kubectl --context=kind-lab-k8s create namespace isolation-lab-team-b
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  auth can-i create resourcequotas
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  auth can-i create limitranges
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  auth can-i create pods
```

If permissions are missing, **do not grant yourself permissions**. Use Lab A and the dry-run examples only where permitted.

### 15.2. Quota + LimitRange for Team A

Save `team-a-guardrails.yaml`:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-a-budget
  namespace: isolation-lab-team-a
spec:
  hard:
    pods: "2"
    requests.cpu: "200m"
    requests.memory: "256Mi"
    limits.cpu: "400m"
    limits.memory: "512Mi"
    count/configmaps: "5"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: team-a-container-defaults
  namespace: isolation-lab-team-a
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "25m"
        memory: "32Mi"
      default:
        cpu: "100m"
        memory: "128Mi"
      min:
        cpu: "10m"
        memory: "16Mi"
      max:
        cpu: "250m"
        memory: "256Mi"
```

Explanation:

- ResourceQuota caps **total** Pod requests/limits and object counts in the namespace.
- LimitRange constrains **each container** by min/max/default.
- CPU `200m` is **0.2 CPU core** in Kubernetes units; memory `256Mi` differs from `256M`.
- `count/configmaps` may include automatically created platform ConfigMaps such as `kube-root-ca.crt`, so do not guess remaining capacity solely from ConfigMaps you created.
- Quota does not pre-allocate 200m CPU on a node; the scheduler still needs actual capacity.

Apply after server dry-run succeeds:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f team-a-guardrails.yaml
kubectl --context=kind-lab-k8s apply \
  -f team-a-guardrails.yaml
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  describe quota team-a-budget
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  describe limitrange team-a-container-defaults
```

If server dry-run is rejected by admission/restrictions, do not apply for real; inspect the policy and ask the platform team to remediate through proper channels.

### 15.3. Small Bounded Pod Manifest Without API Token

Save `team-a-small-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: small-check
  namespace: isolation-lab-team-a
  labels:
    lesson: isolation-001
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo 'isolated namespace lab'; sleep 60"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
```

This Pod creates no public Service, PVC, hostPath, or privileged container. You can complete the lab using **server dry-run** alone; applying a real Pod is optional if the dev/lab cluster, quota, registry, and ownership are all approved.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f team-a-small-pod.yaml
```

If you want to observe Quota usage after a real Pod (optional):

```bash
kubectl --context=kind-lab-k8s apply -f team-a-small-pod.yaml
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  get pod small-check -o wide
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  describe quota team-a-budget
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  get events --sort-by=.metadata.creationTimestamp
```

If the Pod stays `Pending` due to missing node/image/quota/admission, that is troubleshooting data; do not modify node pools or organization-wide quotas to force the Pod to run.

### 15.4. Negative Test A: LimitRange Min/Max

Save `team-a-below-min.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: below-min-dryrun
  namespace: isolation-lab-team-a
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo test"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "5m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
```

`5m` is lower than `LimitRange.min.cpu=10m`. Send only a server dry-run:

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f team-a-below-min.yaml
```

Expected on a cluster with LimitRanger admission: the request is rejected for violating minimum CPU. If it fails due to another policy, read the exact reason/message; **do not mark the LimitRange test PASS without error evidence**. **Do not apply** the below-min manifest.

### 15.5. Negative Test B: ResourceQuota Total CPU

Save `team-a-over-quota.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: over-quota-dryrun
  namespace: isolation-lab-team-a
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo test"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "210m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
```

`210m` **is within LimitRange.max.cpu=250m**, yet **exceeds ResourceQuota.hard.requests.cpu=200m** even when the namespace has no other Pods. Test only via server dry-run:

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f team-a-over-quota.yaml
```

Expected when ResourceQuota admission fully evaluates dry-run requests per cluster config: `exceeded quota` or a corresponding message. **Do not infer** from a successful dry-run that a real apply is permitted, as admission/webhooks, quota accounting, and cluster state can differ or change. Do not apply an over-quota Pod just to force an error.

### 15.6. How Namespace B Differs

Namespace `isolation-lab-team-b` did not have `ResourceQuota/team-a-budget` or `LimitRange/team-a-container-defaults` created by this lesson. Verify:

```bash
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  get resourcequota,limitrange
kubectl --context=kind-lab-k8s -n isolation-lab-team-b \
  get resourcequota,limitrange
```

This demonstrates that **namespaced policy resources** do not automatically carry over to another namespace. However, namespace B may still be subject to pre-existing organizational defaults/quotas/admission; **do not** use B to apply quota-violating workloads just to prove it.

### 15.7. Ownership-Aware Lab Cleanup

Before cleanup:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n isolation-lab-team-a \
  get pods,resourcequotas,limitranges,configmaps
kubectl --context=kind-lab-k8s -n isolation-lab-team-b \
  get pods,resourcequotas,limitranges,configmaps
kubectl --context=kind-lab-k8s \
  get namespace isolation-lab-team-a isolation-lab-team-b
```

**Only when both namespaces were created solely for the lab, contain no one else's resources/data, and deletion is permitted:**

```bash
kubectl --context=kind-lab-k8s delete namespace isolation-lab-team-a
kubectl --context=kind-lab-k8s delete namespace isolation-lab-team-b
```

Deleting a namespace requests deletion of **every namespaced resource** inside it, not just those created by this lesson. If a namespace has another owner, **do not delete the namespace**; delete only the lesson's own resources whose ownership you have verified. Do not delete nodes, taints/labels, ClusterRoles, PVs, or cloud resources during this cleanup.

## 16. Lab C — Designing Node Pool Placement in YAML Without Modifying Real Nodes

### 16.1. Safety Requirements

Lab C is an **analysis and server dry-run exercise**. Do not create node pools, run `kubectl taint nodes`, add new labels to Nodes, or **apply real Pods** to dedicated pools.

Task: sketch a `payments` pool consisting of nodes configured by the platform with:

```text
Label: example.com.node-restriction.kubernetes.io/isolated=payments
Taint: dedicated=payments:NoSchedule
```

These values are **simulated only** and are not guaranteed to exist. The platform must verify NodeRestriction/Node authorizer, taints in node group templates, and label management permissions.

### 16.2. Sample Placement Manifest

Save `payments-placement-review.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-placement-review
  namespace: isolation-lab-team-a
  labels:
    lesson: isolation-001
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: example.com.node-restriction.kubernetes.io/isolated
                operator: In
                values:
                  - payments
  tolerations:
    - key: dedicated
      operator: Equal
      value: payments
      effect: NoSchedule
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo planned; sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
```

### 16.3. Check Schema/Admission Only

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s apply --dry-run=client \
  -f payments-placement-review.yaml
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f payments-placement-review.yaml
```

Server dry-run is expected to accept it if the namespace, quota, API, and policies allow. **Server dry-run does not run the scheduler**, so it does not prove the Pod will schedule or that a `payments` node exists. If the API returns Forbidden due to RBAC/PSA/quota, record the exact failing layer.

### 16.4. Verify Why Taint + Toleration + Affinity Are All Needed

| Design | Expected Scheduling Behavior | Risk |
| --- | --- | --- |
| Toleration `dedicated=payments` only | Pod can also run on untainted nodes | Does not guarantee the Pod stays in the pool |
| Required affinity `pool=payments` only | Pod targets the pool label but may be blocked by taint | Pod stays Pending if toleration is missing |
| Taint on pool nodes only | Other workloads without toleration are usually blocked | App is also blocked if missing toleration |
| Affinity + toleration | Pod is eligible for the pool and constrained to it | Still needs quota, node capacity, and admission |
| Arbitrary use of `nodeName` | Bypasses parts of the scheduler | Scheduler placement cannot be treated as a security boundary |

**Do not apply for real** just to “see if it goes Pending.” Being able to apply does not prove isolation, because it could run if node labels/taints accidentally match or get scheduled differently.

## 17. Three Illustrative Architecture Cases

### 17.1. Case A: Multiple Microservices Owned by One Internal Team

**Context:** 15 microservices owned by the same team, non-sensitive dev/staging data, shared CI/CD, cost-efficiency prioritized.

Generally reasonable design:

- One or a few namespaces per environment/team.
- RoleBindings per GitOps owner, separate SA per workload.
- ResourceQuota/LimitRange, requests/limits, and default Pod Security.
- NetworkPolicy allowing only needed traffic, provided the CNI supports it.
- Shared node pool with proper capacity, monitoring, and fair-share controls.

**No need to immediately create 15 node pools or clusters**, unless actual data or threat models require it.

### 17.2. Case B: Payments and Analytics in the Same Organization

**Context:** latency-sensitive payment API, CPU-bursty batch analytics, shared platform/security ownership.

Design worth evaluating:

- Separate `payments` and `analytics` namespaces.
- Dedicated `payments` node pool + admission controlling placement.
- Separate `analytics` node pool with its own autoscaling, budgets, and taints.
- Quotas/capacity/pool budgets, PDBs, topology spread, and controlled rollouts.
- Network isolation to databases/brokers, separate SAs/IAM.
- Observability for compute/node pressure and backend dependencies.

**Still shares the control plane**, so changes to CRDs/PSA/webhooks or cloud quotas can affect both. If compliance requires independent cluster administration, evaluate dedicated clusters.

### 17.3. Case C: External Customers Deploying Untrusted Code

**Context:** multi-tenant SaaS allowing customers to upload container workloads, sensitive cross-tenant data, and contractual independence requirements.

Starting point: threat model includes host/kernel/control-plane attacks. Namespace isolation alone is typically too weak to claim hard tenancy. Dedicated node pools reduce co-location with other workloads but still share the API server, admission, and cluster admins.

Design should evaluate **dedicated clusters per tenant or trust domain**, along with:

- Appropriate cloud project/account/VPC/IAM/KMS boundaries.
- Dedicated secrets/data stores or proven scopes.
- Security admission, and sandboxed runtimes if selected and verified.
- Restricted tenant API permissions, image/runtime constraints, and network egress controls.
- Independent cost attribution, monitoring, patching/upgrades, and incident response.
- Audited operator access and break-glass policies.

No fixed replica count or customer count automatically mandates a dedicated cluster; it depends on **trust level and compliance contracts**.

## 18. Troubleshooting: Wrong-Layer Isolation and Side Effects

### 18.1. Scenario Table

| Symptom | Possible Cause | Proper Check |
| --- | --- | --- |
| Team A sees Team B Pods via `kubectl` | Overly broad RoleBinding/ClusterRoleBinding/group grants | `kubectl auth can-i` for the right principal, RBAC scope |
| Team A calls Team B's Service despite lacking Service object read access | Network path not blocked by policy | NetworkPolicy, CNI, DNS/service routing, app auth |
| Team A Pod does not land in dedicated pool | Missing required affinity/selector | Pod spec, node labels, scheduler Events |
| Pod has toleration but runs on shared node | Toleration does not force placement | Required affinity/`nodeSelector` |
| Pod with right affinity stays Pending | Other node taints, insufficient CPU/memory, volume topology | `describe pod`, node taints/allocatable, PVC |
| Dedicated node pool still runs system Pods | DaemonSets / system Pod tolerations | List Pods on node, platform design |
| Pod specifies `nodeName` outside its pool | Bypasses scheduler | Admission guardrails, Pod create permissions, `nodeName` policy |
| HPA wants to scale up but ReplicaSet `FailedCreate` | Quota/PSA/admission rejects Pod | ReplicaSet Events, ResourceQuota hard/used |
| ResourceQuota reports exceeded | Namespace total requests/limits/counts exceeded | `describe quota`, Pod templates |
| CPU throttling despite remaining quota | Container CPU limit/CFS, node contention | CPU limits/requests, runtime metrics |
| Memory `OOMKilled` | Container limit, app memory usage | `describe pod`, memory metrics |
| Pod Pending after autoscaler scale-up | Node group limit, cloud quota, IP shortage, affinity | Node autoscaler/provider Events |
| Pod Ready but latency is high | Shared backend DB/queue/network or CPU throttling | SLO tracing, data-plane metrics |
| Pod denied by PSA | Non-root/capabilities/seccomp/host access violates policy | API error/ReplicaSet Events |
| NetworkPolicy does not block traffic | CNI does not enforce or additional allow rules exist | CNI config, NetworkPolicy union, connectivity test |
| Service-to-service fails after default-deny | DNS/egress/ingress not allowed | NetworkPolicy in both directions, DNS |
| Cross-namespace PV/PVC error | PVC namespaced, PV/StorageClass cluster-scoped, binding topology | PVC Events, StorageClass, PV, scheduler |
| Two clusters still affect each other | Shared cloud IAM/VPC/backend/quotas/logging | Inventory external cluster dependencies |
| Resources deleted despite “separate” clusters | Shared GitOps/CI principal or wrong policy | Audit logs, GitOps scope, IAM ownership |
| Node label changed but Pod did not move | `IgnoredDuringExecution` | Scheduler semantics; rollout/reschedule via workflow |

### 18.2. Short Runbook

1. **Context and workload:** verify cluster/context, namespace, Deployment/Pod/owner, and timestamp.
2. **Expected scope:** which namespace, pool, or cluster should the team/service be in?
3. **RBAC:** which principal is calling the API, where do grants come from, are there cross-namespace/ClusterRoleBindings?
4. **Admission:** are quotas, LimitRange, PSA, or webhooks rejecting API writes?
5. **Scheduler:** does the Pod have the right `nodeSelector`/affinity/tolerations? Are taints/labels/resources/PV topology compatible?
6. **Node/runtime:** is the Pod co-located unexpectedly? Is there node pressure, OOM, or evictions?
7. **Network:** does the CNI enforce NetworkPolicy? What do ingress/egress allow? How are DNS/NAT/cloud firewalls configured?
8. **Data/IAM:** are storage/Secrets/KMS/cloud roles or backups shared unexpectedly?
9. **Control-plane/cluster:** do the API server, webhooks, CRDs, autoscaler, or GitOps have a shared blast radius?
10. **Remediation/rollback:** fix the manifest/source of truth through change control; do not manually taint nodes or delete namespaces/cloud pools as a quick fix.

Read-only inspection commands:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get deploy,rs,pods,resourcequotas,limitranges,networkpolicies
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe pod POD_NAME
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get events --sort-by=.metadata.creationTimestamp
kubectl --context=kind-lab-k8s get nodes -o wide
```

Substitute real names you are permitted to read. Do not treat `get nodes` failing due to RBAC as proof that nodes do not exist.

## 19. Design and Migration Checklists

### 19.1. Before Moving from a Shared Namespace to a Node Pool

- Identify the reason: noisy-neighbor, special hardware, security hardening, or compliance?
- Inventory workloads: CPU/memory requests/limits, storage locality, DaemonSets, ServiceAccounts.
- Configure trusted node labels, governed taints, and compatible autoscaler node templates.
- Enforce placement with required affinity/`nodeSelector`; add necessary and complete tolerations.
- Add admission policies preventing tenants from arbitrarily using `nodeName`/labels/tolerations outside scope.
- Plan capacity, zones, PDBs, `topologySpreadConstraints`, and drain/upgrade SLOs.
- Verify networking/data dependencies, endpoints, and Services do not break when Pods move pools.
- Run a canary, verify Pod `spec.nodeName`, node labels/taints, and runtime health.
- Monitor Pending, `FailedScheduling`, autoscaler errors, evictions, and cost.
- Plan Pod template rollback; **do not retaint live nodes without change control**.

### 19.2. Before Separating Clusters

- Document the threat model and why control-plane independence is required.
- Select account/VPC/IAM/KMS/registry/CI/CD/data scopes meeting compliance.
- Provision the new cluster via IaC/GitOps, controlling API endpoints, RBAC, admission, and audit.
- Design CNI/CSI, DNS/Ingress/Gateway, certs, cloud load balancers, and node autoscalers.
- Determine Secret/PVC/backup storage, cutover workflow, and data consistency.
- Plan API/CRD version compatibility and workload migration.
- Test traffic, performance, route/DNS rollback, HPA, quotas, and node capacity.
- Establish on-call, SLOs, alerts, upgrade cycles, disaster recovery drills, and baseline cluster cost.
- Migrate GitOps configuration sources so two controllers do not manage the same resources or two clusters do not consume the same queue/job.
- Finalize audit evidence and data deletion/retention per policy.

### 19.3. Architecture Decision Record Template

```text
ADR: Selecting isolation level for workload ...
Tenant and owner:
Threat model / compliance constraints:
Data classification / residency:
API/RBAC/ServiceAccount requirements:
Network ingress/egress and app auth:
Compute/scheduling/noisy-neighbor SLO:
Storage/backup/KMS/cloud IAM:
Control-plane blast radius:
Selected option: namespace / node pool / dedicated cluster:
Additional layers still required:
Estimated cost and reserve capacity:
Rejected options and rationale:
Evidence/test plan + negative tests:
Migration/canary/rollback:
Policy/owner/approval:
Decision review date:
```

A decision can evolve as a product grows: namespaces fit an internal team, but customer requirements, data sensitivity, and operational autonomy may later require a dedicated node pool or dedicated cluster.

## 20. Scenario Exercises and Official References

### Exercise 1 — Three Tenants, Three Choices

A dev team, a strict-SLO payments service, and an external customer allowed to run custom containers all request onboarding onto the cluster. Select an initial isolation tier for each group and list the remaining risks.

### Exercise 2 — Does a Namespace Block Networking?

Team A lacks RBAC `get services` permission in Team B, yet successfully makes an HTTP call to `api.team-b.svc.cluster.local`. Explain the difference between API authorization and data-plane networking; propose NetworkPolicy/CNI and app authentication controls.

### Exercise 3 — ResourceQuota Does Not Reserve Nodes

Namespace `team-a` has quota `requests.cpu=2`. The shared node pool has only 100m allocatable CPU remaining. Will a Pod requesting 500m go Pending or be denied at admission? Identify the conditions producing each outcome and how to observe them.

### Exercise 4 — LimitRange and HPA

A namespace has `pods=5`, and HPA wants 12 replicas. Why can Deployment desired be 12 while actual Pods are lower? Name the Events and quota fields to inspect.

### Exercise 5 — Toleration Is Not Placement

A Pod has toleration `dedicated=payments:NoSchedule` yet runs on a shared node. Is that a scheduler bug? Add required node affinity and explain why the two fields serve different roles.

### Exercise 6 — Is NodeSelector a Security Boundary?

A tenant with permission to create Pods arbitrarily sets `nodeName` to a payments node or adds tolerations itself. Why are scheduler constraints insufficient against an active tenant? Propose the admission controls and permissions to restrict.

### Exercise 7 — NodeRestriction

Explain the role of the label `example.com.node-restriction.kubernetes.io/isolated`, the Node authorizer/NodeRestriction plugin, and the team managing provisioning. Why does a label not replace hardware attestation?

### Exercise 8 — Default NetworkPolicy

Create a NetworkPolicy with `podSelector: {}` and only `policyTypes: [Ingress]` in namespace A. Is egress blocked? Can another policy add ingress allow rules? What is the CNI condition?

### Exercise 9 — NamespaceSelector + PodSelector

An ingress NetworkPolicy has a single `from[]` element containing both `namespaceSelector` and `podSelector`. Is that AND or OR? If split into two separate `from` elements, what is the risk of scope expansion?

### Exercise 10 — Who Modifies Namespace Labels?

If developers can freely attach the label `access=trusted` to their namespace, is a policy relying solely on that label trustworthy for protecting a database? Propose governance and defense in depth.

### Exercise 11 — Pod Security Restricted and Node Pools

A privileged Pod runs in a namespace with Restricted enforcement. Can it run just because it uses a “trusted” node pool? Distinguish admission policy from scheduler placement.

### Exercise 12 — PVCs and Dedicated Clusters

Two clusters are separated yet share an object storage bucket and a KMS key. How might that violate data isolation goals? Propose appropriate IAM, key/backup, and audit boundaries.

### Exercise 13 — Noisy Neighbor from a Database

The payments service uses a dedicated pool, yet latency spikes when batch ETL runs. Metrics show node CPUs are healthy while the shared database is overloaded. Why does adding payments nodes not fix the bottleneck? What downstream/capacity changes are needed?

### Exercise 14 — A Webhook Failure Spanning Multiple Teams

A fail-closed ValidatingAdmissionWebhook matches all Pod CREATEs in the cluster, and its backend goes down. Do separate node pools protect new Pod creation? How does a dedicated cluster change the blast radius?

### Exercise 15 — Cost of Dedicated Clusters

A team wants one cluster per microservice for “maximum security.” List the baseline control-plane/node, monitoring, upgrade, cert, cloud network, CI/GitOps, and incident-process costs; when is that decision justified?

### Exercise 16 — Quota Lab with 210m

ResourceQuota requires total `requests.cpu <= 200m`, while LimitRange allows container `max.cpu` of 250m. A new Pod requests 210m and has a 250m limit. Which rules must be distinguished? Why is 210m valid under LimitRange yet potentially denied by quota?

### Exercise 17 — Pod in the Wrong Zone

A Pod has required node affinity `pool=payments`, while its Bound PVC has node affinity in another zone. Why is the Pod Pending? Should you delete the PVC or change node labels to force scheduling? Propose a safe diagnostic approach.

### Exercise 18 — Plan to Upgrade Isolation Level

An application moves from a shared namespace to a dedicated pool, and later a customer requires a dedicated cluster. Write a short ADR and step-by-step migration plan covering DNS/data, IAM, placement, HPA, GitOps, and rollback.

### Exercise 19 — Auditing Cross-Namespace Permissions

A Tenant A ServiceAccount can read Tenant B's Secrets. Identify the possible grant paths: a RoleBinding in B pointing to subject A, a ClusterRoleBinding, group bindings, or controller/service credentials. Why is inspecting only A's Roles insufficient?

### Exercise 20 — End-to-End Verification

Design a **PASS / FAIL / INCONCLUSIVE** test suite for a tenancy boundary: namespace-scoped RBAC denials, network policy egress/ingress, quota admission, PodSecurity, node placement/taints, data IAM, and control-plane blast radius. Which steps can be tested in a lab, and which require platform/security and separate cloud accounts?

### Key Takeaways

- **Namespaces** separate API object names and host RBAC, quotas, LimitRanges, Pod Security, and NetworkPolicies, but do not isolate nodes, kernels, or the control plane.
- **Dedicated node pools** address placement and node-level contention; you must combine **taints/tolerations + required node affinity/selector**, capacity planning, and admission policies. A toleration alone does not force Pod placement.
- **Dedicated clusters** increase control-plane/node and operational lifecycle isolation, but you must still isolate **IAM/VPC/KMS/data/CI/observability** per your threat model.
- **ResourceQuota** enforces namespace limits at admission; it does not guarantee physical node CPU/RAM. LimitRange sets per-container defaults/min/max.
- **NetworkPolicy** only enforces when supported by the CNI; having no policy by default does not mean the network is blocked.
- **RBAC does not filter TCP traffic; Pod Security does not grant dedicated nodes; dedicated nodes do not change API server permissions.** Design multiple layers matched to the exact layer of concern.
- **A good decision is backed by evidence**: threat model, SLOs, compliance, current-state observation, positive/negative tests, cost, and rollback.

### Official Documentation

- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/)
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/)
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)
- [Kubernetes — Well-Known Labels, Annotations and Taints](https://kubernetes.io/docs/reference/labels-annotations-taints/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)
- [Kubernetes — Cluster Autoscaling](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/)
- [Kubernetes — Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Node Restriction](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction)
