# Validating Manifest Syntax, Schema, and Policy

Kubernetes manifests are typically written in YAML or generated from Helm, Kustomize, and deployment tools. A YAML file can be syntactically valid yet contain an API version unsupported by the cluster; an object can pass schema validation yet violate an organization's security rules; and a manifest can pass every static check yet still be rejected by the API server due to an admission policy. Therefore, manifest validation must be multi-layered and must run against the exact artifact that will be deployed.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to know how to validate YAML syntax, verify Kubernetes schemas, evaluate security and resource policies, inspect rendered manifests, and use server-side dry-run to confirm API server acceptance. Validation results must be tied to the target environment's actual Kubernetes version, CRDs, and policies.

## 1. Four Validation Layers to Distinguish

A good validation pipeline separates four questions:

1. **Syntax:** Can the file be parsed into a valid YAML/JSON structure?
2. **Schema:** Does the object match the API structure, data types, required fields, and supported API version?
3. **Policy:** Does the object comply with the organization's security, resource, naming, and operational rules?
4. **Admission:** Does the target cluster's API server accept the object after applying defaulting and admission controls?

~~~mermaid
flowchart TD
    A["Source YAML / Helm / Kustomize"] --> B["Render final manifest"]
    B --> C["Parse and lint YAML"]
    C --> D["Validate Kubernetes schema"]
    D --> E["Policy as Code"]
    E --> F["Server-side dry-run"]
    F --> G{"Accepted by API server?"}
    G -->|"No"| H["Read errors and fix manifest/policy"]
    H --> C
    G -->|"Yes"| I["Review and deploy"]
    I --> J["Verify rollout and runtime"]
~~~

Each layer catches different classes of errors. A YAML parser catches bad indentation or invalid structure. A schema validator catches `replicas` defined as a string instead of an integer. A policy engine catches containers running in privileged mode or missing resource requests. A server-side dry-run catches an API version absent from the cluster, an uninstalled CRD, or an admission webhook rejecting the request.

Passing validation does not prove that the application runs properly. Readiness, scheduling, networking, storage, dependencies, and runtime behavior still require subsequent testing.

## 2. Validate YAML Syntax First

YAML is an indentation-sensitive format. A single misplaced space can alter an object's structure or make the file unparseable. Kubernetes receives objects as JSON over the API; YAML is converted into the corresponding structure before submission.

Common errors include:

- Using tabs instead of spaces for indentation.
- Placing `spec`, `metadata`, or `containers` at the wrong nesting level.
- Writing list items with inconsistent indentation.
- Forgetting a colon or misplacing a list dash.
- Using string values for fields that require a boolean, integer, or object.
- Declaring duplicate keys that parsers or tools handle differently.
- Using special characters without quoting when required.
- Mixing multiple YAML documents while omitting or misplacing the separator.

Example of a data type error:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: "3"
~~~

`replicas` is an integer in the Deployment schema. Some parsers still read a quoted value as a valid YAML string; schema validation is what catches the incorrect type. Fix it to:

~~~yaml
spec:
  replicas: 3
~~~

### 2.1. Quoting Rules and Data Types

Write data types explicitly according to the schema:

~~~yaml
spec:
  replicas: 3
  paused: false
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
~~~

Fields such as labels, annotations, port names, and image references are typically strings. Boolean fields must use `true` or `false`; numeric fields must use numeric values when the schema expects an integer or number.

When a value might be interpreted specially by a YAML parser, use quotes to make the intent explicit. For example, versions, account IDs, or strings with leading zeros should be preserved as strings:

~~~yaml
metadata:
  labels:
    release: "0012"
    environment: "production"
~~~

Do not quote everything mechanically. The goal is to match the data type expected by the API schema.

### 2.2. Using yamllint

`yamllint` checks syntax and formatting conventions such as indentation, trailing spaces, line length, and key formatting.

~~~bash
yamllint .
yamllint k8s/deployment.yaml
~~~

You can use a `.yamllint` configuration file to standardize rules across a repository. Linting improves readability and catches structural errors, but it does not know whether every Kubernetes field conforms to the schema.

For example, a file can pass `yamllint` while declaring a non-existent `apiVersion` or setting `spec.replicas` to the wrong type. Therefore, linting is only the first step.

### 2.3. Multi-Document YAML

A single file can contain multiple objects separated by `---`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
~~~

Each document must be parsed and validated individually. Checking only the first document can miss errors in subsequent objects. Ensure that lint and schema validation tools process the entire file and that the pipeline does not accidentally pass only part of the output.

## 3. Validating Kubernetes Schemas

A schema describes the API structure that Kubernetes accepts: `apiVersion`, `kind`, `metadata`, `spec`, data types, required fields, and structural constraints. Schemas depend on the Kubernetes version and installed APIs.

For example, Deployment belongs to `apps/v1`; several older APIs have been removed across Kubernetes versions. A manifest that once ran on an older cluster may no longer be valid on a newer cluster.

### 3.1. Choosing the Right Kubernetes Version

When validating schemas, identify the target cluster's version:

~~~bash
kubectl version
kubectl api-versions
kubectl api-resources
~~~

`kubectl version` shows client and server versions; `api-versions` lists served API groups and versions; `api-resources` lists resource types available in the cluster.

Do not validate against the latest version's schema if production runs an older version. Conversely, do not validate against an old cluster if workloads will deploy to an upgraded cluster where deprecated APIs have been removed.

In multi-cluster environments, validate against each version or against the lowest version the manifests must support. A CI matrix can validate the same set of manifests across multiple target Kubernetes versions.

### 3.2. Using kubeconform

`kubeconform` validates manifests against Kubernetes JSON schemas. For example:

~~~bash
kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.30.0 \
  k8s/
~~~

Replace the example version with the target Kubernetes version. The `-strict` flag detects fields not defined in the schema instead of silently accepting them; `-summary` summarizes results per file.

A schema validator checks structure against schemas, but it cannot replace the API server. It may not know cluster-specific CRDs unless corresponding schemas are supplied, and it does not execute admission webhooks or runtime policies.

### 3.3. Deprecated or Removed API Versions

Before upgrading a cluster, check whether manifests and charts still use deprecated or removed API versions. For instance, certain legacy Ingress, PodSecurityPolicy, or autoscaling APIs have changed across Kubernetes releases.

An upgrade process should include:

- Scanning manifests in the repository.
- Rendering Helm charts and Kustomize overlays for each environment.
- Validating against the new schema version.
- Checking CRD and controller compatibility.
- Running server-side dry-run on an upgraded staging cluster.
- Testing rollouts and controller behavior before production.

Do not simply change `apiVersion` just to make the validator green. You must check the new API's schema and semantics because field names, defaulting, or behavior may have changed.

## 4. CRDs and Extended API Schemas

A Custom Resource Definition (CRD) extends the Kubernetes API with resources defined by a controller or operator, such as `Certificate`, `ExternalSecret`, `Prometheus`, or `HTTPRoute` depending on installed components.

A CRD's schema lives under `spec.versions[].schema.openAPIV3Schema`. A validator only understands a CRD if the corresponding schema is available. If the schema is missing, a tool may report a missing schema or skip the object depending on configuration; skipping must never be treated as PASS.

Check the following:

- Is the CRD installed on the target cluster?
- Do `apiVersion` and `kind` match a served CRD version?
- Does the CRD enable that version appropriately for storage/served status?
- Does the schema include proper validation, enums, required fields, and defaults?
- Is the corresponding controller or operator deployed and compatible?
- Are required conversion webhooks or admission webhooks present?

Example CRD checks:

~~~bash
kubectl get crd
kubectl get crd certificates.cert-manager.io -o yaml
kubectl explain certificate --api-version=cert-manager.io/v1
~~~

The CRD name in the example assumes cert-manager is installed. `kubectl explain` queries the schema published by the API server; it does not prove that the controller will process the resource properly after the object is created.

### 4.1. Checking CRDs in CI

CRD schemas can be provided to `kubeconform` via schema locations or stored as versioned schemas in the repository. Pin schemas to the exact operator version deployed.

Do not automatically pull the latest schema if production runs an older operator. If a CRD changes, verify the CRD/controller upgrade order and backward compatibility of existing custom resources.

### 4.2. Server-Side Dry-Run for CRDs

Server-side dry-run only works when the API server already recognizes the CRD and relevant webhooks properly support dry-run. If the CRD is not installed, the API server reports `no matches for kind` or that the resource type is not served.

If an admission webhook declares `sideEffects` incompatible with dry-run, the request may be rejected. Deploy the CRD, controller, and webhooks in a test environment before validating custom resources.

## 5. Validating Rendered Manifests

Many repositories do not store final Deployments as static YAML. Manifests may be generated from Helm, Kustomize, Jsonnet, or a template engine. Therefore, validate the rendered output with the exact values and overlay of the target environment.

### 5.1. Helm

Common steps:

~~~bash
helm lint ./charts/catalog
helm template catalog ./charts/catalog \
  --namespace production \
  --values values-production.yaml \
  --include-crds \
  > rendered.yaml

kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.30.0 \
  rendered.yaml
~~~

`helm lint` checks the chart and structural rules. `helm template` renders templates into Kubernetes manifests. `kubeconform` validates the schema of the rendered output.

Verify the exact values file, release name, namespace, and chart dependencies. A chart can pass `helm lint` yet render invalid manifests due to production values or different template conditions.

Do not place real secrets in values files stored in CI artifacts. Use placeholders or appropriate secret injection during rendering; avoid storing rendered manifests containing sensitive data in logs.

### 5.2. Kustomize

With Kustomize, validate the overlay output:

~~~bash
kubectl kustomize overlays/production > rendered.yaml

kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.30.0 \
  rendered.yaml
~~~

Do not validate only `base/` if the production overlay adds patches, image digests, namespaces, resource limits, or different policies. Also validate staging and dev overlays if they have distinct configurations.

### 5.3. Render the Exact Artifact Being Deployed

A common mistake is validating source files while CD uses different values or overlays. A green CI result does not represent the actual manifest deployed.

Generate the rendered artifact once in the pipeline, record its checksum or metadata, and pass that exact output through policy and server validation steps. If CD re-renders, ensure it uses the exact same chart version, values, Kustomize version, and input commit.

## 6. Policy Validation with Policy as Code

Schemas only answer whether an object has valid API structure. Organizations typically require additional rules:

- Containers must run as non-root.
- Privileged mode or host namespaces must not be used outside approved exceptions.
- Unnecessary Linux capabilities must be dropped.
- CPU/memory requests and limits must be declared.
- Images must come from approved registries and be pinned by digest per policy.
- Production workloads must define appropriate readiness/liveness probes.
- Namespace, labels, owner, and cost-center must be declared.
- Sensitive `hostPath` mounts must not be used.
- Workloads must comply with quotas, security baselines, and network policies.

Policy as Code expresses these rules as code that can run automatically in CI and/or at cluster admission. This catches violations before deployment and reduces drift across environments.

### 6.1. Distinguishing Admission Policy from Runtime Policy

Some policies check objects at creation or update time, such as forbidding privileged Pods. Others enforce runtime behavior, such as NetworkPolicy restricting traffic or runtime security detecting anomalous syscalls.

NetworkPolicy is not admission schema validation. It controls network flows after a workload is created; both the policy configuration and CNI enforcement capability must be tested.

### 6.2. Policy Example with Conftest/OPA

Conftest can evaluate Rego policies against YAML/JSON manifests. Example of a simple policy requiring every container in a Deployment to define a CPU request:

~~~rego
package kubernetes.workloads

deny contains msg if {
    input.kind == "Deployment"
    some container in input.spec.template.spec.containers
    not container.resources.requests.cpu
    msg := sprintf(
        "Deployment %s: container %s is missing CPU request",
        [input.metadata.name, container.name],
    )
}
~~~

Save the policy in the `policy/` directory, then run:

~~~bash
conftest test rendered.yaml --policy policy/
~~~

This example uses Rego v1 syntax and checks only `Deployment` and CPU requests for illustration. Production policies must handle `StatefulSet`, `DaemonSet`, `Job`, `CronJob`, `initContainers`, and other workload types; you must also decide whether requests/limits are mandatory for sidecars. Pin a Conftest/OPA version compatible with the chosen policy syntax.

Rego policies must be tested with positive and negative fixtures. A policy that always passes or fails to match the intended objects creates a false sense of security.

### 6.3. Pod Security Policy Examples

A security policy may require:

| Rule | Reason |
|---|---|
| `runAsNonRoot: true` | Avoid running processes as UID 0 unnecessarily. |
| `allowPrivilegeEscalation: false` | Prevent processes from escalating privileges via permitted mechanisms. |
| `capabilities.drop: ["ALL"]` | Remove unnecessary Linux capabilities. |
| `seccompProfile.type: RuntimeDefault` | Use the runtime's default syscall filter. |
| No `privileged: true` | Reduce host/kernel access privileges. |
| No `hostPID`, `hostNetwork`, `hostIPC` | Avoid sharing node namespaces. |
| No sensitive `hostPath` mounts | Restrict access to the host filesystem. |

Kubernetes Pod Security Admission provides Pod Security Standards levels: `privileged`, `baseline`, and `restricted`. Namespaces can be configured to `enforce`, `audit`, or `warn`. Policy engines such as Kyverno or Gatekeeper can add finer-grained rules.

### 6.4. Policies Must Have Managed Exceptions

Certain infrastructure workloads require special privileges, such as CNI, storage plugins, or node agents. Never apply a cluster-wide exception just to let one Pod run.

Exceptions must clearly record the allowed workload and namespace, exempted privilege or field, technical reason and owner, node/cluster scope, review deadline or expiration date, mitigating controls, and audit trail.

Do not allow teams to self-attach a label to bypass policy unless that label is protected by RBAC or admission controls.

## 7. Server-Side Dry-Run: Ask the API Server Before Writing

`kubectl apply --dry-run=server` sends the request to the API server with the dry-run option. The API server performs authentication, authorization, schema validation, defaulting, and the admission chain that supports dry-run, without persisting the object as in a normal apply.

Example:

~~~bash
kubectl apply --dry-run=server -f rendered.yaml
~~~

It can target a directory or multiple files:

~~~bash
kubectl apply --dry-run=server -f k8s/
~~~

Benefits:

- Validates API versions and schemas actually served by the cluster.
- Runs admission plugins and webhooks that support dry-run.
- Detects policy rejections.
- Verifies permissions of the CI identity.
- Receives feedback from the target cluster without persisting objects.

Server-side dry-run requires appropriate permissions to submit the request; admission webhooks must declare `sideEffects: None` or `NoneOnDryRun`. If a webhook does not support dry-run, the API server may reject the request rather than skip that webhook.

### 7.1. Client-Side Dry-Run Is Not Equivalent to Server-Side

~~~bash
kubectl apply --dry-run=client -f rendered.yaml
~~~

Client-side dry-run is useful for seeing how `kubectl` processes objects on the client side, but it does not invoke the cluster's admission chain. It does not validate policy webhooks, installed CRDs, or actual permissions of the deployment identity.

Do not use client-side dry-run as final proof that the cluster will accept a manifest.

### 7.2. Dry-Run Is Not a Test Deployment

Server-side dry-run neither persists objects nor starts Pods. Therefore, it does not verify whether images can be pulled from the registry, whether the scheduler can find a suitable node, whether PVCs can bind or attach, whether containers start and pass probes, whether Services route to endpoints, or whether controllers/operators reconcile resources properly.

These steps require integration testing or deployment to a test/staging cluster.

### 7.3. Server-Side Apply and Field Ownership

`kubectl apply --server-side` uses Server-Side Apply to manage field ownership via `managedFields`. `--dry-run=server` only validates the request in dry-run mode; it does not guarantee that an actual apply will be free of field ownership conflicts or conflicts with other managers in every case.

If the pipeline uses Server-Side Apply, you can test its behavior using server-side dry-run with the same field manager:

~~~bash
kubectl apply \
  --server-side \
  --dry-run=server \
  --field-manager=ci-validation \
  -f rendered.yaml
~~~

If a conflict occurs, inspect `managedFields` and identify the manager owning the field. Do not automatically pass `--force-conflicts` in CI just to make validation green; forcing conflicts overrides field ownership and can alter configuration managed by another controller or team.

## 8. ValidatingAdmissionPolicy and Admission Webhooks

Kubernetes can enforce policies at the API server via admission plugins, `ValidatingAdmissionPolicy` using CEL, or external webhooks.

### 8.1. ValidatingAdmissionPolicy

`ValidatingAdmissionPolicy` lets you declare CEL conditions to validate objects. For example, you can require that Pods do not enable `hostNetwork` or containers do not enable `privileged`. Availability and API versions depend on the Kubernetes version; verify that the cluster supports the corresponding API.

Illustrative example of a policy denying Pods that use `hostNetwork`:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: deny-host-network
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "!has(object.spec.hostNetwork) || object.spec.hostNetwork == false"
      message: "Pods are not allowed to use hostNetwork"
~~~

For the policy to take effect, a `ValidatingAdmissionPolicyBinding` must reference the policy and define its scope. Creating the policy object without a binding does not automatically enforce the rule on requests.

Example binding applying the policy only to Pods in the `production` namespace:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: deny-host-network-production
spec:
  policyName: deny-host-network
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: production
~~~

The policy and binding must be installed on a cluster supporting this API version. The namespace selector uses the namespace name label automatically attached by Kubernetes; if the organization uses another selector, verify actual labels and namespace modification permissions.

`failurePolicy: Fail` causes requests to be rejected if policy evaluation encounters an error according to the API's semantics. This improves fail-closed posture but can also affect workload creation when a policy fails; test it thoroughly and maintain an operational plan.

### 8.2. Admission Webhooks

A webhook receives an `AdmissionReview` from the API server and returns an allow/deny decision or mutation. For example, Kyverno and Gatekeeper can enforce policies by namespace, kind, label, or field.

When checking webhooks:

- The webhook Service has Ready endpoints.
- TLS certificates and CA bundle are valid.
- `rules` match the intended operations and resources.
- `namespaceSelector` and `objectSelector` do not accidentally exclude scopes that require protection.
- `failurePolicy` matches the criticality level.
- `timeoutSeconds` is reasonable.
- `sideEffects` is declared accurately to support dry-run.
- The webhook has adequate capacity and monitoring.

An unhealthy webhook can slow down or reject API requests depending on `failurePolicy`. Monitor latency, error rates, and availability of admission components.

## 9. Policy Checks in CI and Cluster Must Be Consistent

Running Conftest/Kyverno CLI in CI provides early feedback, but cluster admission remains the final enforcement layer. Policies may differ in version, configuration, or scope between CI and the cluster.

A recommended strategy:

1. Store policies alongside the repository or as a versioned policy bundle.
2. Run in CI the exact policy version used in the cluster.
3. Test policies with both compliant manifests and violating manifests.
4. Run server-side dry-run on a staging cluster.
5. Enforce the same verified rules via production admission policies.
6. Observe audit/warn mode before switching new policies to enforce.
7. Manage exceptions with formal review and expiration.

Do not rely solely on CI, because users can create objects directly via `kubectl`, Helm, or controllers. Cluster-level admission enforces rules across all request sources.

## 10. Checking Key Fields by Workload Type

Policies should be tailored to each workload kind. Key fields to inspect:

| Workload | Fields to Check |
|---|---|
| Deployment | `selector` matches template labels, `replicas`, `strategy`, probes, requests/limits, `securityContext`. |
| StatefulSet | `serviceName`, `volumeClaimTemplates`, `updateStrategy`, `podManagementPolicy`, and storage. |
| DaemonSet | `nodeSelector`/affinity, tolerations, resource requests, host access, and rollout strategy. |
| Job | `completions`, `parallelism`, `backoffLimit`, `activeDeadlineSeconds`, `restartPolicy`. |
| CronJob | `schedule`, `timeZone` if used, `concurrencyPolicy`, `startingDeadlineSeconds`, and `jobTemplate`. |
| Service | `selector`, `port`/`targetPort`, `type`, and provider-dependent annotations. |
| Ingress/HTTPRoute | `host`/`path`, `parentRefs`/`ingressClass`, backend Service, and TLS. |
| PVC | `accessModes`, `storageClassName`, `requests.storage`, and volume mode. |
| NetworkPolicy | `podSelector`, `ingress`/`egress`, `namespaceSelector`, and `policyTypes`. |
| Pod | `securityContext`, probes, image reference, resources, volumes, and `serviceAccountName`. |

Do not apply a single policy mechanically to everything. For example, a Job may not need a readiness probe like an API; an infrastructure DaemonSet may require `hostPath`. Exceptions must be based on verified needs and tightly scoped.

### 10.1. Checking Selector and Label Consistency

A Deployment selector must match the labels in the Pod template. If the selector does not match, the API server may reject the object. If the selector is too broad, the controller may unintentionally manage other Pods.

A Service selector must match the expected Pod labels. Schema validation cannot always prove that a Service will have actual endpoints because Pods may be created later; integration testing or inspecting EndpointSlices post-deploy confirms this.

### 10.2. Checking Probes and Resources

Policies may require HTTP workloads to declare readiness probes and resource requests. However, the probe path and port must actually exist in the application; schema validation does not check whether the endpoint returns 200. Requests and limits must fit the workload and namespace quota rather than using a single default value for every application type.

## 11. A Reference Validation Pipeline

A pipeline can be structured in the following order:

~~~mermaid
flowchart LR
    A["Checkout commit"] --> B["YAML lint"]
    B --> C["Render Helm/Kustomize"]
    C --> D["Schema validation"]
    D --> E["Policy tests"]
    E --> F["Server-side dry-run"]
    F --> G["Package validation reports"]
    G --> H["Review / deploy"]
~~~

Shell example:

~~~bash
set -euo pipefail

yamllint k8s/

helm lint ./charts/catalog
helm template catalog ./charts/catalog \
  --namespace production \
  --values values-production.yaml \
  --include-crds \
  > rendered.yaml

kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.30.0 \
  rendered.yaml

conftest test rendered.yaml --policy policy/

kubectl apply --dry-run=server -f rendered.yaml
~~~

This is a Bash pipeline example. Pin the versions of `yamllint`, Helm, `kubeconform`, Conftest, and `kubectl`. If the repository uses Kustomize instead of Helm, replace the render step with `kubectl kustomize overlays/production`.

The CI identity needs read/validation permissions for the corresponding API objects on the test cluster. Do not grant `cluster-admin` solely for dry-run. Use a Role or ClusterRole with the verbs required for the resource types and policies; for a CREATE dry-run, API authorization still checks `create` permission.

### 11.1. Recording Validation Results

Record the commit SHA and source branch/tag, target Kubernetes version, Helm/Kustomize version and values/overlay used, schema validator version and results, policy bundle version, rendered manifest checksum, server-side dry-run result, warning/deprecation report, CI identity, and validation timestamp.

Do not store plaintext Secrets or rendered manifests containing credentials in public artifacts. If rendered manifests must be saved, store them in a location with appropriate access controls and retention.

### 11.2. Fail Fast While Keeping Useful Reports

YAML syntax checks are fast, so run them at the start of the pipeline. Schema validation comes next; policy checks run after the manifest is rendered; server-side dry-run runs last once static checks pass.

If a step fails, the pipeline must display the file, object kind/name, and offending field. Avoid simply returning "validation failed" without context. Reports from parallel jobs can be aggregated, but publishing or deploying must depend on all required gates passing.

## 12. Reading and Resolving Validation Errors

| Error | Detection Layer | Common Cause | Resolution |
|---|---|---|---|
| YAML parse error | Parser/linter | Wrong indentation, tabs, colons, or list syntax. | Fix structure and re-lint. |
| Unknown field | Schema/API server | Misspelled field or absent in API version. | Check schema/version; do not disable strict mode to hide errors. |
| Invalid type | Schema/API server | String instead of integer/boolean or vice versa. | Fix type according to API schema. |
| No matches for kind | API discovery | CRD not installed or API version not served. | Install CRD/controller or use a supported version. |
| Missing schema | Static validator | Validator lacks CRD schema. | Provide versioned schema or verify via API server. |
| Policy violation | Policy engine/admission | Privileged mode, missing requests, disallowed registry. | Fix object or request a controlled exception. |
| Forbidden | Authorization/admission | CI identity lacks permission or policy denied. | Distinguish RBAC from policy; grant appropriate least privilege. |
| Webhook timeout | Admission | Webhook unavailable or overloaded. | Check service/endpoints, TLS, latency, and capacity. |
| Dry-run side effects error | Admission webhook | Webhook does not support dry-run per `sideEffects`. | Update webhook or test in an appropriate environment. |
| Object accepted but Pod Pending | Scheduler/runtime | Insufficient capacity, taint, affinity, quota, or PVC. | Read events and inspect scheduling/storage. |

Do not fix errors by disabling validators or adding global bypass annotations. Identify which layer rejected the object and address the root cause.

## 13. Inspecting APIs and Policies on the Cluster

Useful commands:

~~~bash
# Check versions and API resources
kubectl version
kubectl api-versions
kubectl api-resources

# View resource schema
kubectl explain deployment.spec
kubectl explain pod.spec.securityContext

# Inspect CRDs
kubectl get crd
kubectl get crd <crd-name> -o yaml

# Validate without persisting objects
kubectl apply --dry-run=server -f rendered.yaml

# Preview expected changes against the cluster
kubectl diff -f rendered.yaml

# Inspect policy resources depending on installed systems
kubectl get validatingadmissionpolicies
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
~~~

`kubectl diff` requires read permissions on objects and may send dry-run requests to compute the diff. It does not replace review, and its output depends on client/server-side apply configuration. Commands listing policy APIs only show built-in Kubernetes policy types; Kyverno and Gatekeeper have their own CRDs and commands.

When a policy rejects an object, read the returned message and check audit logs or events if available. Admission webhooks may write separate logs; correlate the request UID to match API server and webhook logs.

## 14. Policy Versioning and Change Management

Policies are software too—they require versioning, testing, and review. Policy changes can leave running workloads unaffected while breaking new rollouts.

A safe workflow:

1. Write a new policy or update an existing policy.
2. Create positive fixtures for valid workloads.
3. Create negative fixtures for configurations that must be blocked.
4. Run policy tests in CI.
5. Deploy in `audit`/`warn` mode if supported by the system.
6. Observe existing violations and identify owners.
7. Fix workloads or create time-bounded exceptions.
8. Switch to `enforce` after evaluating impact.
9. Monitor admission rejections and roll back the policy if needed.

When changing Kubernetes versions, test both schemas and admission policies. CEL expressions or policy engines may depend on specific fields or API versions. CRD upgrades must also be tested in compatibility order.

## 15. Scope and Limitations of Validation

Good validation reduces configuration errors before deployment but does not replace runtime testing.

| Check | What It Confirms | What It Cannot Guarantee |
|---|---|---|
| YAML lint | Basic YAML structure and style. | That the object matches a Kubernetes schema. |
| Schema validation | Field/type/API structure against the selected schema. | That the current API server/admission accepts every request. |
| Policy as Code | Compliance with rules that have been written and tested. | That policies cover all risks or have no false negatives. |
| Server-side dry-run | That the API server accepts the dry-run request through supported admission chains. | That Pods schedule, images pull, volumes mount, or the app functions. |
| Integration test | Selected interactions on a test cluster. | That production has no differences in data, load, and dependencies. |
| Runtime monitoring | Actual behavior after deployment. | Absence of bugs that have not surfaced within the observation window. |

A manifest that passes every gate can still fail due to insufficient capacity, image registry outages, wrong Secrets, storage backend failures, network policies, or unavailable dependencies. Combine validation with rollout health checks and observability.

## 16. Common Design Mistakes

- **Running only `yamllint`:** The file parses, but Kubernetes schemas may still be invalid.
- **Validating only source YAML:** Helm/Kustomize renders objects different from the checked files.
- **Using the latest version's schema:** An older production cluster may not support those APIs or fields.
- **Ignoring CRDs with missing schemas:** Validators skip custom resources while the pipeline still reports green.
- **Running only client-side dry-run:** Fails to exercise admission webhooks and policies on the API server.
- **Treating server-side dry-run as an integration test:** Pods are not created, and the scheduler/controllers do not run.
- **Not testing policy negative fixtures:** A broken or non-matching policy still reports PASS.
- **Overly broad policies:** Block legitimate infrastructure workloads or cause uncontrolled exceptions.
- **Overly permissive policies:** Privileged mode, `hostPath`, or untrusted image registries are still accepted.
- **Not pinning tool/schema versions:** Validation results for the same commit change over time.
- **Not saving rendered artifacts:** Difficult to know exactly which objects were validated.
- **Granting `cluster-admin` to CI:** Increases blast radius if the pipeline or a dependency is compromised.
- **Ignoring webhook timeouts:** Can cause mass deployment failures or unintended fail-open paths.
- **Treating NetworkPolicy as an admission policy:** Network enforcement is runtime behavior and must be tested separately.
- **Not checking API deprecations before upgrades:** Manifests may be rejected after the cluster is upgraded.

## 17. Pre-Merge / Pre-Deploy Checklist

- [ ] YAML parses cleanly with consistent indentation and no duplicate keys.
- [ ] Every document in multi-document files is validated.
- [ ] API versions are supported by the target cluster.
- [ ] Schema validator uses the exact target Kubernetes version.
- [ ] CRD schemas are supplied or verified against a cluster with the CRDs installed.
- [ ] Helm charts are linted and rendered with the target environment's exact values.
- [ ] Target Kustomize overlays are built and validated.
- [ ] Policy engine runs against the rendered manifests.
- [ ] Positive and negative fixtures exist for critical policies.
- [ ] Security policies check privileged mode, host namespaces, capabilities, and service accounts.
- [ ] Resource policies check requests/limits, quotas, and workload-specific exceptions.
- [ ] Image registries and digests comply with release policy.
- [ ] Server-side dry-run runs against the target cluster/version.
- [ ] CI identity has least-privilege permissions without requiring `cluster-admin`.
- [ ] Admission webhooks support dry-run and have appropriate availability.
- [ ] Validation results are tied to commit, tool versions, and rendered checksum.
- [ ] Post-deploy rollout/runtime verification steps are in place.

## 18. Self-Check Questions

1. Why does successful YAML parsing not prove Kubernetes will accept a manifest?
2. How does schema validation differ from policy validation?
3. Why must manifests be validated against the exact target Kubernetes version?
4. Where do CRD schemas come from, and what happens if a validator lacks a schema?
5. Why must the rendered output of Helm or Kustomize be validated?
6. Which rules beyond schemas can Conftest/OPA or Kyverno enforce?
7. What additional checks does server-side dry-run perform compared to client-side dry-run?
8. Why must admission webhooks declare appropriate `sideEffects` to support dry-run?
9. How must a `ValidatingAdmissionPolicy` be bound for its rules to take effect?
10. Why does NetworkPolicy not replace admission policy?
11. How do you test whether a policy has false negatives or matches the wrong workloads?
12. Why can a manifest accepted by the API server still produce a `Pending` Pod?
13. Which permissions does CI need to run dry-run without `cluster-admin`?
14. When upgrading Kubernetes, in what order should schemas, CRDs, and policies be re-verified?

Validating manifest syntax, schemas, and policies must be performed against the exact final rendered manifests and the target environment. YAML linting catches structural errors; schema validation checks API versions and data types; Policy as Code enforces organizational rules; and server-side dry-run confirms acceptance by the API server and admission chain. When these checks are versioned, tested with both valid and violating cases, and linked to rollout and runtime verification, operations teams catch misconfigurations early and deploy Kubernetes workloads more consistently.
