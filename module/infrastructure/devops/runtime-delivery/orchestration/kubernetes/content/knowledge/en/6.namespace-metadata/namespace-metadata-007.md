# Differences Between Logical Namespaces and Complete Security Isolation Boundaries

## Learning Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practice deploying, updating, monitoring, and troubleshooting workloads on a cluster according to **desired state** and **safe operation** principles.

In the **Namespace and Metadata** chapter, this lesson distinguishes two concepts often conflated:

1. **A Kubernetes namespace is a logical organizational scope for many API resources.**
2. **A complete security isolation boundary requires multiple independent layers of control**, from API access permissions to networking, Pod privileges, nodes, storage, and the control plane.

After this lesson, you will be able to explain what namespaces provide and what they do not, design additional protective layers using RBAC, NetworkPolicy, Pod Security Admission, and ResourceQuota, and prove through a lab that two different namespaces can still communicate over the network.

> **Scope:** Illustrative operations use a lab cluster with configured `kubectl`. Permissions and policy enforcement depend on RBAC, network plugin (CNI), admission configuration, and cluster infrastructure. Do not test namespace or network policy changes in production without evaluating impact.

## 1. What Is a Kubernetes Namespace Really?

A **Namespace** is a Kubernetes object used to create a **naming and administrative scope** for many API resources. For example, namespaces `team-a` and `team-b` can both contain a Pod named `web` because the two Pods belong to two separate naming scopes.

```bash
# View existing namespaces
kubectl get namespaces

# List Pods in a namespace
kubectl get pods -n team-a

# List Pods from all namespaces the identity is permitted to view
kubectl get pods --all-namespaces

# Check whether API resources are namespaced or cluster-scoped
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
```

Common namespaces used by Kubernetes include `default`, `kube-system`, `kube-public`, and `kube-node-lease`. A newly created namespace **is not automatically given dedicated nodes, a separate network, a separate API server, or a separate etcd store**.

### 1.1. Namespaced Resources vs. Cluster-Scoped Resources

| Group | Examples | Scope |
| --- | --- | --- |
| Namespaced | Pod, Deployment, ReplicaSet, Service, ConfigMap, Secret, ServiceAccount, Job, PVC | Belongs to a specific namespace |
| Namespaced | Role, RoleBinding, NetworkPolicy, ResourceQuota, LimitRange | Effective within/aligned with namespace scope and each API's function |
| Cluster-scoped | Node, Namespace, PersistentVolume, StorageClass, ClusterRole, ClusterRoleBinding | Does not belong to any specific namespace |
| Cluster-scoped | Certain infrastructure/API config resources such as CustomResourceDefinition | Affects the whole cluster or part of infrastructure depending on resource type |

**The Namespace object itself is cluster-scoped.** There is no concept of a namespace nested inside another namespace. Reading a Pod's `metadata.namespace` tells you where the Pod sits in the API; this field **does not tell you** which node the Pod runs on or how its network is isolated.

Example of two Pods with the same name:

```text
team-a / Pod web  ── metadata.namespace: team-a
team-b / Pod web  ── metadata.namespace: team-b
```

In `kubectl` commands, `-n` selects the target namespace; `--all-namespaces` widens the query scope within API permission limits. Changing the default namespace in kubeconfig only alters **the client's default target**, without adding any access protection layer.

### 1.2. A Kubernetes Namespace Is Not a Linux Namespace

The naming can be misleading. A **Linux namespace** is a kernel mechanism used to isolate views such as process IDs, mounts, and network namespaces of processes/containers. A **Kubernetes namespace** is a concept for organizing **API objects**, not something that directly creates a dedicated Linux network namespace shared by every Pod in that Kubernetes namespace.

Pods in two different Kubernetes namespaces can be scheduled onto the **same node**, sharing the kernel and some node runtime components by design; traffic paths between them are governed by the CNI and network policies. Never treat changing `metadata.namespace` as an OS-level security "sandbox".

## 2. What Does a Namespace Provide and What Remains Shared?

| Component | What a Namespace Provides | What a Namespace Does Not Guarantee by Itself |
| --- | --- | --- |
| **Naming and management** | Naming scope for many objects; filters lists, events, queries, and policies | Does not prevent cross-impact errors if an account holds permissions across multiple namespaces |
| **RBAC** | Attachment point for `Role` and `RoleBinding` to restrict permissions on namespaced resources | Does not automatically grant/revoke permissions along team lines; `ClusterRoleBinding` can still grant broad rights |
| **Networking** | Namespace labels can be used by NetworkPolicy to select sources/destinations | Does not block Pods in other namespaces from connecting by default |
| **Scheduling** | Quotas or policies can be assigned to workloads per namespace | Does not create dedicated nodes or force each namespace's Pods onto separate nodes |
| **Resources** | `ResourceQuota` and `LimitRange` help control resource requests/limits | Does not guarantee performance or strict CPU/memory isolation between tenants on the same node |
| **Containers** | Pod Security Admission levels can be configured per namespace | Not a kernel/VM boundary; privileged Pods can create severe risks if permitted |
| **Storage** | PVCs and many Secret/ConfigMap references live within a namespace | PVs, CSI, storage backends, and operator permissions may be shared |
| **Control plane** | Many controllers watch and manage objects by namespace scope | API server, etcd, scheduler, and system components are typically shared cluster-wide |

Visualize a cluster with two teams:

```mermaid
flowchart TB
    API["API server + etcd + controllers of the same cluster"]
    A["Namespace team-a\nPod A / Service A / Secret A"]
    B["Namespace team-b\nPod B / Service B / Secret B"]
    N["Shared node pool / kubelet / CRI / CNI"]
    API --> A
    API --> B
    A --> N
    B --> N
    A <-.->|"Pod-to-Pod traffic depends on CNI and policy"| B
```

**Diagram takeaway:** a namespace is an **API grouping line**; the level of protection between two groups depends on the control layers enforced over the shared infrastructure.

## 3. Three Types of Boundaries to Distinguish

In multi-tenancy design, you usually need to answer three separate questions:

1. **Administrative boundary:** Who is allowed to read, create, update, or delete which resources via the Kubernetes API?
2. **Traffic boundary:** Which Pods can connect to which Pods, Services, databases, or endpoints?
3. **Execution boundary:** If a workload has a bug or is compromised, how far can it impact the host, kernel, runtime, volumes, and another tenant's workloads?

Namespaces help shape the first boundary, but do not completely solve all three on their own. Common defense layers include:

| Boundary | Primary Mechanisms | Example Risk If Missing |
| --- | --- | --- |
| API | RBAC, ServiceAccount identities, admission, audit | An account can read Secrets or delete another team's Deployment |
| Network | CNI enforcing NetworkPolicy, firewalls, gateway policies, service auth | Pods in `team-b` access internal HTTP services of `team-a` unexpectedly |
| Pod | Pod Security Admission, admission policies, `securityContext`, seccomp, AppArmor/SELinux as appropriate | Privileged Pods mount host paths or use dangerous host namespaces |
| Resources | ResourceQuota, LimitRange, requests/limits, capacity planning | One tenant consumes quota or exhausts shared node capacity |
| Node/host | Node pools, taints/affinity, OS/runtime hardening, kubelet policies | Untrusted workload impacts other Pods on the same host |
| Data | CSI/storage ACLs, Secret RBAC, encryption, backups | Reading wrong data or corrupting another workload's volumes |
| Control plane | Dedicated clusters when needed, restricted admin access, HA, and monitoring | Outage or compromise in shared cluster components impacts every tenant |

**A namespace is not a "virtualized VM" or a "sub-cluster."** For parties with comparable trust levels, one cluster divided by namespaces with the controls above may satisfy governance needs. For adversarial tenants or data with strict isolation requirements, evaluate a **dedicated cluster** architecture or stronger infrastructure boundaries.

## 4. RBAC: Permission Boundaries on the Kubernetes API

Kubernetes uses RBAC to determine which API verbs (`get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, etc.) an identity can invoke on which resource types.

- **Role:** a set of permissions within one namespace, for resources suited to namespaced scope.
- **RoleBinding:** binds permissions to a user/group/ServiceAccount within the RoleBinding's namespace. Can reference a `Role` or `ClusterRole`.
- **ClusterRole:** defines permissions at cluster scope; can also be referenced via a RoleBinding to grant matching permissions within **one namespace**.
- **ClusterRoleBinding:** binds a `ClusterRole` to an identity at **cluster scope**; can grant permissions across multiple namespaces or cluster-scoped resources depending on rules.

### 4.1. Illustrating a Read-Only Pod Role

Suppose ServiceAccount `observer` lives in `team-b`, while the read permissions apply to `team-a`. This shows that **the identity's namespace does not automatically dictate permission scope**: a RoleBinding in `team-a` can point to a ServiceAccount in `team-b`.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer
  namespace: team-b
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-pod-reader
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: team-b
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-reader
```

In a lab environment, save this as `rbac-cross-ns.yaml` and apply it **after both namespaces exist**:

```bash
kubectl apply -f rbac-cross-ns.yaml

# Test as the ServiceAccount identity (requires caller to have impersonate permission)
kubectl auth can-i list pods -n team-a \
  --as=system:serviceaccount:team-b:observer

kubectl auth can-i list secrets -n team-a \
  --as=system:serviceaccount:team-b:observer
```

In a lab with only the permissions from this example, the expected outputs are **yes** for `list pods` and **no** for `list secrets`. If the ServiceAccount holds other bindings, actual permissions may be broader: Kubernetes RBAC is additive and does not use explicit deny rules to override other grants.

**Note:** To use `--as`, the calling identity must have `impersonate` permission; if impersonation is denied, do not use that result to infer the ServiceAccount's permissions.

### 4.2. Limitations of RBAC

- RBAC protects the **Kubernetes API**; it does not filter TCP connections between two Pods.
- `get/list/watch secrets` is a sensitive permission; Secrets in a namespace can still be read if an identity is granted appropriate bindings.
- Anyone permitted to create or modify Pods in a namespace may have indirect ways to access resources used by Pods, depending on ServiceAccounts, volumes, and admission policies. Evaluate full workload deployment permissions, not just `get secrets`.
- ServiceAccount tokens and kubeconfigs must be protected. For workloads that do not need to call the API, consider `automountServiceAccountToken: false`.
- Namespaces do not block broad ClusterRoleBindings, cluster-wide controllers/operators, or infrastructure admin access.

To verify:

```bash
kubectl auth can-i get pods -n team-a
kubectl auth can-i list secrets -n team-a
kubectl get rolebindings -n team-a
kubectl get clusterrolebindings
```

Never try to "fix permissions to make it work" by blindly granting `cluster-admin`. Design least-privilege access per team, review regularly, and audit/monitor binding changes.

## 5. Networking: Different Namespaces **Do Not Block Connectivity by Default**

In the Kubernetes network model, Pods have IP addresses and can communicate with other Pods via CNI-provided networking. Placing one Pod in `team-a` and another in `team-b` **does not automatically create a firewall** stopping them from communicating.

Services typically select backend Pods **in the same namespace** via `spec.selector`, yet clients in another namespace can still call the Service using its qualified DNS name (when networking/policies allow):

```text
web.team-a.svc.cluster.local
│   │      │   └─ cluster domain, commonly cluster.local
│   │      └───── Service DNS subdomain
│   └──────────── namespace containing the Service
└──────────────── Service name
```

The cluster domain name can be customized, so `cluster.local` in this example is not a fixed constant for every cluster.

### 5.1. How NetworkPolicy Controls Traffic

`NetworkPolicy` is a namespaced resource declaring inbound (**Ingress**) or outbound (**Egress**) traffic rules for Pods selected by `spec.podSelector`. It takes effect **when the cluster's CNI/dataplane actually supports and enforces NetworkPolicy**.

Key principles:

- Creating a namespace **does not automatically create a default-deny NetworkPolicy**.
- While not isolated in a given direction by an active policy, traffic in that direction is allowed by default under the NetworkPolicy model; underlying networks and infrastructure firewalls may still apply other constraints.
- Multiple policies selecting the same Pod produce **additive allow rules**, rather than a last-applied list overriding earlier manifests.
- `podSelector` selects Pods in the **NetworkPolicy's own namespace**; `namespaceSelector` selects namespaces by **namespace labels**, not Pod names.
- A successful connection normally must satisfy both the **source Pod's egress policy** and the **destination Pod's ingress policy**.

Example policy blocking only **ingress** to Pods labeled `app=web` in `team-a`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-web-ingress
  namespace: team-a
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress: []
```

This policy **does not block egress** from `web` Pods and does not apply to Pods without `app=web`. For "default deny ingress for all Pods in the namespace," use `podSelector: {}` in that namespace; to control egress, add appropriate `policyTypes: [Egress]` rules. Never call an ingress-only deny policy "complete namespace isolation."

### 5.2. Selective Allow by Namespace Label

Once an ingress-deny policy is in place, you can reopen **a specific flow**. For example, allowing Pods from namespaces labeled `security.example.com/web-client=allowed` to reach TCP/80 on `app=web` in `team-a`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-web-from-approved-namespace
  namespace: team-a
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              security.example.com/web-client: allowed
      ports:
        - protocol: TCP
          port: 80
```

**Who is allowed to edit namespace labels is a security decision.** If an untrusted party can change a namespace label to `allowed`, they can accidentally or intentionally expand the sources trusted by NetworkPolicy. Protect Namespace label modification and label conventions with RBAC/admission.

Basic NetworkPolicy filters by Pod/namespace/IP/port; it **does not provide application user authentication, mTLS, or HTTP endpoint authorization**. Sensitive services still require authentication and authorization at the application/gateway layer or via dedicated mechanisms.

## 6. Pod Security Admission: Controlling Dangerous Pod Configurations

Namespaces can be labeled to select **Pod Security Standards** levels when a cluster uses **Pod Security Admission (PSA)**.

Three primary levels:

| Level | Idea | Suitable For |
| --- | --- | --- |
| `privileged` | Virtually unrestricted under Pod Security Standards | Special trusted, tightly controlled infrastructure components |
| `baseline` | Blocks common known-dangerous configs without strictest hardening | Broadly compatible workloads |
| `restricted` | Stricter restrictions aligned with Pod hardening best practices | Workloads meeting hardened requirements |

Three enforcement modes:

- `enforce`: rejects Pod creation/updates violating the enforced rules at admission.
- `warn`: returns a warning to the requester.
- `audit`: records matching events in audit logs when auditing is configured.

Example **enforcement configuration**, not to be attached to a lab namespace before checking compatibility:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

In production operations, **pin policy versions** via `pod-security.kubernetes.io/*-version` labels aligned with your Kubernetes version and tested upgrade plans. Avoid silently assuming `restricted` will let legacy images or manifests run.

**PSA is not a complete security boundary:** it validates Pod specs at admission; it does not replace RBAC, CNI, runtime hardening, network policies, secret policies, or node isolation. When changing the `enforce` label on a namespace with existing Pods, running Pods are **not automatically evicted just from that label change**; subsequent Pod creations/updates are evaluated against the new admission rules.

Pay special attention to settings like `privileged` containers, `hostNetwork`, `hostPID`, `hostIPC`, `hostPath` mounts, or dangerous capabilities. These must be evaluated against Pod Security Standards and workload needs because they can weaken host isolation.

## 7. ResourceQuota, LimitRange, and Resource Isolation

Two objects commonly scoped to a namespace:

- **ResourceQuota** limits the total resources or object counts a namespace may request/create. When exceeded, admission can reject new resources or updates that breach the cap.
- **LimitRange** sets defaults and/or minimum/maximum bounds for Pod or container requests/limits as configured.

Example on namespace `team-a` (numbers are illustrative):

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-a
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "20"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: team-a
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
```

Quotas and LimitRanges reduce the risk of one team spawning too many Pods or requesting unbounded resources. However:

- **Quotas are namespace-scoped admission checks**, not reservations of that exact CPU/RAM on a dedicated node group.
- Pods from two namespaces can still share a node; sharing CPU, I/O, network, or storage backends can impact each other.
- Requests/limits, QoS, scheduler behavior, eviction policies, and capacity planning remain necessary to manage performance.
- Not every resource type or "noisy neighbor" behavior is controlled by ResourceQuota; physical limits of nodes, CNI, CSI, and workloads still apply.

In multi-team environments, quotas are a **capacity governance mechanism**, while execution/performance isolation requires additional controls.

## 8. Secrets, ServiceAccounts, and Storage: Same Namespace Is Not Enough for Safety

### 8.1. Secrets Reside in a Namespace, but Read Access Is Governed by RBAC

A Pod using `env.valueFrom.secretKeyRef` or a Secret volume normally references a Secret **in the same namespace** by name. That organizes resources cleanly, **but does not mean** people or Pods in other namespaces can never access the data:

- Users or ServiceAccounts with appropriate API permissions can read Secrets in another namespace if granted via bindings.
- Actors permitted to create or edit workloads/Pods in a namespace may have indirect paths to access Secrets via Pods they deploy, subject to additional controls.
- Operators/controllers/CSI drivers and system components may require cross-namespace permissions.
- Kubernetes Secrets should not be treated as a strong secret vault merely because they sit inside a namespace. Account for RBAC, encryption at rest, key management policies, and auditing.

### 8.2. Storage Can Include Cluster-Scoped Components

PVCs are namespaced, whereas PVs and StorageClasses are cluster-scoped; storage backends are often managed through shared drivers/controllers. Choosing the right StorageClass, backend permissions, encryption, backups, and reclaim policies are responsibilities **outside the Namespace boundary**.

In particular, deleting a namespace can delete PVCs and trigger PV/volume actions per `reclaimPolicy`, CSI, and backend behavior. **Never use namespace deletion to test security boundaries** when data must be preserved.

### 8.3. ServiceAccount Permissions Are Not Automatically Tied to "Teams"

A ServiceAccount identity has the form `system:serviceaccount:<namespace>:<name>`; this is an identifier, **not an allow or deny rule in itself**. A RoleBinding in another namespace can grant permissions to that identity as shown in the RBAC section.

Workloads that do not need the Kubernetes API should reduce attack surface by disabling automatic token mounting, restricting RBAC, avoiding mounting admin kubeconfigs into Pods, and monitoring creation of broad bindings.

## 9. Hands-On: Two Namespaces Can Still Communicate

This hands-on provides **observable evidence** of namespace boundaries. It requires a lab cluster, permissions to create namespaces/Deployments/Services/Pods/NetworkPolicies, and a working CNI. All resources are created in two dedicated namespaces `team-a` and `team-b`; if these names already hold someone else's data, **change them to your own lab namespace names** across all commands and manifests.

### Step 1 — Create Namespaces and Workloads

```bash
kubectl create namespace team-a
kubectl create namespace team-b

# Web server in team-a
kubectl create deployment web --image=nginx:1.27-alpine -n team-a
kubectl expose deployment web --name=web --port=80 --target-port=80 -n team-a
kubectl rollout status deployment/web -n team-a --timeout=120s

# Client Pod in team-b
kubectl run probe --image=busybox:1.36 --restart=Never \
  -n team-b --command -- sleep 3600
kubectl wait --for=condition=Ready pod/probe -n team-b --timeout=120s
```

By default, `kubectl create deployment` gives created Pods the label `app=web`; verify this:

```bash
kubectl get pods -n team-a --show-labels
kubectl get svc -n team-a -o wide
kubectl get pods -n team-b -o wide
```

### Step 2 — Call the Service from Another Namespace

```bash
kubectl exec -n team-b probe -- nslookup web.team-a.svc.cluster.local
kubectl exec -n team-b probe -- \
  wget -qO- -T 3 http://web.team-a.svc.cluster.local
```

If DNS, CNI, and current network policies permit, `wget` returns the NGINX page content. **The Pod in `team-b` is reaching the Service in `team-a`** despite being in two different namespaces.

If this step fails immediately, do not conclude Kubernetes isolates namespaces by default. Check existing NetworkPolicies, firewall/CNI config, cluster DNS domain, Pod readiness, and EndpointSlices before continuing.

### Step 3 — Add a NetworkPolicy Blocking Ingress

Save the `deny-web-ingress` example from Section 5.1 as `deny-web-ingress.yaml`; verify namespace is `team-a` and selector is `app=web` before applying:

```bash
kubectl apply -f deny-web-ingress.yaml
kubectl get networkpolicy -n team-a
kubectl describe networkpolicy deny-web-ingress -n team-a

# Test connecting from the client in team-b
kubectl exec -n team-b probe -- \
  wget -qO- -T 3 http://web.team-a.svc.cluster.local
```

On a cluster with a NetworkPolicy-enforcing CNI, new HTTP connections from `team-b` to `app=web` Pods will **no longer be permitted** by this ingress-blocking policy, unless **another NetworkPolicy** simultaneously permits that flow. On a CNI that does not enforce NetworkPolicy, the API may accept the YAML while connections still succeed.

That is why **results must be verified with real traffic**. `kubectl get networkpolicy` only proves the object exists in the API.

### Step 4 — Allow `team-b` Controlled Access

Label the `team-b` lab namespace:

```bash
kubectl label namespace team-b security.example.com/web-client=allowed
```

Save the `allow-web-from-approved-namespace` example from Section 5.2 as `allow-web-from-approved-namespace.yaml` and apply it:

```bash
kubectl apply -f allow-web-from-approved-namespace.yaml
kubectl get networkpolicy -n team-a
kubectl exec -n team-b probe -- \
  wget -qO- -T 3 http://web.team-a.svc.cluster.local
```

Assuming only these illustrative policies exist and the CNI enforces properly, TCP/80 traffic from Pods in the labeled namespace is permitted again. The lab demonstrates three states:

| Step | Condition | Expected HTTP Result from `team-b` to `team-a` |
| --- | --- | --- |
| Initial | No policy blocking the flow | Allowed if network stack is normal and no external policy blocks it |
| Blocked | Policy `deny-web-ingress` selects `app=web` | Blocked if CNI enforces and no other policy permits it |
| Selectively opened | Added policy allowing namespaces with the approved label | Allowed on TCP/80 for sources matching the selector |

### Step 5 — Verify RBAC Scope (Optional)

Use the `rbac-cross-ns.yaml` manifest from Section 4 to observe ServiceAccount `team-b/observer` being granted permission to read Pods in `team-a`. This is **separate** from HTTP connectivity: `kubectl auth can-i` passing proves **API** permissions, whereas `wget` outcomes depend on **network** policies.

### Step 6 — Clean Up the Lab

If you created both namespaces yourself and are sure no other data/resources must be kept:

```bash
kubectl delete namespace team-a team-b
```

**Impact warning:** Deleting a namespace can delete all Pods, Services, Secrets, PVCs, and other namespaced objects inside it; volume data may be affected depending on storage reclaim policies. Never run this on a shared namespace. If the namespace must be preserved, delete only the Deployments, Pods, Services, Roles/RoleBindings, and NetworkPolicies created by the lab.

## 10. Multi-Team / Multi-Tenant Design Scenarios

### 10.1. Teams Within the Same Organization, Comparable Trust

Two teams deploy internal apps following the same security practices. Splitting namespaces is useful for separating resource names, per-team RBAC, quotas, network policies, and cost tracking. You still must protect the control plane, nodes, Secrets, CI/CD, and policy updates.

### 10.2. Teams Sharing a Cluster with Different Data Sensitivity

Beyond the controls above, standardize Pod Security Admission, apply appropriate default-deny ingress/egress, service authentication policies, encryption, admission, permissions on modifying namespace labels, and auditing. Consider dedicated node pools, scheduling rules, and suitable storage backends; **`nodeSelector`/taints alone are not a hard security barrier** if an identity can edit Pod/Node specs or if kubelet/runtime is compromised.

### 10.3. Untrusted Tenants or High-Risk Workloads

If one tenant has an incentive to attack another, build a **threat model** across host/kernel, kubelet, CNI/CSI, API server, operators, secrets, and admin permissions. Namespaces plus policies may still be insufficient, even when configured accurately. Evaluate dedicated clusters or stronger infrastructure isolation; the exact choice depends on data regulations, risk tolerance, and operational capacity.

| Scenario | Starting Option to Consider | Acceptance Conditions |
| --- | --- | --- |
| Dev/test within a trusted group | Separate namespaces | Basic RBAC, quotas, clean kubeconfig management and cleanup |
| Multiple production teams in one org | Namespaces + RBAC + CNI NetworkPolicy + Pod Security Admission + quotas | Test enforcement, monitoring, auditing, node and data security |
| Sensitive data or adversarial tenants | Consider separate clusters or strongly isolated infrastructure | Assess threat model, admin rights, shared services, and incident response |

No option automatically eliminates every risk. Security requirements must be validated against **actual policy enforcement**, not merely the existence of Namespace objects.

## 11. Common Misconceptions and How to Verify

| False Assumption | Reality | First Check |
| --- | --- | --- |
| "Creating two namespaces stops Pods from calling each other" | Pod networks can connect across namespaces if CNI/policies permit | Test DNS/HTTP via cross-namespace Service, check NetworkPolicy |
| "Services can only be called by clients in the same namespace" | Service selectors pick same-namespace backends; clients can call across namespaces | `web.team-a.svc.cluster.local` and ingress/egress rules |
| "Users in `team-b` cannot read `team-a` Pods" | Access depends on RBAC, which can be granted across namespaces | `kubectl auth can-i`, RoleBindings, and ClusterRoleBindings |
| "Setting Quotas isolates CPU between two teams" | Quotas cap admission; nodes, kernels, and physical resources can still be shared | `kubectl describe resourcequota`, requests/limits, node usage |
| "Namespace labels are an automatic security barrier" | Labels only take effect when policies/controllers consume them | NetworkPolicy selectors, label edit rights, live traffic tests |
| "A NetworkPolicy object existing means traffic is blocked" | Requires CNI enforcement and matching rules; another policy may allow traffic | CNI docs, live traffic tests from Pods |
| "Secrets inside a namespace are completely private" | RBAC, workload permissions, operators, and storage protection govern access | Secret read rights, Secret mounting, encryption/auditing |
| "PSA `restricted` turns Pods into secure VMs" | PSA validates Pod config at admission; does not replace runtime/node isolation | PSA labels, actual admission behavior, node/CRI hardening |
| "Deleting a namespace leaves zero data behind" | PVCs/PVs/backends have varying reclaim behaviors | Check PVC, PV, StorageClass, and reclaim policy |

### Inspection Workflow for an Active Namespace

Prioritize **read-only** commands before altering any policies:

```bash
kubectl get namespace team-a --show-labels
kubectl describe namespace team-a

kubectl get role,rolebinding -n team-a
kubectl get networkpolicy -n team-a
kubectl get resourcequota,limitrange -n team-a

kubectl get pods,deployments,services -n team-a -o wide
kubectl get endpointslices -n team-a
kubectl auth can-i list pods -n team-a
kubectl auth can-i list secrets -n team-a
```

Interpret results at the proper layer: `get namespace` shows metadata; `get roles` shows local permission objects without revealing ClusterRoleBindings; `get networkpolicy` shows API config without proving enforcement; `kubectl get pods` shows app state without assessing host or storage security.

## 12. Checklist When Designing a Namespace for a New Workload

- [ ] Identify the tenant, namespace owner, data, access requirements, and workload trust level.
- [ ] Define who can `get/list/watch/create/update/delete` resources; review RoleBindings **and** ClusterRoleBindings.
- [ ] Use dedicated ServiceAccounts with least privilege; disable automatic token mounting when workloads do not need the Kubernetes API.
- [ ] Confirm the CNI enforces NetworkPolicy; define appropriate ingress/egress rules and verify with live traffic tests.
- [ ] Apply appropriate Pod Security Admission labels, testing manifests in `warn`/`audit` mode before raising `enforce` on active workloads.
- [ ] Configure requests/limits, ResourceQuota, and LimitRange; monitor node allocatable capacity alongside actual usage.
- [ ] Account for shared nodes, kubelet, CRI, CSI, controllers, API server, and etcd in your threat model.
- [ ] Restrict who can modify namespace labels, policies, taints/affinity, and node security configs.
- [ ] Scope Secret permissions, storage backend access, encryption, and backups/restores as required.
- [ ] Define namespace creation/deletion procedures, PVC lifecycles, and incident response steps for credential exposure or cross-tenant impact.

## Self-Check Questions

1. Are two Pods named `web` in two different namespaces considered duplicate names by the Kubernetes API?
2. Can a Service in `team-a` be called by a client in `team-b` via DNS? What conditions govern this?
3. Why can a RoleBinding in `team-a` grant permissions to a ServiceAccount belonging to `team-b`?
4. When an ingress-blocking policy already exists, how does adding a policy permitting certain sources change the allowed traffic set?
5. Does `ResourceQuota` guarantee Pods from two namespaces run on two separate nodes?
6. Does PSA `enforce=restricted` automatically create a firewall, encrypt Secrets, and isolate Linux kernels for a namespace?
7. When should you consider separate clusters instead of merely dividing namespaces?
8. Why can you not conclude "the network is secured" right after `kubectl get networkpolicy`?

**Hints:** (1) No, names are scoped by namespace and resource type; (2) Yes, depending on CNI, NetworkPolicy, firewalls, and Service/Pod state; (3) A binding grants rights to the named subject within the RoleBinding's scope; (4) Valid policies additively expand allowed flows; (5) No; (6) No; (7) When the threat model or isolation requirements demand stronger infrastructure boundaries; (8) You must confirm CNI enforcement and test live traffic flows.

## Summary

**A Kubernetes namespace organizes API resources in a logical scope; it does not automatically create a complete security isolation boundary.** Two namespaces can share the API server, etcd, scheduler, nodes, runtime, CNI, and storage backend. Pods can communicate across namespaces, and an identity can be granted API permissions beyond the namespace where it was created.

Secure design requires combining **RBAC**, **CNI-enforced NetworkPolicy**, **Pod Security Admission**, **ResourceQuota/LimitRange**, Secret/storage management, and host/control-plane hardening. For low-trust tenants or special data requirements, evaluate cluster/infrastructure boundaries based on a threat model. Verifying each layer via actual API permissions, Pod conditions, network traffic, and recovery tests helps operate workloads safely according to desired-state principles.
