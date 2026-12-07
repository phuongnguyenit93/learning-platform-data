# RBAC for Service Discovery and Required Resource Read Permissions

## 1. Why Can `kubectl` See Pods While Prometheus Discovers Zero Targets?

A Kubernetes cluster runs Prometheus to scrape metrics from applications, node exporters, and internal services. An operator deploys this config:

```yaml
scrape_configs:
  - job_name: app-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ["payments"]
```

In Kubernetes, Pods in namespace `payments` are running healthily, yet the Prometheus UI shows zero targets, and logs report an error like:

```text
Failed to list *v1.Pod:
pods is forbidden:
User "system:serviceaccount:monitoring:prometheus-sd"
cannot list resource "pods" in API group ""
in the namespace "payments"
```

This is rarely an exporter or PromQL bug. **The Prometheus process has not been authorized by the Kubernetes API server to read Pod lists in the target namespace.**

To fix it accurately, understand three boundaries:

1. **Authentication:** how the Kubernetes API server identifies who Prometheus is calling as—typically the `ServiceAccount` of the Pod running Prometheus.
2. **Kubernetes RBAC authorization:** which API resources the ServiceAccount may `get`, `list`, and `watch`, and in which namespaces.
3. **Scraping metrics:** after resolving target addresses, whether Prometheus can connect over HTTP(S) to `/metrics`, and whether separate tokens, CAs, or network policies apply.

**Service discovery RBAC does not grant access to an application's metrics endpoint.** It governs only reading Kubernetes API objects.

### Learning Objectives

This lesson belongs to the **Kubernetes** chapter, topic **"RBAC for service discovery and required resource read permissions,"** of the `OBSERVABILITY_METRICS_PROMETHEUS` module. The module covers operating time-series metrics from scraping, service discovery, and relabeling to PromQL, TSDB, recording/alerting rules, Grafana, and cardinality/performance tuning.

After this lesson, learners can:

- Distinguish `ServiceAccount`, `Role`, `ClusterRole`, `RoleBinding`, and `ClusterRoleBinding`.
- Explain why Kubernetes service discovery uses the `list` and `watch` verbs.
- Map `kubernetes_sd_configs.role` to the required API groups and resources.
- Grant properly scoped permissions for `pod`, `service`, `endpoints`, `endpointslice`, `node`, and `ingress`.
- Understand auxiliary resource requirements when using `attach_metadata.node`, `namespace`, `deployment`, `job`, and `cronjob`.
- Configure Prometheus to discover only required namespaces using a dedicated ServiceAccount.
- Author **namespaced RBAC** and **cluster-wide RBAC** manifests with least privilege.
- Verify permissions via `kubectl auth can-i` and confirm Prometheus's active ServiceAccount.
- Distinguish Kubernetes API RBAC from kubelet metrics auth, API server `/metrics`, ServiceMonitor selection, and Prometheus Operator RBAC.
- Diagnose 401/403 errors, missing endpointslices, wrong namespaces, dropped targets, down targets, TLS, and NetworkPolicies.
- Apply least privilege, narrow watch scopes, and design safe RBAC change runbooks.

## 2. Path of a Target: From API Object to Sample in TSDB

```mermaid
flowchart TD
    K["Kubernetes API Server"] -->|"Initial LIST / WATCH changes<br/>ServiceAccount Bearer"| SD["Prometheus Kubernetes SD"]
    RB["RBAC: Role + Binding"] -->|"Authorizes resources + verbs"| K
    SA["Pod serviceAccountName"] -->|"Mounted identity/token"| SD
    SD --> META["Metadata labels __meta_kubernetes_*"]
    META --> REL["relabel_configs: keep/drop/replace"]
    REL --> T["HTTP(S) metrics target"]
    T -->|"Scrape /metrics"| ING["Parse + metric relabel + ingest"]
    ING --> TS["Local TSDB"]
    TS --> Q["PromQL / recording rules / Grafana"]
```

### 2.1. Permissions Apply at Different Steps

| Step | What Is Needed? | Does `pods` RBAC Solve It? |
|---|---|---|
| Prometheus locates Kubernetes API endpoint | In-cluster config or `api_server`/`kubeconfig_file` | No |
| API verifies caller identity | ServiceAccount token/CA, kubeconfig | No |
| Read Pod/Service/EndpointSlice objects | RBAC `get/list/watch` in right namespace and API group | **Yes**, for the right resource |
| Turn objects into targets | `kubernetes_sd_configs` and relabeling | Not directly |
| Connect to `podIP:port/metrics` | Pod/Service network route, NetworkPolicy, HTTP auth/TLS | No |
| Scrape kubelet/Control Plane | Endpoint authorization/token/CA, possibly extra K8s API RBAC | Not `pods` alone |
| Query ingested series | TSDB, PromQL, label identity | No |

### 2.2. Kubernetes SD Is Continuous State Watching

Prometheus does not run `kubectl get pods` once and cache addresses forever. It uses API discovery to grab an initial list, then watches changes continuously:

```text
LIST: fetch snapshot of existing objects
  |
  +-- WATCH: receive ADDED / MODIFIED / DELETED events
  |
  +-- When watch closes/expires/compacts:
      resynchronize via list/watch as appropriate
```

Pods change IPs, Services update EndpointSlices, Deployments roll out, or nodes get cordoned. Without `watch`, Prometheus fails to track target churn; without `list`, it lacks the initial snapshot.

### 2.3. Why `get/list/watch` Without `create/update/delete`?

Prometheus Kubernetes SD **reads** API objects without managing or mutating them. A typical role:

```yaml
verbs: ["get", "list", "watch"]
```

- `list`: retrieves the object collection to initialize informers/watchers.
- `watch`: streams object updates.
- `get`: reads a specific object when needed by the implementation; most standard setups grant all three read verbs.

**Never grant** `create`, `patch`, `update`, `delete`, `deletecollection`, `bind`, `escalate`, or `impersonate` for service discovery. Never grant `secrets` read just to inspect Pod labels.

## 3. Authentication vs. Authorization: The Pod's Attached ServiceAccount

A Kubernetes `ServiceAccount` is an identity for workloads/automation scoped to a namespace. When Prometheus runs in-cluster using in-cluster config, it reads the API server endpoint, CA, and ServiceAccount token from:

```text
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
/var/run/secrets/kubernetes.io/serviceaccount/namespace
```

### 3.1. Pod and ServiceAccount

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-sd
  namespace: monitoring
---
# Illustrative Pod/Deployment template snippet; not a complete manifest.
spec:
  serviceAccountName: prometheus-sd
  automountServiceAccountToken: true
```

In a Deployment, `serviceAccountName` sits at `spec.template.spec.serviceAccountName`. On a bare Pod, it sits at `spec.serviceAccountName`. Never apply the `spec` snippet above as a standalone Kubernetes object.

### 3.2. Modern Tokens Are Short-Lived

Kubernetes mounts short-lived projected ServiceAccount tokens rotated automatically by kubelet; when token mounting is enabled, the application uses the refreshed token file. Never create static long-lived token Secrets or copy tokens into ConfigMaps "to make scraping easier."

If `automountServiceAccountToken: false` or policy blocks the token mount, in-cluster discovery fails to authenticate. Implement valid credential injection—**never** enable anonymous auth on the API server.

### 3.3. Exact Identity Seen by the API

A ServiceAccount named `prometheus-sd` in namespace `monitoring` authenticates to Kubernetes with username:

```text
system:serviceaccount:monitoring:prometheus-sd
```

If logs show:

```text
system:serviceaccount:monitoring:default
```

then the Pod is running as the `default` ServiceAccount instead of `prometheus-sd` from your RBAC manifest. Verify the live Pod:

```bash
kubectl -n monitoring get pod <prometheus-pod-name> \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

Replace `<prometheus-pod-name>` with a Pod you are authorized to inspect. Never print ServiceAccount tokens to terminals or logs.

### 3.4. Not Every Pod Needs Kubernetes API Permissions

An exporter Pod simply exposing `/metrics` to Prometheus usually does not need to call the Kubernetes API. Never grant API read permissions to all exporters or to a namespace's `default` ServiceAccount; assign permissions strictly to Prometheus's discovery ServiceAccount.

## 4. RBAC Model: Role, ClusterRole, RoleBinding, ClusterRoleBinding

```mermaid
flowchart TD
    SA["ServiceAccount monitoring/prometheus-sd"] --> B["Binding"]
    R["Role namespace payments"] --> B
    CR["ClusterRole read-resource-pattern"] --> B
    B -->|"RoleBinding in payments"| N["Only namespaced resources in payments"]
    CR --> CBR["ClusterRoleBinding"] --> CL["Cluster-wide permissions per rules"]
```

### 4.1. Role

A `Role` defines rules within **a single namespace**, allowing read access to resources inside that namespace. A namespaced Role cannot grant permissions on cluster-scoped resources like `nodes` or `namespaces`.

### 4.2. ClusterRole

A `ClusterRole` defines non-namespaced rules used for cluster-scoped resources, non-resource URL paths, or reusable templates of namespaced rules.

**Creating a ClusterRole alone grants nothing to any ServiceAccount.** You need a binding.

### 4.3. RoleBinding

A `RoleBinding` lives in a specific namespace; it grants permissions from a Role in that same namespace—or the **namespaced** rules of a referenced ClusterRole—**strictly within the RoleBinding's namespace**.

Importantly, a RoleBinding in `payments` can reference `ServiceAccount monitoring/prometheus-sd`, even though the subject ServiceAccount resides in `monitoring`. Permissions apply **in `payments`**, not `monitoring`.

### 4.4. ClusterRoleBinding

A `ClusterRoleBinding` binds a ClusterRole to ServiceAccounts/users/groups **across the entire cluster** for all applicable rules. It can grant read access to Pods in every namespace or cluster-scoped nodes if included in the role.

Never use a ClusterRoleBinding when you only need to read Pods in one application namespace.

### 4.5. Scope Matrix

| Resource/Goal | Role + RoleBinding | ClusterRole + RoleBinding | ClusterRole + ClusterRoleBinding |
|---|---|---|---|
| Pods in namespace `payments` | **Yes** | **Yes** | Yes, but overly broad |
| Pods in multiple chosen namespaces | One RoleBinding per namespace | One reusable ClusterRole + per-namespace RoleBindings | Yes, but exposes whole cluster |
| EndpointSlices in namespace `payments` | **Yes** | **Yes** | Yes, but broad |
| Nodes (cluster-scoped) | **No** | **No**, RoleBinding cannot grant cluster-scoped access | **Yes** |
| Namespaces metadata (cluster-scoped) | **No** | **No** | **Yes** |
| API server non-resource URL `/metrics` | **No** | **No** | **Yes**, via `nonResourceURLs` rule |

### 4.6. Recommended Pattern

**If only specific namespaces are needed, prefer Role/RoleBinding or a ClusterRole bound per namespace.** Only when true all-namespaces discovery or node/namespace metadata is required should you evaluate a cluster-wide ClusterRoleBinding with tightly scoped rules.

## 5. Permissions Required for Each `kubernetes_sd_configs.role`

Prometheus Kubernetes SD supports roles `pod`, `service`, `endpoints`, `endpointslice`, `node`, and `ingress`. Exact needs depend on version, metadata, and target discovery strategy; the table below summarizes primary and common auxiliary resources.

| SD Role | Primary API Group / Resource | Resource Scope | When Are Auxiliary Permissions Needed? |
|---|---|---|---|
| `pod` | Core API group `""`, `pods` | Namespace | When attaching node/namespace/deployment/job/cronjob metadata |
| `service` | `""`, `services` | Namespace | When attaching namespace metadata |
| `endpoints` | `""`, `endpoints` | Namespace | Often needs `pods` and `services` to enrich target metadata |
| `endpointslice` | `discovery.k8s.io`, `endpointslices` | Namespace | Often needs `pods`/`services` to join metadata |
| `node` | `""`, `nodes` | Cluster | Does not automatically grant kubelet metrics access |
| `ingress` | `networking.k8s.io`, `ingresses` | Namespace | When attaching namespace metadata |
| Pod + `attach_metadata.node: true` | `""`, `nodes` | Cluster | Read/list/watch node objects |
| Role with namespace metadata attached | `""`, `namespaces` | Cluster | Read/list/watch namespace objects |
| Pod + `attach_metadata.deployment: true` | `apps`, `replicasets` | Namespace | List/watch owner ReplicaSets to resolve Deployment metadata |
| Pod + `attach_metadata.job: true` | `batch`, `jobs` | Namespace | List/watch Jobs |
| Pod + `attach_metadata.cronjob: true` | `batch`, `jobs` | Namespace | List/watch Jobs to trace CronJob owners |

**These permissions are for Prometheus Kubernetes SD API reads—not Prometheus Operator controller permissions to create/modify resources.**

### 5.1. Role `pod`

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["payments"]
```

Requires reading `pods` in `payments` to inspect declared container ports and pod metadata. Prometheus emits targets for declared container ports; if a container omits ports, this role can emit a portless target for relabeling.

### 5.2. Role `service`

```yaml
kubernetes_sd_configs:
  - role: service
    namespaces:
      names: ["payments"]
```

Requires reading `services` in `payments`. `role: service` discovers targets from Service ports/addresses per Prometheus semantics—**not individual Pod endpoints**. For per-endpoint targets, use `endpointslice` or `endpoints`.

### 5.3. Role `endpoints` (Legacy API)

```yaml
kubernetes_sd_configs:
  - role: endpoints
    namespaces:
      names: ["payments"]
```

Requires reading `endpoints`; Prometheus also reads `pods` and `services` to attach labels/ports to targets. Kubernetes Endpoints API is deprecated in recent releases (v1.33+ per Prometheus docs); **prefer `EndpointSlice` for new configurations**.

### 5.4. Role `endpointslice` (Current Recommendation)

```yaml
kubernetes_sd_configs:
  - role: endpointslice
    namespaces:
      names: ["payments"]
```

Primary permission:

```yaml
apiGroups: ["discovery.k8s.io"]
resources: ["endpointslices"]
verbs: ["get", "list", "watch"]
```

This role requires the Kubernetes `discovery.k8s.io/v1` API, documented by Prometheus as supported from Kubernetes v1.21+. Put `endpointslices` under the **right API group**; never add it under `apiGroups: [""]`.

If scrapes need service labels, pod labels, and extra container ports, also grant `services`/`pods` in matching scope. Add node/namespace/deployment permissions if attaching that metadata.

### 5.5. Role `node`

```yaml
kubernetes_sd_configs:
  - role: node
```

`nodes` is cluster-scoped. A namespaced RoleBinding cannot grant node read access. You need a ClusterRole and ClusterRoleBinding with `nodes: get/list/watch`; **you do not necessarily need** `nodes/metrics` just to discover node names/addresses.

### 5.6. Role `ingress`

```yaml
kubernetes_sd_configs:
  - role: ingress
    namespaces:
      names: ["payments"]
```

Requires `ingresses` in API group `networking.k8s.io`. Useful for blackbox probing Ingress hosts/paths, though it **does not** automatically make Prometheus scrape app Pod IPs.

## 6. Extra Read Permissions When Using `attach_metadata`

Many Kubernetes SD setups only need `__meta_kubernetes_pod_name`/`__meta_kubernetes_namespace` without watching related API objects. Enabling `attach_metadata` adds **extra API watches**.

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["payments"]
    attach_metadata:
      node: true
      namespace: true
      deployment: true
      job: true
      cronjob: true
```

This example **enables multiple metadata options purely to illustrate permission needs**, not as a default recommendation. If you only need basic `pod` and `namespace` strings, leave these disabled.

### 6.1. Node Metadata

`attach_metadata.node: true` for `pod`, `endpoints`, and `endpointslice` requires cluster-wide `list/watch` on `nodes`. Kubernetes Node labels can be numerous and cluster-wide read access carries security/load impact; review before enabling.

### 6.2. Namespace Metadata

`attach_metadata.namespace: true` for namespace-capable roles requires `list/watch` on `namespaces`. Because `namespaces` is cluster-scoped, a namespaced RoleBinding is insufficient.

**Note:** by default, extra namespace labels/annotations are not attached, yet `__meta_kubernetes_namespace` giving the object's namespace name is still populated. Do not confuse knowing the namespace name with watching Namespace objects.

### 6.3. Deployment Metadata

`attach_metadata.deployment: true` for `role: pod` requires `list/watch` on `replicasets.apps` to follow the Pod's owner reference to its Deployment.

Do not blindly grant `deployments` read solely because the option is named `deployment`; per Prometheus docs, the extra permission required is **`ReplicaSets`**, not necessarily reading all Deployment objects.

### 6.4. Job and CronJob Metadata

`attach_metadata.job: true` or `cronjob: true` for `role: pod` requires `list/watch jobs.batch`. CronJob metadata can be derived from Job owner references. Never grant `cronjobs.batch` by assuming option names match resource names; verify docs/versions if implementations evolve.

### 6.5. Be Careful When Attaching Many Labels

`__meta_kubernetes_*` labels exist for target relabeling; not every meta label belongs on time series. Copying all Pod labels/annotations risks cardinality explosions—especially Pod UIDs, build IDs, or generated hashes. Keep only stable labels needed for queries/recording rules.

## 7. Minimal Design: Prometheus Reading Only `payments` Pods

Requirements:

- Prometheus Pod runs in namespace `monitoring`.
- Uses ServiceAccount `monitoring/prometheus-sd`.
- Needs only `kubernetes_sd_config role: pod` for namespace `payments`.
- Must not list Nodes, Namespaces, Secrets, ConfigMaps, or Endpoints/EndpointSlices.
- Read-only; never mutates resources.

### 7.1. ServiceAccount, Role, and RoleBinding

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-sd
  namespace: monitoring
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-pod-reader
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-pod-reader
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-pod-reader
  apiGroup: rbac.authorization.k8s.io
```

**Read the namespaces in this manifest carefully:** Role and RoleBinding live in `payments`; the subject ServiceAccount lives in `monitoring`. Cross-namespace RoleBinding subjects are completely valid.

### 7.2. Matching Prometheus Job

```yaml
scrape_configs:
  - job_name: payments-pods
    scrape_interval: 30s
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - payments
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        action: keep
        regex: metrics
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Assumes the app container declares a `containerPort` named `metrics` and serves HTTP at `/metrics`. If the port has a different name, `keep` drops the target even though RBAC is right; see the dropped-target troubleshooting section.

**You do not need to grant `services` or `endpointslices`** for this simple `role: pod` job.

### 7.3. Verifying Permissions

```bash
kubectl auth can-i list pods \
  --namespace=payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i watch pods \
  --namespace=payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list secrets \
  --namespace=payments \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

Expected: `yes`, `yes`, `no` when no other bindings exist. Impersonation (`--as`) requires admin/operator privileges on **the user running the check**; if rejected with `Forbidden` on impersonate, you cannot conclude the ServiceAccount lacks permissions.

### 7.4. Never Assume Permissions Exist in Other Namespaces

```bash
kubectl auth can-i list pods \
  --namespace=inventory \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

If the ServiceAccount only has a binding in `payments`, expect `no` (unless bound elsewhere). Negative tests verify least privilege instead of checking only allowed paths.

## 8. Reusing One ClusterRole Bound per Namespace

If Prometheus needs to read Pods in both `payments` and `inventory`, create one reusable read-only ClusterRole and **two RoleBindings**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: prometheus-namespaced-pod-reader
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-pods
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: ClusterRole
  name: prometheus-namespaced-pod-reader
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-pods
  namespace: inventory
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: ClusterRole
  name: prometheus-namespaced-pod-reader
  apiGroup: rbac.authorization.k8s.io
```

**A ClusterRole does not automatically make access cluster-wide.** Each RoleBinding scopes permissions strictly to `payments` or `inventory`. Never swap in a ClusterRoleBinding unless Prometheus genuinely needs to read every namespace.

Prometheus config must align with the same scope:

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: ["payments", "inventory"]
```

### 8.1. Least Privilege and Target Selection Are Two Layers

- RBAC bounds **which objects Prometheus is allowed to read**.
- `namespaces.names` bounds **which objects Prometheus requests to watch**.
- `selectors`/`relabel_configs` determine **which targets get scraped**.

`relabel_configs` `action: drop` **never** narrows Kubernetes API read permissions; Pod metadata is still read over list/watch before being dropped.

## 9. When Cluster-Wide Discovery Is Genuinely Required

A platform Prometheus monitoring the entire cluster may need Pods/Services/EndpointSlices/Nodes across all namespaces. Cluster-wide RBAC can be appropriate there—granting only the exact resources and verbs needed by enabled jobs.

### 9.1. ClusterRole Template for Multiple Discovery Roles

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prometheus-sd
  namespace: monitoring
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: prometheus-kubernetes-discovery
rules:
  - apiGroups: [""]
    resources:
      - pods
      - services
      - nodes
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: prometheus-kubernetes-discovery
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: ClusterRole
  name: prometheus-kubernetes-discovery
  apiGroup: rbac.authorization.k8s.io
```

This template **is not the smallest config** for a single job; it serves genuine cluster-wide Pod, Service, EndpointSlice, and Node discovery. If not using `role: node` or `attach_metadata.node`, remove `nodes`.

### 9.2. Adding Ingress or Legacy Endpoints When Needed

Add **only when matching scrape jobs are enabled**:

```yaml
- apiGroups: ["networking.k8s.io"]
  resources: ["ingresses"]
  verbs: ["get", "list", "watch"]

- apiGroups: [""]
  resources: ["endpoints"]
  verbs: ["get", "list", "watch"]
```

These two blocks are **rule entries to merge into `rules`**, not standalone manifests.

### 9.3. Never Add Secrets Read "Just in Case"

```yaml
# NOT RECOMMENDED for plain Kubernetes SD
- apiGroups: [""]
  resources: ["secrets"]
  verbs: ["get", "list", "watch"]
```

Kubernetes Secrets hold DB credentials, API tokens, and private keys. Normal Pods/Services/EndpointSlices discovery never requires `list secrets`. A Prometheus Operator controller may need separate Secret permissions to manage config; **that is no excuse to let the Prometheus server ServiceAccount read all Secrets**.

## 10. EndpointSlice in Practice: API Group, Auxiliary Permissions, and Migration

Modern Kubernetes favors EndpointSlice over legacy Endpoints for representing Service backend addresses.

### 10.1. Namespaced RBAC Pattern for EndpointSlice

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-endpointslice-reader
  namespace: payments
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-endpointslice-reader
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: prometheus-sd
    namespace: monitoring
roleRef:
  kind: Role
  name: prometheus-endpointslice-reader
  apiGroup: rbac.authorization.k8s.io
```

`services` and `pods` here support **metadata joins and extra container ports** for the `endpointslice` role. Verify your Prometheus version's exact API requests before trimming them.

### 10.2. EndpointSlice Scrape Config

```yaml
scrape_configs:
  - job_name: payments-endpointslice
    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names: ["payments"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_label_app]
        regex: checkout
        action: keep
      - source_labels: [__meta_kubernetes_endpointslice_port_name]
        regex: metrics
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_service_name]
        target_label: service
```

Assumes the Service has label `app=checkout` and an EndpointSlice port named `metrics`. If targets vanish, inspect your Prometheus version's actual metadata labels and the **Service Discovery** tab before widening permissions.

### 10.3. Verifying the Exact API Group

```bash
kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i watch endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list services \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

If listing `endpoints` (core group) succeeds while `endpointslices.discovery.k8s.io` is denied, a `role: endpointslice` job still fails. **Permissions across the two APIs are not interchangeable.**

### 10.4. Common Migration Error

You switch Prometheus Operator `ServiceMonitor` discovery from Endpoints to EndpointSlice by updating Prometheus config alone without adding EndpointSlice RBAC to Prometheus's ServiceAccount.

Result:

```text
endpointslices.discovery.k8s.io is forbidden:
User "system:serviceaccount:monitoring:prometheus-sd"
cannot watch resource "endpointslices"
in API group "discovery.k8s.io"
in the namespace "payments"
```

Fix by adding the EndpointSlice rule in the right namespaces (or ClusterRoleBinding if truly all-namespaces). Never grant `cluster-admin` or `edit` just to silence a 403.

## 11. Node Discovery Differs from Kubelet/Control Plane Metrics Access

With `role: node`, Kubernetes SD reads `nodes` to discover node addresses and metadata. However, **discovering Node addresses does not grant access to scrape metrics**.

### 11.1. Node Discovery

```yaml
- job_name: kubernetes-nodes-discovery
  kubernetes_sd_configs:
    - role: node
```

`nodes get/list/watch` authorizes API object discovery.

### 11.2. Kubelet Metrics via API Server Proxy

Some setups scrape kubelet via:

```text
https://kubernetes.default.svc/api/v1/nodes/<node-name>/proxy/metrics
```

There are **two separate layers** here:

- Kubernetes API node discovery needs `nodes get/list/watch`.
- API proxying to kubelet may require `nodes/proxy` or specific cluster-authorizer permissions; `nodes/metrics` may apply for kubelet metrics/authorization setups.

Never grant `nodes/proxy` by default just for kubelet metrics: it is a sensitive permission requiring risk review and checking your cluster authorization mode. Direct scraping via `https://node:10250/metrics` is governed by kubelet authentication/authorization and network policies.

### 11.3. API Server `/metrics` Is Not Pod Discovery

Rule:

```yaml
nonResourceURLs: ["/metrics"]
verbs: ["get"]
```

grants access to the API server non-resource URL `/metrics` per cluster RBAC rules. It **is not needed** simply to list/watch Pods or EndpointSlices. Conversely, `list/watch pods` never grants GET on API server `/metrics`.

### 11.4. Risk of Granting Broad `nodes/proxy`

`nodes/proxy` can expose broad kubelet API operations through the proxy—far beyond "read metrics." Evaluate against cluster hardening, kubelet authorization modes, and security policy rather than blindly copying a huge legacy ClusterRole.

## 12. Prometheus Operator Has Its Own Permissions, Separate from Prometheus RBAC

Many clusters run **Prometheus Operator**. The Operator controller uses one ServiceAccount to watch CRDs (`Prometheus`, `ServiceMonitor`, `PodMonitor`) and manage config Secrets and workloads. **The Prometheus runtime Pod typically uses a different ServiceAccount** to list/watch Kubernetes API objects.

```mermaid
flowchart TD
    OP["Prometheus Operator SA"] -->|"Watch monitoring CRDs<br/>reconcile workload/config"| API["Kubernetes API"]
    API --> P["Prometheus Pod<br/>SA prometheus-sd"]
    P -->|"LIST/WATCH pods/endpointslices..."| API
    P -->|"HTTP scrape /metrics"| S["Pod / Service target"]
```

Never grant controller permissions like `create/patch Secrets` or `update StatefulSets` to the Prometheus runtime Pod just because Operator holds them. And if Operator can read EndpointSlices while the Prometheus Pod **cannot**, runtime service discovery still fails with `Forbidden`.

### 12.1. ServiceMonitor Selection Differs from Resource Read Permissions

Distinguish selectors:

- `Prometheus.spec.serviceMonitorSelector`: which **ServiceMonitor objects** Operator includes in config.
- `Prometheus.spec.serviceMonitorNamespaceSelector`: which **namespaces containing ServiceMonitors** are searched.
- `ServiceMonitor.spec.namespaceSelector`: which **namespaces containing target Services** are discovered.
- `ServiceMonitor.spec.selector`: selects target Services by Kubernetes labels.
- `PodMonitor` mirrors this for Pods.

An unselected `ServiceMonitor` creates no scrape job; adding RBAC will not fix selectors. Conversely, a selected ServiceMonitor hitting `Forbidden` on `endpointslices.discovery.k8s.io` is a **runtime RBAC** error.

### 12.2. Illustrative CRs

```yaml
# Excerpt from Prometheus CRD, not a full manifest.
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform
  namespace: monitoring
spec:
  serviceAccountName: prometheus-sd
  serviceMonitorSelector:
    matchLabels:
      team: platform
  serviceMonitorNamespaceSelector:
    matchLabels:
      monitoring: enabled
```

```yaml
# ServiceMonitor excerpt, requires matching CRD/operator version.
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: payments
  labels:
    team: platform
spec:
  selector:
    matchLabels:
      app: checkout
  namespaceSelector:
    matchNames: [payments]
  endpoints:
    - port: metrics
```

For both to work together, `payments` must match the Prometheus CR's namespace selector, the Service must carry `app=checkout` with named port `metrics`, the ServiceMonitor must be selected, and the Prometheus runtime SA must have matching API discovery permissions.

### 12.3. EndpointSlice Migration with Operator

When migrating to `EndpointSlice`, synchronize:

1. Operator/CRD version supports EndpointSlice selection, e.g., `serviceDiscoveryRole: EndpointSlice` in applicable versions.
2. Operator generates `kubernetes_sd_configs.role: endpointslice` in Prometheus config.
3. **Prometheus runtime ServiceAccount** has `get/list/watch endpointslices.discovery.k8s.io` in watched namespaces.
4. If Operator itself **creates/manages** kubelet EndpointSlices, those belong to **Operator controller permissions** (which may include create/update/delete), distinct from Prometheus's read-only access.
5. Keep legacy Endpoints RBAC until no jobs still use `role: endpoints`.

### 12.4. Null and Empty Selectors

Prometheus Operator CRDs distinguish null from empty selectors on several fields. A null `serviceMonitorNamespaceSelector` usually restricts selection to the Prometheus CR's own namespace; an empty `{}` selector can match all namespaces. Always verify your CRD version, Helm chart templates, and **rendered** config rather than guessing from another version's `values.yaml`.

## 13. Restricting Namespaces in Both RBAC and Prometheus Config

### 13.1. Only Namespace `payments`

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      names: [payments]
```

Paired with a RoleBinding in `payments`. If `namespaces` is omitted, discovery for a namespaced role asks for objects across **every namespace**. A ServiceAccount authorized only in `payments` fails an all-namespaces list request.

### 13.2. Own Namespace

```yaml
kubernetes_sd_configs:
  - role: pod
    namespaces:
      own_namespace: true
```

If the Prometheus Pod runs in `monitoring`, it discovers `monitoring`—**not application namespace `payments`**.

### 13.3. Multiple Namespaces

```yaml
kubernetes_sd_configs:
  - role: endpointslice
    namespaces:
      names: [payments, inventory]
```

RoleBindings must grant read access in **both `payments` and `inventory`**. Missing one namespace causes partial discovery and `Forbidden` errors for the missing namespace.

### 13.4. Node Role Is Not Namespaced

`nodes` is cluster-scoped. `namespaces.names` or a namespaced RoleBinding cannot grant node read access. Use ClusterRole/ClusterRoleBinding for `nodes` only if genuinely required.

### 13.5. Two Independent Restriction Layers

- RBAC restricts **what the identity is permitted to read**.
- `kubernetes_sd_configs.namespaces` restricts **the client's requested scope**.
- `relabel_configs` filters targets **after discovery**.

A relabel rule dropping all Pods outside `payments` does not reduce API permissions if the client holds a cluster-wide ClusterRoleBinding.

## 14. Kubernetes Selectors and Watch Performance

Prometheus SD supports label/field `selectors` on API resources.

```yaml
scrape_configs:
  - job_name: payments-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [payments]
        selectors:
          - role: pod
            label: "app=checkout"
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep
```

### 14.1. Server-Side Selection Is Not Authorization

`selectors.label: "app=checkout"` tells the API to return a subset of Pods, yet standard Kubernetes RBAC **does not** turn `list pods` into "list only Pods with `app=checkout`." Anyone holding that SA's `list pods` permission in the namespace can still read other Pods via the API.

For strict isolation, use separate namespaces, identities, or strong authorization policies—not discovery selectors.

### 14.2. Many Selectors Can Raise API Load

Per Prometheus docs, each unique selector combination can prevent informer/list-watch sharing across scrape configs. While narrowing objects helps, too many combinations spawn extra watchers. Measure API server request load and Prometheus memory rather than assuming "selectors are always cheaper than relabeling."

### 14.3. `resourceNames` Does Not Filter by Labels

`resourceNames` in RBAC generally does not fit LIST/WATCH across dynamic Pods unless targeting fixed names with compatible fieldSelectors. It is not a general label-based allowlist for Kubernetes SD.

## 15. Relabeling and Cardinality Do Not Replace API Permissions

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: payments
    action: keep
```

This is a **post-discovery target filter**, not an RBAC rule. If discovery watches all namespaces, metadata is still fetched before relabeling drops it.

Priority order for trimming load and permissions:

1. Dedicated ServiceAccount for Prometheus.
2. Namespaced Roles/RoleBindings for required resources.
3. Explicit `namespaces.names`/`own_namespace`.
4. `selectors` after measuring watcher counts.
5. `relabel_configs` keeping exact named ports/annotations.
6. `metric_relabel_configs` filtering samples **after scraping**, without altering API discovery.

Never use `labelmap` to copy all Pod annotations/labels onto time series. Labels like Pod UID, build ID, raw URL, or request ID drive cardinality churn.

## 16. Distinguishing No Target vs. `up=0`

| Observation | Likely Fault Layer | Action |
|---|---|---|
| `pods is forbidden`, zero discovered targets | Kubernetes API RBAC | SA, namespace, resource/verb |
| SD metadata exists, active targets empty | Target relabel drop | Status → Service Discovery |
| Active targets exist, `up=0` | Scrape HTTP/network/TLS/auth | Targets UI, scrape errors |
| `up=1`, expected metric absent | Exporter/metric relabel | Exposition and metric names |
| `ServiceMonitor` exists, no job | Operator selectors | CR selectors/namespaces |
| `endpointslices is forbidden` | Wrong API group/RoleBinding | `discovery.k8s.io` permission |
| `role: node` has targets, kubelet 403 | Kubelet endpoint authorization | Not just `nodes list` |
| Watch succeeds, targets drop out | Selector/metadata/ports | SD events/target labels |

### 16.1. Checking the Prometheus UI

- **Status → Service Discovery:** shows discovered targets and relabel drops.
- **Status → Targets:** active targets, last scrape, and error text.
- **Status → Configuration:** confirms `kubernetes_sd_configs` jobs loaded.
- Logs: look for `Forbidden`, `Unauthorized`, `Failed to list/watch`.
- Prometheus `/metrics`: monitor Kubernetes SD, scrapes, and target counts; check exact metric names for your binary version.

**`up=1` on a discovered target does not prove RBAC across the whole namespace is valid**; a failed watcher can temporarily leave cached targets still scraping.

## 17. HTTP 401 vs. 403 from the Kubernetes API

### 17.1. Unauthorized (401)

```text
Unauthorized
the server has asked for the client to provide credentials
```

Possible causes: unmounted token (`automountServiceAccountToken: false`), expired/wrong-audience credentials, kubeconfig mismatch, or API endpoint/TLS failure. Adding RoleBindings **helps nothing** if the caller is unauthenticated.

### 17.2. Forbidden (403)

```text
User "system:serviceaccount:monitoring:prometheus-sd"
cannot watch resource "endpointslices"
in API group "discovery.k8s.io"
in namespace "payments"
```

The caller is authenticated yet denied **authorization**. Use the exact resource, API group, verb, and namespace from the message to craft a minimal RBAC rule.

### 17.3. HTTP 401/403 from the Metrics Target Itself

An app at `https://checkout:8443/metrics` may return 401/403 to the Prometheus scraper. That is **target application/kubelet authorization**, not Kubernetes API RBAC. Check `authorization.credentials_file`, `tls_config`, and app policies instead of granting `secrets list`.

## 18. Runbook for Auditing Kubernetes API Permissions

### Step 1 — Identify the Runtime ServiceAccount

```bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pod <prometheus-pod> \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
```

If errors cite `monitoring/default`, RBAC bound to `monitoring/prometheus-sd` will have no effect.

### Step 2 — Capture Exact Error Context

Look for `pods/endpointslices/nodes/namespaces`, `list/watch`, API group, and namespace in Prometheus logs. Never suggest `cluster-admin` when logs explicitly show missing `list pods -n payments`.

### Step 3 — Run `kubectl auth can-i` with Impersonation

```bash
kubectl auth can-i list pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i watch pods \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

**Note:** the user running `kubectl --as` needs impersonation privileges; an impersonation denial on the operator does not prove Prometheus's SA lacks permissions.

### Step 4 — Inspect Applied Bindings

```bash
kubectl -n payments get role,rolebinding
kubectl -n payments describe rolebinding prometheus-pod-reader
```

Verify `subjects`, `roleRef`, and namespace. When referencing a ClusterRole, ensure a binding actually links the identity and scope.

### Step 5 — Run Negative Scope Tests

```bash
kubectl auth can-i list pods -n inventory \
  --as=system:serviceaccount:monitoring:prometheus-sd

kubectl auth can-i list secrets -n payments \
  --as=system:serviceaccount:monitoring:prometheus-sd
```

If scoped strictly to Pods in `payments`, expect `no`/`no` absent other bindings. `yes` reveals excessive privileges needing review.

### Step 6 — Verify Runtime Discovery and Scraping

- Did Prometheus config load the expected namespaces/roles?
- Did LIST/WATCH errors clear?
- Do SD targets appear before relabeling?
- Do post-relabel targets have right ports/paths?
- Do HTTP scrapes return 200 or fail on auth/TLS/NetworkPolicy?

## 19. Dedicated Runbook for EndpointSlice Migration

If migrating `role: endpoints` to `role: endpointslice` triggers:

```text
cannot list resource "endpointslices" in API group
"discovery.k8s.io" in namespace "payments"
```

follow these steps:

1. Verify the generated job actually uses `endpointslice`.
2. Verify the ServiceAccount of the **Prometheus Pod**, not the Operator controller.
3. Grant `endpointslices` `get/list/watch` in **`discovery.k8s.io`** in the target namespaces.
4. For pod/service metadata, ensure `pods/services` read access is granted appropriately.
5. Run `kubectl auth can-i` list/watch `endpointslices` as that SA.
6. Verify live EndpointSlice objects and selectors in the namespace.
7. Confirm targets/`up` after the RBAC update.
8. Remove legacy `endpoints` RBAC only after no jobs still use it.

Core `endpoints` permission **does not cover** `discovery.k8s.io` `endpointslices`. If `can-i` returns `yes` yet zero targets appear, check objects, port names, and selectors instead of widening RBAC.

## 20. Watch Load and API Server Rate Limiting

On large clusters, every Prometheus replica, namespace/selector combination, and enabled `attach_metadata` adds API LIST/WATCH load.

Reduce load by:

- Using only required namespaced scopes.
- Keeping minimal ServiceAccounts/RoleBindings without unbounded cross-namespace discovery.
- Using EndpointSlice where appropriate for Service targets.
- Enabling only needed `attach_metadata` options.
- Benchmarking selectors before splitting into many watchers.
- Using recording rules/metric relabeling to control TSDB cardinality.
- Monitoring API server latency/429s and Prometheus discovery sync/target counts.

**Escalating RBAC to `cluster-admin` never fixes API server 429 throttling.** Once read access is authorized, address request volume and APIServer capacity.

## 21. Isolated Lab: ServiceAccount Scoped to Pods in One Namespace

This lab demonstrates **least-privilege RBAC** on an authorized test cluster (kind/minikube or staging). Learners create an isolated namespace, ServiceAccount, Role, RoleBinding, and Prometheus Pod inside that namespace.

**Never run in production or alter live user-facing RBAC.** These commands are instructions for the learner; none are executed automatically on a live cluster.

### 21.1. Acceptance Goals

1. SA can `list/watch pods` in `rbac-sd-lab`.
2. SA **cannot** `list secrets` in the same namespace.
3. SA **cannot** `list nodes` cluster-wide.
4. Prometheus runs using that SA and `role: pod` discovery succeeds.
5. Prometheus discovers itself via named container port `metrics` and scrapes `/metrics` successfully.
6. Switching to `role: endpointslice` prior to granting RBAC fails with denied, then succeeds after adding the exact rule.
7. Never use `cluster-admin` or a ClusterRoleBinding in this Pod-only lab.

### 21.2. Create an Isolated Namespace

```bash
kubectl create namespace rbac-sd-lab
```

If that namespace already exists, choose another lab name and update every namespace field in the YAML; never delete a namespace you do not own. Verify your kubeconfig context first:

```bash
kubectl config current-context
```

### 21.3. Create ServiceAccount, Role, and RoleBinding

Save the YAML below as `lab-rbac.yaml` on the **learner's workstation**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prom-sd-lab
  namespace: rbac-sd-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prometheus-pod-reader
  namespace: rbac-sd-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prometheus-pod-reader
  namespace: rbac-sd-lab
subjects:
  - kind: ServiceAccount
    name: prom-sd-lab
    namespace: rbac-sd-lab
roleRef:
  kind: Role
  name: prometheus-pod-reader
  apiGroup: rbac.authorization.k8s.io
```

Apply in the **lab cluster**:

```bash
kubectl apply -f lab-rbac.yaml
```

This manifest grants zero access to Secrets, Nodes, Services, or EndpointSlices.

### 21.4. Verify with Impersonation

Using an admin/lab-owner account with ServiceAccount impersonation rights:

```bash
kubectl auth can-i list pods \
  -n rbac-sd-lab \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab

kubectl auth can-i watch pods \
  -n rbac-sd-lab \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab

kubectl auth can-i list secrets \
  -n rbac-sd-lab \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab

kubectl auth can-i list nodes \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab
```

Expected:

| Check | Result Without Extra Bindings |
|---|---|
| `list pods -n rbac-sd-lab` | `yes` |
| `watch pods -n rbac-sd-lab` | `yes` |
| `list secrets -n rbac-sd-lab` | `no` |
| `list nodes` | `no` |

If `kubectl auth can-i` rejects the caller's impersonation rights, **do not** grant broad `impersonate` permissions. Ask a cluster admin to verify or test from an authorized Pod.

### 21.5. Prometheus ConfigMap Scraping Only Pods with the Target `app` Label

Create `prometheus-lab.yml` locally:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: self-discovered-pod
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
            - rbac-sd-lab
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: prometheus-sd-lab
        action: keep
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod
```

Load into a ConfigMap:

```bash
kubectl -n rbac-sd-lab create configmap prometheus-sd-config \
  --from-file=prometheus.yml=./prometheus-lab.yml
```

**Note:** the ConfigMap is created by the **authorized deployer**, not by Prometheus's SA. The Prometheus Pod simply reads the mounted volume; `kubernetes_sd_configs` does not require `get configmaps` API permissions.

### 21.6. Lab Deployment

Save as `prometheus-sd-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prometheus-sd-lab
  namespace: rbac-sd-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: prometheus-sd-lab
  template:
    metadata:
      labels:
        app: prometheus-sd-lab
    spec:
      serviceAccountName: prom-sd-lab
      automountServiceAccountToken: true
      securityContext:
        fsGroup: 65534
      containers:
        - name: prometheus
          image: prom/prometheus:v3.5.0
          imagePullPolicy: IfNotPresent
          args:
            - --config.file=/etc/prometheus/prometheus.yml
            - --storage.tsdb.path=/prometheus
            - --web.listen-address=0.0.0.0:9090
          ports:
            - name: metrics
              containerPort: 9090
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: data
              mountPath: /prometheus
      volumes:
        - name: config
          configMap:
            name: prometheus-sd-config
        - name: data
          emptyDir: {}
```

This example uses `emptyDir` because no retention beyond lab execution is needed; **never use `emptyDir` in production**. Image tag `v3.5.0` illustrates a real v3 release; verify registry, CPU architecture, and cluster image policies. Production requires persistent storage, requests/limits, readiness/liveness probes, security contexts, NetworkPolicies, and managed version pinning.

Deploy in the lab:

```bash
kubectl apply -f prometheus-sd-lab.yaml
kubectl -n rbac-sd-lab rollout status deployment/prometheus-sd-lab
```

### 21.7. Verify Which SA the Workload Uses

```bash
kubectl -n rbac-sd-lab get deploy prometheus-sd-lab \
  -o jsonpath='{.spec.template.spec.serviceAccountName}{"\n"}'

kubectl -n rbac-sd-lab get pods -l app=prometheus-sd-lab
```

Expect `prom-sd-lab` and a Ready Pod. If the Pod enters CrashLoop, check image pull, ConfigMap, file paths, and `/prometheus` write permissions; **never** grant `cluster-admin` to fix filesystem permissions.

### 21.8. Query Prometheus via Localhost

Start a port-forward from an authorized terminal:

```bash
kubectl -n rbac-sd-lab port-forward \
  deployment/prometheus-sd-lab 19090:9090
```

In a second terminal:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="self-discovered-pod"}'
```

Expect `up=1` for Pod `prometheus-sd-lab`, because Prometheus Kubernetes SD lists/watches Pods, matches label `app=prometheus-sd-lab` and port `metrics`, and scrapes its own endpoint.

If the query returns empty:

- Did you wait a couple of `scrape_interval` cycles?
- Does the Pod template have `app` and named `metrics` port?
- Is the Pod token mounted, and are logs free of `Forbidden`?
- Does the RoleBinding subject match `prom-sd-lab`?
- Does the Service Discovery UI show the target dropped by relabeling?

### 21.9. Results Include `namespace` Without Listing Namespaces

```promql
up{job="self-discovered-pod",namespace="rbac-sd-lab"}
```

`namespace` is copied from the Pod object's `__meta_kubernetes_namespace`. **You do not need `list namespaces`** to get the namespace name; `attach_metadata.namespace: true` is what pulls Namespace labels/annotations and requires cluster-scoped permissions.

### 21.10. Experimenting to Separate SD Errors from Scrape Errors

In your isolated lab namespace, you can:

- Temporarily delete the RoleBinding to observe `Forbidden` logs and watch resets, then reapply `kubectl apply -f lab-rbac.yaml`.
- Change `relabel_configs` to an unmatched regex to see targets dropped **despite valid RBAC**.
- Point to a wrong port to see active targets fail scrapes **without touching RBAC**.

Run disruptive experiments strictly in an isolated lab namespace with no other users, recording configs before and after.

### 21.11. Safe Lab Cleanup

Stop port-forward and list created resources:

```bash
kubectl -n rbac-sd-lab get all,role,rolebinding,serviceaccount
```

**No automated deletion commands are provided here** to prevent accidental deletion. Delete the namespace only once certain it is your dedicated test namespace containing no shared workloads or Secrets; deleting a namespace destroys Kubernetes resources.

## 22. Advanced Lab: Migrating from Pod SD to EndpointSlice

Reuse namespace `rbac-sd-lab`. Objective: prove a **Pod-reading Role** does not grant permission to read EndpointSlices.

### 22.1. Check Before Adding Permissions

```bash
kubectl auth can-i list endpointslices.discovery.k8s.io \
  -n rbac-sd-lab \
  --as=system:serviceaccount:rbac-sd-lab:prom-sd-lab
```

Expect `no` in the initial lab setup.

### 22.2. Extend the Role (Lab Only)

```yaml
# Replace rules on Role prometheus-pod-reader in the lab:
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

This is a snippet of Role rules, not a complete object. Merge into `lab-rbac.yaml` and reapply via `kubectl apply -f`.

### 22.3. Create a Service Selecting the Lab Prometheus Pod

```yaml
apiVersion: v1
kind: Service
metadata:
  name: prometheus-sd-lab
  namespace: rbac-sd-lab
  labels:
    app: prometheus-sd-lab
spec:
  selector:
    app: prometheus-sd-lab
  ports:
    - name: metrics
      port: 9090
      targetPort: metrics
```

The Kubernetes EndpointSlice controller creates matching EndpointSlices when the control plane is healthy.

### 22.4. EndpointSlice Job

```yaml
scrape_configs:
  - job_name: endpointslice-self
    kubernetes_sd_configs:
      - role: endpointslice
        namespaces:
          names: ["rbac-sd-lab"]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_label_app]
        regex: prometheus-sd-lab
        action: keep
      - source_labels: [__meta_kubernetes_endpointslice_port_name]
        regex: metrics
        action: keep
```

Assumes EndpointSlice includes Service metadata and port name `metrics`. After updating the ConfigMap, reload/restart the lab Prometheus via an authorized mechanism and verify the Pod loaded the updated config. Never apply broad changes like this to production directly.

### 22.5. Learning Outcomes

- `role: pod` operates with `pods` read without `endpointslices` read.
- `role: endpointslice` needs `endpointslices.discovery.k8s.io` read and typically `services`/`pods` for metadata enrichment.
- If `kubectl auth can-i list endpoints` returns `no` while `endpointslices` returns `yes`, that is expected once fully migrated to EndpointSlice.
- A passing `promtool check config` does not prove target/RoleBinding correctness—verify runtime discovery.

## 23. Security Review: Reading API Objects Is Still Sensitive Access

### 23.1. Pod Specs Can Expose Sensitive Operational Details

Pod metadata and specs reveal service topology, container image versions, plain env vars embedded in Pod specs, host paths, volumes, resource limits, and annotations. Even without `list secrets`, Pod read access exposes operational data worth protecting.

### 23.2. Permissions Generally Unnecessary for Kubernetes SD

```yaml
# DO NOT use for a Prometheus ServiceAccount meant only for target discovery.
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
```

Avoid `cluster-admin`, `secrets` list, `pods/exec`, `create pods`, `patch namespaces`, `escalate`, `bind`, and `impersonate`. These enable privilege escalation or data exfiltration without helping list/watch Pods.

### 23.3. Node Metadata Exceeds Namespace Scope

`nodes` is cluster-scoped and exposes cluster-wide metadata. For a Prometheus instance monitoring only `payments` Pods, `attach_metadata.node: true` is rarely worth widening permissions.

### 23.4. Separate Component Identities

| Component | Dedicated Identity | Purpose |
|---|---|---|
| Prometheus runtime | `prometheus-sd` SA | Reads API objects for discovery |
| Prometheus Operator | Operator controller SA | Manages CRDs/Prometheus config/workloads |
| kube-state-metrics | Exporter SA | Reads Kubernetes objects to expose metrics |
| Node Exporter | Agent/DaemonSet identity | Exposes OS metrics; usually needs no Kubernetes API reads |
| Grafana | Data source credentials | Queries Prometheus API; usually needs no Kubernetes SD access |
| CI/CD/GitOps | Deploy identity | Applies RBAC/manifests under review |

Never lump all permissions onto the `default` ServiceAccount.

### 23.5. NetworkPolicy and API RBAC Are Separate Layers

- Valid RoleBinding, yet API server egress blocked by NetworkPolicy → discovery fails.
- Network to API server open, yet caller lacks `list pods` → HTTP 403.
- Target discovery succeeds, yet NetworkPolicy blocks PodIP `/metrics` → target `up=0`.
- Kubelet 403 or app 401 cannot be fixed by granting `list/watch pods`.

### 23.6. Auditing and Rollback

RBAC edits should flow through GitOps/code review recording subject, resource, verb, and scope; verify which jobs/metadata depend on permissions before revoking them. Keep legacy `endpoints` permissions while legacy jobs still use them, and never create a broad ClusterRoleBinding to paper over selector errors.

## 24. Operational Checklist When Expanding from One to Multiple Namespaces

Suppose a team starts scraping `payments`, then adds `inventory` and `fulfillment`.

1. Verify which ServiceAccount performs discovery (never `default`).
2. Provision RoleBindings in **`inventory`** and **`fulfillment`** before enabling discovery.
3. Update `namespaces.names` on the job, not just relabeling.
4. If using Operator, check ServiceMonitor namespace selection and **ServiceMonitor target namespace selection** separately.
5. Verify EndpointSlices, Services/Pods, and named ports actually exist.
6. Run `can-i list/watch` as Prometheus's identity across all three namespaces.
7. Check target counts and cardinality before/after; never copy arbitrary labels onto metrics.
8. Keep only labels needed for PromQL/recording rules/Grafana.
9. Watch API server LIST/WATCH load as scope grows.
10. Roll back the namespace addition if samples/series exceed capacity, keeping minimal permissions for existing namespaces.

## 25. Quick Error Matrix: Why Can't Prometheus See Targets?

| Symptom | First Check | Possible Cause |
|---|---|---|
| `pods is forbidden` | SA + RoleBinding in right namespace | Missing `list/watch pods` |
| `endpointslices is forbidden` | `discovery.k8s.io` Role rules | Missing EndpointSlice RBAC |
| `nodes is forbidden` | ClusterRoleBinding | Nodes are cluster-scoped |
| `namespaces is forbidden` | `attach_metadata.namespace` | Missing cluster-scoped Namespace read |
| `replicasets is forbidden` | `attach_metadata.deployment` | Missing `replicasets.apps` |
| `jobs is forbidden` | `attach_metadata.job/cronjob` | Missing `jobs.batch` |
| `Unauthorized` | Token mount/rotation/CA | Unauthenticated |
| `Forbidden` | resource/verb/namespace | RBAC denial |
| `ServiceMonitor` unselected | Prometheus CR selectors | Operator config selection |
| Job exists, 0 targets | relabel/port/labels | Target dropped |
| Target `up=0` | Scrape error/network | Target HTTP/TLS/NetworkPolicy |
| Target `up=1`, app metric missing | Exporter/metric relabel | Exposition issue |
| API server 429 | Watchers/API throttling | Overload, not missing RBAC |
| One namespace works, another missing | `can-i` per namespace | Missing RoleBinding |
| Node discovery OK, kubelet 403 | Kubelet/auth proxy | Not `nodes list` |
| API server `/metrics` 403 | `nonResourceURLs: /metrics` | Separate from Kubernetes SD |
| Secret access denied | Expected least privilege | Discovery rarely needs `list secrets` |

## 26. Summary of Three Authorization Levels to Manage

```text
1. Kubernetes API authentication
   ServiceAccount token / CA / kubeconfig
            ↓
2. Kubernetes RBAC authorization
   resource + API group + verb + namespace + binding
            ↓
3. HTTP scrape target authorization
   network policy + endpoint auth + TLS + exporter permissions
```

**Never use one level to fix an error at another level.** Pod `list/watch` cannot fix app `/metrics` 401; a valid token does not grant Pod list; and Operator selecting a ServiceMonitor does not grant the Prometheus Pod permission to read EndpointSlices.

## 27. Architecture Scenarios and RBAC Decisions

### 27.1. Case A: Scrape Only `checkout` Pods in `payments`

Requirement: a dedicated Prometheus in `monitoring` monitors only Pods labeled `app=checkout` in namespace `payments`.

Design:

- Dedicated SA `monitoring/prometheus-checkout`.
- Role `pods get/list/watch` in `payments`.
- RoleBinding in `payments` referencing the SA in `monitoring`.
- `kubernetes_sd_configs.role: pod` with `namespaces.names: [payments]`.
- `selectors` matching `app=checkout` if helpful; `relabel_configs` keeping the named port.
- **No need** for `secrets`, `nodes`, `namespaces`, or ClusterRoleBinding.

When targets are missing, inspect RBAC and selectors—**never** elevate the SA cluster-wide.

### 27.2. Case B: Platform Prometheus Monitoring Services Cluster-Wide

Requirement: platform Prometheus discovers EndpointSlices and target service labels across all namespaces.

Design:

- Dedicated SA `monitoring/prometheus-platform`.
- ClusterRole with read-only `endpointslices.discovery.k8s.io`, `services`, `pods`.
- Cluster-wide ClusterRoleBinding because all-namespaces scope is justified.
- Include `nodes`, `namespaces`, `replicasets`, or `jobs` only if metadata options or jobs actively require them.
- Set target label cardinality budgets, sample limits, and API-server watcher monitoring.
- If using Operator, separate controller permissions from Prometheus runtime permissions.

### 27.3. Case C: Need Only Pod Labels and Node Name

Pod SD already populates a meta label with the Pod's node name without enabling full Node metadata. If you only need the node name, check `__meta_kubernetes_pod_node_name` from target discovery before enabling `attach_metadata.node: true`; avoid granting cluster-wide `nodes list/watch` when the Pod object already supplies the node name string.

### 27.4. Case D: Filtering by Namespace Label

To select Pods in namespaces labeled `team=payments`, you may need Namespace object metadata or an Operator namespace-level selector.

If enabling `attach_metadata.namespace: true`, grant cluster-scoped `namespaces get/list/watch`. However, attaching metadata **does not** grant namespace read authorization; the SA still needs Pod read access. Consider a fixed namespace list if avoiding cluster-scoped `namespaces` access.

### 27.5. Case E: Prometheus Running Outside the Cluster

Prometheus running outside Kubernetes can use `kubeconfig_file` or explicit API endpoint/auth settings per version and environment. Kubernetes API RBAC still binds to the **authenticated identity**; never assume local `--as` checks from a workstation match external Prometheus's identity.

When using external kubeconfigs/certs/tokens:

- Protect credential files; never commit to Git.
- Verify the API server TLS certificate over HTTPS.
- Use short-lived/rotated credentials with tight permission scopes.
- Confirm `kubernetes_sd_configs` reaches the right cluster/API address.
- Verify network/firewall reachability separately.

## 28. Compliance and Least-Privilege Review

### 28.1. Answer Five Questions Before Adding Any RBAC Rule

1. **Who** uses this permission? Which `system:serviceaccount:<namespace>:<name>` identity?
2. **What** is read? Which exact API group + resource, e.g., `endpointslices.discovery.k8s.io`?
3. **Where?** One namespace, multiple namespaces, or whole cluster?
4. **How?** Are `get`, `list`, `watch` genuinely needed?
5. **Why?** Which SD role, `attach_metadata`, Operator controller, or kubelet metrics feature needs it?

Without clear answers, do not add a ClusterRoleBinding.

### 28.2. Red Flags of Over-Broad Permissions

- `resources: ["*"]` or `verbs: ["*"]` for Prometheus SD.
- `default` ServiceAccount holding `cluster-admin`.
- `list secrets` when the job only runs `role: pod`.
- `nodes/proxy` granted solely to display node labels.
- `create/patch deployments` granted to Prometheus runtime.
- ClusterRoleBinding created when monitoring only one namespace.
- `namespaces get/list/watch` granted without `attach_metadata.namespace` or equivalent need.
- No owner for remote clusters, ServiceAccounts, or token rotation.

### 28.3. Excess Permissions Are Not Just a Security Issue

All-namespaces permissions paired with unbounded config can cause Prometheus to discover too many targets, spiking series cardinality, API server LIST/WATCH load, and memory usage. Least privilege also shrinks the blast radius if config breaks or a token leaks.

### 28.4. Auditing Changes

Maintain records of:

- Git commit/PR modifying RBAC.
- ServiceAccount/Role/Binding before and after.
- Added/removed namespaces.
- Prometheus jobs/ServiceMonitors requiring the resources.
- Positive and negative `kubectl auth can-i` outputs.
- Target count, scrape health, and API server load before and after.
- Rollback plan in case metadata/targets vanish.

## 29. Practical Implementation Checklist

### 29.1. Right ServiceAccount and Token

- [ ] Prometheus Pod uses a dedicated SA, not `default` out of convenience.
- [ ] SA namespace and name match binding `subjects`.
- [ ] Projected ServiceAccount token is mounted and refreshed per policy.
- [ ] `automountServiceAccountToken` set appropriately; no permanent static tokens created.
- [ ] Client uses the right `api_server`/`kubeconfig_file` or in-cluster config.
- [ ] TLS CA/hostname/API endpoint verified cleanly without skipping verification.

### 29.2. Kubernetes SD Permissions

- [ ] Granted only `get/list/watch` when Prometheus only needs discovery.
- [ ] `role: pod` has `pods` read.
- [ ] `role: service` has `services` read.
- [ ] `role: endpoints` has `endpoints`, plus Pod/Service reads for metadata.
- [ ] `role: endpointslice` has `endpointslices` in `discovery.k8s.io`.
- [ ] `role: node` has cluster-scoped `nodes` when required.
- [ ] `role: ingress` has `ingresses.networking.k8s.io`.
- [ ] `attach_metadata.node` has `nodes` when enabled.
- [ ] `attach_metadata.namespace` has `namespaces` when enabled.
- [ ] `attach_metadata.deployment` has `replicasets.apps` when enabled.
- [ ] `attach_metadata.job/cronjob` has `jobs.batch` when enabled.
- [ ] No wildcard Secrets read or create/update/delete/impersonate permissions unrelated to SD.

### 29.3. Namespace Scope and Bindings

- [ ] RoleBinding resides in the **target namespace**.
- [ ] ClusterRole + RoleBinding is not mistaken for a cluster-wide grant.
- [ ] ClusterRoleBinding used only when cluster scope is genuinely needed.
- [ ] `namespaces.names` or `own_namespace` matches granted RBAC.
- [ ] When spanning multiple namespaces, SA is authorized in every required scope.
- [ ] `selectors` narrow API requests; relabeling filters targets post-discovery.
- [ ] Avoid copying all `__meta_kubernetes_*` labels into metrics and exploding cardinality.

### 29.4. Prometheus Operator and Runtime

- [ ] If using Operator, separated Operator SA from Prometheus runtime SA.
- [ ] `ServiceMonitor`/`PodMonitor` selected by the right Prometheus CR selectors.
- [ ] Handled cases where Monitor namespace differs from target namespace.
- [ ] EndpointSlice discovery enabled per Operator version when used.
- [ ] Generated scrape config and ConfigMap/Secret mounts loaded.
- [ ] Controller create/write permissions not accidentally granted to Prometheus runtime.

### 29.5. Acceptance Before Reporting Complete

- [ ] `kubectl auth can-i list/watch` returns `yes` for exact resource, group, SA, and namespace.
- [ ] Negative tests for `list secrets` and unrelated namespaces return `no` absent other grants.
- [ ] Logs clear of LIST/WATCH `Forbidden`/`Unauthorized`.
- [ ] Service Discovery shows expected targets and meta labels.
- [ ] Relabeling keeps right target, port, scheme, and `metrics_path`.
- [ ] Targets are active with `up=1` and expected data.
- [ ] Target label cardinality and API-server watch load fit within budget.
- [ ] HTTP metrics endpoints secured independently via TLS/auth/NetworkPolicy as needed.
- [ ] Owner and rollback plan recorded for RBAC/scrape config.

## 30. Reasoning Exercises with Answers

**Q1.** Prometheus runs with SA `monitoring/prom-sd`, job `role: pod` reading only `payments`. What RBAC is needed?

*Answer:* Namespaced Role `pods get/list/watch` in `payments` and a RoleBinding in `payments` referencing SA `monitoring/prom-sd`.

**Q2.** A ClusterRole `pods get/list/watch` exists, with no binding. Does Prometheus have permission?

*Answer:* No. A RoleBinding or ClusterRoleBinding must bind the role to the ServiceAccount.

**Q3.** A ClusterRole referenced by a RoleBinding in `payments` grants Pod permissions in what scope?

*Answer:* Only `payments`, not cluster-wide.

**Q4.** Can `role: node` be authorized via a RoleBinding in `payments`?

*Answer:* No. `nodes` is cluster-scoped; you need a ClusterRole and ClusterRoleBinding for the SA.

**Q5.** Pod SD already has `__meta_kubernetes_namespace`. Do you need to list Namespace objects?

*Answer:* Not just for **the namespace name**. Namespace read is required only if `attach_metadata.namespace: true` is enabled to fetch Namespace labels/annotations.

**Q6.** Switched `role: endpoints` to `role: endpointslice` and got 403. What permission must be added?

*Answer:* `get/list/watch` on `endpointslices` in API group `discovery.k8s.io` in watched namespaces; grant `services`/`pods` if metadata joins need them.

**Q7.** Per Prometheus docs, what API resource does `attach_metadata.deployment: true` require?

*Answer:* `replicasets.apps` list/watch to resolve the Pod's owner Deployment.

**Q8.** What permission does `attach_metadata.cronjob: true` require?

*Answer:* `jobs.batch` list/watch per current Prometheus docs.

**Q9.** Why not grant `secrets list` to Prometheus just to discover Pod ports?

*Answer:* Kubernetes SD `role: pod` only needs Pod API objects; Secrets hold sensitive credentials unnecessary for discovery.

**Q10.** SA `monitoring/prom-sd` has a RoleBinding in `payments`, while the job runs all-namespaces discovery. Will it work reliably?

*Answer:* No. Cluster-wide list/watch can be denied; restrict `namespaces.names` or grant permissions in each required scope when justified.

**Q11.** `relabel_configs` keeps only `namespace=payments`. Does that restrict the SA's API permissions to `payments`?

*Answer:* No. Relabeling filters targets after API discovery; RBAC remains unchanged.

**Q12.** Prometheus logs `Unauthorized`. Should you add a ClusterRoleBinding?

*Answer:* Check token/CA/authentication first. A ClusterRoleBinding cannot fix missing or invalid credentials.

**Q13.** Prometheus logs `Forbidden` for `endpointslices`. Where do you fix it?

*Answer:* Subject SA/Role/RoleBinding, ensuring API group `discovery.k8s.io`, `list/watch` verbs, and the right namespace.

**Q14.** `kubectl auth can-i --as=...` fails because the caller lacks impersonation rights. Does that prove the SA lacks permissions?

*Answer:* Inconclusive. That is the caller's privilege; have a cluster admin check or test from an authorized context.

**Q15.** A ServiceMonitor exists yet the job is missing. Will adding RBAC alone fix it?

*Answer:* Unlikely. Prometheus CR selectors/namespace selectors may not match the ServiceMonitor; check Operator selection.

**Q16.** ServiceMonitor is selected and the job exists, yet Kubernetes SD fails to list EndpointSlices. Most likely cause?

*Answer:* The **Prometheus runtime SA** lacks `discovery.k8s.io/endpointslices` permissions, not the Operator controller SA.

**Q17.** Target discovered, `up=0` due to TLS error. Do you need `list secrets`?

*Answer:* Not by default. Fix HTTP target TLS/CA/auth/NetworkPolicy in the scrape config.

**Q18.** SA can list Nodes, yet kubelet `/metrics` returns 403. What should be checked?

*Answer:* Kubelet/API proxy authorization, token, `nodes/metrics`/`nodes/proxy` if that path requires them, and network/TLS; `nodes list` covers discovery only.

**Q19.** Why might `role: endpointslice` need `pods` and `services`?

*Answer:* Prometheus commonly joins Pod/Service metadata and extra container ports onto discovered EndpointSlice targets.

**Q20.** Why is `apiGroups: [""]` insufficient for `endpointslices`?

*Answer:* EndpointSlice belongs to `discovery.k8s.io`, not the core group.

**Q21.** A namespace has 1,000 Pods, and you want to scrape only 10 Pods. Does `labelmap` alone reduce API reads?

*Answer:* No. Use server-side selectors or namespace scoping while considering watch reuse; `labelmap` creates metric labels rather than limiting API discovery.

**Q22.** When should you use a ClusterRoleBinding?

*Answer:* Only when cluster-scoped resources (Nodes/Namespaces) or reading namespaced resources across the entire cluster is genuinely required and reviewed for least privilege.

**Q23.** If node name is already in Pod metadata, do you always need `attach_metadata.node: true`?

*Answer:* No. If `__meta_kubernetes_pod_node_name` suffices, avoid adding cluster-wide Node object watches.

**Q24.** RBAC grants `get/list` without `watch`. Will discovery remain stable?

*Answer:* Do not rely on it. Prometheus needs watch events to track target updates; grant `watch` per scope and verify logs.

## 31. Operational Interview Questions

**1.** Distinguish `ServiceAccount`, `Role`, and `RoleBinding` in Kubernetes SD.

*Hint:* SA is the identity; Role defines permissions; RoleBinding grants permissions within the binding's namespace.

**2.** Why does Prometheus need `list/watch` instead of just `get pods`?

*Hint:* Discovery needs an initial target snapshot plus an event stream tracking Pod/Service IP, endpoint, and rollout changes.

**3.** How do ClusterRoleBinding and RoleBinding differ in scope?

*Hint:* RoleBinding is namespaced; ClusterRoleBinding applies ClusterRole rules cluster-wide.

**4.** When can a PodMonitor/ServiceMonitor be absent from generated Prometheus config despite sufficient RBAC?

*Hint:* Prometheus CR selectors/`namespaceSelector`, labels, or namespaces.

**5.** Why are Kubernetes SD and HTTP scraping two separate security layers?

*Hint:* Kubernetes API RBAC reads metadata; target endpoints enforce their own TLS/auth/network policies.

**6.** Which auxiliary resources back `attach_metadata.deployment/job/cronjob`?

*Hint:* ReplicaSets or Jobs API—do not guess from option names.

**7.** Why do Endpoints and EndpointSlices require RBAC rules in different API groups?

*Hint:* Core group vs. `discovery.k8s.io`.

**8.** Why is `get/list/watch namespaces` a cluster-scoped permission?

*Hint:* Namespace objects do not reside inside another namespace.

**9.** How do you test least privilege rather than merely verifying functionality?

*Hint:* `kubectl auth can-i` confirming required permissions succeed while unneeded permissions/namespaces return `no`.

**10.** If the Kubernetes API server returns 429s from a watch storm, should you broaden ClusterRoleBindings?

*Hint:* No. Reduce watches/selector cardinality, narrow scope, and measure API server load.

**11.** A Prometheus Pod runs as `default` SA despite creating `prom-sd`. What should you fix?

*Hint:* Update workload `serviceAccountName`/Operator CR instead of granting permissions to `default` SA as a shortcut.

**12.** Why might cluster-wide RBAC be needed for Node labels yet shouldn't be enabled lightly?

*Hint:* Grants cluster-wide metadata visibility, expanding security exposure and watch load.

## 32. Summary

- Prometheus Kubernetes service discovery **LISTs and WATCHes API objects** and tracks changes to keep targets current.
- ServiceAccount is the **identity**; RBAC Role/ClusterRole specifies **resource, API group, verb, scope**; bindings grant permissions to the identity.
- A `RoleBinding` in `payments` can reference a ServiceAccount in `monitoring`; a `ClusterRoleBinding` grants ClusterRole rules cluster-wide.
- `role: pod/service/endpoints/endpointslice/node/ingress` map to distinct API resources. **EndpointSlices belong to `discovery.k8s.io`**, not the core group.
- `attach_metadata.node/namespace/deployment/job/cronjob` may trigger extra Node/Namespace/ReplicaSet/Job watches; **do not enable them when an existing label suffices**.
- **RBAC for Prometheus runtime differs from Prometheus Operator RBAC.** Monitor selectors and target discovery permissions are also two separate steps.
- `namespaces.names` and `selectors` narrow client request scope without **replacing Kubernetes authorization policies**. Relabeling filters targets post-discovery.
- `list pods` never grants application `/metrics` scraping over TLS/auth, and `nodes list` never grants kubelet metrics access.
- Distinguish **401 authentication**, **403 authorization**, **target relabel drops**, **`up=0` scrape errors**, and **API 429 throttling** before acting.
- Design for **least privilege**: dedicated SA, `get/list/watch` on exact API groups, namespaced bindings wherever possible; never grant Secrets read or `cluster-admin` for standard discovery.
- Acceptance requires **positive/negative `can-i`, clean logs, SD targets, active `up` targets, and API server load checks**—not merely valid YAML.

### Official References

- [Prometheus — Configuration: Kubernetes SD](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `pod`, `service`, `endpoints`, `endpointslice`, `node`, `ingress`, `namespaces`, `attach_metadata`, and selectors.
- [Prometheus — Kubernetes example configuration](https://github.com/prometheus/prometheus/blob/main/documentation/examples/prometheus-kubernetes.yml): scrape config and relabeling examples.
- [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role, ClusterRole, RoleBinding, ClusterRoleBinding, API groups, resources, and verbs.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity, ServiceAccount token projection, `automountServiceAccountToken`, least privilege.
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): SA username `system:serviceaccount:namespace:name`, tokens, and client credentials.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authorization review, default deny, and impersonation.
- [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): checking ServiceAccount permissions via `--as`.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): `discovery.k8s.io/v1`, Service endpoint representation.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): controlling traffic to API/metrics endpoints.
- [Prometheus Operator — RBAC](https://prometheus-operator.dev/docs/platform/rbac/): Prometheus server RBAC and distinguishing Operator/controller permissions.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `ServiceMonitor`/`PodMonitor` selectors, `serviceDiscoveryRole`, and runtime settings.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): ServiceMonitor selection, generated config, EndpointSlice migration/RBAC.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): securing metrics endpoints and credentials.
- [Prometheus — Relabeling/configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): `relabel_configs` and `metric_relabel_configs` do not replace Kubernetes RBAC.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, cardinality/retention, and samples.
