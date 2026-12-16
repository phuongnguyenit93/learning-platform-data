# Status Codes, Error Structure, and Side Effects

An API can return the right HTTP code and still violate the contract due to a malformed body structure, unstable error messages, or unexpected data changes. Conversely, a plausible-looking body with the wrong status code can cause clients to retry mistakenly, display misleading messages, or treat an incomplete operation as succeeded. Therefore, when designing API tests, **status codes, error structures, and side effects** must be treated as three interconnected parts of a single response contract.

Status codes describe the processing outcome at the HTTP protocol level. Error structures provide structured information so clients can understand and handle failures. Side effects reveal whether the request altered system state, emitted events, called external services, or created background jobs. A solid API test verifies all three against published rules, while also checking headers, data, and retry behavior where needed.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, this lesson helps translate API contracts and business rules into test cases with requests, expected status, expected body, expected headers, data state, and traceability evidence. Examples use common HTTP APIs; projects must cross-check precisely against OpenAPI, integration contracts, and approved business policies.

## 1. What Does an API Response Contract Contain?

An API response is not just a status number. To evaluate behavior accurately, examine the full response and the changes occurring within the system.

Components that typically need checking:

- **HTTP status code:** protocol-level processing outcome.
- **Headers:** metadata such as Content-Type, Location, Allow, WWW-Authenticate, Retry-After, ETag, and Cache-Control.
- **Response body:** success data or error structure.
- **Domain state:** state of the order, account, transaction, profile, or related resources.
- **Side effects:** created/updated records, emitted events, sent notifications, recorded monetary entries, or reserved resources.
- **Correlation information:** request ID, trace ID, or correlation ID to link logs across services.

For example, an order creation API may return **201 Created** with a body containing the order ID. However, if inventory is not reserved per contract, or a payment intent is created twice, the response alone is not enough to conclude the request is correct.

### 1.1. Distinguishing Status, Application Error Code, and Business Outcome

Three concepts are often conflated:

| Concept | Meaning | Example |
|---|---|---|
| HTTP status | Outcome at the HTTP level | 409 Conflict |
| Application error code | Stable error code defined by the API | ORDER_ALREADY_CONFIRMED |
| Business outcome | Business result | The order was already confirmed previously |

A response might use status 409, application code ORDER_ALREADY_CONFIRMED, and a message explaining that the order is no longer in a state allowing confirmation.

Clients should rely on status and application codes per contract, not parse free-text message strings to drive logic. Messages may be translated, rephrased, or personalized.

### 1.2. HTTP Success Does Not Necessarily Mean Business Completion

202 Accepted indicates the request was accepted for processing, not that background work has finished. An API might also return 200 OK for polling a pending status.

Tests must rely on status meaning and the specific contract. Do not assume every 2xx response means business data has reached its final state.

## 2. HTTP Status Code Categories

Status codes are divided into five categories. The category helps clients understand the type of response, yet tests must still check the exact code and accompanying headers/body.

| Category | General meaning | Perspective during test design |
|---|---|---|
| 1xx | Informational, request continuing | Typically handled by protocol or server; rarely encountered in standard business API tests |
| 2xx | Request accepted or processed successfully per the code's semantics | Verify the exact type of success and resource state |
| 3xx | Further action or redirection needed | Verify Location and redirect policy |
| 4xx | Request has issues or is not accepted in the current context | Verify client errors, permissions, state, and validation |
| 5xx | Server or intermediary cannot complete the request | Verify internal errors, dependencies, retries, and data consistency |

Do not check merely "status is in 2xx" or "status is in 4xx" if the contract requires a specific code. 201 and 202 have different meanings; 401 and 403 cannot be swapped arbitrarily either.

## 3. Common Success Status Codes

### 3.1. 200 OK

Used when the request is processed successfully and the response typically carries a representation of the result. May occur with GET, resource updates, or business operations returning a body per contract.

Tests must verify:

- Body has the right schema and data.
- Content-Type header is appropriate.
- Resource is in the expected state.
- Side effects occur only per policy.
- No out-of-scope data outside permissions is included.

Do not assume every successful request must return 200.

### 3.2. 201 Created

Used when the request creates one or more resources per API semantics.

Tests should verify:

- The new resource actually exists.
- The returned ID matches the created resource.
- Body has the representation or locator info per contract.
- Location header is returned when required by the contract or specified by API design.
- Associations and initial state are correct.
- Resources are not unexpectedly duplicated.

Example response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/ORD-1042
~~~

~~~json
{
  "id": "ORD-1042",
  "status": "PENDING_PAYMENT",
  "total": 250000
}
~~~

Tests should not confirm only status 201; query or inspect an authoritative data source to confirm the resource was created accurately.

### 3.3. 202 Accepted

Used when the request is accepted but processing is not yet complete. Common for asynchronous jobs, data imports, report generation, or long-running workflows.

Tests must verify:

- Request is recorded or queued per contract.
- Response describes the acceptance state.
- A job ID or tracking URL is included if specified by the API.
- Final outcome is not asserted before the job finishes.
- When the job finishes, final state and results are accurate.
- Retries or duplicate submissions do not spawn multiple jobs if the contract requires idempotency.

Example:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/jobs/JOB-9001
~~~

~~~json
{
  "jobId": "JOB-9001",
  "status": "QUEUED",
  "statusUrl": "/api/jobs/JOB-9001"
}
~~~

202 still has side effects: the system may have created a job or persisted the request. Therefore, do not apply a rule like "2xx has no side effects" or "not finished means nothing was written."

### 3.4. 204 No Content

Used when the request succeeds without returning response content. Tests must verify:

- Status is exactly 204.
- Response has no body.
- Action occurred per contract.
- Headers do not contradict having no representation.
- Resource or post-operation state is correct.

For example, DELETE may return 204 upon successful deletion. If the API specifies returning a body, a different status may apply. Do not accept an off-contract body merely because the client library can still read it.

### 3.5. 206 Partial Content

May occur when a client requests part of a representation using Range. Tests must verify status, Content-Range, size, and byte content per contract. This is a protocol-specific case; do not treat 206 as a typical success response for business JSON endpoints.

## 4. Common Client Error Status Codes

### 4.1. 400 Bad Request

Typically used when a request is invalid at the syntax or structural level, such as malformed JSON, unparseable parameters, or requests failing basic API requirements.

Tests should verify:
- Parser rejects malformed payloads.
- Error structure is accurate.
- No resource is created or business logic executed when rejected pre-processing.
- No stack traces or internal details are leaked.

Some APIs use 400 for multiple forms of validation. Follow the contract rather than imposing a single convention across all projects.

### 4.2. 401 Unauthorized

Used when a request is unauthenticated or authentication credentials are invalid. Although named Unauthorized, semantically it relates to authentication.

Test cases:
- Missing credentials.
- Invalid token signature.
- Expired token.
- Wrong token audience or issuer.
- Revoked token if supported by the system.
- Malformed credentials.

Per HTTP semantics, a 401 response should carry a WWW-Authenticate header matching the authentication scheme used. Tests must check this header when applicable.

### 4.3. 403 Forbidden

Used when the server understands the request but refuses to execute it. A common scenario is an authenticated user lacking permissions.

Tests must distinguish:
- Unauthenticated.
- Authenticated but lacking permission.
- Permitted on this resource but not on another resource.
- Recently revoked permission.
- User belonging to another tenant.

Some systems intentionally return 404 to avoid disclosing resource existence. If security policy mandates this, tests must check both status and absence of data leakage.

### 4.4. 404 Not Found

Used when a resource does not exist or the server chooses not to reveal its existence.

Tests should verify:
- Non-existent ID.
- Resource deleted or no longer accessible.
- Out-of-tenant resource if concealment policy uses 404.
- Error body does not accidentally expose names, IDs, or sensitive metadata.

Do not check only 404; verify no side effects occur such as creating secondary records or recording a successful operation.

### 4.5. 405 Method Not Allowed

Used when a method is unsupported for the resource. The response should indicate permitted methods via the Allow header.

Tests can send POST to a GET-only endpoint, or DELETE to a read-only resource. Verify:
- Status 405.
- Allow header lists supported methods per contract.
- No side effects from the rejected method.

### 4.6. 409 Conflict

Used when the request conflicts with the current state of the resource or concurrency rules.

Examples:
- Confirming an already confirmed order.
- Creating a resource with an already existing unique key.
- Updating data with a stale version.
- Operation invalid in the current state.

Tests must verify before and after states, error code, conflict details, and that no partial update is applied if the contract mandates rejecting the whole request.

### 4.7. 412 Precondition Failed

Used when a precondition in the request fails, typically involving conditional requests like If-Match or ETag.

Tests can:
- Send If-Match with the current ETag and verify the update succeeds.
- Send a stale ETag and verify 412.
- Verify the resource is not overwritten when the precondition fails.

Do not confuse 412 with 409: 412 refers to a request precondition failing; 409 describes a conflict with current state per API semantics.

### 4.8. 415 Unsupported Media Type

Used when the server rejects the request content format. Test unsupported Content-Type values, missing Content-Type when required, or incompatible formats. Verify a clear error and no partial data processing.

### 4.9. 422 Unprocessable Content

Used when request content is syntactically valid but semantically unprocessable. For example, JSON parses cleanly yet a field violates business rules or validation.

The boundary between 400 and 422 depends on API conventions. What matters is that the contract is consistent and tests verify the exact published code.

### 4.10. 429 Too Many Requests

Used when a client exceeds rate limits or request quotas.

Tests must verify:
- Status 429.
- Stable error code.
- Retry-After header if provided by the API.
- Remaining time or quota if published by contract.
- Throttled requests produce no business side effects.
- After the wait window or quota restoration, requests can be processed.

If rate limiting applies per user, API key, IP, or tenant, tests must use the right identity and limit scope.

## 5. Server and Gateway Error Status Codes

### 5.1. 500 Internal Server Error

Used for unexpected server errors preventing request completion. Tests must verify:
- Response follows the contract error structure.
- No stack traces, SQL, internal paths, or secrets leaked.
- Correlation ID can be used to trace logs if supported by the API.
- Data is not left in an inconsistent partial state outside policy.
- Error is logged at an appropriate level.

Avoid hardcoding technical message text in tests if that text is not part of the public contract.

### 5.2. 502 Bad Gateway

May be used when a gateway or proxy receives an invalid response from upstream. Tests should simulate upstream returning malformed protocol data, corrupted responses, or errors the gateway cannot process per contract.

Verify:
- Client receives appropriate status and error structure.
- Internal upstream info is not leaked.
- Transaction state and side effects are handled consistently.
- Logs include correlation IDs to trace across gateway and upstream.

### 5.3. 503 Service Unavailable

Used when the server is temporarily unable to process requests, such as overload or maintenance. Tests can check:
- Status 503.
- Retry-After if provided.
- Client does not retry excessively or cause request storms.
- Whether requests are queued or rejected per policy.
- When the dependency recovers, subsequent requests process accurately.

### 5.4. 504 Gateway Timeout

Used when a gateway does not receive a timely response from upstream. Timeouts create a tricky situation: the client does not know whether upstream performed side effects before timing out.

Tests must check:
- Timeout response per contract.
- Transaction state is determinable or has a lookup API.
- Retries do not create duplicate transactions.
- Work already persisted before timeout is handled per policy.
- Never assert "no side effects" solely because the client received 504.

## 6. Choosing Status Codes Consistently per Contract

Status codes should reflect operation semantics and be used consistently across endpoints. Do not use a single code for every error or switch codes depending on how the implementation handles things internally.

### 6.1. Suggested Status and Test Targets Table

| Scenario | Common status | What to verify |
|---|---:|---|
| Successful data read | 200 | Body and access permissions |
| Create resource | 201 | New resource, ID, and Location if applicable |
| Accept background task | 202 | Job recorded, not yet treated as finished |
| Success without body | 204 | Empty body, proper side effects |
| Malformed syntax request | 400 | Parse fail, error schema, no data written |
| Unauthenticated | 401 | Credentials and WWW-Authenticate |
| Insufficient permission | 403 | No data accessed or modified |
| Not found/resource concealment | 404 | No leakage and no side effects created |
| Unsupported method | 405 | Allow header and action not executed |
| State conflict | 409 | State preserved or conflict handled |
| Precondition failed | 412 | Data not overwritten |
| Unsupported media type | 415 | Format rejected |
| Unprocessable content | 422 | Validation and error details |
| Rate limit exceeded | 429 | Retry policy and quota |
| Internal error | 500 | Safe error body and consistent state |
| Upstream error response | 502 | Gateway error and trace |
| Temporarily unavailable | 503 | Retry-After and recovery |
| Upstream timeout | 504 | Uncertain outcome and safe retry |

This serves as guidance. An API may define different mappings if aligned with HTTP and clearly documented in the contract. Tests must follow the approved contract.

### 6.2. Do Not Encode Every Business Detail in Status Codes

A single status can represent multiple cases. For instance, 409 could be a duplicate key or a disallowed state transition. Application error codes help clients distinguish those cases.

Avoid inventing dozens of custom non-standard HTTP status codes. Use semantically fitting status codes paired with stable application error codes.

## 7. Headers Are Part of the Response Contract

Status and body might be right yet wrong headers still break client handling.

Headers commonly needing checks:

| Header | Purpose | Test scenario |
|---|---|---|
| Content-Type | Representation type | Success JSON or Problem Details |
| Location | Locate resource or job | 201 or 202 per contract |
| WWW-Authenticate | Authentication challenge | 401 |
| Allow | Supported methods | 405 |
| Retry-After | Suggested retry timing | 429, 503, or contract-specified cases |
| ETag | Representation version/validator | Conditional requests |
| Cache-Control | Caching policy | Sensitive responses or auth errors |
| Vary | Headers affecting representation | Content negotiation or caching by Accept |

### 7.1. Content-Type and Body

If an API returns JSON, verify the appropriate media type. For standard Problem Details, the media type is typically `application/problem+json`. Do not just check that the header contains the substring "json"; verify the exact content type published in the contract.

### 7.2. Headers Must Not Contradict Status

Examples:
- 201 returns Location pointing to the newly created resource if required by contract.
- 405 returns Allow.
- 401 returns appropriate WWW-Authenticate.
- 204 has no body.
- 429 includes Retry-After when policy publishes wait duration.

Not every header is mandatory for every endpoint. Tests must be grounded in HTTP semantics and the specific contract.

## 8. Error Response Structure

Error responses must contain enough information for clients to handle failures without parsing free-form messages.

A good structure typically includes:
- Stable error code.
- Error title or category.
- Safe description for users or clients.
- Validation details when applicable.
- Request or trace reference.
- Related resource or field info if permitted for public disclosure.

### 8.1. Using Problem Details

RFC 9457 defines Problem Details for HTTP APIs. A response can use standard members such as `type`, `title`, `status`, `detail`, `instance`, and extension members as needed.

Example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/api/orders",
  "code": "VALIDATION_FAILED",
  "traceId": "tr-8f41a2",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "MINIMUM_VALUE",
      "message": "Quantity must be at least 1."
    }
  ]
}
~~~

Standard members and extensions serve distinct roles:
- `type`: identifies the problem type, typically a URI.
- `title`: summary of the problem type.
- `status`: HTTP status associated with the problem; if present, must match the response status.
- `detail`: specific explanation for this occurrence.
- `instance`: occurrence identifier if used by the API.
- `code`, `traceId`, `errors`: examples of API-defined extensions.

Not every API has to use the exact extension names in the example. What matters is that the schema is published and kept stable.

### 8.2. Error Codes Must Be Stable

Examples:
- VALIDATION_FAILED
- ORDER_NOT_FOUND
- ORDER_STATE_CONFLICT
- PAYMENT_DECLINED
- RATE_LIMIT_EXCEEDED

Clients may branch behavior based on `code`. Never change `code` merely because a message is edited or translated.

Tests should verify:
- Code matches the scenario.
- Code does not change across runs under identical conditions.
- Code distinguishes errors requiring different handling actions.
- No internal undocumented codes are returned.

### 8.3. Message and Detail

Messages must be clear, yet should not serve as the client's logic key. If the API supports localization, content may vary by locale while `code` stays stable.

Tests should verify:
- Message exists when required by contract.
- Content is non-empty and not misleading.
- Contains no secret data.
- Correct locale if supported.
- Message reveals no internal details.

Avoid asserting on entire prose sentences if verifying the error code and key attributes suffices. Overly brittle exact-string assertions break on minor wording edits even when the contract has not changed.

### 8.4. Do Not Leak Sensitive Information

Error responses must not contain:
- Stack traces.
- SQL queries or connection strings.
- Secrets, tokens, or credentials.
- Internal file paths.
- Unnecessary personal information.
- Infrastructure configuration details.
- Sensitive request payloads.

A trace ID can be returned so operations teams can safely look up logs. Security tests must check body, headers, and public logs alike.

## 9. Multi-Field Validation Error Structure

A single request may have multiple invalid fields. The API must specify how to return error lists so clients can display and fix each field.

Example:

~~~json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "pointer": "/customer/email",
      "code": "INVALID_FORMAT",
      "message": "Email address is invalid."
    },
    {
      "pointer": "/items/0/quantity",
      "code": "MINIMUM_VALUE",
      "message": "Quantity must be at least 1."
    }
  ]
}
~~~

### 9.1. Identifying Field Locations

The API may use:
- JSON Pointer such as `/customer/email`.
- Field name such as `customer.email`.
- Parameter name for query or path parameters.
- Custom field identifier.

Tests must verify representation is consistent and matches the schema. Avoid mixing multiple formats within one API without a clear convention.

### 9.2. Checking Multiple Errors Simultaneously

Tests can send requests with multiple invalid fields to verify:
- Whether all errors are detected per contract.
- Whether each error has the right field and code.
- No independent error is dropped.
- Duplicate errors are handled per policy.
- Whether element ordering in `errors` is stable.

If the contract does not commit to an order, tests should compare as sets or by field/code keys rather than depending on array ordering.

### 9.3. Rejected Values

Some APIs return `rejectedValue` so clients can display the invalid input. While helpful, this is inappropriate for passwords, tokens, card numbers, or sensitive data.

Tests must verify:
- Values are returned only when permitted by contract.
- Sensitive data is masked or omitted.
- Raw requests containing secrets are not echoed back in error responses.

## 10. Distinguishing Validation, Business, and System Errors

Different error categories may require distinct statuses and structures.

| Error category | Example | Test expectation |
|---|---|---|
| Syntax/parse error | JSON missing closing brace | Reject request, execute no business logic |
| Schema error | Required field missing or wrong type | Error tied to field or structure |
| Validation error | Quantity less than 1 | Error code and field location |
| Business error | Closed order cannot be canceled | Conflict or status per contract |
| Authentication error | Expired token | Require re-authentication |
| Authorization error | User lacks update permission | Reject, modify no data |
| Dependency error | Payment service unresponsive | Appropriate error, consistent transaction state |
| Internal error | Unexpected exception | Safe error with trace for investigation |

Do not return 500 for every failure. Expected input validation failures and business conflicts must be represented per contract.

## 11. What Are Side Effects?

A **side effect** is any change or action occurring outside the direct return value of the request's response.

Examples:
- Creating, updating, or deleting records.
- Changing business state.
- Reserving or releasing inventory.
- Creating a payment intent or recording a ledger entry.
- Publishing an event to a message broker.
- Sending email, SMS, or push notifications.
- Calling external services.
- Creating background jobs.
- Writing audit records.
- Updating quotas or counters.

A test checking only status and body can miss erroneous side effects. Particularly on error, determine what the request already did before returning the response.

### 11.1. Classifying Side Effects

| Category | Example | How to verify |
|---|---|---|
| Database | Create order, update status | Query via repository or test fixture |
| Event | Emit OrderCreated | Inspect event sink or test broker |
| External service | Create payment intent | Stub/sandbox and inspect outbound request |
| Notification | Send email | Notification sink or mock |
| Inventory | Reserve/release stock | Inspect reservation state |
| Audit | Record actor | Inspect audit record |
| Async job | Enqueue task | Check job ID and status |

Not every technical log is a business side effect. Distinguish permitted operational logging from unauthorized domain state changes.

### 11.2. Side Effects Must Be Specified Upfront in Expected Results

For each test, explicitly state:
- State before request.
- State after request.
- Which records are created, modified, or deleted.
- Which events are emitted and how many times.
- Which dependencies are called.
- Which notifications are sent.
- Which side effects are forbidden.
- When to check if asynchronous processing is involved.

Saying "no side effects" is too vague. Specify "no order created," "no inventory reserved," "payment provider not called," or "OrderCreated not emitted."

## 12. Failure Atomicity and Partial Processing

A request may perform multiple steps. If one step fails, the system needs a clear policy on completed steps and recovery.

### 12.1. Atomic Operations

For operations committed as atomic, either all changes apply or no business changes apply.

For instance, creating an order must write both the order and order items in the same transaction. If writing items fails, the order must not be left in a half-baked state.

Tests must:
1. Capture initial data snapshot.
2. Trigger an error at a step after the transaction begins.
3. Send the request.
4. Verify the error response per contract.
5. Inspect order, items, and related records.
6. Verify no events or side effects were emitted prematurely outside policy.

### 12.2. Partial Success

Some APIs allow partial processing, such as importing thousands of rows or bulk updates. In that case, the contract must specify:
- Which rows succeeded.
- Which rows failed.
- Whether transactions are per-row or batch-wide.
- Overall status code.
- Error structure per element.
- How failed items are retried.

Do not enforce full rollback if the contract allows partial success.

### 12.3. Multi-Service Processing and Compensation

In multi-service systems, a single database transaction cannot always span every component. One step may commit before a later step fails.

Example:
1. Order service creates the order.
2. Inventory service reserves stock.
3. Payment provider declines payment.
4. System must release the reservation or transition the order to an appropriate state.

Tests must verify the final outcome and each compensation step per contract. Do not assume all side effects can roll back instantaneously.

### 12.4. Outbox and Event Delivery

A transactional outbox can persist data changes and event records in the same local transaction. Publishing events to the broker is typically asynchronous and retryable, so consumers must handle duplicates per policy.

Tests should verify:
- Failed transactions leave no invalid outbox records.
- Successful transactions persist event records.
- Publisher retries do not drop events.
- Consumers handle duplicate events without duplicating business side effects.
- Final state is consistent after retries.

## 13. Idempotency and Retries

Clients may miss a response even after the server processed the request. For instance, the server created the order but the connection dropped before the response reached the client. Client retries can create a duplicate order if the API does not support idempotency.

### 13.1. Idempotent Requests

An idempotent operation produces the same intended effect on server state whether executed once or multiple times under identical conditions. HTTP defines idempotent semantics for certain methods, yet APIs still need side-effect testing per contract.

- GET is designed to be safe and idempotent.
- PUT carries idempotent semantics.
- DELETE carries idempotent semantics even if subsequent responses differ.
- POST is generally not idempotent by default; APIs may add idempotency key mechanisms.

Do not assume every POST endpoint creates a new resource on every call if the contract defines idempotency.

### 13.2. Idempotency Keys

An API may require a header:

~~~http
Idempotency-Key: 7e4d8d6a-2c5f-4a88-a3c4-123456789abc
~~~

Tests must verify:
- Same key and same request within the retention window do not duplicate side effects.
- Repeated response follows the contract, returning either the original result or current state.
- Same key with a different payload is handled per published conflict rules.
- Expired keys are handled properly.
- Keys are isolated per user, tenant, or client if required by contract.
- Concurrent requests sharing the same key do not create two transactions.

### 13.3. Retrying After Timeout

Timeouts do not prove a request went unprocessed. Tests should simulate:
- Server commits, then response is lost.
- Dependency times out before commit.
- Dependency succeeds, but callback arrives late.
- Client retries with the same idempotency key.
- Client retries with a different key.

Expected results must verify counts of resources, transactions, events, and notifications across all attempts.

### 13.4. Retry-After and Backoff

When an API returns 429 or 503, Retry-After may be included. Clients should follow designed retry and backoff policies.

Tests can verify:
- Header format is valid.
- Client does not retry before the allowed time if required.
- Retry count is bounded.
- Retries do not duplicate side effects.
- When limits are exhausted, the system responds appropriately.

## 14. Designing Tests for Status Codes, Error Structure, and Side Effects

A test case needs sufficient data to verify both responses and system state.

### 14.1. Test Matrix by Status

| Scenario group | Request | Expected status | Expected body/headers | Side effects to verify |
|---|---|---:|---|---|
| Successful creation | Valid payload | 201 | Resource ID, Location if specified | Exactly one resource created |
| Corrupted payload | Malformed JSON | 400 | Error code and trace | No resource created |
| Missing credentials | No token sent | 401 | Error schema, WWW-Authenticate | No business logic executed |
| Insufficient permissions | Valid token but insufficient role | 403 or 404 per policy | Safe error code | Resource unchanged |
| Resource not found | Non-existent ID | 404 | Error code | No secondary data created |
| State conflict | Cancel shipped order | 409 | Conflict code | Order state preserved |
| Stale precondition | Old If-Match | 412 | Error per contract | Not overwritten |
| Validation failure | Negative quantity | 422 or 400 per contract | Field errors | No stock reserved |
| Rate limit exceeded | Exceeded quota | 429 | Retry-After if any | Throttled request not processed |
| Dependency timeout | Slow upstream | 504 or code per contract | Error and trace | Transaction state queryable |

### 14.2. Test Matrix by Error Structure

| Field | What to verify |
|---|---|
| type | Accurate error type identifier |
| title | Accurate error group summary |
| status | Matches HTTP status if returned |
| detail | Safe description fitting the case |
| instance | Accurate occurrence if used |
| code | Stable application code |
| errors | Accurate fields, pointers, and validation codes |
| traceId | Formatted properly and usable for tracing |
| Content-Type | Correct media type |
| Sensitive data | No secrets or personal data exposed |

### 14.3. Side Effect Matrix

| Outcome | Side effects typically needing verification |
|---|---|
| Resource creation succeeded | Resource, links, events, and audit created accurately |
| Pre-processing validation failed | No resource created or dependency called |
| Authorization failed | No unauthorized data read/written |
| Conflict | Disallowed state transition not applied |
| Dependency failed before commit | No half-finished state left behind |
| Timeout after dependency processed | Result queryable and safely retryable |
| Accepted async | Job recorded; final state updated later |
| Partial success | Only permitted successful parts committed |

## 15. End-to-End Example: Order Creation API

Suppose the API is:

~~~http
POST /api/orders
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: idem-ord-001
~~~

Payload:

~~~json
{
  "customerId": "CUS-100",
  "items": [
    {
      "productId": "PRD-10",
      "quantity": 2
    }
  ],
  "shippingAddressId": "ADDR-22"
}
~~~

Illustrative rules:
- Customer must be active.
- Product must be sellable with sufficient stock.
- Quantity must be a positive integer.
- A valid request creates an order in PENDING_PAYMENT state.
- System reserves inventory per published policy.
- Successful payment is not recorded without confirmation from the payment provider.

### 15.1. Successful Order Creation

Expected:
- Status 201 Created.
- Body has order ID and status PENDING_PAYMENT.
- Location points to the resource if required by contract.
- One order record and order items created.
- Reservation created for the exact quantity.
- One OrderCreated event emitted per contract.
- No successful payment ledger entry if unpaid.

### 15.2. Invalid Payload

Send `quantity = 0`.

Expected:
- Status per contract, e.g., 422.
- Error code VALIDATION_FAILED.
- Error pointer points to `/items/0/quantity`.
- Message contains no stack trace.
- No order created.
- No inventory reserved.
- Payment provider not called.
- Audit log records only per policy; no OrderCreated event.

### 15.3. Insufficient Inventory

Send a schema-valid request where quantity exceeds stock.

Expected:
- Status per contract, typically 409 Conflict or API-defined status.
- Error code distinguishes insufficient stock.
- No order created in confirmed state if rules require rejection.
- No partial inventory reserved outside policy.
- Payment provider not called.

If the API supports partial reservation or backorders, expected side effects must reflect that policy.

### 15.4. Resending the Same Idempotency Key

Send the same payload and key twice.

Expected:
- Does not create two orders.
- Does not reserve inventory twice.
- Does not emit two duplicate business events.
- Repeated response follows contract, potentially returning the original order ID.
- Final data has a single order matching the key.

Send the same key with a different payload:
- Check status and error code per contract.
- Does not silently alter the original request.
- Does not create a second order.

### 15.5. Payment Provider Timeout

Simulate the provider creating the payment intent, then gateway timing out before the API receives the response.

Expected results must clearly state:
- API returns timeout status per contract.
- Order may remain in PENDING_PAYMENT or pending reconciliation state.
- Do not mark PAID solely on timeout.
- Correlation ID or payment reference exists for lookup.
- Retrying with the same key does not create duplicate payment intents.
- Callback or reconciliation step updates final state accurately.

This example demonstrates why an error status does not imply zero side effects.

## 16. Testing Authorization and Preventing Data Leakage via Error Responses

Error responses can inadvertently disclose resource existence or sensitive data.

### 16.1. Scenarios to Check

- No token.
- Valid token without role.
- User in same tenant who does not own the resource.
- User from another tenant.
- Valid resource ID hidden by policy.
- Expired or revoked token.
- Permission revoked between two requests.

### 16.2. Comparing Responses Across Identities

When policy requires concealing resources, compare:
- Status code.
- Error code.
- Body fields.
- Message and detail.
- Headers that might leak information.
- Timing if security policy requires side-channel checks.

Responses do not necessarily have to match byte-for-byte. However, names, states, or metadata of unauthorized resources must never leak.

### 16.3. Checking Security Side Effects

For unauthorized requests:
- Do not update the resource.
- Do not emit success events.
- Do not send notifications.
- Do not create reservations or transactions.
- Do not return data in response or error details.
- Audit record logs denial per policy.

## 17. Testing Error Responses Against Contracts and Schemas

If the API has OpenAPI or custom schemas, verify responses against the contract rather than spot-checking a few fields.

### 17.1. Checking Schema

For every response status:
- Is the body the right type (object or array)?
- Are required fields present?
- Do fields have the right data types?
- Are enums and formats valid?
- Are off-contract fields absent if prohibited by schema?
- Are nulls and omitted fields handled per convention?
- Is Content-Type accurate?

### 17.2. Checking Status-Body Consistency

If the body has a `status` field:
- Body status must match HTTP status.
- Application error code must match the scenario.
- Success body must not appear in an error response unless allowed by contract.
- Error body must not include partial success data outside policy.

### 17.3. Checking Backward Compatibility

When the API changes:
- Were legacy error fields removed or re-typed?
- Did legacy codes change meaning?
- Can legacy clients continue handling responses?
- Did status codes change?
- Did error details add fields that old clients cannot handle?

If the contract permits extension fields, clients should ignore unknown fields. Consumer contract tests catch compatibility-breaking changes.

## 18. Writing Test Cases and Expected Results

The template below helps capture full responses and side effects.

| Field | Content |
|---|---|
| Test Case ID | Unique test identifier |
| Requirement / Contract ID | Source requirement or API contract |
| Endpoint / Method | Path and HTTP method |
| Persona / Role | Identity and permissions |
| Preconditions | Initial state |
| Request headers | Content-Type, Authorization, keys, conditional headers |
| Request body | Specific payload |
| Expected status | Exact HTTP code |
| Expected headers | Required headers and values |
| Expected body schema | Response structure |
| Expected error code | Application code on error |
| Expected domain state | Post-request state |
| Expected side effects | Records, events, external calls, notifications |
| Forbidden side effects | Actions that must not happen |
| Retry behavior | Behavior when resent |
| Evidence | Response, DB snapshot, event log, trace |
| Cleanup | Resetting data and dependencies |

### 18.1. Illustrative Gherkin

~~~gherkin
Scenario: Reject order creation when quantity is invalid
  Given an active customer
  And the product has inventory
  When the customer sends an order request with quantity equal to 0
  Then the API returns status 422
  And the error code is VALIDATION_FAILED
  And the error points to field /items/0/quantity
  And no order record is created
  And no inventory reservation occurs
  And the payment provider is not called
~~~

~~~gherkin
Scenario: Create order once when request is resent with the same idempotency key
  Given eligible customer and product
  And Idempotency-Key is idem-ord-001
  When the client sends the same request twice
  Then only one matching order is created
  And inventory is reserved only once
  And the repeated response follows the idempotency contract
~~~

### 18.2. Expected Results Must Be Checked in the Right Place

- Status and headers: verify directly on the HTTP response.
- Body: parse JSON and verify schema, codes, and fields.
- Database: verify via repository or authorized fixture.
- Event: verify via event sink or test broker.
- External call: use stub/sandbox and inspect outbound requests.
- Async result: poll status per contract with a bounded timeout.

Do not rely solely on mock call assertions if your goal is verifying side effects were committed. Mocks prove code called a collaborator; they do not prove external data or transactions completed.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Asserting only status code | Misses wrong body, headers, and side effects | Verify the full response contract |
| Using 200 for everything | Clients struggle to distinguish creation, async accept, and errors | Pick status by HTTP semantics |
| Relying on messages to classify errors | Clients break when wording changes or translates | Use stable application error codes |
| Confusing 401 and 403 | Broken login or permission flows | Separate authentication and authorization |
| Mixing 400 and 422 without convention | Inconsistent endpoint behavior | Publish mapping and test per contract |
| Assuming 4xx always has zero side effects | Misses partial processing or pre-error side effects | Verify state and dependencies |
| Assuming timeout means unprocessed | Retries create duplicate transactions | Use idempotency and state lookup |
| Not checking body on 204 | Accepts off-contract responses | Verify empty body |
| Error returns stack trace or secret | Leaks internal info | Check for sensitive content |
| Checking error array order when unguaranteed | Brittle tests | Compare by field/code when order doesn't matter |
| Only mocking dependencies | Fails to prove real side effects | Inspect corresponding state or sandbox |
| Not checking rollback/compensation | Leaves inconsistent data | Snapshot before/after and check recovery |
| Ignoring retries and duplicate requests | Can multiply side effects | Test idempotency and concurrency |
| Not tracing statuses to contract | Hard to assess impact when API changes | Link contract, tests, and evidence |

## 20. Sample API Test Report

This template can summarize test outcomes for an endpoint:

~~~text
API: POST /api/orders
Contract: ORDER-API-v3
Build: api-build-245
Test Case: TC-ORD-VAL-014

Request:
  Content-Type: application/json
  Authorization: valid customer token
  Idempotency-Key: idem-ord-001
  quantity: 0

Expected:
  HTTP status: 422
  Content-Type: application/problem+json
  code: VALIDATION_FAILED
  error pointer: /items/0/quantity
  order created: no
  inventory reserved: no
  payment provider called: no

Actual:
  HTTP status: 422
  code: VALIDATION_FAILED
  error pointer: /items/0/quantity
  order created: no
  inventory reserved: no
  payment provider called: no

Evidence:
  response trace: tr-8f41a2
  database snapshot: DB-SNAP-014
  event query: EVT-QUERY-014

Result: PASS
~~~

This is an illustrative format. Actual values must come from the test run and environment. Never include real tokens or personal data in reports.

### 20.1. Summary by Endpoint

| Endpoint | Status coverage | Error schema | Side effects | Retry/idempotency | Result |
|---|---|---|---|---|---|
| POST /orders | 201, 400, 401, 403, 409, 422, 5xx | Checked | Order, inventory, event | Yes | Per test run |
| DELETE /orders/{id} | 204, 401, 403, 404, 409 | Checked | Cancel, release inventory | Yes | Per test run |
| POST /payments | 201/202, 409, 429, 5xx | Checked | Payment intent, ledger | Yes | Per test run |

Do not mark "checked" without test IDs and evidence. Summary tables must link to concrete test cases.

## 21. Checklist for Reviewing Status Codes, Error Structure, and Side Effects

**Status and headers**
- Do status codes match semantics and contract?
- Are 200, 201, 202, and 204 properly distinguished?
- Are 401, 403, 404, and 409 used consistently?
- Are required headers such as Location, Allow, WWW-Authenticate, or Retry-After checked?
- Does 204 have an empty body?
- Is Content-Type accurate?

**Error structure**
- Is the error schema stable and published?
- Are application error codes stable?
- Does body status match HTTP status?
- Do validation errors pinpoint accurate fields and codes?
- Are messages safe and not used as client logic keys?
- Are stack traces, tokens, secrets, or sensitive data unexposed?
- Can trace/correlation IDs be used for investigation?

**Side effects and state**
- Are before and after request states recorded?
- Are resource, event, reservation, and notification counts exact?
- Do rejected requests avoid forbidden side effects?
- Are transaction rollbacks or compensations accurate?
- Is partial success tested per contract?
- Do async requests distinguish accepted from completed?

**Retries and consistency**
- Are idempotent requests tested repeatedly?
- Do idempotency keys handle identical and differing payloads?
- Are post-commit timeouts queryable and safely retryable?
- Are duplicate events or notifications controlled?
- Are Retry-After and backoff honored?

**Traceability**
- Are Test Case IDs linked to endpoints and contract versions?
- Are expected status, headers, body, and side effects concrete?
- Does evidence cover responses, state, events, and traces?
- Are application failures distinguished from environment issues?
- Are exceptions or custom status mappings justified?

## 22. Conclusion

Status codes, error structure, and side effects are three aspects of an API contract that must be tested together. Status communicates HTTP-level processing results; error structure provides stable codes and details for client handling; side effects determine how data, events, transactions, and jobs changed.

A strong test case verifies exact status, relevant headers, schema, and application error codes, while inspecting persisted state and allowed or forbidden side effects. In particular, timeouts, asynchronous processing, retries, and multi-service flows require testing idempotency, lookup capability, and compensation. When results trace back to the API contract, Requirement ID, Test Case ID, and evidence, teams can accurately gauge contract compliance and catch defects before clients rely on unstable behavior.
