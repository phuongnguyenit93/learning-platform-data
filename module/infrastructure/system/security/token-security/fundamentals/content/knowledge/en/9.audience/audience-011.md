# Do Not Use Issuer in Place of Audience

Suppose a system has two APIs: `orders-api` managing orders and `billing-api` managing payments. Both trust the same authorization server, `https://auth.example.test`. An access token issued **for `orders-api`** can have a valid signature, be unexpired, and be issued by the right authorization server. If `billing-api` checks only the **issuer** (`iss`) and accepts that token, the token can be used for the wrong target.

This is the mistake of confusing **who issued the token** with **whom the token was issued for**. Two questions must be checked independently:

- **Issuer (`iss`):** the token-issuing source the recipient is configured to trust.
- **Audience (`aud`):** the recipient or group of recipients for which the token is intended.

In the **Audience** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson clarifies why checking `iss` never automatically substitutes for checking `aud`; how to apply this principle to JWTs, opaque tokens, access tokens, and ID tokens in OAuth 2.0/OpenID Connect (OIDC); and how to protect APIs against cross-service token forwarding, scope confusion, token theft, and replay.

> **Principle:** Trust only the issuing source **and** accept only tokens issued **for the right recipient**, right token type, right permissions, and still valid. A token valid in context A is not necessarily valid in context B.

## 1. Exact Meaning of `iss` and `aud`

In JWT (RFC 7519), both claims belong to the *registered claims* group:

| Claim | Question to Answer | Example Value | Verification at Recipient |
| --- | --- | --- | --- |
| `iss` — issuer | **Who issued** the JWT? | `https://auth.example.test` | Exact match against configured trusted issuer; verify token with keys/mechanism bound to that issuer |
| `aud` — audience | **Whom is this token for?** | `orders-api` | Confirm the exact API or client processing it belongs to the permitted recipient set |
| `sub` — subject | Which **subject** is the token about? | `user-123` | Correctly distinguish user vs. service principal per profile; never confuse with audience |
| `client_id` | Which OAuth client relates to the token/grant? | `shop-web` | Apply client policies if needed; never treat client ID as always being the target API |
| `scope` | Which access scopes were granted? | `orders:read` | Verify action permissions per contract after verifying token and audience |

According to RFC 7519, `aud` can be **a string** or **an array of strings**. `iss` is an issuer identifier string. Values are compared per configured identifiers and contracts; never infer a relationship between the two claims merely because both contain the same domain or URL.

One issuer can issue tokens for many APIs, many clients, and many token types. Therefore:

```text
iss = https://auth.example.test
  |
  +--> access token, aud = orders-api
  +--> access token, aud = billing-api
  +--> access token, aud = reports-api
  +--> OIDC ID token, aud = shop-web (client_id)
```

**Sharing `iss` does not make these four tokens interchangeable.** Each recipient must know *which token is intended for itself* and *what purpose the token serves*.

### 1.1. `iss` Is Not the Public Key, and `aud` Is Not Scope

- `iss` identifies the **issuing party**. To verify a signed JWT, the validator uses trusted keys bound to that issuer, such as JWKS retrieved via verified metadata. Merely seeing the `iss` string in the payload does not prove the token was genuinely issued.
- `aud` identifies the **intended recipient**. It does not list action permissions: a token with `aud=orders-api` may still lack `orders:write`.
- `scope` expresses **granted permission scope** per API contract. A token with `scope=orders:read` yet `aud=billing-api` **must not** be sent to `orders-api` simply because the scope name contains `orders`.
- `client_id` is the **OAuth client identifier**, typically the application requesting the token, not automatically the resource server. One client can call multiple resource servers using **tokens targeting each corresponding audience**.

The three barriers `iss`, `aud`, and `scope` complement each other. Token type/profile, expiration, sender binding, and real resource permissions are also typically required.

## 2. Classic Bug Scenario: Checking Issuer While Ignoring Audience

Suppose the authorization server issues a JWT access token with illustrative payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456900
}
```

This token is **intended for `orders-api`**. If `billing-api` checks only signature, `iss`, and `exp`, it may accept the token despite the wrong `aud`. Consequently, a token issued for a lower-privilege or different-purpose context can be used where it is unauthorized.

**Incorrect** validation condition:

```text
accept(token) =
    signature_valid(token)
    AND token.iss == "https://auth.example.test"
    AND now < token.exp
```

**Correct basic-boundary** validation condition for `billing-api`:

```text
accept_for_billing(token) =
    signature_valid_with_trusted_issuer_key(token)
    AND token.iss == "https://auth.example.test"
    AND token.aud contains_exactly "billing-api"
    AND token_is_an_access_token_of_expected_profile(token)
    AND token_is_currently_valid(token)
    AND token_binding_is_valid_if_required(token)
    AND scope_and_business_authorization_are_satisfied(token)
```

This is a design-guiding formula. For JWT access tokens under RFC 9068, the validator must also enforce required profile header/claim rules; for opaque tokens, an appropriate status check and resource binding mechanism must be used.

### 2.1. Why Does the Vulnerability Exist Despite a Valid Signature?

A valid signature proves the message was unmodified and signed by a trusted key **according to how the validator checked**. The signature **does not itself define** which API is allowed to receive the token. If an AS signs tokens for multiple APIs using the same key, every API holding the public verification key sees a valid signature; only `aud` and each API's own policy stop wrong-target acceptance.

This is a form of **token substitution / cross-resource token confusion**: using a valid token in a different context. Misrouting a token can happen via an attacker or via accidental sending by a client/backend. No signature forgery is needed to exploit an RS that ignores audience.

## 3. Three Trust Boundaries in OAuth 2.0

The diagram below illustrates one authorization server serving two resource servers:

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant O as orders-api
    participant B as billing-api

    U->>C: View order
    C->>AS: Request token for orders-api
    AS->>AS: Verify client, grant, scope, resource
    AS-->>C: Access token: iss=AS, aud=orders-api
    C->>O: GET /orders/42 + Bearer token
    O->>O: Signature/issuer/audience/scope/owner pass
    O-->>C: Order data
    C->>B: Send same token to billing-api
    B->>B: aud does not contain billing-api
    B-->>C: 401 invalid_token
```

**Client → AS:** the client can request scopes/resources, yet the AS decides whether to issue tokens for that client and requested resource. A `client_id` sent by a public client is not an authentication secret; the AS must also enforce PKCE, redirect URIs, client authentication, and grant-specific policies where applicable.

**AS → RS (via token):** the RS trusts tokens only from configured issuers and accepts only tokens intended for the RS. For JWTs, the RS must verify signatures with the issuer's trusted keys; for opaque tokens, the RS uses secure lookup/introspection per contract.

**Client → RS:** tokens presented by clients are **untrusted data** until verified by the RS. Clients cannot grant themselves a new audience via headers like `X-Audience: billing-api`, a `resource=billing-api` parameter in an API request, or modifying the JWT payload.

In systems with an API gateway, the gateway may verify certain conditions first. However, the trust flow from gateway to RS must be explicitly defined: the RS must know which gateways are permitted to assert identity/authorization, block direct requests spoofing headers, and enforce remaining resource policies.

## 4. Validating `aud` in JWT Access Tokens

### 4.1. String or Array: Exact Matching

JWT can represent `aud` in two ways:

```json
{
  "iss": "https://auth.example.test",
  "aud": "orders-api"
}
```

```json
{
  "iss": "https://auth.example.test",
  "aud": ["orders-api", "reports-api"]
}
```

If the RS is `orders-api`, it must accept the exact audience value per the **configured contract**. Never compare by substring:

```java
// WRONG: "orders-api" is part of "orders-api-admin".
if (rawAudience.contains("orders-api")) {
    allow();
}
```

Use a validator that understands valid `aud` types, then check **exact-string membership**:

```text
expectedAudience = "orders-api"

"orders-api"                      -> Match
["orders-api", "reports-api"]     -> Match (if policy permits multi-audience)
"orders-api-admin"                -> No match
"https://api.example.test/orders" -> No match unless configured as accepted identifier
[] / null / wrong type            -> Reject per profile
```

Do not treat `orders-api`, `Orders-API`, and `https://api.example.test/orders` as equivalent merely because they look similarly named. If the system needs to change audience identifiers, a **controlled migration plan** and exact list of valid values are required. Never enable wildcards, prefixes, overly broad regexes, or arbitrary URL normalization on requests.

### 4.2. Profile-Compliant JWT Access Token Shape

A JWT access token under RFC 9068 can include a JOSE header:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "key-2026-a"
}
```

and payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "client_id": "shop-web",
  "scope": "orders:read",
  "jti": "f2b64b78-e7df-4e8e-9ef5-410d8ae1cbd1",
  "iat": 1893456000,
  "exp": 1893456900
}
```

These are two **illustrative JSONs**, not signed tokens. In real deployments, the AS must issue profile-compliant tokens; the RS must verify **signature, allowed algorithms, trusted issuer keys, access token type `typ`, issuer, audience, and required claims/lifetimes**.

`kid` only helps choose a key within the **trusted key set**, never allowing arbitrary key loading from header URLs; `alg` is not an instruction for the validator to widen allowed algorithms. Unverified claims, including `iss` and `aud`, must never be treated as trusted evidence.

### 4.3. A Minimal Validator Pipeline

An RS should:

1. **Configure trusted issuers and the RS's own audience** from deployment configuration, never accepting client-supplied "allowed issuers" or "expected audiences."
2. **Identify the token profile and matching validator suite**; use trusted JWT/OAuth libraries, algorithm allowlists, and key sources bound to configured issuers.
3. **Verify signature or token state** before taking claims for authorization decisions. Headers may be used for technical routing yet must never expand trust sources.
4. **Check `iss` matches the exact issuer** and **`aud` contains the RS's exact audience**. Reject if missing, wrong type, or mismatched per profile.
5. **Check `exp`, `nbf` if present, and other time markers** per profile; bound clock skew.
6. **Block wrong token types:** accept only access tokens per defined profile; reject OIDC ID tokens or refresh tokens as API bearer credentials.
7. **Check scopes/permissions and other constraints** such as sender-constrained tokens, client principal, tenant, owner, and resource state.

An API can accept **multiple configured trusted issuers** (e.g., multiple tenants), yet must preserve clear **issuer → key set → allowed audiences/profiles → policy** mappings. Never let a token specify an arbitrary issuer for the system to "look up keys and try." Separate issuers may reuse `sub` or `client_id`; when constructing identity, evaluate both issuer and issuance context.

## 5. Java Example: Issuer and Audience Checked Separately

The pseudocode below assumes the application uses a tested **dedicated OAuth resource server/JWT library**. `verifier.verifyAccessJwt` represents a **complete** verification process (signature, keys, algorithm, token type, issuer, audience, timestamps, and applicable profile conditions), not a Base64URL-only decoder.

```java
public Response getOrder(String bearerToken, String orderId) {
    VerifiedAccessToken token = verifier.verifyAccessJwt(
        bearerToken,
        "https://auth.example.test",  // expectedIssuer
        "orders-api"                 // expectedAudience
    );

    // Authorization conditions must still be checked after token validity.
    if (!token.scopes().contains("orders:read")) {
        return forbidden("insufficient_scope");
    }

    Order order = ordersRepository.findById(orderId);
    if (order == null) {
        return notFound();
    }

    if (!token.tenantId().equals(order.tenantId())) {
        return forbidden("cross_tenant");
    }
    if (!authorizationPolicy.canRead(
            token.subject(), token.clientId(), order)) {
        return forbidden("not_authorized_for_object");
    }

    return ok(order);
}
```

In real code, map verifier errors to appropriate HTTP responses. Invalid tokens, wrong issuers, or wrong audiences usually lead to **401 Unauthorized** with `WWW-Authenticate: Bearer` and `invalid_token` per RFC 6750 usage. Valid tokens lacking scope can lead to **403 Forbidden** and `insufficient_scope`; object/tenant permission failures must also be denied per policy.

**Do not write**:

```java
// WRONG: skips audience; fails to check token type.
Jwt jwt = jwtLibrary.verifySignature(bearerToken, trustedKey);
if (jwt.getIssuer().equals("https://auth.example.test")) {
    return runProtectedAction();
}
```

This buggy code can still accept tokens issued for other applications, expired tokens, missing scopes, or missing object permissions. **Valid signature + right issuer is not yet an authorization decision.**

## 6. Access Tokens and OIDC ID Tokens Have Different Audiences

In OIDC, an **ID token** is issued to the **client/Relying Party (RP)** to prove user authentication results. For ID tokens, audience is typically the RP's **`client_id`**.

Example where client `shop-web` receives an ID token:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "iat": 1893456000,
  "exp": 1893456900,
  "nonce": "request-bound-random-value"
}
```

An access token used to call an API has a different audience:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456900
}
```

Both share issuer, subject, and may both be JWTs signed by the AS/OP's key. Yet:

| Attribute | OIDC ID Token | OAuth Access Token |
| --- | --- | --- |
| Purpose | Authenticate user identity to client | Allow client to present API access permissions |
| Primary recipient | RP/client with `client_id` in `aud` | Resource server with matching audience |
| Validation | OIDC ID token rules: issuer, signature, audience, timestamps, nonce if applicable, flow bindings | Resource server/token profile rules: issuer, signature or introspection, audience/resource, scope, timestamps, permissions |
| Business claims | May contain `auth_time`, `acr`, `amr`, and identity claims | May contain `scope`, client/resource/permission claims per profile |
| Used as bearer token to call APIs? | **No** | **Yes**, if token matches and RS verifies properly |

**Never put an ID token in an API's `Authorization: Bearer` header.** If a resource server skips audience and token type, it may accept an ID token merely because issuer/signature are valid; that is *cross-JWT confusion*. Using separate validators for ID tokens and access tokens, checking both audience and profile, is a core defense.

### 6.1. `azp` and `client_id` Do Not Replace `aud`

In OIDC, the `azp` (*authorized party*) claim can appear in an **ID token**, especially when audience has multiple values. The RP must follow OIDC ID token validation rules, including verifying `aud` contains its `client_id` and checking `azp` when required or present per applicable rules.

`azp` **does not grant an API permission to accept ID tokens**. Likewise, an access token having `client_id=shop-web` does not mean `shop-web` is the resource server or that `aud` can be ignored.

Wrong example:

```text
if token.iss == trustedIssuer
   and token.client_id == "shop-web":
    accept_in_orders_api() // Wrong: this is only the client that requested the token.
```

Rightly, `orders-api` must verify **`aud` targeting orders-api** and other conditions. Client ID only supports policies on **who requested/may use the token** per profile, not **which API is permitted to accept the token**.

## 7. Opaque Tokens: Without a Self-Readable `aud`, What Is Checked?

Not every access token is a JWT. An **opaque access token** is a string the RS cannot interpret itself. A common mechanism is **token introspection** (RFC 7662): the RS authenticates to the AS over a protected channel and queries the token's status/metadata.

```mermaid
sequenceDiagram
    participant C as Client
    participant RS as billing-api
    participant AS as Authorization Server
    C->>RS: Bearer opaque-token
    RS->>AS: Introspection (RS authenticated)
    AS-->>RS: active, aud/resource, scope, subject... per contract
    RS->>RS: Verify token is for billing-api and check scope
    alt Right resource and sufficient permissions
        RS-->>C: Return data
    else Wrong audience/no binding
        RS-->>C: Reject
    end
```

Illustrative introspection response example:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "billing-api",
  "scope": "payments:read",
  "client_id": "shop-web",
  "exp": 1893456900
}
```

Under RFC 7662, `aud` may be returned, yet **not every AS provides the same field set**. Distinguish two designs:

1. **Introspection returns audience/resource:** RS must match against its own identifier per contract.
2. **AS enforces introspection access control per RS:** AS may reject or return `active: false` for tokens not meant for the RS calling introspection, if this is a designed and verified commitment. The RS may rely on this mechanism only when the contract tightly guarantees resource binding.

If introspection returns only `active: true` **without audience/resource or equivalent assurance that the token is intended for the RS**, the resource server **lacks sufficient proof** to treat the token as authorization meant for itself. Establish a contract with the AS or reject; never treat `iss` or `active` as proof of audience.

**`active: true` indicates the AS considers the token active in the introspection context; it does not automatically prove the caller may perform any action.** The RS must still verify scope, principal, resource permissions, tenant, and other conditions. Introspection caching must be controlled so token revocation and permission changes take effect according to risk level.

## 8. Resource Indicators: Requesting Tokens for the Right API

OAuth 2.0 provides **Resource Indicators** (RFC 8707) so clients can specify the target resource when supported by the AS. Example where a client wants an access token for `orders-api`:

```http
GET /authorize?response_type=code
  &client_id=shop-web
  &redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback
  &scope=openid%20orders%3Aread
  &resource=https%3A%2F%2Fapi.example.test%2Forders
  &state=<random-state>
  &code_challenge=<pkce-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

This illustrates parameters, not a complete ready-to-use request; the client must generate `state`/PKCE properly and URL-encode per rules. After evaluating client, grant, resource, and scope, the AS can issue an access token carrying an audience matching the approved resource:

```text
Requested resource: https://api.example.test/orders
Audience in access token: "orders-api"
```

There is no requirement that **the `resource` string must always match the `aud` string identically**; it can be a mapping agreed by AS/RS. Clients must not guess mappings or edit `aud` claims. The authorization server must decide which resource the token targets per policy, not accept arbitrary resource URLs supplied by the client.

### 8.1. What If a Client Needs to Call Two APIs?

A client can request separate tokens for each resource if supported by the AS:

```text
Access token A: iss=auth.example.test; aud=orders-api; scope=orders:read
Access token B: iss=auth.example.test; aud=billing-api; scope=payments:read
```

This is generally easier to bound in usage scope than one token shared across multiple audiences. In practice, an AS may support multi-audience tokens per policy, yet that design widens where the token can be presented and complicates scope semantics/revocation. Using separate tokens limits impact if one API's token leaks.

If RS `billing-api` receives token A, it must **reject**; if the client needs token B, the client must execute an AS-permitted flow. Never let a client send token A with `resource=billing-api` in an API request to "swap audience."

## 9. Multi-Audience: Cases Requiring Careful Control

JWT allows:

```json
{
  "iss": "https://auth.example.test",
  "aud": ["orders-api", "reports-api"],
  "scope": "orders:read"
}
```

A multi-audience token can be accepted by multiple resource servers **if profile, AS, and each RS's policy permit**. Hence not every `aud` array is wrong. However, this brings risks:

- When a token leaks from one place, it can be presented to other audiences in the set.
- A similarly named scope can be interpreted differently by two APIs; a clear contract on meaning at each resource is needed.
- Revocation, caching, lifetimes, and sender constraints can be difficult to coordinate across multiple RSs.
- An API easily falls into the bug of "any audience in the array suffices" instead of "is **this exact API's** audience present."

An RS should not demand a single-element `aud` if the AS intentionally issues permitted multi-audience tokens; nor should it accept an overly broad multi-audience token when the RS's own policy only permits tokens targeting itself. **Multi-audience acceptance policies must be explicitly designed and tested.**

## 10. Microservices: Service A's Token Does Not Automatically Work at Service B

Suppose `checkout-service` receives an access token:

```text
iss = https://auth.example.test
aud = checkout-service
scope = checkout:place
```

Next, checkout needs to call `inventory-service` to reserve stock. **Never forward checkout's token blindly** to inventory. Even when both services trust the same issuer, `inventory-service` must check its own audience and will reject tokens with only `aud=checkout-service`.

Suitable implementation paths, depending on business logic:

- **Service-to-service:** `checkout-service` uses an access token targeting `inventory-service` via a suitable grant like `client_credentials`, with service scopes and least privilege. This token represents the service principal, not automatically the end user.
- **Calling on behalf of the user:** use an AS-supported delegation/token exchange mechanism (e.g., RFC 8693) to receive a new token for audience `inventory-service` and restrict permissions per delegated context. Never "change" audience by editing the JWT or copying subject.
- **Gateway issuing internal tokens:** if the design uses a gateway intermediary, ensure each internal token has proper issuer, audience, lifetime, and trusted channel; backends never trust self-asserted identity headers from the Internet.

```mermaid
flowchart TD
    C["Client with token aud=checkout-service"] --> A["checkout-service"]
    A --> B{"Need to call inventory-service?"}
    B -->|No| E["Process internally in checkout"]
    B -->|Yes| AS["AS issues/exchanges token per allowed rights"]
    AS --> T["New token: aud=inventory-service"]
    T --> I["inventory-service verifies iss + aud + scope"]
    I --> R{"Resource permissions met?"}
    R -->|Yes| OK["Reserve stock"]
    R -->|No| DENY["Reject"]
```

### 10.1. Sender-Constrained Tokens Do Not Replace Audience

Mechanisms like **DPoP** or **mTLS** can bind an access token to the user's key/certificate, limiting someone who only steals the token elsewhere from reusing it. However, a token bound to a valid sender yet carrying `aud=checkout-service` **still must not be accepted at `inventory-service`**.

Conversely, a token with the right audience that is a stolen bearer token can still be replayed during its validity window. Audience validation and token theft/replay defenses are **two independent layers of protection**.

## 11. Distinguishing Issuer, Audience, and Scope Across Scenarios

| Scenario | `iss` | `aud` | `scope` | Decision by `orders-api` |
| --- | --- | --- | --- | --- |
| Right target, unexpired, authorized | Trusted AS | `orders-api` | `orders:read` | Proceed to check owner/tenant/resource |
| Token intended for billing | Trusted AS | `billing-api` | `orders:read` | **Reject** due to wrong audience |
| Token from another AS | Untrusted AS | `orders-api` | `orders:read` | **Reject** due to wrong issuer/verification source |
| Token missing audience in required profile | Trusted AS | Missing | `orders:read` | **Reject**; do not substitute issuer |
| Token from another client with right audience | Trusted AS | `orders-api` | `orders:read` | Proceed only if client/principal allowed by policy |
| ID token of shop-web | Trusted AS | `shop-web` | Not API permissions | **Reject** due to wrong token type/audience |
| Right audience yet missing scope | Trusted AS | `orders-api` | `orders:write` | **Reject** read permission |
| Right audience/scope yet wrong tenant | Trusted AS | `orders-api` | `orders:read` | **Reject** resource permission |
| Right issuer/audience yet expired | Trusted AS | `orders-api` | `orders:read` | **Reject** expired token |

The "proceed" decision in the table **does not allow every request**: the RS must still verify token binding, object-level permissions, and other policy conditions.

## 12. Anti-Patterns That Commonly Cause Audience Bugs

| Anti-Pattern | Why Is It Wrong? | Right Design |
| --- | --- | --- |
| Checking only `iss` because "every service shares one AS" | Same issuer can issue tokens for many recipients | Each RS configures its own `expectedAudience` |
| Using `iss` as `expectedAudience` | Confuses token issuer with token consumer | Use concrete resource identifier agreed by AS/RS |
| Verifying only signature and `exp` | Tokens from other APIs still have valid signatures/lifetimes | Verify issuer, audience, type, scope, and permissions |
| Accepting token if `aud` contains API name substring | Falsely matches `orders-api-admin`, paths, or similar domains | Exact string/member matching per profile |
| Filling in default from `iss` when `aud` is missing | Grants token acceptance AS never issued | Reject if audience is required by contract |
| Treating `client_id` as RS audience | Requesting client differs from target API | Verify `aud` dedicated to RS |
| Using OIDC ID token to call APIs | ID token is for RP/client | Use access token with right audience and token type |
| Treating opaque introspection `active=true` as sufficient | Active state does not identify target RS | Check aud/resource binding or RS-scoped introspection commitment |
| Gateway accepts all audiences and forwards raw token | Backends may receive tokens meant for other apps | Enforce audience per resource or use right-audience internal tokens |
| Every service accepts any issuer read from payload | Attackers self-issue tokens and supply issuer/keys | Configured allowlist of issuers/keys/profiles |
| Sharing multi-audience across every API | Leaked token widens usage surface; hard to govern scopes | Prefer narrow audience, explicit contracts, and proper TTL |
| Token exchange without restricting target audience/scope | Service can request privilege-escalating tokens | AS checks client, delegation, audience, scope, and downscoping policy |

### 12.1. Is "Just Using HTTPS" Enough?

**No.** HTTPS protects tokens in transit between endpoints, yet does not prove the token was issued for the API. A token misrouted by a client or leaked from another service can still have a valid signature. The resource server must verify tokens and audiences at the application layer per the trust architecture.

### 12.2. Does Changing Signing Keys Solve Wrong-Audience Bugs?

**Not completely.** Each API can use different key/issuer configurations to narrow trust scope, which is a helpful supplementary design. When multiple APIs share one issuer, **audience validation remains a critical requirement** of the contract. `kid` or key rotation is not a mechanism to mark which API a token belongs to.

## 13. Token Lifecycle, Revocation, and Replay Risk

Audience is decided **at token issuance**. During a token's lifecycle, other conditions can change:

1. **Issuance:** AS evaluates client, grant, scope, resource; issues token only for permitted audiences.
2. **Storage:** client protects access tokens; leaked bearer tokens can be used by whoever holds them.
3. **Usage:** RS verifies issuer, audience, type, lifetime, token binding, and permissions on each request.
4. **Renewal:** refresh tokens are sent to the AS token endpoint, **not** to the RS. New tokens may carry audience/scope per permitted grant and policy, never elevating rights arbitrarily.
5. **Revocation/expiration:** AS/RS need suitable mechanisms to reflect revoked tokens and changed permissions. Self-verifying JWTs may remain accepted until `exp` unless RS checks extra state; opaque introspection can reflect revocation subject to cache.

**Audience is not an anti-replay mechanism.** If a bearer access token is stolen, an attacker can try replaying it at the token's **right audience** until the token is rejected. Therefore, alongside `aud` checks, HTTPS, storage protection, proper TTLs, revocation capability, scope limits, and sender-constrained mechanisms where required are needed.

If a token is presented to the **wrong audience**, the RS must reject even if the token is not stolen, not expired, and has broad scopes. There is no security justification for "widening audience" merely to improve user experience.

## 14. Test Suite for Issuer and Audience

| Test | Input | Expectation at `orders-api` |
| --- | --- | --- |
| Right issuer and audience | `iss=AS`, `aud=orders-api` | Proceed to check token type/scope/owner |
| Right issuer, wrong audience | `iss=AS`, `aud=billing-api` | Reject |
| Wrong issuer, right audience | `iss=attacker-AS`, `aud=orders-api` | Reject; never fetch keys of new issuer |
| Missing audience | No `aud` in mandatory JWT access token profile | Reject |
| Wrong audience type | `aud=123`, `aud={}`, `aud=null` | Reject per JWT/profile |
| Valid audience array | `aud=["orders-api","reports-api"]` | Accept audience if multi-audience policy permits |
| Array lacking current API | `aud=["billing-api","reports-api"]` | Reject |
| Lookalike string | `aud="orders-api-admin"` | Reject, no substring match |
| URI form outside alias | `aud="https://api.example.test/orders"` while expected is `orders-api` | Reject unless configured for migration |
| RP's ID token | `aud="shop-web"`, same issuer | Reject for wrong type/audience |
| Wrong JWT header `typ` | Token with same issuer/audience yet profile is not access token | Reject |
| Bad JWT signature | Payload `iss`/`aud` match yet forged signature | Reject |
| Expired JWT | `exp <= now` | Reject |
| Right audience yet missing scope | Has `aud=orders-api`, lacks `orders:read` | Deny permission |
| Right scope yet accesses another tenant's resource | Has `orders:read`, wrong owner/tenant | Deny object permission |
| Opaque token for billing | Introspection returns active yet `aud=billing-api` | Reject |
| Opaque token lacking audience binding | Active yet no aud/resource binding contract | Reject or handle integration failure safely |
| Client sends `X-Audience: orders-api` | Actual token has `aud=billing-api` | Reject; ignore untrusted header |
| Service A token sent to B | `aud=service-A`, calls `service-B` | B rejects; needs right-audience token |
| Token replayed at its own audience | Same bearer token sent repeatedly | RS still enforces policy; anti-replay is an independent control |

When testing JWTs, test both tokens genuinely signed with **test keys** and forged-signature/wrong-issuer tokens; you cannot verify secure flows merely by decoding JSON payloads. For opaque tokens, test introspection `active`, audience, caching, revocation, and network errors. Configuration should be tested on **every resource server**, including late-deployed nodes or gateway-proxied endpoints.

## 15. Pre-Production Readiness Checklist

1. **Expected issuer:** Does the RS have a fixed list of trusted issuers, along with key/JWKS mappings or secure introspection?
2. **Expected audience:** Does each API have its own audience per AS contract, checked by exact match/membership, never inferred from `iss` or `client_id`?
3. **Token type:** Do ID tokens, access tokens, refresh tokens, and authorization codes have separate validators/recipients? Does the RS accept only profile-compliant access tokens?
4. **JWT validation:** Are signature, algorithm allowlist, issuer, audience, `exp`/`nbf`, and profile claims verified without trusting pre-verification headers/claims?
5. **Opaque validation:** Does the RS have audience/resource binding info from the AS or strong RS-scoped introspection commitments?
6. **Scope and permissions:** After checking audience, does the RS still evaluate scope, principal, client, owner, tenant, and resource state?
7. **Resource indicators:** If using RFC 8707, does the AS control which resources clients may request and map them clearly to token audience?
8. **Microservices:** Does each hop use a right-audience token or AS-controlled delegation/token exchange without blindly forwarding tokens?
9. **Multi-audience:** If allowed, are each RS, scope semantics, TTL, token leak risks, and denial policies clearly defined?
10. **Lifecycle:** Are storage, refresh, revocation, introspection caching, and DPoP/mTLS where applicable designed independently of audience checks?
11. **Observability:** Do logs and metrics distinguish `invalid_issuer`/`invalid_audience` internally without recording raw tokens or sensitive data?
12. **Testing:** Do tests cover wrong issuer, wrong audience, missing audience, token type confusion, wrong scope, cross-tenant access, and token replay?

## Summary

**Issuer (`iss`) tells who issued the token; audience (`aud`) tells whom the token is intended for.** One authorization server can issue tokens for many APIs and many clients, so verifying a valid signature and issuer is **not enough** to decide whether a token may be used at the current resource server. For JWTs, the RS must perform exact audience matching after verifying the token; for opaque tokens, introspection/status sources with equivalent resource-binding guarantees are required. For OIDC, ID tokens carry client-targeted audiences, while access tokens must be used at APIs matching their audience. Once both `iss` and `aud` pass, the RS must still verify scope, lifetime, sender binding, tenant, and permissions on the actual resource.

**References:** RFC 7519 (JSON Web Token, `iss` and `aud`); RFC 8725 (JSON Web Token Best Current Practices, token substitution and cross-JWT confusion); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 7662 (OAuth 2.0 Token Introspection); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 8693 (OAuth 2.0 Token Exchange); RFC 9700 (OAuth 2.0 Security Best Current Practice); OpenID Connect Core 1.0.
