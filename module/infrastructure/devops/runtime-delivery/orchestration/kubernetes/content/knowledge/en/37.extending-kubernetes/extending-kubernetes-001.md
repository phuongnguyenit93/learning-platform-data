# CustomResourceDefinition and How to Add New Resource Types

## Objectives

Kubernetes provides familiar resource types such as `Pod`, `Deployment`, `Service`, `ConfigMap`, and `HorizontalPodAutoscaler`. However, many systems need to describe **domain-specific concepts** — for example, a preconfigured internal application, a database provisioning request, or an organization-standard service. **CustomResourceDefinition (CRD)** allows extending the Kubernetes API with a **new resource type** whose name, data structure, and version are declared.

This lesson belongs to the **Extending Kubernetes** chapter, tied to the Kubernetes orchestration and safe operations module: from desired state, RBAC, scheduling, networking, and storage to deploying, monitoring, and troubleshooting workloads.

After this lesson, you will be able to:

- Explain the relationship between **CRD**, **Custom Resource (CR)**, **kube-apiserver**, **etcd**, and **controller/operator**.
- Design `group`, `version`, `kind`, `plural`, `scope`, and the OpenAPI schema for a resource type.
- Create, inspect, update, and delete CRDs/CRs in an authorized lab environment.
- Use `spec` and `status` in their proper roles; understand `status subresource`, `metadata.generation`, and `observedGeneration`.
- Recognize requirements around schema validation, defaulting, RBAC, versioning/conversion, and data lifecycle safety.
- Distinguish **“the API has accepted the resource”** from **“the controller has realized the desired state”**.

## 1. Why Extend the Kubernetes API?

Suppose a platform team wants developers to declare:

```yaml
apiVersion: platform.example.com/v1alpha1
kind: Widget
metadata:
  name: greeting
spec:
  message: "Hello Kubernetes"
  replicas: 2
```

They expect the system to read the `Widget` resource and create a Deployment/Service compliant with company standards. By default, Kubernetes **does not have Kind `Widget`**. If you submit the YAML above without registering the resource type, the API server does not know which API to use to process the object.

CRD solves the first step: registering with the API server that in the API group `platform.example.com` there is a Kind `Widget`, accessed via a resource named `widgets` with a defined schema.

**However, a CRD by itself does not create Deployments, Pods, or Services.** To get automated behavior, you need a **controller/operator** that watches `Widget` objects and drives the actual state toward the declared `spec`.

```mermaid
flowchart LR
    U["User / GitOps<br/>Widget YAML"] --> A["kube-apiserver"]
    C["CRD: defines<br/>Widget API and schema"] --> A
    A <-->|"stores and reads<br/>Custom Resource"| D["etcd"]
    A <-->|"watch / GET / PATCH"| O["Widget Controller"]
    O -->|"Create / update"| W["Deployment / Service / ConfigMap"]
    W -->|"Pod, networking, storage"| N["Kubernetes workload"]
    O -->|"Update status"| A
```

The key mindset is **custom API + reconciliation**:

- A CRD declares *the shape and how to access an object*.
- A Custom Resource is *a specific record* of that type.
- A Controller can interpret the record and execute *operational behavior*.
- Etcd stores object data via the API server; it does not execute business logic itself.

This is an extension of the familiar **desired state** model of Deployment to custom resource types.

## 2. Distinguishing the Components

| Component | Example | Function |
| --- | --- | --- |
| **CRD** | `widgets.platform.example.com` | Defines the `Widget` type, versions, scope, schema, subresources |
| **Custom Resource (CR)** | `Widget/greeting` | An object with `metadata`, `spec`, and optionally `status` |
| **Controller** | A Pod running the `widget-controller` program | Watches `Widget`, creates/modifies related resources, and updates status |
| **Operator** | Controller + specialized operational knowledge | Automates the lifecycle of complex systems, such as databases |
| **Admission webhook** | Validating/mutating webhook | Customizes or validates requests as objects pass through the API |
| **Conversion webhook** | Converts `v1alpha1` to `v1` | Supports different API shapes when multiple versions exist |
| **RBAC** | `get/list/watch/widgets` permissions | Controls who can read, create, update CRs, or manage CRDs |

Not every CRD needs a controller; a CRD can simply hold declarative data for external tools to read. However, **you cannot expect automated behavior just because you added a CRD**.

Do not confuse `CustomResourceDefinition` with a YAML file containing `kind: CustomResource`. The custom resource type name is the Kind specified by the CRD, for example `kind: Widget`.

### How Does a CRD Differ from a ConfigMap?

`ConfigMap` is suitable for key/value or file-based configuration for applications. A CRD is appropriate when you need a **custom structured API**:

- Has its own Kind and API group, managed with `kubectl get widgets`.
- Has required fields, data types, constraints, and validation.
- Can version the API, and provide `status`, `scale`, and printer columns.
- Granular access control for that specific resource type via RBAC.
- Can integrate controllers, admission, and the Kubernetes ecosystem.

Conversely, a CRD introduces long-term responsibilities around version compatibility, controllers, backups, observability, and data. Do not use a CRD just because you want a place to store a few simple configuration strings.

## 3. Naming Structure and API Path

A CRD is identified by the name `<plural>.<group>`:

```text
CRD name:  widgets.platform.example.com
API group: platform.example.com
Version:   v1alpha1
Kind:      Widget
Plural:    widgets
Scope:     Namespaced
```

The API server typically exposes the resource at the path:

```text
/apis/platform.example.com/v1alpha1/namespaces/<namespace>/widgets
/apis/platform.example.com/v1alpha1/namespaces/<namespace>/widgets/<name>
```

Table of important CRD fields:

| Field | Meaning | Example |
| --- | --- | --- |
| `metadata.name` | CRD name following `plural.group` | `widgets.platform.example.com` |
| `spec.group` | API group owned by the organization | `platform.example.com` |
| `spec.names.kind` | Kind written in the CR's YAML | `Widget` |
| `spec.names.plural` | Collection name in the REST API | `widgets` |
| `spec.names.singular` | Singular form | `widget` |
| `spec.names.shortNames` | Alias used with `kubectl`, if declared | `wgt` |
| `spec.scope` | `Namespaced` or `Cluster` scope | `Namespaced` |
| `spec.versions[]` | Versions with schema and `served`/`storage` flags | `v1alpha1` |
| `spec.versions[].schema` | OpenAPI v3 structural schema of the CR | `spec.message` of type string |
| `spec.versions[].subresources` | Enables `status` or `scale` if appropriate | `status: {}` |

The name `platform.example.com` used in this lesson is an **example domain**, not a shared API group for production. In real deployments, choose a DNS subdomain that the platform team is authorized to manage; avoid group/resource collisions with other products or operators in the cluster.

`Namespaced` means the CR belongs to a namespace and corresponding namespace/RBAC rules can apply. `Cluster` means the CR is cluster-wide and has no namespace. **The CRD itself is a cluster-scoped resource** in both cases.

## 4. A Complete CRD: Defining the `Widget` Type

The following example uses `apiextensions.k8s.io/v1`, Kubernetes' stable API for CRDs. Note that this is an **example for use in an authorized lab**, and should not be applied verbatim to a shared cluster if the API group name has not been approved.

Save the contents as `widget-crd.yaml`:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.platform.example.com
spec:
  group: platform.example.com
  scope: Namespaced
  names:
    kind: Widget
    plural: widgets
    singular: widget
    shortNames:
      - wgt
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required:
                - message
              properties:
                message:
                  type: string
                  minLength: 1
                replicas:
                  type: integer
                  minimum: 1
                  maximum: 5
                  default: 1
            status:
              type: object
              properties:
                observedGeneration:
                  type: integer
                  format: int64
                phase:
                  type: string
                  enum:
                    - Pending
                    - Ready
                    - Failed
      subresources:
        status: {}
      additionalPrinterColumns:
        - name: Phase
          type: string
          jsonPath: .status.phase
        - name: Replicas
          type: integer
          jsonPath: .spec.replicas
```

### 4.1. Explaining the Key Parts

**The CRD's `apiVersion`** is `apiextensions.k8s.io/v1`; this is the API used to **register the resource type**. It differs from `apiVersion: platform.example.com/v1alpha1` of the `Widget` objects created later.

**`served: true`** indicates that API version `v1alpha1` is served via the API server. **`storage: true`** marks the storage version of the resource type. A CRD can declare multiple served versions, but only **one storage version** is selected at a time.

**`openAPIV3Schema`** defines the data shape: `spec.message` must be a non-empty string, `spec.replicas` is an integer from 1 to 5 with a default of 1. Values are validated when the API receives a request; specifics of defaulting and undeclared fields may depend on processing and how legacy objects are stored.

**`subresources.status: {}`** enables the `/status` API path independent of `spec` updates. This is an important pattern when a controller wants to write status without touching user intent.

**`additionalPrinterColumns`** affects `kubectl get widgets` output. It **does not replace the schema** and does not automatically populate the `phase` condition.

### 4.2. Structural Schema and Handling Unknown Fields

`apiextensions.k8s.io/v1` requires schemas to be **structural** for all versions. Explicitly declaring `type` on objects and child fields helps the API server perform validation/pruning safely.

For example, suppose a user submits a CR with the field:

```yaml
spec:
  message: hello
  replcias: 2
```

The field `replcias` is misspelled. Depending on client/server request validation mode and the schema, it may fail strict validation or be **pruned** as an undeclared field. As a result, `spec.replicas` may receive the default of 1 instead of the value the user thought they sent.

Do not use "allow any field" to avoid designing the schema. When an open structure is genuinely needed, Kubernetes provides `x-kubernetes-preserve-unknown-fields` within an appropriate scope, but it reduces validation capabilities and needs separate evaluation.

## 5. Creating a Custom Resource After Registering a CRD

Once the CRD is installed and its condition is `Established=True`, the API server can accept objects with `kind: Widget`.

Example CR, saved as `widget.yaml`:

```yaml
apiVersion: platform.example.com/v1alpha1
kind: Widget
metadata:
  name: greeting
  namespace: crd-lab
spec:
  message: "Hello from a custom resource"
  replicas: 2
```

The relationship can be visualized as:

```mermaid
flowchart TD
    D["CRD<br/>widgets.platform.example.com"] --> K["Registers Kind Widget<br/>group/version/scope/schema"]
    K --> A["API server receives Widget/greeting"]
    A --> S["Validate/default and store CR"]
    S --> O{"Is there a Widget controller?"}
    O -- "No" --> X["CR exists in API;<br/>does not auto-generate Deployment"]
    O -- "Yes" --> R["Controller reads spec,<br/>creates/updates workload and writes status"]
```

After creating `Widget/greeting`, Kubernetes can store and return `spec` and `metadata`; **`status` may remain empty** if there is no controller or authorized tool updating it. This is completely normal.

### 5.1. Why Doesn't a Custom Resource Run Anything on Its Own?

The `Widget` object only describes:

- `spec.message` and `spec.replicas` as desired data.
- `metadata` as identity, labels, annotations, and system fields.
- `status` as the place where a controller can report processing progress.

There is no built-in Kubernetes mechanism that knows `Widget.spec.replicas=2` must create two Pods. The **Widget controller itself** must define what "two replicas" means, how to create a Deployment, how to handle errors, and how to update status.

If no controller is installed yet, a successful `kubectl get widget greeting` **only proves that API registration/storage works**, not that the business logic has been executed.

## 6. The Reconcile Model When Building a Controller/Operator

A controller observes the Custom Resource and related resources, then continuously adjusts the current state to reach the desired `spec`:

```mermaid
flowchart TD
    A["Widget is created / updated"] --> Q["Watch / workqueue"]
    Q --> B["Reconcile Widget"]
    B --> C{"Does Widget still exist?"}
    C -- "No" --> Z["Clean up resources via ownerRef<br/>or cleanup workflow"]
    C -- "Yes" --> D["Read spec + workload status"]
    D --> E["Create/Patch Deployment or Service<br/>according to desired state"]
    E --> F["Observe Pod / workload Ready"]
    F --> G["Update Widget /status<br/>conditions, observedGeneration"]
    G --> H{"Converged?"}
    H -- "Not yet" --> Q
    H -- "Yes" --> I["Wait for next event;<br/>continue handling changes"]
```

Illustrative pseudocode (not a runnable controller out of the box):

```text
reconcile(widgetName, namespace):
    widget = GET Widget
    if widget does not exist:
        return

    if widget is being deleted and has finalizer:
        check and clean up external resources safely
        remove finalizer only after cleanup succeeds
        return

    desired = widget.spec
    actual = GET related workload

    CREATE or PATCH workload to reflect desired
    observe workload status, retry on transient errors
    UPDATE Widget/status:
        observedGeneration = widget.metadata.generation
        phase = Pending/Ready/Failed based on actual result
```

Important requirements when designing a controller:

| Property | Why It Is Needed |
| --- | --- |
| **Idempotent reconcile** | Events/watches can repeat; re-running must not create duplicate resources |
| **Do not rely on a single event** | Watches can reconnect, caches can lag; always re-read necessary state |
| **Retry/backoff** | API 429s, network errors, webhooks, or dependencies can fail transiently |
| **Write only observed status** | Do not mark `Ready` before the workload is Ready or dependencies are verified |
| **Owner reference / finalizer** | Manage dependent resource lifecycles and safe cleanup |
| **Least-privilege RBAC** | The controller only needs permissions on the CR and the workload types it manages |
| **Metrics/logs/events** | Track reconcile latency, queue depth, error rate, and deployment status |
| **Concurrency and leader election** | Avoid conflicting updates when running multiple controller replicas |

A real controller typically uses Kubernetes libraries such as `client-go` or `controller-runtime`, but CRDs **do not force** the use of a specific framework or language.

### 6.1. Role of `metadata.generation` and `status.observedGeneration`

When a CR's `spec` changes, `metadata.generation` typically increments. The controller can set `status.observedGeneration` to the generation it **has processed**.

For example:

```yaml
metadata:
  generation: 3
spec:
  replicas: 3
status:
  observedGeneration: 2
  phase: Pending
```

Here, the API holds generation 3 of the spec, but the controller has only reported processing generation 2. That indicates the status does not yet reflect the new request. **`observedGeneration` does not appear automatically** just because the CRD defines the schema; the controller must update it properly.

You should design `status.conditions` (with type, status, reason, message, and observedGeneration as needed) to show why something is not ready, rather than relying solely on a single `phase` string. Waiting tools such as `kubectl wait` become useful when the controller actually writes the corresponding conditions.

### 6.2. How Does the Status Subresource Prevent Overwriting Spec?

When `subresources.status` is enabled:

- Normal updates to the CR object primarily modify spec/metadata; status updates are managed through the `/status` path.
- The controller can PATCH/UPDATE `widgets/status` to update status independently.
- RBAC can grant `update`/`patch` permissions on `widgets/status` without granting permission to modify `spec`.

Example Role for a controller (abbreviated):

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: widget-controller
  namespace: crd-lab
rules:
  - apiGroups: ["platform.example.com"]
    resources: ["widgets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["platform.example.com"]
    resources: ["widgets/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update"]
```

This is only the **Role** part, not a RoleBinding or a complete controller. In a real environment, bind the Role to a specific ServiceAccount with a RoleBinding, narrow resources/permissions where possible, and design additional permissions if the controller also manages Services, ConfigMaps, or other resources.

## 7. RBAC and Protecting Custom APIs

Administering CRDs and operating on CRs are two separate permission layers.

**Installing or modifying a CRD:** impacts the **cluster-wide** schema/API, so it typically requires cluster-admin or explicitly granted permissions on `customresourcedefinitions.apiextensions.k8s.io`.

**Creating or reading CRs:** objects of a `Namespaced` CRD can be controlled via Role/RoleBinding in a namespace, for example resource `widgets` and API group `platform.example.com`.

Check permissions before the lab:

```bash
kubectl auth can-i create customresourcedefinitions.apiextensions.k8s.io
kubectl auth can-i create widgets.platform.example.com -n crd-lab
kubectl auth can-i list widgets.platform.example.com -n crd-lab
```

Before the CRD is created, checks against `widgets` may not give useful results because the resource is not yet known to API discovery; check again after the CRD is Established.

Example **read-only CR** Role:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: widget-reader
  namespace: crd-lab
rules:
  - apiGroups: ["platform.example.com"]
    resources: ["widgets"]
    verbs: ["get", "list", "watch"]
```

A user with `get/list/watch` on CRs **does not automatically have permission** to edit the CRD or modify `/status`. The controller must also have explicit API permissions to create or update the resources it manages.

**Security risk:** Custom Resources may contain sensitive configuration data. RBAC, admission, and etcd data encryption/protection policies must be evaluated. Do not use CRs as a place to store plaintext passwords/tokens if the application can reference a Secret or an appropriate secrets management system.

## 8. Validation, Defaulting, and Extension Mechanisms

### 8.1. OpenAPI Validation

In the example `Widget` CRD, `spec.message` is required and `spec.replicas` must be between 1 and 5. The following request will be invalid:

```yaml
apiVersion: platform.example.com/v1alpha1
kind: Widget
metadata:
  name: invalid
  namespace: crd-lab
spec:
  message: ""
  replicas: 9
```

Kube-apiserver can reject the request due to `minLength: 1` and `maximum: 5`; errors usually state the violating field path clearly. This is **validation at the API boundary**, so the controller does not have to write basic checks for every field itself.

However, CRD validation cannot automatically verify all operational conditions. For example, "is there enough CPU to run replicas?" or "is the external database reachable?" are checks that depend on external state and typically belong to a controller or specialized admission logic.

### 8.2. Defaulting

With `replicas.default: 1` in the schema, a CR that omits `replicas` can have the default applied by the system when the request is processed. Treat defaults as part of the **API contract**, and test read/write behavior as well as schema updates.

If you later change the default from 1 to 3, do not assume every already-stored object will be rewritten to `replicas: 3`. Default values displayed or applied via the API are not automatically a migration of stored data.

### 8.3. CEL and Admission Webhooks

Beyond OpenAPI type/range validation, CRDs on supported Kubernetes versions can use **CEL validation rules** via `x-kubernetes-validations` to express cross-field or dynamic conditions within the scope CEL provides.

When decisions depend on external data or complex mutations, you can deploy an admission webhook. However, webhooks add latency and a failure point on the API request path. You must monitor latency, timeouts, TLS, fail-open/fail-closed policies, and HA of the webhook itself.

Do not choose a webhook just to do things an OpenAPI schema can express simply; schemas can be easier to operate and have fewer dependencies.

### 8.4. Printer Columns and Scale Subresource

**Printer columns** help `kubectl get` display important CR information such as `.spec.replicas` or `.status.phase`.

**Scale subresource** is an *optional* feature if a CR represents a workload with a replica count and the controller knows how to scale. The CRD can map CR fields to the `/scale` API. This is useful for integrating tools like HPA, but **declaring `scale` does not automatically create Pods or install HPA/a controller**.

To support scaling properly, the controller must interpret the replica count, update status appropriately, and maintain consistency between the CR, the workload, and the actual replica count. Do not enable `scale` in the demo CRD because the lab has no controller.

## 9. Versioning: When a Custom API Needs to Evolve

Names like `v1alpha1`, `v1beta1`, and `v1` are part of a CRD's API contract. When changing the schema, determine:

- Which versions are **served** so clients can GET/CREATE/UPDATE?
- Which version is **storage** for persisting data?
- Can old data be converted to the new shape?
- Are any clients, operators, or GitOps manifests still using the old version?
- When changing the storage version, is there a plan to handle objects still stored in the old format?

Abbreviated multi-version declaration example (not a complete CRD):

```yaml
spec:
  versions:
    - name: v1alpha1
      served: true
      storage: false
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                message:
                  type: string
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
                message:
                  type: string
```

The snippet above **only illustrates version flags**; when updating an actual CRD, ensure all metadata/`names`/schema/`conversion` meet API requirements and do not break existing objects.

### 9.1. Conversion Strategy

When there are multiple API versions, Kubernetes must have a way to convert requests/responses across versions. Common cases:

| Conversion Strategy | Appropriate When |
| --- | --- |
| `conversion.strategy: None` | Versions have compatible data structures; conversion mainly changes `apiVersion` without altering field semantics |
| `conversion.strategy: Webhook` | New/old versions have different shapes; explicit data transformation logic is needed |

Do not use `None` when renaming fields or when data semantics are incompatible and expect Kubernetes to convert complex schemas automatically. A conversion webhook must also be deployed with HA, protected by TLS, and round-trip tested; a broken webhook can cause CR read/write requests to fail.

### 9.2. Storage Version and Migration

Switching `storage: true` to a new version **does not mean** all existing CRs in etcd are immediately rewritten to the new format. Managing the CRD's `status.storedVersions`, conversion, and migration requires its own plan, testing, and backups.

Do not manually edit `storedVersions` to "clean up data" without knowing that all old objects have been safely converted. Do not remove a version still in use by clients before completing the compatibility phase.

### 9.3. Practical Compatibility Rules

1. Prefer backward-compatible changes whenever possible.
2. Add optional fields with clear defaults/documentation before making them required.
3. Do not change the meaning of existing fields within the same API version in ways clients cannot anticipate.
4. Test schema validation, conversion round-trips, and reconcile logic for both old and new objects.
5. Track clients, GitOps manifests, controller versions, and storage status.
6. Have a rollback plan: a CRD/controller is not like a Deployment where you can arbitrarily roll back an image and be done.

## 10. CRD Lifecycle and Data Safety

### 10.1. Updating a CRD Has Cluster-Wide Impact

A CRD is a cluster-scoped API. Changing the schema can affect every namespace using that resource type. Stricter new validation may cause updates to **existing CRs** to be rejected even though those CRs were previously valid; controllers/clients may encounter reconcile errors.

Changes must be tested in a staging environment, backed up, and monitored for API errors on the updated resource.

### 10.2. Deleting a CRD Is Not Like Deleting a Single Object

**Deleting a CRD can delete all Custom Resources of that type from the cluster**, across every namespace (for Namespaced CRDs). Therefore, it is a destructive operation for both data and API.

Consequences to keep in mind:

- Clients/controllers using that Kind will no longer be able to access the corresponding API.
- CR data may be deleted; recovery may require backups/snapshots and version-compatible procedures.
- A controller may have created other resources or external dependencies; deleting the CRD does not guarantee those resources are cleaned up as expected.
- Finalizers can cause some deletion operations to hang if the cleanup controller is not running; do not remove finalizers arbitrarily.

**Do not run `kubectl delete crd ...` on a production cluster just to "clean up a lab".** Hands-on labs must use a dedicated cluster with verified ownership.

### 10.3. Finalizers and Owner References

If a controller needs to delete resources outside Kubernetes, it can add a **finalizer** to the CR. When the CR is deleted, the API server sets `deletionTimestamp`, and the controller performs cleanup before removing the finalizer.

`ownerReferences` are suitable for certain dependent resources inside Kubernetes so the garbage collector cleans them up according to valid ownership relationships. Namespace/scope restrictions of owner references must be respected. For external services such as cloud databases, owner references are not sufficient; a finalizer and a recovery procedure in case cleanup fails are usually needed.

Finalizers protect integrity, but they can also block deletion indefinitely if the controller fails. When troubleshooting, understand the cause and consequences before intervening.

## 11. Hands-On Lab: Registering and Observing a New Kind

> **Scope:** Only run CRD creation/deletion commands on a dedicated, authorized lab cluster. A CRD is a **cluster-wide** resource; installing/deleting it affects beyond a single namespace. In shared environments or without admin privileges, perform only the **observation** parts and do not install new CRDs.

### 11.1. Pre-Creation Checks

```bash
kubectl config current-context
kubectl cluster-info

kubectl auth can-i create customresourcedefinitions.apiextensions.k8s.io

# Check to avoid CRD name collisions (NotFound is expected in a fresh lab)
kubectl get crd widgets.platform.example.com
```

If `widgets.platform.example.com` already exists, **do not overwrite it** because it may be the API of another system. Choose an isolated lab environment or a name you are authorized to own, and consistently update `metadata.name`, `spec.group`, and `apiVersion` of the example CR.

### 11.2. Installing the CRD (Cluster-Modifying Operation in Lab)

Using the `widget-crd.yaml` file saved in section 4:

```bash
kubectl apply -f widget-crd.yaml

# Wait for API registration to complete
kubectl wait --for=condition=Established \
  crd/widgets.platform.example.com --timeout=60s

kubectl get crd widgets.platform.example.com -o wide
kubectl describe crd widgets.platform.example.com
```

If it is not yet `Established`, inspect conditions:

```bash
kubectl get crd widgets.platform.example.com \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{" "}{.message}{"\n"}{end}'
```

`NamesAccepted=False` may indicate a naming conflict; `Established=False` requires checking validation/API registration. A successful `apply` command **does not replace checking conditions**.

### 11.3. Inspecting API Discovery

```bash
kubectl api-resources --api-group=platform.example.com

kubectl explain widget \
  --api-version=platform.example.com/v1alpha1

kubectl get --raw='/apis/platform.example.com/v1alpha1'
```

You should see resource `widgets`, Kind `Widget`, scope Namespaced. `kubectl explain` can display the schema and fields such as `spec.message`/`spec.replicas`. If `kubectl` uses a stale discovery cache, wait for API registration/refresh before concluding there is an error.

### 11.4. Creating a Namespace and a Valid CR

```bash
kubectl create namespace crd-lab

# widget.yaml from section 5 declares namespace: crd-lab
kubectl apply -f widget.yaml

kubectl get widgets -n crd-lab
kubectl get widget greeting -n crd-lab -o yaml
kubectl describe widget greeting -n crd-lab
```

You should see CR `greeting` with `spec.message` and `spec.replicas`. The `PHASE` column may be empty because **no controller is updating `status.phase`**. Not having any Deployment/Pod created is expected within the scope of this lab.

### 11.5. Testing Schema Validation Without Writing an Invalid Object

Save the `invalid` CR content from section 8.1 as `widget-invalid.yaml`. You can use server-side dry-run:

```bash
kubectl apply --dry-run=server -f widget-invalid.yaml
```

The request is expected to be rejected due to empty `message` and `replicas` exceeding the limit. `--dry-run=server` validates the request through the API server without persisting a new CR, though **it can still trigger applicable admission/validation steps**; only run this on a lab cluster and confirm the environment is safe.

Try a valid CR that omits `replicas` to observe defaulting via dry-run, then compare the response and created object if needed. Do not use defaulting as a way to ignore validation of misspelled field names.

### 11.6. Modifying Spec and Observing Generation

```bash
# Update a valid field, e.g. a new message
kubectl patch widget greeting -n crd-lab \
  --type=merge -p '{"spec":{"message":"Widget updated"}}'

kubectl get widget greeting -n crd-lab \
  -o jsonpath='{.metadata.generation}{" generation; phase="}{.status.phase}{"\n"}'
```

`generation` is expected to increment after updating `spec`. **Do not expect `observedGeneration` to update**: the demo CRD does not deploy a controller, so status will not converge automatically.

### 11.7. Scoped Cleanup and Understanding Consequences

Only when you are certain this is the CRD you just created on a dedicated lab cluster:

```bash
# Delete the lab Custom Resource first
kubectl delete widget greeting -n crd-lab

# Delete the lab namespace if no other data/resources need to be kept
kubectl delete namespace crd-lab

# Delete the CRD ONLY on a dedicated lab cluster, after verifying ownership
kubectl delete crd widgets.platform.example.com
```

**Intentional order:** delete the CR first, verify the namespace contains no resources that must be kept, and only then consider deleting the cluster-wide CRD. Do not run the last command if the CRD existed before the lab or is used by other workloads.

## 12. Diagnosing When a CRD or Custom Resource Does Not Work

| Symptom | Common Cause | Checks |
| --- | --- | --- |
| `no matches for kind "Widget" in version ...` | CRD not installed/not Established, wrong group/version/Kind, stale discovery | `kubectl get crd`, `kubectl api-resources`, `kubectl describe crd` |
| `unknown field` or field disappears | Field undeclared in schema, strict validation, or field pruning | `openAPIV3Schema`, CR YAML, API response |
| `field is invalid` | Invalid type, required, enum, range, or CEL validation | Detailed API error, CRD schema |
| `Forbidden` when creating CRD | Account lacks cluster-scoped permissions | `kubectl auth can-i create customresourcedefinitions...` |
| `Forbidden` when creating CR | Role/RoleBinding does not grant the right group/resource/namespace | RBAC for `widgets` in `platform.example.com` |
| CR created but no Pod/Service | No controller or controller has not processed it | Controller Deployment, logs, Role, Events |
| CR status is empty | No controller/status writer or subresource not enabled properly | CRD `subresources.status`, `widgets/status` permissions, controller |
| CR stuck Terminating | Finalizer not completed by controller, cleanup failed | `metadata.finalizers`, `deletionTimestamp`, controller logs |
| After version upgrade, GET/UPDATE fails | Conversion webhook, schema/version incompatibility, storedVersions | CRD versions/conversion/conditions, webhook logs |
| Slow API requests when applying CR | Slow admission/conversion webhook or overloaded API/etcd | API latency, webhook Service/EndpointSlice, controller metrics |
| Controller creates duplicate workloads | Non-idempotent reconcile, unstable owner refs/identifiers | Controller logic, labels, ownerReferences, events |

### Short Diagnostic Workflow

```mermaid
flowchart TD
    A["Cannot use Custom Resource"] --> B{"Does CRD exist<br/>and is Established?"}
    B -- "No" --> C["Check schema/name/<br/>CRD install permissions"]
    B -- "Yes" --> D{"Are API group/version/kind<br/>and scope correct?"}
    D -- "No" --> E["Fix CR YAML and namespace"]
    D -- "Yes" --> F{"Is CR accepted by API?"}
    F -- "No" --> G["Check validation, RBAC,<br/>admission/conversion webhook"]
    F -- "Yes" --> H{"Is a controller handling it?"}
    H -- "No" --> I["CR is only stored;<br/>no automation yet"]
    H -- "Yes" --> J["Inspect reconcile logs, RBAC,<br/>status conditions, and workload"]
```

The key is isolating **registration → API validation/storage → controller reconciliation → workload readiness**. Do not confuse `CR accepted by the API` with `operator has created operational resources`.

## 13. Choosing CRD or API Aggregation?

Kubernetes has two common API extension approaches:

| Criterion | CRD | API Aggregation |
| --- | --- | --- |
| Registering new API type | Create a `CustomResourceDefinition` | Register an `APIService` pointing to an extension API server |
| Object storage | Kube-apiserver handles and stores via main storage system | Extension API server can handle storage itself |
| Basic schema/CRUD | Provided by Kubernetes for CRD | Custom API server implementation is responsible |
| Operational complexity | Lower for declarative object APIs | Higher; requires operating a separate API server |
| Complex request/response logic | May require controllers, webhooks, and CRD API limits | Deeper control over API behavior |

Most use cases declaring a new structured resource type fit **CRD + controller**. API Aggregation is useful when you need a specialized API server with behavior that CRDs cannot adequately express. Both require observability, access control, and version compatibility planning.

## 14. Production-Ready CRD Design Checklist

| Question | Acceptance Criterion |
| --- | --- |
| Is the API group/name under managed authority? | No collisions, consistent naming |
| Is the scope right? | Namespaced or Cluster matching ownership boundaries |
| Is the schema strict enough? | Clear types, required, range, enum, default, and unknown field policy |
| Are `spec` and `status` separated? | `status` written by controller, reflecting actual state |
| Is a controller needed? | If so, idempotent reconcile, retries, safe owner refs/finalizers |
| Are permissions appropriate? | Least-privilege RBAC for CR, `/status`, and related workloads |
| Are there webhook dependencies? | HA, TLS, timeouts, failure behavior, and metrics tested |
| Is there an API versioning strategy? | Served/storage/conversion/migration/backward compatibility |
| Is data safety ensured? | CR and dependency backups, no secrets stored improperly |
| Is monitoring in place? | CRD Established, controller health, queue/retries, status conditions |
| How are deletion/rollback handled? | Know consequences of deleting CRD, finalizers, CRs, and external data |
| Tested in staging? | Apply/validation/upgrade/downgrade/cleanup verified |

A good CRD must be a **stable, observable, and operable API contract**, not just YAML that `kubectl apply` accepts. When designed alongside a desired-state controller, CRDs let Kubernetes manage an organization's custom concepts while also bringing schema/versioning and data safety responsibilities into the cluster lifecycle.

### Official Kubernetes Documentation

- [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [CustomResourceDefinition — Extend the Kubernetes API](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/)
- [Versions in CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/)
- [Extend the Kubernetes API with API Aggregation](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/)
- [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/)
- [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)
