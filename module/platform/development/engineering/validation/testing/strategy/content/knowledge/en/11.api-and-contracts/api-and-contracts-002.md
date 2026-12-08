# Scoping API Schema, Semantic, and Error Validation

Within the `VALIDATION_TESTING_STRATEGY` module, API testing must verify the contract that a service provides to its consumers. An API contract does not merely specify endpoint names or JSON structure. It also includes data types, required fields, data meaning, business conditions, access permissions, response statuses, and how the system behaves when errors occur.

When determining validation scope, distinguish three primary layers:

- **Schema:** the shape and structural constraints of requests, responses, headers, and data objects.
- **Semantics:** the meaning and processing rules of data, states, actions, and business outcomes.
- **API errors:** how the API responds when inputs, permissions, system state, or dependencies fail to meet conditions.

The three layers are related yet provide different forms of evidence. A response can be valid against a JSON Schema and still contain the wrong total amount. A request can be structurally valid yet violate business authorization. An API can handle the happy path properly yet return inconsistent errors or leave side effects behind on timeout.

This lesson guides how to scope schema, semantic, and error checks based on contracts, changes, and risks. The goal is to build a traceable test catalog that goes deep enough at critical points and aligns with the API's role in the system.

## 1. Understanding the API Contract Before Scoping

### 1.1. What Does an API Contract Include?

An API contract describes how consumers interact with a provider and what both sides can expect. Depending on protocol and API style, a contract may include:

- Endpoint paths, methods, and versions.
- Query parameters, path parameters, headers, and request body.
- Request and response schemas.
- Status codes, headers, and response structures.
- Authentication, authorization, and usage limit rules.
- Business meaning of data fields and operations.
- Idempotency rules, processing order, and asynchronous states.
- Error representation, retry conditions, and recoverability.
- Compatibility constraints and version change policies.

Contracts may be described using OpenAPI, AsyncAPI, JSON Schema, protocol documentation, request/response examples, or agreements between teams. Documentation is only one piece of evidence; it must be cross-checked against implementation behavior and consumer expectations.

### 1.2. The Three Validation Layers

| Layer | Core Question | Examples of Defects Found |
|---|---|---|
| Schema | Does the data match the declared shape and structural constraints? | Missing required field, wrong type, invalid enum |
| Semantics | Do the data and behavior match business meaning? | Wrong total amount, invalid state transition, out-of-scope access |
| API Errors | When conditions are not met, does the API respond and preserve state properly? | Wrong error code, leaked stack trace, partial data created after failure |

A single test case can cover multiple layers. For example, sending a request with valid data types but a negative quantity can test the schema if the schema defines a minimum, while also testing semantics if business rules forbid negative quantities. When documenting scope, state the primary objective clearly to avoid misunderstandings about coverage.

### 1.3. Distinguishing API Testing from UI Testing

API testing focuses on the contract and behavior of endpoints or messages. It can run directly over HTTP, RPC, a message broker, or protocol-appropriate tooling. UI testing verifies how users interact with the product.

An API may adhere to its contract while the UI sends incorrect data. Conversely, the UI may display the right message while the API persists inaccurate data. Therefore, testing must be coordinated across layers:

- Schema and contract tests to verify communication shape.
- Component and integration tests to verify logic and service interactions.
- Semantic API tests to verify business rules.
- E2E tests to verify user journeys when outcomes depend on multiple components.

There is no need to push every case up to E2E if the API can be tested directly with reliable data and evidence.

## 2. Scoping Schema Validation

Schemas define the data structures that an API accepts or returns. Schema checks help detect discrepancies among documentation, consumers, and providers before they cause failures at higher layers.

### 2.1. Schema Elements to Consider

For requests and responses, check the relevant properties:

| Element | Validation Question | Example |
|---|---|---|
| Data type | Does the value match the published type? | `amount` is a number, `createdAt` is a date-time string |
| Required fields | Which fields must be present? | Order creation request requires `customerId` and `items` |
| Nullable | Is the field allowed to accept null? | `middleName` may be null per the contract |
| Format | Does the value match the specified format? | UUID, email, date-time |
| Numeric/length bounds | Are minimum, maximum, and length constraints respected? | `quantity` is greater than 0 |
| Enum | Does the value belong to the allowed set? | `status` is one of the published statuses |
| Arrays | Are element types, counts, and uniqueness valid? | `items` is an array of items with at least one element |
| Nested objects | Is the nested structure valid? | Each item has `productId` and `quantity` |
| Additional properties | Are properties outside the schema allowed? | Contract specifies whether unknown fields are rejected or ignored |
| Headers | Are Content-Type, Accept, Authorization, and custom headers valid? | JSON response has an appropriate Content-Type |

Not all schemas represent null, formats, or additional properties the same way. Read the exact specification version and check whether the test tool interprets keywords the same way as the provider.

### 2.2. Validating Request Schemas

Request schemas should be tested with:

- Minimal valid request per the contract.
- Valid request including optional fields.
- Omitting each key required field.
- Wrong data types.
- Null values on non-nullable fields.
- Out-of-range or malformed values.
- Unsupported enum values.
- Empty arrays, wrong element types, or exceeding array bounds.
- Missing or invalid fields in nested objects.
- Undeclared or extension fields according to policy.
- Inappropriate headers or content types.

You do not need to combine every invalid field into a single request. Choose isolated cases to clearly identify the violated rule, and supplement with a few meaningful combinations to test validation ordering or multi-error handling.

### 2.3. Validating Response Schemas

Response schemas are often overlooked when teams focus only on requests. However, the response is the contract consumers rely on to process data.

Check:

- Successful responses contain all committed fields.
- Types, formats, and nullability remain stable.
- Enum values belong to the published set.
- Optional fields appear under the right conditions.
- Arrays and nested objects have valid structure.
- Sensitive or internal fields are not leaked externally.
- Error responses conform to the agreed error schema.
- Different status codes return appropriate structures.
- Headers, pagination, and metadata are formatted correctly.

If a new response field is added, evaluate whether existing consumers accept additional fields. If an old field is removed, changes type, or changes meaning, the risk of breaking compatibility is much higher.

### 2.4. Request and Response Schema Example

Suppose an order creation API accepts a list of products and returns an order ID and status:

```yaml
CreateOrderRequest:
  type: object
  required:
    - customerId
    - items
  properties:
    customerId:
      type: string
      format: uuid
    items:
      type: array
      minItems: 1
      items:
        type: object
        required:
          - productId
          - quantity
        properties:
          productId:
            type: string
          quantity:
            type: integer
            minimum: 1
    note:
      type: string
      maxLength: 500

CreateOrderResponse:
  type: object
  required:
    - orderId
    - status
    - totalAmount
  properties:
    orderId:
      type: string
    status:
      type: string
      enum: [PENDING_PAYMENT, CONFIRMED]
    totalAmount:
      type: number
      minimum: 0
```

From this schema, checks can be derived for required fields, UUID format, the items array, quantity, and response fields. However, the schema does not fully express rules such as whether the customer is permitted to buy that product, where the price comes from, whether inventory is sufficient, or which taxes and fees are included in the total amount. Those belong to semantic and business validation.

### 2.5. Checking Schema Compatibility

When a contract changes, evaluate the impact on existing consumers.

| Schema Change | Common Risk | Question to Verify |
|---|---|---|
| Add optional response field | Strict consumers may reject unknown fields | Do consumers ignore unknown fields? |
| Add required request field | Old consumers may not send the new field | Is there a default, a new version, or a transition period? |
| Remove response field | Consumers reading that field may fail | Are any consumers still dependent on it? |
| Change field type | Consumers cannot parse it | Can a new field be added while keeping the old field temporarily? |
| Narrow an enum | Old values may no longer be accepted | Are consumers or data still using the removed values? |
| Change nullability | Consumers may mishandle null or missing fields | Are old and new behaviors compatible? |
| Change field meaning while keeping type | Schema checkers may miss it | Is a new field or new contract version needed? |

Some seemingly additive changes still break consumers. For example, adding a required field to a request can invalidate requests from all legacy clients. Compatibility must be checked in both request and response directions, reflecting how providers and consumers actually use the contract.

## 3. Scoping API Semantic Validation

Schemas verify structure; semantics verify whether values and behavior make business sense. This layer requires domain knowledge and an understanding of the data lifecycle.

### 3.1. Checking Business Rules

For each endpoint, identify:

- Preconditions for the operation to be permitted.
- Data calculation or transformation rules.
- Cross-field relationships.
- State transition conditions.
- Effects on related data and entities.
- Actor permissions.
- Behavior when the same operation is sent repeatedly or concurrently.

For example, `quantity` being a positive integer under the schema is not enough. The API must confirm that the quantity does not exceed available inventory, the product is still for sale, and the customer is allowed to purchase within policy limits.

### 3.2. Checking Cross-Field Relationships

Many rules cannot be expressed solely by individual field types:

- `startDate` must precede `endDate`.
- `currency` must match the currency unit in `amount`.
- `discountAmount` must not exceed the eligible discount value.
- If `paymentMethod` is bank transfer, certain bank details may be required.
- If `status` is CONFIRMED, corresponding confirmation conditions must be met.
- The sum of line items must match the order total under rounding rules.

These cases must be tested in the API's business or validation logic layer. Schemas can express some simple relationships, but do not assume a schema checker verifies every invariant.

### 3.3. Checking State and State Transitions

For APIs that mutate state, identify:

- Valid initial states.
- Actions allowed in each state.
- Next states.
- Forbidden transitions.
- Behavior on repeated requests.
- Effects on related data or services.

Example with an order:

| Current State | Action | Expected Result |
|---|---|---|
| PENDING_PAYMENT | Payment succeeds | Transitions to confirmed state per workflow |
| PENDING_PAYMENT | Cancel order | Cancels if policy allows and releases reservation |
| CONFIRMED | Cancel order | Handled according to post-confirmation cancellation policy |
| SHIPPED | Cancel order | Rejected or routed to appropriate return workflow |
| CANCELLED | New payment confirmation | Does not automatically restore the order without a valid workflow |

The table is an illustrative example. Actual states and transitions must be confirmed against business rules. Tests should observe both the response and persisted state, because an API can return success while writing the wrong state transition.

### 3.4. Checking Caller Permissions and Context

A schema-valid request may still be unauthorized. Semantic scope must consider:

- Whether the caller is authenticated.
- Whether the role has permission to call the endpoint.
- Whether the caller has permission on the specific target resource.
- Whether there are tenant, organization, or data-owner restrictions.
- Whether permissions change based on resource state.
- Whether sensitive data is exposed in responses or errors.

Test valid access, missing permissions, out-of-scope permissions, and direct access using IDs of objects not owned by the caller. Do not rely solely on the UI hiding action buttons; the API must enforce authorization on the server side.

### 3.5. Checking Idempotency and Concurrency

For creation, payment, reservation, or state-update operations, resending requests can produce duplicate side effects. Clarify whether the API supports idempotency keys, what the key scope and retention period are, and how the same key with a different payload is handled.

Scenarios to consider:

- Sending the same request twice in succession.
- Resending after a client timeout when the server may have already processed the request.
- Two concurrent requests updating the same object.
- Two callers competing for the last unit of a resource.
- Same idempotency key with a different payload.
- Retrying after receiving a transient error.

Results must check record counts, transaction counts, final state, and the response of each call. A successful HTTP status code alone does not prove the operation executed only once.

### 3.6. Checking Time, Units, and Precision

Semantic bugs frequently appear when data involves time or units:

- Whether timestamps include a time zone.
- Whether dates and times are interpreted in UTC or a business time zone.
- Whether time ranges are inclusive or exclusive of start or end points.
- Whether monetary amounts use the smallest currency unit or decimals.
- Where rounding and precision rules are applied.
- Whether measurement units are converted accurately.
- What default values mean when a field is omitted.

For example, `amount: 1000` could mean 1,000 dong, 1,000 currency units, or 10.00 in minor units depending on the contract. Without clear unit and currency definitions, the schema remains valid while the consumer miscalculates the value.

## 4. Scoping API Error Validation

Error validation confirms that the API responds properly when conditions are not met and leaves no erroneous side effects. Scope must cover client errors, authorization, business state, system limits, and dependencies.

### 4.1. Error Categories to Consider

| Category | Example | What to Verify |
|---|---|---|
| Invalid request | Missing field, wrong type, bad format | Status code, error structure, no data created |
| Authentication | Missing, expired, or invalid token | Access denied, no information leaked |
| Authorization | Insufficient role or ownership | Operation not executed, no out-of-scope data leaked |
| Not found | Non-existent ID or unavailable resource | Consistent response and no state mutation |
| State conflict | Update incompatible with current state | Conflict reported per contract and data kept consistent |
| Usage limits | Rate limit or quota exceeded | Limit response and retry information if provided |
| Dependency failure | Database, external service, or queue unavailable | Timeout, transient error, recovery, and final state |
| Internal error | Unexpected exception or processing failure | Safe response, traceable logs, no sensitive details leaked |
| Oversized payload | Exceeds size or element count limit | Controlled rejection without exhausting resources |
| Duplicate or concurrent | Resubmission or resource contention | No duplicate side effects and proper conflict handling |

Not every API needs all scenarios to the same degree. Select based on functionality, risk, contract, and potential consumer impact.

### 4.2. Checking Status Codes and Error Schemas

For each published error, verify:

- Appropriate HTTP status code or protocol-level error code.
- Content-Type and payload structure.
- Machine-readable error code that stays stable per the contract.
- Helpful message that avoids leaking sensitive information.
- Detail fields or per-field errors if required by the contract.
- Correlation ID or trace ID to support investigation if designed.
- Retry headers or retry timing if applicable.
- No stack traces, query strings, secrets, or internal data returned to consumers.

Do not assume all errors share a single generic code. For example, a structurally malformed request is typically handled differently from a structurally valid request that conflicts with current state. Specific codes and structures must follow the agreed contract.

### 4.3. Distinguishing Client Errors from Server Errors

Broadly speaking, teams can consider:

- **Client-side errors:** invalid request, missing authentication, insufficient permissions, non-existent resource, or state conflict.
- **Server-side or dependency errors:** internal error, dependent service unavailable, gateway timeout, or transient processing failure.

This classification guides retry and diagnosis, but decisions should not rely solely on status code ranges. The contract must clearly state which errors are retryable and which require modifying the request or user intervention.

### 4.4. Checking Side Effects When an API Fails

An API may return an error after already creating partial data. This is a critical issue for multi-step operations.

For example, an order creation API persists an order record, then calls the payment service and hits a timeout. Determine which intermediate states are permitted to exist, how reconciliation works, and how retries behave. Tests should verify:

- Were any records created or updated?
- Does the state accurately reflect the degree of completion?
- Are there duplicate transactions or events?
- Is there rollback, compensation, or reconciliation?
- Does retrying the request create additional side effects?
- Does the consumer receive enough information to know the outcome is indeterminate?

Never assume a timeout means the server did not process the request. The client can lose the response after the server has completed the operation. For operations with side effects, test status-query or idempotency mechanisms.

### 4.5. Checking Security and Data Errors

For authentication, authorization, and validation errors, confirm:

- Resources cannot be accessed by substituting IDs.
- Account or data existence is not revealed if policy requires concealment.
- Sensitive data is not echoed back in error responses.
- Secrets or tokens are not written to inappropriate logs.
- Protected properties cannot be overwritten via extra fields.
- Inputs are safely handled in queries, expressions, or commands.
- Error details do not create an enumeration oracle or expose internal architecture.

These checks require authorized data and test accounts in an appropriate environment. Security testing scope must comply with organizational procedures and access approvals.

## 5. Allocating Schema, Semantic, and Error Checks Across Layers

Not every check needs to run at the same layer. Choosing the right layer provides fast feedback, isolates root causes, and still preserves integration evidence.

### 5.1. Recommended Allocation Matrix

| Objective | Appropriate Layer | Rationale |
|---|---|---|
| Types, required fields, enums, and schema constraints | Unit / schema validation / contract | Fast execution and easy generation of many cases |
| Request and response compliance with OpenAPI or JSON Schema | Contract test | Detects contract drift between provider and consumer |
| Cross-field relationship rules | Unit / component / API test | Verifies business logic with controlled data |
| Role-based and object-level access control | API integration / security test | Confirms actual server-side enforcement |
| State transitions and side effects | Component / integration | Tests logic and interactions with storage or services |
| Timeouts, retries, idempotency | Integration / fault injection | Tests behavior at dependency boundaries |
| Cross-service business journeys | E2E | Verifies final outcome for consumers or users |
| API performance and load limits | Performance test | Measures under defined load, data, and environment conditions |

### 5.2. Using Contract Tests for Their Intended Purpose

Contract tests verify that provider and consumer share the same understanding of a contract. They are especially valuable when teams develop independently or deploy on separate schedules.

They can verify:

- Consumers only require fields that the provider commits to supporting.
- The provider returns matching schemas and status codes.
- Enum values, nullability, and optional fields do not break consumers.
- Headers, versions, and error responses stay consistent.
- Contract changes do not break registered consumers.

Contract tests do not replace full business validation. A provider can return schema-valid JSON while total amounts or statuses remain wrong. Therefore, add semantic checks at the appropriate layer.

### 5.3. Avoiding Duplicate Checks That Add No New Evidence

If a schema rule is already verified by a validator in CI, there is no need to repeat every permutation in E2E. E2E should focus on a few representative journeys and verify critical integration points.

However, checks against the real provider remain necessary to ensure configuration and serialization do not cause responses to differ from the validated schema. Contract tests and deployment-level tests complement each other.

## 6. Scoping by Change and Risk

API validation scope must be updated whenever schemas, logic, permissions, configuration, or dependencies change.

### 6.1. When Schemas Change

Expand checks when:

- Fields are added, removed, or renamed.
- Types, formats, enums, or nullability change.
- Required fields or constraints change.
- Nested object structures change.
- Response or error schemas change.
- Versions or content negotiation change.
- New consumers appear or legacy consumers have not yet updated.

Identify actual consumers and determine how they use fields. Compatibility cannot be concluded solely because the provider's schema validator passes.

### 6.2. When Semantics Change

Expand checks when:

- Formulas or business rules change.
- States and state transitions change.
- Data sources or derived data calculations change.
- Permissions or resource scopes change.
- Idempotency, retries, or concurrency handling changes.
- Time handling, units, rounding, or default rules change.
- Processing order or asynchronous behavior changes.

Beyond new cases, re-test consumers and business flows that depended on the old semantics.

### 6.3. When Error Handling Changes

Expand checks when:

- Status codes or error codes change.
- Error payloads or messages change.
- Retry or timeout conditions change.
- Rollback, compensation, or reconciliation changes.
- Logging and correlation IDs change.
- Authentication, authorization, or usage limit mechanisms change.

An error response change can break clients even when the happy path is untouched. Consumers may rely on status codes, error codes, or detail fields to display messages and decide on retries.

### 6.4. Prioritizing by Risk

Evaluate these factors:

1. Severity of consequences if the API behaves incorrectly.
2. Number of consumers and scope of affected users.
3. Likelihood of defects and complexity of the processing path.
4. Detectability or reconcilability.
5. Recoverability and reversibility of side effects.
6. Defect history of the endpoint or service.
7. Rate of change in the contract and dependencies.

| Priority | Indicators | Suggested Scope |
|---|---|---|
| Very High | API handles money, sensitive access, critical data, or core flows | Request/response schema, semantics, errors, security, retries, and side effects |
| High | Many consumers or cross-service dependencies | Contract, schema, main flows, common errors, and compatibility |
| Medium | Limited usage scope, recoverable impact | Schema, key rules, and representative errors |
| Low | Low-usage internal API, low risk, easy to detect | Contract checks and basic rules; expand when changes occur |

This is an allocation guide, not a substitute for business judgment. A rarely called endpoint that grants access to sensitive data can still carry very high priority.

## 7. End-to-End Example: Order Creation API

Suppose `POST /orders` accepts a customer and a list of products, then creates an order and initiates payment.

### 7.1. Schema Scope

| Case | Check Type | Expected Result |
|---|---|---|
| Missing `customerId` | Required | Rejected per contract |
| Malformed `customerId` | Format | Request rejected |
| Empty `items` array | Constraint | Request rejected |
| `quantity` is a string | Type | Request rejected |
| `quantity` is 0 or negative | Schema/business constraint | Rejected per rule |
| `note` exceeds limit | Length | Rejected or handled per contract |
| Response missing `orderId` | Response schema | Provider contract non-compliance detected |

### 7.2. Semantic Scope

| Case | Verification Objective | Evidence |
|---|---|---|
| Customer exists and is permitted to order | Permissions and business preconditions | API response and order record |
| Product is in stock | Inventory rule | Reserved or deducted quantity |
| Product is out of stock | Reject properly and do not create a confirmed order | Response, order status, and inventory |
| Price changes before confirmation | Use authoritative pricing source | Price breakdown and order total |
| Two concurrent requests buy the last unit | Do not oversell inventory | Confirmed order count and remaining stock |
| Same idempotency key resent | No duplicate side effects | Order ID, transaction ID, and response |
| Customer does not own the resource | No unauthorized access | Status, error code, and no data leaked |

### 7.3. Error Scope

| Scenario | What to Verify |
|---|---|
| Missing or invalid token | Authentication rejected, no order created |
| Valid token lacking permission | Authorization rejected, no data leaked |
| Inventory service timeout | Order status is not erroneously confirmed |
| Payment gateway declines | Order and payment accurately reflect outcome |
| Server timeout after creating order | Client can safely query or retry |
| Rate limit exceeded | Response and retry info per contract |
| Internal error | Safe error response with appropriate trace ID |
| Oversized payload | Controlled rejection without exhausting resources |

### 7.4. Scope Conclusion

For the order creation API, schemas must be validated for both requests and responses; semantics must cover permissions, inventory, pricing, state, and idempotency; errors must cover authentication, conflicts, dependencies, and timeouts. Detailed combinations can be verified at unit or component level, while integration and E2E confirm real coordination among the order, inventory, and payment services.

## 8. Documenting Scope and Evidence

### 8.1. API Validation Matrix Template

| Field | Content |
|---|---|
| API ID | Endpoint or operation identifier |
| Consumer / Provider | Consuming side and providing side |
| Version | Contract version |
| Schema scope | Request, response, headers, error schema |
| Semantic scope | Rules, invariants, permissions, states, and side effects |
| Error scope | Error codes, error payloads, retries, and recovery |
| Risk | Consequences if contract or behavior is wrong |
| Test ID | Related test cases |
| Test layer | Schema, contract, component, integration, E2E |
| Evidence | Responses, logs, data, traces, or reports |
| Status | Not designed, ready, passed, failed, blocked |
| Limitations | Untested conditions or simulated dependencies |

### 8.2. Contract Traceability Template

A traceability flow can be structured as follows:

```
API requirement
    -> API operation / contract version
        -> Schema rule
        -> Semantic rule
        -> Error behavior
            -> Test case
                -> Execution evidence
                    -> Decision
```

Example:

| Requirement | Contract Rule | Test Case | Evidence |
|---|---|---|---|
| Create valid order | Request requires customerId and items | API-001 | Request/response and order record |
| Prevent overselling | quantity checked against available inventory | API-002 | Reserved quantity and order status |
| Prevent duplicate charges | Idempotency key unique within defined scope | API-003 | Transaction ID and charge count |
| Prevent accessing others' orders | Permissions checked by owner | API-004 | Error response and no leaked data |
| Handle timeouts safely | State reconcilable after timeout | API-005 | Trace, order status, and transaction |

### 8.3. Documenting Limitations and Untested Conditions

If a dependency lacks a test environment or a failure cannot be simulated, state clearly:

- Which components were replaced by mocks or stubs.
- Which scenarios could not be reproduced.
- What substitute evidence was used.
- Remaining risks.
- Who is responsible for accepting or monitoring them.
- Conditions for re-testing once the environment is ready.

Do not report "API fully tested" if only schemas were verified without checking critical semantics or errors.

## 9. Common Pitfalls

1. **Checking only schemas:** requests and responses have valid types, yet data or business rules are wrong.
2. **Ignoring response schemas:** consumers break because the provider changed a type or omitted a field.
3. **Treating the schema as the entire contract:** ignoring permissions, state, idempotency, and data meaning.
4. **Checking only HTTP status codes:** failing to check error payloads, side effects, and final state.
5. **Retrying every error:** creating duplicate side effects or increasing load when errors cannot recover via retry.
6. **Failing to test post-processing timeouts:** assuming a client timeout means the server never executed the operation.
7. **Skipping API-level authorization checks:** testing only the UI and overlooking direct API access.
8. **Ignoring consumer compatibility:** changing schemas without finding active consumers.
9. **Testing endpoints in isolation only:** failing to test interactions with related services and data.
10. **Using mocks yet claiming real integration is verified:** failing to disclose evidence limitations.
11. **Not tracing contract versions:** test results lack clarity on which version they apply to.
12. **Underestimating semantic bugs:** a structurally valid response can still cause financial or access-control consequences.

## 10. API Validation Scoping Checklist

- [ ] Identified the API, consumers, provider, and contract version.
- [ ] Identified relevant request, response, header, and error schemas.
- [ ] Checked types, required fields, nullability, formats, enums, and constraints.
- [ ] Assessed compatibility when adding, removing, or changing fields.
- [ ] Identified business rules and cross-field relationships.
- [ ] Checked permissions, state, idempotency, and concurrency where applicable.
- [ ] Identified input, authentication, authorization, conflict, and dependency errors.
- [ ] Checked status codes, error schemas, retry information, and data protection.
- [ ] Verified side effects on errors, timeouts, or retries.
- [ ] Allocated checks appropriately across schema, contract, unit, component, integration, or E2E.
- [ ] Linked requirements, contract rules, test cases, and evidence.
- [ ] Documented simulated dependencies, limitations, and remaining risks.
- [ ] Identified the person responsible for confirming results and accepting risk.

Choosing the right validation scope for schemas, semantics, and errors enables teams to verify APIs across structure, meaning, and behavior under adverse conditions. When validation layers are allocated by contract and risk, consumers gain more reliable evidence to integrate, and providers can evolve APIs with clear control.
