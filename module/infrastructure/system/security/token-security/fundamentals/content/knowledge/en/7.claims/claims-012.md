# Optional Claims vs. Required Claims

Suppose the Orders API receives two access tokens. Token A contains **`iss`**, **`sub`**, **`aud`**, **`exp`**, and **`scope`**; Token B also has a valid signature, yet omits **`scope`**. Is Token B always non-compliant? The answer depends on **the token type, the active profile, and the API's security contract**. A claim can be *optional* in the base JWT specification yet *required* in a JWT access token profile or a Resource Server's policy.

This lesson belongs to the **Claims** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. In OAuth 2.0/OpenID Connect (OIDC), claims describe the token, subject, audience, granted permissions, and validity window. Understanding optional vs. required claims helps you distinguish JWTs, opaque tokens, access tokens, and refresh tokens, validate signatures/claims, authorize by scope, and avoid accepting a token missing essential security conditions.

After this lesson, you will be able to identify **required under which standard**, understand conditionally required claims, design claim contracts for APIs, handle missing or wrong-type claims, and write authentication/authorization test cases.

## 1. "Required" Always Needs a Context

A **claim** is a name–value pair representing a statement about a token or subject—for instance, **`iss`** for issuer, **`aud`** for recipient, **`exp`** for expiration. In JWTs, claims live in the JSON payload; for reference-style opaque tokens, Resource Servers typically obtain corresponding metadata via introspection.

To answer whether a claim is required, separate four layers:

| Layer | Question | Example |
|---|---|---|
| **Base JWT format** | Which registered claims does RFC 7519 require to always appear? | Registered claims like **`iss`**, **`sub`**, **`aud`**, **`exp`** are not inherently mandatory for *every* JWT under RFC 7519 alone. |
| **Token profile/protocol** | Which claims must a specific token type carry? | OIDC ID tokens require **`iss`**, **`sub`**, **`aud`**, **`exp`**, **`iat`**; JWT access tokens under RFC 9068 have their own required set. |
| **Issuer–Resource Server contract** | Which properties must a token have for this API to accept it? | Orders API requires a trusted issuer and audience **`orders-api`**; the token must be an access token. |
| **Business authorization policy** | What information does this action require to allow access? | `GET /orders` requires **`orders:read`** and user rights on the queried orders. |

Therefore, do not create one uniform set of **required claims** applied blindly to all JWTs and all flows. Proper validation starts by checking **which token type is permitted at the receiving endpoint**, then enforcing the rule set of the exact profile and policy.

**Optional does not mean skippable.** If an optional claim **is present**, the verifier must still validate its data type and semantics per the standard/profile and system contract. For example, **`nbf`** may be optional, yet when present must be enforced so tokens are not accepted before their start time.

## 2. Registered Claims in Base JWT (RFC 7519)

RFC 7519 defines several **registered claim names**. The RFC itself **does not mandate that all JWTs contain every registered claim**; usage requirements are decided by the specific application or profile.

| Claim | Meaning | When Present, How Should It Be Understood/Checked? |
|---|---|---|
| **`iss`** | Issuer: who issued the JWT | Compare against preconfigured trusted issuers; never trust a token's self-declared string. |
| **`sub`** | Subject: who the JWT is about | Identifier within issuer context; may be a human user or client/service depending on flow. |
| **`aud`** | Audience: parties permitted to receive the token | Value may be a string or array of strings; the verifier must be a valid audience member. |
| **`exp`** | Expiration Time: expiration boundary | NumericDate in seconds; reject at or after expiration, optionally allowing small clock skew. |
| **`nbf`** | Not Before: not valid before this time | If current time is before **`nbf`** (accounting for reasonable clock skew), reject. |
| **`iat`** | Issued At: issuance timestamp | NumericDate; useful for checking token age if policy requires it; **`iat` does not replace `exp`**. |
| **`jti`** | JWT ID: unique identifier of the JWT | Used for log correlation or replay detection/denylists if stateful tracking exists; **does not prevent replay by itself**. |

For time claims (**`exp`**, **`nbf`**, **`iat`**), the standard value is **`NumericDate`**: seconds since the Unix epoch, which may include fractional parts, **not an ISO date string**, and not milliseconds by default. If an application only accepts integer seconds, that is an additional rule of the profile or internal contract.

JWT headers often include **`alg`**, **`kid`**, **`typ`**; **these are JOSE header fields, not payload claims**. For example, **`kid`** selects within a trusted key set, yet does not let the token dictate an arbitrary key source. **`alg`** must be in the verifier's allowed algorithm list and match the trusted key properly.

A token with payload:

~~~json
{
  "sub": "user-42",
  "exp": 1900000800
}
~~~

may be a valid JWT in **base syntax/structure** if properly formatted, yet **is insufficient for the Orders API to accept** if the API requires an issuer, audience, signature, and a specific access token profile. **Valid syntax does not equal sufficient security proof.**

## 3. Varying Requirements by Token Type and Profile

### 3.1. JWT Access Tokens Under RFC 9068

OAuth 2.0 **does not require access tokens to be JWTs by default**. However, if a system declares conformance to **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)**, that profile imposes stricter rules than base JWT.

In this profile, the mandatory claims of a JWT access token include **`iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, `jti`**. The profile also sets JOSE header requirements, including token type **`at+jwt`** as specified by the profile. **`scope`**, **`roles`**, **`groups`**, **`entitlements`**, or other business claims are not universally mandatory across all tokens by default.

Illustrative payload aligned with this profile:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "exp": 1900000800,
  "iat": 1899999000,
  "jti": "token-example-892",
  "client_id": "orders-web",
  "scope": "orders:read"
}
~~~

This is an **illustrative payload**, not a complete JWT or usable credential. A profile-compliant JWT must also be properly signed, carry the right JOSE header, use an allowed algorithm, and be verified by the verifier against the full profile.

**Common pitfall:** **`sub`** does not always mean a human user account. In flows like client credentials, the subject may represent the application/service itself. **`client_id`** describes the OAuth client; **`sub`** describes the subject the token speaks about. Resource Servers must not blindly assume every token has an end user.

### 3.2. OIDC ID Tokens

For an **OpenID Connect ID token**, the core **required** claims include:

| Claim | Role in ID Token |
|---|---|
| **`iss`** | OpenID Provider/issuer of the ID token |
| **`sub`** | User subject identifier within the issuer's scope |
| **`aud`** | Must contain the **`client_id`** of the Relying Party (client) receiving the ID token |
| **`exp`** | ID token expiration time |
| **`iat`** | ID token issuance time |

Several claims are **conditionally required**:

- **`nonce`:** if the authentication request sent a nonce, the ID token must contain the matching nonce and the client must verify it. Exact nonce requirements also depend on the OIDC flow/profile.
- **`auth_time`:** required in contexts such as **`max_age`** requests per OIDC; when present/required, the client must validate it per relevant rules.
- **`at_hash`** and **`c_hash`:** appear/are required in specific OIDC response flows involving an access token or authorization code; never force them onto every ID token.
- **`azp`:** has specific validation rules when multiple audiences exist or when present; follow the applicable OIDC profile rather than treating it as unconditionally mandatory in every ID token.

**ID tokens let clients verify login outcomes**, not serve as access tokens to call APIs. In an ID token, **`aud`** typically holds the client ID; in an access token, **`aud`** targets the Resource Server. An API accepting an ID token simply because it sees a valid **`sub`** risks accepting the wrong token type (*token substitution*).

### 3.3. Opaque Tokens and Token Introspection

Opaque tokens do not give Resource Servers a JSON payload they are meant to decode locally like a JWT. Resource Servers typically call a trusted **introspection endpoint** (RFC 7662). The core mandatory field of an **introspection response** is **`active`**:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1900000800
}
~~~

Fields other than **`active`** in the example are metadata **that may be provided depending on the scenario and issuer policy**; they do not become mandatory simply by appearing in an example. If the response is:

~~~json
{
  "active": false
}
~~~

the Resource Server must reject the token even though the introspection endpoint returned **HTTP 200**. When **`active=true`**, the API must still check audience/token type, scope, and resource permissions per its trust contract. If the issuer does not supply enough data to verify a required condition, the API **must never assume Permit**.

### 3.4. Refresh Tokens

A **refresh token** is a credential for a client to request new access tokens at the Authorization Server; it may be an opaque string with no claim contract meant for Resource Servers. Do not apply JWT access token mandatory claim sets to refresh tokens, and **never send refresh tokens to business APIs**. The Authorization Server must manage validity, client binding, revocation, and rotation/sender-constraining appropriate to client type and policy.

## 4. Comparison Table of Required vs. Optional by Context

| Claim or Attribute | Base JWT RFC 7519 | JWT Access Token RFC 9068 | OIDC ID Token | Introspection RFC 7662 |
|---|---|---|---|---|
| **`iss`** | Registered, not mandatory under RFC 7519 alone | Required | Required | Optional metadata |
| **`sub`** | Registered, not mandatory under RFC 7519 alone | Required | Required | Optional metadata |
| **`aud`** | Registered, not mandatory under RFC 7519 alone | Required | Required, must include right client ID | Optional metadata; API may require per contract |
| **`exp`** | Registered, not mandatory under RFC 7519 alone | Required | Required | Optional metadata |
| **`iat`** | Registered, not mandatory under RFC 7519 alone | Required | Required | Optional metadata |
| **`jti`** | Registered, not mandatory under RFC 7519 alone | Required | Not universally required | Optional metadata |
| **`client_id`** | Not an RFC 7519 registered claim | Required | Not universally required | Optional metadata |
| **`scope`** | Not an RFC 7519 registered claim | Depends on grant/profile and contract | Not universally required in ID tokens | Optional metadata |
| **`nonce`** | Not an RFC 7519 registered claim | Not universally required | Required when OIDC conditions demand | Not a required field |
| **`nbf`** | Registered, not mandatory under RFC 7519 alone | Not universally required | Not universally required | Optional metadata |
| **`active`** | Not a JWT registered claim | Not universally required | Not universally required | **Required** in introspection responses |

**How to read this table:** columns represent **different contracts**, not a single master list to mix together. In particular, an "optional metadata" field in introspection can still become **mandatory data under a Resource Server's specific policy**; if missing, the API must find equivalent verified proof or reject.

## 5. Conditionally Required Claims: Presence Alone Is Insufficient

A claim may not be required for every token, yet become **mandatory when a condition triggers**. Important cases:

| Condition | Claim to Check | How Verifier Handles It |
|---|---|---|
| JWT contains **`nbf`** | **`nbf`** | Reject token before **`nbf`**, accounting for small policy-allowed clock skew. |
| Access token targets multiple APIs | **`aud`** | Verifier accepts only when it is itself an authorized audience; never "pick the first" arbitrarily. |
| Endpoint requires specific permission scope | **`scope`** or equivalent verified authority | Without sufficient verified proof of permission, reject; never default to broader access. |
| OIDC request included **`nonce`** | **`nonce`** | Verify nonce in ID token matches original request and flow rules. |
| OIDC request used **`max_age`** | **`auth_time`** | Verify authentication timestamp and session age are within bounds. |
| Policy requires blocking tokens by ID | **`jti`** or equivalent token handle | If identifier is missing, that mechanism cannot apply; profile/contract must specify clearly. |
| Need to handle versioned permission changes | Permission version/epoch or live state | Without sufficiently trusted evidence that permissions remain valid, deny sensitive operations. |

Principle: **conditionally required = if the condition holds, the value must be present, properly typed, from a trusted source, and verified**. Never work around missing checks by substituting dummy values.

For example, **`iat`** does not prove "the user just logged in" without explicit session binding. When verifying **actual user authentication time**, OIDC uses **`auth_time`** in appropriate contexts; never arbitrarily substitute **`iat`**.

## 6. A Practical Claim Contract for a Resource Server

Suppose an order management system has two endpoints:

~~~http
GET /orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <access_token>
~~~

~~~http
POST /orders/ord-77/refund HTTP/1.1
Host: api.example.org
Authorization: Bearer <access_token>
~~~

The Authorization Server issues **JWT access tokens under RFC 9068** for **`orders-api`**; the Resource Server is configured with issuer **`https://auth.example.org`**. The contract should be layered:

### 6.1. General Token Acceptance Conditions

- Token must be validly signed by a trusted key bound to the issuer using an allowlisted algorithm; **never use unverified claims** to make permission decisions.
- Header and mandatory claims of the JWT access token profile must be valid; **`iss`** matches the configured issuer, **`aud`** includes **`orders-api`**, **`exp`** is unexpired; validate **`nbf`** if present.
- **`sub`**, **`client_id`**, **`iat`**, **`jti`** have valid types and semantics per profile and local policy; mechanisms exist to handle revocation/key compromise when needed.
- Never accept ID tokens, refresh tokens, or access tokens issued for another API merely because they contain **`sub`** or **`scope`**.

### 6.2. Per-Endpoint Conditions

| Endpoint | Policy Scope | Resource Server Policy |
|---|---|---|
| **`GET /orders`** | **`orders:read`** | Subject/client is permitted to read returned orders per tenant and ownership. |
| **`POST /orders/{id}/refund`** | **`orders:refund`** | Subject/client is allowed to refund that order; transaction state and limits/business rules remain valid. |

If a token lacks the **`scope`** claim while the flow/profile allows omitting it, the token might pass **token authentication**; however, **both endpoints above will deny access due to missing required permissions**, unless an equivalent authorization mechanism is explicitly accepted and verified by policy. Never allow access solely because the token signature is valid.

If a token carries **`scope=orders:refund`**, yet the order belongs to another tenant, the API **must still deny**. Scope bounds permissions granted to the token; authorization against **actual resources** is always the Resource Server's responsibility.

## 7. Verification Pipeline: How to Handle Missing and Wrong-Type Claims

~~~mermaid
flowchart TD
    A["Receive token at Resource Server"] --> B{"Right token type and profile?"}
    B -->|No| X["Reject token"]
    B -->|Yes| C["Verify signature or introspection from trusted source"]
    C -->|Failed| X
    C -->|Succeeded| D{"All profile-required claims present?"}
    D -->|Missing or wrong type| X
    D -->|Complete| E["Check iss, aud, timestamps, key/trust policy"]
    E -->|Failed| X
    E -->|Passed| F["Validate optional claims when present"]
    F -->|Failed| X
    F -->|Passed| G["Evaluate scope, subject, resource, context"]
    G -->|Insufficient permissions| Y["Deny authorization"]
    G -->|Authorized| H["Allow operation"]
~~~

**Pseudocode example** for a Resource Server accepting only JWT access tokens under an agreed profile:

~~~text
authorize(request):
    token = requireBearerToken(request)
    if token missing:
        return 401

    # Use a maintained security library; never roll your own crypto
    verified = verifyJwtAccessToken(
        token,
        trustedIssuer = "https://auth.example.org",
        expectedAudience = "orders-api",
        allowedAlgorithms = configuredAlgorithms,
        expectedType = "at+jwt"
    )
    if verified invalid:
        return 401

    claims = verified.claims
    required = ["iss", "sub", "aud", "exp", "iat", "jti", "client_id"]
    if missingAny(required, claims) or invalidTypesOrValues(claims):
        return 401

    if claims.nbf exists and nowBefore(claims.nbf):
        return 401
    if not issuerAudienceAndTimeValid(claims):
        return 401

    requiredScope = policy.scopeFor(request.action)
    if requiredScope not in parsedScopes(claims.scope):
        return 403

    resource = loadResourceInTrustedTenantBoundary(request)
    if not canAccess(claims.sub, claims.client_id, resource, request.action):
        return 403

    return performAuthorizedOperation()
~~~

The example above **illustrates responsibilities and check ordering**, not runnable code or a replacement for a library's standard profile configuration. The library must enforce algorithms, signatures, trusted keys, issuer, audience, timestamps, claim types, and token headers consistently. Listing checks after calling the verifier clarifies the contract, not a recommendation to replace library checks with ad-hoc manual code.

### 7.1. Distinguishing Authentication Errors from Authorization Errors

| Scenario | Typical Response | Reason |
|---|---|---|
| Missing token, invalid signature, missing profile-required claim, wrong audience/issuer, expired | **401 Unauthorized** | No valid access token for the API |
| Valid token lacking action-required scope | **403 Forbidden** | Token lacks sufficient granted privileges |
| Token has scope, yet lacks permission on the specific order or tenant | **403 Forbidden** or **404 Not Found** per policy | Resource authorization denied; may hide existence |
| Introspection down or system cannot verify token | **Deny / fail closed**, potentially 5xx/503 per policy | Never fail open because verification service errored |

For Bearer tokens, error formats and **`WWW-Authenticate`** headers must follow RFC 6750 when applicable. Never leak security configuration, user data, or full tokens in error messages.

### 7.2. Data Type Validation Is a Practical Requirement

A claim that is present with the **wrong type** does not satisfy requirements:

- **`exp`** as string **`"1900000800"`** instead of NumericDate: never silently coerce if the profile mandates a numeric type.
- **`aud`** as an arbitrary object instead of a string or array of strings: reject.
- **`scope`** as an array when the contract mandates a space-delimited string of scopes: reject or apply a pre-declared custom profile; never guess.
- **`sub`** empty or violating the issuer's identifier rules: treat as invalid per profile/contract.
- **`roles`** containing values outside the allowed set: never infer elevated privileges; enforce live data checks.

When parsing **`scope`**, split into exact scope names. Substring matching is a bug: **`orders:read`** is not equivalent to **`orders:read:all`**.

## 8. Optional Claims, Data Minimization, and Current Permissions

A token with more claims is not necessarily safer or more useful. **Regular signed JWTs are Base64url-encoded, not encrypted**; clients or token holders can usually read claims. Therefore:

- Issue only claims genuinely needed for the intended audience and policy.
- Never place passwords, refresh tokens, client secrets, private keys, financial/HR records, or unnecessary personal data into readable access tokens.
- Distinguish **`scope`** from **`roles`**, **`groups`**, **`entitlements`**: each field's representation must be defined by contract; never consume an ad-hoc field without verified provenance.
- Bound token lifetime and maintain revocation strategies. **Roles/memberships** written into a JWT at issuance can become **stale** when permissions change.
- To verify permissions on an order/tenant, the Resource Server may need current data; never grant access to every resource merely because **`scope=orders:read`** is present.

For example, an access token has **`role=ADMIN`** inside a validly signed payload, yet the role was revoked in the database. If the system must block privileges immediately, it must check current permission status, use appropriate versioning/revocation mechanisms, or explicitly accept the delay window of short-lived tokens. **A claim true at issuance does not guarantee permissions remain true now.**

**`jti`** can support denylists or token tracking; its presence **does not by itself stop attackers from replaying bearer tokens**. If restricting reuse of stolen tokens is required, consider sender-constrained tokens such as DPoP or mTLS where supported, combined with storage controls, HTTPS, and revocation.

## 9. Special Cases: Multiple Audiences, Multiple Issuers, and Wrong Token Types

### 9.1. Audience as a Set

A JWT can express **`aud`** as a string or an array of strings. The API must verify **its own audience is inside the allowed values**; never compare the whole array against a single string rigidly unless constrained. However, if the system requires a **single unique audience** to narrow token blast radius, that is a valid additional constraint in the profile/contract.

~~~json
{
  "iss": "https://auth.example.org",
  "aud": ["orders-api", "reports-api"],
  "sub": "user-42",
  "exp": 1900000800
}
~~~

The payload above only illustrates the **`aud`** field; it is **insufficient** to form an RFC 9068 JWT access token. Having the right audience does not automatically let the Orders API grant all scopes or resources.

### 9.2. Issuers Must Have Trusted Identities

If an application accepts multiple issuers, maintain **separate trust configuration per issuer**, including key set, algorithms, audience/profile, and policy. Never look up a key from another issuer simply because **`kid`** collides. Never accept token-supplied **`jku`/`x5u`** URLs to establish unconfigured trust. When an issuer/key is compromised, the Resource Server must be able to reject affected sources even if old JWKS entries remain cached.

### 9.3. Distinguishing ID Tokens and Access Tokens

Suppose an OIDC ID token has complete **`iss, sub, aud, exp, iat`** and a valid signature intended for client **`orders-web`**. It is **not** a token designed for the Orders API, even with the same issuer and subject. The API must verify **token type** and Resource Server audience; never treat ID token login claims as proof of API access rights.

A claim being mandatory in an ID token does not let an API assume it is mandatory with the exact same meaning in an opaque access token or refresh token.

## 10. Designing a Claim Contract and Test Matrix

Instead of one vague global "required claims" list, write a concise **claim contract** per token type:

| Contract Property | Example for Orders API |
|---|---|
| Accepted token type | OAuth 2.0 JWT access token per RFC 9068 |
| Trusted issuer | **`https://auth.example.org`** |
| Target audience | **`orders-api`** |
| Header / algorithms | Token type and algorithms matching profile; keys from trusted issuer |
| Profile-required claims | **`iss, exp, aud, sub, client_id, iat, jti`** |
| Optional or conditional claims | **`nbf`** if present; **`scope`** if issued and required by endpoint; entitlements per policy |
| Authorization conditions | Exact scope per action, tenant/ownership rights, and resource state |
| Revocation and freshness | Expiration policy, key/issuer revocation, live entitlement check when needed |
| Data excluded from claims | Passwords, refresh tokens, secrets, unrelated sensitive data |

**Recommended test cases**:

| Input | Expected Outcome |
|---|---|
| Valid signature, all required claims, right `iss`/`aud`/`exp`, sufficient scope and resource rights | **Permit** |
| Valid signature, missing **`aud`** under RFC 9068 | **Reject token** |
| Missing **`scope`** when endpoint requires **`orders:read`** | **Deny authorization** unless an equivalent permission mechanism exists |
| Token with **`nbf`** in the future | **Reject token** |
| Token with wrong-type or expired **`exp`** | **Reject token** |
| Token with wrong **`iss`** or **`aud`** | **Reject token** |
| Valid client ID token sent to Orders API | **Reject token** |
| Sufficient scope, yet order belongs to another tenant | **Deny authorization** |
| Unexpired token after membership was revoked | **Deny** if policy requires current permissions |
| Opaque token introspection returns HTTP 200, **`active=false`** | **Reject token** |
| Introspection returns **`active=true`** without contracted audience proof | **Reject** or apply a clearly defined trusted binding mechanism |

When writing tests, assert **HTTP outcomes and absence of side effects**, not just boolean helpers. Testing stale permissions, wrong tenants, business state changes, and wrong token types catches far more bugs than testing signatures alone.

## 11. Self-Assessment Questions

**1. Does RFC 7519 require every JWT to contain `iss`, `sub`, `aud`, `exp`, and `iat`?** No. Those are registered claims, yet whether they are required depends on the profile or application using the JWT.

**2. For an RFC 9068-compliant JWT access token, can `jti` be omitted because base JWT considers it optional?** No. The access token profile imposes its own requirements, including `jti`; the verifier must enforce the agreed profile.

**3. What is the core required claim group of an OIDC ID token?** `iss`, `sub`, `aud`, `exp`, `iat`. Claims like `nonce`/`auth_time` can become required when corresponding conditions occur.

**4. Introspection returns HTTP 200 and `active=false`: may the Resource Server allow access?** No. An HTTP success status from the endpoint does not mean the token is active.

**5. If `scope` is not a mandatory claim in every JWT, can an API allow calling an endpoint when a token lacks `scope`?** Not automatically. Endpoint policy must have sufficient proof of permission; if `orders:read` is required and evidence is missing, deny.

**6. Does a JWT with `role=ADMIN` and a valid signature guarantee the user still has `ADMIN` rights?** No. Roles inside a token reflect issuance time and can go stale; current permissions may require additional checks.

**7. If an optional claim appears with the wrong data type, should it be ignored and processing continue?** Not by default. Apply standard/profile rules and verifier policy; wrong types or contradictory data can invalidate the token.

**Key takeaway:** There is no single required-claim list for all tokens. **RFC 7519, RFC 9068, OIDC, introspection, and Resource Server policy establish distinct contracts.** First identify the token type and profile, then verify all required claims, validate optional claims when present, check issuer/audience/timestamps, and finally evaluate scope and resource permissions. A well-formatted token lacking proof for the action must still be rejected.
