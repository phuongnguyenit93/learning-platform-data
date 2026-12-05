# Node Failures, Interrupted Connections, and Indeterminate Write Outcomes in Spring Data Cassandra

When an application using **Spring Data Cassandra** writes data to Apache Cassandra, a call to `repository.save(...)` or `CassandraTemplate.insert(...)` can end in a timeout or connection error. The hardest part is: **not receiving a success response does not mean Cassandra did not write the data**. The command may have already been processed by one or more replicas—even reaching the requested consistency level—while the response was lost on the way back.

This topic falls under **error handling** in distributed Cassandra systems. Handling it properly requires understanding the roles of nodes, the coordinator, consistency levels, Java Driver retry capabilities, and *idempotency* (re-executing without introducing extra business effects). The techniques below apply to Spring Data Cassandra via repositories, `CassandraTemplate`, direct CQL, and reactive streams.

## 1. Why Can a Write Have an Indeterminate Outcome?

A write query goes through these stages:

1. Spring Data Cassandra translates the entity/repository/template operation into CQL and sends it via the **DataStax/Apache Cassandra Java Driver**.
2. The Driver picks a node as the **coordinator** for the request; the coordinator routes the write to replicas owning the partition key.
3. Replicas process the write and send ACKs back to the coordinator.
4. The coordinator returns success once it gathers enough ACKs for the **consistency level (CL)**; the driver passes the result back to the application.

If the connection drops at step 4, the application may observe a timeout even though data was written to enough replicas. If a timeout occurs at step 3, some replicas may have already applied the write while the coordinator has not yet gathered enough ACKs. Therefore, separate two concepts:

- **Request response status:** succeeded, failed, or timed out.
- **Actual data state:** may already be written, propagating to replicas, or not written yet.

```mermaid
sequenceDiagram
    participant A as Spring Application
    participant D as Cassandra Java Driver
    participant C as Coordinator
    participant R1 as Replica 1
    participant R2 as Replica 2
    A->>D: Write with fixed requestId
    D->>C: INSERT (LOCAL_QUORUM)
    C->>R1: Write
    C->>R2: Write
    R1-->>C: ACK
    R2-->>C: ACK
    Note over C,D: Connection lost before response reaches driver
    C--xD: Success response lost
    D-->>A: Timeout / connection error
    Note over A,R2: App does not know outcome, even though 2 replicas ACKed
```

In this example where the local datacenter's replication factor (RF) is 3, `LOCAL_QUORUM` requires at least 2 ACKs. Reaching 2 ACKs and then losing the response is the classic **unknown write outcome** scenario (indeterminate write result from the caller's perspective).

## 2. Distinguishing Node Failures, Connection Drops, and Timeouts

| Scenario | What the Application/Driver Observes | What Can Be Concluded About the Write? |
|---|---|---|
| One replica goes down, yet enough replicas remain for CL | Request still succeeds, possibly with higher latency | Write is confirmed at the chosen CL; a dead node does not necessarily fail requests. |
| Insufficient live replicas when the coordinator evaluates CL | `UnavailableException`-style response | Coordinator could not meet CL at check time; do not generalize to other attempts. |
| Coordinator waits too long on replicas | `WriteTimeoutException` | Insufficient ACKs arrived on time; partial or full write effects may have occurred. |
| Some replicas return errors on write | `WriteFailureException` | Success criteria not met; some replicas may still have processed the write. |
| App loses connection to coordinator, coordinator dies, or driver times out | Connection errors, `AllNodesFailedException`, `DriverTimeoutException`, or Spring-translated errors | Cannot conclude from the exception alone that no write happened; request may have left the client. |
| Invalid CQL syntax, invalid data types, missing permissions | Specific auth/authorization/validation error | Fix the root cause; retrying the same CQL normally will not help. |

**Classify errors by the stage where they occur.** An `UnavailableException` due to insufficient replicas *before execution* differs from a timeout occurring *after sending the command*. In practice, however, an application-layer call may undergo multiple attempts inside the driver or network layer; thus, the final exception received does not always describe every prior attempt.

### A Failed Node Does Not Mean the Cluster Stops Serving

Cassandra distributes partitions by token, maintains replicas, and lets other nodes keep serving while enough replicas remain for CL. The Driver handles node state detection, connection management, request load balancing, and reconnection. The application should not instantiate a new `CqlSession` every time a node fails.

For example, with RF = 3 in a single datacenter:

| Write Consistency Level | ACKs Needed in Example | When One Replica Fails to Respond |
|---|---:|---|
| `LOCAL_ONE` | 1 | Can still succeed if one local replica ACKs. |
| `LOCAL_QUORUM` | 2 | Can still succeed if two local replicas ACK. |
| `ALL` | 3 | Cannot succeed if one replica fails to ACK. |

Higher CL usually demands more ACKs, raises replica availability requirements, and can increase latency. No CL makes a lost response from the coordinator proof that a write failed.

Across multiple datacenters, distinguish `QUORUM` from `LOCAL_QUORUM`: `LOCAL_QUORUM` computes quorum within the local datacenter; ensure the driver's **local datacenter** and keyspace replication strategy are configured properly. The quorum formula for odd or even RF is `floor(RF / 2) + 1`. When reading back a newly acknowledged write, a `LOCAL_QUORUM` write/read pair in the same datacenter typically provides replica-set overlap, though it does not by itself resolve concurrent write races or timestamp skew.

## 3. Write States to Represent at the Business Layer

Instead of collapsing every result into `SUCCESS` and `FAILED`, distinguish:

- **`CONFIRMED`:** successful ACK received at the chosen CL. This confirms Cassandra persistence, which does not automatically mean external systems finished processing.
- **`REJECTED`:** certain that the request cannot execute due to deterministic errors such as missing permissions, type violations, or invalid parameters. Use only when the cause is clear.
- **`UNKNOWN` / `UNCONFIRMED`:** the request may have been sent, yet the client did not receive a reliable acknowledgment. Requires reconciliation or safe retry.

Do not report business responses like "payment failed" or "order not created", and do not generate a brand-new order ID simply because `WriteTimeoutException` occurred. If the operation has side effects outside Cassandra (such as calling a payment gateway), an idempotency mechanism must cover that system as well.

An API can use a client-generated request key:

```http
PUT /api/commands/7d8dd43e-65a0-4fb1-8d6a-e9c1c7a67f60
Content-Type: application/json

{"customerId":"C128","action":"CREATE_ORDER","amount":150000}
```

When a write is unconfirmed, the API returns a transient error with the same `requestId` and clearly indicates an indeterminate state; the client may resubmit the **same requestId and same payload** per the retry policy. Only return `202 Accepted` if the system has a reliable mechanism to accept and track subsequent execution; a timeout alone does not prove acceptance.

## 4. Idempotency Is Central to Safe Retries

*Idempotent* means re-executing the same request leaves data and business state equivalent to executing it once. Evaluate **business side effects**, not merely whether the driver can resend CQL.

| Operation | On Re-execution | Can It Be Treated as Idempotent by Default? |
|---|---|---|
| Writing the same content to the same primary key with stably managed timestamp/TTL | Final state can match the first run | Usually yes, after checking concurrency, timestamp, and TTL. |
| `repository.save(entity)` generating a new UUID on each retry | Creates additional partitions/records | No. |
| Counter-style `UPDATE ... SET quantity = quantity + 1` | Each call increments again | No. |
| Write with TTL recalculated on each attempt | Retries shift expiration time | Not completely. |
| `INSERT ... IF NOT EXISTS` with immutable request ID and payload | Subsequent runs do not insert the same key; may return `[applied]=false` | Can prevent duplicate creation on **one record**, though existing payload must be verified. |
| Writing to Cassandra then calling a payment API | CQL may be safe, external API can still double-charge | Not yet; requires idempotency keys on the payment side too. |

Practical rules:

1. Generate `requestId` **once**, before the first attempt; every retry keeps the exact same key and payload.
2. If retries from multiple clients are allowed, store and compare `payload_hash` as well to detect identical IDs with differing content.
3. Choose a partition key that enables direct reconciliation lookups by key; avoid table scans to check outcomes.
4. Do not mark every CQL statement idempotent. `setIdempotent(true)` is a promise from the application to the driver—it does not make an unsafe operation safe.

## 5. Spring Data Cassandra Example: Writing and Reconciling by Request ID

Suppose a system receives order creation commands and must prevent duplicates on resubmission. Each command has a fixed `request_id`. A lookup table by request can be:

```sql
CREATE TABLE command_by_id (
    request_id uuid PRIMARY KEY,
    payload_hash text,
    state text
);
```

This design supports exact lookups `WHERE request_id = ?`. In production, retain deduplication records at least as long as the system/client may still retry, weighing storage capacity without losing request history before the reconciliation window closes.

### 5.1. Plain Entities/Repositories Do Not Guarantee Deduplication

Spring Data Cassandra can map the table using `@Table`, `@PrimaryKey`, and `@Column`, then access it via `CassandraRepository<CommandRecord, UUID>` or `CassandraTemplate`. However:

```java
// Illustrating the standard write path:
repository.save(record);
// Or:
cassandraTemplate.insert(record);
```

Calling `save` repeatedly with the same key normally acts as an upsert; it **does not perform conditional comparison by default** and does not verify that two requests sharing a key have identical payloads. If you need "accept only the first request", use a conditional operation such as CQL `IF NOT EXISTS` (lightweight transaction, LWT) or an equivalent idempotency mechanism.

### 5.2. Conditional Writes with LWT and the Driver in a Spring App

Example using Spring-managed `CqlSession` and prepared statements to express CL, request key, and outcome when a record already exists:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Service;

@Service
public class CommandClaimService {
    public enum ClaimResult {
        CREATED, ALREADY_EXISTS, CONFLICT, NEEDS_RECONCILIATION
    }

    private final CqlSession session;
    private final PreparedStatement claim;
    private final PreparedStatement find;

    public CommandClaimService(CqlSession session) {
        this.session = session;
        this.claim = session.prepare(
            "INSERT INTO command_by_id (request_id, payload_hash, state) " +
            "VALUES (?, ?, ?) IF NOT EXISTS");
        this.find = session.prepare(
            "SELECT payload_hash, state FROM command_by_id WHERE request_id = ?");
    }

    public ClaimResult claim(UUID requestId, String payloadHash) {
        BoundStatement command = claim.bind(requestId, payloadHash, "RECEIVED")
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
            .setIdempotent(true); // Safe only because ID and payload are fixed.

        // May throw exceptions: caller must classify and reconcile.
        Row result = session.execute(command).one();
        if (result == null) {
            return ClaimResult.NEEDS_RECONCILIATION;
        }
        if (result.getBoolean("[applied]")) {
            return ClaimResult.CREATED;
        }

        Row existing = session.execute(
            find.bind(requestId)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        ).one();

        if (existing == null) {
            return ClaimResult.NEEDS_RECONCILIATION;
        }
        return payloadHash.equals(existing.getString("payload_hash"))
            ? ClaimResult.ALREADY_EXISTS
            : ClaimResult.CONFLICT;
    }
}
```

Here, `[applied]=false` means the `IF NOT EXISTS` condition did not apply because the row already exists; it **is not a connection error**. Compare `payload_hash`: the same request ID with different content must be handled as a conflict, not silently treated as success. A `CREATED` result only confirms the **command record**; downstream steps like order creation or sending notifications require their own handling, such as a state machine or idempotent consumer.

LWT provides linearizable condition checking for the targeted record/partition, with higher coordination overhead than regular writes. `LOCAL_SERIAL` and `LOCAL_QUORUM` in the example must align with the system's replication strategy and multi-datacenter requirements. LWT **is not a general-purpose transaction** spanning multiple partitions, multiple tables, or external systems.

**Key point:** even an LWT can time out after being accepted. If `session.execute(command)` throws a lost-response exception, the caller must report `UNKNOWN`, run a reconciliation read, and/or retry **the exact statement with the old requestId**. Marking `setIdempotent(true)` only allows certain retry/speculative execution policies to consider retrying the operation; the driver still follows its retry policy and error rules and does not guarantee automatic retries in every case.

### 5.3. Post-Timeout Reconciliation Workflow

A service/API workflow can follow this cycle:

```mermaid
flowchart TD
    A[Receive fixed requestId and payload] --> B[Write / IF NOT EXISTS]
    B --> C{Confirmation received?}
    C -->|Applied| D[Confirm request accepted]
    C -->|Row already exists| E[Read by requestId]
    C -->|Timeout or lost connection| F[UNKNOWN state]
    F --> G[Reconciliation read when cluster ready]
    G --> H{Row found?}
    H -->|Yes| I[Compare payload_hash and state]
    H -->|No or read error| J[Keep UNKNOWN; controlled retry with same requestId]
    J --> B
    E --> I
    I --> K{Hash matches?}
    K -->|Yes| D
    K -->|No| L[CONFLICT: do not overwrite]
```

In a distributed model, a read missing the record **immediately after a timeout** does not necessarily prove the prior attempt cannot still be processed or propagated. Therefore, the "not found" branch should lead to a bounded idempotent retry or later reconciliation rather than generating a new request ID.

## 6. Retries: When to Proceed and When to Stop?

The Driver includes request distribution, node management, and retry policies. Spring Data translates many driver errors into the `DataAccessException` hierarchy; exact exception details should be checked against your driver/Spring Data versions. Avoid blanket retries on every `DataAccessException` or every HTTP 5xx.

| Error / Characteristic | Handling Approach |
|---|---|
| Transient connection drop, coordinator node unavailable | Let the driver reroute; retry with backoff/jitter once the operation is proven idempotent. |
| `WriteTimeoutException` or driver timeout on a write | `UNKNOWN` state; retry only with a key and proper idempotency semantics; otherwise prioritize reconciliation. |
| `UnavailableException` due to insufficient replicas | Inspect replica status/CL; bounded retry after cluster health improves, avoiding continuous hammering. |
| CQL syntax error, permissions, schema mapping | Fix configuration or code; retrying verbatim is usually futile. |
| LWT row already exists (`[applied]=false`) | Read/compare existing data; do not treat as an error for infinite retries. |
| Counter increment, issuing financial transactions, or external API calls lacking idempotency | Do not auto-retry when outcome is uncertain; implement a business reconciliation workflow. |

A healthy retry policy includes attempt limits, **exponential backoff and jitter**, an overall request timeout, and concurrency limits. When many clients retry simultaneously against an overloaded cluster, a retry storm can worsen the outage. When serving a synchronous API, total retry duration must fit within the caller's timeout budget; when time runs out, return an indeterminate state and transition to reconciliation.

**Do not use speculative execution for writes with side effects unless idempotency is proven.** Speculative execution can fire multiple parallel attempts to cut tail latency; if concurrent attempts run a non-idempotent task, business side effects can be duplicated.

### Reactive Cassandra: Timeouts and Subscription Cancellation

With `ReactiveCassandraTemplate`/`ReactiveCassandraRepository`, `timeout(...)` or client cancellation only indicates the caller stopped waiting. It **does not guarantee the CQL request was canceled at the replicas**. Reactor's `retryWhen(...)` must filter exception types and apply only to idempotent flows; preserve the exact same request ID across all subscribe/retry attempts.

## 7. Configuration, Consistency, and Operational Notes

### Connections and Datacenter Selection

- Use a single application-lifecycle-managed `CqlSession` so the driver reuses connection pools, node metadata, and routing policies.
- Properly configure contact points, local datacenter, TLS, authentication, and environment timeouts. Contact points bootstrap cluster discovery; they are not the fixed list of all nodes the driver will ever connect to directly.
- Monitor replica health, latency, in-flight requests, timeouts, retries, connection errors, and queue depth. Alert on trends rather than isolated timeouts.
- Control traffic as nodes recover. Raising retries across the board or lowering CL wholesale "to clear errors" can alter the application's consistency guarantees.

### Avoid Confusing Eventual Consistency with Workflow Correctness

Cassandra provides mechanisms like hinted handoff and repair to help replicas converge, but those mechanisms do not replace application-level write confirmation or idempotency design. A write confirmed at `LOCAL_ONE` does not carry the same guarantee as `LOCAL_QUORUM`. Normal `BATCH` statements also do not turn a workflow spanning multiple partitions and external APIs into an atomic, fully rollable transaction.

If the system needs **read-after-write** to verify an outcome, query by primary key with an appropriate CL and check values/hashes/state. With multiple concurrent writers updating the same row, account for timestamp-based conflict resolution (last-write-wins), clock skew risks, LWT, or business versioning rules. Higher CL alone does not prevent lost updates.

### Deliberate Fault-Injection Testing

To verify the application behaves properly in practice, test in a multi-node environment with controlled network faults:

1. Stop one replica when RF = 3 and write at `LOCAL_QUORUM`: requests can still succeed while the remaining two replicas ACK.
2. Drop the connection after a request is sent but before the app receives the response: the API must return `UNKNOWN` or an equivalent signal without creating a new request ID.
3. Resubmit the same `requestId` and same payload: only one command record exists; side effects are not duplicated.
4. Submit the same `requestId` with a different payload: the system detects `CONFLICT`.
5. Push replica latency past timeout, then recover: the reconciliation workflow must find and identify the record even when the initial attempt got no client ACK.
6. Test with a **non-idempotent** operation to ensure retry configuration does not accidentally duplicate effects.

## 8. Common Mistakes

**"An exception means Cassandra rolled back."** Cassandra does not provide general-purpose rollback for writes that have reached replicas. Timeouts and connection drops can leave persisted writes even though the caller received no ACK.

**"Just turn on retries and errors go away."** Retries do not create idempotency. Generating a new request ID, incrementing counters, or calling external APIs again can multiply data or charges.

**"`repository.save` is always idempotent."** `save` is convenient for persisting entities, yet idempotency still depends on key generation, concurrent writers, values, TTL, timestamps, and side effects.

**"If an immediate read after a timeout sees nothing, the previous write definitely failed."** Read outcomes depend on timing, CL, replicas, and in-progress writes. For indeterminate outcomes, retain the same key for safe retries/reconciliation.

**"LWT solves every transaction."** `IF NOT EXISTS` helps claim a unique request at a single key, yet does not automatically provide exactly-once semantics across multi-step workflows or external actions.

## 9. Checklist When Designing a Reliable Write API

- Is there a **stable request ID** and a clear retention policy for idempotency keys?
- Does the primary key allow direct reconciliation lookups rather than table scans?
- Are `CONFIRMED`, `REJECTED`, and `UNKNOWN` clearly distinguished in APIs, logs, and tracing?
- Has every place enabling retries, `setIdempotent(true)`, or `retryWhen` been evaluated for true idempotency?
- Do consistency level and local datacenter match RF, latency, and read-after-write requirements?
- Are retry limits, backoff/jitter, total timeouts, and retry-storm monitoring in place?
- On timeout, does the caller know to **preserve the same request ID** for retries or status lookups?
- Have post-write lost responses, node failures, duplicate requests, and payload conflicts been tested?

**Takeaway:** With Apache Cassandra, node and connection failures are normal operating conditions in a distributed system. What makes a Spring Data Cassandra application reliable is knowing when a write is confirmed, when it is indeterminate, and designing retries and reconciliation so repeated submissions preserve exact business outcomes.
