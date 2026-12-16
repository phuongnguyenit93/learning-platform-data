# Describing Requests Including Method, URL, Query, Headers, and Body

An HTTP contract does not only describe the JSON response. Before the provider returns a result, the consumer must construct **a request with accurate structure and semantics**: choosing the right HTTP method, path, query parameters, headers, and body. Getting one component wrong can cause the provider to return a different result or fail to understand the request, even if both services work fine when tested in isolation.

For example, `order-service` calls `catalog-service` to reserve stock. The consumer sends `POST /api/reservations?dryRun=false`, attaches the `Content-Type: application/json` header, and includes a body with product code and quantity. If a developer accidentally changes `POST` to `GET`, changes `dryRun=false` to `dryRun=true`, drops the authentication header, or serializes quantity as a string, the request has changed contractually. Contract testing needs to detect these deviations before services are deployed independently.

In the Java/Spring ecosystem, **Spring Cloud Contract** provides a DSL to describe request/response and generate provider tests and stubs. **Pact JVM** lets the consumer define expected requests while executing the real client against a mock server; provider verification checks the interaction against the provider implementation. The two tools differ in contract source and programming API, yet both treat the request as part of compatibility evidence.

This lesson focuses on the five components of a request: **method, URL/path, query, headers, and body**, how to express them in Spring Cloud Contract Groovy DSL, how to compare them with Pact JVM, matcher boundaries, and common mistakes when testing HTTP.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Identify method, path, query, headers, and body in an HTTP request.
2. Distinguish values that must match exactly from values needing flexible matchers.
3. Write contracts for `GET` requests with query parameters and `POST` requests with JSON bodies.
4. Distinguish `url`, `urlPath`, and query parameters in Spring Cloud Contract.
5. Describe content headers, business headers, and headers carrying dynamic values without leaking secrets.
6. Distinguish JSON numbers, strings, booleans, null, absent fields, and arrays.
7. Connect the contract DSL to Spring MVC controllers, consumer clients, and generated tests.
8. Design negative interactions to catch breaking changes in requests.
9. Avoid over-specification, false-green tests, and coupling between consumer and provider.
10. Connect contract verification to versioning and CI/CD.

## 2. Anatomy of an HTTP Request

Example request:

```http
POST /api/reservations?dryRun=false&source=checkout HTTP/1.1
Host: inventory.internal
Accept: application/json
Content-Type: application/json
X-Correlation-Id: req-71a

{
  "productId": "KB-42",
  "quantity": 2,
  "customerId": "C-17"
}
```

There are five parts to observe:

| Component | In example | Meaning |
|---|---|---|
| Method | `POST` | Which operation the provider is asked to perform |
| URL/path | `/api/reservations` | Routing to resource/operation |
| Query | `dryRun=false&source=checkout` | Processing mode, filtering, pagination, or extra parameters |
| Headers | `Accept`, `Content-Type`, `X-Correlation-Id` | Content, format, request identity, processing conditions |
| Body | JSON with `productId`, `quantity`, `customerId` | Business payload |

**A request contract is not a full HTTP wire dump.** Normally it only locks down the parts the consumer truly needs and the provider commits to supporting. For example, `Host` can vary by environment, while path and the meaning of `dryRun` must remain stable.

### Request Differs from Response

`request` describes what the **consumer sends**; `response` describes what the **provider returns**. In Spring Cloud Contract, they reside in two separate DSL blocks:

```groovy
Contract.make {
    request {
        // Method, URL, query, headers, body.
    }

    response {
        // Status, headers, body the provider returns.
    }
}
```

Do not put HTTP status 201 inside `request` or put client query parameters inside `response` just because they appear together in the same interaction.

## 3. Contract Creation and Verification Flow

```mermaid
flowchart TD
    A["Consumer builds HTTP request"]
    B["Contract describes method / URL / query / headers / body"]
    C["Provider implementation"]
    D["Provider verification"]
    E["PASS / FAIL result"]
    F["Pact Broker or stub artifact"]

    A --> B
    B --> D
    C --> D
    D --> E
    E --> F
```

With **Spring Cloud Contract**:
- The team manages contract DSL, typically in the provider project or a contract repository depending on the chosen architecture.
- The plugin generates tests to check the provider implementation.
- It can generate stubs for consumer tests.
- `request` in the DSL determines the request generated for provider verification and stub-side matching conditions; matcher handling depends on configuration/version.

With **Pact**:
- Consumer test executes the real client against the Pact mock server.
- Pact records the needed interaction (request and response).
- Provider verifier reads the Pact and sends requests to the provider target.
- Pact Broker stores Pacts, verification results, and version metadata.

Do not confuse `Spring Cloud Contract Groovy DSL` with `Pact JVM DSL`: they do not share the same syntax, even though both describe HTTP interactions.

## 4. Method: Requested Action

The HTTP method is the first part of a contract request. Common methods:

| Method | Common purpose | What to watch when testing |
|---|---|---|
| `GET` | Read a resource or list | Query, response, do not implicitly expect side effects |
| `POST` | Create a resource or trigger an action | Request body, Content-Type, idempotency key if present |
| `PUT` | Replace/update a resource per contract | Path ID, complete body, idempotency behavior |
| `PATCH` | Partial update | Content-Type patch format, null/absent semantics |
| `DELETE` | Delete a resource or end a link | Path ID, status, preconditions before deletion |
| `HEAD` | Fetch metadata without a response body | Headers and status |

In Spring Cloud Contract Groovy DSL:

```groovy
request {
    method GET()
    url("/api/products/KB-42")
}
```

Another contract:

```groovy
request {
    method POST()
    url("/api/reservations")
}
```

**Method is a meaningful constraint**, not a detail a matcher can ignore. `GET` and `POST` on the same path can point to different operations. Checking only the URL while ignoring the method can make consumer tests produce results unrepresentative of real requests.

### Method and Semantics

HTTP methods carry standard semantics (e.g., `GET` is safe, `PUT` has idempotent semantics), but a contract does not by itself prove the implementation upholds all those properties. If the consumer relies on safe retries, add idempotency or workflow tests. A contract test on a single request is insufficient to prove repeated calls produce no side effects.

### When Changing Method

Changing `POST /api/reservations` to `PUT /api/reservations/{id}` is a request contract change, even if the JSON body stays the same. Versioning/transition supporting both old and new routes, or coordinated consumer rollout, is required. Provider verification must keep the old interaction if older consumer versions remain active.

## 5. URL: Distinguishing Path, Path Variable, and Query

A URL has multiple parts:

```text
https://inventory.internal/api/products/KB-42?includeStock=true
|-------- origin -------|---- path ----|---- query -----|
```

For a consumer-provider HTTP contract, we usually need **path and query**, without locking deployment-dependent hostname/port. Host can change between local test, staging, and production; path `/api/products/KB-42` remains the contract.

### 5.1. Fixed URL

```groovy
request {
    method GET()
    url("/api/products/KB-42")
}
```

Suitable when the interaction intentionally uses that exact path/ID and the provider state creates the corresponding product.

### 5.2. URL Path with Query

```groovy
request {
    method GET()
    urlPath("/api/products") {
        queryParameters {
            parameter("category", "accessories")
            parameter("page", "0")
            parameter("size", "20")
        }
    }
}
```

`urlPath` is commonly used to express path and query parameters separately in Groovy DSL. Exact syntax should be checked against the project's Spring Cloud Contract release; this example illustrates DSL structure, not a promise that every plugin version accepts identical overloads.

Benefits of separating path and query:
- Easy to see which parameters belong to the contract.
- Easy to add matching rules per parameter.
- Avoids mixing `?` or `&` separators with the path.
- Reduces risk of confusing raw URL encoding with logical values.

### 5.3. Path Variable

For the API:

```http
GET /api/products/KB-42
```

`KB-42` is a path segment. If the consumer only needs a valid ID, a matcher can allow the appropriate ID pattern instead of locking exclusively to `KB-42`. However, if the test's provider state sets up a specific entity, a fixed value keeps tests reproducible. Choose matchers based on **the meaning of the value**.

### 5.4. Trailing Slash and Case Sensitivity

`/api/products` differs from `/api/products/` in many routers. Some proxies may normalize slashes, but you must not assume all environments do. Paths are typically case-sensitive: `/api/Products` should not automatically be treated as equivalent to `/api/products`.

Contracts should use the exact path the real consumer sends. Do not rely on permissive test mappings to mask a change that production would reject.

## 6. Query Parameters: Names, Values, and Absence Cases

The query is the part after `?`, commonly used for filtering, sorting, pagination, and feature flags:

```http
GET /api/products?category=accessories&page=0&size=20&sort=price%2Casc
```

Application-level meaning:
- `category = accessories`.
- `page = 0`.
- `size = 20`.
- `sort = price,asc` (comma is percent-encoded).

### DSL for Queries

```groovy
request {
    method GET()
    urlPath("/api/products") {
        queryParameters {
            parameter("category", "accessories")
            parameter("page", "0")
            parameter("size", "20")
            parameter("sort", "price,asc")
        }
    }
}
```

In HTTP, query values are character strings on the wire, even though application controllers may bind them as `int`, `boolean`, or `enum`. Thus, `page=0` and `page=zero` are not equivalent; `true` and `1` should likewise not be treated as identical if the provider only supports one form.

### Absent, Empty, and Specific Values

Three requests:

```http
GET /api/products
GET /api/products?category=
GET /api/products?category=accessories
```

do not necessarily share the same semantics:
- Absent `category`: apply default filter or no filter.
- `category=`: empty filter or validation error.
- `category=accessories`: select a specific category.

If the consumer relies on default behavior, the contract must include an interaction **without the query** to protect the default. You cannot test only `category=accessories` and assume requests without `category` always work.

### Multi-Value Queries

Example:

```http
GET /api/products?tag=keyboard&tag=wireless
```

Two values can be represented using repeated query parameters rather than a single comma-separated string. Distinguish these forms according to the API:
- `tag=keyboard&tag=wireless`.
- `tag=keyboard,wireless`.
- `tag[]=keyboard&tag[]=wireless`.

The contract must match what the real client sends and what the real provider parses. For multi-sort, value order can carry priority semantics; test accordingly.

### Query Parameter Ordering

At the HTTP level in general, the order of query pairs with different names is usually not a business rule. However, repeated parameters such as multiple `sort` entries may rely on order. Do not accidentally lock the raw query string to an unimportant order, nor discard order if consumer/provider treat it as part of semantics.

## 7. URL Encoding and Special Characters

When passing spaces, Vietnamese diacritics, commas, `+`, or `&` in queries, the consumer must percent-encode properly. For example, the logical value `bàn phím cơ` should not be concatenated raw into the URL using unencoded string concatenation.

A dangerous example:

```java
String url = "/api/products?search=" + userInput;
```

If `userInput` is `A&B`, the provider may interpret it as two parameters. Use an appropriate URI builder/HTTP client to encode.

Illustrative Spring `UriComponentsBuilder` example:

```java
URI uri = UriComponentsBuilder
    .fromPath("/api/products")
    .queryParam("search", searchTerm)
    .build()
    .encode()
    .toUri();
```

Syntax and encoding behavior must fit the Spring version and how the client prepends the base URL. Contract tests must call the real client to verify encoding, rather than building a Pact request by hard-coding a properly encoded URL without calling the client.

### Special Path Characters

A path variable containing `/` may need specific encoding rules because slash is the path separator. If an ID can contain slashes, decide URL shape and encoding rules explicitly. Do not create an overly broad matcher for arbitrary characters assuming gateways/routers will accept it.

## 8. Headers: Request Metadata Is Also a Contract

Headers can belong to several categories:

| Header | Role | When to include in contract |
|---|---|---|
| `Content-Type` | Format of sent body | When provider parses body by media type |
| `Accept` | Response format accepted by consumer | When content negotiation is a dependency |
| `Authorization` | Authentication credentials | Check presence/format/policy without recording real secrets |
| `X-Correlation-Id` | Cross-service tracing | If provider requires or echoes correlation ID |
| `Idempotency-Key` | Identify repeated requests | If API requires deduplication |
| `If-Match` | Conditional update based on ETag | If consumer uses optimistic concurrency |
| `X-Tenant-Id` | Tenant partitioning | If API has multi-tenant semantics |

### Headers in Groovy DSL

```groovy
request {
    method POST()
    url("/api/reservations")

    headers {
        contentType(applicationJson())
        header("Accept", "application/json")
        header("X-Correlation-Id", "req-71a")
    }
}
```

The example uses the `contentType(applicationJson())` helper for `Content-Type`, along with `header(name, value)` for custom headers. If the consumer does not require a header, do not lock that header simply because a test library happens to add it.

### Header Names and Values

Under HTTP semantics, **header field names are case-insensitive**. `Content-Type` and `content-type` represent the same field. However, values may have their own rules: media types, tokens, structured values, lists, or opaque values. Do not blindly lowercase every header value.

Headers can repeat; some HTTP clients/proxies merge values. If the contract depends on multiple values, describe the supported behavior; do not naively compare raw header blocks.

### Content-Type vs Accept

- `Content-Type: application/json` describes the format of the **request body**.
- `Accept: application/json` requests the format the consumer can accept in the **response**.

A `GET` request typically has no body; adding `Content-Type` to GET is not always necessary. Conversely, POSTing a JSON body without the proper media type can be rejected by Spring MVC with 415 or bound improperly.

An API may accept `application/json;charset=UTF-8` or vendor-specific media types. If consumer/provider do not depend on an exact charset parameter, avoid an overly strict matcher just because of one sample header.

## 9. Dynamic Headers and Security

Contracts should never contain real bearer tokens, API keys, passwords, or session cookies. Use fake test tokens, stub security contexts, or appropriate matchers.

Illustrative conceptual example:

```http
Authorization: Bearer test-token-for-contract
X-Correlation-Id: req-71a
```

This token is only a fixture, not a credential usable on real systems. If the provider validates JWTs, use a token signed with a test key or a dedicated test security configuration; verify security flows with corresponding dedicated tests.

A contract requiring `Authorization` to be present **does not by itself prove** that the system enforces authorization properly across tenants/roles. Cases for 401/403 and authorization policies require separate interactions or security tests.

### Avoid Overly Broad Matchers

If a test only uses an "any string is valid" matcher for a tenant header, the provider could accept the wrong tenant while Pact still PASSES. For identifiers with defined syntax, use a regex or representative exact value for the dependency. For opaque tokens, presence/format at the contract level may suffice while security integration tests verify signatures and expiration.

### Correlation ID

If the provider requires `X-Correlation-Id` matching a UUID pattern, the contract can check format instead of a fixed ID. However, provider verification must check the corresponding behavior: whether the request passes through filters/tracing and whether the header is propagated when promised by the API.

## 10. Body: Structure and Data Types

Bodies are usually JSON in Java/Spring APIs, though they can also be XML, form-urlencoded, multipart, or binary. A request body is the **actual payload on the wire**, not merely a Java object in the client.

JSON example:

```json
{
  "productId": "KB-42",
  "quantity": 2,
  "dryRun": false,
  "tags": ["checkout", "priority"],
  "note": null
}
```

Details prone to breaking changes:

| Structure | Correct | Wrong / different semantics |
|---|---|---|
| Product ID | `"KB-42"` (string) | `42` (number) |
| Quantity | `2` (number) | `"2"` (string) |
| Dry run | `false` (boolean) | `"false"` (string) |
| Tags | `["checkout"]` (array) | `"checkout"` (string) |
| Nullable note | `"note": null` | Field `note` absent if provider distinguishes |
| Object | `"address": {"city":"Hanoi"}` | `"address": "Hanoi"` |
| Field name | `productId` | `product_id` if API does not support alias |

### JSON Object in Groovy DSL

```groovy
request {
    method POST()
    url("/api/reservations")

    headers {
        contentType(applicationJson())
    }

    body(
        productId: "KB-42",
        quantity: 2,
        dryRun: false,
        tags: ["checkout", "priority"],
        note: null
    )
}
```

When the body is declared via Groovy maps/lists, JSON serialization must preserve types: numbers stay numbers, booleans stay booleans, lists stay arrays. Do not write everything as strings just because the DSL accepts string values.

### Absent Field Differs from JSON `null`

Two bodies:

```json
{"productId":"KB-42"}
```

and

```json
{"productId":"KB-42","note":null}
```

are not necessarily equivalent. For example, in PATCH:
- Absent `note` field: leave existing note unchanged.
- `note: null`: clear the note.

If the consumer depends on this distinction, create separate contract cases for absent and explicit null. Do not let a "nullable" matcher inadvertently widen a business rule too far.

### Body on GET

Do not assume every GET must have an empty body or every server rejects GET bodies. Under interoperable API practices, read operations usually pass filters in query parameters rather than GET request bodies unless both sides explicitly define it. Contracts should describe a body only if the consumer actually sends one and the provider commits to supporting it.

## 11. A Complete GET Contract: Method, URL, Query, Headers

Example requesting active products in a category.

```http
GET /api/products?category=keyboards&active=true&page=0&size=2
Accept: application/json
X-Client-Name: order-service
```

Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Get active keyboard products for checkout"

    request {
        method GET()
        urlPath("/api/products") {
            queryParameters {
                parameter("category", "keyboards")
                parameter("active", "true")
                parameter("page", "0")
                parameter("size", "2")
            }
        }

        headers {
            header("Accept", "application/json")
            header("X-Client-Name", "order-service")
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            content: [
                [id: "KB-42", name: "Keyboard A", active: true],
                [id: "KB-43", name: "Keyboard B", active: true]
            ],
            page: [number: 0, size: 2]
        )
    }
}
```

**Request analysis:**
- `GET` differs from POST/PATCH; the provider needs corresponding routing.
- `urlPath` protects the `/api/products` path.
- `queryParameters` protects the values sent by the consumer.
- `Accept` protects the response format requested by the client.
- `X-Client-Name` should only be a requirement if the provider truly needs it or the consumer uses it as part of the contract.

**Response analysis:** status 200, JSON Content-Type, and response structure are tested; that is the rest of the interaction. In a real system, provider state fixtures must create exactly two products and test real data/application behavior at the request boundary.

If the consumer never sends `X-Client-Name`, do not put that header in the contract just to make the sample look "complete"; a fabricated requirement increases coupling and can make provider verification green while the real client sends no such header.

## 12. A Complete POST Contract with JSON Body

Suppose `order-service` creates a reservation in `inventory-service`:

```http
POST /api/reservations?dryRun=false
Accept: application/json
Content-Type: application/json
X-Correlation-Id: req-71a

{
  "productId": "KB-42",
  "quantity": 2,
  "customerId": "C-17"
}
```

Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Reserve two units for checkout"

    request {
        method POST()

        urlPath("/api/reservations") {
            queryParameters {
                parameter("dryRun", "false")
            }
        }

        headers {
            contentType(applicationJson())
            header("Accept", "application/json")
            header("X-Correlation-Id", "req-71a")
        }

        body(
            productId: "KB-42",
            quantity: 2,
            customerId: "C-17"
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "R-900",
            status: "RESERVED"
        )
    }
}
```

The contract above represents **one concrete interaction**, useful as a starting example for HTTP DSL. In a real project, generated provider tests must run against a provider with matching state: `KB-42` exists, stock is sufficient for 2 units, customer `C-17` is allowed to reserve, and external dependencies outside the boundary are controlled.

### Checking Each Component

| Request part | If consumer gets it wrong | Error that may appear |
|---|---|---|
| Method `POST` | Sends `GET` | 404/405 or different operation |
| Path `/api/reservations` | Sends `/reservations` | Endpoint not found |
| Query `dryRun=false` | Switches to `true` | Simulates only, creates no reservation |
| `Content-Type` | Sends `text/plain` | 415 or improper binding |
| `Accept` | Requests unsupported XML | 406 or different representation |
| `X-Correlation-Id` | Missing required header | 4xx or missing trace |
| `quantity: 2` | Sends string `"2"` | Validation/type mismatch |
| `productId` | Renamed to `sku` | Provider fails to bind field per contract |

Status 201 in the response is not enough to prove the request is right: an overly permissive mock could return 201 for any body. Consumer contract tests must **execute the real HTTP client** and let the mock server validate the request; provider tests must test the real endpoint implementation.

## 13. Request Matchers: Exact or Flexible?

If a contract locks every value, another valid request with a different ID may be rejected in tests. If matchers are too broad, the provider could change schemas or accept invalid data without tests catching it.

Principles for choosing matchers:

| Attribute | Usually sensible option | Reason |
|---|---|---|
| Method | Exact | Defines the operation |
| Stable path prefix | Exact | Routing segment |
| Dynamic path ID | Appropriate regex/type | Value varies across requests |
| Query name | Exact | Provider binds by name |
| Enum query value | Exact/bounded set | Changing value alters business behavior |
| Page index | Check representation and boundary | Wire string but bound to int |
| Content-Type | Appropriate media type | Provider relies on parser |
| Correlation ID | Format matcher | ID changes per request |
| Auth token | Test-safe value/matcher | Do not store real secrets |
| Body field name | Exact when field is required | Provider deserializes by name |
| JSON number/boolean | Type matcher and needed cases | Avoid number becoming string |
| Timestamp/UUID | Format matcher | Do not lock dynamically generated values |

### Groovy `bodyMatchers` for Requests

A simple example:

```groovy
request {
    method POST()
    url("/api/reservations")

    headers {
        contentType(applicationJson())
    }

    body(
        productId: "KB-42",
        quantity: 2,
        customerId: "C-17"
    )

    bodyMatchers {
        jsonPath('$.productId', byRegex('[A-Z]{2}-[0-9]+'))
        jsonPath('$.quantity', byType())
    }
}
```

This is a conceptual pattern using Spring Cloud Contract body matchers. Check syntax, matcher limitations, and matching direction in the active plugin version. Stub-side request matching and provider test generation use producer/consumer values differently; do not infer from a request regex that provider verification automatically verifies all data branches.

**Matchers do not replace business rules.** Regex `[A-Z]{2}-[0-9]+` does not prove a product ID exists, and `byType()` on quantity does not prove `quantity > 0`. Those rules require state setup, negative contract cases, or business tests.

### Matchers on URL or Headers

The DSL can also support matchers for path/query/headers depending on the release API. Only use matchers when there is a real source of variation. With `dryRun=false` as a business-deciding flag, exact matching is usually more useful than an "any string" matcher.

## 14. Distinguishing Consumer-Side and Producer-Side Values in SCC

Spring Cloud Contract has the concept of **consumer-side** and **producer-side** values in the DSL. Expressions like `value(consumer(...), producer(...))` or shorthand provided by the DSL version can describe exact values and matchers on both sides.

Why distinguish them?

- The **consumer/stub** side needs to accept valid client requests, sometimes with dynamic values (UUID, timestamp, correlation ID).
- The **provider-generated test** side needs to construct an actual request with a concrete value that the application and fixture can process.
- The response side for the consumer may need a valid sample value, while provider verification needs an appropriate matching rule to accept dynamic IDs.

If you copy a regex string as the request fixture sent to the provider, the provider might receive the literal regex instead of a valid ID. Conversely, locking every ID to a hard-coded string causes the stub to reject other valid requests.

Proper design is typically **flexible matching patterns where flexibility is needed, and stable example values where tests need concrete data**. Exact syntax depends on the Groovy/YAML DSL version; check your active Spring Cloud Contract release before putting it into a real build.

## 15. JSON Body: Matchers for Objects, Arrays, and Nested Structures

Example request with an item list:

```json
{
  "customerId": "C-17",
  "items": [
    {"sku": "KB-42", "quantity": 2},
    {"sku": "MS-07", "quantity": 1}
  ],
  "delivery": {
    "country": "VN",
    "priority": false
  }
}
```

Groovy DSL:

```groovy
request {
    method POST()
    url("/api/orders")

    headers {
        contentType(applicationJson())
    }

    body(
        customerId: "C-17",
        items: [
            [sku: "KB-42", quantity: 2],
            [sku: "MS-07", quantity: 1]
        ],
        delivery: [
            country: "VN",
            priority: false
        ]
    )
}
```

Dependencies to decide:

1. Must `items` have at least one element?
2. Does item order matter?
3. Does SKU have a constrained format?
4. Is quantity a positive integer or any number?
5. Is `delivery` a required object or optional?
6. Is `country` an ISO country code or any string?
7. When `priority` is absent, does it differ from `false`?
8. Does the provider accept unknown fields?

A typical Pact/SCC JSON matcher compares structure/types but does not automatically enforce all business relationships, such as total quantity, SKU uniqueness, or stock availability. Add tests for business invariants if the consumer relies on them.

### JSON Key Ordering

In a JSON object, property order is normally not a business dependency; matchers should not lock key serialization order if the consumer does not depend on it. However, **element order in a JSON array can carry meaning** (e.g., product order, processing sequence). For arrays, clearly define whether tests should verify order or only per-element structure.

## 16. Content Types Other Than JSON

Not every request body is JSON.

### application/x-www-form-urlencoded

Example:

```http
POST /api/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
```

The request must encode key-values per form rules. Do not put a JSON object in the body while keeping `Content-Type: application/x-www-form-urlencoded`; the provider will parse it differently.

### multipart/form-data

Used when uploading files with metadata. Requests include multipart boundaries, form fields, and binary bytes. Boundaries are usually generated by the HTTP client; contracts should not lock a random boundary if it carries no business meaning. Check required parts: field name, media type, filename if truly needed, and data format.

### text/plain or XML

When a provider exposes text/XML endpoints, contracts must describe the corresponding body and headers. Do not default to the `applicationJson()` helper for every request.

### Binary/gzip

If a consumer sends binary payloads or content encoding, test at the right level: `Content-Type`, `Content-Encoding`, payload size/format, checksum, or key data portions. A JSON body DSL does not represent binary upload scenarios.

## 17. From Contract DSL to Spring MVC Controller

Suppose the provider has an endpoint:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<ReservationResponse> reserve(
            @RequestParam(defaultValue = "false") boolean dryRun,
            @RequestHeader("X-Correlation-Id") String correlationId,
            @Valid @RequestBody ReservationRequest request) {

        ReservationResponse result =
            reservationService.reserve(request, dryRun, correlationId);

        return ResponseEntity.status(HttpStatus.CREATED).body(result);
    }
}
```

And request model:

```java
public record ReservationRequest(
    String productId,
    int quantity,
    String customerId
) {}
```

Connection between the request contract and the controller:

| Contract | Spring binding |
|---|---|
| `POST` | `@PostMapping` |
| `/api/reservations` | `@RequestMapping` + mapping method |
| `dryRun=false` | `@RequestParam` |
| `X-Correlation-Id` | `@RequestHeader` |
| `Content-Type: application/json` | `consumes` and JSON converter |
| `productId`, `quantity`, `customerId` | `@RequestBody` + deserialization |
| JSON shape | DTO and serializer/deserializer |
| Validation | `@Valid` and constraints (if configured) |

If a developer renames the parameter from `dryRun` to `simulate` without keeping an alias, the consumer may still send `dryRun` while the controller fails to bind it as expected. Changing the header to `X-Trace-ID` can reject old requests. Changing the DTO field from `productId` to `sku` without mapping an alias can misparse old JSON.

A contract test has value when it passes through the real endpoint/controller. If the base class returns hard-coded responses or mocks the controller itself, the test does not prove real request binding satisfies the DSL.

## 18. Consumer-Side Pact JVM: Expressing Similar Requests

Spring Cloud Contract Groovy DSL is typically used for provider-managed contracts. Pact JVM consumer tests can express a similar interaction using a different builder API.

Pact consumer request example:

```java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact reserveProduct(PactDslWithProvider builder) {
    return builder
        .given("product KB-42 has sufficient stock")
        .uponReceiving("a reservation request")
        .path("/api/reservations")
        .query("dryRun=false")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "Accept", "application/json",
            "X-Correlation-Id", "req-71a"
        ))
        .body(new PactDslJsonBody()
            .stringType("productId", "KB-42")
            .integerType("quantity", 2)
            .stringType("customerId", "C-17"))
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("reservationId", "R-900")
            .stringValue("status", "RESERVED"))
        .toPact();
}
```

This snippet is illustrative; imports, extension/lifecycle hooks, and APIs matching the Pact JVM version are needed. `.query(...)`, `.headers(...)`, and `.body(...)` belong to the request section before `.willRespondWith()`; status/body afterward describe the response.

More important than specific syntax: **the consumer test must use the consumer's real HTTP client** to call the mock server and verify the mock receives the right request. Building Pact DSL without executing the client provides insufficient evidence that consumer code sends the right method/query/header/body.

### Provider Verification

Provider tests point the Pact verifier at the Spring application, prepare state "product KB-42 has sufficient stock", send the described request, and match the response. Provider verification does not prove the consumer client sends the right request if consumer tests were skipped.

### Do Not Automatically Equate the Two DSLs

SCC Groovy DSL and Pact JVM have distinct matching models. Do not copy SCC code into Pact or assume the same regex/matcher has the same direction of application. For organizations using both, define the primary contract source per service boundary and avoid maintaining two conflicting specifications.

## 19. Generated Provider Tests and Base Class

With Spring Cloud Contract, the plugin reads contract DSLs, generates tests, and includes them in test compilation/execution. The provider needs a base class starting the application context and configuring the proper target.

Example base class oriented toward Spring MVC + RestAssured MockMvc:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
public abstract class ContractVerifierBase {

    @Autowired
    WebApplicationContext context;

    @BeforeEach
    void setUp() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
```

Imports, JUnit version, and test mode configuration must match the plugin release. If generated tests use an HTTP client targeting a random port, the base class needs the corresponding target instead of MockMvc setup.

**The base class must prepare provider state**, not merely start Spring. A `POST` reservation contract may require a product with sufficient stock. If the provider application happens to find a product from leftover local data, tests may pass on a developer's machine and fail in CI.

### Independent Fixtures

Each test should:
- Prepare data via fixture services or test repositories.
- Isolate namespaces or reset safely.
- Commit data before requests execute on another thread.
- Not depend on records created by a previous test.
- Clean up only data it owns.
- Never use production credentials.

If generated provider tests run in parallel, be especially careful with `deleteAll()` on shared databases, singleton caches, and global stub mappings.

## 20. Negative Request Contracts

A valuable contract does not describe only the "happy path". If the consumer handles validation or auth errors, include corresponding interactions.

### Missing Required Body Field

```http
POST /api/reservations
Content-Type: application/json

{"quantity": 2}
```

The provider may return 400 with the published error schema. If the consumer relies on a specific error code, the contract must also describe the error response.

### Zero or Negative Quantity

```json
{"productId":"KB-42","quantity":0,"customerId":"C-17"}
```

The contract may expect 422 or 400 depending on the API. Do not guess a standard status for all providers; describe the exact behavior the consumer needs and the provider commits to.

### Missing or Invalid Header

A request missing `X-Correlation-Id` might have a correlation ID auto-generated by the provider or be rejected — depending on the contract. Missing `Authorization` may lead to 401; missing permissions may lead to 403. Negative cases require testing proper security boundaries, not just one mock response.

### Invalid Query Value

```http
GET /api/products?page=-1&size=0
```

If the consumer has fallback logic on error, the contract needs that error case. If the consumer never sends invalid values, provider validation/integration tests can protect the boundary without over-expanding Pact.

### Unsupported Content-Type

```http
POST /api/reservations
Content-Type: text/plain

productId=KB-42
```

If the controller only `consumes = application/json`, it may return 415. Contracts or integration tests help detect when the provider accidentally accepts/parses formats against policy.

## 21. Details Often Mistaken for Contracts That Are Actually Environmental

Several details appear in request logs but should usually not be locked into contracts:
- Pod/cluster hostname.
- Random test server port.
- `Connection: keep-alive`.
- `User-Agent` auto-generated by HTTP client versions (unless business logic requires it).
- `Date` header added by proxies.
- Ordering of headers.
- How the HTTP client capitalizes header names.
- JSON whitespace or object key ordering.
- Per-run concrete correlation ID.

Locking them needlessly makes tests fail on HTTP client upgrades without any real breaking change. Conversely, do not omit truly required metadata such as `Idempotency-Key` or tenant headers if provider behavior depends on them.

**Keep contracts strict enough to protect behavior and flexible enough to permit valid implementation changes.**

## 22. Request Changes Prone to Breaking Compatibility

| Change | Risk | Evolution path |
|---|---|---|
| `GET` to `POST` | Old consumers still call old method | Support both in parallel or version endpoint |
| Rename path | 404/405 | Keep redirect/alias if semantics allow, verify both |
| Rename query param | Loss of filter/option | Accept old param during transition |
| Change query default | Behavior changes even if request unchanged | Contract for request without param, opt-in new version |
| Scalar query to repeated values | Parser or client breaks | Support old and new formats with clear rules |
| Require new header | Old consumers get 4xx | Allow header optional or roll out consumers first |
| Change required Content-Type | 415 or wrong deserialization | Support media types in phases |
| Rename JSON field | Provider fails to bind old field | Use alias/version contract |
| Number to string | Validation or calculation error | Preserve wire type or version schema |
| `null` instead of absent field | PATCH could delete data | Document semantics and test separately |
| Request body object to array | Breaking JSON structure | Version endpoint/contract |
| Tighten ID/enum regex | Rejects values currently sent by consumers | Check deployed consumers first |
| Change auth scheme | Old requests invalid | Time-boxed transition, additional security tests |

A "request-only" change can still be breaking even if the provider returns the exact same response shape for the new request. Compatibility assessments must account for running consumer versions, not just the latest source branch.

## 23. Protecting Contracts in CI/CD

A deployment flow with Pact:

```mermaid
flowchart TD
    A["Consumer HTTP client test"]
    B["Pact request/response artifact"]
    C["Publish consumer version + branch"]
    D["Provider verification"]
    E["Publish provider version + result"]
    F["can-i-deploy to environment"]
    G["Deploy / record deployment"]

    A --> B --> C --> D --> E --> F --> G
```

Checks needed:
1. Does the consumer test execute the real client?
2. Does the Pact describe all method/path/query/headers/body the consumer needs?
3. Is the consumer version tied to an immutable build artifact?
4. Does provider verification run against the real implementation?
5. Are provider states reproducible and independent?
6. Are verification results published for the exact provider version?
7. Does the `can-i-deploy` gate select the right environment and deployed/released consumers?
8. Are older consumer versions protected when the provider changes request semantics?

With Spring Cloud Contract, instead of the Pact Broker workflow, the plugin generates provider tests and stubs. CI must verify generated tests actually ran, publish versioned stub artifacts, and ensure consumer Stub Runner tests use the right stub. If the build is green yet zero tests were generated, that is not evidence the provider meets the HTTP contract.

### Do Not Test One Artifact and Deploy Another

The verified version must map to the actual provider/consumer artifact being released. Rebuilding or swapping dependencies after verification while reusing old version metadata invalidates compatibility evidence.

## 24. Diagnosing Failures by Request Component

| Symptom | Suspected component | First check |
|---|---|---|
| 404 | URL/path | Mapping, base path, trailing slash, path variable |
| 405 | Method | `GET` vs `POST`, controller mapping |
| 400 | Query/body/validation | Type binding, required fields, enum |
| 401 | Authorization header | Token presence, test security setup |
| 403 | Authz/tenant header | Permissions and tenant policy |
| 406 | Accept | Content negotiation |
| 415 | Content-Type | Parser/media type |
| Pact mock mismatch | Any request component | Inspect actual request from consumer vs expected interaction |
| Provider verification mismatch | Request setup or response | Provider state, request fixture, controller behavior |
| Passes solo, fails in parallel | State/resource isolation | Port, database, stub journal, shared files |
| JSON schema valid yet wrong business behavior | Overly broad matcher | Boundary cases, state, invariants |
| No contract tests generated | Plugin/contract discovery | DSL source path, build task, test count |

When failing, compare the actual request against the contract in order: **method → path → query → headers → body**, and only then inspect the response. This saves time so you do not tweak body matchers when the client actually sent the wrong method.

### Do Not Simply Increase Timeouts or Retry

A method/path/body mismatch is usually deterministic; retrying will not fix it. If tests are flaky, inspect fixtures, dynamic ports, shared state, and race conditions. Retrying a test and treating one PASS as enough can hide bugs.

## 25. Checklist for Reviewing an HTTP Request Contract

- [ ] Method matches the operation the consumer actually calls.
- [ ] Path is correct, without mixing in environment host/port.
- [ ] Path variables have appropriate formats or examples.
- [ ] Required query names and values are protected.
- [ ] Absent, empty, and default query semantics are tested when the consumer depends on them.
- [ ] Repeated query values, multi-sort, and encoding are handled if applicable.
- [ ] Content-Type matches the actual body.
- [ ] Accept constrains only the format the consumer needs.
- [ ] Business headers are described; environmental headers are not locked needlessly.
- [ ] No real secrets in contracts or fixtures.
- [ ] JSON field names and types match the wire format.
- [ ] Null, absent, array, and nested object semantics are explicit.
- [ ] Request matchers are flexible in the right places, not overly broad.
- [ ] Provider state creates sufficient fixtures for the interaction.
- [ ] Consumer test calls the real HTTP client, not just checking a DSL builder.
- [ ] Provider verifier tests the real implementation, without mocking the endpoint itself.
- [ ] Negative interactions cover errors the consumer actually needs to handle.
- [ ] Generated test count and verification results are tracked by CI.
- [ ] Contract artifacts/versions are not ambiguously overwritten.
- [ ] Still-deployed consumer versions remain supported per policy.

## 26. Practice Exercises

### Exercise A — Method and URL

The consumer currently calls:

```http
GET /api/products/KB-42
```

A provider developer changes it to `POST /api/products/find` with body `{"id":"KB-42"}`.

**Question:** Is this a compatible change?

**Hint:** No, if older consumers still call the old GET path. Contracts must preserve the GET interaction during transition, or the provider must support both endpoints.

### Exercise B — Default Query

The consumer calls `GET /api/products` and relies on default `active=true`. The provider changes the default to `active=false`, while the contract only covers `?active=true`.

**Hint:** The contract does not protect default behavior. Add an interaction without query parameters and fixtures with both active/inactive items to catch changes.

### Exercise C — Content-Type Header

The client sends a JSON body with header `text/plain`. Pact DSL hard-codes `application/json`, yet the consumer test does not invoke the real client.

**Hint:** A correct Pact builder is insufficient to prove the client is correct. Tests must use the real HTTP client against the Pact mock server; separate provider tests verify Content-Type handling.

### Exercise D — Dynamic Header

Every request has a different correlation ID. The contract locks `req-71a`; the consumer generates `req-71b` so the mock fails to match.

**Hint:** Use a format matcher if only format is a dependency; do not lock random values. Do not drop the header if the provider genuinely requires it.

### Exercise E — Number and String

The provider expects quantity as a JSON number, yet the consumer serializer switches to `"quantity":"2"`.

**Hint:** Contracts must protect JSON types. Do not use a `stringType` matcher for quantity or rely on Jackson coercion always being enabled.

### Exercise F — PATCH `null` and Absent

The consumer sends `{"note":null}` to clear a note. The new provider treats `null` identically to omitting the field and keeps existing data.

**Hint:** This is a semantics change if the consumer relies on the clear behavior. Add a contract for explicit `null` and integration tests for the update outcome.

### Exercise G — Query Encoding

A user searches for `A&B`. The client concatenates URL strings directly into `search=A&B`.

**Hint:** The provider may parse it as two params. Use URI builder encoding and consumer Pact tests calling the real client to observe actual requests.

### Exercise H — Overly Broad Matcher

The provider requires header `X-Tenant-Id` with a valid tenant value. The contract only matches the header as any string, so provider tests PASS even when another tenant is sent.

**Hint:** Contract matchers do not replace authorization/tenant isolation checks. Add interactions or security integration tests protecting tenant rules.

## 27. Summary of Decisions When Writing the DSL

| Question | Decision |
|---|---|
| Which operation is the consumer calling? | Choose the exact method |
| Which resource is called? | Choose path and path variables |
| Which parameters change behavior? | Declare queries by name and semantics |
| Which headers does the provider truly need? | Lock business headers, not environmental headers |
| What format is the body? | Match Content-Type and wire structure |
| Which values are dynamic? | Matchers for ID/time/correlation format if appropriate |
| Which values affect business behavior? | Exact or narrow matcher plus boundary tests |
| Are there state preconditions? | Independent, reproducible provider fixtures |
| Does the client actually send it right? | Consumer contract test calling real client |
| Does the provider actually parse it right? | Provider verification running real implementation |
| Are older consumers still running? | Preserve compatibility and run release gate |

## Conclusion

Describing requests in an HTTP contract means describing **exactly what the consumer sends on the wire**: method determines the action, URL/path determines the resource, query determines processing parameters, headers determine metadata and content negotiation, and body determines business data. Each component can cause a breaking change even when the response schema does not change.

In Spring Cloud Contract, the Groovy DSL `request` block expresses all five components and generates provider tests/stubs; in Pact JVM, consumer tests generate the same kind of evidence from the real HTTP client. For reliable contracts, choose matchers by semantics, keep fixtures isolated, test important negative cases, and version evidence in CI/CD. **A good request contract protects consumer needs without tying the provider to unnecessary implementation details.**
