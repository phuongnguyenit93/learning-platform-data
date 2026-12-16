# Testing How the Client Sends Request Body, Query, and Headers

A consumer contract test is only valuable when it protects **the HTTP requests that consumer code actually sends**. A test can define a spotless provider response and still let bugs slip through if the application client renames a JSON field, drops a query parameter, omits a tenant header, or accidentally double-encodes a URL. In Pact, the `request` section of an interaction does not merely describe an endpoint: it is the **expectation against which the Pact mock server matches requests emitted by the consumer**.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, this lesson belongs to the **Pact consumer** chapter. The focus is using Pact JVM/JUnit 5 with a Java/Spring client to verify all three request surfaces—**body, query, and headers**—before publishing the pact to Pact Broker and having the provider run verification. Examples illustrate how to avoid tests that merely repeat hand-written requests inside test code, how to pick appropriate matchers, and how to isolate endpoints while keeping the production adapter.

## 1. Which Questions Must a Consumer Test Answer?

Suppose `checkout-service` calls `pricing-service` to create a quotation. What matters is not just “whether the provider returns `201`”, but also:

- **Body:** did the consumer serialize the JSON properly with `customerId`, `sku`, and `quantity`?
- **Query:** did the consumer send `market=VN` and `validateOnly=true` as required by business logic?
- **Header:** did the consumer set `Content-Type: application/json`, `Accept: application/json`, and `X-Tenant-Id: tenant-a`?
- **Method/path:** was the request truly `POST /v1/quotes`?
- **Post-response behavior:** did the client read the response and map it into the domain object correctly?

One interaction can describe all of those elements. In a consumer test, the **Pact mock server** receives the request over HTTP, matches it against the interaction, returns the sample response, and fails the test when the request fails to satisfy what was declared.

Distinguishing three kinds of testing:

| Type | Primary check | What not to mistake it for |
|---|---|---|
| Serializer/URI builder unit test | Are functions constructing JSON, URIs, and headers correctly? | Does not prove the real HTTP adapter called the right endpoint |
| Pact consumer test | Production adapter sends contract-compliant requests and handles mock responses | Does not prove the real provider is currently compatible |
| Pact provider verification | Real provider returns matching responses upon receiving pact requests | Does not replace all business logic or E2E testing |

The goal is **one shared source of communication expectations**, generated from consumer tests and reused to verify the provider, instead of both sides writing unrelated mocks.

## 2. Defining the HTTP Boundary Before Writing the Pact

Tracing the real path:

```mermaid
flowchart LR
    A[Checkout business service] --> B[QuotesClient production adapter]
    B --> C[RestClient / serializer / interceptor]
    C -->|HTTP request| D[Pact mock server]
    D -->|Mock response| C
    C --> B
    B --> A
    D --> E[Pact interaction output]
```

Table recording an interaction before coding:

| Component | Expectation for quotation scenario | Reason |
|---|---|---|
| Consumer | `checkout-service` | Name of consumer publishing pact |
| Provider | `pricing-service` | Side that will verify the pact |
| Provider state | `SKU-42 is eligible for quotation` | Prepares business conditions on provider |
| Method/path | `POST /v1/quotes` | Functional endpoint |
| Query | `market=VN&validateOnly=true` | Market and verification mode |
| Header | `Content-Type`, `Accept`, `X-Tenant-Id` | Payload format and tenant scope |
| JSON request | `customerId`, `sku`, `quantity` | Fields provider needs to process |
| Response | `201`, quotation JSON | Allows consumer test to traverse success flow |

This table is not yet a pact; it is an **evidence-backed specification from consumer code**. The next section implements the adapter and test from this same scenario.

## 3. End-to-End Example: Real RestClient in Java/Spring

The consumer application uses `RestClient` (Spring Framework 6.1+/Spring Boot 3.2+). Two records describe the payloads:

```java
record QuoteRequest(
    String customerId,
    String sku,
    int quantity
) {}

record QuoteResponse(
    String quoteId,
    BigDecimal total,
    String currency
) {}
```

Production adapter:

```java
final class QuotesClient {
    private final RestClient http;

    QuotesClient(RestClient http) {
        this.http = http;
    }

    QuoteResponse createQuote(
            QuoteRequest request,
            String market,
            boolean validateOnly,
            String tenantId) {

        return http.post()
            .uri(builder -> builder
                .path("/v1/quotes")
                .queryParam("market", market)
                .queryParam("validateOnly", validateOnly)
                .build())
            .header("X-Tenant-Id", tenantId)
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

Key observations:

1. HTTP method and path originate from the adapter, never manually repeated inside the test body to “pretend to be the client”.
2. `queryParam` takes dynamic `market` and `validateOnly` data; consumer tests must check the **actual passed values**.
3. The tenant header is part of the request; omitting it can cause the provider to return pricing for the wrong tenant or reject the request.
4. `contentType` describes the **outgoing body**; `accept` describes the **desired response media type**.
5. `body(request)` uses the converter/serializer configured for `RestClient`.
6. Tests must wire this exact adapter to the mock server; only the **base URL** changes between production and test environments.

Suppose we call:

```java
QuoteResponse quote = client.createQuote(
    new QuoteRequest("CUS-42", "SKU-42", 2),
    "VN",
    true,
    "tenant-a"
);
```

The expected HTTP request at the communication boundary is:

```http
POST /v1/quotes?market=VN&validateOnly=true HTTP/1.1
Content-Type: application/json
Accept: application/json
X-Tenant-Id: tenant-a

{"customerId":"CUS-42","sku":"SKU-42","quantity":2}
```

JSON property ordering, whitespace, and certain header details added by the networking library are not necessarily business dependencies. Pact request matching should protect the meaningful parts without accidentally locking every byte of the request.

## 4. Defining a Pact Interaction to Protect the Request

Pact JVM example using JUnit 5. Imports, test dependencies, and build configuration are omitted; exact matcher or query DSL syntax must be checked against your **pinned Pact JVM version**.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class QuotesClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact quoteRequest(PactDslWithProvider pact) {
        return pact
            .given("SKU-42 is eligible for quotation")
            .uponReceiving("checkout creates a VN quotation")
            .path("/v1/quotes")
            .method("POST")
            .query("market=VN&validateOnly=true")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json",
                "X-Tenant-Id", "tenant-a"
            ))
            .body("""
                {
                  "customerId": "CUS-42",
                  "sku": "SKU-42",
                  "quantity": 2
                }
                """)
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body("""
                {
                  "quoteId": "Q-1001",
                  "total": 250000,
                  "currency": "VND"
                }
                """)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "quoteRequest")
    void sendsProductionRequest(MockServer server) {
        RestClient http = RestClient.builder()
            .baseUrl(server.getUrl())
            .build();

        QuotesClient client = new QuotesClient(http);
        QuoteResponse response = client.createQuote(
            new QuoteRequest("CUS-42", "SKU-42", 2),
            "VN",
            true,
            "tenant-a"
        );

        assertEquals("Q-1001", response.quoteId());
        assertEquals("VND", response.currency());
        assertEquals(
            0,
            new BigDecimal("250000")
                .compareTo(response.total())
        );
    }
}
```

**What is checked?** When `client.createQuote(...)` runs, the mock server receives the request and matches it against the interaction: method, path, query, headers, and body. If the client accidentally changes `quantity` from `2` to `1`, omits `X-Tenant-Id`, or switches `market` to `US`, the interaction will not be marked satisfied and the test will fail.

**What is not checked?** This test sends no request to the real `pricing-service`. Provider verification must run later using the generated pact. Nor does it cover every error state the API may return.

### 4.1. Why does the request body use exact examples?

The quotation scenario aims to verify **customer CUS-42 purchasing two units of SKU-42**. Sending `quantity=1` instead of `2` is not merely a type difference; it is a logic error. Hence the example body intentionally matches the required values.

If replaced with a type matcher like `integerType("quantity", 2)`, some DSL/matching rules might allow any integer in that position, loosening the requirement. Only use type matchers when the consumer does not depend on a specific value for that field in the described interaction.

### 4.2. Why must we call the production adapter?

A test building a request directly with `HttpClient` inside the test method:

```java
// Should not be treated as proof that QuotesClient sends the right request.
httpClient.post(
    server.getUrl() + "/v1/quotes?market=VN&validateOnly=true",
    "{\"customerId\":\"CUS-42\",\"sku\":\"SKU-42\",\"quantity\":2}"
);
```

can produce a valid pact even when the real `QuotesClient` calls `/v2/quotes` or serializes to `qty`. That test protects only the request **hand-written by the test itself**, not the application's HTTP boundary.

Instead, replace only the base URL with `server.getUrl()` and let the production client assemble the URI, headers, and body.

## 5. Checking the Request Body: Structure, Types, Presence, and Values

### 5.1. Which JSON differences are worth protecting?

| Two payloads | Contractually different? | Why |
|---|---|---|
| `{"quantity":2}` and `{"quantity":"2"}` | Yes | Number differs from string; conversion can change |
| `{"couponCode":null}` and `{}` | Yes | Explicit null differs from missing |
| `{"couponCode":""}` and `{"couponCode":null}` | Yes | Empty string differs from explicit null |
| `{"enabled":false}` and `{"enabled":0}` | Yes | Boolean differs from number |
| `{"tags":[]}` and `{"tags":null}` | Yes | Empty array differs from null |
| `{"sku":"SKU-42","quantity":2}` and swapped key order | Usually no | JSON objects have no key-order semantics |
| Body with extra undescribed fields | Depends on matching rules and request/response side | Do not assume all additions are automatically accepted |

In Pact, **the request side is usually checked more strictly than the response side**, because the provider needs to receive everything the consumer sends; whereas responses can add fields without breaking the consumer. Still, exact matching rules depend on the pact specification and declared matchers. Do not assume “strictness” just because an example body has only a few fields.

### 5.2. Serializers can introduce bugs that DTOs do not reveal

Consider:

```java
record QuoteRequest(String customerId, String sku, int quantity) {}
```

If Jackson is configured with a `SNAKE_CASE` strategy, the request may become:

```json
{
  "customer_id": "CUS-42",
  "sku": "SKU-42",
  "quantity": 2
}
```

While the provider still expects `customerId`. A simple unit test asserting DTO getter values will not catch the wrong field name during serialization. A Pact consumer test running through the real converter can catch the bug.

Similarly:

- `@JsonInclude(Include.NON_NULL)` can drop null fields that the provider requires to be present.
- `@JsonInclude(Include.NON_EMPTY)` can drop empty strings or empty collections.
- `@JsonProperty` can rename fields on the wire.
- Custom serializers can convert dates/times, enums, or numbers into strings.
- `BigDecimal` can be serialized in different formats depending on rules; if the API constrains monetary amounts, agree on type and units.
- `@JsonIgnore` can cause a field to be omitted even when code sets a value.

When a Pact body fails, inspect the **actual JSON sent**, not just the Java object before passing it to the client.

### 5.3. Bodies with lists, nested objects, and optional fields

An order request may use:

```json
{
  "orderRef": "ORD-42",
  "lines": [
    {"sku": "SKU-42", "quantity": 2},
    {"sku": "SKU-77", "quantity": 1}
  ],
  "couponCode": null
}
```

To design the right matchers, answer:

1. Does `orderRef` need an exact value or just a format?
2. Can `lines` be empty or must it contain at least one line?
3. Is element ordering in `lines` significant or just a set?
4. Is `couponCode` allowed to be absent, allowed to be null, or must it be a string?
5. Does `quantity` have a `> 0` invariant or just need to be an integer?

Pact DSL supports type, regex, array, and JSON structure matchers. Do not copy the entire provider schema into the request: only declare the fields the consumer actually sends and the provider needs to fulfill the interaction. Yet **do not loosen matchers** to the point that sending wrong business values still passes.

### 5.4. JSON matchers do not replace raw body signature checks

If an API uses HMAC signing over **raw request bytes**, field ordering, whitespace, charset, or canonical JSON can affect the signature. In that case, structural JSON checks alone are not enough.

Separate them cleanly:

- Contract tests verify **HTTP and JSON semantics**.
- Dedicated unit/integration tests verify **canonical serialization and signatures**.
- Provider verification checks acceptance of signed requests in the test environment.

Never put real signing tokens or production secrets into pacts.

## 6. Checking Query Parameters: Absence, Values, and Repeated Parameters

Query strings are a frequent source of bugs because frameworks handle seemingly similar URLs differently.

| Requirement | Query on the wire | Risk |
|---|---|---|
| Vietnam market | `market=VN` | Sending wrong market alters results |
| Verification-only mode | `validateOnly=true` | Dropping the field can create a real transaction |
| No filter sent | No `tag` | Differs from `tag=` |
| Two tags | `tag=java&tag=spring` | Client accidentally merges into CSV |
| Keyword C++ | `q=C%2B%2B` | `+` gets treated as a space by form parsers |
| Query containing `&` | `q=a%26b` | Unencoded value splits the query |
| First page | `page=0` | Dropping 0 due to “falsy” handling |

### 6.1. Do not concatenate URLs as strings

Error-prone approach:

```java
String uri = "/search?q=" + keyword + "&market=" + market;
```

If `keyword` contains `&`, `+`, `#`, or Unicode characters, the structure/values on the wire can change.

Prefer a URI builder with **un-percent-encoded business values**. When needing to protect literal `+`, use a URI template variable and configure the appropriate encoding mode.

Illustrative example using Spring `DefaultUriBuilderFactory`:

```java
DefaultUriBuilderFactory factory =
    new DefaultUriBuilderFactory(baseUrl);

factory.setEncodingMode(
    DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES
);

RestClient client = RestClient.builder()
    .uriBuilderFactory(factory)
    .build();

String query = "C++";

String url = factory.builder()
    .path("/search")
    .queryParam("q", "{query}")
    .build(Map.of("query", query))
    .toString();
```

The expected output represents `q=C%2B%2B`. Encoding modes, URI variables, and URI creation should be aligned with your project's Spring Framework version. **Do not percent-encode beforehand and then let the builder encode a second time**, avoiding turning `%2B` into `%252B`.

### 6.2. Repeated query parameters

A consumer needs to send multiple tags:

```http
GET /search?tag=java&tag=spring
```

These are **two values for the same name** `tag`, distinct from:

```http
GET /search?tag=java,spring
GET /search?tag[]=java&tag[]=spring
```

Spring URI builders typically allow:

```java
List<String> tags = List.of("java", "spring");

URI uri = UriComponentsBuilder
    .fromPath("/search")
    .queryParam("tag", tags.toArray())
    .build()
    .toUri();
```

The output produces repeated query parameters matching the example above. With Pact JVM, a query interaction can be declared as a string:

```java
.query("tag=java&tag=spring")
```

Query storage formats and multi-value matching rules can vary by Pact specification/Pact JVM version. **Do not assume** two values automatically become CSV, or that order is always ignored. If ordering matters, protect it with appropriate matchers and dedicated tests.

### 6.3. Absent, empty, and defaults

These requests:

```http
GET /search
GET /search?q
GET /search?q=
GET /search?q=null
```

do not mean the same thing across all APIs. The query `q=null` contains the **string `"null"`**, not JSON null. Frameworks may coalesce `?q` and `?q=`, so if the consumer depends on that distinction, determine the exact server parsing behavior.

In the quotation example, `validateOnly=true` is a critical value. If a missing query causes the provider to default to `false`, the request could alter transaction behavior. Therefore, the interaction must check **both presence and value**, not just that the URL has path `/v1/quotes`.

### 6.4. Query key ordering and element ordering

Many servers treat `a=1&b=2` as equivalent to `b=2&a=1`. However, if there are repeated values and the system assigns meaning to order, `tag=java&tag=spring` may differ from `tag=spring&tag=java`. Furthermore, a request-signing scheme based on canonical queries can be highly sensitive to order and encoding.

Choose matchers according to **agreed communication semantics**; do not lock order just because a URI builder happened to emit it one way, and do not ignore order when business logic relies on it.

## 7. Checking Headers: Names, Values, and Protocol Semantics

Headers are not merely arbitrary strings; they govern format, authentication, tenancy, API versioning, and more.

### 7.1. Common headers to consider

| Header | Role | What should the contract protect? |
|---|---|---|
| `Content-Type` | Describes **request body** format | `application/json` when provider requires JSON |
| `Accept` | Indicates accepted response media types | Value per API convention |
| `Authorization` | Authentication credentials | Valid mechanism; never lock real tokens |
| `X-Tenant-Id` | Business tenant selection | Presence and right tenant for scenario |
| `Idempotency-Key` | Deduplicates requests with side effects | Present and conforming to lifecycle/retry rules |
| `Accept-Language` | Language/locale | Protect only if it affects data consumer reads |
| `X-Correlation-Id` | Request tracing | Dynamic value/format if part of communication |
| `If-Match` | HTTP conditional request with ETag | Valid validator, never guess tokens |
| `User-Agent` | Client identification | Usually not locked if provider does not rely on it |

**HTTP header names are case-insensitive** per protocol: `X-Tenant-Id` and `x-tenant-id` represent the same name. Do not create unnecessary case-sensitive constraints. Header values can have their own rules; for instance, `Content-Type` may include a `charset` parameter and may need a media-type parser rather than verbatim string comparison.

### 7.2. Distinguishing Content-Type from Accept

`Content-Type: application/json` means the **outgoing request body** is JSON. `Accept: application/json` means the consumer **wants to receive JSON**. A client might send `Accept` while omitting `Content-Type`, leaving the provider unable to deserialize the request or causing it to return `415 Unsupported Media Type`.

In Spring code, they are two distinct calls:

```java
.contentType(MediaType.APPLICATION_JSON)
.accept(MediaType.APPLICATION_JSON)
```

A Pact interaction can check both if they are conditions for the provider to accept the request. Do not confuse `Accept` with `Content-Type` on a request body.

### 7.3. Dynamic Authorization and idempotency headers

Avoid writing credentials into pact files:

```java
// Security flaw and hard to maintain if using a production token.
.header("Authorization", "Bearer eyJ...real-production-token...")
```

In consumer tests, you can use **non-sensitive test tokens**, configure test interceptors, or use matchers that check only the format within the needed scope. Provider verification must have an authentication strategy in the test environment, such as dedicated test accounts/tenants or an agreed test auth configuration. Do not silently “skip auth” if auth is part of the contract the consumer actually must obey.

`Idempotency-Key` is also dynamic; it may need verification that:

- A new request carries a valid key.
- When retrying the same operation, the client **keeps the same key** if that is an API commitment.
- When creating a new operation, the client generates a new key per appropriate rules.

A single format matcher alone does not prove **two requests share the same key on retry**. Relational and retry rules may require consumer-side unit/integration tests.

### 7.4. Interceptors and automatically added headers

Headers may not appear directly inside the `createQuote` method. They may be added by:

- `RestClient` request interceptors;
- Feign `RequestInterceptor`;
- `WebClient` filters;
- default HTTP client configuration;
- trace context or tenant propagation libraries.

If a Pact test creates a brand-new `RestClient.builder()` that drops all production interceptors, the test may fail to reflect the real request. For critical headers, construct the client from **production bean configuration** and swap only the base URL or exchange connector to point to the mock server. Do not build a completely different HTTP path just for testing.

## 8. Matchers: When to Match Exact Values vs. Types?

Pact allows matching rules to handle dynamic values. The decision must be based on **what the consumer actually depends on**.

| Element | Appropriate match | When chosen poorly |
|---|---|---|
| `market=VN` | Exact value | “Any string” matcher lets `market=US` slip through |
| `quantity=2` in specific scenario | Exact value | Numeric type-only lets a different quantity pass |
| Correlation ID | Regex/format if needed | Locking a fixed ID makes tests brittle |
| `Content-Type` | Right media type/format | Overly strict raw string breaks on valid parameters |
| `X-Tenant-Id` | Tenant value or format per design | Omitting header causes data routing bugs |
| UUID generated on send | UUID matcher/regex | Demanding one example UUID on every send |
| List of tags | Right structure and required count/values | Collapses values or drops ordering |
| Optional JSON field | Agreed presence/null/empty rules | Confusing missing field with `null` |

### 8.1. On requests, overly broad matchers are more dangerous than you think

Suppose a test defines:

```java
// Illustrates an overly loose rule for a fixed-value use case.
new PactDslJsonBody()
    .stringType("customerId", "CUS-42")
    .integerType("quantity", 2);
```

This rule can allow `customerId` to be any string and `quantity` to be any integer, even though the interaction intends to prove the request is for customer `CUS-42` with quantity `2`. When a test targets specific business values, choose exact values instead of type-only matchers.

Conversely, if `customerId` is generated differently each time and the consumer only depends on format, a matcher permitting variation is reasonable. **Test stability must not be bought by dropping critical constraints.**

### 8.2. Request and response matchers serve two different purposes

For requests, the producer of the message is actually the consumer, and the provider is the party that must understand that request. For responses, the producer is the provider, and the consumer only needs the fields it reads. Therefore:

- Requests should describe what the client actually emits so the provider verifies requests it must support.
- Responses should describe what the client actually needs, avoiding locking unrelated fields added by the provider.
- Matching rules do not implicitly verify relationships between two values, such as header `Idempotency-Key` matching JSON field `requestId`.

To check complex cross-field relationships, add appropriate application tests or provider integration tests. Do not conclude Pact JSON matchers prove every business invariant.

## 9. One Interaction Is Not Enough for Every Request Variant

One endpoint may need multiple interactions because the client sends meaningful variations:

| ID | Scenario | Request difference | Expectation |
|---|---|---|---|
| R1 | VN market quote | `market=VN`, tenant-a, valid body | `201` |
| R2 | Invalid quantity | `quantity=0` | `400` or API error code |
| R3 | Unauthorized customer | Invalid Authorization/tenant | `401` or `403` per contract |
| R4 | Rejected coupon | Body has invalid `couponCode` | `422` or agreed business error |
| R5 | Verification mode | `validateOnly=true` | No real transaction created |
| R6 | Real creation | `validateOnly=false` | Defined behavior and response |

Only add interactions for paths the client actually exercises or needs protected. Pact is not a fuzzer for every HTTP request permutation; malformed JSON, oversized bodies, or missing headers that the consumer application never emits belong in security tests or provider validation tests.

**Note on error-code tests:** if `RestClient.retrieve()` receives a 4xx/5xx response, default behavior usually throws an exception. Consumer tests must check the exception or error mapping performed by the production adapter. Do not assert a success DTO on an error request.

## 10. Testing Requests with Non-JSON Bodies

Not all APIs use JSON. Match the testing approach to the media type.

### 10.1. Form URL-encoded

```http
POST /oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
```

Here the body is form-encoded key/value pairs; do not compare it as JSON. Notably, `+` and spaces follow form encoding rules. The client must construct the body in the agreed format.

### 10.2. Multipart file upload

```http
POST /files
Content-Type: multipart/form-data; boundary=----dynamic-boundary
```

`boundary` typically changes between requests. Locking the entire raw `Content-Type` header to an example boundary makes tests brittle. Contracts should protect parts, field names, data types, filenames, and truly needed content/metadata using appropriate matchers or tests. Multipart matchers and plugin capabilities vary by Pact JVM version; verify against your pinned API.

### 10.3. Binary, XML, and text

For XML, namespaces, encoding, and element ordering may matter; for binary, content type and checksum/length if business logic requires them. Do not apply JSON body matchers to non-JSON data. When contract tools cannot express a protocol detail, add supplementary integration tests instead of “faking JSON” for real requests.

## 11. Detecting Client Request Bugs via Intentional Changes

One way to gauge test strength is to imagine common mistakes in client code:

1. Change `.queryParam("market", market)` to `.queryParam("country", market)`.
2. Remove `.contentType(MediaType.APPLICATION_JSON)`.
3. Change `.header("X-Tenant-Id", tenantId)` to the wrong header name.
4. Change Jackson naming strategy so `customerId` becomes `customer_id`.
5. Accidentally drop `validateOnly=true`.
6. Change `quantity=2` to `quantity=1`.
7. Add an extra request to another endpoint when the adapter is called.
8. Pass the JSON body as an improperly escaped string, preventing the provider from parsing it.

With appropriate Pact expectations, deviations **within the interaction's scope** should cause the consumer test to fail. Still, some deviations might escape if matchers are too loose, an unintended request goes unobserved within test scope, or the test client takes a different configuration path than production.

Automated mutation testing is not required while reading this lesson. The list's purpose is to help learners **self-audit test design quality**: “If the client breaks here, would my test catch it?”

## 12. Observing Mismatches and Debugging Failing Pact Consumer Tests

Pact may report an unexercised interaction, a mismatched request, or an unexpected request. When investigating, compare in order:

| Symptom | Check first | Common cause |
|---|---|---|
| Path mismatch | Actual method/path | Base URL prefix, wrong route/version |
| Wrong body field | Actual JSON sent by serializer | `@JsonProperty`, naming strategy, null inclusion |
| Wrong query | Encoded and parsed query | Dropped param, CSV vs repeated, double-encoding |
| Missing header | Bean/interceptor config | Test omits production interceptors |
| Different `Content-Type` | Converter and body type | Passing JSON string instead of object, charset/media type |
| Dynamic value match fails | Selected matching rule | Locked fixed UUID/timestamp |
| Response parse fails | DTO and ObjectMapper | Wrong type, null, enum, date/time |
| Test runs but no pact generated | Plugin/extension config | Wrong test name, `pactMethod`, or output directory |
| Local vs. CI mismatch | Toolchain and profiles | Different Pact JVM version, timezone, serializer config |

### 12.1. Do not alter the Pact to match a wrong request just to pass

If `market=VN` was expected but the client sends `market=US`, there are two possibilities:

- **Client bug:** fix the client and keep the contract.
- **Business change:** discuss with the provider, update the contract alongside application code, and verify compatibility with still-running versions.

Changing the interaction to `market=US` merely to make the test green can legitimize a bug.

### 12.2. Safe logging

When needing to inspect raw requests, log only in test environments, masking tokens and sensitive data. Pact files and CI logs can be retained long-term; never commit Authorization tokens, personally identifiable information, or real payment data.

Create non-sensitive test fixtures such as `CUS-42`, `SKU-42`, `tenant-a`. Even when using matchers for dynamic auth/headers, ensure tests never expose secrets.

## 13. From Consumer Test to Provider Verification

The consumer test generates a pact, but **has not yet confirmed the provider fulfills the promise**. The workflow requires a verification step:

```mermaid
flowchart TD
    A[Consumer code + Pact test] --> B[Pact mock server matches outgoing request]
    B --> C[Pact file]
    C --> D[Publish pact with consumer version]
    D --> E[Pact Broker]
    E --> F[Provider verification against running service]
    F --> G[Publish verification result with provider version]
    G --> H[Deployment compatibility check]
```

On the `pricing-service` provider, verification must:

1. Prepare the state `SKU-42 is eligible for quotation` in an isolated test database/dependency.
2. Run the provider HTTP API using appropriate verification configuration.
3. Send the request corresponding to the pact: method/path/query/header/body.
4. Compare the real response against expectations.
5. Publish results tagged with the exact provider version.

Pact Broker can use results and environment info to support `can-i-deploy` before deployment. However, the Broker **cannot infer critical request bodies/queries/headers that the consumer test failed to describe**. Request protection begins with production client code and sufficiently constrained Pact interactions.

### 13.1. Provider state is not a consumer-side mock

`given("SKU-42 is eligible for quotation")` describes the precondition for the provider to return the response; it does not populate data inside the provider by itself. The provider side must implement state setup to create the data. Consumers should not call the provider's internal database directly or depend on production data.

### 13.2. Versioning and breaking changes

For example, the provider decides to accept only an `X-Market` header instead of the `market=VN` query parameter. This can be a breaking change for consumers still using the old query. If the old pact is still supported and verified by the provider, the provider will see the old request and must continue handling it or coordinate a transition.

When the consumer changes the body schema from `quantity` to `qty`, it must likewise generate a new pact and verify the provider before deploying. Do not simply update serializer unit tests and assume both systems are compatible.

## 14. Quick Comparison with Spring Cloud Contract

Pact typically lets **consumer tests generate pacts** from interactions. Spring Cloud Contract can keep Groovy/YAML contract definitions as the source generating **provider tests and WireMock stubs**. Though implementations differ, the goal of checking requests remains the same.

| Aspect | Pact consumer | Spring Cloud Contract |
|---|---|---|
| Common expectation source | Interactions in consumer tests | Groovy/YAML contracts |
| Checking client requests | Pact mock server | Stub Runner/WireMock stubs |
| Provider verification | Pact provider verification | Generated provider tests from Contract Verifier |
| Body/query/headers | Request DSL and matchers | Request DSL and matchers |
| Artifact management | Pact file, commonly via Pact Broker | Stub JAR, commonly via Maven repository |
| Common pitfall | Tests bypassing production client | Consumer tests calling stubs with hand-written HTTP |

If switching tools, do not copy response tests while ignoring requests. Constraints on `Content-Type`, tenant headers, queries, and JSON bodies still need preserving even though the DSLs differ.

## 15. Practice Exercise: Testing a Scheduling API

The consumer calls the provider to schedule a delivery:

```http
POST /v1/deliveries?notify=true&tag=fragile&tag=priority
Content-Type: application/json
Accept: application/json
X-Tenant-Id: shop-42
Idempotency-Key: request-7

{
  "orderId": "ORD-42",
  "deliverAt": "2026-12-12T09:00:00+07:00",
  "address": {
    "city": "Hà Nội",
    "postalCode": "100000"
  }
}
```

Business requirements: the provider needs both tags preserved, a datetime with UTC offset, the right tenant, and an idempotency key to prevent duplicates on retry. The consumer uses Jackson to serialize DTOs and an HTTP client from a Spring bean.

Answer for yourself:

1. If only asserting a `201` response, which request bugs would slip through?
2. Should body `deliverAt` match an exact value or an offset format? What type of scenario does this depend on?
3. Why is `tag=fragile,priority` not equivalent by default to two `tag` parameters?
4. If the client sends `Content-Type: text/plain` while the body looks like JSON, how might the provider react?
5. How can you verify the `Idempotency-Key` header without locking a real token or leaking credentials?
6. Why must you use the production HTTP client bean instead of instantiating a test client without interceptors?
7. Which test proves two retries use the same idempotency key? Is a single Pact interaction sufficient?
8. Which state does provider verification need, and how can data be isolated?

**Hint:** The Pact interaction must protect method/path, both tags as a multi-value structure, tenant header, media types, and necessary JSON. A timestamp matcher can be used if the time is dynamic; if the scenario requires a specific appointment time, check the appropriate value. A single Pact interaction does not prove the same idempotency key across two requests; add consumer-side retry tests. The provider state creates the original order and processing conditions in an isolated test database.

## 16. Checklist Before Publishing a Pact Consumer Interaction

- [ ] Consumer, provider, interaction, and provider state are accurately identified.
- [ ] Consumer tests call the production adapter rather than hand-crafting requests on behalf of the app.
- [ ] The mock server replaces only the endpoint; critical serializer/interceptor configuration remains intact.
- [ ] Method and path match the real HTTP route.
- [ ] Queries verify presence, values, and multi-value semantics per business needs.
- [ ] Query data containing special characters is encoded exactly once.
- [ ] `Content-Type` and `Accept` headers are not confused.
- [ ] Tenant, version, or auth headers are checked when they affect integration.
- [ ] No real tokens or sensitive data are written into pacts/logs.
- [ ] Bodies use the right JSON types, field names, null/empty/presence rules, and array structures.
- [ ] Exact values are chosen for meaningful fields; dynamic matchers are used only where appropriate.
- [ ] Error branches handled specifically by the consumer have corresponding interactions/tests.
- [ ] Verified that tests fail when the request is broken in critical parts.
- [ ] Pacts are published with consumer versions; provider verification uses isolated provider states.
- [ ] CI/CD checks compatibility against provider versions before deployment when using Pact Broker.

**A reliable Pact consumer test does more than prove the consumer reads sample responses. It proves the consumer's running HTTP client code produces request bodies, queries, and headers conforming to the contract.** When pacts are verified on the provider and tied to application versions in CI/CD, communication discrepancies are caught before they become integration failures in deployed environments.