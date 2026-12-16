# Status Codes and Successful Response Structures

## 1. Lesson Objectives

An HTTP API can return JSON with exact field names and right data types yet still cause consumer errors if the **status code is wrong**. Conversely, returning 200 OK alone does not prove integration works: the consumer may also need headers specifying content type, identifiers, JSON structure, or the address of a newly created resource.

In **HTTP Contracts**, a "successful response" must therefore be described as a combination:

1. **HTTP status** accurately reflecting the outcome of the action.
2. **Headers** carrying information the consumer relies on, such as Content-Type or Location.
3. **Response body** present or absent depending on status semantics; if present, its structure and data must match how the consumer processes it.
4. **Request context and provider state** determining when this response must appear.

This topic sits in the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module: practicing contract testing for Java/Spring services using Pact, Pact Broker, and Spring Cloud Contract, verifying both consumer and provider, generating stubs, and connecting workflows to CI/CD. Through this lesson, you will learn how to choose success statuses for each operation, define sufficiently precise bodies and headers, recognize breaking changes, and write contract test examples applicable to Spring Boot.

We use an ordering system comprising:

- **checkout-service**: consumer needing to read inventory and create reservation requests.
- **inventory-service**: provider serving the inventory API and reservation requests.

Examples use synthetic data suitable for isolated test environments.

## 2. What Do 2xx Codes Say?

HTTP statuses in the **2xx** class indicate that the request was processed successfully according to each code's distinct semantics. Do not treat 2xx codes as interchangeable spellings.

| Status | Primary meaning | Integration example | What to verify in the contract |
| --- | --- | --- | --- |
| **200 OK** | Operation succeeded; response may carry a representation of the result. | GET /api/stocks/SKU-123 returns inventory info. | Exact status, media type, and fields the consumer needs in the body. |
| **201 Created** | A new resource has been created. | POST /api/reservations creates a reservation request. | Status 201, identifier or Location if consumer uses it, body if API commits to returning one. |
| **202 Accepted** | Request accepted for processing, though processing is not yet complete. | POST triggers async inventory report export. | Status 202; if present, token/jobId and status-polling path. Never assume business action is finished. |
| **204 No Content** | Operation succeeded with no response content body. | DELETE an existing reservation. | Status 204 and no body; client must not expect JSON. |
| **206 Partial Content** | Returns a partial representation for a valid range request. | GET downloads a chunk of a large report file. | Status, range-describing headers, and returned slice per range contract. |

**205 Reset Content** and other 2xx codes carry specialized semantics; include them in contracts only when the API genuinely uses them. Notably, **304 Not Modified** can appear with conditional caching, yet belongs to 3xx, not 2xx.

### Do not pick a status just because the body looks similar

The three responses below carry different meanings:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"RSV-701","status":"CONFIRMED"}
~~~

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/RSV-701
Content-Type: application/json

{"id":"RSV-701","status":"CONFIRMED"}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"JOB-901","status":"QUEUED"}
~~~

The bodies of 200 and 201 may look nearly identical, yet 201 signals that a new resource was created. 202 only states that the request was **accepted for processing**, not that reservation succeeded. If checkout-service transitions straight to payment upon seeing 202, that can be a bug in consumer behavior.

## 3. Designing a 200 OK Contract for Read Operations

Consumer calls:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Provider returns success:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

To handle the response, checkout-service needs:

- To receive **200**, because the success branch of the stock-lookup API is defined that way.
- To receive **JSON**; an HTML body even with status 200 violates the contract.
- To correlate the result with the exact **SKU-123** from the request.
- To read **available** as an integer and **backorder** as a boolean.
- To parse **updatedAt** in the timestamp format agreed upon by both sides.

A structured contract specification:

| Component | Commitment in this GET interaction | Reason |
| --- | --- | --- |
| Method and path | GET /api/stocks/SKU-123 | Targets the exact endpoint the consumer calls. |
| Provider state | "SKU-123 exists and has inventory data" | Ensures the success interaction is reproducible. |
| HTTP status | **200** | Consumer takes the success result branch. |
| Content-Type | JSON | Consumer decodes body as JSON. |
| sku | Equals "SKU-123" | Response must correspond to the request. |
| available | Integer | Stock quantities vary over time; avoid hard-coding 7 unnecessarily. |
| backorder | Boolean | May be true/false depending on state. |
| updatedAt | Valid timestamp in agreed format | Timestamp varies yet must be parseable. |

**Values in sample responses differ from matchers.** A pact can use 7 so the mock server returns it to consumer tests, while provider verification requires only integer type. Accidentally locking every sample value via equality makes contracts fail whenever stock legitimately changes.

### 200 does not always imply JSON

Status 200 can appear in different contexts—for example, HEAD returns headers with no response body. Therefore, never infer body structure **solely from status**. Read the **HTTP method, endpoint, agreed rules, and how the consumer uses the result**.

In this lesson, GET /api/stocks/SKU-123 is contracted to return a JSON object. Another GET endpoint may return an array, plain text, or binary. Response contents must be specified per specific API.

## 4. 201 Created: Resource Creation Outcome and Location

Checkout sends a request to reserve two items:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "sku": "SKU-123",
  "quantity": 2
}
~~~

If the provider **finishes creating the reservation**, a viable contract is:

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/RSV-701
Content-Type: application/json

{
  "reservationId": "RSV-701",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "CONFIRMED"
}
~~~

For this API, each element means:

1. **201** confirms a new reservation resource was created.
2. **Location** gives the consumer the address of the newly created resource, if the agreement specifies the consumer reads that header.
3. **reservationId** enables the consumer to store and reference the reservation.
4. **sku**, **quantity**, and **status** provide a representation of the created state, if the API promises a body.

The **Location** header is especially helpful when the consumer later fetches resource details. However, not every API returning 201 is required to include a JSON body; the representation must be explicitly agreed upon. If an API puts the ID in the Location path without returning an ID in the body, the consumer must rely on Location or another published retrieval mechanism.

### Do not hard-code auto-generated IDs

In tests, RSV-701 is an example. In live environments, the provider may generate RSV-702. Contracts should not blindly require **every POST to return exact RSV-701**. Depending on consumer needs:

- Verify reservationId matches the committed type or ID pattern.
- Verify Location has the right path format if the client relies on Location.
- If the ID in Location and the body must match, use tool-supported relational checks or supplemental integration tests; two independent regexes only check each string separately, without proving they are equal.
- Lock values that must stay exact in interaction context—for instance, **sku** must match the SKU the consumer just sent.

An idempotent API may return a different status when repeating the same request depending on API convention. If the consumer implements retries, describe agreed cases separately; do not assume 201 and 200 are freely interchangeable.

## 5. 202 Accepted: Accepted for Processing, Not Yet Finished

Suppose generating an inventory report is a long-running task:

~~~http
POST /api/stock-reports HTTP/1.1
Content-Type: application/json

{"warehouse":"HCM-01"}
~~~

The provider only enqueues the job:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/report-jobs/JOB-901

{
  "jobId": "JOB-901",
  "status": "QUEUED"
}
~~~

Status **202** states that the request was accepted for processing; at that moment the job may be **unstarted, running, or later fail**. If the consumer needs the outcome, the contract must clarify how to track it: jobId, polling URL, or event/callback mechanism. The Location header and body above are a **specific API design**, not mandatory parts of every 202 response.

To test properly:

- The **POST** contract protects status 202 along with jobId format and tracking info if committed.
- The **GET /api/report-jobs/{jobId}** contract (if exposed by the API) protects job statuses understood by the consumer, such as QUEUED, RUNNING, COMPLETED, FAILED.
- Do not assert the report is already generated just because the POST returned 202.
- Test end-to-end async completion with appropriate integration tests, since a single contract interaction does not prove an entire workflow finished.

Replacing 202 with 200 plus a "completed" payload changes how the consumer behaves. Therefore, changing a success status can still be a **breaking change**, even when both codes are 2xx.

## 6. 204 No Content: Success Without a Body

Checkout releases a reservation:

~~~http
DELETE /api/reservations/RSV-701 HTTP/1.1
~~~

Provider confirms the operation succeeded:

~~~http
HTTP/1.1 204 No Content
~~~

**204** carries specific semantics: the response message **has no content body**. Do not attach JSON like this:

~~~http
HTTP/1.1 204 No Content
Content-Type: application/json

{}
~~~

That response is inconsistent: some libraries ignore the body, some clients behave unpredictably, or servers/proxies reject sending content with 204. With 204, leave the body empty and do not make clients invoke a JSON deserializer.

### Distinguishing "empty" variants

| Response | Has body? | Meaning when designing contracts |
| --- | --- | --- |
| **204** with no body | No | Right for a successful operation with no returned representation. |
| **200** with body **{}** | Yes | Empty JSON object, not equivalent to absent content. |
| **200** with body **[]** | Yes | Empty JSON array; suitable for zero-item lists if committed by the API. |
| **200** with body **null** | Yes | JSON literal null; consumer DTOs/objects may handle it differently. |
| **200** with body **{"items":[]}** | Yes | Wrapper object holding an empty list; still has explicit structure. |

If a client calls GET on a list endpoint to populate a table, many APIs choose 200 with an empty array or an object containing empty items. Do not automatically switch to 204 simply because there are zero rows: doing so changes response shape and breaks consumers deserializing a list.

DELETE does not always have to use 204. Depending on the agreement, it may return 200 with a result representation or 202 if processed asynchronously. Test the status the API **actually commits to**.

## 7. Common Successful JSON Structures

### 7.1. Single object

~~~json
{
  "sku": "SKU-123",
  "available": 7
}
~~~

A single object fits when the consumer reads one specific resource. Contracts must protect fields the consumer reads along with data types, nullability, and formatting rules.

### 7.2. Direct list

~~~json
[
  {"sku": "SKU-123", "available": 7},
  {"sku": "SKU-124", "available": 0}
]
~~~

The consumer expects a **JSON array**. If the provider wraps it in an object containing items, even while returning 200, older consumers will fail to deserialize. Array matchers must also check **per-element** structure, not just array existence.

### 7.3. Response envelope

~~~json
{
  "data": {
    "sku": "SKU-123",
    "available": 7
  },
  "meta": {
    "requestId": "req-901"
  }
}
~~~

Envelopes help group payload data and metadata. However, if consumers currently read sku at the root level, moving it to data.sku is an **incompatible** structural change even though every field still exists. Contracts must specify exact JSON paths, not merely field names.

### 7.4. Paginated list

~~~json
{
  "items": [
    {"sku": "SKU-123", "available": 7}
  ],
  "page": 0,
  "size": 20,
  "totalElements": 135,
  "hasNext": true
}
~~~

If the consumer relies on hasNext to load subsequent pages, removing or retyping hasNext breaks navigation flows. If the consumer only renders items and ignores total count, do not lock totalElements to sample value 135.

When the list is empty, a response adhering to the same schema is:

~~~json
{
  "items": [],
  "page": 0,
  "size": 20,
  "totalElements": 0,
  "hasNext": false
}
~~~

Contracts should protect that items remains an array even when empty. Creating only a single-item fixture can miss consumer bugs handling empty lists; add an interaction for zero results if the consumer exercises it.

### 7.5. Rules for required fields, nullable fields, and array items

Three responses carry distinct meanings:

~~~json
{"warehouse": "HCM-01"}
~~~

~~~json
{"warehouse": null}
~~~

~~~json
{}
~~~

Field warehouse is respectively a string, null, and **absent**. Java DTOs using primitives, wrappers, Optional, or validation annotations handle these states differently. Contracts should permit null/missing fields only when the consumer truly supports them.

Similarly, a number and a string with the same digits are not the same JSON type:

~~~json
{"available": 7, "backorder": false}
~~~

~~~json
{"available": "7", "backorder": "false"}
~~~

Java/Spring consumers can sometimes coerce types, yet you should never rely on implicit coercion when the contract specifies integers and booleans. When code handles monetary amounts, choose an agreed monetary representation (integer minor units or exact decimal) instead of switching arbitrarily to strings.

## 8. A Success Contract Comprises Status, Headers, and Body

Inspect every layer of the response:

| Layer | What must be decided? | Example of a risky change |
| --- | --- | --- |
| **Status** | When do 200/201/202/204 appear? | Resource-creating POST shifts from 201 to 202; consumer assumes completion. |
| **Header** | Which media type or Location does the consumer actually use? | Dropping Location when consumer reads created resource URL from header. |
| **Body shape** | Object, array, envelope, or no body? | 200 object changes to 200 array, or 204 includes JSON. |
| **Required fields** | Field names, types, nullability, formatting? | available changes from integer to string. |
| **Values/relations** | What must stay fixed, what can vary? | Returned sku differs from SKU in request path. |
| **Context** | Which provider state produces this response? | 200 interaction verified without SKU in fixture; provider returns 404. |

**Content-Type** states the content media type. When there is a JSON body, tests should check the media type supported by the consumer. Headers may carry parameters like charset; full-string matching can be too strict if the client only needs application/json. For **204 with no body**, do not require Content-Type JSON.

**Location** carries URL information, either an absolute URI or relative reference per API convention. Contracts should protect what the consumer needs: presence of Location, valid path pattern, or the client's ability to fetch the created resource.

Other headers such as ETag, Cache-Control, Retry-After, or correlation IDs should be required only if the consumer depends on them. Copying all sample headers into a pact can over-constrain the contract.

## 9. Expressing a 200 Interaction in Pact JVM

Pact describes interactions from the consumer perspective: the request checkout-service sends and the response it needs to receive. The example below uses Pact JVM DSL with JUnit 5 in a Java/Spring environment. Choose imports and build settings matching your project's Pact version.

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockSuccessPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 has stock information")
        .uponReceiving("GET returns inventory for SKU-123")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7)
            .booleanType("backorder", false)
            .stringMatcher(
                "updatedAt",
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                "2026-12-10T09:00:00Z"))
        .toPact();
}
~~~

Review these commitments carefully:

- **200** is a fixed status value; if the provider returns 201 or 204 for this interaction, verification must report a mismatch.
- **sku** must equal SKU-123, since the interaction is bound to that path.
- **available** must be an integer; 7 serves as an example returned by the mock server to client tests.
- **backorder** must be a boolean; false is an example, not a claim that every SKU is false.
- **updatedAt** must match the chosen format. The illustrative regex checks UTC shape to seconds without validating calendar dates; if the API allows other offsets, widen the format matcher to reflect the true commitment.

### Consumer test using the simulated response

~~~java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryClientPactTest {

    // Place @Pact stockSuccessPact(...) method in the same class.

    @Test
    @PactTestFor(pactMethod = "stockSuccessPact")
    void readsInventoryStock(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockResponse response = client.getStock("SKU-123");

        assertEquals("SKU-123", response.sku());
        assertEquals(7, response.available());
        assertFalse(response.backorder());
        assertNotNull(response.updatedAt());
    }
}
~~~

InventoryClient and StockResponse are application classes that must be implemented so the client makes real HTTP calls through the mock server. The test verifies client logic reading sample data, while the Pact mock server verifies the outgoing request matches the interaction. Asserting available == 7 in the consumer test **does not force production providers to always return 7**: example values in pacts drive mock server responses, whereas the **integerType** matcher governs provider verification.

Never generate a pact file without invoking the real client. Otherwise a contract may exist while the consumer remains unproven to deserialize, check statuses, and read bodies properly.

### 204 interaction in Pact

A successful DELETE interaction without a body:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact cancelReservationPact(PactDslWithProvider builder) {
    return builder
        .given("reservation RSV-701 exists and can be cancelled")
        .uponReceiving("DELETE cancels reservation RSV-701")
        .path("/api/reservations/RSV-701")
        .method("DELETE")
        .willRespondWith()
        .status(204)
        .toPact();
}
~~~

For 204, do not declare a dummy JSON body like {}. Consumer tests should confirm the client handles completion without trying to parse JSON. Provider verification must run once the corresponding state is prepared.

### How to represent 201 in Pact

For a POST creating a reservation, the contract must specify method, path, request body, **status(201)**, plus Location header and body if the consumer uses them. When Location/IDs are dynamically generated, use format matchers and supplemental tests if the consumer requires Location and reservationId to reference the same resource. If a fixture deterministically assigns RSV-701, equality against RSV-701 applies only inside controlled provider states; do not turn a test ID into a global API commitment.

## 10. Expressing It with Spring Cloud Contract

Spring Cloud Contract (SCC) can generate provider tests and consumer stubs from a DSL. The example below describes a 200 GET success:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'get_stock_success'
    request {
        method 'GET'
        url '/api/stocks/SKU-123'
    }
    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body(
            sku: 'SKU-123',
            available: 7,
            backorder: false,
            updatedAt: '2026-12-10T09:00:00Z'
        )
        bodyMatchers {
            jsonPath('$.sku', byEquality())
            jsonPath('$.available', byType())
            jsonPath('$.backorder', byType())
            jsonPath('$.updatedAt',
                byRegex('[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z'))
        }
    }
}
~~~

The body supplies sample data for stubs/tests; bodyMatchers specifies which fields require equality, type matching, or pattern matching. If the provider returns 204, the status 200 check fails even though the provider still returned a 2xx code.

Separate contract example for a successful DELETE:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'cancel_reservation_success'
    request {
        method 'DELETE'
        url '/api/reservations/RSV-701'
    }
    response {
        status 204
    }
}
~~~

Do not declare a JSON body for 204. For 201/202 contracts needing a body or Location, add them per consumer requirements. Fixed paths in these two examples serve test interactions; if the API accepts varied IDs, use request matchers/variables supported by your DSL and SCC version.

**Pact and SCC differ in roles, artifact generation workflows, and syntax.** Pact typically originates from consumer interactions verified by the provider; SCC may maintain contracts with the provider or a shared contract repo to generate tests and stubs. What they share is that **status, headers, and body must all be specified per exact interaction semantics**.

## 11. Implementing Semantic Responses in Spring Boot

A controller can return appropriate statuses via ResponseEntity:

~~~java
@RestController
@RequestMapping("/api")
class InventoryController {
    private final InventoryService service;

    InventoryController(InventoryService service) {
        this.service = service;
    }

    @GetMapping("/stocks/{sku}")
    ResponseEntity<StockResponse> getStock(@PathVariable String sku) {
        return ResponseEntity.ok(service.getStock(sku));
    }

    @PostMapping("/reservations")
    ResponseEntity<ReservationResponse> reserve(
            @RequestBody CreateReservation request) {
        ReservationResponse created = service.reserve(request);
        URI location = URI.create(
            "/api/reservations/" + created.reservationId());
        return ResponseEntity.created(location).body(created);
    }

    @DeleteMapping("/reservations/{id}")
    ResponseEntity<Void> cancel(@PathVariable String id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

In this example:

- GET returns **200** and a StockResponse object (serialized to JSON by Spring per configuration).
- POST returns **201**, Location, and a ReservationResponse object.
- DELETE returns **204**, serializing no body.

StockResponse, ReservationResponse, CreateReservation, and InventoryService are application components omitted here to focus on the HTTP contract. Request validation, error handling, transactions, and authorization must be designed separately.

### Testing the provider with MockMvc

Controller tests catch Spring returning wrong statuses or content types before provider verification runs:

~~~java
@Test
void getStockReturns200AndJson() throws Exception {
    mockMvc.perform(get("/api/stocks/SKU-123")
            .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
        .andExpect(jsonPath("$.sku").value("SKU-123"))
        .andExpect(jsonPath("$.available").isNumber())
        .andExpect(jsonPath("$.backorder").isBoolean());
}

@Test
void cancelReturns204WithoutBody() throws Exception {
    mockMvc.perform(delete("/api/reservations/RSV-701"))
        .andExpect(status().isNoContent())
        .andExpect(content().string(""));
}
~~~

These tests assume fixtures/mocked services supply the right state. They serve as a provider verification layer; **they do not replace** Pact provider verification or SCC-generated tests because integration contracts must still originate from consumer needs and be checked against shared artifacts.

## 12. Provider State: Status Depends on Request Conditions

In contract testing, one cannot simply state "GET always returns 200." When the SKU exists, GET may return 200; when absent, the same endpoint may return 404. Success contracts must be tied to appropriate inputs and states.

For example:

| Interaction | Prepared state | Expectation |
| --- | --- | --- |
| GET /api/stocks/SKU-123 | SKU-123 exists | 200 + stock JSON object. |
| POST /api/reservations | SKU-123 has sufficient stock and payload is valid | 201 + created reservation info. |
| POST /api/stock-reports | Valid request; API designed for async processing | 202 + job info if committed. |
| DELETE /api/reservations/RSV-701 | RSV-701 exists and can be cancelled | 204, no body. |

Without setting up the right state, the provider may return 404/409/422 instead of the expected success response. That alone does not mean the status contract is wrong; check the fixture first. Conversely, never loosen contracts to "accept any 2xx" just to make tests pass.

### Isolating data for verification

For Spring providers, dedicate a separate test database/schema or resettable fixtures. Each provider state must establish reproducible conditions: SKU stock levels, created reservations, hold rules. Avoid stock counts mutated by other tests, avoid execution-order dependencies, and avoid deleting shared environment data.

For POST resource creation, if IDs are randomly generated, consider appropriate matchers or configure deterministic IDs in state/test fixtures. If multiple interactions touch the same reservation, ensure each interaction gets its own isolated state per verification execution.

## 13. Which Changes Break Success Contracts?

Suppose the consumer uses contracts of 200 for GET, 201 for POST, and 204 for DELETE as shown above.

| Provider change | Assessment | Reason |
| --- | --- | --- |
| GET stock stays 200, available changes from 7 to 5 | Usually compatible | If matcher expects integer, value may vary. |
| GET 200 but available becomes string "5" | Breaking | Consumer reads integer; JSON type changed. |
| GET 200 but field available renamed to quantity | Breaking | Consumer cannot find old field. |
| GET 200 but JSON object wrapped in data | Potentially breaking | JSON path shifts from $.available to $.data.available. |
| GET 200 and field warehouseName added | Usually compatible | Provided consumer ignores unknown fields and decoder allows them. |
| Empty GET list shifts from {"items":[]} to 204 | Potentially breaking | Consumer expects an object containing an array. |
| Resource-creating POST changes 201 to 200 | Potentially breaking | Consumer may rely on 201 status and Location. |
| POST returns 201 but drops Location | Breaking if consumer uses Location | Consumer loses URL to fetch created resource. |
| Async POST shifts 202 to 201 | Potentially breaking | "Creation completed" differs semantically from "accepted." |
| DELETE changes 204 to 200 with {"ok":true} | Potentially breaking | Client may expect only 204 or not read a body. |
| DELETE stays 204 but attaches {} to body | Violates 204 semantics | 204 responses must not carry a content body. |

**"Potentially breaking"** means evaluate against consumer behavior and API agreements rather than merely noting both statuses are 2xx. If a consumer intentionally handles multiple statuses, contracts should include matching interactions. Avoid assuming all success codes are interchangeable.

### Choosing status matchers

Status in an interaction is normally a **specific** value such as 200 or 201. Relaxing it to "any 2xx code" can be overly permissive because:

- 200 with JSON and 204 without body require different response-reading logic.
- 201 and 202 differ in whether the resource was created or merely accepted.
- Clients may branch explicitly on specific statuses.

Declare each meaningful success interaction individually instead of erasing semantics by checking only the numeric range 200–299.

## 14. Integrating Contracts into CI/CD Workflows

With **Pact**:

1. Consumer CI runs Pact tests with the real Java/Spring client to generate pact files covering the 200, 201, 202, and 204 interactions the consumer uses.
2. Publish pacts with checkout-service's version/commit to **Pact Broker**.
3. Provider CI fetches matching pacts, prepares each provider state, and runs provider verification against the real inventory-service; records verification results tied to the provider version.
4. Before deployment, use **can-i-deploy** to check version compatibility with the target environment. After deployment, record deployed versions per team workflow.

With **Spring Cloud Contract**, contract DSL generates provider tests and consumer stubs. Manage contract/stub versions and run them alongside matching application versions. Never assume the latest stub always matches the provider currently running in production.

In both approaches, quality comes from keeping **status + headers + body + state** aligned. Pact Broker or pipelines cannot catch an omitted condition if neither consumer nor provider tests ever described it.

### Root-causing red tests

- **Wrong status**: inspect method, path, test state, controller mappings, and service outcomes. For instance, a 404 may stem from failing to seed the SKU in provider state.
- **Right status, wrong body**: inspect DTOs, Jackson serialization, JSON paths, nulls, and matchers.
- **Right status/body, wrong header**: inspect content negotiation, Location, and how Spring configures ResponseEntity.
- **Green on consumer, red on provider**: mock responds per pact, whereas provider fails to satisfy the pact or state setup is wrong.
- **Green on both sides yet consumer fails in production**: investigate uncontracted statuses/fields/branches, mismatched deployed consumer-provider versions, or real data outside modeled cases.

Never resolve status errors by relaxing expectations to "any 2xx." Diagnose whether the mismatch reveals a real breaking change or a fixture/configuration issue.

## 15. Practice: Designing Successful Responses for a Reservation API

Define contracts for three actions:

**A. Read reservation**

~~~http
GET /api/reservations/RSV-701
~~~

When the reservation exists, the consumer needs ID, SKU, quantity, and status for display.

**B. Create reservation**

~~~http
POST /api/reservations
Content-Type: application/json

{"sku":"SKU-123","quantity":2}
~~~

Provider finishes creating the reservation, and the consumer needs a path to retrieve it later.

**C. Cancel reservation**

~~~http
DELETE /api/reservations/RSV-701
~~~

On successful cancellation, the consumer needs no body.

One design option:

| Action | Expected status | Key headers | Contracted body |
| --- | --- | --- | --- |
| A. GET | 200 | Content-Type JSON | Object with reservationId, sku, quantity, status. |
| B. POST | 201 | Location pointing to created reservation; Content-Type JSON if body present | Object confirming creation, ID, and status; ID may vary. |
| C. DELETE | 204 | Do not require Content-Type JSON | No body. |

Next, reason through these scenarios:

1. Provider returns **200** for GET with quantity as "2". What should verification do if the consumer DTO expects an integer?
2. Provider returns **201** for POST where Location holds a different ID than the body. Are two independent regex matchers enough to prove consistency?
3. Provider returns **204** for DELETE along with body {}. Does that obey HTTP semantics?
4. Should GET on an empty reservation list return 200 with empty items or 204? Base your answer on the published contract and consumer deserialization.
5. Provider returns **202** for POST instead of 201 because it moved to async processing. Which consumer flow must change before accepting the new contract?

Reference hints: (1) fails if the field must be an integer; (2) insufficient, relational checking between the two values is needed; (3) no; (4) follow the committed form, typically keeping 200 with an empty list structure if the consumer expects a list; (5) consumer must handle pending states, result polling, and eventual processing failure.

## 16. Takeaways

- **Status is part of the contract**, not just a "success" label. Pick 200, 201, 202, or 204 based on actual API behavior and what the consumer must know.
- **201** denotes resource creation; **202** denotes acceptance for processing; **204** succeeds with no response body.
- When a response has a body, specify **JSON shape**, fields, data types, formats, nullability, and critical values. Headers like Content-Type and Location must also be verified when the consumer depends on them.
- Each success interaction needs matching **request and provider state**; test data must be isolated and reproducible.
- Use Pact or Spring Cloud Contract to verify both **consumer** and **provider**; version artifacts and gate incompatible deployments in CI/CD pipelines.

Properly designing status codes and response structures helps checkout-service know accurately **what happened after a request**, while allowing inventory-service to evolve without accidentally breaking how consumers process data.
