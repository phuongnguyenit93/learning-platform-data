# Tokens Should Not Contain Privileges Exceeding the Resource

## Learning Objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, tokens serve as a link among authentication, authorization, and the OAuth 2.0/OIDC trust model. This lesson focuses on the principle: **access tokens should be issued for the right target resource, right permitted operations, and required data scope; APIs must verify actual permissions before processing each request**.

After this lesson, you will be able to:

- Distinguish a **resource server** (API receiving tokens) from a **resource instance** (a specific order, document, account, or tenant).
- Understand the differences among `aud` (who the token is intended for), `scope` (which operation categories are permitted), roles/permissions, and access policies on a specific object.
- Explain why an access token with a valid signature or an `admin` claim is not enough to access every resource.
- Design least-privilege token issuance constraining audience, scope, lifetime, and tenant context.
- Detect and prevent tokens from being misused across APIs, objects, or tenants, or forwarded across multiple services.
- Apply corresponding controls across JWTs, opaque access tokens, refresh tokens, and OAuth 2.0/OIDC scenarios.

## 1. "Resource" Has Two Layers to Distinguish

In OAuth 2.0, a **Resource Server (RS)** is the server hosting/serving protected resources, typically an API. In business terms, a **resource instance** is an individual record or specific object behind that API. These two layers have related authorization mechanisms, yet do not replace one another.

Example e-commerce system:

```text
Authorization Server: https://identity.example.com

Resource Server A: Orders API
  Audience: api://orders
  Resources: order-101 (tenant A), order-202 (tenant B)

Resource Server B: Billing API
  Audience: api://billing
  Resources: invoice-51, invoice-92, ...
```

An access token for **reading orders** may carry `aud = "api://orders"` and `scope = "orders:read"`. Those two claims **do not yet indicate** that the caller may read every order. If `order-101` belongs to tenant A while the caller is only allowed to read tenant B data, Orders API must still deny access to `order-101`.

| Control Level | Example Question | Where Is It Usually Decided? |
| --- | --- | --- |
| **Issuer / trust** | Was the token issued by an Authorization Server trusted by the API? | Resource Server verifies token / introspection endpoint. |
| **Audience** | Was the token issued **for Orders API**? | AS sets audience; Resource Server verifies. |
| **Scope / action** | Does the token carry operation rights like `orders:read`? | AS limits scope; Resource Server enforces at endpoint. |
| **Tenant / object / relation** | Is this user or service allowed to read **order-101**? | Resource Server and business authorization system. |
| **Contextual conditions** | Do order state, time, and account lock status allow the operation? | Business policy evaluated at request time. |

Therefore, saying "tokens should not contain privileges exceeding the resource" carries at least **two meanings**: tokens should not be issued with overly broad rights for target APIs/resources, and APIs must not infer access to **every object** from a valid token.

## 2. Least Privilege Is the Intersection of Multiple Conditions

A useful control model is:

> **Effective permissions on a request** = valid token ∩ matching audience ∩ sufficient scope ∩ subject/client policy ∩ object-level rights ∩ current context.

The "∩" symbol means **all conditions must hold**; this is a logical model, not a permission scoring formula. If any step denies, the API must halt processing or return a result that does not leak unauthorized resources.

```mermaid
flowchart TD
    A["Client sends Bearer access token<br/>and requests resource"] --> B{"Valid token?<br/>issuer, signature/status, expiry"}
    B -- No --> X["401 / Reject"]
    B -- Yes --> C{"Does audience include<br/>target API?"}
    C -- No --> X
    C -- Yes --> D{"Do scope / action rights<br/>satisfy requirements?"}
    D -- No --> Y["403 / Deny"]
    D -- Yes --> E{"Do tenant, owner,<br/>relations, and context match?"}
    E -- No --> Y
    E -- Yes --> F["Perform operation on<br/>the exact permitted resource"]
```

*Status codes in the diagram are illustrative. Under anti-disclosure policies, APIs may return `404` for objects whose existence must not be revealed; when lacking OAuth scopes, an appropriate Bearer `insufficient_scope` error may accompany the response.*

### Claims That Are Not Synonymous With One Another

| Claim / Attribute | Role | Must Not Infer |
| --- | --- | --- |
| `iss` | Token issuing authority. | A trusted issuer alone suffices for an API to accept any token. |
| `sub` | Subject described by token; may be user or service principal depending on flow/profile. | That this subject owns or can read every record. |
| `client_id` | Client involved in obtaining the token per profile. | That the client was granted access across all APIs. |
| `aud` | Valid token recipient(s), single or multiple audiences per contract. | That a token meant for one API can be used freely at another API. |
| `scope` / `scp` | Granted operation boundary; `scp` claim name depends on provider. | That having `orders:read` means reading every tenant and every order. |
| `roles` / `permissions` | Role/permission metadata per issuer and application model. | That an `ADMIN` claim applies system-wide without policy/resource bounds. |
| `tenant_id` | Tenant context if validated by issuer and declared in token contract. | That the tenant string in the token alone removes the need for object ownership checks. |
| `exp` | Token expiration boundary. | That an unexpired token cannot be revoked or have stale entitlements. |

Scope is not a complete authorization system. In practice, the AS may issue `orders:read` to allow **invoking read functionality**, while per-object checks are still performed by the Orders API via RBAC, ABAC, or relationship-based policies (ReBAC).

## 3. Example: An Access Token Scoped to Orders API

Suppose employee `user-42` of tenant `tenant-a` is authorized to view orders, and `sales-portal` requests an access token. After authenticating and authorizing under the appropriate OAuth flow, the AS might issue a JWT access token with an illustrative payload:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "client_id": "sales-portal",
  "aud": "api://orders",
  "scope": "orders:read",
  "tenant_id": "tenant-a",
  "iat": 1800000000,
  "exp": 1800000600
}
```

This is an **illustrative payload**, not a complete JWT or a mandatory claim format across all AS implementations. When using the RFC 9068 JWT access token profile, there are also token header requirements (such as `typ = "at+jwt"`) and profile claims. Every API must rely on its **configured token contract**, never assuming every AS uses `tenant_id` or `scope` identically.

With this token:

1. **Orders API** verifies the token was minted by a trusted issuer, signature/algorithm or verification mechanism, `aud = api://orders`, lifetime, and scope.
2. `GET /orders/order-101` requires `orders:read`. If the order belongs to `tenant-a` and `user-42` is authorized on that order, the API can return data.
3. `GET /orders/order-202` may be denied if the order belongs to `tenant-b`, despite matching `aud` and scope.
4. **Billing API** must reject the token because `aud` is not intended for Billing API, even though Billing trusts the same issuer.
5. `POST /orders` must be denied if it requires `orders:write` and the token only holds `orders:read`.

Do not turn tokens into blanket passes by stuffing privileges like `all:read`, `*:*`, or `roles = ["SUPER_ADMIN"]` merely so multiple APIs avoid defining separate permissions. Wildcard rights can make sense in tightly controlled internal mechanisms, yet increase risk when applied across resource boundaries; constrain and explicitly test them.

## 4. Why Do Overbroad Tokens Create Risk?

Suppose a service receives a token:

```json
{
  "iss": "https://identity.example.com",
  "sub": "report-service",
  "aud": ["api://orders", "api://billing", "api://users"],
  "scope": "orders:read orders:write billing:read users:admin",
  "exp": 1800003600
}
```

Tokens having multiple audiences or scopes are not **always wrong by standard**. However, for a task that only aggregates order counts, this token gives the bearer excessive rights and magnifies the blast radius if stolen.

- **Blast radius propagation:** if leaked from `report-service`, anyone holding the token can attempt calling multiple APIs or operations beyond its original purpose.
- **Confused deputy:** a highly privileged intermediary service can be tricked into executing requests from a lower-privileged party if target objects and intent are not checked.
- **Privilege escalation:** an API mis-maps `users:admin` or a generic `ADMIN` role name into administrative privileges even though the token was not intended for that function.
- **Wrong tenant context:** token carries broad rights while the system skips checking `tenantId` on data, letting tenant A users read tenant B.
- **Hard to revoke:** self-contained JWTs may remain accepted until `exp` unless the Resource Server has additional revocation or status checks.

Better design for a task that only reads order summaries:

```json
{
  "iss": "https://identity.example.com",
  "sub": "report-service",
  "aud": "api://orders",
  "scope": "orders:summary:read",
  "exp": 1800000600
}
```

Scope `orders:summary:read` is solely an **example of a custom business permission**, not a standard OAuth scope. The AS issues only scopes the client is permitted; Orders API permits it only on the required reporting endpoint. If the task does not need sensitive individual order details, the API can provide aggregated summaries instead of full records.

## 5. Boundaries of the Authorization Server and Resource Server

### 5.1. AS: Issue for the Right Resource, Right Scope

The AS knows the client, the user (if any), consent/delegation sources, and issuance policies. When receiving an access token request, the AS should:

1. **Identify subject and client** per OAuth flow: user permissions in Authorization Code differ from service-own permissions in Client Credentials.
2. **Determine target resource** using supported parameters, client registration, delegation request, and policy, rather than letting clients pick arbitrary audiences unchecked.
3. **Restrict scopes** to the intersection of client rights, user or service principal rights, resource constraints, and AS policy.
4. **Issue tokens with appropriate lifetimes**, containing only claims needed by the Resource Server.
5. **Manage state**: track sessions/consents, revoke when needed, monitor anomalous token issuance.

Example request using OAuth 2.0 **Resource Indicators** (RFC 8707), if supported by the AS:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Asummary%3Aread&resource=https%3A%2F%2Fapi.example.com%2Forders
```

The `resource` parameter explicitly specifies the target Resource Server. **It is a request that the AS must validate**, not a guarantee that the client can pick any resource. The actual `aud` value depends on the AS/RS contract: some systems use the URL in `resource` as the audience, while others map it to a registered resource identifier like `api://orders`. The Resource Server must validate against the **system-defined audience value**.

### 5.2. RS: Always Enforce Authorization Where Used

Even when the AS checked permissions at token issuance, the Resource Server still must verify:

- The token was issued by a trusted issuer for **this exact API** and is an **access token of the right type**.
- Valid `aud`, signature/algorithm, and lifetime, or a trusted introspection response showing the token is active with usable metadata.
- Required scopes/permissions for the requested action exist in the valid token.
- The subject and client are permitted to access the specific **resource instance**, factoring in tenant, owner, ACL, data state, and currently active context.

Permissions can change **after token issuance**. For data requiring near-instant revocation, relying solely on stale claims in a long-TTL JWT is insufficient; use short TTLs, live entitlement lookups, introspection, or appropriate revocation mechanisms.

## 6. Applying the Principle at the Object Layer: RBAC, ABAC, ReBAC

Suppose `GET /orders/{id}` is protected by scope `orders:read`. That is only the **first gate**:

| Model | Example Decision | What Data Is Needed? |
| --- | --- | --- |
| **RBAC** (roles) | Only employees with role `sales-reader` can call the order-viewing API. | Trusted roles in application/tenant context. |
| **ABAC** (attributes) | Only read orders in the same tenant, in the assigned region, while the account is active. | Attributes of subject, object, and context at request time. |
| **ReBAC** (relationships) | User can read an order if they are its creator, part of the handling team, or directly shared with. | Subject–resource relationships from an authoritative data source. |

A system can combine all three. What is critical is evaluating permissions on the **actual requested resource** using trusted data; never read `tenantId` passed by the client in path/query and treat it as entitlement.

### Anti-IDOR/BOLA API Example

This is Java pseudocode illustrating design, **not a specific Spring Security API**:

```java
OrderDetails getOrder(String orderId, HttpRequest request) {
    // Middleware verifies signature/issuer/audience/expiration or introspection.
    VerifiedAccessToken token = resourceServer.authenticate(request);

    requireAudience(token, "api://orders");
    requireScope(token, "orders:read");
    requireTokenType(token, "access_token");

    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    // Use tenant from DB resource and verified identity.
    // Never trust client-passed tenantId or ownerId to self-grant permissions.
    boolean canRead = authorizationService.canReadOrder(
        token.subject(),
        token.clientId(),
        token.tenantContext(),
        order.tenantId(),
        order.ownerId(),
        order.status()
    );

    if (!canRead) {
        throw new ForbiddenException();
    }
    return mapToAuthorizedView(order);
}
```

Unsafe example:

```java
// WRONG: check only scope, then fetch any order using client-supplied ID.
if (token.hasScope("orders:read")) {
    return orderRepository.findById(request.orderId());
}
```

This flaw is commonly called **Broken Object Level Authorization (BOLA)** or **Insecure Direct Object Reference (IDOR)**: callers simply swap the ID in the URL to access others' data if the API omits per-object permission checks.

When implementing, push tenant/permission predicates into the query or data access layer where possible (e.g., lookup order by `orderId` **and** permitted tenants/subjects), while re-checking write operations at mutation time to prevent race conditions. Role names in tokens can support coarse checks, yet dynamic data policies require sufficiently fresh data sources.

## 7. Multiple APIs and Intermediary Services: Never Forward Privileges Arbitrarily

Distributed systems often involve this flow:

```mermaid
sequenceDiagram
    autonumber
    participant Client as Sales Portal
    participant AS as Authorization Server
    participant Orders as Orders API
    participant Billing as Billing API
    Client->>AS: Request token for Orders API
    AS-->>Client: Token A (aud=api://orders)
    Client->>Orders: GET /orders/101 + Token A
    Orders->>Orders: Check token, scope, object policy
    Note over Orders,Billing: Token A cannot implicitly be used at Billing
    Orders->>AS: Request suitable token for Billing<br/>(if allowed by policy)
    AS-->>Orders: Token B (aud=api://billing, narrow scope)
    Orders->>Billing: Call API + Token B
    Billing->>Billing: Check Token B and Billing policy
    Billing-->>Orders: Only permitted Billing data
    Orders-->>Client: Permission-filtered result
```

The diagram only illustrates obtaining **an appropriate token**: depending on the system, Orders API may use token exchange (RFC 8693), a grant suitable for service identity, or another delegation mechanism. Token conversion **is not automatically permitted**; the AS must evaluate delegation policy, actor identity, target, and destination scopes.

**Never forward Token A directly to Billing API** hoping Billing accepts it because both APIs share the same issuer. A Resource Server may trust the right issuer yet still must reject tokens lacking a matching audience. Token A forwarded to the wrong recipient both risks leaking the token and enables *confused deputy* bugs if the downstream API skips audience enforcement.

### Downscoping and Token Exchange

When a service only needs a subset of the original request's privileges, it should request a narrower token per supported contract:

| Input | Desired Output |
| --- | --- |
| Client has permission to call Orders API to process `order-101`. | Token usable only at Billing API for business operations tied to `order-101`, with minimal scope and lifetime. |
| Service has permissions `orders:read orders:write`. | Token for reporting job carries only `orders:summary:read`. |
| API receives request on behalf of user. | Downstream token reflects delegation/actor chain per policy, never silently elevating to service admin rights. |

In OAuth Token Exchange (RFC 8693), `subject_token` and `actor_token` can represent delegation/impersonation per profile. This **is not** copying all rights from the input token to the output token: the AS must still check whether the client may request exchange, the target resource/audience, and resulting permissions. Not all providers support identical claim structures.

An aggregating API must apply **least privilege for the task**, avoiding using system-privileged credentials to "elevate" requests from low-privilege users.

## 8. Granting Privileges by Client, User, and Tenant

Two OAuth flows typically yield **different sources of authority**:

| Flow | Where Do Permissions Come From? | Rules When Calling Resources |
| --- | --- | --- |
| **Authorization Code (with PKCE where applicable)** | User permissions/delegation, client, AS and API policies. | API verifies user, scope, audience, and object permissions; client cannot use user token to exceed user rights. |
| **Client Credentials** | Application or service principal rights, AS policy. | No end-user context by default; API constrains by client identity and service data scope. |

For example, an accounting worker is granted `billing:read` via client credentials. That **does not allow** the app to use the worker token to read a user's personal profile via `GET /users/{id}`. Even if one API hosts multiple endpoints in the same process, design audiences and policies along clear resource boundaries.

In multi-tenancy, never treat the `tenant_id` claim by itself as the entirety of authorization. The AS must mint that claim from trusted data if used; the Resource Server must verify that the resource belongs to that tenant and the subject holds corresponding permissions. When a user may access multiple tenants, the active tenant context must bind to session/token/policy and the actual object—never let a query parameter unilaterally decide it.

### An "Admin" Role Must Have Explicit Scope

An `ADMIN` role can mean very different things:

- Configuring settings for **tenant A**.
- Managing orders within the **sales department**.
- Administering the identity system across the **entire AS**.

Never automatically treat these three roles as equivalent. Claims may use explicit identifiers like `tenant-admin:tenant-a` per contract, or tokens may carry only role IDs while the API looks up role scope from an authoritative source. When policies are dynamic and risk is high, minimize static privilege info in JWTs and evaluate at the Resource Server or a centralized PDP.

## 9. JWT, Opaque Token, Refresh Token, and ID Token: Where Do Permissions Live?

| Token | What Does It Contain / Represent? | Usage Boundaries |
| --- | --- | --- |
| **JWT access token** | Set of issuer-signed claims, potentially including audience, scope, client, subject, expiration. | Resource Server verifies token and checks policy; reject out-of-contract claims or wrong audience. |
| **Opaque access token** | An opaque reference string; contents cannot be inferred locally. | Resource Server calls trusted introspection endpoint (RFC 7662), verifying `active`, audience/scope, and permissions. |
| **Refresh token** | Credential for client to request new access tokens at AS per policy. | Never send to Resource Servers or treat as direct data read/write rights; protect and revoke strictly. |
| **OIDC ID Token** | Contains end-user authentication claims for OIDC clients. | Never use as OAuth access token at APIs; audience and purpose differ. |

**Validly signed JWT ≠ permitted access.** Signatures verify origin and integrity when keys belong to the right issuer; token usage must also satisfy issuer, audience, expiry, token type, scope, and resource permissions.

**Opaque token `active = true` ≠ all permissions granted.** AS introspection may return audience/scope/client info per contract; APIs must not infer that `active` status means the token was issued for their API. If required info to prove permission is absent, deny per policy or fix the introspection contract—never guess.

**Privilege revocation is a lifecycle problem.** If a user loses document viewing rights after a JWT was minted, an API relying solely on old roles in the token may still accept it until `exp`. Design for appropriate consistency: short-lived tokens, dynamic permission checks at the API, session/introspection checks, or denylists when needed. Authorization decision caches must have reasonable lifetimes and refresh upon privilege changes.

## 10. Limiting Damage When Tokens Are Stolen or Replayed

An overly broad token makes theft far more dangerous. The *least privilege* principle does not replace transport and storage security:

1. **Narrow audience:** one API or minimal set of APIs per design; prevent tokens from working across unrelated systems.
2. **Narrow, explicit scopes:** avoid wildcards unless needed; separate read, write, delete, approve; bind permissions to resource types.
3. **Reasonable TTL:** short-lived access tokens based on risk and performance; do not lengthen lifetimes merely to avoid refreshing/re-acquiring tokens.
4. **Prevent token exposure:** HTTPS, never place bearer tokens in URLs, never write tokens/credentials into logs, never forward tokens indiscriminately across services.
5. **Sender-constrained tokens where suitable:** mTLS certificate-bound access tokens (RFC 8705) or DPoP (RFC 9449) reduce reuse of copied tokens if both AS and RS validate proof of key possession properly.
6. **Revocation and monitoring:** watch for anomalous usage per client/resource, maintain invalidation procedures, credential rotation, and handling for already-issued tokens. Rotating a client secret does not automatically revoke all old access tokens.

With **bearer tokens**, anyone holding the token can attempt using it until rejected. Limiting scope and audience reduces blast radius, though it is not a complete anti-replay control. When security demands are high, combine sender-constraining with detection/revocation policies.

## 11. Implementation Pattern: Simultaneously Checking Audience, Scope, and Object Policy

Assume Orders API accepts JWT access tokens from:

```yaml
trustedIssuer: "https://identity.example.com"
expectedAudience: "api://orders"
acceptedTokenKind: "access_token"
requiredScopeForGetOrder: "orders:read"
```

This is solely an **illustrative configuration**, not a specific framework's schema.

Safe processing flow:

```text
Request GET /orders/order-101
  1. Verify token matches issuer, signature, algorithm, expiration, and type.
  2. Check aud contains api://orders.
  3. Check scope contains orders:read.
  4. Fetch order-101 from an authoritative data source.
  5. Check tenant, owner/assignee, state, and current policy.
  6. Return only fields permitted to be viewed.
```

The critical part in steps 4–5 is **object-level permission**. An attacker must not be able to swap `order-101` for `order-202` to read other data, even with a valid bearer token carrying `orders:read`.

### Negative Checks Required in Tests

| Input Scenario | Expected Outcome | Reason |
| --- | --- | --- |
| Valid token, `aud = api://orders`, sufficient scope, user allowed to read `order-101`. | Allow per policy. | Matching API, action, and object. |
| Unexpired token, yet `aud = api://billing`. | Reject. | Wrong target recipient. |
| Token with right audience, yet only `orders:read` calling delete order endpoint. | Deny, typically 403. | Missing operation permission. |
| Token with right audience and scope, `order-202` belongs to another tenant. | Deny, may return 404 per policy. | No permission on the object. |
| Token has `ADMIN` role of tenant A, yet requests tenant B resource. | Deny. | Role does not cross tenant boundaries. |
| Token from unknown issuer despite matching `aud` and scope. | Reject. | Untrusted issuing source. |
| Expired JWT, despite valid scope and object. | Reject, typically 401. | Token is no longer valid. |
| Opaque token introspection returns `active=true` without proving matching audience. | Reject or require completing validation contract. | `active` alone does not prove permission for this API. |
| Validly signed OIDC ID Token with real user `sub` sent instead of access token. | Reject. | Wrong token purpose. |
| Old token containing removed role, resource requires immediate privilege revocation. | Deny after checking current status/dynamic rights. | Stale token claims do not override current permissions. |

## 12. Practice Scenario

A system has three Resource Servers:

```text
Orders API:     aud = api://orders;  scopes = orders:read, orders:write
Billing API:    aud = api://billing; scopes = billing:read, billing:approve
Document API:   aud = api://docs;    scopes = docs:read, docs:share
```

User `u-15` belongs to tenant A, is permitted to read order `O-1` of tenant A, and is not permitted to read `O-2` of tenant B. Client `portal-app` obtains an access token with `aud=api://orders` and scope `orders:read`.

**Questions:**

1. The client uses that token to call `GET /billing/invoices`. What must Billing API check first and how should it respond?
2. The client uses that token to call `GET /orders/O-2`. Why is scope `orders:read` not enough to allow it?
3. The client wants to share a document via Document API. Should it forward the existing Orders token? If not, what conditions are required to obtain a token for Document API?
4. The user holds role `tenant-admin` for tenant A. Can that role be treated as admin rights on tenant B?
5. An intermediary service needs to approve an invoice on behalf of the user. Why might using the service's own Client Credentials token carrying `billing:approve` cause an authorization flaw if policy requires an authorized user approver?
6. After the AS issued a 30-minute JWT, the user's permission to view `O-1` is revoked. What designs allow the system to deny access sooner?

**Suggested Answers:**

1. Billing must verify issuer, token type, lifetime, and especially audience; `api://orders` does not match Billing, so reject it.
2. `orders:read` only grants permission to invoke read operations. Orders API must verify which tenant object `O-2` belongs to and whether user `u-15` has an access relationship.
3. Do not forward wrong-audience tokens. The client must obtain a token from the AS for Document API with scope `docs:share` per user/client permissions and applicable policy.
4. No. Admin privileges are scoped; the Resource Server must verify the matching tenant.
5. Client Credentials expresses the application's privileges, and does not implicitly prove the user authorized or qualifies for approval. A controlled delegation/on-behalf-of mechanism or appropriate business decision is required.
6. Use per-request dynamic permission/ACL checks (or short-TTL caches), introspection/session status, or appropriate token revocation measures combined with short-lived access tokens.

## 13. Design and Operations Checklist

- [ ] Clearly identify every Resource Server and accepted audience; AS grants only audiences the client/subject may request.
- [ ] Define scopes by action/resource, separating sensitive privileges from routine read permissions.
- [ ] Separate token validation (issuer/signature/expiry/type/audience) from object policy checks, while requiring both.
- [ ] Bind permissions by tenant, owner, relationships, and record status; protect every endpoint fetching objects by ID.
- [ ] Never treat a generic `ADMIN` role as global without an explicit contract boundary.
- [ ] Avoid forwarding bearer tokens across APIs; use token exchange/downscoping where supported and authorized.
- [ ] Distinguish service principal rights (Client Credentials) from user rights (delegated access).
- [ ] Design caching, TTL, revocation, and entitlement updates to avoid honoring stale rights.
- [ ] Never put tokens/secrets into logs or URLs; enforce HTTPS and consider sender-constrained tokens when warranted.
- [ ] Test wrong issuer, wrong audience, missing scope, cross-tenant access, IDOR/BOLA, expired tokens, wrong token types, and revoked permissions.

## Foundational References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, scopes, clients, and grants.
- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** bearer token usage and authentication/scope errors.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking status and metadata of opaque access tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** requesting access tokens for target Resource Servers.
- **RFC 8693 — OAuth 2.0 Token Exchange:** AS policy-governed token exchange mechanism.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and rules for JWT access tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** tokens bound with proof of key possession.

**Key Takeaway:** An access token must carry **just enough privilege for its granted purpose**, without spilling over into unrelated APIs, actions, or datasets. `aud` restricts the **target API**, scope restricts the **operation category**, while rights on **each resource instance** must be evaluated by the Resource Server. A token with a valid signature and unexpired lifetime can—and often must—be denied when a request crosses resource permission boundaries.
