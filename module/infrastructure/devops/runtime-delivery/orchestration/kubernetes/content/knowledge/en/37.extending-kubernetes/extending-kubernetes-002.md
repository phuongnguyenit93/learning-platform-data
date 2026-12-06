# Schema, Validation, Versioning, and Custom Resource Conversion

Kubernetes provides many built-in resources such as Pod, Deployment, Service, PersistentVolumeClaim, and HorizontalPodAutoscaler. However, an internal platform sometimes needs to declare a higher-level business object, such as a **Widget** describing an image, replica count, and deployment strategy. **CustomResourceDefinition (CRD)** extends the Kubernetes API with a new object type; a **custom resource (CR)** is an instance of that type, and a **controller/operator** (if present) reads the CR and orchestrates actual resources to achieve the **desired state**.

Challenges begin when extended APIs are widely adopted: how do you prevent misconfigurations with **schemas and validation**, add new fields without breaking old clients, store one **storage version** in etcd while serving multiple **served versions**, and convert objects when field names change? Poor design can cause fields to be stripped by pruning, an operator to receive data with the wrong semantics, or a broken conversion webhook to disrupt all CR read/write operations.

This lesson belongs to the **Extending Kubernetes** chapter of the Kubernetes orchestration and operations module. Its goal is to design extended APIs that have **clear contracts, are validated, and upgrade safely**, fitting the RBAC, admission, monitoring, rollout, and troubleshooting models a real Kubernetes platform requires.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **CRD**, **CR**, **schema**, **admission validation**, **conversion webhook**, and **operator/controller**.
2. Create an `apiextensions.k8s.io/v1` CRD with an OpenAPI v3 schema, enum, required, default, type constraints, and a `status` subresource.
3. Explain **structural schema**, pruning, field validation, map/list schemas, and their impact on Server-Side Apply.
4. Use **CEL validation** for cross-field constraints when supported by the cluster version.
5. Interpret `spec.versions[].served`, `storage`, `spec.conversion.strategy`, and `status.storedVersions` accurately.
6. Distinguish `None` conversion from `Webhook`, and understand `ConversionReview`, TLS, and backend availability requirements.
7. Plan releasing a new API version, migrating stored objects, retiring old versions, and performing controlled rollbacks.
8. Isolate API issues caused by schema, conversion, RBAC permissions, or operator errors without confusing every CRD error for a scheduler issue.

## 2. The Big Picture: CRDs Do Not Operate Workloads on Their Own

A CRD registers a **new resource type and API path** in the Kubernetes API Server. Once the CRD `widgets.apps.training.example.com` is established, clients can create resources:

```yaml
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: store-front
  namespace: demo
spec:
  image: nginx:1.27
  replicas: 3
  mode: Rolling
```

This Widget object **does not automatically generate a Deployment**. There must be a controller/operator watching Widget objects and creating/updating the corresponding Deployment, Service, or other components. The controller runs a reconciliation loop, then writes `status` reflecting progress, errors, and observed generation.

```mermaid
flowchart TD
    User["GitOps / kubectl / API client"] --> API["kube-apiserver"]
    CRD["CRD: group, versions,<br/>OpenAPI schema"] --> API
    API --> Check["Schema/defaulting/validation<br/>+ admission if configured"]
    Check --> Convert["Conversion if API version<br/>differs from storage version"]
    Convert --> Etcd["etcd stores CR<br/>at storage version"]
    Etcd -.->|"watch/list via API"| Operator["Widget controller/operator"]
    Operator --> Workload["Deployment / Service / Pod<br/>desired state"]
    Workload --> Status["Workload status"]
    Status -->|"update widgets/status"| API
```

The diagram above simplifies the API processing path: defaulting, pruning, admission, and conversion also depend on the operation and version. The intent is to identify **each component's responsibility**.

| Component | Responsible For | Does Not Automatically Do |
|---|---|---|
| **CRD** | Registering API group, kind, scope, versions, schema, conversion, and subresources | Does not create workloads just because a CR exists |
| **CR** | Holding desired configuration of an instance, e.g. `spec.replicas` | Does not run reconciliation itself |
| **OpenAPI schema** | Checking structure, types, bounds, and many validity rules | Does not replace RBAC checks or external business validation |
| **CEL validation** | Declarative logic rules over CR values | Cannot make HTTP calls or read external system state |
| **Conversion webhook** | Translating the representation of the same CR across API versions | Should not be used as policy deny/authorization |
| **Admission webhook** | Can mutate/validate requests per policy at admission time | Does not replace version conversion |
| **Controller/operator** | Turning CRs into actual resource state and writing status | Cannot ensure a sound API contract if the CRD/schema is poorly designed |

## 3. Structure of a CustomResourceDefinition

A CRD name follows the rule **`<plural>.<group>`**, for example `widgets.apps.training.example.com`. In the example:

- **Group:** `apps.training.example.com`, distinct from the built-in Kubernetes `apps` API group.
- **Kind:** `Widget`, declared in custom resource manifests.
- **Plural:** `widgets`, used in REST URLs and `kubectl get widgets`.
- **Scope:** `Namespaced`; a Widget belongs to a namespace. `Cluster` is the alternative if the object is not namespace-scoped.
- **Version:** `v1`, used in `apiVersion: apps.training.example.com/v1`.
- **Schema:** defines `spec`, `status`, and constraints.
- **Subresources:** `status` lets the controller update state through a separate API path.

API resources typically take the form:

```text
GET  /apis/apps.training.example.com/v1/namespaces/demo/widgets
GET  /apis/apps.training.example.com/v1/namespaces/demo/widgets/store-front
POST /apis/apps.training.example.com/v1/namespaces/demo/widgets
PUT  /apis/apps.training.example.com/v1/namespaces/demo/widgets/store-front
```

Do not create CRDs in production just to experiment. A CRD is a **cluster-scoped resource**, affecting API discovery and potentially serving users across many namespaces. Only operate in an authorized test cluster.

## 4. Complete CRD Example with OpenAPI v3 Validation

Suppose an organization wants a Widget declaring image, replicas, and mode, while the operator reports ready replicas. Here is a **single-version CRD** to illustrate the schema clearly:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.apps.training.example.com
spec:
  group: apps.training.example.com
  scope: Namespaced
  names:
    kind: Widget
    plural: widgets
    singular: widget
    shortNames:
      - wdg
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          required:
            - spec
          properties:
            spec:
              type: object
              required:
                - image
              properties:
                image:
                  type: string
                  minLength: 1
                replicas:
                  type: integer
                  format: int32
                  minimum: 0
                  maximum: 10
                  default: 1
                mode:
                  type: string
                  enum:
                    - Rolling
                    - Recreate
                  default: Rolling
            status:
              type: object
              properties:
                readyReplicas:
                  type: integer
                  format: int32
                  minimum: 0
      subresources:
        status: {}
      additionalPrinterColumns:
        - name: Ready
          type: integer
          jsonPath: .status.readyReplicas
```

Reading the key parts:

1. `apiextensions.k8s.io/v1` is the **version of the CRD object itself**, not the Widget's `apiVersion`.
2. `metadata.name` matches `plural.group`; violating this rule makes the CRD invalid.
3. `spec.versions` holds the Widget versions. The example has only `v1`, with both `served: true` and `storage: true`.
4. `schema.openAPIV3Schema` defines the data types of `spec` and `status`. Undescribed fields may be **pruned** or rejected depending on the field validation mode.
5. `required: [spec]` enforces the `spec` object; `required: [image]` inside `spec` requires `spec.image`.
6. `replicas` must be an integer from 0 to 10. `default: 1` applies only when no value is provided and according to API defaulting mechanisms.
7. `mode` accepts only `Rolling` or `Recreate`, rejecting any other value even if it is a string.
8. `subresources.status` separates the application status writer from spec editors; `additionalPrinterColumns` adds a Ready column when listing Widgets.

### Valid and Invalid CRs

```yaml
# widget-valid.yaml
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: store-front
  namespace: demo
spec:
  image: nginx:1.27
  replicas: 3
  mode: Rolling
```

```yaml
# widget-invalid.yaml: type, range, and required field errors
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: invalid-widget
  namespace: demo
spec:
  replicas: "lots"  # Wrong: must be integer and image is missing
  mode: BlueGreen   # Wrong: outside enum
```

With the CRD created in a lab cluster and the `demo` namespace existing, you can test **server-side dry-run**:

```bash
kubectl apply --dry-run=server --validate=strict -f widget-valid.yaml
kubectl apply --dry-run=server --validate=strict -f widget-invalid.yaml
```

The files `widget-valid.yaml` and `widget-invalid.yaml` are **illustrative filenames** that learners must create in their test environment; this lesson does not create those files automatically. Server-side dry-run sends the request to the API Server without persisting a new object. Relevant admission webhooks must also support dry-run properly; a cluster with incompatible webhooks may reject dry-run. Do not treat dry-run as proof that the operator works properly: it only exercises part of the admission/API path.

## 5. Structural Schema, Pruning, and Unknown Fields

`apiextensions.k8s.io/v1` CRDs require a **structural OpenAPI schema** for each version. Simply put, the API Server needs a clear understanding of the data structure to perform validation, pruning, defaulting, and updates with stable semantics.

A typical schema declares:

| Keyword | Effect | Example |
|---|---|---|
| `type` | Primary data type | `object`, `array`, `string`, `integer`, `boolean` |
| `properties` | Fields of an object | `spec.image`, `spec.replicas` |
| `required` | Mandatory fields | `required: [image]` |
| `minimum`/`maximum` | Valid numeric range | `0 <= replicas <= 10` |
| `minLength`/`maxLength`/`pattern` | String constraints | Image tag, resource name |
| `enum` | Allowed value set | `Rolling`, `Recreate` |
| `items` | Schema for array elements | Endpoint list |
| `additionalProperties` | Schema for dynamic map keys | Header name → value map |
| `default` | Default value processed by API | `replicas: 1` |
| `nullable` | Allows `null` under supported schema conditions | Optional field with null semantics |

### Pruning: Data Can Be Silently Dropped

Suppose a manifest contains:

```yaml
spec:
  image: nginx:1.27
  replicaz: 3  # Misspelled replicas field name
```

Because the schema does not declare `replicaz`, Kubernetes has a mechanism to **prune unknown fields** per CRD configuration (the typical default for v1 CRDs). If the client does not enable strict field validation, the misspelled field may be stripped instead of stored; as a result, the operator sees the default `replicas` value rather than 3.

On supported clients/servers, `kubectl apply --validate=strict` or the corresponding server-side field validation option can report **unknown field** instead of ignoring it. However, exact behavior depends on client/server versions, admission, strict/warn/ignore modes, and CRD configuration. When testing, **read back the stored object** to confirm that expected fields remain intact.

If you truly need a map with dynamic keys, **define it as a map with schema-typed values**, rather than allowing an unconstrained object:

```yaml
# Schema excerpt for spec.labelsForWorkload
labelsForWorkload:
  type: object
  additionalProperties:
    type: string
```

For embedded JSON data whose structure is controlled by an external component, Kubernetes offers `x-kubernetes-preserve-unknown-fields: true` for an appropriate subtree. Use it only where necessary: it reduces validation/pruning and can retain malformed data. Do not enable preserving unknown fields across the entire CRD just to avoid writing a schema.

### Structural Schema Is Not Full JSON Schema

Kubernetes OpenAPI schemas have specific rules and extensions such as `x-kubernetes-int-or-string`, `x-kubernetes-embedded-resource`, `x-kubernetes-preserve-unknown-fields`, `x-kubernetes-list-type`, and `x-kubernetes-map-type`. Not every arbitrary JSON Schema construct is accepted by the API Server the way a standalone JSON Schema validator accepts it.

The right approach is to validate the CRD against the **target version's API Server** and inspect conditions/errors instead of assuming a schema is valid just because a YAML linter says "syntax OK".

## 6. Defaulting, Validation, and Differences Between Create and Update

The schema in section 4 specifies `replicas.default: 1`. When a user creates:

```yaml
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: small-widget
  namespace: demo
spec:
  image: nginx:1.27
```

The API Server can present `spec.replicas: 1` via **defaulting**. However, there is an important detail: defaults applied during reads from etcd **are not necessarily written back immediately into stored data**; the value may be persisted when the object is updated. Therefore, do not write controllers assuming every existing object already has defaulted fields on disk. If a value has major business impact, the controller must also interpret missing fields consistently.

`required` and `default` are not synonymous: a field with a default usually does not have to be supplied by the client, whereas a `required` field without a default is rejected if missing. If the schema later adds a required field to an existing version, **existing CRs** may become hard to update or incompatible. It is better to add optional fields with defaults and include a migration phase.

### Distinguishing Three Levels of Validation

| Level | Used For | Example |
|---|---|---|
| **OpenAPI schema** | Types, required, enum, range, structure | `replicas` is an integer from 0 to 10 |
| **CEL in CRD** | Declarative cross-field logic or new-vs-old value checks where supported | `Recreate` mode allows at most replicas <= 1 in the sample API |
| **Validating admission webhook / other policy** | Rules needing data outside the request/schema, org policy integration | Verifying the image registry is approved |

A conversion webhook **is not a validator**. When conversion fails, API operations requiring conversion may also be blocked; do not abuse the conversion mechanism to reject requests for policy reasons.

## 7. CEL Validation: Cross-Field Constraints

If the cluster supports `x-kubernetes-validations` via **Common Expression Language (CEL)**, we can write a simple rule for the `spec` object:

```yaml
# Excerpt attached inside the schema of spec (type: object).
x-kubernetes-validations:
  - rule: "!has(self.mode) || self.mode != 'Recreate' || !has(self.replicas) || self.replicas <= 1"
    message: "Recreate mode allows at most one replica"
```

In this example, the rule blocks a configuration with `mode: Recreate` and `replicas: 3`. `self` refers to the object where the rule is placed; `has(self.replicas)` handles optional fields when no value is present. Test how defaulting interacts with the rule on a **real API Server**, because fields with defaults may already be present at validation time.

Some CEL rules also use `oldSelf` to validate state transitions on UPDATE (for example, disallowing changes to an already-used ID), but they must be designed carefully for create/update, optional fields, and execution cost limits. Do not use CEL to make HTTP calls, query databases, or read another Secret; these are expressions evaluated over available data, not arbitrary code.

**Compatibility note:** Do not insert new CEL rules into production CRDs before checking the Kubernetes version and available cluster features. For older clusters, you need a matching validation strategy and upgrade path.

## 8. Map/List Semantics and Server-Side Apply

The schema also determines how Kubernetes **merges** data when multiple field managers use Server-Side Apply (SSA). A list lacking semantics configuration may be treated as an atomic value, causing an edit to one element to affect the entire list or generate unexpected field ownership conflicts.

Example configuring an endpoint list uniquely identified by `name`:

```yaml
# Schema excerpt under spec.properties.endpoints.
endpoints:
  type: array
  x-kubernetes-list-type: map
  x-kubernetes-list-map-keys:
    - name
  items:
    type: object
    required:
      - name
      - url
    properties:
      name:
        type: string
      url:
        type: string
```

With `x-kubernetes-list-type: map`, the `name` field acts as the key identifying elements, supporting per-element merge/ownership. If a list has **set** semantics (order-independent, unique elements), `x-kubernetes-list-type: set` may be considered where appropriate; if the whole list should be managed as a single unit, `atomic` may make sense. Map objects also support `x-kubernetes-map-type: granular` or `atomic`.

**Choosing list/map semantics is part of the API contract.** Changing it after users are using SSA can alter ownership/merge semantics and cause conflicts. For critical APIs, write tests for two field managers managing different elements concurrently.

## 9. A CRD Can Serve Multiple API Versions

Suppose the Widget API initially releases `v1alpha1`, then adds `v1`. A CRD supports multiple `spec.versions` so clients can upgrade gradually. Two flags are most commonly confused:

| Field | Meaning | Example |
|---|---|---|
| `name` | API version name, used in `apiVersion` | `v1alpha1`, `v1beta1`, `v1` |
| `served: true` | Kubernetes API Server accepts/serves requests at this version | Legacy clients can still call `.../v1alpha1` |
| `served: false` | API endpoint is no longer served for this version | Clients calling the old version fail; does not necessarily delete objects stored in the old version |
| `storage: true` | Version used to **store new/rewritten objects in etcd** | Only **one** version can be the storage version at a time |
| `status.storedVersions` | List of versions that have ever been used for storage and may still have objects stored at those versions | Supports storage migration and retiring old versions |

Conceptual excerpt when two versions share the same field structure:

```yaml
# Excerpt of CRD spec. Each version still needs its own valid schema.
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
            properties:
              image:
                type: string
  - name: v1
    served: true
    storage: false
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
            properties:
              image:
                type: string
conversion:
  strategy: None
```

This is an **excerpt to illustrate version flags**, not a complete CRD to apply. Both versions keep identical schemas purely to clarify the `conversion.strategy: None` case.

### A Version and Storage Diagram

```mermaid
flowchart LR
    C1["Legacy client<br/>v1alpha1"] --> API["kube-apiserver<br/>served: v1alpha1 and v1"]
    C2["New client<br/>v1"] --> API
    API --> Conv["None or Webhook<br/>if version conversion needed"]
    Conv --> Data["etcd<br/>storage version: only one"]
    Data --> Conv
    Conv --> C1
    Conv --> C2
```

**Invariant:** Adding a new version does not automatically create a separate copy of each CR. It remains **one logical object** accessed through different API version representations, with a single configured storage version.

## 10. When to Use `conversion.strategy: None`?

`None` only changes the `apiVersion` string when serving an object across versions; it **does not automatically rename fields or reinterpret data structures**. Therefore, it is suitable when versions have compatible schemas and semantics, such as promoting an API to stable without changing actual fields.

Conceptually safe example:

```yaml
# Same data and schema, two API version representations.
apiVersion: apps.training.example.com/v1alpha1
kind: Widget
spec:
  image: nginx:1.27
```

```yaml
apiVersion: apps.training.example.com/v1
kind: Widget
spec:
  image: nginx:1.27
```

If the old version contains `spec.size` while the new version only understands `spec.replicas`, using `None` **will not turn size into replicas**. When the new schema prunes old fields or defaults differ, objects being read/written may lose information or change meaning. When real representation conversion is needed, use a **conversion webhook** or another proven-safe migration plan.

### Do Not Confuse `served` with `storage`

An API version can remain `served: true` while `storage: false`. Legacy clients can read/write through that version's endpoint; the API Server converts to the storage version as needed. Conversely, switching `storage: true` to v1 **does not automatically rewrite all existing objects in etcd**. That is why `status.storedVersions` can list multiple versions even though only one version currently has `storage: true`.

## 11. When Is a Conversion Webhook Needed?

If Widget v1alpha1 has the structure:

```yaml
apiVersion: apps.training.example.com/v1alpha1
kind: Widget
metadata:
  name: store-front
  namespace: demo
spec:
  size: 3
```

and Widget v1 changes to:

```yaml
apiVersion: apps.training.example.com/v1
kind: Widget
metadata:
  name: store-front
  namespace: demo
spec:
  replicas: 3
```

then the system needs a rule converting **`size ↔ replicas`**. A conversion webhook is an HTTPS endpoint managed by the development/operator team, called by kube-apiserver when an object needs to be converted from its current version to a target version.

Configuration excerpt placed in the CRD's `spec`:

```yaml
conversion:
  strategy: Webhook
  webhook:
    conversionReviewVersions:
      - v1
    clientConfig:
      service:
        namespace: widget-system
        name: widget-conversion
        path: /convert
        port: 443
      caBundle: <base64-encoded-ca-bundle>
```

These fields illustrate the mechanism and are **not yet a runnable configuration**: `caBundle` must be a real base64-encoded CA bundle, the Service and backend must be created, the HTTPS certificate must be valid, schemas for both versions must be complete, and the webhook server must implement the conversion logic.

Minimum requirements:

1. **API Server can reach the Service/backend**: Service, EndpointSlice, readiness, port, TLS, and DNS/routing from the control plane all work.
2. **Valid TLS**: the webhook certificate is trusted by the CA in `caBundle`, SANs match the access hostname, and a certificate rotation process exists.
3. **Compatible ConversionReview versions** with kube-apiserver; the server responds with the same version it received.
4. **HA and low-latency backend**: if the backend has no ready endpoints or is overloaded, many CR operations can time out.
5. **Accurate, lossless conversion logic**: preserves allowed `metadata`, `status`, field semantics, and backward/forward conversion.
6. **Failure independence**: the webhook should not have a circular dependency on the very CRs it converts in order to run; prepare a recovery path if the API fails.

**Difference from admission webhooks:** CRD conversion does not provide an equivalent `failurePolicy: Ignore` switch to skip conversion failures. If an object requires version conversion and the webhook is broken, GET/LIST/WATCH or update operations on CRs can fail. Do not use conversion as a mechanism to intentionally reject invalid data; validation is where policy belongs.

## 12. The ConversionReview Protocol: What Must Be Converted?

The webhook receives a **ConversionReview** containing `request.uid`, `request.desiredAPIVersion`, and `request.objects` (which may include multiple objects). It returns `response.uid` **matching the request UID**, `result.status`, and `convertedObjects` in the **exact same order and count**.

Minimal JSON shape example for a request:

```json
{
  "apiVersion": "apiextensions.k8s.io/v1",
  "kind": "ConversionReview",
  "request": {
    "uid": "request-123",
    "desiredAPIVersion": "apps.training.example.com/v1",
    "objects": [
      {
        "apiVersion": "apps.training.example.com/v1alpha1",
        "kind": "Widget",
        "metadata": {
          "name": "store-front",
          "namespace": "demo",
          "uid": "resource-uid-xyz",
          "resourceVersion": "1001"
        },
        "spec": {
          "size": 3
        }
      }
    ]
  }
}
```

Corresponding response:

```json
{
  "apiVersion": "apiextensions.k8s.io/v1",
  "kind": "ConversionReview",
  "response": {
    "uid": "request-123",
    "result": {
      "status": "Success"
    },
    "convertedObjects": [
      {
        "apiVersion": "apps.training.example.com/v1",
        "kind": "Widget",
        "metadata": {
          "name": "store-front",
          "namespace": "demo",
          "uid": "resource-uid-xyz",
          "resourceVersion": "1001"
        },
        "spec": {
          "replicas": 3
        }
      }
    ]
  }
}
```

This JSON **illustrates the protocol**, not webhook server code or a full dump of a real Kubernetes object. `request.uid` is the UID of the **conversion call**, distinct from `metadata.uid` which is the UID of the custom resource.

Important rules:

- Every returned object must set `apiVersion` to `desiredAPIVersion`, keep the appropriate `kind`, and match the input count and order.
- Do not change `metadata.name`, `namespace`, `uid`, or disallowed metadata fields. A conversion webhook may only change `metadata.labels` and `metadata.annotations` within what Kubernetes permits; other critical values must be preserved.
- Convert `spec` and `status` so semantics are preserved; if v1 introduces new fields not directly expressible in the older version, design a safe round-trip approach (e.g., storing extra data in annotations where acceptable, or avoiding concurrent support if preservation is impossible).
- Do not introduce side effects such as creating Deployments, writing to external databases, or calling resource-creation APIs inside conversion; conversion must be deterministic and repeatable.
- When a genuine error occurs, return `result.status: Failed` with a helpful message, but do not treat conversion errors as a validation mechanism for configuration correctness.

### Testing the Conversion Round-Trip

For each input fixture, compare:

```text
v1alpha1 -> v1 -> v1alpha1
v1       -> v1alpha1 -> v1
```

Verify `metadata`, `spec`, `status`, defaulted fields, nullable/missing fields, and boundary values. When adding/renaming fields could cause data loss, **round-trip tests** matter more than testing only one-way conversion.

## 13. Safe Roadmap for Releasing a New Version

Suppose `v1alpha1` is initially the storage version. To introduce `v1` and eventually retire `v1alpha1`:

1. **Survey current state.** Inspect `spec.versions`, `status.storedVersions`, CR counts, which versions clients/operators use, and related admission policies.
2. **Design schema and conversion.** Determine fields kept, renamed, removed, defaulted, nullable, field ownership, and status transformations. Write bidirectional tests and legacy-data test cases.
3. **Deploy the conversion webhook before it is needed.** Verify Service/TLS/endpoints from the control plane, HA, readiness, and metrics. If only relabeling a version with an identical schema, `None` can be used.
4. **Add `v1` with `served: true`, initially `storage: false`.** Keep `v1alpha1` served. Read the same object through both API versions to verify data and status representations.
5. **Gradually migrate clients and operators to `v1`.** Roll out in waves; monitor errors, latency, old-version call rates, and ensure CRs continue reconciling normally.
6. **Switch the storage version to `v1`.** Only one version has `storage: true`; from then on, **new or rewritten** objects are stored in v1. Existing un-rewritten objects may still be stored in v1alpha1.
7. **Migrate stored objects via a storage version migration process.** Use `StorageVersionMigration` if supported by the cluster, or a controlled read/rewrite process per CR. Do not run a script patching thousands of objects in production without evaluating API/etcd load, SSA field ownership, and operator impact.
8. **Confirm `status.storedVersions` no longer contains the old version.** Do not edit status to hide actual state without proving all objects have been rewritten in the new version.
9. **Stop serving `v1alpha1` via `served: false` after all clients have migrated.** Watch for errors from clients still using the old version; have a plan to temporarily re-enable `served` if unmigrated dependencies appear.
10. **Remove the old version from `spec.versions`** once storage migration is complete and no clients depend on it; only then remove conversion logic for the old version if safe.

```mermaid
flowchart TD
    Start["v1alpha1: served=true, storage=true"] --> Add["Add v1 served=true<br/>storage=false"]
    Add --> Clients["Clients/operators gradually move to v1<br/>test read/write on both versions"]
    Clients --> Switch["v1: storage=true<br/>v1alpha1: storage=false"]
    Switch --> Migrate["Migrate objects stored in old version"]
    Migrate --> Verify{"storedVersions has only v1?<br/>Legacy clients gone?"}
    Verify -->|"No"| Migrate
    Verify -->|"Yes"| Sunset["v1alpha1 served=false<br/>then remove old version"]
```

### Reading `storedVersions` Properly

A status excerpt that may appear:

```yaml
status:
  storedVersions:
    - v1alpha1
    - v1
```

This does not mean **two storage versions are selected simultaneously**. In `spec.versions`, there is still only **one** `storage: true` entry; `status.storedVersions` indicates that objects have been persisted using those versions and the API Server must retain the ability to read/convert them. Changing `storage: true` from an old version to a new one does not automatically migrate old objects. Modify or remove entries in `storedVersions` only after verifying migration is truly complete.

### Do Not Rely on Downgrade as an Undo Button

Changing the storage version or upgrading a CRD/operator can cause legacy clients not to understand new objects. Keep verified snapshots/backups of CRs, CRDs, Secrets, dependencies, and artifacts before making changes. However, restoring an etcd snapshot or downgrading an entire cluster is a **separate DR procedure carrying revision and state-loss risks**, not a routine rollback for CRD errors. The preferred recovery path is usually fixing conversion/schema or rolling forward with compatibility.

## 14. Compatible and Incompatible API Changes

| Schema/API Change | Compatibility | Action Needed |
|---|---|---|
| Adding an optional field with a consistent default | Usually safer | Test old objects, defaulting, and operator logic |
| Adding a required field with no default | Can invalidate existing objects/updates | Data migration and transition period |
| Changing `integer` to `string` | Directly incompatible | New version + verified conversion |
| Renaming `spec.size` to `spec.replicas` | `None` cannot handle this | Bidirectional webhook mapping, avoid data loss |
| Narrowing enum/range | May block existing CRs | Audit data, migrate, then enforce |
| Removing a field still used by clients/operators | Can lose semantics or be pruned | Deprecation, compatibility window, new version |
| Changing a list from atomic to map | Changes SSA ownership/merge semantics | Test apply/conflicts and consider a new version |
| Changing `Namespaced` to `Cluster` | Changes scope and API path, affects RBAC | Usually requires a major migration strategy, not a simple field edit |
| Replacing or deleting a CRD | Can lose all CRs of that type | Backup, check finalizers/owner dependencies, and recovery plan |

### Version Naming Is an API Commitment, Not Just a Sequence Number

`v1alpha1` suggests experimental and subject to change, `v1beta1` suggests an evolved interface not yet fully stable, while `v1` usually implies high compatibility expectations. However, **version labels do not automatically guarantee quality**. Establish a clear deprecation policy, announce version lifecycles, maintain changelogs, test backward compatibility, and monitor old clients before sunsetting an endpoint.

## 15. The `status` Subresource and Controller Lifecycle

The CRD in section 4 declares:

```yaml
subresources:
  status: {}
```

This creates the `/status` API subresource. With the status subresource enabled, writes to the main object path target `spec`; `status` is updated separately via `/status`. A controller typically:

1. Watches `Widget`, retrieving `metadata.generation` and `spec`.
2. Reconciles the corresponding Deployment/Service against the desired state.
3. Observes `readyReplicas`, error conditions, and dependent resources.
4. Writes `status.readyReplicas`, `status.conditions`, and `status.observedGeneration` if permitted by the schema.

If you want to add `status.conditions` or `observedGeneration`, the schema must fully describe those fields before the controller starts writing them. Otherwise, pruning or validation may prevent status from being preserved as expected.

Do not confuse a **conversion webhook** with a controller: conversion must reshape the object across API versions; the controller decides which actual resources to create. Never let a conversion webhook run reconciliation or create Deployments, to avoid unexpected side effects during a read-only CR command.

## 16. RBAC, Admission, and Security of CRDs

A CRD is a cluster-scoped resource. Creating/modifying/deleting a CRD requires higher privileges than creating a namespaced CR. Once the CRD is registered, RBAC for Widget references the new API group and resource, not Deployment's `apiGroups: ["apps"]`.

Illustrative Role in namespace `demo` for users allowed to read and edit Widgets:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: widget-editor
  namespace: demo
rules:
  - apiGroups:
      - apps.training.example.com
    resources:
      - widgets
    verbs:
      - get
      - list
      - watch
      - create
      - update
      - patch
```

For a controller that needs to update status, grant **separate** permissions for `widgets/status` (typically `get`, `update`, `patch`) and bind them via the appropriate ServiceAccount/RoleBinding. Do not grant permission to modify CRDs, Secrets, or cluster-admin to everyone allowed to edit `spec.replicas`.

Check authorization for the current identity:

```bash
kubectl auth can-i get widgets.apps.training.example.com -n demo
kubectl auth can-i create widgets.apps.training.example.com -n demo
kubectl auth can-i update widgets.apps.training.example.com/status -n demo
kubectl auth can-i update customresourcedefinitions.apiextensions.k8s.io
```

A `yes` from `kubectl auth can-i` indicates current authorization permits that check, but does not guarantee schema, admission webhooks, conversion, and the controller are all healthy. Admission policies/PSS applied to related resources can still block operations.

**Do not store raw secrets in custom resources** just because you can add a `spec.password` field. CRDs/CRs can appear in API dumps, audits, logs, and etcd backups. Design fields referencing Secrets within the namespace, restrict RBAC, evaluate cross-namespace access per policy, and avoid leaking sensitive values in status or error messages.

## 17. Procedures for Inspecting and Reading CRD Status

The following commands are for an authorized cluster and do not modify objects unless you actively apply a manifest:

```bash
kubectl config current-context
kubectl version

# Inspect registered custom resource type.
kubectl get crd widgets.apps.training.example.com
kubectl describe crd widgets.apps.training.example.com
kubectl get crd widgets.apps.training.example.com -o yaml

# Inspect group/version/resource and OpenAPI discovery info.
kubectl api-resources --api-group=apps.training.example.com
kubectl explain widget.spec --api-version=apps.training.example.com/v1

# View CRs in an authorized namespace.
kubectl get widgets -n demo
kubectl get widgets -n demo -o yaml
```

The final commands succeed only if the CRD and namespace exist, the version has `served: true`, and RBAC permits access. `kubectl explain` relies on the schema/discovery API and does not prove a controller is deployed or reconciling.

To inspect served versions and previously stored versions:

```bash
kubectl get crd widgets.apps.training.example.com \
  -o jsonpath='{range .spec.versions[*]}{.name}{" served="}{.served}{" storage="}{.storage}{"\n"}{end}'

kubectl get crd widgets.apps.training.example.com \
  -o jsonpath='{.status.storedVersions}{"\n"}'
```

With a CRD serving two versions, you can read the same object via each API path (these are **example paths**):

```bash
kubectl get --raw \
  '/apis/apps.training.example.com/v1alpha1/namespaces/demo/widgets/store-front'

kubectl get --raw \
  '/apis/apps.training.example.com/v1/namespaces/demo/widgets/store-front'
```

Compare schema/field values between the two outputs. If `v1alpha1` is no longer served, an error from the old endpoint is normal behavior; do not conclude the resource was deleted just because it cannot be read through a sunset version.

## 18. Diagnosing Schema and Conversion Errors

| Symptom | Common Cause | Next Inspection Step |
|---|---|---|
| `no matches for kind "Widget"` | CRD missing/not Established, wrong group/version, or discovery cache | `get crd`, `api-resources`, `status.conditions`, `apiVersion` |
| CR valid locally but API returns type/enum error | Schema differs from assumptions or missing required field | Inspect `spec.versions[].schema`, API errors, and manifest |
| Field present in YAML disappears when read back | Unknown field pruning, field missing from schema, wrong conversion | `--validate=strict`, read stored CR, check every version's schema |
| `unknown field` on strict apply | Misspelled field or API version does not yet declare it | Fix field name/schema; do not unconditionally disable validation |
| `failed calling webhook` when reading custom resource | Conversion webhook/backend/TLS/network failure during version conversion | Distinguish conversion error from admission; check CRD `spec.conversion`, Service/EndpointSlice/logs |
| Same CR returns different values across two versions | Asymmetric conversion, differing defaults/pruning, or semantics | Round-trip test, check both version schemas, status |
| Changed `storage: true` but `storedVersions` still lists old version | Existing objects have not been rewritten/migrated | StorageVersionMigration workflow and verification |
| Removing old version rejected | Old version still in `status.storedVersions` or dependencies remain | Complete migration; do not patch status to mask the error |
| `Forbidden` when creating/updating Widget | Missing RBAC for the new API group or subresource | `kubectl auth can-i`, Role/RoleBinding in correct namespace |
| Widget created successfully but no Deployment | Controller/operator missing, reconcile error, or insufficient permissions | Operator logs/Events/status, Deployment RBAC and ownerRef |
| `status` does not update | `status` subresource not enabled, missing RBAC, or schema prunes field | CRD subresources, controller logs, `widgets/status` RBAC |
| GET/LIST Widget times out after webhook upgrade | Conversion backend lost endpoints, expired TLS, or circular dependency | Service, EndpointSlice, certs, control-plane networking, and webhook rollback |

### A Quick Error Classification Example

If `kubectl apply` creating a Widget fails with:

```text
The Widget "store-front" is invalid:
spec.replicas: Invalid value: 50: must be less than or equal to 10
```

this is **schema validation**; scaling actual replicas is unrelated to the scheduler because the CR was not accepted. Conversely, if the Widget is stored successfully but the Deployment created by the operator has a Pending Pod, switch to diagnosing scheduling/Node/PVC rather than continuing to edit the CRD just because the Pod is not running.

## 19. Safe Lab: From Schema to Version Migration in Staging

**Prerequisites:** A dedicated test cluster/namespace, permission to create CRDs (cluster-scoped), no group/kind/resource collisions with other environments, a way to clean up data, and permission to read logs. Filenames are examples only; this lesson does not create manifests outside the knowledge Markdown file being written.

### Part A — Schema Testing

1. Create `widget-crd.yaml` from the complete CRD in section 4 and apply it to the **lab cluster**.
2. Verify CRD `Established=True` and API discovery shows `widgets`.
3. Create namespace `demo` if it does not exist and is permitted.
4. Run server-side dry-run with `widget-valid.yaml` and `widget-invalid.yaml` from section 4.
5. Create a valid Widget, read back `spec.replicas` and `spec.mode`, and verify defaulting and stored values.
6. Try adding `spec.replicaz` and use `--validate=strict`; compare the response with reading back the object rather than relying only on the exit code.
7. Verify that creating a Widget **does not automatically create a Deployment** when no operator is installed.

```bash
# Run only in a lab cluster; files are prepared by the learner.
kubectl apply -f widget-crd.yaml
kubectl get crd widgets.apps.training.example.com
kubectl api-resources --api-group=apps.training.example.com

kubectl apply --dry-run=server --validate=strict -f widget-valid.yaml
kubectl apply --dry-run=server --validate=strict -f widget-invalid.yaml
```

### Part B — Validation and Status Checks

Extend the CRD with the CEL rule from section 7 if the cluster supports it, verifying that `Recreate` with `replicas: 1` is accepted and `Recreate` with `replicas: 3` is rejected. If adding `status.conditions`, declare its schema first. Verify that a Role for Widget creators **does not automatically grant** permission to update `widgets/status` if only granted on `widgets`.

### Part C — Rehearsing Versioning in Staging

1. Clone the CRD/CR into an **isolated staging cluster** or keep the lab free of production data.
2. Change the example to two versions sharing the same schema, test `conversion: None`, and read one object via both URLs.
3. Record `spec.versions` and `status.storedVersions`; switch the storage version once you understand why old objects are not automatically rewritten.
4. Simulate renaming `size` → `replicas` with a **real conversion webhook server**, including TLS, Service, and bidirectional tests. Do not apply a webhook config pointing to a nonexistent Service: that can break CR requests.
5. Verify migration/recovery, clients still using the old version, and API errors before testing `served: false`.
6. Document a compatibility rollback scenario instead of deleting the CRD to "reset".

**Cleanup:** Only delete lab resources and only after confirming no data needs to be kept. Deleting a CRD can delete **all custom resource instances of that type in the cluster**, across all namespaces, so do not run it in shared or production environments. Deleting a test namespace can also trigger controllers/finalizers; inspect dependencies before cleaning up.

## 20. Runbook for Releasing CRD/Operator Changes in Real Environments

An API extension change affects GitOps, clients, and controllers alike. Before rollout, prepare:

1. **Inventory and compatibility:** list CRD versions, `storedVersions`, CR counts by namespace, operator release, GitOps manifests, CRD conversion/admission webhooks, and active clients.
2. **State backup:** preserve the previous CRD version, back up necessary CRs/Secrets, Git commit/chart/image digest, and API restore procedure; verify etcd snapshot capability if the change scope is large and the platform permits it.
3. **Schema tests:** invalid type/required/enum, unknown fields, defaults, CEL, SSA ownership, and API server-side dry-run.
4. **Conversion tests:** both directions, metadata/status, round-trip, races with updates, legacy objects missing fields, full object migration, and TLS/timeout failures.
5. **Webhook availability:** multiple replicas if needed, readiness, Service/EndpointSlice, certificate rotation, network path from kube-apiserver to backend, latency/error monitoring.
6. **Phased deployment:** deploy webhook first, enable new served version, migrate clients/operators, switch storage, run storage migration, verify, then sunset old version.
7. **Observation and stop criteria:** HTTP 4xx validation vs 5xx conversion, webhook latency, CR reconciliation failures, resourceVersion conflicts, Pod/Deployment availability, and service SLO impact.
8. **Recovery:** if the new version has bugs, prefer keeping both versions served and fixing the converter/schema; do not delete the CRD or manually edit `status.storedVersions` if migration is incomplete.

### Impact-Based Alerting

Useful signals include:

- Request failure rate and p95/p99 latency for API group `apps.training.example.com`, split by verb/resource/version when metrics carry those labels.
- Errors or timeouts when the API Server calls the conversion webhook, endpoint/TLS status, and object conversion duration.
- Count of CRs where the operator has not reconciled to `observedGeneration`, CRs with `Degraded` condition, or related Deployments lacking Available replicas.
- Trend of clients calling the old version before `served: false`; audit logs can be used if permitted and sufficient data exists.
- Backup status, remaining versions in `storedVersions`, and storage migration progress.

Do not assume every cluster exports the exact same metric names for conversion webhooks. Check control-plane metrics, operator instrumentation, and auditing per platform; a metric with no data **does not equal zero**.

## 21. Common Misconceptions

| Misconception | What to Remember Instead |
|---|---|
| "CRDs create workloads as soon as a CR is applied." | CRDs create the API; a **controller/operator** must reconcile to generate Deployments/Services. |
| "Valid YAML means a valid CR." | Requires schema validation, CEL/admission, version, and RBAC permissions. |
| "Unknown fields are always preserved." | Pruning or field validation can drop or reject undeclared fields. |
| "Defaults are always written immediately to etcd." | Defaults on the read path may only be presented; persisted on update per API mechanics. |
| "Conversion webhooks are used to deny bad data." | Conversion changes version representations; policy/validation belongs at the right layer. |
| "`strategy: None` automatically renames fields." | `None` only changes `apiVersion`; it does not map `size` to `replicas`. |
| "Adding a new served version copies the data." | Both API versions refer to the same logical object, stored at the storage version. |
| "Switching the storage flag rewrites all old CRs automatically." | Old objects keep their old encoding until rewritten or migrated via storage migration. |
| "Two entries in `storedVersions` means two versions have `storage=true`." | Only one version has `storage: true` at a time. |
| "An expired webhook TLS cert only affects writes." | Conversion can be called on reads/lists/watches too, so errors can spread to many operations. |
| "Just remove the old API version from the CRD." | Must migrate clients and stored objects and inspect `storedVersions` first. |
| "Deleting and recreating a CRD does not lose data." | Deleting a CRD can delete all CR instances of that type; very high risk. |
| "RBAC for `apps` also permits Widgets in `apps.training.example.com`." | Those are **two different API groups** and require separate permissions. |
| "`kubectl get widget` succeeding proves the operator works." | The API can store CRs fine while the controller is not reconciling or lacks permissions. |

## 22. Self-Check Questions

**1.** CRD `widgets.apps.training.example.com` has `spec.versions[].name: v1`. What is the correct `apiVersion` in a CR?  
**Answer:** `apps.training.example.com/v1`. `apiextensions.k8s.io/v1` belongs to the CRD object itself, not to Widget.

**2.** A Widget is applied with `spec.replicaz: 3`, while the schema only defines `spec.replicas` with default 1. Why does the operator see `replicas = 1`?  
**Answer:** `replicaz` is an unknown field and may be pruned; `replicas` is missing so defaulting sets it to 1. Enable strict field validation and read back the stored object.

**3.** A CRD has two versions `v1alpha1` and `v1`, both `served: true`, and `v1` has `storage: true`. Are existing objects guaranteed to be stored as v1?  
**Answer:** No. Changing the storage flag does not rewrite existing objects automatically. Stored objects must be migrated and `status.storedVersions` checked.

**4.** Previously `spec.size: 3`, and the new version uses `spec.replicas: 3`. Can `conversion.strategy: None` be used?  
**Answer:** No, if you want to preserve the meaning of the renamed field. A conversion webhook or a verified migration plan is needed.

**5.** The conversion webhook has a Running Pod, yet GET Widget v1 still times out. What should be checked?  
**Answer:** Service/EndpointSlice readiness, port, TLS CA/SAN, certificate expiration, network path from kube-apiserver to webhook, ConversionReview response, and backend logs/metrics. A Running Pod does not prove the webhook is reachable and working.

**6.** Why should an old version not be set to `served: false` immediately after a new version is added?  
**Answer:** Old clients/operators/GitOps may still call the old endpoint, and data may not be migrated yet. A concurrent serving window and usage observation are required before sunsetting.

**7.** A controller has a Role for `widgets`, but updating `widgets/status` fails with `Forbidden`. Does this make sense?  
**Answer:** Yes. When a CRD enables the status subresource, permissions on `widgets/status` are a separate subresource and must be granted explicitly.

**8.** Why shouldn't you delete a CRD to fix a broken conversion webhook?  
**Answer:** Deleting a CRD can delete all CR instances, losing the operator's orchestration state. Restore the backend/TLS or fix conversion configuration safely first.

**9.** A team uses SSA so two field managers update different endpoints in `spec.endpoints`. Why does the schema's listType matter?  
**Answer:** It determines whether the list is merged/owned per element or as a single atomic value. A map list with key `name` enables per-element management where appropriate.

## 23. Operational Takeaways

- **CRD = extended API contract; CR = declarative data; operator = orchestration loop.** All three are needed to run a custom workload by desired state.
- **Schemas must have clear types and semantics.** Required/enum/range/default, structural schema, pruning, CEL, and list/map semantics help prevent misconfigurations and unexpected SSA behavior.
- **`served` is the version clients call; `storage` is the version used to persist data.** Only one active storage version exists, while `storedVersions` can contain multiple historical versions.
- **`None` is only appropriate when representations are compatible.** When schemas rename or alter field meanings, a conversion webhook must safely convert spec, status, and required metadata.
- **Switching storage does not automatically migrate old data.** You need a concurrent window, storage migration, verification, and properly ordered sunsetting of old versions.
- **Webhooks are critical control-plane dependencies.** TLS/network/readiness failures can block CR APIs; require monitoring, HA, recovery testing, and least privilege.
- **Never delete a CRD to fix versioning errors.** Preserve CR data and verify the impact of changes on the operator, Deployment, Service, and application SLOs.

### Official References

- [Kubernetes — Extend the Kubernetes API with CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/)
- [Kubernetes — Versions in CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/)
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [Kubernetes — API concepts and server-side field validation](https://kubernetes.io/docs/reference/using-api/api-concepts/)
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes — Admission controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
