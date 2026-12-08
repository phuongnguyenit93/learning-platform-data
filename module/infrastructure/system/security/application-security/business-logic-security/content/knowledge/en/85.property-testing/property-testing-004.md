# Quota conservation property

A system can reject every over-limit request when checked individually yet still be abused through sequences of valid operations: reserving quota and cancelling twice, committing after a reservation has expired, resending a request with side effects, or returning quota to the wrong period. Such bugs conjure new usage entitlements even though the user was never granted more.

In the **Property Testing** chapter of the Business Logic Security module, the quota conservation property expresses business limits as a verifiable relationship across many states and command sequences. Instead of asking only "was this request blocked?", we ask: **where did every existing unit of entitlement come from, what state is it currently in, and was it double-counted or lost outside the rules?**

## 1. Objectives and scope

This lesson aims to build the ability to:

- Define quota and counting units precisely before writing properties.
- Model available, reserved, and consumed quota.
- Generate both valid and abusive operation sequences to discover counterexamples.
- Build an oracle independent of how the application stores counters.
- Verify idempotency, state machines, object-level permissions, and transaction boundaries.
- Extend testing to multiple tenants, quota periods, and concurrent operations.
- Shrink a failing sequence into an explainable regression example.

The running example is a notification-sending quota within a period. A tenant is allocated at most `L` units; each unit permits one send per business definition. The application can pre-reserve multiple units for a send batch, confirm consumption, or return unused reserved units. There is no transfer or refund of consumed units in the base model.

This is a learning model. Concurrent seat quotas, rate limits over sliding windows, and payment budgets have different semantics. You must choose the right units, states, and boundaries before applying formulas.

## 2. Understanding what is conserved

### 2.1. Quota is a scoped usage entitlement

A quota bucket must identify its full scope, for example:

```text
BucketKey = tenantId + subjectId + resourceType + periodId
```

Where:

- `tenantId` prevents entitlements of different organizations from mixing.
- `subjectId` identifies the quota subject if quota is not solely tenant-level.
- `resourceType` identifies the entitlement type, such as sending notifications or exporting reports.
- `periodId` identifies the granted period, such as a billing/contract cycle with clear time boundaries.

Quota units must be consistent. Do not add "number of send batches" to "number of notifications". If a batch has 20 notifications and needs to reserve 20 units, counting reservation rows only tells you one record exists, not how much quota was reserved.

A client may request a quantity; the server must still determine the caller, the permitted bucket, and the quantity calculation rule. Never treat an arbitrary `tenantId` in the payload as proof that the caller is authorized.

### 2.2. Three buckets in the base model

For a bucket with a fixed limit in a period:

| Symbol | Meaning |
|---|---|
| L | Total units granted to the bucket for the period |
| A | Available units eligible for new reservations |
| R | Units currently held in ACTIVE reservations |
| C | Units recorded as consumed |

Conservation property:

```text
A + R + C = L
A >= 0
R >= 0
C >= 0
```

Initial state:

```text
A = L
R = 0
C = 0
```

Reserving `q` units moves `q` from `A` to `R`. Committing moves `q` from `R` to `C`. Cancelling or expiring a reservation returns `q` from `R` to `A`. Those operations do not themselves change `L`.

### 2.3. Conservation does not mean the entire business logic is right

If an unauthorized actor reserves another tenant's quota, the equation can still hold. If the application increments both `A` and `L` to cover up an over-release, the equation can also hold if the oracle blindly trusts values reported by the application.

Therefore, the property suite must combine:

1. Quantity conservation within the right bucket.
2. Non-negativity and staying within policy limits.
3. State transitions and transferred amounts matching the accepted command.
4. No effect when a command is rejected.
5. Authorization and isolation across buckets.
6. Resending the same intent produces no extra effect.
7. Consumed quantity matches side effects at the defined boundary.

A service that rejects every command preserves the equation yet fails functionally. You must also verify liveness/progress conditions: a valid reserve command with an authorized caller, open bucket, and `q <= A` must be accepted in a sequential scenario free of infrastructure faults.

## 3. Reservation state machine

Each reservation in the model has:

```text
reservationId
bucketKey
ownerId
quantity > 0
expiresAt
status = ACTIVE | COMMITTED | RELEASED | EXPIRED
```

Relationship with counters:

```text
R = sum of quantities of ACTIVE reservations in the bucket
C = sum of quantities of COMMITTED reservations in the bucket
```

This model does not delete COMMITTED records and has no un-consume operation. If the application compacts records, the oracle must have an equivalent history source; `C` cannot be inferred solely from remaining rows after history has been purged.

### 3.1. State transition and delta table

| Command | Key conditions | Next status | Deltas to A, R, C |
|---|---|---|---|
| Reserve(q) | Authorized, q > 0, q <= A, bucket open | Creates ACTIVE | -q, +q, 0 |
| Commit(id) | Authorized, ACTIVE, not yet expired | COMMITTED | 0, -q, +q |
| Release(id) | Authorized, ACTIVE | RELEASED | +q, -q, 0 |
| Expire(id) | Authorized worker, ACTIVE, expired | EXPIRED | +q, -q, 0 |
| Replay(operation) | Same scope, key, and already applied intent | Keeps existing state | 0, 0, 0 |
| Invalid command | Fails contract conditions | Quota state unchanged | 0, 0, 0 |

`COMMITTED`, `RELEASED`, and `EXPIRED` are terminal states in the base model. The same reservation cannot both be consumed and return quota.

### 3.2. Locking down the time policy

To avoid ambiguity in the oracle, specify:

- A reservation is valid to commit when `now < expiresAt`.
- At `now == expiresAt`, commit is rejected.
- `AdvanceTime` alone does not automatically return quota. An expired reservation remains counted in `R` until a valid `Expire` or `Release` operation changes its status.
- The `Expire` worker processes only `ACTIVE` reservations with `now >= expiresAt`.
- `Release` can cancel an `ACTIVE` reservation even if expired; a subsequent `Expire` must not return extra quota.

This temporarily holds quota for expired reservations not yet reclaimed by the worker. That is a conservative choice regarding availability, never granting extra quota. If the product requires lazy reclamation upon read or reserve, the model must explicitly capture that reclamation step.

Do not implicitly mix two rules: dropping expired reservations from `R` as soon as time changes without adding them back to `A`. Then the oracle itself would lose quota.

## 4. From concrete examples to general properties

### 4.1. A small example to validate the model

With `L = 10`:

| Step | Command | A | R | C |
|---|---|---:|---:|---:|
| 0 | Initialize | 10 | 0 | 0 |
| 1 | Reserve X, q = 6 | 4 | 6 | 0 |
| 2 | Reserve Y, q = 3 | 1 | 9 | 0 |
| 3 | Commit X | 1 | 3 | 6 |
| 4 | Release Y | 4 | 0 | 6 |
| 5 | Release Y again, new key | 4 | 0 | 6 |

Step 5 must reject due to terminal state or return a contract-permitted no-op. It must not add 3 units back. If `A` became 7, then `A + R + C = 13`, exceeding the initial entitlement.

Checks must run after **every prefix of the sequence**, not only at the end. An over-release bug at step 5 could be masked by a later operation consuming that exact excess, making the final snapshot look harmless if you only check `A >= 0`.

### 4.2. Property across all generated sequences

Let `M` be the reference model, `S` be the system under test, and `commands` be a sequence of commands carrying caller identity, scope, quantity, key, and time.

```text
Initialize M and S from the same fixture-granted valid limit.

For each command:
    M predicts outcome per contract.
    S executes command through the real processing path.
    Compare business result categories.
    Read committed state of S.
    Verify S matches M.
    Verify conservation, non-negativity, state machine, and isolation.
```

You do not need byte-for-byte comparison of every response if responses include timestamps or random IDs. Compare meaningful fields such as result category, quantity, bucket, status, and stable business identifiers after ID mapping.

### 4.3. Additional properties

**Idempotent effect:** an additional valid resend of an already applied operation does not change `A`, `R`, `C` and creates no new business effect.

**Reject without quota effect:** commands with wrong permissions, wrong bucket, invalid quantity, or wrong state do not alter quota projections. Audit logs recording rejected attempts may grow; therefore, do not byte-compare the entire database.

**No terminal resurrection:** a reservation already in a terminal state never returns to `ACTIVE` via replay or stale transition commands.

**Monotonic consumption:** in a model without consumption refunds, `C` never decreases. If `C` can decrease, there must be an explicitly defined valid operation outside the base model.

**Scope isolation:** a sequence of authorized operations on bucket `X` does not alter the quota of an independent bucket `Y`.

**Valid progress:** under sequential conditions with sufficient resources, a valid command must produce the right state transition, rather than merely not breaking the equation.

## 5. Designing an independent oracle

A common mistake is computing:

```text
actualAvailable + actualReserved + actualConsumed == actualLimit
```

and treating that as the entire test. If the application corrupts all four counters in the same way, the test can pass.

The oracle should obtain `L` from the fixture-confirmed quota grant. The model stores reservations by logical identity and computes `R` and `C` from states, rather than copying production counter caches. `A` is derived from `L` minus allocated amounts.

There should be at least two cross-checks:

```text
actualCounterReserved == sum of ACTIVE quantities from authoritative reservation source
actualCounterConsumed == sum of COMMITTED quantities or valid consumption ledger

actualAvailable + modelReserved + modelConsumed == modelLimit
```

And compare each reservation against the model. Matching totals alone can miss quota being attributed to the wrong object.

### 5.1. Do not reuse the production function as the oracle

If production uses a buggy `calculateAvailable()` and the test calls that same function to compute expected values, the test may simply confirm the same mistake.

A reference model should:

- Be small, pure, and favor transparent formulas.
- Not call production repositories or services to decide expected outcomes.
- Have no caching, retries, or parallel execution when testing sequential traces.
- Use numeric representations wide enough for oracle summations.
- Map model IDs to application IDs explicitly.

If the model and application disagree, inspect both; the reference model can also be wrong. A short trace and transition table help arbitrate against the business contract.

### 5.2. Reading consistent snapshots

In sequential tests, wait for the command to finish and read from the authoritative source in a fresh read transaction. Avoid stale caches or lagging replicas causing counters and reservations to reflect two different points in time.

If a background expiration thread runs, control it or bring its tasks into the test schedule. Do not let an out-of-model worker mutate state and then conclude the model is wrong.

For systems updating counters asynchronously, distinguish invariants on the committed ledger from projection convergence conditions. Do not demand instantaneous consistency across every replica, nor use "eventual consistency" as an excuse for an authoritative source over-allocating quota.

## 6. Generating data around business boundaries

Property-based testing is valuable when generators traverse error-prone regions rather than only sampling uniform random numbers.

### 6.1. Generating limits and quantities

Values that should appear frequently:

| Value | Purpose |
|---|---|
| L = 0, 1, 2 | Easily creates exhausted-quota states and small traces |
| q = 0 or negative | Verifies invalid inputs do not increase A |
| q = 1 | Smallest unit |
| q = A | Uses exact remaining balance |
| q = A + 1 | Exceeds boundary by one unit |
| q = L or L + 1 | Tests full-period limit |
| q near numeric type bounds | Catches overflow, conversion, or wrong summation |

If `A` is already at the numeric type maximum, do not compute `A + 1` with overflow-prone addition inside the generator. Use large-number arithmetic for model data, check representation bounds, and then convert to the API's type.

Negative quantities are especially important: code checking only `available >= quantity` can accept a negative quantity and inflate quota when subtracting it. Properties must require `q > 0` and unchanged state on rejection.

### 6.2. Generating target objects and states

Select reservations from multiple groups:

- `ACTIVE` not yet expired.
- `ACTIVE` past deadline but not yet reclaimed.
- `COMMITTED`, `RELEASED`, or `EXPIRED`.
- IDs that have never existed.
- IDs that exist but belong to another caller or tenant.

If a generator picks only valid `ACTIVE` reservations, it barely tests state machine abuse. If it generates only nonsense IDs, it rarely reaches real transition branches.

### 6.3. Generating stateful sequences

A model-driven generator can mix:

```text
Reserve: creates quota allocation pressure.
Commit: consumes held quota.
Release: returns held quota.
AdvanceTime: moves reservations across expiration boundaries.
Expire: simulates reclamation worker.
Replay: repeats an already applied intent.
ConflictingReplay: keeps key while changing semantically meaningful fields.
UnauthorizedCommand: uses a caller lacking permission on the object.
```

Proportions depend on goals. What matters is that the generator can produce sequences like `Reserve → Release → Release`, `Reserve → Commit → Expire`, and `Reserve → AdvanceTime → Expire → Commit`.

For valid commands, the generator may use model state to satisfy preconditions. For intentionally invalid commands, do not drop them with a global filter. Keep those commands to verify the application rejects them without changing quota.

## 7. Java example: checking snapshots with exact summation

The snippet uses Java 17 and JUnit 5 assertions. This is a helper for an integration fixture; the application must supply snapshots from counters and the authoritative reservation source. It does not replace model-based testing of command sequences.

```java
import java.math.BigInteger;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

enum ReservationState {
    ACTIVE, COMMITTED, RELEASED, EXPIRED
}

record ReservationView(
        String id,
        String bucketKey,
        long quantity,
        ReservationState state) {}

record QuotaSnapshot(
        String bucketKey,
        long limit,
        long available,
        long reserved,
        long consumed,
        List<ReservationView> reservations) {}

final class QuotaAssertions {
    private static BigInteger big(long value) {
        return BigInteger.valueOf(value);
    }

    static void assertConserved(
            String expectedBucket,
            long expectedLimit,
            QuotaSnapshot snapshot) {

        assertTrue(expectedLimit >= 0, "Invalid fixture limit");
        assertEquals(expectedBucket, snapshot.bucketKey());
        assertEquals(expectedLimit, snapshot.limit(),
                "Limit must not change without an authorized grant");

        assertTrue(snapshot.available() >= 0, "Negative available");
        assertTrue(snapshot.reserved() >= 0, "Negative reserved");
        assertTrue(snapshot.consumed() >= 0, "Negative consumed");

        Set<String> ids = new HashSet<>();
        BigInteger reservedFromRows = BigInteger.ZERO;
        BigInteger consumedFromRows = BigInteger.ZERO;

        for (ReservationView reservation : snapshot.reservations()) {
            assertNotNull(reservation.id());
            assertTrue(ids.add(reservation.id()), "Duplicate reservation row");
            assertEquals(expectedBucket, reservation.bucketKey());
            assertTrue(reservation.quantity() > 0, "Invalid reservation quantity");
            assertNotNull(reservation.state());

            BigInteger quantity = big(reservation.quantity());
            switch (reservation.state()) {
                case ACTIVE -> reservedFromRows =
                        reservedFromRows.add(quantity);
                case COMMITTED -> consumedFromRows =
                        consumedFromRows.add(quantity);
                case RELEASED, EXPIRED -> {
                    // Held amount returned; no longer in R or C.
                }
            }
        }

        assertEquals(reservedFromRows, big(snapshot.reserved()),
                "Reserved counter disagrees with reservation states");
        assertEquals(consumedFromRows, big(snapshot.consumed()),
                "Consumed counter disagrees with committed reservations");

        BigInteger accounted = big(snapshot.available())
                .add(reservedFromRows)
                .add(consumedFromRows);
        assertEquals(big(expectedLimit), accounted,
                "Quota was created or lost");
    }
}
```

Using `BigInteger` for sums in the oracle avoids overflow in the test's own addition. That does not mean the production API must use the same type; production may use bounded integers, provided it rejects or handles safely before calculations exceed range.

The reservation list must be complete for the model's bucket. If the adapter fetches only the first page or omits `COMMITTED` history, the helper lacks enough information to reconcile. Tests should include cases exceeding one page size to catch adapter bugs or wrong data-source assumptions.

Snapshots must also not be synthesized by computing `reserved = sum(ACTIVE)` inside the adapter and pretending that is the real counter. When production maintains a separate counter, read that separate value to catch disagreements between the counter and detail records.

## 8. Reference model for command sequences

A small model may store only:

```text
fixedLimit
logicalNow
bucketKey
reservations: logicalId -> quantity, deadline, owner, status
appliedOperations: operationScopeAndKey -> intentFingerprint, originalResult
```

The model computes `A`, `R`, `C` from reservations rather than copying how production updates counters. For applied operations, store the original result to simulate replay.

### 8.1. Locking down the example's idempotency contract

So the model and application can be compared, this lesson chooses the policy:

1. Authenticate caller and verify permission to access the relevant bucket or object.
2. Determine operation scope and intent fingerprint.
3. If the key already exists with a different intent, reject with conflict and leave quota unchanged.
4. If the key already exists with the same intent, return the original result without re-applying.
5. If the key does not exist yet, check preconditions and apply the valid command.
6. Only applied operations are stored in the model's result table.

Business rejections are not memoized in this example policy. Thus a `Reserve` previously rejected due to insufficient quota may succeed once quota is returned, if it had no applied operation yet and policy permits retrying. Systems that memoize failures as well must use a corresponding model.

Access to results is governed by current permissions. Do not let a guessable idempotency key become a way to read another tenant's results. If a product permits special historical access permissions, describe and test them explicitly.

The fingerprint must include command type, bucket, target object, and quantity whenever they carry business meaning. Keeping the same key while switching from `Release` to `Commit` must not be treated as a valid replay.

### 8.2. State transition pseudocode

```text
apply(command):
    if caller is unauthorized:
        return FORBIDDEN, leave quota unchanged

    if key already exists:
        if fingerprint differs:
            return IDEMPOTENCY_CONFLICT, leave quota unchanged
        return originalResult, leave quota unchanged

    evaluate command type:
        Reserve(q, ttl):
            require open bucket, q > 0, ttl > 0
            require representable deadline and q <= available()
            create ACTIVE reservation for the right bucket and owner

        Commit(id):
            require reservation exists within allowed scope
            require status == ACTIVE and now < deadline
            transition to COMMITTED

        Release(id):
            require reservation exists within allowed scope
            require status == ACTIVE
            transition to RELEASED

        Expire(id):
            require worker is authorized to process bucket
            require status == ACTIVE and now >= deadline
            transition to EXPIRED

    store fingerprint and result of the applied operation
    return success result
```

The pseudocode uses `INVALID_STATE` for new commands targeting terminal states. An API allowing no-ops may use a different result category, yet the quota delta remains zero. Normalize the contract in the adapter rather than relaxing assertions to "any result goes".

`AdvanceTime` is a harness operation, not a user-facing API to alter system time. It updates the test clock and model time; by itself it records no business operation.

### 8.3. Property execution loop

```text
for each seed in configured set:
    choose L and create an isolated data namespace
    model = fresh pure model with L
    system = fresh integration fixture with the same L
    idMap = mapping from model IDs to application IDs

    loop step within step budget:
        command = generator.next(model, random, step)
        expected = model.apply(command)
        actual = system.execute(mapIds(command, idMap))

        verify result category per contract
        update idMap if Reserve succeeded
        snapshot = system.readCommittedSnapshot()
        verify snapshot matches model
        verify conservation and additional properties
        log command, result, logicalNow, and IDs into trace

    await completion of fixture workers before cleanup
```

This is a design skeleton, not a complete runner. It can be implemented using the project's property-based testing library or a seeded data-generating runner. If a custom runner lacks automatic shrinking, provide a manual reduction step or separate sequence reducer; do not claim shrinking exists merely because random numbers are used.

Each seed needs a fresh fixture. Within one seed, do not reset state after every command, because the goal is to test relationships across steps. Bound step counts, timeouts, and data sizes so a single counterexample cannot hang the pipeline.

## 9. Abuse sequences that must be generatable

### 9.1. Double release

```text
L = 1
Reserve X, q = 1
Release X, operation K1
Release X, operation K2
```

After the first `Release`, `A = 1, R = 0, C = 0`. The second `Release` must not raise `A` to 2. Two different keys are intentional here: request idempotency does not replace reservation state protection.

Also generate a `K1` replay variant. It likewise has no new effect, but tests a different mechanism: the idempotency result store.

### 9.2. Commit after quota has been released

```text
Reserve X, q = 1
Release X
Reserve Y, q = 1
Commit X
```

If `Commit X` still succeeds, quota may have been both re-granted to `Y` and consumed for `X`. Check the final state of `X` and the sum `R + C`, not only `available`.

### 9.3. Expiration and commit

```text
Reserve X, q = 1, expiresAt = 10
AdvanceTime to 10
Expire X
Commit X
```

`Commit` is rejected and quota stays in `A`. Also test the ordering `Commit` before `Expire` at `now = 9`: `Commit` succeeds, and a subsequent `Expire` does not refund the consumed units.

At `now = 10`, a `Commit` arriving before the `Expire` worker runs must still be rejected per the chosen time policy. Until reclaimed, `X` remains `ACTIVE` rather than turning `COMMITTED` just because the worker ran late.

### 9.4. Reusing the same key for a different intent

```text
Reserve q = 1, key K
Reserve q = 2, key K
```

The second command must be rejected as a conflict in that scope, even if `A` still has enough for `q = 2`. If the application returns the old result, the test needs to know whether that violates the payload-mismatch detection contract; do not blindly assume every replay is valid.

### 9.5. Releasing quota of an unowned object

Caller A creates reservation `X`. Caller B, lacking permission on `X`, sends `Release X`.

Quota projections remain unchanged; `X` stays `ACTIVE`. A bug that checks only "caller is logged in" could let B cancel A's work while the conservation equation still holds. Authorization properties catch what conservation alone misses.

## 10. Quota periods, limit grants, and quota transfers

### 10.1. Preventing old reservations from inflating a new period

An easy-to-introduce bug:

1. `X` reserves 5 units in period `P1`.
2. The system starts period `P2` with a new limit.
3. A worker processes expired `X`.
4. Code adds 5 back into the "current" bucket `P2`.

`P2` gains extra quota outside policy, while `P1` is not properly settled. Generators should create operations around period boundaries and assert against the **reservation's original bucket**.

Two periods must have distinct identifiers. Even if an implementation reuses a single counter row and resets it, tests still need a period-separated model to detect updates hitting the wrong data generation.

Policy for reservations spanning period end must be explicit: forbid commit after period close, allow completion on `P1` during a grace window, or transfer held amounts via a recorded transaction. Do not infer this policy solely from calendar dates on a clock.

### 10.2. When limits are topped up or revoked

If limit changes are permitted, replace the constant `L` with the approved effective budget:

```text
EffectiveLimit = InitialGrant + sum(valid Grants) - sum(valid Revokes)
A + R + C = EffectiveLimit
```

`Grant` and `Revoke` commands must have dedicated permissions, deduplication IDs, and a trustworthy ledger. The oracle derives them from model-accepted commands, never trusting a limit field that changes on its own in the snapshot.

In a model forbidding negative quota, `Revoke d` units is valid only when `d > 0` and `d <= A`. It decreases both `A` and `EffectiveLimit` by `d`; it must not strip away `R` or `C` without a policy handling already-incurred obligations.

If the product allows a new limit lower than already-used quota, a dedicated overage/debt model is required. Do not keep `A >= 0` and patch tests to accept arbitrary negative numbers.

### 10.3. Transferring quota between two buckets

When transferring `d` from `X` to `Y`, the combined budget of the involved buckets must remain unchanged, while each bucket's budget changes with an audit trail:

```text
EffectiveLimit(X) decreases by d
EffectiveLimit(Y) increases by d
```

Debit and credit must be atomic or have a modeled in-transit state. If transferred asynchronously, explicitly account for the amount sitting in the intermediate account; do not call a half-finished transfer lost quota, nor ignore double-crediting.

These extensions should have dedicated generators and models once the fixed-quota model is solid. A system-wide sum formula never replaces checking authorization for cross-tenant transfers.

## 11. Bringing concurrency into property testing

Sequential command sequences uncover state machine bugs, but do not prove two concurrent transactions preserve the same invariant.

### 11.1. Two Reserves competing for the remaining balance

Generate initial `A` and two positive quantities `q1`, `q2` such that each individually does not exceed `A` while their sum exceeds `A`. Have two authorized callers reserve using two distinct operation IDs.

For example, `L = A = 10`, `q1 = 6`, `q2 = 6`. Under an all-or-nothing contract, at most one command can succeed; do not split each command into 5.

After all tasks finish:

- The snapshot conserves quota.
- The sum of accepted reservation quantities does not exceed initial available quota.
- The set of outcomes matches a valid sequential processing order.
- The losing request receives a business/conflict outcome per contract; timeouts must not automatically be equated with out-of-quota.

### 11.2. Commit racing with Release or Expire

On the same `ACTIVE` reservation, pair `Commit`/`Release` and `Commit`/`Expire`. One final state transition wins according to timing and valid policy; the other side must not apply a second delta.

The sum equation alone may not suffice. For example, code that sets status to `COMMITTED` while also returning `q` to `A` is caught by reconciling reservations and totals. If code alters `limit` to hide the mistake, `expectedLimit` from the model still catches it.

### 11.3. Comparing against multiple valid serializations

Do not run a sequential model in thread-submission order and force the application to match that exact order. Two overlapping calls may validly resolve in the opposite order.

For small concurrent batches, the oracle can enumerate sequential orderings consistent with observed happens-before relations and check that at least one ordering matches both the results and the final state. If A finished before B was invoked, B-before-A must not be accepted as an explanation.

In a test with synchronization points, document the exact causal relationships the harness actually enforces. A start gate only increases overlap likelihood; it does not guarantee both threads read the same stale `A`.

Every task needs a deadline and error collection. Check conservation only after confirming related transactions have finished; an in-flight request could commit after the snapshot is taken.

## 12. Quota and real-world side effects

The model's `C` must align with a defined business boundary, not just a column incremented for convenience.

In the notification-sending example, you might choose:

- `C` increases when the system accepts a non-cancellable send job per contract.
- Or `C` increases when the delivery provider confirms a billable effect.

The two choices require different state machines for the pending phase. Do not mix them in the same oracle.

If an outbox is used, one consumed operation should have a corresponding logical event per design. A publisher may redeliver the same event multiple times; network delivery count is not identical to consumed entitlement count.

Additional properties may include:

```text
each consumed operation creates only one business effect with a stable identity
a rolled-back operation leaves no committed outbox record for that consumption
redelivering an event creates no extra billable notifications beyond the accepted quantity
retrying after a lost response records no extra consumption or sends outside policy
```

If an external system lacks deduplication and a call returns an unknown outcome, database conservation alone cannot guarantee send-once behavior. Tests must expose indeterminate states and reconciliation mechanisms, rather than assuming a correct local counter proves end-to-end safety.

## 13. Shrinking counterexamples to build regression tests

A property may fail after hundreds of commands. The next goal is to find the smallest sequence that still exhibits **the same class of business violation**.

### 13.1. Example of reducing a double-refund-of-quota bug

The original trace had many reservations, time advances, and retries. After removing unrelated operations, what remains is:

```text
Initial limit: 1

1. Reserve reservation X, quantity 1, operation R1
   Expected: A=0, R=1, C=0
   Actual:   A=0, R=1, C=0

2. Release X, operation U1
   Expected: A=1, R=0, C=0
   Actual:   A=1, R=0, C=0

3. Release X, operation U2
   Expected: INVALID_STATE, A=1, R=0, C=0
   Actual:   SUCCESS,       A=2, R=0, C=0
```

Keeping `U1` and `U2` distinct is crucial. If a shrinker merges them into the same key, the test may enter the replay branch and stop testing terminal-state handling.

This counterexample shows `Release` credited quota first or decoupled state checking from transition. Fixes might use conditional updates and transactions; the regression test should preserve the business expectation without dictating a single implementation approach.

### 13.2. Dimensions that can be shrunk

- Number of commands.
- Number of buckets, tenants, and subjects, if the bug does not depend on isolation.
- Limits and quantities toward small values such as 0 or 1.
- Time intervals to just before, at, or just after deadlines.
- Number of concurrent requests and retry counts.
- Payloads down to the minimal fields still producing the required intent or conflict.

Shrinking a stateful sequence must preserve dependencies. You cannot drop `Reserve X` and treat a "X not found" error as the same counterexample as double-releasing `X`. Re-evaluate the sequence after each reduction and keep only variants that still violate the target property.

For server-generated IDs, traces should use stable logical names mapped at runtime. Copying random IDs verbatim from a failure into a new fixture typically fails to reproduce the same state.

### 13.3. Seeds are not the entire reproduction evidence

Save the seed, generator configuration, model version, command sequence, logical timestamps, scope, and step-by-step outcomes. For concurrency, also save coordination relationships and observed commit/response markers.

A seed can reproduce data generation choices, but does not by itself reproduce OS scheduling, lock ordering, or background workers. Once a race is discovered, convert it into an appropriately coordinated schedule and keep the invariant in a dedicated regression test.

Do not log auth tokens, secret keys, or full notification payloads. Traces need only logical identifiers and minimal business data sufficient for analysis.

## 14. Implementation bugs that properties can catch

| Bug | Sequence or data likely to expose it | Catching property |
|---|---|---|
| Negative quantity accepted | Reserve with q < 0 | Reject without effect, non-negativity, model equivalence |
| Release credits quota before checking status | Reserve → Release → Release with new key | Conservation, terminal state |
| Commit forgets to decrement reserved | Reserve → Commit | Counters match reservations and conservation |
| Commit updates only counter, not reservation | Reserve → Commit → Release | State model, conservation |
| Expire refunds an already committed reservation | Reserve → Commit → AdvanceTime → Expire | C never decreases, no refund of consumed units |
| Replay creates a new reservation | Reserve K → replay K | Single effect per intent |
| Fingerprint omits quantity | Reserve q1 K → Reserve q2 K | Intent conflict detection |
| Idempotency lacks tenant scope | Two tenants use the same key string | Scope isolation, results belong to right bucket |
| Returns quota to current period instead of original period | Reserve P1 → open P2 → Expire P1 | Per-period conservation |
| Mutates limit to rebalance counters | Normal command changes limit | Independent expected limit from model |
| Overflow when summing reservations | Large quantities and sum near type limit | Exact summation, value bounds |
| Forgets permission check on retry | Conflict after permission revocation | Authorization and no effect after rejection |
| Counter and reservation commit separately | Inject failure between the two writes | Atomicity, snapshot matches states |
| Worker processes same event twice | Redelivery or two competing consumers | Idempotent effect, side effects |

A test checking only sums can miss many rows in this table. The value of property testing comes from combining properties and command sequences, not repeating one equation many times.

## 15. Organizing execution and interpreting results

### 15.1. Separating test layers

**Pure model and domain:** run many short sequences to check state transition rules and calculations. Clocks, permissions, and IDs can all be explicitly controlled.

**Database integration:** use real services/repositories, real transactions, and constraints matching the target environment. Seed counts can be smaller, but paths must exercise quota writes, reservations, receipts, and relevant outboxes.

**Concurrency and multi-instance:** focus on command groups contending over the same invariant. Use boundary-generated data combined with purposeful schedules; never assume multiple threads will naturally hit the race window.

**Side effects and recovery:** simulate failures before commit, after commit, after external effects before response, or message redeliveries. The oracle tracks both operations and effects outside the database.

Not every property needs to traverse every layer. Choose the layer containing the components needed to test what is being asserted.

### 15.2. Checking generator coverage

Track which categories actually occurred:

- Limit equal to 0 and equal to 1.
- Exact available reserve and reserve exceeding by one unit.
- `Commit`, `Release`, and `Expire` each accepted in appropriate scenarios.
- Commands targeting terminal states.
- Replays with same intent and conflicting payloads.
- Unauthorized commands and wrong-bucket references.
- Time right at the deadline.
- Multiple periods or multiple tenants if the property claims to cover that scope.

If most commands are rejected because IDs do not exist, high try counts may yield little value. You can configure category coverage requirements so runs missing critical branches are flagged as insufficient test data.

### 15.3. Classifying failures

- **Invariant broken:** evidence of wrong quantities, states, permissions, or side effects.
- **Result contract mismatch:** determine whether the application or the model misinterpreted policy.
- **Incomplete oracle or adapter data:** for example, reading only one page of reservations.
- **Infrastructure error:** missing database, lost connection, or insufficient resources.
- **Unfinished scenario:** timeout, live worker, or indeterminate operation.

The last three categories must never be turned into a "passing property". Nor should every infrastructure error automatically be treated as proof that quota was broken. Preserve the trace and report exactly what was observed.

When a test fails, do not retry the whole sequence until it turns green and discard the earlier result. Save the first seed and trace, shrink the counterexample, and then add a fixed test for the identified bug.

## 16. Practice exercise and checklist

### 16.1. Practice exercise

Build a fixture for a report-export quota with `L = 5`, expiring reservations, and three operations: `Reserve`, `Commit`, and `Release`. Add `AdvanceTime` and `Expire` in the test harness/worker.

Proceed step by step:

1. Write the state transition table and quota equation using the exact unit of one export.
2. Create a pure model storing reservations, clock, and applied operations.
3. Generate sequences containing valid commands, invalid-state commands, invalid quantities, and unauthorized callers.
4. After each step, compare results with the model and check the authoritative snapshot.
5. Add same-key/same-intent and same-key/different-intent cases.
6. Add a second tenant using the same key strings to test isolation.
7. In an isolated buggy variant, make `Release` credit quota when the reservation is already `RELEASED`; demonstrate the property finds a counterexample, then restore the proper mechanism.
8. Shrink the counterexample into a fixed regression test.

Extension: generate two independent `Reserve` commands whose combined quantity exceeds available quota, run them concurrently, and compare against valid model serializations.

Deliverables should include invariants, idempotency contract, expiration policy, generator description, minimal failing trace, and oracle data sources. Simply reporting "ran many seeds" does not prove quota conservation was tested.

### 16.2. Checklist before trusting a property

- [ ] Quota unit and bucket scope are clearly defined.
- [ ] `L` in the model comes from valid entitlement grants, independent of application counters.
- [ ] `A`, `R`, `C` are non-negative and sum to the effective budget.
- [ ] `R` and `C` reconcile against full reservations or ledger.
- [ ] Checked after every prefix of a sequence, not only at the final snapshot.
- [ ] Valid commands must be accepted under stated sequential conditions.
- [ ] Rejected commands do not modify quota projections.
- [ ] Terminal states cannot be reprocessed to gain extra quota.
- [ ] Replays create no new effects; same key with different intent is handled per contract.
- [ ] Caller, tenant, owner, and quota period are tested independently of the sum equation.
- [ ] Clock, expiration worker, and period boundaries are controllable in tests.
- [ ] The oracle does not use overflow-prone addition or production quota functions.
- [ ] Sequences carry logical IDs, seeds, and sufficient trace data to shrink and reproduce.
- [ ] Concurrency tests draw conclusions only after involved tasks finish.
- [ ] External system effects are checked per the true consumption definition.

The quota conservation property turns a business limit into a systematic check: every granted unit must reside in a valid location, every movement must be authorized, and every resent request must preserve existing effects. When combined with state models, authorization checks, and independent oracles, subtle abuse sequences can be caught before becoming a way to manufacture extra entitlements in a real system.
