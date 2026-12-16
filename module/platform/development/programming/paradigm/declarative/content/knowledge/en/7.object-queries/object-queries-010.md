# Verifying Generated SQL, Data Types, and Mapping Correctness

When using an ORM or query DSL in Java, authors typically write queries in terms of entities, attributes, and object relationships. The provider translates that specification into SQL, JDBC binds parameters and reads result rows, and the ORM maps them into entities or DTOs. Any step can introduce bugs that are invisible when merely glancing at the Java query.

A query running without throwing errors does not prove the results are right. The generated SQL may filter the wrong column, bind parameters with mismatched types, multiply rows via joins, or the ORM may map a value to an unintended attribute. Conversely, an entity mapping may work for reading single rows yet fail on writes, `NULL` handling, or type conversions.

Therefore, three layers must be verified:

1. **Actual SQL and parameters:** What SQL did the provider generate, which tables/columns, joins, and conditions were used, and what values and JDBC types were bound?
2. **Data type contracts:** Are the Java types, JDBC types, and DBMS column types compatible across value ranges, precision, `NULL`s, and temporal semantics?
3. **Result mapping:** Is every column assigned to the right attribute, relationship, constructor, or DTO according to ORM rules?

## 1. From Object Query to Data Rows

Example of a JPQL query in Spring Data JPA:

~~~java
@Query("""
    select o
    from Order o
    where o.status = :status
      and o.createdAt >= :cutoff
    """)
List<Order> findRecent(
    @Param("status") OrderStatus status,
    @Param("cutoff") Instant cutoff
);
~~~

JPQL uses the `Order` entity name and the `status` and `createdAt` attributes. It does not necessarily match database table and column names. The provider reads mapping metadata, translates the query to dialect-specific SQL, binds parameters via JDBC, reads the `ResultSet`, and maps rows back into entities.

~~~text
JPQL / Criteria / Query DSL
          |
          v
 ORM or query provider
  - parse entities and attributes
  - apply mappings and dialect
          |
          v
 SQL + bound parameters
          |
          v
 JDBC driver
          |
          v
 DBMS: optimizer and executor
          |
          v
 ResultSet + JDBC types
          |
          v
 ORM maps entities / DTOs
          |
          v
 Java objects used by application
~~~

Generated SQL is evidence of what the DBMS actually receives. Entity metadata is evidence of what the ORM believes the data means. Both must align with the running schema and business requirements.

## 2. Inspecting the Generated SQL

### Enabling SQL Logging in Appropriate Environments

In Hibernate 6, SQL statement logging and bind-parameter value logging can be enabled via logging configuration:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

In some Hibernate 5 versions, bind-parameter logging used the `org.hibernate.type.descriptor.sql.BasicBinder` category. Logger names vary across versions, so check documentation for your exact version.

For readable formatted SQL during development, enable `hibernate.format_sql`. Never enable verbose bind-parameter logging by default in production: parameter values can contain personal data, tokens, financial figures, or sensitive content. Restrict log scope, retention, and access controls.

### Reading SQL Together with Bound Parameters

Suppose logs show a query resembling:

~~~sql
select
    o.id,
    o.status,
    o.created_at,
    o.amount
from orders o
where o.status = ?
  and o.created_at >= ?
~~~

The `?` markers show parameter positions. Bind logs should confirm:

- The first parameter carries the expected status value and is bound with a type compatible with the `status` column.
- The second parameter carries the expected instant, precision, and time-zone conversion.
- Tenant values, user scoping, or authorization conditions are included when required.
- The query applies filtering, joins, sorting, limits, or pagination as intended.

Do not glance at SQL with `?` replaced by illustrative strings and draw conclusions. Inspect the bound types as well. For instance, a string `"42"` may look like an integer yet differs from a JDBC `INTEGER` parameter; the DBMS might perform casts or choose a different execution plan.

### Checking Query Counts and Structure

When inspecting SQL, verify:

- **FROM and JOIN:** Are the right tables, join keys, and join types used?
- **WHERE:** Are conditions pushed down to the DBMS rather than filtered in Java?
- **SELECT:** Are all entity columns fetched unnecessarily when a small DTO suffices?
- **ORDER BY and row limits:** Are ordering and pagination executed at the DBMS?
- **GROUP BY and aggregates:** Does grouping use the right keys, `HAVING` predicates, and result types?
- **Query count:** Does a single business action emit unexpected extra SQL statements?

SQL logs also reveal N+1 issues: one query loading the main list followed by repeated queries per entity as lazy associations are accessed.

## 3. Verifying Entity Mappings Against the Schema

The ORM maps Java attributes to schema columns and relationships. Never rely solely on attribute names or naming conventions; verify actual metadata and schema.

~~~java
@Entity
@Table(name = "orders")
@Access(AccessType.FIELD)
public class Order {
    @Id
    @GeneratedValue
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private OrderStatus status;

    @Column(name = "amount", precision = 19, scale = 4)
    private BigDecimal amount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;
}
~~~

In this example, verify that the real schema has an `orders` table, columns `status`, `amount`, `created_at`, `customer_id`, and matching column types. `@Column(nullable = false)` or `@JoinColumn(nullable = false)` describes mapping metadata and may affect ORM-generated DDL; it does not prove that constraints exist in the live database. Deployed migrations and schema are the authority on actual constraints.

### Table Names, Column Names, and Naming Strategies

If an entity has an attribute `createdAt`, a naming strategy might map it to `created_at`. If the schema uses a different name, declare `@Column(name = "...")` explicitly. Check schema/catalog names as well if the DBMS holds multiple schemas or identically named tables.

### Field Access and Property Access

JPA determines default access type from where identifier annotations such as `@Id` are placed: on fields implies field access; on getters implies property access. Mixing both without explicit `@Access` can cause the ORM to read/write differently than expected, especially when getters/setters contain conversion logic.

### Relationships and the Owning Side

In bidirectional relationships, the owning side governs foreign key mapping in JPA. For instance, `@ManyToOne` typically owns the foreign key, while `@OneToMany(mappedBy = "customer")` is the inverse side. Updating only the inverse collection without updating the owning side may fail to persist the relationship change as expected.

Check:

- `@JoinColumn` points to the right foreign key column.
- `mappedBy` names the exact Java attribute on the owning side.
- Key types and referenced attribute types are compatible.
- Nullability and unique constraints match one-to-one, one-to-many, or many-to-many semantics.
- Cascades and orphan removal align with business lifecycles.

## 4. Verifying Java, JDBC, and DBMS Data Types

An attribute typically passes through three type layers:

| Layer | Examples | Questions to Verify |
|---|---|---|
| Java | `Long`, `BigDecimal`, `Instant`, `OrderStatus` | Are value range, nullability, precision, and semantics right? |
| JDBC | `BIGINT`, `DECIMAL`, `TIMESTAMP`, `VARCHAR` | Which type does the driver bind and read? Is casting occurring? |
| DBMS | `bigint`, `numeric(19,4)`, `timestamp`, `varchar(24)` | What are the actual column type, precision/scale, time zone, and constraints? |

Type names are not identical across DBMSs. The JDBC driver and dialect perform conversions; verify against your exact combination of DBMS, driver, ORM, and versions.

### Integers and Nullable Types

Java `int` and `long` are primitives and cannot represent `NULL`. `Integer` and `Long` are wrappers and can hold `NULL`. If a column is nullable while the entity uses a primitive, hydrating rows can fail or fall back to inaccurate defaults.

For identifiers, check integer width and signedness. Do not map a `BIGINT` column to `Integer` if values can exceed 32-bit bounds.

### DECIMAL/NUMERIC and BigDecimal

For money or values needing exact decimal precision, typically use `BigDecimal` paired with `DECIMAL` or `NUMERIC` columns of matching precision and scale. Example:

~~~sql
amount NUMERIC(19, 4) NOT NULL
~~~

~~~java
@Column(name = "amount", precision = 19, scale = 4, nullable = false)
private BigDecimal amount;
~~~

`precision` is the total digit count; `scale` is the number of digits after the decimal point. Clarify how many digits the business allows and how rounding behaves when values exceed `scale`. DBMSs may round or raise errors depending on column types, expressions, and engine rules.

Avoid converting to `double` merely for convenient arithmetic on money. `double` uses binary floating-point representation and cannot accurately represent many decimal fractions. Additionally, `SUM`, division, and arithmetic expressions in SQL follow engine-specific result-type rules; verify what runtime types the provider receives.

### Enums: STRING vs. ORDINAL

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

With `EnumType.STRING`, the ORM stores enum names like `PAID`; renaming an enum constant breaks mapping for historical rows. With `EnumType.ORDINAL`, the ORM stores the numeric ordinal position; inserting or reordering enum constants silently reinterprets existing rows as different statuses. Choose a convention deliberately and manage migrations on changes.

When stable storage codes decoupled from Java enum constant names are needed, use an `AttributeConverter` to map enums to explicit business codes.

### Dates, Times, and Time Zones

Distinguish `Instant`, `LocalDate`, `LocalDateTime`, and `OffsetDateTime`:

- `Instant` represents a point on the timeline.
- `LocalDate` represents a calendar date without time or time zone.
- `LocalDateTime` represents local date and time, which does not uniquely identify an instant without a time zone.
- `OffsetDateTime` includes a UTC offset at that instant.

DBMSs differ in timestamp types and conversion rules. PostgreSQL distinguishes `timestamp without time zone` from `timestamp with time zone`; the latter stores an instant and renders it in the session time zone without retaining the original zone name. Other DBMSs have their own rules. Verify JVM time zone, JDBC driver settings, DB session time zone, and migration data to avoid hour shifts or lost offsets.

### Strings, Length, and Collation

Check `VARCHAR(n)` against `String`, length limits, character encoding, and collation. Collation affects equality, sorting, and uniqueness, such as case or accent sensitivity. A Java string valid in character count may still violate schema byte limits or rules depending on encoding and DBMS.

### Booleans and Specialized Types

Some DBMSs store booleans natively; others use numeric or bit equivalents. Check how the dialect maps them. For `UUID`, `JSON`, `ARRAY`, database enums, spatial types, or vendor-specific types, verify driver and ORM support, especially in native queries.

## 5. NULL, Defaults, and Converters

### NULL Is Not a Default Value

If a column allows `NULL`, the entity should use a nullable type or explicit conversion rules. Do not silently replace `NULL` with `0`, an empty string, or a default enum unless business semantics define it that way.

`@Column(nullable = false)` is mapping metadata; `NOT NULL` constraints in the schema must be created and verified separately. Likewise, a database column default is not necessarily applied if the ORM always sends `NULL` for that column in `INSERT` statements.

### AttributeConverter

Converters map domain types to basic types supported by the JPA provider:

~~~java
@Convert(converter = CurrencyCodeConverter.class)
@Column(name = "currency_code", length = 3)
private Currency currency;

@Converter
public class CurrencyCodeConverter
        implements AttributeConverter<Currency, String> {

    @Override
    public String convertToDatabaseColumn(Currency value) {
        return value == null ? null : value.getCurrencyCode();
    }

    @Override
    public Currency convertToEntityAttribute(String value) {
        return value == null ? null : Currency.getInstance(value);
    }
}
~~~

When using converters, verify both directions:

- Java values write to the expected column representation.
- Database values read back into the expected Java objects.
- `NULL` is handled according to contract.
- Legacy rows or invalid codes are handled intentionally.

Do not assume converters apply automatically to all native queries, SQL functions, or custom return types. Application depends on mapping and query APIs.

## 6. Entity Mapping and DTO Projections Have Different Contracts

### Entity Mapping

When running `select o from Order o`, the provider fetches the columns needed to hydrate the entity per mapping metadata. Entities carry identity within a persistence context; multiple rows with the same identifier are represented by the same managed instance inside a single persistence context.

Check:

- Primary keys map properly and stay stable.
- Required columns contain valid values.
- Associations hydrate according to the intended fetch strategy.
- Version columns for optimistic locking map accurately.
- Entities do not accidentally overwrite data on detach/merge or when database triggers/defaults exist.

### DTO Constructor Projections

JPQL can construct DTOs via constructor expressions:

~~~java
@Query("""
    select new com.example.dto.OrderSummary(
        o.id, o.status, o.amount, o.createdAt
    )
    from Order o
    where o.customer.id = :customerId
    """)
List<OrderSummary> findSummaries(
    @Param("customerId") Long customerId
);
~~~

~~~java
public record OrderSummary(
    Long id,
    OrderStatus status,
    BigDecimal amount,
    Instant createdAt
) {}
~~~

Argument order and types in the constructor must match the `SELECT` expressions and JPQL result types. Changing a projection without updating the DTO breaks query result instantiation or type conversion.

### Native Query Mapping

Native SQL interacts directly with DBMS table names, columns, and syntax. Scalar types returned by the JDBC driver may differ from expected Java types, especially for aggregates, `UUID`, timestamps, and vendor-specific types. When mapping to entities, all required columns must have compatible names/aliases. For DTOs, use result-set mappings or provider-supported projection APIs; never assume column aliases alone guarantee exact types.

### Aggregate Return Types

In JPQL, aggregates follow specified result-type rules. For instance, `COUNT` returns `Long`; `AVG` returns `Double`; `SUM` depends on its argument type, e.g., `SUM(BigDecimal)` returns `BigDecimal`. Native SQL is additionally subject to DBMS and driver typing rules. Verify runtime types when mapping aggregates into DTOs.

## 7. Relationships, Fetching, and Returned Row Counts

Relationship mappings can cause generated SQL to look very different from the Java query.

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;

@OneToMany(mappedBy = "customer")
private List<Order> orders;
~~~

If you query a list of customers and then access `customer.getOrders()` for each customer, the provider may issue extra lazy queries. Inspect SQL logs to catch N+1. Consider projections, fetch joins, `EntityGraph`, or batch fetching, while checking joined row counts and pagination effects.

Joining a collection can duplicate SQL rows for every child element. While the ORM may deduplicate entity instances by identity, the number of rows returned by the DBMS and the number of elements in collections/result lists are separate concepts. Verify cardinality, `DISTINCT`, provider result handling, and pagination limits.

Moreover, eager fetching does not guarantee all relationships load via a single `JOIN`. The provider may use secondary queries or other strategies. Observe actual SQL and measure query counts rather than guessing solely from `FetchType`.

## 8. Verifying Schema and Migrations

Mappings are valid only when they match the live deployment schema. Cross-check:

- Schema, table, column, and constraint names.
- Column types, precision, scale, lengths, and nullability.
- Primary keys, foreign keys, unique constraints, and indexes.
- Defaults, generated identities, sequences, and triggers.
- Enum/check constraints, collation, and time zones.
- Which migration versions have been applied in the target environment.

Do not treat ORM-generated schemas as sole proof. In migration-driven systems, migrations are the controlled source of schema truth; inspect the schema after running migrations and compare against mappings. ORM schema validation modes can catch some mismatches, yet validation does not substitute for testing real data, constraints, and runtime behavior.

## 9. Testing Mappings Against a Real or Compatible Database

Pure Java unit tests cannot prove the provider generates valid SQL for your live dialect and driver. Maintain integration tests running against the same DBMS type as production, or an environment closely matching versions and extensions.

A test suite can include:

1. **Schema test:** run migrations, verify tables/columns/constraints and ORM validation.
2. **Round-trip test:** persist an entity, flush, clear the persistence context, reload it, and compare critical fields.
3. **Query result test:** insert representative data and verify `WHERE`, `JOIN`, `GROUP BY`, `ORDER BY`, and pagination.
4. **Type boundary test:** test `NULL`, large numbers, decimal scales, max string lengths, enums, and timestamps near date/time-zone boundaries.
5. **Relationship test:** verify owning sides, foreign keys, cascades, lazy/eager behavior, and query counts.
6. **DTO/native query test:** verify aliases, constructor order, runtime types, and aggregate values.
7. **Concurrency/transaction test:** verify versions, isolation, and visible data if business rules depend on transactions.

Example round-trip test with JPA:

~~~java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

Order reloaded = entityManager.find(Order.class, order.getId());
assertEquals(order.getStatus(), reloaded.getStatus());
assertEquals(0, order.getAmount().compareTo(reloaded.getAmount()));
assertEquals(order.getCreatedAt(), reloaded.getCreatedAt());
~~~

`flush()` forces the provider to send changes to the database; `clear()` detaches entities from the persistence context so the subsequent `find` actually queries the database. When asserting timestamps, account for precision supported by the DBMS: some columns round or truncate nanoseconds. Assert up to real schema precision and business rules rather than demanding precision the schema cannot store.

### Why Use the Real DBMS in Integration Tests?

H2 or substitute engines can differ from PostgreSQL, MySQL, or SQL Server in data types, syntax, collation, `NULL` behavior, sequences, JSON, timestamps, locking, and optimizers. Green tests on H2 do not prove production SQL works. Testcontainers or dedicated CI environments can run the exact DBMS to test migrations, mappings, and queries.

## 10. Investigation Workflow When Mapping Produces Wrong Results

When an entity or DTO field holds an unexpected value, trace the data path step by step:

1. **Verify data in the DBMS:** inspect rows and column types directly with an SQL tool in the right transaction/schema.
2. **Inspect generated SQL:** verify tables, columns, joins, conditions, aliases, sorting, and pagination.
3. **Inspect bound parameters:** confirm values and JDBC types of each parameter.
4. **Inspect the ResultSet:** check which rows/columns, aliases, and runtime types the DBMS returns.
5. **Inspect mapping metadata:** annotations, access strategy, converters, enums, relationships, constructor projections.
6. **Check driver and dialect:** verify JDBC/Java conversions and version-specific type support.
7. **Write a reproducing integration test:** use boundary data and a schema matching the failing environment.
8. **Fix one root cause and re-run:** verify reads, writes, and related queries.

| Symptom | Where to Check First |
|---|---|
| Field is always `NULL` | Column/alias names, field/property access, converters, and actual DB values. |
| Enum fails to deserialize or maps wrong value | `EnumType`, converters, and stored `STRING`/`ORDINAL` values. |
| Monetary decimal digits are wrong | `DECIMAL` precision/scale, aggregate types, and rounding rules. |
| Timestamps shifted by hours | Java time type, SQL timestamp type, JDBC time zone, and DB session time zone. |
| Entities missing or duplicated | `JOIN`s, primary keys, cardinality, `DISTINCT`, and result hydration. |
| Query executes repeatedly | Lazy loading, N+1, automatic flushes, or repository loops. |
| Fails only in production | Schema migrations, dialect/driver versions, collation, data, and environment config. |
| DTO projection type error | Constructor parameter order, aggregate types, aliases, and driver scalar types. |

## 11. Checklist Before Trusting an Object Query

- [ ] Generated SQL matches query intent without loading excessive data.
- [ ] Bound parameters match expected values, types, and order.
- [ ] Table/column names, schemas, and join keys match deployed migrations.
- [ ] Java, JDBC, and DBMS types align on range, `NULL`s, precision, and time zones.
- [ ] Enums, converters, and field/property access follow clear rules.
- [ ] Entities, relationships, and DTO projections map right columns, keys, and constructors.
- [ ] Row counts, deduplication, sorting, and pagination satisfy requirements.
- [ ] No N+1 or unexpected secondary queries occur.
- [ ] Integration tests run on a DBMS compatible with production.
- [ ] Logs and test data avoid leaking sensitive information.

## Key Takeaways

An object query is a translation chain from entities/DTOs through the provider, SQL, JDBC, and `ResultSet` back into Java objects. To establish correctness, inspect actual SQL alongside bound parameters, align Java/JDBC/DBMS column types, verify entity mappings and projections, and validate via integration tests against a compatible DBMS. When results look wrong, tracing each conversion boundary reveals the true root cause instead of guessing at JPQL or annotation tweaks.
