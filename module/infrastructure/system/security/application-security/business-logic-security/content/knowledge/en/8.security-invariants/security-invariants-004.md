# Invariant testing

## 1. Testing what must always hold

A test case like "create order succeeds" only proves one specific path yields an expected result. It does not prove the system cannot oversell inventory, cannot issue duplicate refunds, or cannot let users act on unauthorized objects.

An **invariant** is a property that must hold within a defined scope and at defined checkpoints. **Invariant testing** tests operations, operation sequences, and failure scenarios to find states or histories that violate that property.

In the **Security Invariants** chapter of the **Business Logic Security** module, testing must connect directly to protected assets and prohibited outcomes. Mechanisms such as object-level authorization, state machines, transactions, and idempotency must be evaluated by the properties they protect.

Examples:

~~~text
Never accept total new spending rights exceeding available funds.
Never reserve or sell more units than available capacity.
Never execute content differing from what was approved.
Never produce a second effect from a single-use decision.
Never allow an unauthorized actor to alter another principal's assets.
~~~

The goal is not merely counting tests. The goal is finding ways to break these properties and capturing evidence of the verified scope.

After this lesson, you should be able to:

- Write invariants precisely enough for automated verification.
- Build oracles that do not depend entirely on the same logic under test.
- Design sequential, generated-sequence, concurrency, and partial-failure test cases.
- Distinguish properties of state, state transitions, and effects over time.
- Interpret test results without extrapolating beyond the evidence.

## 2. State properties, scope, and observation points clearly

A good invariant is not just a formula. It must specify which objects the formula applies to, on which data, and when.

| Component | Question to answer | Example |
| --- | --- | --- |
| Asset | What needs to be protected? | Number of units available to reserve or sell |
| Scope | By which tenant, account, payment, or SKU? | One SKU at one warehouse of one tenant |
| Authoritative source | Where do the facts come from? | Inventory record and committed holds |
| Property | What must never be false? | Sum of held and sold does not exceed capacity |
| Observation point | When must it hold? | After each committed business transaction |
| Exceptions | Are there valid operations changing assumptions? | Approved restocks or adjustments |
| Violation signals | What does the test observe? | Negative counts, mismatched totals, duplicate effects, invalid transitions |

"Balance is always non-negative" can be false for products with credit lines or when reflecting a chargeback that occurred. Define the exact model before turning a slogan into an assertion.

Similarly, total stock is invariant only within a closed scope without unmodeled restocks, returns, or adjustments. If those operations exist, include them in the equation and the oracle.

### 2.1. Three common types of properties

| Type | Example | Primary verification method |
| --- | --- | --- |
| State | Held + sold does not exceed capacity | Read consistent snapshot and recompute |
| Transition | Released hold cannot be confirmed as sold | Compare source state, action, and result |
| History or effect count | One confirmation does not create two shipping commands | Track identifiers and effects across retries |

A final snapshot can be valid even if an invalid effect happened earlier. For example, a corrected balance does not erase that funds were transferred twice. Thus, some invariants require inspecting history and downstream effect sinks, not just current columns.

### 2.2. Distinguishing preconditions, postconditions, and invariants

- **Precondition:** condition for an action to be permitted, such as new hold quantity being positive.
- **Postcondition:** expected relationship after an action, such as successfully holding 3 units increasing held quantity by 3.
- **Invariant:** property that must remain true across all actions in the model, such as never allocating beyond capacity.

Testing requires all three. A system can never exceed inventory by rejecting every request, yet still be functionally broken. Conversely, multiple individually valid requests can create an invalid aggregate state when combined.

For rejected requests, specify which business state slice must remain unchanged. Appending valid logs or audit entries is not necessarily a violation of "no side effect." In multi-threaded tests, changes from other requests must also be distinguished rather than diffing two snapshots and blaming every difference on the rejected request.

## 3. Running example: holding and confirming inventory

Consider an illustrative model for one SKU of tenant T1:

- Initial capacity is `K = 10` units.
- `A` is remaining available quantity.
- `H` is total currently held quantity.
- `S` is total quantity confirmed sold in the model.
- Each hold has a positive quantity, owner, and status.
- No restocking, returns, or capacity adjustments exist in the base scenario.
- Sale confirmation here is a business commitment, not proof that physical goods shipped.

Invariants:

~~~text
K >= 0
A >= 0
H >= 0
S >= 0

A + H + S = K

H = sum of quantities of ACTIVE holds
S = sum of quantities of CONFIRMED holds
~~~

Sums apply only to the exact tenant, warehouse, SKU, and scope under test.

### 3.1. State transitions

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Successfully hold quantity q
    ACTIVE --> CONFIRMED: Confirm sale
    ACTIVE --> RELEASED: Cancel or expire per policy
~~~

In the base model, a hold does not go from `RELEASED` to `CONFIRMED` and cannot be confirmed twice. If the product supports partial confirmation, sale reversal, or reallocation, model the remainder and corresponding conditions additionally.

| Operation | Conditions | Expected change |
| --- | --- | --- |
| Hold q | q > 0, q <= A, valid actor and object | A decreases by q, H increases by q |
| Confirm hold q | ACTIVE, eligible, and proper permissions | H decreases by q, S increases by q, A unchanged |
| Release hold q | ACTIVE, proper permissions or valid expiry task | H decreases by q, A increases by q |
| Retry same intent | Matches idempotency contract and read permissions | Does not multiply holds or effects |
| Forbidden operation | Wrong permission, wrong state, or exceeds available | Produces no forbidden business state change |

### 3.2. A valid sequential trace

~~~text
Initial:         A=10, H=0, S=0
Hold 3:          A=7,  H=3, S=0
Hold another 2:  A=5,  H=5, S=0
Confirm hold 3:  A=5,  H=2, S=3
Release hold 2:  A=7,  H=0, S=3
~~~

The sum is always 10. Yet checking only the sum is insufficient. A bug could wrongly decrement `A` and wrongly increment `S` while keeping the sum at 10. You must check operation semantics, hold states, ownership, and sources of each total.

## 4. Building an independent oracle able to catch bugs

An **oracle** is the mechanism deciding whether observed results are correct. If the oracle calls the exact buggy business function under test and compares it against the response, the test may simply confirm two places share the same bug.

For example, production computes `H` via a counter. The oracle can separately read committed holds and sum `ACTIVE` quantities, then compare against that counter. If both test and production read only column `H`, a bug causing drift between the column and holds will go undetected.

### 4.1. Evidence sources to cross-check

| Source | What can it verify? | Limitations |
| --- | --- | --- |
| Response | API contract and returned identifiers | May not reflect committed effect when response is lost |
| Authoritative state | Current quantities, statuses, and versions | Does not always reveal a wrong effect compensated earlier |
| Holds or detail ledger | Reconstruct totals and relationships | Requires full knowledge of scope and state semantics |
| Outbox and commands | Count of created effect intents | Does not prove how many times external sink executed |
| Simulated provider or reconciliation | Actual effects recorded at receiver | Must accurately simulate behaviors under test |
| Reference model | Expected results from abstract operations | Can be wrong or miss policy if poorly designed |

No single source is always sufficient. Choose sources according to the invariant.

### 4.2. Observation snapshots must be consistent

If a test reads `A`, then another transaction confirms a hold, and then the test reads `H` and `S`, it can combine values from different points in time into a state that never existed.

Observe at a point where mutations are controllably quiesced, or use a consistent snapshot mechanism supported by the database. If multiple services participate, identify the observation checkpoint and corresponding local or convergence properties.

Do not report an invariant failure purely from an inconsistently stitched set of facts. Conversely, do not wait for everything to reconcile while ignoring a violation exposed at a checkpoint where it had to hold.

### 4.3. Oracle arithmetic must also be sound

Summing multiple values can overflow numeric types even when each individual value is valid. The oracle can use wider types or arbitrary-precision integers to avoid sharing overflow bugs with production.

Always preserve units and scope. Do not sum amounts across currencies or quantities across SKUs and treat a matching total as sufficient.

## 5. Choosing test layers by the property to prove

| Layer | Suitable for testing | Does not prove on its own |
| --- | --- | --- |
| Rule unit tests | Value domains, conditions, and pure calculations | Data locking and multi-instance contention |
| Domain model tests | Action sequences and state machine | Atomicity of real repositories |
| Database integration tests | Transactions, constraints, rollbacks, and contention | External provider effects |
| API tests | Auth, permissions, command mapping, and contract | All interleavings or job paths |
| Worker and simulated integration tests | Duplicate messages, timeouts, stops, and reprocessing | Behaviors outside simulated contract |
| Reconciliation checks | Alignment between ledger and past effects | Preventing invalid effects at occurrence time |

You do not need to push every test to the highest layer. Pick the lowest layer able to prove a property, then add layers needed for cross-boundary assumptions.

## 6. Start with small deterministic cases

With `K = 10`, write these cases before generating complex sequences.

| Case | Operation | Expected result |
| --- | --- | --- |
| Valid hold | Hold 3 when A = 10 | One ACTIVE hold of 3; A = 7, H = 3 |
| Exceeds available | Hold 11 when A = 10 | No reservation created |
| Value domain | Hold 0 or negative | Rejected per contract |
| Confirm | Confirm ACTIVE hold of 3 | H drops by 3, S rises by 3, A unchanged |
| Release | Release ACTIVE hold of 3 | H drops by 3, A rises by 3 |
| Wrong state | Confirm a RELEASED hold | No sale or unauthorized external effect created |
| Retry | Resend same hold intent | Same business outcome, no extra held quantity |
| Wrong principal | Another actor operates on unowned hold | Does not alter hold or disclose out-of-scope data |
| Boundary | Hold exact 10 then hold 1 more | First can succeed; second must not allocate more |

These cases validate the contract and oracle. If baseline tests cannot yet determine expected state, a large random generator usually just produces harder-to-explain failures.

### 6.1. Test usefulness alongside safety

Do not assert only `H + S <= K`. Prove that an eligible request actually succeeds under normal conditions.

For example, a system returning errors for every request keeps the total at or below 10. It fails postconditions and expected service availability.

Similarly, a deduplication mechanism that rejects every retry avoids duplicates yet violates the contract to return the accepted result. Verify both result identity and effects.

## 7. Java illustration: oracle reading from committed snapshot

The snippet below illustrates an oracle for the lesson's closed model. It uses standard Java libraries and does not implement a reservation service. The test harness must supply a consistent snapshot containing the exact holds of one inventory scope.

~~~java
import java.math.BigInteger;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class InventoryInvariant {
    enum HoldState {
        ACTIVE, CONFIRMED, RELEASED
    }

    record Hold(String id, long quantity, HoldState state) {}

    record Snapshot(
            long capacity,
            long available,
            long held,
            long sold,
            List<Hold> holds) {}

    static void assertConsistent(Snapshot snapshot) {
        var capacity = BigInteger.valueOf(snapshot.capacity());
        var available = BigInteger.valueOf(snapshot.available());
        var held = BigInteger.valueOf(snapshot.held());
        var sold = BigInteger.valueOf(snapshot.sold());

        require(capacity.signum() >= 0, "Negative capacity");
        require(available.signum() >= 0, "Negative available");
        require(held.signum() >= 0, "Negative held");
        require(sold.signum() >= 0, "Negative sold");

        require(
                available.add(held).add(sold).equals(capacity),
                "Capacity conservation failed");

        var activeTotal = BigInteger.ZERO;
        var confirmedTotal = BigInteger.ZERO;
        Set<String> seenIds = new HashSet<>();

        for (var hold : snapshot.holds()) {
            require(hold.id() != null, "Missing hold id");
            require(seenIds.add(hold.id()), "Duplicate hold id in snapshot");
            require(hold.quantity() > 0, "Non-positive hold quantity");

            var quantity = BigInteger.valueOf(hold.quantity());
            switch (hold.state()) {
                case ACTIVE -> activeTotal = activeTotal.add(quantity);
                case CONFIRMED -> confirmedTotal = confirmedTotal.add(quantity);
                case RELEASED -> { }
            }
        }

        require(activeTotal.equals(held), "Held counter differs from holds");
        require(confirmedTotal.equals(sold), "Sold counter differs from holds");
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
~~~

Deliberate choices:

- Uses `BigInteger` so oracle summation does not overflow like production numeric types.
- Recomputes `H` and `S` from holds instead of trusting counters blindly.
- Checks conservation sum and non-negativity of each quantity.
- Checks for duplicate IDs in the snapshot to catch joins or test readers accidentally double-counting the same hold.
- Does not call production inventory update functions to compute expected results.

This oracle still has limitations:

- It does not verify actor permissions on holds.
- It does not detect an external effect dispatched twice if current data still aligns.
- It assumes every unit sold in the model is represented by a `CONFIRMED` hold.
- It does not apply unchanged to restocks, returns, adjustments, or partial confirmations.
- It depends on the test harness reading the full and exact scope without filtering out needed records.

Therefore, combine it with assertions on state transitions, expected models, and effect sinks.

## 8. Property-based and model-based testing

**Property-based testing** generates many inputs or operation sequences to test a general property. **Model-based testing** uses a reference model to predict valid behavior.

For inventory, the model may only need:

~~~text
fixed capacity
set of holds with quantity, owner, and status
actor and scope relationships
known outcomes of each intent
~~~

The model does not need to mirror production table schemas, SQL, or locking algorithms. It can compute availability in memory by subtracting `ACTIVE` and `CONFIRMED` sums from `K`.

### 8.1. Generating operations to reach deep states

A generator choosing random IDs usually produces mostly not-found errors. It rarely reaches scenarios like releasing after confirmation or retrying after a lost response.

Intentionally generate:

- Valid operations to build up state.
- Boundary values: 0, 1, exact available, above available, and near numeric type limits.
- Operations on `ACTIVE`, `CONFIRMED`, and `RELEASED` holds.
- Repeated requests with the same key and new requests with the same business reference.
- Same-principal, cross-principal, and cross-tenant actors.
- Times before expiry, right at contract boundary, and after expiry.
- Sequences mutating a condition between check and execution.

Do not hardcode one generation ratio for every system. Observe whether the generator actually reaches key states and combinations.

### 8.2. Comparing step-by-step outcomes against the model

A general test loop:

~~~text
1. Create fresh fixture and matching initial model.
2. Generate command with actor context.
3. Compute allowed outcomes from the model.
4. Invoke the system.
5. Classify outcome as definite or unknown.
6. Verify contract and update model once effect is known.
7. Read state at an appropriate observation point.
8. Compare with model and assert invariants.
9. Repeat for next command.
~~~

Do not treat a timeout as a rejection. The request may have committed. For unknown outcomes, use the key or stable identifier to query, wait controllably, or retain possible branches in test history until resolved.

If the model always updates on success responses without comparing against real state, it can miss an API reporting success while failing to create a hold. If the model treats every error as no-effect, it can report false positives after a lost response.

### 8.3. Save seeds and shrink failing sequences

On failure, capture seed, command sequence, actors, logical times, and injected faults. Reporting merely "random test failed" is insufficient for investigation.

You can shrink the sequence to find the fewest steps still reproducing the bug. Preserve necessary dependencies: do not delete the step creating a hold and turn a concurrency bug into a not-found error.

Use symbolic references in history, such as the hold created at an earlier step, instead of depending on randomly assigned IDs. That makes reproduction and shrinking much more stable.

## 9. Deliberate concurrency testing

Baseline scenario: stock has `K = 10`; two requests with distinct intents both try to hold 7.

Under conditions with no infrastructure failures, no other operations, and controlled expiration timing:

~~~text
Only one request is granted 7.
The other request is not granted an extra 7.
Final state: A=3, H=7, S=0.
~~~

This tests both no over-allocation and that the system does not baselessly reject both.

### 9.1. Java harness skeleton for two contending requests

The snippet uses a hypothetical test harness. `fixture.client(0)` and `fixture.client(1)` must traverse independent requests or database sessions; fixture and response types are not implemented here.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

void doesNotOverReserveUnderContention() throws Exception {
    var fixture = freshInventoryFixture(10);
    var ready = new CountDownLatch(2);
    var start = new CountDownLatch(1);
    var pool = Executors.newFixedThreadPool(2);

    try {
        var first = pool.submit(() -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Start gate timed out");
            }
            return fixture.client(0).reserve(7, "intent-1");
        });

        var second = pool.submit(() -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Start gate timed out");
            }
            return fixture.client(1).reserve(7, "intent-2");
        });

        if (!ready.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Workers did not become ready");
        }
        start.countDown();

        var firstResult = first.get(10, TimeUnit.SECONDS);
        var secondResult = second.get(10, TimeUnit.SECONDS);
        int accepted = (firstResult.accepted() ? 1 : 0)
                + (secondResult.accepted() ? 1 : 0);

        if (accepted != 1) {
            throw new AssertionError("Expected exactly one accepted reservation");
        }

        var snapshot = fixture.readConsistentSnapshot();
        InventoryInvariant.assertConsistent(snapshot);

        if (snapshot.available() != 3
                || snapshot.held() != 7
                || snapshot.sold() != 0) {
            throw new AssertionError("Unexpected state after contention");
        }
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
~~~

Timeouts only bound the test example duration; harnesses must tune them to the environment and properly clean up requests, transactions, and resources on errors.

### 9.2. Starting together does not guarantee a specific interleaving

Latches give two requests a chance to overlap. They do not prove both read the same stale data before writing.

If you need to reproduce a specific race, use coordination points in the harness or controlled fault injection at the proper spot. Record execution history to verify the intended interleaving actually occurred.

Do not place a barrier requiring both threads to pass at a spot where thread 1 already holds a lock blocking thread 2 from reaching the barrier. That causes a test-induced deadlock.

Repeating runs across varied execution schedules improves bug-finding odds, yet does not replace understanding concurrency mechanics. One passing run does not prove all interleavings are safe.

### 9.3. Confirming and releasing the same hold

Another critical case is two threads targeting the same `ACTIVE` hold:

~~~text
Thread 1: confirm sale.
Thread 2: release or expire.
~~~

Only one terminal transition may win. If `CONFIRMED` wins, the quantity must move to `S` and not simultaneously return to `A`. If `RELEASED` wins, confirmation must not create a sale or unauthorized shipping command.

Verify final states, totals, and effect commands. Totals can still balance if two bugs cancel each other out, so do not skip semantic assertions.

## 10. Safety properties and temporal properties

Some properties forbid bad things from happening. Others require valid work to eventually make progress.

| Category | Example | Conditions to specify |
| --- | --- | --- |
| Safety | Never allocate beyond K; never confirm a released hold | Commit boundary and authoritative source |
| Liveness | Expired holds get processed; pending commands get reconciled | Active workers, available infra, test bounds |
| Bounded-effect count | One decision produces only permitted command count | Business identity and receiver contract |
| Convergence | Projection eventually matches source once events finish | Observation point and queue-drain conditions |

Do not invoke "eventual consistency" to allow overselling at an immediate decision point. Likewise, do not demand an async projection match at every instant if its contract only requires convergence.

A test waiting up to a time bound provides evidence only under those run conditions. It does not mathematically prove the system always progresses in every future scenario.

### 10.1. Checking concurrent histories when an action must appear atomic

For a reservation API with an atomic contract, record start times, end times, intent identifiers, and outcomes. Then verify whether a sequential ordering of operations exists matching the sequential model:

- An operation finishing before another starts must precede it in the valid ordering.
- Overlapping operations may be ordered in any way that preserves model and outcomes.
- Operations with unknown outcomes must not be assumed non-existent.
- Identity and authorization of each operation must still be checked.

This style of reasoning is commonly used when checking linearizability of an API. A checker evaluates only collected histories against the provided model; it does not prove all possible histories are valid.

Do not impose a single atomic point across an entire multi-service workflow if the real contract involves pending states and compensation. Check local properties, transition rules, and convergence conditions matching the architecture.

## 11. Fault injection, retries, and external effects

Many violations never appear on the happy path. Intentionally induce defined stops or lost responses.

| Injection point | Risk | What to verify |
| --- | --- | --- |
| Before transaction commit | Partial changes saved | No partial holds or counters committed |
| After commit, before response | Client doesn't know it succeeded | Lookup or retry with same intent finds exact outcome |
| After commit, before event publish | Downstream task lost | Intent persists in outbox and processes per contract |
| After external send, before receiving response | Effect occurred but internal state unaware | Does not create new intent or wrongly release entitlement |
| On worker restart | Reprocesses message | Does not multiply external effects beyond permitted count |
| On duplicate event delivery | Updates counters twice | State and quantities change only validly |
| On out-of-order events | Regresses state | Stale event does not resurrect finalized entitlement |
| When expiry races with confirmation | Both sells and returns to available | Only one terminal transition wins |
| When expiry only deletes record | Hold counter not updated | Summary and detail data still match |

### 11.1. Timeout is an unknown state, not proof of rollback

In tests, let the server commit then drop the response. If the client retries with the same intent, the system must return or retrieve the outcome per contract without creating another hold.

When testing external commands, simulated providers must be able to record an effect and then drop the response. If a mock always throws before any effect, tests miss the most dangerous window.

A fake provider can store command identifiers, delivery counts, and business effect counts. Network call counts may exceed one while effect counts must stay within permitted bounds.

Such capabilities must mirror the contract under test. If the external party lacks deduplication or lookup support, do not design a fake stronger than reality and conclude the system is safe.

### 11.2. Inventory confirmation and payment are not necessarily one shared transaction

If payment and inventory live in separate services, a failure can leave the system in a valid intermediate state such as reconciling or compensating.

Specify which invariants must hold immediately, such as never overselling stock, and which properties are resolved by subsequent workflows, such as routing a capture without completed order to proper handling.

Do not assert that every column across all services changes simultaneously if the architecture provides no such boundary. Conversely, do not use future compensation to excuse committing the same unit of stock to two customers beyond product limits.

### 11.3. Time must be controllable

Expiration tests should use a controllable clock and explicit job triggers. Test before deadline, at the contract-significant boundary, and after deadline.

Avoid sleeping briefly and hoping a scheduler ran. Also do not swap a fake clock while leaving one component reading wall-clock time.

When expiry and confirmation contend, the oracle must use authoritative state and the accepted ordering. Reaching the timestamp does not prove the release transaction completed.

## 12. Testing other security invariants with the same method

The inventory example teaches the mechanics. Other assets require matching oracles and state.

| Invariant | How to construct scenarios | Evidence to inspect |
| --- | --- | --- |
| Actor cannot act outside authorization | Mix actors, tenants, and IDs with different relationships | Data, states, and responses do not leak/expand access |
| Execution price matches decision | Alter quantity, address, or quote data after confirmation | Price snapshot, captured amount, and decision |
| No self-approval when forbidden | Same identity across multiple roles or requests | Real identity, requester–approver relation |
| Approval covers only approved content | Alter amount, recipient, or target object | Binding, revision, and execution command |
| Refunds never exceed entitlement | Split, use new keys, send concurrently | Refunded, held, and per-transaction allocation |
| Retries do not expand entitlements | Same key, different keys, multiple workers | Intent, decision, commands, and external effects |
| Revocation takes effect in proper scope | Revoke while queued or executing | Revisions, authorization boundary, and outbound tasks |
| Admin cannot self-expand authority | Edit policy then publish or roll back | Content approval, version, and real actor |

Do not use the same arithmetic oracle for every property type. Object authorization needs relationship facts; approval needs content and identity; external effects need receiver evidence.

A valid sum does not prove the recipient is right. A valid unique constraint does not prove the amount is right. Test suites must preserve necessary independent properties.

## 13. Making tests reliable and reproducible

### 13.1. Fixtures must have explicit assumptions

Each test should know:

- Initial data and isolation scope.
- Necessary tenants, actors, relationships, and credentials.
- Which background jobs are enabled or controlled.
- Clock and queue state.
- Transaction configuration and instance count involved.
- How external interactions are simulated.

Two tests sharing one SKU or idempotency key can break each other. Conversely, accidentally sharing one connection and transaction across two threads can serialize concurrency tests.

When a request times out, test teardown must stop or await tasks, roll back open transactions, and release resources before reusing fixtures. Do not wipe data while a request can still commit in the background.

### 13.2. Distinguish product bugs from observation bugs

Classify failures with evidence:

- Invariant genuinely broken.
- Oracle used wrong model or wrong scope.
- Snapshot stitched multiple points in time.
- Harness failed to produce expected interleaving.
- Fixture interfered with by another job or test.
- Test infrastructure failed scenario conditions.

Never label a concurrency bug "flaky" and ignore it. Likewise, never alter production merely to fit an assertion built on faulty assumptions.

### 13.3. Verify the oracle is sensitive enough

Feed the oracle intentionally invalid snapshots—such as mismatched sums, counter-detail drift, or duplicate IDs—to confirm it catches the expected discrepancy classes.

For state tests, verify that a simulated bug at the proper boundary actually fails assertions. The goal is knowing tests can observe bad behavior, not duplicating implementation line by line.

If the oracle passes even on clearly violating inputs, running thousands of random sequences adds no value.

## 14. Reporting evidence and limitations

An invariant test report should state:

~~~text
Property:
  What must hold and applicability scope.

Scenario:
  Actors, operations, initial data, and injected faults.

Observation point:
  Consistent snapshot, post-commit, post-queue processing, or across history.

Results:
  Verified state facts, identities, quantities, and effects.

Environment scope:
  Database, instance count, and simulated external contracts.

Limitations:
  Untested interleavings, write paths, or adjustment types.
~~~

If a counterexample is found, shrink it to a short reproducible sequence and add it to the appropriate regression suite.

After fixing, run tests touching that property and affected paths. If new changes, failures, or unresolved assumptions arise, expand scope accordingly. There is no need to loop endlessly over a stable suite just to inflate run counts.

Passing results show observed cases match the model. They do not prove all inputs, all execution schedules, or all out-of-contract effects are safe. Combine them with constraint design, write-path audits, and operational reconciliation.

## 15. Mistakes that drain value from invariant testing

| Mistake | What is missed | Correction |
| --- | --- | --- |
| Checking only HTTP 200 or exceptions | Real state and committed effects | Read authoritative source and effect sinks |
| Oracle calls the same production logic | Both sides share the same bug | Use simple reference model or independent verification source |
| Checking only one total | Wrong recipient, state, or canceling errors | Check relationships and semantics of each component |
| Running sequentially to test races | No real contention | Use independent requests and deliberate coordination |
| Using sleep as a correctness condition | Depends on scheduler and host load | Controllable clocks, latches, and completion signals |
| Treating every error as rollback | Misses commit followed by lost response | Classify unknown outcomes and resolve by intent |
| Scattered snapshot reads | Creates phantom state across multiple times | Consistent snapshot or controlled quiesced point |
| Random runs without seed and history | Cannot reproduce or shrink | Record seed, commands, actors, and injected faults |
| Mocks to prove data locking | Lacks real transaction semantics | Integration tests with representative storage |
| Calling it valid because it matched at the end | Earlier wrong effect may have occurred | Inspect history and mandatory invariant checkpoints |
| One pass suffices for all schedules | Evidence scope too narrow | Combine targeted interleavings with mechanism verification |
| Accepting tests that reject everything | Safe only, fails functionality | Check postconditions and progress under stated conditions |

## 16. Self-check exercises

### Exercise 1: sum equals 10 yet still wrong

After releasing a hold of 3, the system moves 3 from `H` to `S` instead of `A`. The sum `A + H + S` still equals `K`.

**Hint:** A single conservation invariant misses bugs. You need the release postcondition, `RELEASED` status, `ACTIVE` sum versus `H`, and `CONFIRMED` sum versus `S`. Without a sale confirmation, `S` must not increase in this model.

### Exercise 2: are two requests concurrent yet?

A test sends the second request after the first returns. Both behave properly and the team concludes races are prevented.

**Hint:** This is sequential testing. You need independent requests or sessions with time overlap, and when needed, coordinated specific interleavings. A passing run does not prove every schedule is safe.

### Exercise 3: timeout followed by growing state

A hold request for 2 times out. The test immediately asserts no new hold exists, yet the database contains an `ACTIVE` hold of 2.

**Hint:** Timeout does not prove the request failed to commit. Resolve using the same intent or key, verify exactly one outcome, and ensure retries create no extras. Asserting "no effect" is valid only when contract and evidence confirm definite rejection.

### Exercise 4: skewed snapshot while job runs

The test reads `A`, a job confirms a hold, then the test reads `H` and `S`. The resulting sum differs from `K`.

**Hint:** This may stitch multiple timestamps. Before concluding production is buggy, obtain a consistent snapshot or controlled observation checkpoint. Only then cross-check state and history to decide whether a real violation occurred.

## 17. Key takeaways

Invariant testing starts with a precise property, clear scope, and defined observation checkpoints. Suites must verify state, state transitions, permissions, and effect counts under the business model.

Oracles must be independent enough to detect bugs, observed facts must be consistent, and contention or failure cases must genuinely be induced. Generated sequences, reference models, integration tests, and simulated sinks complement one another.

The core question is: **Which sequence of operations can break a business protection condition, and can the test suite observe that violation at the right place and time?**
