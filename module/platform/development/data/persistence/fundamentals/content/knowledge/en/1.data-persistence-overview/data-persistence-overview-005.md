# Terminology: Data Store, Record, Schema, Query, and Transaction

In a Java application, the act of “saving information” actually involves several distinct concepts: **where data is stored**, **what a single unit of data is**, **what structure data must follow**, **how the application reads or modifies data**, and **when multiple related changes occur, how to keep them consistent**. The five foundational terms corresponding to these questions are **data store**, **record**, **schema**, **query**, and **transaction**.

This lesson belongs to the **Orientation** section of the `DATA_PERSISTENCE_FUNDAMENTALS` module. These concepts lay the groundwork for further study of data modeling, indexing, transactions and isolation, concurrency control, designing Java persistence boundaries, connection error handling, schema evolution, security, backups, and performance.

## 1. The Big Picture

Suppose an application manages customer **reward points**. An's account has 120 points, and Binh's account has 30 points. An wants to transfer 50 points to Binh. After a successful transfer, their balances must be 70 and 80 respectively, and the system must record the transfer history.

| Term | Question the term answers | Example in the reward points app |
| --- | --- | --- |
| **Data store** | Where does data survive after the program terminates? | A PostgreSQL database storing accounts and transfer history. |
| **Record** | What is a single stored unit of information? | One row describing An's account: `id = 1`, `points = 120`. |
| **Schema** | What structure and constraints must each unit satisfy? | Each account has a unique `id`, non-null name, and non-negative points. |
| **Query** | How do we search, read, or request processing on data? | Look up an account by `id`, or list accounts with at least 50 points. |
| **Transaction** | How do we execute multiple operations as a single unit of work? | Deduct An's points, add to Binh's, and log history; if an error occurs, cancel all of it. |

The relationship can be visualized as follows:

```mermaid
flowchart TD
    A["Java application"] -->|"sends queries/commands over connection"| B[("Data store")]
    B --> C["Records"]
    D["Schema and constraints"] -->|"define valid data"| C
    A -->|"begins, commits, or rolls back"| E["Transaction"]
    E -->|"encompasses operations on"| B
```

This diagram is conceptual: inside a DBMS, the schema, data, and transaction processing are all managed or coordinated by the storage system.

## 2. Data Store: Where Data Is Retained

A **data store** is a component or system used to store and retrieve data. In the context of *data persistence*, what matters is whether data is retained across application restarts, crashes, or session changes according to the designed level of guarantee.

Common types of data stores:

- **Relational databases** (for example, PostgreSQL, MySQL): store data in tables with relationships and constraints; typically support ACID transactions.
- **Document databases** (for example, MongoDB): store structured documents such as JSON/BSON; well suited when data is primarily accessed by document.
- **Key–value stores** (for example, Redis): look up by key; durability depends on configuration, write mechanisms, and specific deployment. Do not assume all cached data is durable by default.
- **Files or object storage**: suited for documents, images, backups, and large objects; query semantics and transaction support differ from databases.
- **Data warehouses**: optimized for reporting and analytics over large datasets; usually not the place for real-time application transactional updates.

Distinguish **data store** (the broad concept of a storage repository) from **data warehouse** (a specialized analytics system). In this lesson, *data store* refers to storage systems broadly, unless *data warehouse* is stated explicitly.

For example, a Java object in RAM may be lost when the process stops. When the application writes account data to a durably configured database and the operation is confirmed, data can survive after the Java process exits. Even so, **durable storage does not mean data can never be lost**: hardware failures, disk write policies, backups, recovery plans, and storage engine guarantees still matter.

When choosing a data store, evaluate data types, access patterns, consistency requirements, transactions, scalability, latency, operations, and recovery. No single store fits every case best.

## 3. Record: A Single Unit of Stored Data

A **record** is a collection of values describing a stored entity or event. In relational databases, a record typically corresponds to **one row** in a table; **columns** represent attributes.

The `reward_accounts` table might contain:

| id | owner_name | points |
| ---: | --- | ---: |
| 1 | An | 120 |
| 2 | Binh | 30 |

Here:

- Each row is **one account record**.
- `id` is the record's **identifier** and is declared as the **primary key**.
- `owner_name` and `points` are attributes.
- Two records with identical point counts are still two distinct records because they have distinct identifiers.

In a document store, a record can be represented as a document:

```json
{
  "id": 1,
  "ownerName": "An",
  "points": 120
}
```

Exact structures vary by system, yet the idea of “a unit of data that can be located, read, and updated” remains useful.

### A Stored Record Is Not the Same as a Java Object

In Java, a program can represent information using a class or a Java `record`:

```java
public record RewardAccount(long id, String ownerName, long points) {}
```

An in-memory `RewardAccount` **does not automatically become a database record**. The application needs a persistence mechanism (such as JDBC, JPA, or appropriate data access code) to map, write, and read values. Moreover, Java's `record` keyword is a type declaration syntax; it does not mean “a database row”.

A record should also be distinguished from a **business entity**. For instance, a reward account might be represented by one row, or across multiple tables and related records. A business entity does not have to map one-to-one with a single row.

## 4. Schema: Structure and Validity Rules

A **schema** describes how data is organized: tables, columns, data types, keys, relationships, and constraints. The schema lets the DBMS and the application agree on how to interpret the data.

The following example uses PostgreSQL-like syntax:

```sql
CREATE TABLE reward_accounts (
    id         BIGINT PRIMARY KEY,
    owner_name VARCHAR(100) NOT NULL,
    points     BIGINT NOT NULL CHECK (points >= 0)
);

CREATE TABLE point_transfers (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES reward_accounts(id),
    to_account_id   BIGINT NOT NULL REFERENCES reward_accounts(id),
    points          BIGINT NOT NULL CHECK (points > 0),
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_account_id <> to_account_id)
);
```

Notable elements:

| Element | Purpose | Example |
| --- | --- | --- |
| Data type | Defines the valid value domain | `BIGINT` for integer points; `VARCHAR(100)` for names. |
| `PRIMARY KEY` | Unique, non-`NULL` identifier | Each account has its own `id`. |
| `NOT NULL` | Disallows missing values in that column | An account must have a name and points. |
| `CHECK` | Enforces a data predicate | Account points cannot be negative. |
| `REFERENCES` | Creates a foreign key, referential constraint | Transfer history must reference existing accounts. |
| Default value | Auto-populated when omitted | `created_at` defaults to the database's current timestamp. |

A few sample records:

```sql
INSERT INTO reward_accounts (id, owner_name, points)
VALUES (1, 'An', 120),
       (2, 'Binh', 30);
```

Attempting to write `points = -10` is blocked by `CHECK (points >= 0)` in DBMSs that enforce check constraints. However, a schema **is not enough to guarantee every business rule**. For example, “a transfer request must execute at most once” requires designing request identifiers, uniqueness constraints, and corresponding processing logic.

**A schema is not a Java object model.** One domain concept may span multiple tables, and one table may be used by multiple features. When data structures must change, applications usually perform controlled **schema migrations**, especially while old data and old software versions are still running.

For document stores or systems that do not require declaring a fixed structure upfront, do not confuse “schemaless” with “no data rules needed”. The application still needs defined fields, types, versions, and proper validation.

## 5. Query: Requesting Reads or Data Manipulation

A **query** is a request sent to a storage system to retrieve information or perform data operations. In everyday speech, *query* often refers to **read** operations (such as `SELECT`); more broadly, applications also send **data manipulation statements** like `INSERT`, `UPDATE`, and `DELETE`.

Example query reading an account:

```sql
SELECT id, owner_name, points
FROM reward_accounts
WHERE id = 1;
```

Initially this returns `(1, 'An', 120)`. Another query filters and sorts:

```sql
SELECT id, owner_name, points
FROM reward_accounts
WHERE points >= 50
ORDER BY points DESC, id ASC
LIMIT 20;
```

In this statement, `WHERE` narrows the records considered, `ORDER BY` determines output ordering, and `LIMIT` caps the number of returned rows (pagination syntax varies across DBMSs).

Example update:

```sql
UPDATE reward_accounts
SET points = points + 10
WHERE id = 2;
```

This adds 10 points to record `id = 2`; it **does not automatically record history** or guarantee that other related business changes succeed together. That is why the next concept, transactions, is needed.

### Parameterizing Queries from Java

When parameters originate from users or the business layer, use **`PreparedStatement`** and bound parameters instead of concatenating SQL strings:

```java
String sql = """
    SELECT id, owner_name, points
    FROM reward_accounts
    WHERE id = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, accountId);

    try (ResultSet rows = statement.executeQuery()) {
        if (rows.next()) {
            long id = rows.getLong("id");
            String owner = rows.getString("owner_name");
            long points = rows.getLong("points");
            // Map values to application data types.
        }
    }
}
```

This separates parameter data from statement structure and helps prevent **SQL injection**. The snippet assumes `connection` was created and will be properly managed and closed by the caller.

A query can be syntactically valid yet slow if it must scan many records. **Indexes** can accelerate certain searches, sorts, or joins, though they also add write and storage overhead. Index selection should be guided by actual queries and execution plans, not just column names.

## 6. Transaction: Grouping Multiple Changes into One Unit of Work

In the example of transferring 50 points from An to Binh, the application must make three related changes:

1. Deduct 50 points from An's account, provided An has enough points.
2. Add 50 points to Binh's account.
3. Insert a record into `point_transfers` to log history.

If step 1 succeeds while step 2 or 3 fails, the data no longer reflects the complete business event. A **transaction** groups operations so that **either all are confirmed (`COMMIT`), or uncommitted changes are canceled (`ROLLBACK`)** within the system's guarantees.

Illustrative SQL example:

```sql
BEGIN;

UPDATE reward_accounts
SET points = points - 50
WHERE id = 1 AND points >= 50;
-- The application MUST verify that exactly 1 row was updated.

UPDATE reward_accounts
SET points = points + 50
WHERE id = 2;
-- The application MUST verify that exactly 1 row was updated.

INSERT INTO point_transfers
    (from_account_id, to_account_id, points)
VALUES (1, 2, 50);

COMMIT;
```

**Note:** this is an *illustrative flow*, not a script safe to run blindly as a single block without checking outcomes. After each `UPDATE`, the application must inspect the affected row count. If it is not exactly one row, or if any statement errors, the application must invoke `ROLLBACK` and not proceed to `COMMIT`. In a successful transaction, An ends up with **70 points**, Binh with **80 points**, and **one** history record is added; total points across both accounts remain **150**.

Combining `WHERE points >= 50` with the subtraction directly inside `UPDATE` lets the database check the condition and update in one statement, avoiding the error-prone pattern of reading points into Java and overwriting with a value computed from potentially stale data. Exact concurrency behavior still depends on the DBMS and transaction isolation level.

### The Four ACID Properties

| Property | Core meaning | Applied to the example |
| --- | --- | --- |
| **Atomicity** | Transaction operations are committed together or rolled back together. | Cannot deduct points without crediting points when a transaction rolls back. |
| **Consistency** | A valid transaction moves data from one invariant-satisfying state to another. | Non-negative constraints, foreign keys, and transfer rules remain satisfied. |
| **Isolation** | Concurrent transactions interact according to a configured isolation level. | Two concurrent transfer requests must not spend the same points based on stale reads. |
| **Durability** | After `COMMIT` succeeds, data is protected per the store's durability commitment. | Transfer history and updated balances are preserved per configured guarantees. |

**ACID does not automatically solve every problem.** Different isolation levels allow or prevent different concurrency anomalies. Moreover, if the network drops right during `COMMIT`, the application may **not know for certain** whether the transaction succeeded. Blindly retrying could record a second transfer. For critical operations, design **idempotency keys**, unique constraints, status checks, or recovery mechanisms.

### Transaction Boundaries in Java

With JDBC, the application can disable auto-commit mode to control transactions explicitly:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // Execute debit, credit, and history insert using PreparedStatements.
        // Verify updated row counts and all required business rules.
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
```

This is a **transaction boundary skeleton**, not a complete transfer method: statement execution, row-count checks, and error policies must be implemented. The connection is closed via `try-with-resources`; in applications using connection pools or framework transaction managers, connection state and transaction lifecycle must follow that component's contract. If an error occurs at commit time, verify the outcome before retrying.

A local database transaction also does not implicitly cover sending emails, making HTTP calls, or writing to another service. Cross-system tasks require appropriate designs such as **outbox**, compensation workflows, or reliable event processing.

## 7. Connecting the Five Concepts in Persistence Design

The typical path of a Java feature can be expressed as:

1. **The business layer** receives the point-transfer request and validates input: positive point amount, distinct source and destination accounts.
2. **The data access layer** opens a connection to the **data store** and begins a **transaction**.
3. The application executes **queries/statements** against account and history **records**.
4. The **schema** checks types, keys, and constraints; the application checks additional business invariants.
5. If every step is valid, the application runs `COMMIT`; if a rollback-worthy error occurs, it runs `ROLLBACK`. The response is returned once the processing outcome is established.

When building real features, these five concepts map to subsequent topics in the module:

| Problem to solve | Related foundational concept |
| --- | --- |
| Choosing SQL, document, or key–value | Data store and record organization |
| Controlling identifiers and relationships | Records, keys, and schema |
| Preventing invalid or missing data | Schema, constraints, and business validation |
| Reading large lists efficiently | Queries, pagination, and indexes |
| Avoiding lost updates under concurrency | Transactions, isolation, and concurrency control |
| Changing columns or relationships while live | Schema and schema evolution |
| Recovering from failures | Durability, backups, logs, and recovery |
| Protecting personal data | Access control, parameterized queries, and store security |

## 8. Common Misconceptions

- **“Data in a Java variable is already saved.”** False: data in RAM and persistently written data have different lifecycles.
- **“A stored record is the same thing as a Java `record`.”** False: one is a stored unit of data, while the other is a Java type declaration syntax.
- **“A database without strict schemas means data needs no structure.”** False: data agreements and validation at appropriate layers are still necessary.
- **“Any `SELECT` with a `WHERE` clause is always fast.”** False: speed depends on data volume, indexes, filter selectivity, and the execution plan.
- **“Having `BEGIN` and `COMMIT` is enough for safety.”** False: you must check errors, affected row counts, isolation levels, and duplicate requests.
- **“A successful `COMMIT` means backups are unnecessary.”** False: transaction durability and disaster recovery address different classes of risk.

## 9. Self-Check

**Question 1.** An application stores `new RewardAccount(1, "An", 120)` in a local variable and then exits. Does a persistent record exist?

**Answer:** No. Creating a Java object does not prove any write was made to a storage system providing persistence.

**Question 2.** An `UPDATE reward_accounts SET points = points - 50 WHERE id = 1 AND points >= 50` statement updates **0 rows**. What should the application do before crediting the recipient account?

**Answer:** Stop the flow, roll back the transaction, and determine the cause (insufficient points or missing account). It must not proceed to credit points or `COMMIT`.

**Question 3.** The schema already has foreign keys from transfer history to accounts. Is a transaction still needed when debiting, crediting, and recording history?

**Answer:** Yes. Foreign keys validate referential integrity, but they do not ensure all three operations succeed or fail together as one unit.

**Question 4.** Why might a transfer request still need a unique request ID even when all statements are inside a transaction?

**Answer:** A transaction protects atomicity for **each individual execution**. When the application receives no response after `COMMIT`, the request may be retried; a request ID and uniqueness check prevent processing the business action twice.

After this lesson, always identify **where data lives**, **the unit of data**, **structural rules**, **access patterns**, and **transaction boundaries** whenever analyzing any persistence feature in Java.
