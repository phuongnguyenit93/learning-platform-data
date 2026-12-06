# Position of Admission in the API Resource Write Flow

## 1. The Problem: YAML Is Valid and RBAC Allows It, So Why Does Pod Creation Still Fail?

A development team uses `kubectl apply -f deployment.yaml` to deploy an application to Kubernetes. The user has `create deployments.apps` permission, and the API server accepts the request, yet no new Pod appears because a policy requires containers not to run as root. Another team creates a Deployment successfully, but the Pods spawned by the ReplicaSet are continuously rejected. In a third environment, a Mutating Admission Webhook automatically adds labels and a sidecar before the resource is stored.

The common factor: **admission** is a control gate **after authentication and authorization** in the processing path of API write requests, but **before changes are accepted and persisted**. Admission can **modify the object (mutation)**, **reject the object (validation)**, or perform built-in policy checks. A request that passes RBAC can still fail at admission.

This lesson belongs to the **Admission and Policies** chapter in the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Its content connects the lifecycle of creating/updating Pods, Deployments, Services, storage, scheduling, RBAC, security, and autoscaling, aiming to operate the cluster based on desired state without confusing API admission with controller reconciliation.

### Learning Objectives

After this lesson, you will be able to:

1. Accurately place admission in the `authentication → authorization → admission → persistence → reconciliation` flow.
2. Distinguish **mutating** and **validating admission** from API schema/defaulting, RBAC, and controller reconciliation.
3. Identify the `CREATE`, `UPDATE`, `DELETE`, and `CONNECT` operations to which admission can apply, while explaining why `GET/LIST/WATCH` do not go through object admission checks in the same way.
4. Describe the roles of built-in admission controllers such as `NamespaceLifecycle`, `LimitRanger`, `ResourceQuota`, and `PodSecurity`.
5. Understand `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, `ValidatingAdmissionPolicy` (CEL), and their relationship to API aggregation/extension.
6. Explain `failurePolicy`, `timeoutSeconds`, `sideEffects`, `namespaceSelector`, `objectSelector`, `reinvocationPolicy`, and operational risks.
7. Compare `--dry-run=client` with `--dry-run=server`; distinguish **server-side validation** from **persisted resources and controller-deployed workloads**.
8. Analyze the scenario where a **Deployment is created but Pods are rejected by admission** and locate ReplicaSet Events.
9. Verify admission using a read-only and dedicated-namespace lab, **without installing webhooks or modifying cluster-level policies**.
10. Design a policy rollout moving from audit/warn first to deny later, with ownership, metrics, reviewed exceptions, and rollback.

> **Safety:** The hands-on exercises only create a Namespace/ConfigMap in a newly dedicated `admission-flow-lab` namespace. Do not create cluster-level `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, `ValidatingAdmissionPolicy`, or `ValidatingAdmissionPolicyBinding`; do not alter production policies, do not use `cluster-admin` to bypass admission, and do not create privileged Pods. The exercise checking a non-Restricted-compliant Pod runs **server dry-run only**; **do not actually apply it**.

## 2. Overview of an API Write Request

### 2.1. From User to Persisted Object

```mermaid
flowchart TD
    A["kubectl / Controller / CI sends API request"] --> B["API server: parse request and authenticate"]
    B --> C{"Authentication succeeded?"}
    C -->|No| E401["401 Unauthorized"]
    C -->|Yes| D{"Authorization for verb/resource/scope?"}
    D -->|No| E403["403 Forbidden"]
    D -->|Yes| PRE["Normalization, defaulting, API schema checks"]
    PRE --> MUT["Mutating Admission"]
    MUT --> VAL["Validating Admission"]
    VAL --> DEC{"Object valid, policy allows?"}
    DEC -->|No| ERR["Return error, do not commit change"]
    DEC -->|Yes| SAVE["Persistence to storage (typically etcd)"]
    SAVE --> RESP["Successful API response"]
    SAVE --> CTRL["Controllers observe desired state"]
    CTRL --> POD["Create Pod / schedule / attach / run app"]
```

This is a **logical diagram for learning**, not an exact list of every internal function across all kube-apiserver versions. API defaulting, schema/conversion, mutating/validating plugins, and webhook phases have ordering and details dependent on Kubernetes version and resource type. **The core invariant does not change:** authentication/authorization are evaluated before admission; mutation runs before final validation checks; only after the request is accepted and stored do controllers continue realizing the desired state.

### 2.2. What Admission Does Not Do

Admission **is not**:

- **Authentication**: not responsible for validating kubeconfigs or ServiceAccount tokens.
- **Authorization/RBAC**: not a place to replace RoleBindings/ClusterRoleBindings for granting API permissions.
- **Scheduler**: does not select a node for a Pod; it can inspect/transform the Pod before the scheduler sees it.
- **Deployment controller**: does not maintain replicas; it only participates on resource write requests.
- **kubelet/CRI**: does not pull images or run containers.
- **NetworkPolicy**: does not filter TCP/UDP connections between Pods.
- **CSI provisioner**: does not create volumes itself; admission can validate a PVC or related policies.
- **Runtime application policy**: does not inspect individual business HTTP requests of the application.

Admission can **reject or modify desired state before storage**; controllers and runtime perform the subsequent work. Therefore, "`kubectl apply` succeeded" does not mean "Pod is Running/Ready".

### 2.3. Authentication, Authorization, Admission: Three Different Conclusions

| Layer | Question | Example Error / Evidence |
| --- | --- | --- |
| Authentication | Which principal does this credential represent? | Missing/expired/wrong-audience token → typically HTTP 401 |
| Authorization | Is the principal allowed to `create pods` in this namespace? | RBAC deny → typically HTTP 403 with User/verb/resource/namespace |
| Admission | Is the object allowed to be created/modified/deleted by policy? Does it need mutation first? | PodSecurity reject, quota, webhook deny, CEL validation |
| Schema/API validation | Are resource/field/enum/types valid per API? | Invalid field, wrong type, immutable field, validation error |
| Persistence | Was the request successfully written to storage? | API response, object `resourceVersion`/UID, subsequent GET |
| Reconciliation | Does a controller create real workloads per desired state? | Deployment/ReplicaSet Events, Pod scheduling, image pull, probes |

HTTP status codes **alone are not enough** to classify every case. A webhook policy may return `Forbidden`, while an API validation error typically returns `Invalid`. Always read the **reason/message, resource, operation, webhook/policy name, and related Events**.

## 3. Which Operations Invoke Admission?

### 3.1. Operations per AdmissionReview API

Admission webhooks typically declare operations:

```text
CREATE
UPDATE
DELETE
CONNECT
```

Examples:

- `CREATE`: creating Pods, Deployments, Services, PVCs, ConfigMaps.
- `UPDATE`: modifying existing objects via PUT or PATCH per API semantics.
- `DELETE`: deleting resources; a webhook with matching rules can inspect deletion requests.
- `CONNECT`: connections to supported subresources, such as exec/portforward flows depending on API and webhook configuration.

**Note:** In admission webhook `rules[].operations`, **there is no separate operation named `PATCH`**. An HTTP PATCH or `kubectl apply` updating an existing object can be processed as the `UPDATE` admission operation. Conversely, applying a non-existent object goes through creation and the `CREATE` operation.

### 3.2. GET/LIST/WATCH Do Not Undergo Object Admission Checks on the Write Path

```text
GET   /api/v1/namespaces/apps/pods/api-1
LIST  /api/v1/namespaces/apps/pods
WATCH /api/v1/namespaces/apps/pods?watch=true
```

These **read** requests still undergo authentication/authorization and other API mechanisms, but **do not go through mutating/validating object admission like create/update/delete**.

Consequences:

- You cannot use a ValidatingAdmissionWebhook to "block reading Secrets" the way it blocks Pod creation.
- To restrict `get/list/watch secrets`, use **RBAC/authorization**, not Pod admission policies.
- Admission webhooks are not the place to log every `GET` in a cluster; use Kubernetes audit, API server metrics, and other policies.

### 3.3. PATCH, Server-Side Apply, and Generated Writes

`kubectl apply -f deployment.yaml`:

- If the object does not exist: may result in a create operation.
- If the object already exists: may result in an update operation (PATCH/server-side apply).
- Admission evaluates **the corresponding object during the CREATE/UPDATE operation**, not just "the initial YAML file".
- Mutation/validation can cause the stored object to **differ from the submitted manifest**.
- Webhooks may run for objects **created later by controllers**, such as ReplicaSets/Pods.

Do not assume there is only a single admission event for the entire journey "apply Deployment → 3 Pods". That can involve **multiple independent API writes**.

### 3.4. Deleting Objects Also Involves Finalizers

A `DELETE` request allowed by admission **does not mean the resource disappears immediately**. Finalizers, owner references, garbage collection, and controller cleanup can delay actual object deletion.

Conversely, an admission webhook rejecting the `DELETE` operation can prevent the delete command from being accepted. When a resource is `Terminating`, inspect `deletionTimestamp`, finalizers, namespace controller, and storage/networking dependencies—**do not blame admission for every deletion issue**.

## 4. API Requests Processed According to Desired State

### 4.1. Admission Happens Before Controller Execution

A Deployment manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: example.invalid/api:version
```

This manifest is **illustrative only; do not apply it** because the image is fake. When the API receives the Deployment creation:

1. Authenticates the principal and checks permission to create Deployments in the namespace.
2. Applies API validation/defaulting/admission steps appropriate for the Deployment resource.
3. If successful, stores the Deployment.
4. The Deployment controller observes it and creates a ReplicaSet via **another API request**.
5. The ReplicaSet controller creates Pods via **other API requests**, which may be rejected by Pod admission policies.

**Deployment `Created` does not prove Pods `Created`.** A policy matching only `pods` may not reject the initial Deployment, yet reject Pods spawned by the ReplicaSet.

### 4.2. Same Intent, Multiple Control Stages

```mermaid
sequenceDiagram
    participant U as Developer
    participant API as API Server
    participant ADM as Admission
    participant DC as Deployment Controller
    participant RS as ReplicaSet Controller
    U->>API: CREATE Deployment
    API->>ADM: Check Deployment
    ADM-->>API: Allow or deny
    API-->>U: Deployment stored (if allowed)
    DC->>API: CREATE ReplicaSet
    API->>ADM: Check ReplicaSet
    ADM-->>API: Allow or deny
    RS->>API: CREATE Pod
    API->>ADM: Check Pod
    ADM-->>API: Allow or deny
    Note over RS,API: Pod denied -> ReplicaSet FailedCreate Event
```

Simplified diagram to illustrate **multiple admission points**, not internal API details. On error, inspect Deployment, ReplicaSet, and Pod Events. If a Pod was never accepted by the API server, there will be **no Pod object** for `kubectl logs`.

### 4.3. Admission Does Not Automatically Fix Past Resources

When a platform team enables a new policy, it generally affects **matching new requests**. An already-running Pod may continue running even though its configuration would be rejected if created today. Problems can surface during rollouts, when an autoscaler increases replicas, or when node failure forces a new Pod to be created.

Therefore, policy rollouts must inventory **both existing objects** and **object-recreation paths** (Deployments, DaemonSets, StatefulSets, Jobs, CronJobs, operators).

## 5. Mutating Admission: Modifying Objects Before Storage

### 5.1. What Is Mutation?

Mutating admission can:

- Fill organizational default labels/annotations.
- Add certain `securityContext` fields when permitted by policy design.
- Inject sidecars or env vars into Pods.
- Standardize metadata and default resources under suitable conditions.
- Add information for subsequent validating policies to evaluate.

Example user submission:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: apps
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
```

A configured mutating webhook might add:

```yaml
# Illustrative post-mutation metadata snippet, not a full Pod manifest
metadata:
  labels:
    app.kubernetes.io/managed-by: platform
    owner-team: web-platform
```

That is **only an example if the cluster has a corresponding policy**. Kubernetes does not automatically add these two labels to every Pod.

### 5.2. Mutation Does Not Mean Allowed to Bypass Validation

A webhook adding `securityContext.allowPrivilegeEscalation: false` may help a Pod satisfy policy. However, if a webhook adds an invalid configuration, final validation steps can still reject the object.

When investigating data that was "auto-modified", compare:

1. Client-rendered manifest (Helm/Kustomize/GitOps).
2. Server-side dry-run result.
3. Stored object via `kubectl get -o yaml`.
4. `managedFields`, controller annotations, and audit/owner info if available.

Do not assume every difference is a mutating webhook: **API defaulting**, conversion, field management, and controller updates can also alter objects.

### 5.3. Mutation Can Run in Multiple Passes

Kubernetes has `reinvocationPolicy: IfNeeded` for mutating webhooks in appropriate situations. A mutator can be called again if prior/subsequent mutations change the object under matching conditions.

Thus, webhooks should be designed to be **idempotent**:

```text
mutate(mutate(object)) == mutate(object)
```

For example, sidecar injection must not create **duplicate sidecars** if the webhook is reinvoked. Do not rely on arbitrary invocation order between independent webhooks to create business dependencies; design logic that is testable and stable.

### 5.4. When Should You NOT Mutate?

Mutation alters workload configuration automatically. The following cases require special caution:

- Injecting auxiliary containers with their own resource requests/limits and lifecycle, affecting scheduling.
- Injecting tokens/secrets/credentials not belonging to the application's permissions.
- Automatically rewriting image registries/tags without provenance policy.
- Automatically increasing CPU/memory/quota, driving cluster resource consumption.
- Modifying Pod selectors, volume mounts, or immutable fields causing update errors.
- Mutations depending on out-of-cluster requests with uncontrolled latency/timeouts.

For security requirements needing clear feedback, you may prefer **validation requiring explicit configuration** instead of "silently fixing" developers' manifests.

## 6. Validating Admission: Allowing or Rejecting Objects

### 6.1. Validation Evaluates the Object After Relevant Mutations

Validating admission checks the object against admission plugin or extension rules. It can reject an object for:

- Running `privileged: true` against Pod Security policy.
- Insufficient `requests/limits` per LimitRange/ResourceQuota.
- Disallowed organization image.
- Missing mandatory ownership labels.
- Attempting to create a resource in a `Terminating` namespace.
- Failing a custom validation rule (CEL/webhook).
- Deleting an object prohibited by data governance policy.

A validating admission webhook returns allow/deny; **it is not the place to directly modify objects via JSONPatch** like a mutating webhook.

### 6.2. Validation Is Not Complete Business Correctness

A Pod passing admission can still experience:

- Image pull failures (`ImagePullBackOff`).
- Missing storage backend, PVC Pending.
- Readiness/liveness failures, app panics.
- Unschedulable due to node affinity/taints/resources.
- NetworkPolicy blocking DB access.
- RBAC 403 when calling the Kubernetes API.
- Valid security configuration while the application has vulnerabilities.

**Admission PASS is a configuration control gate**, not end-to-end workload QA.

### 6.3. Denials Can Have Many Causes

| Situation | Where to Check |
| --- | --- |
| User lacks permission to create Pods | **Authorization/RBAC**, not validation |
| Has permission to create Pods, but policy forbids hostNetwork | **Admission validation** |
| YAML field has wrong type | **API schema/validation** |
| Pod has valid spec, but nodes lack memory | **Scheduler**, after admission |
| PVC has enough quota, but CSI exhausted cloud quota | **Provisioning/controller**, after admission |
| Webhook unreachable, `failurePolicy: Fail` | **Admission infrastructure failure** |
| Webhook explicit deny with `failurePolicy: Ignore` | **Still denied** because it is a policy decision, not a webhook call error |

Do not use the phrase "admission rejected it" to obscure the root cause. Record **which policy/webhook, which operation, and which field** caused the error.

## 7. Built-in Admission Controllers

### 7.1. Common Built-in Controllers

| Admission Controller | General Role | Example |
| --- | --- | --- |
| `NamespaceLifecycle` | Prevents creating resources in deleting or invalid namespaces | Namespace `Terminating` |
| `ServiceAccount` | Assigns `default` SA if Pod omits it and handles related setup | `spec.serviceAccountName`, token projection |
| `LimitRanger` | Applies default/min/max resources per LimitRange | Fills default requests/limits, rejects outside min/max |
| `ResourceQuota` | Controls aggregate namespace resource usage | Exhausted Pod/PVC count or requests.cpu quota |
| `PodSecurity` | Applies Pod Security Admission via namespace labels | Enforces/warns/audits Pod Security Standards |
| `MutatingAdmissionWebhook` | Invokes configured mutating webhooks | Organizational injection/defaulting |
| `ValidatingAdmissionWebhook` | Invokes validating webhooks | Organizational image/policy checks |
| `ValidatingAdmissionPolicy` | Evaluates CEL-declared policies when configured/bound | Checks labels/fields per rules |

Available controllers and enabled states depend on **control plane version/configuration**; do not assume every plugin is enabled on a real cluster.

### 7.2. `LimitRanger` and `ResourceQuota` Differ

`LimitRanger` can default and check Pod/container resource requests. `ResourceQuota` evaluates resource usage in a namespace against a quota.

Examples:

- A Pod missing `resources.requests.cpu` may be given a default by a LimitRange (if configured).
- A Pod with a valid individual CPU request can still be rejected if total requests in the namespace exceed quota.
- Even if admission allows Pod creation, the scheduler may still fail to find a node with enough CPU/memory.

Do not confuse **namespace quota** with **node capacity** or **cloud storage quota**. These limits control different stages.

### 7.3. `NamespaceLifecycle`

If a namespace is `Terminating`, certain namespaced `CREATE` requests can be rejected; this does not necessarily involve RBAC or security webhooks. Inspect:

```bash
kubectl get namespace TARGET_NAMESPACE -o yaml
```

Substitute a namespace you are permitted to inspect. Do not try to strip namespace finalizers or recreate a Terminating namespace to bypass policy; investigate cleanup/ownership through proper procedures.

## 8. Pod Security Admission (PSA): Namespace-Level Policy

### 8.1. Three Pod Security Standards Levels

- **Privileged**: least restrictive level.
- **Baseline**: prevents common privileged configurations, such as privileged containers and many dangerous capabilities.
- **Restricted**: stricter, typically requiring Linux non-root, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, and appropriate seccomp.

A common mistake is thinking `readOnlyRootFilesystem: true` is a **default requirement of PSS Restricted**. It is good hardening, but **not mandatory in the standard Restricted criteria**; organizations may add separate policies requiring it.

### 8.2. Three Modes: enforce, warn, audit

A namespace can have labels:

```yaml
# Namespace metadata.labels snippet; DO NOT APPLY on shared namespaces
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

- `enforce`: rejects Pod create/update requests not meeting the corresponding policy, subject to PSS/PSA exemptions.
- `warn`: returns violation warnings in the API response when the request is checked.
- `audit`: records annotations/audit evidence per configuration to observe violations.
- `*-version`: selects the corresponding PSS version or `latest`.

**Distinction needed:** Pod Security Admission evaluates workloads and Pod templates according to the plugin's own rules; workload controllers like Deployments may receive warnings/audits for their Pod template, while **enforcement when the controller actually creates Pods** is where `FailedCreate` errors are commonly observed. Do not assume every Deployment is always blocked right at the Deployment creation request.

### 8.3. Namespace Labels Do Not Grant Permission to Bypass RBAC

Someone with permission to label namespaces can affect PSA if policy/governance does not prevent it. Therefore, permission to update `namespaces` is a **sensitive cluster-scoped permission**. Application teams should not be allowed to arbitrarily change `pod-security.kubernetes.io/enforce` on shared namespaces.

In addition, PSA supports control-plane exemptions; do not treat a `restricted` label as certainty that every Pod is checked identically. Actual policies and audits must be reviewed.

### 8.4. When PSA Is Not Enabled

If a cluster does not use PSA or has deployed Kyverno/Gatekeeper instead, adding `pod-security.kubernetes.io/warn=restricted` to a lab namespace might **produce no warnings**. This is an **environmental check result**, not a reason to install an admission controller yourself or alter the cluster.

## 9. Dynamic Admission Webhooks: Extending Policy

### 9.1. Webhooks Are Registered via Cluster-Level Objects

Resources:

- `MutatingWebhookConfiguration`: configures one or more mutating webhooks.
- `ValidatingWebhookConfiguration`: configures one or more validating webhooks.

These are **cluster-scoped resources**. A single configuration can affect requests from many namespaces/kinds if matching is overly broad.

```mermaid
flowchart LR
    APIS["kube-apiserver"] --> MATCH["Match webhook: operation/group/version/resource/selector"]
    MATCH -->|"match"| SERVICE["Admission webhook HTTPS service"]
    SERVICE --> REVIEW["AdmissionReview response"]
    REVIEW -->|Mutating allowed + patch| APIS
    REVIEW -->|Validating allowed/denied| APIS
    MATCH -->|"no match"| SKIP["Skip this webhook"]
```

A webhook server needs valid TLS, a Service endpoint reachable from the API server, and controlled latency/availability. A policy webhook is not just YAML; it is also **a synchronous dependency in the API write path**.

### 9.2. `rules` Structure and Matching

Incomplete snippet, **for reading only**:

```yaml
webhooks:
  - name: validate-pods.platform.example
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    matchPolicy: Equivalent
    timeoutSeconds: 3
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
```

A complete `ValidatingWebhookConfiguration` also needs `clientConfig`, selectors, and API-required fields. **Do not apply this fragment**. Key points:

- `operations`: CREATE/UPDATE/DELETE/CONNECT.
- `apiGroups/apiVersions/resources`: match exact API group/version/resource.
- `scope`: `Namespaced`, `Cluster`, or `*` per API.
- `matchPolicy: Equivalent`: supports matching equivalent versions via API mechanisms; does not mean all resources/kinds are equivalent.
- `timeoutSeconds`: call time limit.
- `failurePolicy`: handles webhook invocation errors, not explicit deny decisions.
- `sideEffects`: declares potential side effects to support dry-run.

### 9.3. `namespaceSelector` and `objectSelector`

`namespaceSelector` can select requests by labels on the namespace containing a namespaced resource; for the Namespace resource itself, matching follows rules applying to the Namespace object's labels. `objectSelector` inspects labels on matching objects during create/update.

These two selectors are useful for canary rollouts, e.g., checking only namespaces labeled `policy.platform.example/enabled=true`. However, **do not use an easily user-added/removed object label as the sole security boundary** if the target actors have permission to modify labels themselves. An actor could change labels to evade the webhook if policy matching relies only on labels they control.

If using `namespaceSelector` for security policy, you must govern who can attach/edit namespace labels. For critical policies, review exemptions, selectors, and coverage across CREATE/UPDATE/DELETE.

### 9.4. `reinvocationPolicy` of Mutating Webhooks

A mutating webhook can declare `reinvocationPolicy: IfNeeded`. When reinvoked under the rules, it must:

- Be idempotent and not inject duplicates.
- Not rely on arbitrary ordering of webhooks outside the contract.
- Handle objects that may already have been modified by other webhooks.
- Not assume a request only undergoes one mutation pass.
- Bound latency and external operations.

Do not use webhooks to create cloud resources or send emails directly because admission requests may be tested via `dryRun`, retried, or later rejected. Design webhooks to have **no side effects** and separate async reconciliation when needed.

### 9.5. `AdmissionReview` Is the Webhook Contract

Webhooks typically receive JSON with a conceptual form:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "example-request-uid",
    "operation": "CREATE",
    "namespace": "apps",
    "resource": {
      "group": "",
      "version": "v1",
      "resource": "pods"
    },
    "dryRun": true
  }
}
```

This is a **simplified sample**, not a complete valid AdmissionReview to send manually: a real request also contains `userInfo`, `object`/`oldObject`, `options`, and fields per operation. The webhook response must return **the same request UID**, the `allowed` decision, and, if a mutating webhook, a patch in a supported format when applicable.

**Security:** AdmissionReview may contain the submitted object's content, including sensitive data for resources like Secrets. Do not log raw AdmissionReviews, bearer tokens, `Secret.data`, or unnecessary user data.

## 10. Webhook Fail-Open / Fail-Closed: Operational Impact

### 10.1. `failurePolicy: Fail`

When a webhook **fails to be called successfully** (timeout, TLS/certificate error, Service endpoint unavailable, invalid response, network error), `failurePolicy: Fail` can cause the request to be rejected.

Advantage: policies are not bypassed simply because the webhook is down.

Risk: if the webhook matches too broadly and fails, many CREATE/UPDATE operations on the cluster can stop, affecting Deployments, autoscaling, controllers, namespaces, and emergency operations.

### 10.2. `failurePolicy: Ignore`

When a webhook invocation encounters an error, `Ignore` allows the API server to **ignore that webhook's error and continue the pipeline** via applicable mechanisms.

Advantage: reduces cluster-wide outage risk due to webhook connectivity loss.

Risk: requests may go unchecked by the intended policy, creating an enforcement gap.

**Critically important:** `failurePolicy: Ignore` **does not mean ignoring an `allowed: false` decision** if the webhook returns a valid explicit deny. It applies to **invocation/evaluation errors**, not turning every policy violation into allowed.

### 10.3. Choosing Based on Each Policy's Risk

| Policy | Trade-off to Evaluate |
| --- | --- |
| Blocking privileged Pods in sensitive zones | Fail-closed may fit, but requires HA and governed break-glass |
| Auto-adding non-critical labels | Can prioritize availability, depending on audit requirements |
| Mandatory image provenance verification | Balance fail-closed, caching, outage scenarios, and emergency mechanisms |
| Telemetry sidecar injection webhook | If unavailable, should all app rollouts be blocked? |
| Webhook across all ConfigMaps/Secrets | Very sensitive regarding scale, availability, and data exposure |

No single `failurePolicy` is always right for every use case. You need an SLO, owner, on-call rotation, outage testing, and a webhook rollback plan.

### 10.4. Timeout/TLS/Service Endpoint

A webhook on the API write path depends on:

- Correct `clientConfig.service.name/namespace/path/port`.
- Service having EndpointSlices and Ready Pods.
- API server able to reach the Service over the network/control-plane path.
- Valid webhook TLS certificate and `caBundle`; certificate having the right SAN.
- `timeoutSeconds` sufficient for normal processing without stretching requests indefinitely.
- Webhook RBAC/service account having enough permissions to read required data, without overly broad grants.
- Backend queries not hanging the webhook when external dependencies fail.

On timeout or TLS errors, **do not set `insecureSkipTLSVerify` or disable the whole policy** as a quick fix. For admission webhooks, fix the CA/certificate, networking, or provider health through platform procedures.

## 11. ValidatingAdmissionPolicy: Declarative Validation with CEL

### 11.1. Role of ValidatingAdmissionPolicy

`ValidatingAdmissionPolicy` (VAP) uses **Common Expression Language (CEL)** to express certain validation rules directly in the Kubernetes admission pipeline, instead of calling a custom webhook server for every request.

In modern Kubernetes versions providing the corresponding `admissionregistration.k8s.io/v1` API, VAP is used for validation conditions on objects and requests; check your cluster version documentation to determine support status.

VAP **is not a mutating webhook** and does not edit objects. It suits static/deterministic policies, such as:

- Requiring ownership labels.
- Forbidding specific fields in manifests.
- Requiring parameter limits expressible in CEL.
- Checking correlations between object fields.
- Constraining a resource type and specific namespace scope.

Cases requiring out-of-cluster data, network queries, or complex side-effect logic may need a different architecture; do not assume CEL can call external services.

### 11.2. Policy and Binding Are Two Separate Resources

- `ValidatingAdmissionPolicy`: defines rules, match constraints, validations, and failure policy.
- `ValidatingAdmissionPolicyBinding`: binds the policy to a target scope/params and `validationActions`.

Both are **cluster-scoped resources**; do not create them in this lab.

Example **for reading only, do not apply**:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-team-label-on-configmaps
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["configmaps"]
  validations:
    - expression: "has(object.metadata.labels) && 'team' in object.metadata.labels"
      message: "ConfigMap must have metadata.labels.team"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-team-label-in-training
spec:
  policyName: require-team-label-on-configmaps
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        policy.platform.example/training: "true"
```

Logic illustrated by the example:

1. Policy checks ConfigMap CREATE/UPDATE and requires `metadata.labels.team`.
2. Binding selects only namespaces labeled `policy.platform.example/training="true"`.
3. `validationActions: [Warn, Audit]` enables observation before moving to rejection.
4. To enforce, an appropriate binding/action such as `Deny` is needed per API rules and review.
5. **The manifest is not applied automatically in this lesson**; names/labels only illustrate organizational policies.

Do not assume every VAP can replace every dynamic webhook. Admission policy/version support, `paramKind`, `matchConditions`, and evaluation semantics must be verified against the cluster in operation.

### 11.3. `Warn`, `Audit`, `Deny`, and `failurePolicy`

| Concept | Meaning |
| --- | --- |
| `validationActions: [Warn]` | Warns about validation violations in the API response |
| `validationActions: [Audit]` | Records info into audit annotations per system capability |
| `validationActions: [Deny]` | Rejects the request when validation fails |
| `failurePolicy: Fail` | On policy evaluation errors under applicable conditions, leans toward not ignoring |
| `failurePolicy: Ignore` | Ignores evaluation errors per API semantics; does not mean a false boolean rule is always allowed |

Do not arbitrarily combine `Deny` and `Warn` in one binding; the API restricts action combinations because warning and denial contents would overlap. Every policy needs review of its expressions, match scope, fail/deny semantics, and permission to modify Bindings.

### 11.4. CEL Reduces External Dependencies but Does Not Eliminate Policy Governance

VAP does not need a separate webhook server for simple CEL rules, reducing certain network/TLS failure points. However, an overly broad policy or buggy expression can still reject many requests. Rollout principles still apply:

- Use narrow match scopes and canary namespaces.
- Test expressions with objects having and lacking optional fields.
- Observe `Warn/Audit` before `Deny` when appropriate.
- Test both CREATE and UPDATE, and delete cases if covered by policy.
- Maintain owners, version control, approvals, and rollback.
- Do not allow application teams to create/modify cluster-wide VAPBindings without governance.

## 12. Dry-Run: Passing Through Admission Without Storing State

### 12.1. How Do Client Dry-Run and Server Dry-Run Differ?

| Mode | Main Behavior | Does Not Prove |
| --- | --- | --- |
| `--dry-run=client` | Builds/yields the object client-side, **does not execute server-side admission of a write request** | That RBAC/admission/quotas on the API server will allow it |
| `--dry-run=server` | Sends a `dryRun` request to the API server, passing through applicable authentication/authorization, defaulting/schema/admission | That the object was persisted, Pods were created, or app is Ready |
| Real apply | Sends a write request so the API server can persist the object | That controllers have reconciled successfully |
| `kubectl get ... -o yaml` after write | Reads the stored object | That workload data plane is healthy or security is assured |

**Nuance:** Some client dry-run commands may still contact the API server for discovery/schema depending on kubectl/flags. However, they **do not submit a write request for admission processing** like server dry-run.

### 12.2. Example with a ConfigMap

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=client -f cm-admission-demo.yaml -o yaml

kubectl --context=kind-lab-k8s create \
  --dry-run=server -f cm-admission-demo.yaml -o yaml
```

Server dry-run is how to test whether the **real API server** accepts an object under current policies, within the limits of the tested request/operation. It does not guarantee a real apply later will have the same outcome: policies, quotas, namespaces, webhook health, and object state can change in between.

### 12.3. Webhook Side Effects and Dry-Run

For a webhook matching a dry-run request:

- `sideEffects: None`: the webhook commits to having no side effects.
- `sideEffects: NoneOnDryRun`: the webhook knows how to avoid side effects when `dryRun=true`.
- Incompatible side-effects declarations can cause the API server to **reject dry-run requests**, rather than running a webhook with unintended side effects.

A proper webhook must respect `AdmissionReview.request.dryRun` and produce no side effects during dry-run. This is why you **should not use admission webhooks to send emails, create cloud disks, edit business databases, or trigger out-of-API workflows**.

### 12.4. Mutation and Quota in Server Dry-Run

Server dry-run can return an object after admission/defaulting without writing state. Applicable admission checks still run and can reject; the request does not commit resources and does not perform normal persistence effects.

Do not use "dry-run PASS" as proof that quotas/backends will always have enough room for the real apply. It also does not check image pulls, CSI attaches, Pod scheduling, or readiness.

### 12.5. Separating Validation from Rollout

A good workflow:

```text
Render manifest (Helm/Kustomize)
       |
       v
Client syntax/schema checks
       |
       v
Server dry-run in target cluster/namespace
       |
       v
Review object after defaulting/mutation
       |
       v
Real apply per change process
       |
       v
GET stored object, read Events/controllers
       |
       v
Runtime/probes/SLO verify workload
```

Do not skip the "GET stored object" step because server dry-run does not prove the object exists.

## 13. Example Analysis: A Pod Before and After Admission

### 13.1. Case Where a Mutating Webhook Adds Defaults

Assume the cluster has a policy populating the `owner-team` label and adding appropriate securityContext fields. The user submits:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: team-a
spec:
  containers:
    - name: web
      image: nginx:stable-alpine
```

Server dry-run might show:

```yaml
# Hypothetical result snippet after defaulting/mutation
metadata:
  labels:
    owner-team: team-a
spec:
  containers:
    - name: web
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

If after mutation the Pod still fails a validating rule, the request can be rejected **and the Pod is not stored**. Do not assume every cluster has this mutator; the example is for analysis only.

### 13.2. Invalid Schema Case

A manifest where `Pod.spec.containers` is not a list or `containerPort` receives a string instead of a number can fail at schema/API validation.

This is **not necessarily admission policy**. Similarly, modifying an immutable field invalidly can be rejected by API validation even with no webhooks present.

### 13.3. Missing RBAC Permission Case

If a user lacks `create pods` in `team-a`, the API can return `Forbidden` **before object admission becomes relevant**. Do not change PSA labels or webhooks for a "User X cannot create resource pods" error.

### 13.4. Admission Deny Case

If a user has permission to create Pods and the object fits the schema, but PSA Restricted sees a container with `allowPrivilegeEscalation: true` or missing `capabilities.drop ALL`, policy can reject it. You must fix the **Pod template/image/securityContext**, not grant extra RBAC permissions since authorization already succeeded.

### 13.5. Deployment Succeeds but ReplicaSet Hits FailedCreate

Symptoms:

```text
deployment.apps/payments-api created
kubectl rollout status deployment/payments-api -> timeout
kubectl get pods -> no new Pods
ReplicaSet Events -> FailedCreate: violates PodSecurity...
```

When this happens:

1. Read the Deployment and ReplicaSet owner/desired replicas.
2. Read `kubectl describe replicaset` and Events.
3. Compare the Pod template against PSS/admission policies.
4. Fix the manifest/source of truth; roll out again.
5. Do not look for Pod logs if Pods were never created by the API server.

This is practical proof that admission sits **on each API write**, not only on the initial `kubectl apply` command.

## 14. Lab A — Observing Pre-Configured Admission (Read-Only)

### 14.1. Prerequisites and Preflight

- Use an authorized **dev/lab** cluster, not production.
- Have `kubectl` with an identified context.
- Have permission to read API discovery/namespaces and optionally read webhooks/VAP if allowed by the platform.
- **Do not modify** cluster-level resources when finding policies affecting workloads.

The following commands use the context name **`kind-lab-k8s`** as a placeholder; replace it with your verified real context.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes
kubectl --context=kind-lab-k8s get namespace default --show-labels
```

Inspect `pod-security.kubernetes.io/enforce/warn/audit` labels if present. Do not assume a namespace without labels has no admission: control plane defaults, another policy engine, or exemptions may still apply.

### 14.2. API Discovery and Admission Resources

```bash
kubectl --context=kind-lab-k8s \
  get --raw /apis/admissionregistration.k8s.io

kubectl --context=kind-lab-k8s \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context=kind-lab-k8s \
  auth can-i list validatingwebhookconfigurations.admissionregistration.k8s.io

kubectl --context=kind-lab-k8s \
  auth can-i list mutatingwebhookconfigurations.admissionregistration.k8s.io
```

If VAP APIs do not exist on an older cluster or the feature is disabled, record the version/capability instead of creating CRDs manually. Kubernetes built-in APIs should not be "installed" via learner-created CRDs.

### 14.3. Inspect Webhooks If Permitted

```bash
kubectl --context=kind-lab-k8s get validatingwebhookconfigurations
kubectl --context=kind-lab-k8s get mutatingwebhookconfigurations
kubectl --context=kind-lab-k8s \
  get validatingwebhookconfiguration APPROVED_WEBHOOK -o yaml
```

Replace `APPROVED_WEBHOOK` with an actual name and only when permitted to view it. Read:

- `webhooks[].name` and operating owner/team.
- `rules.operations/apiGroups/apiVersions/resources/scope`.
- `namespaceSelector/objectSelector`.
- `failurePolicy` and `timeoutSeconds`.
- `sideEffects` and `reinvocationPolicy` if mutating.
- `clientConfig.service`, `caBundle` (**do not copy certificates into reports**).
- `matchConditions` if present.

Do not read/write webhook backend secrets or edit webhooks just to make a lab pass.

### 14.4. Inspect ValidatingAdmissionPolicy If Supported by the API

```bash
kubectl --context=kind-lab-k8s \
  get validatingadmissionpolicies
kubectl --context=kind-lab-k8s \
  get validatingadmissionpolicybindings
```

If the command reports `the server doesn't have a resource type` or `Forbidden`, classify accurately: **API not served** vs. **lacking read permission**. Do not escalate privileges and do not infer from one result that all admission is disabled.

### 14.5. Recording Table

| Mechanism Group | Verified Present? | Scope/Rules to Observe | Risk If Misconfigured |
| --- | --- | --- | --- |
| Namespace/PSA labels | Yes/no | enforce/warn/audit/version | New Pods rejected or policies bypassed |
| Mutating webhooks | Yes/no/no permission | operations, selectors, sideEffects | Inconsistent injection, timeout |
| Validating webhooks | Yes/no/no permission | operations, failurePolicy, match | Broad denials or fail-open |
| VAP/CEL | Yes/no/unsupported | validations, bindings, actions | Out-of-scope deny/warn |
| LimitRange/Quota | Per namespace, if readable | defaults, limits, quotas | Admission rejection due to capacity/quota |
| Owner/monitoring | Per platform | On-call, SLO, failover | Unowned outage |

**Lab A PASSES** when you can identify which mechanisms/versions are actually present and where they sit in the API write pipeline; you do not need every admission type present.

## 15. Lab B — Server Dry-Run Before Safely Writing a ConfigMap

### 15.1. Permissions and Dedicated Namespace

Perform only on a dev/lab cluster and when the namespace name **has no other owner**:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace admission-flow-lab
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

Only if `get namespace admission-flow-lab` returns `NotFound` and you have permission, create it:

```bash
kubectl --context=kind-lab-k8s create namespace admission-flow-lab
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  auth can-i create configmaps
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  auth can-i update configmaps
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmaps
```

If the namespace already exists, **do not use it** before verifying ownership, quotas, and existing policies. Do not pick a production namespace instead.

### 15.2. ConfigMap Manifest Without Sensitive Data

Save `cm-admission-demo.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: admission-demo
  namespace: admission-flow-lab
  labels:
    app.kubernetes.io/name: admission-demo
    lesson: admission-002
data:
  message: "safe-api-write-demo"
  version: "v1"
```

This ConfigMap contains no Secrets, tokens, or business data. It lets you observe admission for a `CREATE` operation without running containers or creating persistent volumes.

### 15.3. Step One: Client Dry-Run

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=client -f cm-admission-demo.yaml -o yaml
```

Expect the ConfigMap structure rendered client-side. **There is no proof** from this step that the API server, RBAC, and cluster admission allow creating the ConfigMap.

### 15.4. Step Two: Server Dry-Run

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f cm-admission-demo.yaml -o yaml
```

Expected if policy/permissions allow: the API server returns the dry-run object (potentially with server-defaulted/mutated fields). If rejected, **stop** and read the reason: RBAC, quota, policy, schema, or webhook failure.

Verify it was not persisted:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo
```

Expect `NotFound` **if no other actor created an object with the same name**. `NotFound` is valid evidence that dry-run did not store the ConfigMap.

### 15.5. Step Three: Real Creation Once Server Dry-Run Is Valid

```bash
kubectl --context=kind-lab-k8s create \
  -f cm-admission-demo.yaml

kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo -o yaml

kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.resourceVersion}{"\n"}'
```

Now the resource has a UID/`resourceVersion` and appears via GET. **This is a completely different state** from server dry-run. No Pod needs to be run to complete this lab.

### 15.6. Step Four: Test UPDATE/Annotation with Server Dry-Run

An UPDATE also goes through applicable authorization/admission. Test on the lab ConfigMap:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  annotate configmap admission-demo \
  lesson.example.invalid/reviewed=yes \
  --dry-run=server -o yaml
```

If valid, the output includes the new annotation **in the dry-run object**; running GET on the object will not show the annotation yet because it was not persisted:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo -o yaml
```

When permitted to update the real lab object:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  annotate configmap admission-demo \
  lesson.example.invalid/reviewed=yes

kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmap admission-demo -o yaml
```

If a webhook/validation rejects the update, stop and read the message. Do not delete/edit webhooks just because a lab annotation is disallowed.

### 15.7. Results Table

| Stage | API Write Committed? | Server-Side Admission Involved? | What to Verify |
| --- | --- | --- | --- |
| Client dry-run | No | No for the write request | Client YAML displayed |
| Server dry-run CREATE | No | Yes, per matching/policy and dry-run limits | Response/error, object not yet present |
| Real CREATE | Yes if accepted | Yes | GET ConfigMap exists, UID/resourceVersion |
| Server dry-run UPDATE | No | Yes | Annotation only in dry-run result |
| Real UPDATE | Yes if accepted | Yes | Annotation appears in GET |

**Lab B PASSES** when you can demonstrate the difference between **allowing a request**, **modifying an object**, and **persisting an object to the API**; specific mutating/validating webhooks do not need to exist to complete the exercise.

## 16. Lab C — Observing Pod Security Warnings via Dry-Run, Without Creating Risky Pods

### 16.1. Enable Warnings Only in the Lab Namespace

This lab is optional and should only be performed when `admission-flow-lab` is under your sole ownership. If permitted to modify labels on the namespace **you created yourself**:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s \
  get namespace admission-flow-lab --show-labels
kubectl --context=kind-lab-k8s \
  label namespace admission-flow-lab \
  pod-security.kubernetes.io/warn=restricted
```

**Do not change `enforce`**, do not modify other namespaces, and do not lower policies because a lab was denied. If the namespace already has a `warn` label or the org forbids editing namespace labels, skip Lab C. The `warn` label does not replace authorization and does not indicate what level `enforce` is set to on the cluster.

### 16.2. Pod Manifest for Warning Inspection — DO NOT APPLY

Save `pod-psa-review-only.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-review-only
  namespace: admission-flow-lab
  labels:
    lesson: admission-002
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 60"]
```

This manifest omits several `securityContext` fields required by Restricted, though it **does not request `privileged`**. Even so, it is **for server dry-run only**—do not deploy it for real.

### 16.3. Run Server Dry-Run Only

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f pod-psa-review-only.yaml -o yaml
```

Possible outcomes:

- Returns warnings from PSA `warn=restricted` about missing `allowPrivilegeEscalation: false`, `drop ALL`, `runAsNonRoot`, seccomp, and related fields.
- Rejected if `enforce` or another policy blocks it.
- No warning if PSA is disabled, exemptions exist, or the environment is designed differently.
- Errors from webhook/RBAC/namespace if other dependencies are invalid.

**Not all clusters necessarily print the same message or use the same PSS version.** Do not use `--validate=false` to try bypassing server admission. This dry-run command **creates no Pod**.

### 16.4. Positive Control: Pod Meeting Restricted Basic Linux Fields

Save `pod-psa-compliant-dry-run.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-compliant-review
  namespace: admission-flow-lab
  labels:
    lesson: admission-002
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

Run **dry-run**, do not create a Pod:

```bash
kubectl --context=kind-lab-k8s create \
  --dry-run=server -f pod-psa-compliant-dry-run.yaml -o yaml
```

Expected: the compliant sample produces **few or no** Restricted warnings if the environment uses matching PSS. If organizational policies additionally require image registries, resources, specific labels, or other constraints, the command can still be rejected. Do not treat a passing dry-run as proof that a container runs securely.

### 16.5. Verify Dry-Run Created No Pods

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get pod admission-review-only
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get pod admission-compliant-review
```

Expect `NotFound` if no other actor created Pods with the same names. Both lab examples only send **dry-run** requests; no Pod is scheduled or has its image pulled.

### 16.6. Interpreting Lab C

| Check | Expected Evidence | Limitation |
| --- | --- | --- |
| Namespace label `warn=restricted` | Lab namespace metadata | Does not confirm `enforce` or policies outside PSA |
| Non-Restricted-compliant Pod | Warning or deny during server dry-run | Environment-dependent errors; no real Pod |
| Corresponding secure Pod | Few/no Restricted warnings | Does not verify runtime |
| GET Pod after dry-run | NotFound | Does not exist to fetch logs |
| Cluster-level policies unchanged | No changes to webhook/VAP/PSA configs | Only lab namespace `warn` label changed |

**Do not call Lab C "testing how to break into admission"**: this is only testing the write request path and observing policies via non-persisting requests.

### 16.7. Safely Clean Up the Lab Namespace

Before cleaning up, re-verify the context and existing resources:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace admission-flow-lab
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  get configmaps,pods,deployments,services
```

If you only want to clean up the ConfigMap created by Lab B and keep the namespace, delete **only the lesson's object** after verifying its owner:

```bash
kubectl --context=kind-lab-k8s -n admission-flow-lab \
  delete configmap admission-demo
```

**Only if** the `admission-flow-lab` namespace was created by you specifically for these labs, contains no resources/data belonging to others, and deleting the entire namespace is permitted, run:

```bash
kubectl --context=kind-lab-k8s delete namespace admission-flow-lab
```

Deleting a namespace requests deletion of **every namespaced resource** inside it, not just the lesson's ConfigMap. If the namespace is shared or ownership is unverified, **do not delete the namespace**; clean up only approved lesson resources. The dry-run Pods in Lab C were never actually created, so there are no Pods to delete.

**Do not modify/delete** cluster-level Pod Security Admission settings, `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, `ValidatingAdmissionPolicy`/Binding, or system RBAC during cleanup. This lesson did not create those cluster-level resources.

## 17. Runbook: Classifying Errors When Creating/Updating Resources

### 17.1. Start from the Exact API Message

Do not edit YAML/RoleBindings immediately. Record:

1. Cluster context and namespace.
2. API group/version/kind and resource name.
3. Request verb: CREATE/UPDATE/DELETE/CONNECT; note `kubectl apply` can be create/update.
4. Calling principal (user/ServiceAccount if known).
5. HTTP status + Kubernetes Status reason/message.
6. Name of the admission webhook/VAP/PSA/Quota if present in the error.
7. Timestamp, owner controller, and `resourceVersion` if available.
8. How server dry-run and client dry-run differ.
9. Whether the object was persisted; if so, what downstream controller Events show.
10. Ownership, rollback plan, and data/secrets to protect.

### 17.2. Error Classification Table

| Symptom | Likely Layer | Proper Investigation |
| --- | --- | --- |
| `Unauthorized`, token missing/expired | Authentication | Kubeconfig/SA token issuer/audience/rotation |
| `User ... cannot create resource ...` | Authorization/RBAC | Subject, Role/Binding, verb, namespace |
| `violates PodSecurity "restricted"` | Pod Security Admission | Pod template, runAsNonRoot, APE, capabilities, seccomp |
| `exceeded quota` | ResourceQuota admission | Namespace quota and requests/limits |
| `minimum cpu usage per Container...` | LimitRange | Resource requests/limits and defaulting |
| `admission webhook "x" denied the request` | Validating admission webhook | Policy name, object fields, webhook owner |
| `failed calling webhook ... context deadline exceeded` | Webhook infrastructure | Timeout, Service endpoints, API server connectivity |
| `x509: certificate signed by unknown authority` | Webhook TLS/CA | caBundle, serving cert, SAN, rotation |
| `failed to call webhook ... no endpoints available` | Webhook Service/backend | Endpoints, Pod readiness, DNS/network |
| `validation failed due to CEL expression ...` | VAP/CEL admission | Expression, match/binding/actions, optional fields |
| `unknown field`/wrong type | Schema/strict decoding | Manifest structure/API version |
| `field is immutable` | API validation | Do not patch immutable field; recreate per procedure |
| Deployment created, but no Pods | Controller→Pod write denied or other error | Describe ReplicaSet, FailedCreate Events |
| Pod exists, `ImagePullBackOff` | Kubelet/registry after admission | Image pull secret, registry auth, network |
| Pod exists, `Pending` | Scheduling/PVC/quota/runtime | Scheduler Events, node requests, PV/PVC |
| GET Secret 403 | Authorization | Admission does not block read path; check RBAC |
| DELETE accepted, but object Terminating | Finalizer/Garbage Collector/controller | Owner/finalizers, cleanup, data retention |
| Server dry-run fails due to sideEffects | Admission webhook dry-run compatibility | Webhook sideEffects, owner, dry-run behavior |
| Mutation does not appear | No matching webhook, selector/version, defaulting | Webhook matching, dry-run object, admission policy |
| Mutation appears twice | Mutator lacks idempotence/reinvocation handling | Webhook code, reinvocation policy, object diff |
| One namespace passes, another denies | Different NamespaceSelector, PSA labels, RBAC/quota | Compare namespace labels, bindings, quotas |

### 17.3. Read-Only Observation Commands

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get deploy,rs,pods -o wide

kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe deployment DEPLOYMENT_NAME

kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  describe replicaset REPLICASET_NAME

kubectl --context=kind-lab-k8s -n APP_NAMESPACE \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context=kind-lab-k8s \
  get namespace APP_NAMESPACE --show-labels
```

Replace `APP_NAMESPACE/DEPLOYMENT_NAME/REPLICASET_NAME` with real objects you have permission to read. If the ReplicaSet has `FailedCreate` due to policy, **there is no new Pod for `kubectl logs`**; capture Events and the policy message.

### 17.4. Do Not Disable Admission to Fix Application Errors

When encountering a production webhook outage or policy deny, options must follow the incident/change process:

- Verify the policy owner and true scope.
- Check webhook availability, TLS, endpoints, quotas/timeouts.
- Roll back the faulty **policy/webhook revision** per change ownership.
- Use a **pre-designed** break-glass mechanism if the organization has one.
- Choose narrow, time-bounded, audited exceptions when the business truly needs them.
- Do not switch `failurePolicy: Ignore` on all webhooks, remove `enforce` cluster-wide, or grant `cluster-admin` broadly.

If the error is due to YAML failing a reasonable rule, fix the workload manifest rather than lowering cluster security.

## 18. Designing and Rolling Out Admission Policies Safely

### 18.1. Start from Requirements, Not a Deny Expression

For example, a policy "every Pod must be non-root" needs to answer:

- Does it apply to Pod CREATE, UPDATE, or controller templates too?
- Do Linux and Windows share the same schema/securityContext?
- Are there system workloads or CSI/Network agents needing exceptions?
- Who controls namespace labels and object labels?
- Are RuntimeClass, user namespaces, and init/sidecar containers considered?
- If the webhook is unavailable, fail-open or fail-closed based on risk?
- Deploy in staging first or use canary namespaces?
- How to verify both a new Deployment and a rollout on an old workload?
- Are audit logs available to explain denials and support rollback?
- Does the policy affect automation/HPA/Job controllers?

A policy that "catches every Pod in the cluster" often has a larger blast radius than imagined, including Kubernetes' own controllers.

### 18.2. Path from Observation to Enforce

```mermaid
flowchart TD
    A["Inventory objects/namespaces and policy scope"] --> B["Choose mechanism: PSA / CEL / Webhook"]
    B --> C["Canary namespace and positive/negative tests"]
    C --> D["Warn / Audit: gather violation evidence"]
    D --> E{"Valid violations resolved?"}
    E -->|No| F["Fix images/templates, review narrow exceptions"]
    F --> D
    E -->|Yes| G["Enable Deny/enforce with approval"]
    G --> H["Observe API latency, webhook errors, controller FailedCreate"]
    H --> I{"SLO / rollout healthy?"}
    I -->|No| J["Rollback from source of truth"]
    I -->|Yes| K["Expand rollout in phases"]
```

For plain webhooks lacking built-in warn/audit actions like VAP/PSA, platform teams can build a **dedicated observation mode**, audit-only policy, or staging canary; do not treat `failurePolicy: Ignore` as a complete "warn mode", because explicit denies still deny.

### 18.3. Ownership Split

| Component | Appropriate Owner | Responsibility |
| --- | --- | --- |
| PSA labels/policy | Platform/security with namespace owner | Enforcement scope, exemptions, rollout |
| ValidatingAdmissionPolicy/Binding | Platform/security | CEL logic, actions, match scope, version |
| Webhook configuration | Platform | TLS, Service, match/failure policies |
| Webhook service/controller | Platform or policy-providing team | HA, metrics, timeouts, availability |
| Workload manifests | Application team | Policy compliance, probes, rollback |
| RBAC/Authn | Security/platform/IAM | Identity, API permissions, audit |
| Monitoring | Platform/SRE | API errors, latency, denied requests, outage alerts |
| Production exceptions | Security/change owner | Approval, TTL, audit, revocation |

### 18.4. Metrics to Observe

- Rate/count of admission requests denied by policy/namespace/resource.
- Webhook latency, timeouts, 5xx, Service endpoints unavailable.
- API server request duration/availability, especially CREATE/UPDATE Pod/Deployment.
- `FailedCreate` Events on ReplicaSets/Jobs/DaemonSets.
- Rollout failure rate, Pod Pending from other causes, and recovery time.
- Policy exception count, exception age, and approver.
- Unexpected rule/label match misses.
- Configuration drift between GitOps/rendered manifests and post-mutation objects.

Specific metric names can change by control plane/adapter version. When integrating Prometheus, read the system's actual metrics rather than hardcoding names from mismatched documentation.

### 18.5. Policies Can Indirectly Affect Scheduling, Storage, and Autoscaling

- **Pod scheduling:** admission rejects Pod → scheduler never receives Pod for node placement.
- **HPA:** HPA increases desired replicas, but ReplicaSet Pod creates are denied by admission → no actual scale-out.
- **Jobs/CronJobs:** Job created, but Pods denied → batch job may fail/hit deadline.
- **Storage:** PVC admission/quota deny → controller/CSI has no valid claim to provision.
- **Service/Ingress:** API accepts Service/Ingress, but data-plane controllers may not reconcile yet.
- **RBAC:** `create` permission granted, yet policy still denies spec.
- **NetworkPolicy:** Pod created validly, yet connections still blocked by network policy.

**Properly separating failure layers** is essential for fast troubleshooting without opening unnecessary permissions.

## 19. Exercises and Self-Assessment Scenarios

### Exercise 1 — Order the API Flow

Order these: authenticate, authorize, mutate, validate, persist, controller reconcile, kubelet runs container. At which stage can a webhook add a label? Where does image pull actually occur?

### Exercise 2 — RBAC or Admission?

A user has `create pods` in a namespace, yet creating a `privileged: true` Pod is rejected. Explain why adding a new ClusterRoleBinding may not solve the problem and which objects/Events to inspect.

### Exercise 3 — Do Read Requests Pass Through Admission?

A team wants to use `ValidatingAdmissionPolicy` to deny developers from `GET secrets`. Why is that the wrong mechanism? Select appropriate RBAC and audit controls.

### Exercise 4 — Is PATCH a Webhook Operation?

A `kubectl apply` updates an existing Deployment. In `ValidatingWebhookConfiguration.rules.operations`, should you match `PATCH` or `UPDATE`? What changes if the object is newly created?

### Exercise 5 — Deployment Created, Pod FailedCreate

A Deployment is stored, the ReplicaSet shows `FailedCreate: violates PodSecurity`, and there are no new Pods. Identify the separate API writes and investigation commands in order; why doesn't `kubectl logs` help?

### Exercise 6 — Mutation and Validation

A mutating webhook adds `owner-team=platform`, and a validating webhook requires that label. What can happen if the mutator does not match the namespace, times out, or produces the wrong label? Why do webhooks need idempotency?

### Exercise 7 — Server Dry-Run Is Not Apply

Client dry-run succeeds, while server dry-run is rejected due to quota; what will happen on a real apply if conditions remain unchanged? Does a successful server dry-run guarantee Pods will be Running?

### Exercise 8 — SideEffects and Dry-Run

An old webhook declares incompatible side effects, and server dry-run is rejected by the API. Why should you not drop `--dry-run=server` or force a side-effectful webhook to run? How do you design a safer webhook?

### Exercise 9 — FailurePolicy

Compare `failurePolicy: Fail` and `Ignore` when a webhook **times out** versus when it **returns an explicit deny**. Why is `Ignore` not a warn-only mechanism?

### Exercise 10 — Policy Applies in One Namespace, Not Another

Two namespaces deploy the same Pod manifest, and one is denied by a webhook. List possible reasons involving `namespaceSelector`, PSA labels, webhook matching, quota/RBAC, or exemptions; design two controlled verification checks.

### Exercise 11 — ObjectSelector Bypass Risk

A webhook only matches Pods with `metadata.labels.enforce=true`, yet developers can create/edit labels. Why may this not be a strong enough security boundary? Propose better selector governance.

### Exercise 12 — CEL ValidatingAdmissionPolicy

Design a VAP requiring ConfigMaps to have a `team` label, with a Binding targeting only a lab namespace and actions `Warn/Audit`. When should you consider switching to `Deny`? Why are VAP and Binding cluster-level resources needing high privilege?

### Exercise 13 — Read-Only Rootfs and Pod Security Restricted

A Pod passes PSA Restricted yet has `readOnlyRootFilesystem: false`. Is this necessarily a PSA bug? If the organization requires a read-only rootfs, what additional mechanism should be used and how should it be rolled out?

### Exercise 14 — Webhook Timeout Causes Outage

A fail-closed webhook matches all Pod CREATEs, and its Service endpoints are no longer Ready. HPA increases replicas and a node dies, yet no new Pods can be created. Write a runbook covering API errors, webhook deployment, TLS, endpoints, SLOs, rollback, and controlled exceptions.

### Exercise 15 — No Warning in Lab C

You attach `pod-security.kubernetes.io/warn=restricted` to the lab namespace, and server dry-run of a Pod missing securityContext produces no warning. List hypotheses (PSA unavailable, exemptions, config/version, non-PSA policy, client output) without altering global admission.

### Exercise 16 — Unintended Controller

A webhook mutates every ConfigMap and calls the API itself to create another ConfigMap when invoked. What recursion, side-effect, dry-run, latency, and API load risks exist? What is a safer architecture?

### Exercise 17 — Audit vs. Enforce

A new policy forbids Pods missing an image digest. The team wants to enable `Deny` cluster-wide immediately. Design a phased plan covering inventory, warn/audit/canary, exceptions, controller workloads, cost, and rollback.

### Exercise 18 — Classify Three Errors

(A) `User X cannot create deployments`, (B) `admission webhook denied because required label missing`, (C) Deployment created, yet Pod is `ImagePullBackOff`. For each error, identify the layer to fix, the owner, and one verification command.

### Exercise 19 — Admission and DELETE/Finalizers

A PVC DELETE is accepted by the API, yet the PVC remains `Terminating` due to a protection finalizer. Is this a webhook deny? Distinguish admission DELETE from deletion lifecycle, data owner, and reclaim policy.

### Exercise 20 — Design a Verification Rubric

Propose **VERIFIED / FAILED / INCONCLUSIVE** criteria for the workflow: render YAML → client dry-run → server dry-run → apply → GET object → controller Events → Pod Ready. Do not mark VERIFIED if not verified at the layers claimed by the test.

## 20. Summary and References

- **Admission sits in the API write path after authentication and authorization, before the request is accepted and stored**. Mutation precedes validation, and controllers reconcile state afterward.
- **Admission does not control GET/LIST/WATCH like write requests**. Read permissions belong to authorization/RBAC and audit, not typical ValidatingAdmissionWebhooks.
- **CREATE/UPDATE/DELETE/CONNECT** are the webhook match operations. An HTTP PATCH corresponds to admission UPDATE; there is no separate webhook PATCH operation.
- **Mutating admission modifies objects**; **validating admission allows/denies**. Defaulting/schema validation and controller updates can also make stored objects differ from submitted manifests.
- **Built-in admission** includes `NamespaceLifecycle`, `ServiceAccount`, `LimitRanger`, `ResourceQuota`, and `PodSecurity` depending on the cluster.
- **PSA** uses `enforce`/`warn`/`audit` per namespace; **PSS Restricted does not automatically require read-only rootfs**.
- **Dynamic webhooks** run synchronously over HTTPS; Service/TLS/timeouts/matching/`sideEffects`/`failurePolicy` and idempotency are critical.
- **`failurePolicy: Ignore` only handles applicable invocation/evaluation errors, and does not override explicit denies**.
- **ValidatingAdmissionPolicy/CEL** allows declarative validations without a separate webhook server, yet still requires Bindings/actions/scope and cluster governance.
- **Server dry-run passes through appropriate server-side checks/admission without persisting**. A passing dry-run does not mean controllers will create Ready Pods.
- **Deployment creation does not guarantee Pod creation**: ReplicaSet-created Pods undergo separate admission; read ReplicaSet Events on `FailedCreate`.
- **Safe operations:** observe/warn/audit before broad deny, control selectors and group permissions, establish owners/SLOs/rollbacks, test only in dedicated namespaces, and clean up per ownership.

### Official Kubernetes Documentation

- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/)
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/)
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes — API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/)
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes — API Overview](https://kubernetes.io/docs/reference/using-api/)
- [Kubernetes — Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/)
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [Kubernetes — Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
- [Kubernetes — Dry Run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run)
