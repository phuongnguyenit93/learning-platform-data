# Evaluating Assertion Depth Alongside Coverage Breadth

A test suite can execute many lines of code, endpoints, and scenarios yet still let defects slip through if its assertions are shallow. For instance, a test calls an order creation API, receives HTTP 200, and concludes success—while the order may be missing line items, hold a wrong total, lack a payment record, or emit confirmation events twice. Conversely, a test packed with detailed assertions covering only a single happy path fails to prove error branches, access controls, boundary values, or concurrency states are covered.

**Coverage breadth** indicates the scope of requirements, behaviors, data, branches, or risks touched by tests. **Assertion depth** indicates how thoroughly each test verifies outcomes: whether it checks the exact contract, final state, side effects, invariants, and negative guarantees or checks only a surface signal.

These two dimensions complement each other. A high-quality suite must touch critical risk areas while employing oracles strong enough to prove correct behavior. Within **VALIDATION_TESTING_TEST_DESIGN**, evaluating both breadth and depth turns requirements into test cases with clear inputs, expected results, and traceability.

## 1. Distinguishing coverage breadth and assertion depth

Coverage typically answers "what has been exercised?". Assertion depth answers "what was verified about each thing exercised?".

| Evaluation dimension | Key question | Example |
|---|---|---|
| Coverage breadth | Which requirements, scenarios, branches, states, and data classes were reached? | Tests exist for order creation, cancellation, retry, out-of-stock, and unauthorized access |
| Assertion depth | Does each test verify the right outcomes and invariants? | Order creation test checks response, order record, total amount, ledger, and event |
| Traceability | Which requirements and risks does the test evidence link to? | Test ID links to Requirement ID, Risk ID, and execution result |
| Confidence | Does passing genuinely prove what needs proving? | Assertions catch an injected logic defect |

### 1.1. Example: broad coverage with shallow assertions

Suppose an order management API has scenarios:

- Valid order creation.
- Order creation when out of stock.
- Order cancellation.
- Retrying the same request.
- Updating status without permission.
- Updating an already shipped order.

The suite has six corresponding tests, yet all only verify the response status falls in 2xx or 4xx. The suite looks broad because six scenarios ran, yet fails to check:

- Whether the order was created exactly once.
- Whether inventory was deducted accurately.
- Whether rejected orders left partial data behind.
- Whether retries created duplicate payments or events.
- Whether unauthorized callers altered data.
- Whether shipped orders kept their state on rejected requests.

Breadth may be solid while depth remains weak.

### 1.2. Deep assertions with narrow coverage

One order creation test may verify in great detail:

- HTTP status.
- Response body.
- Order ID.
- Each line item.
- Subtotal and fees.
- Order status.
- Inventory ledger.
- Payment record.
- Event outbox.
- Audit record.

This is strong assertion depth for one scenario. Yet with this test alone, the suite leaves out-of-stock, retry, authorization, cancellation, and invalid state updates uncovered.

### 1.3. The goal is balancing by risk

Not every test needs dozens of assertions. Appropriate depth depends on:

- Consequence if behavior is wrong.
- The contract the test verifies.
- Number of components and side effects involved.
- Observability of state.
- Test level.
- Cost and stability of assertions.

A unit test for a string normalization helper may only check the return value. A payment integration test may need to check response, transaction, ledger, and idempotency. Judge depth by test objective, not raw assertion count.

## 2. Coverage has multiple types and denominators

The word "coverage" is used for many distinct measurements. State clearly which type, scope, and denominator are used.

| Coverage type | Measures | Limitation |
|---|---|---|
| Requirement coverage | Requirements with at least one linked test | Does not say assertions are strong enough |
| Risk coverage | Risks with testing measures | Does not prove risk is sufficiently reduced |
| Scenario coverage | Business scenarios tested | Can miss boundary data or internal branches |
| Data coverage | Data partitions, boundaries, and combinations exercised | Does not prove all processing paths work |
| State coverage | States and transitions checked | Does not necessarily cover all transition sequences |
| Branch coverage | Conditional branches executed | Does not prove branch outcomes were asserted right |
| Condition coverage | Boolean conditions took both true and false | Does not necessarily cover all condition interactions |
| Statement/line coverage | Code lines executed | Executed lines may lack useful assertions |
| API/contract coverage | Endpoints, operations, or contracts tested | Does not prove all underlying business rules |
| Mutation score | Proportion of mutants caught by tests | Depends on selected mutation operators and mutants |

### 2.1. Code coverage is not synonymous with behavioral coverage

A line of code can execute without tests checking its effect. Example:

~~~python
def apply_discount(total, percent):
    discounted = total - total * percent / 100
    return discounted
~~~

A test calling the function and checking only that the result is not `None` achieves statement coverage without verifying discount accuracy. Changing `-` to `+` would still pass.

Code coverage helps spot unexecuted code, yet is insufficient to prove correct behavior. Combine it with assertion reviews, requirement traceability, and risk checks.

### 2.2. Denominators must be explicit

Requirement coverage can be computed as:

\[
\text{Requirement coverage} =
\frac{\text{Requirements with linked tests}}
{\text{Total requirements in scope}}
\times 100\%
\]

Yet if a requirement only has a test checking HTTP 200, it still counts as "having a test" under that simple formula. Therefore distinguish:

- Requirements linked to tests.
- Requirements with executed tests.
- Requirements with sufficient assertion evidence.
- Requirements whose residual risk was reviewed.

Do not fold all of these into one percentage without stating definitions.

### 2.3. Coverage is not a test count leaderboard

A hundred tests can repeat the same happy path with slightly different inputs. Ten tests designed using requirements, decision tables, boundaries, state transitions, and risks can cover far more behavior.

During reviews, ask what new behavioral region or evidence each test adds. If two tests share inputs, paths, and oracles, evaluate whether they truly add coverage.

## 3. What is assertion depth?

An assertion is a check a test uses to verify actual outcomes against expected results. Assertion depth is the completeness and meaningfulness of those checks relative to the test objective.

Assertion layers can include:

1. **Completion signal:** operation finishes or returns a response.
2. **Contract:** status, schema, headers, and response structure match.
3. **Business values:** fields and calculations hold accurate values.
4. **Persisted state:** data commits properly or avoids unintended edits.
5. **Side effects:** events, ledgers, notifications, or external calls fire accurately.
6. **Invariants:** rules that must always hold after the operation.
7. **Negative guarantees:** prohibited outcomes did not happen.
8. **Traceability:** evidence sufficient to link outcomes to requirements and risks.

Not every test needs every layer. Pick the layers needed to prove the objective without creating redundant, brittle, or implementation-coupled assertions.

### 3.1. Assertions checking surface signals

Example:

~~~javascript
const response = await createOrder(payload);
expect(response.status).toBe(200);
~~~

This proves the endpoint returned status 200. It does not prove the order persisted properly or avoided duplicate side effects.

### 3.2. Assertions checking contracts

~~~javascript
expect(response.status).toBe(201);
expect(response.body).toMatchObject({
  status: "PENDING",
  currency: "VND"
});
expect(response.body.orderId).toBeTruthy();
~~~

The test now checks contract structure and key fields. However, if requirements include totals and inventory, matching assertions are still needed.

### 3.3. Assertions checking business state

~~~javascript
const order = await orderRepository.findById(response.body.orderId);

expect(order.status).toBe("PENDING");
expect(order.totalAmount).toBe(375000);
expect(order.items).toHaveLength(2);
expect(order.items[0].quantity).toBe(2);
~~~

These assertions inspect persisted data. Retrieve state from authoritative storage and avoid reading via the exact same code path that might harbor the defect being tested.

### 3.4. Assertions checking side effects and invariants

~~~javascript
expect(await inventoryLedger.totalReserved("SKU-01")).toBe(2);
expect(await outbox.countByOperationId(operationId)).toBe(1);
expect(await orders.countByOperationId(operationId)).toBe(1);
~~~

These assertions check reservations, event outbox records, and uniqueness per operation ID. They are valuable when protecting cross-component effects.

## 4. Designing oracles before writing assertions

An oracle is the basis for deciding whether actual outcomes are right or wrong. Assertions are only as strong as the oracle reflecting requirements.

Before writing a test, define:

- Input conditions and initial state.
- Action performed.
- Expected response or output.
- Which state must change.
- Which state must remain unchanged.
- Which side effects must occur.
- Which side effects must not occur.
- Which invariants must hold afterward.
- When and from which source to observe.

### 4.1. Oracles from multiple sources

One workflow may need multiple evidence sources:

| Source | Can prove |
|---|---|
| API response | Synchronous contract and outcome |
| Database | Committed state |
| Ledger | Financial or quantity effects |
| Event outbox/broker | Events generated or emitted per contract |
| Audit log | Actor, timestamp, and changes |
| Cache | Cache state per consistency policy |
| External provider sandbox | External integration results |
| Metrics/traces | Timing, call counts, and execution paths |

Direct database queries are not needed for every test. APIs or events suffice when they represent public contracts. Yet for major data risks, choose a reliable independent source for verification.

### 4.2. Avoid oracles checking the implementation itself

If a test invokes the same calculation function to compute both expected and actual values, a shared bug makes both wrong while the test passes.

Bad example:

~~~javascript
const expected = calculateTotal(input);
const actual = await checkout(input);
expect(actual.total).toBe(expected);
~~~

If `calculateTotal` is the function under test, `expected` is not independent. Use precomputed examples, reviewed decision tables, or an independent reference model.

### 4.3. Expected results must be concrete

"Order created successfully" is insufficient when requirements span multiple fields and side effects. Make it concrete:

- One order exists with the operation ID.
- Status is `PENDING`.
- Exactly two line items exist.
- Total amount is 375,000 VND.
- Inventory is reserved by quantity.
- One `OrderCreated` event is recorded.
- No payment capture occurs while unpaid.

Granularity depends on the test objective. Every assertion needs justification from a contract or risk.

## 5. Assertion depth by test objective

More assertions are not always better. Tune depth to scope and test level.

| Test type | Assertions typically needed |
|---|---|
| Unit for pure function | Return values, exceptions, and relevant boundaries |
| Unit for state machine | New state, emitted events, and forbidden transitions |
| API contract | Status, schema, headers, error bodies, and semantics |
| Database integration | Commit/rollback, records, constraints, and invariants |
| Concurrency | Per-operation responses, final state, ledger, and uniqueness |
| E2E workflow | User goal, final state, and core side effects |
| Performance | Percentiles, throughput, error rates, queues, and resource budgets |
| Security | Allowed actions, denied actions, and zero data leakage |

### 5.1. Do not assert non-contract details

Assertions can go deep in the wrong direction when checking:

- Private method call orders without business meaning.
- Internal variable names or volatile structures.
- Exact log strings outside contracts.
- SQL query counts instead of data outcomes.
- Layout details unrelated to requirements.

Such assertions break during valid refactoring. Good assertions verify observable behavior at appropriate boundaries.

### 5.2. One test can use multiple independent oracles

For a payment operation, check:

- Client response.
- System payment state.
- Ledger debit/credit.
- Idempotency record.
- Emitted events.

Independent oracles catch cases where responses succeed yet data failed to commit, or data committed while events duplicated.

## 6. Positive and negative assertions

Positive assertions check what must happen. Negative assertions check what must not happen.

Examples:

- Positive: authorized user viewing an invoice receives the right invoice.
- Negative: unauthorized user receives no invoice data.
- Positive: valid order creates reservation.
- Negative: rejected order creates no reservation or payment.

Negative assertions are especially vital for authorization, transaction rollback, retries, and concurrency.

### 6.1. Zero data leakage

Checking status 403 alone fails if sensitive data still leaks in the body. Verify:

- Status and error contract are accurate.
- Prohibited data fields are absent.
- No data modifications occurred.
- No side effects fired.
- Audit records denial if policy requires.

### 6.2. Zero side effects after failure

A rejected operation can still leave side effects behind when transaction boundaries are flawed.

Example out-of-stock order placement:

- API returns insufficient stock error.
- No order exists in confirmed status.
- No new reservation exists.
- No payment capture occurred.
- No `OrderConfirmed` event fired.

Negative assertions must pinpoint exactly which side effects are prohibited. A rejection event or audit failure entry may still be permitted.

### 6.3. Distinguishing absence from eventual consistency

When events process asynchronously, asserting immediately that a record does not exist can cause false failures. Understand the consistency model and wait for conditions properly.

For instance, if contracts guarantee event processing within 5 seconds, poll for final state within that window. On expiration, log a timeout with evidence. Avoid fixed sleeps that assume every system settled.

## 7. Assertion depth across result categories

### 7.1. Checking responses

Verify:

- Status code.
- Content type.
- Schema.
- Required fields.
- Data types.
- Error codes and messages per contract.
- Meaningful headers such as `ETag`, `Location`, or correlation IDs.
- Absence of out-of-scope sensitive fields.

Do not check status alone when the response body is part of the contract.

### 7.2. Checking persisted state

For committed data, check:

- Record existence or non-existence.
- Key fields.
- Relations and foreign keys.
- Versions.
- Unique keys.
- Data aggregations.
- Transaction boundaries.

Asserting every column is unnecessary. Focus on fields meaningful to requirements and risks.

### 7.3. Checking side effects

Side effects can include:

- Events.
- Notifications.
- Ledger entries.
- Payment provider requests.
- Reservations.
- Audit records.
- Cache invalidations.
- Created files or objects.

Tests must distinguish "created", "sent", "processed by consumer", and "confirmed". These states can occur at different times.

### 7.4. Checking invariants

An invariant is a condition that must hold after an operation or across the full lifecycle:

- Total debits never exceed limits.
- Quantities are non-negative.
- One operation ID produces at most one order.
- Users never read another tenant's data.
- Confirmed seats never exceed capacity.
- Versions never move backward.
- Two valid owners never hold the same lease simultaneously.

Invariants are often more valuable than single-field assertions because they safeguard system-wide rules.

## 8. Example: shallow vs. deep assertions in order creation

Suppose the requirement states:

> When a customer creates a valid order, the system creates one `PENDING` order, reserves accurate stock, computes accurate totals, and writes one `OrderCreated` event. Retrying the same operation ID creates no extra order or reservation.

### 8.1. Shallow test

~~~javascript
const response = await createOrder(payload);
expect(response.status).toBe(201);
~~~

This proves the endpoint returned 201. If the system created two orders or deducted inventory wrongly while returning 201, the test misses it.

### 8.2. Objective-aligned deep test

~~~javascript
const response = await createOrder(payload);

expect(response.status).toBe(201);
expect(response.body.status).toBe("PENDING");
expect(response.body.totalAmount).toBe(375000);

const orders = await orderRepository.findByOperationId(operationId);
expect(orders).toHaveLength(1);
expect(orders[0].items).toHaveLength(2);

const reserved = await inventoryLedger.totalReserved("SKU-01");
expect(reserved).toBe(2);

const events = await outbox.findByOperationId(operationId);
expect(events.filter(event => event.type === "OrderCreated")).toHaveLength(1);
~~~

These assertions inspect response, data, reservation, and event. Adjust per actual transaction and consistency contracts.

### 8.3. Retry test

~~~javascript
const first = await createOrder(payload, { idempotencyKey });
const retry = await createOrder(payload, { idempotencyKey });

expect(retry.status).toBe(first.status);
expect(retry.body.orderId).toBe(first.body.orderId);
expect(await orderRepository.countByOperationId(operationId)).toBe(1);
expect(await inventoryLedger.countByOperationId(operationId)).toBe(1);
expect(await outbox.countByOperationId(operationId)).toBe(1);
~~~

This test verifies retry on the same logical operation. If the contract returns a different response on initial vs. retry calls, follow the contract; what matters is avoiding duplicate business effects.

## 9. Coverage matrix and assertion matrix

A coverage matrix visualizes breadth. An assertion matrix visualizes depth. Both can work together.

### 9.1. Scenario coverage matrix

| Scenario | Happy path | Validation | Permission | Retry | Concurrency | Recovery |
|---|---:|---:|---:|---:|---:|---:|
| Create order | Yes | Yes | Yes | Yes | Yes | Yes |
| Cancel order | Yes | Yes | Yes | Yes | Yes | Yes |
| Payment | Yes | Yes | Yes | Yes | Yes | Yes |

A "Yes" cell means only that tests are linked for that scope. Read the assertion matrix to see how deeply those tests verify outcomes.

### 9.2. Assertion matrix for a scenario

| Oracle | Successful order creation | Out of stock | Retry with same key |
|---|---|---|---|
| Response contract | 201, PENDING | Error insufficient stock | Response per idempotency contract |
| Order record | Exactly one record | No confirmed order | Still one record |
| Inventory | Reserve exact quantity | Never over-reserve | No second reservation |
| Payment | Uncaptured if unpaid | No capture | No duplicate capture |
| Event | One `OrderCreated` | No `OrderConfirmed` | No duplicate emission |
| Audit | Correct actor and operation | Log rejection if required | May log retry per policy |
| Invariant | Quantities and total accurate | Non-negative, no oversell | Unique operation |

This matrix helps reviewers check whether tests hit required oracles or stop at responses.

## 10. Assertion depth by risk

Not every risk warrants the same assertion level. Categorize by consequence and likelihood.

| Risk level | Example | Depth usually needed |
|---|---|---|
| Very high | Payments, authorization, data loss | Response, persisted state, side effects, negative guarantees, and invariants |
| High | Reservations, inventory, core workflows | State, ledger, concurrency, and related side effects |
| Medium | Search, filtering, settings | Contract, return values, pagination, and needed states |
| Low | Low-impact content | Verify changed part and matching criteria |

This is a prioritization guide. Even a low-risk test may need deep assertions if the action triggers multiple side effects or guards a critical contract.

### 10.1. Risk-based assertion selection

For each risk, record:

- Failure mode.
- Impact.
- Trigger condition.
- Behavior to protect.
- Oracles to observe.
- Related side effects.
- What must not happen.

Example risk "tenant A user views tenant B invoice":

- Failure mode: API bypasses tenant scope.
- Impact: data leak.
- Condition: tenant A token requests invoice ID owned by tenant B.
- Expected: 403 or 404 per contract.
- Negative assertion: body contains no invoice data; no access success audit; no side effects.
- Oracle: response, database read audit, or access logs per policy.

## 11. Assertions for negative paths and rollbacks

Negative paths often need deep assertions because returning an error does not prove state stayed intact.

Order creation transaction example:

1. Create order header.
2. Write order items.
3. Reserve inventory.
4. A final validation step fails.

If the transaction is non-atomic, the API may return an error while leaving orphaned order headers or reservations behind.

Tests must verify:

- Proper error response.
- No order in confirmed state.
- No active reservation.
- No payment capture.
- No success event emitted.
- Audit or failure events match contract only.

### 11.1. Comparing before and after state

Snapshot meaningful values:

~~~text
Before:
  order_count(operation_id) = 0
  reserved_quantity(SKU-01) = 5
  payment_capture_count(operation_id) = 0

Action:
  Create order, fail during final validation

After:
  order_count(operation_id) = 0
  reserved_quantity(SKU-01) = 5
  payment_capture_count(operation_id) = 0
~~~

Snapshotting the entire database is unnecessary. Focus on states tied to invariants and risks.

## 12. Assertions for access control and security

An authorization test must not check status alone. Verify zero unauthorized data or side effects.

Cases:

- User with read access.
- User without read access.
- User authorized in own tenant.
- User attempting cross-tenant access.
- Role changed during an active session.
- Expired or revoked token.
- Permission scoped to a specific resource.

### 12.1. Sample test case

| Field | Content |
|---|---|
| Test ID | TC-AUTH-DEPTH-001 |
| Requirement | REQ-TENANT-ISOLATION-01 |
| Preconditions | User A in tenant A; invoice I-02 in tenant B |
| Input | Valid token of user A, read request for invoice I-02 |
| Expected response | 403 or 404 per contract |
| Negative assertion | Does not return invoice number, amount, or customer data |
| State assertion | No modified data; no access success record |
| Oracle | Response, audit/security event, and inspected data |

Avoid printing full sensitive responses into test logs when verifying absence. Evidence must obey data protection policies.

## 13. Assertions for state transitions

For state machines, coverage spans states and transitions. Assertion depth checks new state, events, and forbidden transitions.

Order example:

~~~text
PENDING -> CONFIRMED -> SHIPPED -> DELIVERED
    |
    +----> CANCELLED
~~~

Tests must verify:

- Valid transition reaches the right target state.
- Invalid transition is rejected.
- Prior state stays intact when transition fails.
- Events emit exactly once.
- Audits record actor and before/after state.
- State-specific side effects run properly.

### 13.1. Valid transition test

| Field | Content |
|---|---|
| Test ID | TC-STATE-DEPTH-002 |
| Initial state | CONFIRMED |
| Action | Mark as SHIPPED |
| Expected state | SHIPPED |
| Response | Success per contract |
| Event | One `OrderShipped` |
| Audit | Accurate before/after state and actor |

### 13.2. Invalid transition test

| Field | Content |
|---|---|
| Test ID | TC-STATE-DEPTH-003 |
| Initial state | DELIVERED |
| Action | Mark as PENDING |
| Expected | Conflict or validation error per contract |
| Negative assertion | State remains DELIVERED; no `OrderPending` emitted |
| Oracle | Response, order state, and event log |

## 14. Assertions for concurrency

Concurrency tests must verify individual operation results and the final state of shared resources.

For example, inventory has 10 units and two concurrent requests order 6 and 5:

- Total confirmed reservations must not exceed 10.
- One request may succeed while the other gets conflict or out-of-stock.
- If both are accepted under another policy, the ledger must reflect it accurately.
- No duplicate side effects occur.
- Retries do not modify total reservations a second time.

Asserting only HTTP 200 on both responses would miss oversells or lost updates.

### 14.1. Invariant-based oracles

~~~text
available >= 0
reserved <= on_hand
sum(accepted_order_quantity) == sum(committed_reservations)
one active reservation per operation item
~~~

Adjust expressions to match the actual inventory model, including backorders, reservation expirations, and cancellations.

## 15. Evaluating assertions via mutation testing

Mutation testing introduces small code changes to check whether tests detect discrepancies. A mutant may swap an operator, remove a condition, shift a threshold, or drop a side effect.

Discount logic example:

~~~python
def final_price(price, discount_percent):
    return price - price * discount_percent / 100
~~~

Possible mutants:

- Replace minus with plus.
- Remove division by 100.
- Use `discount_percent + 1`.
- Return original price.

If tests still pass against a mutant, assertions may not be sensitive enough to that fault.

### 15.1. Mutation score

Common calculation:

\[
\text{Mutation score} =
\frac{\text{Killed mutants}}
{\text{Total evaluable mutants}}
\times 100\%
\]

A mutant is killed when tests detect differing results and fail. Surviving mutants can expose weak assertions, though they can also be behaviorally equivalent or unreached by inputs.

### 15.2. Classifying surviving mutants

- **Unreached:** tests never traverse the mutated code.
- **Reached but not infected:** code runs yet state does not diverge.
- **Infected but not propagated:** state diverges yet observed output is unaffected.
- **Propagated but not detected:** output differs yet assertions miss it.
- **Equivalent mutant:** code changes without altering observable behavior within the relevant domain.

Classification clarifies whether to broaden coverage or deepen assertions.

### 15.3. Mutation testing is not the sole goal

A high mutation score does not prove full requirement coverage. Mutants reflect only the generated transformations and can overlook design flaws, integration issues, or unmodeled requirements.

Use mutation testing as a gauge of assertion sensitivity alongside requirement, scenario, risk, and data reviews.

## 16. Distinguishing strong vs. brittle assertions

Strong assertions verify important behaviors and catch real defects. Brittle assertions fail on valid changes or non-contractual details.

| Assertion | Evaluation |
|---|---|
| HTTP status matches API contract | Usually valuable |
| Total equals independent expected value | High value |
| Private method called exactly 3 times | Useful only if call count is a contract |
| Log message matches character-for-character | Brittle unless message is a contract |
| No payment capture on validation failure | Protects key invariant |
| Pixel-exact screenshot match | Brittle across fonts, timestamps, and dynamic layouts |
| Version increments per rule | Valuable if versioning is part of contract |
| SQL query matches exact string | Usually implementation-coupled |

### 16.1. Overly broad assertions

Checking that a response body contains a generic string like `"success"` can pass even when key fields are wrong. Check key fields and data types per contract.

### 16.2. Overly tight assertions

Comparing an entire serialized JSON string when field ordering carries no meaning creates false failures. Compare structure and meaningful values, ignoring volatile metadata where the contract allows.

### 16.3. Time-dependent assertions

Avoid comparing timestamps down to the millisecond when contracts specify only a window. Use fake clocks or interval assertions to verify exact semantics.

## 17. Assertions by test level

Appropriate depth also depends on the test level.

### 17.1. Unit tests

Focus on:

- Outputs and exceptions.
- Boundaries and equivalence classes.
- Object state changes.
- Function or domain model invariants.

No real database queries are needed when testing pure rules.

### 17.2. API tests

Focus on:

- Status and schema.
- Authorization.
- Validation.
- Error contracts.
- Response semantics.
- Selected persisted states or events if required by API contracts.

### 17.3. Integration tests

Focus on:

- Transactions and constraints.
- Database, queue, and cache interactions.
- Retries and idempotency.
- Side effects.
- Cross-component consistency.

### 17.4. End-to-end tests

Focus on:

- User goals.
- Workflow outcomes.
- Critical final states.
- Core side effects.
- Selected negative guarantees.

Avoid cramming every internal assertion into E2E tests. When they fail, gather enough evidence to localize causes without coupling tightly to implementation.

## 18. Measuring coverage and assertion quality

A useful dashboard separates metrics rather than inventing an unexplained composite ratio.

| Metric | Question answered |
|---|---|
| Requirement coverage | How many requirements have linked tests? |
| Risk coverage | How many major risks have tests and evidence? |
| Scenario coverage | How many scenarios executed? |
| Branch/condition coverage | Which code paths executed? |
| Assertion review coverage | How many tests had oracle and assertion reviews? |
| Mutation score | Do tests catch small logic changes? |
| Flaky rate | Are results stable? |
| Defect detection | Do tests catch real bugs? |
| Escaped defects | Which bugs slipped past test layers? |

### 18.1. Checklist for evaluating depth

Review each test with these questions:

1. Do assertions verify expected results per requirements?
2. Is the oracle independent and reliable?
3. Are necessary final states verified?
4. Are relevant side effects verified?
5. Are prohibited outcomes checked?
6. Are invariants verified?
7. Are assertions brittle or tied to implementation?
8. When failing, is evidence sufficient to investigate?

You can classify depth as:

- Sufficient depth: assertions prove main objective and risk.
- Partial depth: missing important oracles or invariants.
- Shallow depth: checks surface signals only.
- Inappropriate: checks wrong contract or creates false confidence.

Do not merely count assertions. One compound assertion can verify multiple invariants; ten duplicate assertions may still miss defects.

## 19. Traceability between requirements, tests, and assertions

Traceability shows which rule each assertion protects and which test provides evidence.

Link model:

~~~text
Requirement
   |
   v
Risk / Failure mode
   |
   v
Scenario / Test case
   |
   v
Assertion / Oracle
   |
   v
Execution evidence
   |
   v
Result / Finding
~~~

### 19.1. One requirement may need multiple tests

Requirement "no duplicate transactions on retry" may require:

- Sequential retry with same key.
- Concurrent retry.
- Retry after timeout when first outcome is unknown.
- Same key with different payload.
- Expired key per retention policy.
- Retry after worker crash.

Each test covers a different failure mode. Assertions can check order counts, payment counts, ledgers, responses, and events per scenario.

### 19.2. One test can support multiple requirements

An end-to-end test may check order creation, pricing, and authorization. Yet traceability must pinpoint which assertion maps to which requirement. Linking an entire test to many requirements without specifying evidence makes coverage analysis inaccurate.

### 19.3. Tracing down to assertions

Example:

| Requirement | Risk | Test ID | Assertion ID | Evidence |
|---|---|---|---|---|
| REQ-ORDER-01 | Order created missing data | TC-ORDER-001 | AS-01 | Order state |
| REQ-PRICE-02 | Wrong order total | TC-ORDER-001 | AS-02 | Expected total |
| REQ-STOCK-03 | Reserve exceeds stock | TC-ORDER-001 | AS-03 | Inventory ledger |
| REQ-EVENT-04 | Duplicate event emitted | TC-ORDER-001 | AS-04 | Outbox count |

If an assertion is removed or altered, affected requirements and risks become immediately visible.

## 20. Prioritizing breadth vs. depth

When uncovering gaps, decide whether to add scenarios or deepen assertions in existing tests.

| Sign | Improvement direction |
|---|---|
| Key requirement lacks tests | Increase breadth |
| Happy path exists yet negative paths missing | Increase breadth |
| Many tests check status only | Increase depth |
| Tests pass despite wrong persisted data | Increase depth and improve oracle |
| Code branches never executed | Increase breadth in branch/data paths |
| Mutant survives because no input triggers it | Increase breadth or data coverage |
| Mutant survives because wrong output is unasserted | Increase depth |
| Many assertions lack requirement trace | Improve traceability and drop purposeless assertions |
| E2E failures hard to diagnose | Split levels, increase evidence, cut implementation-coupled assertions |

### 20.1. Decision workflow

1. Identify unprotected failure mode or requirement.
2. Check whether existing tests actually traverse that condition.
3. If not traversed, add scenarios or data.
4. If traversed yet deviations go undetected, improve oracle/assertions.
5. If assertions check the wrong contract, fix expected results.
6. Re-run tests and review traceability.

Do not add tests solely to raise coverage percentages without knowing which gap is closed.

## 21. Example: evaluating breadth and depth for payments

Requirement:

> Upon successful payment, the system records exactly one payment for the order, updates order state, and writes the ledger. If the provider times out with an unknown outcome, retries must not create a second charge.

### 21.1. Required breadth

- Payment succeeds.
- Provider declines.
- Provider times out before processing.
- Provider succeeds yet response drops.
- Retry with same idempotency key.
- Concurrent retries.
- Late or duplicate callbacks.
- Order cancelled while payment is processing.

### 21.2. Depth for success scenario

- Response reports right status.
- Payment record holds provider reference.
- Order transitions to paid state.
- Ledger records accurate debit/credit.
- One `PaymentSucceeded` event recorded.
- Audit links actor and operation ID.

### 21.3. Depth for unknown-outcome timeout

- Client receives pending or unknown status per contract.
- No second charge created on retry.
- System queries provider by operation reference.
- Payment state reconciled.
- Ledger records no duplicates.
- Order does not enter an invalid state.
- Success event fires only upon confirmed success.

### 21.4. Summary matrix

| Scenario | Response | Payment state | Ledger | Event | No duplicate |
|---|---|---|---|---|---|
| Success | Success | Captured | One valid entry | One event | Yes |
| Declined | Declined | Failed | No debit | No success event | Yes |
| Timeout unknown | Pending/unknown | Pending/reconcile | No second debit | No success event yet | Yes |
| Retry same key | Per contract | One payment | One transaction | No duplicate emission | Yes |
| Duplicate callback | ACK or no-op | No wrong change | No duplicate entry | No duplicate emission | Yes |

## 22. Example: evaluating breadth and depth for authorization

Requirement:

> Users may read only resources belonging to their own tenant and only when holding the matching read permission.

Breadth:

- Role with permission and matching tenant.
- Role without permission and matching tenant.
- Role with permission yet different tenant.
- Role without permission and different tenant.
- Non-existent resource.
- Expired token.
- Revoked permission.

Depth for rejected cases:

- Status matches contract.
- Body contains no resource data.
- No sensitive data in headers or metadata.
- Zero mutations or side effects.
- Audit/security events reflect denial per policy.
- Request does not reveal resource existence if contract requires concealment.

A single 403 test provides inadequate breadth and depth.

## 23. Common mistakes

- **Equating code coverage with behavioral coverage:** code runs yet outcomes go unverified.
- **Counting tests instead of measuring scope:** many tests can duplicate the same scenario.
- **Checking HTTP status only:** ignores data, side effects, and invariants.
- **Asserting response only:** misses wrong persisted state when commits are required.
- **Asserting every field:** creates brittle, high-maintenance tests.
- **Omitting negative assertions:** misses forbidden side effects or data leaks.
- **Computing expected values with the implementation under test:** same defect corrupts both expected and actual.
- **Ignoring eventual consistency:** checking too early causes false failures.
- **Not checking rollbacks:** API returns error while partial data lingers.
- **Ignoring surviving mutants:** assertions may lack sensitivity to logic bugs.
- **Running happy path only:** misses error, permission, retry, and boundary states.
- **Not tracing down to assertions:** unclear which requirement is proven.
- **Adding purposeless assertions:** assertion count rises without improving quality.
- **Ignoring risk:** spending equal effort on vastly different risk levels.

## 24. Breadth and depth review checklist

| Category | Question |
|---|---|
| Requirement | Do in-scope requirements have linked tests? |
| Risk | Do major failure modes have dedicated scenarios? |
| Scenario | Are needed happy paths, negative paths, retries, and recoveries present? |
| Data | Are equivalence partitions, boundaries, and key combinations included? |
| State | Are valid and invalid states and transitions present? |
| Code coverage | Were critical branches executed? |
| Oracle | Are expected results independent and reliable? |
| Response | Are contract, schema, and error semantics checked? |
| Persisted state | Is post-operation data accurate? |
| Side effects | Are events, ledgers, notifications, and provider calls right? |
| Negative guarantees | Are prohibited outcomes asserted? |
| Invariants | Are system-level rules verified? |
| Mutation | Do surviving mutants expose breadth or depth gaps? |
| Stability | Do assertions avoid unnecessary implementation coupling? |
| Traceability | Are requirements, risks, tests, and assertions linked? |
| Evidence | On failure, is information sufficient to investigate? |

## 25. Practical workflow

When evaluating assertion depth alongside coverage breadth:

1. List in-scope requirements and risks.
2. Decompose each requirement into scenarios, states, data classes, and failure modes.
3. Determine needed breadth by risk rather than test count.
4. Write independent expected results and oracles per scenario.
5. Select needed assertion layers: response, state, side effects, invariants, and negative guarantees.
6. Check whether assertions follow contracts or couple to implementation.
7. Link assertions to concrete requirements and risks.
8. Review whether tests actually traverse the target conditions.
9. Use mutation or fault injection where suitable to assess assertion sensitivity.
10. Classify gaps: missing scenario, missing data, missing oracle, or shallow assertions.
11. Prioritize improvements by failure consequence and likelihood.
12. Re-run tests, inspect evidence, and update traceability.
13. Track requirement coverage, risk coverage, code coverage, mutation score, and flaky rate separately.

Coverage breadth reveals which behavioral regions a test suite touches; assertion depth reveals whether evidence in each region is strong enough to catch deviations. A trustworthy suite needs both: selecting the right scenarios by requirement and risk, then checking the right contracts, states, side effects, invariants, and negative guarantees. When traceability extends to critical assertions, the team can explain exactly which test guards which rule, whether gaps lie in breadth or depth, and where to improve.
