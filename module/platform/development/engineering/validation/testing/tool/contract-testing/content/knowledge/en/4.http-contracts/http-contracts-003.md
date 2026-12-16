# Headers, Content-Type, and Content Negotiation

An API can return the right status code and JSON body, yet the consumer still fails to read the result if a header is missing or wrong. For example, Order Service sends JSON to Inventory Service while the provider accepts only `text/plain`; or the client requests `application/json` while the provider returns XML. Those are **HTTP contract** bugs in the message metadata layer.

In contract testing with Java/Spring, you must check both how the consumer constructs requests and how the provider selects representations and returns responses. Pact lets you specify header expectations per interaction and verify them against the provider; Pact Broker stores contracts and results by version; Spring Cloud Contract can generate provider tests and stubs from contracts containing headers. This lesson focuses on the meaning of `Content-Type`, `Accept`, content negotiation, and how to test related behaviors without coupling to unnecessary transport details.

## 1. Headers Are Part of the HTTP Contract

HTTP headers are metadata fields accompanying a request or response. A header can determine **how the provider interprets the body**, **which format the consumer receives**, or **communication behavior** such as authentication, idempotency, caching, and correlation.

Example of a reservation request:

```http
POST /api/reservations HTTP/1.1
Host: inventory.internal
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-451-reserve
Authorization: Bearer <test-token>

{
  "sku": "SKU-451",
  "quantity": 2
}
```

A successful response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-451
Vary: Accept

{
  "reservationId": "res-451",
  "status": "RESERVED"
}
```

In this example:

- `Content-Type` in the **request** informs that the body is sent with media type `application/json`.
- `Accept` in the **request** indicates the representation the consumer accepts in the **response**.
- `Idempotency-Key` helps the provider identify retried requests per the API convention.
- `Authorization` carries credentials; its usage policy must be checked without storing real tokens in contracts.
- `Content-Type` in the **response** describes the representation of the returned body.
- `Location` points to the newly created resource if the API commits to providing this path.
- `Vary: Accept` indicates that responses sharing a URL may differ based on the `Accept` header, which matters for intermediate caches.

Not every header appearing on the wire needs exact verification. `Date`, `Server`, `Content-Length`, or infrastructure-generated trace IDs often vary at runtime. Contracts should keep the headers the consumer actually depends on and those that determine whether communication succeeds properly.

### Key syntax rules to remember

HTTP field names are **case-insensitive**: `Content-Type`, `content-type`, and `CONTENT-TYPE` represent the same field. However, **header values do not share one universal comparison rule**; each field has its own syntax and semantics. For example, media types follow specific syntax rules, whereas auth tokens or idempotency keys may be case-sensitive.

Some fields can represent multiple values as a list, but different headers must not be arbitrarily combined or split. In particular, `Set-Cookie` has special rules. In tests, use the HTTP client or framework header parser rather than splitting strings on commas manually if you do not know the field's grammar.

## 2. Distinguishing Content-Type and Accept

This is the most important distinction when testing HTTP content.

| Header | Typical sender | Question answered | Example |
|---|---|---|---|
| Request `Content-Type` | Consumer | **What format is the body I am sending?** | `application/json` |
| Request `Accept` | Consumer | **Which response formats can I accept?** | `application/json, application/xml;q=0.5` |
| Response `Content-Type` | Provider | **What format is the body I am actually returning?** | `application/json` |
| Response `Content-Language` | Provider | **Which language is the content intended for?** | `vi` |
| Response `Content-Encoding` | Provider | **How is the body encoded/compressed?** | `gzip` |

`Content-Type` describes the **representation currently present**; `Accept` expresses the **preference and constraints for the desired representation**. These two headers are not interchangeable. A consumer sending `Content-Type: application/json` does not guarantee the provider must return JSON if the consumer did not request it or the API did not commit to it.

For requests with a JSON body, the practical convention is to send `Content-Type: application/json`. For JSON responses with a body, the provider must advertise the corresponding media type. Bodyless GET requests generally do not need `Content-Type`; putting this header on every request adds no value and can unnecessarily over-constrain tests.

### Media types and parameters

A media type has the form:

```text
type/subtype[; parameter=value]

application/json
application/json; charset=UTF-8
application/problem+json
application/vnd.example.reservation.v2+json
multipart/form-data; boundary=abc123
```

`application/json` is standard JSON. `application/problem+json` is for Problem Details representations. `application/vnd.example.reservation.v2+json` is an example of a vendor-specific media type that can be used to advertise a versioned representation.

For JSON, `charset` should not be used to implicitly switch character encodings: JSON exchanged over the network is UTF-8 encoded per current specifications. Some systems still attach `charset=UTF-8` to `Content-Type`; when testing, decide whether you truly depend on that exact header phrasing or simply need a compatible JSON media type.

`boundary` in `multipart/form-data` serves a different purpose: it defines how body parts are separated. Do not hard-code a random boundary in a contract when the value can vary per HTTP client. Tests should verify the multipart media type and part contents in a way compatible with the actual encoding mechanism.

## 3. Content Negotiation

Content negotiation is the process of selecting a representation matching the provider's capabilities and the consumer's request. In HTTP, `Accept` is the primary signal clients use to declare acceptable response media types.

Example:

```http
GET /api/products/SKU-451 HTTP/1.1
Accept: application/json, application/xml;q=0.4
```

The consumer prefers JSON with default quality `q=1`, and accepts XML with `q=0.4` if the provider supports it. The `q` parameter is a relative preference weight between `0` and `1`; `q=0` means that representation is not acceptable, subject to specificity and precedence rules.

Examples:

| `Accept` value | Meaning for the consumer |
|---|---|
| `application/json` | Accepts JSON |
| `application/json, application/xml;q=0.5` | Prefers JSON; also accepts XML at lower priority |
| `application/*` | Accepts subtypes in the `application` group per wildcard rules |
| `*/*` | Accepts any media type |
| `application/json;q=0` | Does not accept JSON under that explicit choice |
| `Accept` omitted | Does not restrict acceptable response media types via this header; provider applies default policy |

Do not write a custom selection algorithm that simply picks the first entry in the `Accept` string. Selection also depends on `q` weights, wildcards, specificity, and the set of formats the provider actually supports.

### Negotiation flow

```mermaid
sequenceDiagram
    participant C as Consumer / HTTP client
    participant P as Provider / Spring MVC
    C->>P: POST /api/reservations
    Note over C,P: Content-Type: application/json
    Note over C,P: Accept: application/json
    P->>P: Check request Content-Type
    P->>P: Select response representation from Accept
    alt Both supported
        P-->>C: 201 + Content-Type: application/json
    else Unsupported request media type
        P-->>C: 415 Unsupported Media Type
    else No matching response representation
        P-->>C: 406 Not Acceptable per API policy
    end
```

Each branch represents a separate test scenario. Error-checking order and error codes can depend on routing/framework behavior; do not assume a request with multiple simultaneous errors must always return one single code unless the contract specifies it.

## 4. 415, 406, and Commonly Confused Errors

For an API that only accepts JSON requests and only returns JSON responses, typical scenarios are:

| Request `Content-Type` | Request `Accept` | Scenario | Expected outcome per example contract |
|---|---|---|---|
| `application/json` | `application/json` | Valid media types | Proceed with business processing; may return `201` |
| `text/plain` | `application/json` | Body sent in an unsupported media type | `415 Unsupported Media Type` |
| `application/json` | `application/xml` | Consumer accepts only XML, provider returns only JSON | `406 Not Acceptable` if API enforces strict negotiation |
| `application/json` | `*/*` | Consumer accepts any media type | Provider may select JSON |
| `application/json` | `Accept` omitted | Response media type not restricted via `Accept` | Provider may select default JSON |
| `application/json` | `application/json;q=0` | JSON explicitly marked unacceptable | `406` under a JSON-only policy with no fallback representation |
| `application/json` | `application/json` | Body claims JSON but JSON syntax is invalid | Typically `400 Bad Request`; body parsing error, not negotiation error |

**415 Unsupported Media Type** concerns a **request content** format that the server cannot or refuses to process. **406 Not Acceptable** concerns the **response representation** relative to client negotiation constraints. Whether a provider is required to return `406` or may ignore client preferences depends on standards and API policy; the contract should document the agreed behavior. For Spring MVC endpoints declaring `consumes` and `produces`, 415/406 errors are normally handled by the framework when no matching mapping is found.

**400 Bad Request** can occur when a JSON body is malformed even if `Content-Type` is right. **422 Unprocessable Content** can be used for syntactically valid content that fails business rules, if the API adopts that policy. Do not use 415 to indicate "negative quantity" when JSON is still a supported media type.

Note that an HTTP error response can also carry a body and `Content-Type`. For instance, an API may standardize on `application/problem+json` for all errors. In that case, the consumer must know when to expect Problem Details and how to accept that representation. Do not assume `application/problem+json` and `application/json` are the same media type just because both use JSON syntax.

## 5. Designing a Header Contract for a Java/Spring API

Suppose Order Service calls Inventory Service to create a reservation. Both sides agree:

- Endpoint: `POST /api/reservations`.
- Request body: JSON containing `sku` and `quantity`.
- Request must carry `Content-Type: application/json` and `Accept: application/json` in this integration profile.
- Request includes `Idempotency-Key` to prevent duplicate side effects per the agreed policy.
- On success: `201 Created`, JSON response containing `reservationId` and `status`.
- If the request uses an unsupported media type: `415`.
- If the requested response is XML only, the provider supports only JSON, and negotiation is strict: `406`.
- If the API adds another representation by version, existing consumers using the older representation must be verified before changing defaults.

Success interaction:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-451

{"sku":"SKU-451","quantity":2}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-451","status":"RESERVED"}
```

Unsupported request media type scenario:

```http
POST /api/reservations HTTP/1.1
Content-Type: text/plain
Accept: application/json

sku=SKU-451&quantity=2
```

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"title":"Unsupported Media Type","status":415}
```

This is an illustrative agreement; real applications may encode errors differently. If publishing `application/problem+json` for errors, verify contracts for error responses, handler configurations, and the chosen negotiation policy.

## 6. Declaring consumes and produces in Spring MVC

In Spring Boot, `@PostMapping` can declare accepted request media types and provided response media types:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService reservationService;

    ReservationController(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<ReservationResponse> reserve(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody CreateReservationRequest request) {

        ReservationResponse response =
            reservationService.reserve(request, key);

        return ResponseEntity.status(HttpStatus.CREATED)
            .contentType(MediaType.APPLICATION_JSON)
            .body(response);
    }
}

record CreateReservationRequest(String sku, int quantity) {}
record ReservationResponse(String reservationId, String status) {}
```

`consumes` restricts request media types used to map to the handler. `produces` describes response media types the handler can produce, used by Spring when evaluating `Accept`. `@RequestBody` lets an HTTP message converter read the body; Jackson normally handles `application/json` when configured. `ResponseEntity` allows setting the status code and response headers.

This snippet shows the happy path; a project needs validation, exception handling, idempotency storage, and appropriate state tests. Actual behavior depends on other mappings, converters, and handlers in the application. One cannot conclude every media type error will produce the exact error body shown without defining handlers for them.

### Testing with MockMvc

A test suite for media type contracts can verify success, wrong request media types, and incompatible `Accept` headers:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReservationHttpContractTest {

    @Autowired MockMvc mvc;

    @Test
    void acceptsJsonAndReturnsJson() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "test-json-451")
                .content("""
                    {"sku":"SKU-451","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.status").value("RESERVED"));
    }

    @Test
    void rejectsUnsupportedRequestMediaType() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.TEXT_PLAIN)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "test-plain-451")
                .content("sku=SKU-451&quantity=2"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void rejectsUnacceptableResponseMediaType() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_XML)
                .header("Idempotency-Key", "test-xml-451")
                .content("""
                    {"sku":"SKU-451","quantity":2}
                    """))
            .andExpect(status().isNotAcceptable());
    }
}
```

The success test requires corresponding SKU data and services in the test environment; create isolated fixtures so tests do not rely on a shared database. These tests illustrate the example controller's "JSON-only input and output" policy; if the application has other message converters, error handlers, or XML routes, results must reflect the real contract.

`contentTypeCompatibleWith(MediaType.APPLICATION_JSON)` is usually better than comparing the entire `Content-Type` header string character by character, because responses may carry permitted parameters like `charset`. When the contract requires a specific vendor media type, assert that exact media type and any meaningful parameters.

## 7. Pact: Checking What the Consumer Actually Sends and What the Provider Actually Returns

Pact consumer tests spin up a mock server from declared interactions. The consumer must use **the application's real HTTP client** to call the mock server, proving the client attaches `Content-Type`, `Accept`, and business headers according to the contract. Provider verification replays the matching requests against the provider application and verifies responses.

Pact JVM/JUnit 5 example for the success interaction, omitting imports and `InventoryClient` implementation:

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(consumer = "Order Service", provider = "Inventory Service")
    RequestResponsePact reserveItem(PactDslWithProvider builder) {
        return builder
            .given("SKU-451 is available")
            .uponReceiving("a JSON reservation request")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json",
                "Idempotency-Key", "order-451"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-451")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveItem")
    void sendsExpectedHeadersAndReadsResponse(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        Reservation result = client.reserve(
            "SKU-451", 2, "order-451");

        assertEquals("RESERVED", result.status());
    }
}
```

Here, request headers are part of the Pact expectations: if `InventoryClient` omits `Accept` or sends the wrong `Content-Type`, the interaction may fail to match. Response `Content-Type` is what the provider must satisfy during verification. The value `Idempotency-Key = order-451` is fixed **for this illustrative scenario**, which does not mean production must always use this key.

In real APIs, choose header matchers aligned with semantics. For instance, `Content-Type: application/json; charset=UTF-8` and `Content-Type: application/json` may need to be treated as compatible under API policy; Pact supports configuring matchers to avoid unnecessary exact string matching. Conversely, if the client depends on `application/vnd.example.reservation.v2+json`, a matcher accepting "any string" will miss breaking changes.

### Testing negotiation branches separately

Do not write only one Pact for the happy path. If the real consumer has error-handling branches for media types, describe meaningful interactions:

| Interaction | Key request | Response to verify |
|---|---|---|
| Create JSON reservation | `Content-Type: application/json`, `Accept: application/json` | `201`, JSON response |
| Unsupported request | `Content-Type: text/plain` | `415` and committed error media type |
| Unnegotiable response | `Accept: application/xml`, provider returns JSON only | `406` if this is the agreed policy |
| Representation version | `Accept: application/vnd.example.reservation.v2+json` | v2 media type and shape per contract |
| Business error path | Valid JSON with invalid quantity | Business error code and error representation per convention |

Provider states used in Pact must be reproducible, such as `given("SKU-451 is available")`. 415/406 errors typically do not require complex inventory fixtures; however, if provider security filters intercept earlier, tests must control authentication so results accurately reflect the branch under test.

In Pact Broker, store each contract with the consumer version and each provider verification result with the provider version. Before deployment, `can-i-deploy` evaluates whether a version combination has matching verification results. Tools cannot automatically verify headers or negotiation branches that the consumer has never described.

## 8. Spring Cloud Contract: Generating Provider Tests and Stubs for Media Types

Spring Cloud Contract (SCC) fits well when the provider manages contracts, generates verification tests on the Spring application, and publishes stub artifacts for consumers. Headers can be specified in the DSL alongside requests, responses, and bodies.

Groovy contract example for a JSON request:

```groovy
Contract.make {
    description "Create a reservation with JSON content negotiation"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
            header("Accept", "application/json")
            header("Idempotency-Key", "scc-order-451")
        }
        body(
            sku: "SKU-451",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-451",
            status: "RESERVED"
        )
    }
}
```

Generated provider tests verify the endpoint's response when receiving a request matching the contract. Stubs generated from the same contract help consumers test sending headers and reading responses without starting the entire Inventory Service. To avoid relying on stale data, the provider needs fixtures or a base test setting up the SKU and expected outcome.

You can create a separate contract for a request using `text/plain` and a `415` response. This adds evidence that the provider behaves as advertised when given the wrong media type. For dynamic headers such as correlation IDs, define matchers or check only presence/format if required by the real contract, avoiding locking tests to incidental IDs.

SCC offers multiple ways to organize contracts and stubs; what matters is that the consumer uses the exact **stub version** matching the contract the provider plans to release. If changing the default representation or dropping an old media type, update the contract and re-run relevant consumer tests before deployment.

## 9. Other Negotiation Headers: Language and Compression

### 9.1. Accept-Language and Content-Language

`Accept-Language` indicates the consumer's preferred languages; `Content-Language` describes the intended language of the returned content.

Example:

```http
GET /api/catalog/SKU-451 HTTP/1.1
Accept: application/json
Accept-Language: vi, en;q=0.7
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language, Accept

{"name":"Bàn phím cơ","sku":"SKU-451"}
```

The contract must decide whether, if Vietnamese content is unavailable, the provider falls back to English or returns an error; which language is selected and which fields are translated. `Accept-Language` expresses preference and does not implicitly guarantee the provider has every translation. If the representation varies by language or media type, `Vary` must reflect the request headers involved in selection when responses are cached appropriately.

With Pact, if the consumer depends on fallback behavior, write interactions for each case or add provider tests verifying the outcome. For an application that does not serve multilingual content, do not require every response to include `Content-Language` merely because the header exists in HTTP standards.

### 9.2. Accept-Encoding and Content-Encoding

`Accept-Encoding: gzip, br` tells the server which content codings the client can decode. `Content-Encoding: gzip` states that the representation has been encoded with that coding. This is **compression/content-coding negotiation**, distinct from the media type declared by `Content-Type`.

Example compressed JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
```

The actual body consists of compressed bytes, yet after decoding it remains JSON. HTTP clients and frameworks typically handle compression automatically, so application-level contract tests do not always need to lock `gzip`. If the application has explicit compression requirements, use a protocol test at an appropriate layer. Do not confuse `Content-Encoding` with JSON character encoding.

## 10. Headers Affecting Business Behavior

Beyond content negotiation, several headers carry contract significance because they influence provider processing or how the consumer uses results.

| Header | Potentially important commitment | How to test |
|---|---|---|
| `Authorization` | How authorized vs. unauthorized requests are handled | Use test tokens and appropriate security tests; never publish secrets |
| `Idempotency-Key` | Whether replaying the same key causes a second side effect | Contract for request shape + stateful tests verifying replay |
| `If-Match` | Update only when ETag/version matches | Test successful update and response on version mismatch |
| `ETag` | Token representing resource version for conditional updates/caching | Check presence/format and related conditional requests |
| `Retry-After` | How long the client must wait after rate-limited or temporarily unavailable responses | Test status with syntactically valid header and client retry logic |
| `Location` | Directs consumer to newly created resource | Test status `201`, valid URI, and retrievability if needed |
| `X-Correlation-ID` or `traceparent` | Enables tracing transactions across services | Test forwarding/recording IDs per policy; avoid hard-coding runtime IDs |
| `Vary` | Which request headers caches must distinguish responses by | Test representations and cache behavior when deployed behind caches |

A contract checking only that `Idempotency-Key` is present does not prove the provider preserves idempotency. If a replay creates two reservations, a properly typed header will not save the business logic. Similarly, having `ETag` in a response does not prove the provider handles `If-Match` properly under concurrent updates. For stateful commitments, add integration or scenario tests.

## 11. Designing Resilient Header Matchers

A good contract must be tight enough to catch breaking changes and flexible enough to avoid failing on meaningless formatting differences. When designing matchers:

1. **Categorize required headers:** `Content-Type` on JSON requests, `Accept` when the client depends on representation, media type version markers, or mandatory business headers.
2. **Choose matching rules based on field semantics:** field names are case-insensitive; media types should be compared by media type syntax rather than raw string spelling alone.
3. **Do not hard-code unnecessary dynamic values:** real tokens, correlation IDs, timestamps, multipart boundaries, and content lengths normally should not be literal expectations.
4. **Do not use overly broad matchers:** a `Content-Type` accepting any string could let XML slip through when the consumer only decodes JSON; a wrong `Accept` can make the provider pick an incompatible representation.
5. **Cross-check both consumer and provider:** consumer tests confirm the request the calling code actually builds; provider verification confirms the response the provider actually returns.
6. **Describe separate error branches:** for advertised `415` and `406` errors, write clear test scenarios rather than verifying only the happy path.

Common sources of flaky tests:

- Comparing `application/json;charset=UTF-8` verbatim against `application/json; charset=utf-8` when the API only promises compatible JSON.
- Enforcing strict ordering of values in list-based headers when semantics do not require ordering.
- Requiring `Content-Length` to equal a specific number when body encoding/compression or transport changes.
- Requiring the same trace ID across multiple builds.
- Writing real access tokens directly into Pact files, SCC contracts, or CI logs.
- Using mocks configured with different headers than the consumer's real HTTP client.

Matchers express the contract: verify the exact semantics that matter. If unsure whether a header matters to the consumer, identify the code path reading or depending on that header before adding an expectation.

## 12. Detecting Breaking Changes and Integrating into CI/CD

JSON body changes are not the only way an API breaks consumers. Header and negotiation policy changes can also be breaking changes:

| Provider change | Risk |
|---|---|
| Response changes from `application/json` to `application/xml` | JSON-only clients fail to deserialize |
| Switch to a new vendor media type without maintaining the old one | Clients with a fixed `Accept` lose a compatible representation |
| Require a new `Content-Type` on existing requests | Older consumers may receive `415` |
| Drop `application/json` from offered representations | Clients requesting JSON receive `406` under strict policy |
| Change error format from plain JSON to `application/problem+json` without transition | Client error-handling branches may fail |
| Change `Accept-Language` fallback | Displayed text changes unexpectedly |
| Drop `Vary: Accept` when caching multiple representations | Caches may serve a representation meant for a different consumer |
| Change how `Idempotency-Key` is interpreted | Retries may create duplicate transactions |

With **Pact**, consumer CI runs client tests and publishes versioned/commit-tagged Pacts; provider CI fetches relevant contracts, runs verification against isolated test data, and publishes results. `can-i-deploy` uses that evidence to evaluate the version slated for deployment. With **Spring Cloud Contract**, the provider build runs generated tests and publishes versioned stubs; consumer tests consume the matching stub artifact. Neither tool automatically catches header expectations that were never recorded in the contract.

For public APIs, beyond interaction tests, validate OpenAPI specs, compare published media type/header versions, and maintain a deprecation policy. For third-party APIs, adapter tests using mocks/stubs verify the client sends `Content-Type` and `Accept` according to docs; sandbox smoke tests and monitoring provide evidence about the real provider since you do not control the vendor's deployed version.

When tests fail due to `406`, `415`, or a response with the wrong `Content-Type`, log enough detail for diagnosis: request method/path, sent media type, desired `Accept`, received status, response `Content-Type`, interaction name, and consumer/provider versions. Strip tokens and sensitive data from logs, Pact artifacts, and CI reports.

## 13. Checklist for Designing HTTP Contracts

- [ ] Determine whether the request has a body; if so, what request media types are supported.
- [ ] Accurately distinguish request `Content-Type`, request `Accept`, and response `Content-Type`.
- [ ] Each response representation has a published media type and data shape.
- [ ] A clear policy exists when clients request unsupported representations.
- [ ] Test cases exist for `415` and `406` if the API commits to using these codes.
- [ ] Distinguish wrong media types, malformed body syntax, and business rule violations.
- [ ] Mandatory headers for auth, idempotency, or versioning are tested within proper scope.
- [ ] Vendor media types, parameters, and fallback rules are verified semantically, avoiding brittle full-string comparisons.
- [ ] If responses vary by `Accept`, `Accept-Language`, or `Accept-Encoding`, cache impact and `Vary` are evaluated.
- [ ] Consumer tests use the real HTTP client/adapter; provider verification runs against the real application.
- [ ] Fixtures and provider states are isolated enough for independent test execution.
- [ ] Pacts and verification results, or SCC contracts/stubs, are tied to traceable versions.
- [ ] Never publish real credentials, tokens, personal data, or sensitive headers into test artifacts.
- [ ] Changes to media types and negotiation rules are reviewed as potential breaking changes.

Headers are part of the communication promise between consumer and provider, not just secondary data attached to a body. Testing `Content-Type` confirms both sides agree on the representation; testing `Accept` confirms the provider can serve a format the consumer accepts; testing business headers prevents subtle integration bugs. When these expectations are placed into Pact, Spring Cloud Contract, and CI/CD pipelines with proper matching rules, teams can catch communication-breaking changes early even when endpoints and JSON structures remain unchanged.
