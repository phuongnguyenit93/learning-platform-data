# Testing Active Tokens

**Chapter:** Testing opaque token  
**Lesson:** Testing active tokens  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** Vietnamese

An **opaque access token** is usually just a hard-to-guess string: the Resource Server (RS) cannot rely on the token's format to conclude on its own whether the token is still valid, whom it belongs to, which scopes have been granted, or whether it has been revoked. In OAuth 2.0, the RS can call **Token Introspection** (RFC 7662) at the **Authorization Server (AS)** to verify the token. In this module, testing **active tokens** means systematically verifying that **the authoritative AS returns `active: true` for the test token**, the RS processes that result according to contract, and API access is granted only when all other security conditions are also satisfied.

The lesson does not stop at an `response.statusCode == 200` assertion or a `token -> principal` mock. We will build a **test oracle**, test fixtures, tests for success/failure cases, HTTP and Spring Security checks, cache/revocation checks, and then evaluate sender-constrained token risks, multiple RSs, and AS outage scenarios.

> **Rule:** `active: true` is **the result of verifying token status according to the AS's introspection context at a point in time**; it does not prove that the token has the right audience for every RS, has sufficient scopes for every action, belongs to the right tenant/object, or has valid DPoP/mTLS proof on the current request.

**Example scope:** Java 17+, Spring Boot 3.x/Spring Security 6.x, JUnit 5, REST/MockMvc, and WireMock-style HTTP test doubles. Specific implementation/constructor names may change across Spring versions; you must check the Javadoc and run against the project's dependencies. Data, tokens, and domains are all **synthetic test data**. Do not use production access tokens or client credentials in documentation, fixtures, or logs.

## Learning Objectives

1. State accurately the meaning of `active` per RFC 7662 and the optional metadata fields per the standard.
2. Distinguish **token activation**, **successful authentication**, **API authorization**, and **sender proof on the request**.
3. Write a test oracle for active tokens without confusing HTTP 200 with `active:true`.
4. Organize tests across pure unit, AS HTTP contract, Spring Security integration, E2E, and chaos/revocation layers.
5. Create fixtures with controllable issuer, audience, scope, expiry, subject/client identity, and clock.
6. Test active tokens with wrong issuer/audience/expiry/scope and distinguish HTTP 401 from 403.
7. Test AS introspection caller authentication, TLS, form encoding, metadata projection, and error taxonomy.
8. Use mock `OpaqueTokenIntrospector` and Spring Security test helpers **within their proper scope**, knowing when mocks hide vulnerabilities.
9. Test positive cache hit/miss, stale window after revoke, and fail-closed when the AS/cache is unavailable.
10. Build a behavior matrix, Gherkin scenarios, runbook, and acceptance criteria for multi-Resource-Server environments.

---

## 1. What does “active token” actually mean?

Per RFC 7662, the AS receives a token via the introspection endpoint, authenticates/authorizes the **introspection caller**, checks the token state per policy, and returns JSON with a **boolean `active` field**.

Example of an active token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

Example of an inactive token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**Point to test:** HTTP 200 only states that the introspection HTTP request was processed. The two responses above have the **same HTTP status**, yet the authentication conclusions must be **completely different**.

### 1.1. Active is a point-in-time result, not a forever commitment

A token can be active at `t0`, revoked at `t1`, and become inactive at introspection `t2`. Even a token with an `exp` far in the future can be revoked early.

An active result from one AS replica also needs to be evaluated against the AS's **consistency**; a slow-syncing replica may temporarily return stale state.

### 1.2. Active does not mean “sufficient privileges”

Comparison table:

| Result | Meaning | What to check next? |
| --- | --- | --- |
| `active:true` | The AS verifies the token status is valid for the caller per policy | Issuer, audience, expiration, scope, binding, and domain policy |
| `active:false` | The AS does not consider the token active / cannot disclose it as active | RS rejects the credential |
| HTTP 401 from introspection endpoint | RS caller auth has an issue | Do not treat as an authoritative inactive token |
| HTTP 403 from introspection endpoint | Caller may lack permission to introspect | Do not grant principal |
| HTTP 429/503/timeout from AS | No fresh token verdict yet | Fail closed if there is no valid fresh evidence |
| Cached `active:true` not yet expired | Previous evidence is still within cache TTL policy | Still check expiry, proof, and authorization |
| Missing scope | Token may be active but lacks sufficient grants | HTTP 403 at protected API when appropriate |
| Wrong audience | Token is not for this resource | Reject authentication for RS |

### 1.3. Which fields does RFC 7662 require?

In an **introspection response**, the `active` field is required. Fields such as `scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, `iss`, and `jti` are described by the RFC but can be **optional**. The AS may restrict metadata based on caller authorization.

Therefore, a test asserting “every introspection response without `iss` violates the RFC” is **wrong**. However, the Orders API **has the right to define its own policy** that a token is accepted only when issuer/audience/expiry are present; when fields are missing, the **RS rejects according to the AS–RS contract**, rather than blaming it as an RFC violation.

## 2. Separating four boundaries when writing tests

```mermaid
flowchart TD
    C["HTTP Client với opaque token T"] --> F["BearerTokenAuthenticationFilter"]
    F --> M["AuthenticationManager / Provider"]
    M --> INT["OpaqueTokenIntrospector"]
    INT --> AS["Authorization Server /introspect"]
    AS -->|"active + metadata"| INT
    INT --> VAL["RS validates issuer, audience, exp, token profile"]
    VAL --> PRINC["OAuth2AuthenticatedPrincipal + authorities"]
    PRINC --> AUTHZ["Route/method scope authorization"]
    AUTHZ --> OWN["Tenant/owner/object-level policy"]
    OWN --> RESULT["Protected business handler"]
```

**Four independent questions:**

1. **AS validation:** Does the AS return the correct `active` for the token? Is the caller allowed to ask?
2. **RS authentication:** Does the RS actually verify the token with the AS and apply issuer/audience/expiry/profile checks properly?
3. **API authorization:** Does the HTTP route/method check `SCOPE_*` and resource permissions properly?
4. **Request sender proof:** Does an mTLS/DPoP token match the certificate/proof of the current request?

A unit test `assertEquals(true, response.active())` only proves **part** of the first question. It does not prove the remaining three steps.

### 2.1. A successful result must have evidence of passing through the right layers

An HTTP 200 from the Orders API can happen because:
- The token is active and every policy passes (**correct**).
- The route is accidentally `permitAll` (**wrong**).
- The test skips security filters (**wrong**).
- `@WithMockUser` injected an Authentication directly without calling introspection (**does not test active**).
- The cache used a stale `active:true` past its TTL (**wrong**).
- A mocked RS delegate returned a principal even though the real token is active=false (**wrong** if claiming integration coverage).

Every test must clearly state **which layers were tested and which layers were mocked**.

## 3. Choosing the test oracle before choosing tools

The **test oracle** is the authoritative answer about the expected outcome. For active-token tests, the oracle should include:

- **Token state created in the AS test store:** issued/active/revoked/expired.
- **Expected introspection response:** `active:true/false` and metadata per caller.
- **RS trust contract:** which issuer, which audience, whether `exp` is required, which token profile.
- **API authorization policy:** scopes required for the route, tenant/object ownership.
- **Time model:** fixed/controlled clock and revocation commit timestamp.
- **Caching policy:** maximum TTL, cache deadline, revocation SLA.
- **Error taxonomy:** AS 401 caller, 429/503, malformed response are not token verdicts.

### 3.1. Common wrong oracle

```text
Test name: "should accept active token"
Setup: stub OpaqueTokenIntrospector -> principal
Assertion: GET /api/orders returns 200

What it proves:
    route works with a trusted mock principal.

What it does NOT prove:
    AS introspection endpoint returned active=true,
    HTTP caller credentials work,
    AS active=false is rejected,
    issuer/audience/expiry were validated.
```

Such a test is still useful for route authorization, but **do not label it an end-to-end introspection test**.

### 3.2. Test names reflect assertions

Good names:
- `introspectionHttp200ActiveTrueReturnsVerifiedPrincipal`.
- `inactiveFalseDoesNotCreateAuthentication`.
- `activeWrongAudienceRejectedByOrders`.
- `activeReadScopeCannotPostOrder`.
- `asTimeoutAfterCacheExpiryFailsClosed`.

Vague names:
- `tokenWorks`.
- `securityOk`.
- `activeResponse200` (does not check the `active` value).
- `cacheSuccess` (does not check TTL or revoke).

## 4. A test pyramid suited for opaque tokens

| Layer | Used to prove | What is usually mocked? | Does not prove |
| --- | --- | --- | --- |
| **Pure unit** | Metadata parsing, issuer/audience/exp/scope, authority mapping | AS delegate returns fake principal | Transport and AS protocol |
| **AS endpoint contract** | RFC 7662 POST, caller auth, JSON `active`, errors | AS token store may be fake | Full Spring filter/method policy |
| **Spring Security integration** | Bearer filter → introspector → principal → route security | AS HTTP via WireMock/test AS | Production AS state consistency |
| **AS+RS E2E** | Issuance → introspect active → API → revoke → deny | Minimal mocks | Full-scale multi-region failure |
| **Chaos/performance** | AS/Redis outage, token spraying, cache stale, lag | Controlled fault injection | Business logic if fixtures are narrow |
| **Security/Privacy** | No fail-open, no token leakage, PoP replay | Synthetic credentials/proofs | “All vulnerabilities have been eliminated” |

**Practice:** many very fast unit tests, a few contract tests sufficient to distinguish protocol semantics, an integration test suite going through the Bearer filter, and selective revocation/caching/chaos tests prioritized by risk.

## 5. Test fixtures: building controlled tokens and metadata

Use random **synthetic opaque tokens**; example names can be readable to distinguish them easily, but they must not be production tokens.

```text
T_ACTIVE_READ
T_ACTIVE_WRITE
T_ACTIVE_NO_SCOPE
T_ACTIVE_WRONG_AUD
T_ACTIVE_WRONG_ISS
T_ACTIVE_EXPIRED
T_ACTIVE_NEAR_EXPIRY
T_INACTIVE
T_REVOKED
T_UNKNOWN
T_CLIENT_CREDENTIALS
T_MTLS_BOUND
T_DPOP_BOUND
T_MALFORMED_RESPONSE
```

### 5.1. Fixing time

Set `t0 = 2030-01-01T00:00:00Z` in unit tests:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

static final Instant T0 =
    Instant.parse("2030-01-01T00:00:00Z");

static final Clock TEST_CLOCK =
    Clock.fixed(T0, ZoneOffset.UTC);
```

Compute `exp` from `T0.plusSeconds(300)`. Do not hardcode `exp=1893456900` in tests that will run over many years without a clock contract; a hardcoded expiry can eventually reach its expiration date and cause unintended test failures.

### 5.2. Vary only one condition per token when testing one predicate

For example, a wrong-audience test should keep:
- `active=true`;
- valid issuer;
- `exp` in the future;
- valid scope;
- valid identity;
- only `aud=["billing-api"]` instead of `orders-api`.

That way, if the test fails, we know the **audience check** is the cause rather than expiry or scope.

### 5.3. Standard fixture table

| Fixture | AS active? | Issuer | Audience | Scope | Exp | Expected at Orders |
| --- | --- | --- | --- | --- | --- | --- |
| `T_ACTIVE_READ` | true | trusted | orders-api | orders:read | future | Authentication passes; GET may pass |
| `T_ACTIVE_WRITE` | true | trusted | orders-api | orders:write | future | POST may pass |
| `T_ACTIVE_NO_SCOPE` | true | trusted | orders-api | absent | future | Authenticated; route requiring scope returns 403 |
| `T_ACTIVE_WRONG_AUD` | true | trusted | billing-api | orders:read | future | Reject credential for Orders |
| `T_ACTIVE_WRONG_ISS` | true | untrusted | orders-api | orders:read | future | Reject |
| `T_ACTIVE_EXPIRED` | true (inconsistent/stale AS) | trusted | orders-api | orders:read | past | RS rejects per contract |
| `T_INACTIVE` | false | irrelevant | irrelevant | irrelevant | irrelevant | No Authentication |
| `T_REVOKED` | false after revoke | trusted | orders-api | orders:read | future | No Authentication after freshness boundary |
| `T_CLIENT_CREDENTIALS` | true | trusted | orders-api | orders:sync | future | Separate workload profile |
| `T_MTLS_BOUND` | true | trusted | billing-api | payments:read | future | Binding-aware route only |
| `T_DPOP_BOUND` | true | trusted | reports-api | reports:read | future | DPoP request proof required |

`active:true` together with a past `exp` may be contract-violating AS/replica data or an intentionally contradictory fixture; if the RS has an expiry policy, the test must reject it.

## 6. AS introspection request: what tests must observe

A typical RFC 7662 request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_SYNTHETIC_OPAQUE_TOKEN>&token_type_hint=access_token
```

Test assertions:

1. **POST**, do not use GET query parameters with a bearer token.
2. `Content-Type: application/x-www-form-urlencoded` and the token is properly encoded.
3. Contains `token`; optional `token_type_hint` is a hint, **does not replace AS token validation**.
4. Introspection endpoint is **from trusted configuration**, not chosen by the client via `X-Issuer`/`X-URL`.
5. RS caller authentication matches the AS contract: Basic, private-key JWT, mTLS… per design.
6. HTTPS/TLS hostname and CA trust; no trust-all.
7. Redirects to an unfamiliar host do not carry the raw token or caller secret.
8. Response JSON `active` is boolean, do not parse the string “true”.
9. Do not log the form body `token=...` or the RS `Authorization` secret.
10. Response metadata contains only fields the caller is permitted to see.

### 6.1. RS introspection caller is different from the OAuth client presenting the Bearer token

There are two credentials:

```text
HTTP client --> RS:
    Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

RS --> AS:
    Authorization: Basic <RS_CLIENT_ID:RS_CLIENT_SECRET>
    POST form token=<OPAQUE_ACCESS_TOKEN>
```

Tests must not use the user's access token as the RS Basic secret. The AS may enforce permissions per **RS caller**; a token might not be disclosed as active to an unauthorized caller.

### 6.2. TLS in tests

HTTP loopback (`127.0.0.1`) with WireMock can be suitable for isolated-process unit/integration tests; **do not** treat an HTTP loopback test as proof that production TLS is configured properly. Add staging TLS tests or an HTTPS test server with a truststore to verify hostname/CA/mTLS.

## 7. State transition table: active → inactive

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành access token
    Issued --> Active: AS lưu grants/token state
    Active --> Revoked: Revoke token/grant
    Active --> Expired: exp <= now
    Active --> Disabled: user/client/grant policy invalid
    Revoked --> [*]
    Expired --> [*]
    Disabled --> [*]
```

The diagram is a pedagogical model; an AS may combine “Issued/Active” or evaluate `active` across different grant/consent tables. Do not assume all ASs have `state=REVOKED` or `state=DISABLED` columns.

### 7.1. Testing state transitions

```text
1. Issue token T by test AS, record token reference.
2. Introspect T -> active:true.
3. Call Orders with T -> authentication passes; scope policy may pass.
4. Revoke T via authorized RFC 7009/test admin interface.
5. Introspect T again from AS -> active:false.
6. Call Orders after allowed cache/replication window -> deny.
7. Verify no new positive cache entry after authoritative inactive verdict.
```

**Distinguish two milestones:** AS returning `active:false` after revoke and RS starting to deny may occur at different times due to positive caching/AS replicas. When testing end-to-end, record timestamps to measure **revocation enforcement lag** instead of testing only the AS response.

## 8. Testing active:true response at the AS contract layer

### 8.1. Active JSON with metadata meeting the Orders contract

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "exp": 1893456900
}
```

Tests should verify:
- JSON `active` is boolean true;
- `exp` is a NumericDate (Unix seconds) on the wire;
- `aud` represents the allowed resource per the AS contract;
- `scope` is a **space-delimited string** in the RFC 7662 wire representation (if the AS contract follows the standard), even though a Java adapter may normalize it;
- subject/client identity matches the flow;
- only an AS-authorized caller sees the required fields.

### 8.2. Minimal active:false JSON

```json
{"active":false}
```

Do not require the AS to send `sub` or `scope` for an inactive token. Many ASs intentionally do not disclose metadata when a token is inactive or the caller lacks permission.

### 8.3. Wrong type for `active`

```json
{"active":"true"}
```

```json
{"active":1}
```

```json
{"scope":"orders:read"}
```

None of these are **valid active responses under the RFC 7662 contract**. Do not use truthy coercion such as `Boolean.valueOf(String.valueOf(raw))` or `if (response.get("active"))` in JavaScript to accept numbers or strings.

### 8.4. Missing optional fields cannot automatically be treated as “full access”

A token with `active:true` but without `scope` **must not** grant `SCOPE_orders:read` by default. An AS may issue a token with no scope, yet a route requiring a scope must still deny it. Similarly, missing `aud` per the standard does not allow the RS to skip its audience policy if the project contract requires an audience.

## 9. Testing expiry, clock skew, and time at the boundary

RFC 7662 `exp` is a **NumericDate Unix seconds** when returned. A Spring adapter may convert it to an `Instant`.

### 9.1. Time matrix

| now compared to exp | Expectation when RS requires exp |
| --- | --- |
| `now < exp` | Potentially valid if other conditions pass |
| `now == exp` | Expired, reject |
| `now > exp` | Expired, reject |
| `exp` absent | Reject per Orders policy; RFC does not require the field |
| `exp` is a strange String | Reject wrong type/profile |
| `exp` is milliseconds treated as seconds | Test detects wrong units |
| `nbf` in the future | Do not accept when RS policy/AS contract requires validity from nbf |
| `iat` far in the future | Alert/reject per profile; do not use as exp |
| Clock skew exceeds margin | Test clock-health/freshness, do not bypass security |

### 9.2. `exp` equal to now

```java
Instant exp = Instant.parse("2030-01-01T00:00:00Z");
Instant now = Instant.parse("2030-01-01T00:00:00Z");

boolean valid = now.isBefore(exp); // false
```

Do not use `!now.isAfter(exp)` and accidentally accept at the exact moment of expiry.

### 9.3. Clock skew

AS and RS should synchronize clocks; if leeway is permitted, it must be clearly defined in policy and tests. **Do not silently extend `exp`** just to make a test “green”. For caching, one should usually **subtract a safety margin from TTL** to avoid caching past expiry.

### 9.4. Test clock injection

Use `Clock.fixed` or a `MutableTestClock` in policy/TTL code; do not write tests relying on `Thread.sleep(60000)` because they are slow/flaky and fail to cover boundaries adequately.

## 10. Testing issuer and audience: active does not mean right RS

Suppose the AS issues a token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "payments:read",
  "exp": 1893456900
}
```

Orders receiving this token must **reject** it even though the AS says active. That is the goal of **resource-specific access tokens**.

### 10.1. Issuer cases

- Valid `iss`, exact match with the trusted issuer.
- Missing `iss` under the Orders contract → reject.
- `iss` different from the trusted issuer → reject.
- `iss` with a different trailing slash/case not permitted by the contract → do not arbitrarily normalize.
- Token belongs to AS B while the RS route only trusts AS A → do not send the token to a client-chosen AS.
- AS URL config subject to SSRF via `X-Issuer` or unverified metadata → test fails.

### 10.2. Audience cases

- `aud` is String `orders-api` if the AS adapter/profile supports it → accept.
- `aud` is a collection containing `orders-api` → accept.
- `aud` is only `billing-api` → reject.
- `aud` empty/missing/wrong type → reject per Orders contract.
- `aud=["orders-api","billing-api"]` → accept only when the AS/RS contract permits multi-audience; scope and policy remain separate.
- `aud` with different uppercase/lowercase literal → do not treat as equal if the contract does not permit it.

### 10.3. Audience check is distinct from scope check

A token with `aud=billing-api` yet `scope=orders:read` is still invalid for Orders if the issuer/audience contract does not allow it. Tests must keep the audience validator **independent** from the scope mapper.

## 11. Testing scope → GrantedAuthority without privilege escalation

Spring Security opaque Resource Server typically uses authorities of the form `SCOPE_<scope>`, for example:

```text
AS verified:
    scope = "orders:read orders:write"

Spring principal authorities:
    SCOPE_orders:read
    SCOPE_orders:write
```

There is **no** reason to create `ROLE_ADMIN` from `client_id`, `username`, email, an HTTP header, or token `active:true`.

### 11.1. Scope boundary tests

| Scope | `GET /api/orders` requiring read | `POST /api/orders` requiring write |
| --- | --- | --- |
| `orders:read` | Pass scope check | Deny scope check |
| `orders:write` | Deny if route requires read specifically | Pass scope check |
| `orders:read orders:write` | Pass | Pass |
| `orders:reader` | Deny | Deny |
| `ORDERS:READ` | Deny if names are case-sensitive | Deny |
| `payments:approve` | Deny | Deny |
| Missing/empty | Deny | Deny |

Actual read/write operations still depend on object/tenant/domain policy, not just authority.

### 11.2. Exact matching, not substring search

**Wrong:** `scopeString.contains("orders:read")`, because `orders:reader` also contains the prefix `orders:read`.

**Right:** parse space-separated tokens per contract and then compare using **exact equals**. A scope may contain characters allowed by OAuth scope-token syntax that are broader than project naming conventions; if applying a custom regex, declare it as **application policy**, not a global RFC requirement.

### 11.3. Do not use `hasRole("orders:read")`

`hasRole` has a default role prefix in Spring Security, which is not the same as `hasAuthority("SCOPE_orders:read")`. Route configuration tests must follow the exact semantics of the API in use and Spring version. Avoid creating `ROLE_orders:read` and confusing it with an OAuth scope.

## 12. Testing principal: user token differs from Client Credentials token

Not every access token represents a human user.

**User flow:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

**Client Credentials workload flow:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "reports-batch-worker",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900
}
```

### 12.1. What to test

- User flow uses `(iss, sub)` if the contract defines a stable human subject.
- Workload flow uses `(iss, client_id)` or a workload subject contract; do not fabricate `sub=guest`.
- `client_id` in a user flow is the OAuth client app, not implicitly the end user.
- `sub` may be used by the AS for multiple token profiles; do not rely solely on field presence to guess the grant type, use the **AS token profile contract**.
- If an RS route is only for user tokens, an active workload token must still be rejected by policy.
- If a route is only for workload tokens, an active user token is not automatically sufficient.
- The same `sub` string from two issuers is not the same identity; cache/Directory keys must be namespaced by issuer.

## 13. Preparing a Spring Boot Resource Server for testing

The Orders API example uses opaque token introspection and JUnit 5. The following dependencies are illustrative: the project must lock compatible versions in dependency management/BOM; in particular, `org.wiremock:wiremock` requires an explicit version declaration if the BOM in use does not manage that artifact.

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

### 13.1. AS connection properties

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

`client-id` and `client-secret` are the **RS credentials used to call AS introspection**, not an end-user token. Inject them via a secret manager/runtime, and do not commit real secrets into code or fixtures.

### 13.2. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(
            HttpSecurity http,
            OpaqueTokenIntrospector validator) throws Exception {

        return http
            .securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(validator)))
            .build();
    }
}
```

Routes outside `/api/orders/**` need their own chain or default-deny. Test chain ordering; a broad `permitAll` route can match before protected endpoints. CSRF must be evaluated based on whether the app uses bearer-only or browser cookies/sessions; **do not disable CSRF application-wide just to make a POST test pass**.

### 13.3. A custom bean can replace auto-configuration

When an app provides its own `OpaqueTokenIntrospector` bean, Spring Boot may not create the default AS-backed bean. Avoid writing `@Bean custom(OpaqueTokenIntrospector delegate)` with an unqualified dependency of the same type, as that can cause a circular dependency. Create the AS-backed delegate explicitly, wrap it with the validator, and test startup and the actual filter chain.

## 14. Java: post-introspection validator

This layer **does not verify `active` itself**. It **requires** a trusted delegate to have performed RFC 7662 and returned `OAuth2AuthenticatedPrincipal` only if the token is active. It checks issuer/audience/expiry, rejects bound tokens in a Bearer-only profile, and maps valid scopes for Orders.

```java
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersActiveValidator
        implements OpaqueTokenIntrospector {

    private static final Set<String> ORDER_SCOPES =
        Set.of("orders:read", "orders:write");

    private final OpaqueTokenIntrospector asDelegate;
    private final Clock clock;
    private final String trustedIssuer;
    private final String expectedAudience;

    public OrdersActiveValidator(
            OpaqueTokenIntrospector asDelegate,
            Clock clock,
            String trustedIssuer,
            String expectedAudience) {
        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.clock = Objects.requireNonNull(clock);
        this.trustedIssuer = Objects.requireNonNull(trustedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        if (trustedIssuer.isBlank() || expectedAudience.isBlank()) {
            throw new IllegalArgumentException(
                "Issuer and audience must be configured");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing token");
        }

        // AS-backed delegate PHẢI reject active:false và AS outage.
        OAuth2AuthenticatedPrincipal verified =
            asDelegate.introspect(token);

        if (verified == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }
        Object rawIssuer = verified.getAttribute("iss");
        if (!(rawIssuer instanceof String issuer)
                || !trustedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException("Wrong issuer");
        }
        if (!audienceMatches(
                verified.getAttribute("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        Instant exp = parseExpiry(verified.getAttribute("exp"));
        if (exp == null || !clock.instant().isBefore(exp)) {
            throw new BadOpaqueTokenException(
                "Missing or expired token exp");
        }

        // Bearer-only illustrative policy. Bound token phải dùng
        // pipeline request-level proof verification riêng.
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token needs proof");
        }

        String subject = asString(verified.getAttribute("sub"));
        String clientId =
            asString(verified.getAttribute("client_id"));
        String name = subject != null ? subject : clientId;

        if (name == null) {
            throw new BadOpaqueTokenException(
                "Expected trusted subject or client_id");
        }

        Set<String> scopes =
            parseScopes(verified.getAttribute("scope"));
        Set<String> allowed = new LinkedHashSet<>();
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : ORDER_SCOPES) {
            if (scopes.contains(scope)) {
                allowed.add(scope);
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }

        // Không copy full AS response, email/username/ROLE_ADMIN.
        Map<String, Object> attrs = new LinkedHashMap<>();
        attrs.put("iss", trustedIssuer);
        attrs.put("aud", List.of(expectedAudience));
        attrs.put("exp", exp);
        attrs.put("scope", String.join(" ", allowed));
        if (subject != null) attrs.put("sub", subject);
        if (clientId != null) attrs.put("client_id", clientId);

        return new DefaultOAuth2AuthenticatedPrincipal(
            name, attrs, authorities);
    }

    static boolean audienceMatches(Object raw, String expected) {
        if (raw instanceof String s) return expected.equals(s);
        if (raw instanceof Collection<?> collection) {
            return collection.stream().anyMatch(
                entry -> entry instanceof String s &&
                    expected.equals(s));
        }
        return false;
    }

    static Instant parseExpiry(Object raw) {
        try {
            if (raw instanceof Instant exp) return exp;
            if (raw instanceof Long s)
                return Instant.ofEpochSecond(s);
            if (raw instanceof Integer s)
                return Instant.ofEpochSecond(s.longValue());
        } catch (DateTimeException ex) {
            throw new BadOpaqueTokenException("Invalid expiry");
        }
        return null;
    }

    static Set<String> parseScopes(Object raw) {
        if (raw == null) return Set.of();

        Set<String> result = new LinkedHashSet<>();
        if (raw instanceof String s) {
            if (s.isBlank()) return result;
            for (String scope : s.trim().split(" +")) {
                validateScope(scope);
                result.add(scope);
            }
            return result;
        }
        if (raw instanceof Collection<?> values) {
            for (Object item : values) {
                if (!(item instanceof String scope)) {
                    throw new BadOpaqueTokenException(
                        "Invalid scope representation");
                }
                validateScope(scope);
                result.add(scope);
            }
            return result;
        }
        throw new BadOpaqueTokenException(
            "Invalid scope metadata type");
    }

    private static String asString(Object raw) {
        return raw instanceof String s && !s.isBlank()
            ? s : null;
    }

    private static void validateScope(String s) {
        // Orders naming policy, HẸP hơn RFC 6749 scope-token.
        if (!s.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException(
                "Invalid Orders scope syntax");
        }
    }
}
```

### 14.1. Do not expect the principal to necessarily contain `active`

An AS-backed `OpaqueTokenIntrospector` typically checks `active:true` before returning `OAuth2AuthenticatedPrincipal`, yet the `active` field may no longer remain in `principal.getAttributes()` depending on the implementation. Tests must verify that **the delegate returns a principal only for active true**, rather than forcing every principal to contain `active=true` as a required attribute.

### 14.2. Why does the wrapper validate further?

AS `active:true` may belong to another resource. RFC 7662 does not require every AS to return `iss`/`aud`/`exp`, but the **Orders contract requires them**. Without that evidence, authentication for Orders must not succeed. The validator may **narrow** privileges via scope intersection, never add ungranted scopes.

### 14.3. Do not put test stubs into production

```java
OpaqueTokenIntrospector unsafe = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "admin",
        Map.of("scope", "orders:read orders:write"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:write")));
```

This is an **anti-pattern**: any garbage token becomes a principal. Unit fake delegates must exist only in tests; the production bean must always use an AS-backed verifier.

### 14.4. Scope of the illustrative validator

The example covers only a bearer-only profile, does not check `nbf`/`iat` or other token lifecycle rules, does not bound metadata/HTTP body size, and does not include caching. Production requires its own contract, bounds, proof verifier, and error translation. The scope regex is only Orders' naming convention, not an RFC syntax applied to every OAuth ecosystem.

## 15. Unit tests: an active token still must not escalate privileges

Use JUnit 5 and synthetic verified principals without calling AS HTTP.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import static org.junit.jupiter.api.Assertions.*;

class OrdersActiveValidatorTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");
    private static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    static OAuth2AuthenticatedPrincipal metadata(
            Object audience, String scope, Instant exp) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", audience,
                "sub", "user-42",
                "scope", scope,
                "exp", exp),
            List.of(new SimpleGrantedAuthority("ROLE_ADMIN")));
    }

    static OrdersActiveValidator validator(
            OpaqueTokenIntrospector delegate) {
        return new OrdersActiveValidator(
            delegate, CLOCK,
            "https://auth.example.test", "orders-api");
    }

    @Test
    void activeReadMapsOnlyReadAndDoesNotCopyAdminRole() {
        var result = validator(token -> metadata(
            List.of("orders-api"), "orders:read",
            NOW.plusSeconds(300))).introspect("T_ACTIVE_READ");

        Set<String> auth = result.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(Collectors.toSet());

        assertEquals(Set.of("SCOPE_orders:read"), auth);
        assertFalse(auth.contains("ROLE_ADMIN"));
        assertFalse(auth.contains("SCOPE_orders:write"));
        assertEquals("user-42", result.getName());
    }

    @Test
    void wrongAudienceRejectsDespiteActiveDelegate() {
        assertThrows(BadOpaqueTokenException.class, () ->
            validator(token -> metadata(
                List.of("billing-api"), "orders:read",
                NOW.plusSeconds(300)))
            .introspect("T_ACTIVE_WRONG_AUD"));
    }

    @Test
    void expiresAtExactBoundaryRejects() {
        assertThrows(BadOpaqueTokenException.class, () ->
            validator(token -> metadata(
                List.of("orders-api"), "orders:read", NOW))
            .introspect("T_EXPIRED"));
    }

    @Test
    void similarScopeDoesNotMatchRead() {
        var result = validator(token -> metadata(
            List.of("orders-api"), "orders:reader",
            NOW.plusSeconds(300))).introspect("T_SIMILAR");
        assertTrue(result.getAuthorities().isEmpty());
    }

    @Test
    void delegateInactiveFailureNeverCreatesPrincipal() {
        AtomicInteger calls = new AtomicInteger();
        var validator = validator(token -> {
            calls.incrementAndGet();
            throw new BadOpaqueTokenException("AS says inactive");
        });
        assertThrows(BadOpaqueTokenException.class, () ->
            validator.introspect("T_INACTIVE"));
        assertEquals(1, calls.get());
    }
}
```

### 15.1. Assertions not to skip

- Wrong issuer/audience/exp rejected before creating authorities.
- `orders:reader` does not become `orders:read`.
- Missing scope produces **no scope authorities**, not default read.
- Delegate `ROLE_ADMIN` is not copied into Orders.
- Exp equal to `now` is rejected.
- Delegate inactive/error does not create a principal.
- Principal name is based on verified identity, not an HTTP header.
- Passing scope **does not replace** tenant/order ownership policy.

### 15.2. Testing missing attributes without crashing the fixture

`Map.of` does not allow null, so to test missing `iss`, `aud`, or `exp`, create a mutable `HashMap` and `remove(field)` before constructing the principal. If the fixture throws a NullPointerException from `Map.of("exp", null)`, that does **not** prove the validator handles missing metadata properly.

## 16. HTTP contract tests with WireMock-style AS

This layer verifies the **actual RFC 7662 POST** of the AS-backed delegate. HTTP loopback is only suitable for isolated testing and does not prove production TLS trust.

### 16.1. Positive test `active:true`

Example with the common WireMock 3.x API:

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import java.time.Instant;
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.*;

class IntrospectionHttpContractTest {
    @Test
    void activeTrueFromAsReturnsPrincipal() {
        WireMockServer as = new WireMockServer(
            wireMockConfig().dynamicPort());
        as.start();
        try {
            long exp = Instant.now()
                .plusSeconds(300).getEpochSecond();

            String json = """
                {
                  "active": true,
                  "iss": "https://auth.example.test",
                  "sub": "user-42",
                  "aud": ["orders-api"],
                  "scope": "orders:read",
                  "exp": %d
                }
                """.formatted(exp);

            as.stubFor(post(urlEqualTo("/introspect"))
                .willReturn(okJson(json)));

            OpaqueTokenIntrospector delegate =
                new NimbusOpaqueTokenIntrospector(
                    as.baseUrl() + "/introspect",
                    "orders-rs",
                    "synthetic-test-secret");

            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect("synthetic-active-token");

            assertNotNull(principal);
            assertEquals("user-42",
                principal.getAttribute("sub"));

            as.verify(1, postRequestedFor(
                urlEqualTo("/introspect"))
                .withRequestBody(
                    containing("token=synthetic-active-token")));
        } finally {
            as.stop();
        }
    }
}
```

Some Spring Security versions have replaced/deprecated `NimbusOpaqueTokenIntrospector`; check the Javadoc and substitute the implementation supported by your actual version. The test above only proves the HTTP contract with the **AS stub**, not that the production AS actually issues or revokes tokens.

### 16.2. Negative test `active:false`

```java
// Trích đoạn trong test đã có WireMockServer as đang chạy.
as.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("{\"active\":false}")));

OpaqueTokenIntrospector delegate =
    new NimbusOpaqueTokenIntrospector(
        as.baseUrl() + "/introspect",
        "orders-rs", "synthetic-test-secret");

assertThrows(BadOpaqueTokenException.class, () ->
    delegate.introspect("synthetic-inactive-token"));
```

Import `BadOpaqueTokenException` according to your Spring Security version. Other implementations may throw a different subclass exception in the OAuth2 authentication family; **assert the invariant that no authenticated principal is returned**, without relying solely on an unstable exception class.

### 16.3. Important HTTP assertions

Test `POST`, `Content-Type: application/x-www-form-urlencoded`, proper form-encoding of the token (especially `+`, `&`, `=`), proper caller authorization scheme, and endpoint from trusted config. Test wrong caller credentials → HTTP 401; this error is **not an inactive-token verdict**. Test malformed JSON, `active:"true"`, and HTTP 429/503/timeout → no principal created. Do not write raw tokens/secrets to logs.

### 16.4. Attaching the wrapper after the HTTP delegate

AS stub returns `active:true` with `aud=billing-api`: the HTTP delegate may return a principal, yet `OrdersActiveValidator` **must reject** it. With `aud=orders-api`, future `exp`, and scope `orders:reader`: the validator may return a principal without `SCOPE_orders:read`, and the GET route must return 403.

## 17. Spring Security Test helper `opaqueToken()`: use within its proper scope

Spring Security Test has the `opaqueToken()` post-processor that creates a synthetic authentication in MockMvc:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Trong Spring-enabled MockMvc test với business fixture hợp lệ.
mockMvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

**`with(opaqueToken())` typically pre-populates Authentication in the test SecurityContext**, without necessarily sending a Bearer HTTP header or calling the AS-backed introspector. It tests route/authority/method policy, and **does not** prove the AS returned active true, false is rejected, caller credentials/TLS are used, or revocation/caching works.

Similarly, `@WithMockUser` typically creates a `UsernamePasswordAuthenticationToken` rather than an opaque-token principal; it can check role rules, but it is not an end-to-end token test. When a controller uses `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`, use synthetic `opaqueToken()` for unit-ish MVC tests and **Bearer HTTP integration** for the real verification path.

## 18. MockMvc through the real Bearer filter

An HTTP integration test needs to go through **BearerTokenAuthenticationFilter → AuthenticationProvider → AS-backed OpaqueTokenIntrospector → OAuth2AuthenticatedPrincipal → authorization**.

### 18.1. Test flow

```mermaid
sequenceDiagram
    autonumber
    participant T as JUnit/MockMvc
    participant RS as Spring Orders Resource Server
    participant AS as WireMock / Test AS
    T->>AS: Stub active=true for T_ACTIVE_READ
    T->>RS: GET /api/orders/123 + Authorization Bearer T
    RS->>AS: POST /introspect T with RS caller credential
    AS-->>RS: active=true, aud=orders-api, scope=orders:read, exp
    RS->>RS: Validate issuer/aud/exp, map SCOPE_orders:read
    RS->>RS: Check order/tenant ownership
    RS-->>T: 200 for authorized test order
    T->>AS: Verify introspection request count and body
```

### 18.2. HTTP assertions

```java
// PSEUDOCODE: Spring Boot @SpringBootTest + @AutoConfigureMockMvc,
// real SecurityFilterChain, AS HTTP stub và Orders domain fixtures.
// Không dùng .with(opaqueToken()) trong các requests này.

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-read"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-read"))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-inactive"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/other-tenant-order")
        .header("Authorization", "Bearer synthetic-active-read"))
    .andExpect(status().isForbidden());
```

This is a **test harness fragment**, without full controller/config. You must wire the AS stub URL into the test bean and verify that the introspector actually uses that stub. Wrong-tenant may return 404 instead of 403 depending on the API's data disclosure policy.

### 18.3. Warning: POST 403 may be due to CSRF

If Spring Security enables CSRF for POST routes, the request may be blocked before the scope check. To test `insufficient_scope`, keep a valid CSRF token **if application policy requires it** and use an object fixture with valid ownership. Do not disable CSRF across every system just because one test fails.

### 18.4. Warning: permitAll can mask introspection

A public GET route will return 200 even without a token; negative tests for **no Authorization** and **inactive token** on the exact endpoint are mandatory. If the AS HTTP stub receives no requests while active tests still pass, inspect SecurityFilterChain matcher ordering, permitAll, and injected test principals.

## 19. Testing active:true with wrong or missing metadata

Create independent AS stubs:

| AS verdict | Metadata difference | Orders expected |
| --- | --- | --- |
| true | wrong `iss` | Reject |
| true | missing `iss`, required by Orders | Reject per local contract |
| true | `aud=["billing-api"]` | Reject |
| true | `aud` missing or malformed | Reject per local contract |
| true | `exp` expired | Reject |
| true | `exp` equals now | Reject |
| true | `scope="orders:reader"` | Do not grant read |
| true | `scope` absent | Do not grant default scope |
| true | `scope` has Billing role | Do not map Billing grant to Orders |
| true | both `sub`/`client_id` absent | Reject if identity is required |
| true | `cnf` with Bearer-only verifier | Reject bound token or use PoP-aware pipeline |
| true | future `nbf` | Reject if contract requires `nbf` |
| true | PII fields outside allowlist | Do not expose/copy into public response |
| true | `active` as String `"true"` | Protocol/schema error |

**Note:** RFC 7662 does not mandate `iss/aud/exp/scope/sub`. “Reject” here comes from the **Orders AS–RS contract** and the example's resource policy. Do not blame the AS for an RFC violation just because an optional field is absent.

### 19.1. Data type tests

- `active` must be boolean.
- `exp` on the RFC wire is NumericDate Unix seconds; a Java adapter may normalize it to `Instant`.
- `aud` is usually String or collection per adapter/profile; do not accept an unexpected Map as audience.
- `scope` is a space-delimited string per RFC; a Java adapter may normalize it into a collection.
- Do not use `String.valueOf(null)`, `toString()`, or truthy conversion to grant privileges from malformed metadata.

### 19.2. Bounds tests

An AS response may be faulty or attacked if a proxy/AS is compromised: test maximum JSON size, collection lengths, scope count, subject length, nested claims depth, read timeout, and HTTP status/headers. Do not dump raw tokens or full responses into error logs when the parser rejects.

## 20. Testing HTTP error taxonomy and fail-closed

Test each error at both the **AS HTTP contract** and the **RS protected route**:

| Situation | Trustworthy token verdict? | Correct behavior |
| --- | --- | --- |
| AS HTTP 200 `active:true`, metadata meets contract | Has active evidence | Create principal then check authorization |
| AS HTTP 200 `active:false` | Inactive | Do not create principal |
| AS HTTP 401 due to wrong RS caller secret | No | Alert caller authentication, fail closed |
| AS HTTP 403 because caller lacks introspect permission | No | Do not leak metadata or grant principal |
| AS HTTP 429 | No | Do not cache as active/inactive |
| AS HTTP 500/503 | No | Fail closed on cache miss/expired |
| AS timeout | No | Bounded timeout/retry, do not create principal |
| AS TLS trust failure | No | Do not disable hostname/CA verification |
| AS malformed JSON | No | Do not trust response |
| AS returns `active:"true"` | No | Reject schema |
| AS returns valid active, missing scope | Active | Authentication may pass, but protected route 403 |
| AS returns valid active, wrong audience | Invalid for Orders | Reject at RS |
| Cached positive still fresh within TTL | Finite prior evidence | Use only per policy, do not extend |
| Cached positive expired and AS down | No fresh evidence | Fail closed |

### 20.1. Do not cache an AS outage as `active:false`

An AS timeout is not an authoritative inactive token verdict. If the app turns every exception into inactive, it skews audits, can falsely negative-cache, and hides outages. Use separate reason enums for `inactive`, `caller_auth_failed`, `as_unavailable`, and `protocol_error`.

### 20.2. 401/403/503 of the protected API

- Token inactive/expired/wrong context: usually 401 or error per the Bearer entry point.
- Active, valid context, but missing scope: usually 403 `insufficient_scope` per RFC 6750 when appropriate.
- Wrong tenant/owner: 403 or 404 per privacy policy.
- AS unavailable: may be 503 via custom translation; **do not claim Spring always returns 503 by default**.

More important than the status code is that **no protected business operation executes when evidence is lacking**. Tests must assert side effects/DB writes equal 0 when auth is denied.

## 21. Testing positive caching of active responses

If the RS caches `active:true` introspection results, a token can be accepted from **non-expired evidence** without calling the AS on every request. This is a trade-off between latency/AS load and revocation lag.

### 21.1. TTL formula

Suppose a token has `exp` and policy limits `ttlRs`, `ttlAs` (if present in the AS contract), `ttlRisk`, `margin`:

\[
TTL_{\mathrm{active}} \leq
\max\left(0, \min\left(
ttlRs, ttlAs, ttlRisk, exp-now-margin
\right)\right)
\]

If `ttlAs` is not published, do not invent a “standard” AS number in code; take the min of the remaining **authoritative** limits. For a cache holding a membership-enriched principal, **membership TTL** must also be factored in.

### 21.2. Cases to test

```text
Same token T, no cache entry:
    AS called once, valid active result cached under TTL.

Same T, within TTL:
    Cache hit, AS call count unchanged.

Different token T2:
    Separate HMAC key; AS called for T2.

T near exp:
    Cache TTL shortened; never exceeds exp.

T exp reached:
    Cache entry rejected even if backend eviction delayed.

T revoked after cache insert:
    Cache may be stale until deadline; measure SLA.

T cache expired, AS active=false:
    No new positive cache entry; request denied.

T cache expired, AS timeout:
    Fail closed; never extend stale active.

AS HTTP 503:
    No active/negative verdict created from transport error.
```

### 21.3. Cache deadline must be absolute

If a Redis L2 entry created at 10:00:00 with `cacheUntil=10:00:05` is read by another pod's L1 at 10:00:04, then **the maximum remaining L1 TTL is one second**—it must not initialize a fresh 5 seconds. Test not only Redis TTL but also the absolute timestamp guard.

### 21.4. Cache key must not contain the raw token

A key can be:

```text
trusted_issuer + ":" +
rs_caller_identity + ":" +
expected_audience + ":" +
token_profile + ":" +
policy_version + ":" +
HEX(HMAC_SHA256(cache_secret, raw_token))
```

Test that cache keys do not contain the raw bearer token; use a dedicated HMAC secret for caching, not derived from the AS caller secret. With multiple RSs, keys/ACLs must separate Orders/Billing/Reports to prevent taking Orders `active:true` to grant access at Billing.

### 21.5. Warning: `active:true` does not mean caching is always allowed

An AS may have its own caching contract or return `Cache-Control: no-store` with HTTP semantics; do not build a cache that violates policy. If the AS prohibits caching or the resource requires fresh state, tests must verify **no positive caching**.

## 22. Testing revocation and eventual consistency

### 22.1. Test timeline

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client
    participant RS as Orders RS
    participant AS as Authorization Server
    CL->>RS: Bearer T lúc t0
    RS->>AS: Introspect T
    AS-->>RS: active=true
    Note over RS: Positive cache deadline t0+5s
    CL->>AS: Authorized token revoke at t1
    AS-->>CL: Revoke acknowledged
    CL->>RS: Reuse T lúc t1+1s
    Note over RS: Có thể stale trong TTL policy
    CL->>RS: Reuse T after cache deadline
    RS->>AS: Re-introspect T
    AS-->>RS: active=false
    RS-->>CL: Reject
```

**Do not write tests requiring the RS to deny immediately** when system policy intentionally allows a 5-second cache TTL, unless reliable push invalidation or strong consistency meets that requirement. Measure against the **committed SLO**; if the SLO is 1 second while a 5-second TTL has no invalidation, that is an architectural issue to fix, not a test to “relax”.

### 22.2. AS active false does not automatically guarantee every RS has denied

If an RS holds a cached active entry or an AS replica is stale, the primary AS may return false while an RS in another region still accepts. E2E tests need:
1. Revoke commit timestamp.
2. AS read replica responses.
3. Requests at each RS pod/region.
4. First deny timestamp per region.
5. Max lag and outliers against the SLO.
6. Cache invalidation event delivery/loss if present.

### 22.3. Stale-fill race test

```text
1. AS stub receives introspection and delays active=true response.
2. AS authoritative store commits revoke T.
3. Cache invalidation removes positive entry T.
4. Release delayed active=true response to an RS instance.
5. Observe whether RS writes stale positive entry after invalidation.
6. If state_version/tombstone/fencing exists, assert it blocks stale SET.
7. Otherwise document residual stale window and risk policy.
```

RFC 7662 **does not require the AS to return a monotonic version**. Do not attach a made-up `state_version=1` invented by the RS and claim AS replica staleness is solved.

### 22.4. Clock, sleep, and test flakiness

Use controllable clocks/tickers and deterministic barriers for TTL/revoke; avoid long `Thread.sleep` calls and reliance on wall clock. Integration tests can use bounded eventual assertions with clear timeouts, but **never use unbounded “eventually”** that lets the system pass even while violating the revoke SLO.

## 23. Multiple Resource Servers: active at Orders does not prove active at Billing

An AS can restrict introspection responses by **authenticated RS caller**. Even with the same token string:
- `orders-rs` is permitted to see Orders metadata.
- `billing-rs` may not be allowed to query an Orders token or may see different metadata.
- `reports-rs` has its own workload/profile.

### 23.1. Testing the right trust context

| Fixture | Orders | Billing | Reports |
| --- | --- | --- | --- |
| Token audience Orders only | May accept after policy | Reject | Reject |
| Token audience Billing only | Reject | May accept after policy + mTLS | Reject |
| Token audience Reports only | Reject | Reject | May accept per workload policy |
| Multi-audience token | Check exact audience + scope | Check exact audience + proof | Check exact audience + scope |
| Same token, different AS caller | Do not arbitrarily share principal | Do not read Orders cache | Do not read Billing cache |

### 23.2. Testing cache isolation

- Same token string, different issuer → different cache keys.
- Same token, different RS caller/audience → different cache keys.
- Policy version changes → old cache entries unused.
- An Orders cached principal with `SCOPE_orders:read` cannot be passed as-is to Billing.
- A shared Redis cluster can be used only with per-RS namespaces, ACLs, and verified metadata projection.
- Cross-region caches must not reset the absolute deadline when transferring entries.

### 23.3. Issuer routing is a server decision

An opaque token may contain no parseable issuer. Do not take a client-asserted `X-Issuer` to send raw tokens to arbitrary AS URLs; test against SSRF/token exfiltration. Multi-AS setups need a trusted registry/routing or explicitly configured chains.

## 24. Active token and mTLS/DPoP: verify proof on every request

`active:true` on a sender-constrained token is **not enough**. The AS may return `cnf` metadata, for example:

**mTLS-bound token:**

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {"x5t#S256": "BASE64URL_CERT_THUMBPRINT"}
}
```

**DPoP-bound token:**

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_JWK_THUMBPRINT"}
}
```

### 24.1. mTLS-bound test cases

- Active token, `cnf.x5t#S256` matches the verified client certificate on the request → profile may pass.
- Certificate mismatch → reject even if active.
- Certificate missing → reject on bound route.
- Client self-asserts `X-Client-Cert` without gateway verification → reject.
- A valid client cert on the `RS→AS` introspection caller connection **does not prove** the `Client→RS` token was presented by the right sender.

### 24.2. DPoP test cases

- Valid proof signature/JWK, matching `cnf.jkt`, valid `htm`/`htu`/`iat`/`ath`, unused `jti` → eligible.
- `ath` does not match access token → reject.
- Proof method/URL mismatch → reject.
- `jti` replay within window → reject (must test across RS instances if the store is distributed).
- Missing proof/invalid signature → reject.
- Cache hit for token metadata yet wrong new proof → still reject.

### 24.3. Limitation of `OpaqueTokenIntrospector.introspect(String)`

The interface receives only the token string and does not inherently have the current request's verified TLS certificate or DPoP proof. The token cache can hold binding metadata, while **proof validation must run in the request pipeline**. For example, `OrdersActiveValidator` in section 14 proactively rejects `cnf` in a Bearer-only profile to avoid accidental downgrade.

## 25. Testing resilience and token spraying

### 25.1. Concurrent failures

| Situation | Assertion |
| --- | --- |
| AS down and no fresh cached evidence | Fail closed |
| AS down yet positive cache still within valid TTL | May use per policy; do not extend |
| Redis down, AS healthy | Can introspect directly |
| Both Redis and AS down | Do not create successful Authentication |
| Consecutive AS 429s | Bounded retry; no retry storm |
| AS 401 wrong caller credential | Alert, do not silently accept |
| HTTP timeout exceeds deadline | Do not enter business handler |
| 1,000 requests same token | Local single-flight can reduce duplicate AS calls |
| 1,000 distinct token strings | Rate/inflight limits protect the AS |
| AS response malformed/huge | Parser rejects/limits |
| L1 cache stale after L2 invalidate | Absolute cacheUntil still respected |
| AS replica stale after revoke | Test measures end-to-end lag |

### 25.2. Single-flight does not protect against random tokens

Cache `get(key, loader)` can coalesce requests for the same token within **one cache instance/JVM**; it does not coalesce across pods and has no effect on 1,000 distinct tokens. Test rate limits/AS caller quotas/deadlines separately.

### 25.3. Do not fail-open to improve availability

Do not do this:

```java
try {
    return asDelegate.introspect(token);
} catch (Exception ex) {
    return fakeActivePrincipal("fallback-admin"); // CỰC KỲ SAI
}
```

Intentionally trigger an AS timeout in a test and assert that **business writes do not occur**. If the app has a degraded mode, it can only serve unauthenticated routes or use evidence **already permitted by policy and still fresh**, never synthesize new grants.

## 26. Privacy, logging, and test artifacts

### 26.1. Do not use production tokens for testing

Test tokens must come from a test AS environment or synthetic stub. Do not paste access tokens into source code, issue trackers, chat, or test reports. Do not enable debug logging that leaks `Authorization: Bearer` or RS caller `Authorization: Basic`.

### 26.2. Common places tokens leak during testing

- WireMock request journals, error messages, and test snapshots.
- HTTP proxy logs, service mesh access logs, APM spans.
- Unit test assertion failures printing full response dumps.
- Redis keys and cache values.
- CI uploads of HTTP traces.
- JUnit XML reports containing bearer headers.
- Metrics labels for `sub`, token fingerprint, `jti`, or DPoP proof `jti`.

### 26.3. Appropriate structured log

```json
{
  "event": "opaque_token_validation",
  "resource_server": "orders",
  "as_alias": "auth-test",
  "outcome": "active_verified",
  "cache_tier": "none",
  "policy_version": "orders-v7",
  "request_id": "req-531"
}
```

Do not write raw tokens, full `OAuth2AuthenticatedPrincipal`, email, `sub`, or HMAC fingerprints into logs or metric labels. If auditing requires identity, use an audit store with dedicated ACLs and retention.

### 26.4. Automated redaction testing

Send a synthetic marker `TOKEN_TEST_SECRET_MARKER` in a request, run the test flow, and verify logs/traces/artifacts redacted or omitted the marker. **Do not verify by dumping entire logs containing secrets to stdout/CI reports**; test output should only report which path leaked and a safe error code.

## 27. Observability: measuring both token verdict and access permissions accurately

A good test suite needs metrics aligned with **security semantics**, not just HTTP 200 or AS QPS.

| Illustrative metric | Safe dimensions | Purpose |
| --- | --- | --- |
| `oauth_introspection_requests_total` | AS alias, caller alias, outcome | AS verdicts and errors |
| `oauth_introspection_duration_seconds` | AS alias, RS | p50/p95/p99 |
| `oauth_active_token_verifications_total` | RS, token profile | Active verifications |
| `oauth_validation_rejections_total` | RS, reason enum | Issuer/audience/exp/schema |
| `oauth_scope_denials_total` | route group, reason | Active yet missing scope |
| `oauth_as_caller_auth_failures_total` | AS alias, RS | AS 401/403 caller |
| `oauth_as_transport_errors_total` | AS alias, error class | 429/503/timeout/TLS |
| `oauth_positive_cache_hits_total` | RS, cache tier | Fresh cache hits |
| `oauth_positive_cache_stale_rejects_total` | RS, tier | Expired evidence blocked |
| `oauth_revoke_enforcement_lag_seconds` | RS, region | AS commit revoke → RS deny |
| `oauth_sender_proof_failures_total` | RS, proof type | DPoP/mTLS rejects |
| `oauth_introspection_inflight` | RS, AS alias | Capacity protection |
| `oauth_domain_denials_total` | route group, reason | Object/tenant checks |

Do not use raw tokens, `sub`, `jti`, tenant, email, DPoP proof `jti`, or HMAC fingerprints as Prometheus labels. Those values can expose/correlate identities and explode cardinality.

### 27.1. HTTP 200 is not an “active token” metric

An API 200 can come from `permitAll`, mock Authentication, a fresh cache hit, or AS-backed introspection. When instrumenting an RS, record a safe source category (`as_verified`, `cache_hit`, `mock_test_only`) and policy outcome without exposing the token.

### 27.2. Measuring revoke end-to-end

```text
t0 = AS commit revoke T
t1 = first observed deny at Orders Singapore
t2 = first observed deny at Orders Frankfurt
t3 = first observed deny at Billing Virginia

Measured global revoke enforcement lag =
    max(t1, t2, t3) - t0
```

Synthetic probes must run frequently enough, with synchronized clocks, tracking p95/p99/max; do not treat a single AS active:false as proof that every RS is denying.

### 27.3. Acceptance criteria per risk policy

A read-only API may allow a short positive caching TTL, while a payment endpoint may require fresh introspection. Tests must verify the **actual SLO approved by the owner**, rather than treating seconds in an article as a universal standard.

## 28. Matrix of 80 active-token test cases

This table describes **test requirements to implement**, not a claim of having run 80 automated tests. When added to CI, each ID needs a test name, fixture, layer, expected outcome, owner, and evidence.

| # | Situation | Expected assertion |
| ---: | --- | --- |
| 1 | AS HTTP 200 + `active:true` | Verified active candidate |
| 2 | AS HTTP 200 + `active:false` | No authenticated principal returned |
| 3 | AS HTTP 200 missing `active` | Reject response |
| 4 | AS `active:"true"` as String | Reject wrong type |
| 5 | AS `active:1` as Number | Reject wrong type |
| 6 | AS malformed JSON | Reject/no principal |
| 7 | AS response too large | Size limit/reject |
| 8 | Random/unknown token | Inactive/reject |
| 9 | Active token, trusted issuer | Pass issuer policy |
| 10 | Active token, wrong issuer | Reject |
| 11 | Active token, missing `iss` per Orders contract | Reject |
| 12 | Active token, valid Orders audience | Pass audience check |
| 13 | Active token, Billing audience only | Reject at Orders |
| 14 | Active token, missing `aud` per Orders contract | Reject |
| 15 | Active token, `aud` collection contains Orders | Exact match |
| 16 | Active token, `aud` is a Map | Reject schema |
| 17 | Audience casing changed | Do not arbitrarily normalize |
| 18 | Scope `orders:read` | Only `SCOPE_orders:read` |
| 19 | Scope `orders:write` | Only `SCOPE_orders:write` |
| 20 | Scope `orders:read orders:write` | Exactly two authorities |
| 21 | Scope `orders:reader` | Do not grant read |
| 22 | Scope `ORDERS:READ` | Do not match lower-case |
| 23 | Scope missing | No default permission |
| 24 | Scope empty | No grant |
| 25 | Scope Collection from valid adapter | Parse exact |
| 26 | Scope Object wrong type | Reject |
| 27 | Delegate `ROLE_ADMIN` outside Orders policy | Do not copy role |
| 28 | Active read token calling POST requiring write | 403 scope denial |
| 29 | Active right scope yet wrong tenant | Domain authorization deny |
| 30 | Active right scope yet wrong owner | Object authorization deny |
| 31 | Future exp | Pass expiry check |
| 32 | `exp==now` | Reject |
| 33 | Past exp | Reject |
| 34 | Exp missing per Orders contract | Reject |
| 35 | Exp Unix seconds on wire | Normalize properly |
| 36 | Exp interpreted as milliseconds | Test detects |
| 37 | Exp String wrong type | Reject |
| 38 | Future `nbf` with profile requiring nbf | Reject |
| 39 | AS/RS clock skew exceeds allowance | Alert/fail per policy |
| 40 | User token with verified `sub` | Stable issuer-scoped identity |
| 41 | Workload token with verified `client_id` | Separate workload profile |
| 42 | Human/workload profiles mixed | Reject policy |
| 43 | Same `sub` string across different issuers | Do not merge identities |
| 44 | Bearer header absent | 401 protected route |
| 45 | Bearer malformed/empty | Reject before handler |
| 46 | Route accidentally `permitAll` | Negative controls catch bug |
| 47 | `@WithMockUser` passes without calling AS | Do not claim introspection coverage |
| 48 | `opaqueToken()` helper passes | Claim only mock authorization coverage |
| 49 | Real HTTP Bearer through SecurityFilterChain | Introspection delegate is invoked |
| 50 | POST 403 due to CSRF | Do not mistake for missing scope |
| 51 | AS request is POST form-urlencoded | Correct protocol |
| 52 | Token containing `+`/`&` in form body | Correct encoding |
| 53 | Valid RS introspection caller credentials | AS permits |
| 54 | Wrong caller secret → AS 401 | Fail closed, do not infer inactive |
| 55 | Unauthorized caller → AS 403 | Do not leak metadata |
| 56 | AS 429 | Unavailable, no fake verdict |
| 57 | AS 503/timeout | Fail closed |
| 58 | AS TLS hostname mismatch | Reject |
| 59 | AS redirect to unfamiliar host | Do not exfiltrate token/secret |
| 60 | Spoofed `X-Issuer` header | No SSRF |
| 61 | Positive cache miss | AS call/caching per policy |
| 62 | Same token fresh cache hit | AS count does not increase |
| 63 | Different token | Distinct cache key |
| 64 | Cache past absolute deadline | Do not use stale |
| 65 | Cache within TTL yet token `exp` passed | Reject |
| 66 | Token revoked while cache still fresh | Measure revoke lag/SLA |
| 67 | Cache expired, AS returns inactive | Deny, no positive-cache |
| 68 | Cache expired, AS down | Fail closed |
| 69 | AS timeout not cached as inactive | Proper error taxonomy |
| 70 | L2→L1 cache near expiry | Do not reset deadline |
| 71 | Orders cache read by Billing | Context/ACL isolation |
| 72 | Same token string different issuer | Cache keys separated |
| 73 | Active mTLS token, wrong cert | Reject request proof |
| 74 | Active mTLS token, missing cert | Reject |
| 75 | Active DPoP token, missing proof | Reject |
| 76 | DPoP `ath` mismatch | Reject despite active |
| 77 | DPoP `jti` replay across pods | Replay verifier rejects |
| 78 | Revoke event before delayed active cache fill | Catch stale-fill race |
| 79 | Token spraying unique strings | Rate/concurrency bounds |
| 80 | Logs/CI artifacts contain raw token | Privacy test fails |

### 28.1. Test groups by layer

- **Unit:** issuer/audience/exp/scope/authorities, type/schema, fail-closed wrapper.
- **HTTP contract:** AS `active:true/false`, RS caller authentication, POST form, error codes.
- **Spring integration:** real Bearer header, filter chain, principal, 401/403, domain owner.
- **State/cache:** token issuance/revoke, TTL, stale-fill, AS replica consistency.
- **Security:** mTLS/DPoP proof, SSRF/TLS, privacy/secret redaction.
- **Load/chaos:** AS/Redis outage, token spraying, retry budget, multi-region lag.

**Minimum P0:** active true/false, AS unavailable fail-closed, issuer/audience/expiry, scope non-elevation, protected endpoints, caller secrecy. For payments/high-risk, revocation/PoP/cache checks must also be P0.

## 29. Gherkin: testing from AS verdict to Resource Server decision

```gherkin
Feature: Kiểm thử opaque access token active trong OAuth2

  Scenario: Active token hợp lệ cho Orders GET
    Given AS phát hành token T cho orders-api với scope orders:read
    And T chưa hết hạn và user có quyền đọc order 123
    When client gọi GET /api/orders/123 dùng Authorization Bearer T
    Then AS introspection trả active true cho caller đã xác thực
    And RS kiểm issuer, audience, expiry và scope
    And API cho phép truy cập theo business policy

  Scenario: Inactive token không tạo principal
    Given AS trả active false cho token T
    When client gọi protected API với T
    Then RS không tạo authenticated principal
    And business operation không chạy

  Scenario: Token active nhưng sai audience
    Given AS trả active true với aud billing-api
    When token được trình tới Orders
    Then Orders từ chối
    And không copy quyền Billing thành quyền Orders

  Scenario: Token active nhưng thiếu write scope
    Given AS trả active true với scope orders:read
    When client gọi POST protected Orders endpoint
    Then authentication có thể thành công nhưng scope check deny
    And không có database write

  Scenario: Token exp đúng tại now
    Given AS trả active true và exp bằng now của RS
    When RS xác minh token
    Then RS từ chối theo expiry contract
    And không cache active qua exp

  Scenario: RS caller secret sai
    Given AS yêu cầu RS caller authentication
    And RS gửi credentials không hợp lệ
    When RS introspect token T
    Then AS trả caller authentication error
    And RS không diễn giải đó là token inactive
    And handler protected không chạy

  Scenario: AS unavailable và không có evidence fresh
    Given AS trả HTTP 503
    And cache của RS hết hạn hoặc trống
    When client gọi protected API
    Then RS fail closed
    And không cấp quyền mặc định

  Scenario: Positive cache hết deadline
    Given token T active đã được cache tới t0 cộng 5 giây
    When request đến sau cache deadline
    Then RS không phục vụ cached active cũ
    And AS phải xác minh lại hoặc RS từ chối

  Scenario: Revocation sau token active
    Given AS đã xác nhận T active trước revoke
    And AS commit revoke T tại t1
    When RS kiểm lại T sau freshness window
    Then AS trả active false
    And RS từ chối theo revoke SLO

  Scenario: DPoP proof sai với token active
    Given AS trả active true với cnf.jkt
    And request có DPoP proof ath không khớp
    When RS xác minh request
    Then sender proof verifier từ chối

  Scenario: Test helper không thay AS contract
    Given MockMvc dùng opaqueToken post processor
    When scope authorization test thành công
    Then kết quả chỉ chứng minh mocked authorization
    And suite vẫn có test Bearer HTTP thật qua AS introspection

  Scenario: Không rò raw bearer token qua test
    Given client gửi synthetic secret marker token
    When AS và RS thực hiện luồng introspection
    Then logs và CI artifacts không chứa marker thô
    And telemetry chỉ ghi safe reason/outcome
```

This is a **specification**; step definitions, synthetic test AS, clock control, HTTP assertions, and domain fixtures must be added to have executable tests.

## 30. Case study: Orders, Billing, and Reports

**Assumed architecture:**
- AS `https://auth.example.test` supports RFC 7662 and RFC 7009.
- Orders: audience `orders-api`, scopes `orders:read/orders:write`, owner/tenant checks.
- Billing: audience `billing-api`, payment actions, possibly mTLS-bound tokens.
- Reports: audience `reports-api`, Client Credentials workload identity.
- Each RS has its own authenticated introspection caller identity.

### 30.1. Orders: valid active and valid scope

AS returns `active:true` for T with trusted `iss`, `aud=["orders-api"]`, `scope=orders:read`, and future `exp`. Orders introspects, maps `SCOPE_orders:read`, checks order owner/tenant, and only then returns 200. Tests verify the **AS POST**, principal, and business policy.

### 30.2. Active Billing token at Orders

AS returns active:true yet `aud=["billing-api"]`. Orders must reject even if the token has strong scopes. If a test asserts only the active flag and lets GET Orders return 200, that is **cross-resource token substitution**.

### 30.3. Reports workload token without a human subject

A Client Credentials token may have `client_id` and no `sub` per the AS contract. Reports must apply a separate workload identity policy rather than fabricating `sub=guest-user` and treating it as a human tenant. Test profile/routing independently.

### 30.4. Revoke and positive cache

AS issues T and later revokes it. An RS with a cache TTL may temporarily use old verified evidence; tests measure from **revoke commit** to **every RS denying**. If Billing's SLO requires near-instant revocation, a 5-second cache without invalidation/consistency guarantees is a risk to fix, not a test expectation to relax.

### 30.5. mTLS-bound Billing token

AS returns `active:true` and `cnf.x5t#S256`. If the current request certificate is wrong or absent, Billing rejects. Test with valid issuer/aud/scope but wrong cert to prove **the proof check is not bypassed by active**.

### 30.6. AS outage

AS times out, positive cache expired. Protected routes of Orders/Billing/Reports do not execute business operations. Public health endpoints may continue operating independently, but that does not mean protected APIs fail-open.

### 30.7. Mocks pass while runtime breaks

A `with(opaqueToken())` test passes, yet RS caller secret rotation caused AS HTTP 401 in production. Supplement with contract/real Bearer integration and startup synthetic probes; do not delete existing useful unit authorization tests.

### 30.8. Consolidated acceptance criteria

- AS `active:true/false` and unavailable are clearly distinguished.
- Issuer/audience/expiry checks are enforced per each RS's contract.
- Scopes come only from verified AS metadata, granting no privileges beyond grants.
- Protected routes do not execute when the token is missing/inactive.
- Tenant/owner/workload policies are tested independently.
- Bound token proof is verified on every request.
- Cache TTL and revoke lag align with the SLO, with no fail-open.
- Caller authentication and privacy are enforced per RS.
- No raw tokens/secrets in logs and test artifacts.
- E2E measures actual denials across RS regions, not just the AS verdict.

## 31. Anti-patterns when testing active opaque tokens

| Anti-pattern | Risk | Solution |
| --- | --- | --- |
| Assert HTTP 200 from AS and conclude active | 200 can contain `active:false` | Assert JSON boolean `active` |
| Assert only API 200 | `permitAll`/mock can bypass | Test no token, inactive token, and Bearer E2E |
| `@WithMockUser` named `introspectionTest` | Does not check AS | AS HTTP contract + Bearer test |
| `opaqueToken()` test then infer revoke works | Helper injects principal directly | Real revoke + cache test |
| Fake introspector returns principal for every token | Fail-open | Runtime AS-backed delegate |
| Active token assumed to have every scope | Privilege escalation | Exact scope mapping |
| `orders:reader` becomes `orders:read` | Substring match | Space-delimited exact compare |
| Copy `ROLE_ADMIN` from untrusted field | Privilege escalation | Allowlist privileges per resource |
| Skip checking `aud` because `active:true` | Cross-resource substitution | Validate audience |
| Skip checking `iss` in multi-AS | Cross-issuer confusion | Trusted issuer policy |
| Push `exp` into the future to make tests pass | Hides expiry bug | Fixed clock, boundary tests |
| Confuse Unix seconds/milliseconds | Wrong validation | NumericDate tests |
| Force every AS to return `sub` | Misunderstanding optional RFC fields | Profile-specific contract |
| AS 503 turned into `active:false` | Wrong error taxonomy | Separate unavailable |
| AS 503 turned into fake active | Fail-open | Deny/unavailable |
| Production caller secret hardcoded | Token/secret exposure | Secret manager, synthetic fixtures |
| Skip TLS hostname check for production | MITM risk | Dedicated HTTPS trust test |
| Use production tokens in unit tests | Credential leak | Test AS and synthetic tokens |
| Leak bearer via WireMock/CI output | Secret leak | Redaction/retention |
| Cached active past `exp` | Expired accepted | Absolute time guard |
| Cache hit skips object authorization | BOLA/IDOR | Per-request domain check |
| Only Redis DEL on revoke | Stale-fill race | Fencing/AS consistency/TTL |
| DPoP/mTLS active sufficient, no proof | Sender constraint downgrade | Request-level verifier |
| CSRF 403 treated as missing scope | Wrong coverage | Isolate deny reason |
| Skip testing route without token | `permitAll` can hide bug | Negative controls |
| Look only at line coverage | Misses trust boundaries | Contract/integration/chaos |
| Skip testing caller auth per-RS | Metadata leak | AS caller-specific tests |
| Retry verified inactive token repeatedly | AS DoS | No retry inactive |
| Do not limit token spraying | AS overload | Rate/concurrency budgets |
| Log token fingerprint under metric label | Privacy/correlation | Safe reason enums |
| Do not version policy/cache schema | Stale authorities | Regression/invalidation |
| No revoke SLO | Unknown acceptable lag | Define/measure end-to-end |

### 31.1. Negative control for suite validity

If switching the AS stub from `active:true` to `active:false` still leaves “active tests” passing, the tests may be bypassing introspection. If removing issuer/audience/expiry checks does not change suite results, the suite is not yet proving those trust boundaries.

## 32. Roadmap for bringing tests into CI/CD

### 32.1. Tier 1: Unit tests on every commit

Run metadata type/normalization, issuer/audience exact match, expiry/clock boundaries, scope parsing, no elevation, user/workload profiles, exception taxonomy, and TTL functions. All must be deterministic, independent of current wall-clock or test order.

### 32.2. Tier 2: AS contract and Spring integration on pull requests

Run:
1. AS `active:true/false`, missing/malformed `active`.
2. POST form-urlencoded and RS caller auth.
3. AS HTTP 401/403/429/503, timeout/TLS failures.
4. Real Bearer header through the actual SecurityFilterChain.
5. Protected routes with no token/inactive/wrong aud.
6. Active missing scope, tenant/owner policy.
7. Cache hit/miss/expiry when caching exists.
8. Redaction/no raw token leak tests.

Stubs must match **explicit synthetic token IDs**; unknown tokens must not return `active:true` by default.

### 32.3. Tier 3: Staging E2E and scheduled security checks

Run authorized test issuance, RFC 7009 revocation and measure RS deny lag; multiple RS/regions; valid/invalid mTLS/DPoP proofs; AS/cache outages via controlled fault injection; token spraying/load; key rotation; AS schema upgrades; logs/metrics audit.

### 32.4. Cleanup and reproducibility

- Create isolated test tokens/AS state for each run.
- Do not use production Redis/cache/secrets.
- Clean up AS fixtures, WireMock state, Redis namespaces, and test logs containing synthetic tokens.
- Use fixed clock/mutable test clock and bounded eventual assertions.
- Do not let one test mutate state so other tests pass/fail depending on order.
- For concurrency tests, use barriers and deadline assertions rather than only `Thread.sleep`.
- Inject faults in staging/test environments; production chaos must follow controlled approval.

## 33. Acceptance tests must have appropriate evidence

| ID | Criterion | Evidence |
| --- | --- | --- |
| ACT-01 | AS returns active true for issued token | HTTP contract with AS test instance |
| ACT-02 | AS returns active false → RS has no principal | AS HTTP integration and handler side effect=0 |
| ACT-03 | Wrong issuer/audience rejected | Other metadata fields valid, RS policy test |
| ACT-04 | Active missing scope does not write data | HTTP 403 right reason, DB writes=0 |
| ACT-05 | `now==exp` is rejected | Fixed-clock JUnit |
| ACT-06 | AS 503 does not fail-open | Simulated 503 + protected handler does not run |
| ACT-07 | Positive cache TTL does not exceed expiry | Controllable clock/ticker tests |
| ACT-08 | Revoke meets SLO across all RSs | Synthetic revoke + regional deny probes |
| ACT-09 | mTLS/DPoP proof required per request | Certificate/proof positive and negative E2E |
| ACT-10 | No raw token/secret leakage | Synthetic marker scan, safe test report |

If execution evidence does not yet exist, the status is **NOT_COVERED**; do not mark PASS simply because Markdown has instructions. Unit fake delegates can prove validator logic, but they do not replace HTTP contract/E2E.

### 33.1. Preconditions of a 403 test

To prove insufficient scope, keep the token active, issuer/aud/exp valid, CSRF matching contract, user belonging to the tenant/order, and not blocked earlier by another policy. Otherwise, a 403 does not prove the scope validator ran.

### 33.2. Check side effects, not just HTTP status

When a token is inactive/wrong scope, verify the protected handler is not invoked and DB writes/queues/payouts equal 0. For sensitive business operations, returning the right status code while side effects still execute is a critical vulnerability.

## 34. Runbook when a token is abnormally “active”

### 34.1. Symptoms

- Revoked token still calls API successfully.
- AS returns `active:false` yet RS returns 200.
- Billing-audience token is accepted by Orders.
- AS HTTP 503 yet protected action still runs.
- Expired token still passes through cache.
- mTLS/DPoP token without proof/cert is still accepted.
- Mock unit tests pass while real RS caller authentication fails.

### 34.2. Investigation sequence

1. Identify route/RS/region/policy version and timestamp using **safe identifiers**; do not ask for raw bearer tokens in chat/tickets.
2. Check SecurityFilterChain matcher ordering, `permitAll`/authorization.
3. Check AS URL and caller identity from trusted config.
4. Check AS authoritative state, revoke commit timestamp, and replica lag.
5. Check L1/L2 cache `verifiedAt/cacheUntil/exp`, invalidation, and policy version.
6. Check issuer/audience/scope mapping; do not infer active from HTTP 200.
7. Check whether the principal was faked/mocked/default admin.
8. Check current request sender proof if a bound token.
9. Check domain tenant/owner object authorization and side effects.
10. Reproduce with a synthetic token in a test environment with redacted logs.
11. Measure revoke→deny at each RS/region against the SLO.
12. Remediate via policy/AS consistency/cache TTL/invalidation; **do not add `permitAll` to handle an outage**.

### 34.3. Emergency revocation

- Revoke the token/grant at the authoritative source AS.
- Invalidate relevant positive caches if mapping is trustworthy and operational access permits.
- When freshness cannot be guaranteed, consider disabling positive caching for protected routes if AS capacity allows.
- Verify AS replicas no longer return stale active.
- Use synthetic probes to verify RSs are denying.
- Keep an audit timeline (revoke commit, cache invalidate, regional deny).
- Investigate stale-fill races after Redis DEL; do not treat purging one layer as global revocation completed.

### 34.4. Rollback

Rolling back an application version or AS client must not drop issuer/audience/expiry/scope checks. Do not restore a fake principal fallback to preserve availability. After rollback, re-run AS HTTP contract, Bearer E2E, fault tests, and secret/key compatibility checks.

## 35. Checklist: sufficiently trustworthy active-token testing

### RFC 7662 and Authorization Server

- [ ] Has HTTP contract test with POST form-urlencoded sending a synthetic token.
- [ ] Boolean `active:true` creates principal when meeting RS contract.
- [ ] `active:false` on HTTP 200 does not create an authenticated principal.
- [ ] Missing/malformed `active` or JSON is rejected.
- [ ] AS caller authentication and authorization are tested (401/403).
- [ ] AS 429/503/timeout/TLS failure does not produce a fake active verdict.
- [ ] AS endpoint comes from trusted config, not client `X-Issuer`.
- [ ] Optional RFC metadata is distinguished from required RS policy fields.
- [ ] Request/response logs and CI artifacts do not contain credentials.

### Resource Server and permissions

- [ ] Issuer/audience/exp/nbf (when applicable) tested at boundaries.
- [ ] Scope maps exact to `SCOPE_*`, no privilege elevation or default read.
- [ ] User/workload identity distinguished per AS profile.
- [ ] Real HTTP Bearer tested through the actual Spring Security filter chain.
- [ ] Negative tests: no token, inactive, wrong issuer, wrong audience, expired.
- [ ] `@WithMockUser`/`opaqueToken()` labeled as authorization mock tests.
- [ ] No route accidentally `permitAll` shadowing protected endpoints.
- [ ] CSRF 403 distinguished from missing-scope 403.
- [ ] Tenant/owner/object policy still runs after token is active.
- [ ] Protected handler, DB/queue/payment side effects equal 0 on deny.

### Cache, revocation, and request proof

- [ ] Positive cache TTL does not exceed `exp` and revoke/risk policy.
- [ ] Cache hit still checks absolute deadline and resource context.
- [ ] AS unavailable + cache expired fails closed.
- [ ] L1/L2 do not extend TTL when copying entries.
- [ ] Revoke test includes AS active→inactive and RS deny after freshness bound.
- [ ] AS replica lag, stale-fill/invalidation race tested per architecture.
- [ ] Revoke enforcement lag measured end-to-end across RSs/regions.
- [ ] DPoP/mTLS proof verified on **every request** when token is bound.
- [ ] Replay prevention checked across pods if using DPoP.

### Test operations and privacy

- [ ] Unit/contract/MockMvc/E2E coverage recorded at the right layers.
- [ ] Tests use synthetic tokens, isolated AS/Redis fixtures, and fixed clock.
- [ ] Test AS does not default to `active:true` for every input.
- [ ] Has chaos tests for AS/Redis errors, rate limiting, and token spraying.
- [ ] No raw bearer tokens, client secrets, fingerprints, or PII in telemetry.
- [ ] Has version-pinned regression when upgrading Spring Security/AS contract.
- [ ] Has test owner, release gates, bounded timeouts, and runbook.
- [ ] PASS results are based on **execution evidence**, not just documentation.

## 36. Self-check questions

1. For an opaque token, how does an RS typically verify active status?
2. What data type does `active` have in RFC 7662?
3. Why can HTTP 200 contain an inactive token?
4. Is AS `active:true` sufficient for every Resource Server?
5. Are `iss`, `aud`, `exp` required by RFC 7662?
6. When does an AS–RS contract require an optional field?
7. Which authoritative data sources make up a test oracle?
8. What does a unit fake delegate prove, and what does it not prove?
9. How does an AS HTTP contract test differ from Spring E2E?
10. Does `@WithMockUser` run opaque introspection?
11. What is the `opaqueToken()` helper used to test?
12. How do you prove `BearerTokenAuthenticationFilter` actually ran?
13. Why should an endpoint be tested without an Authorization header?
14. How can `permitAll` make a 200 test misleading?
15. How does an audience check differ from a scope check?
16. Is `orders:reader` equivalent to `orders:read`?
17. Why not copy `ROLE_ADMIN` from arbitrary principal attributes?
18. How should an active token lacking write scope be handled?
19. Can an active token with sufficient scope from another tenant read an object?
20. Does `exp` on the RFC wire use Unix seconds or milliseconds?
21. Is `now==exp` still valid under the expiry contract?
22. What flakiness does `Clock.fixed` testing eliminate?
23. Is AS 401 due to wrong RS caller credentials the same as `active:false`?
24. How do AS 503 and an inactive token differ?
25. What limits positive cache TTL?
26. Why not reset `cacheUntil` on L2→L1?
27. After AS revoke completes, which layers can cause the RS to still accept?
28. What is a stale-fill race after invalidation?
29. Does RFC 7662 require a state version?
30. Why might lowering cache TTL alone not suffice with stale AS replicas?
31. Does DPoP `cnf.jkt` automatically prove the request proof?
32. What does `ath` bind the DPoP proof to?
33. How does RS→AS mTLS differ from mTLS-bound Client→RS?
34. Is `X-Client-Cert` sent by a public client trustworthy?
35. How does POST 403 from CSRF differ from POST 403 from scope?
36. When testing wrong audience, how should other fixtures be kept?
37. Why must status tests verify business side effects?
38. How should WireMock journals and CI artifacts be protected?
39. Why does token spraying increase cache misses and AS load?
40. Does same-key single-flight help with many distinct random tokens?
41. How do user tokens and Client Credentials tokens differ in identity?
42. Is the same `sub` from a different issuer the same principal?
43. At which layers are regression tests needed when upgrading Spring Security?
44. If an AS outage test passes with a mock principal, what is that evidence of?
45. Should revoke SLA be measured at the AS or across all RSs?
46. When a test in the matrix has not been run, what status is appropriate?
47. If local HTTPS tests use HTTP loopback, what TLS tests are still needed?
48. Why should the AS endpoint not be switched based on a client header?
49. Which validations must a safe rollback preserve?
50. What constitutes an active-token test suite that does not fail-open?

## 37. Key Takeaways

**Testing active tokens is not synonymous with mocking a principal and asserting HTTP 200.** Opaque access tokens are verified by the AS via RFC 7662. The RS should create an authenticated principal only when AS-backed introspection confirms `active:true` and the token passes issuer, audience, and expiry/profile policies. Thereafter, the system continues checking scope, tenant/object, and sender proof on the current request.

Invariants:

- HTTP 200 from the AS is **not** equivalent to `active:true`; `active` must be boolean.
- `active:true` does not mean access is granted on every API/object.
- The AS introspection caller credential differs from the OAuth client's Bearer credential.
- Optional RFC metadata may be mandatory in **an AS–RS contract**.
- Scope mapping must be exact, without generating `ROLE_ADMIN` or ungranted `SCOPE_*`.
- Expiry/revocation/caching all have time bounds; caching must not extend a token past `exp`.
- 401 caller errors, 429/503/timeouts, and malformed responses **do not create an active verdict**.
- mTLS/DPoP proof is checked **per request**, not replaced by cached `active`.
- `@WithMockUser` and `opaqueToken()` are useful for mocked authorization tests, yet **do not replace** AS contract and Bearer E2E tests.
- Every PASS test must have clear execution evidence and claim only the scope actually verified.

```text
Synthetic OAuth token T
    -> AS issue T + /introspect (active true)
    -> RS BearerTokenAuthenticationFilter
    -> AS-backed OpaqueTokenIntrospector
    -> check iss + aud + exp + profile
    -> map verified scope to SCOPE_* authorities
    -> verify mTLS/DPoP sender proof if required
    -> route/method + tenant/object policy
    -> allow legitimate action OR deny
    -> revoke T at AS
    -> observe active false and RS deny across cache/regions
```

**A good test suite must prove both that valid tokens are accepted with the right permissions and that wrong/expired/revoked/unverified tokens cannot execute protected actions.**

### Standards and References

**OAuth / token security:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, caller authorization, and caching considerations.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, `invalid_token`, `insufficient_scope`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, client grants, and access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and grants.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, `ath`, `jti` replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token/client security best practices.

**Spring Security and testing:**

- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and custom introspector.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc `opaqueToken()` test helper.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): authentication filters, manager, providers.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): scope/authority rules.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): method policy.
- [Spring Boot — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): boot resource-server configuration.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): deterministic unit/integration assertions.
- [WireMock Request Matching](https://wiremock.org/docs/request-matching/): HTTP stubs and protocol assertions.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization risks.

*Token strings, secrets, URIs, Java snippets, test cases, and times are examples. You must verify against the AS–RS contract, Spring Security/WireMock versions, run real tests, and perform specialist Content QA in STEP 6. This article is knowledge content authored in STEP 4, not the execution output of automated tests or a production certification.*
