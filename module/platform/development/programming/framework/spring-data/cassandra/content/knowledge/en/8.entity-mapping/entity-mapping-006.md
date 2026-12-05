# @Column, Case-Sensitive Names, and CqlIdentifier

In **Spring Data Cassandra**, a Java property does not necessarily share the exact same name as its column in Apache Cassandra. The `@Column` annotation specifies the corresponding CQL column, while the Java driver's `CqlIdentifier` represents keyspace, table, and column names cleanly so you do not mix up **case-sensitive** names and **case-insensitive** names.

This lesson belongs to the **Entity Mapping** chapter of the **SPRING_DATA_CASSANDRA** module. Beyond mapping entities for `CassandraRepository` and `CassandraTemplate`, we will see how naming rules affect manual CQL queries, partition keys, reads, and schema inspection. The examples use modern Spring Data Cassandra and Apache Cassandra Java driver 4.x.

## 1. Cassandra Identifier Naming Rules

An *identifier* is the name of a keyspace, table, column, or other schema object. In CQL, **double quotes (`"..."`)** govern how Cassandra handles letter casing:

- **Without double quotes:** Cassandra treats the identifier as case-insensitive and normalizes it to lowercase. `DisplayName`, `displayname`, and `DISPLAYNAME` in CQL all refer to the internal name `displayname`.
- **With double quotes:** Cassandra preserves characters and case sensitivity. `"DisplayName"`, `"displayname"`, and `"DISPLAYNAME"` are distinct identifiers.
- Names containing spaces/special characters, or colliding with reserved keywords, typically require valid double quoting. A double quote *inside a name* is escaped by writing two consecutive double quotes in CQL.
- Single quotes (`'...'`) are for **CQL string literals**, not for indicating that a column name is a case-sensitive identifier.

| Written in CQL | Internal Name | Case-Sensitive? |
| --- | --- | --- |
| `display_name` | `display_name` | No |
| `DisplayName` | `displayname` | No |
| `"DisplayName"` | `DisplayName` | Yes |
| `"displayname"` | `displayname` | Yes, though it happens to match the lowercase name |
| `"Display Name"` | `Display Name` | Yes; contains a space |

**Example:** Suppose the `commerce` keyspace already exists.

```sql
-- Create table with lowercase naming convention, easiest to use.
CREATE TABLE commerce.customer_profile (
    customer_id uuid PRIMARY KEY,
    display_name text,
    created_at timestamp
);

-- Without double quotes: DISPLAY_NAME and display_name refer to the same identifier.
SELECT DISPLAY_NAME FROM commerce.customer_profile
WHERE customer_id = 11111111-1111-1111-1111-111111111111;
```

In contrast, the following schema intentionally uses identifiers that preserve uppercase letters:

```sql
-- Legacy compatibility example; not recommended for new schemas.
CREATE TABLE commerce."LegacyCustomer" (
    "CustomerId" uuid PRIMARY KEY,
    "DisplayName" text,
    "createdAt" timestamp
);

-- RIGHT: table name and column names are properly quoted.
SELECT "CustomerId", "DisplayName", "createdAt"
FROM commerce."LegacyCustomer"
WHERE "CustomerId" = 11111111-1111-1111-1111-111111111111;

-- WRONG: unquoted DisplayName is interpreted as displayname.
SELECT DisplayName
FROM commerce."LegacyCustomer"
WHERE "CustomerId" = 11111111-1111-1111-1111-111111111111;
```

The final `SELECT` fails because column `displayname` does not exist, even though `"DisplayName"` is in the table. This is a **schema identifier error**, not a `String` type conversion, consistency level, or cluster connectivity issue.

## 2. What Problem Does `@Column` Solve?

Spring Data Cassandra uses entity metadata to map Java fields to CQL columns. `@Column("column_name")` explicitly identifies the physical column name; its `value` accepts a **valid CQL identifier**, including quoted forms when the schema requires preserving uppercase/mixed case.

Example using the `commerce.customer_profile` table above and a Java entity:

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_profile")
public class CustomerProfile {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("display_name")
    private String displayName;

    @Column("created_at")
    private Instant createdAt;

    public CustomerProfile() {}

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID id) { this.customerId = id; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { this.displayName = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { this.createdAt = value; }
}
```

In this example:

- `customerId` is the **Java property name**, while `customer_id` is the partition key column in CQL; `@PrimaryKey` represents the entity's primary key.
- `displayName` is a camelCase Java property; `@Column("display_name")` forces the mapper to use column `display_name` (snake_case).
- `createdAt` maps to `created_at`; `Instant` corresponds to CQL `timestamp` via the appropriate converter.
- `@Table("customer_profile")` specifies the table name. The default keyspace can be provided via session/Spring Boot configuration.

`@Column` **does not create an alias or rename an existing column**. It merely instructs Spring Data which CQL column name to read/write. If the annotation points to the wrong name, mapping or query execution fails; adding the annotation also does not automatically create the column on a running cluster.

### Comparing Annotations on the `displayName` Field

| Annotation | Resulting CQL Identifier | Which Table/Column Does It Match? |
| --- | --- | --- |
| `@Column("display_name")` | `display_name` | Column `display_name` in a snake_case schema. |
| `@Column("DisplayName")` | `displayname` because unquoted | Matches only an unquoted `displayname` column, **not** `"DisplayName"`. |
| `@Column("\"DisplayName\"")` | `"DisplayName"` | Matches the exact mixed-case column `"DisplayName"`. |
| Omitting `@Column` | Name derived by active **naming strategy** | Must verify configured naming rules; avoid guessing. |

In Java source, `\"` escapes a double-quote character inside a string literal. Thus `@Column("\"DisplayName\"")` passes a string to the mapper containing **literal double quotes** around the column name; this differs from `"DisplayName"` without CQL quotes.

For composite keys, the corresponding annotation is usually `@PrimaryKeyColumn` with `PrimaryKeyType.PARTITIONED` or `CLUSTERED`; when a key column has mixed-case naming, quoting rules must still match the schema. Do not replace `@PrimaryKeyColumn` with `@Column` expecting Spring to infer the partition key.

## 3. Mapping Mixed-Case Column Names in Spring Data Cassandra

When integrating with a legacy Cassandra system, the schema may contain names like `"LegacyCustomer"` and `"DisplayName"`. To make Spring Data emit CQL with **those exact names**, write quoted identifiers in the annotations.

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

// Must match the CQL table: commerce."LegacyCustomer"
@Table("\"LegacyCustomer\"")
public class LegacyCustomer {

    // Must match the CQL column: "CustomerId"
    @PrimaryKey("\"CustomerId\"")
    private UUID customerId;

    @Column("\"DisplayName\"")
    private String displayName;

    @Column("\"createdAt\"")
    private Instant createdAt;

    public LegacyCustomer() {}

    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID id) { customerId = id; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String value) { displayName = value; }

    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
}
```

**Real-project note:** the entity can live in its own Java package while the `commerce` keyspace is configured via `spring.cassandra.keyspace-name=commerce`. The table name in `@Table` is the table identifier; if specifying a keyspace elsewhere in annotations or config, ensure it does not introduce a mismatched reference path.

Repository:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface LegacyCustomerRepository
        extends CassandraRepository<LegacyCustomer, UUID> {
}
```

When calling `repository.findById(customerId)`, Spring Data uses metadata from `@Table` and `@PrimaryKey`. Once the names are properly declared, callers do not need to write double quotes manually in standard repository methods.

With `CassandraTemplate`, the same entity metadata is used:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;

public class LegacyCustomerReader {
    private final CassandraTemplate template;

    public LegacyCustomerReader(CassandraTemplate template) {
        this.template = template;
    }

    public LegacyCustomer load(UUID customerId) {
        return template.selectOneById(customerId, LegacyCustomer.class);
    }
}
```

Here, `selectOneById` illustrates lookup by the **full primary key**. The service class does not need to know quoting syntax because the mapper already holds accurate metadata. When a schema uses a compound key, the ID must be the appropriate key object; you cannot substitute a regular column for the partition key.

### Manual `@Query` Still Needs Proper Quoting

`@Query` accepts **the CQL string you write**, and does not automatically rewrite every identifier based on entity annotations:

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface LegacyCustomerRepository
        extends CassandraRepository<LegacyCustomer, UUID> {

    @Query("SELECT \"CustomerId\", \"DisplayName\", \"createdAt\" " +
           "FROM \"LegacyCustomer\" WHERE \"CustomerId\" = ?0")
    Optional<LegacyCustomer> findLegacyById(UUID customerId);
}
```

In Java, `\"` inside a string literal represents the double quotes that must appear in CQL. When using the repository above, organize interface files according to Java rules (do not declare two interfaces named `LegacyCustomerRepository` in the same package); the two snippets simply show alternative usages.

**Common mistake:** fixing `@Column` while keeping `SELECT DisplayName FROM ...`; in that case the CQL still references column `displayname` instead of `"DisplayName"`. To fix it, update the query literal as well.

## 4. `CqlIdentifier`: Distinguishing *CQL Form* and *Internal Form*

Java driver 4.x uses `com.datastax.oss.driver.api.core.CqlIdentifier` to represent CQL object names unambiguously. This class separates two concepts:

- **CQL form:** how you write the name in a CQL statement, with or without double quotes.
- **Internal form:** the exact name stored in Cassandra metadata, **without** double quotes.

Key methods:

| API | Accepts or Returns | Usage |
| --- | --- | --- |
| `CqlIdentifier.fromCql(String)` | Input is **CQL form** | Parses quoted names, or normalizes unquoted names to lowercase. |
| `CqlIdentifier.fromInternal(String)` | Input is **internal form** | When you already know the exact name as stored in the schema. |
| `asInternal()` | Internal form | Gets the raw name without quotes, preserving exact casing. |
| `asCql(true)` | Compact CQL form | Adds double quotes only when necessary. |
| `asCql(false)` | Always-quoted CQL form | Useful when constructing valid CQL expressions; not a parameter binding mechanism for values. |

Standalone runnable example:

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;

CqlIdentifier a = CqlIdentifier.fromCql("DisplayName");
CqlIdentifier b = CqlIdentifier.fromCql("\"DisplayName\"");
CqlIdentifier c = CqlIdentifier.fromInternal("DisplayName");

System.out.println(a.asInternal()); // displayname
System.out.println(b.asInternal()); // DisplayName
System.out.println(b.asCql(true));  // "DisplayName"
System.out.println(a.asCql(true));  // displayname
System.out.println(b.equals(c));   // true
System.out.println(a.equals(b));   // false
```

These results are critical: `fromCql("DisplayName")` is **not** how you obtain a quoted mixed-case name; to preserve casing, pass `fromCql("\"DisplayName\"")` or `fromInternal("DisplayName")`.

### Using Identifiers When Working with Metadata

`CqlIdentifier` is not only for columns; it also appears in keyspace and table metadata APIs:

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;

CqlIdentifier keyspaceId = CqlIdentifier.fromCql("commerce");
CqlIdentifier tableId = CqlIdentifier.fromCql("\"LegacyCustomer\"");
CqlIdentifier columnId = CqlIdentifier.fromCql("\"DisplayName\"");

try (CqlSession session = CqlSession.builder()
        .withKeyspace(keyspaceId)
        // Contact points, local DC, TLS, and credentials are configured outside this example.
        .build()) {

    session.getMetadata()
        .getKeyspace(keyspaceId)
        .flatMap(ks -> ks.getTable(tableId))
        .ifPresent(table -> {
            boolean exists = table.getColumn(columnId).isPresent();
            System.out.println("Exists: " + exists);
        });
}
```

This snippet demonstrates the API; a real session still requires full driver configuration for the environment. In a Spring Boot application, use the Spring-managed session bean rather than opening a new `CqlSession` for every metadata lookup.

### Identifiers and Data Values Are Not the Same

Cassandra normalizes **column names**, which does not mean string data inside cells is automatically converted to lowercase. Example:

```sql
-- "DisplayName" is an identifier, 'Alice Nguyen' is a string value.
UPDATE commerce."LegacyCustomer"
SET "DisplayName" = 'Alice Nguyen'
WHERE "CustomerId" = 11111111-1111-1111-1111-111111111111;
```

In parameterized queries, `?`/bind markers represent **data values**, and cannot be used in place of table/column names. If a program must choose a column dynamically, pick from an allowlist of valid identifiers and use `CqlIdentifier.asCql(...)` to render the column name while binding values separately. Never concatenate table/column names taken directly from an HTTP request into CQL.

## 5. Naming Standards: Prefer Lowercase and snake_case

When you control a new schema, lowercase names like `customer_profile`, `customer_id`, and `display_name` simplify both queries and mappings. This works smoothly with `CassandraRepository`, `CassandraTemplate`, and manual CQL alike.

A consistent workflow:

1. **Design tables by query:** choose partition keys, clustering columns, and data columns first; avoid letting Java camelCase dictate schema structure.
2. **Name CQL objects cleanly:** prefer unquoted `snake_case` for keyspaces, tables, and columns.
3. **Annotate mappings explicitly:** use `@Table("customer_profile")`, `@PrimaryKey("customer_id")`, and `@Column("display_name")` to avoid accidental reliance on a naming strategy.
4. **Separate schema management:** use CQL migrations and controlled deployment workflows; mapping annotations do not perform safe data migrations.
5. **Write `@Query` from the live schema:** use exact table/column names and partition key filters; quote consistently if forced to support legacy mixed-case schemas.
6. **Verify in an integration environment:** run inserts/selects through repositories/templates/CQL and compare column metadata with what the mapper expects.

`CqlIdentifier` remains useful when reading metadata or building multi-schema tools, though you rarely need to manipulate it directly if the entire schema uses unquoted lowercase identifiers.

### Should You Use `forceQuote = true`?

In modern versions of Spring Data Cassandra, the `forceQuote` attribute on `@Column` is **deprecated** (since Spring Data Cassandra 3.0) and slated for removal. Annotation names are now converted to `CqlIdentifier`, so you should not rely on `forceQuote` as your primary way to preserve uppercase names. A clearer approach when a schema genuinely uses mixed-case names is to declare the **quoted CQL identifier**, for example:

```java
@Column("\"DisplayName\"")
private String displayName;
```

Do not add double quotes to every column just because Java properties use camelCase. For an unquoted `display_name` column, `@Column("display_name")` is sufficient.

## 6. Inspecting Schema Names and Diagnosing Errors

When an entity maps a wrong name, the application may encounter errors such as "undefined column", "unconfigured table", mapping/codec errors, or unexpected read results. Check the **actual schema** before changing mapper configuration.

For table `commerce."LegacyCustomer"`:

```sql
-- system_schema stores the exact internal name without double quotes.
SELECT table_name
FROM system_schema.tables
WHERE keyspace_name = 'commerce';

SELECT column_name, kind, position, type
FROM system_schema.columns
WHERE keyspace_name = 'commerce'
  AND table_name = 'LegacyCustomer';
```

In `system_schema.columns`, the `column_name` value of a mixed-case column is `DisplayName`, **not** a string containing quote characters `"DisplayName"`. The condition `table_name = 'LegacyCustomer'` is a **text value** comparison and must match the exact casing of the internal name.

| Symptom | Diagnosis | Fix |
| --- | --- | --- |
| `@Column("DisplayName")` when table has `"DisplayName"` | Annotation specifies an unquoted identifier, normalized to `displayname`. | Change to `@Column("\"DisplayName\"")`. |
| `@Table("LegacyCustomer")` cannot find `"LegacyCustomer"` | Unquoted table name is interpreted as `legacycustomer`. | Use a quoted identifier in `@Table`. |
| `@Column("display_name")` when table only has unquoted `displayName` | Unquoted `displayName` is actually stored as `displayname`, different from `display_name`. | Check the real schema, align names, or migrate. |
| Basic repository works, manual `@Query` reports column error | CQL inside `@Query` is missing identifier quotes. | Update the CQL string to match the schema. |
| Metadata lookup with `fromCql("LegacyCustomer")` misses the table | `fromCql` lowercased it to `legacycustomer`. | Use `fromCql("\"LegacyCustomer\"")` or `fromInternal("LegacyCustomer")`. |
| After migration, app keeps referencing old column | Mapper, `@Query`, or direct driver code was not updated together. | Update code and schema according to compatibility/rollout plan. |

**Do not fix wrong names with `ALLOW FILTERING`.** `ALLOW FILTERING` relates to query predicates and never turns a non-existent identifier into a valid column. Likewise, raising consistency levels, adding contact points, or altering partition keys will not solve quoting errors.

### A Short Diagnostic Checklist

- Extract the exact failing CQL statement from logs (with sensitive values redacted) and verify table/column names.
- Check actual internal names in `system_schema.tables` and `system_schema.columns`.
- Compare `@Table`, `@PrimaryKey`, `@PrimaryKeyColumn`, `@Column`, and `@Query` clauses.
- Verify double quotes according to **CQL** syntax first, then check escaping inside **Java** string literals.
- Call `CqlIdentifier.fromCql(...).asInternal()` if unsure how the driver interprets a name.
- Re-run a partition-key query and a repository/template operation in a test environment.

## 7. Real-World Scenario: Migrating from a Legacy Table to Modern Conventions

Suppose a project has a `commerce."LegacyCustomer"` table with a `"DisplayName"` column. The team wants to gradually move to a new `commerce.customer_profile` table with `display_name` for cleaner long-term maintenance.

The steps should be managed as a data migration:

1. Audit all CQL statements, repositories, templates, and consumers currently reading/writing the mixed-case table.
2. Create the new schema with standard names, partition keys, and types matching business queries.
3. Backfill data, verify record counts, timestamps, and accuracy per the migration plan.
4. Gradually switch read/write flows, considering dual-writes during the transition period if needed.
5. Drop the old table only after confirming all clients and downstream jobs have migrated.

Putting `@Column("display_name")` on a new entity **does not automatically migrate data** from `"DisplayName"` to `display_name`. Renaming can also affect raw CQL, batch statements, prepared statements, metadata caches, and operational reports.

If only a single column is misnamed and you wish to keep the same table, any schema change must rely on operations actually supported by your Cassandra version; **do not assume every column can be renamed in place**.

## 8. Self-Check Questions

**Question 1.** Cassandra has a column created as `"FullName"`. Does `@Column("FullName")` reference that column correctly? Explain.

**Question 2.** Why can `@Column("display_name")` be necessary even if the Java property is already named `displayName`?

**Question 3.** With Java driver 4.x, how do the following two expressions differ?

```java
CqlIdentifier.fromCql("OrderItem").asInternal();
CqlIdentifier.fromCql("\"OrderItem\"").asInternal();
```

**Question 4.** Why can `@Query("SELECT DisplayName FROM ...")` fail even when the mapper already uses `@Column("\"DisplayName\"")`?

**Question 5.** When inspecting table `"LegacyCustomer"` in `system_schema.tables`, is the value of `table_name` `LegacyCustomer` or `"LegacyCustomer"`? Why?

**Question 6.** A service receives a column name via HTTP and needs to query dynamically. Can you bind the column name with `?`? If not, what should you do?

**Suggested Answers:**

1. No. Unquoted `FullName` becomes `fullname`, while the actual column has internal name `FullName`. Use `@Column("\"FullName\"")`.
2. Java camelCase conventions do not automatically match CQL snake_case names; the annotation explicitly maps the name to avoid relying on a naming strategy.
3. The first expression returns `orderitem`; the second returns `OrderItem`.
4. `@Query` is a user-controlled CQL string; updating an entity annotation does not automatically insert quotes into raw query literals.
5. The stored value is `LegacyCustomer`, because metadata returns the internal form without double quotes.
6. Identifiers cannot be bound as values. Whitelist valid column names, render them via `CqlIdentifier.asCql(...)`, and bind data values separately.

**Key takeaway:** `@Column` links a Java property to a Cassandra column name; **quoted/unquoted** rules determine CQL case sensitivity; `CqlIdentifier` cleanly translates between **CQL form** and **internal form**. Prefer lowercase schemas, use quoted identifiers consistently when forced to integrate with legacy tables, and verify both annotations and handwritten CQL.

### References

- [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data Cassandra — `@Column` API](https://www.springframework.org/spring-data/cassandra/reference/4.5/api/java/org/springframework/data/cassandra/core/mapping/Column.html)
- [Apache Cassandra Java Driver — Case Sensitivity](https://apache.github.io/cassandra-java-driver/4.18.1/case_sensitivity/)
- [Apache Cassandra Java Driver — `CqlIdentifier` API](https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/CqlIdentifier.html)
