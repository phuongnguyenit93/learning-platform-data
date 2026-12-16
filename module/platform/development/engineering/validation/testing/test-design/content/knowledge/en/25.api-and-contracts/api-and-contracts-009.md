# Distinguishing Schema Validation from Semantic Contract Validation

## Learning Objectives

After this lesson, you will be able to distinguish data structure validation (schema validation) from API semantic contract validation; identify which rule types belong to each layer; design tests for requests, responses, error codes, and state impacts; recognize limitations of JSON Schema or OpenAPI; and build test cases with clear data, expected results, rule sources, and traceability.

## 1. Schema and Contract Semantics Answer Two Different Questions

An API can receive well-structured JSON and still violate business rules. Conversely, a request with valid business intent can still be rejected because its payload has the wrong data type or omits a required field.

Two verification layers are commonly used to catch these two groups of issues:

- **Schema validation:** verifies whether data conforms to the published shape and structural constraints. Examples: an object has required fields, data types match, strings match patterns, numbers stay within static bounds, and no unknown properties appear if prohibited by schema.
- **Semantic contract validation:** verifies whether requests and responses carry valid meaning per the API contract, business rules, cross-field relationships, access permissions, and system state.

For instance, a money transfer request may contain two account IDs formatted as valid UUIDs, an amount formatted as a valid decimal string, and a currency on the supported list. A schema may accept that payload. Yet if source and destination accounts are identical, the source account is locked, or balance is insufficient, the request must still be rejected by business rules.

Schema asks: **Does the data match the declared structure and constraints?**

Semantic checking asks: **Are the data and action valid according to the API's meaning in the current context?**

Both layers are essential. Checking schema alone lets nonsensical or rule-breaking requests through. Checking business logic alone risks processing malformed, mistyped, or missing fields unsafely.

## 2. What Does an API Contract Contain?

An API contract describes how clients and providers communicate. Depending on the API, a contract may cover:

- Paths, HTTP methods, and versions.
- Required or optional headers.
- Structure of request path, query, headers, and body.
- Data types, required fields, limits, and enums.
- Rules combining multiple fields.
- Business conditions and permitted states.
- Response structure and meaning of each field.
- HTTP status codes and error codes.
- Authentication, authorization, and resource ownership.
- Consistency, idempotency, retries, and operation ordering.
- Observable impacts such as creating records, reserving stock, or emitting events.
- Compatibility and versioning rules.

Schemas generally describe the structural portion of requests and responses. Contract semantics encompass the conditions making data and behavior meaningful within the business domain.

A good API contract must be clear enough for clients to know what to send, what results to expect, and how to handle every case. Providers need tests proving implementations comply with those rules.

## 3. What Does Schema Validation Check?

A schema describes structure and constraints expressible over data. For JSON, common properties include:

- Data types: `object`, `array`, `string`, `number`, `integer`, `boolean`, or `null`.
- Required fields: `required`.
- Permitted fields: `properties`.
- Disallowed extra fields: `additionalProperties`.
- Length limits: `minLength`, `maxLength`.
- Numeric bounds: `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`.
- Item counts: `minItems`, `maxItems`.
- Set membership: `enum` or `const`.
- String patterns: `pattern`.
- Nested structures: `items`, `properties`, and referenced schemas.
- Declarative conditionals: `allOf`, `anyOf`, `oneOf`, `not`, `if`/`then`/`else`, and `dependentRequired`.

For example, a transfer creation request can be described with JSON Schema:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "fromAccountId",
    "toAccountId",
    "amount",
    "currency"
  ],
  "properties": {
    "fromAccountId": {
      "type": "string",
      "format": "uuid"
    },
    "toAccountId": {
      "type": "string",
      "format": "uuid"
    },
    "amount": {
      "type": "string",
      "pattern": "^(0|[1-9][0-9]*)(\\.[0-9]{1,2})?$"
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    },
    "reference": {
      "type": "string",
      "maxLength": 120
    }
  }
}
~~~

This schema can catch:
- Body is not an object.
- Missing `fromAccountId`, `toAccountId`, `amount`, or `currency`.
- ID is not a string.
- `amount` does not match the declared decimal pattern.
- `currency` is outside `VND` and `USD`.
- `reference` exceeds length limit.
- Presence of unpublished fields.

This `amount` pattern illustrates a string format with up to two decimal places. Real contracts must also define negative signs, separators, currency-specific scale, and normalization rules.

### 3.1. Format Validation Requires Proper Configuration

Some schema validators treat `format` keywords such as `uuid`, `date-time`, or `email` as annotations unless format assertion mode is enabled or corresponding format checkers are installed. Consequently, declaring `format` in a schema does not automatically guarantee every tool rejects invalid formats.

When testing:
- Identify the JSON Schema draft or OpenAPI version in use.
- Verify whether the validator enforces format assertions.
- Use valid and invalid test inputs for every critical format.
- Document validator configuration in tests.
- Never treat format validity as proof of authentication or permission checks.

For instance, a validly formatted UUID string does not prove the account exists or that the caller has permission to use it.

### 3.2. Schemas Can Express Certain Cross-Field Conditions

Do not assume schemas check only isolated fields. JSON Schema can express certain structural or dependent conditions:
- If `deliveryMode` is `SHIP`, `shippingAddress` is required.
- If payment type is `CARD`, `cardToken` is required.
- An object must match one of the defined variants.
- A field appears only when another field holds a specific value.

Example using `if`/`then`:

~~~json
{
  "type": "object",
  "properties": {
    "deliveryMode": {
      "type": "string",
      "enum": ["SHIP", "PICKUP"]
    },
    "shippingAddress": {
      "type": "object"
    },
    "pickupLocationId": {
      "type": "string"
    }
  },
  "required": ["deliveryMode"],
  "allOf": [
    {
      "if": {
        "properties": {
          "deliveryMode": { "const": "SHIP" }
        },
        "required": ["deliveryMode"]
      },
      "then": {
        "required": ["shippingAddress"]
      }
    },
    {
      "if": {
        "properties": {
          "deliveryMode": { "const": "PICKUP" }
        },
        "required": ["deliveryMode"]
      },
      "then": {
        "required": ["pickupLocationId"]
      }
    }
  ]
}
~~~

Static conditions can be expressed in schemas when clear, stable, and supported by validators. However, standard schemas cannot verify current account state in the database, available balance, resource ownership, active quota usage, or whether a transaction was already recorded. Those rules require the semantic validation layer and corresponding dependencies.

## 4. What Does Semantic Contract Validation Check?

Semantic validation verifies data carries valid meaning per the contract and execution context. It can be grouped into several categories.

### 4.1. Cross-Field Relationships

Examples:
- `fromAccountId` must differ from `toAccountId`.
- `endDate` must follow `startDate`.
- Sum of line items must match order total.
- Component currencies must be compatible.
- If home delivery is requested, a delivery address must be provided.
- Quantities and unit prices must yield a valid total per rules.

Some simple relationships can be expressed as schema conditions, yet semantic tests still must verify the implementation enforces those rules properly.

### 4.2. Business Domain Rules

Examples:
- Transfer amount must exceed 0.
- Order quantity must not exceed limits.
- Expired promo codes cannot be applied.
- Canceled orders cannot transition to delivered.
- Users cannot pay for orders owned by another account without proper permissions.

These rules stem from business requirements and policies.

### 4.3. Current State

A request can have valid structure and valid cross-field relationships yet still be invalid in the current system state.

Examples:
- Source account is locked.
- Order is already paid.
- Product is out of stock.
- Login session expired.
- Transaction is already in progress.
- Daily quota is exhausted.

These checks require data or services reflecting current state. Tests must establish initial state and verify post-request expected results.

### 4.4. Authentication and Authorization

A schema can verify a token is a string or that a header is present. It cannot prove:
- The token is still valid.
- The token signature is authentic.
- The caller has the required scope.
- The caller owns the resource.
- The caller is permitted to act within the current tenant.

That belongs to the authentication and authorization layer. Tests must verify both rejection outcomes and absence of data leakage or side effects.

### 4.5. Idempotency and Multi-Request Interactions

A request may be valid on first run yet resending with the same idempotency key must not duplicate effects. Schemas cannot verify this rule on their own.

Verify:
- Resending same key with same payload.
- Resending same key with different payload.
- Retrying after timeout.
- Two concurrent requests sharing the same key.
- Final state and side-effect counts.

### 4.6. Response Semantics

A response can match the schema yet still be wrong business-wise. Examples:
- Status is SUCCESS while transaction state remains PENDING.
- `totalAmount` is a valid `number` yet holds the wrong value.
- `transactionId` is present yet points to a different transaction than the one created.
- Error response matches schema yet error code misfits the cause.
- API returns a list with all fields yet in the wrong order when the contract requires sorting.

Semantic checks must verify responses accurately represent the action's outcome and stay consistent with persisted state.

## 5. End-to-End Example: Money Transfer API

Suppose an illustrative API:

~~~text
POST /v1/transfers
~~~

Request includes:
- `fromAccountId`: source account.
- `toAccountId`: destination account.
- `amount`: monetary amount as a decimal string.
- `currency`: currency code.
- `reference`: optional reference memo.
- `Idempotency-Key`: header identifying the logical submission.

Confirmed business rules in this example:
1. Both accounts must be distinct.
2. Amount must be greater than 0.
3. Currency must be supported and compatible with both accounts.
4. Source and destination accounts must exist and be active.
5. Caller must be authorized to transfer from the source account.
6. Available balance must be sufficient.
7. Transaction limits must not be exceeded.
8. One idempotency key represents one logical payload.
9. Resending same key and same payload creates no second transaction.
10. Rejected transfers do not alter balances.

This is an illustrative contract. Real APIs must confirm exact error codes, available-balance computation, limits, ownership, and transaction states.

### 5.1. A Schema-Valid Yet Semantically Invalid Request

~~~json
{
  "fromAccountId": "4b1c7b12-0e20-4d54-8c2d-9f23f2b5a100",
  "toAccountId": "4b1c7b12-0e20-4d54-8c2d-9f23f2b5a100",
  "amount": "0.00",
  "currency": "VND",
  "reference": "Chuyen tien"
}
~~~

This payload satisfies the schema:
- All required fields are present.
- IDs are UUID strings.
- `amount` matches the decimal pattern.
- `currency` belongs to the enum.
- `reference` is a string within limits.

Yet the request violates at least two rules:
- Source and destination accounts are identical.
- Amount equals 0, whereas the rule requires greater than 0.

If testing only schema, tests might conclude the payload is valid even though the API must reject it by business rules.

### 5.2. Separating Verification Layers

| Layer | Verification example | Rule source |
|---|---|---|
| Parsing | Body is valid JSON | HTTP protocol and parser |
| Schema | Required fields, types, patterns, enums | OpenAPI/JSON Schema |
| Static semantic | Source account differs from destination account | Transfer rules |
| Domain/state | Active accounts, sufficient balance, within quota | State and business policies |
| Authorization | Caller permitted to use source account | Access control policy |
| Idempotency | Retries with same key create no duplicate transaction | API contract |
| Response contract | Status, body, and transaction state accurate | Response contract |
| Side effects | Balances update exactly once | Business rules and invariants |

Layers may be implemented across different components. What matters is that tests identify which layer owns each check and verify outcomes through observable interfaces.

## 6. Designing Dedicated Schema Test Cases

Schema tests focus on structure and declared constraints. Each test should vary one primary factor to pinpoint what the schema catches.

### 6.1. Common Test Groups

| Group | Sample input | Expected |
|---|---|---|
| Wrong body type | Send array instead of object | Reject schema |
| Missing field | Omit `amount` | Reject schema |
| Wrong type | `amount` is an object | Reject schema |
| Pattern mismatch | `amount` is `"1,2,3"` | Reject schema |
| Enum mismatch | `currency` is `"ABC"` | Reject schema |
| Too long | `reference` exceeds 120 chars | Reject schema |
| Unknown field | Add `debug` field when `additionalProperties=false` | Reject schema |
| Valid boundary | `reference` has exactly 120 chars | Accept schema |
| Invalid boundary | `reference` has 121 chars | Reject schema |
| Valid format | Well-formed UUID | Accept schema when format assertion is enabled |

### 6.2. Testing Required Fields

Tests must distinguish:
- Field absent.
- Field present as `null`.
- Field present as empty string.
- Field present with default value.

For instance, `required` typically mandates the field's presence, yet does not automatically forbid `null` or empty strings. If the contract disallows `null`, the schema must declare the right type. If it disallows empty strings, add `minLength` or an appropriate `pattern`.

Do not assume `required` implies non-null or non-empty.

### 6.3. Testing Types and Boundaries

For `amount`:
- Valid formatted string.
- JSON number if the contract requires a string.
- Empty string.
- String with negative sign.
- Too many decimal places.
- Leading/trailing whitespace.
- Scientific notation if unsupported.

For `reference`:
- Length 0 if permitted.
- Maximum length.
- One character over limit.
- Unicode.
- Control characters if forbidden.

### 6.4. Testing Nested Structures and Arrays

If a request contains a list of transfers or line items:
- Element type.
- Required fields inside each element.
- Minimum/maximum element counts.
- Duplicate elements if schema can express uniqueness.
- Deep nesting.
- Disallowed properties inside elements.

Schema tests should verify both requests and responses. Response schemas ensure the API never drops required fields, returns wrong types, or leaks off-contract properties when prohibited.

## 7. Designing Semantic Contract Test Cases

Semantic tests start from a structurally valid payload. They then vary relationships, states, or permissions to test business rules.

### 7.1. Cross-Field Rules

Examples:
- `fromAccountId == toAccountId`.
- `amount == "0.00"`.
- `currency` mismatches the account's currency.
- Two date fields in invalid chronological order.
- Delivery mode `SHIP` missing an address if checked at the domain layer.

These tests distinguish schema pass from semantic failure.

### 7.2. State Rules

Establish controlled initial states:
- ACTIVE account.
- LOCKED account.
- Sufficient balance.
- Insufficient balance.
- Remaining quota available.
- Quota exhausted.

Post-request, verify:
- Status code and error code.
- Transaction state.
- Balances before and after.
- Transaction record count.
- Events or notifications if required by contract.

### 7.3. Authorization Rules

Set up callers and accounts with varied relationships:
- Account owner.
- Authorized delegate.
- Unrelated user.
- Caller without valid token.
- Valid token lacking scope.
- Tenant mismatch.

Expectations must come from confirmed authorization policies. For rejected requests, verify sensitive data is never returned and no writes occur.

### 7.4. Idempotency and Retries

A table can help:

| Call | Idempotency key | Payload | Expected |
|---|---|---|---|
| 1 | K-100 | Transfer 100 from A to B | Create transaction T-1 |
| 2 | K-100 | Same payload as call 1 | Return T-1's outcome, create no new record |
| 3 | K-100 | Payload changed to 200 | Reject conflict per contract |
| 4 | K-101 | Valid new payload | Create new transaction |

Verify both responses and actual side effects. Two identical responses do not prove the database holds only one transaction.

### 7.5. Response Semantics

When the API succeeds:
- `transactionId` must point to the newly created transaction.
- `status` must reflect actual state.
- `amount` and `currency` must match the accepted request.
- Post-transfer balances must be accurate.
- Timestamp fields must reflect the instant per timezone conventions.
- Unrelated account data must not be returned.

When the API rejects:
- Error code must distinguish the cause per contract.
- No transaction may be created.
- Balances remain unchanged.
- Response discloses no unauthorized information.

## 8. What Does a Complete Test Case Need?

An API test case should record both schema expectation and semantic expectation whenever both layers apply.

Fields to include:

| Field | Content |
|---|---|
| Test ID | Test case identifier |
| Requirement/Contract ID | Source requirement or API clause |
| Endpoint | Method and path |
| Preconditions | Initial state |
| Headers | Authorization, Content-Type, Idempotency-Key |
| Request body | Payload |
| Schema expectation | Schema pass/fail and reason |
| Semantic expectation | Business rule pass/fail |
| HTTP expectation | Status code |
| Response expectation | Schema, error code, and values |
| State expectation | Before/after data |
| Evidence | Logs, response, transaction ID, and traceability |

Example:

| Field | Value |
|---|---|
| Test ID | API-TRF-SEM-004 |
| Contract ID | TRF-RULE-02 |
| Endpoint | POST /v1/transfers |
| Preconditions | Both accounts ACTIVE, caller authorized on source |
| Headers | Valid Authorization, Idempotency-Key = K-104 |
| Request | `fromAccountId` equals `toAccountId`; `amount = "100.00"`; `currency = "VND"` |
| Schema expectation | PASS |
| Semantic expectation | FAIL: source account must differ from destination account |
| HTTP expectation | 422 per illustrative contract |
| Response expectation | `errorCode = SAME_ACCOUNT` |
| State expectation | No transaction created; balances unchanged |
| Evidence | Response, before/after balances, transaction query |

This case clearly shows why passing schema does not mean a request is valid business-wise.

## 9. HTTP Status and Error Contracts

An API contract governs more than the body. It also specifies how the server responds over HTTP.

Illustrative contract example:

| Scenario | Status | Error code |
|---|---:|---|
| Malformed JSON syntax or schema invalid | 400 | INVALID_REQUEST |
| Missing or invalid token | 401 | UNAUTHENTICATED |
| Unauthorized to use account | 403 | FORBIDDEN |
| Source account does not exist | 404 | SOURCE_ACCOUNT_NOT_FOUND |
| Business rule unsatisfied | 422 | BUSINESS_RULE_VIOLATION |
| State or idempotency key conflict | 409 | CONFLICT |

These choices are illustrative, not mandatory across all APIs. A system might use 400 or 409 for certain cases depending on its published contract.

Tests must verify:
- Status code.
- Content-Type.
- Error body schema.
- Error code.
- Clear message exposing no sensitive data.
- No unintended side effects.

Do not check merely "status != 200." Wrong status or error codes can cause clients to handle failures wrongly, retry improperly, or display misleading messages.

## 10. Testing Request and Response Schemas Separately

Request schemas and response schemas serve different ends of the interaction.

### 10.1. Request Schema

Protects the provider from malformed data and clarifies valid payloads to clients. Tests can check:
- Required fields.
- Data types.
- Enums.
- Patterns.
- Min/max.
- Nested structures.
- Disallowed properties.
- Conditional shapes.

### 10.2. Response Schema

Protects clients from off-contract response changes. Tests can check:
- Required fields always present.
- Stable data types.
- Accurate nullability.
- Published status enums.
- Error body adhering to schema.
- No internal fields leaked.
- Pagination responses containing well-structured cursors or metadata.

### 10.3. Response Passes Schema Yet Remains Wrong

For example, response:

~~~json
{
  "transactionId": "TR-100",
  "status": "COMPLETED",
  "amount": "100.00",
  "currency": "VND"
}
~~~

This can match the schema yet still be wrong if:
- The actual transaction is `FAILED`.
- The recorded amount is `90.00`.
- `transactionId` belongs to another transaction.
- Currency mismatches the account.
- The transaction was recorded twice.

Therefore, pair response schema validation with semantic and state verification.

## 11. Contract Testing Between Consumer and Provider

Contract testing verifies consumer and provider agree on how they communicate.

- **Consumer contract:** what the consumer needs from the API—paths, methods, headers, request fields, and response fields used by the client.
- **Provider verification:** provider verifies its implementation fulfills published interactions.
- **Schema contract:** verifies request/response structure.
- **Semantic contract:** verifies field meanings, conditions, statuses, and behavior.
- **Integration test:** verifies real components collaborate in a near-production environment.

Consumer contracts catch a provider removing a field the client reads. Yet a contract verifying only that `status` is a `string` still misses a provider returning `COMPLETED` when the transaction actually failed.

Supplement with concrete examples or provider states carrying explicit semantic expectations.

### 11.1. Provider State

When verifying interactions, the provider requires a deterministic initial state. Examples:
- Account A exists, is ACTIVE, and has balance 500.
- Account B exists and is ACTIVE.
- Caller is authorized to transfer from A.

Provider verification sends the request and checks the response against the contract. Test states must clean up or reset so runs stay independent.

Never let contract tests depend on production data or uncontrolled random states.

### 11.2. Contract Versioning

When schemas or semantics change:
- Adding optional fields is usually lower risk than adding required fields.
- Changing data types can break consumers.
- Narrowing enums can break old clients receiving unhandled values.
- Changing error codes can alter error-handling flows.
- Changing idempotency rules can cause duplicate effects.
- Changing `status` meaning while keeping type `string` is still a contract change.

Compatibility checks must inspect both schema and semantics. A change that passes schema validators silently can still be a breaking change for consumers.

## 12. Verification Order and Error Classification

An API validation pipeline might follow this order:

1. Parse HTTP and JSON.
2. Check headers, method, path, and content type.
3. Validate request schema.
4. Check static semantic conditions.
5. Authenticate identity and check access permissions.
6. Check state and business rules.
7. Execute action.
8. Validate response schema.
9. Verify response semantics.
10. Verify state and side effects.

This is a reference sequence. Real systems might authenticate before reading the body or structure validation differently. What matters is clear layer responsibilities and errors returned per contract.

### 12.1. Why Classify Errors?

If a payload has malformed JSON, the API should not invoke domain services with unparsed data. If a payload passes schema yet lacks sufficient balance, the error should reflect the published business rule.

Clear classification helps:
- Clients know whether to fix the request or retry.
- QA know which layer a test verifies.
- Developers locate the right handler quickly.
- Logs and metrics remain meaningful.
- APIs avoid returning internal errors on routine invalid inputs.

### 12.2. Prevent Validation from Producing Side Effects

Requests rejected during schema or semantic validation normally must not create transactions or alter balances. Tests must verify this postcondition, especially when validation runs mid-processing.

If the API has a rule to write audit logs for rejected requests, that is a permitted effect to verify separately. Do not assume every rejected request writes zero records; follow the contract.

## 13. Complementary Test Design Techniques

Schema and semantic validation pair well with other test design techniques.

| Technique | API application |
|---|---|
| Equivalence partitioning | Group schema-valid, wrong-type, missing-field, wrong-enum payloads |
| Boundary value analysis | Min/max, string lengths, decimal places, array limits |
| Decision tables | Combine account states, permissions, balances, and currencies |
| State transitions | Test valid requests per order or account state |
| Combinatorial testing | Combine headers, queries, payloads, and configuration |
| Property-based testing | Verify invariants across many valid requests |
| Fuzzing | Generate malformed payloads, bad encodings, extreme sizes, and structures |
| Mutation testing | Evaluate whether tests catch mutations in validation rules |
| Differential testing | Compare multiple implementations or versions against the same contract |

You do not need every technique on every endpoint. Pick based on complexity, risk, data types, and behaviors requiring verification.

## 14. Common Mistakes When Testing Schemas and Semantics

- **Treating schema pass as request validity:** schemas only verify what is expressed and enforced in the schema. Add business, permission, and state checks.
- **Thinking schemas check only data types:** schemas also support `required`, `enum`, `pattern`, bounds, nesting, and certain dependent conditions.
- **Assuming formats are always validated:** validators may treat `format` purely as annotations. Check configuration and test format assertions.
- **Using schemas to check database state:** schemas do not know whether an account exists or is active. Check through appropriate domain/service layers.
- **Ignoring cross-field relationships:** valid individual fields can combine into nonsense. Write tests for relationships like distinct accounts or end date after start date.
- **Testing only request schemas:** responses can mistype, omit fields, or leak data. Verify response schemas too.
- **Checking only response schemas:** structurally valid bodies can carry wrong statuses or amounts. Check semantic outcomes.
- **Checking only status codes:** right statuses can accompany wrong error codes, bodies, or side effects. Verify every meaningful contract part.
- **Skipping post-request state checks:** success responses do not prove data updated accurately. Verify postconditions.
- **Skipping side-effect checks on rejected requests:** validation might execute too late. Verify transactions and balances remain untouched outside contract.
- **Using the same fixture across all states:** tests may fail to set real preconditions. Seed dedicated provider states.
- **Ignoring idempotency:** retries can duplicate transactions. Test same key with identical and differing payloads.
- **Treating contract tests as a replacement for integration tests:** contract tests may miss databases, queues, or transactions. Add integration tests per risk.
- **Failing to govern semantic changes:** schemas stay unchanged while field or status meanings shift. Review semantic clauses during versioning.
- **Omitting rule sources:** expectations become hard to verify. Link tests to requirements or contract clauses.

## 15. API Test Suite Handoff Checklist

### Request Schema
- Body and content types are specified.
- Required fields, types, and nullability are tested.
- Enums, patterns, and limits have valid/invalid tests.
- Unknown fields are handled per contract.
- Validator format assertions are verified.
- Nested structures and declarative conditionals are tested.

### Semantic Contract
- Cross-field relationships are tested.
- Business rules and value domains are tested.
- Initial state and post-request state are specified.
- Authentication and authorization are tested.
- Quotas, balances, ownership, and states have suitable data.
- Retries and idempotency are tested when applicable.

### Response Contract
- Status code and Content-Type are accurate.
- Response body conforms to schema.
- Values and status carry valid meaning.
- Error codes match underlying causes.
- Zero data leakage.
- Side effects and postconditions are verified.

### Traceability and Operations
- Every test has an ID and contract/requirement ID.
- Expected results have authoritative sources.
- Provider states are reproducible.
- Tests do not depend on production data.
- Tests have proper cleanup or reset.
- Schema and semantic coverage are reported separately.
- Contract changes undergo compatibility evaluation.

## 16. Practical Principles

Start by identifying what structures the API publishes and what rules make a request meaningful. Use schemas to check shape, types, required fields, limits, and statically expressible declarative conditions. Use semantic validation to check cross-field relationships, business rules, permissions, state, and request effects.

For each test, record the verification layer, inputs, initial state, expected results, and rule source. A request can pass schema yet fail semantics; a response can pass schema yet carry wrong meaning. By testing both layers on requests and responses—and verifying post-action state—test suites catch structural defects, business bugs, and consumer-provider contract violations.
