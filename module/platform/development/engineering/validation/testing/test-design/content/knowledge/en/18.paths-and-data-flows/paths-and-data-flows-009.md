# Combining Code Structure with Business Invariants to Choose Assertions

In **VALIDATION_TESTING_TEST_DESIGN**, a strong test case must prove system behavior meets requirements. Statement coverage, branch coverage, or data-flow coverage show which parts of the code executed, yet by themselves they do not prove outcomes are right. A test can run through a success branch without checking persisted data; it can also run through an error branch without noticing the system unexpectedly deducted money or reserved inventory.

To choose meaningful assertions, combine two perspectives:

- **Code structure and paths:** which conditions are evaluated, which branch is taken, where data is read/written, and where exceptions or early returns occur.
- **Business invariants:** what must always hold true before, during, or after an operation, regardless of which execution path the system follows.

By placing assertions at suitable observation points, tests confirm important paths while proving the system obeys business rules. This lesson explains how to link control flow, data flow, and invariants to choose assertions for results, state, side effects, and error paths.

## 1. Why coverage alone does not prove correct behavior

Coverage measures how much code executed. Assertions verify what holds true after code runs. Both complement each other:

| Evidence | Question answered | Does not prove on its own |
|---|---|---|
| Statement coverage | Which statements ran? | Whether post-statement values and states are right |
| Branch coverage | Were decision outcomes traversed? | Whether business rules on each branch are right |
| Condition coverage | Did component conditions take true/false? | Effect of conditions on data and outcomes |
| Data-flow coverage | Which data definitions and uses executed? | Whether data carries proper business meaning |
| Assertions | Which outcomes or properties were verified? | Which unexecuted paths remain |

For instance, a test calls withdrawal with sufficient balance and enters the success branch. Asserting only HTTP 200 leaves unverified whether the balance decreased by the exact amount, whether a transaction was recorded once, or whether the balance remained non-negative.

Conversely, a strong assertion on the final balance does not prove the insufficient-funds rejection branch ran. Therefore, plan both which paths to execute and which invariants to assert on each path.

## 2. Distinguishing control flow and data flow

**Control flow** describes the order in which statements can execute. It covers conditions, branches, loops, early returns, exceptions, and merge points.

**Data flow** describes where data is created, updated, passed, and used. A variable can be defined in one statement, transformed in the next step, and used to decide a branch or produce side effects.

Example:

~~~js
function withdraw(account, amount) {
  if (!account || amount <= 0) {
    return { accepted: false, reason: "INVALID_REQUEST" };
  }

  if (account.balance < amount) {
    return { accepted: false, reason: "INSUFFICIENT_FUNDS" };
  }

  account.balance = account.balance - amount;
  save(account);
  return { accepted: true, balance: account.balance };
}
~~~

Control flow has three main outcomes:

1. Invalid request: early exit.
2. Insufficient balance: exit on rejection branch.
3. Eligible: update balance, save, and return success.

Data flow of `amount` and `balance`:

- `amount` comes from input and is used in the `amount <= 0` check.
- `amount` is used again in the balance check.
- Initial `balance` is read for comparison.
- `balance` is redefined after subtraction.
- New `balance` is saved and returned.

Looking solely at control flow can miss `save` mistakenly using the old `balance`. Looking solely at data flow can miss an untested rejection branch. Use both.

## 3. What is a business invariant?

A business invariant is a condition that must always remain true within the scope and states where the rule applies. Invariants can constrain:

- Values: balances, quantities, totals, or limits.
- Relationships: line items belonging to an order, transactions belonging to an account.
- States: a cancelled order cannot proceed along normal fulfillment flows.
- Uniqueness: one identifier does not create two duplicate objects per policy.
- Consistency: sum of parts matches the recorded total.
- Side effects: one business request creates at most one transaction or resource hold.

Account examples:

- Balance cannot be negative.
- Post-transaction balance equals prior balance plus credits minus debits.
- Each recorded transaction has a unique identifier.
- Rejected transactions leave balance unchanged.

Order examples:

- Order total equals sum of line-item amounts plus fees minus discounts per rules.
- Reserved quantity does not exceed available inventory.
- An order moves to `PAID` only with a valid payment confirmation.
- Cancelled orders must not spawn new shipment transactions along normal flows.

An invariant may apply across every path; others apply only when a specific condition holds. Document each invariant's scope, timing, and exceptions clearly.

## 4. Three levels of conditions: preconditions, postconditions, and invariants

These three concepts clarify where to place assertions:

| Type | Meaning | Example |
|---|---|---|
| Precondition | Condition that must hold before executing the action | Account is active and has available balance |
| Postcondition | Condition that must hold after the action completes | Balance decreases by exact withdrawal amount |
| Invariant | Condition that must hold across all applicable states | Balance is non-negative |

Withdrawal example:

~~~text
Preconditions:
  account.status == ACTIVE
  amount > 0
  account.availableBalance >= amount

Postconditions on success:
  account.availableBalance_after
    == account.availableBalance_before - amount
  exactly one withdrawal transaction exists

Invariants:
  account.availableBalance >= 0
  transaction.amount > 0
  transaction.accountId == account.id
~~~

Preconditions are used to set up test data and define valid paths. In negative tests, intentionally violate a precondition to verify the system rejects properly. Postconditions and invariants produce assertions verifying actual results.

Do not use preconditions to assume the system already guarantees that condition. When requirements state the system enforces permissions or balances, tests must send violating inputs and observe rejection.

## 5. From paths to assertions

For each critical path, determine:

1. Which input condition selects the path?
2. Which data is read to make the decision?
3. Which variables or objects are updated?
4. Where can returns or throws occur?
5. Which side effects happened or must not happen?
6. Which invariants apply before and after the path?
7. Where to observe outcomes to prove results?

Example matrix:

| Path | Trigger condition | Result assertion | Invariant / side-effect assertion |
|---|---|---|---|
| Invalid request | `amount <= 0` | Return input error | Balance unchanged; no transaction created |
| Insufficient balance | `balance < amount` | Return balance error | Balance unchanged; no withdrawal transaction recorded |
| Success | `balance >= amount` and valid amount | Return success | Balance reduced accurately; exactly one transaction exists |
| Persistence fails | `save` throws error | Error handled per contract | In-memory and persisted balances do not diverge |

One test can check multiple assertions if they belong to the same behavior and aid diagnosis. Avoid packing unrelated conditions into a single test where the first failure hides remaining outcomes.

## 6. Assertions for the success branch

The success branch typically creates more side effects than a mere success response. Choose assertions per contract:

- Return value or API response.
- Object status after the operation.
- Persisted data.
- Relationships between objects and transactions.
- Side-effect counts.
- Post-update invariants.

Order-placement example:

~~~text
Given:
  cart.status = OPEN
  cart contains SKU-A quantity 2
  product price = 100000 VND
  discount = 10000 VND
  shipping fee = 20000 VND

When:
  customer places the order

Then:
  order.status = PENDING_PAYMENT
  order has exactly one line for SKU-A quantity 2
  order.total = 210000 VND
  cart is closed or consumed according to the contract
  one order-created event is recorded
~~~

Here total equals 2 × 100,000 + 20,000 − 10,000 = 210,000 VND. Tests should verify component fields needed to catch errors in summing, rounding, or discount rules.

Do not assert only the final total when pricing involves independent components. Conversely, do not assert internal details outside the contract—such as SQL statement order—unless testing architecture or transactions at that level.

## 7. Assertions for rejection branches and early returns

For rejection paths, error output is only half the expected result. A critical rule is usually that the system creates no side effects.

Examples:

| Scenario | Response assertion | Data and side-effect assertion |
|---|---|---|
| Amount <= 0 | Input error | Balance unchanged; no transactions |
| Account locked | Status error | No debit; provider not called |
| Insufficient balance | Balance error | No withdrawal transaction created |
| Missing permission | Permission error | No read or mutation outside allowed scope |

When a function has an early return before calling a dependency, use a spy/mock to verify the dependency was not called. Asserting only an error code can miss a payment request still being sent out.

### Verifying "did not happen"

Negative assertions need explicit targets and scopes:

- No new transaction exists for this transaction key.
- Balance still equals pre-operation value.
- No `OrderCreated` event emitted.
- No request sent to the payment provider.
- No reservation released if rejected prior to reserving.

Avoid relying solely on absence of a log line if logs are not an authoritative source. Prefer authoritative state or reliable observation channels.

## 8. Assertions for exceptions and mid-flight failures

When an exception occurs, part of the flow may already have executed before the error arose. Identify side-effect boundaries and invariants to preserve.

Workflow example:

1. Reserve inventory.
2. Save order.
3. Call payment service.
4. Update status.

If step 3 times out, the system may not know whether the external payment completed. Asserting only an exception or HTTP 5xx is insufficient. Verify:

- Order is in pending/reconciliation state per contract.
- Retrying does not create duplicate payment transactions.
- Reservations are held or released per policy.
- Correlation IDs and transaction references are kept for reconciliation.
- Order is not marked paid without valid confirmation.

If the failure occurs before any side effects, assert no new data exists. If it occurs after an irreversible effect, verify compensation or manual-handling state.

### Grouping assertions by failure point

| Failure point | Assertions to consider |
|---|---|
| Input validation | Proper response; zero side effects |
| Data read | No state written; error classified |
| Resource reservation | No partial hold outside contract |
| Data write | Atomic transaction or clear recovery state |
| External service call | Uncertain outcome reconciled; no duplicate sends |
| Cleanup/compensation | Resources released or pending compensation recorded |

## 9. Invariants across paths

An invariant should be checked across every path where it applies, not only on the success branch.

Balance example:

~~~text
Invariant:
  balance >= 0

Successful withdrawal:
  balance_after = balance_before - amount

Rejected withdrawal:
  balance_after = balance_before

Failed persistence:
  persisted_balance and observable_balance remain consistent
  according to the transaction contract
~~~

For orders:

- Each order line has a valid product ID.
- Line-item quantity is positive.
- Order total matches pricing components.
- One idempotency key does not spawn multiple orders outside policy.
- Cancelled orders cannot proceed with prohibited steps.

Distinguish:

- **Global invariants:** hold across all object states.
- **State invariants:** hold when the object is in a specific state.
- **Transition invariants:** hold immediately after a specific action.

For example, non-negative balance can be a global invariant. Requiring an order to hold a payment reference may apply only when the order is paid or awaiting reconciliation.

## 10. Data flow: from definition to use

Data-flow analysis identifies assertions capable of catching misuse of data:

- **Definition (def):** where a variable or property receives a value.
- **Use:** where the value is read, either in conditions (predicate use) or calculations/effects (computation use).
- **Def-use chain:** path from a definition to a use without redefinition.

Example:

~~~js
function applyDiscount(cart, rate) {
  const subtotal = sumLines(cart.items);       // def subtotal
  const discount = subtotal * rate;            // use subtotal, def discount
  const total = subtotal - discount;           // use both, def total
  saveTotal(cart.id, total);                    // use total
  return total;                                // use total
}
~~~

Tests should verify:

- `subtotal` uses the right line items and quantities.
- `rate` comes from the policy matching the customer.
- `discount` is calculated from `subtotal` and `rate`.
- `total` is used consistently when saving and returning.

Asserting only the return value can miss `saveTotal` receiving a wrong value. Checking only the database can miss an incorrect API response. Pick observation points matching the contract.

## 11. From predicate uses to condition tests and assertions

A predicate use uses data inside a branch-decision condition. When a condition depends on a business value, tests must verify:

1. Input value at the decision point.
2. Branch chosen.
3. Action or non-action following the branch.
4. Post-processing invariants.

Example:

~~~js
if (account.availableBalance >= amount) {
  account.availableBalance -= amount;
  createWithdrawal(amount);
} else {
  reject("INSUFFICIENT_FUNDS");
}
~~~

Minimum test set:

| Test | availableBalance | amount | Branch | Core assertions |
|---|---:|---:|---|---|
| W1 | 500 | 300 | Sufficient | Balance 200; one transaction exists |
| W2 | 300 | 300 | Exact boundary | Per rule, acceptance or rejection must be clear |
| W3 | 299 | 300 | Insufficient | Balance 299; no transaction exists |

W2 shows why boundary operators in requirements must be explicit. If the rule says "balance greater than or equal to amount", 300 must succeed. If fees exist, clarify whether `amount` includes fees.

## 12. Assertions for relational and aggregate invariants

Many rules cannot be verified by asserting one field alone. They express relationships across multiple pieces of data.

Order example:

\[
OrderTotal = \sum(LineQuantity \times UnitPrice) + ShippingFee - Discount
\]

Assertions can verify:

- Each line item carries the exact product, quantity, and unit price at order time.
- Line subtotal equals the sum of lines.
- Shipping fees and discounts apply per conditions.
- Final total matches rounding rules and currency units.
- Persisted total, API-returned total, and displayed total agree within contractual bounds.

For currency, avoid direct floating-point equality checks if implementation uses floats. Use decimal/minor-unit types or specified tolerances. Never set wide tolerances that mask calculation defects.

For integer counts, assert exact equality. For timestamps, clarify timezones, precision, and rounding rules before selecting assertions.

## 13. Choosing assertions by data type and contract

Assertions must fit data characteristics:

| Data type | Appropriate assertions | Notes |
|---|---|---|
| Boolean | Equals true/false | Test both opposite branches |
| Enum/status | Exact value and valid transitions | Do not check only display labels |
| Integers/quantities | Exact equality, within domain | Check boundaries and invariants |
| Money | Decimal/minor unit, exact currency | Check rounding and component sums |
| Time | Within range or exact timestamp per contract | Use controlled clocks |
| Collection | Elements, size, uniqueness, and order if meaningful | Do not assert order unless contract specifies |
| Object | Business fields and required relationships | Avoid comparing full objects with internal metadata |
| Event | Type, key, payload, and emission count | Verify correlation ID and uniqueness |

Overly broad assertions like comparing an entire JSON blob can fail on unrelated metadata. Overly weak assertions like checking only non-empty responses miss business errors. Choose meaningful fields and document why they matter.

## 14. Path-based assertions in an ordering example

Suppose an order-placement flow has branches:

- Empty cart: reject.
- Discontinued product: reject.
- Insufficient stock: reject.
- Valid data: create order and reserve inventory.
- Saving order fails after reserving stock: must release or record compensation per contract.

Test matrix:

| Test | Path | Outcome assertion | Invariant assertion |
|---|---|---|---|
| O1 | Empty cart | Empty-cart error | No order created, no inventory reserved |
| O2 | Discontinued product | Product error | Stock not reduced |
| O3 | Insufficient stock | Stock error | Stock non-negative; no partial hold outside policy |
| O4 | Success | Order ID present, awaiting payment | Order lines right; stock/hold right; one order-created event |
| O5 | Save fails after hold | Contractual error | Hold released or compensation state recorded per rule |

Test O5 is especially important because the exception branch occurs after a side effect succeeded. Asserting only that the function throws will fail to catch permanently locked inventory.

## 15. Avoiding weak, redundant, or implementation-coupled assertions

### Weak assertions

Typically insufficient examples:

- Checking only status code 200.
- Checking only that response has an `id` field.
- Checking only that the function throws no exception.
- Checking only that a collection is non-empty.
- Checking only that coverage reached a percentage.

Add assertions on state, data, relationships, and contractual side effects.

### Overly brittle assertions

Examples that make tests fragile:

- Comparing whole objects containing dynamic timestamps or metadata.
- Asserting collection order when the contract does not specify ordering.
- Asserting exact SQL queries or internal helper call counts outside requirements.
- Comparing full error message prose when only error codes are contractual.

### Redundant assertions

Repeating assertions that check the exact same fact adds little value. Prefer independent assertions, each verifying a key facet. When an assertion fails, its message should pinpoint which condition or invariant broke.

## 16. Using mutation testing to evaluate assertion strength

Mutation testing intentionally alters a piece of code, such as:

- Changing `>=` to `>`.
- Removing a permission check.
- Removing a balance subtraction.
- Removing a persistence call.
- Flipping a rejection branch to accept.
- Removing reservation release on error.

If tests still PASS after a meaningful mutation, assertions may be too weak or tests never traversed the mutated path.

Mutation score is a signal of fault-detection capability, not an absolute metric. Some mutants are behaviorally equivalent across valid inputs or unreachable due to constraints. Inspect surviving mutants and their reasons rather than chasing a raw percentage.

### Example

Requirement: if balance equals withdrawal amount, accept the transaction and post-withdrawal balance equals 0.

Mutation: replace `balance >= amount` with `balance > amount`.

A test with balance 500 and withdrawal 300 misses the mutation. A test with balance 300 and withdrawal 300 catches it. Assertions must verify:

- Transaction is accepted.
- Post-transaction balance equals 0.
- One withdrawal transaction is recorded.

This combines boundary values with invariants to strengthen tests.

## 17. Assertions for atomicity and consistency

When an operation updates multiple data items, determine whether changes must occur atomically together or via compensation workflows.

Account-to-account transfer example:

~~~text
Preconditions:
  source.balance >= amount
  destination exists
  amount > 0

Success postconditions:
  source.balance_after = source.balance_before - amount
  destination.balance_after = destination.balance_before + amount
  one transfer record exists

Invariant:
  sum(source.balance, destination.balance)
  is conserved, except for explicitly defined fees
~~~

If debiting source succeeds while crediting destination fails, the system must atomically roll back or record a pending/compensation transfer state per architecture. Tests must simulate mid-flight failure and verify no money is lost or created out of thin air.

Do not assert "both balances always update instantaneously" if the system uses eventual consistency. Instead, verify published intermediate states, convergence deadlines, and invariants fitting the transaction model.

## 18. Assertions in asynchronous systems

In event-driven systems, state updates may happen after the request is accepted. Assertions must distinguish:

- Request accepted.
- Event emitted.
- Consumer processed.
- Read model updated.
- Final side effect completed.

Order-placement example:

1. API returns order ID and `ACCEPTED` status.
2. `OrderPlaced` event is emitted.
3. Inventory consumer holds stock.
4. Read model updates order status.

Do not assert all effects finished right after the API response if the contract is asynchronous. Use wait conditions with timeouts matching SLAs or testing rules, and verify correlation IDs to ensure you observe the exact flow.

If waiting times out, classify as outcome not observed within deadline. Do not conclude the event was never processed without a reliable verification source.

## 19. Choosing independent observation points

Assertions are trustworthy only when actual results come from an appropriate source. Avoid reusing the same flawed logic in both implementation and oracle.

Observation methods:

- Reading through public APIs.
- Reading state via approved repositories/test probes.
- Inspecting events in a test broker.
- Reconciling balances or stock via an authoritative service.
- Checking the UI when UI behavior is the target.
- Using mocks/spies to verify interactions and call counts.

Mocks suit checking calls or dependency errors, but do not replace verifying durable persistence when storage is part of requirements. Database probes check stored state, yet do not replace checking API responses when public contracts are in scope.

Choose observation points as independent from the calculation or decision under test as practical. For order totals, compute expected values from specified rules or reference data, rather than calling the SUT's own total function to construct expected results.

## 20. Systematic assertion-selection workflow

Use the following workflow for each requirement:

1. **Write down the business rule.** Identify conditions, outcomes, and invariants.
2. **Draw or inspect paths.** Identify branches, early returns, exceptions, loops, and data-write points.
3. **Trace data.** Identify where input values are read, transformed, and used.
4. **Select paths to test.** Include success, rejection, boundary, mid-flight failure, and critical async paths.
5. **Set preconditions.** Prepare data sufficient to activate the exact path.
6. **Define postconditions.** Record outcomes that must hold after the action.
7. **Apply invariants.** Check rules that must hold across all relevant paths.
8. **Verify side effects.** Verify what must happen the exact number of times and what must not happen.
9. **Choose observation points.** Use appropriate and sufficiently independent sources.
10. **Assess strength.** Check whether tests catch representative mutations or defects.
11. **Trace.** Link requirements, paths, assertions, and evidence.

Diagram:

~~~mermaid
flowchart TD
    A[Requirement / business rule] --> B[Identify invariants]
    B --> C[Inspect control-flow paths]
    C --> D[Trace data definitions and uses]
    D --> E[Select success, reject and failure paths]
    E --> F[Set preconditions and test data]
    F --> G[Define postconditions and side effects]
    G --> H[Add invariant assertions]
    H --> I[Choose independent observations]
    I --> J[Review coverage and mutation gaps]
    J --> K[Trace tests to requirements]
~~~

## 21. Assertion structure template in a test case

A test case can document assertions using this structure:

~~~text
Test ID: TC-WD-004
Requirement: REQ-WD-01
Path: Sufficient balance -> debit -> persist -> success

Preconditions:
  Account A is ACTIVE.
  Balance before = 500000 VND.
  Withdrawal amount = 300000 VND.

Action:
  Submit withdrawal request.

Expected result:
  Request is accepted.

Postconditions:
  Balance after = 200000 VND.
  Exactly one withdrawal transaction exists.
  Transaction belongs to Account A.
  Transaction amount = 300000 VND.

Invariants:
  Balance is not negative.
  No unrelated account is changed.

Evidence:
  API response.
  Account balance through authoritative read.
  Transaction record through supported query.
~~~

For rejection tests, keep the same structure while expected result is rejection and postconditions confirm data remained unchanged. For mid-flight failures, record the required pending or compensation state.

## 22. Common mistakes when choosing assertions

1. **Asserting only responses.** Misses persisted state and side effects.
2. **Asserting only final state.** Misses duplicate transactions or events along the way.
3. **Skipping rejection-branch checks.** Data may still mutate despite an error response.
4. **Not tracing data sources.** Tests check a different value from what actually steered the decision.
5. **Deriving expected results from the SUT's own logic.** Bugs in the oracle mirror implementation bugs.
6. **Vague negative assertions.** Fails to specify which resource, scope, and window must remain unchanged.
7. **Asserting internal details.** Couples tests tightly to implementation structure, making them brittle.
8. **Ignoring mid-flight errors.** Partial side effects may linger after an exception.
9. **Ignoring asynchrony.** Assertions run too early or rely on fixed sleeps.
10. **Not asserting invariants across branches.** An error path may break rules preserved on the success path.
11. **Relying solely on coverage.** Code ran yet lacked meaningful assertions.
12. **Skipping boundary tests.** Operator bugs like `>` vs `>=` survive.

## 23. Pre-finalization assertion checklist

- [ ] Business rules and applicability scope are clearly defined.
- [ ] Preconditions, postconditions, and invariants are distinguished.
- [ ] Key success, rejection, and error paths are selected.
- [ ] Data read, redefined, and used in decisions is identified.
- [ ] Assertions verify actual outcomes and states.
- [ ] Side effects are verified for exact invocation counts.
- [ ] Rejection paths verify data did not mutate unexpectedly.
- [ ] Exception paths verify pre-error effects and cleanup/compensation.
- [ ] Invariants are checked across all relevant paths.
- [ ] Observation points are sufficiently independent from the logic under test.
- [ ] Assertions use accurate units, precision, and time rules.
- [ ] No non-contractual internal details are asserted.
- [ ] Coverage is used to find missing paths, not as a substitute for assertions.
- [ ] Mutations or representative defects are used to assess test strength where appropriate.
- [ ] Every assertion traces back to requirements and evidence.

## 24. Practice exercise

An account-to-account money transfer feature has these rules:

- Both source and destination accounts must exist.
- Both accounts must be active.
- Amount must be greater than 0.
- Source available balance must be sufficient.
- Transfer fee is deducted from the source account.
- Transaction counts as complete only when debiting source and crediting destination follow the system's consistency model.

Perform the following:

1. Write preconditions, postconditions, and invariants for the transfer.
2. Draw paths for missing account, inactive account, invalid amount, insufficient balance, success, and failure between the two write steps.
3. Trace `amount`, `fee`, `source balance`, and `destination balance` from definitions to uses.
4. Select assertions for each path, including response, balances, transactions, and side effects.
5. Identify which assertions must hold across all paths, such as non-negative balances and no duplicate transactions.
6. Simulate an error after debiting yet before crediting; determine expected state under atomic or compensation contracts.
7. Choose independent observation sources for balances and transactions.
8. Propose mutations to test assertion strength, such as dropping the fee or changing the balance comparison operator.

**Self-assessment criteria:** Each path has corresponding assertions; invariants are not confined to the success branch; data is traced from source to use; mid-flight failures do not break consistency; assertions are strong without depending on non-contractual implementation details.

Combining code structure with business invariants ensures assertions verify what truly matters along each execution path. When teams identify branches, consumed data, side effects, and rules that must always hold, tests not only prove code executed—they provide evidence that system behavior matches requirements.
