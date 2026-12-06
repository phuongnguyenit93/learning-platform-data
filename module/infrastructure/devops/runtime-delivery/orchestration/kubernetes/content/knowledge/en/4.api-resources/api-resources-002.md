# API Groups, Resources, Subresources, and Resource Scopes

> **Chapter:** API and Objects  
> **Scope:** Kubernetes operates on desired state: operators submit resource declarations through the Kubernetes API, the control plane stores and processes them, and controllers/the scheduler/kubelet coordinate to create actual workloads. To properly deploy a Deployment, connect a Service, inspect Pods, configure RBAC, or use HPA, you must understand **API group**, **resource**, **subresource**, and **scope** (namespaced or cluster-wide). This is also the basis for reading API errors, writing least-privilege permissions, and working with CustomResourceDefinitions (CRDs).

## Learning Objectives

After this lesson, you will be able to:

1. Explain how Kubernetes organizes its API by **group**, **version**, **kind**, **resource**, and **subresource**; read and construct accurate REST API resource URLs.
2. Distinguish an object's **GVK** (*Group–Version–Kind*) from an endpoint's **GVR** (*Group–Version–Resource*); recognize plural resource names and how to look them up via discovery.
3. Determine when a resource is **namespaced** or **cluster-scoped**; understand the implications for paths, `metadata.namespace`, `kubectl -n`, `--all-namespaces`, and RBAC.
4. Understand the purpose, permissions, and behavior of common subresources such as `/status`, `/scale`, `/log`, `/exec`, `/eviction`, and `/ephemeralcontainers`.
5. Interpret `kubectl api-resources`, `kubectl api-versions`, `kubectl explain`, `kubectl auth can-i`, and inspect endpoints using `kubectl get --raw`.
6. Analyze cases where API calls receive `Forbidden`, `NotFound`, conflicts, or wrong namespace/group/version; design appropriate permissions when writing controllers and automation.

---

## 1. The API Is the Shared Contract Across Kubernetes Components

The Kubernetes API is the interface through which users, CI/CD systems, and components like controllers, the scheduler, kubelet, and HPA interact with cluster resources. The API server receives requests, authenticates and authorizes the subject, applies admission/validation as applicable, and then reads or updates managed state. Other components observe changes and continuously work to bring the system toward the declared state.

For example, you run:

```bash
kubectl apply -f deployment.yaml
kubectl get deployments -n demo-api
kubectl scale deployment/web --replicas=3 -n demo-api
kubectl logs pod/web-xxxxx -n demo-api
```

These commands **do not act on the same endpoint**:

- Creating/updating a Deployment targets the `deployments` resource in the `apps` group.
- Reading a Deployment uses GET on that resource.
- Scaling can use the `deployments/scale` subresource.
- Reading Pod logs uses the `pods/log` subresource, distinct from GET on the Pod object.

This distinction matters when designing RBAC, building automation tools, and investigating why one command is allowed while another is denied.

### 1.1. Basic Data Model

A typical Kubernetes manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
```

Read across four layers:

| Field | Meaning | Example |
| --- | --- | --- |
| `apiVersion` | Group and version of the object type sent over the API | `apps/v1` |
| `kind` | Singular object type name, typically PascalCase | `Deployment` |
| `metadata.name` | Name of an object within the resource's identity scope | `web` |
| `metadata.namespace` | Namespace containing the object if that type is namespaced | `demo-api` |

`spec` represents desired state for most workload objects; `status` typically reflects observed state. Not every object type has `spec` and `status` in the same form, and the actual schema depends on the resource type.

**Conceptual warning:** `kind: Deployment` is **not** the resource name used in URLs. The resource endpoint is `deployments` (plural, lowercase) under `apps/v1`.

### 1.2. Four Questions to Read Any Resource

Before writing a manifest or an RBAC rule, ask:

1. **Which group?** Does the resource belong to the core group or a named group like `apps`, `batch`, `rbac.authorization.k8s.io`?
2. **Which version?** Which versions of that group does the cluster currently serve?
3. **Which resource or subresource?** `pods`, `deployments`, `deployments/scale`, `pods/log`...?
4. **Which scope?** Does it require a namespace in the URL and permissions, or is it a cluster-level object?

Answering these four questions substantially reduces endpoint, manifest, and authorization errors.

---

## 2. API Groups and Versions: How Kubernetes Categorizes Contracts

### 2.1. Core API Group and Named API Groups

Kubernetes has two common API group forms.

The **Core group** (also called the *legacy group*) has an **empty** group name. Core resources such as Pod, Service, ConfigMap, Secret, Namespace, Node, PersistentVolume, and PersistentVolumeClaim are typically served under the path:

```text
/api/v1
```

Manifest for a Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sample
```

Note that `apiVersion: v1` means the **core group**, with no `core/` prefix or other group name in front.

**Named API groups** have explicit names, for example:

| API group | Common Version | Example Resources |
| --- | --- | --- |
| `apps` | `v1` | `deployments`, `replicasets`, `statefulsets`, `daemonsets` |
| `batch` | `v1` | `jobs`, `cronjobs` |
| `rbac.authorization.k8s.io` | `v1` | `roles`, `rolebindings`, `clusterroles`, `clusterrolebindings` |
| `networking.k8s.io` | `v1` | `ingresses`, `networkpolicies`, `ingressclasses` |
| `autoscaling` | `v2` | `horizontalpodautoscalers` |
| `policy` | `v1` | `poddisruptionbudgets` |
| `storage.k8s.io` | `v1` | `storageclasses`, `csidrivers`, `csinodes` |
| `apiextensions.k8s.io` | `v1` | `customresourcedefinitions` |

Named groups go under the `/apis` prefix:

```text
/apis/apps/v1
/apis/batch/v1
/apis/rbac.authorization.k8s.io/v1
```

An API group name is a **logical name**, not a namespace, node name, or separate API server host.

### 2.2. Version Is a Data Exchange Contract

A group can have multiple versions, such as alpha/beta/GA depending on the resource and Kubernetes version. Typical interpretation:

- `v1alpha1`: experimental interface, subject to change.
- `v1beta1`: more mature, though compatibility policies still need checking.
- `v1`: published stable version of the interface.

These are **naming conventions**; you must verify the concrete support level of each API on the cluster version in use. Never assume a `v1beta1` API still exists just because it appeared in old documentation.

An object can be read/written through multiple served versions during a transition period. The API server can convert between external versions and internal storage format; **the version used in a manifest does not necessarily match the storage version**. For CRDs, `served` and `storage` settings determine which versions serve clients and which is used for storage.

### 2.3. Discovery: Querying What the Cluster Actually Supports

No need to guess endpoints from product names or outdated articles. Ask the cluster:

```bash
kubectl api-versions
kubectl api-resources
kubectl api-resources -o wide
kubectl api-resources --api-group=apps
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
```

Common columns in `kubectl api-resources -o wide`:

| Column | How to Read |
| --- | --- |
| `NAME` | Resource name in the API, usually plural |
| `SHORTNAMES` | Declared abbreviations if any, e.g., `po` for `pods` |
| `APIVERSION` | `v1`, `apps/v1`, `batch/v1`... |
| `NAMESPACED` | `true` if the resource lives inside a namespace |
| `KIND` | Object kind name |
| `VERBS` | Operations supported by the API resource; may differ across subresources |

Abbreviated illustrative table:

```text
NAME          APIVERSION    NAMESPACED   KIND
pods          v1            true         Pod
services      v1            true         Service
nodes         v1            false        Node
deployments   apps/v1       true         Deployment
jobs          batch/v1      true         Job
```

This is an example of **how to read**, not a promise that output on every cluster has these exact columns or order. API discovery depends on Kubernetes version and installed API extensions.

### 2.4. When a Version Is Missing on the Cluster

An old manifest:

```yaml
apiVersion: apps/v1beta1
kind: Deployment
```

may be rejected on clusters that no longer serve that API. The error typically states no resource mapping was found for the group/version/kind. How to resolve:

1. Check available groups/versions via `kubectl api-versions` and resources via `kubectl api-resources`.
2. Look up the new schema with `kubectl explain deployment --api-version=apps/v1`.
3. Update **the entire manifest structure** where schema changes exist, not just the version string.
4. Test in an appropriate environment before updating production.

**Do not use** `kubectl --validate=false` as a default workaround for removed APIs: disabling client-side validation cannot create an endpoint the API server does not provide.

---

## 3. GVK and GVR: Same Object, Two Ways of Identifying It

### 3.1. GVK (*Group–Version–Kind*)

GVK answers: **what type is this JSON/YAML object?**

Deployment example:

```text
Group   = apps
Version = v1
Kind    = Deployment
apiVersion: apps/v1
```

Pod example:

```text
Group   = ""  (core group)
Version = v1
Kind    = Pod
apiVersion: v1
```

`kind` resides in the object body and is used when deserializing/validating a manifest. Kubernetes clients use discovery/schemas to map a GVK to its corresponding resource.

### 3.2. GVR (*Group–Version–Resource*)

GVR answers: **which collection does the REST API path operate on?**

```text
Group    = apps
Version  = v1
Resource = deployments
```

Collection path for Deployments in namespace `demo-api`:

```text
/apis/apps/v1/namespaces/demo-api/deployments
```

A specific object:

```text
/apis/apps/v1/namespaces/demo-api/deployments/web
```

For Pods:

```text
/api/v1/namespaces/demo-api/pods
/api/v1/namespaces/demo-api/pods/sample
```

The resource name in URLs is usually **plural, lowercase**, yet **you should not derive it solely by appending `s` to `kind`**: there are irregular plurals, special resources, and extension-provided resources. API discovery and RESTMapper are the reliable sources.

### 3.3. GVK ↔ GVR Mapping Table

| Manifest `apiVersion` | Manifest `kind` | Resource in API Calls | Example Collection URL |
| --- | --- | --- | --- |
| `v1` | `Pod` | `pods` | `/api/v1/namespaces/demo-api/pods` |
| `v1` | `Service` | `services` | `/api/v1/namespaces/demo-api/services` |
| `v1` | `Node` | `nodes` | `/api/v1/nodes` |
| `apps/v1` | `Deployment` | `deployments` | `/apis/apps/v1/namespaces/demo-api/deployments` |
| `batch/v1` | `Job` | `jobs` | `/apis/batch/v1/namespaces/demo-api/jobs` |
| `rbac.authorization.k8s.io/v1` | `ClusterRole` | `clusterroles` | `/apis/rbac.authorization.k8s.io/v1/clusterroles` |

`kubectl get deployments.apps -n demo-api` specifies the group-qualified resource name to avoid ambiguity. The `deployments.apps` notation is **resource.group**, and does not include the version in that shorthand string.

### 3.4. Example Querying Directly via the API Server

`kubectl get --raw` lets you issue HTTP GET queries against endpoints using `kubectl`'s configured connection:

```bash
# Discover groups and versions
kubectl get --raw /api
kubectl get --raw /apis
kubectl get --raw /apis/apps/v1

# Cluster-scoped and namespaced collections
kubectl get --raw /api/v1/nodes
kubectl get --raw /api/v1/namespaces/default/pods
kubectl get --raw /apis/apps/v1/namespaces/default/deployments
```

Output is typically JSON and can be long. These commands require cluster connectivity and read permissions for the respective resources; `kubectl get --raw` does not bypass RBAC. Change the `default` namespace in the example if querying another namespace.

---

## 4. Resources, Collections, Individual Names, and HTTP Verbs

### 4.1. A Resource Is a Set of Objects in the API

The `pods` resource is a **collection**; a specific Pod is identified by `metadata.name` within a namespace. Paths generally have two forms:

```text
Collection: /api/v1/namespaces/demo-api/pods
Object:     /api/v1/namespaces/demo-api/pods/web-abc123
```

Core operations:

| HTTP Method | Typical Purpose | Related RBAC Verb |
| --- | --- | --- |
| `GET` an object | Read a specific object | `get` |
| `GET` collection | Read a list of objects | `list` |
| `GET` collection with watch | Stream changes | `watch` |
| `POST` to collection | Create an object | `create` |
| `PUT` to object | Replace/update an object | `update` |
| `PATCH` to object | Partially update an object | `patch` |
| `DELETE` object | Delete an object | `delete` |
| `DELETE` collection | Delete a group of objects per request | `deletecollection` |

This is a **conceptual mapping** and does not mean every resource/subresource supports all methods/verbs. API discovery advertises which verbs an endpoint supports.

`kubectl apply` may use PATCH mechanisms, including **server-side apply** which uses an apply patch with field ownership. Do not equate `apply` with an RBAC verb named `apply`: RBAC evaluates the actual API operations (`patch` or related verbs).

### 4.2. List Is Not the Same as Watch

Controllers need to observe changes rather than repeatedly re-reading all objects. The Kubernetes API provides `list` and `watch` with concepts like `resourceVersion`, `bookmark`, and appropriate watch resumption mechanisms. A long-lived watch can close or expire from history; clients must handle reconnect/relist per the API and library in use.

```text
LIST  /apis/apps/v1/namespaces/demo-api/deployments
WATCH /apis/apps/v1/namespaces/demo-api/deployments?watch=true
GET   /apis/apps/v1/namespaces/demo-api/deployments/web
```

They map to **different RBAC verbs**: having `get` does not mean having `list`, and having `list` does not mean having `watch`. Controller teams typically need `get`, `list`, `watch` on resources the controller observes, plus `create`/`update`/`patch`/`delete` for resources the controller is authorized to manage.

### 4.3. What Is an API Response with `kind: *List`?

`kubectl get pods -o json` typically returns a list object of kind `PodList` containing an `items` array. `PodList` is a collection response type, **not necessarily a standalone REST resource** named `podlists`.

Example:

```json
{
  "apiVersion": "v1",
  "kind": "PodList",
  "items": [
    {
      "apiVersion": "v1",
      "kind": "Pod",
      "metadata": {
        "name": "web-abc123",
        "namespace": "demo-api"
      }
    }
  ]
}
```

The output above is an abbreviated illustration; the real API includes `metadata`, `spec`, `status`, and other fields. Do not write RBAC rules for `podlists` when the goal is `list` permission on the `pods` resource.

### 4.4. Identical Names Across Two Namespaces Are Still Two Different Objects

You can have:

```text
demo-api/Service: web
staging/Service:  web
```

The two Services reside in different namespaces and have distinct API identities. Same `kind`/`name` in different namespaces does not mean the same object. Conversely, `Node` is a cluster-level resource, so `metadata.namespace` is not part of a Node's identity.

---

## 5. Resource Scope: Namespaced and Cluster-Scoped

### 5.1. What Is Namespaced?

A **namespaced** resource includes the namespace as part of its path and object identity:

```text
/api/v1/namespaces/{namespace}/pods/{name}
/apis/apps/v1/namespaces/{namespace}/deployments/{name}
```

Common examples:

- Pod, Service, ConfigMap, Secret, PersistentVolumeClaim.
- Deployment, StatefulSet, DaemonSet, ReplicaSet.
- Job, CronJob.
- Role, RoleBinding, NetworkPolicy, Ingress.
- HorizontalPodAutoscaler, PodDisruptionBudget.

When running `kubectl get pods` without `-n`, `kubectl` uses the current context's namespace (usually `default` if unchanged). To avoid acting on the wrong target, be explicit:

```bash
kubectl get pods -n demo-api
kubectl get deployments -n demo-api
kubectl get pods --all-namespaces
kubectl get pods -A
```

`--all-namespaces` requests viewing namespaced objects across multiple namespaces; it **does not grant extra permissions**. RBAC is still enforced on each API request.

### 5.2. What Is Cluster-Scoped?

**Cluster-scoped** resources do not live inside a namespace:

```text
/api/v1/nodes/{name}
/api/v1/namespaces/{name}
/api/v1/persistentvolumes/{name}
/apis/rbac.authorization.k8s.io/v1/clusterroles/{name}
```

Common examples:

- Node, Namespace, PersistentVolume.
- StorageClass, CSIDriver, CSINode.
- ClusterRole, ClusterRoleBinding.
- CustomResourceDefinition.
- IngressClass.

Do not add `metadata.namespace` to turn a Node/PV/StorageClass into a namespaced resource. A Namespace itself is a **cluster-level object**, even though it represents a naming scope for other resources.

### 5.3. Quick Comparison Table

| Criterion | Namespaced | Cluster-Scoped |
| --- | --- | --- |
| Identity | Group/resource + namespace + name | Group/resource + name |
| Example | `demo-api/deployment/web` | `node/worker-01` |
| Object URL | Contains `/namespaces/{ns}/` segment | No namespace segment |
| `metadata.namespace` field | Used to specify namespace | Not applicable as a scoping field |
| `kubectl -n` flag | Specifies query namespace | Does not make the resource namespaced |
| Typical permissions | Role/RoleBinding in namespace or appropriate cluster-wide role | ClusterRole/ClusterRoleBinding per permission design |

**Scope is a property of the resource type**, not an arbitrary per-object setting. A user cannot add `namespace: demo-api` to a `Node` to dedicate that Node solely to a namespace.

### 5.4. Namespaces Are Not Complete Security Boundaries

Namespaces help partition names and govern many resources, yet they **do not automatically isolate networks, nodes, CPU, data, or access** across all layers.

Separating workloads across teams typically requires combining:

- Accurate RBAC permissions on the API.
- ResourceQuota and LimitRange (where appropriate) for resource governance.
- NetworkPolicy enforced by the CNI to restrict connections.
- Admission policies/Pod Security Admission and `securityContext`.
- Node taints/affinity or separate clusters if strong isolation is required.
- Proper Secret, storage, DNS, and routing management workflows.

Namespaces used properly simplify governance; actual isolation comes from **additional control layers**.

### 5.5. Namespace in Manifests and in Commands

Two ways to specify namespace:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: demo-api
data:
  MODE: test
```

```bash
kubectl apply -f app-settings.yaml
kubectl get configmap app-settings -n demo-api
```

If a manifest already specifies a namespace and the user also passes `-n`, the two values must align; passing a different namespace may be rejected depending on the operation and tool. **Do not rely on the default context** when automating across multiple environments.

---

## 6. Subresources: Specialized Operations on a Resource

### 6.1. Why Do Subresources Exist?

A resource can expose sub-interfaces to read or modify **part of its state** or perform a **specialized action** without granting permission over the entire object.

Common structure:

```text
.../{resource}/{name}/{subresource}
```

Examples:

```text
/apis/apps/v1/namespaces/demo-api/deployments/web/status
/apis/apps/v1/namespaces/demo-api/deployments/web/scale
/api/v1/namespaces/demo-api/pods/web-abc123/log
/api/v1/namespaces/demo-api/pods/web-abc123/exec
```

Subresources can have their own schemas, HTTP methods, and RBAC verbs. Do not assume every subresource returns the same `kind` as its parent.

### 6.2. Table of Key Subresources

| Resource/Subresource | Role | Example RBAC | Related Command/Capability |
| --- | --- | --- | --- |
| `deployments/status` | Read/update Deployment status portion per API contract | `get`, `update`, `patch` depending on client | Controller updating status |
| `deployments/scale` | Read/adjust replica count via `Scale` interface | `get`, `update`, `patch` | `kubectl scale`, HPA |
| `statefulsets/scale` | Replica adjustment interface for StatefulSet | `get`, `update`, `patch` | HPA, scale commands |
| `pods/log` | Fetch container logs in a Pod | `get` | `kubectl logs` |
| `pods/exec` | Open a command execution session in a container | Typically requires `create` | `kubectl exec` |
| `pods/attach` | Attach a session to container I/O streams | Typically requires `create` | `kubectl attach` |
| `pods/portforward` | Create a port-forwarding session via API | Typically requires `create` | `kubectl port-forward` |
| `pods/ephemeralcontainers` | Update ephemeral containers to debug a Pod | Appropriate `update`/`patch` | `kubectl debug` depending on mode |
| `pods/eviction` | Request Pod eviction via Eviction API | `create` | Drain/eviction clients |
| `pods/binding` | Bind a Pod to a Node via Binding API | `create` | Scheduler/binding clients |
| `serviceaccounts/token` | Request token issuance via TokenRequest API | `create` | Tools using TokenRequest |

**Note:** Subresource support varies by resource type and version. Streaming protocols may use specialized HTTP methods/upgrades depending on client/server version; RBAC permissions must be tested against the actual client and cluster in use. For example, `kubectl exec` typically requires `create` on `pods/exec`, which cannot be inferred from `get pods`.

### 6.3. `/status`: Separating Observed State from Desired State

A Deployment has two common data sections:

```yaml
spec:
  replicas: 3
status:
  replicas: 3
  readyReplicas: 2
  availableReplicas: 2
  observedGeneration: 7
```

- `spec.replicas` describes the **desired replica count**.
- `status.replicas`, `readyReplicas`, and `availableReplicas` reflect **what the controller observes**.
- `metadata.generation` typically increments when desired state changes; `status.observedGeneration` helps indicate which configuration generation the controller has observed (if the resource/controller provides this field).

Controllers update `/status` without needing permission to modify all of `spec`. For resources supporting a status subresource, writing to the main endpoint is generally not used to modify `status` the way writing to `/status` does. This separation prevents a status-reporting controller from accidentally altering operator intent.

```text
PATCH /apis/apps/v1/namespaces/demo-api/deployments/web/status
```

**Permission example:** An operator that only needs to report status can be granted `patch` or `update` on `widgets/status` without being allowed to update `widgets` on the main endpoint. Depending on the controller, it may still need `get/list/watch` to read objects.

### 6.4. `/scale`: Common Interface for Adjusting Replicas

`/scale` exposes the `Scale` object type, typically shaped as:

```yaml
apiVersion: autoscaling/v1
kind: Scale
metadata:
  name: web
  namespace: demo-api
spec:
  replicas: 5
status:
  replicas: 3
```

Distinguish:

- `Scale.spec.replicas`: **requested** replica count.
- `Scale.status.replicas`: replica count observed via the scale object per the corresponding resource implementation.
- HPA can adjust the scale target of supported workloads without needing to know the full underlying workload schema.
- When scaling via `kubectl`, the controller still needs time to create/delete Pods, the scheduler to place Pods, kubelet to start them, and readiness to pass.

Reading a scale endpoint in a namespace:

```bash
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments/web/scale
```

Reading `/scale` uses HTTP GET. Modifying via `/scale` requires permissions matching the HTTP method used. **Permission to `patch deployments` does not automatically grant `patch deployments/scale`.**

### 6.5. `/log`, `/exec`, `/attach`, and `/portforward`

These are interfaces for observing or interacting with containers:

```bash
kubectl logs deployment/web -n demo-api
kubectl exec -n demo-api pod/web-abc123 -- sh
kubectl port-forward -n demo-api deployment/web 8080:80
```

Distinguish them:

- `logs` reads container output; Kubernetes is not a long-term log storage system. Logs can be lost when containers/nodes are deleted or per runtime retention policies.
- `exec` starts a command/process inside a container and can alter data or runtime behavior; restrict it to people/tools that genuinely need it.
- `port-forward` opens a temporary tunnel from the operator's machine to a selected Pod; it does not turn a Service into a public endpoint.
- `attach` connects to an already-running process's I/O, unlike spawning a new command.

If a user can `get pods` yet gets `Forbidden` on `kubectl logs`, missing `get pods/log` is a prime check. If viewing logs works while `kubectl exec` fails, check `pods/exec` permissions, security policies, and container state.

### 6.6. `/eviction`: Why Is `drain` More Than Just Deleting a Pod?

The Eviction API typically uses the `pods/eviction` subresource to request gracefully evicting a Pod from a node, respecting mechanisms like **PodDisruptionBudget (PDB)** where applicable. Eviction is a policy-aware request; it differs from simply issuing a DELETE on a Pod.

```text
POST /api/v1/namespaces/demo-api/pods/web-abc123/eviction
```

The request body contains an `Eviction` object (typically `apiVersion: policy/v1`, `kind: Eviction`). The appropriate RBAC permission is `create` on `pods/eviction`. Eviction may be rejected or ask for a retry if the disruption would violate protection rules; PDB does not protect against every kind of node failure.

### 6.7. Subresource Access Must Match Exactly

In RBAC:

```yaml
resources: ["pods"]
```

is **not** shorthand for all subresources like `pods/log` or `pods/exec`.

To read logs:

```yaml
resources: ["pods/log"]
verbs: ["get"]
```

For typical `/exec` interaction permission:

```yaml
resources: ["pods/exec"]
verbs: ["create"]
```

To grant permissions on both parent and subresources, list them explicitly (or use wildcards while recognizing the very broad scope). That is why `kubectl auth can-i` recognizes `pods/log` and `deployments/scale` as resource names when checking permissions.

---

## 7. RBAC Ties Directly to Group, Resource, Verb, and Scope

### 7.1. What Questions Do RBAC Rules Answer?

Authorization decisions typically require:

```text
Subject (user / group / ServiceAccount)
  + API group
  + resource or subresource
  + verb
  + namespace or cluster scope
  + other constraints (if any)
```

For instance, the requests below are all distinct:

| Request | Group | Resource | Verb | Scope |
| --- | --- | --- | --- | --- |
| Read Pod `web` | `""` | `pods` | `get` | `demo-api` |
| List Pods | `""` | `pods` | `list` | `demo-api` |
| View Pod logs | `""` | `pods/log` | `get` | `demo-api` |
| Exec into Pod | `""` | `pods/exec` | `create` commonly used | `demo-api` |
| Read Deployment | `apps` | `deployments` | `get` | `demo-api` |
| Scale Deployment | `apps` | `deployments/scale` | `patch` or `update` | `demo-api` |
| Read Node | `""` | `nodes` | `get` | Cluster-level |

RBAC **never implies permissions** merely because `kind` names resemble one another or because another permission exists on the parent.

### 7.2. Minimal Role for a Tool Reading Pods and Logs

Example Role allowing read-only access to specific data in namespace `demo-api`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: demo-api
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list"]
```

Notes:

- `apiGroups: [""]` denotes the **core API group**, not an empty/no-permission group.
- Deployments require `apiGroups: ["apps"]`.
- The log subresource is written as `pods/log`.
- Roles belong to a namespace; these rules do not grant permission to read `nodes`, `namespaces`, or cluster-level resources.
- **Creating a Role grants permissions to no subject yet.** You need a `RoleBinding` attaching the Role to the appropriate user/group/ServiceAccount.

Example RoleBinding assuming ServiceAccount `observer` exists in `demo-api`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-to-sa
  namespace: demo-api
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: demo-api
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

This is an illustrative configuration; the `observer` ServiceAccount must exist. Do not grant exec permission just to view logs when in-container command execution is unnecessary.

### 7.3. RoleBinding and ClusterRoleBinding Differ

- **Role** defines rules within a namespace.
- **RoleBinding** applies permissions within **the namespace the binding belongs to**; it can reference either a `Role` or a `ClusterRole`, yet its effective scope remains that namespace.
- **ClusterRole** defines a rule set usable for cluster-scoped resources, namespaced resources across multiple scopes, or non-resource URLs.
- **ClusterRoleBinding** binds a ClusterRole to subjects cluster-wide.

To read `nodes` or `storageclasses`, creating only a RoleBinding in `demo-api` is insufficient for cluster-level access. Conversely, if reading Pods in a single namespace is all that is needed, a RoleBinding is usually preferable to granting cluster-wide access.

### 7.4. Restricting Permissions by Resource Name

An RBAC rule can include `resourceNames` to restrict **specific object names** for supported verbs. Example:

```yaml
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["app-settings"]
verbs: ["get", "update"]
```

Understand the limitations:

- `create` generally cannot be restricted by `resourceNames` in an equivalent way because the object name may not yet be established at authorization time.
- With `list` and `watch` using `resourceNames`, the client must supply a **matching `metadata.name` field selector** for the request to be authorized.
- Do not use `resourceNames` as full tenant isolation when many other APIs and subresources exist.

Permission design must follow actual API behavior rather than just looking at `kubectl` command names.

### 7.5. Checking Permissions Before Debugging

```bash
kubectl auth can-i get pods -n demo-api
kubectl auth can-i list pods -n demo-api
kubectl auth can-i get pods/log -n demo-api
kubectl auth can-i create pods/exec -n demo-api
kubectl auth can-i patch deployments/scale -n demo-api
kubectl auth can-i get nodes
```

`can-i` evaluates permissions of **the subject active in the current context**. The result does not guarantee subsequent operations will succeed: requests can still be blocked by admission, validation, policies, or runtime state.

To check another ServiceAccount's permissions, users with sufficient impersonation rights can pass `--as=system:serviceaccount:demo-api:observer`. Do not assume you have permission to impersonate others.

---

## 8. Extended Resources: CRDs, Custom Resources, and Aggregated APIs

### 8.1. CRDs Create New API Resources

Kubernetes supports **CustomResourceDefinitions (CRDs)** to register new resource types in the API. For example, an operator managing `Widget` objects under group `demo.example.com`:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.demo.example.com
spec:
  group: demo.example.com
  scope: Namespaced
  names:
    plural: widgets
    singular: widget
    kind: Widget
    shortNames:
      - wd
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                size:
                  type: integer
                  minimum: 1
```

In this example:

- `CustomResourceDefinition` is a **cluster-level resource** under `apiextensions.k8s.io/v1`.
- The custom resource `widgets` has **Namespaced scope**, determined by the CRD's `spec.scope`.
- The group/resource endpoint of a custom resource will be:

```text
/apis/demo.example.com/v1/namespaces/demo-api/widgets
```

- A custom object manifest:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: sample-widget
  namespace: demo-api
spec:
  size: 2
```

This is an academic example of a minimal schema. In production, CRDs need proper schemas, validation, versioning, conversion, and operational policies.

### 8.2. Having a CRD Resource Does Not Guarantee a Controller Exists

The API server can store and read custom objects declared via a CRD. Yet when you create:

```yaml
kind: Widget
spec:
  size: 2
```

**it does not mean Pods, Services, or volumes will appear automatically**. Only when a controller/operator implements reconciliation logic for `Widget` can `spec.size` be translated into actions.

Distinguish:

```text
CRD                 → defines the API, schema, scope, and version
Custom Resource     → a concrete object instance of that API
Custom Controller   → program watching objects and executing behavior
```

If a custom resource uses `Cluster` scope, the path omits `/namespaces/{ns}`. You cannot change scope by adding `metadata.namespace` to an object; it must be designed properly in the CRD and upgrade plan.

### 8.3. CRDs Can Declare `/status` and `/scale`

Inside a CRD, API authors can configure subresources:

```yaml
subresources:
  status: {}
  scale:
    specReplicasPath: .spec.replicas
    statusReplicasPath: .status.replicas
```

The snippet above is only an **addition** inside an appropriate `spec.versions[]` entry, not a complete CRD manifest. To work, the schema and objects must include matching `spec.replicas` and `status.replicas` fields alongside other Scale API requirements.

When enabled:

- Controllers can update `/status` without altering intent in `spec`.
- HPA can interact with a custom resource's `/scale` **if** related conditions and metrics/controller support are satisfied.
- RBAC for `widgets/status` and `widgets/scale` remains separate from `widgets`.

### 8.4. API Aggregation

Beyond CRDs, Kubernetes has an **API aggregation layer**, allowing registration of an `APIService` to integrate an extension API server into the Kubernetes API. Several metrics systems and extensions use this mechanism.

Two distinct approaches:

| Model | How It Extends | What to Observe |
| --- | --- | --- |
| **CRD** | Main API server serves custom resources defined by a CRD | CRD, schema, served/storage versions, conversion, controller |
| **Aggregated API** | Main API server proxies requests for the matching group/version to an extension API server | `APIService`, extension Service/endpoints, TLS, availability |

If `kubectl api-resources` malfunctions due to a broken API extension, the cause may lie in discovery or an unhealthy `APIService`. Identify the specific API group involved; do not conclude all of core Kubernetes is broken from one extension failure.

### 8.5. Avoiding Name Collisions and Schema Assumptions

In multi-CRD environments, the same resource name can appear across different groups. For example, `widgets` resources from two independent groups are not the same object type.

When looking them up:

```bash
kubectl api-resources -o wide
kubectl get customresourcedefinitions
kubectl explain <resource> --api-version=<group/version>
```

Replace placeholders with actual discovery values. When names collide, qualify the resource with its group, specify full `apiVersion` and `kind` in manifests, and avoid ambiguous short names in production automation.

---

## 9. Integrated Example: From Manifest to Paths and Permissions

Suppose a system has three resources:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-api
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: app
          image: nginx:stable-alpine
          ports:
            - containerPort: 8080
```

**This is an API comparison sample**, not a complete workload for testing HTTP access: default NGINX configuration listens on port 80, whereas the sample sets `targetPort: 8080` and `containerPort: 8080`. To run in practice, align the application port and Service port (e.g., change both to 80). API acceptance of YAML does not mean the app already serves requests.

Based on the manifest:

| Component | Group/Version | Kind | Resource/Path |
| --- | --- | --- | --- |
| Service `web` | Core `v1` | `Service` | `/api/v1/namespaces/demo-api/services/web` |
| Deployment `web` | `apps/v1` | `Deployment` | `/apis/apps/v1/namespaces/demo-api/deployments/web` |
| Pod created by Deployment | Core `v1` | `Pod` | `/api/v1/namespaces/demo-api/pods/{pod}` |
| Scale of Deployment | Deployment scale interface | `Scale` | `/apis/apps/v1/namespaces/demo-api/deployments/web/scale` |
| Logs of Pod | Core `v1` | Log stream data | `/api/v1/namespaces/demo-api/pods/{pod}/log` |

The name `web` can simultaneously name both a **Service** and a **Deployment** in the same namespace because they belong to **different resources**. Controller-generated Pod names can differ; do not guess Pod names from the Deployment name to call the API directly.

### 9.1. Describing the Data and Permission Flow

```mermaid
flowchart TD
    M["Manifest: apiVersion + kind + metadata"] --> MAP["Discovery / RESTMapper: GVK → GVR"]
    MAP --> URL["Resource URL + namespace/name"]
    URL --> AUTH["API server: Authentication / RBAC / Admission"]
    AUTH --> OBJ["Object read/written or rejected"]
    OBJ --> CTR["Controller observes spec and updates status"]
    CTR --> STATUS["Subresource status"]
    HPA["HPA / operator"] --> SCALE["Subresource scale"]
    SCALE --> AUTH
    OBS["Observability tools"] --> LOG["Pod log / exec / portforward"]
    LOG --> AUTH
```

The diagram reminds us that `kubectl` does not guess URLs from filenames: the client maps **GVK in the manifest** to **GVR of the API endpoint** based on supported discovery/schemas.

---

## 10. Safe Practice in a Test Namespace

> Perform this on a learning cluster where you have permission to create Namespaces and workloads. Start by verifying the context. Write commands only affect `demo-api`; raw API reads and discovery do not modify resources. Avoid testing on production clusters or shared namespaces.

### 10.1. Inspecting APIs Supported by the Cluster

```bash
kubectl config current-context
kubectl api-versions
kubectl api-resources -o wide
kubectl api-resources --api-group=apps
kubectl api-resources --namespaced=false
kubectl explain deployment --api-version=apps/v1
kubectl explain deployment.spec --api-version=apps/v1
```

Answer through observation:

- Which `APIVERSION` does Pod belong to? Is it namespaced?
- Which group does Deployment belong to? How does Kind differ from resource?
- Are Node, StorageClass, and ClusterRole namespaced?
- Is group/version `autoscaling/v2` served by the cluster?
- Are there any custom resources provided by CRDs or API extensions?

### 10.2. Creating a Deployment with Matching Ports

Save as `api-resources-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-api
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-api
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
```

In production, use tested images pinned by digest; `nginx:stable-alpine` is a mutable tag used here for illustration.

```bash
kubectl apply -f api-resources-demo.yaml
kubectl -n demo-api rollout status deployment/web
kubectl -n demo-api get deployment,replicaset,pod,service -o wide
kubectl -n demo-api get deployments.apps
kubectl -n demo-api get services
```

`get deployments.apps` explicitly targets the `deployments` resource in group `apps`; `get services` accesses the core `services` resource.

### 10.3. Comparing Standard `get` with Raw Endpoints

```bash
# Deployment object
kubectl -n demo-api get deployment web -o json
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments/web

# Deployment and Service collections
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments
kubectl get --raw /api/v1/namespaces/demo-api/services

# Cluster-scoped path
kubectl get --raw /api/v1/namespaces/demo-api
```

Compare `apiVersion`, `kind`, `metadata.name`, `metadata.namespace`, `spec`, and `status` across commands. The first two commands query the same resource/object with different presentation: `kubectl get deployment` performs discovery/mapping automatically, whereas `--raw` requires the exact API path.

### 10.4. Observing the `/scale` Subresource

```bash
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments/web/scale
kubectl -n demo-api scale deployment/web --replicas=3
kubectl -n demo-api rollout status deployment/web
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments/web/scale
kubectl -n demo-api get pods -o wide
```

Distinguish declared replicas from existing/ready replicas at a point in time. An API GET may return before the controller creates all Pods. Scaling here illustrates updating desired state and controller convergence; `kubectl scale` does not directly tell the container runtime to start more containers.

### 10.5. Comparing Parent and Log Subresource

Retrieve an actual Pod name:

```bash
kubectl -n demo-api get pods -l app=web
```

Then replace `ACTUAL_POD_NAME` with the displayed name:

```bash
kubectl -n demo-api get pod ACTUAL_POD_NAME -o yaml
kubectl -n demo-api logs pod/ACTUAL_POD_NAME
kubectl auth can-i get pods -n demo-api
kubectl auth can-i get pods/log -n demo-api
```

You will see that reading the object and reading logs are **two separate API requests**. `kubectl logs` may show no log lines yet if the Pod has not received requests; that is not necessarily an error.

To generate traffic without exposing the Service to the Internet, use port-forward from your local machine:

```bash
kubectl -n demo-api port-forward service/web 8080:80
# In another terminal on the same machine:
curl http://localhost:8080/
```

`port-forward` is a streaming operation requiring suitable permissions and connectivity; it does not prove public networking is configured.

### 10.6. Observing Namespaced and Cluster-Scoped Resources

```bash
kubectl -n demo-api get pods
kubectl get pods --all-namespaces
kubectl get nodes
kubectl get namespaces
kubectl get storageclasses
kubectl get clusterroles
```

`-n demo-api` applies meaningfully only to namespaced types. If permitted to view cluster resources, note that `nodes`, `namespaces`, `storageclasses`, and `clusterroles` do not live inside `demo-api`.

### 10.7. Cleaning Up the Experiment

Once you have confirmed the context and that `demo-api` is solely for this lesson:

```bash
kubectl -n demo-api get all
kubectl delete namespace demo-api
```

Deleting a namespace **deletes every namespaced resource** inside it, including types not fully listed by `kubectl get all`. Do not execute this on namespaces used by others or containing PVCs/Secrets/data to preserve.

---

## 11. Troubleshooting Errors Based on Group, Resource, Subresource, and Scope

### 11.1. How Do `Forbidden` and `Unauthorized` Differ?

| Code/Case | Cause to Check First | How to Diagnose |
| --- | --- | --- |
| `401 Unauthorized` | Client/token/certificate failed authentication | Context, credentials, authentication mechanism |
| `403 Forbidden` | Subject is authenticated but lacks permissions or was denied by authorization | `kubectl auth can-i`, group/resource/subresource/verb/namespace |
| `404 NotFound` | Object missing or URL/group/version/namespace is wrong | Discovery, `metadata.name`, namespace, and endpoint |
| `405 MethodNotAllowed` | HTTP method not supported by endpoint | `kubectl api-resources -o wide`, API documentation |
| `409 Conflict` | Concurrent/`resourceVersion` update conflict or related precondition | Re-read object, apply appropriate conditional patch/update |
| `422 UnprocessableEntity` | Invalid data per validation/schema | Read field error message and fix manifest |
| `503 ServiceUnavailable` | API server/extension or backing component unavailable | APIService/controller/backend health and logs if available |

This table only lists common directions; **the specific code and message** determine the cause. For instance, `Forbidden` can also originate from admission or policy engines; never conclude it is solely a RoleBinding issue.

### 11.2. Permitted to Read Pods, Yet Logs Are Denied

Error message format:

```text
Error from server (Forbidden):
pods "web-abc123" is forbidden:
User "..." cannot get resource "pods/log"
in API group "" in the namespace "demo-api"
```

How to read it:

- `pods/log` is a **subresource**, not `pods`.
- API group `""` is the **core group**.
- The RBAC verb to check is `get`.
- The namespace requiring permission is `demo-api`.

Run:

```bash
kubectl auth can-i get pods -n demo-api
kubectl auth can-i get pods/log -n demo-api
```

If the results differ, inspect the corresponding Role/ClusterRole and RoleBinding/ClusterRoleBinding. Do not grant `cluster-admin` just to read logs in one namespace.

### 11.3. Confusing Resource with Kind in RBAC

A rule written as:

```yaml
apiGroups: ["apps"]
resources: ["Deployment"]
verbs: ["get"]
```

does not match the expected resource format. In RBAC, `resources` uses the **REST resource** name like `deployments` (lowercase, plural), not the Kind `Deployment`. Correct rule:

```yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["get"]
```

To allow scaling, add a rule for `deployments/scale` with the appropriate verbs.

### 11.4. Wrong Namespace and Resource Scope

Scenario: Deployment `web` lives in `staging`, yet running:

```bash
kubectl get deployment web -n demo-api
```

returns `NotFound`. Verify the actual namespace, or run:

```bash
kubectl get deployments --all-namespaces
```

if permitted. Do not create a duplicate Deployment in another namespace just to make the command succeed before verifying where the application belongs.

Conversely, Node commands have no namespace scope:

```bash
kubectl get node worker-01
```

For Nodes, names have no namespace. Never add `metadata.namespace` to a Node manifest; passing `-n` does not turn it into a namespaced object.

### 11.5. Same Name Across Different Groups

If a cluster has multiple `widgets` resources in different groups, short syntax can be ambiguous. Check:

```bash
kubectl api-resources -o wide
```

Then specify the group-qualified resource, explicit `apiVersion`/`kind`, and inspect endpoints. This is especially important for API extensions/CRDs and automation running across multiple clusters.

### 11.6. Is Slow `status` Update an API Error?

Not necessarily. `spec.replicas=3` is recorded by the API server before the ReplicaSet, scheduler, and kubelet finish. Inspect:

```bash
kubectl -n demo-api get deployment web -o yaml
kubectl -n demo-api describe deployment web
kubectl -n demo-api get pods -o wide
kubectl -n demo-api get events --sort-by=.lastTimestamp
```

Compare `metadata.generation`, `status.observedGeneration` (if present), `readyReplicas`, and Events. If the controller hasn't processed yet or Pods aren't `Ready`, that is a **desired/observed state discrepancy** requiring evidence, not necessarily an API server storage bug.

---

## 12. Designing Clients/Controllers to Follow the API Contract

### 12.1. Discovery Instead of Hardcoding

For a tool managing multiple object types, use a Kubernetes client library/dynamic client together with **RESTMapper/discovery** to translate GVK to GVR. Do not generate plural names with naive rules and do not assume every resource has a namespace.

Conceptual pseudocode:

```text
input = { apiVersion: "apps/v1", kind: "Deployment", metadata: ... }

gvk = parse(apiVersion, kind)
mapping = discovery.RESTMapping(gvk)
# mapping.resource: deployments.apps/v1
# mapping.scope: Namespaced

if mapping.scope == Namespaced:
    endpoint = /apis/apps/v1/namespaces/<namespace>/deployments
else:
    endpoint = /apis/apps/v1/deployments

client.create_or_patch(endpoint, input)
```

This example only illustrates control flow; `RESTMapping` functions and client construction depend on the library/language. Do not hand-assemble URLs and raw HTTP calls when Kubernetes libraries already handle auth, discovery, retries, and version negotiation.

### 12.2. `resourceVersion`, Optimistic Concurrency, and Watch

Controllers typically read objects, compute diffs, update, and continue watching. In multi-actor environments, an object can change between read and write. Kubernetes supports concurrency control via `metadata.resourceVersion` and appropriate PATCH/update operations.

Guidelines:

- Do not overwrite or strip fields owned by other controllers when updating.
- On `409 Conflict`, re-read state and recompute changes; do not blindly overwrite.
- With server-side apply, understand **field ownership/field manager** before using `--force-conflicts`.
- Use library informers/watch/relist to avoid aggressive polling and to recover from expired watches or dropped connections.
- Evaluate `status.observedGeneration` before assuming status reflects the latest spec.
- Separate update permissions for `spec` and `/status` if the API exposes a status subresource.

### 12.3. Status, Conditions, and `observedGeneration`

A well-built controller communicates useful status, not just creating Pods:

```yaml
status:
  observedGeneration: 12
  conditions:
    - type: Ready
      status: "False"
      reason: DependencyUnavailable
      message: "Unable to connect to storage backend"
```

This structure **illustrates a custom resource**, not a universal standard schema across all built-in resources. CRD/controller authors should define clear condition types/reasons per schema and update via `/status` when the subresource is enabled.

Thanks to conditions, operators can see what a resource is waiting on. The Kubernetes API exposes status, while message quality depends on controller authors.

### 12.4. Required Controller Permissions Must Be Explicitly Defined

A custom controller managing `Widget` might need:

```yaml
rules:
  - apiGroups: ["demo.example.com"]
    resources: ["widgets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["demo.example.com"]
    resources: ["widgets/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch", "create", "delete"]
```

This is an **illustrative `rules` snippet** inside a Role/ClusterRole, not a standalone manifest. Actual required permissions depend on whether the controller creates real Pods and what scope the CRD uses. Never grant `*` across all API groups/resources/verbs out of convenience.

### 12.5. Evaluating API Cost and Safety

- Avoid repeated cluster-wide `list` polling when watch/informers fit.
- Never put tokens, Secrets, or sensitive user data into logs or URLs.
- Use dedicated ServiceAccounts, least-privilege RBAC, and standard environment authentication.
- Be cautious with interactive session subresources like `exec`, `portforward`, and `attach` since they open direct runtime access paths.
- Test manifests/CRDs on the target cluster version and track deprecations during Kubernetes upgrades.
- Use `kubectl auth can-i` to verify permissions; run functional tests to confirm admission, networking, controllers, and runtime.

---

## 13. An Overall Reference Diagram

```mermaid
flowchart TB
    F["YAML Manifest: apiVersion, kind, metadata"] --> GVK["GVK identifies data type"]
    GVK --> DISC["Discovery / RESTMapper"]
    DISC --> GVR["GVR: group + version + resource"]
    GVR --> SCOPE{"Resource scope?"}
    SCOPE -->|Namespaced| N["/api[s]/.../namespaces/{ns}/{resource}/{name}"]
    SCOPE -->|Cluster-scoped| C["/api[s]/.../{resource}/{name}"]
    N --> APISERVER["API server"]
    C --> APISERVER
    APISERVER --> RBAC["Authentication + Authorization + Admission"]
    RBAC --> MAIN["Main resource: spec/metadata"]
    RBAC --> SUB["Subresources: status, scale, log, exec..."]
    MAIN --> CTRL["Controller watches and converges"]
    CTRL --> SUB
```

A complete example:

```text
Manifest:
  apiVersion: apps/v1
  kind: Deployment
  metadata:
    name: web
    namespace: demo-api

GVK:
  apps / v1 / Deployment

GVR:
  apps / v1 / deployments

Scope:
  Namespaced

Resource URL:
  /apis/apps/v1/namespaces/demo-api/deployments/web

Subresource scale URL:
  /apis/apps/v1/namespaces/demo-api/deployments/web/scale

Subresource status URL:
  /apis/apps/v1/namespaces/demo-api/deployments/web/status
```

For Pods, use the core group and `/api/v1/...`; for Nodes, use the cluster-level path **without a namespace**. That summarizes the essential distinctions to remember before programming a client or writing an RBAC policy.

---

## 14. Self-Check Questions

**1. Why does a Pod's `apiVersion: v1` differ from a Deployment's `apps/v1`?**

Because Pods belong to the **core group** with an empty group name, while Deployments belong to the **named group `apps`**. Their API paths use `/api/v1` and `/apis/apps/v1`, respectively.

**2. Can `kind: Deployment` be placed verbatim as `"Deployment"` in RBAC `resources`?**

No. `kind` specifies the object type; RBAC `resources` uses the REST resource name, here lowercase plural `deployments`, with `apiGroups: ["apps"]`.

**3. A user can view Pods, yet `kubectl logs` returns Forbidden. Which permission should be checked?**

`get pods/log` in the core group and the Pod's namespace. `get pods` does not automatically grant `get pods/log`.

**4. Can a `Node` be placed in namespace `staging` using `metadata.namespace`?**

No. `nodes` is **cluster-scoped**. Namespace is not an identifying field for Nodes.

**5. Why might `kubectl scale` and `kubectl patch deployment` require different permissions?**

One operation can go through `deployments/scale`; the other goes through the main `deployments` resource. RBAC distinguishes parents from subresources.

**6. When is `status.observedGeneration` useful?**

When checking whether the controller has observed the latest configuration. If `status.observedGeneration` is lower than `metadata.generation`, status may not yet reflect the current desired state (for resources having those fields).

**7. A CRD has `scope: Namespaced` and kind `Widget`. What is the endpoint of a Widget in `demo-api` if group is `demo.example.com`, version `v1`, plural `widgets`?**

`/apis/demo.example.com/v1/namespaces/demo-api/widgets/{name}`. The CRD itself is a cluster-level resource; Widget instances are namespaced per that configuration.

**8. Why is `kubectl api-resources` better than guessing resource names by adding `s` to `kind`?**

Because API discovery provides the true resource name, version, scope, supported verbs, and short names; several names/extensions do not follow simple pluralization rules.

**9. Does a `RoleBinding` referencing a `ClusterRole` automatically grant `get nodes` to a user in that namespace?**

No. A RoleBinding applies permissions within its binding namespace; granting permissions on cluster-scoped resources like `nodes` requires appropriate cluster-level bindings.

**10. How does `POST /api/v1/namespaces/demo-api/pods/my-pod/eviction` differ from `DELETE` on a Pod?**

It sends an **Eviction API request** through the `pods/eviction` subresource, which can respect disruption policies like PDBs; DELETE deletes the main resource directly. RBAC permissions and behavior can differ.

**11. Why might an operator allowed to update `widgets/status` still be forbidden from editing `widgets/spec`?**

Because the status subresource is an independent endpoint. RBAC can allow `update/patch` on `widgets/status` while granting only `get/list/watch` on the main `widgets` resource.

**12. During a cluster upgrade, a manifest using an old version fails mapping. How should you handle it?**

Check the new cluster's API discovery, find served groups/versions/resources, update the manifest to the current schema, and test; never treat disabling validation as a substitute for a removed API endpoint.

---

## 15. Cheat Sheet and Conclusion

| When You Need To... | Check... | Example |
| --- | --- | --- |
| Identify object type from manifest | GVK: `apiVersion` and `kind` | `apps/v1`, `Deployment` |
| Call the resource REST API | GVR: group/version/resource | `apps/v1/deployments` |
| Know if namespace is required | Scope via discovery | `pods`: true; `nodes`: false |
| Know who can read/edit | RBAC: group, resource, verb, namespace | `get pods/log` in `demo-api` |
| Read controller status | Resource object and `/status` subresource | `deployments/web/status` |
| Adjust replicas | `/scale` interface and workload controller | `deployments/web/scale` |
| View logs or enter a container | Specialized subresources | `pods/log`, `pods/exec` |
| Work with extension APIs | CRD/APIService and discovery | `widgets.demo.example.com` |
| Diagnose 404/403 errors | Endpoint, namespace, group/version, verb, permissions | `kubectl auth can-i`, `api-resources` |

**Core principle:** Manifests describe objects using **GVK**; the API operates on collections using **GVR**; every resource has a clear **scope**; subresources expose dedicated interfaces for capabilities like **status, scale, and logs**. Identifying these four layers accurately helps you deploy workloads, enforce least-privilege RBAC, operate controllers/HPA, and troubleshoot Kubernetes consistently according to desired state.

### References

- [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/) — Resource organization, operations, and API mechanisms.
- [Kubernetes API Overview](https://kubernetes.io/docs/reference/using-api/) — Guide to using the Kubernetes API.
- [API Reference](https://kubernetes.io/docs/reference/kubernetes-api/) — API groups, objects, and endpoints by version.
- [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/) — Object names and identities.
- [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — Namespaced management scopes.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Rules for API groups, resources, and verbs.
- [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — CRDs and custom resources.
- [Extend the Kubernetes API with CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/) — Declaring CRDs and subresources.
- [API Aggregation Layer](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/) — Aggregated API servers.
- [kubectl api-resources](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_api-resources/) — Resource discovery.
- [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — Permission checks.
