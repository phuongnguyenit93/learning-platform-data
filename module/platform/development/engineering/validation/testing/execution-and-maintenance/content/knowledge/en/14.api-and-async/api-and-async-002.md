# Reconciling Status, Headers, Body, and Side Effects

An API can return the right HTTP status yet have a wrong body, return a valid body yet lack a required header, or respond successfully while downstream data and side effects are never created. For asynchronous APIs, the response may also merely confirm that the request was accepted; actual work and side effects occur later. Therefore, API testing must evaluate the entire contract and system state instead of stopping at a single assertion on the status code.

**Reconciling status, headers, body, and side effects** means checking consistency across four layers of a request's outcome: the HTTP status code, metadata in response headers, response body content, and observable changes outside the response such as database records, events, messages, or notifications. For asynchronous flows, you must also verify state transitions from accepted/queued to completed or failed and when side effects become observable.

This lesson presents how to determine the expected contract, choose appropriate assertions, check synchronous and asynchronous responses, verify side effects, handle retries/idempotency, and preserve evidence so results are reproducible.

After this lesson, learners will be able to:

- Explain the meaning of HTTP statuses and reconcile them with business states.
- Inspect headers for content type, location, caching, retries, authentication, and tracing.
- Verify response bodies against schemas, data types, required fields, and business rules.
- Reconcile responses with committed data and emitted side effects.
- Distinguish synchronous completion responses from accepted responses in asynchronous APIs.
- Verify job status, polling, callbacks, events, and message delivery.
- Verify idempotency and behavior when clients retry requests.
- Design negative tests to ensure failing requests do not produce unintended side effects.
- Collect logs, correlation IDs, and sufficient evidence for defect investigation.

## 1. Four result layers to reconcile

A single API request can produce multiple related outcomes. Each layer answers a different question.

| Layer | Question | Example |
|---|---|---|
| HTTP status | At what protocol level did the server handle the request? | 201 Created, 202 Accepted, 409 Conflict |
| Response headers | How is the response described, routed, cached, or traced? | Content-Type, Location, ETag, Retry-After |
| Response body | What data or error information did the server return? | order ID, status, amount, error code |
| Side effects | What changes did the request make to the system? | Database row, event, message, audit record |

All four layers must conform to the same contract. For example, an order creation API returns `201 Created` and a body containing the order ID. The `Location` header should point to that order resource. The database must hold the corresponding order in its defined state. If the business logic emits an `OrderCreated` event, the event must reference the same order ID and carry the matching correlation ID.

For asynchronous APIs, a `202 Accepted` status may accompany a job ID and a tracking URL. In that case, do not require the order to be completed immediately when the response is returned. Instead, the test must inspect the job status and side effects after the work reaches a terminal state per the contract.

### 1.1. Reconcile by relationship, not just individual values

Example of a response that passes isolated assertions yet is still wrong:

- Status is 201.
- Content-Type is `application/json`.
- Body has `id = ORD-100`.
- Database has an order, but its ID is `ORD-101`.
- An event is emitted with ID `ORD-102`.

Each piece looks valid on its own, yet they do not describe the same operation. Tests must cross-check linking keys such as resource ID, request ID, correlation ID, and idempotency key to confirm end-to-end consistency.

### 1.2. Distinguish protocol from business semantics

HTTP status describes request handling at the HTTP layer. The body may contain a business state such as `PENDING`, `APPROVED`, or `REJECTED`. These two states are related but not necessarily identical.

Examples:

- HTTP 200 with body `paymentStatus = "DECLINED"`: the request was processed successfully and the business outcome is a declined payment.
- HTTP 202 with body `jobStatus = "QUEUED"`: the request was accepted but is not yet finished.
- HTTP 409 with body `code = "ORDER_ALREADY_CANCELLED"`: the operation conflicts with the current state.
- HTTP 500 with a Problem Details body: the server encountered an error while handling the request.

Do not assume every unsuccessful business outcome must use HTTP 4xx or 5xx. Follow the API contract and verify both status and business state.

## 2. Define the expected contract before writing tests

Before sending a request, know what a valid response looks like and which side effects are allowed to occur.

### 2.1. Sources of expected results

The expected contract can come from:

- Managed OpenAPI specifications or API schemas.
- User story acceptance criteria.
- Endpoint design documentation.
- Approved business rules.
- Event schemas and message contracts.
- Security, caching, and retry policies.
- Verified contract tests.

Do not mechanically use the system's current response as the expected result. If the implementation is buggy, snapshotting the implementation can cause tests to validate defects.

### 2.2. Build a response contract matrix

Each endpoint should have a matrix covering primary cases:

| Case | HTTP status | Headers to check | Body to check | Side effect |
|---|---|---|---|---|
| Resource created successfully | 201 | Content-Type, Location | ID, state, returned data | Exactly one resource created |
| Accepted for background processing | 202 | Content-Type, Location or monitor URL if specified by contract | Job ID, initial state | Job or message created |
| Read resource | 200 | Content-Type, ETag/cache if applicable | ID and attributes | No new data created |
| Invalid request | 400 or 422 per contract | Content-Type | Error code and validation details | No resource created |
| Unauthenticated | 401 | WWW-Authenticate if applicable | Error body per contract | No business logic executed |
| Insufficient permissions | 403 | Headers per security contract | Error code | No resource modified |
| State conflict | 409 | Content-Type | Conflict code | No unauthorized side effect |
| Rate limited | 429 | Retry-After if present | Error details | Rejected request is not processed unintentionally |
| Server error | 5xx | Request/correlation ID if present | Safe error response | No partial state left outside contract |

Specific statuses and headers must follow the API contract. For example, one API might use 400 for all validation errors or 422 for semantically unprocessable content. Tests must lock in the agreed choice rather than imposing one universal convention on every system.

### 2.3. Specify expected and forbidden side effects

For each case, document:

- Which resources are created, updated, or deleted.
- Expected record counts.
- Before and after states.
- Which events/messages must be emitted.
- Which external systems are called.
- Which side effects must strictly not occur.
- When side effects are considered complete.
- How test data is cleaned up.

For failing requests, the absence of side effects is often a critical part of the contract. For instance, an order creation request missing a shipping address must not create a draft order, emit an `OrderCreated` event, or deduct inventory unless the contract specifies those behaviors.

## 3. Reconciling HTTP status

### 3.1. Common statuses in APIs

| Status | Typical Meaning | What to Verify |
|---|---|---|
| 200 OK | Request processed successfully | Body and side effects match the operation |
| 201 Created | Resource created successfully | Resource ID, Location, and created data |
| 202 Accepted | Accepted for processing, completion not guaranteed yet | Job ID, monitor URL, and processing state |
| 204 No Content | Succeeded, no response body returned | Empty body; correct side effects |
| 301/302/307/308 | Redirect | Location and redirect policy |
| 304 Not Modified | No need to retransmit representation | Cache validators and body per HTTP rules |
| 400 Bad Request | Request invalid syntactically or structurally | Error details and no unauthorized side effects |
| 401 Unauthorized | Missing or invalid authentication credentials | WWW-Authenticate if applicable |
| 403 Forbidden | Identity known but action not permitted | No data leaked or operation performed |
| 404 Not Found | Resource or endpoint not found | No information disclosed beyond policy |
| 405 Method Not Allowed | Method unsupported for the resource | Allow header if applicable |
| 409 Conflict | Conflicts with current state | Conflict code and data state |
| 412 Precondition Failed | Request preconditions such as If-Match not met | Newer changes not overwritten |
| 415 Unsupported Media Type | Request media type unsupported | Error body and payload not processed |
| 422 Unprocessable Content | Syntactically valid content but semantically invalid | Validation details |
| 429 Too Many Requests | Rate limit exceeded | Retry-After if provided by contract |
| 500 Internal Server Error | Unexpected server error | Error ID, no stack trace leaked |
| 502/503/504 | Gateway error, service temporarily unavailable, or timeout | Retry policy and side effect state |

### 3.2. Do not check status codes alone

An assertion such as:

~~~java
assertEquals(201, response.statusCode());
~~~

verifies only the status. It does not prove the resource was created properly, `Location` points correctly, the body matches the schema, or an event was emitted.

Use status as a starting point, then verify the remaining parts per the contract. For status 204, do not attempt to parse a JSON body if the contract requires no content. For status 202, verify the accepted state and tracking mechanism instead of demanding immediate final results.

### 3.3. Check consistency between HTTP status and body

If the body has a `status` or `code` field, understand what that field describes:

- `status` may represent a business state.
- `code` may be a stable error code for clients.
- For Problem Details, the `status` property if provided should match the actual HTTP status.
- Do not equate HTTP status with business state when they belong to different domains.

For example, HTTP 200 and body `status = "DECLINED"` can be valid if the API returns payment outcomes as normal business results. Tests must check the contract's exact definitions.

### 3.4. Status with redirects or caching

If a client follows redirects automatically, a test might only observe the final status and miss the initial redirect response. When verifying 302/307/308, configure the client not to auto-follow or inspect the redirect history.

With `304 Not Modified`, the response returns no new representation; tests must verify `ETag`/`Last-Modified` and cache behavior. Do not apply the same body assertions as a normal 200 response.

## 4. Reconciling response headers

Headers carry metadata controlling how clients interpret, cache, route, authenticate, and trace responses. Not every header needs checking on every endpoint. Pick headers meaningful to the contract.

### 4.1. Content-Type

`Content-Type` describes the media type of the response body. Examples:

- `application/json`
- `application/problem+json`
- `application/xml`
- `text/csv`

Check the media type rather than comparing rigid header strings if charset or parameters may vary. Media type names are case-insensitive under HTTP media type rules.

Example:

~~~java
assertNotNull(response.getContentType());
assertTrue(
    response.getContentType().toLowerCase().startsWith("application/json")
);
~~~

If the API returns errors using Problem Details, the media type can be `application/problem+json`; tests should not force all error responses to be `application/json` if the contract specifies a distinct type.

### 4.2. Location

With `201 Created`, `Location` typically points to the newly created resource. With `202 Accepted`, `Location` may point to the processing status tracking resource if the contract chooses that approach.

Verify:

- The header exists when required by contract.
- The URL belongs to the right host/base path.
- The resource ID in the URL matches the ID in the body.
- Clients can access the resource via that URL.
- The URL contains no tokens or sensitive data.

Do not check only that `Location` is non-null. A syntactically valid URL pointing to the wrong resource is still a defect.

### 4.3. Retry-After

`Retry-After` may appear in 429 or 503 responses to guide clients on when to retry. The value can be a number of seconds or an HTTP-date in a format supported by HTTP.

Tests must verify:

- The header is present when required by contract.
- The value is parseable.
- The value falls within policy bounds.
- Clients do not retry earlier than agreed rules.
- Retries do not cause duplicate side effects.

Do not assert an absolute timestamp if the server configures it dynamically. Check a range or parse it into a relative interval.

### 4.4. WWW-Authenticate, Allow, and conditional headers

- `WWW-Authenticate`: authentication challenge in 401 responses per auth mechanism.
- `Allow`: HTTP methods supported when the server returns 405.
- `ETag`: validator for a representation.
- `Last-Modified`: timestamp when the representation was modified.
- `Cache-Control`: caching policy.
- `Vary`: request headers affecting cached representations.

For example, a test updating a resource with `If-Match` should check:

1. GET returns `ETag`.
2. PUT/PATCH sends the matching `If-Match`.
3. If `ETag` is stale, the server returns 412 per contract.
4. Newer data is not overwritten.
5. A new `ETag` changes after a successful update if the representation changed.

### 4.5. Tracing and security headers

Headers like `X-Request-ID`, `X-Correlation-ID`, or `traceparent` help connect requests with logs and traces. Header names depend on the system. Tests should verify IDs are returned or propagated end-to-end per contract.

Some security headers that may require checking on web/API responses:

- `Strict-Transport-Security`.
- `X-Content-Type-Options`.
- `Content-Security-Policy` when an endpoint serves browser content.
- `Cache-Control` for responses containing sensitive data.
- `Set-Cookie` with `Secure`, `HttpOnly`, and `SameSite` as required.

Do not impose every security header on every type of API. Check according to deployment surface and actual policy.

### 4.6. Avoid brittle assertions on headers

Do not compare exact values of headers that vary by time or infrastructure, such as `Date`, `Server`, or a newly generated request ID. Check format, presence, range, or required relationships instead.

Header names are case-insensitive. Some headers may appear multiple times or be combined per rules. Tests should use the HTTP client's header parser API rather than manually parsing raw text with naive assumptions.

## 5. Reconciling response bodies

### 5.1. Check schema and data types

The body must be verified against the schema:

- Required fields are present.
- Data types are correct.
- Enum values belong to the allowed set.
- Null and missing are distinguished if specified by the contract.
- Arrays have appropriate cardinality and elements.
- Nested objects have the right structure.
- Date, time, currency, and ID formats are valid.

Do not check only one key field and ignore the rest of the structure. However, do not assert every single field strictly if the API permits adding non-breaking fields.

### 5.2. Missing, null, and empty

These three states are not equivalent:

- Field absent from JSON.
- Field present with value `null`.
- Field present with an empty string or empty array.

For example, `middleName` might be omitted when unknown, whereas `items: []` represents a known list that currently has no elements. The contract must specify which cases are valid.

### 5.3. Monetary amounts and decimals

Do not compare monetary amounts using floating-point if the API represents exact decimal numbers. Use a decimal type or string/`BigDecimal` comparison per contract.

JSON example:

~~~json
{
  "currency": "VND",
  "total": 180000,
  "discount": 20000
}
~~~

If the API returns integers in the minor currency unit, tests must understand that unit. If it returns decimal strings, do not parse to `double` and compare with naive equality.

### 5.4. Error bodies

Error responses should have stable error codes for client handling. They may use Problem Details per RFC 9457 with media type `application/problem+json` and common properties such as `type`, `title`, `status`, `detail`, and `instance`.

Tests must verify:

- HTTP status is right.
- `Content-Type` is Problem Details if required by contract.
- `status` in the body matches the HTTP status when present.
- `type` or error code accurately identifies the error category.
- `detail` does not leak stack traces, SQL, secrets, or personal data.
- `instance` or request ID supports tracing if provided.

Do not assert exact `detail` phrasing if copy may be edited. Prioritize stable code/type, required fields, and safety conditions.

### 5.5. Pagination and sorting

For list responses, verify:

- `items` or `content` has the right structure.
- Page/size/totalElements or cursor is accurate.
- Item ordering matches the sort contract.
- Next/previous links if provided by the API.
- No duplicate or skipped items across pages.
- Total count and content match fixture data.

If data is inserted concurrently, offset pagination results can shift. Tests must use isolated datasets or appropriate cursor semantics.

## 6. Reconciling status, headers, and body in one test

A good response test clearly expresses each element to verify and the relationships between them.

Example using REST Assured and JUnit:

~~~java
Response response =
    given()
        .contentType("application/json")
        .header("Idempotency-Key", idempotencyKey)
        .body(createOrderRequest)
    .when()
        .post("/orders");

assertEquals(201, response.statusCode());
assertTrue(response.getContentType().contains("application/json"));

String orderId = response.jsonPath().getString("id");
assertNotNull(orderId);
assertEquals("CREATED", response.jsonPath().getString("status"));
assertEquals(180000, response.jsonPath().getInt("total"));

String location = response.getHeader("Location");
assertNotNull(location);
assertTrue(location.endsWith("/orders/" + orderId));
~~~

This is an illustrative example; appropriate fixtures, imports, and client configuration for the project are required. Expected values must come from requirements or defined test data.

### 6.1. Organize assertions by layer

Assertions can be grouped into categories:

- Transport: status and headers.
- Representation: body schema and fields.
- Business: state, amounts, business rules.
- Side effect: database, events, and integrations.
- Traceability: request ID and correlation ID.

Grouping makes reports easier to triage. Do not lump dependent steps into a single assertion block if a failure in an earlier step prevents later steps from executing safely.

### 6.2. Verify IDs end-to-end

After extracting the ID from the body:

1. Compare with the ID in `Location`.
2. Query the resource via the GET endpoint.
3. Verify the database record if the test has access and goals require it.
4. Check that events/messages carry the same resource ID.
5. Check that correlation IDs connect requests with logs and events.

A well-formed response whose IDs do not match is a consistency defect.

## 7. Verifying side effects in the system

Side effects are changes or actions triggered by a request. They may live in the database or external systems.

### 7.1. Common types of side effects

| Side effect | Example | Evidence |
|---|---|---|
| Database write | Order created, balance updated | Query by ID/run namespace |
| Event publish | OrderCreated, PaymentAuthorized | Event envelope and correlation ID |
| Queue message | Job placed onto a queue | Message metadata or consumer observation |
| Audit record | Change history recorded | Audit row and actor |
| Notification | Email/SMS/push sent | Sandbox sink or notification record |
| External API | Payment/shipping provider called | Mock server, sandbox transaction ID |
| Cache update | Cache invalidated or refreshed | Cache state or subsequent response |
| File/object storage | Invoice PDF generated | Object ID, checksum, metadata |
| Scheduled job | Background task created | Job record and processing state |

Not every side effect needs to be checked in every test. Select side effects belonging to the endpoint contract and risks to control.

### 7.2. Verify database state

If an API returns 201 without creating a record, response and persistence are inconsistent. If an API returns 400 yet creates a record, a failing request may have left partial data behind.

To verify:

- Use a unique ID per test.
- Query the right schema/tenant.
- Check status and key fields.
- Confirm record counts.
- Use an independent transaction/connection if verifying commit behavior.
- Clean up per test ownership.

In HTTP integration tests, the test's transaction usually does not wrap the server's transaction. Do not rely on test client rollback to remove data already committed by the server.

### 7.3. Verify events and messages

If an endpoint must emit an event, check:

- Event type and schema version.
- Aggregate/resource ID.
- Unique event ID.
- Correlation ID or causation ID.
- Timestamp and sequence/version if present.
- Payload matches committed business state.
- Events are emitted only when contract conditions are met.
- No duplicate events emitted outside idempotency policy.

If the system uses a transactional outbox, a test can verify the outbox row is written in the same transaction as business data. Another test can verify the publisher turns outbox records into messages. Separating these boundaries helps pinpoint whether a defect lies in data persistence or message publishing.

### 7.4. Side effects and atomicity

An API might update the database and then fail when sending a message. If the contract requires both actions to be consistent, the system needs mechanisms such as a transactional outbox, retries, or compensation.

Tests should verify post-failure state:

- Was business data committed?
- Was an outbox record created?
- Can the message be republished?
- Does a client retry create duplicates?
- Is there an intermediate state requiring recovery?

Do not assume a database transaction can roll back emails, HTTP calls, or messages already accepted by a broker. Those systems require separate coordination mechanisms.

## 8. Reconciling side effects with responses in synchronous APIs

Synchronous APIs typically return results after completing primary processing per the contract. However, some side effects may run after the response. Tests must know the exact completion boundary committed to.

### 8.1. Identify the completion boundary

For example, an order creation endpoint might commit to:

- The order is written to the database.
- The outbox event is written in the same transaction.
- Confirmation email will be sent asynchronously afterward.

In this case, a 201 response guarantees the order and outbox record are committed, but not necessarily that the email has reached an inbox. Tests should verify order/outbox synchronously, while emails use a separate test or sandbox sink with eventual conditions.

### 8.2. Check side effect ordering

If the contract requires the order to be committed before emitting `OrderCreated`, tests must verify consumers do not observe events referencing a non-existent order. Event consumer tests, outbox records, or traces can establish ordering.

Do not use fixed sleeps to wait for side effects when you can poll state or await events with a finite timeout.

### 8.3. Negative tests for invalid requests

For example, a request missing a required field:

- Returns 400/422 per contract.
- Body contains the right error code.
- `Content-Type` is right.
- No order is created.
- No inventory is reserved/deducted.
- No success audit entry is recorded unless policy requires it.
- No `OrderCreated` event is emitted.

Negative tests must query side effects by run ID or dedicated test data so they do not confuse pre-existing data.

## 9. Testing asynchronous APIs

### 9.1. Accepted does not mean completed

Asynchronous APIs typically accept a request, create a job or message, and return a response before the work finishes.

Example:

~~~http
POST /reports
HTTP/1.1
202 Accepted
Content-Type: application/json
Location: /jobs/job-100
~~~

~~~json
{
  "jobId": "job-100",
  "status": "QUEUED"
}
~~~

The response confirms the request was accepted per contract. It does not prove the report was generated or notification was sent.

### 9.2. Job states

A job may pass through these states:

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> RETRYING
    RETRYING --> RUNNING
    RETRYING --> FAILED
    COMPLETED --> [*]
    FAILED --> [*]
~~~

State names and transitions depend on the API. Some systems include `CANCELLED`, `EXPIRED`, or `PARTIALLY_COMPLETED`. The contract must define terminal states and corresponding side effects.

### 9.3. Bounded status polling

If the API exposes a monitor URL, clients can poll to track progress:

1. Send the job creation request.
2. Confirm 202 and job ID.
3. Extract the tracking URL from the body or `Location`.
4. Poll at bounded intervals.
5. Stop when the job reaches a terminal state.
6. Verify side effects after completion state.

Example with Awaitility:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Response status = given().get(statusUrl);
        assertEquals(200, status.statusCode());
        assertEquals("COMPLETED", status.jsonPath().getString("status"));
    });
~~~

This is an illustrative example. Timeouts must be configured according to SLAs and actual system processing speeds. On timeout, save the last state, job ID, and correlation ID for investigation; do not report only "test timeout".

### 9.4. Verify side effects after job completion

Once the job reaches `COMPLETED`, check the outcomes promised by the contract:

- File/report exists and has valid metadata.
- Database record holds the completed state.
- Result event is emitted.
- Notification is recorded in the test sink.
- Job record references the right output.
- Resource ID in the output matches the request.

If job status `COMPLETED` is updated before outputs are ready, the API may have a race condition. The contract must define whether `COMPLETED` means all outputs are accessible or only that the worker finished its processing step.

### 9.5. Failed jobs

If a job reaches `FAILED`:

- Inspect the status endpoint and error code.
- Verify error details do not expose internals.
- Check whether intermediate data is cleaned up or retained per policy.
- Verify no success event is emitted.
- Check retry count and final state.
- Save worker logs and correlation ID.

A `FAILED` job does not necessarily mean zero side effects occurred. One step may have committed before a later step failed. Tests need to know whether the contract permits partial results or requires rollback/compensation.

## 10. Callbacks, webhooks, and message consumers

### 10.1. Callbacks and webhooks

An API may return 202 and later send a callback when processing completes. Tests must verify:

- The callback is sent to the test/sandbox endpoint.
- Signature or authentication is valid.
- Payload contains the right job ID/resource ID.
- Callbacks are sent only within configured retry counts and policies.
- Consumers handle callbacks idempotently.
- Failing callbacks are retried or routed to a dead-letter queue per policy.

Do not use real public endpoints in tests if there is risk of sending external data or notifications. Use mock servers, internal callback receivers, or sandboxes.

### 10.2. Message consumers

If the API puts messages onto a broker, tests can verify:

- Messages are published to the right topic/queue.
- Keys, headers, and schema are right.
- Correlation ID is preserved.
- Consumers receive messages and update state.
- Ack/nack and retries comply with the contract.
- Duplicate messages do not create duplicate side effects.

At-least-once delivery can cause consumers to receive the same message multiple times. Tests must verify consumer idempotency rather than assuming the broker delivers once only.

### 10.3. Dead-lettering and retries

When a message cannot be processed, the system may retry and then move it to a dead-letter queue. Tests should establish:

- Maximum retry count.
- Backoff intervals.
- Which errors are retryable and which are not.
- Job status once retries are exhausted.
- Metadata retained in the dead-letter message.
- Safe replay mechanisms.

Do not assert exact retry timestamps if schedulers have jitter/latency; verify attempt count, state, and bounds per contract.

## 11. Idempotency and request retries

### 11.1. Why test idempotency?

Clients may resend requests due to timeouts, lost responses, or automatic retries. If the server processed the first request but the response was lost, a second request can create duplicates unless the API enforces idempotency.

Some APIs use `Idempotency-Key` or a request token. Exact rules must be documented in the contract.

### 11.2. Testing the same idempotency key

With the same key and same payload, tests can expect:

- No additional resources created.
- The second response returns the stored result or equivalent state per contract.
- Consistent resource ID.
- Only one business operation executed.
- Events or messages are not duplicated outside policy.

### 11.3. Same key with a different payload

If a client reuses a key with a different payload, the API may return `409 Conflict` or another contract-defined error. Tests must verify the second request does not overwrite the first outcome or create extra side effects.

### 11.4. Retrying after an ambiguous timeout

If a client times out, it cannot know for certain whether the server processed the request. Testing workflow:

1. Send a request with an idempotency key.
2. Simulate a lost response or client-side timeout.
3. Resend the exact same request with the same key.
4. Verify only one business resource exists.
5. Check event/message count and final state.
6. Reconcile request ID, idempotency key, and correlation ID.

Do not use two different keys if the goal is testing idempotent retries of the same operation.

## 12. Designing negative tests and checking for zero side effects

Negative tests do more than assert an error status. They must prove the system refrained from forbidden actions.

| Case | Expected Response | Side Effects to Check |
|---|---|---|
| Missing required field | 400/422 per contract | No record created |
| Invalid token | 401 | No business operation executed |
| Insufficient permissions | 403 | No unauthorized resource read/write |
| Non-existent resource | 404 | No fallback resource created |
| Disallowed state | 409 | No state transition |
| Wrong media type | 415 | Payload not processed |
| Rate limited | 429 | No operation created outside policy |
| Dependency error before commit | 5xx or contract-defined status | No unintended partial data left |

### 12.1. Check before-and-after state

To confirm no side effects occurred, capture a baseline before the request:

- Record count within the test namespace.
- Resource state.
- Outbox/event count by correlation ID.
- Message count or test consumer observations.
- Related audit entries.
- External call count from mock servers.

After the request, compare against the baseline and check only the test's scope. Do not count entire tables in shared environments where other tests may write concurrently.

### 12.2. Distinguish no side effects from delayed side effects

In asynchronous systems, seeing no event immediately after a response does not prove no event will be emitted. Tests must wait within a reasonable bound or inspect outbox/job state per contract.

For negative tests, clarify whether invalid requests are enqueued before validation completes. If the contract forbids side effects, check after a controlled synchronization window along with evidence from queues/outbox.

## 13. Avoiding flaky tests in asynchronous checks

### 13.1. Do not use fixed sleeps as proof of completion

Weak example:

~~~java
void waitsForJob() throws InterruptedException {
Thread.sleep(5000);
assertEquals("COMPLETED", jobRepository.findById(jobId).get().status());
}
~~~

A job may finish in 100 ms or take over 5 seconds. Fixed sleeps make tests slow when jobs are fast and flaky when jobs are slow.

Prefer conditional polling with a finite timeout, recording elapsed time and observed states.

### 13.2. Timeouts must be grounded in SLAs

Set timeouts by test type and environment. Smoke tests may use short limits; integration tests depending on queues or external sandboxes may need longer limits. Document:

- Total timeout.
- Poll interval.
- Worker retry count if applicable.
- Expected processing duration.
- Final state on timeout.

Do not keep raising timeouts just to make tests pass when the root cause is a deadlock, queue backlog, or hung worker.

### 13.3. Dedicated data and correlation IDs

Each test should use its own resource IDs, idempotency keys, and correlation IDs. This helps:

- Separate the test's messages from others.
- Prevent consumers from processing the wrong data.
- Prevent one test from cleaning up another test's data.
- Trace requests across API, database, broker, and worker.
- Identify duplicate events within an operation.

### 13.4. Synchronize tests with consumers

If a test reads messages from a broker, use a test consumer or harness capable of awaiting messages by correlation ID. Avoid polling a shared queue and grabbing the first message, as it may belong to another test.

After verification, ack or clean up messages via test mechanisms; do not strip messages needed by production-like consumers if sharing an environment.

## 14. End-to-end example: order creation and event emission

Suppose `POST /orders` creates an order, writes an outbox event, and returns `201 Created`.

### 14.1. Expected contract

- Status: 201.
- Content-Type: `application/json`.
- Location: `/orders/{orderId}`.
- Body includes ID, status `CREATED`, and total amount.
- Database contains the exact order in the test namespace.
- Outbox contains one `OrderCreated` event for that order ID.
- Event has a correlation ID matching the request.
- No event emitted if validation fails.

### 14.2. Execution and response verification

~~~java
String correlationId = UUID.randomUUID().toString();

Response response =
    given()
        .contentType("application/json")
        .header("X-Correlation-ID", correlationId)
        .body(request)
    .when()
        .post("/orders");

assertEquals(201, response.statusCode());

String orderId = response.jsonPath().getString("id");
assertNotNull(orderId);
assertEquals("CREATED", response.jsonPath().getString("status"));

String location = response.getHeader("Location");
assertNotNull(location);
assertTrue(
    location.endsWith("/orders/" + orderId)
);
~~~

### 14.3. Verifying persistence and events

After the request completes per contract:

- Query the order by order ID and test tenant.
- Confirm total amount and status.
- Query the outbox by aggregate ID or correlation ID.
- Confirm event type and schema version.
- Confirm only one event exists for the operation.
- If publishing is asynchronous, await the message in a test consumer by correlation ID.

If the outbox row is committed alongside the order, outbox verification can happen right after the response. Whether the broker received the message is a separate step requiring its own test or awaiting delivery.

### 14.4. Invalid request

Send a request missing customer ID:

- Check status 400/422 per contract.
- Check error code and `Content-Type`.
- Verify no order exists.
- Verify no outbox event exists.
- Verify no inventory reservation exists.
- Save request ID and filtered error trace.

## 15. End-to-end example: asynchronous report creation

Suppose `POST /reports` accepts requests and returns 202.

### 15.1. Initial response

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /jobs/job-qa-42
Retry-After: 2
X-Correlation-ID: corr-qa-42
~~~

~~~json
{
  "jobId": "job-qa-42",
  "status": "QUEUED"
}
~~~

The test must confirm:

- Status is 202.
- `Content-Type` is right.
- Job ID is non-empty.
- `Location` points to the right job.
- `Retry-After` is parseable if required by contract.
- Correlation ID is preserved or returned per contract.
- Job record/message is created exactly once.

### 15.2. Tracking the job

Poll the status URL until `COMPLETED` or `FAILED`. Once `COMPLETED`, fetch the report URL and verify:

- Report exists.
- Report belongs to the right job.
- Content reflects input.
- Checksum or metadata is valid if specified by contract.
- Notification/event is emitted per policy.
- No duplicate reports or notifications exist when workers retry.

### 15.3. Timeout or FAILED job

On timeout:

- Save job ID and final state.
- Save correlation ID and worker attempt.
- Check queue backlog or dependency status.
- Do not automatically resend a new job creation request with a different key.
- Determine whether the current job can be retried or a new operation is needed.

If the job is `FAILED`, inspect the error body and partial side effects. The job may have created temporary files or written intermediate data; cleanup must follow owner and TTL rules.

## 16. Evidence and traceability

An API defect needs enough information to link the request with the response and side effects.

| Category | Information to Save |
|---|---|
| Request | Method, path, sanitized headers, body fixture version |
| Response | Status, sanitized headers, body or body hash |
| Runtime | Build, environment, config set, timestamp |
| Identity | Test ID, run ID, tenant/test namespace |
| Trace | Request ID, correlation ID, trace ID |
| Persistence | Resource ID, state before/after, query reference |
| Async | Job ID, event ID, message ID, worker attempt |
| Timing | Request duration, queue delay, processing duration |
| Result | Expected/actual, side effect count, final state |
| Evidence | Reports, logs, traces, screenshots, mock server records |

Do not store raw authorization headers, cookies, tokens, or personal information. Use masked values or secure secret references.

### 16.1. Example test evidence manifest

~~~yaml
run_id: API-ASYNC-TEST-042
test_id: create-report-accepted-and-completed
build: build-1842
environment: integration-test
request:
  method: POST
  path: /reports
  correlation_id: corr-qa-42
  idempotency_key_ref: test-secret-ref-42
response:
  initial_status: 202
  content_type: application/json
  job_id: job-qa-42
  location: /jobs/job-qa-42
async:
  final_status: COMPLETED
  worker_attempts: 1
side_effects:
  job_record: PRESENT
  report_artifact: PRESENT
  completion_event_count: 1
result: PASS
evidence:
  api_report: api-test-report.xml
  worker_log_ref: worker-run-42
  trace_ref: trace-42
~~~

This is an illustrative structure. Real manifests must hold values collected from the run rather than guessing job states or event counts.

## 17. CI/CD integration and test suite management

### 17.1. Appropriate test layers

- **Contract tests:** verify status, headers, body schema, and compatibility.
- **API integration tests:** verify endpoints against real or test-container services and databases.
- **Component tests:** verify side effects within service scope, mocking external dependencies.
- **Async integration tests:** verify queues, workers, polling, and event delivery.
- **End-to-end tests:** verify user flows and critical integrated systems.

Do not cram all side-effect checks into one long end-to-end test. Separating by boundary makes defects easier to localize and suites more stable.

### 17.2. Pipeline gates

Pipelines can verify:

1. API schema/contract validation.
2. Status, header, and body assertions.
3. Persistence state and transaction outcomes.
4. Event/outbox/message assertions.
5. Async completion within timeout.
6. Idempotency and duplicate handling.
7. Security headers and error payloads.
8. Artifact/report completeness.

If an async worker has not finished when the timeout expires, the run must clearly report timeout/blocked/failed per policy; never treat an initial 202 as a full pass for the entire flow.

### 17.3. Maintaining tests when contracts change

When an API changes:

- Update versioned OpenAPI/event schemas.
- Review compatibility with older clients.
- Update expected statuses/headers/bodies.
- Check whether side effects changed.
- Update fixtures and test data.
- Verify retry/idempotency behavior.
- Store links between contract version, build, and test report.

Do not adjust assertions simply to match a new response without confirming the change is intentional and approved.

## 18. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Asserting HTTP status only | Body, headers, or persistence may be wrong | Verify the full required contract |
| Treating business status as HTTP status | Misinterpreting business outcomes | Separate the two state domains |
| Not checking `Location` on 201/202 | URL may point to the wrong resource/job | Reconcile URL with the ID in the body |
| Asserting dynamic headers verbatim | Tests become flaky across environments/time | Check format and stable conditions |
| Parsing body without checking `Content-Type` | Client may receive the wrong representation | Verify media type before parsing |
| Treating 202 as completed | Missing worker failures or missing side effects | Poll status and verify final outcomes |
| Fixed sleep for async waits | Slow and flaky tests | Poll conditions with timeouts |
| Checking DB only, skipping events | Outbox/publisher may fail silently | Check the required event boundary |
| Checking events only, skipping persistence | Event may reference uncommitted data | Reconcile resource ID and DB state |
| Retrying without an idempotency key | Creates duplicate operations | Test with the same key and verify side effect count |
| Using shared queues without correlation filters | Receiving messages from other tests | Use dedicated IDs and filtered test consumers |
| Ignoring side effects on failing requests | Partial data may persist | Capture baseline and verify no changes |
| Not saving correlation IDs | Hard to link requests with workers/logs | Trace IDs across components |

## 19. Checklist for reviewing API responses and side effects

### Response contract

- [ ] HTTP status matches the scenario and contract.
- [ ] `Content-Type` matches the expected media type.
- [ ] `Location` points to the right resource or job when required.
- [ ] `Retry-After` and conditional headers are verified where applicable.
- [ ] Tracing headers are preserved per contract.
- [ ] Body matches schema, data types, enums, and required fields.
- [ ] Missing, null, and empty are distinguished.
- [ ] Error bodies do not expose secrets, stack traces, or sensitive data.
- [ ] Body status/error code is consistent with HTTP status per contract.

### Side effects

- [ ] Before/after database state is verified.
- [ ] Resource ID in the response matches persistence.
- [ ] Events/outbox/messages have valid schemas and correlation IDs.
- [ ] Side effect counts are accurate, with no duplicates outside policy.
- [ ] Failing requests produce no unauthorized side effects.
- [ ] External integrations use appropriate sandboxes/mocks.
- [ ] Cleanup affects only data belonging to the test.

### Async and retries

- [ ] 202 is treated as accepted, not assumed completed.
- [ ] Job ID and monitor URL are verified.
- [ ] Polling has a timeout and clear terminal conditions.
- [ ] Side effects are verified after completion.
- [ ] Worker retries and message redeliveries are tested.
- [ ] Idempotency key is preserved across client retries.
- [ ] `FAILED` jobs or timeouts have clear evidence and data states.

### Traceability

- [ ] Run ID, test ID, and build are recorded.
- [ ] Request/correlation/trace IDs are linked.
- [ ] Logs and reports filter sensitive data.
- [ ] Expected/actual values and side effect states are recorded.
- [ ] Defects include reproduction steps and artifact references.

## 20. Operational metrics for API and async test quality

| Metric | Meaning | Usage |
|---|---|---|
| Contract assertion coverage | Coverage of status/header/body per endpoint | Spot endpoints only partially checked |
| Response-side-effect consistency | Rate at which responses match persistence/event state | Catch commit or publish defects |
| Async completion rate | Rate of jobs reaching terminal success within SLA | Monitor workers and dependencies |
| Async completion latency | Time from accepted to completed | Detect queue backlogs or slow processing |
| Duplicate side-effect rate | Frequency of duplicates on retry/redelivery | Assess idempotency |
| Orphan job/resource count | Jobs or resources lacking clear terminal states | Improve timeouts, retries, and cleanup |
| Negative side-effect violation | Count of failing requests still creating unauthorized changes | Detect validation/transaction defects |
| Trace correlation completeness | Rate of runs linking requests, DB, events, and workers | Improve observability |
| Flaky async test rate | Rate of async tests unstable across runs | Audit timing, fixtures, and polling |

Do not optimize a single metric in isolation. High async completion rate does not prove response bodies are accurate; high contract coverage does not prove side effects cannot be duplicated. Read metrics alongside evidence per endpoint and business flow.

## 21. Operating principles to remember

- Reconcile status, headers, body, and side effects as parts of the same contract.
- Separate HTTP status from business status.
- Check `Content-Type`, `Location`, `Retry-After`, and tracing headers when required by contract.
- Verify body against schema, data types, and business rules.
- Reconcile resource IDs and correlation IDs across responses, database, and events.
- For failing requests, confirm no unauthorized side effects occurred.
- Understand 202 as accepted; track jobs to terminal state.
- Poll conditionally with finite timeouts, avoiding fixed sleeps.
- Verify idempotency when clients retry and consumers receive duplicate messages.
- Store redacted requests/responses, logs, traces, and side-effect states.
- Use isolated test data to prevent interference between parallel tests.

An API is thoroughly verified only when the response accurately describes the outcome and downstream changes conform to the contract. When the team reconciles status, headers, body, persistence, and asynchronous flows using the same resource IDs and correlation IDs, tests catch defects that single status assertions miss while providing enough evidence to investigate and fix defects.