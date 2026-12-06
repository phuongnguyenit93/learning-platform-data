# Managing Exceptions, Policy Testing, and Avoiding Webhook Self-Deadlock

An organization wants every Deployment to carry an owner label, use images strictly from an internal registry, and run zero privileged containers. The platform team deploys a **ValidatingAdmissionWebhook** with **failurePolicy: Fail** to reject noncompliant requests. Shortly afterward, the webhook's certificate expires and the webhook's own controller needs to roll out a replacement Pod, update the TLS Secret, or modify its Service. If the webhook also intercepts the operations required to recover itself, the cluster can fall into a **self-deadlock dependency loop**: the webhook must be fixed to create Pods, yet new Pods must be created to fix the webhook.

Conversely, switching every policy to **failurePolicy: Ignore** to escape an incident is no sound fix either: it can open a window where security controls are bypassed—sometimes without anyone realizing rules were skipped. This lesson focuses on three coordinated operational capabilities: **governed exceptions**, **multi-scenario policy behavior testing**, and **designing webhooks so they neither become a single point of failure nor block their own recovery path**.

This lesson belongs to the **Admission and Policies** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Its knowledge supports deploying, updating, monitoring, and troubleshooting Pod/Deployment/Service workloads, networking, RBAC, storage, and autoscaling under **desired state**, least privilege, and safe operations principles.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **authorization** from **admission** and explain the mutating/validating ordering of a Kubernetes API request.
- Explain **MutatingAdmissionWebhook**, **ValidatingAdmissionWebhook**, and CEL-based **ValidatingAdmissionPolicy** at an appropriate operational level.
- Understand **ValidatingWebhookConfiguration**, **MutatingWebhookConfiguration**, backend Service, TLS CA bundle, timeout, selectors, and `failurePolicy` scope.
- Explain **failurePolicy: Fail** versus **Ignore**, fail-closed/fail-open risks, and why `Ignore` does not mean "every request is allowed".
- Design **least-scope exceptions** by namespace, resource, operation, user/service identity, and condition—with owner, rationale, expiration, monitoring, and revocation workflow.
- Distinguish exceptions via **match conditions/selectors**, engine policy exceptions, API server exemptions, and RBAC; never treat arbitrary annotations as bypass authority.
- Identify **self-deadlock** when a webhook blocks Pods/Services/Secrets/Namespaces/CRDs needed by the webhook itself, plus dependency loops through CNI/DNS/certificates.
- Design a **bootstrap path** and an approved **break-glass procedure**, rather than granting `cluster-admin` broadly.
- Build a test matrix covering **allow/deny/warn/audit/error/unavailable**, including CREATE/UPDATE/DELETE, namespace and object selectors, `oldObject`, API versions, and dry-run.
- Distinguish **server-side dry-run** from client dry-run and explain why webhooks must declare compatible `sideEffects`.
- Test **ValidatingAdmissionPolicy** in **Warn/Audit** mode before applying **Deny** within a controlled scope.
- Monitor admission webhook latency, timeouts, TLS errors, request matching, rejections, and fail-open rates.
- Use read-only observation commands to diagnose **webhook call failed**, **x509**, **no endpoints**, **timeout**, and **Forbidden** without recklessly mutating the cluster.
- Write a recovery runbook for when a policy blocks releases or a webhook goes unavailable while keeping running workloads safe.
- Understand the interplay of GitOps/CI/CD, Pod Security Admission, RBAC, NetworkPolicy, and additional policy engines.

## 2. Where Does Admission Sit in the Kubernetes API?

~~~mermaid
flowchart TD
    CLI["kubectl / GitOps / controller"] --> AUTHN["Authentication: identity"]
    AUTHN --> AUTHZ{"Authorization: RBAC / authorizer"}
    AUTHZ -->|Denied| RB["403 Forbidden on API permission"]
    AUTHZ -->|Allowed| MUT["Mutating admission phase"]
    MUT --> VLD["Validation: schema, validating admission, and checks"]
    VLD -->|Denied| DENY["Request fails: object not changed"]
    VLD -->|Succeeded| STORE["API Server persists/updates object"]
    STORE --> REC["Controllers reconcile desired state"]
    REC --> POD["Pod scheduling, CNI/CSI, kubelet, readiness"]
~~~

**Authentication** answers who sent the request. **Authorization** answers whether that identity has permission to perform the verb on that API resource/namespace. **Admission** further inspects or mutates the contents of an already-authorized request. The **Scheduler** only schedules Pods already accepted by the API Server and persisted in desired state.

An API request can fail at any of these layers; read the **exact error** before changing any policy.

| Symptom | Where to Look | What Not to Do |
| --- | --- | --- |
| `401 Unauthorized` | Token, client TLS, authentication | Add RoleBindings arbitrarily |
| `403 cannot create pods` | Authorization/RBAC | Change webhook `failurePolicy` |
| Denied by admission policy | Policy expression/webhook and object | Increase node CPU |
| Failed calling webhook | Webhook Service/TLS/network/timeout/config | Automatically assume the Pod violates security |
| `422 invalid field` | API schema/validation | Remove policies to make an invalid field pass |
| Pod Pending/FailedScheduling | Scheduler, requests/affinity/PV | Edit webhook TLS |
| `CrashLoopBackOff` | Image/app/runtime | Treat as an admission rejection |

### 2.1. Admission Does Not Guarantee Workload Readiness

A Deployment created successfully **does not guarantee** the Pods subsequently created by its ReplicaSet will also be admitted. A webhook matching only **pods CREATE** may let a Deployment pass yet block Pods created by the controller. If webhooks match **deployments CREATE/UPDATE**, they can inspect the Pod template at submit time; these are two distinct behaviors and both must be tested.

### 2.2. Policy Is Not a Runtime Controller

Admission is typically invoked during matching API write/connection operations and **does not continuously scan and delete Running Pods** merely because a policy changed. To ensure migrations do not break the cluster, evaluate **new/replacement Pods**, rollouts, and the controllers spawning future Pods.

### 2.3. Admission Failure Occurs Before Scheduling

When Pod creation is denied at admission, **no Pod object exists** to describe. For a Deployment, inspect ReplicaSet Events, controller logs, and the API message; do not assume missing node capacity by default.

## 3. Three Common Policy Tool Families

| Solution | Where It Runs | Strengths | Notable Dependencies |
| --- | --- | --- | --- |
| **MutatingAdmissionWebhook** | HTTP(S) service run by a controller, called by API Server | Adds/standardizes fields by policy | Service endpoints, TLS, networking, controller availability |
| **ValidatingAdmissionWebhook** | HTTP(S) service run by a controller | Validates objects with complex logic or external data | Webhook availability, timeout, certs, policy engine |
| **ValidatingAdmissionPolicy (CEL)** | API Server evaluates expressions from installed policies/bindings | Avoids external webhook round-trips for suitable validations | API/feature/version, CEL semantics, params/binding, API Server policy lifecycle |
| **Pod Security Admission** | Built-in API Server plugin | `privileged`/`baseline`/`restricted` profiles per namespace | Namespace labels, defaults, exemptions, Kubernetes version |
| **Policy engines** (Gatekeeper, Kyverno...) | Controller + webhooks/CRDs depending on implementation | Policy libraries, context, and governance tooling | Engine health, CRDs, webhook configuration, version |

Not every cluster runs the same policy engines. **RBAC and admission policies are separate control layers**. Someone permitted to patch Deployments must still pass validation; someone lacking permission to create Deployments is rejected earlier.

### 3.1. When to Choose Native Validation Over a Webhook?

Prefer **ValidatingAdmissionPolicy** when the rule only needs fields present in the request and data expressible in CEL/API primitives—for instance requiring an owner label, validating annotation formats, or bounding configuration values.

External webhooks suit cases needing genuinely complex logic or external system integration. However, every external dependency adds **latency, downtime, TLS, networking, and self-deadlock risk**. For a simple label check, do not deploy an HTTP service by default.

### 3.2. Mutating Webhooks Demand Extra Care

Mutating webhooks can inject sidecars, volumes, environment variables, `securityContext`, or defaulted fields. Incorrect mutation can:

- Cause a container to violate Pod Security Standards.
- Inject resource-heavy sidecars or images lacking matching architecture builds.
- Break application checksums or rollout logic.
- Conflict with Server-Side Apply field ownership.
- Produce invalid specs, or behave non-idempotently upon reinvocation.

**Mutation requires pre-defined scope, idempotency, old/new spec testing, and a rollback plan.** Never assume a controller will invoke mutation only once across every admission flow.

## 4. How the API Server Calls a Webhook

~~~mermaid
flowchart LR
    API["kube-apiserver"] -->|HTTPS AdmissionReview| SVC["Service: policy-webhook"]
    SVC --> EP["Ready endpoints"]
    EP --> POD["Webhook Pods"]
    POD --> RULES["Policy logic / config / external dependency"]
    POD -->|AdmissionReview.response| API
    CERT["caBundle + serving cert"] --> API
    DNS["Service discovery / network"] --> SVC
~~~

A webhook is typically registered via **MutatingWebhookConfiguration** or **ValidatingWebhookConfiguration**, defining a list of webhooks, `clientConfig`, `rules`, and selectors.

Key blocks:

- **clientConfig.service**: namespace, name, path, and port of the backend Service.
- **clientConfig.caBundle**: trusted CA bundle for the API Server to verify the webhook Service's TLS certificate.
- **admissionReviewVersions**: `AdmissionReview` versions supported by both sides (typically including **v1**).
- **rules**: operations, API groups, versions, resources, and scope.
- **matchPolicy**: how equivalent API versions are handled per API Server capabilities.
- **namespaceSelector** and **objectSelector**: constrain which targets trigger the webhook.
- **matchConditions**: additional CEL conditions when supported by the version/platform.
- **failurePolicy**: `Fail` or `Ignore` when the webhook cannot be called or errors according to semantics.
- **timeoutSeconds**: wait limit per webhook invocation.
- **sideEffects**: external side effects and dry-run compatibility.
- **reinvocationPolicy**: applies to mutating webhooks on supported versions/APIs.

### 4.1. Webhooks Do Not Proxy General Pod Network Traffic

Admission webhooks receive **matching Kubernetes API requests**, not Service, Ingress, or Gateway HTTP data-plane traffic.

A **broken webhook backend** can block resource creates/updates, but does not directly cut existing TCP connections to running Pods. Outages emerge when controllers must create, roll out, or replace Pods or modify other webhook-inspected objects.

### 4.2. Keep Request Matching Realistic

A rule:

~~~yaml
rules:
  - operations: ["CREATE", "UPDATE"]
    apiGroups: ["apps"]
    apiVersions: ["v1"]
    resources: ["deployments"]
    scope: "Namespaced"
~~~

matches only **Deployment** requests in group `apps` / version `v1` for CREATE/UPDATE (assuming selectors/conditions also match). It **does not automatically match** Pod CREATE, Job CREATE, Secret UPDATE, or DELETE.

Operations in `WebhookConfiguration` are **uppercase** (`CREATE`/`UPDATE`/`DELETE`/`CONNECT`), unlike **create/update/patch** verbs in RBAC `PolicyRule`. Patching an object is generally treated at admission as an **UPDATE operation** on that object; check API documentation and test actual requests rather than guessing from `kubectl` subcommand names.

### 4.3. API Groups and Subresources

Keep distinct:

- **pods** belong to the core API group **""**.
- **deployments** belong to **apps**.
- **jobs** belong to **batch**.
- **deployments/scale** or **pods/ephemeralcontainers** are distinct subresources; webhook rules must explicitly match them if policy applies to those endpoints.

Never set **resources: ["*"]** just because you have not looked up the exact plural resource name, as wildcards expand scope to unexpected API resources and subresources across patterns/versions.

## 5. FailurePolicy: Fail or Ignore?

| Setting | On Webhook Call Error/Timeout | Advantages | Risks |
| --- | --- | --- | --- |
| **failurePolicy: Fail** | Matching request may be rejected | Prevents bypassing validation just because the policy service broke | If the webhook is a critical dependency, outages can block recovery operations |
| **failurePolicy: Ignore** | Bypasses webhook call/evaluation error per semantics; other checks still run | Reduces risk of creating a single point of availability failure | May fail-open, skipping sensitive policy checks during outages |

**`Ignore` does not mean API requests always succeed.** RBAC, schema validation, quotas, PSA, and other webhooks can still deny them. And if the webhook legitimately returns **allowed=false**, `failurePolicy: Ignore` **does not ignore that normal denial decision**; it applies to call/evaluation failures per admission semantics.

### 5.1. When Is Fail-Closed Appropriate?

For policies where violations cannot slip past (such as production image provenance), **Fail** may be required—but only when:

- The webhook has appropriate replicas and availability.
- The API Server has reliable network routing to the Service.
- Cert rotation and `caBundle` updates are tested.
- It does not indiscriminately match resources essential to recovering the webhook itself.
- Reasonable short timeouts, alerts, and break-glass runbooks exist.
- Fast, controlled canary/rollback configuration is ready.

**Fail-closed is a security choice with an availability cost**; evaluate both rather than assuming it is always right.

### 5.2. When Is Fail-Open Appropriate?

**Ignore** can fit certain mutating/defaulting webhooks or policy telemetry that is not a hard security boundary, provided the organization accepts the risk when the webhook is unavailable.

Measure **fail-open events** and maintain compensating controls. Never set `Ignore` on every policy and claim 100% enforcement.

### 5.3. Timeouts Must Not Be Excessively Long

A webhook waiting 20–30 seconds can stall many API writes whenever the backend Service fails. Appropriate limits depend on workload profiles, API Server SLOs, and the number of chained webhooks.

~~~yaml
timeoutSeconds: 3
failurePolicy: Fail
~~~

illustrates a tight timeout boundary to test in staging—**not a universal constant**. Webhooks calling slow external services should adopt caching or asynchronous attestation rather than raising timeouts indefinitely.

### 5.4. Risk of Chaining Multiple Webhooks

When a request traverses multiple admission webhooks, overall latency and failure rates compound across all of them. One webhook set to **Ignore** does not nullify a denial from another webhook, and one failing **Fail** webhook can block the entire request even when all other validations pass.

**Inventory every webhook and policy** in the cluster; debugging one webhook without knowing others match the same request invites wrong conclusions.

## 6. Exceptions Are Part of the Policy Lifecycle

Legitimate exceptions may be needed for cluster infrastructure (CNI/CSI agents, certificate bootstrap), legacy workloads with remediation deadlines, or special engineering needs. However, **an exception is not a license to skip security**.

A minimal exception record includes:

| Field | What to Document |
| --- | --- |
| **ID/owner** | Who owns the decision and tracking? |
| **Resource/workload** | Exempted namespace, Kind, name/labels, and operation |
| **Policy/rule** | Which specific rule is relaxed—never the entire admission chain |
| **Rationale** | Why can the workload not comply right now? |
| **Risk assessment** | Data sensitivity, network exposure, Secrets, privileges, and blast radius |
| **Compensating controls** | RBAC, NetworkPolicy, node isolation, audit logging, approvals |
| **Duration** | Explicit expiry/review date and revocation plan |
| **Rollback** | How validation will be re-applied once the workload is fixed |
| **Evidence** | Tests, issue/ticket, approver, commit/change record |

### 6.1. Prefer Narrow Exceptions

Order of preference:

1. **Fix the workload** to satisfy the policy.
2. If not yet possible, relax **one specific rule** for a small resource set.
3. Bound the **namespace** and applicable operations.
4. Bound by **identity/selector/matchCondition** where engine-supported and tamper-resistant.
5. Isolate in a separate namespace or dedicated node pool with compensating controls.
6. Use cluster-wide exclusions only under emergency review with strict timelines and logging.

**Never use wildcard namespace exemptions** by default just to "let platform components work".

### 6.2. Labels Used for Exception Matching Must Be Trustworthy

If a policy skips any Pod bearing annotation **example.com/skip-policy=true** and users with **create pods** can set that annotation themselves, they can disable the policy on their own. An exception is only safe when:

- Only an authorized group can apply/maintain the exemption marker, **or**
- Another admission/authorization layer protects setting that marker,
- And its scope and impact have been reviewed.

**A label or annotation does not become secret or trustworthy merely by containing the word "approved".**

### 6.3. Identity-Based Exemptions Require Governance Over Identity Assumption

If a ServiceAccount or username is allowed to bypass a policy, audit who can:

- Create/patch RoleBindings or grant impersonation permissions.
- Create Pods running as that ServiceAccount.
- Request tokens via **serviceaccounts/token**.
- Issue requests under another controller identity.

An identity exemption for a privileged account can become a privilege-escalation path. Never blindly assume an "internal ServiceAccount" is safe.

## 7. Scoping Exceptions: API Rules, Selectors, and `matchConditions`

A webhook should only be invoked for **requests the policy is responsible for checking**. Every wider scope requires justification and testing.

### 7.1. Use Accurate `resourceRules` Instead of Wildcards

If a policy only inspects Deployment labels in application-managed namespaces:

~~~yaml
rules:
  - operations: ["CREATE", "UPDATE"]
    apiGroups: ["apps"]
    apiVersions: ["v1"]
    resources: ["deployments"]
    scope: "Namespaced"
~~~

There is no reason to match:

- **pods/exec**, **pods/portforward**.
- **secrets** or **serviceaccounts/token**.
- **namespaces**, **nodes**, **customresourcedefinitions**.
- **validatingwebhookconfigurations** and **mutatingwebhookconfigurations**.
- **leases**, **events**, or controller bookkeeping resources.

**Tightly bounding the API surface** both lowers latency and reduces the chance a webhook blocks resources needed for cluster recovery.

### 7.2. `namespaceSelector`: Selecting In-Scope Namespaces

Example webhook targeting namespaces bearing a platform-managed label:

~~~yaml
namespaceSelector:
  matchLabels:
    platform.example.com/admission-enabled: "true"
~~~

For namespaced resources, the webhook is not invoked in namespaces lacking that label. Yet to treat this selector as a **security boundary**, you must control **who may patch Namespace labels**. If tenants can remove the label, they can opt themselves out of the policy.

Alternatively, exclude a system namespace with **`matchConditions`** based on trusted identity/scope—while still evaluating who can schedule workloads inside the exempted namespace.

**Important note:** `namespaceSelector` has special handling when the request targets the **Namespace object itself**; for other cluster-scoped resources, it cannot act as a normal namespace filter. Never rely on a lone `namespaceSelector` thinking it protects ClusterRole, Node, or CRD requests.

### 7.3. `objectSelector`: Useful but Easily Spoofed

~~~yaml
objectSelector:
  matchLabels:
    app.kubernetes.io/part-of: checkout
~~~

`objectSelector` works well for **optimizing scope, grouping workloads**, or opting into checks that are not hard global security gates.

However:

- Actors with create permissions can usually set labels in their requests.
- On `UPDATE`, selectors may evaluate against **`oldObject` and `newObject`** per API semantics; do not assume changing labels always skips the webhook.
- An object missing the label can also be skipped if the rule only matches that label.
- It is **not a tamper-resistant anti-bypass boundary** unless actors are barred from modifying those labels.

For mandatory security policies, scope via **governed namespaces**, **resource types**, and validation protecting selectors—or use an appropriate admission boundary rather than letting workloads opt themselves out.

### 7.4. `matchConditions` with CEL

Kubernetes versions supporting `matchConditions` on admission webhooks evaluate CEL expressions before calling the webhook. For instance, selecting against a namespace:

~~~yaml
matchConditions:
  - name: exclude-webhook-system-namespace
    expression: "request.namespace != 'policy-system'"
~~~

This snippet is **only a `WebhookConfiguration` fragment**, not a complete manifest, and only fits when rules match **namespaced requests** with `request.namespace` populated. If the webhook also matches **Namespace objects or cluster-scoped requests**, write and test separate conditions.

A conditional exemption should:

- Have a clear name, purpose, and scope.
- Never depend on arbitrary sender-controlled fields.
- Have tests covering **CREATE and UPDATE**, both old and new objects.
- Define clear behavior when expressions error, hit missing fields, or return false.
- Be managed via GitOps and audited like any security policy.

Never use `matchConditions` as a trick to skip all requests when the policy service fails—that becomes unobservable fail-open behavior.

### 7.5. `matchPolicy`: `Equivalent` and `Exact`

~~~yaml
matchPolicy: Equivalent
~~~

allows the webhook to match API versions deemed equivalent by the API Server. **`Exact`** requires matching the exact declared version/endpoint.

Choosing **`Exact`** for a single version does not automatically make things "more secure" if clients can still write the resource through other API versions the policy omits. Conversely, **`Equivalent`** helps prevent version-based bypasses, provided the webhook handles the converted `AdmissionReview` version and object semantics cleanly.

**Test all active API versions in the cluster**; never assume an `apps/v1` rule protects a CRD sharing a similar Kind name in another group.

### 7.6. A Tightly Scoped Webhook Configuration

Below is a **design skeleton example**, not a manifest to apply directly:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: deployment-label-guard.example.com
webhooks:
  - name: deployment-label-guard.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    timeoutSeconds: 3
    matchPolicy: Equivalent
    clientConfig:
      service:
        namespace: policy-system
        name: deployment-label-guard
        path: /validate
        port: 443
      caBundle: BASE64_CA_BUNDLE_PLACEHOLDER
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: ["apps"]
        apiVersions: ["v1"]
        resources: ["deployments"]
        scope: Namespaced
    namespaceSelector:
      matchLabels:
        platform.example.com/admission-enabled: "true"
    matchConditions:
      - name: do-not-call-for-own-system
        expression: "request.namespace != 'policy-system'"
~~~

**Pre-use warning:** the webhook Service/TLS, namespace, CA bundle, expression syntax, API version, and backend **do not exist** in this example. Do not apply this configuration to a real cluster; under `failurePolicy: Fail`, a webhook without a backend can block Deployment creates/updates in matching namespaces. This is a **reference artifact** for examining structure and risk, not a lab exercise.

If a platform team decides to operate it, **controller health, Service endpoints, TLS cert rotation, RBAC, NetworkPolicy, rollout strategy, monitoring, and break-glass** must be established before installing the registration.

## 8. Self-Deadlock: Webhook Lifecycle Dependency Loops

**Self-deadlock** occurs when an admission control component **blocks the exact operations required to repair or recover itself**.

~~~mermaid
flowchart TD
    A["Webhook service unavailable"] --> B["API Server calls webhook for Pod CREATE"]
    B --> C["failurePolicy=Fail -> reject"]
    C --> D["Webhook Deployment cannot create replacement Pod"]
    D --> E["Webhook Service still has zero Ready endpoints"]
    E --> A
~~~

Example:

1. The webhook Deployment has one Pod and its certificate expires.
2. Platform rolls out a new certificate/Pod.
3. The admission configuration matches **every Pod CREATE**, including the webhook's own Pod in `policy-system`.
4. The API Server attempts to call the webhook, and TLS handshake fails.
5. **`failurePolicy: Fail`** rejects the replacement Pod.
6. No healthy Pod can start to restore the Service; repeated rollouts stay blocked.

### 8.1. Common Dependency Loop Patterns

| Dependency Loop | Why It Is Dangerous | Prevention |
| --- | --- | --- |
| Webhook matches creating its own Pods | No replacement Pod can start when the service goes down | Explicitly exclude its own namespace/backend via governed rules |
| Webhook validates its own TLS Secret | Certificate rotation can be blocked | Exclude backend cert renewals; manage cert rotation independently |
| Webhook validates its own Service/EndpointSlice | Cannot repair a broken Service | Scope strictly to target workload resources |
| Mutating sidecar webhook injects into the injector's own Pod | The injector needs the injector to start | Exclude its own namespace/Pods; govern the exemption |
| Webhook depends on failing CNI/DNS/NetworkPolicy | Control plane cannot reach the backend | Guarantee routing and dependencies; test network reachability |
| Webhook depends on CRDs/policy data it blocks from creation | CRD/policy setup cannot complete | Bootstrap in stages; exclude self-owned config resources |
| Webhook runs a single replica on a lost node | Zero endpoints while rescheduling | HA replicas, PDB/topology spread, restart plan |
| Webhook TLS cert mismatches Service DNS | Every call fails with `x509` errors | Test CA rotation and serving cert SANs |
| Webhook calls back into API Server making writes it intercepts | Nested admission loops/dependencies can arise | Keep request path clean, cache data, avoid synchronous API writes in handlers |
| Webhook synchronously waits on external systems in handler | API writes hang whenever dependency slows down | Short timeouts, caching, and policy-approved graceful degradation |

Not every nested API call is a deadlock: **a webhook reading a cached ConfigMap** differs from **a handler synchronously creating objects intercepted by itself**. Map the dependency graph for actual operations.

### 8.2. Blocking Failure May Sit in Networking, Not Just the Controller

The Kubernetes API server calls webhooks over platform-provided Service routing. Failures can stem from:

- Zero Ready endpoints.
- `kube-apiserver` lacking a route to Service/Pod IPs.
- CNI/network security policy blocking control-plane-to-webhook traffic.
- Misconfigured Service `port`/`targetPort`/path.
- Serving TLS certificate SAN missing the Service DNS name.
- `caBundle` mismatching the serving certificate's signing chain.
- Backend returning an invalid `AdmissionReview` version/schema.
- Backend overload, timeouts, or connection exhaustion.
- Failed certificate Secret/volume mount.
- Webhook Pod failing to pull its image.

**Do not conclude a backend is healthy just because its Pod is Running**; check readiness, endpoints, and real HTTPS reachability from the control plane using platform tooling.

### 8.3. A Single Broken Webhook Can Stall Many Controllers Simultaneously

If a webhook matches Pod CREATE across many namespaces, a 2-minute Service outage can cause:

- Deployments failing to create replacement Pods.
- Job controllers failing to spawn execution Pods.
- StatefulSets failing to scale or fail over.
- DaemonSets failing to schedule agents onto new nodes.
- Cluster Autoscaler/Karpenter adding nodes while Pods still fail admission.
- The webhook's own rollout getting stuck.

**This is failure amplification**: one small Service becomes a hard dependency on the entire API write path. Bounding scope controls blast radius, not merely latency.

## 9. Designing a Bootstrap Path and Avoiding Loops

### 9.1. Never Force a Webhook to Depend on Itself During Bootstrap

A sound sequence can follow:

1. Create namespace **policy-system** with reviewed RBAC/NetworkPolicy.
2. Deploy ServiceAccount, TLS Secrets, ConfigMaps, Service, and backend Deployment.
3. Verify webhook Pods/Service are **Ready** with multiple replicas and valid TLS.
4. Confirm the API server can reach the backend on the permitted cluster.
5. Register the webhook **strictly for opt-in namespaces**, initially in observe mode or narrow scope.
6. Run allow/deny/unavailable/rollout tests in staging.
7. Expand scope incrementally while watching error budgets.
8. Enable fail-closed on mandatory policies once recovery paths are validated.

**Registering a cluster-wide `Fail` webhook before the backend Service is Ready** is an anti-pattern. Essential resources can get blocked before the policy system can even serve.

### 9.2. Exclude the Webhook's Own Namespace or Recovery Resources

Scoped exclusions can cover:

- A dedicated namespace hosting only the webhook backend and supporting components, governed separately.
- Specific operations/resources used to repair Deployment, Service, Endpoints, and TLS Secrets.
- Bootstrap/rotation workflows governed by identity and approval.

However, **never exempt a shared namespace hosting general tenant applications**, or tenants can place noncompliant workloads inside the uninspected zone. Maintain an isolated system namespace with strict RBAC and auditing.

### 9.3. Ensure Controller Availability

Helpful practices include:

- At least two backend webhook replicas for critical workloads where provider capacity permits.
- **PodDisruptionBudget** and replica spread across nodes/failure domains.
- A **`readinessProbe`** verifying policy loading and TLS state—not merely an open listening socket.
- Proper CPU/memory requests and limits to prevent OOM kills.
- Graceful shutdown draining in-flight requests.
- Pinned image digests and appropriate `securityContext`.
- Ensuring the webhook cannot self-inject sidecars or self-mutate into a loop.
- Monitoring certificate expiration, TLS CA bundle sync, and Service DNS.
- Reserving node headroom so webhook Pods can recover under capacity pressure.

**A PDB does not protect against node crashes or cloud zone outages**; HA requires considering nodes/zones, endpoints, Service routing, and bootstrap.

### 9.4. TLS Certificate Rotation Must Not Become a Single Point of Failure

A webhook serving cert needs:

- SAN matching the Service hostname called by the API server, e.g., **policy-webhook.policy-system.svc**.
- A CA chain consistent with **`clientConfig.caBundle`**.
- Valid lifetimes and synchronized system clocks.
- Overlapping/two-phase trust rotation to prevent a gap where the API Server trusts only the new CA while the backend still serves the old cert.
- Ready rollback for cert/config if API calls begin throwing `x509` errors.
- Pre-expiry alerts and handshake checks.

**Never disable TLS verification** or embed private keys in admission config just to "make calls succeed". `caBundle` holds public CA certificates; private keys must remain protected inside the backend.

### 9.5. GitOps Ownership and Rollback Impact

Someone might manually patch a **ValidatingWebhookConfiguration** in an emergency only for GitOps to immediately reconcile it back. Conversely, a bad GitOps commit can keep re-applying a broken webhook.

Before production, define:

- Source of desired state for WebhookConfigurations, Namespace labels, policies, and certificates.
- Which roles may temporarily override and for how long.
- How to **pause/reconcile** an object with full auditability.
- Verifying backend/Service health before re-enabling enforcement.
- When to revert a Git commit versus only patching a live API object.

**Never patch a live object and leave the source of truth broken.** Break-glass requires a clear path back to managed state.

## 10. Controlled Emergency Recovery (Break-Glass)

### 10.1. When Should It Be Considered?

Only with clear evidence that an admission webhook is blocking critical recovery or availability:

- Widespread API request failures with **failed calling webhook**.
- Backend missing endpoints, expired TLS, or cluster-wide timeouts.
- Failure to spawn replacement Pods for essential components.
- Normal backend recovery paths are blocked by the webhook itself.

**Never invoke break-glass just to bypass a valid policy denial** (such as a Deployment missing an owner label). In that case, fix the manifest or request an approved exception.

### 10.2. Coordination Steps

1. Declare the incident; assign incident commander and platform/security owners.
2. Collect logs, timestamps, WebhookConfiguration name, backend Service, and impacted request classes.
3. Distinguish **backend unavailability** from **valid policy denials**.
4. Inspect pre-incident configuration snapshots and GitOps ownership.
5. Apply the **smallest scope change** needed to recover: repair the Service/cert/Deployment if possible; otherwise temporarily exclude **essential operations/namespaces** or adjust `failurePolicy` for the failing webhook under approval.
6. Set a very short timebox, open a ticket, preserve the audit trail, and assign follow-up ownership.
7. Confirm Pod/Service recovery and declining admission error rates.
8. Restore standard validation, `failurePolicy`, and scope, then rerun negative policy tests.
9. Conduct a postmortem and break dependency cycles so break-glass is unnecessary next time.

**Switching `failurePolicy` to `Ignore` opens a fail-open window**. During that window, track bypassed requests and apply compensating controls; never treat it as normal operations.

### 10.3. Break-Glass Permissions Must Be Prepared in Advance

Responders may need permissions to **get/patch ValidatingWebhookConfigurations or MutatingWebhookConfigurations**, namespace labels, backend Deployments/Services/Secrets, and relevant cloud/provider controls. These permissions are **cluster-scoped and highly sensitive**.

Do not grant every developer WebhookConfiguration edit rights "just in case". Use authorized responder groups, strong authentication, auditing, and documented emergency runbooks—and rehearse recovery drills in staging.

### 10.4. Patching the Webhook Is Not Always Possible

If the admission chain itself blocks updates to the WebhookConfiguration, or the API server is down or unable to route, API-level patches may fail. That requires **out-of-band cluster control plane recovery** per the platform/provider runbook; never promise a single `kubectl` command can always save the cluster.

Good design **prevents policies from matching and locking out the essential API writes needed to fix the policy itself** from day one.

## 11. When Is an Exception Acceptable?

Evaluate every exception on **necessity, scope, risk, duration, and verifiability**.

### 11.1. Infrastructure Exceptions

Examples include a CSI node plugin requiring elevated privileges, or a cert controller bootstrapping Secrets before the policy webhook is up. If hardening immediately is impossible:

- Restrict strictly to a governed system namespace or ServiceAccount.
- Scope the policy exception explicitly by resource and operation.
- Pair with compensating Network/RBAC/Secret controls.
- Prevent application teams from deploying arbitrary workloads into the exempted zone.
- Collect telemetry on all exempted objects.

### 11.2. Temporary Exceptions for Legacy Apps

Suppose a legacy Java application still writes to the container root filesystem or lacks standard labels. Instead of exempting the entire production namespace:

- Assign an issue and remediation owner.
- Use a narrow namespace/selector, verifying whether tenants can spoof the selector.
- Test updated application and image configurations.
- Enforce a short expiration with automated reminders/reviews.
- Revoke the exemption via pull request and rerun tests.

### 11.3. Canary Rollout Exceptions

A new policy can run in **Warn/Audit** on a canary namespace first, then **Deny** later. This is **phased rollout**, not a permanent control waiver. Security must track rollout status and promotion criteria.

### 11.4. Exceptions Never Fix Schema or Application Bugs

If a request submits invalid schema or a ServiceAccount lacks RBAC permissions, a policy exception solves the wrong layer. First determine whether the error belongs to **authorization**, **admission**, **validation**, **networking**, **storage**, or **runtime**.

## 12. Testing Must Include Webhook Failures

A policy test suite must prove not only that compliant objects are allowed and noncompliant ones are denied—it must also verify **failure modes of the admission infrastructure itself**.

| Scenario | Outcome to Verify | Risk If Skipped |
| --- | --- | --- |
| Compliant object in target namespace | Allowed (assuming other policies pass) | False positives block releases |
| Violating object | Denied or Warn/Audit per policy | Policy bypass |
| Out-of-scope namespace | Non-applicable policy not invoked | Scope creep |
| Approved exempted namespace | Behavior strictly matches exception | Overly broad exemption |
| Object missing label/field | Expression handles null/absent safely | CEL error / false deny |
| `CREATE` | Policy matches protected operation | New violating objects slip through |
| `UPDATE`/`PATCH` | Policy cannot be evaded via update | Post-create bypass |
| `DELETE` | Intentionally allowed or blocked? | Recovery/cleanup locked out |
| Subresource `UPDATE` | Appropriate endpoint evaluated? | `/scale` or `/status` missed |
| `oldObject`/`newObject` | Update/mutation does not accidentally bypass | Object selector race |
| Alternate API versions | `Equivalent`/`Exact` behaves right | Unprotected API version |
| Server dry-run | Accurate `sideEffects` and warnings | Broken test pipelines |
| Webhook backend unavailable | `Fail`/`Ignore` matches design goal | Outage or silent fail-open |
| Expired TLS cert / CA mismatch | Detected; recovery path works | Cluster-wide API write stall |
| Timeout / slow dependency | API latency within SLO | Control-plane queue/exhaustion |
| Webhook rollout / cert rotation | Does not block Pods/Secrets fixing itself | Self-deadlock |
| Multiple matching policies | No conflict or unintended denial | Hard debugging / broken ops |
| Managed provider upgrade | API/schema/CRD compatibility | Policy drift |
| Namespace label modified | Can scope be bypassed? | Tenant escape |
| Controller retries | No infinite loops or log storms | Error amplification |
| Emergency rollback | Enforcement restored and re-tested | Controls left open accidentally |

**Backend failure tests must run only in an approved staging/fault-injection cluster**—never shut down a production webhook, scale it to zero, or delete a shared controller Service serving the live cluster.

## 13. Two-Tier Lab: Testing Admission Without Breaking Webhooks

This lab is split into two independent tiers:

1. **Tier A — Read-only analysis:** inspect existing admission APIs/policies, read Events/errors, and dry-run test objects in an allowed namespace. Requires neither creating webhooks nor modifying cluster policy.
2. **Tier B — Optional with platform approval:** create a **ValidatingAdmissionPolicy** and **ValidatingAdmissionPolicyBinding** scoped strictly to **ConfigMaps in a specially labeled lab namespace**, starting in **Warn/Audit**. Only after tests pass can you switch to **Deny/Audit** in staging, then clean up.

**Never install a `ValidatingWebhookConfiguration` pointing to a nonexistent backend Service just to test Fail/Ignore.** A fail-closed webhook without a backend can block API writes for other workloads, defeating the safety goal of the lab.

### 13.1. Lab Safety Rules

- Run only on an organization-approved **staging/lab** cluster.
- Never modify **kube-system**, **production**, other people's Namespaces, or running webhooks.
- Never create privileged Pods, mount `hostPath`, or use real tokens or Secrets.
- Never provision billable `LoadBalancer` or cloud resources.
- **Tier A** only reads/dry-runs sample ConfigMaps on the server without altering cluster policies.
- **Tier B** requires permission to create cluster-scoped ValidatingAdmissionPolicy/Bindings; **do not escalate your own permissions** if your account lacks them.
- Verify no conflicting policy objects share the same name, the new namespace is yours, and the scope label is unique.
- Respect GitOps ownership; if policies are GitOps-managed, edit the source of truth instead of patching manually.
- Never simulate backend-unavailable by shutting down a production admission controller.

### 13.2. Step 1 — Verify Context and API Support

~~~bash
kubectl config current-context
kubectl version

kubectl api-resources --api-group=admissionregistration.k8s.io
kubectl auth can-i get validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i get mutatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i create namespaces
~~~

If VAP does not appear in API discovery, **do not install CRDs yourself**. `ValidatingAdmissionPolicy` is served natively by Kubernetes on supported versions; a missing resource may reflect cluster version, feature configuration, or provider limits. Complete Tier A and consult the platform team.

If you lack permission to **get** cluster-scoped WebhookConfigurations, inspect only namespace/policy information authorized by the owner; do not request elevated RBAC simply to read all cluster security configurations.

### 13.3. Step 2 — Observe Existing Webhooks (Read-Only)

Where permitted:

~~~bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get validatingadmissionpolicies.admissionregistration.k8s.io
kubectl get validatingadmissionpolicybindings.admissionregistration.k8s.io
~~~

Pick a webhook **confirmed by the platform team as safe to inspect**:

~~~bash
kubectl get validatingwebhookconfiguration <approved-name> -o yaml
~~~

Examine:

- **`webhooks[].name`** and **`clientConfig.service`**.
- API versions and resource rules.
- **`failurePolicy`**, **`timeoutSeconds`**, **`sideEffects`**.
- `namespaceSelector`/`objectSelector`/`matchConditions`.
- Presence of a TLS `caBundle` (without printing or sharing raw bulk data externally).
- Backend namespace and Service owner.
- Whether the admission controller has a recovery plan if its Service fails.

**Reading configuration does not prove the backend is actually healthy**. Inspect Service/EndpointSlices and health within your allowed scope as covered in the runbook.

### 13.4. Step 3 — Test Namespace with a Unique Label

With platform approval, use the name **admission-lab-008**. Before creating:

~~~bash
kubectl get namespace admission-lab-008
kubectl auth can-i create namespaces
~~~

If it already exists and belongs to someone else, **do not overwrite it**; pick another test namespace name and update all names/selectors consistently throughout the lab.

Save **namespace-lab.yaml**:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: admission-lab-008
  labels:
    training.example.com/policy-lab: "admission008"
    app.kubernetes.io/part-of: policy-training
~~~

The label **training.example.com/policy-lab** serves as the **lab policy selector**. It only takes effect once the Tier B policy/binding is installed. It is not a bypass label; never apply it to production namespaces.

~~~bash
kubectl apply --dry-run=server -f namespace-lab.yaml
kubectl apply -f namespace-lab.yaml

kubectl auth can-i create configmaps -n admission-lab-008
kubectl get namespace admission-lab-008 --show-labels
~~~

If you lack permission to create namespaces, use an assigned namespace with a platform-managed policy label; **never patch a shared namespace** to pull other workloads into test scope.

### 13.5. Step 4 — Two Sample ConfigMaps

Save **cm-valid.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: reviewed-config-008
  namespace: admission-lab-008
  labels:
    training.example.com/owner: "platform-lab"
data:
  note: "non-sensitive-test-data"
~~~

Save **cm-invalid.yaml**:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: missing-owner-008
  namespace: admission-lab-008
data:
  note: "non-sensitive-test-data"
~~~

Both hold dummy data only with no credentials. They differ solely by the **training.example.com/owner** label.

**In Tier A**, before the lab policy exists, **both may succeed against the API server** if no other policy rejects them. That is **not a failure**: the lab policy is not installed yet, so no lab gate exists to trigger.

~~~bash
kubectl create --dry-run=server -f cm-valid.yaml
kubectl create --dry-run=server -f cm-invalid.yaml
~~~

**Dry-run does not create real ConfigMaps**. If the cluster has webhooks incompatible with dry-run, the API server may reject the dry-run; do not switch to live creation just to "bypass the dry-run error".

## 14. Tier B Lab: Narrowly Scoped ValidatingAdmissionPolicy

### 14.1. Mandatory Prerequisites Before Installing the Policy

Proceed only when:

- The platform team **has approved** installing the cluster-scoped test policy and Binding.
- Kubernetes supports **`admissionregistration.k8s.io/v1`** for **`ValidatingAdmissionPolicy`**.
- No existing object with the same name belongs to another tenant/user.
- Namespace **`admission-lab-008`** holds only learning objects.
- Your account is authorized to create policies/bindings, or an authorized admin performs the apply.
- Source-of-truth and cleanup/rollback plans are clear.
- Policy scope covers **namespaced ConfigMaps only**—not Pods, Secrets, Nodes, Namespaces, or policy/webhook resources themselves.

Check permissions:

~~~bash
kubectl auth can-i create validatingadmissionpolicies.admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicybindings.admissionregistration.k8s.io
kubectl get validatingadmissionpolicy owner-label-lab-008
kubectl get validatingadmissionpolicybinding owner-label-lab-binding-008
~~~

**Having create permission does not mean you may unilaterally alter security controls**; obtain governance approval and check for other admission policies affecting cluster-scoped objects.

### 14.2. Step 5 — Save `vap-owner-lab.yaml`

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: owner-label-lab-008
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["configmaps"]
        scope: Namespaced
  validations:
    - expression: "has(object.metadata.labels) && 'training.example.com/owner' in object.metadata.labels && object.metadata.labels['training.example.com/owner'] != ''"
      message: "ConfigMap in lab namespace must have a non-empty training.example.com/owner label"
~~~

Key takeaways:

- The policy is **cluster-scoped**, yet constrained per namespace by the Binding in the next step.
- Inspects **ConfigMap CREATE/UPDATE** only—never Pods, Secrets, or Namespaces.
- CEL guards **missing labels** via **`has(object.metadata.labels)`** before key lookup.
- Having **`training.example.com/owner`** with a non-empty value passes validation.
- **`failurePolicy: Fail`** governs evaluation errors per VAP semantics; while the Binding uses Warn/Audit, there is no Deny action blocking normal failed validations.
- Makes no API calls or network requests; CEL evaluates inside the API Server.
- If other cluster admission policies exist, a ConfigMap valid under this rule can still be rejected by another layer.

### 14.3. Step 6 — Save `vap-binding-warn.yaml`

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: owner-label-lab-binding-008
spec:
  policyName: owner-label-lab-008
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        training.example.com/policy-lab: "admission008"
~~~

The Binding applies solely to **namespaced ConfigMap** requests in namespaces bearing the lab label. **`Warn/Audit`** enables observation without risking availability via **`Deny`** during initial rollout.

**Warning on namespace selectors:** Kubernetes reads Namespace labels, so anyone allowed to edit namespace labels can affect policy scope. In production, restrict who can alter policy-selection labels so actors cannot opt themselves out.

### 14.4. Step 7 — Dry-Run Policy Objects Before Applying

~~~bash
kubectl apply --dry-run=server -f vap-owner-lab.yaml
kubectl apply --dry-run=server -f vap-binding-warn.yaml
~~~

**Dry-running the policy objects only checks whether the API Server accepts those policy manifests**—it does not activate a rule for the Step 4 ConfigMaps. Only once the policy and Binding are **actually applied** do they affect subsequent requests.

With admin approval:

~~~bash
kubectl apply -f vap-owner-lab.yaml
kubectl apply -f vap-binding-warn.yaml

kubectl get validatingadmissionpolicy owner-label-lab-008 -o yaml
kubectl get validatingadmissionpolicybinding owner-label-lab-binding-008 -o yaml
~~~

Inspect **status/type conditions** if provided by your API version. Never claim a test passed until the Binding properly links the Policy and the API server is actively enforcing/evaluating it.

### 14.5. Step 8 — Compare Valid and Invalid Dry-Runs

~~~bash
kubectl create --dry-run=server -f cm-valid.yaml
kubectl create --dry-run=server -f cm-invalid.yaml
~~~

Expected outcomes without conflicting policies:

| Manifest | VAP Expression | Binding Warn/Audit | Dry-Run Result |
| --- | --- | --- | --- |
| **cm-valid.yaml** | `true` | No violation | Request may succeed |
| **cm-invalid.yaml** | `false` | Warning/audit | Request can still succeed with a warning emitted |
| ConfigMap in non-matching namespace | Policy does not apply | No warning from lab policy | Unaffected by lab policy |
| Pod CREATE in `admission-lab-008` | Resource not matched by policy | Unaffected by lab VAP | Still governed by other policies |

If **`cm-invalid.yaml`** shows no warning, do not assume the policy is silently broken: verify the Binding, namespace selector, v1 API support, client warning display, policy status, and audit/warn behavior. If the API server returns a validation error, check YAML/CEL syntax and other admission policies.

### 14.6. Warn and Audit Differ from Deny

At this stage there is **no Deny action**. A false validation emits signals, yet the Binding does not reject the request based on it (barring unrelated errors/policies). Summary:

~~~text
Expression false
  + validationActions: [Warn, Audit]
  -> warning/audit, request may succeed

Expression false
  + validationActions: [Deny, Audit]
  -> admission deny, request fails
~~~

Per the schema, **`Deny` and `Warn` cannot be combined in the same Binding**, so never edit `validationActions` to **`[Deny, Warn, Audit]`** expecting the API to accept it. Verify schema rules and choose supported action combinations.

## 15. Optional Tier B Lab: Transitioning Warn/Audit to Deny/Audit

**This step is strictly for approved staging.** It modifies live admission behavior for new/updated ConfigMaps in the lab namespace.

### 15.1. Prepare Rollback and Scope

Before promoting:

- Confirm the namespace selector matches zero production namespaces.
- Confirm the Tier B objects named **`owner-label-lab-008`** belong to the lab team.
- Confirm warnings were observed for the invalid ConfigMap.
- Confirm the Binding can be reverted to **`Warn/Audit`** from source-of-truth.
- Assign an owner responsible for cleanup after testing.
- Confirm no production controller depends on ConfigMaps in the lab namespace.

### 15.2. Lab-Only `binding-deny` Manifest

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: owner-label-lab-binding-008
spec:
  policyName: owner-label-lab-008
  validationActions:
    - Deny
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        training.example.com/policy-lab: "admission008"
~~~

It differs from the Warn/Audit Binding solely in **`validationActions`**. It continues matching only ConfigMap CREATE/UPDATE per the Policy and selected namespace label.

**Do not apply this file on a shared cluster without approval.** Even with narrow scope, a `ValidatingAdmissionPolicyBinding` is a cluster-scoped API object affecting live admission.

### 15.3. Run Phased Server-Side Dry-Runs

After an admin applies the Deny/Audit Binding for the lab namespace:

~~~bash
kubectl create --dry-run=server -f cm-valid.yaml

# Expected to be rejected by admission (intentional negative test):
kubectl create --dry-run=server -f cm-invalid.yaml
~~~

Expected matrix:

| Test | Expected Result |
| --- | --- |
| ConfigMap with non-empty owner label | Allowed by lab policy |
| ConfigMap missing owner label | Denied by lab policy |
| Pod in the lab namespace | Not blocked by this lab policy |
| ConfigMap in another namespace lacking the selector label | Unaffected by this lab policy |
| Updating a ConfigMap in the lab namespace to delete its owner label | Checked via `UPDATE` operation |
| Bindings deleted during cleanup | Policy no longer applies through that Binding |

**Never create privileged Pods or real Secrets to test Deny.** The lab policy inspects only a ConfigMap label; privileged workloads are unnecessary.

### 15.4. Test `UPDATE`, Not Only `CREATE`

A policy guarding only `CREATE` can be bypassed by modifying an existing object. Always test `UPDATE`/patch. You may test against a **dummy ConfigMap actually created in the lab namespace** when permitted, or analyze equivalent test cases.

**Never patch production ConfigMaps** to test policies. For dry-run `UPDATE`, the target object must already exist on the API server and use an actual update operation; if the object does not exist, a `NotFound` error does not prove validation passed or failed.

### 15.5. Roll Back to Warn/Audit

After recording results:

~~~bash
kubectl apply -f vap-binding-warn.yaml
kubectl get validatingadmissionpolicybinding owner-label-lab-binding-008 -o yaml
~~~

Execute this with proper permissions via source-of-truth. Re-run the warning test once to prove Deny was lifted—**do not rely solely on reading the local file**.

### 15.6. Clean Up in Proper Order

Once the lab finishes and no controllers depend on it:

~~~bash
kubectl delete validatingadmissionpolicybinding \
  owner-label-lab-binding-008 --ignore-not-found

kubectl delete validatingadmissionpolicy \
  owner-label-lab-008 --ignore-not-found
~~~

**Delete the Binding first** so the policy stops taking effect in the lab namespace. After verifying the namespace holds only your own resources:

~~~bash
kubectl get all,configmaps -n admission-lab-008
kubectl delete namespace admission-lab-008
~~~

**Deleting a Namespace destroys all objects inside it.** Run it only if you created the namespace exclusively for yourself with zero resources from other teams. If uncertain, **stop cleanup and notify the platform owner** rather than deleting.

### 15.7. Conclusions Permitted from This Lab

This lab proves **VAP `validationActions` Warn/Audit versus Deny/Audit for a ConfigMap in one labeled namespace**. It **does not prove** that webhook TLS, NetworkPolicy, controller readiness, or failover have been verified.

Testing webhook unavailability or self-deadlock requires a **dedicated staging/fault-injection cluster** and test plan with the platform team; do not extrapolate from this VAP lab that external webhooks are automatically safe.

## 16. Runbook: Identifying and Isolating Admission Failures

When CI/CD fails right after a policy change, determine whether **the policy returned a valid denial** or **the API server failed to call the webhook**. The two scenarios require completely different actions.

~~~mermaid
flowchart TD
    A["API write failed"] --> B{"RBAC/authentication error?"}
    B -->|Yes| C["Inspect identity, RoleBinding, token"]
    B -->|No| D{"Message says denied by policy?"}
    D -->|Yes| E["Inspect rule, object, namespace, version, exemption"]
    D -->|No| F{"failed calling webhook / timeout / x509?"}
    F -->|Yes| G["Inspect WebhookConfig, Service, endpoints, TLS, connectivity"]
    F -->|No| H["Inspect schema, quota, other admission, API health"]
    G --> I{"Backend recovery path still working?"}
    I -->|Yes| J["Fix service/cert/deployment via GitOps"]
    I -->|No| K["Approved narrow-scope break-glass"]
    J --> V["Regression positive/negative tests"]
    K --> V
    E --> V
~~~

### 16.1. Read the Complete Error Message

Illustrative valid denial:

~~~text
Error from server (Forbidden): admission webhook
"require-owner.example.com" denied the request:
Deployment must have owner label
~~~

Illustrative webhook unavailable error:

~~~text
Error from server (InternalError):
Internal error occurred: failed calling webhook
"require-owner.example.com": Post
"https://policy-webhook.policy-system.svc:443/validate":
context deadline exceeded
~~~

Illustrative certificate error:

~~~text
failed calling webhook "...":
x509: certificate signed by unknown authority
~~~

**These messages are illustrative**, not real cluster logs. They show why a policy validation rejection and an infrastructure failure **must never receive the same fix**.

### 16.2. Inspect Webhook Configuration (Read-Only)

Using the name found in the error and authorized permissions:

~~~bash
kubectl get validatingwebhookconfiguration <webhook-config-name> -o yaml
kubectl get mutatingwebhookconfiguration <webhook-config-name> -o yaml
~~~

Both commands need not share the same resource name; specify the verified type and name.

Inspect:

- **`webhooks[].name`** matching the error message.
- **`clientConfig.service.namespace/name/path/port`**.
- **`caBundle`** presence/validity per platform certificate procedures.
- **`admissionReviewVersions`** supported by the backend.
- **`rules`**, **`matchPolicy`**, **`namespaceSelector`/`objectSelector`**, **`matchConditions`**.
- **`failurePolicy`**, **`timeoutSeconds`**, **`sideEffects`**.
- Whether other policies also match the resource.

**Never share raw configurations containing internal hostnames, selectors, or security details in public channels.** While `caBundle` normally contains public CA certs, dumps can expose sensitive infrastructure metadata.

### 16.3. Inspect Service, EndpointSlices, and Backend

Once the Service is identified as **`policy-webhook`** in **`policy-system`**:

~~~bash
kubectl -n policy-system get service policy-webhook -o wide

kubectl -n policy-system get endpointslices \
  -l kubernetes.io/service-name=policy-webhook

kubectl -n policy-system get deployments,pods -o wide
kubectl -n policy-system describe deployment <webhook-deployment>
~~~

Where permitted:

~~~bash
kubectl -n policy-system logs deployment/<webhook-deployment> \
  --since=15m --tail=200
~~~

Answer:

1. Do the Service name/namespace/port match `clientConfig`?
2. Do EndpointSlices show appropriate **Ready** endpoints?
3. Does the backend Deployment have enough Ready replicas?
4. Are Pods hitting OOM, `ImagePullBackOff`, `FailedScheduling`, `FailedMount`, or cert Secret mount errors?
5. Do NetworkPolicies or firewalls block **`kube-apiserver` → webhook Service** on the cluster network path?
6. Does the backend accept `AdmissionReview` v1 and reply with the matching UID and valid schema?
7. Do logs show policy config errors or external API timeouts?

**A successful `port-forward` from your laptop to a webhook Pod proves a different network path** and does not confirm the `kube-apiserver` control plane can reach the Service via the cluster's real routing path. Involve platform/provider teams when control-plane networking is suspect.

### 16.4. TLS: Verify with the Right Owner

Common root causes:

| Error | Check | What Not to Do |
| --- | --- | --- |
| **x509 unknown authority** | Does `caBundle` match the CA signing the serving cert? | Disable TLS verification |
| **x509 expired/not yet valid** | Cert validity, system clock, rotation controller | Copy private keys to a workstation |
| **certificate valid for X, not Y** | Does SAN match the exact Service DNS called by API Server? | Rename Services randomly to "make it match" |
| **TLS handshake timeout** | Network path, server load, ports | Blindly max out `timeoutSeconds` |
| **connection refused** | Ready endpoints, `targetPort`, process listener | Flip `failurePolicy` without review |
| **no endpoints available** | Readiness, Service selector, Pods | Force-delete EndpointSlices |
| **HTTP 404/invalid AdmissionReview** | Webhook path/handler/schema/version | Open rules to wildcards |

Cert rotation requires an owner, CA overlap/rollover plan, and monitoring. Never print tokens or private keys into tickets.

### 16.5. Controller Template Rejected While No Pod Exists

~~~bash
kubectl -n production get deployments,replicasets,pods -o wide
kubectl -n production describe replicaset <rs-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

If ReplicaSet **`FailedCreate`** reports a webhook denial, fix the **Deployment template/source**, not a Pod that was never created. If the error is a webhook timeout, address the backend and scope first.

Similarly, Job/CronJob/StatefulSet/DaemonSet controllers can hit admission rejections at Pod-creation time.

### 16.6. When Is It a CEL Policy Error?

With **`ValidatingAdmissionPolicy`**:

- **Expression false:** validation failure handled per the Binding's `validationActions`.
- **CEL type error/unknown field:** inspect API schema and `failurePolicy`; can trigger a policy evaluation failure.
- **Param binding absent:** when using `paramKind`/`paramRef`, inspect `parameterNotFoundAction` and parameter availability.
- **Wrong Binding scope:** `namespaceSelector`/`objectSelector`/`matchResources` may not match as intended.
- **Different resource API:** missing CRD or mismatched API version.

**VAP has no external Service/backend to inspect**, so its errors do not share TLS/webhook endpoint root causes. Do not hunt for a backend Service when the policy is native CEL.

## 17. Monitoring Webhooks as a Control-Plane Dependency

### 17.1. Key SLIs

| Metric | Meaning |
| --- | --- |
| **Admission request rate** per webhook/policy | Load on the API request path |
| **Admission decision allow/deny** | Real violation volume and false positives |
| **Admission webhook call errors** | Network/TLS/endpoint failures |
| **Admission latency p50/p95/p99** | Latency tax added to API writes |
| **Timeout count** | Webhook or dependency slowdowns |
| **Fail-open count or ratio** | Requests allowed past errors under `Ignore` |
| **Backend available replicas** | Policy service Deployment health |
| **Ready EndpointSlice endpoints** | Ready Service backend capacity |
| **Certificate days-to-expiry** | Upcoming TLS outage risk |
| **Policy/exemption count** | Relaxed security surface area |
| **Denied requests by namespace/resource** | Release impact and compliance trends |
| **API server write errors/latency** | Cluster-wide impact when webhook breaks |

Some Kubernetes versions and managed providers expose metrics like **`apiserver_admission_webhook_admission_duration_seconds`** or **`apiserver_admission_webhook_rejection_count`**. **Exact names, labels, and availability vary by version and provider**; use your platform's verified telemetry contract rather than building alerts on guessed metric names.

### 17.2. When to Alert?

Signals worth alerting on:

- Webhook backend has zero Ready endpoints while registration stays **`Fail`** and still matches production requests.
- Admission webhook timeouts or rejections spike abruptly after deployment.
- TLS certificate is nearing expiration or `caBundle` is out of sync.
- API write latency breaches SLOs on webhook-covered resources.
- `failurePolicy: Ignore` continuously lets webhook call errors fail-open.
- Exemptions grow anomalously or lack expiry/owner.
- CI/CD releases fail across multiple namespaces due to the same webhook.
- Webhook Pods cannot roll out or scale because of admission errors themselves.
- Webhook ConfigMaps/Secrets are modified outside GitOps, showing anomalous audit trails.

**Never alert on raw deny count alone**: a healthy policy catching bad requests also increases deny counts. Separate expected policy denials from service failures and SLO impact.

### 17.3. Correlation IDs and Auditing

Each `AdmissionReview` request carries a **`UID`** so the backend matches responses to requests. In operations, log:

- Scrubbed `AdmissionReview` UID or request correlation ID.
- Webhook name and policy revision.
- Namespace, API group/resource/operation.
- Admission decision and concise reason.
- Processing duration and dependency latency.
- Error kind and timeout counts.

Avoid logging full raw Pod specs, Secret payloads, or tokens, which may expose credentials. A **policy denial log** should be informative enough to diagnose without leaking workload secrets.

### 17.4. Run Load Testing in the Right Place

Benchmark admission performance in **staging**:

- Batch CREATE/UPDATE nonsensitive dummy objects.
- Measure p95/p99 latency and throughput.
- Trigger rolling restarts of the webhook backend under realistic request load.
- Rehearse certificate rotation following the runbook.
- Test timeouts and unavailability via fault injection **strictly inside an isolated cluster**.
- Validate HA Pod distribution, readiness, and autoscaling if enabled.
- Verify that requests required to fix the backend still succeed when the webhook is unavailable.

**Never flood production with API writes** to benchmark admission throughput; it risks degrading the entire cluster control plane.

## 18. Correctness of the Webhook Handler

### 18.1. `AdmissionReview` Must Be Handled Cleanly

A validating webhook backend typically receives JSON shaped like:

~~~json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "request": {
    "uid": "example-uid",
    "operation": "CREATE",
    "namespace": "admission-lab-008",
    "kind": {"group": "", "version": "v1", "kind": "ConfigMap"},
    "resource": {"group": "", "version": "v1", "resource": "configmaps"},
    "name": "example-config",
    "object": {
      "apiVersion": "v1",
      "kind": "ConfigMap",
      "metadata": {"name": "example-config", "namespace": "admission-lab-008"}
    }
  }
}
~~~

This is **minimal illustrative JSON**, omitting many real `AdmissionReview` fields. The backend must inspect schemas/fields safely and respond cleanly, for instance:

~~~json
{
  "apiVersion": "admission.k8s.io/v1",
  "kind": "AdmissionReview",
  "response": {
    "uid": "example-uid",
    "allowed": false,
    "status": {
      "code": 403,
      "message": "Missing required owner label"
    }
  }
}
~~~

**`response.uid` must match `request.uid`**. Denial messages should be specific yet never disclose Secrets, tokens, PII, or sensitive data.

### 18.2. Validating Webhooks Must Not Mutate Objects

Validating webhooks return an allow/deny decision and may emit warnings/audit annotations per API support. They **do not return JSONPatches to alter Pods** like mutating webhooks.

If validation requires an additional label:

- Guide authors to add the label in their source manifest;
- Or use a separate **mutating webhook** with clear scope and idempotency;
- Or rely on platform-supported policy defaulting where appropriate.

**Never call the Kubernetes API to patch the in-flight object inside a validating handler**; that circular pattern invites races, deadlocks, and poor auditability.

### 18.3. Mutating Webhooks and Reinvocation

Mutating webhooks must emit schema-valid JSONPatches, handle repeated invocations gracefully, and avoid duplicating sidecars, volumes, or environment variables.

A non-idempotent handler can cause:

~~~text
Pass 1: injects sidecar
Pass 2: injects another sidecar with the same name
=> Invalid Pod, admission failure, or conflict
~~~

**`reinvocationPolicy`** behavior varies by API/version and must never excuse a non-idempotent handler.

### 18.4. `sideEffects` and Dry-Run

In `WebhookConfiguration`:

~~~yaml
sideEffects: None
~~~

declares the webhook produces no external side effects beyond admission. If a webhook causes side effects during normal requests yet **none during dry-run**, **`NoneOnDryRun`** may fit per API semantics and must be faithfully implemented.

**Never declare `None` just so `kubectl --dry-run=server` works** if the handler writes to databases, provisions cloud resources, or sends notifications. Doing so breaks the dry-run contract and creates unintended changes.

A webhook declaring a `sideEffects` value incompatible with dry-run can cause the API server to reject dry-run requests rather than calling it; address the handler design instead of skipping tests.

### 18.5. Avoid Synchronous External Dependencies Unless Unavoidable

A webhook synchronously querying container registries, network policy APIs, or secret stores on every Pod CREATE becomes a latency bottleneck and failure amplifier. Mitigations include:

- Caching policy data with a TTL vetted for freshness risk.
- Moving pure external checks to asynchronous/background attestation where allowed by policy.
- Defining tight timeouts, bulkheads, and circuit breakers.
- Keeping responses fast and monitoring fallback triggers.
- Avoiding nested API writes inside critical admission handlers.
- Planning explicit fail-open vs. fail-closed behavior per risk policy when caches turn stale or external services fail.

**Never turn a webhook into an orchestrator calling dozens of external services per request** without an explicit latency/error budget and dependency review.

## 19. GitOps, RBAC, and Ownership Separation

### 19.1. Admission Configs Are Cluster-Scoped Security Assets

**MutatingWebhookConfigurations**, **ValidatingWebhookConfigurations**, **ValidatingAdmissionPolicies**, and **ValidatingAdmissionPolicyBindings** are generally cluster-scoped. Create/patch/delete rights over them impact many namespaces and workloads.

Application teams should typically:

- Author compliant manifests.
- Request time-bound exemptions with clear justification.
- Run dry-run checks inside assigned namespaces.
- Inspect errors and Events affecting their workloads.

Platform/security teams should typically hold authority to:

- Manage admission configurations and backend identities.
- Maintain CA bundles, certificate rotation, scopes, and `failurePolicy`.
- Approve exemptions and break-glass actions.
- Design bootstrap paths, fault-injection testing, and control-plane monitoring.

**Never grant application CI/CD pipelines cluster-wide WebhookConfiguration patch permissions** simply because a build was rejected by policy.

### 19.2. Mind the Role of GitOps Controllers

A GitOps controller managing the webhook backend/config can itself be blocked by that webhook during recovery. Loop-avoidance design includes:

- Excluding essential GitOps controller API writes when the policy service fails.
- Separating a bootstrap stage for admission infrastructure.
- Allowing authorized admins a recovery path for cluster-scoped policies.
- Tightly governing `roleRef`, ServiceAccounts, token access, and secret rotation.
- Keeping sources of truth accurate and rollback-ready.
- Testing GitOps sync during simulated webhook failures in staging.

A **GitOps drift sync** cannot rescue the cluster if the controller cannot create/patch objects because the webhook itself is unavailable.

### 19.3. Change History and Auditing

Every change to exceptions, `failurePolicy`, or selectors should capture:

- Pull request or change ticket.
- Security owner/approver.
- Policy revision and impacted namespaces.
- Positive/negative test evidence.
- Availability vs. fail-open risk assessment.
- Exemption start and end dates.
- Monitoring dashboards/log queries.
- Rollback commit or runbook.
- Post-rollout verification results.

Never log just "fixed admission" and ignore workloads admitted unchecked during a fail-open window.

### 19.4. Separate Operational and Application Identities

A ServiceAccount running a webhook backend may need read access to policy ConfigMaps/CRDs, yet **must not hold `cluster-admin`** by default. Application deployers must have zero permission to modify TLS Secrets or WebhookConfigurations.

Verify:

- RBAC `get`/`list`/`watch` strictly on required resources and namespaces.
- Does the handler really need create/patch permissions on any Kubernetes object? If so, reconsider the design.
- Backend egress restricted only to legitimate dependencies.
- CA/private key Secrets protected via RBAC, volume permissions, and rotation.
- PodSecurity/`securityContext` hardened on webhook Pods.
- Audit logging active whenever policy-admin identities act.

## 20. Testing Mutation, Validation, and Server-Side Apply

### 20.1. Server-Side Dry-Run Traverses the Admission Pipeline

~~~bash
kubectl create --dry-run=client -f cm-valid.yaml
kubectl create --dry-run=server -f cm-valid.yaml
~~~

**Client dry-run** validates and renders objects mainly on the client side and cannot prove current cluster admission will accept them. **Server dry-run** submits the request to `kube-apiserver`, executing server-side checks (including dry-run-compatible admission) without persisting the object.

Still, server-side dry-run can:

- Be rejected by RBAC if the caller lacks permissions.
- Be rejected if a webhook declares dry-run-incompatible `sideEffects`.
- Fail validation or admission policies.
- Hit external webhook dependency failures.
- Succeed without proving a Pod will schedule or run properly.

### 20.2. Never Confuse `CREATE` and `UPDATE` Using `apply`

**`kubectl apply --dry-run=server`** sends different requests depending on object existence, client mode, and server-side apply. When explicitly testing **`CREATE`**, use a nonexistent object name and explicit command:

~~~bash
kubectl create --dry-run=server -f cm-invalid.yaml
~~~

When testing **`UPDATE`**, target an existing object in a lab namespace with a real update/patch request; a **`NotFound`** error proves nothing about policy validation.

### 20.3. CRD/Policy Version Compatibility

Across CRD schema, API version, or webhook upgrades:

- Test clients calling every API version served by the cluster.
- Test object fields across added/removed schema defaults.
- Test `matchPolicy` and equivalent versions.
- Test `oldObject`/`newObject` on `UPDATE`.
- Test subresources separately where matched.
- Separate schema validation errors from admission rejections.
- Test errors when a webhook lacks support for the API Server's `AdmissionReview` version.

A policy tested only with `CREATE` on a single API version cannot be claimed **immune to bypass via updates or alternate API endpoints**.

### 20.4. Dry-Run Does Not Replace Chaos and Recovery Drills

Server dry-run exercises a single request path at one moment in time; it never proves:

- Webhook Pods can roll out while the webhook itself is unavailable.
- TLS cert rotation completes with zero downtime.
- The API Server can route to the webhook after losing a node pool.
- PDBs and graceful shutdown keep enough endpoints during node drains.
- GitOps can restore a broken WebhookConfiguration.
- Multi-webhook chains do not deadlock during outages.

Verify all of these through a **staging fault-injection plan** with the platform team, never assuming one `kubectl apply --dry-run` proves resilience.

## 21. Case Study: Mis-Scoped Exceptions Enabling Policy Bypass

A security team deploys a policy requiring label **`security.example.com/reviewed=true`** on all Pods. To avoid blocking a legacy app, they add:

~~~yaml
objectSelector:
  matchExpressions:
    - key: security.example.com/reviewed
      operator: Exists
~~~

**Consequence:** the webhook receives only Pods **that already carry the `reviewed` label**, skipping Pods that omit it entirely. This selector defeats the rule: a policy intended to **require the label** only fires **when the label is already present**.

### 21.1. Why Did This Happen?

- **`objectSelector` filters which objects invoke the webhook**—it is not the validation check itself.
- New Pods lacking the label **never match**.
- Pods bearing **`reviewed=true`** reach the webhook and pass validation.
- Anyone with Pod create rights can simply omit the label and bypass the rule.
- On `UPDATE`, `oldObject`/`newObject` semantics matter and cannot be inferred from a single `CREATE` check.

### 21.2. Redesign

A sound alternative:

1. Match **`pods CREATE/UPDATE`** across governed namespaces.
2. Check the `reviewed` label inside the **webhook validation logic** or VAP CEL expression.
3. Grant exceptions strictly by platform-controlled namespace or identity that tenants cannot alter.
4. Test **labeled Pod**, **unlabeled Pod**, **wrong label value**, **update removing the label**, **out-of-scope Pod**, and **exempt-namespace Pod**.
5. Confirm the policy never blocks the webhook backend Pods or bootstrap components.

**Lesson:** an untrusted selector can invert "must carry label" into "only validate if label exists".

## 22. Case Study: Certificate Rotation Locking Out the Webhook

A **`require-image-signature`** webhook runs in namespace **`policy-system`** with `Fail`, matching Pod CREATE across all namespaces. Its serving cert expires right as a node hosting webhook Pods is lost.

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant API as kube-apiserver
    participant WH as Webhook Service
    participant CTRL as Deployment controller
    P->>API: Apply new TLS Secret
    API-->>P: Secret update may succeed
    P->>API: Rollout webhook Deployment
    CTRL->>API: Create replacement webhook Pod
    API->>WH: AdmissionReview Pod CREATE
    WH--xAPI: TLS expired / no endpoint
    API-->>CTRL: failed calling webhook, Fail
    Note over CTRL,WH: No replacement Pod starts; webhook remains broken
~~~

### 22.1. Root Causes

- Registration matched **Pod CREATE** even inside **`policy-system`**.
- No governed exclusion covered the webhook backend.
- **`Fail`** turned TLS failures into rejections.
- Replicas, failure domains, and cert rotation headroom were insufficient to prevent an outage.
- The recovery path had never been tested.

**Updating the TLS Secret alone is often not enough** if existing Pods need restarts/rollouts yet admission blocks new Pods. Recover strictly via the runbook.

### 22.2. Prevention

- Match only in-scope namespaces/workloads; protect opt-in labels.
- Exclude the webhook's own backend namespace where appropriate, with tight RBAC and auditing.
- Maintain HA replicas, readiness probes, PDBs, and node anti-affinity/spread.
- Use overlapping cert rotation and pre-expiry alerts.
- Prevent other webhooks from blocking the same backend Pods.
- In staging, test losing a webhook replica, rotating certs, and rolling out under load.
- Maintain a break-glass path independent of the failing backend.

### 22.3. Actions to Avoid

- Never disable the entire production admission chain without assessing impact.
- Never delete WebhookConfigurations recklessly, stripping protection across all namespaces.
- Never delete certificates or private keys without a backup/rotation plan.
- Never force-delete Pods or nodes hoping to "force" webhook recovery.
- Never raise `timeoutSeconds` as a cure for an expired certificate.

## 23. Case Study: Valid Rule Causing False Positives on `UPDATE`

A VAP enforces an owner label on ConfigMaps, matching both `CREATE` and `UPDATE`. A legacy ConfigMap lacks the label; the application needs to update an unrelated data key.

Without a migration policy, a rule can **block updates** to legacy objects. While technically enforcing compliance, it can abruptly block emergency config fixes. Teams must decide whether **updates moving toward compliance** are allowed or whether backfill migration must finish before enabling `Deny`.

### 23.1. Designing the Transition Strategy

- Run Warn/Audit instead of Deny during observation.
- Inventory legacy objects lacking the label.
- Backfill owner labels via source-of-truth.
- Block unauthorized label removal once active.
- Test updates that leave labels unchanged, add the label, or delete the label.
- Any grandfathering mechanism must be time-bound with explicit rules—never exempt entire namespaces indefinitely.
- Check subresource updates if the policy is responsible for them.

### 23.2. Avoid Actor-Supplied Exemption Markers

An exemption annotation looks handy during migration, yet if anyone with ConfigMap `UPDATE` rights can attach it, the policy leaks. Instead use:

- Platform-managed exception lists.
- Tightly controlled namespaces.
- Least-privilege audited identities.
- Automated expiration cleanup.

**Exception data is security configuration**: if exemption markers are unprotected, the policy cannot uphold its intended guarantee.

## 24. Operational Checklist: Pre-, Mid-, and Post-Rollout

### 24.1. Policy Design

- [ ] Does the rule truly need an external webhook, or is CEL `ValidatingAdmissionPolicy` enough?
- [ ] Are exact **`apiGroups`/`resources`/`versions`/`operations`** defined?
- [ ] Must specific subresources be matched individually?
- [ ] Does **`namespaceSelector`** tightly bound scope with platform-protected labels?
- [ ] Could **`objectSelector`** be spoofed by callers or cause skipped validation?
- [ ] Do **`matchConditions`** safely handle nulls, missing fields, and cluster-scoped requests?
- [ ] Does **`matchPolicy`** (`Equivalent`/`Exact`) cover all permitted API versions?
- [ ] Are small allowlists preferred over cluster-wide wildcards?
- [ ] Are mutating webhooks idempotent and reinvocation-safe?
- [ ] Do validating handlers avoid in-flight API writes and unnecessary synchronous external calls?
- [ ] Do **`failurePolicy`** and `timeoutSeconds` balance security and availability risks?
- [ ] Is **`sideEffects`** accurate so server-side dry-run stays reliable?
- [ ] Have `AdmissionReview` versions, UID handling, response schema, and TLS SANs been verified?

### 24.2. Controlled Exceptions

- [ ] Every exception has an owner, approval, issue/ticket, and explicit scope?
- [ ] Exceptions carry expiration dates, review schedules, and removal conditions?
- [ ] Compensating controls exist (RBAC, NetworkPolicy, node isolation, audit)?
- [ ] Tenants cannot self-apply exemption labels/annotations?
- [ ] ServiceAccount/username exemptions checked for impersonation and token paths?
- [ ] Exempt namespaces cannot be abused by unrelated workloads?
- [ ] Policy exceptions do not inadvertently expose Secrets, CRDs, or RBAC resources?
- [ ] Dashboards track traffic falling inside exempted scope?
- [ ] Negative tests confirm non-exempt namespaces remain enforced?
- [ ] GitOps/source-of-truth enforces automated or tracked revocation?

### 24.3. Preventing Self-Deadlock

- [ ] Does the webhook avoid matching its own Pods, Services, and Secrets?
- [ ] Does the webhook backend run in its own isolated namespace with strict boundaries?
- [ ] Can certificate rotation succeed even if the webhook is temporarily unavailable?
- [ ] Does the webhook have multiple replicas, cross-node spread, readiness probes, and PDBs?
- [ ] Can `kube-apiserver` reliably route HTTPS to the webhook Service under the provider architecture?
- [ ] Are EndpointSlices and Service selectors monitored continuously?
- [ ] Do CNI/DNS, Secret mounts, and other admission webhooks introduce zero dependency cycles?
- [ ] Webhook startup/rollout does not wait on itself?
- [ ] Can the GitOps controller still recover policy configs during backend failure?
- [ ] Are break-glass owners, approvals, auditing, timeboxes, and restore drills in place?
- [ ] Are alerts tested for cert expiry, fail-open events, and timeout spikes?
- [ ] Does an out-of-band recovery runbook exist if the API server cannot patch the webhook?

### 24.4. Test Matrix

- [ ] Positive tests for compliant objects?
- [ ] Negative tests for violating objects with clear messages?
- [ ] Warn/Audit verification prior to Deny?
- [ ] `CREATE`, `UPDATE`/`PATCH`, and `DELETE` tested where in scope?
- [ ] Objects missing labels or nested fields tested?
- [ ] `oldObject`/`newObject` and selectors tested on `UPDATE`?
- [ ] Equivalent API versions and subresources tested?
- [ ] Out-of-scope and exempted namespaces tested?
- [ ] Controller Pod creation tested after Deployment acceptance?
- [ ] Server-side dry-run tested with accurate `sideEffects`?
- [ ] Webhook outages/TLS errors/timeouts tested **strictly in isolated staging**?
- [ ] Multiple webhooks and combined admission policies tested?
- [ ] Rollback and re-enabling enforcement tested after break-glass?
- [ ] API latency SLOs, controller readiness, and volume/network behavior verified?

### 24.5. Deployment and Post-Rollout Verification

- [ ] Policies/Bindings/WebhookConfigurations go through PR review rather than ad hoc live patches?
- [ ] Sources of desired state and ownership established for certs, Secrets, and Namespace labels?
- [ ] Controller Pods/Services Ready before expanding scope or enabling `Fail`?
- [ ] Canary namespaces and staged cohort rollouts defined?
- [ ] API/CRD/CEL versions verified compatible with the cluster?
- [ ] Metrics tracking webhook errors, latency, rejections, fail-open counts, and exemptions?
- [ ] Alerts configured for ReplicaSet `FailedCreate` stalling Deployment rollouts?
- [ ] Audit logs retained with proper redaction?
- [ ] Latency/cost impact on the API write path evaluated against SLOs?
- [ ] Audit data available to reconcile requests admitted during fail-open windows?
- [ ] Cluster/provider upgrade plans include revalidating policy semantics?
- [ ] Postmortems eliminate newly discovered dependency cycles?

## 25. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Policy deny and webhook timeout are the same error." | Deny is an intentional decision; timeout is a backend call error. |
| "`failurePolicy: Ignore` ignores all denies." | `Ignore` governs call/evaluation failure semantics, never valid policy denials. |
| "`Fail` is always better." | Fail-closed demands HA, tight scope, and clean recovery paths. |
| "`Ignore` is always safe because it prevents downtime." | It can silently fail-open and skip security enforcement. |
| "A down webhook never affects running controllers." | Controllers spawning Pods or making API writes can get blocked. |
| "Changing policy automatically deletes old Running Pods." | Admission does not automatically evict existing Pods. |
| "If Deployment creation passes, Pod creation will pass." | ReplicaSet Pod `CREATE` goes through admission separately. |
| "`objectSelector` is a secure boundary." | Labels can often be altered by callers, inviting bypass. |
| "A rule requiring an owner label should only match objects carrying that label." | False: objects omitting the label will never invoke the webhook. |
| "`namespaceSelector` filters every cluster-scoped request identically." | Namespace selection has special semantics; it cannot arbitrarily guard cluster objects. |
| "`matchConditions` needs no missing-field guards." | Unhandled CEL errors can alter admission decisions; test thoroughly. |
| "A `CREATE` policy automatically covers `UPDATE`/`PATCH`." | Operations must be matched explicitly. |
| "`Exact` is always safer than `Equivalent`." | `Exact` can miss equivalent API versions. |
| "Setting `resources: [*]` only hits one Deployment." | Wildcards match unintended resources and subresources broadly. |
| "External webhooks behave identically to CEL VAP." | VAP runs inside the API Server; webhooks add Service/TLS/network dependencies. |
| "Mutating webhooks run strictly once." | Reinvocation can happen depending on mechanics and version. |
| "Mutating webhooks do not need idempotency." | Non-idempotent logic causes duplicate fields and conflicts. |
| "Validating webhooks should patch objects missing a label." | They return allow/deny; mutation belongs in a separate mechanism. |
| "`sideEffects: None` is just a flag to make dry-run succeed." | It must reflect true behavior with zero external side effects. |
| "Client dry-run validates API server policies." | Use server-side dry-run instead. |
| "Dry-running a policy manifest activates the rule." | Dry-run only validates the manifest; it is not applied. |
| "Audit violations always appear in `kubectl get events`." | Kubernetes API audit logs differ from Kubernetes Events. |
| "Creating a VAP enforces it across all namespaces." | VAP requires a Binding and scoped selectors. |
| "A Warn VAP Binding denies invalid requests." | Warn/Audit carries no Deny action. |
| "Deny, Warn, and Audit can always be combined freely." | The API schema restricts valid combinations. |
| "An `approved` label cannot be forged by users." | Labels require RBAC/admission protection to be trusted. |
| "Exceptions do not need expiration dates." | Every exception needs an owner, expiry, review, and rollback plan. |
| "Adding `skip-policy` annotation bypasses PSA/webhooks automatically." | Only works if a policy explicitly reads it—and creates bypass risk. |
| "RuntimeClass/namespace exemptions are safe for every tenant." | Must restrict who can deploy there and assess side effects. |
| "Having Ready Service endpoints proves TLS certs are valid." | SAN, CA chain, or expiration can still be broken. |
| "Pod Running proves `kube-apiserver` can call the Service." | Control-plane routing uses a different network path. |
| "`port-forward` from a laptop proves webhook reachability." | Two completely different network paths. |
| "A PDB guarantees webhook endpoints never disappear." | PDBs do not protect against node crashes or zone outages. |
| "Scaling the webhook Deployment fixes call failures." | Under self-deadlock, new replacement Pods are also rejected. |
| "Disabling the webhook is the best fix for bad certs." | Prefer fixing the backend/cert; use break-glass only under approval. |
| "Updating `caBundle` removes the need to check cert SANs." | Both trust chain and Service DNS SAN must match. |
| "Cranking up `timeoutSeconds` fixes DNS/TLS failures." | It only slows all API writes without fixing the root cause. |
| "GitOps can auto-fix a broken webhook blocking API writes." | GitOps also relies on API writes and can be blocked too. |
| "Having `cluster-admin` bypasses every admission policy." | Authorization privileges do not automatically exempt objects from admission. |
| "Permission to create VAP grants freedom to edit production policies." | Governance, approvals, and scope controls still govern changes. |
| "Webhook logs can dump raw full objects safely." | Logs risk leaking Secrets, tokens, and sensitive data. |
| "VAP returning false has a totally different policy goal than webhook `allowed=false`." | Both are validation outcomes, differing in actions/scope mechanisms. |
| "A new policy only needs one positive Pod CREATE test." | Must test positive/negative, updates, scope, failures, and recovery. |
| "Kubernetes upgrades never affect match or version behavior." | Schemas and semantics evolve; run regression tests. |
| "Adding nodes fixes `failed calling webhook` errors." | Admission fails before scheduling, typically over backend/TLS/network issues. |
| "Seeing no warnings proves objects are compliant." | The policy may not match or the client may suppress warnings. |
| "Deleting a lab namespace is always safe cleanup." | Verify sole ownership and resource contents before deleting. |

## 26. Self-Check Questions

1. How does admission differ from RBAC authorization and Pod scheduling?
2. How do mutating and validating webhooks differ in how they affect an object?
3. Which external webhook dependencies does CEL `ValidatingAdmissionPolicy` eliminate?
4. Why does checking an owner label fit VAP better than deploying a dedicated HTTP webhook?
5. Which primary fields in `ValidatingWebhookConfiguration` govern how the API Server calls a webhook?
6. How do `failurePolicy: Fail` and `Ignore` handle webhook errors?
7. With `Ignore`, does the API Server ignore a valid `allowed=false` response?
8. Why can `Fail` trigger an outage even when the security rule itself is valid?
9. Why do excessive webhooks raise latency and risk for API writes?
10. Which signals should inform setting `timeoutSeconds`?
11. How do `namespaceSelector`, `objectSelector`, and `matchConditions` differ?
12. Why can an `objectSelector` matching the target label create a policy bypass?
13. Can `namespaceSelector` act as a general filter for all cluster-scoped objects?
14. How must CEL conditions guard against absent or null fields?
15. What does `matchPolicy: Equivalent` mean compared to `Exact`?
16. Why can a webhook matching `CREATE` but not `UPDATE` be bypassed?
17. Which subresource must be matched explicitly if a rule governs `deployments/scale`?
18. Why should you avoid `resources: ["*"]` on a policy intended only for Deployments?
19. What owner, expiration, and risk-assessment details must a minimal exception include?
20. What goes wrong if tenants can freely set an exemption label themselves?
21. Why is exempting a shared system namespace hosting mixed apps risky?
22. How do user/ServiceAccount exemptions intersect with impersonation and token requests?
23. Which dependency loops prevent a broken webhook from starting replacement Pods?
24. What happens if a fail-closed webhook inspects Pod `CREATE` for its own backend?
25. Why can certificate rotation lock up when a webhook already has TLS errors?
26. What must be aligned across Service DNS name, serving cert SAN, and `caBundle`?
27. Why does a successful laptop `port-forward` not prove `kube-apiserver` connectivity to a webhook?
28. How do `no endpoints`, `x509`, and `context deadline exceeded` point to distinct root causes?
29. How do you distinguish a legitimate policy denial from an unavailable webhook backend?
30. Why are ReplicaSet `FailedCreate` Events more useful than describing a Pod when no Pod exists yet?
31. Should `kube-system` or `policy-system` automatically be exempt from every webhook?
32. In what order should a policy service be bootstrapped before registering a `Fail` webhook?
33. What HA considerations apply to webhook backend replicas, readiness probes, PDBs, and node placement?
34. How do `sideEffects: None` and `NoneOnDryRun` differ in handler guarantees?
35. What fails if a mutating webhook injects a sidecar again on every reinvocation?
36. Why should an admission handler avoid making synchronous Kubernetes API writes?
37. How must `AdmissionReview` responses handle `UID`?
38. Which fields must be redacted rather than logged verbatim by webhooks?
39. What can Tier A of the lab accomplish without cluster-scoped permissions?
40. Why does server-side dry-run of a policy manifest not put the policy into effect?
41. How does `ValidatingAdmissionPolicy` differ in role from `ValidatingAdmissionPolicyBinding`?
42. Why did the lab Binding start with `Warn/Audit` rather than `Deny`?
43. Once switched to `Deny/Audit`, what happens to a ConfigMap lacking an owner label?
44. Why does testing `UPDATE` require an existing object and a true update operation?
45. If the lab policy emits no warnings, what should you inspect before declaring the policy broken?
46. Why must break-glass require approvers, a short timebox, and a rollback plan?
47. When a webhook goes down, how can patching `failurePolicy` to `Ignore` create a security gap?
48. If GitOps keeps reverting an emergency patch, how must source of truth be handled?
49. How do you verify after recovery that `Deny` policies block noncompliant requests again?
50. What are the three most critical operational metrics for spotting webhook self-deadlock risk early?
51. Are existing Running Pods automatically deleted when a new admission policy takes effect?
52. How does a governed admission exception differ from a user-added `approved` annotation?
53. Why do raising HPA replicas or adding nodes not resolve an admission rejection?
54. Which failure tests belong strictly in isolated staging rather than a shared cluster?
55. Outline a rollout plan from observation to enforcement alongside a recovery plan if webhook TLS breaks.

**Key takeaway:** **Admission policies are trustworthy only when paired with thorough testing and safe recovery paths.** For external webhooks, define exact **resource/operation/namespace scope**, tune **timeouts and `failurePolicy`** to risk, maintain **Service/TLS/backend HA**, and **never match the API writes needed to recover the webhook itself**. Exceptions require **narrow scope, owners, approval, expiration, auditing, and compensating controls**; user-editable object labels never make secure exemptions. Test **positive/negative cases, CREATE/UPDATE, selectors, server dry-run, outage/TLS failures, and rollback**. Prefer **ValidatingAdmissionPolicy CEL** where appropriate to cut webhook dependencies for straightforward checks; roll out **Warn/Audit before Deny**, expanding only on proven environments. During incidents, distinguish **valid policy denials** from **unavailable webhooks**; enforce pre-approved, time-boxed break-glass with clear restoration steps.
