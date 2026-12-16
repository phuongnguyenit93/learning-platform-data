# Assertions Clear Enough to Pinpoint Wrong Behavior on Failure

> **Chapter:** Assertions and Observation  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds software testing foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types; test case design, data and environment preparation, choosing manual or automated testing, defect logging, and evaluating risk-based coverage.

## 1. Why Must an Assertion Clearly State What Went Wrong?

A seat-reservation test calls an API and receives HTTP 409. The test is marked PASS because the author only checked that the response is not 200. Yet a 409 response could stem from an authentication failure, a nonexistent seat, or an unrelated conflict. The test has not proven the intended business behavior: a seat held by another customer must be rejected per contract, and the original hold must remain intact.

Another example: a payment test checks that `response.success` is `true`. That assertion passes, yet the system might create two payment records or issue two tickets when a callback arrives twice.

An **assertion** is a condition checked to decide whether an observed outcome meets expectations. A good assertion expresses a meaningful rule, compares the actual result against the expected result, and—when it fails—provides enough information for readers to understand what went wrong.

A test needs more than a PASS/FAIL label. When it fails, the team needs to know:
- Which behavior or invariant was violated?
- What value was expected and what value was actually observed?
- Which conditions, data, and execution produced the failure?
- At which step did the failure occur, and what evidence exists?
- Might this be a product defect, a test bug, or an environment issue?

Vague assertions reduce a test's value even when the test runs. Overly weak assertions produce false positives; assertions coupled too tightly to implementation details produce false negatives even when the product meets requirements.

### Learning Objectives

After this lesson, learners will be able to:
- Distinguish observation, expected result, test oracle, and assertion.
- Write assertions tied to specific requirements, rules, or invariants.
- Choose appropriate comparisons for values, collections, states, errors, and side effects.
- Craft failure messages with expected, actual, and useful context.
- Avoid assertions that only check truthiness, generic status codes, or non-contract internal details.
- Verify asynchronous workflows, time, numbers, and results with tolerances.
- Structure assertions to isolate failures while preserving overarching invariants.
- Assess assertion quality by defect-detection capability and diagnosability.

## 2. Distinguishing Observation, Expected Result, Oracle, and Assertion

These concepts relate closely while serving distinct roles.

| Concept | Meaning | Example |
|---|---|---|
| **Observation** | Actual data/behavior gathered during test execution. | API returns HTTP 409; body contains error code `SEAT_UNAVAILABLE`. |
| **Expected result** | Desired outcome per requirements or test basis. | No new hold is created when the seat already has an active hold. |
| **Test oracle** | Basis or mechanism deciding whether an observation is right. | API contract, acceptance criteria, and the one-active-hold-per-seat invariant. |
| **Assertion** | Concrete condition used to compare/check. | `response.status === 409`; `activeHolds.length === 1`. |
| **Failure message** | Information displayed when an assertion fails. | `Expected one active hold for A12, received two; run RUN-042.` |

An observation does not explain on its own whether it is right or wrong. The same HTTP 409 can be right when a seat is already held, yet wrong when a customer requests an `AVAILABLE` seat.

Oracles must have trustworthy sources. Do not derive expected results from the current implementation's output, or tests may repeat the same faulty assumptions.

## 3. Start from the Behavior to Prove

Before writing assertions, express the rule as a sentence with a subject, condition, and outcome.

Examples:
- When seat `A12` has an active hold, customer `H2` must not create a second hold.
- When a payment callback with the same event ID arrives twice, the system must not create a second payment or ticket.
- When a user is neither the order owner nor authorized support staff, the API must not return order details.
- When ticket quantity exceeds the limit, the request is rejected and no order is created.

Then identify suitable observations:
- Response/API.
- UI or message.
- Persisted data state.
- Event/message.
- Side effects in dependent systems.
- Logs/audits or metrics if required.

### 3.1. Turning a Rule into Assertions

Rule: "A seat cannot have two active holds simultaneously."

Assertions may include:
1. `H2`'s request is rejected per API contract.
2. `H1`'s hold remains active.
3. Exactly one active hold exists for show `S-101` and seat `A12`.
4. No order or payment is created for the rejected request.

Each assertion checks one facet of the same rule. Checking only the response can miss corrupted data; checking only the database can miss non-compliant responses.

### 3.2. Assertions Must Have a Test Basis

An assertion should answer: "Why is this value right?" Sources can include:
- Requirements/acceptance criteria.
- Business rules or policies.
- API/event contracts.
- Data invariants.
- Applicable quality standards.
- Approved timing, calculation, or access-control rules.

If no source exists to determine expected results, log a clarifying question. Do not invent expected results just so a test can run.

## 4. Assertions More Specific Than Checking "No Error"

Common weak assertions:
- `expect(response).toBeTruthy()`.
- `expect(result).not.toBeNull()`.
- `expect(status).toBeGreaterThan(0)`.
- "Screen renders normally."
- "No exception."
- "Data returned."

These check only a broad signal. A response can be truthy yet have the wrong status, wrong amount, or missing critical data.

### 4.1. Increasing Specificity

| Weak Assertion | More Meaningful Assertion |
|---|---|
| Response exists | HTTP status and error code match the case's contract. |
| An order exists | Order belongs to the expected customer, show, and status. |
| Total greater than 0 | Total equals ticket price, fees, and discounts per approved rules. |
| No exception | Operation completes within bounds, returns the right result, and causes no wrong side effects. |
| A ticket exists | Exactly one ticket links to the paid order and corresponding seat. |
| User cannot access | Request is rejected and response contains no sensitive order data. |

Longer assertions are not automatically better. Choose conditions sufficient to separate right behavior from wrong behavior without adding details outside the test basis.

## 5. Choosing the Right Comparison

Assertions must match data types and semantics. Using the wrong comparison produces wrong conclusions.

| Result Type | Typical Check | Notes |
|---|---|---|
| Boolean | Exact `true`/`false` | Message should state which condition failed. |
| Integer/ID | Equality | Do not turn IDs into approximate comparisons. |
| Money | Equality in minor units or decimal rules | Clarify currency and rounding. |
| Continuous measurement | Tolerance/range | Derive tolerances from requirements, not arbitrarily. |
| String | Exact/normalized/contains per contract | Do not ignore meaningful differences. |
| Collection | Size, membership, uniqueness, ordering | Check ordering only if contracted. |
| Object | Field/semantic equality | Avoid comparing unstable internal fields. |
| Timestamp | Range or before/after relations | Specify clock and timezone. |
| Error | Type/code/message/side effects | Do not merely check an exception occurred. |

### 5.1. Equality and Approximation

For monetary values, compare using decimals or currency minor units. For measurements or computed values with permitted error, use tolerances defined by requirements.

Examples:
- Expected latency: does not exceed 300 ms at the specified percentile and load.
- Expected distance: within approved measurement error.
- Expected amount: exactly 250,000 VND per rounding rules.

Do not use tolerance to mask business discrepancies. If money requires exactness to the minor unit, approximate assertions could allow under- or over-charging.

### 5.2. Collection Ordering

If an API returns a list whose order is not guaranteed by contract, do not assert by element index. Compare sets of IDs after normalization or check membership/uniqueness.

If order has business significance—such as chronological transaction priority—expected order must be stated explicitly and checked accurately.

## 6. Assertions with Helpful Failure Messages

When tests fail, frameworks typically print expected and actual values. Default messages alone may not reveal which business rule was being tested or which data triggered the failure.

### 6.1. Information to Include

A helpful failure message typically states:
- Test case ID or behavior name.
- Key condition.
- Expected result.
- Actual result.
- Relevant data/object IDs.
- Execution ID, build, or correlation ID if available.
- Failing field/path or checkpoint.

Example:

~~~text
TC-HOLD-014 — Reject a second active hold for the same seat
Expected: 1 active hold for show S-101 / seat A12
Actual:   2 active holds (HOLD-101, HOLD-102)
Customer requesting second hold: H2
Execution: RUN-042
Build: 2.8.1
~~~

This message immediately enables investigating the uniqueness rule and involved records.

### 6.2. Avoid Writing Only "Expected true, received false"

The message:
~~~text
Expected true, received false
~~~

does not tell you what `true` meant. Rewrite it as:
~~~text
Expected H2's hold request to be rejected because A12 has an active hold for H1.
Actual: request returned HELD with holdId HOLD-102.
~~~

Messages must be concise, accurate, and free of passwords, tokens, payment credentials, or unnecessary personal data.

### 6.3. Controlled Dynamic Assertion Messages

TypeScript example with Node.js strict `assert`:

~~~typescript
import assert from "node:assert/strict";

assert.equal(
  response.status,
  409,
  "TC-HOLD-014: expected HTTP 409 for an already-held seat; " +
  "received " + response.status +
  " for show=" + showId + ", seat=" + seatId + ", run=" + runId
);
~~~

When a framework already produces clean diffs, leverage those diffs and add brief context. Avoid overly long messages or dumping entire payloads that may contain secrets.

## 7. Assertions by Response and Contract

API tests commonly check multiple layers of a response:
- Status code.
- Content type/schema.
- Error code or success code.
- Required fields.
- Field values.
- Headers/version/correlation ID if required by contract.
- Side effects or final state.

### 7.1. Rejected Request Example

~~~typescript
expect(response.status).toBe(409);
expect(response.body.code).toBe("SEAT_UNAVAILABLE");
expect(response.body.seatId).toBe("A12");
expect(response.body).not.toHaveProperty("holdId");
~~~

These assertions make sense if the contract defines that status, code, and response shape. Do not assume every API must return 409 or echo `seatId`.

### 7.2. Avoid Assertions Coupled to Unstable Text

Do not check full error message strings when:
- Copy may be translated across locales.
- Wording can change without changing semantics.
- Messages embed dynamic timestamps or correlation IDs.

Usually check stable error codes and field paths; test display copy in dedicated UI/localization tests when that is the objective.

## 8. Assertions by State and Invariant

A response may look right while saved state is wrong. For stateful workflows, verify state transitions and invariants.

Examples:
- Hold transitions from `AVAILABLE` to `HELD`.
- Payment transitions from `PENDING` to `PAID`.
- Ticket is issued only after payment reaches success state.
- An order cannot have two successful payments for the same logical charge.

### 8.1. Checking Before and After

A state-transition test may state:
- Initial state.
- Action.
- Expected state.
- Prohibited states.
- Related side effects.

Example:
- Before: order `O-200` is `PENDING`, no ticket exists.
- Action: valid payment callback is processed.
- After: order is `PAID`, exactly one valid payment and one ticket exist.
- Prohibited: creating two tickets or marking `PAID` if amount/currency mismatch.

### 8.2. Invariant Assertions

An invariant is a condition that must always hold within a defined scope.

Examples:
- No two `ACTIVE` holds exist for the same show/seat.
- Order total equals the sum of components per rules.
- Every ticket references exactly one order.
- Users cannot read data outside their tenant.
- A successful payment cannot have an amount differing from the due amount.

Invariants are often more valuable than checking a single isolated field, provided you define the scope and observation timing. For example, asynchronous workflows may have valid intermediate states; do not enforce final-state invariants before the workflow completes.

## 9. Assertions for Side Effects and Interactions

One action can trigger side effects across multiple systems:
- Sending email.
- Emitting events.
- Calling a payment provider.
- Recording audit logs.
- Generating files or reports.
- Updating caches.

Assert only side effects relevant to the test objective or risk under examination.

### 9.1. Duplicate Callback Example

When the same event ID arrives twice, verify:
- Payment ledger contains only one logical transaction.
- Ticket service issues only one ticket.
- Callback response conforms to contract.
- Duplicate events cause no duplicate side effects.
- Audit/trace reflects idempotent event handling.

### 9.2. Avoid Over-Checking Internal Interactions

If a business test only needs to prove "a customer receives one ticket after successful payment," it is unnecessary to assert every internal function call in a fixed order. That couples tests to implementation.

However, if the goal is testing an integration contract—such as verifying the application sends the right amount and currency to the payment gateway—interaction assertions are appropriate.

## 10. Assertions for Errors and Negative Testing

A test checking invalid input or unauthorized actions must verify more than "an exception was thrown."

### 10.1. What to Check

- Error type/code per contract.
- Triggering field or condition.
- HTTP status or result type.
- No bad data persisted.
- No unauthorized side effects triggered.
- Previously valid data remains intact.
- No stack traces/secrets/internal details leaked.
- Subsequent valid requests continue working if required.

### 10.2. Rejecting Out-of-Range Ticket Quantity Example

~~~typescript
expect(response.status).toBe(400);
expect(response.body.code).toBe("INVALID_QUANTITY");
expect(response.body.field).toBe("quantity");

expect(await orderRepository.findByRequestId(requestId)).toBeUndefined();
expect(await ticketRepository.countByRequestId(requestId)).toBe(0);
~~~

These assertions check both the response and the absence of created orders/tickets. If the contract uses a different status or error code, match the real specification.

### 10.3. Checking Specific Exceptions

Do not write only:
~~~typescript
expect(() => parseQuantity("many")).toThrow();
~~~

If the parser must throw `ValidationError` on field `quantity`, verify the exact type and stable metadata. Avoid depending on full stack traces or internal messages outside the contract.

## 11. Asynchronous Assertions and Eventual Outcomes

Many systems process via queues, events, or background workers. Outcomes do not appear immediately upon request return.

An immediate assertion like `expect(ticket).toBeDefined()` right after sending a callback may fail even though the system works properly and creates the ticket moments later. Conversely, sleeping for a long fixed delay does not guarantee stable reproducibility.

### 11.1. Use Bounded Wait Conditions

You can wait until:
- An event is processed by a consumer.
- An order transitions state.
- A ticket appears.
- A queue reaches empty or acknowledgement state.
- A final state is observable via API.

Include:
- Maximum timeout.
- Appropriate polling interval.
- Clear stopping condition.
- Actual observed state on timeout.

Pseudocode example:

~~~typescript
async function waitUntil<T>(
  read: () => Promise<T>,
  predicate: (value: T) => boolean,
  timeoutMs: number
): Promise<T> {
  const deadline = Date.now() + timeoutMs;

  while (Date.now() < deadline) {
    const value = await read();
    if (predicate(value)) return value;
    await new Promise(resolve => setTimeout(resolve, 100));
  }

  const lastValue = await read();
  throw new Error(
    "Timed out after " + timeoutMs + "ms; last observed value: " +
    JSON.stringify(lastValue)
  );
}
~~~

In tests requiring deterministic timing, use a controlled clock instead of `Date.now`. Timeout must stem from SLAs or environment characteristics—never set it so short that tests become flaky.

### 11.2. Distinguishing Eventual Success from Latency Requirements

If a requirement only states that an event must eventually be processed within a maximum window, assertions can wait for the state up to the deadline.

If a requirement specifies latency, measure elapsed time from start to observation and assert both state and timing threshold. Do not turn a functional test into a performance test by adding arbitrary thresholds.

## 12. Assertions for Time and Numbers

### 12.1. Timestamps

Clarify:
- Which clock is authoritative?
- Which timezone/offset is used?
- Are bounds inclusive or exclusive?
- Is there scheduler or network tolerance?
- Exact equality or before/after relationship?

Example of a hold with `expiresAt`:
- Expected: `heldAt + duration` per server clock.
- Actual: returned timestamp and hold state.
- Assertion: `expiresAt` matches expected per contract unit/precision; before expiry, hold is active; after expiry, hold is no longer active once the worker runs.

### 12.2. Floating Point and Tolerance

If calculations use floating point, avoid exact equality when representation error is allowed. However, tolerance must:
- Have technical or measurement-requirement justification.
- Be smaller than acceptable business deviation.
- Be clearly documented in the test.
- Never replace exact currency rules.

### 12.3. Percentages, Statistics, and Performance

For performance tests:
- Specify sample size and measurement window.
- Choose percentiles (e.g., p95) per SLA.
- Specify load and environment.
- Record thresholds and confidence/variability if needed.
- Avoid concluding from a single request.

Assertions must match measurement methodology. An average that meets SLA can mask terrible p95/p99 latency.

## 13. Assertions for Collections, Objects, and Schemas

### 13.1. Collections

You can verify:
- Element count.
- Membership.
- Uniqueness.
- Absence of out-of-scope elements.
- Ordering if mandated by contract.
- Subset or exact set.

Example:
~~~typescript
expect(tickets).toHaveLength(1);
expect(tickets.map(ticket => ticket.seatId)).toEqual(["A12"]);
expect(new Set(tickets.map(ticket => ticket.id)).size).toBe(tickets.length);
~~~

### 13.2. Objects and Schemas

You can verify:
- Required fields exist.
- Types and formats.
- Sensitive fields are absent.
- Enums lie in allowed domain.
- Cross-field relationships.
- Key values match exactly.

You do not always need to snapshot an entire object when many dynamic or internal fields fall outside the contract. Assert the semantic portions you need to prove.

### 13.3. Snapshot Testing

Snapshots work well for stable outputs such as document structures or UI components. However, large snapshots generate hard-to-review diffs and invite mechanical updates without evaluating expected behavior.

When using snapshots:
- Keep scope small and meaningful.
- Strip random timestamps/IDs in a controlled manner.
- Review diffs like requirement changes.
- Never update snapshots solely to make tests pass.
- Supplement with semantic assertions for critical behaviors.

## 14. Splitting Assertions to Isolate Failures

A test may require multiple assertions. How you organize them affects diagnosability.

### 14.1. One Large Assertion

Example:
~~~typescript
expect(order).toMatchObject({
  status: "PAID",
  amount: 250000,
  currency: "VND",
  ticketCount: 1
});
~~~

Advantage: concise. However, depending on the framework, diffs may report multiple fields together or stop on the first mismatch.

### 14.2. Multiple Named Assertions

~~~typescript
expect(order.status).toBe("PAID");
expect(order.amount).toBe(250000);
expect(order.currency).toBe("VND");
expect(tickets).toHaveLength(1);
expect(tickets[0].orderId).toBe(order.id);
~~~

This helps pinpoint which condition failed. Yet if the framework halts at the first failure, later assertions do not run. You can use grouped/soft assertions where supported and safe, provided collecting multiple failures neither triggers side effects nor hides setup failures.

### 14.3. Do Not Over-Split to the Point of Losing Meaning

A test does not need to assert every getter or internal field. Group by business objective and split into separate tests when:
- Rules can fail independently.
- Setup conditions differ.
- Owners/risks differ.
- One failure should not block gathering evidence for another objective.

## 15. Avoiding False Positives and False Negatives

### 15.1. False Positives

A test passes even though the product is wrong. Causes:
- Overly broad assertions (`toBeTruthy`).
- Checking only 2xx status.
- Deriving expected from actual results.
- Omitting side-effect checks.
- Using test data that does not trigger the target branch.
- Skipped assertions or unawaited async calls.
- Catching exceptions without asserting.

### 15.2. False Negatives

A test fails even though the product meets requirements. Causes:
- Asserting non-contract implementation details.
- Comparing unguaranteed ordering.
- Timestamps lacking appropriate tolerances.
- Environment or stale-data dependencies.
- Snapshots containing dynamic IDs/times.
- Assertions coupled tightly to translatable text.

### 15.3. How to Review

Ask:
- If the product had an important defect, would this assertion fail?
- If the product is right while the implementation changes, would this assertion still pass?
- Is the expected result independent of the implementation?
- Does the test genuinely trigger the condition?
- Are enough layers observed?
- Does the failure message explain what went wrong?

## 16. Observation and Preserving Evidence

Assertions provide verdicts; observations and evidence explain those verdicts.

Evidence can include:
- Redacted request/response pairs.
- Correlation IDs and event IDs.
- Before/after state.
- Logs or traces.
- Screenshots/videos when UI is under test.
- Controlled query/report outputs.
- Build, environment, configuration, and execution ID.

### 16.1. Selective Evidence Collection

You do not need a full database dump for every test. Collect enough evidence to:
- Reproduce the failure.
- Identify involved data.
- Compare expected vs. actual.
- Distinguish product defects from environment/test issues.

### 16.2. Protecting Sensitive Information

- Never print passwords, tokens, secrets, or payment details.
- Mask personal info in logs/screenshots.
- Restrict read permissions on artifacts.
- Apply retention policies.
- Keep correlation IDs, avoiding personal data as IDs.

## 17. Assertions and Test Maintainability

Assertions should stay stable across changes that do not affect required behavior.

### 17.1. Assert Contracts, Not Implementation Details

Prefer:
- Public API behavior.
- Business state.
- User-visible results.
- Required invariants and side effects.

Be cautious with:
- Private method names.
- Unguaranteed internal call sequences.
- Internal object layouts subject to refactoring.
- Database query counts unless performance is an explicit requirement.
- Non-contract log phrasing.

Unit tests sometimes verify internal interactions to test orchestration; that is appropriate when interaction itself is the objective. The mistake is turning every test into an implementation check.

### 17.2. Assertion Helpers

You can create helpers for reusable rules:

~~~typescript
function expectExactlyOneActiveHold(
  holds: Hold[],
  showId: string,
  seatId: string,
  now: number
): void {
  const active = holds.filter(
    hold => hold.showId === showId &&
      hold.seatId === seatId &&
      hold.expiresAt > now
  );

  expect(active).toHaveLength(1);
}
~~~

Helpers should:
- Have names expressing the rule.
- Take parameters sufficient for diagnostics.
- Preserve context in failure messages.
- Never hide setup or mutate state.
- Have tests of their own if logic is complex.

Pass `now` from the same clock/test fixture used in the scenario so the helper does not rely on the real wall clock.

## 18. Complete Example: Seat Hold and Payment Callback

### 18.1. Testing Holding an Already-Held Seat

**Requirement:** a seat cannot have two active holds simultaneously.

**Setup:**
- `S-101` is open for sale.
- `A12` is held by `H1` until `T-expiry`.
- `H2` is authorized to buy tickets.
- Observation time is earlier than `T-expiry`.

**Action:** `H2` sends a request to hold `A12`.

**Assertions:**
1. API returns status/code per conflict-rejection contract.
2. No new hold belongs to `H2`.
3. `H1`'s hold remains active.
4. Exactly one active hold exists for `S-101`/`A12`.
5. No order/payment side effects exist for `H2`'s request.

Failure messages should state show, seat, customer, expected/actual counts, and execution ID.

### 18.2. Testing Duplicate Payment Callbacks

**Requirement:** idempotent callback handling by event ID.

**Setup:** order `O-200` is `PENDING`, no successful payment/ticket exists; event `EVT-9001` is valid.

**Action:** send the success callback twice with the same event ID and payload.

**Assertions:**
1. Final order state is `PAID` per state model.
2. Exactly one logical payment exists for the reference.
3. Exactly one ticket exists for the order.
4. Amount/currency match the order.
5. Duplicate callback produces no new side effects.
6. Trace/audit identifies the event as a duplicate.

Do not assert a single fixed response code if the contract permits multiple valid responses for duplicate callbacks. Assert idempotency semantics and confirmed response contracts.

## 19. Assertion Design Process and Review Checklist

### 19.1. Process

1. Read requirements, acceptance criteria, and risks.
2. Express expected behavior in business terms.
3. Choose observations and oracles.
4. Identify states, side effects, and invariants to verify.
5. Pick appropriate comparisons.
6. Write assertions with clear names/messages.
7. Run tests with valid data and intentionally faulty data to confirm assertions detect defects.
8. Review for false positives/false negatives.
9. Save needed evidence and execution context.

### 19.2. Checklist

**Test Basis and Oracle**
- [ ] Do assertions link to requirements/risks/contracts?
- [ ] Are expected results derived independently of actual results?
- [ ] Are observations from sufficiently trustworthy sources?
- [ ] Are business conditions and intermediate states clarified?

**Specificity**
- [ ] Are exact needed values/codes/states verified?
- [ ] Do we avoid relying solely on truthy/non-null/generic status?
- [ ] Are key side effects and invariants verified?
- [ ] Do collection/ordering/tolerance checks follow the contract?
- [ ] Do async assertions wait on conditions with clear timeouts?

**Diagnostics**
- [ ] Do failure messages state expected and actual?
- [ ] Are needed data, test, and execution IDs included?
- [ ] Are secrets and sensitive data excluded?
- [ ] Can readers tell which assertion failed without reading the entire implementation?

**Maintainability**
- [ ] Do assertions verify contracts rather than unstable internal details?
- [ ] Are tests free of reliance on unguaranteed ordering or timestamps?
- [ ] Do assertion helpers have clear names and semantics?
- [ ] Does the test fail when the corresponding defect is intentionally introduced?

## 20. Practice Exercise

### Scenario

A payment test currently contains only:

~~~typescript
expect(response.ok).toBeTruthy();
~~~

Meanwhile, requirements state:
- Order must transition to `PAID` after a valid callback.
- Payment amount/currency must match the order.
- Only one ticket is issued per seat.
- Duplicate callbacks with the same event ID do not create duplicate payments/tickets.
- Invalid callbacks do not alter the order.

**Tasks:**
1. Explain why the current assertion is too weak.
2. Propose observations and oracles.
3. Write assertions for a successful callback.
4. Write assertions for a duplicate callback.
5. Write assertions for an invalid-signature callback.
6. Propose a failure message with expected, actual, and execution context.
7. List evidence to keep and sensitive info to strip.

### Suggested Solution

For a successful callback:
- Check status/code per contract.
- Order `O-200` transitions to `PAID`.
- Payment reference has the right amount and currency.
- Ticket count for order/seat equals 1.
- Ticket links to the right order.
- No duplicate payments/tickets exist.

For a duplicate callback:
- Send the same event ID twice.
- Wait for the workflow to complete.
- Verify only one logical payment and one ticket.
- Do not assume the second response matches the first if the contract specifies a distinct duplicate response.

For an invalid-signature callback:
- Verify the request is rejected per contract.
- Order remains `PENDING`.
- No payment/ticket created.
- No secrets or auth material leaked in response/logs.

A failure message can state: `O-200 expected exactly one ticket for seat A12; actual=2; event=EVT-9001; run=RUN-042`. Evidence keeps request ID, event ID, redacted response, before/after state, and correlation ID.

## 21. Key Takeaways

**A good assertion both renders a right/wrong verdict and helps readers understand why a test failed.** Start from behaviors and oracles, pick appropriate observations, compare with the right semantics, and verify state/side effects when risk demands it. Failure messages should state expected, actual, and context; avoid truthiness checks, generic status checks, or non-contract implementation details.

For async workflows, wait on bounded conditions instead of arbitrary sleeps. For numbers and time, choose equality/tolerances per requirements. For collections and objects, verify membership, uniqueness, and meaningful fields; assert ordering or snapshots only when contracted. Collect enough evidence to reproduce without leaking secrets.

Before finishing a test, ask: **"If this assertion fails, will others know which rule was violated, what value was expected, what actually happened, and which evidence to inspect to find the cause?"**
