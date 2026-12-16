# Designing Tests by Endpoint, Operation, and Business Rules

An API is the boundary across which components or systems exchange data and processing requests. An API typically has multiple endpoints; each endpoint can expose one or more operations; each operation in turn enforces business rules and may modify system state. Therefore, API test design is not merely sending a request and checking the HTTP status. It requires accurately identifying the behavior committed at each operation, input data, responses, access permissions, side effects, and relationships between business steps.

A good test suite starts from the API contract and business requirements, then builds an endpoint/operation matrix, identifies data partitions and conditions, designs both success and rejection cases, and verifies outcomes at both the protocol and business levels. This approach helps uncover defects such as endpoints accepting invalid parameters, returning incompatible schemas, bypassing ownership checks, updating state incorrectly, or creating duplicate transactions on retry.

After this lesson, learners will be able to:

- Distinguish between an API, endpoint, operation, and business rule.
- Inventory endpoints/operations and determine test scope for each operation.
- Translate API contracts and business requirements into test cases with inputs, expected results, and evidence.
- Design tests for path parameters, query parameters, headers, bodies, and responses.
- Verify status codes, schemas, headers, returned data, and side effects.
- Apply equivalence partitioning, boundary value analysis, decision tables, and state transitions to APIs.
- Test authentication, authorization, errors, retries, idempotency, pagination, and concurrency.
- Trace tests back to requirements, endpoints, operations, and contract versions.

## 1. Distinguishing API, Endpoint, Operation, and Business Rule

These concepts are related but not synonymous.

| Concept | Meaning | Example |
|---|---|---|
| API | Interface/contract allowing one system to use functionality or data of another system | Order API |
| Endpoint | Resource address or access point within an API | `/orders/{orderId}` |
| HTTP method | Protocol method indicating the type of manipulation | `GET`, `POST`, `PATCH`, `DELETE` |
| Operation | Specific behavior provided at an endpoint with a corresponding method and semantics | `GET /orders/{orderId}` to retrieve order details |
| Business rule | Rule governing behavior or outcomes | Only the order owner or an Admin can view the order |
| Contract | Commitment regarding requests, responses, errors, authentication, and observable behavior | Body, status, schema, headers, semantics |

For example, the same `/orders/{orderId}` endpoint can have different operations:

- `GET /orders/{orderId}`: read an order.
- `PATCH /orders/{orderId}`: update permitted fields.
- `DELETE /orders/{orderId}`: cancel or delete according to published semantics.

Each operation has its own inputs, permissions, outcomes, and impacts. You should not use a single generic test for an entire endpoint merely because they share the same URL.

### 1.1. An Endpoint Is More Than a URL

When cataloging an endpoint, consider:

- HTTP method.
- Path and path parameters.
- Query parameters.
- Required or optional headers.
- Request body and content type.
- Authentication mechanism and permissions.
- Response status, headers, and body.
- Business rules and state impacts.
- API version, limits, and compatibility policy.

For example, `POST /orders` might receive a valid body yet still have to reject it if the product lacks sufficient inventory or the caller does not have permission to place orders for that organization.

### 1.2. One Operation Can Enforce Multiple Rules

The `POST /orders` operation may include:

1. Authenticating the caller's identity.
2. Checking permission to place an order.
3. Validating schema and data domains.
4. Checking product, price, and inventory.
5. Applying promotions and taxes.
6. Calculating the total amount.
7. Creating the order in its initial state.
8. Emitting events or calling dependent services.

A test that only verifies HTTP 201 can miss calculation bugs, wrong states, or improperly created data. Tests should be split by rule with corresponding assertions defined.

## 2. Identifying Requirement Sources and the API Contract

Test design must rely on authoritative sources rather than guessing semantics from endpoint names.

Commonly used sources:

- API specifications such as OpenAPI or endpoint documentation.
- Request/response schemas and enums.
- Acceptance criteria and business rules.
- Rules regarding authentication, authorization, and tenants.
- State and transition rules.
- Error, retry, timeout, and idempotency policies.
- Version compatibility requirements and consumer contracts.
- Incident history, defect history, and recent changes.

### 2.1. Items to Confirm Before Writing Tests

| Topic | Questions to Answer |
|---|---|
| Method semantics | Does the operation read, create, replace, partially update, or delete? |
| Input | Which fields are required, optional, nullable, or have default values? |
| Data domain | What are the types, formats, valid domains, and limits? |
| Authorization | Who is allowed to call the operation on which type of resource? |
| State | Which states allow or forbid the operation? |
| Response | What are the status, schema, headers, and returned data? |
| Error | Which errors can occur and how are they represented? |
| Side effects | Does it write to DB, deduct money, emit events, or call external systems? |
| Retry | Is the request safe to resend? Is there an idempotency key? |
| Consistency | When can newly written data be read back? |

If documentation does not specify an important behavior, record questions to confirm with the API owner. Do not turn tester assumptions into expected results.

## 3. Building an Endpoint and Operation Inventory

Before writing test cases, create an inventory to know what access points and behaviors the API has.

### 3.1. Sample Inventory

| API group | Endpoint | Method | Operation ID | Purpose | Auth/Role | Primary impact |
|---|---|---|---|---|---|---|
| Orders | `/orders` | `POST` | `createOrder` | Create order | Customer | Creates order and reserves/deducts inventory per rules |
| Orders | `/orders/{id}` | `GET` | `getOrder` | Read order | Owner/Admin | Does not modify data |
| Orders | `/orders/{id}` | `PATCH` | `updateOrder` | Update order | Owner/Operator depending on state | Changes permitted fields |
| Orders | `/orders/{id}/cancel` | `POST` | `cancelOrder` | Cancel order | Owner/Operator per policy | Transitions state and refunds/releases resources |
| Orders | `/orders` | `GET` | `listOrders` | List orders | Authenticated user | Returns list by permission and filter |

The operation names in the table are examples only. Use actual operation IDs if declared in the contract.

### 3.2. Categorizing Operations by Goal

- **Read operations:** read a single resource or a list.
- **Create operations:** create a resource or initiate a workflow.
- **Update operations:** replace or partially update data.
- **Delete/cancel operations:** delete, cancel, or terminate a resource according to semantics.
- **Action operations:** perform business actions such as approve, publish, retry, or submit.
- **Batch operations:** process multiple resources in a single request.

Do not rely solely on the method to infer full semantics. An endpoint `POST /orders/{id}/cancel` is a business cancellation action; it may differ from `DELETE /orders/{id}` in terms of history querying, refunds, and state.

### 3.3. Selecting Priority Scope

Prioritize operations that have:

- Impact on money, permissions, critical data, or irreversible states.
- Many business rules or many branches.
- Many consumers or external dependencies.
- Defect history or frequent changes.
- Backward compatibility requirements.

For low-risk operations, a basic test set covering schema, success, primary errors, and permissions can be used. For high-risk operations, add boundaries, combinations, states, side effects, retries, and concurrency.

## 4. Analyzing Requests by Component

A request can carry data via path, query, headers, and body. Each location has its own rules and errors.

### 4.1. Path Parameters

Example:

```text
GET /orders/{orderId}
```

Tests should include:

- Valid and existing ID.
- Validly formatted but non-existent ID.
- Malformed ID.
- Empty ID or missing segment if the router allows such a request to reach the API.
- ID belonging to another user/tenant.
- ID of a deleted resource or one in a special state.

Distinguish format errors, not found, and unauthorized according to the contract. Do not assume every system must return the same status for these cases.

### 4.2. Query Parameters

Example:

```text
GET /orders?status=PAID&page=1&pageSize=20&sort=createdAt,desc
```

Check:

- Valid values and default values.
- Missing, empty, repeated, or wrong-type parameters.
- Boundary values such as `page=0`, `pageSize=1`, `pageSize` at the limit and over the limit.
- Filters matching no records.
- Combining multiple filters.
- Sorting by supported fields and unsupported fields.
- Unrecognized parameters: ignored or rejected per contract.

If the API accepts repeated parameters like `status=PAID&status=PENDING`, determine whether the semantics are OR, AND, taking the first/last value, or invalid.

### 4.3. Headers

Headers can affect authentication, formatting, caching, compatibility, and traceability:

- `Authorization` or equivalent authentication mechanism.
- `Content-Type` and `Accept`.
- `Idempotency-Key`.
- `If-Match` or version/ETag when optimistic concurrency is present.
- Correlation/request ID.
- Version header or tenant context if used by the contract.

Check missing, malformed, expired, or conflicting headers. Do not record real tokens or secrets in test reports.

### 4.4. Request Body

For a JSON body, check:

- Valid body matching the schema.
- Missing required fields.
- Missing optional fields.
- `null`, empty string, whitespace, `0`, `false`, and empty array when they carry different meanings.
- Wrong data types.
- Values outside allowed enums or domains.
- Unsupported fields or extra fields.
- Nested fields missing or wrong type.
- Conflicts across multiple fields.
- Boundary values and large payloads up to limits.

Do not conflate "missing field" and `null` if the contract distinguishes them. Similarly, do not treat `0` or `false` as absent values if they are valid.

## 5. Designing Assertions for Responses

Responses must be checked across multiple layers. HTTP status is only one part.

### 5.1. Assertion Layers

1. **Protocol:** status code, content type, headers, and response format.
2. **Schema:** required fields, data types, enums, nullability, and nested structures.
3. **Value:** specific values, data domains, formats, and relationships between fields.
4. **Business behavior:** state, calculations, permissions, and business rules.
5. **Side effects:** persisted data, events, transactions, or dependent calls.
6. **Security:** no data leakage or unauthorized actions performed.

### 5.2. Example Order Creation Response

Request:

```http
POST /orders
Content-Type: application/json
Authorization: Bearer <test-token>
Idempotency-Key: test-order-001
```

```json
{
  "customerId": "C-100",
  "items": [
    { "productId": "SKU-01", "quantity": 2 }
  ],
  "currency": "VND"
}
```

Illustrative response:

```json
{
  "orderId": "ORD-9001",
  "status": "PENDING_PAYMENT",
  "currency": "VND",
  "totalAmount": 200000
}
```

Assertions can include:

- Status matches the resource creation contract.
- Response has `orderId`, `status`, `currency`, `totalAmount` with the correct types.
- `status` equals the specified initial state.
- Total amount equals an independent calculation from price fixtures and quantity.
- Order is saved and linked to the correct customer.
- Inventory or reservation changes accurately per rules.
- No extra orders or unintended transactions are created.

A success status does not prove all of the above are correct.

### 5.3. Assertions for Error Responses

When a request is rejected, check:

- Status and error code per contract.
- Consistent error structure.
- Offending field or parameter is indicated if required by the contract.
- Message does not expose stack traces, secrets, or internal data.
- No unintended business data changes occur.
- No success events are emitted or unnecessary downstream calls made.

For example, if quantity exceeds stock, do not just check that the response is an error; verify that the order was not created and stock was not deducted.

## 6. Equivalence Partitioning and Boundary Values for APIs

APIs often have many input fields and constraints. Equivalence partitioning helps pick representatives; boundary values focus on edges where logic frequently fails.

### 6.1. Product Quantity Example

Suppose `quantity` must be an integer from 1 to 10.

| Partition | Representative value | Expected result |
|---|---:|---|
| Valid at lower boundary | 1 | Accept |
| Valid inside domain | 5 | Accept |
| Valid at upper boundary | 10 | Accept |
| Invalid below lower boundary | 0 | Reject |
| Invalid negative | -1 | Reject |
| Invalid above upper boundary | 11 | Reject |
| Wrong type | `"5"` if coercion is disallowed | Reject |
| Non-integer | 1.5 | Reject |
| Missing or null | omitted / `null` | Per required/optional contract |

### 6.2. Testing Pagination Boundaries

If `pageSize` is from 1 to 100:

- 0: below domain.
- 1: valid lower boundary.
- 2: near lower boundary.
- 99: near upper boundary.
- 100: valid upper boundary.
- 101: above boundary.
- Strings, negative numbers, decimals, and oversized values: check type and limits.

If the API automatically clamps over-limit values to 100, the expected result must reflect that policy; do not assume it always rejects.

### 6.3. Special Values in JSON

The following cases can carry different meanings:

| Form | Question to verify |
|---|---|
| Missing field | Keep old value, use default, or report an error? |
| `null` | Clear value, no change, or invalid? |
| `""` | Is an empty string valid? |
| `"   "` | Is it trimmed before validation? |
| `0` | Is it a valid numeric value or mistaken for missing? |
| `false` | Is it preserved as a valid Boolean value? |
| `[]` | Does an empty list mean clear all or do nothing? |

For PATCH, the distinction between a missing field, `null`, and a concrete value is often especially important.

## 7. Designing with Decision Tables and Business Rules

An operation can receive a schema-valid request that is invalid by business rules. Decision tables help organize conditions affecting the outcome.

### 7.1. Order Creation Example

Suppose the rules are:

- Customer must be active.
- Product must be sellable.
- Stock must be sufficient.
- Order total must meet the minimum if using a special shipping method.

| Condition | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Customer active | Yes | No | Yes | Yes | Yes |
| Product sellable | Yes | Yes | No | Yes | Yes |
| Stock sufficient | Yes | Yes | Yes | No | Yes |
| Minimum met | Yes | Yes | Yes | Yes | No |
| Outcome | Accept | Reject | Reject | Reject | Reject special method or choose alternative per rule |

Each column can become a test group. With more conditions, pairwise or t-wise can be used to select combinations, then high-risk cases and precedence rules added.

### 7.2. Testing Precedence Conditions

If an account is locked and a product is out of stock simultaneously, which error does the API return? The contract might specify validation order or only require a general error. Confirm:

- Are all errors returned together?
- Which error takes precedence?
- Is stock information leaked to an unauthorized caller?
- Does the system perform any side effects before rejecting?

Do not write tests that depend on error order if order is not guaranteed.

## 8. Authentication and Authorization per Operation

Authentication answers "who is calling?"; authorization answers "what is the caller allowed to do on which resource?". Each operation must be tested along both dimensions.

### 8.1. Authentication Partitions

- No credentials.
- Malformed credentials.
- Invalid or expired token.
- Valid token missing required scope/claim.
- Locked or disabled account.
- Valid credentials across multiple supported mechanisms.

### 8.2. Role-Based and Resource-Based Authorization

Example with `GET /orders/{id}`:

| Caller | Resource | Expected outcome |
|---|---|---|
| Owner | Own order | Allow read |
| Owner | Another person's order | Deny or conceal existence per policy |
| Admin | Order within administrative scope | Allow per scope |
| Viewer | Read-only shared order | Allow read, disallow update |
| Anonymous | Any private order | Reject per contract |

Do not just check buttons in the UI. Call the API directly with each identity to verify server-side enforcement.

### 8.3. Object-Level Authorization

A common defect is an API checking that the user has a valid role without checking permissions on the specific object. Tests must swap `orderId` to a resource belonging to another tenant or owner while keeping the same token to verify data boundaries.

### 8.4. No Data Leakage on Rejection

For unauthorized requests, check that the returned body, error details, metadata, and logs do not disclose sensitive information. Verify data is not unintentionally read, updated, or deleted.

## 9. Designing State Transition Tests Through APIs

Many APIs perform state changes. An operation may be valid in one state and rejected in another.

Example order lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submit
    PENDING_PAYMENT --> PAID: payment approved
    PENDING_PAYMENT --> PAYMENT_FAILED: payment declined
    PAYMENT_FAILED --> PENDING_PAYMENT: retry allowed
    PAID --> CANCELLED: cancel if policy allows
    DRAFT --> CANCELLED: cancel
```

This diagram is illustrative only. Actual states and transitions must come from the business contract.

### 9.1. Operation and State Matrix

| Operation | DRAFT | PENDING_PAYMENT | PAID | CANCELLED |
|---|---|---|---|---|
| Submit | Allow | Reject | Reject | Reject |
| Retry payment | Reject | Per policy | Reject | Reject |
| Cancel | Allow | Per policy | Per refund conditions | Reject or idempotent per contract |
| Update items | Allow | Reject | Reject | Reject |

Each cell in the matrix is a test or group of tests with a specific expected result. Do not just check status; verify post-request state and side effects.

### 9.2. Validating Legal and Illegal State Transitions

For each transition:

- Initial state is correct.
- Request has valid data.
- Operation is permitted.
- Response reflects the outcome per contract.
- New state is correct.
- Events or side effects occur exactly once.

For illegal transitions:

- API rejects per contract.
- State does not change.
- No successful transaction or event is created.
- Related data is not altered outside rules.

### 9.3. Multi-Step API Flows

A test flow might include:

1. `POST /orders` to create an order.
2. `GET /orders/{id}` to read initial state.
3. `POST /orders/{id}/submit` to submit the order.
4. Simulate payment approval.
5. `GET /orders/{id}` to verify `PAID`.
6. `POST /orders/{id}/cancel` if policy allows.
7. Read the order again and verify state, refund, and inventory per rules.

Each step must check output and state before using IDs or data in the next step. If order creation fails, do not continue using an assumed ID.

## 10. Testing Idempotency, Retries, and Network Errors

Clients may resend requests on timeout or lost responses. If an operation creates transactions or resources, retries must not create duplicate effects when the contract commits to idempotency.

### 10.1. Idempotent vs. Non-Idempotent

An operation is idempotent when repeating the same request as defined by the contract does not change the final outcome beyond the effect of the first execution. HTTP methods often suggest semantics, but the API must explicitly define actual behavior.

Examples:

- `GET` typically does not alter business state.
- `PUT` typically represents state replacement and can be idempotent.
- `DELETE` is typically idempotent with respect to resource state even if subsequent responses differ.
- `POST` creating an order is typically not idempotent without an idempotency mechanism.

Do not infer semantics from the method alone; read the operation contract.

### 10.2. Testing Idempotency Keys

Suppose `POST /payments` supports `Idempotency-Key`:

| Test | Request | Expected result |
|---|---|---|
| IDP-01 | First send with key K | Creates one payment |
| IDP-02 | Resend same body and key K | Returns equivalent result or references prior result; does not create a second payment |
| IDP-03 | Same key K but different body | Reject per contract; does not overwrite prior payment |
| IDP-04 | New key K2 with valid body | Processed as a new request per policy |
| IDP-05 | Retry after timeout when first result is unknown | Looks up or returns consistent result; does not create duplicate transaction |

### 10.3. Testing Network Errors and Retries

Distinguish the scenarios:

- Request never left the client.
- Request reached the server, but server has not processed it.
- Server processed it, but response was lost.
- Server returned a transient error.
- Server returned a business error that should not be retried.

Expected results differ per scenario. Tests should verify downstream call counts, transaction ID, final state, and backoff policy if in scope.

## 11. Pagination, Filtering, and Sorting

Listing operations must be tested for completeness, stability, and access permissions.

### 11.1. Pagination

- First page, middle page, last page.
- Out-of-range page.
- Page size at boundary and over limit.
- Empty dataset or single-record dataset.
- No missing or duplicate IDs across pages within the same snapshot.
- Malformed, expired, or tampered cursor/token.

### 11.2. Filtering

- Each filter individually.
- Combined filters.
- Values matching no records.
- Invalid or unsupported values.
- Checking subset relationships when adding AND conditions if semantics guarantee it.

### 11.3. Sorting

- Ascending and descending.
- Supported and unsupported sort fields.
- Null or equal values.
- Stable sort with a secondary key if pagination requires deterministic ordering.
- Disallowing arbitrary sorting on sensitive fields if restricted by policy.

### 11.4. Consistency Checks

With the same snapshot, filters, and permissions, changing page size must not drop or duplicate records. If data changes during querying, check published snapshot/cursor semantics; do not impose invariants that the API does not guarantee.

## 12. Concurrency and Data Consistency Testing

An API can receive multiple requests simultaneously. Race condition bugs often do not appear in sequential tests.

Example of two requests buying the last item simultaneously:

- Initial inventory is 1.
- Requests A and B both check inventory.
- Both may see inventory as 1.
- If the update is not atomic, two orders could both be accepted.

Concurrency tests must verify the invariant: cannot oversell inventory per contract.

Scenarios to consider:

- Two requests updating the same resource concurrently.
- Two requests submitting or canceling the same order concurrently.
- Concurrent retries with the same idempotency key.
- Updates with an old version or stale ETag.
- One operation succeeding while another times out.

If the API supports optimistic locking, test sending two requests with the same version; one may succeed, while the other must be rejected or require re-reading per contract.

## 13. Designing Tests for Errors and Unsuccessful Responses

Do not just check "an error occurred." Distinguish protocol errors, authentication errors, data errors, business errors, and dependency errors.

| Error group | Example | What to verify |
|---|---|---|
| Routing/method | Non-existent path or unsupported method | Status and error format per contract |
| Authentication | Missing token, expired token | Reject; return no private data |
| Authorization | No permission on resource | Reject; no side effects |
| Validation | Body violates schema, out-of-domain value | Error pinpoints field/rule per contract |
| Business rule | Canceling a completed order | Reject per transition rule |
| Not found | ID does not exist | Response and no data created |
| Conflict | Stale version, incompatible state | Report conflict; current state preserved |
| Dependency | Downstream timeout or unavailable | Retry/fallback/error mapping per policy |
| Rate limit | Sending over quota | Reject or delay per contract; related headers if any |

### 13.1. Do Not Check Only Error Codes

For each error case, verify:

- Status and error code.
- Response schema and message.
- No exposure of stack traces, secrets, or other users' information.
- No partial data writes if the operation must be atomic.
- No success events emitted or invalid transactions executed.
- Whether it is retryable according to error classification.

## 14. Designing Tests by Specific Operation

### 14.1. Create Operation

Example `POST /customers` or `POST /orders`:

- Minimal valid data and full valid data.
- Missing required fields, wrong types, invalid enums.
- Duplicate identifiers or uniqueness violations.
- Creation permissions and tenant scope.
- Boundary values and large payloads.
- Response contains correct ID and status.
- Record persisted properly; no duplicates on retry per contract.

### 14.2. Read Operation

Example `GET /orders/{id}`:

- Existing, non-existent, and malformed IDs.
- Owner, Admin, Viewer, and unauthorized users.
- Resource states and sensitive fields.
- Filtering, sorting, pagination.
- Response does not modify data.
- Cache/ETag or consistency if in the contract.

### 14.3. Update Operation

Example `PATCH /orders/{id}`:

- Only permitted fields updated.
- Missing field differs from `null`.
- Disallow modifying immutable fields such as owner or ID.
- Updating one field does not wipe out other fields.
- Current and stale Version/ETag.
- Updating in each state.
- Side effects and events occur exactly once.

### 14.4. Delete/Cancel Operation

- Resource exists and is permitted to be deleted/canceled.
- Unauthorized or wrong owner.
- Resource in a disallowed state.
- Repeated requests per idempotent semantics.
- Related data handled properly: refund, inventory release, audit retention.
- Reading back after the operation reflects the right state.

### 14.5. Batch Operation

- Empty list, single element, multiple elements, and maximum limit.
- One invalid element among valid elements.
- Atomic vs. partial success per contract.
- Result ordering and correlation to input.
- Duplicate IDs and repeated elements.
- Whether retrying the whole batch creates duplicate effects.

## 15. Endpoint/Operation Test Matrix

A consolidated matrix helps uncover gaps between operations and test types.

| Operation | Contract/schema | Positive | Negative/boundary | Auth/permission | Business/state | Side effect/retry |
|---|---|---|---|---|---|---|
| `POST /orders` | Yes | Create valid order | Missing field, boundary qty, low stock | Customer/tenant | Price, tax, initial state | Save order, reservation, idempotency |
| `GET /orders/{id}` | Yes | Read valid order | Invalid/non-existent ID | Owner/Admin/other tenant | Viewable fields | No data modification |
| `PATCH /orders/{id}` | Yes | Edit permitted fields | Null, wrong type, forbidden field | Role and owner | State allowing edits | Version, event, persisted data |
| `POST /orders/{id}/cancel` | Yes | Valid cancel | Cancel closed order | Owner/operator | Transition and refund | Do not refund twice |
| `GET /orders` | Yes | Valid list | Invalid filter/sort/page | Data scope | Results match filter | No missing/duplicate across pages |

The matrix is a planning tool, not proof that tests ran. Each critical cell should link to test IDs and execution status.

## 16. Detailed Test Case Example for Order Creation API

Suppose the requirements are:

- An active customer can create an order for themselves.
- Each item must have a valid product ID and quantity from 1 to 10.
- Inventory must be sufficient.
- Total amount is calculated from server-side prices; never trust client-sent prices.
- New orders start in `PENDING_PAYMENT` state.
- Resending the same request and idempotency key does not create a second order.

### 16.1. Test List

| ID | Condition/Input | Expected result |
|---|---|---|
| API-ORD-01 | Active customer; valid item; sufficient stock | Create order; status `PENDING_PAYMENT`; total calculated from server price |
| API-ORD-02 | Missing `customerId` if required field | Reject validation; do not create order |
| API-ORD-03 | Quantity = 1 | Accept if stock sufficient |
| API-ORD-04 | Quantity = 10 | Accept if stock sufficient and limit inclusive |
| API-ORD-05 | Quantity = 0 | Reject; do not create order |
| API-ORD-06 | Quantity = 11 | Reject; do not create order |
| API-ORD-07 | Product does not exist | Reject per error contract |
| API-ORD-08 | Stock less than quantity | Reject; do not deduct stock erroneously |
| API-ORD-09 | Client sends price lower than server price | Server uses server price or rejects field per contract; never uses unauthorized client price |
| API-ORD-10 | Inactive customer | Reject; do not create order |
| API-ORD-11 | Valid token but customerId belongs to someone else | Reject; do not create order for someone else |
| API-ORD-12 | Resend same body and idempotency key | Return result per contract; only one order created |
| API-ORD-13 | Same idempotency key but different body | Reject conflict; do not overwrite original order |
| API-ORD-14 | Two concurrent requests buying the last item | Do not oversell stock; consistent state and outcomes |

### 16.2. Required Assertions for Success Tests

- Response status and schema are correct.
- `orderId` is created and queryable.
- `customerId` is linked accurately.
- Each line item has accurate product ID and quantity.
- Unit price is pulled from a trusted pricing source.
- Total amount matches independent calculation rules.
- Status is `PENDING_PAYMENT`.
- Reservation or inventory is updated per design.
- Only one order is created for the idempotency key.

### 16.3. Assertions for Rejection Tests

- Response has appropriate status and error code.
- No new order is saved.
- No erroneous reservation or stock deduction occurs.
- No payment request is made.
- No success `OrderCreated` event is emitted if the contract requires emitting only after commit.
- Other customers' data is not exposed.

## 17. Designing Tests for Versioning and Contract Compatibility

APIs are often used by multiple consumers. Schema or semantic changes can break clients even when endpoints still return success statuses.

Check:

- Whether required response fields were removed or changed type.
- Whether new enums break old clients unable to handle them.
- Whether new fields were added compatibly.
- Whether defaults or nullability changed.
- Whether error codes or statuses changed semantics.
- Whether old operations remain supported within the committed period.
- Whether consumers depend on unguaranteed ordering or fields.

Contract tests between provider and consumer can verify committed interactions. Supplement with integration tests for real dependencies and end-to-end tests for critical flows.

### 17.1. Consumer-Driven Contracts

Consumers can publish minimal expectations regarding requests/responses they use. Providers run contract tests to verify the implementation meets those expectations. Contracts should focus on consumed behavior and avoid locking onto non-contractual details.

### 17.2. Checking Backward Compatibility

For a new API version, run existing consumer contract suites and test legacy response cases. If a change is breaking, versioning or an approved transition plan is needed.

## 18. Data, Environment, and Reproducibility

API tests depend on server-side data and state. Control them for stable results.

Record:

- Base URL, environment, and API version.
- Build/commit or deployment ID.
- Identity, role, tenant, and scope of test accounts.
- Data IDs and initial states.
- Prices, stock, clock, and relevant configuration.
- Idempotency key, request ID, and correlation ID.
- Responses, post-processing data, and verification timestamps.

### 18.1. Data Setup and Cleanup

- Use fixtures with test-specific identifiers.
- Do not share records that concurrent tests can mutate simultaneously.
- Establish initial state through controlled APIs/fixtures.
- Clean up data after tests or use isolated namespaces.
- Save evidence before deleting fixtures when a test fails.
- Do not include real personal data or credentials in reports.

### 18.2. Avoiding Order-Dependent Tests

An order creation test should not require another test to run first to create the customer, unless it is an intentional flow test. For independent tests, set up preconditions themselves and verify after execution.

## 19. Test Specification Template for an Operation

```markdown
## API Test: [Operation ID]

- Requirement ID:
- API/Service:
- Endpoint:
- HTTP method:
- API version:
- Business purpose:
- Risk:

### Preconditions
- Identity/role/tenant:
- Resource state:
- Test data:
- Configuration/dependencies:

### Request
- Path parameters:
- Query parameters:
- Headers:
- Body:

### Expected response
- Status:
- Headers:
- Schema:
- Values:
- Error format if applicable:

### Business assertions
- State transition:
- Calculated values:
- Authorization:
- Side effects:
- No-side-effect assertions:

### Traceability and evidence
- Test ID:
- Requirement/Rule ID:
- Endpoint/Operation ID:
- Request/Correlation ID:
- Evidence:
- Execution status:
```

## 20. Tracing Requirements, Endpoints, and Tests

Traceability shows which rule is tested on which operation and what gaps remain.

| Requirement/Rule | Endpoint/Operation | Test ID | Required evidence |
|---|---|---|---|
| BR-ORD-01: Customer must be active | `POST /orders` / `createOrder` | API-ORD-10 | Request, response, verification of no order |
| BR-ORD-02: Quantity from 1 to 10 | `POST /orders` / `createOrder` | API-ORD-03..06 | Request body and validation response |
| BR-ORD-03: Must not exceed stock | `POST /orders` / `createOrder` | API-ORD-08, 14 | Stock state and transaction outcomes |
| BR-ORD-04: Price retrieved from server | `POST /orders` / `createOrder` | API-ORD-09 | Price fixture, request, saved order |
| BR-ORD-05: No duplicates on retry with same key | `POST /orders` / `createOrder` | API-ORD-12, 13 | Idempotency key, order ID, record count |
| BR-ORD-06: Only owner/Admin can read | `GET /orders/{id}` / `getOrder` | API-READ-01..05 | Identity, resource owner, response |

Each test should have a stable ID. If a test covers multiple rules, list all links. If a rule is enforced across multiple operations, test at the appropriate boundaries rather than assuming testing one endpoint proves the entire flow.

## 21. Common Mistakes

**Checking only status codes.** A response can succeed while data or state is wrong. Check schema, values, business logic, and side effects.

**Treating endpoint and operation as one.** The same URL can have multiple methods and different semantics. Inventory by method/operation.

**Testing only valid requests.** Missing fields, nulls, wrong types, boundary values, and condition combinations are where defects frequently hide.

**Ignoring object-level authorization.** A valid role does not imply access to every ID. Check owner, tenant, and scope.

**Not checking side effects on error.** A rejected request may still write partial data or call downstream services. Verify state remains unchanged when required by the contract.

**Assuming retries are always safe.** Transaction-creating requests can be duplicated. Test idempotency and lost-response scenarios.

**Not verifying state transitions.** An API may return success while transitioning to the wrong state or allowing illegal transitions.

**Testing pagination on mutating data.** Differences can stem from unstable snapshots. Pin data or verify actual consistency semantics.

**Sharing data across tests.** Parallel test runs can alter each other's outcomes. Isolate fixtures and IDs.

**Ignoring version compatibility.** Field or enum changes can break consumers even when provider tests pass. Run consumer contract tests.

## 22. API Test Suite Review Checklist

Before completing tests for an operation, check:

- Have the endpoint, method, and operation ID been identified?
- Do the purpose and business rules have clear sources?
- Have path, query, headers, and body been analyzed?
- Are there corresponding tests for required, optional, nullable, default, and enum rules?
- Are equivalence partitioning and boundary values applied to critical fields?
- Are there positive, negative, and condition combination tests?
- Are status, headers, schema, and response values verified?
- Do expected results verify business rules and state?
- Have authentication, role, owner, tenant, and object-level authorization been tested?
- Do error cases verify no unintended side effects occur?
- Have retries, idempotency, and timeouts been considered?
- Are pagination, filtering, sorting, and concurrency in scope?
- Are there integration/contract tests for critical dependencies?
- Are data and environments reproducible?
- Can test IDs be traced to requirements and operations?
- Have untested cases or unconfirmed assumptions been documented?

## 23. Knowledge Self-Check

1. How does an endpoint differ from an operation?
2. Why is testing `POST /orders` by checking only HTTP 201 insufficient?
3. In PATCH, why must a missing field, `null`, and the value `0` be distinguished?
4. How do you test object-level authorization?
5. If a payment creation request times out after the server processed it, what must tests verify when the client retries?
6. Why must state transition tests verify both post-request state and side effects?
7. When can the set of IDs be compared between two different pagination approaches?
8. How do contract tests and integration tests complement each other?

**Suggested answers:**

1. An endpoint is the resource access point; an operation is the specific behavior executed at that endpoint with a defined method and semantics.
2. Because status does not prove schema, prices, total amount, state, permissions, persisted data, or side effects are correct.
3. Because a missing field may retain an old/default value, `null` may delete or be invalid, whereas `0` may be a valid value.
4. Keep the same token while changing the resource ID to a resource belonging to another owner/tenant; verify the API rejects it and neither exposes nor modifies data.
5. Verify that the same idempotency key does not create a second payment; state and transaction ID are consistent; if key/body conflict, handle per contract.
6. Because a success response does not guarantee a correct state transition, and mid-flight errors can produce partial side effects.
7. When using the same snapshot, filters, permissions, and stable sort; if the contract guarantees only the set, compare sets; if it guarantees order, compare sequences.
8. Contract tests verify published behavior between consumer/provider; integration tests verify real components connect and collaborate accurately in a test environment.

## 24. Key Takeaways for API Test Design

- Design by individual endpoint and operation, not just by URL.
- Use the API contract alongside business rules as the source of expected results.
- Verify path, query, headers, body, response, and side effects.
- Combine equivalence partitioning, boundary values, decision tables, and state transitions.
- Test authentication, authorization, and per-resource permissions.
- Verify status/schema/values alongside persisted state and side effects.
- Test retries, idempotency, pagination, and concurrency per committed semantics.
- Keep data and environments reproducible; distinguish API bugs from dependency failures.
- Trace test IDs back to requirements, endpoints, operations, and evidence.
- Clearly report assumptions and unconfirmed gaps; do not guess expected behavior.
