# Regular Expressions for Paths, Headers, and Bodies

## 1. When does Pact need regular expressions?

An HTTP consumer often calls the same endpoint with many different identifiers and receives values that vary on each request. For example, `order-service` calls `inventory-service` to check SKU stock, receives a trace ID from a header, and reads JSON fields:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json
X-Correlation-Id: req-20261212-001

HTTP/1.1 200 OK
Content-Type: application/json
X-Trace-Id: trace-8F20

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5,
  "warehouseCode": "WH-HN"
}
~~~

The SKU, correlation ID, trace ID, and warehouse code values may change, yet their **format** still needs to follow an agreement. If contract tests hard-code every value, provider verification can fail on harmless changes. If checks are too loose, such as accepting any string, tests miss malformed values that cause consumer failures.

**Regular expressions** (abbreviated as *regex*) help describe valid strings at three common locations:

1. **Path:** actual URI format with a fixed prefix and a varying path parameter segment.
2. **Headers:** values such as `Content-Type`, correlation ID, or trace ID following an agreed pattern.
3. **Body:** **string** fields in JSON with formats such as SKU, error code, warehouse code, or transaction identifier.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, this content serves Pact JVM consumers and provider verification in Java/Spring, as well as passing contracts through Pact Broker into CI/CD. The lesson focuses on **writing matchers that are just strict enough, understanding matcher limits, and reading their impact on both sides**. Regexes do not replace data-type matchers, business-rule checks, or security testing.

## 2. First, distinguish examples, matchers, and assertions

This is the most important distinction when using regex in Pact.

| Concept | Example | Role |
|---|---|---|
| **Example value** | `"SKU-42"` | Concrete value for Mock Server to use in the interaction and for the verifier to use when issuing a matching request |
| **Matching rule** | `^SKU-[0-9]{1,8}$` | Defines the set of values allowed to match, instead of hard-coding a single string |
| **Consumer assertion** | `assertEquals("SKU-42", result.sku())` | Confirms the real client properly read/interpreted the example value returned by the mock |
| **Provider state** | `SKU-42 exists with five units` | Directs the provider side to prepare corresponding test data before verification |
| **Provider business test** | `available=true` when stock is positive | Checks business invariants; does not automatically arise from a regex |

For instance, Pact can generate a sample response `{"sku":"SKU-42"}` accompanied by matcher `^SKU-[0-9]{1,8}$`. The consumer JUnit test sees `SKU-42` and asserts it read that string. When the verifier tests the real provider, `SKU-73` can also satisfy the **matching rule** if other conditions match. The consumer JUnit assertion **does not automatically** force the provider to return exactly `SKU-42`.

Conversely, if the consumer branches on a fixed error code `SKU_NOT_FOUND`, using a matcher that accepts any uppercase string can make the contract too loose. When a fixed value drives behavior, use **exact-value matching**, not regex just to appear "flexible".

## 3. Regex components to know

The following examples use Java-style regex syntax. Regex engines and Pact serialization capabilities can vary across languages/implementations; choose simple, common syntax compatible with Pact JVM and the Pact specification in use.

| Symbol | Meaning | Application Example |
|---|---|---|
| `^` | Start-of-string anchor | `^SKU-` requires starting with `SKU-` |
| `$` | End-of-string anchor | `[0-9]+$` requires ending with digits |
| `[A-Z]` | One ASCII uppercase letter | Warehouse code |
| `[0-9]` | One ASCII digit | Numeric part of SKU |
| `[^/]` | One character other than `/` | A path segment |
| `{2}` | Exactly twice | `[A-Z]{2}` for region code |
| `{1,8}` | One to eight times | Length limit on numeric part |
| `+` | One or more times | `[0-9]+` for non-empty digits |
| `?` | Zero or one time | Optional parameter |
| `(?:...)` | Non-capturing group | Group an alternation or optional section |
| `|` | Alternation (or) | `(?:HN|DN|HCM)` |
| `\\.` in Java string | Literal dot character | Distinguish `.` from "any character" |
| `\\s` in Java string | Whitespace per regex rules | Use carefully with headers |

Example rule for SKUs in the illustrative system:

~~~regex
^SKU-[0-9]{1,8}$
~~~

| Value | Result Under Illustrative Rule | Explanation |
|---|---|---|
| `SKU-42` | Matches | Right prefix, two digits after |
| `SKU-7` | Matches | Has one digit |
| `SKU-00042` | Matches | Regex does not forbid leading zeros |
| `SKU-` | Does not match | Missing numeric part |
| `SKU-ABC` | Does not match | Suffix is not digits |
| `sku-42` | Does not match | Case-sensitive |
| `SKU-123456789` | Does not match | Exceeds eight digits |
| `XSKU-42` | Does not match | Does not start with the right prefix |

This regex is **not a universal standard for every SKU**. If actual identifiers contain letters, underscores, or different lengths, design from real API rules. Do not arbitrarily "normalize" business data to a regex chosen simply because it is easy to write.

### Why anchor both start and end?

With an unanchored pattern `SKU-[0-9]+`, an engine using substring search mode might accept `abc-SKU-42-extra`. To express that the **entire value** must match the format, writing `^...$` makes the intent clear. However, you still must understand whether the library's matcher uses *full match* or *search*, and verify the exact semantics of the Pact version running.

An unescaped `.` means **any character matched by the regex mode**, not a literal dot. A format such as `v1.2` should be written `v1\\.2` in a Java string when a literal dot is needed; in a raw regex block it is `v1\.2`.

## 4. Regex for HTTP paths

Suppose the consumer calls the endpoint:

~~~text
GET /v1/inventory/{sku}
~~~

Parts to distinguish:

- `/v1/inventory/` is a **fixed segment**, and must not be turned into a wildcard.
- `{sku}` is a Spring route template variable; actual requests pass `SKU-42`.
- Query parameters, if present, must be described separately, not merged into the path matcher.
- The `GET` method remains an independent part of the contract, not replaced by regex.

A guiding regex for the entire request path:

~~~regex
^/v1/inventory/SKU-[0-9]{1,8}$
~~~

It accepts `/v1/inventory/SKU-42`, but rejects `/v2/inventory/SKU-42`, `/v1/inventory/SKU-42/details`, or `/v1/inventory/SKU-ABC`.

### Path matchers in Pact JVM

With Pact JVM DSL versions supporting `matchPath(regex, example)`, an illustrative interaction:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact inventoryWithSkuPath(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists and is available")
        .uponReceiving("a lookup by SKU")
        .method("GET")
        .matchPath(
            "^/v1/inventory/SKU-[0-9]{1,8}$",
            "/v1/inventory/SKU-42"
        )
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

This is an **illustrative Pact DSL snippet**, which must be placed in a consumer test class with appropriate Pact JVM/JUnit dependencies and configuration; API names and support must match the Pact version in use. The argument order is **regex** then **example path**. `matchPath` does not mean the provider verifier will randomly generate many SKU values; it uses a concrete sample request to verify the provider.

**Point to consider:** if the consumer **must** call `/v1/inventory/SKU-42` specifically in that interaction, the path matcher above would also accept `/v1/inventory/SKU-43`. When the requirement is a fixed request, use:

~~~java
.path("/v1/inventory/SKU-42")
~~~

Use regex paths when segment value flexibility is an **intentional contract agreement**, not as a workaround for a consumer test sending the wrong SKU.

### Matrix of valid and invalid paths

| Request Path | Rule `^/v1/inventory/SKU-[0-9]{1,8}$` | Notes |
|---|---|---|
| `/v1/inventory/SKU-42` | Matches | Valid example |
| `/v1/inventory/SKU-8` | Matches | Different SKU, same format |
| `/v1/inventory/42` | No | Missing `SKU-` prefix |
| `/v2/inventory/SKU-42` | No | Changed API version |
| `/v1/inventory/SKU-42/` | No | Trailing `/` not in pattern |
| `/v1/inventory/SKU-42/items` | No | Extra segment |
| `/v1/inventory/SKU-ABC` | No | Invalid ID format |

When the consumer calls `GET /v1/inventory/SKU-42?warehouse=WH-HN`, the path matcher applies only to `/v1/inventory/SKU-42`; `warehouse` is a query parameter. If the consumer needs the query, describe it using separate query-matching tools rather than loosening the path regex to accept `?`.

### Should `.*` be used for the entire path?

No:

~~~regex
^/v1/.*$
~~~

This pattern can accept any endpoint under `/v1/`, including a completely different route. A green contract test when the client mistakenly calls `/v1/orders` instead of `/v1/inventory` is a dangerous false signal. Keep fixed segments literal in the regex and allow variation only at the exact variable position.

## 5. Regex for request headers

Headers can carry protocol details, content types, trace identifiers, or middleware data. Choose matchers based on **what the consumer actually sends and what the provider needs to receive**.

For example, the consumer sends:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json
X-Correlation-Id: req-20261212-001
~~~

Suppose the agreement for `X-Correlation-Id` is a string starting with `req-`, followed by an eight-digit date, `-`, and a three-digit sequence number. Regex:

~~~regex
^req-[0-9]{8}-[0-9]{3}$
~~~

A Pact JVM interaction can illustrate a request header matcher:

~~~java
.uponReceiving("a request with correlation id")
.method("GET")
.path("/v1/inventory/SKU-42")
.matchHeader(
    "X-Correlation-Id",
    "^req-[0-9]{8}-[0-9]{3}$",
    "req-20261212-001"
)
.willRespondWith()
~~~

This is a **DSL excerpt** focusing on the header matcher, not a complete Java method. `matchHeader` describes a matcher for the header value; it does not prove the header is processed correctly by tracing systems or provider business logic. If the production client actually generates the correlation ID, the consumer test must call that real client so the Mock Server receives a request with a matching header.

### Content-Type and Accept: controlled flexibility

For JSON responses, the provider may use:

~~~http
Content-Type: application/json
~~~

or, when the agreement allows:

~~~http
Content-Type: application/json; charset=UTF-8
~~~

An illustrative regex for those two forms (ignoring case differences per accepted format convention):

~~~regex
(?i)^application/json(?:\s*;\s*charset=utf-8)?$
~~~

In a **Java string**, backslashes must be escaped:

~~~java
.matchHeader(
    "Content-Type",
    "(?i)^application/json(?:\\s*;\\s*charset=utf-8)?$",
    "application/json"
)
~~~

If this is a **response header matcher**, the snippet goes **after `willRespondWith()`** in Pact DSL; if it is a request header, it goes in the request section. Where the matcher sits determines which side's header is checked at which step.

There is no single `Content-Type` regex right for every service. An API might add other valid parameters, or require `application/problem+json` for error responses. Relax only the exact part the consumer accepts; do not arbitrarily use `^application/.*$` if the client can only decode JSON.

Similarly, `Accept` can contain multiple media types with quality factors (*quality*) and has different syntax from `Content-Type`. If the consumer does not depend on the exact full header string, an overly rigid regex makes tests fragile when the HTTP client changes formatting while still requesting the same content type.

### Header names are not header values

HTTP header names are treated case-insensitively per protocol semantics. Regex matchers in Pact are typically used to **match the value** of a header identified by name; do not write a regex aiming to force the HTTP client to write `Content-Type` with specific casing. Exact behavior regarding multiple header values, whitespace, or comma normalization can vary by client/implementation and should be checked against the version and API agreement.

### Sensitive headers and dynamic data

Do not record real access tokens in pact files. If the consumer sends `Authorization: Bearer ...`, check syntax only when it is a meaningful boundary element, using a non-sensitive dummy token and separating real authentication/authorization tests into appropriate test suites. A regex like `^Bearer .+$` **does not prove** a JWT signature is valid, unexpired, or successfully authenticated by the provider.

For `X-Trace-Id` or `X-Correlation-Id`, use short, length-bounded patterns and harmless examples. If the application uses UUIDs, consider a dedicated UUID matcher if supported by the DSL version; there is no need to hand-craft a complex regex just to accept UUID format.

## 6. Regex for response headers

Request headers sent by the consumer are typically checked in **consumer tests** against the Mock Server. Response headers emitted by the provider are typically checked during **provider verification**.

For example, the provider returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Trace-Id: trace-8F20
~~~

If the consumer relies on `X-Trace-Id` for logging, a specific matcher can be:

~~~java
.willRespondWith()
.status(200)
.matchHeader("Content-Type", "(?i)^application/json$", "application/json")
.matchHeader("X-Trace-Id", "^trace-[A-F0-9]{4}$", "trace-8F20")
~~~

Note that the `trace-[A-F0-9]{4}` pattern is for example purposes only. Real systems may use UUIDs, W3C traceparent, or another format. Do not force the provider to change its trace format to match a contrived test.

If the consumer **does not read** `X-Trace-Id`, it is not necessary to include that header in the Pact. Metadata changes that do not affect the consumer should not become reasons to block provider deployment.

## 7. Regex for string fields in JSON bodies

For JSON, the goal is to **match the value of a specific field**, not apply one giant regex to the raw JSON string.

Example response:

~~~json
{
  "sku": "SKU-42",
  "warehouseCode": "WH-HN",
  "available": true,
  "quantity": 5,
  "requestId": "req-20261212-001"
}
~~~

An illustrative DSL snippet:

~~~java
PactDslJsonBody responseBody = new PactDslJsonBody()
    .stringMatcher("sku", "^SKU-[0-9]{1,8}$", "SKU-42")
    .stringMatcher("warehouseCode", "^WH-[A-Z]{2,3}$", "WH-HN")
    .booleanValue("available", true)
    .integerType("quantity", 5)
    .stringMatcher(
        "requestId",
        "^req-[0-9]{8}-[0-9]{3}$",
        "req-20261212-001"
    );
~~~

Here:

- `stringMatcher` expresses expectations for a **JSON string field** with a defined format.
- `booleanValue` is used when the declared boolean value is needed; do not use regex `^(true|false)$` for a JSON boolean.
- `integerType` is an integer type matcher with example value `5`; do not use regex `^[0-9]+$` for a JSON number.
- If `available=true` is a concrete value the consumer depends on, ensure the matcher/value expectation fits; a matcher checking only boolean type is not enough to protect the "in stock" meaning.

### Why not regex the entire JSON?

These two payloads carry the same JSON data in ways the consumer can use:

~~~json
{"sku":"SKU-42","quantity":5}
~~~

~~~json
{
  "quantity": 5,
  "sku": "SKU-42"
}
~~~

A regex applied to raw JSON text can fail due to field order, newlines, or whitespace, even though the client reads the data properly. Pact matching rules operate on the body structure; use **per-field** matchers. If the real response is plain text, regex on text may have a place; if it is already JSON, use JSON structure.

### Regex for nested bodies and arrays

Example:

~~~json
{
  "item": {
    "sku": "SKU-42",
    "warehouse": {
      "code": "WH-HN"
    }
  },
  "tags": ["fragile", "express"]
}
~~~

Pact JVM DSL allows building nested objects and arrays via corresponding APIs. Attach the SKU matcher to `item.sku` and the warehouse code to `item.warehouse.code`, rather than a regex at the root body. For arrays, clarify **element type, minimum count, and ordering relationships** if the consumer depends on them. A regex checking strings inside elements does not automatically prove the array has at least one element or the right order.

Illustrative intent:

~~~text
$.item.sku              -> ^SKU-[0-9]{1,8}$
$.item.warehouse.code   -> ^WH-[A-Z]{2,3}$
$.tags[*]               -> ^[a-z]{2,20}$
~~~

The `$....` paths here are **JSONPath-style field location descriptions**, not a Pact file you can paste directly into DSL. When writing code, use the exact object/array builders and matching rules supported by your Pact JVM version.

## 8. A complete interaction combining path, headers, and body

The following example brings together the main ideas in a consumer Pact test. It illustrates how the three matcher groups coexist without replacing one another:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact inventoryBySku(PactDslWithProvider builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("sku", "^SKU-[0-9]{1,8}$", "SKU-42")
        .booleanValue("available", true)
        .integerType("quantity", 5)
        .stringMatcher("warehouseCode", "^WH-[A-Z]{2,3}$", "WH-HN");

    return builder
        .given("SKU-42 is available in warehouse WH-HN")
        .uponReceiving("GET inventory by SKU with correlation id")
        .method("GET")
        .matchPath("^/v1/inventory/SKU-[0-9]{1,8}$",
                   "/v1/inventory/SKU-42")
        .matchHeader("Accept", "(?i)^application/json$", "application/json")
        .matchHeader("X-Correlation-Id",
                     "^req-[0-9]{8}-[0-9]{3}$", "req-20261212-001")
        .willRespondWith()
        .status(200)
        .matchHeader("Content-Type",
                     "(?i)^application/json(?:\\s*;\\s*charset=utf-8)?$",
                     "application/json")
        .body(body)
        .toPact();
}
~~~

This is a guiding example for Pact JVM DSL; choose compatible dependencies, imports, JUnit extension, and DSL version when implementing. Do not treat this snippet as runtime proof without tests invoking the client and provider verification configuration.

**On the consumer side**, JUnit must instantiate `order-service`'s client with the Pact Mock Server's base URL and call the real method:

~~~java
@Test
@PactTestFor(pactMethod = "inventoryBySku")
void readsInventoryFromPactMock(MockServer mockServer) {
    InventoryClient client = new InventoryClient(mockServer.getUrl());

    InventoryView view = client.lookup("SKU-42");

    assertAll(
        () -> assertEquals("SKU-42", view.sku()),
        () -> assertEquals(5, view.availableQuantity()),
        () -> assertTrue(view.canOrder())
    );
}
~~~

`InventoryClient` and `InventoryView` are example application classes; this snippet belongs in a test class with the Pact consumer extension and matching request data. The client must actually send `Accept` and `X-Correlation-Id` as declared in the interaction; otherwise the Mock Server will report a request mismatch. Do not add headers to the mock just to make the test green when the real client does not send them.

**On the provider side**, the verifier fetches the pact, prepares the corresponding provider state, and issues the sample request. Response regexes check the format of returned values. Path and request header regexes describe expectations for requests the consumer sends; they are not fuzz tests of every URL/header the provider can accept.

## 9. How matching works differently in consumer tests vs. provider verification

This is a common point of confusion in the Pact workflow:

~~~mermaid
flowchart LR
    A["Consumer test defines Pact interaction"] --> B["Pact Mock Server"]
    C["Real HTTP client sends request"] --> B
    B --> D["Match request path/header/body"]
    B --> E["Return example response"]
    E --> F["Consumer deserializes and JUnit asserts"]
    A --> G["Pact file has examples + matching rules"]
    G --> H["Provider verification"]
    H --> I["Use example request and provider state"]
    I --> J["Match actual response against matchers"]
~~~

| Matched Target | Primary Step | What Does Regex Protect? |
|---|---|---|
| Request path | Consumer test with mock | Client sends a URI with an accepted structure |
| Request header | Consumer test with mock | Client sends header value matching chosen format |
| Request body | Consumer test with mock | Client sends fields with types/formats matching expectations |
| Response header | Provider verification | Real provider returns headers following contract rules |
| Response JSON body | Provider verification | Actual fields have types/formats required by consumer |
| Consumer assertion on sample response | JUnit in consumer test | Client reads mock data properly, not that the real provider returned one exact value |

In Pact, provider verification may need separate rules for requests created from examples/generators. Do not infer that a regex on a request causes the verifier to automatically test **every value** the regex allows. For a concrete SKU, the provider state must seed data matching the example request.

If you need to verify the provider handles the entire domain of valid SKUs, supplement with parameterized/component/property-based tests on the provider side rather than expecting a single regex Pact interaction to do that job.

## 10. Combining regex with type, exact-value, and domain matchers

Regex is not the default choice for every field:

| Data | Preferred Matcher | Why? |
|---|---|---|
| SKU with clear string format | Regex or exact value per need | Has prefix/numeric structure |
| `quantity: 5` | Integer matcher and/or exact value | JSON number, not string |
| `available: true` | Boolean type or exact true per business branch | Do not use regex on booleans |
| `currency: "USD"` | Exact value if consumer accepts USD only | `^[A-Z]{3}$` permits other currencies and can cause currency errors |
| `error.code: "SKU_NOT_FOUND"` | Exact value when consumer branches on code | Broad regex misses error renames |
| `requestId` | Bounded regex or format matcher | Value varies, structure matters |
| Email | Matcher/validation fitting accepted domain | A simple regex does not describe the full email standard |
| UUID | Dedicated UUID matcher if available | Avoid unnecessarily writing complex regexes |
| Timestamp | Date/time matcher if available | Regex checks form only, does not prove valid time |
| Decimal money string | Format regex **and** business-rule tests | Regex does not check arithmetic, currency, or rounding |

### Money example

Suppose an API returns:

~~~json
{"amount":"19.99","currency":"USD"}
~~~

If amount must be a non-negative decimal string with **exactly two fractional digits**, one can use:

~~~regex
^(0|[1-9][0-9]*)\.[0-9]{2}$
~~~

In a Java string:

~~~java
.stringMatcher(
    "amount",
    "^(0|[1-9][0-9]*)\\.[0-9]{2}$",
    "19.99"
)
~~~

This regex does not verify whether amount is below a maximum limit, whether currency is actually USD, or whether total calculation is accurate. If the agreement requires `amount=19.99` in a fixed provider state, matching format alone is still too loose. For currencies with different scales, do not hard-code two digits across every API either.

## 11. Escaping regex across Java, JSON, and YAML

A regex may pass through multiple layers of representation:

1. **Actual regex** is the matching intent, e.g., literal dot `\.`.
2. **Java source string** must escape backslashes as `"\\."`.
3. **Pact JSON artifact** must escape backslashes per JSON syntax; when inspecting the generated file, the string may look like `"\\."`.
4. **YAML** has quoting rules different from JSON/Java; specifically, backslashes in double-quoted scalars may need escaping. For literal or single-quoted YAML, understand the rules of YAML and the specific DSL.

Example validating date format `2026-12-12`:

~~~text
Regex (text):        ^[0-9]{4}-[0-9]{2}-[0-9]{2}$
Java string:         "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
Example value:       "2026-12-12"
~~~

This pattern avoids needing backslashes. If using `\d` in a regex, Java strings typically require `"\\d"`. `\d` can also carry Unicode differences across engines/configurations, so `[0-9]` is clearer when the contract allows only ASCII digits.

### Regex does not validate calendar dates

`^[0-9]{4}-[0-9]{2}-[0-9]{2}$` also matches `2026-99-99`. If the provider promises a valid ISO 8601 timestamp, use proper types, time-parsing libraries, and dedicated date/time matchers. Regex is only a **surface syntax filter**, not complete business validation.

## 12. Trade-offs between overly strict and overly loose regexes

### Too loose: fails to detect breaking changes

~~~regex
.*
~~~

This pattern can accept empty strings, error strings, or different formats. Using `.*` for `error.code` or `sku` can let the provider make major interface changes while verification stays green.

Instead, define the format based on consumer needs:

~~~regex
^SKU-[0-9]{1,8}$
~~~

For an error code where the consumer expects one exact value, exact match is better:

~~~text
SKU_NOT_FOUND
~~~

### Too strict: blocks compatible changes

Suppose the client accepts JSON with `Content-Type: application/json` or `application/json; charset=UTF-8`. If the contract fixes the exact string `application/json`, a provider adding a valid charset can break verification even though the consumer still parses it fine. In that case, a matcher with an optional charset is more resilient.

Similarly, if an ID can be 1 to 12 digits according to the official API yet the regex caps it at 8, tests will block valid future cases. Do not design regexes from sample data alone; identify the **agreed domain**.

### Table of signs a matcher should be fixed

| Sign | Risk | How to Fix |
|---|---|---|
| `.*` at start or middle of a fixed path | Accepts unrelated routes | Keep literal prefix/segment |
| `.+` for error codes | Accepts any error | Use exact value or specific enum |
| Fixed exact timestamp in response | Red tests due to dynamic data | Use appropriate format/type matcher |
| Regex for a JSON integer | Ambiguity between string and number | Use integer matcher |
| Header regex accepts only one charset spelling while client accepts several | Brittle tests | Clarify media-type agreement and write matching matcher |
| Regex accepts empty string for required ID | Can allow invalid ID | Use quantifier requiring at least one character |
| Long pattern with nested groups and backtracking | Hard to understand, slowdown risk | Simplify, bound lengths, avoid dangerous nested repetition |

## 13. Regex performance and safety

Regex matchers can run on data from varied responses or requests. Certain expressions with complex backtracking can consume large amounts of time on long non-matching strings, for example nested repetitions such as:

~~~regex
^(a+)+$
~~~

On a long input like `aaaa...ab`, some backtracking engines can take massive time. Although contract tests usually run on controlled data, keeping regexes simple remains important for test stability and avoids setting bad examples that get copied into production validation.

Useful principles:

- Anchor match positions and bound lengths when the API has real limits.
- Use specific character classes instead of `.*` or `.+` when the structure is known.
- Avoid nested repetition groups that have multiple equivalent ways to match.
- Do not use complex regexes in place of JSON, URL, date/time, or currency parsers.
- Do not put sensitive data into regex examples or pact files.
- When an expression is non-trivial, specify several valid and invalid values so maintainers understand the exact condition.

A maintainable contract regex is usually better than a "clever" expression whose allowed inputs nobody can easily tell.

## 14. Verifying requests, responses, and consumer behavior together

Suppose a learner builds a Spring client calling:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json
X-Correlation-Id: req-20261212-001
~~~

The system expects the response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

A complete consumer contract test needs to:

1. Use Pact DSL to describe the request method/path/headers and response status/headers/body.
2. Choose regex matchers for dynamic strings that genuinely have an agreed format.
3. Call the **real HTTP client** against the Pact Mock Server to verify the request is built properly.
4. Assert the DTO/domain result the client reads, such as SKU, quantity, and orderability.
5. Generate the pact and let provider verification check the real response using the contract's matching rules.

### Schema change failure example

The provider changes the response from:

~~~json
{"sku":"SKU-42","available":true,"quantity":5}
~~~

to:

~~~json
{"productId":"SKU-42","available":true,"quantity":5}
~~~

If the consumer still depends on `sku`, this is an interface change worth catching. A regex on the **value** of `sku` does not allow the provider to drop `sku` and replace it with a new name. A matcher placed at the exact body field location and checking required fields catches this change. If Pact only checked "body is any JSON", the bug could slip through.

### Format change failure example

The provider keeps the name `sku` but returns:

~~~json
{"sku":"S-42","available":true,"quantity":5}
~~~

If the agreed SKU format is `SKU-[0-9]+`, the regex will catch it. If the consumer does not care about the prefix and merely treats SKU as a non-empty string, enforcing `SKU-` in Pact may be unnecessary. **Regex strictness must derive from consumer behavior**, not the test author's preference.

## 15. Provider state, versions, and CI/CD when using regex

An interaction with path regex `^/v1/inventory/SKU-[0-9]{1,8}$` still needs a **concrete example value** for provider verification, such as `/v1/inventory/SKU-42`. Provider state "SKU-42 exists and has 5 units" must create matching data in an isolated test database.

If the state prepares only SKU-42, that **does not** prove the provider supports SKU-7, SKU-99, or every SKU matching the regex. Those cases belong in component/integration tests, or multiple interactions if the consumer genuinely has distinct handling branches.

A Pact Broker workflow in CI/CD may look like:

~~~mermaid
flowchart TD
    A["Consumer test with path/header/body matchers"] --> B["Generate pact file"]
    B --> C["Publish pact + consumer version/branch"]
    C --> D["Provider fetches relevant contracts"]
    D --> E["Prepare state for example request"]
    E --> F["Provider verification against real Spring API"]
    F --> G{"Response satisfies matchers?"}
    G -->|No| H["Report field/header/interaction mismatch"]
    G -->|Yes| I["Publish verification + provider version"]
    I --> J["Evaluate version compatibility before deploy"]
~~~

**Changing a matching rule changes contract content.** When the consumer loosens a regex to accept a new format or tightens a regex to require stricter rules, a new pact must be generated from consumer tests and tagged with the consumer version. The provider must verify that contract through the release workflow. Do not hand-edit Pact JSON in the Broker to turn tests green.

Pact Broker helps store contracts and verifications by version; it does not automatically decide which regex is correct for business logic. Deciding whether a matcher should be broad or narrow remains the responsibility of the teams owning the interface.

## 16. Relation to Spring Cloud Contract

Spring Cloud Contract also has matcher mechanisms in its contract DSL to describe requests/responses and generate provider tests or consumer stubs. Capabilities for specifying regex on fields/paths/headers depend on DSL syntax and tool version; do not copy Pact JVM method chains directly into Spring Cloud Contract.

Despite different organization, both tools share the requirements:

- Having valid **examples** to generate responses/stubs and set up test conditions.
- Having **matching rules** that express the real public interface.
- Having **consumer tests** invoking the real client to protect request construction and response reading.
- Having **provider tests/verification** checking the real implementation satisfies the contract.
- Having **version management** to detect integration-breaking changes before release.

If the provider generates stubs from a contract yet the consumer does not assert parsed data, having the right regex still will not guarantee the client handles valid responses. Matchers are only one layer in a testing strategy.

## 17. Exercise: designing the three matcher groups

Given `shipping-service`'s API used by `order-service`:

~~~http
GET /v1/shipments/SHP-20261212-007 HTTP/1.1
Accept: application/json
X-Correlation-Id: req-20261212-001

HTTP/1.1 200 OK
Content-Type: application/json
X-Trace-Id: trace-8F20

{
  "shipmentId": "SHP-20261212-007",
  "status": "IN_TRANSIT",
  "trackingCode": "TRK-987654",
  "estimatedDeliveryDate": "2026-12-15"
}
~~~

Assume per the illustrative API:

- Shipment ID must be `SHP-` + eight-digit date + `-` + three digits.
- Tracking code is `TRK-` + six digits.
- `status` accepts only `IN_TRANSIT`, `DELIVERED`, or `CANCELLED`, and the consumer branches on each value.
- Correlation ID and trace ID follow the example formats.
- Estimated delivery date must be a valid calendar date in `yyyy-MM-dd`.

Tasks:

1. Write a regex for path `/v1/shipments/{shipmentId}`, keeping the prefix fixed and bounding the ID components precisely.
2. Write matchers for `X-Correlation-Id` on the request and `X-Trace-Id` on the response.
3. Write `stringMatcher` for `trackingCode` and explain why the estimated date needs additional date-parsing checks rather than just regex `[0-9]{4}-[0-9]{2}-[0-9]{2}`.
4. Decide whether `status` should use exact match or an enum-set regex; justify the choice using consumer handling branches.
5. Provide a Pact interaction with concrete example values and a reproducible provider state.
6. List three bugs an overly loose regex could miss and two valid changes an overly strict regex could mistakenly block.
7. Point out the consumer assertions on the DTO/shipment status and the corresponding provider verification step.

Some starter patterns (not a substitute for confirming the real agreement):

~~~regex
^/v1/shipments/SHP-[0-9]{8}-[0-9]{3}$
^TRK-[0-9]{6}$
^req-[0-9]{8}-[0-9]{3}$
^trace-[A-F0-9]{4}$
~~~

For `status`, if a fixed interaction means "in transit", exact `IN_TRANSIT` usually protects behavior better than a regex allowing all three statuses. If the consumer handles all three branches, create separate interactions with corresponding provider states and assertions instead of lumping them into one matcher and claiming all three behaviors are covered.

## 18. Checklist and conclusion

Before adding a regex matcher to Pact:

- [ ] Clearly identify whether the string belongs to **path**, **request header**, **response header**, or **JSON field**.
- [ ] Write at least one **valid example** and explain why it is valid.
- [ ] Determine the value domain from the API agreement; do not infer solely from an example.
- [ ] Keep fixed path segments literal; do not use wildcards that mask endpoint changes.
- [ ] Use type matchers for JSON numbers/booleans instead of turning them into string regexes.
- [ ] Use regex only for varying strings whose format truly matters to the consumer.
- [ ] Keep exact match for error codes, currencies, or specific statuses the consumer branches on.
- [ ] Check escaping across regex, Java strings, and artifacts if `\` characters appear.
- [ ] Avoid overly broad patterns, complex nested repetitions, and arbitrary length caps.
- [ ] Consumer tests invoke the **real client** against Pact Mock Server and assert the read data.
- [ ] Provider state prepares the exact data matching the example request.
- [ ] Provider verification runs and is version-tagged in CI/CD when using Pact Broker.
- [ ] Do not assume a single interaction with regex automatically tests every matching path/value.

**Remember:** regex is a tool for protecting the **format of varying strings**, not an "accept anything" mechanism or a replacement for business logic testing. When properly designed for paths, headers, and JSON bodies, matchers keep Pact both flexible toward valid data and strict enough to catch compatibility-breaking changes between consumer and provider. Most importantly, always distinguish the **example used during tests**, the **matching rules recorded in the pact**, and the **client behavior asserted by JUnit**.
