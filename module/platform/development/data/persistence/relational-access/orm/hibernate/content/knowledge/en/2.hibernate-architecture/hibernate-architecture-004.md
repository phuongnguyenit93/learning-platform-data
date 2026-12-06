# Mapping Metadata, Type Descriptors, and Dialect in Hibernate Architecture

When an application calls `session.persist(entity)` or executes an HQL query, Hibernate must answer several questions before emitting SQL: which Java class corresponds to which table, which property is the primary key, how Java values are converted into JDBC parameters, and which SQL syntax the current database understands. Three components work together to solve these questions: **mapping metadata**, **type descriptors**, and **`Dialect`**.

This lesson focuses on **Hibernate ORM 6.x** architecture using `jakarta.persistence.*` APIs. Some class names and internal mechanisms may differ in Hibernate 5 or change across minor versions; examples of generated SQL also depend on the Hibernate version and database management system (DBMS).

## 1. The Big Picture: Three Questions, Three Responsibilities

| Component | Primary question | Examples of information it owns |
| --- | --- | --- |
| **Mapping metadata** | *Where does an object's data live and how are relationships between objects stored?* | `Customer` maps to `customers`; `id` is the primary key; `address` is an embedded component; `orders` is a one-to-many relationship. |
| **Type descriptors** | *What do Java values mean and how are they read/written via JDBC?* | How `BigDecimal` is compared/handled; enums stored by name; which JDBC type binds/extracts a JSON value. |
| **`Dialect`** | *Which column types, functions, and SQL syntax does a specific DBMS support?* | Choosing SQL type names in DDL; generating pagination statements; key generation via identity/sequence; rendering pessimistic locks or SQL functions. |

These three responsibilities are interconnected but distinct. `@Column(name = "total", precision = 19, scale = 2)` describes a column in the mapping; the type system determines how to work with `BigDecimal`/`DECIMAL`; and `Dialect` participates in choosing SQL suitable for PostgreSQL, MySQL, or another DBMS.

```mermaid
flowchart TD
    A[Entities, annotations, XML, config] --> B[Boot mapping metadata]
    B --> C[SessionFactory and runtime mapping model]
    C --> D[Execute persist, load, HQL/Criteria]
    E[JavaType + JdbcType + BasicType / converter] --> D
    F[DBMS Dialect] --> D
    D --> G[SQL + JDBC parameters]
    G --> H[(Database)]
```

Key point: Hibernate does not treat annotations as ad-hoc instructions on every property read/write. It **interprets and validates configuration at startup**, building a mapping model to reuse throughout the lifetime of the `SessionFactory`.

## 2. When Is Mapping Metadata Built?

### 2.1. From Declared Sources to the Runtime Model

A typical native Hibernate API bootstrap sequence:

1. Create a **`ServiceRegistry`** containing infrastructure services and configuration: JDBC connections, transaction management, SQL generation strategies, DBMS information, etc.
2. Feed entity classes and mapping documents into **`MetadataSources`**.
3. **`MetadataBuilder`** aggregates the sources, applies naming strategies and related configurations, and builds **`Metadata`** (the boot-time mapping model).
4. From metadata, Hibernate builds **`SessionFactory`** and runtime components to handle entities, collections, queries, JDBC, and SQL.
5. Each `Session` opened from `SessionFactory` reuses the prepared model; `Session` manages its own persistence context.

```java
import org.hibernate.SessionFactory;
import org.hibernate.boot.Metadata;
import org.hibernate.boot.MetadataSources;
import org.hibernate.boot.registry.StandardServiceRegistry;
import org.hibernate.boot.registry.StandardServiceRegistryBuilder;

StandardServiceRegistry registry = new StandardServiceRegistryBuilder()
        .configure() // reads hibernate.cfg.xml on the classpath
        .build();

try {
    Metadata metadata = new MetadataSources(registry)
            .addAnnotatedClass(Customer.class)
            .addAnnotatedClass(PurchaseOrder.class)
            .buildMetadata();

    try (SessionFactory sessionFactory = metadata.buildSessionFactory()) {
        // Sessions opened from the factory share the runtime mapping model.
    }
} catch (RuntimeException exception) {
    StandardServiceRegistryBuilder.destroy(registry);
    throw exception;
}
```

The example assumes entities have been declared and `hibernate.cfg.xml` configures the connection and JDBC driver. JPA `EntityManagerFactory` can be used instead of native `SessionFactory`; the JPA provider executes the boot steps, while the same mapping and type concepts still apply.

**Distinguishing two kinds of “metadata”:**

- **Mapping metadata** describes the model *the application wants to map*: entities, properties, tables, columns, relationships, keys, inheritance, converters, etc. It can be built from annotations/XML even when physical tables do not yet exist.
- **JDBC `DatabaseMetaData`** is information *reported by the database/driver*: product, version, list of tables/columns, JDBC capabilities, etc. Hibernate can use it to select `Dialect`, validate schemas, or determine certain features. It does not replace mapping metadata.

### 2.2. Sources of Mapping Metadata

| Source | Role | Notes |
| --- | --- | --- |
| Jakarta Persistence annotations | Common declaration style: `@Entity`, `@Id`, `@Column`, `@ManyToOne`, `@Embeddable`, `@Version`, etc. | Convenient to place configuration alongside domain code. |
| Hibernate-specific annotations | Cover specialized needs, e.g. `@JdbcTypeCode`, `@Formula`, `@NaturalId`, `@BatchSize`. | Increases expressiveness but reduces portability across JPA providers. |
| XML mapping | Jakarta Persistence `orm.xml` or Hibernate mapping formats supported by the version. | Useful for separating configuration from source code; requires understanding merge/override rules between XML and annotations. |
| Boot-time config and strategies | `ImplicitNamingStrategy`, `PhysicalNamingStrategy`, metadata/type contributors. | Can alter how table/column names are derived or transformed and how types are registered. |

`Metadata` also captures elements beyond single columns: entity identifiers, inheritance styles, discriminators, primary/foreign keys, collection tables, join columns, fetch policies, cascades, optimistic locking, generators, named queries, etc. Hibernate needs them to generate correct statements and know when to synchronize object state with the database.

## 3. Reading an Entity the Way Hibernate Reads Mapping

Consider the following entities (omitting constructors and getters/setters to focus on mapping):

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

enum OrderStatus { NEW, PAID, CANCELLED }

@Entity
@Table(name = "purchase_orders")
class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "order_code", nullable = false, unique = true, length = 40)
    String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    OrderStatus status;

    @Column(name = "total_amount", nullable = false, precision = 19, scale = 2)
    BigDecimal total;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    Customer customer;

    @Version
    long version;

    Instant createdAt;
}

@Entity
@Table(name = "customers")
class Customer {
    @Id
    Long id;

    @Column(nullable = false, length = 120)
    String name;
}
```

From this example, metadata tells Hibernate:

- `PurchaseOrder` is a lifecycle-managed entity; `purchase_orders` is its mapped table name.
- `id` is the primary key; `IDENTITY` requires a key-generation mechanism compatible with the dialect/database.
- `orderCode`, `status`, `total`, `version`, and `createdAt` are basic attributes, each requiring a specific type mapping.
- `customer` is an **association**: column `customer_id` references the key of the `Customer` entity; Hibernate handles it as an entity link rather than merely serializing the `Customer` object into a column.
- `@Version` participates in optimistic locking: on update, Hibernate includes the current version in the synchronization condition and increments the version appropriately.
- `@Enumerated(EnumType.STRING)` requests representation based on enum constant names; the final physical SQL column type can still vary by dialect.

`@Column(length = 40)` mainly provides column/schema metadata; it **is not** a Java data length validator. To validate input at the application layer, use validation (such as Jakarta Bean Validation) or business logic in addition to database constraints. Likewise, `fetch = LAZY` expresses loading intent; actual runtime behavior can depend on association type, proxies, and bytecode enhancement.

### 3.1. Naming Rules Are Part of Mapping Output

For names not explicitly declared, the **implicit naming strategy** suggests logical names; the **physical naming strategy** converts logical names into physical database names. For example, `createdAt` can become `created_at` if the application configures a camelCase-to-snake_case strategy. This is behavior of the **strategy configuration**, not a universal guarantee across every Hibernate setup nor the job of `Dialect`.

Errors like “column not found” often stem from mismatches between the name expected by mapping and the physical name created, especially when changing naming strategies without aligning migrations.

## 4. The Type System in Hibernate 6: More Than Just an SQL Type Name

A basic attribute must bridge at least two worlds:

- **Java/domain:** objects, equality, immutability, conversions between Java representations.
- **JDBC/database:** JDBC type codes, how values are passed into `PreparedStatement` and read from `ResultSet`, and appropriate column types.

Hibernate 6 models this responsibility as composable components:

| Component | Primary responsibility | Illustration |
| --- | --- | --- |
| `JavaType<T>` | Describes Java-side behavior: representation, comparison, conversion/wrap/unwrap; works with mutability plans. | `String`, `BigDecimal`, `UUID`, and `LocalDateTime` have different Java characteristics. |
| `JdbcType` | Describes the JDBC type and how to bind/extract data via JDBC. | `VARCHAR`, `NUMERIC`, `TIMESTAMP`, `BINARY`, `JSON` depending on mapping and driver. |
| `BasicType<T>` | Combines Java semantics with JDBC mapping for a basic value. | A `String`–`VARCHAR` or `BigDecimal`–`NUMERIC` mapping. |
| `BasicValueConverter` / `AttributeConverter` | Converts between the **domain type** and the **intermediate relational Java type**. | `EmailAddress` ⇄ `String`; enum ⇄ business code. |
| `MutabilityPlan<T>` | Tells Hibernate how to copy, snapshot, and handle mutable values. | `String` is immutable; mutable objects may need deep copying to detect dirty changes. |
| `TypeConfiguration` and registries | Organizes lookup/registration of descriptors and types. | `JavaTypeRegistry`, `JdbcTypeRegistry`, `BasicTypeRegistry`. |

This is a conceptual model; it does not mean every attribute must manually declare all six components. For most standard types, Hibernate provides built-in descriptors and infers mappings from the Java type, annotations, JDBC type indicators, and dialect capabilities.

### 4.1. Value Write and Read Flow

```text
WRITE:
Domain value (Java)
    → [converter if any] → relational Java value
    → JavaType/JdbcType cooperate to bind
    → PreparedStatement parameter → database

READ:
database → ResultSet
    → JdbcType/JavaType cooperate to extract
    → relational Java value → [converter if any]
    → Domain value (Java)
```

For example, with `BigDecimal total = new BigDecimal("125000.50")`: Hibernate recognizes the Java value as a decimal number, maps it to an appropriate JDBC type, invokes the binder to assign the value to the SQL `?` placeholder, and uses the corresponding extractor when reloading the entity. `@Column(precision = 19, scale = 2)` expresses column size/precision; it does not replace JDBC binding.

### 4.2. Why Does Mutability Matter for Dirty Checking?

Hibernate usually compares the recorded state against current state to decide whether an `UPDATE` is needed. For immutable types like `String`, references can be retained when snapshotting. For a mutable type (byte array, object containing a directly mutable list, etc.), an incorrect snapshot can cause Hibernate to miss changes or generate unnecessary updates. When building custom types, **equality semantics and `MutabilityPlan` must match the nature of the type**.

Do not assume that overriding `equals()` on an entity alone solves dirty checking for every basic attribute: property change detection relies on mappings/types and related runtime optimizations.

### 4.3. Basic Attributes Differ from Associations and Composite Values

- **Basic attribute:** a value with a basic mapping, such as `String`, `BigDecimal`, `Instant`, enum, or a custom value type. Usually mapped to a single column, though some specialized mechanisms/types can be more complex.
- **Embeddable:** a component (`@Embeddable`) that can contain multiple attributes/columns; its mapping is a composite model and cannot be treated as a single ordinary `BasicType`.
- **Association:** `@ManyToOne`, `@OneToMany`, etc. map relationships between entities and carry foreign-key, cardinality, and fetching metadata. It is not equivalent to an `AttributeConverter` serializing an entire entity into `VARCHAR`.

Understanding this division helps pick the right extension tool: changing how a **value** is represented usually calls for a converter/type; changing a **relationship model** requires revisiting entities, embeddables, and association annotations.

## 5. Choosing Type Mapping Tools: Enums, Converters, `@JdbcTypeCode`

### 5.1. Enum: Choose Storage Semantics First

```java
@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false)
OrderStatus status;
```

`EnumType.STRING` stores constant names (`"NEW"`, `"PAID"`, etc.), making data less dependent on enum declaration order. `EnumType.ORDINAL` stores ordinals and can corrupt data meaning when constants are inserted or reordered. In Hibernate 6, a dialect may choose a DBMS native enum type instead of `VARCHAR`; **`STRING` semantics do not guarantee a single physical DDL type**.

If the database uses business codes such as `N`, `P`, `C`, an `AttributeConverter<OrderStatus, String>` can control the transformation; do not combine `@Enumerated` with a converter on the same mapping when the two descriptions conflict.

### 5.2. `AttributeConverter`: Mapping a Value Object to a Basic Column

Suppose the domain needs an `EmailAddress` type so arbitrary strings are not passed around business logic:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Convert;
import jakarta.persistence.Converter;
import jakarta.persistence.Column;

record EmailAddress(String value) {
    EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
    }
}

@Converter
class EmailAddressConverter implements AttributeConverter<EmailAddress, String> {
    @Override
    public String convertToDatabaseColumn(EmailAddress attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public EmailAddress convertToEntityAttribute(String dbData) {
        return dbData == null ? null : new EmailAddress(dbData);
    }
}

// Inside an @Entity:
@Convert(converter = EmailAddressConverter.class)
@Column(name = "contact_email", length = 254)
private EmailAddress contactEmail;
```

Architecturally: `EmailAddress` is the **domain Java type**, the converter translates it to the **relational Java type `String`**, and Hibernate uses the corresponding JDBC mapping to place the string into the column. The converter does not create the column itself, choose SQL pagination syntax, or control all DBMS capabilities. `autoApply = true` is only appropriate when you truly want the converter applied to every compatible attribute across the persistence unit. Do not rely on a JPA converter for positions like `@Id`, `@Version`, or relationships without verifying API/version rules.

> The example above only checks for non-blank strings to clarify the conversion flow; if a product needs email validation rules, those rules must be designed separately. Also consider column limits, data normalization, and backward compatibility before changing a converter on a live system.

### 5.3. `@JdbcTypeCode`: Hinting a Specific JDBC Representation

Hibernate provides `@JdbcTypeCode` to select an SQL/JDBC type code for an attribute when default inference is insufficient:

```java
import java.util.Map;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

// Inside an @Entity:
@JdbcTypeCode(SqlTypes.JSON)
@Column(name = "preferences")
private Map<String, String> preferences;
```

Here `SqlTypes.JSON` expresses the intent to use Hibernate's JSON mapping. Hibernate needs a compatible **JSON format mapper** on the classpath/configuration (such as Jackson or JSON-B as supported by the Hibernate setup), the dialect must support the corresponding storage approach, and the database must have a suitable type/handling mechanism. PostgreSQL can use `jsonb` in appropriate setups; another DBMS may select a different type name or strategy. Do not assume this annotation makes every database support JSON identically.

If you add `@Column(columnDefinition = "jsonb")`, you have hardcoded part of the DDL specifically for PostgreSQL. Use `columnDefinition` only when vendor-specific features are genuinely needed and you accept the migration/multi-DBMS testing cost.

### 5.4. When Must You Register a Custom Hibernate Type?

`AttributeConverter` fits when the problem is simply converting between a domain type and a Java type already supported by JDBC mapping. If you need deeper control over JDBC bind/extract behavior, comparison/mutability semantics, or a specialized SQL type code, you can implement/register `JavaType`, `JdbcType`, `BasicType`, or use type-registration annotations matching your Hibernate version.

Decide in order: **built-in types → standard annotations/JPA converter → Hibernate-specific annotations → custom descriptors**. Custom types intervene deeply in the persistence layer, so you must account for both read and write directions, `null` handling, dirty checking, schema, and compatibility with the active JDBC driver.

## 6. What Does `Dialect` Do and Not Do?

`org.hibernate.dialect.Dialect` describes the SQL capabilities and conventions of a DBMS family and related versions. Hibernate consults it during startup, query planning, SQL generation, and certain schema operations.

| Need | How `Dialect` influences it | Points to remember |
| --- | --- | --- |
| **DDL type names** | Helps map SQL type codes + size/precision/scale to appropriate column definitions. | The same `BigDecimal` may produce different SQL type declarations across DBMSs. |
| **Pagination** | Expresses limit/offset/fetch according to database syntax and capabilities. | HQL/Criteria can stay the same even when emitted SQL differs. |
| **Generated keys** | Shapes support for identity, sequences, and retrieving generated values. | `GenerationType.IDENTITY` and `SEQUENCE` have different behavioral costs; do not swap arbitrarily. |
| **SQL functions and expressions** | Registers and renders functions, operators, casts, and data transformations. | Not all functions share the same name or semantics across every database. |
| **Locking and DML operations** | Supports locking syntax, `RETURNING` capability, and DBMS-specific insert/update/delete traits. | Not every lock level or feature is supported by every dialect. |
| **Schema management** | Participates in rendering `CREATE`, `ALTER`, constraints, and specific structures. | Schema export does not replace a controlled migration workflow. |

An example of pagination intent written in JPA:

```java
List<PurchaseOrder> page = entityManager
        .createQuery("select p from PurchaseOrder p order by p.id", PurchaseOrder.class)
        .setFirstResult(20)
        .setMaxResults(10)
        .getResultList();
```

The application asks to skip 20 results and take the next 10; the dialect determines the exact SQL syntax suitable for the DBMS. Forms like `LIMIT ... OFFSET ...` or `OFFSET ... FETCH ...` are only **illustrative syntax families**: Hibernate may rewrite the query, order parameters, or use another strategy depending on dialect/version. A stable `ORDER BY` is needed so pagination yields predictable results as data changes.

### 6.1. How Does Hibernate Select a `Dialect`?

In a typical setup, Hibernate can **automatically detect the dialect from JDBC metadata** supplied by the driver/database. Thus it is not always necessary to set `hibernate.dialect` when the database connection works and the Hibernate version supports that DBMS.

When the startup environment does not allow reading JDBC metadata, or for special configuration needs, it can be specified explicitly, for example:

```properties
# Configuration example only when overriding auto-detection is truly needed:
hibernate.dialect=org.hibernate.dialect.PostgreSQLDialect
```

Recent Hibernate versions may log a warning if a dialect is declared explicitly when Hibernate can detect it automatically. Dialect classes and supported DBMS versions change across release lines; choose based on your **active Hibernate ORM + actual DBMS version**, rather than copying class names from old Hibernate 5 tutorials. Declaring `Dialect` **does not configure the JDBC URL, driver, credentials, or create the database**.

### 6.2. Boundaries with the JDBC Driver and DBMS

- **JDBC driver** handles actual communication with the database, providing `Connection`, `PreparedStatement`, `ResultSet`, and metadata; the driver may have its own behavior when handling native types.
- **Dialect** helps Hibernate generate SQL, DDL, and choose DBMS-compatible features.
- **Type descriptors** determine how values travel from Java to JDBC and back.
- **Mapping metadata** determines which attributes/relationships are stored and where they are stored.

For instance, PostgreSQL supporting `jsonb` does not automatically turn every Java object into JSON; type mapping and a compatible JSON serializer are still required. Conversely, having a converter that serializes an object to a JSON string does not automatically turn a `VARCHAR` SQL column into a `jsonb` column.

## 7. One Execution Pass: From Metadata to SQL

Consider saving a new `PurchaseOrder`:

```java
entityManager.getTransaction().begin();
entityManager.persist(order);
entityManager.getTransaction().commit();
```

Conceptual flow:

1. `Session`/`EntityManager` receives the entity and places it into the persistence context. Hibernate relies on the runtime mapping model to know the entity name, identifier generator, table, and attributes to write.
2. Mapping specifies columns `order_code`, `status`, `total_amount`, `customer_id`, `version`, `createdAt` and their nullable/insertable settings. The `customer` association contributes the foreign-key value instead of serializing the whole object.
3. The type system converts and binds each basic value: `String` for order code; enum per declared strategy; `BigDecimal` for amount; `Instant` per temporal mapping; and converter if the property uses one.
4. `Dialect` influences statement syntax, generated keys, and allowed SQL features; the driver executes the `PreparedStatement`.
5. When reloading, Hibernate uses mapping to read the right columns, type descriptors to extract/convert, and entity loading to assemble the corresponding objects/associations.

An illustrative `INSERT` statement (without guaranteeing exact SQL, column order, or the moment Hibernate emits it):

```sql
insert into purchase_orders
    (order_code, status, total_amount, customer_id, version, createdAt)
values (?, ?, ?, ?, ?, ?);
```

With `GenerationType.IDENTITY`, Hibernate may have to execute `INSERT` in a way that retrieves the database-generated key rather than pre-fetching a value from a sequence; this difference affects batching and when the identifier becomes available. Choosing identity vs. sequence must be based on mapping requirements and database capabilities.

### 7.1. Changing Databases: What Stays Portable, What Must Be Reviewed?

| Part | Degree of portability | What to review when switching DBMS |
| --- | --- | --- |
| Domain model and standard JPA relationships | Usually preserved. | Identifier strategies, native queries, keys, and specific constraints. |
| `@Column`, `@ManyToOne`, `@Version` annotations | Mostly preserved. | Physical names, reserved words, precision/scale, actual column lengths. |
| `AttributeConverter<X, String>` | Usually preserved when target JDBC type is supported. | Historical data, collation, encoding, constraints, and comparison behavior. |
| `@JdbcTypeCode(SqlTypes.JSON)` | Depends on dialect/driver/serializer. | Native JSON types, JSON querying, schema migrations. |
| SQL/HQL and schema | HQL/Criteria are usually more portable than native SQL. | Vendor-specific functions, native SQL, DDL, locking, pagination, migrations. |

**Having a `Dialect` does not guarantee absolute portability.** Shared behavior can only be trusted after verifying mappings, real data, schema, drivers, and active queries on the target DBMS.

## 8. Common Mistakes and How to Diagnose Them

| Symptom | Question to ask first | Inspection direction |
| --- | --- | --- |
| `MappingException`, `AnnotationException` at boot | Do entity names, `@Id`, relationships, and columns conflict? | Inspect mapping sources and boot stack trace; confirm associations target valid entities. |
| Table/column names in SQL do not match schema | Which implicit/physical naming strategy is running? | Compare annotations, naming strategy, actual SQL, and migrations. |
| Not getting the expected JDBC type | What Java type was inferred; are converter/`@JdbcTypeCode` applied? | Check property type, converter, custom type registration, and driver/dialect support. |
| JSON serialize/deserialize errors | Are JSON format mapper and bidirectional data structures compatible? | Inspect JSON library, column type, legacy data, and converter behavior. |
| SQL syntax errors when switching DBMS | Was the dialect detected accurately for the DBMS/version? Any vendor-specific native SQL? | Check database metadata, dialect config, SQL, and DBMS capabilities. |
| DDL diverges from real schema | Which Hibernate create/update/validate mode is active? | Compare actual migrations against mapping metadata and scope of schema validation. |
| Mutating a mutable object yields no `UPDATE` | Does the type have proper equality/mutability semantics? | Inspect snapshots, converter/custom type, and object mutation methods. |

During development, logging helps inspect statements and parameter types. In Hibernate 6, `org.hibernate.SQL` is commonly configured to view SQL and `org.hibernate.orm.jdbc.bind` at `TRACE` level to inspect bind parameters (logger names and detail levels may differ across versions/logging setups). Avoid enabling parameter value tracing in environments containing confidential or personal data, as logs can expose column contents.

### 8.1. Using Schema Generation for Its Intended Purpose

Options such as `hibernate.hbm2ddl.auto=validate`, `create`, `create-drop`, and `update` control certain Hibernate schema tasks; they **are not** a full versioned migration mechanism. `validate` only checks aspects Hibernate supports and does not prove all constraints, indexes, defaults, or data migrations are correct. For real deployed systems, manage schema changes with a versioned migration tool (e.g., Flyway/Liquibase), and then use mapping/schema validation as an appropriate additional check.

## 9. Design Rules When Extending the Mapping System

1. **Domain model first, storage constraints second:** identify what is an entity, what is an embeddable, and what is a value object; do not pick a custom JDBC type to replace a genuine relationship.
2. **Prefer standard mappings:** use JPA annotations and built-in basic types whenever they meet the need. Add Hibernate-specific annotations only when specific features are required.
3. **Define data that can evolve:** ordinal-stored enums, converters changing stored codes, or vendor-locked `columnDefinition` can cause pain with existing data. Plan migrations when changing them.
4. **Ensure converter symmetry:** both conversion directions must preserve value meaning, including `null`, time zones, precision, encoding, and mutability.
5. **Let the dialect decide what it knows:** avoid manually assembling vendor-specific SQL/DDL when Hibernate already provides a suitable abstraction; still verify required features against the real DBMS.
6. **Do not confuse boot metadata with the live schema:** changing annotations in code does not automatically alter deployed tables; modifying tables outside Hibernate does not automatically update an already-started `SessionFactory`.
7. **Keep mappings stable over the factory lifecycle:** changing entity structure, type registrations, or dialect normally requires restarting `SessionFactory` with matching configuration and schema.

## 10. Scenarios to Reason Through

**Scenario A — Storing order status:** you want to add `REFUNDED` to `OrderStatus`. With `EnumType.STRING`, older rows still hold previous status names; with `ORDINAL`, inserting/reordering constants can alter the meaning of existing numbers. Check whether the database has a native enum or check constraint requiring migration before introducing the new status into the application.

**Scenario B — Migrating from PostgreSQL to another DBMS:** an entity uses `@JdbcTypeCode(SqlTypes.JSON)` and a native query uses PostgreSQL JSON operators. `Dialect` may handle Hibernate-generated SQL parts, but the native query and JSON representation still require review. Evaluate mapping sources, type system, custom SQL, and schema migrations separately.

**Scenario C — Creating a `Money` value object:** if `Money` wraps a single `BigDecimal` with domain rules stored in one numeric column, a converter may suffice. If `Money` consists of **amount + currency** in two columns, `@Embeddable` is the more natural choice. Only consider a custom `JavaType`/`JdbcType` when you need a dedicated JDBC type and specialized binding.

All three scenarios illustrate one principle: **metadata defines storage structure, the type system defines value semantics and conversion, and the dialect adapts SQL to the database**. Separating responsibilities clearly helps extend Hibernate deliberately, diagnose errors faster, and limit lock-in to a single database management system.
