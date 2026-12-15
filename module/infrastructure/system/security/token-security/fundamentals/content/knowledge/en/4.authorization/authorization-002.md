# Role, Permission, Scope, and Claim

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **role**, **permission**, **scope**, and **claim** in authentication, authorization, and OAuth 2.0/OIDC systems.
- Explain who manages each concept, which ones can appear in a token, and how a Resource Server must interpret them.
- Combine valid tokens, scopes, current entitlements, and resource context when making access decisions.
- Avoid common mistakes such as confusing roles with scopes, using ID tokens to call APIs, ignoring audience, or allowing cross-tenant access.
- Identify the impact of role, permission, and policy changes while issued JWTs are still unexpired.

## 1. Four Concepts Solving Four Different Questions

A system may issue access tokens for an order management application. When an API receives a request to **read order #123**, merely seeing the string "manager" or "orders:read" in a token is not enough to unilaterally decide to allow access.

Separate the four questions:

1. **Role — What role does the subject hold within an organizational or business scope?** For example: support agent, order manager, administrator of tenant A.
2. **Permission — Which action is the subject allowed to perform on a resource type or specific resource?** For example: view orders, update order status, issue refunds.
3. **Scope — Which OAuth access scope was granted to the client when calling the API?** For example: "orders:read", "orders:write". Scope limits how the access token can be used; by itself it does not replace the API's internal policy.
4. **Claim — Which attribute is a token or response from a trusted component asserting?** For example: issuer, subject, audience, expiration time, granted scopes, or a custom role attribute under a private contract.

**Roles and permissions** describe the system's authorization model. **Scope** describes the access boundaries delegated/granted to the client under the OAuth contract. A **claim** is a name–value pair representing asserted information, which may carry scopes or roles, but is not automatically an access grant decision.

A helpful mental model is: **roles usually help manage permissions; scopes limit what the client can request; claims transport information; the Resource Server makes the final access decision on the resource.**

## 2. Role: A Business Responsibility, Not a Universal Privilege

A **role** is typically a group of responsibilities defined by an organization to assign to users or principals. In the **Role-Based Access Control (RBAC)** model, permissions are associated with roles, and roles are then assigned to subjects.

Example for an order system:

| Role | Potentially Assigned Permissions | Business Meaning |
| --- | --- | --- |
| **order_viewer** | order:read | View orders within the assigned scope. |
| **order_editor** | order:read, order:update | View and update manageable orders. |
| **order_manager** | order:read, order:update, order:approve | Approve operations within the assigned department or tenant. |
| **security_auditor** | audit:read | View logs within audit scope. |

The table above is an **illustrative policy**, not default permissions defined by a token standard. Applications may name roles and permissions differently.

Roles typically need **assignment context**. Someone with the **order_manager** role in tenant A is not automatically an order manager in tenant B. Similarly, a manager role in project X does not imply permission to modify data in project Y.

Example:

~~~text
user-42
  ├─ tenant-blue  : order_manager
  └─ tenant-green : order_viewer
~~~

If an API only sees the claim **roles: ["order_manager"]** without knowing which tenant the role was assigned in, it risks granting broader access than intended.

Distinguish **role** from **group**: groups are usually used to organize membership; roles express business responsibilities or entitlements. A system may map groups to roles, but should not blindly treat arbitrary group names as access permissions.

Roles are also **not inherently a standard attribute of every OAuth access token**. If an issuer puts roles in a JWT, the claim name, structure, meaning, and scope of the roles must be explicitly defined in the contract between the issuer and the Resource Server.

## 3. Permission: Allowed Action on a Resource

A **permission** expresses what a subject can do under application policy. A permission can be named after an action and a resource type:

~~~text
order:read
order:update
order:approve
refund:create
audit:read
~~~

In real systems, **permissions are bound to policy and context**. "order:read" alone usually does not resolve whether a specific order may be read. Beyond the general permission, the API may need to check:

- Does the subject belong to the tenant that owns the order?
- Is the order in an assigned department or list?
- Is the order in a state that allows updating?
- Are there separation-of-duties rules, such as the creator not being allowed to self-approve?
- Is the current account locked, suspended, or stripped of permissions?

Policies can combine **RBAC** (roles), **ABAC** (attributes of the subject, resource, and context), and **ReBAC** (relationships such as ownership, assignment, or shared group membership). These are ways of organizing access decisions; they do not depend on whether the token is represented as a JWT or an opaque token.

A check often looks like:

~~~text
allowed =
    account_is_active
    AND subject_has_permission("order:read", tenant="tenant-blue")
    AND subject_can_access(order_123)
    AND business_conditions_allow_read
~~~

Permissions must be interpreted within their proper scope. An "order:read" permission for tenant blue must not automatically extend to tenant green, even if the permission identifier has the same name.

### How Are Roles and Permissions Related?

One role can be assigned multiple permissions; one permission can appear in multiple roles. This can be managed via a mapping table:

~~~text
role_permissions:
  order_viewer  -> { order:read }
  order_editor  -> { order:read, order:update }
  order_manager -> { order:read, order:update, order:approve }
~~~

However, **a role is not an immutable snapshot of permissions**: administrators can edit the role → permission mapping, revoke assigned roles, or add business conditions. Therefore, the system must specify how policies are synchronized/cached and when changes take effect.

## 4. Scope: OAuth Access Limit Granted to the Client

In OAuth 2.0, **scope** is one or more strings representing the access range that a client requests and the Authorization Server approves. According to RFC 6749, scope can be represented as a space-delimited list of strings, while the values and semantics of each scope are defined by the system.

Example:

~~~text
scope = "orders:read orders:write"
~~~

These are two independent scopes. Do not infer that **orders:write** implies **orders:read** unless the API contract defines it.

An example authorization flow:

1. The order management application requests the **orders:read** and **orders:write** scopes.
2. The Authorization Server evaluates client configuration, the subject (if present), user consent/organizational policy, and grants only permitted scopes.
3. The client receives an access token with the granted scopes, which may be fewer than requested.
4. The Resource Server verifies that the access token belongs to the right issuer, audience, and is still valid; then it checks the scopes required for the endpoint.
5. The Resource Server still evaluates permissions and policies on the specific order if business rules require it.

**Scope is a constraint at the OAuth layer**, not proof that the user is authorized to perform every action within the scope's name. For example, if a client has **orders:write** but the subject only has permission to read orders, the update operation must still be denied.

Conversely, if a subject has a manager role and order approval permission, but the client was only granted **orders:read**, that client cannot perform the approval operation using that access token.

Do not equate all scopes with API operations. In OIDC, values like **openid** have meaning in the authentication request flow; **offline_access** relates to requesting offline access subject to protocol/policy conditions. They do not implicitly grant access to order data.

**Scopes and permissions may share similar names while still belonging to two different layers.** Using the same names is only convenient if the system maintains a clear contract and does not bypass current authorization decisions.

## 5. Claim: Asserted Information Requiring Source and Purpose Checks

A **claim** is a named piece of information with a value. In JWTs, claims reside in the payload; in OAuth introspection, the Authorization Server may return fields providing token information and state. Their meaning and trustworthiness depend on token type, issuer, audience, and protocol.

A JWT access token might have an illustrative payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "dashboard-app",
  "scope": "orders:read orders:write",
  "tenant_id": "tenant-blue",
  "roles": ["order_manager"],
  "iat": 1730000000,
  "exp": 1730000900,
  "jti": "example-token-id-1"
}
~~~

This is an **illustrative payload**, not a complete JWT. In particular, **tenant_id** and **roles** are custom-contract claim examples; not all issuers use these names, and the sample JSON does not imply the role is valid in another tenant.

| Claim or Field | What Is It Used For? | Verification Notes |
| --- | --- | --- |
| **iss** | Issuer that minted the token. | Trust only issuers in the accepted configuration. |
| **sub** | Subject the token refers to. | Do not assume it is a human user in every flow; client credentials may represent an app/service. |
| **aud** | Intended recipient(s) of the token. | The Resource Server must verify the token is meant for its own API. |
| **client_id** | Client associated with the token, when provided by the profile/issuer. | Do not infer user permissions from client permissions. |
| **scope** | Granted OAuth access scope, per the issuer's contract. | Check each scope for an exact match; do not use substring search or assume inclusion. |
| **roles**, **permissions**, **tenant_id** | Business attributes or entitlement info if provided by issuer convention. | Custom claims require an explicit schema, data source, update rules, and scope boundaries. |
| **exp**, **nbf**, **iat** | Expiration, not-before, and issued-at timestamps. | Being within the validity window does not guarantee entitlements have not changed. |
| **jti** | Token identifier, if present. | Supports correlation/revocation/abuse detection only when backed by a corresponding tracking system. |

Some providers use **scp** instead of or alongside **scope**, or custom claim structures for groups/roles. A **space-delimited string** format and a **JSON array** must not be treated as equivalent without a contract. APIs must handle the exact format committed by the issuer rather than guessing similarly named fields.

### Claims With Valid Signatures Can Still Be Stale

A JWT with a valid signature proves the payload has not been tampered with after signing by an accepted key. It **has no built-in mechanism to auto-update** when:

- An employee changes departments or loses a role;
- A role's permissions are modified;
- A tenant is locked or loses access to a product;
- Order ownership changes;
- A delegation grant is cancelled or a session is revoked.

Therefore, if an organization requires rapid revocation enforcement, it needs mechanisms such as **checking current entitlements**, introspection/session status, revocation lists, short-lived tokens, or an appropriate combination. Acceptable latency must be defined by policy, never assuming every JWT reflects the latest permissions.

## 6. Quick Comparison Table

| Concept | Question Answered | Who Usually Defines/Manages It? | Where Is It Typically Used? | Example |
| --- | --- | --- | --- | --- |
| **Role** | What responsibility does the subject hold? | Application, IAM, organization/tenant admin. | RBAC, business policies. | order_manager of tenant-blue |
| **Permission** | What action on what resource is allowed? | Business owner, policy engine, application. | Final authorization decision. | order:approve on assigned orders |
| **Scope** | What OAuth scope was granted to the client? | Authorization Server with API contract. | Access token issuance, gateway, Resource Server. | orders:read |
| **Claim** | What attribute is the trusted token/context asserting? | Issuer or protocol information source. | Token verification and access decision inputs. | sub=user-42, aud=orders-api |

One column cannot fully replace another. A **permission** may be determined from multiple **roles** and dynamic conditions; a **scope** may restrict a client without accurately representing user roles; a **claim** may describe a role or simply describe the issuer or timestamps.

## 7. API Decision Flow: From Token to Resource

Suppose user **user-42** belongs to two tenants:

- In **tenant-blue**, the user has role **order_manager**.
- In **tenant-green**, the user only has role **order_viewer**.

The dashboard application obtains an access token with audience **orders-api** and scopes **orders:read orders:write**. The user requests to update order #123 belonging to **tenant-green**.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Dashboard client
    participant AS as Authorization Server
    participant API as Orders API
    participant POL as Policy / business data

    U->>C: Sign in and use dashboard
    C->>AS: Request access token with scopes
    AS-->>C: Access token with granted scopes
    C->>API: PUT /orders/123 + Bearer token
    API->>API: Check token type, issuer, audience, lifetime, signature/status
    API->>API: Check scope orders:write
    API->>POL: Check permission and tenant of order #123
    POL-->>API: User only has order_viewer role in tenant-green
    API-->>C: 403 Forbidden
~~~

Here, the token can be **completely valid** and the **orders:write** scope can also be present. However, **user-42's permissions in tenant-green** do not allow updating orders. The API must deny the request.

If order #123 belongs to tenant-blue, the outcome still depends on whether the role includes **order:update**, business conditions, and entitlements at request time. The order_manager role is only one input; never allow all operations merely because of the word "manager".

The allow condition can be expressed as:

~~~text
ALLOW when all conditions hold:
  1. access token is verified and intended for orders-api
  2. access token is within its lifetime and not rejected by applicable revocation mechanisms
  3. granted scopes satisfy the endpoint's required scopes
  4. current principal holds the corresponding permission in the resource's tenant
  5. resource policy and business conditions all permit the action
Otherwise: DENY
~~~

This is a **layered intersection of conditions**. Some systems add restrictions by location, time, authentication assurance level, or user-resource relationships. Specific policies depend on the product, but all conditions must be enforced where the resource is actually protected.

## 8. Pseudocode for Checking Role, Permission, Scope, and Claim

The example below is **descriptive pseudocode**, not a production JWT library or policy engine implementation:

~~~text
function updateOrder(request, orderId, update):
    token = extractAccessToken(request)
    principal = verifyAccessToken(
        token,
        trustedIssuer = "https://identity.example.test",
        requiredAudience = "orders-api",
        allowedAlgorithms = configuredAlgorithms
    )
    if principal.invalidOrExpired:
        return HTTP_401

    grantedScopes = parseScopesAccordingToIssuerContract(principal)
    if not grantedScopes.containsExactly("orders:write"):
        return HTTP_403

    order = orderRepository.find(orderId)
    if order is absent:
        return HTTP_404

    policyContext = {
        subject: principal.subject,
        client: principal.clientId,
        tenant: order.tenantId,
        action: "order:update",
        resource: order,
        currentTime: clock.now()
    }

    if not accountDirectory.isActive(principal.subject):
        return HTTP_403

    if not policyEngine.isAllowed(policyContext):
        return HTTP_403

    orderRepository.updateIfBusinessRulesAllow(order, update)
    return HTTP_200
~~~

Key design points:

- **verifyAccessToken** must check signature/issuer/audience/time according to the profile, or query opaque token status via a trusted channel. Never accept any token with a JSON payload as a valid access token.
- **parseScopesAccordingToIssuerContract** only reads granted scopes and checks for **exact elements**. For instance, "orders:readall" must not mistakenly match "orders:read".
- **order.tenantId** comes from trusted server data, not by treating a tenantId supplied by the client in the URL/header as truth.
- **policyEngine.isAllowed** decides based on roles/permissions **within the right tenant** and currently active business conditions. If roles/permissions come from claims, verify they are attested by the issuer, properly tenant-scoped, and sufficiently fresh per policy.
- If caching entitlements, define **TTL and cache invalidation** to satisfy revocation requirements. The API must not default to allowing all requests when the policy store is unavailable unless an explicitly designed error-handling policy exists.
- The pseudocode omits concurrency, field-level authorization, race condition protection, and audit logging; production implementations must handle these per business requirements.

### Why Not Just Check Roles in the Controller?

A simplistic check like:

~~~text
if token.roles contains "admin":
    allow()
~~~

easily misses which tenant the role belongs to, whether it is still active, which objects the user may operate on, and whether the client has the right scope. What **admin** means must also be clearly defined: a system-wide internal administrator differs from a **tenant_admin** managing only one tenant.

In multi-tenant applications, a role may need to be represented as **(subject, tenant, role)** or in a policy store with equivalent precision, rather than as a global role string.

## 9. OAuth 2.0/OIDC and Trust Boundaries

In an OAuth 2.0/OIDC system, distinguish these components:

- **Authorization Server** authenticates or evaluates authorization under the appropriate flow, issues tokens, and decides granted scopes.
- **Client** receives and uses access tokens to call APIs; granted scopes depend on policy rather than simply whatever the client requests.
- **Resource Server** verifies access tokens intended for itself and enforces scopes and authorization policies on resources.
- **Identity Provider / OpenID Provider** in OIDC may provide an **ID token** about the authentication event to the client. The ID token serves the client's audience and purpose; APIs **do not use ID tokens in place of access tokens**.

For JWT access tokens, the Resource Server must check supported token type/profile, issuer, audience, timestamps, signature, and trusted algorithms/keys. For opaque tokens, the Resource Server can use introspection (RFC 7662) to obtain token state and attributes. In either case, role/permission info taken from a token should only be accepted under an explicit **claim contract**.

### Can a Scope Mean Different Things per Client or API?

Scope names are typically defined by the Authorization Server–Resource Server contract. If an organization has multiple APIs, overly generic names like **read** cause confusion. Naming and audience checks must be clear enough to prevent accidentally using one API's token at another API.

For example, a token with **aud=inventory-api** and **scope=orders:read** must still be rejected by the Orders API because of the **mismatched audience**, regardless of how appropriate the scope string looks.

### Client Credentials Is Not User Login

In the **client credentials** flow, the access token generally represents the application/service's permissions under Authorization Server policy. Do not assume every **sub** in an access token is a human user, or borrow the operating user's roles without an explicit delegation mechanism.

For instance, a data sync service needs the **orders:export** scope and service permissions in a specific tenant. If acting on behalf of a user, policy must distinguish the **user**, the **client**, and the **delegated context**; never infer the broadest permissions from any single claim.

## 10. Easily Confused Scenarios and How to Evaluate Them

| Scenario | Common Mistake | Correct Behavior |
| --- | --- | --- |
| User has manager role; client only granted read scope. | Allowing updates because of the manager role. | Deny update due to missing **orders:write** scope. |
| Client has write scope; user only has read permission. | Allowing updates because token has write scope. | Deny because policy does not grant update permission. |
| User manages tenant A; order belongs to tenant B. | Applying manager role system-wide. | Check role/permission assignment in tenant B and relationship to the order. |
| JWT contains old role after admin revokes permission. | Accepting role in JWT until exp without considering revocation latency requirements. | Apply status/policy checks, revocation lists, or risk-appropriate latency. |
| ID token contains roles or groups. | Sending ID token as Bearer token to Orders API. | API only accepts access tokens of the right type/audience. |
| Token issued for Inventory API has identically named scope. | Comparing only scopes, ignoring audience. | Reject token with wrong audience. |
| Scope string contains "orders:readall". | Using substring check for "orders:read". | Parse scopes per contract and match exact values. |
| Frontend hides "Approve" button. | Assuming backend needs no approval permission check. | Backend verifies permissions and policies on every sensitive operation. |

A sound design applies **deny by default**: if there is insufficient trusted data or evidence to grant access, the API denies and logs appropriately. Avoid logging raw tokens because bearer tokens can be reused if leaked.

## 11. Changes to Roles, Permissions, Scopes, and Claims Over the Token Lifecycle

The four concepts change at different rates:

- **Role assignments** may change when employees switch teams or leave a tenant.
- **Permission mappings** may change when internal regulations are updated.
- **Granted scopes** are tied to the token or authorization state, and may change on re-issuance or be restricted/revoked by Authorization Server policy.
- **Claims in a signed JWT** usually do not change until another token is issued; claims from introspection can reflect closer-to-current state, though they remain affected by caching and synchronization.

When designing policies, do not only ask "when does the token expire?"—also ask:

1. If a user's role is revoked **right now**, what is the maximum acceptable time before new requests are denied?
2. If a client loses permission to be granted a scope, how long can old tokens still be used?
3. If a tenant is locked, does the Resource Server look up current tenant status?
4. If a token is stolen or replayed, how can the system revoke or limit the window of abuse?

**Short-lived access tokens** limit the risk window but do not guarantee immediate revocation. **Introspection**, **revocation lists**, **policy lookups**, and **permission event synchronization** all involve trade-offs across performance, availability, and consistency. A **refresh token** is only for obtaining new tokens under permitted conditions; it is not unlimited business access. Depending on token theft risk, systems can apply refresh token rotation, sender-constrained tokens (DPoP/mTLS), storage protection, and anomaly monitoring.

The key is maintaining a consistent contract between **issuance data at the Authorization Server** and **access decisions at the Resource Server**, with explicitly accepted latency bounds.

## 12. Reasoning Exercise

Consider three requests to the Orders API. Assume all access tokens have valid signatures, trusted issuer, correct audience, and are unexpired:

**Scenario A.** Client has scope **orders:read**; employee has permission **order:read** in tenant A; order is located in tenant B.

**Scenario B.** Client has scope **orders:write**; employee is an **order_viewer** and currently only has permission **order:read** in the order's tenant; request is to update status.

**Scenario C.** Client has scope **orders:read**; employee has permission **order:read** for the order; request is to view details of that exact order.

**Analysis:** A must be denied unless tenant policy allows cross-tenant access. B must be denied due to missing update permission even though write scope was granted. C can be allowed **if** other conditions such as active account, resource state, and current policy are satisfied. No scenario can be fully decided based solely on token signature or role alone.

## 13. Production Implementation Checklist

When implementing API authorization, confirm:

- **Definitions:** Roles, permissions, scopes, claims, and their relationships are documented; custom strings explicitly define tenant/organization scope.
- **Trust source:** Resource Server verifies issuer, audience, signature or introspection, lifetime, and purpose-matched access token type.
- **Scope:** Each endpoint specifies explicit scope requirements; parser handles the exact claim format provided by the issuer.
- **Permission:** API verifies the action against which tenant owns the resource, who owns it, and applicable business conditions.
- **Current entitlements:** Mechanisms exist to reflect role/permission/revocation changes within defined time bounds.
- **Testing:** Tests cover missing scope, missing permission, wrong-tenant role, mid-session permission change, wrong audience, expired token, misused ID token, and direct access via another resource's ID.
- **Operations:** Audit logs record access decisions without exposing tokens; access errors return appropriate HTTP status codes, typically **401** for missing/invalid tokens and **403** for authenticated requests lacking sufficient permissions.

## Conclusion

**Role** describes a subject's organizational responsibility, **permission** expresses an allowed action on a resource, **scope** limits the OAuth access granted to a client, and **claim** is asserted information from a trusted source carried in a token or protocol response.

They are related but cannot be equated. A valid access token with matching scopes can still lack sufficient authority to read or modify a specific resource. Safe authorization decisions combine **token validation**, **scope restrictions**, **role/context-aware current permissions**, **resource policies**, and **revocation lifecycles**.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 3.3 Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
