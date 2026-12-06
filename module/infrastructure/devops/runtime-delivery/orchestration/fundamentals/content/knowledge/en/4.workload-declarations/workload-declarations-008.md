# Validating Declaration Schema and Compatibility Before Applying

## Why Validate Before Applying?

A YAML file can be syntactically valid and still not be a valid Kubernetes declaration. For example, the **replicas** field misspelled as **replica**, a numeric value wrapped in quotes causing a type mismatch, or an **apiVersion** no longer supported by the cluster. Such errors can cause the API server to reject the object, fail deployment pipelines, or prevent the workload from reaching its desired state.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to know how to declare workloads to orchestrate containers on a cluster. Before applying, three layers should be checked:

1. **Syntax and structure:** is the YAML parseable, and do fields have the right types and locations?
2. **Schema and API rules:** does the API server accept the resource type, API version, required fields, and allowed values?
3. **Compatibility with the target cluster:** does the cluster serve that API, have the necessary CRDs and dependencies, and permit the admission policies, access rights, and resource limits involved?

Successful validation reduces declaration errors. It does not prove that Pods will definitely schedule, images will definitely pull, or the application will definitely work. Those runtime conditions must be verified in subsequent deployment and operational steps.

## 1. Distinguishing Syntax, Schema, Semantics, and Runnability

Validation layers have different scopes:

| Check Layer | What Does It Check? | Example Error |
|---|---|---|
| YAML syntax | Document structure, indentation, delimiters, and YAML data types | Wrong indentation, missing colon, or unclosed string |
| Kubernetes schema | Field names, placement, types, required fields, and values defined in the API | Writing **spec.replica** instead of **spec.replicas**; putting a string in an integer field |
| Semantic validation | Relationships between fields and resource-type rules | Deployment selector does not match labels in Pod template |
| Admission and cluster policy | Rules enforced by admission plugins, policies, or cluster webhooks | Pod violates security policy or namespace exceeds ResourceQuota |
| Operational conditions | Actual runtime resources and dependencies | No node has sufficient capacity, image pull fails, or PVC cannot bind |

A YAML parser only verifies the first layer. A schema validator can check many fields at the second layer, but if it uses a schema that does not match the cluster version, results can be inaccurate. The target cluster's API server is the authoritative source for schema checks and admission rules enforced by that cluster.

## 2. Identifying APIs and Versions Supported by the Cluster

Every Kubernetes object is identified by at least three pieces of information:

- **apiVersion:** API group and version, such as **apps/v1** or **v1**.
- **kind:** object type, such as **Deployment**, **Service**, or **ConfigMap**.
- **metadata:** name, namespace, labels, and other identifying info.

Do not copy an **apiVersion** from an old example and assume the current cluster still supports it. Kubernetes evolves APIs across versions; older beta APIs may be replaced or removed after upgrades. Query the APIs published by the cluster directly.

~~~bash
# View client and cluster versions
kubectl version

# List API groups/versions served by the API server
kubectl api-versions

# View resources in the apps API group
kubectl api-resources --api-group=apps

# View Deployment schema for a specific API version
kubectl explain deployment --api-version=apps/v1
kubectl explain deployment.spec --api-version=apps/v1
kubectl explain deployment.spec.strategy --api-version=apps/v1
~~~

**kubectl api-resources** shows which resources the API server publishes, their full names, API groups, namespace scope, and short names. **kubectl explain** inspects field structures based on the API schema retrieved by `kubectl` from the cluster. When checking a declaration, look up the exact resource and API version used by that declaration.

For example, standard Deployments currently use **apps/v1**. If a manifest uses an API version not served by the cluster, the API server usually returns an error stating the resource is unrecognized or the API endpoint cannot be found. Fixing the API version is necessary before deeper checks.

The `kubectl` version must also be compatible with `kube-apiserver` under Kubernetes' version skew policy. A client that is too old may not understand newer fields; a client that is too new may send requests incompatible with an older cluster. In pipelines, pin the `kubectl` version to match the deployment environment and verify cluster versions before upgrading tools.

## 3. Reading Schemas to Verify Declaration Structure

The schema describes the valid shape of an API object. For workloads, the schema defines fields such as **spec.replicas**, **spec.selector**, **spec.template**, **spec.strategy**, and nested fields inside the Pod specification.

For example, parts of the Deployment schema can be explored via:

~~~bash
kubectl explain deployment.spec
kubectl explain deployment.spec.template.spec.containers
kubectl explain deployment.spec.template.spec.containers.resources
kubectl explain deployment.spec.template.spec.containers.readinessProbe
~~~

When reading schemas, pay attention to:

- **Field names and placement:** fields must appear at the exact level in the object tree. **resources** belongs to a container; **replicas** belongs to Deployment spec.
- **Data types:** integers, strings, booleans, objects, lists, and maps cannot be swapped arbitrarily.
- **Required fields:** certain resource types require valid selectors, templates, or identifying fields.
- **Allowed values:** enums, port formats, protocols, resource quantities, and API-specific constraints.
- **Removed fields:** fields present in older APIs may no longer be accepted in newer versions.

Common mistake example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replica: 3 # Wrong field name; schema uses "replicas"
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
~~~

The declaration above may be valid YAML, yet **replica** is not the right field for a Deployment. Without strict field validation enabled, unrecognized fields may trigger a warning or be dropped depending on the API server and configuration. An operator could then think three replicas were requested while the actual stored configuration does not reflect that.

Another example is a type mismatch:

~~~yaml
spec:
  replicas: "3" # String; replicas requires an integer value
~~~

Wrapping **3** in quotes turns the YAML value into a string. Do not rely on a tool implicitly converting types in a particular case; declare the exact type defined by the schema.

## 4. Client-Side and Server-Side Checks

Kubernetes supports dry-run to test request processing without persisting changes to the cluster. Distinguish between the two modes.

### Client-Side Dry-Run

~~~bash
kubectl apply --dry-run=client -f workload.yaml
~~~

This mode runs locally in `kubectl` without sending create or update requests to the API server. It is useful for checking basic local errors and manifest generation flows, but it cannot fully verify the target cluster's API version, current schema, access permissions, or admission policies. Client-side dry-run results do not replace server-side validation.

### Server-Side Dry-Run

~~~bash
kubectl apply --dry-run=server --validate=strict -f workload.yaml
~~~

This command sends the request to the API server with the dry-run flag. The API server performs all request-processing steps applicable to dry-run, including API authentication, schema checking, defaulting, validation, and admission; changes are not persisted to etcd. This is the more suitable check before applying a manifest to the actual target cluster.

The **--validate=strict** mode requires rejecting unrecognized or malformed fields using server-side field validation. Common field validation modes:

| Mode | Behavior |
|---|---|
| **strict** | Rejects the request if unrecognized or malformed fields are present |
| **warn** | Accepts the request if other validations pass, while returning warnings for invalid fields |
| **ignore** | Suppresses field validation warnings; unrecognized fields may be dropped per API rules |

For pre-deployment validation, use `strict` to catch typos and incompatible fields early. Read every warning and error returned by the API server; never treat a zero exit code as proof that all operational conditions are met.

You can inspect the object after the API server processes it and applies defaults:

~~~bash
kubectl apply --dry-run=server --validate=strict -f workload.yaml -o yaml
~~~

This output is helpful for seeing how the server interprets the object, though it remains only a dry-run result. No object is stored for controllers to act on.

### Admission Webhooks and Dry-Run

Server-side dry-run passes through eligible admission steps, so it can catch policies enforced by admission controllers or webhooks. However, a webhook must declare dry-run support via its **sideEffects** field using an appropriate value such as **None** or **NoneOnDryRun**. If a webhook has side effects incompatible with dry-run, the API server may reject the request.

Dry-run must not trigger external actions such as sending notifications, creating out-of-cluster resources, or writing data to other systems. Webhooks and integrated systems must honor the dry-run contract so validation causes no side effects.

## 5. Checking Compatibility with the Target Cluster

A schema-valid manifest can still be incompatible with the deployment environment. Compatibility must be checked across multiple dimensions.

### API Versions and Features

- The API group/version must be served by the API server.
- Fields used must exist in the target Kubernetes version.
- Certain features depend on feature gates or distribution-specific settings.
- Older beta APIs may have been replaced or removed after upgrades.
- The `kubectl` version must fall within the compatibility skew range of `kube-apiserver`.

Do not test manifests solely on a development cluster and assume staging or production clusters share the same APIs. Environments may run different Kubernetes versions or have different extensions installed.

### Custom Resource Definitions (CRDs)

Resources like **Deployment** are built into Kubernetes; extended resources like **Certificate**, **IngressRoute**, or organization-defined resources may come from CRDs. Before applying a custom resource, verify:

1. The corresponding CRD is installed on the cluster.
2. The CRD serves the exact group/version and kind specified in the manifest.
3. The CRD's schema matches the fields and data types being used.
4. Any conversion webhook, if configured, is ready for the declared versions.
5. The controller/operator responsible for processing the custom resource is installed and running.

Inspect CRDs and custom resource schemas with:

~~~bash
kubectl get crd
kubectl api-resources --api-group=example.io
kubectl explain widgets --api-version=example.io/v1
~~~

Replace **widgets** and API group **example.io** with actual resources. If the CRD does not exist yet, server-side dry-run of a custom resource cannot validate it as a registered API type. Install the CRD and wait for API discovery to update before validating custom resources. Dry-running a CRD does not persist the CRD, so a custom resource in the same dry-run pass cannot assume the new type exists yet.

For CRDs, OpenAPI v3 schemas and validation rules such as CEL can check custom resource structure and constraints. Verify the schema matches the installed CRD version. An incomplete schema or permissive preservation of arbitrary fields may prevent certain errors from being caught as expected.

### Workload Dependencies

Workloads frequently reference other objects or services. For example:

| Dependency | What to Verify |
|---|---|
| Namespace | Target namespace already exists or is created in an earlier step |
| ServiceAccount | Account name referenced by Pod exists and holds required permissions |
| Secret and ConfigMap | Exact name, exact namespace, containing keys required by containers |
| PersistentVolumeClaim | PVC already exists or can be provisioned via StorageClass |
| StorageClass | Referenced StorageClass exists in cluster and its provisioner is active |
| CRD and operator | Extended API and custom resource controller are ready |
| Service | Selector, port, and targetPort match the Pod template |

Server-side dry-run does not store objects, so a dry-run manifest creating a Namespace or CRD does not make that object exist as a dependency for subsequent requests. When checking a multi-manifest set with dependencies, determine the actual installation order and ensure dependencies already exist on the target cluster.

### Admission Policies, RBAC, and Quotas

Clusters may enforce Pod Security Admission, ResourceQuota, LimitRange, ValidatingAdmissionPolicy, or custom admission webhooks. A workload can be schema-valid yet rejected by namespace or organizational policy.

The deployer also needs appropriate RBAC permissions. Check some permissions beforehand:

~~~bash
kubectl auth can-i create deployments.apps -n demo
kubectl auth can-i patch deployments.apps -n demo
kubectl auth can-i create services -n demo
~~~

Replace **demo** with the target namespace. Server-side dry-run sends a real request to the API server, so it also undergoes authentication and authorization checks for that request. However, permissions to apply resources and permissions to inspect related resources can differ; verify the exact permissions the pipeline will use.

ResourceQuota and LimitRange can reject objects or apply defaults, such as capping total CPU/memory or requiring containers to declare requests/limits. Checking namespace policies beforehand helps separate declaration errors from environment constraints.

### Immutable Fields and Existing State

Some fields cannot be modified after an object is created. For example, a Deployment's **spec.selector** is immutable. A manifest may be valid on initial creation yet rejected when updating an existing Deployment if the selector changes.

This is why manifests must be checked against the target cluster with its corresponding existing state. Testing on an empty cluster may miss update conflicts against live resources.

## 6. Example: Validating a Deployment and Service

Suppose a web service needs to be deployed in the **demo** namespace. The following manifest declares a three-replica Deployment and an internal Service:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
  labels:
    app: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 3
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
  namespace: demo
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
  type: ClusterIP
~~~

Before validating, ensure the **demo** namespace already exists. If not, create the namespace in a controlled step and confirm it appears on the target cluster.

Run the following steps:

~~~bash
# 1. Confirm APIs and basic schema
kubectl api-versions
kubectl explain deployment.spec --api-version=apps/v1
kubectl explain service.spec --api-version=v1

# 2. Send dry-run request to API server, rejecting invalid fields
kubectl apply --dry-run=server --validate=strict -f web.yaml

# 3. View server-processed result with defaults applied
kubectl apply --dry-run=server --validate=strict -f web.yaml -o yaml

# 4. Compare declaration against current state
kubectl diff -f web.yaml
~~~

In this example, the Deployment selector and Pod template both use label **app: web**; the Service also selects Pods using that label. The Service port targets the port named **http** in the container. If you change the label in the Pod template while forgetting to update the selector or Service selector, the schema may remain valid yet the application may not be managed or receive traffic as intended. This illustrates why schema checks must accompany cross-object relationship checks.

**kubectl diff** shows proposed changes relative to existing resources. This command does not apply changes. If diff shows an immutable field changing or an object about to be replaced, evaluate the impact before deploying.

## 7. Preflight Workflow Before Applying

A practical workflow can proceed in this order:

1. **Identify the target environment.** Pick the right kube-context and namespace; verify cluster version to avoid targeting the wrong environment.
2. **Inspect the manifest.** Parse YAML, check field names, data types, multi-document files, and required values.
3. **Check API discovery.** Confirm the API group/version, kind, CRDs, and required features exist on the cluster.
4. **Look up schemas.** Use **kubectl explain** to verify nested fields, data types, and resource rules.
5. **Run server-side dry-run in strict mode.** Send the manifest to the exact target cluster so the API server runs validation and admission without saving changes.
6. **Verify dependencies and permissions.** Confirm namespaces, ServiceAccounts, Secrets, ConfigMaps, PVCs, StorageClasses, CRDs, RBAC, quotas, and policies.
7. **Review diff.** Compare the manifest against current state, watching immutable fields, image changes, selectors, resources, and security settings.
8. **Apply through the deployment process.** Only after required checks pass should apply run; then monitor rollout and workload status.

Workflow diagram:

~~~mermaid
flowchart TD
    A[YAML Manifest] --> B[Check syntax and structure]
    B --> C{Valid YAML?}
    C -- No --> X[Fix manifest]
    X --> B
    C -- Yes --> D[Check API discovery and schema]
    D --> E{API and schema compatible?}
    E -- No --> X
    E -- Yes --> F[Strict server-side dry-run]
    F --> G{Accepted by API server?}
    G -- No --> X
    G -- Yes --> H[Check dependencies, RBAC, quotas, and policies]
    H --> I{Preflight passed?}
    I -- No --> X
    I -- Yes --> J[Review diff and impact]
    J --> K[Apply per process]
    K --> L[Monitor rollout and runtime]
~~~

In CI/CD, validation steps can be automated. Run server-side checks using credentials and context matching the target environment; checking on a development cluster does not replace checking staging or production if versions, CRDs, or policies differ. Pipelines should also retain validation logs and diffs so reviewers understand why a change was accepted.

## 8. What Dry-Run Cannot Guarantee

Server-side dry-run is very useful, but has clear limitations:

- Does not persist resources, create a real Deployment, or trigger controllers to create Pods.
- Does not prove the scheduler will find a node with enough CPU, memory, topology, or required devices.
- Does not pull images to confirm registry availability, tags, credentials, or image architecture.
- Does not prove PVCs will bind or volumes will mount successfully on a node.
- Does not fully verify network connectivity, DNS, Service endpoints, or NetworkPolicies at runtime.
- Does not confirm the application starts cleanly, passes probes, or handles real traffic.
- Cannot verify a dependency that was only created by a previous dry-run request because the earlier request persisted nothing.

Therefore, preflight is a quality gate for declarations. After applying, continue monitoring rollouts, Pod events, logs, readiness, and endpoints to confirm actual state.

## 9. Reading Validation Errors and Choosing Fixes

| Symptom or Message | Common Cause | How to Handle |
|---|---|---|
| **no matches for kind** or API not found | Wrong API version, missing CRD, or unserved resource | Check **kubectl api-versions**, **kubectl api-resources**, and CRDs |
| **unknown field** | Typo, removed field, or unsupported schema | Look up **kubectl explain**, use exact field names and API version |
| **cannot unmarshal** or type mismatch | String/number/boolean/object declared with wrong type | Fix YAML data type to match schema |
| **field is immutable** | Updating a field that cannot change after creation | Evaluate creating a new resource or redesigning the update safely |
| **Forbidden** | User or service account lacks RBAC | Check identity and permissions on the right namespace/resource |
| **exceeded quota** | Namespace exceeds ResourceQuota | Check quotas and requests/limits; adjust per approved policy |
| Admission webhook rejected | Manifest violates policy or webhook rejects dry-run | Read webhook message, inspect policy and `sideEffects` configuration |
| Custom resource unrecognized | CRD missing or version/kind not served | Install the right CRD, check served versions, and wait for API discovery refresh |

Do not fix errors by deleting fields or switching to **--validate=ignore** just to make the command succeed. First understand why the server rejected it. Skipping validation can silently drop fields during API processing or hide misconfigurations that make the workload behave unexpectedly.

## 10. Comprehension Self-Check

1. Does a YAML file parsing cleanly prove a Deployment is valid? **No.** Schema, API rules, admission, and cluster compatibility must be checked.
2. Can **kubectl apply --dry-run=client** verify the target cluster's admission policies? **No.** Client-side commands do not send requests to the API server.
3. Why use **--dry-run=server --validate=strict**? **Because the target API server checks API version, schema, validation, and admission; strict catches unrecognized or malformed fields.**
4. A custom resource is unrecognized despite valid YAML. What should you check? **Whether the CRD is installed, whether the group/version/kind is served, and whether the schema matches.**
5. Does a passing server-side dry-run guarantee Pods will run? **No.** Scheduler capacity, image registries, storage, networking, and application health can only be confirmed via appropriate operational checks.
6. Why check diff against the target cluster? **Because existing state can trigger update conflicts, immutable field errors, or impacts different from fresh creation.**

Validating schemas and compatibility turns a manifest into an assessable change before applying. Operators need to know what the API server supports, run strict dry-runs against the right cluster, verify dependencies and policies, and inspect diffs to understand impact. Once these steps pass, applying has a clear foundation; rollout and runtime checks then confirm the workload truly works as intended.
