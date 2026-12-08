# Documenting Contracts, Invariants, and Failure Cases

A Java method named `reserve()` looks straightforward. Yet when stock runs out, does it return `false`, throw an exception, or create a waitlist request? If two threads call it concurrently, could it reserve more items than are available? After an error, is inventory state partially mutated? Just looking at the method name or a few statements is rarely enough to answer.

In the **Documentation** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, documentation adds value when it explains **the guarantees callers are allowed to rely upon**. Good documentation helps make code reliable, understandable, and easy to change: API users know how to call it, code modifiers know what must not be broken, and testers know which expectations to verify.

This lesson focuses on **contracts**, **invariants**, and **failure cases**. These are not three comment styles to fill out for form's sake; they are complementary elements that clarify behavior.

## 1. How Do Contracts, Invariants, and Failure Cases Differ?

| Element | Core Question | Example in a Seat Reservation System |
| --- | --- | --- |
| **Contract** | Which inputs are accepted? Upon completion, what does the caller receive and rely on? | `hold(2)` returns `true` when two seats are successfully held |
| **Invariant** | Which state relationships must hold at defined boundaries? | `available >= 0` and `available + held == capacity` |
| **Failure case** | When it cannot complete as desired, what is reported and what state remains? | Insufficient seats: returns `false`, leaves both counters unchanged |

Common accompanying concepts:

- **Precondition:** a condition the caller must satisfy or the API actively checks before executing. For example, the requested seat count must be positive.
- **Postcondition:** states the guaranteed result and state changes after a termination path. For example, a successful hold reduces available seats by the exact requested count.
- **Class invariant:** generally holds after construction and at public operation boundaries. It does not necessarily hold at every intermediate statement if data is protected from observation during updates.
- **Failure behavior:** clarifies whether rejection is an expected business result, an invalid-call exception, a technical error, or an unconfirmed state.

API documentation that merely says "may throw an exception" is insufficient, because the caller still does not know **which exception**, **when**, **what partial work may have happened**, and **whether retrying is safe**.

### 1.1. Frame the Contract From the Consumer's Perspective

Before writing documentation, try answering:

1. Who is the caller and what kind of data do they need to know?
2. Do valid inputs have units, boundaries, `null` rules, or cross-field constraints?
3. On success, what return value, data, and side effects are promised?
4. On failure, what result is returned and what state is preserved?
5. Which invariants must hold before/after the call, and who owns them?
6. Is the guarantee scoped to one object, one DB transaction, or an entire multi-service workflow?
7. Can concurrency, timeouts, and retries alter how the result is interpreted?

A contract can be short if the rules are simple. However, a call that collects payment or writes critical data usually requires more than a one-line comment.

## 2. Documentation Should Describe Promises, Not Just Narrate Code

Compare two comments:

```java
// Check count then decrease available seats.
```

and:

```java
// If enough seats are available, hold exactly count seats and return true.
// If insufficient seats, return false and leave state unchanged.
// count <= 0 is rejected with IllegalArgumentException.
```

The first repeats **how it is implemented**, which can go stale when the algorithm changes. The second describes **verifiable behavior** and usually stays true across a contract-preserving refactor.

| Less Helpful Comment | Contract-Carrying Comment |
| --- | --- |
| "Function uses a loop to compute sum." | "Result is the sum of valid elements; `null` input is rejected." |
| "Calls repository to save order." | "Upon returning successfully, order persistence has been acknowledged by the repository per its contract." |
| "Throws error if invalid." | "When `count <= 0`, throws `IllegalArgumentException` without mutating state." |
| "Method is `synchronized`." | "Operations on the same instance do not interleave; `snapshot()` never observes intermediate state." |

Comments explaining **why** a technique must be used are also valuable, especially for non-obvious decisions. However, documentation must not promise capabilities the actual technique does not provide: `synchronized` on a single object does not synchronize shared data across multiple JVMs.

## 3. End-to-End Scenario: Seat Inventory for a Classroom

Consider a simple seat-holding object with three quantities:

- `capacity`: fixed non-negative capacity.
- `available`: seats still available to hold.
- `held`: seats held and not yet released.

Desired invariants:

```text
capacity >= 0
available >= 0
held >= 0
available + held == capacity
```

The object only manages **seat counts**; it does not yet manage student identities, reservation IDs, payments, a database, or multiple servers. Explicitly stating this scope prevents readers from assuming `release(1)` checks seat ownership.

### 3.1. Write the Contract Table Before Implementing

| Operation and Condition | Result | Postcondition |
| --- | --- | --- |
| Construct with `capacity >= 0` | Creates object | `available = capacity`; `held = 0` |
| Construct with `capacity < 0` | `IllegalArgumentException` | No valid object created |
| `hold(count)` with `count <= 0` | `IllegalArgumentException` | State unchanged |
| `hold(count)` with `0 < count <= available` | `true` | `available -= count`; `held += count` |
| `hold(count)` with `count > available` | `false` | State unchanged |
| `release(count)` with `count <= 0` | `IllegalArgumentException` | State unchanged |
| `release(count)` with `count > held` | `IllegalStateException` | State unchanged |
| `release(count)` with `0 < count <= held` | Completes normally | `available += count`; `held -= count` |
| `snapshot()` | Snapshot of the three values | Does not mutate state |

**Insufficient seats** is a business rejection represented by `false`. **Non-positive count** is an invalid input, so it is represented by an exception. Mixing both cases into a single `false` makes it hard for callers to show accurate messages and make right decisions.

### 3.2. Expressing This in Java API via Javadoc

The example below uses Java 17, file `SeatInventory.java`:

```java
package com.example.documentation;

/**
 * Manages available and held seat counts within a single object.
 *
 * <p>Invariants at public operation boundaries:
 * capacity >= 0; available >= 0; held >= 0;
 * available + held == capacity.
 *
 * <p>Public operations on the same instance are synchronized.
 * Does not guarantee consistency across multiple JVMs or a database.
 * Does not track the owner of individual held seats.
 */
public final class SeatInventory {
    private final int capacity;
    private int available;
    private int held;

    /**
     * Initializes the inventory with all seats available.
     *
     * @param capacity non-negative capacity
     * @throws IllegalArgumentException if capacity is negative
     */
    public SeatInventory(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException(
                    "capacity must be non-negative");
        }
        this.capacity = capacity;
        this.available = capacity;
        this.held = 0;
    }

    /**
     * Attempts to hold the requested number of seats.
     *
     * <p>On success, available decreases by count and held increases
     * by count. When insufficient seats exist, returns false without
     * mutating state. All paths preserve class invariants.
     *
     * @param count number of seats to hold; must be positive
     * @return true if held successfully, false if insufficient seats
     * @throws IllegalArgumentException if count is not positive;
     *         state remains unchanged
     */
    public synchronized boolean hold(int count) {
        if (count <= 0) {
            throw new IllegalArgumentException(
                    "count must be positive");
        }
        if (count > available) {
            return false;
        }

        available -= count;
        held += count;
        return true;
    }

    /**
     * Releases held seats.
     *
     * <p>On success, available increases by count and held decreases
     * by count. If rejected, state remains unchanged.
     *
     * @param count number of seats to release; must be positive
     * @throws IllegalArgumentException if count is not positive
     * @throws IllegalStateException if count exceeds held
     */
    public synchronized void release(int count) {
        if (count <= 0) {
            throw new IllegalArgumentException(
                    "count must be positive");
        }
        if (count > held) {
            throw new IllegalStateException(
                    "not enough held seats");
        }

        held -= count;
        available += count;
    }

    /** Returns a consistent snapshot without mutating the inventory. */
    public synchronized Snapshot snapshot() {
        return new Snapshot(capacity, available, held);
    }

    /** Immutable value-only result that does not expose internal state. */
    public record Snapshot(int capacity, int available, int held) {}
}
```

Why does the code match the contract?

1. The constructor does not create a valid object with negative capacity.
2. `hold` only updates when `0 < count <= available`. Because `held + count <= capacity`, addition cannot exceed `Integer.MAX_VALUE`, and subtraction yields no negative value.
3. `release` only updates when `0 < count <= held`. Because `available + count <= capacity`, the result stays within integer bounds.
4. Error cases are detected **before mutating state**, guaranteeing "unchanged" state for the specified errors.
5. All three `synchronized` methods use the same instance lock. Reading via `snapshot()` cannot observe the two assignments mid-way through a `hold` or `release` call on the same object.

The invariant `available + held == capacity` may **temporarily fail between the two internal assignments** in `hold` or `release`; what is guaranteed is that it holds at observable public operation boundaries in the model above. Do not replace this statement with "the invariant holds on every line of code" if the implementation does not actually have that property.

### 3.3. Documentation Must Also State What Is Not Guaranteed

`SeatInventory` does not promise:

- Data survives after the process terminates.
- Two servers can hold seats from the same inventory without conflicts.
- Each `hold(1)` call automatically has a deduplication identifier.
- The caller of `release(1)` is the rightful owner of a held seat.
- Notifications, DB writes, or payments happen after a successful hold.

These guarantees must appear in the **contract of a higher-level component** if the product needs them. Explicitly stating limits is usually far more useful than a sweeping claim like "this class is completely thread-safe in all situations".

## 4. Invariants Should Be Recorded at the Right Ownership Level

Invariants are not only for Java classes. They can apply to a value, a set of records, or an entire business workflow.

| Level | Example | Where Expressed and Verified |
| --- | --- | --- |
| Value | `discountAmountVnd >= 0`; `discount <= subtotal` | Data type contract, validation, and unit tests |
| Object | `available + held == capacity` | Class Javadoc, state management code, and unit tests |
| Database | Each student has at most one active enrollment per class | Business rules, unique constraints, and integration tests |
| Business flow | Do not charge twice for the same `paymentRequestId` | API contract, idempotency design, and concurrency tests |
| Multi-service | Confirmed charges must have a corresponding reconciliation state | State specs, runbooks, events, and recovery tests |

A complete invariant description should include **identifier**, **condition**, **scope**, **guarantee timing**, **owner**, and **verification evidence**:

```text
Invariant I-01
Condition: 0 <= available, 0 <= held,
           available + held == capacity.
Scope: a single SeatInventory instance within one JVM.
Timing: after successful construction and after each public call
        completes or is rejected per contract.
Owner: SeatInventory.
Allowed mutating operations: hold(), release().
Evidence: state unit tests and concurrency tests.
```

This example separates **describing what must hold** from code details currently using `synchronized`. If the implementation later changes to a different construct while keeping the same contract, the invariant and tests can still serve as the baseline.

### 4.1. Invariant Boundaries in Distributed Systems

A transaction within one database can maintain relationships among records in that transaction, yet cannot automatically protect state at an external payment provider. Similarly, a JVM lock only guards access through that lock, not two instances across two servers.

Therefore, distinguish:

- **Local invariant:** guaranteed by a single type, object, or transaction.
- **Cross-component invariant:** requires linked contracts across multiple components.
- **Eventual condition:** may temporarily not hold while an asynchronous process is recovering, but must be restored within a defined scope/timeframe.

If an invariant can be temporarily violated, documentation must state **which intermediate states are permitted**, who performs recovery, and how failure to recover is detected.

## 5. Documenting Failure Cases as a Behavior Matrix

A useful error table needs to answer four things: **when triggered**, **how reported**, **what state remains**, and **what the caller should do**.

### 5.1. Failure Matrix for `SeatInventory`

| Code | Case | Published Result | State After Failure | Next Action |
| --- | --- | --- | --- | --- |
| F-01 | Negative capacity at construction | `IllegalArgumentException` | No valid object created | Fix configuration |
| F-02 | `hold(count)` with `count <= 0` | `IllegalArgumentException` | Unchanged | Fix caller input |
| F-03 | `hold(count)` when seats insufficient | `false` | Unchanged | Inform out of seats or choose another count |
| F-04 | `release(count)` with `count <= 0` | `IllegalArgumentException` | Unchanged | Fix count |
| F-05 | `release(count)` exceeds held seats | `IllegalStateException` | Unchanged | Check state before releasing |

The table clarifies that a `false` return **is not** a network error, exception, or uncertain state. This matters when a class is used in an API: the HTTP layer can map insufficient seats to an appropriate business rejection response without mistaking it for an infrastructure failure.

### 5.2. Do Not Assume Every Exception Means "Nothing Happened"

Consider an ordering API that also calls a DB, an inventory service, and an email service. If the connection drops after the database commits, the client may receive a timeout even though the order was created. Documentation must distinguish:

| Scenario | What Can Be Guaranteed? | What Must Be Clarified to the Client |
| --- | --- | --- |
| Invalid data before processing starts | Order not created per contract | Return error and fix input |
| Out of stock, order not created | Rejection confirmed, committed side effects not applied | Can change selection or retry per policy |
| DB transaction rolled back cleanly | Changes within the transaction are reverted | Side effects outside the DB handled separately |
| DB committed but response lost | Order may have been created without client knowing | Query status by request ID |
| Email fails after order creation | Order may exist, email unconfirmed | Resend notification per policy; do not create a new order |

Every scenario must have a **guarantee scope**. "DB rollback" does not mean already-sent emails are recalled. "Timeout" does not mean the request definitely failed. When the outcome is unknown, a `PENDING` or `UNKNOWN` status may be more accurate than reporting "nothing happened".

### 5.3. Strong, Basic, and Partial-Success Guarantees

Failure guarantees can be described as:

- **Strong guarantee:** errors within the stated scope leave observable state identical to before the call. `hold` and `release` in the example provide this guarantee for their defined rejection cases.
- **Basic guarantee:** invariants still hold, though partial side effects may have occurred. For example, 7/10 records imported and the 3 failed records clearly reported.
- **Unknown state:** the caller cannot tell whether the operation applied, typically due to lost network responses. There must be a query or reconciliation mechanism.

Do not promise "every `Throwable` leaves state untouched" when you have only checked `IllegalArgumentException`. Severe errors like process termination or `OutOfMemoryError` may fall outside the guarantee model.

## 6. Turning Contracts Into Traceable Tests

Documentation needs evidence to catch broken implementations. Yet a few assertions do not replace an understandable definition: API users still need to know **why** and **under what scope** a condition holds.

JUnit 5 example, file `SeatInventoryTest.java` in the same package:

```java
package com.example.documentation;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class SeatInventoryTest {
    @Test
    void successfulHoldUpdatesBothCounters() {
        SeatInventory inventory = new SeatInventory(5);

        assertTrue(inventory.hold(2));

        assertEquals(new SeatInventory.Snapshot(5, 3, 2),
                inventory.snapshot());
    }

    @Test
    void insufficientCapacityLeavesStateUnchanged() {
        SeatInventory inventory = new SeatInventory(5);
        assertTrue(inventory.hold(4));
        var before = inventory.snapshot();

        assertFalse(inventory.hold(2));

        assertEquals(before, inventory.snapshot());
    }

    @Test
    void invalidCountDoesNotMutateInventory() {
        SeatInventory inventory = new SeatInventory(5);
        var before = inventory.snapshot();

        assertThrows(IllegalArgumentException.class,
                () -> inventory.hold(0));
        assertThrows(IllegalArgumentException.class,
                () -> inventory.release(-1));

        assertEquals(before, inventory.snapshot());
    }

    @Test
    void overReleaseIsRejectedWithoutPartialChange() {
        SeatInventory inventory = new SeatInventory(5);
        assertTrue(inventory.hold(2));
        var before = inventory.snapshot();

        assertThrows(IllegalStateException.class,
                () -> inventory.release(3));

        assertEquals(before, inventory.snapshot());
    }

    @Test
    void releaseRestoresAvailableCapacity() {
        SeatInventory inventory = new SeatInventory(5);
        assertTrue(inventory.hold(3));

        inventory.release(2);

        assertEquals(new SeatInventory.Snapshot(5, 4, 1),
                inventory.snapshot());
    }
}
```

A traceability table can be very compact:

| Requirement in Docs | Test Example |
| --- | --- |
| Successful hold updates both counters accurately | `successfulHoldUpdatesBothCounters` |
| F-03: insufficient capacity leaves state unchanged | `insufficientCapacityLeavesStateUnchanged` |
| F-02/F-04: invalid input is rejected | `invalidCountDoesNotMutateInventory` |
| F-05: over-release makes no partial change | `overReleaseIsRejectedWithoutPartialChange` |
| Successful release preserves sum invariant | `releaseRestoresAvailableCapacity` |

**Evidence limit:** this is illustrative code, not a report of executed JUnit runs. These tests do not yet cover all inputs, all concurrent interleavings, or a DB adapter. When contract scope expands, matching tests are needed. A passing test proves the observed cases, not an absolute proof of all untested scenarios.

## 7. Place Documentation Where Consumers Can Find It

Not every detail belongs in a single `README` or one long Javadoc block. Distinguish the **canonical source** from places needing summaries/links:

| Content | Usually Appropriate Location | Primary Consumers |
| --- | --- | --- |
| Business purpose and rules | Specification, acceptance criteria | Product owner, QA, developers |
| Java class/method contract | Javadoc on types, interfaces, public methods | Library callers and maintainers |
| HTTP contract, schemas, error codes | OpenAPI or versioned API docs | API clients, backend |
| Data invariants and update ownership | Data model docs, schema constraints, guard code | Data designers, developers |
| Hard-to-reverse architectural decisions | ADR (*Architecture Decision Record*) | Architecture change teams |
| Failure recovery procedures | Runbooks and state diagrams | Operations and on-call responders |
| Evidence implementation satisfies contract | Unit, integration, contract, end-to-end tests | Development team, reviewers |

Documentation can **link** to canonical rules instead of copying them verbatim in multiple places. Still, Javadoc on a public API should state enough of what callers need right at the point of use, especially preconditions, result types, failure consequences, and concurrency limits.

### 7.1. Record Decisions and Rationale, Not Just Current State

For example, a legacy API returns `PENDING_REVIEW` for orders that are approved but have not yet had documents issued. The status name sounds unintuitive, yet may exist because older client versions depend on it. A helpful note is:

```text
Compatibility Rule C-12:
API v1 continues to return PENDING_REVIEW when an order is approved
but documents have not yet been issued.

Reason: maintain compatibility with v1 clients.
Effective scope: API v1 only.
Revisit trigger: when v1 support ends.
Decision source: approved documentation.
```

This is a **hypothetical example of how to record a decision**, not a claim that any real system has approved this rule. What matters is **why the quirk exists**, **where it applies**, and **when it may be changed**.

### 7.2. Do Not Force Every Method to Have Long Comments

A small private method with a precise name and an obvious contract within context rarely needs a doc block longer than its body. Conversely, a public payment-capture command, a data-mutating operation, or an API shared across many clients needs enough contract detail for callers to make safe decisions.

Prioritize documentation for areas with **business semantics, boundary conditions, states, side effects, concurrency requirements, and compatibility risks**. Documentation should reduce guesswork, not create extra text to read that carries no new information.

## 8. Avoid Unverified Promises

### 8.1. State Boundary Values Precisely

"Orders greater than 500,000 VND" and "orders from 500,000 VND" lead to two different comparisons. If the official rule is `amountDueVnd >= 500_000`, explicitly state **exactly 500,000 is also valid**, and whether the amount is measured before or after discounts.

### 8.2. Do Not Reverse-Engineer Specs From Running Code

If the current implementation uses `>`, do not copy that behavior straight into Javadoc and treat it as proof of the right business requirement. Confirm with an authoritative source. Documentation reflects **the decided contract**, not just a temporary state of the code.

### 8.3. Concurrency Claims Must Be Scoped

Saying "thread-safe" is rarely enough. State "methods on the same instance are synchronized" or "updates inside a DB transaction guard conditional writes" if true. Even multiple thread-safe methods do not automatically guarantee that **a sequence of two separate calls** is atomic.

### 8.4. Exceptions Do Not Automatically Explain Side Effects

An `IOException` may occur after partially writing data. A timeout may occur after the server has committed. Document remaining state and how to recover or query, not just a list of exception names.

### 8.5. Note Conditions That Change Documentation

Changing `false` to an exception, altering a JSON field, or replacing all-or-nothing with partial results are all contract changes even if the method name stays the same. Review versioning, client compatibility, documentation, and regression tests.

## 9. Process for Updating Documentation Alongside Code

```mermaid
flowchart TD
    A["Requirement or bug discovered"] --> B["Identify rule and owner"]
    B --> C{"Is the spec clear and consistent?"}
    C -- "No" --> D["Finalize boundaries, states, and failure paths"]
    C -- "Yes" --> E["Update canonical contract"]
    D --> E
    E --> F["Sync Javadoc / API / related models"]
    F --> G["Update code and behavioral tests"]
    G --> H["Review invariants, failures, and compatibility"]
    H --> I["Save decision and evidence"]
```

**Step 1 — Identify semantic changes.** Merely renaming an internal helper may not change the API; changing exception types, adding intermediate states, or altering side-effect scope may require contract updates.

**Step 2 — Resolve ambiguities.** Ask the business owner about thresholds, units, validity, rejection cases, and failure outcomes. Avoid filling gaps with guesswork.

**Step 3 — Edit at the canonical source and usage boundaries.** Update specs, Javadoc, OpenAPI, or schemas where needed. For auto-generated files, edit the input source rather than hand-editing generated output.

**Step 4 — Add contract-based tests.** Every key rule should have success, boundary, rejection, and post-failure state cases. If DB/network is involved, add corresponding integration and reconciliation tests.

**Step 5 — Check compatibility.** Changing from `false` to throwing `IllegalStateException` can break old clients, even if internals look "cleaner". Decide whether versioning, deprecation, or a migration phase is needed.

### 9.1. Review Checklist for a Public API

| Question | Clear Enough When... |
| --- | --- |
| Meaning and units | Readers understand what inputs/outputs represent |
| Preconditions | Valid ranges, `null` handling, and cross-parameter constraints are stated |
| Success postconditions | Assertions can be written directly from the promise |
| Invariants | Has condition, scope, owner, and guarantee points |
| Rejection paths | Distinguishes bad data, unmet conditions, and system failures |
| State after failure | Clear whether intact, partially succeeded, or unknown |
| Concurrency and retry | Atomicity scope, thread safety, and idempotency are transparent |
| Side effects | States DB writes, network calls, emails, and event emissions |
| Limits | Notes what the API does **not** promise if easily misunderstood |
| Traceability | Links to requirement source and corresponding tests |
| Document lifecycle | Clear where to update when rules change |

The checklist structures reviews systematically rather than demanding dozens of Javadoc lines on every getter.

## 10. Applied Exercise

A loyalty points wallet provides the API `redeem(customerId, points, requestId)` with confirmed hypothetical rules:

- `customerId` must exist, `points > 0`.
- Available points must be sufficient to redeem; point balance must be non-negative.
- On success, available points decrease by `points` and a redemption record is created.
- When points are insufficient, no redemption record is created and no points are deducted.
- The same `requestId` with the same payload must not apply side effects twice.
- The client may lose the response after the server commits.

Complete the following:

1. Write the contract including inputs, success postconditions, insufficient-points outcome, and behavior for invalid inputs.
2. Propose **two invariants**: one on balance, one on redemption request uniqueness. State owner and scope.
3. Build a matrix of at least **six cases**: success, insufficient points, `points = 0`, non-existent customer, two requests competing for the last points, timeout after commit.
4. For each case, record a meaningful response, remaining state, and safe client next action.
5. Name at least three unit tests and two integration/contract tests to prove the rules under a DB and concurrent calls.
6. If the old API threw `IllegalStateException` on insufficient points and the new API wants to return `INSUFFICIENT_POINTS`, describe the impact on the contract and compatibility.

**Self-check guidance:** insufficient points is a known rejection where state must stay unchanged per contract; timeout after commit is **unknown from the client's side** and must not be assumed to be a rejection. Uniqueness by `requestId` must be protected by durable persistence and an appropriate atomic update. A Java `if` before a DB write does not by itself prevent two competing requests from spending the same remaining points.

## 11. Takeaways

- **Contracts** state what callers may rely on: inputs, results, postconditions, and side effects.
- **Invariants** specify relationships that must hold, timing, scope, and the responsible component.
- **Failure cases** require conditions, results, post-failure state, and follow-up handling; exception names alone are not enough.
- **Javadoc, business specs, OpenAPI, and tests have distinct roles** yet must express the same meaning.
- **Good documentation expresses promises and rationale**, not a transcription of every line of code.
- **Public behavior changes require checking documentation and compatibility**, even when the method name stays the same.

The goal of documentation is not to promise the software will never fail. The goal is for readers to know **what is guaranteed, where the guarantees end, and what to do when an operation does not complete as intended**. When those rules are stated clearly and kept in sync with tests, source code becomes easier to use properly and safer to change.
