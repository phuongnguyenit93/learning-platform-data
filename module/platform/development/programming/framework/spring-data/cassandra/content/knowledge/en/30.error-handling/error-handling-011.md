# Handling LWT or `@Version` Conflicts by Business Rules in Spring Data Cassandra

When multiple requests concurrently modify the same entity in **Spring Data Cassandra**, the system must decide which operation succeeds, which is rejected, and how to respond to the user. Apache Cassandra supports **Lightweight Transactions (LWT)** for conditional writes; Spring Data Cassandra can use `@Version` to implement **optimistic locking** on entities. Both detect competing modifications, yet **detecting a conflict is only a technical step**. The business outcome also depends on current state, safe command repeatability, and distributed system conditions.

This lesson belongs to the **Error Handling** chapter of the `SPRING_DATA_CASSANDRA` module, building on entity mapping, repositories, `CassandraTemplate`, CQL, partition keys, consistency, and performance control. The running example is a booking request: `PENDING` can transition to `CONFIRMED` or `CANCELLED`, whereas an already cancelled request cannot be confirmed using stale data.

## 1. Understanding Conflicts Correctly in Cassandra

### 1.1. Why Read-Then-Write Can Still Go Wrong

Suppose two staff members simultaneously load request `R-42` in `PENDING` state:

```text
T0: A reads R-42 = PENDING, version = 7
T1: B reads R-42 = PENDING, version = 7
T2: A writes status = CONFIRMED
T3: B writes status = CANCELLED
T4: Outcome depends on mutations and timestamps,
    potentially contradicting the decision A/B originally saw
```

With unconditional CQL writes (`UPDATE ... SET status = ...`), Cassandra does not automatically know that `CONFIRMED` and `CANCELLED` are mutually exclusive transitions. Cassandra's write reconciliation relies on timestamps, which differs from business-level version enforcement. Raising read/write consistency levels **does not replace** a state condition evaluated at mutation time.

With LWT, the system sends the equivalent of: "Change to `CONFIRMED` **only if** the record is still `PENDING` and version is still `7`." Returning `[applied] = false` means the condition did not apply; this is usually a **detected conflict**, not a network failure to auto-retry indefinitely.

### 1.2. Distinguishing Three Outcome Classes

| Signal | Meaning | Appropriate Action |
| --- | --- | --- |
| LWT returns `[applied] = true` | Condition satisfied and mutation applied | Return success; proceed with post-write steps per design |
| LWT returns `[applied] = false` | Condition did not match the checked state | Re-read and classify as already processed, invalid state, or stale version |
| `@Version` raises `OptimisticLockingFailureException` | Record failed version check when saved under optimistic locking | Treat as a domain-handleable conflict; re-read if needed to classify |
| Driver reports timeout, unavailable, connection error | No reliable outcome received or request could not execute | Separate **uncertain whether applied** from deterministic failure; reconcile and bounded-retry |
| CQL syntax, mapping, or data type error | Implementation bug or bad input data | Fix technical bug; do not retry along the business-conflict branch |

Never lump everything into one `catch (Exception)` and return HTTP `409`. In particular, a timeout after sending a mutation **does not prove** the mutation never occurred. For an operation with effects outside Cassandra, a faulty retry can trigger those effects twice.

## 2. Designing State and Partitions Before Choosing a Locking Mechanism

LWT evaluates conditions within the scope of the relevant partition. Design a read/write table keyed cleanly:

```sql
CREATE TABLE bookings_by_id (
    tenant_id uuid,
    booking_id uuid,
    status text,
    version bigint,
    confirmed_at timestamp,
    cancelled_at timestamp,
    last_command_id uuid,
    PRIMARY KEY ((tenant_id, booking_id))
);
```

The partition key is `(tenant_id, booking_id)`. Every operation on a booking must supply both values; never scan the whole table just to find rows with `status = 'PENDING'`. If the app also needs to list bookings by user or date, design dedicated query-oriented read tables. **An LWT condition on one partition does not create an atomic transaction across multiple tables or multiple partitions.**

Before writing code, define states as a state machine:

| Current State | `Confirm` Command | `Cancel` Command |
| --- | --- | --- |
| `PENDING` | Allowed to transition to `CONFIRMED` | Allowed to transition to `CANCELLED` |
| `CONFIRMED` | Check whether the exact same command was already processed; if a different command, apply business duplicate policy | Reject or route into a separate post-confirmation cancellation flow |
| `CANCELLED` | Reject; do not resurrect automatically | If exact resubmission of the same command, return prior result; otherwise handle per policy |

Real systems may also include `EXPIRED`, `REFUNDED`, user permissions, time cutoffs, or resource quotas. Those conditions must be checked in the service/domain layer. State previously seen by the client is insufficient to prove a transition remains valid at write time.

## 3. Approach 1: Optimistic Locking with `@Version`

### 3.1. When Is It Suitable?

`@Version` fits when the application routinely reads an entity, edits a few properties, saves via a Spring Data Cassandra repository or `CassandraTemplate`, and wants to **avoid overwriting changes from a newer version with a stale one**. Spring Data Cassandra uses conditional writes under the hood to enforce version checks; when the version no longer matches, saving can throw `OptimisticLockingFailureException`.

Simple entity example with a single-column partition key:

```java
import java.util.UUID;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("booking_demo_by_id")
public class BookingDemo {
    @PrimaryKey
    private UUID bookingId;

    private String status;

    @Version
    private Long version;

    // Constructor, getters, and setters
}

public interface BookingDemoRepository
        extends CassandraRepository<BookingDemo, UUID> {
}
```

This is a standalone example simplifying the key to focus on `@Version`. In multi-tenant systems, map the composite key matching the actual table. The `version` column must exist in the schema and be managed consistently; avoid giving it an independent TTL that could expire `version` while business state remains.

**Principle:** never manually modify `version` to "force a save to succeed". Let the framework verify and increment the version. Verify the exact `@Version` contract of your project's Spring Data Cassandra version—especially `save` on new entities, missing rows, or when mixing repositories with manual CQL.

### 3.2. Read – Verify Intent – Save – Handle Conflict

Example update command carrying a client-supplied `expectedVersion`:

```java
public BookingDemo updateStatus(
        UUID bookingId,
        String requestedStatus,
        long expectedVersion) {

    BookingDemo booking = repository.findById(bookingId)
        .orElseThrow(() -> new BookingNotFoundException(bookingId));

    if (!Objects.equals(booking.getVersion(), expectedVersion)) {
        throw new BusinessConflictException(
            "STALE_VERSION", "Data has changed, please reload");
    }

    assertTransitionAllowed(booking.getStatus(), requestedStatus);
    booking.setStatus(requestedStatus);

    try {
        return repository.save(booking);
    } catch (OptimisticLockingFailureException e) {
        throw new BusinessConflictException(
            "CONCURRENT_MODIFICATION", "State changed while saving", e);
    }
}
```

`BusinessConflictException`, `BookingNotFoundException`, and `assertTransitionAllowed` are illustrative domain components to be defined in the application. Relevant Spring imports are `org.springframework.dao.OptimisticLockingFailureException` and `org.springframework.data.cassandra.repository.CassandraRepository`.

Crucially, there are **two checks**:

1. Comparing `expectedVersion` against the freshly loaded entity protects **stale client intent** (e.g., a form opened 10 minutes ago). Skipping this step and blindly loading the latest DB row to modify lets `@Version` save even though the user acted on outdated state.
2. `repository.save` with `@Version` protects **the window between the service's read and write**. Another writer may commit after the read and before `save`.

`@Version` protects reliably only when every writer modifying the entity participates in the same versioning protocol. Manual CQL statements or external systems performing unconditional writes can break Spring Data Cassandra's assumptions.

### 3.3. Classifying Exceptions by Business Meaning

After `OptimisticLockingFailureException`, re-read the booking by full primary key to determine the cause. For instance:

- Booking no longer exists: return `404`, `410`, or the domain equivalent per API contract.
- Booking already reached the target state via **the exact same command id**: return the prior outcome if the operation is defined as idempotent.
- Booking reached the target state via a different command: may still be a conflict if the actor, approval rules, or external effects differ.
- Booking is in a mutually exclusive state (`CANCELLED` when attempting `CONFIRMED`): return a transition error; do not auto-correct it.
- Booking is still `PENDING` yet version bumped due to editing another attribute: depending on conflict scope, ask the client to reload or perform a controlled rebase.

Do not turn every conflict into "success because the final state looks similar". For payments, permission grants, or reservations, **who acted, which command id ran, and which side effects occurred** can be essential parts of idempotency.

## 4. Approach 2: Writing Business Conditions Directly with LWT

### 4.1. CQL Compare-and-Set on Status and Version

When you need explicit conditions like "confirm only if the booking is `PENDING` at the observed version", LWT lets you express the predicate directly in CQL:

```sql
UPDATE bookings_by_id
SET status = 'CONFIRMED',
    version = 8,
    confirmed_at = ?,
    last_command_id = ?
WHERE tenant_id = ? AND booking_id = ?
IF status = 'PENDING' AND version = 7;
```

In production code, `7` and `8` come from `expectedVersion` and `expectedVersion + 1`; never hard-code them. For every booking, standardize initial version and increment rules. Columns `status`/`version` must be initialized on creation. An `IF version = 7` condition will fail if the current version is `null` or the row lacks the expected state.

If you only care about status, `IF status = 'PENDING'` works, though adding `version` catches concurrent edits to other fields that left `status` unchanged. You can also use `INSERT ... IF NOT EXISTS` on creation or `DELETE ... IF ...` for conditional deletion; each carries distinct business semantics and LWT cost.

### 4.2. Example Using Java Driver in a Spring Application

When you want to inspect the `[applied]` flag directly and classify results, `CqlSession` is the direct approach. Example conditional update with a validated `expectedVersion`:

```java
public boolean confirmWithLwt(
        UUID tenantId,
        UUID bookingId,
        long expectedVersion,
        UUID commandId,
        Instant confirmedAt) {

    long nextVersion = Math.addExact(expectedVersion, 1);

    SimpleStatement statement = SimpleStatement.newInstance(
        "UPDATE bookings_by_id " +
        "SET status = ?, version = ?, confirmed_at = ?, " +
        "last_command_id = ? " +
        "WHERE tenant_id = ? AND booking_id = ? " +
        "IF status = ? AND version = ?",
        "CONFIRMED", nextVersion, confirmedAt, commandId,
        tenantId, bookingId, "PENDING", expectedVersion
    );

    Row result = cqlSession.execute(statement).one();
    if (result == null) {
        throw new IllegalStateException("LWT returned no result row");
    }
    return result.getBoolean("[applied]");
}
```

`SimpleStatement`, `Row`, and `CqlSession` belong to DataStax/Apache Cassandra Java Driver 4.x. `Math.addExact` catches integer overflow instead of silently wrapping versions. For high-volume repeated operations, use a `PreparedStatement` with bound values and configure timeouts/consistency to match your design.

A `false` result merely says **the condition did not match**. It does not distinguish whether the booking does not exist, was already confirmed, was cancelled, or had a changed version. Run a read by key to classify it; do not treat extra columns returned in LWT result rows as an immutable contract across every CQL/driver variant.

### 4.3. Where `CassandraTemplate` and Repositories Fit

Repositories and `CassandraTemplate` support entity mapping and standard CRUD; `@Version` suits read-modify-save entity flows. LWT CQL allows expressing **multi-column domain conditions** in a single statement and acting on `[applied]` explicitly. Both can coexist in one application, provided you standardize the protocol:

| Requirement | Recommendation | Why |
| --- | --- | --- |
| Prevent overwriting an entity across concurrent editors | `@Version` with version-aware repository/template | Less manual CQL; version checked through mapping |
| `Confirm` only when `status = PENDING` and `version` matches | LWT CQL with `IF status = ... AND version = ...` | Business invariant is explicit right at the write |
| Create booking only if key does not exist | `INSERT ... IF NOT EXISTS` | Prevents duplicate primary key creation when required |
| Logging stats or events without state-transition contention | Consider regular writes with dedicated idempotency | LWT has higher coordination cost than regular writes |

Never place `@Version` on an entity and assume **every** `cqlSession.execute` automatically checks version. When updating manually, include both the predicate and version increment in your mutation. Conversely, when using repository `save`, never manually increment version prior to calling `save`, or it will mismatch what the framework expects.

## 5. Translating Technical Results into Business Responses

### 5.1. Post-Write Decision Tree

```mermaid
flowchart TD
    A[Read and validate command] --> B{State and version valid?}
    B -- No --> C[Return domain error]
    B -- Yes --> D[Execute LWT or versioned save]
    D --> E{Write succeeded?}
    E -- Yes --> F[Return success]
    E -- Deterministic conflict --> G[Re-read by key]
    G --> H{Same command id already processed?}
    H -- Yes --> I[Return idempotent result]
    H -- No --> J[Return conflict with current state]
    E -- Indeterminate outcome --> K[Reconcile command id and state]
    K --> L{Already applied?}
    L -- Yes --> I
    L -- Unclear --> M[Bounded retry or report temporarily indeterminate]
```

An HTTP request needs an **operation identifier** (`commandId`/idempotency key) if clients can resend due to flaky networks. Storing `last_command_id` illustrates a sequential update flow on one booking; for reconciling many commands over longer periods, design a dedicated command ledger with its own lifecycle, keys, and query rules. A single `last_command_id` column gets overwritten by subsequent writes and **is insufficient** as a long-term idempotency history.

### 5.2. Example API Responses

For REST APIs, status codes should reflect outcomes callers can act on:

| Scenario | Common HTTP Status | Payload to Return |
| --- | --- | --- |
| Mutation applied | `200` or `204` | Updated booking/version or command result |
| Identical prior command already executed | Success code per contract | Same result as original command, no extra side effects |
| State forbids transition | `409 Conflict` | `INVALID_STATE_TRANSITION`, new state if caller is authorized to see it |
| Version in body is stale | `409 Conflict` | `STALE_VERSION`, instruction to reload |
| Client sent stale `If-Match` header | `412 Precondition Failed` | Version/ETag mismatch per HTTP contract |
| Booking not found | `404 Not Found` | Appropriate error code without leaking other tenants' data |
| Cassandra temporarily unavailable | `503 Service Unavailable` or suitable infrastructure error | Indicates caller may retry later; do not assume mutation definitely did not happen |

Illustrative `409` payload:

```json
{
  "code": "INVALID_STATE_TRANSITION",
  "message": "Cannot confirm a request that has been cancelled",
  "bookingId": "e0a11456-3173-4c41-b1e1-f21e8a63d33d",
  "currentStatus": "CANCELLED",
  "currentVersion": 8,
  "retryable": false
}
```

Return `currentStatus`/`currentVersion` only when the caller is authorized to read the booking. Do not use a weak-consistency re-read to assert absolute update ordering in multi-replica clusters; consistency policies must match the accuracy promised by the API.

## 6. Retries: When to Retry and When Not To?

**Never blindly retry with a stale version.** Once `IF version = 7` returns `[applied] = false`, resending the exact same condition unchanged will keep failing while adding LWT cost. Even after reading version 8, never automatically switch the condition to 8 **without re-evaluating business rules**: the booking might have transitioned to `CANCELLED`.

| Operation Kind | Can Auto-Retry? | Conditions |
| --- | --- | --- |
| Editing mergeable display descriptions | Possibly | Re-read, recompute change, validate invariants, cap attempts |
| Confirming/cancelling a booking | Usually do not auto-switch to newer version | Must re-check state; replay exact command only when idempotency is guaranteed |
| Charging payment, issuing tickets, emitting external events | Only with idempotency and reconciliation mechanisms | LWT success in DB does not make external side effects atomic |
| Timeout/network error | Possibly after reconciliation, with backoff | Prior attempt outcome may be unknown; avoid executing twice |
| Confirmed conflict via `[applied] = false` | Do not replay verbatim | Condition failed; requires a fresh business decision |

If business rules permit server-side retries, keep attempt caps small, use exponential backoff with jitter, enforce an overall deadline, and track contention metrics. For decisive user actions, prefer **returning a clear conflict to the client** so the user sees the new state.

### 6.1. Retry Pattern with Invariant Re-Verification

Suppose two processes concurrently update a mergeable description field. A safe pattern is:

```text
repeat at most N attempts:
    current = readByPrimaryKey()
    if current missing: stop NOT_FOUND
    if current.status no longer permits edit: stop INVALID_STATE
    nextValue = merge(userIntent, current.value)
    result = compareAndSet(current.version, nextValue)
    if result applied: return SUCCESS
    if result condition false: repeat after bounded backoff
stop CONFLICT
```

`merge` must honor the original intent rather than letting the client blindly overwrite the entire current value. This pattern does not apply by default to confirmations, payments, or irreversible state transitions.

### 6.2. Indeterminate Outcome After Timeout

When the client receives no clear response from Cassandra, the command may not have run, may be running, or may have applied with a lost response. For critical operations:

1. Persist a stable `commandId` alongside the conditional mutation whenever possible.
2. Read the source state using full key and appropriate consistency to determine whether the command applied.
3. If still unverified, use reconciliation or a controlled retry queue; never immediately re-trigger non-idempotent side effects.
4. Expose explicit processing states like `PROCESSING`/`UNKNOWN` where asynchronous confirmation is needed, with a lookup endpoint by `commandId`.

A single post-timeout read is sometimes still **not enough** to conclude a command definitely never happened, due to network delays or propagation under the chosen consistency level. For workflows involving financial transactions or external systems, design idempotency and reconciliation at the business tier instead of relying on a single `SELECT`.

## 7. Consistency, Atomicity Limits, and Performance

### 7.1. LWT Is Not a Multi-Table Transaction

LWT uses consensus to enforce conditional updates within a partition's supported scope. If a booking is mirrored to `bookings_by_customer` or a daily listing table, `UPDATE bookings_by_id ... IF ...` **does not atomically update** those other tables.

A practical architecture is:

```text
API Confirm
    |
    v
LWT on bookings_by_id (source of truth for state)
    |
    +-- applied=false --> classify conflict
    |
    +-- applied=true --> write/push changes to read tables, events
                           |
                           +--> retry / reconciliation on partial failure
```

Between writing source state and updating listing tables, propagation lag can exist. If re-confirming a booking is sensitive, the service must check the source record before acting. When publishing events or calling external systems, use idempotent design, outboxes/ledgers, or reconciliation workflows; Cassandra does not provide atomic distributed transactions with a message broker.

### 7.2. `SERIAL`/`LOCAL_SERIAL` and Regular Consistency

LWT uses **serial consistency** for the conditional/consensus phase and a regular consistency level for the read/write phase. Choosing `SERIAL` vs. `LOCAL_SERIAL` must fit the number of datacenters, desired consistency scope, and deployment topology. Picking `LOCAL_SERIAL` solely for lower latency may be wrong if competing commands span datacenters and require global consistency.

Regular `QUORUM`/`LOCAL_QUORUM` consistency for reads/writes does not turn a normal `UPDATE` into CAS either. Use `IF` or `@Version` whenever conditional concurrency control is needed. Every service modifying shared state must adhere to the same write protocol and consistency policy.

### 7.3. Cost Under High Contention

LWT requires extra coordination rounds compared to regular writes. When many writers contend on the same partition, `[applied] = false` rates rise, and CPU/network usage plus tail latency can spike sharply. Monitor:

- LWT success and failure counts by **command type** (`Confirm`, `Cancel`, `Update`).
- Optimistic locking conflict rates broken down by **domain cause** instead of only total errors.
- p95/p99 latency, timeouts, unavailable errors, retry counts, and hot partitions.
- Partition size, mutations/second on the same key, and read-table sync lag.

Reduce contention by defining clear state boundaries, avoiding bumping versions for unrelated updates when data can be separated cleanly, and partitioning write streams as needed. Never split an invariant requiring atomicity across multiple partitions just to raise throughput without redesigning the business rules.

## 8. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching all Cassandra errors as HTTP `409` | Timeouts/bugs get disguised as conflicts, misleading retries | Separate deterministic conflicts, infrastructure faults, and coding bugs |
| Using `@Version` while another service runs unconditional CQL | Can overwrite or bypass version checks | Require all writers to follow the same CAS/version protocol |
| Client fails to send the version it observed | Service loads latest version and saves, silently overwriting stale client intent | Require `expectedVersion` or HTTP `If-Match` |
| Treating LWT `false` as "booking does not exist" | Misreports cancelled state or version changes | Re-read and classify by domain rules |
| Manually incrementing version before `repository.save` with `@Version` | Version comparison breaks | Let the framework manage versions when using entity mapping |
| Infinite retries on conflict | Inflates LWT load and risks reversing business decisions | Stop/re-read/revalidate; bounded retry only when mergeable |
| TTL expiring `version` or `status` before other columns | Predicates lose meaning, leaving half-alive rows | Manage column lifetimes consistently; never let markers/versions vanish unexpectedly |
| Using a single `last_command_id` column as a permanent ledger | Later updates overwrite earlier command markers | Design an idempotency ledger with retention when history is needed |
| Changing DB state then immediately emailing/charging without deduplication | Retries duplicate external side effects | Use idempotency keys, outboxes, or reconciliation |

## 9. Testing Strategy

Integration tests should run against a Cassandra version matching your active driver/framework. Mocking `repository.save` to throw an exception tests the service branch, **but does not prove** real LWT handles concurrency accurately.

### 9.1. Mandatory Test Cases

1. **Two requests from the same snapshot:** both read `version = 7`; one confirms, one cancels; verify only one conditional mutation succeeds.
2. **Version conflict from stale client:** request carries `expectedVersion = 7` while DB is already at 8; return conflict before triggering side effects.
3. **Invalid state transition:** a `CANCELLED` booking cannot be confirmed even if the client retries with the newer version.
4. **Idempotency:** resending the *exact* `commandId` creates no extra effects; sending a different `commandId` follows domain rules.
5. **Non-existent row:** `UPDATE ... IF version = ...` must not act as an insert; classify missing rows per contract.
6. **Post-mutation timeout:** simulate unknown outcomes; verify external systems are not invoked twice and reconciliation works.
7. **Non-compliant writer:** verify via tests/integration checks that no other write path bypasses the version protocol.
8. **Multi-tenant isolation:** read/write keys always include the exact partition key; never return another tenant's state.
9. **Multi-replica/datacenter:** verify consistency, timeouts, and latency under realistic deployment topology.
10. **Operational observability:** metrics separate `[applied]=false`, `OptimisticLockingFailureException`, and infrastructure faults.

### 9.2. How to Verify Contention

In integration tests, seed a booking at `version = 7`, let two workers read **the same version** before releasing a synchronization latch, then execute two competing mutations. Assert that only one yields `applied=true` or one `save` succeeds, and the final state obeys the state machine. Run repeatedly to catch paths bypassing CAS. Avoid tests relying solely on `Thread.sleep`, which cannot guarantee two requests truly started from the same snapshot.

With `@Version`, verify that the active save method genuinely executes optimistic locking and that exceptions translate to the type caught by the service. With manual CQL, verify `[applied]` and that version increments by exactly one on success.

## 10. Pre-Production Checklist

- Document valid states and transitions as domain rules, including behavior on command replays.
- Identify condition fields (`status`, `version`, deadlines, permissions) and the source record by full partition key.
- Choose `@Version` for entity read-modify-save flows or LWT CQL when `IF` expresses invariants directly.
- Enforce a single concurrency control protocol across all writers; never casually mix versioned saves with unconditional updates.
- Pass `expectedVersion` from the client's snapshot whenever an operation risks overwriting stale user intent.
- Distinguish deterministic conflicts from timeout-induced indeterminate outcomes; retry only after re-checking business preconditions.
- Design idempotency with command IDs and reconciliation workflows for effects outside Cassandra.
- Pick consistency levels aligned with topology and business guarantees; monitor LWT contention, latency, and timeouts.
- Run concurrency tests against real Cassandra, covering conflict states and unstable network scenarios.

**Conclusion:** `@Version` and LWT detect that data changed before a conditional write was accepted. In Spring Data Cassandra, the service must still decide **whether a conflict can be merged, must be rejected, or represents an already completed command whose prior result should be returned**. Designing around business state, partition keys, idempotency, and consistency keeps those decisions sound despite concurrent writers and network faults.
