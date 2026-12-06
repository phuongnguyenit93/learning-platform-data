# Distinguishing DDL Generation Metadata from Runtime Data Validation

When mapping entities with Hibernate ORM, many annotations look as if they "validate data": `@Column(nullable = false)`, `@Column(length = 100)`, `@UniqueConstraint`, `@NotNull`, `@Size`, `@Check`. However, **declaring column characteristics**, **generating database structure**, and **validating values at runtime** are distinct responsibilities.

Confusing these layers easily causes silent bugs: data still gets persisted even though the Java object violates business constraints; validation reports success yet `INSERT` fails on a duplicate key; the app boots with `ddl-auto=validate` while invalid data still exists; or someone edits an annotation and assumes the production database structure updated automatically.

This lesson places metadata within Hibernate's overall architecture and distinguishes four places where rules can be applied:

1. **ORM mapping metadata:** describes entities, attributes, columns, tables, data types, keys, and associations; serves as Hibernate's information source to construct SQL, manage objects, and *optionally* generate DDL.
2. **Schema generation/management:** reads mapping metadata and creates, updates, or validates database structure per configuration. The output is **DDL** such as `CREATE TABLE`, `ALTER TABLE`, `UNIQUE`, and `FOREIGN KEY`.
3. **Pre-write checks in the application:** Jakarta Bean Validation (when integrated), business rules, and certain internal Hibernate checks during `persist`/`flush`. These validate **Java values**.
4. **DBMS-enforced constraints:** upon receiving SQL `INSERT`/`UPDATE`/`DELETE`, the database checks `NOT NULL`, `UNIQUE`, `CHECK`, `FOREIGN KEY`, and other rules **actually present** in the schema.

The most important point: **an annotation can supply metadata to one or more layers, yet that does not mean the annotation guarantees every check at every moment.**

## 1. Four Layers in the Same Data Path

```mermaid
flowchart TD
    SRC["Java Entity + annotations\nXML mapping / Metadata contributors"] --> META["Hibernate mapping metadata"]
    META --> SQL["Runtime ORM\nMapping attributes → SQL & JDBC"]
    META --> DDL["Optional schema tooling\nGenerate / update / validate"]
    DDL --> SCHEMA["Database schema\nTables, columns, constraints, indexes"]
    INPUT["Input data"] --> BV["Application / Jakarta Bean Validation\nif invoked and configured"]
    BV --> ENTITY["Entity / Persistence Context"]
    ENTITY --> ORM["Hibernate flush & internal checks"]
    ORM --> SQL
    SQL --> DB["Database executes INSERT / UPDATE"]
    SCHEMA --> DB
    DB --> PASS["Commit or constraint error"]
```

In this diagram:

- The **metadata → DDL** flow usually runs at bootstrap/deployment or via migration tooling. It mainly determines **what structure the schema will have**.
- The **entity → validation → SQL → database** flow runs while the application processes data. It determines **whether a specific value is accepted**.
- Hibernate still requires mapping metadata to operate at runtime **even when DDL generation is completely disabled**.
- The database enforces constraints **actually present in the database**, rather than simply following annotations in source code.

Basic example:

```java
@Column(nullable = false, length = 80)
private String displayName;
```

This declaration describes a non-nullable column and length when Hibernate creates the schema. If the database already has `VARCHAR(255) NULL`, adding the annotation **does not alter the column** when schema generation is off. And `length = 80` **is not equivalent** to Hibernate always proactively checking `displayName.length() <= 80` before every `INSERT`.

## 2. What Is Mapping Metadata in Hibernate?

**Metadata** is the model Hibernate builds when initializing `SessionFactory` from Jakarta Persistence annotations, Hibernate-specific annotations, XML mappings, and other contributors. Metadata bridges the Java world and the relational world.

Example:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    @Column(name = "email", nullable = false, length = 180, unique = true)
    private String email;

    protected Customer() {}

    // Constructors, getters, and setters appropriate for the application.
}
```

Hibernate reads:

| Metadata | What does Hibernate understand? |
|---|---|
| `@Entity` | `Customer` is a managed entity |
| `@Table(name = "customers")` | Entity maps to the `customers` table |
| `@Id` | Identifier attribute |
| `@GeneratedValue` | ID generation strategy |
| `@Column(name = "display_name")` | Java attribute maps to column `display_name` |
| `nullable = false` | Column declared non-NULL during schema creation; may also participate in internal nullability checks |
| `length = 120` | Suggested character column length during schema generation |
| `unique = true` | Requests uniqueness for the column when Hibernate manages schema |

**Metadata does not serve DDL alone.** It also tells Hibernate how to translate `Customer.displayName` into column `display_name` in SQL, retrieve IDs, perform dirty checking, and reconstruct objects from `ResultSet`.

Setting `hibernate.hbm2ddl.auto=none` does not make Hibernate lose mappings. It only disables automatic schema management via that property.

### Metadata Is Used Across Multiple Phases

```text
Startup phase:
  Scan/mapping classes → Metadata → SessionFactory
                               └── May run schema tooling

Request phase:
  Entity changes → Persistence context → SQL generated using metadata
                                      → JDBC → Database
```

Therefore, **metadata declaration** must be distinguished from **Hibernate startup side effects** and **runtime behavior**.

## 3. What Is DDL and When Does Hibernate Generate DDL?

**DDL — Data Definition Language** — consists of schema definition commands, for example:

```sql
create table customers (
    id bigint generated by default as identity,
    display_name varchar(120) not null,
    email varchar(180) not null,
    primary key (id),
    unique (email)
);
```

This is **illustrative** SQL, not verbatim output guaranteed from Hibernate. Identity syntax, data types, constraint names, and statement order depend on dialect, Hibernate version, and mapping.

**DML — Data Manipulation Language** consists of data manipulation statements such as:

```sql
insert into customers (display_name, email)
values ('Mai', 'mai@example.com');

update customers
set display_name = 'Mai Anh'
where id = 10;
```

DDL defines **database rules**; DML puts **actual data** into the database. DDL can create constraints, yet those constraints are evaluated on data when corresponding DML executes.

### Schema Management Configuration

In native Hibernate, a familiar setting is:

```properties
hibernate.hbm2ddl.auto=validate
```

In Spring Boot, the corresponding property is usually configured via:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

Common modes:

| Mode | General meaning | Notes |
|---|---|---|
| `none` | Does not ask Hibernate to manage schema automatically | Mappings still operate at runtime |
| `validate` | Checks schema compatibility against mappings at startup | **Does not validate row data** and does not replace a migration system |
| `update` | Attempts partial schema updates to match mappings | Not a safe, complete migration mechanism for production |
| `create` | Recreates Hibernate-managed schema per configuration | Risks losing existing data |
| `create-drop` | Creates schema and drops it when infrastructure closes per lifecycle | Suits controlled experiments/tests |

Hibernate/JPA also provides other schema generation settings, such as `jakarta.persistence.schema-generation.*` properties to generate schemas into databases or scripts. **Exact effects depend on version and environment**, so choose the right contract for your application.

In production, common practice uses versioned migrations like Flyway/Liquibase for controlled schema changes, while Hibernate uses mappings for queries and optionally enables `validate` at startup to catch certain structural mismatches.

### `validate` in `ddl-auto=validate` Is Not Bean Validation

The word "validate" here is easily misunderstood:

- **Schema validation:** Hibernate checks the database schema against mapping metadata for supported traits such as tables, columns, and types. This is a **structural** check at startup.
- **Bean Validation:** validates **object values** such as blank names, negative numbers, or malformed emails.
- **Database constraint validation:** the DBMS checks **row values** against actual constraints when executing SQL.

`ddl-auto=validate` does not mean "every row in the database satisfies `@NotNull`, `@Size`, or all business rules." Nor does it guarantee detecting every discrepancy in indexes, unique constraints, foreign keys, defaults, check constraints, or equivalent expressions across all dialects.

## 4. Complete Example: DDL Metadata and Validation on the Same Entity

Consider a customer entity with email, display name, credit limit, and region:

```java
import jakarta.persistence.*;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_email",
        columnNames = "email"
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank
    @Size(min = 2, max = 120)
    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    @NotBlank
    @Email
    @Size(max = 180)
    @Column(name = "email", nullable = false, length = 180)
    private String email;

    @NotNull
    @DecimalMin("0.00")
    @Digits(integer = 12, fraction = 2)
    @Column(name = "credit_limit", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal creditLimit;

    @NotNull
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "region_id", nullable = false,
                foreignKey = @ForeignKey(name = "fk_customer_region"))
    private Region region;

    protected Customer() {}

    // Business constructors, getters/setters omitted.
}

@Entity
@Table(name = "regions")
class Region {
    @Id
    private Long id;

    @Column(nullable = false, length = 100)
    private String name;

    protected Region() {}
}
```

In this example, the two annotation families serve different roles:

**Jakarta Persistence/Hibernate mapping:**

- `@Table`, `@Column`, `@JoinColumn`, `@ManyToOne`, `@ForeignKey`, and `@UniqueConstraint` describe relational mappings and schema traits.
- Hibernate can use them to generate `VARCHAR(120)`, `VARCHAR(180)`, `DECIMAL(14,2)` columns, foreign keys, unique constraints, etc., when tasked with schema creation.
- At runtime, mappings also guide SQL generation and type binding.

**Jakarta Bean Validation:**

- `@NotBlank`: string must be non-null and contain at least one non-whitespace character.
- `@Size(min = 2, max = 120)`: constrains Java string length; `@Size` alone does not enforce non-null.
- `@Email`: validates email format per validator provider and annotation contract; does not verify mailbox existence.
- `@NotNull`: rejects Java `null`.
- `@DecimalMin("0.00")`: credit limit cannot be less than 0.
- `@Digits(integer = 12, fraction = 2)`: validates integer and fractional digit counts of the Java value.
- They take effect when Bean Validation is **executed**: e.g., calling `Validator.validate(...)`, web-boundary validation, or Hibernate integrating Bean Validation into the entity lifecycle.

### Illustrative DDL for the Mapping Above

For a PostgreSQL-like schema, one can picture:

```sql
create table regions (
    id bigint primary key,
    name varchar(100) not null
);

create table customers (
    id bigint generated by default as identity primary key,
    display_name varchar(120) not null,
    email varchar(180) not null,
    credit_limit numeric(14,2) not null,
    region_id bigint not null,

    constraint uk_customer_email unique (email),
    constraint fk_customer_region
        foreign key (region_id) references regions(id)
);
```

This is **reference DDL only**. Depending on Hibernate Validator integration and schema generation configuration, certain Bean Validation constraints can contribute extra metadata to schema generation. Even so, **never rely on that propagation as a portable guarantee across all providers/dialects/versions**. When a rule is mandatory in the database, declare constraints and migrations explicitly.

Particularly notable: the DDL above does **not** include `CHECK (credit_limit >= 0)` or a rule rejecting malformed emails simply because Java has `@DecimalMin` and `@Email`. The database will accept negative numbers without an appropriate `CHECK` if the application layer does not reject them, unless the DBMS/schema enforces other rules.

## 5. How Does `@Column(nullable = false)` Differ from `@NotNull`?

This is the most easily confused pair.

```java
@Column(nullable = false)
private String code;
```

`nullable = false` is a **mapping hint** stating the column is non-nullable. In schema generation mode, Hibernate typically emits `NOT NULL`. At flush time, Hibernate also has an internal nullability check based on certain mapping metadata, so **do not claim it never checks in Java**. Still, that is not Jakarta Bean Validation: the exception type, timing, and check scope differ, and behavior can depend on configuration.

```java
@NotNull
private String code;
```

`@NotNull` is a **Bean Validation constraint**. When Bean Validation runs, it detects Java `null` before SQL is even needed. It does not check `""` or whitespace-only strings. Some Hibernate Validator integrations can propagate `@NotNull` into DDL generation, yet **do not take that for granted in every system**.

Therefore, when you need both schema semantics and early Java-layer validation feedback, both can be declared:

```java
@NotNull
@Column(nullable = false)
private String code;
```

This is slightly repetitive intentionally: one constraint serves the validation API, and one describes schema/mapping. At the database layer, an actual `NOT NULL` constraint remains the final protection for writes from all clients.

### Comparing Common Behaviors

| Scenario | `@Column(nullable = false)` | `@NotNull` |
|---|---|---|
| Hibernate generates DDL | Can emit `NOT NULL` column | Can affect DDL when Bean Validation integrates with DDL, depending on config |
| Calling `Validator.validate(entity)` | Not a Bean Validation constraint | Validated |
| Hibernate auto-checks on flush | May be checked by internal nullability check | May be checked via Bean Validation callbacks |
| Plain JDBC writing to same table | Java mapping unknown to JDBC | Validator does not run automatically |
| DBMS already has `NOT NULL` | DB blocks NULL regardless of client | Independent of `@NotNull` in Java |
| Database schema still allows NULL | Java annotation does not alter schema when DDL is off | Does not alter schema without running schema tooling/migrations |

### Configuration Options Affecting Behavior

Hibernate has an option controlling internal nullability checks, commonly known as `hibernate.check_nullability`. Its default and interaction with Bean Validation can differ by version/integration. Additionally, `jakarta.persistence.validation.mode` configures the persistence provider's Bean Validation integration mode.

Thus, in a given application you may encounter:

- **Jakarta `ConstraintViolationException`**: `null` detected by `@NotNull` in Bean Validation.
- **Hibernate `PropertyValueException`**: Hibernate detects a non-nullable property per mapping metadata.
- **Database constraint error**: `NULL` reaches SQL on a column that actually has `NOT NULL`.

All three error paths can relate to the same bad input yet come from **different mechanisms**. Never predict the exact exception class without knowing the runtime configuration.

## 6. `@Column(length = ...)` vs. `@Size(max = ...)`

```java
@Size(max = 50)
@Column(length = 50)
private String title;
```

- `@Column(length = 50)` describes the character column length for schema generation, typically translated to `VARCHAR(50)` when supported by the dialect.
- `@Size(max = 50)` is a Bean Validation constraint on the length of an applicable object, such as a string. It is evaluated when the validator runs.
- The database can reject strings longer than the column limit when SQL executes; some DBMSs, types, and settings instead truncate, warn, or behave differently. Know the exact DBMS in use.

With only:

```java
@Column(length = 50)
private String title;
```

Java code usually **does not have a complete application rule** for "title too long." If the existing schema has a different column width or the DBMS permits values beyond expectations, the application may not behave as the author assumed.

With only:

```java
@Size(max = 50)
private String title;
```

the validator can reject Java strings over 50 characters, yet a plain JDBC statement, another service, or a bulk query bypassing callbacks can send longer strings to the DB. Only the actual schema's column type/constraints protect every write path.

### An Easily Forgotten Detail: NULL

`@Size(min = 1)` normally considers `null` **valid** per the Bean Validation contract. If a string is required along with a minimum length, combine with `@NotNull` or `@NotBlank` matching the desired semantics.

```java
@NotBlank
@Size(min = 2, max = 50)
@Column(nullable = false, length = 50)
private String title;
```

In this example:

- `@NotBlank` rejects `null`, empty strings, and whitespace-only strings.
- `@Size` checks length; it does not automatically `trim()`.
- `nullable = false` supports schema `NOT NULL`.
- `length = 50` supports schema maximum length.
- For the database to forbid **empty strings** or whitespace-only strings, an appropriate `CHECK` or database mechanism is needed; `NOT NULL` alone is insufficient.

## 7. Precision, Scale, and Numeric Value Validation

For decimal numbers:

```java
@NotNull
@DecimalMin("0.00")
@Digits(integer = 10, fraction = 2)
@Column(nullable = false, precision = 12, scale = 2)
private BigDecimal amount;
```

`precision = 12, scale = 2` serves numeric mapping and generating SQL types like `DECIMAL(12, 2)` or `NUMERIC(12, 2)` depending on dialect. It describes **relational storage shape** and the range allowed by the DBMS.

`@DecimalMin("0.00")` and `@Digits(integer = 10, fraction = 2)` check the **Java value** when Bean Validation executes. A database type with precision/scale does not ensure `amount >= 0`. Conversely, Bean Validation does not change how a database with a mismatched schema stores or rounds numbers.

Examples:

| Value | `@DecimalMin("0.00")` | `@Digits(integer=10,fraction=2)` | `DECIMAL(12,2)` |
|---|---|---|---|
| `123.45` | Passes | Passes | Can be stored |
| `-1.00` | **Fails** | Passes | Can be stored if `CHECK` is missing |
| `12.345` | Passes | **Fails** due to 3 decimal digits | DB may round or error depending on system |
| `null` | May be considered valid by `@DecimalMin` alone | May be considered valid by `@Digits` alone | Blocked by DB if column is `NOT NULL` |

Avoid `double` or `float` for monetary amounts requiring decimal exactness; `BigDecimal` paired with business rules and appropriate database types is generally far clearer.

### Where Should "Number Must Be Non-Negative" Be Enforced?

If the domain strictly forbids negative values, you can use:

```java
@DecimalMin("0.00")
private BigDecimal amount;
```

to produce early validation errors, along with a database constraint:

```sql
alter table invoices
add constraint chk_invoice_amount_nonnegative
check (amount >= 0);
```

In the DB, `CHECK (amount >= 0)` alone may not reject `NULL` because SQL uses three-valued logic; add `NOT NULL` if the value is required.

## 8. Unique Constraints: Why "Validate Beforehand" Is Never Enough

A system-wide unique email address is often mapped as:

```java
@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customers_email",
        columnNames = "email"
    )
)
class Customer {
    // ...
}
```

This metadata instructs Hibernate to create a unique constraint when Hibernate handles schema generation. It **does not mean** a Java validator automatically queries the database before every `persist()` to check whether the email already exists.

Even if a developer adds:

```java
if (customerRepository.existsByEmail(email)) {
    throw new DuplicateEmailException(email);
}
customerRepository.save(customer);
```

a race condition still exists:

```text
Transaction A                  Transaction B
-------------                  -------------
existsByEmail(x) → false
                               existsByEmail(x) → false
INSERT email=x
                               INSERT email=x
COMMIT                         COMMIT?
                               → one transaction may be rejected by DB
```

When the database has a proper unique constraint, it enforces uniqueness across racing transactions. **Pre-checking to return a friendly error message is only supplementary**, never a replacement for a unique constraint.

Note also that `NULL` uniqueness, case sensitivity, collation, whitespace, and index/constraint behavior often depend on the DBMS. For example, whether `"EMAIL@example.com"` and `"email@example.com"` collide cannot be determined from `@UniqueConstraint` alone. Normalize data and design unique indexes/collations to match business rules.

### Composite Unique Constraints

If each store cannot have two products with the same SKU, while two different stores may share an SKU:

```java
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_products_store_sku",
        columnNames = {"store_id", "sku"}
    )
)
```

Uniqueness is required on the **pair** (`store_id`, `sku`), rather than marking `sku` globally unique across the table. The DB schema must have the matching constraint. Hibernate does not turn an object-level validator into protection against concurrent inserts.

## 9. Foreign Keys and Association Mapping

Consider a many-to-one association:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(
    name = "region_id",
    nullable = false,
    foreignKey = @ForeignKey(name = "fk_customer_region")
)
private Region region;
```

Three meanings must be separated:

- **`@ManyToOne`** tells Hibernate this is an association to the `Region` entity. It drives ORM SQL generation, entity loading, and association management.
- **`optional = false`** indicates the association is not optional in the mapping; it can influence checks, joins, or related handling.
- **`@JoinColumn(nullable = false)`** and `@ForeignKey` guide column/foreign-key schema when DDL is generated.

To reject a Java `null` on `region` via Bean Validation, add:

```java
@NotNull
private Region region;
```

**However, `@NotNull` does not verify that `region.id` actually references an existing row in the database.** A database foreign key is the layer protecting referential integrity across all write paths. Hibernate may detect or throw errors for transient associations in certain operations, yet that does not replace DB integrity constraints.

### `@Valid` Is Not JPA Cascade

Example:

```java
@Valid
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private List<OrderLine> lines;
```

- **`@Valid`** is Bean Validation cascading: when validating an order, the validator traverses into each `OrderLine` to check its constraints.
- **`cascade = CascadeType.ALL`** is JPA state-transition cascading: persist/merge/remove/refresh/detach operations propagate to child entities per corresponding rules.
- The two cascade types are **semantically independent**. You may need both, either one, or neither.

For collections, database foreign keys, join tables, and other constraints must be designed properly to protect data when the ORM is bypassed (e.g., direct CSV imports).

## 10. `@Check`, `@ColumnDefault`, and Indexes: Schema-Oriented Metadata Examples

Hibernate provides its own annotations to describe schema traits that are not Bean Validation rules:

```java
import org.hibernate.annotations.Check;
import org.hibernate.annotations.ColumnDefault;

@Entity
@Table(
    name = "inventory_items",
    indexes = @Index(name = "idx_item_status", columnList = "status")
)
@Check(constraints = "quantity >= 0")
class InventoryItem {
    @Id
    private Long id;

    @Column(nullable = false)
    private int quantity;

    @ColumnDefault("'ACTIVE'")
    @Column(length = 20)
    private String status;
}
```

Explanation:

| Metadata | Primary purpose |
|---|---|
| `@Check(constraints = "...")` | Describes a CHECK expression for Hibernate to include in DDL when supported |
| `@ColumnDefault("'ACTIVE'")` | Describes a column default value for DDL |
| `@Index(...)` | Describes an index in the schema |
| `@Column(nullable = false)` | Describes column NULLability |
| `@Column(length = 20)` | Describes character column length |

**None of the annotations in the table above automatically become a `Validator.validate(entity)` call.**

Consequences:

- `@Check` emits a **database CHECK** when schema generation runs; it does not invoke a Java expression checker before every `persist()`.
- `@ColumnDefault` defines a default value **in the database** if DDL applies. When Hibernate explicitly sends `NULL` for the column, DB defaults usually do not apply; DB defaults normally run when the column is **omitted from INSERT** or `DEFAULT` syntax is used. To make DB defaults work with ORM, understand generated-value mechanisms or `@DynamicInsert` and corresponding mappings.
- `@Index` optimizes database lookups in applicable scenarios; ordinary indexes do not validate values. Unique indexes/constraints are a separate case.
- With primitive `int quantity`, the Java object cannot hold `null`, yet can still hold `-3`. A DB check `quantity >= 0` only takes effect if the constraint actually exists.

Example when an explicit runtime rule is needed:

```java
@Min(0)
@Column(nullable = false)
private int quantity;
```

And the database CHECK must be managed via migrations/schema definitions to protect every application writing data.

## 11. Note: Hibernate Validator Can Participate in DDL Generation

The boundary between "schema" annotations and "validation" annotations is not two completely disjoint annotation lists. When **Hibernate Validator** is integrated with Hibernate ORM, some Bean Validation constraints can be translated into hints/constraints for schema generation.

For example, in a supported environment, `@NotNull` can influence a column's `NOT NULL` constraint when Hibernate creates schemas; other constraints can have certain effects depending on version, provider, dialect, and configuration.

There is a related Hibernate Validator setting:

```properties
hibernate.validator.apply_to_ddl=false
```

This property is used in supported Hibernate Validator setups to stop applying Bean Validation constraints to automatic DDL. It is **not** a global switch disabling runtime Bean Validation. In real systems, verify the exact property name and support level for your Hibernate ORM/Validator versions.

**Rule to remember:** If a constraint is an important DB data invariant, manage it explicitly in migrations. Never rely on the provider "inferring" it from validation annotations, especially since production disables Hibernate DDL generation.

### Example of Two Divergent Flows

```java
@NotNull
@Size(max = 64)
@Column(name = "username", length = 64)
private String username;
```

A project using Hibernate Validator + schema generation might produce a schema influenced by validation annotations. Yet in another project, a DBA already created `username VARCHAR(255) NULL` and Hibernate has no authority to alter the schema; `@NotNull` and `@Size` can still execute when the application invokes validation, while the legacy DB can still hold NULLs or strings longer than 64 written by another client.

There is no contradiction here: **mappings, runtime validation, and the actual schema are in different states**.

## 12. Where Does Jakarta Bean Validation Run?

Hibernate ORM is not a Jakarta Bean Validation provider. **Hibernate Validator** is a popular Jakarta Bean Validation implementation. Actual integration requires the API and a provider on the classpath plus proper configuration.

Common execution paths:

1. **Explicit validation:** code obtains a `Validator` and calls `validate(object)`.
2. **Validation at the API boundary:** frameworks such as Spring MVC validate request objects when `@Valid`/`@Validated` are placed properly.
3. **JPA lifecycle validation:** the persistence provider integrates with the Bean Validation provider to validate entities at lifecycle events such as pre-persist/pre-update per configuration.

Do not assume all three paths are always enabled or always check the same set of constraints. They have different boundaries.

### 12.1. Explicit Validation

```java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import jakarta.validation.ConstraintViolation;

import java.util.Set;

try (ValidatorFactory factory =
         Validation.buildDefaultValidatorFactory()) {

    Validator validator = factory.getValidator();
    Set<ConstraintViolation<Customer>> violations =
        validator.validate(customer);

    for (ConstraintViolation<Customer> violation : violations) {
        System.out.println(
            violation.getPropertyPath() + ": " + violation.getMessage()
        );
    }

    if (!violations.isEmpty()) {
        throw new IllegalArgumentException("Invalid customer");
    }
}
```

`validate(customer)` checks declared Java constraints belonging to the default group. It **does not execute `INSERT`**, does not check whether the email is unique in the database, and does not replace transactions.

In real applications, `ValidatorFactory` is typically built once at bootstrap or managed by the framework and reused; never build a new factory per request.

### 12.2. Validation at Web/Controller Layer

With Spring MVC and a DTO:

```java
public record CreateCustomerRequest(
    @NotBlank @Size(max = 120) String displayName,
    @NotBlank @Email String email
) {}

@PostMapping("/customers")
public ResponseEntity<Void> create(
    @Valid @RequestBody CreateCustomerRequest request
) {
    // With proper Spring validation configured,
    // invalid requests can be rejected before entering business logic.
    return ResponseEntity.accepted().build();
}
```

Web imports/classes are omitted to focus on the mechanism. This is **request DTO validation**. It does not create a unique constraint in the DB, nor does it mean entities are validated by the ORM when written from elsewhere.

### 12.3. Validation at JPA Lifecycle

In an application with a properly integrated Bean Validation provider, entity constraints can be evaluated before lifecycle operations such as **pre-persist** and **pre-update**. Exact timing depends on the provider and when the ORM flushes; it does not necessarily happen right when a setter is called.

The integration mode can be configured:

```properties
jakarta.persistence.validation.mode=AUTO
```

Standard values:

| Value | Meaning |
|---|---|
| `AUTO` | Integrates if a suitable validation provider is present per spec conditions |
| `CALLBACK` | Requires callback validation on the corresponding JPA events |
| `NONE` | Disables persistence provider lifecycle validation integration |

Properties `jakarta.persistence.validation.group.pre-persist`, `jakarta.persistence.validation.group.pre-update`, and `jakarta.persistence.validation.group.pre-remove` allow adjusting which validation groups run at those events. Default groups for pre-persist and pre-update are typically `Default`; pre-remove is not validated by default like the other two events.

Setting `jakarta.persistence.validation.mode` to `NONE` does not stop the DB from enforcing `NOT NULL` or `UNIQUE`. Conversely, setting `CALLBACK` does not turn every Java constraint into a SQL constraint.

## 13. Why Can Callback Validation Occur at Flush Time?

Hibernate typically uses **transactional write-behind**: changes to managed entities are recorded in the persistence context, then synchronized into SQL at an appropriate flush point.

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    Customer customer = session.find(Customer.class, 100L);
    customer.setDisplayName(" "); // Assuming a setter exists.

    // At this point, only the in-memory object was modified.
    // There is no guarantee an UPDATE was sent yet.

    session.flush(); // Can trigger Bean Validation before UPDATE.
    tx.commit();
}
```

If `@NotBlank` is integrated into lifecycle validation, errors typically surface when the ORM prepares to write the entity on flush (either explicit flush, pre-query flush, or commit). Do not expect the exception to be thrown immediately inside `customer.setDisplayName(...)`, because ordinary Java setters do not invoke Jakarta Validator automatically.

Also remember: if an object is loaded from the database with **no update**, Hibernate does not automatically re-validate all constraints on the object simply upon reading `SELECT`. Entity validation on pre-update depends on actual update events; calling `Validator.validate(...)` performs an explicit check.

## 14. Where Do Hibernate Nullability Checks Sit?

In addition to Bean Validation, Hibernate performs internal checks on mappings, entity states, and associations. For example, a property declared non-nullable receiving `null` can be caught before SQL is sent, depending on configuration and value type.

The processing path can be viewed conceptually:

```mermaid
flowchart TD
    A["set field / persist / dirty managed entity"] --> B["Flush / entity action"]
    B --> C{"JPA Bean Validation\nintegrated?"}
    C -->|Yes| D["Validate @NotNull, @Size, ... constraints"]
    C -->|No| E["Hibernate mapping checks"]
    D --> E
    E --> F{"Valid to emit SQL?"}
    F -->|No| X["Java / Hibernate exception"]
    F -->|Yes| G["JDBC INSERT / UPDATE"]
    G --> H{"Database constraints"}
    H -->|Violated| Y["DB error wrapped by driver/ORM"]
    H -->|Valid| I["SQL succeeds in transaction"]
```

This diagram illustrates **checking layers**; it does not fix an immutable callback/check ordering across all versions. Some actions occur at different points depending on ID generation, flush mode, and event listener configuration.

Example:

```java
@NotNull
@Column(nullable = false)
private String name;
```

When `name == null`, outcomes can differ by environment:

- `jakarta.validation.ConstraintViolationException` if Bean Validation catches it first.
- `org.hibernate.PropertyValueException` if Hibernate's internal nullability logic catches it.
- A JDBC error from the DB if database `NOT NULL` enforces it after Java-side checks did not block it.
- No error if all relevant check layers are bypassed and the database schema allows NULL — a dangerous configuration drift state.

The key takeaway is that **annotations are not the whole enforcement mechanism**. Inspect runtime configuration and actual DB constraints.

## 15. When Do Database Constraints Check Data?

Constraints in the actual schema such as:

```sql
create table products (
    id bigint primary key,
    sku varchar(50) not null,
    price numeric(12, 2) not null,
    category_id bigint not null,
    constraint uk_products_sku unique (sku),
    constraint chk_products_price check (price >= 0),
    constraint fk_products_category
        foreign key (category_id) references categories(id)
);
```

are applied by the DBMS on relevant data writes. Whether checks occur **immediately when the statement runs or deferred until commit** depends on constraint type, DBMS, and constraint configuration (such as deferrable constraints on supporting engines).

Scenarios:

| Value or action | Real DB constraint | What can happen |
|---|---|---|
| `sku = NULL` | `NOT NULL` | `INSERT/UPDATE` rejected |
| Duplicate `sku` | `UNIQUE` | One transaction may fail to commit |
| `price = -5` | `CHECK (price >= 0)` | Statement or transaction rejected |
| Nonexistent `category_id` | `FOREIGN KEY` | DB rejects invalid reference |
| Insert 90-char SKU | `VARCHAR(50)` | Error/truncation/transformation depending on DBMS, type, and config |

**Database constraints are the only mechanism protecting every write path governed by the DBMS under that schema**: Hibernate, plain JDBC, migration scripts, batch imports, another microservice, or DBA tools. However, if a constraint was never created, was disabled, or differs from the design, Java annotations alone cannot protect those write paths.

### Constraints Do Not Equal User-Friendly Error Messages

Databases typically return SQLSTATE, error codes, and constraint names. Hibernate may wrap JDBC errors in its own exceptions; integration frameworks may translate them into other exception types. Therefore:

- Translate DB errors into stable business error codes at the service/API layer where appropriate.
- Do not rely solely on SQL error message text to infer the cause, because wording changes across DBMSs and drivers.
- If a transaction hits an integrity violation, generally roll back and end that unit of work. Do not reuse a persistence context that just encountered a write failure.

## 16. Two Easily Confused `ConstraintViolationException` Types

Two exceptions share the same simple name across two different packages:

**Bean Validation:**

```java
jakarta.validation.ConstraintViolationException
```

Typically thrown when Java validation detects one or more `ConstraintViolation<?>` instances, exposing property paths and validation messages.

**Hibernate JDBC constraint:**

```java
org.hibernate.exception.ConstraintViolationException
```

This exception relates to SQL/database constraint errors reported over JDBC, often carrying SQL/constraint details when the provider can extract them.

Comparing the two cases:

```text
@NotBlank fails
  → Bean Validation exception
  → SQL may not have been sent yet

DB UNIQUE fails
  → Driver / SQL exception
  → Hibernate JDBC constraint exception or wrapper
  → Transaction must handle rollback
```

In Spring, a database integrity error may also be translated into `org.springframework.dao.DataIntegrityViolationException`; the exact exception reaching the service depends on integration and where the failure occurs. If the write occurs at `commit()`, it may be wrapped further in a transaction exception.

**Key takeaway:** "constraint violation" alone is not enough to tell whether the error came from **object validation** or a **database constraint**. Check the package, causal chain, and SQL to pinpoint the source.

## 17. DDL Metadata Alone Cannot Replace Business Validation

Consider a product with price and publication date:

```java
@Column(nullable = false, precision = 12, scale = 2)
private BigDecimal price;

@Column(nullable = false)
private LocalDate publishedDate;
```

This metadata does not specify:

- Can price be 0?
- Can price be negative?
- Can publication date be in the future?
- Can a product in a locked category be sold?
- Must a discounted price be lower than the original price?

Single-field conditions can be expressed with Bean Validation:

```java
@NotNull
@DecimalMin("0.01")
private BigDecimal price;

@NotNull
@PastOrPresent
private LocalDate publishedDate;
```

Multi-field conditions can use custom class-level constraints or rules in domain services. For example, `discountPrice <= listPrice`, customer credit limits, caller permissions, and approval session states often require reading extra data and coordinating transactions.

For **data invariants that must hold even when bypassing the application**, evaluate whether they can be protected by database `CHECK`, `UNIQUE`, `FOREIGN KEY`, exclusion constraints, triggers, or an appropriate transaction strategy. Not every business rule can be expressed as a simple `CHECK`; rules spanning multiple rows require proper concurrency/isolation mechanisms.

### Validation Is Not Authorization

An input passing `@NotNull` and `@Size` does not mean the user is authorized to modify that data. Access control, tenant isolation, and ownership must be enforced separately. Mapping/validation annotations do not solve security problems on their own.

## 18. Bulk HQL and Native SQL Can Bypass Entity Validation

A particularly important architectural point in Hibernate: not every write goes through **entity state-transition events**.

Bulk update example:

```java
int rows = session.createMutationQuery("""
    update Customer c
    set c.displayName = :name
    where c.id = :id
    """)
    .setParameter("name", " ")
    .setParameter("id", 100L)
    .executeUpdate();
```

This is a bulk HQL update. It translates directly into a SQL update statement, **skipping dirty checking and pre-update Bean Validation per entity unlike modifying managed objects normally**. It can also leave matching entities in the persistence context holding stale state.

If the database only has `display_name VARCHAR(120) NOT NULL`, `" "` is non-null and within length, so the DB may accept it even though `@NotBlank` in Java forbids it.

Similarly, `session.createNativeMutationQuery(...)` or another JDBC client does not automatically run entity Jakarta Bean Validation. Therefore, **critical invariants must also be protected in the database if every write path must comply**.

### Comparing Write Paths

| Write path | Entity-level Bean Validation callback | ORM mapping | DB constraints |
|---|---|---|---|
| Modify managed entity then flush | May run if integrated | Yes | Always apply if constraints exist |
| `persist(entity)` then flush | May run if integrated | Yes | Always apply if constraints exist |
| HQL/JPQL bulk update | Does not validate individual entities via entity callbacks | Uses mapping to translate SQL | Always apply if constraints exist |
| Native SQL via Hibernate | Does not validate Java entities by default | Partial Hibernate/JDBC support only | Always apply if constraints exist |
| Plain JDBC / other services | No | No | Always apply if constraints exist |

"Always apply" assumes the DBMS has not disabled constraints and operations are subject to standard DBMS semantics.

## 19. Validation Groups and Differences Across Business Flows

In Jakarta Bean Validation, **groups** allow checking different constraint sets per use case.

```java
public interface OnCreate {}
public interface OnUpdate {}
```

```java
@NotBlank(groups = OnCreate.class)
private String initialPassword;

@NotNull
private String username;
```

Calling:

```java
validator.validate(entity, OnCreate.class);
```

makes the validator evaluate constraints belonging to `OnCreate`, without automatically including all `Default` constraints unless group inheritance/sequences are designed accordingly.

In the ORM lifecycle, configuring pre-persist/pre-update groups determines which constraints execute. This explains why an annotation can exist yet never throw an error on a given write path: **the constraint might not belong to the active validation group**, or lifecycle validation may be disabled.

For instance, a create-only property should not be blindly enforced on every update; many applications separate `CreateRequest` and `UpdateRequest` DTOs while enforcing core invariants in the domain/database. Validation groups suit complex workflows, yet become confusing if too many ad-hoc group interfaces lack clear contracts.

## 20. Schema Drift: Entities and Databases Can Diverge

Production systems often live long and accumulate many migrations. You might encounter:

```text
Current Java mapping:
    @Column(nullable = false, length = 80)
    private String code;

Production database:
    code VARCHAR(120) NULL

Auto-generated test database:
    code VARCHAR(80) NOT NULL
```

The exact same application can behave differently across environments:

- Tests generating schema from Hibernate reject `NULL` or long strings via the schema.
- Production does not auto-generate schema, so the DB still accepts `NULL` if Java-side checks are bypassed.
- `hibernate.hbm2ddl.auto=validate` can catch certain metadata discrepancies, yet is not a full verifier of every constraint across all dialects.
- An external JDBC script can write invalid data to production unaware of any Java annotations.

To resolve drift, inspect all of:

1. Current mappings and Bean Validation constraints in Java.
2. Migrations actually applied in each environment.
3. Actual DDL in the database catalog (types, nullability, unique, FK, CHECK, indexes).
4. Runtime rules enabled in Hibernate and the validation provider.
5. Legacy data already present before new constraints are introduced.

The fifth point is crucial: many `ALTER TABLE ADD CONSTRAINT` statements fail if existing rows violate them, or require phased rollouts to minimize table locks. Changing a Java annotation alone does not clean legacy data.

## 21. Safe Workflow for Adding a New Constraint

Suppose a new requirement states: `customers.email` is required, must not be blank, and must be unique.

A manageable sequence:

**Step 1 — Define business semantics.**

Is uniqueness case-sensitive? Is whitespace trimmed? Are NULL emails allowed? Can customers share an email? A plain unique constraint alone does not answer all of those questions.

**Step 2 — Add early Java validation.**

```java
@NotBlank
@Email
@Size(max = 180)
@Column(nullable = false, length = 180)
private String email;
```

On API inputs, validate DTOs for immediate user feedback. In services, normalize emails per business rules before writing. Normalization and email validation must align so "the same email" does not appear as two distinct representations.

**Step 3 — Audit existing data.**

Check for NULLs, empty strings, malformed emails, and duplicate emails under the chosen semantics. Plan data remediation before enforcing constraints.

**Step 4 — Create a controlled database migration.**

Illustrative PostgreSQL migration after data is cleaned and verified:

```sql
alter table customers
    alter column email set not null;

alter table customers
    add constraint uk_customers_email unique (email);
```

This does not yet solve case-insensitive uniqueness. If needed, the migration can use a normalized unique expression index supported by PostgreSQL; cross-DBMS portability is a separate consideration.

**Step 5 — Handle concurrency and DB errors.**

Services can check for duplicates to fail fast, yet still must catch integrity violations at flush/commit, roll back transactions, and return consistent error codes. The database unique constraint is the final concurrency guard.

**Step 6 — Synchronize environments.**

Run migrations through the deployment pipeline, verify the actual schema, and enable appropriate Hibernate schema validation to catch basic drift.

This sequence demonstrates that **Java validation and schema migrations are two distinct implementations** of the same requirement.

## 22. Database Rules May Not Appear in Annotations

A database may contain constraints, triggers, stored procedures, generated columns, row-level security, exclusion rules, or specialized policies not fully described in Java entities. For example:

```sql
alter table orders
add constraint chk_orders_total
check (total_amount >= 0);
```

Even if the Java entity lacks `@DecimalMin`, the database still rejects negative numbers when SQL hits this constraint. Applications wanting early feedback can add matching validation, yet **existing DB constraints do not depend on Java validators**.

Conversely, the database can also have default values Java does not automatically know about. For example, a row inserted via JDBC with `created_at default current_timestamp`, while entity `createdAt` needs proper generated-value readback mapping if the application needs it immediately. Schema metadata does not automatically keep Java state synchronized across all insert/update modes.

**You cannot deduce the entire real schema from an entity class alone.** To diagnose issues, inspect the database catalog or migrations.

## 23. Errors Surface at Different Times

Suppose `Customer` has `email = null`, `creditLimit = -10`, and an invalid `region` reference.

```mermaid
sequenceDiagram
    participant C as Controller / Service
    participant V as Bean Validator
    participant H as Hibernate Session
    participant DB as Database
    C->>V: validate DTO / entity (if called)
    alt Java constraint violated
        V-->>C: Validation errors
    else Continue processing
        C->>H: persist(entity)
        C->>H: flush() / commit()
        opt JPA Bean Validation integrated
            H->>V: Validate entity per event/group
            V-->>H: Errors or OK
        end
        opt Hibernate mapping checks
            H->>H: Check related state/nullability
        end
        H->>DB: INSERT / UPDATE via JDBC
        DB->>DB: Enforce real constraints in schema
        DB-->>H: Success or SQL error
        H-->>C: Result or exception
    end
```

When each error is detected can vary:

| Error | Who can detect it? | When? |
|---|---|---|
| Null email | Request validator, Bean Validation callback, Hibernate nullability check, DB `NOT NULL` | Before service, at flush, or when SQL executes |
| Negative credit limit | `@DecimalMin` validator or DB `CHECK` if present | Validation or SQL |
| Duplicate email | Early service check query or DB `UNIQUE` | Pre-write query, SQL, or commit |
| Nonexistent region | ORM mapping/state checks in some cases or DB FK | Before SQL or during DB execution |
| Name too long | `@Size` validator or database type | Validation or write time |
| Order-state-dependent rule | Domain service / custom validator / DB trigger or specialized constraint | Depends on design |

When debugging, first pinpoint **where the error was caught**, then investigate why earlier layers let the data pass. Do not blame every integrity error on "broken Hibernate validation."

## 24. Common Counterexamples

### 24.1. "With `@NotNull`, plain JDBC cannot write NULL."

False. Plain JDBC does not read entity annotations. It is governed strictly by the actual schema. If the DB column remains nullable, another JDBC client can still write NULL.

### 24.2. "With `nullable = false`, I will definitely get a Bean Validation exception."

False. `nullable = false` is not a Bean Validation annotation. Hibernate internal checks or DB constraints may catch it and throw different exceptions; Bean Validation exceptions arise only from a validation provider.

### 24.3. "`@UniqueConstraint` checks for duplicates immediately upon calling `save()`."

False. Unique metadata primarily serves schema DDL; the DB detects duplicates via actual constraints when the write runs or at commit if deferrable. `save()`/`persist()` may only schedule the operation until flush.

### 24.4. "`ddl-auto=validate` validates all existing row values."

False. It checks supported schema compatibility at startup, rather than scanning every row to enforce `@NotBlank`, `@Email`, or all business invariants.

### 24.5. "`@ColumnDefault` sets the Java field when calling `new`."

False. Column defaults are metadata for database DDL. They are not Java field initializers and do not fire on object instantiation. For Java defaults, use initializers/constructors; for DB-generated values, use appropriate readback mappings.

### 24.6. "If Hibernate Validator is integrated, every HQL update is validated."

False. Bulk HQL updates do not trigger entity-level validation callbacks per row like flushing a managed entity.

### 24.7. "With the right annotations, production automatically gets the constraints."

False. When production uses migrations and disables Hibernate DDL, the schema changes only when the corresponding migration runs.

### 24.8. "If Bean Validation passes, `INSERT` is guaranteed to succeed."

False. The DB still enforces unique constraints, foreign keys, checks, locks, concurrent transactions, data types, and other rules; any of them can reject DML.

### 24.9. "If the DB has CHECKs, Java checks aren't needed."

Not necessarily. DB CHECKs are essential for ultimate correctness; Java validation provides early feedback, clear messages, and can prevent unnecessary round trips. Both layers solve different problems.

## 25. Systematic Troubleshooting in a Project

When encountering "annotations are declared, yet bad data still got saved," investigate in order:

**1. Identify the annotation category.**

Are `@Column`/`@UniqueConstraint`/`@Check` schema descriptions? Are `@NotBlank`/`@Size` Bean Validation? Which custom methods enforce business rules?

**2. Identify the write path.**

`persist` on a managed entity? Bulk HQL update? Native SQL? Plain JDBC? Batch import? The write path determines whether Java callbacks have a chance to run.

**3. Identify when the write actually executes.**

An entity can be modified in memory before flushing. Log SQL and JDBC binds if needed to see when statements are emitted.

**4. Identify provider/runtime configuration.**

Is a Bean Validation provider present? What is `jakarta.persistence.validation.mode`? Which validation groups apply? Are custom Hibernate nullability flags set?

**5. Inspect the actual schema.**

Inspect table DDL and system catalog metadata of the running DBMS—constraints, indexes, and column names. Compare against applied migrations, not just Java entities.

**6. Read the exact exception class.**

Distinguish Bean Validation exceptions, Hibernate property value exceptions, JDBC integrity exceptions, and transaction rollback exceptions.

**7. Determine which invariants must be DB-enforced.**

If invalid data can arrive via multiple write paths or concurrent races, design database constraints alongside service-layer error handling.

### Logging Configuration for Observation

In Hibernate ORM 6+, SQL and bind logging typically use:

```properties
# Depending on the application's logging framework:
# org.hibernate.SQL = DEBUG
# org.hibernate.orm.jdbc.bind = TRACE
```

In Spring Boot with standard logging:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Do not leave TRACE bind logging enabled broadly in production because it can expose sensitive data. SQL logs show whether write statements ran; they **do not fully reveal Java Bean Validation activity** without separate validation-layer logs or exceptions.

For the database, inspect constraints and indexes via system catalogs or appropriate admin tools. For schema generation, review migration scripts and Flyway/Liquibase history.

## 26. Comparison Table of Key Annotations

| Declaration | Role in schema generation | Runtime Java-side validation | DB enforcement when real constraint exists |
|---|---|---|---|
| `@Entity` | Marks entity mapping | Not a validation constraint | Not directly |
| `@Table(name = ...)` | Table name | No | Not directly |
| `@Column(nullable = false)` | Suggests `NOT NULL` | May participate in Hibernate internal nullability check | DB `NOT NULL` |
| `@Column(length = 80)` | Suggests `VARCHAR(80)` | Not `@Size` | Depends on column type and DBMS |
| `@Column(precision, scale)` | Numeric type definition | Not `@Digits` | DB enforces type/range/rounding |
| `@Column(unique = true)` | Single-column unique constraint | Does not proactively query duplicates | DB unique |
| `@Table(uniqueConstraints = ...)` | Multi-column unique constraint | Does not proactively query duplicates | DB unique |
| `@JoinColumn(nullable = false)` | Non-null FK column | May participate in ORM nullability logic | DB `NOT NULL` |
| `@ForeignKey` | Configures DDL foreign key | Not an existence validator | DB FK |
| `@Index` | Creates index | No | Not directly, unless unique index |
| Hibernate `@Check` | Suggests DB CHECK | Does not run Java checks | DB CHECK |
| Hibernate `@ColumnDefault` | Suggests DB default | Does not initialize Java field | DB default when conditions apply |
| `@NotNull` | May affect DDL if integrated | Yes, when Bean Validation runs | Not directly unless schema has `NOT NULL` |
| `@NotBlank` | Do not assume matching DB CHECK | Yes, for strings | Not directly |
| `@Size` | May affect DDL depending on provider; do not rely on it | Yes, for applicable types | Not directly |
| `@Email` | Do not assume matching DB constraint | Yes, syntax check per provider | Not directly |
| `@DecimalMin` | May affect DDL depending on provider; do not rely on it | Yes, for applicable numbers | Not directly |
| `@Digits` | May affect DDL metadata depending on provider | Yes, for applicable numbers | Not directly |
| `@Valid` | Not a schema constraint | Cascades validation to related objects | Not directly |

"Not directly" means the Java annotation **does not create a runtime DB check on its own without a schema constraint**. Rows saying "may" refer to configuration/integration-dependent behavior, not a uniform contract across releases.

## 27. Three Scenarios for Self-Verification

### Scenario A — Initializing a Fresh Database for Integration Tests

The application generates schema from metadata:

```properties
spring.jpa.hibernate.ddl-auto=create-drop
```

In an isolated test environment, Hibernate can create tables, columns, and constraints from mappings. Database-level data errors depend on the generated DDL and the test DBMS. Java Bean Validation runs only if a provider and lifecycle/API validation are configured.

**Lesson:** A test schema generated from entities **can differ** from a migration-managed production schema; tests should use a realistic DB environment when verifying compatibility.

### Scenario B — Production Uses Migrations and `validate`

```properties
spring.jpa.hibernate.ddl-auto=validate
```

The application does not add new constraints automatically when a developer adds `@NotBlank`. Enabling Bean Validation can block requests going through the entity lifecycle, yet other JDBC clients remain unaffected. To block all write paths, production needs appropriate database constraints via migrations.

**Lesson:** Startup `validate` is not a "runtime data validator."

### Scenario C — Duplicate Email Error Under Concurrent Load

The application uses `@Email` and `@NotBlank`, and the service even calls `existsByEmail` before saving, yet two requests can still pass the early check. When the DB has a unique constraint, it prevents two duplicate rows from existing. The losing transaction fails at write/commit, requiring rollback and returning an appropriate business error.

**Lesson:** Contended uniqueness rules must be enforced at the database layer; Java validation improves user experience rather than replacing concurrency control.

## 28. Architectural Takeaways Through Three Questions

When looking at an annotation or an error, ask yourself:

**"Is this metadata for Hibernate to build schema or guide mapping?"**

Examples: `@Column(length=120)`, `@JoinColumn`, `@UniqueConstraint`, and `@Index`. These declarations inform Hibernate about the schema and *may* emit DDL.

**"Is this logic checking Java object values when a validator is invoked?"**

Examples: `@NotBlank`, `@Size`, `@Positive`, and custom Bean Validation constraints. Know whether validation runs at the web layer, via manual invocation, or through JPA lifecycle, and which groups are active.

**"Is that constraint actually enforced by the DB across all write paths?"**

Examples: `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` present in the production schema. Inspect migrations, DB catalogs, and DBMS semantics; do not look solely at Java annotations.

A useful division of responsibilities:

```text
Mapping metadata
  → Hibernate understands entities and can emit DDL

Application + Bean Validation
  → Early feedback, object checks, and business rules

Hibernate runtime checks
  → Protects certain mapping/state invariants during entity processing

Database constraints
  → Protects data integrity at final storage
```

**Conclusion:** In Hibernate, DDL generation metadata describes *what shape and constraints the schema should have*; runtime data validation evaluates *whether specific values are valid at the time of an operation*. The two mechanisms can share annotations or influence each other through integration, yet they are not identical. Reliable designs combine accurate mappings, early validation, controlled schema migrations, and database constraints for invariants that must hold across all write paths.
