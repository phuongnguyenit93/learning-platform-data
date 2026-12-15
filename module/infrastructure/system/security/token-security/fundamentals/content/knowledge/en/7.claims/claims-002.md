# Registered, Public, and Private Claims

A JWT can contain data such as `sub`, `exp`, `scope`, `tenant_id`, or `https://example.com/claims/department`. At first glance, they are all JSON key–value pairs. However, **the source defining the name, data type, and semantics** of each claim differs; if an API misinterprets them, the system may authenticate the wrong identity, accept a token meant for another application, or grant excessive permissions.

In the **Claims** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson explains the three claim name categories defined in RFC 7519: **registered**, **public**, and **private**. The focus is on how to choose names, read contracts accurately, and validate claims when using JWTs in authentication/authorization and OAuth 2.0/OpenID Connect (OIDC), while minimizing data exposure and the risks of stolen or replayed tokens.

After completing this lesson, you will be able to:

- Distinguish **JWT Claim Name**, claim value, registered/public/private categories, and their relationship with the IANA registry.
- Accurately explain the semantics of `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, and `jti`.
- Decide when to use standard claim names, collision-resistant public names, or private claims under an internal contract.
- Separate identity claims, OAuth access token claims, OIDC ID token claims, and business authorization claims.
- Write validation logic for schema, issuer, audience, expiration, and permissions; avoid confusing a decoded JWT with a verified JWT.
- Identify common pitfalls: claim name collisions, using `role`/`tenant_id` without a contract, accepting an ID token as an access token, trusting client-submitted claims, or placing sensitive data inside a JWT.

## 1. What Is a Claim and Where Is It Used?

A **claim** is a statement represented as a **name–value** pair inside the **JWT Claims Set**, i.e., the JSON object serving as the JWT payload. Example:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "exp": 1795000900,
  "scope": "orders.read",
  "tenant_id": "store-a"
}
```

Each claim carries a distinct meaning:

- `iss` states **who issued** the token; `aud` states **which recipient** the token is intended for.
- `sub` identifies the **subject** in the issuer's context; it is not necessarily an email or globally unique user ID.
- `exp` specifies the **expiration time**.
- `scope` in an OAuth access token contract typically expresses the **permission scope** granted to the token.
- `tenant_id` may be an attribute specific to a multi-tenant system; RFC 7519 itself does not standardize this claim's name or meaning.

**Claim name and claim value are two separate things.** Naming a field `roles` does not automatically turn its value into standardized permissions, and a JSON object containing an `exp` field does not prove it was issued by a trusted issuer. Meaning and trustworthiness depend on **the contract between the issuer and the consumer** plus proper token verification.

A JWT can be signed (JWS) or encrypted (JWE); a typical compact signed JWT has three dot-separated parts, whereas a compact encrypted JWT has five parts. With JWS, the payload is Base64URL-encoded for representation, **not protected in confidentiality by encryption**. Anyone holding a regular signed token can read its payload, even though they cannot modify it while keeping a valid signature.

## 2. The Three Claim Name Categories in RFC 7519

RFC 7519 Section 4 divides **JWT Claim Names** into three categories. These categories distinguish **how a name is defined and managed**, not a ranking of trustworthiness or token privilege.

| Category | Definition Source and Usage Scope | Examples | Key Takeaway |
| --- | --- | --- | --- |
| **Registered Claim Names** | Seven names defined directly by JWT in RFC 7519 Section 4.1 | `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti` | Semantics are standardized; which claims are mandatory depends on the profile/contract |
| **Public Claim Names** | Publicly defined names that should be **registered in the IANA JWT Claims Registry** or use a collision-resistant name | `https://example.com/claims/department`; names specified/registered by extension standards | Avoid name collisions and clearly document type/meaning |
| **Private Claim Names** | Custom names agreed upon between issuer and consumer, not required to be a shared standard | `tenant_id`, `internal_roles`, `subscription_plan` if defined by the system | Can collide; only meaningful when parties share the same contract |

**Subtle distinction:** RFC 7519 calls the seven names in Section 4.1 *Registered Claim Names*. Beyond those seven, the **IANA JWT Claims Registry** may also register claims defined by other standards (for example, claims used in OAuth/OIDC). Therefore, "present in IANA" should not be equated with "belonging to the exact seven Registered Claim Names of Section 4.1." A name standardized outside RFC 7519 may fall under the public name set under this lesson's taxonomy, even when recorded in the IANA registry.

RFC 7519 does not require every JWT to carry all seven registered claims. However, **a specific token usage profile may impose stricter requirements**. For example, a JWT access token following the RFC 9068 profile has specific requirements that a JWT used for another purpose does not necessarily share.

### Does a Claim Category Mean a Claim Is "Safer"?

No. `exp`, which belongs to the registered category, can still be forged in a JWT without a trusted signature. A private claim `tenant_id` can be critical if the API and authorization server share a clear contract, yet it can also be misinterpreted if the API accepts claims from a different issuer. **Trust comes from issuer/token verification and business policy**, not from the registered, public, or private label.

## 3. Registered Claims: Seven Names and Their Semantics

| Claim | Full Name | Meaning | Data Type per RFC 7519 | Example |
| --- | --- | --- | --- | --- |
| `iss` | Issuer | Principal that issued the JWT | `StringOrURI` | `https://auth.example.com` |
| `sub` | Subject | Subject that the JWT refers to | `StringOrURI` | `user-42` |
| `aud` | Audience | Recipients that the JWT is intended for | Single string or array of strings | `https://api.example.com/orders` |
| `exp` | Expiration Time | Time on or after which the JWT must no longer be accepted | `NumericDate` | `1795000900` |
| `nbf` | Not Before | Earliest time at which the token may be accepted | `NumericDate` | `1795000000` |
| `iat` | Issued At | Time at which the JWT was issued | `NumericDate` | `1795000000` |
| `jti` | JWT ID | Unique identifier for the JWT per issuance purpose | String | `5f6b...` |

In RFC 7519, `StringOrURI` is a JSON string; when it contains a colon (`:`), the value must conform to URI syntax. **Do not arbitrarily normalize, change casing, or alter URIs when matching issuer/audience** if the identity contract requires exact matching. Tokens from different issuers may share `sub=user-42` yet refer to two different subjects.

### 3.1. `iss` — Issuer

`iss` answers: **Who is asserting these claims?** The resource server must trust the issuer via prior configuration, verify the signature with a trusted key bound to that issuer, and compare `iss` per the contract. Do not simply read `iss` from an unverified token and automatically trust any JWKS URL it points to.

For example, if an API only trusts `https://login.company.example`, a token containing `iss=https://random.example` must be rejected even if its signature is valid under a key provided by the unknown system.

### 3.2. `sub` — Subject

`sub` is a **subject identifier**, not by default an email, username, or numeric user ID. In a user token, `sub` can be the user's stable ID at the issuer. In certain S2S tokens, `sub` may refer to a client/workload under the token profile rather than a human.

When linking identities across multiple issuers, match the **(issuer, subject)** pair or an organization-approved federated identity mechanism. Never merge two people's data simply because both tokens have the same `sub`. If you want to display an email, use a separate email claim, as **email does not replace a stable identifier**—emails can change or be recycled.

### 3.3. `aud` — Audience

`aud` identifies the intended recipient of the token. An API must accept a token only when **the API itself is within the valid audience** under the token contract. Per RFC 7519, when there are multiple audiences, the claim may be an **array of strings**; for a single audience, the JWT may use a string.

```json
{
  "aud": ["https://api.example.com/orders", "https://api.example.com/invoices"]
}
```

A verifier that only accepts `aud` as a string may wrongly reject a valid array-form token if the profile allows arrays. Conversely, a loose parser that treats `"orders invoices"` as a list of audiences without a specification invites bugs. A safe design should **support the exact forms permitted by the profile and match exact identifiers**.

Do not issue tokens with unnecessarily broad audiences, as that expands the set of parties that can accept a copied token. With OAuth Resource Indicators (RFC 8707), the client can request target resources; the authorization server decides how to map requests into the access token's audience.

### 3.4. `exp`, `nbf`, `iat` — Timestamps

These three claims use the **`NumericDate`** type: a number representing seconds since the Unix epoch `1970-01-01T00:00:00Z` as defined by the RFC, not JavaScript milliseconds. Non-integer numbers are permitted in NumericDate syntax, though many systems use integer seconds.

- `exp`: the current time **must be before** the expiration time; i.e., the token expires when `now >= exp` (minus a small policy-permitted clock skew margin).
- `nbf`: the token **must not be accepted before** `nbf`; i.e., `now >= nbf`.
- `iat`: issuance time; useful for checking whether a token was issued too far in the future or is too old per policy. **Not synonymous with when the user last logged in or completed MFA**.

Example:

```json
{
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000900
}
```

If the current time is greater than or equal to `1795000900`, the token is expired per `exp`. Backends typically configure a **small, bounded clock skew** to handle clock drift without letting expired tokens pass for long. You should also enforce a **maximum lifetime** if policy requires it, since a token with a very distant `exp` violates least-privilege principles.

### 3.5. `jti` — JWT Identifier

`jti` is an identifier for the JWT, often aiding audits, reuse detection in one-time protocols, or denylist checks. The RFC requires generating `jti` in a way that minimizes collision probability and avoids collisions across issuers if used in a multi-issuer scope.

The presence of `jti` **does not automatically prevent replay**. The resource server must maintain policy or state to reject revoked/used `jti` values, or use key-binding mechanisms like DPoP/mTLS where appropriate. Many valid bearer access tokens are permitted to be reused within their TTL; you cannot simply reject every second request with the same `jti` unless the protocol is designed that way.

## 4. Public Claims: Shareable Names Without Collisions

**Public Claim Names** are useful when a claim is shared across multiple services, organizations, or providers. Per RFC 7519 Section 4.2, a definer should:

1. **Register the name in the IANA JSON Web Token Claims Registry** through the appropriate process, or
2. Use a **Collision-Resistant Name** – a name created within a namespace designed to avoid collisions, usually based on a URI/namespace controlled by the definer.

For example, an issuer controlling the `https://example.com/claims/` namespace:

```json
{
  "https://example.com/claims/department": "operations",
  "https://example.com/claims/cost_center": "cost-center-17"
}
```

The claim name is **a literal JSON string**. `https://example.com/claims/department` does not mean the resource server should GET that URL to read the value, nor is it a target API URL. The URI in the name is a way to express a namespace and usually **requires no network access**. Parties must agree on the namespace owner, exact name, data type, meaning, versioning, and security policy.

Some systems choose structured URIs such as `urn:example:claims:department` or use an organization-controlled domain. Specific naming must avoid colliding with standards and across teams. Never use arbitrary names resembling another party's domain or "squat" on prefixes you do not control.

### Does "Public" Mean "Everyone Can See It"?

**No.** "Public" here refers to **name definition visibility and collision avoidance**, not the security classification of the **value**. A public claim can carry sensitive data and should not be issued broadly simply because its name belongs to a public namespace.

### Must a Public Claim Be a URI?

Not strictly. The RFC allows **registering the name in the IANA registry** or using a collision-resistant name. A URI/URL namespace is a common technique to achieve collision resistance; registered names can be short strings per their specification. Do not treat every short name as a standard public claim.

## 5. Private Claims: Custom Agreements Between Issuer and Consumer

**Private Claim Names** are names agreed upon between an issuer and a consumer within a specific system or federation. They are convenient, but carry the risk of **collision** when mixing tokens from different issuers, libraries, or systems.

Example:

```json
{
  "tenant_id": "tenant-a",
  "roles": ["sales-agent", "order-viewer"],
  "feature_flags": ["new-checkout"],
  "employee_level": 3
}
```

If these are organization-defined claims with no public specification/namespace applied, they can be treated as **private claims under an internal contract**. In another system, the same name `roles` might be a string, an array, or values with completely different semantics.

Collision example:

| Issuer/Contract | `roles` | Meaning |
| --- | --- | --- |
| Authorization server A | `["admin"]` | Administrative privileges of system A itself |
| Authorization server B | `["admin"]` | Customer-portal administrator of system B |
| Client self-declared | `["admin"]` | Untrusted data sent by the client |

If an API mixes claims without validating issuer, audience, and semantics, an `admin` from system B could be interpreted as an administrator of system A. **Identical claim names do not mean identical permissions.**

When a private claim begins to be shared across multiple partners or product teams, consider **migrating it to a collision-resistant namespace** or formalizing a clear contract to reduce translation risks.

### Can Private Claims Be Used for Authorization?

Yes, **if** the API only trusts claims from an issuer authorized to issue them and both sides agree on schema, type, semantics, validity state, and change mechanisms. However:

- `roles` or `permissions` do not by themselves replace object-level permission checks (owner, tenant, current data).
- A revoked role may still appear in an unexpired JWT; appropriate TTLs, policy lookups, or session state checks are needed.
- Least privilege requires putting only the necessary permissions into a token meant for that API.
- Never let a client submit `X-Role: admin` or `tenant_id` directly and treat it as system authority.

## 6. Do Standard Claims from OAuth/OIDC Belong to the Seven Registered Claims?

This is a common source of confusion. A JWT access token or OIDC ID token often has **more than the seven standard claims of RFC 7519**. Extension claims may be specified in RFCs or OIDC documents and registered in IANA, yet **do not thereby become one of the seven claims of RFC 7519 Section 4.1**.

| Claim | Common Context | Who Defines It / Practical Meaning | One of the Seven RFC 7519 §4.1 Claims? |
| --- | --- | --- | --- |
| `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti` | General JWTs | RFC 7519 | **Yes** |
| `scope` | OAuth JWT access tokens | Access token profile/contract; usually a space-delimited string of scopes | No |
| `client_id` | OAuth access tokens | OAuth client identifier per token profile | No |
| `auth_time` | OIDC ID tokens | Time when the user was authenticated | No |
| `amr` | OIDC ID tokens | Authentication methods used, array of reference values | No |
| `acr` | OIDC ID tokens | Authentication context/assurance class per contract | No |
| `nonce` | OIDC ID tokens | Binds authentication response to client request per OIDC rules | No |
| `cnf` | Sender-constrained tokens | Confirmation key/certificate info per applicable profile | No |
| `roles`, `tenant_id` | Custom business systems | May be private or public namespace depending on contract | No, unless a separate standard exists for the specific name |

Thus, the question "Is `scope` registered or private?" requires **clarifying whether you mean RFC 7519 Section 4.1, the IANA registry, or an OAuth token contract**. `scope` is not one of the seven RFC §4.1 names, yet it is a claim with standardized semantics in the relevant token profile context; it should not be treated as a private field you can freely redefine if the system follows that profile.

An OIDC ID token typically uses the **OIDC client ID** as `aud`; an OAuth access token uses the **resource server/API** as `aud`. The claims share a name, yet **token type and intended recipient differ**, so an API must never accept an ID token in place of an access token.

## 7. Example of a JWT Access Token Combining Multiple Claim Categories

Illustrative payload (assuming the authorization server issues a JWT access token under a contract for the Orders API):

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "exp": 1795000900,
  "nbf": 1795000000,
  "iat": 1795000000,
  "jti": "f42e7120-8fa2-47f1-9f11-cdd31e9fb640",
  "client_id": "orders-web-client",
  "scope": "orders.read orders.update",
  "https://example.com/claims/tenant": "tenant-a",
  "internal_roles": ["sales-agent"]
}
```

Reading by category:

1. **Registered (Section 4.1):** `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`.
2. **Standard extension / OAuth contract:** `client_id` and `scope` (not among the seven Section 4.1 names).
3. **Collision-resistant public claim:** `https://example.com/claims/tenant`.
4. **Private claim by contract:** `internal_roles`.

Example JWS-signed JWT access token header:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "key-2026-01"
}
```

`typ` is a **JOSE header parameter**, not a claim in the payload. The value `at+jwt` is used by the JWT access token profile to separate token types; the API must still verify **signature, issuer, audience, expiration, and policy**, never trusting `typ` before verifying the entire token. `kid` helps select a key from the configured trusted key set, **not a license to fetch arbitrary keys** from a token-suggested URL.

Even for a token with `scope=orders.update` and `internal_roles=["sales-agent"]`, the API must verify that the actual order belongs to a valid user/tenant and that updating the field is permitted. Claims are **inputs to an authorization decision**, not a substitute for business policy.

## 8. Example OIDC ID Token: Same Claims, Different Purpose

Illustrative ID token payload:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "orders-web-client",
  "exp": 1795000900,
  "iat": 1795000000,
  "auth_time": 1794999900,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:mfa",
  "nonce": "random-nonce-bound-to-client-request"
}
```

The OIDC client verifies the ID token according to the OIDC contract and flow used, including signature, `iss`, `aud`/client ID, `exp`, `iat`, `nonce` where applicable, and other profile requirements. `auth_time` is when the user was authenticated, **not synonymous** with `iat` (when the ID token was issued). `amr` lists authentication methods per their definitions; `acr` only carries assurance meaning when the client and OP agree on the convention.

Notably, the resource server `https://api.example.com/orders` is **not the audience** in this ID token example. Even if the token has valid `sub` and `amr`, the Orders API must not accept the ID token as a bearer access token. If the API needs to know whether MFA occurred recently enough, the system must pass that context from a trusted component via contracted access token claims, session lookups, or an appropriate mechanism—never trust a client sending `{"mfa": true}`.

## 9. How to Name Public/Private Claims Without Causing Confusion

Designing a new claim should start with **business questions and consumers**: which API reads it, why it needs the value, who is authorized to issue it, sensitivity level, and mutability.

A good claim contract documents:

| Attribute | Example |
| --- | --- |
| **Canonical name** | `https://example.com/claims/tenant` |
| **Definition owner** | Identity/platform team managing the namespace |
| **JSON type** | String |
| **Meaning** | Tenant represented by the token under the Orders API contract |
| **Valid values** | Stable tenant ID per internal identification standard |
| **Authorized issuers** | `https://auth.example.com` |
| **Authorized audiences** | `https://api.example.com/orders` |
| **Requiredness** | Required for tenant-specific endpoints, not necessarily for every token |
| **Error rules** | Reject if missing/wrong type/wrong tenant; never guess |
| **Security and versioning** | Exclude sensitive data; agreed schema evolution rules |

### Which Name Should You Choose?

- If a standard claim in **a profile your system follows** already fits the need, use its exact standard name and semantics.
- If the claim is shared across multiple organizations/products, consider IANA registration or a collision-resistant public namespace.
- If used only internally between an issuer and a few services, a private claim may be simpler, provided there is a **contract** and strict validation.
- Never redefine `sub` as a tenant ID, `aud` as a role, `exp` as milliseconds, or `scope` as an object if the profile requires a string.
- Avoid baking versions into claim names for minor changes when compatibility can be maintained; when semantics genuinely change, manage migration between issuer and consumers.

### Claim Name Collisions in Multi-Issuer Systems

Suppose issuer A defines `department` as a **numeric department code**, while issuer B defines `department` as a **string department name**. A gateway merging claims into the same object model before calling an API can cause wrong decisions. Mitigations:

1. Verify **issuer and token profile** before mapping claims.
2. Create per-issuer mappings into an **internal principal model** with an explicit schema.
3. Permit only agreed-upon definitions; reject anomalous data instead of performing arbitrary type coercion.
4. Use a public namespace when sharing contracts across multiple systems.

## 10. Claim Validation: Reading JSON Is Only Step One

A JWT decoded from Base64URL is **not yet trustworthy**. A client can fabricate a three-part string, set `role=admin`, and put `exp` far in the future. An API may only use claims after **verifying the token against a trusted source and usage profile**.

For a JWT access token, a typical validation pipeline:

1. **Select contract:** the API accepts only **access tokens** from configured issuers; reject ID tokens or refresh tokens.
2. **Verify cryptography:** verify the JWS signature with a valid key of the issuer, choosing algorithms from a configured **allowlist**; reject `alg=none` or keys from arbitrary headers.
3. **Verify source:** match `iss` strictly against trusted issuers; select preconfigured/securely linked JWKS.
4. **Verify recipient:** `aud` contains the exact identifier of the API, in the type and shape allowed by the profile.
5. **Verify time:** `exp`, `nbf`, `iat` per profile; handle small clock skew, maximum TTL, and anomalous future timestamps per policy.
6. **Verify schema:** data types, presence of required claims, length/element counts, namespaces, duplicate keys, and contract version.
7. **Verify permissions:** scope/role/custom claims per the issuer–API contract and **object/tenant permissions** based on current data.
8. **Verify additional conditions:** sender-constrained proof (DPoP/mTLS) if bound, denylist/session state if rapid revocation is needed.

Illustrative pseudocode:

```text
function authorizeReadOrder(request, orderId):
    token = readBearerToken(request.headers.Authorization)

    claims = trustedJwtLibrary.verify(
        token,
        issuer = "https://auth.example.com",
        audience = "https://api.example.com/orders",
        allowedAlgorithms = ["RS256"],
        expectedTokenType = "at+jwt",
        jwks = configuredTrustedJwks
    )
    if claims is invalid:
        return 401 Unauthorized

    if !isString(claims.sub):
        return 401 Unauthorized
    if !isNumericDate(claims.exp):
        return 401 Unauthorized
    if !isString(claims.scope):
        return 401 Unauthorized

    grantedScopes = splitScopeString(claims.scope)
    if "orders.read" not in grantedScopes:
        return 403 Forbidden

    tenant = claims["https://example.com/claims/tenant"]
    if !isTrustedTenantIdentifier(tenant):
        return 403 Forbidden

    order = loadOrder(orderId)
    if order is missing:
        return 404 Not Found

    if !policy.canReadOrder(claims.sub, tenant, order):
        return 403 Forbidden  # or 404 to avoid existence disclosure

    return 200 OK with allowedFields(order)
```

This is **pseudocode**: a real JWT library must ensure safe JSON decoding, signature checking, key configuration, and profile policy enforcement. **Reject when data violates the contract**; do not convert a `scope` object into a string or accept `exp` in milliseconds if the profile mandates NumericDate.

### 10.1. JSON Types and Duplicate Keys

Commonly overlooked issues:

| Malformed Input | Risk |
| --- | --- |
| `"exp": "1795000900"` (string) | Inconsistent parsers; violates NumericDate |
| `"aud": 123` | Wrong type; may be coerced into a string unexpectedly |
| `"scope": ["orders.read"]` when contract requires string | Library A accepts it, service B rejects or misinterprets it |
| `"roles": "admin"` when API expects an array | Wrong element checks, authorization bugs |
| Same key `"tenant_id"` appears twice in JSON | Different parsers may pick the first or last value |
| Claim contains a huge nested array/JSON | Exhausts CPU/memory or floods logs |

RFC 7519 requires claim names within a JWT Claims Set to be **unique**; parsers must reject duplicate claim names or follow last-value-wins behavior as permitted by RFC JSON handling rules. As a security best practice, systems should **reject payloads with duplicate keys** if the library supports doing so, avoiding divergent interpretations across components.

Never use data from an **unverified** token to make security decisions, including `kid`/`jku` in the header. Those fields may only be processed within **configured trusted keys, issuers, and algorithms**.

## 11. Claims and Authorization: Scope, Role, and Tenant Are Not Equivalent

A common mistake is grabbing every claim that looks permission-related and merging them into an "allow" decision. In reality, they serve different roles:

| Information Source | What Does It Say? | What Does It Not Say? |
| --- | --- | --- |
| `scope=orders.read` | Access token is authorized to request reading the Orders API per contract | Does not allow viewing everyone's orders |
| `roles=["manager"]` | Issuer assigned the role per system semantics | Does not guarantee the role is still active or applies in another tenant |
| `tenant_id=tenant-a` | Token is bound to a tenant under an internal contract | Does not prove the user can access every object in the tenant |
| `sub=user-42` | Subject of the token | Does not verify the user recently completed MFA |
| `amr=["pwd","otp"]` | OP declared authentication methods in OIDC context | Does not by itself grant the `payments.refund` scope |

**Access tokens** carry authorization to request operations at a resource server; **ID tokens** convey authentication results to an OIDC client; **refresh tokens** are used at the authorization server to request new tokens. JWT/opaque is a representation format, not a permission category. With opaque tokens, an API can obtain equivalent attributes from trusted **introspection**, and must still check object-level permissions.

In multi-tenant systems, an API should enforce three conditions: **a valid token for the API**, **scope/permission for the action**, and **the subject's relationship to the object/tenant at request time**. Never replace the third condition with an arbitrary `tenant_id` sent by the client in a query, body, or header.

## 12. Privacy, Data Minimization, and Claim Lifecycle

Because signed JWTs are typically **readable**, put the minimum necessary information in the payload. Tokens can pass through browsers, mobile apps, gateways, proxies, telemetry, or downstream services; the more places a token travels, the more places can inspect its claims.

**Do not put** passwords, OTPs, refresh tokens, API keys, government ID numbers, payment details, or unnecessary sensitive personal data into a JWT simply because it is signed. For claims requiring content confidentiality, consider **JWE**, opaque tokens, or backend lookups from a trusted store under data-minimization principles; JWE keeps the payload confidential from parties without the decryption key, though it does not decide permissions or lifecycle by itself.

Important lifecycle changes:

- **User locked or permissions removed:** `roles`/`permissions` in an already-issued JWT can become stale. Short TTLs, current-policy checks, denylists, or introspection can be used per revocation requirements.
- **Email changed:** `email` in the token may no longer be accurate. Never use email as the sole identifier for authorization.
- **Tenant membership changed:** `tenant_id` and roles may no longer reflect current relationships. For sensitive actions, check fresh data.
- **OAuth client permissions changed:** scopes granted to older tokens may remain valid until expiration without a revocation mechanism.
- **Logout or password reset:** revoking a refresh token/session does not automatically invalidate all self-contained JWT access tokens immediately; APIs need a state/TTL strategy.

Never log raw JWTs or place them in URLs/query strings. You can log a sanitized identifier or minimal metadata (issuer, audience, validation event, policy outcome, correlation ID) without exposing the token or unnecessary personal information.

### Why `jti` Does Not Replace Uniqueness and Replay Controls

An attacker holding a copy of a valid bearer access token can reuse it as long as the API still accepts the token. `jti` allows the system to **identify** the token, whereas **blocking replay** requires appropriate policy and state tracking, or sender-constrained tokens (DPoP/mTLS) binding requests to a key/certificate. Even with DPoP, the system must verify the proof and handle nonce/time/replay per profile—never merely read `cnf` and allow access.

## 13. Case Study: Claim Collisions in a Multi-API System

Suppose a company deploys `orders-api`, `billing-api`, and `hr-api`. The Identity team issues access tokens with `iss`, `sub`, `aud`, `exp`, `scope`, and several custom fields.

### Scenario A: Accepting a Role from Another Issuer by Mistake

`hr-api` wants to accept the HR system's `admin` role, but receives a JWT from a third-party issuer with `roles=["admin"]`. If the API reads `roles` without matching issuer/audience and mapping contracts, a user could obtain erroneous admin privileges. **Fix:** validate token and issuer, accept roles only from authorized sources, map roles explicitly, and enforce object-level policy.

### Scenario B: Audience Type Mismatch

A JWT has `aud=["orders-api","billing-api"]` as allowed by the profile. One API checking `claims.aud == "orders-api"` may wrongly reject it. Another API skipping `aud` checks may accept a token meant for `hr-api`. **Fix:** use a library/profile audience check that properly handles string/array forms and only accepts the target API's identifier.

### Scenario C: Colliding Private Namespaces

Issuer A uses `department=42` meaning "organization code"; issuer B uses `department="marketing"`. A gateway forwards claims into the same object and downstream code runs faulty permission comparisons. **Fix:** enforce per-issuer contracts, validate data types, and use collision-resistant names for cross-system claims.

### Scenario D: Permissions Changed While JWT Remains Valid

An employee is transferred out of `tenant-a`, yet their self-contained access token still has `tenant_id=tenant-a`, `roles=["manager"]`. If the API trusts any unexpired token without applying permission changes, that person can continue operating until `exp`. **Fix:** use appropriate TTLs, check current membership/policy, or apply rapid revocation for sensitive resources.

### Scenario E: ID Token Accepted by an API

A client holds an OIDC ID token with `aud=orders-web-client` and an access token with `aud=orders-api`. The API accidentally verifies the ID token's signature and reads `sub` to allow reading data. **Fix:** resource servers must require access tokens of the exact token profile/type and audience; never use an ID token to call an API.

## 14. Decision Table When Designing a New Claim

| Question | If "Yes" | Recommended Action |
| --- | --- | --- |
| Does an active standard/profile already define this claim? | Yes | Use the exact name, type, and semantics of the standard |
| Does the claim only serve 1–2 internal services sharing a contract? | Yes | A private claim may be suitable; document the contract |
| Must the claim be shared across teams, partners, or issuers? | Yes | Consider IANA registration or a collision-resistant namespace |
| Does the value contain personal/sensitive information? | Yes | Omit if unnecessary; consider opaque/JWE/backend lookup |
| Will the claim be used for authorization? | Yes | Define trusted issuer, audience, TTL, and object-level policy |
| Can the value change rapidly like role/membership? | Yes | Avoid treating the claim as permanent state; design TTL/revocation/lookup |
| Could the claim name be interpreted differently elsewhere? | Yes | Define namespace, schema, version, and strict validation |

Before publishing a claim contract, document its **canonical name, owner, JSON type, meaning, valid values, authorized issuers, audiences, required/optional rules, versioning, error policy, and data security**. Standardizing the name is step one; managing the contract keeps services from misinterpreting tokens.

## 15. Misconceptions to Eliminate

| Misconception | Reality |
| --- | --- |
| "Registered claims are mandatory in every JWT." | RFC 7519 Section 4.1 defines seven names; application profiles decide which claims are required. |
| "Any claim in IANA belongs to the seven Section 4.1 claims." | IANA also lists claims from extension standards; distinguish the scopes. |
| "Public claim means the value is non-sensitive." | Public describes the namespace, not the sensitivity of the data. |
| "Private claims cannot be used for authorization." | They can be used under a trusted contract, but must be validated and paired with object policy. |
| "`roles=["admin"]` is a universal standard across providers." | Role meaning depends on the issuer and contract. |
| "`sub` is always a global user ID." | Subject is typically issuer-scoped; in S2S flows it may not be a human. |
| "A fresh `iat` means the user just completed MFA." | `iat` is token issuance time, distinct from OIDC `auth_time`. |
| "A signed JWT has a secret payload." | JWS does not encrypt the payload; anyone holding the token can read its claims. |
| "Having `jti` prevents the token from being replayed." | Policy/state or sender-constrained proof is required. |
| "Having a read scope grants access to read all data." | The API must still check owner, tenant, and resource policy. |

## 16. JWT Claims Review Checklist

When implementing an issuer, gateway, or resource server:

1. **What token type is it?** JWT access token, OIDC ID token, or another business token type? Are audience and verifier correct?
2. **What is the claim definition source?** Seven RFC 7519 registered claims, extension standard/IANA, public namespace, or private contract?
3. **Are types and semantics fixed?** `aud` string/array, NumericDate timestamps, space-delimited scope string, agreed role types?
4. **Is the issuer trusted?** Signature, algorithm allowlist, configured JWKS, exact `iss`, anti-token-confusion?
5. **Is the audience exact?** Does the API only accept tokens intended for it, never treating an ID token as an access token?
6. **Are lifetimes reasonable?** `exp`, `nbf`, `iat`, max TTL, clock skew, and expired-token handling?
7. **Are custom claims controlled?** Namespace, owner, format, values, version, and missing-claim fallback?
8. **Are authorization claims sufficiently constrained?** Are scope/roles cross-checked with object policy, tenant, and current data?
9. **Does the token leak data?** Does a signed JWT contain secrets, unnecessary email/PII, or get logged in logs/URLs?
10. **Is there a strategy for revocation and replay?** Logout, role changes, token loss, `jti`, and sender-constrained proof handled per policy?
11. **Are negative tests thorough?** Wrong issuer, wrong audience, wrong token type, duplicate keys, wrong types, expired tokens, unknown custom claims, missing permissions, and wrong tenant?

**Lesson conclusion:** registered, public, and private are **claim name categories**, not privilege levels. APIs must understand each name's contract, **verify the JWT before trusting values**, restrict audience/lifetime/permissions, and always enforce policy against actual resources. Only then do claims support the OAuth 2.0/OIDC trust model instead of becoming a source of confusion and privilege escalation.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Section 4.1 Registered Claim Names, Section 4.2 Public Claim Names, Section 4.3 Private Claim Names, NumericDate, and validation.
- [IANA — JSON Web Token Claims Registry](https://www.iana.org/assignments/jwt/jwt.xhtml): list of registered claim names and specification references.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): checking algorithms, token types, issuer/audience, cross-JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and OAuth-related claims.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization model and scope.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target resource identification.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): looking up access token metadata/state.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to sender keys.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `amr`, `acr`, `nonce`, and ID token rules.
