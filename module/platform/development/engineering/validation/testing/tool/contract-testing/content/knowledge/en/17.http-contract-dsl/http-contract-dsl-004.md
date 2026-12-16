# Describing Responses Including Status, Headers, and Body

In HTTP contract testing, consumers do not care only about what data an endpoint returns. Consumers also depend on the **HTTP status code**, **response headers**, and **body**; these three parts work together to form a verifiable commitment. A reservation-creation API might return the right JSON yet use status `200 OK` instead of `201 Created`, omit the `Location` header, or return the wrong media type. Depending on how the client operates, these discrepancies can cause integration failures even when the business data looks valid at a glance.

Spring Cloud Contract (SCC) provides Groovy DSL and YAML DSL to describe HTTP requests/responses. From contract sources, SCC can generate **provider-side verification tests** and **stub mappings** for consumers. This lesson focuses on the `response` section in HTTP contract DSL: declaring `status`, `headers`, `body`, choosing suitable matching rules, and connecting with Java/Spring, provider verification, stubs, and CI/CD.

Objectives after this lesson: be able to read and write a meaningful HTTP contract response; recognize which parts need exact matching versus matchers; handle bodyless responses, error responses, or asynchronous responses; and avoid situations where contracts are green yet real clients/providers are incompatible.

## 1. Response Is a Commitment with Three Components

An HTTP response has the general structure:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-test-801
Cache-Control: no-store

{
  "reservationId": "res-test-801",
  "status": "RESERVED"
}
```

Three important components:

| Component | Example | What does the consumer depend on? |
|---|---|---|
| Status | `201 Created` | Success/error branching, retries, business handling |
| Header | `Content-Type: application/json` | Selecting parser; receiving resource URL, cache policy, version |
| Body | Reservation JSON | Reading fields, data types, business status, identifiers |

In SCC, all three are declared inside the `response` block:

```groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
        header('Location', '/api/reservations/res-test-801')
    }
    body(
        reservationId: 'res-test-801',
        status: 'RESERVED'
    )
}
```

This block is contract content, not controller code. The plugin uses it when generating tests and stubs. When generated provider tests run, the provider implementation must satisfy the described expectations.

## 2. Complete Example: Creating a Reservation via HTTP POST

Suppose Order Service (consumer) calls Inventory Service (provider) to reserve stock:

```http
POST /api/reservations
Content-Type: application/json
Accept: application/json

{
  "orderId": "ord-test-801",
  "sku": "SKU-TEST-801",
  "quantity": 2
}
```

Provider creates the reservation and returns a response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-test-801
Cache-Control: no-store

{
  "reservationId": "res-test-801",
  "orderId": "ord-test-801",
  "status": "RESERVED",
  "quantity": 2
}
```

An illustrative Groovy DSL contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create a reservation with available stock'

    request {
        method POST()
        url '/api/reservations'

        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }

        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }

    response {
        status CREATED()

        headers {
            contentType(applicationJson())
            header('Location',
                '/api/reservations/res-test-801')
            header('Cache-Control', 'no-store')
        }

        body(
            reservationId: 'res-test-801',
            orderId: 'ord-test-801',
            status: 'RESERVED',
            quantity: 2
        )
    }
}
```

With the default structure, contract sources can live under `src/test/resources/contracts` of the provider project, for instance:

```text
inventory-service/
  src/
    main/java/com/example/inventory/
    test/
      java/com/example/inventory/contracts/
        HttpContractBase.java
      resources/contracts/reservations/
        createReservation.groovy
  build.gradle
```

Exact paths depend on plugin configuration. The example uses SCC 4.x-style DSL, though plugin/task names, test base package, and options may vary by Spring Cloud Contract/Boot version in use.

**Key point:** `request` describes input conditions; `response` describes the provider's commitment upon receiving that request under the prepared test state.

## 3. Status: Declaring Exact HTTP Codes

SCC DSL supports declaring status using integer HTTP codes or common constant helpers like `OK()`, `CREATED()`, `NO_CONTENT()`, `BAD_REQUEST()`, `NOT_FOUND()`. In the example:

```groovy
response {
    status CREATED()
}
```

Expresses HTTP 201 response.

Equivalent by status value:

```groovy
response {
    status 201
}
```

Using helpers helps readers recognize semantics, while integer codes can be handy for specifically defined statuses. Pick one consistent style across the team.

### 3.1. Common Status Codes

| Status | Common HTTP meaning | What the contract should also protect |
|---|---|---|
| `200 OK` | Processing succeeded, may have body | Media type, response fields the consumer reads |
| `201 Created` | Resource created | Identifier, `Location` if promised by API |
| `202 Accepted` | Accepted for later processing | Tracking ID/URL, pending status, polling semantics |
| `204 No Content` | Succeeded with no response body | Do not emit body; required headers |
| `304 Not Modified` | Cached data still valid | `ETag`, request preconditions, and no representation body |
| `400 Bad Request` | Invalid request | Error format, code, error field path/name |
| `401 Unauthorized` | Not validly authenticated | `WWW-Authenticate` when applicable |
| `403 Forbidden` | Insufficient permissions | Error code and distinction from 401 |
| `404 Not Found` | Resource not found | Error semantics and body if API provides one |
| `409 Conflict` | Business state conflict | Stable business error code |
| `422 Unprocessable Content` | Content semantically unprocessable | Validation/business error format |
| `429 Too Many Requests` | Rate limited | `Retry-After` or rate-limit headers if promised |
| `500/503` | Server error/unavailable | Error body, retry policy if published |

Do not change a status code just because it stays within the 2xx or 4xx group. `200` and `201` are both successes, yet clients may branch differently; `400` and `409` may trigger different business actions.

### 3.2. Protocol Status Is Not Business Status

These two statuses differ:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"status":"RESERVED"}
```

`201` reports the HTTP outcome of the create operation; `RESERVED` reports the business state of the reservation. Contracts must describe both if the consumer relies on both. Do not treat body `status` as a substitute for HTTP status.

## 4. Headers: Describing Metadata the Client Actually Uses

Headers determine how the consumer interprets the response: media type, resource location, caching behavior, ETag, quota, or retry requirements.

Example:

```groovy
response {
    status CREATED()

    headers {
        contentType(applicationJson())
        header('Location', '/api/reservations/res-test-801')
        header('Cache-Control', 'no-store')
    }

    body(reservationId: 'res-test-801')
}
```

`contentType(applicationJson())` is a helper describing JSON `Content-Type`. `header('Location', ...)` declares arbitrary headers by name and value.

HTTP header names are case-insensitive per protocol; however, some frameworks/logs/DSLs have specific representations. Do not write contracts requiring exact casing unless interacting with a special non-compliant component with documented rationale.

### 4.1. Declare Only Committed Headers

| Header | When to include in contract |
|---|---|
| `Content-Type` | Consumer uses it to deserialize or API mandates media type |
| `Location` | Consumer reads URI of newly created resource |
| `ETag` | Consumer uses conditional requests/caching |
| `Cache-Control` | Consumer/proxy must obey cache semantics |
| `Retry-After` | Client coordinates retries based on response |
| `WWW-Authenticate` | Client needs authentication scheme on 401 |
| `X-Correlation-Id` | Client uses correlation ID for tracing or support |
| `Content-Disposition` | Client downloads files and depends on filename/type |
| `RateLimit-*` | Client throttles rate if API commits to format |
| `Set-Cookie` | Only when session/cookie is an intentional part of the contract |

Avoid putting every observed header into the contract. `Date`, `Server`, proxy trace headers, or implementation-specific headers frequently change across environments. Constraining them by exact value can cause false failures and couple the contract to infrastructure.

## 5. Content-Type and Body Content Must Be Consistent

A response with a JSON body should have a consistent `Content-Type`:

```groovy
response {
    status OK()

    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: 'res-test-801',
        status: 'RESERVED'
    )
}
```

If the provider returns a JSON body with `Content-Type: text/plain`, many clients may fail to deserialize properly, even if the body is valid JSON. Contracts should protect `Content-Type` when consumers depend on it.

### 5.1. Content-Type Differs from Accept

- `Accept` in the **request** states which representation the consumer wants to receive.
- `Content-Type` in the **response** states the actual representation returned by the provider.

Example:

```groovy
request {
    method GET()
    url '/api/reservations/res-test-801'

    headers {
        accept(applicationJson())
    }
}

response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(reservationId: 'res-test-801')
}
```

If an API supports both JSON and XML via content negotiation, two separate interactions may be needed with different request `Accept` headers and corresponding response `Content-Type` values.

### 5.2. Charset and Vendor Media Types

`application/json`, `application/problem+json`, and `application/vnd.example.reservation+json` have different semantics. Some responses include a charset parameter, e.g., `application/json;charset=UTF-8`. If the consumer genuinely depends on vendor media types or charsets, the contract must express it; otherwise, avoid hardcoding parameters that vary without meaningful impact.

Do not compare only the body while ignoring media type when it affects parsing. Conversely, do not casually treat two different `Content-Type` values as equivalent if one of them is unsupported by the client.

## 6. JSON Body: Objects, Fields, and Data Types

SCC Groovy DSL allows describing JSON bodies using Groovy maps/lists:

```groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: 'res-test-801',
        status: 'RESERVED',
        quantity: 2,
        confirmed: true,
        allocations: [
            [warehouseId: 'wh-test-01', units: 2]
        ]
    )
}
```

Corresponding body:

```json
{
  "reservationId": "res-test-801",
  "status": "RESERVED",
  "quantity": 2,
  "confirmed": true,
  "allocations": [
    {
      "warehouseId": "wh-test-01",
      "units": 2
    }
  ]
}
```

Notes:

- `quantity: 2` is a number, unlike `quantity: '2'` which is a string.
- `confirmed: true` is a boolean, unlike `confirmed: 'true'`.
- `allocations` is an array; items inside are objects.
- The body can be an object, array, or other JSON type if the API permits.
- `null`, absent field, and empty string carry different semantics.
- Example values may be embedded in stub outputs; do not use production data.

Contracts should describe **what the consumer uses**, rather than snapshotting every field in the provider's domain entity.

## 7. Example Values and Matching Rules Are Different

In the DSL, an example value is concrete data used to generate or illustrate an interaction. Matching rules determine how flexible verification is when checking the provider response.

For example, if the provider generates a different ID on each request, an exact-match contract:

```groovy
body(reservationId: 'res-test-801')
```

may be too tight: the provider returning `res-test-802` is still valid behavior, yet generated verification would fail if constrained to the exact ID.

One approach is using `bodyMatchers`:

```groovy
response {
    status CREATED()

    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: 'res-test-801',
        status: 'RESERVED',
        quantity: 2
    )

    bodyMatchers {
        jsonPath('$.reservationId',
            byRegex('res-[A-Za-z0-9-]+'))
        jsonPath('$.status',
            byRegex('RESERVED'))
        jsonPath('$.quantity',
            byType())
    }
}
```

Here:

- The example remains the synthetic ID `res-test-801`.
- The ID is checked by regex instead of a single literal.
- Business status still accepts only `RESERVED`.
- Quantity is checked by type; rules restricting quantity to positive values or business correlations need other tests if the consumer relies on them.

`bodyMatchers`/`jsonPath`/`byRegex`/`byType` syntax is used in SCC Groovy DSL. Check your DSL version when selecting matchers for complex scalars and arrays. Overly broad matchers can make tests green when the provider actually returns invalid values.

### 7.1. When Is Exact Match Better Than a Matcher?

Exact match fits:

- Business status/enum that the consumer branches on.
- Published business error codes.
- Mandatory Content-Type.
- HTTP response status.
- Constant fields with protocol meaning.
- Quantity/total amount when the scenario requires an exact value.

Type/regex match fits:

- Dynamic IDs when the consumer only requires format.
- Timestamps when the instant varies.
- Trace/correlation IDs.
- Freeform strings with a clear format.
- Variable-size lists if allowed by the contract.

**Optimal is not using the most matchers, but matching at the exact level of commitment.**

## 8. Body Matchers with JSONPath

JSONPath points to specific fields or elements inside a JSON response. Example:

```json
{
  "reservation": {
    "id": "res-test-801",
    "status": "RESERVED",
    "items": [
      {
        "sku": "SKU-TEST-801",
        "quantity": 2
      }
    ]
  }
}
```

Common paths:

| JSONPath | Field described |
|---|---|
| `$.reservation.id` | Nested reservation ID |
| `$.reservation.status` | Business status |
| `$.reservation.items` | Items array |
| `$.reservation.items[0].sku` | First item's SKU |
| `$.reservation.items[*].quantity` | Quantities of items |
| `$.reservation` | Reservation object |

Matcher example:

```groovy
response {
    status OK()

    headers {
        contentType(applicationJson())
    }

    body(
        reservation: [
            id: 'res-test-801',
            status: 'RESERVED',
            items: [
                [sku: 'SKU-TEST-801', quantity: 2]
            ]
        ]
    )

    bodyMatchers {
        jsonPath('$.reservation.id',
            byRegex('res-[A-Za-z0-9-]+'))
        jsonPath('$.reservation.status',
            byRegex('RESERVED'))
        jsonPath('$.reservation.items[0].quantity',
            byType())
    }
}
```

Be careful with fixed index `[0]`: it protects the first item, without proving all items share the same structure or immutable order. If the consumer depends on ordering, tests must protect ordering. Otherwise, consider array matchers suited to your SCC version or dedicated semantic checks.

### 8.1. Regex Does Not Verify Business Logic

An ID regex can verify format but does not prove the ID exists in the database. A timestamp regex can verify an ISO-like string without proving the date is valid or within the right time window. An `amount` field of type number does not prove currency, precision, rounding, or cross-field relationships are correct. Those invariants belong in supplementary domain/integration tests.

## 9. Dynamic Response Values and Both Consumer/Producer Sides

In SCC, a contract may need **a concrete value for consumer-side stubs** while needing **matching rules for provider-side tests**.

On the response, distinguish:

- Consumer side of the response: example usable when the stub returns a response to a consumer test.
- Producer side of the response: rule used when checking responses produced by the provider implementation.

This idea can be expressed using DSL dynamic properties with `consumer(...)` and `producer(...)`. Illustrative example:

```groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: $(
            consumer('res-test-801'),
            producer(regex('res-[A-Za-z0-9-]+'))
        ),
        status: 'RESERVED'
    )
}
```

In this example, the stub response can use the fixed example ID, while provider verification accepts valid IDs matching the regex. In practice, using dynamic properties and matching rules must align with the SCC version and supported value types. Teams may prefer `bodyMatchers` if they want matchers centralized in one place.

**Do not invert `consumer`/`producer` in the response.** Requests and responses are observed from opposite directions; an inverted configuration can generate stubs or provider tests with unintended rules. Inspect generated tests/stub mappings when introducing a new matcher.

## 10. Status, Headers, and Body Must Be Semantically Consistent

Each part of a response can be valid individually yet wrong in combination:

| Status | Header | Body | Issue |
|---|---|---|---|
| 201 | JSON | Reservation with ID | Consistent with successful creation |
| 201 | Missing Content-Type | JSON | Client may pick wrong parser |
| 201 | Location points to different ID | Reservation ID differs from Location | Contradiction between header and body |
| 204 | Content-Type JSON | Has JSON body | Violates 204 semantics |
| 202 | JSON | Body indicates instant completion | May contradict async processing |
| 404 | JSON | Body has `status=RESERVED` | Business contradiction |
| 429 | Retry-After | Error code changed | Retry logic may break |
| 200 | text/plain | JSON object | Media type and body mismatch |

Contract tests can check individual values, but **relationships between headers and body** or domain state sometimes require separate assertions. For example, `Location` must point to the exact `reservationId` returned. If both are dynamic values, verify via supplementary integration tests or a matching strategy reflecting a single source of truth.

## 11. 200 OK Case: Querying a Resource

Example GET for a reservation:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read a reservation that exists'

    request {
        method GET()
        url '/api/reservations/res-test-801'
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
            header('Cache-Control', 'no-store')
        }
        body(
            reservationId: 'res-test-801',
            status: 'RESERVED',
            quantity: 2
        )
    }
}
```

This contract protects one specific case: the resource exists and the provider returns successful JSON. It does not automatically protect 404 or other states. Those cases should have separate interactions with clear data setup.

If the resource ID is dynamic, use an appropriate matcher; if the path ID must match the body ID and the consumer depends on consistency, do not overlook that relationship.

## 12. 201 Created Case: Location and Identifier

HTTP 201 typically accompanies details of the newly created resource. A contract may declare:

```groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
        header('Location', '/api/reservations/res-test-801')
    }
    body(
        reservationId: 'res-test-801',
        status: 'RESERVED'
    )
}
```

Align on the API contract:

- Should `Location` be a relative URI or absolute URI?
- Must the body contain the resource ID?
- From which ID is `Location` constructed?
- Does the client follow `Location` with a subsequent GET?
- Does the API allow 201 with an empty body?

Do not add `Location` to the contract if the API does not commit to that header; conversely, if the client truly uses it, omitting the header from the contract can hide a breaking change.

### 12.1. Dynamic Location

In production, `Location` usually varies by ID. Do not hardcode an ID just so provider tests pass with a fixture. You can use a header matcher per your SCC version's API and verify dynamic values with integration tests. When matching a dynamic header with regex, the regex should protect appropriate scheme/path/identifier shape rather than accepting arbitrary strings.

## 13. 202 Accepted Case: Asynchronous Processing

A request may be accepted while the task has not finished yet:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/operations/op-test-801
Retry-After: 3

{
  "operationId": "op-test-801",
  "status": "PENDING"
}
```

Groovy contract:

```groovy
response {
    status ACCEPTED()
    headers {
        contentType(applicationJson())
        header('Location', '/api/operations/op-test-801')
        header('Retry-After', '3')
    }
    body(
        operationId: 'op-test-801',
        status: 'PENDING'
    )
}
```

Here `202` does not prove the work is complete. The consumer may need to poll `Location`, consume an event, or wait for a webhook. The contract must describe the immediate response after the request; polling/callback interactions are separate contracts when the consumer depends on them.

Do not make the 202 response stub always return a completed status if the client needs to test pending behavior. Additional interactions can cover in-progress and completed operation states.

## 14. 204 No Content Case: Do Not Declare a Body

A reservation-cancellation endpoint can return 204:

```groovy
Contract.make {
    description 'Cancel an existing reservation'

    request {
        method DELETE()
        url '/api/reservations/res-test-801'
    }

    response {
        status NO_CONTENT()
    }
}
```

Do not and should not add a JSON body just to give a matcher something to check.

```http
HTTP/1.1 204 No Content
```

Notes:

- 204 carries no response content under HTTP semantics.
- The client must handle an empty body rather than invoking a JSON parser expecting an object.
- If the API actually returns `200` with a confirmation body, that is a different contract.
- If the client relies on headers like `ETag`, headers can still be described even without a body.
- Do not confuse JSON literal `null` or an empty string with having no body.

Consumer tests should also verify the client does not parse a body in the 204 branch. Provider tests must verify the response does not inadvertently emit content against the contract.

## 15. Error Responses: Status and Error Body Together Form the Contract

HTTP errors are a crucial part of the contract, because consumers often decide whether to retry, show messages, or fix inputs based on status and business error code.

Example invalid-quantity request:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Reject reservation with invalid quantity'

    request {
        method POST()
        url '/api/reservations'
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 0
        )
    }

    response {
        status BAD_REQUEST()
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'INVALID_QUANTITY',
            message: 'Quantity must be greater than zero',
            field: 'quantity'
        )
    }
}
```

The three response parts protect different commitments:

- `400`: the client sent an invalid request.
- `Content-Type: application/json`: error responses are also JSON.
- `code: INVALID_QUANTITY`: the consumer can branch on the business error.

The `message` text can change across locales or wording tweaks; if the consumer does not rely on fixed phrasing, do not lock exact message text unnecessarily. Keep stable `code`, `field`, or validation error structures used by the consumer.

### 15.1. Problem Details Error Object

If the system uses `application/problem+json` media type, describe it accurately:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://errors.example.test/invalid-quantity",
  "title": "Invalid quantity",
  "status": 400,
  "detail": "Quantity must be greater than zero"
}
```

In DSL:

```groovy
response {
    status BAD_REQUEST()

    headers {
        contentType('application/problem+json')
    }

    body(
        type: 'https://errors.example.test/invalid-quantity',
        title: 'Invalid quantity',
        status: 400,
        detail: 'Quantity must be greater than zero'
    )
}
```

`type` in the example is a synthetic URI. Select fields/matching rules according to your actual error schema. Do not call every JSON error object RFC Problem Details when its structure and media type do not conform.

## 16. Multiple Responses for the Same Endpoint: Multiple Interactions

A GET endpoint can return 200 when the resource exists, 404 when missing, and 403 when unauthorized. Do not describe three conflicting statuses inside a single response of one contract interaction.

Create separate contracts for meaningful scenarios:

```text
contracts/reservations/
  getReservationFound.groovy
  getReservationMissing.groovy
  getReservationForbidden.groovy
```

404 example:

```groovy
Contract.make {
    description 'Reservation not found'

    request {
        method GET()
        url '/api/reservations/res-missing-801'
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'RESERVATION_NOT_FOUND',
            reservationId: 'res-missing-801'
        )
    }
}
```

For generated provider tests to be stable, each interaction needs explicit fixture/state. `res-missing-801` must not exist in the test database; `res-test-801` must exist in the 200 case. If sharing a database, tests must reset or isolate data, especially when running in parallel.

### 16.1. Do Not Collapse 400, 404, and 409 into One Matcher

If the consumer must distinguish invalid requests, missing resources, and conflicts, contracts must protect each scenario's status and error code. A matcher for "some 4xx status" is too broad and can hide business breaking changes.

## 17. Complex Response Body Types and Structures

Bodies may contain nested objects, arrays, nulls, and extensions:

```groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(
        customer: [
            id: 'cust-test-801',
            tier: 'STANDARD'
        ],
        reservations: [
            [id: 'res-test-801', status: 'RESERVED'],
            [id: 'res-test-802', status: 'CANCELLED']
        ],
        nextPageToken: null
    )
}
```

Questions to settle before creating matchers:

- Is `nextPageToken` `null` or can it be absent?
- Is an empty array valid?
- Is the order of reservations guaranteed?
- Is there a maximum element limit?
- Which fields on each item does the consumer need?
- May new fields be added inside each item?
- Which finite set of values does `status` take?
- What format/precision apply to timestamps and monetary amounts?

Changing `null` to an absent field can break consumers mapping to Java records or validation libraries. Use exact examples or matchers reflecting the real contract; do not assume the two representations are equivalent.

### 17.1. Arrays and Dynamic Elements

If element counts vary, use appropriate array matchers to avoid inadvertently locking to a two-element example. However, an "any array" matcher does not protect minimum size, item structure, or ordering. When those are business commitments, add corresponding rules or integration assertions.

## 18. Numbers, Date/Time, UUID, and Easily Misused Types

Many breaking changes still produce valid JSON:

| Field | Correct example | Example that can break consumers |
|---|---|---|
| `quantity` | `2` (number) | `"2"` (string) |
| `unitPrice` | `125000.50` | `"125000.50"` if client expects number |
| `currency` | `"VND"` | `"VNĐ"` or unannounced unit change |
| `createdAt` | `"2026-12-12T10:30:00Z"` | Timestamp missing timezone |
| `reservationId` | `"res-test-801"` | Object instead of string |
| `confirmed` | `true` | `"true"` |
| `discount` | `null` when optional | Field removed if consumer checks presence |

A regex for an ISO-like timestamp does not sufficiently verify whether the date exists or timezone conversion is right. A number matcher does not verify monetary scale or rounding rules. For money in Java, providers typically use `BigDecimal` to avoid floating-point errors; contracts should reflect the exact JSON format and type of the real adapter/serializer.

Do not use personal data or real tokens as examples for these dynamic fields.

## 19. Special Headers: Cache, ETag, and Retry

Certain headers carry strong semantics and should be protected if the consumer depends on them.

### 19.1. Cache-Control

```groovy
headers {
    contentType(applicationJson())
    header('Cache-Control', 'no-store')
}
```

If a response contains data that must not be cached, `no-store` can be an important commitment. However, contracts do not replace security/cache integration tests at proxies/CDNs.

### 19.2. ETag

```groovy
headers {
    contentType(applicationJson())
    header('ETag', '"res-test-801-v1"')
}
```

`ETag` is often dynamic and tied to representation/version; when it cannot be fixed, choose an appropriate matcher. Consumers may send `If-None-Match` on the next request; test the full conditional-request cycle rather than a standalone response header if that behavior needs protection.

### 19.3. Retry-After

```groovy
response {
    status 429
    headers {
        contentType(applicationJson())
        header('Retry-After', '5')
    }
    body(
        code: 'RATE_LIMITED'
    )
}
```

`Retry-After` can be expressed in seconds or HTTP-date per standard. Contracts should specify the format the API commits to. Consumers must test retry logic, backoff, idempotency, and quotas in dedicated tests rather than inferring them merely from header presence.

## 20. Non-JSON Responses

HTTP responses can be plain text, XML, CSV, binary, or redirects. The DSL must still describe the corresponding status and headers.

### 20.1. Plain Text

```groovy
response {
    status OK()
    headers {
        contentType('text/plain')
    }
    body('READY')
}
```

### 20.2. XML

```groovy
response {
    status OK()
    headers {
        contentType('application/xml')
    }
    body('<result><code>OK</code></result>')
}
```

With complex XML, pay attention to namespaces, encoding, and the difference between canonical XML structure and raw strings. If the consumer relies only on certain nodes, choose an appropriate matcher/test tool instead of comparing all whitespace literally.

### 20.3. File Download

A file download endpoint may use `Content-Type: application/pdf` and `Content-Disposition`. Contracts should describe the status, media type, and download headers the client relies on; binary content or checksums must be tested through appropriate workflows. Never put production binary documents or real customer data into contract artifacts.

### 20.4. Redirect

301/302/307/308 responses may lack a JSON body while carrying `Location`. When consumers follow redirects, the specific HTTP code affects method semantics. Do not treat all 3xx codes as identical.

## 21. YAML DSL: Same Status, Headers, and Body Model

Besides Groovy DSL, SCC supports the YAML contract format. Example GET contract:

```yaml
description: Read an existing reservation

request:
  method: GET
  url: /api/reservations/res-test-801
  headers:
    Accept: application/json

response:
  status: 200
  headers:
    Content-Type: application/json
    Cache-Control: no-store
  body:
    reservationId: res-test-801
    status: RESERVED
    quantity: 2
```

A 201 response:

```yaml
description: Create a reservation

request:
  method: POST
  url: /api/reservations
  headers:
    Content-Type: application/json
  body:
    orderId: ord-test-801
    sku: SKU-TEST-801
    quantity: 2

response:
  status: 201
  headers:
    Content-Type: application/json
    Location: /api/reservations/res-test-801
  body:
    reservationId: res-test-801
    status: RESERVED
```

YAML is often easier to review for teams that prefer not to write Groovy. However, YAML scalars have their own parsing rules: quote strings when there is a risk of being interpreted as boolean, number, date, or special syntax. Advanced DSL matchers/features can differ from Groovy and change across SCC versions; check documentation for the plugin version in use.

### 21.1. YAML Response Matcher

Illustrative response body matcher example:

```yaml
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    reservationId: res-test-801
    status: RESERVED
  matchers:
    body:
      - path: $.reservationId
        type: by_regex
        value: 'res-[A-Za-z0-9-]+'
```

This is a common YAML DSL body matcher declaration style. Verify how your active SCC version represents `type`, `path`, and parsers for response matchers; do not copy Groovy `bodyMatchers` syntax directly into YAML.

## 22. Connecting Contract DSL to a Spring Boot Provider

Contracts only have value when provider verification actually invokes the implementation at the boundary being protected.

With Spring Boot and RestAssuredMockMvc, an illustrative base class:

```java
package com.example.inventory.contracts;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class HttpContractBase {

    @Autowired
    MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Depending on plugin configuration, generated tests may use RestAssuredMockMvc, RestAssured, or WebTestClient with corresponding test framework versions. The base class must match the generated test mode; do not assume the snippet above runs in every project if the plugin selects another mode.

Illustrative provider controller:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService service;

    @PostMapping
    ResponseEntity<ReservationResponse> create(
            @RequestBody CreateReservationRequest request) {

        ReservationResponse response = service.create(request);

        URI location = URI.create(
            "/api/reservations/" + response.reservationId()
        );

        return ResponseEntity.created(location)
            .cacheControl(CacheControl.noStore())
            .body(response);
    }
}
```

In Spring MVC, serializers and HTTP infrastructure produce JSON/headers from `ResponseEntity` and DTOs. When provider verification runs, generated tests must observe the real controller's response, not hardcoded JSON inside the test base.

### 22.1. Provider State Must Be Repeatable

A contract creating a reservation may need an in-stock SKU and valid order. Configure fixtures using an isolated test database, seed synthetic rows before tests, and reset as needed. When running multiple contracts in parallel, isolate namespaces or transactions so one test's state does not break another.

Avoid provider base classes mocking the entire service to always return the exact contract example. In that case provider tests might pass while real serializers/business paths go untested.

## 23. Generated Provider Tests and Stub Mappings Have Different Roles

SCC uses the same contract source to support two goals:

```mermaid
flowchart TD
    A[HTTP contract source] --> B[Generate tests]
    A --> C[Generate stubs]
    B --> D[Run against Spring provider]
    C --> E[Stub artifact]
    E --> F[Consumer tests with Stub Runner]
    D --> G[Provider verification evidence]
```

- **Generated provider tests:** invoke the provider implementation and verify status/headers/body against the contract.
- **Generated stubs:** provide sample responses for consumer tests when the real provider is unavailable.
- **Consumer tests:** ensure the client uses the stub/contract properly.
- **CI/CD gate:** consider a provider response verified only when generated provider tests run against the appropriate implementation.

A stub returning `201`, `Location` header, and exact JSON body does not prove the production provider does the same. If the provider returns 200 while the stub returns 201, consumer tests can be green while real integration breaks.

### 23.1. Example Values Used in Stubs Must Be Safe

Response examples are often packaged into stub artifacts or written into generated mappings. Use only synthetic IDs, emails, and inert placeholder tokens; never put real Authorization headers, session cookies, or PII into contract sources.

## 24. Using Stubs to Test Java/Spring Consumers

Consumer Order Service can use Spring Cloud Contract Stub Runner to fetch stubs from an artifact repository:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderInventoryClientContractTest {

    // Test invokes the real Inventory client against the stub server.
    // Assert that the client reads status, Location, and JSON correctly.
}
```

Artifact coordinates are illustrative and must match how the provider publishes its stub JAR. Consumer integration tests should not merely compare a JSON fixture against itself; they must invoke the real HTTP client and verify status/header/body mapping and error handling.

Example client assertions:

- On 201, the client extracts `reservationId` and `Location` properly.
- On 204, the client does not attempt to parse JSON.
- On 400, the client translates `INVALID_QUANTITY` into a validation/domain error.
- On 409, the client handles the conflict instead of retrying infinitely.
- On 429, the client follows the committed retry policy.

## 25. Comparison with Pact HTTP Response DSL

If an organization uses Pact alongside SCC, the three concepts remain the same while syntax differs.

Illustrative Pact JVM consumer DSL:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact createReservation(PactDslWithProvider builder) {
    return builder
        .uponReceiving("create a reservation")
        .path("/api/reservations")
        .method("POST")
        .willRespondWith()
        .status(201)
        .headers(Map.of(
            "Content-Type", "application/json",
            "Location", "/api/reservations/res-test-801"
        ))
        .body(new PactDslJsonBody()
            .stringValue("reservationId", "res-test-801")
            .stringValue("status", "RESERVED"))
        .toPact();
}
```

This illustrates the response portion; practical Pact interactions require request body/headers and complete client tests per the active Pact JVM version API.

| Concept | Spring Cloud Contract | Pact |
|---|---|---|
| HTTP status | `response { status CREATED() }` | `willRespondWith().status(201)` |
| Header | `headers { contentType(...); header(...) }` | `headers(...)` |
| JSON body | `body(...)` | `PactDslJsonBody` |
| Matching | `bodyMatchers`, dynamic properties | Matching rules in Pact DSL |
| Provider verification | Generated tests/SCC verifier | Pact provider verification |
| Stub | SCC stub mappings/JAR | Pact mock server or stub workflow |
| Registry | Git + Maven artifact repository commonly | Pact Broker manages Pact, versions, and verification |

Do not automatically synchronize SCC contract sources with Pact Broker. If the same API uses both systems, designate an authoritative source and prevent the two contracts from drifting apart.

## 26. CI/CD: From Contract Source to Compatibility Evidence

A Spring Cloud Contract pipeline can be organized as:

```mermaid
flowchart TD
    A[Provider changes API] --> B[Update HTTP contracts]
    B --> C[Generate provider tests]
    C --> D[Run tests against real provider boundary]
    D --> E{Status + headers + body PASS?}
    E -->|No| F[Fail build and inspect mismatch]
    E -->|Yes| G[Generate/package stub artifact]
    G --> H[Publish immutable stub version]
    H --> I[Consumer CI downloads exact stub]
    I --> J[Consumer tests client behavior]
```

Must manage:

- Consistent plugin/JDK/Spring versions.
- Recorded contract source revision.
- Generated test count not unintentionally zero.
- Isolated provider test data.
- Immutable stub artifact versions.
- Contract fixtures free of secrets/PII.
- Consumer downloads exact stub version.
- Breaking changes reviewed by consumer owners.
- Deploy gate with clear evidence sources.

With a Pact Broker workflow, publish Pacts and provider verification results under immutable application versions; run `can-i-deploy` on the appropriate environment. With an SCC-only workflow, manage stub versions and organizational compatibility gates. Do not assume one tool automatically covers all evidence of the other.

## 27. Diagnosing Response Mismatches

When a generated provider test fails, classify by component before editing the contract:

| Symptom | Common cause | How to check |
|---|---|---|
| Expected 201, actual 200 | Controller returns wrong status or contract changed | Check `ResponseEntity` and API semantics |
| Expected 204, actual JSON body | Provider still returns a confirmation object | Check method return and serializer |
| Missing Content-Type | Bodyless response or converter/config didn't set media type | Inspect actual HTTP response |
| Different Content-Type | Converter/negotiation differs from contract | Check `Accept`, `produces`, content negotiation |
| Missing Location | Controller does not build resource URI | Check creation flow and URI builder |
| Location differs from body ID | Two values pulled from different sources | Check mapping and integration assertions |
| Exact ID mismatch | Dynamic ID yet contract locks literal | Use appropriate matcher |
| Quantity string instead of number | DTO/serializer changed type | Check Java field type and JSON |
| JSONPath not found | Wrong path or provider changed nesting | Compare response and contract path |
| Error code changed | Exception handler/business mapping changed | Check error contract and client |
| 404 case returns 200 | Test state not reset | Isolate fixtures and data |
| Stub passes, provider fails | Stub simulates expectation but provider has not implemented it | Run real provider verification |

Do not make tests green by loosening every matcher to `.*` or changing statuses in contracts without discussing with consumer owners. Contracts must reflect commitments, not snapshot broken implementation behavior.

## 28. Common Mistakes When Describing Responses

**Declaring only the body, skipping status.** The consumer might receive valid JSON yet enter the wrong handling branch.

**Checking only generic 2xx.** 200, 201, 202, and 204 differ semantically.

**Omitting Content-Type.** The client could select the wrong serializer/deserializer.

**Hardcoding dynamic IDs or timestamps.** Provider tests fail needlessly; use bounded matchers.

**Overly broad matchers.** `byType()` on a status string could accept invalid states.

**Pinning every infrastructure header into the contract.** Contracts become brittle when proxies/frameworks change.

**Omitting error responses.** Consumers may mishandle 400/404/409 even when the happy path passes.

**Bundling multiple outcomes into one interaction.** Test state and response cease to be deterministic.

**Failing to distinguish null, absent, and empty body.** Easily causes client deserialization failures.

**Using stubs to conclude the provider is correct.** Stubs only simulate the declared contract.

**Putting real tokens or personal data into examples.** Generated artifacts can be widely distributed.

**Not inspecting generated tests/stubs.** DSL syntax with inverted matching direction can generate unintended behavior.

**Verifying only mocked controllers.** Real provider business/serialization paths remain unprotected.

## 29. Lab Exercise: Writing Three Response Contracts

Build three interactions for Inventory Service.

### Scenario A: Successful Creation

Request `POST /api/reservations` with valid order, SKU, and quantity. Response requires:

- HTTP status 201.
- `Content-Type: application/json`.
- `Location` with the reservation URI.
- Body containing string `reservationId` and `status: RESERVED`.

Write `createReservation.groovy` using synthetic examples. If ID is dynamically generated, pick an appropriate format matcher. Provider tests must go through the real controller/serializer.

### Scenario B: Invalid Quantity

Same request as A except `quantity: 0`. Response requires:

- HTTP status 400.
- JSON Content-Type.
- Body with `code: INVALID_QUANTITY` and `field: quantity`.
- May include `message`, but do not enforce exact text if the consumer does not use it.

Write a separate interaction `invalidQuantity.groovy`. Consumer tests must assert the client turns the error into domain validation rather than treating it as a server retry.

### Scenario C: Successful Cancellation

Request `DELETE /api/reservations/res-test-801`. Response requires:

- HTTP status 204.
- No response body.
- Client does not attempt to deserialize JSON.

Write `cancelReservation.groovy` and run generated provider tests alongside consumer stub tests. Compare actual responses with the contract, checking no-body cases as well.

### 29.1. Evaluation Criteria

The exercise meets objectives when:

1. Each scenario has explicit request/response and independent fixtures.
2. Different statuses are declared accurately.
3. Needed headers are checked; irrelevant headers are not locked.
4. JSON body preserves field types.
5. Dynamic IDs have appropriate matchers.
6. 204 has no body.
7. Provider verification runs at the real provider boundary.
8. Consumer tests use the real client through the stub.
9. No PII or real credentials included.
10. Generated stubs and provider tests come from the same contract source revision.

## 30. Checklist Before Finalizing an HTTP Response Contract

- [ ] `status` expresses exact HTTP outcome, not just 2xx/4xx groups.
- [ ] Each outcome has its own interaction and proper state setup.
- [ ] `Content-Type` matches the body/representation used by the consumer.
- [ ] Headers `Location`, `ETag`, `Retry-After`, `Cache-Control` are required only when committed.
- [ ] Do not lock infrastructure/random headers outside consumer needs.
- [ ] JSON body has accurate fields, nesting, arrays, and scalar types.
- [ ] `null`, absent fields, and empty bodies are distinguished.
- [ ] Dynamic IDs/timestamps use appropriate matchers rather than unreasonable exact values.
- [ ] Business statuses/error codes use exact matches when consumers depend on them.
- [ ] JSONPath points to exact fields, including nested objects/arrays.
- [ ] Matchers do not mask errors in semantics, units, currency, or cross-field consistency.
- [ ] 201 includes appropriate identifier/Location if promised by the API.
- [ ] 202 expresses incomplete status and tracking direction if needed.
- [ ] 204 declares no body.
- [ ] Errors 400, 404, 409, 429 are tested if handled by consumers.
- [ ] Provider fixtures are independent and repeatable.
- [ ] Generated provider tests call the proper implementation.
- [ ] Generated stubs are called by consumer tests via the real client.
- [ ] Contract source and stub artifact have clear version/provenance.
- [ ] Examples use synthetic data, free of PII or secrets.
- [ ] CI fails clearly when response status/header/body is incorrect.
- [ ] Breaking changes are reviewed with consumer owners before rollout.

**Conclusion:** In Spring Cloud Contract HTTP DSL, the `response` block describes a unified commitment across **status**, **headers**, and **body**. Status determines HTTP branching, headers define media type and client-affecting metadata, and the body protects business data and semantics used by consumers. Combine exact values with right-sized matchers, split scenarios into separate interactions, test both happy paths and error/no-body responses, and run generated provider tests against real implementations. Stubs enable independent consumer development, yet only proper verification and integration evidence prove the provider meets the contract prior to release.
