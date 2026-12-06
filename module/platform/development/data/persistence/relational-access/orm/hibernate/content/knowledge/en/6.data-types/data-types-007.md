# @JdbcTypeCode and Specifying JDBC Representations

In Hibernate ORM, a Java attribute is not necessarily stored in the database using a SQL type with the same name as the Java type. For instance, a `UUID` can flow through JDBC as a native UUID or as characters; a `Map<String, Object>` can be represented as JSON; a Java array can use a SQL `ARRAY` on database systems that support it.

Starting in Hibernate 6, the **`@JdbcTypeCode`** annotation lets you explicitly specify the **JDBC representation** Hibernate should use when reading and writing an attribute. This annotation does not act in isolation: Hibernate also needs to know the Java type, value conversion logic, dialect, and actual column type in the database.

This lesson explains the JDBC representation selection mechanism, how to use `@JdbcTypeCode`, examples with JSON, UUID, ARRAY, and character types, and how to distinguish this annotation from related mapping mechanisms.

## 1. Why Specify a JDBC Representation?

Consider an entity with the field:

~~~java
private UUID externalId;
~~~

In business code, `externalId` is a `java.util.UUID`. When Hibernate persists the entity, it must handle several tasks:

1. Understand the Java type and value of the field.
2. Determine how to bind the value to a `PreparedStatement` SQL parameter.
3. Determine how to extract the value from a `ResultSet` when loading the entity.
4. Use dialect and mapping metadata to pick an appropriate column type if Hibernate generates DDL.
5. Ensure JDBC binding/extraction is compatible with the existing database schema.

We can visualize this flow as follows:

~~~mermaid
flowchart TD
    A["Entity field<br/>UUID / String / Map / byte[]"] --> B["Hibernate JavaType"]
    B --> C["Hibernate JdbcType"]
    C --> D["JDBC PreparedStatement / ResultSet"]
    D --> E["Database column"]
    F["Dialect + mapping metadata"] -.-> C
    F -.-> E
~~~

| Component | Role | Examples |
| --- | --- | --- |
| Java type | Value manipulated by the application | `UUID`, `String`, `Map<String, Object>` |
| Hibernate `JavaType` | Describes Java value semantics, assists conversion, comparison, and mutability handling | Descriptors for `String` or `UUID` |
| Hibernate `JdbcType` | Defines how values are bound/extracted via JDBC | `VARCHAR`, `CHAR`, `JSON`, `UUID` |
| `SqlTypes` | Set of type codes referencing JDBC/SQL categories in Hibernate | `SqlTypes.JSON`, `SqlTypes.CHAR` |
| `Dialect` | Encapsulates differences between database management systems | PostgreSQL, MySQL, Oracle… |
| SQL column type | Physical column type in the schema | `jsonb`, `uuid`, `varchar(36)` |

**Key point:** Java type, JDBC type, and SQL column type are related yet distinct concepts. `@JdbcTypeCode` steers the JDBC layer; it does not determine everything else by itself.

## 2. @JdbcTypeCode Syntax in Hibernate 6

Imports:

~~~java
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
~~~

Example:

~~~java
@JdbcTypeCode(SqlTypes.JSON)
private Map<String, Object> settings;
~~~

`@JdbcTypeCode` takes an integer code indicating the JDBC type, usually passed via a constant in `org.hibernate.type.SqlTypes` for readability.

Hibernate uses this code to look up the matching `JdbcType` in its type registry. From there, parameter binding, result extraction, and part of the dialect's SQL type selection adapt according to the mapping.

`SqlTypes` contains codes matching many `java.sql.Types` constants alongside Hibernate extension codes such as `JSON` or `UUID`. Thus, `SqlTypes.JSON` is **a type code within Hibernate's type system**, not a guarantee that every JDBC driver shares an identical native SQL JSON type.

### 2.1. When Should You Declare It?

Declare it when there is a specific requirement:

- An attribute should be persisted as JSON instead of its default mapping.
- A UUID must be stored as `CHAR` to match an existing schema.
- You want to specify JDBC `ARRAY` for an eligible attribute.
- You need to steer text or binary storage toward a specific JDBC form.
- Hibernate's default mapping does not match an existing column type.

If a `String`, `Integer`, or `LocalDate` is already mapped properly by Hibernate with no special requirements, **do not add `@JdbcTypeCode` to every field**.

### 2.2. Annotation Limitations

`@JdbcTypeCode`:

- Does not automatically add or drop columns in an existing database.
- Does not execute data migrations.
- Does not guarantee any arbitrary Java object can be converted to the chosen JDBC type.
- Does not replace `AttributeConverter` when a domain object needs custom transformation logic.
- Does not automatically create indexes, foreign keys, or ORM relationships.
- Is a Hibernate-specific annotation, not part of standard JPA.

Selecting a JDBC code is only one decision in the overall mapping process.

## 3. JSON Example: Storing Dynamic Settings in One Column

A typical use case is a column holding flexible settings:

~~~json
{
  "theme": "dark",
  "notifications": true,
  "maxItems": 25
}
~~~

When this value acts as a small document owned by the entity, JSON can be cleaner than creating many separate columns.

### 3.1. Hibernate 6 Entity

~~~java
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
@Table(name = "document_records")
public class DocumentRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "attributes", nullable = false)
    private Map<String, Object> attributes = new LinkedHashMap<>();

    protected DocumentRecord() {
        // Constructor required by JPA.
    }

    public DocumentRecord(Map<String, Object> attributes) {
        this.attributes = new LinkedHashMap<>(attributes);
    }

    public Long getId() {
        return id;
    }

    public Map<String, Object> getAttributes() {
        return attributes;
    }

    public void setAttributes(Map<String, Object> attributes) {
        this.attributes = new LinkedHashMap<>(attributes);
    }
}
~~~

`@Id` is placed on a field, so the entity uses **field access** by default; `@JdbcTypeCode` is likewise placed on the mapped field.

With PostgreSQL and a compatible dialect, a migration can create the schema as:

~~~sql
CREATE TABLE document_records (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    attributes JSONB NOT NULL
);
~~~

`JSONB` is a PostgreSQL-specific type. Other databases may use different column types or require different setup. `@JdbcTypeCode(SqlTypes.JSON)` does not mean every database names the column `jsonb`.

### 3.2. Persisting and Loading JSON

Inside an active transaction:

~~~java
DocumentRecord record = new DocumentRecord(Map.of(
    "theme", "dark",
    "notifications", true,
    "maxItems", 25
));

em.persist(record);
em.flush();

Long id = record.getId();

em.clear(); // Next lookup must reload from the database.
DocumentRecord loaded = em.find(DocumentRecord.class, id);

System.out.println(loaded.getAttributes().get("theme")); // dark
~~~

The application sees a `Map`, while Hibernate uses a JSON mapper and the corresponding `JdbcType` to convert to and from the JDBC representation.

Hibernate **does not create a separate column for each key** in the Map, nor does it turn JSON elements into entities with ORM relationships.

### 3.3. Prerequisites

For JSON mapping to work reliably, ensure:

1. The Hibernate version supports `@JdbcTypeCode(SqlTypes.JSON)`, typically Hibernate 6.
2. A compatible JSON library is present for Hibernate serialization/deserialization, such as Jackson or a suitable JSON-B implementation.
3. The dialect is configured appropriately for the database.
4. The physical SQL column has a compatible type.
5. The Java type (`Map` or POJO) is serializable by the JSON mapper.

In Spring Boot applications, Jackson may already be on the classpath via another starter, but **never assume the JPA starter alone provides the necessary JSON mapper**.

### 3.4. JSON Does Not Automatically Support All JPQL Queries

For instance, PostgreSQL has syntax for querying JSON keys:

~~~sql
SELECT id
FROM document_records
WHERE attributes ->> 'theme' = 'dark';
~~~

This is **PostgreSQL-specific native SQL**. `@JdbcTypeCode(SqlTypes.JSON)` does not automatically teach Hibernate every database's JSON operators at the JPQL level. You may need native queries, supported SQL/dialect functions, or a different mapping/query strategy.

If you need to filter, join, and constrain individual JSON elements independently, consider a relational table model instead of storing everything inside one column.

### 3.5. Mutable JSON and Dirty Checking

For mutable `Map` or POJO structures, pay attention to how Hibernate detects changes and copies snapshots. Behavior can depend on `JavaType`, mutability plan, JSON mapper, and how values are assigned.

Example:

~~~java
DocumentRecord record = em.find(DocumentRecord.class, id);
record.getAttributes().put("theme", "light");
~~~

Do not assume every deep modification inside nested Maps or Lists is detected consistently across every mapping. For critical data, create a new value and assign it through the setter:

~~~java
DocumentRecord record = em.find(DocumentRecord.class, id);

Map<String, Object> updated =
    new LinkedHashMap<>(record.getAttributes());

updated.put("theme", "light");
record.setAttributes(updated);
~~~

Verify actual persistence behavior for your mapping and consider version locking when multiple transactions may edit the same JSON document concurrently. `@Version` can help prevent unintended overwrites.

## 4. UUID: Keeping Java UUID While Choosing the JDBC Representation

UUIDs clearly illustrate the difference between Java types and storage types.

### 4.1. Letting Hibernate Choose

~~~java
@Id
private UUID id;
~~~

Hibernate can select a UUID mapping suited to the dialect. For example, PostgreSQL has a native `uuid` column type. When designing a new schema on a database with strong native support, the default is often sensible.

### 4.2. UUID Stored as CHAR

Suppose a legacy schema has an `external_id CHAR(36)` column. You can specify:

~~~java
@JdbcTypeCode(SqlTypes.CHAR)
@Column(name = "external_id", length = 36)
private UUID externalId;
~~~

Java code still gets and sets `UUID`:

~~~java
UUID value = entity.getExternalId();
~~~

Meanwhile, Hibernate is steered toward binding and extracting using character representation. Verify Hibernate conversion capability, JDBC driver behavior, legacy data, column length, and final DDL before adopting.

Never assume a column holding arbitrary strings will always parse cleanly as a valid `UUID`.

### 4.3. Native UUID

Hibernate defines a dedicated type code:

~~~java
@JdbcTypeCode(SqlTypes.UUID)
private UUID trackingId;
~~~

This expresses explicit intent to use a UUID JDBC representation. The actual SQL type still depends on the dialect: **not every database has a column type named `UUID`**.

### 4.4. UUID in Binary Form

Some systems use a 16-byte binary representation to save space compared to `CHAR(36)`. That is a different design choice requiring consistent mapping, driver, schema, and migrations. Never simply change the JDBC code without verifying byte ordering, historical values, and other services consuming the data.

## 5. ARRAY: Mapping Java Arrays Over JDBC

Some database systems support SQL `ARRAY`. For example, with PostgreSQL and a compatible element type:

~~~java
@JdbcTypeCode(SqlTypes.ARRAY)
@Column(name = "tags")
private String[] tags;
~~~

A schema might use:

~~~sql
CREATE TABLE article_tags (
    id BIGINT PRIMARY KEY,
    tags TEXT[]
);
~~~

`SqlTypes.ARRAY` requests the SQL ARRAY JDBC representation. However, support for mapping `String[]`, how the driver constructs SQL arrays, and behavior on other databases depend on **Hibernate version, JDBC driver, dialect, and element type**. Do not treat this example as a guarantee of portability across all DBMSs.

### ARRAY, JSON, or Relational Table?

| Data Shape | Option to Consider | Trade-Off |
| --- | --- | --- |
| Small set of basic values tied to a single record | `ARRAY` if well-supported by DB | DB/dialect dependent; array querying has specific syntax |
| Flexible structure with nested objects | `JSON` | Key indexing, querying, and updating depend on DB |
| Elements with IDs, lifecycles, relationships, or independent updates | Relational table | More schema components, clearer constraints |

`@JdbcTypeCode` does not replace `@OneToMany` relational models or join tables when elements have independent business lifecycles.

## 6. Strings and Binary Data: Tuning the JDBC Type

### 6.1. VARCHAR

For standard string attributes:

~~~java
@JdbcTypeCode(SqlTypes.VARCHAR)
@Column(name = "title", length = 200)
private String title;
~~~

`SqlTypes.VARCHAR` specifies the JDBC representation; `@Column(length = 200)` provides length metadata for the schema and DDL generation. They serve different roles.

When Hibernate already maps `String` to `VARCHAR` automatically, adding `@JdbcTypeCode(SqlTypes.VARCHAR)` may offer no extra benefit.

### 6.2. LONGVARCHAR

~~~java
@JdbcTypeCode(SqlTypes.LONGVARCHAR)
@Column(name = "description")
private String description;
~~~

This steers the JDBC type toward long character strings. The dialect chooses the physical SQL type, such as the database's long text type. `LONGVARCHAR` does not necessarily share `CLOB` semantics; if large-object storage is intended, understand `@Lob` and how your driver/database handles LOBs.

### 6.3. VARBINARY

~~~java
@JdbcTypeCode(SqlTypes.VARBINARY)
@Column(name = "checksum_bytes")
private byte[] checksum;
~~~

The Java field is `byte[]` and the JDBC representation is binary. For storing large files or data requiring streaming, consider `BLOB` or dedicated object storage; do not assume `VARBINARY` fits every payload size.

## 7. Comparison with Related Mapping Mechanisms

| Mechanism | Primary Goal | When to Use |
| --- | --- | --- |
| `@JdbcTypeCode(SqlTypes.X)` | Select a JDBC type by registered code | JSON, UUID, CHAR, ARRAY, binary… |
| `@JdbcType(SomeJdbcType.class)` | Specify a `JdbcType` implementation class directly | Need a specialized custom JDBC type |
| `@JavaType(SomeJavaType.class)` | Specify the Java representation descriptor | Need custom Java value comparison/mutability semantics |
| `@Type(SomeUserType.class)` | Use a custom Hibernate type | Specialized mapping unsupported by standard mappings |
| `@Convert(converter = ...)` | Transform domain Java value to relational Java value | Value objects needing conversion |
| `@Column(columnDefinition = "...")` | Specify exact column declaration in generated DDL | DB-specific SQL column definition |
| `@Enumerated` | Specify storing enum by name or ordinal | Entities with enums |
| `@Lob` | Describe large objects in JPA | BLOB/CLOB as required |

### 7.1. @JdbcTypeCode vs. @JdbcType

With:

~~~java
@JdbcTypeCode(SqlTypes.JSON)
private Map<String, Object> settings;
~~~

you instruct Hibernate: *pick the `JdbcType` registered for the JSON code*. By contrast, `@JdbcType` directly references a specific `JdbcType` implementation class.

Normally, if you simply want to store JSON in a Hibernate-supported database, start with `@JdbcTypeCode(SqlTypes.JSON)` before building a custom `JdbcType`.

### 7.2. @JavaType Solves a Different Part

`JavaType` deals with how Hibernate understands and manipulates Java values, such as conversion, equality, and mutability. If a custom domain value lacks a suitable descriptor or comparison/dirty checking behaves improperly, selecting only the JDBC type may not be enough.

### 7.3. AttributeConverter Transforms Domain Values

Value object example:

~~~java
public record ProductCode(String value) {}
~~~

You can use a JPA `AttributeConverter<ProductCode, String>`:

~~~java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class ProductCodeConverter
        implements AttributeConverter<ProductCode, String> {

    @Override
    public String convertToDatabaseColumn(ProductCode code) {
        return code == null ? null : code.value();
    }

    @Override
    public ProductCode convertToEntityAttribute(String value) {
        return value == null ? null : new ProductCode(value);
    }
}
~~~

Entity:

~~~java
@Convert(converter = ProductCodeConverter.class)
@Column(name = "product_code", length = 30)
private ProductCode code;
~~~

Here `@Convert` defines the transformation from `ProductCode` to `String`. `@JdbcTypeCode` steers the JDBC representation of the relational value. The two mechanisms can interact, so avoid stacking multiple annotations arbitrarily without confirming the resulting type mapping.

### 7.4. @Column(columnDefinition) Specifies SQL DDL, Not JSON Serialization

A common source of confusion:

~~~java
@Column(columnDefinition = "jsonb")
private Map<String, Object> attributes;
~~~

`columnDefinition` dictates the SQL column declaration for DDL generation. It **does not ensure Hibernate knows how to serialize `Map`, select a JSON `JdbcType`, or bind parameters properly**.

In Hibernate 6, the clear way to express JSON mapping intent is typically:

~~~java
@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "attributes")
private Map<String, Object> attributes;
~~~

If database migrations require a PostgreSQL `jsonb` column, create the column in the migration. Use `columnDefinition` when necessary, recognizing that it couples the mapping to database-specific syntax.

### 7.5. Enums Require Semantics, Not Just a JDBC Type

Example:

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

`@Enumerated(EnumType.STRING)` declares that the enum maps by constant name rather than ordinal. Hibernate and the dialect can then select an appropriate JDBC/SQL type, including native enum types in some cases.

Adding `@JdbcTypeCode(SqlTypes.VARCHAR)` alone **does not replace the semantic contract** of `@Enumerated`.

## 8. Placing @JdbcTypeCode According to Access Strategy

Hibernate/JPA supports FIELD access and PROPERTY access:

- **FIELD:** the provider reads/writes fields directly; mapping annotations normally go on fields.
- **PROPERTY:** the provider reads/writes via getters/setters; mapping annotations normally go on getters.

Where `@Id` or `@EmbeddedId` is placed usually determines default access unless `@Access` is specified explicitly.

### 8.1. Field Access

~~~java
@Entity
public class UserPreferences {

    @Id
    private Long id;

    @JdbcTypeCode(SqlTypes.JSON)
    private Map<String, Object> preferences;
}
~~~

Since `@Id` is on the field, `@JdbcTypeCode` is also placed on the mapped field.

### 8.2. Property Access

~~~java
@Entity
public class UserPreferences {

    private Long id;
    private Map<String, Object> preferences;

    @Id
    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    @JdbcTypeCode(SqlTypes.JSON)
    public Map<String, Object> getPreferences() {
        return preferences;
    }

    public void setPreferences(Map<String, Object> preferences) {
        this.preferences = preferences;
    }
}
~~~

When `@Id` is on the getter, place `@JdbcTypeCode` on the corresponding getter. Mixing field and getter annotations without understanding access strategy can cause Hibernate to ignore overrides.

## 9. Dialect and Physical SQL Types

The same `SqlTypes` code can correspond to different physical SQL types.

| Intent | Java Type | Typical JDBC Code | Possible SQL Column Type |
| --- | --- | --- | --- |
| Regular string | `String` | `SqlTypes.VARCHAR` | `varchar(n)` or equivalent |
| Long string | `String` | `SqlTypes.LONGVARCHAR` | `text` or long string type |
| Native UUID | `UUID` | `SqlTypes.UUID` | PostgreSQL `uuid` or other representation |
| Character UUID | `UUID` | `SqlTypes.CHAR` | `char(36)` or compatible type |
| JSON | `Map` or suitable POJO | `SqlTypes.JSON` | PostgreSQL `jsonb`, other JSON types |
| SQL array | `String[]` | `SqlTypes.ARRAY` | `ARRAY` if supported by DB and driver |
| Binary | `byte[]` | `SqlTypes.VARBINARY` | `varbinary`, `bytea`, or equivalent |

The last column is illustrative, **not a guarantee of exact DDL across every DBMS**.

### 9.1. Existing Column Types Remain Decisive

If the database has a `VARCHAR` column while Hibernate tries to bind values as native JSON, SQL execution can fail with a type mismatch. Conversely, if the database has a `jsonb` column while Hibernate binds parameters as ordinary strings, the driver/database may reject them or require an explicit cast.

Therefore, verify simultaneously:

1. Java field type and annotations.
2. JDBC type selected by Hibernate.
3. Existing SQL column type.
4. Actual dialect and JDBC driver.
5. Historical data stored in the table.

### 9.2. Migrations and Validation

In migration-managed projects, schemas change independently of entities. In Spring Boot, you can enable validation:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

`validate` compares mappings against the schema within Hibernate/dialect/driver capabilities; it neither creates nor alters columns. Moving from `VARCHAR` to JSON requires a compatible data migration, not merely editing Java annotations.

Successful validation also does not prove legacy data satisfies all business rules or that every query works as expected.

## 10. Configuring a Spring Boot Application with JSON Mapping

Example Gradle dependencies in a project using Hibernate 6 via a compatible Spring Boot version:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'com.fasterxml.jackson.core:jackson-databind'
    runtimeOnly 'org.postgresql:postgresql'
}
~~~

In projects using proper dependency management, library versions are aligned automatically. Example connection configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shop
    username: shop_app
    password: ${APP_DB_PASSWORD}
  jpa:
    hibernate:
      ddl-auto: validate
~~~

These details illustrate a development setup. Real passwords should be managed via infrastructure secrets rather than committed directly into source code.

Example repository and service reusing the `DocumentRecord` entity shown earlier:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface DocumentRecordRepository
        extends JpaRepository<DocumentRecord, Long> {
}
~~~

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.Map;

@Service
public class DocumentService {
    private final DocumentRecordRepository repository;

    public DocumentService(DocumentRecordRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Long create() {
        DocumentRecord record = new DocumentRecord(Map.of(
            "theme", "dark",
            "maxItems", 25
        ));

        return repository.save(record).getId();
    }
}
~~~

Business code never constructs raw JSON strings manually. When persistence mappings, JSON mapper, dialect, and SQL columns align, Hibernate handles conversion across JDBC. The example still requires the actual schema, transactions, and dependencies to be properly configured.

## 11. Diagnosing JDBC Type Mapping Errors

Errors can arise at any of several layers:

| Symptom | What to Check |
| --- | --- |
| Hibernate does not know how to map a Java class | `JavaType`, converter, custom type, or required annotation |
| Object fails to serialize to JSON | JSON library, object type, structure, JSON mapper |
| Insert/update rejected by database for type mismatch | `JdbcType` binding, SQL column type, dialect, driver |
| Entity load fails reading values | JDBC extraction, malformed legacy data, conversion |
| Map/POJO mutations are not detected | Dirty checking, mutability, update pattern |
| Works on one DB, fails on another | SQL syntax, type support, dialect portability |
| Hibernate validate reports mismatch | Physical schema differs from entity mapping or driver metadata |

### 11.1. Inspecting SQL and Parameter Binding

In Hibernate 6, illustrative logging config with Spring Boot:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

`org.hibernate.SQL` displays generated SQL, while the bind logger exposes JDBC parameter binding details. Enable verbose binding logs only when needed in appropriate environments, as bound parameters can contain sensitive data.

Steps to isolate the root cause:

1. Verify the annotation sits on the proper FIELD/PROPERTY target.
2. Check the running Hibernate version and dialect.
3. Inspect the physical column type in the database.
4. Confirm the driver and JSON/special-type converter libraries are present.
5. Determine whether failure occurs at serialization, binding, SQL execution, or extraction.
6. Reload the entity in a fresh persistence context to separate in-memory state from persisted values.

### 11.2. Nulls and Special Data Cases

With JSON/ARRAY/binary types, distinguish:

- SQL `NULL` vs. JSON content containing literal `null`.
- Empty JSON object `{}` vs. absent value.
- Empty SQL `ARRAY` vs. SQL `NULL`.
- Valid UUID strings vs. malformed legacy data.
- Long strings or binary payloads exceeding column capacity.

`@JdbcTypeCode` steers representation, yet does not replace validation or data rules at the business and database layers.

## 12. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| "`@JdbcTypeCode` creates a column whose type matches the `SqlTypes` name." | It steers the JDBC type; dialect/DDL/schema play separate roles. |
| "`@Column(columnDefinition = "jsonb")` alone is enough to persist a Map." | A DDL declaration does not set up JSON serialization or JDBC binding. |
| "With JSON mapping, JSON keys become JPQL properties." | JSON is a single value; querying keys depends on SQL/dialect support. |
| "Any Java type works with any `SqlTypes` code." | Compatibility between `JavaType` and `JdbcType` is required. |
| "`SqlTypes.UUID` always creates a native UUID column." | Physical column type depends on database/dialect. |
| "Mutating a nested Map directly is guaranteed to dirty-check." | Behavior depends on mapping/mutability; design updates intentionally. |
| "`@JdbcTypeCode` is a standard JPA annotation." | It is a Hibernate 6 extension. |
| "`@JdbcTypeCode` and `@Convert` are the same." | Converters transform domain values; `JdbcType` selects JDBC binding/extraction. |
| "Changing an annotation migrates the database." | Schema and historical data must be migrated separately. |
| "A JSON column has ORM relationships like `@OneToMany`." | JSON does not create foreign keys, cascades, or entity identities for elements. |

## 13. Workflow for Choosing a JDBC Representation

When mapping a field, proceed in order:

1. **Identify the Java type from business semantics.** Should the value be `UUID`, `Map`, `String`, or a value object?
2. **Inspect the existing or planned schema.** Should the SQL column be JSON, `CHAR`, native `UUID`, `ARRAY`, etc.?
3. **Try default mapping first.** If Hibernate already binds/extracts correctly and matches the schema, no override is needed.
4. **Specify JDBC representation when needed.** Use `@JdbcTypeCode(SqlTypes.X)` when an appropriate code exists.
5. **Determine whether custom conversion is needed.** If a domain value must convert to a different relational Java type, consider `AttributeConverter` or a custom type.
6. **Check dialect/driver constraints.** Especially for JSON, `ARRAY`, and native `UUID`.
7. **Plan data migrations.** Ensure legacy data fits before switching mappings.
8. **Address mutable values and concurrency.** For JSON/arrays, define update and dirty-checking behavior.
9. **Evaluate portability.** If supporting multiple databases, avoid unnecessary reliance on vendor-specific SQL type syntax.

## 14. Practice Exercises

### Exercise 1: Distinguishing Type Layers

Given the mapping:

~~~java
@JdbcTypeCode(SqlTypes.JSON)
private Map<String, Object> preferences;
~~~

Identify the Java type, the `JdbcType` code, the dialect's role, and why `@Column(columnDefinition = "jsonb")` alone cannot replace this annotation.

### Exercise 2: UUID with a Legacy Schema

A database has an `external_id CHAR(36)` column, while business code wants to use `UUID`. Propose a mapping and list the risks to address if historical rows contain invalid UUID strings.

### Exercise 3: ARRAY vs. Relational Table?

An article management system has a list of tags. When is storing `String[]` with `SqlTypes.ARRAY` appropriate? When should you separate a `tags` table and join table?

### Exercise 4: JSON Insert Fails

An entity declares `@JdbcTypeCode(SqlTypes.JSON)`, yet inserts fail with the database rejecting the data type. List the layers to check, from Java type down to JDBC binding and SQL column type.

### Hints

- **Exercise 1:** Java type is `Map`; JDBC code is JSON; dialect and schema determine column type. `columnDefinition` mainly affects DDL.
- **Exercise 2:** Consider `@JdbcTypeCode(SqlTypes.CHAR)` on `UUID`, verify driver/conversion behavior, and sanitize legacy rows.
- **Exercise 3:** `ARRAY` can fit small value sets tightly bound to a single record; a relational table fits when tags have independent identities and relationships.
- **Exercise 4:** Inspect JSON mapper/classpath, Java value, Hibernate type mapping, dialect, JDBC driver, data, and actual SQL column type.

---

**Takeaway:** `@JdbcTypeCode` in Hibernate 6 lets you **explicitly specify the JDBC representation** via `SqlTypes` codes. Picking the right JDBC code is an important step, while correctness also depends on `JavaType`, converters/serializers, dialect, JDBC driver, schema, and persisted data.
