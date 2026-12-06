# Diagnosing Mapping, Constraint, Data Type, or Missing Reference Errors

## 1. Start from the Symptom and When the Error Occurs

When Hibernate throws an error during a read or write operation, the outermost message usually states only that a persistence operation failed. The actual cause may lie in entity mappings, database schema, JDBC types, relationship constraints, transactions, or pre-existing data.

For instance, `save()` may run with no apparent exception until transaction flush/commit surfaces a `constraint violation`. An association might be assigned an ID without verifying the target record exists, failing only when Hibernate initializes the proxy. Even an entity annotated with `@Entity` might not be managed by the `EntityManagerFactory` backing a repository.

Before changing anything, identify **which stage threw the error**:

| Stage | Common symptoms | Areas to inspect |
|---|---|---|
| Application startup | `Not a managed type`, mapping errors, failed `EntityManagerFactory` creation | Entity scanning, annotations, mapping metadata, dialect |
| Query creation | Unrecognized entity/property, SQL grammar errors | JPQL/HQL, property names, table/column mappings |
| Loading entities | Row not found, type conversion errors, lazy proxy failures | ID, FK, schema, converters, associations |
| Persist/update | Transient references, duplicate keys, not-null, type mismatch | Cascades, identifiers, constraints, JDBC types |
| Flush/commit | Delayed errors, rollback-only transactions | Executed SQL, constraints, optimistic locking |
| Accessing associations | `EntityNotFoundException`, `LazyInitializationException` | Stale FKs, proxies, fetch plans, persistence context |
| Concurrent writes | Optimistic locks, deadlocks, lock timeouts | `@Version`, transaction order, indexes, isolation |

Never start by changing `ddl-auto` to `update`, disabling constraints, or catching exceptions to carry on. First uncover the **exact SQL statement and data conditions** triggering the failure.

## 2. Read the Exception Chain, Not Just the First Log Line

Spring and Hibernate wrap low-level exceptions into higher-level ones:

```text
Service method
  |
  v
Spring Data repository / @Repository
  |
  v
Spring DataAccessException
  |
  v
JPA PersistenceException / Hibernate exception
  |
  v
JDBC SQLException
  |
  +-- SQLState
  +-- vendor error code
  +-- database message
```

Logs might start with:

```text
org.springframework.dao.DataIntegrityViolationException:
could not execute statement
```

Yet the actionable cause sits deeper down:

```text
Caused by: org.hibernate.exception.ConstraintViolationException:
could not execute statement

Caused by: org.postgresql.util.PSQLException:
ERROR: duplicate key value violates unique constraint
```

When investigating, capture:

- The full relevant exception chain and stack trace.
- Constraint/table/column names reported by the database.
- `SQLState` and vendor error code.
- Executed SQL statement with sensitive values redacted.
- Relevant tenant, database/schema, and transaction boundary.
- Hibernate, JDBC driver, and DBMS versions.

`could not execute statement` by itself does not tell you whether the failure was a unique constraint, FK, type mismatch, or lost connection. Follow the chain down to `SQLException` or equivalent provider diagnostics.

## 3. Distinguish Similarly Named Exception Classes

Exception names can be misleading:

| Exception | Source | Meaning |
|---|---|---|
| `org.hibernate.exception.ConstraintViolationException` | Hibernate JDBC exception conversion | Database rejected statement due to a constraint |
| `jakarta.validation.ConstraintViolationException` | Jakarta Bean Validation | Object failed validation constraints like `@NotNull`, `@Size` |
| `jakarta.persistence.PersistenceException` | Jakarta Persistence | General persistence failure |
| `org.springframework.dao.DataIntegrityViolationException` | Spring DAO abstraction | Integrity error translated from persistence/JDBC |
| `org.hibernate.StaleObjectStateException` | Hibernate | State or affected row count no longer matches Hibernate expectations |
| `jakarta.persistence.OptimisticLockException` | JPA | Optimistic lock failure |
| `org.springframework.orm.ObjectOptimisticLockingFailureException` | Spring ORM | Spring translation for optimistic locking failure |

In particular, Bean Validation's `ConstraintViolationException` and Hibernate JDBC's `ConstraintViolationException` are **two completely different classes**. Check the fully qualified class name/import in logs rather than guessing from the short name.

## 4. Use `SQLState` to Classify JDBC Errors

`SQLState` is a standardized SQL/JDBC error classification code, though exact details and vendor codes depend on the DBMS.

| SQLState class | General meaning | Examples |
|---|---|---|
| `08` | Connection exception | Lost connection, connection setup failure |
| `22` | Data exception | Value incompatible with type, exceeded precision/length |
| `23` | Integrity constraint violation | Unique, FK, NOT NULL, CHECK |
| `40` | Transaction rollback | Deadlock, serialization failure |
| `42` | Syntax/access rule | Invalid SQL, missing table/column, permission error |

Common PostgreSQL examples:

| SQLState | Common meaning in PostgreSQL |
|---|---|
| `23502` | Not-null violation |
| `23503` | Foreign-key violation |
| `23505` | Unique violation |
| `23514` | Check constraint violation |
| `22P02` | Invalid text representation |
| `42P01` | Undefined table |
| `42703` | Undefined column |
| `40001` | Serialization failure |
| `40P01` | Deadlock detected |

These specific codes are **PostgreSQL-specific**; never treat them as vendor-neutral. For MySQL, SQL Server, Oracle, or other DBMSs, check the driver's `SQLState`/vendor codes and database documentation.

## 5. `Not a managed type` Error

Symptom:

```text
Not a managed type: class com.example.Product
```

A Spring Data JPA repository or metamodel/`EntityManager` call references a class absent from the current persistence unit.

Check in order:

1. Does the class carry `jakarta.persistence.Entity` from the right namespace?
2. Is the entity's package within entity-scanning scope?
3. Is the repository bound to the right `EntityManagerFactory`?
4. With multiple persistence units, is the entity registered in the right factory?
5. Was `javax.persistence.Entity` accidentally imported in a Jakarta stack?

Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Product {
    @Id
    private Long id;
}
```

If the main application class sits in `com.example.app`, Boot conventions scan subpackages. If the entity resides in `com.example.shared.domain`, you may need:

```java
@SpringBootApplication
@EntityScan(basePackages = {
    "com.example.app.domain",
    "com.example.shared.domain"
})
public class Application {}
```

With multiple datasources, verify `@EnableJpaRepositories` points to the exact `entityManagerFactoryRef` and `transactionManagerRef`. Adding a global `@EntityScan` does not automatically register entities into every custom persistence unit.

## 6. `Unknown entity` or `Association targets an unknown entity`

These errors generally mean Hibernate lacks mapping metadata for the requested entity or the target of an association.

Example:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne
    private Customer customer;
}
```

If `Customer` is not registered in the same persistence unit, Hibernate cannot build a valid association mapping.

Check:

- Is `Customer` a true entity rather than a DTO or value object?
- Is `Customer` inside the entity packages of the right EMF?
- Does `@ManyToOne` reference the right class, or was an identically named class imported from another module?
- Are there multiple persistence units where the two entities live in separate factories?
- Does `@Entity` use the correct namespace/provider?

A standard JPA association cannot automatically reference an entity managed by an independent `EntityManagerFactory`. Across separate databases, store an external ID and compose at the service/read-model layer.

## 7. Entity Missing an Identifier

Every JPA entity requires an identifier mapping:

```java
@Entity
public class Customer {
    @Id
    private Long id;
}
```

Omitting `@Id`/`@EmbeddedId`, or mixing field vs getter placement relative to the access strategy, causes Hibernate to reject the entity as lacking an identifier or fail mapping construction.

Composite key example:

```java
@Embeddable
public class MembershipId implements Serializable {
    private Long userId;
    private Long groupId;

    protected MembershipId() {}

    // equals() and hashCode() based on both components.
}

@Entity
public class Membership {
    @EmbeddedId
    private MembershipId id;
}
```

Composite keys must satisfy JPA rules on ID types, equality, and mapping. Broken `equals()`/`hashCode()` causes confusing collection, persistence-context, or merge behavior even when the schema has a valid primary key.

### 7.1. Field Access vs Property Access

JPA infers access strategy from where mapping annotations like `@Id` are placed, or via `@Access`. Placing `@Id` on a field tells Hibernate to read fields; placing it on a getter selects property access. Mixing annotations unintentionally across fields and getters produces broken mappings.

Keep annotations consistent, or specify `@Access(AccessType.FIELD)`/`PROPERTY` explicitly when required.

## 8. Duplicate Column Mapping Errors

A common mapping error occurs when two writable properties map to the same column:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "customer_id")
    private Long customerId;

    @ManyToOne
    @JoinColumn(name = "customer_id")
    private Customer customer;
}
```

Hibernate reports the column as mapped more than once. Both the scalar property and the association attempt to write to it.

If you need both the scalar ID for reading and the association for navigation, keep only one writable:

```java
@Column(name = "customer_id", insertable = false, updatable = false)
private Long customerId;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

Alternatively, keep only the association and read `customer.getId()`. For derived/composite identifiers, use `@MapsId` rather than competing mappings.

## 9. JPQL/HQL Cannot Resolve Entity or Property

JPQL/HQL uses **Java entity and property names**, not physical table and column names by default.

Entity:

```java
@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "order_status")
    private String status;
}
```

Correct query by entity/property:

```hql
select o
from PurchaseOrder o
where o.status = :status
```

Broken query using physical names `purchase_orders` or `order_status`:

```hql
select o
from purchase_orders o
where o.order_status = :status
```

Only native SQL uses physical table and column names:

```sql
SELECT *
FROM purchase_orders
WHERE order_status = ?;
```

On `Could not resolve attribute`, `UnknownPathException`, or similar errors, inspect entity names, Java properties, embedded paths, inheritance mappings, and query aliases before touching the schema.

## 10. Missing Table or Column Errors

Messages such as:

```text
relation "purchase_orders" does not exist
column "order_status" does not exist
invalid object name 'purchase_orders'
```

can arise from:

- Migrations not run on the database/schema the app connects to.
- Hibernate pointing to the wrong `DataSource` or schema.
- `@Table`/`@Column` out of sync with DDL.
- Physical naming strategy transforming names differently than expected.
- Case sensitivity and quoted identifier mismatches.
- Differing PostgreSQL `search_path` or default schema.
- Database user lacking privileges to see the object.

Do not inspect only the JDBC URL string. Verify the active connection's database, catalog, and schema using the application's actual database user.

### 10.1. Naming Strategy

Java field:

```java
private String orderStatus;
```

may be converted to `order_status` by Spring Boot/Hibernate's default physical naming strategy. If DDL defined `orderStatus`, generated SQL will fail to find the column.

When explicit naming is needed:

```java
@Column(name = "order_status")
private String orderStatus;
```

Never change the global naming strategy to fix one column without checking every entity and migration across the application.

## 11. Inspecting Actual Schema via JDBC Metadata

When suspecting table/column mismatches, inspect JDBC metadata in a debugging session:

```java
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData metadata = connection.getMetaData();

    System.out.println(metadata.getDatabaseProductName());
    System.out.println(metadata.getDatabaseProductVersion());
    System.out.println(metadata.getDriverName());
    System.out.println(metadata.getDriverVersion());

    try (ResultSet columns = metadata.getColumns(
            connection.getCatalog(),
            connection.getSchema(),
            "purchase_orders",
            null)) {
        while (columns.next()) {
            System.out.println(
                columns.getString("COLUMN_NAME") + " : " +
                columns.getString("TYPE_NAME"));
        }
    }
}
```

This is a diagnostic JDBC example; metadata output varies by driver and schema naming rules. Never log connection URLs containing credentials or sensitive data.

Hibernate schema validation catches some mismatches at startup, yet validation does not replace migration reviews or verify native queries and business constraints.

## 12. Incompatible Java Types and SQL Column Types

Example:

```java
@Column(name = "total_amount")
private BigDecimal totalAmount;
```

Schema:

```sql
total_amount INTEGER
```

If business logic requires fractional currency values, this mapping/schema mismatches. On writes, the DBMS may reject, round, or truncate values according to its rules.

Common pairs to audit:

| Java | Common SQL | Watch out for |
|---|---|---|
| `String` | `VARCHAR`, `CHAR`, `TEXT` | Length, collation, Unicode |
| `Long` | `BIGINT` | Range, identity/sequence |
| `Integer` | `INTEGER` | Range overflow |
| `BigDecimal` | `DECIMAL`/`NUMERIC(p,s)` | Precision and scale |
| `Boolean` | `BOOLEAN`, `BIT`, `NUMBER(1)` | DBMS/converter representation |
| `UUID` | `UUID`, `BINARY(16)`, `CHAR(36)` | JDBC type and representation |
| `LocalDate` | `DATE` | No time or timezone |
| `LocalDateTime` | `TIMESTAMP` | Timezone semantics must be explicit |
| `Instant` | Appropriate timestamp type | UTC/DB timezone/precision |
| Enum | `VARCHAR` or ordinal integer | Renaming/reordering enum constants |

Do not fix only the Java field type; inspect migrations, existing rows, and generated SQL.

## 13. Precision/Scale and Numeric Overflow Errors

Example:

```java
@Column(precision = 12, scale = 2)
private BigDecimal amount;
```

Schema:

```sql
amount NUMERIC(12, 2)
```

With precision 12 and scale 2, total digits max out at 12, with 2 fractional digits. Values with too many integer digits will be rejected.

On numeric overflow/truncation:

1. Check the actual bound value.
2. Check precision/scale in both annotations and DDL.
3. Check intermediate calculations for overflow.
4. Check business rounding policies.
5. Migrate schema and validate existing data before widening precision.

Never widen precision arbitrarily without evaluating DB storage, indexes, and business limits.

## 14. Drifted Enum Mappings

Without explicit configuration, enums may default to ordinal storage in some mapping conventions:

```java
enum OrderStatus {
    DRAFT, CONFIRMED, PAID
}
```

Ordinal mapping is brittle: reordering enum constants silently reinterprets historical rows as different statuses.

Prefer:

```java
@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false)
private OrderStatus status;
```

Schema:

```sql
status VARCHAR(32) NOT NULL
```

Even `STRING` must stay compatible with existing DB values. Renaming `CONFIRMED` to `APPROVED` requires a data migration or backward-compatible converter. Never rename an enum constant expecting Hibernate to infer historical values.

## 15. Converters and Custom Data Types

An `AttributeConverter`:

```java
@Converter
public class YesNoConverter
        implements AttributeConverter<Boolean, String> {

    @Override
    public String convertToDatabaseColumn(Boolean value) {
        return Boolean.TRUE.equals(value) ? "Y" : "N";
    }

    @Override
    public Boolean convertToEntityAttribute(String value) {
        if (value == null) {
            return null;
        }
        return switch (value) {
            case "Y" -> true;
            case "N" -> false;
            default -> throw new IllegalArgumentException(
                "Unexpected database value");
        };
    }
}
```

Mapping:

```java
@Convert(converter = YesNoConverter.class)
@Column(name = "enabled", length = 1)
private Boolean enabled;
```

On conversion failures:

- Inspect the actual database value.
- Check the converter's domain type and relational column type.
- Check legacy values, NULLs, and out-of-domain strings.
- Confirm the converter wasn't auto-applied (`autoApply=true`) to an unintended field.
- Coordinate migrations if changing database representation.

Never let a converter silently coerce invalid data into a valid default if that hides data corruption.

## 16. Unknown JDBC Type Errors

Hibernate can fail with:

```text
Could not determine recommended JdbcType for Java type ...
UnknownBasicJavaType ...
Could not resolve JDBC type ...
```

This usually happens when a Java property lacks a portable default relational column mapping in the current context.

Example:

```java
@Entity
public class ImportJob {
    @Id
    private Long id;

    private Map<String, Object> options;
}
```

`Map<String, Object>` has no automatic portable SQL column representation. Options include:

- Modeling explicitly as an `@Embeddable` or child entity.
- An `AttributeConverter` to JSON/text/binary.
- Hibernate's dialect/version-specific JSON mapping support.
- A child table for key/value pairs.

Never slap `@Lob` onto complex types just to bypass startup errors; that turns a mapping issue into unqueryable, hard-to-migrate blobs.

## 17. Date, Time, and Timezone Mismatches

Types:

| Java type | Meaning |
|---|---|
| `LocalDate` | Calendar date without time |
| `LocalTime` | Time of day without date |
| `LocalDateTime` | Local date + time with no offset/zone |
| `OffsetDateTime` | Date + time with UTC offset |
| `Instant` | Exact point on the UTC timeline |

Common failures involve not just JDBC types, but **semantics**: storing `timestamp without time zone` in the DB while the application treats it as a UTC instant.

When investigating:

- Check real DDL: `DATE`, `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, or vendor-specific types.
- Check JDBC driver/version and Hibernate dialect.
- Check `hibernate.jdbc.time_zone` if configured.
- Verify DB, session, and application timezones.
- Check fractional precision (milliseconds vs microseconds).
- Never guess a timezone to convert `LocalDateTime` to UTC.

Test around midnight, DST transitions (where applicable), and varying sub-second precisions when temporal accuracy matters.

## 18. `TransientPropertyValueException`

Example:

```java
PurchaseOrder order = new PurchaseOrder();
Customer customer = new Customer(); // transient, not persisted

order.setCustomer(customer);
entityManager.persist(order);
```

If the association has no cascade persist and `Customer` is unsaved, Hibernate throws:

```text
TransientPropertyValueException:
object references an unsaved transient instance
```

Two distinct intentions exist:

**A. Customer is brand-new and must be created with Order.**

```java
@ManyToOne(cascade = CascadeType.PERSIST)
private Customer customer;
```

or explicitly persist `Customer` before `Order`, if lifecycle permits.

**B. Customer already exists and Order merely references it.**

Load a managed instance:

```java
Customer customer = entityManager.find(
    Customer.class, customerId);

if (customer == null) {
    throw new IllegalArgumentException("Customer not found");
}

order.setCustomer(customer);
```

Do not reflexively add `CascadeType.PERSIST` to every `@ManyToOne`; it can make Hibernate try inserting duplicate records for references that should already exist.

## 19. `detached entity passed to persist` Error

A detached entity was once managed but no longer belongs to the current persistence context.

Example:

```java
Customer detached = loadInAnotherTransaction();
entityManager.persist(detached); // Common misuse.
```

`persist()` is for new instances. Passing an existing/detached identity causes Hibernate to reject it.

Usually, load the managed instance in the current transaction and apply changes:

```java
Customer managed = entityManager.find(
    Customer.class, detached.getId());

if (managed == null) {
    throw new EntityNotFoundException();
}

managed.changeName(detached.getName());
```

`merge()` copies state from a detached object onto a managed instance and returns the managed reference. Never ignore its return value:

```java
Customer managed = entityManager.merge(detached);
```

Never treat `merge()` as a magic wand to "make everything managed" without checking stale fields, association graphs, authorization, and optimistic versions.

## 20. Referencing Non-Existent IDs: `getReference()` vs `find()`

Two APIs with different semantics:

```java
Customer found = entityManager.find(
    Customer.class, customerId);
```

`find()` loads the entity and returns `null` if missing (unless already in the persistence context).

```java
Customer reference = entityManager.getReference(
    Customer.class, customerId);
```

`getReference()` may return an uninitialized proxy without hitting the database immediately. If the row does not exist, errors surface later when the proxy initializes or when the DB validates the foreign key.

### 20.1. When to Use `getReference()`?

When the application already validated the ID and needs only to set an association without reading fields:

```java
Customer customer = em.getReference(
    Customer.class, customerId);
order.setCustomer(customer);
```

this can save one SELECT. Yet if the service needs a clear domain error ("Customer not found") right away, `find()` is easier to reason about.

Even with `getReference()`, database FKs remain the final safeguard on insert/update. Never treat `getReference()` as an existence validator without verifying actual behavior.

## 21. `EntityNotFoundException` or `ObjectNotFoundException`

A proxy can hold an identifier whose row no longer exists in the database.

Causes:

- Missing FK constraints or orphaned legacy data.
- Target row physically deleted via SQL outside Hibernate.
- Wrong schema or tenant database.
- An import/job deleted the target without updating references.
- `getReference()` called with a non-existent ID.
- Caches/proxies holding stale state from external mutations.

Example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
Customer customer = order.getCustomer();

// Error may surface only here:
String name = customer.getName();
```

Verify via SQL on the exact database/schema/user:

```sql
SELECT id
FROM customers
WHERE id = :customerId;
```

Then inspect referencing tables and foreign keys. If the target truly disappeared, decide whether to repair data, create a valid target, or surface a domain error—never swallow the exception and return an empty object.

## 22. Foreign-Key Violation on Writes

An error:

```text
insert or update on table "purchase_orders"
violates foreign key constraint "fk_order_customer"
```

normally means the FK value points to no valid target row in the database.

Example:

```sql
INSERT INTO purchase_orders (id, customer_id)
VALUES (10, 999999);
```

if `customers.id=999999` is absent, the DB rejects it.

Check:

1. Where did the Customer ID originate?
2. Is the request referencing the wrong tenant/database/schema?
3. Was Customer persisted and committed?
4. Are transaction ordering and flush timing right?
5. Do association join columns match the real FK?
6. Does a composite FK include tenant columns while the mapping sends only part of it?

Never disable foreign keys just to let INSERTs pass. Constraints protect relational integrity; fix the data or write flow.

## 23. FKs and Transaction Ordering

Example:

```java
@Transactional
public void createOrder(CreateCommand command) {
    Customer customer = new Customer(command.customerName());
    PurchaseOrder order = new PurchaseOrder();
    order.setCustomer(customer);

    entityManager.persist(order);
    entityManager.persist(customer);
}
```

Hibernate orders its action queue based on dependencies and mappings, yet you should not rely on Java statement order as a guaranteed SQL order across all mappings. Without proper cascades or dependency handling, flush can fail.

Clearer code:

```java
entityManager.persist(customer);
entityManager.persist(order);
```

or configure cascades matching aggregate lifecycles. For pre-existing records, load a managed reference instead of instantiating a new Customer object with just an ID.

When write ordering matters, configure mappings/cascades cleanly and verify SQL/constraints with integration tests.

## 24. Unique Constraint Violations

Example:

```text
duplicate key value violates unique constraint "uq_customer_email"
```

Occurs when:

- Email already exists.
- Two concurrent requests register the same email.
- Code checks `existsByEmail()` then inserts, hitting a race between check and insert.
- Unique index spans a tenant scope differing from business rules.
- Soft-deleted rows still occupy the unique key.

### 24.1. `existsBy...` Does Not Replace a Unique Constraint

```java
if (repository.existsByEmail(email)) {
    throw new DuplicateEmailException();
}
repository.save(new Customer(email));
```

This produces friendlier errors in the common path yet gives zero concurrency safety. Two transactions can both see "not found" and both attempt to insert. The DB unique constraint remains the final line of defense.

Catch and translate constraint violations cleanly into domain errors; never drop the constraint to avoid exceptions.

## 25. NOT NULL and CHECK Constraints

Not-null example:

```text
null value in column "order_number"
violates not-null constraint
```

Check:

- Is the Java field null?
- Did DTO mapping omit a property?
- Did a constructor/builder set a default?
- Does `@Column(nullable=false)` match DDL?
- Did native SQL or a batch writer send NULL?

Check constraint example:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT ck_order_total_nonnegative
CHECK (total_amount >= 0);
```

On CHECK violations, inspect the actual bound value and business invariant. Bean Validation like `@PositiveOrZero` gives earlier feedback, while the DB constraint still guards against external writers.

## 26. Optimistic Locking Failures

Entity:

```java
@Entity
public class InventoryItem {
    @Id
    private Long id;

    private int quantity;

    @Version
    private long version;
}
```

Two transactions both read version 4:

```text
Transaction A: read version=4
Transaction B: read version=4

A UPDATE ... WHERE id=7 AND version=4
  -> row updated, version becomes 5

B UPDATE ... WHERE id=7 AND version=4
  -> affected rows = 0
  -> optimistic locking failure
```

This is not an FK mapping bug or JDBC type error; one transaction held stale state.

Remediation:

- Determine if business rules permit retries.
- Reload fresh state and re-apply the business operation when safe.
- Never retry non-idempotent commands without checking side effects.
- Confirm native SQL/bulk updates increment `version` properly.
- Inspect transaction durations and concurrent writers.

Never delete `@Version` just to stop exceptions; doing so turns optimistic failures into silent lost updates.

## 27. Deadlocks and Lock Timeouts

Two transactions acquire locks in opposite order:

```text
Transaction A:
  lock Order #1
  waits for Customer #5

Transaction B:
  lock Customer #5
  waits for Order #1

Database detects deadlock
  -> aborts one transaction
```

Deadlocks are runtime/concurrency issues, not entity mapping bugs. Check:

- Database deadlock report / transaction wait graph.
- SQL statements and lock acquisition order.
- Whether missing indexes cause queries to lock more rows than needed.
- Whether transactions hold locks across network calls or slow logic.
- Isolation levels and lock hints.

Retrying deadlocked transactions can be valid if operations are idempotent with bounded retries/backoff; never retry endlessly or swallow errors.

## 28. `SQLGrammarException` and SQL Syntax

Hibernate wraps syntax or access-rule errors in `SQLGrammarException`, even when the SQL might be valid on another DBMS.

Causes:

- Hibernate dialect mismatched with DBMS/version.
- Misspelled table/column name.
- Unquoted reserved keyword used as an identifier.
- Native query written in another vendor's SQL dialect.
- Unsupported function, type, or sequence syntax.
- Wrong schema or `search_path`.

Extract the full generated SQL, test it directly against the exact DBMS/user/schema, and inspect the vendor message. Never fix by quoting every identifier blindly, as that alters case-sensitivity semantics.

## 29. Dialects and JDBC Metadata

Hibernate needs DBMS characteristics to generate SQL and pick JDBC/DDL types. Modern setups detect the dialect automatically from JDBC metadata.

If you encounter:

```text
Unable to determine Dialect without JDBC metadata
```

do not blindly hardcode a dialect class to hide the error. Check:

1. Is the JDBC URL correct?
2. Is the driver on the runtime classpath?
3. Is the database up and reachable?
4. Are credentials and schema permissions valid?
5. Could the connection pool open a connection?

Specify an explicit dialect only when justified and matching your exact Hibernate version. Never use a dialect from another major version or another database engine.

## 30. Column Type Errors with UUID, JSON, or ARRAY

Complex Java fields do not always map naturally to a portable SQL type:

```java
@Entity
public class EventPayload {
    @Id
    private Long id;

    private Map<String, Object> payload;
}
```

To store JSON, pick deliberately:

- A converter serializing JSON into `VARCHAR`/`TEXT`/`CLOB`.
- Hibernate JSON type mapping compatible with your dialect/version.
- A child key/value table.

For DB-native JSON, verify DDL, JDBC driver, Hibernate type mapping, and query operators. Never assume `Map` turns into a JSON column automatically.

Similarly for UUIDs: PostgreSQL has a native `uuid` type, whereas other DBMSs use binary or char. Keep representation and parameter binding consistent across Java mappings, DDL, migrations, and native SQL.

## 31. String Length or Encoding Errors

Example:

```text
value too long for type character varying(50)
```

Check:

- Does actual data exceed the limit?
- Does an older schema column have a shorter limit than the mapping?
- Are Unicode code points vs byte lengths being confused?
- Is there a trimming/normalization policy?
- Does the API validate length before persistence?

`@Column(length=255)` is mapping/DDL metadata; it does not guarantee an older production schema was migrated to 255.

Never silently truncate strings if doing so corrupts emails, identifiers, or legal data.

## 32. Distinguishing Bean Validation from Database Constraints

Entity:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    @NotBlank
    @Size(max = 100)
    @Column(nullable = false, length = 100)
    private String displayName;
}
```

Two protection layers:

- Bean Validation catches invalid objects before SQL executes, depending on validation integration and lifecycle.
- Database `NOT NULL`/`VARCHAR(100)` protects against JDBC, SQL scripts, and external applications.

If validation throws before SQL runs, check input objects and validator wiring. If the DB throws at flush, check DDL, actual values, and external writers.

Never rely solely on Bean Validation for uniqueness or concurrent write invariants; DB unique indexes remain mandatory.

## 33. Flush Delays Error Surfacing

Hibernate defers SQL until flush. Flush triggers include:

- Explicit `entityManager.flush()` / `session.flush()`.
- Transaction commit.
- Queries requiring pending-change synchronization under the active flush mode.

Example:

```java
@Transactional
public void createCustomer(String email) {
    Customer customer = new Customer(email);
    entityManager.persist(customer);

    // No error at persist() does not mean
    // the INSERT succeeded.

    entityManager.flush();
}
```

If `email` violates a unique constraint, the exception surfaces only at `flush()` or commit.

### 33.1. Flush Is Not Commit

```text
persist()
   |
   v
Entity managed, SQL may be pending
   |
   v
flush()
   |
   v
SQL sent to DB within transaction
   |
   +-- rollback -> uncommitted changes undone
   |
   +-- commit -> changes durable per DB semantics
```

Never log "saved successfully" right after `persist()` before knowing whether the transaction commits or rolls back.

## 34. Rollback-Only Transactions and Secondary Exceptions

A persistence failure can mark the transaction rollback-only. If code catches the exception and proceeds, Spring throws at commit:

```text
UnexpectedRollbackException:
Transaction rolled back because it has been marked as rollback-only
```

This exception is often a **consequence** of an earlier failure, not the root cause.

Find the first exception inside the transaction and verify:

- Did a repository call throw an exception that got caught?
- Did transaction propagation join an outer transaction?
- Did an inner method mark rollback-only?
- Did the exception type trigger rollback rules?
- Did code swallow an error and return a fake success?

Never catch `DataAccessException` and ignore it just to return HTTP 200. Once rolled back, the response must reflect failure or a valid recoverable state.

## 35. SQL Logging in Hibernate

To inspect Hibernate-generated SQL, configure loggers matching your version. For Hibernate 6.x, a common setup is:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind/extract loggers differ across releases; Hibernate 5.x used legacy categories such as `org.hibernate.type.descriptor.sql.BasicBinder`. Consult the logging guide for your exact version.

SQL logging reveals:

- Exact executed statements.
- Column/table names after naming strategy translation.
- Joins and predicates.
- Query counts / N+1.

Bind logging can expose emails, tokens, PII, financial data, and payloads. Enable only temporarily in dev/test with fake or redacted data; never enable bind TRACE broadly in production.

## 36. Inspecting JDBC Bind Types and Values

A statement:

```sql
INSERT INTO purchase_orders (id, total_amount, created_at)
VALUES (?, ?, ?);
```

can fail because of:

- Binding a `String` into a numeric column.
- Binding a timestamp with wrong timezone semantics.
- Passing `null` without required Hibernate type metadata.
- Using a UUID representation mismatched with the DB column.
- A converter returning an invalid value.

When debugging, capture both **redacted values** and **JDBC types**. SQL placeholders alone are insufficient.

Never paste real sensitive bind data into tickets or chats. Use fake values preserving types, lengths, and edge boundaries to reproduce.

## 37. Hibernate Statistics Help Spot Abnormal Queries

When statistics are enabled:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

You can inspect counters:

```java
SessionFactory sf =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics statistics = sf.getStatistics();

long preparedStatements =
    statistics.getPrepareStatementCount();
long entityLoads =
    statistics.getEntityLoadCount();
long entityFetches =
    statistics.getEntityFetchCount();
long collectionFetches =
    statistics.getCollectionFetchCount();
long queryExecutions =
    statistics.getQueryExecutionCount();
```

Statistics reveal workload, query counts, and entity/collection fetch patterns. They do not pinpoint root causes of constraint failures and are normally cumulative at `SessionFactory` scope.

In production, taking before/after deltas includes concurrent requests. Combine tracing, datasource metrics, and DB monitoring instead of attributing global counters to one request.

## 38. Use Schema Validation to Catch Mismatches Early

With migration-managed schemas:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

Hibernate verifies partial compatibility between mappings and schema at startup, catching missing tables/columns or incompatible types before live traffic hits.

Yet `validate`:

- Does not prove every business constraint exists.
- Does not validate native queries.
- Does not replace migration reviews.
- Does not repair schemas.
- Does not prove secondary datasources in multi-datasource setups are migrated properly.

Never switch to `update` in production to bypass validation errors. Fix the migration/schema or mapping deliberately.

## 39. Verify Which DB/Schema the Application Actually Uses

An application with multiple profiles/DataSources may connect somewhere unexpected.

Example:

```properties
spring.datasource.url=jdbc:postgresql://db-prod:5432/orders
spring.datasource.username=orders_app
```

A test/local profile might override the URL. Verify at runtime:

- Active Spring profiles.
- `DataSource` bean injected into `EntityManagerFactory`.
- Database product/version and current schema.
- Database username/role.
- Tenant routing key, if applicable.
- Migration version table.

Never write passwords or secret-bearing URLs to logs. Log only database product, schema, and a redacted environment identifier.

## 40. Use the DB Console to Inspect Constraints and Data

When Hibernate reports unique/FK failures, inspect the target environment and schema directly.

PostgreSQL constraint lookup:

```sql
SELECT
    conname,
    contype,
    conrelid::regclass AS table_name
FROM pg_constraint
WHERE conrelid = 'purchase_orders'::regclass;
```

Check duplicates:

```sql
SELECT email, COUNT(*)
FROM customers
GROUP BY email
HAVING COUNT(*) > 1;
```

Check orphan references:

```sql
SELECT o.id, o.customer_id
FROM purchase_orders o
LEFT JOIN customers c ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

These queries target PostgreSQL or standard SQL depending on syntax. Before running diagnostic queries in production, evaluate scan cost and permissions; use a read-only role where appropriate.

## 41. `getReference()` Can Delay Missing-Data Detection

Example:

```java
PurchaseOrder order = new PurchaseOrder();
Customer customer = em.getReference(
    Customer.class, command.customerId());

order.setCustomer(customer);
em.persist(order);
```

If the ID does not exist:

- The proxy may stay uninitialized when assigned.
- Hibernate may bind only the ID into the FK column.
- The DB FK may fail at INSERT/flush.
- Without an FK, failure surfaces later when dereferencing the proxy.

If the API must throw a clear domain error immediately:

```java
Customer customer = em.find(
    Customer.class, command.customerId());

if (customer == null) {
    throw new CustomerNotFoundException(
        command.customerId());
}
```

Under concurrency, the row could still be deleted right after `find()`. Database FKs and transaction isolation remain the final guard; application-level checks do not replace constraints.

## 42. Composite Foreign Keys and Tenant Mismatches

In shared-schema multi-tenancy, an FK may need to include tenant ID:

```sql
FOREIGN KEY (tenant_id, customer_id)
REFERENCES customers (tenant_id, id)
```

If the Hibernate mapping specifies only `customer_id`, SQL may omit part of the relational key or the model fails to reflect the real constraint.

Check:

- Target table primary/unique key.
- `@JoinColumns` and exact column names.
- `insertable`/`updatable` flags.
- `@EmbeddedId`/`@MapsId` for composite identities.
- Tenant context and generated SQL.

Never work around an FK error by querying by `customer_id` without `tenant_id`; doing so can hide cross-tenant access bugs.

## 43. Wrong Schema or `search_path`

A query works locally yet fails elsewhere due to schema resolution.

PostgreSQL example:

```sql
SHOW search_path;
SELECT current_database(), current_schema(), current_user;
```

If tables live in `sales` while the connection searches `public`, `purchase_orders` may be missing or resolve to a different table of the same name.

Remediation:

- Configure the appropriate default schema.
- Use `@Table(schema=...)` when the schema is fixed.
- Use tenant schema routing when schemas vary per tenant.
- Manage `search_path`/connection state cleanly at the pool level.
- Keep migrations and application schemas aligned.

Never hardcode tenant Alpha's schema into entity mappings if the Session serves multiple tenants.

## 44. Separating Mapping Bugs from Legacy Data Issues

A mapping can be right for new data yet fail reading older rows:

- DB enum holds a value removed from code.
- New `NOT NULL` column has un-backfilled legacy rows.
- Legacy numerics exceed new precision limits.
- Timestamps hold invalid values or different timezone assumptions.
- Legacy FKs are orphaned.
- JSON/text columns hold unparseable payloads.

When errors hit only specific IDs, inspect a redacted sample row alongside healthy rows. Do not assume the mapping is wrong just because legacy data is dirty.

Typical remediation flow:

1. Scope affected rows.
2. Determine valid data per business contracts.
3. Author a verifiable, safely re-runnable migration/backfill.
4. Update mappings/validation to block new bad rows.
5. Verify data post-migration.

Never patch production data directly with ad-hoc UPDATEs lacking backups or reviews.

## 45. Duplicate Entities Within One Session

Hibernate throws `NonUniqueObjectException` when the same Session holds two distinct Java instances with the same entity type and identifier.

Example:

```java
Customer a = new Customer();
a.setId(10L);

Customer b = new Customer();
b.setId(10L);

session.update(a);
session.update(b); // Conflict inside the same Session.
```

A persistence context requires a single managed identity per entity key. Resolution:

- Load the managed instance once and mutate it.
- Avoid creating multiple detached copies with the same ID and attaching both.
- Use `merge()` properly if detached state must merge, keeping the returned instance.
- Clear/close Sessions at clean boundaries rather than using them to paper over logic conflicts.

In multi-tenancy, check Session and key tenant identities. Never assume two instances with the same ID across tenants can share a Session.

## 46. `LazyInitializationException`

Example:

```java
PurchaseOrder order;
try (Session session = sessionFactory.openSession()) {
    order = session.find(PurchaseOrder.class, id);
}

String customerName = order.getCustomer().getName();
```

A lazy association needs an open Session to load, yet the Session closed. Hibernate throws:

```text
LazyInitializationException:
could not initialize proxy - no Session
```

Solutions:

- Load required data inside the transaction via fetch join or `EntityGraph`.
- Use DTO projections.
- Convert entities to DTOs before the service transaction closes.
- Define a clear OSIV policy if used in web layers.

Never switch all associations to `FetchType.EAGER` to suppress the error; that triggers oversized queries and N+1 elsewhere.

## 47. `NoResultException` and `NonUniqueResultException`

A query expected to return one row:

```java
Customer customer = em.createQuery("""
    select c
    from Customer c
    where c.email = :email
    """, Customer.class)
    .setParameter("email", email)
    .getSingleResult();
```

Two failure modes:

- Zero rows: throws `NoResultException`.
- Multiple rows: throws `NonUniqueResultException`.

If business rules require email uniqueness, enforce a DB unique constraint. If a query legitimately matches multiple rows, use `getResultList()` or deterministic ordering and limits instead of expecting `getSingleResult()` to pick arbitrarily.

Spring Data methods returning `Optional<T>` and derived queries carry their own semantics; check return types against actual cardinality.

## 48. Using `EXPLAIN` to Separate Syntax Errors from Plan Issues

A query may run cleanly yet slowly due to:

- Missing or unused indexes.
- Predicates/casts preventing index usage.
- Large join cardinality.
- Stale database statistics.
- Parameter distribution skew.

In PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, order_number
FROM purchase_orders
WHERE customer_id = 42
ORDER BY created_at DESC;
```

`ANALYZE` executes the query. Avoid running `EXPLAIN ANALYZE` on side-effecting statements or unvetted production workloads; stick to read-only queries in appropriate environments.

If a query fails due to type mismatch or missing columns, fix the mapping/schema first; `EXPLAIN` does not replace exception investigation.

## 49. Do Not Leak Sensitive Data in SQL Logs

During debugging, bind values may hold:

- Passwords, access tokens, refresh tokens.
- Emails, phone numbers, addresses.
- Payment details.
- Personal contents.

Rules:

- Use fake fixtures in dev/test.
- Keep bind logging time-boxed.
- Redact logs before sharing.
- Never paste raw production dumps into tickets/chats.
- Capture `SQLState`/vendor codes and types without exposing secrets.

The most useful technical details are usually table, column, constraint name, type, length, `SQLState`, and values replaced by safe placeholders.

## 50. Spring Exception Translation

In Spring, `@Repository` and persistence exception translation convert JDBC/Hibernate exceptions into the `DataAccessException` hierarchy.

Example:

```java
@Repository
public class CustomerRepositoryAdapter {
    @PersistenceContext
    private EntityManager em;

    public void persist(Customer customer) {
        em.persist(customer);
    }
}
```

Services can catch exceptions at clean boundaries:

```java
try {
    customerService.register(command);
} catch (DataIntegrityViolationException ex) {
    // Classify by constraint/SQLState if needed.
    throw new DuplicateCustomerDataException();
}
```

Do not blindly map every `DataIntegrityViolationException` to "email already exists"; it could be an FK, NOT NULL, or CHECK violation. Distinguish constraint names/vendor codes or validate per business rules.

Never return stack traces or internal SQL to clients. Log correlation IDs and error classifications internally, returning safe responses externally.

## 51. Designing Error Responses at the API Boundary

A helpful client response:

```json
{
  "code": "CUSTOMER_EMAIL_ALREADY_EXISTS",
  "message": "Email is already in use.",
  "correlationId": "req-8f2a"
}
```

Do not return:

```json
{
  "message": "duplicate key value violates unique constraint uq_customer_email",
  "sql": "INSERT INTO customers ...",
  "databaseHost": "..."
}
```

The second leaks database structure, internal identifiers, and raw data. Error translation should:

- Preserve full root errors inside protected server logs.
- Classify domain errors clients can act upon.
- Preserve correlation IDs.
- Avoid masking unknown failures as misleading business messages.

## 52. Repeatable Investigation Workflow

Practical workflow:

**Step 1 — Reproduce.** Capture endpoint/command, synthetic entity ID, tenant, input shape, and timestamp.

**Step 2 — Read root cause.** Walk from the outermost exception down to the JDBC/vendor exception.

**Step 3 — Capture SQL.** Enable appropriate SQL logging in dev/test; gather redacted bind types/values.

**Step 4 — Verify resources.** Confirm `DataSource`, database, schema, user, tenant, and Hibernate version.

**Step 5 — Compare mappings with DDL.** Entity annotations, converters, identifiers, joins, constraints, migration version.

**Step 6 — Inspect data.** Does the target row exist? Are unique values duplicated? Are legacy values out of domain?

**Step 7 — Inspect transaction/flush.** Did failure happen at persist, flush, commit, or lazy access? Did an earlier caught exception mark rollback-only?

**Step 8 — Fix root cause.** Mapping, migration, data, domain validation, transaction order, or concurrency handling.

**Step 9 — Write an integration test.** Target the real DBMS, real migrations, and failure-reproducing data.

**Step 10 — Verify regressions.** Check related tenants, associations, and query paths, and monitor post-deploy metrics.

## 53. Quick Symptom-to-Cause Lookup Table

| Symptom / log | Probable error group | First check |
|---|---|---|
| `Not a managed type` | Entity scan / EMF mismatch | Entity annotation / package / factory |
| `Unknown entity` | Unmapped entity | Persistence unit and class imports |
| `Association targets an unknown entity` | Target relation unmanaged | Target entity scanning |
| `has no identifier` | Missing / mis-mapped ID | `@Id`, access strategy, composite ID |
| `Repeated column in mapping` | Two properties write same column | Join column, `insertable=false`/`updatable=false` |
| `Could not resolve attribute` | Wrong HQL property path | Java property / entity name |
| `relation/table does not exist` | Schema / migration / naming | Database / schema / `search_path` |
| `column does not exist` | Mapping / DDL mismatch | `@Column`, naming strategy |
| `Could not determine recommended JdbcType` | Unmappable Java type | Converter / type mapping |
| `DataException` / SQLState `22` | Invalid data value | Length, precision, type, format |
| `ConstraintViolationException` | DB constraint | Root `SQLException` and constraint name |
| `TransientPropertyValueException` | Association to unsaved new object | Cascade / lifecycle |
| `detached entity passed to persist` | Using `persist` on detached object | Load managed / `merge` semantics |
| `EntityNotFoundException` | Proxy target row missing | FK, `getReference`, schema/tenant |
| `LazyInitializationException` | Lazy load outside Session | Fetch plan / transaction boundary |
| `NonUniqueObjectException` | Two instances with same ID in Session | Persistence context lifecycle |
| `OptimisticLockException` | Concurrent state change | `@Version`, retries |
| Deadlock / lock timeout | Concurrent lock order / contention | DB deadlock report, tx duration |
| `UnexpectedRollbackException` | Transaction marked rollback-only | First exception in transaction |
| `NoResultException` | Query returned zero rows | Cardinality / optional result |
| `NonUniqueResultException` | Query returned multiple rows | Unique constraint / query semantics |

These entries provide starting pointers, not rigid 1:1 mappings. Always inspect the full exception chain and vendor diagnostics.

## 54. Complete Example: Diagnosing a Missing FK Reference

Code:

```java
@Transactional
public Long placeOrder(CreateOrderCommand command) {
    PurchaseOrder order = new PurchaseOrder();
    order.setOrderNumber(command.orderNumber());

    Customer customer = em.getReference(
        Customer.class, command.customerId());
    order.setCustomer(customer);

    em.persist(order);
    return order.getId();
}
```

Log:

```text
DataIntegrityViolationException
  caused by ConstraintViolationException
    caused by SQLException:
      foreign key constraint fk_order_customer violated
```

Investigation:

1. SQL INSERT carries `customer_id` from `command`.
2. Direct query on the exact database/schema confirms that customer ID is missing.
3. Request belongs to tenant Alpha; the client-supplied ID belonged to Beta or was deleted.
4. The API used `getReference()` and skipped early existence validation.
5. The DB FK prevented an orphan write as designed.

Fix:

```java
Customer customer = em.find(
    Customer.class, command.customerId());

if (customer == null) {
    throw new CustomerNotFoundException(
        command.customerId());
}

order.setCustomer(customer);
```

With multi-tenancy, `find()` must run inside tenant Alpha's Session, and FKs must be tenant-aware on shared tables. Add tests passing tenant Beta's ID to verify cross-tenant references fail.

## 55. Complete Example: Diagnosing a Data Type Mismatch

Entity:

```java
@Column(name = "total_amount")
private BigDecimal totalAmount;
```

Old DDL:

```sql
total_amount NUMERIC(8, 2)
```

Submitted value:

```text
123456789.99
```

Required digits exceed precision 8, so the DB throws numeric overflow.

Fixing requires more than editing the Java field:

1. Determine business monetary limits.
2. Pick appropriate new precision and scale.
3. Verify existing data converts safely.
4. Author a migration widening precision.
5. Update mappings and validation.
6. Test boundary values: min, max, scale, overflow.

Example migration:

```sql
ALTER TABLE purchase_orders
ALTER COLUMN total_amount TYPE NUMERIC(19, 2);
```

This uses PostgreSQL syntax. Other DBMSs need matching syntax; assess lock/table-rewrite impact on large tables prior to rollout.

## 56. Complete Example: Diagnosing Duplicate Column Association Mapping

Broken mapping:

```java
@Column(name = "customer_id")
private Long customerId;

@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
```

If code needs both the scalar ID and the entity association:

```java
@Column(name = "customer_id",
        insertable = false,
        updatable = false)
private Long customerId;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

Only the association writes the FK; the scalar property reads the same column. Verify:

- When `customer` changes, scalar `customerId` may not update in memory immediately unless provider/mapping synchronization handles it.
- For ID reads, `customer.getId()` or an explicit projection often works cleanly.
- Never keep `customerId` writable alongside the association.

A simpler design keeps only the association and uses DTO projections whenever scalar IDs are needed.

## 57. Integration Tests Must Target a Production-Like Database

H2 helps with basic tests, yet does not prove:

- PostgreSQL enum/JSON/UUID types work.
- MySQL collation/unsigned semantics match.
- SQL Server identity/locking match.
- Oracle sequences/precision match.
- Unique filtered/partial indexes match.
- FK, schema, and isolation behavior match.

If production runs PostgreSQL, run migrations and Hibernate tests against real PostgreSQL or Testcontainers PostgreSQL of the matching major version.

Test skeleton:

```java
@Testcontainers
@SpringBootTest
class PurchaseOrderPersistenceIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_test");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This skeleton still needs dependencies, imports, test methods, and real migrations. If production uses another DBMS, run that engine—never swap everything to PostgreSQL out of convenience.

## 58. Testing Mappings and Schema Validation

An integration test suite should verify:

1. Application context boots with `ddl-auto=validate`.
2. All entities/repositories bind to the intended persistence unit.
3. Association join columns match real FKs.
4. Insert/load/update/delete with representative values.
5. Enum/converter/date/UUID/JSON mappings.
6. Unique, NOT NULL, CHECK, and FK constraints.
7. Composite keys and tenant-scoped constraints.
8. Controlled bulk HQL and native SQL paths.
9. Flush, commit, and rollback behavior.
10. Concurrent updates and optimistic locking.

Do not write tests that merely mirror converter or repository internals. Tests should verify the database contract and business invariants.

## 59. Migrations and Legacy Data Must Be Verified Together

A new mapping:

```java
@Column(nullable = false)
private String currencyCode;
```

cannot deploy safely if existing rows contain `currency_code IS NULL`.

A safe migration often requires:

1. Adding the column as nullable.
2. Backfilling data from a trusted source.
3. Checking no null or invalid rows remain.
4. Setting a default if semantically meaningful.
5. Adding the `NOT NULL` constraint.
6. Deploying code reading/writing the new mapping under a compatible rollout strategy.

Never slap `NOT NULL` straight onto a large table expecting the DB to invent values for old rows.

## 60. Never "Fix" Errors by Disabling Constraints

When FK/unique/check constraints fail, they normally signal a violated invariant. Disabling constraints causes:

- Orphan rows accumulating.
- Multiple records sharing one business identity.
- Negative balances or invalid statuses.
- One tenant referencing another tenant's entity.
- Silent failures surfacing much later in billing or reports.

Modify constraints only when business rules genuinely change, backed by data migrations, rollback plans, and full tests. Never drop constraints as a production workaround to "keep things running."

## 61. When to Fix Mappings vs When to Fix Data

| Evidence | Usually appropriate fix |
|---|---|
| All new rows fail on the same column mapping | Fix mapping/DDL |
| Only specific legacy rows hold out-of-domain values | Controlled data cleanup/backfill |
| SQL hits the wrong schema on every request | Fix DataSource/schema/naming config |
| Missing FK target due to transaction order | Fix unit-of-work/cascade/reference flow |
| Duplicates occur under concurrent requests | Keep unique constraint; handle race/idempotency |
| Optimistic lock fails on valid concurrent edits | Business retry/merge policy |
| Native SQL omits tenant predicate | Fix query and test isolation |
| Converter fails on certain legacy values | Migrate representation or add backward compatibility |

Never alter code to tolerate corrupt data when an invariant must hold. Conversely, never patch data to compensate for a broken mapping still writing bad rows.

## 62. Checklist Before Closing a Persistence Incident

- [ ] Root cause identified from full exception chain and vendor diagnostics.
- [ ] SQL statement and bind types inspected with sensitive data redacted.
- [ ] Exact DBMS, database, schema, tenant, and transaction verified.
- [ ] Entity/association/ID mappings compared against DDL.
- [ ] Constraint/index semantics match business rules.
- [ ] Legacy data and migrations verified.
- [ ] Flush/commit/rollback and concurrency behavior confirmed.
- [ ] Related native SQL and bulk paths audited.
- [ ] Integration test reproducing the failure passes on target DBMS.
- [ ] API responses expose no SQL, schema, or sensitive data.
- [ ] Metrics/logging suffice to detect recurrence.

## 63. Diagnostic Decision Diagram

```text
                 Hibernate/JPA persistence error
                              |
                              v
                  Error occurs at which stage?
                  /          |             \
                 /           |              \
                v            v               v
             Startup        Read            Write
                |            |               |
                v            v               v
          Entity scan,   Entity/ID,      Flush/commit SQL,
          mapping, EMF   association,    constraint, type,
          dialect        proxy/lazy      concurrency
                |            |               |
                +------------+---------------+
                             |
                             v
                Read full root exception chain
                             |
                             v
                 SQLState/vendor code available?
                       /             \
                     YES              NO
                      |                |
                      v                v
              Classify DB error   Inspect mapping/provider
                      \                /
                       \              /
                        v            v
                 Verify DB/schema/data/tenant
                             |
                             v
                   Compare mapping and DDL
                             |
                             v
                   Fix root cause, preserve
                   required constraints
                             |
                             v
                 Integration test on target DB
                             |
                             v
                    Deploy and observe
```

## 64. Summary

Effective Hibernate diagnostics begin by identifying whether an error occurs at **startup, query creation, loading, persisting, flush/commit, or lazy access**. Next, walk the entire exception chain down to JDBC `SQLException`, `SQLState`, and vendor error codes. Mapping errors such as `Not a managed type`, `Unknown entity`, missing identifiers, or duplicate columns require inspecting entity scanning, persistence units, and annotation access strategies. Constraint errors require checking actual values, FK/unique/NOT NULL/CHECK definitions, and transaction order. Type errors require aligning Java types, Hibernate mappings, JDBC bind types, DDL, and legacy data.

Missing-reference failures commonly stem from `getReference()`, uninitialized proxies, missing FKs, or wrong tenant/schema resolution. `find()` surfaces missing data earlier, yet database constraints remain essential for race conditions. Flushing can defer failures until transaction end; secondary exceptions like `UnexpectedRollbackException` are rarely the initial root cause.

When debugging, inspect generated SQL and redacted bind types, verify the exact database/schema/tenant, compare mappings against migrations, and query DB metadata/constraints. Write integration tests against the target DBMS to reproduce unique, FK, type, and locking failures. Keep constraints protecting data integrity; fix the underlying mapping, migration, data, or workflow causing the violation.

**Key principle to remember:** a Hibernate exception message is usually a high-level signal. Durable fixes come from pinpointing the exact statement, data, mapping, and database invariant responsible for the failure.
