# Deciding What a Principal Can Do

## Learning Objectives

In the **Authorization** chapter of the token security module, the central question is not only "is the token valid?" but also **"is this principal allowed to perform a specific action on a specific resource in the current context?"**.

After this lesson, you will be able to:

1. Distinguish **authentication**, **token validation**, and **authorization**; understand the role of a principal in access control decisions.
2. Describe an authorization request using four components: **principal, action, resource, context**; design a default-deny policy.
3. Apply **scope**, **role**, **permission**, ownership, relationships, and **tenant** boundaries without confusing them with one another.
4. Identify **Broken Object Level Authorization (BOLA/IDOR)**, privilege escalation, and cross-tenant access vulnerabilities even when the token has already been verified.
5. Place authorization checks at the API/service boundary, write testable authorization code, and handle cases where permissions change after a token is issued.

## 1. Who Is the Principal, and What Does "Can Do" Mean?

A **principal** is the identity/subject that the security system uses to evaluate a request. In an application, a principal may be a signed-in user, a service calling another service, or an authenticated workload. A principal can be represented by a framework's `Authentication` object, a service identity, or an internal structure containing verified attributes.

In systems using OAuth 2.0/OIDC and security tokens, these concepts must be separated:

| Concept | Question Answered | Example |
|---|---|---|
| **Authentication** | Who or which component has been authenticated? | User `user-123` signs in via an identity provider. |
| **Token validation** | Is the presented credential trustworthy and usable at this API? | The access token has a valid issuer/signature or introspection result, the right audience, and is still within its validity window. |
| **Principal** | Which identity is the system evaluating permissions for? | `user-123` in tenant `tenant-a`, or `billing-worker`. |
| **Authorization** | Is that subject allowed to perform this action on this object? | Is `user-123` allowed to read order `42`? |

If an API uses **bearer access tokens**, the token proves that the request carries an authorization credential acceptable under policy. It **does not by itself prove** that the party holding the token is the original subject: a token can be stolen and replayed. With **sender-constrained token** mechanisms such as DPoP or mTLS, the API can require proof of possession of a key or certificate to mitigate this risk.

In OAuth 2.0 flows, it is necessary to distinguish the **resource owner/subject** from the **client**. An access token is issued to a client to access resources under authorization; a token in a user flow can represent a user, whereas a token in `client_credentials` typically represents an application/service. Do not treat `client_id` as `userId` or assume `sub` is always an end user. An OIDC **ID token** is meant for the client to authenticate the user, and must not be used by default as an access token to call business APIs.

## 2. An Authorization Decision Requires Four Inputs

A simple way to express this:

```text
decision = authorize(principal, action, resource, context, policy)
result   = PERMIT | DENY
```

Where:

- **Principal:** an identity established from a trusted source; for example `user-123`, tenant `tenant-a`, current entitlements.
- **Action:** the actual operation, such as `orders:read`, `orders:update`, `payments:refund`, or `report:export`.
- **Resource:** the specific resource, such as order `42` belonging to `tenant-a`, owned by `user-123`.
- **Context:** information relevant to the decision, such as order status, recent MFA requirement, active tenant, operation type, or risk policy.
- **Policy:** server-managed rules, for example "customers can only read their own orders" or "support agents can only view orders in their assigned tenant."

Not every piece of context is needed for every decision; only use attributes that have business value and can be verified. The principle is **default deny (fail closed)**: when permissions are missing, required attributes are absent, or data cannot be verified, do not fall back to allowing access.

### Running Example: Orders API

Suppose a system has two tenants `tenant-a` and `tenant-b`; `user-123` belongs to tenant A and creates order `order-42`. Desired policy:

1. Anyone with a valid token for `orders-api` and scope `orders:read` may only read orders belonging to their own tenant **and** owned by them, unless explicitly granted support permissions.
2. Support agents with permission `orders:read:any` may read orders within their **assigned tenant**, and must not cross into another tenant.
3. Updating or refunding is a **different action**, requiring separate permissions; it cannot be inferred from read access.

An access token with scope `orders:read` does not turn every order in the database into public data. The final decision must depend on `ownerId`, `tenantId`, and server-side business rules.

## 3. From Access Token to a Trusted Principal

**Do not read the raw token payload directly to self-grant permissions.** The principal used in authorization must be constructed from the token verification result and trusted policy data.

For a **JWT access token**, the Resource Server must use an appropriate library to verify the signature with an allowed key/algorithm, check `iss` and `aud`, `exp`/`nbf`, token type, and other profile conditions. For an **opaque access token**, the API must look it up or call **token introspection** at a trusted source, verify that the token is still `active`, and obtain the required metadata. Both formats must apply revocation/status checks if the system requires revocation before token expiration.

Illustrative JWT access token example containing the following claims, **to be used only after the token has been verified**:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "tenant_id": "tenant-a",
  "client_id": "shop-web",
  "exp": 1893456900
}
```

Key considerations:

- `iss` identifies the issuer and `aud` restricts which API is allowed to accept the token. **A valid signature from the right issuer is still not enough** if the audience or token type does not match.
- `sub` is the subject described in the token; it does not implicitly prove that the sender of the request is the original user. `client_id` is the client identifier, not a replacement for `sub`.
- `scope` is the authorization scope for calling the API according to semantics agreed upon by the Authorization Server and Resource Server. Scope alone does not represent full record-level permissions.
- `tenant_id` is a **custom claim defined by the application contract**, not a mandatory claim in every JWT. Only use it after verifying the source and checking whether it is valid for the tenant the API is processing.
- Claims such as roles/permissions can become **stale** if user permissions change after the token is issued. For sensitive actions, the API may have to check current permissions against the policy/data store instead of relying solely on the snapshot in the JWT.
- Do not treat `userId` or `role` passed by the client in an `X-User-Id` header, query parameter, or JSON body as a trusted principal, unless there is an **authenticated identity forwarding channel** with a specifically designed trust boundary.

Building the principal should be a centralized, well-tested stage. Business APIs should receive a **verified security context**, rather than each controller decoding JWTs in its own way.

## 4. Scope, Role, Permission, and Resource Permissions

These terms are related but not synonymous:

| Mechanism | Question Addressed | Example | Limitation |
|---|---|---|---|
| **OAuth scope** | With what scope is the client authorized to call the API? | `orders:read` | Not sufficient to conclude that any order can be read. |
| **Role** | Which responsibility group does the subject belong to? | `customer`, `support-agent` | A coarse role easily grants too many permissions. |
| **Permission** | Which operations is the subject allowed to perform? | `orders:read:any` | May still be constrained by tenant or object. |
| **Ownership/ACL** | Which objects does the subject own or have explicit permissions on? | `order.ownerId == principal.sub` | Must check the specific object being accessed. |
| **Attribute rule** | Do attributes of the principal, resource, and context satisfy the rule? | Only edit orders still in `DRAFT` status | Attributes must be up-to-date and from a trusted source. |
| **Relationship rule** | Is there an allowed relationship with the resource? | Project members can view project documents | Requires a relationship data source and appropriate boundaries. |

### RBAC, ABAC, and ReBAC

- **RBAC (Role-Based Access Control):** groups permissions into roles, then assigns roles to principals. For example, `support-agent` has permission to read orders within a managed scope. Should still be combined with tenant and object checks.
- **ABAC (Attribute-Based Access Control):** evaluates attributes of the principal, resource, and context. For example, allowing order edits when `ownerId` matches and order status is `DRAFT`.
- **ReBAC (Relationship-Based Access Control):** evaluates relationships between the subject and the resource. For example, a user is a member of the group managing a specific document. Can be represented using relational/graph data.

Many systems combine all three. How they are combined must be clearly specified: are permissions granted by a role further constrained by tenant and resource state? When a policy has both allow and deny rules simultaneously, what is the precedence/combining rule? Without a consistent definition, endpoints can easily produce inconsistent results.

**Example:** a user has the `admin` role in `tenant-a`. Do not infer that this user is an admin of every tenant. The final decision must use `(tenant, role, action, resource)` rather than just checking `role == admin`.

## 5. Where Decisions Happen: PEP, PDP, and Attribute Sources

In an authorization architecture, components can be separated into:

- **Policy Enforcement Point (PEP):** the interception point at the API/gateway/service where the decision is **enforced**; no data access path may bypass it.
- **Policy Decision Point (PDP):** the component that evaluates rules and returns `PERMIT`/`DENY` or an equivalent decision.
- **Policy Information Point (PIP):** the source of attributes needed for the decision, such as tenant data, ownership, account status, membership, or order state.
- **Policy Administration Point (PAP):** the place where rules, permissions, and policy changes are managed.

These are **logical roles**, and can be implemented within the same service or via a separate policy service. Separating the terminology helps identify **who** enforces checks, **who** decides, and **which data** is trusted.

```mermaid
sequenceDiagram
    actor C as Client
    participant API as API / PEP
    participant Auth as Token verifier
    participant Policy as PDP
    participant Data as PIP / Database
    C->>API: GET /orders/42 + Bearer access token
    API->>Auth: Verify token and build principal
    alt Invalid token / wrong audience
        Auth-->>API: Reject
        API-->>C: 401
    else Valid token
        Auth-->>API: Verified principal + scopes
        API->>Data: Load order 42 (with tenant boundary)
        Data-->>API: Owner, tenant, status
        API->>Policy: Evaluate(principal, read, order, context)
        Policy-->>API: PERMIT or DENY
        API-->>C: 200 if PERMIT, otherwise 403/404
    end
```

A gateway can block requests lacking a token or scope, but **the gateway typically does not know full ownership or the state of a specific order**. The service owning the data still needs to check permissions where business logic executes. Do not assume that hiding a "Delete" button on the frontend or letting a request pass through the gateway is enough.

## 6. Writing a Policy for Reading an Order

Suppose the business requirements are:

- There must be an active principal and a token verified for `orders-api` at the security layer.
- Must have the `orders:read` scope.
- The order must belong to the exact tenant granted to the principal.
- Within that tenant, the principal must be the owner of the order **or** have the support permission `orders:read:any`.

The following Java code **illustrates only the policy portion**. It assumes `PrincipalContext` is constructed from a verified and server-normalized security context; `Order` comes from the database, not from a client-declared body.

```java
import java.util.Objects;
import java.util.Set;

record PrincipalContext(
    String subjectId,
    String tenantId,
    Set<String> scopes,
    Set<String> permissions,
    boolean active
) {}

record Order(String id, String ownerId, String tenantId) {}

final class OrderPolicy {
    static boolean canRead(PrincipalContext principal, Order order) {
        if (principal == null || order == null || !principal.active()) {
            return false;
        }
        if (principal.scopes() == null
                || !principal.scopes().contains("orders:read")) {
            return false;
        }
        if (principal.tenantId() == null
                || principal.tenantId().isBlank()
                || !Objects.equals(principal.tenantId(), order.tenantId())) {
            return false;
        }
        boolean ownsOrder = principal.subjectId() != null
                && Objects.equals(principal.subjectId(), order.ownerId());
        boolean supportCanRead = principal.permissions() != null
                && principal.permissions().contains("orders:read:any");

        return ownsOrder || supportCanRead;
    }
}
```

In a real application, the token verification layer must ensure audience, issuer, expiration, token type, and status are valid **before** creating `PrincipalContext`. If roles/permissions change frequently, `permissions` must be fetched or confirmed from a policy source with freshness meeting business requirements. Token verification and resource policy checks are **two mandatory steps working together**.

### Policy Invocation Point in the Service

```text
order = repository.load(orderId)            # trusted server-side data
principal = verifiedSecurityContext.currentPrincipal()

if order is missing:
    return 404
if not OrderPolicy.canRead(principal, order):
    return 403  # or 404 if existence needs to be hidden
return 200 with OrderDto.fromAuthorizedFields(order)
```

Policies should be placed on the **actual data processing path**, including operations via jobs, event handlers, or other endpoints. Protecting only a web controller method when a service has multiple call paths can leak permissions. When looking up an order, prefer queries constrained by tenant or equivalent data isolation mechanisms; still run the policy for ownership/permissions and clearly define behavior when not found or forbidden.

## 7. Common Authorization Pitfalls When Already Using Tokens

| Scenario | Mistake | Consequence | Mitigation |
|---|---|---|---|
| `GET /orders/42` with a token having `orders:read` | Only checking scope, not owner/tenant. | **BOLA/IDOR**: reading someone else's order. | Check permissions on each individual order. |
| The same JWT sent from client A to API B | API B only verifies the signature, ignoring `aud`. | Token misused on the wrong service. | Verify audience and access token purpose. |
| Form submits `{ "role": "admin" }` | API treats role in body as actual privilege. | Privilege escalation from self-asserted data. | Obtain role from verified policy/source. |
| Tenant A admin calls `/orders?tenant=tenant-b` | Trusting tenant from query without comparing against principal. | Cross-tenant access. | Enforce tenant boundaries; check admin permissions per tenant. |
| Valid token contains stale roles | User's permissions are revoked while JWT is still unexpired. | Old permissions remain effective. | Check current session/policy for sensitive actions; appropriate TTL/revocation. |
| Frontend hides refund button | Backend does not check `refund`. | Direct API calls bypass the UI flow. | Enforce action checks in service/API. |
| `PATCH` endpoint accepts all fields | Only checking order edit permission, while client sends `tenantId`, `ownerId`. | **Mass assignment** alters sensitive attributes. | Use allowlisted DTOs, enforce per-action/per-field permissions. |
| Decision based on stale data | Order state changes before write. | **TOCTOU**: operation executes after conditions are no longer true. | Re-check inside transaction/atomic conditional write when needed. |

### BOLA and Object-Level Checks

BOLA (Broken Object Level Authorization) occurs when an API **accepts a valid ID** and retrieves the object without checking whether the caller has permission for **that specific object**. Even random or hard-to-guess IDs do not replace authorization checks; attackers can collect IDs via links, logs, notifications, or other sources. Changing `/orders/42` to `/orders/43` is a simple example for testing isolation.

Beyond `read` checks, operations such as `update`, `delete`, `approve`, `refund`, and `export` also require **separate action policies**. Having view permission does not imply edit permission; having permission to edit a shipping address does not imply permission to change amounts or tenants.

## 8. Context-, State-, and Time-Based Authorization

A system often has multiple layers of conditions. For example, a user may only **cancel an order** when:

1. The token is a valid access token for `orders-api` and its scope permits cancellation requests.
2. The principal is authorized to act on this order by ownership and tenant.
3. The order is in `PENDING` status; shipped orders cannot be cancelled under the same policy.
4. Additional business conditions, if any, are checked at write time.

When it is necessary to ensure state has not changed between check and update, conditions can be placed in an atomic update statement or handled with appropriate transaction/locking mechanisms. Conceptual example:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :orderId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'PENDING';
-- Treat as successful only if the number of updated rows equals 1.
```

If policy allows support agents to cancel on behalf of a user, an **explicitly allowed conditional branch** must be built for that permission; do not remove all tenant/ownership checks just because the caller has a broad role. `verifiedTenantId` and `verifiedSubjectId` must come from the verified security context, not directly from the request.

### When Permissions Change While a Token Is Still Valid

A validly signed JWT carrying roles or permissions may continue to represent the state **at token issuance time**. After revoking a role, locking an account, or changing membership, an API relying solely on stale claims may allow operations for a period of time. Solutions depend on sensitivity:

- Short-lived access tokens with narrow scopes and audiences.
- Token introspection or checking current session/policy when rapid revocation effect is needed.
- Cache rules with explicit TTL and invalidation mechanisms when permissions/memberships change.
- Re-checking object conditions directly in the service or transaction, especially for financial operations and permission changes.

Not every request needs to query the database just to read permissions; the architectural decision is a **trade-off between latency and permission freshness**, based on risk level and revocation requirements for each operation.

## 9. Decision Outcomes and Safe Responses

| Scenario | Common Response | Meaning |
|---|---|---|
| Missing access token or invalid/expired/wrong-audience token | **401 Unauthorized** | Request lacks acceptable authentication credentials; for bearer tokens, an appropriate `WWW-Authenticate` header may be used. |
| Valid token but insufficient scope/permission | **403 Forbidden** | Principal is not permitted to perform the action. |
| Valid token but order belongs to someone else | **403** or **404** per policy | Access denied; use 404 when needing to limit disclosure of object existence. |
| Resource genuinely does not exist | **404 Not Found** | No corresponding resource exists. |

Do not include raw tokens, refresh tokens, secrets, or sensitive resource data in logs or error responses. Audits should record **who was identified**, **action**, **log-safe resource ID/tenant**, decision, and reason at a safe detail level. Do not trust principal/client values taken directly from the request body when auditing permissions; doing so misleads incident investigations.

Some systems return `404` for both nonexistent resources and unauthorized resources to limit enumeration. The HTTP status choice does not change the core requirement: **do not leak the resource when policy denies access**.

## 10. Authorization Decision Test Matrix

Assume `order-42` belongs to `tenant-a` and is owned by `user-123`; by default all tokens in the table are properly verified unless noted otherwise:

| Principal and Request | Expected | Reason |
|---|---|---|
| `user-123`, tenant A, scope `orders:read`, read order-42 | **PERMIT** | Matching scope, tenant, and owner. |
| `user-456`, tenant A, scope `orders:read`, read order-42 | **DENY** | Same tenant, but not owner and lacks support permission. |
| `user-789`, tenant B, scope `orders:read`, read order-42 | **DENY** | Different tenant. |
| Tenant A support with `orders:read:any` and scope `orders:read` | **PERMIT** | Granted support permission within the right tenant. |
| Tenant B support with `orders:read:any` and scope `orders:read` | **DENY** | Permission does not cross tenant boundaries. |
| `user-123` with token having only scope `orders:write` | **DENY** | Lacks read scope under the illustrative API contract. |
| `user-123` with expired token or `aud=billing-api` | **DENY** | Fails token validation layer; does not form an accepted principal for this API. |
| `user-123` with `orders:read` requesting to delete order-42 | **DENY** | Read permission does not grant delete permission. |
| User locked after receiving token, sensitive operation | **DENY per revocation/status-check policy** | Do not accept revoked permissions just because old claims still exist. |

When writing tests, test both **the right object** and **the wrong object**, varying ID, tenant, scope, order state, owner, and permissions while the token remains valid. If the system supports multiple paths calling the same service, verify that policy is enforced across all of those paths. Testing `PERMIT` is important to avoid wrongly blocking legitimate functionality, but `DENY` scenarios catch far more privilege escalation bugs.

## 11. Practice Scenarios

**Scenario A — Has JWT and `admin` role:** An API receives a validly signed JWT with `role=admin`, but `aud` is for a different service. Should updating user permissions be allowed?

**Answer:** No. The JWT was not issued for the current API; even once an appropriate token is used, the API must still check specific permissions, tenant, and the target user object being modified.

**Scenario B — Can read but not edit:** Token has `orders:read`, subject owns the order. Is calling `PATCH /orders/42` valid?

**Answer:** No if the edit policy requires a different scope/permission. Permission on one action does not imply permission on another action.

**Scenario C — Per-tenant admin:** An account has role `tenant-admin` for tenant A. Request sends query `tenant=tenant-b`. Is viewing tenant B reports allowed?

**Answer:** No, unless a separate cross-tenant authorization policy has been explicitly granted and fully verified. The tenant in the query is merely request data, not an entitlement.

**Scenario D — Permission revocation:** An employee just lost `payments:refund` permission, but their JWT has 20 minutes left before expiration. Could an API that only reads roles from the JWT still allow it?

**Answer:** Possibly. That is the stale-permission risk; sensitive operations need timely permission update/revocation mechanisms per policy.

**Scenario E — Opaque token:** Introspection returns `active: true`, with `orders:read` scope and the right audience. The caller wants to view someone else's order. What must the API do?

**Answer:** Proceed to check owner, tenant, and support permissions on the **specific order**. `active: true` only confirms part of the token's state, not the record-level access decision.

## Key Takeaways

**Token verification builds the trust foundation for the principal; authorization decides what the principal can do on each resource.** To permit an operation, the system needs a token with the right issuer/audience/purpose that is still valid, matching scope/entitlements, resource- and tenant-level policies, and an allowed business state. How roles, permissions, ABAC, or relationships are structured may vary, but decisions must be **enforced server-side**, on trusted data, with a default-deny principle.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [OWASP API Security Top 10 (2023): API1 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
