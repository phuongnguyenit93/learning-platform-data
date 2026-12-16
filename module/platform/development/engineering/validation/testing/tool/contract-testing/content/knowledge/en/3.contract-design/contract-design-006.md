# Success, Empty Data, and Consumer-Meaningful Error Scenarios

## 1. Why Shouldn't a Contract Only Have Happy Paths?

In *contract testing*, consumer and provider agree on the interactions the consumer actually uses: how requests are sent, what structure responses have, and which business conditions produce those responses. A contract that only checks returning `200 OK` with valid data is usually insufficient. In operation, the consumer also has to handle **data not found**, **empty lists**, **unsatisfied business conditions**, or **provider errors**.

For example, `order-service` calls `inventory-service` to decide whether a product can be ordered. Three seemingly similar results lead to different actions:

- Product exists and is in stock: allow proceeding to the ordering step.
- Product exists but quantity is 0: report out of stock; must not be treated as a nonexistent product.
- Product code is not in the catalog: report invalid or deleted SKU; must not be automatically interpreted as out of stock.

If the contract only describes the first case, the provider can change how it represents the other two cases without warning the consumer. Contract design must therefore start from **decisions the consumer has to make**, and then select a small set of interactions sufficient to protect those decisions.

This lesson belongs to the **Contract Design** section of the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. Examples use HTTP JSON in Java/Spring, connecting Pact, Pact Broker, and Spring Cloud Contract to build testable cases, isolate data, and bring verification into CI/CD. The response values below are assumed agreements for the illustrative system; they are not mandatory conventions for all APIs.

## 2. From Consumer Behavior to a Scenario Matrix

Do not list a bunch of HTTP status codes just to write tests for quantity. A more effective approach is to inspect each consumer handling branch and ask: **what sent back by the provider does this branch depend on?**

For `order-service`, build a matrix as follows:

| Business scenario | Representative request | Agreed response | Required consumer action |
|---|---|---|---|
| Data present and in stock | `GET /v1/inventory/SKU-42` | `200`, `available=true`, `quantity=5` | Allow user to proceed with ordering a valid quantity |
| Data present but out of stock | `GET /v1/inventory/SKU-EMPTY` | `200`, `available=false`, `quantity=0` | Display out of stock; do not send a reservation request |
| Resource missing by key | `GET /v1/inventory/UNKNOWN` | `404`, `code=SKU_NOT_FOUND` | Report code does not exist; do not treat as system error |
| Collection query with zero items | `GET /v1/inventory?warehouse=WH-EMPTY` | `200` and array `[]` | Display empty list state |
| Reservation requested exceeds remaining stock | `POST /v1/reservations` | `409`, `code=INSUFFICIENT_STOCK` | Stop reservation; prompt user to adjust quantity |
| Provider returns standardized transient error | `GET /v1/inventory/SKU-42` | `503`, error code/`Retry-After` if committed | Trigger client's bounded transient-error policy |

Not every consumer needs every row. Choose only scenarios with **real consumer behavior**, expressible as request/response, and verifiable on the provider. Network disconnects, DNS failures, or request timeouts do not necessarily produce an HTTP response; those cases generally belong in client *resilience testing* rather than ordinary contract-test response interactions.

### Three Core Groups

1. **Success with data:** the request is valid and the provider returns information for the consumer to take the next step.
2. **No data:** the request is properly understood, yet the result contains no entities the consumer is looking for, or a specific resource does not exist. These meanings must be distinguished in API design.
3. **Consumer-meaningful errors:** the provider reports a condition that the consumer needs to classify, display, prompt input fixes for, stop an operation on, or retry according to policy.

The common thread is that the contract must protect **semantics**, not merely confirm "received some status code".

## 3. Designing Success-with-Data Scenarios

Start with the stock lookup interface. The consumer uses `sku`, `available`, and `quantity` to decide whether ordering is allowed.

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

A contract test for this scenario should make clear:

- **Request:** `GET`, path, query parameters, and whichever headers the consumer actually sends.
- **Provider state:** `SKU-42` has a matching stock record with positive quantity in the test environment.
- **Response status:** `200` is the agreement for this successful interaction.
- **Body:** fields used by the consumer must exist, have the right type, and, where important, satisfy exact values or rules.
- **Consumer behavior:** the client decodes the response; business logic transitions to "can proceed", rather than only asserting the HTTP client threw no exception.

Do not constrain metadata fields the consumer does not read, such as `updatedBy` or `internalWarehouseRowId`. That causes tests to fail when the provider changes details unaffected by the consumer. Conversely, using a matcher that only checks `boolean` for `available` fails to distinguish `true` and `false` when the interaction's business condition requires **definitely in stock**.

### Success with Data Still Has Business Branches

An existing SKU that is out of stock can still be a valid `200` response:

~~~http
GET /v1/inventory/SKU-EMPTY HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-EMPTY",
  "available": false,
  "quantity": 0
}
~~~

This is **data meaning "out of stock"**, not synonymous with "no data". If the consumer needs to distinguish the two cases, write two interactions with separate provider states. Collapsing "does not exist", "exists but out of stock", and "provider error" into the same `null` value in the client loses business information.

## 4. "No Data" Is Not a Single Status Code

"No data" can carry multiple meanings. The contract must protect the meaning agreed upon by the API and consumer teams; one cannot assume every case must return `404` or `204`.

### 4.1. Looking Up a Resource by Identifier When the Resource Does Not Exist

With `GET /v1/inventory/UNKNOWN`, if the API treats an SKU as an individual resource, a reasonable agreement is:

~~~http
GET /v1/inventory/UNKNOWN HTTP/1.1
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "SKU_NOT_FOUND",
  "message": "SKU does not exist"
}
~~~

If the consumer classifies errors using `code`, the contract should keep `SKU_NOT_FOUND` stable. The `message` field may serve only log readers or display, so decide whether the consumer genuinely depends on the exact wording. If it does not, constraining every character of `message` easily creates brittle tests.

The consumer may represent this outcome with a `NotFound` type, `Optional.empty()`, or a domain error depending on design. Whichever approach is chosen, distinguish **resource not found** from connection errors or server errors.

### 4.2. Querying a List with Zero Items

For a collection query endpoint, `GET /v1/inventory?warehouse=WH-EMPTY` may return `200 OK` and an empty array:

~~~http
GET /v1/inventory?warehouse=WH-EMPTY HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

The request succeeded; the result set simply has **0 elements**. The consumer can display "This warehouse has no products yet". This does not mean the same thing as a `404` for a specific SKU. If the API uses a paginated object like `{"items":[],"total":0}`, the contract must reflect that exact structure; do not switch from object to array on your own.

### 4.3. Success Without a Body

`204 No Content` fits certain successful operations where the provider intentionally **returns no response body**, such as deleting or updating a resource by convention. `204` has no body for the consumer to parse as JSON. Do not use `204` instead of `200 []` merely because a list is empty, unless both sides explicitly designed and handle that distinction.

| Status/representation | Possible meaning in illustrative API | What the consumer must check |
|---|---|---|
| `200` + object | Entity exists with data to process | Parse required fields properly |
| `200` + `[]` | Valid collection query with zero items | Display empty state, do not treat as error |
| `200` + paginated object with `items=[]` | Empty list yet still includes pagination metadata | Read `items` and `total` properly |
| `404` + error code | Resource by identifier does not exist | Produce "not found" state |
| `204` + empty body | Operation succeeded with no returned content | Do not attempt to decode JSON |

In JSON, `null`, `[]`, `{}`, a missing property, and an empty string `""` are also distinct representations. Do not use overly broad matchers that let the provider silently swap between these representations while the consumer still depends on a specific structure.

## 5. Selecting Errors Truly Meaningful to the Consumer

Not every possible error needs a separate Pact interaction. Select errors **that change how the consumer behaves**, errors already exposed by the provider through its public interface, and errors whose test conditions can be constructed.

| Error group | Response under illustrative agreement | Consumer behavior | When to include in the contract? |
|---|---|---|---|
| Invalid input | `400` or `422` + `INVALID_QUANTITY` | Prompt user/product to correct input | Consumer relies on status or code to show a specific error |
| Does not exist | `404` + `SKU_NOT_FOUND` | Report resource not found | Consumer needs to distinguish from out-of-stock and server errors |
| Business conflict | `409` + `INSUFFICIENT_STOCK` | Stop reservation, suggest changing quantity | Code drives real business branching |
| Unauthenticated/unauthorized | `401` or `403` | Re-authenticate or show unauthorized per policy | Consumer needs to distinguish authentication from authorization |
| Rate limiting | `429`, possibly with `Retry-After` | Throttle/delay requests per policy | Consumer's retry/backoff uses the header or status |
| Transient service error | `503`, possibly with error code/header | Show temporarily unavailable or bounded retry | Provider has a repeatably verifiable error response and consumer actually reads it |

Status codes and error codes must reflect **the API's actual contract**. Not every API uses `422` for validation, `409` for insufficient stock, or returns `Retry-After`. Both teams must agree on a convention, record it in the contract, and design the client around it.

### Example: Conflict When Requesting a Reservation

Suppose `order-service` requests reserving 3 items, while the provider state has only 1 available. The system agrees to respond:

~~~http
POST /v1/reservations HTTP/1.1
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 3
}

HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "INSUFFICIENT_STOCK",
  "message": "Requested quantity exceeds available stock"
}
~~~

The important field for the consumer may be `code=INSUFFICIENT_STOCK`. If the provider changes it to `INVENTORY_CONFLICT` while the client only recognizes the old value, contract verification must catch it. If the client only classifies by `409` and does not read `code`, it is not strictly necessary to constrain the exact wording of `message`.

This interaction has a provider state such as "`SKU-42 has one unit available`". Do not rely on an arbitrary stock record in a shared database: results easily fluctuate when tests run repeatedly or in parallel.

### When Should an Error Not Be Put into an HTTP Contract?

Timeout errors due to dropped connections, unresolved DNS, or closed sockets happen **before any HTTP response exists**; one cannot assume the provider will return `503` for every disconnect. Test retry, circuit breaker, timeout, and fallback logic in appropriate resilience/component tests.

For a request with side effects like `POST /v1/reservations`, automatic retries can also create duplicate operations. If retries are needed, consider idempotency, idempotency keys, and duplicate-request policies; do not assume every `5xx` error is safe to retry.

## 6. Clear Result Modeling Inside the Consumer

The consumer should translate technical responses into semantic application results. Example decision representation inside `order-service`:

~~~mermaid
flowchart TD
    A[Order Service calls Inventory API] --> B{Returned result}
    B -->|200, available true| C[Eligible to proceed]
    B -->|200, available false| D[Report out of stock]
    B -->|404 SKU_NOT_FOUND| E[Report SKU does not exist]
    B -->|409 INSUFFICIENT_STOCK| F[Prompt reducing quantity on reservation]
    B -->|503/timeout| G[Handle unavailability per policy]
    B -->|Non-conforming response| H[Report integration error or handle safely]
~~~

The diagram combines results from **two endpoints**: stock lookup and reservation creation. A `409` response from reservation creation is not necessarily a valid response from the stock lookup endpoint. When writing contracts, bind each interaction to its exact request and provider state rather than lumping them into a global list of HTTP codes.

In Java/Spring code, responses can map to distinct domain types like `AvailableStock`, `OutOfStock`, `UnknownSku`, `InsufficientStock`, and `TemporarilyUnavailable`. Consumer tests should verify the corresponding domain result or display behavior, rather than merely asserting "no exception thrown".

A consumer-side test matrix:

| Mocked/stubbed input | What to assert in consumer | What not to do |
|---|---|---|
| `200`, `available=true` | In-stock result returned, next step permitted | Assert only response != `null` |
| `200`, `available=false` | Classified as out of stock | Confuse with nonexistent product code |
| `404`, `SKU_NOT_FOUND` | Returns "not found" result | Retry indefinitely as a server error |
| `200 []` on list endpoint | Returns empty list of proper type | Parse as an object or treat as an exception |
| `409`, `INSUFFICIENT_STOCK` on reservation endpoint | Classifies business error | Silently mark reservation successful |
| `503` or network error | Applies corresponding transient-error handling policy | Swallow error and return fake "out of stock" |

## 7. Writing Interactions with Pact in Java

Pact is a popular tool for **consumer-driven contract testing**. The consumer side defines interactions, tests its HTTP client against a mock provider, and publishes the contract for provider verification. With Java/JUnit 5, the HTTP interaction declaration can look like:

~~~java
@Pact(consumer = "order-service")
RequestResponsePact productNotFound(PactDslWithProvider builder) {
    return builder
        .given("SKU UNKNOWN does not exist")
        .uponReceiving("an inventory lookup for an unknown SKU")
        .path("/v1/inventory/UNKNOWN")
        .method("GET")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "SKU_NOT_FOUND")
            .stringType("message", "SKU does not exist"))
        .toPact();
}
~~~

This is an illustrative **interaction declaration snippet**, to be placed inside a consumer test class with corresponding Pact/JUnit configuration. The accompanying test method must actually call the HTTP client used by the application against the Pact mock server's URL, then assert the client classifies `SKU_NOT_FOUND` properly. Declaring a pact without invoking the client does not yet prove consumer logic works.

In the example:

- `given(...)` names the state the provider must prepare during contract verification.
- `uponReceiving(...)` articulates the boundary scenario and improves readability of verification reports.
- `path`, `method`, `status`, and `headers` form the HTTP agreement.
- `stringValue("code", "SKU_NOT_FOUND")` expresses the error code the consumer needs fixed.
- `stringType("message", ...)` illustrates a field required to be a string without constraining exact phrasing.

Pact JVM versions may differ in packages, APIs, or test runner configuration. In real implementation, use dependencies and declarations matching the project's version. The design principle remains: **matchers express the consumer's exact needs**.

### Do Not Reuse the Same Matchers Across All Scenarios

For a success response, you might use type matchers for SKU and quantity while requiring `available=true` if that is the state the consumer relies on. For a not-found error, `code` may need exact matching. For randomly generated fields like `requestId`, if the consumer merely forwards them for tracing, prefer type or format matchers rather than fixing a mock value.

Conversely, do not turn every field into "just needs the right type" when the consumer relies on a specific value. For example, a boolean matcher accepting both `true` and `false` will not protect the "SKU in stock" interaction if the consumer branch definitely requires `true`.

### Two Distinct Steps: Consumer Test and Provider Verification

~~~mermaid
flowchart LR
    A[Consumer: defines meaningful 200, 404, 409] --> B[Runs client against Pact mock server]
    B --> C[Publishes pact with version]
    C --> D[Provider fetches interactions]
    D --> E[Prepares provider states]
    E --> F[Runs verification on real Spring app]
    F --> G{Matches contract?}
    G -->|Yes| H[Records compatibility result]
    G -->|No| I[Shows broken interaction]
~~~

A green consumer test only proves the consumer interacts consistently with a mock following the contract. A green provider verification adds evidence that a specific provider version satisfies the contract. A `404` interaction requires the provider to have a "SKU does not exist" state; a `200` interaction requires the SKU to exist with ready data; a `409` interaction requires the business condition causing conflict.

## 8. Designing Similar Cases with Spring Cloud Contract

Spring Cloud Contract also allows describing requests/responses via contracts, from which **provider tests** and **stubs** for consumers are generated. Illustrative YAML content for a missing-SKU contract:

~~~yaml
name: inventory-sku-not-found
request:
  method: GET
  url: /v1/inventory/UNKNOWN
response:
  status: 404
  headers:
    Content-Type: application/json
  body:
    code: SKU_NOT_FOUND
    message: SKU does not exist
~~~

When placed in the right project structure with corresponding plugin configuration, the contract DSL serves as the source to generate provider tests and consumer stubs. Matcher organization, test base classes, and contract storage locations may vary by Spring Cloud Contract version. Provider data for the "`UNKNOWN` does not exist" scenario must be prepared in the environment running the generated tests.

If the consumer depends only on `code`, design a flexible matcher for `message` rather than constraining every character. Do not write a contract detached from real consumer behavior and treat a green provider build as proof that the consumer handles it properly: the consumer needs to test its own code against stubs matching the agreed interactions.

With both Pact and Spring Cloud Contract, two principles stay constant: **choose cases based on consumer-meaningful branches**, and **verify that the real provider implements those exact branches**.

## 9. Isolating Data for Success, Empty, and Error Scenarios

When scenarios are determined by data state, provider verification must establish the corresponding state reproducibly. Do not rely on a shared test database with arbitrary data and assume `SKU-42` will always have stock equal to 5.

| Interaction | Provider state to create | How to avoid data dependencies |
|---|---|---|
| Lookup in stock | `SKU-42` exists, quantity 5 | Create dedicated fixture before interaction |
| Lookup out of stock | `SKU-EMPTY` exists, quantity 0 | Use dedicated SKU, ensure untouched by other tests |
| SKU does not exist | `UNKNOWN` has no record | Delete stale fixtures for test SKU, or use isolated test database |
| Empty warehouse list | Warehouse `WH-EMPTY` has no products | Dedicated test namespace/warehouse, ensure no stray records |
| Insufficient stock on reserve | SKU has quantity less than requested | Reset stock quantity and reservation data before each interaction |
| Transient error returned via HTTP | Provider in controlled error state per agreement | Use reproducible test mode or mocked dependency instead of relying on random outages |

In Pact, provider state names via `given(...)` map to handlers on the provider, typically using `@State`. With Spring Cloud Contract, data is prepared via test configuration, base classes, or fixtures serving generated tests. In the Java/Spring ecosystem, use a dedicated test database, repository setup, rollbacks where appropriate, or Testcontainers for a reproducible environment.

Useful rules:

1. Prepare state **before each interaction**, without relying on test execution order.
2. Name states by business meaning: "SKU does not exist", "SKU has 1 unit available", "empty warehouse".
3. Avoid sharing SKUs or reservation IDs when tests can run in parallel.
4. Clean up data or recreate the database after tests so re-runs produce identical results.
5. Do not use production data or manual actions on live systems as preconditions.

That way, if `404` verification suddenly fails, the team can investigate response compatibility rather than guessing whether the test accidentally read a record left behind by a previous run.

## 10. Keeping Contracts Strict Enough Without Becoming Brittle

Contract testing does not aim to copy the entire response into a snapshot and verify it via string comparison. Contracts need to capture the exact rules the consumer depends on:

| Response detail | When to check exact | When to use a flexible matcher |
|---|---|---|
| Status code | Consumer branches on `200`, `404`, `409` | Do not loosen if status drives behavior |
| Error `code` | Client maps `SKU_NOT_FOUND` or `INSUFFICIENT_STOCK` | If client only inspects status and code is unused |
| Field type | Client needs integer, boolean, array, or object | Sample value varies validly while type must stay stable |
| Stock quantity | Interaction specifically assumes `quantity=0` or `available=true` to pick a branch | When client needs a non-negative integer and actual value may vary |
| Human-readable `message` | When application actually branches on string (should be avoided) | When only displayed or logged; usually check type/presence |
| Timestamp/request ID | If format is part of the agreement | When value changes per request; use type/format matcher |

Avoid these design mistakes:

- **Testing only success responses:** provider changes error bodies undetected.
- **Treating `404`, `200 []`, and `204` as identical:** consumer may try to parse a nonexistent body or show the wrong state.
- **Treating out-of-stock as not-found:** leads to wrong business decisions.
- **Hard-matching entire error messages:** copy edits that do not affect logic break tests.
- **Checking only the type of an error code:** provider can rename an error code the client branches on.
- **Inventing tests for every HTTP code:** lots of interactions with no handling branch in real consumer code create needless maintenance overhead.
- **Returning `null` for all errors in the client:** loses information needed to distinguish empty data, business errors, and transient errors.

A practical rule of thumb: if changing a detail is **unnoticeable to the consumer**, the contract usually does not need to lock it; if changing a detail causes the consumer to **take the wrong branch**, the contract must protect it.

## 11. Version Management and Verifying Cases in CI/CD

Contracts containing success, empty, and error cases should be managed alongside consumer versions. When error codes or `404` semantics change, provider verification must run against contracts relevant to active consumer versions.

A common Pact workflow:

1. Consumer CI runs unit tests and consumer contract tests for meaningful branches; if green, publishes the pact tagged with the consumer's version/branch to Pact Broker.
2. Provider CI fetches relevant contracts, prepares provider states, runs verification on the provider application, and publishes verification results.
3. Before deployment, the pipeline evaluates compatibility with deployed versions using Broker information (such as `can-i-deploy` when properly configured and updated).
4. After deployment, record the deployed version so subsequent decisions rely on real state.

With Spring Cloud Contract, pipelines typically run provider tests generated from the contract DSL, package stubs, and publish exact artifacts/versions so consumer CI tests its handling branches. Whichever tool is used, avoid having a consumer run against old stubs/contracts while the provider has already changed the interface without a compatibility verification step.

**Example breaking change:** the provider changes missing-SKU errors from `404 {"code":"SKU_NOT_FOUND"}` to `200 {"available":false}`. If the consumer distinguishes "does not exist" from "out of stock", this is a semantic breaking change. Verification must report a mismatch against contracts of consumers still expecting the old response. If migration is needed, teams can keep a compatible interface while upgrading clients or coordinate API versions and rollout schedules; do not blindly rewrite test expectations to match the new provider without checking consumers.

## 12. Process for Designing a Minimal Set of Scenarios

When preparing a new contract test suite, apply in order:

1. **Identify one boundary.** Record the consumer, provider, and specific endpoint/message.
2. **List consumer handling branches.** When does it proceed, show an empty state, stop an operation, request input correction, or apply retry?
3. **Select representative scenarios.** Prioritize one success, one meaningful empty/not-found, and one business error/boundary condition that the client actually handles.
4. **Describe request and response.** Agree on method, path, status, headers, body, and values that must stay exact.
5. **Prepare provider states.** Each scenario has clear, independent, repeatable data/conditions.
6. **Write consumer tests.** Call the real client against the mock/stub and assert each branch's business outcome.
7. **Write provider verification.** Run interactions against the provider application in a test environment.
8. **Integrate into CI with versioning.** Share contracts or stubs, surface mismatches, and evaluate compatibility before deployment.

A suggested **Definition of Done** for the first set of interactions:

| Item | Evidence of completion |
|---|---|
| At least one success with data | Consumer reads needed data properly; provider returns conforming response |
| One meaningful no-data scenario | Consumer distinguishes empty data from "out of stock" or connection errors |
| At least one consumer-handled error | Error maps to expected business behavior, not merely asserting status |
| Reproducible provider states | Verification does not depend on test order or shared data |
| Matchers reflect consumer needs | Changes to critical error codes or structure fail verification |
| Traceable results | CI identifies exact contract version, consumer, provider, and failing interaction |

"At least one" is only a starter suggestion; it is not a rigid mandate for every endpoint. For an API with only a success branch, do not invent a fake error just to fill a table. For APIs with many important business branches, add matching interactions.

## 13. Scenario Exercise

A `checkout-service` application uses `GET /v1/coupons/{code}` on `promotion-service` to check discount codes. Currently the consumer distinguishes four scenarios:

- Valid code, unexpired, and applicable.
- Code does not exist.
- Code exists but is expired.
- Provider is temporarily unable to process.

Design a matrix containing request, response, provider state, and consumer behavior for each case. Before writing Pact or Spring Cloud Contract:

1. Decide whether "expired code" is a success response with a business status or a separate error response, and document that decision based on the API contract.
2. For "does not exist", decide which status and error code the consumer needs to distinguish it from "expired".
3. For temporarily unavailable provider, distinguish HTTP `503` with a defined response from a timeout receiving no response.
4. Identify which fields are matched exact and which need only type or format.
5. Propose how to build isolated provider states and one interface-breaking change that verification must detect.

There is no single HTTP code set correct for every coupon API. The evaluation criterion is **whether the contract clearly expresses the distinctions `checkout-service` needs and the provider can verify them repeatably**.

## 14. Remember

- Scenario design originates from **consumer handling branches**, not from wanting to cover every HTTP status code.
- `200` with data, `200 []`, `204`, and `404` carry different meanings; agree on them explicitly in the API and contract.
- "Exists but out of stock" is a data-bearing business result, not automatically "not found".
- Choose meaningful errors such as validation, resource not found, and business conflict when the consumer actually classifies or reacts to them.
- Fix whichever status/code/value drives behavior; use flexible matchers for parts allowed to vary.
- Each interaction needs a reproducible provider state; consumer tests against mocks/stubs and provider verification against the real app provide two complementary pieces of evidence.
- Timeouts and dropped connections usually require resilience testing outside ordinary HTTP contract interactions.
- Pact/Pact Broker or Spring Cloud Contract help bring meaningful interactions into CI/CD, attach versions, and catch integration-breaking changes prior to release.

A high-quality contract is not the one with the most examples. It is the contract that protects **the exact distinctions the consumer needs to understand** between success, empty data, and errors, while remaining stably verifiable by the provider across releases.
