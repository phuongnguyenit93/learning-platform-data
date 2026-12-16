# Choosing Unit, Integration, or Contract Test Scope for Each Condition

## Objectives and Scope

A software requirement typically contains multiple distinct conditions. Some involve only calculation rules within a single function; others depend on how a service interacts with a database, queue, or cache; still others mandate that two systems exchange requests and responses under a shared contract. Choosing the wrong test scope can lead a team to write many tests while still missing critical risks. A unit test using mocks can prove a service calls an adapter with the object the test expects, yet does not prove the adapter serializes the request accurately. An integration test with a real database can verify transactions, yet does not prove an external provider understands the same API schema. A contract test can verify request/response structure, yet does not prove a multi-step business workflow operates properly with real data.

This lesson guides choosing unit tests, integration tests, or contract tests for each specific condition. Decisions should rest on where the rule is enforced, what evidence must be gathered, which boundary is observable, the risk if behavior fails, and test maintenance cost. Do not select test levels out of habit, existing test counts, or a rigid pyramid ratio. One requirement may need complementary tests across different levels if each test verifies a different guarantee; another condition may need only a single test at the right level.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on turning every condition in a requirement and API contract into a justified testing decision with clear expected results, test boundaries, and traceable evidence. Testers must distinguish internal logic, cross-component integration, and consumer-provider compatibility commitments. The goal is meaningful coverage: each test proves a concrete guarantee, executes where that guarantee is observable, and yields actionable diagnostic information when failing.

After this lesson, learners will be able to:

- Decompose a requirement into verifiable conditions.
- Distinguish unit tests, integration tests, and contract tests by evidence objective.
- Identify where a rule is enforced and which boundary is authoritative.
- Select test scope for business logic, persistence, transactions, serialization, API schemas, and inter-service communication.
- Distinguish consumer contracts from provider contracts.
- Determine when test doubles, real components, or provider verification are needed.
- Design tests per condition rather than imposing one level across an entire feature.
- Avoid using unit tests to claim behavior observable only at integration or contract boundaries.
- Avoid overly broad integration tests for simple rules verifiable independently.
- Combine schema validation with semantic and compatibility checks.
- Build a Requirement–Condition–Test–Evidence matrix.
- Evaluate stability, speed, diagnosability, and maintenance cost of each test.
- Identify conditions needing clarification before reliable tests can be designed.

## 1. Starting from the Condition to Prove

### 1.1. One Requirement Often Contains Multiple Guarantees

Example requirement:

"The order creation API accepts active customers, checks available stock quantity, saves the order and its line items in a single transaction, emits an `OrderCreated` event after commit, and returns a response matching the published schema."

This is not a single condition. It splits into:

1. Inactive customers are rejected.
2. Quantity must exceed 0 and stay within limits.
3. Stock must be sufficient.
4. Total amount is computed per published pricing rules.
5. Order and line items are persisted atomically.
6. On persistence failure, no half-finished order remains.
7. Event is published only after transaction commit.
8. Consumers receive events with accurate schema and fields.
9. API response has status, headers, and body per contract.
10. Repeated requests sharing an idempotency key do not duplicate orders if required by contract.

Each condition has a different enforcement point and evidence type. Checking everything in one end-to-end test may catch bugs yet makes root-cause diagnosis hard and execution expensive. Checking everything in unit tests runs fast yet leaves many real-world guarantees unverified.

### 1.2. Writing Verifiable Conditions

A well-formed condition should state:

- **Trigger:** invoking action or event.
- **Precondition:** required state and data.
- **Expected behavior:** what the system must do.
- **Observable boundary:** where outcomes can be observed.
- **Failure behavior:** what must not happen.
- **Source:** requirement, API contract, policy, or business decision.

Example:

| Element | Description |
|---|---|
| Condition ID | ORD-INV-04 |
| Trigger | Submit order creation request with quantity exceeding stock |
| Precondition | Product has 3 units; request asks for 4 |
| Expected behavior | Reject with inventory error code |
| Forbidden behavior | Do not save order, do not deduct stock, do not emit `OrderCreated` |
| Observable boundary | Service, database transaction, and event outbox |
| Source | REQ-ORDER-04 |

This condition may need a unit test for the business decision and an integration test proving database/event state stayed clean. A test double at unit level cannot prove a real transaction rolls back properly.

### 1.3. Do Not Pick Test Level by Feature Name Alone

"Order creation test" is insufficient to choose a level. Ask what is being verified:

- Total calculation formula? Usually unit.
- Repository mapping matches database? Integration.
- Consumer sends requests matching the schema the provider expects? Contract.
- Real provider accepts requests and returns responses matching contract? Contract verification or provider environment.
- Multi-table write transaction is atomic? Integration.
- End-to-end user flow from API to external system? May warrant a broader flow test, without replacing focused tests.

A single feature can contain conditions spanning multiple levels. Decompose first, select second.

## 2. Three Test Scopes and Evidence Types

### 2.1. Unit Tests

Unit tests verify a unit of logic in isolation. A unit may be a function, class, module, or small component with clear boundaries. External collaborators are usually replaced by stubs, fakes, or mocks to control scenarios and observe interactions.

Unit tests fit when proving:

- Calculation or data transformation rules.
- Branching conditions.
- Validation logic defined inside the component.
- Business decisions based on provided inputs and state.
- Handling responses or exceptions from collaborators.
- Mapping domain results into commands or DTOs.
- Call counts and arguments at ports if required of the component.

For instance, a shipping fee calculator takes region, weight, and delivery method. Unit tests can check fee tiers and boundary values without a real database or shipping carrier.

Unit tests do not prove that:

- Real SQL executes properly on the database.
- ORM mappings match the deployed schema.
- HTTP requests carry exact headers and bodies post-serialization.
- External providers accept requests.
- Brokers actually deliver messages.
- Transactions and isolation work properly in real environments.

Unit tests can use test doubles to control collaborators, yet test doubles only mimic configured behavior.

### 2.2. Integration Tests

Integration tests verify two or more components working together across a real boundary or near-realistic implementation. Scope often spans application code with a database, message broker, cache, HTTP client, file storage, or adapter.

Integration tests fit when proving:

- SQL, queries, indexes, or constraints work properly.
- ORM mappings and migrations align with schemas.
- Transaction commit/rollback and isolation.
- Serialization/deserialization through real adapters.
- Retries executed at the right client layer.
- Outbox, queues, and consumers collaborate properly.
- Cache, persistence, and application services remain consistent.
- Configuration, dependency injection, and wiring work properly.
- Side effects do not leak when transactions fail.

For example, verifying orders and line items save atomically requires a real database or compatible test database. A mock repository can confirm the service called `save`, yet cannot prove the database rolls back everything when inserting the second line item fails.

Integration tests are typically slower and carry more dependencies than unit tests. They require clear fixtures, data isolation, state resets, and resource management. Good integration tests still keep focused scopes and concrete expected results.

### 2.3. Contract Tests

Contract tests verify communicating parties adhere to a defined contract. A contract can describe requests, responses, messages, schemas, headers, error semantics, versions, ordering guarantees, or interaction rules.

Contract tests fit when proving:

- Consumers send requests matching schemas and semantics published by providers.
- Providers return responses with structures and meanings matching the contract.
- Consumers and providers agree on enums, required fields, nullability, and error codes.
- Message producers and consumers share compatible schemas.
- New API versions do not break existing consumers.
- Headers, auth scopes, or idempotency keys are exchanged accurately.
- Contract changes are caught prior to deployment.

Contract tests can include consumer-driven contracts, provider contracts, or schema-based contract verification. Tools can inspect sample requests/responses, interaction expectations, or schemas. State scope clearly: schema checking alone does not prove every business rule or provider performance metric.

Contract tests do not necessarily hit the provider's production system. Consumer contracts can verify against provider stubs; provider verification runs on the provider side to prove the implementation honors the published contract. An ad-hoc mock written inside a unit test does not automatically become a contract test.

### 2.4. Comparison Table

| Aspect | Unit | Integration | Contract |
|---|---|---|---|
| Primary question | Is unit logic right? | Do real components collaborate properly? | Do both sides share the same contract? |
| Scope | Single unit of logic | Multiple components and boundaries | Consumer/provider interface |
| Dependencies | Usually doubles | Real or compatible dependencies | Contract fixtures, stubs, or provider verification |
| Evidence | Input/output, local state, decisions | Database, real requests, transactions, queues, adapters | Schemas, requests/responses, messages, and semantics |
| Typical speed | Fast | Medium or slow | Typically fast to medium |
| Defects caught best | Logic and branches | Wiring, persistence, transactions, protocol implementation | Breaking changes and mismatches between sides |
| Limitations | Does not prove real infrastructure | Does not prove all consumers stay compatible | Does not prove full workflows or runtime reliability |

Notes on speed and cost are trends, not laws. Contract tests might require complex provider setups; containerized integration tests can run quickly; unit tests loaded with heavy fixtures can turn slow.

## 3. Decision Rules per Condition

### 3.1. Identify Where the Rule Is Enforced

Ask:

- Does the rule live in a pure function or domain component?
- Does the rule depend on data stored in a database?
- Is the rule enforced by an adapter or protocol?
- Is the rule a commitment between two independent systems?
- Does the rule emerge only when multiple steps coordinate?

Pick the test level that directly observes where the guarantee is enforced. If a rule spans layers, write tests at each respective layer rather than expecting one test to prove everything.

### 3.2. Identify Needed Evidence Type

Examples:

- Expected amount: calculation function output may suffice at unit level.
- Row written with valid foreign keys: requires database integration.
- Request body matches provider schema: requires contract or adapter tests, depending on goal.
- Provider truly supports a new enum: requires provider verification or compatible environment.
- Event published only after commit: requires integration observing transaction/outbox.
- Payment gateway not called on validation failure: unit test proves service never calls port; add integration if adapters carry extra side effects.

### 3.3. Identify Uncovered Risks at a Single Level

A unit test can pass while database schemas shifted. A contract test can pass while a service computes the wrong amount before building the request. An integration test with a fake provider can pass while the real provider dropped a field. Explicitly note risks left uncovered by the current level.

### 3.4. Quick Selection Guide

| Condition characteristic | Priority scope | Primary evidence |
|---|---|---|
| Formulas, branches, pure rules | Unit | Output or invariant |
| Internal pre-boundary validation | Unit | Result and zero-call |
| SQL, ORM, constraints, transactions | Integration | Database state |
| Cache/repository coordination | Integration | Cache and persistence behavior |
| Adapter serialization | Integration or contract | Request/response on the wire |
| Consumer/provider schema and semantics | Contract | Contract verification |
| Producer/consumer event schemas | Contract | Message compatibility |
| Queue delivery, retries, ACK, redelivery | Integration | Broker/consumer state |
| Service retry logic | Unit | Attempts and policy |
| Real HTTP client retries | Integration | Network request trace |
| Internal API error mapping | Unit | Mapping result |
| Provider error semantics | Contract or provider integration | Error response per contract |
| Cross-version compatibility | Contract | Compatibility matrix |
| Query performance or query counts | Integration/performance | Query count and timing |
| Principal-based access control | Unit + integration when needed | Decision and queried data |

"Priority scope" is a starting point. If a requirement bundles multiple guarantees, add tests checking each guarantee at its proper boundary.

## 4. Distinguishing Consumer Contracts from Provider Contracts

### 4.1. Consumer Contract

A consumer contract documents how the consumer intends to use the provider:

- Called endpoints or operations.
- Method, path, and headers.
- Request fields and data types.
- Responses the consumer handles.
- Meaningful error codes or statuses.
- Required interaction preconditions.

Consumer contracts catch changes when consumers alter call patterns or providers break compatibility.

### 4.2. Provider Verification

Provider verification checks that the provider's implementation fulfills agreed contracts:

- Accepts valid requests.
- Returns schema-compliant responses.
- Handles error cases per semantics.
- Never omits required fields.
- Maintains compatibility with supported consumers.

Creating consumer contracts and running only against consumer-controlled stubs can pass even when the real provider violates them. Run provider-side verification or gather equivalent evidence.

### 4.3. Contracts Are More Than Schemas

Schemas typically describe:

- Fields.
- Types.
- Required/optional.
- Enums.
- Formats.
- Nullability.
- Nested objects.
- Array constraints.

Contracts can also specify semantics:

- Whether amounts use minor units or decimals.
- Whether timestamps are instants or local dates.
- Whether page cursors stay stable across requests.
- Whether 404 means missing resource or permission concealment.
- Whether retries are safe with the same idempotency key.
- Whether 202 means accepted or completed.
- Whether events emit pre- or post-commit.

A valid JSON schema does not ensure right semantics. Contract tests must include these rules in appropriate assertions or verification.

### 4.4. Contract Versioning

When schemas evolve, distinguish:

- **Backward-compatible:** old consumers keep working.
- **Forward-compatible:** new consumers handle responses from old providers within defined bounds.
- **Breaking:** consumers or providers require coordinated updates.
- **Additive but semantically breaking:** adding a field or enum can break consumers hardcoding value lists.
- **Deprecation:** fields or endpoints remain supported during transition.

Never automatically conclude adding fields is compatible. Strict deserializers can fail on new fields; exhaustive switches can crash on new enums.

## 5. Choosing Scope for Validation and Business Rules

### 5.1. Request Data Validation

Conditions like required fields, ranges, string formats, or enums often fit unit tests when validators are standalone logic. Add contract tests when published consumer schemas must align with real validation.

Example:

- Unit: `quantity` equal to 0 is rejected by validator.
- Contract: OpenAPI specifies `quantity` as integer minimum 1.
- Integration: requests traveling through the actual HTTP stack return status and error bodies matching API behavior if that is an endpoint guarantee.

These three tests prove distinct aspects. You do not need to repeat every value across all three levels. Pick representative and high-risk cases.

### 5.2. Business Rules

Business rules typically fit unit tests when decisions depend solely on provided inputs and models:

- Only PENDING orders can be confirmed.
- Discounts never exceed subtotal.
- Users can order only up to quota limits.
- DECLINED transactions cannot be retried.
- Only Approver roles can approve.

If a rule depends on live persisted state or concurrency, add integration tests. For instance, two concurrent requests buying the final stock unit can both pass unit tests while only one may commit in the database.

### 5.3. Error Mapping

Separate two tiers:

- Mapping internal exceptions to domain errors: unit.
- Mapping domain errors to HTTP statuses, headers, and bodies: adapter/API integration or contract, depending on what must be proven.

For example, unit tests verify `InventoryUnavailable` converts to the right application result. API integration tests verify real responses return status 409 and schema-compliant bodies. Contract tests verify consumer/provider agree on 409's meaning.

## 6. Choosing Scope for Persistence and Transactions

### 6.1. Queries and Mappings

Unit tests can verify mappers or pure repository policies. Integration tests must check:

- Actual query execution.
- Column and type mappings.
- Nullability.
- Foreign keys.
- Unique constraints.
- Indexes or pagination queries.
- Migrations on real schemas.

Mock repositories prove only that callers invoked methods with expected arguments. They never prove SQL or ORM mappings are right.

### 6.2. Transactions and Rollbacks

If requirements demand multiple changes be atomic, integration tests are the right scope:

1. Seed initial state.
2. Invoke use case.
3. Force a persistence step to fail.
4. Read database back.
5. Verify no half-finished data remains.

Unit tests can verify services request rollback or raise exceptions, yet cannot prove the database actually rolls back.

### 6.3. Concurrency and Isolation

Conditions like "never oversell inventory," "never create two records with the same key," or "only one worker holds a lease" typically require integration tests using real databases/locks/constraints and controlled concurrency.

Unit tests remain valuable for branch decisions, yet cannot prove database isolation levels, locking, or uniqueness enforcement.

### 6.4. Test Selection Template

| Condition | Unit | Integration | Contract |
|---|---|---|---|
| Compute subtotal | Primary | Optional | No |
| Map domain object to entity | Possible | Primary for ORM mapping | No |
| Unique constraint | Insufficient | Primary | No |
| Multi-table rollback | Insufficient | Primary | No |
| Prevent overselling under concurrency | Supports logic | Primary | No |
| Published error response | Internal mapping | API stack | Contract if consumers need compatibility |

## 7. Choosing Scope for HTTP APIs and Serialization

### 7.1. Request Serialization

Unit tests verify mappers construct request DTOs properly. Integration or adapter tests inspect actual requests post-serializer:

- Method and URL.
- Content-Type.
- Authorization header.
- Query/path parameters.
- JSON body.
- Date/time formats.
- Encoding.
- Signatures.
- Timeout and retry config.

Contract tests verify those requests align with provider contracts. A valid pre-serialization object does not prove JSON on the wire is right.

### 7.2. Response Deserialization

Unit tests fit checking mappers processing instantiated DTOs. Adapter/integration tests must verify raw response bytes or actual HTTP responses deserialize accurately, covering:

- Missing optional fields.
- Nulls.
- Unknown enums.
- Number precision.
- Date/time formats.
- Error payloads.
- Wrong Content-Type.

Contract tests confirm providers emit consumer-compatible responses.

### 7.3. HTTP Status and Error Semantics

If requirements specify concrete meanings for 400, 401, 403, 404, 409, 422, or 5xx, test at the right layers:

- Unit: domain/application error mapping.
- API integration: status, headers, and body from the HTTP stack.
- Contract: consumer and provider share status/error schema semantics.

Never conclude status 200 means business success if the API returns accepted/pending or embeds business errors inside the response.

### 7.4. Pagination and Filtering

- Unit: rules building page requests or predicates.
- Integration: queries, cursors, stable ordering, and results against databases.
- Contract: parameter names, cursor types, response envelopes, and next-cursor semantics.

If inserting records between pages can shift results, verify snapshot guarantees in the contract and write matching integration tests.

## 8. Choosing Scope for Messages and Events

### 8.1. Producer Logic

Unit tests verify application services build proper event objects upon successful state transitions. They do not prove events are written or published accurately.

### 8.2. Outbox and Transactions

Integration tests must verify:

- Business records and outbox records write in the same transaction.
- Rollbacks leave no orphaned outbox events.
- Publishers read only committed events.
- Publish retries drop no events.
- Processed markers update per policy.

### 8.3. Event Contracts

Contract tests verify:

- Event name/type.
- Schema version.
- Required fields.
- Field semantics.
- Compatibility with consumers.
- Enums and timestamps.
- Partition keys or ordering keys if committed.

### 8.4. Consumer Processing

Unit tests check consumer logic on sample events. Integration tests verify broker delivery, ACK, retries, dead-lettering, and persistence. Contract tests verify consumers accept schemas published by producers.

### 8.5. Event Matrix

| Condition | Unit | Integration | Contract |
|---|---|---|---|
| Create right event object | Primary | Optional | Possible |
| Outbox atomic with business data | Insufficient | Primary | No |
| Message serializes to right schema | Supports mapper | Adapter/broker | Primary for compatibility |
| Consumer handles duplicates | Idempotency logic | Persistence/broker | Delivery semantics contract |
| Event only post-commit | Insufficient for real commits | Primary | Can document guarantee |
| New schema breaks no old consumers | No | Supportive | Primary |

## 9. Choosing Scope for Retries, Timeouts, and Idempotency

### 9.1. Service Retry Policies

Unit tests fit when policies reside inside components:

- Retry only transient errors.
- Do not retry validation or business declines.
- Maximum attempt counts.
- Configured backoff and jitter.
- Preserving the same idempotency key.
- Halting upon deadline expiration.

Use fake clocks or injected schedulers to avoid real sleeps.

### 9.2. Retries in HTTP Clients or Message Brokers

Integration tests must verify retries are configured at the right layer and observe actual network attempts/deliveries. Mocking service methods cannot observe internal HTTP client or broker retries.

### 9.3. Idempotency

Unit tests verify key generation and duplicate decision logic in pure code. Integration tests verify keys persist under unique constraints, concurrent requests, restarts, and storage. Contract tests specify key scopes, lifetimes, payload conflicts, and replay responses.

### 9.4. Timeouts and Uncertain Outcomes

When clients time out, providers may have already processed requests. Unit tests check policies keeping pending states or triggering reconciliation. Integration/contract tests verify how the system queries status or safely retries per contract.

## 10. Choosing Scope for Security and Authorization

### 10.1. Permission Decisions

Unit tests fit testing pure policies:

- Roles and scopes.
- Resource ownership.
- Tenant boundaries.
- State-based permissions.
- Deny-by-default.

### 10.2. Middleware and Identity Integration

Integration tests must verify:

- Tokens parse/verify properly.
- Claims map to principals.
- Middleware propagates principals accurately.
- Auth failures translate into HTTP responses.
- Policy engines or identity provider adapters wire cleanly.

### 10.3. Contracts and Identity Providers

Contract tests can verify token introspection, JWKS/claims contracts, OAuth/OIDC interactions, or identity response schemas when consumer/provider compatibility matters. Never use self-minted mock tokens to claim real identity provider integration works.

### 10.4. Testing Across Multiple Boundaries

For instance, tenant A user requests tenant B's resource:

- Unit: policy denies when principal and resource tenants differ.
- Integration: API middleware constructs right principal and repository returns no cross-tenant resources.
- Contract: API responses and error semantics are published accurately if consumers depend on them.

Do not repeat the exact same assertion three times. Each test proves a distinct guarantee layer.

## 11. Choosing Scope for Performance and Resource Limits

### 11.1. Unit Tests for Algorithms

Unit tests can check structural complexity or step counts of algorithms if stable metrics exist. However, wall-clock timing in unit tests is sensitive to host hardware and load.

### 11.2. Integration/Performance Tests for Queries and I/O

If requirements specify query counts, database latency, cache hit rates, or throughput, observe real databases/clients or compatible environments:

- Query counts.
- Execution plans when relevant.
- Connection pools.
- Payload sizes.
- I/O.
- Cache behavior.
- Concurrent requests.

### 11.3. Contracts for Quotas and Rate Limits

If providers publish quotas, rate-limit headers, `Retry-After`, or payload limits, contract tests can verify field and response semantics. Integration tests check clients handle those responses realistically.

### 11.4. Avoid Arbitrary Timing Assertions

If requirements state p95 below a threshold, run performance tests with matching datasets, loads, environments, and measurement methodologies. A fast unit test in CI does not prove production SLAs.

## 12. Scope Selection Matrix by Condition Type

The table below offers a starting baseline. Adjust for architecture and where guarantees are enforced.

| Condition type | Unit | Integration | Contract |
|---|---|---|---|
| Pure business calculation | Primary | Only when data/infra-dependent | No |
| Input validation | Primary for rules | API stack if real response needed | Schema/semantics if public |
| Domain state transition | Primary for transition logic | When state persists concurrently | When state crosses API/event |
| Repository query | Insufficient | Primary | No |
| Database constraint | Insufficient | Primary | No |
| Transaction rollback | Supportive | Primary | No |
| Concurrent update | Logic support | Primary | Possible if public guarantee |
| HTTP request mapping | Mapper logic | Adapter serialization | Provider compatibility |
| HTTP response parsing | Mapper logic | Adapter response handling | Consumer/provider schema |
| Public API schema | Mapping support | API endpoint behavior | Primary |
| API error semantics | Domain mapping | HTTP response | Consumer/provider compatibility |
| Event creation | Primary for object | Outbox/publish | Event schema |
| Event delivery | Insufficient | Primary | Delivery guarantee/schema |
| Retry policy | Primary for decisions | Retries in real client/broker | Retry semantics if contractual |
| Idempotency | Key logic | Persistence/concurrency | Scope and replay semantics |
| Authorization | Policy logic | Middleware/identity/data boundary | Identity/API contract when needed |
| Cache behavior | Policy logic | Cache integration | Rarely |
| Query count/latency | Insufficient | Primary/performance | Quota if public |
| Serialization format | Mapper | Wire format | Schema compatibility |
| Version compatibility | Insufficient | Supportive | Primary |
| Third-party error mapping | Internal mapping | Adapter behavior | Provider error contract |

## 13. One Condition May Need Multiple Levels Without Redundant Duplication

### 13.1. Splitting Guarantees

Example requirement: "Upon payment success, order transitions to PAID, one capture is recorded, event `PaymentSucceeded` emits post-commit, and provider receives requests matching Payment API schema."

Split into:

- Unit: state and policy when gateway returns approved.
- Unit: request command holds accurate amount/currency/key.
- Integration: persisting PAID state and outbox in the same transaction.
- Integration: publisher reads outbox only post-commit.
- Contract: Payment API request and response schemas.
- Provider verification: provider implementation satisfies contract if owned by the organization.

Each test has a distinct role. No need for one giant test hitting every system to prove every guarantee.

### 13.2. Avoid Repeating Identical Assertions Across Levels

If unit tests cover subtotal formulas across many equivalence partitions, integration tests need not repeat every combination. Integration tests can use representative samples proving data passes through the database uncorrupted.

Similarly, contract tests need not repeat every business boundary value if the contract specifies only schema. Include contract-relevant cases such as missing fields, nulls, enums, formats, and error semantics.

### 13.3. When Overlap Across Levels Makes Sense

Checking the same outcome at two levels makes sense when failure modes differ:

- Unit verifies retry policy logic.
- Integration verifies the HTTP client actually executes the configured retry count.

Same retry topic, different layers and evidence. This is intentional complementarity, not duplicate testing.

## 14. Practical Example: Order Creation API

### 14.1. Illustrative Requirements

- Customer must be Active.
- Each item has quantity from 1 to 20.
- Total amount uses minor currency units.
- Discount cannot exceed subtotal.
- Inventory must suffice at commit time.
- Order and order items save atomically.
- Payment requests follow the published contract.
- `OrderCreated` emits only post-commit.
- API response matches schema version 2.

### 14.2. Decomposing Conditions and Choosing Levels

| Condition ID | Condition | Primary level | Rationale |
|---|---|---|---|
| ORD-01 | Only Active customers can create orders | Unit | Business decision rule |
| ORD-02 | Quantity within 1..20 | Unit | Validator value domain |
| ORD-03 | Discount does not exceed subtotal | Unit | Formula and business invariant |
| ORD-04 | Sufficient stock at commit | Integration | Needs real persistence/concurrency |
| ORD-05 | Order and items atomic | Integration | Needs real transactions |
| ORD-06 | Payment request matches schema | Contract | Consumer/provider compatibility |
| ORD-07 | Payment adapter serializes exact bytes | Integration/adapter | Observe wire representation |
| ORD-08 | Event emits only post-commit | Integration | Needs transactions and outbox |
| ORD-09 | Event schema version 2 | Contract | Producer/consumer compatibility |
| ORD-10 | Response body matches API v2 | Contract and API integration | Schema compatibility and endpoint behavior |

### 14.3. Unit Test Example

~~~python
def test_discount_cannot_exceed_subtotal():
    order = order_with_items(subtotal_minor=10000)

    result = calculate_total(order, discount_minor=10001)

    assert result.error == "DISCOUNT_EXCEEDS_SUBTOTAL"
~~~

This test checks a pure business rule. It needs no database or payment provider.

### 14.4. Transaction Integration Test Example

~~~python
def test_order_and_items_rollback_together(database, order_service):
    database.seed_customer(active=True)
    database.seed_products(stock={"P-1": 5, "P-2": 5})
    database.fail_next_insert_for("order_items", product_id="P-2")

    with expect_error("PERSISTENCE_FAILURE"):
        order_service.create(
            customer_id="C-1",
            items=[item("P-1", 1), item("P-2", 1)]
        )

    assert database.count_orders() == 0
    assert database.count_order_items() == 0
~~~

This test requires a database or test database with compatible transaction behavior. Mock repositories cannot prove rollback.

### 14.5. Contract Test Example

~~~yaml
interaction:
  description: Create payment intent
  request:
    method: POST
    path: /v2/payment-intents
    headers:
      Content-Type: application/json
      Idempotency-Key: ORDER-100-PAY
    body:
      orderId: ORDER-100
      amountMinor: 125000
      currency: VND
  response:
    status: 201
    body:
      paymentIntentId: PAY-900
      status: REQUIRES_ACTION
~~~

This illustrates one contract interaction. Add other response cases the consumer must handle, such as declines, validation errors, conflicts, or provider unavailability. Contracts must derive from bilateral agreements; never guess status 201 or field names if undocumented by the API.

### 14.6. Event Outbox Integration Test Example

~~~python
def test_order_event_is_written_atomically(database, order_service):
    database.begin_test_transaction()

    order_service.create(valid_order())

    order = database.find_order()
    events = database.find_outbox_events()

    assert order.status == "CREATED"
    assert len(events) == 1
    assert events[0].type == "OrderCreated"

    database.rollback_test_transaction()
~~~

This test verifies record and outbox entries are written together in the test database. Another test must verify rollback when order creation fails, and the publisher needs its own test verifying it sends only committed events.

## 15. Practical Example: Consumer/Provider API Schema Change

### 15.1. Scenario

The provider adds a new enum to `paymentStatus`. Currently the consumer handles only:

- PENDING.
- PAID.
- DECLINED.

The provider adds `REQUIRES_ACTION`.

### 15.2. Risk Classification

- Unit: consumer handles unknown enums per policy, e.g., routing to manual review or returning a controlled error.
- Contract: verify provider can emit the new enum and supported consumers handle it compatibly.
- Integration: if the new enum triggers a redirect or callback flow, test adapters and persistence in an integrated environment.

### 15.3. Clarifications Needed

- Must consumers handle every new enum?
- Are unknown enums rejected or retained as raw values?
- Does the provider have versioning or capability negotiation?
- Can the new enum reach old consumers?
- Is there a parallel rollout phase?

Never treat adding an enum as backward-compatible if consumers hardcode the value list.

## 16. Designing Tests Using a Condition and Risk Matrix

### 16.1. Scoring Risk

Assess by:

- Impact if wrong.
- Likelihood of change or defect.
- Production detectability.
- External system dependency level.
- Recoverability or rollback ease.
- Data and permission sensitivity.

No complex formula is needed if the team already uses a risk scale. What matters is using risk to prioritize evidence, not to skip requirements.

### 16.2. Prioritizing Test Levels by Risk

Example:

| Condition | Impact | Test strategy |
|---|---|---|
| Total amount calculation | High | Unit across many boundaries; representative integration sample |
| Order write transaction | High | Integration rollback/commit |
| Payment API schema | High | Contract and adapter |
| Label color | Low | Appropriate unit or UI test |
| New provider enum | High | Contract compatibility and unit handling |
| N+1 query | Medium/high | Integration/performance |
| Tenant isolation | Very high | Unit policy + integration boundary |

### 16.3. Coverage by Condition, Not Test Count

A feature with 100 unit tests might still lack contract tests for its public API. A huge integration test might fail to prove all error branches. Measure:

- Percentage of conditions covered by tests.
- Percentage of conditions with sources/traces.
- Verified boundaries.
- Covered failure modes.
- Verified consumer/provider versions.
- Unclear or currently untestable conditions.
- Suite duration and stability.

Never use total test count as the sole metric for meaningful coverage.

## 17. Anti-Patterns When Selecting Test Scope

### 17.1. Unit Tests Pretending to Be Integration Tests

Tests mock the repository, verify `save` was called, and conclude data was persisted. That proves only the call, not persistence.

Fix: keep unit tests for orchestration; add database integration tests for persistence guarantees.

### 17.2. Contract Tests Pretending to Be Provider Tests

Consumer tests run against stubs defined purely by the consumer and conclude the real provider is compatible. Stubs may bake in the consumer's own wrong assumptions.

Fix: add provider verification or a contract publication/verification workflow on the provider side.

### 17.3. Integration Tests Checking Excessive Pure Logic

A test boots the whole system just to check a simple discount formula. When it fails, you cannot tell whether logic, database, queue, or config broke.

Fix: push pure rules down to unit tests; reserve integration tests for persistence or coordination needing verification.

### 17.4. Repeating the Whole Suite at Every Level

The same 100-value matrix runs in unit, integration, and contract suites when only one level adds value. Suites turn slow, fail redundantly, and become hard to maintain.

Fix: split by guarantee. Unit covers broad data partitions; integration/contract pick representative cases for boundaries and compatibility.

### 17.5. Test Doubles Diverging from Contracts

Fakes or mocks return responses violating real schemas, enums, or error semantics. Tests pass while real adapters fail.

Fix: generate doubles from managed contracts or validate doubles via contract verification; update across versions.

### 17.6. Using Integration Tests Instead of Contract Tests

Two services deploy to staging and one happy-path flow passes. That hardly tests rare responses, new enums, optional fields, or older consumer versions.

Fix: add contract cases targeting compatibility and error semantics.

### 17.7. Testing Only the Happy Path

Unit, integration, and contract tests can all pass on one valid request while failing on nulls, timeouts, duplicates, schema drift, or partial failures.

Fix: list failure modes for each condition and add cases at the level capable of observing them.

## 18. Process for Choosing Test Scope per Condition

1. **Read sources:** identify requirements, API contracts, business rules, SLAs, or policies.
2. **Decompose:** split prose into conditions with distinct triggers and expected behaviors.
3. **Trace:** assign Condition IDs and link sources.
4. **Locate enforcement:** function, service, repository, adapter, provider, or broker.
5. **Identify observable boundary:** output, state, database, wire request, event, or provider response.
6. **Identify evidence type:** logic, integration behavior, or compatibility.
7. **Select primary level:** unit, integration, or contract.
8. **Assess gaps:** identify guarantees left unproven by that level.
9. **Add complementary levels when needed:** each added test must target a distinct goal or failure mode.
10. **Design cases:** positive, negative, boundary, duplicate, timeout, and version compatibility per risk.
11. **Select dependencies:** doubles, fakes, database, broker, provider stubs, or provider verification.
12. **Check diagnosability:** does a failure pinpoint the condition and boundary?
13. **Check stability:** fixtures, seeds, clocks, data isolation, and cleanup.
14. **Prioritize execution:** unit runs frequently; integration/contract run on relevant changes and pipelines.
15. **Maintain:** revisit when requirements, schemas, providers, or architectures change.

## 19. Practical Templates

### 19.1. Condition Register Template

| Field | Content |
|---|---|
| Condition ID | COND-001 |
| Requirement ID | REQ-001 |
| Condition | Verifiable statement |
| Trigger | Action or event |
| Preconditions | Data and state |
| Expected behavior | Mandatory outcome |
| Forbidden behavior | Side effects that must not happen |
| Execution location | Function/service/adapter/provider |
| Observable boundary | Output/state/database/wire/event |
| Risk | Impact and likelihood |
| Open questions | Items needing clarification |

### 19.2. Test Scope Decision Template

| Field | Content |
|---|---|
| Condition ID | COND-001 |
| Primary level | Unit / Integration / Contract |
| Reason | Why this level provides suitable evidence |
| Dependency strategy | Double / Real DB / Broker / Provider verification |
| Observation | Assertion or artifact |
| Limitations | What this test does not yet prove |
| Complementary test | Additional test if needed |
| Execution stage | Local / PR / CI / Scheduled |
| Owner | Responsible person |

### 19.3. Traceability Matrix Template

| Requirement | Condition | Test ID | Level | Evidence |
|---|---|---|---|---|
| REQ-ORDER-01 | COND-01 | TC-UNIT-01 | Unit | Domain result |
| REQ-ORDER-02 | COND-02 | TC-INT-02 | Integration | Database state |
| API-PAY-01 | COND-03 | TC-CON-03 | Contract | Request/response verification |
| EVT-ORDER-01 | COND-04 | TC-INT-04 | Integration | Outbox and publish trace |
| EVT-ORDER-02 | COND-05 | TC-CON-05 | Contract | Event schema compatibility |

### 19.4. Gap Analysis Template

| Field | Content |
|---|---|
| Gap ID | GAP-001 |
| Condition ID | COND-001 |
| Existing test | TC-UNIT-01 |
| Missing guarantee | Database rollback |
| Why existing test is insufficient | Repository is currently mocked |
| Required evidence | Database state after mid-transaction failure |
| Proposed level | Integration |
| Priority | Per risk |
| Status | Open / Covered |

### 19.5. Test Scope Review Template

| Question | Result |
|---|---|
| Is the condition independently verifiable? | Yes / No |
| Is the requirement source clear? | Yes / No |
| Does the chosen level observe the actual enforcement site? | Yes / No |
| Do test doubles mask boundaries needing verification? | Yes / No |
| Is provider verification required? | Yes / No |
| Are semantics beyond schema tested? | Yes / No |
| Are critical failure modes covered? | Yes / No |
| Do tests duplicate assertions across levels unnecessarily? | Yes / No |
| Are evidence limitations documented? | Yes / No |
| Does bidirectional traceability exist? | Yes / No |

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Choosing level by feature name | One test tries proving multiple unrelated guarantees | Decompose into conditions first |
| Using unit tests to prove SQL | Misses query/mapping/constraint bugs | Add integration tests |
| Using mocks to prove real providers | Consumer and provider drift off contract | Provider verification |
| Using integration for all pure rules | Slow, hard-to-diagnose suites | Move pure logic down to unit |
| Treating valid schema as valid semantics | Wrong amounts, timezones, enums, or error meanings | Add semantic contract assertions |
| Testing only consumer contracts | Unknown if provider implementation complies | Verify on provider side |
| Testing only provider happy paths | Misses consumer compatibility and error cases | Contract cases for key responses |
| Repeating full suites at every level | High cost and duplicate failures | Partition guarantees by level |
| Ignoring concurrency | Unit passes while database races | Concurrent integration tests |
| Assuming publish-once equals deliver-once | Misses redelivery and duplicate processing | Broker/consumer integration tests |
| Not documenting evidence limits | Reviewers overestimate test proof | Record limitations and complementary tests |
| Using timing in unit tests to prove SLAs | Unstable results | Proper performance tests |
| Not tracing conditions | Unknown which requirements lack tests | Condition register and matrix |
| Not updating contract tests on version change | False passes or false failures | Manage contract versions and compatibility |

## 21. Pre-Handoff Checklist

- [ ] Requirements are decomposed into independent conditions.
- [ ] Every condition has an ID, trigger, precondition, and expected behavior.
- [ ] Requirement or contract sources are recorded.
- [ ] Enforcement locations and observable boundaries are identified.
- [ ] Unit, integration, and contract tests are distinct by objective.
- [ ] Unit tests are never used as evidence for real databases or providers.
- [ ] Integration tests have clear fixtures, isolation, and cleanup.
- [ ] Contract tests clearly identify consumer, provider, and contract version.
- [ ] Provider verification runs when proving provider compliance is required.
- [ ] Both schema and semantic rules are considered.
- [ ] Transactions, concurrency, retries, and idempotency sit at the right levels.
- [ ] Request/response serialization is checked at appropriate boundaries.
- [ ] Event schemas and delivery behaviors are separated.
- [ ] Each test has clear expected results and evidence.
- [ ] Critical failure modes are prioritized by risk.
- [ ] Full suites are not duplicated across all levels without cause.
- [ ] Evidence limitations for each test are documented.
- [ ] Test failures diagnose cleanly to conditions and boundaries.
- [ ] A Requirement–Condition–Test–Evidence matrix exists.
- [ ] Unclear or uncovered conditions are flagged.
- [ ] Execution schedules match each level's speed and stability.
- [ ] Contract or requirement changes trigger reviews of related tests.

## Conclusion

Choosing unit, integration, or contract test scope must start from individual conditions within requirements. Unit tests prove logic within a unit; integration tests prove real components collaborate across databases, adapters, queues, or infrastructure; contract tests prove consumers and providers share committed structures and semantics. Each level carries its own evidence boundaries.

Identify where rules are enforced, which boundaries are observable, and which failure modes must be detected. One feature may require multiple levels, yet every test must serve a clear role without redundant assertions. A Requirement–Condition–Test–Evidence matrix shows the team which conditions are proven, where evidence lives, and which risks remain open—enabling test suites to cover critical behavior at the right cost and diagnostic precision.
