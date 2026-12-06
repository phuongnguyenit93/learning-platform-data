# Transaction Scope Within a Single Shard and Across Multiple Shards

## Learning Objectives

After this lesson, learners can:

- Distinguish a **partition** inside a single database from a **shard** managed by independent databases/nodes, and identify the real ACID boundaries of each.
- Explain why multiple rows or tables **on the same shard** can usually participate in a local transaction, whereas an operation spanning **multiple shards** is not automatically atomic.
- Design shard keys, routing strategies, and aggregate boundaries so most business operations stay within a single shard.
- Compare **distributed transactions/2PC/XA**, **sagas**, **transactional outbox**, idempotency, and reconciliation on consistency, availability, and operational complexity.
- Write Java/JDBC flows for local transactions and explain why calling `commit()` on two connections does not form a shared transaction.
- Analyze partial failures, timeouts, retries, isolation, global constraints, and recovery testing in distributed storage systems.

## 1. The Core Problem: One Business Action, Multiple Storage Locations

A Java e-wallet application serves millions of customers. To scale, the system splits data by `tenant_id` or `account_id` across multiple shards. When transferring money between two accounts on the **same shard**, one database engine can update both balances in **one transaction**. Yet when the two accounts live on **two different shards**, the application cannot assume those two SQL statements form one transaction merely because they run inside the same Java method.

Suppose transferring 100 units from A on shard 1 to B on shard 2:

```text
Shard 1: UPDATE account A SET balance = balance - 100;
Shard 1: COMMIT;  -- Debit acknowledged.

Shard 2: UPDATE account B SET balance = balance + 100;
Shard 2: COMMIT;  -- What if the connection fails before this step?
```

Suppose shard 1 commits successfully while shard 2 drops connectivity and misses the credit. The system entered a **partial success** state: total balances diverge until compensated or recovered. Calling `rollback()` on shard 2 cannot undo an already-committed debit on shard 1.

In the `DATA_PERSISTENCE_FUNDAMENTALS` module, understanding this limit bridges ACID transactions, isolation, concurrency control, connections, durability, data modeling, and Java persistence boundaries with the reality of scaling databases across multiple nodes.

**Design question:** must a business invariant be enforced within **one local transaction**, or does it require a **coordination protocol across multiple storage resources**?

## 2. Terminology: Partition Does Not Always Mean Independent Shard

### 2.1. Partitions Inside One DBMS

A PostgreSQL table can be divided into **partitions** by time range, tenant, or another key. If all partitions reside under **the same PostgreSQL database instance** managed by its transaction manager, one transaction can modify multiple partitions and commit atomically via database mechanics.

Rows sitting in **two table partitions** do not turn an operation into a distributed transaction. For example, a PostgreSQL statement touching two partitions of a `PARTITION BY RANGE` table still belongs to a single normal database transaction when one engine manages both partitions.

### 2.2. Shards Are Ownership/Transaction Boundaries

In common sharding architectures, each **shard** owns a data subset with its own commit, replication, and failure lifecycle. Shards can run on separate database instances or clusters. A JDBC connection bound to shard 1 cannot atomically `COMMIT` shard 2 on its own.

```mermaid
flowchart TB
    Client[Java Application] --> Router[Shard Router]
    Router --> S1[Shard 1: tenants A–F]
    Router --> S2[Shard 2: tenants G–M]
    Router --> S3[Shard 3: tenants N–Z]
    S1 --> P1[(Data + WAL of shard 1)]
    S2 --> P2[(Data + WAL of shard 2)]
    S3 --> P3[(Data + WAL of shard 3)]
    Note[Local transactions cover only resources managed by one shard/engine]
    Router -.-> Note
```

Diagram for illustration only: alphabetical splitting is an easy-to-follow example, not a recommendation for real workloads. Some **distributed SQL** systems support multi-partition/shard transactions via a transaction coordinator and internal protocols; clients may use a single transaction API, yet **cost and guarantee scope** remain governed by the distributed implementation—not every shard automatically gains cluster-wide ACID.

| Term | Meaning | Relationship to transactions |
| --- | --- | --- |
| **Partition** | Logical/physical splitting of a table by key/condition | May still belong to a single transaction manager |
| **Shard** | Ownership unit for a data subset, typically with its own database/leader/replicas | A local transaction normally does not span other shards |
| **Replica** | Copy of a shard's data for fault tolerance or reads | Replica lag does not create distributed transactions; affects read freshness |
| **Coordinator** | Component orchestrating a workflow/transaction across participants | Needs durable state logging and recovery |
| **Participant** | Database/shard taking part in a distributed operation | Responsible for preparing, committing, or running a saga step |

**Do not infer transaction scope from directory names, tables, database URLs, or JVM count.** Identify **how many independent transaction managers** participate and the specific system's commit contract.

## 3. Shard Keys Determine How Often Local Transactions Suffice

### 3.1. Co-Location: Data Transacting Together Should Share a Shard

In a SaaS app, if a tenant's orders, order items, and internal payment methods update together, making `tenant_id` part of the **shard key** keeps most use cases on a single shard.

```text
tenant_42
  orders      -> shard 2
  order_items -> shard 2
  inventory   -> shard 2 (if inventory is owned per tenant)

tenant_99
  orders      -> shard 7
  order_items -> shard 7
```

When all updated records sit on the same shard and **are managed by one database transaction**, a single `BEGIN`/`COMMIT` works. If inventory is a **system-wide shared resource** rather than tenant-owned, sharding orders by tenant will not keep stock reservations on one shard. Shard keys must reflect **aggregates and invariants**, not just row dispersion.

### 3.2. Pros and Cons of Key Choices

| Shard key | Strengths | Risks |
| --- | --- | --- |
| `tenant_id` | Easy co-location of intra-tenant operations, clean permission isolation | Large tenants create hot shards; cross-tenant transactions are cross-shard |
| `account_id` | Distributes load by account | Transfers between two accounts are usually cross-shard |
| `order_id` | Spreads orders, fast lookup by order ID | Aggregating per customer/tenant may fan out |
| `created_at` / time bucket | Helpful for event data, retention, and time-based purging | Tends to create hot partitions on the latest interval; workflows can span periods |

The shard key affects **routing, indexes, uniqueness, joins, data locality, rebalancing, and transactions**. Adding shards does not relieve an overheated shard if all traffic hits the same key.

### 3.3. Routing Must Be Stable and Enforce Authorization

Java abstraction:

```java
import java.util.UUID;
import javax.sql.DataSource;

interface ShardRouter {
    DataSource dataSourceForTenant(UUID tenantId);
}
```

The application obtains `tenantId` from an **authenticated/authorized** context rather than trusting an arbitrary tenant ID sent by a client to access someone else's data. Even after routing, queries on shard A must still constrain `tenant_id` (and use database roles/Row Level Security where appropriate) so tenant B's data is never mixed up.

In practice, routers may use consistent hashing, a `tenant→shard` mapping table, or a metadata service. When **migrating tenants across shards**, routers and writers must agree on epochs/generations or ownership handoff protocols; otherwise two app instances can write to both old and new shards, causing divergence.

## 4. Single-Shard Transactions: ACID at One Commit Point

Suppose two accounts belong to the same tenant and reside on one PostgreSQL shard. The database manages both records in the **same transaction**:

```sql
CREATE TABLE account (
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL,
    balance NUMERIC(18, 2) NOT NULL
        CHECK (balance >= 0),
    PRIMARY KEY (tenant_id, account_id)
);

-- Two accounts in the same tenant/shard.
-- Illustrative data; UUIDs must be replaced with valid test identifiers.
```

Inside a local transaction:

```sql
BEGIN;

UPDATE account
SET balance = balance - 100.00
WHERE tenant_id = :tenant_id
  AND account_id = :from_id
  AND balance >= 100.00;
-- Must verify exactly 1 row was updated.

UPDATE account
SET balance = balance + 100.00
WHERE tenant_id = :tenant_id
  AND account_id = :to_id;
-- Must verify exactly 1 row was updated.

COMMIT;
```

The `:tenant_id` syntax here is an **illustrative placeholder**, not native `psql` syntax. In JDBC, use `?` with `PreparedStatement`. If either step updates 0 rows or throws an exception, `ROLLBACK` instead of `COMMIT`. Sharing one connection/transaction ensures debit and credit succeed together or both roll back under PostgreSQL's ACID contract.

### 4.1. Local ACID Does Not Solve Every Invariant Automatically

- **Atomicity:** commits/rolls back both changes within the **same engine**.
- **Consistency:** database enforces declared constraints; complex business invariants still need proper code, locking, and isolation.
- **Isolation:** `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` behave differently; e.g., touching two rows in opposite orders across concurrent threads can still deadlock.
- **Durability:** acknowledged commits carry guarantees per the shard's WAL, replication, and storage configuration. Durability does not equal backups or synchronous propagation to every replica.

To curb deadlocks, establish a consistent operation/lock ordering for opposing transfer directions. To avoid re-processing a money transfer after a dropped response, store a `transfer_id` or idempotency key with a unique constraint, rather than relying solely on valid `UPDATE` statements.

### 4.2. Java/JDBC Example: Picking the Right Shard and Using One Connection

The example below illustrates a local PostgreSQL flow. `ShardRouter` resolves the `DataSource` by `tenantId`; both writes share **the same `Connection`**, check affected row counts, and roll back on unmet conditions. Assumes source and destination accounts were verified to belong to the same tenant and monetary amounts follow system rounding/currency rules.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class LocalTransferService {
    private final ShardRouter router;

    public LocalTransferService(ShardRouter router) {
        this.router = router;
    }

    public void transfer(
            UUID tenantId, UUID fromId, UUID toId, BigDecimal amount)
            throws SQLException {
        if (tenantId == null || fromId == null || toId == null
                || amount == null || amount.signum() <= 0
                || fromId.equals(toId)) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        DataSource shard = router.dataSourceForTenant(tenantId);
        try (Connection connection = shard.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int debited = updateBalance(
                        connection,
                        "UPDATE account SET balance = balance - ? "
                        + "WHERE tenant_id = ? AND account_id = ? "
                        + "AND balance >= ?",
                        amount, tenantId, fromId, amount);

                if (debited != 1) {
                    throw new IllegalStateException(
                            "Source not found or insufficient balance");
                }

                int credited = updateBalance(
                        connection,
                        "UPDATE account SET balance = balance + ? "
                        + "WHERE tenant_id = ? AND account_id = ?",
                        amount, tenantId, toId, null);

                if (credited != 1) {
                    throw new IllegalStateException(
                            "Destination account not found");
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }

    private static int updateBalance(
            Connection connection, String sql, BigDecimal amount,
            UUID tenantId, UUID accountId, BigDecimal minimum)
            throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, amount);
            statement.setObject(2, tenantId);
            statement.setObject(3, accountId);
            if (minimum != null) {
                statement.setBigDecimal(4, minimum);
            }
            return statement.executeUpdate();
        }
    }
}
```

**Scope of example:** it demonstrates using one transaction on one shard, **not** a complete financial-service implementation. It omits ledger/idempotency keys, fees, limits, approvals, fraud controls, and uncertain-commit retries. In production, insert `transfer_id` into a ledger table with `UNIQUE (tenant_id, transfer_id)` **inside the same transaction** so resending a processed request never debits twice.

Additional rules:

- Avoid holding connections/transactions open during external API calls or user waits.
- With Spring `@Transactional`, verify the transaction manager and JDBC repositories actually bind to **the chosen shard's `DataSource`**. An annotation on a service does not merge two arbitrary `DataSource`s into one transaction.
- `COMMIT` outcomes can be **unknown** if connectivity drops while receiving the response: the DB may have committed even though the client sees an error. Never blindly retry by issuing a fresh debit; look up by idempotency key first.
- With multiple shards, tenant routing can shift during resharding. Transactions must pin to a definite shard-ownership epoch for their lifetime.

## 5. Cross-Shard Transactions: You Cannot Simply Open Two JDBC Connections

Suppose account A sits on shard 1 and B sits on shard 2:

```java
// WRONG EXAMPLE: does not create an atomic transfer across two shards.
try (Connection a = shard1.getConnection();
     Connection b = shard2.getConnection()) {
    a.setAutoCommit(false);
    b.setAutoCommit(false);

    // execute debit on a
    // execute credit on b

    a.commit();
    b.commit(); // May fail after a already committed!
}
```

Two `Connection`s hold **two separate local transactions**. `a.commit()` and `b.commit()` do not combine into an atomic operation. Even wrapping both in one `try` block or adding `@Transactional` on the Java method still requires identifying the real transaction coordinator.

### Possible Outcomes

| Shard 1 state | Shard 2 state | Result |
| --- | --- | --- |
| Uncommitted, rolled back | Uncommitted, rolled back | No transfer occurred |
| Debit committed | Credit committed | Both sides persisted, yet an asynchronous observation window may exist |
| Debit committed | Credit not committed | **Partial success**, requires recovery/compensation |
| Debit commit unknown | Credit committed | Client cannot tell from connection error alone; needs reconciliation |
| Debit committed | Shard 2 unreachable long-term | Simple app code cannot guarantee both instant consistency and infinite availability |

The difference between a **known failure** and an **unknown outcome** is critical: timeouts do not prove the operation never happened. That is why global transaction IDs, durable state, idempotent operations, and recovery tooling are mandatory.

## 6. Two-Phase Commit (2PC): Prepare First, Decide Together

**Two-phase commit (2PC)** uses a coordinator to orchestrate participants so they prepare before finalizing a shared commit/abort decision.

### Phase 1 — Prepare

1. The coordinator starts a unique global transaction ID.
2. Shards apply changes inside local transactions without **publishing the final commit**.
3. The coordinator sends **PREPARE** to each participant.
4. Participants confirm readiness and durably log what is needed to obey the final decision, or reject prepare.

### Phase 2 — Commit or Abort

- If **all** participants report prepared, the coordinator durably writes the **COMMIT decision** and sends commit to all participants.
- If any participant cannot prepare, the coordinator decides **ABORT/ROLLBACK** and sends rollback commands.
- If links drop after the decision, the coordinator must **replay the decision** so stalled participants complete.

```mermaid
sequenceDiagram
    participant App as Java Application
    participant Coord as 2PC Coordinator
    participant S1 as Shard 1
    participant S2 as Shard 2
    App->>Coord: Global transaction T
    Coord->>S1: Execute debit, PREPARE T
    S1-->>Coord: PREPARED
    Coord->>S2: Execute credit, PREPARE T
    S2-->>Coord: PREPARED
    Coord->>Coord: Durably log COMMIT T decision
    Coord->>S1: COMMIT T
    Coord->>S2: COMMIT T
    S1-->>Coord: Committed
    S2-->>Coord: Committed
    Coord-->>App: Done
```

### 6.1. The Cost of 2PC

2PC can protect **atomic commit** across participants when both coordinator and participants obey the protocol. Yet it carries costs:

- Extra network round-trips and durable logging by coordinator and participants.
- **Prepared** transactions can hold resources and locks, blocking other transactions while awaiting the decision.
- Coordinator loss at a critical moment can leave transactions **in-doubt**; participants must wait for recovery/re-coordination and cannot unilaterally guess commit.
- Atomic commit **does not automatically guarantee a globally isolated read snapshot**. Check the system's isolation/distributed serializability contract separately.
- Network issues reduce **availability**, especially when participants are prepared and cannot receive the decision.

**2PC does not mean transient unsynchronized states can never be observed across individual shards.** It aims for consistent commit/abort decisions post-recovery, whereas individual read paths or isolation modes may still behave differently. If the application requires observing one atomic global state across distributed reads, pick a platform providing that exact read/transaction contract.

### 6.2. PostgreSQL Prepared Transactions Are a Building Block, Not a Coordinator

PostgreSQL provides `PREPARE TRANSACTION`, `COMMIT PREPARED`, and `ROLLBACK PREPARED` when prepared transactions are enabled. Example **for syntax illustration only**, do not run in production:

```sql
-- On a test shard, with max_prepared_transactions configured.
BEGIN;
UPDATE account SET balance = balance - 100.00
WHERE tenant_id = '22222222-2222-2222-2222-222222222222'
  AND account_id = '11111111-1111-1111-1111-111111111111'
  AND balance >= 100.00;
-- Only PREPARE after verifying conditions and actual updated rows.
PREPARE TRANSACTION 'transfer-T123-shard1';

-- Once coordinator decides globally and durably logs the decision:
COMMIT PREPARED 'transfer-T123-shard1';
-- Or if aborting:
-- ROLLBACK PREPARED 'transfer-T123-shard1';
```

`PREPARE TRANSACTION` moves the transaction to **prepared**; it is not yet committed and may continue holding locks. Never run both commit and rollback for the same ID. In practice, use unique IDs, durable coordinator decision logs, and **in-doubt transaction** resolution workflows—never coordinate shards via ad-hoc manual scripts.

PostgreSQL's `max_prepared_transactions` may be disabled by default in some deployments; cloud/managed services may disallow or restrict it. Check the storage service's specific contract. Inspect prepared transactions via `pg_prepared_xacts`; **never arbitrarily commit/rollback unowned prepared transactions** during an incident.

### 6.3. XA/JTA in Java and Common Misconceptions

In the Java ecosystem, **JTA** defines transaction coordination APIs, and `XAResource`/`XADataSource` can join distributed protocols when supported by drivers, resource managers, and transaction managers. Platforms like Jakarta EE or dedicated transaction managers can coordinate two XA resources.

However:

- Spring `@Transactional` on a standard `DataSourceTransactionManager` **does not provide XA** across two shards.
- Two `DataSource`s, even both PostgreSQL, do not form a global transaction automatically.
- Cloud databases or connection proxies may be **incompatible** with prepared transactions/XA.
- The coordinator requires durable logs, restart recovery, timeouts, monitoring of prepared transactions, and explicit operational procedures.

When 2PC is needed, adopt an **end-to-end verified** stack (transaction manager, XA drivers, database config, operational recovery); never hand-roll half a coordinator inside a Java service and call it atomic.

## 7. Saga: Multiple Local Transactions, Consistency via Workflow

Not every system wants or can hold prepared transactions across multiple databases. A **Saga** decomposes a large business flow into **committed local transactions**, each followed by a next step and, when appropriate, a **compensating action** if the workflow cannot finish.

Example cross-shard asset transfer using a controlled workflow:

1. **Reserve/Debit on shard A:** write a `PENDING` transfer record and hold/debit funds with an idempotent `transfer_id`.
2. **Credit on shard B:** credit exactly once keyed by `transfer_id`.
3. **Finalize on shard A:** mark the transfer completed using the same `transfer_id`.
4. If the credit step cannot complete after retries and is confirmed not to have occurred, **compensate** on A via a business refund and record `COMPENSATED`.

```mermaid
flowchart TD
    A[TransferRequested T123] --> B[Shard A: reserve/debit and outbox]
    B --> C[Shard B: idempotent credit]
    C -->|Success| D[Shard A: finalize COMPLETED]
    C -->|Transient error| E[Retry with backoff and same transfer_id]
    E --> C
    C -->|Cannot complete per policy| F{Verified credit never occurred?}
    F -->|Not yet verified| G[PENDING_RECONCILIATION]
    F -->|Definitely not credited| H[Shard A: compensate held/debited funds]
    H --> I[COMPENSATED]
```

**Sagas do not provide instant atomicity like a single ACID transaction.** Between step 1 and step 2, a temporarily unbalanced state can exist; define clearly what `PENDING` means, what users see, processing SLAs, intermediate errors, and reconciliation.

### 7.1. Compensation Is Not a Database Rollback

An already-committed transaction on shard A **cannot be undone via ordinary `ROLLBACK`** afterward. Compensation is **a new business transaction** that can also fail.

Examples:

- A reserved order can be compensated via **release reservation**, if not yet consumed.
- Sending an email cannot perfectly "un-read" an already delivered email.
- Money sent to a third party may require a **refund transaction** with its own accounting entries and logs, rather than blindly flipping a sign on `UPDATE` and skipping compliance/business checks.
- If a timeout leaves the credit step's outcome unknown, **do not compensate immediately**, risking both refunding on A and crediting on B.

Therefore, sagas require a **state machine**, durable IDs, execution history, retry policies, and error classification. Compensations must be idempotent and observed like real business actions.

### 7.2. Orchestration vs. Choreography

| Coordination style | Description | Pros | Risks |
| --- | --- | --- | --- |
| **Orchestration** | A saga coordinator persists state and directs each step | Easy to view overall progress, retries/timeouts, and transitions | Coordinator must be durable to avoid becoming an unrecoverable weak point |
| **Choreography** | Services react to events emitted by prior steps | Reduces coupling to a central coordinator | Easy to lose global visibility, create event loops, hard to reconcile and debug |

A saga coordinator must not hold database transactions open across network calls. Instead, it **persists workflow state** so processing resumes after Java restarts. In choreography, event delivery and consumer handlers must also be designed for at-least-once delivery and idempotency.

## 8. Transactional Outbox: Linking Local Commits to Reliable Messaging

Suppose shard A commits a funds hold and then Java calls a message broker to notify shard B:

```text
BEGIN on shard A
UPDATE account ...
COMMIT on shard A
publish TransferReserved(T123) to broker
```

If Java crashes **after commit and before publish**, shard B misses the message. If Java publishes before commit, shard A may roll back and shard B processes an event lacking any committed source change.

The **transactional outbox** pattern closes this gap by writing an event record in the **same local transaction** as the business change:

```sql
-- Illustrative model on a PostgreSQL shard.
CREATE TABLE transfer_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    transfer_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

BEGIN;
-- UPDATE account ...;
-- INSERT transfer_ledger ...;
INSERT INTO transfer_outbox (
    event_id, tenant_id, transfer_id, event_type, payload)
VALUES (?, ?, ?, 'TransferReserved', ?::jsonb);
COMMIT;
```

This SQL **illustrates parameter binding**: `?` is a JDBC placeholder, not raw `psql` syntax. `UPDATE` and `INSERT transfer_ledger` mark where business logic belongs; production code must verify predicates, affected row counts, and idempotency keys.

The outbox worker then:

1. Claims unpublished events in suitable order using claim/lease controls.
2. Publishes to the broker with stable `event_id` and `transfer_id`.
3. Marks published after receiving broker acknowledgment per contract.
4. Retries errors with backoff, alerts, and dead-letter/reconciliation on exhaustion.

**An outbox does not automatically yield end-to-end exactly-once.** If the worker publishes successfully yet dies before setting `published_at`, the event can be re-sent. Consumers on shard B must **deduplicate by event/business ID** and apply updates idempotently in the same transaction as data changes.

### 8.1. Inbox/Deduplication on the Receiving Shard

Example table on shard B:

```sql
CREATE TABLE processed_transfer_event (
    event_id UUID PRIMARY KEY,
    transfer_id UUID NOT NULL UNIQUE,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

A properly built consumer executes, **within one transaction on shard B**:

1. Insert/check dedup key guarded by a unique constraint.
2. If already processed, skip crediting a second time.
3. If new, validate `transfer_id`, destination account, payload, and state, then credit.
4. Commit the dedup record and balance update **together**.

If crediting fails, the dedup record rolls back too; if the transaction commits while the broker ACK drops, redelivery detects the processed event and skips repeating side effects. **Never rely solely on `SELECT exists` followed by `INSERT` in two separate transactions** for dedup, because concurrent consumers can both observe "not found."

In practice, `event_id` and `transfer_id` serve different roles: one transfer may emit **multiple stage events**. Do not put `UNIQUE(transfer_id)` on a shared inbox across all event types if a workflow legitimately processes multiple events per transfer; use an appropriate dedup key such as `(transfer_id, event_type, step_version)`. The table above assumes **one unique credit event per transfer**.

### 8.2. Java Orchestration at the Business Contract Level

A domain/application design does not hold two connections open while waiting on the network:

```java
import java.util.UUID;

enum TransferState {
    REQUESTED, RESERVED, CREDITED, COMPLETED,
    COMPENSATING, COMPENSATED, NEEDS_RECONCILIATION
}

record TransferCommand(
        UUID transferId,
        UUID sourceAccount,
        UUID destinationAccount,
        long amountMinorUnits) {}

interface LocalDebitPort {
    // Debit/reserve and outbox within the source shard's transaction.
    void reserveOnce(TransferCommand command);
}

interface LocalCreditPort {
    // Credit and inbox dedup within the target shard's transaction.
    void creditOnce(TransferCommand command);
}

interface TransferSagaStore {
    // State must be persisted durably with version/compare-and-set.
    TransferState stateOf(UUID transferId);
    void transitionOnce(
            UUID transferId, TransferState expected, TransferState next);
}
```

This is a **design contract**, not a full saga engine. Ports need adapters enforcing transactions, constraints, timeouts, and retries on the right shards. Also handle state conflicts, late events, missing messages, replays, retry caps, authorization, and audits. Never call `creditOnce()` synchronously and assume the coordinator completes if the host crashes mid-flight; back it with **durable state storage and durable task handoff**.

### 8.3. State Machines, Not Just Boolean Flags

A single `transfer(status='PENDING')` row usually cannot tell whether debit ran, credit ran, or reconciliation is pending. State records need:

- `transfer_id` or request idempotency key.
- Per-step state, version, attempt count, next retry time, and timestamps.
- References to ledger entries/event IDs for reconciliation.
- Final outcome and failure reason (processed vs. indeterminate).
- Claim/lease mechanism so two workers do not orchestrate the same step concurrently.

Transition state only via **compare-and-set/optimistic locking** or proper locks. A workflow already `COMPLETED` must never regress to `PENDING` from an old retry event.

## 9. Choosing 2PC vs. Saga by Invariants and Operations

| Criterion | 2PC / distributed transaction | Saga / local transactions |
| --- | --- | --- |
| Primary promise | Coordinates atomic commit/abort across participants | Each step commits atomically locally; workflow completes across steps |
| Intermediate state | Participants may hold prepared state/locks; read behavior depends on isolation | Intermediate states can be visible; must define `PENDING` |
| When one shard is unreachable | Can block commit/recovery progress | Can retry, pause, or compensate per policy |
| Latency | Extra round-trips, prepare, and durable logs | Workflows may span seconds/minutes without holding DB locks open |
| Recovery mechanism | Coordinator logs, resolution of in-doubt transactions | Saga store, outbox/inbox, retries, compensation, reconciliation |
| Best fit | Invariants needing strict atomic commit on a genuinely supporting stack | Business flows expressible as steps and compensations |
| Key risks | Blocking, prepared locks, missing XA/2PC support | Flawed compensations, duplicate events, prolonged intermediate states |

**Neither wins universally.** An operation requiring atomic commit across two write sources may need DBMS-supported distributed transactions; an order–payment–shipping flow typically touches external APIs and fits state machines/sagas better. When invariants forbid temporary states and the platform lacks real multi-shard transactions, **co-locate the data or change ownership models** instead of trying to patch over it with retries.

## 10. Invariants Hard to Enforce Across Multiple Shards

### 10.1. Unique Constraints Typically Apply Within One Shard

Suppose each shard has:

```sql
CREATE TABLE customer (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    email TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id),
    UNIQUE (tenant_id, email)
);
```

If **all customers of a tenant always reside on the same shard**, `UNIQUE (tenant_id, email)` on that shard enforces uniqueness **within the tenant**. Yet if the business requires "globally unique email **across the system**" where the same email could land on different shards, local shard constraints **are insufficient**.

Options:

- Place all records sharing the uniqueness scope on the same shard if feasible.
- Maintain a **global unique-key registry/ownership service** claiming keys upfront with clear commit/recovery rules.
- Use a distributed database **genuinely supporting global unique constraints** per its contract.
- Refine the business requirement to "unique per tenant" if that is the real bound, avoiding unnecessary global constraints.

Running `SELECT email` across all shards first and then `INSERT`ing into one shard **is unsafe** under concurrency: two requests can both see "not found" and both insert. Fan-out reads cannot replace uniqueness arbitration under concurrent writers.

### 10.2. Foreign Keys and Cross-Shard Relationships

A standard foreign key in one database enforces that `order_item.order_id` references a valid order. When `order_item` and `order` live on independent shards, do not expect a local `FOREIGN KEY` to verify existence on another shard.

If relations always commit and delete together, prefer co-location. Otherwise define **eventual referential integrity** rules:

- Validate ownership and existence at the authoritative source when creating references.
- Record intermediate states when source updates have not arrived yet.
- Run reconciliation to detect orphan references and decide to fix, compensate, or alert.
- Define source-deletion policies: tombstones, delete events, delayed purge until downstream confirms.

Never call a remote existence check a "strong foreign key" if concurrent creates/deletes leave race windows.

### 10.3. Counters, Quotas, and Aggregate Bounds

Limits like "only N tickets across the entire platform" or "total approved spend must not exceed X" protect an **aggregate invariant**. If shards keep local counters without a transaction/allocator protecting that invariant, two shards can concurrently oversubscribe the limit.

Common options:

1. **Single quota owner:** all quota reservations conditionally update one row/counter on one designated shard.
2. **Pre-allocated token/quota budgets:** grant finite slices to each shard with reallocation/reclamation protocols and reconciliation; reduces cross-shard transactions at higher management complexity.
3. **Supported distributed transactions:** when updating multiple places atomically is mandatory and engine-supported.
4. **Rescope the invariant:** use per-tenant quotas if business rules allow.

An eventually consistent counter cache or summary table works for **advisory display**, never as the final quota gate without arbitration.

## 11. Isolation: Atomic Commit Does Not Mean Cluster-Wide Serializability

Suppose two shards both run local `SERIALIZABLE` transactions. Two distributed workflows can concurrently read conditions on shard A and shard B and then write to opposite shards. Without a **global conflict and ordering protocol**, individual shard serializability does not prove the overall multi-shard history is serializable.

### Distinguishing Three Commitments

| Commitment | Question it answers | What is NOT guaranteed |
| --- | --- | --- |
| **Local atomicity** | Do operations on one shard commit or roll back together? | That other shards also commit |
| **Distributed atomic commit** | Do participants reach the same commit or abort decision after recovery? | That distributed transactions are isolated as if serial |
| **Distributed serializability** | Does the multi-shard schedule correspond to a valid serial order? | That clients always read latest data from every replica/region if stale policies apply |

Cluster-wide consistent snapshot reads may need **timestamps/transaction coordinators**, data versioning, and matching replication protocols. A `SELECT` on shard A's read replica followed by shard B's primary can observe two different moments in time.

### Read-Your-Writes After Commit

After writing on shard A, reading from a replica of that same shard can see stale data due to replication lag. If the use case promises **read-your-writes**:

- Route post-write reads to the committed leader/primary, or
- Carry the commit position/LSN/version and read a replica only once it caught up to that floor.

Never use `Thread.sleep(1000)` assuming replicas synced. Moreover, if a transfer saga is still `PENDING`, display that status rather than inferring `COMPLETED` from one changed balance.

### Timeouts and Unknown Transaction Outcomes

A `COMMIT` or message send can succeed on the server while the response drops on the network. A timed-out client **cannot distinguish with certainty** among:

- Request never reached the server;
- Server executed but did not commit;
- Server committed and only the acknowledgment was lost.

Therefore every operation with side effects needs a **stable ID** and a status-read path for reconciliation. Never blindly retry the whole workflow with a new transfer ID, risking duplicate debits/credits or events.

## 12. Retries, Idempotency, and Error Detection in Java

### 12.1. A Retry Is Safe Only When Repeated Execution Has Valid Semantics

Errors include network timeouts, PostgreSQL `40001` (serialization failure), `40P01` (deadlock), unique violation `23505`, availability errors, or "coordinator unsure if participant committed." They **must not all be handled identically**:

| Error | Suggested handling |
| --- | --- |
| Serialization failure / deadlock in a local transaction | Roll back and retry **the whole transaction** with limits and backoff |
| Unique constraint from existing idempotency key | Query the prior request's outcome; never start a new transaction |
| Lost commit acknowledgment | Query by business ID/coordinator; never assume "not committed" |
| Shard unavailable | Keep workflow `PENDING`, retry per policy, alert and reconcile |
| Participant already wrote, next step failed permanently | Evaluate compensation or manual review; never pretend a committed transaction rolled back |
| Validation or missing authorization | Return business error; **do not retry** like an infrastructure glitch |

Idempotency must be enforced **at the write target**, not just via frontend cache keys. A ledger with `UNIQUE(transfer_id, step_name)` or a consumer inbox with a unique event key written **in the same transaction** as balance/stock updates prevents concurrent duplicates at the right boundary.

### 12.2. Example Interface Handling Requests with a Stable ID

```java
import java.math.BigDecimal;
import java.util.UUID;

public record TransferRequest(
        UUID transferId,
        UUID sourceAccount,
        UUID destinationAccount,
        BigDecimal amount) {}

public enum TransferOutcome {
    ACCEPTED, PENDING, COMPLETED,
    REJECTED, NEEDS_RECONCILIATION
}

public interface TransferApplicationService {
    // Same transferId and same payload must have idempotent semantics.
    TransferOutcome submit(TransferRequest request);
    TransferOutcome status(UUID transferId);
}
```

This is an **application contract**, not a full implementation. HTTP APIs can accept `POST /transfers` with an idempotency key and return `PENDING` when the workflow is not yet finalized. A status query endpoint lets clients check results without re-submitting under a new ID.

If the same `transferId` arrives with a **different payload**, reject or apply conflict policy rather than silently returning an earlier request's result. Store a request hash or source/target/amount alongside the idempotency record in the same transaction.

### 12.3. Never Hold a Transaction Open Across Cross-Shard HTTP Calls

The following looks tidy yet is dangerous:

```java
// ANTI-PATTERN: local transaction holds locks while waiting on remote service.
@Transactional
public void transfer(/* ... */) {
    debitLocalAccount();
    remoteCreditService.credit(); // HTTP timeout leaves write state unknown.
    markCompleted();
}
```

`debitLocalAccount()`'s DB transaction holds connections/locks across the network wait and may roll back after the remote service committed. Spring `@Transactional` on a local transaction manager **does not enlist HTTP calls into the same transaction**. A better design closes the local transaction in `PENDING`/outbox state and lets a saga worker execute the remote step idempotently.

## 13. Resharding: Moving Data Is an Ownership Transaction

A tenant may be moved from shard A to B for load balancing. Copying rows is not enough: the application may keep writing to shard A while copying runs.

Controlled process:

1. Version `tenant → shard` metadata with an ordered **generation/epoch**.
2. Copy and reconcile data up to a defined checkpoint.
3. Catch up new changes via CDC/logs or a supported cutover mechanism.
4. Transfer write authority to the new shard using a **fencing token/epoch**; old writers must be rejected or rerouted.
5. Verify counts, unique keys, ledgers, outboxes, and `PENDING` workflows before deleting old data.

If routers cache `tenant→shard` without epoch/TTL bounds, a stale instance can keep writing to the old shard after cutover. **Dual-writing** to both shard A and B is not automatically safe: the exact same atomic-commit problem reappears between both targets. Use purposefully designed migration/CDC/fencing mechanics rather than treating duplicated `INSERT`s as a transaction.

For sagas in flight during resharding, specify whether open workflows finish on the old shard, drain prior to cutover, or migrate states under control. Never swap `ShardRouter` arbitrarily mid-flight while ignoring record idempotency and ownership.

## 14. Operations: What to Measure So "Slow" Isn't Mistaken for "Lost Transaction"?

In a single-database system, monitor transaction duration, WAL, lock waits, and connection errors. With multiple shards, add **end-to-end correlation IDs** and coordinator/workflow metrics.

### 14.1. Metrics and Tracing

| Observation group | Metrics / views | Why needed |
| --- | --- | --- |
| Routing | Local vs. cross-shard ratio, route misses, shard mapping epoch | Verify whether the shard key actually minimizes distributed transactions |
| Local transactions | Commit/rollback rates, p95 duration, deadlocks, serialization failures | Catch a bottlenecked shard or long lock holds |
| 2PC | Prepared/in-doubt counts, age, coordinator decision backlog, resolve latency | Catch stalled participants holding locks |
| Saga | `PENDING` age, retry counts, `COMPENSATING`, `NEEDS_RECONCILIATION` | Surface workflows not reaching terminal state |
| Messaging | Outbox backlog, publish delay, inbox duplicates, event delivery lag | Spot stalled or looping event streams |
| Replication | Apply/replay lag, commit position, failovers | Guard read-your-writes and freshness |
| Shard health | Connection pools, CPU, I/O, lock waits, data size, hot tenants | Prevent router hotspots or capacity exhaustion |
| Reconciliation | Ledger mismatch rate, items stuck past SLA, manual resolution outcomes | Ensure final truth isn't just "the worker ran" |

Attach `transfer_id`, `saga_id`, `event_id`, `shard_id`, and `tenant_id` in **permitted forms** to structured logs/traces. Avoid logging card numbers, passwords, tokens, sensitive payloads, or detailed customer PII. Never treat a trace span as commit truth; commit state must be persisted per database/coordinator protocol.

### 14.2. PostgreSQL: Observing Prepared Transactions When Used

```sql
SELECT gid, prepared, owner, database
FROM pg_prepared_xacts
ORDER BY prepared;
```

Long-lived prepared transactions hold locks and impede vacuum and transaction-ID wraparound maintenance. Operators must match global IDs against durable coordinator decision logs to resolve accurately. **Never blindly roll back all old prepared transactions by age** without knowing the commit decision: you could corrupt a valid global transaction.

For sagas, periodic reconciliation jobs find workflows stuck in intermediate states, verify which steps took effect on each shard using **durable IDs**, and retry, compensate, or escalate. Reconciliation is part of correctness, not merely a post-incident cleanup tool.

## 15. Testing Distributed Transactions Must Intentionally Inject Partial Failures

Unit tests covering only a happy path cannot prove distributed system correctness. Deliberately pause, delay, or fail individual steps in test environments.

| Scenario | Fault injection point | What to assert |
| --- | --- | --- |
| Local transaction rollback | Same-shard credit matches 0 rows after debit | Debit rolls back; total funds unchanged |
| Local commit lost acknowledgment | Server commits, connection drops before client gets reply | Retry with same `transfer_id` does not double-credit |
| Naïve cross-shard commit | Shard A commits, shard B fails commit | Test catches partial-success state instead of reporting completion |
| 2PC prepare failure | Shard B fails to prepare | Coordinator aborts and neither participant commits |
| 2PC coordinator disconnect | Both participants `PREPARED` | Coordinator recovers from durable log and enforces decision |
| 2PC lost commit ACK | Participant committed while ACK dropped | Safe decision retry; never flips decision |
| Saga failure before publish | Local step + outbox committed, process crashes | Restarted worker still publishes outbox event |
| Saga duplicate publish | Broker accepts event, publisher dies before marking ACK | Inbox dedup blocks duplicate credit |
| Saga out-of-order events | `Completed` arrives before `Reserved` | State machine neither regresses nor mis-credits |
| Saga compensation error | Credit confirmed absent; refund fails transiently | Stays `COMPENSATING` and retries; never falsely claims compensated |
| Unknown outcome | Credit times out, commit status unknown | Enters `NEEDS_RECONCILIATION`, looks up by ID before compensating/retrying |
| Replica lag | Primary commits, read hits stale replica | Read-your-writes contract holds |
| Resharding cutover | One instance holds old routing epoch | Old writer fenced or rerouted; no uncontrolled dual-write |

### 15.1. Designing Controlled Execution Schedules

For local transactions, use **two independent connections** and latches/barriers to test contention rather than relying on `Thread.sleep` for timing luck. For sagas, intentionally kill the event worker **after crediting and before broker ACK**, then replay the same `transfer_id`; assert balance rose once and the inbox record reflects it.

For 2PC, run against a real supporting transaction manager/environment; intentionally restart the coordinator and disconnect participants while prepared. Tests must include safe **prepared-transaction cleanup** tied to global transaction logs so test resources do not leak in shared environments.

### 15.2. Final Invariants to Assert

- No transfer is `COMPLETED` unless both debit and credit are proven effective exactly once.
- Each `transfer_id` has one defined terminal state—never both `COMPLETED` and `COMPENSATED`.
- No negative balances where business rules forbid and SQL/constraints prevent them.
- `PENDING` items past SLA alert/reconcile rather than being forgotten forever.
- Old events never revert a workflow to an earlier state.
- Retries never mutate balances/ledgers again once an ID has been processed.
- Global queries explicitly document eventual vs. protocol-enforced consistent snapshots rather than trusting plain fan-out SQL.

For financial assets, also run independent ledger checks and business audits. A test asserting "ending total equals starting total" must also verify in-flight funds, suspense accounts, fees, and error handling—totals alone cannot catch every bug.

## 16. Case Study Exercises

**Scenario A — Partition or Shard?** A PostgreSQL table is monthly-partitioned with all partitions on one database instance. A transaction updates October and November. Is 2PC necessary? Why?

**Scenario B — Two Connections.** Java borrows two connections from two separate databases, disables auto-commit on both, executes debit and credit, and calls `commit()` sequentially. Can global atomicity be claimed?

**Scenario C — Shard Key.** A SaaS system has 95% of transactions modifying only one tenant's data. Which shard key reduces cross-shard transactions? If one tenant accounts for 40% of load, what risk emerges?

**Scenario D — 2PC Prepared.** Both shards returned `PREPARED`, and the coordinator crashed before participants received the decision. Should each shard unilaterally commit to move fast? What must the coordinator persist?

**Scenario E — Saga Credit Timeout.** Debit on shard A succeeded; calling credit on shard B timed out. The app doesn't know if B committed. Should it immediately refund on A? Which IDs and states are needed?

**Scenario F — Outbox Duplicate Publish.** A worker published `TransferReserved(T123)` and crashed before updating `published_at`. On restart, it publishes again. How do you prevent shard B from crediting twice?

**Scenario G — Global Uniqueness.** Every shard has `UNIQUE(email)`. A user registers the same email via two requests hitting two different shards. Do per-shard unique constraints stop this?

**Scenario H — Two Tables, One Shard.** A transaction updates order header and order items on the same database instance across two tables/partitions. Can one transaction maintain ACID? Which conditions must hold?

**Scenario I — Read-After-Write.** Shard A commits version 15 while the next request routes to a replica only at version 14. If the service promises read-your-writes, what must happen?

**Scenario J — Resharding.** A tenant moves from shard 2 to shard 9 while one JVM still caches the old route. Is copying all rows once sufficient? Propose a mechanism preventing dual writes.

### Suggested Answers

1. **Not necessary.** Partitions are managed by **the same PostgreSQL transaction manager**, so one transaction can update multiple partitions. Partition count does not equal transaction-coordinator count.
2. **No.** Two separate `commit()` calls leave a partial-success window. Real distributed transaction support or a saga/compensation design with intermediate states is needed.
3. `tenant_id` co-locates most changes. A large tenant can still create a **hot shard**, requiring resource budgeting, shard-migration strategies, or adjusted partitioning.
4. **No.** Prepared participants must obey the **shared decision**. The coordinator needs a durable log of global ID/participants/decisions and an in-doubt recovery protocol.
5. **Do not blindly refund.** Shard B may have credited despite the lost ACK. Use an idempotent `transfer_id`, ledger/inbox, and `NEEDS_RECONCILIATION` to verify before retrying or compensating.
6. Use a unique inbox/dedup key on shard B and execute **credit + processed marker inside the same transaction**. Duplicate events must never credit funds again.
7. **No.** A unique constraint on one shard has no visibility into another shard; you need shared ownership, a global registry, or a database supporting true global uniqueness.
8. **Yes**, if one engine/transaction manager manages both tables/partitions and SQL executes on the **same transaction/connection**. Multiple tables alone do not require 2PC.
9. Route post-write reads to the primary or carry commit position/version, reading a replica only once confirmed caught up.
10. **Insufficient.** Copy + catch-up delta, update routing epochs, and **fence** old writers; open transactions and in-flight sagas need explicit cutover rules.

## 17. Sharded Transaction Design Checklist

- [ ] Clearly distinguish **single-DB partitions** from **shards with separate transaction managers**.
- [ ] Classify which business invariants need **immediate** atomicity vs. which allow intermediate states.
- [ ] Choose shard keys co-locating aggregates commonly written together; measure cross-shard transaction ratio.
- [ ] Never treat two JDBC connections or a single `@Transactional` annotation as a global transaction.
- [ ] Within one shard, use one real transaction, conditional SQL, constraints, and row-count checks.
- [ ] If 2PC is needed, verify DB/driver/coordinator support, durable decision logs, and in-doubt recovery procedures.
- [ ] If using sagas, define state machines, realistic compensations, timeouts, retries, ownership, and reconciliation.
- [ ] Write outbox records **in the same local transaction** as changes; handle duplicates via inbox/idempotency on the target shard.
- [ ] Carry stable `transfer_id`/operation IDs on all side-effecting steps; treat timed-out outcomes as **unknown** until verified.
- [ ] Enforce uniqueness, foreign keys, quotas, and aggregate bounds **across the full protected scope**, not merely per shard.
- [ ] Separate local serializability, distributed atomic commit, global isolation, and read-your-writes as distinct guarantees.
- [ ] Never hold database transactions open while waiting on HTTP, brokers, or users.
- [ ] During resharding, use routing epochs/fencing, catch-up, and migration rules for in-flight workflows.
- [ ] Monitor prepared/in-doubt transactions, saga `PENDING` age, outbox lag, retries, hot shards, and reconciliation.
- [ ] Test failures **before and after commit**, lost ACKs, duplicate events, coordinator crashes, replica lag, and shard moves.

**Remember:** **Transaction scope is governed by transaction-manager scope and shard data ownership, not SQL statement or table counts.** Within a single shard, leverage local ACID transactions. When a business action spans independent shards, choose either **genuinely coordinated distributed transactions** or **multi-local-transaction workflows with sagas, outbox, idempotency, and recovery**. Above all, make invariants, intermediate states, and behavior when one step commits while another's outcome is unknown completely explicit.
