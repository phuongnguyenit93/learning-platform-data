# Rules and Conditions: Writing Rules and Conditions in a Policy Language

## 1. What Problems Do Rules and Conditions Solve?

In an authorization system, the fact that a user is logged in does not mean that the user is allowed to perform every action. Each decision must evaluate the **subject**, **action**, **resource**, and **context**.

For example, Alice belongs to the Acme tenant, holds the `EDITOR` role, and wants to edit document `doc-41`. The policy may require that the document belongs to the Acme tenant, Alice still has an active membership, the document is a draft, Alice is the owner or has an edit ACL, and Alice's account is not locked. Checking only the `EDITOR` role is not sufficient.

A general model:

~~~text
authorize(subject, action, resource, context) -> ALLOW | DENY | ERROR
~~~

A **policy language** is a way to express these decisions using structures that can be read, tested, versioned, and enforced consistently. Two central concepts:

- **Rule:** describes when a case is allowed or denied, typically having an applicability scope, an effect (`allow` or `deny`), and a condition.
- **Condition:** a logical expression based on data about the subject, action, resource, and context, determining whether the rule matches the current situation.

This lesson belongs to the **Policy language** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, connecting RBAC, ABAC, object-level permissions, tenants, server-side permission enforcement, policy management, auditing, and testing for access vulnerabilities.

**Learning objectives:** Distinguish policy/rule/condition; use logical operators and type-safe comparisons; combine RBAC, ABAC, ACL, and tenant; understand `default deny` and multi-rule combining mechanisms; handle missing attributes and PDP errors; design versioned, audited policies with a test suite.

## 2. Policy, Rule, Target, Effect, and Condition

A **policy** is a collection of rules sharing a common scope and semantics. Each rule typically consists of:

| Component | Role | Example |
| --- | --- | --- |
| Policy ID | Identifier for the policy set | `document-access` |
| Rule ID | Identifier for the rule for testing and auditing | `ALLOW_READ_SHARED` |
| Target | Resource type and action to which the rule applies | `document.read` on `document` |
| Effect | Outcome if the rule applies and the condition is true | `allow` or `deny` |
| Condition | Expression checking trusted facts | Same tenant and has read permission |
| Combining algorithm | How results of multiple rules are combined | `deny-overrides` |
| Default | Result when no rule permits | `deny` |
| Metadata | Version, owner, ticket, and effective timestamp | `v12`, `SEC-42` |

Evaluation model for a single rule:

~~~text
If target does not match:
  NOT_APPLICABLE

If target matches and condition = TRUE:
  Return the rule's effect (ALLOW or DENY)

If target matches and condition = FALSE:
  NOT_APPLICABLE

If required facts are missing, have wrong types, or PDP/PIP fails:
  ERROR / INDETERMINATE
~~~

Note that a non-matching `allow` rule **does not automatically produce a final DENY** if the policy has other rules that may allow the request. The final decision must rely on the combining mechanism and default. At the same time, a specific engine may use more detailed statuses; its semantics must be specified before use.

## 3. How a Rule Differs from a Permission, Role, and Condition

A **permission** describes a capability such as `document.read` or `payment.approve`. A **role** groups permissions, for example `VIEWER` or `FINANCE_APPROVER`. A **rule** is the structure that decides whether to apply a permission in a specific situation. A **condition** is only the expression part inside a rule.

Example with the same `document.read` permission:

~~~text
RBAC:
  "document.read" in subject.effective_permissions

ABAC:
  subject.clearance_rank >= document.classification_rank

Object-level ACL:
  subject.id in document.acl.reader_ids

Tenant:
  activeMembership(subject, document.tenant_id)

Combined rule:
  allowRead =
      activeMembership
      AND sameTenant
      AND clearanceSufficient
      AND (
          roleAllows("document.read")
          OR subject.id == document.owner_id
          OR hasObjectGrant("read")
      )
~~~

The combined rule above **intentionally** grants read access to the owner or an ACL grant even when the role does not allow it. If business policy requires the role permission as a mandatory condition, it must be placed **outside the OR group**:

~~~text
allowRead =
    activeMembership
    AND sameTenant
    AND roleAllows("document.read")
    AND (
        isOwner
        OR document.visibility == "TENANT"
        OR hasObjectGrant("read")
    )
~~~

Simply moving parentheses can significantly widen or narrow permissions. Rules must be reviewed as part of security logic, not merely as a configuration string.

## 4. Subject, Action, Resource, and Context Are Policy Facts

| Fact Group | Examples | Authoritative Source |
| --- | --- | --- |
| Subject | `id`, `roles`, `groups`, `clearance_rank`, `account_state` | Auth service, directory, IAM, PIP |
| Action | `document.read`, `document.update`, `role.grant` | Action name defined by the server/handler |
| Resource | `id`, `tenant_id`, `owner_id`, `state`, `classification`, `acl` | Object's database/repository |
| Context | `verified_tenant`, `request_time`, `device_trust`, `session_assurance` | Server-verified context |

Do not trust `userId`, `isOwner`, `isAdmin`, `role`, `tenantId`, or `approvalLimit` self-asserted by the client. The server may accept these values as the **intent** of the request, but must verify them against authoritative sources before passing them to the PDP.

~~~text
Request JSON:
  tenantId: "tenant-beta"
  role: "ADMIN"
  isOwner: true

Trusted PDP facts:
  subject.id         = retrieved from verified session/token
  subject.roles      = retrieved from current membership/role mapping
  resource.tenant_id = retrieved from resource repository
  resource.owner_id  = retrieved from resource repository
  action             = retrieved from executing endpoint/service
~~~

If an attribute must be looked up from a PIP but the PIP is failing, client-supplied data must not be treated as a trusted fallback. A policy engine must know the source of facts and the required freshness for each condition.

## 5. Logical Operators: AND, OR, NOT

Common operators:

| Expression | Semantics | Example |
| --- | --- | --- |
| `AND` or `all` | All conditions are true | Active membership **and** same tenant |
| `OR` or `any` | At least one condition is true | Owner **or** shared via ACL |
| `NOT` | Negates a condition | Not in blocked state |
| `eq` / `ne` | Typed equality / inequality | Subject's tenant equals resource's tenant |
| `in` / `contains` | Element is in a set | Permission is in permissions set |
| `gte` / `lte` | Order comparison | Clearance is high enough; amount is within limit |
| `before` / `after` | Time comparison | Grant has not expired |

Operator precedence error:

~~~text
allow = isOwner OR isEditor AND sameTenant
~~~

Typically this expression is evaluated as:

~~~text
allow = isOwner OR (isEditor AND sameTenant)
~~~

If `isOwner` is true on a Beta tenant object, an Acme user could be granted cross-tenant access. The correct intent must be:

~~~text
allow = sameTenant AND (isOwner OR isEditor)
~~~

**Principle:** place mandatory conditions such as same tenant, active membership, active account, and classification level outside `OR` branches that could bypass them.

### Negation and Missing Facts

A rule like `NOT subject.isSuspended` is error-prone if `isSuspended` is missing or null, especially when the engine treats missing as false. Prefer writing:

~~~text
subject.account_state == "ACTIVE"
AND subject.membership_state == "ACTIVE"
~~~

and treat missing or wrong-typed required data as an evaluation error, rather than defaulting to allowing it.

## 6. Comparisons Must Respect Data Types

A policy language cannot treat all data as strings:

- `"100" > "20"` can produce the opposite result under lexicographic comparison.
- Alphabetical order of `HIGH` and `MEDIUM` is not sensitivity order.
- `"ADMIN"` appearing as a substring in `"NOT_ADMIN"` does not prove the ADMIN role.
- `null`, empty string, empty array, and missing fields are not equivalent.
- Comparing monetary amounts in different currencies or different minor units can yield wrong decisions.
- A timestamp taken from the client does not have the same trust level as server-side time.

Example with approval limits:

~~~text
payment.amount_minor_units = 25000000
payment.currency = "VND"
approver.limit_minor_units = 50000000
approver.limit_currency = "VND"

allow =
    payment.amount_minor_units > 0
    AND payment.currency == approver.limit_currency
    AND payment.amount_minor_units <= approver.limit_minor_units
~~~

Represent money as integers in the appropriate minor unit and specify currency conversion rules if needed. Classification levels can use explicitly mapped numeric ranks, e.g., PUBLIC=0, INTERNAL=1, CONFIDENTIAL=2, RESTRICTED=3. Do not compare string labels directly.

A good DSL has a type checker, schema validator, defined defaults, and defined handling for supported operators. Never allow arbitrary expressions or code from the client to execute inside conditions.

## 7. DSL Example: Rules and Conditions for Documents

The following YAML snippet is an **illustrative DSL specific to this lesson**, not standard syntax of OPA, Cedar, or a specific policy language. By convention, strings prefixed with `$` reference server-verified facts. Unprefixed strings are literals. The engine only permits registered operators and performs type checking.

~~~yaml
policy_id: document-access
version: v12
scope: tenant
combining: deny-overrides
default: deny

rules:
  - id: DENY_CROSS_TENANT
    effect: deny
    target:
      resource_types: [document]
      actions: [document.read, document.update]
    when:
      ne: ["$subject.active_tenant_id", "$resource.tenant_id"]

  - id: DENY_INACTIVE_ACCOUNT
    effect: deny
    target:
      resource_types: [document]
      actions: [document.read, document.update]
    when:
      ne: ["$subject.account_state", ACTIVE]

  - id: ALLOW_DOCUMENT_READ
    effect: allow
    target:
      resource_types: [document]
      actions: [document.read]
    when:
      all:
        - eq: ["$subject.active_tenant_id", "$resource.tenant_id"]
        - eq: ["$subject.membership_state", ACTIVE]
        - eq: ["$subject.account_state", ACTIVE]
        - gte: ["$subject.clearance_rank", "$resource.classification_rank"]
        - any:
            - contains: ["$subject.effective_permissions", document.read]
            - eq: ["$resource.owner_id", "$subject.id"]
            - contains: ["$resource.acl_reader_ids", "$subject.id"]

  - id: ALLOW_UPDATE_DRAFT
    effect: allow
    target:
      resource_types: [document]
      actions: [document.update]
    when:
      all:
        - eq: ["$subject.active_tenant_id", "$resource.tenant_id"]
        - eq: ["$subject.membership_state", ACTIVE]
        - eq: ["$subject.account_state", ACTIVE]
        - contains: ["$subject.effective_permissions", document.update]
        - eq: ["$resource.state", DRAFT]
        - any:
            - eq: ["$resource.owner_id", "$subject.id"]
            - contains: ["$resource.acl_editor_ids", "$subject.id"]
~~~

How to interpret this:

1. Rule `DENY_CROSS_TENANT` explicitly blocks requests with a mismatched tenant.
2. Rule `DENY_INACTIVE_ACCOUNT` blocks accounts not in ACTIVE state.
3. Reading a document requires same tenant, valid membership, active account, and sufficient clearance; read permission may come from a role permission, ownership, or ACL.
4. Updating a document requires the `document.update` permission, draft state, and owner or ACL editor status.
5. If no rule permits, `default: deny` applies.
6. If both a deny rule and an allow rule match, `deny-overrides` selects DENY.

In production, **the tenant condition must rely on verified active membership**, not merely comparing two tenant strings. Multi-tenant systems for a single user must verify that the current tenant actually belongs to the list of active memberships.

If business rules mandate `document.read` via role, move the permission condition outside the `any` group, and use `any` only for owner/ACL/visibility. Whether ownership automatically grants permission is part of the authorization contract that must be approved.

## 8. Conditions Across Multiple Rules: Combining Results

When multiple rules apply together, the final outcome depends on the combining algorithm:

| Strategy | General Meaning | Notes |
| --- | --- | --- |
| Deny-overrides | Explicit DENY beats ALLOW | Avoid overly broad deny rules |
| Permit-overrides | An ALLOW can beat DENY depending on engine | Risk of unintended privilege expansion |
| First-applicable | Result of the first matching rule | Rule ordering becomes a security factor |
| Only-one-applicable | Only one rule may match | Multiple matching rules may be an error |
| Custom | Domain-specific logic | Must be precisely specified and thoroughly tested |

In the example above:

~~~text
if explicit_DENY_matches:
    return DENY
else if at_least_one_ALLOW_matches:
    return ALLOW
else:
    return DENY
~~~

This expression assumes all conditions were fully evaluated. For errors or unknown attributes, additional semantics are needed; do not assume another ALLOW is permitted to ignore a failure to verify a deny condition.

Example:

~~~text
Rule A: ALLOW when role=EDITOR and document.state=DRAFT
Rule B: DENY when document.locked=true

Case where both A and B are true:
  deny-overrides      -> DENY
  first-applicable A  -> ALLOW (dangerous if unintended)
~~~

Therefore, **rule ordering** should not silently determine permissions if the system specification expects deny-overrides.

## 9. Missing Attributes, Type Errors, and Indeterminate

Conditions should have at least three distinct states:

- **TRUE:** the expression was validly evaluated and is true.
- **FALSE:** the expression was validly evaluated and is false.
- **ERROR/INDETERMINATE:** a required value is missing, has the wrong type, PIP times out, or the engine cannot evaluate it.

Suppose a rule requires `subject.clearance_rank >= resource.classification_rank`. If the resource lacks a classification due to a faulty data migration, the engine must not assume classification=0 and grant access.

A conservative algorithm might be:

~~~text
evaluate(policy, trustedInput):
    if required facts missing or invalid:
        return ERROR

    foundAllow = false
    for rule in applicableTargets(policy.rules):
        result = evaluateCondition(rule.when, trustedInput)

        if result == ERROR:
            return ERROR

        if result == TRUE and rule.effect == DENY:
            return DENY

        if result == TRUE and rule.effect == ALLOW:
            foundAllow = true

    return ALLOW if foundAllow else DENY
~~~

This is **illustrative semantics for a simple DSL**. Real engines may have multiple indeterminate states or different combining rules. In all cases, the PEP does not execute the action when the result is DENY or ERROR; this is the `fail closed` principle.

A policy service error does not necessarily have to return HTTP 403. If the system cannot make a decision because the PDP or PIP failed, an appropriate generic 503/5xx response along with an incident audit record is usually clearer than disguising it as a policy DENY.

## 10. Tenant Must Be the Boundary of Every Allow Rule

The `TENANT_ADMIN` role in Acme does not automatically grant permissions over Beta resources or system-wide policies. The tenant condition must be enforced on **every branch that can ALLOW**, or through a mandatory guard prior to evaluating other rules.

Recommended invariant:

~~~text
ALLOW request IMPLIES:
    authenticated(subject)
    AND activeMembership(subject, resource.tenant_id)
    AND resource.tenant_id == verifiedActiveTenant(request)
    AND authorizedFor(subject, action, resource, context)
~~~

Avoid using a single generic `isAdmin` flag for global admin, tenant admin, and project admin. Instead, define specific scopes and actions such as `tenant.user.manage` on the Acme tenant versus `platform.policy.publish` on system-wide policies.

If cross-tenant access is needed for emergency support, use a dedicated policy with scope, expiration, approver, step-up authentication, and auditing. Do not fix a tenant bug by granting an uncontrolled wildcard `tenant=*`.

## 11. ABAC Conditions and Object-Level Permissions in Sensitive Transactions

The `payment.approve` action may require checking multiple permission dimensions simultaneously:

~~~text
canApprovePayment(subject, payment, context) =
    authenticated(subject)
    AND subject.account_state == ACTIVE
    AND activeMembership(subject, payment.tenant_id)
    AND "payment.approve" in subject.effective_permissions
    AND payment.approver_group_id in subject.group_ids
    AND subject.id != payment.created_by
    AND payment.state == PENDING_APPROVAL
    AND payment.amount_minor_units > 0
    AND payment.amount_minor_units <= subject.approval_limit_minor_units
    AND payment.currency == subject.approval_currency
    AND context.session_assurance >= payment.required_assurance
~~~

Explanation:

- RBAC checks the approve permission.
- ABAC checks the limit, payment state, and session assurance level.
- Group/object permission restricts which payments the approver may approve.
- Tenant prevents cross-organization access.
- Maker-checker prevents the creator from self-approving.

Step-up authentication / MFA **does not grant permissions on its own**. Completing MFA only satisfies one condition; role, tenant, limit, and state must still be verified.

For critical transactions, approval must be bound to a version/digest of the payload; permissions must be evaluated at the appropriate time before commit. An ALLOW decision at initiation does not guarantee the payment remains valid after being modified.

## 12. Rules on Collections, Search, and Newly Created Resources

Not every action has a pre-existing object:

| Action | Resource to Check | Pitfall |
| --- | --- | --- |
| `document.create` | Target tenant, parent folder/project, intended classification | Trusting client-claimed owner/tenant |
| `document.list` | Collection and each returned item | Checking list permission without filtering items |
| `document.search` | Collection, hits, snippets, facets/counts | Total result count leaks forbidden documents |
| `document.export` | Document set, job, and export scope | Having collection export permission without per-record permission |
| `role.assign` | Assigned role, target user, tenant | Tenant admin granting themselves global privilege |
| `document.delete` | Existing object along with state and ACL | Stale cached decision after ACL change |

Search example:

~~~text
canSearchCollection(subject, collection) = ...
canReadDocument(subject, document) = ...

visibleHits =
    search(collection)
    FILTER hit WHERE canReadDocument(subject, hit)

visibleTotal = count(visibleHits)
~~~

In production, combine a **security pre-filter** by tenant and visibility with per-object checks as needed, and compute counts/facets/rankings only over permitted results. Do not let client-side queries bypass mandatory tenant filters.

For creation, the owner does not yet exist in the database; the policy must check creation permission in the parent/scope, and the server assigns owner and tenant according to rules—never treating a client-sent `ownerId` as proof of ownership.

## 13. PEP, PDP, PIP, and Rule Enforcement Points

A policy language is only safe if every action is controlled on the server side:

- **PEP (Policy Enforcement Point):** blocks or permits the action at the API/service/repository.
- **PDP (Policy Decision Point):** evaluates rules/conditions over trusted inputs.
- **PIP (Policy Information Point):** provides roles, memberships, ACLs, resource attributes, and policy versions.
- **Policy administration:** where authorized users propose, test, approve, and publish policies.

~~~mermaid
flowchart TD
  A[Request arrives at server] --> B[Authentication and context]
  B --> C[Resolve tenant and resource]
  C --> D[PIP fetches role ACL attributes]
  D --> E[PDP selects rules by target and condition]
  E --> F{Decision}
  F -- ALLOW --> G[PEP executes]
  F -- DENY --> H[PEP denies]
  F -- ERROR --> I[PEP fails closed]
  G --> J[Audit result]
  H --> J
  I --> J
~~~

Never let a client send `authorized=true` and have the server trust it. Hiding a Delete button in the UI also does not replace checking `document.delete`. If a gateway checks permissions but a background job or internal service has a bypass path, a vulnerability still exists.

A `document.read = ALLOW` decision cannot be reused as permission for `document.export` or `document.delete`. Decision caches must also be keyed by action, resource, and context.

## 14. Conditions Can Return Enforcement Obligations

Some engines allow decisions to include **obligations** (mandatory duties) or **advice** (recommendations), for example:

~~~text
decision: ALLOW
obligations:
  redact_fields: ["salary", "national_id"]
  audit_level: "HIGH"
~~~

If a mandatory obligation requires redacting fields, the PEP must not ignore it and return the raw object. It is necessary to specify who enforces it, which pipeline step handles it, how failures are handled, and how the outcome is audited. If the engine does not support obligations, use a separate field-level access policy or a post-processing step with an explicit contract.

Do not use ALLOW with "filter to stay safe" if that filtering is only an intention without verified enforcement code.

## 15. Common Rule and Condition Mistakes

| Mistake | Example | Impact |
| --- | --- | --- |
| OR crosses tenant boundary | `isOwner OR (hasRole AND sameTenant)` | Owner can access another tenant |
| Missing `default deny` | No matching rule results in allow | Opens access to newly added undeclared actions |
| Overly broad wildcard rule | `action=*`, `resource=*` | Permits unreviewed operations |
| Generic unscoped role | `isAdmin` applies to all tenants | Cross-tenant/global privilege escalation |
| Untrusted attributes | `role` taken from request body | Client self-asserts role |
| Broken negation logic | `NOT isSuspended` when field is missing | Missing value can become allow |
| String comparison instead of numeric | `"100" > "20"` | Wrong limit enforcement |
| Substring role matching | `contains("ADMIN")` | Misidentifies `NOT_ADMIN` as admin |
| Wrong combining algorithm | Early allow rule beats later deny | Bypasses blocking rule |
| Untyped conditions | Null clearance, wrong-typed role list | Unpredictable outcomes |
| UI-only enforcement | Hiding the Delete button | Direct API call still deletes |
| Stale ALLOW after permission change | Cache not invalidated | Continues revoked access |

In particular, action-based permissions should use controlled constants/enums. Do not write a one-size-fits-all `admin=true` rule and apply it to every request, especially `role.grant`, `payment.approve`, `policy.publish`, or `audit.delete`.

## 16. Condition Caching and Policy Versioning

RBAC/ABAC/ACL conditions can change while a cache entry is still live:

- A user has a role revoked or leaves a tenant.
- A role definition changes its permission mapping.
- A resource's ACL, owner, or classification changes.
- A payment transitions from draft to locked/cancelled.
- A policy version is updated.
- Session assurance, risk score, or step-up window expires.

A logical cache key should cover:

~~~text
fingerprint(
  verified_tenant,
  subject_id,
  action,
  resource_type,
  resource_id,
  membership_revision,
  role_definition_revision,
  policy_revision,
  resource_authz_revision,
  context_fingerprint
)
~~~

If the revision of a critical dependency cannot be known, consider not caching that decision. TTL manages entry lifetime but **does not guarantee immediate revocation**. For sensitive actions, re-check permissions at commit time according to the established consistency policy.

Do not embed tokens, emails, sensitive IDs, or document contents in raw cache keys/metrics unnecessarily. Use safe fingerprints and restrict access to the cache store.

## 17. Policy Versioning, Review, and Auditing

Because rules are security code, every permission-impacting change must be controlled:

1. Create a proposal with `policy_id`, `base_version`, rationale, and proposer.
2. Parse and validate syntax/schema/types, ensuring actions and resource types exist.
3. Run predicate unit tests, decision tests, integration tests, and impact analysis.
4. Require independent approval for sensitive rules or permission expansions.
5. Produce an immutable snapshot/bundle with a digest and explicit version.
6. Publish, roll out, and confirm the running version at each PDP/PEP.
7. Audit the change, approver, diff, tenant scope, and effective timestamp.
8. When rolling back, create a new version and audit event; do not erase the trail of old versions.

A structured decision log:

~~~json
{
  "request_id": "req-811",
  "subject_ref": "subject-pseudo-17",
  "action": "document.update",
  "resource_ref": "document-pseudo-41",
  "tenant_ref": "tenant-acme",
  "policy_id": "document-access",
  "policy_version": "v12",
  "decision": "DENY",
  "reason_code": "DOCUMENT_NOT_EDITABLE",
  "outcome": "blocked"
}
~~~

`reason_code` should only go into access-controlled internal logs. The API may return a generic 403 error, or 404 when hiding resource existence. Do not return secret policy expressions, ACL lists, or tokens to the client.

An approved policy is not necessarily active on all nodes yet. Decision logs must record the version **actually used at evaluation time** for accurate investigation.

## 18. Designing a Testable and Maintainable DSL

A policy language used in production should have:

- **Fixed grammar/schema:** clear vocabulary, versioned contract, and helpful parse error messages.
- **Type checking:** enum, number, timestamp, money, set, ID, and null/missing handled explicitly.
- **Attribute provenance:** accepts only PEP/PIP-verified inputs, without running client-supplied queries or code.
- **Determinism:** the same input snapshot and policy version must yield the same decision; dynamic facts are passed via context.
- **Cost limits:** bounds on expression depth, list sizes, regexes, PIP latency, and evaluation steps.
- **Rule IDs and descriptions:** sufficient for auditing, review, and linking tests.
- **Linter/analyzer:** detects unreachable rules, duplicates, conflicts, dangerous wildcards, and missing tenant checks.
- **Regression testing:** on a sample request suite, compares old and new policy outcomes before publish.
- **Rollout mechanism:** controlled canary/shadow evaluation, version tracking, and rollback.
- **Auditing and monitoring:** counts ALLOW/DENY/ERROR by action and resource type without leaking secrets.

An overly flexible DSL can be hard to prove safe. Prefer bounded operators, schema-validated inputs, and tested conditions over letting policies execute arbitrary code.

## 19. Rule and Condition Test Matrix

Prepare fixtures with two tenants Acme/Beta, viewer/editor users, owners, same-tenant and cross-tenant documents, reader/editor ACLs, high/low classifications, DRAFT/LOCKED states, and revoked roles.

| Scenario | Expected Result |
| --- | --- |
| Viewer reads same-tenant document with sufficient permission and clearance | ALLOW |
| Acme editor reads Beta document | DENY |
| Owner in another tenant | DENY; ownership does not cross tenants |
| SUSPENDED account with ADMIN role | DENY |
| No rule matches | Default DENY |
| Missing permission, not owner, no ACL | DENY |
| Role does not grant read, but ACL does and policy supports independent ACL | ALLOW if other guards pass |
| Classification higher than clearance | DENY |
| Editor updates DRAFT with editor ACL | ALLOW |
| Editor updates LOCKED | DENY |
| Both allow rule and explicit deny match | DENY under deny-overrides |
| `clearance_rank` missing or wrong type | ERROR, do not execute |
| PIP timeout when fetching membership | ERROR, fail closed |
| Client token self-asserts ADMIN role or Beta tenant | Does not alter trusted source |
| `NOT_ADMIN` checked via standard set membership | Not misidentified as ADMIN |
| Limit entered as a string | Rejected by validation |
| Role revoked while ALLOW cache not yet cleared | Stale decision must not bypass requirements |
| Payment approver is also the creator | DENY per maker-checker |
| Acme tenant admin modifies global policy | DENY |
| Worker/export API bypasses PEP | Integration test detects bypass |

Sample invariants:

~~~text
assert ALLOW implies authenticated(subject)
assert ALLOW implies activeMembership(subject, resource.tenant_id)
assert ALLOW implies actionAuthorizedOnSpecificResource
assert ALLOW implies allMandatoryConditionsSatisfied
assert DENY_or_ERROR implies noSensitiveBusinessSideEffect
assert explicitDenyOverridesAllow_whenConfigured
assert missingRequiredAttribute_neverBecomesAllow
assert tenantAdmin_doesNotImply_globalAdmin
~~~

Do not test only the parser. You need **unit tests** for predicates, **policy decision tests** for combining, **integration tests** through real APIs, and **concurrency tests** when resources/roles change between check and commit.

## 20. Hands-on Exercise and Checklist

**Exercise:** Design a policy for `GET /documents/{id}` and `PATCH /documents/{id}`. Each document has `tenant_id`, `owner_id`, `state`, `classification_rank`, `acl_readers`, and `acl_editors`. Users have roles, tenant memberships, and clearance. Allow reading if the policy grants access via appropriate role/owner/ACL; allow updating only when `document.update` is held, the document is DRAFT, and the user is the owner or an ACL-granted editor.

Perform the following:

1. Define targets, effects, and conditions for read, update, and explicit deny rules.
2. Apply `default deny` and `deny-overrides`, explicitly specifying semantics for missing facts.
3. Ensure tenant/membership/active account are guards that cannot be bypassed via OR.
4. Create typed schemas for permission lists, IDs, classification ranks, and document states.
5. Write an evaluator returning ALLOW/DENY/ERROR and a PEP that does not execute when the result is anything other than ALLOW.
6. Run tests for cross-tenant, suspended account, missing ACL, cross-tenant owner, classification, deny/allow conflict, and PIP timeout.
7. Add policy versioning, audit records, and a cache invalidation strategy when roles/ACLs change.

**Pre-deployment checklist:**

- Do rules have accurate targets by action/resource/scope?
- Are tenant and membership boundaries present on every path that can ALLOW?
- Are role, permission, ownership, ACL, and ABAC attributes properly distinguished?
- Do AND/OR/NOT have explicit parentheses or expression trees rather than relying on intuition?
- Do missing fields, nulls, type mismatches, and PIP/PDP timeouts fail closed?
- Are limits, timestamps, enums, and membership sets compared with the right types?
- Are default deny and the combining algorithm defined by contract and tested?
- Do caches include sufficient revisions to avoid serving stale results when roles/ACLs/policies change?
- Do all endpoints, workers, exports, and services enforce permissions on the server?
- Are versioning, review, auditing, cross-tenant tests, and rollback in place?

**Key takeaway:** A **rule** describes when a case is allowed or denied, while a **condition** determines when that case holds over authoritative facts. A secure policy requires accurate targets, strict logical operators, specified rule combining, default deny, fail-closed handling when unable to evaluate, and consistent server-side enforcement. RBAC, ABAC, ACL, and tenant must be connected in decisions over subject–action–resource–context, while being tested, versioned, and audited.
