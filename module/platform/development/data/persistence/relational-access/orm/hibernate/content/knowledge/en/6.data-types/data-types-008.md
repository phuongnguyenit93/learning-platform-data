# Mapping JSON, Arrays, and Specialized Data Types by Hibernate Version and `Dialect`

A Hibernate application typically maps `String`, `Long`, `BigDecimal`, or `LocalDateTime` without worrying much about JDBC internals. However, when an attribute holds a JSON document, array, UUID, native enum, spatial data, or a DBMS-defined type, the questions become more nuanced: **which JDBC type represents the Java value, what SQL column type will be produced, and will the queries actually run on the target DBMS?**

This article explains how to make those decisions in **Hibernate ORM 6.x**, using Hibernate 6.6 as the reference point. Features like JSON, SQL arrays, enums, and aggregates have evolved across Hibernate versions; SQL type names and support levels also depend on the **`Dialect`, DBMS version, and JDBC driver**. Examples use Jakarta Persistence (`jakarta.persistence.*`) alongside Hibernate-specific annotations (`org.hibernate.annotations.*`). For Hibernate 5.x or other 6.x versions, consult the official guide for your exact version before applying.

## 1. Three Decision Layers When Mapping a Value

For a basic attribute like `profile.settings`, Hibernate coordinates three aspects:

| Aspect | Question to Answer | Typical Components Involved |
| --- | --- | --- |
| **Java type and semantics** | Is this a `Map`, `String[]`, `UUID`, or a value object? When are two values equal; are they mutable? | `JavaType`, `MutabilityPlan`, converter, mapping annotations |
| **JDBC representation** | Is the value bound/extracted as `VARCHAR`, `ARRAY`, `JSON`, `UUID`, or another type? | `JdbcType`, `BasicType`, `@JdbcTypeCode`, JDBC driver |
| **DBMS SQL representation** | Does the DB have a native type? How must DDL and query syntax be written? | `Dialect`, DBMS/version, schema migrations |

```mermaid
flowchart LR
    A[Java value: Map, String[], UUID...] --> B[Mapping / converter]
    B --> C[JavaType + JdbcType]
    C --> D[JDBC bind/extract]
    D --> E[(DBMS column type)]
    F[Dialect + DBMS version] --> C
    F --> G[Matching DDL and SQL]
    G --> E
```

For example, `@JdbcTypeCode(SqlTypes.JSON)` tells Hibernate to use the JDBC mapping mechanism for JSON. Yet from this alone, **you cannot conclude every database has a column type named `jsonb`**. PostgreSQL, MySQL, Oracle, and other DBMSs have different native types, declaration syntax, JSON functions, and operators. `Dialect` is the layer Hibernate uses to adapt many of those differences; **it cannot turn an unsupported database feature into a supported one**.

### 1.1. How Do `SqlTypes` and `java.sql.Types` Differ?

`java.sql.Types` defines standard JDBC codes like `VARCHAR`, `BINARY`, `ARRAY`, and `TIMESTAMP`. Hibernate adds **`org.hibernate.type.SqlTypes`** with specialized codes and concepts such as `JSON`, `UUID`, `NAMED_ENUM`, `GEOMETRY`, and `STRUCT` to express mapping needs beyond standard JDBC. The following annotation selects a type code for an attribute:

```java
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@JdbcTypeCode(SqlTypes.JSON)
private Map<String, String> preferences;
```

`@JdbcTypeCode` influences how Hibernate resolves the **JDBC type descriptor** for the mapping. It **does not** replace entity definitions, column definitions, converters, or schema migrations. Additionally, how annotations apply to collection/`Map` attributes depends on mapping kind (basic value vs. plural attribute); make sure you know whether the attribute is mapped as a single value or a relational collection of elements.

## 2. JSON Mapping: From Java Object to JSON Column

JSON fits nested structures that do not warrant designing separate relational tables for each property: display preferences, feature flags, external integration metadata, or payloads always fetched alongside the parent entity. In Hibernate 6, explicit JSON mapping can be enabled with `@JdbcTypeCode(SqlTypes.JSON)`.

### 2.1. Basic JSON Example Using `Map`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.util.LinkedHashMap;
import java.util.Map;

@Entity
@Table(name = "customer_profiles")
public class CustomerProfile {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "preferences")
    private Map<String, String> preferences = new LinkedHashMap<>();

    protected CustomerProfile() { }

    public Map<String, String> getPreferences() {
        return preferences;
    }

    public void setPreferences(Map<String, String> preferences) {
        this.preferences = preferences;
    }
}
```

Suppose the application assigns:

```java
profile.setPreferences(Map.of(
        "theme", "dark",
        "locale", "vi-VN"
));
entityManager.persist(profile);
```

The logical representation stored in the column might be:

```json
{"theme":"dark","locale":"vi-VN"}
```

This is illustrative JSON content, **not a guarantee of key ordering, byte layout, whitespace, or DBMS internal representation**. Hibernate uses a **JSON format mapper** to serialize/deserialize values; a suitable JSON library must be on the classpath, such as the Jackson or JSON-B integration supported by your Hibernate version. The library can be auto-detected or configured explicitly via `hibernate.type.json_format_mapper`.

```properties
# Example format mapper configuration when a project needs explicit selection.
# Verify implementation name and behavior against your running Hibernate version.
hibernate.type.json_format_mapper=jackson
```

Under normal setups, if the format mapper is auto-detected properly, this property is unnecessary. Exact dependencies depend on how the application manages Jakarta Persistence, Hibernate, and JSON libraries; use a compatible set of versions.

### 2.2. JSON Using a POJO Instead of `Map`

When JSON has a stable structure, an explicit data class is often easier to govern than `Map<String, Object>`:

```java
public class NotificationSettings {
    private boolean emailEnabled;
    private String timezone;

    public NotificationSettings() { }

    public boolean isEmailEnabled() { return emailEnabled; }
    public void setEmailEnabled(boolean value) { emailEnabled = value; }

    public String getTimezone() { return timezone; }
    public void setTimezone(String value) { timezone = value; }
}

// Inside an @Entity class:
@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "notification_settings")
private NotificationSettings notificationSettings;
```

This code illustrates a POJO with a default constructor and properties accessible to the JSON mapper. How the JSON mapper handles records, enums, generics, dates/times, immutable constructors, and non-public fields **depends on the library and configuration**, rather than Hibernate guaranteeing every Java class serializes out of the box. Complex values require backward-compatible deserialization across versions and clear `equals`/mutability semantics.

In Hibernate 6 versions supporting **JSON aggregate mapping**, an `@Embeddable` can also be mapped as a JSON value by placing `@JdbcTypeCode(SqlTypes.JSON)` on the persistent attribute. This is a Hibernate-specific capability; rules on nested associations/collections inside aggregates and generated DDL vary by version. Do not equate an `@Embeddable` flattened into multiple relational columns by default with a JSON aggregate stored in a single column.

### 2.3. Physical SQL Type Depends on `Dialect` and Schema

In PostgreSQL, a migration might choose `jsonb`:

```sql
create table customer_profiles (
    id bigint generated by default as identity primary key,
    preferences jsonb
);
```

This DDL **illustrates PostgreSQL and versions supporting that syntax**. Other databases may use `JSON`, string/binary storage, or specialized types; Hibernate's auto-generated DDL will not necessarily match this example verbatim. To force a vendor-specific type name, Hibernate allows:

```java
@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "preferences", columnDefinition = "jsonb")
private Map<String, String> preferences;
```

However, `columnDefinition = "jsonb"` hardcodes DDL to DBMSs having that type. **Use it only when the schema/migration requires it**, not as a default recipe across all databases. If the column already exists, Hibernate will not safely convert existing data from `VARCHAR` to `jsonb` simply because an annotation changed.

### 2.4. Querying Data Inside JSON

Ordinary ORM operations such as loading an entity by ID or updating a JSON field can be coordinated by Hibernate. Conversely, **querying deep into JSON structures** easily becomes coupled to DBMS-specific SQL features.

PostgreSQL example:

```sql
select id
from customer_profiles
where preferences ->> 'theme' = 'dark';
```

The `->>` operator is PostgreSQL syntax for extracting a JSON field as text; it is not portable SQL. MySQL, Oracle, and other DBMSs have their own JSON functions and query syntax. Hibernate HQL supports SQL function extensions and evolving JSON capabilities across versions, yet **never assume all JSON operations share identical HQL expressions across every dialect**. When using native SQL, isolate DBMS-specific queries if your application genuinely supports multiple databases.

For user-supplied values, always bind parameters rather than concatenating strings into SQL. If JSON is queried frequently by sub-fields, consider appropriate indexes (such as expression indexes or GIN indexes in PostgreSQL, tailored to actual queries) and re-evaluate whether that field should become a first-class relational column.

### 2.5. JSON Limitations to Understand

- **SQL `NULL` differs from JSON `null`:** an absent column value and a JSON document containing literal `null` do not necessarily share the same semantics or query behavior. Define the data contract and null cases clearly.
- **Mutable data:** mutating the contents of a managed `Map`/POJO raises requirements around snapshots, equality, and deep copying. Dirty checking behavior depends on the descriptor/mutability plan and version. When uncertain, manage updates explicitly—such as assigning a new value—and verify custom type semantics.
- **Application schema vs. DB schema:** JSON allows flexible keys without enforcing internal data types, required fields, or payload version compatibility. You need validation and a JSON data migration strategy.
- **Update cost:** changing a small property inside JSON may cause the ORM to rewrite the entire column value; DBMSs may have internal optimizations, yet never assume Hibernate emits partial JSON path updates automatically.
- **Security and sensitive data:** never serialize arbitrary entities, secrets, or objects with circular references into JSON. Configure the JSON mapper strictly for intended data types.

## 3. SQL ARRAY: Mapping Arrays and Basic Collections

A SQL array is **a single column value holding a collection of elements of a database-supported type**, distinct from a multi-row relationship in a child table. For example, PostgreSQL supports `text[]`, `integer[]`, and array query operators. Hibernate 6.x provides basic array mapping, though default details vary by version.

### 3.1. Mapping `String[]` as a Basic Array

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "articles")
public class Article {
    @Id
    private Long id;

    @JdbcTypeCode(SqlTypes.ARRAY)
    @Column(name = "tags")
    private String[] tags;

    protected Article() { }

    public String[] getTags() { return tags; }
    public void setTags(String[] tags) { this.tags = tags; }
}
```

`@JdbcTypeCode(SqlTypes.ARRAY)` makes the JDBC type intent explicit. In Hibernate 6.6, common basic arrays such as `String[]`, `Short[]`, or `short[]` **map to `SqlTypes.ARRAY` by default**, unless governed by special rules. On DBMSs supporting standard/native SQL arrays, the dialect can emit a corresponding array column.

Illustrative PostgreSQL DDL for a matching schema:

```sql
create table articles (
    id bigint primary key,
    tags text[]
);
```

Whether the generated column is `text[]`, `varchar(...)[]`, or another form depends on Hibernate, the dialect, element length, schema settings, and DBMS. **`@JdbcTypeCode(SqlTypes.ARRAY)` does not promise DDL will always be `text[]`.** Hibernate/the driver must also support binding and extracting arrays for the specific element type.

### 3.2. What If the Database Lacks Native SQL ARRAY?

In Hibernate 6.6, a dialect may use **a fallback type such as JSON, XML, or VARBINARY** when the database does not support SQL arrays as expected. The choice ties into `Dialect.getPreferredSqlTypeCodeForArray()` and DBMS capabilities; never hardcode an assumption of a single fallback across all dialects.

Consequences:

1. For the same Java attribute, **column type and storage representation can differ** across DBMSs.
2. Array-specific operations like `array_contains`, `unnest`, or array indexing **do not automatically become portable** via basic mapping.
3. When upgrading Hibernate, switching dialects, or changing DBMSs, verify generated DDL and compatibility with previously written rows.
4. A JSON/BINARY fallback makes element searches and indexing completely different from native SQL arrays.

If the application **strictly requires** a DBMS's native array type, treat native array support as a verified technical dependency with explicit migrations and DBMS-specific queries. If the application must support multiple DBMSs, consider a relational child-table model.

### 3.3. Basic Collections vs. `@ElementCollection`

Hibernate 6.6 allows mapping certain `List<String>`/`Set<Short>` fields **without `@ElementCollection`** as basic collections using SQL array handling when appropriate:

```java
// Basic collection attribute in Hibernate 6.x:
@JdbcTypeCode(SqlTypes.ARRAY)
private java.util.List<String> tags;
```

Conversely, to represent each element as a row in a separate table, declare an element collection relationship:

```java
@ElementCollection
@CollectionTable(
        name = "article_tags",
        joinColumns = @JoinColumn(name = "article_id")
)
@Column(name = "tag", nullable = false)
private Set<String> tags = new HashSet<>();
```

In the second example, the database has an `article_tags(article_id, tag, ...)` table rather than a single SQL ARRAY column holding all tags. These two examples are **mutually exclusive alternatives**—never place both on the same field. Relevant imports: `jakarta.persistence.ElementCollection`, `CollectionTable`, `JoinColumn`, `Column`, and `java.util.Set`, `HashSet`.

| Design Question | SQL ARRAY / Basic Collection | `@ElementCollection` / Child Table |
| --- | --- | --- |
| One owner storing multiple values? | One column holds the entire set of elements. | One table holds multiple rows linked to the owner. |
| Searching, filtering, joining individual elements? | Usually relies on vendor-specific array operators/functions. | Standard relational SQL, indexes, and joins. |
| Constraining individual elements? | Depends on array/JSON and DBMS capabilities. | Per-row constraints and indexes are straightforward. |
| Updating a single element? | May require rewriting the column value or vendor-specific SQL. | Can operate at row level, depending on mapping/collection semantics. |
| Cross-DBMS portability? | Heavily dependent on dialect/fallbacks. | Typically higher due to standard relational tables. |

**Not every `List`/`Map` should become JSON or a SQL ARRAY.** When elements carry independent business relationships, frequent joins/queries, foreign keys, or per-element constraints, a separate table is usually the right choice.

### 3.4. Special Pitfalls: `byte[]`, `Byte[]`, `char[]`

Never deduce from the word "array" in Java that Hibernate will use SQL ARRAY:

- `byte[]` is traditionally mapped by Hibernate as **binary data** (`VARBINARY` or binary/LOB depending on annotations and dialect), not by default as a SQL `ARRAY` of byte numbers.
- Per the Hibernate 6.6 guide, `Byte[]` follows different rules from `byte[]` because wrapper elements can be `null`: since **Hibernate 6.2**, `Byte[]` defaults to the basic array category instead of the older `VARBINARY` mapping.
- `char[]`/`Character[]` also follow specific rules rather than matching arbitrary numeric/string arrays.
- `@Lob` expresses LOB storage intent, not a default way to request SQL ARRAY or JSON.

When upgrading from older Hibernate releases, changes to `Byte[]` mapping can cause schema and existing-data mismatches; consult the exact version's migration guide. To preserve legacy binary representation for a special attribute, options like `@JavaType(ByteArrayJavaType.class)` must be evaluated against the guidance and APIs of your running version.

### 3.5. DBMS-Specific Array Queries

PostgreSQL example finding articles with tag `urgent`:

```sql
select id
from articles
where 'urgent' = any(tags);
```

This is **native PostgreSQL SQL**, not portable JPQL. DBMSs falling back to JSON, XML, or binary do not necessarily support the same expression. For frequent searches, evaluate suitable indexes—such as a GIN index supporting PostgreSQL array operators; index effectiveness depends on actual queries and data volume.

Also define clear rules for **null arrays**, **empty arrays**, and **null elements**. JDBC drivers, DBMSs, and mappings may distinguish them differently. Mutable arrays require careful handling regarding in-place element mutation, dirty checking, and detached entities.

## 4. Specialized Types: UUID, Native Enum, XML, Spatial, Structured Types

### 4.1. UUID: Same Java Type, Yet `UUID`, Binary, or String Storage

```java
import java.util.UUID;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

// Default mapping (Dialect-dependent):
private UUID externalId;

// If schema mandates storing UUID as text:
@JdbcTypeCode(SqlTypes.VARCHAR)
private UUID externalIdAsText;
```

Hibernate provides a `JavaType` for `java.util.UUID`, while the chosen JDBC type can depend on the dialect and settings such as `hibernate.type.preferred_uuid_jdbc_type`. PostgreSQL has a native `uuid` type, whereas other DBMSs may use `BINARY`, `CHAR`, or `VARCHAR`. With an existing schema, align with the **actual column type** and how the JDBC driver handles parameters—never assume every `UUID` in a DB is 36 characters long.

Converting `UUID` from binary to text or native UUID in a live schema is a **data, index, and constraint migration**, not merely an annotation edit. Also separate ID generation (`@GeneratedValue`) from how the ID is persisted over JDBC.

### 4.2. Enum: `EnumType.STRING` and Native Enums

```java
enum PaymentStatus { NEW, PAID, FAILED }

@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false)
private PaymentStatus status;
```

`EnumType.STRING` describes mapping an enum by constant name. **It does not guarantee the column is `VARCHAR` across all Hibernate versions and dialects**: DBMSs with native enum types may be selected by Hibernate or require explicit configuration.

With PostgreSQL, a design may use an enum type created via migration:

```sql
create type payment_status as enum ('NEW', 'PAID', 'FAILED');
```

In Hibernate versions supporting this, you can steer the mapping toward `NAMED_ENUM`, for example:

```java
@Enumerated(EnumType.STRING)
@JdbcTypeCode(SqlTypes.NAMED_ENUM)
@Column(name = "status")
private PaymentStatus status;
```

`NAMED_ENUM` is a Hibernate-specific capability, and **how SQL enum type names and DDL are resolved must be verified against Hibernate/dialect behavior and real migrations**. Do not assume the annotation automatically creates a SQL type named `payment_status` as in the example. Hibernate versions vary in default behavior and APIs; if the sole goal is storing stable enum codes, `AttributeConverter` to `String` is also worth considering.

Native enums bring database-level type safety and constraints at the expense of extra operational steps when adding values, renaming constants, or migrating DBMSs. Run schema migrations before application code starts writing new enum values.

### 4.3. SQL XML and Aggregate Structured Types

Hibernate 6.x includes `SqlTypes.SQLXML` for certain XML mappings along with XML format mapper support:

```java
@JdbcTypeCode(SqlTypes.SQLXML)
@Column(name = "document_data")
private Map<String, String> documentData;
```

XML mapping support, required libraries, and SQL column names depend on version and dialect. Never use XML simply because the database has XML features; prioritize querying, validation, and migration requirements first.

Some DBMSs also offer **SQL object/structured types** (`STRUCT`), and Hibernate provides aggregate mapping/`@Struct` for `@Embeddable` in certain versions. This is a specialized feature: SQL type names, allowed nested attributes, field ordering, driver support, and type creation workflows must match the schema. It is not equivalent to standard `@Embedded`, which flattens attributes into table columns.

### 4.4. Spatial, Network, Vector, and Other Extended Types

| Group | Example Need | Dependencies to Verify |
| --- | --- | --- |
| Spatial/geometry | Coordinates, lines, polygons, distance/intersection queries | Compatible spatial integration, Java types (e.g., JTS), DB extensions, dialect, and SQL functions. |
| Network addresses | `InetAddress`, PostgreSQL `inet` columns | Driver, dialect support, fallback when DBMS lacks a native type. |
| Vector/embeddings | Nearest-neighbor vector search | Hibernate/addon version, DBMS extension, vector dimensions, distance operators/indexes. |
| Ranges/intervals | Time ranges or value intervals | Driver/dialect support, boundary semantics, SQL representation. |
| Vendor-defined types | Custom domain, enum, or object types | SQL type name, `JdbcType`/`JavaType` registration, schema, and custom binding. |

You cannot pass an arbitrary code to `@JdbcTypeCode` and expect Hibernate to understand all DBMS structures, operators, and indexes. When a type is not built into Hibernate, you may need an addon or **custom type descriptors** plus specialized query/schema logic. Exact SPI class names must be checked against your specific Hibernate version, as internal SPIs changed substantially between Hibernate 5 and 6.

## 5. `AttributeConverter`, `@JdbcTypeCode`, or Custom Type?

These mechanisms solve different problems:

| Mechanism | Effect | When to Use | Limitations |
| --- | --- | --- | --- |
| **`AttributeConverter<X, Y>`** | Converts domain Java type `X` to relational Java type `Y` and back | Turning a value object into `String`, `Integer`, `BigDecimal`, etc., already supported by JDBC | Does not define full SQL/JDBC type details, SQL operators, DDL, or deep JSON queries. |
| **`@JdbcTypeCode(SqlTypes.…)`** | Picks the JDBC type descriptor/code for a basic attribute | JSON, ARRAY, UUID, SQLXML, native ENUM when supported by version | Depends on dialect/driver/serializer; does not replace relational modeling or schema upgrades. |
| **Custom `JavaType`/`JdbcType`/`BasicType`** | Controls Java semantics, binding/extraction, mutability, and/or JDBC mapping | Proprietary SQL types, unusual drivers, complex domain semantics | Higher implementation and maintenance cost; tied to Hibernate SPIs and versions. |
| **`@Embeddable` / entity / `@ElementCollection`** | Changes the **structural storage model** | Need multiple columns, foreign keys, child tables, relational queries | Not a substitute for a custom JDBC binder when a native type is required. |

For instance, a `Money` combining `amount` and `currency` usually fits well as an `@Embeddable` across two columns. If forced into **one JSON column**, you accept trade-offs in indexing, constraints, querying, and updates. To map a simple Java value object into a `VARCHAR`, `AttributeConverter` is normally enough without writing a custom `JdbcType`.

### 5.1. Illustrating `AttributeConverter` for External Status Codes

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

enum ShipmentState { CREATED, IN_TRANSIT, DELIVERED }

@Converter
public class ShipmentStateConverter
        implements AttributeConverter<ShipmentState, String> {

    @Override
    public String convertToDatabaseColumn(ShipmentState value) {
        if (value == null) return null;
        return switch (value) {
            case CREATED -> "C";
            case IN_TRANSIT -> "T";
            case DELIVERED -> "D";
        };
    }

    @Override
    public ShipmentState convertToEntityAttribute(String value) {
        if (value == null) return null;
        return switch (value) {
            case "C" -> ShipmentState.CREATED;
            case "T" -> ShipmentState.IN_TRANSIT;
            case "D" -> ShipmentState.DELIVERED;
            default -> throw new IllegalArgumentException("Unknown state: " + value);
        };
    }
}

// In entity:
@Convert(converter = ShipmentStateConverter.class)
private ShipmentState state;
```

With `@Convert`, the converted `String` is stored; a converter does not guarantee a native enum column. Do not combine `@Enumerated` simultaneously if the two enum mapping mechanisms conflict. Invalid legacy values will cause the converter to throw on read, requiring a real-data migration/validation plan.

### 5.2. When Writing a Custom Type, Control Both Directions

A custom `JdbcType` cannot handle only writes via `PreparedStatement`. It also requires JDBC reads, SQL `NULL` handling, intermediate Java types, equality, snapshot/dirty checking, second-level caching, and driver exceptions. For mutable values, ensure `MutabilityPlan` implements deep copying and comparison properly. In particular, a custom string-based JSON converter lacking canonicalization rules can cause Hibernate to emit unnecessary SQL updates or miss changes.

Prefer built-in mappings and public annotations before writing SPIs. Moving from Hibernate 5 to Hibernate 6 shifted many legacy type APIs to **compositional basic mappings** (`JavaType` + `JdbcType` + converter), so `UserType`/`BasicType` recipes from Hibernate 5 may no longer apply unchanged.

## 6. Hibernate Versions Can Change Default Mappings

A crucial principle: **never treat a version's default mapping behavior as a permanent contract**.

| Group | Milestone/Behavior to Watch | Deployment Consequence |
| --- | --- | --- |
| JSON | In Hibernate 6, explicit JSON mapping uses `@JdbcTypeCode(SqlTypes.JSON)` and a format mapper; aggregate/function support keeps evolving across releases | Do not port Hibernate 5 to 6 merely by changing package imports; audit mappings and JSON libraries. |
| Basic arrays | Since Hibernate 6.1, many arrays/collections tend toward SQL ARRAY per dialect capabilities instead of legacy binary | Old and new schemas may diverge; plan migrations before upgrading. |
| `Byte[]` | Hibernate 6.2 distinguishes `Byte[]` from `byte[]` more strictly in default mappings because `Byte` elements can be null | Do not assume wrapper byte arrays still persist like `VARBINARY` as before. |
| Named enums | Support level and native enum selection vary across Hibernate and DBMS versions | Audit `EnumType.STRING`, `SqlTypes.NAMED_ENUM`, DB type names, and migrations. |
| DBMS / dialect identification | Supported DBMS/version lists evolve across Hibernate lines | Update drivers, dialects, and versions together; do not only edit the JDBC URL. |
| Custom type SPI | Descriptor organization and registration differ substantially between Hibernate 5 and 6 | Do not copy old custom `Type`/`UserType` code without checking current APIs. |

Per Hibernate 6.6 documentation, basic arrays outside special cases map to `SqlTypes.ARRAY`; if a DBMS lacks native SQL arrays, the dialect may choose a JSON/XML/VARBINARY fallback. However, **this applies to Hibernate 6.6**, not as a promise for every Hibernate 6/7 release or driver.

A common upgrade failure: an older Hibernate app stored a list of numbers in a binary column; the newer version infers SQL ARRAY. Running `ddl-auto=update` alone may not safely convert existing rows into the new format. Design explicit migrations, check current column types, and verify reads/writes before cutover.

## 7. `Dialect` Is More Than a Class Name in Configuration

`Dialect` represents numerous capabilities of a DBMS/version: DDL type names, presence of SQL ARRAY/JSON, enum types, function syntax, locking, identity, pagination, expressions, and SQL generation strategies. Modern Hibernate normally auto-detects the dialect via JDBC metadata; you can specify it manually when truly required and supported for the target DBMS:

```properties
# PostgreSQL example, needed only when explicitly specifying:
hibernate.dialect=org.hibernate.dialect.PostgreSQLDialect
```

Setting this property **does not** create databases, swap JDBC drivers, install extensions, or turn a MySQL schema into PostgreSQL. Beyond `Dialect`, verify:

1. **Database product and version:** does it support native JSON/arrays/enums, and starting in which version?
2. **JDBC driver and version:** can the driver bind/extract this SQL type, or does it rely on wrapper/vendor objects?
3. **Hibernate ORM and addon versions:** which APIs and dialects are supported, and did default mappings change?
4. **Physical schema:** do type names, `NULL`/`NOT NULL`, indexes, constraints, and stored values match the mapping?
5. **Actual queries:** do the DBMS and indexes handle JSON paths, array operators, custom functions, and casts properly?

### 7.1. Quick Comparison by Capability, Not Type Name

| Need | PostgreSQL (Illustrative) | Other DBMSs |
| --- | --- | --- |
| JSON | `json`/`jsonb`, specialized operators and indexes | Type names, JSON functions, and indexes vary by product/version. |
| Basic arrays | Native SQL arrays such as `text[]`, `integer[]` | May support SQL ARRAY or use a dialect fallback. |
| UUID | Native `uuid` SQL type | May use binary/char/varchar or another native type. |
| Named enum | DB-defined SQL enum type | May have vendor-specific native enums or none at all. |
| Spatial/vector | May need extensions like PostGIS/pgvector | Requires product-specific libraries, extensions, or SQL types. |

If an organization deploys across multiple DBMSs, maintain a **versioned capability support matrix** rather than promising that every Hibernate-mapped attribute queries identically across all DBMSs.

## 8. Observing Actual SQL, Schemas, and Data

When actual behavior diverges from expectations, separate three questions:

**(A) What mapping did Hibernate build?** Check annotations on fields/getters, `@Convert`, `@JdbcTypeCode`, basic vs. collection relationship mapping, Hibernate settings, and version. A `Map` mapped as basic JSON differs from an `@ElementCollection` or association table.

**(B) What column type exists in the database?** Compare migration-created schemas with Hibernate's expected DDL. `validate` mode checks only what Hibernate can verify; it does not validate JSON schemas, array elements, indexes, constraints, or historical payloads.

**(C) What do actual SQL and JDBC bindings look like?** Enable controlled logging in development:

```properties
# Example when using a logging framework configured with these loggers:
# org.hibernate.SQL = DEBUG
# org.hibernate.orm.jdbc.bind = TRACE
```

Exact logger names and settings depend on framework and version. Parameter bind logs can expose personal data or secrets inside JSON, so never leave such verbosity enabled casually in production.

Common symptoms:

| Symptom | Causes to Investigate |
| --- | --- |
| Startup mapping error with `SqlTypes.JSON` | Missing/incompatible JSON mapper library; non-serializable Java class; conflicting annotations. |
| `column ... is of type jsonb but expression is of type character varying` | Column and JDBC parameter are not bound/cast to expected DB type; legacy mapping or converter may be active. |
| Array created as JSON/BINARY | Dialect/DBMS does not use native SQL array for that mapping; missing element/driver support. |
| `ANY` query or JSON operator runs on PostgreSQL, fails elsewhere | Vendor-specific native SQL; dialect does not rewrite hand-written SQL. |
| After upgrade, schema validation reports type mismatch | Default SQL type changed between versions; migration did not alter column or annotation forces old type. |
| Mutating map/list/array inside entity produces no `UPDATE` | Mapping mutability/snapshot/dirty-checking semantics mismatch; inspect in-place mutations and custom types. |
| Legacy JSON fails to deserialize | Payload schema changed, Java class changed, format mapper changed, null/generic/enum handling incompatible. |

## 9. Workflow for Implementing Non-Standard Data Types

**Step 1 — Clarify business needs.** Must the attribute filter/join/index by elements, or simply store and return the whole structure? Are relational constraints needed? If data has an independent lifecycle or needs foreign keys, prefer relational tables. JSON/arrays pay off only when storage shape matches access patterns.

**Step 2 — Lock down the Java contract.** Choose `Map`, immutable POJO, `String[]`, `List<String>`, `UUID`, or value object; define `null`, empty, `null` elements, equality, ordering, and payload versioning. For mutable types, define how Hibernate tracks mutations.

**Step 3 — Choose the minimal mapping required.** Try built-in basic types first. Use `@JdbcTypeCode(SqlTypes.JSON)` for JSON; `SqlTypes.ARRAY` for arrays; `AttributeConverter` when only transforming domain types into relational Java types. Write custom descriptors only when binding/extraction/mutability exceeds built-in capabilities.

**Step 4 — Lock the support matrix.** Document Hibernate version, driver, DBMS, and dialect. Verify native support vs. fallback for JSON, arrays, enums, or specialized types. If targeting multiple DBMSs, isolate portable APIs from DBMS-specific query branches.

**Step 5 — Design migrations and indexes.** Create schemas with exact SQL type names, constraints, indexes, and legacy data conversion paths. Avoid relying on `hbm2ddl.auto=update` for complex column transformations. Use versioned migration tools like Flyway or Liquibase.

**Step 6 — Verify read/write round-trips on the target database.** In dev/integration environments, inspect `INSERT`/`UPDATE`/`SELECT`, JDBC binding, `null`/empty states, legacy JSON payloads, Unicode data, and actual query expressions. This verification is an engineering delivery step, not a guarantee built into Hibernate.

**Step 7 — Govern upgrades.** When changing Hibernate/dialect/driver versions, review migration guides and generated SQL DDL for types prone to default shifts such as arrays, wrapper byte arrays, enums, and JSON aggregates. Changing one annotation can simultaneously require updating columns, data, indexes, and query code.

## 10. Three Applied Design Scenarios

### Scenario A — Profile with Flexible Preferences

A system stores many small preferences (`theme`, `locale`, notifications…) always fetched with the profile and rarely queried by individual key. **A JSON column** reduces schema churn when fields evolve. Use an appropriate POJO/`Map`, `@JdbcTypeCode(SqlTypes.JSON)`, a JSON format mapper, and payload versioning. If the product later searches millions of profiles by `locale`, evaluate specialized indexes or promoting high-traffic query fields into dedicated columns.

### Scenario B — Tag List Queried Across Multiple DBMSs

`String[]`/SQL ARRAY is concise on PostgreSQL, yet queries like `= ANY(tags)` are not portable. If the system must support multiple DBMSs and frequently queries tags, **`@ElementCollection` with an `article_tags` table** offers a consistent index/join model. If storing only a small set always read alongside the entity, SQL ARRAY or JSON remains reasonable after verifying dialect/driver support.

### Scenario C — Payment Status Enum and Legacy Schema

An application currently stores `PaymentStatus` in `VARCHAR` with `NEW`, `PAID`. Switching to a PostgreSQL native enum is a **schema and operational decision**, not just adding `SqlTypes.NAMED_ENUM`. You must create the SQL type, alter the column, validate existing rows, check constraints, align the Hibernate type name, and plan how future states are added. If portability and frequent enum updates outweigh native type enforcement, keep using strings or a converter with stable codes.

## 11. Versioned References

- **Hibernate ORM 6.6 User Guide:** [Basic values, JSON mapping, basic arrays, basic collections, aggregate mappings](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html). Coverage of JSON, `Byte[]`, array fallbacks, and `Dialect` in this article uses Hibernate 6.6 behavior as its baseline.
- **Hibernate `@JdbcTypeCode` Javadoc:** [Annotation contract](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/annotations/JdbcTypeCode.html). Review field/method placement semantics and notes on collection/`Map` mappings.
- **Hibernate migration guides:** consult the relevant migration section in the [Hibernate ORM documentation](https://hibernate.org/orm/documentation/) when upgrading minor/major versions; APIs and defaults for specialized types may change.

The core takeaway is that **a Java type does not dictate a single SQL type**. With JSON, arrays, or vendor-specific types, you must understand the Java structure, the JDBC mechanism Hibernate selects, `Dialect` capabilities, the physical schema, and business queries. Design mappings around data needs first, then lock versions/capabilities and plan matching migrations to avoid surprises when changing DBMSs or upgrading Hibernate.
