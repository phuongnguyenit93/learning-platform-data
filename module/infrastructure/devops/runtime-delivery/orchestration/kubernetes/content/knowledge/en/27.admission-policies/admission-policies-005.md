# ValidatingAdmissionPolicy, CEL, and Version Support Prerequisites

## Lesson Objectives

In Kubernetes, checking manifests before deployment is not merely ensuring valid YAML syntax. An object can pass API schema checks yet still violate organizational policies: a Deployment requests too many replicas, a Pod lacks an owner label, a workload pulls an unapproved image, or a change accidentally breaches environment boundaries. Kubernetes provides **admission control** to evaluate these requirements **before state is persisted in the API server**.

**ValidatingAdmissionPolicy (VAP)** allows defining validation rules in **Common Expression Language (CEL)**, then using **ValidatingAdmissionPolicyBinding** to select the scope and enforcement actions on violations. VAP's strength is that rules are declarative, execute within the API server's admission mechanism, and **do not require deploying a separate validating webhook server** for conditions expressible in CEL. However, it does not replace all authorization, Pod Security Admission, validating webhooks, or reconciliation; Kubernetes version, admission plugins, and governance permissions must align.

This lesson belongs to the **Admission and Policies** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, building on Pods, Deployments, Services, RBAC, storage, scheduling, and autoscaling. The ultimate goal is to write, test, observe, and roll out policies safely according to **desired state, least privilege, verifiability, and rollback readiness**.

After completing this lesson, you will be able to:

1. Describe VAP's position in a Kubernetes API server request flow, specifically after authentication/authorization and necessary mutation steps.
2. Distinguish `ValidatingAdmissionPolicy` from `ValidatingAdmissionPolicyBinding`, `ValidatingWebhookConfiguration`, Pod Security Admission (PSA), RBAC, and CEL in CRD schemas.
3. Write boolean-returning CEL expressions using `object`, `oldObject`, `request`, `namespaceObject`, `params`, and `variables` when supported by the context.
4. Use `matchConstraints`, `matchResources`, `matchConditions`, selectors, and resource rules to precisely constrain which objects a policy evaluates.
5. Explain the differences between **validation false**, **CEL evaluation errors**, `failurePolicy`, `validationActions` (`Deny`, `Warn`, `Audit`), and optional parameters.
6. Verify **version support prerequisites**: the VAP feature progressed through alpha, beta, and stable; the `admissionregistration.k8s.io/v1` API version must be served by the API server and the admission plugin must be active.
7. Deploy a lab on a private kind cluster with a VAP limiting Deployment replicas **only in a designated labeled namespace**, testing valid and invalid manifests with `--dry-run=server`.
8. Analyze risks: cluster-scoped policies mis-scoped, user-mutable selectors, `oldObject` errors on CREATE, `deployments/scale` not matched, CEL evaluation cost, and impact on controllers/HPA/GitOps.
9. Observe admission errors, warnings, audit/Events, and policy status; build an **Audit/Warn → Deny** rollout runbook with review/rollback instead of blocking the entire cluster immediately.
10. Complete exercises analyzing version support, rule matching, security, and real-world operational scenarios.

**Practice Boundaries:** VAP and VAP Binding are **cluster-level resources**; even when configured to affect only a single lab namespace, creating/deleting them requires cluster-scoped permissions. Perform the lab only on a kind cluster **dedicated to you**; never apply demo policies to production/shared clusters. Do not modify admission plugins, API server flags, or cluster-wide policies serving others to complete this lesson.

## 1. Where Does Admission Control Sit in an API Request?

### 1.1. From kubectl to Persisted Resource

Consider the operation:

```bash
kubectl apply -f deployment.yaml
```

Conceptually, the API server processes:

```mermaid
flowchart TD
    A["Client: kubectl / controller / GitOps"] --> B["Authentication"]
    B --> C["Authorization: RBAC and other mechanisms"]
    C --> D["Decode, defaulting, API validation,<br/>conversion, and admission processing"]
    D --> M["Mutating admission<br/>may modify object"]
    M --> V["Validating admission<br/>VAP / webhooks / PSA per config"]
    V --> X{"Allowed?"}
    X -->|"No"| E["API error: request not persisted"]
    X -->|"Yes"| S["Persist to API server storage"]
    S --> R["Controllers reconcile desired state"]
```

The diagram depicts **main roles**, without promising absolute ordering across every plugin, conversion/defaulting step, and webhook in every version. What matters for VAP is that the policy evaluates the **admission request** against the object provided in that context, after relevant mutations and before the request is approved for storage.

### 1.2. Three Questions Never to Mix Up

| Question | System Typically Responsible | Example |
|---|---|---|
| **Who is sending the request?** | Authentication | User, ServiceAccount, OIDC identity |
| **Who has permission to perform this action?** | Authorization: RBAC and other mechanisms | Allowed to `create deployments`? |
| **Does the new object satisfy policy?** | Admission: VAP/PSA/webhook… | Does the Deployment exceed 3 replicas? |

For example, a developer has RBAC `create deployments` while a policy caps replicas at 3: the API server may **allow via RBAC yet reject via admission** when a manifest requests 6 replicas.

**VAP does not grant RBAC permissions.** If someone lacks permission to create Deployments, creating a VAP with `expression: "true"` will not let them bypass authorization.

### 1.3. Admission Differs from Reconciliation

VAP is evaluated when an **API request matching its rules** arrives, such as CREATE or UPDATE. It does not run as a periodic controller scanning all old objects and automatically fixing existing Deployments. Thus:

- New policies do not automatically fix previously stored Pods/Deployments.
- A workload can exist with a spec violating a new policy until a matching UPDATE occurs.
- A request touching only status, scale subresource, or another namespace may **not match** the policy rules.
- Controllers (HPA, operators, GitOps) are also API clients; if a controller's request matches a rule, it can be blocked by the policy.

VAP is a **checkpoint at admission**, not a replacement controller continuously reconciling non-compliant specs.

### 1.4. Validating Differs from Mutating

**ValidatingAdmissionPolicy does not modify objects.** CEL expressions return booleans for validation, choosing deny/warn/audit based on the binding.

If you want to **add default labels** or **alter specs** prior to storage, you need an appropriate mutation mechanism (such as built-in defaulting or platform/version-supported mutating admission). You cannot use VAP to assign:

```text
object.metadata.labels["owner"] = "platform"
```

CEL in VAP intentionally **disallows side effects/mutations** like that; checking whether a label exists and *rejecting if missing* is the intended design.

## 2. How Does ValidatingAdmissionPolicy Differ from Webhooks?

### 2.1. Two-Resource Architecture

VAP uses at least two objects:

```text
ValidatingAdmissionPolicy  [cluster-scoped]
    ├── matchConstraints: which API requests may apply
    ├── validations: CEL expressions / messages
    ├── matchConditions: extra filtering conditions (if used)
    ├── variables: intermediate variable declarations (if used)
    ├── paramKind: parameterization (if used)
    └── failurePolicy: how to handle evaluation errors

ValidatingAdmissionPolicyBinding  [cluster-scoped]
    ├── policyName: references the policy
    ├── matchResources: limits target objects/namespaces
    ├── validationActions: Deny / Warn / Audit
    └── paramRef: parameter configuration resource (if policy uses params)

API Request → must match policy and binding → evaluate CEL → action
```

**Policy defines the rule; Binding activates the rule over a scope.** A policy without a matching binding typically **is not applied to reject requests**. One policy can have multiple bindings for different environments with different actions, though overlaps/costs and consistency must be managed.

### 2.2. VAP vs. ValidatingWebhookConfiguration

| Criterion | VAP + CEL | Validating Webhook |
|---|---|---|
| Where logic runs | API server admission CEL evaluation | HTTP(S) service receiving `AdmissionReview` |
| Separate server needed | Not needed for CEL logic | Yes, needs server/cert/network/HA |
| Language | Constrained CEL, typed context | Arbitrary code per webhook implementation |
| Modifies object | No, validation only | Validating webhooks do not mutate either |
| External system lookups | Cannot call arbitrary APIs/services from expressions | Webhook service can call external systems per design/permissions |
| Availability | Depends on API server, CEL, and policies | Adds webhook network/endpoint/TLS dependencies |
| Performance impact | Bounded by CEL evaluation budget | Includes HTTP latency, timeouts, dependencies |
| Complex logic | Best for declarative checks on object/context | Fits logic unexpressible safely in CEL |
| Rollout | Policy/Binding/actions/scoping | Webhook config + service + cert + versions |

Neither is "always best". VAP suits **pure inspection rules without side effects or external data**. Webhooks remain necessary when conditions exceed CEL or need external integration, at the cost of higher operational complexity.

### 2.3. VAP vs. CEL in CustomResourceDefinitions

Kubernetes CRDs can use:

```yaml
x-kubernetes-validations:
  - rule: "self.minReplicas <= self.maxReplicas"
    message: "minReplicas must not exceed maxReplicas"
```

This is **CEL schema validation on a CRD**, primarily constraining the structure/values of custom resources according to their schema.

**VAP** is a general admission resource capable of targeting many API object types (Deployments, Pods, Secrets, ConfigMaps, or CRDs) via match rules. It uses `object`/`oldObject`/`request`/`params` in admission context, not the CRD schema rule's `self` model.

Do not copy `self.spec.foo` verbatim from CRD validation into VAP without adapting variable types/context. Conversely, VAP does not replace mandatory CRD schema/API validation.

### 2.4. VAP vs. Pod Security Admission

PSA enforces Pod Security Standards like Baseline/Restricted through namespace policies and a built-in admission plugin. It is specifically tailored to constrain Pod security levels using pre-built standards.

VAP lets you author **custom organizational policies**, such as requiring Deployments in designated namespaces to have at most three replicas or carry operational labels.

**Do not arbitrarily rewrite all of PSA Restricted in VAP.** Handling Pod fields across OSes/versions plus init/ephemeral containers is complex; leverage PSA for the baseline and use VAP to supplement only where genuinely needed.

### 2.5. VAP vs. Third-Party Policy Engines

Kyverno, OPA Gatekeeper, or similar tools can provide policy libraries, reporting, mutation, auditing, supply-chain checks, and governance workflows. VAP is an API-server-native feature that **does not require installing a policy engine to evaluate supported CEL expressions**.

If the cluster already runs another policy engine, define clear responsibilities:

- Who enforces which policies?
- Are there duplicate validations or conflicting error messages?
- Do mutating webhooks alter objects before VAP inspects them?
- Which controller manages GitOps/policy revisions?
- How do you test without locking deployment pipelines on policy changes?

**Do not install another policy engine yourself** just to test a CEL expression in a lab.

## 3. Version Support Prerequisites: Never Skip Preflight

### 3.1. Feature History

Key milestones:

| Kubernetes Release | VAP Status | Meaning for Manifest Authors |
|---|---|---|
| **v1.26** | Alpha, behind feature gate/corresponding admission config | Experimental API/syntax/semantics, not considered stable |
| **v1.28** | Beta, feature enabled by default per release docs | Check beta API version and actual active plugin |
| **v1.30** | **Stable/GA** | VAP and Binding use `admissionregistration.k8s.io/v1` |
| **Post-v1.30** | Feature stable, though minor capabilities and policies still evolve | Check cluster API discovery, schema, and release notes |

These milestones are **feature history**, not a guarantee that any cluster running that release **definitely has the plugin enabled** or every option available. Cloud managed distributions may have distinct configurations/availability; never infer support from `kubectl` client version alone.

### 3.2. Prerequisites That Must Be Met

To use the `admissionregistration.k8s.io/v1` examples in this lesson:

1. **API server** runs a release supporting VAP v1 (typically Kubernetes v1.30+).
2. API discovery serves `validatingadmissionpolicies` and `validatingadmissionpolicybindings` in the exact group/version.
3. The **ValidatingAdmissionPolicy admission plugin** and related components are enabled in cluster configuration.
4. The operator holds appropriate **cluster-scoped RBAC** to create Policies/Bindings, plus permissions on test objects in the target namespace.
5. CEL expressions/resource rules match the API server's schema.
6. Namespace/Binding matches only the intended requests and does not expand beyond approved scope.

The question "can we use VAP?" **cannot be answered solely from `kubectl version --client`**.

### 3.3. Server and Discovery Inspection Commands

Read-only:

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> version

kubectl --context <APPROVED_CONTEXT> \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context <APPROVED_CONTEXT> \
  explain validatingadmissionpolicy

kubectl --context <APPROVED_CONTEXT> \
  explain validatingadmissionpolicybinding

kubectl --context <APPROVED_CONTEXT> \
  explain validatingadmissionpolicy.spec
```

Inspect resource/API group/version and schema fields. For `kubectl explain`, if client/server versions mismatch or CRDs/APIs are unavailable, results may vary; comparing against raw server API discovery/version is vital.

**Do not use permanent `cluster-admin` privileges just to "check"**. If RBAC forbids viewing Policies/Bindings, ask the platform team for details or a dedicated lab cluster.

### 3.4. Distinguish API Object Existence from Active Plugin Execution

Sometimes the API resource is served, yet the admission plugin or distribution setup does not process requests as expected. Therefore:

- `kubectl api-resources` confirms ability to **query the object type**.
- Creating Policy+Binding for a lab namespace confirms **manifests are accepted**.
- Sending an **intentionally violating** request with `--dry-run=server` confirms it is **actually evaluated/denied**.

A dry-run being **accepted** when it ought to be Denied signals investigation: plugin status, binding selector, rules, CEL logic, propagation, or exemptions. Do not claim a policy protects production merely because a Binding exists.

### 3.5. Do Not Modify API Server Flags for Lab Compliance

If an older cluster lacks support, the proper solution is:

- Use a suitable lab cluster/version.
- Or use existing platform-approved admission mechanisms.
- Or plan a control plane upgrade through proper change processes.

**Never alter `--enable-admission-plugins`, `--feature-gates`, restart `kube-apiserver`, or edit control plane manifests in production yourself.** Admission affects every namespace broadly.

## 4. Structure of ValidatingAdmissionPolicy and Binding

### 4.1. Minimal Example: Limiting Deployment Replicas

A policy can require Deployments **not to exceed 3 replicas when created/updated via the `deployments` resource**:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: limit-replicas.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: ["apps"]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["deployments"]
        scope: Namespaced
  validations:
    - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
      message: "Deployment must not request more than three replicas"
```

**Key points:**

- `apiVersion` is the VAP object's API (stable/v1), **not** the Deployment resource's API.
- `matchConstraints.resourceRules` targets API group `apps/v1`, resource `deployments`, operations CREATE/UPDATE, namespaced.
- `validations[].expression` is a boolean CEL expression; if it evaluates to `false`, validation fails.
- `!has(object.spec.replicas)` guards against accessing an absent `replicas` field before comparing. Kubernetes defaults Deployment replicas, yet you should not rely blindly on optional fields when expressions are reused.
- `failurePolicy: Fail` handles policy evaluation/initialization errors per context; **it does not mean simply having the policy Denies all requests**.
- This policy **has no Binding yet**, so it is not actively enforced on any namespace.

**Scope limitation of the example:** The rule matches only the main `deployments` resource. Requests to the `deployments/scale` subresource (used by HPA or `kubectl scale`) **are not automatically covered by `resources: ["deployments"]`**. This tests creating/updating Deployments, **not an absolute barrier against every way to scale replicas**. Advanced sections cover subresources.

### 4.2. Binding Enables Deny in Selected Namespaces

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: limit-replicas-lab.example.com
spec:
  policyName: limit-replicas.example.com
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        workshop.example.com/replica-limit: "enabled"
```

This Binding **activates the policy only for namespaced requests in namespaces carrying the matching label**, per namespace selector semantics.

- `policyName` must match the VAP's name.
- `validationActions: [Deny]` causes validation failures under this binding to return an API error blocking the request.
- `matchResources.namespaceSelector` constrains scope; namespace labels must be governed via RBAC/admission.
- The Binding name is cluster-scoped and must be managed as an infrastructure resource.

**Warning:** Do not push a Binding with an empty/cluster-wide `namespaceSelector` to production without solid evidence. Both VAP and Binding are cluster-scoped; a selector mistake can block Deployments across many namespaces.

### 4.3. Combined Matching Flow Diagram

```mermaid
flowchart TB
    R["API request CREATE/UPDATE"] --> P{"Matches policy<br/>resourceRules?"}
    P -->|"No"| S["Skip policy"]
    P -->|"Yes"| B{"Matching Binding?<br/>matchResources selectors"}
    B -->|"No"| S
    B -->|"Yes"| C{"matchConditions<br/>allow evaluation?"}
    C -->|"No"| S
    C -->|"Yes"| E["Evaluate CEL validations"]
    E --> V{"All expressions<br/>true?"}
    V -->|"Yes"| A["Policy accepts request<br/>(other checks remain)"]
    V -->|"No"| X["Deny / Warn / Audit<br/>per Binding"]
```

The diagram omits **CEL errors, missing params, and `failurePolicy`**. Those cases take different paths than an expression returning boolean `false` (see Section 8).

### 4.4. One Policy, Multiple Bindings

A VAP can apply in staging with `Warn` and in production with `Deny`:

```text
Policy P: checks Deployment <= 3 replicas
    |
    +-- Staging Binding: namespaceSelector environment=staging
    |       validationActions: ["Warn"]
    |
    +-- Production Binding: namespaceSelector environment=production
            validationActions: ["Deny", "Audit"] (if valid per API)
```

This is an **organizational pattern**, not a recommendation to apply broadly at once. You must control who can attach/change the `environment` label; if developers can edit namespace labels themselves to escape policy, environment separation **is not a security boundary**.

If two bindings match the same request, multiple evaluations/warnings/audit events can fire, making behavior harder to predict when rules change. Keep scopes **clear and intentionally non-overlapping**.

### 4.5. What Do Validation Actions Support?

| Action | Impact When Validation Fails | What Operators See |
|---|---|---|
| `Deny` | Rejects the API request per policy mechanism | Status error and message |
| `Warn` | Returns HTTP warning in response; does not deny from this action alone | `kubectl`/client warnings if displayed |
| `Audit` | Records audit annotation via API audit mechanism when configured | Audit logs/sink if configured |

Depending on version, actions have **combination rules**; specifically, `Deny` and `Warn` **must not be used together in the same Binding** because rejection and warning messages would overlap. `Deny` can pair with `Audit` if accepted by the API; `Warn` can pair with `Audit` to observe before enforcing.

**Do not assume `Audit` automatically creates a Kubernetes Event or stdout log.** Audit relies on API server audit logging/pipeline configuration and may not be accessible to namespace-level users.

### 4.6. How Are Messages Generated When Validation Is False?

```yaml
validations:
  - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
    message: "The number of requested replicas exceeds the approved lab limit"
```

Messages should:

- State the **violated target/rule**.
- Avoid exposing Secret/token contents, internal architecture, or account identifiers.
- Give developers a clear fix (reduce replicas or request an exception).
- Avoid hardcoding a specific controller name if the policy matches multiple clients.

You can use `messageExpression` for dynamic messages in supported versions, though you must check schema/semantics, output data safety, and expression errors. For the lab, use a **static message** to minimize complexity.

### 4.7. Policy and Binding Have Independent Lifecycles

Editing a Policy can alter behavior across **all bindings** referencing it. Thus, rolling out a new expression directly on a policy used by a production `Deny` Binding carries broad risk.

A safer strategy:

1. Create a newly named/versioned policy.
2. Test on a lab namespace with a `Warn`/`Audit` Binding.
3. Verify expected deny/allow cases.
4. Gradually switch bindings for target environments.
5. Keep rollback available and clean up old Policies once unreferenced.

Avoid editing a live production Policy assuming it only affects a single observed workload.

## 5. CEL Basics for ValidatingAdmissionPolicy

### 5.1. What Does CEL Return?

In `validations[].expression`, CEL must evaluate to a **boolean**:

```cel
object.spec.replicas <= 3
```

CEL supports:

- Comparisons: `==`, `!=`, `<`, `<=`, `>`, `>=`.
- Logic: `&&`, `||`, `!`.
- Field presence checks: `has(...)`.
- Membership: `'key' in map` or `value in list`.
- Common collection/macro functions: `all`, `exists`, `exists_one`, `filter`, `map`.
- Certain string operations provided by the CEL environment: `startsWith`, `endsWith`, `matches`.

**CEL is not shell, JavaScript, or Go templates.** Do not use assignment syntax, library imports, or HTTP calls to fetch arbitrary data from expressions.

### 5.2. Safely Checking Optional Fields

Example for replicas:

```cel
!has(object.spec.replicas) || object.spec.replicas <= 3
```

Meaning: if the field is absent, skip the comparison; if present, it must not exceed 3. Decide whether policy should **allow omitting the field** (using Kubernetes defaults) or force manifests to specify it explicitly.

If you want to require users to declare it:

```cel
has(object.spec.replicas) && object.spec.replicas >= 1 && object.spec.replicas <= 3
```

Keep in mind **API defaulting may already have populated the field** before CEL runs, so `has(...)` on the defaulted object does not guarantee the client YAML **explicitly wrote** it. VAP does not reconstruct the original client bytes.

### 5.3. Checking Mandatory Labels

For example, a Deployment must have label `app.kubernetes.io/part-of`:

```cel
has(object.metadata.labels) &&
  'app.kubernetes.io/part-of' in object.metadata.labels &&
  object.metadata.labels['app.kubernetes.io/part-of'] != ''
```

When placed into YAML:

```yaml
validations:
  - expression: >
      has(object.metadata.labels) &&
      'app.kubernetes.io/part-of' in object.metadata.labels &&
      object.metadata.labels['app.kubernetes.io/part-of'] != ''
    message: "Set the app.kubernetes.io/part-of label"
```

**Do not skip `has` and map membership checks** when accessing potentially absent fields/keys. A CEL runtime error can cause API requests to hit `failurePolicy`, unlike a clean boolean `false` validation with a clear message.

### 5.4. Checking Every Container in a Pod

Example checking that image references do not end literally with `:latest`:

```cel
object.spec.containers.all(c, !c.image.endsWith(':latest'))
```

**Intentional limitation:** this expression only catches image references **ending literally with `:latest`**. It does not handle implicit latest tags, digests, registry rewriting, image pull policy, or init/ephemeral containers. **Do not deploy it to production claiming it enforces image digests.**

A proper image provenance policy must carefully parse/validate references, cover `initContainers`, runtime mutators, and subresource admission. If signature verification or registry lookups are required, pure VAP CEL cannot check signatures itself and needs another layer.

### 5.5. CEL Macros `all` and `exists`

Given a Pod's container list:

```cel
object.spec.containers.all(c, c.image != '')
```

means every container has a non-empty image (Pod schema already validates this separately).

```cel
object.spec.containers.exists(c, c.image.endsWith(':debug'))
```

means at least one container uses an image reference ending with that string.

However, macros over large collections or nested expressions consume evaluation budget. **Do not construct overly complex regex/loops** just because CEL supports macros; the API server enforces cost limits to protect admission performance.

### 5.6. Data Types in Expressions

CEL in admission uses types derived from the object schema. Values can be strings, booleans, ints, lists, maps, nulls, or object fields following environment conversion rules.

Common mistake:

```cel
object.spec.replicas <= '3'
```

This compares an integer to a **string** and may be rejected by type checking. Write:

```cel
object.spec.replicas <= 3
```

For Kubernetes Quantities like `resources.requests.cpu`, **never treat them as plain decimals or strings** and compare `<= '500m'` lexicographically. Checking resource quantities requires understanding supported CEL/Kubernetes quantity helpers and versions, or using another suitable policy mechanism.

### 5.7. Avoid Overly Broad Regexes

CEL offers string `matches`, but regexes require review:

- Does the regex match the full string or just a substring?
- Does it avoid false positives with image ports, registry paths, and tags/digests?
- Is evaluation cost acceptable?
- Are absent/null fields handled safely?
- Is it tested across CREATE/UPDATE and multiple API versions?

At admission control, an expression bug can block waves of Deployments; **simple and testable** beats an untested "catch-all" regex.

### 5.8. Reading Practice Without Running Commands

Inspect:

```cel
has(object.metadata.labels) &&
  'owner' in object.metadata.labels &&
  object.metadata.labels['owner'] in ['team-a', 'team-b']
```

Ask yourself:

1. When `labels` is absent → does the expression safely return `false`?
2. Label `owner` present with empty value → what is the result?
3. `owner=team-c` → blocked?
4. If users can freely edit labels, is a self-declared `owner` label a trustworthy security identity?

**Guidance:** The rule verifies **data inside the object**, not external ownership authority. When using labels as a security boundary, prevent users from forging labels.

## 6. CEL Context: object, oldObject, request, namespaceObject

### 6.1. `object` Is the Requested Object

Inside VAP validations, `object` represents the object in the current request. For an `apps/v1 deployments` rule, you can check:

```cel
object.metadata.name.startsWith('team-')
```

or:

```cel
!has(object.spec.replicas) || object.spec.replicas <= 3
```

**Do not blindly apply Deployment attributes to Pods**: `object.spec.template.spec.containers` exists on Deployments, whereas `object.spec.containers` sits directly on Pods. For `deployments/scale`, the object schema is `Scale`, not the full Deployment.

### 6.2. `oldObject` on UPDATE

`oldObject` represents the prior state in operations having an old object, notably `UPDATE`. For `CREATE`, `oldObject` may be absent (null); expressions must guard against that.

**Illustrative condition allowing replicas to increase by at most 2 per UPDATE**:

```cel
oldObject == null ||
  !has(object.spec.replicas) ||
  !has(oldObject.spec.replicas) ||
  object.spec.replicas <= oldObject.spec.replicas + 2
```

**Limitations:** Defaulting and subresources make it hard for this policy to guarantee an absolute replica cap. If applied to other resources, `oldObject` may lack compatible fields. Controller-issued UPDATEs can also be blocked, stalling workloads.

### 6.3. `request` Holds Admission Request Metadata

The `request` context exposes operation, namespace, resource, subResource, and authenticated user info:

```cel
request.operation == 'CREATE'
```

or:

```cel
request.namespace == 'team-a'
```

Respect namespaced vs. cluster-scoped semantics: `request.namespace` may be empty for cluster-scoped resources. Do not treat `request.namespace` as mandatory across every request.

### 6.4. `request.userInfo` and Identity Security

Example checking user info:

```cel
request.userInfo.username.startsWith('system:serviceaccount:')
```

This comes from pre-admission authentication, **not an arbitrary PodSpec label**. Still, relying solely on username strings for admission exemptions can be fragile as auth systems and service accounts evolve. Permission rules **belong in RBAC/authorization where appropriate**, and policy exceptions must be reviewed independently.

Someone with RBAC permission to update Deployments can still be blocked by VAP; conversely, VAP returning `true` grants no extra RBAC permissions to a ServiceAccount.

### 6.5. `namespaceObject`

`namespaceObject` brings the Namespace object containing the requested resource into evaluation context when applicable. This lets CEL read namespace metadata/labels without making HTTP calls to the Kubernetes API.

However, for **cluster-scoped objects**, Namespace creation requests, or special cases, `namespaceObject` may be unavailable. Guard for null and check API semantics:

```cel
namespaceObject != null &&
  has(namespaceObject.metadata.labels) &&
  'environment' in namespaceObject.metadata.labels
```

If you only need to select namespaces by label, **prefer `matchResources.namespaceSelector` on the Binding** for clearer scope, rather than rejecting non-matching namespaces via a `false` validation expression.

### 6.6. `authorizer` in CEL

Kubernetes supports CEL context for authorization checks in VAP in applicable versions, allowing references to `authorizer` via dedicated syntax/methods.

It is **not an arbitrary HTTP client** and should not replace all RBAC policies. Before using it:

- Verify API version and available helper methods on the server.
- Understand which identity and resource scope are being checked.
- Test both allow and deny with real users/ServiceAccounts.
- Avoid circular/expensive logic or exemptions tied to user-mutable labels.

Because this lesson focuses on core features, the lab **does not rely on `authorizer`**, avoiding introducing unnecessary permissions into a demo policy.

### 6.7. Variables You Cannot Assume Are Always Present

| Variable/Context | When Used | Error Guards Needed |
|---|---|---|
| `object` | Current request payload | Schema varies by resource/subresource |
| `oldObject` | Comparisons during UPDATE | Null on CREATE or operations without an old object |
| `request` | Operation/user/resource metadata | Do not assume `namespace` is set on every resource |
| `namespaceObject` | Reading Namespace metadata when applicable | May be null for cluster-scoped/Namespace objects |
| `params` | Parameterized policies with Binding `paramRef` | May be null/missing depending on resolution and policy |
| `variables` | Reusing intermediate expressions in Policy | Must declare right names/types, avoid cycles |
| `authorizer` | Permission checks via CEL admission capabilities | Scope/performance/security review |

**How to write resilient CEL:** guard potentially absent fields, keep expressions simple, test CREATE/UPDATE, and test objects post-defaulting/mutation rather than only handcrafted JSON.

## 7. Match Constraints: Which Requests Does the Policy Cover?

### 7.1. `resourceRules`

Example:

```yaml
matchConstraints:
  resourceRules:
    - apiGroups: ["apps"]
      apiVersions: ["v1"]
      operations: ["CREATE", "UPDATE"]
      resources: ["deployments"]
      scope: Namespaced
```

This defines the set of **requests eligible for evaluation**, not RBAC permissions. A policy targeting Deployments **does not apply** to CronJobs/Pods or the Scale subresource simply because they also run workloads.

### 7.2. Include/Exclude Rules

`resourceRules` and `excludeResourceRules` describe included and excluded resource rules under the `MatchResources` structure.

**Be careful with exclusions:** if a policy aims to protect production workloads, excluding by name/namespace or label can open loopholes. Do not add broad exclusions like "skip all updates from system namespaces" without understanding controller paths.

### 7.3. `matchPolicy` Exact and Equivalent

`matchPolicy` determines how admission matching handles requests across equivalent API versions:

- `Exact`: matches only the exact group/version/resource listed.
- `Equivalent`: can match requests across equivalent API versions of the **same resource**, with conversion handled by the API server when supported.

**`Equivalent` does not match different related resource kinds.** Deployments and Pods do not merge into one object just because a Deployment embeds a Pod template; `deployments/scale` must also be treated as its own subresource.

If a CRD uses a conversion webhook, version equivalence can be subtle; test requests for every API version real clients use.

### 7.4. `namespaceSelector` and `objectSelector`

A Binding can use:

```yaml
matchResources:
  namespaceSelector:
    matchLabels:
      workshop.example.com/replica-limit: "enabled"
```

or filter by object labels:

```yaml
matchResources:
  objectSelector:
    matchLabels:
      app.kubernetes.io/managed-by: platform
```

**Security trap:** If users can set/edit object labels themselves, they can **omit the label so the request skips `objectSelector`**, bypassing a mandatory policy. `objectSelector` fits **opt-in policies or objects with controlled labels**, not security boundaries over user-controlled metadata.

With `namespaceSelector`, anyone permitted to edit Namespace labels can also alter scope. Security policies therefore require **RBAC and admission protecting Namespace label edits**.

### 7.5. Combined Scope of Policy and Binding

If the Policy matches `deployments/UPDATE` and the Binding matches labeled Namespaces, **the intersection of both filters** is evaluated. Never read one rule while forgetting the other filter.

Example:

```text
Policy:  CREATE/UPDATE apps/v1 deployments
Binding: namespaces with label workshop.example.com/replica-limit=enabled

CREATE Deployment in labeled lab namespace    → matches
UPDATE Deployment in labeled lab namespace    → matches
CREATE ConfigMap in lab namespace             → no match
CREATE Deployment in another namespace        → no match
UPDATE deployments/status                     → no match under basic rule
UPDATE deployments/scale                      → no match under basic rule
```

**Do not confuse a Binding matching a namespace with a Namespace resource CREATE request**; Namespaces are cluster-scoped and have distinct selector semantics.

### 7.6. `matchConditions`: CEL Conditions to Skip Requests

Policies can add:

```yaml
matchConditions:
  - name: only-create
    expression: "request.operation == 'CREATE'"
```

When the expression returns false, the policy **skips evaluating validations** for that request. This differs from a validation expression returning false, which triggers a violation.

One reason to use `matchConditions` is avoiding running expensive or inapplicable rules on a subset of requests. However:

- Do not build exemptions on easily forged fields.
- Guard against null/missing request context.
- Name conditions clearly.
- Understand how **evaluation errors** interact with `failurePolicy`.

### 7.7. A False Condition and an Errored Condition Are Two Different Things

With multiple `matchConditions`, if any condition evaluates to **false**, the policy is treated as non-matching per semantics. If none evaluate to false and an evaluation error occurs, the error is handled according to `failurePolicy`.

**Never intentionally cause a CEL error to "skip" a policy.** An expression lacking nullable field guards can fail closed during cluster maintenance and block critical requests.

### 7.8. Tabulate Matching Before Enforcing

Before moving a `Deny` Binding to production, list:

| API Request | Should It Match? | Reason |
|---|---|---|
| Create Deployment in team namespace | Yes/no per policy | Primary target |
| Update Deployment image | Yes if rule checks all UPDATEs | Controllers/GitOps will be affected |
| HPA updates Deployment scale | Explicit decision needed | `deployments/scale` is a subresource |
| Update Deployment status | Usually should not be blocked by spec-only rules | Avoid breaking status controllers |
| Create standalone Pod | Deployment policy does not match | Needs separate policy if Pods must be checked |
| Create CronJob spawning Pods later | Does not match automatically | Account for workload hierarchy |
| Create new Namespace | Usually does not match namespace-scoped Deployment rule | May need separate namespace policy |
| DELETE Deployment | Does not match CREATE/UPDATE example | Policy does not block deletes here |

A clear policy documents **what it does not protect**, not only the happy path.

## 8. `failurePolicy`, `validationActions`, and CEL Errors

### 8.1. Three Outcomes to Distinguish

Suppose the Binding matches and the expression is:

```cel
!has(object.spec.replicas) || object.spec.replicas <= 3
```

The system can observe:

1. **True:** validation passes; this Binding does not impede the request (other admission policies may still reject).
2. **False:** the request **violates the rule**; apply the Binding's `validationActions`.
3. **Evaluation/type/parameter error:** no clean boolean result; `failurePolicy` governs how this error enters admission handling in context, then the applicable action determines impact.

**False does not mean evaluator error.** Even with `failurePolicy: Ignore`, **genuine violations evaluating to false** can still be Denied. `Ignore` does not mean "disable policy for everything".

### 8.2. `failurePolicy: Fail`

```yaml
spec:
  failurePolicy: Fail
```

Fail-closed intent: when a policy evaluation error occurs under Kubernetes-defined conditions, the error is treated as a failure instead of being silently skipped. With a Binding carrying `validationActions: [Deny]`, this can **block** requests when an expression mishandles new data, invalid params, or evaluation errors.

**Operational risk:** An expression like `object.metadata.labels['owner']` without field/key guards can error when an object lacks labels, blocking requests even if the author only intended to warn. Always test **missing fields, nulls, wrong types, CREATE/UPDATE** before enabling `Deny`.

### 8.3. `failurePolicy: Ignore`

```yaml
spec:
  failurePolicy: Ignore
```

Fail-open intent **for certain evaluation errors**: lets admission proceed rather than rejecting requests on evaluator errors per API semantics.

**Limitation:** If the expression validly evaluates to boolean `false`, validation still **fails** and a `Deny` Binding still rejects. `Ignore` does not ensure "every system glitch lets requests pass" when a request clearly violates the rule.

**Security risk:** If an attacker can craft an object/field triggering an evaluation error while `failurePolicy: Ignore` skips it, that creates a policy bypass. Therefore:

- Guard nullable fields instead of relying on `Ignore`.
- Use `Fail` when fail-closed is required and availability is proven.
- Monitor evaluation errors; never flip to `Ignore` just to hide expression bugs.

### 8.4. Simple Behavior Table

Assuming a **`Deny` Binding**, matching policy/binding, and no other policies:

| CEL Result | `failurePolicy: Fail` | `failurePolicy: Ignore` |
|---|---|---|
| True | Validation passes | Validation passes |
| False | Denied per Binding | Denied per Binding |
| Evaluation error | Failure/error handled per Deny → may reject request | Error ignored per semantics → not Denied solely from this error |
| Does not match rules/conditions | Policy skips request | Policy skips request |

This is a learning model; with multiple `validations`, `auditAnnotations`, multi-object parameters, `matchConditions`, and other actions, verify exact behavior against your API server version.

### 8.5. `Warn` and `Audit` Are Not at the Same Level as `Deny`

A Binding with only `Warn`:

```yaml
validationActions:
  - Warn
```

returns warnings when expressions evaluate to `false`, giving developers feedback without blocking requests **solely from that policy**. Other admission checks may still `Deny`.

A Binding with `Audit`:

```yaml
validationActions:
  - Audit
```

records policy violation info in the audit path depending on cluster audit configuration. Without an appropriate audit policy/sink, namespace users may **see no logs at all**.

**Rollout strategy:** start with `Warn`/`Audit` to measure violation rates, then enable `Deny` once workloads are fixed and controllers are tested.

### 8.6. `message` and `messageExpression`

Static message:

```yaml
validations:
  - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
    message: "Deployment replicas must be at most 3"
```

Dynamic message (reference sample, verify version/schema):

```yaml
validations:
  - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
    messageExpression: "'Requested replicas exceed the approved maximum for ' + object.metadata.name"
```

**Never expose sensitive data in `messageExpression`**, especially Secret data, tokens, private annotation values, or restricted internal identities. Admission errors can appear in CI logs and across many users' terminals.

### 8.7. Type Checking Errors Before Runtime

A CEL expression may trigger type-checking warnings or fail to compile:

```cel
object.spec.replicas < 'three'
```

A string is not a number. On VAP, type info/warnings may appear in policy status or API errors depending on version and policy. **Never assume a successfully created API object means CEL executes cleanly.** Always test at least:

- A request that **must be allowed**.
- A request that **must be denied/warned**.
- A request with **absent fields** or unusual objects.
- A request from controllers/subresources if intended to be covered.

### 8.8. Cost and Resource Budget

VAP CEL runs in the API server's admission path, so expressions must be **computationally bounded**. Validation/budget limits can reject or prevent overly expensive policies.

Example causing unnecessary cost:

```cel
object.spec.template.spec.containers.all(c,
  object.spec.template.spec.containers.exists(d, c.name == d.name))
```

This expression nests iterations over the same list **unnecessarily** for a simple check and does not even catch duplicate names as intended (each container matches itself).

Do not optimize by arbitrarily raising API server limits. Instead:

1. Remove pointless loops.
2. Use built-in/CRD schema validations for structural constraints.
3. Use `variables` for reused sub-expressions.
4. Narrow policy scope via `rules`/`matchConditions`.
5. Test against the largest objects real workloads produce.

### 8.9. Relationship Between Multiple `validations`

A policy can hold multiple expressions:

```yaml
validations:
  - expression: "object.metadata.name.size() <= 50"
    message: "Name must be no longer than 50 characters"
  - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
    message: "Replicas must be at most 3"
```

These checks apply to **the same object**; all must be satisfied to pass without violation. **Do not treat the `validations` list like `if/else`**, and do not assume a second expression bypasses the first.

If branching logic is needed, write explicit boolean CEL or split into separate policies/bindings by scope. Do not cram hundreds of unrelated rules into a single hard-to-debug VAP.

## 9. Variables and Parameterizing Policies

### 9.1. `variables` Make Expressions More Readable

When an expression is repeated, `variables` can define shared computations:

```yaml
spec:
  variables:
    - name: requestedReplicas
      expression: "has(object.spec.replicas) ? object.spec.replicas : 1"
  validations:
    - expression: "variables.requestedReplicas <= 3"
      message: "Replicas must not exceed three"
```

This is a **spec snippet**, not a complete VAP. Variables are referenced as `variables.<name>` in supported CEL contexts. The ternary guards the optional field, defaulting to 1 for the Deployment illustration.

**Do not use variables to mask schema mismatches:** if a policy matches Pods instead of Deployments, `object.spec.replicas` still does not exist on Pods regardless of a friendly variable name.

### 9.2. What Problem Do Parameterized Policies Solve?

You have the same rule "replicas <= limit", yet:

```text
namespace team-a  → maxReplicas=3
namespace team-b  → maxReplicas=5
namespace staging → maxReplicas=10
```

Instead of duplicating three VAP expressions, **`paramKind` + `params` + Binding `paramRef`** inject parameters from a resource read by the API server through VAP mechanisms.

Note: **this is not arbitrary HTTP reads of a ConfigMap from an expression.** The API server must know the parameter resource kind, schema, reference, and required permissions.

### 9.3. Parameter Flow Diagram

```mermaid
flowchart TB
    P["ValidatingAdmissionPolicy<br/>paramKind: ReplicaLimit"] --> B["Binding<br/>paramRef: team-a-limits"]
    B --> K["Param resource<br/>ReplicaLimit team-a-limits"]
    K --> CEL["CEL: object.spec.replicas <=<br/>params.spec.maxReplicas"]
    CEL --> R["Deny / Warn / Audit<br/>per binding"]
```

**No parameters are available** if the policy omits `paramKind`; you cannot reference `params.spec...` as if it always exists.

### 9.4. Parameterized Policy Excerpt

Suppose the organization **already defined CRD `ReplicaLimit`** with integer field `spec.maxReplicas` and published its schema:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: parameterized-replicas.example.com
spec:
  failurePolicy: Fail
  paramKind:
    apiVersion: policy.example.com/v1
    kind: ReplicaLimit
  matchConstraints:
    resourceRules:
      - apiGroups: ["apps"]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["deployments"]
  validations:
    - expression: "params != null && (!has(object.spec.replicas) || object.spec.replicas <= params.spec.maxReplicas)"
      message: "Requested replicas exceed the configured limit"
```

**DO NOT apply this excerpt without the CRD existing**: `policy.example.com/v1 ReplicaLimit` is a hypothetical type for illustration; this lesson does not create/edit CRDs outside scope. If the param kind/schema does not exist or is unsupported, the Policy cannot evaluate properly.

### 9.5. Binding `paramRef` Excerpt

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: parameterized-team-a.example.com
spec:
  policyName: parameterized-replicas.example.com
  validationActions: ["Deny"]
  paramRef:
    name: team-a-limits
    namespace: team-a
    parameterNotFoundAction: Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        policy.example.com/group: team-a
```

This is a reference example, **not a runnable lab**. When using parameters:

- The parameter object must exist with the right `apiVersion/kind` and schema.
- Know whether parameters are **namespaced or cluster-scoped** to configure namespaces properly.
- API server/VAP needs to resolve the parameter under supported delegation/mechanisms; govern RBAC and param edit rights.
- `parameterNotFoundAction` decides handling when params are missing under matching conditions; coordinate with `failurePolicy` and `validationActions`.
- A policy can evaluate multiple params when using selectors; test outcomes and performance.

### 9.6. `parameterNotFoundAction` and Configuration Incidents

Suppose a team deletes the parameter resource referenced by a live policy:

- Choosing `Deny` can turn a missing param into blocked requests per policy/`failurePolicy` semantics.
- Choosing `Allow` can skip the check, risking **an unguarded gap**.

Do not choose `Allow` just to "avoid incidents" if the policy enforces a security control. Equally, do not choose `Deny` without a recovery runbook, lest an accidental param deletion lock all deployments.

### 9.7. Safe Production Usage of Params

1. Define the parameter CRD/schema per supported version (if used).
2. Separate permissions to **edit parameters** from permissions to **deploy workloads**, preventing self-raised limits.
3. Manage params and bindings via GitOps/IaC with approval history.
4. Test when params exist, are missing, have wrong schemas, hold zero/negative values, and match multiple params.
5. Verify the policy compiles/evaluates after every update.
6. Monitor errors and keep a parameter recovery runbook.
7. Avoid putting confidential material in param values/messages unless necessary.

**If a policy only needs a fixed replica cap in one namespace**, **avoiding parameters** can be easier and more reliable to operate. Simplicity protects reliability.

## 10. Special Case: Scale Subresource and Controllers

### 10.1. Why Is `deployments` Different from `deployments/scale`?

Kubernetes exposes multiple **subresources**, such as:

```text
apps/v1 /namespaces/ns/deployments/web
apps/v1 /namespaces/ns/deployments/web/scale
apps/v1 /namespaces/ns/deployments/web/status
```

Updates via the main Deployment resource carry an `apps/v1 Deployment`. Requests to `/scale` carry a **`Scale`** object whose schema differs from a full Deployment; `/status` handles controller status updates.

If a VAP rule only specifies:

```yaml
resources: ["deployments"]
```

it **does not automatically match `deployments/scale` or `deployments/status`**.

### 10.2. Why Is HPA Relevant?

HPA normally adjusts replicas via the target workload's **scale subresource**. A policy blocking only main Deployment creates/updates can be bypassed by requests to `/scale`.

Consequence:

- A developer creates a 3-replica Deployment successfully.
- HPA later updates the `Scale` object to 8 replicas.
- Without a rule matching the scale subresource, **the main Deployment VAP does not evaluate that request**.

**Do not claim Section 4's replica cap is a system-wide invariant.** It is a specific limit scoped to the configured API request rules.

### 10.3. Protecting Scale Requires Different Rules and Expressions

By design, you may need policies matching `deployments/scale` (and related workload scale subresources), while verifying:

- Exact resource/subresource and group/version routed into admission by the API server.
- **The `Scale` object schema**, not the full Deployment schema.
- Which subresources HPA, `kubectl scale`, GitOps/operators, and controllers call.
- Impact when Denied: HPA failing to scale up during peak load can cause outages.
- RBAC boundaries and approved exemptions/service accounts.

Conceptual CEL example for a **`Scale` object**:

```cel
object.spec.replicas <= 3
```

Do not copy a full Deployment VAP and simply append `deployments/scale` to `resourceRules` without testing **API discovery, schema, request version, and controller behavior**. Each resource type needs its own allow/deny test matrix.

### 10.4. Status Updates Should Usually Not Be Blocked Arbitrarily

Controllers update `status` to reflect observed state. A validation focused on user-provided desired state should not accidentally block status updates. Blocking status because of an unrelated field can prevent **the Deployment controller from updating status**, causing confusing errors in dashboards/GitOps.

Only match `.../status` UPDATEs if there is a specific policy for status operations reviewed by controller owners. Admission is not the right place to rewrite controller reconciliation logic.

### 10.5. Pod Templates Do Not Equal Pod Creation

Once a Deployment's Pod template is accepted, the ReplicaSet controller creates Pods. If a VAP matches only Deployments, **Pods created through other paths** (direct Pods, Jobs/CronJobs/DaemonSets/StatefulSets) are not checked by that rule.

To protect **all Pod runtime specs**, check admission on Pods or use PSA/other appropriate policies. To protect **templates on each parent resource**, handle each schema individually without missing `initContainers`/`containers`.

### 10.6. Policy Changes Can Affect Automation Too

Clients sending API requests:

```text
kubectl apply → API server
GitOps controller → API server
HPA → scale subresource → API server
Deployment/StatefulSet/Job controllers → resources/subresources
Cluster operators → API server
```

If a policy Denies a controller's UPDATE, the controller typically retries and keeps reporting errors. **Waves of blocked requests generate retry noise, lag, and degraded availability**, not merely a failed `kubectl` command for a developer.

Before enforcing, map all controller request paths and **test at min/max scale** against SLOs—especially for policies touching replicas, resource requests, taints/affinity, or images.

### 10.7. Do Not Create Exemptions via Freely Mutable Labels

A user may be Denied in a policy-labeled namespace and attempt to remove the namespace or object label to bypass it.

**A secure model must protect label-editing rights** with RBAC/authorization/admission and reviews, or use scoping independent of user-editable fields. A selector is only reliable for security when **the scoping metadata comes from a trusted source**.

## 11. Kind Lab: ValidatingAdmissionPolicy + Binding + CEL

This lab demonstrates four things:

1. Creating a **VAP v1 and Binding** on a supporting cluster.
2. Having the Binding enable `Deny` on Deployment CREATE/UPDATE only in **a uniquely labeled lab namespace**.
3. A 2-replica Deployment is accepted by the API server via `--dry-run=server`.
4. A 5-replica Deployment is Denied via `--dry-run=server`, **without actually creating** the violating Deployment.

**No ValidatingWebhook server, Pod Security exception, third-party policy engine, or privileged Pod is required.** Testing admission does not require pulling real images or running Deployments; the API server only evaluates dry-run requests. Still, creating VAP/Binding is a **cluster-level change**, so run this solely on a completely private kind cluster.

### 11.1. Resource List and Ownership Boundaries

```text
Kind cluster:              vap-lab
kubectl context:           kind-vap-lab
Namespace:                 vap-lab
Namespace label:           workshop.example.com/replica-limit=enabled
Cluster-scoped Policy:     replica-limit.vap-lab.example.com
Cluster-scoped Binding:    replica-limit-binding.vap-lab.example.com
Allowed Deployment:        replicas-allowed (server dry-run)
Denied Deployment:         replicas-denied (server dry-run)
Policy constraint:         CREATE/UPDATE apps/v1 deployments, <= 3 replicas
Binding action:            Deny (labeled namespace only)
```

Create these resources only on a cluster you own; use explicit names for clean teardown. Never run `kubectl delete validatingadmissionpolicies --all`, never delete Bindings owned by others, and never apply this policy to a production cluster.

### 11.2. Prepare kubectl, kind, and a Fresh Cluster

Prerequisites:

- `kubectl` and `kind` ready.
- Container engine compatible with kind, able to run a control-plane and worker.
- Kind cluster created with a node image **whose Kubernetes server supports VAP v1**, typically v1.30+.
- Permission to create a kind cluster and cluster-admin rights **inside the lab cluster only**.

Inspect:

```bash
kubectl version --client
kind version
kind get clusters
```

**If cluster `vap-lab` already exists and you are unsure whether it belongs to you, choose another name; do not delete an existing cluster.** With an unused name and a lab-only cluster:

```bash
kind create cluster --name vap-lab

kubectl config get-contexts

kubectl --context kind-vap-lab cluster-info

kubectl --context kind-vap-lab get nodes -o wide
```

kind chooses a node image according to your local kind version/config if unspecified. **Do not assume the default image runs Kubernetes v1.30+.** Inspect the actual server version and API discovery before proceeding.

### 11.3. Verify Server Version, VAP API, and RBAC

```bash
kubectl --context kind-vap-lab version

kubectl --context kind-vap-lab \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context kind-vap-lab \
  explain validatingadmissionpolicy

kubectl --context kind-vap-lab \
  explain validatingadmissionpolicybinding

kubectl --context kind-vap-lab \
  auth can-i create validatingadmissionpolicies.admissionregistration.k8s.io

kubectl --context kind-vap-lab \
  auth can-i create validatingadmissionpolicybindings.admissionregistration.k8s.io
```

**Stop conditions:**

- Kubernetes server does not serve `admissionregistration.k8s.io/v1` for these two types.
- API server is too old and uses alpha/beta versions with a different schema.
- RBAC forbids creating Policies/Bindings.
- The kind cluster is not yours or hosts important workloads.

If the v1 API is unavailable, **stop the lab** or use a platform-supported kind node image/version per procedure; do not copy v1 examples onto alpha/beta clusters and guess fields.

### 11.4. Create the Lab Namespace and Scope Label

Check:

```bash
kubectl --context kind-vap-lab \
  get namespace vap-lab
```

If absent, on your private cluster:

```bash
kubectl --context kind-vap-lab \
  create namespace vap-lab

kubectl --context kind-vap-lab \
  label namespace vap-lab \
  workshop.example.com/replica-limit=enabled

kubectl --context kind-vap-lab \
  get namespace vap-lab --show-labels
```

The label belongs on the **Namespace**, not the Deployment. Because the Binding uses `namespaceSelector`, adding or omitting the label on a Deployment makes no difference if the namespace itself is unlabeled.

If the namespace already exists and holds someone else's resources, pick a different unique name and update **all** `metadata.namespace`/commands rather than deleting their namespace to "claim the name".

### 11.5. Policy Manifest: vap-policy.yaml

Save local file `vap-policy.yaml`:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: replica-limit.vap-lab.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups:
          - apps
        apiVersions:
          - v1
        operations:
          - CREATE
          - UPDATE
        resources:
          - deployments
        scope: Namespaced
  validations:
    - expression: "!has(object.spec.replicas) || object.spec.replicas <= 3"
      message: "Lab Deployment must request no more than three replicas"
```

Points to verify:

- `kind: ValidatingAdmissionPolicy` is **cluster-scoped**; do not set `metadata.namespace`.
- `failurePolicy: Fail` lets you observe evaluator error behavior under `Deny` if triggered, though the lab expression guards the optional field.
- Rules match only `apps/v1 deployments` on CREATE/UPDATE, not Pods/ConfigMaps/Scale.
- Validation returns false when `replicas=5`.
- Policy has a unique demo prefix name for safe cleanup.

**Do not rely on this policy to strictly cap HPA**; `deployments/scale` is not matched here.

### 11.6. Binding Manifest: vap-binding.yaml

Save local file `vap-binding.yaml`:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: replica-limit-binding.vap-lab.example.com
spec:
  policyName: replica-limit.vap-lab.example.com
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        workshop.example.com/replica-limit: "enabled"
```

Reminder: **Binding is also cluster-scoped**, though evaluation scope is narrowed via `matchResources.namespaceSelector`. Avoid adding a user-editable `objectSelector` that could be bypassed; the policy matches Deployments inside the labeled lab namespace.

### 11.7. Inspect Diff and Dry-Run of the Two Policy Objects Themselves

```bash
kubectl --context kind-vap-lab \
  apply --dry-run=server -f vap-policy.yaml -o name

kubectl --context kind-vap-lab \
  apply --dry-run=server -f vap-binding.yaml -o name

kubectl --context kind-vap-lab \
  diff -f vap-policy.yaml

kubectl --context kind-vap-lab \
  diff -f vap-binding.yaml
```

`kubectl diff` may exit with code 1 when differences exist. Dry-run **does not activate a new policy**, because objects only exist transiently for the request. To test real `Deny` behavior, create the Policy and Binding in the **lab cluster** first.

Specifically, if Binding dry-run reports the Policy does not exist yet, apply the **Policy first** and then test the Binding; do not assume every version lets you dry-run a Binding referencing an absent policy. Check exact API errors.

### 11.8. Apply Policy First, Binding Second

On private kind only:

```bash
kubectl --context kind-vap-lab \
  apply -f vap-policy.yaml

kubectl --context kind-vap-lab \
  get validatingadmissionpolicy replica-limit.vap-lab.example.com -o yaml

kubectl --context kind-vap-lab \
  apply -f vap-binding.yaml

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybinding \
    replica-limit-binding.vap-lab.example.com -o yaml
```

Read carefully:

- Policy and Binding names match.
- Expression and message are accurate.
- Resource rules match `apps/v1 deployments`.
- Binding action is `Deny`.
- Namespace selector matches only the lab label.
- Any type-checking warnings or status conditions reported by the server.

Some components reconcile asynchronously; right after applying, do not assume seeing the Binding proves the policy is already evaluating. **The negative test is the final proof.**

### 11.9. Valid Deployment: deploy-allowed.yaml

Save local file `deploy-allowed.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: replicas-allowed
  namespace: vap-lab
  labels:
    app: replicas-allowed
spec:
  replicas: 2
  selector:
    matchLabels:
      app: replicas-allowed
  template:
    metadata:
      labels:
        app: replicas-allowed
    spec:
      containers:
        - name: web
          image: nginx:1.28-alpine
          ports:
            - containerPort: 80
```

You do not need to run NGINX to evaluate VAP. The Deployment manifest satisfies Kubernetes schema; the lab **only sends server-side dry-runs**, so no images are pulled and no real Pods are created.

### 11.10. Violating Deployment: deploy-denied.yaml

Save local file `deploy-denied.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: replicas-denied
  namespace: vap-lab
  labels:
    app: replicas-denied
spec:
  replicas: 5
  selector:
    matchLabels:
      app: replicas-denied
  template:
    metadata:
      labels:
        app: replicas-denied
    spec:
      containers:
        - name: web
          image: nginx:1.28-alpine
          ports:
            - containerPort: 80
```

**Do not run a normal apply on the violating manifest.** Submit it only with `--dry-run=server` to observe the admission Deny.

### 11.11. Positive Test via Server-Side Dry-Run

```bash
kubectl --context kind-vap-lab -n vap-lab \
  apply --dry-run=server \
  -f deploy-allowed.yaml -o name
```

Expected:

```text
deployment.apps/replicas-allowed
```

or a dry-run success message depending on kubectl version. This proves schema/admission accepts the valid request; **it does not prove the deployment created Pods or that a Service has traffic**.

If the valid request is unexpectedly Denied:

- Read the exact error to see which policy rejected it.
- Check if other policies exist on the lab cluster.
- Verify CEL expression types, namespace labels, and Binding.
- Check server version/feature support.

### 11.12. Negative Test via Server-Side Dry-Run

```bash
kubectl --context kind-vap-lab -n vap-lab \
  apply --dry-run=server \
  -f deploy-denied.yaml -o name
```

Expected when the VAP plugin is active and properly scoped:

```text
Error from server (Forbidden/Invalid/...):
  ... Lab Deployment must request no more than three replicas ...
```

**Exact wording/status reason may vary** by API server/kubectl version and other admission plugins. The pass criterion is that **the request is rejected due to VAP validation**, carrying the matching policy/message, **not** merely exiting non-zero from missing RBAC or invalid YAML.

**Do not run `kubectl apply -f deploy-denied.yaml`** just to get a Deny proof. Server dry-run suffices to test admission without creating a violating deployment.

### 11.13. Verify Dry-Run Created No Deployments

```bash
kubectl --context kind-vap-lab -n vap-lab \
  get deployments

kubectl --context kind-vap-lab -n vap-lab \
  get deployment replicas-allowed

kubectl --context kind-vap-lab -n vap-lab \
  get deployment replicas-denied
```

In the fresh lab namespace, expect neither Deployment to exist because all requests used dry-run. **`NotFound` alone does not prove VAP denied it**: both allowed dry-runs and denied dry-runs persist nothing; capture the output/exit code of both tests to distinguish them.

### 11.14. Verify Namespace Selector Scope

Check:

```bash
kubectl --context kind-vap-lab \
  get namespaces --show-labels

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybinding \
  replica-limit-binding.vap-lab.example.com -o yaml
```

Expect the Binding to select only namespaces carrying `workshop.example.com/replica-limit=enabled`. **Do not label another namespace** just to test the policy. If you want an exclusion test, create a disposable control namespace on the same kind cluster with a separate deployment manifest in that namespace, though that is optional and not required for the core result.

### 11.15. If the Negative Test Is Unexpectedly Allowed

Do not rush to deploy the policy to production. Check in order:

1. Does the server support VAP v1 and is the admission plugin actually active?
2. Was `vap-policy.yaml` actually persisted, not only dry-run?
3. Was `vap-binding.yaml` persisted with the exact right `policyName`?
4. Does namespace `vap-lab` carry the exact right label key/value?
5. Does `resourceRules` match `apps/v1 deployments CREATE`?
6. Does the expression truly return false for `replicas: 5`?
7. Are type-checking/param errors logged in Policy status?
8. Is there propagation delay or special API server config?

**Do not "fix" it by removing `namespaceSelector` from the Binding**: that expands the blast radius to every namespace without fixing the root cause.

### 11.16. If the Negative Test Is Blocked by Another Cause

For example, the API returns:

```text
Error from server (Forbidden): User cannot create deployments
```

This is an **RBAC denial**, not VAP succeeding. Schema errors like selector Pod labels mismatching template labels can also cause rejections.

Conclude VAP Deny only when the error/message/evidence **ties directly to the policy/CEL**. Use the lab namespace and adequate permissions inside the kind cluster; do not escalate production permissions.

### 11.17. Read Policy Status and CEL Warnings

```bash
kubectl --context kind-vap-lab \
  get validatingadmissionpolicy \
  replica-limit.vap-lab.example.com -o yaml

kubectl --context kind-vap-lab \
  describe validatingadmissionpolicy \
  replica-limit.vap-lab.example.com

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybindings
```

Depending on version and features, Policy status may report type-checking/expression warnings; the API may not populate every field immediately. **Do not rely on the absence of warnings alone** as proof the expression is valid. Combine positive/negative admission tests with exact error checks.

If API server audit logs are needed, read them only through authorized platform/admin channels; **never enable API server debug logging or extract Secret values** as test data.

### 11.18. Conditional Extension: Switch Action to Warn

**Optional on private kind cluster:** After confirming `Deny` works, you can simulate rolling from warning to enforcement by editing the **lab binding file**:

```yaml
spec:
  policyName: replica-limit.vap-lab.example.com
  validationActions:
    - Warn
  matchResources:
    namespaceSelector:
      matchLabels:
        workshop.example.com/replica-limit: "enabled"
```

This is an **excerpt** of only the `spec` section to change, not a full Binding. Update `vap-binding.yaml` accordingly, then:

```bash
kubectl --context kind-vap-lab \
  apply --dry-run=server -f vap-binding.yaml -o name

kubectl --context kind-vap-lab \
  diff -f vap-binding.yaml

# Only on private kind cluster after checking diff:
kubectl --context kind-vap-lab \
  apply -f vap-binding.yaml

kubectl --context kind-vap-lab -n vap-lab \
  apply --dry-run=server -f deploy-denied.yaml -o name
```

Once the live Binding uses `Warn`, the 5-replica request may be **accepted by admission alongside a warning**, because this policy does not Deny. Do not call that a bypass: that is the exact purpose of `Warn`.

**After testing, restore the Binding file to `validationActions: [Deny]` if continuing the lab**, and re-verify `Deny`. Never switch production actions from `Deny` to `Warn` without change approval.

### 11.19. Another Extension: Testing UPDATE Without Creating Real Pods

The main lab proves `CREATE`. Testing `UPDATE` requires a real existing Deployment. However, creating a real Deployment makes the ReplicaSet controller create Pods, pulling images and consuming resources.

**Instead of doing that in the required exercise**, do this:

- Explicitly document that `UPDATE` is selected by the rules yet untested by this dry-run lab.
- In a separate staging/CI test cluster, if needed, use a controlled disposable workload with quotas and cleanup.
- When changing resources/versions, test update paths across `kubectl`, GitOps, and controllers.

**Do not claim CREATE dry-run proves UPDATE, HPA, and the Scale subresource all work properly.** Testing must cover each real API request path.

### 11.20. Cleanup in Proper Order, Scope, and Ownership

Before cleanup, confirm only the two cluster-scoped objects **created by this lab** exist:

```bash
kubectl --context kind-vap-lab \
  get validatingadmissionpolicy replica-limit.vap-lab.example.com

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybinding \
    replica-limit-binding.vap-lab.example.com

kubectl --context kind-vap-lab \
  get namespace vap-lab --show-labels
```

Even if you changed the Binding to `Warn`, you do not need to revert it to `Deny` just to clean up; **delete the Binding first** to deactivate policy scope:

```bash
kubectl --context kind-vap-lab \
  delete -f vap-binding.yaml

kubectl --context kind-vap-lab \
  delete -f vap-policy.yaml
```

Note: Kubernetes delete acts on `kind` and `metadata.name` in the file, regardless of the final `validationActions` value in the file. **Use only files carrying unique lab names cross-checked against live API objects.**

If the namespace was created solely for this lab and holds no important resources:

```bash
kubectl --context kind-vap-lab \
  delete namespace vap-lab

kubectl --context kind-vap-lab \
  get validatingadmissionpolicies

kubectl --context kind-vap-lab \
  get validatingadmissionpolicybindings
```

Never delete with `--all` to avoid deleting other people's Policies/Bindings. Cluster-scoped objects persist even when a namespace is deleted: **namespace cleanup does not automatically delete VAPs or Bindings**.

Only if **the entire `vap-lab` kind cluster belongs solely to you** and holds no one else's data/labs:

```bash
kind delete cluster --name vap-lab
```

The last command destroys **the entire kind cluster**, not just the namespace. Never substitute a similarly named production cluster in that command.

### 11.21. Practice Results Record Table

| Test | Expected Outcome | Can Assert | Cannot Assert |
|---|---|---|---|
| Server v1 discovery | VAP/Binding served | API version supports types | Admission plugin executes properly |
| RBAC can-i | `yes` in kind cluster | Lab user has permission | Production user has permission |
| Policy apply | Object stored | Policy schema accepted | Policy takes effect without a Binding |
| Binding apply | Binding exists, right scope | Policy is bound | CEL has evaluated on a real request |
| Positive dry-run | 2-replica Deployment allowed | This request is not Denied by policy | Deployment is running/Ready |
| Negative dry-run | 5-replica Deployment VAP Denied | CEL/rules/action match this case | All subresources are protected |
| No Deployment objects | `NotFound` | Dry-run persists nothing | Does not distinguish allow vs. deny alone |
| `Warn` test | Warning issued, request may pass | Rollout action is observable | Same policy enforces `Deny` |
| Cleanup | Exact Binding/Policy/Namespace removed | Lab objects gone | Other clusters are also clean |

**The most important evidence is a reproducible positive/negative admission response pair on the lab cluster**; never cherry-pick one favorable message and skip the other test.

### 11.22. What the Lab Does Not Verify

The lab **does not**:

- Run Kubernetes autoscalers, HPA, or test `deployments/scale`.
- Block Pods, CronJobs, Jobs, DaemonSets, or StatefulSets via this policy.
- Use parameter CRDs/`paramRef`.
- Build an audit pipeline or compare against external policy engines.
- Benchmark CEL evaluation cost on production-sized objects.
- Prove every Kubernetes distribution/provider supports VAP.
- Prove a VAP-only policy stops every security attack.

Stating exact scope helps learners understand admission as **a matched and evaluated set of requests**, not automatic protection over every Kubernetes behavior.

## 12. Layered VAP Troubleshooting

### 12.1. Decision Tree

```mermaid
flowchart TB
    A["Request lacks expected outcome"] --> B{"Does API support<br/>VAP v1?"}
    B -->|"No"| BV["Server/version/API discovery<br/>incompatible"]
    B -->|"Yes"| C{"Are Policy and Binding<br/>persisted?"}
    C -->|"No"| CV["RBAC, YAML schema,<br/>resource names"]
    C -->|"Yes"| D{"Do rules and selectors<br/>match request?"}
    D -->|"No"| DV["Group/version/resource/<br/>subresource, ns labels"]
    D -->|"Yes"| E{"Does CEL compile/evaluate<br/>right types and values?"}
    E -->|"No"| EV["Status warnings, missing fields,<br/>params, failurePolicy"]
    E -->|"Yes"| F{"Are Binding actions<br/>right Deny/Warn/Audit?"}
    F -->|"No"| FV["Inspect validationActions,<br/>policy overlap, audit config"]
    F -->|"Yes"| G["Read exact API response<br/>and other admission checks"]
```

Any branch may involve **multiple causes simultaneously**. For instance, a Binding matches while a policy expression errors, at the same time user RBAC fails before admission. Determine **how far the request actually progressed** rather than blindly editing expressions.

### 12.2. Start from Context and API Discovery

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> version

kubectl --context <APPROVED_CONTEXT> \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicies

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicybindings
```

If resource types do not exist:

- Server may be too old or not serving the API.
- API group/version differs from example syntax.
- Cluster distribution/version configuration does not support it.

**Do not check `kubectl version --client` and conclude the control plane has the stable feature.**

### 12.3. Binding References the Wrong Policy

A Binding has:

```yaml
spec:
  policyName: replica-limt.example.com
```

while the Policy is named `replica-limit.example.com`. That is a naming typo, not a CEL error.

Investigate:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicy <POLICY_NAME> -o yaml

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicybinding <BINDING_NAME> -o yaml
```

Compare `metadata.name` and `spec.policyName` character-by-character, including dots and hyphens. Never edit a live production Binding without reviewing impact.

### 12.4. Binding Does Not Match the Namespace

If the label is:

```text
workshop.example.com/replica-limit=enabled
```

yet the Binding matches `"enforce"`, requests are skipped. Inspect:

```bash
kubectl --context <APPROVED_CONTEXT> \
  get namespace <NAMESPACE> --show-labels

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicybinding <BINDING_NAME> -o yaml
```

**Do not remove `namespaceSelector` to test in production.** Use a staging namespace with reviewed labels, or inspect the exact mismatch.

### 12.5. Policy Matches Deployment, Yet Requests Go Through Scale

A user runs:

```bash
kubectl --context <APPROVED_CONTEXT> -n <NAMESPACE> \
  scale deployment/<DEPLOYMENT_NAME> --replicas=8
```

**Conceptual example only; do not run against production from this lesson.** If Policy rules specify only `resources: ["deployments"]`, the `Scale` subresource is not matched.

Inspect audit/request paths or controller behavior to confirm the operation. To limit `/scale`, add a new rule and expression matching the `Scale` object schema and test HPA. Never modify an active policy while autoscaling is mitigating a traffic spike.

### 12.6. Violation Deny vs. RBAC Forbidden?

Two errors can look similar:

```text
Forbidden: User cannot create deployments
```

and:

```text
Denied by validating admission policy:
  Deployment must request no more than three replicas
```

The first comes from authorization; the second from validation. **RBAC denial runs before admission**, so never use an unauthorized request as a VAP test.

### 12.7. CEL Syntax/Type Errors

Example:

```cel
object.spec.replicas < 'three'
```

Numbers and strings are incompatible. Check:

- Policy `status`/type-checking warnings when exposed.
- API errors when creating/editing the Policy.
- Admission subsystem logs via platform team if permitted.
- Minimal expressions and positive/negative dry-run tests.

Do not take another request succeeding as proof that the current expression evaluated cleanly: it may simply **not match the Binding**.

### 12.8. Missing Fields and `failurePolicy: Fail`

Expression:

```cel
object.metadata.labels['owner'] == 'platform'
```

can error when the map/key is missing. With `failurePolicy: Fail` and `Deny`, the API may reject with an evaluator error rather than the intended `"owner label required"` message.

Fix with guards:

```cel
has(object.metadata.labels) &&
  'owner' in object.metadata.labels &&
  object.metadata.labels['owner'] == 'platform'
```

Test objects with absent labels, empty labels, wrong owner, and right owner. **Do not switch `Fail` to `Ignore` to avoid writing guards.**

### 12.9. `params` Not Found

When a Policy uses `paramKind` and a Binding uses `paramRef`, check:

- `paramKind` `apiVersion/kind` and CRD/schema.
- Does the param object name/namespace exist?
- Does the Binding have the right `paramRef.name` or selector?
- Are required permissions to resolve parameters ready?
- How do `parameterNotFoundAction`, `failurePolicy`, and `validationActions` interact?

A change to param namespace/name can flip a policy **fail-open or fail-closed** unexpectedly. Never delete a param before migrating all Binding references.

### 12.10. `Warn` Does Not Appear in Terminal

If a Binding uses `Warn` and CEL returns false, `kubectl`/clients can display HTTP warnings. However, logs/formatting/transport can alter presentation; CI tools may hide warnings.

Verify the exact Binding/action, request match, client stderr/warnings, and API server behavior. Do not claim a policy isn't running solely because "no warning showed up on a dashboard".

### 12.11. `Audit` Does Not Produce Kubernetes Events

`Audit` in a Binding writes **API audit record annotations** when audit logging is configured. It **does not automatically create `Event` objects** in a namespace or arbitrary Prometheus metrics.

To track violations:

1. Define audit policy/sink/retention with the platform team.
2. Wire the pipeline to dashboards/alerting.
3. Group by policy, binding, namespace, and client.
4. Avoid logging raw Secret/object payloads.
5. Test a violating request in a lab namespace and verify the audit sink records it.

### 12.12. HPA or Controllers Continuously Denied

Symptoms:

- HPA reports errors updating scale.
- GitOps controller keeps retrying the same manifest.
- Operators report reconciliation failures.
- Deployment rollouts fail to progress.

Investigate request paths, operations, policy scope, and matching clients. **Do not disable all VAPs**; isolate the faulty policy and follow the owner-approved Binding rollback runbook.

### 12.13. One Policy Blocks Every Deployment Across Many Namespaces

Possible reasons:

- Binding lacks an appropriate `namespaceSelector`.
- Namespace labels are too broad or reused.
- A second Binding matches cluster-wide.
- Policy `matchConstraints` covers more resource rules than intended.
- Expression error combined with `Fail`/`Deny`.

**Prioritize halting rollout and shrinking blast radius per change plan**, rather than mass-editing labels across all namespaces without understanding impact.

### 12.14. Quick Triage Table

| Symptom | Causes to Check | Evidence |
|---|---|---|
| `no matches for kind ValidatingAdmissionPolicy` | Older API server or API group/version not served | `version`, `api-resources`, `explain` |
| `unknown field` when applying Policy | Wrong schema/API version/indentation | Server-side dry-run, `explain` |
| Binding exists, yet request not Denied | Selector/rules mismatch, action `Warn`/`Audit` | Policy+Binding YAML, namespace labels |
| Violates via `kubectl scale` yet not Denied | `/scale` subresource unmatched | Resource rules, request path |
| Request unexpectedly Denied without clarity | CEL error, other admission policy | Error body, policy status, logs |
| Policy shows type-check warnings | Expression/schema mismatch | `status.typeChecking`, dry-run cases |
| `failurePolicy: Ignore`, yet `false` still Denied | `Ignore` only handles evaluation errors | Validation result vs. error |
| `paramRef` points to missing object | Missing param action, RBAC, namespace | Binding `paramRef`, param kind/object |
| `Warn` does not block | Action only warns | Binding `validationActions` |
| `Audit` shows no Events | Audit pipeline differs from Event API | API audit logs/config |
| Controller Deployments stuck | Policy denies CREATE/UPDATE on controller path | Events, controller logs, `resourceRules` |
| Scope expands unexpectedly | Label permissions/Binding overlap | All Bindings, namespace labels |
| Regex/cost error | Expression too complex/hits limits | Policy warnings, API error |
| Request denied by RBAC | Authorization runs before VAP | `auth can-i`, error |
| Existing resources still non-compliant | Admission is not periodic reconciliation | Rule triggers, object update history |

## 13. Production Runbook: From Policy Proposal to Safe Deny

A `ValidatingAdmissionPolicy` directly affects **deployment, scaling, and incident recovery**. Rejecting an invalid change can be right, while wrongly rejecting an HPA/operator API call under heavy load can trigger an outage. Therefore, policy rollouts must follow **evidence-based change management with narrow scope and clear rollback**.

### 13.1. Phase 0 — Define Requirements and Owners

Before writing CEL, answer:

1. What is the business requirement: naming standards, owner labels, replica caps, image sources, or resource requests?
2. Why do existing API schemas/PSA/RBAC not already cover it?
3. Does the policy apply to **CREATE**, **UPDATE**, **DELETE**, **CONNECT**, or specific subresources?
4. Which resource types/groups/versions must match?
5. Which namespaces/teams/environments must enforce it?
6. Can users edit the metadata used to select scope?
7. Which controllers also send the same request? Are HPA/GitOps/operators affected?
8. Should failure mode be `Deny` or `Warn`/`Audit`? Why?
9. Is there a governed exception workflow?
10. Who owns the policy, Binding, audit dashboard, and rollback?

**Never build a policy "just because VAP can do it"**; compare against PSA, API validation, Namespace `ResourceQuota`/`LimitRange`, RBAC, and other controllers. For instance, capping total namespace CPU/memory fits `ResourceQuota` better than a CEL rule checking each Deployment individually.

### 13.2. Phase 1 — Inspect Capabilities on the Cluster

Read-only:

```bash
kubectl config get-contexts

kubectl --context <APPROVED_CONTEXT> version

kubectl --context <APPROVED_CONTEXT> \
  api-resources --api-group=admissionregistration.k8s.io

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicies

kubectl --context <APPROVED_CONTEXT> \
  get validatingadmissionpolicybindings
```

Verify:

- Does the server support VAP/Binding v1?
- Are the feature/admission plugins enabled by the platform?
- Which existing policies/controllers enforce similar rules?
- Does RBAC allow the policy management group to apply changes?
- Does audit configuration provide data to evaluate impact?

If RBAC is missing, **do not propose granting `cluster-admin` to the entire developer team**. Only a dedicated pipeline/service account managing admission policies should hold appropriate cluster-scoped rights, subject to review.

### 13.3. Phase 2 — Write a Threat Model and Failure Model

Specify:

- **Assets to protect:** production workload availability, data, Secrets, cluster control plane.
- **Actors:** developers, CI service accounts, GitOps controllers, operators, and anyone permitted to edit namespace labels.
- **Bypass paths:** updating subresources, alternate resource kinds, user-mutable `objectSelector`, altered or missing `paramRef`, `failurePolicy: Ignore`.
- **Availability risks:** CEL type-checking bugs, cost limits, fail-closed during incidents, policy accidentally targeting system namespaces.
- **Exception path:** ticket, approver, expiration, bounding conditions, and auditing.

A policy blocking Deployment replicas on the main resource protects **only one update path**; the threat model must clarify whether HPA `/scale` is permitted to exceed the cap for SLOs or needs separate controls.

### 13.4. Phase 3 — Choose the Right Mechanism

| Need | Mechanism to Consider First | Reason |
|---|---|---|
| Allow only team X to create Deployments | RBAC | Authorization problem |
| Block privileged Pods/hostPath | PSA Restricted/Baseline | Built-in standardized policy |
| Add default annotations | Mutating admission/defaulting | VAP does not mutate |
| Constrain a field on a CRD | CRD schema + CEL | Places constraint right on the data type |
| Require a specific label on Deployments | VAP CEL | Simple, no separate webhook server needed |
| Cap total namespace resources | `ResourceQuota`/`LimitRange` | Purpose-built quota controllers |
| Verify image signatures from registry | Approved signature admission solution/webhook | CEL cannot call registries to verify |
| Check external ticket/database state | Approved webhook/service integration | Needs data external to request |
| Maintain replicas and Ready workloads | Deployment/HPA/controllers | Reconciliation, not admission alone |

Not every "nice-to-have" policy belongs in VAP. A properly layered model **is easier to operate** than forcing VAP to handle all security alone.

### 13.5. Phase 4 — Design Policy and Binding Separately

Decisions:

- **Policy name/version:** separate major changes for clean rollback.
- **ResourceRules:** exact group/version/resources/operations/scope.
- **matchPolicy:** `Exact`/`Equivalent` per supported API versions.
- **MatchConditions:** if extra filtering is needed; never use as fake label-based exemptions.
- **Validation expressions:** boolean, guarding missing fields and nulls.
- **FailurePolicy:** `Fail`/`Ignore` per protection requirements and SLOs.
- **Binding scope:** `namespaceSelector`/`objectSelector` on trusted metadata only.
- **Validation actions:** `Warn`/`Audit` during trials, `Deny` after approval.
- **Parameters:** only when sharing across varied limits with existing CRD schema/permissions.

**Do not bundle both policy and cluster-wide `Deny` binding in one unreviewed apply**; separating lifecycles lets you deploy an unenforced Policy first, then enable scoped Bindings.

### 13.6. Phase 5 — Build an Allow/Deny Test Matrix with Edge Cases

A change review is inadequate if it only tests "creating a 2-replica Deployment succeeds".

| Test | Expected | Traps to Check |
|---|---|---|
| CREATE Deployment `replicas=2` in target namespace | Allow | Right API/Binding |
| CREATE Deployment `replicas=5` in target namespace | Deny/Warn per phase | CEL returns false cleanly |
| CREATE Deployment omitting `replicas` | Designed outcome | Defaulting/`has` |
| CREATE Deployment in out-of-scope namespace | Skip | Right `namespaceSelector` |
| CREATE ConfigMap in same namespace | Skip | Right `ResourceRule` |
| UPDATE Deployment from 2 to 5 | Deny if matching UPDATE | Operation rules |
| UPDATE Deployment changing image only, valid replicas | Allow | No false blocking |
| UPDATE `/scale` from 2 to 5 | Per separate policy | Subresource bypass/controller |
| UPDATE `/status` | Skip if rule is main-resource only | Do not block status controllers |
| HPA scale-up under high load | SLO-safe by design | Controller rights and subresources |
| Param missing/null, if used | Intentional fail/allow | `paramRef`/`failurePolicy` |
| CEL invalid type/missing label | No unpredictable errors | Expression guards |
| Namespace label edited by user | Cannot bypass if security policy | RBAC/admission label ownership |

Each row requires **real results from staging/CI**, not guesses from field names.

### 13.7. Phase 6 — Enable `Warn`/`Audit` on a Small Scope

In a staging cluster or canary namespace:

1. Apply Policy (no `Deny` Binding).
2. Apply Binding targeting a **dedicated namespace label**, `validationActions: ["Warn"]` or `Warn`+`Audit` per version.
3. Send valid/invalid test requests with `--dry-run=server`.
4. Read HTTP warnings and API audit records if available.
5. Record controller requests flagged with violations.
6. Check `typeChecking` errors and evaluation cost.
7. Fix policy expressions/matching before widening scope.

**`Warn` does not protect production**; it is a pre-enforcement testing tool. Never deploy a security-critical policy in `Warn` only and report that "protection is enabled".

### 13.8. Phase 7 — Canary `Deny`

Pick a production namespace with owner consent, low-dependency workloads, and clean rollback. Verify real clients:

- `kubectl`/manual deployments.
- GitOps reconciliation.
- HPA/scale subresource if policy touches replicas.
- Operators and update controllers.
- Namespace lifecycle/labels.

Switch the Binding to `Deny` inside **canary scope** only when:

- No unexpected violations appear.
- No controllers get stuck retrying.
- Audit/readiness/SLOs remain healthy.
- On-call staff and a rollback plan are ready.

**Never jump straight to "cluster-wide Deny" in one step just because 2 lab manifests passed.**

### 13.9. Phase 8 — Expand with Constrained Permissions

After canary:

1. Expand to the next namespace cohort.
2. Compare admission deny rates and workload SLOs.
3. Avoid overlapping scopes across bindings/policy engines.
4. Document per-namespace/environment exceptions.
5. Attach owners on Policy/Binding in GitOps.
6. Save baseline version for rollback.

If the policy sets `failurePolicy: Fail`, on-call responders must be able to handle an evaluator error blocking deploys. Fail-closed is a protective choice that **does not waive availability and observability requirements**.

### 13.10. Phase 9 — Rollback During an Incident

If a new policy blocks critical requests:

- Identify the **exact Binding** producing the effect and which policy it references.
- Narrow scope or temporarily shift action per **approved emergency procedure**, favoring the smallest reversible change.
- Do not randomly alter all namespace labels.
- Do not delete all VAP policies or disable admission plugins on the control plane.
- If removing the policy is necessary, **delete/disable the Binding first** to halt enforcement, then handle the Policy after investigation.
- Capture deny/audit logs and fix the rule before re-enabling.

**Rollback authorization matters**: permissions to edit cluster-scoped objects should not be given to all developers, yet on-call/platform engineers need a governed break-glass path to restore deployment capability during incidents.

### 13.11. Phase 10 — Post-Rollout Verification

After every rollout wave:

- Compare intended vs. observed scope: which namespaces/resources were evaluated?
- Any false positives/false negatives or subresource bypasses?
- What are warning volumes, denial rates, and timeouts?
- Are Controllers/GitOps/HPA hitting retries/failures due to admission?
- Do audit logs accidentally capture sensitive data?
- Should CEL complexity or scope be tuned further?
- Confirm live policy versions match source of truth.

Periodically re-test policies after Kubernetes/CRI/policy engine upgrades, as **validated resource API behaviors and schemas can evolve** even though VAP itself is stable.

### 13.12. Go/No-Go Matrix

| Criterion | Go When | No-Go When |
|---|---|---|
| API server | VAP v1 supported, plugin active | Client is new, server is older |
| Scope | Namespace labels/rules governed | Users can strip selectors themselves |
| CEL | Type-check and positive/negative tests pass | Missing fields throw evaluation errors |
| Actions | Warn/Audit tested first, Deny per plan | Unreviewed cluster-wide Deny |
| Failure policy | Rationale for Fail/Ignore and incident path | Ignore allows bypass or Fail locks deploys blindly |
| Controllers | HPA/GitOps/operators tested | Scale subresource unaccounted for |
| Parameters | Schema/owner/RBAC/restore defined | `paramRef` can be lost and lock admission |
| Audit/observability | Logs/warnings and owner exist | Unclear which policy blocked a request |
| Availability | SLO and rollback have on-call coverage | Policy forces infinite controller retries |
| Cleanup | Clear names/ownership | Plan relies on deleting all policies to fix one bug |

## 14. Designing Policies to Avoid Bypasses, Errors, and Blast Radius

### 14.1. Admission Rules Protect Only Matching API Requests

A common mistake is thinking a rule on Deployment templates protects every Pod. Kubernetes actually has multiple parent resources and Pod creation paths:

```text
Deployment → ReplicaSet → Pod
StatefulSet → Pod
DaemonSet → Pod
Job/CronJob → Job → Pod
Direct Pod
Custom operator → API-specific resources
```

To protect **container runtime images**, a policy matching only `apps/v1 deployments` will not stop Jobs or direct Pods from using other images. A policy matching Pod admission covers Pods created by many controllers, though you must account for Pod Security Admission, static/mirror Pods, and platform node/runtime exemptions.

### 14.2. Object Labels Easily Create Bypasses If Editable

Example Binding:

```yaml
matchResources:
  objectSelector:
    matchLabels:
      security-approved: "true"
```

If developers can omit `security-approved` from a Deployment, **the request skips the Binding** and is never evaluated. That is a design flaw if the policy intended "all Deployments must be approved".

**Safer:** use `namespaceSelector` on platform-managed namespace labels, or have the policy inspect label presence/values inside `validations` while matching all objects in scope. If users can edit namespace labels, protect those separately.

### 14.3. Distinguish Policy Scope from Compliance Conditions

Two different intents:

- "Only inspect Deployments belonging to team A" → Binding scope via trusted namespace.
- "Every Deployment of team A must carry an owner label" → Validation expression checking the owner label.

Do not replace the second with `objectSelector owner=team-a`: Deployments missing `owner` will **fail to match** and evade the main check.

### 14.4. `oldObject` and Bypasses on CREATE

CEL:

```cel
object.metadata.labels['owner'] == oldObject.metadata.labels['owner']
```

fails on CREATE because `oldObject` may be null. A policy meant to "forbid changing `owner`" needs:

```cel
oldObject == null ||
  (
    has(object.metadata.labels) &&
    has(oldObject.metadata.labels) &&
    'owner' in object.metadata.labels &&
    'owner' in oldObject.metadata.labels &&
    object.metadata.labels['owner'] == oldObject.metadata.labels['owner']
  )
```

Yet enforcing this invariant requires deciding whether **CREATE requires `owner`** and whether missing old labels should be fixed or rejected. You may need two separate validations: one for presence at all times, and one for immutability on UPDATE.

**Do not simply prepend `oldObject == null ||` and assume the owner policy is complete.**

### 14.5. `failurePolicy` Is Not an Admission "On/Off" Switch

An expression can **validly return false** or **throw an evaluation error**. Setting `Ignore` only handles evaluation errors, never turning `false` into `true`. If a policy throws frequent evaluator errors, fix the expression and test cases rather than switching to `Ignore` and leaving a silent gap.

### 14.6. The API Server Is a Shared Critical Component

Never place high-cost CEL logic cluster-wide under tens of thousands of requests per second; the API server must maintain low admission latency for all workloads. Use exact resource rules, simple expressions, and monitor version/controller metrics.

An overly complex VAP causing a performance regression can degrade **every deployment pipeline** even without rejecting requests. Rule cost belongs in capacity planning.

### 14.7. Do Not Use CEL as an External Policy Database

CEL in VAP accesses the **provided** object and context; do not try to use it to:

- Query the API server arbitrarily for all existing Deployments.
- Call internal billing/registry services for state checks.
- Read Secrets across namespaces without schema/context.
- Auto-attach labels or rewrite images.
- Send network requests or write files.

When out-of-object data is needed, evaluate API-supported `params` or an appropriate validating webhook/policy engine alongside availability/security trade-offs.

### 14.8. Auditing and Protecting Information

CEL messages/audit annotations can accidentally leak:

- Internal cluster/namespace/team names.
- Private image registry strings.
- Token/Secret data if policies format raw object fields into logs.
- User identities unnecessarily.

Keep messages to **violation description and remediation**, never dumping full requests. Protect audit logs with strict view permissions and retention.

### 14.9. "Fail-Closed" and "Operable" Must Be Designed Together

A policy denying any Deployment UPDATE lacking a mandatory label may satisfy compliance yet lock recovery when:

- Controllers need to swap a broken image to recover.
- HPA/operators touch objects created before label standardization.
- Emergency deployment pipelines have special cases.
- Parameter CRDs are accidentally deleted.

Designs need:

1. Simple, accurate, tested rules.
2. Scoped policy rollouts.
3. Audited/approved break-glass, never silent bypasses.
4. Backups/source control for Policies and Bindings.
5. Dashboards and clear incident owners.

**Do not weaken security by turning off all admission**, and do not lock out incident response through lack of operational planning.

## 15. Practical Scenarios When Applying VAP

### 15.1. Scenario A — New `kubectl`, Older API Server

A developer installs a new `kubectl` version and applies:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
```

The API server returns `no matches for kind`.

**Conclusion:** VAP v1 capability depends on the server, not the client. Check `kubectl version` on the active context and `api-resources`. If the server is old, use a compatible lab cluster or plan an upgrade; never copy random beta/alpha schemas.

### 15.2. Scenario B — Policy Created Without a Binding

A team applies a VAP, tests a 10-replica Deployment, and sees it accepted. They conclude the CEL expression is broken.

**Insufficient evidence.** VAP needs a matching Binding to take effect. Inspect `get validatingadmissionpolicybindings`, `policyName`, `validationActions`, and namespace selectors before rewriting expressions.

### 15.3. Scenario C — Binding `namespaceSelector` Uses Wrong Label

The namespace has:

```text
environment=production
```

The Binding matches:

```yaml
matchLabels:
  environment: prod
```

Requests in the production namespace do not match. **CEL did not return true**; the rule was never evaluated. Fix the scope using platform-owned metadata instead of opening the selector cluster-wide "to avoid typos".

### 15.4. Scenario D — `objectSelector` Lets Users Evade Policy

A Binding matches only Deployments with `metadata.labels.policy=enabled`. A developer creates a Deployment without that label, and the policy does not run.

**Cause:** `objectSelector` acts as opt-in for a mandatory requirement. Match a trusted Namespace scope instead, then **validate mandatory labels** inside CEL. RBAC/admission must restrict editing scope labels for compliance rules.

### 15.5. Scenario E — CEL Errors When Labels Are Missing

Expression:

```cel
object.metadata.labels['owner'] == 'platform'
```

Requests lacking labels cause CEL evaluation failure. With `Fail`/`Deny`, requests may fail with expression errors instead of the intended violation message.

**Fix:** check `has(object.metadata.labels)` and `'owner' in ...` before comparing values. Test absent/empty/valid/invalid labels with server dry-run.

### 15.6. Scenario F — `failurePolicy: Ignore` Still Denies

Policy has:

```yaml
failurePolicy: Ignore
validations:
  - expression: "object.spec.replicas <= 3"
```

A 6-replica Deployment request is Denied. The operator thought `Ignore` disabled the policy.

**Explanation:** CEL validly returned `false`, so validation failed and the `Deny` Binding still blocks it. `failurePolicy` governs **evaluation failures**, not allowing valid violations.

### 15.7. Scenario G — `Deny` and `Warn` in the Same Binding

A team sets:

```yaml
validationActions:
  - Deny
  - Warn
```

Under API rules forbidding this combination, the Binding is invalid. **You do not need both `Deny` and `Warn` for the same violation** since `Deny` already returns an error; pair `Deny` with `Audit` when allowed. Roll out with `Warn`/`Audit` first, then `Deny`/`Audit` when enforcing.

### 15.8. Scenario H — VAP Blocks Deployment, Yet HPA Still Scales

Policy rules:

```yaml
resources: ["deployments"]
operations: ["CREATE", "UPDATE"]
```

A developer is Denied when applying a 6-replica Deployment. Yet HPA scales `deployments/scale` to 6 successfully.

**This is a scope mismatch**: the policy does not match the subresource. If the scale path must be capped, design rules/validations for the `Scale` object and test HPA impact rather than tweaking the Deployment expression alone.

### 15.9. Scenario I — Blocking HPA Starves Service Capacity

A team extends `Deny` to `deployments/scale` with a hard cap of 3 replicas. Traffic surges, HPA tries scaling to 10, gets rejected, CPU saturates, and 5xx errors spike.

**A technically working policy can still violate operational requirements.** Review SLOs, resource budgets, and quotas; if scale caps are mandatory, add capacity alerts/planning instead of abruptly blocking autoscalers during incidents.

### 15.10. Scenario J — GitOps Retries Continuously

A GitOps controller applies a manifest missing a newly required VAP label. With `Deny` active, every reconcile request fails. The GitOps UI shows `OutOfSync` and retry loops.

**Investigation:** read the exact VAP message, source manifest, namespace scope, and resource version. Fix the source of truth and roll out; avoid manually patching live objects that GitOps will overwrite.

### 15.11. Scenario K — New Policy Blocks Recovery Updates

A Deployment has a bad image. The team tries updating the image to recover, yet a new VAP requires a label missing on the old Deployment, causing all UPDATEs to be Denied.

**Lesson:** New policies can block **modifying existing objects** without a migration plan. Use canaries, `Warn`/`Audit` inventory, and label backfills prior to enforcement; keep audited break-glass ready if needed.

### 15.12. Scenario L — `oldObject` Expression Fails to Guard CREATE

A policy tries forbidding changes to the `team` label:

```cel
object.metadata.labels['team'] == oldObject.metadata.labels['team']
```

On CREATE, `oldObject` can be null and throw a CEL error.

**Fix:** guard CREATE, check field existence, and separate presence requirements from immutability rules. Never flip to `failurePolicy: Ignore` to hide the error.

### 15.13. Scenario M — JSON Object Types Differ After API Version Conversion

A policy sets `apiVersions: ["v1"]` and `matchPolicy: Equivalent`. A client submits a request in another equivalent API version involving conversion or CRD schema evolution.

**Risk:** Expressions must match the post-conversion object and supported versions. Test the resource across all versions real clients send; `Equivalent` does not guarantee identical field presence or semantics across custom APIs.

### 15.14. Scenario N — VAP Checks Deployments Only, Direct Pods Still Run

A team writes a policy banning `:latest` images in Deployment templates, yet developers create direct Pods with `:latest`.

**Explanation:** Pod CREATE is a separate API resource. To protect Pod runtime, pair PSA/image admission with Pod rules; if checking parent templates, cover all workload controllers (`Job`, `CronJob`, `StatefulSet`, etc.). A Deployment-only VAP is not a cluster-wide image policy.

### 15.15. Scenario O — CI Reports Policy Violation, Yet Object Is Absent

Command:

```bash
kubectl apply --dry-run=server -f deploy-denied.yaml
```

returns API Deny, and `kubectl get deployment replicas-denied` returns `NotFound`.

**This is expected.** Dry-run persists nothing; `NotFound` alone does not separate Deny from Allow since neither creates an object. Save the dry-run response/exit code itself.

### 15.16. Scenario P — Binding Is `Warn`, Requests Still Succeed

Binding:

```yaml
validationActions: ["Warn"]
```

Non-compliant Deployments still create if other admission checks permit them.

**CEL was not skipped.** `Warn` is an observational action, not enforcement. Switching to `Deny` requires a rollout plan, owner, and monitoring.

### 15.17. Scenario Q — `Audit` Produces Nothing in Events

A team enables:

```yaml
validationActions: ["Audit"]
```

then runs `kubectl get events -n team-a` and finds nothing.

**Explanation:** `Audit` in VAP flows through Kubernetes **API audit records**, not Kubernetes Events. You need an audit pipeline/sink rather than looking in `Events`.

### 15.18. Scenario R — Parameterized Policy Loses Its Parameter

A Binding `paramRef` points to `ReplicaLimit team-a-limits`. An admin deletes the parameter before deleting the Binding, altering request behavior unexpectedly.

**Requirement:** track dependencies across CRD/param objects/Policy/Binding, explicit `parameterNotFoundAction`, `failurePolicy`, and rollback procedures. Never delete parameters under live policies without a maintenance plan.

### 15.19. Scenario S — Developer Raises `params.spec.maxReplicas` Themselves

VAP reads `params.spec.maxReplicas`, yet a developer's role lets them edit parameter objects. They raise 3 to 300 and apply.

**Governance gap:** policy parameters sit inside the **trust boundary**. Separate parameter edit permissions from app deploy permissions and audit limit changes. VAP alone cannot stop someone authorized to modify policy parameters from raising caps.

### 15.20. Scenario T — Complex Regex Causes Evaluation Errors

A policy uses nested loops/regexes to parse image references. A very large Deployment exceeds CEL cost budgets or fails type-checking/performance limits.

**Fix:** simplify expressions, narrow scope, test max-sized inputs, and watch CI/metrics. Never raise API server evaluation budgets recklessly; adjust rules or use a webhook when complex external logic is truly needed.

### 15.21. Scenario U — Broken Policy Shows No Type Warnings

A VAP object exists, `status.typeChecking` shows no warnings, yet violating requests are still allowed.

**Multiple possibilities:** Binding mismatch, missing Binding, `Warn`/`Audit` action, inactive plugin, or requests hitting a different subresource. Never treat "no warnings" as proof the expression executed against those requests.

### 15.22. Scenario V — Kubernetes Upgrade Changes Behavior

A cluster upgrades from a beta-era release to stable; old manifests using alpha/beta APIs fail or schemas/semantics shift. Policies relying on `latest` behavior may change post-upgrade.

**Action:** inventory Policies/Bindings, API versions, release notes, and served APIs; test on a pre-production upgrade cluster with positive/negative cases and a migration plan. Never assume beta schemas remain permanent aliases for v1.

### 15.23. Scenario W — Multiple Bindings Match Simultaneously

Both a `Warn` Binding and a `Deny` Binding for the same Policy match the production namespace. Requests can generate warnings/audits and Denials across evaluations.

**Cleaner design:** keep binding scopes disjoint, test in staging first, and update bindings/actions per release plan. When investigating, list **all Bindings referencing the Policy**, not just the first one you recall.

### 15.24. Scenario X — Policy Message Leaks Secrets

An expression/`messageExpression` builds messages from raw object payloads, leaking internal data or Secret info into CI logs.

**This is a security flaw in the policy itself.** Avoid embedding sensitive data in messages/audit annotations; use static messages, never echo raw Secret content, and protect audit logs via retention/RBAC.

### 15.25. Scenario Y — Namespace Label Edited to Escape Deny

A team uses `namespaceSelector environment=production`. A user permitted to update Namespace labels flips it to `environment=dev` and creates a violating Deployment.

**Conclusion:** scope selectors alone do not guarantee trust. Restrict namespace update permissions, enforce policies protecting labels, or use other governance controls. Do not patch over this with a user-editable `objectSelector`.

### 15.26. Scenario Z — VAP Does Not Scale Down Existing Violating Replicas

A 10-replica Deployment already exists. The team enables a max-3 policy and waits for Kubernetes to scale it down to 3 automatically.

**That will not happen from VAP alone.** Admission is not a reconciliation loop; the policy evaluates future matching requests. To lower existing `spec.replicas`, an authorized controller/operation must act, and that update will be evaluated by the new policy.

### 15.27. Scenario AA — Accurate Policy, Wrong Target Object

A policy uses:

```cel
object.spec.template.spec.containers.all(c, c.image != '')
```

yet `resourceRules` matches `pods` directly, where containers live at `object.spec.containers`.

**Kubernetes is not "ignoring CEL".** The expression uses Deployment schema on a Pod; align rules and expressions consistently, then verify type checking and dry-run.

### 15.28. Scenario AB — Editing a Policy Alters All Bindings

A single VAP is shared across teams A, B, and C. An operator lowers the cap from 3 to 1 to test team A, causing teams B and C to be Denied too.

**Lesson:** Policy and Binding have separate lifecycles; **editing a Policy alters logic for every referencing Binding**. Use versioned/canary Policies, inspect the reference graph, and maintain rollback.

### 15.29. Scenario AC — API Server Serves Types, Yet Plugin Is Inactive

VAP/Binding creation succeeds, yet negative dry-run with 5 replicas is still allowed. API discovery passed, but admission execution wasn't proven.

**Investigate:** API server plugin/feature configuration for that release, status warnings, Binding selectors, rules, and request paths. **Do not toggle admission plugins on a production control plane yourself**; engage the platform team.

### 15.30. Scenario AD — Granting `cluster-admin` Just to Test VAP

A developer lacks permission to create cluster-scoped VAPs. The team considers granting permanent `cluster-admin` for lab work.

**Unnecessary and violates least privilege.** Test on a private kind cluster or use a platform pipeline with restricted roles; a production VAP/Binding can block the entire cluster, requiring change review and audited permissions.

## 16. Exercises and Self-Assessment Questions

### 16.1. Exercise 1 — Pick the Right API Control Layer

Given four requirements:

1. Only ServiceAccount `team-a-deployer` can create Deployments in namespace `team-a`.
2. Deployments in `team-a` must have at most 3 replicas on CREATE/UPDATE.
3. Pods must not run privileged or mount `hostPath` per baseline security.
4. New Deployments should automatically receive label `managed-by=platform` if omitted.

Choose **RBAC**, **VAP**, **PSA**, or **mutating admission/defaulting** for each requirement. When must multiple layers be combined?

### 16.2. Exercise 2 — Complete a Minimal VAP

Write an `admissionregistration.k8s.io/v1`, `kind: ValidatingAdmissionPolicy` manifest with:

- `metadata.name: deployment-limit.example.com`.
- `failurePolicy: Fail`.
- `matchConstraints.resourceRules` matching `apps/v1 deployments CREATE/UPDATE`.
- `validations[].expression` capping `replicas <= 3`, guarding optional fields.
- A brief English message containing no sensitive data.

Why can you not claim enforcement after creating only the Policy without a Binding?

### 16.3. Exercise 3 — Complete the Binding

Write a Binding referencing Exercise 2's Policy using:

```yaml
matchResources:
  namespaceSelector:
    matchLabels:
      workshop.example.com/replica-limit: "enabled"
```

Explain `Deny`, `Warn`, and `Audit`, and why `Deny` + `Warn` should not be combined when forbidden by schema.

### 16.4. Exercise 4 — Evaluate CEL Replicas

Given:

```cel
!has(object.spec.replicas) || object.spec.replicas <= 3
```

Fill in:

| Deployment Object | Expected Result |
|---|---|
| `replicas=1` | ? |
| `replicas=3` | ? |
| `replicas=4` | ? |
| `replicas=0` | ? |
| `spec.replicas` absent in payload before defaulting | ? |

Why can Kubernetes defaulting affect `has(...)` during evaluation? Should a service needing endpoints enforce `replicas >= 1`?

### 16.5. Exercise 5 — Guard Optional Labels

Faulty expression:

```cel
object.metadata.labels['owner'] == 'platform'
```

Fix it so:

- Labels absent → valid boolean `false`.
- `owner` absent → `false`.
- `owner="platform"` → `true`.
- `owner="team-a"` → `false`.

Do not use `failurePolicy: Ignore` as a "workaround".

### 16.6. Exercise 6 — API Scope Matching

Policy matches:

```yaml
resourceRules:
  - apiGroups: ["apps"]
    apiVersions: ["v1"]
    operations: ["CREATE", "UPDATE"]
    resources: ["deployments"]
```

Determine whether each matches:

1. POST to create a Deployment.
2. PUT to update Deployment spec.
3. PATCH to update Deployment replicas via main resource.
4. PUT to `deployments/scale`.
5. PUT to `deployments/status`.
6. POST to create a Pod.
7. POST to create a CronJob.
8. DELETE a Deployment.

Explain why the answer must not depend on whether Pods reside inside the Deployment template.

### 16.7. Exercise 7 — `object` and `oldObject`

A rule caps replica increases at two per UPDATE:

```cel
object.spec.replicas <= oldObject.spec.replicas + 2
```

What breaks on CREATE? Rewrite it guarding null `oldObject` and optional `replicas`. Then explain why this condition **still does not control `/scale`** if resource rules omit the Scale subresource.

### 16.8. Exercise 8 — `request.userInfo` and Authorization

Suppose a policy uses:

```cel
request.userInfo.username.startsWith('system:serviceaccount:')
```

Explain:

- Where does `userInfo` come from?
- Can this rule replace RBAC?
- Why do account-name-based exemptions need security review?
- If a ServiceAccount holds overly broad permissions, does VAP returning `true` increase its permissions further?

### 16.9. Exercise 9 — `namespaceObject` Can Be Null

Expression:

```cel
namespaceObject.metadata.labels['environment'] == 'production'
```

Fix it to guard against null/missing maps/keys. When you only need to select production namespaces, why is `Binding.matchResources.namespaceSelector` simpler and easier to audit?

### 16.10. Exercise 10 — `matchConditions` and `validations`

Given:

```yaml
matchConditions:
  - name: only-create
    expression: "request.operation == 'CREATE'"
validations:
  - expression: "object.metadata.name.startsWith('team-')"
    message: "Name must start with team-"
```

Predict behavior for CREATE and UPDATE (both matched by `resourceRules`). Why does a `false` `matchCondition` differ from a `false` validation?

### 16.11. Exercise 11 — `failurePolicy` Matrix

Fill in:

| Evaluation Outcome | Fail + Deny | Ignore + Deny |
|---|---|---|
| CEL true | ? | ? |
| CEL false | ? | ? |
| CEL evaluation error | ? | ? |
| Request does not match | ? | ? |

Why does `failurePolicy: Ignore` **not** mean the policy has no effect?

### 16.12. Exercise 12 — Deny, Warn, Audit

A team wants to:

1. Collect warnings and audit info on violations during week 1.
2. Block violating Deployments in staging during week 2.
3. After canary, enable `Deny` on one production namespace.

Design Bindings/actions and scope per phase. Explain why **`Audit` does not automatically create Kubernetes Events**, and what pipeline is needed to measure violation rates.

### 16.13. Exercise 13 — Namespace Label Bypass

A Binding matches only:

```text
environment=production
```

Yet developers have permission to update Namespace labels. Propose at least three guardrails to prevent users from modifying labels to escape policy. What are the roles of RBAC, label-protecting admission, and GitOps ownership?

### 16.14. Exercise 14 — Object Selector Bypass

A Binding uses:

```yaml
objectSelector:
  matchLabels:
    policy-enabled: "true"
```

Yet the requirement is **every Deployment must have an `owner` label**. Why is this design wrong? Design the right scope and matching CEL validation.

### 16.15. Exercise 15 — MatchPolicy Exact and Equivalent

Explain `Exact` and `Equivalent`. How can conversion between `v1alpha1`/`v1` on a CRD affect policy? Why does `Equivalent` **not** treat Deployment and Pod as the same resource kind?

### 16.16. Exercise 16 — Parameterized ReplicaLimit

Suppose CRD `policy.example.com/v1 ReplicaLimit` has `spec.maxReplicas`.

Draft:

- `paramKind` in VAP.
- `params.spec.maxReplicas` in CEL.
- `paramRef.name/namespace` in Binding.
- `parameterNotFoundAction`.

Why should you **not run this lab if the CRD does not exist yet**, and why separate parameter editing rights from deploy rights?

### 16.17. Exercise 17 — Param Deleted During Peak Hours

A fail-closed policy referencing a param object sees the param deleted by mistake, causing Deployment creation Denials. Write a runbook:

1. Identify the Binding and `ParamKind`.
2. Restore the param object from GitOps/versioned backups if appropriate.
3. Avoid disabling all admission plugins.
4. Re-verify positive/negative dry-runs.
5. Audit who changed the param and tighten RBAC/approvals.

### 16.18. Exercise 18 — CEL List Macro

Evaluate:

```cel
object.spec.containers.all(c, !c.image.endsWith(':latest'))
```

List **four** paths it misses, such as `initContainers`, implicit tags, digest/reference parsing, and parent resources; propose a safer image policy strategy.

### 16.19. Exercise 19 — CEL Types

Why is this expression:

```cel
object.spec.replicas <= '3'
```

invalid? Why can you not compare CPU quantities `'500m'` and `'1'` as plain strings? Explain how to verify type checking before rolling out `Deny`.

### 16.20. Exercise 20 — Kind Practice

Following Section 11, document:

1. Server version/API discovery.
2. Namespace label and Policy/Binding names.
3. Two real YAML manifests for VAP/Binding.
4. Output of positive dry-run Deployment `replicas=2`.
5. Output of negative dry-run Deployment `replicas=5`.
6. Evidence that neither Deployment exists after dry-run.
7. Cleanup of Binding, then Policy, then namespace.

**Never report "ran successfully" if you only read the lesson without a cluster.** Distinguish `NotFound` after dry-run from API Deny in logs.

### 16.21. Exercise 21 — Debugging a Non-Matching Binding

The Policy is right, and the Binding targets:

```text
workshop.example.com/replica-limit=enabled
```

Yet the namespace has:

```text
workshop.example.com/replica-limit=enforced
```

You expected `replicas=5` to be Denied, but it was allowed. Write an ordered list of **read-only** commands inspecting YAML, namespace labels, resource rules, and policy status.

### 16.22. Exercise 22 — HPA Bypass

A Deployment is created with `replicas=3`; HPA scales it to 12 via `/scale`. The policy only matches `resources: ["deployments"]`.

- Will HPA's request definitely be evaluated?
- To govern `/scale`, what is the target object schema?
- If Denying HPA scale-up during peak traffic, what is the SLO risk?
- Which clients/subresources must be tested?

### 16.23. Exercise 23 — GitOps Locked Out by Policy

GitOps tries updating the image on an old Deployment lacking an `owner` label; a new VAP requires the label on **all UPDATEs** and Denies.

Propose a label migration process:

- `Warn`/`Audit` inventory.
- Backfill/patch per change plan prior to enforcement.
- Test image updates in canary.
- Audited break-glass for emergency rollouts.
- Without disabling all admission.

### 16.24. Exercise 24 — Choosing Webhook vs. VAP

Classify these use cases:

1. Deployments must have an `owner` label.
2. Verify image signatures against an external registry.
3. Auto-add labels.
4. Forbid privileged Pods.
5. Enforce total replicas across all Deployments in the same namespace.
6. Forbid `replicas > 3` on Deployment CREATE.

Identify the best-fit mechanism and **CEL's data/context limitations**.

### 16.25. Exercise 25 — Policies and Old Resources

A namespace already holds a Deployment with `replicas=9`. A team enables a VAP matching CREATE/UPDATE with max 3.

- Does Kubernetes automatically scale down the old Deployment?
- Will a status update definitely match?
- Can an image update be blocked by the policy?
- How do you migrate the workload to compliance without disruption?

### 16.26. Exercise 26 — Audit Data Security

A policy uses `messageExpression` printing all namespace labels and image references. Error bodies are saved in internally public CI logs.

Identify data exposure risks, minimal-logging principles, how to redact/constrain messages, and audit sink access controls.

### 16.27. Exercise 27 — Policy Overlap

One Policy has two Bindings:

```text
Binding A: environment=staging, Warn
Binding B: environment in (staging,production), Deny
```

What happens in the `staging` namespace? Why did "Warn only in staging" fail at scope design? Fix the selectors/scopes so they do not overlap.

### 16.28. Exercise 28 — Multiple CEL Validations

A policy requires:

```text
metadata.name <= 50 characters
spec.replicas <= 3
metadata.labels.owner must exist
```

Write three separate validations with clear messages. Does one validation returning `false` skip the remaining validations like `if/else`?

### 16.29. Exercise 29 — CEL Performance

An expression iterates over container lists with nested loops, adds complex regexes, and matches every CREATE/UPDATE across all namespaces. Propose ways to shrink blast radius and evaluation cost, plus a staging stress-test plan with large objects.

### 16.30. Exercise 30 — Pre-Production Go/No-Go

You receive a change request:

```text
API server v1.30+
VAP Policy and Binding created in staging
Production Binding scope: all namespaces
Action: Deny
failurePolicy: Fail
Expression: checks field without null guard
HPA /scale path: untested
Rollback: none documented
Audit dashboard: unconfigured
```

Go or No-Go? List at least **five blockers**, required owners, and steps to make the change acceptable.

## 17. Common Misconceptions

**Wrong:** "ValidatingAdmissionPolicy is a webhook server users must self-host."  
**Right:** VAP is a Kubernetes-native CEL admission mechanism; no separate validating webhook endpoint is needed for supported expressions.

**Wrong:** "Once a Policy object exists, all requests are enforced."  
**Right:** You need a matching Binding, matching resources/conditions, active actions, and an active plugin.

**Wrong:** "A Binding lives inside the workload's namespace."  
**Right:** Both Policy and Binding are **cluster-scoped**; target scope is restricted via selectors/rules.

**Wrong:** "If a Policy matches only labeled namespaces, users cannot bypass it."  
**Right:** If they can edit Namespace labels, scope can be altered; protect metadata-management permissions.

**Wrong:** "`objectSelector` ensures every Deployment has an `owner` label."  
**Right:** If `objectSelector` filters on the `owner` label itself, objects missing the label do not match; separate scope from validation.

**Wrong:** "CEL VAP can automatically add labels or raise replica caps."  
**Right:** VAP validates, never mutates; use other mutation/reconciliation mechanisms.

**Wrong:** "CEL can call URLs or query the Kubernetes API arbitrarily."  
**Right:** Only provided admission context/parameters/authorizer helpers are available; no arbitrary external I/O inside expressions.

**Wrong:** "CRD expressions like `self.spec.foo` can be copied directly into VAP."  
**Right:** VAP uses `object`, `oldObject`, `request`, `params`, etc., in admission context.

**Wrong:** "`¬has(field)` is valid CEL syntax."  
**Right:** CEL uses `!has(field)`; guard fields/keys before access to avoid evaluation errors.

**Wrong:** "A false expression is an evaluator error."  
**Right:** `false` is a valid validation failure; an evaluation error is a separate case.

**Wrong:** "`failurePolicy: Ignore` disables all violations."  
**Right:** It relates to evaluation errors; `false` validations can still be Denied.

**Wrong:** "`failurePolicy: Fail` is always best without testing."  
**Right:** Fail-closed can block many API requests if an expression errors; test, prepare rollback, and add observability.

**Wrong:** "`Warn` and `Deny` must be enabled simultaneously."  
**Right:** Follow `validationActions` combination rules; in v1 API, do not configure `Deny`+`Warn` on the same Binding.

**Wrong:** "`Audit` creates Kubernetes Events viewable with `kubectl get events`."  
**Right:** Audit works via API server audit record annotations/pipelines when configured.

**Wrong:** "One passing `kubectl apply --dry-run=server` proves the policy protects the whole cluster."  
**Right:** Passing dry-run only proves that request was accepted; test negative cases matching exact scope and verify the plugin.

**Wrong:** "`NotFound` after dry-run proves the violating request was Denied."  
**Right:** Neither allowed nor denied dry-runs persist anything; inspect the HTTP response/exit code/message.

**Wrong:** "`kubectl` client v1.30 is enough to use the stable VAP API."  
**Right:** Verify the Kubernetes **server** and served resource APIs/plugins.

**Wrong:** "Kubernetes v1.26 alpha YAML works on every v1.30+ cluster."  
**Right:** APIs/gates/semantics evolved across releases; use v1 schemas and explicit migrations.

**Wrong:** "`matchPolicy: Equivalent` means a Deployment policy matches Pods/Jobs."  
**Right:** `Equivalent` applies to API versions of the same resource where supported, not across different resource kinds.

**Wrong:** "A `resources: [deployments]` rule also matches `deployments/scale`."  
**Right:** Subresources must be considered/declared explicitly; HPA may use the scale path.

**Wrong:** "If a Policy blocks Deployment CREATE, all running images are safe."  
**Right:** Direct Pods/Jobs/StatefulSets and other admission paths are not covered by a Deployment-only rule.

**Wrong:** "A new VAP automatically scales down or fixes old violating objects."  
**Right:** Admission does not reconcile previously stored data.

**Wrong:** "All CEL type errors appear immediately on `kubectl apply` of the Policy."  
**Right:** Check API responses/status warnings and real positive/negative requests; object existence alone does not prove valid logic.

**Wrong:** "Anyone can edit policy parameters and it still acts as a guardrail."  
**Right:** Permission to edit `ParamKind` resources sits inside the trust boundary; separate it from deploy rights.

**Wrong:** "On a Deny error, delete all ValidatingAdmissionPolicies."  
**Right:** Identify the blocking Binding/Policy and perform the smallest scoped rollback per change plan without stripping cluster admission.

**Wrong:** "Denying more requests proves better security."  
**Right:** False positives can lock out HPA/rollouts/incident recovery; measure **accuracy and availability**.

**Wrong:** "A simple CEL policy replaces PSA, RBAC, NetworkPolicy, ResourceQuota, and image signature verification."  
**Right:** Each tool serves its own layer and threat model; VAP handles validation within admission context only.

## 18. Desired-State Policy Acceptance Checklist

### 18.1. Key Verification Table

| Criterion | Question to Answer | Evidence |
|---|---|---|
| API server version | Does it support `admissionregistration.k8s.io/v1`? | `kubectl version` and discovery |
| Admission plugin | Are violating test requests evaluated by VAP? | Negative server dry-run |
| Ownership | Who manages Policy/Binding and rollback? | Repo/GitOps/change record |
| Resource rules | Exact group/version/operations/subresources? | Policy spec, request matrix |
| Policy scope | Exact namespaces/resources? | Binding `matchResources` + labels |
| Selector trust | Can users edit labels to bypass? | RBAC/admission review |
| CEL type | Valid boolean, guards null/missing fields? | Type status, tests |
| CEL cost | Simple enough/tested against large objects? | Load/cost review |
| Old object | Do CREATE/UPDATE handle `oldObject` properly? | Dry-run CREATE + staging UPDATE |
| Failure policy | Rationale for `Fail`/`Ignore` and error tests? | Change plan + matrix |
| Actions | `Warn`/`Audit` tested first, `Deny` phased? | Binding spec and audit |
| Parameters | `paramRef` and param edit rights governed? | CRD/param RBAC/version |
| HPA/Scale | Subresources analyzed? | Controller request paths/canary |
| Controllers | GitOps/operator paths not unintentionally blocked? | Staging reconciliation |
| Message | No Secret/sensitive data leaked? | Message/log review |
| Audit | Log sink, retention, and dashboard ready? | Audit pipeline test |
| Rollout | Canary and rollback ready? | Approvals, runbook |
| SLO | Admission latency/denials and app availability met? | Telemetry |
| Cleanup | Delete Binding before Policy when retiring? | Object inventory |

### 18.2. Go/No-Go Questions

**Go** when:

1. API v1 and plugin are verified with a negative test.
2. Policy expressions are type-safe and scope matches target requests.
3. Bindings lack self-bypassable selectors.
4. `Warn`/`Audit` showed acceptable false-positive rates.
5. HPA, GitOps, and related controllers passed canary.
6. Monitoring and auditing clearly distinguish RBAC/admission/CEL errors.
7. On-call staff hold procedural rollback rights without disabling all admission.
8. Policy/Binding are managed via source control/IaC.

**No-go** when:

- Only `kubectl` client version is known, server version unknown.
- VAP object exists, yet negative test is not Denied for the right reason.
- Binding applies to all namespaces with no scoping plan.
- Expressions access nullable fields without guards.
- Users can alter selectors/params themselves to escape security requirements.
- Policy hits `/scale` without testing HPA impact under load.
- `Fail`/`Deny` could lock out emergency deploys with no rollback plan.
- No logs/audit exist to tell which policy blocked a request.

### 18.3. Internal Deployment Report Template

Sample report structure:

```text
Policy name:
Policy API version:
Binding names:
Owner / reviewer:
Kubernetes server version:
Admission plugin verification:
Resource rules / operations / subresources:
Scope: namespace selectors / object selectors:
CEL expressions / parameters / failurePolicy:
Validation actions:
Positive dry-run results:
Negative dry-run results:
Controller/HPA/GitOps test matrix:
Observed warnings/denies/audit records:
Impact to SLO / admission latency:
Rollback steps and owner:
Outstanding risks and exemptions:
```

Never copy raw Secret data or private object payloads into reports. For cluster-scoped policies, always record the **actual tested scope** rather than extrapolating from the policy title.

### 18.4. Quick Reference Table

| If You Want To… | Start With… | Avoid Confusing… |
|---|---|---|
| Block Deployments missing a label | VAP CEL validations | Do not use `objectSelector` on the required label itself |
| Select team namespaces | Binding `matchResources.namespaceSelector` | Protect permissions to edit namespace labels |
| Check CREATE only | `resourceRules` and/or `matchConditions` | A false `matchCondition` skips the policy |
| Compare on UPDATE | `oldObject` + null guard | `oldObject` is absent on CREATE |
| Cap `/scale` | Subresource rule + `Scale` object schema | Main Deployment resource does not cover `/scale` |
| Run warn-only | Binding `validationActions: [Warn]` | Do not call this enforcement |
| Record audit | `Audit` action + audit pipeline | Not a Kubernetes Event |
| Fix CEL error on missing fields | `has`/null guards + tests | Never switch to `Ignore` to hide errors |
| Vary limits per team | `paramKind`/`paramRef` with schema/owner | Params are protected resources |
| Test without creating workloads | Positive and negative server-side dry-run | `NotFound` does not prove Deny |
| Remove policy safely | Identify and delete Binding first | Never delete all VAPs |
| Production rollout | `Warn`/`Audit` → canary `Deny` → gradual | Never enforce cluster-wide immediately |

## 19. Summary

**ValidatingAdmissionPolicy** provides a declarative way to validate Kubernetes API objects using **CEL**, eliminating the need for a separate validating webhook server for conditions expressible in the supported context. A Policy contains `matchConstraints`, `validations`, `matchConditions`, `variables`, and optional parameter settings; **`ValidatingAdmissionPolicyBinding`** selects the policy, `matchResources` scope, and `Deny`, `Warn`, or `Audit` actions. Both are **cluster-scoped objects** and must be governed with RBAC, change review, and rollbacks.

**Version prerequisites are mandatory before hands-on practice:** VAP progressed through **alpha in Kubernetes v1.26**, **beta in v1.28**, and **stable in v1.30**. `admissionregistration.k8s.io/v1` manifests require a supporting API server, active plugin, and appropriate permissions. `kubectl api-resources` confirms resource types exist; a **positive/negative server-side dry-run** pair against a Policy+Binding created in a lab cluster proves specific requests evaluate as expected.

**CEL returns booleans in validations**, and expressions returning `false` must be distinguished from evaluation errors. `failurePolicy: Fail/Ignore` governs evaluator errors, whereas `validationActions` dictates actions on policy violations. Variables `object`, `oldObject`, `request`, `namespaceObject`, and `params` vary in availability and type; guard missing fields, verify CREATE/UPDATE, manage cost, and verify type checking. Matching takes the **intersection of Policy rules and Binding selectors**, plus subresources like `deployments/scale` when policies involve HPA. A Deployment policy does not automatically cover Pods, Jobs, or all scale paths.

The kind lab demonstrated creating a policy **capping Deployments at <= 3 replicas only in a uniquely labeled namespace**, then testing both a valid Deployment and a Denied Deployment **using server-side dry-run**, without persisting violating workloads. Proper cleanup verifies ownership and **deletes the Binding before the Policy**, then removes the namespace/kind cluster if truly disposable.

In production, **pick the right mechanism for each control layer**, roll out `Warn`/`Audit` in a narrow scope first, test controllers and edge cases, then promote to `Deny` with owners, auditing, and rollback. Admission is a checkpoint for **matched API requests**, not a replacement for RBAC, PSA, ResourceQuota, image supply-chain security, or reconciliation.

**Conclusion:** VAP succeeds when a CEL policy is **type-safe, API-version accurate, properly Binding-scoped, and verified with real requests**. That establishes tight admission controls while safeguarding Kubernetes deployments, autoscaling, incident recovery, and safe operations.
