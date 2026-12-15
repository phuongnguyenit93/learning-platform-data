# Testing Valid, Invalid, and Multi-Audience Tokens

An orders API receives an access token signed by a trusted authorization server, unexpired, and carrying scope `orders.read`. However, the payload states `"aud": "payments-api"`. Should the orders API accept this token? **No.** A valid signature confirms the issuing source; scope describes permission boundaries; and **audience** states **the intended recipient for which the token was issued**. If `orders-api` accepts a token intended solely for `payments-api`, the system has broken a critical trust boundary.

This lesson belongs to the **Audience** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The goal is constructing **valid, invalid, and multi-audience** test cases in OAuth 2.0/OpenID Connect (OIDC), understanding how to check `aud` for JWT and opaque access tokens, distinguishing ID token audience, combining issuer, scope, expiration, and business permission checks, and detecting bugs where one API's token is accepted at another API.

## 1. What Is Audience and Why Must It Be Tested?

In a JSON Web Token (JWT), the `aud` (*audience*) claim identifies the recipients for which the JWT is intended. Under RFC 7519, a principal processing a JWT must identify itself as an allowed audience; otherwise, it must **reject the JWT**. `aud` can be **a string** or **an array of strings**. `StringOrURI` values are compared case-sensitively and normally **without implicit normalization**.

Example for resource server `orders-api`:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "iat": 1795410000,
  "exp": 1795410900
}
```

This is an **illustrative payload**, not a signed JWT; timestamps simply depict a 15-minute validity window. In a real system, the API reads claims to make decisions **only after** verifying the token's source and validity.

| Concept | Question Answered | Example |
|---|---|---|
| `iss` — issuer | Who issued the token, and is it trusted by the API? | `https://id.example.test` |
| `aud` — audience | Which recipient is the token for? | `orders-api` |
| `sub` — subject | Who is the token's subject? | `user-123` or a service principal depending on flow |
| `scope` | Which access scopes were granted to the token? | `orders.read` |
| `exp` / `nbf` | Is the token valid at this moment? | Expiration and not-before times |
| API policy | Is the subject allowed to perform this action on the specific resource? | Read only orders within permitted tenant |

**Audience is not scope, client ID, or role.** Client ID may appear in other claims; in access tokens, audience typically targets the **resource server**, whereas an OIDC ID token's audience is the **client**. Never use `aud` as a substitute for checking `scope` or data ownership.

## 2. Before Testing: Define the API's Audience Contract

You cannot declare a token's audience valid or invalid without defining the **expected audience value** and **audience-array handling policy**. Suppose the illustrative system has:

| Component | Identifier | Function |
|---|---|---|
| Authorization Server / OpenID Provider | `https://id.example.test` | Issues and manages tokens |
| OAuth client | `orders-web` | User-facing application |
| Resource Server 1 | `orders-api` | Read, update, and approve orders |
| Resource Server 2 | `payments-api` | Payments |
| Resource Server 3 | `reports-api` | Reporting |

Model configuration:

```yaml
trusted_issuer: "https://id.example.test"
expected_audience: "orders-api"
accepted_token_kind: "access_token"
multi_audience_policy: "contains_expected"
required_scope_for_get_order: "orders.read"
```

These key names are **example configuration**, not a standard schema. What must be agreed between the AS and API:

1. **Canonical audience:** Is `orders-api` a logical identifier string or a resource URI like `https://api.example.test/orders`? Choose only the contracted value; never infer from the request's hostname.
2. **Data type:** Does the token carry `aud` as a single string, string array, or both per the JWT profile? RFC 7519 supports both representations; the verifier must have reliable conversion rules.
3. **Multi-audience policy:** Are tokens containing both `orders-api` and `reports-api` accepted, or must there be a single dedicated audience?
4. **Trust source:** Which issuer may issue tokens for `orders-api`, using which signing keys/introspection and token profile?
5. **Accompanying permissions:** Which scopes apply to this API; are roles, tenant, owner, step-up authentication, or extra business conditions required?

**Never take expected audience from the caller-submitted token's `aud`.** The expected value must come from the resource server's security configuration or an approved trust contract.

## 3. Three Test Categories: Valid, Invalid, and Multi-Audience

With configuration `expected_audience = orders-api`, two policies are common:

- **Policy A — contains expected audience:** accept if the valid `aud` set **contains exact** `orders-api`, even when additional audiences are present, and all other security checks pass.
- **Policy B — single audience only:** accept only if `aud` has **exactly one element** and that element is `orders-api`. This policy reduces token reuse across resource servers yet must match AS issuance contracts.

A multi-audience token is **not inherently invalid under the JWT standard**, though an API retains the right to enforce Policy B if the architecture requires resource isolation. Conversely, do not assume a multi-audience token is safe merely because the API's name appears in the array: scope, token type, issuer, and cross-API token misuse risks must still be assessed.

### Core Test Matrix

Assume all tokens in the table **have valid signatures/trust sources, are unexpired, and are the right access token type**, unless the test case states otherwise. Results below evaluate **only the audience step**:

| ID | `aud` Claim in Token | Policy A: Contains `orders-api` | Policy B: Single `orders-api` Only | Reason |
|---|---|---|---|---|
| A01 | `"orders-api"` | PASS | PASS | Exact string match. |
| A02 | `["orders-api"]` | PASS | PASS | Valid single-element array. |
| A03 | `"payments-api"` | FAIL | FAIL | Token intended for another API. |
| A04 | `["payments-api", "reports-api"]` | FAIL | FAIL | Does not contain expected audience. |
| A05 | `["orders-api", "reports-api"]` | PASS | FAIL | Multiple audiences, including target API. |
| A06 | `["reports-api", "orders-api"]` | PASS | FAIL | Array order does not change recipient set. |
| A07 | `["orders-api", "payments-api", "reports-api"]` | PASS | FAIL | Multiple recipients; requires explicit policy. |
| A08 | **Missing `aud`** | FAIL | FAIL | Fails to prove token is intended for API. |
| A09 | `[]` | FAIL | FAIL | Empty array lacks expected audience. |
| A10 | `""` | FAIL | FAIL | Empty audience. |
| A11 | `"orders-api-v2"` | FAIL | FAIL | No prefix/substring matching. |
| A12 | `"ORDERS-API"` | FAIL | FAIL | No automatic case conversion. |
| A13 | `"orders-api/"` | FAIL | FAIL | No automatic trailing `/` trimming. |
| A14 | `"https://api.example.test/orders"` | FAIL* | FAIL* | URI value differs from `orders-api`; PASSes only if contract switches expected audience to this exact URI. |
| A15 | `["orders-api", "orders-api"]` | PASS** | FAIL | Duplicate audience grants no extra rights; stricter data policies may reject. |
| A16 | `123` or `[123, "orders-api"]` | FAIL | FAIL | Invalid data type per profile; decoder must reject without coercing numbers to strings. |

**\*** For A14, FAIL depends on the lesson's exact `expected_audience = orders-api` config. If AS and API **agree on the URI as audience**, the expected value must match and matching remains exact.

**\*\*** For A15, PASS under Policy A reflects only array membership checking; the system may **reject malformed/duplicate tokens under stricter profile rules**. Duplicate audiences should never be issued.

If issuer, signature, expiration, or token type is invalid, **the entire request must be rejected**, even if the audience matrix says PASS.

## 4. How Does JWT Represent Multiple Audiences?

RFC 7519 allows two representations of `aud`:

```json
{
  "aud": "orders-api"
}
```

```json
{
  "aud": ["orders-api", "reports-api"]
}
```

When multiple elements exist, the API must verify **at least one element matches exactly** the expected value under Policy A. Never check an application-concatenated JSON string or use `String.contains("orders-api")` on the payload.

Wrong example:

```java
// Wrong: falsely accepts "orders-api-v2" and arbitrary data.
boolean accepted = rawJsonPayload.contains("orders-api");
```

Right example at the **audience matching layer**:

```java
static boolean containsExpectedAudience(
        List<String> audiences,
        String expectedAudience) {
    return audiences != null
            && audiences.stream()
                .anyMatch(expectedAudience::equals);
}

static boolean requiresSingleExpectedAudience(
        List<String> audiences,
        String expectedAudience) {
    return audiences != null
            && audiences.size() == 1
            && expectedAudience.equals(audiences.get(0));
}
```

Both methods accept **only data whose types and trust source have already been verified by the decoder**. They do not verify signatures or token status themselves. If the application chooses Policy B, use `requiresSingleExpectedAudience`. Use the JWT library's API to convert claims according to RFC 7519 rules and the configured token profile.

**Do not assume wildcards:** `aud="*"`, `aud="https://api.example.test/*"`, `aud="orders-*"` carry no wildcard semantics in standard JWT. Adding custom pattern matching easily widens permissions unintentionally; use a concrete audience agreed upon by AS/RS.

## 5. Audience Testing Must Follow Token Verification

A self-crafted token can also state `aud="orders-api"`. Matching audience **is not enough** to grant access.

```mermaid
flowchart TD
    R[Request to orders-api] --> T{Valid access token type?}
    T -- No --> E[401 Unauthorized]
    T -- Yes --> I{Issuer configured as trusted?}
    I -- No --> E
    I -- Yes --> S{Valid signature / introspection?}
    S -- No --> E
    S -- Yes --> X{Valid exp, nbf, and token state?}
    X -- No --> E
    X -- Yes --> A{Audience matches orders-api policy?}
    A -- No --> E
    A -- Yes --> P{Sufficient scope/authority for endpoint?}
    P -- No --> F[403 Forbidden]
    P -- Yes --> B{Permitted on specific resource?}
    B -- No --> F
    B -- Yes --> Y[Execute operation]
```

Actual library execution may not follow this exact node order; this is a **required-conditions model**, not a guide to implementing signature verification yourself.

In JWT:

- **`iss`:** must match trusted issuer; never fetch JWKS automatically from an unapproved `iss` URL.
- **Signature/algorithm:** verification key bound to issuer, algorithm must be in allowlist; never trust `alg`, `jku`, or `x5u` hints inside the token unless permitted by policy.
- **`exp`, `nbf`:** check expiration and not-before timestamps, with policy-approved clock skew tolerance.
- **Token type/profile:** avoid accepting ID tokens, refresh tokens, or other-purpose JWTs as access tokens; RFC 9068 JWT access token profile specifies `typ` and claim rules.
- **`aud`:** token was issued for this exact resource server.
- **`scope` and business policy:** check actual permissions after the token is accepted.

A JWT with a valid signature yet wrong `aud` is an **invalid credential for the receiving API**, normally returning `401 Unauthorized`. Conversely, a valid, right-audience JWT lacking scope normally returns `403 Forbidden`.

## 6. Do Not Confuse Access Token Audience and ID Token Audience

In OIDC, an **ID token** is a JWT intended for the **client** (relying party). The ID token's `aud` claim must contain the receiving app's **client ID**. An **access token** is used to call a **resource server** and needs an audience matching that resource.

Example from a single login event:

| Token | Illustrative Audience | Proper Processing Party |
|---|---|---|
| ID token | `"orders-web"` | Client `orders-web` validates per OIDC. |
| Access token | `"orders-api"` | API `orders-api` validates and authorizes. |
| Multi-audience access token | `["orders-api", "reports-api"]` | Only APIs in the specified audience allowed by policy. |
| Refresh token | Format and binding determined by AS | AS/token endpoint when client requests token renewal. |

**Never use an ID token as a Bearer token for an API.** The signature may come from the same OP and claims like `sub` and `exp` look similar, yet purpose and intended recipient differ.

For ID tokens with **multiple audiences**, the OIDC client must also process the `azp` (*authorized party*) claim per applicable OIDC rules; client ID must belong to `aud`. That is a **client-side ID token validation** concern, not a reason for an API to ignore an access token's `aud`. Never use `azp` as a default replacement for checking a resource server's `aud`.

## 7. Multi-Audience: Benefits and Risks to Test

Multi-audience tokens can appear in architectures where one granted permission is intended for use across multiple resource servers. Example:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": ["orders-api", "reports-api"],
  "scope": "orders.read reports.read",
  "exp": 1795410900
}
```

**Do not infer** that `orders-api` is permitted to use `reports.read` or vice versa merely because both audiences appear. Each API still needs to verify **its own** scopes and resource policies. If scopes are un-namespaced or tokens carry broad permissions, multi-audience tokens complicate permission isolation.

| Scenario | Risk | Testing/Control |
|---|---|---|
| Token for two APIs with shared scopes | One API interprets the other's scope as its own permission. | Clear scope naming/contract, check audience and endpoint policy. |
| Stolen token | One bearer token works across multiple APIs while valid. | Limit audience, lifetime, scope; sender-constrained tokens where feasible. |
| API A calls API B using token with `aud=A` only | Cross-service token replay or confused deputy. | B must reject; A obtains a token for B via appropriate flow. |
| API picks Policy B while AS issues `[A,B]` | Integration failure from rejecting secondary audience. | Align contract before issuance; test both issuance policy and validator. |
| One issuer issues tokens for multiple tenants | Right audience yet another tenant's data can still leak. | Add principal/tenant/resource checks. |

### When API A Needs to Call API B

Suppose `orders-api` calls `payments-api`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as orders-api
    participant AS as Authorization Server
    participant B as payments-api
    C->>A: Bearer access token, aud=orders-api
    A->>B: Attempts to reuse aud=orders-api token
    B-->>A: 401 invalid_token (wrong audience)
    A->>AS: Request token for payments-api via proper grant/exchange
    AS-->>A: New access token, aud=payments-api
    A->>B: New bearer access token
    B->>B: Check issuer, aud, scope, and policy
    B-->>A: Return only permitted data/actions
```

A may perform the token-request step for B **only if** authorized and an appropriate mechanism is deployed, such as a service-to-service grant or RFC 8693 token exchange when supported by the AS. Never modify the `aud` string inside a JWT and re-sign with a self-made key to bypass validation. Even valid multi-audience tokens must obey each API's policy.

## 8. Building a Test Suite for a JWT Audience Validator in Spring Security

Spring Security Resource Server verifies JWTs with `JwtDecoder`. Configuring an issuer **does not replace** the API's audience validation requirement. Example decoder for Policy A—accepting when `aud` contains `orders-api`:

```java
@Configuration
public class JwtResourceServerConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://id.example.test";
        String audience = "orders-api";

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> defaults =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = token -> {
            List<String> audiences = token.getAudience();
            boolean accepted = audiences != null
                    && audiences.contains(audience);
            if (accepted) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Invalid audience",
                            null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        defaults, audienceValidator));
        return decoder;
    }
}
```

This is an **illustrative configuration** snippet for a Spring Security app (omitting `import` statements). Security filter chain config, JWT access-token profile/type checking, and allowed algorithm lists per architecture must be added. `issuer`/`audience` are hypothetical values. The library must handle JWT structure verification, signature checking, and claim conversion; `audienceValidator` logic decides only audience within the converted set.

If the API wants **Policy B**, replace the condition with:

```java
boolean accepted = audiences != null
        && audiences.size() == 1
        && audience.equals(audiences.get(0));
```

Never attach two conflicting policies simultaneously. When changing policies, update issuance contract docs plus both authorization server and resource server tests.

### Unit Testing Audience Logic Independently

JUnit 5 example focusing on the matching function without generating real JWT signatures:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class AudiencePolicyTest {

    static boolean accepts(List<String> aud, String expected) {
        return aud != null && aud.contains(expected);
    }

    @Test
    void acceptsExactSingleOrMultiAudience() {
        assertTrue(accepts(List.of("orders-api"), "orders-api"));
        assertTrue(accepts(
            List.of("reports-api", "orders-api"), "orders-api"));
    }

    @Test
    void rejectsWrongAndLookalikeAudience() {
        assertFalse(accepts(List.of("payments-api"), "orders-api"));
        assertFalse(accepts(List.of("orders-api-v2"), "orders-api"));
        assertFalse(accepts(List.of("ORDERS-API"), "orders-api"));
        assertFalse(accepts(List.of("orders-api/"), "orders-api"));
        assertFalse(accepts(List.of(), "orders-api"));
        assertFalse(accepts(null, "orders-api"));
    }

    @Test
    void policyCanRequireExactlyOneAudience() {
        List<String> multi = List.of("orders-api", "reports-api");
        assertTrue(accepts(multi, "orders-api"));
        assertFalse(multi.size() == 1
            && "orders-api".equals(multi.get(0)));
    }
}
```

These tests verify **pure matching rules**, not replacing decoder and resource server tests. Integration tests with tokens signed using **test keys** and a decoder configured to trust those keys are still required to verify string or array `aud` handling and other verification errors. Production keys must never be needed or used to create test tokens.

## 9. Integration Testing: Do Not Just Swap `aud` in the Payload

In integration tests, use a mock authorization server or a test JWT issuer with **dedicated signing keys for the test environment**, and configure the API to trust the test JWKS/issuer. Sign each fixture properly to test the **audience condition**, rather than editing a Base64URL payload and expecting the old signature to remain valid.

A minimal fixture suite:

1. **T01 — valid string:** validly signed token, `aud="orders-api"`, sufficient scope and permissions → passes audience check and is allowed at the corresponding endpoint.
2. **T02 — valid single-element array:** `aud=["orders-api"]` → passes audience check if profile permits.
3. **T03 — wrong API:** `aud="payments-api"` → rejected at token layer, typically `401`.
4. **T04 — array excluding API:** `aud=["payments-api","reports-api"]` → `401`.
5. **T05 — multiple audiences including API:** `aud=["orders-api","reports-api"]` → under Policy A passes audience; under Policy B is rejected.
6. **T06 — wrong type/missing:** missing `aud`, empty array, numeric `aud` → rejected per profile rules.
7. **T07 — lookalike but unequal:** `orders-api-v2`, different casing, or differing `/` → reject.
8. **T08 — invalid signature:** even `aud="orders-api"` is rejected.
9. **T09 — unknown issuer:** JWT signed by an issuer not in the allowlist, even if `aud` matches → reject.
10. **T10 — expired or not-yet-valid token:** right audience yet bad `exp`/`nbf` → reject.
11. **T11 — wrong token type:** ID token with client audience, or a JWT violating token profile → API rejects.
12. **T12 — missing scope:** valid token, right audience, lacking `orders.approve` → `403 insufficient_scope` when calling approve.
13. **T13 — missing record permission:** right audience and scope yet order belongs to another tenant → rejected per policy, possibly `403`/`404`.
14. **T14 — service account token:** right audience yet client principal fails user-only endpoint requirement → rejected per policy.
15. **T15 — multiple resource servers:** `orders-api` accepts its own token while `payments-api` must reject that exact token if absent from audience.
16. **T16 — audience configuration change:** AS switches to a new resource URI while API keeps old name → contract tests catch the mismatch pre-deployment.

When testing APIs, verify **HTTP status**, `WWW-Authenticate` details when using Bearer, **no data mutations after rejection**, and audit logging with accurate reason codes. A test checking only status `401` is insufficient if later layers still mutated data due to late validation.

### HTTP Outcomes by Cause

| Cause | Typical HTTP Status | Notes |
|---|---|---|
| No access token at protected endpoint | `401 Unauthorized` | May include `WWW-Authenticate: Bearer`. |
| Invalid, expired, or `aud`-mismatched JWT | `401 Unauthorized` | Usually described as `invalid_token`, revealing no raw token. |
| Valid access token lacking scope | `403 Forbidden` | `insufficient_scope` per RFC 6750 where appropriate. |
| Access token with right audience/scope yet lacking record permission | `403` or `404` | Policy may conceal resource existence. |
| Introspection unable to verify token | `401` or service error per policy | Never treat timeout as `active=true` by default. |

Example response for wrong audience:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Example missing scope despite right audience:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.approve"
```

Client-facing messages should be concise and avoid exposing issuer/JWKS configs, internal policies, or sensitive credential details. Internal auditing should classify `AUDIENCE_MISMATCH` and `MISSING_SCOPE` separately for investigation.

## 10. Opaque Access Tokens: Testing Audience from Introspection

Opaque tokens lack a JWT payload for the API to extract `aud` itself. The resource server can obtain metadata from **OAuth 2.0 Token Introspection** (RFC 7662) via a trusted AS endpoint.

Illustrative response:

```json
{
  "active": true,
  "iss": "https://id.example.test",
  "client_id": "orders-web",
  "sub": "user-123",
  "aud": ["orders-api", "reports-api"],
  "scope": "orders.read",
  "exp": 1795410900
}
```

For `orders-api`, audience validation logic **remains the same** as for JWTs if AS/RS have agreed on metadata representation. However, `aud` is an **optional** field in RFC 7662; the API must specify clearly that audience is mandatory **for this API's validation contract**. When info is missing or untrusted, **never infer a valid audience** from `client_id` or scope.

Dedicated test scenarios:

| ID | Introspection Result | Expectation |
|---|---|---|
| O01 | `active=true`, `aud="orders-api"` | Passes audience check if issuer/AS and other conditions hold. |
| O02 | `active=true`, `aud=["orders-api","reports-api"]` | Per chosen multi-audience policy. |
| O03 | `active=true`, `aud="payments-api"` | Reject. |
| O04 | `active=true`, **missing `aud`** | Reject when API contract requires audience without another trusted basis. |
| O05 | `active=false`, even if response has old metadata | Reject inactive token. |
| O06 | Introspection endpoint is not the trusted AS | Do not accept metadata. |
| O07 | Previously cached `active=true` yet token was just revoked | Evaluate against TTL/invalidation and state-freshness requirements. |

Introspection must be protected by HTTPS, appropriate resource server authentication, and restricted output tailored to authorized callers. Never use responses from caller-specified endpoints.

## 11. Multiple Issuers, Audience URIs, and Identifier Changes

### Audience URI vs. Logical Identifier

A contract may use `orders-api` or a URI such as `https://api.example.test/orders`. Under default verification rules, these are **two distinct values**:

```text
expected: "https://api.example.test/orders"

token aud: "https://api.example.test/orders"  -> MATCH
token aud: "https://api.example.test/orders/" -> NO MATCH
token aud: "http://api.example.test/orders"   -> NO MATCH
token aud: "https://API.example.test/orders"  -> NO MATCH
token aud: "orders-api"                        -> NO MATCH
```

Do not apply web URL normalization functions (stripping `/`, altering scheme/hostname, resolving redirects...) to "fix" audience unless specified by contract. Audience serves as an **identifier**; JWT requires matching StringOrURI per applicable rules, not finding two URLs that reach the same server.

### Multiple Issuers

Two distinct issuers might both use the string `orders-api`, yet that **does not give both issuers equal token-issuing authority**. The API must verify the **issuer is in the allowlist**, along with keys/JWKS or introspection bound to that issuer, token type, audience, and scope contract.

Never accept a JWT from an unknown issuer merely because `aud` matches. Conversely, when an issuer is trusted, exact per-API audience is still needed; never accept every token issued by that issuer.

### When Changing Audience

An API might switch from `orders-api` to a resource URI. Perform it in a controlled way:

1. Agree on the canonical identifier and acceptance policy in API/AS documentation.
2. Update the AS to issue audience per the new contract.
3. Run compatibility testing over the maximum lifetime of old tokens, avoiding accepting both identifiers indefinitely.
4. When a transition window is needed, explicitly configure the allowed audience list and **bind each value to the exact same resource**; do not widen to unrelated APIs.
5. After cutover, remove the old identifier and monitor telemetry to catch un-updated clients/tokens.

Allowing **multiple alternative audience values in one API's configuration** is a different problem from **a JWT carrying multiple audiences inside one token**. Write separate tests for both and avoid mixing them up.

## 12. Audience Does Not Replace Token Protection Controls

Even a token with the right audience can be **stolen or replayed**. With bearer access tokens, anyone holding a valid copy can try using it at the matching resource server.

Additional defense layers:

- **Short lifetimes, minimal scopes:** reduce the value of leaked tokens.
- **Transport and storage protection:** TLS, avoid tokens in URLs, logs, analytics; for browsers consider BFF/appropriate session cookies; for native apps use OS secret storage.
- **Revocation and state:** refresh token rotation, revocation, and introspection/denylists if rapid state updates are needed; self-verifying JWTs may remain valid until `exp` without extra checks.
- **Sender constraint:** DPoP or mTLS when supported by infrastructure makes tokens harder to use by parties lacking the matching key/certificate.
- **Resource-level permission checks:** owner, tenant, access relationships, quotas, and business state must still be checked.
- **Safe auditing:** log verified issuer/audience, `PERMIT`/`DENY` outcome, error codes like `AUDIENCE_MISMATCH` or `MISSING_SCOPE`, policy version, and correlation IDs; **never log raw tokens**.

Audience restricts **where a token can be accepted**, not automatically binding a bearer token to its holder. When investigating a verified request, do not assume the account owner acted themselves if the token could have leaked.

## 13. Scenario Exercises and Suggested Answers

Suppose `orders-api` trusts issuer `https://id.example.test`, uses Policy A (`aud` must contain `orders-api`), requires scope `orders.read` for `GET /orders/{id}`, and checks owner/tenant.

**Exercise 1.** A properly signed, unexpired JWT has `aud=["payments-api","orders-api"]`, scope `orders.read`. The user views their own order. Does the token pass the audience step?

> **Yes**, under Policy A because the array contains exact `orders-api`. The API must still check scope and record permissions. Under Policy B, this token is **rejected** for having multiple audiences.

**Exercise 2.** A JWT has `aud="orders-api-v2"` and scope `orders.read`. The API uses `expected_audience="orders-api"`. Should it be accepted?

> **No.** These are two distinct identifiers. Prefix matching must not be used to broaden permissions.

**Exercise 3.** A JWT has `aud="orders-api"`, yet the issuer is an untrusted issuer. Should it be accepted?

> **No.** Right audience does not prove token origin. The API must reject right at the issuer/signature boundary.

**Exercise 4.** An ID token signed by the OP has `aud="orders-web"` and also contains `roles=["ADMIN"]`. A client sends the token to the orders API. May `aud` be ignored because the token was signed by a trusted OP?

> **No.** This is an ID token meant for the client; the API accepts only access tokens matching the proper profile/audience, before evaluating permissions.

**Exercise 5.** Opaque access token introspection returns `active=true` and `scope=orders.read`, yet does not return `aud` while the API requires an explicit audience. Can scope be used to infer `aud`?

> **No.** The API must have a trusted audience basis per AS contract; if unconfirmed, reject per security policy.

**Exercise 6.** A token has the right audience and scope `orders.read`, yet the order belongs to another tenant. Should access be allowed?

> **No.** Audience and scope checks only pass two condition layers; resource-level permission checks must still deny if the subject lacks permission.

### Self-Check

1. Why can `aud` and `scope` not replace each other?
2. Under what condition are a JWT with string `aud` and a JWT with a single-element array `aud` equivalent?
3. When is an audience array containing `orders-api` accepted, and when must it be rejected?
4. Why is `String.contains()` over the whole payload a dangerous audience check?
5. What must an API test when the AS changes the audience identifier from a logical string to a URI?
6. Why does an audience test PASSing not prove a token has not been stolen or that the caller has permission on the record?

## 14. Key Takeaways

- **Audience identifies the token recipient.** Resource servers must verify `aud` matches the expected value from their own policy; never take the expected value from the token.
- **JWT allows `aud` as a string or array of strings.** Check exact intact values, case-sensitively, without inferring prefixes, URL normalization, or wildcards.
- **Multi-audience tokens are neither inherently right nor wrong in all deployments**: Policy A accepts arrays containing the target audience; Policy B accepts only a single exact audience. Must be tested and agreed upon with the AS.
- **Right audience is not enough:** issuer, signature/status, token type, expiration, scope, and resource permissions must still be verified.
- **OIDC ID tokens are for clients**, access tokens are for resource servers; never use ID tokens to bypass an API's audience check.
- **Opaque tokens also require trusted audience** if required by the API; introspection `active=true` does not replace recipient-scope verification.
- **Lifecycle security still matters:** restricting audience reduces cross-API misuse impact, yet does not itself stop bearer token theft/replay.

### Reference Standards

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): defines `aud` and StringOrURI type, string or array.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): rules on audience, token type, and JWT access token validation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): how clients specify intended resources for access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token metadata, `active`, and `aud`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token`, `insufficient_scope`, and HTTP errors.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): mechanism for exchanging tokens for another context/recipient when supported by AS.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): mitigating token misuse or replay risks.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): how to validate `aud` and `azp` in ID tokens.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): configuring issuer/audience validators and verifying JWTs at resource servers.
