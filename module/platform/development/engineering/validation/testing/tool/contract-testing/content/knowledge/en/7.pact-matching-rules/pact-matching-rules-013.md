# Reading Matching Errors to Adjust Contracts with Justification

In contract testing, a failure line like *expected string but received number* can lead to two very different fixes. If the consumer truly needs a string, the provider changed the interface and must be fixed or migrated on a plan. If the consumer just needs a number while Pact accidentally locked an example value, the right fix may be adjusting a **matching rule**. Without reading the meaning of an error, developers easily "turn tests green" by deleting assertions, swapping in overly broad matchers, or rewriting the Pact to match the latest response—accidentally letting a **breaking change** slip through.

This lesson belongs to the **Pact Matching Rules** chapter of the Java/Spring contract testing module. The goal is practicing how to read mismatch messages in **Pact consumer tests** and **Pact provider verification**, trace from logs to HTTP requests/responses and JSONPaths, identify root causes, evaluate consumer needs, and adjust the right one of four places: **consumer code, provider implementation, fixture/provider state, or contract**. Examples use Pact JVM, JUnit 5, Spring Boot, Pact Broker, and connect with Spring Cloud Contract in CI/CD.

## 1. First know where the test is failing

A Pact workflow typically has two primary checks:

1. **Consumer contract test:** Pact starts a mock server from consumer-described interactions; the consumer's HTTP client calls the mock; the framework verifies the request matches and returns sample responses for the consumer test to read.
2. **Provider verification:** the verifier executes published interactions against the real provider application after preparing provider states; it compares actual responses against expectations in the Pact.

The same word "mismatch" leads to different reasoning on each side.

| Where Failure Appears | What Is Actually Being Matched | What Team Should Investigate First |
|---|---|---|
| Consumer Pact test, mock server reports unexpected request | Request **sent by consumer code** vs. declared request | HTTP client, method/path/query/headers/body, and mock URL |
| Consumer test receives mock response yet assertion fails | How consumer **decodes/handles** declared response | DTO, JSON mapper, business logic, or test expectations |
| Provider verification, status/header/body mismatch | Response of **real provider** vs. consumer Pact | Provider implementation, state fixture, serializer, and contract |
| Provider verification fails to set up provider state | `given` condition was not prepared properly | `@State` handler, test database, external dependencies |
| Broker/CI cannot find Pact or verification | Version, selector, publish, or environment metadata | Pipeline/participant identity, not JSON matchers first |
| SCC generated provider test or Stub Runner fails | **Spring Cloud Contract** contract DSL/test/stub | DSL matchers, generated assertions, stub version |

**Principle:** consumer mock logs do not prove the real provider is broken, and provider verification failure does not automatically prove consumer tests were written wrong. Identify the test stage, pact file/version, and participants before changing matchers.

### 1.1. A running interaction used throughout the lesson

Suppose `checkout-service` needs to fetch an order from `orders-api`:

```http
GET /orders/ord-42 HTTP/1.1
Accept: application/json
```

Response used by checkout:

```json
{
  "id": "ord-42",
  "status": "CONFIRMED",
  "total": {
    "amount": 199.50,
    "currency": "VND"
  },
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
```

Checkout uses `id` to bind to transaction state, `status` to decide whether to permit payment, `total.amount` and `total.currency` to display money, and `items` to calculate quantities. In a valuable contract, these fields are described with the right types and business conditions. Example data `ord-42` and `SKU-1` do not necessarily have to stay fixed across every environment.

## 2. Anatomy of a mismatch message

A report can be broken into the following parts. Exact formatting depends on Pact JVM version, Pact specification, test runner, and reporter; the snippet below is **illustrative**, not verbatim output for every version:

```text
Verification failed for interaction:
  "checkout retrieves a confirmed order"
Provider state:
  "order ord-42 is confirmed"

Request: GET /orders/ord-42
Response mismatch at: $.body.total.amount

Expected: a number
Actual:   "199.50" (string)
Rule:     match by type (number)
```

Read in order:

1. **Interaction description** — which business scenario is failing?
2. **Provider state** — did the provider prepare the right data for that scenario?
3. **Direction** — is request or response being matched, in the consumer mock or provider verifier?
4. **Location** — status, header, query, body, or a specific JSONPath like `$.body.total.amount`?
5. **Expected** — what does the matcher require: exact value, data type, regex, element count, or presence?
6. **Actual** — what did the real application send/return?
7. **Rule** — which matching rule applied; is a default rule running instead of a specialized matcher?

In the example above, the provider returned `"199.50"` **with quotes**, i.e., a JSON string; the matcher requires a JSON number. This is a **type mismatch**, not just a content discrepancy. Do not switch `decimalType` to `stringType` before knowing whether the consumer parses strings as money and what type the API actually commits to.

### 2.1. JSONPath and location names in logs

Common illustrative locations:

| Illustrative Location | Meaning |
|---|---|
| `$.body.id` | `id` property of JSON response/request body |
| `$.body.total.amount` | Nested field inside `total` object |
| `$.body.items[0].sku` | Field of the first array element |
| `$.headers.Content-Type` | Response/request header; actual syntax may vary |
| `$.status` | HTTP status code, e.g., 200 vs. 404 |
| `$.query.page` | Query parameter, if reporter uses this path style |
| `$.body` | Entire body failed to parse or match as expected |

`$` is the root in JSONPath-style path notation. Some reporters print `$.total.amount` or `body: $.total.amount` instead of `$.body.total.amount`. Display format does not alter investigation steps: find **which data location** is governed by which matching rule, then inspect the actual value at that location.

## 3. Six core mismatch types to distinguish

| Type | Example | Nature | Question to Answer |
|---|---|---|---|
| **Presence / missing key** | Missing `total.currency` | Required field or object is absent | Is the field truly required by the consumer? |
| **Type mismatch** | Number `199.50` became string `"199.50"` | Wrong JSON type | Which type did the API and DTO commit to? |
| **Value mismatch** | `status` changed from `CONFIRMED` to `CANCELLED` | Wrong exact value or business enum | Does the fixed value carry business meaning? |
| **Pattern mismatch** | `id` fails regex | Wrong format | Is the regex protecting real format or locking sample data? |
| **Collection mismatch** | `items` is an object instead of array, or wrong length | Wrong structure/element count | Which array size rules does the consumer need? |
| **Protocol mismatch** | 200 vs. 404, wrong `Content-Type`, wrong method/path/query | HTTP contract mismatch | Was the request right? Was the test state appropriate? |

There is also **matcher configuration mismatch**: a rule was defined at the wrong path, overridden, or not applied as the author thought. For example, a team uses `stringValue("id", "ord-42")` and wonders why a provider returning `ord-43` fails. Here the matcher requires **equality**, not "any string".

### 3.1. Missing, null, empty, and extra keys are not the same

The following JSON payloads carry distinct meanings:

```json
{}
```

```json
{"total": null}
```

```json
{"total": {}}
```

```json
{"total": {"currency": ""}}
```

```json
{"total": {"currency": "VND", "description": "Vietnamese dong"}}
```

If the contract requires `total.currency` to be a string, then a completely missing field, `total=null`, and `total={}` fail to satisfy that path. An empty string has string type yet may fail business rules. `description` is an **extra field**: in standard Pact response matching, extra keys absent from expectations are usually tolerated if required keys match; yet client deserializers may still be configured to reject unknown properties.

Never fix a "missing field" mismatch by deleting that field from the Pact unless you confirm the consumer works properly when the field is absent and have tests for that behavior.

## 4. A justified diagnostic workflow

When a test fails, follow an investigation chain before changing code:

```mermaid
flowchart TD
    A["Observe mismatch and identify CI run"] --> B{"Where did it fail?"}
    B -->|Consumer mock| C["Compare client request with Pact; check client decoding"]
    B -->|Provider verification| D["Check state, request sent by verifier, and provider response"]
    B -->|Broker/CI| E["Check participant/version/selector/publish"]
    C --> F["Identify path, rule, expected, actual"]
    D --> F
    F --> G{"Does contract reflect consumer needs?"}
    G -->|No| H["Adjust Pact and consumer test, re-express real needs"]
    G -->|Yes| I{"Is provider state deterministic?"}
    I -->|No| J["Fix fixture/handler data and rerun"]
    I -->|Yes| K["Fix provider or prepare compatible migration"]
    H --> L["Run consumer test then provider verification"]
    J --> L
    K --> L
    L --> M["Publish new evidence under exact versions"]
```

You can record findings in a short template:

```text
Interaction: checkout retrieves a confirmed order
Stage: provider verification
Expected path: $.body.total.amount
Matching rule: number type
Actual: string "199.50"
Provider state: order ord-42 is confirmed
Consumer dependency: amount is read into BigDecimal
API agreement: amount is a JSON number
Root cause: serializer switched to string
Decision: fix serialization; do not loosen matcher
Regression: verify both old and new Pacts on provider build
```

This short record establishes a **justification** for contract adjustment decisions, sparing reviewers from guessing why a matcher changed.

## 5. Reading consumer test failures: request mismatches mock server

Consider a Pact consumer test:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class CheckoutOrderPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact confirmedOrder(PactDslWithProvider builder) {
        return builder
            .given("order ord-42 is confirmed")
            .uponReceiving("checkout retrieves a confirmed order")
                .method("GET")
                .path("/orders/ord-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("id", "ord-42")
                    .stringValue("status", "CONFIRMED")
                    .object("total")
                        .decimalType("amount", 199.50)
                        .stringValue("currency", "VND")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "confirmedOrder")
    void canReadConfirmedOrder(MockServer server) {
        OrdersClient client = new OrdersClient(server.getUrl());
        OrderDetails order = client.fetch("ord-42");
        assertEquals("CONFIRMED", order.status());
    }
}
```

This is illustrative Pact JVM JUnit 5 code; imports, `OrdersClient`, and DTOs belong to the specific project.

### 5.1. Wrong method or path

Suppose the client emits:

```http
GET /order/ord-42 HTTP/1.1
Accept: application/json
```

The Pact mock is expecting `GET /orders/ord-42`, so this is a **request mismatch**. The first adjustment is normally fixing the client URI. Only change `.path("/order/ord-42")` in Pact if that is genuinely a new agreed API the provider will support. Changing Pact to match a buggy client request just to pass tests destroys interface protection.

### 5.2. Wrong query or encoding

Pact expects:

```text
GET /orders?status=CONFIRMED&page=0&size=20
```

Yet the client sends `page=1` or omits `status`. Check:

- Is the endpoint zero-indexed or one-indexed for pages?
- Is the client using a URI builder or hand-concatenating query strings?
- Are optional parameters sent as empty strings?
- Are timestamps, commas, or spaces URL-encoded properly?
- Did a matcher accidentally compare the query as a raw string instead of component parameters supported by the tool?

Do not assume query parameter print order in logs always carries business meaning: in many cases queries are evaluated by name/value, though repeated parameters or multi-key sorting can depend on order and tooling. Inspect parsed requests and actual matchers of your Pact JVM version.

### 5.3. Wrong headers

If Pact declares:

```text
Accept: application/json
```

and the client omits that header, the mismatch can be valid. Conversely, avoid locking dynamic headers such as `User-Agent`, `Date`, trace IDs, or Authorization tokens into Pact unless they are interface conditions the consumer genuinely requires.

HTTP header names are case-insensitive per protocol; if logs show `Content-Type` vs. `content-type`, check matchers/reporting before concluding the provider is wrong. Header values can carry parameters, e.g., `application/json;charset=UTF-8`, making an equality expectation `application/json` too strict. Relax the matcher only if the contract permits media types with charsets or corresponding parameters.

### 5.4. Request body differs from expected body

For example, the contract describes:

```json
{"sku": "SKU-1", "quantity": 2}
```

The client sends:

```json
{"sku": "SKU-1", "quantity": "2"}
```

This is a **number vs. string** difference on the **request**. If the provider requires a number, fix client serialization; do not change the contract to string just because client code has a bug. Distinguish request and response rules: Pact typically applies different extra-key matching policies between requests and responses; do not assume response extra-key tolerance applies identically to requests.

## 6. Reading provider verification failures: response mismatches Pact

During provider verification, the Pact verifier sends the real request to the Spring Boot provider in the declared state, for instance:

```text
Interaction: checkout retrieves a confirmed order
Provider state: order ord-42 is confirmed
HTTP: GET /orders/ord-42
Expected status: 200
Actual status: 404
```

An easy reflex is changing Pact to `404` because the provider returned 404. Yet under state "order ... is confirmed", a 404 response can come from:

- `@State` handler failed to create the order.
- Test connected to the wrong database/schema.
- Order was created yet `GET` ran in another transaction before data was visible.
- Provider route or ID mapping bug.
- Request targeted the wrong port/base URL.
- Provider genuinely removed the endpoint.

Check **state and target first**, then evaluate whether the contract is wrong.

### 6.1. Provider state example in Spring

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Provider("orders-api")
@PactBroker
class OrdersProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository orders;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ord-42 is confirmed")
    void confirmedOrder() {
        // Operate only on an isolated test database.
        orders.deleteAll();
        orders.save(orderFixture(
            "ord-42", "CONFIRMED", "199.50", "VND"
        ));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a skeleton; define `orderFixture`, repository/entity, broker configuration, and corresponding dependencies. When the verifier returns 404, check whether data from `@State` is actually visible when the endpoint runs. If automatic transaction rollback runs on the test thread while the HTTP server runs on another thread/transaction, data may not yet be committed; inspect seeding/cleanup and isolation strategies.

**Key conclusion:** a response mismatch can be a **verification environment bug** rather than a breaking change or wrong matcher.

## 7. Distinguishing equality, type, regex, and other matchers

Teams very commonly confuse **example values** with **required conditions**. Pact DSL has many matchers, and how they are stored in Pact JSON depends on specification version.

| Intent | Pact DSL Matcher / Illustration | A Valid Mismatch |
|---|---|---|
| Must equal exact status value | `stringValue("status", "CONFIRMED")` | Provider returns `CANCELLED` |
| Must be any string | `stringType("id", "ord-42")` | Provider returns number instead of string |
| Must be decimal number | `decimalType("amount", 199.50)` | Provider returns string `"199.50"` |
| Must be integer | `integerType("quantity", 2)` | Provider returns text or incompatible type |
| Must match specific format | `stringMatcher("id", "ord-[0-9]+", "ord-42")` | Provider returns `order-42` |
| Must be array with template items | Matchers like `eachLike`/`minArrayLike` per DSL | An item has wrong shape or invalid element count |

Exact API names and matcher options must be checked against your pinned Pact JVM version. The table explains only the **intent** of the matching kinds.

### 7.1. When should equality be replaced with a type matcher?

Suppose the consumer only needs `id` as a string for display/reference storage; real IDs vary across environments. Currently Pact locks:

```java
.stringValue("id", "ord-42")
```

The provider state creates `ord-99` and the verifier reports expected `ord-42`, actual `ord-99`. The right decision depends on the case:

- If the scenario **targets specifically** order `ord-42` and the client calls `GET /orders/ord-42`, returning `ord-99` is a business bug. **Keep equality**, fix the fixture or provider.
- If the endpoint is `GET /orders/current` returning an environment-dependent ID, and the consumer only needs a string rather than `ord-42`, then **switching to `stringType`** can be sensible.
- If the ID has an API-committed structure, consider a specific regex rather than any string.

**Do not loosen a matcher solely because test data is hard to fix**; first examine whether data ought to be deterministic in the provider state.

### 7.2. When should exact values be locked?

`status` determines payment rules: the consumer accepts only `CONFIRMED`. If Pact uses `stringType("status", "CONFIRMED")`, the verifier can accept `CANCELLED` because it is still a string. An important business mismatch slips past.

When an interaction is named "checkout retrieves a confirmed order", use the **exact value `CONFIRMED`**. For multi-state enums, create separate interactions for each branch the client handles rather than loosening one matcher to cover all states.

### 7.3. Overly broad vs. overly narrow regexes

Suppose IDs follow pattern `ord-<digits>`. Conceptual regex:

```text
^ord-[0-9]+$
```

- `.*` accepts empty strings and values outside the desired ID format; too loose if format genuinely matters.
- `^ord-[0-9]{2}$` accepts only two digits; too strict if IDs can grow longer.
- `^ord-[0-9]+$` expresses the exact requirement "prefix `ord-` and at least one digit" in the example.

Note that regexes may be evaluated under the library's matching mode; do not assume all engines treat `^` and `$` anchors identically. If IDs also allow UUIDs or other formats, agree on the real schema before editing the pattern.

## 8. Array mismatches: length, element shape, and order

A list response:

```json
{
  "items": [
    {"sku": "SKU-1", "quantity": 2},
    {"sku": "SKU-2", "quantity": 1}
  ]
}
```

There are at least four distinct matching dimensions:

1. `items` must be an **array**, not an object or string.
2. Each element must have required fields/types (e.g., `sku` string, `quantity` integer).
3. Element count has rules: exact one, at least one, empty allowed, or unbounded.
4. Whether ordering carries business meaning.

If the contract uses a two-element sample body **without array-length matchers**, the verifier may compare positionally and size-strictly beyond what is wanted. Conversely, using an `eachLike` matcher can permit other element counts when the consumer truly requires a page of two items.

### 8.1. Illustrative mismatch message

```text
Mismatch at $.body.items
Expected: array with at least 1 item
Actual: []
Rule: minimum size = 1
```

Determine:

- Can the consumer tolerate an empty cart?
- Does the interaction describe an order "with at least one line" or "possibly empty"?
- Did the provider state create an item?
- Did the API change filtering or pagination causing an empty page?

If the mock scenario needs an item for checkout to compute totals, do not remove `min 1` because of a broken fixture; fix the state. If the consumer supports empty carts, create an explicit scenario for empty responses and test the corresponding consumer branch.

### 8.2. Extra field inside item vs. extra item in array

In Pact response matching, the provider adding a field to an item object may be accepted when the contract does not depend on it. Yet **adding a new element to an array** is a cardinality change subject to different matchers/logic. If the consumer relies on order, test the relationship between request `sort` and response order, not just item types.

A common pattern for listing APIs is using matchers for **each item's** shape, alongside separate tests with fixed fixtures verifying **filtering/sorting semantics**. No single array matcher replaces all business tests.

## 9. Finding the actual matching rule in the pact file

When seeing a mismatch, do not look only at the raw example response in test code. Pact JSON can contain `matchingRules` (and `generators`) in interaction metadata. **Condensed illustrative example**, not a fixed layout for every specification:

```json
{
  "consumer": {"name": "checkout-service"},
  "provider": {"name": "orders-api"},
  "interactions": [
    {
      "description": "checkout retrieves a confirmed order",
      "request": {
        "method": "GET",
        "path": "/orders/ord-42"
      },
      "response": {
        "status": 200,
        "body": {
          "id": "ord-42",
          "status": "CONFIRMED",
          "total": {
            "amount": 199.50,
            "currency": "VND"
          }
        },
        "matchingRules": {
          "body": {
            "$.id": {"matchers": [{"match": "type"}]},
            "$.total.amount": {
              "matchers": [{"match": "number"}]
            }
          }
        }
      }
    }
  ]
}
```

Read them together:

- **Expected example**: `"id": "ord-42"` or `"amount": 199.50`.
- **Applied rules**: `id` type matcher; `amount` number matcher.
- **Default when no rule exists**: usually equality/structural comparison under Pact rules for that context/specification.
- **Paths**: may differ in Pact V3/V4 or reporters; do not hand-edit raw files just to force the verifier.

Across Pact versions, more specific path matchers can take precedence over broader matchers; combining rules (AND/OR) can also matter. Hence **always check the actual matcher applied by the verifier** instead of guessing from a single DSL method in source code.

### 9.1. Mismatch due to matcher placed on wrong path

For instance, a developer thinks `stringType("currency", "VND")` applies to `$.total.currency` while actually writing it on the root object after `closeObject()`; the Pact file gets a matcher on `$.currency` instead of `$.total.currency`. When the provider returns the right `total.currency`, the verifier may report missing `currency` at root or strange mismatches.

The fix is returning to the Pact DSL, checking `object("total")`/`closeObject()` pairs, and regenerating the pact via consumer tests. **Do not edit JSON output directly**, as the next test run overwrites it and the contract source remains broken.

## 10. Headers, status, content type, and body must not be conflated

A `Content-Type` error can relate to contract matchers or serialization, not necessarily bad JSON. Example:

```text
Expected:
  status: 200
  Content-Type: application/json

Actual:
  status: 200
  Content-Type: text/plain
  body: {"id":"ord-42"}
```

The body looks like JSON yet the provider claims text/plain. Spring `RestClient`/`WebClient` clients pick decoders by media type; wrong `Content-Type` can break the client. If the interface requires JSON, fix the provider header or message converter configuration.

Another example:

```text
Expected status: 200
Actual status: 404
Body: {"code":"ORDER_NOT_FOUND"}
```

Do not change the status expectation to 404 if the interaction says "order ord-42 is confirmed". This may be a data-seeding or routing bug; trace provider state first.

When the provider returns 500, check application logs and dependency/test setup; the status mismatch is just a **symptom** of an internal error. When a response returns 204, expecting a JSON body can violate the contract; identify the exact business branch used by the consumer.

### 10.1. Null body vs. JSON null

An HTTP response **with no body** differs from a body containing the JSON text `null`, and differs from `{}`. If the contract expects a JSON object while the provider returns an empty body, causes can include:

- Controller returning `ResponseEntity<Void>` or 204.
- Serializer mishandling a null DTO.
- Exception handler returning an empty-body response.
- Content negotiation selecting the wrong representation.
- Provider fixture failing to create data to serialize.

Do not attach a "nullable" matcher mechanically if the client cannot handle null.

## 11. Decision table: where should the fix go?

Every mismatch decision must rest on the **agreed API contract** and **consumer needs**.

| Observation | Investigation Confirmation | Where Is the Fix Usually Appropriate? | What to Avoid |
|---|---|---|---|
| Consumer sends wrong path, mock rejects | Published path and client code differ | **Consumer client** | Editing Pact to match buggy path |
| Consumer fails reading JSON with extra field | DTO/Jackson rejects unknown properties | **Consumer deserialization** or API policy | Forcing provider never to add fields needlessly |
| Provider returns string instead of number | Contract and DTO require number | **Provider serializer/API** | Relaxing `decimalType` to string |
| Pact locks incidental UUID while consumer needs only string | No dependency on concrete value | **Pact matcher** | Locking production-specific fixtures |
| `status` has wrong business enum | Consumer branches on status | **Provider/fixture** | Using `stringType` to accept any status |
| Provider state fails to create order | Test DB missing/uncommitted transaction | **Test fixture/`@State`** | Changing expected 200 to 404 |
| Empty array when interaction requires items | Fixture lacks items | **Fixture/provider** | Removing min-size constraint |
| Empty array is valid case consumer handles | A "no results" flow exists | **Add empty-branch interaction/test** | Removing all cardinality checks |
| Header fails on valid charset parameter | Contract only needs JSON media type | **Header matcher** | Useless byte-for-byte equality |
| Broker lacks verification | Wrong Pact version/selectors/publish | **CI metadata/selection** | Changing unrelated body matchers |
| Provider changes publicly agreed endpoint | Are old consumers still running? | **Versioning/compatibility plan** | Overwriting old pacts/versions |

**Adjust the contract only when the change reflects real consumer needs or a new API agreement.** If the implementation is wrong, keep the contract and fix the implementation. If the test environment is wrong, fix the fixture. If the client sends wrong data, fix the client.

## 12. Process to reproduce and narrow down failures

A hard-to-debug mismatch often has multiple factors at once: flaky CI failures, unstable provider seeds, an endpoint depending on an external service, Pact files changing between jobs.

A repeatable investigation path:

1. **Identify builds:** note consumer version, provider version, Pact hash/version if any, branch, and environment.
2. **Isolate one interaction:** re-run just the failing scenario as supported by the test runner, avoiding noise from the full suite.
3. **Freeze data:** use fixed IDs, timestamps, statuses, and values in test fixtures.
4. **Capture actual request/response:** method, URI, query, loggable headers, HTTP status, JSON body with sensitive data masked.
5. **Compare layer by layer:** protocol → body presence → path → type/value → matcher precedence.
6. **Confirm consumer dependency:** does client code actually read the field and branch on that value?
7. **Formulate fix hypothesis:** client, provider, state, or Pact; document the reason.
8. **Change one cause at a time**; re-run related consumer tests and provider verification.
9. **Check active versions** in Pact Broker before removing old behavior.

Changing a matcher, provider serializer, and fixture in the same commit makes it hard to tell what truly caused or fixed the issue. A well-grounded fix touches only the faulty layer and adds regression tests strong enough to prevent recurrence.

### 12.1. Reading diffs is more useful than log screenshots

Instead of pasting thousands of log lines, extract the minimal dataset:

```text
FAILED INTERACTION
  checkout retrieves a confirmed order

PACT VERSION
  checkout-service@c84f2a1 -> orders-api

EXPECTED (matcher)
  response.body.total.amount : JSON number

ACTUAL
  response.body.total.amount : JSON string "199.50"

PROVIDER STATE
  order ord-42 is confirmed

API AGREEMENT
  total.amount must be numeric

CHANGE UNDER TEST
  replaced BigDecimal serializer with String formatting

PROPOSED ACTION
  revert serializer change, preserve decimal matcher

REGRESSION
  provider verification for deployed checkout versions
```

This lets reviewers spot the root cause and evaluate the decision quickly. If tests fail due to credentials, never paste real tokens or cookies into reports, chats, or CI artifacts.

## 13. Special case: mismatches caused by dynamic data

Certain fields vary on every request:

- `traceId`, `requestId`, UUIDs.
- `createdAt`, `updatedAt`, server timestamps.
- Calculated totals varying by input data or promotions.
- Database-generated IDs.
- Record ordering when database queries lack fixed `ORDER BY`.

Do not default to locking equality on such fields. Ask:

**What does the consumer depend on?** If it only reads an ID to correlate requests, a string/UUID-format matcher may suffice. If the screen sorts by timestamp, formatting and time semantics matter; a time matcher or business test with fixed fixtures may be required.

**What is the provider responsible for stabilizing?** If the contract requires `status=CONFIRMED` for a given provider state, use exact value matching even though the field is a string.

**Are there uncontrolled sources of randomness?** If tests rely on `LocalDateTime.now()`, random UUIDs, or database ordering, isolate or fix test data rather than turning every matcher into "any".

### 13.1. Timestamp mismatch example

```text
Expected: "2026-10-01T10:00:00Z"
Actual:   "2026-10-01T10:00:01Z"
Rule:     equality
```

If the consumer only needs a valid ISO 8601 timestamp, equality may be too strict. Yet changing only to `stringType` would accept `"tomorrow"`—which is also wrong. Consider a format matcher suited to your Pact JVM version and API convention, or fixed fixtures when exact timestamps must be verified.

If the consumer uses timestamps to evaluate token expiration, **time semantics** need dedicated tests; format regexes do not prove TTL math is accurate.

## 14. Practice case: fix an overly strict matcher or fix the provider?

Consider two independent interactions between `checkout-service` and `orders-api`.

### Scenario A — overly strict matcher

The consumer calls `GET /orders/latest` and needs only `id` as a non-empty string. Current contract:

```java
.stringValue("id", "ord-42")
```

Provider returns:

```json
{"id": "ord-107"}
```

Verifier reports expected `ord-42`, actual `ord-107`. After inspecting client code, the team confirms the consumer **does not depend on an exact ID**, only an identifier. This is valid justification to:

1. Replace equality with an appropriate type/format matcher, e.g. `stringType("id", "ord-42")` if the API commits only to string.
2. Keep client tests reading/forwarding the actual ID from the mock response.
3. Avoid changing endpoints or assuming the provider must return `ord-42`.
4. Re-run consumer tests, generating a new Pact under a **new consumer version**.
5. Have the provider verify the new Pact and check deployability via the Broker.

If `ord-<digits>` format is a published rule, a concrete regex may be better than a plain string matcher. Do not invent format requirements the API never committed to.

### Scenario B — provider violates the contract

The consumer calls `GET /orders/ord-42`, requiring `total.amount` as a number:

```java
.object("total")
    .decimalType("amount", 199.50)
    .stringValue("currency", "VND")
.closeObject()
```

New provider version returns:

```json
{
  "total": {
    "amount": "199.50",
    "currency": "VND"
  }
}
```

Investigation finds the serializer just changed `BigDecimal` to a display-formatted string. The consumer deserializer reads `BigDecimal` from a JSON number per the committed API. This is a type-level breaking change. Proper decision:

1. **Keep the numeric matcher** to continue protecting the consumer.
2. Fix the provider response DTO/serializer to return a JSON number.
3. Add a regression test for `total.amount`.
4. Run provider verification against pacts of deployed consumer versions.
5. If switching to string is desired for business reasons, open a new API version or clear consumer migration plan; never silently edit Pact to legitimize a bug.

### Scenario C — wrong fixture exposes 404

Verifier expects 200 for `order ord-42 is confirmed` yet gets 404. Inspection discovers `@State` seeded order `ord-41`. The right action is fixing the fixture to create `ord-42` or using appropriate state parameterization, not changing `.status(200)` to `.status(404)`. After fixing state, re-verify the real provider.

These three scenarios show **the same failing test does not always point to the same kind of fix**: sometimes the matcher is wrong, sometimes the implementation is wrong, and sometimes test data is wrong.

## 15. Feeding investigation results back into CI/CD and Pact Broker

After fixing, evidence must reflect the **exact code versions** tested.

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant R as Release CI
    C->>C: Run Pact consumer tests and generate Pact
    C->>B: Publish Pact + consumer SHA/branch
    P->>B: Select Pacts of relevant consumer versions
    P->>P: Seed @State, verify real provider response
    P->>B: Publish result + provider SHA
    R->>B: can-i-deploy per participant/version/environment
    B-->>R: Evidence-based result
```

Suppose a provider update broke `total.amount`. Do not run provider verification only against the latest Pact after updating the consumer to accept strings: **consumer versions currently in production may still require numbers**. Pact selection must account for active deployed/released consumers, not just main-branch HEAD.

Distinguish outcomes:

- **Mismatch fixed in consumer tests:** new pact must be generated and published under a new consumer version.
- **Mismatch fixed in provider:** new provider build must verify against relevant Pacts and publish new results.
- **Mismatch due to fixture/CI:** fix state/test infrastructure and rerun; avoid publishing a passing verification result without actually running the provider.
- **Missing evidence:** do not infer safety from the absence of mismatches; verify exact Pacts, selectors, results, and deployment records.

`can-i-deploy` is reliable only when the Broker holds accurate Pact, verification, and deployment records. It does not replace business, security, performance, or cross-service End-to-End tests.

## 16. Relation to Spring Cloud Contract: mismatches differ by artifact generation

In Spring Cloud Contract (SCC), Groovy/YAML contract DSLs can generate provider tests and stub mappings. When a generated provider test reports a mismatch at JSONPath `$.total.amount`, the diagnostic steps are similar:

1. Inspect the provider's real request/response and the contract DSL.
2. Check whether `bodyMatchers` uses `byType()`, regex, or equality.
3. Inspect fixtures and Spring Boot test state.
4. Identify which types/values the consumer actually depends on.
5. Change DSL matchers only if real interface requirements changed.

Condensed Groovy DSL example:

```groovy
Contract.make {
    description "checkout reads confirmed order total"

    request {
        method GET()
        urlPath("/orders/ord-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "ord-42",
            total: [
                amount: 199.50,
                currency: "VND"
            ]
        )
        bodyMatchers {
            jsonPath('$.id', byType())
            jsonPath('$.total.amount', byType())
        }
    }
}
```

Check assertion rules generated by your SCC version: SCC and Pact **do not necessarily share identical behavior for extra keys, arrays, or matcher application**. Do not copy a Pact matcher fix into SCC without checking generated provider tests and stub behavior. Passing stub tests prove only that the client works with the generated stub; provider runtime still needs verification against the same contract.

## 17. Checklist for justified contract adjustments

- [ ] Identified whether failure occurred in consumer mock, consumer assertion, provider verification, or CI/Broker.
- [ ] Recorded exact interaction description, participants, Pact version, and provider state.
- [ ] Pinpointed mismatch location: method/path/query/header/status/body/JSONPath.
- [ ] Distinguished expected example from the matching rule actually enforced.
- [ ] Classified missing/null/empty, type, value, regex, array cardinality, or protocol mismatch.
- [ ] Inspected actual request/response with sensitive data masked in logs.
- [ ] Confirmed which fields/values the consumer actually uses in client code.
- [ ] Cross-checked against the API agreement, not merely the most recent returned payload.
- [ ] Checked fixtures, `@State` handlers, database isolation, and test target during provider verification.
- [ ] Decided to fix the right place—consumer, provider, fixture, or Pact matcher—with documented rationale.
- [ ] Avoided loosening type/value matchers overly broadly just to turn tests green.
- [ ] Avoided deleting required fields from the contract while the consumer still depends on them.
- [ ] For arrays, checked counts, shapes, and ordering; for dynamic fields, picked suitable matchers or fixtures.
- [ ] Regenerated any Pact changes from consumer tests rather than hand-editing raw Pact JSON.
- [ ] Re-ran related consumer tests and provider verification; never reported success without evidence.
- [ ] Published Pact/verification results under immutable versions and checked impact on deployed consumer versions.
- [ ] Added regression tests for the change that caused the mismatch.
- [ ] If using Spring Cloud Contract, inspected matcher DSL and generated assertions for your actual toolchain.

## Conclusion

**Reading matching errors to adjust contracts with justification** is the skill of connecting technical logs to integration needs. Identify the **right test stage**, decode the **mismatching location and rule**, compare **expected vs. actual**, and ask **whether the consumer truly depends on this condition**. A type mismatch may be a breaking change; an equality mismatch may simply be an overly strict matcher; a status mismatch may stem from a broken provider state—so there is no "fix every mismatch by loosening matchers".

In Java/Spring, Pact consumer tests protect requests and how the client handles responses; Pact provider verification protects the provider's ability to fulfill published interactions; Pact Broker ties evidence to active versions. Only when every contract adjustment has a clear rationale, tests are re-run, and results are published under exact versions do teams have a sound basis to catch integration-breaking changes early without turning contracts into meaningless assertions.
