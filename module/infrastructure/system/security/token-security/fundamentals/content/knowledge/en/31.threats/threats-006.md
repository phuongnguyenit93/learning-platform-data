# Audience Confusion

**Audience confusion** is a security flaw that occurs when a system accepts a **cryptographically valid token** that was **not issued for that system**. In OAuth 2.0/OIDC, an attacker can take an **access token** issued for API A and present it to API B, or present an **ID token** issued for an OIDC client to a Resource Server (RS). If the recipient verifies only the signature, `iss`, `exp`, or `scope` while ignoring **audience (`aud`)** and **token purpose**, a token meant for one context can be misused in another.

This lesson belongs to the **Threats** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, covering the trust model and token lifecycle: distinguishing JWTs from opaque tokens, access/refresh/ID tokens, authentication, OAuth 2.0/OIDC authorization, issuance, validating claims, scopes, and audiences, storage, revocation, and preventing token theft or replay.

**Core principle:** A Resource Server must **accept only access tokens issued for that specific Resource Server by a trusted Authorization Server (AS)**, with matching token type, issuer, lifetime, scope, and bindings. A valid signature proves **who signed** and **integrity**, not that **every service is a legitimate recipient**.

> A token can be **valid** at the Billing API and **invalid** at the Orders API at the exact same moment, even if both APIs share the same issuer and JWKS. That is proper behavior, not an OAuth bug.

## 1. What Question Does Audience Confusion Address?

Imagine a system with one issuer `https://auth.example.test` and three components:

- **`orders-web`:** OIDC/OAuth client where users sign in.
- **`orders-api`:** API for reading and updating orders.
- **`billing-api`:** API for processing invoices.

The AS issues token `T_BILLING`:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://billing-api.example.test",
  "client_id": "orders-web",
  "scope": "billing:read",
  "exp": 1800003600
}
~~~

Assume the actual JWT has a valid signature, has not expired at verification time, and was issued for client `orders-web`. **Orders API must still reject `T_BILLING`**, because `aud` points to **Billing API**, not Orders API.

A flawed implementation typically does this:

~~~text
verify JWT signature        PASS
check iss                   PASS
check exp                   PASS
check user exists           PASS
check some role/scope       PASS or overly loose check
--------------------------
allow request               WRONG: failed to check aud/purpose
~~~

A proper implementation does this:

~~~text
verify token structure/type, signature, trusted key
check iss, exp, nbf and other profile claims
require access-token purpose
require aud contains THIS resource's configured audience
require scope/permissions for THIS endpoint
require sender proof, if bound token
require tenant/object-level policy
--------------------------
allow only if ALL checks PASS
~~~

Audience confusion belongs to **token substitution / cross-resource token misuse**. It does not require breaking signatures, decrypting JWTs, or knowing private keys; the attacker exploits the **missing recipient binding** at the verifier.

## 2. Trust Model: Issuer, Client, and Resource Server

~~~mermaid
flowchart LR
    U["User"]
    C["OAuth/OIDC Client: orders-web"]
    AS["Authorization Server: auth.example.test"]
    O["Orders API: aud=orders-api"]
    B["Billing API: aud=billing-api"]
    JWKS[("Trusted AS JWKS")]

    U -->|"Login / consent"| C
    C -->|"Authorization Code + PKCE"| AS
    AS -->|"Access token for Orders"| C
    AS -->|"Access token for Billing (if grant permits)"| C
    AS -->|"Publish signing public keys"| JWKS
    C -->|"Bearer token aud=orders"| O
    C -->|"Bearer token aud=billing"| B
    O -->|"Verify signature with right issuer's key"| JWKS
    B -->|"Verify signature with right issuer's key"| JWKS
~~~

Two APIs can share **the same JWKS and issuer**, because signatures are produced by the AS. Precisely for that reason, **the signature does not distinguish which API a token is for**: that job belongs to the **`aud` claim or equivalent audience binding in the introspection contract**.

Distinguish five identifiers:

| Value | Who/What It Identifies | What It Validates |
|---|---|---|
| **`iss`** | Token **issuer**, typically the AS/OP | Correct trusted issuer/tenant |
| **`aud`** | **Intended recipient** of the token | Whether the token is meant for this specific RS/RP |
| **`client_id`** | OAuth client granted/behind the grant | Client registration and policy; **does not replace `aud`** |
| **`sub`** | Subject: user or client/service identity per grant/profile | Principal identity/authorization; **does not replace `aud`** |
| **`scope`** | Permissions granted in the grant/access token | Permitted actions; **does not replace `aud`** |

**Right user, right client, and right issuer can still mean wrong audience.**

## 3. `aud` in RFC 7519: String or Array

In JSON Web Token (RFC 7519), `aud` (*Audience*) identifies the principals the JWT is intended for. A JWT processor **must reject** a token when an audience claim is present and **it does not identify itself in the audience set**.

Two standard representations:

~~~json
{
  "aud": "https://orders-api.example.test"
}
~~~

~~~json
{
  "aud": [
    "https://orders-api.example.test",
    "https://reports-api.example.test"
  ]
}
~~~

- `aud` can be a **string** or an **array of strings**.
- StringOrURI comparison per RFC 7519 uses **exact, case-sensitive string matching**, without mutating values for a "close match."
- Never call `contains()` on a string to match a partial audience.
- Never treat a missing `aud` as "token for all APIs."
- A **generic** JWT may not require `aud` in every use case; however, the **OAuth JWT access token profile RFC 9068 requires this claim**, and the RS must enforce audience per system contract.

Examples:

~~~text
Expected audience:
    https://orders-api.example.test

Token aud:
    https://orders-api.example.test            => MATCH
    https://billing-api.example.test           => REJECT
    https://orders-api.example.test/admin      => REJECT
    https://orders-api.example.test/           => REJECT if config differs on slash
    https://ORDERS-api.example.test            => REJECT under exact string match
    https://orders-api.example.test.attacker.tld => REJECT
    [https://billing-api.example.test,
     https://orders-api.example.test]          => Audience MATCH,
                                                 still must pass other checks
~~~

**Never lowercase hostnames, strip slashes, truncate paths, or resolve DNS when matching audiences.** Audience is a **logical identifier agreed upon between AS and RS**, not a URL the application calls during validation. Implicitly normalizing it can collapse two distinct identifiers into one.

## 4. Attack Scenario: Billing Token Accepted at Orders

~~~mermaid
sequenceDiagram
    autonumber
    actor A as Attacker or Compromised Client
    participant AS as Authorization Server
    participant BA as Billing API
    participant OA as Misconfigured Orders API

    A->>AS: Request AT for Billing via valid grant
    AS-->>A: JWT T with aud=billing-api, valid iss
    A->>BA: GET /invoices with T
    BA->>BA: Verify signature, aud=billing, scope
    BA-->>A: Response per Billing permissions
    A->>OA: GET /orders/123 with same token T
    OA->>OA: Verify signature + exp + iss
    Note over OA: Missing check for aud=orders-api
    OA-->>A: Orders data exposed if ACL/scope also weak
~~~

**Exploitation conditions:** the attacker must hold a token validly signed by the AS (issued to themselves for another service or stolen from a user), and the target RS must lack or misimplement audience/purpose validation. A wrong-audience token alone **may not suffice** if scopes, roles, tenants, and object-level ACLs are strong; nevertheless, missing audience validation is an independent flaw that must be fixed.

**Proper layered defenses:**

1. AS issues access tokens with an audience specifying only permitted resources.
2. Orders API pins `expectedAudience=orders-api` and performs exact matching.
3. Orders API verifies `scope=orders:read` or equivalent permissions.
4. Orders API verifies permissions for **order 123** belonging to the user/tenant.
5. Token matches purpose and sender proof when applicable.

A token **legitimately issued for one API** can become a **context-confusion weapon** if another API skips audience validation.

## 5. Distinguishing Access Tokens from ID Tokens to Stop Cross-JWT Confusion

OAuth access tokens and OIDC ID tokens serve different purposes:

| Token | Intended Recipient | Typical Audience | Must Never Be Used As |
|---|---|---|---|
| **OAuth access token** | **Resource Server / API** | RS identifier, e.g., `https://orders-api.example.test` | Not an ID token for RP login |
| **OIDC ID token** | **Relying Party / OIDC Client** | OAuth/OIDC `client_id` like `orders-web` | Must never be used as a bearer access token for Orders API |
| **Refresh token** | **Authorization Server token endpoint** | AS grant/client binding, not necessarily JWT `aud` like an AT | Must never be sent to an RS to call APIs |
| **Authorization code** | AS token endpoint per flow | Code + redirect/client/PKCE binding | Not an access token |
| **Device code** | AS token endpoint for device grant | Device/client binding | Not a token for calling APIs |

Illustrative ID token payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-web",
  "iat": 1800000000,
  "exp": 1800000600,
  "nonce": "nonce-for-oidc-request"
}
~~~

JWT-profile access token intended for Orders API:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "client_id": "orders-web",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "access-token-pseudo-001"
}
~~~

**Both JSON blocks above are illustrative payloads for learning, not signed JWTs.** They share the same `iss` and `sub` yet have **different recipients and purposes**. An RS checking `aud=orders-web` and concluding "the ID token is for this app so it can call Orders API" is wrong: the client ID is the recipient of the ID token, not the access token's audience.

### JWT `typ` Distinguishes Token Use

JWT access tokens per **RFC 9068** carry a JOSE header `typ` of `at+jwt` (or `application/at+jwt` as allowed by the profile). Illustrative header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "orders-signing-2026"
}
~~~

A Resource Server implementing RFC 9068 must validate **token type/profile** alongside signature, issuer, audience, timestamps, and scope. **Do not rely solely on `typ`**: attackers cannot sign forged headers if the RS verifies properly, yet `typ` alone **does not** prove the AS issued the token for this specific RS.

**Do not apply RFC 9068 rules to every OAuth token if the AS does not follow that profile.** When a provider uses opaque tokens or JWT access tokens under a different profile, define a clear validation contract enforced by the RS. Never "disable audience/typ checks" to paper over integration errors.

## 6. `client_id`, `azp`, `sub`, and `scope` Do Not Replace `aud`

A common mistake is **checking `client_id` in place of resource audience**:

~~~text
JWT:
    iss       = https://auth.example.test
    client_id = orders-web
    aud       = https://billing-api.example.test
    scope     = billing:read

Orders API:
    if client_id == "orders-web":
        accept   # WRONG: token is still for Billing
~~~

**`client_id`** only identifies the OAuth client involved in issuance. One client can obtain tokens for **multiple RSs** across separate grants.

**`azp`** (*authorized party*) is an OIDC claim that may appear in an **ID token**, particularly for multi-audience ID tokens. It **does not replace** `aud` validation for access tokens at a Resource Server. Assuming `azp=orders-web` lets Orders API accept any token for that client is a bug.

**`sub`** is the subject the token was issued for; in `client_credentials` flows, the subject may be a client/service principal per profile. Recognizing `sub=user-42` does not prove the token is meant for that RS or carries sufficient scopes.

**`scope`** describes permissions, not the recipient. Even if two APIs share a scope name like `read`, each RS still needs a valid audience. Avoid overly generic scope names and never use substring matching:

~~~java
// WRONG: "orders:read:any" contains "orders:read".
boolean allowed = scopeString.contains("orders:read");
~~~

Split scopes on whitespace and match **exact elements**, and **only after audience and token purpose have passed**.

## 7. Audience Confusion Often Accompanies Issuer/Multi-Tenant Confusion

Sharing a hostname does not mean sharing an issuer, for example:

~~~text
Issuer Retail:
    https://login.example.test/realms/retail

Issuer Admin:
    https://login.example.test/realms/admin

Retail Orders API accepts:
    iss = https://login.example.test/realms/retail
    aud = https://orders-api.example.test/retail
~~~

A token from the Admin tenant might carry a valid signature under another keyset or a shared JWKS. If Orders API caches JWKs **by `kid` alone** without pinning the issuer and matching `aud`, tokens from other tenants can be confused.

Defenses:

- **Exact issuer matching** against the issuer pinned for the tenant.
- **JWKS/key sets bound to trusted issuers**; never fetch URLs from JWT `jku`/`x5u` or user input.
- **Exact audience matching** within the corresponding tenant/resource context.
- **Never use email or bare subject as a global identity**: the pair `(iss, sub)` is generally appropriate.
- **Tenant/object authorization** after token validation, rather than reading `tenant_id` from an unverified payload.

An access token from a trusted issuer **with the wrong audience** must be rejected, even for the same user, client, and tenant.

## 8. Conditions That Make the Flaw Especially Dangerous

| Context | Why Audience Confusion Happens Easily | Primary Mitigation |
|---|---|---|
| **Multiple APIs sharing AS/JWKS** | Signature checks pass at every API | Each RS configures its own expected audience |
| **API Gateway** | Gateway validates token once and forwards everywhere upstream | Propagate verified context with proper scope; downstream enforces its own audience/policy |
| **Cross-service microservice calls** | Service A forwards user's token to B when token targets A only | Token exchange or an AT issued for B |
| **Multi-tenant SaaS** | Caching metadata/keys by hostname instead of issuer/tenant | Partition trust config, issuer, `aud`, and tenant |
| **OIDC apps** | ID tokens mistaken for API tokens due to shared JWT format | Token-type separation and OIDC vs. OAuth audiences |
| **Multi-resource Mobile/SPA** | Storing one global token and sending it to all APIs | Store/route tokens per RS/resource |
| **Legacy introspection** | RS checks only `active:true`, ignoring `aud` | RS-specific AS contract, enforce audience |
| **Permissive JWT libraries** | Decoder checks only signature/exp | Custom audience validator and negative tests |
| **Multi-audience access tokens** | One token holds authority at multiple RSs, expanding blast radius | Multi-aud only when intentional with clear scope/policy |
| **Unconstrained Token Exchange/OBO** | Internal services accept source tokens directly | Exchange for target audience issued by AS |
| **Proxies / reverse proxies** | RS derives audience from the request `Host` header | Read expected audience from trusted config |

**Never compute expected audience from `Host`, `X-Forwarded-Host`, or request query parameters.** Attackers can control those headers if proxy trust is misconfigured. Expected audience must come from **registration/trusted deployment configuration**.

## 9. Audience Must Be Validated at the Exact Resource Server

The Resource Server is the **intended recipient** of an OAuth access token. Even when signed by the right AS key, the RS must verify:

1. **Token accepted under the active profile:** JWT access token, opaque token introspection, or sender-constrained profile.
2. **Verification source:** trusted issuer/AS; signature/algorithm/JWKS or authenticated introspection.
3. **Audience:** exact RS identifier in `aud` or equivalent guarantee via AS–RS contract.
4. **Expiry and timestamps:** `exp`/`nbf`, `iat`, clock policy, and revocation state where applicable.
5. **Scope/permissions:** rights required for the HTTP method/resource action.
6. **Sender proof:** DPoP/mTLS if the token is key/certificate-bound.
7. **Business authorization:** subject/client/tenant/object ownership and authorization rules.

An RFC 9068 JWT access token profile includes `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, `jti`, and other profile conditions. To a Resource Server, **`aud` is not a UI hint**; it is a mandatory control against token substitution.

### What If `aud` Is Missing from a Token?

For **RFC 9068 JWT access tokens**, treat it as a profile violation and **reject**. For opaque tokens, introspection metadata may be optional and the AS may enforce RS-specific rules, yet the RS must have an **explicit verifiable trust contract** (see the introspection section). **Never assume a token without an audience works for every service.**

## 10. Never Confuse Validity Signals with Access Rights

A request bearing token `T` might show:

~~~text
Signature valid?                YES
Issuer trusted?                 YES
Token not expired?              YES
Client allowed to obtain token? YES
Subject recognized?             YES
Audience matches this RS?       NO
-------------------------------------
Authorization decision:         REJECT
~~~

Even if the audience matches:

~~~text
Audience matches?               YES
Scope includes orders:read?     YES
Order 123 belongs to subject?   NO
-------------------------------------
Authorization decision:         REJECT
~~~

**Audience checks are necessary, not sufficient.** Likewise, role, scope, and owner checks **cannot compensate** for a wrong audience. These controls defend in layers, not as "OR" conditions.

### HTTP Status Codes Returned to Clients

- **Access token with wrong audience, wrong issuer, wrong token purpose, expired, or bad signature:** typically **401 Unauthorized**, with `Bearer error="invalid_token"` challenge per RFC 6750 for Bearer auth.
- **Token has right audience and is valid yet lacks scope:** typically **403 Forbidden**, potentially `insufficient_scope`.
- **Token has right scope yet cannot read the specific object:** **403** or **404** per policy to avoid leaking object existence.
- **AS introspection times out / RS cannot authenticate:** no trustworthy verdict; fail closed and optionally return **503**, never assuming the token is active.

**Never echo the raw token or sensitive claim details** in error messages merely to explain an audience mismatch.

## 11. Multi-Audience Tokens: Permitted Only When Intentional

RFC 7519 allows `aud` to be an array:

~~~json
{
  "iss": "https://auth.example.test",
  "aud": [
    "https://orders-api.example.test",
    "https://reports-api.example.test"
  ],
  "scope": "orders:read reports:read",
  "exp": 1800003600
}
~~~

Both Orders and Reports **can** accept that their audience is in the array, **provided the AS intentionally issued a token with that scope and both RSs are designed for a multi-resource token**. However:

- An exposed token has a **larger blast radius** across multiple RSs.
- `scope` and permission claims must have unambiguous meanings or be resource-partitioned; overlapping scope names cause confusion.
- Logs, caches, and token bindings must preserve RS context rather than collapsing two API policies into one.
- Matching audience on one RS must **never skip** any other checks.
- Never allow clients to arbitrarily add extra audiences to a token request unchecked by the AS.
- When RSs differ in trust level or data sensitivity, **prefer per-RS access tokens**.

**Do not make a blanket rule that "every multi-audience token is always invalid globally,"** since JWT/OAuth permits multiple audiences. Still, an individual system **may** prohibit them by policy when unnecessary or too risky.

## 12. The AS Must Issue Tokens Scoped to the Right Resource

Many "audience confusion" flaws originate **at token issuance**:

- AS issues every access token with an overly broad `aud=all-services`.
- Client requests arbitrary audiences from unchecked input and the AS grants them without checking client resource permissions.
- AS puts the app's `client_id` into `aud` of an API access token, leaving RSs without distinct identifiers.
- AS issues the same token for every microservice even though the user consented to only one service.
- Scopes are unattached to resources and interpreted differently across RSs.

### The `resource` Parameter per RFC 8707

**OAuth 2.0 Resource Indicators (RFC 8707)** lets clients indicate the target resource, for example:

~~~http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=openid%20orders%3Aread&state=<STATE>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256&resource=https%3A%2F%2Forders-api.example.test HTTP/1.1
Host: auth.example.test
~~~

The AS must **validate client registration, allowed resources, consent, scopes, and policy** before issuing tokens. Once issued, `aud` may be derived from the resource indicator or an AS mapping; **do not assume token `aud` is always byte-for-byte identical to the `resource` parameter** if the provider defines a custom mapping contract.

Illustrative dummy token response after Authorization Code + PKCE:

~~~json
{
  "access_token": "<AT_FOR_ORDERS_API>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

A client needing to call Billing API should request a **new token for Billing**, or use an AS-supported **token exchange** mechanism, rather than sending `AT_FOR_ORDERS_API` to Billing.

**`resource` is a request, not a blank check for the client to write its own audience.** The AS controls issuance, and the RS verifies the actual audience on the token it receives.

## 13. Token Exchange / OBO: Passing Identity Across Services Without Mixing Audience

A common flow:

~~~text
Browser/App -> Gateway -> Orders API -> Shipping API
                         (user wants to view delivery status)
~~~

If the client holds `AT_ORDERS` with `aud=orders-api`, Orders API **should not blindly forward that token** to Shipping API. Shipping API is a separate Resource Server with expected audience `shipping-api`.

### Proper Solution

- Orders API calls the AS for **token exchange** per RFC 8693 or a registered provider delegated/on-behalf-of mechanism.
- The AS validates the subject token, client/service, delegation rights, requested audience/resource, scopes, and policy.
- The AS issues `AT_SHIPPING` scoped to audience `shipping-api` with minimal scopes, optionally carrying actor/delegation context per profile.
- Shipping API validates **`AT_SHIPPING`** itself, never trusting Orders API's word that "we already checked upstream."

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders API
    participant AS as Authorization Server
    participant S as Shipping API

    C->>O: GET /orders/123/shipping + AT_ORDERS (aud=orders)
    O->>O: Verify issuer, aud=orders, scope, order ACL
    O->>AS: Token exchange: subject_token=AT_ORDERS, audience=shipping
    AS->>AS: Verify delegation + allowed resource/scope/client
    AS-->>O: AT_SHIPPING (aud=shipping, scope=shipping:read)
    O->>S: GET /shipments/... + AT_SHIPPING
    S->>S: Verify issuer, aud=shipping, scope/tenant
    S-->>O: Shipping data
    O-->>C: Authorized aggregated response
~~~

**RFC 8693 Token Exchange does not mean the AS must grant every requested audience.** Every exchange request is subject to **client authentication, grant/consent, and authorization policies**. Never use token exchange as a workaround for wrong audiences by issuing an all-powerful service token.

### Distinguishing `actor` and `subject`

In delegated tokens, `sub` may represent the user while `act` (*actor*) identifies the acting service per profile. **`act` does not replace `aud`**: Shipping API must still be the token's audience and enforce actor/subject/tenant permissions appropriately.

## 14. API Gateway Token Validation Does Not Exempt Downstream Audience Checks

Systems frequently place a gateway in front of multiple APIs. Distinguish two models:

| Architecture | Who Verifies the Token? | How Should Audience Be Bound? |
|---|---|---|
| **Gateway pass-through token** | Gateway may inspect, backend RS still sees AT | Backend validates `aud`/scope for its own resource, or follows an explicit contract |
| **Gateway terminates auth + trusted identity headers** | Gateway verifies token; backend receives gateway-signed/authenticated context over a trusted channel | Gateway maps routes to the exact backend audience; backend locks down header sources and authorization |
| **Gateway token exchange** | Gateway exchanges AT for a dedicated internal downstream token | Internal token audience targets only the downstream service with short binding |
| **Service mesh identity** | mTLS between services authenticates workloads | Does not prove end-user access token has the right audience |

A notable pitfall:

~~~text
Gateway checks:
    signature OK
    iss OK
    exp OK

Gateway routes:
    /api/billing/* -> Billing
    /api/orders/*  -> Orders

Gateway FORGETS:
    Match token audience to target route/resource

Result:
    token with aud=billing may pass gateway to Orders.
~~~

**Never derive expected audience from a raw client-sent path without a trusted mapping.** The gateway needs an auditable `routes → resource audience` mapping table.

When downstream receives identity via headers like `X-User-Id`/`X-Scope`, the gateway must **strip client-supplied headers**, then transmit verified claims across an **mTLS/authenticated internal hop**; backends must block direct requests bypassing the gateway. This is a **different trust model** from backend direct JWT verification and must be designed explicitly.

## 15. Opaque Tokens and Introspection: `active:true` Does Not Replace Audience

Opaque access tokens do not let the RS read claims locally. Under **RFC 7662**, the RS queries the AS introspection endpoint via authenticated POST:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

An active response might look like:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "client_id": "orders-web",
  "exp": 1800003600
}
~~~

The RS must still verify audience and scope per **contract**; `active:true` alone is insufficient.

### What If the Response Omits `aud`?

RFC 7662 requires only the `active` field; `aud` is **optional metadata**. If `aud` is absent yet the AS enforces **RS-specific introspection** (returning `active:true` only when the token belongs to the calling resource), the RS can rely on that **verifiable AS–RS contract**. Without an equivalent binding, **fail closed**.

Some ASs return `active:false` for an active token when **the querying RS is unauthorized to introspect tokens for another resource**. Thus, `active:false` does not always imply the token is globally revoked.

### `token_type_hint` Is Not an Audience

`token_type_hint=access_token` is only a **lookup hint**. It **does not prove** the credential is an access token meant for the querying API. The RS/AS must enforce token-purpose binding and reject refresh tokens/ID tokens submitted as API bearer tokens.

## 16. JWT Access Tokens: Validation Flow per RFC 9068

For JWT access tokens (RFC 9068), apply these steps per **actual profile and registration**:

| Step | Check | What to Do on Failure |
|---|---|---|
| 1 | Request supplies token via valid transport (Bearer or PoP profile) | Reject |
| 2 | JWT structure and JOSE `typ` match allowed access-token profile | Reject wrong token type |
| 3 | `alg` is in allowlist and matches key type | Reject downgrade/`none` |
| 4 | JWS signature valid under trusted issuer's public key | Reject |
| 5 | `iss` exactly matches configured AS | Reject wrong issuer |
| 6 | `aud` contains **THIS RS's configured audience** | Reject wrong audience |
| 7 | `exp`, `iat`, `nbf` valid per policy | Reject expired/not-yet-valid |
| 8 | `client_id`/`sub` and claims match profile/grant context | Reject wrong purpose/client per policy |
| 9 | `scope`/authorization details permit the action | `403` when only scope is missing |
| 10 | `cnf` and DPoP/mTLS proof valid if sender-constrained | Reject invalid proof |
| 11 | Tenant/object policy and revocation state if required | Reject insufficient permissions |

**Listing "type/header then signature" does not mean trusting header contents before signature verification.** Headers are untrusted until cryptographic verification succeeds; they may be used only to **select candidate algorithms/keys from an allowlist**, never to fetch unknown keys from a token-supplied `jku`.

### Never Hand-Roll a Base64url Parser

~~~text
jwt.split(".")[1]
BASE64URL-DECODE(payload)
JSON.parse(payload)
if claims.aud == orders:
    allow
~~~

This skips **signature, `alg`, issuer, and purpose verification**. It is an anti-pattern. Use a maintained JOSE/JWT library to verify before applying audience/authorization policy.

## 17. Do Not Confuse `typ`, `token_type`, and Token Purpose

Frequently confused values:

| Value | Where It Appears | What It Means |
|---|---|---|
| JOSE header **`typ=at+jwt`** | RFC 9068 JWT access token | Token uses the JWT access-token profile; still verify signature/claims |
| Token response **`token_type=Bearer`** | OAuth token response | How the client presents the token; **does not indicate JWT or target RS** |
| Introspection **`token_type=Bearer`** | Response metadata if provided by AS | Presentation style; does not separate refresh vs. access usage on its own |
| ID token `aud=client_id` | OIDC ID token payload | RP/client intended to verify authentication |
| Access token `aud=resource` | AT payload or RS-specific contract | Resource Server receiving the token |
| Token exchange `requested_token_type` | Token exchange request | Token type requested by client; AS still decides and binds purpose |

**"Bearer" does not mean "accepted by any API."** Bearer tokens still carry issuer, audience, scope, and expiry; if stolen, the thief can attempt replay **at the matching RS**. Audience checks restrict where a token works, without replacing anti-theft/anti-replay controls.

## 18. Java 17: Audience Policy on a Cryptographically Verified Token

The following Java 17 example illustrates **Orders API's authorization policy layer**. Input is a `VerifiedAccessToken` constructed by a **JWT/JWS validator library that already verified signature/issuer/algorithm/profile** or by a trusted introspection adapter. Never construct this object from an unverified JSON payload.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Set;

public final class AudienceGuard {
    private static final String EXPECTED_ISSUER =
            "https://auth.example.test";
    private static final String EXPECTED_AUDIENCE =
            "https://orders-api.example.test";
    private static final String REQUIRED_SCOPE =
            "orders:read";

    public record VerifiedAccessToken(
            String issuer,
            Set<String> audiences,
            Set<String> scopes,
            Instant expiresAt,
            Instant notBefore,
            String purpose
    ) {
        // Only trusted cryptographic/introspection adapter
        // may construct records passed to authorize().
    }

    public enum Decision {
        ALLOW_TOKEN_POLICY,
        REJECT_INVALID_TOKEN,
        REJECT_INSUFFICIENT_SCOPE
    }

    public static Decision authorize(
            VerifiedAccessToken token,
            Clock clock
    ) {
        if (token == null
                || token.issuer() == null
                || !EXPECTED_ISSUER.equals(token.issuer())
                || token.audiences() == null
                || !token.audiences().contains(EXPECTED_AUDIENCE)
                || !"access_token".equals(token.purpose())
                || token.expiresAt() == null) {
            return Decision.REJECT_INVALID_TOKEN;
        }

        Instant now = clock.instant();
        if (!now.isBefore(token.expiresAt())
                || (token.notBefore() != null
                    && now.isBefore(token.notBefore()))) {
            return Decision.REJECT_INVALID_TOKEN;
        }

        if (token.scopes() == null
                || !token.scopes().contains(REQUIRED_SCOPE)) {
            return Decision.REJECT_INSUFFICIENT_SCOPE;
        }

        return Decision.ALLOW_TOKEN_POLICY;
        // Caller MUST still check tenant/object-level ACL
        // and sender proof when token is sender-constrained.
    }

    public static void main(String[] args) {
        Clock demoClock = Clock.fixed(
                Instant.parse("2026-11-23T10:00:00Z"),
                java.time.ZoneOffset.UTC
        );
        Instant expiry = Instant.parse("2026-11-23T10:15:00Z");

        VerifiedAccessToken billing = new VerifiedAccessToken(
                EXPECTED_ISSUER,
                Set.of("https://billing-api.example.test"),
                Set.of("orders:read"),
                expiry, null, "access_token"
        );

        VerifiedAccessToken orders = new VerifiedAccessToken(
                EXPECTED_ISSUER,
                Set.of(EXPECTED_AUDIENCE),
                Set.of("orders:read"),
                expiry, null, "access_token"
        );

        System.out.println(authorize(billing, demoClock));
        System.out.println(authorize(orders, demoClock));
        // REJECT_INVALID_TOKEN
        // ALLOW_TOKEN_POLICY
    }

    private AudienceGuard() {}
}
~~~

### Mandatory Production Assumptions

1. `VerifiedAccessToken` is a **post-verification type**, not a record anyone may instantiate from an untrusted payload. The Java record constructor is public here for illustration; in production, encapsulate constructors/trusted adapters to protect provenance.
2. `purpose="access_token"` is a **trusted classification result** from RFC 9068 `typ` or an introspection contract, never a client-supplied claim.
3. `audiences` is parsed from `aud` as a string **or** array of strings via schema-validating code, never coercing `null`/numbers/objects to strings.
4. `scopes` is split per the token scope contract, never substring-matched.
5. This snippet does not verify `iat`, token signature/algorithm, revocation state, DPoP/mTLS proof, or **tenant/object ACLs**. Those layers remain mandatory per environment.
6. Expected audience comes from Orders API's fixed **trusted config**, never from `Host` or the request body.
7. `ALLOW_TOKEN_POLICY` does not authorize reading an order; the application must still enforce resource authorization in the service layer.

## 19. Java/Jackson: Parsing String or Array `aud` After Verification

Many JWT libraries already expose audiences as a list. If an adapter parses JSON from a **verified JWT payload** or authenticated introspection response, handle both standard forms explicitly:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.LinkedHashSet;
import java.util.Set;

public final class AudienceClaimParser {
    public static Set<String> readVerifiedAudience(JsonNode claims) {
        JsonNode aud = claims.path("aud");
        if (aud.isTextual() && !aud.asText().isBlank()) {
            return Set.of(aud.asText());
        }

        if (aud.isArray() && !aud.isEmpty()) {
            Set<String> audiences = new LinkedHashSet<>();
            for (JsonNode item : aud) {
                if (!item.isTextual() || item.asText().isBlank()) {
                    throw new SecurityException("Invalid aud array");
                }
                audiences.add(item.asText());
            }
            return Set.copyOf(audiences);
        }

        throw new SecurityException("Missing or invalid aud");
    }

    private AudienceClaimParser() {}
}
~~~

**Important note:** this function **does not verify JWT signatures**. Call it only when `claims` comes from a library that **already verified signature, issuer, and token type**, or from an authenticated introspection endpoint per RS contract.

Never write:

~~~java
// WRONG: coercing "aud" into an arbitrary string and calling contains.
String audText = claims.get("aud").toString();
boolean permitted = audText.contains("orders-api");
~~~

With `["billing-api", "orders-api"]`, a policy may permit Orders if multi-audience is AS-approved, yet the backend must still enforce all other policy checks. With `["orders-api", 123]`, the adapter must reject the malformed `aud` instead of converting `123` to a string.

## 20. Spring Security 6: Adding an Audience Validator to JWT Resource Server

A Spring Security app can build a JWT decoder from a trusted issuer, yet **must ensure an audience validator is configured** for the resource. The example below uses Spring Security 6.x APIs (subject to exact version/dependencies):

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

public class OrdersJwtValidationConfig {
    private static final String ISSUER =
            "https://auth.example.test";
    private static final String AUDIENCE =
            "https://orders-api.example.test";

    @Bean
    JwtDecoder ordersJwtDecoder() {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(ISSUER).build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Invalid token audience",
                            null
                    )
            );
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audienceValidator
        ));
        return decoder;
    }
}
~~~

**Do not treat this snippet as the entire security configuration.**

- Depending on your Spring Security version, default decoder/type handling may vary; **test ID tokens, wrong `typ`, wrong `alg`, and multi-issuer cases**, and **accept only the registered JWT access token profile**. If the AS uses RFC 9068, validate `typ=at+jwt` (or standard form) and allowed `alg` values per policy.
- `withIssuerLocation` performs discovery/metadata lookup as supported by the library; the **configured issuer must be trusted**, never read straight from requests.
- Custom validators must be **composed** with default issuer/timestamp/signature checks rather than replacing them with audience checks alone.
- If using `hasAuthority("SCOPE_orders:read")`, also enforce it at routes/methods alongside object-level authorization.
- With **multiple issuers**, implement a trusted issuer resolver/mapping and **per-issuer/tenant** key and audience policies—never accept arbitrary issuers.
- When using **opaque tokens** instead of JWTs, verify `active`/audience per the introspection contract rather than applying a JWT decoder.

### Why Might Default JWT Validation Be Insufficient?

Some framework configurations validate signature, issuer, and expiry yet **cannot know your application's business audience** unless explicitly configured. Engineers must verify **in practice** that a Billing API token is rejected by Orders API, rather than seeing a 200 with an Orders token and declaring testing complete.

## 21. Sender-Constrained Tokens Also Need Audience

**DPoP** (RFC 9449) and **mTLS-bound access tokens** (RFC 8705) restrict an attacker's ability to **copy a token and use it from another sender**. However, they **do not replace target-resource binding**.

~~~text
Access token:
    aud = billing-api
    cnf = thumbprint of client's key

Request to Orders API:
    token + valid DPoP proof for Orders endpoint

Wrong audience => REJECT.
A valid proof does not turn a Billing token into an Orders token.
~~~

The RS must verify:

- Matching **issuer, token purpose, and audience**.
- DPoP proof `htm`/`htu`, `iat`, `jti`, `ath`, and `cnf.jkt` per profile, blocking proof replay.
- Or mTLS certificate binding matching `cnf.x5t#S256`.
- Valid scope/object/tenant policy.

Sender constraints stop **solo token-copy replay**, whereas audience stops **cross-RS token substitution**. Both protections address **orthogonal axes** and are often needed together.

## 22. Does JWE Encryption Eliminate Audience Confusion?

No. **JWE** protects payload confidentiality against parties lacking the decryption key; it **does not decide which API a token is meant for** once decrypted.

Suppose a JWE token is encrypted for a shared service key and wraps a JWT access token:

~~~text
outer JWE: decrypt using configured recipient key
inner JWS: verify signature from trusted AS
payload aud: https://billing-api.example.test

Orders API:
    decrypt succeeded
    signature succeeded
    aud does not match Orders
    => REJECT
~~~

Similarly, **TLS/HTTPS** protects tokens in transit; **JWS signatures** prove origin and integrity; **JWE** provides confidentiality. All of them still require **audience/purpose/authorization validation**.

A dangerous design fallacy is: "Only Orders API holds the JWE private key, so the token must belong to Orders." If keys are ever shared across RSs or a token is encrypted to the wrong target, that assumption fails. `aud` must still be enforced per token profile.

## 23. Case Study: Orders, Billing, and API Gateway in Multi-Tenant SaaS

Assumed system:

- Issuer: `https://auth.example.test/realms/retail`.
- Client: `retail-dashboard`.
- Orders RS: `https://api.example.test/orders`.
- Billing RS: `https://api.example.test/billing`.
- Gateway: `https://api.example.test`.
- Tenant: `shop-42`.

**Audience is a registered logical resource identifier**, not something formed by arbitrarily slicing `/orders/123` to `/orders` via string manipulation. The AS and gateway/RS must share a consistent mapping.

### Proper Per-Resource Configuration

~~~json
{
  "trusted_issuer": "https://auth.example.test/realms/retail",
  "resource_audiences": {
    "orders": "https://api.example.test/orders",
    "billing": "https://api.example.test/billing"
  },
  "token_profile": "RFC9068",
  "allowed_access_token_algs": ["RS256"],
  "tenant_claim_required": true
}
~~~

This JSON is an **illustrative application config**, not standard AS metadata, and holds no secret keys.

### Failure Path

~~~text
10:00   retail-dashboard receives AT_BILLING
        iss=https://auth.example.test/realms/retail
        aud=https://api.example.test/billing
        scope=billing:read
        tenant=shop-42

10:01   Client/attacker sends GET /orders/123 with AT_BILLING
10:01   Gateway checks only signature + iss + exp
10:01   Gateway forwards to Orders service
10:01   Orders service trusts gateway and skips aud check
10:01   If object ACL/scope is also broad, order data leaks
~~~

### Fix Path

1. Gateway maps `/orders/*` to **Orders expected audience**, never inferring from the `Host` header.
2. Gateway **rejects Billing-audience tokens** right at the edge.
3. Orders service re-validates the verified token/identity contract or accepts only internal tokens with `aud=Orders`.
4. Orders service verifies `orders:read` scope and tenant/order authorization.
5. When Retail dashboard needs Billing, the client requests a separate Billing-audience access token.
6. Client-side token caches key on **issuer + account + resource + scope/client policy**, with no `globalAccessToken` variable shared across APIs.
7. Negative tests send a valid Billing token to Orders and assert **401 `invalid_token`**.

### What About Sharing the Same Hostname?

`https://api.example.test/orders` and `https://api.example.test/billing` may share a hostname yet remain **two distinct logical audiences**. If a gateway intentionally uses one shared audience across all APIs, it must **deliberately** act as the RS/security boundary and enforce per-route/backend authorization—never silently dropping boundaries between business domains.

## 24. Detecting and Responding to Audience Confusion in Operations

Real-world symptoms include **a valid access token for API A being accepted by API B**, or a sudden wave of `invalid_token` audience errors after AS/client registration changes.

### If You Discover an API Accepts the Wrong Audience

1. **Block wrong-audience requests immediately** at the gateway/RS via policy rather than waiting for recurrence.
2. Identify affected **RSs, issuers, audiences, clients, tenants, and config versions**; never store raw tokens.
3. Audit **service-layer authorization checks**: was any object exposed due to weak scopes/ACLs too?
4. Add **RS-specific audience validation** and cross-resource negative tests.
5. Inspect **AS token issuance**: did it issue overly broad multi-audience tokens or mis-map `resource`?
6. If exploited, consider **revoking affected access/refresh tokens/grants** per risk, accounting for offline JWT/RS cache latency.
7. Check gateways, service meshes, BFFs, token exchanges, issuer/JWKS caches, and impacted clients.
8. Roll out fixes with logging, monitoring, and regression tests so legitimately multi-audience resources aren't broken.

**Never log raw Bearer tokens during investigation.** Use protected `jti`/issuer/client/resource/correlation IDs, or an internal token HMAC fingerprint when strictly needed, under tight TTL/retention and access controls.

### Safe Audit Event

~~~json
{
  "event_type": "security.access_token.rejected",
  "occurred_at": "2026-11-23T10:10:00Z",
  "resource_server": "orders-api",
  "trusted_issuer": "https://auth.example.test/realms/retail",
  "expected_audience": "https://api.example.test/orders",
  "reason": "AUDIENCE_MISMATCH",
  "token_ref": "hmac-token-pseudonym",
  "client_id": "retail-dashboard",
  "raw_token_logged": false
}
~~~

`raw_token_logged=false` expresses telemetry intent, not automatic proof that reverse proxies, APM, or crash reporters redacted properly. Test with **canary fake tokens** in staging; keep production bearer tokens out of HAR files, CI, and screenshots.

### Metrics to Monitor

- Count of `AUDIENCE_MISMATCH` by RS, issuer, client, and release version.
- Rate of wrong `typ` / ID-as-access-token / refresh-token substitution.
- AS multi-audience token issuance and unusual token exchange requests.
- Gateway/backend disagreements over token validity.
- Wrong issuer, invalid signature, expiry, scope denies, and object ACL denies.
- Suspicious replay of the same token reference across unrelated RSs.

## 25. Audience Confusion Test Matrix

| Test | Input / Action | Expected Outcome |
|---|---|---|
| **T1 — Correct audience string** | JWT AT `aud=orders-api` | Passes audience check; still requires scope/object checks |
| **T2 — Billing audience** | Orders RS receives AT `aud=billing-api` | **401 `invalid_token`** |
| **T3 — ID token substitution** | RP ID token `aud=orders-web` sent to Orders API | **Reject** |
| **T4 — Refresh token substitution** | RT sent as Bearer to RS | **Reject wrong purpose** |
| **T5 — Auth code / device code** | Authorization/device code sent to API | **Reject** |
| **T6 — Missing `aud`** | RFC 9068 JWT without `aud` | Reject |
| **T7 — `aud` null/object** | `aud=null` or `aud={}` | Reject |
| **T8 — `aud` number** | `aud=123` | Reject |
| **T9 — Valid `aud` array** | `aud=[billing,orders]` when policy allows multi-aud | Orders passes audience check only; other checks still apply |
| **T10 — `aud` array non-matching** | `aud=[billing,shipping]` | Reject |
| **T11 — `aud` mixed types** | `aud=[orders,123]` | Reject malformed |
| **T12 — Empty audience** | `aud=""` or `aud=[]` | Reject |
| **T13 — Substring bypass** | `aud=orders-api.attacker.test` | Does not match via contains/prefix |
| **T14 — Trailing slash** | Expected `https://api/orders`, token `https://api/orders/` | Reject under exact identifier match |
| **T15 — Uppercase drift** | `ORDERS` instead of `orders` | Reject if string differs |
| **T16 — Wrong issuer** | Right `aud`, different tenant `iss` | Reject |
| **T17 — JWKS `kid` collision** | Two issuers share `kid` | No cross-issuer key cache reuse |
| **T18 — JWT `jku` injection** | Header `jku` points to attacker | Never fetch; reject unless verified by trusted key |
| **T19 — Invalid signature** | Claims carry right `aud` but forged signature | Reject |
| **T20 — `alg=none`** | Unsigned/`alg=none` JWT when policy requires JWS | Reject |
| **T21 — Wrong `typ`** | JWT ID token `typ=JWT` sent to RFC 9068 RS | Reject |
| **T22 — Expired token** | `now >= exp` | Reject |
| **T23 — Future `nbf`** | `nbf > now` | Reject |
| **T24 — `client_id` confusion** | `client_id=orders-web`, `aud=billing` | Reject |
| **T25 — `azp` confusion** | ID token `azp=orders-web`, `aud=orders-web` | Must not work as Orders AT |
| **T26 — Scope confusion** | `aud=orders` without `orders:read` | `403 insufficient_scope` |
| **T27 — Scope substring** | `orders:read:any` without `orders:read` | Must not count as equivalent permission |
| **T28 — Object ACL** | Right audience/scope, order belongs to other tenant | Reject |
| **T29 — AS resource indicator** | Request allowed `resource=orders` | AS issues matching audience per contract |
| **T30 — Forbidden resource** | Client requests disallowed `resource=admin-api` | AS rejects/narrows per policy |
| **T31 — Token exchange** | Orders exchanges token for Shipping | Shipping gets Shipping-audience token, not old Orders token |
| **T32 — OBO token actor** | Valid actor yet wrong `aud` | RS rejects |
| **T33 — Gateway cross-route** | Billing token sent to `/orders/*` path | Gateway/RS rejects |
| **T34 — Forwarded header attack** | Attacker sets `X-Forwarded-Host` | Does not alter expected audience |
| **T35 — Gateway bypass** | Direct backend call with forged `X-User` | Rejected outside trust boundary |
| **T36 — Opaque introspection** | `active:true` with `aud=billing` | Orders rejects |
| **T37 — Opaque without `aud`** | `active:true`, no `aud` and no AS–RS contract | Fail closed |
| **T38 — RS-specific introspection** | Billing-only token introspected by Orders | AS can return `active:false` per policy |
| **T39 — Introspection outage** | AS timeout or 401 RS credentials | Never auto-allow due to stale cache/unverified active |
| **T40 — Sender-bound** | Valid DPoP proof yet wrong `aud` | Reject |
| **T41 — Missing proof** | Right `aud` yet invalid DPoP/mTLS proof | Reject |
| **T42 — JWE** | Decrypts cleanly yet payload `aud` mismatches | Reject |
| **T43 — Multi-tenant** | Retail token sent to Admin API | Reject issuer/tenant/audience |
| **T44 — Per-resource token cache** | Client holds both Orders and Billing ATs | Sends matching token to each API |
| **T45 — Negative regression** | Each service's token tested against every other RS | All cross-resource mismatches rejected |
| **T46 — Audit privacy** | Canary token traverses gateway/RS/APM in staging | Zero raw tokens logged |
| **T47 — Revocation** | Token revoked after audience bypass incident | RS enforces per policy/SLA or documented `exp` window |
| **T48 — Legacy services** | Older microservice checks only signature/exp | Test exposes missing audience validator |
| **T49 — Unknown key** | Repeated headers with unknown `kid` | Never fetches attacker URLs; JWKS refreshes rate-limited |
| **T50 — Service identity** | `client_credentials` token `aud=orders`, `sub` is service | RS evaluates service principal and dedicated permissions, not `sub=user` |

**Deliberate testing:** issue a cryptographically genuine token for **API B in staging**, then send that token to **API A**. Testing solely with an invalid-signature token cannot detect a missing audience check because the token fails earlier at signature validation.

## 26. Misconceptions to Eliminate

**"If a JWT is validly signed, every API in the same system can accept it."** False. Signatures verify origin and integrity; audience specifies the recipient.

**"`aud` is the client/frontend URL."** Not by default. In OIDC ID tokens, `aud` is usually the **client ID**; in access tokens, audience is usually the **Resource Server**.

**"`client_id=orders-web` means the token works at Orders API."** False. One OAuth client can hold tokens for Billing or many other resources.

**"Sufficient scope eliminates the need for `aud`."** False. Scope defines permissions, while `aud` defines the recipient; both must match.

**"Having `azp` replaces `aud`."** False. `azp` provides authorized party context and does not identify an access token's RS.

**"Multi-audience arrays are always dangerous / always invalid."** False. RFCs allow multiple audiences, provided AS and RS agree on policy; avoid overly broad multi-resource issuance.

**"Audience URL comparisons can normalize slashes, casing, and hosts."** Avoid doing so. Identifiers must match by registered **exact string contract**; never merge distinct resources implicitly.

**"Because the gateway verified the token, the backend can ignore audience."** True only when the gateway is a **strictly engineered trust boundary** enforcing per-route audience checks and passing context over an authenticated internal channel—not an automatic consequence of placing a gateway in front.

**"If DPoP/mTLS proof is valid, a wrong-audience token is valid too."** False. Sender proofs and audiences protect two separate dimensions.

**"If a JWE decrypts, any API holding the decryption key can accept it."** False. Decryption does not replace signature, issuer, audience, scope, or policy checks.

**"`active:true` from introspection means the API should return 200."** False. The RS must still verify token purpose, audience, scope, and object ACLs, or rely on an equivalent guaranteed AS–RS contract.

**"Starts with `https` means the audience is right."** False. `https://orders-api.example.test.attacker.tld` is a completely different audience and may belong to an attacker.

## 27. Implementation Checklist and References

### Checklist for Authorization Servers

1. Issue access tokens with **explicit audience/resource** per client registration, grant, and consent/policy.
2. Support RFC 8707 `resource`/audience mapping where available, never trusting arbitrary client-chosen resources.
3. Restrict **multi-audience access tokens** based on use case and blast radius.
4. Separate **ID tokens vs. access tokens vs. refresh tokens** by profile and endpoint.
5. Under RFC 9068, sign JWT ATs with matching `typ`, profile claims, and secure algorithms.
6. Token exchange/delegation must verify actor/client/subject/resource and appropriate scopes rather than auto-granting any target audience.

### Checklist for Resource Servers / Gateways

7. Pin **trusted issuers, expected audience, and algorithm/token-type policy** from configuration.
8. Verify JWT signatures via issuer-pinned trusted JWKS, or authenticated opaque introspection.
9. Require **exact audience matching**, accepting valid string/array formats per contract without substring/prefix/host normalization.
10. Reject **ID tokens, refresh tokens, and codes** presented as API access tokens.
11. Verify `exp`/`nbf`/`iat`, `iss`, `scope`, and `sub`/`client_id` per profile.
12. Validate sender proofs for DPoP/mTLS-bound tokens.
13. Enforce **object/tenant/role** authorization after token validation; audience does not replace permissions.
14. For opaque tokens lacking `aud`, require a verified **AS–RS binding contract**; never allow blindly.
15. Derive `gateway route → audience` mappings from trusted config; downstream trusts headers only over an **authenticated internal channel** with no bypasses.
16. Service-to-service calls must use tokens issued for the target RS or token exchange, never forwarding wrong-audience tokens.
17. **Partition** key/metadata/JWKS caches by issuer/tenant/resource; protect against unknown `kid` floods.
18. Return **401 `invalid_token`** for wrong audience/type/issuer, and **403 `insufficient_scope`** when a valid token lacks scope.
19. Never log Bearer/ID/refresh tokens; audit via protected pseudonyms/correlation references.
20. Run negative tests sending **valid API B tokens to API A** in CI/staging before and after every AS/gateway/library change.
21. Review token revocation propagation and key-rotation policies if substitution exploitation is detected.

### Reference Standards

- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): semantics and data types of `aud`, `iss`, `sub`, `exp`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `typ=at+jwt`, expected audience, mandatory access-token claims, and RS validation.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token security, audience restriction, and misuse prevention.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting access tokens for target resources.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): audience/resource, actor/delegation, and exchange.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): cross-JWT confusion, algorithm verification, and token-type separation.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, clients, RSs, and access/refresh token semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/`aud` and protecting introspection endpoints.
- [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — mTLS-bound tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained proofs and token binding.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token audience/authorized party and distinguishing OIDC from OAuth API authorization.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): decoders, issuer/audience validators, and authorization.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): token audience and practical OAuth defenses.

**Conclusion:** **Audience confusion** is the quintessential case of a **cryptographically valid credential in the wrong context**. A Resource Server must ask not just "Did the AS sign this token?" but **"Did the AS issue this token specifically for ME, with the right purpose and permissions?"** Enforcing **exact `aud`, token-type separation, issuer trust, scope/object authorization, sender proof where needed, and token exchange for service-to-service calls** closes most token-substitution paths across APIs, tenants, and applications.
