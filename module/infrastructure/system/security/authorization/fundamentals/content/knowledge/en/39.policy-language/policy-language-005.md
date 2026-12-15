# Action Matchers in Policy Languages

In an authorization system, a request is always tied to the action a subject wants to perform: viewing a document, updating an order, approving an invoice, exporting data, or deleting a user. An **action matcher** is an expression or function in a *policy language* used to determine **whether the requested action matches the action referenced by a policy**.

For example, a policy specifies that the `editor` role may perform `document:update` on documents belonging to tenants where they are a member. A request calling the document edit API carries the `document:update` action. The action matcher returns `true` for this pair; however, the system **may only allow the request** when other conditions are also met: the caller is authenticated, holds an active `editor` role in the tenant, the document belongs to that tenant, and contextual conditions do not block the operation.

This lesson belongs to the **Policy language** group of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The goal is to understand how to write, test, and operate action-matching conditions within **subject – action – resource – context** authorization decisions, combining RBAC, ABAC, object-level permissions, and tenant boundaries. Authentication answers *who is calling*; the action matcher addresses only part of the question *is that person allowed to do this on this resource?*

## 1. Where Does the Action Matcher Sit in an Authorization Decision?

An authorization request can be modeled as a four-tuple:

~~~text
Request = (subject, action, resource, context)

subject  = user-42, authenticated
action   = document:update
resource = document-81, tenant-a
context  = tenant-a, current time, document state
~~~

A policy typically includes subject or role information, resource pattern, action pattern, allow/deny effect, and additional conditions:

~~~text
Policy = (role, resourcePattern, actionPattern, tenantScope,
          conditions, effect)
~~~

The action matcher examines the action component in isolation:

~~~text
actionMatch(request.action, policy.actionPattern) -> boolean
~~~

If the policy uses exact matching:

~~~text
actionMatch("document:update", "document:update") = true
actionMatch("document:delete", "document:update") = false
~~~

A `true` value means only that **this policy applies to that action**, not that the request is allowed. A fuller expression:

~~~text
policyMatches(request, policy) =
    subjectMatches(request.subject, policy.role)
    AND actionMatch(request.action, policy.actionPattern)
    AND resourceMatches(request.resource, policy.resourcePattern)
    AND tenantMatches(request, policy.tenantScope)
    AND contextMatches(request.context, policy.conditions)

decision = combineEffects(allMatchingPolicies)
~~~

Combining effects (`combineEffects`) depends on design: *deny overrides*, *allow overrides*, *first applicable*, or another mechanism. This lesson's examples choose **default deny and explicit deny beats allow** when multiple policies match. This combining rule must be explicitly defined; it must never be inferred from the action matcher alone.

~~~mermaid
flowchart TD
    A["HTTP / RPC / job / event"] --> B["Server derives canonical action"]
    B --> C["Verified principal and<br/>membership"]
    C --> D["Load tenant-scoped resource<br/>and context"]
    D --> E["Iterate relevant policies"]
    E --> F{"Action matcher<br/>matches policy?"}
    F -->|No| G["Skip this policy"]
    F -->|Yes| H{"Subject, resource,<br/>tenant, ABAC match?"}
    H -->|No| G
    H -->|Yes| I["Record allow or deny<br/>effect"]
    I --> J["Combine policy effects"]
    G --> J
    J --> K["Allow or Deny<br/>default Deny"]
~~~

## 2. Naming Actions to Avoid Ambiguity

Action names should express **business intent** and **resource type**, rather than relying entirely on endpoint paths or HTTP methods. A controllable convention is:

~~~text
<resource-type>:<operation>
~~~

Examples:

| Canonical Action | Meaning | Distinction to Maintain |
| --- | --- | --- |
| `document:read` | Read a document's contents | Does not include update permission |
| `document:list` | List documents within permitted scope | Must filter records by tenant/permissions |
| `document:create` | Create a document | Does not imply creating in any arbitrary tenant |
| `document:update` | Edit contents | Does not implicitly include `document:publish` |
| `document:publish` | Publish a document | May require separate role and business conditions |
| `document:delete` | Delete a document | Usually more sensitive than edit permission |
| `report:export` | Generate a data export | Needs its own policy even if user can read reports |
| `membership:assign-role` | Assign a role to a member | Not automatically granted by the `editor` role |

The same HTTP method can correspond to different actions:

~~~http
GET    /tenants/t1/documents/d7             -> document:read
PATCH  /tenants/t1/documents/d7             -> document:update
POST   /tenants/t1/documents/d7/publish     -> document:publish
POST   /tenants/t1/reports/r2/exports       -> report:export
POST   /tenants/t1/members/u8/roles         -> membership:assign-role
~~~

For example, both creating a document and approving publication may use `POST`, but they must not share the `create` action. Mechanically mapping `POST` ⇒ `create` can accidentally grant publishing rights to users who only have content-creation rights. Conversely, not all `GET` calls have the same sensitivity; reading metadata, viewing confidential data, and downloading full files may require distinct permissions.

**The action source must be determined by the backend.** Clients supply business payloads and choose endpoints, but must never send headers like `X-Action: document:read` to make the backend treat a dangerous operation as a read. For background jobs, message queues, GraphQL mutations, or RPCs, actions must likewise be mapped from trusted handlers/operations.

## 3. Common Action Matcher Strategies

| Match Type | Policy Example | Matching Request | Pros and Risks |
| --- | --- | --- | --- |
| **Exact** | `document:read` | Only `document:read` | Easy to review and safe by default |
| **Enumerated set** | `{document:read, document:list}` | Either action | Clear scope, fits RBAC well |
| **Named action group** | `group:document-editor` | Actions defined in the group | Good reuse; group updates must be controlled |
| **Bounded wildcard** | `document:*` | Actions in the document domain | Concise, but can auto-open permissions when new actions are added |
| **Expression/regex** | `^document:(read|list)$` | Actions matching regex pattern | Flexible, but easy to over-broaden or break with escaping/anchors |

### 3.1. Exact Matching

~~~text
actionMatch(request.action, policy.action) =
    request.action == policy.action
~~~

This is the preferred choice when each policy can explicitly list its actions. When using strings, enforce a fixed canonical convention and verify that the action belongs to the backend-supported catalog. For instance, `document:Read`, `DOCUMENT:read`, and `document:read ` are different strings from `document:read` under exact comparison; never silently normalize malformed values into valid permissions.

### 3.2. Action Sets and Action Groups

Groups can be declared as:

~~~yaml
actionGroups:
  "group:document-viewer":
    - "document:read"
    - "document:list"
  "group:document-editor":
    - "document:read"
    - "document:list"
    - "document:create"
    - "document:update"
~~~

`document:publish` and `document:delete` are excluded from the editor group. Adding a new permission requires a reviewed update to the group definition rather than letting a broad pattern automatically match future actions. **An action group is not a role**: roles bind to subjects, whereas action groups describe sets of actions referenced by policies.

An independently testable TypeScript example:

~~~ts
const ACTIONS = [
  "document:read",
  "document:list",
  "document:create",
  "document:update",
  "document:publish",
  "document:delete",
  "report:export",
] as const;

type Action = (typeof ACTIONS)[number];

const knownActions: ReadonlySet<string> = new Set(ACTIONS);

const actionGroups: ReadonlyMap<string, readonly Action[]> = new Map([
  ["group:document-viewer", [
    "document:read",
    "document:list",
  ]],
  ["group:document-editor", [
    "document:read",
    "document:list",
    "document:create",
    "document:update",
  ]],
]);

/**
 * requestAction comes from the server handler; policyAction comes from
 * a policy store governed by authorized administrators.
 */
function actionMatcher(
  requestAction: string,
  policyAction: string
): boolean {
  // Fail closed if the action is undefined in the system.
  if (!knownActions.has(requestAction)) return false;

  // Exact rule.
  if (policyAction === requestAction) return true;

  // Or match an explicit group; never interpret arbitrary regexes.
  const members = actionGroups.get(policyAction);
  return members?.includes(requestAction as Action) ?? false;
}

actionMatcher("document:update", "group:document-editor");  // true
actionMatcher("document:publish", "group:document-editor"); // false
actionMatcher("report:export", "group:document-editor");    // false
actionMatcher("document:read", "document:read");            // true
actionMatcher("document:delete", "document:update");        // false
~~~

The snippet illustrates only the **matcher** component, not a full authorization middleware. The action catalog and action groups must reside in controlled config/code; if policies come from dynamic storage, validate them upon saving and review changes under a permission management process.

### 3.3. Wildcards and Regexes

A DSL may support `document:*` or regular expressions. This offers high expressiveness but requires constrained design:

- **Allow wildcards only on the policy side**—never let a request specify a broad action pattern like `*` to match a narrow policy.
- Specify clearly that `document:*` covers only registered actions in the `document` namespace. Never use `startsWith("document")`, which could mistakenly match `documentAdmin:grant`.
- When adding `document:delete-forever`, review all grants using `document:*` because permissions may expand unintentionally.
- If regexes are allowed, specify exact syntax, anchor the full string, and bound complexity; user inputs must never become regexes or dynamically executed policies. A pattern like `read|list` can match longer strings if the engine searches substrings, whereas `^(read|list)$` constrains the entire string.
- Never use `eval` or compile expressions from client payloads to make permission decisions.

In most enterprise APIs, exact matching and explicitly enumerated action groups are far easier to audit than wildcards or regexes.

## 4. Policy Example: The Matcher Is Only One Condition

Suppose a document management app has three per-tenant roles:

- `viewer` can view and list documents.
- `editor` can view, create, and update documents; does not have export, delete, or publish rights by default.
- `publisher` can publish documents if workflow conditions hold.

Illustrative policy table:

| Tenant | Role | Resource | Action Rule | Condition | Effect |
| --- | --- | --- | --- | --- | --- |
| `tenant-a` | `viewer` | `document` | `group:document-viewer` | Belongs to tenant | allow |
| `tenant-a` | `editor` | `document` | `group:document-editor` | Belongs to tenant | allow |
| `tenant-a` | `editor` | `document` | `document:update` | Document is `locked` | deny |
| `tenant-a` | `publisher` | `document` | `document:publish` | Draft has been approved | allow |
| `tenant-a` | `analyst` | `report` | `report:export` | Account completed additional requirements | allow |

Consider `user-42` holding the `editor` role **in tenant-a**, wanting to update `doc-7` of tenant-a:

1. The backend authenticates the session/token and obtains principal `user-42`.
2. The backend loads the current membership of `user-42` in `tenant-a`, confirming the `editor` role is still active.
3. The backend loads `doc-7` via a tenant-scoped query. The resource must truly belong to `tenant-a`.
4. The handler determines the request action `document:update`.
5. The action matcher finds `document:update` in `group:document-editor`, so the `editor` grant is applicable.
6. If `doc-7` is locked, the specific `deny` policy also matches. Under **deny overrides**, the final result is **Deny**. If unlocked and all other conditions pass, the result is **Allow**.

With the same token/membership but a document in `tenant-b`, the request must be denied even though the action matcher still returns `true`. Similarly, if `user-42` calls `document:publish`, the editor policy does not match that action; the system must not infer publish rights from update rights.

### Illustrating the Policy Evaluation Function

The following pseudocode focuses on the relationship between the matcher and the final decision. `principal`, `membership`, and `resource` objects must be loaded or verified **on the server**. `rule.condition` represents logic defined by trusted policies, never JavaScript sent by an API caller.

~~~ts
type Effect = "allow" | "deny";

type Context = {
  principal: { id: string };
  membership: {
    tenantId: string;
    active: boolean;
    roles: readonly string[];
  };
  requestedTenantId: string;
  resource: {
    tenantId: string;
    type: "document" | "report";
    ownerId: string;
    state: "draft" | "approved" | "locked";
  };
  action: string; // Mapped by server handler
};

type Rule = {
  tenantId: string;
  role: string;
  resourceType: "document" | "report";
  actionRule: string;
  effect: Effect;
  condition: (context: Context) => boolean;
};

function authorize(context: Context, policies: readonly Rule[]): boolean {
  // Membership and resource must share the requested tenant.
  if (!context.membership.active) return false;
  if (context.membership.tenantId !== context.requestedTenantId) {
    return false;
  }
  if (context.resource.tenantId !== context.requestedTenantId) {
    return false;
  }

  const applicable = policies.filter((rule) =>
    rule.tenantId === context.requestedTenantId &&
    context.membership.roles.includes(rule.role) &&
    rule.resourceType === context.resource.type &&
    actionMatcher(context.action, rule.actionRule) &&
    rule.condition(context)
  );

  // Explicit deny beats matching allows; no allow => deny.
  if (applicable.some((rule) => rule.effect === "deny")) return false;
  return applicable.some((rule) => rule.effect === "allow");
}
~~~

Real implementations may use a policy engine rather than hand-writing this function. What never changes is the trust chain and completeness of conditions: **verified identity → canonical action from server → subject/tenant/resource/context checks → combining policy effects**.

The function above is intentionally simplified: it omits membership lookup, write-operation transactions, caching/revocation, and row-level authorization. Those components must be handled in real architecture.

## 5. Action Matchers in Policy Language Syntax

Different systems use different names for the same concept: *matcher expression*, *action condition*, *operation matching*, or *permission evaluation*. An illustrative DSL might look like:

~~~text
# Pseudocode; not mandatory syntax for a specific engine
allow if
    authenticated(request.subject)
    and active_member(request.subject, request.tenant)
    and role_match(request.subject, policy.role, request.tenant)
    and action_match(request.action, policy.action)
    and resource_match(request.resource, policy.resource)
    and request.resource.tenant_id == request.tenant
    and conditions_match(request, policy)
~~~

In a Casbin-style engine, the matcher expression is often written `r.act == p.act` for exact match: `r` is the request and `p` is a policy row. If action grouping is needed, a group helper or custom matcher can replace exact equality; the helper's semantics must be configured explicitly and tested for negative cases. Specific syntax, grouping mechanisms, and policy evaluation order vary across policy engines.

Common logic bugs when writing expressions:

| Expression or Practice | Issue | Fix |
| --- | --- | --- |
| `actionMatch(act, pattern)` returning Allow immediately | Skips subject, object, tenant, context | Use matcher strictly as one condition inside the full policy |
| `req.action == "read" \|\| "list"` in languages with truthiness | `"list"` branch may always be truthy | Write full comparisons or `in` operator per engine syntax |
| `role == "admin" \|\| action == "read"` with misplaced parentheses | Read action may bypass role/tenant | Keep tenant/resource boundaries outside all grant branches |
| `startsWith(act, "read")` | Also matches `readSecrets` | Use canonical action enums and exact matching |
| `regexMatch(act, policyPattern)` with unbounded pattern | Overbroad grant, broken regex, or high resource cost | Restrict patterns, anchor, validate policies, prefer enumerated groups |
| `not actionMatch(act, "delete")` as allow condition | Every new action (even sensitive ones) is granted | Use explicit allowlists and default deny |

Watch out for negation syntax. For instance, `allow if action != "document:delete"` automatically permits `document:publish`, `document:assign-owner`, and any new action whenever other conditions hold. This is a common pitfall when writing "allow everything except..." policies in systems where new business operations are continuously added.

## 6. Combining RBAC, ABAC, and Object-Level Permissions

An action matcher does not replace these authorization models; it provides a shared condition for them:

**RBAC:** Policies map roles to action sets. For instance, `editor` matches `document:update`, while `viewer` matches only `document:read` and `document:list`. Roles must come from trusted, tenant-scoped memberships rather than client headers or unverified claims.

**ABAC:** The action matcher may match `document:publish`, yet ABAC conditions block the request if the document is unapproved, the publisher fails separation-of-duties requirements, or the operation occurs outside the permitted window.

**Object-level permissions:** Two documents of the same type can have different permissions. `document:update` may be valid for `doc-7` owned by the user, yet invalid for `doc-8` belonging to another group or currently locked. Matching the action alone ignores the subject's relationship to the object.

**Multi-tenant:** `tenant-a` and `tenant-b` can both define a `document-editor` group. A subject with the editor role in tenant A must not edit tenant B's documents. Check tenant membership **and** enforce tenant constraints on the resource at the data query/write layer, not merely in the action string.

**Safety rule:** `allow = actionMatched && subjectAuthorized && resourceAuthorized && tenantAuthorized && contextAllowed` (with no winning deny policy under the chosen combining algorithm).

## 7. Server-Side Policy and the Permission Change Lifecycle

For consistent matcher behavior, manage **the action registry**, **group definitions**, **policies**, and **handlers** together:

1. **Declare a canonical action registry** in a version-controlled source. Every handler must know its corresponding action; undeclared actions must be rejected.
2. **Derive the action from handler business logic**; never trust client-supplied `action` or `role` fields for authorization. If an endpoint branches across multiple operations, check the action for the specific branch executed.
3. **Create explicit action groups** requiring review when adding or removing actions, especially for broad grants. Never automatically permit newly added actions simply because they share a prefix.
4. **Store and validate policies via governance:** validate syntax and that referenced actions exist, check tenant scope, effect, and precedence. Only authorized principals may edit policies.
5. **Evaluate on the server at enforcement points**, including APIs, queue consumers, scheduled jobs, exports, and indirect access paths. Hiding UI buttons improves UX only and creates no security boundary.
6. **Handle freshness and caching:** changes to policies, roles, memberships, or action groups can invalidate cached decisions. Use appropriate TTLs, versions, or invalidation; sensitive operations may require checking the latest permissions.
7. **Audit decisions** with principal ID, tenant, canonical action, resource ID/type, policy/version, allow/deny, reason code, and correlation ID. Never put sensitive credentials in logs.

For writes, also guard against condition drift between permission check and data update (TOCTOU)—for example, when a document transitions to `locked` right after the check. Include state and tenant conditions in an atomic update statement, or use appropriate transactions/locking.

When auditing, explain "which policy matched the action and which condition caused Deny/Allow," rather than merely logging "access denied." Avoid leaking internal structures or the existence of cross-tenant resources in responses.

## 8. Testing Action Matchers and Final Decisions

Matcher unit tests should cover these action/pattern pairs:

| Requested Action | Policy Action Rule | Matcher | Reason |
| --- | --- | --- | --- |
| `document:read` | `document:read` | true | Exact match |
| `document:update` | `document:read` | false | Read does not imply update |
| `document:update` | `group:document-editor` | true | Action is listed in the group |
| `document:publish` | `group:document-editor` | false | Publish is not in the group |
| `document:delete` | `group:document-editor` | false | Delete is not in the group |
| `report:export` | `group:document-editor` | false | Different resource/action type |
| `document:read ` | `document:read` | false | Non-canonical string |
| `document:archive` | `group:document-editor` | false | Unregistered action; fail closed |
| `document:read` | `group:unknown` | false | Group does not exist |

Integration tests must add context to prove that **a right matcher alone is not enough**:

| Scenario | Final Result |
| --- | --- |
| Tenant A editor updates unlocked tenant A document | Allow if all other conditions pass |
| Tenant A editor updates tenant B document | Deny (cross-tenant) |
| Tenant A editor updates locked tenant A document | Deny per explicit deny |
| Tenant A viewer sends `PATCH` with self-claimed `X-Action: document:read` | Deny; backend uses `document:update` |
| Editor calls publish endpoint when policy grants only update | Deny |
| Member has editor role revoked while token is still valid | Deny per current role/membership source and revocation policy |
| No policy matches | Default deny |
| Both an allow and a deny match | Deny per chosen deny-overrides algorithm |
| New action added to registry without a granted policy | Deny |
| Policy cache is stale right after permission change | Decision aligns with published invalidation/TTL mechanism; verify risk bounds |

Also test errors originating from the matcher itself: casing differences, whitespace, overly long action names, unusual characters, malformed wildcards, invalid regexes, policies referencing unregistered actions, cross-tenant policies, and action group change events. Run these tests across all supported schema/policy engine versions.

## 9. Hands-on Exercise

A system defines these actions:

~~~text
invoice:read
invoice:update
invoice:approve
invoice:refund
~~~

Rules: the `accountant` role in `tenant-x` gets `invoice:read` and `invoice:update`; the `approver` role gets `invoice:approve` if the invoice is in `pending` state. No one gets `invoice:refund` without a dedicated policy. A person can hold multiple roles, strictly within tenants where membership is active.

**Task 1:** Write `group:invoice-accountant` by enumerating actions. Should `invoice:*` be used?

**Task 2:** A user with the accountant role calls `POST /tenants/tenant-x/invoices/i9/approve` and sends body `{"action":"invoice:update"}`. Which action must the backend use, and what is the authorization decision if the user lacks the approver role?

**Task 3:** A user with the approver role in tenant X calls approve on invoice `i9` of tenant Y, with `status = pending`. The action matcher returns `true`, so what is the final decision?

**Task 4:** A policy `allow action != "invoice:refund"` is used to protect invoices. State one possible abuse vector and replace it with a safer condition.

### Reference Solutions

1. The accountant group contains exactly `invoice:read` and `invoice:update`. Do not use the `invoice:*` wildcard because it would include approve/refund and could automatically pull in sensitive actions created later.
2. The backend derives `invoice:approve` from the handler, ignoring the `action` body field for authorization; without the approver role or an approve policy, it returns **Deny**.
3. **Deny** because membership in tenant X does not grant access to tenant Y's resources. Action matching checks only the action name.
4. The negation condition permits every action other than refund, including approve or any unreviewed new action. Replace it with an explicit action allowlist per role and default deny, combined with resource, tenant, and ABAC checks.

## 10. Checklist When Reviewing Action Matchers

- Is the request's action derived from the **actual server operation** and listed in the canonical registry?
- Does the matcher clearly distinguish sensitive actions like `read`, `update`, `approve`, `publish`, `export`, and `delete`?
- Are action groups/wildcards tightly scoped without automatically permitting unintended new actions?
- Is the matcher result only one condition combined with subject, resource, object-level permissions, tenant, and context?
- Are allow/deny effects, precedence rules, and **default deny** defined and tested?
- When editing policies or memberships, do caches/permission versions and audit logs reflect the changes?
- Do equivalent requests via REST, GraphQL, queues, and batch/export jobs all pass through server-side authorization?

**Key takeaway:** An action matcher answers "does this action match the action clause in the policy?". An authorization decision must further answer "is this subject allowed to perform that action on the **right resource**, in the **right tenant**, and under the **current context**?". Only when the entire policy is valid and the combined effect permits may the system execute the action.
