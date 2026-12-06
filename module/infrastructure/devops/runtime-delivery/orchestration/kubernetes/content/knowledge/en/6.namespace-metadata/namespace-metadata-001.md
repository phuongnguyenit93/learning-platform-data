# Namespaced Resources and Cluster-Scoped Resources

A Kubernetes cluster can serve multiple applications, multiple environments, and multiple deployment teams. To allow teams to use resource names such as `web`, `settings`, or `backend` without constantly colliding with one another, Kubernetes provides **namespaces**: a logical naming scope for certain resource types. However, **not every Kubernetes resource belongs to a namespace**. Objects representing shared infrastructure such as `Node`, `PersistentVolume`, and the `Namespace` object itself exist at **cluster scope** (*cluster-scoped*).

In the **Namespace and Metadata** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, distinguishing between these two scopes is an essential skill for deploying, updating, monitoring, and troubleshooting workloads from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. If you misunderstand scope, you may spend time searching for a Pod you just created, grant broader permissions than necessary, reference the wrong Secret, or think two Services with the same name are the same object.

After this lesson, you will be able to:

- Distinguish between **namespaced** and **cluster-scoped** resources and recognize several common examples.
- Determine scope from the API server using `kubectl api-resources` instead of guessing by Kind name.
- Explain the role of `metadata.name`, `metadata.namespace`, labels, and the ways to select a namespace when using `kubectl`.
- Deploy the same Deployment/Service manifest into two namespaces, and inspect identity and Service name resolution.
- Distinguish namespaces from authorization, resource quota, network isolation, and security isolation mechanisms.
- Identify the root cause when a resource "disappears", a command reports `NotFound`/`Forbidden`, or a workload is blocked by quota.

## 1. What Is a Namespace and What Problem Does It Solve?

A **Namespace** is a Kubernetes object used to divide the **naming scope** for namespaced resources within the same cluster. For namespaced resources, two objects can share the same `kind` and `metadata.name` if they reside in **two different namespaces**.

For example, two teams can deploy:

```text
Cluster
├── Namespace: team-a
│   ├── Deployment: web
│   ├── Service: web
│   └── ConfigMap: settings
└── Namespace: team-b
    ├── Deployment: web
    ├── Service: web
    └── ConfigMap: settings
```

`team-a/web` and `team-b/web` can represent **two different Deployments**, even though both are named `web`. The name `web` is not required to be unique across the entire cluster for Kind Deployment; it only needs to be unique within its **respective namespace**. At the same time, a Deployment and a Service can still share the name `web` within that same namespace because they are **two different resource types**.

Namespaces are commonly used to:

1. **Separate administrative scope by team, product, or environment**: for example, `team-a`, `team-b`, `staging`. The appropriate division depends on the organization.
2. **Reduce resource name collisions** when multiple workloads coexist in a single cluster.
3. **Scope policies and permissions** for namespaced resources through RBAC `Role`/`RoleBinding`, `ResourceQuota`, `LimitRange`, and `NetworkPolicy` when the corresponding mechanisms are configured.
4. **Support observability and operations**: using namespaces in `kubectl` commands, dashboards, alerts, cost allocation, and deployment workflows.

**Important limitation:** a namespace is a logical boundary of the Kubernetes API; it is **not by default a separate machine, separate network, separate cluster, or absolute security boundary**. Pods in different namespaces can still be scheduled onto the same node; connectivity between them may be allowed if no network policy blocks it.

## 2. Two Resource Scopes: Namespaced and Cluster-Scoped

### 2.1. Namespaced Resources

A **namespaced resource** exists within a specific namespace. When working with it, you must consider `kind`, `metadata.name`, and `metadata.namespace`.

| Category | Common Namespaced Kinds | Example Usage |
| --- | --- | --- |
| Running workloads | `Pod`, `Deployment`, `ReplicaSet`, `StatefulSet`, `DaemonSet`, `Job`, `CronJob` | Deploying applications, replicas, and jobs |
| Application networking | `Service`, `Ingress`, `NetworkPolicy`, `EndpointSlice` | Finding Pods, exposing access, and connection policies |
| Configuration/identity | `ConfigMap`, `Secret`, `ServiceAccount` | Runtime config, credentials, and Pod identity |
| Storage | `PersistentVolumeClaim` (PVC) | Requesting volumes for workloads in the namespace |
| Autoscaling and quotas | `HorizontalPodAutoscaler`, `ResourceQuota`, `LimitRange` | Scaling Pods and setting usage limits |
| Authorization | `Role`, `RoleBinding` | Controlling permissions for resources in the namespace |

For example, a `Secret` named `db-password` in namespace `team-a` is **not** the Secret with the same name in `team-b`. Pods typically reference Secrets/ConfigMaps for configuration and image pulls **within the Pod's own namespace**, according to the rules of those respective API references.

### 2.2. Cluster-Scoped Resources

A **cluster-scoped resource** does not belong to any namespace. Object identity generally consists of the **resource type and name at cluster scope**; `metadata.namespace` is not attached when declaring it.

| Common Cluster-Scoped Kinds | Meaning |
| --- | --- |
| `Namespace` | The object itself representing a namespace; a namespace does not reside inside another namespace |
| `Node` | Worker/control-plane node managed by the API at cluster scope |
| `PersistentVolume` (PV) | Volume resource advertised at cluster scope, which can be claimed by a compatible PVC |
| `StorageClass` | Describes a storage provisioner class and provisioning policies |
| `ClusterRole`, `ClusterRoleBinding` | Defines/grants permissions at cluster scope or serves as a basis for narrowly scoped bindings |
| `CustomResourceDefinition` (CRD) | Registers an extended resource type and the scope for that type |
| `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration` | Registers admission webhooks applied according to configuration |
| `PriorityClass` | Scheduling priority class at cluster scope |

A **CRD** is cluster-scoped, but **the custom resources (CRs) created from a CRD can be either namespaced or cluster-scoped**, depending on the CRD's `spec.scope`. Therefore, you should not conclude the scope of an unfamiliar Kind based solely on its name or because it was created by an operator.

### 2.3. Commonly Confused Pairs

| Object A | Scope of A | Object B | Scope of B | Correct Understanding |
| --- | --- | --- | --- | --- |
| `Namespace` | Cluster | `Deployment` | Namespace | Namespace manages the naming scope of the Deployment; Namespace itself has no parent namespace |
| `Node` | Cluster | `Pod` | Namespace | A Pod belongs to a namespace but is placed by the scheduler onto a shared cluster node |
| `PersistentVolume` | Cluster | `PersistentVolumeClaim` | Namespace | A namespaced PVC can bind to a compatible cluster-scoped PV |
| `StorageClass` | Cluster | `PersistentVolumeClaim` | Namespace | A PVC selects a StorageClass; this does not move the StorageClass into the namespace |
| `ClusterRole` | Cluster | `RoleBinding` | Namespace | A RoleBinding can reference a ClusterRole, but restricts the effect of namespaced permissions to the binding's namespace |
| `ClusterRoleBinding` | Cluster | `RoleBinding` | Namespace | The two binding types have different permission grant scopes |

**Cluster-scoped does not mean "accessible to everyone"**: access is still determined by authentication, RBAC authorization, and cluster policies. Conversely, namespaced resources are not automatically isolated from access from other namespaces.

## 3. How to Determine Scope Directly from the API Server

You should not rely entirely on memorized tables because Kubernetes versions and CRDs can vary. API discovery lets you query **the cluster you are connected to**.

First, verify your context:

```bash
kubectl config current-context
kubectl cluster-info
```

List namespaced resources:

```bash
kubectl api-resources --namespaced=true
```

List cluster-scoped resources:

```bash
kubectl api-resources --namespaced=false
```

Display more detailed information:

```bash
kubectl api-resources -o wide
```

The output of `kubectl api-resources` typically includes these columns:

```text
NAME           SHORTNAMES   APIVERSION   NAMESPACED   KIND
pods           po           v1           true         Pod
deployments    deploy       apps/v1      true         Deployment
namespaces     ns           v1           false        Namespace
nodes          no           v1           false        Node
```

This is **illustrative data**; actual results depend on the cluster. **The `NAMESPACED` column** is the direct answer: `true` means the object is namespaced, and `false` means the object is cluster-scoped. The `APIVERSION` and `KIND` columns also help you write manifests accurately.

Some commands to inspect familiar resources:

```bash
# Find resource names and scopes in the apps API group
kubectl api-resources --api-group=apps

# List cluster-scoped objects
kubectl get namespaces
kubectl get nodes
kubectl get storageclasses

# List namespaced workloads in the current namespace
kubectl get deployments
kubectl get pods

# View Pods across all namespaces if RBAC allows
kubectl get pods --all-namespaces
```

`--all-namespaces` (abbreviated `-A`) is used to list a **namespaced resource** type across the entire cluster. Having `list` permission in one namespace does not necessarily grant permission to `list` across all namespaces. **`kubectl get all -A` does not mean retrieving every Kubernetes resource type**: `all` is only a category covering a subset of resource types; to discover all resources, use `kubectl api-resources`.

If a discovery query or `get` returns `Forbidden`, that may be an RBAC permission error rather than the resource not existing. When unable to connect to the API server, check your context/kubeconfig and network before reasoning about scope.

## 4. `metadata.namespace`, Resource Names, and Selecting a Namespace

A namespaced Deployment manifest can declare:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: team-a
spec:
  replicas: 1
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
```

In this example:

- `metadata.name: web` is the **Deployment** name.
- `metadata.namespace: team-a` specifies the namespace in which the Deployment exists; that namespace must exist beforehand.
- `metadata.labels` (if declared) are labels supporting selection, lookup, grouping, and policies; **they do not determine scope**. Two resources with identical labels in two namespaces are still two separate objects.
- `spec.template.metadata.labels` are the labels of the **created Pods**, which play a role in Deployment/Service selectors; they do not replace `metadata.namespace` on the Deployment.

### 4.1. Three Ways to Specify Namespace When Using `kubectl`

**Method 1 — Namespace written in the manifest:**

```yaml
metadata:
  name: web
  namespace: team-a
```

**Method 2 — Command-line flag, when the manifest does not declare a namespace:**

```bash
kubectl -n team-a get pods
kubectl -n team-a apply -f web.yaml
```

**Method 3 — Default namespace in the kubeconfig context:**

```bash
# View the namespace of the active context; may be empty if not configured
kubectl config view --minify -o jsonpath='{..namespace}'

# Change the default namespace of the CURRENT context in the local kubeconfig
kubectl config set-context --current --namespace=team-a
```

If the context has no namespace set, commands targeting namespaced resources typically use `default` when you do not explicitly specify `-n`. The `-n` flag selects the namespace for the current operation. When a manifest already declares a specific namespace, **do not pass a conflicting `-n` flag**; depending on the command, the API may reject it or the client may behave unexpectedly. To avoid mistakes, in CI/CD you should pick one consistent approach and verify the context before applying.

The command `kubectl config set-context --current --namespace=team-a` modifies the **kubeconfig on your local machine**; it does not move any resources between namespaces and does not create a namespace. If you share a kubeconfig across multiple tasks, consider passing `-n` explicitly to reduce confusion.

### 4.2. Object Scope Differs from Inner Container Placement

In a Deployment manifest, `spec.template` is the **Pod template**. Pods created by the ReplicaSet will reside in the **same namespace** as the Deployment. Kubernetes does not use a namespaced Deployment to automatically create Pods in another namespace.

A Pod placed onto a Node by the scheduler does not thereby "move" to cluster scope. A Node can simultaneously run Pods from multiple namespaces, for example:

```text
Node worker-1 (cluster-scoped)
├── Pod team-a/web-...
├── Pod team-b/api-...
└── Pod kube-system/coredns-...
```

You cannot "change the namespace" of an existing Deployment/Pod by editing `metadata.namespace` in place. Typically, you must create the corresponding object in the new namespace, verify dependencies (Secrets, ConfigMaps, PVCs, ServiceAccounts, permissions), and manage traffic/state cutover; data migration must also be considered.

## 5. Default and System Namespaces

A Kubernetes cluster typically comes with built-in namespaces:

| Namespace | Typical Purpose | Notes |
| --- | --- | --- |
| `default` | Namespace used when no other namespace is specified | Not a special isolation zone or inherently safe default for all teams |
| `kube-system` | Contains Kubernetes system components and add-ons | Should not be used as a place to deploy practice applications |
| `kube-public` | Contains resources that can be configured to be readable by many users, including unauthenticated users in some scenarios | Do not place Secrets or sensitive data based on the namespace name |
| `kube-node-lease` | Contains Lease objects for node heartbeats/status | Serves internal mechanisms; not for regular workloads |

System namespaces may be added or vary depending on the distribution and provider. You should create **dedicated practice namespaces** for easy observation and cleanup, rather than applying exercises into `default` or `kube-system`.

A Namespace can carry labels/annotations:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-blue
  labels:
    environment: training
    owner: learning-team
  annotations:
    description: "Namespace for Kubernetes learning exercises"
```

Labels can be used by policies or management tools to select namespaces; annotations are generally for metadata not used as selectors. Labels **do not by themselves activate RBAC permissions, quotas, network restrictions, or isolation mechanisms**: there must be a controller/policy that actually consumes those labels.

## 6. Hands-On: Same Deployment and Service Name in Two Namespaces

The goal is to observe that the **same manifest and same name** can create two workloads with independent API identities. This example requires a test cluster with working `kubectl`, permission to create namespaces/Deployments/Services/Pods, and worker nodes able to pull public images. If you lack permission to create namespaces, replace the creation commands with two test namespaces provided by your administrator.

### 6.1. Create Two Test Namespaces

```bash
kubectl config current-context
kubectl create namespace demo-blue
kubectl create namespace demo-green

kubectl get namespaces demo-blue demo-green
```

Do not run `create` if a namespace with the same name already exists and contains someone else's workloads. Choose unique names appropriate for your cluster and replace the names consistently throughout the example if needed.

### 6.2. One Manifest Used for Both Namespaces

Create `web-lab.yaml` **without declaring `metadata.namespace`**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  labels:
    app: demo-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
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
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  labels:
    app: demo-web
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Deploy:

```bash
# Validate the manifest against the API server before persisting
kubectl -n demo-blue apply --dry-run=server -f web-lab.yaml
kubectl -n demo-green apply --dry-run=server -f web-lab.yaml

# Create the same Kind and name in two namespaces
kubectl -n demo-blue apply -f web-lab.yaml
kubectl -n demo-green apply -f web-lab.yaml
```

**Why is there no conflict?** Both applies create `Deployment/demo-web` and `Service/demo-web`, but each object belongs to its own namespace. These are two distinct workloads, not a single Deployment shared across both namespaces.

### 6.3. Observe Status and Metadata

```bash
kubectl -n demo-blue rollout status deployment/demo-web --timeout=120s
kubectl -n demo-green rollout status deployment/demo-web --timeout=120s

kubectl -n demo-blue get deployments,services,pods -o wide
kubectl -n demo-green get deployments,services,pods -o wide

# View the namespace directly in output, if your identity has list-all permissions
kubectl get deployments -A
kubectl get pods -A

# View metadata.namespace of a specific object
kubectl -n demo-blue get deployment demo-web \
  -o jsonpath='{.metadata.namespace}{" / "}{.metadata.name}{"\n"}'
```

Expected state after a successful rollout:

| Namespace | Kind | Name | Meaning |
| --- | --- | --- | --- |
| `demo-blue` | Deployment | `demo-web` | Manages one Pod in `demo-blue` |
| `demo-blue` | Service | `demo-web` | Selects Pods with label `app: demo-web` in `demo-blue` |
| `demo-green` | Deployment | `demo-web` | Manages a different Pod in `demo-green` |
| `demo-green` | Service | `demo-web` | Selects matching Pods in `demo-green` |

Also compare the endpoints of the two Services:

```bash
kubectl -n demo-blue get endpointslices \
  -l kubernetes.io/service-name=demo-web
kubectl -n demo-green get endpointslices \
  -l kubernetes.io/service-name=demo-web
```

Two Services with the same selector `app: demo-web` **do not merge Pods from both namespaces**. A standard Service selector finds Pods **within the Service's own namespace**. Separate ClusterIP addresses and backend EndpointSlices let you observe the difference.

### 6.4. Service DNS Names in Two Namespaces

In a cluster using the default `cluster.local` domain, the two Services have different fully qualified DNS names:

```text
demo-web.demo-blue.svc.cluster.local
demo-web.demo-green.svc.cluster.local
```

A Pod in namespace `demo-blue` can usually use the short name `demo-web` to call the Service in the same namespace. From `demo-green`, to call the Service in `demo-blue`, you should use a name that includes the namespace such as `demo-web.demo-blue` or the full domain name. **A cluster's DNS domain can differ from `cluster.local`**, so check your cluster configuration if the full name does not resolve.

Namespaces **do not automatically block cross-namespace traffic**. Unless a NetworkPolicy, service mesh, firewall, or other mechanism restricts it, a Pod in `demo-green` can still connect to a Service in `demo-blue` via the appropriate DNS name. Successful access still depends on ports, NetworkPolicy, CNI, and application state.

### 6.5. Cleanup Within Exercise Scope

Delete **only the created objects** first:

```bash
kubectl -n demo-blue delete -f web-lab.yaml
kubectl -n demo-green delete -f web-lab.yaml
```

Only delete the namespaces if **you created them specifically for this exercise** and have verified they contain no other resources or data that must be kept:

```bash
kubectl delete namespace demo-blue demo-green
```

Deleting a namespace can cascade-delete many namespaced objects, so do not run it out of habit on a shared cluster.

## 7. Namespaces Are Not Security Isolation

Namespaces help divide scope, but **permissions, networking, and resources** are separate policy layers that must be configured appropriately.

| Goal | Related Kubernetes Mechanism | What Does Not Happen Automatically When Creating a Namespace |
| --- | --- | --- |
| Authorize API access | `Role`, `RoleBinding`, `ClusterRole`, `ClusterRoleBinding` | Users are not automatically restricted to reading only their own namespace |
| Limit declared Pod/CPU/RAM counts | `ResourceQuota`, `LimitRange` | No automatic quotas or default requests/limits |
| Restrict traffic to/from Pods | `NetworkPolicy` and a CNI supporting enforcement | Cross-namespace traffic is not automatically blocked |
| Enforce Pod security standards | Pod Security Admission, appropriate admission policies | Privileged containers or hostPath are not automatically forbidden |
| Separate compute resources | Node pools, taints/tolerations, affinity, quotas, and scheduling | Pods from two namespaces are not automatically placed on different nodes |
| Isolate data management | Secret/PVC/RBAC/storage backend/backups and infra policies | Physical volumes are not automatically encrypted, backed up, or isolated |

### 7.1. RBAC: Namespaced Permissions vs. Cluster-Wide Permissions

Suppose team A should only be able to view Deployments in `demo-blue`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-reader
  namespace: demo-blue
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: deployment-reader-binding
  namespace: demo-blue
subjects:
  - kind: ServiceAccount
    name: viewer
    namespace: demo-blue
roleRef:
  kind: Role
  name: deployment-reader
  apiGroup: rbac.authorization.k8s.io
```

This example only illustrates the policy: you must separately create `ServiceAccount/viewer` in `demo-blue` if you want to apply the binding. A `RoleBinding` restricts the effect of a Role to the **namespace containing the binding**. To reuse a rule set, a RoleBinding can reference a **ClusterRole**; in that case, permissions for namespaced resources are still granted **only within the RoleBinding's namespace**. Conversely, a **ClusterRoleBinding** generally grants the permissions described by a ClusterRole across the entire cluster, depending on resources/verbs.

Check the permissions of the current identity:

```bash
kubectl auth can-i get deployments -n demo-blue
kubectl auth can-i list pods -n demo-green
kubectl auth can-i get nodes
```

`kubectl auth can-i` checks **Kubernetes API** permissions; it does not verify registry access, database credentials, or Pod-to-Pod network connectivity.

### 7.2. Quotas and LimitRange in a Namespace

`ResourceQuota` can cap the total number of Pods or total requested resources in a namespace. This example is **illustrative; do not apply it to a shared namespace without evaluating workloads**:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: demo-blue
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 2Gi
```

`LimitRange` can apply defaults/min/max values for container/Pod/PVC resources according to supported types. These mechanisms **do not create additional physical CPU/RAM**: the scheduler still has to find a node with sufficient capacity. When a quota is exceeded, the API may reject Pod creation and a Deployment will not reach its desired replica count.

Observe:

```bash
kubectl -n demo-blue get resourcequota
kubectl -n demo-blue describe resourcequota
kubectl -n demo-blue get limitrange
```

### 7.3. NetworkPolicy Must Be Configured and Enforced

`NetworkPolicy` is a **namespaced** resource. A policy has a `podSelector` to select Pods **within the NetworkPolicy's namespace**; `namespaceSelector` can be used in rules to select sources or destinations in other namespaces. Actual enforcement depends on whether the cluster's CNI/network plugin supports NetworkPolicy.

As a **read-only example**, if applied, the following policy selects all Pods in namespace `demo-blue` and allows no ingress traffic to those Pods (subject to exceptions applied by the dataplane/implementation):

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: demo-blue
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

Do not apply a "deny all" policy to real workloads without evaluating traffic flows; it can disrupt services. The policy above focuses on **ingress** and does not automatically set **egress default-deny**. NetworkPolicy does not replace RBAC, TLS, or application-level user access control.

## 8. Cross-Namespace Relationships to Understand Correctly

### 8.1. Secret, ConfigMap, and ServiceAccount

A Pod in `demo-blue` cannot use a standard Secret reference like `secretKeyRef` to directly access a Secret with the same name in `demo-green`. Similarly, `imagePullSecrets` and most Pod configuration references are resolved within the **Pod's namespace**. If credentials must be used across multiple namespaces, implement a managed Secret distribution/sync mechanism with scoped permissions and rotation rather than assuming Secrets are cluster-scoped.

ServiceAccounts are also namespaced. When creating a Pod in `demo-blue`, `serviceAccountName` references a ServiceAccount belonging to `demo-blue`; a RoleBinding can reference a ServiceAccount subject from another namespace if the permission policy is explicitly defined, but the ServiceAccount itself does not "move" with the binding.

### 8.2. Storage: Namespaced PVC, Cluster-Scoped PV

A `PersistentVolumeClaim` (PVC) is created in the workload's namespace; a `PersistentVolume` (PV) is a cluster-scoped resource. A PVC binds to a compatible PV based on StorageClass, access mode, capacity, and topology. An already-bound PV generally cannot be arbitrarily bound at the same time to independent PVCs in two namespaces.

```mermaid
flowchart LR
    subgraph A["Namespace demo-blue"]
       P["Pod app"]
       C["PVC data"]
       P --> C
    end
    subgraph CL["Cluster / storage backend"]
       PV["PV volume-01"]
       SC["StorageClass fast"]
    end
    C -->|"bind"| PV
    C -. "selects storage class" .-> SC
```

If you delete a namespace and its PVC, whether **physical data is retained or deleted** depends on `persistentVolumeReclaimPolicy` and the storage provider. Do not treat deleting a namespace as a safe or reversible data-cleanup operation. For critical data, take backups and test restores before making related changes.

### 8.3. Cluster Resources Shared by Namespaced Workloads

Pods from any namespace can be considered by the scheduler to run on any suitable node, unless constraints or policies prevent it. Pods can reference StorageClass, PriorityClass, and other cluster-wide mechanisms permitted by the API. Therefore, dividing into namespaces does not automatically partition nodes by team, guarantee protection against "noisy neighbor" effects, or reserve node capacity for a namespace.

### 8.4. Service Discovery and Cross-Namespace Access

Services are namespaced. From a Pod in another namespace, use a **namespace-qualified name** to accurately resolve the Service:

```text
http://demo-web.demo-blue:80/
http://demo-web.demo-blue.svc.cluster.local:80/
```

This example assumes the cluster DNS domain is `cluster.local`. DNS resolution only locates the logical endpoint; it does not automatically permit access when network policies, firewalls, proxies, service meshes, or applications enforce other controls.

## 9. Common Errors When Confusing Scope

| Symptom | Cause to Check | How to Verify |
| --- | --- | --- |
| `kubectl get pod web` reports `NotFound` even though the Pod exists | In the wrong namespace, or `web` is not the actual Pod name | `kubectl get pods -n <namespace>`, or `-A` if permitted |
| `kubectl apply -f ...` creates resources in `default` | Missing `metadata.namespace` and the context has no other namespace set | Check namespace in manifest, context, and `-n` |
| API reports namespace does not exist | Namespace not yet created or misspelled | `kubectl get namespaces` and verify exact spelling |
| Node/PV YAML contains `metadata.namespace` | Mistakenly treated a cluster-scoped resource as namespaced | `kubectl api-resources --namespaced=false`, fix the manifest |
| `Forbidden` when running `get -A` | Have read permission per namespace but lack cluster-wide list permission | `kubectl auth can-i list pods -A`; check appropriate permission scope |
| Deployment does not create enough Pods; Events report `exceeded quota` | ResourceQuota in the namespace has been exceeded | `kubectl -n <namespace> describe resourcequota`, Events/describe ReplicaSet |
| Pod cannot find Secret/ConfigMap | Secret/ConfigMap is in another namespace or reference name is wrong | `kubectl get secret/configmap -n <namespace>`, check Pod spec |
| Service exists but has no backends | Selector does not match Pod labels in the same namespace, or Pod is not Ready | `kubectl get pods --show-labels -n ...` and `get endpointslices -n ...` |
| Pods in two namespaces can still connect | Missing appropriate NetworkPolicy or CNI does not enforce it | Check policy, selector scope, and network plugin capabilities |
| Namespace stuck in `Terminating` | Finalizer/resources waiting for cleanup or dependent controller not finished | `kubectl describe namespace`, API conditions/finalizers, controller logs |

**Investigation commands in order:**

```bash
# 1. Right cluster and namespace?
kubectl config current-context
kubectl config view --minify -o jsonpath='{..namespace}'
kubectl get namespaces

# 2. Is this resource namespaced?
kubectl api-resources --namespaced=true

# 3. Where is the resource located? Requires appropriate list permissions
kubectl get deployments -A
kubectl -n demo-blue get deployment demo-web -o yaml

# 4. Affected by quota/policy or selector?
kubectl -n demo-blue get resourcequota,limitrange
kubectl -n demo-blue get networkpolicy
kubectl -n demo-blue get pods --show-labels
kubectl -n demo-blue get endpointslices \
  -l kubernetes.io/service-name=demo-web
```

In practice, "not found" can result from a ReplicaSet-generated Pod name, wrong namespace, wrong Kind, a replaced resource, or lack of view permissions. Read the exact `NotFound`, `Forbidden`, or API access error carefully to identify the cause category first.

### 9.1. Deleting a Namespace Is a Broad Operation

`kubectl delete namespace <name>` requests deletion of the Namespace object and typically triggers deletion of the namespaced resources inside it via controllers/garbage collection. The `Terminating` state can persist if finalizers or API extensions are not functioning. **Do not force-remove finalizers for a "quick cleanup"** without understanding the impact, as this can leave external resources orphaned or prevent data from being reclaimed properly.

**Cluster-scoped** resources such as Nodes, StorageClasses, and CRDs are not deleted simply because a namespace is deleted. Actual data associated with PVs or cloud services still depends on reclaim rules and cluster integrations. Investigate and prepare a recovery plan before handling a stuck namespace.

## 10. Designing Namespaces for Real-World Environments

There is no single namespace naming model for every organization. You can organize by **team**, **application**, **environment**, or a combination of them, as long as ownership and operational boundaries are clear.

Example:

```text
app-catalog-dev
app-catalog-staging
app-catalog-prod
team-payments-dev
team-payments-prod
```

When designing, answer these questions:

1. **Who owns the namespace and workloads?** Use consistent names, labels/annotations, and creation/deletion workflows.
2. **Who can do what?** Use Role/RoleBinding as needed; grant ClusterRoleBinding only when broad permissions are genuinely required.
3. **How much quota?** Calculate based on requests/limits, peak load, and node capacity; add LimitRange if appropriate.
4. **What traffic is allowed?** Design NetworkPolicy according to service flows, accounting for DNS and required egress.
5. **Who owns credentials/data?** Design separate Secret permissions, ServiceAccounts, PVCs, backups, and rotation procedures.
6. **How much isolation is needed?** For untrusted multi-tenant environments or strict regulatory/compliance requirements, **separate clusters or node pools** and additional controls beyond namespaces may be required.
7. **How will you measure and troubleshoot?** Standardize logs/metrics by namespace, owner, and workload; maintain runbooks for quotas, scheduling, networking, image pulls, and rollouts.

Namespaces are a very useful organizational layer when paired with proper policies and observability. Good design helps multi-team applications operate safely on a cluster without confusing resources or permissions.

## 11. Self-Check Exercises

1. Why is `Namespace` cluster-scoped while `Deployment` is namespaced? Can two Deployments with the same name coexist in two namespaces?
2. Which command tells you whether any given Kind is namespaced, even when that Kind is defined by a CRD?
3. A Pod belonging to `team-a` is placed by the scheduler onto `worker-2`. Does this Node belong to namespace `team-a`?
4. Why can `kubectl get pods` and `kubectl get pods -A` return different counts? When is `-A` denied?
5. A `RoleBinding` in `team-a` references a ClusterRole with `get/list pods` rules. In what scope are Pod read permissions granted?
6. If a Service in `team-a` has selector `app: web`, does it select a Pod with `app: web` in `team-b`? How do you call the `web` Service in `team-a` via DNS from `team-b`?
7. Why does a newly created namespace not automatically protect Pods from connections originating in other namespaces?
8. When deleting a namespace containing a PVC bound to a PV, are both the PV and physical data guaranteed to be deleted at the same time?
9. A Deployment wants to run three Pods, but the namespace has hit `ResourceQuota`. At which layer does the failure occur, and what command inspects it?

**Answer hints:** (1) A Namespace represents a cluster-wide naming scope; Deployments are identified within a namespace, so duplicate names are allowed across different namespaces. (2) `kubectl api-resources --namespaced=true/false`. (3) No; Nodes are cluster-scoped, Pods are namespaced. (4) The first queries the currently selected namespace; `-A` queries across namespaces and requires corresponding permissions. (5) Within the RoleBinding's namespace for namespaced resources. (6) No; standard Services only select Pods in the same namespace; use `web.team-a` or the appropriate FQDN. (7) NetworkPolicy/CNI and other security policies are required. (8) No; you must account for reclaim policy, controllers, and the storage backend. (9) API admission/quota may reject Pod creation; check Events, `kubectl describe resourcequota -n ...`, and the ReplicaSet.

**Key takeaway:** **Namespaced resource = Kind + namespace + name; cluster-scoped resource = Kind + name in the cluster.** Before deploying or debugging, query the API server for scope, verify your context and namespace, and then validate the **RBAC → quota → scheduling → networking → readiness** layers accordingly. Namespaces clarify **where resources live**, while safe operations must be ensured through policies and actual testing.
