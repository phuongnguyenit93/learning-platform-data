# How Does Authentication Differ from Authorization?

In a system with login, **authentication** answers "who is making the request?", while **authorization** answers "is that subject permitted to perform this action on this resource, in the current context?". The two decisions are related yet independent: **logging in successfully does not mean having permission to access all data or features**.

This lesson places both concepts in the context of a service with users, roles, per-object permissions, and multiple tenants (organizations/customers sharing a platform). The goal is to know where to place server-side permission checks, determine which policy applies, and detect access vulnerabilities during testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the inputs, outputs, and responsibilities of authentication (AuthN) and authorization (AuthZ).
- Interpret an authorization decision using the four components **subject – action – resource – context**.
- Understand why role-based permissions (RBAC) are not enough to control data by owner or tenant; recognize when attributes (ABAC) and object relationships are needed.
- Place server-side permission checks for every operation; explain HTTP 401 and 403 responses and cases where 404 is used to avoid disclosing resource existence.
- Design test cases for horizontal access, function-level privilege escalation, and cross-tenant access.

## 2. Two Different Questions on the Same Request

Suppose An logs into an order management system and calls the API to view order number 812. The server needs to resolve two questions:

1. **AuthN – Is this really An's request?** The server verifies the login session or attached authentication credentials, then establishes a trusted identity for the request.
2. **AuthZ – Is An allowed to read order 812?** The server checks read permissions, owner, tenant, and conditions related to order 812. If not allowed, the server rejects it even though An logged in validly.

| Criterion | Authentication (AuthN) | Authorization (AuthZ) |
|---|---|---|
| Core question | Who is sending the request? How is identity proven? | What is the subject allowed to do with which resource, under what conditions? |
| Commonly used data | Passwords, passkeys, MFA, sessions, verified tokens | Subject, permissions/roles, action, resource attributes, tenant, context |
| Output | Authenticated identity or principal; or failure | Allow/deny decision, possibly with reason and scope |
| Typical mechanisms | Login, SSO/OpenID Connect, session and token verification | RBAC, ABAC, ownership checks, membership, policy engine |
| On failure | Could not prove the required identity | Valid identity, but request exceeds granted scope |
| When to perform? | Upon receiving a request needing identity, via an appropriate auth method | Every time a resource is accessed or a controlled action is performed |

**Note on tokens:** Having a valid JWT only proves that the server successfully validated the necessary token conditions (such as signature, issuer, audience, and expiration) and can use the verified claims to establish the principal. A JWT **does not automatically grant permissions** on every object. AuthZ decisions still must rely on policies and resource state. OAuth 2.0 is primarily an authorization framework; OpenID Connect adds an identity authentication layer. Not every access token or ID token should be treated as proof for the same purpose.

## 3. An AuthZ Decision Consists of Four Components

An authorization query can be described as follows:

> **Can(subject, action, resource, context)?**

| Component | Meaning | Example in an order system |
|---|---|---|
| **Subject** | Identified user or service account | An, ID U-17; member of tenant T-A; has permission to read own orders |
| **Action** | Specific operation | Read, create, edit, approve, cancel, delete order |
| **Resource** | Specific target object | Order O-812; ownerId U-17; tenantId T-A |
| **Context** | Conditions affecting the decision | Active tenant, order status, timestamp, sensitivity level, session attributes |

A policy can be stated in prose:

> Allow reading an order when the subject and the order belong to the same tenant, **and** the subject has permission to read all orders in the tenant **or** has permission to read own orders while also being the owner of that order.

In this example, two conditions must be separated:

- **Tenant scope:** Permissions in tenant T-A do not implicitly apply to T-B, even if the subject holds the "admin" role in T-A.
- **Object scope:** Being in the same tenant is not enough for An to read Binh's private order if the policy only allows reading orders one owns.

Conditions like "can only cancel an order in pending status" are part of the permission decision for the cancel action. This check may depend on the current state of the resource, not just the role attached to the user.

## 4. Processing Flow of a Protected API

~~~mermaid
flowchart TD
    A["Client sends API request"] --> B{"AuthN: valid session/token?"}
    B -- "No" --> C["Reject: usually HTTP 401"]
    B -- "Yes" --> D["Create trusted principal"]
    D --> E["Find resource within tenant scope"]
    E --> F{"Can resource be found?"}
    F -- "No" --> G["HTTP 404"]
    F -- "Yes" --> H{"AuthZ: does policy allow action?"}
    H -- "No" --> I["Reject: usually HTTP 403"]
    H -- "Yes" --> J["Execute action and return result"]
~~~

The flow above is a common implementation pattern, not a mandatory rule for every API. Public resources may not require a logged-in identity while still adhering to a public access policy. For private resources, error responses must be consistent so data is not leaked via error messages, response timing, or query results.

**Distinguishing HTTP status codes:**

| Code | Common practical meaning | Example |
|---|---|---|
| **401 Unauthorized** | Request to an auth-required resource lacks valid credentials | Missing session, expired access token, or invalid signature |
| **403 Forbidden** | Server understood the request, but disallows the action per policy | Logged in with read-only permission, trying to delete an order |
| **404 Not Found** | Resource not found; can also be used to avoid revealing forbidden resources | Order does not exist or lies outside the visible tenant |

The HTTP name "401 Unauthorized" is misleading: in API practice, 401 is tied to **authentication requirements**. A standard-compliant HTTP 401 response must also provide an appropriate authentication challenge via the `WWW-Authenticate` header. For 403, logging in again does not necessarily change permissions. Using 404 to hide a resource's existence is an intentional design choice and must be applied consistently.

## 5. Example: Logged In Validly but Still Denied

Suppose the platform serves two tenants, **T-A** and **T-B**:

- **An (U-17)** belongs to T-A and has permission to read own orders: **orders:read:own**.
- **Binh (U-23)** also belongs to T-A and owns order **O-913**.
- **Chi (U-31)** belongs to T-B and owns order **O-725**.
- **T-A Admin** has **orders:read:tenant** within T-A, with no system-wide permissions.

Once An has authenticated successfully, the decisions can be:

| An's request | AuthN | AuthZ | Expected result |
|---|---|---|---|
| Read An's order O-812 in T-A | Valid | Has permission to read own order | 200 |
| Read Binh's order O-913 in T-A | Valid | Lacks permission to read others' orders | 403 |
| Read order O-725 belonging to T-B | Valid | Violates tenant boundary | 404 per existence-hiding policy |
| Delete order O-812 | Valid | Lacks delete permission | 403 |
| Read order O-812 when session expired | Invalid | No valid principal to decide | 401 |

If the T-A admin reads order O-913, **orders:read:tenant** can allow it. However, that same role is not enough to read order O-725 in T-B. Thus, **role** is only one input to AuthZ; the conclusion must examine **the exact object and exact scope**.

### Server-Side Implementation Example (TypeScript, Illustrative)

The following snippet assumes the **requireAuthentication** middleware has already verified the session/token and attached a trusted principal to the request. The principal's permissions are established by the server from a trusted source; the `tenantId` value in the principal has been verified by the server.

~~~ts
type Principal = {
  userId: string;
  tenantId: string;
  permissions: ReadonlySet<string>;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "pending" | "shipped" | "cancelled";
};

function canReadOrder(subject: Principal, order: Order): boolean {
  // Tenant boundary is a mandatory condition.
  if (subject.tenantId !== order.tenantId) {
    return false;
  }

  const canReadTenant = subject.permissions.has("orders:read:tenant");
  const canReadOwn =
    subject.permissions.has("orders:read:own") &&
    subject.userId === order.ownerId;

  return canReadTenant || canReadOwn;
}

app.get("/api/orders/:id", requireAuthentication, async (req, res) => {
  // Created by auth middleware, not taken from request body.
  const subject = req.authPrincipal as Principal;

  // Scope query immediately to the verified tenant.
  const order = await orderRepository.findOne({
    id: req.params.id,
    tenantId: subject.tenantId,
  });

  if (!order) {
    return res.sendStatus(404);
  }

  // Object-level check right before returning data.
  if (!canReadOrder(subject, order)) {
    return res.sendStatus(403);
  }

  return res.json(order);
});
~~~

Key takeaways from the example:

1. **requireAuthentication** is responsible for authentication. It is not responsible for deciding which orders An may view.
2. **canReadOrder** is responsible for authorization by **subject – action (read) – resource – context (tenant)**. Any branch not meeting conditions is denied.
3. The repository scopes queries by verified tenant to reduce the risk of mistakenly reading cross-tenant data. The check in the policy function also protects if data is retrieved through another path.
4. Hiding orders belonging to other tenants with 404 is intentional. Response policies can differ, but must not unintentionally expose data or the existence of the order.
5. The example focuses on read permission; APIs for edit/delete/cancel must have corresponding policies for each action. Do not use read permission as proof of write permission.

**When a user belongs to multiple tenants:** The client can select the active tenant, but the server must verify that the user is actually a member and permitted to operate in that tenant before creating the principal. Do not immediately trust a `tenantId` sent by the client via header, query, or request body.

### Common Mistake

~~~ts
// WRONG: Only authenticate then return any order by ID.
// Logged-in users can change the ID to view others' data.
app.get("/api/orders/:id", requireAuthentication, async (req, res) => {
  const order = await orderRepository.findById(req.params.id);
  return res.json(order);
});
~~~

This is an **IDOR (Insecure Direct Object Reference)** vulnerability, commonly classified in APIs as **BOLA (Broken Object Level Authorization)**. For example, a user changes the URL path from their own order to someone else's order ID when the server only checks "is logged in?". Using hard-to-guess random IDs can make ID enumeration harder, but **does not replace permission checks**.

## 6. Where Do RBAC, ABAC, and Object-Level Permissions Fit?

**AuthN** establishes the identity foundation; the models below help **AuthZ** make decisions.

| Control approach | Main question | Example | Limitations to watch |
|---|---|---|---|
| **RBAC** – role-based | Which group of actions is this role allowed to perform? | Editor role can edit posts | An Editor is not implicitly allowed to edit every post in every tenant |
| **ABAC** – attribute-based | Do attributes of subject, resource, action, and environment satisfy the policy? | Only edit a document when same department and status is draft | Attributes and combination rules must be verified |
| **Object-level / relationship check** | Does the subject have an allowed relationship with this specific object? | Only order owner or shared users can view the order | Must check on each object, even after passing RBAC |

A system typically combines multiple approaches. For example, RBAC confirms the subject has the "edit order" capability; tenant checks prevent cross-customer access; owner or membership conditions decide which specific order can be edited; ABAC can add the condition "order is in pending status".

Permissions must be evaluated **on the server side** by a trusted component, such as middleware, a service, or a policy enforcement layer. The UI may hide a "Delete" button for a clearer experience, but users can still send HTTP requests directly. **Hiding a UI button is not access control.**

For large systems, responsibilities can be separated:

- **PEP (Policy Enforcement Point):** where actions are blocked if disallowed (e.g., API route/service).
- **PDP (Policy Decision Point):** component computing decisions based on policies and required data.
- **Policy/attribute source:** where roles, permissions, relationships, tenant memberships, and policy conditions are managed.

A separate policy engine is not strictly necessary from the start. Whether implemented as functions or a centralized service, policies must be consistent across all access paths to the same data, including APIs, GraphQL resolvers, background jobs, and admin operations.

## 7. Misconceptions Leading to Vulnerabilities

### "Logged in means able to view all data"

False. AuthN does not check ownership, role, tenant, or resource state. If the backend only requires a valid session for an endpoint taking an arbitrary ID, a user can perform horizontal privilege escalation by accessing others' objects.

### "Having the admin role bypasses every policy"

False. "Admin" usually has a specific scope: administering a project, department, or tenant. Only an explicitly designed policy permits cross-tenant/system-wide access. These privileges need to be minimized and strictly audited.

### "Checking permissions on the list page means the detail API doesn't need checks"

False. Every read/write path to a resource must enforce appropriate controls itself. Lists must filter to viewable records; detail APIs must check on the exact ID; edit/delete/approve features need separate action permissions. Blocking only certain UI-facing endpoints can lead to **BFLA (Broken Function Level Authorization)** or vertical privilege escalation.

### "Permissions written in a token stay accurate until the token expires"

Not always true. Permissions, tenant membership, and resource state can change after a token is issued. Strategies aligned with risk are needed: short-lived tokens, looking up current permissions, revocation mechanisms, or policy/permission versioning. In particular, avoid relying on client-declared `role`/`tenantId`.

### "Checking permissions once is enough for an entire long workflow"

Not always true. For multi-step write operations, key conditions must be re-evaluated against current data state and concurrent changes must be handled. For example, an order status could transition from pending to shipped before a cancel action is written. Checking and updating within a transaction or conditional statement helps prevent time-of-check to time-of-use (TOCTOU) bugs.

## 8. Policy, Enforcement, and Auditing

To make AuthZ decisions consistent and explainable, follow these principles:

- **Deny by default:** When no matching permission is found or critical data is missing, deny. Never grant permissions based on assumptions.
- **Least privilege:** Grant only minimum permissions for the task, separate read/write/approve/delete permissions, and clearly define tenant boundaries.
- **Server-side enforcement:** Check on the server at every sensitive access point; never trust client-declared permissions, `ownerId`, or `tenantId`.
- **Owned and versioned policies:** Specify who manages rules, change workflows, regression tests, and when policies take effect.
- **Useful auditing:** Record subject, action, resource, tenant, allow/deny decision, timestamp, and reason or policy version when appropriate. Protect logs and do not put passwords, tokens, or unnecessary sensitive data in logs.
- **Do not leak via errors:** Messages and error codes should suffice for client handling without inadvertently confirming IDs of out-of-scope data.

Conceptual audit record example: "U-17 requested READ O-913 in T-A; DENY; reason=NOT_OWNER_AND_NO_TENANT_READ; policyVersion=12". This record helps investigate why a decision was made, but must not substitute for policy enforcement.

## 9. Testing Matrix: Proving Both AuthN and AuthZ

Do not only test "valid logged-in user can view data". Actively vary **subject, action, object, and tenant**. For the example above, an important test set is:

| Case | Setup / Request | Expected Result |
|---|---|---|
| 1 | No credentials, read private order | 401 |
| 2 | Expired token, invalid signature, or invalid token | 401 |
| 3 | An has permission to read own orders, reads O-812 in T-A | 200 |
| 4 | An only has permission to read own orders, reads Binh's O-913 in T-A | 403 |
| 5 | User has `orders:read:tenant` in T-A, reads O-913 | 200 |
| 6 | User has `orders:read:tenant` in T-A, reads O-725 in T-B | Must not see data; e.g., 404 |
| 7 | An only has read permission, attempts PATCH/DELETE on O-812 | 403 |
| 8 | Client tampers with role or tenantId in body/header to gain admin rights | Server rejects unverified role/tenant |
| 9 | List API with multiple orders across different owners/tenants | Returns only permitted records |
| 10 | Server revokes permission or removes An's membership | Subsequent requests denied per permission-refresh strategy |
| 11 | Order in pending transitions to shipped while cancel request is processing | Cancel denied based on current state |
| 12 | Same action invoked from another API, resolver, or background job | Decision consistent with policy and actor's identity |

To test reliably, create at least **two users in the same tenant, one user in a different tenant, two permission levels, and multiple objects with different owners**. Tests should observe **HTTP status, actual returned data, and database side effects**. Returning 403 after already modifying data prior to the permission check is still a critical bug.

For automated testing, you can build decision-table tests: each row contains subject, action, resource, context, and expected allow/deny. Re-run those rows whenever roles, policies, API structures, or tenant logic change.

## 10. Knowledge Self-Check

**Scenario A.** A user logs in successfully and calls the API to fetch another user's invoice by changing the ID in the URL. The endpoint only checks the session.

- AuthN succeeded, but AuthZ is missing.
- The vulnerability falls under object-level access (IDOR/BOLA).
- The fix is to evaluate read permission for the exact requested invoice, including tenant and ownership or sharing relationships.

**Scenario B.** A user has an admin role in tenant T-A, but tries to read data from tenant T-B.

- Logging in and having the admin role in T-A do not grant permission across tenant boundaries.
- The server must verify the tenant, specific permission, and resource before returning data.
- Depending on information-disclosure policy, 403 or 404 can be returned; what is mandatory is not leaking unauthorized data.

**Scenario C.** The UI hides the delete button for a read-only user, but the user sends a DELETE request directly and deletes the order.

- Access control only occurred in the UI, lacking server-side enforcement.
- A separate DELETE permission check must be performed on the server, evaluating the right object, tenant, and context before modifying data.

## Takeaways

**Authentication establishes identity; authorization decides permission to perform an action on a specific resource under current policies.** A secure design requires both, along with server-side checks enforcing tenant boundaries, per-object permissions, auditable policies, and test cases that deliberately attempt out-of-scope access.
