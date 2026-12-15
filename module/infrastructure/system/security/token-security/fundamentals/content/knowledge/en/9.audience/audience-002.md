# One Token for One Resource or Multiple Resources?

## Learning Objectives

In the **Audience** chapter of the token security module, a common design question is: **should an access token be issued for use at only one Resource Server, or can one access token be accepted by multiple Resource Servers?**

Both models can exist in OAuth 2.0. The right decision depends on trust boundaries, the functionality of each API, granted permissions, and the consequences if a token is leaked. After this lesson, you will be able to:

1. Distinguish a **Resource Server (RS)** from **business records/resources** and explain the `aud` claim in an access token.
2. Understand the advantages, limitations, and conditions for using **single-audience access tokens** versus **multi-audience access tokens**.
3. Describe the role of `resource` under **OAuth 2.0 Resource Indicators (RFC 8707)** and distinguish it from `aud`, `scope`, and `iss`.
4. Design microservice-to-microservice calls using appropriate tokens, including **client credentials**, **token exchange**, or user-delegated authorization when supported by the system.
5. Verify issuer, audience, expiration, token type, scope, and object-level permissions; reduce the risks of token substitution, token leakage, and replay.

## 1. What Does "Resource" Mean in This Question?

In OAuth 2.0, a **Resource Server** is the service hosting protected resources and accepting access tokens, for example:

- **Orders API:** `https://api.example.test/orders`.
- **Billing API:** `https://api.example.test/billing`.
- **Reports API:** `https://reports.example.test`.

Each API may serve thousands of records like `order-42` or `invoice-99`. **One token for one Resource Server** does not mean issuing a separate token per order; a token may allow requests to access multiple orders **within the same API**, though the API must still check permissions on each order.

In the context of this lesson, "one resource" primarily refers to **one Resource Server or a group of endpoints configured as a single target resource in the token issuance system**. Whether a service is split across multiple URLs, deployments, or microservices does not by itself determine whether it has one or multiple audiences: that is a **security boundary defined by the architecture**.

### Five Concepts Not to Mix Up

| Concept | Question Answered | Example |
|---|---|---|
| **`iss` – issuer** | Who is trusted as the token issuer? | `https://auth.example.test`. |
| **`aud` – audience** | Which recipient is permitted to process the token? | `orders-api`. |
| **`resource` – resource indicator** | Which target resource does the client want a token to access, if the AS supports RFC 8707? | `https://api.example.test/orders`. |
| **`scope` – authorization scope** | What kinds of operations is the token allowed to request? | `orders:read`. |
| **Resource-level authorization** | Is the principal allowed to operate on a specific record? | Is User A allowed to read `order-42` belonging to tenant B? |

**Audience is not scope.** A token with `orders:read` but `aud=billing-api` is not accepted by the Orders API just because the scope name contains the word `orders`. Likewise, a token with the right audience and scope does not automatically grant permission to read someone else's order.

## 2. Two Access Token Issuance Models

### Option A – One Token for One Resource Server

The Authorization Server (AS) issues a token with an **audience restricted to the target RS**:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456900
}
~~~

This payload is **illustrative only**, not a real usable token. `orders-api` is allowed to consider the token after full verification; `billing-api` must reject it due to wrong audience. If the client wants to access Billing, it needs a token **issued by the AS for Billing** via the corresponding authorization mechanism.

### Option B – One Token for Multiple Resource Servers

The AS may issue a token with **multiple audiences**, if it **intentionally supports** that model and the RSs have agreed on usage rules:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api", "reports-api"],
  "scope": "orders:read reports:read",
  "iat": 1893456000,
  "exp": 1893456900
}
~~~

The Orders API and Reports API **may** both accept the token in the example, but each side must:

1. Verify the token comes from a trusted issuer and the API itself is in `aud`.
2. Understand exactly which scopes apply to its own API; `reports:read` does not implicitly create `orders:read` permission.
3. Enforce permission checks on that API's data, tenant, and operations.
4. Adhere to the same security contract regarding token type, algorithms, lifecycle, revocation state, and additional conditions.

A multi-audience token is **not inherently wrong**, but choosing this model must be an intentional authorization decision by the AS and RSs, not one API unilaterally skipping `aud` checks to reuse another API's token.

### Comparison

| Criterion | Single-RS Token | Multi-RS Token |
|---|---|---|
| **Usage scope** | Only the designated RS (or group of RSs defined as one audience). | The RSs listed in the granted audience list. |
| **If leaked** | Typically limits the number of services that can be called. | One token copy can be used across more services. |
| **Scope design** | Easy to tie scopes to the target API. | Requires clear rules on which scope applies to which API. |
| **Lifecycle and revocation** | Can tailor TTL/policies per RS. | RSs must coordinate validation, state, and revocation. |
| **Multi-API operations** | May require extra token issuance or token exchange. | Client can present the same token to authorized RSs. |
| **Token confusion risk** | Easier to isolate if every RS validates audience. | Increases the need to separate semantics and policies of each RS. |
| **Suitable use cases** | APIs with sensitive data, distinct permissions, clear trust boundaries. | Groups of APIs with tight trust relationships and evaluated shared needs. |

**Useful starting rule:** prefer tokens restricted to the exact API being called when there is no clear reason to widen the audience. If a multi-RS model solves a genuine need, document it via explicit policies and evaluate the damage if the token is copied.

## 3. Audience in JWT and Opaque Access Tokens

### JWT: How Is the `aud` Claim Interpreted?

According to JWT (RFC 7519), `aud` can be a **string** or an **array of strings**. The Resource Server must check that its own identifier **matches an accepted audience**, strictly following the profile and policy.

~~~json
{"aud": "orders-api"}
~~~

~~~json
{"aud": ["orders-api", "reports-api"]}
~~~

Wrong check:

~~~text
if token.aud.toString().contains("orders"):
    allow()
~~~

Strings like `malicious-orders-api` or `another-orders-api` can bypass an ambiguous match. Converting an array to a string can also cause bugs. The system needs an **exact comparison** against one or more pre-configured audience values.

An API must also check which `aud` formats the profile allows and whether that audience list complies with its policy. **Having the API's name in the audience array is not enough to allow access** if the token has the wrong issuer, is expired, has the wrong type, lacks scopes, or the record does not belong to the principal's permissions.

### Opaque Tokens: Audience Is Not Necessarily Visible

With an **opaque access token**, the client only sees an unreadable string it cannot decode itself. The RS can use **OAuth 2.0 Token Introspection (RFC 7662)** or a trusted internal lookup:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
~~~

This is an **illustrative** response. The RS must authenticate the connection to the introspection endpoint, verify the result corresponds to the received token, and use metadata per the contract. **`active: true` is only one condition**; it does not mean the token was issued for all RSs. If the API requires audience but the response lacks verifiable information, **do not allow by default**.

Caching introspection results can reduce latency but creates a revocation delay window. When the same token is accepted by multiple RSs, synchronization discrepancies between RS policies and caches must be accounted for.

### ID Tokens Are Not Among These Choices

An **OIDC ID token** also has `aud`, typically targeting the **client ID** that requested user authentication. It is used by the client to evaluate the authentication result under OIDC, **not as an access token to present to a Resource Server**. One must not infer that an ID token signed by the same issuer is a multi-audience token for all APIs.

A **refresh token** is also not a multi-RS access token: a refresh token is used at the **AS token endpoint** to obtain a new access token, not sent directly to business APIs.

## 4. Requesting Tokens for One or More Resources with RFC 8707

OAuth 2.0 **Resource Indicators (RFC 8707)** defines the `resource` parameter for clients to specify the target resource they want to access. When supported by the AS, the client can send this parameter in the authorization request and/or token request, depending on the flow.

Example where a client wants a token for the Orders API:

~~~http
GET /authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders&state=<STATE>&code_challenge=<CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

The request above **abbreviates** many details to focus on `scope` and `resource`; real applications must implement Authorization Code + PKCE, manage `state`, and validate redirect URIs per protocol rules.

The AS can use this information:

~~~text
Requested resource: https://api.example.test/orders
Requested scope:    orders:read

Issued access token (illustration):
  aud   = orders-api
  scope = orders:read
~~~

**The `resource` → `aud` relationship is not necessarily string equality.** Here, the AS maps the resource URI to audience ID `orders-api`; another system might use the URI itself as the audience. The AS and RS must agree on the expected value, rather than letting the client set `aud` inside the token.

### Requesting Multiple `resource` Parameters

RFC 8707 allows clients to specify **multiple target resources** by repeating the `resource` parameter, within the AS's support and policy limits. Example of form parameters sent to the AS:

~~~text
scope=orders%3Aread%20reports%3Aread
resource=https%3A%2F%2Fapi.example.test%2Forders
resource=https%3A%2F%2Freports.example.test
~~~

That **does not force the AS to issue a single token usable at both RSs**. The AS must evaluate permissions, sensitivity, and contracts. Depending on capabilities and policies, the AS can issue a token suited to the allowed resources or reject improper requests. If each RS needs a separate token, the client must follow the corresponding token request/issuance flow. Do not infer "because two `resource` parameters were sent, a dual-audience token is guaranteed."

The AS also needs to verify that the resource specified by the client is permitted and matches the client and scope, preventing callers from arbitrarily requesting tokens for services outside the authorization policy.

### Multiple Resources but Only One Permission Group?

If both Orders API and Reports API accept `read` but each interprets it differently, the AS needs an unambiguous contract. One option is namespacing scopes by service:

~~~text
orders:read
reports:read
~~~

However, using clear prefixes **does not replace audience checking**. A token with `orders:read` must not be accepted by the Orders API if the token's `aud` is only `reports-api`.

## 5. Architecture Flow: One Client Calling Two Resource Servers

Suppose an application displays both order history and sales reports:

~~~mermaid
sequenceDiagram
    actor U as User
    participant C as Shop Client
    participant AS as Authorization Server
    participant Orders as Orders API
    participant Reports as Reports API
    U->>C: View orders and reports
    C->>AS: Request token for orders-api, scope orders:read
    AS-->>C: Token O (aud=orders-api)
    C->>Orders: GET /orders + Token O
    Orders->>Orders: Verify O + data policy
    Orders-->>C: Permitted orders
    C->>AS: Request token for reports-api, scope reports:read
    AS-->>C: Token R (aud=reports-api)
    C->>Reports: GET /reports + Token R
    Reports->>Reports: Verify R + data policy
    Reports-->>C: Permitted reports
~~~

This is an **illustrative architectural option**. The client must have an actual token issuance/exchange flow supported by the AS and must not arbitrarily turn a refresh token into a blanket token-minting permission. For web applications, a **Backend for Frontend (BFF)** can hold tokens server-side and orchestrate calls, reducing exposure of bearer access tokens to JavaScript in the browser.

If the AS issues **a multi-audience token** for both APIs, the diagram could share a token, but Orders and Reports **must both verify** it is intended for them, accept only matching scopes, and not exceed data permissions. There is no guarantee that a multi-RS token is safe merely because it reduces the number of token requests from the client.

### Operational Consequences to Consider

- **Expiration:** Orders may accept a different TTL than Reports; a shared token must satisfy the policy of all recipients.
- **Revocation:** when a user loses Reports permission while keeping Orders access, the system needs to know whether revoking the shared token cuts off both or if there is a mechanism to update policies promptly.
- **Monitoring:** logs of each RS should record audience, operation, and decision in a way that does not expose the token. Do not log raw bearer token strings.
- **Availability:** requesting multiple tokens increases AS interactions, though it does not mean every API call must request a new token if an appropriate valid token is cached.
- **Data isolation:** APIs containing sensitive data should consider separate tokens with narrower permissions and different lifetimes.

## 6. When Microservice Calls Microservice: Do Not Forward Tokens Arbitrarily

A very practical problem: **Orders API needs to call Billing API** to check payment status. The client only sends a token with `aud=orders-api`. Should Orders forward that exact token to Billing?

**No, unless the token was genuinely issued for Billing and the parties have a contract permitting it.** In the case of `aud=orders-api`, Billing must reject the token, even if both APIs trust the same AS.

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant Orders as Orders API
    participant AS as Authorization Server
    participant Billing as Billing API
    Client->>Orders: Token O (aud=orders-api)
    Orders->>Orders: Verify token O and order read permission
    Orders->>AS: Request new token for billing-api per policy
    Note over Orders,AS: client credentials or token exchange if supported
    AS-->>Orders: Token B (aud=billing-api, appropriate scope)
    Orders->>Billing: Call with token B
    Billing->>Billing: Verify token B and business permissions
    Billing-->>Orders: Permitted result
~~~

### Context-Dependent Options

| Approach | When Suitable | What Not to Confuse |
|---|---|---|
| **Client credentials** | Orders calls Billing with the **Orders service's** own permissions. | A service token does not automatically represent the user who called Orders. |
| **Token exchange (RFC 8693)** | AS allows exchanging an incoming token for a new token with appropriate audience/scope for Billing. | Output token permissions are decided by the AS; Orders does not alter `aud` or `scope` claims itself. |
| **Delegation on behalf of user** | Business logic needs to preserve user context and AS supports a suitable delegation flow. | Must distinguish subject, client, and actor; check both user permissions and service permissions per policy. |
| **Multi-audience token issued upfront** | AS and both RSs deliberately accept the shared-token model. | Do not skip audience checks; clear permission boundaries and trust boundaries are required. |

A common mistake is disabling `aud` validation at Billing because it is "the same internal system." That creates **token substitution** risk and can contribute to **confused deputy** vulnerabilities: a service with broad permissions acts on behalf of a caller without properly checking who is authorized to do what.

### Can a Resource Server Be a Client in a Downstream Call?

Yes. When Orders API calls Billing API, **Orders becomes Billing's client** in that interaction, even though it remains a Resource Server to external clients. OAuth roles are determined **per communication relationship**, not as a fixed label across the whole application.

## 7. Multiple Audiences Still Require Independent Authorization

Suppose the AS issued an access token with:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api", "reports-api"],
  "scope": "orders:read reports:read",
  "tenant_id": "tenant-a",
  "exp": 1893456900
}
~~~

Orders API receives a request:

~~~http
GET /orders/order-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_PLACEHOLDER>
~~~

But the record is:

~~~json
{
  "id": "order-42",
  "tenantId": "tenant-b",
  "ownerId": "user-999",
  "status": "PAID"
}
~~~

The token may pass issuer, signature, audience, timestamp, and scope checks, **yet still must not read order-42** unless user-123 holds explicitly granted cross-tenant permission.

For Reports API, `reports:read` likewise does not mean the user can view every report. Reports must evaluate data ownership, group scope, tenant, sharing settings, and specific business rules.

### Why Does "Sufficient Permission on One API" Not Transfer to Another API?

Each RS has different **resources and policies**. Owning an order is one relationship; accessing company-wide summary reports is another. Even if two RSs share subject `user-123`, they must still enforce authorization at the **enforcement point**.

A multi-audience access token **does not replace** RBAC, ABAC, ReBAC, or object-level permission mechanisms. A permitted token is only one **input** for the RS's decision.

## 8. The Resource Server Must Validate Tokens Per Its Own Policy

### High-Level Validation Path

~~~mermaid
flowchart TD
    A["Receive access token at Resource Server X"] --> B{"Valid token format, transport channel, and profile?"}
    B -- No --> R1["401 / Reject"]
    B -- Yes --> C{"Verified from trusted issuer?"}
    C -- No --> R1
    C -- Yes --> D{"Is X in accepted audiences?"}
    D -- No --> R1
    D -- Yes --> E{"Token still valid, appropriate status?"}
    E -- No --> R1
    E -- Yes --> F{"Required scope for X's action present?"}
    F -- No --> R2["403 / Reject"]
    F -- Yes --> G{"Principal has permission on specific resource?"}
    G -- No --> R2
    G -- Yes --> OK["Allow within granted scope"]
~~~

When using **sender-constrained tokens** like DPoP/mTLS, the RS must additionally verify key/certificate proof of possession during validation; checking JWT contents alone is insufficient.

### Pseudocode for Orders API

~~~text
handle(GET /orders/{orderId}, request):
    rawToken = getBearerOrConfiguredProofToken(request)
    if missing or malformed:
        return 401

    rsPolicy = trustedPolicyFor("orders-api")
    principalAndGrants = verifyAccessToken(rawToken, rsPolicy)
        # JWT: trusted issuer/key, allowed algorithm, signature,
        #      token type, exp/nbf, audience, optional revocation state
        # opaque: trusted introspection/lookup, active, claims/metadata
    if invalid or not intendedFor("orders-api"):
        return 401

    if rsPolicy.senderProofRequired and not verifySenderProof(request, rawToken):
        return 401
    if "orders:read" not in principalAndGrants.grantedScopes:
        return 403

    order = repository.findById(orderId)
    if not found:
        return 404
    if not canRead(principalAndGrants.principal, order, currentPolicy):
        return 403  # or 404 if existence needs to be hidden
    return 200 with allowed order data
~~~

This is logic pseudocode, **not cryptographic verification implementation code**. Use maintained libraries and trusted issuer/JWKS or introspection configurations. Never make authorization decisions by simply `decode`-ing a JWT and reading `aud`/`scope` from an unverified payload.

### Java Example: Exact Audience Check on Verified Claims

~~~java
import java.util.Set;

record VerifiedAccessToken(
    String issuer,
    Set<String> audiences,
    Set<String> scopes,
    boolean active
) {}

final class OrdersTokenPolicy {
    private static final String EXPECTED_ISSUER = "https://auth.example.test";
    private static final String EXPECTED_AUDIENCE = "orders-api";

    static boolean validForOrdersRead(VerifiedAccessToken token) {
        return token != null
                && token.active()
                && EXPECTED_ISSUER.equals(token.issuer())
                && token.audiences() != null
                && token.audiences().contains(EXPECTED_AUDIENCE)
                && token.scopes() != null
                && token.scopes().contains("orders:read");
    }
}
~~~

**Scope and limitations of the example:** `VerifiedAccessToken` must be constructed **only after** the security layer completes signature or introspection verification, lifetime, token type, status, audience, and proof checks if required. `Set.contains` here performs an **exact value match**, not a substring search. This method does not replace checks for ownership, tenant, order state, or revocation policy.

### HTTP Errors and Client Reactions

| Condition | Common Appropriate Response | Notes |
|---|---|---|
| Missing token; bad signature, expired, wrong issuer/audience | **401 Unauthorized** | Can use `WWW-Authenticate: Bearer` with an appropriate `invalid_token` error. |
| Token matches RS but lacks scope for action | **403 Forbidden** | Can use `insufficient_scope` and required scope info per policy. |
| Sufficient scope but resource belongs to another tenant | **403** or **404** | 404 can conceal resource existence. |
| Unable to check introspection or JWKS | **Deny access** | Handle transient errors per architecture; do not accept tokens by default. |

Do not include the raw access token in logs or error messages. Clients should not loop refresh attempts indefinitely on `403`; missing scopes or resource permissions typically require a different authorization decision.

## 9. Safety When a Token Traverses Multiple Systems

### 9.1. Limiting Exposure When a Token Is Stolen

With a **bearer access token**, any party possessing the valid token string can present it and be served within token limits, unless a sender-constraining mechanism is in place. When one token is usable at three RSs, a leaked copy **can** carry permissions to all three. Tokens issued for a single RS reduce that scope if every RS checks audience properly.

~~~text
Token O:  aud=orders-api
          scope=orders:read

Attacker obtains Token O:
  calls Orders API  -> may succeed within permission scope while token is valid
  calls Billing API -> must be rejected due to wrong audience
~~~

**JWT signatures, JWE encryption, and narrow scope names do not by themselves prevent replay.** An attacker can replay a valid token copy without modifying or decrypting it. To reduce risk:

- Use HTTPS/TLS; do not place tokens in URLs/queries, logs, traces, analytics, or support tickets.
- Restrict scope, audience, and TTL to what the client needs.
- Protect tokens in browsers, mobile apps, and backends; protect refresh tokens and rotation/revocation mechanisms.
- Build token revocation capability, session state checks, and an incident response plan.
- When needed, use **DPoP** or **mTLS certificate-bound access tokens** and verify proof at the RS so that merely copying the token is insufficient.

### 9.2. Token Leakage at One Resource Server

If one RS writes bearer tokens to logs or monitoring tools, a token shared across multiple RSs can cause wider damage. Even an RS receiving the right audience must **keep the token confidential**. If APIs have different log protections, operational personnel, or data sensitivity, token sharing requires careful evaluation.

### 9.3. Permission Changes, Expiration, and Revocation

A signed token with `exp` in the future can still be accepted by RSs until expiration if only local signature/claims are verified. Password changes, logout, loss of permissions, or account suspension do not automatically guarantee immediate invalidation of old access tokens. If RSs handle caches/state differently, they may **fall out of sync on when to reject a token**.

Therefore, a multi-RS model must agree on:

1. Who is responsible for the **source of truth** for token, session, and permission state?
2. What TTL and clock skew tolerances are allowed?
3. What introspection, denylist, session version check, or revocation policy do RSs use?
4. When a permission is removed in Reports, must the shared token be fully revoked, or is there separate current-permission evaluation at each RS?
5. How does the system behave when the verification service fails or returns incomplete data?

## 10. Choosing Architecture by Trust Boundaries

### Scenario A – Two APIs with Different Data

An application needs to read orders and issue refunds. Refunds typically carry higher risk than reading orders. A sensible choice is **separate tokens per API**, `orders:read` only at Orders and `payments:refund` only at Billing, with extra conditions for refunds. This reduces sensitive permissions being carried to components that do not need them.

### Scenario B – A Group of Endpoints That Is Actually One Logical Resource Server

A platform splits Orders into multiple internal deployment services but manages them as **one logical protected resource** with the same issuer/audience policy. A shared audience can be used for this group **if it is a clearly designed security boundary**, and each ingress point still enforces relevant permissions. Deployment count is not identical to audience count.

### Scenario C – An Aggregating UI Calling Multiple APIs

The client can obtain separate tokens for Orders/Reports or use a multi-audience token if the AS truly supports it and risks are assessed. When the client is in a browser, consider a BFF to manage tokens on the backend. Reducing token issuance calls must be balanced against an expanded attack surface.

### Scenario D – Backend A Calling Backend B

Prefer an **appropriate target token** from the AS per a supported interaction: service token, token exchange, or delegated token. If the incoming token only has `aud=A`, B must reject it. Do not modify JWT payloads yourself, and do not disable audience validation at B.

### Scenario E – Multiple Organizations or Tenants

A system with two tenants sharing an AS still needs **tenant isolation** at each API. `aud` indicates the token is intended for the RS; it **does not indicate that every record in the RS is accessible**. Match the tenant in the verified principal against the actual tenant of the object and delegated permissions; do not trust a tenant ID supplied arbitrarily in a query by the caller.

## 11. Audience and Permission Test Matrix

Suppose Orders API requires `aud=orders-api` and scope `orders:read`. Order `order-42` belongs to `tenant-a` and is owned by `user-123`; all tokens below must pass issuance-source and expiration checks:

| Token/Request | Expectation | Reason |
|---|---|---|
| `aud=orders-api`, `scope=orders:read`; user-123 reads order-42 | **Allow** if all other policies are met. | Right recipient, scope, and order permission. |
| `aud=billing-api`, `scope=orders:read`; user-123 reads order-42 | **Reject**. | Scope does not compensate for wrong audience. |
| `aud=["orders-api","reports-api"]`, `scope=orders:read`; user-123 reads order-42 | **May allow**, if RS supports multi-audience tokens. | Must verify issuer/type/TTL and resource permissions. |
| `aud=["billing-api","reports-api"]`, `scope=orders:read`; user-123 reads order-42 | **Reject**. | Audience does not contain Orders. |
| `aud=orders-api`, `scope=reports:read`; user-123 reads order-42 | **Reject**. | Missing scope for the Orders action. |
| `aud=orders-api`, `scope=orders:read`; user-999 tenant B reads order-42 | **Reject**. | No ownership/appropriate cross-tenant delegation. |
| `aud=orders-api` but token is expired | **Reject**. | Right audience does not override expiration. |
| OIDC ID token with `aud=shop-web` and `sub=user-123` used to call Orders | **Reject**. | Wrong token type/purpose and lacks API audience. |
| Opaque token introspection `active=true` but unable to verify required audience | **Reject**. | Lacks basis to verify token is intended for Orders. |
| Valid-audience bearer token copied, not yet revoked | **Can be abused** within permission scope. | Audience does not itself prevent replay. |

The test suite should include **string/array audience**, typos, substring-containing names, unknown issuers, wrong-API scopes, revocation states, and internal service call paths. Do not test only valid tokens with record owners; wrong-audience and wrong-tenant cases often uncover critical security bugs.

## 12. Practice Questions

**Question 1.** A JWT has a valid signature, `aud=orders-api`, and `scope=orders:read`. Billing API also trusts this issuer and has the same public key. May Billing accept the token?

**Explanation:** No. Billing is not a granted audience. Signature only helps verify the issuing source/integrity; permission to use it at an API also depends on audience.

**Question 2.** The AS issues a token with `aud=["orders-api","reports-api"]`, but only with scope `orders:read`. May Reports API allow `GET /reports`?

**Explanation:** No, if Reports API requires `reports:read`. Being in the audience does not implicitly grant every scope. The API must also check data policies.

**Question 3.** A client sends two `resource` parameters in an OAuth 2.0 request per RFC 8707. Is it guaranteed to receive a single token accepted by both RSs?

**Explanation:** No. The AS must support the request, evaluate policies, and decide issuance. The client must inspect the granted result rather than assuming permissions from the parameters it sent.

**Question 4.** Orders API receives a token with `aud=orders-api` and wants to call Billing. Can it change the `aud` claim to `billing-api` itself and re-sign with Orders' private key?

**Explanation:** No. Orders does not automatically become a trusted AS for Billing. It must use a token issuance/exchange flow permitted by the AS, while scoping permissions to actual rights.

**Question 5.** Does a single-audience token protect completely against theft?

**Explanation:** No. A copied token can still be replayed at the **right** RS until expired or revoked, if it is a bearer token. A narrow audience only reduces the blast radius.

**Question 6.** A token has the right audience and scope `orders:read`, but the subject belongs to tenant A; the request reads tenant B's order. Should data be returned?

**Explanation:** No, unless explicit cross-tenant delegation has been verified. Record-level permissions must be checked, not just the token.

## Decision Checklist

1. **Identify logical RSs:** Which APIs truly share the same trust policy? Do not rely solely on hostnames, deployment counts, or microservice names.
2. **Define audience:** One token for one RS or intentional multi-RS; what is each RS's expected audience?
3. **Define permission boundaries:** Which scopes apply to each RS/action; avoid vague generic scopes and over-privileged grants.
4. **Define token request method:** `resource` per RFC 8707 if AS supports it; document clearly how AS maps it to audience.
5. **Verify exact type and source:** JWT signature/issuer or opaque introspection, expiration, state, audience, token purpose, and proof if needed.
6. **Data-level authorization:** Ownership, tenant, role, permission, and business state at the Resource Server.
7. **Design downstream calls:** Separate token, client credentials, or token exchange; do not forward wrong-audience tokens.
8. **Limit leak impact:** TTL, narrow scope/audience, HTTPS, secure storage, no token logging, revocation, and sender-constrained tokens if needed.
9. **Manage changes:** Versioning/audience and scope policies, RS configuration updates, state caching, and revocation mechanisms.
10. **Negative testing:** Tokens from another RS, lookalike audiences, multi-audience, missing scope, wrong tenant, wrong token type, and replay.

## Summary

**An access token can target one or multiple Resource Servers if the Authorization Server truly grants that permission and each Resource Server verifies the exact trust boundaries.** A single-audience token usually helps limit where a leaked token can be used; a multi-audience token can meet intentionally designed sharing needs, but increases coordination requirements and leak blast radius. **`resource`** indicates the target resource when requesting a token under RFC 8707; **`aud`** indicates permitted recipients; **`scope`** restricts operations; **authorization** decides permissions on each object. No audience choice replaces verifying issuer, expiration, revocation, tenant-based authorization, or protections against replayed bearer tokens.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
