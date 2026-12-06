# Rolling Out Admission Policies from Observation Mode to Enforced Blocking in Kubernetes

## Learning Objectives

An admission policy that looks sound on paper can still become a **deployment incident** if blocking mode is enabled immediately on a live cluster serving users. For example, a requirement forcing every Pod to run non-root can prevent a ReplicaSet from creating Pods after a Deployment rollout, or cause a CronJob to fail on its next scheduled run. Meanwhile, existing Pods may remain Running, masking the incident until scaling or recovery is needed.

This lesson belongs to the **Admission and Policies** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, aiming to build an understanding of Kubernetes orchestration from Pod, Deployment, Service, networking, storage, scheduling, and RBAC to autoscaling; and to deploy, update, monitor, and troubleshoot workloads according to desired state and safe operating principles.

**Core task:** turn a governance requirement into a measurable policy, run it in **observation mode first**, remediate valid violations, test on a small cohort, and then **enable controlled blocking**, accompanied by a rollback plan. Do not equate "a policy is installed" with "the policy is correct or actively protecting the cluster".

After this lesson, you will be able to:

1. Describe the flow authentication → authorization → mutation → validation/admission and where policies take effect.
2. Distinguish **audit, warn, dry-run, and deny/enforce** across Pod Security Admission (PSA), CEL-based ValidatingAdmissionPolicy (VAP), admission webhooks, and policy engines.
3. Design a policy with precisely defined **target objects, API operations, namespace scope, exemptions, and owners**.
4. Build an **inventory → observe → remediate → canary → enforce → monitor** rollout plan with go/no-go criteria and an emergency stop procedure.
5. Understand `ValidatingAdmissionPolicy` and `ValidatingAdmissionPolicyBinding`: `validations`, `matchConstraints`, `matchResources`, `validationActions`, and `failurePolicy`.
6. Distinguish rule logic errors, webhook reachability failures, RBAC errors, and application failures after a Pod has already been admitted.
7. Practice on a lab namespace: test PSA at warn/audit before enforce; and, if platform permissions allow, demonstrate transitioning VAP from `Warn/Audit` to `Deny/Audit` using ConfigMaps.
8. Measure impact on Deployments, Jobs/CronJobs, HPA, API latency, and recoverability instead of only checking the result of a single `kubectl apply` command.

## 1. Where Does Admission Sit as a Control Gate?

### 1.1. Placing Admission in the Kubernetes API Request Pipeline

~~~mermaid
flowchart LR
    A["kubectl / Operator / Controller"]
    B["Authentication<br/>Verify identity"]
    C["Authorization<br/>RBAC and authorizer"]
    D["Mutating admission<br/>default/patch"]
    E["Validating admission<br/>check policy"]
    F["Persist object<br/>desired state"]
    G["Controller / Scheduler / Kubelet<br/>execute reconciliation"]
    A --> B --> C --> D --> E --> F --> G
~~~

This is a **conceptual diagram** and does not depict every ordering detail of the API server or each individual admission plugin. Meaning:

- **Authentication** identifies the sender of the request or the ServiceAccount.
- **Authorization** decides whether that identity is permitted to call that verb/resource/namespace.
- **Mutating admission** can modify the object according to rules (for example, adding a sidecar or default fields).
- **Validating admission** checks whether the proposed state satisfies governance conditions.
- Only after the request is accepted and persisted to API storage does the **controller** continue reconciling to create Pods, mount volumes, or schedule workloads.

An admission policy is **not** a controller that automatically modifies all existing objects. It is typically evaluated when a **matching API request** passes through, such as Pod or ConfigMap CREATE/UPDATE; behavior for DELETE/CONNECT depends on the rules and capabilities of the policy type.

### 1.2. API Permission and Validity Are Two Separate Questions

For example:

~~~text
User has RBAC "create pods" in namespace A
  └─ Authorization: allow
       └─ Admission policy requires runAsNonRoot
            ├─ PodSpec complies: object may be accepted
            └─ PodSpec violates: request is denied when enforced
~~~

Therefore, `kubectl auth can-i create pods -n A` returning `yes` does **not** prove a Pod will be accepted by admission; and a `Forbidden` error is not automatically caused by RBAC. You must read the message from the API server or controller Events.

### 1.3. Common Targets Enforced at Admission

| Policy Objective | Objects to Examine | Risk If Enforced Without Testing |
|---|---|---|
| Pods must not run privileged/hostPath | PodSpec and all container slots | Node agents or init containers cannot be recreated. |
| Images must come from approved registries | Pods/templates after mutation | Rollouts/Jobs are rejected due to helper or sidecar images. |
| Require ownership labels/annotations | ConfigMap, Deployment, Pod, CRD | Controllers fail to create objects because they lack the required label. |
| Limit replica count | Deployment/StatefulSet UPDATE | HPA or scale/rollout workflows get blocked. |
| Block LoadBalancer outside allowed environments | Service CREATE/UPDATE | Ingress/Gateway dependent Services cannot be deployed. |
| Require requests/limits | Containers and init containers | Quota/resource policies conflict with existing charts. |
| Forbid `:latest` or require image digest | Pod CREATE/UPDATE | Image tags in sidecars/Jobs have not been updated yet. |
| Restrict PVC/StorageClass | PVC/Pod volume refs | Stateful workloads fail to start after failover. |

**Choose policies based on real risk**, rather than bundling everything into one monolithic rule. Each rule needs a clear error message, an owner, a test suite, and a violation-handling workflow.

## 2. Mechanisms Supporting Observation and Blocking

### 2.1. Overview

| Mechanism | Policy Definition | Observe Before Blocking | Blocking Mode | Notable Limitations |
|---|---|---|---|---|
| **Pod Security Admission (PSA)** | Pod Security Standards levels per namespace | `warn`/`audit` labels | `enforce` label | Restricted to PSS levels; cannot write arbitrary conditions; policy applies at namespace granularity. |
| **ValidatingAdmissionPolicy (CEL)** | `ValidatingAdmissionPolicy` + `ValidatingAdmissionPolicyBinding` | `validationActions: [Warn, Audit]` | `[Deny, Audit]` or `[Deny]` | Depends on API/version; does not mutate; scope must be designed carefully. |
| **Validating admission webhook** | Service/webhook and admission configuration | Webhook **with observation mode built by the implementing team**, or tools on top supporting Audit | Returns `allowed: false` on rule violation | Timeout, TLS, availability, control-plane networking; `failurePolicy` only governs webhook call errors. |
| **Kyverno** (if installed) | Policy CRDs depending on Kyverno version | Audit/background reporting depending on policy type/version | Enforce per policy/version | Depends on controller, webhook/CRDs, and specific exception mechanisms. |
| **OPA Gatekeeper** (if installed) | ConstraintTemplate + Constraint | `dryrun`/audit depending on version | `deny` per constraint | Has its own inventory/constraint scope and lifecycle; version must be checked. |

Do not assume a cluster already has Kyverno, Gatekeeper, or custom admission webhooks installed. You can use PSA or VAP **without installing an additional policy engine** if the native Kubernetes features meet the requirement.

### 2.2. "Observation" Can Take Multiple Signal Forms

| Signal | Source | What It Proves | What It Does **Not** Prove |
|---|---|---|---|
| **HTTP Warning** | PSA `warn` or VAP `Warn` | A request was evaluated and had a violation | Does not mean the request was blocked or warnings were centrally stored. |
| **Audit annotation** | PSA `audit` or VAP `Audit` | The system can record violations in audit events | Does not guarantee operators can read them if the audit pipeline is disabled or not persisted. |
| **Policy report** | Policy engine with reporting | Snapshot/policy evaluation within controller-managed scope | Does not replace actual API request checks at admission time. |
| **Server-side dry-run** | `kubectl apply --dry-run=server` | Sample request checked by API server and dry-run-compatible admission handlers | Does not guarantee image pull, runtime, or Pod readiness after creation. |
| **Deny error** | PSA enforce / VAP Deny / validating webhook | A specific request was rejected | Does not prove previously running resources have been fixed or deleted. |
| **Events/Status** | ReplicaSet / Job / Controller | Controller failed to create/update the resource as desired | Does not replace auditing the root cause or prove failure came from a single rule. |

In a rollout plan, "Audit is enabled" is **not enough**: you must prove someone can view, classify, and act on the reports; do not let violations flood logs endlessly.

### 2.3. Audit/Warn Does Not Test All Existing State

A policy enabled in observation mode **does not automatically rescan every stored object** with the same semantics as a CREATE/UPDATE request, unless a policy engine provides a separate background scan mechanism. Therefore:

- Inventory workloads and templates (Deployment/StatefulSet/CronJob/Operator), not only current Pods.
- Generate **representative** requests in staging or use server dry-run with realistic permissions and API versions.
- Measure infrequent operations: scale-out, failover, periodic CronJobs, certificate rotation, upgrades.
- If a policy only checks `CREATE` and not `UPDATE`, old objects modified later may not be evaluated as expected.

### 2.4. Admission Policies Do Not Equal Complete Security

A Pod passing Restricted or a ConfigMap carrying an `owner` label can still contain sensitive data, vulnerable images, overly broad ServiceAccount RBAC, or unrestricted egress. Admission is one layer of **defense in depth** alongside RBAC, NetworkPolicy, image provenance, Secret management, node hardening, backups, and runtime monitoring.

## 3. Phased Rollout Workflow

### 3.1. Six-Step Roadmap

~~~mermaid
flowchart LR
    A["1. Inventory<br/>scope and owner"]
    B["2. Observe<br/>warn/audit"]
    C["3. Remediate<br/>fix violations"]
    D["4. Canary<br/>small cohort"]
    E["5. Enforce<br/>gated deny"]
    F["6. Monitor<br/>SLO and rollback"]
    A --> B --> C --> D --> E --> F
~~~

| Phase | Actions | Evidence Required Before Passing Gate |
|---|---|---|
| **Inventory** | List API types, namespaces, owners, controllers, existing objects, and exemptions | List of affected resources/flows and accountable owners. |
| **Observe** | Enable Warn/Audit or dryrun; no Deny yet | Sample dashboard/logs, count of evaluated requests, classified false positives and violations. |
| **Remediate** | Fix images, manifests, labels, webhook/policy logic; establish time-bound exceptions | Valid workloads pass policy; intended dangerous operations would be blocked. |
| **Canary** | Enable Deny in approved test namespace/tenant using exact selectors | Deployments/Jobs/HPA and sensitive API operations work; rollback has been rehearsed. |
| **Enforce** | Expand by namespace/cohort after approval | No spike in API errors, FailedCreate, rollout duration, or SLO breaches. |
| **Monitor** | Track policy denials, audit, latency, exceptions, and drift | Alerts, runbooks, and a review/policy-upgrade cycle in place. |

For **high-risk** policies (image signatures, workload security, Secret access, storage systems), multiple iterations between phases may be needed rather than a single label-flip window.

### 3.2. Define the Policy Using a Test Contract

Before writing CEL/YAML, document:

~~~text
Policy ID: require-owner-label
Objective: every ConfigMap managed by the lab team must have label owner=team-lab
Resource: core/v1 configmaps
Operations: CREATE, UPDATE
Namespace scope: only lab namespaces with label policy-lab.example.com/selected=true
Expected valid: ConfigMap owner=team-lab
Expected invalid: owner missing/wrong
Excluded: other resources, DELETE, unselected namespaces
Rollout: Warn+Audit -> Deny+Audit
Owner: platform-policy team
Observation: admission warnings/audit events + dashboard
Rollback: switch Binding back to Warn+Audit or disable approved scope
Acceptance: does not block valid requests; violating requests blocked in canary
~~~

In production, also add SLO criteria, number of affected namespaces, change ticket, on-call owner, and exception review intervals. Do not copy a policy broader than the tested use cases.

### 3.3. Control Your Observation Data Sources

A policy might show few violations because:

- Most workloads were not rolled out during the measurement window.
- Controllers create Pods via a different path than the simulated request.
- Requests were rejected by RBAC or another admission layer **before** the measured rule ran.
- Namespace/object selectors failed to match due to incorrect labels.
- The audit pipeline did not persist annotations, or dashboards filtered out warnings.
- The webhook was unavailable while configured with `failurePolicy: Ignore`.
- An identity/namespace group fell under an exemption.

Therefore, "0 violations in 24 hours" does **not automatically** mean 100% workload compliance. You must measure **coverage** (how many requests/objects/segments were actually evaluated), not just violation counts.

## 4. Designing Scope, Exemptions, and Rollout Risk

### 4.1. Specify Who, Which Resources, and Which Operations

| Scope Dimension | Verification Question |
|---|---|
| API group/version/kind | Does the rule apply to `pods`, `deployments.apps`, or a specific CRD? |
| Operation | Should `CREATE`, `UPDATE`, `DELETE`, or `CONNECT` be inspected? |
| Scope | Namespaced or Cluster-scoped? Are there system namespaces that must be excluded? |
| Namespace selector | Labels sit on the **Namespace**—who has permission to modify them? |
| Object selector | Labels sit on the resource—can the resource **evade policy by omitting the label**? |
| User/Group/ServiceAccount | Are exemptions needed for runtime identities, controllers, or pipelines? |
| Admission order | Does a mutating webhook add labels/sidecars **before** validation? |
| Failure behavior | How are rule false, CEL errors, webhook timeouts, and backend outages handled differently? |
| Existing objects | Is the rule checked on updates? Is there a background scan? |
| Controllers | How will HPA, ReplicaSet, Job, CronJob, and Operators create/update objects? |

A policy selecting via `objectSelector` on a user-supplied label can be **bypassed by simply omitting that label**. If the goal is "every ConfigMap in the namespace must have an owner", scope should rely on a platform-managed **namespaceSelector** and check the object's own label inside the validation expression.

### 4.2. Exemptions Must Be Narrow, Owned, and Time-Bound

Avoid:

~~~text
except namespace "*"
except user "system:serviceaccounts"
skip all DELETE/UPDATE without investigation
~~~

just to reduce alert noise. If an infrastructure workload cannot comply, record the specific identity/namespace/resource, technical reason, conditions, and **review date**. System namespaces are not automatically trustworthy, yet a mis-scoped admission policy can block the very controllers recovering the cluster.

### 4.3. Distinguish Policy Violations from Policy Infrastructure Failures

**Policy violation:** proper evaluation, e.g., `owner != team-lab`; as intended, `Deny` should reject the request.

**Policy evaluation/call error:** unhandled missing field in CEL, misconfigured policy, webhook timeout, TLS error, or unreachable service. Depending on `failurePolicy` and `validationActions`, errors may be ignored, warned on, or cause the request to be rejected.

These two signal categories must be reported separately: do not count a webhook outage as "applications violating policy", and do not label an explicit policy deny as "webhook fail-open".

## 5. ValidatingAdmissionPolicy (CEL): Keep the Rule Fixed, Change Actions Per Phase

### 5.1. When Should You Consider VAP?

`ValidatingAdmissionPolicy` is a built-in admission mechanism using **Common Expression Language (CEL)** to inspect objects without deploying a separate HTTP webhook service. The `admissionregistration.k8s.io/v1` API is stable in Kubernetes versions supporting VAP (GA since Kubernetes v1.30); always **verify API and admission controller support** on the target cluster.

VAP is generally well suited for relatively clear rules based on information available in the admission request, for example:

- ConfigMap/Deployment must carry an owner label.
- Deployment replica counts must not exceed approved limits.
- Certain Pod spec fields are disallowed within a given scope.
- Values in `object`/`oldObject` satisfy constraints expressible in CEL.

For policies requiring external service calls, dynamic data lookups, or complex mutation, evaluate the appropriate mechanism; do not force complex business logic into a long, hard-to-audit CEL expression.

### 5.2. Separate Policy Definition from Binding

~~~mermaid
flowchart LR
    P["ValidatingAdmissionPolicy<br/>matchConstraints + CEL rule"]
    B["ValidatingAdmissionPolicyBinding<br/>scope + validationActions"]
    N["Selected lab namespace"]
    Obj["ConfigMap CREATE/UPDATE"]
    R["Warn/Audit or Deny/Audit"]
    P --> B
    B --> N
    N --> Obj
    B --> R
~~~

**`ValidatingAdmissionPolicy`** defines the rule and the set of requests it can inspect. **`ValidatingAdmissionPolicyBinding`** selects that policy, can **narrow scope** via `matchResources`, and decides how validation failures are handled via `validationActions`.

Both policies and bindings are **cluster-scoped resources**. A policy affects only the lab namespace when **rules and binding selectors** are designed and tested properly; this does **not** mean it is a namespaced resource that anyone can create.

### 5.3. Example Policy Checking ConfigMap Owner Labels

**The following example is only for test clusters and users authorized to manage cluster-scoped admission policies**. Do not apply policies directly in production just to practice commands.

Save as `policy.yaml`:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-owner-label.admission-lab.example.com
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
    - expression: >-
        has(object.metadata.labels) &&
        'owner' in object.metadata.labels &&
        object.metadata.labels['owner'] == 'team-lab'
      message: "ConfigMap must have metadata.labels.owner=team-lab"
~~~

Part-by-part breakdown:

| Field | Role |
|---|---|
| `metadata.name` | **Cluster-scoped** policy name, intentionally using a lab-specific domain. |
| `failurePolicy: Fail` | CEL/policy evaluation errors may be handled as failures when binding actions allow; **does not turn Warn into Deny by itself**. |
| `matchConstraints.resourceRules` | Only evaluates core/v1 `configmaps` on `CREATE`/`UPDATE` requests with `Namespaced` scope. |
| `validations[].expression` | Returns a boolean checking that the label exists and equals `team-lab`. |
| `validations[].message` | Tells the object creator how to fix the violation. |

The expression uses `&&` short-circuiting so it does not access the labels map when that field is absent. When a ConfigMap lacks the owner label or has a different value, validation returns `false`.

**Do not confuse this with checking Deployment/Pod templates:** this policy matches **ConfigMap objects directly**. It does not inspect Pods, does not inspect all Kubernetes resources, and does not scan already-stored ConfigMaps.

### 5.4. Observation Binding: `Warn` and `Audit`

Save as `binding-observe.yaml`:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-owner-label-lab-binding
spec:
  policyName: require-owner-label.admission-lab.example.com
  validationActions:
    - Warn
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        policy-lab.example.com/selected: "true"
~~~

Only ConfigMap requests matching `matchConstraints` **and** targeting namespaced objects in a namespace labeled `policy-lab.example.com/selected=true` fall within this binding's scope. Therefore, adding that label to another namespace is **a protection-scope change** that requires review.

Meaning of actions:

- `Warn`: a failed validation is returned to the client as a warning; by itself it does not block the request.
- `Audit`: attaches validation-failure metadata to the audit event so the audit system can collect it.
- Omitting `Deny` at this stage allows noncompliant requests **to proceed**, while observing their frequency and reasons.

**Warning:** if another admission component already blocks the request (RBAC, PSA, webhook, or another policy engine), having VAP in Warn/Audit does not guarantee the request will succeed.

### 5.5. Blocking Binding: `Deny` and `Audit`

After testing and obtaining approval, use the same `policyName` and keep the same selectors, changing only the actions:

Save as `binding-enforce.yaml`:

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-owner-label-lab-binding
spec:
  policyName: require-owner-label.admission-lab.example.com
  validationActions:
    - Deny
    - Audit
  matchResources:
    namespaceSelector:
      matchLabels:
        policy-lab.example.com/selected: "true"
~~~

Expected results:

- ConfigMap with `owner: team-lab`: passes validation, though still subject to other authorization/admission layers.
- ConfigMap missing or having the wrong owner: `CREATE`/`UPDATE` request **is rejected** in matching namespaces.
- ConfigMap in a namespace without the matching label: neither allowed nor blocked by **this binding** (other policies may still apply).
- `DELETE`: not in the example policy's `operations`; not blocked by this rule.

Do not use `validationActions: [Deny, Warn]`: Kubernetes does not allow combining `Deny` and `Warn` in the **same binding**, because it would duplicate the failure message in both the response and warning headers. `Deny + Audit` is valid and useful for continuing to record violations during enforcement.

### 5.6. `failurePolicy` Is Not `validationActions`

This is the most common source of rollout mistakes:

| Scenario | `validationActions: [Warn, Audit]` | `validationActions: [Deny, Audit]` |
|---|---|---|
| CEL evaluates cleanly, returns `true` | No violation reported; other layers still run | Not blocked; other layers still run |
| CEL evaluates cleanly, returns `false` | Emits warning/audit; not blocked by this VAP | **Rejects request**, audited if pipeline supports it |
| CEL/config hits an error and `failurePolicy: Fail` | Error handled via Warn/Audit | **May reject request** via Deny/Audit |
| CEL/config hits an error and `failurePolicy: Ignore` | Ignores errors from this VAP | Ignores errors from this VAP; does **not** ignore a valid `false` validation result |

`failurePolicy: Fail` **does not reject all requests when the binding is only Warn/Audit**. It decides whether evaluation errors flow into `validationActions`; `Deny` is what actually blocks when a rule fails.

Conversely, `failurePolicy: Ignore` **does not turn** a validation returning `false` into a pass. It applies to **errors** (parse/type/runtime/misconfiguration), not valid boolean false outcomes.

When switching to Deny, a rare CEL error, a rule referencing an absent field, or misconfigured parameters can reject requests if `Fail` is set. Therefore, test **rule error paths** as well, not only an object with a wrong label.

### 5.7. Options Around Parameters and Multiple Bindings

VAP can use `paramKind` and binding `paramRef` to configure thresholds by environment, such as max replicas per tier. This is more flexible than hardcoding many CEL expressions, but increases failure modes: missing parameter resource, wrong referenced namespace, authorization issues, or incompatible configuration.

For a first lab, **do not use parameters** so reference errors are not mixed with validation logic. When using them in production:

- Define the owner of the parameter CRD/object and change policy for its values.
- Check `parameterNotFoundAction`, behavior when parameters are missing, read permissions, and scope.
- If **multiple bindings** match the same request, understand that multiple evaluations can apply simultaneously. One Deny binding can block the request even if another binding is Warn/Audit.
- Do not create a new binding to "turn on Deny" while forgetting the old binding; when a clean auditable transition is needed, inventory all bindings referencing the same policy.

### 5.8. CEL Limitations and Post-Mutation Behavior

An expression accessing `object` inspects the object's state at the moment admission evaluation runs. Prior mutating admission may modify labels or add fields, so:

- Compare the **original manifest** against the **actual post-mutation object evaluated at admission** using available tools/signals.
- With label-injecting webhooks, decide whether the policy validates the final state or requires users to declare it in source manifests.
- Do not write CEL depending on an optional field without guarding with `has()` / proper conditions.
- Test CREATE/UPDATE when fields are set, unset, of an unexpected type, or against older resource versions.
- Avoid long, computationally expensive expressions; CEL enforces cost/complexity budgets to protect the API server.

**VAP is a validating policy and does not modify objects**. Automatically adding labels before validation is a mutation problem requiring a separate supported mechanism, not an effect of `validationActions`.

## 6. Pod Security Admission: Observe Restricted Before Enforcing

### 6.1. A Different Mechanism, the Same Rollout Mindset

Pod Security Admission (PSA) applies **Pod Security Standards** at `privileged`, `baseline`, and `restricted` levels configured per namespace. PSA does not require operators to write CEL for every Pod field; it checks against Kubernetes' standard profiles.

Example configuration:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: admission-rollout-lab
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
~~~

In this state:

- Evaluated Pods failing **Baseline** are rejected by `enforce=baseline`.
- Pods passing Baseline but violating **Restricted** may still be accepted, with warnings/audits generated by `warn/audit=restricted`.
- These labels do not imply Pod images are trusted, RBAC is safe, egress is restricted, or volumes have proper permissions.

Once workloads are remediated and tested, promote `enforce=restricted` under change control. Consider **pinning `*-version` to a supported Kubernetes minor version** instead of leaving `latest` in production, because rule sets can change during API server upgrades.

### 6.2. Scope Differences Compared to VAP

| Aspect | PSA Namespace Labels | VAP Binding `namespaceSelector` |
|---|---|---|
| Who writes the rules? | Kubernetes publishes Pod Security Standards | Platform team writes CEL expressions. |
| Primary target | Pod security fields per PSS | Any resource/request matched by VAP, e.g., ConfigMap/Deployment/CRD. |
| Enabling observation | `warn` and `audit` | `validationActions: [Warn, Audit]` |
| Enabling blocking | `enforce` level | `validationActions: [Deny, Audit]` |
| Policy unit | Namespace and API server PSA config | Cluster-scoped Policy + Binding, selectors/matchConstraints |
| Scope-change risk | Changing namespace labels or exemptions | Changing policy, binding selectors, or adding bindings |

Do not put `pod-security.kubernetes.io/enforce` expecting ConfigMap owner-label rules: PSA does not do that. Do not put `validationActions: [Deny]` into Namespace labels: that is a VAP Binding field.

### 6.3. Changing Labels May Warn About Existing Pods, but Does Not Evict Them

When updating `enforce`/version labels, PSA may evaluate existing Pods and return warnings to the user modifying the namespace. However, **changing labels does not automatically delete old Pods** just because they fail the new PSS level.

Risk surfaces when:

- Deployments roll out and ReplicaSets need to create Pods.
- HPA scales up replicas during traffic spikes.
- CronJobs execute after a long interval without running.
- A node disconnects and Pods are recreated by schedulers/controllers.
- An Operator reconciles and spawns Pods/Jobs with an incompatible init container.

That is why pilots must include **creating new Pods from controller templates**, not only checking the status of currently Running Pods.

### 6.4. Do Not Use Warn Mode as a Security Shield

`warn=restricted` **does not reject** Pods violating Restricted while `enforce` remains Baseline or Privileged, unless another admission layer rejects them. A namespace with good warn/audit visibility that never remediates or enforces accumulates **policy debt**; establish deadlines, owners, and promotion criteria.

If node agents need exceptions, separate them into dedicated namespaces/security domains; do not downgrade an entire application namespace to `enforce=privileged` just to keep one specialized Pod running.

## 7. Admission Webhooks and Policy Engines: Notes on Moving from Audit to Deny

### 7.1. Webhooks Have Two Very Different Failure Types

A validating admission webhook receives an `AdmissionReview` from the API server and returns a response. Two cases exist:

1. **The webhook operates normally and returns `allowed: false`.** This is an **explicit policy denial**. `failurePolicy: Ignore` does not turn this denial into allow.
2. **The webhook fails to return a valid response**: timeout, TLS/network failure, server error, malformed response. `failurePolicy: Ignore` or `Fail` determines whether the API server proceeds with or rejects the request when **calling the webhook fails**.

~~~mermaid
flowchart TD
    A["API request matches webhook"]
    B{"Webhook returns<br/>valid response?"}
    C{"AdmissionReview<br/>allowed?"}
    D["Request denied<br/>by policy"]
    E["Request continues to<br/>remaining admission steps"]
    F{"failurePolicy?"}
    G["Ignore: proceed<br/>fail-open on call error"]
    H["Fail: reject<br/>fail-closed on call error"]
    A --> B
    B -->|"Yes"| C
    C -->|"false"| D
    C -->|"true"| E
    B -->|"No"| F
    F -->|"Ignore"| G
    F -->|"Fail"| H
~~~

**Never recommend changing `failurePolicy: Fail` to `Ignore` as a way to put a blocking webhook whose rule returns false into "audit mode".** That only makes webhook call errors fail-open, while explicit denials still reject requests. A custom webhook intended for shadow/audit mode must be designed to **report violations while returning allow** during observation, or use a policy engine with an official dry-run mode.

### 7.2. Illustrative Webhook Configuration Snippet: Not a Complete Policy

~~~yaml
# EXCERPT ONLY of a ValidatingWebhookConfiguration,
# do not deploy standalone to a cluster just to learn.
webhooks:
  - name: validate.example.com
    failurePolicy: Fail
    timeoutSeconds: 3
    admissionReviewVersions: ["v1"]
    sideEffects: None
    matchPolicy: Equivalent
~~~

Explanation:

- `failurePolicy`: whether webhook call failures fail-open or fail-closed; does **not** select audit vs. deny when a rule evaluates false.
- `timeoutSeconds`: callout timeout limit; too long increases API latency during service failures; too short increases timeout errors.
- `sideEffects: None`: declares the webhook has no external side effects, enabling dry-run compatibility; webhooks using `NoneOnDryRun` must ensure no side effects occur during dry-run.
- `matchPolicy`, `rules`, `namespaceSelector`, `objectSelector`, and `matchConditions` determine which requests invoke the webhook. Without these key fields, this snippet is **not a complete valid manifest**.

A webhook must serve over valid TLS, have HA capability, connectivity from the API server, and bounded latency/timeouts; it must never be treated as a harmless stateless filter when applied broadly across Kubernetes requests.

### 7.3. Mutating Webhooks Must Be Idempotent

Mutating admission can inject defaults, labels, or sidecars. A mutating webhook can be reinvoked under certain conditions, so its logic must not repeatedly append duplicate containers, re-transform data inconsistently, or trigger external side effects.

Design flaw example:

~~~text
1st invocation: adds init container "policy-helper"
Reinvocation: adds another "policy-helper"
Result: duplicate names or invalid spec
~~~

Adding a validating policy after mutation helps verify final state when needed. Do not rely on an unstable mutating webhook to "fix" every violation in production; test create/update/dry-run/reinvocation paths thoroughly.

### 7.4. Fail-Open and Fail-Closed Architecture by Risk Level

| Option | Benefit | Trade-Off |
|---|---|---|
| Validating webhook `failurePolicy: Fail` | Prevents unvalidated requests from passing when webhook errors occur | Webhook outage can block valid workloads, widening incident blast radius. |
| Validating webhook `failurePolicy: Ignore` | Protects API availability during transient webhook failures | Violating requests may pass if the webhook cannot evaluate them. |
| Fail-open mutating webhook + independent validation | Mutation errors can be bypassed while validation checks final state | Requires validation rules that truly block noncompliant objects. |
| VAP CEL for simple rules | No network call to an external webhook service | CEL has data/logic scope limits; broken policies can affect the API if Deny + Fail. |
| PSA warn/audit before enforce | Tests PSS levels per namespace without custom engines | Does not cover arbitrary custom organizational policies. |

No single `failurePolicy` fits every webhook. Security owners must choose based on the **threat severity of bypassing a request** versus the **risk of blocking cluster recovery operations**.

### 7.5. Kyverno/Gatekeeper: Always Verify Actual API Versions

Some organizations deploy policy engines instead of or alongside VAP:

- **Kyverno** provides validation, mutation, generation, and verification policies, reports, and audit/enforce modes depending on policy type and version. Exact field names can vary by policy CRD/version.
- **OPA Gatekeeper** uses `ConstraintTemplate` and `Constraint`, supporting modes such as `dryrun` or `deny` plus version-dependent reporting; background audit scanning existing objects does not necessarily match request-time enforcement identically.

When deploying:

1. Specify the **tool version, CRD kind, and schema**.
2. Identify which rules are evaluated **during admission** versus only reported via background scan.
3. Test exceptions, namespace selectors, and target operations properly.
4. Measure webhook/controller availability and latency.
5. Toggle modes using features **actually present in the installed version**, without copying outdated fields from blog posts.

**Do not use multiple policy engines to block the same violation without an ownership design**: requests can be rejected by any layer and operators struggle to pinpoint the cause. If coordination is necessary, define precedence and clear attribution.

## 8. Preparing Observability Before Enabling Blocking

### 8.1. Four Metric Categories You Cannot Skip

| Metric Group | Examples to Measure | Purpose |
|---|---|---|
| **Coverage** | Matching requests / in-scope requests; namespaces/tiers tested | Proves observation covers the intended target set. |
| **Violations** | Violations by policy, verb, resource, namespace, owner, and reason | Identifies who needs remediation, avoiding contextless totals. |
| **False positives** | Legitimate requests wrongly flagged by CEL/webhook | Prevents enabling Deny from breaking valid functionality. |
| **Impact** | API latency, 4xx/5xx, webhook timeouts, ReplicaSet `FailedCreate`, Job failures, Ready replicas, SLO | Quantifies blast radius and informs rollback decisions. |

A "0 policy denials" chart can look reassuring simply because the policy **matches zero requests**. Always run both **positive tests** and **negative tests** to prove matching works.

### 8.2. Audit Data Has Security Constraints

For VAP using `Audit`, the API server can include an annotation containing validation failure details in the audit event, such as key:

~~~text
validation.policy.admission.k8s.io/validation_failure
~~~

For PSA `audit`, the audit pipeline also records metadata indicating policy violations in system format. Do not assume both use the same key or display structure.

**An audit annotation does not mean audit events are stored somewhere you can query.** Check the audit policy, sink, retention, parser, and access controls. Audit logs can contain sensitive metadata such as users, namespaces, and resource names; access them only in accordance with organizational RBAC and data policies.

### 8.3. Signals from the API Server and Controllers

Where permitted cluster observability exists, inspect:

- Admission rejections broken down by webhook/policy/reason.
- Admission webhook latency/timeouts and percentage of fail-open requests if exported.
- API server request count and latency by verb/resource.
- Controller `FailedCreate` / `FailedUpdate` Events and rollout status.
- HPA `desiredReplicas` vs. Deployment `readyReplicas` during scale-out.
- Scheduled Job/CronJob creations rejected at trigger time.
- GitOps drift when a policy blocks controller reconciliation.

One useful official metric is `apiserver_admission_webhook_rejection_count` for webhook rejections, which includes fields distinguishing webhook call errors from explicit denials depending on Kubernetes metrics versions. Metric names and labels can change across versions, so **do not guess dashboards solely from examples**.

### 8.4. Rules to Avoid Alert Fatigue

Do not just create an alert for "Warning > 0". Group signals into:

- **True security violation**: noncompliant request posing real risk requiring remediation.
- **Rule logic bug**: valid request misclassified due to expression or schema issues.
- **Intended exemption**: a namespace with an approved separate policy.
- **Operational error**: webhook unavailable, timeout, TLS, config drift.
- **Test traffic**: identified verification pipeline requests.

Phased observation shows **which category violations belong to** before choosing enforcement.

### 8.5. Gate for Promoting from Warn to Deny

Example decision table agreed upon **before** testing:

| Criterion | Required State |
|---|---|
| Scope | Namespaces/resources/operations inventoried; no accidental system matches. |
| Coverage | All critical request flows have CREATE/UPDATE/rollback tests. |
| False positives | Zero unresolved false positives across tested legitimate requests. |
| Remediation | Real violations have owners or approved time-bound exceptions. |
| Observability | Audit/Warn queryable; rejection rates and latencies alerted. |
| Safety | Rollback command **tested on canary**, permissions and on-call clear. |
| Reliability | No degradation to SLOs, rollouts, HPA scaling, or Job schedules in staging/canary. |
| Security | RBAC, exemptions, or namespace selectors were not loosened just to make dashboards look clean. |

Do not apply a fixed numeric violation threshold like "enable Deny if under 10" across all policies. One false rejection blocking system Pod creation can be far more severe than hundreds of missing-label warnings unrelated to production.

## 9. Lab A: Observing Before Enforcing with Pod Security Admission

### 9.1. Purpose and Prerequisites

This lab fits any Kubernetes cluster with **PSA enabled** and does not require creating cluster-scoped ValidatingAdmissionPolicies. Learners must be allowed to create/manage their own test namespace.

We will:

1. Create namespace `admission-rollout-lab`.
2. Apply `enforce=baseline`, `warn=restricted`, and `audit=restricted` strictly on that namespace.
3. Use **server-side dry-run** to test a root Pod (typically passes Baseline but fails Restricted).
4. Switch `enforce=restricted` only in the lab, then retry the same request to observe the difference.
5. Verify a Restricted-compatible Pod with server-side dry-run, and optionally create the real Pod if permitted and needed.

**Do not perform this on production/shared namespaces.** Lab commands affect only a namespace you own; if you lack namespace create/update rights, ask platform admins for an isolated environment instead of requesting `cluster-admin`.

### Step 1 — Verify Context and RBAC Before Running

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Only when the context points to an approved test cluster:

~~~bash
kubectl create namespace admission-rollout-lab
kubectl auth can-i update namespaces
kubectl auth can-i create pods -n admission-rollout-lab
kubectl get namespace admission-rollout-lab --show-labels
~~~

Avoid running `kubectl label` if the namespace already existed before the lab or belongs to someone else. If the cluster enforces another policy, do not remove that policy just to complete the exercise.

### Step 2 — Apply Restricted Observation Labels

~~~bash
kubectl label namespace admission-rollout-lab \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/warn-version=latest \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/audit-version=latest \
  --overwrite

kubectl get namespace admission-rollout-lab --show-labels
~~~

In a **lab**, `latest` tracks the current API server PSS version. In production, consider pinning to a **supported Kubernetes minor version** and testing prior to cluster upgrades to prevent unexpected rule changes.

### Step 3 — Baseline-Only Pod for Observation

Save as `baseline-only.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only-sample
  namespace: admission-rollout-lab
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo example"]
      securityContext:
        runAsUser: 0
~~~

**Run server-side dry-run only; do not create this root Pod:**

~~~bash
kubectl apply --dry-run=server -f baseline-only.yaml
~~~

On a normally functioning PSA cluster with no other blocking webhooks:

- Baseline does not forbid a container solely for `runAsUser: 0`.
- `warn=restricted` may emit warnings because the Pod lacks `runAsNonRoot`, `allowPrivilegeEscalation: false`, `seccompProfile`, `capabilities.drop: ALL`, and uses `runAsUser: 0`.
- `audit=restricted` may attach violation metadata to the audit event if the audit pipeline is configured.

If server dry-run is rejected, read the **exact reason**: it could be another webhook, Restricted enforced elsewhere, an image policy, or RBAC. Do not alter namespace labels outside scope just to force the command through.

### Step 4 — Enable Restricted Enforcement on the Lab Namespace

~~~bash
kubectl label namespace admission-rollout-lab \
  pod-security.kubernetes.io/enforce=restricted \
  --overwrite

kubectl get namespace admission-rollout-lab --show-labels
kubectl apply --dry-run=server -f baseline-only.yaml
~~~

Expect the dry-run request to be **rejected** because the Pod violates Restricted. This clearly illustrates switching from **warning** to **blocking** without changing the image.

**Do not** use `--dry-run=client` to test admission. Client dry-run does not pass through API server policies and therefore proves nothing about policy enforcement.

### Step 5 — Restricted-Compliant Manifest

Save as `restricted-sample.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-sample
  namespace: admission-rollout-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "id; echo accepted"]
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
~~~

Check first:

~~~bash
kubectl apply --dry-run=server -f restricted-sample.yaml
~~~

If running demo Pods is permitted in the lab cluster:

~~~bash
kubectl apply -f restricted-sample.yaml
kubectl -n admission-rollout-lab get pod restricted-sample
kubectl -n admission-rollout-lab logs pod/restricted-sample
~~~

The Pod may soon transition to `Succeeded` once the command exits; this is expected with `restartPolicy: Never`. If the Pod fails to run, inspect `describe pod` to separate image pull, node scheduling, or security profile/runtime errors from admission.

### Step 6 — Clean Up the Lab and Interpret Results

~~~bash
kubectl config current-context
kubectl -n admission-rollout-lab get pods
kubectl get namespace admission-rollout-lab --show-labels
~~~

Only if the namespace was **created by you solely for this lab** and contains no other people's resources/data:

~~~bash
kubectl delete namespace admission-rollout-lab
~~~

If using a shared namespace, **do not delete the namespace or lower PSA labels**: remove only your approved lab resources and ask the owner to restore policy settings.

| Test | Expected Outcome |
|---|---|
| Baseline enforce + Restricted warn: root Pod dry-run | Request may succeed with a Restricted warning. |
| Restricted enforce: same root Pod dry-run | Rejected by PSA; Pod is not created. |
| Restricted enforce: compliant non-root Pod | Server dry-run can succeed; actual execution still depends on node/image. |
| Audit | Violations can appear in audit events if backend enabled; does not create new Pods or ConfigMaps. |

Lab A aims solely to **demonstrate the difference between modes and test impact**. It does not prove a cluster is completely secure simply by enabling Restricted.

## 10. Lab B: Scoped Transition of VAP from Warn/Audit to Deny/Audit

### 10.1. Special Prerequisite: VAP and Bindings Are Cluster-Scoped

Lab B requires **cluster-level administrative permissions for admission resources**. Perform it only when approved by the platform owner on a **dedicated sandbox cluster**, within a change window, after verifying API support for `admissionregistration.k8s.io/v1`:

~~~bash
kubectl config current-context
kubectl version
kubectl api-resources --api-group=admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicies.admissionregistration.k8s.io
kubectl auth can-i create validatingadmissionpolicybindings.admissionregistration.k8s.io
~~~

If `can-i` returns `no`: **stop here**; you can still study the manifests and run the PSA lab in Section 9. Do not create a ClusterRoleBinding, do not request `cluster-admin` just to watch a rule work, and do not apply this to shared clusters.

### Step 1 — Prepare the Namespace and Scope Label

On the approved sandbox cluster:

~~~bash
kubectl create namespace admission-vap-lab
kubectl label namespace admission-vap-lab \
  policy-lab.example.com/selected=true
kubectl get namespace admission-vap-lab --show-labels
~~~

The lab binding matches **only namespaces labeled `policy-lab.example.com/selected=true`**. Before deploying, the platform owner must verify **no other namespaces** carry this label. Never reuse overly generic label selectors in production.

### Step 2 — Verify Both Policy and Observation Binding Files

Use the **exact** manifests `policy.yaml` from Section 5.3 and `binding-observe.yaml` from Section 5.4. Do not alter the rule expression, namespace selector, or `resourceRules` while comparing modes.

~~~bash
kubectl apply --dry-run=server -f policy.yaml
kubectl diff -f policy.yaml
~~~

**Note:** a binding referencing a nonexistent policy may not validate full behavior. Always validate schema and permissions first, then **apply the policy first**, and then dry-run/diff/apply the Binding. Every step runs only on the approved sandbox cluster.

Only after review and confirming the sandbox cluster:

~~~bash
kubectl apply -f policy.yaml
kubectl apply --dry-run=server -f binding-observe.yaml
kubectl diff -f binding-observe.yaml
kubectl apply -f binding-observe.yaml
kubectl get validatingadmissionpolicy \
  require-owner-label.admission-lab.example.com -o yaml
kubectl get validatingadmissionpolicybinding \
  require-owner-label-lab-binding -o yaml
~~~

`kubectl diff` exiting with code 1 when differences exist is normal; distinguish that from an API validation error. Do not jump to conclusions after only a second if policy/binding reconciliation is still settling; check API output and test with a concrete request.

### Step 3 — Two ConfigMaps for Positive/Negative Tests

Save as `cm-no-owner.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: no-owner
  namespace: admission-vap-lab
data:
  demo: "missing owner label"
~~~

Save as `cm-owned.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: owned
  namespace: admission-vap-lab
  labels:
    owner: team-lab
data:
  demo: "valid owner"
~~~

These files contain dummy data only; never store credentials or Secrets in ConfigMaps. Both share the same namespace scope; the sole policy-relevant difference is the `owner` label.

### Step 4 — Observe in Warn/Audit Mode

~~~bash
kubectl apply --dry-run=server -f cm-no-owner.yaml
kubectl apply --dry-run=server -f cm-owned.yaml
~~~

Expected results when VAP is installed, the binding matches, and no other admission layer blocks:

- `cm-no-owner.yaml`: server dry-run emits a **warning**, without denying the request via this VAP.
- `cm-owned.yaml`: no warning from this policy.
- `Audit` can attach an annotation in audit events for violating requests if the audit pipeline records it; audit entries should not be expected from client-only dry-run.
- **No ConfigMaps are persisted in API storage**, because both requests used server dry-run.

If no warning appears, check namespace labels, resource match, policy/binding status, selectors, and whether you are targeting the right cluster; **do not promote to Deny** until execution of the rule is proven.

### Step 5 — Only When Gates Pass, Switch Binding to Deny/Audit

Before switching, the owner must verify the gate checklist in Section 8.5 and confirm scope targets only the sandbox namespace. Save `binding-enforce.yaml` from Section 5.5.

~~~bash
kubectl diff -f binding-enforce.yaml
kubectl apply --dry-run=server -f binding-enforce.yaml
kubectl apply -f binding-enforce.yaml

kubectl get validatingadmissionpolicybinding \
  require-owner-label-lab-binding -o yaml
~~~

Inspect `spec.validationActions`: expect `Deny` and `Audit`; `Warn` must not appear alongside `Deny`.

**Dry-run the ConfigMaps only to verify:**

~~~bash
kubectl apply --dry-run=server -f cm-no-owner.yaml
kubectl apply --dry-run=server -f cm-owned.yaml
~~~

Expected:

- ConfigMap missing `owner` **is rejected by VAP Deny**.
- ConfigMap with valid `owner` label **passes VAP**, though it remains subject to other authorization/admission checks.
- Neither ConfigMap is persisted because dry-run was used.

### Step 6 — Negative Scope Check

To prove the rule does not block ConfigMaps across the entire cluster, create a test namespace **without the policy selection label** (when approved) and test a ConfigMap lacking `owner` via server dry-run. You can avoid creating a new namespace by reusing another **platform-provided sandbox namespace** unaffected by other policies.

**Never pick a production namespace as a negative test just because it lacks the label**. Even dry-run does not modify resources, it can still trigger logging/webhooks and touch protected metadata; use sandbox resources only.

If an out-of-scope request is also rejected, check other policies/bindings and RBAC before blaming the VAP selector.

### Step 7 — Roll Back Mode, Then Clean Up

To stop blocking in the sandbox:

~~~bash
# After verifying context and owner approval
kubectl apply -f binding-observe.yaml
kubectl get validatingadmissionpolicybinding \
  require-owner-label-lab-binding -o yaml
~~~

Verify `validationActions: [Warn, Audit]` again. On a VAP Binding, **reverting actions to Warn/Audit** is usually a cleaner narrow rollback than deleting the entire policy mid-traffic; still check whether **any other binding** retains `Deny`.

If the policy and binding are **resources created exclusively by the lab** and referenced by no one else, follow the approved cleanup plan:

~~~bash
kubectl delete validatingadmissionpolicybinding \
  require-owner-label-lab-binding
kubectl delete validatingadmissionpolicy \
  require-owner-label.admission-lab.example.com
kubectl delete namespace admission-vap-lab
~~~

Never delete cluster-scoped admission policies belonging to the system or other tenants. Deleting a VAP or Binding removes a security control and must follow owner change control; if using a shared namespace, do not delete the namespace.

### 10.2. Experiment Results Matrix

| Test | Observe `[Warn,Audit]` | Enforce `[Deny,Audit]` |
|---|---|---|
| ConfigMap missing owner in matching namespace | Allowed (may emit warning) | **Denied** |
| ConfigMap with `owner=team-lab` in matching namespace | Allowed | Allowed |
| ConfigMap missing owner in out-of-scope namespace | Not matched by this policy | Not matched by this policy |
| DELETE ConfigMap in matching namespace | DELETE not matched by this policy | DELETE not matched by this policy |
| CEL expression error with `failurePolicy: Fail` | Handled via Warn/Audit | May Deny due to evaluation error |

Lab B demonstrates that **you do not have to rewrite the policy rule when activating blocking**. Switching the **binding actions** after scope and logic are proven is cleaner to audit and roll back than editing expressions, selectors, and Deny simultaneously.

## 11. Runbook: Policy Blocking Legitimate Changes or Disrupting the API

### 11.1. Diagnose Layer by Layer; Never Disable All Admission Immediately

~~~mermaid
flowchart TD
    A["CREATE/UPDATE failed"]
    B{"Authentication<br/>or RBAC error?"}
    C["Check identity, verb,<br/>resource, namespace"]
    D{"Policy deny message<br/>or webhook call error?"}
    E["Inspect PSA/VAP/<br/>policy engine rule"]
    F["Inspect TLS, timeout,<br/>service/endpoint, failurePolicy"]
    G{"Rule/selector valid<br/>for this request?"}
    H["Fix scope/CEL/exception<br/>via change review"]
    I["Assess SLO, gates, and<br/>narrow rollback if needed"]
    A --> B
    B -->|"Yes"| C
    B -->|"No"| D
    D -->|"Deny"| E --> G
    D -->|"Call error"| F --> I
    G -->|"No"| H --> I
    G -->|"Yes"| I
~~~

Details to record **as soon as an incident starts**:

- Timestamp, cluster/context, namespace, request verb/resource, and actor ServiceAccount/User.
- Verbatim API error **with sensitive data redacted**.
- Policy name, binding name, matching selectors, actions, and source-of-truth revision.
- Affected controllers/Deployments/Jobs, desired/ready replicas, API request error rate, and SLO impact.
- Timestamp of the most recent change to `validationActions`, `enforce`, or policy version.
- Rollback permissions and procedure approved by the owner.

### 11.2. Identifying Common Errors

| Symptom | Likely Cause | Investigation Direction |
|---|---|---|
| `User ... cannot create resource ...` | Authorization/RBAC | Check identity, RoleBinding, verb/resource/namespace. |
| `violates PodSecurity "restricted"` | PSA `enforce` | Check namespace PSS labels/version and PodSpec/containers. |
| `ValidatingAdmissionPolicy ... denied request` | VAP `Deny` evaluated false or evaluation error with `Fail` | Inspect policy expression, binding actions, scope, and audit logs. |
| `admission webhook ... denied the request` | Webhook returned explicit deny | Review webhook policy logic and matching request. |
| `failed calling webhook` / `context deadline exceeded` | Webhook timeout/network/TLS/backing service | Check service endpoints, certs, timeout, failurePolicy, and API server metrics. |
| VAP Warn appears yet request still returns 403 | RBAC, PSA enforce, or another policy Deny | Inspect full admission chain; Warn never guarantees allow. |
| No warning seen when testing missing label | Selector mismatch, binding missing, unsupported policy, client hiding warnings | Check namespace labels, policy/binding, API version, and run positive/negative tests. |
| Policy blocks resources in other namespaces | Broad namespace selector, another matching binding, another policy engine | Inventory all bindings/constraints and namespace labels. |
| Only UPDATE is denied while CREATE passes | Different rule version, `oldObject` logic, operations/filter mismatch | Compare CREATE vs UPDATE, admission object state, and CEL expression. |
| Existing Pods stay Running while rollout fails | Controller creating new Pods is denied by admission | Inspect ReplicaSet `FailedCreate`, Pod template, and policy rollout. |
| HPA desired increases while ready replicas stay flat | Pod creation denied or scheduling/readiness failing | Inspect Deployment/ReplicaSet Events, metrics, and SLOs. |
| CronJob spawns Job, yet no Pod is created | Admission blocks the Pod template | Inspect Job Events and CronJob spec; test schedules before enforcing. |
| API latency spikes after policy rollout | Slow webhook, timeouts/retries, expensive CEL | Check API latency metrics, webhook duration, and load/metrics pipeline. |
| Denials happen only when parameter disappears | VAP `paramRef`/`parameterNotFoundAction` or CEL evaluation error | Inspect binding `paramRef` and policy `failurePolicy`. |
| Noncompliant requests slip through during webhook outage | `failurePolicy: Ignore` on call errors | Check fail-open logs/metrics and open a risk exception. |
| Changing `failurePolicy` still produces explicit denials | Webhook actually returned `allowed:false` | Separate rule violations from webhook call failures. |
| GitOps apply repeatedly fails | New policy forbids a chart-rendered field | Inspect rendered manifests, CI logs, and policy reason; do not blindly loosen selectors. |
| Binding rolled back yet requests are still Denied | Another binding, PSA enforce, or webhook is still blocking | Identify every policy/enforcement source; check RBAC + admission together. |

### 11.3. Non-Destructive Observation Commands

~~~bash
kubectl config current-context
kubectl version
kubectl -n YOUR_NAMESPACE get deployments,replicasets,jobs,cronjobs
kubectl -n YOUR_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n YOUR_NAMESPACE describe deployment YOUR_DEPLOYMENT
kubectl -n YOUR_NAMESPACE describe replicaset YOUR_REPLICASET

# If permitted to read Namespace objects:
kubectl get namespace YOUR_NAMESPACE --show-labels
~~~

For VAP, these cluster-scoped commands are **only for authorized users**:

~~~bash
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
kubectl get validatingadmissionpolicy YOUR_POLICY -o yaml
kubectl get validatingadmissionpolicybinding YOUR_BINDING -o yaml
~~~

For webhooks:

~~~bash
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfiguration YOUR_CONFIG -o yaml
~~~

Inspect `failurePolicy`, `timeoutSeconds`, `namespaceSelector`, `objectSelector`, `rules`, `matchConditions`, and service/URL within your authorized scope. Never dump entire TLS Secrets or webhook kubeconfigs into logs or tickets.

### 11.4. When Controller Rollout Is Blocked, Inspect the Owner Resource

~~~bash
kubectl -n YOUR_NAMESPACE get deployment YOUR_DEPLOYMENT
kubectl -n YOUR_NAMESPACE get replicasets -l app=YOUR_APP
kubectl -n YOUR_NAMESPACE describe replicaset YOUR_RS
kubectl -n YOUR_NAMESPACE rollout status \
  deployment/YOUR_DEPLOYMENT --timeout=120s
~~~

If the Deployment exists yet no Pods are created due to admission:

- A successful `kubectl apply deployment.yaml` may prove only that the Deployment object itself was accepted.
- The ReplicaSet controller creates Pods using a **separate request**, which can be blocked by PSA/VAP/webhook.
- Existing Pods staying Running does not mean self-healing or future rollouts still work.
- Raising HPA `maxReplicas` does nothing if every new Pod is rejected by the same rule.

The proper fix is correcting the Pod template or policy logic, or performing a controlled rollback of **the specific blocking source**—never force-delete healthy Pods just to "retest".

### 11.5. Scenario: Webhook Loses Connectivity

Suppose a webhook configured with `failurePolicy: Fail` loses its backend endpoints during a GitOps Deployment apply. The API server may reject matching requests and experience higher latency waiting on timeouts.

Priority order:

1. Confirm it is a **call error** (timeout/TLS/unreachable) rather than an explicit rule violation.
2. Whenever possible, **restore the webhook service, TLS, endpoints, and replicas** without weakening the policy.
3. Check whether match rules accidentally include resources needed to recover the webhook itself (bootstrap/deadlock risk).
4. Following the platform runbook, narrow the match scope or invoke an **approved**, time-boxed, fully audited bypass/rollback if availability is severely impacted.
5. After recovery, run positive/negative tests to confirm enforcement is restored.

Do not simply flip `failurePolicy: Ignore` indefinitely: an availability outage can silently turn into a **policy gap** whenever the webhook stops working. Any fail-open design must align with the threat model and be monitored.

### 11.6. When VAP CEL Blocks a Valid Object

An overly naive expression:

~~~cel
object.metadata.labels['owner'] == 'team-lab'
~~~

can trigger an evaluation error when `labels` is missing. Our sample rule adds `has(object.metadata.labels)` and `'owner' in object.metadata.labels` so missing labels evaluate cleanly to an **intentional false**.

When a legitimate request is Denied:

- Capture the request manifest with Secrets and sensitive values removed.
- Reproduce with `--dry-run=server` in a sandbox using the same policy/Binding version.
- Check whether the request is CREATE or UPDATE; for updates, check CEL `oldObject` semantics if used.
- Check whether mutating webhooks altered the object prior to validation.
- If the policy uses parameters, verify `paramRef` existence and namespace.
- Roll back the **Binding action** or approved selector scope if necessary; avoid changing the expression and selectors simultaneously, which obscures root cause.

**The goal is turning an unexpected failure into a regression test case**, preventing recurrence when promoting from Audit to Deny across remaining namespaces.

## 12. Canary, Rollback, and Ownership in Multi-Namespace Clusters

### 12.1. A Proper Canary Bounds Both Policy and Blast Radius

A good canary includes:

- A test/tenant namespace with an owner and dummy data or backups.
- Dedicated platform-managed labels/selectors that app teams cannot toggle at will.
- Only the `resourceKinds`/`verbs` under test.
- Clear timelines, on-call coverage, and CI change requests.
- Evidence for both **valid** and **violating** requests.
- Controller recreation/rollout tests, not just `kubectl apply --dry-run=server`.
- Verified rollback commands tested with real permissions.

In multi-tenant clusters, roll out by **cohorts of similar workload/risk profiles**, not alphabetically.

### 12.2. A Cohort Rollout Plan

| Wave | Target | Required Exit Gate |
|---|---|---|
| **0 — Sandbox** | Test namespaces, dummy data only | Policy matches accurately, 0 false positives in test suite, rollback verified. |
| **1 — Internal noncritical** | One internal service tolerating minor disruption | Zero unexpected FailedCreate/FailedUpdate events, SLO stable. |
| **2 — Stateless APIs** | API group sharing chart/image patterns | HPA scale-out, rollouts, and traffic tested; policy logs complete. |
| **3 — Stateful/batch** | StatefulSets, Jobs/CronJobs with persistent data | Storage/migration, schedules, and data rollback verified. |
| **4 — Broad enforce** | Namespaces meeting all criteria | Monitoring and exemption inventory complete; no unhandled violations remaining. |

**Do not** force this template rigidly onto node agents or CRD controllers. Cluster-wide components often need separate rollout tracks and multi-tier approvals.

### 12.3. Mode Rollback Differs from Rule Rollback

Suppose a VAP Binding moves from `[Warn, Audit]` to `[Deny, Audit]` and triggers false positives.

Preferred steps, if this is the true cause and you are authorized:

1. Keep the CEL expression intact for investigation while reverting **`validationActions` to Warn/Audit** for the affected canary.
2. If only one namespace is impacted, narrow the **cohort selector** under change control instead of exempting everyone.
3. Verify whether other bindings still Deny the same request.
4. Record the exception start/end times and requests that may have bypassed during the window.
5. Fix and test CEL, then promote Observe → Canary → Deny again.

**Never delete ClusterRoleBindings or alter system ServiceAccount RBAC** to work around admission denials; that is a different control layer and introduces greater risk.

### 12.4. Existing Data Does Not Clean Up Automatically After Deny Is Enabled

Suppose a policy blocks ConfigMaps missing `owner`:

- Old ConfigMaps lacking `owner` can **continue to exist** because policies do not retroactively delete them.
- If the policy matches `UPDATE`, updating an old ConfigMap may be rejected until `owner` is added.
- If an UPDATE itself adds the required label so the object complies, that operation can pass validation.
- A policy engine with background audit can report debt on old objects, but that scan differs from **request-time validation**.
- Reconciliation pipelines may stall when old objects fail rules; prepare a remediation strategy for existing objects before enforcing.

Therefore, inventory must cover **both existing state and future write paths**; a "deny future writes" policy does not replace resource/data migration.

### 12.5. Multiple Matching Policies: There Is No Universal "Allow Override"

If PSA enforces Restricted on a Pod, adding a VAP Binding with `Warn` for the same Pod **does not stop PSA from blocking**. If multiple VAP Bindings exist for a policy, another `Deny` binding can still reject the request.

Similarly, a validating webhook returning `allowed:true` does not override an explicit deny from another webhook or admission controller. Therefore:

- Inventory **all admission mechanisms** affecting a resource.
- Assign distinct policy IDs, owners, and distinguishable error messages.
- Define division of labor—such as PSA for Pod security, VAP for labels/replica bounds, webhooks for cases needing external attestation.
- Avoid conflicting policies that leave no manifest able to satisfy all rules at once.

### 12.6. Exemptions Must Have Expiration Dates

An exemption record should contain:

~~~text
Exception ID: EX-2026-001 (illustrative)
Policy: require-owner-label
Scope: namespace app-migration-tenant
Reason: Legacy controller does not yet emit owner label when updating ConfigMap
Owner: app-team + security approver
Controls: audit on, review logs daily, no expansion to other namespaces
Expiration: date specified by change control
Remediation: upgrade chart/operator, test UPDATE, remove exception
Rollback: policy binding cohort rollback if SLO degrades
~~~

Never grant perpetual exemptions for default namespaces or all ServiceAccounts; they become easy bypass paths as teams deploy new workloads.

## 13. Practical Scenarios: Testing Policies Without Trading Off Reliability

### 13.1. Scenario A — Require an Owner Label on Every Workload

**Goal:** trace accountable teams for new ConfigMaps/Deployments.

Risk of early Deny: an Operator or Helm chart creates ConfigMaps without `owner`, breaking rollouts. If the policy matches all system ConfigMaps, infrastructure controllers may fail to update config.

Plan:

1. Scope strictly to managed application namespaces; exclude infra based on analysis, not wildcards.
2. Observe with Warn/Audit, gathering owners of real requests via audit identities and sources of truth.
3. Update Helm templates/Operators/CI to supply `owner`.
4. Test CREATE and UPDATE with/without valid labels; check impact on existing objects.
5. Enable Deny in one canary namespace, then expand by cohorts.
6. Maintain a per-team violations dashboard and roll back to Warn/Audit on false positives.

**Never use** an `objectSelector` requiring `owner=team-lab` to trigger matching, because objects missing `owner` will **fail to match and slip past the policy**. Use `namespaceSelector` to identify tenants and CEL to validate object labels.

### 13.2. Scenario B — Block Privileged Pods

**Goal:** bring application namespaces up to PSS Restricted.

Risks:

- Init containers requiring root to change PVC permissions.
- Service mesh sidecars with incompatible capabilities.
- HPA scale-out or Deployment rollout after raising enforce causing ReplicaSet `FailedCreate`.

Roadmap:

- Set `enforce=baseline`, `warn/audit=restricted` to triage violations.
- Test Pod templates from Deployments/StatefulSets/DaemonSets/CronJobs in staging.
- Fix UID/GID, seccomp, capabilities, volume mounts, image entrypoints, and sidecars.
- Recreate Pods in canary and measure Ready replicas and request SLOs.
- Only after passing gates, promote `enforce=restricted` on approved app namespaces.

**Never change** an entire application namespace to Privileged just because one node agent needs `hostPath`. Isolate infrastructure workloads and manage exceptions separately.

### 13.3. Scenario C — Replica Limit Affecting HPA

A VAP aims to reject Deployments with `spec.replicas > 10` to control costs. When HPA scales out to 12 under heavy load, updates through the scale subresource can fail if the policy matches related operations without careful design.

Decisions required:

- Does the rule target `deployments`, `deployments/scale`, or both? Kubernetes subresources have distinct schema/request shapes and must be tested explicitly.
- Do `oldObject` and the admission object in scale updates match a Deployment spec? You cannot assume `object.spec.template` exists on a `Scale` object.
- Do HPA `maxReplicas`, node pool caps, and resource quotas already enforce guardrails?
- If blocking scale-up threatens SLOs, who accepts the reliability-vs-cost trade-off?
- Do `ScalingLimited` signals/Events make blocked scaling visible?

**Never reuse Deployment CEL expressions verbatim on `deployments/scale` without testing the API shape.** Good cost controls align HPA, quotas, and budgets rather than breaking incident auto-scaling.

### 13.4. Scenario D — Slow Admission Webhook Increasing API Server Latency

A webhook validating image registries calls an external HTTP service. During a network incident, Pod CREATE requests hang for `timeoutSeconds`; under `failurePolicy: Fail`, requests get rejected.

Assessment:

- Does the webhook service have HA, PodDisruptionBudget, readiness probes, and reliable control-plane connectivity?
- Can caching, signature metadata, or internal validation replace live Internet calls on the request path?
- Are timeouts or `matchRules` overly broad, covering resources that do not need checking?
- Is fail-closed strictly required by security, with a monitored recovery path?
- If using fail-open paired with independent validation, how is final enforcement verified?

A webhook that slows API requests affects not only user deployments, but also self-healing controllers. Admission availability is part of **control-plane reliability**.

### 13.5. Scenario E — Sound Security Rule, Incompatible Operator

An Operator generates a StatefulSet with a root init container and its own CRD. Policy blocks Pods in the application namespace; CRD and Operator status still report reconciliation, yet no Pods appear.

Handling steps:

1. Capture the **post-mutation** object rendered by the Operator and controller Events.
2. Check whether a newer vendor/operator release supports non-root/Restricted.
3. Test PVC ownership migration and backup/restore if dropping root from the init container.
4. If unsupported, grant a **narrow time-bound exemption** with security review or keep the workload in a compatible namespace.
5. Measure SLOs and verify Pod recreation before expanding enforcement.

Never manually edit the generated StatefulSet while ignoring the operator source-of-truth; the operator can reconcile the old spec back.

### 13.6. Scenario F — Deny Rolled Back, Yet Requests Are Still Blocked

A team rolls back a VAP Binding from `[Deny, Audit]` to `[Warn, Audit]`, yet CREATE requests still fail.

Possible reasons:

- PSA `enforce=restricted` is blocking a Pod violating PSS.
- **Another** VAP Binding still enforces `Deny` for the same policy or another rule.
- A Kyverno/Gatekeeper webhook is returning an explicit deny.
- RBAC denies the subject permission to create the object.
- The VAP policy was not the blocker at all—it is a resource quota or built-in schema validation error.

The runbook requires reading the **rejection source's message** and inventorying the policy chain before changing more settings. If every layer is "temporarily turned off" while debugging, security posture can degrade unexpectedly.

## 14. Pre- and Post-Enforcement Checklist

### 14.1. Scope and Ownership

- [ ] Policy ID, owner, and business/security objective are clear.
- [ ] Resource API group/version, namespaced/cluster scope, and all matched operations are known.
- [ ] `namespaceSelector`/`objectSelector` tested against unintended bypasses.
- [ ] Does not unintentionally match system namespaces, controller bootstrap, or recovery components.
- [ ] Exceptions are approved, scoped, and carry review dates.
- [ ] GitOps/Helm/operator source-of-truth is managed strictly by policy owners.
- [ ] If policies/bindings are cluster-scoped, approvals and blast-radius checks are complete.

### 14.2. Rules, Actions, and Failure Behavior

- [ ] Legitimate positive cases pass.
- [ ] Negative cases (missing/invalid fields) report violations.
- [ ] CEL safely handles optional fields, nulls, and missing labels.
- [ ] Tested CREATE and UPDATE, needed subresources, and DELETE behavior.
- [ ] VAP `validationActions` switches `Warn/Audit` → `Deny/Audit` without combining `Deny` and `Warn`.
- [ ] Understands `failurePolicy` governs evaluation/webhook call errors, not explicit denials.
- [ ] If using webhooks, TLS/timeouts/availability/`sideEffects`/dry-run have been tested.
- [ ] If running multiple engines, policy ownership and error messages are distinguishable.
- [ ] For PSS/PSA, `enforce/audit/warn` levels and policy versions are explicitly chosen.

### 14.3. Observation Mode and Remediation

- [ ] Audit pipeline genuinely ingests, retains, and allows querying violations.
- [ ] Warnings are visible via CI/`kubectl` or appropriate collection mechanisms.
- [ ] Coverage is measurable; do not infer zero violations = zero problems.
- [ ] False positives resolved through explicit test cases.
- [ ] Existing objects/templates and cron workloads inventoried.
- [ ] Owners and remediation plans exist for remaining violations before enforcement.
- [ ] Tested on the exact Kubernetes/controller versions targeted for canary.

### 14.4. Canary, Enforcement, and Rollback

- [ ] Canary namespace/tenant has an owner and non-sensitive data or backups.
- [ ] Both server-side dry-run **and** real resource create/update tests run where permitted.
- [ ] Tested Deployment/ReplicaSet, HPA scale-out, Job/CronJob, and operator reconciliation if in scope.
- [ ] SLOs/availability, API request latency, and failures stay within thresholds.
- [ ] Rollback responders know the exact **binding/namespace/policy** to change.
- [ ] Tested rollback to Warn/Audit or safe scope inside a sandbox.
- [ ] Does not rely on deleting cluster-wide policies or escalating user RBAC as default reaction.
- [ ] Exception/fail-open durations logged and security-reviewed post-incident.

### 14.5. Long-Term Operations

- [ ] Admission denials categorized into rule failure, evaluation error, webhook unavailable, RBAC, and other admission.
- [ ] Alerts configured for API server latency, webhook timeouts, and controller `FailedCreate`.
- [ ] CI/CD checks for policy drift; CEL/selector/action changes require review.
- [ ] Cluster upgrades include regression tests and policy version pinning where needed.
- [ ] Exceptions do not live forever or quietly expand in scope.
- [ ] Every rollout wave holds a retrospective on false positives, remediation, and SLOs.

## 15. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "Enabling Audit means every violation is saved in a dashboard." | Audit requires API server audit config, sink, retention, and parser; without a pipeline, nothing may be observable. |
| "Warn means the policy blocks requests." | `Warn` only warns; blocking must come from `Deny`/`enforce` or another policy. |
| "`failurePolicy: Fail` turns on Deny mode." | In VAP, `validationActions` handles false validations; `failurePolicy` handles evaluation errors. |
| "`failurePolicy: Ignore` turns an explicit webhook deny into allow." | Explicit `allowed:false` still rejects; `Ignore` applies only to webhook call failures. |
| "`validationActions: [Deny, Warn, Audit]` is valid." | VAP forbids `Deny` and `Warn` together in the same binding. |
| "VAP is a self-hosted HTTP webhook." | VAP CEL is built-in policy evaluation requiring no separate HTTP webhook service. |
| "Creating a policy object alone enforces it." | VAP needs a matching binding with actions; having the policy alone does not Deny requests. |
| "A Warn binding overrides a Deny binding." | Multiple matching bindings/policies apply together; another denial still blocks. |
| "Namespace selectors on a policy can be freely edited by any app team." | Permissions to edit namespace metadata must be governed; loose/wrong selectors create bypasses or blast radius. |
| "`objectSelector` matching the `owner` label protects objects missing `owner`." | No: unlabeled objects fail to match; scope must prevent self-bypass. |
| "0 violations means every workload complies." | Zero requests may have matched or audit collection may be unconfigured; measure coverage and run positive/negative tests. |
| "`kubectl apply --dry-run=client` tests API server admission." | Client dry-run skips admission servers; use server dry-run and integration tests where allowed. |
| "Passing server dry-run guarantees the Pod reaches Running." | Image pull, scheduling, CSI, init/sidecars, readiness, and app logic are not executed yet. |
| "Deployment apply succeeding proves Pods can be created." | ReplicaSet Pod creation is a separate admission request and can hit `FailedCreate`. |
| "Raising PSA enforce to Restricted deletes old violating Pods." | Existing Pods are not automatically evicted just by changing levels; new Pods can be rejected. |
| "A `CREATE` policy suffices to guard `UPDATE`/`DELETE`." | Rule operations must match explicitly; each operation/subresource has its own semantics. |
| "Deployment CEL works unmodified on `deployments/scale`." | Subresources have different shapes; test separately to avoid breaking HPA. |
| "Webhook timeouts are always business-rule violations." | That is an operational/evaluation error, distinct from a validation returning false. |
| "Increasing `timeoutSeconds` always reduces incidents." | Long timeouts increase API request latency and widen incident blast radius. |
| "Recover from webhook failure by disabling all admission policies." | Prefer restoring the service, or performing a narrow approved and audited scope rollback. |
| "All policy engines share identical Audit/Enforce fields." | CRDs, schemas, and reporting differ by engine and version. |
| "Deny only affects new resources, never old data." | `UPDATE` on old objects can be denied; remediate before enforcing. |
| "PSA replaces all custom image/label policies." | PSA enforces Pod Security Standards; VAP/webhooks/policy engines handle other needs. |
| "Rolling back Deny to Warn makes requests pass all other policies." | RBAC, PSA enforce, or other bindings can still reject the request. |
| "Permanently disabling blocking is a safe fix for rollout issues." | That creates a lasting bypass; exceptions must have owners, bounds, and expiration. |
| "Admission policies alone protect runtime workloads and Secrets without RBAC." | Admission does not replace authentication, authorization, network isolation, or runtime security. |
| "Creating VAP on a sandbox cluster is a namespaced operation." | VAP/Bindings are cluster-scoped; only platform owners may deploy them. |
| "Every `Forbidden` error requires expanding a RoleBinding." | Distinguish RBAC, PSA/VAP/webhooks, and API validation using the error message. |

## 16. Self-Check Questions

1. Where does admission sit in the authentication, RBAC, mutation, validation, and controller reconciliation sequence?
2. Why might someone with `create pods` permission still fail to create a Pod?
3. What is the difference between `Warn`, `Audit`, and `Deny` on a VAP Binding?
4. Why cannot `Deny` and `Warn` be combined inside a single VAP Binding?
5. If a VAP policy has no Binding yet, can you assume all requests will be denied?
6. How does `matchConstraints.resourceRules` differ from `matchResources.namespaceSelector`?
7. When enforcing an owner label, why can selecting objects via that label create a bypass?
8. Is a ConfigMap existing before Deny is enabled automatically deleted? What happens on `UPDATE`?
9. Distinguish `failurePolicy: Fail` from `validationActions: [Deny, Audit]`.
10. If a CEL expression hits a runtime error, what happens under `failurePolicy: Ignore` vs. `Fail`?
11. When a webhook returns `allowed: false`, does `failurePolicy: Ignore` allow the request?
12. How does a webhook timeout differ from a policy rule returning false?
13. Why does a webhook require proper timeouts, TLS, HA, `sideEffects`, and dry-run support?
14. What failures can occur if a mutating webhook is reinvoked and is not idempotent?
15. Why can a request produce a warning and still receive `Forbidden` from PSA or RBAC?
16. What is the effect of PSA `enforce=baseline` and `warn=restricted` on a Pod that only meets Baseline?
17. Why must enabling Restricted be tested with controller Pod recreation rather than checking only old Pods?
18. What does `kubectl apply --dry-run=server` prove, and what does it not prove?
19. List checks to perform when a VAP is installed yet negative tests emit no warning.
20. Why must a zero-violation chart always be accompanied by coverage data?
21. What must be considered regarding HPA and `deployments/scale` when a policy caps Deployment replicas at 10?
22. When HPA `desiredReplicas` grows while `readyReplicas` stays flat, how do you distinguish admission errors from scheduling errors?
23. When a policy engine has background audit, why can findings differ from admission-time Deny?
24. Which situations require policy exceptions, and what governance metadata must they carry?
25. When rolling out from audit to deny across many namespaces, what criteria should guide canary cohort order?
26. If a binding was rolled back to Warn yet requests are still rejected, which layers should you investigate?
27. Why should you not create a `cluster-admin` ClusterRoleBinding just to deploy the VAP lab?
28. Design a go/no-go checklist for a policy requiring internal image registries, covering observability, false positives, workload recovery, and rollback.
29. Why can a webhook outage become a control-plane incident even while existing application Pods remain Running?
30. For a ConfigMap label policy, specify the required positive, negative, out-of-scope, UPDATE, and rollback test cases.

## 17. References and Version Boundaries

Official documentation to cross-check before applying on a specific cluster:

1. [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): `ValidatingAdmissionPolicy`, `ValidatingAdmissionPolicyBinding`, CEL expressions, selectors, `failurePolicy`, and `validationActions`.
2. [Kubernetes — ValidatingAdmissionPolicyBinding v1 API](https://kubernetes.io/docs/reference/kubernetes-api/admissionregistration/validating-admission-policy-binding-v1/): Binding structure, `Deny`/`Warn`/`Audit`, and enforcement conditions.
3. [Kubernetes — ValidatingAdmissionPolicy v1 API](https://kubernetes.io/docs/reference/kubernetes-api/admissionregistration/validating-admission-policy-v1/): `matchConstraints`, `validations`, `failurePolicy`, and types.
4. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace labels `enforce`, `warn`, `audit`, and policy versions.
5. [Kubernetes — Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/): configuring/migrating PSS and impact on existing Pods.
6. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): admission webhooks, `failurePolicy`, selectors, timeouts, dry-run, and metrics.
7. [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/): fail-open/fail-closed, idempotency, high availability, and self-deadlock risk.
8. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): built-in plugins and capabilities per Kubernetes version.
9. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policy, log backend, and privacy.
10. [Kubernetes — API Access Control](https://kubernetes.io/docs/reference/access-authn-authz/controlling-access/): authentication, authorization, and admission.
11. [Kyverno — Documentation](https://kyverno.io/docs/): report/audit/enforce modes by CRD/version.
12. [OPA Gatekeeper — Documentation](https://open-policy-agent.github.io/gatekeeper/website/docs/): constraint enforcement/audit and template lifecycle by version.

**Boundaries to verify:** VAP/CEL, PSA, and webhook APIs have relatively stable semantics across supported Kubernetes versions, but feature gates, policy evaluation cost limits, mutation features, default admission configurations, policy engine CRDs, and audit backends vary by **cluster, minor version, provider, and organization**. Examples use sandbox namespaces only; creating VAP/Bindings and webhook configurations are **cluster-scoped** changes requiring platform authorization/approval. This lesson describes policy rollout practices and **does not replace domain content QA or security review** prior to production.

**Key takeaway:** moving from **observation** to **enforced blocking** is a risk-control project, not flipping one YAML line and calling it done. Define scope and owners, **measure coverage + violations + false positives**, remediate workloads, test both valid and violating requests, enable Deny on a small cohort, and then expand with SLO monitoring and narrow rollback. With VAP, separate **CEL rules** from **Binding actions**; with PSA, separate `warn/audit` from `enforce`; with webhooks, separate **explicit deny** from **call errors / `failurePolicy`**. Only when these boundaries are proven with tests and audits can policies protect the cluster without blocking Kubernetes deployment and self-healing.
