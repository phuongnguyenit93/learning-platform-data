# Turning Business Requirements into Automatically Verifiable Invariants

## 1. Introduction: Is "Do Not Oversell Tickets" a Test Case?

A ticketing system uses Java and a NoSQL database. The product owner states:

> If an event has 100 tickets, the system must never sell more than 100 tickets, even when multiple customers book at the same time.

The development team writes a test:

~~~java
assertEquals(100, event.getCapacity());
~~~

The test passes, but it only checks a **configuration value**, not whether the system can oversell. Another test that runs 100 sequential requests also passes, yet production receives 2,000 concurrent requests; two requests may both read "one ticket left" and both sell it.

To turn this requirement into something automatically verifiable, we must clarify:

- **Target:** a single event or the entire system?
- **Unit:** a ticket, a seat, or a booking request with quantity \(q\)?
- **State:** available, held, sold, cancelled, refunded tickets?
- **Commit point:** when the database confirms a hold, when payment succeeds, or when the ticket is issued?
- **Source of truth:** the inventory record, the reservations ledger, or the sum of orders?
- **Invariant:** what **must never be false in any valid state**?
- **Observation:** which query captures the evidence, and at what consistency level?
- **Load and faults:** what must remain true under concurrency, timeouts, retries, leader failover, CDC lag, and restore?

One possible specification is:

\[
\forall e,\quad 0 \le \operatorname{available}(e)
\]

and, if the ticket count is fixed and each ticket is in exactly one state:

\[
\operatorname{available}(e)
+\operatorname{held}(e)
+\operatorname{sold}(e)
= \operatorname{capacity}(e).
\]

This is still only an **invariant candidate**. We must further define the semantics of `held`, `sold`, `cancelled`, `expired`, and the authoritative data sources before using it as a test oracle.

The lesson **"Turning Business Requirements into Automatically Verifiable Invariants"** belongs to the chapter **"Correctness Testing"** in the **Database NoSQL** module. Its focus is a workflow applicable to MongoDB, Cassandra, DynamoDB, Redis, Couchbase, read models, and many other distributed NoSQL systems.

### Learning Objectives

After this lesson, you will be able to:

1. Transform natural-language requirements into **preconditions, postconditions, and state/history invariants**.
2. Distinguish **safety properties**, **liveness properties**, SLOs, and environment assumptions.
3. Correctly identify **atomicity boundaries, commit points, verification targets, and observation timing**.
4. Design invariants for inventory, holds, payments, uniqueness, idempotency, state machines, quotas, and tenant isolation.
5. Identify when a sequential test fails to prove safety under concurrency.
6. Write an **independent test oracle** instead of invoking the same production logic under test.
7. Organize unit, property-based, state-machine, integration, concurrency, and fault-injection tests.
8. Use Java 17 and JUnit 5 to express, check, and generate test data for invariants.
9. Distinguish **unconverged** states from **invariant violations** in eventually consistent systems.
10. Document evidence, seeds, operation histories, witnesses, and go/no-go gates for critical invariants.

---

## 2. From Natural-Language Requirements to Verifiable Specifications

A business statement often omits definitions of timing, scope, or exception conditions.

| Business Statement | Questions to Clarify | Specification Candidate |
|---|---|---|
| Do not oversell tickets | Does a hold consume stock? When does a cancelled order release tickets? | `available >= 0`, conservation |
| Do not double-charge | Two retries with the same request ID or two different orders? | At most one successful charge per business operation |
| Do not let tenant A read B's data | Which APIs? Any admin exceptions? | Authorized result set subset of tenant scope |
| Order status must not go backward | Any exceptions for refund/cancel? | Only allowed state transitions |
| Successful writes must be readable | From which replica? After how long? | Read-your-writes or linearizable read contract |
| Do not emit duplicate events | Are duplicate deliveries acceptable? | Deduped *side effect*, not necessarily exactly-once delivery |
| Expired tokens must not be usable | Based on which wall clock? | Authorization rejects when `now >= expiresAt` |
| Deleted data must disappear | From caches/indexes/backups as well? | No unauthorized visibility after accepted delete boundary |
| Balance must not be negative | Is overdraft allowed? | `balance >= overdraftLimit` |
| Each user has only one primary email | Tenant scope? Soft-deleted rows? | Uniqueness over active scoped records |

### 2.1. Rewriting into a Verification Template

A useful template:

~~~text
Given:
  Initial state and assumptions.

When:
  One or more operations are invoked, possibly concurrently/repeatedly/with faults.

Then:
  What must always hold, at which commit scope.

Eventually:
  What must hold later, if environment conditions are satisfied.

Evidence:
  Which data sources, histories, and test oracle confirm it.
~~~

### 2.2. Avoid Specifications That Merely Repeat Implementation Details

"The database must have `conditionalWrite=true`" is an implementation requirement. "Two concurrent requests competing for one ticket must not both be acknowledged as successful" is an **observable correctness** requirement.

The mechanism may be a transaction, CAS, LWT, atomic script, single serialized writer, ledger, or coordinator. The invariant must stand independently of that choice.

---

## 3. Distinguishing State Invariants and History Properties

### 3.1. State Invariant

A predicate that must hold across **every committed valid state**.

\[
I(S)=\text{true}.
\]

For example:

\[
I(S)\equiv
\operatorname{stockAvailable}(S)\ge0.
\]

If a committed state has `available = -1`, the invariant is broken.

### 3.2. Transition Property

An operation moving from state \(S\) to \(S'\) must satisfy:

\[
P(S,op)\Rightarrow Q(S,S',result).
\]

For example, if `Reserve(q)` succeeds, available quantity must decrease by exactly \(q\), held quantity must increase by exactly \(q\), and `q > 0`.

### 3.3. History Property

A property that requires inspecting the **sequence of operations and outcomes**, which cannot be verified from the current snapshot alone.

For example, "one request ID creates at most one payment charge" requires examining the full request/charge/dedup history or a ledger with complete guarantees.

### 3.4. Relationship Between the Three Types

A system can end with a snapshot `stockAvailable = 0` (valid) even if it temporarily oversold and later compensated. Checking only the final snapshot does not prove that **safety** was never violated.

### 3.5. General Representation

~~~text
S0 --op1--> S1 --op2--> S2 --op3--> S3

State invariant:      I(S0), I(S1), I(S2), I(S3)
Transition contract:  Q(Si, op, Si+1)
History property:     H([invoke, result, ...]) == valid
~~~

Invariants should be checked at **logical commit points**; not every intermediate in-memory step of a transaction needs to expose the same data shape as a committed state.

---

## 4. Safety and Liveness Are Different Questions

### 4.1. Safety: "Nothing Bad Ever Happens"

Examples:

- No oversell.
- No double charge.
- No reading another tenant's data.
- No two owners simultaneously holding a valid lease for the same resource once downstream enforces fencing.
- No lower-version event overwriting a higher-version record.
- No granting revoked permissions after the defined effective boundary.

A safety violation usually has a **finite counterexample**: a short enough history proving that the bad outcome happened.

### 4.2. Liveness: "Something Good Eventually Happens"

Examples:

- An accepted order eventually reaches a terminal state or is escalated.
- An event in the outbox is eventually processed if the broker/consumer recovers.
- A replica eventually catches up under stable network/source conditions.
- An expired hold is eventually released.

### 4.3. Liveness Requires Environment Assumptions

If the network is permanently severed, a system cannot both wait for recovery and guarantee immediate completion. The specification must state:

> "If network stability returns, workers run for sufficient time, there are no permanent failures, and the source data remains intact, every valid outbox event will be processed within target time \(T\)."

### 4.4. SLOs Do Not Replace Safety

An API with a 40 ms p99 latency that oversells inventory is still wrong. An API that rejects some requests to preserve safety may miss an availability SLO, yet still uphold the invariant.

### 4.5. Safety May Take Priority Over Availability

When quorum is unavailable to determine current inventory, the system may **fail closed** on hold operations rather than risk overselling. This is a trade-off that the business must approve, not an excuse to skip verification.

---

## 5. Modeling State, Actions, and Admissible Conditions

Before writing tests, define:

\[
\mathcal{M}=(S_0, A, T, I)
\]

where:

- \(S_0\): valid initial states.
- \(A\): the set of valid and invalid commands/actions.
- \(T(S,a)\): the transition when executing an action.
- \(I(S)\): the set of invariants to preserve.

Ticket inventory example:

~~~text
State:
  capacity
  available
  held
  sold
  reservation[id] -> status, quantity, version
  processedRequest[id] -> payloadHash, result

Actions:
  reserve(requestId, quantity)
  confirm(reservationId, paymentId)
  expire(reservationId, observedAt)
  cancel(reservationId)
  retry(requestId)
  restock(quantity)
~~~

### 5.1. Defining "Success"

A successful `reserve` means creating an enforceable hold, not merely enqueueing the request. If the API returns `202 Accepted`, distinguish between accepted-for-processing and a committed reservation.

### 5.2. Defining Input Conditions

`quantity > 0`, `requestId` is non-empty, inventory belongs to the correct tenant, and the reservation is not in a terminal state.

### 5.3. Defining Failure States

- `REJECTED_INSUFFICIENT_STOCK`.
- `REJECTED_INVALID_INPUT`.
- `REJECTED_DUPLICATE_WITH_DIFFERENT_PAYLOAD`.
- `CONFLICT_STALE_VERSION`.
- `UNKNOWN_OUTCOME`.

A timeout is an **observation**, not proof that the transaction did not commit.

---

## 6. Running Example: Invariants for Holds and Ticket Sales

Assume `capacity` is fixed at check time, excluding refunds that alter capacity.

Notation:

- \(A\): tickets still available to hold.
- \(H\): tickets in active `HELD` reservations.
- \(S\): tickets confirmed sold (`CONFIRMED`).
- \(C\): total tickets permitted for sale.

An invariant set:

\[
A\ge0,\quad H\ge0,\quad S\ge0.
\]

\[
A+H+S=C.
\]

And:

\[
\forall r,\quad quantity(r)>0.
\]

### 6.1. Only Holds Consume Available Stock

~~~text
Before:
  C=100, A=100, H=0, S=0

reserve(3) succeeds:
  C=100, A=97, H=3, S=0

confirm(3) succeeds:
  C=100, A=97, H=0, S=3
~~~

### 6.2. Cancelling a Hold

~~~text
Before:
  C=100, A=97, H=3, S=0

cancel(active hold of 3):
  C=100, A=100, H=0, S=0
~~~

### 6.3. Expiring a Hold

Expiration time passing alone does not mean the whole system has released the inventory. An atomic transition `HELD -> EXPIRED` must be defined, incrementing `available` exactly once.

### 6.4. Changing Capacity

If the business adds seats, `C` changes intentionally and conservation must still hold; if capacity is reduced below `held+sold`, the operation must be rejected or follow a dedicated business workflow.

### 6.5. When the Conservation Formula Is Insufficient

If there are waitlists, refunds, transferred tickets, admin-reserved seats, complimentary tickets, or multi-bucket inventory, the state model must be extended. Do not force every state into \(A+H+S=C\) if the business has additional categories.

---

## 7. Writing Preconditions and Postconditions for `reserve`

### 7.1. Precondition for Success

\[
q>0
\land
\operatorname{available}\ge q
\land
\operatorname{requestIdValid}.
\]

### 7.2. Postcondition on Success

\[
A'=A-q,\quad H'=H+q,\quad S'=S.
\]

And there exists exactly one active reservation linked to `requestId`.

### 7.3. Postcondition on Insufficient Stock

If a definitive `INSUFFICIENT_STOCK` error is returned, **no hold may be created** for that request. Note that some systems may commit an audit record of the failed attempt; we constrain only the protected business state.

### 7.4. Retrying the Same Request

If a client resends the same `requestId` with an identical payload hash, return the same logical outcome/receipt; do not deduct inventory a second time.

### 7.5. Duplicate ID with a Different Payload

If the same `requestId` arrives with a different quantity, return an explicit conflict rather than silently reassigning data to create another reservation.

---

## 8. Why Sequential Tests Cannot Prove Concurrency Safety

Suppose only 1 ticket remains:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant DB as NoSQL
    participant B as Client B
    A->>DB: Read available=1
    B->>DB: Read available=1
    A->>DB: Write available=0; create hold A
    B->>DB: Write available=0; create hold B
    Note over DB: Two successful holds, one physical ticket
~~~

The snapshot counter may still read 0, yet the reservation ledger contains **two holds**. If a test only asserts `available >= 0`, it misses the oversell.

### 8.1. Proper Tests Read Multiple Sources of Truth

- Check the inventory counter.
- Check the sum of active holds + sold.
- Check uniqueness of the allocated seat.
- Check that only one competing request succeeded.
- Check that retries do not multiply effects.

### 8.2. Concurrency Is Not Just Spawning Many Threads

You must actively force risky interleavings using start barriers, fault injection, delayed responses, and enough repetitions against a real database.

### 8.3. Do Not Assume Atomicity from API Shape

An operation doing `GET` followed by `PUT` across two calls does not become an atomic transaction just because it is wrapped in a Java `synchronized` method in one process. Multiple Java replicas/instances do not share a JVM lock.

### 8.4. Enforcement Must Sit at the Right Boundary

An atomic conditional update, transaction, partition-level serial executor, or ledger with a unique constraint can protect the invariant. The exact mechanism depends on the database and data model.

---

## 9. Uniqueness: "No Two Accounts Share an Email" Needs Scope

The requirement "email is unique" leaves questions unanswered:

- Is email unique globally or per tenant?
- Is it case-sensitive?
- Is Unicode/IDN normalization applied?
- Do soft-deleted accounts still occupy uniqueness?
- Are unverified emails reserved?
- Is there a window between account creation and sending the verification email?
- What is the conflict behavior across multiple write regions?

### 9.1. Quantified Statement

For example, over the set of active accounts:

\[
\forall a,b\in ActiveAccounts:
\]

\[
tenant(a)=tenant(b)
\land
normalizedEmail(a)=normalizedEmail(b)
\Rightarrow a.id=b.id.
\]

### 9.2. "Count First, Then Insert" Has a Race

Two writers can both observe `count=0` and both insert. You need a constraint, conditional create, unique guard within a transaction boundary, or a safe ownership protocol.

### 9.3. Uniqueness Claims vs. Source Reality

If the source already contains duplicates, migration should not silently "fix" them by overwriting. Flag conflicts and assign owner remediation.

### 9.4. Testing

- Two concurrent creates with the same normalized key.
- Case variations.
- Delete and re-register.
- Retry after timeout.
- Two regions / conflicting writes.
- Release of the unique guard when an account is cancelled.

---

## 10. Idempotency: One Business Operation, Not One HTTP Request

A payment request may look like:

~~~text
POST /charge
Idempotency-Key: charge-order-123

Attempt 1 -> timeout
Attempt 2 -> retry
Attempt 3 -> retry after client reconnect
~~~

Example invariant:

\[
\#\{\text{successful external charges for operation }k\}\le1.
\]

### 10.1. At-Most-Once *Effect* Differs from At-Most-Once Delivery

Brokers, HTTP clients, and workers can deliver messages multiple times. The system must prevent duplicate effects using a stable key/ledger or a provider that supports idempotency.

### 10.2. "Same Key" Must Bind to the Payload

Use `requestId -> payloadHash, logicalResult` to avoid accepting an old key with a new monetary amount.

### 10.3. Ledger TTL

If an idempotency key lives for only 1 hour while a provider can retry after 48 hours, the invariant is no longer protected over that longer window. Ledger retention must match the business replay horizon.

### 10.4. After an Unknown Outcome

Do not treat a `timeout` as a confirmed failure. Attempt to read the authoritative request status or provider receipt before issuing a new action with side effects.

### 10.5. Test

Inject a fault right after commit but before ACK, resend the same `requestId`, and reconcile against the external ledger: at most one charge and a stable logical outcome.

---

## 11. State Machine: Disallowing Forbidden Transitions

Order example:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RESERVED
    RESERVED --> PAID
    RESERVED --> CANCELLED
    PAID --> FULFILLED
    PAID --> REFUND_PENDING
    REFUND_PENDING --> REFUNDED
    CREATED --> CANCELLED
~~~

If the business forbids `FULFILLED -> CREATED`, tests must check transition history, not just that the current `status` is a valid enum value.

### 11.1. State Machine Invariant

\[
(status_t,status_{t+1})\in AllowedTransitions.
\]

### 11.2. Version Always Increments on Successful Mutation

A rule:

\[
version_{t+1}=version_t+1
\]

for every successful commit that changes state according to the contract.

### 11.3. Retrying the Same Command Does Not Increment Version Twice

An idempotent retry is not a new business transition.

### 11.4. Out-of-Order CDC

An event `status=PAID, version=8` must not be overwritten by a late-arriving event `status=RESERVED, version=7`.

### 11.5. Audit Trails Catch Transient Violations

A valid final snapshot with `REFUNDED` does not prove the entity never passed through a forbidden transition along the way.

---

## 12. Access Control and Tenant Isolation Invariants

Suppose `GET /orders/{orderId}` obtains `tenantId` from the **authenticated context**.

A safety property:

\[
\forall responseRecord,\quad
tenant(responseRecord)=tenant(authenticatedPrincipal)
\]

except where explicitly permitted by policy.

### 12.1. Never Trust `tenantId` Alone in Body or Query

A request might supply `tenantId=B` even though the principal belongs to A. Enforcement must rely on the authorization context, not just caller-supplied filters.

### 12.2. Critical Negative Tests

- Tenant A reading B's ID.
- Colliding ID namespaces across tenants.
- B's cursor/pagination token used by A.
- Search index returning B's records.
- Cache keys missing a tenant prefix.
- Export/batch endpoints bypassing tenant guards.
- Restore/migration dropping the `tenant` field.
- Permissions revoked while a cache still grants access.

### 12.3. Check Side Effects Too

Beyond ensuring responses do not leak data: caller A must never mutate state or emit events affecting B's data.

### 12.4. Security Is a Business Invariant

A system with great p99 latency and complete data that leaks cross-tenant records is critically broken; tests must **block cutover/release**.

---

## 13. Time and TTL Invariants

"Session expires at 10:00" does not mean the record is physically deleted at exactly 10:00.

### 13.1. Testable Contract

Given trustworthy evaluation time:

\[
now \ge expiresAt
\Rightarrow
\operatorname{authorizeSession}=false.
\]

### 13.2. Tests Use a Controllable Clock

In Java, inject `Clock` instead of calling `Instant.now()` across every branch. Test boundaries:

~~~text
expiresAt - 1 ms => valid if policy allows
expiresAt        => expired
expiresAt + 1 ms => expired
~~~

### 13.3. Clock Skew and Leases

In a distributed cluster, wall clocks across nodes can drift; if a lease/expiry protects a side effect, TTL alone cannot stop a stale owner from continuing to write. Fencing tokens/epochs at the destination may be required.

### 13.4. Cleanup Liveness

"Expired records are eventually cleaned up" is liveness. It does not replace the safety rule "expired tokens must not be accepted."

### 13.5. Restoring from an Old Backup

Records expired or revoked before an incident must not become valid again simply because a backup still contains them. Verify against the expiration/revocation authority on recovery.

---

## 14. Monetary and Ledger Invariants

A payment system may track:

~~~text
Order amount
Captured amount
Refunded amount
Outstanding amount
~~~

Predicates requiring business sign-off:

\[
capturedAmount\ge0,\quad refundedAmount\ge0,
\]

\[
refundedAmount\le capturedAmount
\]

in a model without special reversals or chargebacks.

### 14.1. Never Use `double` for Exact Money

Use integer minor units or `BigDecimal` with an agreed currency scale and rounding policy.

### 14.2. The Ledger Is the Source of Truth

A cached flag `order.paid=true` is not sufficient proof that capture succeeded at the provider. Durable receipts and reconciliation are required.

### 14.3. Outbox and External Effects

A DB transaction can commit an outbox intent alongside order state, while the HTTP call to an external payment provider may still fail or end in an unknown state. Cross-system invariants require provider idempotency keys and reconciliation.

### 14.4. Verify Against Independent Sources

Reconcile the DB ledger against provider receipts, not just two projections built from the same potentially buggy code.

---

## 15. When Invariants Span Multiple Collections or Systems

Suppose we have:

~~~text
orders table
inventory table
payment ledger
outbox events
search projection
~~~

### 15.1. Atomicity Boundaries

A transaction only protects writes **inside the transaction boundary supported by the engine**. Never assume atomicity when writes span two DBs or an external provider.

### 15.2. Safety May Require a Different Design

A "no overselling" invariant can be enforced at the inventory authority via a reservation token; an eventually consistent search projection does not need to participate in the inventory commit.

### 15.3. Eventual Projections

For a search index that may temporarily lag, do not assert `search == orders` immediately after every write if the contract allows eventual consistency. Instead state:

> Once CDC has processed up to source watermark \(w\), the projection must reflect all updates within \(w\) according to the defined mapping.

### 15.4. Cross-System Transactions

If an exactly-once business effect across external systems is required, use idempotent commands, outbox/inbox, sagas, and reconciliation; **never** test a single-DB atomic transaction and conclude that external effects are safe.

---

## 16. Writing an Invariant Card

To make requirements automatable by others, turn each requirement into a card:

~~~yaml
id: INV-INVENTORY-001
name: no-oversell
owner: ticket-domain
severity: critical
scope:
  entity: event
  tenant: any
  dataAuthority: inventory-ledger
assumptions:
  - capacity changes only via approved command
  - one seat belongs to one lifecycle bucket
predicate: "available >= 0 AND available + held + sold = capacity"
operations:
  - reserve
  - confirm
  - cancel
  - expire
evidence:
  - authoritative snapshot at consistent cut
  - ordered reservation command/result history
faultScenarios:
  - concurrent reserve on last seat
  - retry after commit-before-ACK timeout
  - primary failover
  - old CDC event after new event
passCriteria:
  - zero committed-state violations
  - no two successful holds for same physical seat
unknownPolicy: fail-test-and-investigate
~~~

### 16.1. Required Fields

- `id`, `owner`, `severity`.
- State and action definitions.
- Predicate and scope.
- Assumptions.
- Oracle/evidence.
- Evaluation timing.
- Fault/concurrency scenarios.
- Behavior when measurement data is incomplete.
- PASS/FAIL/UNKNOWN criteria.

### 16.2. An Invariant Card Is a Specification, Not a Measurement

If a predicate is clearly written but the backend does not expose enough data to check it, you need a plan to instrument or add a dedicated query/ledger.

### 16.3. Never Rely Solely on a Query That Can Be Stale

A snapshot read from an eventual replica may show an old counter alongside a newer ledger, causing false violations. Use consistent snapshots or aligned watermarks/versions.

---

## 17. Turning Invariants into Test Oracles

A **test oracle** is the mechanism that decides whether observed behavior matches the specification.

### 17.1. Direct Oracle

A query against authoritative state using a consistent snapshot to check:

\[
A+H+S=C.
\]

### 17.2. History-Based Oracle

Collects `invoke`, `response`, `commit evidence`, request IDs, and versions, then evaluates whether operations can be ordered into a valid history.

### 17.3. Independent Oracle

A small reference model written with simple logic separate from production code paths, serving as a benchmark for observed behavior.

### 17.4. External Verification Oracle

Reconciles payment provider receipts, inventory allocations, or audit records against the DB.

### 17.5. Avoid "Oracle Is the Same Repository Under Test"

If the implementation and the oracle share the same mapping bug, tests will pass falsely. Compute invariants from independent data and histories, or cross-check two trustworthy sources.

### 17.6. Missing Evidence Means UNKNOWN

If a node is unreachable or CDC has lost required history, never default to PASS just because the available queries saw no errors.

---

## 18. Defining Observation Points: Before, During, and After Transactions

### 18.1. Committed-State Invariant

The invariant is required after each atomic commit, not in internal buffers that the transaction does not expose.

### 18.2. Operation-Level Postcondition

A successful write must leave the contracted effect once the client observes an ACK under the defined consistency model.

### 18.3. Read Visibility Contract

If strong reads / RYW are required, a read after a successful write must return a value no older than defined by the session/consistency contract. If eventual reads may be stale, tests must evaluate within the proper window.

### 18.4. Cross-Shard Snapshots

Querying multiple shards concurrently may not yield a consistent snapshot. Summing counters across shards at slightly different times to check conservation can trigger false positives. Use a consistent cut/transaction snapshot or ledger replay.

### 18.5. Time-Based Cutoffs Are Not Always Enough

Timestamps across nodes can skew; engine sequence numbers, commit indexes, versions, or watermarks are usually better when backed by ordering guarantees.

---

## 19. Unit Tests: Verify Pure Invariant Logic First

A pure function taking a verified snapshot and returning violations separates business rules from database drivers.

Java 17 example:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class InventoryInvariants {

    public record State(
        long capacity,
        long available,
        long held,
        long sold
    ) {}

    public static List<String> violations(State state) {
        List<String> problems = new ArrayList<>();

        if (state.capacity() < 0) {
            problems.add("NEGATIVE_CAPACITY");
        }
        if (state.available() < 0) {
            problems.add("NEGATIVE_AVAILABLE");
        }
        if (state.held() < 0) {
            problems.add("NEGATIVE_HELD");
        }
        if (state.sold() < 0) {
            problems.add("NEGATIVE_SOLD");
        }

        try {
            long total = Math.addExact(
                Math.addExact(state.available(), state.held()),
                state.sold()
            );
            if (total != state.capacity()) {
                problems.add("CONSERVATION_VIOLATION");
            }
        } catch (ArithmeticException overflow) {
            problems.add("COUNTER_OVERFLOW");
        }

        return List.copyOf(problems);
    }
}
~~~

### 19.1. Why `Math.addExact` Matters

Prevent integer overflow from making a broken sum accidentally wrap around into an apparently valid value.

### 19.2. Do Not Mask Errors

For integer inventory, do not use vague tolerances. For decimal/float domains, tolerance and rounding must follow the business contract.

### 19.3. Inputs Must Form a Consistent Snapshot

A pure function only validates the numbers **passed into it**; it does not prove they were read atomically at the same point in time or from the authority.

### 19.4. Coverage

Test boundaries, negative values, deficits, excesses, overflows, and valid states.

---

## 20. JUnit 5: Testing the Oracle with Explicit States

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

public class InventoryInvariantsTest {

    @Test
    void freshInventoryIsValid() {
        var state = new InventoryInvariants.State(
            100, 100, 0, 0
        );
        assertTrue(
            InventoryInvariants.violations(state).isEmpty()
        );
    }

    @Test
    void heldAndSoldPreserveConservation() {
        var state = new InventoryInvariants.State(
            100, 72, 8, 20
        );
        assertTrue(
            InventoryInvariants.violations(state).isEmpty()
        );
    }

    @Test
    void negativeAvailableIsRejected() {
        var state = new InventoryInvariants.State(
            100, -1, 51, 50
        );
        assertTrue(
            InventoryInvariants.violations(state)
                .contains("NEGATIVE_AVAILABLE")
        );
    }

    @Test
    void twoHoldsForOneSeatBreakConservation() {
        var state = new InventoryInvariants.State(
            1, 0, 2, 0
        );
        assertTrue(
            InventoryInvariants.violations(state)
                .contains("CONSERVATION_VIOLATION")
        );
    }

    @Test
    void overflowingCountersAreRejected() {
        var state = new InventoryInvariants.State(
            10, Long.MAX_VALUE, 1, 1
        );
        assertTrue(
            InventoryInvariants.violations(state)
                .contains("COUNTER_OVERFLOW")
        );
    }
}
~~~

### 20.1. This Tests the Oracle

It shows the predicate behaves as expected on examples. It **does not prove** that the MongoDB/Cassandra/DynamoDB implementation preserves the invariant under concurrent requests.

### 20.2. Testing Additional Values and States

Property-based tests can generate thousands of valid and invalid states instead of just a handful of fixed examples.

---

## 21. Reference Model: A Storage-Engine-Independent Oracle

A **reference model** can be a pure in-memory state model that processes commands **sequentially** according to the specification.

~~~text
Model:
  available=1
  reservedIds={}

reserve("a"):
  succeeds; available=0; reservedIds={"a"}

reserve("b"):
  fails; available=0

retry("a"):
  returns existing outcome; available=0
~~~

### 21.1. Why Should the Model Stay Small?

The goal is easy understanding, easy review, and far fewer bugs than the distributed implementation. If the model duplicates all driver/repository logic, it stops being independent.

### 21.2. Model vs. System Under Test

Feed both the same command sequence and compare logical outcomes; internal timestamps or non-contract fields may be ignored.

### 21.3. Model-Based State-Machine Testing

Generate random command sequences:

~~~text
reserve -> retry -> expire -> confirm
reserve -> cancel -> retry
reserve -> concurrent reserve -> failover -> retry
~~~

After each step, verify the model state and business invariants.

### 21.4. Time and Failures Must Be Modeled

A model without TTLs, timeouts, and unknown outcomes will miss bugs along those paths.

---

## 22. Property-Based Testing: Checking Properties, Not Just Cases

With property-based tests, we generate many inputs, states, and command sequences and verify a general property.

### 22.1. Example for `reserve`

Given `C >= 0`, `q > 0`:

- If `q <= available`, reserve succeeds and conservation holds.
- If `q > available`, reserve is rejected and active holds remain unchanged.
- Retrying the same idempotency key never increases allocated quantity.
- Cancelling or expiring the same reservation multiple times releases stock only once.

### 22.2. Shrinking

When a bug appears after 120 operations, the framework can shrink it down to a minimal history, such as:

~~~text
capacity=1
reserve(A,1)
reserve(B,1) concurrently
both succeeded
~~~

A short counterexample is invaluable for investigation.

### 22.3. Seeds

Record random seeds and versions for reproducibility. If a failure cannot be reproduced deterministically, still preserve full traces and environment metadata for analysis.

### 22.4. Frameworks

Java projects can use jqwik, QuickTheories, or a controlled custom generator. Syntax and dependencies vary by version; examples here illustrate strategy rather than tying to one framework API.

### 22.5. Do Not Confuse Model Invariants with Database History

Great random input generation still does not prove behavior under quorum loss or retries during network partitions unless executed against a real system.

---

## 23. Metamorphic Testing When Full Expected Output Is Unavailable

Certain input transformations must preserve a defined relationship even when the exact full output is not known in advance.

Examples:

- Reordering independent requests across **two different events** does not change total sold per event.
- Sending the same idempotent request multiple times does not increase total charges.
- Rebuilding a search projection from the authoritative source at the same checkpoint yields an equivalent logical result set.
- Moving a Java app node to another region does not weaken cross-tenant authorization.

### 23.1. Apply Relations Only When Assumptions Hold

Do not reorder two operations on the same order if the state machine depends on ordering. Never assume requests always commute.

### 23.2. Not Exact Byte Comparison

Two JSON maps with different field ordering may be logically equivalent. Define canonicalization explicitly.

---

## 24. From Invariants to a Property-Based Command Generator

A good generator does more than call `reserve(1)`:

~~~text
Create:
  capacity = 0, 1, 2, 100, max
  quantity = -1, 0, 1, available, available+1
  requestId = fresh, duplicate, duplicate-different-payload

Sequence:
  reserve
  retry
  confirm
  cancel
  expire
  restock

Concurrency:
  all reserve last seat
  cancel vs confirm
  expire vs confirm
  duplicate request arriving on multiple nodes

Failures:
  timeout before response
  client retry
  leader change
  replica isolation
  process crash
  CDC reordering
~~~

### 24.1. Invariants at Every Step

After each committed transition, check conservation and uniqueness on a consistent snapshot.

### 24.2. Unknown Outcomes

On timeout, do not immediately record `FAIL` in the model; record `UNKNOWN` and reconcile by request ID.

### 24.3. Invalid States Must Also Be Generated

`quantity=0`, negative values, overflows, unknown reservations, wrong tenants, expired tokens, stale versions.

### 24.4. Test Limits

No generator covers every interleaving; improve coverage with targeted failure windows, scheduler hooks, and model checking where appropriate.

---

## 25. Integration Tests: Running Invariants Against Real Storage

### 25.1. Goal

Verify that the database's atomicity, transaction, or conditional write mechanisms are used properly, rather than relying on in-memory Java state.

### 25.2. Structure

~~~text
Test runner
  -> Real Java adapter
  -> Disposable test cluster
  -> Authoritative reads + event trace
  -> Independent invariant checker
~~~

### 25.3. Isolation

Give each test its own namespace/table/keyspace/tenant, distinct idempotency IDs, and controlled cleanup.

### 25.4. Never Use Production Data

Generate synthetic records in approved test environments. For security tests, never copy secrets or PII into test logs.

### 25.5. Measure at the Right Consistency Level

If you read a counter via an eventual replica read, you may observe unconverged state. Use appropriate read concerns/consistency levels, consistent snapshots, or versioned event histories.

### 25.6. Cleanup Is Also a Test

After cancelling a hold, verify `available` is restored exactly once without creating unexpected orphan records or tombstones under the contract.

---

## 26. Barrier-Based Concurrency Tests: Competing for One Resource

This Java 17 example uses a repository interface to test a race. `ReservationStore` represents an adapter to a **real** database where `reserve` must be an atomic conditional operation per contract.

~~~java
import java.util.List;
import java.util.concurrent.Callable;

public interface ReservationStore {
    boolean reserve(
        String eventId,
        String requestId,
        int quantity
    );

    InventoryInvariants.State readAuthoritativeState(
        String eventId
    );

    List<String> successfulRequestIds(
        String eventId
    );
}
~~~

A test using a barrier for simultaneous start:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

public abstract class ReservationConcurrencyContractTest {

    protected abstract ReservationStore store();
    protected abstract String seedEvent(int capacity);

    @Test
    void oneSeatCanBeReservedOnlyOnce() throws Exception {
        String eventId = seedEvent(1);
        int contenders = 20;

        ExecutorService pool =
            Executors.newFixedThreadPool(contenders);

        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> results = new ArrayList<>();

        try {
            for (int i = 0; i < contenders; i++) {
                String requestId = "request-" + i;

                results.add(pool.submit(() -> {
                    if (!start.await(10, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "start barrier timeout");
                    }

                    return store().reserve(
                        eventId, requestId, 1);
                }));
            }

            start.countDown();

            int successes = 0;
            for (Future<Boolean> result : results) {
                if (result.get(30, TimeUnit.SECONDS)) {
                    successes++;
                }
            }

            assertEquals(1, successes);

            var state =
                store().readAuthoritativeState(eventId);

            assertTrue(
                InventoryInvariants.violations(state)
                    .isEmpty()
            );

            assertEquals(
                1,
                store().successfulRequestIds(eventId).size()
            );
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 26.1. This Test Does Not Cover All Interleavings

Synchronizing start increases race likelihood, but OS scheduling and network timing remain nondeterministic. Run repeatedly with seeds/traces and actively inject delays at risky points.

### 26.2. Never Use a Fake Repository as Concurrency Evidence

An in-memory `synchronized` fake will always pass even if production performs a non-atomic `GET` then `PUT`. Contract tests must run against the actual target adapter/cluster.

### 26.3. Timeout Results

If a future times out, the test must not simply assume the request failed. Record the event/request ID and reconcile server state before concluding.

### 26.4. Never Use Concurrency Tests to Overload Production

Run against disposable clusters or staging with bounded concurrency and cleanup.

---

## 27. Linearizability: When Must Operation Histories Be Checked?

If the business requires a register, counter, or lock to behave "as if operations occur atomically in an order respecting real time," you may need to check **linearizability**.

### 27.1. Concept

Each operation appears to take effect at a single linearization point between its invocation and response. A valid history must correspond to a sequential execution according to the model while preserving the **real-time precedence** of non-overlapping operations.

### 27.2. Register Example

~~~text
write(x=5) returns SUCCESS
read(x) starts after write response
read(x) returns 3
~~~

For the same key, with no intervening valid write and under a linearizable read/write contract, this history is a violation.

### 27.3. Concurrent Calls

Overlapping calls may be ordered in any valid way; they need not match request arrival order unless specified by the contract.

### 27.4. `UNKNOWN` in Histories

A timed-out write may have committed. The checker must allow both possibilities or consult additional evidence, never assuming it failed.

### 27.5. Linearizability Is Not the Default for All NoSQL Operations

Cassandra `ONE`/`QUORUM` consistency, MongoDB read concerns, DynamoDB base-table/GSI reads, Redis async failover, and Elasticsearch search visibility all differ. Check the **specific contract** rather than claiming cluster-wide linearizability just because multiple replicas exist.

---

## 28. Recording Histories with Sufficient Evidence

Example trace:

~~~json
{
  "operationId": "op-42",
  "requestId": "reserve-42",
  "clientId": "client-A",
  "target": "event-7",
  "action": "reserve",
  "quantity": 1,
  "invokedAtMonotonicNanos": 17000000,
  "completedAtMonotonicNanos": 18500000,
  "result": "SUCCESS",
  "observedVersion": 9,
  "node": "db-2",
  "failureContext": "leader-election-3"
}
~~~

### 28.1. Monotonic Timestamps

Elapsed time within the same host/process can use a monotonic clock; never compare raw `System.nanoTime()` values across hosts because origins differ.

### 28.2. Cross-Host Ordering

Use explicit causal/operation relationships, vector/causal contexts when needed, server commit sequences, or clock discipline with known bounds. Never assume wall clocks across all nodes are perfectly synchronized.

### 28.3. Outcomes to Distinguish

- `SUCCESS`.
- `DEFINITELY_REJECTED`.
- `UNKNOWN`.
- `CANCELLED_BEFORE_SEND`.
- `OBSERVATION_FAILED`.

### 28.4. Privacy

Traces should store only pseudonymous IDs and necessary metadata; never log payment tokens, passwords, or full PII documents.

### 28.5. Preserving Traces on Failure

If a worker crashes, in-memory traces may lose the exact operations that mattered. Use an independent test harness or persisted logs appropriately without letting test logging overload the system under test.

---

## 29. Why Reading Only the Final Snapshot Can Miss Bugs

History:

~~~text
capacity=1

T1: reserve A succeeds
T2: reserve B succeeds  <-- oversell
T3: compensation cancels B
T4: available=0, held=1, sold=0
~~~

The snapshot at T4 is valid, yet at T2 the system acknowledged two holds. If both clients received success responses, the business may have promised one ticket to two customers.

### 29.1. Check State Invariants

After recorded committed transitions.

### 29.2. Check Acknowledgment Invariants

No two successful receipts may grant the same seat or capacity slot.

### 29.3. Check External Effects

If ticket emails or payments were already triggered, a later database compensation may not cleanly undo customer impact.

### 29.4. When the Data Model Does Not Retain Enough History

Add audit logs, ledgers, or test instrumentation for critical runs; aggregate counters alone cannot prove the history never violated safety.

---

## 30. Eventual Consistency: Do Not Confuse Lag with Violations

If the target is a search index built from a source via CDC, an `order.status=PAID` update might not appear immediately.

### 30.1. Conditional Liveness Contract

For example:

> "Once the source stream reaches checkpoint \(w\) and the consumer has processed through \(w\), the search document must reflect a version no older than those corresponding changes."

### 30.2. Time-Based Targets

You can set an SLO target such as `99% updates visible within 5s` for the projection while maintaining stricter invariants on the source of authority.

### 30.3. Safety Violations on Projections

If a search projection returns a deleted record to another tenant, that is not mere lag—it is a correctness/security violation if the contract forbids exposure immediately upon deletion/revocation commit.

### 30.4. Bounded Waiting in Tests

Never use `Thread.sleep(30000)` followed by a single check. Poll with a bounded deadline, capture progress/watermarks, and report timeouts with context.

### 30.5. Never Extend Timeouts Indefinitely

If CDC is stuck and the watermark stops advancing, waiting forever hangs tests and hides liveness failures.

---

## 31. Invariants for CDC and Event Processing

An outbox/CDC pipeline needs at minimum:

- Stable event IDs.
- Versions or ordering keys.
- Idempotent inbox/consumer handling.
- Delete propagation.
- Explicit processed checkpoints.
- Dead-letter visibility.
- Retry/backoff policies.

### 31.1. Never Lose Committed Events

If the business record and outbox are written in the same supported transaction, an invariant is:

> Every committed business transition that requires emitting an event has a corresponding intent/outbox record.

### 31.2. Never Duplicate Side Effects

Delivery may repeat, so downstream effects must deduplicate by event or operation ID.

### 31.3. Never Regress Versions

\[
version_{\text{target,next}}
\ge
version_{\text{target,current}}.
\]

This ordering property holds when versions represent monotonic order; if versions reset upon entity recreation/epoch, include an epoch.

### 31.4. Deletes Are Events

If a delete arrives before an old backfill insert, the insert must not resurrect the record. Use tombstones, version guards, and appropriate retention.

### 31.5. Gaps Are Not "In Sync"

If CDC drops events due to log retention expiry, resnapshot/reconcile is required; never report PASS merely because the consumer offset reached the end of the stream.

---

## 32. Verifying Uniqueness Across Replication and Failover

Multi-region systems may accept nearly simultaneous writes.

### 32.1. Single-Replica Unique Keys Are Not Enough

If each region allows inserting the same email without global coordination or ownership, conflicts can arise or two successes may have already been acknowledged.

### 32.2. Define Exact Scope

Global uniqueness requires an appropriate protocol or single-writer ownership. If uniqueness is scoped only to a tenant or region, state that boundary explicitly.

### 32.3. Merging Conflicts

Last-write-wins may make one record disappear, yet it cannot erase the history where a user already received a success response. Tests must examine receipts and external side effects.

### 32.4. Reconciliation

If the business allows accepting conflicts and resolving them later, the revised invariant must state when temporary conflicts are permitted and what behavior users must never see.

---

## 33. Fencing Tokens and Leases: Blocking Stale Owners

Suppose a worker holds a lease to process invoices. The lease expires and worker B acquires a new lease, while worker A is unaware it lost ownership due to a network or GC pause.

~~~text
Worker A lease epoch=7
Worker A stalls
Worker B lease epoch=8
Worker B writes
Worker A resumes and tries to write
~~~

### 33.1. Required Invariant

A write from an older epoch must never overwrite state belonging to a newer epoch.

### 33.2. Fencing at the Write Destination

The destination stores `lastAcceptedEpoch` and accepts commands only with an epoch no older than policy allows, combined with identity/version checks to prevent duplicate effects.

### 33.3. TTL Alone Is Not Fencing

Worker A can keep writing after its lease expires if the destination does not enforce authority checks.

### 33.4. Test

Pause worker A, grant lease to B, let B write, resume A, and verify A is rejected.

### 33.5. Do Not Infer Safety from "Single Leader" Alone

Verify leader term/epoch and validity boundaries across network partitions, restores, and failovers.

---

## 34. Auditing Correctness After Restore and Migration

A backup or migration can yield a schema-valid state that is still business-incorrect.

### 34.1. Old Restores and Revocations

A permission revoked before an incident can resurface after restoring an older snapshot.

### 34.2. Idempotency Ledger

If the ledger is restored to a point older than charges already executed at the provider, retries may double-charge unless external idempotency protects them.

### 34.3. Inventory

If restored orders and reservations come from different checkpoints, conservation invariants can break even though every table remains readable.

### 34.4. Migrating Stale Records

A backfill inserting version 6 must never overwrite version 8 already applied by live CDC.

### 34.5. Acceptance Criteria

- Same authoritative business facts at the specified checkpoint.
- No unreviewed uniqueness or tenant violations.
- No duplicate side effects.
- Deletes and revocations reconciled.
- Source and projection versions within agreed lag.
- Quorum/replication and recovery invariants verified before cutover.

---

## 35. MongoDB: Turning Invariants into Atomic Operations

### 35.1. Conditional Updates

Example conditional MongoDB query:

~~~javascript
db.inventory.updateOne(
  { _id: "event-7", available: { $gte: 1 } },
  { $inc: { available: -1, held: 1, version: 1 } }
)
~~~

If `matchedCount = 1`, the condition held at the moment of the atomic document update. However, this example **does not yet create a reservation ledger entry or idempotency receipt**; if conservation between `inventory` and a `holds` collection is needed, a multi-document transaction or single-document redesign may be required.

### 35.2. Unique Indexes

A unique index on `(tenantId, normalizedEmail)` can enforce defined semantics, including handling of null/missing fields and partial indexes. Never assume a single-field unique index handles every soft-delete policy automatically.

### 35.3. Multi-Document Transactions

When an invariant spans multiple documents or collections, define transaction boundaries and retry rules. Commit status can be **unknown** to the client if the response is lost.

### 35.4. Read Concern and Write Concern

Reading from a secondary can return stale data. Choose read preferences, read/write concerns, and causal session semantics matching the contract under test.

### 35.5. `$inc` Alone Is Not a Complete Solution

When the reservation ledger and payment provider span separate systems, idempotency, outbox patterns, and reconciliation are still required.

---

## 36. Cassandra: Partitions, LWT, and Consistency

### 36.1. Counters Do Not Replace CAS by Default

Cassandra counters carry specific semantics and operational caveats. Do not rely on simple counter increments/decrements to guarantee multi-record conservation invariants under retries without an idempotency/atomicity plan.

### 36.2. LWT for Conditional Writes

Lightweight transactions / conditional updates (`IF`) provide compare-and-set semantics within their supported scope. Design partition and operation boundaries so conditional writes protect the right invariants.

### 36.3. Consistency Levels

`LOCAL_QUORUM`, `QUORUM`, and `ONE` govern replica requirements and visibility, but do not automatically provide global transactions or arbitrary history-wide linearizability.

### 36.4. Denormalized Tables

If `orders_by_customer` and `orders_by_merchant` live in two tables, CQL batches do not by default solve atomic cross-table visibility, distributed invariants, or idempotent replay. Define the source of truth and reconciliation.

### 36.5. Tombstones and Repair

A deleted record can resurrect from an overly stale replica if repair and tombstone retention requirements (`gc_grace_seconds`) are violated. Test restore, node rejoin, and deleted-data invariants over appropriate horizons.

### 36.6. Realistic Keyspace Testing

Use representative partition key distributions; testing only one hot partition does not prove safety across all data ranges.

---

## 37. DynamoDB: Conditions and Transaction Limits

### 37.1. Conditional Writes

An `UpdateItem` with a `ConditionExpression` can verify sufficient `available` stock and decrement it in a single atomic item update.

Conceptual example:

~~~text
UpdateItem:
  Key = event-7
  ConditionExpression = available >= :q
  UpdateExpression =
    SET available = available - :q,
        held = held + :q
~~~

This is pseudo-configuration, not a complete SDK payload; actual expression syntax and attribute aliasing must follow the API.

### 37.2. Idempotency Records

Decrementing an inventory item without creating a request ID receipt allows retries after timeouts to decrement again. You may need a transaction updating the inventory item alongside a unique request ledger item within DynamoDB constraints, or a single-item idempotency design where suitable.

### 37.3. `TransactWriteItems`

Transactions have service limits on item count, payload size, and operations; check documentation for your version and region. Never assume unbounded items per transaction.

### 37.4. GSI Eventual Reads

A Global Secondary Index may lag behind recent writes. Never use an eventually consistent GSI read as an oracle immediately after a write when the contract demands strong/current state.

### 37.5. TTL

TTL deletion is asynchronous; security rules like "expired items must not be used" must check `expiresAt` explicitly rather than waiting for physical item removal.

### 37.6. Global Tables

Conflict and replication semantics depend on service mode; a conditional write in one region does not by itself guarantee global uniqueness across multiple writable regions without an appropriate coordination policy.

---

## 38. Redis: Atomic Scripts Are Not Equivalent to Durable Invariants

### 38.1. On a Single Primary

A Redis Lua script or atomic command can combine checking and updating state on the same server under appropriate conditions.

~~~lua
-- Simple illustration for a single integer key;
-- does not include an idempotency ledger or durability guarantees.
local available = tonumber(redis.call("GET", KEYS[1]))
local q = tonumber(ARGV[1])

if not available or q <= 0 or available < q then
    return 0
end

redis.call("DECRBY", KEYS[1], q)
return 1
~~~

### 38.2. Key Limitations

An atomic script on the primary does not by itself guarantee replication or disk durability before ACK. Under asynchronous failover, acknowledged writes can be lost; if the business requires durable idempotency, select an appropriate architecture.

### 38.3. Redis Cluster

Multi-key operations are subject to hash-slot restrictions. To atomically update both inventory and an idempotency key, ensure keys map to the same hash slot and check cluster limits.

### 38.4. Lua Does Not Protect External Side Effects

If a script succeeds in reserving stock while the payment provider charge times out, reconciliation and external idempotency are still needed outside Redis.

### 38.5. Tests

- Script errors/timeouts.
- Primary failure right after write.
- Replica promotion.
- Client retries.
- Duplicate IDs.
- Expiry vs. confirm races.
- Multi-key cross-slot behavior.

---

## 39. Elasticsearch/OpenSearch and Read Models

Search indexes are typically projections, not transactional inventory ledgers.

### 39.1. Search Correctness

- Never return documents from another tenant.
- Never return soft-deleted records in violation of the contract.
- Query filters and sorting behave accurately.
- Results reflect mappings and versions up to the watermark.
- Pagination never leaks across security scopes.

### 39.2. Refresh Lag

An acknowledged index operation is not guaranteed to be immediately searchable due to refresh intervals. Define the visibility contract and test at the proper boundary.

### 39.3. Optimistic Concurrency

Some search engines offer version- or sequence-number-based conditional updates. Do not treat them as global multi-index transaction guarantees.

### 39.4. Snapshots and Reindexing

Rebuilding an index must ensure no deletes or events are lost between snapshot and tail replay. Enforce version precedence and cut over aliases only after validation passes.

---

## 40. Couchbase and Other Databases: Verify Version-Specific Semantics

Couchbase provides document CAS and transactions within supported scopes. Per-document invariants can rely on CAS; multi-document invariants may require transactions or ledger designs.

### 40.1. Same Term "CAS" Does Not Imply Identical Guarantees

Engines A and B differ in durability, transaction isolation, and conflict/failover semantics. Check documentation, versions, and configuration, and run failure tests.

### 40.2. Managed Services

With managed NoSQL services, you cannot inject process crashes directly into storage nodes like self-hosted clusters; instead test network faults, client timeouts, permitted region failover simulations, and backup/restore drills.

### 40.3. Application-Layer Correctness Still Matters

Strong conditional updates in the database do not stop application code from omitting a tenant check or sending duplicate payment charges outside the transaction.

---

## 41. Formalizing Invariants Mathematically: Clear Enough, Not Academic

A template:

\[
\forall e\in Events,\quad
I(e,S)\equiv
(A_e \ge0)\land(A_e+H_e+S_e=C_e).
\]

Command `Reserve(e,q,k)`:

\[
q>0\land A_e\ge q\land k\notin Ledger
\]

leads to:

\[
A'_e=A_e-q,\quad H'_e=H_e+q.
\]

For a duplicate `k` with the same payload:

\[
Reserve(e,q,k)\equiv\text{return previous receipt, no new effect}.
\]

### 41.1. Use Quantifiers Accurately

"No two active reservations share the same seat ID":

\[
\forall r_1,r_2\in ActiveReservations,\quad
seat(r_1)=seat(r_2)\Rightarrow r_1=r_2.
\]

### 41.2. Distinguish Business Equality

"Same amount" may require matching currency, scale policy, and precision; never compare arbitrary `double` values.

### 41.3. Keep Code as the Executable Representation

Mathematical expressions make specifications easy to review; Java checkers and DB queries implement the oracle. Connect both via test cases and owner reviews.

---

## 42. Temporal Logic: "Always" and "Eventually"

Intuitive notation helps express temporal properties:

- \(G P\): **globally/always**, P holds at all times.
- \(F P\): **eventually**, P will hold at some point.
- \(P\,U\,Q\): P holds until Q occurs under the chosen logic semantics.

### 42.1. Safety

\[
G(\operatorname{available}\ge0).
\]

### 42.2. Liveness

\[
G(
\operatorname{eventCommitted}
\Rightarrow
F(\operatorname{eventProcessed}\lor\operatorname{escalated})
).
\]

This requires fairness assumptions, no permanent outages, and no lost history; otherwise liveness may not be achievable.

### 42.3. Bounded Liveness

In product SLOs, you may require:

> Every committed outbox event must be processed or dead-lettered within 5 minutes when dependencies meet defined operating conditions.

That is a time-bounded requirement, not unbounded \(F\).

### 42.4. Model Checking

For critical protocols (leader fencing, state transitions, lease ownership), a small model in TLA+/PlusCal, Alloy, or a state explorer can uncover interleavings that unit tests rarely hit. Passing model checking proves correctness **only for the modeled specification and assumptions**, not automatically for the real implementation.

---

## 43. Distinguishing Invariants, Expectations, and Metrics

| Question | Category | Verification |
|---|---|---|
| `available` is non-negative | Safety invariant | Snapshot/history checker |
| Each charge ID has at most one effect | Safety/history | Provider + ledger reconciliation |
| Outbox retry eventually succeeds | Conditional liveness | Traces + deadlines/watermarks |
| 99% of reads under 100 ms | Performance SLO | Histograms/load tests |
| Replica lag under 5 seconds | Freshness SLO | Replication metrics |
| 99.9% of requests succeed | Availability SLO | Request metrics |
| No tenant data leak | Security invariant | Negative tests/authorization oracle |
| DB node `UP` | Operational state | Engine health |
| Backups can be restored | Recovery property | Restore drill + correctness validation |

### 43.1. Do Not Infer Safety from p99 Dashboards

A system can be both fast and wrong.

### 43.2. Do Not Infer Consistency from Replica Count

Having RF=3 does not automatically provide linearizability, transaction atomicity, or protection against double charges.

### 43.3. Assign Severity

A retry that sends a duplicate email may carry different severity from a retry that double-charges a card; both are bugs, but release gates and mitigations require business decisions.

---

## 44. Designing a Test Pyramid per Invariant

~~~mermaid
flowchart TD
    SPEC["Business requirement"]
    MODEL["Formalized predicate / reference model"]
    UNIT["Unit + property tests"]
    INT["Real database integration tests"]
    CONC["Concurrency/history tests"]
    FAULT["Failover/network/restore tests"]
    PROD["Runtime reconciliation and alerts"]
    SPEC --> MODEL --> UNIT --> INT --> CONC --> FAULT --> PROD
~~~

### 44.1. Unit

Verify pure rules, boundaries, state transitions, and invalid inputs.

### 44.2. Integration

Verify atomic conditional updates, indexes, and transaction semantics on a real database.

### 44.3. Concurrency

Verify multiple clients and instances competing for shared resources.

### 44.4. Fault Injection

Test crashes, leader failovers, network partitions, retries, log delays, and restores in approved environments.

### 44.5. Runtime Reconciliation

Green pre-deploy tests do not guarantee production stays right forever. Use ledger audits, sampling, reconciliation, and alerts for continuously observable invariants.

---

## 45. Fault Injection: Inject Faults at the Right Points to Catch Bugs

A request passes through distinct points:

~~~text
A  Client starts call
B  Server receives command
C  Conditional update committed
D  Outbox record committed
E  Server sends response
F  Client receives success
G  CDC consumer receives event
H  External payment/email side effect
~~~

### 45.1. Intervals to Target

- Before B: request never reaches the server.
- After B, before C: rejection or timeout.
- After C, before E: committed, but response lost.
- Between D and G: CDC lag or outbox replay.
- After G, before H: consumer retry.
- After H, before consumer ACK: duplicate delivery.
- During leader election: stale owner writes.
- During restore: late events, resurrected deleted records.

### 45.2. Do Not Assume Every Point Is Separable

One DB may commit business state and outbox in a single transaction while another cannot. Your fault plan must match the actual architecture.

### 45.3. Seeds and Histories

Record workload seeds, node topology, network fault schedules, operation IDs, build versions, and trace artifacts for reproduction.

### 45.4. Testing Safety

Network partitions, node kills, disk-full conditions, clock skew, and destructive restores must run only in staging, disposable environments, or approved chaos programs.

---

## 46. Race Between Cancelling and Confirming a Hold

A `HELD` reservation can concurrently receive:

~~~text
confirm(reservationId)
cancel(reservationId)
~~~

### 46.1. Invariant

A reservation may transition to **only one** terminal outcome according to transition rules; never both sell and release inventory.

### 46.2. Postcondition

If `confirm` wins, `held` decreases and `sold` increases; a subsequent `cancel` must be rejected or invoke a separate business workflow.

If `cancel` wins, `held` decreases and `available` increases; a subsequent `confirm` must never sell already-released tickets.

### 46.3. CAS / Versioning

Use conditional transitions `status=HELD AND version=n` at the authoritative store. Two concurrent writers must never both receive successful transitions.

### 46.4. Check History

Do not assert only that final totals balance. Count successful terminal responses and external effects. Two success responses for `confirm` and `cancel` on the same reservation usually indicate a violation unless the contract explicitly supports compensation.

---

## 47. Race Between Expiry Job and Payment Callback

A customer's hold lasts until 10:00. The payment callback arrives right at 10:00 while the expiry worker runs concurrently.

### 47.1. Business Must Decide the Boundary

- Is payment considered successful at provider capture time or DB callback commit time?
- If payment capture occurred before expiry but the callback arrived late, should the reservation be recovered?
- If the hold expired and another customer bought the seat, how are refunds or alternate seats handled?

### 47.2. Rules Cannot Be Inferred from TTL Alone

DB TTL cleanup may be asynchronous and cannot resolve business conflicts between payments and holds.

### 47.3. State Transitions as CAS

`HELD -> CONFIRMED` and `HELD -> EXPIRED` compete on the same version. Only one wins, and the losing workflow must execute approved compensation/reconciliation rules.

### 47.4. Test

Use a controllable clock, callback delays, and fault injection around the boundary; verify zero oversell and zero double charge.

---

## 48. Determinism: Reducing Flaky Tests

### 48.1. Inject `Clock`

Use `Clock.fixed`, `Clock.offset`, or a fake clock for TTLs and domain expirations instead of real-time `sleep`.

### 48.2. Control Ordering

Allow the test harness to pause execution right before a CAS and release via latches, barriers, or proxy/fault hooks.

### 48.3. Bounded Waits

Poll eventual consistency with a deadline and progress checks rather than fixed 30-second sleeps.

### 48.4. Separate Namespaces

Give every test isolated event IDs and tenant IDs so concurrent or prior runs cannot interfere.

### 48.5. Never Ignore Flaky Tests

An intermittently failing concurrency test often reveals a real race condition. Capture traces and root-cause it instead of adding test retries until it turns green.

### 48.6. Time Data

Keep NTP synchronized when comparing logs across hosts, but never rely on wall clocks alone to establish a total order of operations in distributed tests.

---

## 49. Designing Representative Workloads

Inputs should include:

- Near-exhausted capacity states.
- Hot keys/partitions.
- Multiple tenants.
- Small/large records and legacy versions.
- Deletes and TTL expirations.
- Cross-zone network latency.
- Burst retries.
- Client connection drops.
- Reads across different replicas.
- Long-running batches/CDC.
- Failovers mid-write.
- Background index builds or compaction.
- Clock skew where the protocol permits testing it.
- Rebalances or restores.

### 49.1. Why Peak Load Matters

Races surface far more frequently under overload, growing queues, and rising retries. Correctness tests should include sustained workloads, not just one-second bursts.

### 49.2. Passing Performance Is Not Passing Correctness

Running at 100k QPS proves correctness only if history/evidence is simultaneously collected and predicates are checked.

### 49.3. Do Not Push Load So High That Evidence Is Lost

If the test harness drops logs or counterexamples, a `PASS` result cannot be trusted. Control throughput, sampling, and durable trace capture.

---

## 50. Observing Invariants in Production

Not every invariant can be checked across all data every second. You can layer mechanisms:

| Mechanism | Example | Limitation |
|---|---|---|
| Synchronous guard | Atomic conditional decrement | Must reside at the authority |
| Event-level validation | Reject invalid transition | May lack external state |
| Metrics counter | Rejected stale versions | Does not prove absence of silent violations |
| Sampled reconciliation | Compare orders and payment receipts | Does not cover every record |
| Partitioned full audit | Compute conservation across entity cohorts | Adds latency and cost |
| CDC invariant worker | Track versions, duplicate IDs | Depends on log completeness |
| Scheduled restore drill | Replay and verify deletions | Does not check live runtime state |
| Security negative probes | Wrong-tenant access denied | Finite coverage |

### 50.1. Responding to Violations

A `CONSERVATION_VIOLATION` alert must include:

- Affected scope.
- Evidence and source positions.
- Severity.
- Procedures to pause writes causing further corruption.
- Quarantine and reconciliation steps.
- Owner and escalation path.
- Never blindly auto-fix business data.

### 50.2. `UNKNOWN` Must Also Trigger Alerts

If the verifier loses read access, hits a CDC history gap, or cannot obtain a consistent snapshot, that is missing evidence—not proof of correctness.

---

## 51. Metrics and Tracing for Correctness

An example metric set:

~~~text
business_invariant_violation_total{
  invariant="no_oversell",scope="ticket"
}

business_invariant_check_total{
  invariant="no_oversell",outcome="pass|fail|unknown"
}

business_operation_total{
  operation="reserve",result="success|reject|unknown"
}

business_idempotency_duplicate_total{
  operation="charge",outcome="deduplicated|conflict"
}

business_reconciliation_lag_seconds{
  projection="orders_search"
}

business_unreconciled_outcome_count{
  operation="payment"
}
~~~

Metric names are illustrative and do not assume a specific framework or exporter is preinstalled.

### 51.1. Avoid High Cardinality

Never attach raw `orderId`, `requestId`, `email`, or `tenantId` arbitrarily as Prometheus labels. Store details in secure traces or audit logs via references.

### 51.2. Zero Violations Is Not Enough

If zero checks ran or the verifier is down, you cannot conclude the system is safe. Monitor **coverage**, last check timestamp, and error/`UNKNOWN` rates.

### 51.3. Record Witnesses

On failure, capture at minimum:

~~~text
invariantId
logical entity reference (pseudonymous)
observed commit/version/watermark
operation timeline
failure context
source/target deployment
checker version
repro seed
~~~

### 51.4. Avoid Alert Storms

One invariant violation can trigger thousands of symptoms; deduplicate incidents by invariant and scope while preserving full investigation details.

---

## 52. Classifying Failures: Test Failures Have Different Root Causes

| Symptom | Possible Cause | How to Distinguish |
|---|---|---|
| Negative counter | Race / lost update | History + conditional write evidence |
| Count mismatch | Stale / inconsistent snapshot | Read concern / watermark |
| Duplicate charge | Missing idempotency | Provider receipts, request IDs |
| Duplicate CDC event | Normal at-least-once delivery | Verify duplicate **effect** |
| Search returns old state | Eventual lag | Projection watermark and freshness contract |
| Search returns other tenant | Security bug | Auth context + filters/index |
| Timeout | Unknown outcome | Request ledger / commit evidence |
| Version decreases | Old event overwrite | Event sequence, target guard |
| Expired token accepted | Missing app check / clock skew | Expiry policy, time injection |
| Restore resurrects data | Deletion ledger gap | Backup point + delete history |
| Checker flags odd error | Oracle bug | Pure tests / reference model review |
| Test passes only once | Insufficient coverage | Repeat / targeted interleavings |

### 52.1. Separate Oracle Failures from System Failures

If the checker has a bug, fix the checker while preserving the original trace for re-verification. Never discard counterexamples before reaching a conclusion.

### 52.2. Never Weaken an Invariant on Failure

A regression may be critical; if the business changes a contract, obtain formal approval and write new tests rather than editing assertions just to make the build green.

---

## 53. Step-by-Step Process to Turn a Requirement into Automated Tests

### Step 1 — Write the Business Statement

For example: "One reservation request may deduct inventory at most once."

### Step 2 — Identify Entities and Scope

`eventId`, `requestId`, tenant, regions, active/expired lifecycle.

### Step 3 — Identify the Authority

The inventory store and request ledger are the authoritative sources. Never rely solely on an eventual cache.

### Step 4 — Write the Predicate

\[
\forall k,\quad\#\operatorname{ReserveEffect}(k)\le1.
\]

### Step 5 — List Commands and Outcomes

Reserve, retry, cancel, expire, confirm; `SUCCESS`, `REJECTED`, `UNKNOWN`.

### Step 6 — Write Pre/Postconditions

On success, deduct the exact quantity and create a receipt; on same-key retry, do not deduct again.

### Step 7 — Identify the Atomicity Boundary

Single atomic document, item, partition, or transaction? External provider involved? If coordinating multiple systems, require ledgers and reconciliation.

### Step 8 — Choose the Oracle

Consistent snapshot + event/receipt history or authoritative source.

### Step 9 — Build the Test Pyramid

Pure predicate tests → integration → concurrent duplicate retries → timeout/failover → restore.

### Step 10 — Select Coverage and Failure Injections

Last-unit race, exact retries, post-commit crash, stale leader, CDC delay.

### Step 11 — Define PASS/FAIL/UNKNOWN

Never return PASS when query history, logs, or source quorum are missing.

### Step 12 — Assign Owners and Release Gates

A critical safety violation must block release/cutover until resolved or an approved contract change follows governance.

---

## 54. A Practical Invariant Catalog

| ID | Predicate | Oracle | Severity |
|---|---|---|---|
| INV-01 | Never sell beyond capacity | Inventory + reservation history | Critical |
| INV-02 | At most one reservation effect per request ID | Idempotency ledger | Critical |
| INV-03 | At most one capture effect per payment operation | Provider + DB ledger | Critical |
| INV-04 | No duplicate active email per tenant | Unique guard/index | High |
| INV-05 | Users read only authorized tenant data | Auth + API/query tests | Critical |
| INV-06 | State transitions follow allowed graph | Event/version history | High |
| INV-07 | Record version never decreases | Versioned updates/CDC history | High |
| INV-08 | Expired tokens never authorize | Clock-controlled API oracle | Critical |
| INV-09 | Outbox intent exists for committed action | Atomic source transaction | High |
| INV-10 | External email/payment effects do not multiply on redelivery | Downstream receipts | High/Critical |
| INV-11 | Deleted PII is never served against policy | Deletion ledger + API/search | Critical |
| INV-12 | Projection eventually catches up to checkpoint | CDC watermark | Medium/High |
| INV-13 | Counter conservation at committed cut | Consistent state checker | High |
| INV-14 | Fencing rejects stale owner epochs | Destination write history | Critical |
| INV-15 | No lost ACKed writes under defined durability contract | Client+server history/restore | Critical |
| INV-16 | All operation IDs traceable on UNKNOWN | Request ledger coverage | High |

Severities are illustrative; internal systems may prioritize differently.

### 54.1. Do Not Bundle Multiple Invariants into One Assertion

`assertTrue(systemHealthy())` does not pinpoint what failed; a catalog with explicit IDs provides traceability.

### 54.2. Each Invariant Needs Its Own Implementation Strategy and Test Plan

Some are enforced by DB conditions, some by external reconciliation, and some by security testing.

---

## 55. Matrix of 40 Correctness Test Scenarios

| ID | Scenario | What Must Be Proven |
|---|---|---|
| V01 | Capacity = 0 | Reserve is rejected |
| V02 | Capacity = 1, 20 concurrent requests | At most one success |
| V03 | Quantity = 0 or negative | Input rejected, state unchanged |
| V04 | Quantity exceeds available | No hold created |
| V05 | Retry with same requestId/payload | Inventory not deducted twice |
| V06 | Retry with same requestId, different payload | Conflict, no effect change |
| V07 | Client timeout after commit before ACK | Reconcile UNKNOWN, no duplicate |
| V08 | Cancel same hold twice | Inventory released once |
| V09 | Confirm same hold twice | Sold incremented once |
| V10 | Concurrent confirm vs. cancel | Only one terminal outcome |
| V11 | Concurrent confirm vs. expiry | No oversell / double refund |
| V12 | Restock concurrently with reservations | Conservation and capacity rules hold |
| V13 | Integer overflow / negative counters | Rejected/flagged, no wrap-around |
| V14 | Concurrent creates with same normalized email | Unique per tenant |
| V15 | Two tenants using same email | Uniqueness scope honored |
| V16 | Email soft delete / re-register | Uniqueness policy honored |
| V17 | Tenant A accesses B's order | Denied / not leaked |
| V18 | Cursor from tenant B used in A | Denied / safely rebound |
| V19 | Cache key missing tenant prefix | Test detects isolation risk |
| V20 | Stale version update | CAS conflict |
| V21 | Concurrent state transitions | Allowed graph, monotonic version |
| V22 | Old CDC version arrives after newer version | No rollback |
| V23 | CDC duplicate delivery | No duplicate side effect |
| V24 | CDC gap exceeds retention | Projection not marked synchronized |
| V25 | Delete before old backfill insert | Record not resurrected |
| V26 | Token used at `expiresAt` | Denied per boundary |
| V27 | TTL cleanup delayed | Expired token still denied |
| V28 | Clock skew against lease | Stale owner fenced |
| V29 | Primary failover during reserve | Commit/dedup preserved |
| V30 | Replica read immediately after write | Meets read freshness contract |
| V31 | Network partition loses quorum | Unsafe writes rejected |
| V32 | Node crash during outbox processing | Idempotent replay |
| V33 | Payment provider charged, DB timeout | No second charge |
| V34 | Ledger restored older than provider state | Reconciliation required |
| V35 | Multi-shard inconsistent snapshot | Checker does not falsely PASS |
| V36 | Search eventual lag | Deadline/watermark respected |
| V37 | Search returns deleted or cross-tenant record | Security predicate catches it |
| V38 | Old backfill overwrites live update | Version guard protects state |
| V39 | High contention / IO throttling | Safety preserved even as availability drops |
| V40 | Oracle missing partial history | UNKNOWN rather than PASS |

**Note:** Node-killing fault injection, network partitions, clock skew, stale-data restores, and heavy load generation must run only in approved staging/disposable environments with safety limits.

---

## 56. Exercise 1 — Turn Business Statements into Invariants

Statements:

1. "Never sell more stock than exists in inventory."
2. "Each email belongs to only one active account per tenant."
3. "A delivered order never reverts to newly created."
4. "A refund request must never be processed twice."
5. "An expired login session cannot access the API."
6. "Deleted customer data must never reappear via search."

For each statement, write:

- Scope/entity.
- Assumptions.
- State or history predicate.
- Pre/postconditions.
- Independent oracle.
- One concurrency/failure test.
- When the result is UNKNOWN.
- Severity and owner.

---

## 57. Exercise 2 — Modeling Ticket Inventory

Suppose an event has `capacity = 5`.

Commands:

~~~text
reserve(requestId, q)
confirm(reservationId)
cancel(reservationId)
expire(reservationId)
restock(q)
~~~

Requirements:

1. Define the states of a reservation.
2. Write \(A+H+S=C\) and non-negativity rules.
3. Document pre/postconditions for each command.
4. Handle duplicate `requestId`.
5. Handle `confirm` vs. `cancel`.
6. Handle `confirm` vs. `expire` at the exact same timestamp.
7. Define oracles for inventory, holds, and receipts.
8. Create command sequences testing boundaries and faults.

---

## 58. Exercise 3 — Finding an Interleaving That Causes Oversell

Two Java instances both execute:

~~~java
long available = repository.readAvailable(eventId);

if (available > 0) {
    repository.writeAvailable(
        eventId, available - 1
    );
    repository.createHold(eventId, requestId);
    return SUCCESS;
}
return REJECTED;
~~~

Tasks:

1. Show an interleaving schedule between two clients that causes the bug.
2. Explain why `synchronized` in one JVM is insufficient.
3. Explain why the snapshot counter can remain non-negative even after overselling.
4. Design a conditional update, transaction, or ownership protocol.
5. Add an idempotency ledger.
6. Write a test with 20 concurrent requests competing for one ticket.
7. Inject a timeout after commit but before response.
8. Define which metrics and traces to retain.

---

## 59. Exercise 4 — Choosing Oracles for Eventual Consistency

A service writes to MongoDB Orders and streams via CDC to Elasticsearch. Product requires:

~~~text
After a PAID order is committed:
  The account page must show PAID immediately.
  Search may lag up to 10 seconds under normal conditions.
  Never expose an order to another tenant.
~~~

Requirements:

1. Define the contract for the authoritative account page.
2. Define the bounded liveness property for search.
3. Define the CDC watermark.
4. Identify which tests use the strongly consistent / RYW read path.
5. Identify which tests wait for eventual convergence.
6. Define a security invariant independent of lag.
7. Explain why the test must not PASS if CDC exceeds log retention.
8. Design alerts for late projections and missing history.

---

## 60. Exercise 5 — Testing Payment Idempotency

Suppose:

~~~text
charge(orderId, requestId, amount)
Provider processes payment
Client experiences timeout
Client retries same requestId
~~~

Tasks:

1. Write the invariant for external successful charges.
2. Define the `requestId` and payload-hash contract.
3. Define `SUCCESS`, `DEFINITELY_REJECTED`, and `UNKNOWN`.
4. Design authoritative ledger and provider receipt lookup.
5. Test duplicate retries from multiple app instances.
6. Test provider charge succeeding followed by DB crash.
7. Determine idempotency key retention duration.
8. Write a reconciliation oracle.
9. Distinguish at-least-once event delivery from at-most-once business effect.
10. Draft a runbook when a violation is detected.

---

## 61. Exercise 6 — Evaluating Post-Migration Correctness

You migrate `orders` from MongoDB to DynamoDB using backfill + CDC:

~~~text
Backfill copies order version 5
CDC applies version 8
Backfill finishes late and overwrites version 8
Search projection still has version 7
~~~

Requirements:

1. Identify which invariant was broken.
2. Design a version-guarded target write.
3. Define rules for duplicate and out-of-order CDC events.
4. Distinguish source authority from projections.
5. Use a consistent cut to compare datasets.
6. Verify tenant isolation and deleted records.
7. Write a property-based test generating reordered events.
8. Define cutover gates for source and target.
9. Explain when to roll back vs. when to reconcile.

---

## 62. Exercise 7 — Writing a Java Invariant Checker

Use `InventoryInvariants` as a starting point:

1. Add `reservedIds` and a `seatId` uniqueness checker.
2. Add `ReserveReceipt` history tracking.
3. Detect two success receipts for the same seat.
4. Detect duplicate `requestId` with differing payloads.
5. Generate 1,000 random states and command sequences.
6. Log random seeds on failure.
7. Use a test database with conditional writes.
8. Add a barrier-based concurrency test.
9. Use an independent oracle compared against the repository implementation.
10. Record `PASS`/`FAIL`/`UNKNOWN` and reproduction traces.

Do not run fault injection against production.

---

## 63. Exercise 8 — Designing a Distributed Testing Plan

A system consists of 3 NoSQL nodes, 5 Java API instances, an outbox worker, and a payment provider sandbox.

Create a plan covering:

- Safety and liveness invariants.
- Preconditions and postconditions.
- Concurrency workloads.
- Fault-injection points.
- Failover and leader election.
- Network partitions.
- Unknown write outcomes.
- External payment receipts.
- Event redelivery and CDC lag.
- TTL and expiry.
- Restore and migration.
- Security and tenant isolation.
- Test oracles and authoritative data.
- Coverage and `UNKNOWN` criteria.
- Artifacts and seeds.
- Go/no-go release gates.

Each test must document **assumptions**, **evidence**, **expected property**, and **when PASS must not be declared**.

---

## 64. Common Misconceptions

| Misconception | Better Understanding |
|---|---|
| "Testing `capacity=100` proves no overselling." | State and history must be checked under concurrency |
| "100 passing tests mean the invariant is guaranteed absolutely." | Tests have finite coverage |
| "NoSQL has no schema, so it has no invariants." | Business and data contracts still exist |
| "One API method equals one transaction." | Atomicity belongs to storage/protocol boundaries |
| "`synchronized` preserves correctness across multiple Java services." | JVM locks are not shared across nodes |
| "A non-negative counter guarantees no oversell." | The ledger may hold two holds for one ticket |
| "A valid final snapshot proves nothing ever went wrong." | History is required to catch transient violations |
| "Quorum replicas mean every operation is linearizable." | Specific protocols and consistency levels are required |
| "Reading from a replica always returns the latest data." | Reads may be stale depending on engine and level |
| "A timeout means the write failed." | It may have committed while the response was lost |
| "A retry is just like a new request." | Requires idempotency and unknown-outcome handling |
| "At-least-once delivery is a bug." | Duplicate delivery can be normal; effects must be deduplicated |
| "Exactly-once delivery guarantees exactly-once payment." | External side effects need ledgers and provider idempotency |
| "Checking uniqueness before insert is sufficient." | Check-then-insert has a race condition |
| "DynamoDB GSIs offer strong reads like the base table." | GSI reads are eventually consistent |
| "An atomic Redis script is durable across failover." | Atomic execution differs from replication durability |
| "Cassandra `LOCAL_QUORUM` is a global transaction." | Consistency level does not imply multi-table atomicity |
| "MongoDB `$inc` protects external providers too." | DB atomicity stops at the external boundary |
| "TTL cleanup runs right on time, so checking `expiresAt` is unnecessary." | Cleanup can be asynchronous |
| "Clocks across all nodes are identical." | Clock skew and time semantics must be modeled |
| "Lease expiration alone blocks stale workers." | Fencing is needed at the destination |
| "A 1-second search index delay violates every contract." | Must evaluate against specified freshness |
| "Waiting long enough will eventually pass." | Bounded liveness needs deadlines |
| "Old CDC versions don't matter since newer ones will overwrite them." | They can resurrect deleted data |
| "Backfills can always upsert unconditionally." | Old snapshots can overwrite newer versions |
| "Restoring data cleanly means it is business-correct." | Deletions, payments, and dependencies must be reconciled |
| "An oracle reusing production logic is independent." | It can reproduce the exact same bug |
| "Zero metric violations mean zero bugs." | The verifier may not be running |
| "Model checking proves all of production." | It proves only the model and its assumptions |
| "Passing performance tests mean correctness tests pass." | Fast and wrong is still wrong |
| "Flaky race tests should be ignored." | They may be genuine counterexamples |
| "Testing the happy path is enough." | Bugs hide in retries, failovers, and boundaries |
| "Tenant authorization is only an API concern." | Queries, caches, indexes, and exports can all leak |
| "UNKNOWN can be treated as PASS to avoid blocking deploys." | Absence of evidence is not evidence of safety |

---

## 65. Checklist for Turning Requirements into Verifiable Invariants

- [ ] Business statement rewritten unambiguously.
- [ ] Every invariant has an assigned owner.
- [ ] Entity, tenant, region, and data scopes defined.
- [ ] Source of truth identified.
- [ ] State, transition, and history properties distinguished.
- [ ] Safety, liveness, and SLOs separated.
- [ ] Failure and availability assumptions documented.
- [ ] Preconditions and postconditions written per command.
- [ ] Success, rejected, and unknown outcomes defined.
- [ ] Logical commit point / atomicity boundary specified.
- [ ] Sufficiently strong independent oracle selected.
- [ ] Mechanism exists to obtain consistent snapshots or commit histories.
- [ ] Stale reads are not flagged as violations when permitted by contract.
- [ ] Stale reads are not treated as PASS for strong contracts.
- [ ] Unit tests cover predicate boundaries and overflows.
- [ ] Model/reference tests cover command sequences.
- [ ] Property-based input and sequence generation in place.
- [ ] Integration tests run against a real database.
- [ ] Concurrency tests span multiple clients/instances.
- [ ] Tests cover timeout after commit before response.
- [ ] Tests cover duplicate retries with requestId/payload hash.
- [ ] Tests cover CAS/stale versions and conflicts.
- [ ] Tests cover expiry/cancel/confirm races.
- [ ] Tests cover failover and replica consistency.
- [ ] Tests cover CDC duplicates, reordering, and gaps.
- [ ] Tests cover restore and deletion reconciliation.
- [ ] Tests cover tenant isolation across API, query, cache, and search.
- [ ] Tests cover external side effects with a provider sandbox.
- [ ] Bounded liveness deadlines and fairness assumptions specified.
- [ ] `PASS`/`FAIL`/`UNKNOWN` outcomes defined.
- [ ] Request IDs, seeds, versions, and reproduction traces captured.
- [ ] Coverage and last checker-run monitoring in place.
- [ ] Raw PII/secrets excluded from test logs.
- [ ] Destructive faults never run on production outside approved programs.
- [ ] Triage and escalation process defined for violations.
- [ ] Business state never auto-remediated without approval.
- [ ] Regression tests added for every discovered incident.
- [ ] Release/cutover gates tied to invariant severity.
- [ ] Specifications and checker code versioned and independently reviewed.
- [ ] When business rules change, invariant cards and tests are intentionally updated.

---

## 66. Summary

**A business requirement becomes a verifiable guarantee only when we define what must always hold, within what scope and timing, under which operations and faults, and then collect sufficient evidence to verify it.**

Key principles:

1. **Start from the business statement, not the database command.** "No overselling" is the invariant; `$inc`, CAS, and transactions are merely mechanisms.
2. **Write explicit state, transition, and history properties.** A final snapshot does not prove a system never misbehaved.
3. **Separate safety from liveness.** "Never double-charge" differs from "the email is eventually sent."
4. **Define commit and atomicity boundaries.** A Java method or HTTP request is not automatically a distributed transaction.
5. **Use independent oracles and authoritative data.** Do not rely on stale caches or the implementation's own logic to validate itself.
6. **Test concurrency and faults at dangerous points.** Post-commit timeouts, duplicate retries, stale leaders, and expiry races matter more than happy paths.
7. **Follow each NoSQL engine's actual consistency contract.** Never infer linearizability solely from replica count or the word "quorum."
8. **Verify external side effects and downstream projections separately.** Outbox, idempotency, CDC, provider receipts, and deletion state have their own invariants.
9. **Missing evidence means UNKNOWN.** A silent or non-running check does not mean the system is safe.
10. **Automate across layers:** pure property checkers, model-based tests, database integration, concurrency/fault tests, and production reconciliation.

**Key takeaway: "Do not merely ask whether the feature works. Ask which state must never occur, which sequence of operations could produce it, and what independent evidence will catch it the moment it happens."**
