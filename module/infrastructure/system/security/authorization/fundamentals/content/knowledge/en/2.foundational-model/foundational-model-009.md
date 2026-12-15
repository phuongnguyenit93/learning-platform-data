# Deny in Authorization Models

A signed-in employee with the `editor` role attempts to edit a document belonging to another tenant. Their role carries the `document.update` permission, yet the request must still be **DENY** because the document lies outside their authorized scope.

**Deny** is the outcome of **refusing permission to perform an action on a resource within a specific context**. It is a core concept of authorization. Authentication only identifies who the caller is; an authenticated user can still be Denied for many actions or resources.

In the foundational model:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

For example: `authorize(Lan, "document.update", D-42, tenant=A)` can return `DENY` even though Lan is signed in and has permission to update other documents.

## 1. When Must a Request Be Denied?

An authorization decision must examine every dimension:

| Component | Meaning | Example Leading to Deny |
| --- | --- | --- |
| **Subject** | Who is requesting? | Lan's membership has been disabled |
| **Action** | What does the caller want to do? | A `viewer` role requests `document.publish` |
| **Resource** | Which object does the action target? | D-42 belongs to tenant B, whereas Lan belongs only to tenant A |
| **Context** | Which dynamic conditions govern access? | The document is marked `locked` and policy forbids updates |

Deny does not mean the account is completely locked out. A person can receive `ALLOW` for `document.read` while simultaneously receiving `DENY` for `document.update` or `document.export` on the very same document.

A Deny decision must be grounded in **actual permissions and context**, not whether the UI displays an action button. Hiding buttons helps UX only; the server must still deny direct API calls.

## 2. Explicit Deny, Implicit Deny, and Evaluation Errors

In practice, it is important to distinguish between **an explicit prohibition rule**, **not being granted access**, and **being unable to evaluate policy**.

| Scenario | Description | Example | Outcome at Enforcement Point |
| --- | --- | --- | --- |
| **Explicit Deny** | A policy matches the request and actively forbids the action | Tenant forbids `document.export` for `restricted` documents | DENY |
| **Implicit Deny** | No rule grants permission | `viewer` role can only read, not publish | DENY |
| **Missing facts / Indeterminate** | Unable to fetch role, tenant, state, or policy service fails | Cannot load membership from trusted source | Do not execute action; return appropriate error and log incident |

Two critical principles:

- **Deny by default:** an action executes only when backed by a valid grant basis. Failing to match an `ALLOW` condition is never treated as allow.
- **Fail closed:** if authorization cannot be evaluated, never “temporarily allow” to preserve availability. Refusing to execute on error does not force the system to claim the user lacks permission; the server can return a temporary error status reflecting unavailability.

Some policy engines use richer internal outcomes than `ALLOW | DENY`, such as `Permit`, `Deny`, `NotApplicable` (no policy applies), and `Indeterminate` (cannot compute outcome). Business APIs can reduce execution gating to **proceed only when the final decision is ALLOW**; however, logs and monitoring should distinguish these causes for proper response.

### Example: Absence of Permission vs. Prohibition Rule

Suppose a policy grants `document.update` to `editor`, while `viewer` has only `document.read`.

- An, a `viewer`, calls `document.update`: **implicit Deny** due to missing update permission.
- Bình, an `editor`, updates a locked document: **explicit Deny** if policy states `locked = true` blocks updates.
- Cường, an `editor`, updates D-42 in another tenant: **Deny** due to tenant-isolation rules.
- The membership service fails so Cường's tenant membership is unknown: **not ALLOW**, log evaluation failure, and handle fail closed.

The first three cases might all show “unable to perform action”, yet their technical causes and fixes differ.

## 3. Deny by Default First, Conditional Allow Second

A common mistake is writing code along the lines of: “if no prohibition is found, let it through”. This is especially dangerous when adding new actions or endpoints, as a branch lacking policy configuration can accidentally expose access.

A safer model:

```text
decision = DENY

if evaluation data is complete
   AND subject holds permission for action
   AND resource is within subject's permitted scope
   AND all mandatory policy conditions are valid
   AND no higher-priority deny rule exists:
       decision = ALLOW

execute action only when decision == ALLOW
```

Example document permissions by role:

| Action | viewer | editor | admin |
| --- | :---: | :---: | :---: |
| `document.read` | ALLOW | ALLOW | ALLOW |
| `document.update` | DENY | ALLOW | ALLOW |
| `document.publish` | DENY | DENY | ALLOW |
| `document.export` | DENY | DENY | ALLOW |

This is only **baseline RBAC**. Reaching a final decision also requires attribute conditions (**ABAC**), object-level checks, and tenant boundaries:

1. The member must be `active` with a valid membership in the document's tenant.
2. `document.update` is forbidden if `document.locked = true`.
3. `document.export` is forbidden if `document.classification = restricted`, even for admins, unless a dedicated exception policy exists.
4. `document.publish` is allowed only from draft state if required by policy.

Thus `admin` does not mean bypassing every condition. An admin of tenant A does not automatically hold rights over tenant B documents. If a product needs cross-tenant support privileges, that must be a distinct, narrowly scoped, audited, and explicitly granted action or policy.

## 4. Deny When Combining Multiple Policies

When RBAC, ABAC, sharing grants, and tenant policies interact, the system needs a **policy combining algorithm**. Without one defined upfront, multiple matching policies can produce conflicting results.

A conservative option is **Deny overrides**: if any mandatory Deny rule applies, Deny takes precedence over Permit from other rules.

| RBAC Permission | Tenant Boundary | Additional Blocking Policy | Final Decision |
| --- | --- | --- | --- |
| ALLOW | Pass | None | **ALLOW** |
| ALLOW | Fail | None | **DENY** |
| ALLOW | Pass | DENY due to `locked` | **DENY** |
| No matching permission | Pass | None | **DENY** |
| ALLOW | Indeterminate | None | **Do not execute** |

Combining rules depend on the system and policy engine. Not all platforms prioritize Deny automatically, so **explicitly define and test precedence**. For mandatory boundaries like tenant isolation, treat tenant matching as a prerequisite for any ALLOW rather than relying on another rule to veto later.

```mermaid
flowchart TD
    A["Request: subject, action, resource, context"] --> B{"Authentication and policy data complete?"}
    B -- "No" --> X["Do not execute"]
    B -- "Yes" --> C{"Valid membership, matching tenant?"}
    C -- "No" --> D["DENY"]
    C -- "Yes" --> E{"Permission matches action?"}
    E -- "No" --> D
    E -- "Yes" --> F{"Mandatory blocking policy applies?"}
    F -- "Yes" --> D
    F -- "No" --> G["ALLOW"]
```

The diagram depicts a common design *strategy*. Production systems may also check object-level sharing, time, location, approval state, data classification, or export quotas.

## 5. Implementation Example in TypeScript

Consider a multi-tenant document service. The server has already verified the token and fetched membership from trusted storage. For clarity, the policy function below takes pre-loaded data; clients must **never** supply `role`, `tenantId`, `locked`, or `classification` as authorization grounds.

```ts
type Action =
  | "document.read"
  | "document.update"
  | "document.publish"
  | "document.export";

type Role = "viewer" | "editor" | "admin";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  state: "active" | "suspended";
};

type DocumentResource = {
  id: string;
  tenantId: string;
  state: "draft" | "published" | "archived";
  locked: boolean;
  classification: "internal" | "restricted";
};

type Decision = {
  effect: "ALLOW" | "DENY";
  reason: string;
};

const grants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.update"]),
  admin: new Set([
    "document.read",
    "document.update",
    "document.publish",
    "document.export",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorize(
  membership: Membership | null,
  action: Action,
  document: DocumentResource | null,
): Decision {
  if (!membership || membership.state !== "active") {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (!document) return deny("RESOURCE_UNAVAILABLE");

  // Mandatory tenant boundary, even for admin.
  if (membership.tenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }

  // No matching ALLOW grant => implicit Deny.
  if (!grants[membership.role].has(action)) {
    return deny("ACTION_NOT_GRANTED");
  }

  // Additional blocking rules apply even to the admin role.
  if (action === "document.update" && document.locked) {
    return deny("DOCUMENT_LOCKED");
  }
  if (action === "document.export" &&
      document.classification === "restricted") {
    return deny("EXPORT_RESTRICTED");
  }
  if (action === "document.publish" && document.state !== "draft") {
    return deny("PUBLISH_NOT_PERMITTED_IN_STATE");
  }
  if (action !== "document.read" && document.state === "archived") {
    return deny("DOCUMENT_ARCHIVED");
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

Sample outputs:

```text
editor A + document.update D-10 (tenant A, unlocked) -> ALLOW
viewer A + document.update D-10                 -> DENY (ACTION_NOT_GRANTED)
admin  A + document.export D-11 (restricted)     -> DENY (EXPORT_RESTRICTED)
admin  A + document.read D-12 (tenant B)         -> DENY (TENANT_MISMATCH)
editor A + document.update D-13 (locked)         -> DENY (DOCUMENT_LOCKED)
admin  A + document.publish D-14 (published)     -> DENY (PUBLISH_NOT_PERMITTED_IN_STATE)
```

In this example, `membership` and `document` are passed into the function; network errors while loading them must be handled **outside** the function and never converted into default objects with broader privileges. The `Action` type is a closed union here, but a real API must also reject unknown actions or invalid inputs as **non-permitted**.

In complex systems, a policy layer may return `INDETERMINATE` instead of collapsing everything to `DENY`. The core rule remains unchanged: **only a valid ALLOW passes the enforcement point**.

## 6. Enforcing Deny on the Server and API Responses

The `authorize` function only produces a **decision**. Protection is complete only when endpoints, handlers, jobs, or services invoke it **before the controlled action**.

Example document update flow:

```text
1. Authenticate caller from valid session/token.
2. Fetch caller's membership in the requested tenant.
3. Load document from trusted data store, scoped by tenant.
4. Evaluate authorize(membership, "document.update", document).
5. If not ALLOW: stop, do not write data.
6. If ALLOW: validate input data and perform safe update.
7. Record appropriate audit trail.
```

Never run `UPDATE` first and check permissions afterward, or assume the frontend checked sufficiently. For bulk APIs, authorization decisions must cover **each individual resource**; never infer that permission on one item grants updating the whole batch.

When querying lists, the server must filter data at the query layer to prevent leaking records, counts, or metadata from other tenants. For data that can change between check and write, use transactions or conditional statements to prevent *time-of-check/time-of-use* bugs. For instance, after verifying `locked = false`, the update operation must prevent writing if the document was locked in the meantime.

### How Does Deny Differ from HTTP 401, 403, and 404?

**Deny is an authorization decision; HTTP status codes are how an API responds.** They should not be used interchangeably.

| Scenario | Common Response | Note |
| --- | --- | --- |
| Unauthenticated or invalid token | `401 Unauthorized` | Insufficient trusted identity to evaluate user permissions |
| Authenticated but lacks permission for action | `403 Forbidden` | Action not executed |
| Resource does not exist or existence must not be revealed | `404 Not Found` | Can be chosen to avoid leaking IDs/resources |
| Unable to reach policy service | Typically a service error, e.g. `503 Service Unavailable` | Action not executed; log operational incident |
| Authorized, but input/business precondition is invalid | `400`, `409`, or contractual error | Distinguish authorization from validation and state-transition rules |

For example, when a user cannot view D-42, the application may return `404` instead of `403` to avoid confirming D-42 exists. Keep response policies consistent so neither error bodies nor response timing accidentally leak sensitive details.

## 7. Vulnerabilities Related to Deny

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Checking only `isAuthenticated` | Signed-in users execute actions beyond their permissions | Check action, resource, and context |
| Treating missing policy as ALLOW | New endpoints/actions become open by default | **Deny by default** |
| Allowing through when policy server fails | Privileges expand right when the system is unstable | **Fail closed** and report service error |
| Relying only on global roles | Tenant A admin accesses tenant B resources | Tenant-scoped memberships and object checks |
| Trusting `tenantId` and `role` from request | Clients spoof scope or role | Load permissions server-side, cross-check against resource |
| Checking permissions only in the UI | Direct REST/GraphQL calls bypass hidden buttons | Enforce at every server entry point |
| Guarding one API while forgetting bulk/export/job paths | Data leaks or mutates via side paths | Share unified policies and test all entry points |
| Reading data first, Denying after sending response | Information leaks via payloads, streams, or logs | Decide authorization before emitting data |
| Checking only at job start | Permissions revoked mid-job still run out of scope | Bound authorization lifetimes and re-evaluate when needed |

Denying properly at the API while letting the underlying data store operate under an overly broad account also deserves scrutiny: enforcing least privilege across layers (such as always scoping queries by `tenantId`, or Row-Level Security where appropriate) limits blast radius if an entry point misses a check.

## 8. Auditing and Testing Deny Decisions

A system with solid Deny enforcement must be **observable** without leaking sensitive data to callers.

Record appropriate fields in audit logs: `actorId`, `tenantId`, `action`, resource type and ID, `ALLOW/DENY` outcome, reason code, policy version, timestamp, and `correlationId`. Never log access tokens, passwords, or unnecessary private data. Client responses can return generic messages, while audit logs retain detailed reason codes for investigation.

Distinguish event types:

- **Expected denials**: missing role permission, wrong tenant, locked document.
- **Anomalies warranting investigation**: repeated attempts against another tenant's IDs, probing ungranted actions, repeated denied exports.
- **System failures**: inability to load policies, memberships, or required attributes; alert operations rather than conflating them with deliberate privilege-escalation attempts.

A minimal test matrix for `document.update`:

| Case | Subject / Resource | Expectation |
| --- | --- | --- |
| A | Active editor, matching tenant, unlocked document | ALLOW |
| B | Active viewer, matching tenant | DENY due to missing permission |
| C | Editor in matching tenant, suspended | DENY |
| D | Tenant A editor, tenant B document | DENY |
| E | Editor in matching tenant, locked document | DENY |
| F | Editor in matching tenant, archived document | DENY per example policy |
| G | Membership undetermined due to data error | Do not execute; return appropriate error |
| H | Editor sends update request with another document ID | Re-check permissions on the exact requested ID |
| I | Editor updates via bulk API, one record in wrong tenant | Unauthorized record is not updated |

Testing the policy function is necessary but insufficient. Test real endpoints, list queries, bulk operations, background workers, and concurrent permission or state changes. Especially verify that **on Deny, no data is disclosed, mutated, emitted as events, or triggers side effects**.

## 9. Practice Scenario

An enterprise reporting app enforces the following rules:

1. `analyst` holds `report.read` and `report.export` within their own tenant.
2. `manager` holds those permissions plus `report.approve`.
3. Data safety policy forbids **all** exports of reports with `classification = restricted`.
4. Tenant B reports cannot be accessed by memberships belonging only to tenant A.
5. When classification cannot be determined, the system must not execute the export.

Predict the outcome:

| Scenario | Decision |
| --- | --- |
| Analyst A exports `internal` report in A | **ALLOW**, provided no other blocking conditions apply |
| Manager A exports `restricted` report in A | **DENY** via explicit prohibit policy, even though role grants export |
| Manager A approves report in B | **DENY** due to tenant boundary |
| Analyst A approves report in A | **DENY** because action is not granted |
| Manager A exports report in A but classification is missing due to data error | **Do not execute**, report evaluation failure per fail closed |

**Open question:** If the business wants to let a special role export restricted reports under an approval workflow, what must change? Hint: design an **explicit exception rule**, with scope, approval conditions, and auditing; do not delete the general Deny condition or auto-allow based on a role named `super_admin`.

## Key Takeaways

**Deny is an intentional protective outcome** when a request fails to meet conditions for access. A Deny can stem from missing grants (implicit), explicit prohibition rules (explicit), or insufficient data to grant safely (fail closed). Design around **deny by default**, **ALLOW only once every mandatory condition is proven**, and enforce decisions server-side for the exact action, resource, tenant, and context. This is the foundation for preventing object-level escalation, cross-tenant breaches, and unguarded side paths.
