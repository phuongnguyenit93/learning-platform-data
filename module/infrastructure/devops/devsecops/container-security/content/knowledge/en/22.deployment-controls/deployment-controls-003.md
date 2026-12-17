# Admission Controllers and Their Position in the Resource Creation Flow

> **Chapter:** Deployment Controls  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Scope:** Kubernetes API server, authentication, authorization/RBAC, admission control, built-in admission controllers, Mutating/Validating Admission Webhooks, ValidatingAdmissionPolicy (CEL), Pod Security Admission, workload controllers, CI/CD, policy-as-code, and operational verification.  
> **Practice Principles:** Never alter active webhooks/cluster-wide policies in production; never grant `cluster-admin` to run a lab; never capture Secrets, ServiceAccount tokens, or credentials as evidence. All hostnames, certificates, image digests, and cluster names in examples are illustrative only.

Running `kubectl apply -f deployment.yaml` does not mean Kubernetes immediately starts containers. The command sends a request to the **Kubernetes API server**; the request must pass authentication, authorization, applicable admission/validation steps, and storage persistence before controllers, the scheduler, and kubelet proceed. Within that chain, an **admission controller** is the policy enforcement point **when the API receives resource changes**: it can set default values, inject metadata/configuration, warn, or reject a non-compliant request.

For container DevSecOps, knowing the exact position of admission controllers helps answer: "What prevents a privileged Pod from appearing?", "Why did the original YAML lack a sidecar while the live Pod has one?", "Why was a Deployment created while its child Pods were rejected?", "Which requests break when a webhook fails?", and "Can admission replace image scanning, RBAC, or runtime security?".

**Core Message:** Admission control operates in the **API server** request path, after applicable authentication/authorization steps and before the resource is persisted. It does **not** run inside containers, does not scan all images by itself, does not guarantee running workloads are safe, and does not replace node/runtime protections.

## Learning Objectives

After this lesson, learners can:

1. Diagram the position of admission in the flow from client/GitOps to Kubernetes API server, etcd, controllers, scheduler, and kubelet.
2. Distinguish **authentication** (who?), **authorization** (allowed to do what?), **admission** (does the proposed object meet policy?), and **runtime enforcement**.
3. Describe the roles of mutating admission, validating admission, schema/object validation, and resource persistence; recognize ordering guarantees and non-guarantees.
4. Give examples of built-in controllers such as `NamespaceLifecycle`, `LimitRanger`, `ResourceQuota`, and `PodSecurity`.
5. Understand `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, `AdmissionReview`, and request/response structures.
6. Design choices for `failurePolicy`, `timeoutSeconds`, `sideEffects`, `admissionReviewVersions`, TLS/CA, and availability according to risk level.
7. Analyze `rules`, `matchPolicy`, `namespaceSelector`, `objectSelector`, `matchConditions`, and how scoped policies avoid unintended cluster impact.
8. Understand `ValidatingAdmissionPolicy` using CEL for in-API-server validation, versus external webhooks and third-party policy engines.
9. Interpret `enforce`/`warn`/`audit` of Pod Security Admission, distinguishing it from Pod Security Standards and from image signature/RBAC policies.
10. Analyze `CREATE`, `UPDATE`, `DELETE`, `CONNECT` operations, subresources, dry-run, server-side apply, and requests that bypass admission.
11. Write/read sample manifests and test pass/fail cases via **static review** or non-destructive sandbox dry-runs.
12. Verify policy across IaC sources, rendered manifests, admitted resources, and runtime state without claiming compliance merely because a webhook exists.
13. Build runbooks for admission webhook outages, policy regressions, mismatch/mutation conflicts, privilege escalation incidents, and safe rollbacks.
14. Propose a DevSecOps pipeline combining image scanning, SBOM, signatures/provenance, admission, Pod/RBAC/NetworkPolicy, and runtime monitoring.

## 1. Big Picture: How Does Kubernetes Receive Requests?

### 1.1. Distinguishing Intent, Stored Resource, and Running Workload

Consider three points in time:

1. **Intent** — developer/GitOps holds a manifest declaring a Deployment/Pod.
2. **Accepted resource** — the API server has processed the request, admission/validation passed, and desired state is stored in Kubernetes storage.
3. **Execution** — controllers create/reconcile Pods; the scheduler picks a node; kubelet uses the container runtime to create containers and mount volumes; the app actually runs.

Reaching step (2) does not mean step (3) succeeds. A Pod can stall on image pulls, lack quota/node capacity, fail CSI mounts, fail liveness probes, or be blocked by runtime policy. Conversely, a Deployment object may be accepted while Pods created later by the ReplicaSet **are rejected by admission**.

### 1.2. Typical Flow Diagram

```mermaid
flowchart TD
  C["Developer / kubectl / CI / GitOps controller"]
  API["Kubernetes API server"]
  AUTHN["Authentication: who is calling?"]
  AUTHZ["Authorization: permitted to operate?"]
  MUT["Mutating admission: default/inject/modify per policy"]
  VAL["Validating admission: allow / deny / warn / audit"]
  SCHEMA["Object/schema validation and storage handling"]
  ETCD["Storage backend / etcd"]
  CTRL["Controllers: Deployment / ReplicaSet / StatefulSet"]
  SCHED["Scheduler: assign node to Pod"]
  NODE["Kubelet + runtime + CNI / CSI"]
  APP["Container workload executes"]
  C --> API --> AUTHN --> AUTHZ --> MUT --> VAL --> SCHEMA --> ETCD
  ETCD -->|"watch + reconcile, asynchronous"| CTRL
  CTRL -->|"create Pod via API (re-enters checks)"| API
  ETCD --> SCHED
  SCHED --> NODE --> APP
```

This diagram is a **learning model**: defaulting, conversion, admission, built-in checks, and object validation have execution details depending on the API/resource/version; do not assume every controller runs as a single linear function. What holds fundamentally: **mutating admission precedes validating admission**, and a write request is persisted only if mandatory checks succeed. Workload controllers react asynchronously via reconciliation.

### 1.3. Two Admission Loops When Creating a Deployment

```mermaid
sequenceDiagram
  participant User as kubectl / GitOps
  participant API as API server
  participant Adm as Admission
  participant Store as Kubernetes storage
  participant Ctrl as Deployment/ReplicaSet controllers
  User->>API: CREATE Deployment
  API->>Adm: Admission for Deployment
  Adm-->>API: Allow
  API->>Store: Store Deployment
  Store-->>Ctrl: Watch/reconcile
  Ctrl->>API: CREATE ReplicaSet and Pods
  API->>Adm: Admission for ReplicaSet, then Pod
  Adm-->>API: Allow / Deny Pod
  API->>Store: Store only accepted resources
```

A webhook matching only the `pods` resource **does not necessarily inspect the entire Pod template upon Deployment creation**. The Deployment can be stored, yet when the controller creates Pods, Pod admission rejects them and the Deployment surfaces rollout failures/events. Checking at the **CI/template level** fails faster; Pod-level admission remains essential to guard Pods created directly or by other controllers.

### 1.4. Authentication, Authorization, and Admission Answer Three Questions

| Stage | Question | Example | Does Not Solve |
|---|---|---|---|
| Authentication | Which client/SA is calling? | OIDC, TLS client cert, ServiceAccount bearer token | Whether the user may create Pods |
| Authorization | Does the identity hold verb/resource/namespace rights? | RBAC allows `create pods` in `team-a` | Whether the requested Pod sets `privileged: true` |
| Admission | Does this **write/modify/connect** request satisfy policy? | Reject hostPID Pod, mutate labels, validate resource limits | Whether the running container has an RCE |
| Object validation/storage | Is the object schema-valid and storable? | Correct field types, required fields, resourceVersion conflicts | Guaranteeing the image has no CVEs |
| Runtime | How do the process and node execute? | seccomp, Linux capabilities, cgroups, CNI, CSI, LSM | Auto-fixing already-stored YAML |

If RBAC returns `Forbidden` before admission, webhooks cannot be used to "grant extra permissions". Admission **cannot allow** a request already denied by authorization.

### 1.5. HTTP Success Does Not Mean Healthy Pods

Illustrative example:

```text
POST /apis/apps/v1/namespaces/team-a/deployments
  Authentication = OK
  Authorization = ALLOW
  Deployment admission = ALLOW
  Storage = SUCCESS
  => Client receives success on creating the Deployment.

Afterward:
  ReplicaSet creates Pod with privileged=true
  Pod admission = DENY
  => Deployment object exists, yet 0 Pods reach desired replicas.
```

Reviews must inspect Events, Deployment conditions, ReplicaSet messages, and Pod admissions—not solely the exit code of `kubectl apply`.

## 2. What Is an Admission Controller and Where Does It Apply?

### 2.1. Working Definition

Admission controllers are components that process requests to the Kubernetes API server **after authentication/authorization**, before resource changes are persisted. They can:

- **Mutate**: attach defaults, labels/annotations, or modify/add fields within API and policy bounds.
- **Validate**: accept or reject objects according to policy.
- **Warn/Audit**: emit non-blocking signals in supported mechanisms.
- **Constrain the environment**: quotas, namespace lifecycle, security standards, resource policies.

They are neither post-deploy YAML scanning CronJobs nor node-level syscall monitoring agents.

### 2.2. Which API Operations Does Admission Handle?

Admission generally applies to API requests that alter state or open connections to certain subresources:

- `CREATE` — creating a resource.
- `UPDATE` — modifying/patching/applying an existing resource.
- `DELETE` — deleting a resource per supported admission rules.
- `CONNECT` — certain requests to connect subresources, such as exec/attach/port-forward under matching rules.

**Read requests such as `GET`, `LIST`, and `WATCH` are normally not processed by admission.** That is why admission is not a response-filtering layer for readers; use RBAC/authorization and other controls to restrict reading Secrets or cluster metadata.

### 2.3. Is Admission a Loop-Based Controller?

Not in the sense of a Deployment controller. Admission processes **a single request inline within the API server path**, returning allow/deny/mutation before the write succeeds. Controller reconciliation works asynchronously, watching stored state and issuing new create/update requests.

This distinction explains why:

- An admission webhook outage can block **CREATE/UPDATE** immediately, depending on `failurePolicy`.
- A controller outage leaves resources stored while actual cluster state stops reconciling.
- Runtime alerts detect anomalous behavior **after a container starts**, whereas admission does not monitor individual syscalls.

### 2.4. A Policy Can Be Enforced at Multiple Layers

Example requirement "no privileged Pods":

1. **Source/CI** — linter detects `privileged` in manifests/controller Pod templates.
2. **Admission** — blocks the final mutated Pod if it fails policy.
3. **Runtime/host** — Pod Security, Linux capabilities, seccomp/LSM, and node hardening remain necessary.
4. **Monitoring** — detects exempted namespaces, privileged processes, and drift.

Each layer serves a distinct purpose; you do not pick just one.

### 2.5. Admission Is Not Retroactive on Existing Resources

When a new policy begins enforcing, already-stored resources are **not automatically deleted or edited** simply because they violate it. Subsequent updates/rollouts may re-evaluate objects per rule. Handling existing debt requires inventory/auditing and owned remediation rather than treating admission as a legacy data migrator.

### 2.6. Warning About Paths Bypassing API Admission

Not everything running on a node originates from the API server:

- **Static Pods** read by kubelet from node manifests can run **without passing through admission upon local creation**, even though a mirror Pod appears on the API.
- Direct changes to the host/container runtime or storage/backend outside the Kubernetes API are invisible to Pod admission webhooks.
- Admission does not inspect syscalls, network packets, or files created after container startup.
- A principal permitted to edit cluster admission configuration can alter or remove guardrails if RBAC/operations are uncontrolled.

Do not use admission to replace host hardening, separation of duties, auditing, or detection.

## 3. Classification: Mutating, Validating, Built-in, and Dynamic

### 3.1. Mutating Admission

**Mutating** admission can modify request contents, for example:

- Adding `team` or `cost-center` labels.
- Injecting telemetry/mesh sidecars when a namespace opts in.
- Setting controlled security defaults.
- Adding `imagePullSecrets` or architectural identity injection settings.

Mutation risks:

- Post-admission Pod spec differs from source YAML.
- A webhook might inject unwanted containers, volumes, projected tokens, or privileges.
- Two webhooks modifying the same field can create conflicts/non-determinism.
- Silent default changes can break apps or create unintended privilege paths.

Mutations should be **minimal, idempotent, owned, tested on the post-mutation object, and logged/audited**.

### 3.2. Validating Admission

**Validating** admission can:

- Allow requests when conditions pass.
- Reject with actionable messages on violations.
- In supported mechanisms, warn/audit during policy rollouts.

Examples:

- Reject Pods with `hostNetwork: true` in restricted namespaces.
- Reject privileged containers or `allowPrivilegeEscalation: true` in specific workload tiers.
- Require ownership labels and resource limits.
- Enforce images from approved registries or real signature verification via integrated controllers—not mere string matching.

Validation typically runs **after mutations**, enabling it to inspect sidecars/defaults added earlier, though source checks remain essential for end-to-end assurance.

### 3.3. Built-In Admission Controllers

The Kubernetes API server ships with many built-in admission controllers, depending on distribution/version and enable/disable flags. Examples:

| Built-In | Typical Role | Control Type |
|---|---|---|
| `NamespaceLifecycle` | Prevents invalid operations while a namespace is terminating; checks namespace existence | Validation/lifecycle |
| `LimitRanger` | Applies defaults and checks resource requests/limits constraints where `LimitRange` exists | Mutation + validation |
| `ResourceQuota` | Enforces resource consumption quotas per namespace | Validation/quota |
| `ServiceAccount` | Attaches default ServiceAccount and handles token/volume admission semantics | Mutation + validation |
| `PodSecurity` | Evaluates Pods against Pod Security Standards in enforce/warn/audit modes | Validation/warnings/audit |
| `MutatingAdmissionWebhook` | Invokes registered dynamic mutating webhooks | Mutation |
| `ValidatingAdmissionWebhook` | Invokes registered dynamic validating webhooks | Validation |
| `ValidatingAdmissionPolicy` | Executes CEL policies inside the API server if supported/enabled | Validation/warnings/audit |

Controller names and settings can evolve across Kubernetes releases. Never assume a cluster enables/disables a controller solely because documentation mentions it; read actual API server/distribution config and verify with authorized commands/evidence.

### 3.4. Dynamic Admission Webhooks

Instead of running logic inside the API server, a webhook is an **HTTPS endpoint** of a service—often running inside the cluster—that the API server calls via `AdmissionReview`. Webhooks are registered via:

- `MutatingWebhookConfiguration` for mutation.
- `ValidatingWebhookConfiguration` for validation.

The API server decides whether to invoke a webhook based on operations, resources, namespace/object selectors, scope, match conditions, and settings; it sends the object/review metadata so the webhook returns allow/deny or a JSONPatch (for mutating).

Webhooks may be provided by platform teams or tools like policy engines, service mesh injectors, or secret integrations. **Webhook endpoints are high-security components** because they can control deployment across many workloads.

### 3.5. ValidatingAdmissionPolicy Using CEL

`ValidatingAdmissionPolicy` is a native API for defining validation expressions in **Common Expression Language (CEL)**, evaluated directly inside the API server rather than calling an external HTTPS webhook. It pairs with `ValidatingAdmissionPolicyBinding` to target scopes and specify `Deny`, `Warn`, or `Audit` actions in supported versions.

It suits validation rules **expressible from the request object, parameters, and authorizer context**; it is not a direct drop-in replacement for logic needing external system queries such as registry signature verification, image scanning databases, or separate approval systems.

### 3.6. Mechanism Comparison Table

| Mechanism | Where It Runs | Mutates Object? | Rejects? | Best Fit |
|---|---|---|---|---|
| Built-in mutating admission | API server | Yes | Per controller logic | Defaults, SA handling, LimitRange |
| Mutating webhook | HTTPS service outside API server | Yes via patch | Yes | Dynamic injection/normalization |
| Built-in validating admission | API server | No in validation phase | Yes | Quotas, Pod Security |
| Validating webhook | HTTPS service outside API server | No | Yes | Policies needing external logic/integration |
| ValidatingAdmissionPolicy/CEL | API server | No | Yes/Warn/Audit | Concise object conditions, fewer webhook dependencies |
| CI static scanner | Pipeline pre-apply | No direct admission effect | Blocks pipeline, not API | Fail fast, check rendered Pod templates |
| Controller/runtime agent | After resource stored/running | Can reconcile separately | Not an admission decision for same request | Drift, detection, remediation |

Do not call an OPA/Gatekeeper/Kyverno deployment "built-in API server admission" simply because it registers webhooks; those are extension solutions leveraging Kubernetes admission hooks per their product architecture/version.

## 4. Processing Order: Defaulting, Mutation, Validation, and Persistence

### 4.1. Six-Step Debugging Model

| Step | What Happens Conceptually | On Failure |
|---|---|---|
| 1. Receive request | API server receives HTTP request for resource/verb/subresource | Network/TLS/path/API discovery error |
| 2. Authentication | Verifies user, ServiceAccount, or client identity | Typically `401 Unauthorized` or corresponding auth error |
| 3. Authorization | Checks identity rights via RBAC/authorizer | `403 Forbidden`; admission cannot grant permissions |
| 4. Mutation/defaulting | API machinery/built-in mutators/dynamic webhooks modify applicable objects | Request rejected, mutation/patch error, webhook unavailable |
| 5. Validation | Validating controllers/webhooks/CEL and API/resource validations | `Forbidden`/`Invalid`/violation messages; request not persisted |
| 6. Persist/return | API server checks storage constraints/versions/conflicts, persists; client gets result | `409 Conflict`, storage/quota/consistency errors; workload still not guaranteed to run |

Exact ordering between internal defaulting, conversion, schema/type validation, and admission plugins depends on Kubernetes API machinery and the resource. Avoid claiming all defaulting occurs only after authorization or all validation lives in one physical box. For security reasoning, the key guarantee is: **the mutating phase runs before the validating admission phase**, and a request rejected by mandatory validation is never persisted.

### 4.2. Do Not Rely on Absolute Ordering Across Multiple Webhooks

A cluster may have multiple mutating webhooks:

```text
Input Pod from CI:
  containers: [app]
  annotations: {}

Mutation A: add labels
Mutation B: add sidecar with volume
Mutation C: set securityContext defaults

Validation:
  PodSecurity / CEL / webhooks inspect resulting Pod
```

Do not design webhook B assuming it always runs "second" based on YAML names or ordering. Dynamic mutation, ordering/reinvocation, and registration are unsuitable as strict ordering contracts. Each webhook should be idempotent, touch only fields it owns, and **inspect object state** rather than assuming its sequence position.

### 4.3. Reinvocation of Mutating Webhooks

`MutatingWebhookConfiguration` provides `reinvocationPolicy` (`Never` or `IfNeeded`) per webhook. `IfNeeded` lets the API server invoke a webhook again in certain cases when other admission mutations alter the object. Never:

- Assume the callback always runs exactly once.
- Assume the callback will re-run whenever any arbitrary field changes.
- Perform external side effects like charging billing or issuing credentials per invocation.
- Emit non-idempotent JSONPatches, such as appending another sidecar on every reinvocation.
- Rely on invocation ordering to validate the final Pod.

When a final property must be guaranteed, use **validating admission** on the post-mutation object instead of trusting that a mutating webhook ran last.

### 4.4. "Admission Allowed" Does Not Mean "Kubelet Accepted"

A persisted Pod can still hit:

- Scheduler unable to find a fitting node.
- Registry auth/image pull failures.
- Container runtime or kubelet enforcing seccomp/capability constraints differing from spec.
- CSI failing to attach/mount volumes.
- CNI failing to provision networking.
- Resource limits/OOMKilled or app startup failures.
- Node policies, LSM, kernel capabilities, or device permissions blocking execution.

Admission stops **risky configurations before persistence**; it does not replace desired-vs-actual runtime verification.

### 4.5. Admission Only Checks Matched Requests

If a webhook matches only `CREATE pods`:

- It does not automatically check `UPDATE pods`.
- It does not check `CREATE deployments` or Deployment Pod templates.
- It may miss `pods/ephemeralcontainers` if rules omit that subresource.
- It does not re-read old resources and re-evaluate them when policy changes.

Security rules must enumerate the exact **resource kinds, API groups/versions, operations, subresources, and namespace scope**. Listing `pods` alone does not guarantee every Pod-affecting API path is inspected.

## 5. Built-In Admission Controls in Secure Deployments

### 5.1. `ServiceAccount` and Default Tokens

When a Pod omits `serviceAccountName`, standard admission configuration may assign the `default` ServiceAccount in that namespace and attach a projected token volume if auto-mount is enabled. Consequently, the stored Pod differs from the source manifest:

```text
Source:
  spec:
    containers: [...]

Admitted Pod (illustrative):
  spec:
    serviceAccountName: default
    volumes:
      - name: kube-api-access-<suffix>
        projected: ...
```

To reduce exposure, workloads not calling the Kubernetes API should set `automountServiceAccountToken: false` on the Pod template/ServiceAccount and verify actual post-admission volumes. Do **not** assume this field blocks a mutating webhook from manually injecting a projected token.

### 5.2. `LimitRanger`: Defaulting and Constraining Requests/Limits

Namespaces with a `LimitRange` can apply defaults or bounds to resource requests/limits. For example, a container missing `resources.requests` may receive namespace defaults (when the plugin/config is active).

```yaml
# ANALYSIS ONLY. Target lab namespace must already have LimitRange enabled.
apiVersion: v1
kind: LimitRange
metadata:
  name: lab-container-limits
  namespace: admission-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 50m
        memory: 64Mi
      default:
        cpu: 200m
        memory: 128Mi
```

**Boundary:** Do not claim these values apply automatically in every cluster. Without a `LimitRange` or enabled plugin, behavior differs. `LimitRange` is neither an image policy nor runtime antivirus.

### 5.3. `ResourceQuota`: Controlling Aggregate Namespace Resources

`ResourceQuota` rejects additional resources if the namespace exceeds quota. This is an **availability and resource** admission control, not a check for image signatures or seccomp.

```yaml
# REVIEW SAMPLE, DO NOT APPLY TO SHARED NAMESPACES.
apiVersion: v1
kind: ResourceQuota
metadata:
  name: quota-lab
  namespace: admission-lab
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
```

If a Pod is rejected by quota, **do not** grant `cluster-admin` or disable validating webhooks to fix it. Inspect quota usage, requests/limits, owner, and capacity plan.

### 5.4. `NamespaceLifecycle`

While a namespace is terminating, creating new resources inside it is blocked to preserve lifecycle consistency. Do not mistake that error for a broken webhook, and never alter finalizers/namespace state in production without owner authorization.

### 5.5. `PodSecurity` and Pod Policies

Pod Security Admission (PSA) enforces **Pod Security Standards (PSS)** (`privileged`, `baseline`, `restricted`) via namespace modes. It focuses on Pod privileges and does not itself:

- Verify image signatures.
- Scan images for CVEs.
- Control all Kubernetes RBAC grants.
- Forbid all ServiceAccount token mounts.
- Prove PVCs are encrypted or have proper ACLs.

Dedicated admission controls for image signatures, registry allowlists, secrets, and volume access can complement it, but require independent deployment, verification, and failure planning.

### 5.6. Controllers Can Interact

A Pod lacking `requests/limits` may receive defaults from `LimitRanger`, then face `ResourceQuota` usage checks; PSA validates security posture; a validating webhook may reject an unapproved registry image. **Never** conclude passing one control means the entire pipeline passed. On failure, read response messages/audit logs to pinpoint the deciding control rather than disabling plugins in production.

## 6. Webhook Registration: Objects and Configuration Fields

### 6.1. When Is a Webhook Needed?

Webhooks fit when policy requires **custom service logic**:

- Mutating workloads to inject sidecars or metadata.
- Validating resources with logic beyond what CEL/built-in PodSecurity can express.
- Querying a trust database or external decision service by design (weighing latency/availability).
- Integrating policy engines like Kyverno/Gatekeeper per architecture.

Do not build a new HTTPS webhook just to check `hostNetwork == false` when `ValidatingAdmissionPolicy`/CEL or Pod Security Admission already suffices. Every webhook adds a dependency to the **critical path of API writes**.

### 6.2. Mutating/Validating Webhook Configurations Are Cluster-Scoped

`MutatingWebhookConfiguration` and `ValidatingWebhookConfiguration` are **cluster-scoped** Kubernetes resources. They register webhook endpoints and match rules; they do not contain server-side logic themselves.

Because they are cluster-scoped:

- Creating/editing a webhook can impact multiple namespaces, including control-plane add-ons.
- RBAC for creating/modifying webhook configs must be restricted to platform/security operators.
- Require code review, change approval, staged rollouts, latency monitoring, and rollback plans.
- Never run a lab by executing `kubectl apply` on a webhook config in a shared/production cluster.

### 6.3. Illustrative `ValidatingWebhookConfiguration`

```yaml
# ILLUSTRATIVE SAMPLE — DO NOT DEPLOY.
# caBundle is a PLACEHOLDER and the Service does not exist; webhooks are cluster-scoped.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: validate-pods-lab.example.invalid
webhooks:
  - name: pods.validate.example.invalid
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    matchPolicy: Equivalent
    timeoutSeconds: 3
    namespaceSelector:
      matchLabels:
        admission-lab: "enabled"
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    clientConfig:
      service:
        name: validating-webhook
        namespace: admission-platform
        path: /validate
        port: 443
      caBundle: "PLACEHOLDER_BASE64_CA"
```

Notes:

1. The webhook server must actually serve HTTPS verifiable with a valid CA bundle.
2. `admissionReviewVersions` must be compatible with Kubernetes/webhook versions.
3. `sideEffects: None` is a commitment that the webhook **produces no side effects**, not merely a way to bypass dry-run restrictions.
4. `failurePolicy: Fail` fails closed if matching webhook calls error/timeout; an outage can block requests.
5. `namespaceSelector` relies on namespace labels and scope review; users allowed to edit labels can change policy scope unless restricted.
6. `rules` match only core API group `""`, version `v1`, resource `pods`, CREATE/UPDATE, namespaced scope; other requests are unprotected by this sample.
7. **Do not apply:** Endpoint/CA do not exist, match rules could affect shared clusters, and no recovery setup exists.

### 6.4. Illustrative `MutatingWebhookConfiguration`

```yaml
# ILLUSTRATIVE, do not deploy; mutators must be idempotent.
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingWebhookConfiguration
metadata:
  name: mutate-lab-labels.example.invalid
webhooks:
  - name: labels.mutate.example.invalid
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    matchPolicy: Equivalent
    timeoutSeconds: 2
    reinvocationPolicy: IfNeeded
    namespaceSelector:
      matchLabels:
        admission-lab: "enabled"
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: Namespaced
    clientConfig:
      service:
        name: mutating-webhook
        namespace: admission-platform
        path: /mutate
        port: 443
      caBundle: "PLACEHOLDER_BASE64_CA"
```

When a mutation adds a label, the webhook can return a JSONPatch. Never use unchecked appends/replaces that duplicate entries or overwrite valid values on reinvocation. `IfNeeded` permits reinvocation in certain cases, yet **does not guarantee an infinite convergence loop**.

### 6.5. Fields to Understand

| Field | Meaning | Common Misconfigurations |
|---|---|---|
| `name` | FQDN-style unique webhook name in config | Duplicate names or missing ownership |
| `clientConfig.service` | Service/namespace/path/port called by API server | Service lacks endpoints, wrong TLS SAN |
| `clientConfig.caBundle` | CA trust for HTTPS webhook | Expired CA/wrong cert chain or placeholder |
| `admissionReviewVersions` | Supported versions | No version negotiated with API server |
| `rules` | Operations/groups/versions/resources/scope | Overly broad match or missing critical subresources |
| `namespaceSelector` | Filter by namespace labels | Labels editable by tenants to bypass |
| `objectSelector` | Filter by resource/object labels | User-chosen object label skips checks |
| `matchPolicy` | `Exact` or `Equivalent` for API resources | Overlooking version/subresource equivalence |
| `timeoutSeconds` | Call timeout limit | Too long stalls bulk writes |
| `failurePolicy` | `Fail` or `Ignore` when webhook call fails | Fail-open on critical policies or fail-closed without HA |
| `sideEffects` | Interaction with dry-run | Declaring `None` while mutating external state |
| `reinvocationPolicy` | For mutating webhooks, allows re-calling | Non-idempotent patches |
| `matchConditions` | Extra CEL filter conditions where supported | Buggy expressions or skipping operations needing enforcement |

### 6.6. Webhooks Run Within Their Own Trust Boundary

A webhook server receives resource contents and request details in `AdmissionReview`. It can observe sensitive metadata; depending on resource types, **objects may contain Kubernetes `Secret.data` or sensitive env configs** if rules match broadly. Therefore:

- Match only needed kinds/operations.
- Harden the server, image, ServiceAccount/RBAC, and TLS channel.
- Never log full `AdmissionReview` payloads or raw Secret values.
- Apply network policies/host hardening and restrict who can modify deployments/certs.
- Maintain audits, latency metrics, SLOs, and upgrade plans.

Never register a webhook to "match all CREATE/UPDATE on all resources" simply for deployment convenience.

## 7. `AdmissionReview`: Protocol Between API Server and Webhook

### 7.1. Request/Response Matched by UID

The API server calls an HTTPS webhook with an `AdmissionReview` object. The server must respond with `response.uid` matching `request.uid`, and `allowed` indicating acceptance.

```mermaid
sequenceDiagram
  participant Client as kubectl / controller
  participant API as API server
  participant Hook as HTTPS validating webhook
  Client->>API: CREATE Pod (UserInfo + requested object)
  API->>API: Authenticate, authorize, mutate
  API->>Hook: AdmissionReview(request.uid, operation, object)
  Hook->>Hook: Policy evaluation
  Hook-->>API: AdmissionReview(response.uid, allowed, status)
  API-->>Client: Allowed & stored, or Denied
```

A webhook must not write the Pod to etcd itself; it only returns a decision for the **in-flight request**. If a webhook needs to alter out-of-scope resources, that triggers separate API requests with their own authn/authz/admission and must be designed carefully.

### 7.2. Simulated `AdmissionReview` Request

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "lab-request-123",
    "kind": {"group": "", "version": "v1", "kind": "Pod"},
    "resource": {"group": "", "version": "v1", "resource": "pods"},
    "requestKind": {"group": "", "version": "v1", "kind": "Pod"},
    "requestResource": {"group": "", "version": "v1", "resource": "pods"},
    "name": "demo-web",
    "namespace": "admission-lab",
    "operation": "CREATE",
    "userInfo": {"username": "system:serviceaccount:admission-lab:deployer"},
    "object": {
      "apiVersion": "v1",
      "kind": "Pod",
      "metadata": {"name": "demo-web", "namespace": "admission-lab"},
      "spec": {
        "containers": [{"name": "app", "image": "registry.example.invalid/team/app:demo"}],
        "hostNetwork": true
      }
    },
    "oldObject": null,
    "dryRun": false
  }
}
```

This is a **simplified illustrative JSON**, not a literal API server request or complete API test fixture. Real requests may contain `options`, `subResource`, `requestSubResource`, `userInfo.groups/extra`, metadata/defaults, and additional fields; `requestKind`/`requestResource` relate to version conversion and do not always carry identical meaning across scenarios. Do not submit this sample JSON directly to an API.

### 7.3. Validating Webhook Rejection Response

```json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "lab-request-123",
    "allowed": false,
    "status": {
      "code": 403,
      "message": "Policy deny-host-network: hostNetwork=true is not allowed in admission-lab"
    }
  }
}
```

Webhooks should return actionable messages: policy ID, object field, reason, and remediation guidance. **Never include tokens, Secret values, full Pod environments, or private registry credentials in error messages.**

If `response.uid` differs from the request UID, the API server rejects the mismatched transaction; malformed responses or unsupported versions are treated as call errors subject to `failurePolicy`.

### 7.4. Mutating Webhook Returning JSONPatch

Mutating webhooks can return a Base64-encoded `JSONPatch` in the `AdmissionReview` response with `patchType: JSONPatch`. Example **patch before encoding**:

```json
[
  {
    "op": "add",
    "path": "/metadata/labels/owner",
    "value": "team-platform"
  }
]
```

To avoid overwrites/conflicts, mutators must:

- Check whether `metadata.labels` exists before adding a label.
- Check whether `owner` already has a user-supplied value and follow policy on how to handle it.
- Be idempotent: repeated calls must not duplicate sidecars/volumes/annotations.
- Avoid altering image digests or ServiceAccounts unless explicitly permitted by policy.
- Return properly formatted HTTP/TLS/`AdmissionReview` responses within timeout.

**Difference:** Validating webhooks do not use JSONPatch to edit objects; they only return allow/deny/status/warnings/audit annotations per supported capabilities.

### 7.5. Data Inside `AdmissionReview` to Protect

Fields such as `object` and `oldObject` can carry sensitive resource metadata or payloads. If a webhook matches `secrets`:

- `Secret.data` holds secret payloads in Base64 encoding; **that is not encryption**.
- Logging full `AdmissionReview` objects leaks credentials into log collectors.
- The webhook server and its operators enter the secret-handling trust boundary.

Protections:

1. Match only required resources (do not match `secrets` if policy only governs Pods).
2. Log `request.uid`, operation, GVR, namespace, policy ID, result, and latency—never log the full object.
3. Enforce TLS and accurate CA/server identity configuration.
4. Restrict log access and retention; never log Authorization headers.
5. Audit changes to webhook configurations and deployments.

### 7.6. Keep Webhook Decisions Bounded to the Request

A webhook may need external context such as namespace labels, approved registry rules, or policy parameters. If the webhook queries the API server/registry/external databases inline:

- Network latency adds directly to admission latency.
- Network/DNS/RBAC outages impact API availability.
- External data can race against in-flight requests.
- Dependency cycles can occur if a webhook call must create resources it validates itself.

Prefer **deterministic, bounded-latency, highly available** designs avoiding side effects and unnecessary external API dependencies. If caching is used, define TTL/consistency/security tradeoffs; stale caches can make decisions using outdated policy.

## 8. `ValidatingAdmissionPolicy` (CEL): Concise In-API-Server Validation

### 8.1. When to Use CEL?

Rules such as:

- Pods must not enable `hostNetwork`.
- All containers must declare specific labels/requests.
- Resources require owner annotations matching a controlled format.
- Object fields must not exceed a specified value/behavior.

...can be expressed in CEL and enforced via `ValidatingAdmissionPolicy` without operating a separate webhook server. This feature is GA in modern Kubernetes releases (since v1.30), though cluster version/distribution/feature gates must still be verified.

### 8.2. Minimal Policy for Learning

```yaml
# REVIEW ONLY; ValidatingAdmissionPolicy is cluster-scoped.
# Do not run kubectl apply on production/shared clusters.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-deny-host-network
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
        scope: Namespaced
  validations:
    - expression: "!object.spec.hostNetwork"
      message: "Pod must use hostNetwork=false in the selected lab namespace"
      reason: Forbidden
```

**Interpretation:** Matched Pod requests check `spec.hostNetwork`; if true, validation fails. When bound with action `Deny`, it rejects accordingly.

**Important:** `ValidatingAdmissionPolicy` is only the **policy definition**. A matching `ValidatingAdmissionPolicyBinding` is required to enforce it. Adding the policy object without a binding does not turn enforcement on.

### 8.3. Binding Scoped to Lab-Labeled Namespaces

```yaml
# DO NOT APPLY: Bindings are also cluster-scoped.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-deny-host-network-binding
spec:
  policyName: lab-deny-host-network
  validationActions: ["Deny"]
  matchResources:
    namespaceSelector:
      matchLabels:
        admission-lab: "enabled"
```

Binding scope carries security implications:

- Only namespaces with the selected label fall under this binding per selector semantics.
- Any namespace lacking the label is **unprotected by this binding**; never equate "policy exists" with cluster-wide coverage.
- Users authorized to edit namespace labels can alter policy scope if unguarded.
- The cluster must support v1 APIs and policy bindings; older versions differ in schema/feature behavior.

In this lesson's labs, **do not create/label real namespaces and do not apply cluster-scoped policies**. Use them strictly for analysis and change-review discussion.

### 8.4. `Deny`, `Warn`, and `Audit`

| Validation Action | Characteristic | When to Use |
|---|---|---|
| `Deny` | Rejects failing requests when matched and evaluable per failure policy | Enforcement after coverage/tests/rollback are ready |
| `Warn` | Returns client warnings without blocking solely via this action | Migration/user feedback phases |
| `Audit` | Marks audit events for the audit pipeline without blocking via this action | Assessing policy impact across the cluster |

These actions belong to `ValidatingAdmissionPolicyBinding`. Do not conflate them completely with similarly named Pod Security Admission namespace labels or webhook `warnings`. `failurePolicy` governs evaluation/call errors rather than an intentional denial when the expression returns false.

### 8.5. CEL Has Boundaries

Policy CEL is a sandboxed expression language operating on Kubernetes-supplied fields/functions. It does not:

- Send HTTP requests to registry scanning services.
- Fetch image manifests/SBOMs or verify Cosign signatures from registries.
- Read files inside PVCs.
- Perform mutations or inject sidecars.
- Guarantee runtime Pod scheduling.

When policies depend on **external evidence** (image provenance, registry signatures/attestations, approvals), use an appropriate admission integration/provider and design caching/latency/failure handling. Even with external validators, image policy still needs pre-admission supply-chain verification.

### 8.6. A Correct Field Rule Can Still Miss Scope

For example, a policy matches `pods CREATE` yet omits `UPDATE` and `pods/ephemeralcontainers`. Certain post-creation changes can use other APIs/subresources depending on field mutability and Kubernetes constraints. Review:

- Resource GVR and verbs/operations.
- Subresources (if required by the threat model).
- User identities/tenant labels and exceptions.
- API versions/conversions/match semantics.
- Which namespaces are bound.
- Whether warnings/audits are collected.

Never claim a single CEL rule blocks all paths to privileged execution.

### 8.7. Native CEL vs. Policy Engine

| Criterion | Native VAP/CEL | External Webhook / Policy Engine |
|---|---|---|
| Logic | CEL expressions, parameters, authorizer context inside API server | Go/Java/CEL/Rego/engine logic and external integrations |
| Network dependency | No external HTTPS callback per CEL rule | API server calls webhook service |
| Mutation | No | Mutating webhooks can mutate |
| External registry/signature lookup | Not directly | Possible when implemented properly |
| Availability concern | Policy evaluation/schema/version in API server | Additional service endpoints/TLS/network/timeouts |
| Rollout | Policy + Binding, actions | WebhookConfiguration, server rollout, admission availability |

Do not conclude VAP is always "safer": a buggy expression or overly broad binding can still block deployments; test with audit/warn first, review scope, and keep a break-glass plan.

## 9. Pod Security Admission (PSA) and Pod Security Standards

### 9.1. PSA Is a Built-In Admission Controller

Kubernetes Pod Security Admission evaluates Pods against profiles from **Pod Security Standards**:

- **Privileged:** Least restrictive, intended for governed high-privilege system components.
- **Baseline:** Prevents known obvious privilege escalation paths while keeping broad compatibility.
- **Restricted:** Stricter rules on host namespaces, privileged mode, capabilities, seccomp, and container user/`securityContext` by version.

Exact checks evolve across PSS versions; pin versions via namespace labels rather than always tracking `latest` in production rollouts.

### 9.2. Three Modes: enforce/warn/audit

```yaml
# ILLUSTRATIVE LABELS — do not apply to production namespaces.
apiVersion: v1
kind: Namespace
metadata:
  name: admission-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
```

| Mode | Conceptual Effect | Use in Rollout |
|---|---|---|
| `enforce` | Blocks Pod creations/updates evaluated as violating per admission semantics | After sufficient migration and testing |
| `warn` | Sends warnings to clients on violating requests | Early feedback; does not replace backend logs |
| `audit` | Adds violation audit annotations within audit setup scope | Measuring coverage before enforcing |

**Do not put these labels on system or shared production namespaces for testing.** Changing namespace labels affects newly created/recreated Pods, Jobs/CronJobs, and controllers, risking outages without proper exceptions/rollback.

### 9.3. Enforce Does Not Retroactively Fix Old Pods

Switching a namespace label to `enforce: restricted` does not automatically terminate existing Pods. When workload controllers create new Pods, updates/replacements can be blocked if templates remain non-compliant. This creates a rollout situation:

```text
Old ReplicaSet Pods: still running.
New Deployment image rollout: controller creates new Pods.
PSA restricted: denies new Pods due to missing securityContext.
Deployment: never reaches desired replicas; rollout stalls.
```

Inventory templates and review `warn`/`audit` beforehand rather than assuming "enforce is enough" to clean up legacy security debt.

### 9.4. Pod Security Admission Does Not Replace Organization-Wide Policy

PSA/PSS does not guarantee:

- Only signed images without critical CVEs run.
- ServiceAccount RBAC is not overly broad.
- Default-deny NetworkPolicies exist.
- Secrets are encrypted in etcd/KMS or workloads avoid auto-mounting tokens.
- PVCs reside on encrypted storage with proper `fsGroup`/ACLs and tenant isolation.
- Registries enforce digest allowlists or provenance.

PSA should serve as the **baseline Pod privilege control**, complemented by image/signature policy, RBAC, NetworkPolicy, storage controls, supply-chain gates, and runtime monitoring.

### 9.5. PSA and Webhooks Can Overlap

A namespace with `enforce: restricted` alongside a validating webhook banning `hostNetwork: true` overlaps. Overlapping is not inherently wrong, but requires:

- Knowing which policy owner is authoritative.
- Returning clear error messages so developers fix the right field.
- Testing workload controllers/sidecar injections.
- Avoiding contradictory requirements (e.g., mutator adds a privileged container that validator/PSA always rejects).
- Keeping narrow, time-bound, approved deployment exceptions.

### 9.6. Simple Pod Manifest for PSA Review

```yaml
# Do not deploy verbatim: image digest placeholder, test template only.
apiVersion: v1
kind: Pod
metadata:
  name: restricted-demo
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
```

The manifest shows least-privilege **intent**. Do not claim it universally passes every PSS `restricted` version/distribution or runs immediately; capabilities, volumes, init/sidecar containers, image UID/entrypoint, runtime support, and application writes must be tested on the target cluster.

## 10. Match Scope: Selecting the Right Requests to Avoid Gaps or False Denials

### 10.1. Rule Matching Starts with GVR and Operation

Webhook rules use:

- `apiGroups` — `""` is the core API group (Pods, Services, ConfigMaps, etc.), `"apps"` covers Deployments/StatefulSets, etc.
- `apiVersions` — registered/matched versions such as `"v1"`.
- `resources` — e.g., `"pods"`, `"deployments"`, or subresource paths like `"pods/ephemeralcontainers"`.
- `operations` — `CREATE`, `UPDATE`, `DELETE`, `CONNECT`, or wildcards per schema.
- `scope` — `Namespaced`, `Cluster`, or `*` where appropriate.

Read carefully: `Pod` belongs to core API group `""`; `Deployment` belongs to `apps/v1`. A policy targeting Deployment Pod templates is not equivalent to one inspecting individual Pods.

### 10.2. Match Matrix Example

| Rule | CREATE Pod | UPDATE Pod | CREATE Deployment | UPDATE Pod Subresource |
|---|---|---|---|---|
| Core `pods` + `CREATE` | Yes | No | No | Not by default |
| Core `pods` + `CREATE/UPDATE` | Yes | Yes | No | Not by default |
| `apps` `deployments` + `CREATE/UPDATE` | No | No | Yes | No |
| Core `pods/ephemeralcontainers` + `UPDATE` | No | No | No | Yes if matching API path |

Subresource matching must be tested against actual API paths used by the cluster. For instance, `pods/exec` is a connect subresource; matching `CONNECT` differs from `CREATE Pod` and requires dedicated review if needed by the threat model. Never rely solely on a `CREATE pods` policy to claim all container interaction paths are controlled.

### 10.3. `matchPolicy: Exact` vs. `Equivalent`

`Exact` matches only the exact registered API version/resource; `Equivalent` matches equivalent API resource versions and the API server converts objects to the matched version before calling the webhook per semantics.

**It does not mean**:

- Matching Deployments automatically when the rule only specifies `pods`.
- Matching all subresources automatically.
- Matching custom resources lacking equivalent versions.
- Guaranteeing version conversion cannot fail.

When upgrading cluster API versions/CRDs, test equivalence and verify webhook code handles converted GVK/GVR properly.

### 10.4. `namespaceSelector`: Scoping by Namespace Labels

Example:

```yaml
namespaceSelector:
  matchLabels:
    platform.example.invalid/policy-level: restricted
```

If a namespace lacks the label, or an actor with `update namespaces` removes it, the webhook will not be invoked for requests there. Therefore:

- Allow only platform operators to modify policy scope labels.
- Audit/alert on namespace label changes.
- Apply labels during namespace provisioning before workloads are created.
- Define a baseline for new/unclassified namespaces.
- Verify post-admission policy behavior on properly labeled namespaces.

Rules/selector semantics for the `Namespace` resource itself have special edge cases; never assume selectors alone protect namespace policy scope from bypass.

### 10.5. `objectSelector`: Easy Client-Controlled Opt-Out

Label filter example:

```yaml
objectSelector:
  matchLabels:
    security.example.invalid/validate: "true"
```

If developers/tenants can omit the label from Pods, the webhook is **skipped** by design. For mandatory security policies, never use `objectSelector` as a requester-controlled opt-in. If exceptions are needed:

- Use platform-controlled policy object/namespace scope.
- Validate ownership of annotations/labels.
- Enforce exception IDs/owners/expiry and approvals.
- Never allow users to attach `skip-validation=true` labels that are blindly trusted.

### 10.6. `matchConditions` and CEL Filtering

On supported API versions, webhooks can use CEL `matchConditions` to skip out-of-scope requests or irrelevant workloads. Test:

1. Does the expression access fields that always exist?
2. Can missing/null fields or conversions cause evaluation errors?
3. Could actors manipulate labels/annotations to bypass the condition?
4. Across CREATE and UPDATE, how do `object` and `oldObject` differ?
5. How does `failurePolicy` handle evaluation errors?

**Do not conflate** "match condition false" (intentional skip) with "webhook error" (`failurePolicy`) or "validation denies". They represent three distinct security impacts.

### 10.7. System Namespace Exceptions

Many platforms exclude certain system namespaces from webhooks to avoid bootstrap/failure dependencies, yet overly broad exclusions create major blind spots. Review:

- Why does the namespace/controller need exemption?
- Who is allowed to create Pods inside the exempt namespace?
- Can scope be narrowed to specific resources/service accounts?
- Is there separate privileged-change monitoring and image admission for system workloads?
- Does the exemption have an owner, approval, and periodic expiry/review?

Especially avoid rules like "exclude all `kube-*` namespaces" if tenant namespaces could share similar naming patterns.

### 10.8. Test Coverage Beyond the Happy Path

A thorough test suite includes:

- Valid/invalid CREATE Pod.
- UPDATE of mutable Pod fields and subresources if required by scope.
- CREATE/UPDATE of Deployment, ReplicaSet/Job/CronJob templates in CI.
- Controller-created Pods from templates.
- Pods after mutating injection.
- CREATE/UPDATE in namespaces with and without policy labels.
- Users/ServiceAccounts with and without proper RBAC.
- Dry-runs, webhook outages/timeouts, and malformed `AdmissionReview` payloads.
- Registered API versions/CRDs/subresources.

## 11. Availability and Security of Admission Webhooks

### 11.1. `failurePolicy: Fail` vs. `Ignore`

`failurePolicy` decides how to handle **webhook call/evaluation errors** (timeouts, network/TLS errors, invalid responses, etc. per API semantics)—it is not a switch to "ignore all deny responses".

| Setting | When Webhook Cannot Return a Valid Decision | Tradeoff |
|---|---|---|
| `Fail` | Matched requests may be rejected/aborted | Fail-closed protection, yet can cause deployment outages |
| `Ignore` | API server may skip the errored webhook and continue the pipeline | Preserves availability, yet a security check may be bypassed during webhook downtime |

A valid **`allowed: false` response** from a webhook remains an explicit policy denial; `failurePolicy: Ignore` **does not** convert an explicit denial into an allow.

### 11.2. Choosing Failure Policy by Risk

Examples:

- **Mandatory image signature/provenance policy:** Typically prefers fail-closed, paired with HA, monitoring, break-glass, and cert renewal plans.
- **Optional supplementary/telemetry annotations:** May use fail-open if business risk allows; avoid silently dropping critical metadata.
- **Security sidecar injection required for auth/networking:** Fail-open could launch Pods **missing the security sidecar**; add a final validating check or safeguard ensuring workloads never lose mandatory controls.
- **Non-sensitive optional labels:** `Ignore` can be reasonable with clear risk awareness and monitoring.

Applying one setting blindly to all webhooks is bad practice. Document the threat model, availability SLO, and consequence of missing the policy.

### 11.3. `timeoutSeconds`: Protecting Latency and API Server Resources

Webhook timeouts are typically configured within supported bounds (e.g., 1–30 seconds per API). Each matched webhook contributes to request latency; chained/parallel webhooks can significantly slow API calls.

Never solve slow webhooks by setting maximum timeouts everywhere:

- Minimize external calls; use caching and bounded resources.
- Optimize matchers so webhooks are called only when necessary.
- Track p50/p95/p99 latency and error rates.
- Set SLOs tailored to webhook count and policy criticality.
- Stress-test in staging under realistic request rates.
- Prepare rollback/failover when webhook calls time out.

### 11.4. High Availability of Webhook Servers

Operating a critical webhook service requires:

1. ≥2 replicas where workload/architecture supports it.
2. Anti-affinity/topology spread to avoid single-node/zone failure.
3. PodDisruptionBudget appropriate for maintenance, without assuming PDB guards against all node losses.
4. Readiness/liveness/startup probes verifying actual `AdmissionReview` serving capability.
5. TLS cert rotation and `caBundle` management with expiry/SAN monitoring.
6. Service/EndpointSlice/DNS/NetworkPolicy ensuring API server reachability.
7. Capacity sizing for QPS, timeout budgets, concurrency, and upgrade spikes.
8. Safeguards preventing webhooks from blocking their own recovery resources or creating dependency cycles.
9. Practiced metrics, alerts, and rollbacks.

A webhook with running replicas whose Service lacks endpoints, has invalid TLS trust, or is blocked by NetworkPolicy from the control plane will still fail admission.

### 11.5. Bootstrap and Self-Dependency

Bad example:

```text
Fail-closed Validating Webhook:
  match: all Pods and Deployments cluster-wide
  service: admission-platform/validator

Webhook Deployment update:
  creates new validator Pod
  webhook is down due to expired certificate
  the Pod creation request to recover the validator is blocked by the webhook itself
```

This is a dependency deadlock. Mitigations include tightly scoped exclusions for the webhook/controller itself, multiple replicas/rolling updates, certificate monitoring, break-glass procedures, and differentiated `failurePolicy` by risk. Never exempt the whole cluster broadly just to avoid a cycle.

### 11.6. TLS and Certificate Trust

The API server must verify the webhook server's certificate using `clientConfig.caBundle` or the appropriate trust model. Ensure:

- Service DNS name/port match certificate SANs.
- CA bundle contains the correct issuing CA and updates synchronously during rotation.
- Key material/TLS private keys reside in a properly secured secret manager/Kubernetes Secret.
- Never use `insecureSkipTLSVerify` as a workaround; `admissionregistration` webhook `clientConfig` is no place to disable TLS validation casually.
- Monitor handshake errors, certificate expiration, and revocation lifecycles.

Webhook TLS is part of the API write trust path; an attacker compromising the server or CA can falsify decisions or destroy availability.

### 11.7. `sideEffects` and Server-Side Dry-Run

When a user runs `kubectl apply --dry-run=server`, the API server runs admission **without persisting the resource**. Webhooks must honor `sideEffects`:

- `None`: the webhook creates no side effects.
- `NoneOnDryRun`: the webhook creates no side effects when `dryRun=true` (and must handle it properly).
- If a webhook does not support dry-run per its registration, the API server may reject dry-run requests matching it.

**Never** declare `sideEffects: None` if the webhook writes external state, issues credentials, or opens tickets per invocation. Dry-run must never mutate external production systems.

### 11.8. Distinguishing Dry-Run from Replay

- `--dry-run=client` checks on the client side and **does not invoke server admission**.
- `--dry-run=server` sends the request to the API server; applicable authentication, authorization, and admission run, yet the resource is not persisted.
- A server dry-run can fail due to RBAC, PSA/webhooks, schema, or network/TLS; it is not proof a resource was created.
- Server dry-run does not replace full runtime tests, controller reconciliation, scheduling, or image pulls.

Never treat a passing client dry-run exit code as proof that admission policies are enforced.

### 11.9. Webhook Outage Runbook

When requests widely report `failed calling webhook`:

1. Identify the exact webhook name/config and affected operations/namespaces/resources.
2. Gather sanitized error messages, timestamps, audit/request IDs, and p95/p99 admission latency.
3. Check webhook Deployment/Pods, Service/EndpointSlice, readiness, resource pressure, and cluster DNS.
4. Check TLS certificate SANs, expiry, CA bundle, and API-server-to-webhook connectivity.
5. Verify `failurePolicy`, matcher scope, timeout, and policy criticality.
6. Restore the service/certificate through the approved change process.
7. If temporary bypass is required, use **break-glass** with approver, narrow scope/TTL, audit, and remediation plan—do not delete all validating webhooks.
8. Verify allow/deny decisions in a sandbox after recovery.
9. Audit resources created during any fail-open window and scan for drift.
10. Write a postmortem and add regression tests and monitoring.

A webhook outage is never a reason to grant `cluster-admin` to developers; authorization and admission remain separate layers.

## 12. DevSecOps Pipeline: Pre-, In-, and Post-Admission Controls

### 12.1. CI/CD, API Admission, and Runtime Have Distinct Jobs

```mermaid
flowchart TD
  SRC["Source code / Dockerfile / IaC"]
  BUILD["Build image, SAST/SCA, SBOM, scan"]
  SIGN["Sign/attest provenance and image digest"]
  RENDER["Helm/Kustomize render final manifests"]
  PRE["Static OPA/CEL/schema/security checks"]
  APPLY["kubectl / GitOps -> API server"]
  ADMIT["Admission: mutate + validate"]
  STORE["Persist to Kubernetes storage"]
  CTRL["Controllers, scheduler, kubelet, runtime"]
  OBS["Runtime audit, eBPF/Falco-like monitoring, drift"]
  SRC --> BUILD --> SIGN --> RENDER --> PRE --> APPLY --> ADMIT --> STORE --> CTRL --> OBS
```

Never perform initial image scanning **solely** inside a remote admission webhook: webhooks have tight timeouts and QPS constraints, whereas scanners can be slow and require SBOM context and continuously updated CVE databases. A sound pipeline typically:

- Scans and generates SBOMs during build and before promotion.
- Signs images and attests provenance per policy.
- Pins image digests in Pod specs.
- Has admission verify claims/signatures or approved artifact evidence via a governed integration.
- Monitors runtime behavior, image drift, new vulnerabilities, and policy bypasses.

### 12.2. Pre-Resource Creation Checks

| Check | Appropriate Layer | Why |
|---|---|---|
| YAML schema/required fields | CI + API validation | Fail early, prevent type errors |
| Image build vulnerabilities | CI/build pipeline | Time for thorough CVE/SBOM analysis |
| Image signature/provenance | CI + admission integration | Prevent deploying unapproved artifacts |
| `privileged/hostNetwork/hostPID` | CI + PSA/CEL/webhook | Block privilege-escalating specs at the API |
| SA automount/RBAC | CI + admission + RBAC review | Control identity exposure/authorization |
| Resource limits/quotas | LimitRange/ResourceQuota + CI | Prevent oversubscription/abuse per policy |
| Storage/PVC encryption evidence | Platform provisioning + CI/attestation | Pod admission alone does not prove encrypted backends |
| Secrets in etcd and Pods | Platform/KMS + admission + runtime | Base64 is not encryption |
| Runtime syscall anomalies | Node/runtime monitoring | Admission cannot see syscalls post-start |
| Cluster-wide policy drift | Audit/reconciliation | Catch pre-existing objects and provider changes |

### 12.3. Policy-as-Code from Source to Admitted Pod

**Source** and **post-admission** can differ:

```text
Git Deployment template:
  containers: [app]
  seccomp: RuntimeDefault

Helm render:
  containers: [app]
  image: registry.example.invalid/team/app@sha256:...

Mutating admission:
  containers: [app, sidecar]
  volumes: [config, projected-token]

Validating admission:
  checks both app AND sidecar

Stored Pod:
  contains final mutation and defaults.
```

CI should inspect rendered Pod templates. Admission validation should inspect the final Pod object, including injected sidecars, privileged flags, SA tokens, `hostPath`, and resource limits. Runtime verification reconciles actual running containers/mounts/identities.

### 12.4. Managing Exceptions

A system may require a privileged Pod for CSI/CNI/operators. Never allow a user-settable `skip-policy: "true"` label.

Exception sample:

```yaml
# DOCUMENTATION FIXTURE, not an applyable policy object.
exception_id: SEC-ADMISSION-LAB-001
workload: csi-node-agent
namespace: platform-storage
service_account: csi-node
requested_exception:
  policy: deny-host-path
  resource: pods
  allowed_paths: ["/var/lib/kubelet/plugins"]
justification: "CSI node plugin integration"
owner: platform-storage-team
approver: security-team
expiry: "2027-03-31"
validation:
  - "least-privileged-volume-and-host-path-review"
  - "signed-image-and-runtime-audit"
```

Exceptions should bind to identity/namespace/resource and expiration, with auditing. Every driver release or major capability change warrants re-review. A valid exception never waives all other security checks.

### 12.5. A Secure Pipeline Never Relies on "One Single Webhook"

If an admission policy service goes down temporarily with `failurePolicy: Ignore`, CI still mitigates risk for deployments passing through the pipeline. Yet actors/automation with direct API access can bypass CI, so **CI does not replace admission**. Conversely, admission does not guarantee source code or SBOMs were scanned before build.

Defense model:

1. Protected branches/PR reviews.
2. Reproducible builds, SBOMs, vulnerability policies.
3. Registry/image signatures/provenance.
4. CI static checks on rendered manifests.
5. API RBAC/least privilege.
6. Native PSA/CEL or validated webhook controls.
7. Auditing/monitoring, patching, and incident response.

## 13. RBAC, Policy Administration Rights, and Bypass Limits

### 13.1. Admission Does Not Replace Authorization

An actor lacking `create pods` is rejected by the authorizer before Pod admission can ever accept the request. An actor holding `create pods` can still be rejected by admission due to `hostNetwork: true`.

```text
User A: cannot create Pods due to RBAC.
  Authentication OK -> RBAC DENY -> admission cannot grant.

User B: can create Pods due to RBAC.
  Authentication OK -> RBAC ALLOW -> PodSecurity DENY -> no Pod stored.

User C: can create Pods, manifest is compliant.
  Authentication OK -> RBAC ALLOW -> admission ALLOW -> persisted.
```

When debugging, distinguish `Forbidden: user cannot create resource` from `admission webhook denied the request`. Though both may return HTTP 403, the root cause and remediation owner differ.

### 13.2. Who Can Alter Admission Security Posture?

Privileges requiring strict guarding:

- `create/update/patch/delete` on `ValidatingWebhookConfiguration` and `MutatingWebhookConfiguration`.
- `create/update/patch/delete` on `ValidatingAdmissionPolicy` and bindings.
- Changing Namespace labels used for PSA/policy scope.
- Modifying webhook server Deployments/Services/certificates.
- Modifying Roles/ClusterRoles/RoleBindings/ClusterRoleBindings or impersonation rights.
- Changing API server admission/plugin settings on the control plane.

A tenant must never hold both permission to create privileged Pods **and** permission to disable the policy governing those Pods. Separate security platform duties from application deployment.

### 13.3. Overlooked Subresources and Operations

If the threat model requires blocking ephemeral container additions, Pod template scanning or `CREATE pods` rules may fall short; review `pods/ephemeralcontainers` update subresources and cluster-version policy/PSA behavior. Similarly, review `CONNECT` requests for exec/attach/port-forward and subresource authorization.

Do not equate "webhook matches pods" with "all code execution paths on the node are controlled"; someone with `pods/exec` can run commands inside a valid Pod without creating a new Pod resource.

### 13.4. Existing Resources, Controllers, and Direct API Access

- Existing Pods are not automatically re-evaluated when new policies are registered.
- Authorized controllers keep attempting reconciliation; if admission rejects them, they log errors/backoff/retry.
- GitOps policies only gate changes flowing through GitOps; actors with direct API credentials can submit directly.
- Static Pods/host edits bypass Pod CREATE admission.
- Runtime compromises creating no new API requests escape admission detection.

Therefore, auditing and monitoring must cover both resource drift and process/runtime behavior.

### 13.5. Policy Dependency Chains Can Self-Lock the Control Plane

Never configure a fail-closed webhook whose policy depends on:

- A DNS service that only starts after the webhook server is admitted.
- An image registry reachable only after sidecar injection works.
- A KMS/Secret provider managed by Pods that must themselves pass through the webhook.
- An external database needing network services the webhook Pod depends on.

Analyze the failure graph, keep break-glass scopes narrow, and test cold starts/region outages. API server availability is a protected asset alongside compliance metrics.

## 14. Sample Policy Table: Same Pod, Different Outcomes

### 14.1. Assume a Sandbox Namespace with Specific Policies

Suppose Platform deployed on **a sandbox**:

```text
Namespace admission-lab:
  label admission-lab=enabled
  RBAC: developer has CREATE Pods
  Validating policy: denies Pod hostNetwork=true
  Mutating policy: adds label team=training if missing
  Other built-ins: per cluster defaults (do not assume automatic pass)
```

These policies are **mocked to teach logic**, not an assertion about any real cluster's configuration.

### 14.2. Baseline-Configured Pod

```yaml
# FIXTURE FILE. Do not use the placeholder image digest to run workloads.
apiVersion: v1
kind: Pod
metadata:
  name: api-demo
  namespace: admission-lab
  labels:
    app: api-demo
spec:
  hostNetwork: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/demo@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Expected under the assumed policy:** If authentication/authorization and other validations pass, the mutator adds `team=training` and the validator sees `hostNetwork=false` and allows it. Deploying the placeholder digest live would fail to run; this exercise analyzes admission only.

### 14.3. Intentionally Violating Variant

```yaml
# ANALYSIS ONLY. hostNetwork=true should be blocked under the assumed policy.
apiVersion: v1
kind: Pod
metadata:
  name: api-demo-bad
  namespace: admission-lab
spec:
  hostNetwork: true
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
```

When the request matches, the sample validating policy rejects it. Without that policy, Kubernetes **could accept `hostNetwork`** (subject to PSA/other controls). Never cite behavior on an unverified cluster to claim a policy is active.

### 14.4. Layered Decision Matrix

| Request | AuthN | RBAC | Admission Match | Conceptual Outcome |
|---|---|---|---|---|
| Unauthenticated user creates valid Pod | Fail | Not reached | Not reached | `401/auth error` |
| User lacking `create pods` creates valid Pod | Pass | Fail | Not reached | `403 Forbidden` from authorization |
| Authorized user creates `hostNetwork=false` Pod in lab namespace | Pass | Pass | Yes | Allow if other checks pass |
| Authorized user creates `hostNetwork=true` Pod in lab namespace | Pass | Pass | Yes | Deny by hostNetwork validation |
| Authorized user creates `hostNetwork=true` Pod in non-matching namespace | Pass | Pass | No | Sample hostNetwork policy skips; other policies may deny |
| Authorized user creates Deployment template `hostNetwork=true` | Pass | Pass | Pod-only policy **does not match Deployment** | Deployment may store; child Pods denied when controller creates them |
| Authorized user `GET Pod` | Pass | Read per RBAC | Admission normally skipped | Returns data/denies per authorization, not Pod CREATE validator |
| Controller `CREATE Pod` while Fail webhook times out | Pass | Pass | Yes | Request may fail closed |
| Controller `CREATE Pod` while Ignore webhook times out | Pass | Pass | Yes, no valid decision | Call error ignored; other checks still apply |

**Note:** Real environments also involve ResourceQuota/LimitRange/PSA/other webhooks and schema validation; "Allow" here refers strictly to the **modeled policy**, not a full-pipeline guarantee.

### 14.5. Why Inspect Request Identity Too?

Controllers creating Pods do not call the API under the original developer's identity; they act with a **Kubernetes controller/service identity** carrying corresponding RBAC. Admission can inspect both the object and `request.userInfo`, yet never tie security rules to a single username without understanding:

- Which ServiceAccount the GitOps controller uses to apply Deployments.
- Which principal the Deployment/ReplicaSet controller uses to create Pods.
- Whether admission policies match user groups/service accounts or exemptions.
- If a policy broadly skips `system:serviceaccount:*`, controller requests may bypass checks.

Never build an allowlist like "all system service accounts trusted" if tenant controllers/automation can also use identities in that group.

### 14.6. Better Decisions Through Concrete Rules

A security gate specification should record:

```text
Policy ID: POD-HOST-NET-001
Intent: Prevent standard workloads from using host network.
Scope: Pod CREATE/UPDATE in managed namespaces.
Required evidence: Pod spec hostNetwork=false; admission enabled;
                   namespace labels protected; Pod status reviewed.
Exception: CNI/system Pods only with explicit owner/approver and expiry.
Failure mode: Fail on call/error with HA + runbook.
CI companion: check hostNetwork across all controller templates.
Runtime companion: audit host network users on nodes.
```

**Never turn a policy ID into a "magic" user-set annotation string**; policy implementations must enforce conditions and approvals.

## 15. Lab A — Drawing the Admission Flow and Classifying Failures (Fully Offline)

### 15.1. Goal

Lab A requires no cluster, Docker, internet, Kubernetes tokens, or CLI tools. Learners use paper/Markdown to accurately map request stages and pinpoint the **first step** that rejects a request.

### 15.2. Incomplete Diagram

```text
Client --(1)--> API server --(2)--> ? --(3)--> ?
                                       |
                              Mutating admission
                                       |
                              Validating admission
                                       |
                                  Persist ?
                                       |
                                 Controllers
                                       |
                              Scheduler / kubelet
```

Fill in:

1. Authentication.
2. Authorization.
3. Admission mutation/validation.
4. Object validation/storage.
5. Controller reconciliation and new Pod creation requests.

Then trace the **rejection path** for each case:

- User denied by RBAC.
- Validating webhook returns `allowed: false`.
- Webhook times out with `failurePolicy: Fail`.
- Deployment is created, yet privileged Pod is denied by PSA.
- Pod is admitted, yet no node fits.

### 15.3. Practice Scenario Table

| Case | Data | Question |
|---|---|---|
| A | User lacks `create pods` RoleBinding | Can an admission webhook override RBAC? |
| B | Developer has RBAC, yet Pod sets `hostPID=true` | Which policies can deny it? |
| C | Mutating webhook adds a privileged sidecar; validator checks all containers | Which object should the validator inspect? |
| D | Pod admitted, CNI fails to provision network | Did admission fail or runtime fail? |
| E | Namespace has PSA `warn` without `enforce` | Is the request rejected solely by PSA warn? |
| F | Existing Pod violates new policy | Is the Pod automatically terminated? |
| G | Controller creates Pod from Deployment | Is a new admission request made for the Pod? |
| H | User only runs `GET secrets` | Is RBAC needed to block; does Pod admission intervene? |

### 15.4. Answer Key

- **A:** RBAC rejects before admission; webhooks cannot grant permissions instead.
- **B:** PSA (when scope/profile matches), VAP/CEL, or a validating webhook can deny the Pod request.
- **C:** Validating admission evaluates the post-mutation object, including the newly injected sidecar.
- **D:** The resource was admitted; the network failure occurred during execution/scheduling/node setup.
- **E:** `warn` does not deny on its own; other checks can still deny.
- **F:** Not automatically terminated; requires auditing/migration and checks on new requests.
- **G:** Yes; the controller calls the API to create the Pod, triggering Pod admission.
- **H:** Reads are governed primarily by authentication/authorization; Pod CREATE admission does not protect `GET secrets`.

### 15.5. Deliverable

One lifecycle diagram, an 8-case matrix, a control-selection table per policy, and a paragraph explaining **why admission cannot replace RBAC or runtime monitoring**. No cluster configs or tokens needed.

## 16. Lab B — Simulating the Admission Pipeline Using the Python Standard Library

### 16.1. Goal

The script below runs **offline**, processing only in-memory fixture dictionaries. It does not call the Kubernetes API, webhooks, cloud/KMS, registries, or filesystem. Independently simulated outcomes:

- AuthN failure.
- AuthZ failure.
- Policy unmatched due to resource/namespace.
- Mutating default label.
- Validating rejection of `hostNetwork` Pod.
- Webhook error + Fail/Ignore.
- Server dry-run accepted without persisting.
- Deployment accepted even though child Pods may be denied.

Do not use this script as production enforcement; it is a **teaching model** that does not reproduce all Kubernetes request handling.

### 16.2. Script

Save as `admission_flow_lab.py` in a separate lab directory (not inside the lesson repository). Contains no tokens, credentials, file writes, or network calls:

```python
#!/usr/bin/env python3
"""Static admission simulator. No Kubernetes API, network, or file writes."""

def evaluate(req):
    if not req.get("authenticated", False):
        return "AUTHN_REJECT"
    if not req.get("authorized", False):
        return "AUTHZ_REJECT"

    # Simulator intentionally scopes policy to CREATE Pod in opted-in namespace.
    matched = (
        req["kind"] == "Pod"
        and req.get("operation") == "CREATE"
        and req["namespace_enabled"]
    )
    if not matched:
        return "NOT_MATCHED_BY_THIS_POLICY"

    if not req.get("webhook_healthy", True):
        if req.get("failure_policy", "Fail") == "Fail":
            return "WEBHOOK_CALL_FAILED_CLOSED"
        return "WEBHOOK_CALL_IGNORED"

    # Mock mutating admission: add owner label if missing.
    obj = {
        "hostNetwork": req.get("hostNetwork", False),
        "labels": dict(req.get("labels", {})),
    }
    obj["labels"].setdefault("owner", "team-training")

    # Mock validating admission inspects mutated object.
    if obj["hostNetwork"]:
        return "VALIDATION_DENIED"

    if req.get("dry_run", False):
        return "DRY_RUN_ALLOWED_NOT_PERSISTED"
    return "STORED_BY_SIMULATOR"


base = {
    "authenticated": True,
    "authorized": True,
    "kind": "Pod",
    "operation": "CREATE",
    "namespace_enabled": True,
    "hostNetwork": False,
    "webhook_healthy": True,
}


def variant(**changes):
    result = dict(base)
    result.update(changes)
    return result


cases = {
    "no_identity": variant(authenticated=False),
    "no_permission": variant(authorized=False),
    "safe_pod": variant(hostNetwork=False),
    "bad_pod": variant(hostNetwork=True),
    "unlabeled_namespace": variant(namespace_enabled=False,
                                    hostNetwork=True),
    "deployment": variant(kind="Deployment", hostNetwork=True),
    "webhook_down_fail": variant(webhook_healthy=False,
                                 failure_policy="Fail"),
    "webhook_down_ignore": variant(webhook_healthy=False,
                                   failure_policy="Ignore"),
    "server_dry_run": variant(dry_run=True),
    "pod_update": variant(operation="UPDATE", hostNetwork=True),
}

expected = {
    "no_identity": "AUTHN_REJECT",
    "no_permission": "AUTHZ_REJECT",
    "safe_pod": "STORED_BY_SIMULATOR",
    "bad_pod": "VALIDATION_DENIED",
    "unlabeled_namespace": "NOT_MATCHED_BY_THIS_POLICY",
    "deployment": "NOT_MATCHED_BY_THIS_POLICY",
    "webhook_down_fail": "WEBHOOK_CALL_FAILED_CLOSED",
    "webhook_down_ignore": "WEBHOOK_CALL_IGNORED",
    "server_dry_run": "DRY_RUN_ALLOWED_NOT_PERSISTED",
    "pod_update": "NOT_MATCHED_BY_THIS_POLICY",
}

for name, req in cases.items():
    result = evaluate(req)
    print(f"{name}: {result}")
    assert result == expected[name], (name, result, expected[name])

assert len(cases) == 10
print("LAB PASS")
```

### 16.3. Expected Output

```text
no_identity: AUTHN_REJECT
no_permission: AUTHZ_REJECT
safe_pod: STORED_BY_SIMULATOR
bad_pod: VALIDATION_DENIED
unlabeled_namespace: NOT_MATCHED_BY_THIS_POLICY
deployment: NOT_MATCHED_BY_THIS_POLICY
webhook_down_fail: WEBHOOK_CALL_FAILED_CLOSED
webhook_down_ignore: WEBHOOK_CALL_IGNORED
server_dry_run: DRY_RUN_ALLOWED_NOT_PERSISTED
pod_update: NOT_MATCHED_BY_THIS_POLICY
LAB PASS
```

### 16.4. Understand "NOT_MATCHED" Properly

`NOT_MATCHED_BY_THIS_POLICY` **does not mean** the request is accepted by Kubernetes. Another PSA, webhook, or CEL policy, API server RBAC/validation, quota, schema, or storage condition can still block it.

Specifically:

- `deployment`: Pod-only policy ignores Deployment; when the controller creates Pods from the template, Pod CREATE can be denied.
- `pod_update`: the modeled policy intentionally matches only CREATE, highlighting a **gap** if real designs forget UPDATE/subresources.
- `unlabeled_namespace`: selector skipped; if untrusted actors can edit labels, that is a bypass risk.
- `webhook_down_ignore`: callback produced no verdict, so the model proceeds; in a real cluster, other validations still execute.

### 16.5. Negative Tests

Work on a copy of the script:

1. Change `bad_pod.hostNetwork` to false → result becomes `STORED_BY_SIMULATOR`.
2. Change `webhook_down_fail.failure_policy` to Ignore → result becomes `WEBHOOK_CALL_IGNORED`.
3. Add an UPDATE case and expand the matcher to cover UPDATE → validation can deny.
4. Add a Deployment template policy in a separate model → returns early DENY if template `hostNetwork=true`.
5. Add a namespace selector invariant: unlabeled namespaces must return `NEEDS_REVIEW` instead of auto-passing.
6. Distinguish an explicit webhook denial from a webhook call error; never let `failurePolicy: Ignore` override an explicit denial.
7. Add a post-mutation assertion verifying the `owner` label is added exactly once (idempotence).

Never delete assertions just to print `LAB PASS`. The script uses fixtures only and creates no resources.

## 17. Lab C — Reading `ValidatingAdmissionPolicy`/CEL on Static Manifests

### 17.1. Prerequisites

Requires no cluster or `cluster-admin` permissions. Learners review the two sample YAMLs from Section 8 **without applying them**. `ValidatingAdmissionPolicy`/`Binding` resources are cluster-scoped; modifying them on shared clusters can impact other deployments.

### 17.2. Six Policy Questions

1. Why does `ValidatingAdmissionPolicy` need a `Binding` to take effect?
2. Does `matchConstraints.resourceRules` cover `CREATE Deployment`?
3. How does `validationActions: ["Deny"]` differ from `["Warn"]`?
4. If a namespace lacks `admission-lab: enabled`, what happens with the binding?
5. If a Pod has `hostNetwork: true` yet the caller lacks RBAC `create`, which step blocks first?
6. If a Pod was created before the policy enforced, is it terminated?

### 17.3. Build Your Own Prediction Table

| Request | Namespace Label | `hostNetwork` | Action | Prediction |
|---|---|---|---|---|
| CREATE Pod | enabled | false | Deny | HostNetwork policy allows |
| CREATE Pod | enabled | true | Deny | Policy rejects |
| CREATE Pod | disabled/absent | true | Deny | Binding does not match; **no conclusion on other policies** |
| CREATE Pod | enabled | true | Warn | Warns; does not deny solely via Warn rule |
| CREATE Deployment | enabled | template true | Deny | Pod rule does not match Deployment |
| GET Pod | enabled | true | Deny | Not an operation registered by the policy |

### 17.4. Modifying the Rule on Paper

If the organization also wants to forbid `hostPID`:

```yaml
# PSEUDO FRAGMENT of validations; requires schema/version review before use.
validations:
  - expression: "!object.spec.hostNetwork && !object.spec.hostPID"
    message: "hostNetwork and hostPID must be false"
```

Analyze:

- How do Pod API boolean fields default to false and can values be missing?
- Should this be split into two clearer error messages for easier remediation?
- Are Deployment/CronJob templates checked?
- Are namespace/system exceptions properly scoped?
- Does adding another field require policy versioning/rollback?

On target clusters with differing CEL schema versions or CRDs, expressions must be type-checked/tested against the target version; never copy an untested CEL string into cluster-wide enforcement.

### 17.5. Key Takeaways

Policy definition + binding + scope + action + RBAC + resource version jointly produce concrete security behavior. A policy object without a matching binding protects no Pods. Conversely, a broad binding with `Deny` can block system Pods needing `hostNetwork` unless valid scopes/exceptions exist.

## 18. Lab D — Observing Admission via Read-Only Commands and Dry-Run in a Sandbox

### 18.1. Prerequisites

Run only when provided an operator-assigned **sandbox cluster/namespace**, a least-privileged kubeconfig, and Pod manifests without secrets. This lab **does not** create real `MutatingWebhookConfiguration`/`ValidatingWebhookConfiguration`/`ValidatingAdmissionPolicy` objects; it does not edit namespace labels or touch production workloads.

Without a cluster or admission-metadata read permissions, complete Labs A–C and analyze using hypothetical cases.

### 18.2. Step D1 — Check API Access per Granted Permissions

```bash
# Checks only the active principal's permissions; does not modify RBAC.
kubectl auth can-i get pods -n admission-lab
kubectl auth can-i create pods -n admission-lab
kubectl auth can-i get namespace admission-lab

# Read only namespace metadata and policy labels.
kubectl get namespace admission-lab --show-labels
```

If `Forbidden` is returned, **do not** borrow `cluster-admin` tokens, impersonate other users without authorization, or modify RoleBindings. Request sanitized evidence from the platform owner or switch to offline labs.

### 18.3. Step D2 — Inspect Policy Registrations at Metadata Level

Only if granted read permissions on cluster-scoped resources:

```bash
# List names only; do not dump certificate bundles or full configs.
kubectl get mutatingwebhookconfigurations -o name
kubectl get validatingwebhookconfigurations -o name
kubectl get validatingadmissionpolicies -o name
kubectl get validatingadmissionpolicybindings -o name
```

A cluster version/distribution lacking `ValidatingAdmissionPolicy` v1 may return a resource-type error; do not infer "the cluster has no admission". `PodSecurity`, `ResourceQuota`, and built-in controllers may still be active.

If authorized and given a specific policy name by the platform owner:

```bash
# Read-only fields; do not extract out-of-scope CEL policies/params.
kubectl get validatingadmissionpolicy POLICY_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.failurePolicy}{"\n"}'

kubectl get validatingadmissionpolicybinding BINDING_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.policyName}{"\t"}{.spec.validationActions}{"\n"}'
```

**Limitation:** Listing an existing policy does not prove it matches a given request. Inspect `resourceRules`, namespace selectors, binding `matchResources`, operations, and effective admission behavior via dry-run/sandbox tests.

### 18.4. Step D3 — Create a Valid Manifest for Dry-Run Testing

```yaml
# pod-safe.lab.yaml — NO credentials; do not deploy a live workload in this lab step.
apiVersion: v1
kind: Pod
metadata:
  name: dryrun-safe-demo
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Note:** Container image tag is only for sandbox syntax/admission dry-runs; it lacks a pinned digest and is not for production deployment. If the cluster enforces registry/digest policies, dry-run may rightly deny on that policy.

### 18.5. Step D4 — Compare Client and Server Dry-Run

```bash
# Does not send a resource creation request to the API server in client dry-run.
kubectl create --dry-run=client -f pod-safe.lab.yaml -o yaml

# Sends to the API server (requires RBAC and webhook dry-run support),
# requesting NOT to persist the Pod.
kubectl create --dry-run=server -f pod-safe.lab.yaml -o yaml
```

**Differences:**

- Client dry-run: client-side schema/validation per CLI version and capability; does not check cluster admission.
- Server dry-run: the API server may run defaulting, mutation, admission/policy, and schema validation; returns the resulting object **without persisting** the resource.
- Server dry-run still requires identity/permissions; webhooks not supporting dry-run may cause rejection.
- Output may contain injected metadata/sidecars, internal paths, or sensitive env vars if manifests contain secret literals; this sample has no secrets. Never paste full output into public tickets.
- Server dry-run does not schedule Pods, pull images, configure CNI networking, or run containers.

If the sandbox lacks a `hostNetwork` policy, the safe Pod succeeding does not prove `hostNetwork=true` would be blocked.

### 18.6. Step D5 — Violating Fixture to Evaluate Policy Scope

```yaml
# pod-hostnetwork.lab.yaml — use dry-run only when permitted by platform owner.
apiVersion: v1
kind: Pod
metadata:
  name: dryrun-hostnetwork-demo
  namespace: admission-lab
spec:
  hostNetwork: true
  restartPolicy: Never
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
```

Only when the sandbox allows server dry-run and policies have been verified:

```bash
kubectl create --dry-run=server -f pod-hostnetwork.lab.yaml -o yaml
```

If denied, determine **which controller/policy** blocked it (PodSecurity, ValidatingAdmissionPolicy, external webhook, namespace policy, or another rule). If allowed, do not conclude policies are broken: the policy might not match the namespace/resource, the binding action might be `Warn`/`Audit`, or the real policy checks a different attribute.

**Never** switch the command to `kubectl create -f ...` or `kubectl apply -f ...` just to obtain "denial proof". This exercise does not require creating a `hostNetwork` Pod on a real cluster.

### 18.7. Step D6 — Reading Warnings/Errors Safely

For denied responses:

- Record the sanitized message, resource/namespace, policy ID if present, and timestamp.
- Identify the status code and stage (RBAC, schema, PSA, webhook, quota).
- Check webhook endpoint status **via the platform owner**, rather than curling private services with credentials.
- Never put kubeconfigs, Authorization headers, or ServiceAccount tokens in lab submissions.
- Never alter namespace labels yourself to bypass selectors.

### 18.8. Submission Results Table

| Check | Output to Save | Limitation |
|---|---|---|
| `kubectl auth can-i` | yes/no for exact action/namespace | Does not prove admission policy |
| Namespace labels | Redacted labels and owner | Labels may be changed in the future |
| Admission registrations | Names/policy IDs, versions | Existence does not mean matched or healthy |
| Client dry-run | Pass/fail syntax | Does not call server admission |
| Server dry-run | Allowed/denied/warn, mutation metadata | Does not persist or run Pod |
| Live controller status (if lab workload exists) | Sanitized conditions/events | Must distinguish Pod admission from runtime |

## 19. Lab E — Tabletop: Webhook Outage, Mutation Conflicts, and Rollback

### 19.1. Context

An organization has:

```text
Namespaces: dev, staging, production, platform-ops
Mutating webhook:
  adds observability sidecar to selected Pods
Validating webhook:
  denies unknown image registries
Pod Security Admission:
  staging enforce=baseline; production enforce=restricted
CEL policy:
  denies hostNetwork=true for standard apps

Incident:
  webhook TLS certificate expired
  Validating webhook failurePolicy=Fail
  Deployment rollouts start failing
  Existing production Pods are still running
```

There is no permission or requirement to modify any cluster; the lab is a paper tabletop drill.

### 19.2. Questions for Learners

1. Why do existing Pods stay running while ReplicaSets fail to create new Pods?
2. Does the failure occur before or after API storage on `CREATE Pod`?
3. How do you distinguish a TLS failure from an explicit policy denial?
4. What is the impact if the security team temporarily switches `failurePolicy: Ignore`?
5. Could downtime be reduced through HA/cert automation without removing the policy?
6. If the Fail webhook also matches the webhook service's own Pods, is there a self-dependency?
7. What can a non-idempotent sidecar-injecting mutating webhook cause upon reinvocation?
8. During a fail-open window, which resources bypassed validation and must be audited afterward?
9. Which roles should be permitted to edit webhook configs/namespace labels?
10. When can the incident be declared resolved?

### 19.3. Recommended Response Plan

**P0 — Detect:** Record exact webhook name, request error, namespace, operation, timestamps, latency metrics, and production rollout impact.

**P1 — Isolate:** Verify webhook TLS/SAN/CA expiry, Service/EndpointSlice, Pods/readiness, API server reachability, and `failurePolicy`/rules.

**P2 — Restore Normal Service:** Prioritize rotating/redeploying certificates with the valid trust chain and restoring endpoints/replicas via change control; never delete cluster-wide webhook configs.

**P3 — Break-Glass If Needed:** With owner/approver/expiry and narrow scope, evaluate fail-open risk; log every potentially unvalidated request.

**P4 — Verification:** Run sandbox canary dry-runs for one allowed and one denied request per policy, checking latency, cert validity, and controller recovery.

**P5 — Postmortem:** Audit changes made during the policy outage window, verify resource drift, add cert-expiry alerts, and run stress/rollback tests.

### 19.4. Fail/Ignore Decision Table

| Scenario | Common Preference | Why |
|---|---|---|
| Webhook checking mandatory image signatures | Fail, with HA/runbook | Bypass could admit untrusted images |
| Webhook adding optional non-sensitive labels | May use Ignore, with monitoring | Availability outweighs auxiliary metadata |
| Security sidecar critical for outbound auth | Cannot blindly choose Ignore | Pods lacking the sidecar weaken security posture |
| Optional telemetry sidecar | Weigh against business impact | Fail blocks API writes; Ignore loses telemetry |
| Built-in PSA restricted | Policy/modes differ from external webhook `failurePolicy` | Do not describe PSA using webhook `failurePolicy` |

No single choice fits every cluster; the risk owner must accept the tradeoff with a concrete plan.

### 19.5. Tabletop Output

An incident timeline, dependency graph table, root-cause hypotheses, approved containment/`failPolicy` choice, allow/deny test plan, and backfill audit plan for resources created while fail-open.

## 20. Technical Testing: Do Not Test Only One Valid Pod

### 20.1. Dimensions to Cover

| Dimension | Positive Test | Negative/Edge Test |
|---|---|---|
| Identity/RBAC | Authorized SA creates valid Pod | Unauthorized actor denied by RBAC before admission |
| Mutation | Default label/sidecar applied once | Reinvocation does not duplicate sidecars |
| Validation | Compliant Pod allowed | `privileged/hostNetwork` Pod denied |
| Scope | Managed namespace matched | Exempt/unknown namespace behaves intentionally |
| Resource kind | Pod CREATE inspected | Deployment template and child Pods evaluated properly |
| Subresources | Rules cover target operations | `pods/ephemeralcontainers`/`pods/exec` reviewed separately |
| Version | Registered API version | Converted versions/`matchPolicy` |
| Dry-run | Server dry-run responds properly | Misconfigured webhook `sideEffects` detected |
| FailurePolicy | Healthy webhook returns verdict | Timeout/TLS failure honors Fail/Ignore properly |
| Performance | p95/p99 latency meets SLO | Burst rollouts and slow external dependencies |
| Supply chain | Signed image permitted | Untrusted/unsigned image blocked when policy integrates real verification |
| Runtime | Admitted Pod runs healthy | Image pull/CSI errors not confused with admission |

### 20.2. When Must a Policy Be Rolled Back?

Signals:

- Admission error rate spikes unexpectedly after policy rollout.
- Critical controllers fail to create Pods due to overly broad matching rules.
- Mutation breaks required app mounts/sidecars or valid `securityContext`.
- API write latency breaches SLO.
- Policy binding targets the wrong namespace/tenant.
- Webhook TLS/endpoints fail with no recovery capacity.
- `ValidatingAdmissionPolicy` expression/type errors on resource versions.

Rollback must have scope and an approver. Roll back the policy revision/binding/actions or restore the endpoint; never default to "delete the entire ValidatingWebhookConfiguration", which removes unrelated guardrails.

### 20.3. Mutation Drift Before and After Admission

Differences to review:

```text
Source Pod:
  containers: [api]
  volumes: [data]
  automountServiceAccountToken: false

Admitted Pod:
  containers: [api, mesh-proxy]
  volumes: [data, proxy-config, projected-identity]
  automountServiceAccountToken: false

Question:
  Does projected-identity contain a serviceAccountToken?
  What are its audience, TTL, and which container mounts it?
  Does mesh-proxy have proper permissions and policy scope?
  Did the validator inspect securityContext of both containers?
```

**Setting `automountServiceAccountToken: false` does not strip manually declared or injected token volumes.** Admission security reviews must inspect the final Pod, not just source fields.

### 20.4. Testing Object Updates and Server-Side Apply

`kubectl apply` can create a new object or update an existing one; server-side apply via PATCH can be processed by the API server as **CREATE or UPDATE** in admission semantics. Therefore:

- Do not test only CREATE if policy must govern UPDATE.
- Do not test only UPDATE if creation applies different defaults.
- Inspect field ownership/`managedFields`/conflicts under server-side apply.
- Verify webhook idempotence under repeated applies.
- Never alter immutable Pod fields directly just to prove a policy, as API validation may reject the request before/outside the intended rule.

### 20.5. Regression Tests on Kubernetes Upgrades

A Kubernetes/CSI/CNI/policy-engine upgrade can alter:

- API versions, validation/defaulting, and CEL type-checking.
- PSA PSS versions/requirements.
- Admission webhook matching/reinvocation behavior within documented semantics.
- Controller-generated Pod shapes.
- Token injection/ServiceAccount admission.
- Runtime restrictions preventing admitted Pods from starting.

Test against a matching staging cluster version, pin policy versions where appropriate, and prepare release notes/rollbacks. Never copy behavior from another cluster and assume parity.

## 21. Troubleshooting: Pinpointing the Failing Stage

### 21.1. Symptom Matrix

| Symptom | Likely Stage/Source | Safe Verification |
|---|---|---|
| `Unauthorized` on `kubectl apply` | Authentication/kubeconfig/token | Principal, issuer, expiry, endpoint; **never print tokens** |
| `Forbidden: cannot create pods` | RBAC/authorization | `kubectl auth can-i` and namespace RoleBindings |
| `admission webhook denied the request` | Validating webhook denied | Policy name, status/message, object field, owner |
| `failed calling webhook` | HTTPS/network/TLS/endpoint/timeout | Webhook name, service/endpoints, CA/cert, timeout |
| `context deadline exceeded` in webhook call | Timeout/latency/availability | p95/p99, service load, dependency timeouts |
| `x509: certificate ...` | TLS trust/SAN/expiry mismatch | CA bundle, cert lifecycle, service DNS name |
| `no endpoints available for service` | Webhook Service/Pods unready | EndpointSlice, readiness, deployment status |
| `no matches for kind` | Missing API version/schema/CRD | Kubernetes version, CRDs, discovery |
| `unknown field` or `Invalid value` | Schema/object validation | YAML schema, resource version, field placement |
| `exceeded quota` | ResourceQuota | Quota usage/limits, namespace owner |
| `violates PodSecurity` | PSA/PSS mode & version | Namespace labels, Pod/sidecar `securityContext` |
| CEL expression evaluation error | VAP expression/schema/missing field | Policy/binding version, type checking, `failPolicy` |
| CREATE Deployment succeeds, no Pods | Pod CREATE denied or reconcile/scheduler fail | Deployment conditions, ReplicaSet events, Pod admission |
| Pod Running with unapproved image registry | Policy matcher/bypass/gap or rewritten image | Inspect actual image digest, webhook rules, namespace labels |
| Mutating webhook adds two sidecars | Non-idempotent/reinvocation conflict | Admitted Pod, sanitized webhook logs, JSONPatch |
| `--dry-run=client` passes yet server denies | Client skips server admission | Server dry-run in sandbox, policy/namespace scope |
| `--dry-run=server` rejected as "dry-run unsupported" | Webhook `sideEffects`/version | Config review, server/provider behavior |
| Deny policy does not run in another namespace | `namespaceSelector`/Binding match | Labels, `matchResources`, exceptions |
| `failurePolicy: Ignore` webhook down while Pod created | Fail-open window | Audit resources created during outage and tighten grants |
| Pod rejected after webhook upgrade | Policy behavior/schema/CA version regression | Compare configs/versions, staged rollback |
| Existing Pod remains privileged after enabling PSA | Admission is not retroactive | Inventory/migration/approved rollout |
| `pods/exec` allowed despite strict Pod CREATE policy | CONNECT subresource/RBAC scope | RBAC for `pods/exec`, webhook matching, runtime controls |
| Static Pod created from node manifest bypasses policy | Kubelet static Pod path | Node/admin controls, static Pod audit, runtime |
| `ImagePullBackOff` after Pod admitted | Runtime registry/auth/network | Kubelet events, `imagePullSecrets`, registry permissions |
| PVC mount timeout after Pod admitted | CSI/storage/runtime | CSI events, volume mapping, encryption/key IAM |

### 21.2. Using Response Messages to Separate Layers

On error:

1. **Did the client reach the API server?** Check DNS/TLS/network before auth.
2. **Did AuthN succeed?** Caller/SA/kubeconfig.
3. **Does RBAC permit the exact GVR/operation/namespace?**
4. **Did a specific admission controller reject it?** Message/webhook name/policy ID/PSA version.
5. **Was it a webhook call error or an explicit denial?** `Fail/Ignore` governs call errors only.
6. **Schema/storage conflict?** Invalid field, immutable field, `resourceVersion` conflict.
7. **If persisted, what happened in controller/scheduler/kubelet?**

Never conclude from HTTP status codes alone: implementations and errors may be wrapped as `Forbidden`, `InternalError`, or other messages depending on API server/version/proxy. Read the **message and request context**.

### 21.3. Inspecting Metadata Without Secrets/Tokens

In a sandbox with read access:

```bash
# Checks current permissions only; does not modify RoleBindings.
kubectl auth can-i create pods -n admission-lab

# Inspect conditions of a specific deployment and workload state.
kubectl get deployment DEPLOYMENT_NAME -n admission-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.status.conditions}{"\n"}'

# Events may contain internal metadata; inspect within granted scope.
kubectl get events -n admission-lab --sort-by=.lastTimestamp
```

If permissions are insufficient, ask the platform owner for sanitized evidence. Never run `kubectl get secrets -A -o yaml` or dump full webhook `AdmissionReview` objects to debug policy.

### 21.4. Telemetry Sources

**API server** (depending on monitoring/exporter version):

- Admission webhook latency distribution by webhook name/operation if available.
- Admission webhook rejection/error counts.
- API request duration/error rates/response codes.
- Audit events with request user, GVR, namespace, decision/status.

**Webhook service:**

- HTTPS request availability, certificate expiry, readiness.
- `AdmissionReview` parse/validation errors.
- Policy evaluation latency, allow/deny decisions, policy revision.
- Reinvocation/idempotence anomalies.

**Controllers/Pods:**

- Deployment/ReplicaSet/Job conditions and Events.
- Controller retries/failed creations.
- Scheduler/node/runtime events post-admission.

Exact metric names (e.g., `apiserver_admission_webhook_admission_duration_seconds`) must be verified against the Kubernetes version/managed provider. Never hardcode a metric name and assume a missing metric proves no webhook exists.

### 21.5. Distinguishing Policy Denial from Webhook Outage

| Indicator | Valid Policy Denial | Webhook Call Error |
|---|---|---|
| Did HTTPS webhook return valid `AdmissionReview`? | Yes | No, or invalid response |
| `response.allowed` | `false` | No valid decision |
| Policy message | Present, names specific field/rule | TLS/timeout/connection/error |
| `failurePolicy: Ignore` | Does not convert explicit deny to allow | Can skip the call error |
| What needs fixing? | Manifest/justified policy exception | Endpoint, CA, TLS, timeout, HA, network |

Never "fix" a network error by altering `hostNetwork`, and never "fix" a policy denial by raising timeouts or restarting the webhook server.

### 21.6. API Server Upgrades and Schema Errors

If a webhook registers `admissionReviewVersions: ["v1"]` yet the server returns a wrong response version or omits required fields, the API server treats it as an error. For VAP, CEL expressions referencing fields whose API version changed can fail evaluation. Therefore:

- Check the Kubernetes/webhook/chart compatibility matrix.
- Run integration tests on staging.
- Keep updated sample `AdmissionReview` v1 fixtures.
- Test API versions/CRD conversions and `matchPolicy`.
- Compare policy revisions/cert configs.
- Prepare rollback before cutover.

Never downgrade a cluster or drop production validation impulsively to bypass a schema error.

## 22. Incident Response: Admission Bypass, Unauthorized Change, or Outage

### 22.1. Distinct Incident Types

| Type | Example | Primary Risk |
|---|---|---|
| Policy bypass | Namespace label edited so webhook no longer matches | Privileged/unapproved workloads created |
| Webhook compromise | Attacker alters webhook server code or certificate | Maliciously allows/mutates per attacker intent |
| Webhook outage | TLS expired, Service endpoints unavailable | Deployments/upgrades disrupted if Fail |
| Fail-open window | Ignore during service downtime | Resources created unverified against critical policy |
| Mutation regression | Sidecar injection adds high privileges/token volumes | Expands blast radius and identity exposure |
| Policy misconfiguration | CEL Denies all or matches system namespaces | Outage of add-ons/controllers |
| Incomplete scope | Pod CREATE policy misses subresource/update | Certain paths left uncontrolled |
| Runtime compromise | Container hit by RCE post-admission | Admission does not detect runtime behavior |

### 22.2. 10-Step Runbook

1. **Detect:** Audit webhook config changes, policy violations, API errors, deployment stalls, privileged Pods, or drift.
2. **Triage:** Confidentiality/integrity/availability; outage or unauthorized change?
3. **Scope:** Policy names, namespace labels, operations/GVR, admission controller, cluster version, timestamps/request IDs.
4. **Containment:** Restrict policy-change privileges, isolate affected workloads/namespaces; never delete production webhooks without review.
5. **Preserve evidence:** Git/IaC revisions, audit records, webhook decision metadata, cert hashes/IDs, redacted admitted Pod specs.
6. **Restore control path:** Rotate certs/recover service or roll back policy revision/binding with approval.
7. **Assess bypass window:** Find resources created/updated while the webhook failed open or label scope was altered.
8. **Remediate resources:** Review images/RBAC/Pod security/runtime; fix or replace workloads through change control.
9. **Verify:** Canary dry-runs allow/deny, health/latency metrics, controller rollouts, and resource drift.
10. **Postmortem:** Clarify root cause, dependency graph, missing tests, alert/ownership/exception expiry, and preventive controls.

### 22.3. If Namespace Labels Were Altered to Evade Policy

Investigate:

- Who holds `patch/update namespaces`?
- What changed from `restricted` to another level, and when?
- Is any controller/automation periodically overwriting labels?
- Which new Pods, images, and SAs were created during the bypass window?
- Do those Pods have `privileged`, `hostPath`, `hostNetwork`, ServiceAccount tokens, or unfamiliar image registries?
- Do audit/controller logs confirm reads/writes?

Containment may include restoring labels with owner approval, reducing RBAC, and pausing compromised deployment paths. **Restoring the label alone does not evict Pods created during the bypass window**; run inventory and remediation.

### 22.4. If the Webhook Server Is Compromised

A compromised server can:

- Always return `allowed: true` for violating requests.
- Mutate Pods to inject credential volumes/privileged containers.
- Exfiltrate sensitive request metadata/objects if broadly matched.
- Deny requests en masse causing denial of service.

Actions:

1. Isolate/contain the webhook server and rotate credentials/certs per incident commander.
2. Safeguard API server continuity using approved recovery plans.
3. Compare webhook image digest, deployment configs, CA bundle, and policy revision against the approved baseline.
4. Review all resources admitted while the server was compromised.
5. Assess Secret exposure if the webhook matched Secret objects.
6. Reconcile unauthorized mutated Pods and investigate token exfiltration.

Never publish raw `AdmissionReview` payloads or raw Secrets in forensic reports.

### 22.5. Backfill Checks After Fail-Open

Suppose an image signature webhook used `Ignore` during an outage:

```text
Outage interval: T1 -> T2
Affected namespaces: production and staging
Affected operations: CREATE Pods
Evidence:
  API audit CREATE requests
  Deployment/ReplicaSet revisions
  Image digest/inventory
  Policy service health timeline
Action:
  Re-validate images against trusted provenance
  Identify untrusted Pods created in window
  Quarantine/rollout as approved, investigate access
```

You cannot simply "re-run admission on all existing Pods" with one flag; policy is not automatically retroactive. Use inventory/audit/controller reconciliation or admission policy tooling to re-evaluate within granted permissions and change control.

### 22.6. Never Wipe All Admission Security to Recover

A cluster-scoped command wiping admission configs can allow:

- App containers with privileged mode, `hostPath`, and unsigned images.
- Tenant namespaces losing guardrails.
- Broken auditing/sidecar injection/identity controls.
- Loss of traceability over which policies were removed and when.

Break-glass must have constrained scope, an approver, expiration, immutable audit, and a restoration plan—never "turn everything off to ship".

### 22.7. Secret-Free Incident Record Sample

```yaml
# DOCUMENTATION FIXTURE — not a real Kubernetes/incident API object.
incident_id: ADMISSION-LAB-IR-001
type: webhook-tls-outage
cluster: sandbox-cluster
webhook: pods.validate.example.invalid
policy_scope: "namespaces labeled admission-lab=enabled"
first_failure: "2026-12-14T09:00:00Z"
failure_policy: Fail
affected_actions:
  - CREATE-pods
  - UPDATE-pods
suspected_root_cause: expired-webhook-server-certificate
containment: approved-platform-recovery
evidence:
  - "sanitized-api-request-ids"
  - "webhook-service-health"
  - "certificate-expiration-metadata"
verification:
  - "dryrun-safe-pod-allowed"
  - "dryrun-hostnetwork-pod-denied"
  - "api-latency-returned-to-baseline"
owner: platform-security
status: investigating
```

All timestamps, endpoints, and statuses are **mock fixtures** and cannot serve as real incident evidence.

## 23. Fourteen Real-World Scenarios: Pinpointing Stage and Root Cause

### Scenario A — RBAC Denies Before Webhook Is Called

A developer gets `Forbidden: cannot create resource pods` and asks the security webhook to "allow an exception for this account".

**Analysis:** The authenticated user lacks `create pods`. Authorization terminates the request before admission; a validating webhook **cannot override an RBAC deny**.

**Resolution:** Review Role/RoleBinding and legitimate need per least privilege—never grant `cluster-admin`. If Pod creation is genuinely required, the authorization admin grants the exact verb/resource/namespace; Pod admission still inspects the spec afterward.

### Scenario B — Deployment Accepted, Yet Pods Denied

GitOps applies a Deployment cleanly; rollout stalls at 0 replicas. ReplicaSet events log Pods rejected due to `hostNetwork`.

**Analysis:** Deployment CREATE admission and Pod CREATE admission are **two separate requests**. A Pod-only webhook/CEL policy inspects Pods created by the ReplicaSet rather than necessarily blocking the Deployment template at apply time.

**Resolution:** Inspect ReplicaSet/Deployment conditions/events and the Pod template; add CI render+validate or controller-template policy if needed, while retaining Pod admission to guard all Pod creation paths.

### Scenario C — Sidecar Mutation Makes Pod Violate Restricted

The app Pod is non-privileged. A mutating webhook injects a sidecar with `privileged: true`; validating policy/PSA restricted rejects the Pod.

**Analysis:** Validators must inspect the **final mutated object**, including injected containers. A source linter inspecting only the app container misses this.

**Resolution:** Fix the sidecar injector to use a compliant `securityContext` or request a narrow exception if genuinely required; test admission with main/init/sidecar containers combined. Never downgrade `restricted` across the namespace.

### Scenario D — Expired Webhook TLS Breaks Rollouts

A critical webhook uses `failurePolicy: Fail`. Its certificate expires, and the API server reports `x509` errors on CREATE Pod.

**Analysis:** No valid webhook decision is returned because TLS handshakes fail; the API server handles the call error fail-closed. Existing Pods may keep running.

**Resolution:** Restore cert/CA/service trust through change control; add cert expiry metrics, HA, canary dry-runs, and audit failed requests. Never delete webhook configurations cluster-wide as a default workaround.

### Scenario E — Fail-Open Skips Policy While Webhook Is Down

An image signature validating webhook sets `failurePolicy: Ignore`. During a few minutes of downtime, Pods using un-allowlisted image digests are created.

**Analysis:** `Ignore` lets the API server continue when webhook calls fail; it **does not** mean images were actually verified. Other admission controls may still block.

**Resolution:** Identify the outage window and audit Pods/image digests created during it; inspect sources/signatures and replace non-compliant resources. Revisit HA/failure policy with the risk owner.

### Scenario F — Object Label Causes Webhook to Miss Match

A webhook inspects only Pods carrying `security.example.invalid/validate=true`. A tenant drops the label from their Pod manifest and escapes inspection.

**Analysis:** `objectSelector` reads labels from resources potentially controlled by the requester, creating an opt-out. That is a design flaw for mandatory security rules.

**Resolution:** Use governed namespace/identity scopes, protect policy labels, and never trust unvalidated user opt-ins. Add negative tests with the label omitted.

### Scenario G — Namespace Label Altered to Evade Admission

An actor holding `update namespaces` removes `admission-lab=enabled`; the webhook stops being invoked for Pods in that namespace.

**Analysis:** Scope labels are security-control inputs that can be tampered with unless protected by authorization/admission/auditing.

**Resolution:** Restrict namespace label edit permissions, monitor changes, inspect creations during the bypass window, restore the baseline, and review owner exceptions.

### Scenario H — CEL Policy Exists Without a Binding

`kubectl get validatingadmissionpolicies` shows a policy banning `hostNetwork`, yet `hostNetwork` Pods still get created in the sandbox.

**Analysis:** The policy may lack a binding, the Binding may use `Warn`/`Audit`, the namespace selector may not match, operations may miss, or another cause applies. **Policy definition alone does not enforce.**

**Resolution:** Inspect Policy/Binding, `validationActions`, `matchResources`, Kubernetes version, and actual admitted Pods. Do not edit cluster-scoped objects in the lab.

### Scenario I — Pod Security Admission Set to `warn` Only

A namespace has `pod-security.kubernetes.io/warn=restricted` without corresponding `enforce=restricted`. Developers see a warning and the Pod is still created.

**Analysis:** `warn` informs; it does not reject requests on its own. Another admission controller might deny, but never infer blocking from a warning.

**Resolution:** Measure warning coverage, fix workloads/sidecars, roll out `enforce` with owner approval, pinned policy versions, and appropriate system exceptions.

### Scenario J — Client Dry-Run Passes, Server Dry-Run Fails

`kubectl create --dry-run=client` reports no error; `--dry-run=server` is rejected by PSA or a validating webhook.

**Analysis:** Client dry-run does not pass through real API server authentication/authorization/admission. Server dry-run runs applicable server steps without persisting the resource.

**Resolution:** Read the sanitized policy error, verify namespace/SA/fields, and fix the manifest. Never claim client validation proves compliance.

### Scenario K — Sidecar Injected Twice

A mutating webhook unconditionally appends a sidecar on every call. After platform webhook-chain/reinvocation changes, Pods get duplicate container names/volume conflicts and fail API validation.

**Analysis:** Non-idempotent mutator assuming "called exactly once". Mutation ordering must never be treated as a rigid contract.

**Resolution:** Check whether the container/volume already exists before issuing JSONPatch, manage ownership of injected fields, and test repeated mutations plus final validation. Roll back the mutator version if needed.

### Scenario L — Existing Privileged Pods Keep Running After Policy Rollout

Security turns on PSA restricted today; privileged Pods from last week are not deleted.

**Analysis:** Admission applies to new requests and does not retroactively restart/terminate Pods. Controllers may later be blocked from creating replacement Pods if old templates remain.

**Resolution:** Inventory/approve exceptions/remediate legacy workloads, test new Pods, and roll out safely—never treat admission policy as an automatic cleanup daemon.

### Scenario M — Static Pod Skips Pod CREATE Admission

An admin with node access drops a manifest into kubelet's static Pod path. The workload runs even though namespace admission policy forbids that configuration.

**Analysis:** Static Pods are managed by kubelet from the host and **do not require a normal Pod CREATE API call to run**, so Pod CREATE admission is not a boundary against node admins. Mirror Pods on the API do not change that fact.

**Resolution:** Host access controls, kubelet/static Pod directory protection, node security monitoring, RBAC/OS permissions, and node governance policies. Never claim admission blocks host-root actions.

### Scenario N — Policy Matches Pod CREATE Yet Misses Subresources

An organization registers a webhook only on `pods`/`CREATE` and claims all code execution paths are controlled. Developers hold `pods/exec` or `pods/ephemeralcontainers` permissions.

**Analysis:** Pod CREATE admission does not automatically cover CONNECT/UPDATE subresources. Exec/ephemeral containers and runtime access must be reviewed separately per API semantics.

**Resolution:** Restrict subresource RBAC, audit, apply PSA/admission matching aligned with the threat model, and inspect actual runtime state. Never treat a passing Pod spec as "nobody can execute extra code".

## 24. Fifteen Self-Assessment Exercises

### Exercise 1 — Diagram the Three-Layer Request Flow

A CI pipeline runs `kubectl apply -f deployment.yaml`. Diagram the flow:

- User identity/authentication.
- RBAC authorization.
- Mutating/validating admission.
- API validation and persistence.
- Deployment/ReplicaSet controller creating Pods.
- Scheduler/kubelet/runtime running containers.

Clearly mark the **two distinct admission requests** for the Deployment and its child Pods.

### Exercise 2 — Classify 401, 403, Policy Deny, and Image Pull

For error messages "unauthorized", "user cannot create pods", "admission webhook denied", and "ImagePullBackOff", identify the responsible layer, who owns the fix, and changes you must **not** attempt (such as granting `cluster-admin` to fix image pulls).

### Exercise 3 — Distinguish Mutating and Validating

A security requirement calls for:

1. Auto-adding an owner label.
2. Blocking privileged containers.
3. Blocking un-allowlisted image registries.
4. Warning if an operational annotation is missing.

Classify the suitable controls, when webhooks/CEL/CI are needed, and why validating policies must inspect the final mutated Pod.

### Exercise 4 — Review `AdmissionReview` Responses

One webhook returns `allowed: false` with a `response.uid` different from `request.uid`; another returns `allowed: true` with an invalid JSONPatch `patchType`.

Explain why responses must match requests and be well-formed; predict error handling per `failurePolicy`, auditing, and debugging steps without printing raw secrets.

### Exercise 5 — Design Webhook Match Rules

Write a rule (on paper) matching only:

- `CREATE`/`UPDATE` Pods in namespaces carrying a `managed` label.
- Core API `v1`.
- Namespaced scope.

Explain what **does not match**: Deployments, GET Secrets, `pods/exec`, unlabeled namespaces. Explain how to supplement with CI template checks.

### Exercise 6 — `objectSelector` Bypass

A security webhook opts in when a Pod carries `validate=true`. A developer omits the label and creates a Pod.

Design scope controls preventing tenant self-opt-out, govern namespace label permissions, and specify negative tests to add.

### Exercise 7 — Native `ValidatingAdmissionPolicy`/CEL

Using sample policy `lab-deny-host-network`:

1. Explain `matchConstraints` and `validations.expression`.
2. Explain why a Binding is required.
3. Compare `Deny`/`Warn`/`Audit`.
4. Predict outcomes for `hostNetwork=true` Pods in labeled vs. unlabeled namespaces.
5. State limitations when trying to verify image signatures with CEL.

### Exercise 8 — Pod Security Admission

A namespace sets `warn=restricted`, `audit=restricted`, and `enforce=baseline`. Explain the three modes, behavior for a Pod violating Restricted yet passing Baseline, risks of raising `enforce` too quickly, and why PSS versions should be pinned/checked.

### Exercise 9 — `failurePolicy` and Availability

Given two webhooks:

- Webhook A verifying critical image signatures.
- Webhook B adding optional telemetry labels.

Propose Fail/Ignore, timeouts, replicas, readiness, TLS rotation, break-glass, metrics, and business/security justification for each choice.

### Exercise 10 — Dry-Run

Explain the difference between `--dry-run=client` and `--dry-run=server`. If both pass, is the Pod guaranteed to run? Why must webhooks declare dry-run `sideEffects` honestly?

### Exercise 11 — Mutating Sidecars and Credential Injection

Source Pod sets `automountServiceAccountToken: false`; post-admission it has a sidecar and a projected token volume.

Create a review checklist covering volume source, token audience, TTL, which container mounts it, RBAC/cloud workload identity, and validating policy scope. Do not read tokens.

### Exercise 12 — Controller Reconciliation and Policy Errors

A Deployment object exists with zero new Pods. List inspection steps across Deployment/ReplicaSet conditions, Pod CREATE admission, quotas, PSA, webhook call errors, scheduler, and image pulls to isolate the exact stage.

### Exercise 13 — Python Lab

Run `admission_flow_lab.py` on a dedicated lab machine or trace manually:

1. Why are there 10 cases and why do all assertions pass?
2. Why does the `deployment` case miss the Pods CREATE policy?
3. Update the matcher to cover UPDATE and update expected outcomes.
4. Change `failure_policy` from Fail to Ignore and distinguish call errors from explicit denials.
5. List 5 real Kubernetes behaviors that the simulator does **not** reproduce.

### Exercise 14 — Tabletop Webhook Outage

Write an investigation timeline when an expired webhook CA/cert breaks API writes. Distinguish endpoint restoration, break-glass, and resource backfilling after fail-open. Require an approval decision and 5 verification conditions before closing the incident.

### Exercise 15 — Pre-Production Security Review

A system includes a frontend Deployment, controller, CronJob, privileged CSI node agent, PSA Baseline/Restricted, and an image signature webhook. Produce:

- Identity/RBAC/namespace scope.
- Separate checks for Pods vs. controller templates.
- Policy matrix across mutating/validating/PSA/CEL/CI/runtime.
- Justified Fail/Ignore choices with HA/cert plans.
- Exceptions with owners, approvers, and expiry.
- Checks for TLS/`AdmissionReview`/selectors/subresource coverage.
- Positive/negative/dry-run test suite.
- Runbooks for webhook downtime or denied Pod creation.
- Criteria for `PASS_CONFIG`, `PASS_ADMISSION`, and `PASS_OPERATIONAL` evidence.

**Grading Criteria:** Never treat admission as a substitute for RBAC/runtime; never treat Deployment accepted as Pod running; never apply cluster-scoped webhooks in production just to test a rule.

## 25. Design, Operations, and Approval Checklist

Apply this checklist per **policy, webhook, namespace scope, and workload class**. "Not applicable" requires justification; "UNKNOWN" never counts as PASS. Separate stages `CONFIG` → `ADMISSION` → `OPERATIONAL`.

### 25.1. Threat Model and Ownership

- [ ] Policy owner, approver, and webhook/control-plane operators identified.
- [ ] Data/workloads classified: standard app, controller, CSI/CNI, system component, or exception.
- [ ] Protected controls stated: privileges, host access, identity tokens, image trust, quotas, resource usage.
- [ ] Threat paths mapped: GitOps, direct Kubernetes API, host/static Pods, or runtime compromise.
- [ ] Identified who can modify Namespace labels, webhook configs, VAP bindings, and policy engine deployments.
- [ ] Admission is not the sole guardrail; RBAC, runtime/host hardening, and auditing exist.
- [ ] Downtime/false-deny/false-allow impacts assessed.
- [ ] Compensating controls exist for exceptions and paths bypassing admission.

### 25.2. Kubernetes API Request Lifecycle

- [ ] Distinguished authentication, authorization, admission, schema validation, and persistence.
- [ ] Reviewers understand admission cannot override an RBAC deny.
- [ ] Controller-generated Pods are separate requests and Pod admission is tested.
- [ ] Both source templates and final admitted Pods are evaluated where needed.
- [ ] Existing resources are not assumed to be retroactively fixed after policy rollout.
- [ ] Static Pods/host changes and API read requests are protected by other controls.
- [ ] All needed operations enumerated: CREATE, UPDATE, DELETE, CONNECT, subresources.
- [ ] `kubectl apply` success is not equated with containers Running/Healthy.

### 25.3. Mutating Admission

- [ ] Mutator has clear intent and edits the fewest fields necessary.
- [ ] JSONPatches are valid and idempotent, avoiding duplicate sidecars/volumes on reinvocation.
- [ ] Tested reinvocation/multi-webhook interactions.
- [ ] No persistent/external side effects when declaring `sideEffects: None`.
- [ ] Webhook-added labels/annotations have owners and do not arbitrarily overwrite user data.
- [ ] Injected containers/volumes/identity tokens are security-classified.
- [ ] Mutations and validations do not conflict; final object is inspected.
- [ ] Policy never relies on absolute webhook ordering.

### 25.4. Validating Admission and CEL

- [ ] Rules check exact GVR/API versions/resources/subresources/operations.
- [ ] Namespace/object selectors prevent tenants from bypassing mandatory policies.
- [ ] `matchPolicy`/version conversions tested.
- [ ] `matchConditions`, if used, tested for missing fields/errors.
- [ ] `ValidatingAdmissionPolicy` paired with a Binding of proper scope and action.
- [ ] `Deny`/`Warn`/`Audit` matched to the appropriate rollout stage.
- [ ] CEL schema/type expressions tested against target Kubernetes version.
- [ ] Policy does not require external lookups unsupported by native CEL.
- [ ] Sidecars/ephemeral container cases tested where covered by policy scope.
- [ ] Unit/integration tests cover allow, deny, Warn/Audit, and unavailable dependencies.

### 25.5. Pod Security Admission (PSA)

- [ ] Namespaces define `enforce`/`warn`/`audit` aligned with workload risk.
- [ ] PSS versions documented/pinned or `latest` used deliberately.
- [ ] Cluster/system namespaces have exceptions strictly per approved need.
- [ ] Sidecars/init containers and Pod templates meet the selected profile.
- [ ] Staging warn/audit reviewed before production enforce.
- [ ] Existing privileged Pods and rolling replacements inventoried.
- [ ] PSA is never cited as proof of "signed images", "safe RBAC", or "encrypted storage".
- [ ] Rollout failure modes reviewed for Deployments/StatefulSets/Jobs/CronJobs.

### 25.6. Webhook Configuration and HTTPS Service

- [ ] `WebhookConfiguration` is version-controlled, reviewed, and editable only by platform/security owners.
- [ ] `AdmissionReview` versions match the API server.
- [ ] Service/DNS/port/path/EndpointSlice and API server connectivity verified.
- [ ] TLS cert SAN/expiry/CA bundle valid; rotation automation/alerts configured.
- [ ] Webhook server has HA/capacity/topology spread/readiness matching SLO.
- [ ] Timeout budget kept low; p95/p99 latency and errors monitored.
- [ ] `failurePolicy` chosen per threat model rather than copying `Ignore` for ease.
- [ ] Narrow self-dependency/bootstrap exemptions applied when required.
- [ ] Dry-run semantics and `sideEffects` declared honestly.
- [ ] `AdmissionReview` logs exclude Secrets, tokens, kubeconfigs, private keys, and sensitive raw objects.
- [ ] Webhook endpoint/service account and network posture hardened.
- [ ] Rollback/cert recovery/break-glass rehearsed in staging.

### 25.7. Scope and Multi-Tenancy

- [ ] Namespace label ownership controlled; users cannot self-opt-out of policies.
- [ ] Object selectors avoid user-chosen opt-in labels for mandatory security gates.
- [ ] Baselines cover new namespaces, unlabeled namespaces, and new API groups.
- [ ] Resource rules do not omit needed CREATE/UPDATE/subresource paths.
- [ ] Never blindly exempt all `system:*`/`kube-*` users/namespaces.
- [ ] PodSecurity policies and custom webhooks do not introduce conflicting requirements.
- [ ] Both GitOps and direct API requests are properly evaluated.
- [ ] Tenants cannot create/edit webhooks/policies/bindings or alter scope labels.
- [ ] Exceptions specify owner, resource/SA/namespace scope, approval, expiry, and audit.

### 25.8. CI/CD and Software Supply Chain

- [ ] Image builds include SCA/CVE scanning, SBOMs, and vulnerability remediation workflows.
- [ ] Image digest/provenance/signature policies defined per data/risk class.
- [ ] CI renders Helm/Kustomize with production values and scans Pod templates.
- [ ] Remote webhooks are not relied upon to replace the entire build security pipeline.
- [ ] Static schema/type validation runs before apply.
- [ ] API server admission guards direct API paths bypassing GitOps.
- [ ] External image attestation policies address cache/timeout/revocation.
- [ ] Policies cover ServiceAccount RBAC, secrets, volumes, host privileges, and registries.
- [ ] Post-admission/runtime verification catches sidecar injection or drift.

### 25.9. Safe Testing

- [ ] Labs use fixtures/digest placeholders clearly marked non-production.
- [ ] Offline unit simulations are not misrepresented as real Kubernetes results.
- [ ] Client dry-runs are not counted as server admission tests.
- [ ] Server dry-runs run only in sandboxes with approved permissions and reviewed webhook side effects.
- [ ] Never apply cluster-scoped WebhookConfigurations/VAPs just to test logic.
- [ ] Positive and negative tests cover allow/deny/scope/sidecars/reinvocation.
- [ ] Webhook timeouts/invalid certs and Fail/Ignore tested via tabletop or approved sandbox without breaking production.
- [ ] Tests never print ServiceAccount tokens, Secrets, Auth headers, or private keys.
- [ ] Runtime/Deployment conditions checked separately after admission.
- [ ] QA records Kubernetes/API/versions/namespace selectors and evidence limits.

### 25.10. Monitoring, Incident, Disaster Recovery

- [ ] Admission latency/error/rejection metrics have baselines and alerts.
- [ ] Webhook service/CA cert/Endpoint readiness monitored.
- [ ] Audit trails capture changes to webhook configs, policies/bindings, and namespace labels.
- [ ] Drift detection monitors namespaces/resources losing coverage.
- [ ] Fail-open windows have logs/audits and image/spec backfill check procedures.
- [ ] Fail-closed outages have restoration runbooks and approved/time-bound break-glass.
- [ ] Pre-existing non-compliant resources inventoried/migrated separately.
- [ ] Controller retries/rollout failures correlated with admission errors.
- [ ] Backups/versioned manifests and owner-governed rollback procedures exist.
- [ ] Secrets and `AdmissionReview` payloads inside observability pipelines are protected.

### 25.11. Release Decision

| Verdict | Criteria | Action |
|---|---|---|
| **BLOCK** | Clear policy bypass, privilege elevation, invalid webhook TLS, mandatory checker failing open against risk decision | Halt rollout and remediate first |
| **NEEDS_REVIEW** | Unknown binding/action/scope, missing webhook SLO, or sidecars/subresources untested | Require owner and evidence |
| **CONDITIONAL_APPROVAL** | Narrow exception with owner/approver/expiry, compensating controls, and monitoring | Constrained release under change control |
| **PASS_CONFIG** | YAML/Helm/Kustomize, policies/bindings, RBAC, and TLS manifests reviewed | Proceed to admission testing |
| **PASS_ADMISSION** | Positive/negative server-side tests, mutation, denial/scope, and availability pass | Proceed to runtime/controller tests |
| **PASS_OPERATIONAL** | Pods healthy, rollback/incident/monitoring/supply-chain controls verified | Approve deployment per workflow |

**Do not equate** `PASS_CONFIG` with `PASS_OPERATIONAL`. Creating a policy without binding/matching or running a healthy webhook without negative tests is insufficient proof of enforcement.

## 26. Frequently Asked Questions

**1. Where does an admission controller sit in the Kubernetes flow?**

In the API server request-processing path, after applicable authentication and authorization, before resource changes are persisted. It does not run inside containers.

**2. How does an admission controller differ from RBAC?**

RBAC decides which verbs/resources an identity may call; admission validates/adjusts the contents of permitted requests. Admission cannot override an RBAC deny.

**3. Does admission apply to `kubectl get` and `kubectl list`?**

Normally no; GET/LIST/WATCH are governed primarily by authentication/authorization. Admission rules target operations such as CREATE/UPDATE/DELETE/CONNECT and applicable subresources.

**4. Does CREATE Deployment succeeding prove child Pods comply with policy?**

No. Pods created by controllers are separate requests and can be rejected by Pod admission or fail in the scheduler/runtime.

**5. How do mutating and validating differ?**

Mutating admission can edit objects (defaults/sidecars/labels); validating admission returns allow/deny/warn/audit without mutating objects during the validation phase.

**6. Is ordering across multiple mutating webhooks strictly guaranteed?**

Do not rely on hardcoded ordering. Write idempotent mutators and validating rules inspecting the final object, and test reinvocation where applicable.

**7. Does `reinvocationPolicy: IfNeeded` invoke a webhook exactly twice?**

There is no fixed invocation count guarantee. It permits reinvocation under API-server-defined conditions; code must be safe if called again.

**8. What does `AdmissionReview` contain?**

Request UID, operation, resource/kind, namespace/name, `userInfo`, `object`/`oldObject`/`dryRun`, and additional metadata; the response carries matching UID, `allowed`/status, and mutation patches if mutating.

**9. Should the entire `AdmissionReview` be logged?**

No. It can contain `Secret.data`, env literals, or sensitive metadata. Log only needed audit fields with strict redaction.

**10. Can a validating webhook edit an image reference via JSONPatch?**

Not in the validating phase. Mutation belongs to mutating webhooks; validating webhooks only allow/reject. Arbitrarily rewriting image digests also breaks trust/provenance.

**11. What is `ValidatingAdmissionPolicy`?**

A Kubernetes API using CEL to validate resources inside the API server without running a separate HTTPS webhook for straightforward rules. Requires a Binding/`validationActions`/match scope to enforce.

**12. What if a VAP policy exists without a Binding?**

The policy definition exists yet is not bound to any requests. Never treat `kubectl get` showing the policy object as enforcement evidence.

**13. Are `Deny`/`Warn`/`Audit` in a VAP Binding different from PSA modes?**

They are actions on a VAP Binding; PSA also uses `enforce`/`warn`/`audit` namespace labels, which is a separate mechanism. Check the exact policy owner/type and behavior.

**14. Can CEL directly query a registry CVE database?**

Not directly. Use supply-chain CI scanning and an appropriate provider/webhook integration when policy depends on external evidence.

**15. Does Pod Security Admission forbid unsigned images automatically?**

No. PSA checks Pod specs against PSS profiles; image signing/provenance require separate controls.

**16. Does PSA `warn` block Pods?**

Not solely from the warning. `enforce` or another control may deny; `warn` gives feedback and `audit` logs records.

**17. If PSA restricted is enabled, are existing privileged Pods deleted?**

Not automatically. Existing resources must be audited/remediated separately; replacements/new requests can be denied.

**18. What resource registers a webhook?**

`MutatingWebhookConfiguration` or `ValidatingWebhookConfiguration` (cluster-scoped), pointing to an HTTPS service/URL and match rules.

**19. Does `failurePolicy: Ignore` ignore `allowed: false` too?**

No. It handles applicable webhook call/evaluation errors; a valid explicit denial still rejects the request.

**20. Is `failurePolicy: Fail` always better?**

Not unconditionally. It fails closed, yet can cause deployment outages if the webhook goes down. Balance threat model, HA, timeouts, bootstrap, and recovery.

**21. Is a larger `timeoutSeconds` always safer?**

No. Long timeouts stall API writes and amplify outages. Pick bounded latency, measure SLOs, and optimize webhooks/external calls.

**22. Why does the API server need `caBundle` for a webhook?**

To verify the TLS server identity/trust chain of the HTTPS webhook endpoint. Wrong CA/SAN/expiry breaks webhook calls.

**23. What does `sideEffects: None` mean?**

The webhook declares it produces no side effects, vital for dry-run and correctness. Never declare `None` if it modifies external systems.

**24. How do `--dry-run=client` and `--dry-run=server` differ?**

Client dry-run does not invoke API server admission; server dry-run executes server processing per permissions and applicable admission without persisting the resource.

**25. Does a passing server dry-run guarantee containers will run?**

No. Scheduler, node resources, image pull, CNI, CSI, app startup, and runtime policies can still fail afterward.

**26. Can `namespaceSelector` be bypassed?**

Risk arises if tenants can modify labels determining scope. Restrict `update namespaces` and protect/audit labels.

**27. Can `objectSelector` weaken security policy?**

Yes. If an opt-in Pod label is user-controlled, requesters can omit it. Never use requester-controlled opt-ins for mandatory policies.

**28. Does `matchPolicy: Equivalent` match all resources automatically?**

No. It handles equivalent API versions/resources; it does not expand from Pod to Deployment or across arbitrary subresources.

**29. Does admission automatically protect `pods/exec` or `pods/ephemeralcontainers`?**

Not from a `CREATE pods` rule alone. Review RBAC and exact operations/subresource matching, PSA, and runtime controls per API semantics.

**30. Can webhook downtime stall Deployment rollouts even though the Deployment exists?**

Yes. The controller must CREATE new Pods via the API; if Pod admission fails closed, the stored Deployment stays intact while replicas fail to spin up.

**31. Do Static Pods go through Pod CREATE admission?**

Kubelet creates static Pods from host manifests; they do not require an API Pod CREATE call to run. Node access/OS hardening must guard that path.

**32. Should one webhook match all resources?**

No, unless backed by explicit design and monitoring. Overly broad matching raises latency, exposure to sensitive payloads, and outage blast radius.

**33. Why can CI schema validation pass while admission denies the Pod?**

CI may lack knowledge of namespace labels, PSA/profiles, live webhooks, quotas, RBAC, or final mutations. CI and API admission are distinct layers.

**34. If a mutating webhook adds a privileged sidecar, what blocks it?**

PodSecurity, VAP/CEL, or validating webhooks inspecting the final object per scope/policy. CI should also test injectors/templates.

**35. Can `cluster-admin` bypass admission denials?**

RBAC `cluster-admin` does not bypass API server validating admission; granting `cluster-admin` also increases risk. Fix the policy violation or use a justified exception instead of escalating privileges needlessly.

**36. Does a "Running" Pod prove the image is safe?**

No. It reflects only runtime status; image scans/signatures, SBOMs, runtime access, and vulnerability remediation require separate evidence.

**37. When a policy errors, should we quickly delete the webhook config?**

Not by default. Separate outage from denial, restore service/TLS, or roll back a narrow scope with approval; deleting the whole config opens bypasses.

**38. Should both Pod templates and actual Pods be inspected?**

Yes. Rendered templates catch issues pre-deploy; actual admitted Pods reveal mutations/defaults and final containers/volumes.

**39. Does a healthy webhook prove namespaces are protected?**

No. Verify match rules, namespace/object selectors, policy bindings, operations, versions, and negative tests in the right scope.

**40. When is admission control considered operationally ready?**

When policy coverage/identities/selectors are accurate, mutations/validations pass positive/negative tests, TLS/HA/failure modes meet SLOs, rollback/auditing work, and workloads/runtime are verified separately.

## 27. Official References and Glossary

Use the following sources to verify exact behavior for your **Kubernetes minor version, distribution, API server flags, admission plugin settings, and policy engine version**. In production, consult official documentation matching your **running cluster**, rather than extrapolating from illustrative manifests here.

### 27.1. Kubernetes Request Lifecycle and Admission

- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission concepts, built-in plugins, and request processing flow.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): Mutating/Validating webhook configurations, `AdmissionReview`, matching, `failurePolicy`, `sideEffects`, reinvocation, and operational notes.
- [Kubernetes — API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/): REST API operations, resources, `resourceVersion`, dry-run, and object persistence/retrieval concepts.
- [Kubernetes — API Reference](https://kubernetes.io/docs/reference/kubernetes-api/): verifying exact fields/schemas for the current Kubernetes version.
- [Kubernetes — Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/): user and ServiceAccount identities in API requests.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authorization decisions preceding admission.
- [Kubernetes — Using RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/RoleBinding/ClusterRole and verbs/subresources.

### 27.2. ValidatingAdmissionPolicy, CEL, and Pod Security

- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): native CEL policies, Bindings, `matchConstraints`, actions, and rollouts.
- [Kubernetes — CEL in Kubernetes](https://kubernetes.io/docs/reference/using-api/cel/): semantics, type-checking/expressions in API machinery.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace labels and `enforce`/`warn`/`audit`.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): versioned Privileged/Baseline/Restricted requirements.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Pod/container runtime `securityContext`, capabilities/seccomp/privilege escalation.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity admission and token volume implications.
- [Kubernetes — Audit Logging](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit policy, stages, privacy, and data protection.

### 27.3. Controllers, Namespace Resources, and Dry-Run

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): desired-vs-actual reconciliation and rollout conditions.
- [Kubernetes — ReplicaSets](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/): controller creating Pods and `FailedCreate` errors.
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/): Pod creation for batch workloads.
- [Kubernetes — CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): templates creating Jobs/Pods on schedule.
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): namespace lifecycle and labeling.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/): defaulting and resource constraints.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): admission quota checks.
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/): field management, patch/apply semantics.
- [Kubernetes — Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/): kubelet-managed Pods outside the usual Pod CREATE admission path.

### 27.4. Policy Engines and Container Software Supply Chain

- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy evaluation concepts and Rego; verify specific Kubernetes integration before deploying.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): constraints, templates, and validating admission integration.
- [Kyverno](https://kyverno.io/docs/): Kubernetes policy-as-code, validation/mutation/reporting, and exceptions by version.
- [SLSA](https://slsa.dev/): supply-chain integrity and provenance levels.
- [Sigstore](https://docs.sigstore.dev/): signatures, verification, and software supply-chain ecosystem.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/runtime/orchestrator risks and defense-in-depth.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Kubernetes workload/admission/RBAC security review.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): control-plane/node security configuration baseline.

### 27.5. Glossary

| Term | Definition Used in This Lesson |
|---|---|
| **API server** | REST/API gateway handling requests to the Kubernetes cluster |
| **Authentication/AuthN** | Determining the caller's identity |
| **Authorization/AuthZ** | Deciding whether the identity may perform a verb/resource action |
| **Admission** | Controlling authorized requests before resource changes are persisted |
| **Mutating admission** | Can add/modify fields on the resource request |
| **Validating admission** | Checks policy to allow/deny/warn/audit |
| **Built-in controller** | Admission plugin built into the API server, e.g., PodSecurity/ResourceQuota |
| **Admission webhook** | HTTPS service receiving `AdmissionReview` and returning decisions/patches |
| **AdmissionReview** | Admission request/response protocol between API server and webhook |
| **JSONPatch** | Patch format for mutating webhook responses |
| **CEL** | Common Expression Language used in Kubernetes policy/expression checks |
| **ValidatingAdmissionPolicy** | Native Kubernetes validation policy definition |
| **ValidatingAdmissionPolicyBinding** | Binds policy to scope and validation actions |
| **PSS** | Pod Security Standards: Privileged, Baseline, Restricted |
| **PSA** | Pod Security Admission: enforce/warn/audit per PSS |
| **GVR** | Group/Version/Resource in the Kubernetes API |
| **Subresource** | Child API endpoint such as `pods/exec` or `pods/ephemeralcontainers` |
| **matchPolicy** | How webhooks match Exact or Equivalent resources/versions |
| **namespaceSelector** | Filters requests by namespace labels |
| **objectSelector** | Filters by object labels; risk of requester opt-out |
| **failurePolicy** | Behavior when a webhook call/evaluation errors: Fail or Ignore |
| **sideEffects** | Declares whether a webhook produces side effects, crucial for dry-run |
| **reinvocationPolicy** | Configures re-calling a mutating webhook when needed per semantics |
| **Dry-run client** | Client-side preview; does not prove server admission |
| **Dry-run server** | API server processes applicable request steps without persisting the resource |
| **Reconciliation** | Controller asynchronously converging actual state to desired state |
| **Fail-open** | Letting requests proceed when policy checks are unavailable per configured behavior |
| **Fail-closed** | Rejecting requests when policy checks cannot complete per configured behavior |
| **Break-glass** | Scoped, audited, approved emergency handling procedure |

### 27.6. Sample Policy Review Form

```yaml
# DOCUMENTATION FIXTURE — not a Kubernetes resource.
policy_id: ADMISSION-LAB-HOST-NET-001
intent: "deny-host-network-for-standard-workloads"
owner: platform-security
kubernetes_version: "VERIFY_FOR_TARGET_CLUSTER"
resource_scope:
  group: core
  version: v1
  resource: pods
  operations: [CREATE, UPDATE]
  namespaces: "managed-by-platform-label"
mechanism:
  kind: ValidatingAdmissionPolicy
  expression: "!object.spec.hostNetwork"
  binding_action: Deny
  failure_policy: Fail
identity_controls:
  policy_admins: restricted
  namespace_label_owners: restricted
verification:
  positive: "safe-pod-server-dryrun"
  negative: "host-network-pod-server-dryrun"
  mutation_check: "all-admitted-containers"
  controller_check: "deployment-generates-compliant-pod"
  scope_check: "namespace-label-and-subresource-matrix"
availability:
  latency_budget: "per-cluster-slo"
  break_glass: "approved-procedure"
exceptions:
  owner_and_expiry_required: true
status: NEEDS_RUNTIME_VERIFICATION
```

**This is solely an evidence template:** Do not assume the policy is deployed or verified on any cluster. Real records must include policy revision, cluster/version, scope, audit references, expected failure modes, and positive/negative test outcomes.

## Summary

**An admission controller is the checkpoint positioned squarely between "someone requesting a Kubernetes resource change" and "the state accepted by the API server".** Client requests must pass authentication, authorization, and applicable admission/validation steps before persistence; only afterward do controllers, the scheduler, kubelet, and runtime bring workloads into execution. Therefore, **a created Deployment does not guarantee created Pods**, and **an admitted Pod does not guarantee a safe or healthy container**.

Kubernetes provides multiple admission layers: built-in controllers like `ServiceAccount`, `LimitRanger`, `ResourceQuota`, and `PodSecurity`; dynamic mutating/validating HTTPS webhooks via `AdmissionReview`; and `ValidatingAdmissionPolicy`/CEL activated through Bindings. These solve distinct concerns: mutations must be idempotent, validation must check final objects, matchers must cover proper operations/GVR/subresources, and exceptions need owners/scopes/expiry.

**An admission policy is only sound when it is both secure and operable.** Critical webhooks need TLS trust, bounded latency, high availability, justified Fail/Ignore settings, honest dry-run support, telemetry, and break-glass procedures. Namespace/object selectors must never allow requester opt-outs; CI must inspect rendered templates, admission must protect direct API paths, and runtime security must continue after persistence.

Recommended workflow: **threat model → policy ownership/scope → manifest and image provenance checks → admission allow/deny tests → HA/failure-mode testing → staged rollout → post-admission Pod verification → runtime/audit monitoring → incident response**. The ultimate benchmark is not "the webhook is running", but **"the policy takes effect on the right requests, rejects violations, does not break valid workloads, is recoverable, and has verifiable evidence"**.
