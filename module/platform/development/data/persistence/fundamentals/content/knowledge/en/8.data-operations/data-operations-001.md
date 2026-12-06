# Inserting Records and Retrieving Generated Identifiers

## 1. What must an insert command answer?

In a durable persistence system, **inserting a record** (*insert/create*) is not just sending data from Java down to the database. A useful create operation must establish a new resource, enforce business constraints, identify that resource, and report the outcome clearly to the caller.

For example, a user creates a support ticket titled `"Unable to log in"`. After the application confirms success, the user wants to reopen the ticket using a stable address such as `/tickets/1245`. The system must answer:

1. Was the record genuinely **durably persisted**, or was it only sent to the DB?
2. **Who generates the ID**: the user, Java, the database, or an identifier service?
3. How do we retrieve the exact ID of the newly created record when multiple requests insert concurrently?
4. If the DB rejects a required field or unique key, what is the outcome?
5. If the connection drops right after the DB commits, will a retry create two tickets?
6. If creation also needs to record an audit entry or child records, do they succeed or roll back together?

This lesson belongs to the **Data Operations** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. Starting from the `INSERT` problem, learners will practice choosing data models and schemas, queries and indexes, designing persistence boundaries in Java, controlling transactions and concurrency, handling connection errors, schema evolution, security, backups, and performance evaluation.

### After this lesson, you should be able to

- Explain the difference between **executing an INSERT statement successfully**, **receiving an ID**, and **committing successfully**.
- Write parameterized `INSERT` statements; understand `DEFAULT`, `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, and their impact on create operations.
- Retrieve a newly generated identifier using PostgreSQL `RETURNING` or JDBC `getGeneratedKeys()`.
- Group multiple related write statements into the same transaction; distinguish data and conflict errors from infrastructure errors.
- Use a deduplication request key to prevent duplicate creation when a client retries after a timeout.
- Build test criteria to verify no data leaks, no broken invariants, and no returning IDs of uncommitted records.

## 2. A record identifier is a contract, not a row position

A record can have:

| Identifier type | Role | Should it change? |
| --- | --- | --- |
| Primary key `id` | Identifies the row in the DB and is referenced by other tables | Usually immutable |
| Business code `ticket_number` | User-facing code, possibly following custom formatting rules | Depends on business rules |
| `request_id` | Identifies **one logical creation request** for deduplication | Fixed for the same logical operation |
| Owner key `owner_id` | Restricts access scope and supports authorization | Changes when business rules transfer ownership |
| Row index in a list | Display position after sorting/filtering | **Not an identifier** |

Do not use `SELECT COUNT(*) + 1`, page position, return order, or `MAX(id) + 1` as a primary key. Those values do not protect against races between concurrent processes. Likewise, do not use numeric IDs to reliably infer commit order: sequences/identities can produce numbers with gaps, and transactions can commit in an order different from the order in which IDs were allocated.

**An ID is an identity**, not a promise that "exactly 1245 orders have existed" or that "order 1245 was created after order 1244."

### 2.1. ID generation strategies

| Generation approach | Advantages | Considerations |
| --- | --- | --- |
| DB identity/sequence as `BIGINT` | Easy to use with relational DBs; compact key | Depends on DB mechanism; IDs can have gaps and leak scale if exposed directly |
| UUID generated in Java | Can be allocated before calling the DB; easy to merge data from multiple sources | Larger key and index size than `BIGINT`; need an appropriate generation strategy |
| UUID generated in the DB | Client does not need to decide the ID; native `UUID` type in some DBs | Syntax/function depends on DB; must understand availability and version support |
| Natural key | Carries built-in business meaning; can serve as a unique key | Can change, be long, or contain sensitive information |
| Roughly ordered distributed ID generator | Supports multiple writers without sharing a single sequence | Requires managing clocks, nodes, collisions, and operations |

Regardless of the approach chosen, **the DB must still have primary-key/unique constraints**. An ID generator with "very low collision probability" does not replace the need for duplicate checks or conflict-handling rules at the storage source.

## 3. Running example: creating a support ticket

Suppose an authenticated user sends a request to create a ticket. We design the PostgreSQL table:

```sql
CREATE TABLE tickets (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_id          BIGINT NOT NULL,
    client_request_id UUID NOT NULL,
    title             VARCHAR(200) NOT NULL,
    status            VARCHAR(16) NOT NULL DEFAULT 'OPEN',
    version           BIGINT NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_ticket_owner_request
        UNIQUE (owner_id, client_request_id),
    CONSTRAINT ck_ticket_title_not_blank
        CHECK (length(btrim(title)) > 0),
    CONSTRAINT ck_ticket_status
        CHECK (status IN ('OPEN', 'CLOSED')),
    CONSTRAINT ck_ticket_version
        CHECK (version >= 0),
    CONSTRAINT ck_ticket_owner
        CHECK (owner_id > 0)
);
```

Meaning:

- `id` is a **DB-generated** primary key. `GENERATED ALWAYS AS IDENTITY` clearly expresses that the DB is responsible for assigning the value in the normal flow.
- `owner_id` is the owner, taken from the request's authentication context. The example does not add a users table yet; in a real system, if a parent table exists in the same DB, an appropriate foreign key should be considered.
- `client_request_id` is a UUID tied to **one logical creation**, assigned by the client or API layer and kept unchanged on retry. The unique constraint on `(owner_id, client_request_id)` prevents that user from creating two tickets from the same request.
- `title` is required and cannot be whitespace-only; `VARCHAR(200)` limits length according to PostgreSQL's rules.
- `status` is defaulted by the DB to `OPEN` when omitted; `version` starts at 0 for use in subsequent updates.
- `created_at` is the timestamp recorded by the DB. `TIMESTAMPTZ` represents an instant in time according to PostgreSQL's semantics without preserving the user's original time zone name.

Another business case might make `request_id` globally unique across the system, or include `tenant_id` in the unique key. The uniqueness scope must accurately reflect user boundaries and multi-tenant safety; it must not rely on an unauthenticated user ID.

### 3.1. Why are constraints needed in the DB?

Java can validate the title before writing to return user-friendly errors. However, batches, background jobs, other applications, or concurrent requests can take different paths. `NOT NULL`, `CHECK`, `PRIMARY KEY`, and `UNIQUE` protect data **directly in the DB**, without relying solely on the controller.

Do not store everything as `TEXT` merely to save effort writing the schema. Using `UUID` for request IDs, `BIGINT` for keys, `VARCHAR` for titles, and `TIMESTAMPTZ` for creation timestamps expresses intent more clearly and supports efficient queries and indexing for the appropriate workload.

## 4. Executing INSERT: which fields to send and which to let the DB generate?

With the table above, the client only needs to provide business data and the request key:

```sql
INSERT INTO tickets (owner_id, client_request_id, title)
VALUES (
    25,
    '2f96a144-e0e4-471e-a999-8b875b41f511',
    'Unable to log in'
);
```

The DB automatically populates `id`, `status`, `version`, and `created_at`. However, a statement like the one above **does not automatically return the ID to the program** under a universal JDBC contract; to receive the ID, you must use a result-returning mechanism suited to the DBMS and driver.

### 4.1. DEFAULT does not replace an explicit NULL

The following two statements can produce different outcomes:

```sql
-- Valid: omit status -> uses DEFAULT 'OPEN'
INSERT INTO tickets (owner_id, client_request_id, title)
VALUES (25, '91cd6917-0a8c-46cf-8d87-5dd4f6eeb5b7', 'Need support');

-- Invalid: send explicit NULL -> violates NOT NULL
INSERT INTO tickets (owner_id, client_request_id, title, status)
VALUES (25, '2ebfdb7a-1b42-4f94-a9cd-0e0ad9a6db3d', 'Need support', NULL);
```

`DEFAULT` is applied when a column is omitted or explicitly specified with `DEFAULT`; it does not implicitly replace an explicitly passed `NULL`. Similarly, a record with a DB-generated ID does not mean the client should send a placeholder `id = 0`: those are two different models, and consistency must be maintained.

### 4.2. Do not retrieve the ID using two unrelated SQL statements

Dangerous pattern:

```sql
INSERT INTO tickets (owner_id, client_request_id, title)
VALUES (25, 'a8b1062e-b83a-4c73-a953-5daea3a70a88', 'Need support');

SELECT MAX(id) FROM tickets; -- WRONG: may return another transaction's ID
```

In a multi-user environment, another request may have just inserted a record. Even when queries run inside a transaction, `MAX(id)` is not a contract for retrieving the ID of **the exact row just inserted**. Use `RETURNING` or the driver's generated-keys API.

## 5. PostgreSQL RETURNING: retrieving the ID and DB-generated values

PostgreSQL supports the `RETURNING` clause on `INSERT`:

```sql
INSERT INTO tickets (owner_id, client_request_id, title)
VALUES (
    25,
    'f6d06eb6-8e39-4874-a2a4-8fb76e3994da',
    'Unable to log in'
)
RETURNING id, status, version, created_at;
```

This statement can return a row representing the creation result:

```text
id    | status | version | created_at
------+--------+---------+------------------------------
1245  | OPEN   | 0       | 2026-11-21 10:15:00+00
```

This is **example data**, not an ID number or timestamp that a real DB is guaranteed to produce. Table state, data, and time configuration may yield different values.

Advantages of `RETURNING`:

- Retrieves the primary key of the exact row written without guessing the next ID.
- Retrieves DB-decided values such as `DEFAULT` or DB-assigned columns.
- Can retrieve additional fields needed to build the response without issuing a separate `SELECT`.
- With a multi-row `INSERT`, it can return multiple result rows corresponding to the created rows; **do not rely on return order** if the protocol does not guarantee it.

**Important:** `RETURNING` executes as part of the `INSERT` statement. Inside an uncommitted transaction, the returned ID is the ID of the row existing within **that transaction**, not proof that the change has been durably confirmed for the client. If the transaction rolls back, the record does not exist even though Java has read the ID.

### 5.1. Multi-row INSERT

```sql
INSERT INTO tickets (owner_id, client_request_id, title)
VALUES
    (25, '0ab0ebfd-196f-497b-9aae-9f6d6d915e95', 'Payment error'),
    (25, 'b29a218b-f7f1-4111-ae96-d2ece8ee0a50', 'Update profile')
RETURNING client_request_id, id, status;
```

When you need to map each ID back to its corresponding input, **return a correlation key** such as `client_request_id`. Do not zip two lists together based on an assumption that the DB/driver will always return rows in the order listed in `VALUES`.

### 5.2. Syntax differences across databases

`RETURNING` in the example is a PostgreSQL choice. Other DBMSs have different mechanisms for generating and returning keys, such as JDBC's generated-keys API or dialect-specific syntax in SQL Server, Oracle, SQLite, etc. Do not use `SELECT MAX(id)` as a generic fallback.

## 6. Java/JDBC: INSERT and retrieving the ID via RETURNING

The following Java 17 snippet illustrates the path to create a ticket using PostgreSQL JDBC. It assumes the API layer has already authenticated the user and passed a trusted `ownerId`; the example still validates input at the service/repository level.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

record CreatedTicket(
        long id,
        String status,
        long version,
        Instant createdAt
) {}

public final class TicketRepository {
    private final DataSource dataSource;

    public TicketRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public CreatedTicket insert(long ownerId, UUID requestId, String title)
            throws SQLException {
        if (ownerId <= 0) {
            throw new IllegalArgumentException("Invalid ownerId");
        }
        Objects.requireNonNull(requestId, "requestId");
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }

        String cleanedTitle = title.strip();
        String sql = """
            INSERT INTO tickets (owner_id, client_request_id, title)
            VALUES (?, ?, ?)
            RETURNING id, status, version, created_at
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setLong(1, ownerId);
            statement.setObject(2, requestId);
            statement.setString(3, cleanedTitle);

            try (ResultSet row = statement.executeQuery()) {
                if (!row.next()) {
                    throw new SQLException("INSERT returned no result row");
                }

                CreatedTicket created = new CreatedTicket(
                        row.getLong("id"),
                        row.getString("status"),
                        row.getLong("version"),
                        row.getObject(
                                "created_at", OffsetDateTime.class).toInstant()
                );

                if (row.next()) {
                    throw new SQLException("INSERT returned more than one row");
                }
                return created;
            }
        }
    }
}
```

**How to read this example:**

1. `DataSource` supplies connections, usually through a bounded pool.
2. `PreparedStatement` passes inputs as **bound parameter values** instead of concatenating input strings directly into SQL. This prevents SQL injection at parameter positions.
3. `setObject(2, requestId)` passes the UUID to a driver that supports mapping Java `UUID` to PostgreSQL's `UUID` type.
4. `executeQuery()` is used here because `INSERT ... RETURNING` produces a `ResultSet`. If using an `INSERT` that returns no rows and retrieving generated keys via JDBC, the call pattern differs.
5. `row.getLong("id")` retrieves the newly created ID; `OffsetDateTime` represents the instant from `TIMESTAMPTZ` per the driver and is converted to `Instant`.
6. `try-with-resources` closes the result set, statement, and connection upon completion; with a pool, closing typically returns the connection to the pool.
7. The example relies on **the connection's default auto-commit mode**, assuming the pool provides connections in an appropriate state. Pool/transaction configuration must be managed explicitly; if a connection has `autoCommit=false` under a transaction manager, the ID is only confirmed after `commit`.
8. The `VARCHAR(200)` length check is not duplicated in Java; the DB will reject oversized input, though the API layer should validate early to return clear errors.

A repository could return only `id`, but returning a DTO with the ID and DB-decided values prevents callers from guessing `status`, `version`, or `createdAt`.

## 7. Second approach: JDBC getGeneratedKeys()

JDBC provides an API to retrieve keys generated by an insert operation, depending on the driver and DB capabilities. This approach does not require the application to write `RETURNING` syntax in SQL if the driver supports it.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class TicketIdWriter {
    private final DataSource dataSource;

    public TicketIdWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long insertAndReturnId(long ownerId, UUID requestId, String title)
            throws SQLException {

        String sql = """
            INSERT INTO tickets (owner_id, client_request_id, title)
            VALUES (?, ?, ?)
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     sql, new String[] { "id" })) {

            statement.setLong(1, ownerId);
            statement.setObject(2, requestId);
            statement.setString(3, title);

            int affectedRows = statement.executeUpdate();
            if (affectedRows != 1) {
                throw new SQLException(
                        "Expected to create exactly one record, actual: " + affectedRows);
            }

            try (ResultSet keys = statement.getGeneratedKeys()) {
                if (!keys.next()) {
                    throw new SQLException("Driver returned no generated ID");
                }
                long id = keys.getLong(1);
                if (keys.next()) {
                    throw new SQLException("Driver returned more than one generated ID");
                }
                return id;
            }
        }
    }
}
```

Key mechanics to note:

- `new String[]{"id"}` asks the driver to return the key from the `id` column. Some drivers support `Statement.RETURN_GENERATED_KEYS` instead of column names, though the number of returned columns and implementation behavior vary.
- `executeUpdate()` reports the affected row count; `getGeneratedKeys()` returns a result set containing the key values supplied by the driver.
- **Do not call `getGeneratedKeys()` as a way to fetch `RETURNING` rows after `executeQuery()`** in the same pattern; those are two separate API paths.
- For tables with composite keys or application-generated IDs, the return model differs; design the mapping to match the chosen key.
- Drivers/DBs may have limitations during multi-row inserts, batch inserts, or when triggers are present. Integration tests must be run against **the exact DB and driver version** deployed.

This short snippet omits the validation from `TicketRepository` earlier to focus on the generated-keys API; production code must apply the same input constraints, authorization, and error handling. If you also want `status` and `created_at`, `RETURNING` is usually more convenient in PostgreSQL.

## 8. Having an ID does not mean committed: transaction boundaries

Suppose business rules require **creating the ticket** and **recording an audit entry "ticket created"**. If inserting the ticket succeeds while inserting the audit fails, the system must not return success and leave the required audit missing.

Design a simple audit table:

```sql
CREATE TABLE ticket_audit (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id   BIGINT NOT NULL REFERENCES tickets(id),
    action      VARCHAR(40) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_ticket_audit_action
        CHECK (action IN ('TICKET_CREATED'))
);
```

Workflow within **a single DB transaction**:

```sql
BEGIN;

INSERT INTO tickets (owner_id, client_request_id, title)
VALUES (
    25,
    '86e1b71b-7af5-4e94-87af-cdd86bd58e11',
    'Need assistance'
)
RETURNING id;

-- Use the newly received ID (e.g., 1246) to write the audit in the SAME transaction.
INSERT INTO ticket_audit (ticket_id, action)
VALUES (:new_ticket_id, 'TICKET_CREATED');

COMMIT;
```

`:new_ticket_id` is illustrative parameter notation. In plain JDBC, use `?` in `PreparedStatement`, retrieve the ID in the first step, and pass it into the next step. Both statements must use **the same connection** or a transaction manager genuinely coordinating them.

### 8.1. Java: commit before returning success

This service example demonstrates obtaining the ID mid-transaction and returning only after both SQL statements commit:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class TicketCreationService {
    private final DataSource dataSource;

    public TicketCreationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long createWithAudit(long ownerId, UUID requestId, String title)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                long ticketId;
                String create = """
                    INSERT INTO tickets
                        (owner_id, client_request_id, title)
                    VALUES (?, ?, ?)
                    RETURNING id
                    """;

                try (PreparedStatement statement =
                        connection.prepareStatement(create)) {
                    statement.setLong(1, ownerId);
                    statement.setObject(2, requestId);
                    statement.setString(3, title);

                    try (ResultSet rows = statement.executeQuery()) {
                        if (!rows.next()) {
                            throw new SQLException("No ticket ID returned");
                        }
                        ticketId = rows.getLong(1);
                    }
                }

                try (PreparedStatement statement =
                        connection.prepareStatement("""
                            INSERT INTO ticket_audit (ticket_id, action)
                            VALUES (?, 'TICKET_CREATED')
                            """)) {
                    statement.setLong(1, ticketId);
                    if (statement.executeUpdate() != 1) {
                        throw new SQLException("Unable to write audit record");
                    }
                }

                connection.commit(); // Only return success after this point.
                return ticketId;

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Implementation notes:

- Assumes `DataSource` provides a fresh connection or one reset by the pool to a suitable transaction management state. When using a transaction framework, let the framework control commit/rollback and connection lifecycle.
- If the audit insert fails **before commit**, rollback discards both the ticket and the audit; even though Java temporarily read `ticketId`, that ID **does not point to a committed record**.
- A sequence/identity may have allocated an ID number and not returned it after rollback; **ID gaps are normal**, not proof of lost records.
- If a network error occurs right at `connection.commit()`, calling `rollback()` in `catch` **does not prove** the transaction failed; the commit may have succeeded while the acknowledgment was lost. A reconciliation path by `requestId` is required.
- When you also need to send an email, update a search index, or call another service, do not place that network call inside the DB transaction and assume both can roll back. Use a transactional outbox or stateful workflow when reliability is required.

## 9. When concurrency happens: unique ID differs from unique request

Two users creating two different tickets at the same time is normal: the DB assigns two different IDs. However, one user double-clicking a button or an HTTP client retrying the same request can create **two records** even though both IDs are completely unique.

Distinguish the problems:

| Problem | Protection mechanism |
| --- | --- |
| Two rows must not share the same ID | `PRIMARY KEY` and an appropriate ID generator |
| One logical create request must not spawn multiple rows | Stable `client_request_id` + `UNIQUE(owner_id, client_request_id)` |
| Each owner can have only one resource per business key | `UNIQUE` on the defined business key, which may differ from request ID |
| Prevent overwriting when multiple users update one row | `version` condition, locks/transactions |
| Prevent exceeding capacity when creating registrations | Conditional resource update and registration creation **in the same transaction** |

Unique IDs solve **row identity**, not **duplicate business intent**.

### 9.1. Two identical requests arriving concurrently

Suppose two requests carry the same `owner_id = 25` and `client_request_id = R`:

```text
Request A ---- INSERT(owner=25, request=R) ---- COMMIT -> id=1247
Request B -------- INSERT(owner=25, request=R)
                                  |
                        UNIQUE conflict or waits for A's outcome
                                  |
                     Must not create an extra ticket id=1248
```

The DB enforces uniqueness according to its concurrency rules. When B receives a unique conflict after A has committed, the service can look up the ticket associated with `R` and return the prior result **if** it is genuinely the same logical request.

However, if two requests share **the same request ID but have different titles**, the service must not silently return "created successfully" for different content. It must verify the request data bound to that ID (e.g., storing a canonicalized payload fingerprint/hash and metadata), the principal scope, and permissions before reusing the result.

### 9.2. Timeout right at commit: unknown outcome

An important scenario:

```text
Client ---> Java ---> DB: INSERT ... ; COMMIT
                            |
                      DB finishes commit
                            |
                      Network drops before ACK
                            |
Client only sees a timeout; the DB may already have the ticket.
```

From a client-side timeout, you cannot infer "definitely not created." The right steps:

1. Keep the same `client_request_id` when retrying the same logical request.
2. Read by `(owner_id, client_request_id)` from a source with appropriate freshness (usually the authoritative DB), while checking permissions/principal.
3. If a record exists with equivalent input, return the committed ID and result without inserting again.
4. If not found and the source can confirm state, retry the insert with the same request ID according to policy. The DB unique constraint remains the safety net under contention.
5. If the DB is unavailable or state cannot be determined, return an appropriate unknown/temporary failure status; **never promise that the operation did not occur**.

Do not retry without bounds; apply timeouts, bounded backoff, error metrics, and reconciliation once the source recovers.

### 9.3. Lookup pattern using the deduplication key

```sql
SELECT id, title, status, version, created_at
FROM tickets
WHERE owner_id = :owner_id
  AND client_request_id = :request_id;
```

In plain JDBC, replace named parameters with `?`. The `tickets` table in the example has a unique constraint on those two columns, so the query can look it up efficiently via the corresponding index. An empty result does not prove it never committed if reading from a lagging read replica; the read path must meet freshness requirements.

## 10. Rejected INSERT: classifying errors properly

Three outcome categories must be distinguished:

1. **Invalid from input alone:** missing title, invalid owner ID, size exceeding API limits, malformed request ID.
2. **DB constraint violation:** null, out-of-domain data, unique violation, FK violation (if any), unconvertible type.
3. **Infrastructure/transaction error:** connection pool exhaustion, timeout, deadlock, serialization failure, unknown commit outcome.

In PostgreSQL, common SQLSTATE codes include:

| SQLSTATE | Meaning | Typical response |
| --- | --- | --- |
| `23502` | `not_null_violation` | Missing required data error |
| `23505` | `unique_violation` | Reconcile request ID or report business-key conflict |
| `23514` | `check_violation` | Domain-value validation error |
| `22001` | `string_data_right_truncation` | Title exceeds length limit |
| `23503` | `foreign_key_violation` (if schema has FKs) | Referenced ID does not exist |
| `40001` | `serialization_failure` | Roll back; consider retrying the entire transaction |
| `40P01` | `deadlock_detected` | Roll back; bounded retry if safe |
| Class `08` | Connection exception | May require reconciling commit status |

SQLSTATE is not a substitute for business contracts. To distinguish a duplicate-request unique violation from a business-key unique violation, inspect the **constraint name** or designed logic path rather than treating every `23505` as "retry succeeded."

Do not expose raw SQL statements, connection strings, stack traces, or sensitive driver data to users. The API should return errors with clear codes; internal logs should include correlation IDs, error categories, and sufficient context for investigation without leaking secrets.

### 10.1. One error inside a transaction affects subsequent statements

In PostgreSQL, when an SQL statement inside a transaction without a savepoint violates a constraint, the transaction enters an aborted state; subsequent statements cannot proceed normally until a rollback (or handled via an explicitly designed savepoint). Error handling therefore cannot be "issue another INSERT and still commit."

For multi-step dependent creation, rolling back the whole transaction is usually the simplest and safest choice; if independent rows in a batch need per-row handling, define smaller transaction boundaries or appropriate savepoints clearly.

## 11. INSERT, UPSERT, and "create or get existing"

Some applications want to guarantee "only one row per business key" and handle the already-exists case. PostgreSQL provides `INSERT ... ON CONFLICT`.

Example **ignoring duplicate requests**:

```sql
INSERT INTO tickets (owner_id, client_request_id, title)
VALUES (:owner_id, :request_id, :title)
ON CONFLICT (owner_id, client_request_id) DO NOTHING
RETURNING id;
```

If a new row is inserted, `RETURNING` returns its ID. On conflict with `DO NOTHING`, the statement **returns no rows**. In that case, the service needs a lookup path for the existing record and must verify payload and permissions before treating it as a success.

Do not replace `DO NOTHING` with `DO UPDATE` just to "force `RETURNING` to emit a row" without thinking: an unnecessary update can fire triggers, generate WAL, alter timestamps/versions, or cause side effects. A meaningful upsert strategy must define **which conflicts are acceptable** and **which fields may be modified**.

### 11.1. Avoid the "SELECT then INSERT" race condition

The following flow is insufficient to prevent duplicates:

```text
A: SELECT by requestId -> not found
B: SELECT by requestId -> not found
A: INSERT -> succeeds
B: INSERT -> may create a duplicate if DB lacks UNIQUE
```

Pre-checking helps return early errors but does not replace a unique constraint. With a proper unique constraint, B is rejected; the application rolls back and reads the existing result. Never execute a "SELECT found nothing → therefore insert will definitely succeed" flow that ignores concurrency.

### 11.2. When should ON CONFLICT DO UPDATE be used?

For example, syncing a product catalog from an external system using `external_product_id` as the business key: the system can define "if it already exists, update name/price." That is a true **upsert**, unlike "create a support ticket once," which must prevent duplicate creation and should not silently mutate an old ticket. Do not misuse upsert to mask a client resending a request with a different payload.

## 12. Numeric primary keys, UUIDs, and composite keys: choosing by usage scope

### 12.1. Identity/sequence

`BIGINT GENERATED ALWAYS AS IDENTITY` fits when the transactional DB owns row creation. It relieves Java from keeping counters in memory and avoids `MAX(id) + 1`. Do not assume IDs increment contiguously without gaps or guarantee commit order. After a rollback, the DB may have allocated a number that is not reused.

### 12.2. UUID

If IDs must be generated before calling the DB or when merging data from multiple independent sources, UUIDs can be allocated in Java:

```java
import java.util.UUID;

UUID id = UUID.randomUUID();
```

Then store it in a `UUID PRIMARY KEY` column and return that same ID. A Java-generated UUID does not prove the write succeeded; only when the DB accepts and commits it is the resource created. `UUID.randomUUID()` produces a random version-4 UUID in Java; if choosing another ordered UUID scheme for index locality, evaluate correctness, privacy, and library support.

### 12.3. Composite keys

Relational tables sometimes use `PRIMARY KEY (tenant_id, external_id)` or `PRIMARY KEY (order_id, line_number)` to identify rows within a business scope. Here, "receiving the ID" can mean receiving **the full key pair** rather than a single DB-generated number. Repositories and APIs should represent composite keys explicitly rather than inventing a new surrogate `id` without a requirement.

### 12.4. Public IDs and access control

Harder-to-guess IDs do not replace authorization. An API accepting `GET /tickets/1245` must verify whether the user is allowed to view ticket 1245; a URL containing a UUID must perform the exact same check. If sequential IDs expose business scale or invite enumeration, consider a separate public identifier, but **real security is server-side access control**, not just ID generation.

## 13. Returning results to an API after creation

A REST API might use:

```text
POST /tickets
Content-Type: application/json
Idempotency-Key: <stable UUID for the same request>

{
  "title": "Unable to log in"
}
```

After **successful commit**, a common response is:

```text
HTTP/1.1 201 Created
Location: /tickets/1245
Content-Type: application/json

{
  "id": 1245,
  "status": "OPEN",
  "version": 0,
  "createdAt": "2026-11-21T10:15:00Z"
}
```

The ID and timestamp values are illustrative. Real contracts may add `requestId`, business codes, or full URLs depending on API conventions.

Rules to follow:

- **Only return `201 Created` once creation has been confirmed committed** under the storage contract. Do not return success merely because a generated key was read inside an uncommitted transaction.
- `Location` must point to a resource the caller is authorized to access. Do not include internal DB paths, connection strings, or sensitive data in the response.
- If the same idempotency key is repeated, the API may return the previously created result or a contract-defined response code; not every retry response is required to be byte-for-byte identical.
- On a unique conflict on another business key, `409 Conflict` may be appropriate; on invalid input, `400`/`422` per contract; when commit status is unknown, do not claim the resource definitely does not exist.
- When a create request has only been **enqueued** and not yet executed, `202 Accepted` may be more appropriate than `201`; distinguish "request accepted" from "record created and committed."

### 13.1. Layer responsibilities in Java

```text
Controller/API
  - Authenticate principal, parse request, attach request/correlation ID
          |
Application Service
  - Check permissions and business rules, govern transaction/idempotency
          |
TicketRepository
  - INSERT, SQL parameters, generated keys, result mapping, DB error classification
          |
DataSource / Connection Pool
          |
Database (constraints + transaction + storage durability)
```

A repository should not decide which `ownerId` a user is allowed to create tickets for if it lacks authentication context; the service must pass a verified scope. Controllers likewise should not construct arbitrary SQL from user input. Clear boundaries make it easier to test logic and change persistence technology while preserving business contracts.

## 14. ORM/JPA: how are IDs managed?

When using JPA/Hibernate, creation is typically expressed via `persist` or `save` together with a key-generation strategy, for example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

This is a **mapping snippet**, not a complete standalone compilable entity; it requires JPA imports, remaining properties/mappings, and provider configuration. Key points to understand:

- `IDENTITY` usually lets the DB generate the key on insert; when the provider executes the SQL and retrieves the key depends on the ID strategy, flushing, transactions, and ORM implementation.
- `SEQUENCE` can allocate a key from a sequence before the `INSERT` statement is actually written; **having an ID populated on the entity does not mean it has committed**.
- `flush` synchronizes pending operations to the DB within the transaction scope, but **flush does not mean commit**.
- Unique/FK/NOT NULL violations may surface at flush or commit rather than immediately when calling `persist`.
- When persisting a parent–child relationship, configure cascades and transactions properly; never treat an entity having an ID as sufficient to send success to the client.

Even when using an ORM, inspect SQL logs/traces to understand insert counts, ID allocation timing, and batching costs. Uniqueness, idempotency, transactions, and authorization do not disappear when moving from JDBC to JPA.

## 15. Batch inserts and performance

In data ingestion systems, a single request may need to create thousands of records. Issuing a separate round trip per row increases network latency; **batch inserts** or `INSERT ... VALUES (...), (...)` can reduce overhead.

However, speed is not the only goal. You must decide:

| Question | Impact |
| --- | --- |
| Must the entire batch succeed or roll back together? | Determines transaction boundaries |
| Does each input need its own ID returned? | Requires correlation keys, generated-key mapping, or `RETURNING` |
| Should one bad row fail the whole batch? | Determines fail-fast policy, batch splitting, or savepoints |
| What unique/FK/CHECK/triggers/indexes exist? | Affects write cost and error classification |
| Will a huge batch hold locks/transactions too long? | Requires chunking with checkpoints and load limits |
| Could concurrent runs across nodes create duplicates? | Requires DB idempotency/unique constraints |
| After a failure, is there a safe partial-retry path? | Requires request IDs and per-row outcomes |

### 15.1. Notes on generated keys in batches

JDBC `addBatch()` / `executeBatch()` and `getGeneratedKeys()` behave differently depending on DB, driver, and statement type. Do not assume every driver returns exactly one ID in input order under all conditions, especially with conflicts, batch rewriting, or triggers. If mapping IDs back to each input is mandatory, design correlation keys, write integration tests, and consider `INSERT ... RETURNING` with an input identifier column.

### 15.2. Indexes help reads but add write cost

`PRIMARY KEY` and `UNIQUE(owner_id, client_request_id)` create structures that speed up lookups and duplicate checks, but they must also be updated on every insert. Additional indexes for list queries can improve reads while increasing write cost. Add indexes only for real filters and sort orders, and measure insert latency, rows/second, index size, lock waits, and contention.

### 15.3. When is a large transaction required?

An overly long transaction holds connections, locks, and DB resources for a long time. If business rules require atomicity across the whole batch, accept and measure that cost. If rows are independent, breaking work into smaller chunks with checkpoints, controlled retries, and idempotency is usually easier to operate. Never claim "all created" if only part of the batch committed.

## 16. Schema evolution, backups, and recoverability

A new required column such as `category` can break older application versions on insert once the schema enforces `NOT NULL`. A rollout usually requires:

1. Adding a nullable column or one with a **business-valid** default, depending on capabilities and deployment timing.
2. Deploying new writers that populate the value.
3. Backfilling historical data from valid sources and verifying completeness.
4. Adding/validating domain constraints and tightening `NOT NULL` once all writers are compatible.
5. Monitoring insert errors and legacy-data reads while multiple application versions coexist.

Do not invent dummy values just to make a migration pass. If historical values cannot be determined, define how unknown state is stored or adjust requirements.

Backups help recover committed data after incidents. However, backups do not replace transactions, and a generated ID does not prove data is durable across replicas. Define RPO/RTO targets, back up schemas and data consistently, practice restores, and verify identifiers and relationships after recovery.

If newly inserted data is served from a lagging read replica, a lookup API called right after creation may fail to see the row. Design a **read-your-writes** path or read from a source with sufficient freshness instead of concluding that the `INSERT` failed.

## 17. Security and safety of create operations

- **Never trust `owner_id` from client JSON.** Derive the authenticated principal and check permissions to create resources in that scope.
- **Use parameterization.** `PreparedStatement` prevents a title input from becoming SQL syntax at value positions. If SQL must choose table/column names dynamically, use an allowlist instead of unvalidated string concatenation.
- **Limit resources.** Validate request size, title length, and creation rate to prevent spam/DoS; use connection pools, timeouts, and backpressure.
- **Do not leak another user's results during idempotency handling.** Request ID lookups must be scoped to the principal and verify the payload.
- **Do not treat hard-to-guess UUIDs as authorization.** Enforce access checks on all read and update paths after creation.
- **Restrict logs and responses.** Never log passwords, tokens, unnecessary personal data, or raw SQL containing sensitive parameters.
- **Keep audit records and related data consistent.** When business rules require history or notifications, write the required records in the same transaction or via an outbox and reconciliation flow.
- **Understand deletion and retention policies.** A created row may flow into backups, replicas, caches, and search indexes; know where copies live and how retention/deletion applies.

## 18. Comprehensive hands-on exercise

Use a test PostgreSQL DB, Java 17, and the corresponding JDBC driver. Perform the following tasks on synthetic data; no specific web framework is required.

### Part A — Create and retrieve ID

1. Create the `tickets` table per the DDL. Insert at least three tickets with distinct `client_request_id` values.
2. Run `INSERT ... RETURNING id, status, version, created_at`; verify exactly one result row per single-ticket insert.
3. Write a Java repository using `PreparedStatement` and `executeQuery()` to retrieve the ID.
4. Write an alternative path using `executeUpdate()` + `getGeneratedKeys()`; verify against the real driver.
5. Compare the returned key against a `SELECT` by `(owner_id, client_request_id)`.
6. Test blank/whitespace-only/oversized titles, negative `owner_id`, and `status = NULL`; verify appropriate errors.

### Part B — Transactions and failures

1. Create the `ticket_audit` table. Insert a ticket and an audit record on the same connection with `autoCommit=false`.
2. Intentionally cause `INSERT ticket_audit` to fail before commit; verify both rows roll back.
3. Observe ID gaps after rollback; explain why IDs must not be used to count tickets.
4. Simulate a lost response right after sending commit; do not immediately re-insert with a new request ID.
5. Query by request ID to reconcile the outcome; define behavior when the DB is temporarily unreachable.
6. Run two concurrent requests with the same owner and request ID; the DB must allow only one resource to be created.

### Part C — API and access control

1. Design `POST /tickets` returning `201 Created` and `Location` once committed.
2. Design handling for invalid input, duplicate request with matching payload, duplicate request with differing payload, and transient DB errors.
3. Verify user A cannot look up user B's ticket ID or request ID.
4. Create and immediately read by ID; if using replicas or caches, simulate lag and ensure an appropriate read path.

### Part D — Batch and migration

1. Create a batch of 100 records with distinct request keys and reconcile row counts and IDs.
2. Introduce one invalid record in a batch; state clearly whether you roll back the entire batch or split chunks.
3. Measure total time for row-by-row inserts versus batch inserts under matching load.
4. Add a `category` field following expand/backfill/contract; test old and new Java versions side by side.
5. Restore a backup of the test DB and verify IDs, unique constraints, and audit relationships remain consistent.

### Acceptance checklist

| Criterion | Required evidence |
| --- | --- |
| Each valid create request produces only its corresponding resource | Query by `(owner_id, client_request_id)` |
| Retrieves exact ID of the new row without `MAX(id)` | `RETURNING`/`getGeneratedKeys` output verified against DB |
| Never announces success before commit | Rollback test after reading the ID |
| DB constraints reject invalid values | Tests for `NOT NULL`, `CHECK`, `UNIQUE` |
| Retries do not create duplicates | Tests with duplicate idempotency key and ambiguous commit failure |
| Proper authorization | Tests across two distinct principals |
| Mandatory audit is never lost | Audit failure test inside transaction |
| Recoverable after failure | Backup/restore drill and key verification |

### Self-assessment questions

1. Why can neither `MAX(id)` nor `COUNT(*) + 1` replace a generated-ID retrieval mechanism?
2. How do `INSERT ... RETURNING` and `getGeneratedKeys()` differ in JDBC?
3. Once an ID has been returned inside an uncommitted transaction, should HTTP `201` be returned yet?
4. Why can an ID sequence have gaps after a rollback?
5. Is a unique primary key alone sufficient to prevent two retried requests from creating two tickets?
6. When `client_request_id` matches but the payload differs, what should the service do?
7. Why does a timeout after commit not prove the operation did not occur?
8. Why must inserting the ticket and writing the audit record share the same transaction?
9. When is `ON CONFLICT DO NOTHING` appropriate, and what does `RETURNING` return on conflict?
10. What impact does a lagging replica right after creation have on user experience?
11. What must batch inserts guarantee if each input needs its own ID returned?
12. Why do hard-to-guess IDs or UUIDs not replace authorization checks?

The lesson is complete when you can execute **insert row → retrieve exact identifier → confirm commit → look up the exact record**, while proving that failure cases neither create duplicates nor break invariants. This is the foundation for building reads, updates, deletes, and more complex business flows in reliable Java persistence systems.
