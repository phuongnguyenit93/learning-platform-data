# Discovering Cluster-Supported Resources, Schemas, and API Versions

A Kubernetes manifest is meaningful only when **the target cluster's API server recognizes the resource type, API version, and field structure you declare**. For example, `Deployment` uses `apiVersion: apps/v1` and `kind: Deployment`, whereas `Service` uses `apiVersion: v1` and `kind: Service`. Meanwhile, an operator's Custom Resource may use another group/version and **exists only after the corresponding extension is installed in the cluster**.

In the **API and Objects** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, API discovery is a foundational skill for deploying, updating, monitoring, and troubleshooting Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling using the **desired state** model. Instead of grabbing YAML from the internet and trial-and-erroring until it runs, operators must know how to **ask the cluster itself**: "Which resources exist?", "Which API versions do they support?", "Does this field match the schema?", and "Am I authorized to perform this action?".

**After this lesson, you will be able to:**

- Use `kubectl api-resources` and `kubectl api-versions` to discover resources, groups, scopes, and versions advertised by the API server.
- Distinguish `apiVersion`, `kind`, resource name (usually plural), API group, and namespace/cluster scope.
- Use `kubectl explain` and discovery/OpenAPI endpoints to inspect schemas instead of guessing fields.
- Distinguish an API that is **discoverable**, **served**, **schema-valid**, and **authorized/capable** of running an actual workload.
- Validate manifests with server-side dry-run, and resolve `no matches for kind`, unknown field, RBAC permission, and cross-cluster differences.

## 1. API Discovery Mechanism in Kubernetes

Kubernetes stores and manages resources through **kube-apiserver**. Clients like `kubectl` do not need a hardcoded list of resource types for every cluster; they query the API server via *discovery* endpoints. As a result, when a cluster adds a CustomResourceDefinition (CRD) or an extension API, clients can recognize the new resource.

```mermaid
flowchart LR
    U["Operator"] --> K["kubectl"]
    K --> D["Discovery API: /api and /apis"]
    D --> G["Group / Version / Resource / Scope"]
    K --> O["OpenAPI schema"]
    O --> F["Fields, types, descriptions, constraints"]
    K --> R["Submit manifest or request"]
    R --> A["Authentication / Authorization / Admission / Validation"]
    A --> S["Resource stored and reconciled"]
```

These are **distinct** tasks:

| Question | Primary Source of Truth | Do Not Infer |
| --- | --- | --- |
| Does the cluster advertise the `deployments` resource? | Discovery, `kubectl api-resources` | Does not prove you have permission to create Deployments |
| Is group/version `apps/v1` advertised? | `kubectl api-versions`, `/apis/apps/v1` | Does not mean every old manifest for that version is valid |
| What type is field `spec.strategy`? | OpenAPI, `kubectl explain` | Does not mean every value passes admission policies |
| Am I allowed to create a Deployment? | RBAC and `kubectl auth can-i` | Does not mean quotas, policies, or image pulls will succeed |
| Will the server accept the manifest? | Server-side dry-run or live request | Does not prove Pods are scheduled, running, and Ready |

**The source of truth to query is the exact cluster/context you are deploying to.** Two clusters can differ in Kubernetes version, CRDs, admission policies, or disabled APIs. An online article or command output from another test environment is insufficient to prove the current cluster has that API.

## 2. Understanding Group, Version, Kind, and Resource

A Kubernetes object typically declares:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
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
```

This is a syntax illustration. The `demo` namespace must genuinely exist along with appropriate permissions/policies before deployment.

| Component | In Example | Meaning |
| --- | --- | --- |
| **API group** | `apps` | API group containing the Deployment resource |
| **Version** | `v1` | API representation version within the group |
| **`apiVersion`** | `apps/v1` | Combined group and version requested by the manifest |
| **`kind`** | `Deployment` | Object type in the API, singular and capitalized by convention |
| **Resource name** | `deployments` | Plural collection name; used in REST paths and typically with `kubectl get` |
| **Short name** | `deploy` | Convenience alias advertised by the API; not a required manifest element |
| **Scope** | Namespaced | Deployment lives inside a namespace |
| **Object name** | `web` | Instance name in the namespace, written in `metadata.name` |

### 2.1. The Core API Group Has Special Notation

Resources belonging to the **core/legacy group** such as Pod, Service, ConfigMap, and Secret use **`apiVersion: v1`**, *not* `core/v1`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

The core group's API path is `/api/v1`; named API groups live at `/apis/<group>/<version>`, such as `/apis/apps/v1`.

### 2.2. Commonly Used Groups

| Kind | Common `apiVersion` | Typical Scope | Operational Context |
| --- | --- | --- | --- |
| Pod, Service, ConfigMap, Secret, PersistentVolumeClaim | `v1` | Namespace | Core workloads, networking, config, and volume claims |
| Namespace, Node, PersistentVolume | `v1` | Cluster | Logical partitioning, node capacity, cluster-wide volumes |
| Deployment, ReplicaSet, StatefulSet, DaemonSet | `apps/v1` | Namespace | Replica orchestration, updates, and workload distribution |
| Job, CronJob | `batch/v1` | Namespace | Batch and scheduled tasks |
| Ingress, NetworkPolicy | `networking.k8s.io/v1` | Namespace | HTTP/HTTPS routing and connection control |
| HorizontalPodAutoscaler | `autoscaling/v2` | Namespace | Scaling replicas based on metrics |
| Role, RoleBinding | `rbac.authorization.k8s.io/v1` | Namespace | Granting permissions within a namespace |
| ClusterRole, ClusterRoleBinding | `rbac.authorization.k8s.io/v1` | Cluster | Granting cluster-wide permissions or bindings |
| StorageClass | `storage.k8s.io/v1` | Cluster | Declaring storage provisioning classes |
| CustomResourceDefinition | `apiextensions.k8s.io/v1` | Cluster | Registering extended resource types |

These are **common examples**, not a guarantee that every version above is available on every cluster. Use the target cluster's discovery to confirm.

### 2.3. Namespaced and Cluster-Scoped

- For **namespaced** resources, object identity is distinguished by **namespace + name**. `kubectl -n team-a get deployments` looks only for Deployments in `team-a`.
- **Cluster-scoped** resources do not belong to a namespace, such as Node and Namespace. Do not place `metadata.namespace` in a Node manifest.
- A name can repeat across different namespaces; do not assume `-A` applies to every resource.

## 3. Verifying You Are Querying the Right Cluster

Before discovering APIs, inspect your connection context:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl version
```

`kubectl version` reports client/server versions if reachable; it **does not replace** discovery because a cluster may install CRDs or enable/disable APIs independently of the base Kubernetes version. The discovery and schema commands below are **read-only** by default; however, results still depend on your identity and API server access rights.

When working across multiple clusters (development, staging, production), note your context before every mutating operation. If you cannot reach the API server, fix kubeconfig, DNS, TLS, or credentials before concluding an API is missing.

## 4. Listing Resources with `kubectl api-resources`

### 4.1. Discovering All Advertised Resources

```bash
kubectl api-resources
```

Output tables typically contain columns like:

```text
NAME           SHORTNAMES   APIVERSION   NAMESPACED   KIND
pods           po           v1           true         Pod
services       svc          v1           true         Service
deployments    deploy       apps/v1      true         Deployment
nodes          no           v1           false        Node
```

These lines are **illustrative output only**; actual lists, short names, and order come from the cluster you query. Column meanings:

| Column | Used to Answer |
| --- | --- |
| `NAME` | Resource collection name used with `kubectl get`, e.g., `deployments` |
| `SHORTNAMES` | Advertised aliases (if any), such as `deploy` and `po` |
| `APIVERSION` | Group/version advertised by discovery for the resource |
| `NAMESPACED` | `true` if the resource is namespaced, `false` if cluster-scoped |
| `KIND` | `kind` value for manifests and API objects |

### 4.2. Filtering by Group, Scope, and Verb

```bash
# Resources only in the apps API group
kubectl api-resources --api-group=apps

# Namespaced resources
kubectl api-resources --namespaced=true

# Cluster-scoped resources
kubectl api-resources --namespaced=false

# Resources advertising support for the list verb
kubectl api-resources --verbs=list

# View verbs, categories, and additional discovery info
kubectl api-resources -o wide
```

These flags **filter by API description**, not by the user's RBAC permissions. For example, `deployments` may appear in the list while `kubectl get deployments -A` still returns `Forbidden` if the account lacks the corresponding `list` permission.

### 4.3. Selecting the Right Resource When Names Are Ambiguous

In clusters with CRDs, Kind names or short names may overlap across API groups. Qualify the group explicitly when needed, for instance:

```bash
kubectl api-resources --api-group=apps
kubectl get deployments.apps -n default
```

`deployments.apps` specifies the `deployments` resource of the `apps` group. This syntax avoids relying on alias/short name guesswork. If the real resource belongs to another extension, substitute the group returned by discovery.

**Missing resources in the table** can happen because a CRD/APIService is not installed, the API version is not served, or discovery failed. Check context, reachability, and API endpoints before editing manifests.

## 5. Finding Cluster-Supported Groups/Versions

### 5.1. Using `kubectl api-versions`

```bash
kubectl api-versions
```

Output lists advertised **group/version** pairs, which might include:

```text
v1
apps/v1
batch/v1
networking.k8s.io/v1
rbac.authorization.k8s.io/v1
```

This is an example, not guaranteed output. Verify the exact version needed before applying manifests—for instance, whether `autoscaling/v2` appears in the target cluster's list.

### 5.2. Reading Discovery Endpoints Directly

`kubectl get --raw` calls an API path using connection and authentication details from your current kubeconfig:

```bash
# Discover core group
kubectl get --raw /api
kubectl get --raw /api/v1

# Discover named groups
kubectl get --raw /apis
kubectl get --raw /apis/apps/v1
```

In a group's discovery response, you typically see advertised versions and `preferredVersion`. In a group/version response, the `resources` field describes resources, `kind`, `namespaced`, and API verbs like `get`, `list`, `create` (depending on resource type).

If `jq` is installed locally, you can filter resources from `/apis/apps/v1` output to avoid reading raw JSON in full:

```bash
kubectl get --raw /apis/apps/v1 \
  | jq -r '.resources[] | [.name, .kind, (.namespaced | tostring)] | @tsv'
```

`jq` here is an **optional** utility, not a Kubernetes requirement. Special entries with paths like `deployments/status` or `deployments/scale` represent *subresources*, not standalone Kinds to declare like Deployment.

### 5.3. Preferred, Served, and Storage Versions Differ

| Concept | Interpretation |
| --- | --- |
| **Preferred version** | Group version recommended by discovery for clients to pick by default |
| **Served version** | Version the API server **accepts and returns** requests on for that path; use only when actually served by the cluster |
| **Storage version** | Internal representation version when persisting resources to storage; does not have to match the `apiVersion` submitted by users |
| **Deprecated version** | Version that may still be served yet is scheduled for replacement/removal; watch for warnings |
| **Removed/disabled version** | Version no longer served by the target cluster's API server; manifests using it will fail to map to the desired API |

For **CRDs**, `spec.versions[]` contains `served` and `storage` flags; `status.storedVersions` shows storage versions associated with persisted data. When changing versions and conversion setups, a **storage version migration** procedure may be required. Never treat changing the `apiVersion` string in YAML as migrating stored data.

**Important:** `v1`, `v1beta1`, and `v1alpha1` in version names denote API stability tiers per Kubernetes conventions, not application version numbers or the running Kubernetes release. Do not assume a specific API is supported solely from its naming pattern.

## 6. Inspecting Schemas and Field Descriptions with `kubectl explain`

### 6.1. Start from Kind and Drill Down Level by Level

`kubectl explain` uses API schema metadata (OpenAPI) fetched by `kubectl` from the cluster:

```bash
# Deployment Kind and top-level field list
kubectl explain deployment

# Deployment spec
kubectl explain deployment.spec

# A nested field
kubectl explain deployment.spec.strategy

# Pod template and containers
kubectl explain deployment.spec.template.spec.containers
```

Output typically provides descriptions, data types (string, integer, object, array...), child fields, and sometimes required flags. For example, on Deployment:

- `spec.replicas` is the desired replica count.
- `spec.selector` selects Pods belonging to the Deployment and must match Pod template labels.
- `spec.template` describes the Pods to be created.
- `spec.strategy` describes how Pods are updated.

**Not all business values/constraints appear completely in `explain` descriptions.** Some rules depend on server-side validation, admission webhooks, feature gates, or controllers.

### 6.2. Specify API Version to Avoid Misinterpretation

```bash
kubectl explain deployment.spec --api-version=apps/v1
kubectl explain service.spec.ports --api-version=v1
kubectl explain horizontalpodautoscaler.spec --api-version=autoscaling/v2
```

If the last command fails because the resource/schema is not found, check discovery and which HPA versions the cluster actually serves first. **Do not use the `autoscaling/v2` schema to validate an `autoscaling/v1` manifest**: metric representations and fields differ between versions.

To inspect an entire nested tree deeply, add `--recursive`:

```bash
kubectl explain deployment.spec --api-version=apps/v1 --recursive
```

Recursive output can be lengthy; query specific paths to verify key fields during exercises. For CRDs, field visibility depends on whether the CRD/extension publishes a tool-compatible schema.

### 6.3. OpenAPI Endpoints Help When Deep Inspection Is Needed

The API server publishes OpenAPI schema documents. On supporting clusters, you can discover OpenAPI v3 documents via:

```bash
kubectl get --raw /openapi/v3
```

The response lists paths to documents by group/version; clients can fetch corresponding documents to inspect detailed schemas. Some older environments/tools use the OpenAPI v2 endpoint:

```bash
kubectl get --raw /openapi/v2
```

OpenAPI payloads can be very large. Normally, `kubectl explain` suffices for looking up fields; use OpenAPI when building manifest generation/validation tools or diagnosing schema metadata. OpenAPI describes advertised resources and **does not replace** authorization/admission in live requests.

## 7. Validating Manifests on the Server Without Persisting Resources

After identifying the API group/version and schema, the next step is asking the API server whether it accepts your planned declaration.

### 7.1. Illustrative Manifest

Save the following as `schema-check.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: schema-review-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: schema-review-demo
  template:
    metadata:
      labels:
        app: schema-review-demo
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
```

Leave namespace out of the file so you can select it via `-n`. The example uses `default`, though if your organization assigns a dedicated namespace, replace `default` with a namespace you are allowed to use.

### 7.2. Two-Tier Validation

```bash
# Client-side schema check; may need to fetch OpenAPI metadata
kubectl -n default apply --dry-run=client -f schema-check.yaml

# Send dry-run request to API server without storing the Deployment
kubectl -n default apply --dry-run=server -f schema-check.yaml
```

| Mode | Effect | Limitations |
| --- | --- | --- |
| `--dry-run=client` | Prepares and checks operation client-side without creating server objects | Does not fully check cluster admission/policies |
| `--dry-run=server` | Asks API server to run validation, authentication/authorization, and admission in dry-run mode; **does not persist object to cluster** | Can be denied if lacking permissions or if a webhook rejects dry-run; does not run scheduler, image pull, or app probes |

If client dry-run succeeds while the server returns `Forbidden`, do not conclude the manifest schema is wrong: the user may lack `create`/`patch` or be blocked by policy. If the server reports invalid fields, check the exact schema for that group/version and fix the manifest.

**Distinguish validation from readiness:** server-side dry-run only verifies the request at the API/admission layer. It does not prove the image exists, the Pod can be scheduled, nodes have enough capacity, volumes mount, or Services have Ready endpoints.

### 7.3. Checking Misspelled Fields

Suppose you make a typo in a Deployment:

```yaml
spec:
  replica: 3   # wrong: Deployment uses "replicas"
```

A tool may flag `replica` as unrecognized or drop it depending on validation mode and server configuration. How to resolve:

1. Confirm `apiVersion` and `kind` via `kubectl api-resources`.
2. Run `kubectl explain deployment.spec --api-version=apps/v1`.
3. Change `replica` to `replicas` and re-check with `--dry-run=server`, preferring strict field validation when supported by cluster/`kubectl`.

**Do not rely on the absence of an error message** to assume every field was applied. Where supported by the server, pass `--validate=strict` to enforce strict checking of declared fields:

```bash
kubectl -n default apply --dry-run=server \
  --validate=strict -f schema-check.yaml
```

Strictness and error reporting depend on client/server versions and server-side field validation support. For CRDs, inspect the schema published by the CRD and related policies/admission.

## 8. Exploring CRDs and API Extensions

**CustomResourceDefinition (CRD)** allows registering new resource types. For example, a certificate-management operator may define `kind: Certificate` with `apiVersion: cert-manager.io/v1`. Core Kubernetes does **not include** every operator's CRDs by default.

If the cluster has that extension installed and you have discovery permissions:

```bash
# Find resources in the extension group
kubectl api-resources --api-group=cert-manager.io

# List served group/versions
kubectl api-versions

# Inspect schema of Kind in an available group/version
kubectl explain certificates.spec --api-version=cert-manager.io/v1
```

If permitted to read CRDs, you can inspect metadata and declared versions:

```bash
kubectl get crd
kubectl get crd certificates.cert-manager.io \
  -o jsonpath='{.spec.group}{"\n"}{range .spec.versions[*]}{.name}{" served="}{.served}{" storage="}{.storage}{"\n"}{end}'
```

The example above applies **only if** the `certificates.cert-manager.io` CRD exists. Never install operators or CRDs on a production cluster just to test commands. For any other real CRD, substitute the resource/group names obtained from discovery.

### How Do CRDs Differ from Built-In API Servers?

- CRDs extend the API by registering resources and schemas; an independent controller/operator normally implements actual reconciliation behavior.
- An extension can also use an **aggregated API server** registered via `APIService` instead of a CRD. Discovery can list resources from both mechanisms.
- A resource appearing in discovery **does not guarantee** its corresponding operator/controller is healthy. Requests may be accepted by the API yet status never converges; observe controllers and events.

## 9. Common Errors and How to Isolate Them

| Message/Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `no matches for kind "..." in version "..."` | Wrong `apiVersion`/`kind`; missing CRD; API version not served; discovery error | `kubectl api-resources`, `kubectl api-versions`, `kubectl get --raw /apis` |
| `the server could not find the requested resource` | Wrong API path, unserved group/version, or unavailable extension | Check discovery URLs and related extension/APIService |
| `unknown field "spec...."` | Misspelled field or field absent in declared version | `kubectl explain ... --api-version=...`, OpenAPI, and server dry-run |
| `strict decoding error` | Server rejects one or more fields | Locate offending field path and compare with right version's schema |
| `Forbidden` | RBAC or policy denied the request | `kubectl auth can-i`, namespace, Events/server response |
| `Unauthorized` | Credentials or API authentication failed | Kubeconfig, token, certificate, credential expiration |
| `resource mapping not found` | Client cannot map Kind/group/version to resource via discovery | Verify API is served, CRD is installed, and discovery works |
| API appears in `api-resources` yet `get` is denied | Discovery and resource access permissions are separate layers | Check `kubectl auth can-i get/list ...` and RBAC |
| Old API version vanishes after cluster upgrade | Version removed from service or extension changed | Check current APIs, deprecated/removed roadmap, migrate manifests and data |
| `kubectl explain` lacks CRD fields | CRD does not provide detailed schema for those fields, or client/schema endpoint is limited | Check CRD schema/OpenAPI and operator docs |

### 9.1. RBAC Is Not the Same as API Support

Suppose `kubectl api-resources` shows `secrets` is a namespaced resource, yet:

```bash
kubectl auth can-i list secrets -n default
kubectl auth can-i create deployments.apps -n default
```

returns `no` because the current identity is not authorized. Having a resource listed in discovery grants zero data access permissions. Never use `cluster-admin` to "work around" mistakes in testing workflows; request roles scoped appropriately to the task.

### 9.2. Version Errors After an Upgrade

Suppose an old manifest uses:

```yaml
apiVersion: extensions/v1beta1
kind: Ingress
```

On modern Kubernetes clusters, that version has been removed. Scaling replicas or restarting Pods cannot fix it; migrate the manifest to the Ingress API served by the cluster (usually `networking.k8s.io/v1`) and **re-verify the schema structure**. For instance, Ingress backend representation changed across API generations; editing only the `apiVersion` line may be insufficient.

Check before deploying:

```bash
kubectl api-resources --api-group=networking.k8s.io
kubectl explain ingress.spec --api-version=networking.k8s.io/v1
```

Likewise, when migrating HPAs between versions, verify `metrics` fields and corresponding structures. For systems using CRDs, read operator upgrade guides, conversion webhooks, and storage documentation before changing API versions.

## 10. Recommended Workflow When Working with Unfamiliar Resources

Instead of memorizing every Kind and field, use a repeatable verification sequence:

1. **Right cluster:** check `kubectl config current-context` and API server connectivity.
2. **Right resource:** run `kubectl api-resources` or filter by group/scope to determine `NAME`, `KIND`, and `NAMESPACED`.
3. **Right version:** run `kubectl api-versions`, and `kubectl get --raw /apis/<group>/<version>` if needed.
4. **Right fields:** run `kubectl explain <kind>.<field> --api-version=<group/version>` and inspect deeper schema when necessary.
5. **Right permissions:** query `kubectl auth can-i` for the target namespace/verb.
6. **Right API request:** run `kubectl apply --dry-run=server -f <manifest>` with appropriate validation mode.
7. **Right live state post-deploy:** only when permitted to deploy, inspect `kubectl get`, `describe`, Events, status/conditions, and traffic flows; valid API does not guarantee a Ready application.

### Quick Query Example Before Editing a Deployment

```bash
kubectl config current-context
kubectl api-resources --api-group=apps
kubectl api-versions
kubectl explain deployment.spec.strategy --api-version=apps/v1
kubectl auth can-i update deployments.apps -n default
kubectl -n default apply --dry-run=server \
  --validate=strict -f schema-check.yaml
```

`can-i update` checks only the `update` verb, whereas `kubectl apply` may require other verbs depending on whether the resource already exists, apply method, and current permissions. Always check the **exact action** you plan to run.

## 11. Self-Check Exercises

1. In a manifest with `apiVersion: apps/v1`, `kind: Deployment`, which part is the group and which is the version? What is the resource name typically used in REST API calls?
2. Why might `kubectl api-resources` show `secrets`, yet `kubectl get secrets -n team-a` still return `Forbidden`?
3. How can you tell whether Service is namespaced or cluster-scoped without relying on memory?
4. Why can you not conclude the `certificates.cert-manager.io` CRD exists just because you saw a `Certificate` example in documentation?
5. When an API group/version is listed, does that guarantee all fields in your manifest are valid? Which command verifies it?
6. Does a successful `--dry-run=server` prove the Deployment will have two Ready Pods? Why?
7. When migrating Ingress from `extensions/v1beta1` to `networking.k8s.io/v1`, why can editing only the `apiVersion` value fail?
8. A CRD advertises two versions, where one is `served: true` and `storage: false`. How can clients use that version, and why does the storage version matter?

**Answer Hints:** (1) `apps` is the group, `v1` is the version, and the resource is `deployments`. (2) Discovery does not replace authorization. (3) Check the `NAMESPACED` column in `kubectl api-resources`. (4) CRDs are installed by extensions; you must query the target cluster. (5) No; use `kubectl explain`, OpenAPI, and server-side dry-run. (6) No; scheduler, image pull, runtime, probes, and networking are separate stages. (7) Backend/path schemas changed; update corresponding fields. (8) Clients can call any served API version; storage version is how objects are persisted, requiring attention to conversion/migration during upgrades.

**Sequence to remember:** **Context → API discovery → group/version/Kind → schema → RBAC/admission → server dry-run → verify live state**. Mastering this sequence helps you choose manifests compatible with the **operating cluster**, avoid errors from mismatched API versions, namespaces, or fields, and troubleshoot based on evidence.
