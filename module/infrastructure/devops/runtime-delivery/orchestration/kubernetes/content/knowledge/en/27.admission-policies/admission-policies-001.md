# Distinguishing Mutating Admission from Validating Admission

## Lesson Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration mechanisms from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads on a cluster according to **desired state** and **safe operations** principles.

The **Admission and Policies** chapter places an important control layer between **a user having permission to send a request** and **the object being stored in the Kubernetes API**. This lesson distinguishes the two core processing types:

- **Mutating admission:** can **modify or add to the object** being sent to the API server, such as setting default resources, attaching labels/annotations, or injecting a sidecar by design.
- **Validating admission:** checks whether the object/request complies with policies, then **allows or denies** it; it must not be used to modify the object.

After this lesson, you will be able to:

1. Redraw the basic flow **authentication → authorization → mutating admission → validating admission → persistence**, distinguishing it from API defaulting and schema validation.
2. Clearly describe the input/output of a mutating webhook versus a validating webhook; know that a mutating webhook **can also deny**, whereas a validating webhook **cannot mutate**.
3. Distinguish built-in components such as `LimitRanger`, `ResourceQuota`, and `PodSecurity` from dynamic admission webhooks and CEL policies.
4. Understand `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, `AdmissionReview`, `JSONPatch`, `ValidatingAdmissionPolicy`, and `ValidatingAdmissionPolicyBinding`.
5. Explain `failurePolicy`, `timeoutSeconds`, `sideEffects`, `namespaceSelector`, `objectSelector`, `matchPolicy`, `matchConditions`, and their impact on API server availability.
6. Know why webhook mutations require **idempotence** and must not rely on invocation order; when `reinvocationPolicy: IfNeeded` is useful but does not guarantee exactly-once invocation.
7. Use `kubectl apply --dry-run=server -o yaml` to distinguish **the post-mutation object** from **a request rejected by validation**, without altering production workloads.
8. Design a policy rollout process following **audit/warn → canary → deny**, leaving a safe recovery path for the control plane and system workloads.

> **Safety:** The lab only creates one namespace and one `LimitRange` in an authorized environment, using **server-side dry-run** with Pods containing dummy data; do not install cluster-scoped webhooks, do not disable admission plugins, do not use `failurePolicy: Ignore` on real systems to work around errors, and do not modify policies applied to system namespaces without an owner/approval.

## 1. What Is Admission and Where Does It Sit in the Kubernetes API?

When a client runs:

```bash
kubectl apply -f app.yaml
```

The API server does not immediately store the raw YAML. It processes the request, determines identity, checks permissions, decodes/defaults/validates the object according to the API, runs the corresponding admission mechanisms, and only then writes valid changes to cluster state storage.

A simplified model:

```mermaid
flowchart TD
    A["kubectl / controller / SDK\nCREATE, UPDATE, PATCH..."]
    B["kube-apiserver\nAuthentication"]
    C["Authorization\nRBAC and other authorizers"]
    D["Decode / defaulting / conversion\nand applicable API checks"]
    E["Mutating admission\nadd/modify object or deny"]
    F["Validating admission\nallow or deny"]
    G["Persistence\nstore accepted object"]
    H["Response\nobject or error"]
    X["Forbidden / Invalid / Denied"]
    A --> B --> C --> D --> E --> F --> G --> H
    B -. "failed" .-> X
    C -. "insufficient permissions" .-> X
    D -. "schema/format error" .-> X
    E -. "rejected" .-> X
    F -. "policy violation" .-> X
```

**Note on the diagram:** This is a **conceptual model**, not an exact enumeration of every internal API server step in strict order. Decoding, API defaulting, conversion, normalization, admission, field validation, and storage have many details depending on resource/version/operation. The key point to remember: **mutation happens before the validating admission phase**, and both operate **after the request has passed the required authentication/authorization checks**.

### 1.1. Admission Is Not Authentication

Authentication determines **who is calling the API**:

```text
system:serviceaccount:payments:processor
user@example.invalid
system:kube-controller-manager
```

Admission does not create a Kubernetes identity for the caller. A webhook may receive requester information in `AdmissionReview.request.userInfo` to make policy decisions, but it **does not replace** the API server verifying credentials.

### 1.2. Admission Is Not RBAC Authorization

Authorization decides **whether the caller is allowed to perform an action on that resource**.

Example:

```text
User alice is allowed by RBAC to create Pods in namespace team-a.
Admission policy requires Pods not to run privileged.

alice submits a privileged Pod:
  Authentication: PASS
  RBAC authorization: PASS
  Admission validation: DENY
  Result: Pod is not created.
```

RBAC **allowing a request to be sent** does not mean admission policy must accept the content. Conversely, admission should not be viewed as a way to "grant extra RBAC permissions" when the caller is not yet authorized.

### 1.3. Admission Is Not the Scheduler

Admission inspects or mutates the **API object**; it does not select the node to execute the Pod. The scheduler evaluates node resources, taints/tolerations, affinity, topology, and other constraints after the Pod has been created.

Example:

```text
Mutating admission sets CPU request = 500m.
Validating admission confirms the request complies with policy.
The Pod is stored.
The scheduler may still be unable to find a node with enough allocatable CPU.
The Pod remains Pending with FailedScheduling.
```

An admission allow does not guarantee the workload is **Ready** or that the application works.

### 1.4. Admission Is Not a Reconciliation Controller

Admission evaluates a request at the time it passes through the API server; it does not automatically go back to inspect and **fix all old objects** that existed before the policy was created. An old Deployment with policy-violating Pods may continue running until it is updated/recreated or handled by a controller/policy engine with a separate background inspection mechanism.

**Do not confuse** admission enforcement at create/update with background audit or drift remediation of a policy engine—these features depend on the tool and configuration.

## 2. Differences in Input, Output, and Timing

| Criterion | Mutating admission | Validating admission |
| --- | --- | --- |
| Goal | **Standardize/add/modify** the object before storage | **Evaluate allow/deny** on the object/request |
| Impact on object | Can generate patches/changes via supported mechanisms | **Must not modify** the object |
| Can it deny a request? | **Yes**, mutating admission can also reject | **Yes**, this is its primary function |
| Role in the flow | Runs before validating admission | Runs after the corresponding admission mutations |
| Typical use cases | Adding labels, resource defaults, sidecar injection | Blocking privileged Pods, checking registries, enforcing team labels |
| Consequence on error | May fail to add required data or block admission | May fail to validate policy or block admission |
| Dynamic webhook API | `MutatingWebhookConfiguration` | `ValidatingWebhookConfiguration` |
| Admission webhook response | `allowed`, optionally `patch` of type `JSONPatch` | `allowed` / denial reason, **no mutation patch** |
| Idempotence | **Critical**, because it may be reinvoked or encounter other webhooks | Does not need mutation idempotence, though policy should be deterministic |
| Best fit | Filling defaults, adding safe metadata | Enforcing invariants/guardrails, protecting security boundaries |
| Built-in example | `LimitRanger` can fill default requests/limits | `PodSecurity` and `ResourceQuota` can block requests |

A subtle point: **mutating admission does not mean "always modifies"**. It can leave the object untouched and allow it, or deny the request. Meanwhile, **true validating admission does not return a patch to modify the object**—if you want to automatically add labels, it must be done in mutation/defaulting or a pre-admission pipeline.

### 2.1. Example Rule: "Pod Must Have a team Label"

Requirement:

```text
Every application Pod needs metadata.labels.team.
```

There are at least two approaches:

**Approach A — mutation:**

```text
Submitted Pod does not have a team label.
Mutating policy knows the owning team from a trusted source.
Policy adds team=payments.
Validating policy checks that the label is valid.
Kubernetes stores the Pod with the label included.
```

**Approach B — pure validation:**

```text
Submitted Pod does not have a team label.
Validating policy rejects with the message "missing team label".
Developer fixes the manifest/GitOps.
Re-applies once the label is present.
```

Both approaches solve the same requirement, but **ownership differs**. Mutation reduces repetitive work; validation requires users to express intent in the source of truth.

### 2.2. Why Not Auto-Mutate Sensitive Values?

A webhook that automatically assigns:

```yaml
metadata:
  labels:
    security.example.invalid/trust-level: high
```

to every Pod just because it is in a certain namespace can mistakenly create a **trust indicator**. Labels/annotations used by other policies to grant permissions, select NetworkPolicies, route traffic, bypass checks, or bind workload identity require a **trusted source and strict validation**.

Mutation should only auto-populate values that **can truly be determined reliably** from context and policy. For security-sensitive fields, final checks via validation are very important.

## 3. Which Requests Are Processed by Admission?

Admission controllers apply to **mutating or connection operations** depending on the API and plugin, typically:

- `CREATE`: creating a new object.
- `UPDATE`: modifying an object; patch operations are typically handled on the API server via the update path for admission.
- `DELETE`: some admission policies/webhooks can control deletion under applicable conditions.
- `CONNECT`: certain connection subresources such as exec/attach/portforward have specific semantics.

**`GET`, `LIST`, and `WATCH` requests do not go through admission as a read-control mechanism**. If you want to restrict reading Secrets, you must use RBAC/authorization, encryption, audit/runtime protection, and corresponding layers, **not** just write a validating webhook for Secrets.

### 3.1. Admission Operates on API Requests, Not YAML Files on Disk

Example:

```bash
kubectl apply -f pod.yaml
kubectl apply --server-side -f pod.yaml
kubectl create -f pod.yaml
```

These submission methods may differ in field management/conflict behavior, but the resulting object is still processed by the API server through applicable validation/admission. There is no "shortcut" past admission just by using a different `kubectl` method.

**Do not confuse client-side dry-run with server-side dry-run:**

```bash
kubectl apply --dry-run=client -f pod.yaml -o yaml
kubectl apply --dry-run=server -f pod.yaml -o yaml
```

`--dry-run=client` handles processing on the client side and **does not prove server admission will accept it**. `--dry-run=server` sends the request to the API server, requesting processing like admission without **persisting** the object if the request and webhooks allow dry-run.

### 3.2. Admission and Subresources

Not all subresources are the same:

- `pods/exec`, `pods/attach`, and `pods/portforward` are typically handled under `CONNECT`.
- `pods/status` updates status; it does not mean mutating the developer's Pod spec.
- `deployments/scale` has its own API, and admission outcomes depend on the resource/subresource matched by the policy.
- `serviceaccounts/token` has token-issuance semantics; do not assume a Pod CREATE webhook will automatically block every TokenRequest.

**Read the policy's actual `rules.operations` and `resources`**. A webhook matching only `resources: ["pods"]` with `CREATE` does not mean it applies to every subresource or every controller.

### 3.3. Admission and Controller-Created Objects

Creating a Deployment can lead to ReplicaSet/Pod creation by controllers afterward:

```mermaid
flowchart LR
    U["Developer applies Deployment"]
    D["Deployment admitted"]
    C["Deployment/ReplicaSet controllers"]
    P["Pod CREATE request"]
    M["Mutating admission for Pod"]
    V["Validating admission for Pod"]
    S["Pod stored and scheduled"]
    U --> D --> C --> P --> M --> V --> S
```

If there is only a validating policy matching `pods`, the Deployment **may be created successfully**, while Pods created by the controller **are rejected by admission**. As a result, the Deployment is not Ready, and ReplicaSet Events report `FailedCreate`. This is an essential point when troubleshooting.

## 4. Mutating Admission: Filling Defaults, Injecting Sidecars, and Standardizing Objects

### 4.1. Valid Use Cases

A mutating admission policy/webhook can:

1. Add owner/team labels based on an approved mapping.
2. Attach annotations for audit/cost tracking.
3. Fill default `resources.requests` and `resources.limits` within policy bounds.
4. Inject observability or proxy sidecars/agents when required by the application/cluster.
5. Attach volumes/volumeMounts and env vars needed for a trusted integration.
6. Add scheduling hints or runtime defaults with clear ownership.
7. Standardize pod template metadata according to company policy.

Common theme: the webhook modifies the **submitted object**, while still keeping the object valid, respecting ownership, and avoiding breaking the application.

### 4.2. Example Default Resource Limits with LimitRange

A namespaced `LimitRange` can declare:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: app
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
```

This is an **illustrative** manifest; do not apply it to production `app`. In an environment with the `LimitRanger` admission plugin enabled, when a Pod has no resources, defaults can be **added to container resources**. Afterward, admission can still check min/max, ResourceQuota, and other policies.

**Notable point:** `LimitRanger` has **both mutating behavior (filling defaults) and validating behavior (enforcing limits)**. Therefore, you should not force every built-in admission plugin into two completely separate groups by name.

### 4.3. Mutating Webhooks Typically Return JSONPatch

A Kubernetes dynamic mutating webhook typically receives an `AdmissionReview` and can return `response.patch` as a **base64-encoded JSONPatch (RFC 6902)** along with `patchType: JSONPatch`.

For example, a Pod already has:

```yaml
metadata:
  name: api
  namespace: app
  annotations:
    owner: "payments"
```

The webhook can generate the **JSONPatch content before encoding**:

```json
[
  {
    "op": "add",
    "path": "/metadata/annotations/policy.example.invalid~1reviewed",
    "value": "true"
  }
]
```

In JSON Pointer, a `/` inside an **annotation key** must be escaped as `~1`. This patch assumes `metadata.annotations` already exists and does not replace the entire existing annotation map. When writing a real webhook, you must handle the case where the map does not yet exist and **avoid overwriting fields owned by other controllers**.

The response format on the wire looks like:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-request-123",
    "allowed": true,
    "patchType": "JSONPatch",
    "patch": "<base64-encoded-JSONPatch>"
  }
}
```

The value `<base64-encoded-JSONPatch>` is a **placeholder**, not a valid patch to use directly; in a real implementation, you must encode the JSONPatch array and return the exact `request.uid` from the AdmissionReview. If no mutation is needed, the webhook can return `allowed: true` **without a patch**.

### 4.4. Mutating Admission Can Still Reject Requests

Even though its primary purpose is mutation, a mutating webhook can also return:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-request-123",
    "allowed": false,
    "status": {
      "message": "Mutation policy cannot safely handle this object"
    }
  }
}
```

Therefore, the statement "mutating only modifies, only validating denies" is **false**. The important difference is that **mutating can propose changes to the object**; validating does not have that capability.

### 4.5. Injection Is Not Always a Harmless Change

Injecting a sidecar can affect:

- CPU/memory requests/limits and scheduling.
- Startup/readiness/liveness probes.
- Container startup order, lifecycle hooks, and termination.
- Network proxying, DNS, mTLS, and traffic paths.
- Pod Security restrictions and filesystem permissions.
- Volumes, projected tokens, ServiceAccounts, and credentials.
- HPA resource utilization because the Pod's total CPU requests/usage changes.

Do not treat sidecar injection as "just adding one container". When rolling out a mutating webhook, you must **test the application, resource quotas, readiness, and rollback**, not just look at the changed Pod YAML.

### 4.6. Why Is Idempotence Important?

An **idempotent** mutation is one where, when run again on an already-mutated object, the result **does not unexpectedly keep changing**.

Good example:

```text
If annotation policy.example.invalid/reviewed is missing:
  add reviewed=true.
If reviewed=true is already present:
  generate no patch.
```

Bad example:

```text
Every time the webhook runs:
  add another sidecar with the same function and a new name
  or increase CPU request by 100m
```

If the webhook is reinvoked, bad mutation logic can create duplicate sidecars, invalid configurations, or ever-growing resources. This is especially important because **multiple mutating webhooks** in the admission chain may act on the same object.

## 5. Validating Admission: Checking Constraints and Rejecting Invalid Requests

### 5.1. Typical Use Cases

Validation is appropriate for requirements where violations must be **reported back to the caller**, for example:

- Pods must not run with `privileged: true`.
- Images must belong to an approved registry.
- `hostPath` or `hostNetwork` must not be used unless an approved exception exists.
- Workloads must have required labels.
- CPU/memory requests/limits must be within valid ranges.
- `LoadBalancer` Services must not be created in certain namespaces.
- Inappropriate Ingress annotations/methods must not be set.
- Protected resources/resources with owners must not be deleted unless conditions are met.

Validation should have **clear enough error messages** for developers to fix their YAML without leaking sensitive data in the output.

### 5.2. Example: Denying a Privileged Pod

Submitted object:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: privileged-demo
  namespace: team-a
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
```

If the namespace has a validating admission policy forbidding privileged containers, the request is rejected. **Do not apply this manifest to production**, even to "test the policy"; check first with server-side dry-run in an authorized lab namespace.

Illustrative response:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-request-456",
    "allowed": false,
    "status": {
      "message": "Privileged containers are not allowed in this namespace",
      "reason": "Forbidden",
      "code": 403
    }
  }
}
```

The webhook does not output a modified Pod with `privileged: false` and save it; that would be mutation, **not** validation.

### 5.3. Choosing Auto-Fix vs. Rejection

Suppose a company requires:

```text
Containers must declare cpu/memory requests.
```

**Mutation-oriented:** defaults requests for containers missing the field, making things simpler for applications. However, if defaults are too low/high, HPA CPU utilization, the scheduler, and quotas can be unexpectedly affected.

**Validation-oriented:** rejects and requires teams to declare real measured values. Easy to review in GitOps, though it increases development friction.

**Combined:** mutation fills **safe** defaults; validation enforces min/max, `requests <= limits`, environment policies, ownership, and exceptions. This is a practical pattern that often works well.

### 5.4. Validation Runs After Mutation and Must Check the Final Object

A validation policy can see the **object already mutated** by earlier webhooks. For example:

```text
Input: Pod without an owner label.
Mutating webhook: attaches owner=team-a.
Validating policy: requires a valid owner and disallows privileged labels.
Final object: only persisted if all validations pass.
```

If validation only checked the **initial input** and ignored changes made by mutation, a buggy or misconfigured mutating webhook could introduce invalid fields into the final object. Therefore, security invariants should be **enforced at the validating stage**, rather than just hoping every mutator always runs correctly.

### 5.5. Validating Admission Does Not "Auto-Fix" Objects

If a validating webhook returns `allowed: true`, the object is allowed to proceed through the remaining checks, but receives no patch from the validating webhook. There is no "validating response patch" mechanism equivalent to a mutating JSONPatch.

If you need:

- **Defaults:** use defaulting/mutation.
- **Blocking:** use validation.
- **Retroactively modifying already-stored objects:** use a controller/reconciliation or migration workflow with proper permissions and audit, **not** treating validation as a background object-fixing engine.

## 6. Built-in Admission Controllers, Dynamic Webhooks, and CEL Policies

### 6.1. Built-in Admission Controllers

The API server includes admission plugins shipped with Kubernetes. Some common examples:

| Plugin | Illustrative Effect | Behavior Type |
| --- | --- | --- |
| `LimitRanger` | Sets default requests/limits and enforces min/max per `LimitRange` | **Mutation + validation** |
| `ResourceQuota` | Blocks resource creation/changes when exceeding namespace quota | Primarily **validation/quota enforcement** |
| `PodSecurity` | Evaluates Pods against Pod Security Standards in `enforce`/`audit`/`warn` modes | Policy-based **validation** |
| `ServiceAccount` | Attaches ServiceAccount info/checks required relationships during Pod admission | Defaulting/validation behavior depending on mechanism |
| `DefaultStorageClass` | Assigns a default StorageClass to PVCs missing a class under applicable conditions | **Mutation/defaulting** |

The list and enabled status of admission plugins depend on **kube-apiserver flags, distribution, version, and cluster configuration**. Do not assume every cluster has every plugin enabled just because Kubernetes supports the name.

### 6.2. Dynamic Admission Webhooks

Two commonly seen configuration types:

```text
MutatingWebhookConfiguration
    └── webhooks[] → HTTPS endpoint capable of mutate/allow/deny

ValidatingWebhookConfiguration
    └── webhooks[] → HTTPS endpoint capable of allow/deny
```

A webhook is a **real HTTP(S) service** that receives `AdmissionReview` from the API server. The configuration object is not the webhook code. Creating a `MutatingWebhookConfiguration` pointing to a non-existent Service **does not** automatically install that service; if `failurePolicy: Fail`, you can accidentally block matching API operations.

Typically a webhook server needs:

- A TLS certificate trusted by the API server via `clientConfig.caBundle` or corresponding trust configuration.
- A Kubernetes Service / endpoint reachable by the API server.
- Matching `admissionReviewVersions`, content type, and response schema.
- Sufficient replicas, readiness, scaling, resource requests, and disruption controls.
- A network path from the **control plane to the webhook** (different from Pod-to-Pod only).
- Controlled logging/auditing: `AdmissionReview` may contain **Secret values or sensitive information** in the object.
- A policy owner, scope limits, rollout, rollback, and monitoring.

### 6.3. CEL ValidatingAdmissionPolicy

Kubernetes provides **`ValidatingAdmissionPolicy`** and **`ValidatingAdmissionPolicyBinding`** to express many validation rules using **CEL (Common Expression Language)** directly within Kubernetes mechanisms, without running a separate HTTPS validating webhook for every rule.

Key distinctions:

- **`ValidatingAdmissionPolicy`** describes conditions and CEL expressions.
- **`ValidatingAdmissionPolicyBinding`** specifies which policy is applied, the target scope, and `validationActions` such as `Deny`, `Warn`, and `Audit` per API/version.
- CEL validation does not generate JSONPatches to modify objects.
- Policies/bindings are **cluster-scoped** resources, even when matching specific namespaces.
- You must check cluster/version and API availability before creating them.

`ValidatingAdmissionPolicy` reached stable in Kubernetes 1.30; on a real cluster, you still need to check API/resource availability, permissions, and how the Kubernetes distribution manages the feature.

### 6.4. Mutation via Policy Engines or Platform-Specific CEL

Some platforms have policy engines such as Kyverno, Gatekeeper, or CEL/CRD mutation features depending on **version and configuration**. Do not assume every cluster has the same type of `MutatingAdmissionPolicy` with identical schema and lifecycle. Read the actual API on the cluster before choosing an implementation.

For the goal of this lesson, distinguish **mutation/validation behavior** first, and then choose the **implementation mechanism**: built-in plugin, webhook, or supported policy API/engine.

## 7. Example MutatingWebhookConfiguration — Read-Only, Do Not Apply

The example below shows a typical structure, **not operationally complete**: the Kubernetes Service, webhook server, CA certificate, endpoints, and security review are not provided. **Do not apply it to a cluster**, even a lab.

```yaml
# STRUCTURAL ILLUSTRATION ONLY; DO NOT APPLY.
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingWebhookConfiguration
metadata:
  name: mutate-pods.policy.example.invalid
webhooks:
  - name: mutate-pods.policy.example.invalid
    admissionReviewVersions:
      - v1
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Fail
    matchPolicy: Equivalent
    reinvocationPolicy: IfNeeded
    namespaceSelector:
      matchLabels:
        admission.example.invalid/managed: "true"
    rules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations:
          - CREATE
        resources:
          - pods
        scope: Namespaced
    clientConfig:
      service:
        name: policy-webhook
        namespace: policy-system
        path: /mutate-pods
        port: 443
      caBundle: BASE64_CA_CERT_PLACEHOLDER
```

### 7.1. Key Fields

| Field | Meaning | Operational Risks/Questions |
| --- | --- | --- |
| `webhooks[].name` | Unique DNS-formatted name of the webhook | Used for audit/observability and tracing |
| `admissionReviewVersions` | `AdmissionReview` versions supported by the webhook | API server and webhook server must understand a common version |
| `clientConfig.service` | Service/path/port called by the API server over HTTPS | Missing endpoints/TLS errors can block requests |
| `caBundle` | CA for the API server to verify the server TLS certificate | Invalid/expired certificate makes the webhook unreachable |
| `rules.operations` | Which CREATE/UPDATE/DELETE/CONNECT operations are inspected | If an operation does not match, the webhook is not called |
| `rules.resources` | Matched resource/subresource types | `pods` is different from `pods/exec` |
| `namespaceSelector` | Selects namespaces by labels | Do not use user-editable labels as the sole security boundary |
| `objectSelector` | Selects objects by labels, if configured | Submitters can change labels to evade policy without another control layer |
| `matchPolicy` | `Equivalent` or `Exact` for API matching | Version conversion/coverage must be tested |
| `failurePolicy` | `Fail` or `Ignore` on webhook call error per supported semantics | `Fail` carries availability risk; `Ignore` carries fail-open risk |
| `timeoutSeconds` | Time limit waiting for webhook response | Too short causes timeouts; too long increases API latency |
| `reinvocationPolicy` | Allows considering reinvoking a mutating webhook | Mutation must be idempotent and not assume ordering |
| `sideEffects` | Declares side effects/dry-run support | Incorrect declaration can make dry-run dangerous or rejected |

**Do not copy `BASE64_CA_CERT_PLACEHOLDER` into a real policy:** you must have a valid CA matching the server certificate, a certificate rotation plan, and network reachability. A syntactically valid configuration whose endpoint is not yet working can still cause Pod creates/updates to fail.

### 7.2. Namespace Selectors Are Not a Security Mechanism by Themselves

Example:

```yaml
namespaceSelector:
  matchLabels:
    admission.example.invalid/managed: "true"
```

Only namespaces with that label are matched. If an untrusted actor has permission to modify namespace labels, they can change the label and alter policy scope. Therefore, to use labels for safe enforcement, you need to:

- Govern `update/patch namespaces` permissions.
- Control label ownership and admission/authorization for Namespaces.
- Prevent app teams from changing policy enforcement labels themselves.
- Have another guardrail for cases where a Namespace is unlabeled or the policy configuration is deleted.

`namespaceSelector` helps with scoped rollouts; **do not assume it prevents bypasses on its own**.

### 7.3. Object Selectors Can Be Bypassed via Labels

`objectSelector` typically selects objects by labels. If the submitter has permission to set/remove labels on the object, they can cause the object **not to match** the webhook. Thus, it is a good tool for **opt-in mutation** or testing, but should not be the sole barrier enforcing a mandatory security policy.

For critical validation, matching should be designed around attributes the caller cannot arbitrarily change, or have another policy controlling the selection attribute itself.

### 7.4. Reinvocation Does Not Mean Fixed Order

Example:

```text
Webhook A: injects sidecar based on annotation.
Webhook B: adds annotation enabling sidecar.
```

If A runs before B without a suitable reinvocation mechanism, A may not see the annotation added by B. `reinvocationPolicy: IfNeeded` allows the system to consider reinvoking a mutating webhook under supported conditions, but:

- **It does not guarantee exactly-once reinvocation.**
- You must not rely on absolute ordering between webhooks.
- The webhook must be safe if the same object is processed multiple times.
- Final validation must inspect the post-mutation object.
- Do not use webhook ordering as an authorization mechanism or trust boundary.

Good design: mutate idempotently, avoid depending on other webhooks, and keep every change explainable.

## 8. Example ValidatingWebhookConfiguration — Read-Only, Do Not Apply

```yaml
# STRUCTURAL ILLUSTRATION ONLY; DO NOT APPLY.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: validate-pods.policy.example.invalid
webhooks:
  - name: validate-pods.policy.example.invalid
    admissionReviewVersions:
      - v1
    sideEffects: None
    timeoutSeconds: 3
    failurePolicy: Fail
    matchPolicy: Equivalent
    namespaceSelector:
      matchLabels:
        admission.example.invalid/managed: "true"
    rules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations:
          - CREATE
          - UPDATE
        resources:
          - pods
        scope: Namespaced
    clientConfig:
      service:
        name: policy-webhook
        namespace: policy-system
        path: /validate-pods
        port: 443
      caBundle: BASE64_CA_CERT_PLACEHOLDER
```

Compared to the mutating configuration:

- Uses `kind: ValidatingWebhookConfiguration`.
- There is no `reinvocationPolicy` for validating webhooks.
- The handler only returns allowed/denied or corresponding metadata; **it must not mutate the object**.
- Even if calling the same HTTP endpoint, the `/validate-pods` implementation must inspect the object and return an `AdmissionReview` response.

### 8.1. Validating Webhooks Have No Developer-Controlled Ordering Contract

Kubernetes may invoke validating webhooks in an optimized manner and does not provide ordering so that webhook A can assume it "ran before webhook B". A validating webhook should not depend on side effects or temporary state created by another validating webhook.

If a policy needs data added by a mutator, validation checks the **post-mutation object** or uses a source with a clear contract. **Do not use a validating webhook to write external state expecting the next webhook to read it**; admission needs to respond quickly and ideally produce no side effects.

### 8.2. Webhook Denials Should State Exactly What Needs Fixing

Example response:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-request-999",
    "allowed": false,
    "status": {
      "message": "Containers must define CPU and memory requests",
      "reason": "Forbidden",
      "code": 403
    }
  }
}
```

The message should be specific enough without exposing sensitive data from the incoming object. Do not dump the entire `request.object` into logs for "easy debugging": if the object is a Secret, the webhook may receive **Secret data**.

## 9. ValidatingAdmissionPolicy with CEL: No Need to Run Your Own HTTPS Webhook

### 9.1. Example Policy Requiring an Owner Label on Pods

This is an **illustrative manifest** that should not be applied directly to a shared cluster. This policy requires every Pod within the binding's scope to have a non-empty `team` label; it **does not verify** the team value against a source identity, so it is only suitable as a metadata example, **not an authorization mechanism**.

```yaml
# ILLUSTRATION ONLY, DO NOT APPLY to a cluster without owner/review.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-team-label.example.invalid
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >-
        has(object.metadata.labels) &&
        'team' in object.metadata.labels &&
        object.metadata.labels['team'] != ''
      message: "Pod must have a non-empty metadata.labels.team"
```

Explanation of the CEL expression:

1. `has(object.metadata.labels)`: checks that the labels map is present.
2. `'team' in object.metadata.labels`: checks that the required key exists.
3. `object.metadata.labels['team'] != ''`: checks that the value is not an empty string.

In a real environment, you need to test defaulting, oldObject/update semantics, object schema, and behavior when labels are removed/modified. If labels are used for tenant authorization, you must add **owner identity/trusted source** verification rather than letting users set `team=security` themselves and trusting it.

### 9.2. Binding Selects Scope and Actions

```yaml
# ILLUSTRATION ONLY, DO NOT APPLY.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-team-label-in-lab
spec:
  policyName: require-team-label.example.invalid
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        admission.example.invalid/enforce-team-label: "true"
```

Both the policy and binding are **cluster-scoped**, even though the binding matches namespaced Pods via a selector.

Meaning of actions:

- `Deny`: rejects the request when validation fails.
- `Warn`: sends a warning to the client without necessarily blocking.
- `Audit`: records information via the audit mechanism, if an audit pipeline is configured to collect it.

In `ValidatingAdmissionPolicyBinding`, combining `validationActions` has API constraints; in particular, **do not configure `Deny` and `Warn` together in the same binding**. For a safe rollout, you can start with `Warn`/`Audit`, observe violations, and then transition through a formal process to `Deny` once there is sufficient confidence.

### 9.3. CEL Is Useful but Does Not Replace Every Webhook

CEL is suitable for many conditions **on the object** and parameters with clear schemas/trust, avoiding the need to operate a separate HTTPS webhook for every policy. However:

- It cannot call external APIs for dynamic verification like a custom-designed webhook service.
- It does not mutate objects when using **ValidatingAdmissionPolicy**.
- It does not replace RBAC authorization or business-level permissions.
- Complex expressions need testing for error behavior, short-circuiting, and evaluation cost limits.
- Namespace selectors, params, bindings, failurePolicy, and permission to modify policies can all create risk if ownership is lacking.

If out-of-cluster lookups, specialized signature validation logic, or controlled side effects are required, evaluate whether a webhook is truly needed and mitigate availability, network, and secret exposure risks.

## 10. FailurePolicy, Timeout, and Impact on Cluster Availability

### 10.1. `failurePolicy: Fail` — Protects Enforcement, Increases Dependency

For a webhook matching a request:

```yaml
failurePolicy: Fail
timeoutSeconds: 3
```

If the API server cannot call the webhook under the relevant error/timeout semantics, the request **may be rejected**. This can be right for a security policy that must fail-closed, but it also causes:

- Pods not to be created when the webhook server is unavailable.
- Deployment rollouts/Job scheduling to stall even when the cluster has capacity.
- Pod replacement to fail right when a node outage occurs.
- API latency to increase while waiting for webhook timeouts.
- Webhook control plane dependency self-deadlock if the webhook's own deployment is blocked by the webhook itself.

Therefore, a fail-closed webhook **must be operated as critical infrastructure**: HA, resources, readiness, TLS rotation, network tests, bootstrap exclusions/guardrails, and a recovery runbook.

### 10.2. `failurePolicy: Ignore` — Reduces Availability Coupling but Fails Open

```yaml
failurePolicy: Ignore
```

When a **webhook invocation encounters an error** under supported mechanisms, Kubernetes can continue processing admission while **ignoring the webhook call error**. For purely telemetry policies or non-mandatory mutations, some designs choose `Ignore` to avoid blocking workloads.

However:

- If it is the **only validating security policy**, failing open can let violating objects slip through when the webhook is down.
- If it is a **mutating webhook injecting a required component**, objects without the injection may be created and run improperly.
- `Ignore` does not mean "ignore every deny": a webhook that **was called and returned a valid `allowed:false`** still rejects the request.
- Do not enable `Ignore` just to mask certificate/TLS/endpoint errors without evaluating the security outcome.

**No single `failurePolicy` value is optimal for every admission webhook.** The decision must tie to security goals, availability, blast radius, and other defense layers.

### 10.3. A Short Timeout Does Not Replace a Healthy Webhook

`timeoutSeconds` has valid API bounds (typically 1–30 seconds for admissionregistration v1). For example, a 3-second timeout helps prevent requests from hanging too long, but if the webhook normally takes 5 seconds due to an external service call, it will cause continuous errors.

Principles:

1. Handlers respond quickly; avoid depending on a slow external service on every API request.
2. Cache policy data that **is allowed to be cached**, with proper TTL/invalidation.
3. Provision redundant replicas and a reliable network path from the API server.
4. Monitor p95/p99 latency, error rate, timeouts, and saturation.
5. Do not set timeout to the maximum and consider a deadlock fixed.

### 10.4. Webhooks Are Part of the Pod Creation Path, Not Just an Auxiliary API

Suppose the cluster has an incident and a Deployment needs to create replacement Pods:

```text
Node A fails → controller wants to create a new Pod
    ↓
Mutating webhook was running on Node A itself
    ↓
No healthy endpoints + failurePolicy Fail
    ↓
Pod CREATE is rejected
    ↓
Application cannot recover even though scheduler/Node B has capacity
```

This is a **failure dependency** that can be avoided through HA and sensible bootstrap exemptions, not by removing all admission security.

### 10.5. Self-Blocking Webhook Workloads

If a webhook applies its own policy to mutate/validate all Pods and **its own webhook Pods also match**, a misconfiguration can prevent the webhook from **rolling out a fix**.

Strategy:

- Separate system and application namespaces; exemptions must be protected from untrusted actors.
- Ensure the webhook deployment/Service/CA are created **before** enabling `Fail` for a broad scope.
- Test rollouts on a canary namespace.
- Provide a recovery runbook for the platform team with clear permissions and audit logging on use.
- Do not use a namespace label that users can edit themselves as a security policy bypass.

### 10.6. SideEffects and Dry-Run

A webhook configuration must declare an appropriate `sideEffects` value. The two values commonly used in `admissionregistration.k8s.io/v1` are:

- `None`: the webhook performs no side effects outside the admission response.
- `NoneOnDryRun`: the webhook may have side effects during normal requests but has **no** side effects when `dryRun` is requested.

When a client invokes `--dry-run=server`, the API server must ensure matching webhooks support dry-run per their declaration. If the configuration does not support dry-run or the webhook violates the contract, server dry-run may be blocked or produce unintended results.

**A webhook should avoid side effects even when handling real requests.** Because admission may be retried, rejected by another policy, or a transaction may not persist, having a webhook call an external API to create resources can leave **unintended orphan state**. Separating side effects into a controller/reconciliation loop with ownership/idempotency is usually safer.

### 10.7. Do Not Use Dry-Run for Destructive Tests

Server-side dry-run does not persist Kubernetes objects, but it still **sends requests to matching admission hooks**. You must ensure webhooks declare and implement `sideEffects` properly; do not use dry-run to send real credentials or sensitive objects to unreviewed webhooks.

In this lesson's lab, only use dummy data and the built-in `LimitRange`; do not deploy custom webhooks or call external services.

## 11. Lab: Observing Mutation and Validation with LimitRange

This lab uses **a dedicated namespace, a namespaced LimitRange, and Pod server-side dry-runs**. It helps distinguish:

1. **Mutating behavior:** the API server populates `resources.requests`/`limits` from the `LimitRange` when the container omits them.
2. **Validating behavior:** the API server rejects a Pod whose resources exceed the `LimitRange` `min`/`max`.
3. **No Pod persisted:** `--dry-run=server` checks without creating a real Pod.
4. **No cluster-scoped webhooks:** avoids the risk of affecting other teams' workloads.

This is a **lab demonstrating two admission behaviors in a single built-in plugin**; it does not prove that a custom mutating webhook shares the same implementation mechanism.

### 11.1. Preflight: Context, Permissions, and Scope

Prerequisites:

- Lab cluster where you are allowed to create a Namespace or have been assigned a dedicated namespace.
- Permission to create a `LimitRange` in the lab namespace, or platform readiness to provide an approved sample LimitRange.
- The `LimitRanger` admission plugin is active (common in many distributions, though **must be verified by output on the actual cluster**).
- The API server supports server-side dry-run and active admission webhooks allow dry-run.
- No other policy rejects the demo Pod before you can observe `LimitRange` behavior.
- Dummy data only: no real Secrets/credentials, no privileged Pods, no host access.

Check:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace admission-diff-lab
kubectl auth can-i create limitranges -n admission-diff-lab
```

**Note:** When the namespace does not exist yet, `can-i` results beforehand may not fully reflect policies/admission of the new namespace. Use this only as a reference check; verify again after creating the namespace.

If namespace `admission-diff-lab` is not owned by anyone and you are allowed to create it:

```bash
kubectl create namespace admission-diff-lab
```

If the namespace already exists and does not belong to you, **do not use or delete** that namespace. Choose a unique dedicated namespace, update the name consistently across all manifests/commands, or ask the platform team to prepare a lab space.

After creating the namespace:

```bash
kubectl auth can-i create limitranges -n admission-diff-lab
kubectl auth can-i create pods -n admission-diff-lab
kubectl get limitranges -n admission-diff-lab
```

If `create limitranges` is not allowed, stop before the LimitRange creation step; **do not grant yourself extra permissions**—complete only the theoretical analysis exercises or use an assigned sandbox environment.

### 11.2. Create a LimitRange with Defaults and Min/Max

Create `admission-lab-limitrange.yaml`:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: pod-resource-guardrails
  namespace: admission-diff-lab
  labels:
    lesson: admission-diff
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "400m"
        memory: "256Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
```

Explanation:

| Field | Value | Meaning |
| --- | --- | --- |
| `min.cpu` | `50m` | Container resources below minimum may be rejected |
| `max.cpu` | `400m` | Container resources above maximum are rejected by applicable checks |
| `defaultRequest.cpu` | `100m` | Default CPU request when unspecified |
| `default.cpu` | `200m` | Default CPU limit when unspecified |
| `min.memory` | `32Mi` | Minimum memory threshold |
| `max.memory` | `256Mi` | Maximum memory threshold |
| `defaultRequest.memory` | `64Mi` | Default memory request |
| `default.memory` | `128Mi` | Default memory limit |

All values are for a **small lab**, not recommended sizing for production applications.

Apply:

```bash
kubectl apply --dry-run=server -f admission-lab-limitrange.yaml
kubectl apply -f admission-lab-limitrange.yaml

kubectl get limitrange pod-resource-guardrails \
  -n admission-diff-lab -o yaml
kubectl describe limitrange pod-resource-guardrails \
  -n admission-diff-lab
```

When `LimitRanger` is enabled, it uses the `LimitRange` to default resources and enforce the defined thresholds. Do not think of the `LimitRange` object as "automatically patching all running Pods"; admission defaults apply to **processed requests**, not retroactively rewriting all old Pods.

### 11.3. Pod Missing Resources to Observe Mutation

Create `admission-lab-pod-defaults.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-defaults-demo
  namespace: admission-diff-lab
  labels:
    lesson: admission-diff
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
```

The container **does not declare `resources`**. This is intentional so admission mutation is clearly visible.

First inspect client-side dry-run:

```bash
kubectl apply --dry-run=client \
  -f admission-lab-pod-defaults.yaml -o yaml
```

Typically the client-side output still reflects the manifest without CPU/memory requests/limits **from the LimitRange**, because client-side does not run API server admission.

Next request an API server dry-run:

```bash
kubectl apply --dry-run=server \
  -f admission-lab-pod-defaults.yaml -o yaml
```

On a cluster with `LimitRanger` enabled and no other policy modifying the same fields, you should see a section similar to this in the returned object:

```yaml
# ILLUSTRATIVE OUTPUT SNIPPET, NOT THE ORIGINAL MANIFEST.
spec:
  containers:
    - name: app
      resources:
        limits:
          cpu: 200m
          memory: 128Mi
        requests:
          cpu: 100m
          memory: 64Mi
```

**Permissible conclusion:** the API server applied default resources to the object **during request admission**. No Pod needs to run on a node to prove this, and `--dry-run=server` **does not create a real Pod**.

Verify no Pod was saved:

```bash
kubectl get pod admission-defaults-demo -n admission-diff-lab
```

A `NotFound` result is **normal** when only a dry-run was executed. If a Pod already existed from a previous operation, do not infer that dry-run just created it; check owner/timestamp and stop instead of accidentally deleting an object.

### 11.4. Pod Exceeding Maximum to Observe Validation

Create `admission-lab-pod-rejected.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-rejected-demo
  namespace: admission-diff-lab
  labels:
    lesson: admission-diff
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: "600m"
          memory: "64Mi"
        limits:
          cpu: "800m"
          memory: "128Mi"
```

CPU request/limit is **greater than the LimitRange max `400m`**. Run **server-side dry-run only**:

```bash
kubectl apply --dry-run=server \
  -f admission-lab-pod-rejected.yaml -o yaml
```

In a cluster applying `LimitRanger` as configured, the request **is rejected** with a message similar to:

```text
Error from server (Forbidden): ... maximum cpu usage per Container
is 400m, but limit is 800m ...
```

Exact error wording may vary by Kubernetes version and admission plugins. Core behavior:

- The submitted object contains CPU exceeding policy.
- The API server **does not rewrite `800m` to `400m` to "save" the object** during validation.
- The request is rejected; the Pod is not stored.

A server-side dry-run error may come from **another policy** (Pod Security, webhook, quota) before reaching `LimitRanger`. Read the error and Events/audit per your permissions; do not attribute every `Forbidden` to `LimitRange`.

### 11.5. Valid Pod with Explicit Resources

Create `admission-lab-pod-valid.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-valid-demo
  namespace: admission-diff-lab
  labels:
    lesson: admission-diff
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
```

Test:

```bash
kubectl apply --dry-run=server \
  -f admission-lab-pod-valid.yaml -o yaml
```

If the request is accepted, you have observed **both min/max constraints and valid resource declarations**. However, this **does not yet** prove the scheduler will find a node, image pull will succeed, or the container will run healthily.

**Creating a real Pod is not required.** If the platform requires a live running demo, you must have permission/approval, create only the new `admission-valid-demo` Pod in the lab namespace, and clean up only your own resource; dry-run is sufficient for this lesson.

### 11.6. Results Table to Record

| Test | Input | Expected if LimitRanger Is Active | What It Proves |
| --- | --- | --- | --- |
| Client dry-run, missing resources | No requests/limits | No defaults from API admission | Client validation differs from server admission |
| Server dry-run, missing resources | No requests/limits | Shows `100m/64Mi` requests and `200m/128Mi` limits | Mutation/defaulting |
| Server dry-run, exceeds max CPU | `request=600m`, `limit=800m` | Request denied due to max `400m` | Validation/enforcement |
| Server dry-run, valid resources | `100m/64Mi`, `200m/128Mi` | Accepted | Validation allow |
| `kubectl get pod` after dry-run | Not persisted | `NotFound` for a previously absent Pod | Dry-run does not create workloads |

Note: with `Pod defaults`, **`LimitRanger` both mutates and validates**. You should not conclude there is a dynamic `MutatingWebhookConfiguration` solely from seeing `resources` added to a Pod.

### 11.7. If Results Differ from Expectations

| Symptom | Possibility | How to Check |
| --- | --- | --- |
| Server dry-run Pod missing resources gets no defaults | `LimitRanger` not enabled, another policy intervened, `LimitRange` not saved properly | `describe limitrange`, cluster admission config confirmed by platform |
| Server dry-run denied before seeing mutation | Pod Security, ResourceQuota, webhook, schema, or another namespace policy | Read full API server error, namespace labels/policies |
| `dry-run=server` reports unsupported side effects | A matching webhook does not support dry-run per schema/config | Platform reviews `sideEffects`; do not alter cluster-wide webhooks from the lab |
| Applying `LimitRange` returns Forbidden | RBAC lacks `create limitranges` or policy blocks it | `kubectl auth can-i`, platform owner |
| Valid Pod stays Pending if created for real | Scheduler/node/quota/image or runtime | `kubectl describe pod`; do not blame admission once Pod is stored |
| CPU request differs from expected | Multiple `LimitRanges` or other mutating webhooks | Inventory namespace/policies, inspect admission chain |
| Same file passes client dry-run, fails server dry-run | Server admission enforces policy | This can be a completely expected result |

### 11.8. Clean Up Only Your Lab Objects

Only when you are the owner of the resources just created:

```bash
# The lab created no real Pods; delete only the created LimitRange.
kubectl delete -f admission-lab-limitrange.yaml

# Delete the namespace only if you created it yourself and confirmed no other resources exist.
kubectl delete namespace admission-diff-lab
```

**Do not delete another team's LimitRange or a namespace containing existing data.** If the lab took place in a shared namespace provided by the platform, delete only the lab `LimitRange` per owner approval and **do not delete the namespace**.

### 11.9. What the Lab Proved and Did Not Prove

| Observation | Can Conclude | Cannot Conclude |
| --- | --- | --- |
| Server dry-run outputs requests/limits | Admission/defaulting added fields in the request | There is a custom HTTP mutating webhook |
| Exceeding max is denied | Validation enforcement runs on API requests | All other security policies are correct |
| Valid Pod is allowed by dry-run | Admission accepts the payload within checked scope | Pod is Ready or workload is secure in every aspect |
| No Pod exists after dry-run | The request was not persisted | Custom external webhook side effects definitely do not exist |
| `LimitRange` in a dedicated namespace | Policy resource applies within namespaced scope | Namespace labels/permissions automatically isolate all other workloads |

## 12. Deploying Admission Webhooks Safely on a Real Cluster

### 12.1. Do Not Start with `Fail` Cluster-Wide

A rollout path suitable for many organizations:

1. **Inventory:** list API resources/operations/namespaces needing the policy.
2. **Threat model:** which rules are mandatory, and which should only be advisory?
3. **Prototype:** write idempotent mutation and deterministic validation.
4. **Unit/contract tests:** `AdmissionReview`, `JSONPatch`, malformed request errors, timeout, TLS, `sideEffects`.
5. **Staging:** sandbox namespace with representative workloads; measure latency/errors.
6. **Canary:** match only owner-approved namespaces; monitor mutated objects and denials.
7. **Observe:** if the tool supports audit/warn, collect violations before enforcing.
8. **Conditional enforce:** expand scope with review and verify bootstrap/control plane dependencies.
9. **Monitor:** HPA/rollout/Job `FailedCreate`, admission latency, webhook endpoints, CA rotation.
10. **Rollback:** restore policy/configuration following an approved runbook.

These are rollout principles, **not instructions for learners to create cluster-wide webhooks**.

### 12.2. Verify the HTTPS Endpoint from the API Server Side

A webhook working from a debug Pod to the Service does not prove **kube-apiserver → webhook Service** works, especially on managed control planes or private-endpoint networks.

Platform teams need to check:

- Service DNS/name/namespace/port/path.
- TLS cert SAN matching the service hostname and CA bundle.
- Control-plane-to-node/Service routing, firewalls, and proxies.
- Endpoints/EndpointSlices and readiness of webhook Pods.
- PodSecurity/NetworkPolicy affecting webhook networking.
- Bootstrap scheduling when the webhook has no replicas yet.
- Self-recovery if certificates expire or nodes fail.

### 12.3. Prevent Webhooks from Calling the API Server in Dependency Loops

Inside an admission handler, if the webhook calls the API server to look up many objects:

```text
API server waits for webhook A
  → webhook A calls API server to GET data
  → secondary request may be blocked by another policy or dependency
  → timeout or indirect deadlock
```

Good design:

- Avoid API lookups on the critical path when possible.
- Use synchronized informers/caches with stale-data evaluation.
- Do not mutate external state inside an admission request.
- Reasonable timeouts and controlled retries.
- Test partial API server/network failures.
- Do not use a policy that requires itself to be healthy in order to deploy its own fix when broken.

### 12.4. Ensure Idempotence and Avoid Field Ownership Contention

Two mutating webhooks editing the same fields:

```text
metadata.labels.owner
spec.containers[]
spec.tolerations[]
spec.volumes[]
```

can overwrite each other or produce conflicting values. Each webhook should:

- Only modify fields it truly owns.
- Not delete/rewrite an entire map/list if only one element is needed.
- Use standard JSONPatch paths and check parent paths.
- Not add duplicate sidecars/volumes when reinvoked.
- Be tested together with service mesh injectors, security agents, and platform defaulting.
- Ensure final validation does not conflict with mutation.

### 12.5. Limit Scope Before Optimizing Code

For a security policy:

```text
Which namespaces are protected?
Who has permission to change namespace labels?
Which Pods/Deployments/Jobs or CRDs need to match?
Must CREATE only, or UPDATE/DELETE also be checked?
Which Pod subresources need separate scoping?
Could the webhook accidentally apply to kube-system/control-plane workloads?
Which exception namespaces exist? Who governs exceptions?
```

Wrong scope can be more dangerous than a wrong validation expression. For example, a webhook matching only Pod `CREATE` will not block someone authorized to edit a Deployment template if Pods are created by another controller and the webhook can be bypassed via an easily editable selector label.

### 12.6. Mutate Sensibly, Validate Invariants

A typically resilient policy architecture:

```mermaid
flowchart TD
    A["Request object"]
    B["Mutation:\nfill valid defaults,\nmetadata/injection"]
    C["Validation:\nsecurity invariants,\nquota, bounds"]
    D["Object is stored"]
    E["Denied with specific message"]
    A --> B --> C
    C -->|"Pass"| D
    C -->|"Fail"| E
```

Do not rely purely on mutation as a security guardrail when a field can be altered by an actor or the webhook might fail/fail-open. And do not use validation to fix fields apps fail to declare hoping another controller will fill them in.

## 13. Troubleshooting: Where Was the API Request Blocked?

### 13.1. Layered Error-Reading Workflow

```mermaid
flowchart TD
    A["kubectl apply / rollout failed"]
    B{"Right cluster/namespace\nand authenticated?"}
    C["Kubeconfig context,\ncredentials, API reachability"]
    D{"Is caller allowed by RBAC\nfor this verb/resource?"}
    E["kubectl auth can-i,\nrolebindings, authorizers"]
    F{"Did object pass schema/defaulting\nand API validation?"}
    G["Manifest version/field types,\nserver-side dry-run"]
    H{"Did mutating admission\nreturn an error or timeout?"}
    I["Webhook endpoint/TLS/CA,\nvalid patch, namespaceSelector"]
    J{"Did validating admission\nor another policy deny?"}
    K["LimitRange/Quota/PodSecurity,\nVAP/CEL/webhook deny message"]
    L["Object stored:\ncheck scheduler/controller/runtime"]
    A --> B
    B -->|"No"| C
    B -->|"Yes"| D
    D -->|"No"| E
    D -->|"Yes"| F
    F -->|"No"| G
    F -->|"Yes"| H
    H -->|"Error"| I
    H -->|"No error"| J
    J -->|"Denied"| K
    J -->|"No deny"| L
```

Key point: **a Pod that exists but is Pending** may be a scheduler/volume issue; **a Pod not created due to a webhook deny** is an admission issue. Do not apply the same fix to both cases.

### 13.2. Common Errors

| Symptom | Likely Cause | Remediation Direction |
| --- | --- | --- |
| `Forbidden: User cannot create pods` | RBAC authorization deny | Check `auth can-i`, Role/RoleBinding; do not loosen admission |
| `admission webhook ... denied the request` | Webhook returned `allowed:false` | Read deny message, fix manifest/policy per owner |
| `failed calling webhook`, timeout | Service has no endpoints, TLS, network, overload | Check control-plane connectivity and webhook health |
| `x509: certificate signed by unknown authority` | Wrong `caBundle` or TLS chain | Rotate CA/cert via process; do not disable TLS |
| `jsonpatch ... invalid` | Mutator returned bad patch, missing path, wrong patchType | Test webhook code/idempotence; do not bypass security |
| `no endpoints available for service` | Webhook Pods NotReady or wrong Service selector | Inspect Service/EndpointSlice/readiness per permissions |
| `Pod is forbidden: violates PodSecurity` | Pod Security admission deny | Fix securityContext/host settings; do not disable PSA arbitrarily |
| `exceeded quota` | ResourceQuota blocked it | Check namespace quota/requests/limits |
| `maximum cpu usage ...` | LimitRanger max validation | Lower requests/limits per policy or request approved quota change |
| `dry-run ... side effects` | Webhook does not properly support dry-run | Review webhook `sideEffects`; do not change cluster config on your own |
| Deployment created, Pods not | Pod CREATE admission deny afterward | Inspect ReplicaSet Events/`FailedCreate` |
| Pod has unwanted sidecar | Mutating webhook injection, rollout config | Inspect actual Pod spec, webhook matches, injector policy |
| Pod missing expected sidecar | Selector mismatch, webhook unavailable/fail-open | Check labels/`failurePolicy`/endpoint logs |
| Pod has defaults differing from Git file | API defaulting/LimitRange/mutator | Compare client/server dry-run and Pod spec |
| Webhook CPU/latency spikes | API traffic spike, slow handler, external lookup | Capacity, HPA/metrics, caching, timeout |
| CEL policy not applying | Missing binding, namespaceSelector mismatch, API/version | Read policy/binding/params and validationActions |
| `Warn` appears without deny | Binding uses warn/audit instead of deny | This may be an intentional rollout stage |
| Old Pods still violate new policy | Admission does not retroactively rewrite old objects | Migration/rollout/scan per runbook |

### 13.3. Scope-Appropriate Commands to Read Configuration

In a namespace you are allowed to access:

```bash
kubectl config current-context
kubectl get namespace YOUR_NAMESPACE --show-labels
kubectl get limitranges -n YOUR_NAMESPACE
kubectl get resourcequotas -n YOUR_NAMESPACE
kubectl get pods -n YOUR_NAMESPACE
kubectl get events -n YOUR_NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

If a reviewer/platform user has permission to read cluster-wide admission resources:

```bash
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfigurations
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

Some resource types do not exist on unsupported clusters/versions. **Do not install CRDs yourself or change kube-apiserver flags** to fix being unable to read these resources.

### 13.4. Checking Webhook Match Points

When you know which webhook denied a request:

```text
Configuration name?
Webhook name?
CREATE/UPDATE/DELETE/CONNECT?
apiGroup/resource/subresource/version?
Namespace labels and object labels?
matchPolicy, namespaceSelector, objectSelector, matchConditions?
failurePolicy, sideEffects, timeoutSeconds?
Are Endpoint/CA still valid?
```

If even one condition fails to match, the webhook may **not be invoked**. Conversely, a webhook matching broader than intended can block system namespaces.

### 13.5. Check Controller Events After Applying a Workload

If a Deployment applies successfully but is not Ready:

```bash
kubectl describe deployment DEPLOYMENT_NAME -n YOUR_NAMESPACE
kubectl get replicasets -n YOUR_NAMESPACE
kubectl describe replicaset REPLICASET_NAME -n YOUR_NAMESPACE
```

A ReplicaSet showing a `FailedCreate` Event with an admission webhook deny message indicates the controller **could not create Pods**. The fix differs from a Pod that was created but hit `ImagePullBackOff`, `FailedScheduling`, `FailedMount`, or `CrashLoopBackOff`.

### 13.6. Audit and Logs Must Not Contain Secret Data

`AdmissionReview.request.object` can contain the **entire Secret object** or credentials if the webhook matches sensitive resources. Handlers should not log raw request JSON, JWTs, or environment values.

Instead, log in a controlled manner:

- AdmissionReview UID, webhook name, operation.
- Resource kind/namespace/name if permitted internally.
- Policy ID/version, outcome, reason code.
- Latency and error category.
- Correlation with API audit ID when available.

Mask/redact sensitive data; restrict log viewing permissions and retain per policy. A security webhook that leaks Secrets into an observability system can cause more harm than the issue it tries to prevent.

### 13.7. When a Webhook Stalls the Cluster

Incident runbook for platform teams:

1. Identify the webhook/policy **actually causing the impact** based on errors, audit, and metrics.
2. Check webhook Pods/Service/TLS/network path and recent rollouts.
3. Assess the impact of `failurePolicy: Fail` on creating/updating Pods/critical resources.
4. If policy changes are needed to recover, use an approved break-glass account with a **minimal, time-bounded** change and audit logging.
5. Restore HA/certificates/endpoints and re-enforce the policy; do not leave fail-open active longer than intended.
6. Run negative tests to confirm security invariants remain protected.
7. Summarize root cause and adjust selectors/timeouts/monitoring so the incident does not recur.

**Do not instruct learners to broadly delete MutatingWebhookConfiguration/ValidatingWebhookConfiguration** on a shared cluster. Deleting policies can strip supply chain protection, mTLS, tenant isolation, and admission controls for the entire organization.

## 14. Understanding AdmissionReview Before Writing a Real Webhook

### 14.1. What Data the Webhook Receives

To write a proper handler, you need to understand the conceptual structure of `AdmissionReview.request`:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "demo-uid-001",
    "kind": {
      "group": "",
      "version": "v1",
      "kind": "Pod"
    },
    "resource": {
      "group": "",
      "version": "v1",
      "resource": "pods"
    },
    "operation": "CREATE",
    "namespace": "admission-diff-lab",
    "dryRun": true,
    "userInfo": {
      "username": "system:serviceaccount:admission-diff-lab:deployer"
    },
    "object": {
      "apiVersion": "v1",
      "kind": "Pod",
      "metadata": {
        "name": "demo-pod",
        "namespace": "admission-diff-lab"
      },
      "spec": {
        "containers": [
          {
            "name": "app",
            "image": "busybox:1.36"
          }
        ]
      }
    }
  }
}
```

This is a **simplified request for learning the structure**, not an API request dump from a cluster. A real AdmissionReview may include additional fields: `requestKind`, `requestResource`, `subResource`, `requestSubResource`, `name`, `oldObject`, `options`, `userInfo.groups`, and `userInfo.extra`. Do not assume any field always has the same value across all API operations.

### 14.2. Fields That Must Be Handled Carefully

| Field | Proper Usage | Mistake to Avoid |
| --- | --- | --- |
| `uid` | Return the exact request UID in `response.uid` | Returning a hardcoded UID for every request |
| `operation` | Distinguish CREATE/UPDATE/DELETE/CONNECT | Trying to read `object.spec` on DELETE when `object` may be null |
| `object` | Read the new object for CREATE/UPDATE as appropriate | Assuming there are no Secret values |
| `oldObject` | Compare before/after on UPDATE/DELETE if provided by the API | Failing to handle null or version conversion |
| `namespace` | Combine with matching and policy ownership | Trusting namespace labels as an absolute security boundary |
| `userInfo` | Audit/validate permissions based on API-server-supplied data when appropriate | Accepting identity from user-supplied annotations |
| `dryRun` | Avoid side effects and test properly | Writing to an external database during dry-run |
| `kind/resource` | Match exact API group/version/resource | Confusing Pod with Deployment template or subresource |

**Do not write logic like "if name starts with system- then always allow"** without proving namespace/ownership and threat model. Resource names can be chosen by the requester.

### 14.3. Validating Webhook Response

Allow:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "demo-uid-001",
    "allowed": true
  }
}
```

Deny:

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "demo-uid-001",
    "allowed": false,
    "status": {
      "reason": "Forbidden",
      "message": "Missing required team label"
    }
  }
}
```

Do not include `response.patch` for a validating webhook. An `allowed:true` response does not grant RBAC permissions and does not override other validation policies.

### 14.4. Mutating Webhook Response

If mutation is needed, an `allowed:true` response can carry:

```text
response.patchType = JSONPatch
response.patch     = base64(JSON encode(JSONPatch operations))
```

Example patch logic:

```json
[
  {
    "op": "add",
    "path": "/metadata/annotations/policy.example.invalid~1reviewed",
    "value": "true"
  }
]
```

You must ensure the `annotations` map exists and the patch does not clobber other annotations; in real code, handle nulls/defaulting, escaping, and JSON Patch paths. **Do not use JSON MergePatch as `patchType` for Kubernetes admission webhooks when the API expects `JSONPatch`.**

### 14.5. Webhook Testing Must Include Adversarial Cases

Beyond the happy path, test:

1. Objects missing labels/annotations/resources.
2. Objects already mutated earlier.
3. Objects with multiple containers, initContainers, and sidecars.
4. CREATE and UPDATE with differing `oldObject`/`object`.
5. DELETE or CONNECT where the request body differs from CREATE.
6. Non-matching namespace/object selectors.
7. Dry-run and real requests.
8. Expired TLS/certificates.
9. Webhook server timeouts/unavailability.
10. Kube-apiserver reinvocation or multiple webhooks editing the same field.
11. Denial messages not leaking sensitive data.
12. Cluster rollback when a new policy blocks critical workloads.

**Do not run destructive tests on a production API server.** Use unit tests with mocked AdmissionReviews, sandbox kind clusters, and staging canaries.

## 15. Practical Scenarios for Choosing Mutation vs. Validation

### 15.1. Every Container Must Have CPU/Memory Requests

**Mutation approach:** use `LimitRange` to populate default requests/limits. Useful for learning environments, Pod-generating tools, or teams without complete resource sizing.

**Validation approach:** reject containers missing requests so developers measure and declare them in GitOps. Useful when applications have distinct resource profiles.

**Combined:** provide small safe defaults and enforce min/max, quotas, and HPA behavior. Do not set unreasonable defaults that distort autoscaling CPU utilization measurements.

### 15.2. Pods Must Run from an Approved Image Registry

**Validation is usually appropriate:** policy denies image references outside the allowlist. Mutating to rewrite `image` to a different registry can alter the **executed artifact** and break reproducibility.

You must cover initContainers, ephemeral containers, image digests/signatures, and other launch paths per policy; an expression checking only main containers may lack coverage.

### 15.3. Auto-Injecting a Service Mesh Sidecar

**Mutation is appropriate:** the injector adds proxy containers/volumes/annotations per configuration. However, you need:

- Clear opt-in/opt-out, with selectors protected if they affect security.
- Compatibility with Pod Security and requests/limits.
- Idempotence, without duplicating sidecars on reinvocation.
- Verification of readiness, startup, mTLS, and traffic interception.
- Controlled exemptions for the mesh/injector's own control plane.

Validation can require in-scope workloads to have valid mesh configuration **after mutation**. Do not assume every Pod must have a sidecar injected to be secure if the mesh architecture uses sidecarless/ambient mode.

### 15.4. Forbidding Privileged Containers in Application Namespaces

**Validation is appropriate:** deny `securityContext.privileged: true` via Pod Security Standards/admission policy. Mutating `privileged: true` to `false` can cause applications to fail obscurely and mask the violating intent.

First evaluate whether built-in **Pod Security Admission** already suffices; there is no need to write a custom webhook if built-in policy meets the requirement.

### 15.5. Namespaces Require an Owner Label

Mutation can add the label to new namespaces from a **trusted** owner registry, but if the requester picks the team label themselves, that label **does not prove authorization**.

Validation can require the label/annotation; separate admission/RBAC must prevent users from changing labels used to bypass policies. A mutator should not automatically assign `security-approved=true` just because a namespace is created.

### 15.6. Sidecar Needs a Projected Token Volume

Mutation can inject token projections and env configuration for workload identity or agents. Risks:

- Wrong token audience, SDK fails to refresh, credentials mounted into containers that do not need them.
- `automountServiceAccountToken: false` or Pod Security policies causing differences.
- Namespace lacks sufficient IAM trust; Pod runs but cloud API returns 403.

Validation should check the KSA/annotation/Pod security against the approved contract; do not assume seeing a token file means cloud authorization is correct.

### 15.7. Default StorageClass for PVCs

Kubernetes can populate a default `storageClassName` for PVCs under applicable conditions. This is **mutation/defaulting**, which heavily impacts cost and the `reclaimPolicy` of dynamically provisioned PVs.

Validating policies can block certain storage classes unsuitable for production data. However, do not mutate an existing PVC to a new class assuming a Bound volume will automatically migrate data.

### 15.8. Developer Sees No Sidecar in GitOps Manifest, but the Live Pod Has One

This may be mutation at **Pod CREATE** by a webhook. It is not necessarily "Git drift" caused by a user editing manually.

When debugging, compare:

```text
GitOps desired Deployment template
  → Deployment object after admission
  → ReplicaSet template
  → Pod object after mutation
  → Running containers
```

If the webhook only matches Pod CREATE, the Deployment template may not contain the sidecar, while the final Pod does. Do not delete the sidecar directly on the Pod expecting a lasting fix.

### 15.9. Admission Webhook Fails During a Node Outage

A sidecar injector mutating webhook has only one replica; the node hosting it fails. A wave of new Pods cannot be created due to `failurePolicy: Fail`.

**Lesson:** mandatory mutation must be operated with HA as infrastructure. If the injection is only optional metadata, consider appropriate failure semantics; if mandatory for security, fail-closed requires HA and tight recovery.

### 15.10. ValidatingAdmissionPolicy Warn/Audit Before Enabling Deny

A team wants to require a `team` label on every Pod, but many old workloads do not declare it yet. Enabling `Deny` immediately could break rollouts.

**Safe path:** deploy a binding matching only a canary with `Warn`/`Audit` to measure violations if supported by the API; update manifests; expand scope and enable `Deny` once owners/exceptions are reviewed.

### 15.11. Webhook Only Matches CREATE, but Policy Requires Label Not Be Removed Later

An object has a valid label at creation, but an updater can change/remove the label via UPDATE if the webhook does not match UPDATE.

**Lesson:** policies enforcing invariants must cover **the necessary operations**, considering subresources and old/new objects. Do not trust a CREATE-only policy if actors have permission to modify critical fields later.

### 15.12. Webhook Receives a Secret and Logs the Raw Request

A generic validating webhook matching all resources is deployed and logs the full `AdmissionReview.request.object` for debugging. When a user creates a Secret, logs contain encoded data/credentials.

**Lesson:** data exposure is a distinct admission risk. Narrow resource scope, redact logs, protect transport/retention, and evaluate why the webhook needs to receive Secret objects at all.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Mutating only modifies, never denies." | A mutating webhook can also return `allowed:false`. |
| "Validating webhooks can return a JSONPatch to fix a Pod." | Validation only allows/denies; it does not mutate objects. |
| "Admission runs before RBAC." | Admission normally runs after authentication/authorization in the request flow. |
| "If RBAC allows create, admission always allows." | Admission can block requests that passed RBAC. |
| "Admission can block GET/LIST/WATCH on Secrets." | GET/LIST/WATCH do not pass through admission this way; use authorization. |
| "A policy matching pods automatically checks every Deployment PodTemplate." | Pod and Deployment are different API resources; controllers issue separate Pod CREATEs. |
| "Pod CREATE allowed means the Pod is definitely Ready." | Scheduler/kubelet/image/volume/network can still fail. |
| "LimitRange is only a validating policy." | `LimitRanger` both defaults/mutates and enforces limits. |
| "ResourceQuota automatically fills CPU requests." | Quota primarily controls total usage, not per-container defaulting. |
| "VPA/HPA and admission are the same controller." | Admission processes requests; autoscalers reconcile workloads/replicas/resources via the API. |
| "Client dry-run passing means production apply will pass." | Client dry-run does not prove server admission. |
| "Server dry-run never has out-of-cluster effects." | Webhooks must declare and honor `sideEffects`; do not trust buggy webhooks. |
| "Creating a MutatingWebhookConfiguration provides a webhook server." | You need a running TLS/service/handler endpoint. |
| "Every webhook is called exactly once in a fixed order." | Do not rely on order; mutations can be reinvoked. |
| "`reinvocationPolicy: IfNeeded` guarantees A always runs after B." | It only supports conditional reinvocation, not a fixed ordering contract. |
| "`failurePolicy: Ignore` ignores explicit denies too." | Explicit `allowed:false` still denies; Ignore applies to webhook invocation errors. |
| "`failurePolicy: Fail` is always best." | Carries outage risk if the webhook is not HA; balance security/availability. |
| "Webhooks need to log full AdmissionReviews for auditing." | May contain Secrets/PII; redact and restrict logs. |
| "`objectSelector` is a solid security boundary." | Users can edit labels if not protected. |
| "`namespaceSelector` cannot be bypassed." | Namespace labels/ownership must be protected. |
| "ValidatingAdmissionPolicy requires writing an HTTPS server." | CEL VAP is a native validation mechanism; no separate validating webhook needed for that rule. |
| "Every cluster has the same CEL MutatingAdmissionPolicy ready." | Mutation APIs/features depend on version/distribution; verify first. |
| "New policies automatically fix old Pods." | Admission evaluates requests; it does not retroactively reconcile old objects. |
| "If a webhook fails, only one app is affected." | Broad matches and Fail can block Pod creation across many namespaces. |
| "Just switching failurePolicy to Ignore fixes an incident." | Can create fail-open security gaps or skip mandatory injections. |
| "Pod missing sidecar is an application bug." | Webhook selector/failurePolicy/endpoint may be failing. |
| "`Warn` means the request was denied." | Warning and denial are different actions. |
| "Validation allow means cloud IAM and Kubernetes RBAC are also right." | Admission does not replace authorization or external identity. |

## 17. Admission Design, Deployment, and Review Checklist

### 17.1. Understanding the Policy

- [ ] Determine whether the policy needs to **mutate** or **validate**, and why.
- [ ] Know that mutators can deny; validators must not return patches.
- [ ] Distinguish API defaulting, schema validation, RBAC, admission, scheduler, and controller reconciliation.
- [ ] Identify CREATE/UPDATE/DELETE/CONNECT operations and resources/subresources to match.
- [ ] Check whether built-in admission like LimitRange/ResourceQuota/PodSecurity already meets the need.
- [ ] Do not use admission as a substitute for `GET/LIST/WATCH` read permissions.
- [ ] Identify trusted data sources for mutated fields.
- [ ] Do not auto-assign security-sensitive labels/annotations from user-supplied data.
- [ ] If multiple mutators edit an object, design idempotence and field ownership.
- [ ] Have validating guardrails inspect the post-mutation object.

### 17.2. Webhooks/API and Operations

- [ ] Webhook service/endpoint is operational with HTTPS CA/certificate rotation.
- [ ] API server has network reachability to the webhook Service, not just Pod-to-Pod.
- [ ] `AdmissionReview`, `request.uid`, `patchType`, JSONPatch, and null fields are handled properly.
- [ ] `admissionReviewVersions` is compatible between API server and webhook.
- [ ] `sideEffects` matches contract; server-side dry-run is tested.
- [ ] `failurePolicy` has a threat model: fail-closed requires HA; fail-open has appropriate guardrails.
- [ ] `timeoutSeconds` is chosen per latency SLO, not to hide slow handlers.
- [ ] Multiple replicas, requests/limits, readiness, PDB, and bootstrap/repair path exist.
- [ ] `namespaceSelector`/`objectSelector` cannot be altered by untrusted actors to bypass policy.
- [ ] `matchPolicy`/`matchConditions` are verified against real resources/versions.
- [ ] No reliance on mutating/validating webhook invocation order.
- [ ] Do not enable `reinvocationPolicy` without idempotence tests.
- [ ] Admission logs do not contain raw Secrets/tokens/PII.
- [ ] Alerts exist for latency, timeouts, rejection rate, and webhook availability.

### 17.3. Scope and Rollout

- [ ] Namespace owners/labels, exception controls, and system namespaces are reviewed.
- [ ] Policy deployment uses IaC/GitOps with code review and rollback.
- [ ] Canary uses a non-production namespace first.
- [ ] Both positive and negative tests exist for the policy.
- [ ] Tested both client and server dry-run, not just YAML linting.
- [ ] If using VAP CEL, `ValidatingAdmissionPolicyBinding` and `validationActions` are correct.
- [ ] Observed Warn/Audit before switching to Deny when appropriate.
- [ ] Tested Deployment→ReplicaSet→Pod admission and controller-created objects.
- [ ] Tested Update/Delete and required subresources.
- [ ] An approved break-glass path exists that does not depend on the broken webhook.
- [ ] After rollout, verify applications are Ready, not just that object admission allowed them.
- [ ] Plan exists to control drift on old Pods not automatically updated by new admission policies.

### 17.4. Troubleshooting

- [ ] Verified kubeconfig context, caller, namespace, and RBAC verb/resource.
- [ ] Distinguished RBAC Forbidden from webhook/policy deny.
- [ ] Inspected ReplicaSet Events when Deployment applied successfully but Pods were not created.
- [ ] Checked LimitRange, ResourceQuota, PodSecurity labels, and admission webhooks per permissions.
- [ ] On timeout, checked endpoint/TLS/CA/NetworkPolicy from the control plane side.
- [ ] Do not change `failurePolicy: Ignore` in production as an ad-hoc workaround.
- [ ] Do not bulk-delete MutatingWebhookConfiguration/ValidatingWebhookConfiguration.
- [ ] Have redacted audit/logs sufficient to trace UID/policy/outcome.
- [ ] If a policy stalls the control plane, recovery is performed only by the platform owner with minimal, audited changes.

## 18. Self-Check Questions

1. How do mutating admission and validating admission differ in their **ability to modify objects**?
2. Can a mutating webhook return `allowed:false`?
3. Can a validating webhook return a JSONPatch to fix a Pod?
4. Does admission run before or after basic authentication/authorization checks?
5. Can a user with RBAC `create pods` have a `privileged: true` Pod blocked by admission?
6. Is admission the primary tool for blocking `get secrets`?
7. How does server-side dry-run differ from client-side dry-run?
8. Why does seeing `resources.requests` appear after server-side dry-run not prove an HTTP mutating webhook exists?
9. Which built-in plugin can both default resources and enforce min/max?
10. How does `ResourceQuota` differ from `LimitRange` in control target?
11. Does creating a `MutatingWebhookConfiguration` automatically install a server handler?
12. What TLS/network/Service components does a webhook need so the API server can call it?
13. How must `AdmissionReview.request.uid` be returned?
14. What patch format do mutating webhooks typically use?
15. Why must slashes in annotation names be escaped in JSON Pointer?
16. Why must mutations be idempotent?
17. Does `reinvocationPolicy: IfNeeded` guarantee exactly-once invocation and fixed webhook order?
18. Why must validation inspect the object **after mutation**?
19. Should a validating webhook rely on side effects of another validating webhook?
20. What impact can `failurePolicy: Fail` have when a webhook endpoint is unhealthy?
21. Does `failurePolicy: Ignore` skip a valid explicit `allowed:false`?
22. Does a large `timeoutSeconds` fix a webhook with a slow external dependency?
23. Which two `sideEffects` values are commonly declared to support dry-run in admissionregistration v1?
24. Why does server-side dry-run still need to evaluate webhook `sideEffects`?
25. How can `namespaceSelector` and `objectSelector` be abused by untrusted actors?
26. If a webhook only matches Pod CREATE, does it directly block a new Deployment object?
27. A Deployment is created, but the ReplicaSet reports `FailedCreate` due to admission deny—where do you check?
28. If a Pod already exists but is `FailedScheduling`, is admission blocking Pod CREATE?
29. Which expression language does `ValidatingAdmissionPolicy` use?
30. What factors does `ValidatingAdmissionPolicyBinding` decide?
31. Should `Warn`/`Audit` be used before `Deny` during a major policy rollout?
32. Can a CEL validation policy inject a sidecar?
33. When a policy requires an approved image registry, is mutation rewriting the image or validation denying usually easier to audit?
34. Why can a webhook become a single point of failure across many workloads?
35. Why should you not log raw `AdmissionReview.request.object`?
36. How can a Pod injected with a sidecar affect HPA/scheduler?
37. When a cluster has old policies, does a new admission policy automatically fix all running Pods?
38. In the lab, which CPU values from `LimitRange` are added to a Pod missing resources?
39. What happens to a Pod with CPU request `600m` and limit `800m` compared to `max.cpu=400m`?
40. Why does a valid Pod passing server dry-run not prove the application is ready to serve traffic?
41. What is the risk of a mutator automatically assigning `security-approved=true` based on an unprotected namespace?
42. Why must permissions to modify WebhookConfigurations, VAPs, and namespace labels be reviewed?
43. When a webhook is fail-closed and cannot roll itself out, what must the platform prepare?
44. Besides admission policies, what layers are needed to protect Secrets and workload identities?
45. Based on which signals can you distinguish RBAC, admission, and runtime errors?

**Answer Hints:** (1) Mutating can modify, validating cannot; (2) yes; (3) no; (4) after; (5) yes; (6) no, use RBAC/authorization; (7) server invokes admission without persisting, client does not; (8) built-in defaulting/LimitRanger can also add them; (9) LimitRanger; (10) aggregate quota vs. per-object defaults/min/max; (11) no; (12) HTTPS endpoint/Service/CA/network/readiness; (13) copy exact request.uid; (14) base64-encoded JSONPatch; (15) JSON Pointer uses `~1` for `/`; (16) reinvocation/multiple mutators may occur; (17) no; (18) controls the object that will actually be stored; (19) should not; (20) blocks creates/updates, affecting availability; (21) no; (22) no; (23) None and NoneOnDryRun; (24) webhook is still called and must not produce unintended effects; (25) modify labels to evade matching; (26) no, but controller-created Pods will be checked; (27) `describe replicaset`/Events; (28) no, scheduler is separate from admission; (29) CEL; (30) policy, matching scope, and validationActions; (31) yes when supported by policy/tool; (32) no; (33) validation deny usually clarifies accountability; (34) API server depends on the webhook on the critical path; (35) may contain Secrets/PII; (36) increases resource requests/usage, altering scheduling/HPA; (37) no; (38) CPU request 100m, limit 200m; (39) denied; (40) scheduler/kubelet/image/volume/app still follow; (41) attacker could receive an invalid trust label; (42) could bypass/alter security controls; (43) HA, bootstrap exemptions, and break-glass runbook; (44) RBAC, Pod Security, network, encryption, IAM, audit; (45) `auth can-i`, admission error/status/events, and Pod runtime/controller events.

## Summary

**Mutating admission and validating admission complement each other but do not do the same job.** Mutating admission can **add to or modify** an object before storage—such as filling CPU/memory defaults, attaching metadata, or injecting a sidecar—and can also deny if it cannot process safely. Validating admission **evaluates the object/request and allows or denies**, without returning a JSONPatch to modify it. Both operate within Kubernetes API processing **after appropriate authentication/authorization checks**, and do not replace RBAC, the scheduler, or controller reconciliation.

In practice, Kubernetes includes **built-in admission** (such as `LimitRanger`, `ResourceQuota`, `PodSecurity`), **dynamic webhooks** via `MutatingWebhookConfiguration`/`ValidatingWebhookConfiguration`, and **ValidatingAdmissionPolicy with CEL**. Not every object change comes from an HTTP mutating webhook; API defaulting and `LimitRanger` can also populate fields. Not every denial comes from a validating webhook; schema validation, RBAC, built-in plugins, or a mutating webhook denial can also reject requests.

Safe design means **mutating trusted defaults → validating mandatory invariants → testing server-side dry-run with dummy data → rolling out canary with monitoring → protecting webhook HA/TLS/network and selector scopes → having a rollback runbook**. When errors occur, determine whether the request was rejected **before the object was stored** or the Pod was created but could not be scheduled/started. Distinguishing the two admission phases properly keeps policies consistent without turning webhooks into a cluster-wide bottleneck.
