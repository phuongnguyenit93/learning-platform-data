# Claim name and claim value

Two JWTs can both contain `sub`, `aud`, and `exp` fields yet carry vastly different meanings or security levels if the **claim name** or the **claim type and value** are misunderstood. For example, `"tenant_id": "42"` differs from `"tenant_id": 42` in JSON type; `"scope": "invoice:read"` differs from `"scope": "invoice:read:any"` in permissions; `"aud": "invoice-api"` differs from `"aud": "profile-api"` in intended recipient. An API that ignores these distinctions may accept the wrong token or grant improper permissions.

In the **Token format** chapter of the **Security Token Security Fundamentals** module, the goal is to understand the two smallest units of token data:

- **Claim name**: property name used as a key in the claims set, such as `iss`, `sub`, `aud`, `scope`.
- **Claim value**: value bound to that name, carrying a **data type and semantics** that the token issuer and recipient must agree upon.

This is the foundation for distinguishing JWTs from opaque tokens, interpreting access tokens or ID tokens for their proper purpose, verifying issuer/audience/scope, identifying the represented principal, and building token revocation and abuse-prevention policies. **Claims can only serve as trusted inputs for security decisions after the token's origin and validity have been verified.**

## 1. What is a claim in a JWT structure?

Under the JSON Web Token (JWT) model, a **JWT Claims Set** is a JSON object containing **name → value** pairs. Example payload of an *illustrative JWT access token*:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "invoice-api",
  "exp": 1800003600,
  "iat": 1800000000,
  "jti": "token-8f32",
  "client_id": "accounting-web",
  "scope": "invoice:read invoice:write",
  "https://claims.example.test/tenant_id": "tenant-a"
}
~~~

In this example, `iss` is the *claim name*, and `"https://auth.example.test"` is its *claim value*. `exp` has a JSON **number** value; `scope` has a JSON **string** value containing multiple space-delimited scopes. The URI-form custom claim name merely illustrates collision-resistant naming; that URL does not need to be browser-accessible.

A JWT often has three Base64URL-encoded segments separated by dots:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

In **JWS Compact Serialization**, these three parts are **header**, **claims payload**, and **signature**. Not every JWT has three parts: **JWE** uses encryption with a different structure. Fields like `alg`, `kid`, and `typ` reside in the **JOSE header** when used—**they are not payload claim names**. Reading a JWT payload via Base64URL neither verifies the signature nor decrypts secrets; a standard signed JWS payload remains readable.

With an **opaque token**, the client or resource server usually cannot read claims directly from the token string. The API can obtain similar structured information through **token introspection** or a trusted lookup service. Never assume an opaque token necessarily contains JSON or a JWT internally.

## 2. Claim name: names must be meaningful and spelled accurately

A claim name is a **JSON member name string**. In a JWT, names must be **unique within the same Claims Set**. Names are matched by exact string comparison; `sub`, `Sub`, and `SUB` are three distinct keys. Similarly, `tenant_id` and `tenantId` are not automatically synonymous.

### Three groups of claim names in JWT

| Group | Characteristics | Examples |
|---|---|---|
| **Registered Claim Names** | Names registered in the JWT specification; widely used with defined meanings, though not every JWT must include all of them | `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti` |
| **Public Claim Names** | Names used broadly across parties; require registration or a *collision-resistant name* | URI names like `https://claims.example.test/tenant_id` |
| **Private Claim Names** | Names agreed upon by specific collaborating parties; prone to collisions when integrating with other systems | `tenant_id`, `roles`, `department` when custom-defined |

Per RFC 7519, two parties can agree on private names, but when tokens cross multiple issuers, clients, and APIs, short names like `roles` can be interpreted differently. To avoid this, define a clear **claims contract** or use collision-resistant public names. Simply having a URL prefix does not mean a claim was standardized by a standards body or trusted by an API.

### Key registered claims

| Claim name | Meaning per JWT | Expected JSON type | Usage notes |
|---|---|---|---|
| `iss` (*issuer*) | Entity that issued the JWT | **string** (StringOrURI) | Compare against configured trusted issuers |
| `sub` (*subject*) | Principal the JWT refers to | **string** (StringOrURI) | Can be a user or a service/client depending on the token profile |
| `aud` (*audience*) | Intended recipients of the JWT | **string** or **array of strings** | Resource server must find itself in the audience |
| `exp` (*expiration time*) | Expiration deadline | **number** (NumericDate) | Must not be accepted at or after expiration, allowing reasonable leeway if configured |
| `nbf` (*not before*) | Earliest time the JWT becomes valid | **number** (NumericDate) | Reject before this timestamp, aside from defined clock skew |
| `iat` (*issued at*) | Time the JWT was issued | **number** (NumericDate) | Not proof that the user just re-authenticated |
| `jti` (*JWT ID*) | Unique identifier scoped to the issuer/issuance | **string** | Can aid replay detection or revocation lists if the backend maintains state |

Being **registered** does not mean "mandatory in all tokens". Which claims are required depends on the **token profile**, protocol, and resource server contract. For instance, RFC 9068 sets specific rules for **OAuth 2.0 JWT access tokens**; OIDC defines separate rules for **ID tokens**. An API must not infer all requirements of those token types solely from the basic registered claims table.

### Common names do not guarantee common semantics

`scope`, `client_id`, `roles`, `permissions`, or `tenant_id` may appear in an access token, yet are **not equivalent** to the seven core JWT registered claims. `scope` and `client_id` are defined by OAuth profiles/protocols in specific contexts; `roles` or `tenant_id` may simply be custom claims. Some providers emit `scp` as a list of scopes rather than a string `scope`; an API should only consume representations permitted by its **issuer contract**.

## 3. Claim value: JSON has many types, each claim has its own contract

In JWT, values can use JSON types such as string, number, boolean, array, object, or null. **The fact that JSON allows a type does not make that type valid for every claim.** Each claim's standard or contract semantics dictate its allowed types.

| JSON Type | Example | Interpretation |
|---|---|---|
| **String** | `"sub": "user-123"` | A string; `"123"` is still a string, not a number |
| **Number** | `"exp": 1800003600` | Numeric value; for `exp`, `nbf`, `iat` this is a NumericDate |
| **Boolean** | `"email_verified": true` | Logical value; `"true"` is a string of a different type |
| **Array** | `"aud": ["invoice-api", "report-api"]` | List; elements must match the type defined by the claim |
| **Object** | `"act": {"sub": "service-a"}` | Nested object; meaningful only per deployment profile, e.g., token exchange |
| **Null** | `"tenant_id": null` | Key exists without a concrete value; must not be treated as a valid tenant |

A validator should **reject wrong types** rather than silently coercing them. Example:

~~~json
{
  "sub": 123,
  "exp": "1800003600",
  "aud": 42,
  "email_verified": "true"
}
~~~

The JSON above is syntactically valid yet has **wrong value types** for those claims under the applicable specs. A library silently converting `123` to `"123"` or a timestamp string to a number can mask configuration errors and introduce vulnerabilities when services interpret them differently.

### NumericDate: seconds since Unix epoch, not milliseconds

Per JWT, `exp`, `nbf`, and `iat` use **NumericDate**: seconds since 1970-01-01 00:00:00 UTC per the specification's epoch convention; fractional seconds are permitted. In Java, `Instant.now().toEpochMilli()` returns **milliseconds**, while `Instant.now().getEpochSecond()` returns **seconds**.

~~~text
1800000000       -> roughly 1.8 billion seconds since epoch
1800000000000    -> same timeframe scale but in milliseconds
~~~

Writing a millisecond value into `exp` when an API expects NumericDate can make a token appear valid for an absurd duration. Conversely, parsing seconds as milliseconds can make the token appear immediately expired. Always validate data type, units, reasonable bounds, and small, intentional clock skew.

**`iat` is not `auth_time`.** A refresh token can obtain a new access token whose `iat` is very recent even if the user authenticated many hours earlier. In OIDC, `auth_time` carries specific semantics about the authentication event; consuming such info at an API must go through a trusted profile/evidence flow, never by copying an ID token as an access token.

## 4. Claims with multiple representations

### `aud`: a single string or a list of strings

JWT allows audience to be **a single string** or **an array of strings**:

~~~json
{
  "aud": "invoice-api"
}
~~~

~~~json
{
  "aud": ["invoice-api", "report-api"]
}
~~~

Both can be valid forms of the JWT `aud` claim. The Invoice API resource server must accept a token only when its **exact** audience matches and all other checks pass. Never perform substring matching:

~~~text
expectedAudience = "invoice-api"

"invoice-api" in ["invoice-api", "report-api"]  -> valid
"invoice-api" == "invoice-api"                 -> valid
"invoice-api" in ["invoice-api-v2"]            -> invalid
substring("invoice-api-v2", "invoice-api")      -> must not be used
~~~

Issuing tokens for multiple audiences expands the token's blast radius; only grant audiences for resource servers that genuinely need them. Having the same `scope` claim does not make a token intended for another API valid.

### `scope`: a string of permissions, not arbitrarily an array

In the standard OAuth 2.0 JWT access token representation of `scope` under RFC 9068, the value is **a JSON string** of space-delimited scopes:

~~~json
{
  "scope": "invoice:read invoice:write"
}
~~~

If a provider uses:

~~~json
{
  "scp": ["invoice:read", "invoice:write"]
}
~~~

then `scp` is a **different contract**, valid only when agreed upon by both issuer and API. Do not automatically accept arbitrary arrays in `scope` or arbitrary strings in `scp`. More importantly, scopes must be matched as **complete individual tokens**, preventing `invoice:read` from passing merely because it appears inside `invoice:read:any`.

Even when `invoice:read` is present, the API must still check **per-invoice permissions**, business roles/permissions, and tenant boundaries. Scope limits what the token is authorized for, not a blanket license to read every record.

### `sub`: the subject is not always an end user

`sub` means the "subject" of the token. In user-facing flows, it might be `user-123`; in service-to-service or `client_credentials` flows, it can represent a client/service per the AS deployment profile. **Do not identify subject types by guessing string prefixes**, nor assume a token carrying `sub` proves a human user logged in.

When using token exchange, the `act` claim may represent an actor acting on behalf of the subject per RFC 8693. Interpret `act` only when supported by the token profile and issuer; the mere presence of the claim does not grant delegation authority.

### `email_verified` and OIDC identity claims

OIDC includes identity claims such as `name`, `email`, and `email_verified`. `email_verified: true` describes what the OpenID Provider verified under its policy; it **does not prove** the subject holds an admin role or owns application resources. Mutable attributes like email should also not serve as stable subject identifiers when the system provides a proper `sub`.

## 5. Identical-looking names can still represent two different contracts

Suppose an API only allows users in tenant A to view reports. Two different issuers emit:

~~~json
{
  "iss": "https://issuer-a.example.test",
  "sub": "user-7",
  "tenant_id": "tenant-a"
}
~~~

~~~json
{
  "iss": "https://issuer-b.example.test",
  "sub": "user-7",
  "tenant_id": "tenant-a"
}
~~~

Both JSON objects share `sub` and `tenant_id`, yet **cannot automatically be treated as the same subject with the same rights**. `sub` must be scoped to its issuer and profile; an API must accept only configured issuers and verify the authoritative source for `tenant_id`. Never merge users by `sub` alone across multiple issuers; combining **issuer + subject**, alongside controlled identity mapping, is generally appropriate.

A custom name like `role` might also mean "application client role" at one issuer and "user role within a tenant" at another. Before introducing custom claim names, specify who issues them, their source of truth, validity duration, and intended consumers.

### Sample claim contract for a multi-tenant system

| Claim name | Source and intended meaning | Data type | Resource server responsibility |
|---|---|---|---|
| `iss` | Trusted Authorization Server | string | Match exact configured issuer |
| `sub` | Subject identified by the issuer | string | Resolve user/service correctly per profile |
| `aud` | Intended Resource Server | string or array of strings | Verify target API name matches |
| `exp` | Token expiration | NumericDate | Verify still valid; never extend locally |
| `client_id` | OAuth client receiving the token per profile | string | Distinguish client from subject; check client rules when needed |
| `scope` | Permissions granted to the token | string, per RFC 9068 profile | Parse scopes cleanly and verify functional permissions |
| `https://claims.example.test/tenant_id` | Tenant the issuer is authorized to assert | string | Verify actual tenant and current membership when needed |
| `https://claims.example.test/roles` | Roles within a defined business context | array of strings | Check roles within the right tenant; never allow client self-assertion |

This is a **sample contract**, not a requirement that every JWT carry those custom claims. To prevent data exposure, tokens should contain only necessary claims; overly sensitive or rapidly changing data can be retrieved at the API from a trusted internal source.

## 6. Layered claim validation mechanism

Before making authorization decisions, the API must establish a **verified token context**. Never pass an unverified JSON object straight into business logic.

~~~mermaid
flowchart TD
    A["Receive bearer token"] --> B{"Token accepted by API?"}
    B -- "No" --> X["Reject 401"]
    B -- "Yes" --> C["Verify issuer, signature, or introspection"]
    C --> D{"Origin and status valid?"}
    D -- "No" --> X
    D -- "Yes" --> E["Check token type, audience, and timestamps"]
    E --> F{"Required claims have valid types and values?"}
    F -- "No" --> X
    F -- "Yes" --> G["Build principal and verified context"]
    G --> H{"Scope, object permissions, tenant, and policy pass?"}
    H -- "No" --> Y["Reject 403 or 404 per policy"]
    H -- "Yes" --> Z["Allow specific action"]
~~~

Note that the order above describes **steps that must be completed**. With JWT, claims must never be trusted or used to grant access before signature verification, even though libraries may inspect headers/payloads beforehand to select the initial verifier. All trusted algorithms/keys must come from restricted configuration, never arbitrary requests inside the token.

### Claim value validation pseudocode

~~~text
function authorizeReadInvoice(bearer, invoiceId):
    token = verifyAccessToken(
        bearer,
        trustedIssuers = ["https://auth.example.test"],
        expectedAudience = "invoice-api",
        allowedAlgorithms = policy.allowedAlgorithms,
        requiredPurpose = "access"
    )
    if token.invalid:
        return HTTP_401

    claims = token.verifiedClaims

    if not isJsonString(claims["sub"]):
        return HTTP_401
    if not isJsonString(claims["scope"]):
        return HTTP_401
    if not isJsonNumber(claims["exp"]):
        return HTTP_401
    if not validNumericDate(claims["exp"]):
        return HTTP_401

    grantedScopes = parseSpaceDelimitedScope(claims["scope"])
    if not grantedScopes.containsExactly("invoice:read"):
        return HTTP_403

    verifiedTenant = getTenantFromTrustedContract(claims)
    if not isJsonString(verifiedTenant):
        return HTTP_401

    invoice = repository.findWithinTenant(invoiceId, verifiedTenant)
    if invoice == null:
        return HTTP_404
    if not policy.canRead(token.verifiedSubject, token.verifiedClient, invoice):
        return HTTP_403_or_404_by_policy

    return HTTP_200_with_allowed_fields
~~~

`verifyAccessToken`, `validNumericDate`, and `getTenantFromTrustedContract` are **pseudocode**, not standard library APIs. Checking issuer, audience, exp/nbf, signature, or introspection status must occur thoroughly during token verification. Do not rely merely on the `exp` key existing; its value must also be valid and unexpired. If tenant is outside the token contract, the API can resolve tenant/membership from an internal authorization source instead of requiring a claim.

In **Java**, type bugs can arise when mapping JSON into `Map<String, Object>` and casting recklessly. For example, use an explicit validation step:

~~~java
Object tenantValue = verifiedClaims.get("tenant_id");
if (!(tenantValue instanceof String tenantId) || tenantId.isBlank()) {
    throw new InvalidTokenContextException("Invalid tenant claim");
}
// tenantId is now typed as String, yet we must still verify this tenant
// belongs to the authorized scope for the specific resource before allowing access.
~~~

This example uses Java 17 and an illustrative exception class. In real systems, leverage your framework's token validator and issuer contract; do not write your own JWT verification library.

## 7. Formatting bugs that can cause security vulnerabilities

| Bug | Example | Why is it dangerous | Mitigation |
|---|---|---|---|
| **Duplicate claim names** | Two `scope` keys in the same JSON | Different parsers may pick different values, causing conflicting interpretations | Issuers must never produce duplicates; recipients should reject to avoid ambiguity |
| **Wrong data type** | `"exp": "1800003600"` or `"sub": 123` | Arbitrary type coercion can bypass constraints | Validate schema and reject wrong types |
| **Wrong time unit** | Writing milliseconds into `exp` | Token appears valid absurdly long or expires wrongly | Use NumericDate in seconds |
| **Wrong name/case** | `Audience` instead of `aud` | Recipient misses required claim or misreads it | Use exact contracted names; do not auto-correct spelling |
| **Approximate matching** | Substring match on `aud` or `scope` | Accepts unintended audience/scope | Match complete elements and full strings |
| **Trusting unverified claims** | Decoding Base64URL and honoring `roles=ADMIN` | Attacker alters payload and grants self privileges | Verify full origin and integrity before consumption |
| **Conflating multiple issuers** | Two issuers both have `sub=user-7` | Merges accounts across distinct systems | Bind identity to issuer and trusted mapping rules |
| **Confusing ID/access tokens** | Using an OIDC ID token with `email_verified` to call an API | Token is not meant for the resource server and has wrong purpose | Check token profile, audience, and token type |
| **Trusting client-supplied data** | Client sends `tenant_id` in a header | Allows tenant bypass even with a valid token | Verify issuer-guaranteed tenant or internal source |
| **Overstuffed claims** | Putting passwords, secrets, or full profiles in JWT | JWS payload is readable and leaks easily via logs/devices | Minimize claims; keep secrets out of tokens |

Example JSON with duplicate keys:

~~~json
{
  "scope": "invoice:read",
  "scope": "invoice:admin"
}
~~~

RFC 7519 requires claim names in a JWT Claims Set to be **unique** and specifies parser rules on duplicates. For application security, **actively rejecting ambiguous inputs** is far easier to control than depending on whether a parser selects the first or last key—especially when gateways and resource servers may use different libraries.

### Unicode strings and normalization

Because claim names are JSON strings, differences in characters, casing, hyphens, visually similar Unicode characters, or normalization forms produce distinct names. For permission-controlling claims, use **stable, documented names with exact matching**. Never automatically convert `tenantId` to `tenant_id`, fold case, or normalize Unicode using rules absent from the issuance contract.

### Does the `jti` claim prevent replay on its own?

No. `jti` is only a **token identifier**. To detect replay, a system must track used IDs or nonces over a time window, or use **sender-constrained tokens** (like DPoP/mTLS) with matching verification rules. In particular, for bearer access tokens used multiple times within their lifetime, blindly banning every repeat of the same `jti` breaks normal operation; replay defense must be designed per **token type and operation**.

## 8. Hands-on scenario: a misunderstood claim

The Invoice API allows employees to view invoices belonging only to their own tenant. A validly verified access token contains:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["invoice-api", "profile-api"],
  "exp": 1800003600,
  "scope": "invoice:read",
  "https://claims.example.test/tenant_id": "tenant-a"
}
~~~

Request:

~~~http
GET /api/tenants/tenant-b/invoices/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer eyJ...redacted...
~~~

**Step-by-step analysis:**

1. `iss` matches the configured source and the token is verified: claims may be trusted within the **issuance contract**.
2. `aud` is a valid array containing `invoice-api`: the token targets the right recipient.
3. `exp` is a NumericDate and the token is unexpired at processing time: lifetime check passes.
4. `scope` contains `invoice:read`: satisfies **functional permission**, but not yet object-level permission.
5. The trusted tenant claim is **tenant-a**; the URL requests **tenant-b**: the API must **reject** or return 404 per policy. Never let the URL tenant override the authorization context's tenant.
6. Even if the URL is changed to `tenant-a`, the API must still check permissions on **invoice 42** by owner, role, or allowed relationship.

If an attacker adds `"tenant_id": "tenant-b"` to the **request body**, that does not alter the AS-issued claims in the token. If the attacker edits the JWT payload to change the tenant without a valid signing key, token verification must fail.

### Self-check

| Evidence | Acceptable as a valid claim? | Explanation |
|---|---|---|
| `"aud": "invoice-api"` | **Yes**, for JWT type | Still requires issuer, signature, timestamp, purpose, and policy checks |
| `"aud": ["invoice-api", "profile-api"]` | **Yes**, for JWT type | Match audience elements exactly |
| `"aud": "invoice-api-v2"` | **No** if API requires `invoice-api` | Substring matching is prohibited |
| `"exp": "1800003600"` | **No**, for JWT type | NumericDate must be a JSON number |
| `"exp": 1800003600` | **Yes**, for type | Still must verify whether expiration has passed |
| `"scope": "invoice:read:any"` | **Insufficient** for a policy requiring exact `invoice:read` | Scopes are distinct values |
| `"scope": ["invoice:read"]` | **Invalid** if contract uses string `scope` per RFC 9068 | Do not change types arbitrarily |
| `"tenant_id": null` | **Insufficient** as tenant proof | Null is not an authorized tenant |
| `"sub": "user-123"` from an unknown issuer | **Untrusted** | Proper name and type do not substitute for issuer verification |

## 9. Designing and testing a claims contract

When integrating an Authorization Server with multiple APIs, document a **schema contract** for each token type, covering:

1. **Accepted issuer and token type**, e.g., OAuth JWT access token per agreed profile; no ambiguity with ID tokens or refresh tokens.
2. **Exact claim names** (including namespaces), which claims are required, and which are optional.
3. **JSON types and internal structure**, e.g., `aud` as string or array of strings, `exp` as NumericDate, `scope` as string.
4. **Semantics and data source**, e.g., `tenant_id` sourced from AS-managed membership, never client-supplied values.
5. **Matching rules**, covering issuer/audience, scope, role, and tenant; case sensitivity and time units.
6. **Lifecycle and freshness**, especially changed permissions, locked users, revoked tokens, or stolen refresh tokens.
7. **Information minimization**, avoiding sensitive claims prone to leakage; identifying alternative lookup sources when needed.
8. **Error handling paths**, including wrong token type, missing claim, null, wrong type, unknown claim, duplicate names, and invalid data.

For critical APIs, test **both positive and negative cases**:

~~~text
[ ] Token with valid issuer, signature, audience, expiration, and scope
[ ] Token with wrong issuer or forged signature
[ ] Token with valid issuer but aud meant for another API
[ ] aud as string and as array (per contract)
[ ] aud as number/object or array with wrong element types
[ ] exp/nbf/iat with wrong type or wrong unit
[ ] scope with similar-looking value, missing permission, or wrong type
[ ] claim name with altered letter casing
[ ] duplicate claim names in JSON
[ ] tenant, roles, client_id missing/wrong type/off-contract
[ ] Expired token, revoked permissions, locked subject
[ ] ID token or refresh token presented as an access token
[ ] Valid token accessing a resource owned by another user/tenant
~~~

**Takeaway:** A *claim name* identifies which attribute is being discussed; a *claim value* conveys that attribute's value and type. Yet **security meaning** arises only when both are placed inside the **proper token profile, issuer, audience, policy, and validity state**. Verify the token first, validate claim schema and values against the contract, and only then use the verified context for concrete authorization decisions.

### Reference standards

- **RFC 7519 — JSON Web Token (JWT):** JWT Claims Set; registered, public, private names; `aud` types and NumericDate.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** contract for JWT access tokens, including OAuth claims like `client_id` and `scope`.
- **RFC 6749 — OAuth 2.0:** scopes and access authorization framework.
- **RFC 7662 — OAuth 2.0 Token Introspection:** providing token context/state from the Authorization Server over a protected channel.
- **OpenID Connect Core 1.0:** ID token and authentication/identity claims such as `auth_time`, `acr`, `email_verified`.
