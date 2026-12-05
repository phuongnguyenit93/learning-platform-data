# Binding Parameters Instead of Concatenating Data into CQL

In applications using **Spring Data Cassandra**, query values typically come from HTTP requests, events, or business data: customer IDs, order IDs, notes, time ranges, and result counts. If these values are inserted directly into a **CQL (Cassandra Query Language)** string via concatenation, the code becomes hard to read, prone to syntax errors when quotes appear, susceptible to data type mismatches, and exposed to **CQL injection** risks.

**Prepared statements** solve this by keeping the **CQL statement structure fixed** and passing data separately through **bind markers** (`?` or `:name`). The Java driver prepares the statement, receives type metadata, and then executes it many times with different values. In Spring Data Cassandra, the same principle appears across `CqlSession`, `CqlTemplate`, `CassandraTemplate`, and repositories.

This lesson belongs to the **Prepared statement** chapter of the **SPRING_DATA_CASSANDRA** module. Examples use the Apache Cassandra Java driver **4.x** and **Spring Data Cassandra 4.5.x** APIs. Syntax and API details may vary by version; cross-check your project dependencies before integrating.

## 1. Learning objectives

After this lesson, you can:

1. Explain the difference between **concatenating data into a CQL string** and **binding data using bind markers**.
2. Use `CqlSession.prepare(...)`, `PreparedStatement`, and `BoundStatement` to write and read data with proper types.
3. Use **positional** and **named** bind markers, avoiding accidental parameter order swaps.
4. Distinguish where **binding is allowed** (data values, `LIMIT`, `TTL` in supported syntax) from where **it is not** (table/column names and CQL structure).
5. Understand how Spring Data Cassandra prepares and binds parameters via `CqlTemplate`, `CassandraTemplate`, and `@Query`.
6. Reuse statements appropriately; understand driver/server-side caching, metadata, and the impact on partition routing.
7. Handle `null`, `UNSET`, pagination, consistency, and data type errors without falling back to string concatenation.

## 2. Starting with a query-driven table

Suppose an application manages customer profiles. The primary query pattern is **reading or updating a profile by `customer_id`**, so `customer_id` is used as the partition key:

```sql
-- Single-node practice configuration only; do not use verbatim in production.
CREATE KEYSPACE IF NOT EXISTS sdc_bind_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS sdc_bind_lab.customer_profiles (
    customer_id uuid PRIMARY KEY,
    display_name text,
    note text,
    updated_at timestamp
);
```

In a multi-datacenter production environment, use a replication strategy and replication factor suited to your actual design; this lesson focuses on **passing values safely**, not replica placement strategy.

Example row:

| `customer_id` | `display_name` | `note` |
|---|---|---|
| `11111111-1111-1111-1111-111111111111` | `Nguyen A` | `O'Brien confirmed the order` |

The name and note here are just examples. Notably, `O'Brien` contains a **single quote**: this is one of the cases that commonly causes errors when using string concatenation.

## 3. What not to do: concatenating values directly into CQL

Java example you should not use:

```java
UUID customerId = UUID.fromString(
    "11111111-1111-1111-1111-111111111111"
);

String note = "O'Brien confirmed the order";

// DO NOT: data is concatenated directly into CQL syntax.
String unsafeCql =
    "UPDATE sdc_bind_lab.customer_profiles SET note = '" + note +
    "' WHERE customer_id = " + customerId;

session.execute(unsafeCql);
```

The resulting string looks like:

```sql
UPDATE sdc_bind_lab.customer_profiles
SET note = 'O'Brien confirmed the order'
WHERE customer_id = 11111111-1111-1111-1111-111111111111;
```

In CQL, the `'` in `O'Brien` terminates the string literal prematurely. The statement can fail with a **syntax error**; with malicious input and more complex concatenated structures, injecting input into syntax also introduces injection risks.

Other drawbacks of concatenation:

- `timestamp`, `uuid`, `decimal`, and collections require valid CQL literal syntax; ad-hoc string formatting is error-prone.
- When every value produces a different string, the application struggles to reuse a prepared statement and its metadata.
- Error logs may print customer data or sensitive fields embedded inside the CQL string.
- Manually escaping characters per context is easy to miss and **is not a sustainable security strategy**.
- Dynamically built CQL strings are hard to test, maintain, and audit for access policies.

**You do not need a crafted injection payload to see the problem**: a single valid apostrophe in a user's name already makes string concatenation brittle.

### 3.1. Why is escaping quotes alone not enough?

In CQL, a text literal can be written by doubling single quotes, such as `'O''Brien'`. However, replacing `'` with `''` in custom code **does not replace prepared statements**, because there are many other data types and syntactic positions.

Furthermore, inputs like **table names, column names, and sort directions** are not treated as text literals. There is no single "escape everything" function that can safely generate identifiers, protect values, and completely replace proper query design.

## 4. What to do instead: fixed CQL structure + bound data

Use `?` placeholders in CQL:

```java
String cql = """
    UPDATE sdc_bind_lab.customer_profiles
    SET note = ?
    WHERE customer_id = ?
    """;
```

At execution time, the driver binds `note` as the value for the `text` column and `customerId` as a `uuid` value. They are not concatenated into a new CQL string.

```mermaid
sequenceDiagram
    participant App as Java Application
    participant Driver as Java driver
    participant DB as Cassandra node
    App->>Driver: prepare("UPDATE ... note = ? WHERE customer_id = ?")
    Driver->>DB: PREPARE (CQL structure)
    DB-->>Driver: prepared id + data type metadata
    Driver-->>App: PreparedStatement
    App->>Driver: bind(note, customerId)
    Driver->>DB: EXECUTE (prepared id + encoded values)
    DB-->>Driver: write result
    Driver-->>App: ResultSet
```

The **prepare** cycle can be reused many times. When the preparation result remains cached, subsequent calls generally do not require the server to parse the same CQL from scratch.

### 4.1. Key benefits

| Benefit | Explanation |
|---|---|
| **Separates data from syntax** | Quotes and special characters in `text` are encoded as **values**, not parsed as CQL code |
| **Type safety** | Prepared metadata describes CQL types; the driver can validate codecs/values before sending |
| **Reusability** | A single prepared `INSERT/SELECT/UPDATE` can be bound with many parameter sets |
| **Reduced repeated overhead** | The server can reuse parse results and the driver can reuse metadata |
| **Routing support** | When the full partition key is present, the driver can compute the routing key and prefer appropriate replicas |
| **Observability** | Statement types and execution latencies can be recorded without logging sensitive values |

Prepared statements **do not automatically make every query faster**: `SELECT * FROM table` without a `WHERE` clause can still perform a wide scan even when prepared. What governs read scope is still **partition keys, clustering columns, indexes, and access patterns**.

## 5. Java driver 4.x: write example with PreparedStatement

A practical pattern is to create `PreparedStatement` instances once in a DAO/service tied to an active `CqlSession`.

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public class CustomerProfileWriter {

    private final CqlSession session;
    private final PreparedStatement insertProfile;
    private final PreparedStatement updateNote;

    public CustomerProfileWriter(CqlSession session) {
        this.session = session;

        this.insertProfile = session.prepare("""
            INSERT INTO sdc_bind_lab.customer_profiles
                (customer_id, display_name, note, updated_at)
            VALUES (?, ?, ?, ?)
            """);

        this.updateNote = session.prepare("""
            UPDATE sdc_bind_lab.customer_profiles
            SET note = ?, updated_at = ?
            WHERE customer_id = ?
            """);
    }

    public void insert(
        UUID customerId, String displayName, String note
    ) {
        BoundStatement statement = insertProfile.bind(
            customerId, displayName, note, Instant.now()
        );
        session.execute(statement);
    }

    public void changeNote(UUID customerId, String note) {
        BoundStatement statement = updateNote.bind(
            note, Instant.now(), customerId
        );
        session.execute(statement);
    }
}
```

Key points to note:

- `session.prepare(...)` creates an object describing the prepared CQL statement.
- `insertProfile.bind(...)` creates a **new `BoundStatement`** containing the bound data.
- The **parameter order** in `bind(...)` must match the order of `?` markers from left to right.
- `UUID` maps to `uuid`, `Instant` maps to `timestamp`, and `String` maps to `text` via driver-supported codecs.
- The same `insertProfile` is reused for many different customers; **you do not prepare a new statement per customer**.
- Do not open and close `CqlSession` per request; Spring Boot applications typically manage a shared session with connection pooling.

**Remember Cassandra semantics:** `INSERT` is typically an **upsert**. Parameter binding only addresses safe data transfer; it **does not add `IF NOT EXISTS`** or guarantee the row is newly created. If you require "write only if absent," use conditional CQL and check `ResultSet.wasApplied()`.

### 5.1. Testing with data containing quotes

```java
UUID id = UUID.fromString(
    "11111111-1111-1111-1111-111111111111"
);

CustomerProfileWriter writer = new CustomerProfileWriter(session);
writer.insert(id, "Nguyen A", "O'Brien confirmed the order");
writer.changeNote(id, "Note containing ' quote and -- comment characters");
```

In these calls, `'` and `--` are **contents of the text value**, and do not alter the prepared `INSERT` or `UPDATE` statement. Cassandra stores the exact passed value (within column type limits and CQL rules).

In `cqlsh` exercises, if you want to write the equivalent literal, you have to escape the string per CQL rules, such as `'O''Brien confirmed the order'`. In Java, however, **bind values instead of escaping manually**.

## 6. Positional binding, named binding, and BoundStatement immutability

### 6.1. Positional binding

```java
PreparedStatement prepared = session.prepare("""
    UPDATE sdc_bind_lab.customer_profiles
    SET display_name = ?, note = ?
    WHERE customer_id = ?
    """);

BoundStatement statement = prepared.bind()
    .setString(0, "Nguyen A")
    .setString(1, "O'Brien")
    .setUuid(2, customerId);

session.execute(statement);
```

Indexing starts at **0**:

| Position | Marker | Value |
|---|---|---|
| 0 | `display_name = ?` | `"Nguyen A"` |
| 1 | `note = ?` | `"O'Brien"` |
| 2 | `customer_id = ?` | `UUID customerId` |

Using indices handles cases where the same column appears multiple times, such as `created_at >= ? AND created_at < ?`. However, if you edit the CQL order and forget to update the bind order, runtime errors can occur—or worse, type-valid values can be silently swapped in meaning.

### 6.2. Binding by marker name

The Java driver supports `:name` markers:

```java
PreparedStatement prepared = session.prepare("""
    UPDATE sdc_bind_lab.customer_profiles
    SET display_name = :display_name,
        note = :note
    WHERE customer_id = :customer_id
    """);

BoundStatement statement = prepared.bind()
    .setString("display_name", "Nguyen A")
    .setString("note", "O'Brien")
    .setUuid("customer_id", customerId);

session.execute(statement);
```

With explicit names, Java code depends less on the positional order of placeholders. The Java driver can also name `?` markers after their corresponding columns, but when a column appears multiple times, the name may **not distinguish each position**. In that situation, use positional markers or explicit distinct names.

**Do not confuse bind marker names with table/column names.** In `:customer_id`, the `:` indicates a **value** bound at that condition's position, not a dynamically chosen column name.

### 6.3. BoundStatement is immutable

In Java driver 4.x, setters on `BoundStatement` return a **new object**. The following example is incorrect:

```java
BoundStatement statement = prepared.bind();

statement.setString("note", "Verified"); // Return value is discarded.
statement.setUuid("customer_id", customerId);

session.execute(statement); // Variables may still be UNSET.
```

You must capture the returned value:

```java
BoundStatement statement = prepared.bind();
statement = statement.setString("note", "Verified");
statement = statement.setUuid("customer_id", customerId);
session.execute(statement);
```

Or chain calls:

```java
BoundStatement statement = prepared.bind()
    .setString("note", "Verified")
    .setUuid("customer_id", customerId);
```

When setting many fields or execution options, use `boundStatementBuilder()` to avoid intermediate objects:

```java
BoundStatement statement = prepared.boundStatementBuilder()
    .setString("note", "Verified")
    .setUuid("customer_id", customerId)
    .build();
```

**Concurrency distinction:** `PreparedStatement` is thread-safe by default and can be shared across threads, and immutable `BoundStatement` instances can be shared safely, whereas `BoundStatementBuilder` is **mutable** and should not be shared across requests or threads.

## 7. Binding the right types: UUID, time, and null

### 7.1. Right Java type for each CQL type

| CQL type | Common Java type in driver 4.x | How to bind |
|---|---|---|
| `uuid` | `UUID` | `setUuid(...)` or `bind(UUID)` |
| `text` / `varchar` | `String` | `setString(...)` |
| `timestamp` | `Instant` | `setInstant(...)` |
| `int` | `int` / `Integer` | `setInt(...)` |
| `bigint` | `long` / `Long` | `setLong(...)` |
| `decimal` | `BigDecimal` | `setBigDecimal(...)` |
| `date` | `LocalDate` | `setLocalDate(...)` |

Prepared statement metadata tells the driver the CQL type of each position. Do not convert a timestamp into an arbitrary string in the application's local timezone, or convert a `decimal` into a `double` when business logic requires exact decimal precision.

Example of a time-range query within a partition:

```sql
-- Additional illustrative table for orders:
CREATE TABLE IF NOT EXISTS sdc_bind_lab.orders_by_customer_month (
    customer_id uuid,
    order_month text,
    created_at timestamp,
    order_id uuid,
    total decimal,
    PRIMARY KEY ((customer_id, order_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Using `Instant` for the time range:

```java
PreparedStatement findInRange = session.prepare("""
    SELECT order_id, created_at, total
    FROM sdc_bind_lab.orders_by_customer_month
    WHERE customer_id = ?
      AND order_month = ?
      AND created_at >= ?
      AND created_at < ?
    """);

BoundStatement statement = findInRange.bind(
    customerId,
    "2026-11",
    Instant.parse("2026-11-20T00:00:00Z"),
    Instant.parse("2026-11-26T00:00:00Z")
);

session.execute(statement);
```

`customer_id` + `order_month` form the **full composite partition key**. `created_at` is the first clustering column, so the range condition has a valid access path. **Bind markers do not make a CQL query valid if it violates partition/clustering rules.**

### 7.2. CQL NULL and UNSET are not the same

In mutations, three states must be distinguished:

| Variable state | Typical meaning during a write |
|---|---|
| Concrete value | Writes the corresponding value |
| `NULL` | For a regular column, may create a tombstone / delete the existing value |
| `UNSET` | Skips writing that column, leaving it unchanged in the mutation |

With native protocol v4 and above (Cassandra 2.2+), the driver supports `UNSET` for variables in allowed CQL positions.

Prepared example:

```java
PreparedStatement update = session.prepare("""
    UPDATE sdc_bind_lab.customer_profiles
    SET note = ?, updated_at = ?
    WHERE customer_id = ?
    """);
```

**Clearing `note`:**

```java
BoundStatement clearNote = update.bind()
    .setToNull(0)
    .setInstant(1, Instant.now())
    .setUuid(2, customerId);

session.execute(clearNote);
```

**Keeping `note` unchanged, updating only `updated_at`:**

```java
BoundStatement keepNote = update.bind()
    .unset(0)
    .setInstant(1, Instant.now())
    .setUuid(2, customerId);

session.execute(keepNote);
```

`UNSET` **cannot replace `NULL` everywhere**: partition/clustering keys and required CQL condition variables must be validly supplied. Check protocol and statement rules accordingly.

**Be careful with mappers:** depending on how `CassandraTemplate` or a mapper handles null properties, skipping a column vs. writing null can behave differently. Never infer semantics solely from the Java object type; integration-test mutations when data involves TTLs/tombstones.

## 8. Where can values be bound? Where can't they?

Bind markers represent **data values** in supported CQL positions, not arbitrary syntax fragments.

### 8.1. Typical valid positions

```sql
-- Key value in WHERE.
SELECT display_name
FROM sdc_bind_lab.customer_profiles
WHERE customer_id = ?;

-- Written values and keys in INSERT.
INSERT INTO sdc_bind_lab.customer_profiles
(customer_id, display_name, note)
VALUES (?, ?, ?);

-- Values in UPDATE.
UPDATE sdc_bind_lab.customer_profiles
SET note = ?
WHERE customer_id = ?;

-- Values in CAS/LWT condition.
INSERT INTO sdc_bind_lab.customer_profiles
(customer_id, display_name)
VALUES (?, ?)
IF NOT EXISTS;

-- LIMIT can also accept a bind marker.
SELECT customer_id, display_name
FROM sdc_bind_lab.customer_profiles
LIMIT ?;
```

CQL also supports bind markers for appropriate `TTL` and `TIMESTAMP` values, for example:

```sql
INSERT INTO sdc_bind_lab.customer_profiles
(customer_id, display_name)
VALUES (?, ?)
USING TTL ?;
```

**Constraint:** a bound `LIMIT` must still be range-validated in the application. For example, cap an API within **1..100** so callers cannot request millions of rows. `LIMIT 20` without a `WHERE` clause still **does not produce the 20 newest rows across the entire cluster**.

### 8.2. Table names, column names, and CQL clauses cannot be bound values

The following examples are **not valid prepared CQL**:

```sql
-- Invalid: a bind marker cannot replace a table name.
SELECT * FROM ? WHERE customer_id = ?;

-- Invalid: a bind marker cannot replace a column name.
SELECT * FROM sdc_bind_lab.customer_profiles WHERE ? = ?;

-- Invalid: a bind marker cannot represent an arbitrary ORDER BY clause.
SELECT * FROM sdc_bind_lab.orders_by_customer_month
WHERE customer_id = ? AND order_month = ?
ORDER BY ?;
```

One controlled way to handle dynamic table/column selection is an **allowlist**:

```java
public final class TableSelector {

    public static String approvedTable(String tableKey) {
        return switch (tableKey) {
            case "profiles" -> "sdc_bind_lab.customer_profiles";
            case "orders" -> "sdc_bind_lab.orders_by_customer_month";
            default -> throw new IllegalArgumentException(
                "Unsupported table"
            );
        };
    }
}
```

The application uses only table name strings **predefined** in trusted code or configuration. Never feed raw input such as `request.getParameter("table")` directly into CQL.

If you need to sort by different fields, select from a set of **known valid CQL templates**. In Cassandra, `ORDER BY` must also conform to clustering columns and partition key constraints; syntactic validation alone is not enough.

### 8.3. Dynamic queries should change structure intentionally

Suppose a client may or may not pass a `created_at >= ...` condition. These are **two distinct CQL structures**, so prepare **two fixed statements**:

```java
PreparedStatement listMonth = session.prepare("""
    SELECT order_id, created_at
    FROM sdc_bind_lab.orders_by_customer_month
    WHERE customer_id = ? AND order_month = ?
    LIMIT ?
    """);

PreparedStatement listSince = session.prepare("""
    SELECT order_id, created_at
    FROM sdc_bind_lab.orders_by_customer_month
    WHERE customer_id = ? AND order_month = ? AND created_at >= ?
    LIMIT ?
    """);
```

Select `listMonth` or `listSince` based on the validated request, then bind the data. Do not generate thousands of nearly identical CQL strings by embedding timestamp literals, as that fragments the prepared statement cache.

## 9. Binding LIMIT properly while avoiding wide scans

Example DAO reading a customer's orders within a month:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public class MonthlyOrderReader {

    private final CqlSession session;
    private final PreparedStatement latest;

    public MonthlyOrderReader(CqlSession session) {
        this.session = session;
        this.latest = session.prepare("""
            SELECT order_id
            FROM sdc_bind_lab.orders_by_customer_month
            WHERE customer_id = ? AND order_month = ?
            LIMIT ?
            """);
    }

    public List<UUID> latestOrderIds(
        UUID customerId, String month, int requestedLimit
    ) {
        if (requestedLimit < 1 || requestedLimit > 100) {
            throw new IllegalArgumentException("limit must be between 1 and 100");
        }

        List<UUID> ids = new ArrayList<>();

        for (Row row : session.execute(
            latest.bind(customerId, month, requestedLimit))) {
            ids.add(row.getUuid("order_id"));
        }

        return ids;
    }
}
```

The ordering within **one partition** relies on the clustering order `created_at DESC`. A query without `WHERE customer_id = ... AND order_month = ...` will not have the same performance characteristics, even with the same bound `LIMIT = 20`.

Do not use:

```java
// Do not: read wide data into Java and filter/sort there.
session.execute("SELECT * FROM sdc_bind_lab.orders_by_customer_month");
```

when the business logic only needs a single partition. **Prepared statements help CQL statements get processed and bound properly; they do not redesign your Cassandra schema for you.**

## 10. Spring Data Cassandra: CqlTemplate, CassandraTemplate, and Repository

You do not always need to call `session.prepare(...)` manually. Spring Data integrates statement preparation across multiple API layers.

### 10.1. CqlTemplate: passing fixed CQL with args

`CqlTemplate` provides overloads taking a parameter list. When given **CQL and args**, the template performs appropriate preparation/binding instead of forcing developers to concatenate values into strings.

Example:

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerNameReader {

    private final CqlTemplate cqlTemplate;

    public CustomerNameReader(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public String getDisplayName(UUID customerId) {
        return cqlTemplate.queryForObject(
            """
            SELECT display_name
            FROM sdc_bind_lab.customer_profiles
            WHERE customer_id = ?
            """,
            String.class,
            customerId
        );
    }
}
```

`queryForObject` is intended for cases expecting a single row and a single column and can throw an exception if the row count does not match. If "profile not found" is a normal case, design a way to return `Optional`, handle the exception, or use another suitable read API.

A write example for reference:

```java
cqlTemplate.execute(
    """
    UPDATE sdc_bind_lab.customer_profiles
    SET note = ?
    WHERE customer_id = ?
    """,
    "O'Brien confirmed the order",
    customerId
);
```

Keep in mind that `execute` for a write may return an applied status; an **unconditional write** does not prove the row existed beforehand. To check conditions, use CQL `IF NOT EXISTS`/`IF EXISTS` and handle the result according to LWT rules.

### 10.2. CassandraTemplate: entity mapping and default preparation

`CassandraTemplate` maps data between Java entities and Cassandra rows. According to the Spring Data Cassandra 4.5 documentation, prepared statements are **enabled by default** in the template and can be controlled via `setUsePreparedStatements(true/false)` when needed.

Suppose we have a `CustomerProfile` entity mapping the `customer_profiles` table:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_profiles")
public class CustomerProfile {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("display_name")
    private String displayName;

    @Column("note")
    private String note;

    @Column("updated_at")
    private Instant updatedAt;

    public CustomerProfile() {}

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID value) { customerId = value; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }

    public String getNote() { return note; }
    public void setNote(String value) { note = value; }

    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant value) { updatedAt = value; }
}
```

Spring Boot's `CqlSession` must point to the `sdc_bind_lab` keyspace if `@Table("customer_profiles")` does not specify the keyspace directly.

A method using `CassandraTemplate`:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerProfileLookup {

    private final CassandraTemplate template;

    public CustomerProfileLookup(CassandraTemplate template) {
        this.template = template;
    }

    public CustomerProfile find(UUID id) {
        SimpleStatement query = SimpleStatement.newInstance(
            """
            SELECT customer_id, display_name, note, updated_at
            FROM customer_profiles
            WHERE customer_id = ?
            """,
            id
        );

        return template.selectOne(query, CustomerProfile.class);
    }
}
```

**Common pitfall:** `SimpleStatement.newInstance(cql, id)` is a **Java driver** statement object. When passing a `SimpleStatement` to `CassandraTemplate` with preparation enabled, **the template extracts the query and parameters and prepares/binds them** as defined by Spring Data. However, if you call `session.execute(SimpleStatement.newInstance(...))` directly, it is **not automatically** a `PreparedStatement`; the driver may execute it as a simple statement with values according to its protocol.

Spring Data also supports `template.selectOne(Query.query(Criteria.where("customer_id").is(id)), CustomerProfile.class)`. The Query API builds statements from mapping metadata, usually without needing hand-written CQL strings.

### 10.3. Repository: do not concatenate input in @Query

Repository definition:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {

    @Query("""
        SELECT customer_id, display_name, note, updated_at
        FROM customer_profiles
        WHERE customer_id = ?0
        """)
    Optional<CustomerProfile> lookupByCustomer(UUID customerId);
}
```

Here `?0` is **Spring Data repository's method parameter reference syntax**, which differs from `?` in a Java driver **CQL prepared statement**. Spring Data creates and binds the corresponding query at execution time; `customerId` is not concatenated as a UUID literal into the query string in source code.

For a simple primary-key lookup, `repository.findById(customerId)` is sufficient and usually preferable to defining a redundant `@Query`. The `@Query` example mainly illustrates how Spring Data receives input parameters.

**Note:** a clean method name or a `@Query` with markers does not turn an unindexed regular-column query into a good query. If `findByNote(String note)` generates a condition on `note` (an unindexed regular column), Cassandra may still reject it or require wide filtering. Queries must always fit the table design.

### 10.4. API comparison table

| API | How binding is used | Level of control |
|---|---|---|
| `CqlSession.prepare(...)` | `PreparedStatement.bind(...)`, `BoundStatement` | Highest: statements, codecs, consistency, paging, timeouts |
| `CqlTemplate` | `queryForObject(cql, type, args...)` or callbacks | Manual CQL, but manages prepare/bind and Spring exception translation |
| `CassandraTemplate` | `Query/Criteria`, `SimpleStatement`, or entity API | Entity mapping, prepared statements enabled by default |
| `CassandraRepository` | Method parameters, `@Query`, query derivation | Concise code, domain-model-driven queries |

All four approaches still require **valid CQL and query-driven schemas**. Choosing an abstraction should be based on query complexity and how much metadata/driver control you need.

## 11. Prepare once, bind many times—and how caching works

### 11.1. PreparedStatement is not BoundStatement

`PreparedStatement` represents the **prepared query structure and metadata**, which can be reused. `BoundStatement` represents **a single execution with a specific set of values**.

```java
PreparedStatement find = session.prepare("""
    SELECT display_name
    FROM sdc_bind_lab.customer_profiles
    WHERE customer_id = ?
    """);

BoundStatement forA = find.bind(
    UUID.fromString("11111111-1111-1111-1111-111111111111")
);

BoundStatement forB = find.bind(
    UUID.fromString("22222222-2222-2222-2222-222222222222")
);

session.execute(forA);
session.execute(forB);
```

Two requests share `find` without **sharing a mutable builder object** or overwriting another request's parameter values.

### 11.2. Where does caching live?

Java driver 4.x and Cassandra maintain caches/metadata for prepared statements:

| Layer | Role |
|---|---|
| **Application** | Holds `PreparedStatement` references in DAOs/services to avoid calling prepare repeatedly |
| **Driver `CqlSession`** | Caches prepared statements by query string and relevant execution parameters |
| **Cassandra node** | Receives `PREPARE`, parses CQL, and keeps prepared metadata/ID for reuse |
| **Protocol** | On execution, sends the prepared ID and encoded values instead of re-parsing the full text |

Driver-side caching in Java driver 4.x means re-preparing the **same CQL** does not necessarily trigger a new network round-trip. Still, prepare static queries **once over the DAO/session lifecycle** rather than calling prepare on every request unnecessarily.

The cache key takes into account the **exact CQL string** and execution parameters used for preparation. Different whitespace or embedded literals create separate entries. Do not generate countless query variants just because `customerId`, `timestamp`, or `LIMIT` differs; those values belong in bind parameters.

### 11.3. Re-preparing across multiple nodes

Cassandra does not guarantee every node holds the exact same prepared metadata in memory at all times. The driver can prepare across relevant nodes; when a coordinator returns `UNPREPARED`, the driver typically **re-prepares and retries**. This can introduce transient latency spikes, especially during node restarts or topology changes.

Do not react to `UNPREPARED` errors by switching the whole application to CQL string concatenation. If it happens frequently, inspect:

- Java driver version and configuration.
- Node restart frequency and cluster health.
- Number of distinct query texts generated by the application.
- Prepared cache size/eviction, especially if preparing many literal variants.
- Schema deployment timing and schema agreement.

Some driver versions expose a `cql-prepared-cache-size` metric. Measure it alongside prepared statement counts, request latency, and re-prepare rates; **do not** blindly claim "preparing is always faster" for a query executed only once.

### 11.4. Schema changes and SELECT *

Prepared result metadata can depend on the column list. In Cassandra **3.x and older protocols**, preparing `SELECT *` and later adding/dropping columns can cause stale result metadata and data decoding errors in certain situations.

Better example:

```sql
SELECT customer_id, display_name, note, updated_at
FROM sdc_bind_lab.customer_profiles
WHERE customer_id = ?;
```

instead of:

```sql
SELECT *
FROM sdc_bind_lab.customer_profiles
WHERE customer_id = ?;
```

Cassandra 4 with native protocol v5 improves stale result metadata handling, yet **explicitly listing needed columns** still keeps the API contract clear, reduces unnecessary payload, and makes migrations easier to control.

When changing table/column names, data types, or primary schemas, manage **migrations** and compatibility across multiple application versions. Prepared statements are not a migration tool and will not fix queries that have become invalid.

## 12. Prepared statements, consistency, and paging

### 12.1. Parameter binding and consistency level are two separate decisions

A `BoundStatement` can configure a consistency level:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

BoundStatement statement = prepared.bind(customerId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(statement);
```

This snippet assumes `prepared` corresponds to a query with **one** `customer_id = ?` marker and that the cluster has a suitable replication strategy. `LOCAL_QUORUM` is an example, not a universal default for every system.

Bound parameters let the driver identify the partition key for better routing; **consistency level** governs replica response requirements. Neither replaces the other, and neither makes a query without a partition key efficient.

### 12.2. LIMIT is different from paging

`LIMIT ?` caps the **total number of rows returned by the statement**. Driver `setPageSize(...)` limits the number of rows fetched per page (subject to protocol/server constraints).

Example:

```java
BoundStatement statement = latest.bind(customerId, "2026-11", 100)
    .setPageSize(20);
```

Suppose `latest` is the prepared query `WHERE customer_id = ? AND order_month = ? LIMIT ?`. The statement caps total results at **100 rows**, while the driver typically fetches results in pages of **20 rows** (potentially requiring multiple fetch round-trips).

- `LIMIT` does not establish a global order across multiple partitions.
- Paging state is not an `OFFSET` that lets you jump to an arbitrary page.
- Reading through all pages still consumes the entire result scope; a small fetch size does not "rescue" a very wide scan.
- When implementing an HTTP cursor, preserve the exact query shape and matching bind values, and avoid reusing paging state for a different query.

### 12.3. Timeouts and idempotence

Even when using prepared statements, an `INSERT` or `UPDATE` can time out or lose connection after the server has already applied the mutation. Retries must be based on the **idempotency of the business operation**, not merely on the statement being prepared.

Statements can be marked idempotent so the driver can apply appropriate retry or speculative execution policies; **do not mark a counter increment or an operation with non-idempotent side effects as idempotent** just to reduce errors. With `INSERT IF NOT EXISTS` or CAS versioning, a retry after timeout might return `[applied] = false` even though the first request succeeded; use idempotency keys and reconciliation when required by business logic.

## 13. Common errors when binding parameters

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| `InvalidQueryException`, syntax error near `?` | Using a marker where CQL disallows it, or sending CQL with markers through a non-preparing API | Check syntax, use driver prepare/bind |
| `CodecNotFoundException` or `IllegalArgumentException` | Java type incompatible with CQL type, or wrong argument count | Match prepared variable metadata and codecs |
| Wrong results even though CQL runs | Swapped order of markers of the same type (e.g., two `text` markers reversed) | Use named markers or tests verifying parameter alignment |
| `BoundStatement` still has UNSET | Called setter while discarding the returned immutable object | Chain or reassign the returned object |
| `Invalid null key` | Bound null/UNSET to a required partition key | Validate keys before execution |
| Many `PREPARE` calls and bloated cache | Building CQL with per-request literals | Fix the query shape, move values to markers |
| Frequent `UNPREPARED` errors | Node restarts, server cache evictions, too many query variants | Inspect cluster health, driver reprepare, and cache |
| Query still very slow even when prepared | Missing partition key, many tombstones/partitions, poor index | Fix schema/query and measure I/O and latency |
| `?0` passed straight into `session.prepare` | Confusing repository `@Query` parameter syntax with CQL markers | Use `?`/`:name` for driver, `?0` in Spring repository |
| `SELECT *` decode errors after schema change | Stale prepared result metadata in older setups/versions | List columns explicitly, coordinate schema migrations and versions |
| `LIMIT ?` bound with a huge number | Missing validation on requested limit | Cap the limit range and protect the API |
| Assuming bound parameters secure all dynamic queries | Table/column/`ORDER BY` still concatenated from input | Use allowlists and pre-designed query shapes |

### 13.1. Diagnostic workflow

1. **Identify the actual statement**: Is the CQL fixed or dynamically concatenated? Which parameters are bound?
2. **Check the CQL schema**: column types, partition key, clustering, keyspace/table names.
3. **Check binder metadata**: parameter order/types, `NULL`/`UNSET`, Java driver codecs.
4. **Check versions**: Cassandra Server, Java driver, Spring Data Cassandra, and protocol version.
5. **Separate prepare errors from execution errors**: syntax/schema issues often surface right at `prepare()`; timeout/consistency errors typically happen at execution.
6. **Assess performance**: Is partition routing active, is the query reading too widely, are there too many variants in the prepared cache?
7. **Test edge-case inputs**: quotes, Unicode, empty strings, timezones, null values, invalid UUIDs.

Never log bind values containing sensitive data just for debugging. Prefer logging a **query identifier**, operation name, duration, error status, endpoint, and correlation ID in accordance with security policy.

## 14. Hands-on exercises

### Exercise 1 — Fixing string concatenation code

Given the snippet:

```java
String cql = "UPDATE sdc_bind_lab.customer_profiles " +
    "SET note = '" + note +
    "' WHERE customer_id = " + customerId;
session.execute(cql);
```

**Task:** Rewrite it using `session.prepare("UPDATE ... SET note = ? WHERE customer_id = ?")` and `bind(note, customerId)`. Test with `note = "O'Brien"` and explain why the data is not interpreted as CQL syntax.

### Exercise 2 — Positional vs. named markers

Given the query:

```sql
SELECT order_id
FROM sdc_bind_lab.orders_by_customer_month
WHERE customer_id = ?
  AND order_month = ?
  AND created_at >= ?
  AND created_at < ?;
```

**Task:** Bind parameters in the right order: `UUID`, `String`, `Instant`, `Instant`. Then rewrite using named markers `:customer_id`, `:month`, `:from_time`, `:to_time`.

**Hint:** Because both timestamps are `Instant`, swapping them will **not trigger a codec error** but will query the wrong time window.

### Exercise 3 — Explaining the immutability example

```java
BoundStatement statement = prepared.bind();
statement.setUuid(0, customerId);
session.execute(statement);
```

**Question:** Where is the bug? Fix it using reassignment or setter chaining.

**Answer:** `setUuid` returns a new `BoundStatement`; the code discards the return value.

### Exercise 4 — Spotting invalid markers

Select the clauses where a marker can be used:

- `WHERE customer_id = ?`
- `LIMIT ?`
- `FROM ?`
- `WHERE ? = customer_id`
- `USING TTL ?`

**Answer:** Value positions such as `customer_id = ?`, `LIMIT ?`, and `TTL ?` are valid in supported syntax. Table or column names cannot be replaced with bind markers.

### Exercise 5 — Reducing query variants

An endpoint generates CQL:

```java
String cql = "SELECT display_name FROM sdc_bind_lab.customer_profiles " +
    "WHERE customer_id = " + customerId;
```

After 100,000 requests for 100,000 customers, the app produces many distinct CQL strings.

**Task:** Switch to a single fixed query with a `?` marker, hold a `PreparedStatement` in the DAO, and create a new `BoundStatement` for each `customerId`. Explain the effect on the prepared cache and routing keys.

### Exercise 6 — NULL or UNSET?

Given `UPDATE ... SET note = ?, updated_at = ? WHERE customer_id = ?`.

**Task:** Write two binding snippets: one that **clears `note`** using `setToNull(0)`, and one that **preserves `note`** using `unset(0)`. Explain tombstone risks and the limitations of `UNSET`.

### Exercise 7 — Key-based access API

Write an endpoint retrieving a profile by `customer_id` using `CassandraTemplate.selectOne(SimpleStatement, CustomerProfile.class)` or repository `findById`. Explain why you should not call `findAll()` and filter in Java, and why prepared statements do not fix a full-table scan.

### Exercise 8 — Reading Spring Data code

In a repository:

```java
@Query("SELECT * FROM customer_profiles WHERE customer_id = ?0")
Optional<CustomerProfile> lookupByCustomer(UUID id);
```

**Question:** Which syntax does `?0` belong to? If written directly with the Java driver's `session.prepare(...)`, what would the corresponding marker be?

**Answer:** `?0` is Spring Data repository's index-based parameter marker. Driver CQL uses `?` or `:name`.

## 15. Self-check questions

1. **Why shouldn't you concatenate Strings into CQL?** Error-prone syntax and types, injection risks, hard-to-cache query text variants, and potential data exposure in logs.
2. **Does a `PreparedStatement` contain a specific request's `customerId` value?** No. `BoundStatement` holds the values for a given execution.
3. **What does `PreparedStatement.bind(...)` do?** Binds values to bind variables and creates an executable statement.
4. **Is BoundStatement in 4.x mutable?** The default implementation is immutable; setters return a new object. The builder is mutable and not thread-safe.
5. **Can you bind a table name as `FROM ?`?** No. Table names must come from an allowlist or trusted query shapes.
6. **Can you bind `LIMIT`?** Yes, in supported CQL syntax; the application must still validate the value and query scope.
7. **If a query is prepared but lacks a partition key, will it be fast?** Not necessarily; it may still perform a wide scan.
8. **Does Spring Data Cassandra 4.5 automatically use prepared statements in CassandraTemplate?** Yes, enabled by default; verify your actual configuration and method overloads.
9. **What is the difference between CqlTemplate and the Java driver directly?** `CqlTemplate` manages prepare/bind and Spring exception translation; the raw driver gives fine-grained control over `PreparedStatement`/`BoundStatement`.
10. **Why is `UNSET` different from `NULL`?** `UNSET` skips updating the column; `NULL` in a mutation typically represents deletion/tombstone.
11. **Should you prepare a separate CQL statement for each distinct UUID?** No. Keep the query fixed and bind different UUIDs.
12. **Do prepared statements guarantee data consistency?** No. Consistency level, replication, and conditional writes are separate decisions.

## References

- [Apache Cassandra Java Driver 4.19 — Prepared statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/): `prepare`, `bind`, named markers, cache, `UNSET`, and reprepare.
- [Apache Cassandra Java Driver 4.19 — Performance](https://apache.github.io/cassandra-java-driver/4.19.0/core/performance/): preparation cost, routing, and statement reuse practices.
- [Apache Cassandra Java Driver 4.19 — PreparedStatement API](https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/cql/PreparedStatement.html): `bind` and `boundStatementBuilder`.
- [Apache Cassandra Java Driver 4.19 — SettableByIndex API](https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/data/SettableByIndex.html): `setToNull`, `setUuid`, `setInstant`, and data types.
- [Spring Data Cassandra 4.5 — Prepared Statements](https://www.springframework.org/spring-data/cassandra/reference/4.5/cassandra/prepared-statements.html): `CqlTemplate`, `CassandraTemplate`, default preparation, and driver caching.
- [Spring Data Cassandra 4.5 — CqlTemplate API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/cql/CqlTemplate.html): overloads accepting CQL and arguments.
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): repository parameters, query derivation, and query options.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): bind markers in values, `LIMIT`, `TTL`, `TIMESTAMP`, and prepared cache.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): partition keys, clustering columns, and query-driven table design.
