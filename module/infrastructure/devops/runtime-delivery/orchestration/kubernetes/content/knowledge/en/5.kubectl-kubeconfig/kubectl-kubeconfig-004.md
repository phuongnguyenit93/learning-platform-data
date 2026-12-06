# Creating Resources with Manifests and Distinguishing Declarative Operations from Imperative Commands

> **Chapter:** kubectl and kubeconfig  
> **Context:** Kubernetes receives desired state via its API, and controllers, the scheduler, and kubelet coordinate to bring workloads to that state. A common way to pass desired state is writing a **YAML/JSON manifest** and running `kubectl apply`. You can also create or modify resources with **imperative commands** such as `kubectl create`, `run`, `scale`, `set image`, and `edit`. Both approaches modify objects through the Kubernetes API, yet they differ significantly in configuration management, repeatability, change review, and team collaboration.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the structure of a Kubernetes manifest, from `apiVersion`, `kind`, and `metadata` to `spec`, and explain why a single file can hold multiple objects.
2. Create and update a Deployment/Service with `kubectl apply -f`, then observe how controllers converge from declaration to `Ready` Pods.
3. Distinguish **declarative** management from **imperative** management, even when both use a YAML file.
4. Understand differences among `kubectl create -f`, `apply -f`, `replace -f`, `patch`, `scale`, `set image`, `edit`, and `delete`.
5. Use `kubectl diff`, `--dry-run=client`, `--dry-run=server`, `rollout status`, `describe`, and Events to validate changes and diagnose failures.
6. Identify divergence between manifests in Git and the cluster (*configuration drift*), and coordinate with HPA, other controllers, and GitOps.
7. Operate safely by checking `kubeconfig` context, namespace, RBAC permissions, admission policies, and recovery plans.

---

## 1. A manifest is a description of desired state

A Kubernetes manifest is typically a YAML/JSON document describing **an API object the cluster should manage**. For example, a Deployment describes replica count, image, Pod labels, resource requests, and health checks.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-manifest
  labels:
    app: web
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
            - containerPort: 80
```

The table below helps read a manifest at the right layer:

| Field | Meaning | Key point to remember |
| --- | --- | --- |
| `apiVersion` | API group and version of the resource type | `apps/v1` for Deployment; `v1` for Pod, Service, ConfigMap |
| `kind` | Kubernetes object type | `Deployment`, `Service`, `Namespace`, etc. |
| `metadata.name` | Object name within resource scope | Two Deployments in the same namespace cannot share the same name |
| `metadata.namespace` | Object namespace if the resource is namespaced | Not used to place Node/Namespace/StorageClass inside a namespace |
| `metadata.labels` | Labels for selection, grouping, and querying | Must match related selectors |
| `spec` | Desired configuration/behavior per resource schema | Valid fields depend on `apiVersion` and `kind` |
| `status` | System-observed and updated state | Managed by controllers/kubelet; normally omitted from source manifests |

**A manifest is not a shell script.** YAML describes **objects and field values**, not a sequence of commands executed inside a Pod. A Deployment creating a ReplicaSet, the ReplicaSet creating Pods, the scheduler picking a node, and kubelet starting containers all happen after the API server accepts the object.

A schema-valid object does not guarantee the workload runs properly: an image might fail to pull, nodes might lack RAM, readiness probes might fail, or a Service might match no endpoints. Therefore inspect **`spec`** and **`status`** separately.

### 1.1. A manifest does not have to contain only one object

A single YAML file can contain multiple documents separated by `---`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
  namespace: demo-manifest
data:
  LOG_LEVEL: info
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-manifest
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

`kubectl apply -f file.yaml` processes each object in the file. Resources are accepted by the API server and processed asynchronously by controllers. **Do not treat multiple documents as a single atomic transaction**: one object can be accepted before another fails. Read per-resource output messages and verify state after applying.

### 1.2. Declarative manifests are configuration source, not runtime state

Data you typically manage in manifests includes:

- Workload image and release version.
- Target replica count or mechanism determining replicas.
- Labels, selectors, ports, Service type.
- Requests/limits, probes, volume mounts.
- ServiceAccount, security context, and required policies.
- Non-sensitive application configuration parameters.

Conversely, fields such as `status`, `metadata.resourceVersion`, `metadata.uid`, timestamps, or `managedFields` are generated by the API server and controllers. When you run `kubectl get -o yaml`, you are reading **the live object on the cluster**, not necessarily a clean source manifest ready to commit into Git.

---

## 2. Lifecycle of a declarative change

When you run:

```bash
kubectl apply -f web.yaml
```

`kubectl` reads the declaration, resolves the corresponding API resource, connects to the API server per the active `kubeconfig`, and creates or updates the object. Independent controllers then observe the change.

```mermaid
flowchart TB
    G["Manifest in project directory / Git"] --> K["kubectl apply -f"]
    K --> API["kube-apiserver: authn, authz, admission, validation"]
    API --> ETCD[("Persisted API state")]
    ETCD --> CTRL["Deployment/ReplicaSet controller"]
    CTRL --> POD["Pod objects created / updated"]
    POD --> SCH["Scheduler selects node"]
    SCH --> KUBELET["Kubelet + runtime start containers"]
    KUBELET --> READY["Probes / Pod readiness / status"]
    READY -. "Status and Events" .-> API
    READY --> CHECK["Operator inspects rollout and logs"]
```

Responsibilities in the example:

1. **Operator/CI-CD** decides the desired declaration and submits it via the API.
2. **API server** accepts or rejects the request based on permissions, admission, and validation.
3. **Controllers** detect the desired Pods/revisions to maintain and create or replace related objects.
4. **Scheduler** picks nodes matching resource requests and constraints.
5. **Kubelet and container runtime** run containers on the selected node.
6. **Readiness/Service** determines when backends are eligible to receive traffic through a Service.
7. **Operator** checks `spec`, `status`, Events, and application checks.

`kubectl apply` succeeding **only means the corresponding API request was accepted**, not that all Pods are `Ready` or the service is live on the Internet.

### 2.1. Desired state vs. observed state

Suppose:

```yaml
spec:
  replicas: 3
```

but `kubectl get deployment web` shows 2/3 Pods ready.

- **Desired state:** Deployment requests three replicas.
- **Observed state:** only two replicas are ready at query time.
- **Evidence:** `kubectl describe deployment`, `kubectl describe pod`, Events, logs, and node capacity explain why convergence is incomplete.

When a manifest changes, Kubernetes reconciles **over time**. Thus operational workflows require `apply` **plus** rollout/health verification, rather than stopping at the `configured` line.

---

## 3. Hands-on lab: creating a Namespace, Deployment, and Service with manifests

This lab uses NGINX in a dedicated namespace `demo-manifest`. Run it only on a test cluster where you have permission to create Namespaces, Deployments, and Services. Confirm the right context before acting.

### 3.1. Create a self-contained manifest

Save the entire snippet below as `web-demo.yaml` on the machine running `kubectl`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-manifest
  labels:
    purpose: kubectl-learning
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-manifest
  labels:
    app: web
spec:
  replicas: 2
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      terminationGracePeriodSeconds: 30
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
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-manifest
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Explanation of each section:

| Section | Purpose | Handling component |
| --- | --- | --- |
| `Namespace` | Creates an isolated namespace for the lab | API server and namespace controller |
| `Deployment.spec.replicas: 2` | Requests two application Pods | Deployment/ReplicaSet controllers |
| `selector.matchLabels` and Pod template labels | Connects Pods with Deployment and Service | Controller and endpoint discovery |
| `resources.requests` | Data the scheduler uses for Pod placement | Scheduler |
| `resources.limits` | Runtime resource caps | Kubelet/runtime/OS |
| `readinessProbe` | Determines whether a Pod is ready to receive traffic | Kubelet and endpoint handling |
| `livenessProbe` | Detects containers needing restart | Kubelet |
| `Service.type: ClusterIP` | Stable internal cluster access point | Service API, EndpointSlice, and dataplane |

**Image note:** `nginx:stable-alpine` is convenient in a lab, but it is a mutable tag. For production release workflows, use tested images and consider **pinning by digest** for reproducible artifacts.

**Service note:** `ClusterIP` is an internal cluster access type in standard setups. This file does **not** create a public domain, Ingress controller, or external LoadBalancer.

### 3.2. Check kubeconfig/context

Before any command that can create, modify, or delete objects:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
```

Verify that `current-context` points to the **right cluster**. A context holds references to a cluster, user, and default namespace. Switching contexts changes the destination of subsequent `kubectl` commands; the exact same `web-demo.yaml` could create objects in **another cluster** if the context is wrong.

Examples from here on always specify namespace `demo-manifest` explicitly in workload read/write commands.

### 3.3. Quick check of the manifest before applying

```bash
kubectl apply --dry-run=client -f web-demo.yaml
```

`--dry-run=client` performs partial client-side checking and prepares the request **without persisting resources**; it does not prove RBAC, admission, node capacity, or image pulls will succeed.

You can combine this with schema inspection:

```bash
kubectl explain deployment.spec.template.spec.containers --api-version=apps/v1
kubectl api-resources --api-group=apps
```

If you need server-side validation, use `--dry-run=server` once the required namespace **actually exists**:

```bash
kubectl apply --dry-run=server -f web-demo.yaml
```

**Important pitfall:** If `web-demo.yaml` creates both a new Namespace and resources inside it, server-side dry-run does not persist the Namespace. Thus Deployment/Service objects referencing the nonexistent namespace **may be rejected**, even though a normal apply following proper sequencing would succeed. The right way to server-test is against an existing test namespace, or by separating namespace creation from checking namespaced resources; do not interpret that error as proof the Deployment manifest is invalid.

### 3.4. Send the manifest to the cluster

```bash
kubectl apply -f web-demo.yaml
```

Output will look similar to:

```text
namespace/demo-manifest created
deployment.apps/web created
service/web created
```

Re-running with unchanged content normally returns `unchanged` for objects needing no update. Status output is **an API operation response**, not an end-to-end test.

### 3.5. Observe resources and controller convergence

```bash
kubectl -n demo-manifest get deployment,replicaset,pod,service -o wide
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest get pods -l app=web -o wide
kubectl -n demo-manifest get endpointslices \
  -l kubernetes.io/service-name=web
```

Signals to observe:

- One Deployment requests two replicas.
- A ReplicaSet managed by the Deployment creates Pods.
- The `NODE` column shows which node the scheduler assigned each Pod to; both may land on the same node.
- Pods show `Running` and `READY 1/1` when containers/probes pass.
- The Service selects Pods via label `app=web`; EndpointSlice reflects the corresponding backends.
- `rollout status` may wait or fail if Pods are not ready. When that happens, inspect Events rather than blindly repeating `apply`.

### 3.6. Testing access without a public IP

In one terminal, run:

```bash
kubectl -n demo-manifest port-forward service/web 8080:80
```

In another terminal on the same machine:

```bash
curl -fsS http://127.0.0.1:8080/
```

Seeing the default NGINX page shows the path through `kubectl port-forward` and the container is working. This check **does not prove** public Ingress, LoadBalancer, internal DNS, or NetworkPolicies all work. Stop `port-forward` with `Ctrl+C` after testing.

---

## 4. Declarative and imperative: differing in how state is controlled

### 4.1. Declarative approach

You save desired configuration in a file, then use a tool to converge the cluster to that configuration:

```bash
kubectl apply -f web-demo.yaml
```

The question the operator asks is: **"What state should this object be in?"**

For instance, the source file always wants two replicas and an approved image. Each feature change updates the manifest, goes through review, diff check, apply, and verification. The file is an artifact that can live in Git, show commit history, and replay consistently.

Declarative management is especially suited when:

- Repeating deployments across dev/staging/production.
- Multiple team members review changes.
- GitOps or pipelines manage state.
- Controlling rollback, auditability, and drift.
- Maintaining multiple dependent resources like Deployment, Service, ConfigMap, HPA, and NetworkPolicy.

### 4.2. Imperative approach

You issue a specific command to create or modify an existing object:

```bash
kubectl -n demo-manifest scale deployment/web --replicas=3
```

The question at the moment of action is: **"Perform this change right now."**

The command updates desired state in the Kubernetes API; controllers reconcile from there. However, the change may **not be written back to the source file**, creating divergence between the cluster and Git.

Common imperative commands:

```bash
kubectl create deployment temp-web \
  --image=nginx:stable-alpine -n demo-manifest

kubectl -n demo-manifest scale deployment/temp-web --replicas=2

kubectl -n demo-manifest set image deployment/temp-web \
  nginx=nginx:1.29-alpine

kubectl -n demo-manifest delete deployment/temp-web
```

These commands are **examples acting on `temp-web`**, a different Deployment from `web` in the lab. Run them only when the namespace exists and you intentionally want to create/modify/delete demo resources. Image tags must be verified in an actual registry before use in critical environments.

Imperative commands suit quick tests, debugging observation, or controlled emergency actions. If an object is managed by a GitOps pipeline, direct changes may be flagged or reverted by the reconciliation system per policy.

### 4.3. Behavior comparison table

| Criterion | Declarative (`kubectl apply`) | Imperative (`create`, `run`, `scale`, `set image`...) |
| --- | --- | --- |
| Starting point | Description of desired state | Action specified by the operator |
| Source of truth | YAML/JSON files or tool-generated configs | Command history, unless recorded back as config |
| Repeatability | Can re-apply the same declaration to continue converging | Depends on command: repeating `create` fails with `AlreadyExists`; repeating `scale` sets the same value |
| Team review | Easy via Git/diff/PR | Hard to review if modified directly outside a pipeline |
| Multi-resource updates | File or directory declares multiple objects | Usually acts on one target or group per command |
| Drift handling | Baseline exists to compare against versioned intent | Live changes may not be reflected in source |
| Best-fit scenarios | Repeatable ops, releases, GitOps | Quick prototyping, investigation, controlled fast actions |
| Primary risks | Invalid manifest, field manager conflicts, unverified rollout | Forgetting to record changes, GitOps/HPA conflicts, hard to reproduce |

**Common misconception:** "Having YAML means it is declarative" is false. `kubectl create -f file.yaml` takes a manifest as **input**, but `create` is a **one-time** creation action. Conversely, `kubectl apply -f file.yaml` expresses the intent to create/update objects matching the source configuration.

---

## 5. Comparing commands on the same resource

### 5.1. `kubectl create -f`: creating new objects

```bash
kubectl create -f web-demo.yaml
```

`create` submits a request to create the objects in the file. If an object already exists, the server can return `AlreadyExists`; the command does not mean "make current config match the file" the way `apply` does.

For example, suppose an operator already created `deployment/web` with `apply`. Running `create -f web-demo.yaml` again will not update the Deployment to the new configuration just because the file was edited.

`create` remains useful when you want to **strictly create new objects** and catch name collisions. Generator commands like `kubectl create configmap ...` are also imperative.

### 5.2. `kubectl apply -f`: creating or converging to declaration

```bash
kubectl apply -f web-demo.yaml
```

For nonexistent objects, `apply` creates them. For existing objects, `apply` computes changes to send per the apply mode rather than recreating from scratch.

However:

- `apply` **does not automatically delete resources removed from a file** by default; pruning/deletion requires a separate controlled process.
- `apply` **does not wait for the application to become ready**; combine it with `rollout status`, Pod status, Events, and service checks.
- `apply` **cannot edit immutable fields**; some changes require creating a new resource or planning a migration.
- Apply's intentional repeatability **does not** eliminate conflicts with controllers, admission webhooks, or other tools managing fields.

### 5.3. `kubectl replace -f`: replacing object contents

```bash
kubectl replace -f updated-resource.yaml
```

`replace` updates an object by **replacing the resource representation** in the API request, unlike field-level apply. The tool normally needs a matching `metadata.resourceVersion` to update an existing object; the request may be rejected if the object changed concurrently.

Replacing an entire object with YAML missing required fields can drop configuration or apply unintended defaults. Do not pull `kubectl get -o yaml`, edit arbitrarily, and `replace` in production without understanding field ownership and meanings.

Do not confuse this with `kubectl replace --force`: forced replacement can **delete and recreate the object**, changing its identity and causing downtime; it is not the default update method.

### 5.4. `kubectl patch`: partial updates

```bash
kubectl -n demo-manifest patch deployment web \
  --type=merge -p '{"spec":{"replicas":3}}'
```

This sends a JSON Merge Patch for the `replicas` field. It does not update `web-demo.yaml`. On complex structures such as `containers`/`ports` lists, each patch type has different merge rules; read the schema and documentation carefully.

`patch` is useful when surgically touching an API field or in targeted automation. Still, a successful patch can create drift from Git or conflict with other field managers.

### 5.5. `kubectl scale`: changing replica count via API

```bash
kubectl -n demo-manifest scale deployment/web --replicas=3
```

This is a specialized imperative action. The Deployment controller still manages Pods to meet the new replica count; the command does not start containers directly. If an HPA manages replicas or GitOps maintains a different manifest, clarify which mechanism owns that value.

In environments with HPA, typically **let HPA control replica counts** and manage `minReplicas`/`maxReplicas` in the HPA, rather than continuously overwriting `.spec.replicas` from multiple tools.

### 5.6. `kubectl set image`: updating image directly

```bash
kubectl -n demo-manifest set image \
  deployment/web nginx=nginx:1.29-alpine
```

This updates the image for container `nginx` in the Deployment's Pod template and can trigger a rollout. **The source file still contains the old image** until you edit and commit it.

Do not assume sample image tags always exist in every registry or meet security policies. For Git-managed releases, updating the source manifest and letting the pipeline deploy is far more traceable.

### 5.7. `kubectl edit`: editing a live object in an editor

```bash
kubectl -n demo-manifest edit deployment/web
```

`edit` opens the live object representation for editing and submits changes on save/exit. This is an imperative action; it **does not update** the source manifest tracked in Git.

Use it for investigation or controlled intervention when change-tracking procedures exist. Do not treat `kubectl edit` as the primary release method if your organization manages config via PRs and CI/CD.

### 5.8. `kubectl delete -f`: deleting specified resources

```bash
kubectl delete -f web-demo.yaml
```

This deletes resources named/typed in the file. It is a **deletion action** with real consequences to workloads and related data. It is not a safe "undo" for everything `apply` changed.

Because `web-demo.yaml` includes a Namespace object, deleting by that file can trigger **deletion of the entire namespace** and everything inside it. When practicing, only delete namespaces confirmed to belong exclusively to the lab with no data to keep.

### 5.9. Command summary table

| Command | Primary meaning | Requires resource to exist? | Auto-updates source YAML file? |
| --- | --- | --- | --- |
| `create -f` | Create object | No; duplicate names usually fail | No |
| `apply -f` | Create/update per applied configuration | No; creates if missing | Reads file; does not rewrite file |
| `replace -f` | Replace existing object representation | Usually yes | No |
| `patch` | Partially update object | Yes | No |
| `scale` | Adjust replica count of supported workload | Yes | No |
| `set image` | Change image in Pod template | Yes | No |
| `edit` | Edit live object in editor | Yes | No |
| `delete` | Request object deletion | Target must be identified | No |

---

## 6. How does `kubectl apply` manage changes?

The apply mechanism matters because multiple people, HPA, admission webhooks, and controllers can interact with **the same object**. It is rarely just one person editing YAML and pushing to a cluster.

### 6.1. Client-side apply

In traditional **client-side apply**, `kubectl apply` uses three inputs:

1. The configuration being submitted (*modified*).
2. The previously applied configuration (*last-applied configuration*), typically stored in annotation `kubectl.kubernetes.io/last-applied-configuration`.
3. The live state read from the API server.

From these, the client computes an appropriate patch to send. The goal is to reconcile differences across declaration, last-applied config, and live object without blindly replacing the whole object.

Example:

```bash
kubectl -n demo-manifest apply view-last-applied deployment/web
```

This reads the last-applied configuration if present. Not all objects carry this annotation: objects created with `create`, created by a controller, or managed via server-side apply behave differently.

When running client-side apply on an existing object lacking last-applied, `kubectl` may add tracking info and emit a warning. Thus migrating from another management tool to `apply` requires checking field ownership and potential unintended changes.

### 6.2. Server-side apply

Kubernetes also supports **server-side apply (SSA)**:

```bash
kubectl apply --server-side \
  --field-manager=lesson-manifest \
  -f web-demo.yaml
```

Here the API server processes the apply declaration and tracks **field ownership** via `metadata.managedFields`. Field managers record which actor owns which fields.

For instance, if another controller owns a field you try to change, the API can return a **field conflict** instead of silently overwriting it. This is especially important with HPA or multiple tools touching a Deployment.

**Do not blindly use `--force-conflicts`** to clear errors: forcing ownership can overwrite another controller's intent. Identify which actor should own each field, then adjust manifests/workflows accordingly.

### 6.3. CSA and SSA are not two different object types

Both client-side apply and server-side apply operate on the **same Kubernetes API objects**. They differ in where updates are computed, field tracking metadata, and conflict handling.

| Aspect | Client-side apply | Server-side apply |
| --- | --- | --- |
| Apply calculation | Primarily in `kubectl` client | Primarily in API server |
| Config tracking | Traditional last-applied annotation | `managedFields` and field managers |
| Shared field ownership | Does not model granular ownership like SSA | API server tracks ownership and detects conflicts |
| Activation | Traditional default `kubectl apply -f ...` | `kubectl apply --server-side -f ...` |
| When migrating | Inspect existing object and annotation | Plan field ownership migration |

Avoid randomly mixing both modes on the same multi-controller workload. If a cluster already uses GitOps, follow the apply mode and field manager defined by that tool.

### 6.4. Manifest changes vs. out-of-band changes

Suppose a manifest specifies `replicas: 2`; an operator then runs:

```bash
kubectl -n demo-manifest scale deployment/web --replicas=4
```

The cluster may run 4 replicas while the source file still says 2. What happens if you run `apply` again **depends on the apply mode, field ownership, which fields changed, controllers, and config tools**. Do not promise that every `apply` immediately overwrites every imperative change.

Proper way to check:

```bash
kubectl -n demo-manifest get deployment web \
  -o jsonpath='{.spec.replicas}{"\n"}'

kubectl diff -f web-demo.yaml
kubectl -n demo-manifest describe deployment web
```

Then decide which value is the source of truth, update the file or replica manager, and apply/sync through the proper process.

### 6.5. Server-side apply does not solve application logic

Even though SSA manages field conflicts well, it does not verify:

- Whether an image runs without crashing.
- Whether containers can reach databases/brokers.
- Whether Service selectors have actually `Ready` backends.
- Whether schema migrations are backward/forward compatible across versions.
- Whether the rollout meets SLOs after deployment.

Field ownership manages **API fields**, not service behavior.

---

## 7. Safe workflow: edit file, diff, apply, verify

A sound manifest management workflow typically looks like:

```mermaid
flowchart TD
    E["Edit manifest in repository"] --> V["Lint/schema check and dry-run"]
    V --> D["kubectl diff / review changes"]
    D --> P{"Changes and permissions approved?"}
    P -->|No| E
    P -->|Approved| A["kubectl apply or GitOps sync"]
    A --> R["Observe rollout, Pods, Events"]
    R --> H{"App passes health/SLI checks?"}
    H -->|Yes| G["Record release and monitor"]
    H -->|No| I["Isolate, fix manifest or roll back per runbook"]
    I --> E
```

### 7.1. Before apply: confirm the target

```bash
kubectl config current-context
kubectl config get-contexts
kubectl auth can-i create deployments -n demo-manifest
kubectl auth can-i patch deployments -n demo-manifest
```

Understand that:

- **Context** determines cluster/user/default namespace.
- **Namespace** in the manifest determines where namespaced resources are created.
- **RBAC** might allow `get` while denying `create`, `patch`, `update`, or `delete`.
- **Admission/policy** can reject requests even when RBAC allows them.
- **Quota and LimitRange** can block workloads if resource requests violate limits.

`kubectl auth can-i` checks permissions, **not** whether a manifest will pass admission or run cleanly.

### 7.2. `--dry-run=client` vs. `--dry-run=server`

```bash
kubectl apply --dry-run=client -f web-demo.yaml
```

- Primarily validates on the client; persists no resources.
- Does not verify admission, RBAC, quota, scheduling, or runtime.
- Does not replace dedicated schema/policy validation.

```bash
kubectl apply --dry-run=server -f web-demo.yaml
```

- Sends a dry-run request to the API server for server-side checks without saving changes.
- Exercises authentication, authorization, validation, and dry-run-supporting admission mechanisms.
- Can fail if an admission webhook does not support dry-run or if namespaces/dependencies do not exist yet.
- Does not create real Pods or prove Services, images, or volumes work.

**New namespace case:** If server-side dry-run simultaneously "creates" a Namespace and objects inside it, the Namespace is not persisted between requests; split the steps or test against an existing namespace, as noted in section 3.3.

### 7.3. `kubectl diff -f`: previewing differences before updating

When the namespace and objects already exist:

```bash
kubectl diff -f web-demo.yaml
```

`diff` shows the changes `apply` intends to make, usually via server-side dry-run. Appropriate permissions are required; output can expose configuration details, so handle Secrets and CI logs carefully.

Some environments use **non-zero exit codes** to indicate differences exist, while API errors use another code. In automation, distinguish **differences found** from **command error** per `kubectl` version documentation rather than treating all non-zero exit codes identically.

### 7.4. Apply and monitor state

```bash
kubectl apply -f web-demo.yaml
kubectl -n demo-manifest rollout status deployment/web \
  --timeout=180s
kubectl -n demo-manifest get deployments,pods,services -o wide
kubectl -n demo-manifest get events --sort-by=.lastTimestamp
```

How to read:

- `created`/`configured`/`unchanged` describes the API operation.
- `rollout status` tracks Deployment rollout, not every business health check.
- `get pods` shows `Pending`, `Running`, `Ready`, and node placement.
- Events reveal `FailedScheduling`, `FailedMount`, `ImagePullBackOff`, or probe failures.
- `logs` and HTTP tests are required to evaluate application behavior.

### 7.5. Rollout vs. apply

Updating a Deployment's Pod template (e.g., image) triggers a rollout. However, changing a label outside the Pod template, modifying a ConfigMap, or updating certain Service fields **does not necessarily** trigger a Deployment rollout.

Example:

```bash
kubectl -n demo-manifest rollout history deployment/web
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest describe deployment web
```

`kubectl rollout undo` can revert to an older Deployment revision stored in ReplicaSet history, but it **does not automatically revert other objects** such as Services, ConfigMaps, Secrets, PVCs, or database schemas. If GitOps manages images in Git, align the source repo with your rollback strategy so the broken version is not re-applied.

---

## 8. Updating a Deployment via manifest: a controlled example

### 8.1. Changing replica count via file

In `web-demo.yaml`, edit:

```diff
 spec:
-  replicas: 2
+  replicas: 3
```

This is an **illustrative diff**, not a full YAML manifest. Steps:

```bash
kubectl diff -f web-demo.yaml
kubectl apply -f web-demo.yaml
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest get pods -o wide
```

The controller attempts to create three Pods. If CPU/memory or quota is insufficient, Pods may become `Pending`. Check requests, node capacity, scheduling, and autoscalers if present; do not keep increasing replicas while Pods cannot even be scheduled.

### 8.2. Changing image via file

Edit `spec.template.spec.containers[].image` in the manifest:

```diff
-          image: nginx:stable-alpine
+          image: nginx:1.29-alpine
```

This version-change example requires **verifying the tag actually exists** and is tested in your registry. On apply, the Deployment controller creates a new revision because the Pod template changed:

```bash
kubectl diff -f web-demo.yaml
kubectl apply -f web-demo.yaml
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest rollout history deployment/web
```

Old and new versions may run concurrently during a rolling update. Production applications must handle readiness properly, graceful shutdown, API/schema compatibility, live request handling during version transitions, and post-release functional verification.

### 8.3. Warning on immutable fields

Not every field in a manifest can be updated in place. For example, `Deployment.spec.selector` is typically **immutable** after creation. Changing a selector arbitrarily causes the API server to reject the update as invalid/immutable.

Approach:

1. Read the API message to identify the offending field.
2. Check whether a new resource with the new selector is required.
3. Plan traffic shifting, Service labels, ownership, and cleanup of the old resource per process.
4. Verify stateful/data dependencies if the change involves volumes or identity.

Avoid automatically deleting and recreating production resources just to work around immutable-field errors.

---

## 9. When are imperative commands useful?

### 9.1. Quick testing in an isolated namespace

When exploring Pod mechanics without writing verbose YAML:

```bash
kubectl -n demo-manifest run hello \
  --image=nginx:stable-alpine --restart=Never

kubectl -n demo-manifest get pod hello -o wide
kubectl -n demo-manifest describe pod hello

kubectl -n demo-manifest delete pod hello
```

`kubectl run` creates an experimental Pod per command flags. If that Pod fails or is deleted, **no Deployment/ReplicaSet exists to recreate it** unless you create a controller to manage it. For application lifecycles, use a Deployment or appropriate controller.

### 9.2. Quickly creating a Deployment then moving to a managed manifest

```bash
kubectl -n demo-manifest create deployment quick-web \
  --image=nginx:stable-alpine
```

This is handy for demos, yet once a workload becomes long-lived, declare its configuration in a reviewed source manifest.

You can inspect the live object:

```bash
kubectl -n demo-manifest get deployment quick-web -o yaml
```

**Do not copy this raw output straight into a source manifest** without stripping cluster-generated metadata (`uid`, `resourceVersion`, `managedFields`, `status`, etc.) and reviewing defaulted fields. Check field ownership and rollout management before switching to `apply`.

Delete the test object after finishing the exercise:

```bash
kubectl -n demo-manifest delete deployment quick-web
```

### 9.3. Controlled emergency mitigation

Suppose an API is overloaded and the operations team decides to temporarily increase replicas:

```bash
kubectl -n demo-manifest scale deployment/web --replicas=4
```

Increasing replicas may relieve load **if** nodes have capacity and backends handle it; it may not help if the bottleneck is in a database or queue. Afterward:

1. Observe whether new Pods schedule and become `Ready`.
2. Check latency/error rates and capacity.
3. Log the action and impact in the incident record.
4. Update the manifest/Git or autoscaler settings per final decision.
5. Verify whether GitOps/HPA reacts competitively.

The key point is that **imperative commands still have a place**, provided they are coordinated with desired-state management and operational evidence.

### 9.4. Recognizing and managing configuration drift

Example:

```text
Manifest in Git:
  Deployment/web spec.replicas = 2

Live cluster after kubectl scale:
  Deployment/web spec.replicas = 4
```

This is **drift between source and cluster**. Do not assume it always vanishes on its own; what happens when a sync tool runs again depends on apply strategy, field manager, and GitOps policy.

To manage it:

- Define which configuration source owns each field.
- Check `kubectl diff -f`, `kubectl get -o yaml`, and change history.
- For HPA-managed workloads, prevent release tools from continually forcing conflicting `spec.replicas`.
- With GitOps, update via pull request and sync desired state through the established process.
- During incidents, document any imperative changes and bring retained changes back into versioned source.

---

## 10. Managing multiple manifests with directories and Kustomize

When a system outgrows one file, you normally split objects across files:

```text
k8s/
  base/
    deployment.yaml
    service.yaml
    kustomization.yaml
  overlays/
    dev/
      kustomization.yaml
    prod/
      kustomization.yaml
```

This is an **illustrative directory layout**, not files created by this lesson.

### 10.1. Applying a directory

```bash
kubectl apply -f ./k8s/base/
```

This reads supported manifest files inside the directory per `kubectl` behavior. To descend into subdirectories, `-R`/`--recursive` may be used depending on tool version and layout:

```bash
kubectl apply -R -f ./k8s/
```

Be careful: recursive apply can send both **dev and prod** configs into the same cluster if directories are not structured for it. Never do this when overlays are meant to be selected per environment.

### 10.2. Kustomize: generating manifests from base and overlays

Kustomize adjusts parameters without duplicating entire YAML files. Example `k8s/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

Overlay `k8s/overlays/dev/kustomization.yaml` might look like:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
namespace: demo-manifest
replicas:
  - name: web
    count: 1
```

This is a **Kustomize component example**, assuming `deployment.yaml` and `service.yaml` in `base` are valid and named `web`.

Preview rendered configuration:

```bash
kubectl kustomize ./k8s/overlays/dev
```

Apply rendered output:

```bash
kubectl apply -k ./k8s/overlays/dev
```

Kustomize does not change how Kubernetes controllers work: it **renders** the final manifests, and `kubectl` submits objects to the API. Review rendered output in pipelines to know what will actually be applied.

### 10.3. Helm, GitOps, and boundaries of responsibility

Helm uses templates/charts to generate and manage releases; GitOps controllers such as Argo CD or Flux (if installed) continuously reconcile cluster resources against a config source. Regardless of the tool, the core questions remain the same:

- Where is the source of desired state?
- Who is allowed to modify that source?
- Who owns each field on the live object?
- How do we diff, deploy, verify, and roll back?
- When manual changes happen, will the sync tool alert, preserve, or revert them?

Do not confuse *declarative manifests* with having GitOps: manual `kubectl apply` is declarative, yet **it does not create a continuous sync loop from Git**. Kubernetes controllers reconcile Pods to match Deployment `spec`; a GitOps controller reconciles manifests from Git only if your organization deploys one.

---

## 11. Safe operations: context, permissions, data, and idempotency

### 11.1. Always verify context and namespace

A syntactically valid command run against the wrong context can impact production. Minimum checklist:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl -n demo-manifest get deployments
```

Use `--context` to target a context explicitly on commands when needed. Only change the default context deliberately, especially on machines with multiple kubeconfigs.

Also inspect namespaces inside manifests for namespaced resources. Never blur `dev`, `staging`, and `prod` in automation.

### 11.2. Kubernetes API permissions vs. application permissions

To create a Deployment, the caller needs matching API permissions, typically `create` on `deployments` in group `apps` in the target namespace; apply updates require verbs like `patch`. Creating a Namespace requires permissions on the **cluster-scoped** `namespaces` resource.

```bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n demo-manifest
kubectl auth can-i patch deployments -n demo-manifest
kubectl auth can-i create services -n demo-manifest
```

Kubernetes RBAC does not govern whether end users can call your application's business endpoints; the app must enforce its own authentication/authorization.

### 11.3. Admission, ResourceQuota, and LimitRange

Even when RBAC permits an action, the API server can reject a manifest due to:

- Invalid YAML schema/fields.
- Admission policies requiring labels, resource requests, approved image registries, security contexts, etc.
- `ResourceQuota` capping Pod count, CPU, memory, or other resources.
- `LimitRange` enforcing default or min/max request/limit bounds.
- Immutable fields or update conflicts.

Read API server messages before randomly altering configs. Passing `--validate=false` grants no permissions and does not bypass server-side admission.

### 11.4. Never place secrets in public manifests

A Secret manifest may hold Base64 strings in `data`, yet **Base64 is encoding, not encryption**. Pushing Secrets into public repositories or CI logs still leaks sensitive data. Use your organization's secret management solution, least privilege, audit/rotation controls, and cluster-layer encryption at rest when needed.

`kubectl diff` and YAML export commands can also expose sensitive info. Share output only after inspecting its contents.

### 11.5. Limits of apply idempotency

At the API level, re-applying the same manifest aims to converge to that configuration. However:

- Admission webhooks can inject defaults or mutate objects.
- Other controllers can update their own fields.
- API surfaces and schemas evolve across versions.
- Pods can be replaced due to node failures, liveness failures, or rollouts.
- Business data, database migrations, and job side effects are not guaranteed idempotent just because you used `apply`.

Idempotency of **Kubernetes config updates** and idempotency of **business processing** are separate concerns.

---

## 12. Troubleshooting: error messages pinpoint the failing stage

| Symptom | Common causes | Approach |
| --- | --- | --- |
| `error validating data` or schema error | Misnamed/mistyped field, indentation, `apiVersion` | `kubectl explain`, schema, `--dry-run=server` where applicable |
| `no matches for kind ... in version ...` | API group/version not served or CRD not installed | `kubectl api-versions`, `api-resources`, verify CRD |
| `Forbidden` | RBAC denies verb/resource/namespace or policy blocks it | `kubectl auth can-i`, read full message |
| `AlreadyExists` on `create -f` | Object already exists | Inspect existing object; use `apply` if updating is intended |
| `Conflict` on update | ResourceVersion or ownership conflict | Re-read object, evaluate managers, resolve intentionally |
| `field is immutable` | Modifying a field that cannot be edited in place | Plan new resource/migration |
| `configured` yet Deployment not Ready | Scheduling/image/probe/volume/app issue | `rollout status`, `describe`, Events, logs |
| `unchanged` yet app returns errors | Manifest unchanged; runtime/dependency failure | Check Pods, Services, readiness, application logs |
| Scaled up yet fewer Pods exist | Insufficient nodes/quota, scheduler constraints, failing Pods | Compare desired vs. ready, inspect Pod Events |
| Live edit disappears after seconds | GitOps or another controller reconciling from source | Identify owner, update source and sync policy |
| More replicas did not improve latency | Bottleneck in database, queue, CPU throttling, networking | Check metrics and application dependencies |
| `kubectl diff` errors | Permissions, missing namespace, schema, or API issue | Distinguish diff exit code from API failure |
| Service exists yet unreachable | Selector/endpoint/port, readiness, dataplane | `get endpointslices`, `describe svc`, test requests |

### 12.1. A quick isolation command sequence

```bash
kubectl -n demo-manifest get deployment,replicaset,pod,service -o wide
kubectl -n demo-manifest describe deployment web
kubectl -n demo-manifest get events --sort-by=.lastTimestamp
kubectl -n demo-manifest get endpointslices \
  -l kubernetes.io/service-name=web

# Fetch actual Pod names before inspecting:
kubectl -n demo-manifest get pods -l app=web

# Replace POD_NAME with a concrete name:
kubectl -n demo-manifest describe pod POD_NAME
kubectl -n demo-manifest logs POD_NAME -c nginx --tail=100
```

If a container restarted and previous logs exist:

```bash
kubectl -n demo-manifest logs POD_NAME -c nginx \
  --previous --tail=100
```

`--previous` only works when a prior container instance exists. Events can also expire; combine with app logs, kubelet/runtime info, and metrics where available.

### 12.2. Example: apply succeeds while a Pod is `Pending`

Symptom:

```text
deployment.apps/web configured
NAME                      READY   STATUS
web-aaaaaaaaaa-11111      1/1     Running
web-aaaaaaaaaa-22222      0/1     Pending
```

Analysis:

1. The API accepted the manifest and the Deployment controller created Pod objects.
2. Read `kubectl describe pod` to see whether the Pod lacks a node or has a node and is waiting on volume/image.
3. If Events report `FailedScheduling`/`Insufficient memory`, the issue is requests, capacity, quota, or scheduling constraints—not an invalid `kind: Deployment` YAML.
4. If the Pod has a node and shows `ImagePullBackOff`, check image/registry/credentials.
5. If container is `Running` yet `0/1 Ready`, check readiness probe and the application.

**Technical takeaway:** Success at the Kubernetes API layer is distinct from success at the runtime and application layers.

### 12.3. Example: `apply` does not change a field as expected

Possibilities to check:

- The edited file is not the one just applied; an overlay/Kustomize altered rendered output.
- You are targeting the wrong context or namespace.
- The field has defaulting/admission mutation or is immutable.
- Another controller/HPA or field manager updated the field.
- Client-side vs. server-side apply differs in field ownership or computed patch.
- GitOps quickly synced back to the source config.

How to check:

```bash
kubectl config current-context
kubectl diff -f web-demo.yaml
kubectl -n demo-manifest get deployment web -o yaml
kubectl -n demo-manifest describe deployment web
```

To inspect field ownership, `metadata.managedFields` on the object gives clues; interpret it alongside apply behavior and controllers. Do not force ownership before identifying who owns the field.

---

## 13. Exercise comparing declarative and imperative approaches

Perform inside the `demo-manifest` namespace created in section 3. Run through three rounds to observe the differences firsthand.

### Round A — Declarative creation

1. Use `web-demo.yaml` with `replicas: 2`.
2. Run `kubectl apply -f web-demo.yaml`.
3. Check `kubectl -n demo-manifest get deployment web -o jsonpath='{.spec.replicas}{"\n"}'`.
4. Confirm Pods are `Ready` and the Service has endpoints.

**Question:** If you run `apply` again with the identical file, what is the expected behavior?  
**Hint:** With no configuration changes needed, output is normally `unchanged`. Pods may still change due to operational conditions, so inspect live state.

### Round B — Imperative operation

Run:

```bash
kubectl -n demo-manifest scale deployment/web --replicas=3
kubectl -n demo-manifest get deployment web -o wide
```

Then **without editing** `web-demo.yaml`, compare:

- Live `.spec.replicas` on the cluster.
- `spec.replicas` in the manifest.
- Output of `kubectl diff -f web-demo.yaml`.

**Question:** Why is a single authoritative configuration source needed when multiple people manage a cluster?  
**Hint:** Without one, Git and the cluster diverge; it becomes unclear who owns a value and when changes were made.

### Round C — Returning the decision to the declarative source

Decide whether the final desired state should be three or two replicas. Edit the manifest accordingly, check diff, and sync per your workflow:

```bash
kubectl diff -f web-demo.yaml
kubectl apply -f web-demo.yaml
kubectl -n demo-manifest rollout status deployment/web
kubectl -n demo-manifest get pods -o wide
```

**Question:** If `apply` does not bring live state to your desired value, what should you investigate?  
**Hint:** Apply mode, last-applied annotation, `managedFields`, ownership conflicts, HPA/GitOps, namespace/context, and immutable fields.

### Extension — Comparing `create -f` with `apply -f`

On a **nonexistent** demo object (use another name so it does not collide with `web`), test:

```bash
kubectl -n demo-manifest create configmap temporary-info \
  --from-literal=mode=lab

kubectl -n demo-manifest get configmap temporary-info -o yaml
```

Repeating `kubectl create configmap temporary-info ...` hits a duplicate-name error. That is imperative creation behavior; manifest `apply` handles updates differently. Never put real Secrets or tokens in `--from-literal`.

Clean up the example ConfigMap alone:

```bash
kubectl -n demo-manifest delete configmap temporary-info
```

---

## 14. Team collaboration and GitOps principles

### 14.1. Storing and reviewing manifests in a repository

A release change should include:

- Clear source files and target environment.
- Commit/PR describing image, replica, resource limit, or Service updates.
- Schema, policy, diff, and dependency impact checks.
- Responsible reviewer and rollback plan.
- Post-deployment rollout and SLI/SLO monitoring.

If manifests are generated from Helm/Kustomize templates, **the rendered output** is what the API server receives. Do not review only template values while ignoring the rendered YAML.

### 14.2. Respecting boundaries with HPA

HPA adjusts workload replicas based on configured metrics. When a Deployment is managed by HPA, clearly design **who owns `replicas`**.

For example, if HPA manages `web`, a release tool repeatedly writing `spec.replicas: 2` can cause contention or unintended replica oscillation. Mitigation depends on the tool: omit `replicas` from HPA-controlled manifests, configure ignore-differences policies, or use proper field management; test on your actual cluster/GitOps setup.

### 14.3. Never patch Pods owned by a Deployment to release changes

Pods are created from the Deployment's Pod template via a ReplicaSet. Editing a live Pod directly can cause the controller to replace it per its managed template. Update at the right level:

```text
Git/manifest Deployment
   ↓
Deployment.spec.template
   ↓
New ReplicaSet / rollout
   ↓
New Pods with matching configuration
```

For StatefulSets, DaemonSets, Jobs, and CronJobs, use the appropriate controller/workload; never rely on ad-hoc `kubectl run` commands as production self-healing.

### 14.4. Rollback requires shared understanding of the config source

If a new release fails:

1. Use logs, metrics, and rollout progress to confirm the cause.
2. Choose a compatible image/config rollback path; account for database migrations and side effects.
3. If using GitOps, revert or update the source repo and let the controller sync per policy.
4. If using `kubectl rollout undo` as an emergency action, sync the manifest/Git afterward so the faulty version is not re-applied.
5. Test business behavior and monitor after rollback; never treat `rollout status` as complete verification.

---

## 15. Safety when cleaning up practice resources

Once finished and **after confirming context, namespace, and data**:

```bash
kubectl config current-context
kubectl -n demo-manifest get all
kubectl -n demo-manifest get persistentvolumeclaims
```

If namespace `demo-manifest` was used solely for this lesson and holds no shared resources or data to keep:

```bash
kubectl delete namespace demo-manifest
```

Deleting a Namespace deletes all namespaced resources inside it via Kubernetes garbage collection, **including types not listed by `kubectl get all`**. PVCs/PVs can trigger data actions per reclaim policy. Never run this on shared, staging, or production namespaces.

To remove specific resources while keeping the namespace, target them explicitly:

```bash
kubectl -n demo-manifest delete deployment web
kubectl -n demo-manifest delete service web
```

These commands are also imperative changes; if manifests/GitOps still declare those two resources, sync loops may recreate them. Always keep the **desired-state source** aligned with approved deletions.

---

## 16. Common misconceptions

**"Having a YAML file means the operation is declarative."**  
Not necessarily. `create -f` uses YAML for a one-time creation; `apply -f` uses YAML to express configuration converged across applies. Declarativeness is about **how state is managed**, not just the file format.

**"`kubectl apply` succeeded means the app is running."**  
No. The API accepted the change; controllers, scheduler, kubelet, CNI, volumes, and the application still have work to do. Check `rollout status`, `get pods`, readiness, Events, and live requests.

**"Re-running apply deletes any resource removed from the file."**  
Not by default. Deleting removed resources requires explicit actions or configured pruning, with special care for volumes and shared resources.

**"Live edits via `scale` or `edit` also update the Git file."**  
No. Those commands modify objects on the cluster. To persist changes in a GitOps workflow, update the source via your organization's process.

**"Client-side dry-run guarantees RBAC/admission and runtime."**  
No. Client dry-run checks mainly on the client; server dry-run checks server layers too, yet still runs no real Pods. Test after rollout.

**"Scaling more replicas always makes the system faster."**  
Not if nodes lack capacity or bottlenecks exist in databases, networks, queues, or disks. HPA/node autoscaling and sizing must align with application limits.

**"When `kubectl diff` shows no changes, everything is healthy."**  
Diff only compares configuration per apply semantics; runtime can still fail and business conditions are not checked by diff.

**"`kubectl replace --force` is a stronger apply."**  
No. Force replace can delete and recreate objects, changing identity and causing downtime. Use proper API update/apply and plan migrations for immutable fields.

**"Server-side apply with a field manager bypasses RBAC."**  
No. SSA still passes through the API server and requires authentication, authorization, and admission. Field ownership and RBAC solve two different problems.

---

## 17. Self-check questions

**Question 1.** How do `kubectl create -f web-demo.yaml` and `kubectl apply -f web-demo.yaml` differ when the Deployment already exists?

**Guidance:** `create` is typically rejected with `AlreadyExists`; `apply` computes changes against the declaration and can update the existing resource.

**Question 2.** The manifest specifies `replicas: 2`, yet the cluster has three replicas from `kubectl scale`. What is this problem?

**Guidance:** Divergence between source config and live state (drift). Identify field owner, HPA/GitOps, apply mode, and the final desired value.

**Question 3.** Why does a successful `apply` not guarantee Pods receive traffic via the Service?

**Guidance:** Pods must be scheduled, containers running, probes `Ready`, Service selector and endpoints matching, dataplane/network working, and the app listening on the right port.

**Question 4.** When should you use `--dry-run=client` vs. `--dry-run=server`?

**Guidance:** Client suits quick offline checks without persisting; server checks API/admission/validation against a real cluster without running workloads, and may require an existing namespace and server permissions.

**Question 5.** When using HPA, why should two systems not continually write `.spec.replicas` without coordination?

**Guidance:** HPA updates target replicas based on metrics; another tool forcing a value creates conflicts or unintended scaling oscillation. Establish clear field ownership.

**Question 6.** Does `kubectl apply -f` delete the Deployment if you remove the Deployment block from the file?

**Guidance:** Not by default. A controlled delete or pruning workflow that checks dependent resources is required.

**Question 7.** Changing `Deployment.spec.selector` causes an immutable error. What should you do?

**Guidance:** Identify the immutable field, design a new resource/migration if needed; avoid hastily deleting production resources and verify Service selectors/traffic.

**Question 8.** Why should `kubectl get deployment -o yaml` not be copied verbatim as a source manifest?

**Guidance:** Output includes cluster-generated metadata/status, defaulted fields, and `managedFields`; clean it down to desired spec and proper field management.

**Question 9.** Can `kubectl diff` replace smoke tests and SLO checks?

**Guidance:** No; diff only shows expected configuration differences. You must verify runtime state, request paths, and business metrics.

**Question 10.** When a rollout fails, why is `kubectl rollout undo` not a complete rollback?

**Guidance:** It only reverts Deployment revisions; ConfigMaps, Secrets, Services, database schemas, data, and Git source may still reflect another version.

---

## 18. Cheat sheet and recommended workflow

| Goal | Right action | Verification |
| --- | --- | --- |
| Check target cluster | `kubectl config current-context` | Correct cluster/user/namespace |
| Declare application | Write Deployment/Service YAML | API schema, labels/selectors, image/port |
| Pre-check | `apply --dry-run=client`, `--dry-run=server` when appropriate | No obvious schema/policy errors |
| Review changes | `kubectl diff -f ...` or review rendered manifest | Changed fields match intent |
| Create/update declaratively | `kubectl apply -f ...` | API output and object state |
| Wait for rollout | `kubectl rollout status deployment/...` | Pod template rolled out per Deployment conditions |
| Verify application | `get`, `describe`, `logs`, Events, request test | `Ready`, endpoints, healthy SLI/SLO |
| Quick demo | `kubectl run`, `create deployment` | Use dedicated name/namespace, clean up afterward |
| Direct runtime adjustment | `scale`, `set image`, `patch`, `edit` | Confirm outcome and sync source |
| Check drift | Diff, live object, GitOps status, field ownership | Config source and cluster match |
| Recover/delete | Revert source/rollout per plan; controlled `delete` | Service and data continue meeting requirements |

**Key takeaway:** `kubectl` submits requests to the Kubernetes API. With **manifests + apply**, you manage desired state through reviewable, reusable configuration. With **imperative commands**, you act quickly on the cluster while tracking and resolving drift against any official config source. Both pass through RBAC/admission and must be verified against live workload state. For safe operations, maintain the cycle: **verify context → edit manifest → validate and diff → apply → observe rollout → test service → record result**.

### References

- [Kubernetes Objects](https://kubernetes.io/docs/concepts/overview/working-with-objects/) — API objects and desired state.
- [Declarative Management of Kubernetes Objects Using Configuration Files](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/) — Managing objects with `apply`.
- [Imperative Management of Kubernetes Objects Using Configuration Files](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/imperative-config/) — `create`, `replace`, `delete` with files.
- [Imperative Management of Kubernetes Objects Using Commands](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/imperative-command/) — Imperative CLI commands.
- [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/) — Field management, conflicts, and migration.
- [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) — `apply` syntax and options.
- [kubectl diff](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/) — Comparing changes before apply.
- [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rollout, rollout status, and revisions.
- [Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/) — Organizing bases and overlays.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — API permissions.
