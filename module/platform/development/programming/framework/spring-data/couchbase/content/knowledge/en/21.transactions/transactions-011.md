# Timeouts, Conflicts, and Ambiguous Commit Outcomes

In the **Transactions** chapter of **SPRING_DATA_COUCHBASE**, updating multiple documents in a single commit unit is necessary, yet **not sufficient for a service to operate safely**. Under real production load, three categories of situations are often confused:

- **Timeouts / expiration:** a KV operation, query, transaction, or HTTP request exceeded its time limit.
- **Conflicts:** multiple requests/transactions modify data concurrently, leading to CAS conflicts, transaction conflicts, attempt retries, or aborts.
- **Ambiguous commit outcomes:** the application did not receive the final confirmation and therefore **cannot conclude** whether the transaction committed or rolled back.

For example, HTTP returning `504 Gateway Timeout` does not prove Couchbase failed to persist data. If a transfer request committed yet its response dropped, a client retrying without an **idempotency key** transfers points a second time. Conversely, on a conflict, endlessly retrying an entity carrying a stale CAS or ignoring retry limits adds load without resolving business rules.

This lesson explains how to design Couchbase transactions with **bounded timeouts and retries, outcome classification, and reconciliation for uncertain outcomes**, and verify those guarantees with integration tests. It connects Spring Data Couchbase Repositories, `CouchbaseTemplate`, the Java SDK Transactions API, `@Transactional`, `CouchbaseTransactionalOperator`, bucket/scope/collection, SQL++, `@Version`/CAS, TTL, durability, and observability.

**Most important takeaway:** Never lump all exceptions into "the transaction rolled back." An **unknown** outcome must lead to **reconciliation**, not blind retries.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **transaction expiration**, KV/query timeouts, Spring transaction timeouts, Reactor timeouts, and HTTP/gateway deadlines.
2. Explain why deadlines occur at different points and do not imply identical conclusions about data state.
3. Identify conflicts when two transactions read/write the same document and understand CAS, conflict detection, and abort/retry roles.
4. Write transaction callbacks so they are **retry-safe**: re-read state, re-check invariants, and keep out external side effects.
5. Distinguish **internal SDK retries**, service/Reactor retries, and HTTP client/broker retries.
6. Recognize **ambiguous commits** and classify business-layer outcomes into `COMMITTED`, `REJECTED`, `FAILED/ABORTED`, or `UNKNOWN` based on evidence.
7. Use a **stable `transferId`/idempotency key** alongside an insert-only marker to eliminate duplicate business execution.
8. Design a **status lookup API** and reconciliation flow when clients miss responses.
9. Understand limitations of `@Transactional(timeout = ...)` and differences between the Spring callback manager and SDK timeout configuration.
10. Handle Reactor `timeout`/`cancel()` without assuming rollback.
11. Distinguish **timeouts, conflicts, and SQL++ scan consistency**; choose appropriate indexes and query paths.
12. Design tests for **commits, forced aborts, concurrent conflicts, duplicate requests, and lost acknowledgments** on test Couchbase.

## 2. Running Problem: Transferring Points Between Two Accounts

Suppose two accounts reside in bucket `appdata`, scope `loyalty`, collection `accounts`:

```text
account::tenant-a::A101
  tenantId = tenant-a
  status = OPEN
  rewardPoints = 150

account::tenant-a::A102
  tenantId = tenant-a
  status = OPEN
  rewardPoints = 50
```

A client requests transferring 40 points from A101 to A102 with business identifier `T9001`.

Successful outcome:

```text
A101 = 110
A102 = 90
Total = 200
transfer::tenant-a::T9001 = APPLIED
```

Invariant:

\[
P_\text{source} \ge 0,\qquad
P_\text{source}+P_\text{target}=200.
\]

Beyond the atomicity of **a single transfer**, there is another rule:

> The same `transferId = T9001` with the same payload must apply **at most once**, even if the SDK callback, HTTP client, or worker re-processes the request.

This becomes critical when a transaction **commits yet its return response is lost**.

### 2.1. Two Very Different Failures

**Partial write:** source is deducted 40 while target is not credited. When both mutations sit inside a supported Couchbase transaction context, atomicity solves this problem.

**Double write:** the first attempt deducted and credited properly, yet the client didn't know and resent the same command; a second transaction also commits successfully. Each individual transaction is atomic, yet the business operation ran twice.

**Solution:** transactions for atomicity **and** idempotency/reconciliation for retry safety.

## 3. Transaction Lifecycle: Know Which Phase You Are In

Conceptual model of a Couchbase transaction:

```mermaid
flowchart TD
    A["Receive command T9001"] --> B["Start transaction attempt"]
    B --> C["ctx.get / check conditions"]
    C --> D["Stage mutations"]
    D --> E{"Process transaction"}
    E -->|"Retryable conflict"| B
    E -->|"Confirmed rejection / abort"| F["FAILED / REJECTED"]
    E -->|"Commit confirmed"| G["COMMITTED"]
    E -->|"Lost acknowledgment near commit"| H["UNKNOWN"]
    H --> I["Reconcile by transferId"]
    I --> G
    I --> J["Continue bounded verification"]
```

SDK phases may include metadata preparation, staging, commit, and **unstaging/cleanup**. Exact phase names and when data becomes visible to regular vs. transaction-aware readers depend on version, so do not treat this diagram as a low-level protocol specification.

Remember:

- **Staged mutations** are not commit confirmations.
- **Callback returning normally** does not guarantee the SDK has confirmed commit at the instant a callback log runs.
- **SDK reporting commit success** is strong outcome evidence per API contract.
- **Lost response** does not mean the SDK/Server aborted.
- Cleanup or unstaging completion can affect how out-of-transaction readers observe data; follow API/version contracts when reconciling.

## 4. Timeout Classification Table

The word "timeout" appears at many layers with different meanings:

| Limit Type | Where Applied | When Exceeded | Proves Rollback? |
| --- | --- | --- | --- |
| **Transaction expiration** | Couchbase Transactions SDK/Server | Transaction attempt cannot finish within deadline; may error and clean up | **Do not infer from time alone**; classify outcome |
| **KV operation timeout** | `get`, `replace`, `insert`, etc. | An operation fails to respond in time | **No**; depends on phase and state |
| **SQL++ query timeout** | Query Service/SDK query | Query fails to finish in time | **No**; inspect transaction scope and outcome |
| **Spring `@Transactional(timeout)`** | Spring transaction manager if supported | Timeout interpreted by manager | **Not by default** identical to SDK expiration |
| **Reactor `timeout`** | Publisher/subscriber | Upstream cancelled or emits timeout error | **No**; may cancel while commit is in progress |
| **HTTP client timeout** | Caller | Caller stops waiting | **No**; backend may continue |
| **Gateway `504`** | Reverse proxy / load balancer | Gateway misses response in time | **No**; backend may already have committed |
| **Outbox/worker lease timeout** | Workflow outside Couchbase | Worker loses claim or retries delivery | Not directly tied to transfer commit |

**An HTTP timeout is an HTTP communication outcome, not evidence of the Couchbase transaction outcome.**

## 5. Java SDK Transaction Expiration

The Couchbase Java SDK Transactions API allows configuring transaction time limits (e.g., expiration/timeout per API version). The goal is preventing transactions from dragging on indefinitely.

Conceptual configuration example:

```text
Business deadline:        8 s
Transaction expiration:   tuned for workload
KV/query timeout:         tuned for dependencies
HTTP gateway deadline:    must include network + commit
```

The values above **merely illustrate deadline categories**, not production configuration recommendations. Never pick one arbitrary number for every layer.

### 5.1. Configure Timeouts by Version; Never Guess Methods

Java SDK 3.x lines expose `TransactionsConfig`/transaction options to configure transactions. Exact factory names, overloads, defaults, and precedence between global and per-transaction options must be checked in **the Javadoc of your exact version**.

Before changing timeouts, record:

- Couchbase Server, Java SDK, Spring Data Couchbase, and Spring Boot versions.
- Where transaction expiration is configured—cluster-wide or per-transaction.
- Whether KV/query timeouts sit inside or outside the budget.
- SDK retry policy and how deadlines terminate attempts.
- Actual p50/p95/p99 latencies and tail latency under contention.
- Error-classification and outcome-resolution procedures when deadlines trigger.

### 5.2. Increasing Expiration Does Not Always Fix Errors

If transactions repeatedly conflict on a **hot key**, lengthening expiration only lets more requests hold resources longer. Measure contention, shrink read/write sets, shorten callbacks, and change the data model if needed.

### 5.3. Never Use `Thread.sleep` in Production Callbacks

```java
cluster.transactions().run(ctx -> {
    // Read documents...
    Thread.sleep(5000); // Avoid in production.
    // Write documents...
});
```

Sleeping or making long HTTP calls inside a callback prolongs transactions, increases conflicts/expirations, and can cause callbacks to retry. In tests, use bounded delays only in isolated environments for observation, never in production business code.

## 6. KV Operation Timeouts: A Missing Response Does Not Mean Unexecuted

An operation like `ctx.replace` can emit a timeout if the client misses a timely response. At the network level, the request may have reached the server while the acknowledgment never reached the client.

Key points:

- If an SDK transaction is active, **the transaction manager/SDK** must resolve the attempt outcome per contract.
- Never catch an operation timeout and continue issuing another `ctx.replace` as though all state stayed valid.
- Never call an out-of-context `collection.upsert` to "fix" a timed-out `ctx.replace`; the new operation may commit independently.
- Log the specific error type, timeout source, attempt, and transaction phase.

### 6.1. Re-Reading Must Respect Context

If an operation fails inside a transaction attempt, do not arbitrarily call `collection.get` and rely on that value to assume the transaction is proceeding. Let the SDK/manager resolve the attempt and only reconcile **after classifying the outcome** with appropriate APIs.

## 7. Query Timeouts and SQL++ Indexes

A transaction may use KV by key or SQL++ queries by attributes.

Example tenant query:

```sql
SELECT META(a).id AS documentKey,
       a.rewardPoints,
       a.status
FROM `appdata`.`loyalty`.`accounts` AS a
WHERE a.tenantId = $tenantId
  AND a.status = $status;
```

Appropriate index:

```sql
CREATE INDEX ix_accounts_tenant_status
ON `appdata`.`loyalty`.`accounts` (
    tenantId,
    status
);
```

Missing indexes or poor query plans slow queries down, prolong transactions, and push them toward expiration.

### 7.1. Transactional Queries Differ from Regular Queries

- `cluster.query(...)`: regular SDK query; does not automatically join a transaction.
- `ctx.query(...)`: transaction-aware query in supporting versions.
- Derived Repository `findBy...`, `@Query`, and Template `findByQuery`: verify operation support/context in your Spring Data version.
- `REQUEST_PLUS` is scan consistency, **not a transaction API** and does not upgrade isolation to serializable.

When the document key is already known, prefer KV `ctx.get` rather than needlessly querying through secondary indexes.

### 7.2. Never Treat a Query Timeout as "No Data Found"

A query `TimeoutException` differs from a successful query returning **0 rows**. Catching a timeout and treating it as an empty result can cause the business logic to create duplicate accounts/reservations or miscalculate quotas.

## 8. HTTP and Gateway Deadlines: Users May Not Know the Backend Committed

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Application
    participant DB as Couchbase
    C->>G: POST /transfers T9001
    G->>A: Forward request
    A->>DB: Transaction transfer T9001
    DB-->>A: Commit confirmed
    Note over G,A: Gateway deadline or connection lost
    G--xC: 504 / no response
    C->>G: Retry T9001
    G->>A: Same transferId
    A->>DB: Reconcile marker T9001
    DB-->>A: Already applied
    A-->>C: Prior receipt, no extra transfer
```

**There is no necessary implication** between "client received 504" and "transaction did not commit." A proxy timeout can occur **after the database already confirmed commit**.

### 8.1. API Contracts Should Allow Status Lookup

Instead of only having `POST /transfers` returning 200 or 500, the system can expose:

```text
POST /transfers
  body: transferId + command
  outcome: COMMITTED / REJECTED / UNKNOWN

GET /transfers/{transferId}
  outcome: COMMITTED / REJECTED / IN_PROGRESS / UNKNOWN
```

This is an **application design pattern**, not a built-in Couchbase endpoint. Clients must reuse **the same `transferId`** after a lost response.

## 9. Conflicts in Couchbase Transactions

Two transactions may concurrently read or write **the same document key**:

```text
A101 initially = 100 points

Request X: transfer 70 points
Request Y: transfer 60 points
```

If both read 100 and write without coordination, source can go negative or updates can be lost. Couchbase transactions use conflict detection/transaction attempt handling; an attempt may be rejected, delayed, aborted, or retried per SDK/Server capabilities.

```mermaid
sequenceDiagram
    participant X as Transaction X
    participant DB as Couchbase
    participant Y as Transaction Y
    X->>DB: ctx.get(A101) -> 100
    Y->>DB: ctx.get(A101) -> 100
    X->>DB: ctx.replace(A101, 30)
    Y->>DB: ctx.replace(A101, 40)
    Note over X,Y: Same key being modified
    DB-->>X: Commit / conflict per actual ordering
    DB-->>Y: Retry / abort / conflict may occur
    Note over Y: On retry must ctx.get again and verify sufficient points
```

This diagram illustrates **one class of contention scenarios**, not a fixed event ordering or retry count across all versions.

### 9.1. A Conflict Does Not Mean Couchbase Corrupted Data

A detected conflict triggering a retry/abort can be **a signal that the concurrency engine is protecting the invariant**. Operational problems arise from high conflict rates, rising latency, retry exhaustion, or improper error handling in the app.

### 9.2. Hot Keys and Contention

A key such as `quota::tenant-a` or `account::tenant-a::A101` receiving heavy competing mutations creates a **hot spot**. Measure write frequency, transaction size, and retry counts before bumping timeouts or scaling out workers.

## 10. CAS, `@Version`, and Transaction Conflicts Are Not the Same Thing

Spring Data Couchbase uses `@Version` to carry CAS metadata for optimistic locking in supported operations.

Entity:

```java
package com.example.loyalty;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("loyalty")
@Collection("accounts")
public class Account {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private long rewardPoints;

    @Field
    private String status;

    @Version
    private Long version;

    public Account() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public long getRewardPoints() { return rewardPoints; }
    public void setRewardPoints(long rewardPoints) {
        this.rewardPoints = rewardPoints;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }
}
```

Meaning:

- CAS is an **opaque token**, not a `+1` business sequence number.
- `@Version` detects writes based on a stale document copy in appropriate Spring Data mapping paths.
- CAS on **one key** does not create atomicity across **two keys**.
- SDK transactions have their own conflict/attempt management when using `ctx.get`/`ctx.replace`.
- A Spring Data entity read before an SDK transaction can become stale once the SDK mutation commits.

### 10.1. Mistake: Retrying Forever with the Same Stale Object

```java
Account stale = repository.findById(key).orElseThrow();

for (int i = 0; i < 3; i++) {
    try {
        repository.save(stale);
        break;
    } catch (OptimisticLockingFailureException ex) {
        // Wrong: did not reload fresh document; CAS remains stale.
    }
}
```

To retry an optimistic-lock conflict, **reload state**, re-check business rules on the fresh copy, and recompute changes. Never turn `@Version` into a manually incremented value.

## 11. Transaction Attempt Retries: Why Can the Transaction Body Re-Run?

In the Java SDK:

```java
cluster.transactions().run(ctx -> {
    // Each attempt re-reads, re-checks, and re-writes.
});
```

The SDK can re-invoke the lambda upon conflicts/errors permitted by its retry policy. Each callback execution must be treated internally as a **fresh attempt**, not run-once code.

### 11.1. Never Carry Pre-Callback Data into Retries

Dangerous pattern:

```java
GetResult outside = accounts.get(sourceKey);
long cachedBalance =
        outside.contentAsObject().getLong("rewardPoints");

cluster.transactions().run(ctx -> {
    // Wrong: still computes from cachedBalance even if SDK retries attempt.
    long newBalance = cachedBalance - amount;
    // ...
});
```

Better:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult source = ctx.get(accounts, sourceKey);
    JsonObject body = source.contentAsObject();

    long current = body.getLong("rewardPoints");
    if (current < amount) {
        throw new IllegalStateException("Insufficient points");
    }

    ctx.replace(source,
            body.put("rewardPoints", current - amount));
});
```

The callback must read and recompute from data inside **the current attempt**.

### 11.2. Never Produce External Side Effects Inside the Callback

Avoid:

```java
cluster.transactions().run(ctx -> {
    // Stage transaction mutations...
    emailService.sendReceipt(transferId);
    metrics.incrementCommitted();
});
```

If the callback retries, emails/metrics repeat. If the callback aborts, side effects happened without business data committing. Write an **outbox event** in the same transaction and dispatch post-commit via an idempotent dispatcher when reliable delivery is needed.

## 12. Multiple Retry Layers and Business Duplication Risks

| Retry Layer | Mechanism | What Can Repeat? | Appropriate Policy |
| --- | --- | --- | --- |
| **SDK attempt retry** | Managed by SDK `run(ctx -> ...)` | Callback body within same API call | Callback must be side-effect-safe, recompute data |
| **Application retry** | Service, resilience library, Spring retry | Entire transaction call again | Retry only for eligible errors and clear outcomes |
| **Reactor resubscription** | `retry`/`retryWhen` | Source publisher; may create new transaction | Use idempotency and error filtering |
| **Client/gateway retry** | HTTP/worker/broker | Entire business command | Keep same `transferId`, query outcome |
| **Outbox delivery retry** | Dispatcher/consumer | Resends same event | Stable event ID, consumer dedupe |

Each layer serves a distinct purpose. **Never sum retries across layers and treat that sum as committed business transactions.**

### 12.1. Classify Before Retrying

- **Insufficient points / wrong tenant:** business rejection; do not retry.
- **Transient conflict:** may retry per SDK policy, re-reading data.
- **Missing index or ATR permissions:** fix config; do not hot-retry.
- **Transaction expired:** inspect outcome per SDK; do not treat every error identically.
- **Ambiguous commit:** **reconcile first**; never launch a new command blindly.
- **Duplicate with same `transferId`:** look up marker and compare payload; do not apply mutations again.

## 13. Ambiguous Commits: A Situation Requiring Dedicated Handling

An **ambiguous commit** occurs when the client/SDK **cannot determine with certainty** whether commit succeeded at the time an error is returned. This differs from a transaction known to have aborted.

Some Java SDK versions define dedicated error types for ambiguous commit outcomes (e.g., names related to `TransactionCommitAmbiguousException`). **Exact class names, packages, wrapper exceptions, and classification must be checked against your version's Javadoc**—never catch arbitrary `RuntimeException`s and treat all of them as ambiguous commits.

### 13.1. Why Can a Commit Outcome Be Uncertain?

Examine the timeline:

```text
T0  App receives command T9001
T1  SDK begins transaction
T2  App stages changes to A101, A102, and marker T9001
T3  Transaction enters commit phase
T4  Server may have recorded commit decision
T5  Connection drops before App receives acknowledgment
T6  App receives error / deadline
```

At T6, the app cannot conclude "rollback" solely from a network error. If commit was already decided, a fresh request could re-apply the same transfer without a marker/idempotency check.

### 13.2. Never Catch Exceptions and Mechanically Return FAILED

```java
try {
    performTransfer(command);
    return TransferStatus.COMMITTED;
} catch (RuntimeException ex) {
    return TransferStatus.FAILED; // Unsafe for every error.
}
```

Distinguish **confirmed business errors**, **confirmed aborts**, **infrastructure errors**, and **uncertain outcomes**. `UNKNOWN` is a meaningful business state, not a UI edge case to sweep under the rug.

## 14. Four Application-Layer Outcomes

| Outcome | Evidence | Recommended Action |
| --- | --- | --- |
| **COMMITTED** | SDK confirms or reconciliation finds transfer applied | Return prior receipt / complete |
| **REJECTED** | Business rule failed before commit | Return business error; do not retry endlessly |
| **Confirmed ABORTED/FAILED** | SDK/manager confirms matching failure outcome | May start a new attempt with same `transferId` per policy |
| **UNKNOWN** | No confirmation of final outcome | Look up/reconcile; never assume rollback |

These are **application-modeled states**; they do not necessarily correspond 1:1 with a single SDK enum.

### 14.1. `UNKNOWN` Is Neither `COMMITTED` Nor `FAILED`

Without sufficient evidence, keep `UNKNOWN`/`IN_PROGRESS` or a reconciliation-needed state. Never return "transfer failed, please try again" when the prior command might already have committed.

### 14.2. Reconciliation Deadlines Must Be Bounded

A workflow must not leave outcomes `UNKNOWN` forever without alerting. Set re-check schedules, alert thresholds, manual intervention paths if necessary, and guards ensuring **no duplicate transfer runs** while still inconclusive.

## 15. Designing a Stable `transferId`

A command should carry a business ID bound to **a single points transfer intent**:

```java
public record TransferCommand(
        String transferId,
        String authorizedTenantId,
        String sourceKey,
        String targetKey,
        long amount) {
}
```

Example:

```json
{
  "transferId": "T9001",
  "authorizedTenantId": "tenant-a",
  "sourceKey": "account::tenant-a::A101",
  "targetKey": "account::tenant-a::A102",
  "amount": 40
}
```

Rules to enforce:

- `transferId` stays unchanged when the SDK retries callbacks.
- `transferId` stays unchanged when the application/HTTP client retries a command.
- Same `transferId` + same payload → return prior outcome, **no repeated mutation**.
- Same `transferId` + different payload → reject with **ID conflict**.
- `authorizedTenantId` comes from authenticated context, never trusting client-supplied fields.
- Document keys are scoped by tenant, never using a short ID that could collide across tenants.

### 15.1. Transfer Marker in Couchbase

Key `transfer::tenant-a::T9001` in collection `loyalty.transfers`:

```json
{
  "transferId": "T9001",
  "tenantId": "tenant-a",
  "sourceKey": "account::tenant-a::A101",
  "targetKey": "account::tenant-a::A102",
  "amount": 40,
  "sourceBalanceAfter": 110,
  "targetBalanceAfter": 90,
  "status": "APPLIED"
}
```

The marker must be written **in the same transaction** as both accounts via **insert-only** or an equivalent uniqueness mechanism. If the marker already exists, never overwrite it; compare payload and outcome.

### 15.2. Why Is an `existsById` Precheck Insufficient?

```java
if (!transfers.exists(markerKey).exists()) {
    transfers.upsert(markerKey, marker);
}
```

Two requests can simultaneously see the key absent, and `upsert` can overwrite. This is a **time-of-check-to-time-of-use (TOCTOU)** race.

Use `ctx.insert(transfers, markerKey, body)` inside the transaction so the "does not exist" check happens atomically at mutation time.

## 16. Java SDK Transaction: Transferring Points and Writing the Marker in One Commit

Synchronous Java SDK 3.x example. Check exact class names and overloads for your dependency, while focusing on the `ctx` pattern.

```java
package com.example.loyalty;

import java.util.Objects;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public final class SdkTransferAdapter {

    private final Cluster cluster;
    private final Collection accounts;
    private final Collection transfers;

    public SdkTransferAdapter(
            Cluster cluster,
            Collection accounts,
            Collection transfers) {
        this.cluster = cluster;
        this.accounts = accounts;
        this.transfers = transfers;
    }

    public void applyNewTransfer(TransferCommand command) {
        validateFormat(command);

        final String transferKey = "transfer::"
                + command.authorizedTenantId()
                + "::" + command.transferId();

        cluster.transactions().run(ctx -> {
            TransactionGetResult source =
                    ctx.get(accounts, command.sourceKey());
            TransactionGetResult target =
                    ctx.get(accounts, command.targetKey());

            JsonObject from = source.contentAsObject();
            JsonObject to = target.contentAsObject();

            verifyTenantAndStatus(command, from, to);

            Long sourcePoints = from.getLong("rewardPoints");
            Long targetPoints = to.getLong("rewardPoints");

            if (sourcePoints == null || targetPoints == null
                    || sourcePoints < command.amount()
                    || sourcePoints < 0 || targetPoints < 0) {
                throw new IllegalStateException(
                        "Invalid points balance");
            }

            long nextSource =
                    sourcePoints - command.amount();
            long nextTarget =
                    Math.addExact(targetPoints, command.amount());

            JsonObject marker = JsonObject.create()
                    .put("transferId", command.transferId())
                    .put("tenantId", command.authorizedTenantId())
                    .put("sourceKey", command.sourceKey())
                    .put("targetKey", command.targetKey())
                    .put("amount", command.amount())
                    .put("sourceBalanceAfter", nextSource)
                    .put("targetBalanceAfter", nextTarget)
                    .put("status", "APPLIED");

            // Insert-only marker and both balances share ctx.
            ctx.insert(transfers, transferKey, marker);
            ctx.replace(source,
                    from.put("rewardPoints", nextSource));
            ctx.replace(target,
                    to.put("rewardPoints", nextTarget));
        });
    }

    private static void validateFormat(
            TransferCommand command) {
        if (command == null
                || command.transferId() == null
                || command.transferId().isBlank()
                || command.authorizedTenantId() == null
                || command.authorizedTenantId().isBlank()
                || command.sourceKey() == null
                || command.targetKey() == null
                || Objects.equals(
                        command.sourceKey(), command.targetKey())
                || command.amount() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid points transfer request");
        }
    }

    private static void verifyTenantAndStatus(
            TransferCommand command,
            JsonObject from,
            JsonObject to) {
        String tenant = command.authorizedTenantId();
        if (!tenant.equals(from.getString("tenantId"))
                || !tenant.equals(to.getString("tenantId"))
                || !"OPEN".equals(from.getString("status"))
                || !"OPEN".equals(to.getString("status"))) {
            throw new IllegalStateException(
                    "Account is not in a valid tenant or is locked");
        }
    }
}
```

**Assumptions and limits:**

1. `accounts` points to `appdata.loyalty.accounts`; `transfers` points to `appdata.loyalty.transfers`.
2. Tenant is authorized at the entry layer, never taken blindly from untrusted requests.
3. All mutations use `ctx`, without mixing standalone `collection.upsert`.
4. The marker retains the same key and payload across every attempt.
5. The callback only computes/validates and mutates Couchbase, **sending no emails or HTTP calls**.
6. `applyNewTransfer` only implements **the new-write path**. A complete service path must catch duplicates/unknowns, compare payloads, and reconcile as in Sections 17–18.
7. The SDK may retry the callback; source/target values are re-read inside each attempt.

**Never copy a single method and declare the entire service idempotent**: you also need duplicate handling and outcome readback by `transferId`.

## 17. Handling Duplicate Markers Properly

If `ctx.insert` encounters an already-existing marker, do not immediately treat it as "success" or "failure."

Proper workflow:

1. Classify the SDK result by error type and actual transaction outcome.
2. Look up the marker by its stable key over a supported read path, with bounded retries/reconciliation when outcome is unclear.
3. If the marker exists and `tenant/source/target/amount` **match the command**, return the stored receipt.
4. If the marker exists yet payload differs, return **ID conflict** without modifying balances.
5. If the marker is absent and outcome is uncertain, **do not immediately conclude rollback**.
6. If abort is confirmed and policy allows, retry **with the same `transferId`**.

### 17.1. Never Equate "Marker Not Seen Yet" with "Transaction Never Committed"

Commit processing, visibility of staged/unstaged documents, and read paths depend on SDK/Server versions. Immediately after a network error, a single `collection.get(markerKey)` returning not-found **is insufficient evidence** to conclude the earlier transfer never applied.

Account for SDK state, bounded re-checks, and proper reconciliation procedures.

### 17.2. Duplicate ID with Different Payload

```text
Request 1: T9001, A101 -> A102, 40
Request 2: T9001, A101 -> A103, 90
```

Never return request 1's receipt for request 2 merely because `transferId` matches. Compare canonical payloads and verify authorization.

## 18. Pseudocode for Application-Layer Outcome Reconciliation

This is a **business algorithm**, not a built-in Spring Data method:

```text
execute(command):
    verify identity/tenant/transferId

    marker = lookupByTransferId(command.transferId)
    if marker is confirmed APPLIED:
        if payload matches:
            return COMMITTED(marker.receipt)
        else:
            return REJECTED(ID_CONFLICT)

    try:
        run Couchbase transaction:
            insert-only marker
            read/validate/replace source and target
        return COMMITTED(confirmed receipt)
    catch business rejection:
        return REJECTED
    catch SDK failure:
        if outcome is confirmed aborted:
            apply retry policy if eligible
        else:
            return UNKNOWN and trigger reconciliation

reconcile(transferId):
    read marker via appropriate consistent path
    if APPLIED and payload matches:
        return COMMITTED
    if outcome cannot yet be determined:
        continue bounded checks without transferring again
    if confirmed aborted/no-effect:
        decide whether to retry same ID or fail per policy
```

### 18.1. Why Does the API Need an `UNKNOWN` Status?

In an API exposing only `success`/`failure`, a timeout near commit is often miscast as `failure`, prompting the client to retry as a new command. Adding `UNKNOWN`/`IN_PROGRESS` lets the system acknowledge **missing information** while reducing duplicate-mutation risk.

### 18.2. Never Return HTTP 200 When Commit Is Unknown

When the outcome is uncertain, never report the transfer succeeded. Return an HTTP status/message indicating the request is being verified, along with `transferId` for client polling; exact mapping follows your API contract.

## 19. `@Transactional` in Spring Data Couchbase and Timeouts

Spring provides the annotation:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional(
    transactionManager = "couchbaseTransactionManager",
    timeout = 5
)
public void transfer(TransferCommand command) {
    // Supported Spring Data operations.
}
```

**Verify before relying on `timeout = 5`.** In Spring Data Couchbase lines supporting callback-based transaction integration, the manager class may be `CouchbaseCallbackTransactionManager` and the bean typically `couchbaseTransactionManager`. Not every Spring transaction attribute translates into SDK settings with identical JPA semantics.

Check:

- Does the Couchbase manager bean exist and get selected properly?
- Did `@EnableTransactionManagement` or auto-configuration activate the interceptor?
- Is the method invoked **through a Spring proxy** or internally via `this.method()`?
- Does the manager enforce `timeout` and map it to SDK expiration?
- Are `rollbackFor`/`noRollbackFor` supported as expected?
- Are `propagation`/`isolation`/`readOnly` ignored or restricted by the manager?
- Do the Repository/Template operations used join the right context?

Never claim "Spring timeout is configured" merely because the annotation **compiles**.

### 19.1. If the App Has Both JPA and Couchbase

`@Transactional` without a qualifier can select the wrong manager when multiple candidates exist. Even with the right Couchbase manager selected, a JPA mutation **does not automatically join the commit**.

### 19.2. Self-Invocation Nullifies the Annotation

```java
@Service
class TransferService {
    public void handle(TransferCommand cmd) {
        this.transfer(cmd); // Bypasses proxy under default Spring AOP.
    }

    @Transactional(
        transactionManager = "couchbaseTransactionManager")
    public void transfer(TransferCommand cmd) {
        // Never assume the interceptor ran.
    }
}
```

Without a real transaction, timeout, rollback rules, or isolation on the annotation **do not provide the protection you expect**.

## 20. Reactive: Publisher Timeouts and Cancellation

Spring Data Couchbase provides `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, and, in supporting API lines, `CouchbaseTransactionalOperator`.

Transaction scope pattern:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<Account> suspendAccount(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        String accountKey) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(accountKey)
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException(
                                    "Account does not exist")))
                    .flatMap(account -> {
                        account.setStatus("SUSPENDED");
                        return template.replaceById(Account.class)
                                .one(account);
                    }))
            .single();
}
```

This illustrates the operator concept; exact `execute` signatures, bean injection, and transaction-supported operations must be checked against your Spring Data version.

### 20.1. `Mono.timeout` Can Cancel Upstream

```java
return transferService.transfer(command)
        .timeout(Duration.ofSeconds(3));
```

If Reactor's deadline expires, upstream can be cancelled. **Cancellation is a subscriber-side signal**, not implicit confirmation from the server that the transaction rolled back.

Near commit, a reactive flow may have committed while the client sees a timeout. Apply the same `transferId`/`UNKNOWN` strategy as synchronous flows.

### 20.2. Never Manually Subscribe to a Child Mutation

```java
return operator.execute(status -> {
    template.replaceById(Account.class)
            .one(source)
            .subscribe(); // Detached from main publisher.

    return template.replaceById(Account.class)
            .one(target);
});
```

The source Publisher may run outside the lifecycle/context tracked by the operator. Chain operations in a single Publisher:

```java
return operator.execute(status ->
        template.replaceById(Account.class)
                .one(source)
                .then(Mono.defer(() ->
                        template.replaceById(Account.class)
                                .one(target))));
```

### 20.3. `retryWhen` Is Not a Safe Default Policy for Transfers

```java
return transferService.transfer(command)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100)));
```

This is purely a syntax example; `retryWhen` can **resubscribe the entire Publisher**, creating a new transaction. If the prior attempt committed yet the final signal dropped, the transfer can execute a second time without a marker/idempotency check.

Retry only classified errors and protect with a stable `transferId`.

## 21. Idempotency, Outbox, and Post-Commit Side Effects

A transaction can commit together:

```text
accounts/A101: deduct 40 points
accounts/A102: add 40 points
transfers/T9001: marker APPLIED
outbox/T9001: event PENDING
```

If the app needs to send notifications, **write an outbox record inside the transaction** instead of sending email/Kafka directly in the callback.

```java
cluster.transactions().run(ctx -> {
    // ctx.get, validate, ctx.replace source & target...
    ctx.insert(transfers, transferKey, marker);
    ctx.insert(outbox, eventKey, pendingEvent);
});

// Never place email/Kafka sends inside a retryable callback.
```

**Understand:** an outbox does not automatically provide exactly-once delivery. A dispatcher may crash after publishing yet before marking `DELIVERED`. On retry, consumers must deduplicate by `eventId`.

### 21.1. Distinguishing Three Outcomes

- **Transaction `COMMITTED`:** business data + marker + outbox committed together.
- **Outbox `PENDING`:** event awaiting dispatch; does not mean the transfer failed to commit.
- **Delivery `UNKNOWN`:** broker/email provider may have received it yet acknowledgment dropped; not to be confused with Couchbase ambiguous commit.

### 21.2. Outbox Keys and Event IDs Must Be Stable

Use `outbox::tenant-a::transfer::T9001` and an `eventId` deterministically derived from `transferId`. Never generate random IDs inside a retryable callback.

## 22. CAS Conflicts, Transaction Conflicts, and Idempotency Are Three Different Mechanisms

| Mechanism | Scope | Purpose | Does Not Solve |
| --- | --- | --- | --- |
| `@Version`/CAS | One document | Detects stale updates | Multi-document atomicity; duplicate business commands |
| Transaction conflict detection | Operations in attempt | Coordinates contention, abort/retry per contract | External side effects; command resent after commit |
| `transferId`/insert-only marker | One business intent | Prevents duplicate command execution | Synchronizing all external services automatically |
| Transactional outbox + consumer dedupe | Outbound event flow | Prevents losing event intent on commit; handles redelivery | Absolute exactly-once across every provider |
| Retry policy | Error-handling flow | Retries eligible cases | Does not replace consistency/permissions |

These mechanisms complement one another. Never pick one and discard the others when business rules demand them.

## 23. Isolation Levels and Predicate Conflicts

A harder example: a tenant may have at most 100 ACTIVE reservations. Two transactions concurrently querying `COUNT(*) = 99` and inserting **two distinct keys** can exceed the quota if the model and isolation do not protect the predicate.

For Couchbase transactions with isolation documented as **read committed**, do not assume serializable predicate locking.

A clearer design:

```text
quota::tenant-a
  limit = 100
  occupied = 99

Inside transaction:
  ctx.get(quota)
  if occupied >= 100 -> reject
  ctx.replace(quota, occupied + 1)
  ctx.insert(reservationKey, reservation)
```

Two requests for the same tenant contend on **the quota guard document**, creating a shared conflict point. The callback may retry; on retry, re-read the guard and re-check the quota.

### 23.1. Guards Can Be Hot Keys

A quota guard creates contention if every tenant request writes to it. Measure throughput/conflicts and consider sharding or alternative models rather than assuming raising timeouts is enough.

### 23.2. Reservation TTL Does Not Auto-Decrement Quota

If a reservation expires by TTL, `occupied` in the guard does not auto-decrement. You need an expiration and reconciliation workflow, potentially using transactions for related mutations.

## 24. TTL and Retention Duration of Transfer Markers

An often-overlooked issue: an idempotency marker with a TTL shorter than the retry window.

```text
10:00 - T9001 committed; marker has 5-minute TTL.
10:07 - Client resends T9001 due to network error.
10:07 - Marker has expired.
10:07 - System may apply T9001 a second time.
```

Never choose marker TTL solely based on SDK transaction speed. Retention policies must account for:

- How long HTTP clients/gateways may retry.
- Message broker redelivery duration.
- Ambiguous commit reconciliation windows.
- Audit/reconciliation and business needs.
- Storage cost and retention policy.

**Document TTL**, **transaction expiration**, **lease timeout**, and **HTTP deadline** are four distinct mechanisms.

### 24.1. TTL of Documents Participating in Transactions

A document expiring or being deleted concurrently can cause transactions to conflict/fail. Expiry options on mutations inside transactions also have version-specific API limits; never assume `ctx.replace` exposes every option of regular `collection.replace`.

## 25. Durability, ATRs, and Cleanup

Couchbase distributed transactions use metadata such as the **Active Transaction Record (ATR)**. The SDK/Server coordinates transaction state and handles cleanup, especially when clients crash or networks drop.

Operational points:

- RBAC permissions must cover both business data and transaction metadata.
- Durability levels govern fault-tolerance/commit acknowledgment cost; **they do not replace atomicity**.
- Never manually delete ATR/metadata as a way to "fix stuck transactions."
- Transaction expiration does not let the app trivially infer rollback when acknowledgment is lost near commit.
- When a transaction committed yet cleanup/unstaging is still finishing, out-of-transaction readers may follow version-specific visibility rules.
- Monitor retries, aborts, timeouts, ambiguous commits, and cleanup errors.

### 25.1. A Successful Transaction with Slow Response

Latency includes more than two `ctx.replace` calls. It also includes network, metadata, commit/unstaging, durability, and attempt retries. When budgeting latency, never measure only business callback execution time.

## 26. Designing Latency Budgets Outside-In

There is no universal set of numbers for every cluster. Break it down:

```text
HTTP request deadline
  |- authentication/authorization
  |- request validation
  |- queueing / thread scheduling
  |- SDK transaction attempts + KV/query
  |- commit/acknowledgment
  |- response serialization/network
```

If the HTTP gateway expires **before** the app receives commit acknowledgment, client-observed `UNKNOWN` rates rise even while Couchbase succeeds in committing.

Yet setting every deadline too large causes:

- Long-hanging requests consuming resources.
- Higher conflict exposure for transactions.
- Excessive user wait times.
- Retry storms overloading the system.

### 26.1. Use Metrics Instead of Guessing Timeouts

Measure:

- `p50/p95/p99` of a transfer **from start to final outcome**.
- Attempts per transfer.
- Conflict/abort rates.
- Query/KV latency and tail latency.
- Hotness of account/quota keys.
- Rate of HTTP deadlines occurring before commit acknowledgment.
- Reconciliation duration for `UNKNOWN` outcomes.

Use metrics to size budgets, retry limits, and alerts. Every timeout adjustment must re-check **duplicate and unknown rates**, not latency alone.

## 27. Post-Error Decision Matrix

| Observation | What Can Be Confirmed? | Next Step |
| --- | --- | --- |
| `run(...)` returns normally per contract | SDK confirmed transaction succeeded | Return `COMMITTED`, persist receipt/marker |
| Insufficient-balance error thrown before mutation | Business rule failed | `REJECTED`, do not retry |
| CAS conflict from stale entity write | Stale entity copy | Re-read and recompute if business permits retry |
| SDK retries conflict attempt | Attempt hit conflict | Let SDK manage within bounds; no callback side effects |
| Missing index/permission error | Wrong infra/config | Fix index/RBAC; do not hot-retry |
| Query timeout | Query missed deadline | Classify transaction outcome; inspect index/timeout |
| HTTP 504 | Gateway missed response | Check `transferId`; do not infer rollback |
| Reactor `timeout` | Publisher timed out/cancelled | Reconcile if outcome is unclear |
| Commit ambiguous exception | No commit confirmation | `UNKNOWN`, reconcile |
| Marker `APPLIED` and payload matches, confirmed | Command already applied | Return prior receipt |
| Marker exists yet payload differs | ID conflict | Reject |
| Marker absent right after network error | Insufficient info | Bounded re-check; inspect SDK outcome |
| Outbox record `PENDING` | Event awaiting dispatch | Do not re-run transfer; process outbox |

**Strictly avoid a catch-all `catch (Exception) { retry(); }` branch.**

## 28. Integration Test 1: Successful Commit

Fixture data:

```text
A101 = 150
A102 = 50
Marker T9001 does not yet exist
```

JUnit 5 example, assuming adapter and SDK collections are configured:

```java
@Test
void transferCommitsBalancesAndMarker() {
    TransferCommand command = new TransferCommand(
            "T9001",
            "tenant-a",
            "account::tenant-a::A101",
            "account::tenant-a::A102",
            40);

    adapter.applyNewTransfer(command);

    long source = accounts.get(command.sourceKey())
            .contentAsObject()
            .getLong("rewardPoints");
    long target = accounts.get(command.targetKey())
            .contentAsObject()
            .getLong("rewardPoints");

    JsonObject marker = transfers.get(
            "transfer::tenant-a::T9001")
            .contentAsObject();

    assertEquals(110L, source);
    assertEquals(90L, target);
    assertEquals("APPLIED", marker.getString("status"));
    assertEquals("T9001", marker.getString("transferId"));
}
```

This test checks the **happy path**; it does not prove timeout/cancel or duplicate handling. Reset fixtures between tests.

## 29. Integration Test 2: Forced Abort After the First Mutation

This is the fundamental **atomicity** test. Inject a deterministic error **before the commit phase**:

```java
public void subtractThenAbortForTest(
        Cluster cluster,
        Collection accounts,
        String sourceKey) {

    cluster.transactions().run(ctx -> {
        TransactionGetResult source =
                ctx.get(accounts, sourceKey);
        JsonObject body = source.contentAsObject();

        long before = body.getLong("rewardPoints");
        ctx.replace(source,
                body.put("rewardPoints", before - 40));

        throw new IllegalStateException(
                "FORCED_ABORT_TEST_ONLY");
    });
}
```

Test:

```java
@Test
void abortKeepsBothBalancesUnchanged() {
    assertThrows(RuntimeException.class,
            () -> subtractThenAbortForTest(
                    cluster,
                    accounts,
                    "account::tenant-a::A101"));

    long source = accounts.get(
            "account::tenant-a::A101")
            .contentAsObject()
            .getLong("rewardPoints");

    long target = accounts.get(
            "account::tenant-a::A102")
            .contentAsObject()
            .getLong("rewardPoints");

    assertEquals(150L, source);
    assertEquals(50L, target);
}
```

**Never use a network failure near commit to test rollback**, as it can produce an `UNKNOWN` outcome. A forced exception before commit tests the intentional abort path cleanly.

### 29.1. Why Is `assertThrows` Alone Insufficient?

A method **without a transaction** can also write source and then throw an exception. Only **re-reading data** and verifying source did not commit alone tests write-path atomicity.

## 30. Integration Test 3: Two Competing Transfers on the Same Source

Suppose source A101 has 100 points; request X transfers 70 and request Y transfers 60 to two different accounts.

Test design:

1. Prepare isolated fixture: A101 = 100, both targets initially 0.
2. Submit both commands with **different `transferId`s** nearly concurrently.
3. Let the SDK manage transaction conflicts/retries per policy.
4. Await **both requests finishing**, not just the first.
5. Read A101 and both targets once outcomes settle.
6. Assert **A101 is non-negative** and total points across all involved accounts remain constant.
7. Record which request `COMMITTED`, which `REJECTED`/failed, and attempt counts if available.
8. Do not assert a fixed winner order, since scheduling/network timing varies.

### 30.1. Do Not Put Fixed Barriers Inside Retried Callbacks Without Care

If a test makes two attempts wait on a barrier, a retried callback can hit the barrier again after the other transaction finished, causing a deadlock. Coordinate concurrency at the test harness layer with explicit timeouts/cleanup; never place unbounded waits inside production transaction bodies.

## 31. Integration Test 4: Duplicate Requests and Idempotency

After `T9001` has committed:

```text
A101 = 110
A102 = 90
Marker T9001 = APPLIED
```

Resend the same `T9001` payload. The complete service path must:

- Detect the matching marker.
- Verify tenant/source/target/amount match the persisted payload.
- Return the prior receipt instead of mutating again.
- Re-read A101/A102 and confirm **still 110/90**.
- Create no additional outbox event with another event ID for the same `transferId`.

Next, resend the same ID with a different amount: the service must **reject ID conflict**.

**Important:** `applyNewTransfer` in Section 16 is only the creation core; to test idempotency, you must implement **the marker lookup/reconciliation path**, rather than catching all exceptions and returning success.

### 31.1. Concurrent Duplicates

Two requests with the same `transferId` can both initially observe no marker. Insert-only inside the transaction is the key contention point; the non-committing request must **reconcile**, never generate another `transferId` to bypass uniqueness.

## 32. Test 5: Simulating Lost Response After Commit Without Breaking the Cluster

A deterministic application-layer test:

```text
1. Call adapter to execute transaction T9001 until committed.
2. In a simulated network/API layer, intentionally drop the success response to the client.
3. Client receives a simulated timeout or connection loss.
4. Client resends the exact same T9001.
5. Idempotent API path looks up the marker and returns the prior receipt.
6. Assert accounts stay at 110/90, with only one marker and one outbox event.
```

This tests **response-loss after confirmed commit**, which does not reproduce all network-level SDK commit-ambiguous cases. Testing real near-commit failures requires fault injection **strictly in a test cluster** and verifying SDK outcomes/cleanup.

### 32.1. Separate the Two Test Levels

- **Application-level response loss:** easy to control, proves client retries do not apply twice.
- **SDK-level commit ambiguity:** more complex, requires integration/fault-injection environments and handling uncertain states per contract.

Never inject network faults or kill nodes in production just to test.

## 33. Test 6: Reactive Timeouts and Cancellation

With reactive Spring Data Couchbase, use `StepVerifier` to subscribe/await terminal signals. Test:

1. Normal transaction completion → verify complete + re-read persisted data.
2. `Mono.error` after first mutation → verify error + re-read to confirm abort.
3. `timeout` outside operator → observe cancellation; classify outcome via `transferId`.
4. `retryWhen` outside a non-idempotent pipeline → demonstrate duplicate risk in a test model.
5. Add transfer marker and verify the same request ID triggers no second mutation.

**Never conclude rollback solely from `expectError`.** A non-transactional Publisher can also emit an error after already writing the first document.

## 34. Troubleshooting Table

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Many transactions expired | Deadline too short, long transaction, contention, slow query | p99, read/write set, indexes, retry count |
| Timeouts rise as traffic grows | Hot key, cluster saturation, retry storm | CAS/conflicts, Data Service latency, CPU/network |
| `@Transactional(timeout)` has no effect | Callback manager does not map that attribute | Javadoc/version, real SDK config |
| Annotation present yet partial write occurs | Bypassed proxy / wrong manager / out-of-context op | Forced abort, bean wiring |
| Repeated CAS conflicts | Stale entity, retry without re-reading | `@Version` and recompute algorithm |
| Transaction conflicts despite no business errors | Multiple writers on same key | Concurrency/hot key metrics |
| SQL++ query timeout | Missing index / overloaded Query Service | `EXPLAIN`, indexes, query options |
| HTTP 504 yet data changed | Commit finished while response dropped | Marker/idempotency + status API |
| Client retry transfers points twice | No stable `transferId` | Unique marker, duplicate path |
| Marker missing right after commit error | Outcome/visibility uncertain | SDK outcome, read path, reconciliation |
| Reactive timeout triggers before response | Cancellation or slow commit | Transaction state, `transferId` |
| `retryWhen` duplicates mutations | Resubscribes command after ambiguous commit | Error filtering, idempotency |
| Email sent twice | Side effect inside callback/retry | Outbox, consumer dedupe |
| Outbox event sent yet still `PENDING` | Crash before marking delivered | Event ID and consumer dedupe |
| RBAC transaction error while KV CRUD works | Missing ATR metadata permissions | Keyspace permissions and cleanup |
| Marker TTL expires before retry | Retention too short | Align idempotency policy with retry window |
| Quota exceeded | Predicate read/write skew | Guard document + concurrency test |
| SDK client and Spring template see different collections | Wrong bucket/scope/collection | Namespace/mapping and DI |

## 35. Safe Deployment Checklist

### 35.1. Before Opening a Transaction

- [ ] **Stable `transferId`/`requestId`** per business intent.
- [ ] Tenant authenticated and keyspace constrained by trusted config.
- [ ] Documents requiring atomic commit explicitly identified.
- [ ] Clear policy for same-payload duplicates and ID conflicts.
- [ ] **`GET`/status-lookup** path exists when responses drop.
- [ ] Timeout and retry budgets calibrated from real p95/p99 metrics.

### 35.2. Inside the Transaction

- [ ] Mutations use **transaction-aware SDK `ctx`** or Spring Data operations with verified support/context.
- [ ] Each attempt re-reads state, re-checks invariants, and recomputes values.
- [ ] Zero email/payment/Kafka/HTTP side effects inside callbacks.
- [ ] Insert-only marker sits in the same transaction as balances.
- [ ] Outbox event (if needed) commits together.
- [ ] No regular SDK queries or KV upserts escaping context.
- [ ] Short transaction without unbounded waits.
- [ ] Never catch and swallow exceptions to fake callback success.

### 35.3. Upon Completion or Error

- [ ] Return `COMMITTED` only with valid confirmation.
- [ ] Distinguish business rejections, conflicts, expirations, config errors, and ambiguous commits.
- [ ] `UNKNOWN` outcomes have reconciliation workflows and alerts.
- [ ] Retries apply only to eligible errors and are guarded by idempotency.
- [ ] Measure attempts, conflicts, aborts, ambiguous outcomes, and completion latency.
- [ ] Integration tests exist for forced aborts, concurrency, duplicates, and lost responses.
- [ ] Never manually delete metadata/ATRs or interfere with transactions in production.

## 36. Hands-On Exercises

Practice strictly on a resettable Couchbase cluster with two accounts A101=150, A102=50 and marker `T9001` absent.

**Exercise 1 — Timeout Taxonomy.** Diagram HTTP gateway → application → Couchbase SDK → KV/Query/transaction. List each layer's deadline type and impact.

**Exercise 2 — Transaction Body.** Write `cluster.transactions().run(ctx -> ...)` transferring 40 points. Assert 110/90 once SDK reports completion.

**Exercise 3 — Forced Abort.** Throw after `ctx.replace` on source, re-read both accounts, and verify 150/50.

**Exercise 4 — CAS Conflict.** Have two threads read an entity with `@Version`; update one thread first and observe optimistic locking on the other.

**Exercise 5 — Proper Retry.** On conflict, re-read source and recompute; never retry `repository.save(stale)` with an old object.

**Exercise 6 — SDK Attempt Retries.** Create controlled contention on a test key, observing attempt counts and re-evaluated business rules.

**Exercise 7 — Marker `T9001`.** Add `ctx.insert` marker alongside both mutations; explain why insert-only matters more than `exists` + `upsert`.

**Exercise 8 — Duplicates.** Resend `T9001` after commit; return prior receipt without changing balances.

**Exercise 9 — Payload Conflict.** Send `T9001` with a different amount or target; reject without writing.

**Exercise 10 — Lost Response.** After transaction commit, simulate a client timeout; retry the same ID and verify no double transfer.

**Exercise 11 — Ambiguous Commit Design.** Build a `COMMITTED`/`REJECTED`/`UNKNOWN` state machine with a reconciliation path instead of mapping every exception to `FAILED`.

**Exercise 12 — Spring Timeout.** Test `@Transactional(timeout = ...)` vs. SDK timeout on your exact version and document actual behavior.

**Exercise 13 — Reactive Cancellation.** Use `CouchbaseTransactionalOperator` with Reactor `timeout`; observe cancellation and reconcile via marker.

**Exercise 14 — Reactive Retries.** Add outer `retryWhen`; analyze resubscription risks and conditions for safe retries.

**Exercise 15 — SQL++ Timeout.** Create a tenant/status index, run queries with and without the index in a test environment, and measure latency.

**Exercise 16 — Outbox.** Write an event in the same transaction and process it via a dispatcher with a stable `eventId`; simulate crash after publish.

**Exercise 17 — TTL.** Evaluate marker retention against HTTP/broker retry windows, proving too short a TTL causes duplicates.

**Exercise 18 — Hot Key.** Have multiple requests update the same quota guard; measure conflicts, tail latency, attempts, and transaction size effects.

**Exercise 19 — Observability.** Build a metric table covering business commits, attempts, conflicts, aborts, `UNKNOWN`, p95/p99, and reconciliation age.

**Exercise 20 — Incident Response.** Simulate an HTTP 504 where points already transferred; write a `T9001` inspection runbook and safe user response.

## 37. Self-Check Questions

1. Why does an HTTP timeout not prove a transaction rolled back?
2. How does transaction expiration differ from KV timeout?
3. How does a query timeout differ from a successful query returning 0 rows?
4. Is Spring `@Transactional(timeout)` always mapped by the Couchbase callback manager to SDK expiration?
5. Why can increasing timeouts worsen conflicts and latency?
6. Does staging mutations in a transaction mean it has committed?
7. What is an ambiguous commit, and how does it differ from a confirmed abort?
8. Why is it possible for a client to receive 504 when the database has already committed?
9. When should `UNKNOWN` be returned instead of `FAILED`?
10. Which problem does `transferId` solve that transaction atomicity alone does not?
11. Why must the same `transferId` be used when an HTTP client retries?
12. How does a `ctx.insert` marker differ from `collection.upsert` or `exists + save`?
13. How must the same `transferId` with a different payload be handled?
14. Why is not seeing a marker immediately after a lost acknowledgment insufficient to conclude rollback?
15. When can an SDK transaction attempt be re-executed?
16. When a callback retries, which data sources must be re-read?
17. Why should emails not be sent inside a transaction callback?
18. How do CAS/`@Version`, transaction conflicts, and idempotency differ?
19. Why does retrying an entity carrying a stale CAS fail to resolve optimistic locking?
20. Should `Mono.timeout`/`cancel()` be treated as confirmation of rollback?
21. What can `retryWhen` alter inside a reactive transaction?
22. Why does `Mono.when` not create atomicity automatically?
23. Is SQL++ `REQUEST_PLUS` transaction isolation?
24. Which part does a transactional outbox solve, and why must consumers still deduplicate?
25. When reading a marker via KV after a timeout, what must be considered regarding transaction visibility/cleanup?
26. What consequences result from an overly short marker TTL?
27. Does durability level replace transaction scope?
28. What role does ATR play, and why must you never delete it manually?
29. Why does a quota need a guard document when `COUNT` predicates are prone to write skew?
30. What two distinct things do forced-abort tests and response-loss tests prove?
31. When running concurrency tests, why shouldn't you assert state before all transactions finish?
32. How do attempt metrics differ from business commit metrics?
33. Should every expired/timed-out transaction be retried?
34. When must indexes/RBAC be fixed instead of retrying?
35. Which factors must be documented before publishing a production timeout policy?
36. What makes an ambiguous commit incident require manual reconciliation?

## 38. Key Takeaways

**Timeouts, conflicts, and ambiguous commits are three distinct phenomena.** Transaction expiration or KV/query timeouts concern deadlines; conflicts concern competing operations; ambiguous commits concern **lacking final evidence to confirm whether the transaction committed or not**. You cannot infer from an HTTP 504, a `Mono.timeout`, or a generic exception that all mutations rolled back.

**Retries must be classified and bounded.** The SDK may retry transaction callbacks; applications, Reactor, and clients may re-run entire commands. On every attempt, re-read state, re-check invariants, avoid stale entities/CAS, and keep external side effects out of the transaction context.

**Idempotency is mandatory whenever a command can be resent.** Assign a stable `transferId`, write an insert-only marker alongside business mutations, compare payloads before returning prior receipts, and establish a reconciliation workflow for `UNKNOWN`. For post-commit notifications, use a transactional outbox and consumer deduplication.

Finally, verify everything on **your exact Couchbase Server/SDK/Spring Data versions, bucket/scope/collection, indexes, RBAC/ATR, and timeout configuration**. Integration tests for commits, forced aborts, concurrency, duplicates, and response loss are stronger proof than any annotation or retry assumption. A sound design protects data not only when everything goes smoothly, but also preserves invariants when **networks slow down, requests collide, or commit acknowledgments fail to reach the caller**.
