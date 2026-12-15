# Error contract: testing the error response contract for HMAC authentication APIs

## 1. Objectives and context

The **Error contract** lesson belongs to the **Contract testing** chapter within the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. This module designs HTTP request authentication using **HMAC with a shared secret**; client and server follow rules to build a **canonical request** from HTTP method, URI, headers, and/or body, then verify the MAC. The system also enforces timestamp/nonce anti-replay, key rotation and revocation, proxy/gateway traversal, and **authorization after authentication**.

A system may verify HMACs accurately yet still fail integration when:

- Spring MVC returns `401` with one JSON payload while Spring WebFlux returns `401` with a different body;
- a gateway preserves status while stripping `WWW-Authenticate`, or turns a `503` caused by a dead Redis into a `401` "bad signature";
- an integrating client inspects the prose `message` string and breaks whenever the backend tweaks wording;
- a service puts `status: 401` in JSON while sending an HTTP `403` status line;
- a response accidentally leaks "key exists but is revoked" or the expected HMAC.

**Error contract testing** is the automated, repeatable verification of what an API provider commits to its consumers when errors occur: HTTP status codes, headers, media types, JSON structures, public error codes, retry semantics, security properties, and side-effect invariants. Unlike static API documentation, tests must prove that **real implementations** (filters, controllers, gateways, backends) uphold those commitments.

After this lesson, learners will be able to:

1. Distinguish **error semantics**, **error contracts**, and **contract tests**; recognize what must stay stable versus what may evolve.
2. Define an error contract using **Problem Details** (`application/problem+json`) extended with `code` and `requestId`, plus headers matching HTTP semantics.
3. Build a **matrix of error-triggering requests → expected status/headers/schema**, covering HMAC failures, replay, timestamps, key rotation, authorization, rate limits, and nonce/credential store outages.
4. Write provider-side tests with **MockMvc** or **WebTestClient**, add consumer-side tests, and test across gateways.
5. Assert consistent responses **without hardcoding** dynamic values like request IDs or timestamps.
6. Ensure error responses never leak shared secrets, expected signatures, key/tenant states, or canonical requests.
7. Integrate tests into CI, govern breaking changes, and handle constraints in HTTP parsers, proxies, and response streaming.

## 2. How does a contract differ from an implementation?

During HMAC authentication, the server may classify internal errors in fine detail: `unknown_key`, `invalid_mac`, `timestamp_out_of_window`, `nonce_replay`, `credential_revoked`, or `nonce_store_unavailable`. However, **exposing all of those reasons to clients** can create a key-enumeration oracle and leak information to attackers.

Therefore, separate three layers:

| Layer | Example | Who may depend on it? |
|---|---|---|
| **Internal reason** | `invalid_mac`, `credential_revoked`, `redis_timeout` | Internal logs/telemetry, subject to RBAC and retention |
| **Public error semantics** | Lacking valid authentication proof → 401; authenticated but lacking permission → 403 | All HTTP consumers |
| **Wire error contract** | Status line, `WWW-Authenticate`, `Content-Type`, JSON fields `code`/`requestId` | SDKs, clients, gateways, integration tests |

A test checking "`verifyHmac()` throws `BadCredentialsException`" verifies **component logic** only, not the HTTP response sent to clients. Conversely, checking "HTTP returns 401" is insufficient if the body breaks schema, omits challenges, or lets the controller execute anyway.

### 2.1. Stable commitments

For an API version, treat the following as part of the contract:

- **HTTP status** matching public cause; `401` is not a catch-all for every error.
- **Required headers per status**, notably `WWW-Authenticate` on 401, `Cache-Control: no-store` when policy demands, and `Retry-After` only with valid, meaningful values.
- **Error body media type**: `application/problem+json` whenever a Problem Details response can be produced.
- **Data types** of `type`, `title`, `status`, `detail`, `code`, `requestId`; field names remain spelled accurately and stable.
- **Public `code`** from a finite enum; clients never need to parse natural-language `detail`.
- **Request correlation**: `X-Request-Id` and body `requestId` match when both are published.
- **No sensitive leaks**; authentication failures in the same class share the same public shape and generic message.
- **Zero handler execution** when authentication or authorization fails.

### 2.2. Things that should not be over-constrained

Contracts should not assume a fixed request ID string, fixed JSON property ordering, exact HTTP header name casing, or that `Content-Type` will never include a charset parameter.

To permit safe server-side extensions, consumers should **ignore unknown fields**, while providers enforce an allowlist so secrets are never added. Setting `additionalProperties: false` in a public schema may fit strictly non-extensible versions, yet turns harmless field additions into breaking changes. This lesson adopts **tolerant consumer, explicit provider allowlist**.

Never programmatically branch on `title` or `detail` prose if the API may localize them. Here, `code` and status are stable signals; the sample **authentication failure** message remains fixed solely to verify security non-disclosure.

## 3. Designing a Problem Details error contract

Problem Details for HTTP APIs (RFC 9457) uses media type `application/problem+json`. Core fields:

| Field | Meaning | Lesson policy |
|---|---|---|
| `type` | URI reference identifying the error type | Use `"about:blank"` for standard HTTP classes in examples |
| `title` | Short summary of the error type | With `about:blank`, use the HTTP status reason phrase |
| `status` | Numeric HTTP status code | **Must match the status line** if present |
| `detail` | Explanation for this specific occurrence | Generic phrase for HMAC failures; leak no internals |
| `instance` | URI reference identifying this occurrence | Optional in this contract |
| `code` | API-defined extension | Stable enum for consumers |
| `requestId` | API-defined extension | Opaque correlation ID for support/logs |

`code` and `requestId` **are not mandatory standard RFC 9457 fields**; they are contract choices for this illustrative system. For client ergonomics, this lesson requires them on every Problem Details response **generated by the application and public gateway**, while noting exceptions when an HTTP parser or transport rejects a request before body generation.

### 3.1. Uniform 401 for HMAC authentication failures

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="partner-api"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-b72f

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-b72f"
}
```

`HMAC` in `WWW-Authenticate` is an **API-defined custom authentication scheme**. It is not automatically a standard HMAC scheme understood by every HTTP SDK. Integration docs must describe the realm, signed headers/metadata, canonical request, algorithm, timestamps, and nonces. On HTTP 401, responses must carry at least one `WWW-Authenticate` challenge applicable to the protected resource; never emit `Basic` or `Bearer` merely because framework defaults enable them if the endpoint accepts HMAC only.

All of these should share the **same public message**: missing HMAC credentials, invalid MAC, unknown key ID, revoked key, out-of-window timestamp, replayed nonce, and invalid body digest. Internal logs still record the actual reason without helping attackers probe keys.

### 3.2. 403 for authorization failures

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-41e9

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "Access denied.",
  "code": "ACCESS_DENIED",
  "requestId": "req-41e9"
}
```

For example, a client validly signs a request with an active key, yet lacks permission to delete another tenant's resource. **Authentication succeeded**, while authorization denied access. Do not attach an HMAC challenge to 403 by default: challenges belong to authentication-required responses per HTTP semantics, whereas missing permissions cannot be fixed by re-signing.

Some APIs return 404 instead of 403 to avoid disclosing resource existence. If adopting that policy, specify routes and conditions clearly and test separately; never switch codes arbitrarily per key ID or due to implementation bugs.

### 3.3. 503 when unable to verify due to dependency failure

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5
X-Request-Id: req-18c0

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Service is temporarily unavailable.",
  "code": "SERVICE_UNAVAILABLE",
  "requestId": "req-18c0"
}
```

`Retry-After: 5` here is an **illustrative value**: not every 503 needs the header or a 5-second delay. Providers emit it only when a sensible policy backoff applies. A Redis timeout after an atomic nonce claim may leave the state **uncertain** (the command succeeded while the response was lost), so retries must still use a new nonce/timestamp and rely on business idempotency. **Never fail open** when nonce or credential state cannot be verified.

## 4. Status and public error code rules table

For contract testing, every category needs concrete expectations:

| Scenario | HTTP | Public `code` | Headers/policy |
|---|---:|---|---|
| Missing/invalid HMAC, unknown/revoked key, wrong body hash, out-of-window timestamp, nonce replay | **401** | `AUTHENTICATION_FAILED` | `WWW-Authenticate`, `Cache-Control: no-store` |
| Valid HMAC, client lacks permission on scope/tenant/resource | **403** | `ACCESS_DENIED` | Problem JSON; no sensitive permission details leaked |
| Malformed request/application JSON syntax | **400** | `INVALID_REQUEST` | Problem JSON when application can construct it |
| HTTP parser rejects request-line/framing before filter | Usually **400** or appropriate parser error | May lack `code`/JSON | Exception based on server/gateway capabilities |
| Headers exceed safe limits | **431** or policy rejection | `REQUEST_HEADERS_TOO_LARGE` if body produced | May be rejected by connector prior to app |
| Body exceeds limit | **413** | `PAYLOAD_TOO_LARGE` | May close connection to avoid draining huge bodies |
| Unsupported media type | **415** | `UNSUPPORTED_MEDIA_TYPE` | Per endpoint contract |
| Business validation failure | **422** or 400 per policy | `INVALID_INPUT` | Never echo sensitive data |
| Rate/quota exceeded | **429** | `RATE_LIMITED` | `Retry-After` if policy defines it |
| Bug or unexpected server error | **500** | `INTERNAL_ERROR` | Never expose stack traces |
| Credential store, Redis/KMS/Vault unavailable | **503** or appropriate 5xx | `SERVICE_UNAVAILABLE` | Fail closed; optional `Retry-After` |
| Gateway receives invalid upstream response | **502** | `UPSTREAM_ERROR` | Never convert into invalid signature |
| Gateway times out waiting for upstream | **504** | `UPSTREAM_TIMEOUT` | Never assume backend did not process |

**Note:** missing/malformed HMAC fields may count as 401 authentication failures per contract; syntactically invalid HTTP requests may be blocked with 400 beforehand by the parser. Contract tests must separate the two rather than forcing every error into 401 simply because the API uses HMAC.

**Preflight note:** CORS `OPTIONS` preflight requests may be permitted by security policy without HMAC. Separate preflight contracts from business-request contracts rather than asserting "every OPTIONS request without HMAC must return 401".

## 5. Machine-readable specification: JSON Schema

A sample JSON Schema (draft 2020-12) for **application-controlled public bodies**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://docs.example.test/schemas/hmac-error-v1.json",
  "title": "Public API Problem Details v1",
  "type": "object",
  "required": [
    "type",
    "title",
    "status",
    "detail",
    "code",
    "requestId"
  ],
  "properties": {
    "type": {
      "type": "string",
      "const": "about:blank"
    },
    "title": {
      "type": "string",
      "minLength": 1
    },
    "status": {
      "type": "integer",
      "minimum": 400,
      "maximum": 599
    },
    "detail": {
      "type": "string",
      "minLength": 1
    },
    "code": {
      "type": "string",
      "enum": [
        "AUTHENTICATION_FAILED",
        "ACCESS_DENIED",
        "INVALID_REQUEST",
        "REQUEST_HEADERS_TOO_LARGE",
        "PAYLOAD_TOO_LARGE",
        "UNSUPPORTED_MEDIA_TYPE",
        "INVALID_INPUT",
        "RATE_LIMITED",
        "INTERNAL_ERROR",
        "SERVICE_UNAVAILABLE",
        "UPSTREAM_ERROR",
        "UPSTREAM_TIMEOUT"
      ]
    },
    "requestId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 128,
      "pattern": "^[A-Za-z0-9._-]+$"
    }
  },
  "additionalProperties": true
}
```

This is an **illustrative schema**, not a published document at `example.test`. In real deployments, store the schema in a contract repository and reference it by pinned version.

### 5.1. JSON Schema alone cannot catch every bug

The schema above checks types/fields/codes, yet **cannot detect**:

- HTTP status is 401 while `status` in the body is 503.
- `code: AUTHENTICATION_FAILED` paired with status 403.
- Missing `WWW-Authenticate` on 401.
- `X-Request-Id` header differs from body `requestId`.
- JSON leaks a secret inside a new extension field while remaining valid under `additionalProperties: true`.
- 401 returned after the business handler already executed side effects.
- `detail` within the same auth-failure class varies by key ID, leaking key state.

Therefore, test **cross-field, cross-layer, and security invariants** alongside schema validation. Consumer tolerance is not license for a provider to expose internal data.

### 5.2. Cross-field invariants

Example checks:

```text
body.status == HTTP response status

HTTP 401:
  body.code == "AUTHENTICATION_FAILED"
  body.title == "Unauthorized"
  body.detail == "Authentication is required or invalid."
  WWW-Authenticate contains challenge applicable to HMAC API

HTTP 403:
  body.code == "ACCESS_DENIED"
  body.title == "Forbidden"

HTTP 503 from dependency:
  body.code == "SERVICE_UNAVAILABLE"
  no misleading HMAC challenge emitted

If X-Request-Id exists and body has requestId:
  they must match

Every application-managed security error:
  Content-Type compatible with application/problem+json
  Cache-Control per policy (e.g., no-store)
  contains no sharedSecret, signature, expectedMac, canonicalRequest...
```

When the contract uses `about:blank`, `title` should match the status reason phrase. If a future API version adopts custom type URIs, version the contract accordingly rather than turning arbitrary message prose into error codes.

## 6. OpenAPI is documentation; contract tests are proof

Document error responses in OpenAPI 3.1, then test the implementation against the spec. Example **excerpt** (not a complete OpenAPI file):

```yaml
openapi: 3.1.0
info:
  title: Partner HMAC API
  version: 1.0.0
paths:
  /partner/orders:
    post:
      responses:
        "201":
          description: Order created
        "401":
          description: HMAC authentication missing or invalid
          headers:
            WWW-Authenticate:
              required: true
              schema:
                type: string
              description: HMAC challenge applicable to this endpoint
            X-Request-Id:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/PublicProblem"
        "403":
          description: Authenticated client is not authorized
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/PublicProblem"
        "503":
          description: Authentication dependency unavailable
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/PublicProblem"
components:
  schemas:
    PublicProblem:
      type: object
      required: [type, title, status, detail, code, requestId]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
        requestId:
          type: string
```

API docs alone do not prove the gateway preserves challenges/headers or that Spring filters omit stack traces from responses. Consequently, **OpenAPI/schema validation** and **provider/consumer contract testing** complement each other.

In OpenAPI examples, declare a custom security scheme or document full HMAC mechanics via extensions/dedicated docs. Do not pretend `type: apiKey` captures the entire HMAC canonical request, timestamp, and nonce flow; it models only credential transport, insufficient for clients to compute signatures.

## 7. Designing fixtures: what triggers each error?

Before writing tests, define the **triggering input** and ensure the failure occurs at the **exact intended stage**.

| Fixture | Request construction | Expected failure at verifier/application |
|---|---|---|
| `missing_signature` | Omit signature header on HMAC-protected route | Authentication failure → 401 |
| `unknown_key` | Key ID absent from fixture registry | Authentication failure → 401 |
| `revoked_key` | Credential exists in REVOKED state | Authentication failure → 401 |
| `tampered_method` | Sign POST, send PUT, preserve raw path/query/body | MAC mismatch → 401 if reaching verifier |
| `tampered_path` | Sign raw path A, send path B | MAC mismatch → 401 if route traverses verifier |
| `tampered_body` | Sign body A, send body B | Body digest/MAC mismatch → 401 |
| `expired_timestamp` | Validly sign request with clock outside window | Authentication failure → 401 |
| `replayed_nonce` | Send identical valid proof twice; nonce atomically claimed | Authentication failure → 401 |
| `forbidden_tenant` | Valid HMAC, principal lacks tenant/resource permission | Authorization → 403/404 per policy |
| `invalid_json` | Valid HMAC over malformed JSON bytes themselves | Controller/request parse → 400 |
| `oversized_body` | Body exceeds limit before/during verification | 413 |
| `rate_limited` | Fixture-controlled quota reaches threshold | 429 |
| `nonce_store_down` | Simulate Redis timeout/connection refusal | 503/5xx, fail-closed |
| `credential_store_down` | Credential lookup fails due to infrastructure | 503/5xx, never mislabeled as "unknown key" |
| `upstream_timeout` | Backend exceeds gateway deadline | 504 or matching policy |

### 7.1. Avoiding false positives on changed method or replay

For example, proving **changing method invalidates the MAC**:

```text
Compute valid signature for POST + fresh nonce N-fresh.
Change actual HTTP method to PUT, keeping the same signature.
Send only the modified request to the verifier.
Assert internal reason=invalid_mac,
not nonce_replay, expired_timestamp, or route 405.
```

If you previously sent the valid POST with `N-fresh`, the subsequent PUT reusing that nonce fails with 401 from replay, **failing to prove the method was signed**. Use an unclaimed fresh nonce fixture or dedicated crypto unit test; pick a route where PUT traverses the verifier instead of hitting 405 prematurely.

Example proving **invalid JSON**:

```text
bodyBytes = UTF8("{ invalid json")
signature = HMAC(canonical(method, path, bodyBytes, ...))
MAC passes, timestamp/nonce pass
JSON parser fails → 400 INVALID_REQUEST
```

If you sign valid JSON and mutate it into invalid JSON afterward, you get 401 from MAC mismatch, **failing to test the validation error contract**.

### 7.2. Fake clock, nonce namespaces, and key states

Build an isolated test environment:

- **Fixed/controllable clock** shared between signer and verifier; never rely on aging timestamps that expire on future CI runs.
- **Credential registry fixtures** for active, revoked, expired, and internal gateway keys; test-only secrets.
- **Isolated replay store** per test or distinct namespace; for concurrency tests, use a real store or faithful atomic simulation.
- **Idempotency/correlation** for side-effecting requests; assert handler/DB/outbox stay untouched when authentication fails.
- **Explicit gateway route policy** so authentication is not accidentally bypassed on CORS preflight or health endpoints.

Never mock a pre-authenticated `Authentication` for every request and call it an end-to-end HMAC test; such mocks suit isolated authorization/controller tests only.

## 8. Provider contract testing with Spring MVC

In Spring Security's Servlet stack, authentication failures typically route to `AuthenticationEntryPoint`; authorization denials route to `AccessDeniedHandler`. Controller errors may flow through `@RestControllerAdvice`. Custom filters placed before `ExceptionTranslationFilter` require proper handlers—never assume every `AuthenticationException` is caught automatically.

### 8.1. JUnit 5 + MockMvc response test example

This code assumes the test context loads the **real HMAC security chain**, route `POST /partner/orders`, and `MockMvc`. A request missing HMAC headers serves as a simple fixture; this is a **provider-side HTTP contract test**, not a full signer test.

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class HmacErrorContractMvcTest {

    @Autowired MockMvc mockMvc;

    @Test
    void missingHmacHasStablePublicContract() throws Exception {
        mockMvc.perform(post("/partner/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"sku\":\"A7\"}"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string(
                        "WWW-Authenticate", "HMAC realm=\"partner-api\""))
                .andExpect(header().string("Cache-Control", "no-store"))
                .andExpect(header().exists("X-Request-Id"))
                .andExpect(content().contentTypeCompatibleWith(
                        "application/problem+json"))
                .andExpect(jsonPath("$.type").value("about:blank"))
                .andExpect(jsonPath("$.title").value("Unauthorized"))
                .andExpect(jsonPath("$.status").value(401))
                .andExpect(jsonPath("$.code")
                        .value("AUTHENTICATION_FAILED"))
                .andExpect(jsonPath("$.detail")
                        .value("Authentication is required or invalid."))
                .andExpect(jsonPath("$.requestId").isNotEmpty());
    }
}
```

**Key reminder:** `WWW-Authenticate: HMAC realm="partner-api"` is an illustrative value for this contract; production may specify another realm or challenge parameters as agreed between provider and consumer. If an *exact challenge* is mandated, assert the exact string. If multiple schemes or parameters are allowed, parsers/validators should inspect the matching challenge instead of hardcoding full header ordering.

### 8.2. Helper asserting cross-field invariants and no sensitive leaks

Tests can capture the real response, parse JSON with Jackson, and verify interdependent properties:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.mock.web.MockHttpServletResponse;

final class PublicErrorAssertions {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    static void assertHmac401(MockHttpServletResponse response)
            throws Exception {
        assertEquals(401, response.getStatus());
        assertTrue(response.getContentType() != null
                && response.getContentType()
                    .startsWith("application/problem+json"));

        String challenge = response.getHeader("WWW-Authenticate");
        assertNotNull(challenge);
        assertTrue(challenge.contains("HMAC"));

        assertEquals("no-store", response.getHeader("Cache-Control"));

        JsonNode body = MAPPER.readTree(
                response.getContentAsByteArray());
        assertEquals(response.getStatus(), body.path("status").asInt(-1));
        assertEquals("about:blank", body.path("type").asText());
        assertEquals("AUTHENTICATION_FAILED", body.path("code").asText());
        assertEquals(
                "Authentication is required or invalid.",
                body.path("detail").asText());

        String requestId = body.path("requestId").asText();
        assertFalse(requestId.isBlank());
        assertEquals(requestId, response.getHeader("X-Request-Id"));

        // Verify shape/no data leaks; extend with secret sentinel fixtures
        // and policies on permitted extension fields.
        assertFalse(body.has("sharedSecret"));
        assertFalse(body.has("expectedSignature"));
        assertFalse(body.has("canonicalRequest"));
        assertFalse(body.has("stackTrace"));
    }

    private PublicErrorAssertions() {}
}
```

Checking specific field names alone will not catch a secret embedded in `detail`, an unexpected field, or an HTML error page. Use **sentinel tests**: seed secrets/key IDs/bodies with distinctive test-only sentinel strings and assert public responses/headers/logs **never contain** them. For "unknown key" tests, verify neither the key ID nor "key exists/does not exist" leaks.

Never include production secrets in CI logs, snapshot tests, or failure reports. Response-capturing tests may log output into CI logs; use synthetic fixtures exclusively.

### 8.3. Testing "401 yet handler never ran"

Use `@SpyBean` or whatever spy/mock mechanism your Spring Boot version supports:

```java
// Assertion skeleton: depends on spy bean declaration in your Spring Boot version.
mockMvc.perform(post("/partner/orders")
        .contentType("application/json")
        .content("{\"sku\":\"A7\"}"))
    .andExpect(status().isUnauthorized());

verify(orderService, never()).createOrder(any());
```

In integration tests with a database/outbox, also assert **zero new rows** or business events. Returning the right status code after the handler already executed side effects still **violates the security contract**.

## 9. Provider contract testing with Spring WebFlux

Spring Security WebFlux uses `ServerAuthenticationEntryPoint`, `ServerAccessDeniedHandler`, and potentially `AuthenticationWebFilter` with `ServerAuthenticationEntryPointFailureHandler`. Tests must traverse the **real security chain**, avoiding controller-only mocks that skip filters.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class HmacErrorContractWebFluxTest {

    @Autowired WebTestClient client;

    @Test
    void missingHmacUsesSameProblemContract() {
        client.post()
                .uri("/partner/orders")
                .header("Content-Type", "application/json")
                .bodyValue("{\"sku\":\"A7\"}")
                .exchange()
                .expectStatus().isUnauthorized()
                .expectHeader().valueEquals(
                        "WWW-Authenticate", "HMAC realm=\"partner-api\"")
                .expectHeader().contentTypeCompatibleWith(
                        MediaType.parseMediaType("application/problem+json"))
                .expectHeader().valueEquals("Cache-Control", "no-store")
                .expectBody()
                .jsonPath("$.status").isEqualTo(401)
                .jsonPath("$.code")
                    .isEqualTo("AUTHENTICATION_FAILED")
                .jsonPath("$.detail")
                    .isEqualTo("Authentication is required or invalid.")
                .jsonPath("$.requestId").exists();
    }
}
```

This example targets applications **running WebFlux with a configured `WebTestClient`**. If dependencies pull in `spring-boot-starter-web`/MVC, having `WebTestClient` on the classpath does not turn the app into a reactive security stack; match tests to the actual server.

For WebFlux, add tests covering HMAC over request bodies: if a filter reads the body to hash it, the downstream body must be properly replayed/decorated after authentication. Test a valid request with a JSON body to ensure the controller receives exact bytes; test an invalid MAC request to ensure the controller **is not called**. Never call `block()` or manual `subscribe()` inside filters, and do not allow `DataBufferLimitException` to turn into 401 instead of 413.

### 9.1. Tests independent of serialization ordering/details

Jackson may serialize JSON objects with differing field orders while still honoring the contract. Use `jsonPath` or `JsonNode` parsing instead of raw JSON string equality unless ordering/whitespace is explicitly contracted.

Similarly, HTTP header names are case-insensitive; assert header names using framework semantics. `Content-Type` may include a charset parameter: use compatible media-type matchers rather than exact string equality if only the media type is mandated.

## 10. Consumer-driven contracts: the client/SDK perspective

Provider-side tests can pass while clients still break if they depend on uncontracted fields. To catch this, consumers declare the behaviors **they actually need**, and providers verify those expectations are satisfied.

For example, a Java SDK needs only:

- On HTTP 401, read the HMAC challenge, classify as `AUTHENTICATION_FAILED`, optionally prompt checking secret/clock, and **sign a new request**; never retry endlessly with the same nonce.
- On HTTP 403, report missing permissions without swapping secrets.
- On HTTP 429, obey `Retry-After` when valid and governed by a retry policy.
- On HTTP 503, perform bounded backoff without mistaking it for a signature error; side-effecting operations require idempotency.
- Log `requestId` safely for support correlation; never log sensitive bodies or signatures.

### 10.1. Consumer tests without knowing implementation exceptions

A client test can use a mock HTTP server returning a contract-compliant 401 response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="partner-api"
Content-Type: application/problem+json
X-Request-Id: req-test-501

{"type":"about:blank","title":"Unauthorized","status":401,
 "detail":"Authentication is required or invalid.",
 "code":"AUTHENTICATION_FAILED","requestId":"req-test-501"}
```

Client assertion:

```text
Given SDK receives HTTP 401 / AUTHENTICATION_FAILED:
  it raises an AuthenticationFailed result,
  preserves safe requestId for support,
  does not parse "detail" as an enum,
  does not expose secret in logs,
  does not retry indefinitely using identical signature/nonce.
```

This tests **consumer behavior**, distinct from testing real Spring Security. Contracts can be authored in Pact or an equivalent tool, though understanding the principles does not depend on any specific framework.

### 10.2. Consumer contracts may allow extensibility

Consumers should not assert `requestId == "req-test-501"`; that value is dynamic. Instead check safe format, presence, and propagation through handling. If the provider adds an allowlisted `supportUrl` field, a tolerant consumer parses standard fields and ignores extras.

For public codes, never inspect `error.getMessage().contains("expired key")` to diagnose key status, because the API **must not publicly distinguish** unknown/revoked/invalid MAC. Rely instead on stable `status + code` handling.

## 11. Contract testing across gateways and proxies

In multi-hop architectures, the gateway acts as both **consumer** of the backend and **provider** to Internet clients. It may verify client HMAC at ingress, rewrite raw URI/body/headers, re-sign with an internal secret, and call the backend. Test responses at the **boundary actually observed by clients**, not only against the backend in isolation.

```mermaid
flowchart LR
    A["Client / SDK"] --> B["Gateway ingress"]
    B --> C["Backend"]
    B --> D["HMAC verify client"]
    C --> E["HMAC verify gateway"]
    D --> F["Public 401 contract"]
    E --> G["Internal auth error"]
    G --> H["Gateway error mapping policy"]
    H --> I["Public error contract"]
```

### 11.1. Per-hop responsibility matrix

| Failure source | Internal state | What should the gateway do? | Test evidence |
|---|---|---|---|
| Client omits or sends invalid HMAC at ingress | Authentication failure | Return public 401; do not forward to backend | Backend call count = 0, proper challenge |
| Client verified, yet gateway → backend key invalid/revoked | Internal auth failure | Do not leak gateway key details; map internal error to public 5xx per policy | Client is not misled into rotating wrong secret; internal alert |
| Client verified yet backend denies permission | Authorization failure | Return 403/404 per public contract | Never convert into 401 |
| Backend returns valid application error | Matching 400/422/5xx | Pass through or normalize per contract | Status + code + JSON shape accurate |
| Gateway cannot obtain backend connection | Upstream connection/pool failure | 502/503/504 per cause and policy | Never disguise as invalid HMAC |
| Gateway times out after sending POST | Upstream timeout | 504 or contract status; preserve request ID | Client must not assume transaction never executed |
| Proxy alters raw path/query/body before backend verifies client signature | MAC mismatch at backend | Diagnose internal canonical mismatch; public response per boundary policy | Leak neither canonical string nor secret |
| Gateway alters body post-verify and re-signs validly | New outbound signed request | Backend verifies internal signature properly | Client/tenant claims signed and authorized |

If the backend emits `WWW-Authenticate: HMAC realm="gateway-internal"`, the gateway **must not forward that challenge verbatim to Internet clients** who do not possess internal credentials. Public 401 responses must reflect the scheme intended for external clients. When a system fails because the gateway signed incorrectly, map the public response as an integration/5xx failure per policy instead of telling clients to rotate their own secrets.

### 11.2. End-to-end tests with a real proxy

Steps:

1. Configure a test client signing requests with a **test-only** shared secret and fresh timestamp/nonce.
2. Route requests through a deployed gateway or near-production configuration; do not bypass routing/filters.
3. Verify invalid-HMAC requests are blocked at ingress and never reach the backend.
4. Verify valid requests are verified and re-signed by the gateway **after all rewrites**; the backend sees the exact method/raw URI/body it must verify.
5. Simulate backend 403/503 responses via fixtures and confirm the gateway preserves/normalizes the public contract properly.
6. Simulate backend 401 with an **internal realm**; confirm the gateway does not leak it publicly.
7. Verify responses over HTTP/1.1 and HTTP/2 (if applicable) preserve header semantics; hop-by-hop headers must not be forwarded indiscriminately.

Proxy bugs can stay hidden if you test the gateway solely against a mock backend without checking actual raw method/URI/body. Combine contract tests with proxy integration tests whenever signed data undergoes transformation.

## 12. When may a contract omit JSON?

Not every network or HTTP failure can emit a complete Problem Details response.

| Condition | Can emit schema-compliant JSON? | Test rule |
|---|---|---|
| HMAC verifier rejects before controller, response uncommitted | Yes | **Mandatory** per contract |
| Authorization denies after authentication, response uncommitted | Yes | **Mandatory** per contract |
| Controller throws validation exception, response uncommitted | Yes | **Mandatory** per contract |
| HTTP parser rejects malformed request-line/framing | Possibly no | Test status/connection behavior separately |
| Body exceeds limit at reverse proxy prior to app | Depends on proxy config | Test edge limits and error mapping |
| Streaming response already flushed partial bytes | Cannot alter HTTP status/body already sent | Test stream termination/transport/error telemetry |
| Client disconnects before server writes response | May deliver no response to client | Test cleanup, cancellation, and safe logging |
| TLS handshake fails prior to HTTP | No HTTP response | Test TLS/transport separately |

Do not write a rule asserting "every exception always returns JSON" and then force the application to write `401` after the response is committed. That produces corrupt responses, double writes, or JSON injected mid-stream.

For early failures at gateways/proxies, if uniform JSON is required, **configure the gateway/proxy itself** to generate the exact status/headers/body and test at its Internet-facing interface.

## 13. Security testing: contracts must not become oracles

### 13.1. Many internal causes, one public response

Construct a fixture group:

```text
A: missing_signature
B: unknown_key
C: revoked_key
D: wrong_mac
E: timestamp_outside_window
F: nonce_replay
G: tampered_body
H: tampered_method
```

Tests should compare **stable public fields**:

- `status`, `code`, `title`, `detail`, `type`, `Content-Type`, `WWW-Authenticate`.
- Do not require `requestId` to be identical since every request gets a new ID.
- Never disclose key existence, key version/revocation time, expected signature, or server canonical string.
- Never write `Authentication` into the security context, and never run business handlers on any auth-failure fixture.
- Never "burn nonces" using invalid-MAC requests: claim nonces only after MAC verification per threat model.

Do not infer from identical error bodies that the entire pipeline is constant-time. Key lookups, body reads, header parsing, and network latency can still create side channels; rate limiting, input bounds, lookup strategy, and safe MAC comparisons remain essential.

### 13.2. Sentinel checks

In the test environment, create:

```text
TEST_ONLY_SECRET_SENTINEL_4cc8
TEST_ONLY_SIGNATURE_SENTINEL_29e1
TEST_ONLY_CANONICAL_SENTINEL_a75f
```

After sending failing requests, scan public responses (headers/body), low-privilege structured logs, and telemetry. These sentinels **must never appear** anywhere disallowed by the contract. Internal diagnostic logs may record request ID, route template, bounded reason, hop, and pseudonymized credential reference; never log secrets, raw signatures, or full bodies.

When a malformed-signature fixture embeds a sentinel, the HMAC parser must return the generic public response rather than echoing the raw header input into `detail`. When using JSON Schema with `additionalProperties: true`, sentinel checks are even more critical because the schema itself does not forbid new fields.

## 14. Separating authentication and authorization errors in the contract suite

An authorization test requires **genuinely succeeding authentication**. For example:

```text
Given:
  client-a has active key, fresh nonce, valid MAC
  client-a holds scope orders:read only

When:
  POST /partner/orders/42/delete
  validly signed over method, raw path, body, timestamp, and nonce

Then:
  HMAC authentication = success
  authorization = denied
  HTTP 403 ACCESS_DENIED
  no delete operation occurs
```

If a test sends an invalid signature expecting `403`, it tests authentication failure rather than proving authorization. Conversely, returning `401` to an authenticated principal lacking permission misleads consumers into rotating keys and retrying needlessly. A policy may use `404` to hide resource existence; if so, define and test it consistently.

### 14.1. Altering the HTTP method after signing

A common regression: client signs `GET`, proxy changes it to `DELETE` while keeping the signature. If the canonical contract includes the method at the verification point, the MAC must fail. To test accurately:

1. Sign a fresh GET request with valid timestamp and unused nonce.
2. Change **only** the actual HTTP method to DELETE before sending, keeping all other fields intact.
3. Target a route passing through the HMAC verifier rather than returning 405 earlier.
4. Assert internal invalid MAC, public 401, and zero delete handler execution.
5. Control test: validly sign DELETE with an active credential → MAC passes; if delete scope is absent, 403.

A test receiving 401 because the nonce from a positive fixture was already claimed **does not prove** method binding. Pair contract tests with component tests or internal instrumentation identifying the failure branch.

## 15. Gateways, key rotation, and retries: contracts go beyond JSON

### 15.1. Key rotation

During rotation, old and new keys can both be ACTIVE. Once the old key is revoked, requests validly signed with the old secret must be rejected. Public 401 does not need to say "old key revoked"; yet success/failure contracts must be tested for every state.

| Credential state | HMAC cryptographically valid | Expected authentication |
|---|---|---|
| Old key ACTIVE within transition window | Yes | Pass if timestamp/nonce/other policies are valid |
| New key ACTIVE | Yes | Pass if other conditions are valid |
| Old key REVOKED | Yes | 401 auth failure |
| Unknown Key ID | No accepted credential | 401 auth failure |
| Credential store unavailable | Cannot verify | Fail-closed, 5xx per policy |

Never convert a store timeout error into unknown key or revoked key; it is an infrastructure failure, and trying a new secret on the client will not resolve it.

### 15.2. Retries and idempotency

A 401 contract may advise clients to check clock/key/nonce, **not** promise that retrying with the identical signature will succeed. With nonce replay protection, retries require a new timestamp/nonce and a freshly computed signature. For payment/order creation requests, a fresh nonce **does not prevent duplicate transactions** if the prior attempt executed and its response was lost; business-layer idempotency keys are required.

On 429/503/504, clients may perform bounded backoff using `Retry-After` when present; however, timeouts do not prove the backend failed to commit. Consumer contract tests should assert that SDKs never unconditionally retry non-idempotent requests.

### 15.3. Internal 401 vs. external 401

The backend may reject an internal gateway signature (revoked gateway key, wrong audience, internal-hop nonce replay). Although the internal status is 401, the fault does not lie with the Internet client's credentials. The gateway must map the response per the defined public error policy and log/alert on the internal incident. Tests must catch gateways forwarding internal `WWW-Authenticate` challenges verbatim or telling clients "invalid client secret" when the gateway's own key was wrong.

## 16. CI/CD workflow and contract changes

An error contract is reliable only when continuously verified at multiple layers:

```mermaid
flowchart TD
    A["Versioned Spec / JSON Schema / OpenAPI"] --> B["Unit tests: mapping and ProblemFactory"]
    B --> C["Spring provider contract tests"]
    C --> D["Gateway-to-backend integration tests"]
    D --> E["Consumer SDK contract tests"]
    E --> F["End-to-end stage / security negative cases"]
    F --> G["Release with monitoring"]
```

Suggested layering for fast yet deep coverage:

| Layer | When run | Purpose |
|---|---|---|
| Unit | Every commit | Exception→HTTP status/code mapping, body factory, header policy |
| Provider contract | Every PR/CI build | Security chain and controller responses obey schema |
| Consumer contract | On SDK/API changes | Consumer parses and reacts properly; provider meets expectations |
| Gateway integration | Proxy/security PRs or nightly | Cross-hop rewrites/header forwarding/error mapping |
| Negative security tests | Security PRs, nightly, release gate | Nonce replay, invalid MAC, revoked key, spoofed headers |
| End-to-end stage | Pre-release | Components configured near production |
| Runtime canary / monitoring | Post-deploy | Drift in 401/403/503, content-type, challenges, key rotation |

### 16.1. Compatible vs. incompatible changes

| Change | Typical assessment | How to handle |
|---|---|---|
| Add safe new public extension field; consumer ignores unknown | Potentially compatible | Test provider allowlist and consumer tolerance |
| Rename `requestId` to `traceId` without alias | Breaking | Version/migrate, update SDK and tests |
| Change `status` from integer to string | Breaking | Never do silently |
| Replace `AUTHENTICATION_FAILED` with `INVALID_SIGNATURE` | Breaking and risks leaking causes | Keep code or ship new contract version with security review |
| Remove `WWW-Authenticate` from 401 | HTTP/contract violation | Block release |
| Turn 503 Redis unavailable into 401 | Error semantics violation | Block release |
| Gateway forwards internal challenge | Boundary/security contract violation | Block release |
| Change `detail` wording on non-security errors not parsed by consumers | Potentially compatible | Depends on published localization/message contract |
| Change committed request ID format | Potentially breaking | Check regex/SDK and bump version if needed |

When supporting multiple API versions concurrently, run the contract suite per version/route. Never update snapshot tests to "match the new response" without verifying whether the change breaks clients or leaks data.

### 16.2. Recording contract test results

A useful test report lists:

```text
Contract: partner-hmac-errors-v1
Provider: gateway public edge + backend HMAC verifier
Consumer: partner Java SDK
Fixture: revoked_key
Expected: 401 / AUTHENTICATION_FAILED
Observed: 401 / AUTHENTICATION_FAILED
Headers: WWW-Authenticate, Content-Type, Cache-Control PASS
Problem JSON schema: PASS
RequestId header/body match: PASS
No secret sentinel: PASS
Handler side effects: NONE
Internal reason (restricted): credential_revoked
Verdict: PASS
```

Never write shared secrets, raw signatures, canonical bodies, or sensitive request headers into CI artifacts. Failure logs should show fixture name, route template, hop, and synthetic request ID sufficient for reproduction, not full requests containing secrets.

## 17. Complete acceptance test matrix

This table serves as a checklist for implementing the actual contract test suite:

| # | Fixture | Expected public response | Invariant to verify |
|---:|---|---|---|
| 1 | Missing all HMAC headers | 401 / `AUTHENTICATION_FAILED` | Proper challenge, no handler |
| 2 | Missing signature only | 401 / `AUTHENTICATION_FAILED` | Same public shape as unknown key |
| 3 | MAC wrong by one byte | 401 / `AUTHENTICATION_FAILED` | No expected MAC leaked |
| 4 | Unknown Key ID | 401 / `AUTHENTICATION_FAILED` | No key existence leak |
| 5 | Revoked key | 401 / `AUTHENTICATION_FAILED` | Never state "revoked" publicly |
| 6 | Timestamp expired/future | 401 / `AUTHENTICATION_FAILED` | No internal policy details leaked |
| 7 | Reused nonce | 401 / `AUTHENTICATION_FAILED` | Handler not called a second time |
| 8 | Body altered by one byte post-signing | 401 / `AUTHENTICATION_FAILED` | Right internal reason; do not claim nonce on bad MAC |
| 9 | HTTP method changed post-signing | 401 if reaching verifier | Do not mistake 405 for HMAC proof |
| 10 | URI/query rewritten by proxy against contract | 401 at verification point | Pinpoint failing hop; never leak canonical |
| 11 | Active key, valid HMAC, missing permission | 403 / `ACCESS_DENIED` | Auth passes, authz fails |
| 12 | Malformed JSON syntax with valid HMAC over those bytes | 400 / `INVALID_REQUEST` | Parser/controller error, not MAC |
| 13 | Body exceeds app limit | 413 / `PAYLOAD_TOO_LARGE` | No unbounded reading/buffering |
| 14 | Oversized header at connector | 431/400 per connector | Document valid exception for missing JSON |
| 15 | Quota/rate limit | 429 / `RATE_LIMITED` | Not confused with wrong signature |
| 16 | Redis replay store timeout | 503/5xx per policy | Fail-closed; never fake as nonce replay |
| 17 | Credential store unavailable | 503/5xx per policy | Never fake as unknown key |
| 18 | Gateway connection pool timeout | 503/5xx per policy | Never turn into 401 |
| 19 | Gateway/backend upstream timeout | 504 / `UPSTREAM_TIMEOUT` | Proper retry/idempotency semantics |
| 20 | Backend returns internal 401 challenge | Public mapping per policy | Never forward internal realm |
| 21 | Key rotation old/new active | Auth passes with valid key/policy | Correct principal/tenant |
| 22 | Old key revoked post-rotation | 401 / `AUTHENTICATION_FAILED` | Same public response as unknown key |
| 23 | Client disconnects before error sent | Possibly no response | No double-write attempt |
| 24 | Streaming response already committed then error | Per transport, no new JSON | Do not append 401 post-commit |
| 25 | Two concurrent duplicate-nonce requests across two nodes | At most one auth pass | Real atomic replay claim |
| 26 | Request ID/header spoofing | Safe ID managed by ingress | Never echo CRLF or oversized strings |
| 27 | Consumer receives new extension field | Parses if compatible | Independent of JSON ordering |
| 28 | Gateway misconfig alters Content-Type | Contract test fails | Never serve HTML labeled as JSON |
| 29 | Error body status mismatches HTTP status | Contract test fails | Cross-field invariant caught |
| 30 | Secret appears in `detail` or extension | Contract test fails | Sentinel/security assertions |

A CI suite should maintain **at least one positive control** per negative group: e.g., active credential + valid MAC/freshness must pass authentication, and fully authorized requests must reach the handler. If a broken verifier rejects every request, running negative tests alone produces a false-green suite.

## 18. Practical exercise: building an error contract for a partner API

The exercise system comprises:

- Client signing `POST /partner/payments` with `HMAC-SHA256`, canonical string containing method, raw path/query, key ID, timestamp, nonce, and SHA-256 of body bytes.
- Gateway verifying client HMAC, checking clock skew and nonce via Redis, then optionally rewriting and re-signing requests toward the backend.
- Spring Security backend verifying gateway signature, principal/tenant, and authorization.
- Client SDK reacting properly to 401, 403, 429, and 503.

### Tasks

1. **Publish error contract v1:** define media type, JSON fields, status/code mapping, `WWW-Authenticate` for 401, cache policy, request ID, and retry metadata. Specify parser/stream edge cases unable to emit JSON.
2. **Create JSON Schema/OpenAPI:** put the code enum and required properties in a versioned schema; add assertions that body status matches HTTP status and header/body request IDs match.
3. **Create fixtures:** unknown key, revoked key, invalid MAC, replay, expired timestamp, tampered body, active key lacking write scope, Redis timeout, and gateway timeout.
4. **Write provider tests:** at least one Spring MVC or WebFlux test each for 401 and 403; use valid HMAC fixtures to test 400/403 rather than faking other errors with invalid signatures.
5. **Write consumer tests:** mock HTTP 401/403/429/503, verifying the SDK does not parse `detail` as an enum and never retries payment requests indefinitely.
6. **Write gateway tests:** simulate internal backend challenges, pool/timeout errors, and URI/body rewrites; assert mapping to public status/body/headers.
7. **Write security assertions:** test secret sentinels, unauthenticated request-supplied key IDs, and expected MAC/canonical strings; prove none appear in public responses or logs.
8. **CI integration:** run schema validation, provider/consumer contracts, negative security tests, and proxy smoke tests; emit reports of fixture/status/headers/schema/side effects without leaking secrets.

### Self-check questions

1. Why is checking HTTP 401 alone insufficient to be called an *error contract* test?
2. What does `WWW-Authenticate` mean on 401, and why shouldn't an internal realm from gateway/backend be forwarded verbatim?
3. When a key is revoked, should "key revoked" be returned to the client or recorded only as an internal reason?
4. Why must `status` in JSON match the HTTP status line, yet JSON Schema alone cannot verify it?
5. Why must JSON validation tests validly sign the **malformed JSON bytes** so HMAC still passes?
6. Why shouldn't consumer assertions hardcode request IDs, JSON property ordering, and `Content-Type` parameters?
7. On a Redis timeout after `SET NX`, why can't you deduce the nonce is definitely unused?
8. Why does a 403 test require a positive authentication fixture?
9. Why is returning public 5xx on a gateway–backend key failure more sensible than returning public 401 telling Internet clients to rotate their secrets?
10. Once a response is committed, what does the contract still require and what can it no longer promise?
11. How do tests catch a provider adding an extension field containing a secret even when JSON Schema allows additional properties?
12. If a provider changes an error code and the updated snapshot test turns green, why might that still not be a compatible change?

**Target outcome:** learners build an **automatically testable error contract v1** across client, gateway, and backend: stable status/headers/Problem Details, actionable codes for consumers, strict separation of authentication and authorization, fail-closed and properly classified Redis/connection errors, realistic treatment of parser/stream edge cases, and zero leakage of sensitive HMAC data into public responses.
