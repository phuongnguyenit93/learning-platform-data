# Race condition

## 1. When Individually Valid Requests Produce Wrong Outcomes Together

In the **Business logic security** chapter, a race condition is a situation where the outcome depends on the interleaving order or timing of concurrent operations. In business logic security, the concern is that such interleaving violates rules that each individual request appears to follow.

For example, a product has one unit remaining. Two requests both read that it is in stock, both pass validation, and both successfully create orders. The users may have authenticated properly, hold purchasing permissions, and submit valid data; the flaw lies in how the system coordinates operations on the shared resource.

The goal of this lesson is to turn "prevent race conditions" into verifiable requirements:

**Shared resource → business invariant → competing operations → atomic boundary → allowed outcomes → test evidence.**

After this lesson, learners should be able to:

- Identify gaps between condition checks and state mutations.
- Write invariants and state transition rules under concurrent requests.
- Select appropriate requirements for transactions, conditional updates, locks, versioning, and idempotency.
- Verify business outcomes, including across multiple replicas, retries, or stopped processes.

Thresholds and flows in this lesson are design examples. Specific mechanisms must be confirmed against the actual data model, storage technology, and business contract.

## 2. Simple Model of a Check-Then-Use Flaw

Suppose the processing code has the following logic:

```text
if read_available_stock(sku) >= quantity:
    create_order()
    write_available_stock(sku, previously_read_stock - quantity)
    return success
```

With initial stock of 1 and two requests each purchasing 1:

| Step | Request A | Request B | State or Observation |
|---|---|---|---|
| 1 | Read stock = 1 | | A assumes purchase is possible |
| 2 | | Read stock = 1 | B also assumes purchase is possible |
| 3 | Create order A | | One order accepted |
| 4 | | Create order B | Two orders accepted |
| 5 | Write stock = 0 | | |
| 6 | | Write stock = 0 | Final stock is still 0, yet 2 units were sold |

This exhibits both checking and using outside a single decision, and overwriting based on a stale value. Checking only that final stock is non-negative misses that the system oversold.

Replacing the write step with a subtraction without appropriate conditions and atomic boundaries could let two subtractions drive stock negative. Both order acceptance and related mutations must be protected.

### 2.1. TOCTOU

TOCTOU stands for **time of check to time of use**: state is checked at one point, but by the time it is used, it has changed.

Examples:

- Checking a promo code is unused before marking it used.
- Checking remaining seats before creating a registration.
- Checking an order is pending before cancelling or confirming it.
- Checking permissions on an object and modifying the object after permissions or ownership changed.

Shortening the gap between the two steps may make the bug harder to trigger, but does not turn two steps into one atomic decision.

### 2.2. Race Condition vs. Data Race

Data races typically refer to concurrent unsynchronized memory accesses under a language or platform memory model. A business race condition can exist even when all memory accesses within every process are completely safe.

Two different services reading and writing the same database, or an expiration job running concurrently with a confirmation request, can cause business flaws without any data race in application memory.

## 3. Starting from Invariants Instead of Tool Names

An invariant is a condition that must always be preserved across observable business states per contract. Do not merely require "use a lock" without stating what the lock protects.

| Flow | Invariant to Specify | Operations That May Compete |
|---|---|---|
| Inventory reservation | Total granted ownership does not exceed sellable quantity | Creating multiple holds, confirmation, expiration |
| Single-use promo code | An eligible subject has at most one accepted usage | Multiple requests using the same code |
| Event registration | Confirmed seats do not exceed capacity | Registration, cancellation, waitlist |
| Reversing an operation | A business outcome is not reversed multiple times | Retries, duplicate webhooks, periodic jobs |
| State transition | Transitions only from a valid source state to an allowed target | Concurrent cancellation and confirmation |
| Object editing | Does not silently overwrite changes unacknowledged by caller | Two users updating the same version |

An invariant must define its scope: per tenant, account, object, product, or system-wide. Also define what "accepted" means: committed, usage rights issued, or merely request queued for processing.

Example of a clearer requirement:

> For the same product within a tenant, the total quantity across active holds and confirmed sales must not exceed the controlled stock quantity. Every stock-allocating path must preserve this condition, including when requests arrive concurrently across multiple replicas.

### 3.1. Intermediate States and Decision Points

A transaction may have unpublished intermediate states. Invariants must hold at commit boundaries and at points where side effects or business rights become observable.

If a confirmation email, fulfillment event, or success response is emitted before the transaction finishes, external parties may observe a right that the database subsequently rolls back. Therefore, the ordering between commit and side effects must be specified.

A decision point, sometimes called a linearization point in designs requiring that property, is the logical point at which an operation takes effect in the ordering of competing operations. Not every distributed workflow has a single global point for the entire system; the specification must clearly state the scope it commits to.

## 4. Threat Model and Entry Points to Control

Actors may be legitimate users sending parallel requests, clients auto-retrying after timeout, replayed webhooks, or two internal jobs running on overlapping schedules. Exploiting this flaw requires no authentication bypass technique.

List the following:

1. Shared resources and their business limits.
2. Every path modifying the resource: APIs, legacy versions, admin UIs, consumers, expiration jobs, and operational tools.
3. Operations that must be mutually exclusive or produce only one outcome.
4. Ability of callers to repeat requests, swap idempotency keys, or use multiple accounts.
5. Failure timings: before commit, after commit but before response, during lease expiration, or on message redelivery.
6. Trust boundaries for tenant, owner, quantity, state, and data version.

Rate limiting can reduce load or limit exploitation attempts, but does not prove correctness under concurrency. Just two requests suffice to violate an invariant.

A lock used only on a public endpoint is insufficient if background jobs or admin paths update the same data differently. Every component with write access must obey the corresponding invariant-preserving mechanism.

## 5. Mechanisms to Preserve Invariants and Their Limits

### 5.1. Conditional Updates

For stock stored in a single record, a deduction decision can be expressed as a conditional update:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity;
```

Prerequisites are that the server has validated `quantity` as a positive integer within allowed bounds, numbers cannot overflow, and the caller is authorized for that tenant and product. Do not directly trust client-declared tenant or quantity.

The key requirement is that the check and subtraction execute as an atomic operation under the data store's semantics. Outcomes:

- Exactly one record updated: the deduction succeeded in the transaction under consideration.
- Zero records updated: must not produce a successful allocation based on an earlier read.
- Undetermined outcome due to error: reconcile the transaction or operation; do not assume no deduction occurred.

The statement above protects only the inventory update. If creating a reservation, storing idempotency, and recording events are also required, those parts need an appropriate transaction boundary or coordination protocol.

A constraint `available >= 0` may be added in the data store if supported. This constraint is an additional defense layer, not a replacement for validating positive quantities, correctness of allocation totals, or order creation rules.

### 5.2. Unique Constraints

A unique constraint fits requirements of "at most one record for the same business key," such as:

```text
single-use code redemption:
    (tenant_id, promotion_id, eligible_subject_id)

idempotent operation:
    (tenant_id, caller_scope, operation_type, idempotency_key)
```

Keys must reflect the exact business scope and identity canonicalization rules. Define whether cancelled or deleted records allow reuse.

Checking "record does not exist" then inserting at the application layer does not replace a unique constraint when multiple writers exist. Two transactions can both observe the non-existent state.

A unique constraint does not automatically enforce an aggregate limit such as "at most 100 people." Each person can be unique while the total still exceeds 100 if seat allocation is uncoordinated.

### 5.3. Optimistic Concurrency with Versioning

An update may require the current version to equal the version the caller read:

```sql
UPDATE business_object
SET state = :next_state,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :object_id
  AND version = :expected_version
  AND state = :allowed_source_state;
```

If no update occurs, the caller must handle the conflict per contract: re-read, ask the user to re-confirm, or perform bounded retries when safe.

Never silently omit the version condition and overwrite. All relevant writers must update the version under the same rule; a background job ignoring versions can defeat this mechanism.

Versioning prevents lost updates and guards record-level state transitions, but does not automatically maintain invariants spanning multiple objects.

### 5.4. Transactions and Locks

If multiple changes must succeed or fail together, a transaction within the same data domain may be needed. With pessimistic locking, competing operations must lock the same resource and hold the lock until the decision is finalized.

Requirements must state:

- Which rows, objects, or data sets the lock protects.
- Acquisition order across multiple locks to limit deadlocks.
- Wait timeout and outcome when the lock cannot be acquired.
- Rollback scope and retry conditions after conflict.
- Limits on how long a transaction holds resources.

Do not call a slow dependency or wait for user input while holding long-lived locks unless the design has clear justification and tight bounds.

Merely writing "use a transaction" is insufficient. Under certain isolation levels, two transactions can still both read an aggregate condition and insert records that falsify it. Choose a mechanism suited to the invariant, such as a conditionally updated counter, appropriate range locking, or an isolation level with the necessary properties.

If using serializable isolation, handle transactions aborted due to conflict and ensure retries do not repeat externally emitted side effects. That property applies only within the scope actually controlled by the data store and transaction, not automatically extending to external services.

### 5.5. In-Process Locks, Distributed Locks, and Single Writer

`synchronized`, mutexes, or in-memory locks can protect threads sharing the lock within one process. They do not protect records updated from multiple replicas or other jobs.

Distributed locks introduce additional scenarios:

- Lease expires while the old writer is still running.
- Writer pauses and resumes assuming it still holds authority.
- Lost connection leaves lock acquisition or renewal outcome uncertain.
- Data-writing component fails to check current lock ownership.

Fencing tokens can help if the target resource checks owner sequence or generation and rejects stale writers **atomically with the update operation**. Merely logging the token or checking it separately before writing still leaves a TOCTOU window.

A single-writer model or queue partitioned by resource key can also coordinate. However, all write paths must be controlled, handling duplicate messages, old writers after failover, and commit boundaries. An ordered queue does not automatically make external side effects execute exactly once.

## 6. Idempotency and State Transitions: Two Distinct Requirements

### 6.1. Idempotency Solves Repeating the Same Operation

With the same valid idempotency key and same payload within the protection window, the system must return outcomes consistent with a single logical operation, without creating extra resources or side effects contrary to contract.

Specify:

- Key scope by tenant, caller, and operation type.
- How request payloads are compared using a server-side canonical representation.
- Outcome when the same key is sent with a different payload.
- Behavior while the initial operation is still in progress.
- Outcome retention window and rules after expiration.
- Handling when commit succeeds but caller does not receive the response.

Do not return outcome data merely because the client knows a key; the caller must still be authorized for the corresponding operation and resource.

Idempotency does not prevent two distinct operations from competing for the same unit of stock. A user can supply two new keys or two different users can purchase simultaneously. Resource invariants must still be protected independently.

### 6.2. State Transitions Must Check and Update Together

Example of a stock hold with states:

```text
HELD -> CONFIRMED
HELD -> RELEASED
HELD -> EXPIRED

CONFIRMED, RELEASED, EXPIRED:
    no further transitions within this illustrative flow
```

Requirements must guarantee only one branch leaving `HELD` is accepted. If confirmation and expiration run concurrently, the system must not both sell the goods and return the same quantity to stock.

For branches returning stock to inventory:

1. Only the operation winning the transition from `HELD` to a return state may add stock back.
2. State transition and stock increment must share a transaction or a recoverable protocol.
3. Retries or repeated job runs must not add stock back again.

Expiration must be determined by defined server-side time sources and rules. Do not treat client timestamps as proof of validity.

If rules require checking expiration at decision time, do not take an early timestamp before waiting on a lock and treat it as still valid. State the time measurement point and exact boundary handling.

## 7. Example Requirement Specification: Reserving and Confirming Stock

### 7.1. Scope and Invariants

A hypothetical system has one item with 10 units within one tenant. Each request reserves 1 to 5 units. A reservation expires in 10 minutes; numbers are illustrative only.

This flow excludes restocking, post-sale returns, or warehouse transfers. Define:

- `A`: quantity still available to allocate.
- `H`: total quantity across reservations in `HELD` state.
- `C`: total quantity in `CONFIRMED` state.

Invariants:

```text
A >= 0
H >= 0
C >= 0
A + H + C = 10

Each reservation has at most one outcome leaving HELD state.
Each committed idempotent operation has one consistent outcome.
```

Creating a hold moves quantity from `A` to `H`. Confirming moves from `H` to `C`. Cancelling or expiring moves from `H` to `A`.

Passing the deadline does not automatically change data in the database. The design must define who executes the `EXPIRED` transition, when confirmation is rejected, and how quantities still in `HELD` are treated before the release job finishes. Delayed release may temporarily reduce available quantity; never double-allocate merely to increase availability.

Risk `R-BL-RACE-01` is multiple competing operations over-allocating stock, returning stock multiple times, or producing two outcomes for one reservation.

### 7.2. Verifiable Requirements Set

| ID | Requirement |
|---|---|
| SEC-RACE-01 | Every create, confirm, cancel, and expire operation must preserve the invariants within the defined tenant and item scope. |
| SEC-RACE-02 | The server accepts only integer quantities from 1 to 5, binds resources to the authorized tenant, and distrusts client-sent state or stock. |
| SEC-RACE-03 | Checking sufficient stock and allocating the hold must be an atomic decision. Creating the reservation, updating stock, saving the idempotency result, and writing the outbox must commit together in the example's single-store design. |
| SEC-RACE-04 | With initial stock 10, no releases or restocks, total allocated quantity across all replicas must not exceed 10. Changing idempotency keys must not grant rights beyond this limit. |
| SEC-RACE-05 | Same idempotency key within tenant, caller, and operation scope, with the same canonical payload, within 24 hours of commit outcome must map to the same operation. Different payload is rejected with a stable conflict code. |
| SEC-RACE-06 | While an operation with the same key is incomplete, competing requests must wait with a bound or receive an undetermined/pending status per contract; never create a second reservation. |
| SEC-RACE-07 | Only one transition out of `HELD` is accepted. Confirmation succeeds only if unexpired at the server decision point; cancellation or expiration branches return quantity to stock only once. |
| SEC-RACE-08 | Updates affecting zero rows because conditions no longer hold must not be reported as a newly succeeded change. Retries of committed results must be distinguished from winning a new state transition. |
| SEC-RACE-09 | Do not return success or emit external confirmation side effects prior to commit. Messages redelivered after commit must not duplicate side effects contrary to contract. |
| SEC-RACE-10 | All writers including APIs, consumers, expiration jobs, and admin tools must obey the invariant-preserving mechanism. In-process locks alone must not be used as evidence for multi-replica commits. |
| SEC-RACE-11 | When timeouts or process stops occur around commit time, the system must provide result lookup by operation identifier; do not assume failure and recreate with a new key. |
| SEC-RACE-12 | Record conflicts, winning transitions, idempotency replays, and reconciliation outcomes; do not log secrets or unnecessary sensitive payloads. |

The 24-hour window is the example's idempotency protection window, not a 24-hour validity for the reservation. Returning an old reservation creation result must not extend or resurrect an expired reservation. Current state must be separately queryable or clearly presented per contract.

After the protection window, clients must not assume old keys still block new operations. The system must state retention rules, key reuse, and reconciliation for late requests.

### 7.3. Pseudocode for Creating a Reservation

```text
reserve(authenticated_context, request):
    validate_quantity_and_bind_authorized_tenant(request)
    operation_key = trusted_scope + operation_type + request.idempotency_key
    fingerprint = canonicalize_and_fingerprint_relevant_payload(request)

    begin transaction:
        claim operation_key using database-enforced uniqueness

        if a committed operation already owns the key:
            verify caller authorization and matching fingerprint
            return its committed result without allocating again

        if key ownership is pending or uncertain:
            stop this branch with the bounded pending/conflict behavior

        atomically subtract quantity only when enough inventory exists

        if allocation did not succeed:
            rollback
            return business rejection

        create reservation(state=HELD, quantity, server_defined_expiry)
        persist committed-result data for operation_key
        append outbox event with a unique event identity

    commit transaction
    return the committed reservation result
```

This pseudocode describes semantics, not directly runnable transaction syntax. Key contention must follow the waiting, rollback, and committed-read semantics of the chosen store. Do not read dirty/uncommitted results and treat them as success.

In the insufficient-stock branch of the example, the transaction rolls back and does not persist a durable rejection result for the key. If a product wants to replay failure outcomes as well, it must add a retention policy and define whether the operation can be retried later when stock arrives.

The single-store transaction in the example does not include sending emails or calling external services. The outbox only creates the record to emit upon commit; side-effect processing happens in a later step.

## 8. Transaction Boundaries, Authorization, and Error Handling

### 8.1. No Default Transaction Spans All Services

If stock is deducted in database A and an order is created in service B, a failure between the two steps can leave a dangling state. A local transaction in A cannot roll back an outcome already accepted by B.

Designs can use reservations with clear lifecycles, outboxes, idempotent processing, compensation, and reconciliation. When doing so, specify:

- Permitted intermediate states.
- Who owns continuation, cancellation, or release.
- When success may be reported to the caller.
- Which safety invariants must still hold even when incomplete.
- Backlog age bounds and handling when self-recovery fails.

Compensation does not mean side effects never happened. A sent notification or already-consumed right cannot simply be erased from reality by a rollback.

With at-least-once outbox delivery, consumers must recognize duplicate events and execute side effects appropriately. If consumer data updates and processed-markers share a database, protect them within the same atomic boundary. If side effects are in external systems, rely on corresponding idempotency or reconciliation contracts, not merely an in-memory flag.

### 8.2. Permissions Can Change Between Check and Update

A request may check that a user is the owner, and then the object is transferred to another owner before the request writes. Specify when permissions must hold and on which version.

If permissions must remain valid at the update decision, the relevant permission condition or version must be checked within the same boundary effective with the mutation. Similarly, tenant and object must be bound in the update query, rather than fetching by `object_id` alone and dropping context.

If permissions live in another service or are cached, a promise of "immediate global revocation" requires dedicated consistency mechanisms and evidence. A bounded validity window may exist per contract, but must be stated explicitly; do not infer cross-system atomicity from a single token check.

### 8.3. Timeout Does Not Prove Rollback

Distinguish three scenarios:

| Failure Point | What Can Be Known | Handling to Specify |
|---|---|---|
| Before transaction starts | No mutation decision occurred from that transaction | Can retry per contract, still checking idempotency |
| After confirmed transaction rollback | Changes in transaction did not commit | Bounded retry if error conditions allow |
| After commit but before response, or commit outcome unknown | Reservation and event may already exist | Lookup by operation, do not blindly re-allocate |

Retries after deadlocks or conflicts must restart reading and decision evaluation on current data. Do not reuse an "in stock" conclusion read before an aborted transaction.

## 9. Concurrency Testing and Acceptance Criteria

### 9.1. Control Interleavings Rather Than Only Increasing Request Counts

Useful tests actively create contention points:

1. Prepare data state and test clock.
2. Use barriers or synchronization points in the test environment so operations arrive together right before the competing decision.
3. Let them proceed in the orders to be verified.
4. Wait for all related transactions and jobs to finish or time out.
5. Reconcile outcomes against invariants in the database and at side-effect emission points.

Simply adding a sleep or running high load hoping bugs appear makes tests hard to reproduce. Synchronization points and fault-injection hooks belong only in test environments, never creating arbitrary control paths in production.

Tests must run across multiple replicas when requirements cover multiple replicas. A test calling functions within a single process does not prove locking or transactions work across all write paths.

### 9.2. Verification Matrix for the Example

| Test Case | Setup and Stimulus | Expected Outcome |
|---|---|---|
| T01 — Contending for stock | Initial stock 10; 100 valid requests, distinct keys, each reserving 1; no expirations, no infra errors, no earlier limits blocking | Exactly 10 new reservations accepted; total held 10, available 0 |
| T02 — Same idempotency key | Multiple requests with same tenant, caller, key, and payload when stock suffices | Only one reservation created and deducted once; responses follow replay or pending rules |
| T03 — Key with different payload | Two requests sharing key scope with different quantities | At most one payload wins ownership; conflicting request creates no extra reservation |
| T04 — Confirm and cancel | Two valid operations race on one unexpired `HELD` reservation | Only one branch leaving `HELD` wins; never both return stock and confirm sale |
| T05 — Confirm and expire | Control clock around deadline, race expiration job and request | No confirmation past expiry per rule; job only expires when due; never two outcomes |
| T06 — Repeated release | Job or cancel request sent multiple times | Stock returned at most once for that held quantity |
| T07 — Pre-commit fault | Stop execution after deducting stock but before transaction commits | Transaction leaves no orphaned reservation or isolated stock deduction after rollback |
| T08 — Lost response | Commit succeeds then response drops; client retries same key | Returns or looks up old outcome; no new reservation created |
| T09 — Multiple writers | API, consumer, and job across replicas mutate resource concurrently | Invariants hold; no write path bypasses shared mechanism |
| T10 — Stale version | Two updates rely on the same version | No silent overwrite; losing branch handles conflict per contract |
| T11 — Duplicate message | Replay same event after commit | Creates no duplicate side effects contrary to contract; evidence of event recognition |
| T12 — Stale lease | For lease-based designs, let old writer continue after ownership shifted | Old writer cannot mutate data based on expired authority |
| T13 — Tenant and permission boundaries | Spoof declared tenant or change permissions/ownership before decision | No out-of-scope resource changes per committed semantics |
| T14 — Invalid quantities | Send 0, negative, over-limit, or out-of-range values | Rejected before mutation; never increases stock via subtracting negative numbers |

T01 must count **new reservations and allocated quantities**, not only successful HTTP responses. T02 may have multiple successful replay responses yet still only one reservation; that is correct behavior.

After each case, check inventory data, reservation set, idempotency state, and outbox. If notifications were emitted or consumers produced results, reconcile those side effects.

### 9.3. Evidence and Limits of Testing

Reports should document replica count, isolation level, initial state, request count, interleaving schedule, fault-injection points, clock, and final state. For timing bugs, retain traces sufficient to reproduce decision ordering without logging secrets.

One run finding no violations does not prove every interleaving is safe. Evidence must combine invariant design, execution constraints, and targeted concurrency cases.

Under valid contention, also measure wait times, deadlocks, retry counts, and completion rates. A design that is safe but holds locks indefinitely can cause denial of service. Wait bounds and failure behaviors must be in the operational contract.

## 10. Linking Requirements to Risks and Architecture

| Risk or Goal | Requirement | Architectural Decision | Evidence |
|---|---|---|---|
| R-BL-RACE-01: Over-allocation | SEC-RACE-01, 03, 04 | Conditional allocation within transaction | T01, T09 and conservation equation |
| Creating two reservations on retry | SEC-RACE-05, 06, 11 | Unique business key, result persistence, and reconciliation | T02, T03, T08 |
| Confirm and return stock both win | SEC-RACE-07, 08 | Conditional state transition with quantity update | T04, T05, T06 |
| Emitting confirmation for rolled-back transaction | SEC-RACE-03, 09 | Outbox committed together, deduplicating consumer | T07, T11 |
| Local lock misses other writers | SEC-RACE-10 | Shared mechanism and control over all write paths | T09, T12 |
| Using client data to bypass scope | SEC-RACE-02 | Server-side tenant, permission, and quantity binding | T13, T14 |

During the development lifecycle, schema changes, adding jobs, or adding an endpoint can open a new write path. Re-examine atomic boundaries and corresponding tests, rather than checking only whether the new request authenticates.

## 11. Logging and Operational Handling

Useful information for investigation includes:

```text
request_id, operation_reference
resource_reference within loggable scope
operation_type
expected_version, observed_version if applicable
transition_from, transition_to
decision = committed | replayed | rejected | pending | uncertain
reason = insufficient_stock | state_conflict | version_conflict | ...
transaction_or_event_reference
lock_wait_duration, retry_count
```

There is no need to put raw idempotency keys, credentials, or full payloads into logs. If correlation identifiers are needed, use protected internal representations with appropriate retention policies.

Metrics to monitor:

- Version, state, and idempotency conflict counts.
- Lock wait time, transaction timeouts, deadlocks, and retries.
- Count of operations with undetermined outcomes or pending reconciliation.
- Unreleased expired reservations and backlog age.
- Discrepancies between inventory, held quantities, sold quantities, and related events.
- Duplicate side effects or detected duplicate events.

Do not attach arbitrary request IDs or user IDs as unbounded metric labels. Rising conflict rates may stem from legitimate load, client bugs, or abuse; combine business data with system health.

Data-repair tools must also preserve invariants and produce audit trails. An admin command adding stock as a "quick fix" can hide discrepancies or push allocated units past source supply. When a violation is detected, isolate the faulty path, reconcile operations, and remediate through a verifiable process.

## 12. Common Specification Errors

| Statement | Missing Element | How to Write Clearer |
|---|---|---|
| "Use locks to prevent races" | Missing scope, writers, and invariants | State protected resource, decision point, and all write paths |
| "Transactions are enough" | Ignores isolation level and external data | Specify mechanism guarding competing conditions and boundary limits |
| "Idempotency prevents overselling" | Two distinct operations still compete for the same stock | Keep deduplication requirements and resource invariants separate |
| "Non-negative final stock passes" | Updates may be lost while overselling occurred | Reconcile total allocated quantity and conservation equation |
| "On timeout, start over" | May have already committed | Reconcile by operation and preserve retry identity |
| "Scheduled job runs only once" | Overlapping schedules, restarts, or redeliveries can occur | Design state transitions and side effects to tolerate repetition |
| "Lease valid at start is safe" | Old writer can continue after losing authority | Control write authority at target resource and block stale writers |
| "Throttling requests fixes the bug" | Two requests can still collide | Protect atomicity; use rate limits to control load |
| "Updating 0 rows still returns success" | Confuses losing condition with executing mutation | Distinguish replay, current state, and new state transition |

## 13. Practice Exercise

You are designing an event registration system with 100 seats supporting 5-minute holds, confirmation, and cancellation. Write a requirement set covering:

1. Invariants on seat counts and state transitions.
2. Scope of tenant, registrant, idempotency key, and protection window.
3. Atomic boundaries for holding, confirming, cancelling, and expiring.
4. Handling two requests with different keys competing for the last seat.
5. Behavior when commit succeeds but response is lost, jobs run repeatedly, or an old writer returns.
6. A test case with barriers, a competing state-transition case, and a duplicate side-effect case.
7. Traceability chain from risk to requirement, architectural decision, and evidence.

Self-check: **If you swap the order of two valid operations, which outcomes can the system produce, and in every permitted outcome which invariants must still hold?** If documentation describes only each request in isolation, add behavior for when they compete for the same resource.
