# Deny Decision: When Must a System Refuse Authorization?

A user has logged in successfully and holds the **Editor** role in tenant T-ALPHA. That user calls an API to edit document D-201, but the document belongs to tenant T-BETA. If the system only sees the **document:update** permission and allows the edit, it has bypassed the tenant boundary. The right decision is **Deny**, even though authentication succeeded and another rule permits editing.

A **Deny decision** is the result of evaluating an authorization policy indicating that the request **is not allowed to execute** within the examined scope and context. This decision is critical for controlling actions by **subject – action – resource – context**, combining RBAC/ABAC, object-level permissions, tenant isolation, and server-side policy enforcement.

This lesson belongs to the **Policy decision** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. We will distinguish **Deny caused by an explicit prohibition rule**, **default deny when no granting rule exists**, situations where **no policy applies**, and **errors preventing policy evaluation**. Next, the lesson illustrates how to combine rules, translate outcomes into API responses, audit, and test deny decisions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **Deny** in authorization and distinguish it from an **authentication** failure.
2. Distinguish **explicit deny**, **default deny**, **NotApplicable**, and **Indeterminate** in a multi-state decision model.
3. Explain why **without a valid Permit, an action must not be executed**, even when no explicit Deny rule is found.
4. Describe the impact of policy combining strategies such as **deny-overrides**, **permit-overrides**, and **first-applicable**.
5. Design deny rules based on tenant, object-level permissions, resource state, and ABAC conditions.
6. Enforce Deny on the server through PEP/PDP, prevent data leakage, and choose appropriate HTTP responses.
7. Test policy conflicts, missing attributes, permission changes, system failures, and verify that denials produce no side effects.

## 2. Deny Is an Authorization Decision, Not Authentication

Separate two questions:

- **Authentication (AuthN):** Who is sending the request? Is the session, access token, or authentication method valid?
- **Authorization (AuthZ):** Is the authenticated subject allowed to perform the **action** on the **resource** in the current **context**?

For example, An uses a valid token to call **DELETE /api/documents/D-201**.

| Case | AuthN | AuthZ | Expected Outcome |
|---|---|---|---|
| Expired token | Failed | Insufficient identity to evaluate permissions normally | Do not execute; typically returns HTTP 401 |
| Valid token, no delete permission | Succeeded | Deny | Do not delete; typically returns HTTP 403 |
| Valid token, has delete permission, but D-201 belongs to another tenant | Succeeded | Deny by tenant scope | Do not delete; may return 404 to hide the object's existence |
| Valid token, has permission and right document | Succeeded | Permit if all mandatory conditions are satisfied | Execute and return response per API |

**Successful login does not generate a Permit decision.** Roles or permissions are inputs to authorization; the server must still examine the action, specific resource, tenant, owner, state, and context.

Deny is also not synonymous with any arbitrary business error. For example, rejecting a payment due to insufficient balance may be a business check, whereas rejecting because the caller is not authorized to approve the payment is authorization. Both checks can coexist and must be ordered so unauthorized information is not leaked.

## 3. Four Useful States of a Policy Decision

A simple permission-checking function often returns **true/false**. For systems with multiple policies, multiple data sources, and multiple enforcement points, the following model clarifies things better:

| Outcome of a Rule or PDP | Meaning | Handling at the Enforcement Point |
|---|---|---|
| **Permit** | An applicable policy allows the request under defined conditions | Execute only when this is the **final permitted decision** |
| **Deny** | An applicable policy denies the request | Block the action |
| **NotApplicable** | The rule under evaluation does not apply to this request | Continue evaluating or combining; do not treat as Permit |
| **Indeterminate** | Unable to evaluate due to missing data, lookup failure, policy error, or system error | Do not execute; handle per error policy and record the incident |

This is an **illustrative model** similar to how many policy systems represent outcomes; not every library uses the exact same four names or combining algorithms. Some systems represent deny as boolean false, while others explicitly distinguish reasons and decidability.

**It is crucial to distinguish a single rule's outcome from the final decision at the PEP.** For example:

- The rule "only a user with the Reviewer role may approve invoices" does not apply to the **invoice:read** action → **NotApplicable** for the approval rule.
- The rule "forbid cross-tenant access" detects that subject and resource have different tenants → explicit **Deny**.
- The rule "owner may read document" matches owner and permission → **Permit**.
- The policy engine cannot read sharing relationships because the data store failed → **Indeterminate**; do not guess that the caller has permission.

If ultimately no rule grants permission, the system should **deny by default**.

### 3.1. Explicit Deny and Deny by Default

**Explicit deny** occurs when a prohibition rule is triggered, for example:

> Deny reading any document belonging to another tenant, even if the subject has the Editor or Admin role in the current tenant.

**Default deny** occurs when no **matching Permit** is found under the chosen combining mechanism, for example:

> The user lacks the document:export permission; no rule grants export permission, so the request is blocked.

Both lead to **non-execution**, but their reasons and configurations differ.

| Scenario | Explicit Deny? | Valid Permit After Combining Policies? | Enforcement Decision |
|---|---|---|---|
| Subject is disabled | Yes | Even if another rule returns Permit, the deny rule can win | Deny |
| Subject has permission to read own order, reading their own order | No | Yes | Allow |
| Subject has no read permissions at all | Not necessarily | No | Default deny |
| Rule applies only to write action, request is read | No | Undetermined; must evaluate other rules | Do not treat NotApplicable as Permit |
| Error fetching tenant info from policy service | Undetermined | Outcome cannot be trusted | Do not execute; report appropriate error |

**Do not turn every rule-level NotApplicable into an explicit Deny before combining**, because an unrelated rule could then block all Permits from other rules under deny-overrides. Instead, distinguish **not applicable at the rule** from **not permitted at the final enforcement point**.

## 4. Deny in the System Decision Flow

A protected API typically includes these components:

- **PEP (Policy Enforcement Point):** The enforcement point that blocks or allows the action, usually an API handler, service, gateway, or data access layer.
- **PDP (Policy Decision Point):** The component computing the permission decision from policy, subject, action, resource, and context; can be a function inside a service or a policy engine.
- **Policy and attribute sources:** Permissions/roles, tenant memberships, owners, sharing relationships, resource state, and policy versions.
- **Audit:** Records the decision trail, reason, and context necessary for inspection.

~~~mermaid
flowchart TD
    A["Client calls protected API"] --> B{"Authentication valid?"}
    B -- "No" --> C["401 / appropriate auth challenge"]
    B -- "Yes" --> D["Build principal from trusted data"]
    D --> E["Identify action, resource, tenant, context"]
    E --> F["PDP evaluates and combines policies"]
    F --> G{"Final outcome?"}
    G -- "Permit" --> H["PEP allows action execution"]
    G -- "Deny" --> I["PEP blocks: typically 403, possibly 404"]
    G -- "NotApplicable" --> J["PEP denies by default"]
    G -- "Indeterminate" --> K["PEP blocks and returns controlled error"]
    H --> L["Read/write in proper scope, write audit"]
    I --> M["Write appropriate denial audit"]
    J --> M
    K --> M
~~~

The PEP's goal is to uphold one invariant:

> **Execute only when the final authorization decision is a valid Permit.**

If the authorization check returns Deny, NotApplicable, or Indeterminate, the request must not reach code that reads sensitive data or performs mutations. In a multi-tier API, each boundary may require its own PEP; frontend checks only support UX and cannot replace server-side checks.

## 5. Decision Combining Rules: When Allow and Deny Conflict

Suppose the system has three rules for document D-101:

1. **Rule A:** Editors may edit documents in their tenant.
2. **Rule B:** Approved documents must not be edited.
3. **Rule C:** Tenant admins have permission to manage documents.

An Editor who is also a tenant Admin tries to edit an approved document. If Rules A and C return Permit while Rule B returns Deny, the system must use a **clearly specified combining strategy**.

| Strategy | Idea | Typical Impact | Notes |
|---|---|---|---|
| **Deny-overrides** | An applicable Deny takes priority over Permit | Rule forbidding editing approved documents blocks Editor/Admin permission | Suitable for mandatory security constraints; handle Indeterminate carefully |
| **Permit-overrides** | An applicable Permit takes priority over Deny | One Permit branch can override a deny branch | Use only when semantics and exceptions are intentional |
| **First-applicable** | Takes the result of the first matching rule in order | If Admin rule comes before deny rule, it may Permit | Configuration ordering becomes a sensitive part of policy |
| **Only-one-applicable** | Accepts only when exactly one rule applies | Multiple matching rules can cause errors/conflicts | Helps detect overlapping policies if designed that way |

Algorithm names and details depend on the policy engine. Do not assume every library applies deny-overrides by default. Read and test the actual combining rules.

### 5.1. Deny-Overrides Does Not Replace Policy Design

Deny-overrides helps preserve mandatory boundaries such as **tenant**, **locked account**, and **restricted resource**. However, writing a rule "Deny if missing Reviewer role" and applying it to every action could accidentally block read actions permitted by other rules.

A better modeling approach is:

- Rules evaluate **only the exact target/action** and return **NotApplicable** when out of scope.
- Conditions that must never be bypassed, such as prohibiting cross-tenant access, return an explicit **Deny** when triggered.
- Grant rules return **Permit** when permission conditions are satisfied; if not matched, they typically return **NotApplicable**.
- At the final stage, if there is no valid Permit, the PEP enforces **deny by default**.

### 5.2. Error Outcomes in Combining Strategies

A strict engine may distinguish multiple forms of Indeterminate depending on whether the outcome could have been Permit or Deny. The example in this lesson chooses a conservative rule:

1. If there is a certain, valid **explicit Deny**, the decision is Deny.
2. If there is no Deny yet but there is an **Indeterminate**, another Permit cannot be trusted as safe enough → do not execute.
3. If there is no error or Deny and there is a **Permit**, allow.
4. If all are **NotApplicable**, deny by default.

This is **an illustrative design choice**, not a complete implementation of every standard algorithm. The key rule is **never promote an authorization evaluation error into granted access**.

## 6. Deny from RBAC, ABAC, Object-Level Permissions, and Tenant

Denies can arise from multiple sources:

| Condition Source | Example | Meaning |
|---|---|---|
| **RBAC** | User lacks document:delete permission | No grant; default deny if no other permission exists |
| **Account/workload state** | Principal is disabled/suspended | Explicit Deny by safety condition |
| **ABAC** | Document is approved, action is edit | Explicit Deny due to resource state |
| **Object-level authorization** | User can only read documents they own, but document belongs to someone else | No Permit; may be Deny from ownership rule |
| **Tenant scope** | T-ALPHA principal requests T-BETA resource | Explicit Deny and hide tenant scope per policy |
| **Relationships** | User was removed from project or shared group | Lost grant relationship; deny |
| **Security context** | Sensitive operation lacks additional authentication step required by policy | Deny until condition is met |
| **Separation of duties** | Request creator is forbidden from approving their own request | Explicit Deny even if the person holds the Approver role |

**Example of two independent conditions:** An Admin of T-ALPHA has the **invoice:read:tenant** permission in T-ALPHA but tries to read I-900 of T-BETA. Having the permission is a functional Permit signal; the tenant boundary must still Deny. Only identities with system-wide permissions explicitly granted under a separate policy can be considered for cross-tenant cases.

**Example combining ABAC:** An is allowed to edit documents she owns, but the document is in the **approved** state. The owner-based grant rule cannot override the state-based Deny rule if policy requires locking edits after approval.

**Example of SoD (separation of duties):** An invoice creator holds the Approver role but is forbidden from approving their own invoice. This is a specific Deny rule on the relationship between principal and resource, preventing privilege abuse due to conflict of interest.

## 7. Designing Clear Denies: Conditions, Scope, Reason

A good Deny rule should specify at least:

- **Target:** Which resource/action types does it apply to? E.g., document:update, invoice:approve.
- **Conditions:** What data triggers the Deny? E.g., different tenant, approved state, owner equals approver.
- **Attribute sources:** Where do TenantId, role, state, owner, and relationships come from? Are they trusted?
- **Precedence:** Does the Deny override other Permits?
- **Stable reason codes:** E.g., TENANT_MISMATCH, SUBJECT_DISABLED, DOCUMENT_LOCKED, SEGREGATION_OF_DUTIES.
- **Response details:** Can the reason be disclosed to the caller, or only logged to internal audit?
- **Policy owner and version:** Who approves changes, which tests protect it, and how to roll back when needed?

Do not write overly broad policies like "Deny if not Admin" and apply them to regular user read tasks. Rules must scope accurately to action and resource; out-of-scope requests should return NotApplicable at the rule level.

### 7.1. Deny on Child Resources and Inherited Permissions

If a project allows members to read most documents, but document D-SECRET has a restricted policy, it must be defined **whether the document-level rule blocks permissions inherited from the project**.

~~~mermaid
flowchart TD
    T["Tenant T-ALPHA"] --> P["Project P-10: members have read permission"]
    P --> D1["Document D-101: internal"]
    P --> D2["Document D-SECRET: restricted"]
    D1 --> A["Permit if policy and membership match"]
    D2 --> B["Deny if lacking appropriate clearance"]
~~~

A parent-level grant does not implicitly bypass child-level Denies. Policy must define how they combine, especially for confidential documents, personal data, or locked workflows.

## 8. TypeScript Example: Explicit Deny, NotApplicable, and Default Deny

The following example describes a read-only document API. Principal data is constructed by authentication middleware, while documents are fetched from a trusted data store.

**Assumed policy:**

- The principal must be active; the document must belong to the same tenant and must not be blocked by access policy.
- For **restricted** documents, the additional **document:read:restricted** permission is required.
- Permit may be granted when the principal has **document:read:tenant**, or has **document:read:own** and is the owner.
- Without a Permit, the PEP denies by default.
- If the policy cannot be evaluated, the PEP returns no data.

~~~ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Decision = {
  effect: Effect;
  reason: string; // Reason code for audit, not necessarily returned to client
};

type Principal = {
  userId: string;
  activeTenantId: string; // Membership already verified by server
  enabled: boolean;
  permissions: ReadonlySet<string>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  title: string;
  visibility: "internal" | "restricted";
  blocked: boolean;
};

const result = (effect: Effect, reason: string): Decision => ({
  effect,
  reason,
});

function denyIfDisabled(s: Principal): Decision {
  return s.enabled
    ? result("NotApplicable", "SUBJECT_ACTIVE")
    : result("Deny", "SUBJECT_DISABLED");
}

function denyIfWrongTenant(s: Principal, d: Document): Decision {
  return s.activeTenantId === d.tenantId
    ? result("NotApplicable", "TENANT_MATCH")
    : result("Deny", "TENANT_MISMATCH");
}

function denyIfBlocked(d: Document): Decision {
  return d.blocked
    ? result("Deny", "DOCUMENT_BLOCKED")
    : result("NotApplicable", "DOCUMENT_NOT_BLOCKED");
}

function denyIfRestrictedWithoutPermission(
  s: Principal,
  d: Document
): Decision {
  if (
    d.visibility === "restricted" &&
    !s.permissions.has("document:read:restricted")
  ) {
    return result("Deny", "RESTRICTED_CLEARANCE_REQUIRED");
  }
  return result("NotApplicable", "NO_RESTRICTION_VIOLATION");
}

function permitTenantRead(s: Principal): Decision {
  return s.permissions.has("document:read:tenant")
    ? result("Permit", "TENANT_READ_GRANTED")
    : result("NotApplicable", "NO_TENANT_READ_GRANT");
}

function permitOwnerRead(s: Principal, d: Document): Decision {
  if (
    s.permissions.has("document:read:own") &&
    s.userId === d.ownerId
  ) {
    return result("Permit", "OWNER_READ_GRANTED");
  }
  return result("NotApplicable", "NO_OWNER_READ_GRANT");
}

function combineDenyOverrides(decisions: Decision[]): Decision {
  // An applicable explicit Deny beats any Permit.
  const denied = decisions.find((d) => d.effect === "Deny");
  if (denied) return denied;

  // Do not let permission evaluation errors become Permit.
  const unknown = decisions.find((d) => d.effect === "Indeterminate");
  if (unknown) return unknown;

  const permitted = decisions.find((d) => d.effect === "Permit");
  if (permitted) return permitted;

  // No granting rule: Deny by default at PEP.
  return result("NotApplicable", "NO_APPLICABLE_GRANT");
}

function decideDocumentRead(s: Principal, d: Document): Decision {
  try {
    return combineDenyOverrides([
      denyIfDisabled(s),
      denyIfWrongTenant(s, d),
      denyIfBlocked(d),
      denyIfRestrictedWithoutPermission(s, d),
      permitTenantRead(s),
      permitOwnerRead(s, d),
    ]);
  } catch {
    // Do not leak internal errors to caller.
    return result("Indeterminate", "POLICY_EVALUATION_ERROR");
  }
}

app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  const subject = req.principal as Principal;

  // Constrain tenant directly in the query using the verified principal.
  const doc = await documents.findByIdAndTenant(
    req.params.id,
    subject.activeTenantId
  );
  if (!doc) return res.sendStatus(404);

  const decision = decideDocumentRead(subject, doc);
  auditDecision({
    actorId: subject.userId,
    action: "document:read",
    documentId: doc.id,
    tenantId: doc.tenantId,
    effect: decision.effect,
    reason: decision.reason,
  });

  if (decision.effect === "Indeterminate") {
    // Block access while distinguishing infrastructure failure for operations.
    return res.status(503).json({ code: "ACCESS_CHECK_UNAVAILABLE" });
  }

  if (decision.effect !== "Permit") {
    return res.status(403).json({ code: "ACCESS_DENIED" });
  }

  // Expose only permitted data and fields.
  return res.json({ id: doc.id, title: doc.title });
});
~~~

**Code scope:** This illustrates Deny decisions, not a complete authentication middleware or error-handling/audit-logging system. In a real deployment, verify the source and integrity of the principal, verify tenant membership, enforce response field restrictions, protect audit logs, and clearly define error policies when the database/policy service is unavailable.

### 8.1. The Same Permit Can Still Be Denied

Suppose An has the **document:read:tenant** permission and document D-101 belongs to An's tenant:

| Attribute | Granting Rule | Prohibiting Rule | Decision |
|---|---|---|---|
| Internal document, An active | TENANT_READ_GRANTED (Permit) | None | Permit |
| Restricted document, An lacks clearance | TENANT_READ_GRANTED (Permit) | RESTRICTED_CLEARANCE_REQUIRED (Deny) | Deny |
| An is disabled | TENANT_READ_GRANTED (Permit) | SUBJECT_DISABLED (Deny) | Deny |
| Document blocked | TENANT_READ_GRANTED (Permit) | DOCUMENT_BLOCKED (Deny) | Deny |
| Document from another tenant | TENANT_READ_GRANTED (Permit) | TENANT_MISMATCH (Deny) | Deny |

The example API already scopes the query by tenant, so cross-tenant cases usually stop at **404** before calling the PDP. **decideDocumentRead** still retains the tenant check so the policy is not accidentally bypassed if called from another access path.

### 8.2. Do Not Interpret a Rule's NotApplicable as Granted Access

If An has neither **document:read:tenant** nor **document:read:own**, both grant rules return NotApplicable. Having no other explicit Deny still does not allow An to read: the combiner returns **NotApplicable / NO_APPLICABLE_GRANT**, and the PEP sees a non-Permit outcome and denies.

This state can be converted into a final **Deny** inside the PDP, provided the **no matching grant** reason is preserved for auditing and policy analysis.

### 8.3. Check Every Action and Every Access Path

A **document:read** policy does not automatically grant **document:update**, **document:delete**, or **document:export**. APIs for editing, deleting, sharing, exporting, and bulk actions require policies matching their specific actions, even if the user passed the read check.

If a document can be accessed via REST, GraphQL, background jobs, or direct storage, those access points must be controlled consistently. A PEP on the frontend or on the list API is not sufficient to protect detail endpoints.

## 9. HTTP 401, 403, 404, and Indeterminate Permission Errors

PDP outcomes and HTTP status codes **are not a mandatory one-to-one mapping**. APIs also have policies for authentication, information-disclosure prevention, and error handling.

| Situation | Security Decision | Common API Response |
|---|---|---|
| Missing or invalid auth token for an API requiring identity | Unauthenticated | **401 Unauthorized** |
| Authenticated, but lacks permission, locked, or policy Deny | Block execution | **403 Forbidden** |
| Resource does not exist or lies outside the disclosed tenant/scope | Return no resource info | **404 Not Found** |
| No granting policy (default deny) | Block execution | Usually **403**, may be **404** under existence-hiding policy |
| PDP or policy data fails, unable to determine permission | Block execution; log incident | May be **503 Service Unavailable** or **500**, depending on cause and API contract |

Notes:

- The name **401 Unauthorized** is misleading: this code is used when authentication is required or credentials are invalid; an HTTP-compliant 401 response must include an appropriate authentication challenge in **WWW-Authenticate**.
- **403** expresses refusal of the request; the client may be properly logged in yet lack permission.
- Using **404** instead of **403** for private resources can limit probing for resource existence, provided response behavior is consistent; do not let error messages, response timing, or metadata leak IDs.
- **Indeterminate** caused by infrastructure failure should not silently become Permit. Returning 503 while still blocking access helps clients distinguish temporary errors from permission denial, if the API contract permits.
- An API may use other business responses for cases outside authorization; the invariant remains **never return data or mutate resources without a valid Permit**.

Do not put internal causes such as "document D-201 belongs to customer X's T-BETA" in a response to a T-ALPHA user. Detailed reason codes can be recorded in protected audit logs while returning a generic message externally.

## 10. Deny When Attributes Are Missing or the Policy System Fails

A dangerous mistake is "keeping the application running" by skipping permission checks when the policy service times out. That turns an availability issue into an access vulnerability.

Several cases:

| Fact/Error | Safe Decision | Point to Clarify |
|---|---|---|
| Cannot load latest role/membership | Do not allow if permission basis is missing | Is there a formally designed fallback mechanism? |
| Unknown resource tenantId | Do not assume same-tenant | Check data source and report appropriate error |
| Share relationship query fails | Do not treat as "shared" | May use still-valid cached permissions under a very explicit policy |
| PDP timeout | Block action requiring policy | Logs/metrics for operations, controlled error response |
| Misconfigured policy, parse error | Block by fail closed | Requires tests/linting, review, and policy rollback |
| Resource changes state during processing | Evaluate conditions at time of application | Use transactions/conditional updates on write |

**Fail closed** means that when permission is uncertain, the system **does not perform the protected action**. This does not mean every outage must return HTTP 403. An intentional Deny must be distinguished from a policy error so operations can detect incidents and support proper retries.

### 10.1. Stale Permissions in Cache

A cached Permit decision can become invalid when:

- The user's permission is revoked or they leave the tenant.
- Document ownership is transferred to someone else.
- The document transitions to restricted/approved state.
- A new Deny policy takes effect.
- The access token remains valid even though the related grant was revoked.

If AuthZ outcomes are cached, the cache key must account for **principal, action, resource, tenant/context, version, or an appropriate TTL**, along with an invalidation strategy. A cached Permit cannot be trusted if the conditions underlying that Permit have changed beyond acceptable risk limits.

Do not cache decisions based on **URL alone** and share them across users/tenants. Deny caches also need TTLs and refresh mechanisms to avoid prolonged false denials right after a user is granted access.

### 10.2. TOCTOU: Permissions at Check Time and Execution Time

An API checks "An is owner, document is draft" and then waits through long processing before updating. Meanwhile, the document could be transferred to another owner or approved. The initial Permit decision no longer describes the state at write time.

For data-mutating actions, critical conditions should be enforced inside a **transaction** or a conditional write statement. Example:

~~~sql
-- Functional permission document:update already checked at application layer.
-- Statement also locks object/tenant/status conditions on write.
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND owner_id = :principal_user_id
  AND status = 'draft'
  AND version = :expected_version;
~~~

If the updated row count is 0, do not report success; handle it as a condition no longer met, version conflict, or resource not found per response policy. If there is a grant allowing an Editor to edit non-owned documents, design the corresponding permission path while preserving mandatory Deny conditions.

## 11. Deny Must Be Applied at Every Enforcement Point

A Deny rule in a service does not help if there is a path bypassing that service. Cases to examine:

- Detail API blocks non-owners, but list/search API returns all documents.
- REST endpoint blocks deletion, while another GraphQL mutation deletes without checking permissions.
- Backend blocks CSV export, while a worker uses overly broad DB credentials and exports directly from an unverified job.
- UI hides the approve button, yet a direct HTTP request still approves the invoice.
- Tenant filter exists only in one query; COUNT, export, or cache endpoints use multi-tenant data.

Read/write access paths must have a PEP or equivalent control with identical Deny semantics. For **collections**, filter items by permission before returning data, counting, paginating, generating facets, exporting files, or performing bulk actions.

**Workload permissions** must also be checked. A service account with a valid token is not automatically allowed to process every job or every tenant. Tasks running on behalf of a user must verify both workload identity and the server-controlled job/delegation scope.

## 12. Deny Responses, Audit, and Privacy

A system may need to explain Deny decisions to operations teams while avoiding information disclosure to the caller.

**Typically useful internal audit fields:**

| Field | Example | Purpose |
|---|---|---|
| actorType, principalId | user, U-17 | Who made the request |
| action | document:update | Controlled action |
| resourceType, resourceId | Document, D-201 | Target resource |
| tenantId | T-ALPHA | Verified tenant scope |
| decision | Deny | Final outcome |
| reasonCode | TENANT_MISMATCH | Internal decision explanation |
| policyId, policyVersion | doc-policy, v9 | Trace policy version |
| requestId, timestamp | req-4e7, system timestamp | Correlate traces and investigations |

Audit example:

~~~json
{
  "actorType": "user",
  "principalId": "U-17",
  "action": "document:update",
  "resourceType": "Document",
  "resourceId": "D-201",
  "tenantId": "T-ALPHA",
  "decision": "Deny",
  "reasonCode": "TENANT_MISMATCH",
  "policyId": "document-policy",
  "policyVersion": "v9",
  "requestId": "req-4e7"
}
~~~

Example response to caller:

~~~json
{
  "code": "ACCESS_DENIED",
  "message": "You do not have permission to perform this operation."
}
~~~

Where resource existence must be concealed, do not accidentally include another resourceId/tenant in public reasons. Audit logs may store necessary references but must restrict access, retention, and contents. **Never log passwords, access tokens, client secrets, private keys, or unnecessary sensitive data.**

### 12.1. Auditing a Deny Is Not a Substitute Control

If a "Deny" log is written successfully yet the server still executes the UPDATE statement, the system still has a critical vulnerability. Testing must observe **decision, response, returned data, and actual side effects**.

In distributed systems, audit events may be sent asynchronously; reliability and event protection must be considered. If an operation strictly requires auditing by policy, explicitly describe and implement behavior when auditing is unavailable.

### 12.2. Monitoring Anomalous Denies

Deny metrics by policy/action/tenant can indicate:

- Attempts to enumerate IDs or mass-access resources owned by others.
- Clients using stale roles/permissions.
- Policy changes causing widespread unintended denials.
- Services failing to retrieve tenant memberships.
- Policy engine incidents leading to increased Indeterminate outcomes.

However, a spike in Denies does not automatically prove an attack. Correlate with product changes, policy updates, user activity, and system errors.

## 13. Managing the Lifecycle of Deny Policies

Deny rules are sensitive because they can block legitimate business workflows or, if omitted, open unauthorized access paths. A sound change process includes:

1. **State protection goals:** Which resources, actions, tenants, and conditions must be blocked? Are there legitimate exceptions?
2. **Define clear target/action:** Avoid rules accidentally catching unrelated APIs.
3. **Choose combining strategy:** Make clear which grants a Deny overrides, and behavior on NotApplicable/Indeterminate.
4. **Impact analysis:** Analyze active roles and access paths; build a before/after Permit/Deny table.
5. **Write tests:** Include valid users, unauthorized users, same/cross-tenant, resource states, policy conflicts, and system failures.
6. **Versioned rollout:** Record policyId, version, approver, effective time, and rollback capability to a safe version.
7. **Monitor:** Watch Deny rates, Indeterminate rates, API responses, and blocked operations to catch discrepancies.

"Deny by default" should be preserved during policy version transitions. A new policy missing grant rules must never become "Permit all" to avoid disruption.

With **dry-run/shadow evaluation**, decisions of a new policy can be computed and compared against the active policy, but **never let shadow evaluation results grant access on their own**. Expected Permit → Deny or Deny → Permit shifts should be reviewed by responsible owners.

## 14. Common Deny Design Mistakes

### Mistake 1: Treating No Deny as Permit

~~~ts
// WRONG: No prohibiting rule matched, so allow,
// even though no rule actually granted the action.
if (!matchesAnyDenyPolicy(request)) {
  return performSensitiveAction();
}
~~~

Require a valid Permit after evaluating relevant policies, or an explicit policy allowing the action. By default, insufficient basis means deny.

### Mistake 2: Letting an Admin Role's Permit Override Every Boundary

~~~ts
// WRONG: The "admin" role is applied system-wide unconditionally.
if (subject.role === "admin") return "Permit";
if (subject.tenantId !== resource.tenantId) return "Deny";
~~~

Admin privileges are typically scoped to a **project/tenant**. Rules forbidding cross-tenant access and mandatory conditions must be protected by explicit ordering or combining mechanisms.

### Mistake 3: Ignoring Policy Service Errors

~~~ts
// WRONG: Fail open when the authorization service is unavailable.
try {
  return await policyService.check(subject, action, resource);
} catch {
  return true;
}
~~~

When permission cannot be determined, do not execute the sensitive action. Choose to return an error to the client and log appropriately so it does not look like the user permanently lost access.

### Mistake 4: Trusting Client-Sent Role or TenantId

Clients send **X-Role: admin**, **X-Tenant-ID: T-BETA**, or tamper with **ownerId** in payloads. These values are not proof of authorization. Principal, membership, owner, and resource state must be verified from trusted sources before policy evaluation.

### Mistake 5: Deny in the UI Without Server Enforcement

Hiding the "Delete" button makes the UI cleaner, yet users can still send direct requests to the API. The PEP must live where data is actually read or mutated; the client only uses permission results to tailor UX.

### Mistake 6: Adding a Deny Rule Without a Target

A rule intended for **invoice:approve** accidentally applies to **invoice:read** or all resources due to a missing target. Many legitimate actions get blocked. Properly separate true NotApplicable from explicit Deny.

### Mistake 7: Leaking Data via Denial Messages

A response like "You cannot read order 812 because it belongs to customer XYZ" leaks information about an object the caller is not allowed to know about. Use consistent responses, limit public details, and record needed info in protected audits.

### Mistake 8: Correct Deny Decision Yet Side Effects Still Occur

The API deletes the document first and checks permission afterward, or checks first yet still enqueues an unauthorized export job. Checks must occur before side effects and, where needed, be protected by transactions/current-state conditions.

## 15. Deny Decision Test Matrix

Suppose the system has documents D-101 (owner U-17, tenant T-ALPHA, internal), D-102 (owner U-29, T-ALPHA, restricted), and D-201 (tenant T-BETA). An/U-17 holds **document:read:own**; the T-ALPHA administrator holds **document:read:tenant**, but no global permission. Some test cases adjust permissions to verify policy interactions.

| # | Scenario | Expected Result |
|---|---|---|
| 1 | No token calling an API requiring authentication | Not executed, typically returns 401 |
| 2 | Expired or invalid token | No trusted principal built, not executed |
| 3 | An reads D-101 she owns, internal | Permit |
| 4 | An reads D-102 owned by U-29, no read:tenant/share permission | Default Deny due to no grant |
| 5 | User has Editor role but lacks read permission | Default Deny |
| 6 | T-ALPHA Admin reads internal D-101 | Permit if policy grants read:tenant |
| 7 | T-ALPHA Admin tries to read D-201 in T-BETA | Deny; may respond 404 to hide existence |
| 8 | T-ALPHA Admin reads restricted D-102 without clearance | Explicit Deny beats Permit from read:tenant |
| 9 | T-ALPHA Admin also has read:restricted permission | Permit if other conditions are satisfied |
| 10 | Principal is disabled yet still holds role and permissions | Explicit Deny |
| 11 | Document is blocked, subject is owner | Explicit Deny beats ownership Permit |
| 12 | Rule unrelated to read action | NotApplicable at rule; does not block other Permits |
| 13 | No rule applies and no Permit | Deny by default at PEP |
| 14 | One Permit rule and one Deny rule both apply | Deny per chosen deny-overrides algorithm |
| 15 | Multiple Permit rules, no Deny or error | Permit per specified combining mechanism |
| 16 | Error fetching attribute needed for permission decision | Indeterminate, do not execute |
| 17 | PDP timeout while checking sensitive request | Fail closed; controlled error response |
| 18 | User loses permission after Permit cache entry was created | Cache must not keep allowing beyond designed validity contract |
| 19 | Resource changes state after check but before UPDATE | Conditional write/transaction prevents unauthorized update |
| 20 | Client sets tenantId/ownerId/role in header or body | Does not affect trusted principal/attributes |
| 21 | Detail API returns Deny, yet list/search endpoint returns resource | Tests must catch leakage through collections |
| 22 | Export/bulk API contains one unauthorized resource | Do not export/modify the unauthorized resource |
| 23 | GraphQL or worker bypasses permission-checking function | Detected and blocked at corresponding boundary |
| 24 | API returns Deny yet DB committed changes | Test fails; there must be no side effects |
| 25 | Deny on resource belonging to another tenant | Response does not reveal owner/tenant/out-of-scope info |
| 26 | Deny policy version change | Regression tests confirm expected Permit/Deny cases |
| 27 | Policy rule fails to parse on deploy | Does not fail open; operational error alerted |
| 28 | Audit log after a Deny | Contains appropriate actor, action, resource, tenant, reason, policyVersion; no token leakage |

Test cases should verify at least **PDP outcome, HTTP status code, response body, DB changes, generated files/exports/jobs, and audit logs**. Checking HTTP status codes alone misses "Deny yet still executed" bugs.

### 15.1. Decision-Based Test Patterns

~~~text
principal             action           resource    condition                expected
U-17                  document:read    D-101       owner, same tenant       Permit
U-17                  document:read    D-102       not owner, no grant      Deny (default)
admin-T-ALPHA         document:read    D-201       cross tenant            Deny
admin-T-ALPHA         document:read    D-102       restricted, no clear.   Deny (explicit)
disabled-admin        document:read    D-101       disabled                 Deny (explicit)
U-17                  document:delete  D-101       read permission only     Deny
unknown-policy-data   document:read    D-101       attribute lookup fails   Indeterminate -> block
~~~

When testing a rule function, the expectation may be **NotApplicable**. When testing an integration API, the external expectation is usually **inaccessible** after the PEP combines decisions; do not mix the two layers in assertions.

## 16. Scenario Exercise

A multi-tenant product defines these rules:

- **R1:** Allow users with the Manager role to read any invoice in the selected tenant.
- **R2:** Deny reading an invoice if invoice.tenantId differs from the principal's verified tenant.
- **R3:** Deny reading confidential invoices when the subject lacks clearance.
- **R4:** Allow the invoice owner to read their own invoice.

The system uses **first-applicable** in order R1 → R2 → R3 → R4. A Manager user in T-ALPHA requests to read a confidential invoice in T-BETA; R1 returns Permit immediately and R2/R3 are not evaluated.

**Questions:**

1. Why is this Permit decision incompatible with tenant isolation goals?
2. Is simply reordering R2/R3 ahead of R1 enough to safeguard all future policies?
3. What effect does deny-overrides have here, and what else is required?
4. If rule R2 cannot read the invoice's tenantId, how should the system behave?
5. What information should be returned to the client and what should be stored in audit?

**Suggested Answers:**

1. R1 grants access by role while ignoring tenant scope and confidentiality conditions; the final decision permits reading an out-of-scope resource.
2. Reordering may fix this specific case, yet remains dependent on future rules and configurations. Invariant boundaries must be specified and tested whenever policies change.
3. Deny-overrides ensures applicable deny rules beat Permit rules. Still, deny rules must target accurately, use trusted data, and errors must not become Permit.
4. Return Indeterminate or an equivalent error decision and **do not execute**; write logs, metrics, and appropriate error alerts.
5. The client receives a message that does not reveal out-of-scope tenants/documents (403 or 404 per policy). Internal audit stores principal, action, resource, tenant, reason, and policyVersion as appropriate.

## 17. Deny Decision Implementation Checklist

- [ ] Clearly separate AuthN (authentication) and AuthZ (authorization decisions).
- [ ] Resolve subject, action, resource, and context from trusted sources.
- [ ] Deny by default when no valid Permit exists.
- [ ] Define when explicit Deny is used; rules have clear target/action/resource.
- [ ] Distinguish NotApplicable and Indeterminate from Deny at each rule.
- [ ] Choose and test the policy combining algorithm.
- [ ] Enforce tenant, owner, relationship, and ABAC boundaries even for high-privilege roles.
- [ ] PEP executes actions only when the final decision is Permit.
- [ ] Never fail open when the policy engine or critical attributes fail.
- [ ] Account for revoked permissions, stale caches, and concurrent changes on data writes.
- [ ] Protect list/search/count/export/bulk and secondary access paths.
- [ ] Return consistent HTTP responses without leaking resource existence or info.
- [ ] Log audits with reason/policyVersion without logging credentials or confidential data.
- [ ] Test decisions and verify **no side effects** on Deny.
- [ ] Maintain versioning, reviews, and regression tests for policy changes.

## Key Takeaway

A **Deny decision** ensures unauthorized requests **cannot affect resources**. One rule may return **explicit Deny**, another may return **NotApplicable**, and the system may encounter **Indeterminate** when data is missing. At the enforcement point, **only a valid final Permit decision opens the path for execution**; all other cases must be blocked per defined policy. Across RBAC, ABAC, object-level permissions, and multi-tenancy, combine policies transparently, enforce on the server, respond without leaking, audit properly, and test both decisions and actual data outcomes.
