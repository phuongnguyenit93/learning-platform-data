# Never Trust a Token Simply Because It Looks Valid

## Learning Objectives

In the **Trust Model** chapter of the token security module, a foundational principle is: **a token that looks valid is not necessarily trustworthy, and a trustworthy token does not necessarily grant sufficient permission for the current request**.

After this lesson, you will be able to:

1. Distinguish between a token being **syntactically valid**, **properly issued and verified**, **permitted at this API**, and **authorized for specific data**.
2. Explain why being able to read JWT claims or receiving an opaque token string does not prove access rights.
3. Build a verification pipeline covering issuer, signature/keys, algorithm, audience, validity window, token purpose, scopes, and resource permissions.
4. Recognize mistakes such as trusting client-sent `sub`, confusing ID tokens with access tokens, accepting tokens from other issuers, or relying on a valid signature while ignoring tenant and revocation status.
5. Apply the **fail closed** principle when trust sources cannot be verified or information is insufficient to decide access.

## 1. How Can "Looking Valid" Be Deceptive?

A JSON Web Token (JWT) signed in JWS compact serialization typically has three dot-separated parts:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

An application can **split the three parts**, **decode the payload**, and read `sub`, `scope`, and `exp`. Those operations are merely **parsing**. They tell you nothing about:

- Whether claims were altered after issuance.
- Whether the token was signed by a key belonging to an **issuer the API actually trusts**.
- **Which API** and **which operation type** the token was issued for.
- Whether the token is still valid, has been revoked, or belongs to a blocked session.
- Whether the bearer has permission to perform a **specific action on a specific object**.

For example, an attacker crafts a JWT string with payload:

```json
{
  "sub": "administrator",
  "scope": "orders:read orders:write",
  "aud": "orders-api",
  "exp": 1950000000
}
```

This payload looks plausible. The attacker can Base64URL-encode it and produce a three-part string. If the API only `decode`s it and trusts `sub`/`scope`, the attacker can grant themselves privileges. Only **proper verification using server-configured trust material** makes claims worth considering as input.

Conversely, a validly signed JWT is still **not automatically accepted**: it might be issued by another organization, intended for another service, expired, or lack permission on the resource. With an **opaque token**, looking random, matching expected length, or having a realistic prefix does not prove it is active; the API needs a trusted verification mechanism.

> Rule of thumb: **Readable ≠ verifiable ≠ permitted here ≠ authorized for this action.**

## 2. Verification Layers from Untrusted Data to Access Decision

Treat incoming tokens as **untrusted data** until the system passes through every verification layer.

| Layer | Question to Answer | Outcome on Failure |
|---|---|---|
| **1. Syntax and input bounds** | Does the token follow the expected transport, format, size, and supported encoding? | Reject malformed tokens; never interpret claims as authorization basis. |
| **2. Origin and integrity** | Who issued it? Do verification keys/algorithms belong to a trusted configured issuer? | Reject, even if the payload is readable or the signature matches an unknown key. |
| **3. Purpose and recipient** | Is this an access token for **this specific API**, matching the right flow and token type? | Reject ID tokens, refresh tokens, or access tokens for other services. |
| **4. Validity and status** | Is the token within its allowed time window? Has it been revoked, invalidated, or does it violate session policy? | Reject or check status per the designed mechanism. |
| **5. Granted permissions** | Do scopes, roles, or permissions satisfy the requested operation? | Reject over-privileged actions. |
| **6. Permissions on the actual resource** | Do subject, tenant, ownership, and business policy allow accessing this record? | Reject even if the token passed the previous five layers. |
| **7. Sender-constraining proof, if applicable** | Does the token require proof of key/certificate possession? Does the request provide valid proof? | Reject when proof is missing or invalid. |

These layers must be **combined**, not substituted for one another. Exact ordering depends on framework and token model, but unverified claims must never be used to grant access.

```mermaid
flowchart TD
    A["Receive token from request"] --> B{"Valid syntax and input bounds?"}
    B -- No --> X["Reject 401"]
    B -- Yes --> C{"Verified against trusted issuer/keys?"}
    C -- No --> X
    C -- Yes --> D{"Right token type, audience, timestamps, status?"}
    D -- No --> X
    D -- Yes --> E{"Has scope/permissions for operation?"}
    E -- No --> Y["Reject 403"]
    E -- Yes --> F{"Authorized on resource and tenant?"}
    F -- No --> Y
    F -- Yes --> G["Allow operation"]
```

*Simplified diagram: when using sender-constrained tokens, proof verification is a mandatory step in the verification branch. Returning 403 or 404 for forbidden resources can follow information-disclosure policies; never let the wrong HTTP status code leak data.*

## 3. JWTs: A Valid Signature Is Necessary, Not the Final Decision

### 3.1. "Verify" Is Different from "Decode"

Here is **dangerous pseudocode**:

```text
claims = base64url_decode(jwt.payload)
if claims.role == "admin":
    allow()
```

An attacker can alter the payload freely. The code above has no idea whether the content was issued by a trusted issuer. Proper handling must use a **vetted JOSE/JWT library** and **server-side configured** trust rules.

For JWS-style JWTs, basic cryptographic verification includes:

1. Identifying the **allowed issuer** for the endpoint/API from trusted configuration.
2. Accepting only **configured signing algorithms** for that issuer and token type; never let the header's `alg` value dictate policy.
3. Selecting the verification key from the issuer's **trusted key set**; verify the signature and ensure the algorithm matches the key type.
4. Continuing to check `iss`, `aud`, `exp`, `nbf`, and usage conditions before allowing access.

Illustrative JWT header:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "signing-key-2026"
}
```

`alg` states the **declared** JWT algorithm; `kid` is a key-lookup hint within the key set. Both come from **an untrusted token** until verification finishes. Some systems use `typ: "at+jwt"` to identify access-token JWTs per profile, though not every JWT access token is required to use that value. The API must know the token format it accepts via its contract with the issuer, rather than guessing from a single header field.

Mistakes to avoid:

- Accepting `alg: none` or arbitrarily switching between symmetric and asymmetric algorithms because the token asks for it.
- Fetching keys from a token-specified `jku`/`x5u` URL without restricting trusted sources, letting an attacker point the API to attacker-controlled keys.
- Treating an arbitrary `kid` as a file path or arbitrary database query. `kid` must only be matched inside a trusted key set with safe input handling.
- Trusting any token verifiable by **some arbitrary public key** downloaded from the internet.
- Sharing one symmetric secret broadly across many services or issuers, blurring signing and verification boundaries.

### 3.2. Trusting the Issuer and Managing JWKS

In OAuth 2.0/OIDC, an Authorization Server can publish a **JWKS (JSON Web Key Set)** at a designated endpoint. APIs typically obtain issuer/JWKS configuration from service configuration or discovery metadata at an **allowed issuer**, transmitted over HTTPS and properly authenticated.

Having `iss: "https://trusted.example"` inside a JWT **does not prove** that issuer issued the JWT. Only after matching against trusted configuration, verifying the signature, and comparing the expected issuer does the API have grounds to trust the token.

During **key rotation**, the Authorization Server introduces new keys and maintains a safe flow for APIs to fetch/update JWKS. If a token carries an unknown `kid`, the API may refresh its JWKS cache from the **configured endpoint** under rate limits to prevent abuse; if verification still fails, reject. Never expand the issuer set dynamically or fetch keys from caller-supplied URLs.

**Note on encryption:** JWE-formatted JWTs protect content confidentiality, yet successful decryption **does not replace** verifying issuer, audience, token type, timestamps, and permissions. Depending on the profile, issuing source and integrity must also be verified per design.

## 4. Validating Claims in the Right Trust Context

Illustrative JWT access token example:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "client_id": "shop-web",
  "scope": "orders:read",
  "tenant_id": "tenant-a",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900,
  "jti": "token-unique-id-42"
}
```

Numeric values are illustrative **Unix timestamps**, not a real token. Depending on issuer and profile, JWTs may use different claims or structures. Never assume every OAuth token contains all of the fields above.

| Field or Condition | Proper Check | Common Misconception |
|---|---|---|
| `iss` (issuer) | Compare against the **trusted configured issuer** for the corresponding API/tenant/flow. | "If `iss` looks like a trusted domain, it's probably fine." |
| `aud` (audience) | Current API must be in the allowed audience set; handle both string and array values if profile supports them. | "Signed by the same Authorization Server means every API can use the token." |
| `exp` | Current time must be before expiration, accounting for small policy-defined clock skew. | "Valid signature means the token lasts forever." |
| `nbf` / `iat` | `nbf`: not used before allowed time; `iat`: issuance time, usable for token-age checks per policy. | "Just having `iat` means the token is currently valid." |
| Token type / `typ` | Verify token/profile contract; resource endpoints accept only supported access token types. | "An ID token is a JWT, so it can be used as an access token." |
| `scope` / permissions | Verify required permission for the action and never infer extra rights beyond what was granted. | "Having `read` scope means permission to view every record." |
| `sub` | Identify subject after verification; evaluate against application policy. | "`sub` is the person holding the token; it cannot be replayed." |
| `client_id` / `azp` if applicable | Distinguish authorized app from user and check per active profile. | "`client_id` is the end user's identity." |
| `tenant_id` or custom claim | Enforce app tenant-isolation rules and verify relationship to the resource; claim name depends on contract. | "Same record ID means the same user can view it, regardless of tenant." |
| `jti` | Identifier that can support revocation/replay controls **if** stateful tracking exists. | "Having `jti` automatically makes a token single-use." |

**Exact matching per contract:** respect data types, expected values, and issuer/audience representations. Never use loose string checks like `aud.contains("orders")` that mistakenly accept `other-orders-api`. Relevant configurations must come from trusted sources, never arbitrarily from token claims.

**Clock skew:** clocks across systems may drift by a few seconds. A small tolerance—such as 30–60 seconds if policy permits—can help with `exp`/`nbf`. Larger tolerances widen acceptance windows; synchronize server clocks and bound skew tightly.

## 5. Valid Signature, Wrong Recipient or Wrong Purpose

Consider an organization sharing an Authorization Server between `orders-api` and `billing-api`:

```mermaid
sequenceDiagram
    participant Client as Client
    participant Auth as Authorization Server
    participant Orders as Orders API
    participant Billing as Billing API
    Client->>Auth: Requests access token for orders-api
    Auth-->>Client: Token aud=orders-api, scope=orders:read
    Client->>Orders: Sends access token
    Orders-->>Client: Accepts if verified and authorized
    Client->>Billing: Sends same access token
    Billing-->>Client: 401 (audience mismatch)
```

Even when `billing-api` recognizes the issuer and verifies the signature, **it must still reject tokens issued for `orders-api`**. Without `aud` checks, a token from a less-sensitive service can be used against a higher-privilege service, causing **token substitution / token confusion**.

In particular, keep three token types distinct within the same system:

- **Access token:** used by the Resource Server to decide whether API calls are allowed after proper verification.
- **ID token (OIDC):** reports user authentication results **to the client**; audience is usually the client ID. Business APIs should not accept ID tokens instead of access tokens.
- **Refresh token:** used at the Authorization Server's token endpoint to obtain new tokens. Business APIs must not accept refresh tokens to read/write data.

JWT vs. opaque is **format**; access, ID, refresh is **purpose**; bearer vs. sender-constrained describes **how usage rights are proven**. These axes are independent. You cannot determine intended purpose merely because a token string has three dot-separated segments or decodes into JSON.

In OAuth/OIDC, tokens may also be bound to a client, a resource set, and additional profile conditions. When supporting multiple issuers, every issuer must be declared, trust-bounded, and verified under its matching policy; never let an unverified `iss` make the API trust a new issuer.

## 6. Opaque Tokens: Do Not Guess Permissions from a Secret String

An **opaque token** is a string that the Resource Server cannot meaningfully interpret on its own. It may be a lookup key or proprietary Authorization Server representation. APIs must never guess `userId`, `role`, or lifetime from string length or prefixes.

A common approach is OAuth 2.0 **token introspection** (RFC 7662), or status lookup in trusted internal infrastructure:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Resource Server
    participant AS as Authorization Server
    C->>API: Bearer opaque-access-token
    API->>AS: Introspection over secure channel, authenticating API
    AS-->>API: active, iss/client_id/sub/scope/aud/exp (if provided)
    API->>API: Checks active, audience, scope, and resource permissions
    API-->>C: Allow or deny
```

Illustrative response, **not data from a real system**:

```json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "orders-api",
  "exp": 1893456900
}
```

`active: true` means something **only when the result comes from a trusted verification system and corresponds to the token under inspection**. The API must still check audience, scopes, and resource permissions. Introspection responses may omit certain attributes in some systems; if attributes mandatory under API policy are missing, the response is insufficient to grant access.

When using introspection:

- Connect to a **trusted endpoint** over HTTPS and authenticate the Resource Server as required by the Authorization Server.
- Control who may query token status; avoid turning introspection into a claim-leakage oracle.
- Consider **caching results** to lower latency, while explicitly weighing performance against **revocation latency**.
- If querying fails or the result is ambiguous, **never default to treating the token as active**. Return an appropriate transient error per operational policy, avoiding granting access from untrusted data.

Locally self-verified JWTs face a similar issue with **revocation**: if you only check signature and `exp`, stolen tokens can keep working until expiration. Systems needing early revocation must add session-status checks, denylists, introspection, or an appropriate model. **A valid signature does not instantaneously reflect session state.**

## 7. Authentication Does Not Replace Authorization

An access token with a valid signature, right issuer, audience, timestamps, and `orders:read` scope only shows that **the request has a preliminary authorization basis**. Access to a specific order still depends on business rules.

Suppose a resource holds:

```json
{
  "orderId": "42",
  "ownerId": "user-999",
  "tenantId": "tenant-b",
  "total": 5000000
}
```

The request carries a verified token with `sub=user-123` and `tenant_id=tenant-a`. The API cannot return order 42 merely because the token has `orders:read`. It must verify whether `user-123` is permitted to read order 42 under ownership, administrative delegation, or tenant role policies; here both owner and tenant differ.

Missing such checks is a leading cause of **Broken Object Level Authorization (BOLA/IDOR)**. Authorization checks must bind to the object actually loaded or modified by the application, not simply trust an ID passed in the URL.

```text
GET /api/orders/42
Authorization: Bearer <ACCESS_TOKEN_PLACEHOLDER>

# Insufficient: access token has orders:read
# Also needed: does the user/tenant in the token have permission to read order 42?
```

Keep these identities clear:

- **Issuer (`iss`)**: who issued the token.
- **Client (`client_id` or equivalent claim)**: application or service granted the token.
- **Subject (`sub`)**: principal described by the token, usually a user or service principal depending on flow.
- **Current bearer**: party sending the request; with pure bearer tokens, mere possession does not prove the original user.
- **Resource owner/tenant**: person or organization owning the resource that application policy must check.

Never collapse these distinct roles into a single "user."

## 8. Authentication and Authorization Pipeline at the API

The pseudocode below expresses **logical conditions** to satisfy, not a replacement for vetted JWT/OAuth libraries:

```text
handle(GET /orders/{orderId}, request):
    token = parse_authorization_bearer_header(request)
    if token missing or malformed:
        return 401

    # From trusted config; never accept issuer/URL suggested by token.
    policy = trusted_token_policy_for("orders-api")
    identity = verify_access_token(token, policy)
        # JWT: signature + trusted alg/key/issuer + claims
        # opaque: trusted introspection/lookup + status

    if identity invalid or inactive:
        return 401
    if identity.audience does not include "orders-api":
        return 401
    if identity.token_purpose != "access":
        return 401
    if not identity.within_validity_window:
        return 401
    if policy.sender_proof_required and not verify_sender_proof(request, token):
        return 401

    if "orders:read" not in identity.scopes:
        return 403

    order = orders.findById(orderId)
    if order not found:
        return 404
    if not can_read_order(identity.subject, identity.tenant, order):
        return 403   # May use 404 per existence-hiding policy

    return 200 with authorized order fields
```

`verify_access_token` must **reject** insufficiently grounded conditions, such as missing required audience, mismatched issuer, indeterminate introspection status, untrusted signing key, or failed proof. Applications must also consider permissions changing after token issuance: final decisions may need to read current data/roles from a policy source rather than relying solely on a stale role inside a token.

In HTTP, **401 Unauthorized** typically applies when credentials are missing or invalid (optionally with `WWW-Authenticate` per protocol); **403 Forbidden** applies when credentials are valid but permissions are insufficient. Never include raw tokens or sensitive claims in error responses.

## 9. Cases That "Look Valid" Yet Must Be Rejected

| Case | Why It Cannot Be Trusted | Required Control |
|---|---|---|
| Three-part JWT with payload `role=admin` | String can be crafted or modified freely. | Verify signature with allowed algorithms and keys. |
| JWT with valid signature from an unknown issuer | An arbitrary key creates no trust relationship with the API. | Allowlist issuers and bind keys per issuer. |
| Token from right issuer but `aud=billing-api` | Token was not issued for `orders-api`. | Exact-match expected audience. |
| Expired JWT access token whose signature still passes | Signature does not mean token is still valid. | Check `exp`, `nbf`, TTL, and relevant status. |
| OIDC ID token containing user's name and email | ID token is for client identity authentication, not API authorization. | Validate token type/purpose. |
| Opaque token with `active: true` inside caller-sent JSON | Callers can forge any JSON body. | Trust responses only from trusted introspection/issuer. |
| `orders:read` token accessing another tenant's order | Scope does not grant permission on a specific object. | Object-level authorization and tenant isolation. |
| Valid revoked token when API checks JWTs only locally | Token may remain accepted until `exp` without a status check. | Design appropriate revocation checks. |
| Bearer token copied and replayed from another machine | Bearer tokens do not prove the sender is the original owner. | Protect tokens, keep TTL/scope narrow; DPoP/mTLS when sender binding is needed. |

### When a Token Is Stolen or Replayed

In the **bearer** model, anyone with a valid token can try using it. An API verifying signature/claims will see a *valid* token without knowing whether the HTTP sender is the original recipient. Therefore, protecting tokens in storage and transit (TLS, avoiding URLs/logs, mitigating XSS, protecting refresh tokens), narrowing audience/scope/TTL, and revocation capabilities are all essential.

If a system uses **sender-constrained access tokens**, such as DPoP or certificate-bound tokens via mTLS, the API must verify **proof of key/certificate possession matching the token and request**. Copying the token alone is then normally insufficient to use it. Still, if an attacker controls both the token and the ability to use the key, risk persists; it is not a replacement for all other controls.

## 10. Trust Model Implementation Checklist

Before putting a Resource Server into production, review:

1. **Clear trust sources:** issuer, audience, token kind, JWKS/introspection endpoint, and algorithms come from trusted configuration.
2. **Verify rather than decode:** use vetted libraries; block unsupported `alg`/keys; reject arbitrary key sources from tokens.
3. **Check all required claims:** issuer, audience, timestamps, token type, status, and proof if present; reject if required data is missing.
4. **Authorize per action and data:** scope/permissions are just one layer; check subject, tenant, owner, and business policy on every request.
5. **Intentional token lifecycle:** appropriate TTL, refresh token protection, rotation and revocation workflows, and defined acceptable cache/status latency.
6. **No token leakage to auxiliary systems:** logs, traces, metrics, crash reports, URLs, customer support tools, or analytics must not contain real token values.
7. **Fail closed on errors:** when signature/JWKS/introspection cannot be verified or status is unclear, never allow the request simply because verification failed.
8. **Observe and respond:** monitor anomalous rejection rates, key changes, and signs of token replay; log appropriate event codes without logging secrets.

## 11. Short Reasoning Exercises

**Question 1.** An API receives a JWT with `aud=orders-api`, `scope=orders:read`, and a future `exp`, where the signature verifies against a key downloaded from a URL specified by the JWT itself. Should access be allowed?

**Explanation:** No. The key source is not bound to an issuer trusted in the API's configuration. Plausible claims do not fix an untrusted verification source.

**Question 2.** A JWT issued by a trusted issuer has a valid signature, right `aud`, and is unexpired. The user accesses another tenant's order. Should data be returned because of `orders:read`?

**Explanation:** No. Scope checks do not replace record-level permissions and tenant boundaries.

**Question 3.** An opaque token is introspected and returns `active: true`, but the response lacks the audience required by API policy. Should it be accepted?

**Explanation:** No. Without proof that the token was issued for this API, reject or handle per pre-designed verification contract; never assume the audience fits.

**Question 4.** A client receives an OIDC ID token containing `sub` and `email_verified=true`, and sends that ID token to `orders-api` to purchase items. Should the API treat it as an access token?

**Explanation:** No. ID tokens help clients authenticate users under OIDC, whereas APIs need a valid access token meant for the API itself and check corresponding permissions.

**Question 5.** A JWT remains unexpired after the account owner logs out. The API does not query sessions or revocation lists. Might the API still accept that token?

**Explanation:** Yes. If the system relies solely on signature and `exp`, the token can continue to be accepted until expiration. Proper TTL and revocation policies are required.

## Takeaways

In token security, a **readable string** is just data; a **valid signature** is only partial evidence of origin and integrity; a **token accepted by an API** must also match issuer, audience, purpose, timestamps, and status; and **resource access permissions** still require separate decisions based on scopes, user, tenant, and business rules. Every verification layer must execute under policies established by trusted systems before handling sensitive requests.

### References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
