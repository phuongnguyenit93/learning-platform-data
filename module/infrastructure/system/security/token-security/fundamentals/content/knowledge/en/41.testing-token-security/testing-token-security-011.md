# Testing Malformed Claims

An access token can be validly signed yet still contain claims of the wrong type, missing required fields, invalid values, or values contradicting the API's policy. For example, `exp` is a string instead of a NumericDate, `aud` points to another service, `scope` is an array violating the profile, or a tenant claim does not match the resource. If a resource server checks only the signature and then trusts every claim, a token can be accepted for the wrong purpose.

The **Testing malformed claims** lesson belongs to the **Testing token security** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content ties into the token trust model and lifecycle: distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; understanding how claims, scopes, and audiences are issued and verified; storage, revocation, and preventing token theft or replay in OAuth 2.0/OIDC.

After this lesson, you will be able to:

- Distinguish structurally malformed tokens, invalid-signature tokens, and semantically invalid claims.
- Build negative test suites for registered claims and custom claims.
- Test data types, required fields, timestamp bounds, audience, scope, and tenant bindings.
- Test JWTs using valid signatures to isolate claim failures from signature failures.
- Test opaque token introspection responses and how the resource server handles missing or wrongly typed data.
- Distinguish token authentication failures (typically 401) from valid tokens lacking permissions (typically 403).
- Ensure parsers, caches, and middleware never turn malformed claims into default privileges.

## 1. What Is a "Malformed Claim"?

A **claim** is a data element inside a JWT payload, or an attribute supplied by the Authorization Server (AS) when introspecting an opaque token. Claims can be registered claims like `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`, or custom claims like `tenant_id`, `roles`, `client_id`, `cnf`.

A claim is considered malformed when it fails to satisfy the syntax, data type, value constraints, or security contract required by the token profile/resource server.

| Error Category | Example | Why Must It Be Rejected? |
|---|---|---|
| **Missing required claim** | No `iss` or `exp` in a profile requiring them | Insufficient data to determine origin or lifetime |
| **Wrong data type** | `exp: "1795509000"` instead of a JSON number | Validator might misinterpret or skip time validation |
| **Wrong shape** | `aud: {"api":"orders"}` instead of string/array of strings | Cannot identify recipient per profile |
| **Invalid value** | `iss: ""`, `aud: []`, `scope: "   "` | Cannot express a valid trust context or permission |
| **Out of bounds** | `exp` too far in the future, `scope` excessively long | May break policy or cause DoS |
| **Semantically wrong** | `aud` does not contain the current API | Token was not intended for this resource server |
| **Conflicting claims** | `tenant_id=tenant-a` yet resource belongs to tenant-b | Risk of cross-tenant access |
| **Ambiguous data** | JSON has duplicate `aud` keys | Different parsers may pick different values |
| **Spoofed claim** | Client sends `X-Role: admin` and middleware treats it as a claim | Data did not originate from a trusted issuer |

Not every claim unused by the API is malformed. A JWT may carry unknown custom claims allowed by the profile. Distinguish **unknown/unused claims** from **required claims that are invalid or violate policy**. For data affecting authentication and authorization, never assign favorable default values when a claim is missing or wrongly typed.

## 2. Separating Three Token Verification Layers

A strong test suite distinguishes structural errors, cryptographic errors, and claim errors:

1. **Token/serialization:** header or payload is not valid Base64URL, wrong segment count, broken JSON, payload is not a JSON object, or signature is missing.
2. **Cryptographic validation:** wrong signature, untrusted key, disallowed algorithm, `kid` absent from issuer's JWKS, or token modified after signing.
3. **Claims and authorization:** token has a valid signature, yet `iss`, `aud`, `exp`, `nbf`, `scope`, `sub`, `client_id`, tenant, or business claims fail profile/policy checks.

Cases to distinguish:

| Fixture | Signature | Claim | Test Objective |
|---|---|---|---|
| JWT altered by one byte after signing | Invalid | May still be syntactically valid | Test signature verification |
| JWT signed with trusted test key, `aud=other-api` | Valid | Wrong audience | Test audience validator |
| Validly signed JWT, `exp` is a string | Valid | Wrong NumericDate type | Test strict claim parser |
| Payload is not JSON, yet JWS signature matches payload bytes | Valid | Cannot parse | Test parser/serialization |
| JWT with valid claims and signature, missing `orders:write` | Valid | Token valid, permission missing | Test authorization (403) |

**To test malformed claims, create the token with a test key trusted by the validator and sign a payload containing the bad claim.** Modifying the payload after signing breaks the signature; such a test only proves signature validation, not that the claim validator rejects invalid data.

For isolated claim parser tests, you can pass claim maps/objects directly to validator unit tests. However, add integration tests running through the real decoder to prove validly signed tokens with bad claims are still blocked.

## 3. Claims to Test

Types and mandatory presence depend on the token profile, such as RFC 9068 JWT access tokens, AS contracts, and API policies. The table below outlines checks commonly needed by resource servers.

| Claim | Typical Type/Condition | Typical Malformed Tests |
|---|---|---|
| `iss` | String, matches trusted issuer exactly | Missing, null, number, empty, lookalike issuer |
| `sub` | String per profile identifying the subject | Missing if profile requires it, null, object, empty |
| `aud` | String or array of strings per JWT; must contain API audience | Number, object, empty array, non-string element, wrong API |
| `exp` | NumericDate as JSON number; expiration time | String, boolean, null, object, invalid NaN/Infinity, expired |
| `nbf` | NumericDate if present; do not use before this time | String, object, too far in the future |
| `iat` | NumericDate per profile; issuance timestamp | String, boolean, unreasonably in the future |
| `jti` | Token identifier string when required by profile/policy | Object, array, empty, or duplicate in anti-replay checks |
| `client_id` | String per access-token profile/AS contract | Missing, number, empty, disallowed client |
| `scope` | Typically space-delimited scope string per profile | Array/object, overly long string, malformed elements, abnormal whitespace |
| `tenant_id` | Custom claim; typically canonical string per contract | Missing, null, array, disallowed tenant or mismatch |
| `cnf` | Object per sender-constrained token profile | Malformed key/certificate thumbprint structure, missing required fields |

Do not mechanically apply every "typical" column to all token types. For instance, OIDC ID tokens and access tokens have different profiles, audiences, and purposes. A resource server must explicitly **accept only matching access tokens**, rejecting ID tokens even when they are validly signed JWTs.

### 3.1. Issuer

The issuer must belong to the resource server's trust configuration. Tests should include:

- Missing, null, number, array, or empty-string claim.
- Matching issuer and different issuer.
- Lookalike strings differing in host, scheme, port, path, or trailing slash.
- Issuers with Unicode/confusables or abnormal encoding if canonicalization discrepancies are a risk.
- Token from issuer A where the validator mistakenly uses issuer B's JWKS.

Compare issuers according to the token profile/system rules; never arbitrarily lower-case, strip paths, or normalize URLs to "make them match". Never fetch keys from arbitrary token-supplied URLs.

### 3.2. Audience

Audience can be a string or a list of strings under JWT. The API must verify its own audience via exact element matching:

```json
{
  "aud": ["orders-api", "reports-api"]
}
```

If a request targets `orders-api`, this token can pass the audience check if all other checks succeed. Negative tests:

```text
{"aud": "other-api"}
{"aud": []}
{"aud": ["orders-api-evil"]}
{"aud": ["orders-api", 42]}
{"aud": {"name": "orders-api"}}
{"aud": null}
```

Never check using `contains("orders-api")` on an unparsed JSON string; `orders-api-evil` is not `orders-api`. Never treat a missing `aud` as a gateway default audience.

### 3.3. Time: exp, nbf, iat

JWT NumericDate is the number of seconds since the Unix epoch per the JWT specification. For profiles requiring time claims:

- `exp` must be a numeric type accepted by the parser/profile; reject strings, booleans, null, or objects.
- `nbf` must not be in the future beyond policy bounds.
- `iat` should not exceed current time past allowed clock skew; optionally enforce maximum token age.
- Test boundaries `now == exp`, `now == nbf`, just-expired tokens, and clock skew.
- Cap maximum lifetime to prevent overly long-lived tokens caused by AS or configuration bugs.

Example tests:

```text
{"exp": "1795509000"}
{"exp": true}
{"exp": null}
{"exp": {"seconds": 1795509000}}
{"nbf": "1795500000"}
{"iat": 999999999999999999999999}
```

Do not coerce strings into numbers to accept tokens if the profile mandates a JSON number. Do not let a missing `exp` make a token valid forever. Leeway/clock skew must be small, explicitly configured, and applied consistently; never use caches to extend expired tokens.

### 3.4. Scope

With RFC 9068 JWT access tokens, `scope` is typically represented as a string. Tests must verify:

- Data type matches profile; if a string, split into a scope set using the specified delimiter.
- Reject empty scopes or whitespace-only scopes when policy requires scopes.
- Exact element matching, never substring matching.
- Never elevate privileges when scope is missing, null, an array, or malformed.
- Scope is checked against HTTP method + route/action; `orders:read` must not allow `POST /orders`.
- Scope does not replace tenant, owner, or business authorization.

For example, `orders:read-extra` must not count as `orders:read`; `orders:read orders:write` carries two distinct permission elements.

### 3.5. Custom Claims

Custom claims require an explicit schema and trust contract:

| Claim | Suggested Checks |
|---|---|
| `tenant_id` | Canonical string, active tenant, matches resource tenant |
| `tenant_ids` | String array per schema, bounded length, every tenant belongs to granted set |
| `roles` | Valid type per profile, roles granted by trusted issuer, never read from headers |
| `client_id` | String matching policy-allowed client |
| `act` | Actor structure per delegation profile, verified origin and subject/actor relationship |
| `cnf` | Proof-of-possession structure per mTLS/DPoP profile |

Never turn a missing claim into a default `admin` role, a default tenant from headers, or default write scopes. If a custom claim is optional, it may be ignored; if required for a security decision, missing or wrongly typed values must be rejected.

## 4. Testing JSON Parsers and Claim Ambiguity

JWT payloads are typically JSON. Beyond schema checks, test the parser:

- Invalid JSON: missing braces, trailing commas, unclosed strings, bad escapes.
- Payload is an array, number, string, or `null` instead of a JSON object when the profile requires an object.
- Duplicate member names, e.g., two `aud` keys with different values.
- Malformed nested objects/arrays.
- Extremely large numbers, negative numbers, or values causing type-conversion overflow.
- Unicode, null bytes, control characters, and visually similar claim names differing by character.
- Abnormal header/payload encodings or tokens exceeding size limits.

With duplicate JSON member names, different parsers can behave differently unless strictly configured. Set a clear policy (prefer rejecting duplicate members) and test that decoders, gateways, and backends never interpret the same token in two different ways. Never let one layer pick the first value while another picks the last.

Example malformed payloads:

```text
{"iss":"https://id.example.com","aud":"orders-api",}
{"iss":"https://id.example.com","aud":"orders-api"
{"iss":"https://id.example.com","aud":["orders-api"],"aud":["admin-api"]}
["iss","https://id.example.com"]
null
```

These payloads must be rejected by the parser/validator before claims are used for authorization. If a test creates a JWS signed over raw payload bytes, the signature may still be cryptographically valid; that does not make malformed JSON valid claim data.

## 5. Designing Targeted Test Fixtures

### 5.1. A Valid Baseline Token

Create a standard fixture from a test AS/key pair:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "client_id": "web-bff",
  "scope": "orders:read",
  "iat": 1795507200,
  "exp": 1795507500,
  "jti": "test-token-001"
}
```

This is an illustrative payload; actual fixtures must be signed with a test key trusted by the decoder. Keep test private keys in test resources and never use production keys. The baseline must pass the full decoder/validator chain and be accepted in the test environment.

### 5.2. Mutating One Claim at a Time

To pinpoint which bug is caught, change **one factor per test**:

```text
validClaims -> sign(testKey) -> decoder -> validator -> endpoint

test_wrong_audience:
  claims = validClaims with aud = ["billing-api"]
  sign(testKey)
  expect token rejected

test_string_exp:
  claims = validClaims with exp = "1795507500"
  sign(testKey)
  expect token rejected
```

When testing interactions across multiple claims, add deliberate combination tests. If you change issuer, audience, and expiry simultaneously in a single test, the outcome only shows rejection, not which validator caught the bug.

### 5.3. Distinguishing Unit Tests and Integration Tests

| Test Type | How Input Is Built | What It Proves | What It Does Not Prove |
|---|---|---|---|
| Claim validator unit test | Direct claims map/object | Schema, type, and claim policy logic | Whether the decoder verifies signatures |
| Authorization unit test | Mocked principal/authorities | Scope/action mapping, 403 on missing permission | Whether raw JWTs can be malformed |
| Decoder integration test | JWT signed with test key, real decoder invoked | Signature + parse + claim validators | Full HTTP/gateway flow |
| API integration test | Bearer JWT sent to real endpoint | 401/403 behavior and absence of side effects | Full production topology |
| Opaque introspection test | Mock/contract AS introspection response | Handling of active, audience, scope, expiry, and schema | JWT decoder |
| End-to-end security test | Real test AS + API + cache | Issuance, revocation, audience, scope, and integration | Every failure possible in production |

When using Spring Security test helpers like `jwt()` to build a `JwtAuthenticationToken`, the helper typically builds a pre-authenticated principal at the test layer; it **bypasses** real signature/JWT decoding. Use it for authorization rules and write separate integration tests for malformed claims through the real decoder.

## 6. Testing Opaque Tokens and Introspection Responses

Opaque tokens do not carry claims for the resource server to decode locally. The API/gateway queries the AS introspection endpoint and receives a response. Therefore, test **both input tokens and response schemas**:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1795507500,
  "client_id": "web-bff"
}
```

Negative tests:

| Introspection Response | Expectation |
|---|---|
| `active: false` | Reject token |
| Missing `active` | Do not treat as active |
| `active: "true"` | Reject wrong boolean type |
| `active: 1` | Reject if contract requires boolean |
| `aud` wrong type/missing API audience | Reject |
| `scope` wrong type or missing required scope | Deny access |
| `exp` string/null/already expired | Reject per schema/lifetime |
| `tenant_id` mismatches resource | Reject cross-tenant |
| Non-JSON or truncated response | Reject, do not cache as valid |
| AS timeout/5xx | Fail closed for requests without trusted status |

The introspection endpoint must be called over HTTPS and authenticate the resource server per AS configuration. Never accept responses from hosts specified by the token or client. Never cache `active=true` when the response is malformed, missing essential claims, or the AS instructs not to cache. A cache hit does not replace validating `exp`, audience, scope, and resource permissions for the current request.

## 7. Test Examples in Java/Spring Security

### 7.1. Authorization Test for Scope

Suppose a Servlet endpoint `GET /orders` requires authority `SCOPE_orders:read`. Spring Security Test can construct a JWT principal to test policy:

```java
@Test
void rejectsRequestWithoutReadScope() throws Exception {
    mockMvc.perform(get("/orders")
            .with(jwt().jwt(jwt -> jwt
                .claim("sub", "user-42")
                .claim("aud", List.of("orders-api"))
                .claim("scope", "orders:write"))))
        .andExpect(status().isForbidden());
}
```

This test verifies **authorization mapping** in the filter chain. Because `jwt()` constructs an authentication for the test, never use this test to claim the decoder rejects bad-signature JWTs or string-typed `exp`.

### 7.2. Integration Test Through the Real Decoder

To test malformed claims, sign fixtures using a test private key matching the public key/JWKS trusted by the test decoder:

```java
@Test
void rejectsSignedJwtWithStringExpiration() throws Exception {
    String token = testJwtSigner.sign(Map.of(
        "iss", "https://id.example.test",
        "sub", "user-42",
        "aud", List.of("orders-api"),
        "client_id", "web-bff",
        "scope", "orders:read",
        "iat", 1795507200,
        "exp", "1795507500",
        "jti", "malformed-exp"
    ));

    mockMvc.perform(get("/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized());
}
```

`testJwtSigner` is a hypothetical test suite helper that must produce a valid JWS signature with the test key while preserving exact claim types in the payload. Many JWT builders automatically coerce or reject wrongly typed values; in that case, construct a raw payload fixture and sign those exact bytes to test the real parser/validator.

Audience test example:

```java
@Test
void rejectsSignedJwtForDifferentAudience() throws Exception {
    String token = testJwtSigner.sign(validClaims()
        .with("aud", List.of("billing-api")));

    mockMvc.perform(get("/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized());
}
```

The `validClaims()`/`with()` calls above are also pseudocode; actual APIs depend on your test fixture builder. What matters is signing the JWT with a trusted test key and passing it through the **real decoder and audience validator**.

### 7.3. Verifying No Side Effects

For order-creation or charging requests, do not assert only status codes:

```java
@Test
void malformedClaimMustNotCreateOrder() throws Exception {
    String token = signedTokenWithMalformedTenantClaim();

    mockMvc.perform(post("/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
            .contentType(MediaType.APPLICATION_JSON)
            .content(validOrderRequest()))
        .andExpect(status().isUnauthorized());

    verify(orderRepository, never()).save(any());
}
```

This is an illustrative test: repository/service mocks must be configured in the test context. For financial or data-mutating actions, verify no messages, transactions, events, or external calls are emitted when tokens/claims are invalid.

## 8. Matrix-Based Malformed Claim Testing

A suite should start from a valid baseline token and mutate one claim at a time:

| ID | Variant | Expectation at Protected API |
|---|---|---|
| C01 | Standard token, valid issuer/audience/expiry/scope | 2xx if resource permissions pass |
| C02 | Missing `iss` | 401 |
| C03 | `iss` is a number or empty | 401 |
| C04 | `iss` is an untrusted issuer | 401 |
| C05 | Missing `aud` | 401 if required by profile |
| C06 | `aud` is object/number/null | 401 |
| C07 | `aud` does not contain current API | 401 |
| C08 | `aud` contains non-string element | 401 |
| C09 | Missing `exp` in mandatory profile | 401 |
| C10 | `exp` is string/boolean/object | 401 |
| C11 | `exp` past or at boundary per leeway | 401 when expired |
| C12 | `nbf` is string or too far in the future | 401 |
| C13 | `iat` wrong type or exceeds max token age | 401 per validator |
| C14 | `sub` wrong type/empty when profile requires it | 401 |
| C15 | `client_id` wrong type or disallowed client | 401/403 per contract |
| C16 | `scope` is array/object instead of string per profile | 401 |
| C17 | Valid scope lacking required action | 403 |
| C18 | Scope has lookalike string without exact member | 403 |
| C19 | `tenant_id` is array/null or mismatches | 401/403 per token contract, return no data |
| C20 | JSON payload has duplicate claim names | Reject per strict parser policy |
| C21 | Malformed JSON payload with validly signed JWS bytes | 401 |
| C22 | Signature modified after signing | 401 |
| C23 | `kid` absent from trusted JWKS | 401; rate-limited JWKS refresh if policy permits |
| C24 | `typ` not access-token type per profile | 401 |
| C25 | Valid claims, yet token is ID token/refresh token | 401 |
| C26 | Introspection `active` wrong type or missing | 401 |
| C27 | Introspection `active=true` missing essential audience/scope | Reject per contract; grant no access |
| C28 | AS timeout or truncated response | 401/503 per API contract, never fail open |

Exact status codes may vary by API contract, yet the boundary must hold: **tokens that fail authentication or violate profile** never establish a valid principal; **valid tokens lacking action permissions** are rejected at authorization. Do not reveal internal details of which claim failed to the client if doing so exposes token structure or policy.

## 9. Testing Parsers, Decoders, and Middleware Under Boundary Conditions

### 9.1. Duplicate Claims and Parser Differentials

A payload containing:

```json
{
  "aud": ["orders-api"],
  "aud": ["admin-api"]
}
```

can be handled differently by different JSON libraries. Tests must verify the decoder rejects duplicate members or enforces a consistent standard/profile policy. Crucially, the gateway and backend must never parse tokens differently such that the gateway lets a token through while the backend trusts a different audience (or vice versa).

### 9.2. Size and Resource Limits

Test the following cases:

- JWT header/payload exceeding configured size limits.
- Overly long scope strings or tenant arrays.
- Deeply nested JSON or arrays with excessive elements.
- Extremely large, negative, or overflowing NumericDate values.
- Numerous unknown/lookalike claims added to strain the parser.
- Repeated requests with nonexistent `kid` triggering continuous JWKS refreshes.

Reject oversized inputs before wasting unnecessary resources. Never log full payloads on parser failures.

### 9.3. Claim Normalization

Never arbitrarily normalize security claims such as:

- Lowercasing issuer or tenant IDs when the system treats them as case-sensitive.
- Trimming scopes and accepting empty strings or non-standard delimiters outside the profile.
- Converting string `"true"` to boolean `true`.
- Converting string timestamps to numbers.
- Filling missing claims from headers/query parameters.

If the contract requires canonicalization, define it once and apply it uniformly across AS, gateway, resource server, and caches. Test both canonicalized inputs and inputs differing in encoding, casing, or Unicode.

### 9.4. Caching and Revocation Timing

When a validator rejects a malformed claim, never cache the outcome as `ALLOW`. For introspection, never cache error responses or responses missing essential fields. For JWTs, JWKS caching does not replace per-request claim validation; cached validation results must key on issuer, token fingerprint, audience/profile, and absolute expiry.

Tests:

- Token `exp` just passed while JWKS cache is still valid.
- Opaque token revoked after `active=true` was cached.
- Tenant/policy claims change while cache key lacks tenant/version.
- Decoder validator configuration changes while stale cache entries remain un-invalidated.
- Same malformed token sent repeatedly to measure parser/AS load and rate limiting.

## 10. Error Handling and Observability Flow

When a claim is malformed:

1. Halt authentication before establishing a trusted principal.
2. Do not invoke business services, publish events, or perform side effects.
3. Return an appropriate error, typically 401 for invalid tokens; 403 for valid tokens lacking permissions.
4. Log safely: route ID, configured issuer, validator type, internal reason code, correlation ID, and outcome; **never log bearer tokens or full sensitive claims**.
5. Track error counts by category (wrong issuer, wrong audience, invalid time, malformed JSON, missing scope) without putting sensitive tokens/subjects into metric labels.
6. Alert on spikes in malformed tokens, unknown `kid`, invalid signatures, or introspection failures; these may indicate client bugs, misconfigurations, or probing.

Example safe log:

```json
{
  "event": "access_token_rejected",
  "route": "orders-read",
  "reason_code": "INVALID_AUDIENCE",
  "issuer_config": "company-idp",
  "request_id": "req-8321",
  "decision": "deny"
}
```

Never log `Authorization`, raw tokens, refresh tokens, private keys, or payloads containing PII. If token correlation is needed, use an internal fingerprint/HMAC managed like sensitive data and store it only when strictly necessary.

## 11. Test Suite Checklist

- Maintain a valid baseline token signed with test keys and trusted by the decoder.
- Separate tests for token serialization, signature, claims, and authorization.
- Include negative tests for `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`, `client_id`, `scope`, and required custom claims.
- Test wrong data types, null, empty, missing fields, oversized values, duplicate claims, and malformed JSON.
- Test exact audience matching, exact scope membership, tenant binding, and resource ownership.
- Test distinguishing access tokens from ID tokens/refresh tokens.
- Include integration tests with valid signatures and malformed claims rather than relying solely on mock principals.
- Include opaque token introspection contract tests covering `active`, expiry, audience, scope, and malformed schemas.
- Test 401/403 responses and confirm no side effects occur on invalid tokens.
- Test caching, JWKS rotation, revocation, timeouts, parser limits, and multi-instance consistency.
- Verify token redaction in logs/traces/errors and confirm metrics contain no secrets.
- Add regression tests for every malformed claim ever observed in production.

### Reasoning Exercise

`orders-api` accepts only access tokens with issuer `https://id.example.test`, audience `orders-api`, an unexpired NumericDate `exp`, and scope `orders:read` when calling `GET /orders`.

Token A is validly signed with a trusted test key but contains:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": "1795507500",
  "scope": "orders:read"
}
```

**Outcome:** the token must be rejected because `exp` is a string rather than a NumericDate per profile. A valid signature cannot fix a malformed claim type.

Token B has a properly typed, unexpired `exp`, yet `aud=["billing-api"]`. **Outcome:** rejected because the token is not intended for `orders-api`.

Token C has valid issuer, audience, and lifetime, yet carries only `scope=orders:write`. **Outcome:** the token authenticates, yet the read request lacks permission, typically returning 403; `orders:read` must never be granted implicitly.

Token D has claim `tenant_id=tenant-north`, yet the order requested belongs to `tenant-acme`. **Outcome:** rejected by tenant/resource authorization; never return data merely because the read scope matches.

**Core principle:** *the signature verifies origin and token integrity; the claim validator verifies profile compliance; authorization checks action permissions; the backend enforces per-resource permissions.* A malformed-claim test suite must prove each layer rejects properly, not merely that the endpoint returns some error code.

### Reference Standards

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
