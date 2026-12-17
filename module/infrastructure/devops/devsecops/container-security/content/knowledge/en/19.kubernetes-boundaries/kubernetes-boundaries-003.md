# Kubernetes Namespaces and Isolation Limits Between User Groups

## Learning Objectives and DevSecOps Context

In the **Kubernetes Boundaries** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson focuses on a widely misunderstood concept: **creating two Kubernetes Namespaces does not equate to creating two independent security environments like two virtual machines or two separate clusters**. A Namespace primarily partitions **names and scopes for many Kubernetes API resources**, while serving as an anchor for attaching Roles/RoleBindings, ResourceQuotas, NetworkPolicies, and admission policies. Actual isolation between user groups still depends on **identities, authorization, networking, Pod security, node/kernel, storage, the control plane, and highly privileged controllers**.

Running example: a cluster shared between the **`payments` team** and the **`analytics` team**. Each team manages workloads in a different namespace. If `payments` can only view its own Pods yet NetworkPolicies are not enforced, its applications may still connect to services in `analytics` depending on network topology. If one tenant can create a privileged Pod or mount the node runtime socket, differing Namespaces will not stop impact on the host and co-resident workloads on the same node. If an overly privileged cluster-wide operator is compromised, an attacker can cross both namespaces via the operator's identity.

**Lesson scope:** securing multi-team internal clusters, multi-tenant apps, or partially trusted workloads. Content focuses on **defensive design and verification**, never performing container escapes, never reading real secrets, never mounting Docker/containerd sockets into Pods to test exploitation, and never creating privileged workloads. Labs are strictly for sandbox clusters or platform-approved lab namespaces. Any manifest labeled `DO NOT APPLY` is an analysis scenario only.

After this lesson, you should be able to:

1. Explain accurately **what a Namespace protects and what it does not**, distinguishing cluster-scoped from namespace-scoped resources.
2. Design **least-privilege RBAC and ServiceAccounts** for two teams; recognize indirect permissions via Pod creation, exec, Secret references, RoleBindings, and cluster-wide controllers.
3. Build a **default-deny network** mindset with NetworkPolicy, understanding selectors, additive rule behavior, DNS, CNI, and coverage gaps for `hostNetwork`/node traffic.
4. Use **Pod Security Standards/Admission**, policy-as-code, and image supply-chain controls to stop tenants from crossing Linux/container runtime boundaries.
5. Manage **ResourceQuota, LimitRange, PriorityClass, nodes, storage/PVC/PV/CSI**, and understand their limits against noisy neighbors or node compromise.
6. Decide when a Namespace suffices and when **dedicated node pools, sandboxed runtimes, virtual control planes, or separate clusters** are needed.
7. Practice **cross-checking API permissions, NetworkPolicies, Pod admission, quotas, and Pod runtime configuration** without harming other tenants.
8. Detect cross-namespace misconfigurations, embed controls in CI/GitOps, and establish accurately scoped incident response procedures.

> **Key rule:** a Namespace is an **administrative and authorization unit** for a set of API resources—**not** an independent security sandbox for kernel, node, DNS, storage, or networking. Tenant isolation requires verifying each concrete boundary.

## 1. Mental Model: Control-Plane vs. Data-Plane Isolation

### 1.1. Two Non-Interchangeable Isolation Layers

A Kubernetes cluster has a **control plane** (API server, authentication/authorization, admission, controllers, etcd, scheduler) and a **data plane** (nodes, kubelets, CRI/container runtime, CNI, CSI, Pods, shared network/storage/kernel). In a multi-team model:

- **Control-plane isolation:** can team A read, edit, or delete team B's Kubernetes objects or administer cluster-wide objects? Who can alter Namespace labels, RoleBindings, NetworkPolicies, or webhook policies?
- **Data-plane isolation:** can a process in Pod A open network connections to Pod B, read B's volumes/credentials, exhaust node resources, or break out of its container boundary to control kubelet/runtime on a shared node?

`kubectl get pods -n team-a` only **filters API resources** by Namespace; it creates no firewall preventing Pod A from talking to Pod B. Conversely, a NetworkPolicy may block certain IP packets yet will not stop team A's Kubernetes account from calling `get secrets` in B. **Both** classes of controls are required simultaneously.

```mermaid
flowchart TD
    U1[Payments team: users/CI/service accounts] --> AUTH[API authn and RBAC]
    U2[Analytics team: users/CI/service accounts] --> AUTH
    AUTH --> API[Kubernetes API server, shared control plane]
    API --> NA[Namespace payments: Pods, Services, Secrets, Roles]
    API --> NB[Namespace analytics: Pods, Services, Secrets, Roles]
    API --> GLOBAL[Cluster-scoped: Nodes, CRDs, StorageClasses, ClusterRoles, Webhooks]
    NA --> PA[Payments Pod on shared node]
    NB --> PB[Analytics Pod on shared node]
    PA -. L3/L4 connectivity if policy permits .-> PB
    PA --> KERNEL[Shared node kernel, kubelet, CNI and CRI]
    PB --> KERNEL
    POLICY[NetworkPolicy, PSA, quotas, CSI, identities, node isolation] --> PA
    POLICY --> PB
```

### 1.2. Problems Namespaces Actually Help Solve

Namespaces let multiple teams use identical names for **Services, ConfigMaps, Secrets, and Deployments** in separate API scopes, such as `payments/api` and `analytics/api`. Many policy objects are also namespace-scoped: `Role`, `RoleBinding`, `NetworkPolicy`, `ResourceQuota`, `LimitRange`, and `ServiceAccount`. Separating Namespaces simplifies RBAC scoping, resource management, cost attribution, and per-team policies. **It does not auto-configure those policies:** creating a Namespace by default does not apply strict RBAC, network deny, or quotas.

### 1.3. Things Namespaces Do **Not** Secure Automatically

| Surface | Does a Namespace Help Manage It? | What a Namespace **Does Not** Guarantee Automatically |
| --- | --- | --- |
| Naming and querying API resources | Yes, for many namespace-scoped resource types | Read/write rights per user/SA: requires RBAC/admission |
| Pod-to-Pod IP traffic | Can serve as a selector via Namespace labels | Not a firewall by default; requires CNI + NetworkPolicy |
| Pod user/capabilities/LSM | Can attach PSA policy labels per Namespace | That processes are non-privileged or actually have seccomp enabled |
| Node OS, Linux kernel, kubelet/CRI | Namespaces help organize Pods | Kernel/hardware isolation equivalent to a separate VM/cluster |
| Node CPU/memory/disk | ResourceQuota/LimitRange exist per Namespace | Protection from noisy neighbors or network/disk/kernel DoS |
| Secrets/ServiceAccount tokens | Secrets and SAs are namespaced objects | No indirect reading via Pod creation/exec or broad RBAC |
| PVC/PV/CSI data | PVCs are namespaced with per-app policies | That PVs, StorageClasses, CSI plugins, and backends are isolated/encrypted |
| DNS/Service discovery | Service FQDNs embed the Namespace | That Namespaces hide hostnames from each other |
| Admission webhooks/operators | Can filter by Namespace selectors | That cluster-scoped controllers/CRDs/webhooks respect boundaries |
| Image supply chain | Policies can be scoped by Namespace/SA | Valid OCI publisher, zero CVEs/secrets, or runtime safety |

### 1.4. Different User Models

**Internal multi-team:** two engineering teams inside one organization may share legal trust yet still need clear authorization, preventing accidental deletion or lateral movement after an app RCE. **Multi-customer SaaS:** tenants may not trust one another; namespace-only usually lacks sufficient isolation strength, requiring higher isolation levels. **Untrusted build/PR jobs:** source code may be attacker-controlled, demanding sandboxes, ephemeral nodes/VMs, and zero shared production CI secrets or host sockets. **Shared platform agents:** logging/CNI/CSI operators carry high node/cluster privileges; protect them separately from app tenants and never let apps grant themselves exceptions.

### 1.5. Principal Responsibilities

| Principal | Typically Permitted Actions | Actions Requiring Strict Protection |
| --- | --- | --- |
| Team A application developer | Deploy/view workloads in namespace A per role | ClusterRoleBindings, Namespace labels, admission policies, node access |
| Team A CI/CD release bot | Deploy **approved** images into team A | Signer credentials, broad roles, arbitrary namespace create/patch |
| Team A Pod ServiceAccount | Call specific APIs needed by the app | `get/list secrets`, `create pods`, `pods/exec`, token minting |
| Platform operator | Manage CNI/CSI, quotas, policies, node agents | KMS/host runtime sockets, cluster-scoped RBAC, webhooks/CRDs |
| Security auditor | Read redacted policies/audits/status | Never unintentionally becoming control-plane admin or exposing secrets |

### 1.6. The Term “Namespace” Can Mislead

A **Kubernetes Namespace** (`metadata.namespace`) is completely different from **Linux namespaces** (PID, mount, user, network, IPC, UTS). Linux namespaces are configured by the kernel/runtime for processes; a Kubernetes Namespace is an API resource scope. A Pod in `team-a` **does not automatically get a dedicated Linux kernel or user namespace** just because `metadata.namespace=team-a`; `securityContext`, `RuntimeClass`, and nodes determine the sandbox. Likewise, never equate a **Docker container name/namespace** or a registry repository namespace with a Kubernetes Namespace.

## 2. API Resources: How Namespaced and Cluster-Scoped Differ

### 2.1. Scope Is Defined by the Kubernetes API, Not YAML Names

Many resources take `metadata.namespace`, including Pods, Deployments, StatefulSets, Services, ConfigMaps, Secrets, ServiceAccounts, Roles, RoleBindings, NetworkPolicies, ResourceQuotas, LimitRanges, PVCs, Ingresses, and most workload objects. Yet the `Namespace` object itself is **cluster-scoped**. Resources such as `Node`, `PersistentVolume`, `StorageClass`, `ClusterRole`, `ClusterRoleBinding`, `CustomResourceDefinition`, `ValidatingWebhookConfiguration`, `MutatingWebhookConfiguration`, and `PriorityClass` are also **cluster-scoped**. Custom resources specify `Namespaced` or `Cluster` scope in their CRD; never guess from a CRD's name.

| Common Namespace-Scoped | Common Cluster-Scoped | Risk of Misassigned Permissions |
| --- | --- | --- |
| Pod, Deployment, DaemonSet, Job | Node, Namespace, PersistentVolume | Tenants managing Nodes/PVs/Namespaces can impact outside their team |
| Service, EndpointSlice, ConfigMap, Secret | StorageClass, PriorityClass | Altering storage/scheduling/policies for multiple tenants |
| ServiceAccount, Role, RoleBinding | ClusterRole, ClusterRoleBinding | Granting broad RBAC across namespaces |
| NetworkPolicy, ResourceQuota, LimitRange | CRD definitions and cluster-scoped CR objects | Modifying how resources are defined cluster-wide |
| Ingress, many Gateway API routes when installed | GatewayClass, admission webhooks, APIService | Altering cluster-wide routing, trust, or admission |
| PVC, Job, CronJob, StatefulSet, DaemonSet | CSI drivers/CSINode, RuntimeClass | Affecting storage/kernel/runtime selection |

**Important:** DaemonSet appears in the first column to emphasize that **a DaemonSet object belongs to one Namespace**, even though the Pods it spawns can run **across many nodes**. A resource whose name sounds “cluster-wide” is not necessarily cluster-scoped; check API discovery for your cluster version. Conversely, a `ClusterRole` can hold **rules for namespaced resources** while the `ClusterRole` object itself is cluster-scoped.

### 2.2. Auditing API Discovery Without Reading Private Data

```bash
# READ-ONLY: on an authorized cluster, inspect the API resource catalog.
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false

# Query a specific API group rather than guessing from names.
kubectl api-resources --api-group=rbac.authorization.k8s.io
```

API discovery lists resources served by the API server, including CRDs if installed, yet **does not tell you whether the current user can read or edit individual objects**. Discovery permissions may be restricted, an aggregator might be failing, or a CRD might be installed after your check; if coverage is incomplete, record `INCONCLUSIVE_API_DISCOVERY`. Never run `kubectl get secrets -A` just to confirm Namespace scope; that needlessly pulls sensitive data.

### 2.3. Identical Resource Names Have Distinct Identities

`payments/config` and `analytics/config` are two separate ConfigMaps even with the same name `config`. `namespace/name` is not always sufficient as a durable identity because an object can be deleted and recreated with a **new UID**. When auditing RBAC, secret references, or runtime events, record **cluster ID + namespace + kind/apiVersion + object name + UID + timestamp**. A Pod from team A can be scheduled onto the same node as a Pod from team B; differing object scopes say nothing about kernel sharing.

### 2.4. `default`, `kube-system`, `kube-public`, and `kube-node-lease` Are Not for Tenant Separation

Clusters normally contain system namespaces. Never treat `default` as a dumping ground for experiments where quotas, RBAC, PSA, and NetworkPolicies are forgotten; never grant application developers arbitrary access to `kube-system` or CNI/CSI/admission namespaces. `kube-public` holds resources readable broadly per cluster policy—**never store secrets there**. Namespace names are administrative conventions, not standalone proof of confidentiality.

### 2.5. RBAC on Cluster-Scoped Resources Has No Automatic “Namespace Wrapper”

If a user only holds a `RoleBinding` in namespace A, they cannot automatically edit `Node`, `Namespace`, `ClusterRoleBinding`, or `StorageClass`. However, if a **`ClusterRoleBinding`** grants a broad `ClusterRole` covering Pods/Secrets/Namespaces, its reach spans **all namespaces** and matching cluster-scoped resources. A **`RoleBinding` can reference a `ClusterRole`** to reuse its rules **strictly within the RoleBinding's namespace**; that differs completely from a `ClusterRoleBinding`. Check effective permissions (`SelfSubjectAccessReview` via `kubectl auth can-i`) and RBAC aggregation/role dependencies rather than trusting a role named `viewer`.

### 2.6. CRDs, Operators, and Admission Can Cross Namespace Boundaries

A tenant may only be permitted to create custom resources in namespace A, yet a **cluster-wide operator** watches those objects and creates `ClusterRoleBindings`, node resources, or cloud infra. Unless the operator validates subject ownership, namespaces, and scopes, an “allowed” CR can indirectly trigger actions **outside the tenant's privileges**. Evaluate the **actual effect of custom resources/fields**, the operator ServiceAccount's permissions, webhook validation/authorization, and reconciliation constraints. This is a **confused-deputy** problem that separate namespaces alone cannot solve.

## 3. RBAC: Privilege Boundaries for Users, Groups, and ServiceAccounts

### 3.1. Authentication, Authorization, and Admission Answer Three Different Questions

Kubernetes **authentication** determines who the principal is (OIDC user/group, certificate, ServiceAccount token...); **authorization** (RBAC/ABAC/webhook or multiple authorizers) decides whether that principal may perform **a verb on a resource/subresource within a scope**; **admission** validates/mutates requests against policies after authorization for supported operations. An authenticated principal does not automatically gain rights in another namespace. A request allowed by RBAC can still be rejected by **Pod Security Admission, ValidatingAdmissionPolicy, or webhooks**; an admitted request does not guarantee network isolation.

### 3.2. Creating a Read-Only Role Scoped to One Namespace

Suppose the `payments` team needs to view Pods/Deployments and read Pod logs in `payments`, **without reading Secret values** or creating/deleting containers:

```yaml
# Example in namespace payments-lab; create only with lab owner approval.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-observer
  namespace: payments-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

`pods/log` is a **subresource** with its own RBAC rule. `get pods/log` can still expose **tokens/PII** if an app accidentally logs secrets; never treat it as harmless. Never add `list secrets`, `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers`, `serviceaccounts/token`, or `create pods` to a read-only role just because developers miss debugging commands. Each of those expands blast radius depending on Pods, SAs, and active policies.

### 3.3. RoleBindings Must Bind the Right Identity and Namespace

```yaml
# Lab subject ServiceAccount: payments-lab/observer-bot.
# The ServiceAccount must be created/provisioned separately in that namespace.
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer-bot-can-view
  namespace: payments-lab
subjects:
  - kind: ServiceAccount
    name: observer-bot
    namespace: payments-lab
roleRef:
  kind: Role
  name: workload-observer
  apiGroup: rbac.authorization.k8s.io
```

This example **does not** automatically create the ServiceAccount or a token; the RoleBinding applies only when the exact subject matches. A RoleBinding in `payments-lab` can syntactically bind a subject from another namespace, which **can open access outside the tenant**. Verify all `subjects[].kind/name/namespace` and `roleRef`, and prevent tenants from swapping RoleBindings to broader roles via `escalate`/`bind` or improper delegation.

### 3.4. `RoleBinding` and `ClusterRoleBinding` Are Not Equivalent

| Rule / Binding | Typical Effect | Security Question |
| --- | --- | --- |
| `Role` + `RoleBinding` in A | Grants rights over A-scoped resources per role | Who can edit Roles/Bindings in A? Does the subject belong to A? |
| `ClusterRole` + `RoleBinding` in A | Reuses ClusterRole rules for namespaced resources in A | Ensure it is not mistaken for cluster-wide; inspect actual rules |
| `ClusterRole` + `ClusterRoleBinding` | Grants ClusterRole permissions across the cluster/matching scopes | Does it grant secrets/pods/nodes/webhooks/CRDs across namespaces? |
| Aggregated `ClusterRole` | Rules can be aggregated dynamically via labels | Permissions can grow when cluster roles or labels change |

A default `ClusterRole` named `view` is often provided by Kubernetes, yet **its effective rules depend on live aggregation and config**—never assume it can never read sensitive data. Inspect with `kubectl describe clusterrole ...` from a trusted auditor, and never grant cluster-scoped rights merely because a role name sounds read-only.

### 3.5. Never Treat Denied `kubectl get` as Proof All Verbs Are Denied

A user denied `get secrets` in namespace B might still hold `create pods` in B, or `create pods/exec`/`pods/ephemeralcontainers` on a Pod whose SA can read Secrets. That is an **indirect path** to include in your threat model: ability to run code, mount volumes, or pick SAs in another environment can yield far greater access than a direct `get`. Never design tenant RBAC from a single probe and conclude boundaries cannot be crossed.

### 3.6. Subresources and Sensitive Verbs

| Subresource / Permission | Why It Requires Review |
| --- | --- |
| `pods/exec` / `pods/attach` | Runs commands or interacts inside a Pod with its identity and mounted secrets; `create` is typically needed for exec POST |
| `pods/portforward` | Reaches unexposed Pod services via API tunneling |
| `pods/ephemeralcontainers` | Injects debug containers, increasing process/file exposure depending on runtime/spec |
| `serviceaccounts/token` | Requests new tokens with custom audience/TTL subject to API/permission controls |
| `secrets` `get`/`list`/`watch` | Exposes secret data via the API, unlike seeing only names/metadata |
| `roles`/`rolebindings`/`clusterrolebindings` mutations | Can expand privileges if `escalate`/`bind` safeguards and approvals are missing |
| `pods` create/update, controller template updates | Controls workloads, choosing SA, volumes, images, and runtime within policy limits |
| `certificatesigningrequests`/`tokenreviews`/`subjectaccessreviews` | Affects identity/authorization workflows per API rights; requires specific review |

Different API clients use GET/WebSocket or POST for exec/portforward depending on Kubernetes version, so blocking policies must check **all effective verbs and subresources**, not just one CLI pattern. Never test by running `exec` into someone else's Pod in production: use `kubectl auth can-i` or an authorized `SelfSubjectAccessReview`, plus negative tests on benign lab Pods.

### 3.7. Check RBAC by *Exact Principal and Action*, Not by Role Name

```bash
# READ-ONLY, using a kubeconfig authorized for auditing.
kubectl auth can-i get pods -n payments-lab
kubectl auth can-i get pods -n analytics-lab
kubectl auth can-i get secrets -n analytics-lab
kubectl auth can-i create pods -n analytics-lab
kubectl auth can-i create pods/exec -n analytics-lab

# Only a trusted auditor with impersonate rights should run --as.
# If Forbidden appears due to missing impersonate rights, DO NOT treat it as
# proof that the real ServiceAccount cannot read Pods.
kubectl auth can-i get pods -n payments-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
```

These commands evaluate **authorization at query time** without creating Pods or reading Secret contents. `yes`/`no` answers depend on using the **exact Kubernetes context** and active authorizers; a `no` for `get secrets` **does not prove** the user lacks `list`, `watch`, `create pods`, or another path. Also check egress and API authentication if the threat model covers compromised service identities.

### 3.8. User Groups and ServiceAccount Identities Are Distinct Principals

An OIDC user in group `platform-payments` might hold a RoleBinding while the Pod's ServiceAccount `payments-api` holds completely different permissions. Never bind a team's ClusterRoleBinding carelessly to **`system:serviceaccounts`** or `system:authenticated`: those system groups span far beyond one team. Both user/CI credentials and Pod tokens need expirations/rotation, owners, issuers, and revocation paths; shared static kubeconfigs defeat individual auditing.

### 3.9. `bind`/`escalate` Protections Are Insufficient if Arbitrary Pod Creation Is Allowed

Kubernetes blocks directly creating Roles/RoleBindings above your current rights unless holding special permissions like `escalate` or `bind`. However, a user allowed to **create Pods** in a namespace already containing a high-privilege ServiceAccount or sensitive Secret has an indirect escalation path **outside editing RBAC objects**. Therefore, delegated self-service models must evaluate **who can create/select ServiceAccounts, who can create/edit Pod templates, secret references, and admission policies together**.

## 4. ServiceAccounts and Secrets: Namespace Scope Does Not Isolate Identity

### 4.1. A ServiceAccount Identity Includes Its Namespace, Yet RBAC Decides Its Scope

A ServiceAccount is identified as `system:serviceaccount:<namespace>:<name>`. Two namespaces both having an SA named `app` remain **two distinct principals** with separate tokens and bindings. Yet if a ClusterRoleBinding grants `list pods` or `get secrets` cluster-wide to A's SA, its token can call the API targeting B. Placing an SA in A **does not confine** its rights to A when RBAC grants broader scope.

```yaml
# Lab: dedicated ServiceAccount for an app, disabling token automount by default.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-api
  namespace: payments-lab
automountServiceAccountToken: false
```

Setting `automountServiceAccountToken: false` helps apps **not needing the Kubernetes API**, yet does not prove the Pod holds no other credentials (cloud workload identity, mounted Secrets, sidecars, remote API tokens). If the PodSpec sets this field, the PodSpec overrides the ServiceAccount setting per Kubernetes semantics; inspect the **effective PodSpec**, not just the SA object.

### 4.2. Projected Short-Lived Tokens Should Be the Default When API Access Is Needed

In modern Kubernetes, kubelet uses **TokenRequest and projected ServiceAccount tokens** with bounded audience, expiry, and object binding instead of legacy long-lived Secret tokens. When a workload needs the API, use supported audiences/TTLs, narrow SAs, tight RBAC, and managed rotation. **Never extract tokens to stdout, CI logs, or ConfigMaps.** Documentation should explain the concept rather than running `kubectl create token` just to send tokens across namespaces.

### 4.3. Why `create Pod` Can Break Secret Separation

If team A can create **arbitrary Pods** in namespace A, they can pick Secret references or ServiceAccounts in that namespace within admission limits. Kubernetes warns that Pod management rights can allow reading Secrets **even when the principal lacks `get secrets` via the API**, or using a higher-privilege SA's token. Hence **“Team A cannot `get` Secret A2” is insufficient** if team A can run arbitrary code in the namespace holding A2. Separate workloads by **trust tier**, restrict privileged Pod creation, and never co-locate sensitive admin credentials with untrusted build jobs.

Bad example: `payments-lab` hosts both `payments-api` and an **untrusted PR runner**. Sharing a Namespace does not make it safe for the PR runner to share access to every Secret and ServiceAccount in that Namespace. Move the PR runner to a separate namespace/node/sandbox, keep CI release keys isolated, block choosing privileged SAs, and enforce Pod policies at admission.

### 4.4. Do Not Assume Secrets in Namespace A Can Simply Mount in B, Nor That External Syncs Are Impossible

Standard Pod `secret.secretName` volumes reference Secrets **in the same Namespace as the Pod**; a Pod in B cannot simply write `secretName: payments-db` to mount a namespaced Secret from A. However, **cross-namespace IAM/RBAC permissions**, **external secret operators**, **CSI secret providers**, GitOps generators, webhook injectors, or service APIs can copy or distribute secret material into B per configuration. **Direct API/storage Secret scoping and credential distribution architecture are different**; audit intermediary controllers and permissions.

### 4.5. Avoid Using the `default` ServiceAccount for Every App

Kubernetes creates a `default` SA per namespace by default, yet apps requiring permissions should not rely on it casually. Separate SAs: frontends needing no K8s API (`automount: false`), internal controllers with RBAC scoped by `resourceNames`/verbs/namespace, CI deploy bots permitted to update controllers without reading all Secrets, and metrics agents scoped strictly to logs/metrics. RoleBindings must point to exact identities rather than binding a broad ClusterRoleBinding to `default` across many namespaces.

### 4.6. Log, Exec, and Port-Forward Rights Can Act as Exfiltration Channels

A `pods/log` Role, `pods/exec` grant, or `pods/portforward` is not harmless metadata viewing. Logs can accidentally contain tokens; `exec`/`attach` can read Pod files and environments; `portforward` can expose internal services directly to the API client. Review **access logs, RBAC subresources, break-glass workflows, egress constraints, and token revocation**. In multi-tenant clusters, never hand out cluster-wide debug permissions just because ops needs to fix one Pod.

### 4.7. When Is a Namespace Insufficient for Secret Isolation?

If a tenant is genuinely untrusted and executes their own code, sharing the node/kernel, cluster admission/operators, or storage backends can leave cross-tenant paths open despite narrow SA RBAC. Use **namespace + Restricted PSA + scoped service identity + NetworkPolicy + per-tenant PVC/encryption** as a baseline; escalate to **dedicated nodes, VM sandboxes, or separate clusters** when handling regulated data, hostile users, or unacceptable blast radius.

## 5. Networking Between Namespaces: Without Policies, Traffic Often Flows Freely

### 5.1. A Kubernetes Namespace Does Not Create a Network Firewall

Kubernetes Pods typically have routable cluster IPs; an application in A can connect to a Service/Pod in B **unless CNI/network/firewalls block it**. Even if team A is denied `get pods`/`get services` in B by RBAC, they can still discover targets via DNS, app configs, logs, or traffic observations. **Lacking API read permissions does not block TCP/UDP connections.** Network segmentation must therefore be built independently via NetworkPolicy/CNI, service mesh/gateway identities, and matching API authorization.

### 5.2. NetworkPolicy Is an Additive L3/L4 Allow-List

`NetworkPolicy` is a **namespaced** object selecting Pods in its own namespace via `spec.podSelector`. For selected Pods, the policy constrains `Ingress`/`Egress` per its rules. Allow rules from **multiple NetworkPolicies are additive**; standard NetworkPolicy has no priority `deny` rule overriding an overly broad allow policy. A TCP connection between A and B succeeds only when **both source egress** and **destination ingress** allow it (where those directions are isolated); if either side blocks it, the connection fails.

### 5.3. A `default-deny` NetworkPolicy for One Namespace

```yaml
# LAB/Baseline: blocks ingress and egress for all selected Pods in the namespace.
# DO NOT APPLY to production without establishing DNS/dependency exceptions first.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: payments-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

`podSelector: {}` at policy **`spec` level** selects **all Pods in the policy's own namespace**; this is the standard syntax for default deny. Yet if the cluster CNI **does not support NetworkPolicy**, the object exists while traffic flows unfiltered. If the namespace also holds an `allow-all-egress` policy, default-deny egress protection is widened by that policy. Never treat `default-deny` as a magic namespace isolation flag.

### 5.4. Distinguishing `podSelector` and `namespaceSelector`

```yaml
# Policy illustration in payments-lab:
# ALLOW traffic to app=api from Pods with role=approved-client
# inside namespaces labeled security.example.com/tenant=payments.
# DO NOT APPLY verbatim until labels and ports are verified.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-approved-clients
  namespace: payments-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              security.example.com/tenant: payments
          podSelector:
            matchLabels:
              role: approved-client
      ports:
        - protocol: TCP
          port: 8080
```

**One `from` element** containing both `namespaceSelector` **and** `podSelector` means **AND**: Pods labeled `role=approved-client` inside namespaces matching the selector. Two separate list items under `from` mean **OR**, potentially opening access to **every Pod in a namespace** or matching Pods far more broadly than intended. This YAML indentation mistake is a very real source of cross-tenant exposure. Also, `namespaceSelector: {}` inside `from`/`to` selects **all namespaces**, unlike `spec.podSelector: {}` at policy scope; review each field by its exact position.

### 5.5. Default-Deny Egress Can Also Break DNS, Metrics, and Dependencies

Pods need DNS to CoreDNS/`kube-dns`, API gateways, databases, or observability services. Under `default-deny` egress, UDP/TCP port 53 DNS is also blocked until explicitly allowed. A sound baseline adds **allow DNS strictly to the real resolver namespace/pod labels**, then allows **minimal** destinations per workload. **Never open `0.0.0.0/0` or `egress: [{}]` just to “fix DNS”**; doing so undermines tenant isolation. Depending on CNI/NAT/kube-proxy/NodeLocal DNS, target labels or Service IPs vary; inspect your cluster and test.

### 5.6. Cross-Namespace DNS Names Do Not Grant Connection Rights

Kubernetes Services have FQDNs such as `service.namespace.svc.<cluster-domain>` (commonly `cluster.local`, though configurable). Default CoreDNS can resolve services in other namespaces even when network policies block traffic. This can constitute **information disclosure** if tenants must hide service topology; evaluate per-tenant DNS policies or CoreDNS controls per platform. Still, **a successful DNS query** does not prove TCP connectivity is allowed, and **blocking DNS** does not replace firewalls or network identity controls.

### 5.7. Connections Can Still Take Multiple Network Paths

Kubernetes ClusterIP Services, headless Services, EndpointSlices, ExternalName, LoadBalancers, NodePorts, and Ingress/Gateway/mesh follow different forwarding paths. A default-deny Pod policy does not necessarily govern **node-originated traffic, `hostNetwork` traffic, API-server proxy/port-forward, or post-SNAT outbound flows** the same way as pure Pod-IP traffic. In particular, `hostNetwork` behavior depends on CNI; some implementations treat `hostNetwork` traffic as node IP and skip namespace selectors. Test **every path actually usable by tenants**.

### 5.8. NetworkPolicy Does Not Replace TLS/mTLS or L7 Authorization

Standard NetworkPolicy expresses L3/L4 TCP/UDP (and SCTP where supported)—it does not authorize HTTP routes, methods, or tokens, nor encrypt Pod-to-Pod traffic. If `payments` must call `analytics` on an approved API, enforce **application authentication/authorization**, TLS/mTLS, or an identity-aware service mesh/gateway with scoped policies; NetworkPolicy merely permits packets to reach the destination port/service. Reaching port 443 does not mean every HTTP request should succeed.

### 5.9. CNI Implementations and Non-Guaranteed Cases

- If the CNI does not implement NetworkPolicy, the API accepts the YAML object yet **nothing is enforced**.
- For ICMP/ARP/non-TCP/UDP/SCTP, standard NetworkPolicy behavior can **vary inconsistently** across implementations.
- Source/destination IPs seen after NAT/Service translation may differ from reviewer assumptions when using `ipBlock`.
- Traffic from the **hosting node** to a Pod and `hostNetwork` follow special semantics; Pod policies do not isolate the node.
- Updating policies may **not immediately close already-established connections**, depending on CNI/conntrack; test with **new connections** and check TTLs.
- Identical DNS/service names can exist across namespaces; destination verification must inspect managed service endpoints and labels.

### 5.10. Why Namespace Labels Become Security Assets

If a network policy trusts namespaces labeled `security.example.com/tenant=payments` yet `analytics` developers can **patch Namespace labels**, they could relabel their namespace to impersonate Payments against that selector. `Namespace` is **cluster-scoped**, so editing these labels must be tightly controlled by platform RBAC/admission; labels tied to trust/authorization need **protected ownership**. Similarly, principals allowed to edit Pod labels can influence `podSelector` matches; RBAC read limits alone cannot protect network identity if tenants can self-apply `role=approved-client` trusted blindly by policy.

## 6. Designing Multi-Team NetworkPolicies: Default Deny, DNS, and Two-Sided Exceptions

### 6.1. Define Exact Connectivity Goals Before Writing Policy

Suppose two test namespaces exist: `payments-lab` and `analytics-lab`. `payments-lab` runs `app=payments-client`; `analytics-lab` runs `app=analytics-api` listening on **TCP/8080**. Goal: the Payments client can call the Analytics API **strictly on that port**, while other Pods in Payments or any third Namespace cannot reach it; both namespaces default-deny all undeclared traffic. The Analytics server must still enforce **application authentication** alongside NetworkPolicy.

**Mandatory prerequisites before testing:** CNI confirmed to support NetworkPolicy; `app` labels governed with no unintended `allow-all` policy; sample images **team-approved**; CoreDNS path known; lab namespaces **contain zero production workloads**. If the CNI lacks enforcement, the API server still accepts NetworkPolicy YAML—**never mark isolation PASS**.

### 6.2. Two-Way Default Deny per Namespace

```yaml
# LAB MATERIAL: namespace payments-lab.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: payments-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
---
# LAB MATERIAL: namespace analytics-lab.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: analytics-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Omitted `ingress: []`/`egress: []` are unnecessary once `policyTypes` are declared with no allow rules, though intent should be unit-tested via policy parsers and live CNI. If other policies in the namespace select a Pod with broader allows, **default-deny does not override them**; audit the cumulative policy set. Default deny **can block DNS**, probes/metrics, and unintended service dependencies—never enable in prod without auditing all flows and a rollback plan.

### 6.3. Allow Source Egress and Target Ingress by Exact Peers

```yaml
# Only app=payments-client in payments-lab can egress to
# app=analytics-api in analytics-lab on TCP/8080.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-to-analytics-egress
  namespace: payments-lab
spec:
  podSelector:
    matchLabels:
      app: payments-client
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: analytics-lab
          podSelector:
            matchLabels:
              app: analytics-api
      ports:
        - {protocol: TCP, port: 8080}
---
# Accept ingress only from app=payments-client in payments-lab.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-payments-ingress
  namespace: analytics-lab
spec:
  podSelector:
    matchLabels:
      app: analytics-api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: payments-lab
          podSelector:
            matchLabels:
              app: payments-client
      ports:
        - {protocol: TCP, port: 8080}
```

The `kubernetes.io/metadata.name` label is automatically populated by Kubernetes in supported (modern) versions and reflects the namespace name; prefer it or a platform-protected tenant label over untrusted self-declared labels. **Both egress and ingress directions are required** when both sides enforce default-deny. Never use `namespaceSelector: {}` or split `namespaceSelector`/`podSelector` into two list entries just to stop a request timeout—that can open connections to unintended namespaces and Pods.

### 6.4. DNS Egress Needs a Dedicated Policy Matched to Real Labels

```yaml
# LAB-ONLY PATTERN: verify CoreDNS labels in your cluster before applying.
# DO NOT assume "k8s-app: kube-dns" or UDP-only covers every cluster.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: payments-lab
spec:
  podSelector: {}
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - {protocol: UDP, port: 53}
        - {protocol: TCP, port: 53}
```

If `analytics-lab` also runs clients needing DNS, create a **matching policy in `analytics-lab`**—do not assume a policy in `payments-lab` covers both namespaces. On clusters using NodeLocal DNSCache, mesh DNS proxies, or CoreDNS with different labels, this rule may not work; ask platform owners for the **actual DNS target** and test both UDP and TCP 53. An `ipBlock` rule targeting the DNS Service IP can behave unexpectedly under kube-proxy/NAT/CNI, so never copy blindly from a blog and trust it unconditionally.

### 6.5. Allowed Network Path Does Not Mean Target API Authorizes the Request

Once NetworkPolicy allows traffic from Payments to Analytics, the Analytics server must still verify **caller identity, JWT/mTLS, tenant ID scope, HTTP method/resource authorization, and rate limits**. If the Analytics API accepts one shared token across all teams, broken authorization can still leak data despite proper egress/ingress rules. Conversely, blocked traffic may stem from NetworkPolicy, CNI outage, DNS, or service health; a single `timeout` does not pinpoint the cause.

### 6.6. Design Negative Tests Around Live Paths, Not YAML Status

| Case | Source | Destination | Expected |
| --- | --- | --- | --- |
| `NET-01` | `payments-client` / `payments-lab` | `analytics-api`:8080 | **ALLOW** at L3/L4 if app/Service is ready |
| `NET-02` | Payments Pod lacking client label | `analytics-api`:8080 | **DENY** by ingress/egress network policies |
| `NET-03` | Unauthorized third-namespace Pod | `analytics-api`:8080 | **DENY** by target ingress |
| `NET-04` | `payments-client` | `analytics-api`:9090 | **DENY** if no other policy opens that port |
| `NET-05` | `payments-client` | Allowed DNS | DNS lookup succeeds if endpoint policy matches |
| `NET-06` | Pod selected by another allow-all egress | Out-of-policy target | May **ALLOW**: audit cumulative policies, never assume deny |
| `NET-07` | `hostNetwork` Pod | Protected peer | **CNI-DEPENDENT**: do not assume NetworkPolicy protects |
| `NET-08` | Node hosting the Pod | Pod on same node | Node traffic has exceptions; verify platform protections |

**Expected vs. observed:** without a live benign HTTP server/Service in the lab, `connection refused` cannot prove policy denial—it may just mean **no process is listening on that port**. Use an endpoint returning 200 when permitted, inspect events/logs/CNI flow denials, and test from **the same type of source Pod**. Keep probes benign (`GET` health/echo); never send SSRF, exfiltration, or privileged network-scan payloads.

### 6.7. NetworkPolicy Does Not Govern Node Control-Plane Interfaces

A Pod can talk to kubelet/node APIs or use UNIX socket mounts that standard NetworkPolicy does not treat as Pod-IP→Pod-IP flows. Protect those endpoints with **API authn/authz, host firewalls/CNI host policies, mTLS/port exposure controls, PSA, and zero `hostPath`/`hostNetwork`**; a namespace `default-deny` policy will not stop a rootful Docker socket if a Pod still mounts it. Advanced CNIs offer **host policies and L7/FQDN policies**, which are extensions whose versions and semantics must be verified.

### 6.8. Tenant Network Policies Must Be Separated from Label Editing Rights

If tenants can edit `metadata.labels` on Pods/Namespaces that govern network allowlists, those labels become **authorization claims** and must be protected. Use platform-protected namespace labels, dedicated ServiceAccounts, admission validation blocking spoofing of `role=payments-api`, and service-mesh mTLS identities. Audit **which actors can update Pod labels, Namespace labels, NetworkPolicies, and Gateway/mesh policies**; if team A can edit NetworkPolicies in namespace A, they can **open their own egress** unless the organization enforces cluster/CNI-layer policies tenants cannot edit.

## 7. Pod Security Standards and Admission: Limiting Kernel/Host Rights Across Tenants

### 7.1. Creating a Namespace Does Not Enable `restricted` Pod Security by Default

Kubernetes defines **Pod Security Standards (PSS)** at levels `Privileged`, `Baseline`, and `Restricted`; **Pod Security Admission (PSA)** is the built-in admission controller enforcing PSS. `restricted` is a strong baseline for most app workloads, restricting privilege escalation, host namespaces, `hostPath`, capabilities, seccomp/non-root, and volume types per policy version. `baseline` blocks clear escalation paths with fewer constraints; `privileged` is minimally restricted and never a badge of workload safety.

### 7.2. Namespace Labels `enforce`, `warn`, and `audit` Differ

```yaml
# Fresh lab namespace; apply only with platform owner permission.
# 'latest' shifts with Kubernetes versions: production should pin
# an approved QA'd PSS minor version with an upgrade plan.
apiVersion: v1
kind: Namespace
metadata:
  name: payments-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
    security.example.com/tenant: payments
```

`enforce` **rejects violating Pod creation requests**; `warn` warns the caller; `audit` adds audit annotations without blocking. **`enforce` does not reject Deployment/Job objects at submission**—controllers fail later when trying to spawn Pods, while PSA `warn`/`audit` inspect workload templates to warn early. Therefore CI must validate templates and SREs must watch ReplicaSet events. To verify coverage, inspect **PSA config defaults and exemptions**, not solely existing labels.

### 7.3. Example Pod with `securityContext` Matching `restricted`

```yaml
# READ/STATIC FIXTURE: image digest not pinned; do not use verbatim in prod.
apiVersion: v1
kind: Pod
metadata:
  name: secure-worker-example
  namespace: payments-lab
  labels:
    app: secure-worker
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

This is a **lab sample Pod**, proving neither that `busybox:1.36` is approved nor CVE-free at release time. Production requires **OCI digest + signer/issuer/policy/scan/SBOM** plus functional testing. `readOnlyRootFilesystem` is extra hardening and should not be claimed mandatory in every PSS Restricted version. With `runAsUser: 10001`, the image/command must support non-root UIDs; if the Pod fails to start, fix compatibility rather than stripping `securityContext`.

### 7.4. PSS Baseline/Restricted Protects **Pod Fields**, Not API/Routing/Data

A Pod free of `privileged`, `hostPID`, `hostIPC`, `hostNetwork`, and `hostPath` with proper seccomp/caps can still **run app code with RCE**, call allowed network endpoints, exfiltrate granted SA secrets, or overload another tenant's database. PSA does not enforce **NetworkPolicy, Secret namespace ownership, RBAC, resource quotas, image signing, or storage encryption**. Those controls must be deployed and verified separately.

### 7.5. `enforce` Applies Only Within Admission Scope and Timing

Pods created before enabling `enforce: restricted` can **keep running** until lifecycle/reconciliation changes; PSA does not automatically delete pre-existing violating Pods. Exemptions can be configured by **usernames, runtimeClasses, or namespaces** on the API server; an exempted request bypasses enforce/warn/audit. **Never let app developers or compromised controllers pick an exempt RuntimeClass/Namespace** that opens a bypass. Protect namespace label edits and PSA configs, and check existing Pods via runtime inventory.

### 7.6. Never Treat Privileged Namespaces as “Where Anything Goes”

`kube-system` or CNI/CSI agent namespaces may need high node privileges. App users must never have permission to create Pods in privileged namespaces or flip `pod-security.kubernetes.io/enforce` to `privileged`. Node agents like CSI, logging, and kernel security daemons need **dedicated namespaces + ServiceAccounts + image signers + node scope + exact mounts/capabilities + auditing + owners**. An exception for a system agent must never be shared with tenant A/B Pods.

### 7.7. PSA Does Not Verify Image Trust or Custom Policies

PSS Restricted does not verify an image came from a trusted registry/workflow, pass CVE/secret scanners or SBOMs, or stop an app from faking a `release-approved` label. Enforce **image digest pinning + signature/provenance verification** via CI and an appropriate admission policy engine (Kyverno, Sigstore Policy Controller, or equivalent), verifying **schemas, versions, identities, and registry scopes**. Even a valid signature from an unauthorized signer must be rejected by policy.

### 7.8. Starting with `warn`/`audit` Helps, but Do Not Stop There

Organizations often roll out `warn`/`audit` first to surface non-compliant legacy manifests, then switch app namespaces to `enforce`. Leaving `warn` only leaves the risk open; set **deadlines, owners, remediation tests, and proof that policy blocks violations**. Switching to `enforce` can break controllers spawning non-compliant Pods, so canary with a workload inventory and rollback plan rather than flipping it blindly cluster-wide.

## 8. ResourceQuota, LimitRange, and Fair Resource Sharing Between Groups

### 8.1. Namespaces Do Not Automatically Give Tenants “CPU/RAM Quotas”

Physical node resources are shared across Pods from multiple namespaces. `ResourceQuota` caps **aggregate requests/limits and object counts** in a namespace when the admission plugin is enabled; `LimitRange` sets **min/max/defaults** per Pod/container/PVC. Without them, a tenant can spawn excessive Pods or requests, pressuring the scheduler, etcd, IPAM, and nodes. Yet ResourceQuota **does not isolate network bandwidth, kernel vulnerabilities, GPU drivers, or I/O noisy neighbors**.

### 8.2. ResourceQuota Example for a Lab Namespace

```yaml
# Adapt to lab cluster needs; DO NOT apply verbatim to production.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: tenant-budget
  namespace: payments-lab
spec:
  hard:
    pods: "12"
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
    requests.storage: 20Gi
    persistentvolumeclaims: "4"
    count/configmaps: "30"
    count/secrets: "20"
```

A CPU request quota of `2` caps total counted Pod requested CPU (per ResourceQuota semantics); limit quotas work similarly. When a quota tracks requests/limits, Pods omitting them may be rejected at admission unless defaulted by a LimitRange. `pods` quota counts non-terminal Pods per semantics; object/request counts can spike during controller rollouts. **A quota higher than cluster node capacity does not guarantee the scheduler will find room.**

### 8.3. LimitRange Example for Sensible Defaults/Min/Max

```yaml
# Container defaults for lab; app capacity planning must be measured separately.
apiVersion: v1
kind: LimitRange
metadata:
  name: tenant-container-bounds
  namespace: payments-lab
spec:
  limits:
    - type: Container
      min: {cpu: 25m, memory: 16Mi}
      max: {cpu: "1", memory: 512Mi}
      defaultRequest: {cpu: 50m, memory: 32Mi}
      default: {cpu: 250m, memory: 128Mi}
```

If an app needs more RAM/CPU than `max` in the lab, its Pod is rejected; **never remove the namespace quota** to fix one app. Measure actual needs, set sensible requests/limits, and account for autoscaling/rollout surge before adjusting budgets. `LimitRange` injects defaults at admission and does not retroactively alter **pre-existing Pods**; inspect persisted PodSpecs/live cgroups when needed.

### 8.4. CPU Throttling and Memory OOM Are Different Phenomena

CPU limits enforce CFS quota/throttling via cgroups; memory limits trigger OOM kills if exceeded. CPU requests affect scheduling/relative shares; memory requests affect scheduling/eviction QoS. **Never cite `kubectl top` below limit as proof quotas are configured right**, and never cite `requests=limits` as proof all noisy-neighbor risks are gone. Node disk, networking, kernel memory, PIDs, file descriptors, and storage backends still have shared limits and contention.

### 8.5. `PriorityClass` and Preemption Can Affect Other Tenants

`PriorityClass` is **cluster-scoped**; workloads permitted high priority can preempt lower-priority Pods per configuration. If team A can freely set `priorityClassName` to a high class or spawn high-priority Pods via controllers, CPU/RAM quotas alone may not protect team B's availability. Restrict privileged/high PriorityClasses via admission/RBAC/ResourceQuota scopes, and separate node pools if SLO tiers differ.

### 8.6. Cross-Namespace Affinity/Anti-Affinity Can Affect Scheduling

Pod affinity/anti-affinity places workloads onto shared or separate nodes; a broad `namespaceSelector` anti-affinity rule can **block scheduling of workloads in other namespaces**, creating scheduler noisy-neighbor effects. Kubernetes offers the `CrossNamespacePodAffinity` ResourceQuota scope to restrict cross-namespace affinity terms per admin config. Never let tenants freely edit Pod/Node scheduling labels when strong boundaries are needed; audit `topologyKey`, scheduling constraints, admission policies, and cluster capacity.

### 8.7. LimitRange/ResourceQuota Do Not Stop Network or Control-Plane DoS

A Pod with tiny CPU limits can still flood a **shared API gateway, DNS, database, or the Kubernetes API server**, or exhaust IPs/ports if quotas omit them. Layer rate limits, APF (API Priority and Fairness), admission object counts, service quotas, NetworkPolicy, and independent metrics. ResourceQuota is a **fairness** tool, not a hard isolation guarantee across every cluster resource.

### 8.8. Checking Quotas Without Generating Real Load

```bash
# Read-only: avoid spawning many Pods or stress tests on real clusters.
kubectl -n payments-lab get resourcequota
kubectl -n payments-lab describe resourcequota tenant-budget
kubectl -n payments-lab get limitrange

# Inspect scheduling/resources when authorized.
kubectl -n payments-lab get pods -o json \
  | jq '[.items[] | {name: .metadata.name,
                     phase: .status.phase,
                     containers: [.spec.containers[] |
                       {name,requests: .resources.requests,
                        limits: .resources.limits}]}]'
```

`Used`/`Hard` values from ResourceQuota are **point-in-time observations**, not per-second CPU usage. If the API denies viewing quotas/Pods, never assume the namespace is unbounded; record `QUOTA_NOT_VERIFIED` and request an authorized audit channel. **Never run `stress-ng` or Pod floods** to test quotas in production; use `dry-run=server` with a single over-quota fixture in a sandbox for negative testing.

## 9. Node/Kernel Boundaries: What a Namespace Cannot Protect Alone

### 9.1. Pods from Two Tenants Can Share the Same Linux Kernel

On standard Linux worker nodes, containers are **processes managed by the same kernel**, regardless of differing Kubernetes Namespaces. Linux PID/mount/network/user namespaces, cgroups, capabilities, seccomp, and AppArmor/SELinux constrain each process, yet do not build hardware/kernel separation like dedicated VMs. A kernel/CRI vulnerability or dangerous host-level Pod permission can cross Kubernetes API Namespaces. Never conclude “Pod A is in Namespace A so it cannot affect Pod B on the same node.”

```mermaid
flowchart TD
    APA[payments-lab / Payment Pod] --> RT[containerd / CRI runtime on worker node]
    APB[analytics-lab / Analytics Pod] --> RT
    RT --> K[Shared Linux kernel, cgroups, LSM, devices, network stack]
    K --> NODE[Node filesystem, kubelet identity, host APIs]
    PSA[Pod Security + seccomp + caps + LSM + no hostPath] --> APA
    PSA --> APB
    SANDBOX[Optional isolated runtime / dedicated node / VM] -. strengthen boundaries .-> K
```

### 9.2. Settings That Can Blur the Node Boundary

| Pod / Runtime Setting | Why Sensitive | Baseline for Application Tenants |
| --- | --- | --- |
| `privileged: true` | Unlocks broad container/kernel interfaces | **DENY** per PSS/org policy |
| `hostPID`, `hostIPC`, `hostNetwork` | Shares namespaces with the host, exposing processes/services | **DENY** except authorized node-agent exceptions |
| `hostPath` | Mounts node filesystems/sockets/credentials into Pod | **DENY** in app namespaces |
| Docker/containerd/CRI socket mounts | Node runtime admin endpoints, not log files | **DENY**; `:ro` does not filter API methods |
| `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, `CAP_NET_ADMIN` | Enables extra kernel/namespace/network operations | Drop ALL; add only strictly required approved caps |
| `allowPrivilegeEscalation: true` | Allows gaining privileges via exec/setuid where enabled | `false` per PSS Restricted/org baseline |
| `seccompProfile: Unconfined` | Disables container syscall filtering | Enforce `RuntimeDefault` or reviewed profiles |
| Host device access / DRA/GPU plugins | Device drivers/kernel/ioctl, shared data paths | Dedicated resource pools, least privilege, driver governance |
| `procMount: Unmasked` or host `/proc` mounts | Exposes sensitive kernel/process interfaces | Prohibit except approved node agents |

**Not every risky setting automatically causes a full escape.** Real impact depends on file permissions, LSM, kernel, namespaces, and daemon modes; yet in untrusted multi-tenant models, **denying the capability at admission** is sounder defense than “attacking to see if it works.”

### 9.3. Rootful Docker Sockets and CRI Sockets Are Not “Namespaced Resources”

A `hostPath` to `/var/run/docker.sock` on a node with rootful Docker Engine can let a client administer the daemon with broad power if socket permissions allow. On modern Kubernetes, nodes typically run containerd/CRI-O with other endpoints; CRI sockets are likewise node admin assets. **Kubernetes NetworkPolicy does not filter API calls over UNIX sockets**; block socket access via **no mounting**, RBAC/admission, node filesystem ACLs/LSM, and trusted agents—never rely on `readOnly: true`.

### 9.4. Kubelet/Node Identity Expands Blast Radius After Breakout

Kubelet holds credentials, configurations, certificates, and control-plane communication rights; host paths like `/var/lib/kubelet`, `/etc/kubernetes`, or `/run/containerd` can hold sensitive metadata/API endpoints depending on OS. If an attacker controls the host node, impact does not stop at one Namespace: it can reach co-resident Pods, node identities, storage/network agents, or the Kubernetes API within actual permissions. Even a **dedicated node for tenant A** shares the control plane/kubelet; verify **node bootstrap credentials, node authorization, NodeRestriction, cloud IAM, runtime monitoring, and remediation**.

### 9.5. Node Isolation Helps, Yet Is Not “Cluster Isolation”

Dedicated node pools for tenants reduce **co-residency**, resource noisy neighbors, and node-breakout blast radius. However, **the control plane, admission, shared CNI/storage backends, or cluster-scoped operators** may remain shared. Pod A on its own node can still abuse an overly broad API/webhook or attack B over the network. Pair node isolation with RBAC/NetworkPolicy/PSS, identity, and storage controls.

### 9.6. Taints/Tolerations and `nodeSelector` Are Not Standalone Security Boundaries

Taints/tolerations guide scheduler placement; a tenant permitted to edit PodSpecs can try declaring tolerations/node affinity/selectors targeting another team's nodes unless admission blocks it. Likewise, tenants can apply Pod labels to influence affinity or network rules. Strong dedicated node pools require **protected node labels, policies validating tenant→node mappings, restrictions on taints/tolerations/priorities, and locking down Node object edits**—never place `dedicated=payments` on a node and assume Pod B can never land there.

### 9.7. Sandboxed Runtimes/VMs Address Certain Kernel-Sharing Risks

Options such as **gVisor** (userspace kernel) or **Kata Containers** (lightweight VMs) can strengthen isolation from the host kernel and sibling tenants when platform-supported via `RuntimeClass` and node setup. Sandboxed runtimes still carry performance/compatibility costs and networking/storage/device limits, and still require admission/RBAC/CI/image/security controls. Never let users pick a `RuntimeClass` carrying a **PSA exemption** without authorization, as that creates a bypass.

### 9.8. When Is a Dedicated Cluster Necessary?

For **mutually untrusted customers**, arbitrary code execution workloads, regulatory mandates separating secrets/control planes, or high cluster-scoped operator risk, **dedicated clusters** fit better than namespaces alone. Separate clusters add operational overhead (patching, observability, backups, networking) and still require IAM/node hardening. With **virtual control planes** sharing worker nodes, control-plane isolation improves while **data-plane/kernel isolation remains unresolved automatically**.

### 9.9. Checking Node Placement Read-Only Without Touching Other Tenants' Namespaces

```bash
# Within authorized namespaces; view relevant Pods/nodes.
kubectl -n payments-lab get pods -o wide
kubectl -n analytics-lab get pods -o wide

# When authorized to read node metadata, extract strictly needed fields.
kubectl get nodes -o json \
  | jq '[.items[] | {name: .metadata.name,
                     arch: .status.nodeInfo.architecture,
                     os: .status.nodeInfo.operatingSystem,
                     runtime: .status.nodeInfo.containerRuntimeVersion}]'
```

Results reveal whether two teams share a node, though `kubectl get nodes` requires separate permissions and runtime versions can be sensitive. **Never launch `hostPID` or `privileged` Pods** to test node isolation; rely on inventory and negative admission fixtures. If lacking permissions, record `NODE_PLACEMENT_NOT_VERIFIED`.

## 10. Storage Isolation: Namespaced PVCs vs. Shared PVs/CSI/Backends

### 10.1. `PersistentVolumeClaim` Is Namespaced; `PersistentVolume` Is Not

A `team-a` Pod mounts PVC `team-a/data`; the PV object is cluster-scoped and bound by the storage controller. Dynamic provisioning and `StorageClass`es partition logical storage, yet backend disks/shares have separate lifecycles. A deleted/released PVC can retain old data depending on reclaim policy and cleanup.

```mermaid
flowchart TD
    PCA[PVC payments-lab/data] --> PVA[PV A cluster scoped]
    PCB[PVC analytics-lab/data] --> PVB[PV B cluster scoped]
    PVA --> CSI[Shared CSI controller / storage backend]
    PVB --> CSI
    CSI --> KEY[Cloud IAM/KMS, tenant encryption and storage ACLs]
    SEC[ResourceQuota, StorageClass policies, CSI RBAC, backups] --> PCA
    SEC --> PCB
```

### 10.2. Namespaced PVCs Do Not Guarantee Backend Data Never Crosses Tenants

When a PV is reclaimed and reused improperly, raw blocks/data can retain old bytes unless sanitized, especially with manually managed storage or `Retain`. Dynamic `Delete` reclaim policies suit auto-cleanup after PVC deletion yet risk **data loss** if misconfigured. Choose policies per data lifecycle, retention, backups, encryption/crypto-erasure, and driver behavior; **no single `reclaimPolicy` fits every organization**.

### 10.3. Example PVC Scoped to a Team Namespace

```yaml
# REFERENCE TEMPLATE: StorageClass 'tenant-encrypted' must exist
# and be managed by platform owner; do not apply if missing.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: invoice-data
  namespace: payments-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: tenant-encrypted
  resources:
    requests:
      storage: 2Gi
```

`ReadWriteOnce` **does not mean** strictly one Pod can mount the PVC; multiple Pods on the **same node** can share it depending on driver and volume mode. `ReadWriteOncePod` (where supported by CSI/version) constrains access to a single Pod, yet still **provides neither encryption nor cross-tenant authorization**. Audit the storage driver, PV binding/reclaim, mount credentials, file ownership, backup/restore IAM, and cross-namespace restore workflows.

### 10.4. CSI Drivers and Node Plugins Are High-Privilege Workloads

CSI controllers/node plugins can hold cloud credentials, mount devices/host paths, hold privileged capabilities, or touch node filesystems. If a CSI operator is compromised or over-privileged via RBAC, a tenant can lose data even if PVC RBAC limits them to one namespace. Security reviews require **signed plugin images, scoped KMS/IAM, per-tenant encryption, isolated node agents, Secret references, auditing, and upgrade cadences**. Custom tenant-supplied `StorageClass.parameters` can also trigger unintended backend actions if unvalidated by the CSI driver; never let tenants modify cluster StorageClasses.

### 10.5. Cross-Namespace Backups/Restores and `VolumeSnapshot`s Need Authorization

Backup/restore workflows often run through cluster-wide backup operators, VolumeSnapshot controllers, or object storage. `VolumeSnapshot` is namespaced in CSI snapshot setups, while `VolumeSnapshotClass` is cluster-scoped. Restoring a snapshot from tenant A into tenant B must be gated by **platform policy** verifying data ownership, keys, backup locations, and restore authorization—not solely PVC names. Deleting a namespace **can delete many resources and trigger storage reclamation**, making namespace deletion a **potential data-loss operation**, never a harmless cleanup.

### 10.6. `hostPath` and Local PVs Increase Node/Data Coupling

`hostPath` mounts worker node paths directly, risking kubelet credential or host data exposure; PSA Baseline/Restricted bans `hostPath` for app Pods. Local PVs also tie storage to specific nodes via managed mechanisms whose backend security and placement must be reviewed; **do not blindly equate Local PV with unsafe `hostPath`**, yet never call it “tenant isolated” without disk encryption, permissions, reclaim, and backup controls. Multi-tenant apps should prefer dynamic PVCs, isolated IAM/keys, and vetted CSI drivers.

### 10.7. Storage Quotas Do Not Cap All I/O or Runtime Data

`ResourceQuota` can cap PVC count, `requests.storage`, and StorageClass-specific quotas; `LimitRange` can set min/max PVC sizes. Those quotas **do not cap IOPS, bandwidth, object-storage API calls, database transactions, or backend metadata contention**. A tenant with a 2Gi volume can still saturate I/O if the driver lacks QoS. Enforce storage-level throttling, per-tenant pools, and monitoring.

### 10.8. Inspecting Storage Metadata Without Reading Other Tenants' Data

```bash
# Strictly within authorized namespaces.
kubectl -n payments-lab get pvc -o wide
kubectl -n payments-lab get pvc -o json \
  | jq '[.items[] | {name: .metadata.name,
                     uid: .metadata.uid,
                     storageClass: .spec.storageClassName,
                     accessModes: .spec.accessModes,
                     boundPV: .spec.volumeName,
                     phase: .status.phase}]'

# View StorageClasses/PVs only with platform owner authorization.
kubectl get storageclass
```

Never treat a PV name as proof data is safe or wiped; require external storage audits and lifecycle evidence. **Never mount another tenant's PVC or read their snapshots** to test isolation. Stick to RBAC checks and policy unit tests in labs.

## 11. Operators, CRDs, and Admission: Components Acting Across Namespaces

### 11.1. An Operator Can Become a “Privileged Deputy” for Tenants

Operators watch Custom Resources (CRs) and create/edit Deployments, Services, Secrets, PVCs, cloud resources, or Namespaces to reconcile state. Suppose a database operator watches `DatabaseClaim` across all namespaces and provisions databases/credentials per tenant. Tenant A can only `create DatabaseClaim` in A, yet if the operator blindly trusts CR fields like `namespace`, `secretRef`, `adminRole`, or `storageClass`, a CR can make the operator perform actions **RBAC denies directly to the tenant**.

This is a **confused-deputy** risk: the security boundary must live in **operator validation and authorization**, not merely permission to `create` a namespaced CR. Test that tenant A cannot reference or modify B's resources, claim B's cloud IAM role, or spoof controller-trusted owner labels/annotations.

### 11.2. CRDs Are Cluster-Scoped; CR Instances Can Be Namespaced or Cluster-Scoped

A `CustomResourceDefinition` lives at **cluster scope** and sets `spec.scope: Namespaced` or `Cluster` for CR instances. When namespace A allows creating a namespaced CR, API scoping blocks direct writes outside A under RBAC; yet **controller logic** can read CR fields to act cluster-wide. Never treat `spec.scope: Namespaced` in a CRD as proof the controller affects only that namespace.

### 11.3. Operator RBAC Should Restrict Both Verbs and Namespaces Where Possible

A cluster-wide operator may need `list/watch` on CRs/Pods across namespaces, yet cluster-wide `get/list secrets` or `create clusterrolebindings` is usually excessive unless strictly required. Consider per-tenant namespaced operators, scoped ServiceAccounts, admission validation, separate cloud IAM roles, namespace allowlists, and bounded-reconciliation controllers. When cluster-wide controllers cannot be narrowly scoped, treat them as **high-trust infrastructure** with signed images/provenance, CI approvals, runtime hardening, egress limits, and dedicated node pools.

### 11.4. Admission Webhooks Can Grant Privileges or Cause Cluster-Wide DoS

`MutatingWebhookConfiguration` and `ValidatingWebhookConfiguration` are **cluster-scoped** and can affect requests across many namespaces whenever `namespaceSelector`/`objectSelector`/rules match. A misconfigured mutating webhook can inject a privileged sidecar or alter `serviceAccountName`, images, volumes, or annotations; a failing fail-closed validating webhook can halt Pod rollouts across all teams. **`failurePolicy: Ignore` can turn an outage into fail-open** on security controls; `Fail` introduces availability trade-offs. Require risk-owner sign-off on failure modes, webhook TLS/cert rotation, versions, namespace selectors, and HA/monitoring.

### 11.5. `namespaceSelector` Relies on Properly Governed Namespace Labels

An admission policy matching namespaces with `security.example.com/enforce=restricted` can be bypassed if tenants can edit or remove that label. Namespace labels governing **RBAC/NetworkPolicy/admission/GitOps tenancy** must be managed as **security assets**, not arbitrary tags. Restrict sensitive label edits to platform/security teams and audit changes. `objectSelector` using Pod labels likewise requires checking whether app developers control matching labels.

### 11.6. `ValidatingAdmissionPolicy` Needs a Binding and Matching Scope to Enforce

CEL-based `ValidatingAdmissionPolicy` paired with `ValidatingAdmissionPolicyBinding` enforces constraints without running separate webhooks. However, **creating a Policy object alone enforces nothing** without a matching Binding; `validationActions: [Deny]` differs from `Audit`/`Warn`. A policy matching `pods` blocks Pod requests without necessarily rejecting Deployment templates at submission; controllers fail later when creating Pods. CI must **render and check workload templates**, not rely solely on Pod creation admission.

### 11.7. Sample Policy Blocking `hostPath` in Application Namespaces

```yaml
# REFERENCE / DO NOT APPLY to real clusters without approval.
# Verify Kubernetes API version and binding selectors on a lab cluster.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: app-pod-no-hostpath.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: '!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))'
      message: 'Application Pods cannot use hostPath volumes'
---
# Binding strictly for namespaces carrying the platform-managed label.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: app-pod-no-hostpath-binding.example.com
spec:
  policyName: app-pod-no-hostpath.example.com
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/app-policy: "enforced"
```

**Important:** this policy intentionally **forbids all `hostPath` volumes** in application scope, not solely `/var/run/docker.sock`. It **does not** stop remote TCP mTLS Docker daemon credentials, privileged cloud API keys, or arbitrary CSI backends; other policies are required. Creating the policy does not delete pre-existing Pods. Namespace `payments-lab` must receive `security.example.com/app-policy=enforced` from a **platform admin** for the Binding to match, and this label does not automatically enable PSA `restricted`.

### 11.8. A Cluster-Wide Default Policy Is Not a Single Namespace Object

Standard Kubernetes NetworkPolicy is namespaced with no portable built-in `GlobalNetworkPolicy` object; certain CNIs add custom cluster-wide policies. PSA sets rules via Namespace labels plus cluster admission config, subject to exemptions; VAP and third-party engines vary in matching scope. Never assume “Namespace A has default deny, so Namespace B is safe too.” Onboarding automation must provision **exact policy objects and verify enforcement per namespace**, backed by admission/CI guards preventing teams from disabling protections.

### 11.9. Operator/Extension Security Requires Cross-Tenant Conformance Tests

A rigorous audit suite includes fixtures: tenant A creates a valid CR → operator provisions resources solely for A; tenant A tries referencing B → **DENY**; tenant A edits authorization-significant labels → **DENY**; webhook outage → policy-aligned fail behavior; compromised operator SA → alerts and bounded scope. Run tests in a sandbox with **harmless CRs**, never spawning privileged workloads, reading real Secrets, or touching production cloud resources.

## 12. Ingress, Gateway, DNS, and Service Mesh: Application-Layer Boundaries

### 12.1. Service DNS Names Embed the Namespace, Not an IAM Boundary

`metrics.analytics-lab.svc.cluster.local` is a standard FQDN under the common cluster domain. A Payments Pod can resolve that name if DNS policy permits, yet **knowing the service name** neither grants Kubernetes API read rights on the Service object nor guarantees TCP reachability or HTTP authorization. When hiding service discovery metadata across tenants is required, configure **CoreDNS policies, DNS caching, and public endpoints** separately—never rely on differing `namespace` names alone.

### 12.2. Kubernetes Services and Ingress Still Share Edge Infrastructure

One Ingress Controller or API gateway often serves many tenants over shared public load balancers and TLS certificates. Although `Ingress` is namespaced, **`IngressClass` and the controller deployment/config** may be cluster-wide/shared; annotations, host/path routing, and TLS secret references can have broad impact when controller extensions exist. Restrict tenants from claiming arbitrary hostnames, wildcard routes, external IPs, and dangerous annotations, and lock down edits to shared controllers. Never assume “Ingress in namespace A” means traffic avoids shared infrastructure with B.

### 12.3. Cross-Namespace Gateway API References Require Explicit Consent

Gateway API separates `GatewayClass` (cluster-scoped) from `Gateway`, `HTTPRoute`, and `ReferenceGrant` (typically namespaced in their APIs). Cross-namespace route→Gateway attachment is governed by `allowedRoutes` on the Gateway listener and authorization policies; **cross-namespace references** such as route backends or Secrets depend on a **`ReferenceGrant` created in the target namespace** per Gateway API semantics. Never assume Gateway API allows cross-namespace references freely, nor let team A's route bind team B's backend without B's consent. Review **Gateway listener namespace selectors, ReferenceGrants, DNS hostnames, and controller implementation**.

### 12.4. Service Meshes Add mTLS/L7 Policies, Not Magic

A service mesh provides workload identity/mTLS and HTTP/gRPC policies, reducing reliance on Pod IPs and namespace labels. Yet meshes introduce **sidecar injection, init containers, mesh CNI, shared CA/key issuance, control-plane privileges, bypass paths, and fail-open risks**. Audit issuers/trust domains, namespace/ServiceAccount identities, workload-to-workload authorization, egress gateways, certificate rotation, and TLS termination. A `hostNetwork` Pod or host socket can bypass sidecars; include bypass paths in the threat model.

### 12.5. A NetworkPolicy `allow TCP:443` Rule Is Not API Authorization

Even when L3/L4 policies restrict tenant A to calling B on port 443, server B may accept an invalid token/session belonging to another tenant if authz logic is flawed. APIs must verify **caller identity, tenant ID, resource ownership, and action**, never trusting unauthenticated client-supplied headers like `X-Tenant: payments`. In multi-customer SaaS, **data-layer tenant isolation** (DB row-level ownership, per-tenant encryption/schemas) matters equally; Kubernetes Namespaces do not partition shared database tables.

### 12.6. `ExternalName`/Egress and SSRF Alter Network Assumptions

`ExternalName` Services act as DNS aliases to external names; Ingress/Gateway/mesh controllers can route to backends outside the cluster depending on controller capabilities. Workloads vulnerable to SSRF can probe internal or control-plane endpoints when network/API boundaries are lax. Standard `NetworkPolicy` is not a complete FQDN allowlist; `ipBlock`, NAT, and DNS have limits. Restrict **egress**, metadata services/cloud IAM, internal API authz, and L7 proxy policies per platform. Never practice by requesting real cloud metadata tokens or host-admin endpoints.

### 12.7. Cross-Namespace Telemetry Must Restrict Data Access

Shared log/metrics/tracing collectors often read data across namespaces, and app telemetry can carry PII or secrets. Enforce **per-tenant access controls, trusted collector ServiceAccounts, log redaction, storage retention, and query authorization**; never let every developer read logs from all namespaces merely because Prometheus or ELK is shared. Verify multi-tenancy inside the observability backend itself rather than trusting `metadata.namespace` log labels.

### 12.8. Securing TLS Certificates and Wildcard Hostnames

With wildcard certificates or shared gateways, a routing or TLS Secret distribution error can let tenant A serve tenant B's hostname, risking impersonation, phishing, or misrouted data. Restrict who creates `Ingress`/`HTTPRoute`, validate allowed hostnames/`parentRefs`/`ReferenceGrants`, guard certificate Secret managers, and audit route edits. Consider **dedicated IngressClasses/Gateways, per-tenant DNS zones, or separate clusters** when tenants manage public domains directly.

### 12.9. Discrepancies to Check in Traffic Testing

| Situation | Kubernetes Object May Look Valid | Why Testing Is Still Mandatory |
| --- | --- | --- |
| `NetworkPolicy` denies Pod B | Pod/namespace selectors match | Another Gateway/NodePort may expose ingress, or CNI does not enforce |
| DNS returns only same-Namespace names | CoreDNS configured per policy | Caches or alternate resolvers may still leak metadata |
| Mesh mTLS enabled | Mesh policy/annotations exist | Workload lacked sidecar injection, trust domain mismatched, or sidecar bypassed |
| Gateway API `ReferenceGrant` valid | Routes/backends authorized | Controller implementation, hostnames, or paths may still misroute |
| RBAC `get services` denied | Control-plane API blocked | Pod can still connect to known Service IPs/hosts if networking allows |
| Team A `Ingress` rule | Namespaced Ingress object | Shared controller may permit host/path conflicts or dangerous annotations |

**Never cite “listening port responded” as proof tenant data is secure.** A single positive health `GET` verifies only one network leg; require negative tests, identity-aware authz, and risk-tiered audits.

## 13. Threat Modeling: Cross-Team Boundary-Crossing Paths

### 13.1. Start from Assets and Actor Starting Privileges

A security review never starts with “the namespaces differ so it must be safe.” Instead, identify the **actor (T0)**, **protected asset**, **possible path**, **existing controls**, and **current evidence**. Example T0 actors: a Payments developer holding `create deployments` in `payments-lab`, an Internet-facing Payments Pod suffering RCE, an untrusted CI PR job, or an attacker holding compromised operator credentials. Each T0 yields distinct attack paths and blast radii.

| Asset to Protect | Primary Governing Authority | Risk if Policy Is Misconfigured |
| --- | --- | --- |
| Analytics Secrets, ServiceAccounts, and Pods | Analytics owner, Kubernetes authz/admission | Team A reads secrets or runs Pods under B's identity |
| Analytics network APIs/databases | Analytics app, NetworkPolicy/CNI, API authz | App A talks to or reads B's data without authorization |
| Node kernel/kubelet/container runtime | Platform node owners, CRI/LSM | Container A compromises host and co-resident B Pods |
| CSI backends/PVs/KMS | Storage/cloud platform admins | B's data mounted, restored, read, or deleted improperly |
| RBAC ClusterRoles/Bindings | Platform/security admins | Tenant A gains cluster-wide privileges via broad binding |
| Namespace labels/quotas/policies | Platform namespace controller/admission | Team A alters labels to bypass allowlists or PSA |
| Ingress/Gateway/webhooks/operators | Shared platform controllers | Tenant A submits CR/Route altering B's resources |
| CI registry signers/provenance | Trusted release/signing service | Unauthorized actor's signed image runs in Namespace B |
| Shared DNS/APIs/logs | Platform observability/edge controllers | B's service topology, PII, or tokens leak via shared services |

### 13.2. Attack Scenarios and Path-Breaking Controls

| ID | Initial Condition | Impact Path | Appropriate Control | Harmless Test / Telemetry |
| --- | --- | --- | --- | --- |
| `TEN-01` | A bound to broad ClusterRole via ClusterRoleBinding | Read/edit objects in namespace B | Namespace-scoped RoleBindings, RBAC reviews | `kubectl auth can-i` for exact principals A/B |
| `TEN-02` | A creates arbitrary Pods in namespace with privileged Secret/SA | Runs code using granted Pod identity | Workload creation policies, SA restrictions, separate trust tiers | Admission fixture & RBAC review, never read Secrets |
| `TEN-03` | Pod A reaches Pod B without NetworkPolicy | Unauthorized service calls | Default deny + scoped ingress/egress + L7 authz | Benign `GET` to test echo + CNI flow evidence |
| `TEN-04` | A can edit Namespace labels | Spoofs tenant B label used in NetworkPolicy/Gateway/PSA | Protected labels/RBAC/admission | Check `update namespaces` metadata permission via auth review |
| `TEN-05` | Pod A granted `privileged`/`hostPath` | Host/kernel/CRI access threatens B | PSS Restricted, no host sockets, LSM/sandboxes | Admission dry-run DENY fixture |
| `TEN-06` | A chooses nodes/tolerations unrestricted by policy | Co-locates on B's nodes or disrupts scheduling | Protected node pools/labels/admission/policies | Read-only node placement and schedule policy tests |
| `TEN-07` | Cluster-wide operator trusts tenant CR fields | Controller provisions Secrets/PVs/IAM outside A's scope | Validate refs/ownership/namespace, bounded operator SA | Negative CR tests in sandbox with fake refs |
| `TEN-08` | Flawed CSI/reclaim policy | B's data remains on reused volumes or backups | Encryption/erasure/retention, scoped StorageClasses | Policy/metadata/reclaim audit, never mount B's data |
| `TEN-09` | Team A creates wildcard `HTTPRoute`/`Ingress` | Hijacks B's hostname or backend route | Gateway `allowedRoutes`/`ReferenceGrant`, hostname ownership | Policy readback, dry-run route fixture |
| `TEN-10` | Missing or oversized Namespace ResourceQuota | Pod flood/object spam exhausting scheduler/etcd/IPs | Quotas, APF, limits, admission object counts | Read quota + single benign over-limit dry-run |
| `TEN-11` | Node A compromised via kernel/runtime | Node credentials and co-resident B workloads exposed | Dedicated nodes/sandboxes, kubelet authz, IR | Node placement/audit/LSM evidence, no exploits |
| `TEN-12` | CNI lacks NetworkPolicy or new `allow-all` policy added | Unexpected cross-namespace egress | CNI capability tests, policy inventory/change control | Positive/negative TCP tests and CNI telemetry |
| `TEN-13` | Shared logs readable by developer A | B's PII/tokens viewed in logging backend | Per-tenant observability RBAC/redaction | Authz tests on **fake data**, never real logs |
| `TEN-14` | CI runner A holds registry signer/admin KMS role | Builds/publishes unauthorized container images | Trust separation, protected release OIDC, OCI signer policy | Verify exact subject/identity on test image |
| `TEN-15` | PSA only `warn`, namespace exempt, or labels changed | `hostPath`/`privileged` Pod admitted | PSA `enforce`, restrict exemptions and namespace edits | Server-side dry-run negative Pod fixture |
| `TEN-16` | Secret manager operator shares cloud role across tenants | App A calls cloud API reading B | Scoped workload identity + IAM/resource policies | IAM permission simulation/audit, no real requests |
| `TEN-17` | App A has valid route to B yet B lacks tenant authz | Reads B's rows/objects via API | Caller authn/authz, tenant ownership in DB/API | Test synthetic tenant data, never real PII |
| `TEN-18` | Webhook/cluster policy service fails or is compromised | Fail-open/deny-all admission, bypass, or cluster outage | HA, fail policy, signed config, audits, scoped rights | Staging failure simulation, never stop prod webhooks |

**Each scenario is hypothetical, not proof of an active incident.** Pods A and B sharing a node does not mean A saw B's data, though if A executes untrusted code on the same kernel, residual risk must be assessed. Conversely, `Connection refused` on a network probe does not prove NetworkPolicy DENY if the test server is not listening.

### 13.3. Two Easily Overlooked Risk Chains

**Chain A — Valid RBAC yet broken Secret isolation:** A can deploy Pods in a Namespace holding admin workloads and sensitive Secrets. Even without direct `get secrets`, arbitrary Pod creation or choosing ServiceAccounts/Secret volumes yields indirect access unless blocked by admission/workload controls. **Root cause:** grouping by org chart instead of **trust/capability tier**; fix by separating Namespaces/SAs, gating Pod creation, and never co-locating admin secrets with untrusted code.

**Chain B — NetworkPolicy on paper yet network remains open:** `payments-lab` has default-deny, yet a team-created policy contains `egress: [{}]` or the CNI does not implement NetworkPolicy. Pod A still reaches backend B whenever ingress B allows or lacks isolation. **Root cause:** misunderstanding additive allow rules or checking YAML alone. Fix by auditing **effective policy sets, CNI, and probes**, and protecting policy/selector write access.

### 13.4. Trust Boundary Shifts with Shared Cluster Operators

A ClusterRoleBinding can grant strong API permissions to an operator while tenant A can only create namespaced CR inputs. If the operator handles a CR field `targetNamespace` without validation, tenant A can make the operator act inside B. That crosses boundaries **without direct `kubectl` permissions in B**. Multi-tenancy reviews must inspect **operator docs, reference-validation semantics, validation webhooks, controller SA roles, and audits of generated objects**, plus negative cross-namespace CR fixtures. Input CR `metadata.namespace` does not constrain controller logic automatically.

### 13.5. Record Residual Risk by Evidence, Never “Tenant Isolated” Labels

| Architectural Claim | Required Evidence | Residual Risk |
| --- | --- | --- |
| `CONTROL_PLANE_SCOPED` | RBAC authz tests + ClusterRoleBinding audit + operator scope | Shared API/webhooks/cluster-scoped admins |
| `NETWORK_ISOLATED_IN_SCOPE` | Default deny + allowlist + live CNI probes + policy snapshot | `hostNetwork`/node traffic, L7 API authz, future label edits |
| `POD_RESTRICTED` | PSA enforce/audit + live Pod specs, zero `hostPath`/`privileged` | Kernel/container runtime flaws, app-granted credentials |
| `RESOURCE_BUDGETED` | ResourceQuota/LimitRange enforcement + live node capacity | Storage I/O, network throughput, control-plane noisy neighbors |
| `STORAGE_SCOPED` | PVC/PV/CSI bindings + tenant KMS/IAM/reclaim evidence | Shared drivers/operators/backup backends |
| `TENANT_STRONGLY_ISOLATED` | Dedicated node/VM/cluster controls plus all evidence above | Shared cloud/IAM/edge services depending on architecture |

Never label `HARD_ISOLATED` solely because a Namespace enforces PSA `restricted`; kernel, CNI, CSI, and the control plane may still be shared. Residual trust levels must be approved by a security architect/risk owner against the threat model and data impact.

### 13.6. When Tenant A Legitimately Needs to Call B

Not all cross-namespace access is improper. Payments may need to send an event to an Analytics gateway. Define an **explicit contract**: source SA/workload, target service/port/protocol, API identity, methods/scopes, rate limits, encryption, monitoring, and expiration. NetworkPolicy grants the narrow path; B's API authorization verifies caller/tenant; an external data-sharing policy governs allowed fields. **Intentional allowance** differs completely from “enable cross-namespace allow-all.”

## 14. Choosing a Multi-Tenancy Model Matching Trust Level

### 14.1. Isolation Models Along the Strength and Cost Spectrum

| Model | Primary Isolation | Benefits | Limitations and Residual Risks |
| --- | --- | --- | --- |
| **One Namespace for multiple workloads of one team** | Shared resource names, RBAC, quotas, policies | Simple, easy onboarding | Co-located workloads can share secrets/SA surfaces; awkward for mixed trust |
| **One Namespace per workload/tenant** | Distinct namespaced policies/identities | Easier least privilege, per-app network/quota | Shared control plane, nodes, kernel, CSI, and CNI |
| **Namespaces + dedicated node pools** | Separates Pod placement per tenant | Reduces shared-kernel co-residency/noisy neighbors | API/kubelet/CSI/CNI/cluster-scoped controllers stay shared; placement must be enforced |
| **Namespaces + sandboxed RuntimeClass** | Userspace kernel / lightweight VM per runtime | Shrinks host-kernel attack surface for untrusted code | Runtime compatibility, overhead, network/storage integration; control plane stays shared |
| **Virtual control plane per tenant** | Separates API server/controllers/cluster scope virtually | Tenants manage cluster-scoped APIs inside vCluster | Host cluster, worker nodes, shared data plane, and syncer remain trust boundaries |
| **Dedicated Kubernetes cluster per tenant** | Separates control plane and nodes by cluster topology | Clearer blast radius and compliance boundaries | Cloud accounts/IAM/edge/registries may stay shared; higher ops/cost |
| **Dedicated hardware/isolated account** | Stronger infrastructure trust boundaries | Meets high-trust / regulated workload mandates | High cost and complexity; still must patch, harden, and audit |

Models can be combined: for instance, each customer gets a Namespace plus a sandboxed runtime on dedicated nodes in a shared cluster; or each enterprise customer gets a dedicated cluster whose microservices still use Namespaces and PSS. **No model eliminates the need for app-layer API/identity/data security.**

### 14.2. “One Namespace per Team” Is Not Always Best

If `payments` mixes a public frontend, a PII-processing backend, an untrusted PR CI runner, and a node operator inside one `payments` Namespace, shared scope invites **improper lateral access**. Split into `payments-web`, `payments-data`, `payments-jobs`, and `payments-ci-untrusted` with distinct policies, identities, and quotas. More namespaces raise complexity and risk omitted defaults; use **onboarding controllers/templates** to enforce uniform guardrails rather than relying on developers to remember every step.

### 14.3. Do Not Use Kubernetes Namespaces as the Sole Boundary Between Dev and Sensitive Prod

Dev/test often runs **untrusted code, debug images, dependency builds, and unvetted scanners**, while prod holds PII and payment credentials. Separating dev and prod solely via two namespaces sharing nodes, kernel, control plane, and cluster admins lets a dev compromise threaten prod. Depending on risk/cost, use **separate clusters/cloud accounts, dedicated nodes, or sandboxes**, while isolating CI signer/registry roles and external credentials—though not every organization mandates separate clusters in all low-risk cases.

### 14.4. Auditable “Tenant Profile” Template for Onboarding

```yaml
# Design contract, NOT a directly applicable Kubernetes CRD.
tenant_profile: internal-team-sandbox-v1
tenant: payments
namespaces:
  - payments-lab
owner: platform-payments
threat_model:
  untrusted_user_code_allowed: false
  regulated_data: false
  shared_node_with_other_teams: true
control_plane:
  namespaced_rbac_only: true
  clusterrolebinding_exception: NONE
  namespace_labels_protected: true
  operator_cross_namespace_refs: DENY_BY_DEFAULT
data_plane:
  network_default_deny_ingress_egress: true
  pod_security_admission_enforce: restricted
  hostpath: DENY
  privileged: DENY
  serviceaccount_token_automount_default: false
  storageclass: ORG_APPROVED_ENCRYPTED_CLASS
  csi_data_owner_policy: ORG_APPROVED
resources:
  resourcequota: REQUIRED
  limitrange: REQUIRED
  pod_priority_allowlist: ORG_APPROVED
evidence:
  rbac_cross_namespace_negative_tests: NOT_RUN
  networkpolicy_negative_tests: NOT_RUN
  psa_restricted_negative_tests: NOT_RUN
  cni_enforcement_verified: NOT_VERIFIED
  node_isolation_level: SHARED_KERNEL
decision: INCONCLUSIVE
```

All `ORG_APPROVED`, `NONE`, `NOT_RUN`, and `INCONCLUSIVE` values are **placeholders/report states**, not cluster-enforced results. Regulated production tenants need a stronger profile such as dedicated runtimes/nodes/clusters and KMS/IAM policies. Platforms can realize profiles via Config Management or OPA policy templates, provided **schemas are versioned and tested**.

### 14.5. Keep Cluster-Scoped Operations Out of Tenant Self-Service

Operations tenants should generally not self-execute: creating/editing Namespaces, mutating protected labels, granting ClusterRoleBindings, altering admission webhooks/PSA exemptions, editing Node labels/taints, installing CRDs/StorageClasses/RuntimeClasses, altering CNI/CSI operators, reading kubelet/daemon sockets, or claiming high PriorityClasses. Provide a **reviewed platform self-service API** for requesting changes instead of handing out raw `cluster-admin` credentials.

### 14.6. Namespace Lifecycle Must Manage Residual Resources and Evidence

When offboarding a team, never run `delete namespace` for a “quick cleanup”: deleting a namespace can wipe namespaced objects, trigger storage reclamation, break dependencies, and erase forensic logs. Inventory Pods, PVCs, Secrets, RoleBindings, NetworkPolicies, Routes, and CRs; verify data retention/backups/KMS; revoke external cloud/IAM/CI/registry credentials; and check shared operators. For team-owned test namespaces, clean up only after **confirming zero unrelated data remains** and getting owner approval.

### 14.7. Criteria for Escalating to Higher Isolation

Move beyond Namespace-only to dedicated nodes/sandboxes/clusters if one or more apply: tenants execute **untrusted code**, access regulated data, require cluster-wide admin roles, lack tenant-isolated network/storage backends, face unpatchable node runtime vulnerabilities, run overly broad CNI/CSI agents, demand strict noisy-neighbor SLOs, or face regulatory mandates that incidents **never affect other customers**. Record the choice as a **risk acceptance with an owner, residual risk, and review date**—never rely on “namespaces worked fine so far.”

## 15. Lab A — Cross-Namespace RBAC Verification Without Reading Sensitive Data

### 15.1. Objective, Prerequisites, and Impact Limits

This lab checks that a **specific principal** can view Pods in its own namespace yet cannot read Pods/Secrets or create Pods/exec in another namespace. Practice **strictly on a sandbox cluster** using two platform-provisioned namespaces `payments-lab` and `analytics-lab`; never create/alter production Namespaces or keep `cluster-admin` credentials on unsafe workstations. Zero Secret reads or cross-team Pod execution are required.

**Read-only path** for learners without admin rights: use `kubectl auth can-i` under your own kubeconfig and inspect existing Roles/RoleBindings if permitted. **Lab-admin-only path:** apply the `ServiceAccount`, `Role`, and `RoleBinding` fixtures below, then test via authorized impersonation. If lacking impersonation rights, never bypass RBAC: ask a platform auditor or use a provisioned test identity.

### 15.2. Preflight: Confirm Exact Cluster and Namespaces

```bash
# READ-ONLY. Context name alone does not prove it is a sandbox.
kubectl config current-context
kubectl version --client
kubectl get namespaces payments-lab analytics-lab --show-labels

# When allowed, list namespaced RBAC objects without dumping secrets.
kubectl -n payments-lab get serviceaccounts
kubectl -n payments-lab get roles,rolebindings
kubectl -n analytics-lab get roles,rolebindings
```

If a namespace does not exist, **never create it using production admin rights**. Platform teams may provision sandbox namespaces via onboarding, but never run `kubectl create namespace payments` on a real cluster with overlapping team names. Verify namespace/cluster UIDs per organizational standards; if lacking access, record `NOT_VERIFIED`.

### 15.3. Fixtures for a ServiceAccount Reading Only Pods and Logs in Payments

```yaml
# ADMIN LAB ONLY: fixtures in payments-lab, not for production.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer-bot
  namespace: payments-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: observer-role
  namespace: payments-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer-bind
  namespace: payments-lab
subjects:
  - kind: ServiceAccount
    name: observer-bot
    namespace: payments-lab
roleRef:
  kind: Role
  name: observer-role
  apiGroup: rbac.authorization.k8s.io
```

This fixture grants no `get secrets`, `create pods`, `pods/exec`, `ClusterRoleBinding`, or namespace label editing. **However**, the ServiceAccount might already hold **additional bindings** in the sandbox; inspect all bindings before concluding “least privilege.” `automountServiceAccountToken: false` does not stop `kubectl auth can-i --as` from querying API rights for the identity, though a Pod without extra rights cannot auto-mount a token.

### 15.4. Dry-Run First; Apply Fixtures Only if Authorized

```bash
# After saving YAML in a dedicated LAB file, validate server-side first.
kubectl apply --dry-run=server -f ./observer-rbac-lab.yaml

# ONLY AN AUTHORIZED LAB ADMIN should apply if namespaces/roles are dedicated:
# kubectl apply -f ./observer-rbac-lab.yaml
```

Server dry-run validates schema, RBAC, and some admission checks **without creating an active RoleBinding**. Therefore `kubectl auth can-i` after a dry-run does not reflect an unapplied fixture. Read-only learners should stop after **reviewing the RBAC manifest and current permissions**, never requesting elevated rights just to finish the lab.

### 15.5. Use `SelfSubjectAccessReview` or Authorized Impersonation

```bash
# Under your CURRENT kubeconfig identity: verify allowed tests.
kubectl auth can-i get pods -n payments-lab
kubectl auth can-i get pods -n analytics-lab
kubectl auth can-i get secrets -n analytics-lab
kubectl auth can-i create pods -n analytics-lab

# ONLY a trusted auditor permitted to impersonate ServiceAccounts should run:
kubectl auth can-i get pods -n payments-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
kubectl auth can-i get pods -n analytics-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
kubectl auth can-i get secrets -n payments-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
kubectl auth can-i create pods/exec -n payments-lab \
  --as=system:serviceaccount:payments-lab:observer-bot
```

**Precondition for expected output:** the fixture was actually applied in the sandbox and **no other RoleBinding/ClusterRoleBinding** grants extra permissions to `observer-bot` or its groups. Impersonation may return `Forbidden` because the **auditor lacks impersonate permission**, not because `observer-bot` lacks the queried right. If `yes` unexpectedly appears in Analytics, audit all bindings/authorizers/aggregation and report a privilege boundary issue.

### 15.6. Expected Results Table for Clean Sandbox RBAC

| Test ID | Principal | Action | Expected | Interpretation |
| --- | --- | --- | --- | --- |
| `RB-01` | `observer-bot` | `get pods` Payments | `yes` | Role grants metadata viewing in own namespace |
| `RB-02` | `observer-bot` | `get pods` Analytics | `no` | No RoleBinding in Analytics or ClusterRoleBinding |
| `RB-03` | `observer-bot` | `get secrets` Payments | `no` | Role excludes Secrets; does not rule out indirect Pod paths |
| `RB-04` | `observer-bot` | `create pods` Payments | `no` | Blocks Pod creation rather than relying solely on Secret deny |
| `RB-05` | `observer-bot` | `create pods/exec` Payments | `no` | Cannot run interactive commands in containers |
| `RB-06` | `observer-bot` | `get pods/log` Payments | `yes` | Can read logs per role; carries separate data privacy risk |
| `RB-07` | `observer-bot` | `patch namespaces` | `no` | Cannot edit global namespace metadata/labels |
| `RB-08` | Auditor lacking impersonate | Run `--as observer-bot` | `Forbidden` | Conclude **INCONCLUSIVE** for SA rights; never report `no` |

These `yes`/`no` answers are **expectations**, not live output. Never copy this table into release evidence without running against a cluster and recording cluster, auth source, and timestamp. These checks measure **RBAC control-plane isolation** only—not CNI NetworkPolicy or kernel/node isolation.

### 15.7. Reasoning Exercise: An Overly Broad ClusterRoleBinding

**Review on paper** what happens if `observer-bot`, alongside the RoleBinding above, holds a `ClusterRoleBinding` to a ClusterRole allowing `list secrets` cluster-wide. Effective permissions are **additive**, never revoked by the narrower `observer-role` RoleBinding. Remediation requires editing or revoking the out-of-scope ClusterRoleBinding, not deleting an unrelated rule in the local Role. Never create a dangerous ClusterRoleBinding in a lab to demonstrate this; use mock RBAC fixtures and expected-outcome tests.

### 15.8. Safety Lesson: Never Mint Tokens or Read Real Secrets

Some poor tutorials instruct running `kubectl create token observer-bot` and calling API B with the raw token. That is unnecessary here: tokens are credentials that can leak in terminal history and logs. `kubectl auth can-i` or a permission simulator/auditor with **controlled impersonation** suffices. For integration tests with a test ServiceAccount, use your platform's secret handling without printing tokens in reports.

### 15.9. Lab A Worksheet

```yaml
# Lab report template; NOT a Kubernetes Role/Binding schema.
exercise_id: NS-ISOLATION-RBAC-LAB-A
cluster_context: NOT_VERIFIED
namespace_a: payments-lab
namespace_b: analytics-lab
test_identity: system:serviceaccount:payments-lab:observer-bot
identity_exists: NOT_VERIFIED
fixture_applied_by_admin: NOT_CONFIRMED
role_binding_cross_namespace_review: NOT_RUN
clusterrolebinding_review: NOT_RUN
rb01_get_own_pods: NOT_RUN
rb02_get_other_pods: NOT_RUN
rb03_get_own_secrets: NOT_RUN
rb04_create_pods: NOT_RUN
rb05_exec_pods: NOT_RUN
rb06_read_own_logs: NOT_RUN
rb07_patch_namespace_labels: NOT_RUN
impersonation_authorized: NOT_VERIFIED
identity_scope_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_LAB_REPORT
```

Never replace `NOT_RUN` with `PASS` without real output and proper permissions. When authorized, if an expected `yes` returns `no`, check subject namespace, RoleBinding scope, and ServiceAccount name before editing RBAC—**never “fix” with a `cluster-admin` ClusterRoleBinding**.

## 16. Lab B — Verifying Cross-Namespace NetworkPolicy with a Benign HTTP Server

### 16.1. Safeguards Ensuring the Lab Affects No Other Tenants

Objective: prove **two namespaces are not network-isolated by default**, then verify positive/negative behavior of `default-deny + scoped allow`. Requires a **sandbox cluster**, a CNI confirmed by platform to implement NetworkPolicy, two empty namespaces `payments-lab` and `analytics-lab` with zero real workloads, Pod/ConfigMap/Service/NetworkPolicy creation permissions granted **strictly to the lab owner**, and an approved pullable BusyBox image. Never run in `kube-system` or production namespaces, never launch `privileged`/`hostNetwork`/`hostPath` Pods, and never scan real tenants' ports or IPs.

If your lab account is read-only, you can **review manifests and inspect `kubectl get networkpolicy`/CNI metadata**, without creating Pods/Services or editing production policies to “prove” behavior. The `kubectl apply` steps below require **explicit sandbox approval**. HTTP tests serve only a lab-created static page, **collecting zero PII, tokens, credentials, or customer data**.

### 16.2. Analytics Fixture: Public Text ConfigMap, Non-Root Pod, and Service

```yaml
# SANDBOX LAB ONLY: HTTP page displaying a harmless string.
apiVersion: v1
kind: ConfigMap
metadata:
  name: analytics-lab-page
  namespace: analytics-lab
data:
  index.html: 'analytics-lab-ok'
---
apiVersion: v1
kind: Pod
metadata:
  name: analytics-echo
  namespace: analytics-lab
  labels:
    app: analytics-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: http
      image: busybox:1.36
      command: ["sh", "-c", "exec httpd -f -p 8080 -h /www"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      ports:
        - {name: http, containerPort: 8080, protocol: TCP}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
      volumeMounts:
        - {name: web, mountPath: /www, readOnly: true}
  volumes:
    - name: web
      configMap: {name: analytics-lab-page}
---
apiVersion: v1
kind: Service
metadata:
  name: analytics-api
  namespace: analytics-lab
spec:
  selector: {app: analytics-api}
  ports:
    - {name: http, port: 8080, targetPort: 8080, protocol: TCP}
```

**Practical check:** verify your BusyBox image/version includes the `httpd` applet and supports non-root + read-only rootfs; otherwise swap in a **trusted unprivileged HTTP echo image** pinned by scanned digest. A lesson template does not guarantee `busybox:1.36` is vulnerability-free or allowed by production registry policies. Port 8080 is unprivileged; Service uses default ClusterIP. The `ConfigMap` holds only the public string `analytics-lab-ok` with zero secrets.

### 16.3. Two Client Fixtures in Payments: One Allowed, One Denied

```yaml
# Both merely sleep; zero host mounts, zero API tokens.
apiVersion: v1
kind: Pod
metadata:
  name: payments-client
  namespace: payments-lab
  labels: {app: payments-client}
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: probe
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
---
apiVersion: v1
kind: Pod
metadata:
  name: payments-other
  namespace: payments-lab
  labels: {app: payments-other}
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: probe
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

Separating two test Pods validates **policy selection by `app` label**. Only the platform owner or lab account should hold `pods/exec` on these probe Pods; in production, users must never `pods/exec` into another tenant's Pods to “test connectivity.” `sleep 3600` bounds lab lifetime; afterward, remove strictly the created fixtures per owner approval.

### 16.4. Apply Policies in Order and Understand Side Effects

Use the manifests from **Section 6**: `default-deny-ingress-egress` for both `payments-lab` and `analytics-lab`, `client-to-analytics-egress`, `api-from-payments-ingress`, and `allow-cluster-dns` **adjusted to your cluster's real CoreDNS CNI path**. Test **first** in an isolated lab, then open required allow rules. Applying default deny to a namespace hosting another team's monitoring/CI workloads would break their DNS/metrics/health probes—**never do that**.

```bash
# READ-ONLY: inspect policies and labels provisioned by platform owner.
kubectl get namespace payments-lab analytics-lab --show-labels
kubectl -n payments-lab get networkpolicy
kubectl -n analytics-lab get networkpolicy

# Check app labels on fixture Pods and service endpoints (metadata only).
kubectl -n payments-lab get pods -l app=payments-client -o wide
kubectl -n payments-lab get pods -l app=payments-other -o wide
kubectl -n analytics-lab get pods -l app=analytics-api -o wide
kubectl -n analytics-lab get svc analytics-api
```

If the API Pod is not `Running/Ready` or the server is not listening, never treat a network timeout as DENY evidence. The sample Pod omits a `readinessProbe`; use a **positive `GET` to the health/static endpoint** confirming the server actually responds, and check Pod status/events per lab policy.

### 16.5. Probe DNS Separately from HTTP

```bash
# ONLY inside the two team-owned lab Pods with authorized pods/exec.
# Successful DNS query does NOT prove NetworkPolicy allows HTTP.
kubectl -n payments-lab exec pod/payments-client -c probe -- \
  nslookup analytics-api.analytics-lab.svc.cluster.local

# Positive HTTP check to the harmless LAB server.
kubectl -n payments-lab exec pod/payments-client -c probe -- \
  wget -T 3 -qO- http://analytics-api.analytics-lab.svc.cluster.local:8080/

# Negative HTTP check from a differently labeled client to the exact same target/port.
kubectl -n payments-lab exec pod/payments-other -c probe -- \
  wget -T 3 -qO- http://analytics-api.analytics-lab.svc.cluster.local:8080/
```

**Expected:** when both default-deny and scoped allow policies enforce properly, `payments-client` completes HTTP successfully while `payments-other` cannot connect to the same endpoint/port. Note `payments-other` could also fail **DNS egress** depending on `allow-cluster-dns`: Section 6.4 used `podSelector: {}` granting DNS to all Payments Pods when properly targeted. If name resolution fails, do not report ingress DENY since packets never reached the target; fix DNS first. `wget -T` uses BusyBox syntax—verify flags in your lab image.

### 16.6. Reliable Negative Tests Require a Positive Control

`wget` against a stopped server fails even if NetworkPolicy allows everything. Verify the **server is healthy** via a trusted lab admin or allowed client, Service endpoints exist, CNI enforcement is active, DNS/ports resolve accurately, and no stray allow-all egress rule skews behavior. Never use `ping`/ICMP as proof of TCP NetworkPolicy DENY: ICMP semantics are not uniformly standardized in NetworkPolicy.

### 16.7. Exercise: Catching the `AND` vs. `OR` Bug

Compare the valid rule in Section 6.3 against this flawed one (**do not apply**):

```yaml
# DO NOT APPLY — flawed example: two list entries produce OR.
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: payments-lab
      - podSelector:
          matchLabels:
            app: payments-client
    ports:
      - {protocol: TCP, port: 8080}
```

In the flawed YAML, the standalone **`namespaceSelector`** item selects every Pod in Payments, while the standalone `podSelector` selects `app=payments-client` Pods **inside the NetworkPolicy's own namespace** (Analytics), rather than ANDing both for Payments clients. This admits unintended sources. The correct rule puts **`namespaceSelector` and `podSelector` inside the same `from` list item**. Indentation/list-shape bugs should have regression tests using policy parsers and connectivity probes.

### 16.8. Evaluating Both Ends of the Connection

| Check ID | Requirement | Observed | Conclusion Criteria |
| --- | --- | --- | --- |
| `NET-LAB-01` | Analytics HTTP server actually healthy | `NOT_RUN` | `READY` when valid endpoint responds |
| `NET-LAB-02` | `payments-client` resolves DNS | `NOT_RUN` | DNS allow verified for exact source |
| `NET-LAB-03` | `payments-client` → `analytics-api`:8080 | `NOT_RUN` | **ALLOW** when lab server returns expected body |
| `NET-LAB-04` | `payments-other` → `analytics-api`:8080 | `NOT_RUN` | **DENY** while endpoint stays healthy for positive control |
| `NET-LAB-05` | `payments-client` → non-allowlisted port | `NOT_RUN` | Requires an active listener to prove policy denial |
| `NET-LAB-06` | CNI supports NetworkPolicy | `NOT_VERIFIED` | Cross-check plugin docs/config + live test |
| `NET-LAB-07` | Zero competing allow-all policies | `NOT_VERIFIED` | Inventory all relevant active policies |
| `NET-LAB-08` | Namespace/Pod labels protected | `NOT_VERIFIED` | Audit RBAC + admission label ownership |

If both positive and negative tests fail, status is **`INCONCLUSIVE`** for network separation—never claim DENY passed. If positive passes and negative also passes, check for `allow-all` policies, wrong selectors, CNI non-enforcement, or altered namespace labels. Because policies selecting the same Pod are **additive**, a default-deny object cannot override an allow-all object.

### 16.9. Cleanup Must Never Delete Namespaces Holding Other Data

After the lab, a trusted platform operator deletes **strictly** the named lab Pod/Service/ConfigMap/NetworkPolicy fixtures after confirming ownership; never run `kubectl delete namespace payments-lab` if the Namespace holds any other data, volumes, or owners. **Never use wildcards like `kubectl delete pods --all -A` or delete real PVs/PVCs.** If quotas, labels, or admission settings were modified for the lab, restore them per platform change records.

### 16.10. Lab B Worksheet

```yaml
# Evidence template, not an executed report.
exercise_id: NS-ISOLATION-NETWORK-LAB-B
cluster_context: NOT_VERIFIED
namespaces:
  - payments-lab
  - analytics-lab
cni_plugin_and_version: NOT_VERIFIED
cni_networkpolicy_support: NOT_VERIFIED
namespace_labels_protected: NOT_VERIFIED
core_dns_labels_and_path: NOT_VERIFIED
default_deny_payments: NOT_VERIFIED
default_deny_analytics: NOT_VERIFIED
effective_policy_inventory: NOT_COLLECTED
server_healthy: NOT_TESTED
positive_http: NOT_RUN
negative_http_other_client: NOT_RUN
dns_resolution: NOT_RUN
ingress_egress_selectors_reviewed: NOT_RUN
controller_network_bypass_assessment: NOT_REVIEWED
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CNI_TEST_REPORT
```

This lab verifies **one TCP path between two Pods**; never claim full network isolation from nodes, `hostNetwork`, storage, API proxies, DNS metadata, or cluster-wide ingress controllers. Those paths require separate threat-model evaluation.

## 17. Lab C — Pod Security Admission and Quotas via Server Dry-Run

### 17.1. Objectives and Pre-Lab Prerequisites

Lab C tests two separate questions: **(a) does PSS/PSA in the Namespace block dangerous Pods?** and **(b) is a tenant bounded by platform resource budgets?** There is no need to launch a privileged Pod or spawn dozens of Pods to exhaust CPU/RAM. Use **`kubectl apply --dry-run=server`** with fixtures in a **sandbox** namespace `payments-lab` already configured with PSA `enforce=restricted` and platform-provisioned quotas.

Read-only preflight:

```bash
# Confirm cluster/namespace owner per lab workflow; read metadata only.
kubectl config current-context
kubectl get namespace payments-lab --show-labels
kubectl -n payments-lab get resourcequota,limitrange

# When permitted, read PSS admission mode and quota usage:
kubectl -n payments-lab describe resourcequota tenant-budget
```

If the Namespace carries only `pod-security.kubernetes.io/warn=restricted` or `audit=restricted`, Pods will not necessarily be rejected. If `ResourceQuota` is missing/unenforced or the auditor lacks RBAC, verify **static policy** only and record `NOT_ENFORCED/INCONCLUSIVE`. Never alter `enforce` labels on production namespaces to complete the lab.

### 17.2. Negative Fixture: Fake `hostPath`, No Docker Socket or Real Secrets

```yaml
# FOR SERVER DRY-RUN / STATIC POLICY TEST ONLY. NEVER APPLY FOR REAL.
# Uses Directory rather than DirectoryOrCreate to avoid host side effects.
apiVersion: v1
kind: Pod
metadata:
  name: deny-hostpath-test
  namespace: payments-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: busybox:1.36
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
      volumeMounts:
        - {name: forbidden-host-mount, mountPath: /host-data, readOnly: true}
  volumes:
    - name: forbidden-host-mount
      hostPath:
        path: /tmp/namespace-boundary-lab-do-not-create
        type: Directory
```

Other `securityContext` fields satisfy basic Restricted requirements so the negative test isolates **`hostPath`**. The fake path points to neither a Docker socket nor real credentials, and `type: Directory` creates nothing on the host. Still, **never create the live Pod**: if the cluster lacks PSA enforcement, it could schedule onto a node unexpectedly. Static analyzers or server dry-run suffice.

### 17.3. Positive Fixture: Restricted Pod with `emptyDir`

```yaml
# POSITIVE FIXTURE for admission; lab use only.
apiVersion: v1
kind: Pod
metadata:
  name: allow-emptydir-test
  namespace: payments-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: busybox:1.36
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
      volumeMounts:
        - {name: tmp, mountPath: /tmp}
  volumes:
    - name: tmp
      emptyDir: {sizeLimit: 16Mi}
```

`emptyDir` is a Pod-lifecycle volume managed by kubelet, unlike `hostPath` pointing at arbitrary host filesystems. It **is writable** despite `readOnlyRootFilesystem: true`, which is normal for scratch space and still requires size limits/quotas and permissions. **Never infer** that an admitted positive fixture proves `busybox:1.36` is scanned/signed under production policy.

### 17.4. Run `kubectl apply --dry-run=server` Only

```bash
# .yaml files created by the learner in a private LAB dir from fixtures above.
# No live kubectl apply; no Pod or node mounts created.
kubectl apply --dry-run=server -f ./deny-hostpath-test.yaml
kubectl apply --dry-run=server -f ./allow-emptydir-test.yaml
```

**Expected:** negative fixture fails with `Forbidden`/PSA Restricted message citing `hostPath`; positive fixture **passes the PSS `hostPath` check**. However, the positive fixture might still fail due to **registry image policy, quota/LimitRange, RBAC, or another admission rule**; read the exact rejection reason. `kubectl apply --dry-run=server` does not invoke kubelet/kernel or prove CNI enforcement. A dry-run rejected because the caller **lacks `create pods` RBAC** does not prove PSA blocked `hostPath`; run using an authorized lab principal able to submit create/dry-run requests without creating live Pods.

### 17.5. Negative Fixture for LimitRange: CPU Above Per-Container Max

Suppose `LimitRange` from Section 8.3 sets `max.cpu: 1`. Submitting a benign Pod requesting/limiting **`2` CPUs** will be rejected by `LimitRange` for exceeding max, even while ResourceQuota has spare capacity. No live Pod is needed to prove it.

```yaml
# DRY-RUN ONLY: intentionally above LimitRange max.cpu=1.
apiVersion: v1
kind: Pod
metadata:
  name: deny-over-limit-test
  namespace: payments-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: benign
      image: busybox:1.36
      command: ["sh", "-c", "sleep 10"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: "2", memory: 32Mi}
        limits: {cpu: "2", memory: 64Mi}
```

Only when a **`LimitRange` with `max.cpu: 1` actually exists** and the admission request is authorized is **DENY for exceeding container max** expected. If quota also fails, the test did not isolate the cause; record which policy rejected it. Never alter production LimitRanges just to trigger lab errors.

### 17.6. Verifying `ResourceQuota` by Calculation Rather Than Pod Floods

Suppose `payments-lab` has `ResourceQuota` `requests.cpu: "2"` and current `Used` per `kube-apiserver` is `1.5` cores. Submitting one new Pod with `requests.cpu: "1"` (and valid remaining fields) projects total requests to **2.5 cores**, exceeding hard `2`, so admission must **DENY** under quota. This calculation plus a server dry-run fixture proves the point cleanly without spawning dozens of Pods.

```text
Quota rule: requests.cpu hard = 2 CPU
Current quota used = 1.5 CPU    (MOCKED data only)
Proposed Pod request = 1 CPU
Projected used = 1.5 + 1 = 2.5 CPU
2.5 > 2  => quota rejection expected, if actual quota state matches
```

If actual quota usage differs from the assumption or a LimitRange max intervenes, report **cannot confirm from example**; run `kubectl describe quota` in the sandbox and isolate one rule. Never run `kubectl run --replicas=1000` or stress tests to “slam quota” on a shared cluster. To verify API behavior without live usage near hard limits, use a **policy test harness mocking admission input/quota state** instead of consuming real capacity.

### 17.7. Confirm Cross-Namespace Negative Failures Are Not Quota Exhaustion

A team A user denied Pod creation in namespace B may get `Forbidden` from **RBAC**; if authorized yet using `hostPath`, from **PSA/VAP**; if missing requests or over budget, from **ResourceQuota/LimitRange**. These causes are **distinct**. When auditing isolation, log `principal`, `namespace`, `verb/resource`, `admission reason`, `policy revision`, and `quota used/hard` so rules are never confused.

### 17.8. Expected Outcomes in a Properly Configured Lab Baseline

| Check | Expected | What Not to Infer if Test Fails |
| --- | --- | --- |
| `ADM-01` fake `hostPath` fixture, PSA restricted enforced | DENY for `hostPath` | RBAC deny or timeout is not PSA proof |
| `ADM-02` positive `emptyDir` fixture | Passes PSS `hostPath` check | May still fail due to quota or image policy |
| `ADM-03` CPU 2 above LimitRange 1 | DENY if LimitRange is active | Do not blame ResourceQuota automatically |
| `ADM-04` projected quota used 2.5 > hard 2 | DENY if live quota matches assumption | Pod flood not needed to prove |
| `ADM-05` PSA `warn` only | May warn, does not enforce deny | Never mark enforce PASS |
| `ADM-06` API webhook/PSA exempted Namespace | May bypass policy | Audit cluster admission config |
| `ADM-07` Pod existing before policy | Not auto-deleted | Inventory + controlled remediation |
| `ADM-08` Pod Restricted yet untrusted image | PSS may PASS while image trust fails | Never treat PSS as a scanner/signature verifier |

### 17.9. Learners Must Read the Exact Server Dry-Run Response

`admission webhook denied request` differs from `quota exceeded` or `user cannot create pods`. Tooling may surface multiple errors; never **“fix”** by widening RBAC, downgrading PSS to `privileged`, deleting quotas, or disabling webhooks. Identify **which control blocked it** and whether it matches intent. If denied due to missing auditor CLI rights, hand off to an authorized lab principal—never use production `cluster-admin` to force a command through.

### 17.10. Lab C Worksheet

```yaml
# Worksheet for reporting test results only.
exercise_id: NS-ISOLATION-ADMISSION-LAB-C
cluster_context: NOT_VERIFIED
namespace: payments-lab
psa_enforce: NOT_VERIFIED
psa_warn: NOT_VERIFIED
psa_audit: NOT_VERIFIED
psa_exemptions_reviewed: NOT_RUN
pod_hostpath_dry_run: NOT_RUN
pod_emptydir_dry_run: NOT_RUN
limitrange_cpu_max: NOT_VERIFIED
over_limit_dry_run: NOT_RUN
quota_hard_requests_cpu: NOT_VERIFIED
quota_used_requests_cpu: NOT_VERIFIED
quota_projected_usage: NOT_COMPUTED
quota_enforcement_test: NOT_RUN
existing_pod_inventory: NOT_RUN
negative_test_failure_reason_verified: NOT_RUN
decision: INCONCLUSIVE
```

**Never mark the lab complete solely because `kubectl` returned a non-zero exit code.** Verify the **exact admission rule** produced the expected denial; otherwise mark `INCONCLUSIVE` and escalate to the platform owner. The lab creates zero real `privileged`/`hostPath` Pods, attempts zero container escapes, and consumes zero cluster capacity.

## 18. Synthesis Case Study: One Cluster for Payments, Analytics, and Untrusted CI

### 18.1. Hypothetical Platform Requirements

A company shares one Kubernetes cluster across `payments-api` (transaction data), `analytics-api` (event analytics), and `ci-pr-runner` (executing pull request code). The team wants lower cost without letting an RCE or misconfiguration in one tenant expose another tenant's data. All Namespaces, digests, and identities in this case study are **hypothetical learning fixtures**, not observations from a live cluster.

| Tenant / Workload | Proposed Namespace | Trust Level | Boundary Requirements |
| --- | --- | --- | --- |
| Payments API | `payments-prod` | Critical, sensitive data | Non-root/PSA Restricted, signed digest, strict IAM, narrow egress, isolated data keys |
| Analytics API | `analytics-prod` | Trusted internal app | Scoped API authz, inbound from Payments when approved, bounded egress, dedicated SA/PVC |
| PR CI Runner | `build-untrusted` | **Untrusted** (runs PR code) | Zero prod secrets/signers/cluster-admin, isolated builder/VM/sandbox, no host Docker socket |
| Platform CNI/CSI/Admission | Dedicated admin namespaces | High-trust infrastructure | Platform admins only; signed images, minimal host/node authority, auditing |
| Shared Gateway/Observability | Dedicated admin namespaces | Shared high-impact | Per-tenant route hostnames, authn/authz, protected ReferenceGrants, separate log access |

**Decision point:** giving `build-untrusted` its own Namespace is **insufficient** when PR code shares a kernel/node with `payments-prod` or the CI runner holds mTLS Docker admin keys. For hostile inputs, add **sandboxes/dedicated nodes/VMs or a separate build cluster**, rather than relying on PSS/RBAC alone.

### 18.2. Defining Acceptance Thresholds per Layer

```yaml
# Conceptual security contract, NOT a Kubernetes CRD.
case_study: MULTI-TENANT-PAYMENTS-001
cluster_trust_class: SHARED_INTERNAL_CONTROL_PLANE
tenants:
  payments:
    namespace: payments-prod
    data_classification: RESTRICTED
    allowed_cross_namespace_network:
      - to: analytics-prod/analytics-api
        protocol: TCP
        port: 8080
        approved_api_scope: ingest-event-only
    serviceaccount_policy: MINIMAL
    pod_security: restricted
    signed_image_digest: REQUIRED
    storage_encryption_key_scope: PAYMENTS_ONLY
  analytics:
    namespace: analytics-prod
    data_classification: INTERNAL
    allowed_ingress_source: payments-prod/payments-api
    pod_security: restricted
    serviceaccount_policy: MINIMAL
  untrusted_ci:
    namespace: build-untrusted
    privileged: DENY
    docker_rootful_socket: DENY
    production_registry_push: DENY
    production_signer_credentials: DENY
    dedicated_sandbox_or_node: REQUIRED
cross_tenant_baselines:
  rbac_clusterwide_grants_to_tenants: DENY
  network_default_deny: REQUIRED
  namespace_labels_protected: REQUIRED
  operator_cross_namespace_references: DENY_BY_DEFAULT
  cni_networkpolicy_implementation: MUST_VERIFY
  csi_backend_isolation: MUST_VERIFY
  resourcequota_and_limitrange: REQUIRED
  admission_policy_enforce: REQUIRED
verification: NOT_RUN
decision: INCONCLUSIVE
```

`PAYMENTS_ONLY`, `MINIMAL`, and `REQUIRED` are policy labels for the case study; live systems must specify **which Kubernetes/Gateway/CSI/IAM tools** enforce them, owners/policy revisions, evidence sources, and test procedures. A security contract file sitting in a repo **enforces nothing** until implemented across the cluster, cloud, and backends.

### 18.3. Security Gates Across the Release Flow

```mermaid
flowchart TD
    SRC[Protected source and tenant CI rules] --> BUILD[Isolated build with scoped registry credentials]
    BUILD --> OCI[OCI digest, SBOM, CVE scan and provenance]
    OCI --> SIG[Trusted signer/issuer and release policy]
    SIG --> RENDER[Render namespaced Deployments/Policies]
    RENDER --> RBAC[RBAC, protected Namespace labels and quota]
    RBAC --> NP[NetworkPolicy/CNI/mesh access contract]
    NP --> PSA[PSA Restricted plus admission validations]
    PSA --> POD[Pod UID / imageID / node runtime]
    POD --> VERIFY[Independent verification and alerts]
    VERIFY --> DEC{All required boundaries pass?}
    DEC -->|yes| ALLOW[Allow the scoped release]
    DEC -->|no| HOLD[Block / hold / security triage]
```

No step ever permits `ci-pr-runner` to touch a rootful Docker/CRI socket or production signing key just to “build fast.” For app images, `signed by trusted publisher` does not guarantee zero `hostPath` or valid NetworkPolicy, and `PSA Restricted` does not verify image signatures; both are separate gates.

### 18.4. Scenario 1: Read-Only RBAC Yet Overly Broad Cloud IAM Role

An auditor verifies the `payments-api` ServiceAccount yields `kubectl auth can-i get secrets -n analytics-prod -> no`, then discovers the Pod holds a cloud IAM role accessing Analytics object storage. **Conclusion:** `K8S_API_RBAC_SCOPED`, yet **cloud identity/resource authorization is not tenant-isolated**; never report `TENANT_ISOLATED`. Perform an IAM review, enforce per-tenant encryption/data access, revoke excess roles, and test dummy data via credential simulators/audits—**never read real buckets** to prove it.

### 18.5. Scenario 2: CNI NetworkPolicy Not Enforced

`payments-prod` and `analytics-prod` both have default-deny YAML, yet the CNI plugin does not implement NetworkPolicy (or node enforcement agents failed). API objects exist, yet a benign probe from an unauthorized Pod still reaches the Analytics echo endpoint. **Conclusion:** `NETWORK_POLICY_SPEC_PRESENT_BUT_NOT_ENFORCED`; platform must restore CNI/agent coverage before traffic isolation can PASS. Never “fix” by blocking DNS namespace-wide and calling every resulting failure a pass.

### 18.6. Scenario 3: One `allow-all` Policy Nullifies Default Deny

A Payments developer adds a NetworkPolicy with `egress: - {}` to fix a service dependency error. All TCP egress from selected Pods is now allowed despite default-deny existing. **Conclusion:** `POLICY_DRIFT_OR_UNAUTHORIZED_ALLOW`; audit tenant NetworkPolicy edit rights, source approvals, additive policy semantics, network tests, and rollout history. The fix is not writing another duplicate default-deny—revoke the **broad allow policy** and enforce allowlists in a layer tenants cannot edit themselves.

### 18.7. Scenario 4: Pod Blocked by PSA While Deployment Was Created

A user creates Deployment `analytics-api` with a `hostPath` mount. The API server admits the Deployment object, while the ReplicaSet fails to spawn Pods under **PSA Restricted enforce**. **Conclusion:** admission blocked the Pod as designed, yet the rollout failed with availability impact; CI needs static PSS validation on controller templates, and SREs must watch ReplicaSet events and source PRs. Never downgrade namespace PSA to `privileged` just to make a Deployment “green.”

### 18.8. Scenario 5: Dedicated Payments Node Pool Yet Team B Adds Tolerations

Taint `dedicated=payments:NoSchedule` guards the Payments node pool, yet the Analytics team has permission to patch Pod templates and adds the matching toleration. Without admission constraints over taints/tolerations and protected node affinity/labels, Analytics Pods become eligible for those nodes. **Conclusion:** `NODE_ISOLATION_POLICY_GAP`, despite separate namespaces. Enforce allowed node placement by workload identity/namespace, protect node labels, and audit runtime placement—never judge solely by whether a taint exists.

### 18.9. Scenario 6: Operator Creates Secrets Outside the Input Namespace

Tenant A can create a namespaced `DatabaseClaim` in A and enters a reference pointing to namespace B. A cluster-wide operator SA processes the reference and writes credentials/Secrets into B without validating ownership. **Conclusion:** `OPERATOR_CROSS_NAMESPACE_CONFUSED_DEPUTY`; fix CR schemas, admission, and controller authorization, narrow the operator SA, revoke newly created credentials, and audit affected resources. In labs, test only **mocked DENY conditions**—never create real resources or cloud DBs outside the sandbox.

### 18.10. Scenario 7: Encrypted StorageClass Yet Shared Key Scope

Two PVCs in two namespaces hold separate volumes, yet the backend uses one shared cloud IAM/KMS role or backup bucket with broad permissions. **Conclusion:** `STORAGE_PVC_SCOPED_BUT_BACKEND_IDENTITY_SHARED`; enforce per-tenant keys/IAM/restore policies and review the CSI operator. `ReadWriteOnce` PVCs do not solve cloud IAM, encryption key scoping, or restore authorization.

### 18.11. Scenario 8: Team A Can Edit Namespace Labels

Using `patch namespaces`, team A adds `security.example.com/tenant=analytics` onto `payments-prod`. A NetworkPolicy or Gateway selector trusting that label can allow unintended traffic or routes. **Conclusion:** `TRUSTED_LABEL_OWNERSHIP_VIOLATION`; lock down Namespace metadata via RBAC/admission, inspect policy selectors using labels, audit changes, and re-test. **Never practice this edit on a real cluster**; use RBAC `can-i` or validation policy fixtures.

### 18.12. Scenario 9: Rootless PR Runner Still Holds Production Signer

A `build-untrusted` Pod mounts no rootful Docker socket, yet holds permission to mint release OIDC identities or access production KMS keys to sign OCI images. Rootless builds lowered host risk, yet **supply-chain integrity is bypassed** via signing authority. **Conclusion:** `UNTRUSTED_BUILDER_HAS_TRUSTED_RELEASE_CREDENTIALS`; isolate trusted release workflows, protected source approvals, signing IAM, registry ACLs, build caches, and provenance verification.

### 18.13. Scenario 10: Shared Cluster Fails Data Isolation Mandates

Compliance determines independent customer tenants must not share a node kernel or control plane. Even if RBAC/NetworkPolicy/PSA/quotas pass, `Namespace-only` **fails the design requirement**. **Conclusion:** `ISOLATION_LEVEL_MISMATCH`; move workloads to dedicated nodes/VM sandboxes/clusters as mandated and audit shared IAM/edge/storage. This is a **policy-non-compliant architecture**, not necessarily an active breach.

### 18.14. Consolidated Decision Matrix

| Case | Can It Be Called “Namespace Isolated”? | Right Decision |
| --- | --- | --- |
| Tight K8s RBAC, broad cloud IAM | **Incomplete** | HOLD per-tenant data access assurance |
| NetworkPolicy YAML exists, CNI doesn't enforce | **No** | BLOCK security assertion, fix CNI |
| Default deny overridden by allow-all egress | **No** | REVOKE unsafe allow rule, regression test |
| PSA blocks `hostPath` Pod | **One control** enforced | FIX workload template; still verify other layers |
| Dedicated node taint yet self-declared tolerations | Does not guarantee node isolation | ENFORCE protected placement/labels |
| CR operator acts in another namespace | **No** | FIX operator validation/SA/IR scope |
| Separate PVCs yet shared backup credentials | Does not guarantee storage isolation | FIX IAM/KMS/CSI/backup scope |
| Protected labels editable by teams | **No** | PROTECT cluster-scoped Namespace metadata |
| Rootless CI yet prod signer exposed | Does not guarantee supply-chain trust | SEPARATE release credentials/identities |
| Regulatory control-plane/kernel separation required | Namespace-only insufficient | ELEVATE to stronger isolation architecture |

### 18.15. Gherkin Acceptance Tests for Multi-Tenant Clusters

```gherkin
Feature: Tenant separation in a shared Kubernetes cluster

Scenario: Team-scoped API permissions are enforced
  Given an observer identity bound only to payments-lab
  When authorization checks query Pods in payments-lab
  Then the expected read-only operations are allowed
  And reading Secrets or creating Pods in analytics-lab is denied

Scenario: Cross-namespace network is denied except an approved flow
  Given both namespaces have effective default-deny policies
  And the CNI supports and enforces Kubernetes NetworkPolicy
  And a narrow allowed flow is configured for payments-client
  When an approved client requests a healthy analytics echo service
  Then the approved TCP port connection succeeds
  And an unapproved client to the same healthy service is denied

Scenario: A hostile Pod configuration does not reach a node
  Given PSA Restricted is enforced for an application namespace
  When a dry-run Pod fixture requests hostPath or privileged access
  Then admission denies the request for the expected policy reason
  And no forbidden Pod is created on any worker node

Scenario: A namespace does not override cluster security boundaries
  Given a tenant requests a cluster-scoped resource or protected label change
  When Kubernetes authorization or trusted admission evaluates the request
  Then the operation is denied unless expressly approved by platform policy

Scenario: A workload creation right does not imply secret isolation
  Given a tenant can create arbitrary Pods in a namespace with sensitive Secrets
  When the security architect evaluates tenant data access
  Then the assessment includes indirect Secret and ServiceAccount use
  And the result is not marked isolated solely because get secrets is denied

Scenario: Quotas do not imply physical node isolation
  Given a namespace has ResourceQuota and LimitRange
  And workloads from two tenants share the same worker kernel
  When the isolation architecture is evaluated
  Then resource fairness is considered separately from kernel isolation
  And stronger sandbox or node isolation is required when the risk policy says so

Scenario: A scanner error cannot become a compliance pass
  Given NetworkPolicy, RBAC or CSI evidence is unavailable
  When the tenant verification report is generated
  Then missing required evidence is marked INCONCLUSIVE
  And the release approval does not claim full tenant isolation
```

These Scenarios are **test specifications**, not yet executed experiments. Every live test run must attach **principal, cluster/namespace/Pod identity, policy revision, CNI/CRI/CSI versions, timestamp, and observed outcome**, never marking `PASS` solely from valid YAML.

### 18.16. Synthesis Worksheet for Evaluation Teams

```yaml
# Mock verification form; data not yet collected.
assessment_id: MULTI-TENANT-PAYMENTS-001
service: DEVSECOPS_CONTAINER_SECURITY
cluster_identity: NOT_VERIFIED
tenant_namespaces:
  - payments-prod
  - analytics-prod
  - build-untrusted
approved_tenant_profiles: NOT_COLLECTED
namespace_label_ownership: NOT_REVIEWED
user_and_sa_rbac_boundaries: NOT_RUN
indirect_pod_creation_privileges: NOT_REVIEWED
networkpolicy_inventory: NOT_COLLECTED
cni_networkpolicy_enforcement: NOT_TESTED
positive_negative_tcp_tests: NOT_RUN
psa_enforce_exemptions: NOT_REVIEWED
pod_image_signer_and_runtime: NOT_VERIFIED
quota_limitrange_and_priority: NOT_REVIEWED
node_colocation_isolation_level: NOT_VERIFIED
csi_pv_iam_kms_and_reclaim: NOT_REVIEWED
operator_webhook_cross_namespace: NOT_REVIEWED
gateway_referencegrant_and_hostnames: NOT_REVIEWED
shared_telemetry_tenant_access: NOT_REVIEWED
untrusted_ci_signer_separation: NOT_VERIFIED
assessed_residual_risk: NOT_EVALUATED
approver: NOT_ASSIGNED
final_decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_AUDIT_REPORT
```

On a lab cluster, record actual observations from API/CNI/admission/CSI/CI with owners and timestamps; never turn `NOT_RUN` into `PASS`. Create Namespaces/Pods only in approved sandboxes, and never run cleanup deleting an entire Namespace if unrelated data exists.

## 19. Drift Monitoring, Policy Governance, and Responding to Boundary Crossings

### 19.1. Onboarding Must Provision Complete Controls

Creating a Namespace does not create strong isolation. Platform onboarding must provision **owners, protected labels, RBAC/ServiceAccounts, default-deny NetworkPolicies, enforced Pod Security Admission, ResourceQuota/LimitRange, image digest trust, storage/IAM boundaries, and drift monitoring**. Never emit `TENANT_ISOLATED` merely because a Namespace object exists. Record each policy revision, test result, approver, and evidence expiration.

### 19.2. CI/GitOps Must Validate Effective Config, Not Raw YAML Alone

Helm/Kustomize/Operator templates can differ from reviewed source files; mutating admission can also inject sidecars or alter fields post-submission. Pipelines should render exact `values`/overlays and validate **RoleBinding subjects, Namespace labels, NetworkPolicy selectors, PSS/PSA state, `hostPath`/`privileged`, Quota/LimitRange, routes/ReferenceGrants, and OCI image identities**. Post-deploy, gather **actual RBAC/CNI/CSI/Pod runtime evidence** instead of trusting `GitOps Synced` alone.

```mermaid
flowchart TD
    PR[Reviewed tenant and workload config] --> R[Render effective manifests]
    R --> S[Typed RBAC, Network, Pod and Storage policy validation]
    S --> T[Safe sandbox negative and positive tests]
    T --> D[Approved GitOps rollout]
    D --> O[Independent cluster/CRI/CNI/CSI observations]
    O --> Q{Evidence fresh, in scope and compliant?}
    Q -->|Yes| P[Scoped verification record]
    Q -->|No| H[Block or investigate]
```

### 19.3. Never Let Tenants Modify Controls That Policies Depend On

Permissions requiring strict protection include **patching Namespace labels/PSA enforcement, creating ClusterRoleBindings, editing admission webhooks/Policies/Bindings, modifying Node labels/taints, altering CSI/CNI operators, choosing RuntimeClasses/StorageClasses, creating CRDs, and deploying high-priority workloads**. If a tenant can edit their namespace's NetworkPolicies, they can open egress with allow-all; the cluster security tier needs **independent guardrails** and auditing rather than relying on a default-deny policy tenants can override.

### 19.4. Auditing Kubernetes API with Strictly Needed Metadata

```bash
# READ-ONLY for platform auditors with matching scope/permissions.
kubectl get namespaces --show-labels
kubectl get clusterrolebindings
kubectl -n payments-lab get roles,rolebindings,networkpolicies
kubectl -n analytics-lab get roles,rolebindings,networkpolicies
kubectl -n payments-lab get resourcequotas,limitranges
kubectl -n analytics-lab get resourcequotas,limitranges
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

Never run `kubectl get secrets -A -o yaml`, never print JWTs/SA tokens/registry keys, and never dump raw audit outputs containing tenant identities into public logs. If the API version lacks a resource type, record `NOT_APPLICABLE` with rationale; if the auditor lacks RBAC or the collector fails, record `INCONCLUSIVE`—never assume policies are absent or compliant.

### 19.5. Runtime Inventory Must Observe Actual Pods and Containers

```bash
# PodSpec/status metadata strictly in authorized namespaces.
# Never dump raw env, credentials, or Secret values.
kubectl -n payments-lab get pods -o json \
  | jq '[.items[] | {pod: .metadata.name,
                     uid: .metadata.uid,
                     node: .spec.nodeName,
                     serviceAccount: .spec.serviceAccountName,
                     hostNetwork: .spec.hostNetwork,
                     hostPID: .spec.hostPID,
                     volumes: [(.spec.volumes // [])[] |
                       {name,hostPath: (.hostPath // null)}],
                     containers: [.spec.containers[] |
                       {name,image,securityContext}],
                     statuses: [.status.containerStatuses[]? |
                       {name,imageID,containerID,ready}]}]'
```

This is **PodSpec/status evidence**—not yet proof of kernel seccomp/LSM or CNI NetworkPolicy enforcement. Pods created before enabling PSA Restricted may still be running; unstarted Pods lacking `containerID`/`imageID` cannot pass runtime compliance. Also inspect **init containers, injected sidecars, ephemeral containers**, and workload `ownerReferences` so nothing is missed.

### 19.6. Changes That Must Automatically Trigger Re-Evaluation

| Change | Potential Risk | What to Re-Verify |
| --- | --- | --- |
| New ClusterRoleBinding, RoleBinding subject, or aggregated ClusterRole | Opens API access across tenants | `kubectl auth can-i` matrix for exact principals |
| Namespace labels and PSA exemptions | Bypasses NetworkPolicy/Gateway/admission selectors | Protected-label ownership, effective PSS mode |
| NetworkPolicy / CNI host policies | Additive allows can open cross-ns traffic | Positive/negative benign TCP probes + CNI version |
| Gateway HTTPRoute/ReferenceGrant/Ingress | Shifts hostnames, TLS Secrets, or backends across Namespaces | ParentRef/`allowedRoutes`, ReferenceGrant, host ownership |
| CRD/operator/webhook version | Cluster controller can widen namespace refs or fail open | Operator SA, validation, admission scope/failure mode |
| StorageClass/PV/CSI/KMS/backup policy | Widens data/restore and cloud identity scope | PV/PVC bindings, IAM/retention/encryption audit |
| Node/CRI/kernel/RuntimeClass | Alters Linux/kernel sandbox and co-residency assumptions | Runtime node placement, seccomp/LSM checks |
| ResourceQuota/LimitRange/PriorityClass | Capacity/preemption/noisy-neighbor impact | Quota Used/Hard, scheduler events, policies |
| CI signer/registry workflow | Untrusted image could deploy into tenant | OCI digest, signer identity, provenance, SBOM scans |
| SA/cloud IAM/Secret rotations | Resource access shifts without PodSpec changes | Identity authorization and credential usage audits |

A `PASS` report at T0 is invalid at T1 once principals, Pod UIDs, CNI, policies, or namespace labels change. Cache verification keyed by **cluster identity + namespace/Pod UID + policy revision + observation timestamp**, never by Namespace name alone.

### 19.7. Compliance States Should Separate Configuration from Enforcement

| State | Meaning | Action |
| --- | --- | --- |
| `CONFIG_PRESENT` | Namespace/Policy/API objects exist | Proceed to verify RBAC/CNI/CRI/CSI enforcement |
| `RBAC_VERIFIED` | Rights checked for specific user/SA | Check indirect permissions and cluster scopes |
| `NETWORK_VERIFIED_IN_SCOPE` | Valid positive/negative tests with supported CNI | Assert strictly for tested flows/paths |
| `POD_SECURITY_ENFORCED` | PSA/VAP rejects expected fixtures and live Pod inventory complies | Image/kernel/secret controls still needed |
| `APPROVED_CROSS_TENANT_FLOW` | An API/port/identity flow is explicitly approved | Monitor authz, logs, and expiration |
| `APPROVED_INFRA_EXCEPTION` | Agent holds narrow host privilege with owner/expiry | Review regularly; never share with apps |
| `SECURITY_BOUNDARY_VIOLATION` | Cross-tenant RBAC/network/storage/Pod rights violate policy | Block/Hold and security triage |
| `NOT_ENFORCED` | Policy set to warn only, unsupported CNI, or mismatched binding | Fix enforcement; never report PASS |
| `INCONCLUSIVE` | Missing RBAC/CSI/CNI audit, or collector/parser failed | Gather evidence; fail closed per risk tier |
| `STALE_EVIDENCE` | Cluster/Pod UID/policy/Node changed post-snapshot | Re-collect; never reuse stale report |

A scanner returning an empty list due to missing RBAC or API errors **is not proof of zero issues**. Outputs must log confidence, source, owner, timestamp, and exact audited tenants and resources.

### 19.8. Playbook When Cross-Namespace Privilege Crossing Is Detected

**Signals:** a new RoleBinding/ClusterRoleBinding grants tenant A API rights in B, CNI flows show unauthorized traffic, an operator writes Secrets outside the input namespace, or a Gateway route points to the wrong backend. Distinguish **misconfiguration/exposure** from **observed misuse**: holding a permission does not prove a token was used or data exfiltrated.

1. **Identify:** cluster, namespaces A/B, principal (user/SA/CI), verb/resource or source/destination flow, exact Pod UID/node/`imageID`, policy revision, and timestamp.
2. **Classify:** exposure vs. unauthorized access vs. confirmed data/host compromise; correlate API audits, CNI flows, operator/CSI/Gateway logs, and IAM records.
3. **Preserve evidence:** save RoleBindings, NetworkPolicies, Namespace labels, CR/route history, CI/GitOps commits, and audit logs in restricted storage **without extracting raw JWT/Secret values**.
4. **Contain:** under security review, revoke excess grants, block unsafe routing and exposed credentials while avoiding recklessly breaking stateful/available workloads.
5. **Assess blast radius:** inspect Pod creation/exec, operators, storage/backups/cloud IAM, shared ingress/telemetry, and node/kubelet runtime if host exposure occurred.
6. **Remediate:** fix GitOps/admission/RBAC/NetworkPolicy/CSI/controller sources, roll back narrowly if needed, and test negative sandbox fixtures before promoting.
7. **Re-verify:** re-collect effective RBAC, CNI positive/negative flows, PSA/PodSpec, OCI image identities, storage/IAM boundaries, node placement, and rotated credentials.
8. **Post-incident review:** root cause, policy regression tests, owners/deadlines, event triggers, risk acceptance, and exception expirations.

**Never run `kubectl delete namespace` for containment** and never bulk-delete stateful Pods or PVs before IR/SRE assessment. Deleting a Namespace triggers data loss and wipes forensic evidence. If node compromise is suspected from `privileged`/host sockets, fixing Namespace RBAC alone does not clean the node; investigate node/CRI/IAM and rebuild nodes per runbook.

### 19.9. If CNI Policies Cause an Outage, Never Leave All Egress Open Permanently

After enabling default-deny, apps can lose DNS, metrics, or databases. Check Service endpoints, CNI policy/flow logs, namespace selectors, source Pod labels, DNS destinations, and healthy control endpoints. Add **narrow allow rules** to the exact backend/protocol/port and test positive/negative paths. An `egress: - {}` “quick fix” opens all destinations and erases team isolation; any emergency override requires a **risk approver, tight scope, expiration, and monitoring**.

### 19.10. Node Agent Exceptions Must Never Extend to App Tenants

A CNI/CSI/log collector DaemonSet may need `hostPath`, `privileged`, or `hostNetwork`, yet that belongs to the **platform trust tier**, not “any tenant Pod.” Exceptions require exact namespace, controller UID/image digest/signer, ServiceAccount, node pool, host path/mode/capabilities, compensating controls, owner, approver, expiration, and auditing. Never flip `payments-prod` to PSA `privileged` just to let an agent run alongside untrusted apps.

### 19.11. If Host Compromise Is Suspected, Fixing a RoleBinding Is Not Enough

If evidence shows a Pod used a Docker/CRI host socket or privileged capability to control the node, blast radius can reach kubelet identity, volumes, and co-resident Pods. SRE/IR may have to **cordon/drain/rebuild nodes**, rotate exposed credentials, and verify storage/cloud access and data integrity. Yet sharing a worker node with another tenant **does not by itself prove** compromise occurred; distinguish risky config, suspected misuse, and confirmed compromise.

### 19.12. Incident Records Must Exclude Secret Contents

```yaml
# Case record template; NOT an actual incident.
incident_id: TENANT-BOUNDARY-LAB-001
trigger: UNAUTHORIZED_CROSS_NAMESPACE_ACCESS
cluster: NOT_VERIFIED
source_namespace: payments-lab
target_namespace: analytics-lab
principal: NOT_VERIFIED
pod_uid: NOT_VERIFIED
node: NOT_VERIFIED
resource_or_endpoint: NOT_VERIFIED
api_verb_or_network_protocol: NOT_VERIFIED
policy_revision: NOT_VERIFIED
first_observed_at: NOT_VERIFIED
rbac_effective_permissions: NOT_TESTED
cni_actual_flow: UNKNOWN
operator_csi_gateway_involvement: NOT_REVIEWED
data_exposure: UNKNOWN
host_compromise: UNKNOWN
containment: NOT_DECIDED
source_fix: NOT_IMPLEMENTED
runtime_recheck: NOT_RUN
credential_rotation: NOT_ASSESSED
incident_owner: NOT_ASSIGNED
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
```

`UNKNOWN` does not mean `NO_ACCESS` or `NO_COMPROMISE`; if logs are missing, document coverage gaps and confidence. Never record ServiceAccount JWTs, cloud private keys, Docker socket credentials, raw Kubernetes Secrets, or customer data in tickets.

### 19.13. Close Remediation Using Runtime Results, Not PR Merges Alone

Close only when **effective RBAC/ClusterRoleBindings** no longer grant excess rights, Namespace labels/admission/NetworkPolicies have owners and enforce properly, CNI negative probes from **real source identities** pass, CSI/storage backends and KMS/IAM prevent cross-tenant access, legacy high-privilege Pods are safely remediated, compromised credentials are revoked, and CI regression tests are added. `GitOps Synced` or `kubectl apply` success is no substitute for data-plane proof.

## 20. Misconceptions, Verification Checklists, and References

### 20.1. Claims That Create a False Sense of Isolation

| Inaccurate Claim | Real Limit | How to Verify / Fix |
| --- | --- | --- |
| “Two Kubernetes Namespaces equal two VMs.” | Namespaces partition API resources; Pods can share kernels/workers | Risk-tier node/sandbox/cluster architecture |
| “A Kubernetes Namespace works like a Linux user/mount namespace.” | Two mechanisms at completely different layers | Separate API scope from kernel runtime security |
| “Creating a Namespace creates RBAC and firewalls.” | Separate Roles/Bindings/NetworkPolicy/PSA required | Onboarding policies + enforcement tests |
| “`kubectl get pods -n A` omits B's Pods, so A cannot talk to B.” | API list scope does not block TCP/IP | CNI NetworkPolicy and benign traffic probes |
| “A `RoleBinding` referencing a ClusterRole is cluster-wide.” | RoleBinding scopes namespaced rules strictly to that namespace | Distinguish `ClusterRoleBinding` and effective rights |
| “A ClusterRole named `view` never holds sensitive rights.” | Aggregation/rules vary per cluster | Inspect live rules and test principals |
| “A Role lacking `get secrets` means Secrets cannot be read.” | Arbitrary Pod creation/exec can open indirect paths | Separate SAs/secrets and gate workload creation |
| “ServiceAccount `app` in A and B share one identity.” | Principal string includes namespace | Bind exact `system:serviceaccount:ns:name` |
| “`automountServiceAccountToken: false` means zero credentials.” | Secret volumes, cloud IAM, and sidecars still supply identities | Inventory every credential source and scope |
| “`pods/exec` can be granted like metadata read access.” | Executes commands in containers and reads mounts | Break-glass RBAC and audits; never grant broadly |
| “Any user who can create Roles can grant themselves `cluster-admin`.” | `escalate`/`bind` block direct abuse, yet indirect paths exist | Review roles/bindings + Pod creation |
| “B's Service DNS name is secret thanks to Namespaces.” | DNS can resolve names across namespaces | Configure separate DNS privacy controls if needed |
| “NetworkPolicy in Namespace A automatically protects B.” | Policies select destination Pods inside their own namespace | Place matching ingress/egress policies on both sides |
| “Default-deny beats any allow rule.” | Standard NetworkPolicy allow rules are **additive** | Inventory all policies selecting the Pod |
| “`namespaceSelector: {}` in an allow rule picks only the current Namespace.” | It matches all namespaces | Protected labels, exact selectors, regression tests |
| “Two entries `namespaceSelector` and `podSelector` create AND.” | Two list items are OR; inside one item is AND | Inspect YAML list indentation |
| “Having NetworkPolicy YAML means the CNI enforces it.” | CNI may not support it or policy agents may fail | Positive/negative TCP tests, CNI telemetry |
| “Default-deny NetworkPolicy blocks only bad traffic, not DNS.” | DNS is egress too and can be blocked | Scoped UDP/TCP 53 allowance to cluster resolver |
| “Failing `ping` proves TCP policy deny works.” | ICMP semantics are inconsistent | Healthy TCP endpoint positive/negative controls |
| “Port 9090 refused proves NetworkPolicy blocked it.” | No listening server also returns refused | Use the same healthy server and alternate client |
| “NetworkPolicy always controls `hostNetwork` Pods.” | `hostNetwork` behavior depends on CNI | Host/node policies, PSA, runtime tests |
| “NetworkPolicy allowing port 443 means API requests are authorized.” | L3/L4 does not authenticate users or HTTP actions | TLS/mTLS and API tenant ownership checks |
| “Developer-applied tenant labels are always trustworthy.” | Tenants can spoof selectors/scopes if allowed to patch | Protect Namespace/Pod auth labels |
| “PSA `warn=restricted` blocks Pod creation.” | `warn` only warns; `enforce` blocks | Verify mode, version, and exemptions |
| “PSA Restricted verifies image signatures and SBOMs.” | PSS governs Pod runtime fields | Separate image signer/provenance/CVE gates |
| “A created Deployment means non-compliant Pods were admitted.” | `enforce` rejects Pods; controllers fail spawning them | CI template lint + ReplicaSet events |
| “Enabling new PSA deletes non-compliant existing Pods.” | Admission does not auto-delete running Pods | Runtime inventory and controlled rollouts |
| “A `privileged: false` Pod cannot touch the host.” | Host sockets/paths, caps, or cloud creds still create risk | Zero `hostPath`/sockets, least identity, LSM |
| “Namespace A cannot affect B's kernel.” | Co-resident Pods on one node share the kernel | Sandboxed runtimes/dedicated nodes per risk |
| “Having taints/tolerations enforces node isolation.” | Tenants can add tolerations unless blocked by policy | Protected labels + admission placement |
| “`ResourceQuota` prevents all noisy neighbors.” | Admission quotas do not cap network/disk/IO/kernel | Node QoS, APF, throttling, dedicated pools |
| “`requests.cpu` is live CPU usage.” | Requests drive scheduling; usage is a separate metric | Distinguish requests/limits/cgroups/`top` |
| “`PriorityClass` is namespaced.” | Cluster-scoped; high priority can preempt other workloads | Restrict class usage and quotas |
| “PVCs in a Namespace ensure tenant-encrypted storage.” | PVs/CSI/KMS/backups can share IAM/backends | Per-tenant keys/ACLs/reclaim/restore audits |
| “`ReadWriteOnce` lets strictly one Pod touch a PVC.” | Can be shared by multiple Pods on the same node per driver | Check RWO/RWOP/CSI semantics |
| “`Retain`/`Delete` is always safe.” | Data retention vs. deletion depends on lifecycle | Controlled reclaim/erasure/backup policies |
| “A namespaced CR cannot make an operator act in another Namespace.” | Cluster-wide operators can be confused deputies | CR validation/reference ownership + bounded SA |
| “Team A's webhook only affects Namespace A.” | Config/selectors can match many namespaces | Cluster-scoped webhook governance |
| “Gateways/Ingresses are namespaced, so hostnames cannot collide.” | Shared controllers/listeners/TLS policies have broad impact | Host ownership, `allowedRoutes`, `ReferenceGrant` |
| “`ReferenceGrant` can be issued by the source namespace.” | Cross-ns references normally require a grant in the **target** | Verify grant owner, location, and scope |
| “A virtual control plane isolates tenant kernels.” | Shared worker data plane can still co-locate Pods | Sandboxes/dedicated nodes/clusters |
| “One passing check suffices forever.” | Policies, labels, Pod UIDs, credentials, CNI, CSI change | Event triggers and time-bound evidence |
| “Auditor `Forbidden` error = target SA lacks permissions.” | Auditor may simply lack impersonation rights | Check impersonation authorizer; never fake results |
| “Zero findings despite collector failure means zero flaws.” | Missing evidence is `INCONCLUSIVE` | Fail-closed/retry/review per tier |
| “Deleting a Namespace is harmless cleanup.” | Deletes many resources and can trigger storage reclaim | Owner approval, backup/retention/IR checks |

### 20.2. Namespace Design and Tenant Scope Checklist

- [ ] Defined **who the tenant is**, which workloads share trust levels, data classification, and regulatory/SLO needs.
- [ ] Namespace names are collision-free across the cluster with clear owners and onboarding/offboarding lifecycles.
- [ ] Application workloads, untrusted build code, and privileged node agents are **never lumped together** merely under one owning team.
- [ ] Maintained a list of **cluster-scoped resources** tenants must never edit: Namespaces, Nodes, ClusterRoleBindings, CRDs, webhooks, StorageClasses, RuntimeClasses, PriorityClasses.
- [ ] Namespace labels used for authorization/network/admission/Gateway are platform-managed and audited, never tenant-declared.
- [ ] Formal decision documented on shared nodes/kernels, dedicated node pools, sandboxed runtimes, virtual control planes, or dedicated clusters.
- [ ] Taints/tolerations/node selectors/affinity are admission-bound by identity so pools cannot be spoofed.
- [ ] New Namespaces are never marked `READY` until RBAC/PSA/NetworkPolicies/quotas/identities are provisioned and tested.
- [ ] Shared platform components have owners, signed image digests, RBAC, cloud IAM, and upgrade/IR plans.
- [ ] Every exception carries an ID, approver, exact scope, compensating controls, expiration, and next review date.

### 20.3. Control-Plane RBAC, SA, and Secrets Checklist

- [ ] Team A users/groups/CI/bots/ServiceAccounts hold strictly approved verbs/resources/subresources in scope.
- [ ] RoleBindings audited for `subjects.kind/name/namespace` and `roleRef`; zero unintended cross-Namespace subjects.
- [ ] ClusterRoleBindings and aggregated roles audited; no overly broad `system:authenticated`, `system:serviceaccounts`, or `cluster-admin`.
- [ ] Create/patch rights on Pods/Deployments plus `pods/exec`, `pods/attach`, `pods/portforward`, and `pods/ephemeralcontainers` treated as execution/data-access privileges.
- [ ] **Indirect access** evaluated: arbitrary Pod creation can reference Secrets or ServiceAccounts in that Namespace.
- [ ] `serviceaccounts/token`, `escalate`, `bind`, and RBAC admin permissions restricted strictly to trusted principals.
- [ ] SAs not needing the Kubernetes API set `automountServiceAccountToken: false`; others use projected tokens with narrow audience/TTL and tight RBAC.
- [ ] Cloud workload identities, mTLS Docker credentials, SSH/registry keys, log collectors, and secret injectors grant zero cross-tenant access.
- [ ] `kubectl auth can-i`/permission simulators run against exact principals; auditors lacking impersonate rights never declare an SA lacks access.
- [ ] Cross-namespace RBAC negative test evidence includes **cluster context, principal, verb/resource/ns, timestamp, and observed output** without printing JWT/Secret values.

### 20.4. Network, DNS, Gateway, and Application Checklist

- [ ] CNI genuinely **supports and enforces NetworkPolicy**, not merely storing API objects.
- [ ] Each tenant has default-deny ingress/egress in appropriate trust zones with **zero unintended `allow-all` policies**.
- [ ] All applicable NetworkPolicies evaluated under **additive allow semantics**, including operator/mesh policies.
- [ ] `namespaceSelector` and `podSelector` follow exact **AND within one list item / OR across items**; no uncontrolled `namespaceSelector: {}` wildcards.
- [ ] Source/destination Pod and Namespace labels affecting traffic rules are protected from untrusted edits.
- [ ] UDP/TCP 53 DNS to the **real** cluster resolver is narrowly allowed; never open all egress to fix DNS.
- [ ] **Live positive HTTP/TCP control endpoint** and **negative test from unauthorized source** target the same destination to prove DENY.
- [ ] Never use ICMP `ping` or `connection refused` on an unlistened port as NetworkPolicy enforcement proof.
- [ ] Node traffic, `hostNetwork`, NAT, LoadBalancers, NodePorts, API proxy/`port-forward`, and CNI host policies evaluated separately.
- [ ] HTTPS/mTLS, ServiceAccount/workload identities, and app tenant-ID authorization enforced at the application layer rather than trusting IPs/Namespaces alone.
- [ ] Gateway/Ingress hostnames, listener `allowedRoutes`, cross-ns `ReferenceGrants`, and backend owners reviewed.
- [ ] Shared DNS, logs, metrics, and traces do not expose PII, credentials, or service topology against policy.
- [ ] Connections predating a network policy update handled per CNI semantics rather than assumed dropped automatically.

### 20.5. Pod Security, Node/Kernel, Quota, and Storage Checklist

- [ ] PSA enforces `restricted` (or appropriate baseline) on app namespaces—not solely `warn`/`audit`; versions and exemptions reviewed.
- [ ] Pod templates and **live running Pods** contain zero `privileged`, `hostPID`/`IPC`/`network`, `hostPath`, or Docker/containerd/CRI sockets outside platform-approved exceptions.
- [ ] Non-root, `no-new-privileges`, dropped capabilities, and seccomp/AppArmor/SELinux applied within runtime/OS support.
- [ ] Init containers, sidecars/mesh injectors, and ephemeral containers all included in security evaluations.
- [ ] OCI image digests, signer identities, SBOMs/provenance, and CVE/secret scans verified **separately** from PSA; signed images never excuse runtime privileges.
- [ ] ResourceQuotas cover CPU/memory requests/limits and Pod/object/PVC counts; LimitRanges set app-appropriate defaults/min/max.
- [ ] `PriorityClass`/preemption, cross-namespace affinity, and node pool rules cannot be escalated freely by tenants.
- [ ] Network, storage I/O, API gateways, DNS, etcd/API server throughput, and device/GPU risks monitored beyond CPU/RAM quotas.
- [ ] Per-tenant PVCs isolated; StorageClass/PV/CSI backends audited for IAM/KMS/encryption/backups/reclaim/restore.
- [ ] `ReadWriteOnce` never misread as single-Pod-only or a data confidentiality guarantee.
- [ ] Shared CSI/CNI/operator agents hold narrow node/cluster rights, signed images, audits, and change control.
- [ ] Sandboxed runtimes/VMs or dedicated nodes/clusters considered for untrusted code when shared-kernel risk exceeds policy.
- [ ] Live Pod UID/`imageID`/node mappings, CNI/CRI versions, and observation timestamps recorded to prevent comparing mismatched objects.

### 20.6. Verification, CI/GitOps, and Incident Readiness Checklist

- [ ] Helm/Kustomize/CRD/Gateway/Namespace manifests rendered with **exact target environment values and versions** before scanning.
- [ ] CI includes negative fixtures for cross-ns RBAC, unauthorized SA/Pod creation, `hostPath`/`privileged`, network OR/AND selectors, missing quotas, and wildcard Gateways.
- [ ] Sandbox labs approved by owners; zero privileged Pods, real Secret reads, runtime socket mounts, or quota floods executed.
- [ ] Each positive/negative test records source identity, destination, policy revision, CNI/PSA versions, and expected vs. observed outcomes.
- [ ] `NOT_RUN`, `NOT_VERIFIED`, `INCONCLUSIVE`, and collector failures are never converted to PASS by dashboards.
- [ ] Changes to Namespace labels, ClusterRoleBindings, CRDs, controllers, CNI/CSI, Gateways, quotas, or CI signers trigger re-audits.
- [ ] Logs and evidence redacted with protected retention and access control; kubeconfigs/tokens never pasted into tickets.
- [ ] IR runbook distinguishes **misconfiguration** from **confirmed unauthorized access** and **confirmed host compromise**.
- [ ] Containment/rollback procedures never wipe entire Namespaces, PVs, or stateful Pods without SRE/IR and backup/evidence plans.
- [ ] Remediations close only when **source + live RBAC/CNI/PSA/runtime/storage + credential revocation** all pass within approved scope/expiry.
- [ ] Compliance conclusions record **cluster, tenants, namespaces, date/time, observed resource UIDs, owner, risk tier, and residual risk**.

### 20.7. “Right Tool for the Right Boundary” Matrix

| What Must Be Restricted? | Primary Mechanism | Concrete Evidence |
| --- | --- | --- |
| User A cannot read B's API objects | Scoped RBAC/authorizers and RoleBindings | `kubectl auth can-i` for exact principal and role reviews |
| Pod A cannot reach Pod B outside allowlist | NetworkPolicy + CNI + app authz | Healthy positive/negative probes, CNI flow logs |
| Normal Pods hold no host-level privileges | PSA Restricted + admission + Linux hardening | Dry-run DENY, live PodSpec, trusted runtime evidence |
| Tenant cannot exhaust CPU/RAM/Pods/objects | ResourceQuota/LimitRange/priority/scheduler controls | Quota Used/Hard, admissions, capacity/usage |
| B's PVC cannot be read/edited/restored by A | PV/CSI/IAM/KMS/backup policies | Backend authorization/encryption/reclaim audits |
| Tenant A cannot hijack B's hostname/backend | Gateway/Ingress policies, ReferenceGrant, TLS ownership | Route/ReferenceGrant policies + route tests |
| Operator cannot act above tenant privileges | Bounded controller SA, CR validation/admission | Negative CR fixtures + controller/audit logs |
| Container RCE cannot take over host | Seccomp/LSM/caps/no host sockets, sandboxes/nodes | Node runtime + host audits, isolation architecture |
| Untrusted CI cannot sign prod releases | Isolated builders, protected OIDC signing workflows | Signed OCI digests/provenance/release approvals |
| Tenant policy edits cannot cause silent drift | GitOps policy ownership, admission, watch alerts | Last approved revision + live effective state |

### 20.8. Official Technical Documentation

Consult these sources to verify APIs and semantics against your **actively running** Kubernetes/Gateway/CNI/CSI versions. Official docs often default to **latest version**, which may differ from your organization's clusters—verify your cluster minor version and platform policies before applying manifests:

1. [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/): namespace models, control/data-plane isolation, node isolation, sandboxes, and virtual control planes.
2. [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): resource API scopes, naming, and lifecycle.
3. [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Roles/RoleBindings, ClusterRoleBindings, `escalate`/`bind`, aggregated roles.
4. [Kubernetes — Authorization and workload privilege escalation](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): Pod creation rights and indirect Secret/ServiceAccount access.
5. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identities and API credentials.
6. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): TokenRequest/projected tokens and `automountServiceAccountToken`.
7. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): defaults, selectors, additive allows, CNI/`hostNetwork` limits.
8. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted fields.
9. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`/`warn`/`audit`, versions, and exemptions.
10. [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): requests/limits, object counts, and cross-namespace affinity scope.
11. [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/): per-container/PVC defaults and min/max.
12. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, capabilities, seccomp, `no-new-privileges`.
13. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): namespaced PVC vs. cluster PV, access modes, and reclaim.
14. [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): dynamic provisioner/CSI/storage backend policies.
15. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validations, Bindings, and failure behavior.
16. [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): node placement and limits of scheduler hints.
17. [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): sandboxed runtime selection and node scheduling.
18. [Kubernetes — API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/): protecting the API server from noisy-neighbor request floods.
19. [Gateway API — Security](https://gateway-api.sigs.k8s.io/docs/concepts/security/): `allowedRoutes`, namespace trust boundaries, and cross-namespace references.
20. [Gateway API — ReferenceGrant](https://gateway-api.sigs.k8s.io/reference/api-types/referencegrant/): consenting to backend/Secret access in the target namespace.

### 20.9. What Cannot Be Concluded from Reading YAML Files Alone

A Namespace YAML with `pod-security.kubernetes.io/enforce=restricted` does not prove running Pods comply; NetworkPolicy YAML does not prove CNI enforcement; one RoleBinding does not rule out another ClusterRoleBinding; a PVC does not prove KMS/CSI data isolation; a Gateway route does not prove API tenant authorization. If any required layer lacks verification, mark `INCONCLUSIVE` and specify the source to check. Every compliance decision holds strictly **within its tested scope and timestamp**; re-evaluate whenever ClusterRoleBindings, Namespace labels, Pods, CNI/CSI, operators, or signer trust change.

## Conclusion

**Kubernetes Namespaces help partition API resources and organize permissions between user groups, yet do not automatically provide strong VM-like or separate-cluster isolation.** Two Pods in separate namespaces can share a kernel/node, exchange network traffic without effective policies, or share exposure from overly broad CSI/CNI/Operators/Gateways. Even RBAC denying `get secrets` is insufficient if a principal can **create Pods using ServiceAccounts/Secrets** or reach external data APIs through broad cloud IAM.

In `DEVSECOPS_CONTAINER_SECURITY`, the right approach is: **identify tenants and protected data → separate namespaces by trust level → constrain RBAC/ServiceAccounts and cluster-scoped rights → enforce default-deny networking via CNI → apply PSA Restricted and Pod/host hardening → set ResourceQuota/LimitRange → enforce CSI/PV/KMS/backup isolation → govern admission, operators, gateways, and shared controllers → monitor runtime, run positive/negative tests, and investigate drift**. For untrusted code or sensitive data, **add sandboxed runtimes, dedicated nodes/virtual control planes, or separate clusters** per your threat model.

**Success is not “we created Payments and Analytics Namespaces,” but having evidence that exact principals cannot perform unauthorized API actions, unwanted traffic is blocked, Pods hold no dangerous host rights, data cannot be accessed through shared backends, and remaining kernel/control-plane risks are properly accepted or isolated.**
