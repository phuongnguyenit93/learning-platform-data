# Audience Validation

## 1. Why Must Audience Be Validated?

Suppose a system has three APIs: **Orders API**, **Payments API**, and **Reports API**. All three trust the authorization server `https://auth.example.com`. A client is issued an access token to view orders. An attacker or a misconfigured client sends that token to the Payments API:

```http
GET /payments/42 HTTP/1.1
Host: payments-api.example.com
Authorization: Bearer <access_token_danh_cho_orders>
```

The Payments API verifies the signature, `iss`, and `exp` and finds them all valid. **Even so, that is not enough**: the token may be validly issued yet **not intended for the Payments API**. If the API skips the intended-recipient condition, it can mistakenly accept a token belonging to another service.

**Audience validation** is the step where the resource server checks that the token was issued **for that exact resource server or an authorized group of resources**. In JWT, audience is typically represented by the `aud` claim. For opaque tokens, audience can come from introspection metadata or a resource-binding contract guaranteed by the authorization server.

> **Security rule:** A token with a valid signature, valid issuer, and unexpired lifetime must still be **rejected** if it does not prove that it is intended for the current resource server under the applicable profile.

This lesson belongs to the **Audience** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The topic is **validating audience in practice**, covering claim verification, service configuration, handling JWT/opaque access tokens, OAuth 2.0/OIDC, gateways, token exchange, and testing. Audience is one layer in the trust system and token lifecycle; it does not replace checking `scope`, data-level permissions, revocation state, or defenses against token theft/replay.

## 2. Audience Is an Identifier, Not Necessarily a URL to Call

**Audience** represents one or more **intended recipients** of a token. In JWT (RFC 7519), the `aud` claim can be:

- A **string** value when there is one audience.
- An **array of strings** when there are multiple audiences.

Example JWT access token payload (unsigned):

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "iat": 1900000000,
  "exp": 1900000900,
  "scope": "orders:read"
}
```

This is illustrative data. The `aud` value indicates the token targets the Orders API; it does **not** mean the resource server must make an HTTP request to that URL. Systems can use a URI identifier, a logical resource URI, or a standardized name agreed upon in the contract between the authorization server (AS) and resource server (RS).

For example, a system might use:

```text
orders-api
urn:example:api:orders
https://orders-api.example.com
```

These three strings are **not automatically equivalent**. They are simply three naming conventions. The AS and Orders API must agree on the **exact value** to be issued and accepted.

### 2.1. Six Questions to Keep Separate

| Claim or Condition | Question | Example | Why Can It Not Replace Audience? |
| --- | --- | --- | --- |
| `iss` | Who issued the token? | `https://auth.example.com` | One issuer can issue tokens for many APIs |
| `aud` | Which recipient is the token for? | `https://orders-api.example.com` | This is the condition being checked |
| `scope` | Which permission scopes were granted to the token? | `orders:read` | Permission names do not guarantee the token is for this API |
| `sub` | Which subject is the token about? | `user-123` | The same subject has tokens for multiple APIs |
| `exp` / `nbf` | Is the token within its validity window? | Unix timestamp | An unexpired token can still have the wrong audience |
| Resource permission | Is the subject allowed to view order 42? | Tenant, owner, ACL | A token for the right API may still be forbidden from viewing a specific order |

Do not infer "the token has `orders:read`, so it must be for the Orders API." Scope names may be issued under separate contracts, may collide across APIs, or are insufficient to identify the intended recipient.

## 3. Rules for Validating `aud` in JWT

According to RFC 7519, `aud` is a registered claim name. **General JWTs do not require every JWT to have `aud`**, but the **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)** requires this claim, and resource servers under that profile must verify that audience contains their own identifier.

For APIs using a profile that requires audience, the validator should **fail closed** if `aud` is missing, has the wrong type, is empty, or does not match. Do not guess audience from route names, the `Host` header, or `scope` names.

### 3.1. Exact String Matching

Suppose the Orders API configuration is:

```yaml
trusted_issuer: "https://auth.example.com"
expected_audience: "https://orders-api.example.com"
token_profile: "oauth2-jwt-access-token"
```

Cases:

| `aud` in Access Token | Passes Audience Check? | Reason |
| --- | --- | --- |
| `"https://orders-api.example.com"` | **Yes** | Exact match to configured identifier |
| `"https://payments-api.example.com"` | **No** | Token intended for a different API |
| `"https://orders-api.example.com/"` | **No** | Adding a trailing `/` creates a different string |
| `"HTTPS://orders-api.example.com"` | **No** | No automatic case normalization |
| `"https://orders-api.example.com/v2"` | **No** | A different path is not automatically the same audience |
| `"https://orders-api.example.com.evil.invalid"` | **No** | Only matches prefix, not exact equality |
| `"orders-api"` | **No** unless configured as allowed | Logical name is not automatically synonymous with URI |
| No `aud` | **No** under profiles requiring audience | No proof the token is intended for the API |

Following JWT's `StringOrURI` semantics, comparison typically uses **exact string equality, case-sensitive, with no default URI normalization**. Do not use `startsWith`, `endsWith`, `contains`, domain suffix matching, or custom wildcards.

### 3.2. Matching Against an Audience Array

A JWT can specify multiple recipients:

```json
{
  "iss": "https://auth.example.com",
  "aud": [
    "https://orders-api.example.com",
    "https://reports-api.example.com"
  ],
  "scope": "orders:read reports:read",
  "exp": 1900000900
}
```

The Orders API is allowed to **pass the audience step** if a string element in the array is **exactly equal** to the configured audience. Other conditions must still be verified.

| `aud` Value | Result at Orders API |
| --- | --- |
| Exact string `"https://orders-api.example.com"` | Passes audience check |
| Array containing this exact string | Passes audience check |
| Array containing only Payments and Reports | Reject |
| Empty array `[]` | Reject |
| Array with numbers, objects, or `null` elements | Reject under strict validator/profile |
| `null`, `42`, object | Reject |
| Array with a value starting like the audience but not equal | Reject |

Do not assume that **multi-audience is the best choice**. The more APIs accept the same access token, the larger the blast radius if the token is leaked. Only issue multi-audience tokens if business needs and trust policies explicitly allow it.

### 3.3. Avoiding Type Coercion and Implicit Normalization Bugs

Some libraries expose the parsed audience as `List<String>` even when the original JWT contained a string. The library representation is an implementation detail; the validator must still ensure **the input token is parsed strictly per the profile**.

Error-prone operations:

- Accepting `aud: 123` by converting the number to the string `"123"`.
- Joining the audience array into a string and calling `contains("orders")`.
- Lowercasing audience URIs before matching.
- Treating `https://api.example.com` and `https://api.example.com/` as equivalent without an explicit rule.
- Relying on a `.example.com` suffix to accept all internal services.
- Ignoring duplicate JSON claim names such as two `aud` keys with different values without a consistent parser policy.

**Verify format and cryptographic validity before using claims for security decisions.** If parsers handle duplicate claim names inconsistently, components may interpret the token differently; use a JWT/profile-compliant library with clear policies.

## 4. Where Does Audience Validation Fit in the Authentication Flow?

A resource server receiving an access token must check all conditions under the token contract.

```mermaid
flowchart TD
    A["Client sends access token"] --> B{"Valid request syntax and scheme?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C{"Valid JWT signature / opaque status?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Valid iss and token type?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Does aud contain exact API audience?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Are exp, nbf, and status valid?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Sufficient scope/permissions for action?"}
    G -- "No" --> Y["Reject due to insufficient permissions"]
    G -- "Yes" --> H{"Authorized on specific resource?"}
    H -- "No" --> Y
    H -- "Yes" --> Z["Allow"]
```

The diagram illustrates the **required conditions**, not a mandatory function-call order across every library. A JWT library might check expiration and issuer inside the same function as signature verification. What is mandatory is **never using unverified claims** to make access-granting decisions.

Conceptual flow for a **signed JWT access token**:

1. Extract the token string from the configured HTTP authentication scheme location, typically `Authorization: Bearer`.
2. Parse according to a safe profile: enforce size limits, valid structure, and valid token type; reject disallowed algorithms.
3. Verify the signature with the **trusted issuer's keys** from protected configuration/JWKS; do not arbitrarily trust a key URL supplied by the token itself.
4. Check that `iss` belongs to the issuer configured for the API.
5. Check that `aud` matches the accepted audience or audience set **per server configuration**.
6. Check `exp`, `nbf`, and required profile/claims; check revocation state if required by the architecture.
7. Check `scope` or permission claims appropriately, then check **permissions on the specific resource**.

For JWT access tokens under RFC 9068, rules regarding `typ`, issuer, audience, and required claims must follow the profile. Do not accept an arbitrary JWT merely because the library reports a valid signature.

## 5. Example of Handling Audience in Java

The following Java snippet only illustrates **claim value checking after the token has been verified by a security library**. It is not a complete JWT verifier and does not replace signature, issuer, or expiration verification.

```java
import java.util.List;

public final class AudienceValidator {
    private AudienceValidator() {
    }

    // aud is the parsed value from a library-verified JWT.
    // expectedAudience comes from trusted server configuration.
    public static boolean containsExpectedAudience(
            Object aud,
            String expectedAudience
    ) {
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException(
                    "Expected audience must be configured"
            );
        }

        if (aud instanceof String value) {
            return expectedAudience.equals(value);
        }

        if (aud instanceof List<?> values) {
            if (values.isEmpty()) {
                return false;
            }

            for (Object value : values) {
                // Fail closed: every element must be a properly typed string.
                if (!(value instanceof String)) {
                    return false;
                }
            }

            return values.contains(expectedAudience);
        }

        return false; // missing aud, null, or wrong type
    }
}
```

Example of calling the validator in the business layer after using a **JWT decoder configured with cryptographic verification**:

```java
Object verifiedAudClaim = verifiedClaims.get("aud");

if (!AudienceValidator.containsExpectedAudience(
        verifiedAudClaim,
        configuredOrdersApiAudience
)) {
    throw new InvalidAccessTokenException("invalid_token");
}

// Only then proceed to scope and data-level authorization steps.
// This is illustrative: verifiedClaims is assumed already verified.
```

Note: some SDKs provide standard validator functions integrated directly with `JwtDecoder`/middleware. Prefer **configuring built-in validators** rather than copying illustrative snippets into production. The application must ensure the library enforces all checks required by the profile, including signature, algorithm, issuer, expiration, and token type.

**Do not take `expectedAudience` from query parameters, request body, or client-supplied headers**. The API must know the audience it serves from trusted configuration. If intentionally implementing multiple audiences, use an **explicit allowlist** tied to the exact route/resource and avoid wildcard expansion.

### 5.1. Common Mistakes in Validation Code

**Wrong — checking by prefix:**

```java
// DO NOT use for audience validation:
boolean accepted = audString.startsWith("https://orders-api.example.com");
```

Tokens with audience `https://orders-api.example.com.evil.invalid` or `https://orders-api.example.com/other` can bypass this faulty check.

**Right — matching the defined string:**

```java
boolean accepted = "https://orders-api.example.com".equals(audString);
```

This exact-match step applies only to the **string-typed `aud` case**. When receiving an audience array, each string element must be checked exactly as in the illustrated method.

## 6. Audience Validation with Opaque Access Tokens

Opaque tokens normally do not expose `aud` directly to the resource server. Instead of guessing or decoding, the API validates the token via an **authoritative source** such as OAuth 2.0 Token Introspection (RFC 7662).

Illustrative introspection response example:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "exp": 1900000900
}
```

The resource server must still determine:

- Did the response come from a **trusted introspection endpoint**, over a protected channel with appropriate resource server authentication?
- Does `active` confirm the token is active per contract?
- Does `aud` metadata or an **equivalent audience binding** prove the token is intended for the current API?
- Is the token still valid with respect to expiration, subject/client, scope, and other constraints?
- Is introspection data cached too long relative to token revocation requirements?

**`active: true` does not mean "valid at every API."** That value must be interpreted in the context of the specific authorization server and resource server. If the API's contract requires `aud` and the response carries no equivalent trusted binding, the API must reject per policy rather than defaulting to treating it as a multi-purpose token.

Some ASs may **scope introspection by the resource server's identity** and only return active status for tokens the caller is authorized to use. In that case, audience binding may be enforced by the AS rather than a direct `aud` field. The prerequisite is that the deployment contract is explicit, tested, and cannot be spoofed by the client.

### Where Do JWT and Opaque Tokens Differ?

| Aspect | Signed JWT Access Token | Opaque Access Token |
| --- | --- | --- |
| How audience is identified | Typically from the verified `aud` claim | From introspection/metadata or confirmation scoped to the resource server |
| Network dependency during verification | Can be verified locally | Typically requires lookup or introspection |
| Risk if audience check is skipped | Token valid for API A is accepted at API B | Similar if introspection is not bound to the API |
| Revocation | May require denylist/additional state | Can be reflected via centralized source, subject to cache |
| Takeaway | Verify both signature and audience | Verify both `active` and audience/equivalent binding |

Audience validation is a **security requirement**, not an operation exclusive to JWTs.

## 7. OAuth 2.0: Issuing Tokens for the Right Resource Server

In OAuth 2.0, clients obtain an **access token** to access protected resources. One authorization server can issue tokens for many resource servers. Therefore, **issuance with proper audience binding** and **accurate validation at the API** are two ends of the same contract.

### 7.1. Resource Indicators (RFC 8707)

RFC 8707 defines the `resource` parameter so clients can indicate the intended resource to receive the token. Example in a token request (showing only relevant parameters):

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Forders-api.example.com&scope=orders%3Aread
```

The authorization server must authenticate the client per its rules and evaluate policy before deciding whether to issue an access token for the proposed resource. **Sending `resource` does not give the client the right to choose `aud` arbitrarily**.

RFC 8707 does not force every authorization server to use the same audience representation inside tokens; the system must agree on the mapping per profile. Providers that do not support the `resource` parameter may use other audience configuration mechanisms. Do not assume a token is bound merely because the client sent a parameter that the AS ignored.

### 7.2. Protection Needed at Both Issuance and Verification

A conceptually sound flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant O as Orders API
    participant P as Payments API
    C->>AS: Request access token for Orders API
    AS->>AS: Verify client, grant, resource, scope
    AS-->>C: Access token with audience=Orders
    C->>O: Call API with token
    O->>O: Verify token and aud=Orders
    O-->>C: Return data if authorized
    C->>P: Try presenting Orders token at Payments
    P->>P: Verify aud does not contain Payments
    P-->>C: Reject
```

If the AS accidentally issues a token for overly broad audiences, exact checking at the resource server only catches cases where the audience **does not contain** the current API. If a token intentionally contains multiple audiences, those APIs may accept the token; hence **a least-privilege audience issuance policy** is critical.

## 8. OIDC: ID Token Audience Differs from Access Token

A dangerous design mistake is using the same validator for both **ID tokens** and **access tokens**.

In **OpenID Connect (OIDC)**:

- An **ID token** provides authentication result information to an OIDC client. The ID token's audience must include the recipient's **client ID** per OIDC.
- An **access token** serves a resource server and must be validated against the audience/profile accepted by the resource server.

Example ID token payload:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "web-portal-client",
  "exp": 1900000900
}
```

The Orders API with audience `https://orders-api.example.com` **must not** accept this ID token as API authentication credentials. The ID token may carry a signature from the same issuer, yet it targets the **OIDC client**, not the Orders API.

### 8.1. `azp` in OIDC

An ID token with multiple audiences may involve the `azp` (*authorized party*) claim per OIDC rules. The OIDC client must perform audience and `azp` verification according to protocol requirements.

However, `azp` **does not replace `aud`** and does not turn an ID token into an access token. Do not use `azp`, `client_id`, or `sub` to "infer" an access token's audience at an API unless the profile defines such a mechanism.

### 8.2. Cross-JWT Confusion

A system may use JWTs for access tokens, ID tokens, logout tokens, or other assertions. If every place only checks signatures against a key set and ignores **exact token type, issuer, audience, and profile**, a JWT valid for one purpose can be misinterpreted for another.

Therefore, a resource server needs a validator **dedicated to access tokens**, following its profile. For JWT access tokens under RFC 9068, enforce the profile's format rules and required fields combined with audience checks.

## 9. Multi-Audience, Gateways, and API-to-API Calls

### 9.1. Multi-Audience Must Be Intentional

Suppose the AS issues:

```json
{
  "iss": "https://auth.example.com",
  "aud": [
    "https://orders-api.example.com",
    "https://payments-api.example.com"
  ],
  "scope": "orders:read payments:read",
  "exp": 1900000900
}
```

Both Orders API and Payments API can **pass the audience step**. But if the token is stolen, an attacker can try presenting it at **both APIs** unless other defenses stop it.

When designing, ask:

- Is a single token usable at two resource servers genuinely necessary?
- Do these APIs share the same trust domain and sensitivity level?
- Does each API enforce its own **scope and data-level permissions**?
- During an incident, can access be revoked or impact mitigated in both places?
- Can **separate tokens per resource** be issued instead of multi-audience?

### 9.2. API Gateway

A gateway can validate tokens before forwarding requests to multiple backends. This is a common place for **audience boundary confusion** to appear.

Example:

```text
Client -> Gateway -> Orders Service
                  -> Payments Service
```

Two models must be distinguished:

1. **The gateway is the sole security enforcement point for a clearly designed group of resources**. Backends are reachable only from the trusted gateway/mesh, receive authentication context over a protected channel, and do not accept forged headers directly from the Internet.
2. **Each backend is an independent resource server.** Each backend must verify the appropriate access token/audience itself or receive verifiable authorization proof created at a trusted boundary.

Do not configure a gateway to accept **every token from the same issuer** and route it to any backend. Both the gateway and backends must agree on the **audience corresponding to each route/resource**.

If a backend endpoint can be called directly without going through the gateway, checking only at the gateway is insufficient. If an API receives context from the gateway via headers, strip corresponding headers sent by external clients and protect the internal channel.

### 9.3. Service-to-Service and Token Exchange

Orders API receives an access token with `aud=Orders` and wants to call Payments API. The original token does not automatically become a token for Payments. **Payments must reject it if it lacks the matching audience**.

Appropriate options may include:

- Orders API uses a **separate access token for Payments API** representing Orders API's own workload.
- If user context must be preserved, use an **on-behalf-of/token exchange** mechanism supported by the AS, such as OAuth 2.0 Token Exchange (RFC 8693), to issue a downstream token with the right audience and permissions.
- The system applies a clearly designed internal authorization model that protects forwarded proofs and prevents privilege escalation.

**Do not** let Orders API edit the JWT payload itself and sign it with its own application key as a Payments token, unless Orders API is genuinely an issuer trusted by Payments under a documented, dedicated design. Distinguish issuer responsibilities from client/resource server responsibilities.

### 9.4. Multiple Environments and Tenants

`dev`, `staging`, and `prod` environments should have sufficiently distinct issuer, key, client, and audience boundaries so tokens from weaker environments are never accepted in production.

Audience also does not automatically replace **tenant isolation**. A token valid for Billing API must still be rejected if the subject lacks permission on the accessed tenant's invoice, even if the token contains `tenant_id`. Tenant, resource, and action must be checked under current policy.

## 10. Security Rules for Audience Configuration

Audience validation fails more often due to **configuration** than complex string-comparison functions.

### 10.1. Secure Configuration

A conceptual configuration template:

```yaml
security:
  token_validation:
    expected_token_type: "access_token"
    trusted_issuer: "https://auth.example.com"
    expected_audience: "urn:example:orders-api"
    allowed_signature_algorithms:
      - "RS256"
    key_source: "https://auth.example.com/.well-known/jwks.json"
```

**Explanation:**

- `trusted_issuer` must be a **configured trusted issuer**; never infer it from an unverified token.
- `expected_audience` is the **API's identifier** determined by deployment/policy.
- `allowed_signature_algorithms` and `key_source` must be tied to the trusted issuer and profile; do not accept `alg:none` or arbitrary key sources from headers.
- Configuration may require multiple issuers/keys or multiple audiences if the contract genuinely requires them, but each issuer–audience–resource relationship must be clearly defined.
- Example values must be replaced with real config; this is **not** a drop-in configuration file for a specific framework.

### 10.2. Changing Audience During System Migrations

Suppose a system migrates an identifier from `orders-api` to `urn:example:orders-api`. The transition needs an explicit policy, for example:

1. Identify which issuers/profiles are issuing the old and new audiences.
2. Update the AS to issue tokens with the new identifier and proper permissions.
3. If a transition period is needed, configure a **finite allowlist** of old/new audiences for that **exact API**, while setting a cutoff date for the old audience.
4. Test that no other service accidentally accepts the token.
5. Once old tokens expire or are revoked, remove the old audience.

Do not solve migration with `startsWith("orders")` or `aud="*"`. Overly permissive configurations can create long-lived, hard-to-detect vulnerabilities.

### 10.3. Configuration Synchronization and Observability

In a multi-node system, some instances might accept the old audience while other nodes only accept the new audience. This leads to intermittent errors or unintended trust windows. Track **configuration versions**, roll out in a controlled manner, and test across all relevant gateways/backends.

When logging audience failures, keep diagnostic details in **access-controlled internal channels** and never log raw access tokens. To the client, a standard `invalid_token` response is usually sufficient; there is no need to disclose the list of accepted audiences.

## 11. Error Handling When Audience Mismatches

In a resource server using OAuth 2.0 Bearer tokens, a wrong-audience token should be treated as an **invalid access token for the current resource**, typically returning HTTP `401 Unauthorized` with an appropriate challenge per RFC 6750.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_token","message":"Invalid credentials."}
```

This response lets clients handle protocol flow without exposing unnecessary security metadata.

Comparison of error types:

| Condition | Common Appropriate HTTP Code | Meaning |
| --- | --- | --- |
| Missing token; invalid signature, expired, wrong issuer/audience | **401 Unauthorized** | Can use `WWW-Authenticate: Bearer` with `invalid_token` |
| Valid token for RS but lacking `scope` for action | **403 Forbidden** | Can use `insufficient_scope` with required scope info per policy |
| Sufficient `aud` and `scope` but record belongs to another tenant | **403** or **404** per policy | 404 can hide resource existence |
| Unable to reach introspection service | **Deny access**; appropriate `5xx` code | Cannot verify due to dependency failure |

Do not return `403` simply because of an audience mismatch and describe it as "user lacks permission": an audience failure is **a token sent to the wrong recipient**, a token validation violation.

If using DPoP or mTLS sender-constrained access tokens, the resource server must also verify **key proof of possession**. A valid proof does not make a wrong-audience token valid; a right-audience token also does not compensate for a mismatched key proof.

## 12. Common Mistakes When Coding Audience Validation

| Mistake | Why Is It Dangerous? | Fix |
| --- | --- | --- |
| Checking only signature and `exp` | Tokens for other APIs can still pass the validator | Always check issuer and audience per profile |
| Same issuer means accept everything | One AS serves many APIs | Bind both issuer **and** API-specific audience |
| Checking `aud` with `contains` on a string | Confuses strings sharing prefixes/suffixes | Exact matching |
| Accepting empty/missing `aud` | Fails to prove token targets current API | Reject in profiles requiring audience |
| Inferring audience from request host | Request `Host`/routing can be manipulated or mismatch identifier | Use trusted configured audience |
| Letting client send `expected_audience` | Client lowers validation bar itself | Never accept policy from request |
| Accepting ID tokens as access tokens | Confuses tokens whose `aud` is client ID | Separate validators per token type/profile |
| Ignoring `aud` type, coercing object/number to string | Different parsers may interpret differently | Enforce valid type, fail closed |
| Using wildcard across internal domains | Cross-service tokens get misused | Allowlist specific resource identities |
| Opaque introspection checking only `active` | Active does not prove token is for current API | Check metadata/resource server binding |
| Accepting multi-audience for convenience | Expands where leaked tokens can operate | Restrict audience at token issuance |
| Gateway checks but backend has separate public route | Control point can be bypassed | Enforce at real boundaries, block gateway bypasses |
| Valid audience so skip authorization | Accesses other users' data in same API | Check scope, tenant, and record permissions |
| Decoding JWT without verification and reading `aud` | Attackers forge claims | Only trust verified claims/metadata |
| Leaving old audience after migration | Extends acceptance scope unintendedly | Set compatibility deadline and remove |

## 13. Audience Validation Test Matrix

Assumptions for **Orders API**:

```yaml
trusted_issuer: "https://auth.example.com"
expected_audience: "urn:example:orders-api"
required_scope_for_read: "orders:read"
```

Tokens in the cases below are assumed to have valid signatures/expiration **unless stated otherwise**. "Passes audience check" does not mean the request is authorized to access data.

| Test Case | Expected Result | What It Verifies |
| --- | --- | --- |
| `aud = "urn:example:orders-api"` | Passes audience | Exact string match |
| `aud = ["urn:example:orders-api", "urn:example:reports-api"]` | Passes audience | Correct array handling |
| `aud = "urn:example:payments-api"` | Reject | Token belongs to another API |
| `aud = "urn:example:orders-api-v2"` | Reject | No prefix matching |
| `aud = "URN:example:orders-api"` | Reject | No automatic case folding |
| `aud = []` | Reject | Empty array |
| Missing `aud` claim | Reject per profile | Required claim for access token per contract |
| `aud = 123` or object | Reject | Wrong type |
| `aud = ["urn:example:orders-api", 123]` | Reject with strict parser | Malformed array types |
| Valid `aud`, wrong `iss` | Reject | Audience does not replace issuer |
| Valid `aud`, bad signature/expired | Reject | Entire token must be valid |
| Valid `aud`, missing `orders:read` | Deny operation | Scope is a separate check |
| Valid `aud`, valid scope, different tenant | Deny operation | Resource-level permissions still needed |
| ID token from same AS, `aud` is client ID | Reject | Reject wrong token type |
| Opaque token `active=true` but different resource | Reject | Introspection must bind audience |
| Valid DPoP proof but wrong token audience | Reject | PoP does not replace audience |
| Replay same token at another API | Other API must reject if not in audience | Prevent cross-service token replay |
| Gateway accepts but backend is not target audience | Reject or protect per proven gateway contract | Verify real boundary |
| Audience config change during rollout | Exact temporary allowlist, then remove old value | Avoid permanently widened migration |

In addition to unit tests for the `aud` matching function, **integration tests** with the AS, middleware, introspection, gateway, and backend are needed. A Java validator returning `true` does not prove safety if protected routes do not invoke that validator.

### 13.1. Example of Meaningful Testing

Two-API test scenario:

1. Issue **Token A** for Orders API with `scope=orders:read`.
2. Call Orders API with A and verify a valid request proceeds through permission checks.
3. Call Payments API with **the same Token A** and verify rejection due to audience.
4. Issue **Token B** for Payments API and verify Orders API rejects B.
5. Inspect responses, secret-redacted logs, and gateway paths to ensure neither API logs or accepts raw tokens for the wrong purpose.

Do not use production access tokens in tests, screenshots, logs, or issue trackers. Error responses must not reveal keys, sensitive claims, or full tokens.

## 14. Checklist When Reviewing Configuration and Code

1. **Resource identifier:** Which exact audience represents the API? Who manages it, and under what policy does the AS issue it?
2. **Token type separation:** Does the validator accept only profile-compliant access tokens, separating ID tokens and refresh tokens?
3. **Issuer/keys:** Does the API use trusted configured issuer and key sources?
4. **Matching:** Are strings/arrays handled with strict types, exact equality, and no arbitrary normalization?
5. **Missing/wrong type:** Does the API fail closed when `aud` is insufficient or violates the profile?
6. **Opaque tokens:** Does introspection provide or enforce trusted resource binding?
7. **Multiple audiences:** Is there an approved need, least-privilege scope, and aligned revocation policy?
8. **Gateway/backend:** Do all access paths verify audience or rely on genuinely trustworthy internal assertions?
9. **Service-to-service:** Do downstream tokens have appropriate audience, subject/actor, and scopes, without arbitrary token forwarding?
10. **Authorization:** After audience, are scope, tenant, role, and record permissions checked against current state?
11. **Operations:** Do audience changes have rollouts, compatibility deadlines, config monitoring, and cross-service tests?
12. **Incident response:** If a bearer token leaks, which audiences could accept it? Are TTLs, revocation, and sender-constraining in place when needed?

**Conclusion:** Audience validation determines **which resource server is permitted to receive and accept a token**. The `aud` structure can be a string or array, but matching must rely on **trusted configured identifiers, exactness, and profile compliance**. JWTs require cryptographic and claim verification; opaque tokens require an authoritative source with audience binding. In OAuth 2.0/OIDC, access tokens and ID tokens have **different recipients**. Enforcing audience properly at each boundary—alongside issuer, token type, scope, data permissions, lifecycle, and replay defenses—prevents valid tokens from being used at the **wrong service**.

## Standard Reference Documents

- **RFC 7519 — JSON Web Token (JWT):** defines the `aud` claim, string/array types, and `StringOrURI` comparison rules.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and validation rules for JWT access tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** how to request access tokens for an intended resource.
- **RFC 8725 — JSON Web Token Best Current Practices:** recommendations on token type separation, issuer/audience validation, and preventing JWT confusion.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `aud` metadata, and trust context for opaque tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer challenges, `invalid_token`, and `insufficient_scope`.
- **RFC 8693 — OAuth 2.0 Token Exchange:** exchanging tokens in service flows and binding target resources.
- **OpenID Connect Core:** audience and validation of ID tokens for OIDC clients.
