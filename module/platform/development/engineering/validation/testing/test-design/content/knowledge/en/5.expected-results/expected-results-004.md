# Defining Expected Results for Invalid Inputs and Error Conditions

An error-testing test case is only valuable when the tester knows precisely how the system must respond to invalid inputs or an unmet processing condition. Expected results must describe what the caller observes, which data is accepted or rejected, the system state after the operation, and which side effects are permitted to occur.

Within **VALIDATION_TESTING_TEST_DESIGN**, defining expected results for invalid inputs is the step that turns business rules into verifiable test criteria. Testers must distinguish syntax errors, data type errors, value domain errors, business rule violations, state conflicts, authentication/authorization errors, and failures from dependent systems. Each category has different causes, responses, and handling behavior. If all of them are lumped into a single "failure" message, the test case lacks precision and makes it hard to determine whether the product behaves properly.

## 1. Expected Results of an Error Case

An **expected result** is the advance description of the behavior the system must exhibit when a test case is executed with defined preconditions and data. For error cases, the expected result is not just "the system reports an error". It must answer the following questions:

- Does the system reject the request or continue processing?
- At which step and under which rule is it rejected?
- What status code, error code, and message does the caller receive?
- Which data field or business condition is the error attached to?
- Does the system preserve pre-operation data and state?
- Which side effects occurred or are prohibited from occurring?
- Can the caller fix the data, retry, or take another action?
- What evidence exists to verify the outcome?

For example, if an order creation request has quantity equal to 0, expected results may include: the system rejects with an invalid quantity data error; specifies the line item and quantity field; creates no order; reserves no inventory; emits no order creation event. This result is concrete enough to verify the API response, stored data, and event log.

### 1.1. Distinguishing Input Errors from Operational Errors

Not every failure response stems from invalid input.

| Scenario Group | Cause | Interpretation |
|---|---|---|
| Invalid input | Missing required field, wrong type, wrong format, or out of value domain | Caller needs to fix request data or structure |
| Business rule violation | Data is validly formatted but fails a business condition | Request is rejected per confirmed rules |
| State conflict | Operation does not fit current state or data has changed | Caller needs to read fresh state or follow another flow |
| Authentication/authorization error | Invalid identity or lacking permission to execute | Request is rejected per access policy |
| Dependency/infrastructure failure | Database, external service, or network unavailable | May require retry or incident handling; do not conclude input data is wrong |
| Internal error | System encounters an unhandled situation | Return error per contract, log for investigation, and avoid exposing internal details |

Correctly distinguishing error categories helps testers select appropriate expected results. For example, a request with a valid quantity when the inventory service is temporarily unresponsive should not be returned as an "invalid quantity" error. Assigning the wrong error type may cause users to edit valid data pointlessly when the real cause is an operational failure.

### 1.2. Results Must Be Observable and Measurable

Avoid writing expected results with vague phrases such as:

- System handles properly.
- Displays appropriate error.
- No issues.
- Data is unaffected.

Instead, specify verifiable indicators. Example:

- HTTP status is **422** per the project's API contract.
- Error code is **INVALID_QUANTITY**.
- Error details reference **items[0].quantity**.
- No new order record exists.
- Available inventory quantity is unchanged.
- No **OrderCreated** event is emitted.
- Response contains a correlation ID for log lookup, without containing stack traces or secrets.

Each expected result should tie back to a requirement source or acceptance criterion. If requirements do not yet define error codes, error ordering, or post-failure data behavior, log it as a question requiring confirmation. Do not turn tester preferences into product rules.

## 2. Classifying Invalid Inputs and Error Conditions

Error classification helps the test team identify equivalence classes, select boundary values, and create targeted test cases. A single request may contain multiple errors simultaneously, so clearly state the verification scope for each category and how the system handles their combination.

### 2.1. Missing Required Fields

A required field is absent from the request or lacks a value per contract.

Examples:

- Missing line items list when creating an order.
- Missing product ID in a line item.
- Missing shipping address when business rules require an address.
- Missing required authentication key or credentials.

Determine which fields the system validates, whether errors are returned at request level or field level, and whether it returns a list of multiple missing fields or only the first error. For APIs receiving JSON, distinguish an omitted property from a property explicitly sent as **null**.

### 2.2. Null, Empty, and Whitespace-Only Values

The following representations can carry different meanings:

- Omitting the property.
- Sending the property with value **null**.
- Sending an empty string **""**.
- Sending a string containing only spaces or whitespace characters.
- Sending an empty array **[]** or empty object **{}**.

For example, recipient name may be required to be non-empty. A whitespace-only string may need to be treated as empty after normalization. An empty product list may be invalid, whereas an empty filter list may mean no filters applied. Expected results must be based on the business meaning of each field.

### 2.3. Wrong Data Type or Format

Data may not match the type or structure specified by the contract:

- Quantity receives a string instead of an integer.
- Date arrives in an unsupported format.
- Email lacks valid structure.
- Identifier has invalid format.
- List field receives a single object.
- Boolean value receives string **"true"** when the contract requires a Boolean.

Clarify whether the system coerces types or rejects. For example, is string **"3"** converted to integer 3 or rejected? If the API supports multiple representations, those cases must be documented in the contract and tested separately.

### 2.4. Out-of-Domain Values and Limit Violations

A value of the right type can still fall outside the allowed domain:

- Quantity equal to 0 or negative.
- Quantity exceeding the maximum limit.
- String longer than permitted character count.
- Date outside supported range.
- Percentage exceeding limit.
- File size exceeding maximum limit.

With a lower bound of 1 and upper bound of 99, values to consider include 0, 1, 2, 98, 99, and 100. Values just below, at, and just above boundaries help verify comparison operators and boundary inclusivity rules. If limits can vary by configuration or role, check the configuration source and applicability conditions.

### 2.5. Business Rule Violations

Inputs can be correctly typed and formatted yet still unacceptable under business rules.

Examples:

- Product exists but is discontinued.
- Account exists but is ineligible to use the voucher.
- End date is validly formatted yet precedes start date.
- Order has a valid total amount but is below the minimum threshold.
- Account has already used a single-use benefit.

These errors usually require an error code expressing the business condition, rather than returning a generic format error. Determine what data in the response can help the user remediate without exposing unauthorized information.

### 2.6. Conflicts Between Fields or Between Request and Current State

Each individual field may be valid while their combination is invalid:

- End date earlier than start date.
- Sum of line item quantities exceeds order limit.
- Discount code does not apply to the product group in the cart.
- Document version mismatches the version currently being edited.
- Order quantity is valid per field limit yet exceeds current inventory.

These cases must be verified at the relational or contextual level. Do not merely test each field independently and conclude the feature is covered.

### 2.7. State Conflicts, Duplicates, and Disallowed Operations

A structurally valid request may still be impossible to execute because the object is in an unsuitable state:

- Cancelling a delivered order.
- Paying an expired order.
- Editing a locked record.
- Creating a record conflicting with an existing unique key.
- Resending a non-idempotent operation.

The result may be a state conflict or data conflict. Determine whether the system returns the current state or conflict info, allows refreshing and retrying, and whether any changes were persisted before rejection.

### 2.8. Authentication, Authorization, and Rate Limiting

These conditions are not input format errors, yet they are critical rejection branches requiring dedicated expected results:

- Missing, invalidly signed, or expired token.
- Logged-in user lacks permission on the resource.
- User attempts to access data belonging to another account.
- Exceeding the request rate limit within a time window.
- Lacking permission to perform an administrative action.

Responses must align with security policy. In some cases, the system must avoid disclosing whether a resource exists. For rate limiting, wait duration or retry information may need to be returned per contract.

## 3. Defining the Error Response Contract

A good error response should be consistent, machine-processable, and informative enough for users or operators to understand next steps. Not all APIs use the exact same structure, yet the project must specify minimum components.

### 3.1. Components to Specify

| Component | Purpose | Example |
|---|---|---|
| Protocol status code | Indicates outcome category at HTTP or protocol level | **400**, **401**, **403**, **409**, **422** |
| Business error code | Identifies violated rule or condition | **INVALID_QUANTITY**, **INSUFFICIENT_STOCK** |
| Message | Brief explanation for caller | "Quantity must be greater than 0." |
| Error details | Points to related field or object | **items[0].quantity** |
| Correlation ID | Aids log lookup across components | **requestId** |
| Guidance | Suggests data fix or next action | Check quantity and resubmit request |

Error codes should be stable so clients do not have to parse message strings. Messages may be translated or rephrased, while error codes retain their meaning. Do not use display messages as the sole identifier of an error.

### 3.2. Choosing Appropriate Status Codes

For HTTP APIs, common codes include:

| HTTP Status | Typical Meaning | Example Scenarios |
|---|---|---|
| **400 Bad Request** | Request cannot be processed due to invalid syntax or structure | Malformed JSON, unreadable request |
| **401 Unauthorized** | Missing or invalid authentication credentials | Missing, invalid, or expired token |
| **403 Forbidden** | Identity established but not permitted to execute | User lacks permission to cancel order |
| **404 Not Found** | Requested resource not found or intentionally hidden | Order ID does not exist within user's visible scope |
| **409 Conflict** | Request conflicts with current state or data | Duplicate key record, version already changed |
| **422 Unprocessable Content** | Request structure is readable but content fails processing conditions per contract | Negative quantity, end date before start date |
| **429 Too Many Requests** | Rate limit exceeded | Too many requests sent within time window |
| **500 Internal Server Error** | Unexpected error during internal processing | Unhandled exception |
| **503 Service Unavailable** | Service temporarily unavailable | Dependent service down |

Exact usage must follow the API contract and project conventions. For example, one project may use **400** for many validation error types; another separates **400** for syntax and **422** for invalid content. What matters is consistent selection, documentation, and test verification.

Never return **500** merely because the user sent invalid data. Conversely, database or dependent service failures should not be disguised as validation errors. If the API supports retries, specify conditions, limits, and wait-time details.

### 3.3. Error Response Structure Example

An API might use a unified structure like this:

~~~json
{
  "code": "VALIDATION_FAILED",
  "message": "Request contains invalid fields.",
  "details": [
    {
      "field": "items[0].quantity",
      "code": "INVALID_QUANTITY",
      "message": "Quantity must be greater than zero."
    }
  ],
  "requestId": "req-8f21"
}
~~~

This is an illustrative structure, not a mandatory format. If the project adopts Problem Details per RFC 9457, verify the exact fields and conventions of that format. In all cases, expected results should verify error codes, field paths, response data types, and information that must not appear—such as passwords, tokens, internal queries, or stack traces.

### 3.4. User Messages vs. Diagnostic Information

User messages should state what needs fixing, use understandable language, and avoid blaming the user. Internal logs can contain additional technical details for investigation, yet should not return full internal details to the client.

Example:

- User message: "Quantity must be greater than 0."
- Machine-readable error code: **INVALID_QUANTITY**.
- Log information: request ID, route, service version, internal error code, and stack trace stored in a system with appropriate access permissions.

Test cases need to verify both helpfulness and disclosure limits. A message can be too generic, leaving users unsure which field to fix; an overly detailed message can expose system architecture or sensitive data.

## 4. Defining Results When One or Multiple Errors Exist

A request can contain a single error or multiple errors simultaneously. The contract must specify whether the system stops at the first error or returns a list of errors. This rule affects expected results and test data design.

### 4.1. Returning First Error (Fail-Fast)

The system stops upon encountering the first error in a defined order. This fits when:

- Processing steps depend tightly on one another.
- Subsequent fields cannot be evaluated if an earlier field is invalid.
- Early stopping is needed to protect resources or security.
- The contract requires a single error.

When using fail-fast, determine whether validation order is stable. For example, if a request both lacks authentication and contains a negative quantity, the system may reject authentication before reading business payload. Test cases must reflect the specified order.

### 4.2. Returning Multiple Errors (Aggregate Validation)

The system collects multiple independent errors and returns them together. This helps with forms or multi-field requests that can be validated independently, enabling users to fix everything in one pass.

When returning multiple errors, determine:

- Which error categories can be aggregated.
- Whether dependent checks are skipped when foundational data is invalid.
- Whether a single field can have multiple errors simultaneously.
- Whether error ordering is stable.
- Whether there is a cap on returned error count.
- Whether field names and error codes are normalized.

For example, if recipient name is empty and email is malformed, the system may return both errors. Yet if the entire JSON is syntactically invalid, the system may be unable to identify fields to aggregate.

### 4.3. Error Priority Rules

When multiple conditions fail at once, you must know which error takes precedence. This order may relate to security, consistency, or interpretability.

Example:

1. Authentication and authorization are checked before revealing resource info.
2. Request structure is checked before business rules that depend on that structure.
3. Independent data rules may be aggregated.
4. Conditions depending on current state are evaluated only after resource and access rights are established.

This is an illustrative order. Projects must define their actual sequence and verify it using test cases with multiple errors. Do not assume all systems use the same order.

## 5. Defining State and Side Effects When Requests Are Rejected

A right error response alone does not prove right handling. The system may return an error yet still create a partial record, reserve stock, deduct money, or emit events. Therefore, expected results must describe both what is permitted to change and what must not change.

### 5.1. Determining Atomicity

For operations requested as a single business unit, determine atomicity: if one mandatory condition fails, is the system allowed to keep partial changes?

For example, creating an order with three product lines. If the first two lines are valid but the third exceeds stock, the contract may require rejecting the entire order. Expected results then include:

- No new order created.
- No stock reserved for the first two lines.
- No points deducted or benefits partially applied.
- No **OrderCreated** event emitted.
- No payment transaction recorded.
- If temporary reservations were created during processing, those reservations must be released per rules.

Some systems have partial-processing rules. In that case, requirements must clarify which lines succeed, which fail, and what the aggregate outcome looks like. Testers must not assume all operations are atomic.

### 5.2. Distinguishing Prohibited Changes from Permitted Logging

When rejecting a request, the system may still write audit logs, metrics, or operational logs. This is not necessarily an improper business change. Distinguish:

- **Prohibited business changes:** creating orders, deducting money, reserving stock, changing permissions, emitting success events.
- **Permitted operational traces:** error logs, audit records per policy, metrics counting rejected requests.
- **Side effects requiring clear definition:** sending user notifications, recording failed login attempts, incrementing rate-limit counters.

Expected results should state precisely which group must not occur and which group must be recorded. Avoid demanding "no data written anywhere" if the system is required to persist audit logs.

### 5.3. Errors Occurring After a Successful Step

A flow may consist of multiple steps: validating request, reserving resources, saving records, and emitting events. If a later step fails, the system must roll back, compensate, or retry per contract. Test cases must check the final state after that mechanism completes.

For example, if inventory reservation succeeds yet saving the order fails, the reservation must not remain hanging indefinitely. If saving the order succeeds yet emitting an event temporarily fails, the system may use an outbox or retries to ensure eventual event delivery. Do not conclude failure solely from an initial response if an asynchronous workflow is designed to complete later; verify the final state per defined deadlines and criteria.

## 6. Process for Constructing Expected Results for Error Cases

The following process can be used for each rejection condition.

### Step 1: Identify Error Trigger Condition

Explicitly note the data field, value, state, or business condition triggering the error. Use concrete data instead of vague descriptions like "bad input".

### Step 2: Identify Error Class

Classify the error as syntax, missing field, data type, value domain, field relation, business rule, state, access control, or dependency failure. If one request has multiple errors, specify the independent errors and expected processing order.

### Step 3: Identify Contract Response

Record status code, error code, message, related fields, response structure, and correlation info. Determine whether one or multiple errors are returned and any priority rules.

### Step 4: Identify Post-Processing State

Note whether the object is created, updated, locked, cancelled, or transitioned. For rejected cases, state the before and after states that must remain unchanged or change per rules.

### Step 5: Identify Side Effects

List permitted and prohibited data, resources, events, notifications, or integration calls. If compensating logic applies, specify completion deadline and evidence.

### Step 6: Identify Recovery or Retry Capability

Does the caller need to fix data, re-login, request permissions, refresh data, or wait for the service? Is retrying safe? If retrying, is there a risk of creating duplicate transactions?

### Step 7: Write Verifiable Assertions

Split expected results into independent assertions: response, data, state, side effects, security, and retryability. Link each assertion to a requirement or acceptance criterion.

## 7. End-to-End Example: Creating an Order with Invalid Data

Suppose the order creation API has an illustrative contract:

- Customer must be logged in and authorized to create orders.
- Line items list must not be empty.
- Each line must have an active sellable product ID and integer quantity of 1 or higher.
- Inventory must suffice for the entire order.
- On success, system creates order in **PENDING_PAYMENT** state, reserves stock, and emits **OrderCreated**.
- If input is invalid or stock is insufficient, the entire request is rejected with no partial order created.
- Validation errors return **422**; JSON syntax errors return **400**; missing auth returns **401**; unauthorized returns **403**; current data conflicts return **409**.

These rules are hypothetical examples illustrating how to write expected results. In real projects, status codes, error codes, and atomicity policies must come from confirmed contracts.

### 7.1. Table of Error Conditions and Expected Results

| ID | Input / Condition | Expected Response | State and Side Effects |
|---|---|---|---|
| TC-ERR-01 | Malformed JSON syntax | **400**, syntax error code per contract | No order created, no stock reserved, no events emitted |
| TC-ERR-02 | Missing line items list | **422**, required **items** error | No business data changed |
| TC-ERR-03 | Empty line items list | **422**, **EMPTY_ORDER** or specified code | No order created and no stock reserved |
| TC-ERR-04 | Quantity equal to 0 | **422**, **INVALID_QUANTITY** attached to quantity field | No order created, no stock reserved |
| TC-ERR-05 | Negative quantity | **422**, **INVALID_QUANTITY** error | No business changes created |
| TC-ERR-06 | Quantity is an unsupported string | Data type error per contract | No order or reservation created |
| TC-ERR-07 | Non-existent product ID | Product-not-found error code per published policy | No stock reserved for any line |
| TC-ERR-08 | Product exists but discontinued | Product-unavailable business rule error code | No order created |
| TC-ERR-09 | Stock lower than requested quantity | **409** or inventory error code per contract | No partial reservation; no order created |
| TC-ERR-10 | Missing valid token | **401** | No business processing executed |
| TC-ERR-11 | Valid token without permission | **403** | No order created, no stock reserved |
| TC-ERR-12 | Duplicate unique key data | **409** | No duplicate record written |
| TC-ERR-13 | Inventory service unavailable | **503** or dependency error per contract | No partial order created; temporary reservations handled per rules |
| TC-ERR-14 | Resending same request that already created an order with same idempotency key | Return result of existing order per contract | No second order or stock reservation created |

This table shows that the same "unsuccessful" outcome can have many causes and response patterns. TC-ERR-13 is a dependency failure, not invalid input. TC-ERR-14 is a valid retry case requiring idempotency verification, not a validation error.

### 7.2. Concrete Response Example for Invalid Quantity

Illustrative request:

~~~json
{
  "items": [
    {
      "productId": "SKU-100",
      "quantity": 0
    }
  ]
}
~~~

Expected results can be written as follows:

1. API returns HTTP **422**.
2. Error code is **INVALID_QUANTITY**.
3. Error details reference **items[0].quantity**.
4. Message states clearly that quantity must be an integer greater than or equal to 1.
5. No **orderId** is generated.
6. No new order record exists.
7. No inventory reservation exists.
8. **OrderCreated** is not emitted.
9. Logs/audits may be recorded per policy, containing no tokens or secret data.

Response assertions should be verified at the API boundary. Order, reservation, and event assertions must be verified through their corresponding observation channels. Checking only HTTP **422** does not prove the system created no unintended side effects.

### 7.3. When Multiple Fields Are Invalid Simultaneously

Suppose a request has both quantity 0 and a missing shipping address. If the contract specifies aggregating independent errors, expected results may require:

- Returning a single validation response.
- Having two error entries corresponding to **items[0].quantity** and **shippingAddress**.
- Each entry having a stable error code.
- Error entries ordered per published rules, or ignoring order if the contract does not guarantee ordering.
- Creating no order, reserving no stock, and emitting no events.

If the system uses fail-fast, expected results must specify which error is returned first. Do not write a test expecting two errors if the contract only promises the first error.

## 8. Designing Test Cases for Invalid Data Classes

### 8.1. Equivalence Partitioning

Divide invalid inputs into classes with similar expected behavior. For quantity:

| Class | Representative Example | Expected Result |
|---|---|---|
| Missing value | No **quantity** field | Reject for missing required field |
| Null | **quantity: null** | Reject per null handling rule |
| Wrong type | **quantity: "abc"** | Reject data type |
| Zero | **quantity: 0** | Reject for not exceeding 0 |
| Negative | **quantity: -1** | Reject value domain |
| Decimal | **quantity: 1.5** | Reject if only integers accepted |
| Exceeds limit | **quantity** above maximum | Reject for exceeding limit |

Selecting one representative per class usually reduces test case count. However, split classes if values yield different responses or side effects. For example, omitted field and **null** may be handled differently per the API contract.

### 8.2. Boundary Value Analysis

If valid quantity lies between 1 and 99, values to test include:

- 0: just below lower bound.
- 1: at lower bound.
- 2: just above lower bound.
- 98: just below upper bound.
- 99: at upper bound.
- 100: just above upper bound.

These cases verify boundary inclusivity and catch incorrect comparison operators. If quantity is also bounded by current stock, distinguish static field limits from dynamic stock-based limits.

### 8.3. Decision Tables for Multiple Conditions

Suppose order creation depends on authentication, product availability, and inventory. A decision table can help choose combinations:

| Rule | R1 | R2 | R3 | R4 |
|---|---:|---:|---:|---:|
| User authenticated | Yes | No | Yes | Yes |
| Product available | Yes | Yes | No | Yes |
| Sufficient stock | Yes | Yes | Yes | No |
| **Result** | Create order | Reject auth | Reject product | Reject stock |
| **Side effects** | Follow success flow | No business changes | No stock reserved | No partial reservation |

This table varies one failing condition per rule to clarify outcomes. If multiple simultaneous failures need testing, add combinations and specify error ordering or aggregation mechanisms. Decision tables also help ensure every branch has clear expected results.

### 8.4. State and Conflict Testing

For state-dependent conditions, create test cases for valid operations and rejected operations in each important state.

For example, when cancelling an order:

- Cancelling an order in **PENDING_PAYMENT**: may be accepted if policy allows.
- Cancelling an already **CANCELLED** order: returns result per defined idempotency or conflict rules.
- Cancelling a **CONFIRMED** order: handled per post-confirmation cancellation policy.
- Cancelling a non-existent order: returns not-found error or masked response per policy.
- Cancelling an order belonging to another account: rejects without disclosing unauthorized data.

Expected results must include post-operation state and whether resource release occurs exactly once.

## 9. Verifying Security and Recoverability of Error Responses

### 9.1. Do Not Expose Sensitive Information

Error responses should not contain:

- Passwords, tokens, secret keys, or session cookies.
- Stack traces and internal file paths.
- Database queries or connection information.
- Personal data of other users.
- Details enabling resource or account enumeration if policy requires masking.

Security test cases must inspect response bodies, headers, and user-accessible logs. Internal diagnostic information should be protected by appropriate access controls.

### 9.2. Create No Side Effects on Rejection

For every rejection condition, identify prohibited actions. For instance, an unauthorized request to cancel an order must not change state, issue refunds, or send cancellation notices. Verify both stored data and emitted events.

### 9.3. Retries Must Be Safe

Some errors are recoverable by retrying; others require fixing data or changing state first. Distinguish:

- **Should not retry immediately:** syntax errors, type errors, lacking permissions, or unchanged business rule violations.
- **Retryable after remediation:** expired token after re-login, version conflict after fetching fresh data.
- **Retryable per policy:** service temporarily unavailable, rate limit after cooldown window expires.
- **Retries requiring idempotency:** transaction creation requests that may have succeeded despite lost responses.

If a client retries an order creation request after a timeout, the system must adhere to the idempotency contract to prevent duplicate orders or duplicate stock reservations. Expected results should check both retry response and actual side-effect count.

## 10. Tracing Errors from Requirements to Test Results

Each error case should link to requirement sources, test conditions, test cases, and evidence. Example:

| Traceability Level | Example |
|---|---|
| Requirement | BR-ORD-04: quantity of each line must be a positive integer |
| Test condition | CON-ORD-04: reject non-positive integer quantities |
| Test case | TC-ERR-04: quantity 0; TC-ERR-05: negative quantity |
| Expected result | Code **INVALID_QUANTITY**, right field reference, no order or stock reserved |
| Execution | RUN-ORD-NEG-01: HTTP response, order lookup, reservation, and event log |
| Defect if any | BUG-ORD-12: right response yet still created reservation |

Bidirectional traceability helps answer:

- Which requirements lack test cases for error conditions?
- Which test cases verify a rule that changed?
- Which condition does a defect violate, and does it affect other branches?
- After fixing a bug, which tests must rerun for verification and regression?

Do not link a defect solely to an error message. If the bug is that the system creates a reservation even though the request was rejected, the test case must link to atomicity and side-effect rules in addition to field validation rules.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Expected result says only "show error" | Unclear whether error code, field, or data behavior is right | Record concrete response, state, and side effects |
| Collapsing all errors into one generic code | Hard for clients to handle and tests to distinguish causes | Define stable error codes by category or rule |
| Confusing input errors with system failures | Users told to fix valid data when the system is down | Separate validation, business, authorization, conflict, and dependency errors |
| Checking only HTTP response | Misses improperly created records, reservations, or events | Verify both data and side effects |
| Failing to test null, empty, and missing fields separately | Misses differences in deserialization and data normalization | Create separate test classes per contract |
| Failing to specify error ordering | Unstable tests when requests have multiple errors | Specify fail-fast, aggregation, or priority order |
| Exposing internal details in messages | Creates security risks | Separate client messages from internal logs |
| Retrying without checking idempotency | Can create duplicate transactions or side effects | Verify same key, same payload, and post-retry results |
| Failing to verify partial failure handling | Data may remain in an inconsistent intermediate state | Check rollback, compensation, and completion deadlines |

## 12. Checklist for Defining Expected Results in Error Cases

**Condition Classification**
- Are the data or state conditions triggering the error precisely identified?
- Are syntax, type, domain, business rule, authorization, and dependency failures distinguished?
- Have missing fields, **null**, empty strings, and default values been considered?
- Are cross-field relationships and state conditions checked?

**Response**
- Do status code and error code match the contract?
- Does the message indicate the problem and appropriate remediation?
- Do error details reference the right field or object?
- Are fail-fast or error aggregation rules defined?
- Does the response avoid disclosing sensitive data and internal details?

**State and Side Effects**
- Is the post-rejection object state right?
- Were any unintended records, reservations, transactions, or events created?
- Are required audit logs or metrics still recorded?
- If processing fails mid-way, do rollback or compensation complete properly?

**Retry and Traceability**
- Should the caller fix data, refresh state, or wait before retrying?
- Are retries safe and idempotent where needed?
- Do expected results have observable assertions?
- Is the test case linked to requirements, test conditions, and execution evidence?

## 13. Conclusion

Defining expected results for invalid inputs and error conditions requires explicitly describing rejection reasons, contract responses, post-processing state, and permitted or prohibited side effects. Testers must distinguish data errors from business violations, state conflicts, access errors, and operational failures. When multiple errors appear in one request, fail-fast or error aggregation rules must be specified so outcomes remain verifiable.

When expected results are written concretely, test cases can verify direct responses as well as data integrity, state, security, and retryability. Linking these outcomes with requirements and execution evidence helps teams uncover meaningful defects and accurately assess how the system handles abnormal situations.
