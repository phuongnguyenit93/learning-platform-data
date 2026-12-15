# Distinguishing Successful Authentication from Permitted Authorization

A user successfully logs into an order management system. They call `GET /orders/42`, sending a valid access token, yet the API returns `403 Forbidden`. This is **not necessarily a login error**: the system recognized who is calling, yet that subject is not permitted to read order 42.

This lesson belongs to the **Authentication** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. In token security, OAuth 2.0, and OpenID Connect (OIDC), separating **identity verification** (*authentication*) from **access permission checks** (*authorization*) is foundational to designing proper trust models, validating claims, scopes, audiences, token lifecycles, and preventing stolen or replayed token abuse.

## 1. Two Distinct Security Questions

**Authentication:** *Who is making the request, and what evidence makes the system trust that determination?*

**Authorization:** *Is the identified subject permitted to perform this action on this specific resource in the current context?*

| Aspect | Authentication | Authorization |
|---|---|---|
| Goal | Determine identity or calling principal and trustworthiness of evidence. | Decide permit/deny for an action on a resource. |
| Typical input data | Passwords, passkeys, MFA, login sessions, client certificates, valid tokens. | Subject, roles, scopes, policies, resource owner, tenant, data state, context. |
| Outcome | Authentication succeeded/failed; establishes a principal. | `permit` or `deny` for **a specific request**. |
| Example | Verifying an unexpired access token issued by a trusted issuer. | Requiring scope `orders.read` and allowing reading only orders the principal may access. |
| Where enforced? | Identity Provider, client validating ID token, API validating access token or session. | API, business service, policy engine, resource access control mechanisms. |

Someone can be **authenticated yet unauthorized**. Conversely, an authorization decision can apply to a machine identity or service principal without any interactive human login step.

Key point: an authentication result tells you **a trusted identity/principal can be attached to the request**; it is **not** a pass to access every endpoint and every record.

## 2. Running Scenario: Logged In Does Not Mean Permitted to View an Order

Suppose a service has two users:

- **An**, identifier `user-an`, owns order `ORD-101`.
- **Binh**, identifier `user-binh`, owns order `ORD-202`.

An logged in with a passkey and received an access token with audience `orders-api` and scope `orders.read`. Possible outcomes:

| An's request | Authentication at API | Authorization | Expected outcome |
|---|---|---|---|
| Read `ORD-101` | Valid token, principal is `user-an`. | Has `orders.read`; order belongs to An. | Allowed, e.g., HTTP `200`. |
| Read `ORD-202` | Still a valid token for `user-an`. | Has `orders.read` yet order belongs to Binh. | Denied, typically HTTP `403` or `404` per data-hiding policy. |
| Delete `ORD-101` | Valid token. | Lacks delete scope/permission, or policy forbids deletion. | Denied, typically HTTP `403`. |
| Read `ORD-101` with expired token | Cannot authenticate bearer token. | Does not reach business authorization decision. | Typically HTTP `401`. |
| Send ID token instead of access token | Not an access token accepted by the API. | Not treated as API call permission. | Typically HTTP `401`. |

**A single successful login does not decide all the rows above.** Permissions can vary by action, record, tenant, timestamp, or account status.

## 3. Three Layers Often Conflated in OAuth 2.0/OIDC

In modern systems, "authentication succeeded" can refer to different moments:

1. **The user is authenticated at the OpenID Provider (OP)/Identity Provider (IdP).** The OP checks evidence such as a passkey, password with MFA, or active session and establishes user identity. OIDC adds an identity-authentication layer atop OAuth 2.0.
2. **The client verifies the OIDC authentication result.** The client receives and validates the **ID token**, checking signature, `iss`, `aud` containing client ID, `exp`, `iat`, and `nonce` if required. The client can create an application session for the user.
3. **The Resource Server (API) authenticates the request's access token.** The API verifies the token's trusted origin, audience, type, validity window, and resolves the associated principal. Only then does the API **evaluate permissions** for the endpoint and resource.

These three steps can occur at different times. A user logging in at 09:00 does not mean a token sent at 10:00 is still unexpired, nor that their permissions at 10:00 match those at 09:00.

### Distinguishing three common token types

| Token | Purpose | Who receives it? | Does it by itself prove API call permission? |
|---|---|---|---|
| **ID token** (OIDC) | Communicates user authentication result to the client. | Client/relying party with matching `client_id`. | **No.** Never use ID tokens as bearer access tokens for APIs. |
| **Access token** (OAuth 2.0) | Allows client to access resource server within granted scope. | API/resource server matching audience. | **Not enough to permit all actions.** API also evaluates scope and resource permissions. |
| **Refresh token** (OAuth 2.0) | Obtains new access tokens from authorization server per policy. | Authorization server/token endpoint. | **No.** Never send refresh tokens to resource APIs. |

**JWT vs. opaque** is a token representation, not a definition of authentication/authorization. Access tokens can be signed JWTs or opaque strings checked via introspection. Valid tokens must be verified from a trusted source; decoding a JWT payload is not equivalent to verifying a token.

## 4. Processing Flow: From Login to Authorization Decision

Example OIDC Authorization Code with PKCE for an app calling an orders API:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant OP as Authorization Server / OP
    participant API as Orders API
    participant DB as Data / policy
    U->>C: Choose to log in
    C->>OP: Authorization request (openid, orders.read, PKCE)
    OP->>U: Authenticate user
    U-->>OP: Authentication succeeded
    OP-->>C: Authorization code
    C->>OP: Exchange code + code_verifier
    OP-->>C: ID token + access token (+ refresh token if issued)
    C->>C: Validate ID token and create session
    C->>API: GET /orders/ORD-202 + bearer access token
    API->>API: Validate token, issuer, audience, expiration
    API->>API: Authenticated principal user-an
    API->>API: Check scope orders.read
    API->>DB: Check whether ORD-202 is within user-an's scope
    DB-->>API: Access denied
    API-->>C: 403 Forbidden (or 404 per policy)
```

This flow shows that **the OP authenticated the user successfully**, the client created a session successfully, and the resource server accepted the access token successfully, **yet the specific request was still denied**. Each party retains distinct responsibilities.

In pure OAuth 2.0, issuing an access token does not automatically mean "a user just logged in" in the OIDC sense. For example, `client_credentials` authenticates/authorizes a **service client**; `sub`, if present, does not necessarily represent a human user. With bearer tokens, the API verifies token possession proof and token validity; it must never infer that every request re-proves an interactive user login action.

## 5. What Must an API Verify Before Authorizing?

For JWT access tokens, a resource server typically follows this decision chain:

```mermaid
flowchart TD
    A[Request arrives at API] --> B{Valid authentication credentials present?}
    B -- No --> X[401 Unauthorized]
    B -- Yes --> C{Issuer, signature/status, token type, exp, aud valid?}
    C -- No --> X
    C -- Yes --> D[Establish authenticated principal]
    D --> E{Scope/role/policy permits operation?}
    E -- No --> Y[403 Forbidden]
    E -- Yes --> F{Permitted to access this record and tenant?}
    F -- No --> Y
    F -- Yes --> G[Execute action]
```

This outlines the general processing flow; frameworks need not implement every node identically or return identical codes for every branch. Hiding a resource's existence with `404` is a policy option that can be appropriate.

### Claims and conditions serve different roles

| Information | What is it used for? | What should not be inferred? |
|---|---|---|
| `iss` | Verify token was issued by an issuer the API explicitly trusts. | An arbitrary issuer URL inside a token does not become trustworthy on its own. |
| JWT signature / `active` via introspection | Verify token origin and status using the appropriate mechanism. | A verified token is allowed to do everything. |
| `aud` | Confirm token was issued for this API/resource server. | A token intended for API A is also accepted by API B. |
| `exp`, `nbf` | Determine token validity timeframe. | Temporal validity means the user still holds business permissions. |
| `sub` | Identify subject per issuer/token profile semantics. | `sub` is always a human user, or always the record owner. |
| `scope` / `scp` | Express granted scope per AS profile. | Having `orders.read` permits reading all orders. |
| `roles`, `groups`, `authorities` | Can support RBAC if the system agreed on rules and trusted sources. | Every role is standardized or trustworthy without mapping. |
| `tenant_id` if present | Participates in scoping tenant per deployment model. | Any arbitrary tenant claim grants access to another tenant's data. |

Illustrative JWT access token example:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-an",
  "aud": "orders-api",
  "scope": "orders.read",
  "tenant_id": "tenant-vn",
  "iat": 1795410000,
  "exp": 1795410900
}
```

`iat` and `exp` in the example are 900 seconds apart, or 15 minutes. The `tenant_id` claim is merely a hypothetical system convention; **OIDC/OAuth 2.0 does not standardize this tenant claim name by default**. The API must know which issuer and token profile may provide that claim, and enforce data access permissions under its own policy.

The critical order is **verify token source and validity before trusting claims**, then feed claims as input into authorization policies.

## 6. How Do `401 Unauthorized` and `403 Forbidden` Differ?

In HTTP, the name `401 Unauthorized` is easily misunderstood: it normally indicates **missing or unacceptable authentication credentials**. `403 Forbidden` normally indicates **the server understood the request yet refuses to authorize it**.

| Scenario | Typically used code | Why? |
|---|---|---|
| No bearer token on an endpoint requiring auth. | `401` | Lacks valid authentication credentials. |
| Expired access token, bad signature, wrong audience, wrong type, or untrusted issuer. | `401` | API cannot accept the token for the request. |
| Valid token, missing `orders.write` scope. | `403` | Principal is authenticated yet lacks permission for the action. |
| Valid token with read scope, yet record belongs to someone else. | `403` or `404` | Resource-level policy denies; `404` may be used to avoid revealing record existence. |
| Principal is a valid service account permitted only on another tenant. | `403` or `404` | Machine identity accepted; insufficient permission on the resource. |

With OAuth 2.0 Bearer Tokens (RFC 6750), APIs commonly use `WWW-Authenticate: Bearer` to signal missing/invalid tokens. For valid tokens with insufficient scope, the `insufficient_scope` error pairs with HTTP `403` per RFC 6750. Illustrative examples:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

Do not return sensitive details such as internal authorization structures, verification keys, full claims, or the token itself in errors/logs. Response codes should reflect the true cause so clients know when to re-authenticate, when to request additional permissions, and when to stop retrying.

## 7. Authorization Also Depends on Action and Object

At an order-reading endpoint, permissions typically have multiple layers:

1. **API-level permission:** does the access token have audience `orders-api`?
2. **Operation-level permission:** does it have `orders.read`, a matching role, or corresponding permission?
3. **Object-level permission:** does this order belong to the subject, group, project, or tenant the subject may access?
4. **Contextual rules:** is the record locked, does the request require stronger auth, or are there time/device/compliance policies?

Common authorization modeling approaches:

| Model | Example | Points to note |
|---|---|---|
| **RBAC** (Role-Based Access Control) | `ROLE_SUPPORT` may view order status. | Roles may permit only certain tasks; does not default to viewing all customer data. |
| **Scope/permission** | `orders.read`, `orders.write`. | Scopes express coarse-grained granted permissions, usually not representing full per-record permissions. |
| **ABAC** (Attribute-Based Access Control) | Allow if `order.ownerId == principal.sub` and order state permits. | Attributes must come from trusted sources; outcome depends on context. |
| **ReBAC** (Relationship-Based Access Control) | Managers may read orders of the team they manage. | Relationships require lookup/updates and cannot be inferred fully from a static token. |

In multi-tenant systems, it is especially dangerous if an API checks only `orders.read` and then queries `findById(orderId)` without binding tenant/principal. A safe pattern is querying **within the verified scope**, such as `findByIdAndTenantIdAndOwnerId(...)`, or using a proven policy engine. Recognizing the principal at authentication is merely input for a constrained query.

## 8. Implementation Example with Spring Security

Spring Security separates the **`Authentication`** object in `SecurityContext` (established principal and authorities) from **authorization** decisions when accessing routes/methods. With Spring Security OAuth2 Resource Server, JWT access tokens are typically validated by a `JwtDecoder` configured from a trusted issuer; mapping scopes to authorities usually takes the form `SCOPE_orders.read`. This authority naming is a **Spring Security convention**, not a mandatory OAuth 2.0 claim name.

The brief example below uses `@EnableMethodSecurity` and illustrates two permission layers. It assumes the application has **configured the resource server to validate issuer, signature, expiration, and audience**; default settings must never be assumed to check every audience required by the API.

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderView getOrder(@PathVariable UUID id,
                              JwtAuthenticationToken authentication) {
        String subject = authentication.getToken().getSubject();
        return service.getOrderVisibleTo(id, subject);
    }
}
```

In the service/repository, ownership scope checks must rely on real system data, for example:

```java
public OrderView getOrderVisibleTo(UUID id, String subject) {
    return orderRepository.findByIdAndOwnerSubject(id, subject)
        .map(orderMapper::toView)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
}
```

This is an **illustrative code snippet**, assuming `OrderView`, repository, mapper, endpoint protection, and method security configuration already exist. For multi-tenant apps, queries must bind the allowed tenant, not only owner subject. `sub` values from different issuers can collide; in multi-issuer systems, identities should be bound with `iss` or mapped to a stable internal user identifier.

In this example:

- Spring Security validates the bearer token and creates `JwtAuthenticationToken` if valid.
- `@PreAuthorize` blocks requests lacking `orders.read` (**operation-level authorization**).
- `findByIdAndOwnerSubject` retrieves only orders with a matching owner (**data-level authorization**).
- Having a `JwtAuthenticationToken` **does not** make `@PreAuthorize` or record checks redundant.

Never merely check `authentication.isAuthenticated()` and allow every endpoint. That flag reflects only the principal's authentication status within the framework context.

## 9. Permissions and Authentication State Change Over Time

Suppose An logs in at 09:00 and receives a 15-minute JWT access token. At 09:05 an administrator revokes her order-reading permission. If the API relies solely on scopes **embedded in the JWT** without consulting current policy, stale permissions may continue to be accepted until the token expires. This is an **authorization freshness** problem, not proof that authentication failed.

Common strategies, chosen per system requirements:

- **Short-lived access tokens:** limits how long stale claims/permissions remain accepted; does not provide instant revocation.
- **Query current business permissions:** verify ownership, account status, tenant, or policies against current data at request time.
- **Opaque tokens/introspection:** resource server checks `active` and metadata from the AS; freshness depends on caching, latency, and AS capabilities.
- **Revocation/denylist/versioning:** can add a check layer when permissions must be revoked urgently; requires synchronization rules and practical enforcement.
- **Refresh token rotation and revocation:** governs issuing new access tokens and detects refresh token reuse; revoking a refresh token **does not by default** immediately invalidate already-issued JWT access tokens.

Application login sessions, ID tokens, access tokens, and refresh tokens can have **different lifecycles**. Logging out of the UI or letting an ID token expire does not automatically terminate all existing API access privileges.

## 10. Does Stronger Authentication Grant Higher Permissions?

Not automatically. **MFA**, passkeys, or recent reauthentication improve confidence in the authentication event; they do not automatically promote a regular user to an administrator. Conversely, a sensitive action may require **both** conditions:

- The subject is **authorized** to perform the action, e.g., holds `payments.approve` with a sufficient limit.
- The subject recently met the required **authentication assurance**, such as recent MFA or a *step-up authentication* step.

In OIDC, claims such as `auth_time`, `amr`, and `acr` can help clients evaluate authentication timing/methods/assurance, **if** the issuer provides them and both sides agree on semantics. Do not assume `amr` or `acr` always exist, and never replace authorization with a strong-authentication claim. For high-risk transactions, binding operations to specific transaction details per dedicated policy may be needed.

## 11. Security Risks When Conflating Authentication and Authorization

| Design flaw | Consequence | Appropriate mitigation |
|---|---|---|
| **Broken Object Level Authorization (BOLA/IDOR):** checking only that the caller is logged in. | Users change IDs in URLs to read/modify others' resources. | Enforce per-record permissions, filtering by owner/tenant or policy. |
| **Trusting any JWT with a valid signature:** skipping audience/token type checks. | Tokens meant for clients or other APIs get misused. | Validate `iss`, `aud`, token type, expiration, and algorithms per profile. |
| **Trusting arbitrary roles/scopes from unverified tokens:** decoding payload to decide access. | Forged tokens can self-declare admin roles. | Verify token source and integrity before reading claims; map permissions in a controlled way. |
| **Skipping tenant isolation:** querying by global ID after authentication. | Cross-tenant data leakage. | Bind tenant in policies and actual queries. |
| **Treating Bearer tokens as proof the user is present:** stolen tokens still work. | Requests replayed under a legitimate identity. | Protect tokens in storage/transit; short-lived access tokens, sender-constrained tokens like DPoP/mTLS where suitable, anomaly monitoring. |
| **Equating MFA with admin:** granting admin privileges because the user authenticated strongly. | Unintended privilege escalation. | Separate assurance conditions and authorization into two distinct checks. |
| **Relying only on stale JWT scopes:** ignoring immediate ACL changes. | Revoked permissions remain usable. | Assess permission freshness needs, query current policies, or use suitable revocation mechanisms. |

**Replay prevention:** A Bearer access token is a credential; anyone holding an unexpired token can present it if the system lacks sender binding. Successful API token validation in that case **does not guarantee** the legitimate owner is acting. HTTPS, defense against XSS/token logging, lifetimes, anti-replay, and scope minimization must all be weighed under the threat model.

## 12. Case-Study Exercises

**Scenario A — Wrong token type:** A mobile client receives an ID token after OIDC login. The developer sends the ID token to `orders-api`, sees the signature verifies, and grants access. **Where is the bug?** The ID token has the client as its audience to attest login; the API requires an access token with the right issuer, audience, and token type, followed by authorization checks.

**Scenario B — Valid scope, wrong object:** `user-an` sends an unexpired access token with `orders.read` to read `user-binh`'s `ORD-202`. **What should happen?** Authentication may succeed; authorization must reject it due to lack of record ownership and no applicable exception relationship/permission.

**Scenario C — Permissions change after token issuance:** At 09:00 an employee holds a refund-approval role; at 09:01 the role is revoked, while the JWT expires at 09:15. **What is the risk?** If the API relies solely on stale roles inside the token, revocation policy takes effect late; choose a permission-freshness strategy matched to risk.

**Scenario D — Service-to-service:** The `shipping-worker` service gets an access token via `client_credentials` and calls `GET /orders/ORD-101`. **Who is the identity?** The principal may be the service client, not user An. The API must decide whether that service account is permitted to call the endpoint and access that specific order data.

**Self-Check:**

1. Why is `isAuthenticated() == true` insufficient to return any arbitrary order?
2. If a user logs in with MFA yet lacks permission to delete an order, should the system allow or deny?
3. An API receives a valid ID token whose audience is `orders-web`; why must the API still reject it?
4. Should a valid token lacking `orders.write` return `401` or `403` per Bearer conventions? What about an expired token?
5. Why can changing permissions after JWT issuance create a window where old permissions still work?

## 13. Key Takeaways

- **Authentication:** establishes a trustworthy principal, evidence, and authentication context; in OAuth/OIDC, logging in at the OP and an API validating an access token are **two separate steps**.
- **Authorization:** checks whether that principal is permitted to perform **a specific action on a specific resource** under current policy.
- **Successful login, a valid ID token, or a properly signed access token does not automatically grant API permissions.** Resource servers must validate access tokens of the right type/audience and enforce permission policies.
- **Scope/role is part of authorization**, yet owner, tenant, relationship, and business-state checks may still be necessary.
- **`401` typically indicates an authentication issue; `403` typically indicates a permission issue.** When hiding unauthorized resources, APIs may choose `404` per policy.
- **Authorization has a temporal dimension:** stale tokens, revoked permissions, active sessions, and replayed tokens must all be addressed in token lifecycle design.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, access tokens, and refresh tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): user authentication, ID tokens, and authentication claims.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token`, `insufficient_scope`, and HTTP responses.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): validating JWT access tokens, audience, and distinguishing token types.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token lifecycles, sender constraints, and abuse prevention.
- [Spring Security Reference — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html) and [OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): authorization mechanisms and access token verification in Java applications.
