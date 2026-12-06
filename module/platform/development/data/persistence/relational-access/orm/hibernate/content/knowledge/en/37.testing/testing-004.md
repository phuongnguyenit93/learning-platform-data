# Checking Mappings for Numeric Types, Temporal Types, Enums, and Null Values

An entity can be saved successfully yet read back with a different value than originally assigned: `BigDecimal` loses scale, timestamps shift timezones, enums change meaning after adding a constant, or `null` turns into a default value because a field uses a primitive. These bugs rarely appear in unit tests that just instantiate Java objects and assert getters. They only surface when values traverse the full chain **Java type → Hibernate mapping → JDBC type → database column → JDBC result → Java type**.

Therefore, mapping tests must focus on **round trips through a real database or a dialect-compatible database**, not merely inspecting annotations or in-memory object states.

This lesson establishes a systematic testing methodology for four error-prone groups:

- **Numeric types:** integer ranges, `BigDecimal`, precision/scale, rounding, floating point.
- **Temporal types:** `LocalDate`, `LocalDateTime`, `Instant`, `OffsetDateTime`, timezone, DST, and fractional second precision.
- **Enums:** `ORDINAL`, `STRING`, `AttributeConverter`, enum evolution over time.
- **Nulls:** primitives/wrappers, SQL `NULL`, defaults, nullable constraints, converters, and SQL three-valued logic.

~~~text
Java value
    |
    v
JPA attribute / Hibernate mapping
    |
    v
JDBC type + driver
    |
    v
Database column + dialect
    |
    v
Stored value
    |
    v
JDBC ResultSet
    |
    v
Hibernate hydration / conversion
    |
    v
Java value after reload
~~~

**Core principle:** A valuable mapping test must write data, flush, close or clear the Persistence Context, and read back from the database under the exact transaction and dialect under verification. Only by comparing values after a round trip do you know what the mapping actually preserves.

> **Scope:** Java 17+, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, JDBC, and SQL databases form the illustrative context. Specific SQL types, timezone behaviors, precision, and driver conversions can vary across PostgreSQL, MySQL, SQL Server, Oracle, and H2. SQL examples use PostgreSQL when concrete syntax is required; adjust for your project's DBMS.

## 1. Learning Objectives

After this lesson, you can:

1. Design round-trip tests for numeric, temporal, enum, and nullable fields.
2. Distinguish Java types, JPA mappings, JDBC types, and physical database columns.
3. Verify `precision`, `scale`, overflow, rounding, and floating-point behavior.
4. Detect discrepancies in timezones, DST, timestamp precision, and time conversions.
5. Evaluate risks of `ORDINAL` and `STRING` enums as schemas/domains evolve.
6. Test `AttributeConverter` and custom mappings.
7. Distinguish Java `null`, SQL `NULL`, default values, and database constraints.
8. Write integration tests not masked by the first-level cache.
9. Choose a test database close enough to production to verify dialect/driver behavior.
10. Organize boundary tests, migration tests, and regression tests for mappings.

## 2. Why Are Java Unit Tests Not Enough?

A unit test:

~~~java
Product product = new Product();
product.setPrice(new BigDecimal("12.30"));

assertEquals(new BigDecimal("12.30"), product.getPrice());
~~~

only proves the setter/getter retains the assigned object. It does not check:

- Whether Hibernate binds `BigDecimal` as JDBC `DECIMAL` or another type.
- Whether the database column has scale 2 or scale 0.
- Whether the database rounds or rejects values exceeding precision.
- What scale the driver returns on `BigDecimal`.
- Whether converters are applied properly.
- Whether `null` values are stored as SQL NULL.
- Whether timestamps get normalized by timezone/session settings.

A mapping test must push data through the persistence layer:

~~~java
entityManager.persist(product);
entityManager.flush();
entityManager.clear();

Product reloaded = entityManager.find(Product.class, product.getId());
assertEquals(expected, reloaded.getPrice());
~~~

`flush()` forces pending SQL to execute; `clear()` forces the next load not to use the stale managed object in the first-level cache. To verify commit durability or cross-transaction behavior, use explicit transaction boundaries and new EntityManagers as shown in later sections.

## 3. Java Type → JDBC → SQL Type Matrix

Do not just look at a Java field and guess the database type. A useful mapping matrix:

| Java type | Common JDBC/SQL | What to test |
|---|---|---|
| `Integer` | INTEGER | Range and NULL |
| `Long` | BIGINT | Overflow and NULL |
| `BigInteger` | NUMERIC/DECIMAL per provider | Large precision |
| `BigDecimal` | DECIMAL/NUMERIC | Precision, scale, rounding |
| `Float` / `Double` | REAL/DOUBLE | Representation error |
| `Boolean` | BOOLEAN or DB equivalent | Dialect and NULL |
| `LocalDate` | DATE | Calendar date |
| `LocalTime` | TIME | Fractional precision |
| `LocalDateTime` | TIMESTAMP | Contains no zone/offset |
| `Instant` | Timestamp representation per provider/dialect | UTC and precision |
| `OffsetDateTime` | TIMESTAMP WITH TIME ZONE or normalized form | Offset/instant semantics |
| Enum | INTEGER or VARCHAR | Stability when changing enum |
| Nullable wrapper | Corresponding SQL type | SQL NULL round trip |

This table is a general guide, not a uniform contract across every Hibernate dialect and JDBC driver. Inspect the real schema via migrations/DDL or database metadata.

## 4. A Dedicated Entity for Mapping Tests

You can create a probe entity focused on data types:

~~~java
@Entity
@Table(name = "mapping_probe")
public class MappingProbe {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "quantity")
    private Integer quantity;

    @Column(name = "amount", precision = 19, scale = 4)
    private BigDecimal amount;

    @Column(name = "ratio")
    private Double ratio;

    @Column(name = "business_date")
    private LocalDate businessDate;

    @Column(name = "local_timestamp")
    private LocalDateTime localTimestamp;

    @Column(name = "occurred_at")
    private Instant occurredAt;

    @Column(name = "expires_at")
    private OffsetDateTime expiresAt;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", length = 30)
    private ProbeStatus status;

    @Column(name = "optional_note")
    private String optionalNote;

    // Constructors, getters and setters.
}
~~~

Enum:

~~~java
public enum ProbeStatus {
    NEW,
    PROCESSING,
    COMPLETED
}
~~~

This entity serves **integration testing**, not necessarily as a production domain entity. In real systems, mapping tests should target real entities or actual mapping modules so tests protect the deployed schema.

## 5. Inspecting the Physical Schema, Not Just Annotations

For example, an annotation:

~~~java
@Column(precision = 19, scale = 4)
private BigDecimal amount;
~~~

can affect Hibernate-generated DDL, yet when production uses Flyway/Liquibase or DBA-managed schemas, annotations do not automatically alter existing columns.

PostgreSQL schema example:

~~~sql
CREATE TABLE mapping_probe (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    quantity INTEGER,
    amount NUMERIC(19, 4),
    ratio DOUBLE PRECISION,
    business_date DATE,
    local_timestamp TIMESTAMP,
    occurred_at TIMESTAMP WITH TIME ZONE,
    expires_at TIMESTAMP WITH TIME ZONE,
    status VARCHAR(30),
    optional_note VARCHAR(200)
);
~~~

In tests, confirm:

- Migrations created the right types.
- Precision/scale match.
- Nullability matches.
- Defaults match.
- Enum column length is sufficient.
- Timestamp columns have the right semantics.
- Indexes/constraints do not inadvertently alter mapping behavior.

Do not use `ddl-auto=create` as proof that production migrations are right if production runs schema migrations independently.

## 6. What Do @Column precision and scale Mean?

With decimals:

~~~java
@Column(precision = 19, scale = 4)
private BigDecimal amount;
~~~

- `precision`: total number of significant digits stored.
- `scale`: number of digits to the right of the decimal point.
- With `NUMERIC(19,4)`, at most 19 digits total, of which 4 digits follow the decimal point.
- The integer part has at most 15 digits in standard decimal models.

Valid example at the decimal limit:

~~~text
123456789012345.6789
~~~

Values exceeding precision or scale may be rejected or rounded by the database depending on DBMS/configuration. Never assume all DBs handle them identically.

## 7. BigDecimal Scale Needs Verification

Java:

~~~java
BigDecimal a = new BigDecimal("12.3");
BigDecimal b = new BigDecimal("12.30");

System.out.println(a.equals(b));       // false
System.out.println(a.compareTo(b));    // 0
~~~

`equals()` compares both numerical value and scale; `compareTo()` compares numerical value.

A `NUMERIC(19,4)` database column can return values with scale 4, such as `12.3000`, even if the app wrote `12.3`. When testing:

- If business logic requires numerical equality, use `compareTo() == 0` or an appropriate AssertJ comparator.
- If business logic requires canonical scale, check `scale()` separately.
- If currency format requires exactly 2 digits, enforce rounding/normalization at the domain boundary.
- Do not force scale with `stripTrailingZeros()` if downstream contracts require fixed scale.

Round-trip test:

~~~java
BigDecimal expected = new BigDecimal("12.3456");

entityManager.persist(probe);
entityManager.flush();
entityManager.clear();

MappingProbe reloaded =
    entityManager.find(MappingProbe.class, probeId);

assertEquals(0, expected.compareTo(reloaded.getAmount()));
~~~

If exact scale is needed:

~~~java
assertEquals(4, reloaded.getAmount().scale());
~~~

Confirm scale behavior against the actual database/driver; providers may normalize representations.

## 8. Testing Precision Boundaries

With `NUMERIC(19,4)`, test these values:

| Value | Purpose |
|---|---|
| `0` | Zero |
| `0.0001` | Smallest at scale 4 |
| `999999999999999.9999` | Positive limit boundary |
| `-999999999999999.9999` | Negative limit |
| `123.4500` | Exact scale |
| `123.45678` | Scale exceeding 4 |
| `1000000000000000.0000` | Precision exceeding limit |
| `null` | Nullable mapping |

Tests should explicitly document expected behavior per DBMS: **round, truncate, or reject**. For money and financial data, do not rely on implicit database rounding to enforce business rules; normalize via `setScale(scale, RoundingMode)` before persisting.

Example:

~~~java
BigDecimal normalized = input.setScale(
    4,
    RoundingMode.HALF_UP
);
~~~

If integer precision is exceeded, validation/domain code should produce a meaningful error before the DB throws an exception.

## 9. Do Not Use double for Money

Example:

~~~java
double total = 0.1 + 0.2;
System.out.println(total); // often prints 0.30000000000000004
~~~

IEEE 754 floating point represents values in binary; many decimal fractions cannot be represented exactly.

For monetary amounts:

~~~java
BigDecimal total =
    new BigDecimal("0.10")
        .add(new BigDecimal("0.20"));
~~~

Do not initialize with `new BigDecimal(0.1)` when exact decimal literals are desired. Use Strings, `BigDecimal.valueOf()` with awareness of its semantics, or parse decimal inputs.

Testing `Double` is still needed if the domain genuinely uses measurement/scientific values: use an appropriate tolerance instead of exact `equals()` for floating-point math.

## 10. Integer Range and Overflow

Java types have limits:

| Type | Min | Max |
|---|---:|---:|
| `Byte` | -128 | 127 |
| `Short` | -32,768 | 32,767 |
| `Integer` | -2,147,483,648 | 2,147,483,647 |
| `Long` | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |

If the DB column is BIGINT yet the Java field is Integer, values larger than `Integer.MAX_VALUE` cannot round-trip safely.

Conversely, Java Long mapped to DB INTEGER risks overflow/truncation/rejection.

Boundary tests should verify:

- Min/max Java values.
- Min/max DB column values.
- Values immediately below/at/above boundaries.
- Null if wrapper.
- Legacy data exceeding range after mapping changes.

Do not test only small numbers like 1 or 42; those values fail to catch mismatched type widths.

## 11. Testing BigInteger and NUMERIC

`BigInteger` suits very large integers, yet the DB column must have enough precision:

~~~java
@Column(precision = 38, scale = 0)
private BigInteger externalSequence;
~~~

Databases have their own precision limits. One DB may support larger NUMERIC precision than another. The JDBC driver/provider also determines the Java representation when reading.

If data exceeds BIGINT yet still requires SQL sorting/comparison, use `NUMERIC/DECIMAL` with suitable precision and check query operators/index behavior.

## 12. Boolean Mapping and NULL

~~~java
@Column(name = "enabled")
private Boolean enabled;
~~~

`Boolean` can hold `true`, `false`, or `null`. Conversely:

~~~java
private boolean enabled;
~~~

primitives only have true/false; if a SQL NULL column hydrates into a primitive, behavior can throw an error or produce an unrepresentable value per mapping/provider. Never design a nullable DB column for a primitive field.

Check:

- `true` round trip.
- `false` round trip.
- `null` round trip if column is nullable.
- Default when INSERT omits the column.
- Database check constraint.
- Whether the dialect uses native BOOLEAN or another representation.

Do not use `@Column(nullable=false)` as a substitute for a database NOT NULL constraint if schemas are managed independently.

## 13. Testing Java null and SQL NULL

With a wrapper:

~~~java
@Column(name = "quantity")
private Integer quantity;
~~~

Null round trip:

~~~java
probe.setQuantity(null);

entityManager.persist(probe);
entityManager.flush();
entityManager.clear();

MappingProbe reloaded =
    entityManager.find(MappingProbe.class, probe.getId());

assertNull(reloaded.getQuantity());
~~~

To prove the real database stored NULL, query the scalar directly:

~~~java
Object raw = entityManager.createNativeQuery(
    "select quantity from mapping_probe where id = :id"
)
.setParameter("id", probe.getId())
.getSingleResult();

assertNull(raw);
~~~

Native queries must use physical column/table names and match the DB. Asserting the Java field after persist without clearing the context does not prove a JDBC/database round trip.

## 14. NULL Differs from a Default Value

Different states:

- Application passes `null`.
- Application does not assign the field.
- Java primitive field defaults to 0/false.
- Database column has a `DEFAULT`.
- INSERT omits the column.
- INSERT binds SQL NULL.
- Database trigger modifies the value.
- Entity callback/auditing assigns a value before persist.

Example:

~~~sql
CREATE TABLE invoice (
    id BIGINT PRIMARY KEY,
    retry_count INTEGER DEFAULT 0
);
~~~

If Hibernate explicitly INSERTs `retry_count = NULL`, the database default is usually **not applied**. Defaults usually only apply when the column is omitted from INSERT or `DEFAULT` syntax is used, depending on the DB.

Never assume `null` means "use the DB default." Inspect generated SQL and schema defaults.

## 15. @Column(nullable=false) Is Not a Runtime Null Guard

~~~java
@Column(nullable = false)
private String name;
~~~

`nullable=false` is primarily mapping/DDL metadata and may participate in validation depending on integration. It does not guarantee all write paths are rejected before SQL.

To enforce data integrity, the schema should have:

~~~sql
name VARCHAR(200) NOT NULL
~~~

Test:

1. Persist entity with `name=null`.
2. Flush.
3. Identify whether the error comes from Bean Validation, Hibernate, JDBC, or DB constraint.
4. Verify transaction rollback.
5. Re-read in a new transaction if needed.

Do not simply assert "an exception occurred" without knowing which constraint layer is responsible if that matters for API/error handling.

## 16. SQL Three-Valued Logic

SQL has three logical outcomes: TRUE, FALSE, and UNKNOWN.

~~~sql
NULL = 5          -- UNKNOWN
NULL <> 5         -- UNKNOWN
NULL IS NULL      -- TRUE
NULL IS NOT NULL  -- FALSE
~~~

Therefore:

~~~sql
WHERE status <> 'DELETED'
~~~

does not return rows where `status IS NULL`. `WHERE` retains only rows whose predicate evaluates to TRUE; both FALSE and UNKNOWN are filtered out.

Nullable mapping tests must verify both **null round trips** and **query semantics with null**, because they are separate concerns.

## 17. IS NULL and parameter = NULL Are Not Equivalent

Wrong when searching for NULL rows:

~~~sql
WHERE optional_note = NULL
~~~

Right:

~~~sql
WHERE optional_note IS NULL
~~~

In JPQL:

~~~java
select p from MappingProbe p
where p.optionalNote is null
~~~

If using parameters, branch explicitly for null:

~~~java
if (note == null) {
    // Query IS NULL
} else {
    // Query = :note
}
~~~

Do not assume `column = :parameter` with a null parameter behaves like `IS NULL`.

## 18. Primitives, Wrappers, and Optional

| Java declaration | Can represent NULL? | Common usage |
|---|---|---|
| `int` | No | Required value, has primitive default |
| `Integer` | Yes | Nullable numeric |
| `boolean` | No | Required value |
| `Boolean` | Yes | Tri-state if domain requires |
| `long` | No | Required ID/value |
| `Long` | Yes | Nullable numeric/reference |
| `Optional<T>` entity field | Avoid as default mapping | Optional at API/service boundary |

Do not use `Optional` fields in entities indiscriminately to replace wrappers. Standard JPA entity mappings fit nullable reference fields; use `Optional<T>` in return types/service APIs where appropriate.

## 19. What Is AttributeConverter?

`AttributeConverter<X,Y>` converts a Java domain type X into a basic database representation Y:

~~~java
@Converter
public class CurrencyCodeConverter
        implements AttributeConverter<CurrencyCode, String> {

    @Override
    public String convertToDatabaseColumn(CurrencyCode value) {
        return value == null ? null : value.code();
    }

    @Override
    public CurrencyCode convertToEntityAttribute(String value) {
        return value == null ? null : new CurrencyCode(value);
    }
}
~~~

Entity:

~~~java
@Convert(converter = CurrencyCodeConverter.class)
@Column(name = "currency_code", length = 3)
private CurrencyCode currency;
~~~

Tests must check both directions:

- Domain object → database code.
- Database code → domain object.
- Null input.
- Unknown/invalid code.
- Legacy code.
- Case/whitespace normalization if the converter performs it.

## 20. Null Behavior of AttributeConverter

JPA providers do not necessarily invoke converters for null attributes; per the JPA contract, null values are handled as null in the database representation rather than necessarily going through conversion logic. Thus converters should not rely on receiving null to generate default business values.

A converter should still handle null safely even if the provider bypasses calling it in that case:

~~~java
@Override
public String convertToDatabaseColumn(CurrencyCode value) {
    if (value == null) {
        return null;
    }
    return value.code();
}
~~~

Test null round trips at the EntityManager/DB level, not merely by invoking converter methods directly.

If a default currency is wanted, put the default in a domain factory/service or explicit schema policy; do not rely on an assumption that a converter turns null into a default across every provider.

## 21. Converters and Enum Mapping

Do not combine `@Enumerated` and `@Convert` on the same attribute in conflicting ways. If an enum is stored via a converter into a stable code, the converter is the primary mapping mechanism.

Example:

~~~java
public enum OrderState {
    PENDING("P"),
    PAID("S"),
    CANCELLED("X");

    private final String code;

    OrderState(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static OrderState fromCode(String code) {
        return Arrays.stream(values())
            .filter(v -> v.code.equals(code))
            .findFirst()
            .orElseThrow(() ->
                new IllegalArgumentException("Unknown state: " + code)
            );
    }
}
~~~

~~~java
@Converter
public class OrderStateConverter
        implements AttributeConverter<OrderState, String> {

    @Override
    public String convertToDatabaseColumn(OrderState value) {
        return value == null ? null : value.code();
    }

    @Override
    public OrderState convertToEntityAttribute(String code) {
        return code == null ? null : OrderState.fromCode(code);
    }
}
~~~

This converter lets you rename Java enum constants without necessarily changing DB codes, though code values remain a schema contract requiring migrations/tests.

## 22. EnumType.ORDINAL Risks on Reordering

~~~java
@Enumerated(EnumType.ORDINAL)
private OrderStatus status;
~~~

Stored values are 0-based enum positions:

~~~java
enum OrderStatus {
    NEW, PAID, SHIPPED
}
~~~

| Enum | Ordinal |
|---|---:|
| NEW | 0 |
| PAID | 1 |
| SHIPPED | 2 |

If `CANCELLED` is later inserted in the middle:

~~~java
enum OrderStatus {
    NEW, PAID, CANCELLED, SHIPPED
}
~~~

`SHIPPED` shifts from ordinal 2 to 3. Old data storing 2 will now hydrate as CANCELLED. This is a serious data corruption bug that tests merely round-tripping current enum values can miss.

**Do not reorder or insert enum constants between already persisted values when using ORDINAL** without a controlled migration.

## 23. EnumType.STRING Is More Stable Than Ordinal Yet Still a Contract

~~~java
@Enumerated(EnumType.STRING)
@Column(length = 30)
private OrderStatus status;
~~~

The DB stores the constant name, e.g., `SHIPPED`.

Pros:

- Reordering enum constants does not alter stored data.
- Adding new constants does not shift old ordinals.
- Readable in SQL/admin tools.

Risks:

- Renaming `SHIPPED` to `DISPATCHED` requires a migration.
- Deleting a constant still present in old data can cause hydration failures.
- Column length must be sufficient.
- Case/collation must be consistent.
- External consumers/reporting also depend on these strings.

`STRING` is usually easier to maintain than `ORDINAL`, yet does not make the enum schema immutable.

## 24. Testing Enum Round Trips

~~~java
@Test
void enumStringRoundTrips() {
    probe.setStatus(ProbeStatus.PROCESSING);

    entityManager.persist(probe);
    entityManager.flush();
    entityManager.clear();

    MappingProbe reloaded =
        entityManager.find(MappingProbe.class, probe.getId());

    assertEquals(
        ProbeStatus.PROCESSING,
        reloaded.getStatus()
    );
}
~~~

Besides round trips, inspect the database value:

~~~sql
SELECT status
FROM mapping_probe
WHERE id = ?;
~~~

With `EnumType.STRING`, the expected value is the exact constant name (unless using a converter/custom mapping). With `ORDINAL`, the expected value is the numeric index. Cross-checking with SQL catches unintended mapping annotations.

## 25. Testing Enum Migrations and Legacy Data

A test can insert an old code directly:

~~~sql
INSERT INTO mapping_probe(id, status)
VALUES (9001, 'LEGACY_PENDING');
~~~

Then load the entity and verify the intended behavior:

- Converter maps legacy code to current state.
- Migration converts old codes to new codes.
- Unknown code is rejected with a meaningful exception.
- Unknown code is retained in an open representation if forward compatibility is needed.

Do not let an enum converter throw cryptic exceptions in production without a migration/runbook for old data.

## 26. Enum Column Length and Collation

With STRING mapping:

~~~java
@Column(length = 30)
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

If an enum constant exceeds column length, inserts may be rejected/truncated depending on database/configuration.

Check:

- Longest constant value.
- Case sensitivity.
- Column collation.
- Check constraints for allowed values.
- Schema migrations when adding constants.
- Whether downstream systems parse the same values.

A PostgreSQL check constraint:

~~~sql
ALTER TABLE orders
ADD CONSTRAINT ck_orders_status
CHECK (status IN ('NEW', 'PAID', 'SHIPPED', 'CANCELLED'));
~~~

When adding an enum state, the migration must update the constraint before the application writes the new value.

## 27. LocalDate Maps to DATE

`LocalDate` represents a calendar date without time of day or timezone:

~~~java
@Column(name = "business_date")
private LocalDate businessDate;
~~~

Example:

~~~java
LocalDate expected = LocalDate.of(2026, 11, 15);
~~~

Database DATE stores only year-month-day. Round-trip test:

~~~java
assertEquals(expected, reloaded.getBusinessDate());
~~~

Do not convert `LocalDate` into `Instant` using a default timezone and expect the value to remain unchanged. A calendar date in Tokyo and a calendar date in New York are calendar-date concepts, not the same instant.

Test leap days, month/year ends, and date boundaries if the domain has calendar rules.

## 28. LocalTime Maps to TIME

`LocalTime` represents a time of day without date or timezone:

~~~java
@Column(name = "opening_time")
private LocalTime openingTime;
~~~

Test:

- Whole hours.
- Values with nanoseconds/fractional seconds.
- `LocalTime.MIDNIGHT`.
- End-of-day values.
- Database TIME precision.
- Driver truncation/rounding of fractional seconds.

Some DBs have TIME WITH TIME ZONE, yet Java `LocalTime` carries no offset; do not use it to store an absolute point in time.

## 29. LocalDateTime Contains No Timezone

~~~java
@Column(name = "local_timestamp")
private LocalDateTime localTimestamp;
~~~

`LocalDateTime` is simply a calendar date + time, e.g., `2026-11-15T09:30`. It **does not say** whether it is UTC, Asia/Ho_Chi_Minh, or America/New_York.

Use it when the domain truly deals with local wall-clock times, such as store opening hours at a physical location or appointments paired with a separately managed timezone.

Do not use `LocalDateTime` to represent system-wide event timestamps when a unique instant across services is needed. In that case consider `Instant` and a UTC convention.

## 30. Instant Represents a Point on the Timeline

~~~java
@Column(name = "occurred_at")
private Instant occurredAt;
~~~

`Instant` is a point on the UTC timeline with no zone ID or local offset.

Tests should compare:

~~~java
assertEquals(expectedInstant, reloaded.getOccurredAt());
~~~

However, database timestamps have finite precision. If the DB keeps only microseconds, an `Instant` with nanoseconds may be rounded/truncated. Expected values must therefore be normalized to the chosen precision, or DB/driver rounding rules tested separately.

Do not assert nanosecond equality if the physical column cannot store nanosecond precision.

## 31. OffsetDateTime and TIMESTAMP WITH TIME ZONE

~~~java
@Column(name = "expires_at")
private OffsetDateTime expiresAt;
~~~

`OffsetDateTime` carries a local date-time and a UTC offset, e.g., `2026-11-15T09:00+07:00`.

However, database `TIMESTAMP WITH TIME ZONE` does not always preserve the original timezone name or original offset verbatim. PostgreSQL `timestamptz` stores an instant and displays it in the session timezone; it does not retain `Asia/Ho_Chi_Minh` as a zone identity.

Therefore decide what to test:

- Same **instant** after round trip?
- Same original **offset**?
- Same local wall-clock representation?
- Same named ZoneId?

If you need to keep a zone ID like `Asia/Ho_Chi_Minh`, store the zone ID in a separate column. Do not infer it from `OffsetDateTime` after DB normalization.

## 32. ZonedDateTime and ZoneId

`ZonedDateTime` carries local date-time, offset, and `ZoneId`, e.g., `Europe/Paris`. Hibernate has timezone storage strategies depending on dialect/configuration, such as storing a native timezone type if supported by the DB or normalizing to UTC.

Exact behavior depends on Hibernate version and settings like `hibernate.timezone.default_storage`/dialect support.

If business logic needs to reconstruct future local schedules (e.g., weekly meetings at 09:00 in a city), storing only an instant is insufficient. Usually store:

- Local date/time or recurrence rule.
- Zone ID such as `Europe/Paris`.
- Policy for handling DST gaps/overlaps.
- Resolved instant for an occurrence if auditing is needed.

Test `ZonedDateTime` with exact object equality only when the mapping is designed to preserve that zone semantics; if the DB stores only the instant, test instant equality and the zone ID column separately.

## 33. Timezones of JVM, JDBC, and Database

There are multiple independent timezones:

1. JVM default timezone.
2. Hibernate JDBC timezone configuration.
3. JDBC driver connection/session timezone.
4. Database server/session timezone.
5. User's/business location's timezone.
6. Zone ID stored in data (if any).

A test passing on a UTC laptop can fail in a production container using another timezone and return shifted timestamps.

Set test timezones explicitly and verify both JDBC and database configs. For example, Hibernate can configure the JDBC timezone:

~~~properties
hibernate.jdbc.time_zone=UTC
~~~

This property affects how Hibernate binds/extracts certain temporal values via JDBC. It does not turn `LocalDateTime` into `Instant` and does not store `ZoneId` automatically.

## 34. PostgreSQL Timestamp Semantics

PostgreSQL distinguishes:

- `timestamp without time zone`: local date-time, no timezone.
- `timestamp with time zone` (`timestamptz`): represents an instant; inputs with offsets are converted, outputs follow session timezone.

Example:

~~~sql
CREATE TABLE time_probe (
    local_value TIMESTAMP,
    instant_value TIMESTAMPTZ
);
~~~

The two columns are not equivalent. When inserting `2026-11-15 09:00:00+07`, `timestamptz` represents the same instant as `2026-11-15 02:00:00Z`; `timestamp` does not keep that offset as part of the value.

Tests should explicitly set the session timezone or compare normalized instants, avoiding unintended assertions on session-formatted strings.

## 35. DST Gaps and Overlaps

Timezones can shift clocks for Daylight Saving Time. A local time may:

- Not exist (gap): clock jumps from 01:59 to 03:00, so 02:30 does not exist.
- Occur twice (overlap): clock falls back, so 01:30 corresponds to two distinct instants.

ZoneId example:

~~~java
ZoneId zone = ZoneId.of("Europe/Paris");
LocalDateTime local = LocalDateTime.of(2026, 3, 29, 2, 30);
List<ZoneOffset> offsets =
    zone.getRules().getValidOffsets(local);
~~~

At a gap, the list can be empty. At an overlap, there can be two offsets.

Do not test timezones using a fixed `+07:00` offset and assume DST was tested. If the application schedules in DST regions, add tests for gaps/overlaps and business resolution rules.

## 36. Fractional Seconds Precision

Java `Instant` has nanoseconds; database columns typically have lower precision.

PostgreSQL example:

~~~sql
occurred_at TIMESTAMP(6) WITH TIME ZONE
~~~

stores microsecond precision. A value with extra nanoseconds may be normalized on write.

Create a helper for the precision promised by the schema:

~~~java
static Instant toMicros(Instant value) {
    return value.truncatedTo(ChronoUnit.MICROS);
}
~~~

This is an illustrative truncation helper. If the DB rounds instead of truncating, the helper must match the chosen policy. Do not silently truncate in tests if the production contract requires rounding; test real behavior.

## 37. Testing Temporal Boundaries

A useful set of test values:

- Epoch and points before/after epoch.
- Midnight.
- End of day `23:59:59...`.
- Leap day.
- End of month and end of year.
- Fractional seconds at 0/3/6/9 digits.
- Positive and negative offsets.
- Same instant with two different offsets.
- DST gaps/overlaps for relevant ZoneIds.
- Dates/times near database supported limits.

Do not call `Instant.now()` and assert exact equality if precision is lost or execution time shifts. Use fixed clocks/values or explicit normalization.

## 38. Clock Injection Stabilizes Tests

Do not scatter `Instant.now()` calls inside domain/services when exact time testing is needed. Inject `Clock`:

~~~java
@Configuration
class TimeConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
~~~

In tests:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-11-15T02:00:00Z"),
    ZoneOffset.UTC
);
~~~

Services use `Instant.now(clock)`. This makes persisted timestamps deterministic and boundary conditions easy to check.

`Clock` controls Java time; it does not automatically control database-evaluated `CURRENT_TIMESTAMP`. If mappings/queries rely on the DB clock, configure the DB/test or assert within a tolerance window.

## 39. Null and Temporal Values

Temporal fields are frequently nullable:

~~~java
@Column(name = "cancelled_at")
private Instant cancelledAt;
~~~

Meanings might be:

- Not cancelled yet.
- Not applicable.
- Time unknown.
- Legacy data missing.

Do not use a fake sentinel timestamp like `1970-01-01` instead of null unless the domain explicitly defines a sentinel. Queries must use:

~~~java
where p.cancelledAt is null
~~~

If business logic must distinguish "unknown" from "not applicable," a single nullable timestamp may not suffice; use an explicit status or suitable embedded value object.

## 40. Null in BigDecimal and Enums

`BigDecimal amount = null` differs from `BigDecimal.ZERO`. `OrderStatus status = null` differs from `OrderStatus.NEW`.

Do not auto-assign defaults in entity constructors if null carries distinct business meaning. Conversely, if a field is mandatory, enforce it via:

- Domain validation.
- Bean Validation like `@NotNull`.
- Database `NOT NULL`.
- Tests proving each layer.

If using a nullable enum status to mean "uninitialized," define it explicitly. For workflow state machines, an explicit initial state is usually safer than null.

## 41. Bean Validation and Database Constraints

~~~java
@NotNull
@Column(nullable = false)
private BigDecimal amount;
~~~

The two annotations play different roles:

- `@NotNull`: Bean Validation, if validation integration is enabled and lifecycle validation triggers.
- `@Column(nullable=false)`: ORM schema/mapping metadata.
- Database `NOT NULL`: final DB enforcement for all writers.

A native SQL/JDBC writer can bypass Bean Validation. Tests must therefore establish where the invariant is guaranteed.

With decimals:

~~~java
@Digits(integer = 15, fraction = 4)
private BigDecimal amount;
~~~

`@Digits` checks digit limits per Bean Validation; DB precision/scale must still align. Rounding policy is a separate domain decision.

## 42. DDL Generation and Schema Migrations

In production projects, schemas are normally managed via Flyway/Liquibase. Mapping annotations do not necessarily create or modify columns.

A migration test should:

1. Initialize an empty database of the exact engine/version.
2. Run all migrations.
3. Boot Hibernate with appropriate schema validation.
4. Check columns/types/precision/scale/nullability/defaults/constraints.
5. Run round-trip tests.
6. Test migration upgrades from an old schema containing data.
7. Confirm old enum values are still readable after deployment.

`hibernate.hbm2ddl.auto=validate` can catch certain mapping/schema mismatches, yet does not replace data tests or verify full conversion semantics.

## 43. Why Is H2 Not Always Enough?

H2 is useful for fast tests, yet differs from PostgreSQL/MySQL/SQL Server/Oracle in:

- SQL types and DDL.
- Decimal rounding/overflow behavior.
- Timestamp/timezone semantics.
- Enum/boolean representations.
- Identifier generation.
- Collation/case sensitivity.
- JSON/native functions.
- Constraint enforcement.
- JDBC driver conversions.

If a bug only manifests on the production DB, an H2-only test suite can miss it.

Use Testcontainers or a database instance matching the production engine/version for dialect-dependent mappings. H2 can still be used for unit/integration tests that do not depend on DB-specific semantics.

## 44. Testcontainers for a Real Database

PostgreSQL Testcontainers example (API depends on version):

~~~java
@Testcontainers
@DataJpaTest
class MappingProbePostgresTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Configure datasource to use container,
    // run migrations, then exercise EntityManager.
}
~~~

In Spring Boot, wiring the datasource can use `@DynamicPropertySource` or `@ServiceConnection` depending on Spring Boot/Testcontainers version.

Key points:

- Container version should closely match production.
- Use real migrations.
- Check driver version.
- Do not use auto-generated schemas instead of migrations if production migrations are the source of truth.
- Close containers/clean state properly per lifecycle.
- Separate tests by dialect if the application supports multiple DBMSs.

## 45. Round-Trip Tests via Flush and Clear

A fundamental pattern:

~~~java
@Test
void persistsAndReloadsMappingValues() {
    MappingProbe probe = new MappingProbe();
    probe.setAmount(new BigDecimal("123.4500"));
    probe.setBusinessDate(LocalDate.of(2026, 11, 15));
    probe.setStatus(ProbeStatus.PROCESSING);

    entityManager.persist(probe);
    entityManager.flush();

    Long id = probe.getId();
    entityManager.clear();

    MappingProbe reloaded =
        entityManager.find(MappingProbe.class, id);

    assertEquals(
        0,
        new BigDecimal("123.4500")
            .compareTo(reloaded.getAmount())
    );
    assertEquals(
        LocalDate.of(2026, 11, 15),
        reloaded.getBusinessDate()
    );
    assertEquals(
        ProbeStatus.PROCESSING,
        reloaded.getStatus()
    );
}
~~~

The critical step is capturing the ID before clearing and reloading after clearing. When using generated IDs, ensure the ID has been assigned at that point; IDENTITY may require an early INSERT.

## 46. Flush/Clear Does Not Prove Commit

`flush()` sends SQL within the transaction, `clear()` detaches entities. A Spring test method may still be running inside a transaction that rolls back at test end.

When verifying a **real commit and reading from a new transaction**:

- Do not let an outer test transaction accidentally wrap the service commit.
- Use `TransactionTemplate` to commit fixtures/scenarios intentionally.
- End the old EntityManager.
- Open a new transaction/EntityManager to read.
- `@Commit` or non-transactional tests can be used depending on the framework, provided cleanup is understood.

Separate rollback tests are equally important: a successful flush followed by rollback must leave no committed row.

## 47. First-Level Cache Can Mislead Tests

Wrong example:

~~~java
entityManager.persist(probe);
entityManager.flush();

MappingProbe same =
    entityManager.find(MappingProbe.class, probe.getId());

assertSame(probe, same);
~~~

This test only proves the identity map works. It does not prove the database saved and read back properly.

To verify mappings:

~~~java
entityManager.flush();
entityManager.clear();

MappingProbe reloaded =
    entityManager.find(MappingProbe.class, id);
~~~

If L2 cache/query cache is enabled, disable it in tests or evict caches intentionally to guarantee testing a database round trip. Still maintain separate cache tests if caching is part of production architecture.

## 48. Testing Raw JDBC Representations

When confirming JDBC/database values, use `JdbcTemplate` or native queries:

~~~java
Map<String, Object> row = jdbcTemplate.queryForMap(
    "select amount, status, business_date from mapping_probe where id = ?",
    id
);
~~~

Assertions can verify:

- Which class (`BigDecimal`/date/timestamp) the JDBC driver returns.
- Exact stored enum code.
- SQL NULL returned as Java null.
- Timestamp/offset representation per DB session.
- Precision after DB storage.

Avoid tests depending on unstable implementation classes if the contract only specifies values. If checking raw types, pin DB/driver versions and document it as a driver-specific test.

## 49. Parameterized Boundary Tests

JUnit parameterized tests can exercise multiple values:

~~~java
@ParameterizedTest
@ValueSource(strings = {
    "0.0000",
    "1.0000",
    "999999999999999.9999",
    "-999999999999999.9999"
})
void decimalValuesRoundTrip(String text) {
    BigDecimal value = new BigDecimal(text);
    // Persist, flush, clear, reload, assert.
}
~~~

Add separate cases beyond boundaries with expected failure/rounding per database. Do not mix valid and invalid cases in one test without defining transaction cleanup between invocations.

## 50. Property-Based Testing for Mappings

For decimals or timestamps, property-based tests can generate many values within the supported domain:

- Decimals within precision/scale.
- Integers within DB range.
- Instants normalized to column precision.
- Enum values from the supported set.
- Nulls injected at an intentional rate.

A desired property can be:

~~~text
decode(encode(value)) == normalize(value)
~~~

where `normalize()` expresses the chosen semantics, such as truncating `Instant` to microseconds or normalizing `BigDecimal` scale. Do not assert `roundTrip(value) == value` if the database contract does not preserve exact raw form.

For DB integration tests, keep example counts reasonable so suites remain stable; run deeper fuzz/property tests in a separate pipeline if needed.

## 51. Ensuring Timezone Tests Do Not Depend on Host Machine

Configuring the test JVM:

~~~text
-Duser.timezone=UTC
~~~

helps reduce test variability, yet does not replace verifying database session timezones and JDBC configuration.

Create tests with:

- UTC JVM.
- UTC DB session timezone.
- Another timezone with DST if used by the domain.
- Different offsets for the same instant.
- Unzoned `LocalDateTime`.

If a test must verify application behavior under a different JVM timezone, run a forked test process with that specific timezone or an explicit test profile. Never mutate the global timezone in parallel tests as it affects other threads.

## 52. Migration Tests When Changing Column Types

For example, changing `status` from integer ordinal to varchar string. This is a **data migration**, not merely changing an annotation.

Process:

1. Identify the old ordinal mapping and old enum order.
2. Write a migration translating numeric values to exact codes/names.
3. Check for values outside the known set.
4. Deploy with cross-version compatibility if using rolling deployments.
5. Switch code mappings to STRING/converter at the right stage.
6. Test rollback/forward migration strategies.
7. Do not drop the legacy column before all instances have switched.

Migration tests need a database containing **old-version data**, not just creating a fresh schema from scratch.

## 53. Logging SQL and Bind Parameters

Hibernate 6 has commonly used loggers:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Used to inspect:

- Column types/placeholder positions in SQL.
- Whether INSERT binds null or omits columns.
- How decimal/timestamp values are bound.
- Whether enums store ordinals/strings/custom codes.
- Any casts or dialect syntax in generated SQL.

Bind logs can expose PII, financial amounts, or private content. Only enable in tests with synthetic data, or enforce clear redaction/access/retention controls. Never enable TRACE globally in production as a default measure.

## 54. Testing DB Constraints and Exception Translation

When persisting values exceeding precision or NULL into a NOT NULL column, errors can occur:

- During Bean Validation before SQL.
- During Hibernate flush.
- On JDBC `executeUpdate`.
- When the database checks the constraint.
- At transaction commit for some deferred constraints.

Tests should verify:

- Exception class/wrapped cause at the application layer.
- Constraint name if needed for classification.
- Transaction rollback.
- Persistence context is not reused after an exception when no longer safe.
- API returns an appropriate error code without leaking raw SQL/DB internals.

Do not assert full DB error messages if messages vary across driver versions; prefer stable exception types/constraint metadata.

## 55. Default Values Need Separate Tests

Example:

~~~sql
CREATE TABLE probe (
    id BIGINT PRIMARY KEY,
    retry_count INTEGER NOT NULL DEFAULT 0
);
~~~

Three distinct operations:

1. INSERT omitting `retry_count` → DB default can apply.
2. INSERT `retry_count = 0` → stores 0.
3. INSERT `retry_count = NULL` → fails due to NOT NULL, does not auto-apply default.

Hibernate may issue INSERTs containing all mapped columns. `@DynamicInsert` (Hibernate-specific) can omit null-valued fields from INSERT in certain mappings, allowing DB defaults to fire, though it alters SQL shapes and needs careful testing.

Do not rely on DB defaults as business defaults without testing generated SQL and the real schema.

## 56. Boolean Converters and Legacy Representations

A legacy DB may store booleans as `Y/N`:

~~~java
@Converter
public class YesNoConverter
        implements AttributeConverter<Boolean, String> {

    @Override
    public String convertToDatabaseColumn(Boolean value) {
        if (value == null) return null;
        return value ? "Y" : "N";
    }

    @Override
    public Boolean convertToEntityAttribute(String value) {
        if (value == null) return null;
        return switch (value) {
            case "Y" -> true;
            case "N" -> false;
            default -> throw new IllegalArgumentException(
                "Unknown flag: " + value
            );
        };
    }
}
~~~

Test `Y`, `N`, NULL, and invalid legacy codes. If the converter only accepts `Y/N` while the DB contains `y`, `n`, spaces, or other old values, decide explicitly whether to normalize or reject.

A converter does not replace a DB CHECK constraint when multiple applications write data.

## 57. Schema Precision and Scale Can Differ Between Test and Production

For instance, H2 auto-generating schema from annotations may differ from real PostgreSQL migrations. When testing `NUMERIC(19,4)`:

- Use production migrations.
- Inspect column metadata.
- Write boundary values.
- Read raw JDBC values.
- Verify DB rounding/errors.
- Compare behavior across driver versions if needed.

Do not just assert Hibernate `SessionFactory` boots cleanly; schema validation does not ensure all numeric edge cases behave as business expects.

## 58. Testing Custom Mappings Bidirectionally

An `AttributeConverter` may round-trip in one direction yet fail in reverse:

- A DB code no longer exists in the enum.
- Strings are trimmed/lowercased inconsistently.
- Nulls unexpectedly become defaults.
- Decimal text parses according to locale.
- Date formatting depends on JVM locale.
- Custom binary/JSON representations change version.

Test the converter directly for pure logic, then test the converter integrated via EntityManager/JDBC to confirm Hibernate actually applies it.

Especially with numeric strings, use `BigDecimal(String)` and a fixed locale; never parse `"1,25"` with an uncontrolled default locale.

## 59. Mapping Test Checklist by Data Type

| Group | Boundary cases | Check after reload |
|---|---|---|
| Integer | Min, max, out of range | Exact value or expected DB error |
| BigDecimal | Max precision, max scale, rounding | Numerical value and scale |
| Float/Double | 0.1, 0.2, large/small values | Tolerance/precision |
| Boolean | true, false, null | SQL type/value |
| LocalDate | Leap day, month/year boundary | Calendar date |
| LocalTime | Midnight, fractional seconds | Precision |
| LocalDateTime | Boundary/fractional precision | Local fields, no assumed zone |
| Instant | Epoch, offsets, nanoseconds | Same instant after normalization |
| OffsetDateTime | Same instant, different offsets | Instant vs. offset contract |
| ZonedDateTime | DST gap/overlap | Instant and ZoneId storage |
| Enum | Every constant, renamed/legacy values | DB representation |
| Nullable | Null and non-null | SQL NULL after fresh load |
| Default | Omitted column vs. explicit NULL | Actual DB default behavior |

## 60. Process for Investigating a Broken Mapping

When a test finds the reloaded value differs from expected:

1. **Confirm expected semantics.** Should exact scale, offset, ZoneId, enum name be preserved, or only numerical/instant equality?
2. **Read the schema.** Column type, precision/scale, nullability, default, collation, constraints.
3. **Inspect generated SQL.** Was the column omitted, bound as null, or cast?
4. **Inspect JDBC bind/extract.** Which type does the driver accept/return?
5. **Query raw DB value.** Do not rely solely on the entity object.
6. **Check timezone/session config.** JVM, Hibernate JDBC timezone, DB session.
7. **Check converter/enum mapping.** ORDINAL/STRING/code and legacy data.
8. **Clear contexts and caches intentionally.** Prevent first-level/L2 caches from masking SQL.
9. **Run on a production-like DB.** Verify dialect/driver.
10. **Add a regression test.** Test the exact boundary that caused the bug.

Never tweak a mapping just to make a test pass without confirming which values the domain contract requires preserving.

## 61. Hands-On Exercises

1. Create an entity with `Integer`, `Long`, `BigInteger`, `BigDecimal(19,4)`; test min/max and overflow.
2. Persist `BigDecimal("12.3")`, reload, and compare `equals`, `compareTo`, `scale`.
3. Write a decimal with 5 fractional digits into `NUMERIC(19,4)` on a production-like DB; verify whether DB rounds or rejects.
4. Compare `double 0.1 + 0.2` with `BigDecimal` and write appropriate assertions.
5. Test `LocalDate` into DATE with a leap day.
6. Test `Instant` nanoseconds into microsecond-precision timestamps; define normalization.
7. Save the same instant using two different `OffsetDateTime`s; inspect the database and decide if the original offset must be stored.
8. Create DST gap/overlap tests for ZoneIds supported by the product.
9. Use an ORDINAL enum, insert a constant in the middle, and simulate legacy data being misread.
10. Migrate the enum to STRING or a stable-code converter; write a migration test.
11. Test nullable Integer/Boolean/Instant and `IS NULL` queries.
12. Compare omitted-column INSERT, NULL INSERT, and explicit-default INSERT.
13. Write an `AttributeConverter` for Y/N; test null and unknown legacy values.
14. Run the same mapping tests on H2 and PostgreSQL Testcontainers; explain the differences.
15. Write a flush-clear-reload test and a new-transaction commit test.
16. Inspect generated SQL/bind values via logging on synthetic data.
17. Create an old migration with ordinal enums and test upgrading to strings.
18. Verify Bean Validation `@NotNull` and DB `NOT NULL` across both ORM/JDBC paths.

## 62. Testing Strategy Diagram

~~~mermaid
flowchart TD
    A["Choose Java field and domain contract"] --> B["Inspect JPA/Hibernate mapping"]
    B --> C["Check schema migration + column type"]
    C --> D["Create boundary/null/legacy test values"]
    D --> E["Persist via EntityManager"]
    E --> F["Flush"]
    F --> G["Clear/close persistence context"]
    G --> H["Reload from new transaction/context"]
    H --> I{"Does value match contract?"}
    I -- "Yes" --> J["Test raw JDBC + DB constraints"]
    I -- "No" --> K["Inspect SQL, bind, converter, dialect"]
    K --> L["Fix mapping/migration/domain normalization"]
    L --> E
    J --> M["Run on production-like DB"]
    M --> N["Save regression tests"]
~~~

## 63. Summary

**Testing data type mappings is testing the contract between Java, Hibernate, JDBC, and the database.** A syntactically valid annotation does not prove values are saved and read back properly.

- For **numbers**, test ranges, `BigDecimal` precision/scale, rounding, and floating-point semantics.
- For **temporal values**, clarify local date/time vs. instant; test timezones, offsets, ZoneId, DST, and fractional precision.
- For **enums**, avoid ordinals if enums can reorder; `STRING` or stable-code converters still require migrations when contracts change.
- For **nulls**, distinguish primitives/wrappers, SQL NULL, defaults, Bean Validation, and database constraints.
- For **integration tests**, persist → flush → clear → reload; when proving commits, use a new transaction/EntityManager.
- For **dialects**, run tests on a database and JDBC driver close to production; H2 cannot replace all DB-specific behavior.
- For **regressions**, preserve boundary and legacy cases so migrations/Hibernate upgrades do not silently alter data.

Start by stating explicitly whether the domain wants to preserve **numeric values, scales, instants, offsets, zones, enum codes, or null semantics**. Then design round-trip tests and schema constraints accordingly. When the contract is clear, mapping errors are caught before production data is corrupted.
