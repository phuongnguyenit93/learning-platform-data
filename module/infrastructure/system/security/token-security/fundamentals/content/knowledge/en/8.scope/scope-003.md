# Scope by Resource Server

## Learning Objectives

In the **Scope** chapter of the token security module, an essential principle is: an access token with a matching scope **only has meaning within the scope of the Resource Server (API) for which the token was issued**. Two APIs accepting the same scope string does not mean they can share a token or interpret that string as the same permission.

After this lesson, you will be able to:

1. Explain the relationship between **Authorization Server**, **Resource Server**, **client**, **scope**, **audience**, and **resource indicator** in OAuth 2.0/OIDC.
2. Design authorization scopes per API without creating unintended shared privileges across services.
3. Describe how a client requests a token for a target resource and how a Resource Server validates the token using JWT or opaque tokens.
4. Distinguish **a valid token at an API**, **sufficient scope to request an operation**, and **permission on a specific record/tenant**.
5. Identify wrong-audience token forwarding, same-named scopes with different semantics, over-scoped tokens, missing service checks, and bearer token replay risks.

## 1. Scope Does Not Exist Independently of the Receiving API

**Scope** represents the access boundary granted to a client when accessing resources. In OAuth 2.0, scopes are typically strings like `orders:read`, `orders:write`, or `payments:refund`. Their meaning is agreed upon by the **Authorization Server (AS)** and the **Resource Server (RS)** under a specific security contract.

Consider an e-commerce system comprising:

- **Orders API**: reads and manages orders.
- **Billing API**: views invoices and processes refunds.
- **Profile API**: views and edits account information.

Example issuance policy:

| Resource Server | Audience Used in Example | Defined Scopes | Meaning at Target API |
|---|---|---|---|
| Orders API | `orders-api` | `orders:read` | Can request reading orders permitted to view. |
| Orders API | `orders-api` | `orders:write` | Can request creating/updating orders per business policy. |
| Billing API | `billing-api` | `billing:read` | Can request reading invoices permitted to view. |
| Billing API | `billing-api` | `payments:refund` | Can request issuing a refund if approval policies are met. |
| Profile API | `profile-api` | `profile:read` | Can request reading profiles permitted to view. |

A token carrying `scope=orders:read` and `aud=orders-api` **must not** be used by Billing API to authorize reading invoices. Even if both APIs trust the same AS and use the same signing key pair, **audience** must still be verified independently from scope.

> **Principle:** scope answers "what category of operations is permitted to be requested?", audience answers "which recipient is the token intended for?", and the API's authorization policy answers "which specific resource may the principal act upon?".

### Do Not Treat Scope Names as Global Permissions

An AS can define scopes according to each system's own policy. The string `read` in API A may carry a completely different meaning from the string `read` in API B. Using overly generic names makes designers prone to **scope confusion**: a new API accepts another API's token simply because both check `read`.

Structured names like `orders:read` or `billing:read` are usually easier to manage, **but prefixed names do not replace audience verification**. There is no universal OAuth rule that automatically links the string `orders:read` to the URL of Orders API; this relationship must be explicitly defined by the AS and RS.

## 2. Distinguishing Scope, Audience, Resource Indicator, and Resource Permissions

These elements are related but serve different steps:

| Element | Involved Parties | Role |
|---|---|---|
| **`scope`** | Client proposes; AS decides issuance; RS checks | The set of authorization boundaries indicating which actions may be requested. |
| **`resource` (resource indicator)** | Client sends to AS when supported by the profile | Identifies the target resource or service the client wants a token to access. |
| **`aud` (audience)** | AS attaches to token/metadata; RS compares | Binds the token to one or more permitted recipients. |
| **`iss` (issuer)** | AS issues; RS verifies | The issuing authority configured as trusted by the RS. |
| **Principal/subject** | AS provides info; RS establishes identity | The entity being authorized; may be a user or an application/service. |
| **Resource authorization** | RS and business data | Whether the principal has permission for the specific record, tenant, state, and action. |

A **resource indicator** in RFC 8707 is a way for a client to tell the AS "I want a token intended for this resource." For example:

~~~text
resource=https://api.example.test/orders
~~~

The `resource` value is included in the authorization/token request per protocol when supported by the AS. The AS relies on policy to issue a token restricted to the right target resource. In this lesson's example, the AS maps the resource `https://api.example.test/orders` to the audience `orders-api`. **This is an illustrative convention:** in another system, audience might be the URI itself or another identifier per contract; never assume the `resource` value always equals the `aud` string.

In a JWT access token, `aud` may be a string or an array depending on the profile. With opaque tokens, audience information may come from **token introspection** or a trusted state store. **Not every access token is a JWT.**

### Three Independently Verified Boundaries

Suppose a token has been verified as coming from a trusted AS:

~~~text
iss   = "https://auth.example.test"
aud   = "orders-api"
scope = "orders:read"
sub   = "user-123"
~~~

The RS must still evaluate:

1. **Recipient boundary:** did the request actually arrive at `orders-api`? Billing API must reject this token.
2. **Operation boundary:** does `orders:read` allow calling `DELETE /orders/42`? No, deleting requires a different permission.
3. **Object boundary:** is `user-123` permitted to read **order 42** belonging to another subject or tenant? No, unless a specific delegation policy permits it.

A valid JWT signature or introspection returning `active=true` does not bypass these three checks.

## 3. An Access Token Issuance Flow by Resource Server

Suppose a client wants to call **Orders API**, and the AS supports Resource Indicators (RFC 8707) with the mapping convention described above.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Client as Shop Client
    participant AS as Authorization Server
    participant Orders as Orders API
    participant Billing as Billing API
    User->>Client: Wants to view orders
    Client->>AS: Authorization request: scope=orders:read, resource=Orders URI, PKCE
    AS->>User: Authenticate / obtain authorization decision when needed
    AS-->>Client: Authorization code
    Client->>AS: Exchange code at token endpoint (PKCE)
    AS-->>Client: Access token for Orders API
    Client->>Orders: GET /orders + Bearer access token
    Orders->>Orders: Verify iss, aud, scope, and data permissions
    Orders-->>Client: Permitted order data
    Client->>Billing: Attempt to reuse Orders token
    Billing-->>Client: Reject due to wrong audience
~~~

Example **abbreviated authorization request**, illustrating only the relevant parameters:

~~~http
GET /authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders&state=<STATE_PLACEHOLDER>&code_challenge=<PKCE_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

Real applications must handle `state`, `redirect_uri`, `code_verifier`/`code_challenge`, and other security requirements per the chosen flow. **Not every AS supports the `resource` parameter**; when unsupported, specifying the target API must be established through another trusted system contract (e.g., client configuration, grant type, or dedicated audience-issuance mechanism), never by assuming scope alone binds the token.

A JWT access token the AS might issue in this illustrative model:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
~~~

This is only an **illustrative payload**, not a real token and unusable for authentication without proper cryptographic protection. Time claims are NumericDate (Unix seconds). If the AS issues an **opaque token**, the client cannot see the claims; the RS verifies through a trusted source to obtain audience, scope, and required status.

### What the Client Requests Differs from What the AS Grants

If the client requests `orders:read orders:write`, the AS might grant only `orders:read`. The client must rely on the **actually granted scopes** and handle missing permissions rather than treating the initial requested scope string as truth.

When using a refresh token, the scope of the new token must also obey authorized limits and AS policy; refreshing is not a secret way to escalate scope to higher privileges.

## 4. Designing Scope Namespaces Across Multiple APIs

A large system needs to clearly manage **which domain/API each scope belongs to**. There are three common strategies:

| Strategy | Example | Trade-off |
|---|---|---|
| **Generic names** | `read`, `write` | Easy to reuse, but hard to distinguish semantics; prone to scope confusion across multiple RSs. |
| **Domain-and-action names** | `orders:read`, `billing:read` | Easy to audit; usually suitable when the AS issues tokens for multiple APIs. |
| **Granular business names** | `orders:cancel`, `payments:refund`, `reports:export` | Clearer and narrower permissions, though more scopes require governance and documentation. |

**Creating more scopes is not automatically safer.** Real business boundaries should guide the design: some operations can share a permission, while others like refunds or exporting sensitive data should have separate scopes and additional condition checks.

A minimal contract template between AS and RS:

~~~yaml
# Illustrative contract description; not an executable config file.
resource_servers:
  orders:
    resource_indicator: https://api.example.test/orders
    audience: orders-api
    accepted_scopes:
      - orders:read
      - orders:write
      - orders:cancel
  billing:
    resource_indicator: https://api.example.test/billing
    audience: billing-api
    accepted_scopes:
      - billing:read
      - payments:refund
~~~

The contract documentation should specify:

1. **RS identifiers:** trusted issuer, resource indicator (if used), audience, and API endpoints.
2. **Scope catalog:** syntax, meaning, protected actions, and which principals/clients may request them.
3. **Issuance policy:** consent where needed, supported grants, least privilege, and access token lifetime.
4. **Enforcement policy:** which API checks the scope, object-level permissions, tenant, and business exceptions.
5. **Change rules:** adding/removing/redefining scopes, legacy client compatibility, and revocation strategy for issued tokens.

Do not use rules like "having the `admin` scope grants all permissions" when the system has multiple APIs and tenants. Clearly specify what `admin` (if it exists) means, which RS it belongs to, and which additional conditions constrain it.

## 5. Can One Access Token Target Multiple Resource Servers?

**Yes, if the AS intentionally supports it and the RSs accept it under a shared trust policy.** Not every token is required to have only a single audience. However, issuing multi-audience tokens increases the number of services where a leaked bearer token can be used.

### Illustrative Multi-Audience Token

~~~json
{
  "iss": "https://auth.example.test",
  "aud": ["orders-api", "reporting-api"],
  "scope": "orders:read reports:read",
  "sub": "user-123",
  "exp": 1893456900
}
~~~

This token **should only** be issued if the AS has transparent scope/audience issuance rules and both RSs are designed to interpret claims accurately. Each RS must accept only scopes defined for itself and never infer permissions from another RS's scopes.

### Why Per-API Tokens Are Usually Preferred

- **Reduced damage on leakage:** an `orders-api` token cannot be used to call `billing-api` when Billing checks audience properly.
- **Clear intent:** no need to disambiguate which scope belongs to which API in complex audience sets.
- **Context-specific verification and revocation:** TTL, session policy, anomaly detection, and sensitive permissions can differ between APIs.
- **Avoids accidental privilege sharing:** a component that only needs to read orders does not need to receive a token that also carries refund permission.

This does not mean "multiple audiences are always wrong"; the choice depends on security policy, API structure, and the standards/profiles in use. The crucial point is that **the AS must issue deliberately and the RS must verify the exact intended recipient**.

## 6. How Does a Resource Server Verify Scope and Audience?

At the RS, decisions should be layered; never merely split a scope string from an unverified JWT.

~~~mermaid
flowchart TD
    A["Request to Orders API"] --> B{"Token present and well-formed?"}
    B -- No --> X["401 Unauthorized"]
    B -- Yes --> C{"Verify issuer source and token?"}
    C -- No --> X
    C -- Yes --> D{"Does aud contain orders-api? Right token type and still valid?"}
    D -- No --> X
    D -- Yes --> E{"Is required scope for action granted?"}
    E -- No --> Y["403 Forbidden"]
    E -- Yes --> F{"Does principal have permission on specific order/tenant?"}
    F -- No --> Y
    F -- Yes --> G["Allow operation within scope"]
~~~

### JWT Access Token

If the token is a JWT, use a trusted JWT/JOSE library to:

- Verify the signature against the key set matching the **configured trusted issuer**, restrict allowed algorithms, and check `iss`.
- Check `aud` against the **expected value of the current RS**; handle string/array formats per profile without substring matching.
- Check `exp`, `nbf`, access token type, status if early revocation rules apply, and sender-binding proof if the token requires DPoP/mTLS.
- Only after these steps, extract `scope` or permission claims defined in the contract for authorization.

In the JWT access token profile of RFC 9068, `scope` is represented per the profile's rules when scopes are granted. Do not allow arbitrary claim shapes or default to `scope=admin` when a required field is missing.

### Opaque Access Token

If the token is opaque, the RS cannot infer scope/audience by looking at prefixes or string length. The RS typically uses **token introspection** (RFC 7662), or a properly designed and protected lookup system, and checks the response:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456900
}
~~~

This is an **illustrative response**, not real data. The RS trusts only results from a trusted endpoint/state store over an authenticated and secured channel. `active=true` **is not enough**: audience, scope, and resource permissions must still be checked. If a contract-required attribute is missing, **do not allow by default**.

Introspection caching can delay revocation effects; the AS/RS must agree on cache duration and permission-update requirements.

### Pseudocode for Orders API

~~~text
handle(GET /orders/{orderId}, request):
    rawToken = parseBearerAuthorization(request)
    if rawToken missing or malformed:
        return 401

    policy = trustedResourceServerPolicy("orders-api")
    verified = validateAccessToken(rawToken, policy)
      # JWT: verify issuer, signature, key/alg, aud, exp, nbf, type
      # opaque: trusted introspection + active + metadata
    if verified invalid:
        return 401

    if policy.requiresSenderProof and not validateSenderProof(request, rawToken):
        return 401
    if not verified.scopes.containsExact("orders:read"):
        return 403

    order = ordersRepository.find(orderId)
    if order not found:
        return 404
    if not policy.canReadOrder(verified.principal, order):
        return 403  # 404 may be used per resource-hiding policy

    return 200 with authorized order fields
~~~

Here, `verified.scopes` must be a scope set **normalized from verified data**. Perform **exact** matching against the granted list: never use `scopeString.contains("read")` because a token with `reports:read` proves nothing about `orders:read`.

## 7. Granted Scope Does Not Replace Per-Object Permissions

Suppose an access token is valid for Orders API:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "tenant_id": "tenant-a",
  "exp": 1893456900
}
~~~

Meanwhile, the order requested to be read is:

~~~json
{
  "id": "order-42",
  "ownerId": "user-999",
  "tenantId": "tenant-b",
  "status": "PAID"
}
~~~

The token passes issuer, signature, audience, expiration, and scope checks, yet the user **must not read order-42** without explicit cross-tenant authorization. The policy may simultaneously require:

~~~text
scope includes orders:read
AND principal.tenant == order.tenant
AND (
    principal.subject == order.owner
    OR principal has delegated orders:read:any in this tenant
)
~~~

**Scope is usually an API/action-level permission boundary, not a certificate of access for every record.** The system must enforce BOLA/IDOR, ownership, tenant, delegated relationships, and data state checks where the operation executes. An `admin` role in tenant A does not make the principal an admin in tenant B.

### Java Policy Example (Without Implementing a Custom JWT Verifier)

The snippet below illustrates only **permission checking after the security layer has verified the token**:

~~~java
import java.util.Objects;
import java.util.Set;

record VerifiedPrincipal(
    String subject,
    String tenantId,
    Set<String> scopes,
    Set<String> permissions
) {}

record Order(String id, String ownerId, String tenantId) {}

final class OrderPolicy {
    static boolean mayRead(VerifiedPrincipal principal, Order order) {
        if (principal == null || order == null
                || principal.scopes() == null
                || !principal.scopes().contains("orders:read")) {
            return false;
        }
        if (principal.tenantId() == null
                || principal.tenantId().isBlank()
                || !Objects.equals(principal.tenantId(), order.tenantId())) {
            return false;
        }
        boolean owner = principal.subject() != null
                && Objects.equals(principal.subject(), order.ownerId());
        boolean delegatedRead = principal.permissions() != null
                && principal.permissions().contains("orders:read:any");
        return owner || delegatedRead;
    }
}
~~~

`VerifiedPrincipal` must be constructed from a **verified security context**, where tenant permissions are obtained or verified from a trusted source. When permissions can change while a token remains valid, appropriate freshness and revocation mechanisms are needed. Read permission does not automatically grant update/delete permissions on the order.

## 8. Microservices: Is Forwarding a Token to Another API Correct?

Suppose a client calls Orders API, and Orders API needs to call Billing API to calculate balance due. Two relationships must be separated:

1. **Client → Orders API:** access token for `orders-api` with `orders:read`.
2. **Orders API → Billing API:** Orders API's identity and permissions when calling `billing-api`, or an *on-behalf-of* user delegation form supported by the AS.

**Forwarding the incoming access token verbatim** from Orders to Billing is usually wrong if `aud=orders-api`. Billing API must reject it, even if the JWT shares the same AS signature and has an order-reading scope.

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant Orders as Orders API
    participant AS as Authorization Server
    participant Billing as Billing API
    Client->>Orders: Bearer token aud=orders-api
    Orders->>Orders: Verify and authorize order access
    Orders->>AS: Request token for billing-api via allowed flow
    Note over Orders,AS: May be client credentials or token exchange
    AS-->>Orders: Access token aud=billing-api, appropriate scope
    Orders->>Billing: Bearer token aud=billing-api
    Billing->>Billing: Verify token, scope, and business permissions
    Billing-->>Orders: Only permitted data
~~~

Options depend on the trust relationship:

| Approach | When Appropriate | What Must Be Controlled |
|---|---|---|
| **Dedicated service token** (e.g., `client_credentials`) | Orders calls Billing with **service identity** and permissions granted to the service. | Never turn service permissions into user permissions; check business rules and tenant. |
| **Token exchange** (RFC 8693) | AS supports exchanging a token to issue a new token for target audience/scope per policy. | Do not expand permissions; maintain subject/actor trace and proper delegation. |
| **Profile-specific on-behalf-of** | Permissions depend on the original user and the AS provides a corresponding delegation mechanism. | Distinguish user, client, actor; restrict audience/scope, prevent confused deputy. |

**Token exchange is not "the client editing the `aud` claim itself."** It is a transaction with the AS to evaluate policy and issue a new token. Not every system supports RFC 8693. When no suitable mechanism exists, design clear service boundaries rather than disabling audience checks "just to make it work."

### Is Checking Scope at the Gateway Enough?

An API Gateway can validate tokens, route requests, or enforce coarse-grained policies. However, the service owning the data is usually what knows **which order belongs to which user and tenant**. If only `orders:read` is checked at the gateway and the service returns any order ID, the system still has a BOLA vulnerability. The Resource Server holds final responsibility for permissions on its data.

## 9. Narrowing Scope, Revocation, and Preventing Token Abuse

### Least Privilege per Resource Server

- Clients request only scopes needed for the current feature, e.g., `orders:read` when only displaying orders.
- AS grants only scopes allowed for the **client, principal, target resource**, and authorization policy.
- RS accepts only scopes intended for itself and checks permissions/ownership for each operation.
- For sensitive operations like `payments:refund`, consider short TTLs, current permission checks, additional approvals, and separation of duties.

### Refresh Tokens Are Not a Way to Bypass Scope Boundaries

A **refresh token** is used at the token endpoint to obtain a new access token, never sent directly to business APIs. Refreshing must not allow a client to arbitrarily **escalate scope beyond authorized permissions**. When a user's permissions are revoked, the AS/RS must design invalidation or update rules for tokens, session state, and caches with acceptable latency.

### Scope and Audience Limit Damage, Not Replay by Themselves

A copied bearer access token can be replayed by an attacker while valid. **Narrow scope** reduces the types of actions that can be abused; **narrow audience** reduces the number of APIs that accept the token; **short TTL** reduces the exploitation window. Yet if an attacker sends the token to the right RS with the right scope before expiration, the request can still be accepted.

Additional measures include:

- HTTPS/TLS; never place bearer tokens in URLs, logs, analytics, crash reports, or support tickets.
- Platform-appropriate storage; reduce XSS capability to read tokens in browsers and protect refresh tokens.
- Revocation policies, session tracking, anomaly detection, and appropriate cache latency.
- **DPoP** or **mTLS certificate-bound access tokens** when needed to bind the sender to a key/certificate; the RS must validate the corresponding proof.

Signed JWTs and introspected opaque tokens are two token implementation approaches; **neither alone completely solves theft and replay risks**.

## 10. Error Responses and Operability

When enforcing policy at the RS, distinguish verification errors from missing-permission errors:

| Case | Typical Response | Notes |
|---|---|---|
| Missing token, invalid signature, wrong issuer, expired, or wrong audience | **401 Unauthorized** | For bearer tokens, `WWW-Authenticate` and `invalid_token` may be used appropriately. |
| Valid token but missing scope for action | **403 Forbidden** | May use `insufficient_scope` and indicate required scope per policy. |
| Valid token, sufficient scope, but not permitted to view specific order/tenant | **403** or **404** | 404 can help avoid disclosing the existence of the resource. |
| RS cannot verify token because introspection/JWKS source fails | **Deny access** | May return an appropriate temporary error; never allow through because verification service failed. |

Example missing-scope response per RFC 6750:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:read"
~~~

The client may need to request new scopes **through an appropriate authorization flow**. Repeatedly refreshing tokens will not fix missing permissions. Avoid automatically requesting overly broad scopes "just to avoid errors"; resolve the exact action and resource instead.

When logging authorization decisions, record **RS**, **action**, **denial reason code**, **verified principal**, and permitted resource info, while **never logging raw tokens**. Distinguish metrics such as "audience mismatch," "insufficient scope," and "wrong tenant" to detect misconfigurations or anomalous behavior.

## 11. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
|---|---|---|
| "Having `scope=read` lets you read every API." | Scopes have contract-specific semantics and are valid only within the issued RS scope. | Verify audience first, then check the current API's scopes. |
| "`orders:read` automatically proves `aud=orders-api`." | A scope string is not an audience verification mechanism. | AS/RS must specify and verify audience independently. |
| "Signed by the same AS means all services use the token alike." | Ignores intended recipient and token substitution risks. | Each RS checks its own `aud`. |
| "Resource indicator always equals the `aud` string." | Mapping is defined by AS/profile, not automatically identical strings. | Document resource URIs and expected audiences. |
| "The AS must grant every scope the client proposes." | The AS may reject or issue a narrower scope set. | Use the **actually granted** permissions. |
| "Having API read permission means reading every record." | Ignores owner, tenant, and business permissions. | Enforce object-level authorization at the RS. |
| "If API Gateway checked scope, the service doesn't need to check the order." | Gateways usually lack full resource context. | Enforce permissions in service/data layers. |
| "Forwarding an Orders token to Billing is fine." | Token may have the wrong audience and create a confused deputy. | Obtain a target-specific token or use token exchange per policy. |
| "Multiple audiences are always wrong." | Some architectures support it intentionally. | Strictly control issuer, audience, scope, and risk model. |
| "A JWT with `jti` or narrow `scope` cannot be replayed." | Does not stop someone holding the bearer token from reusing it at the right API. | Protect tokens, limit TTL, revoke, and use sender-constrained tokens if needed. |

## 12. Practice Scenarios

**Scenario A — Right Scope, Wrong API.** Client sends a token with `aud=orders-api` and `scope=orders:read` to Billing API. Billing successfully verifies the AS signature. Should it allow the request?

**Explanation:** No. Billing is not in the audience. A token issued specifically for Billing with appropriate Billing scopes is required.

**Scenario B — Short Colliding Scope Names.** Orders and Profile both define `read` with different meanings, and neither API checks audience. Why is this dangerous?

**Explanation:** A token for one API can be mistaken for permissions on the other API. Per-RS audience validation is required, alongside clear scope naming and documentation.

**Scenario C — Client Requests Broad Scopes.** An app requests `orders:read orders:write`, but the AS grants only `orders:read`. What should the app do if it wants to edit orders?

**Explanation:** Never assume `orders:write` was granted. The client needs a proper permission-request flow; the RS must reject write operations when scope is missing, even if the user is logged in.

**Scenario D — Token Issued for Multiple APIs.** The AS intentionally issues a token with `aud=["orders-api","reporting-api"]` and separate scopes for each API. What must Orders API verify?

**Explanation:** Orders must verify the issuer, that its own audience is present, expiration/status, and **only the scopes meaningful to Orders**. Order/tenant authorization is still required. Multi-audience policies must be designed upfront, never inferred ad hoc.

**Scenario E — Sufficient Scope, Wrong Tenant.** A valid token for Orders has `orders:read`; order 42 belongs to tenant B while the principal belongs to tenant A. Should data be returned?

**Explanation:** No, unless an explicit cross-tenant delegation mechanism is granted and verified. Scope does not replace object checks.

**Scenario F — Downstream Service.** Orders needs to call Billing and only has an incoming token with `aud=orders-api`. Can it reuse that token and disable audience checking at Billing?

**Explanation:** No. An AS-supported flow must be used to obtain a token for Billing (e.g., service token or token exchange) with least-privilege permissions for the required work.

**Scenario G — Stolen Token.** An attacker copies a bearer token that only has `orders:read` and `aud=orders-api`. The token is not expired. Can they call Orders API?

**Explanation:** Possibly, within the token's permission boundaries if there is no sender binding or revocation mechanism. Audience/scope reduce damage but do not stop token replay on their own.

## Checklist for Designing Scope by Resource Server

1. **Declare RS clearly:** trusted issuer, resource indicator (if used), audience, keys/introspection endpoint, and accepted token types.
2. **Define scopes per API:** consistent names and meanings, separating read/write/sensitive actions; avoid abusing global privileges.
3. **Controlled issuance:** AS verifies client, principal, target resource, requested scope, and decides actual grant.
4. **Verify audience before scope:** RS confirms token is meant for the right recipient and purpose; never infer audience from scope names.
5. **Exact scope matching:** use normalized scope sets from verified data, avoiding substring matching or default assumptions.
6. **Data-level authorization:** enforce owner, tenant, state, and action protections in the service; block BOLA/IDOR.
7. **Design downstream calls:** never blindly forward wrong-audience bearer tokens; use dedicated tokens or token exchange per policy.
8. **Limit lifecycle:** appropriate TTL, refresh, revocation, rotation, status caching, and permission freshness.
9. **Protect tokens:** TLS, secure storage, never log tokens or put them in URLs; consider DPoP/mTLS if replay risk is high.
10. **Negative testing:** wrong issuer, wrong audience, missing scope, colliding scope names, wrong tenant, expired/revoked tokens, misrouted tokens, and unauthorized operations.

## Key Takeaways

**Scope by Resource Server** means authorization boundaries must be **issued and interpreted within the exact context of the target API**. Scope only states what category of operation the token is permitted to request; **audience** restricts where the token is accepted; **resource indicators** help clients specify the target when supported by the AS; **authorization** decides permissions on each record. All of these layers, plus token status and tenant boundaries, must be verified. Narrow scope/audience design limits damage when an access token is leaked, while preventing bearer token reuse additionally requires token protection and appropriate lifecycle/sender-constraining controls.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
