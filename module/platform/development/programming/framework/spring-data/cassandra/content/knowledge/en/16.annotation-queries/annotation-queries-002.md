# Positional and Named Parameter Binding in Spring Data Cassandra @Query

In **Spring Data Cassandra**, the `@Query` annotation lets you declare a CQL statement directly on a `CassandraRepository` method. However, a CQL query usually depends on values from an API or business layer: a tenant ID, date, order ID, or timestamp. **Parameter binding** is the mechanism for passing those values into the query without concatenating CQL strings manually.

This lesson belongs to the **@Query Queries** chapter in the **SPRING_DATA_CASSANDRA** module. The focus is on the two forms supported by repository string queries:

- **Positional (index-based):** `?0`, `?1`, `?2` — references Java method parameters by **0-based** index.
- **Named:** `:tenantId`, `:eventDay` — maps to named parameters, typically via `@Param`.

We will compare these with **Java driver/CqlTemplate** bind markers, build a repository for a composite partition key, explain how Spring Data converts types, and examine binding errors, security, performance, and Cassandra query limitations. The examples target modern Spring Data Cassandra with Java driver 4.x; always verify exact API signatures against your project's versions.

## 1. Why Bind Parameters Instead of Concatenating Strings?

Suppose an application has an endpoint to fetch events for tenant `shop-42` on `2026-11-25`. Building CQL by string concatenation is hard to control:

```java
// Avoid this: external input is injected directly into CQL syntax.
String cql = "SELECT * FROM commerce.events_by_tenant_day " +
    "WHERE tenant_id = '" + tenantId + "' " +
    "AND event_day = '" + eventDay + "'";
```

This approach causes several problems:

1. You have to convert and escape every value type manually, which is error-prone for single quotes, dates/times, and UUIDs.
2. It introduces **CQL injection** risks if untrusted values are spliced into the query structure.
3. It makes source code harder to read and harder to reorder conditions.
4. It easily bypasses the type-safe value handling and binding mechanisms provided by Spring Data and the driver.

With `@Query`, the CQL text remains fixed while parameters flow through the binding mechanism:

```java
@Query("SELECT * FROM events_by_tenant_day " +
       "WHERE tenant_id = ?0 AND event_day = ?1")
List<TenantEvent> findByDay(String tenantId, LocalDate eventDay);
```

The framework parses `?0` and `?1`, then applies the parameter values to the executed statement. At runtime, the mapping layer and driver handle the appropriate data types and markers instead of having developers embed values as CQL literals.

```mermaid
flowchart LR
    A["Repository method + Java arguments"] --> B["@Query: parse placeholders"]
    B --> C["Spring Data mapping / conversion"]
    C --> D["Java driver: CQL + bind values"]
    D --> E["Cassandra coordinator"]
    E --> F["Replicas by partition key"]
```

**Important:** Binding only passes **data values** safely; it does not turn a query missing a partition key into one that Cassandra can execute efficiently.

## 2. Schema Setup: Composite Partition Key and Entity

To illustrate binding multiple parameters, consider a table serving "events for a tenant on a specific day":

```sql
-- Assume the commerce keyspace already exists with an appropriate RF and topology.
CREATE TABLE commerce.events_by_tenant_day (
    tenant_id text,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);

INSERT INTO commerce.events_by_tenant_day (
    tenant_id, event_day, occurred_at, event_id, event_type, payload
) VALUES (
    'shop-42',
    '2026-11-25',
    '2026-11-25T09:30:00Z',
    11111111-1111-1111-1111-111111111111,
    'ORDER_CREATED',
    '{"orderId":"O-1"}'
);
```

Key structure:

| Column | Role | Corresponding Java Type |
| --- | --- | --- |
| `tenant_id` | Part 1 of the **composite partition key** | `String` |
| `event_day` | Part 2 of the **composite partition key** | `LocalDate` |
| `occurred_at` | Clustering column 1 | `Instant` |
| `event_id` | Clustering column 2 | `UUID` |
| `event_type`, `payload` | Regular data columns | `String` |

**Both partition key components must appear together** in queries designed to read a single partition. `occurred_at` is the first clustering column, so valid time-range conditions can be added once the full partition is identified.

### 2.1. Java Key Class

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class TenantEventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    public TenantEventKey() {}

    public String getTenantId() { return tenantId; }
    public void setTenantId(String value) { tenantId = value; }

    public LocalDate getEventDay() { return eventDay; }
    public void setEventDay(LocalDate value) { eventDay = value; }

    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant value) { occurredAt = value; }

    public UUID getEventId() { return eventId; }
    public void setEventId(UUID value) { eventId = value; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantEventKey)) return false;
        TenantEventKey that = (TenantEventKey) other;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(occurredAt, that.occurredAt)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, eventDay, occurredAt, eventId);
    }
}
```

`@PrimaryKeyClass` represents the **full primary key**, containing both the partition key and clustering columns. For queries listing multiple events on a given day, only the two values belonging to the **composite partition key** are needed.

### 2.2. Mapped Entity

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_day")
public class TenantEvent {

    @PrimaryKey
    private TenantEventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public TenantEvent() {}

    public TenantEventKey getKey() { return key; }
    public void setKey(TenantEventKey key) { this.key = key; }

    public String getEventType() { return eventType; }
    public void setEventType(String value) { eventType = value; }

    public String getPayload() { return payload; }
    public void setPayload(String value) { payload = value; }
}
```

The examples assume the application configures `commerce` as its default keyspace (for instance, `spring.cassandra.keyspace-name: commerce`). Then `FROM events_by_tenant_day` resolves to the right table. If the session has no default keyspace, use the qualified name `commerce.events_by_tenant_day` in CQL.

## 3. Positional Binding: `?0`, `?1`, and `?2`

In `org.springframework.data.cassandra.repository.Query`, placeholders `?0`, `?1`, ... are supported for string queries. Indices are **zero-based**, following the order of bindable parameters on the repository method.

### 3.1. Two-Parameter Example

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 LIMIT 50")
    List<TenantEvent> findRecentInDay(
        String tenantId,
        LocalDate eventDay
    );
}
```

Mapping table:

| Placeholder in `@Query` | Method Argument | Java Type | CQL Column |
| --- | --- | --- | --- |
| `?0` | First parameter: `tenantId` | `String` | `tenant_id text` |
| `?1` | Second parameter: `eventDay` | `LocalDate` | `event_day date` |

Invocation:

```java
List<TenantEvent> events = repository.findRecentInDay(
    "shop-42",
    LocalDate.parse("2026-11-25")
);
```

Logically, the CQL runs with these two bound values rather than Java string concatenation. `LIMIT 50` is a fixed cap in the query; the method name does not need to match CQL column names because `@Query` supplies the statement explicitly.

### 3.2. Order of Appearance in CQL Can Differ from Parameter Order

The following is also valid:

```java
@Query("SELECT * FROM events_by_tenant_day " +
       "WHERE event_day = ?1 AND tenant_id = ?0 LIMIT 50")
List<TenantEvent> findDayByPositional(
    String tenantId, LocalDate eventDay
);
```

`?1` still refers to the **second parameter**, and `?0` still refers to the **first parameter**. The first marker appearing in the string does not have to be `?0`; the number after `?` determines which Java argument position is referenced.

However, changing the **declaration order of Java parameters** without updating the markers will bind parameters to the wrong columns. This is especially dangerous when multiple columns have type `String`: compilation succeeds, yet the query silently returns wrong data.

### 3.3. Three-Parameter Example with a Clustering Condition

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

@Query("SELECT * FROM events_by_tenant_day " +
       "WHERE tenant_id = ?0 AND event_day = ?1 " +
       "AND occurred_at >= ?2 LIMIT 50")
List<TenantEvent> findSince(
    String tenantId,
    LocalDate eventDay,
    Instant fromInclusive
);
```

This structure works well because:

1. `tenant_id` and `event_day` together identify a single partition.
2. `occurred_at` is the first clustering column, so time filtering within that partition is valid.
3. `LIMIT 50` avoids returning an unbounded number of rows from a large partition.

**Never use `?3`** when the method only has three bindable parameters. An out-of-bounds placeholder can cause repository query creation to fail at startup or execution.

## 4. Named Binding: `:name` and `@Param`

An often more maintainable alternative is binding by **logical name** instead of position. Spring Data Cassandra supports named parameters in string `@Query` statements. `@Param` is imported from:

```java
import org.springframework.data.repository.query.Param;
```

Complete example:

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.repository.query.Param;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = :tenant AND event_day = :day LIMIT 50")
    List<TenantEvent> findDayNamed(
        @Param("tenant") String tenantId,
        @Param("day") LocalDate eventDay
    );
}
```

Here:

- `:tenant` in CQL corresponds to `@Param("tenant")`, and does **not** need to match the Java variable name `tenantId`.
- `:day` corresponds to `@Param("day")`.
- `@Param` is read by the Spring Data repository query framework, not as a column on the entity.
- The string `"tenant"` inside `@Param` is a **parameter name**, not a CQL table or column name.

### 4.1. Advantage When Reordering Method Parameters

```java
@Query("SELECT * FROM events_by_tenant_day " +
       "WHERE tenant_id = :tenant AND event_day = :day LIMIT 50")
List<TenantEvent> findDayNamed(
    @Param("day") LocalDate eventDay,
    @Param("tenant") String tenantId
);
```

Even though `eventDay` now comes before `tenantId`, the meanings of `:day` and `:tenant` **do not change**, because Spring Data matches by `@Param` rather than Java argument position. This helps when refactoring methods that have multiple parameters of the same type.

### 4.2. Using Named Parameters for Time Bounds

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.repository.query.Param;

@Query("SELECT * FROM events_by_tenant_day " +
       "WHERE tenant_id = :tenant AND event_day = :day " +
       "AND occurred_at >= :fromTime LIMIT 50")
List<TenantEvent> findSinceNamed(
    @Param("tenant") String tenantId,
    @Param("day") LocalDate eventDay,
    @Param("fromTime") Instant fromInclusive
);
```

`fromTime` is the logical name of the `Instant` value; the underlying column is still `occurred_at`. Naming parameters after their business meaning prevents mix-ups and improves readability.

### 4.3. Do Not Confuse Parameter Names with Entity Property Names

For example, the entity has a `key` property containing `tenantId` and `eventDay`, while CQL has columns `tenant_id` and `event_day`. In `@Query`:

```java
@Query("SELECT * FROM events_by_tenant_day " +
       "WHERE tenant_id = :tenant AND event_day = :day")
List<TenantEvent> search(
    @Param("tenant") String tenantId,
    @Param("day") LocalDate eventDay
);
```

Three names play three distinct roles:

| Context | Name | Handled By |
| --- | --- | --- |
| Storage column | `tenant_id` | CQL/Cassandra schema |
| Bind parameter | `:tenant` | Spring Data query binding |
| Java variable | `tenantId` | Java method invocation |

All three names do not need to be identical. Even so, a clear, consistent naming convention prevents long-term confusion.

### 4.4. Is `@Param` Mandatory?

Spring Data's repository infrastructure can infer parameter names from Java compiler metadata—for instance when `-parameters` is enabled in supported versions. Still, if you want code that is **independent of compiler flags** with an explicit binding contract, declare `@Param("...")` explicitly for named parameters.

Do not assume Java variable names are always preserved after compilation. Avoid relying on debug/compiler metadata unless your project strictly controls its build configuration.

## 5. Quick Comparison: Positional vs. Named Parameters

| Criterion | Positional `?0`, `?1` | Named `:name` with `@Param` |
| --- | --- | --- |
| Reference style | Zero-based index of Java argument. | Logical name attached to parameter. |
| Example | `tenant_id = ?0` | `tenant_id = :tenant` |
| Reordering parameters | Must update indices if parameter order changes. | Query can stay unchanged if `@Param` stays accurate. |
| Clarity with multiple same-type params | Easy to mix up in long methods. | Easier to read in complex queries. |
| Requires importing `@Param`? | No. | Recommended: `org.springframework.data.repository.query.Param`. |
| Automatically creates index/partition? | No. | No. |
| Can bind data values? | Yes. | Yes. |
| Can bind table/column names? | No. | No. |

**Practical recommendation:** Methods with one or two very stable parameters can use `?0`/`?1`. With more parameters, multiple conditions, or frequent signature refactoring, `:tenant`/`:day` names are clearer. Most importantly, **adopt one consistent convention across the project**.

## 6. Do Not Confuse `@Query` with Java Driver Bind Markers

A common mistake is seeing `?` in raw CQL and trying to write driver-style placeholders directly inside repository annotations.

| API Layer | Example | How Arguments Are Matched |
| --- | --- | --- |
| Spring Data Cassandra `@Query` | `tenant_id = ?0` | 0th Java parameter of the repository method. |
| Spring Data Cassandra `@Query` | `tenant_id = :tenant` | Parameter mapped to name `tenant`, typically via `@Param`. |
| Java driver 4.x `PreparedStatement` | `tenant_id = ? AND event_day = ?` | Positional bind markers in order within the CQL/prepared statement. |
| Java driver 4.x, named CQL marker | `tenant_id = :tenant` | Marker name in the prepared statement and corresponding bind API. |

Java driver example using `?` markers—**not a repository `@Query`**:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.LocalDate;

// session is a shared bean managed by Spring.
PreparedStatement prepared = session.prepare(
    "SELECT * FROM commerce.events_by_tenant_day " +
    "WHERE tenant_id = ? AND event_day = ? LIMIT 50"
);

session.execute(
    prepared.bind("shop-42", LocalDate.parse("2026-11-25"))
);
```

At the driver layer, `?` is a placeholder bound when executing the prepared statement; it **does not carry digits like `0` or `1` as in repository syntax**. Therefore:

- For repository `@Query`, follow the documented Spring Data Cassandra placeholders such as `?0`, `?1`.
- For `CqlTemplate` or driver-prepared CQL, use the marker syntax supported by that API, such as `?` and its corresponding binding methods.
- Do not apply Spring Data JPA's rule where `?1` means the "first parameter" to Cassandra; in Cassandra `@Query`, `?0` is the first parameter.

The two API layers differ in **how placeholders are written in Java source**, even though both ultimately send CQL and bound values to Cassandra.

## 7. Binding Data Types: UUID, LocalDate, Instant, and Business Values

Cassandra uses CQL types such as `uuid`, `date`, `timestamp`, `text`, and `decimal`. When binding parameters, supply a **compatible Java type** and let Spring Data/the driver handle conversion through mapping metadata, codecs, or registered converters.

For `events_by_tenant_day`:

| CQL | Typical Java Type | Notes |
| --- | --- | --- |
| `tenant_id text` | `String` | Do not add single quotes manually. |
| `event_day date` | `java.time.LocalDate` | Represents a **date** without a time zone. |
| `occurred_at timestamp` | `java.time.Instant` | Represents a point in time; define input time-zone conversion rules clearly. |
| `event_id uuid` | `java.util.UUID` | Do not pass invalid UUID strings when a `UUID` type is expected. |
| `payload text` | `String` | Bound as data, never interpolated into CQL syntax. |

Example binding a record's UUID identifier:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 " +
           "AND occurred_at = ?2 AND event_id = ?3")
    Optional<TenantEvent> findExactEvent(
        String tenantId,
        LocalDate eventDay,
        Instant occurredAt,
        UUID eventId
    );
}
```

The four bind parameters here match the **full primary key**, so the query pinpoints one specific row. By contrast, `findRecentInDay` binds only the **partition key** to return multiple rows.

If your application stores an enum as a stable CQL text code (e.g., `"created"`), design an explicit converter. A Java enum does not map automatically to a native Cassandra `ENUM` type. Decide on the persisted codes, handling of unrecognized values, and cross-version compatibility.

**Note on null:** `WHERE column = null` does not behave like relational SQL; CQL restricts null values in keys and filter conditions. Validate partition key components before calling the repository rather than relying on the binder.

## 8. Special Parameters Like Pageable and QueryOptions

In addition to values used in `WHERE`, Spring Data recognizes query-control parameters such as `Pageable` and `QueryOptions` in supported APIs/versions. These are not counted as **bind values** when constructing the query.

Conceptual paged-read example:

```java
import java.time.LocalDate;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1")
    Slice<TenantEvent> findPage(
        String tenantId,
        LocalDate eventDay,
        Pageable pageable
    );
}
```

In this case, `?0` and `?1` refer to `tenantId` and `eventDay`; `pageable` controls paging and **is not a CQL column compared in `WHERE`**. Check your exact Spring Data Cassandra version and paging APIs in use.

Cassandra uses **paging state** rather than arbitrary `OFFSET` as in many RDBMSs. Each page is a continuation of the previous query; underlying data can change between pages, so paging does not provide a consistent snapshot.

For `QueryOptions`, Spring Data Cassandra documentation allows passing it to a repository method to apply request settings. When combining it with a string `@Query`, distinguish clearly between:

- Bind parameters: values for tenant, date, UUID, or timestamp.
- Query options: consistency, page size, and request settings supported by the API version.
- `LIMIT` in CQL: the **maximum total rows** returned by the query, not the transport page/fetch size.

Do not add `?2` to bind an entire `QueryOptions` object into `WHERE`.

## 9. Value Expressions (SpEL) Are Advanced Syntax, Not Default Binding

Spring Data Cassandra supports **expression parameters** for string-based repository queries in matching versions. When you genuinely need an expression over Java arguments, common forms look like:

```java
import java.util.List;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("SELECT * FROM events_by_tenant_day " +
       "WHERE tenant_id = :#{#tenant} AND event_day = :#{#day}")
List<TenantEvent> byExpression(
    @Param("tenant") String tenantId,
    @Param("day") LocalDate eventDay
);
```

Or index-based reference in an expression:

```java
@Query("SELECT * FROM events_by_tenant_day " +
       "WHERE tenant_id = ?#{[0]} AND event_day = ?#{[1]}")
List<TenantEvent> byIndexedExpression(
    String tenantId, LocalDate eventDay
);
```

The idea behind SpEL is to compute **a value** from parameters/expressions and bind it into the query. It differs from plain `?0` or `:tenant`. Exact support, expression context, and parsing rules depend on the Spring Data version, so verify them with an integration test on your target version.

**Never use SpEL to dynamically assemble externally supplied table names, column names, or CQL fragments.** When no expression evaluation is needed, `?0` and `:name` are simpler and safer.

## 10. Security: Bind Values, Never Bind Identifiers

The placeholders covered here apply to **values**, for example:

```sql
-- Conceptual CQL with value markers.
SELECT * FROM commerce.events_by_tenant_day
WHERE tenant_id = :tenant AND event_day = :day;
```

You cannot turn a marker into a table name or column name:

```sql
-- Not a valid way to parameterize identifiers:
SELECT * FROM :table WHERE :column = :value;
```

When an application must choose among a small set of known tables, pick the name from an **allowlist** and render the identifier safely, such as with `CqlIdentifier` in appropriate driver code. Never accept raw table/column names or raw CQL from a request and append them to `@Query`.

Clear distinction:

- **Good:** `tenant_id = :tenant`, where the tenant value is controlled by the binder.
- **Bad:** `"FROM " + request.getParameter("table")`.
- **Bad:** letting clients inject `ALLOW FILTERING` or arbitrary `WHERE` clauses to bypass table design.

Even a technically valid binding does not mean the caller is authorized to read that data. Multi-tenant applications must enforce **business authorization** to confirm the HTTP user may read the requested `tenantId`; Cassandra's `SELECT` permissions usually apply at the table/keyspace level and do not isolate tenants automatically.

## 11. Common Mistakes with @Query Parameter Binding

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| `?1` expected to refer to the first parameter | Misunderstanding 1-based indexing from other frameworks. | Use `?0` for the first Java parameter. |
| `?2` used when method only has two bind args | Index out of range. | Add the missing parameter or fix the index. |
| Arguments reordered, query returns wrong data | `?0`/`?1` not updated to match new signature. | Update markers or switch to named parameters. |
| `:day` fails to bind | `@Param("eventDay")` does not match `day`. | Change to `@Param("day")` or rename placeholder to `:eventDay`. |
| Removing `@Param` breaks CI build | Method parameter name metadata not available as expected. | Declare `@Param` explicitly or manage `-parameters`. |
| `@Param` imported from wrong package | Annotation ignored by repository framework. | Import `org.springframework.data.repository.query.Param`. |
| Bare `?` written in repository `@Query` expecting driver behavior | Confusing Spring Data string-query syntax with driver markers. | Use `?0`/`?1` or `:name` per supported syntax. |
| Parameter is `String` while CQL expects `uuid` | Mismatched bind data type. | Use `UUID` or an appropriate converter. |
| CQL fails despite valid binding | Missing part of composite partition key or filtering non-key column. | Fix the query/schema around keys rather than tweaking bind syntax. |
| Query returning many rows times out | Large partition without `LIMIT`/paging. | Cap row counts and control partition size. |
| Authentication/authorization error on query | Cassandra role lacks `SELECT` on table. | Fix database permissions instead of changing marker syntax. |
| CQL contains `:name` inside a string literal | Mistaking a literal string for a placeholder. | Place placeholders in value positions; quote literals properly. |

To debug, inspect four layers in order:

```mermaid
flowchart TB
    A{"Are @Query and placeholders correct?"}
    A -->|"No"| B["Fix ?0 / ?1 or :name / @Param"]
    A -->|"Yes"| C{"Are Java ↔ CQL types compatible?"}
    C -->|"No"| D["Check UUID, date, timestamp, converters"]
    C -->|"Yes"| E{"Does WHERE match the partition key?"}
    E -->|"No"| F["Redesign table or query"]
    E -->|"Yes"| G["Check CL, paging, permissions, and cluster load"]
```

Changing `?0` to `:tenant` will **not** fix a Cassandra error caused by a bad partition key; the two syntaxes only differ in how parameters are referenced.

## 12. Integration Testing Both Binding Styles

A test should prove that positional and named queries return the **same dataset** without leaking across tenants or days.

### 12.1. Seed Data Across Different Partitions

```sql
INSERT INTO commerce.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type)
VALUES ('shop-42', '2026-11-25', '2026-11-25T09:00:00Z',
        11111111-1111-1111-1111-111111111111, 'CREATED');

INSERT INTO commerce.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type)
VALUES ('shop-42', '2026-11-26', '2026-11-26T09:00:00Z',
        22222222-2222-2222-2222-222222222222, 'UPDATED');

INSERT INTO commerce.events_by_tenant_day
(tenant_id, event_day, occurred_at, event_id, event_type)
VALUES ('shop-99', '2026-11-25', '2026-11-25T09:00:00Z',
        33333333-3333-3333-3333-333333333333, 'CREATED');
```

### 12.2. Comparing Results of Both Methods

Given a repository containing both `findRecentInDay` and `findDayNamed` from earlier examples:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class TenantEventQueryIntegrationTest {

    @Autowired
    private TenantEventRepository repository;

    @Test
    void positionalAndNamedQueriesReadSamePartition() {
        LocalDate day = LocalDate.parse("2026-11-25");

        List<TenantEvent> byIndex =
            repository.findRecentInDay("shop-42", day);

        List<TenantEvent> byName =
            repository.findDayNamed("shop-42", day);

        assertEquals(byIndex.size(), byName.size());
        assertFalse(byIndex.isEmpty());
        for (TenantEvent event : byName) {
            assertEquals("shop-42", event.getKey().getTenantId());
            assertEquals(day, event.getKey().getEventDay());
        }
    }
}
```

This integration test example assumes the Spring context, repository, and keyspace are configured and sample data is accessible. In real code, `findRecentInDay` and `findDayNamed` belong in the **same repository interface**. If tests share a database with other suites, use an isolated test keyspace/data and assert specific IDs rather than comparing `size()` alone.

### 12.3. Additional Checks to Include

1. **Reordered parameters with named binding:** keep `@Param` correct and verify the query still reads the same partition.
2. **Non-existent date:** returns an empty list without mixing in data from another day.
3. **UUID and Instant binding:** verify round-trip types and values.
4. **Mismatched `@Param` name:** ensure a test catches the error at query creation/execution rather than letting it reach production.
5. **Missing partition key:** verify Cassandra rejects it or requires a proper access path, without masking it behind unchecked `ALLOW FILTERING`.
6. **LIMIT and paging:** with more than 50 rows, verify the entire dataset is not loaded unintentionally.
7. **Skewed load:** measure queries on hot tenants to evaluate partition size and latency, not just syntax.
8. **Security:** verify an API caller cannot alter `tenantId` to read another tenant's data.

Mock-only repository tests do not prove that CQL strings parse and bind properly; keep **at least one integration test** against the target Cassandra version whenever introducing new query syntax.

## 13. Scenario Exercises

**Scenario A — Wrong index:** Method `findDay(String tenantId, LocalDate eventDay)` uses `WHERE tenant_id = ?1 AND event_day = ?0`. What happens? When is the bug caught immediately, and when does it silently return wrong data?

**Scenario B — Reordering parameters:** A method uses `:tenant` and `:day`, and a developer wants to swap the Java parameter order for caller convenience. What must change in `@Query` and `@Param`?

**Scenario C — Missing name:** The query uses `WHERE tenant_id = :tenant`, but the method declares `@Param("tenantId") String tenantId`. Fix one side so binding works.

**Scenario D — Driver vs. repository:** Why does `@Query("... WHERE tenant_id = ?0")` use different marker syntax from `session.prepare("... WHERE tenant_id = ?")`?

**Scenario E — Composite key:** The entity maps a table with `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)`. Is `WHERE tenant_id = :tenant` alone sufficient? Can switching `:tenant` to `?0` fix it?

**Scenario F — Security:** An application lets clients send a table name and wants to use `:tableName` in `FROM :tableName`. Why is this invalid? What should you do if the application must pick between two valid tables?

**Scenario G — Paging:** An API reads events for a tenant/day. What is the difference between adding `LIMIT 50` and setting a page size of 50?

**Suggested Answers:**

1. Values are swapped: a date is bound to the text column and the tenant string to the date column. This can throw a type error at runtime; if the column types happen to match, it silently returns wrong results.
2. Keep `@Param("tenant")` and `@Param("day")` on their respective arguments; the `:tenant`/`:day` query does not need to change.
3. Either change the annotation to `@Param("tenant")` or rename the placeholder to `:tenantId`.
4. Repositories use Spring Data's placeholder parser; the driver uses CQL bind markers in prepared statements.
5. No: `event_day` is missing to identify the full partition key; changing bind syntax does not supply the missing CQL filter.
6. Bind parameters only hold values, never identifiers. Pick the table name from an allowlist and build a fixed query/safe identifier.
7. `LIMIT` caps the **total** rows returned by the query; page size controls how many rows are fetched/transferred per network page.

**Key Takeaway:** In **Spring Data Cassandra**, `@Query` supports **zero-based positional `?0`/`?1`** and **named `:name` with `@Param`** for string queries. Both bind **values** only and do not alter partition key rules, consistency, or access control. Keep CQL static, name methods and parameters clearly, bind matching types, and test against a real Cassandra schema.

### Reference Documentation

- [Spring Data Cassandra — `@Query` API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/repository/Query.html)
- [Spring Data Cassandra — StringBasedCassandraQuery](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/repository/query/StringBasedCassandraQuery.html)
- [Spring Data Cassandra — Cassandra-specific query methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data Cassandra — Prepared statements](https://docs.spring.io/spring-data/cassandra/reference/cassandra/prepared-statements.html)
