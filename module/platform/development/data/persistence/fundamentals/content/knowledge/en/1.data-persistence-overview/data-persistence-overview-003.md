# Data Flow Between the Application and the Storage System

> **Chapter:** Orientation  
> **Module:** `DATA_PERSISTENCE_FUNDAMENTALS` — foundations of persistent data storage for Java applications.

An API call such as `POST /transfers` might take only a few lines at the controller layer, yet for a change to truly survive after the Java process stops, data must cross several boundaries: input validation, business rules, transactions, connections, drivers, the query execution engine, and the storage engine. In the reverse direction, reading data also depends on indexes, transaction visibility, buffers, and where the application actually fetches the result. Understanding this path informs data modeling, schemas, queries, transactions, isolation, and concurrency control, while also providing the basis for handling connection failures, schema evolution, security, backups, and performance tuning.

After this lesson, you will be able to:

- Trace data from an HTTP request to a persistent record, and from a query to an HTTP response.
- Distinguish the responsibilities of controllers, services, repositories, connection pools, drivers, and the DBMS.
- Identify transaction start/end boundaries, the `commit` point, and failure windows that can occur.
- Explain why two reads can differ, why a successful write can still encounter an error response, and when deduplication mechanisms are needed.
- Place security, migrations, caching, indexing, observability, and backups in the right spots across the overall flow.

## 1. From In-Memory Data to Persistent Data

Java variables and objects reside in process memory. Simply assigning `account.balance = 500_000` does not automatically make that value persistent. When the application restarts, the information remains only if it was saved through an appropriate persistence mechanism: a relational database, document store, key–value store, object storage, file, or another system with well-defined storage guarantees.

Throughout this module, relational databases and JDBC serve as running examples because they make transaction boundaries explicit. The mental model still applies to NoSQL or object storage, though write acknowledgments, consistency models, and transaction capabilities differ by product.

```mermaid
flowchart LR
    Client[Client / User] --> API[Controller / API]
    API --> Service[Application service]
    Service --> Repo[Repository / DAO]
    Repo --> Pool[Connection pool]
    Pool --> Driver[JDBC driver]
    Driver --> DB[(Database engine)]
    DB --> Durable[(Logs and durable storage)]
    DB -. Query result .-> Driver
    Driver -.-> Repo
    Repo -.-> Service
    Service -.-> API
    API -. HTTP response .-> Client
```

This is a **logical flow**. Calls from repository to driver usually occur inside the same JVM process; only communication with the database server necessarily crosses a network when the database resides on another machine. Inside the database sit an SQL parser, query plan optimizer, page buffer pool, lock or record-version managers, transaction logs, and data files. Never assume a Java object is an always-synchronized mirror of a database row.

| Component | Primary responsibility | What to avoid |
| --- | --- | --- |
| Controller/API | Receive requests, authenticate access context, pass input data, return appropriate HTTP status codes | Embedding raw SQL and transaction management across many endpoints |
| Application service | Enforce business rules, coordinate a unit of work and transaction boundaries | Keeping transactions open while calling external services or waiting on users |
| Repository/DAO | Map business operations to queries/writes and map results back to objects | Letting JDBC/SQL details leak throughout business logic |
| Connection pool and driver | Allocate/reuse connections, translate JDBC calls into the database wire protocol | Opening a new connection for every statement or forgetting to close resources |
| Database engine | Enforce constraints, execute queries, manage concurrency, write logs, and manage storage | Assuming every read returns the absolute latest data across every copy |

**Critical boundary of responsibility:** application validation provides friendly feedback, yet vital data invariants still require database constraints such as `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, and `CHECK`. Multiple requests can arrive concurrently or bypass a single application entry point; checking in Java alone is insufficient to preserve data integrity.

## 2. The Write Flow: From Request to `commit`

Suppose a user transfers 25,000 VND between two accounts. To avoid relying on binary floating-point types for monetary math, the example stores amounts in the smallest currency unit (`balance_cents`, `amount_cents`; unit names are illustrative). In production systems, currency units, rounding rules, and arithmetic bounds must be standardized across the entire system.

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as HTTP API
    participant S as TransferService
    participant R as Repository / JDBC
    participant DB as Database
    Client->>API: POST /transfers (requestId, amount, accounts)
    API->>S: Validated and syntax-checked input
    S->>R: Begin transaction
    R->>DB: BEGIN
    S->>R: Debit source account
    R->>DB: UPDATE ... WHERE balance >= amount
    DB-->>R: Updated row count
    S->>R: Credit destination account and record transfer
    R->>DB: UPDATE + INSERT
    DB-->>R: Result / constraint error
    alt Entire unit of work succeeds
        R->>DB: COMMIT
        DB-->>R: COMMIT succeeded
        S-->>API: Business outcome
        API-->>Client: HTTP 200/201
    else Error before commit
        R->>DB: ROLLBACK
        API-->>Client: Appropriate error response
    end
```

Key stages of a write operation:

1. **Ingestion:** the API authenticates the caller and checks data types, formats, and authorization. A request DTO is not a storage entity.
2. **Applying business logic:** the service determines which records must change together; here, debiting, crediting, and recording the transfer history form one atomic unit.
3. **Opening a transaction:** acquire a connection from the pool, disable auto-commit or use the framework's transaction mechanism. All statements run on **the same connection/transaction**.
4. **Executing SQL:** the driver transmits statements and parameters; the database selects an execution plan, locates or locks rows, and checks predicates and constraints.
5. **Finalizing changes:** if everything is valid, `COMMIT`; if any required step fails, `ROLLBACK`. After a successful commit, the database provides durability according to its documented configuration and mechanism, typically involving a transaction/redo log and flushing to storage.
6. **Building the response:** convert the business outcome into an HTTP response. This step is separate from commit: the link between API and client can still drop after the database has already committed.

**Do not equate a finished `UPDATE` with committed data.** A statement may update a row inside a transaction while others cannot yet see that change; a failure in a later step can still cause the whole transaction to roll back. Likewise, if the database or driver uses relaxed durability settings, read the exact durability contract instead of inferring absolute safety from a single `COMMIT` return.

### A Minimal Illustrative Schema

The example below uses PostgreSQL syntax; equivalent lock/constraint constructs may have different syntax in other DBMSs.

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance_cents BIGINT NOT NULL CHECK (balance_cents >= 0)
);

CREATE TABLE transfer_record (
    id UUID PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES account(id),
    to_account_id BIGINT NOT NULL REFERENCES account(id),
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id)
);
```

The `PRIMARY KEY` on `transfer_record.id` both identifies the record and prevents two transactions from storing the same request ID. `FOREIGN KEY` prevents references to non-existent accounts. `CHECK` adds a final guardrail against negative balances. The database knows only the declared constraints; it cannot enforce business rules we have not encoded.

### Java Example: A Complete JDBC Transaction

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(UUID requestId, long fromId, long toId,
                         long amountCents) throws SQLException {
        if (requestId == null || fromId == toId || amountCents <= 0) {
            throw new IllegalArgumentException("Invalid transfer request");
        }

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);
            try {
                try (PreparedStatement debit = conn.prepareStatement(
                        "UPDATE account " +
                        "SET balance_cents = balance_cents - ? " +
                        "WHERE id = ? AND balance_cents >= ?")) {
                    debit.setLong(1, amountCents);
                    debit.setLong(2, fromId);
                    debit.setLong(3, amountCents);
                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Source account missing or insufficient funds");
                    }
                }

                try (PreparedStatement credit = conn.prepareStatement(
                        "UPDATE account " +
                        "SET balance_cents = balance_cents + ? WHERE id = ?")) {
                    credit.setLong(1, amountCents);
                    credit.setLong(2, toId);
                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Destination account missing");
                    }
                }

                try (PreparedStatement record = conn.prepareStatement(
                        "INSERT INTO transfer_record " +
                        "(id, from_account_id, to_account_id, amount_cents) " +
                        "VALUES (?, ?, ?, ?)")) {
                    record.setObject(1, requestId);
                    record.setLong(2, fromId);
                    record.setLong(3, toId);
                    record.setLong(4, amountCents);
                    record.executeUpdate();
                }

                conn.commit();
            } catch (SQLException | RuntimeException original) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackFailure) {
                    original.addSuppressed(rollbackFailure);
                }
                throw original;
            }
        }
    }
}
```

Read this example in terms of **data flow**, not line count:

- `DataSource` supplies connections; with pooling, `close()` typically returns the connection to the pool. `try-with-resources` releases both statements and the connection, even when errors occur.
- `PreparedStatement` passes values via parameters, avoiding SQL string concatenation from input and allowing the driver/database to reuse execution plans.
- The condition `balance_cents >= ?` lives directly inside the `UPDATE`, because two concurrent requests could both have read the old balance earlier. Checking the updated row count detects insufficient funds or a missing account.
- If the debit succeeds while the credit or history insert fails, `rollback()` cancels all transaction changes on that connection. Attaching rollback errors via `addSuppressed` preserves the original failure for diagnostics.
- The transaction ID must be generated and kept stable across client **retries of the same request**. With the schema above, a duplicate ID triggers a `UNIQUE` error and rollback; a production service must also look up the existing record by ID, verify original parameters match, and turn an already-processed request into an appropriate idempotent response.

This example intentionally focuses on the persistence boundary. Production implementations must also consider consistent lock ordering for accounts, retrying the entire transaction on deadlock/serialization failure, mapping business errors to suitable HTTP codes, and keeping sensitive details out of logs. Overflow checks, account authorization, and currency formatting are also required; checking `amountCents > 0` alone does not complete transfer business rules.

## 3. The Read Flow: From Query to Object and Response

The read path begins with a business question, such as `GET /accounts/101`. The service selects what data to return; the repository executes `SELECT`; the database evaluates filter predicates, considers indexes, reads row versions allowed by visibility rules, and streams rows/columns to the driver. JDBC exposes data as a `ResultSet`, the repository maps it to an object or projection, the service checks permissions, and the controller constructs the response.

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as API / Service
    participant DAO as Repository
    participant DB as Database
    Client->>API: GET /accounts/101
    API->>DAO: findAccount(101)
    DAO->>DB: SELECT id, balance_cents ... WHERE id = ?
    DB-->>DAO: Matching row (per snapshot/isolation)
    DAO-->>API: AccountView / not found
    API-->>Client: HTTP 200 / 404
```

Short Java example for the mapping step:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

record AccountView(long id, long balanceCents) {}

final class AccountReader {
    private final DataSource dataSource;

    AccountReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    AccountView findById(long id) throws SQLException {
        String sql = "SELECT id, balance_cents FROM account WHERE id = ?";
        try (Connection conn = dataSource.getConnection();
             PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setLong(1, id);
            try (ResultSet rs = stmt.executeQuery()) {
                if (!rs.next()) {
                    return null; // API can map this to HTTP 404.
                }
                return new AccountView(
                        rs.getLong("id"), rs.getLong("balance_cents"));
            }
        }
    }
}
```

This single-row read uses the connection's default auto-commit mode. If a read operation needs multiple `SELECT` statements to observe a single consistent state, the service must define a transaction boundary and appropriate isolation level; opening arbitrary separate connections and expecting every query to share the same snapshot is incorrect.

Three factors directly shape read results:

1. **Indexes and query plans:** `WHERE id = ?` typically leverages the primary key. Filtering or sorting on unindexed columns may force the database to scan many rows. Indexes help reads but cost space and update overhead on writes.
2. **Transactions and row versions:** the database decides which commits a statement sees. `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` behave differently across DBMSs; understand your specific product's behavior rather than relying solely on the isolation level name.
3. **Actual data source:** if the application reads from a cache or an asynchronous read replica, results may lag behind the primary even after a write has committed. Choose consistency semantics aligned with business needs.

With JPA/Hibernate, the flow is similar but adds a persistence context and ORM layer: calling `save()` or mutating a managed entity does not necessarily emit SQL immediately, `flush()` is not `commit`, and lazy loading can trigger additional queries. To diagnose performance issues, inspect the SQL actually executed rather than merely counting repository method calls.

## 4. Transactions, Isolation, and Concurrency Requirements

A **transaction** is a boundary within which a group of operations is processed by the database under its configured guarantees. Reading ACID in the context of data flow:

| Property | Meaning for application flow | Illustration |
| --- | --- | --- |
| Atomicity | Changes inside the transaction commit together or roll back together | A transfer must debit and credit together |
| Consistency | Transactions preserve declared and enforced constraints/invariants | No negative balances or references to missing accounts |
| Isolation | Concurrent transactions observe and affect one another per isolation level | Two transactions must not withdraw the same balance while both think funds suffice |
| Durability | Committed changes survive the failure classes guaranteed by the DBMS/configuration | Restarts do not lose durably confirmed transactions |

**Read-then-write** is a classic bug:

```text
T1: SELECT balance -> 100
T2: SELECT balance -> 100
T1: if >= 80 then UPDATE balance = 20
T2: if >= 80 then UPDATE balance = 20
```

Depending on implementation, both requests may be accepted even though funds only cover one, or one update overwrites the other (lost update). The right protection depends on the problem: an atomic `UPDATE ... WHERE balance >= amount` as shown earlier, row locks (`SELECT ... FOR UPDATE`), optimistic locking with a `version` column, or higher isolation levels paired with conflict retries. Checking the condition in Java and then running an unconditional update is not equivalent to an atomic check in the database.

The longer a transaction remains open, the longer locks or resources are held, increasing wait times and deadlock likelihood. Never keep a transaction open while calling a payment API, sending an email, waiting on a user, or doing work that does not belong inside the database transaction. Writing to a database and sending a message to a separate system also do not automatically share a single transaction.

## 5. Common Pitfalls When a Request Crosses Multiple Systems

### `COMMIT` Succeeds, Yet the Client Receives a Timeout

Consider this sequence:

```text
Client sends requestId=abc
    -> app executes transaction
    -> database COMMIT succeeds
    -> connection drops before HTTP response
    -> client sees only a timeout
```

The client cannot infer from a timeout that the transaction rolled back. If the client resends the transfer using a **new ID**, the system could execute it a second time. A stable **idempotency key** and a unique constraint in the state store are required. On a duplicate request, look up the stored outcome, verify payload compatibility, and return the already recorded result. Safe retries are a designed property, not something granted automatically by HTTP or JDBC.

### Database Saved, Yet the Event Was Never Published

For example, saving an order and then calling a message broker:

```text
COMMIT order -> app crashes -> OrderCreated never published
```

When events must be published reliably, store an `outbox_event` **in the same transaction** as the order change. A separate worker polls unpublished events, publishes them, and marks progress. Consumers must still handle duplicates because publish/retry mechanisms often deliver at least once. This is a cross-system coordination problem, not solved by a single JDBC transaction spanning both database and broker.

### Caches, Replicas, and Just-Written State

```mermaid
flowchart LR
    W[App writes] --> P[(Primary database)]
    P -. Asynchronous replication .-> R[(Read replica)]
    Q[App reads] --> C[(Cache)]
    Q -. Cache miss .-> R
    Q -. Read requiring latest .-> P
```

A `GET` immediately after a `POST` can return stale values if served from a lagging replica or an uninvalidated cache. For balances and flows requiring *read-your-writes*, route reads to the primary or use appropriate synchronization/versioning techniques. For latency-tolerant content, caches and replicas help scale read load. Choose mechanisms based on the consistency guarantees users truly need.

## 6. Where Errors Arise, and at Which Boundary to Handle Them

| Origin | Symptoms | Appropriate boundary handling |
| --- | --- | --- |
| Input/API | Bad format, negative amount, unauthorized | Reject early; avoid starting pointless transactions; omit sensitive details |
| Connection pool/network | No idle connections, timeout, dropped connection | Set reasonable timeouts; apply load limits, monitor pool; avoid infinite retries |
| SQL/schema | `UNIQUE`, `CHECK`, `FOREIGN KEY` violations, column type mismatch | Roll back, separate business errors from system errors; keep DB constraints |
| Concurrency | Deadlock, serialization failure, version conflict | Retry the **entire transaction** when safe, with bounds and backoff; ensure idempotency |
| Commit/response | Connection lost during or after commit; unknown outcome | Query state by request ID instead of guessing and re-executing writes |
| Cache/replica reads | Stale reads or missing newly created record | Adjust read routing, invalidation, and consistency requirements |
| Schema deployment | New code reads missing column; old code misreads new data | Backward-compatible stepped migrations, coordinated rollout order |

Not every error is retryable. Input violations will fail again; missing permissions must be rejected; `UNIQUE` errors from a duplicate idempotency key require checking the prior outcome. In PostgreSQL, SQLSTATE `40001` typically indicates a serialization failure and `40P01` a deadlock; retry semantics vary by DBMS. Before retrying, verify whether the operation already produced external side effects.

A repository should give the service enough error classification to decide: *not found*, *data conflict*, *transient failure*, or *unknown outcome after commit*. Never turn every `SQLException` into the same `200 OK`, and never leak raw JDBC or SQL messages containing private data to clients.

## 7. Schema, Security, Performance, and Operations in the Same Flow

**Data model and schema.** Choose entities and relationships around business invariants: which keys identify records, which attributes may be null, and which referential relationships must be protected. Normalization avoids update anomalies; denormalization can be considered after measuring query load. Pick accurate data types and store timestamps with explicit timezone conventions.

**Schema evolution.** When renaming a column actively used by multiple application versions, a safe pattern is *expand → migrate/backfill → switch → contract*: add the compatible new structure, deploy code able to read/write during transition, migrate data, verify, and only then remove the old structure. Running migrations during deployment is an operational step that can lock tables or lengthen queries; prepare rollback plans and test against realistic data volumes.

**Security.** Data flow must carry identity and authorization context from API to query. Use least-privilege database accounts; never embed passwords in source code; protect connections with TLS where appropriate; parameterize SQL, encrypt sensitive data as required, and control access to logs and backups. `PreparedStatement` protects against SQL injection in **parameter values**; for dynamic table/column names or `ORDER BY` clauses, use allowlists because placeholders cannot bind SQL identifiers.

**Performance.** Total request latency is more than SQL execution time:

```text
Latency ≈ pool wait + network + planning/execution + lock wait
        + storage I/O + result mapping + business processing
```

To optimize the true bottleneck, measure endpoint p95/p99 latency, connection acquisition time, queries per request, payload size, lock wait time, and execution plans (`EXPLAIN` or equivalent tools). Paginate large result sets, avoid unnecessary `SELECT *`, watch for ORM N+1 queries, and add indexes matching real filter/sort patterns. Blindly growing the connection pool may simply shift the bottleneck onto the database.

**Backup and recovery.** Replication serves availability and read scaling, not backup: an accidental delete can replicate immediately. Define RPO (maximum acceptable data loss) and RTO (maximum recovery time), keep proper backups, test restores periodically, and maintain transaction logs/point-in-time recovery where supported. Operations are only proven durable once restores have been tested, not merely when backup jobs report success.

**Observability and testing.** Use trace/correlation IDs to link requests to repository calls, query durations, and error logs; keep passwords, tokens, and personal data out of logs. Test concrete scenarios: debit succeeds then credit fails; two concurrent requests draw the same balance; retrying the same request ID; database timeout during commit; new application code running against the old schema; restoring data from backup. These scenarios validate end-to-end flow guarantees far better than testing a single repository method in isolation.

## 8. Tracing a Concrete Request Yourself

Suppose account A has 100,000 minor units and B has 20,000. The application receives two concurrent requests, each attempting to transfer 80,000 from A to B.

1. **At the API:** do both requests have valid format and authorization? Do they carry two distinct `requestId` values or are they retries of one request?
2. **At the service:** which changes belong inside a single transaction? Are there external network calls while the transaction is open?
3. **At the database:** can `UPDATE ... WHERE balance_cents >= 80000` allow both debits to succeed? If one returns `0 rows`, how must any earlier changes be handled?
4. **At commit/response:** if one request commits and then loses the HTTP connection, what data must a resend inspect?
5. **At reads:** the client calls `GET` right after the transfer; when could the result appear stale, and where should it read if immediate consistency is required?

In the model above, at most one request can successfully deduct 80,000 from A; the other is rejected or retried according to business policy. After one successful transaction, A holds 20,000 and B holds 100,000. Observing a stale result from an endpoint reading via a replica or cache can still lag behind the primary's committed state; that is a read-path tradeoff, not evidence that the transfer failed.

## 9. Principles to Keep When Designing Java Persistence

- Map out **request → business logic → transaction → database → response** clearly before choosing frameworks.
- Scope transactions around a small, cohesive unit of work; keep critical data invariants in the database and handle concurrency deliberately.
- Separate **statement executed**, **committed**, **client received response**, and **all replicas/caches caught up**: these four milestones are not synonymous.
- Use connection pools, parameterized statements, timeouts, error classification, and idempotency for retries; retry only when truly safe.
- Measure actual query behavior, deploy schema changes compatibly, protect data across the entire path, and rehearse backup restores.

Understanding every boundary data crosses provides the foundation for diagnosing production incidents, designing Java repositories and transactions, and choosing storage strategies matched to integrity, latency, and recovery requirements.
