# Manifest Structure with `apiVersion`, `kind`, `metadata`, `spec`, and `status`

> **Chapter: API and Objects.** In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners explore how Kubernetes orchestrates Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling; then deploy, update, monitor, and troubleshoot workloads based on **desired state** and safe operational principles. This lesson lays the foundation for reading, writing, and inspecting Kubernetes objects through the API.

## Learning Objectives

After this lesson, you will be able to:

1. Identify the YAML manifest structure and the meaning of `apiVersion`, `kind`, `metadata`, `spec`, and `status`.
2. Choose the right **API group/version** and **kind**, and understand the difference between namespaced resources and cluster-scoped resources.
3. Explain how `metadata.labels`, `metadata.annotations`, and `spec.selector` link objects together; distinguish **desired state** from **observed state**.
4. Read Deployment and Service examples, recognizing user-declared fields and fields managed by the API server/controller.
5. Use `kubectl` to inspect schemas, validate manifests, preview planned changes, and observe status after applying.

## 1. What Are a Manifest and a Kubernetes API Object?

Kubernetes manages the system through **API objects**. Each object represents a resource such as a Pod, Deployment, Service, or ConfigMap. A **manifest** is a declarative file describing the object you want to create or update, most commonly in YAML format (the Kubernetes API also works with JSON).

A manifest typically describes the **desired state**. Once the request is accepted, the API server stores the object; controllers, the scheduler, kubelet, and related components observe it and perform changes to bring the system closer to that state. Kubernetes does not simply execute YAML lines sequentially like a script.

General skeleton example:

```yaml
apiVersion: <group/version-or-v1>
kind: <ObjectKind>
metadata:
  name: <object-name>
  namespace: <namespace-if-applicable>
  labels:
    app: <app-label>
spec:
  # Desired configuration, if the resource type has a spec field
  ...
```

Values inside `<...>` are only **placeholders**, not YAML meant for deployment. The skeleton above cannot be applied verbatim: the structure under `spec` depends on each `kind`; some resources, such as ConfigMap, store content in `data` instead of `spec`.

| Top-level Field | Purpose | Who Typically Provides/Manages It? |
|---|---|---|
| `apiVersion` | Specifies the API version and API group containing the resource type. | The manifest author selects according to the API supported by the cluster. |
| `kind` | Identifies the **object type** to create, e.g., `Deployment`, `Service`. | The manifest author. |
| `metadata` | Identity, namespace, labels, annotations, and some system metadata. | The author declares `name`, `namespace`, `labels`, `annotations`; the API server/controller supplies additional lifecycle-management fields. |
| `spec` | Describes the **desired** configuration of the resource, with a structure specific to `kind`. | Users, deployment tools, or controllers owning the relevant configuration fields. Not every type has `spec`. |
| `status` | Reflects **observed** information, typically updated by controllers and operational components. | Kubernetes updates it according to execution progress; typically not declared in application manifests. Not every type has `status`. |

Not every manifest contains all five fields. `apiVersion`, `kind`, and `metadata` are the familiar identifying parts of a Kubernetes object; whether `spec` and `status` exist and what they contain depend on the **resource schema**.

## 2. `apiVersion`: Choosing the Right API Group and Version

`apiVersion` tells the API server which schema to use when interpreting the object. There are two common forms:

- **Core API group:** written directly as `v1`, e.g., Pod, Service, ConfigMap, Secret.
- **Named API groups:** written as `group-name/version`, e.g., `apps/v1` for Deployment or `batch/v1` for Job.

| `apiVersion` | Illustrative `kind` | Role |
|---|---|---|
| `v1` | `Pod`, `Service`, `ConfigMap` | Resources belonging to the core API group. |
| `apps/v1` | `Deployment`, `StatefulSet`, `DaemonSet` | Controllers managing workloads. |
| `batch/v1` | `Job`, `CronJob` | Finite-execution or scheduled tasks. |
| `networking.k8s.io/v1` | `Ingress`, `NetworkPolicy` | Networking-related resources. |
| `rbac.authorization.k8s.io/v1` | `Role`, `RoleBinding` | API access authorization. |
| `autoscaling/v2` | `HorizontalPodAutoscaler` | Automatically adjusts replica counts based on metrics. |

`apiVersion` is **not** the cluster version, application version, or container image tag. For example, a Deployment can use `apiVersion: apps/v1` while the container uses `image: nginx:1.27`; these two pieces of information are independent. An API version that was once supported may stop being served in newer Kubernetes versions; do not copy old manifests without checking the actual API.

When working with a cluster, you can query what it serves:

```bash
kubectl api-versions
kubectl api-resources
kubectl api-resources --api-group=apps
kubectl explain deployment --api-version=apps/v1
```

Some tools use the acronym **GVK** (Group, Version, Kind) to refer to the triplet identifying an object's schema. For `apiVersion: v1`, the group is the empty string (core group). **Kind** is the type name like `Deployment`, while the **resource name** used in the API/`kubectl` is typically plural like `deployments`.

## 3. `kind`: Which Object Will Be Managed?

`kind` answers the question "What object is Kubernetes reading?". Some common types:

| `kind` | Used When |
|---|---|
| `Pod` | Describing the execution unit of one or more containers sharing Pod networking and storage. |
| `Deployment` | Managing multiple Pod replicas, updates, and rollbacks through ReplicaSets. |
| `Service` | Providing a stable access name/address to route traffic to selected endpoints. |
| `ConfigMap` | Storing non-confidential configuration data in key-value form. |
| `Secret` | Storing sensitive data via the API (needs to be combined with RBAC, encryption policies, and appropriate access governance). |
| `PersistentVolumeClaim` | Requesting storage capacity by supported class and attributes. |

The `kind` name is case-sensitive according to the schema: write `kind: Deployment`, not `kind: deployments`. The same or similar name can carry a different meaning under a different `apiVersion`; a **CustomResourceDefinition (CRD)** can also add platform-defined `kind`s. Therefore, do not guess the `spec` structure solely from the name.

## 4. `metadata`: Identity and Accompanying Information

```yaml
metadata:
  name: web-demo
  namespace: demo
  labels:
    app.kubernetes.io/name: web-demo
    app.kubernetes.io/component: frontend
    environment: lab
  annotations:
    example.com/owner-team: platform
```

### 4.1 `name`, `namespace`, and Resource Scope

- `metadata.name` is the name of the object within its corresponding scope. For most namespaced resources, an object is distinguished by **resource type + namespace + name**; at the API level, the group also contributes to identifying the resource type. Names must typically follow the DNS rules enforced by each type.
- `metadata.namespace` specifies the namespace containing the object **if it is a namespaced resource**. The same Deployment name can appear in two different namespaces.
- Some resources are **cluster-scoped**, such as `Node`, `Namespace`, `PersistentVolume`, `ClusterRole`; they **do not belong** to a namespace and do not declare `metadata.namespace`.
- If a namespaced resource does not specify a namespace, `kubectl` operations typically use the namespace in the current context or `default` depending on the context; explicitly specify the namespace when deployments require repeatability.

`metadata.generateName` allows the API server to generate a name when creating an object via an appropriate operation, but it is not a direct replacement for `name` in standard declarative `kubectl apply` workflows. Do not use `generateName` if the problem requires stably managing an object by name.

### 4.2 How Do `labels` and `annotations` Differ?

| `metadata.labels` | `metadata.annotations` |
|---|---|
| Short key/value pairs used to **group, filter, and select** objects. | Supplemental metadata for users, tools, and controllers, such as notes or integration info. |
| Can be queried via `-l` and used in `labelSelector`. | Not used as standard label selectors. |
| Example: `app: web-demo`, `environment: lab`. | Example: `example.com/owner-team: platform`, build descriptions, or related documentation. |

In YAML, label and annotation values must match the string schema; if a value looks like a number or boolean, enclose it in quotes when needed to ensure it is interpreted as a string. Do not put passwords, tokens, or secret keys in labels/annotations because metadata can be exposed broadly through the API and observability systems.

### 4.3 System-Generated Metadata

When running `kubectl get ... -o yaml`, you may see fields **that were not in the written manifest**:

| Field | General Meaning |
|---|---|
| `metadata.uid` | Unique identifier of the object's **existence instance**; deleting and recreating with the same name produces a different UID. |
| `metadata.resourceVersion` | Internal version used for sync/watch and concurrent update control; not a version number for users to increment manually. |
| `metadata.generation` | Generation representing desired configuration changes according to the resource type's rules; especially useful when compared with `status.observedGeneration` if present. |
| `metadata.creationTimestamp` | Timestamp when the object was created. |
| `metadata.managedFields` | Tracks field management/ownership by field managers in the corresponding API mechanism. |
| `metadata.ownerReferences` | Ownership relationship helping the garbage collector handle dependent resources according to Kubernetes rules. |
| `metadata.finalizers` | Prevents object deletion from completing until related cleanup workflows are finished. |

You should not copy the entire `kubectl get -o yaml` output into a Git manifest: server-managed fields such as `uid`, `resourceVersion`, `managedFields`, `creationTimestamp`, and `status` are generally not desired configuration to be reused.

## 5. `spec`: Describing Desired State

The contents of `spec` form the **configuration contract** specific to each `kind`:

- For **Deployment**, `spec.replicas` defines the desired replica count, `spec.selector` selects Pods managed by the Deployment, and `spec.template` is the Pod template created by the controller. Inside `spec.template.spec` are fields such as `containers`, `volumes`, `serviceAccountName`, and scheduling constraints.
- For **Pod**, `spec.containers` describes the containers running in the Pod; there is no nested `template` structure like Deployment.
- For **Service**, `spec.selector` selects Pods with matching labels, `spec.ports` describes the Service port and target, and `spec.type` chooses how to expose the Service.
- For **PersistentVolumeClaim**, `spec.resources.requests.storage`, `spec.accessModes`, and `spec.storageClassName` relate to storage requirements.

Not every field in `spec` can be freely modified after creation: some are **immutable** or restricted on update, such as `spec.selector` of an `apps/v1` Deployment. If changing an application's identifying labels, evaluate the selector as well before making the change.

**Be careful with field placement:** `Deployment`'s `spec.replicas` differs from `spec.template.spec.containers`; placing `containers` directly under `Deployment.spec` makes the manifest invalid against the schema. Validly indented YAML can still be invalid for the Kubernetes API.

## 6. `status`: The State Observed by the System

`status` reflects **how far Kubernetes has progressed** compared to `spec`; it is updated through reconciliation loops and does not necessarily change immediately after `kubectl apply` succeeds.

| Desired Manifest (`spec`) | Observed State (`status`) |
|---|---|
| `Deployment.spec.replicas: 3` | The Deployment may report `status.readyReplicas: 2` while the third Pod is not yet ready. |
| Pod template `spec.template.spec.containers` specifies a new image. | The controller updates ReplicaSets/Pods gradually; `status.conditions` describes progress and errors. |
| Pod has valid containers and runtime configuration. | `Pod.status.phase`, `Pod.status.conditions`, and `containerStatuses` provide observed operational information. |
| PVC requests storage capacity. | The PVC may be `Pending` or `Bound`, depending on volume provisioning and binding status. |

Many resources have a **status subresource** (`/status`) so authorized components can update status independently of desired configuration. Therefore, **do not add `status` to an application manifest expecting `kubectl apply` to force Kubernetes to treat the object as Ready**. `status` data is meaningful only when you understand its update source and observation time.

Some controllers use `status.observedGeneration` to record the configuration generation they have observed/processed. If `metadata.generation` is greater than `status.observedGeneration`, the controller may not yet have caught up to the new change; however, **equal generations do not guarantee the workload is ready** — you still need to inspect `conditions`, `readyReplicas`, and actual application health. Not every kind has an `observedGeneration` field.

### Reconciliation Flow from `spec` to `status`

```mermaid
flowchart LR
    A["YAML Manifest\napiVersion + kind + metadata + spec"] --> B["kubectl / API request"]
    B --> C["API server\nAuthn/Authz + admission + validation"]
    C --> D["Store object in etcd"]
    D --> E["Controller / scheduler / kubelet"]
    E --> F["Workload and actual state"]
    F --> G["Update status via API"]
    G --> D
    D -.->|watch and continue reconciling| E
```

The API server may apply **defaulting** and admission policies when receiving an object, so reading it back may include additional default values. Controllers continuously watch for differences between desired and actual state; this is the central mechanism of Kubernetes, and it also explains why right after `apply`, Pods or Services are not guaranteed to be ready to serve.

## 7. Complete Example: One Deployment and One Service

Assume the `demo` namespace **already exists** and you want a web application running two Pods, accessed internally via a Service named `web-demo`. The following manifest is a `web-demo.yaml` file containing **two YAML documents**, separated by `---`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: demo
  labels:
    app: web-demo
    environment: lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
  namespace: demo
  labels:
    app: web-demo
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Key points to read accurately:

1. Deployment uses `apps/v1`, Service uses `v1`: **each YAML document is an API object** with its own GVK; two objects are allowed to share the name `web-demo` in the same namespace because they are different resource types.
2. `Deployment.spec.replicas: 2` is the desired number of Pods; the Deployment controller manages ReplicaSets and Pods to converge toward that count.
3. `Deployment.spec.selector.matchLabels.app` must match the `spec.template.metadata.labels.app` label; otherwise, the Deployment cannot properly manage its Pods. Labels in **Deployment.metadata.labels** apply only to the Deployment itself and do not automatically propagate to Pods.
4. `Service.spec.selector.app` selects **Pods** carrying `app: web-demo`; it does not directly use the Deployment's `metadata.labels` as a selector.
5. `containerPort: 80` is container port metadata; `Service.spec.ports[].port: 80` is the Service port; `targetPort: http` points to the **port named `http`** in the Pod. `ClusterIP` provides an internal access endpoint within the cluster.
6. `readinessProbe` reports whether the Pod is ready to receive traffic. Unready Pods are typically excluded from the Service's ready endpoint set under normal configurations.
7. Neither document contains `status`: Kubernetes will automatically update the observed state after the API accepts the request.

In real environments, pin images by digest, properly define resources, container security, rollout policies, and Storage/Network choices according to requirements; the example above prioritizes accurately illustrating **field locations**.

### Illustrating Returned Status Information

Suppose the Deployment is running steadily; part of the output of `kubectl get deployment web-demo -n demo -o yaml` **might** look like the following (numbers and fields vary by time/cluster):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: demo
  generation: 1
spec:
  replicas: 2
  # ... selector, template, and other fields ...
status:
  observedGeneration: 1
  replicas: 2
  readyReplicas: 2
  availableReplicas: 2
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
```

This is an **illustrative excerpt**, not a manifest to apply. If a rollout is not yet complete, `status.readyReplicas` may be less than `spec.replicas`, `observedGeneration` may lag behind `metadata.generation`, and `conditions` will show relevant indicators. For Services, `status` may contain very little information when using `ClusterIP`, whereas a `LoadBalancer` type may get `status.loadBalancer` updated after an address is provisioned.

## 8. Reading Schemas and Validating Before Deployment

The operations below are clearly separated between **inspection** and **cluster modification**. Always verify the active context before applying manifests; the example requires the `demo` namespace to exist and that you have appropriate access permissions.

**Step 1 — Verify cluster/context and schema (read-only):**

```bash
kubectl config current-context
kubectl get namespace demo
kubectl explain deployment.spec --api-version=apps/v1
kubectl explain deployment.spec.template.spec.containers --api-version=apps/v1
kubectl explain service.spec --api-version=v1
```

If `kubectl get namespace demo` indicates the namespace does not exist yet, **create it before checking against the API server**, but only on a lab cluster you are permitted to modify:

```bash
kubectl create namespace demo
```

If you do not have permission to create a namespace, use an assigned lab namespace and update `metadata.namespace` accordingly in both YAML documents.

**Step 2 — Validate the manifest locally and via the API server:**

```bash
# Client-side dry-run object creation check; does not persist the object to the cluster.
kubectl apply --dry-run=client -f web-demo.yaml -o yaml

# Check via the API server (including validation/admission depending on the environment),
# does not persist changes; still requires valid permissions and namespace.
kubectl apply --dry-run=server -f web-demo.yaml

# Preview planned differences. Exit code 1 may indicate differences exist.
kubectl diff -f web-demo.yaml
```

`--dry-run=client` cannot replace full API server, webhook, quota, or cluster policy checks. `--dry-run=server` may fail if an admission webhook does not support dry-run or RBAC permissions are insufficient; passing a server dry-run also does not prove the application will run healthily after deployment.

**Step 3 — Execute only on a lab environment permitted for modification:**

```bash
# Create/update the two declared objects.
kubectl apply -f web-demo.yaml

# Wait for the Deployment rollout within the chosen timeout.
kubectl rollout status deployment/web-demo -n demo --timeout=120s
```

`kubectl apply` is a **write** operation that can alter live workloads; strictly double-check context/namespace and review the diff before applying on important clusters.

**Step 4 — Observe post-deployment status (read-only):**

```bash
kubectl get deployment web-demo -n demo -o wide
kubectl get deployment web-demo -n demo -o yaml
kubectl describe deployment web-demo -n demo
kubectl get pods -n demo -l app=web-demo -o wide
kubectl get service web-demo -n demo -o yaml
kubectl get endpointslices -n demo -l kubernetes.io/service-name=web-demo
```

`kubectl get -o yaml` shows the **current object** from the API, including default fields and system status; `kubectl describe` summarizes status/events to aid diagnostics; `EndpointSlice` helps inspect endpoints used by the Service. These commands do not directly measure application response quality, so supplement them with appropriate testing.

## 9. Common Mistakes When Writing Manifests

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| `no matches for kind ... in version ...` | Wrong `kind`, unsupported `apiVersion`, or CRD not installed. | Use `kubectl api-resources`, `kubectl api-versions`, and verify the resource GVK. |
| API reports `unknown field`, `strict decoding error`, or data type error. | Wrong indentation, wrong field placement (`containers` at wrong level), field name, or value type. | Run `kubectl explain` along the path and check schema with server-side dry-run. |
| `namespaces "demo" not found` | Target namespace does not exist. | Check `kubectl get ns demo`; create in a permitted environment or switch to the right namespace. |
| Deployment shows `READY 0/2` despite successful apply. | Pods not Ready, image pull failure, insufficient resources, wrong selector/template, or app error. | Check `kubectl describe deployment/pod`, Pod events, logs, readiness, and quota. |
| Service exists but has no ready endpoints. | `Service.spec.selector` does not match Pod labels, Pods not Ready, or wrong namespace. | Compare `spec.selector` with Pod labels and inspect EndpointSlices. |
| Editing `status` in the file does not change actual state. | `status` is system-managed, not a command to force Pods Ready. | Fix the root cause in `spec`/infrastructure/application, then observe the controller update status. |
| Deployment update rejected due to immutable field. | Changing `spec.selector` after the object was created. | Identify immutable fields and plan an appropriate resource change; avoid arbitrary delete/recreate. |
| Manifest copied from `get -o yaml` contains unfamiliar metadata. | Copied `uid`, `resourceVersion`, `managedFields`, `status`. | Keep only managed configuration fields; let the API server assign system metadata. |

### Quick Pre-`apply` Checklist

1. **Correct GVK:** Are `apiVersion` and `kind` supported by the API server and matching the resource to create?
2. **Correct identity:** Are `metadata.name` and `metadata.namespace` right for the environment, and is namespace omitted for cluster-scoped objects?
3. **Correct schema:** Are keys under `spec` at the right path, with the right types and update constraints?
4. **Correct linkage:** Do selectors match Pod/template labels, and do Service port names match container port names?
5. **Correct permissions and policies:** Does the operating account have appropriate RBAC, and does the request pass validation/admission/quotas?
6. **Correct observation plan:** After deployment, what will you check for `status`, conditions, events, and application health?

## 10. Self-Study Questions

1. How does `apiVersion: apps/v1` differ from `image: nginx:1.27`? Why is a `Deployment` not declared with `apiVersion: v1`?
2. In a Deployment, what is the difference between `metadata.labels`, `spec.selector.matchLabels`, and `spec.template.metadata.labels`?
3. Can you declare `status.readyReplicas: 3` to force three Pods to become ready? Why or why not?
4. A Service has `selector: {app: frontend}`, while Pods only have `app: backend`. What happens and what needs to be fixed?
5. Why does a successful `kubectl apply --dry-run=server` not prove that rollout and application endpoints work properly?
6. Must a ConfigMap have `spec` and `status` like a Deployment?

**Answer Hints:** (1) `apps/v1` is the Deployment's API schema, while `nginx:1.27` is an image tag; Deployment belongs to the `apps` group. (2) Labels on the Deployment identify the Deployment itself; the selector chooses Pods; labels on the Pod template must match the selector. (3) No, controllers update status according to observed state. (4) The Service selects none of those Pods; align Pod labels and the selector with your intent. (5) Dry-run checks the API request, without running containers, readiness, or live traffic. (6) No: ConfigMap typically uses `data`/`binaryData` and does not have `spec`/`status` like Deployment.

## Conclusion

When reading a manifest, follow this order: **`apiVersion` + `kind` tell you the API type**, **`metadata` gives the identity and labels**, **`spec` declares what is desired** if the type supports it, and **`status` reflects what Kubernetes observes** if the type provides it. Reading these boundaries accurately enables repeatable deployments, analysis of gaps between configuration and reality, and safe workload operations on Kubernetes.
