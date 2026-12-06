# Creating Namespaces and Organizing Environments, Teams, or Applications

> **Chapter: Namespace and Metadata.** The `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module helps you master how Kubernetes orchestrates Pods, Deployments, and Services, alongside networking, storage, scheduling, RBAC, and autoscaling. This lesson guides you on dividing resources by environment, team, and application to deploy, update, monitor, and troubleshoot workloads according to **desired state** and safe operational principles.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how namespaces divide **naming scope** and Kubernetes resources, and recognize the limits of namespaces for security and infrastructure isolation.
2. Choose a namespace organization convention by **environment**, **team**, or **application**, and evaluate the trade-offs of combining them.
3. Create namespaces using `kubectl` or YAML manifests, apply labels/annotations, and deploy workloads into the right namespace.
4. Access and diagnose Deployments, Pods, ConfigMaps, and Services across multiple namespaces; understand DNS resolution and reference scope.
5. Apply governance layers commonly paired with namespaces such as **RBAC**, **ResourceQuota**, **LimitRange**, and **NetworkPolicy**; avoid mistaking a namespace for an absolute security boundary.
6. Establish safe workflows for naming, granting permissions, limiting resources, observing, handing over, and cleaning up namespaces.

## 1. What Is a Namespace and What Problem Does It Solve?

A **Namespace** is a Kubernetes resource that helps organize **namespaced resources** within the same cluster. A namespace creates a dedicated naming scope: you can have a Deployment `web` in `commerce-dev` and another Deployment also named `web` in `commerce-prod`, because they are two objects in **two different namespaces**.

Kubernetes commonly uses namespaces to let multiple teams or systems share a single cluster, assign separate permissions, manage quotas, apply policies, and filter monitoring data. A namespace **does not create a new cluster**, does not automatically provide dedicated nodes/CPUs, does not automatically isolate networking or data, and is not synonymous with a complete security boundary.

```mermaid
flowchart TB
    C["Single Kubernetes cluster\nShared control plane and infrastructure"]
    C --> D["Namespace commerce-dev\nDeployment web, Service web, ConfigMap"]
    C --> S["Namespace commerce-staging\nDeployment web, Service web"]
    C --> P["Namespace commerce-prod\nDeployment web, Service web, PVC"]
```

The diagram illustrates three namespaces **within the same cluster**. Even though resource names do not collide, the control plane, node pools, underlying network, storage backend, and cluster-level components may still be shared resources. Stronger isolation may require dedicated node pools, network policies, admission controls, RBAC, resource limits, or **separate clusters**.

### 1.1 Which Resources Belong to a Namespace?

| Namespaced Scope | Cluster Scope (*cluster-scoped*) |
|---|---|
| `Pod`, `Deployment`, `StatefulSet`, `DaemonSet` | `Node`, `Namespace` |
| `Service`, `Ingress`, `NetworkPolicy` | `PersistentVolume`, `StorageClass` |
| `ConfigMap`, `Secret`, `ServiceAccount` | `ClusterRole`, `ClusterRoleBinding` |
| `Role`, `RoleBinding`, `ResourceQuota`, `LimitRange` | `CustomResourceDefinition` (CRD) |
| `PersistentVolumeClaim` (PVC), `Job`, `CronJob` | Some CRD-defined resources may be cluster-scoped |

Do not infer scope solely from `kind` when using **custom resources**: each CRD specifies `spec.scope` as `Namespaced` or `Cluster`. You can query the API served by the cluster directly:

```bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources -o wide
```

Cluster-scoped objects such as `Node` or `Namespace` itself do **not** declare `metadata.namespace`; running `kubectl -n ...` does not turn them into namespaced objects. Conversely, a `Deployment` or `ConfigMap` belongs to **one** specific namespace, and its full identity must be understood by resource type + namespace + name.

### 1.2 Commonly Pre-Existing Namespaces

| Namespace | Typical Purpose | Recommendation |
|---|---|---|
| `default` | Default namespace for many operations when no namespace is specified. | Avoid putting production apps here; use explicit namespaces to prevent accidental operations. |
| `kube-system` | Contains Kubernetes system components or add-ons. | Do not modify/delete arbitrarily; depends on how the cluster is deployed. |
| `kube-public` | May contain public data with specific read scope depending on permissions and objects. | Do not treat this as a default place for applications. |
| `kube-node-lease` | Contains Lease objects for node heartbeat information. | Do not use for application workloads. |

Depending on the environment, additional namespaces created by providers, operators, or platforms may appear. Identify the owner before making changes. A namespace does not directly contain servers/VMs; `Node` remains a cluster-scoped resource.

## 2. Should You Organize Namespaces by Environment, Team, or Application?

A sound strategy must answer: who owns the namespace, which deployment lifecycles need separation, who has update permissions, where policies/quotas are applied, and which environments must be isolated from the rest.

### 2.1 Three Common Organization Patterns

| Organization Pattern | Example | Best Suited When | Trade-Offs |
|---|---|---|---|
| **By environment** | `development`, `staging`, `production` | Few teams, policies and release cycles are divided by environment. | Multiple apps in one namespace may share quotas/permissions and affect each other; harder to attribute ownership. |
| **By team** | `team-commerce`, `team-search` | Each team self-manages a set of workloads and its own access permissions. | Dev and prod for the same team may mix in one namespace; protecting prod becomes harder. |
| **By application/service** | `checkout`, `catalog`, `billing` | Need separate ownership, observability, and policies per system. | Can mix environments without conventions; namespace count grows. |
| **Combined dimensions** | `commerce-dev`, `commerce-staging`, `commerce-prod` or `checkout-prod` | Multiple teams/environments share a cluster and need clear RBAC/quotas/network policies. | Requires naming rules and automation to avoid creating too many ownerless namespaces. |

There is no single convention that fits every organization. For systems with multiple teams and multiple environments, **namespaces by ownership unit + environment** is often an easy-to-operate starting point; for large apps requiring independent policies, you can split further by application. The decision depends on trust levels between teams, acceptable blast radius, workload count, quotas, and authorization mechanisms.

### 2.2 Example Ownership Layout

Suppose the `commerce` team owns `web` and `checkout`:

| Namespace | Owner | Purpose | Recommended Policy |
|---|---|---|---|
| `commerce-dev` | Commerce Team | Feature testing, daily integration. | Small quota, update rights for the team, short lifecycle, test data. |
| `commerce-staging` | Commerce Team and QA | Pre-deployment testing. | Closer parity with prod, restricted deployment rights, stable test environment. |
| `commerce-prod` | Commerce Team and Ops | Running user-facing workloads. | Strict RBAC, clear quota, tested NetworkPolicy, monitoring/alerting, backups, and change control. |
| `search-dev`, `search-prod` | Search Team | Similar ownership scope for the search system. | Policies tailored to each workload's needs. |

Note: separating `commerce-prod` from `commerce-dev` in the same cluster **still shares exposure to failures in the control plane, nodes, network, and add-ons**. If prod requires high isolation (safety, compliance, blast radius, SLA, independent cluster-admin rights), evaluate a **separate cluster** for prod instead of merely renaming a namespace.

### 2.3 Consistent Naming and Metadata Rules

Namespace names should be concise, readable, avoid frequent renames, and use lowercase letters, numbers, and hyphens following the DNS naming constraints enforced by the API server; for example `commerce-dev`, `commerce-prod`, `payments-staging`. Do not put secrets, personal identifiers, or frequently changing values like image tags in names.

An example label/annotation scheme:

| Metadata | Example | Purpose |
|---|---|---|
| `platform.example.com/team` | `commerce` | Identifies the responsible team. |
| `platform.example.com/environment` | `dev`, `staging`, `prod` | Categorizes policies and dashboards by environment. |
| `app.kubernetes.io/part-of` | `storefront` | Identifies the related business system group. |
| `platform.example.com/cost-center` | `cc42` | Supports cost aggregation or resource allocation if tools consume the label. |
| `platform.example.com/owner-contact` (annotation) | `commerce-oncall` | Records support channel/on-call handle; avoid storing sensitive info. |

The `platform.example.com/...` keys here are **illustrative conventions** and must be replaced with domains/keys controlled and consistently enforced by your organization. **Labels do not automatically grant permissions or enforce quotas**: RBAC, admission, policies, and management tools must actually read those labels for them to have operational effect. Anyone with permission to edit namespace labels can also affect policies relying on them; therefore, restrict who can modify sensitive labels.

## 3. Creating Namespaces: Declarative and Imperative Methods

Kubernetes supports creating namespaces directly with `kubectl`, but for environments requiring consistent governance, store manifests in Git for change history and review workflows.

### 3.1 Quick Creation with `kubectl`

First verify you are targeting the right cluster:

```bash
kubectl config current-context
kubectl get namespaces

# Run only on a cluster/lab where you are permitted to create resources:
kubectl create namespace commerce-dev

kubectl get namespace commerce-dev
kubectl describe namespace commerce-dev
```

`kubectl create namespace` **writes to the cluster**; if a namespace with the same name already exists, creation can fail with `AlreadyExists`. For long-term management, use manifests with `kubectl apply` rather than re-running `create` each time.

### 3.2 Declaring a Namespace in YAML

Save the following as `namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce-dev
  labels:
    platform.example.com/team: commerce
    platform.example.com/environment: dev
    app.kubernetes.io/part-of: storefront
  annotations:
    platform.example.com/owner-contact: commerce-oncall
```

Run checks first, then apply:

```bash
kubectl apply --dry-run=server -f namespace.yaml
kubectl diff -f namespace.yaml

# The following command creates/updates the actual namespace:
kubectl apply -f namespace.yaml

kubectl get namespace commerce-dev --show-labels
kubectl get namespaces -l platform.example.com/team=commerce
kubectl get namespace commerce-dev -o yaml
```

`Namespace` is **cluster-scoped**, so do not add `metadata.namespace` to `namespace.yaml`. Here, `kubectl apply` can create a non-existent namespace or update user-managed fields of an existing one; if you already ran `create` in the previous step, `apply` brings labels/annotations to the desired state.

`--dry-run=server` requires connectivity and appropriate permissions, and depends on admission webhooks/policies; `kubectl diff` compares expected changes and may return exit code `1` when differences exist. Neither verifies that workloads will run healthily after namespace creation. Do not `apply` to a production cluster just to test the lesson.

### 3.3 Does a Namespace Have Status?

A Namespace object also has `metadata`, `spec`, and Kubernetes-managed `status`. Under normal operation, `status.phase` is usually `Active`; when requested for deletion and cleaning up dependent resources, the namespace can be in `Terminating`.

```bash
kubectl get namespace commerce-dev -o jsonpath='{.status.phase}'
kubectl describe namespace commerce-dev
```

Do not manually edit `status` to force a namespace active, and do not remove finalizers just because you see `Terminating`: investigate remaining resources, related APIServices/CRDs, and the controller responsible for cleanup.

## 4. Putting Workloads into the Right Namespace

A namespace is only useful when **related resources are created in the right place**. A namespace does not automatically move Pods or Services currently in `default` into the new namespace.

### 4.1 Practice Manifest: ConfigMap, Deployment, and Service

Assuming `commerce-dev` exists, save the following `web.yaml` file. The manifest contains three objects in the **same namespace**; the image and resource limit examples are illustrative and must be adjusted according to real cluster policies.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-settings
  namespace: commerce-dev
data:
  FEATURE_MODE: "demo"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: commerce-dev
  labels:
    app.kubernetes.io/name: web
    platform.example.com/team: commerce
spec:
  replicas: 2
  selector:
    matchLabels:
      app: commerce-web
  template:
    metadata:
      labels:
        app: commerce-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          env:
            - name: FEATURE_MODE
              valueFrom:
                configMapKeyRef:
                  name: web-settings
                  key: FEATURE_MODE
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: commerce-dev
spec:
  type: ClusterIP
  selector:
    app: commerce-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Read the relationships:

- `metadata.namespace: commerce-dev` is set at the **metadata level of each object**, not under `Deployment.spec` or `spec.template.spec`.
- Pods created by the Deployment belong to the **same namespace as the Deployment**. `spec.template.metadata.labels.app: commerce-web` must match the selector of both the Deployment and the Service.
- ConfigMap `web-settings` is referenced by the container via `configMapKeyRef`. With this reference type, the ConfigMap must reside in the **same namespace as the Pod**; it cannot be swapped with a ConfigMap of the same name in `commerce-staging`.
- `Service` named `web` selects Pods with label `app: commerce-web` in namespace `commerce-dev`; a Service does not use its selector to pick Pods in another namespace.
- `Deployment` and `Service` can share `name: web` in one namespace because they belong to **two different resource types**.

### 4.2 Validate Then Deploy on the Lab

```bash
# Ensure the namespace exists and the context is correct.
kubectl config current-context
kubectl get namespace commerce-dev

# Dry-run before writing resources.
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml

# Apply only on a lab cluster permitted for modification.
kubectl apply -f web.yaml
kubectl rollout status deployment/web -n commerce-dev --timeout=120s
```

If `kubectl apply -n commerce-dev -f web.yaml` includes the `-n` flag, that flag must **match** the declared `metadata.namespace`. For repeatable pipelines that resist misapplication, standardize how namespaces are specified and avoid relying on the context's default namespace.

### 4.3 Observe the Right Namespace

```bash
kubectl get deployments,services,configmaps -n commerce-dev
kubectl get pods -n commerce-dev -l app=commerce-web -o wide
kubectl describe deployment web -n commerce-dev
kubectl get service web -n commerce-dev -o yaml
kubectl get endpointslices -n commerce-dev -l kubernetes.io/service-name=web

# Search Pods cluster-wide according to current permissions.
kubectl get pods --all-namespaces -o wide
```

`kubectl get all -n commerce-dev` does **not** list every resource (for example, it omits ConfigMaps, Secrets, NetworkPolicies, RoleBindings, PVCs). When inventorying or auditing permissions, explicitly specify the `kind`s to inspect or use API discovery to identify readable resources.

### 4.4 Context Default Namespace and the `-n` Flag

```bash
# Explicit and read-only query:
kubectl get deployments -n commerce-dev

# This operation writes to the operator's local kubeconfig:
kubectl config set-context --current --namespace=commerce-dev

# Subsequent commands without -n will use the namespace selected in the context.
kubectl get deployments
```

`kubectl config set-context` **does not create or move cluster resources**; it changes the context's default namespace in client configuration. This is convenient for manual operations but can easily cause environment mix-ups if you forget you switched contexts. Scripts, CI/CD, and production runbooks should specify context/namespace explicitly via reviewed configuration mechanisms; when it matters, check `current-context` before running mutating commands.

## 5. Cross-Namespace Access: Services, DNS, and Dependent Resources

**Separating names does not mean blocking connections.** In standard Kubernetes networking, a Pod in namespace A can communicate with an endpoint in namespace B if network routing, Services, and NetworkPolicies allow it. A namespace by itself is not a firewall.

### 5.1 Service Names in DNS

Suppose Service `web` belongs to namespace `commerce-dev`. A Pod in the **same namespace** can typically reach the short hostname `web`; a Pod in a **different namespace** should use a namespace-qualified name:

```text
web
web.commerce-dev
web.commerce-dev.svc
web.commerce-dev.svc.cluster.local
```

`cluster.local` is the **common default cluster domain**, which may differ per cluster. For instance, a Pod in `commerce-staging` calling `http://web.commerce-dev.svc:80` targets the **dev** Service, if DNS and networking allow it. Therefore, configure endpoints accurately so staging/prod does not accidentally send data or requests to dev.

### 5.2 Config, Secret, and Storage References

| Relationship | Scope to Remember |
|---|---|
| Pod references `ConfigMap` or `Secret` via `env`, `envFrom`, volume | Direct name references normally look up objects **in the Pod's namespace**. |
| Pod uses `serviceAccountName` | ServiceAccount is selected from the **same namespace** as the Pod. |
| Pod uses a PVC in `volumes.persistentVolumeClaim` | The PVC is referenced in the **same namespace** as the Pod; PV is a cluster-scoped resource. |
| Service has `spec.selector` | Selects Pods by label **within the Service's namespace**. |
| HTTP client calls a Service from another namespace | Can call via namespace-qualified DNS if network/policy permits. |
| RBAC `RoleBinding` | Grants permissions within the namespace containing the RoleBinding; `ClusterRoleBinding` has a different scope. |

Existing namespaced objects generally cannot be "moved to another namespace" by editing `metadata.namespace`. When migrating an application, you must **recreate the objects in the target namespace**, handle ConfigMaps, Secrets, ServiceAccounts, RoleBindings, PVCs, DNS/Ingress, and associated data; plan a proper migration instead of changing a single YAML line.

## 6. Namespaces Are Policy Attachment Points, Not Automatic Isolation

In a shared cluster, each namespace typically needs answers to at least three questions: **who has what permissions**, **how much may be consumed**, and **which Pods may communicate with whom**. The following mechanisms address different questions and do not replace one another.

### 6.1 RBAC: Restricting Resource Access Permissions

A `Role` defines permissions on resources **within a namespace**; a `RoleBinding` binds a Role (or an appropriate `ClusterRole`) to Users, Groups, or ServiceAccounts within the scope of the RoleBinding. For example, allowing only the authenticated group `commerce-observers` to read Pods, logs, Services, and Deployments in `commerce-dev`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: commerce-observer
  namespace: commerce-dev
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: commerce-observers
  namespace: commerce-dev
subjects:
  - kind: Group
    name: commerce-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: commerce-observer
  apiGroup: rbac.authorization.k8s.io
```

The `commerce-observers` group must **exist in the authentication system connected to the cluster**, and identities must actually carry that claim/group; a RoleBinding manifest does not create users or login groups. You can check the active identity's permissions:

```bash
kubectl auth can-i list pods -n commerce-dev
kubectl auth can-i get pods --subresource=log -n commerce-dev
kubectl auth can-i create deployments.apps -n commerce-dev
```

Permissions can come from **multiple** RoleBindings or ClusterRoleBindings; creating a restrictive Role does not automatically revoke broad permissions granted elsewhere. Do not grant `cluster-admin` to application teams just to resolve a `Forbidden` error; identify the minimum required operation, resource, namespace, and permissions.

### 6.2 ResourceQuota: Resource Budget per Namespace

`ResourceQuota` limits total consumption/requests or object counts within a namespace. Example `quotas.yaml` for a dev environment:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: dev-budget
  namespace: commerce-dev
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "20"
    services: "10"
```

When a quota on total CPU/memory requests/limits is active, Pods lacking required resource declarations may be rejected unless appropriate defaults are provided. **A quota does not guarantee the cluster has enough nodes available**, does not directly throttle network bandwidth, and is not a mechanism for giving each team a dedicated machine.

Observe in practice:

```bash
kubectl get resourcequota -n commerce-dev
kubectl describe resourcequota dev-budget -n commerce-dev
```

Within a namespace, multiple quotas apply simultaneously; limits can trigger `exceeded quota` errors when creating new Pods or resources. Balance `requests`, `limits`, autoscaling, rollout headroom, and spare resource budgets when setting quotas.

### 6.3 LimitRange: Defaults and Per-Container Bounds

`LimitRange` adds default policies, min/max bounds, and request/limit ratios depending on resource type. Example:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: commerce-dev
spec:
  limits:
    - type: Container
      default:
        cpu: 500m
        memory: 256Mi
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      min:
        cpu: 50m
        memory: 32Mi
      max:
        cpu: "1"
        memory: 1Gi
```

`LimitRange` and `ResourceQuota` often work together: LimitRange supplies defaults for containers missing resource config, while ResourceQuota caps total namespace resources. Defaults are typically applied when new objects are created; **they are not a mechanism to rewrite all already-running Pods**. Values in the example are for practice only; verify performance requirements and policies before production use.

### 6.4 NetworkPolicy: Traffic Rules for Pods

By default, namespaces do **not** guarantee traffic blocking between Pods. `NetworkPolicy` specifies ingress/egress rules for selected Pods, but requires a **CNI that supports enforcing NetworkPolicy**. A default policy blocking ingress in `commerce-dev` is expressed as:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: commerce-dev
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

The policy above selects **all Pods in `commerce-dev`** and isolates their **ingress**; it does not automatically block egress, and does not mean all traffic is blocked if other NetworkPolicies permit it. When enforcing this policy, traffic to applications may stop if necessary `allow` rules have not been created yet. Apply only in a lab or after identifying and testing application ingress paths. If blocking **egress** as well, you must account for DNS, APIs, and required network dependencies.

NetworkPolicy works by additive allow rules; there are **no priority-ordered "deny rules"** like in many traditional firewalls. It does not replace RBAC, does not encrypt traffic, and does not automatically prevent Kubernetes API access when an identity already has permissions. For namespace-based policies, you can select namespaces via `namespaceSelector` based on labels managed trustworthily.

### 6.5 A Namespace Still Needs Additional Controls

| Goal | Mechanism Typically Needed |
|---|---|
| Team A cannot read/edit Team B's Secrets | Authentication + properly scoped RBAC; control `cluster-admin` and service account permissions. |
| Dev environment cannot exhaust cluster resources | ResourceQuota, LimitRange, requests/limits, capacity planning, and possibly separate node pools. |
| Dev Pods cannot reach prod services | CNI-enforced NetworkPolicy, egress/ingress controls, network segmentation testing. |
| Pods cannot run with excessive privileges | Pod Security Admission/policies, admission controllers, and proper Pod configuration. |
| A failure in dev does not impact production | Independent infrastructure/cluster design when requirements are strict enough; a namespace alone does not guarantee this. |
| Application data can be recovered | Backups/snapshots and restore tests for databases/PVs; namespaces do not auto-backup. |

For example, `pod-security.kubernetes.io/enforce` labels on a Namespace can control Pod Security Admission policies when the cluster supports/configures this mechanism; changing labels can cause new Pods to be rejected. Configure only according to your cluster version's documentation and after testing workloads. In particular, never treat setting a label like `environment: prod` as a security control if no policy actually validates/enforces that label.

## 7. Monitoring and Operating Across Multiple Namespaces

Once you have many namespaces, common challenges are no longer "can we create it?" but finding the right workload, measuring resources, managing permissions, and tracking changes by environment.

### 7.1 Useful Read-Only Status Commands

```bash
# List namespaces, status, labels.
kubectl get namespaces --show-labels
kubectl get namespace commerce-dev -o yaml

# View workloads only in the dev environment.
kubectl get pods,deployments,services -n commerce-dev
kubectl get events -n commerce-dev --sort-by=.metadata.creationTimestamp

# Look up workload groups across namespaces (depends on RBAC).
kubectl get deployments -A
kubectl get pods -A -o wide

# Check budgets and policies applied in the namespace.
kubectl get resourcequota,limitrange,networkpolicy -n commerce-dev
kubectl get role,rolebinding -n commerce-dev
```

If a Deployment is missing, first check **context, namespace, resource type, and label filters**. Not seeing a resource in output can also be caused by RBAC permissions or API access errors; read the exact message. For rollout issues, inspect `status.conditions`, events, Pod logs, and application metrics to identify the root cause; an `Active` Namespace **does not mean** every Pod inside it is Ready.

### 7.2 Consistent Governance Structure

Every namespace should have traceable metadata: **owner/team**, environment, criticality, on-call person/team, resource budget, RBAC rules, network policies, retention period, data classification, dashboards/alerts, and a backup plan if storing data. Managing this via manifests in Git/GitOps or declarative infrastructure keeps namespaces standardized and reviewable.

For temporary preview/CI namespaces, define TTLs and deletion permissions; for production namespaces, establish proper ownership transfer and change approval processes. Labels/annotations aid discovery and reporting, but maintain an authoritative source of truth for ownership in case metadata becomes stale.

## 8. Namespace Lifecycle, Deletion, and Environment Promotion

### 8.1 Deleting a Namespace Can Delete Many Resources at Once

Deleting a Namespace triggers cleanup of **namespaced resources belonging to that Namespace**. This can remove Pods, Services, Secrets, ConfigMaps, Jobs, RoleBindings, PVCs, or operator-managed objects; data impact depends on the PV's reclaim policy, storage backend, and backup mechanisms. Therefore, **never use namespace deletion as a way to clean up failing Pods**.

Before cleaning up a namespace in an authorized environment, review ownership, list resource types, check PVCs/PVs, finalizers, backups, cross-DNS dependents, and recovery procedures. After a deletion request, a Namespace may sit in `Terminating` while controllers clean up resources. This state is a signal to investigate, **not an invitation to force-delete finalizers**. Forced deletion can leave orphaned resources or unexpected lingering data.

### 8.2 Moving Workloads to Another Namespace

Kubernetes does not support changing an existing object's namespace simply by updating `metadata.namespace`. To promote `web` from `commerce-dev` to `commerce-staging`, prepare manifests in the target namespace, create ConfigMaps/Secrets/ServiceAccounts, verify RBAC, quotas, NetworkPolicy, PVCs, Service/DNS, and related infrastructure; then deploy, verify readiness and traffic, and execute planned routing cutover before cleaning up old resources.

If the workload has persistent data or external clients, prepare a migration/cutover and rollback plan aligned with RPO/RTO. Do not assume copying a PVC's YAML copies the volume contents. Do not use namespace switching as a substitute for data migration.

### 8.3 Common Errors

| Symptom | Common Cause | How to Check/Handle |
|---|---|---|
| `namespaces "commerce-dev" not found` | Namespace not yet created or wrong name/context entered. | `kubectl config current-context`; `kubectl get ns`; create namespace in the right cluster if permitted. |
| `Forbidden` when creating Deployment | RBAC or admission denies the action in the target namespace. | `kubectl auth can-i ... -n`; read exact message, adjust minimum required permissions. |
| Pod `Pending`, reports `exceeded quota` | ResourceQuota exceeded or Pod lacks required requests/limits. | `kubectl describe resourcequota`, `kubectl describe pod`, inspect LimitRange. |
| Service exists but client calls fail from another namespace | Short hostname used from wrong namespace, Service has no ready endpoints, DNS or NetworkPolicy blocks traffic. | Use namespace-qualified DNS; inspect Service, EndpointSlice, policies, and readiness. |
| Pod cannot read ConfigMap/Secret | Wrong name or object is in another namespace; missing required key. | Check object in the **Pod's namespace**, name/key, and events. |
| `kubectl get all` omits Secrets/NetworkPolicies | `all` does not represent all resource types. | Query explicitly `kubectl get secrets,networkpolicies -n ...` per access permissions. |
| Cannot change `metadata.namespace` of an existing resource | Namespace is part of object identity/scope, not an arbitrary movable field. | Plan to recreate in target namespace and migrate dependencies/data. |
| Namespace stuck in `Terminating` | Finalizers, remaining resources, or API/discovery/controller errors. | Investigate remaining resources and controllers; restore proper cleanup before special intervention. |

## 9. Applied Exercise

**Scenario:** The Commerce team has a web application needing dev and staging environments in the same lab cluster. Production has stricter control requirements and they have not decided whether to use a dedicated cluster yet. Establish conventions for `commerce-dev`, `commerce-staging`, and propose an approach for `commerce-prod`.

1. **Design:** specify who owns each namespace, the environment, permission constraints, quotas, network connectivity, and resource retention periods.
2. **Declarative practice:** create `commerce-dev` from `namespace.yaml` in Section 3, and verify with `kubectl get ns -l platform.example.com/team=commerce`.
3. **Deploy:** in the lab only, create the objects from `web.yaml` in Section 4; inspect the Deployment, Pods, Service, and EndpointSlice with `-n commerce-dev`.
4. **Analyze:** explain why Service `web` in `commerce-dev` and Service `web` in `commerce-staging` do not collide on names; what hostname should a Pod in staging call to reach the dev Service?
5. **Governance:** propose a read-only Role/RoleBinding for the QA team; choose a dev quota and identify what mechanism must be added to block cross-namespace connections.
6. **Production assessment:** explain when keeping `commerce-prod` in the same cluster is sufficient and when it should be split into a separate cluster based on blast radius, operations, permissions, and availability.

**Self-check hints:** Object names are distinguished by namespace and resource type; a Pod in staging should call `web.commerce-dev.svc` (subject to DNS/network/policy). RoleBinding grants permissions within the namespace, though permissions granted elsewhere must also be accounted for; quotas cap total budget, while NetworkPolicy with a supporting CNI controls Pod traffic. Separating prod by namespace still leaves it exposed to cluster-wide failures.

## 10. Review Questions

1. Can a Namespace contain nested child Namespaces? If not, how do you represent environment and team structures?
2. Are `Node`, `PersistentVolume`, `RoleBinding`, and `Secret` namespaced or cluster-scoped?
3. Why is `metadata.labels` on a Namespace insufficient to stop the dev team from accessing production?
4. When should you choose `kubectl -n commerce-dev` instead of changing the context's default namespace?
5. Why can the same `name: web` appear in multiple namespaces, and when can a name collision still occur?
6. What problem does each of `ResourceQuota`, `LimitRange`, and `NetworkPolicy` solve?
7. Why should you check ConfigMaps, ServiceAccounts, and PVCs when moving a Deployment to a new namespace?
8. How can deleting a namespace affect namespaced resources and data residing on a PV?

**Summary answers:** (1) There are no nested namespaces; use naming conventions, labels/annotations, and platform policies. (2) Node/PV are cluster-scoped; RoleBinding/Secret are namespaced. (3) Appropriate RBAC, admission, and policies are required; labels alone do not grant or block permissions. (4) When explicit, repeatable commands are needed in scripts/CI and to avoid targeting the wrong environment. (5) Names are unique per resource type and namespace; two Deployments with the same name in the same namespace collide, whereas a Deployment and a Service can share a name. (6) Quota caps total budget, LimitRange sets defaults/bounds per object, and NetworkPolicy controls Pod traffic when supported by the CNI. (7) Direct references are normally within the same namespace; PVC data does not auto-migrate. (8) It can delete workloads, configs, Secrets, and PVCs, and affect data depending on reclaim policy/backups.

## References

- [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — namespace concepts, resource scope, and Service access names.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — resource budget limits per namespace.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — Pod/container limits and defaults within a namespace.
- [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role/RoleBinding and effective scope of permissions.
- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — using NetworkPolicy and CNI enforcement requirements.

## Conclusion

Namespaces are a tool for **organizing resources and naming scopes** within a Kubernetes cluster. Choose an environment, team, or application convention based on ownership and operational needs; create namespaces via manifests with consistent labels; explicitly specify namespaces in Deployments, Services, ConfigMaps, and `kubectl` operations. Then layer on **RBAC, ResourceQuota, LimitRange, NetworkPolicy, admission, monitoring, and backups** to establish real policies. When stronger fault or security boundaries are required, evaluate dedicated node pools or separate clusters instead of expecting namespaces to provide isolation by themselves.
