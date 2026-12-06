# Contract Testing Between Provider, Consumer, and OpenAPI

> **Chapter:** Testing  
> **Module:** **INTEGRATION_API_REST** — designing REST APIs around resources, URIs, HTTP methods and status codes, and clear data contracts; learning pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.
>
> **Key takeaway:** An endpoint returning HTTP `200` in a unit test does not prove a real client can integrate with it. **Contract testing** verifies the externally observable commitments over HTTP between the service-providing API (**provider**) and the calling application (**consumer**). **OpenAPI** serves as the shared specification, while consumer contracts capture the behaviors consumers actually depend on. The provider must verify that the deployed version fulfills those commitments.

## 1. Why Do We Need Contract Testing?

Suppose `orders-api` supplies orders to `storefront-web` and `billing-service`:

```http
GET /v1/orders/ord-1001 HTTP/1.1
Host: api.example.test
Authorization: Bearer <test-access-token>
Accept: application/json
```

The response the consumer was built against:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-1001-v3"

{
  "id": "ord-1001",
  "status": "PAID",
  "amountMinor": 12950,
  "currency": "USD",
  "createdAt": "2026-11-18T09:30:00Z"
}
```

Suppose the provider renames `amountMinor` to `amount`, or returns `status="SETTLED"` while the consumer only understands `NEW`/`PAID`/`CANCELLED`. The provider might still pass all of its own tests, yet `billing-service` could miscalculate money or fail deserialization.

Contract testing resolves this **expectation mismatch**. Learners should achieve the following outcomes:

1. Distinguish provider, consumer, OpenAPI specification, consumer-driven contract, contract artifact, and provider verification.
2. Identify which parts of the HTTP contract must be tested: method, path, query, headers, auth, status, content type, body schema, domain values, and errors.
3. Write consumer tests against a constrained mock provider, provider tests with Spring MVC, and connect them using versioned contract artifacts.
4. Apply compatibility gates when changing schemas/APIs, even when clients and servers deploy independently.
5. Explain the limits of contract testing and combine it appropriately with unit, integration, security, and end-to-end tests.

## 2. Terminology and Responsibility Boundaries

| Term | In This Example | Responsibility |
|---|---|---|
| **Provider** | `orders-api` | Owns the implementation and publishes usable HTTP behavior. |
| **Consumer** | `storefront-web`, `billing-service` | Sends requests and relies on a subset of provider behaviors. |
| **OpenAPI document** | `openapi.yaml` | Describes resources, operations, parameters, security schemes, statuses, schemas, and examples. |
| **Consumer contract** | Pact interaction or equivalent artifact | Specifies what a consumer needs and expects in a given scenario. |
| **Provider verification** | Provider tests run against contracts | Proves a specific provider revision satisfies published interactions. |
| **Compatibility check** | Spec diff or verification against active consumers | Detects breaking changes before deployment. |
| **Contract broker/registry** | Pact Broker or metadata-backed artifact store | Stores contracts, consumer/provider versions, branches, environments, and verification results. |

**A provider does not have to be an external company.** Any service exposing an API to independent consumers has a contract boundary. Browser-based API callers are also consumers; however, CORS/cookies/CSP generally require dedicated browser tests because OpenAPI schemas do not fully capture browser policies.

One consumer might depend only on `id`, `status`, and `amountMinor`. Another might depend on `ETag`, pagination, or `404` error codes. Therefore:

- **OpenAPI** describes the *published* API and capabilities the provider promises.
- **Consumer-driven contracts (CDC)** describe the *behaviors consumers actually need* to function.
- **Provider verification** executes those expectations against the provider in a reproducible data state.
- **End-to-end tests** verify flows across multiple real components; there are usually fewer of them because they are costly and harder to keep stable.

An OpenAPI file merely sitting in a repository **is not contract testing** unless implementations or consumer behaviors are verified against it.

### 2.1. Types of Contracts to Distinguish

**Wire contract:** method, URI, headers, status, encoding, media type, JSON shape.

**Schema contract:** required fields, data types, formats, enums, value ranges, nullability, unknown fields, pagination structure.

**Semantic contract:** what `status=PAID` means, the unit of `amountMinor`, order ownership, the meaning of `404`/`409`, idempotency, and when a request takes effect.

**Operational contract:** timeouts, `429`, `Retry-After`, cache semantics, size limits, retry behavior, SLAs; some are documented in OpenAPI, while others require resilience/observability tests beyond schemas.

Contract tests focus on what consumers **observe and rely upon**. Do not lock down implementation details such as table names, controller classes, DB structure, or JSON field order if consumers do not require them.

## 3. How Do the Three Roles Coordinate?

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Contract registry
    participant P as Provider CI
    participant D as Deployment gate

    C->>C: Test client against mock provider
    C->>B: Publish contract + consumer version
    P->>B: Fetch relevant consumer contracts
    P->>P: Seed provider states + verify HTTP
    P->>B: Publish verification + provider version
    D->>B: Check compatibility of versions to deploy
    B-->>D: Allow or block based on results
```

A typical change cycle:

1. The consumer describes key interactions and runs tests against a mock provider. The tests prove **the client sends the expected requests and handles the contracted responses**. Because the mock is programmed to return those responses, this step **does not prove the real provider works**.
2. The contract artifact is stored with consumer name, version (usually commit SHA), branch, and metadata to avoid mixing up stale versions.
3. Provider CI fetches the contracts it must satisfy, prepares data via **provider states**, and runs verification against the real/test provider instance.
4. The registry records “provider revision P verified contract revision C”; deployment gates check the exact version pair and target environment, rather than assuming any single historical pass suffices.
5. Provider and consumer deploy in compatible order. If a consumer needs a new field, the provider typically deploys first with the new field added in a backward-compatible way; only then does the consumer start using it.

**Important:** “Consumer tests pass” and “Provider verification passes” are two distinct pieces of evidence. Passing tests on one side must never substitute for verification on the other.

### 3.1. How Do API-First and Consumer-Driven Differ?

Both workflows are valid.

**API-first / schema-driven:**

```text
Design OpenAPI
    -> review and lint
    -> generate client/server stubs if needed
    -> implement
    -> validate provider requests/responses against OpenAPI
    -> consumer integration tests
```

**Consumer-driven:**

```text
Consumer writes needed interactions
    -> run mock provider & publish contract
    -> provider verifies
    -> registry confirms compatible versions
    -> deploy
```

You can use **both**: OpenAPI serves as the broad public contract, while consumer contracts measure exact critical behaviors per consumer. Contract testing does not replace OpenAPI design, and OpenAPI linting/diffing does not prove the provider's actual logic.

## 4. Sample OpenAPI Specification: Orders

Here is an OpenAPI **3.1** example for `GET /v1/orders/{orderId}`. The goal is to illustrate a contract clear enough to test, not a complete production spec of all operations.

```yaml
openapi: 3.1.0
info:
  title: Orders REST API
  version: 1.2.0
servers:
  - url: https://api.example.test

paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read an order accessible to the caller
      description: >
        Requires orders.read permission and object-level read access per tenant/owner.
        amountMinor is the smallest unit of currency; not a floating-point number.
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            pattern: "^ord-[0-9]+$"
      responses:
        "200":
          description: Order read successfully
          headers:
            ETag:
              description: Entity tag for conditional requests
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
              example:
                id: ord-1001
                status: PAID
                amountMinor: 12950
                currency: USD
                createdAt: "2026-11-18T09:30:00Z"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "404":
          $ref: "#/components/responses/NotFound"
        "429":
          $ref: "#/components/responses/RateLimited"

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer

  schemas:
    Order:
      type: object
      required: [id, status, amountMinor, currency, createdAt]
      properties:
        id:
          type: string
          pattern: "^ord-[0-9]+$"
        status:
          type: string
          enum: [NEW, PAID, CANCELLED]
        amountMinor:
          type: integer
          format: int64
          minimum: 0
        currency:
          type: string
          enum: [USD]
        createdAt:
          type: string
          format: date-time
      # Responses may add compatible properties in the future.
      additionalProperties: true

    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string

  responses:
    Unauthorized:
      description: Missing or invalid token
      headers:
        WWW-Authenticate:
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    Forbidden:
      description: Authenticated but not permitted
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    NotFound:
      description: Order not found or resource hidden per policy
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    RateLimited:
      description: API rate limit exceeded
      headers:
        Retry-After:
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
```

Constraints to understand accurately:

- `operationId` helps client generators and identifies operations; renaming it can be a **breaking change for generated clients** even if the HTTP path stays the same.
- `required` in a **response** obligates the provider to return those fields. `additionalProperties: true` allows future field additions, provided consumers also use parsers that tolerate unknown fields.
- `amountMinor` is an integer; consumers must not guess whether it means USD or cents if unspecified. For each currency, the minor unit is defined by monetary policy; never use `double` for money.
- `status` uses a closed enum. Adding `REFUNDED` to a response can break clients with exhaustive switches or strict enum parsers; **never assume adding an enum value is automatically backward-compatible**.
- `format: date-time` describes RFC 3339 formatting. In OpenAPI 3.1/JSON Schema, `format` validation may act purely as an annotation unless tools enable assertion; verify your validator's behavior.
- `bearerAuth` only describes the Bearer scheme in OpenAPI; checking issuer/audience/JWT signature/introspection, `orders.read` scope, and owner/tenant must be enforced by security implementation and tests. Some teams use OAuth2 security schemes to declare scopes; match the description to the real architecture.
- `ETag` can appear on 200; if consumers rely on conditional requests, add contracts for `If-None-Match` and `304 Not Modified`, along with cache/security semantics.
- The `Retry-After` header is either an HTTP-date or a number of seconds. The contract should state whether consumers handle both formats and cap backoff.

### 4.1. Error Responses Are Also Part of the Contract

```http
GET /v1/orders/ord-9999 HTTP/1.1
Authorization: Bearer <test-access-token>
Accept: application/json
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Order not found",
  "status": 404
}
```

If a consumer relies on `404` to display “order does not exist”, changing the provider to return `200` with `{"error":"not_found"}` breaks the contract even though the JSON is valid. If the provider returns `401` for every unauthorized scenario, clients may keep prompting for login even with a valid token; distinguish `401` (authentication) and `403` (authorization) in both contracts and tests.

In multi-tenant systems, servers may return `404` to avoid leaking the existence of another tenant's object. This must be an intentional, consistently tested policy—not an accidental controller outcome.

## 5. Starting from the Consumer: What Does It Actually Depend On?

Suppose `storefront-web` only displays ID, status, amount, and creation timestamp. Consumer tests must prove:

- The client sends the **right HTTP method/path/headers** and passes the access token properly.
- The client parses the contracted required fields without reading unguaranteed fields.
- The client handles `200`, `404`, `401`, and `429` appropriately.
- The client **does not depend on** JSON key ordering or unused fields.
- The client does not assume every 2xx carries the same body or swallow errors as an empty order.

### 5.1. Consumer Java/Spring RestClient

Spring Framework 6.1+ example using `RestClient`. For brevity, Jackson/`Instant` are assumed to be configured by a Spring Boot application with Java Time support. In another stack, configure serializers/deserializers accordingly.

```java
package example.storefront.client;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.time.Instant;
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

@JsonIgnoreProperties(ignoreUnknown = true)
record OrderView(
    String id,
    String status,
    Long amountMinor,
    String currency,
    Instant createdAt
) { }

public final class OrdersClient {
    private final RestClient http;

    public OrdersClient(RestClient http) {
        this.http = http;
    }

    public OrderView find(String id, String token) {
        OrderView result = http.get()
            .uri("/v1/orders/{id}", id)
            .headers(h -> h.setBearerAuth(token))
            .retrieve()
            .body(OrderView.class);

        if (result == null || !id.equals(result.id())
                || result.status() == null || result.status().isBlank()
                || result.amountMinor() == null || result.amountMinor() < 0
                || !"USD".equals(result.currency())
                || result.createdAt() == null) {
            throw new IllegalStateException("Invalid provider response");
        }
        return result;
    }
}
```

`OrderView` is the structure used by the consumer. Production code should validate thoroughly: `status` belongs to a known set or handles unknown values, `amountMinor >= 0`, `currency` is valid, `createdAt` parses cleanly, and response byte size is bounded. The example shows **you cannot blindly trust provider responses** just because contract tests are green in CI.

### 5.2. Testing the Consumer Without Running the Real Provider

Spring Test's `MockRestServiceServer` can intercept requests from `RestClient` and return expected mock responses:

```java
package example.storefront.client;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

class OrdersClientTest {

    @Test
    void sendsExpectedGetAndReadsDocumentedFields() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        OrdersClient client = new OrdersClient(
            builder.baseUrl("https://api.example.test").build());

        server.expect(requestTo(
                "https://api.example.test/v1/orders/ord-1001"))
            .andExpect(method(HttpMethod.GET))
            .andExpect(header(
                HttpHeaders.AUTHORIZATION, "Bearer test-token"))
            .andRespond(withSuccess("""
                {
                  "id":"ord-1001",
                  "status":"PAID",
                  "amountMinor":12950,
                  "currency":"USD",
                  "createdAt":"2026-11-18T09:30:00Z",
                  "futureOptionalField":"ignored-by-consumer"
                }
                """, MediaType.APPLICATION_JSON));

        OrderView result = client.find("ord-1001", "test-token");
        assertThat(result.id()).isEqualTo("ord-1001");
        assertThat(result.status()).isEqualTo("PAID");
        assertThat(result.amountMinor()).isEqualTo(12950L);
        server.verify();
    }

    @Test
    void propagatesNotFoundWithoutPretendingSuccess() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        OrdersClient client = new OrdersClient(
            builder.baseUrl("https://api.example.test").build());

        server.expect(requestTo(
                "https://api.example.test/v1/orders/ord-9999"))
            .andRespond(withStatus(HttpStatus.NOT_FOUND)
                .contentType(MediaType.valueOf("application/problem+json"))
                .body("""
                    {"type":"about:blank","title":"Not Found","status":404}
                    """));

        assertThrows(HttpClientErrorException.NotFound.class,
            () -> client.find("ord-9999", "test-token"));
        server.verify();
    }

    @Test
    void rejectsMissingRequiredAmountInsteadOfTreatingItAsZero() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        OrdersClient client = new OrdersClient(
            builder.baseUrl("https://api.example.test").build());

        server.expect(requestTo(
                "https://api.example.test/v1/orders/ord-1001"))
            .andRespond(withSuccess("""
                {
                  "id":"ord-1001",
                  "status":"PAID",
                  "currency":"USD",
                  "createdAt":"2026-11-18T09:30:00Z"
                }
                """, MediaType.APPLICATION_JSON));

        assertThrows(IllegalStateException.class,
            () -> client.find("ord-1001", "test-token"));
        server.verify();
    }
}
```

**Significance and limitations of this test:**

- Verifies the request path and how the consumer handles **several** representative responses.
- Because the test uses responses **constructed by the consumer itself**, the provider could still return wrong fields, different statuses, or drop headers while consumer tests stay green.
- `@JsonIgnoreProperties(ignoreUnknown = true)` on `OrderView` ignores `futureOptionalField` when responses expand. If using another mapper/SDK, explicitly check unknown-property policies. Do not rely on “open schemas” if the client rejects unknown fields.
- Using `Long` for `amountMinor` detects missing fields (`null`); using primitive `long` can cause some deserializer configurations to default to `0`, making a missing price look like zero. Consumer validation must reject missing or mistyped critical fields.
- This test layer must connect to **contract artifacts and provider verification**, or be paired with OpenAPI validation on the provider, to establish two-sided evidence.
- In practice, test tokens must never be production credentials; this test does not prove OAuth/JWT verification works.

### 5.3. Consumer-Driven Contracts with Pact: Interaction Model

With Pact, consumer tests use a Pact mock provider, declare interactions with **request matchers**, **response matchers**, and **provider states**, and then let the framework generate a versioned contract file. An *illustrative representation, not official Pact JSON syntax*:

```yaml
consumer: storefront-web
provider: orders-api
given: "order ord-1001 exists and is visible to user-42"
uponReceiving: "GET an owned order"
request:
  method: GET
  path: /v1/orders/ord-1001
  headers:
    Authorization: "Bearer <test-token>"
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    id: ord-1001
    status: PAID
    amountMinor: 12950
    currency: USD
    createdAt: "2026-11-18T09:30:00Z"
matchers:
  id: "ord-[0-9]+"
  status: "enum NEW|PAID|CANCELLED"
  amountMinor: "integer >= 0"
```

Actual contracts must be generated by the Pact library matching the Pact specification version in use; the syntax above simply explains the parts. Avoid **overly broad** matchers (“any string is fine”) that allow the provider to change `status` from `PAID` to `UNKNOWN` with tests still passing. Conversely, avoid rigidly matching values without contract significance such as exact timestamps when the consumer only requires “a valid date-time”. Use matchers at the right precision: exact for methods/paths/correlating identifiers, and type/regex/format for fields allowed to vary.

**Provider state** is the precondition, e.g., “ord-1001 exists, belonging to tenant A and user-42”. It is a **provider-side test-fixture setup instruction**, not a public endpoint for production clients. Provider states may insert records, fake downstreams, or reset data to make verification deterministic.

When multiple consumers use a provider, each consumer publishes its own interactions. The provider must verify contracts **relevant to currently deployed consumer versions**, not only the latest contracts on the main branch.

## 6. Provider Verification with Java/Spring

On the `orders-api` side, provider verification must prove the real endpoint satisfies the interactions. Three verification layers should be combined:

1. **Provider HTTP behavior:** test the application via MockMvc/WebTestClient or an HTTP server with fixtures, including filters/security/serialization depending on test scope.
2. **OpenAPI conformance:** use a validator taking OpenAPI and actual requests/responses to verify statuses, headers, media types, and schemas, rather than repeating manual assertions alone.
3. **Consumer contracts:** run the Pact/Spring Cloud Contract verifier (or equivalent) against provider states and record results per provider version.

### 6.1. MockMvc Example Verifying Response and Access Control

Assume `orders-api` uses Spring Boot 3, Spring Security, and Spring MVC. The sample below assumes the test database is seeded with `ord-1001` owned by subject `user-42`. Fixture filenames are illustrative placeholders to create in a real project; no fixture files exist in this lesson.

```java
package example.orders.contract;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class GetOrderProviderTest {

    @Autowired MockMvc mvc;

    @Test
    @Sql("/fixtures/owned-order.sql")
    void readsOwnOrderUsingPublishedContract() throws Exception {
        mvc.perform(get("/v1/orders/ord-1001")
                .with(jwt()
                    .jwt(j -> j.subject("user-42"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read"))))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(header().exists(HttpHeaders.ETAG))
            .andExpect(jsonPath("$.id").value("ord-1001"))
            .andExpect(jsonPath("$.status").value("PAID"))
            .andExpect(jsonPath("$.amountMinor").value(12950))
            .andExpect(jsonPath("$.currency").value("USD"))
            .andExpect(jsonPath("$.createdAt").exists());
    }

    @Test
    @Sql("/fixtures/owned-order.sql")
    void deniesReadingOrderWithoutScope() throws Exception {
        mvc.perform(get("/v1/orders/ord-1001")
                .with(jwt()
                    .jwt(j -> j.subject("user-42"))
                    .authorities()))
            .andExpect(status().isForbidden());
    }

    @Test
    @Sql("/fixtures/owned-order.sql")
    void hidesOtherTenantOrder() throws Exception {
        mvc.perform(get("/v1/orders/ord-1001")
                .with(jwt()
                    .jwt(j -> j.subject("user-from-other-tenant"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read"))))
            // Example policy: do not reveal order existence.
            .andExpect(status().isNotFound());
    }
}
```

In the second test, `jwt()` may add default authorities from test claims, so specify an empty authority list explicitly to test “missing scope” reliably:

```java
.with(jwt()
    .jwt(j -> j.subject("user-42"))
    .authorities())
```

An integration test must have real fixtures, real resource authorization, and the provider's HTTP response configuration. If the controller returns the wrong `Content-Type` or omits `ETag` when the contract requires ETag, the test must fail.

**Important:** `with(jwt())` from `spring-security-test` simulates an Authentication; it **does not verify JWT signatures, JWKS, or real audiences**. Token-security requirements must be verified by integration tests passing real Bearer tokens through `JwtDecoder`/introspection or dedicated security tests. Provider verification must also check owner/tenant against real data, never assuming a `scope` grants access to every object.

### 6.2. Schema Validation Goes Beyond a Few jsonPath Assertions

MockMvc `jsonPath("$.id")` checks one field on one response. It does not automatically check:

- All `required` fields are present across scenarios.
- `amountMinor` is always a non-negative integer with no overflow bugs.
- `createdAt` obeys the configured date-time format.
- `401`/`404`/`429` responses carry `application/problem+json`.
- Media types, statuses, headers, and request parameters match OpenAPI.
- Other paths/operations also conform to the spec.

Add an **OpenAPI request/response validation** step using a validator compatible with your chosen OpenAPI version (3.0 and 3.1 differ in JSON Schema support), running against real responses in tests or staging. When a validator does not enforce `format` or business constraints, add explicit assertions. Never treat tests against generated stubs as provider behavior tests: stubs simulate the contract, while tests must call the real implementation.

### 6.3. Provider States and Multi-Consumer Verification

A provider state handler should:

- Have a clear name and reproducible state (`"order ord-1001 exists for user-42"`, `"order does not exist"`).
- Prepare the DB/test repository or stub necessary external services, **without replacing the endpoint being verified**.
- Isolate tests from each other to avoid order-dependent pass/fail outcomes.
- Fix the clock when testing `createdAt`, `ETag`, token expiry, or idempotency TTL.
- Never grant “global admin” tokens/roles when an interaction tests standard user policies.
- Sanitize sensitive data and keep production access tokens out of contract artifacts.

When a Pact verifier calls `GET /v1/orders/ord-1001`, it must receive responses from the provider application in the corresponding state. Passing verification is tied to a specific **provider version/commit** and contract version. If provider code changes after verification, old results no longer prove the new revision is compatible.

## 7. Testing HTTP Contracts Deeper Than JSON Schemas

### 7.1. URIs, Queries, and Pagination

Example `GET /v1/orders?limit=20&cursor=...`. The contract should specify:

| Commitment | Example to Test |
|---|---|
| URI/resource | `GET /v1/orders` is a collection; `/v1/orders/{id}` is a single resource. |
| Query params | `limit` default/max, optional `cursor`, allowlisted filters/sorts. |
| Page envelope | `items[]`, `nextCursor`, optional `total` per contract. |
| Ordering | Deterministic sort with tie-breaker; never assume order if unpromised. |
| Cursor | Cursors from other tenants/filters are rejected; contain no sensitive data. |
| Empty results | `200` with `items: []` or `204`? Pick one in the spec and test accordingly. |

Contract tests can use matchers to check that `nextCursor` is a valid string/nullable value; **pagination stability while data changes** requires DB integration tests or multi-request scenario tests, because a single snapshot body cannot prove it.

### 7.2. Status Codes and Problem Details

| Scenario | Typical Reasonable HTTP Status | What to Verify |
|---|---|---|
| Successful read | `200 OK` | Media type, body, cache headers if applicable. |
| Resource created | `201 Created` | `Location`, body ID, authorization, and persisted state. |
| Long job accepted | `202 Accepted` | Job ID/status URL; do not report completion yet. |
| Delete/update with no body | `204 No Content` | Truly empty body, no hidden JSON `null`. |
| Missing/invalid credentials | `401 Unauthorized` | Proper `WWW-Authenticate`; no leaked tokens. |
| Valid credentials, insufficient rights | `403 Forbidden` | No data leak; distinct from 401. |
| Missing/hidden resource | `404 Not Found` | Consistent owner/tenant policy. |
| ETag/version conflict | `409 Conflict` / `412 Precondition Failed` as applicable | Clear race condition and version semantics. |
| Quota exceeded | `429 Too Many Requests` | `Retry-After` if promised; client backoff. |
| Upstream dependency error | `502`/`503`/`504` depending on role | Error classification; never fake 200. |

`application/problem+json` per RFC 9457 is a standard way to represent errors. Never put stack traces, SQL, bearer tokens, or sensitive internal user IDs inside `detail`. If consumers branch on a specific `type`, that is part of the contract to test; `title` messages may be localized, so avoid hardcoding them if consumers only display them.

### 7.3. Security Contracts and Resource Ownership

OpenAPI `security: bearerAuth` only indicates the header/token scheme. Commitments such as the `orders.read` scope, tenant isolation, owner checks, token audience/issuer, and public endpoint configuration are **semantics that must be tested**.

A consumer contract for “successful GET order” must not use a fake admin token just to pass tests and then assume regular users have access. At a minimum, verify:

- **Unauthenticated:** missing/invalid Bearer -> 401.
- **Authenticated, missing scope:** -> 403.
- **Correct scope, wrong object owner/tenant:** -> 403 or 404 per policy.
- **Correct scope + owner:** -> 200 matching schema.
- **Wrong JWT audience/issuer, expired token:** -> 401 via real decoder in security integration tests.
- **Token unauthorized for sensitive data:** no leaked fields/attachments from other tenants.

**Never place real raw access tokens inside Pact artifacts**; match headers like `Bearer .+` in tests and use credential fixtures. Do not treat a bearer regex matcher as an authentication system substituting for real verification.

### 7.4. Caching, Conditional Requests, and Idempotency

A consumer relying on `ETag` needs scenarios such as:

```http
GET /v1/orders/ord-1001 HTTP/1.1
If-None-Match: "order-1001-v3"
Authorization: Bearer <test-access-token>
```

When unchanged, the provider may return:

```http
HTTP/1.1 304 Not Modified
ETag: "order-1001-v3"
```

Tests must verify cache policies, that ETag changes when the representation changes, and that authorization still applies; testing only 200 responses does not prove conditional semantics. Never cache private responses under keys lacking tenant/user discrimination.

For `POST /v1/orders` with `Idempotency-Key`, the contract should define:

1. The first request creates the order, e.g., `201 Created` and `Location`.
2. Retrying with the same key/fingerprint does not create a second order and returns the policy-defined outcome.
3. Same key with a different payload yields `409 Conflict` or a documented error.
4. Concurrent requests and retries after timeouts must be tested against a real DB/transaction; **a contract snapshot cannot prove a side effect occurred exactly once**.

Contracts tell consumers **how to call and interpret responses**; integration/concurrency tests prove transaction and state correctness.

### 7.5. Headers and Content Negotiation

`Accept: application/json`, `Content-Type: application/json`, and `application/problem+json` serve different roles. Providers may return `406 Not Acceptable` or `415 Unsupported Media Type` per contract. Pass real headers in tests to prevent MVC from silently defaulting to another format.

Response headers like `ETag`, `Location`, `Retry-After`, `Cache-Control`, and `Link` can be just as critical as the body. For browser consumers, `Access-Control-Expose-Headers` may be required if JavaScript needs to read non-safelisted headers; CORS/preflight/cookies/CSP must be tested in a browser because server-side HTTP contracts alone do not prove the browser permits reading the response.

## 8. Backward Compatibility: Which Changes Break the Contract?

Do not rely solely on version numbers like `1.2.3` or a green build. Evaluate changes by **data flow direction** and **active consumers**.

| Change on Provider/OpenAPI | Typical Impact | Recommendation |
|---|---|---|
| Add optional response field | Usually compatible if consumers ignore unknown fields. | Check strict parsers, generated clients, `additionalProperties`. |
| Remove/rename used response field | **Breaking** for consumers depending on that field. | Keep old field during transition; run contract verification. |
| Change `amountMinor` from integer to string or float | **Breaking** in both type and monetary semantics. | Add new field, migrate clearly, deprecate old field. |
| Add `REFUNDED` enum value to response | Can break exhaustive switches/strict enum parsers. | Provide unknown fallback or versioning strategy; check specific consumers. |
| Add required request body field | **Breaking** for older clients not sending it. | Start optional/with default, migrate consumers, then tighten safely. |
| Add optional request field | Usually compatible if provider still accepts old requests. | Supply default and ensure prior validation stays unchanged. |
| Narrow accepted request values | Breaking for clients sending previously valid values. | Contract test boundary requests. |
| Add valid request value | Usually compatible with old clients; provider extends behavior. | Preserve existing semantics. |
| Change endpoint/path/method/status/media type | Usually breaking. | Support side-by-side, time-boxed deprecation/aliases. |
| Change error `type` or status | Breaking if consumers branch on error codes. | Version/transition, negative contract tests. |
| Change security requirements, scopes, tenant policy | Potentially breaking and security-sensitive. | Security review, test authorization in both directions. |
| Remove actively used `Location`/`ETag` header | Breaking for resource-creating/caching clients. | Treat headers as first-class contract elements. |
| Rename `operationId` | No HTTP change, but can break generated SDKs. | Check SDK generation and consumer CI. |

**OpenAPI diffs are a first filter, not a final verdict.** Some tools classify “adding a response enum” as compatible or incompatible depending on settings; enforce policies matched to real consumers. Likewise, “adding a required response field” may not break older consumers whose parsers tolerate new fields, yet obligates the new provider to **always** emit it and can break strict clients.

### 8.1. Tolerant Reader and Strong Contracts

Consumers should read exactly the fields they need and ignore unrelated new response fields, while never silently swallowing missing critical fields or type changes:

- **Tolerant:** ignore a newly added `discountDescription` when the UI does not use it.
- **Strict:** reject `amountMinor="12950"` because the type changed, unless explicitly allowed by contract.
- **Explicit fallback:** when `status` carries a new value, show “Unsupported status” and emit telemetry or update the client per policy; never assume it means `PAID`.
- **Conservative security:** never infer permissions/tenant from unverified fields.

Do not put `additionalProperties: false` on every response just to “be strict” if your goal is non-breaking response evolution. For request bodies, however, a strict policy can help reject unexpected inputs that distort business logic.

### 8.2. Safe Rollout Sequence

Typically follow **expand → migrate → contract**:

1. **Expand provider:** preserve old behavior while adding compatible new fields/endpoints; verify contracts of active consumers.
2. **Migrate consumers:** consumers adopt the new capabilities and publish updated contract versions; confirm compatibility in target environments.
3. **Contract/cleanup:** remove the legacy path only once no deployed consumer depends on it, the deprecation window has passed, and registry/telemetry data confirms it.

Do not delete a field simply because the consumer's main branch was updated. Older mobile apps, workers, or services may still be running in production.

## 9. Integrating Contract Tests into CI/CD

A good pipeline gives fast feedback on PRs, while deployment evidence matches **both provider and consumer versions**.

### 9.1. Consumer Pull Request

```text
Change client code
 -> Unit tests & consumer tests against contract mock
 -> Build contract artifact (Pact or equivalent)
 -> Publish with consumer + commit SHA + branch
 -> Verify against candidate/provider version (when available)
 -> Check deployment compatibility before release
```

If a consumer adds a new expectation—such as needing `settledAt` on `GET`—consumer mock tests can pass while provider verification fails until the provider implements that field. That is a collaborative design signal, not a reason to disable provider verification.

### 9.2. Provider Pull Request

```text
Change implementation and/or OpenAPI
 -> Lint/bundle OpenAPI and resolve $ref
 -> Breaking-change diff against released baseline
 -> Provider HTTP tests, schema validation, auth/security tests
 -> Fetch relevant consumer contracts
 -> Set provider states and verify interactions
 -> Publish verification with provider commit/version
 -> Deployment compatibility gate for target environment
```

Contract registries often provide checks like `can-i-deploy` or equivalents. A meaningful check evaluates the version pair in the **target environment**, including consumers deployed off branches other than main. Without a broker, artifacts can be stored under immutable versions with a compatibility matrix built in CI, provided versions and verification results are tracked carefully.

**Never** publish “provider verified” when the verifier only ran against stubs or merely linted the OpenAPI file. Verification must bind to the provider code/test deployment under evaluation.

### 9.3. Compatibility Matrix for Release Decisions

| Running Consumer Version | Candidate Provider Version | Verification Result | Deploy New Provider? |
|---|---|---|---|
| `storefront@a1` | `orders@p8` | Pass | Yes, subject to other gates. |
| `billing@b3` | `orders@p8` | Pass | Yes, subject to other gates. |
| `mobile@c2` | `orders@p8` | Fail (missing `amountMinor`) | Block or preserve old behavior. |
| `billing@b4` (undeployed) | `orders@p8` | Unknown, unverified | Insufficient evidence of compatibility. |

This matrix shows why you cannot just look at “provider CI green” and ignore an active consumer version. A safe rule is: **every active consumer version within the interaction scope must have verified compatibility with the candidate provider version**, or an explicitly managed risk decision.

### 9.4. Strategies to Reduce Flaky Tests

- Provider states use isolated data, fixed clocks, and cleanup; never depend on the current date.
- Consumer contracts avoid exact matching on timestamps or random IDs unless required.
- Stub downstreams **outside the contract under test**, avoiding flaky sandbox calls.
- Test at real application boundaries (controllers, filters, serializers) to catch status/headers/JSON, while avoiding uncontrolled production DBs.
- Run identical serializer/schema validator versions in CI and staging; watch for OpenAPI 3.0/3.1, JSON Schema `format`, and `nullable` differences.
- Make every contract artifact and verification result immutable and version-traceable, avoiding overwrites that turn tests green against mismatched artifacts.

## 10. Test Matrix From a Single Simple Interaction

A single `GET 200` test is not enough. This matrix separates “contracts” from deeper integration/security checks:

| Scenario | Priority Test Layer | Expectation |
|---|---|---|
| Authorized GET order | CDC + provider verification + OpenAPI | `200`, JSON with right fields/types, required headers. |
| GET nonexistent ID | CDC + provider verification | `404` with Problem Details. |
| Missing access token | Provider HTTP/security test | `401` + Bearer challenge. |
| Valid token lacking `orders.read` | Provider authz test | `403` and no order leaked. |
| Order belonging to another tenant | Provider business/security test | `403`/`404` per policy. |
| Bad JWT signature/issuer/audience, expired | Security integration test | `401` via real decoder. |
| Wrong `Content-Type` or missing `amountMinor` | OpenAPI response validation | Mismatch detected. |
| Provider adds optional field | Consumer parser test + CDC | Consumer keeps working if contract allows. |
| Provider adds response enum value | Consumer behavior test | Clear fallback or compatibility warning. |
| Valid `If-None-Match` | Provider cache/HTTP integration test | `304` with right ETag/policy. |
| Duplicate POST Idempotency-Key + same payload | Integration/concurrency test | No duplicate side effects, status per contract. |
| `429` with `Retry-After` | CDC + client retry test | Bounded backoff, no retry storm. |
| `202` creating async job | Contract + job lifecycle test | Valid status URL; proper state transitions. |
| Cross-origin browser call | Browser E2E | CORS/cookies/CSRF work; JS reads response. |
| Provider timeout/`503` | Consumer resilience test | Network errors not treated as empty orders; bounded retries. |

Many tests can be generated from OpenAPI or contract DSLs, yet **deliberate manual tests** remain essential for security, concurrency, object authorization, business logic, and infrastructure failures. Contracts only capture what tools can observe; confidence must never exceed the evidence.

### 10.1. Negative Cases Are Part of the Contract

Consumers often write only “order exists -> 200”, leaving providers free to change `404`/`409` handling undetected. For critical APIs, include interactions such as:

- `given("order does not exist")` -> `404 application/problem+json`.
- `given("order belongs to another tenant")` -> `404` or `403` per policy.
- `given("rate limit exceeded")` -> `429`, `Retry-After`.
- `given("order just updated")` -> `200` with new ETag.
- `given("idempotent POST already processed")` -> replayed response per contract.

Do not add every internal exception to consumer contracts; choose scenarios that clients **must distinguish to decide their next action**.

### 10.2. Spotting False-Green Tests

Common causes:

1. **Mock returns expected data written by the test, provider unverified:** add provider verification and deployment gates.
2. **Matching too loosely:** `.*` regex on whole bodies or checking only HTTP 200; add types, required fields, domain bounds, and statuses.
3. **Matching too strictly:** locking JSON field order, random timestamps, or irrelevant IDs; choose matchers deliberately.
4. **Provider tests only mock controllers/services:** skips serializers, error handlers, security filters, and headers; test at the real HTTP layer.
5. **Checking OpenAPI schema only:** refund logic, owner/tenant rules, and idempotency can still be broken; add domain/security/integration tests.
6. **Running against stale contracts:** publish/verify with immutable versions and read deployed consumer versions from target environments.
7. **Using global-admin provider states:** bypasses authorization checks for regular users; fixtures should represent real permissions.
8. **Generated SDK compiles while wire behavior shifts:** run consumer tests with contract-backed HTTP stubs and provider verification.
9. **HTTP status changes while body stays similar:** status is part of the contract; verify statuses and content types explicitly.
10. **Provider sends CORS headers only on 200:** browser cannot read errors; add browser tests and error-response CORS policies.

## 11. Hands-On Scenarios with Spring and OpenAPI

### Exercise 1 — Write the Contract Before Implementing

`storefront-web` needs to view orders with `id`, `status`, `amountMinor`, and `createdAt`. Write an OpenAPI specification for `GET /v1/orders/{id}` including security, `200`, `401`, `403`, `404`, Problem Details, and JSON examples. Next, write a consumer interaction describing the request with a Bearer token and 200 response. Decide which fields need **exact** matchers and which need **type/regex/format** matchers.

**Criteria:** Contract accurately expresses URL, method, auth scheme, required fields, money units, and error behavior; no real secrets appear in artifacts.

### Exercise 2 — Bring Both Sides into the Verification Loop

Implement `OrdersClient` using `RestClient` and `MockRestServiceServer` tests for 200/404/429. Create a provider state “ord-1001 belongs to user-42”; a provider MockMvc test returns 200 with matching JSON. Wire up consumer contracts (Pact or equivalent) so the provider verifies and publishes results by commit SHA.

**Criteria:** Changing `amountMinor` to `amount` or changing 404 to 200 on the provider breaks at least one contract verification/consumer test before deployment; results display exact version pairs.

### Exercise 3 — Evaluate Breaking Changes

The provider plans to:

- Add optional `discountLabel`.
- Add `REFUNDED` to `status`.
- Change `amountMinor` from integer to string.
- Add a required `locale` field to the create-order request.
- Rename `operationId` from `getOrder` to `fetchOrder`.

Assess each change for `storefront-web`, `billing-service`, and a generated SDK. Explain when each can be compatible, when expand/migrate/contract is required, and which tests catch regressions.

**Criteria:** Distinguishes request vs response direction, response enums, and generated-code impact; never decides solely from “optional/required” labels.

### Exercise 4 — Error Contracts and Authorization

Add provider verification for: missing token -> 401; valid token missing scope -> 403; token with scope targeting another tenant's order -> 404 per policy. Run one test passing a real JWT through the decoder to verify issuer/audience and another using `with(jwt())` focused purely on policy. Contrast the evidence provided by each test.

**Criteria:** No cross-tenant data returned, fixed fixtures used, and no admin privileges abused to force passes.

### Exercise 5 — Design Compatible CI/CD

Suppose production runs `storefront@a1`, `billing@b3`, and `orders@p7`. Provider branch `p8` removes `amountMinor`; consumer `billing@b3` still uses that field. Sketch the pipeline for contract publishing, provider verification, and deploy gates; highlight where it blocks. Propose a phased rollout plan and specify when the field may finally be deleted.

**Criteria:** Protects **deployed** consumers, not just main; contract artifacts, versions, and verification results are fully traceable.

### Self-Check Questions

1. Does passing OpenAPI linting prove the provider returns contracted bodies?
2. Why can consumer tests pass against a mock provider while the real provider is broken?
3. What do provider states do? Are they public endpoints for external clients?
4. Why does `with(jwt())` in MockMvc fail to prove JWT signature verification works?
5. Is adding an enum value to a response always backward-compatible?
6. What problem does adding a required request field cause for older clients?
7. Why should you avoid exact-matching every timestamp or ID in consumer contracts?
8. How does changing `404` to `200` with `{"error":"not_found"}` affect consumers?
9. Why must verification results be tied to specific consumer/provider versions?
10. Do contract tests replace security integration tests, DB transaction tests, and browser E2E tests?

## 12. Pre-Merge and Pre-Deploy Checklist

- [ ] OpenAPI spec is reviewed, linted, and diffed for breaking changes against the released baseline.
- [ ] Every interaction defines provider, consumer, method, path/query, headers, status, media type, and body expectations.
- [ ] Consumer tests prove **the client sends requests and handles responses**; contract artifacts are generated/published from tests.
- [ ] Provider verification runs against the **real implementation** with reproducible provider states, not stubs alone.
- [ ] All contracts and verification results carry explicit versions, commits, branches, and environments.
- [ ] Tests cover 200 responses and consumer-relevant errors, especially `401`/`403`/`404`/`409`/`429`.
- [ ] An OpenAPI validator matching the schema version validates headers, content types, and required fields.
- [ ] Money units, date-time formats, enum evolution, nullability, and actively used fields are verified.
- [ ] Security integration tests cover real tokens, scopes, and object-level authorization.
- [ ] Integration/concurrency tests cover pagination, ETag, idempotency, and job lifecycles when offered by the API.
- [ ] Generated clients and consumer parsers handle unknown response fields/enums per agreed strategy.
- [ ] Deploy gates evaluate **running consumer versions** against the candidate provider version, avoiding stale verification results.
- [ ] Test data, contracts, and logs contain no bearer tokens, refresh tokens, PII, or production secrets.
- [ ] An expand/migrate/contract plan exists for incompatible changes.

## 13. Key Takeaways and References

**Contract testing** protects agreements between independently deployed components. OpenAPI gives the API surface a structured description; consumer contracts capture real consumer expectations; provider verification bridges both sides using the implementation's HTTP behavior. Each tool guarantees only what it directly checks, so pair contract tests with security, domain, resilience, and end-to-end testing according to risk.

References for hands-on practice:

- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — operations, parameters, media types, security schemes, schemas, and versions.
- [JSON Schema](https://json-schema.org/specification) — types, required properties, constraints, and `format` behavior.
- [Pact Documentation](https://docs.pact.io/) — consumer-driven contracts, broker, provider verification, and deployment checks.
- [Spring Cloud Contract](https://docs.spring.io/spring-cloud-contract/reference/) — contract DSL, stubs, and verification for Java/Spring.
- [Spring Framework: MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html) — Spring MVC HTTP testing.
- [Spring Framework: REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestClient` and test clients.
- [Spring Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html) — filter-chain testing and mock authentication.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status codes, methods, conditional requests, and headers.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — standardized error format.
