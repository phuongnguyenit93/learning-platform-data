# Deny by default

## 1. What does deny by default mean?

**Deny by default** is the principle that a system denies an access request unless it determines a valid allow permission applies to that exact subject, action, resource, and context.

In authorization, a logged-in user establishes only part of the context. It does not automatically grant permission to read every record, call every API, or perform every action the UI could send to the server.

The core requirement can be expressed as:

```text
Execute only when a valid Permit decision exists for that exact request.
No matching rule, unclear decision, or missing mandatory condition
    → do not execute the protected action.
```

For example, a multi-organization learning portal has an API to read invoices. A user belonging to organization A sends an invoice ID belonging to organization B. The system must check permissions on that exact invoice and organization. It must not allow reading merely because the user is logged in or because no rule explicitly states “forbid reading B's invoices.”

This principle is especially valuable when adding new endpoints, resource types, roles, or processing flows. A new component with no declared permissions must start inaccessible rather than opening automatically to every user with a session.

To turn the principle into verifiable security requirements, define where decisions are made, where they are enforced, how missing data and dependency errors are handled, public exceptions, stored decision lifespans, and test cases proving no bypass paths exist.

## 2. Distinguishing related concepts

| Concept | Main content | Relationship to deny by default |
|---|---|---|
| Authentication | Verifying the subject's identity or evidence | Input to authorization; successful login is not yet access permission |
| Deny by default | Deny if no matching allow permission exists | Determines outcome when no grant basis is found |
| Least privilege | Grant only permissions needed for the duty | Limits content of granted permissions; a deny-by-default system can still grant overly broad permissions |
| Explicit deny | A rule explicitly stating forbidden cases | Requires a rule-combination contract; does not replace default deny |
| Fail closed | When a mandatory control cannot execute, do not open access | Defines behavior on errors or uncertainty |
| Public resource | Permitted for access under a policy for public subjects | An explicitly scoped permission, not removing all controls |

Deny by default cannot be verified merely by seeing a blocklist. If everything not on that list is permitted, the system is using allow-by-default.

Conversely, having an allowlist is also insufficient. If the list contains overly broad permissions like all actions on all resources, deny by default does little to limit actual impact. It must be combined with appropriate permission scoping.

Precedence rules among multiple permission sources must be specified. Not every library or ACL model combines `Permit` and `Deny` the same way. If a project chooses “explicit deny takes precedence,” document and test that choice rather than inferring it from the principle's name.

## 3. Starting from risks and boundaries to protect

| Risk | Illustrative scenario | Protection condition to specify |
|---|---|---|
| Horizontal access between users | Changing document ID in URL to read someone else's document | Permission evaluated on exact object and relationship to subject |
| Crossing tenant boundaries | Sending another `tenant_id` in body or header | Resource tenant and membership verified from trusted sources |
| Privilege escalation | Regular user calls an admin API hidden in the UI | Server checks action and permissions; does not rely on visible buttons |
| New endpoint left open | New route lacks policy declaration yet accepts valid sessions | Routes lacking allow permissions must not execute |
| Policy fails to load | Authorization service fails and app lets traffic through to avoid outage | Failure of mandatory control never turns into an allow permission |
| Data leak via queries | List API omits tenant filter or count API omits permission filter | Same permission boundary applies to data rows, counts, and aggregated results |
| Old permissions valid too long | Cache still permits after role revocation | Validity limits, invalidation mechanism, and revocation measurement criteria |
| Service acting on behalf of users | Worker has system permissions and performs any operation the user requests | Separate service identity from initiator's delegation scope |

Specifications must tie each risk to a specific action and asset. Saying “all APIs must be secure” tells developers neither what to check nor gives testers clear acceptance criteria.

## 4. Modeling an authorization decision

### 4.1. Subject, action, resource, and context

An authorization request can be described as:

```text
subject: which subject is requesting?
action: which business action will be performed?
resource: which specific resource is affected?
context: what are the tenant, timestamp, state, and relevant conditions?
```

Example:

```json
{
  "subject_id": "subject-demo-17",
  "action": "INVOICE_READ",
  "resource_id": "invoice-demo-203",
  "resource_tenant_id": "tenant-demo-a",
  "resource_version": 8,
  "membership_status": "ACTIVE"
}
```

This illustrates inputs already established by the server. A JSON body with these fields sent directly by the browser does not prove the caller holds the corresponding role or membership.

The server needs to get identity from a verified authentication context, permission relationships from authoritative sources, and resource attributes from managed data. Caller-supplied IDs or tenants can serve as lookup parameters; they are never self-sufficient grounds for granting permissions.

### 4.2. Defining actions at the business level

Permissions should not be inferred solely from HTTP methods or screen names. `GET` can read highly sensitive data; a `POST` endpoint can perform multiple kinds of mutations with different risks.

Maintain an explicit action catalog, such as `INVOICE_READ`, `INVOICE_APPROVE`, `INVOICE_EXPORT`, and `BILLING_ROLE_GRANT`. Permission to read one invoice does not automatically permit exporting all invoices or granting read permissions to others.

Unrecognized actions, resources unidentifiable under contract, or missing mandatory attributes must result in denial. Do not treat empty action names, null tenants, or unknown roles as wildcards for all permissions.

### 4.3. Internally, there are more than two outcomes

A policy engine can return different internal statuses:

| Internal outcome | Meaning | Behavior at resource enforcement point |
|---|---|---|
| `Permit` | Matching allow permission and conditions satisfied | Execute only after verifying validity, scope, and mandatory obligations |
| `Deny` | Policy determines request must be rejected | Do not execute |
| `NotApplicable` | No rule applies to the request | Do not execute |
| `Indeterminate` | Cannot evaluate due to error or missing mandatory data | Do not execute |

These status names are an illustrative model. The core point is never mapping “no result” or “no deny rule hit” to `Permit`.

If an attribute is genuinely irrelevant to the chosen allow branch, it does not necessarily have to be present. However, the system must not skip a mandatory condition just because the attribute to evaluate it is missing.

## 5. Separating decision point and enforcement point

### 5.1. Architectural responsibilities

The place computing policy can be called the **decision point**, and the place blocking or allowing execution the **enforcement point**. Both responsibilities may reside in the same application or across separate services.

```mermaid
flowchart LR
    C[Caller] --> E[Enforcement point at API or service]
    E --> X[Build context from trusted sources]
    X --> P[Policy decision point]
    P --> Q{Valid Permit for exact request?}
    Q -- No --> D[Deny, produce no business side effect]
    Q -- Yes --> O{Mandatory obligations enforceable?}
    O -- No --> D
    O -- Yes --> B[Execute on exact resource]
    B --> A[Record result and audit event]
```

The UI can hide buttons or explain permissions, but is not the sole enforcement point. Callers can send direct requests, use older apps, or go through another route.

An API gateway alone is also insufficient if backend services have other access paths or if the gateway only knows route names without knowing owner, tenant, and resource state. Every execution path must go through controls matching the data it uses.

### 5.2. Server-side processing pattern

```text
handle_protected_request(request):
    action = resolve_registered_action(request)
    if action is unknown:
        reject_without_business_effect()

    context = build_context_from_trusted_sources(request, action)
    if required_context_is_missing_or_invalid(context):
        reject_without_business_effect()

    decision = evaluate_policy(context)
    if evaluation_failed() or decision.result != Permit:
        reject_without_business_effect()

    if decision_is_expired_or_not_bound_to(context):
        reject_without_business_effect()

    if mandatory_obligations_cannot_be_enforced(decision):
        reject_without_business_effect()

    execute_with_required_consistency(context, decision)
```

This pseudocode describes a contract, not a ready-made implementation library. Any exception along the mandatory checking path must also route to the non-execution branch; there must be no error handler returning success or continuing business logic.

Mandatory obligations are conditions accompanying `Permit`, such as returning only specific fields, limiting record sets, or writing audit evidence before performing a sensitive change. If obligations cannot be carried out, that `Permit` is insufficient to allow the action.

## 6. Writing sufficiently specific allow permissions

### 6.1. Permissions include actions and scope

In the illustrative learning portal, several permissions can be specified as follows:

| Subject or role | Permitted action | Scope and mandatory conditions |
|---|---|---|
| Learner | `INVOICE_READ` | Learner's own invoices in a tenant where the account still holds a valid relationship |
| Accounting staff | `INVOICE_READ` | Invoices belonging to assigned tenant within approved business scope |
| Approver | `INVOICE_APPROVE` | Invoices in assigned tenant, permissible state, and meeting approval conditions |
| Report export service | `INVOICE_EXPORT` | Exact authorized task, dataset, and tenant; do not infer permissions solely from service identity |
| Authorization admin | `BILLING_ROLE_GRANT` | Grant only roles within assigned admin scope and via permission-change workflow |

This table states only allowed cases. Unspecified combinations are not permitted automatically. The authorization admin role also does not by default include permission to read all invoices unless policy explicitly grants it.

Permission to grant roles is a distinct sensitive permission. If someone cannot read data yet can arbitrarily grant themselves a data-reading role, evaluate that privilege-escalation path rather than checking only current read permissions.

### 6.2. Combination rules must yield a deterministic result

The illustrative project may choose the contract:

1. If evaluating mandatory conditions fails, deny.
2. If an explicit deny applies, deny.
3. If at least one matching allow permission exists and all mandatory constraints are satisfied, allow.
4. All remaining cases are denied.

This contract must apply consistently across direct permissions, roles, groups, and delegated permissions per design. Never let declaration order or list iteration order accidentally decide conflict cases.

RBAC, ABAC, or relationship-based models can all enforce deny by default. What matters is that the final evaluation has a properly scoped basis to allow, rather than relying on remembering to write every possible forbid case.

## 7. Covering data, operations, and all access paths

### 7.1. Check by object, not just by endpoint

Permitting calls to `GET /invoices/{id}` does not mean reading every invoice whose ID the caller knows. After identifying the action, the system must also evaluate the exact object and permission relationship on it.

Unpredictable IDs reduce resource discoverability, but do not replace authorization. An ID leaked in emails, logs, or links must not automatically grant read access if the design does not intentionally use the link as a delegated capability.

If share links or capability URLs are used, treat them as explicit permission grants: resource scope, actions, expiration, integrity, and revocability must be specified. Link permissions must not accidentally extend to neighboring resources.

### 7.2. Lists, search, and aggregated data

A list API can violate authorization even when the single-record read API is checked properly. Permission constraints must apply to the dataset before returning results and before calculations that could leak information.

Consider:

- Returned data rows, sensitive fields, and attached documents.
- Total result counts, page counts, suggested filters, and autocomplete hints.
- Search results, statistics, reports, and exports.
- Result caches, search indexes, and analytics replicas.

For example, filtering invoices by tenant only after calculating the system-wide total can still expose the existence or scale of other tenants' data. Filtering after pagination can also distort result semantics and create inference channels.

Technical choices can include scoped queries, data-store controls, or multi-layer combinations. Acceptance requirements must still clearly describe which data may appear, rather than merely naming a technology.

### 7.3. Bulk operations and attribute-level permissions

For a request modifying multiple resources, specify per-object checks and handling when one object is unauthorized. Either all-or-nothing or partial results under a specified contract can be chosen.

If choosing all-or-nothing, detecting a denied object must happen before causing irreversible side effects on other objects, or an appropriate transactional design must exist. Never check permissions only on the first object.

For attribute updates, profile edit permission does not allow editing `role`, `tenant_id`, owner, or approval state. Fields affecting permissions require dedicated actions and conditions. Newly added fields not declared as updatable must not be accepted automatically via full-body binding onto business objects.

### 7.4. Non-HTTP access paths

The same principles must apply to internal calls, WebSockets, message handling, admin tools, and scheduled tasks. One service calling another does not automatically make the request trusted for all actions.

Service identity must be authenticated and it must be specified whether it acts with independent authority or under user delegation. When acting for a user, the worker's technical permissions must not mask the initiator's business restrictions.

Queue messages must carry protected references sufficient to check subject, tenant, purpose, resource, and expiration. Never send just a user ID and let the worker infer all permissions from unverified inputs.

## 8. Controlling state changes, caches, and execution timing

### 8.1. Permissions can change between check and use

A request permitted at the start may no longer be valid when data is written: the user had permissions revoked, the invoice changed tenant, or its state no longer permits approval.

This is the risk between time of check and time of use. Requirements must state which conditions must hold at execution time and the corresponding consistency mechanism.

For example, invoice approval may require matching version and state within the same update transaction. If the resource changed, the system must deny or re-evaluate per policy; do not use a decision for an old version to automatically authorize a new version.

Do not assume an earlier authorization service call guarantees atomicity across all permission and data changes. If stronger guarantees are required, the architecture must use appropriate coordination, version checks, or locking, and clearly state guarantee boundaries.

### 8.2. Permission caching is also a permission-granting decision

A cached allow entry needs scope and expiration. Cache keys may need to include subject, tenant, action, resource, policy version, and attributes affecting the decision.

If a cache uses only `subject_id`, document read permissions might be mistakenly reused to delete documents or access another tenant. If the cache omits resource version, permission might still apply after resource ownership changed.

Specify at least:

- Which actions are allowed to use caching.
- Validity duration and invalidation events.
- Maximum observable permission revocation window.
- Handling when freshness or version cannot be verified.
- Behavior when the policy service fails while the cache still holds an old entry.

A cached result within policy-permitted duration and scope may continue to be used within committed limits. Conversely, taking an expired or unverified-freshness entry to pass traffic during a failure opens permissions outside the contract.

If business logic demands near-immediate revocation at execution time, a multi-minute `Permit` cache does not meet that requirement merely because configuration says “deny by default.” Revocability must be designed and measured against real requirements.

### 8.3. Background tasks and long-running actions

For an invoice export job, determine how permissions are checked when receiving the request, when the worker reads data, and when the user downloads the output file. These three moments may be hours apart.

Policy may require re-checking before reading data and before downloading the file. If time-limited delegation is used for the task, state the retained scope and the impact if the initiator's permissions are revoked.

Do not interpret a task already sitting in a queue as a permanent permission. Output files, download links, and temporary backups also need their own access controls.

## 9. Public exceptions and emergency operational access

### 9.1. Public access is an intentional policy

A course introduction page may be accessible without logging in. A public subject can be modeled and granted `COURSE_PUBLIC_READ` specifically for published courses.

That does not mean every path under the same directory is public, every HTTP method is allowed, or drafts can be read. When adding new features, the system must require a corresponding permission declaration.

Exceptions should have a name, owner, resource scope, action, and rationale. For example, a service health check endpoint may be opened under operational policy, but must not automatically return internal configs, tenant lists, or sensitive data.

If a protocol requires a special auxiliary request type, declare the exact scope needed. Never use that auxiliary request as an excuse to drop controls on real business actions.

### 9.2. Admin accounts are not unbounded exceptions

Support and emergency operations require clear permissions, activation conditions, duration, logging, and accountable owners. If temporary privilege elevation is permitted, there must be a way to revoke it and verify expiration.

Do not create a branch saying “if internal staff then allow all” without modeling it as a permission. Such a branch both hinders verification and can open cross-tenant access beyond support needs.

Emergency paths also need appropriate authentication evidence and authorization. A policy service outage is not by itself grounds for every user to proceed with administrative permissions.

## 10. Sample measurable and verifiable requirements set

Illustrative context: a multi-tenant learning portal managing invoices. Learners read their own invoices; accountants and approvers hold tenant-scoped permissions; export workers act within delegated scope.

The conditions below form the contract of the hypothetical system. Real projects must select scopes, durations, and consistency mechanisms suited to their risks.

| ID | Security requirement | Acceptance evidence |
|---|---|---|
| DD-01 | Every protected action executes only with a valid `Permit` for the exact subject, action, resource, and tenant | Requests lacking permission or reusing a decision from another context produce no business side effects |
| DD-02 | New routes or actions without declared permissions must be denied; successful login is not a fallback permission | Adding an undeclared test route shows neither regular users nor admins gain automatic access |
| DD-03 | `Deny`, no applicable rule, evaluation error, and missing mandatory attributes all forbid execution | Testing each internal outcome separately reads no data and writes no business changes |
| DD-04 | Identity, membership, and resource attributes used to grant permissions must come from verified sources | Self-sending roles, owner, or tenant in the body does not elevate permissions |
| DD-05 | Sample contract enforces explicit deny precedence; outcome does not depend on rule evaluation order | Reversing rule order for identical inputs yields the same decision |
| DD-06 | Every execution path including direct APIs, internal calls, and workers must enforce corresponding controls | Bypassing UI or gateway does not bypass authorization at the service |
| DD-07 | Lists, searches, counts, and exports must restrict to the same permission scope; no ungranted fields returned | Dual-tenant test data returns only permitted information, including totals and export files |
| DD-08 | For bulk operations under all-or-nothing contract, one denied object causes the entire request to make no changes | Submitting a set with permitted and non-permitted objects modifies neither |
| DD-09 | Approval actions must check state and resource version per the designed consistency mechanism at write time | Concurrent state or version changes prevent stale decisions from applying to new versions |
| DD-10 | Sample system does not cache `Permit` for writes; read allow caching lasts at most 30 seconds and is not used past that limit when policy service fails | Controlled timing proves expired entries are rejected; revoked read permissions stop working within 30s of confirmed permission change |
| DD-11 | Public exceptions must list actions and resource conditions; new routes or methods must not auto-inherit exceptions | Published courses are publicly readable; drafts and updates still fail without permission |
| DD-12 | Workers must check delegation before reading data; file downloads must check current permissions; both must fetch fresh decisions from authoritative sources without using cached `Permit` | Revoking permissions before worker read or before download causes the respective step to be denied |
| DD-13 | Mandatory obligations accompanying decisions must be fully enforced; inability to enforce mandatory obligations prevents executing the action | Simulating field-filter or mandatory-evidence storage failures returns no out-of-scope data |
| DD-14 | Permission and policy changes must record actor, scope, version, reason, and audit event | A permission change can be traced to affected decisions |

The 30-second limit in DD-10 is an illustrative choice, not a safe default for every system. To guarantee revocation within that window, fresh evaluations must see the authoritative permission source after changes are committed; cache age and source propagation delay must both fit within the assurance design.

Not caching `Permit` for writes also does not by itself eliminate the risk of permission changes between two steps. DD-09 and execution-time requirements still need corresponding consistency mechanisms.

## 11. Responses, logging, and recovery on denial

### 11.1. Produce no business side effects on denial

Denials must happen before returning protected data or creating unauthorized business side effects. Do not return partial data and check later, nor write changes first and merely change the response code to an error.

Writing audit events, incrementing anti-abuse counters, or emitting monitoring signals per policy may still occur when requests are denied. Distinguish these protective activities from the business action the caller was not permitted to perform.

Public responses must follow an explicit contract. An application may return an unauthenticated response when identity is needed, an insufficient-permission response when subject is known, or a response hiding resource existence when the threat model demands it.

Do not let differences between “not found” and “unauthorized” accidentally let callers enumerate resources. Detailed reason codes can stay in internal logs rather than returning full policies, roles, and attributes to callers.

### 11.2. Log enough to explain decisions

An event may have a structure like:

```json
{
  "event_type": "AUTHORIZATION_DENIED",
  "correlation_id": "request-demo-401",
  "subject_id": "subject-demo-17",
  "action": "INVOICE_READ",
  "resource_ref": "invoice-ref-demo-203",
  "tenant_ref": "tenant-demo-b",
  "policy_version": "billing-policy-v4",
  "decision_reason": "NO_APPLICABLE_PERMIT",
  "enforcement_point": "invoice-api",
  "occurred_at": "2026-01-15T10:00:00Z"
}
```

This is illustrative data, not an actionable message. Events should allow correlating request, policy version, enforcement component, and outcome without including cookies, bearer tokens, or unnecessary invoice contents.

Logs may contain sensitive identifiers or info about resources the caller may not view. Therefore, appropriate read permissions, retention periods, and integrity protection are needed. Caller-supplied data must be bounded and logged safely.

Distinguish denials due to lacking permission, policy failure, missing attributes, or expired decisions. Having only a single `"forbidden"` string for all internal events makes it hard for operators to spot a dependency outage blocking many legitimate users.

### 11.3. Recover by fixing permission grounds

When legitimate users are denied, inspect membership, roles, resource attributes, policy version, and decision expiration. Fixes must go through controlled permission-change workflows.

Never handle incidents by temporarily disabling enforcement points or granting wildcard access across all resources without scope. If an emergency permission is needed, declare subject, action, resource, duration, approver, and revocability.

Rolling back a previous policy version must also be evaluated as a permission change. Older versions might re-grant revoked permissions; caches, workers, and enforcement points must recognize the active effective version.

## 12. Acceptance test matrix

| Test group | Scenario | Result to verify |
|---|---|---|
| No permission | Authenticated subject with no matching rule | No protected data returned, no business changes made |
| Valid least privilege | Right subject, action, resource, tenant, and conditions | Executes only the granted action on exact permitted data scope |
| New endpoint | Add route with undeclared policy | Does not automatically open access to valid sessions or admin roles |
| Unknown action | Send empty, wrong, or new action name | Does not resolve to wildcard or default permission |
| Horizontal access | Change invoice ID to someone else's invoice | Denied even if caller knows the exact resource ID |
| Cross-tenant | Swap tenant in body, header, or URL | Server does not use that input as membership evidence |
| Attribute escalation | Send extra `role`, owner, or tenant during profile update | Ungranted fields are not updated |
| Direct call | Bypass UI or gateway directly to service | Still goes through mandatory controls before execution |
| No rule or error | Nonexistent policy, missing attribute, timeout, invalid response | None of these map to `Permit` |
| Rule conflict | Both allow and explicit deny exist under sample contract | Denial outcome remains unchanged when rule order is reversed |
| Out-of-scope decision | Reuse read decision for write, different tenant, or different resource | Denied due to context mismatch |
| Lists and aggregations | Data from multiple users and tenants in same store | Results, counts, fields, and reports all match scope |
| Bulk | Mix permitted and non-permitted objects | Matches sample system's all-or-nothing contract |
| Concurrent change | Change version or state after check | Stale decision does not apply to violating new state |
| Cache and revocation | Revoke permission while cache is valid, expired, or policy service fails | Meets exact revocation bounds and never uses expired results |
| Worker and export file | Revoke permission before worker read or before download | Fresh checks at each step block disallowed operations |
| Public exceptions | Read published content, then test drafts and updates | Only declared public permissions take effect |
| Mandatory obligations | Unable to apply field filtering or store mandatory evidence | Does not execute based on an unfulfilled `Permit` |
| Logging | Inspect a denied flow and a permission change | Decision is traceable; no secrets or excess data logged |

Both allowed and denied cases are required. A test suite proving only “role holder can read” does not prove others are blocked.

Boundary-timing cases should use controllable time sources. Concurrency tests must verify actual data state or side effects, not just status codes. For asynchronous tasks, verify at intake, execution, and result delivery per chosen contract.

## 13. Tracing requirements across the development lifecycle

Requirements can be linked to risks, architecture, and tests as follows:

```text
Risk: new endpoint unintentionally left open
  → Requirements: DD-01, DD-02, and DD-03
  → Design: action catalog and mandatory enforcement points
  → Evidence: undeclared route blocked before business side effects

Risk: cross-tenant invoice access
  → Requirements: DD-04, DD-06, and DD-07
  → Design: authoritative resource attributes and query scoping
  → Evidence: read, search, count, and export leak no unauthorized data

Risk: stale permissions continue to be used
  → Requirements: DD-09, DD-10, and DD-12
  → Design: versioning, expiration, re-checking, and consistency mechanism
  → Evidence: measure revocation latency and check workers after permission change
```

When adding resource types, actions, roles, or attribute sources, clarify which permissions are added and which scopes remain denied. Never auto-grant permissions just because a new class or endpoint shares a name with an allowed component.

Policy changes require versioning, accountable owners, conflict testing, and rollout plans to enforcement points. During multi-version rollouts, know which points might still run old policies and for how long.

Operational metrics can include unmatched-rule counts, evaluation errors, expired decisions, and permission revocation latency. Sudden spikes can reflect abuse, an unmapped endpoint, or rollout errors; analyze before broadening permissions.

## 14. Specification template for a protected action

> Before executing **[action]** on **[resource]** within **[tenant scope]**, the system must verify **[subject and mandatory attributes]** from **[authoritative sources]**. Allow only when **[specific Permit rule]** holds, satisfying **[conditions and obligations]**, under **[policy version and combination rules]**. Missing matching rule, missing mandatory data, evaluation error, or expired decision must result in **[denial behavior with no business side effects]**. Decisions may be reused within **[scope and duration]**; permission revocation must take effect within **[measurable limit]**. Every execution path, including **[APIs, workers, and operational paths]**, must follow this contract and be proven by **[test cases, logs, and data evidence]**.

A complete deny-by-default specification defines both allow conditions and the outcome for everything not allowed. When permissions, data, enforcement points, and lifespans are explicit, the principle becomes a constraint implementable and verifiable across the entire development lifecycle.
