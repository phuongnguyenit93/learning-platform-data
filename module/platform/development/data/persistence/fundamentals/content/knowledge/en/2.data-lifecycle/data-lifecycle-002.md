# Determining When Data Needs to Exist Outside the Process

> **Chapter:** Data Lifecycle  
> **Module:** `DATA_PERSISTENCE_FUNDAMENTALS` — designing durable data storage for Java applications, from data modeling and schemas to queries, transactions, isolation, concurrency control, schema evolution, security, backups, and performance.

Not every value created in an application needs to be written to a database. A local variable in a calculation can disappear when a method returns; search results can be recomputed; an in-progress shopping cart may need to be restored after the user closes the browser; while a system-confirmed order must survive a JVM restart. The deciding factor is **when losing state would violate a system promise or disrupt a process that cannot be accurately recovered**.

This lesson focuses on the *when to persist* decision in the data lifecycle. Technology choices such as SQL tables, indexes, object storage, queues, and caches only make sense once you determine which data can be lost, which data must survive, and which failures must be tolerated.

After this lesson, learners can:

- Classify data by lifecycle and reconstructibility, rather than defaulting to saving everything.
- Distinguish JVM in-memory state, data residing in another process, committed data, and data protected by backups.
- Identify mandatory write points before returning an `accepted` or `completed` response.
- Design a Java processing flow with transactions, idempotency keys, and an outbox to resume after failures.
- Account for restarts, crashes, machine failures, connection drops, concurrency, and data retention periods when deciding on persistence.

## 1. What Lifecycles Does Data Go Through?

A value can pass through the following states:

```mermaid
flowchart LR
    A["Input data"] --> B["Processing in JVM"]
    B --> C{"Keep after processing finishes?"}
    C -- "No; recomputable" --> D["End lifecycle / discard"]
    C -- "Yes" --> E["Persist to appropriate system"]
    E --> F["Re-read / update / share"]
    F --> G{"Usage and retention obligations ended?"}
    G -- "No" --> F
    G -- "Yes" --> H["Expire / delete / archive per policy"]
```

This is a conceptual model; it does not mean all data follows a single path. A business record may exist for years; an in-progress form entry may be saved for a few hours; and cached data can be regenerated at any time.

| State Category | Examples | Safe to Lose After JVM Restart? | Initial Decision |
| --- | --- | --- | --- |
| Temporary within one operation | Intermediate variables, sorted lists inside a single request | Usually yes | Keep in memory; avoid pointless writes |
| Recomputable | Aggregated results from persisted source records | Yes, if recomputation cost is acceptable | Recompute or cache with expiration |
| Session state | Current form step, shopping cart session | Depends on promised UX | Consider client-side or shared store with TTL |
| Accepted intent | Processing request, pending order, background job | No, if the API already acknowledged acceptance | Persist the request before sending acknowledgment |
| Official business state | Completed transaction, balance, payment status | No | Persist transactionally with data invariants |
| Audit trail | Who changed permissions, approval outcomes, mandatory processing history | No within the regulated retention period | Store with access controls and retention policy |

Two systems can make different choices for the same data. For example, search filters may be temporary state in a news app, yet become persisted configuration once a user clicks "Save search." **Business requirements determine the lifecycle, not the Java data type.**

## 2. "Out-of-Process" Does Not Mean "Durable"

In a Java application, `static` variables, singleton fields, `ConcurrentHashMap` instances, and in-heap caches all belong to the JVM process. When the process is killed, crashes, or is redeployed, these values do not survive on their own. Moving state to another process enables sharing, but does not by itself guarantee durability.

Distinguish four levels:

1. **In-process memory:** very fast, usually lost when the JVM terminates. Shared data across multiple instances also does not synchronize automatically.
2. **Out-of-process but volatile:** data resides in a cache or separate RAM service. A JVM restart can still access it *if that service remains up*, but a restart or failure of that service itself can lose data depending on configuration.
3. **Acknowledged by a storage system:** a database, object storage, or log/broker confirms the write under specific durability guarantees. You must read the product's guarantees regarding logs, flushes, replication, quorum, and tolerable failure modes.
4. **Recoverable after major incidents:** critical data also requires replicas, backups, point-in-time recovery, and tested restore procedures; a single commit does not replace these measures.

| Where State Lives | Survives JVM Restart? | Survives Machine/Zone Failure? | Notes |
| --- | --- | --- | --- |
| JVM Heap | No | No | Use for computation and temporary data |
| File on local disk | Possibly | Usually not if disk/host is lost | Containers and ephemeral volumes may be wiped on redeploy |
| Redis or shared cache | Usually if cache stays running | Depends on persistence/replication and config | Set TTL; do not assume it is a durable source of truth |
| Relational database | Per DBMS commit guarantees/config | Depends on HA, replication, and backups | Suited for invariants, transactions, and queries |
| Object storage | Per service acknowledgment and guarantees | Per storage class and replication scope | Suited for files and large objects; coordinate metadata |
| Message broker | Per message write and retention config | Depends on replication, acknowledgment, and retention | Suited for message transport/replay; does not automatically replace business databases |

For example: putting a shopping cart in Redis lets the cart survive a Java pod replacement, but only satisfies "recover after losing Redis" if Redis persistence is properly configured and verified. Conversely, writing a file to a container's ephemeral filesystem, though "out of the heap," can still be lost during a single redeploy.

Ask the right question: **which failures must it survive?** An application restart, a cache service restart, loss of a storage host, an infrastructure zone outage, and accidental data deletion are distinct scenarios.

## 3. Deciding When to Persist Using a Data-Loss Contract

Before choosing a technology, answer five questions for each kind of state:

1. **Who needs the value after the current operation finishes?** The same request, the next request, another worker, or a user returning tomorrow?
2. **Can it be accurately recomputed?** Are all persisted source inputs and deterministic logic available, or must original inputs that cannot be recalculated be preserved?
3. **If the process dies right now, what is the maximum acceptable loss?** Losing an intermediate calculation differs from losing an order already reported as "successfully accepted."
4. **What has the system promised externally?** "Editing," "request received," "processing," and "completed" represent different commitments.
5. **How long must it be kept, who can read it, and when must it be deleted?** Durability and retention duration are two independent decisions.

A practical decision tree:

```mermaid
flowchart TD
    A["State just created/modified"] --> B{"Is losing it if JVM dies acceptable?"}
    B -- "Yes" --> C{"Recomputable at reasonable cost?"}
    C -- "Yes" --> D["Keep temporary / cache; recompute when needed"]
    C -- "No" --> E["Re-examine acceptable loss level and UX"]
    B -- "No" --> F{"Already/about to confirm a commitment?"}
    E --> F
    F -- "Yes" --> G["Write and confirm per durability guarantee before responding"]
    F -- "No" --> H["Choose checkpoint/autosave per acceptable loss window"]
    G --> I["Design retry, recovery, and retention"]
    H --> I
```

**RPO (Recovery Point Objective)** is the maximum amount of data, measured in time, that can be lost during an incident within the chosen scope. If "accepted requests must never be lost," the intake operation must have matching guarantees before responding; nightly backups are insufficient for near-current recovery needs. **RTO (Recovery Time Objective)** is the maximum acceptable time to restore the service or data to operation. RPO answers *how much is lost*, while RTO answers *how long recovery takes*. Both must be grounded in specific failure modes rather than equating "written to DB" with zero RPO across every disaster.

Some rules for identifying persistence milestones:

- **Before responding "accepted":** persist at least the request and a stable identifier so processing can continue after a restart.
- **Before causing hard-to-reverse side effects:** persist state or intent that can be reconciled and safely retried. For instance, initiating a payment requires a consistent transaction ID and a mechanism to query the provider's outcome.
- **Before discarding non-recomputable source data:** finish storing/verifying or keep an independent copy before deleting the original source.
- **At checkpoints during long-running work:** save progress at intervals aligned with acceptable rework; a checkpoint must contain enough information to resume cleanly.
- **Per policy when information loses value:** delete, anonymize, or archive according to retention; avoid turning all temporary data into indefinitely retained data.

## 4. Scenario: User Submits a Processing Request

Suppose a user submits a request to generate a report. The system uses a background worker because it cannot finish generating the report within a single HTTP request. We can model the lifecycle:

```mermaid
stateDiagram-v2
    [*] --> EDITING: Editing request
    EDITING --> ACCEPTED: Submitted and transaction committed
    ACCEPTED --> RUNNING: Worker picks up processing
    RUNNING --> COMPLETED: Save result
    RUNNING --> FAILED: Record terminal failure
    RUNNING --> ACCEPTED: Controlled retry
    COMPLETED --> [*]: Retention period expired
    FAILED --> [*]: Retention period expired
```

These states represent different contracts:

| Milestone | What Is the System Allowed to Say? | Must It Exist Outside the Process? |
| --- | --- | --- |
| User filling out form | "Unsubmitted changes" | Depends on draft/autosave feature |
| Server validating request | "Validating" | Not necessarily; can reject without saving |
| Request committed | "Accepted; request ID X" | Yes: ID, owner, required parameters, initial status |
| Worker starts | "Processing" | Should have status or mechanism to track progress and lease |
| Worker finishes | "Completed" | Yes: result or result retrieval location, completion status |
| Retention expires | "No longer available" | Perform controlled retention/deletion |

A common implementation mistake is pushing the request into an in-JVM `BlockingQueue` and returning HTTP `202 Accepted`. If the pod dies right after returning the response, the request was **acknowledged to the client** yet no record exists for workers or a new instance to continue processing. `202` only expresses an HTTP status; it does not make an in-memory queue durable.

A safer flow for background requests:

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as Java API
    participant DB as Database
    participant Worker as Background worker
    Client->>API: POST /reports (requestId, parameters)
    API->>API: Authenticate, validate input/permissions
    API->>DB: BEGIN; INSERT request + outbox event
    API->>DB: COMMIT
    DB-->>API: Commit confirmed
    API-->>Client: 202 Accepted + requestId
    Worker->>DB: Read unprocessed request/outbox
    Worker->>DB: Conditional update: ACCEPTED -> RUNNING
    Worker->>Worker: Generate report, store result
    Worker->>DB: Write COMPLETED + result location
    Client->>API: GET /reports/{requestId}
    API->>DB: Read persisted status
    DB-->>API: Current status
    API-->>Client: Status / result link
```

In the diagram, "Write `COMPLETED`" is the finalization step. The result may be a blob in object storage with metadata in the database; in that case, ensure the written object is accessible before publishing the completed status.

The critical point lies **between commit and the 202 response**. The server must only acknowledge a durable request after receiving the corresponding commitment from the storage system. Sending the response before commit leaves a window for request loss. If the commit succeeds but the response is lost, the client must resend with the same request ID to look up the existing outcome.

### Illustrative Schema (PostgreSQL)

```sql
CREATE TABLE report_request (
    request_id UUID PRIMARY KEY,
    owner_id BIGINT NOT NULL,
    parameters_json JSONB NOT NULL,
    parameters_hash CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('ACCEPTED', 'RUNNING', 'COMPLETED', 'FAILED')),
    result_uri TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES report_request(request_id),
    event_type VARCHAR(80) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    delivered_at TIMESTAMPTZ
);
```

`report_request` holds the data needed to continue processing. `outbox_event` records the intent to notify the worker/broker **in the same transaction**, avoiding the situation where the request is saved but the application crashes before emitting the event. A worker can read the table directly or a relay process can publish outbox entries to a broker; when replayed, consumers must tolerate duplicate messages. `request_id` serves as the idempotency key: callers keep the same ID across all retries of the same operation.

`parameters_hash` can be computed using a defined payload canonicalization method so that when an ID is reused, the system verifies it represents the same request. Do not rely on the hash alone if business rules also require comparing the payload content and owner identity; the hash must be verified alongside the original data and access context.

### Java JDBC: Acknowledge Only After the Transaction Commits

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class ReportRequestService {
    private final DataSource dataSource;

    public ReportRequestService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    // Parameters and ownerId must be validated/authenticated by the caller.
    public UUID accept(UUID requestId, long ownerId,
                       String canonicalParametersJson,
                       String parametersHash) throws SQLException {
        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(canonicalParametersJson, "parameters");
        Objects.requireNonNull(parametersHash, "parametersHash");
        if (ownerId <= 0 || !parametersHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid request");
        }

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);
            try {
                String insertRequest =
                    "INSERT INTO report_request " +
                    "(request_id, owner_id, parameters_json, parameters_hash, status) " +
                    "VALUES (?, ?, CAST(? AS JSONB), ?, 'ACCEPTED')";
                try (PreparedStatement stmt =
                         conn.prepareStatement(insertRequest)) {
                    stmt.setObject(1, requestId);
                    stmt.setLong(2, ownerId);
                    stmt.setString(3, canonicalParametersJson);
                    stmt.setString(4, parametersHash);
                    stmt.executeUpdate();
                }

                String insertOutbox =
                    "INSERT INTO outbox_event " +
                    "(event_id, request_id, event_type) VALUES (?, ?, ?)";
                try (PreparedStatement stmt =
                         conn.prepareStatement(insertOutbox)) {
                    stmt.setObject(1, UUID.randomUUID());
                    stmt.setObject(2, requestId);
                    stmt.setString(3, "REPORT_REQUESTED");
                    stmt.executeUpdate();
                }

                conn.commit();
                return requestId; // The controller can now return 202.
            } catch (SQLException | RuntimeException failure) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

In this example, `DataSource` can connect to a connection pool; `try-with-resources` returns the connection when the method exits. Both the request write and the outbox write run on a single connection with `autoCommit=false`. If the outbox insert fails, the request record rolls back as well. If `commit()` returns successfully, the controller has grounds to acknowledge `202 Accepted` under the database's durability guarantees.

This example only shows the first-time write path. **A production application must add a duplicate-request flow:** when `request_id` already exists, roll back the failed transaction, look up the existing record, verify `owner_id` and payload compatibility, and return the existing status; if incompatible, return a conflict error. Do not generate a new request ID on retry. If the connection drops **right at commit**, do not automatically assume rollback; the commit outcome may be unknown and must be queried by request ID once connectivity returns.

Workers also must not rely on an in-RAM queue as their sole source of truth. When multiple workers compete for tasks, claim tasks via conditional status updates, locks/leases, or broker work-distribution mechanisms. A worker can die after generating the result but before marking `COMPLETED`, so result generation must be idempotent or able to recognize an already produced result. For long-running work, use checkpoints and lease timeouts to resume when a worker dies.

## 5. Distinguishing Four Moments Commonly Lumped Together

An application can pass through these milestones:

```text
t0: Java object mutated
t1: INSERT/UPDATE executed, still inside transaction
t2: COMMIT confirmed by DB
t3: HTTP response reached client
t4: Replica/cache/backup updated via their own mechanisms
```

- **t0 is not t2:** mutating a POJO or JPA entity only changes memory/the persistence context; the ORM might not have executed `flush` SQL yet.
- **t1 is not t2:** `flush` or `executeUpdate()` completing does not mean the transaction has committed. If a subsequent operation fails, a rollback can still discard the changes.
- **t2 is not t3:** the DB may have committed while the HTTP connection drops, so the client never receives the result; idempotency prevents executing the operation twice.
- **t2 is not t4:** asynchronous replicas, caches, and backups may lag; reads elsewhere might not see the record immediately after commit.

The durability strength of t2 depends on the DBMS and its configuration. For example, transaction logs, disk flush policies, and replica acknowledgment rules affect which failures a commit survives. Read the documentation and test failover on the real service; do not assume an ACK guarantees data survives every infrastructure failure.

**API implications:** distinguish `202 Accepted` (recorded for processing), `200/201` when the relevant business operation has actually completed, and errors/timeouts when the outcome is unknown. When exposing eventually consistent state, read endpoints may need to read from the primary or support status lookup by ID rather than promising the latest state through every cache.

## 6. Do Not Always Persist Immediately: Cost, Loss Windows, and Checkpoints

Durable writes have a cost: I/O, network, log synchronization, transactions, storage, monitoring, and operations. Writing every keystroke can increase latency, write volume, and the amount of personal data to manage. Conversely, delaying saves too long increases the risk of losing user work.

| Case | Acceptable Data-Loss Window | Appropriate Strategy |
| --- | --- | --- |
| Progress bar animation, intermediate variables | Complete loss | Keep in memory only |
| Recomputable query results | Lose cache, re-read source | Cache with TTL/invalidation; keep source data durable |
| Draft being typed | A few seconds, per UX promise | Debounce/periodic autosave and "unsaved" indicator |
| Request acknowledged as accepted | Zero loss within promised failure scope | Commit transaction before response; provide lookup ID |
| Multi-hour batch job | Can recompute a short segment | Checkpoint per unit of work, marking completed chunks |
| Policy-mandated audit logs | Committed events must not be missed | Persist durably, restrict modification permissions, apply retention |

For example, consider a job processing 1 million rows: if it writes a checkpoint every 10,000 rows, a restart may require recomputing at most roughly 10,000 rows—**only if** processing is replayable and checkpoints are recorded in the proper order. To resume safely, a checkpoint must capture the read position, source data version, output state, and duplicate-write prevention. Saving just a number "processed 500,000" without knowing which records committed can still drop or duplicate data.

When data cannot be recomputed (such as a user-uploaded image), store the object in an appropriate store and provide verification/lookup before reporting upload success. If metadata and the file live in two different storage systems, you cannot assume a single SQL transaction spans both. One strategy is uploading the file first, creating the authoritative metadata after confirming the object, and periodically cleaning up orphaned objects; or managing `UPLOADING` / `READY` states with a reconciliation step.

## 7. Process Boundaries, Multiple Instances, and Concurrency Control

A Java application running multiple replicas on Kubernetes or separate servers does not share a single heap. If instance A keeps business state in a `HashMap`, the next request load-balanced to instance B will not see it. Sticky sessions may mask the symptom temporarily, but they do not make state survive after A dies.

Options include:

- **Stateless service:** carry sufficient data in the request or signed tokens, reading the shared source of truth when needed. Only include data in tokens appropriate for privacy and revocation requirements.
- **Shared session/cache:** keep short-lived session information outside the JVM, with explicit TTL and data-loss policies.
- **Durable data store:** persist business state meant to be reused and manage transactions/concurrency independently of the request-handling pod.

When multiple processes update the same state, simply storing it "outside the JVM" is not enough. You need concurrency control via `UNIQUE` constraints, conditional updates, optimistic locking with a `version` column, row locks, or appropriate isolation. For example:

```sql
UPDATE report_request
SET status = 'RUNNING',
    updated_at = CURRENT_TIMESTAMP
WHERE request_id = ?
  AND status = 'ACCEPTED';
```

A worker must only consider the task claimed when `executeUpdate()` returns **1 row**. This atomic statement prevents two workers from transitioning the same request from `ACCEPTED` to `RUNNING`. However, if a worker dies while in `RUNNING`, lease/timeout and recovery logic are still needed; this `UPDATE` alone does not make a worker system fault-tolerant.

For data spanning multiple records, pick transaction boundaries matching the business unit of work. Do not hold a database transaction open while calling external systems or waiting on long processing; instead, persist intermediate state and let workers continue via short, safely retryable transactions.

## 8. How Long Must Data Exist and How Can It Be Recovered?

Persisting durably does not mean keeping forever. A complete persistence decision must define **when data starts existing**, **durability during its lifetime**, and **when its lifecycle ends**.

Example lifecycle of a report generation request:

1. **ACCEPTED:** retain parameters and identifier so processing can be retried.
2. **RUNNING:** retain state and checkpoints useful for recovery.
3. **COMPLETED:** retain the result or object link for the duration published to users.
4. **EXPIRED:** revoke links, clean up objects, and delete or minimize details when retention expires.

When designing retention, account for backups, logs, temp files, caches, data exported to analytics, and operator access rights. Personal data should be retained only as needed; deleting from a primary table does not automatically delete from every backup or replica right away. Policies must clearly state retention durations, deletion mechanisms, and justified exceptions.

For "must recover after an incident" requirements, define:

- **Failure modes:** JVM loss, single-node loss, disk failure, full-zone outage, accidental deletion, faulty migration deployment.
- **RPO/RTO:** maximum acceptable data loss and maximum recovery time for each failure mode.
- **Actual recoverability:** replication, backups, point-in-time recovery, restore drills, and post-recovery data reconciliation.
- **Reprocessability:** request IDs, event logs, checkpoints, and idempotent operations to re-run without duplicating side effects.

Replication serves availability and read scaling, not a substitute for backups: an accidental deletion can replicate to every replica. Backups likewise do not make a `202 Accepted` request durable if recent data loss still exceeds the system's contract.

## 9. Common Design Mistakes

| Wrong Choice or False Assumption | Problem When Failure Occurs | Fix |
| --- | --- | --- |
| Returning `202` right after pushing to a JVM queue | Pod death loses accepted tasks | Commit the request to a durable store or use a durable broker with proper acknowledgment before accepting |
| Holding critical data in a `static Map` | Restarts and multiple instances do not share state | Move the source of truth to storage with appropriate consistency and durability |
| Assuming Redis is always a durable database | Data loss on Redis restart/failover depending on config | Define exact acceptable loss, configure persistence, or maintain another source of truth |
| Treating `flush()` as commit | May report "success" and then roll back | Only confirm commitments after the transaction completes |
| Retrying requests with a new ID after timeout | Can create duplicate orders or double payments | Stable idempotency key and result lookup |
| Writing DB then sending to broker as two independent operations | Crash in between drops events | Transactional outbox and duplicate-tolerant consumers |
| Saving only the row count processed by a job | Resuming can skip or double-write rows | Checkpoints with explicit source, position, and commit state |
| Keeping all temporary data indefinitely | Higher cost and increased data exposure risk | TTL, retention classification, deletion/anonymization |
| Treating replicas and backups as equivalent | Cannot undo replicated accidental deletions | Independent backups, PITR, and recovery drills |

## 10. Design Exercises and Self-Checks

For a user-facing Java application, analyze each scenario:

**Scenario A — Product search.** A user enters a filter, and the API returns 50 results computed from the persisted products table. Decide whether the filter and result list must survive a restart. If the user clicks "Save search," how does the answer change? Hint: distinguish recomputable results from an explicitly saved user configuration.

**Scenario B — Submitting a data export request.** The API accepts parameters and returns `202` with an ID; a worker takes ~20 minutes. Draw the order from validation, writing the request, commit, returning `202`, running the worker, storing the output object, and updating status. Mark which milestones must be persisted before responding and which need retry mechanisms.

**Scenario C — Connection drop during commit.** Java sends `COMMIT`, but the network connection closes before receiving the result. Can you infer the transaction rolled back? If the client retries, what information must the server use to identify it as the old request? Hint: the outcome may be unknown; look up by stable ID and verify payload.

**Scenario D — Concurrent updates.** Two workers read the same `ACCEPTED` job and both try to process it. What does an `UPDATE ... WHERE status = 'ACCEPTED'` with an affected-row check solve, and what does it fail to solve if a worker claims the job and is then killed?

**Scenario E — Data deletion.** A report expires after 30 days, yet object storage, caches, and backups still hold copies. Identify the real end of the lifecycle and a deletion verification method aligned with data policy.

A solid design must answer four questions in order: **can this state be lost; across which failures; what has the system promised; and has enough been persisted/recovered to keep that promise?**

## 11. Pre-Production Checklist

- [ ] Classify every piece of state as temporary, recomputable, session-scoped, or mandatory durable business data.
- [ ] Specify the exact failure modes to survive and corresponding RPO/RTO, rather than just writing "needs DB persistence."
- [ ] Identify commit/ack milestones before returning `accepted` or `completed` responses.
- [ ] Provide stable identifiers and idempotency mechanisms for operations that clients or workers may retry.
- [ ] Persist changes requiring atomicity within the same transaction; use an outbox or equivalent when coordinating with external systems.
- [ ] Design retries, checkpoints, leases, and reconciliation for mid-operation process crashes.
- [ ] Control multi-instance execution, transaction isolation, locking, versioning, and update conflicts.
- [ ] Define retention periods, access controls, encryption, data deletion, and restore capability.
- [ ] Test by intentionally killing processes **before commit, after commit before response, mid-worker execution, and after writing the result**.

There is no single "standard moment to persist" for all data. The right persistence milestone is the point where losing state begins to cause greater loss than the system permits or breaks a commitment already made. Knowing this boundary helps Java developers choose appropriate transaction boundaries and storage technologies, reduce unnecessary writes, and build applications that can recover and continue serving after failures.
