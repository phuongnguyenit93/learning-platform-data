# CassandraCustomConversions and Converter Registration

When accessing **Apache Cassandra with Spring Data Cassandra**, developers often want Java entities to use types with rich business meaning: `CourseCode`, `EmailAddress`, `MoneyAmount`, or controlled status codes. However, Cassandra stores data using concrete CQL types such as `text`, `uuid`, `int`, `timestamp`, `decimal`, collections, tuples, and UDTs.

**`CassandraCustomConversions`** is where **converters** are registered so Spring Data Cassandra knows how to transform **Java values** into **CQL-compatible values on write**, and restore the Java types on read. Converters let entities preserve domain types consistently without manually calling `toString()` or `parse()` in every repository or service.

Running example for this lesson: a course management application has a `course_code text` column in Cassandra, but in Java we want to store this field as a normalized and validated `CourseCode` object. We will build two converters, register them, map the entity, perform reads/writes, and test them.

By the end of this lesson, you will be able to:

- Distinguish Spring Data layer conversion, Java Driver layer codecs, and HTTP/JSON serialization.
- Create **writing** and **reading** converters using `Converter<S, T>`, `@WritingConverter`, and `@ReadingConverter`.
- Register them explicitly in `CassandraCustomConversions` via Spring Boot or `AbstractCassandraConfiguration`.
- Explain when to use type-based converters versus property-based converters.
- Handle `null`, legacy stored values, format errors, CQL schemas, and conversions affecting primary keys.
- Verify converters with unit tests and integration tests against real Cassandra.

## 1. Where does conversion take place?

A `repository.save(course)` or `template.insert(course)` operation spans multiple layers:

```mermaid
flowchart TD
    A["Java Entity: CourseCode('SPR-CAS-101')"] --> B["Spring Data Cassandra MappingCassandraConverter"]
    B --> C["Writing Converter: CourseCode → String"]
    C --> D["CQL column: course_code text"]
    D --> E["Java Driver + Cassandra cluster"]
    E --> F["CQL Row: course_code text"]
    F --> G["Spring Data Cassandra MappingCassandraConverter"]
    G --> H["Reading Converter: String → CourseCode"]
    H --> I["Java Entity: CourseCode"]
```

Spring Data Cassandra has many built-in mappings. For example, `UUID` typically maps to CQL `uuid`, `String` to `text`, `Instant` to `timestamp`, and `Integer` to `int`. For **application-defined domain types**, the framework may not know how to store them. That is when explicit converters are required.

| Component | Purpose | Automatically uses `CassandraCustomConversions`? |
| --- | --- | --- |
| `CassandraRepository` | Reads/writes entities based on mapping and keys | When going through Spring Data mapping, registered converters can be used |
| `CassandraTemplate` | Reads/writes entities and queries via Spring Data | Yes, in operations going through the mapping converter |
| `MappingCassandraConverter` | Converts between Java values/objects and Cassandra representations | Where custom conversions are applied |
| Java Driver `CqlSession` | Sends CQL, binds values, and reads `Row` | Does **not** automatically use Spring Data converters |
| Java Driver `TypeCodec` | Converts Java values to Cassandra protocol binary format | Separate driver mechanism at a lower layer |
| Jackson/HTTP converter | Converts JSON requests/responses | Separate mechanism; does not automatically inherit Spring Data converters |

**A common misconception:** registering `Converter<CourseCode, String>` in Spring Data does not mean a Java Driver call like `session.prepare(...).bind(courseCode)` will understand `CourseCode`. With `CqlSession` directly, bind `courseCode.value()` or use a separately configured driver codec if needed.

## 2. Choose the CQL storage type first

Converters do not change how Cassandra routes partitions, applies consistency, or handles pagination. Define your **CQL schema and queries** before adding Java classes.

Example table for looking up courses by ID (assuming keyspace `learning` already exists):

```sql
CREATE TABLE IF NOT EXISTS learning.courses_by_id (
    course_id uuid PRIMARY KEY,
    course_code text,
    title text,
    published boolean
);
```

The API uses this table to read by `course_id`:

```sql
SELECT course_id, course_code, title, published
FROM learning.courses_by_id
WHERE course_id = ?;
```

Design decisions:

- `course_id` is the partition key, using `UUID` in Java and CQL `uuid`, needing no custom converter.
- `course_code` is a domain code, **stored as CQL `text`**; converters handle the `CourseCode ↔ String` representation.
- `title` is an ordinary string; do not force every `String` in the system through a new converter.
- `published` is CQL `boolean`; choose `Boolean` if the state might be unset, or `boolean` when every row is guaranteed by business contract to have a valid value.

Converters **do not automatically make** `SELECT ... WHERE course_code = ?` efficient on this table. If you need to look up by course code, design a `courses_by_code` table with an appropriate partition key or evaluate indexing mechanisms suited to your Cassandra version and workload.

## 3. Creating a Java value object for domain data

The application requires course codes to be uppercase, free of leading/trailing whitespace, and formatted consistently.

Example using a Java record:

```java
import java.util.Locale;
import java.util.Objects;

public record CourseCode(String value) {

    public CourseCode {
        Objects.requireNonNull(value, "courseCode");

        value = value.trim().toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z0-9][A-Z0-9_-]{2,31}")) {
            throw new IllegalArgumentException(
                "courseCode must have 3-32 uppercase letters, digits, _ or -");
        }
    }

    public static CourseCode of(String raw) {
        return new CourseCode(raw);
    }
}
```

`CourseCode.of(" spr-cas-101 ")` returns an object holding the normalized value `"SPR-CAS-101"`. This object avoids duplicating normalization logic across controllers, services, and repositories.

Important points:

1. **Legacy data may violate new regex rules.** When reading from Cassandra, the reading converter invokes the constructor; invalid old values can cause mapping failures. Audit and normalize legacy data before tightening validation.
2. **Normalization must be deterministic.** Writing a `CourseCode` and reading it back should yield the same domain value. Avoid conversions depending on the machine's default timezone or locale.
3. **`CourseCode` is not a Cassandra entity.** It is a value object used in an entity property, and CQL has no native type named `CourseCode`.

When using Java prior to records (such as Java 11), you can write an immutable class with a constructor, getters, `equals`, and `hashCode`; the converter concept remains identical.

## 4. Writing the write-direction converter

A **writing** converter transforms `CourseCode` into a Java type supported by Cassandra/Java Driver — here, `String`.

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class CourseCodeWriteConverter
        implements Converter<CourseCode, String> {

    @Override
    public String convert(CourseCode source) {
        return source.value();
    }
}
```

Explanation:

- `Converter<CourseCode, String>` specifies the **source type** and **target type** via generic parameters. The direction must be right.
- `@WritingConverter` marks the converter for the **Java domain → Cassandra store representation** direction.
- The `convert` method only returns the string normalized by the value object; it does not open a Cassandra connection or construct CQL.
- The `final` keyword is optional; converters should be **stateless/free of mutable state** so they are thread-safe across concurrent requests.

`@WritingConverter` does not automatically register this class with Spring Data Cassandra. Registration is performed via `CassandraCustomConversions` in a later section.

Do not use a writing converter to alter consistency levels, TTLs, or keyspaces. Those are separate statement/schema configurations.

## 5. Writing the read-direction converter

When Cassandra returns CQL `text`, the Java Driver can supply a `String` value; Spring Data needs to convert it back to `CourseCode`.

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class CourseCodeReadConverter
        implements Converter<String, CourseCode> {

    @Override
    public CourseCode convert(String source) {
        return CourseCode.of(source);
    }
}
```

Opposite to the writing converter:

- The source is `String` read from Cassandra.
- The target is the domain `CourseCode`.
- `@ReadingConverter` specifies the **Cassandra → domain** direction.
- The domain factory/constructor applies the same validation and normalization rules to data read back.

An ideal converter pair satisfies:

```text
write(CourseCode.of("spr-cas-101")) == "SPR-CAS-101"

read("SPR-CAS-101").equals(CourseCode.of("spr-cas-101")) == true
```

However, `read(write(x))` is not always lossless. If a writing converter **rounds money**, **drops timezones**, or **truncates strings**, lost information cannot be recovered from Cassandra. Explicitly define which properties must be preserved.

## 6. Registering with CassandraCustomConversions in Spring Boot

### 6.1. Recommended approach for Spring Boot auto-configuration

If your application uses `spring-boot-starter-data-cassandra` and lets Boot build the Spring Data infrastructure, you can register a `CassandraCustomConversions` bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration(proxyBeanMethods = false)
public class CassandraConversionConfiguration {

    @Bean
    public CassandraCustomConversions cassandraCustomConversions() {
        return CassandraCustomConversions.create(adapter -> {
            adapter.registerConverter(new CourseCodeWriteConverter());
            adapter.registerConverter(new CourseCodeReadConverter());
        });
    }
}
```

In Spring Data Cassandra **4.2 and later**, `CassandraCustomConversions.create(...)` is the adapter-based configuration API introduced in the Spring Data documentation. For older version lines without this API, you can use the list-based constructor:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Bean
CassandraCustomConversions cassandraCustomConversions() {
    return new CassandraCustomConversions(List.of(
        new CourseCodeWriteConverter(),
        new CourseCodeReadConverter()
    ));
}
```

**These are two ways to create the same bean—do not declare both at the same time.** The second snippet is a method placed inside a `@Configuration` class, not a standalone complete Java program.

In Spring Boot versions with Cassandra Data auto-configuration, the default infrastructure usually picks up the `CassandraCustomConversions` bean present in the context. If the application manually configures `CassandraConverter`, `CassandraTemplate`, or multiple `CqlSession` instances, ensure **the converters are actually attached to the exact mapping converter** in use. Seeing the bean exist in the Spring context is not enough to prove every access path uses it.

### 6.2. If the application uses AbstractCassandraConfiguration

An application manually configuring Spring Data may extend `AbstractCassandraConfiguration` and override `customConversions()`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.AbstractCassandraConfiguration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration
public class ManualCassandraConfiguration
        extends AbstractCassandraConfiguration {

    @Override
    protected String getKeyspaceName() {
        return "learning";
    }

    @Override
    public CassandraCustomConversions customConversions() {
        return CassandraCustomConversions.create(adapter -> {
            adapter.registerConverter(new CourseCodeWriteConverter());
            adapter.registerConverter(new CourseCodeReadConverter());
        });
    }
}
```

This is an example of the **registration pattern**, not a complete production configuration: `CqlSession` creation, contact points, local datacenter, authentication/TLS, and permissions must be organized according to your project's infrastructure. Do not simultaneously combine a custom `AbstractCassandraConfiguration` and overlapping auto-configuration without knowing which beans win.

**Choose one clear configuration path.** If using the Spring Boot starter, a `CassandraCustomConversions` bean is usually simpler than replacing the entire Cassandra configuration.

### 6.3. Why must registration be explicit?

Spring Data **does not automatically scan all classes implementing `Converter`** and register them for Cassandra. Reason: the same pair of types can carry different meanings and inadvertently affect unrelated places in the application.

For example, an application has two conversions:

- `String ↔ CourseCode`: the string is a **course code**.
- `String ↔ EmailAddress`: the string is an **email address**.

If the framework blindly picked up every converter just for implementing the interface, conflicts would easily arise. Explicit controlled registration lets the developer define the exact allowed conversion scope.

**`@Component` on a converter class does not replace registering in `CassandraCustomConversions`.** An ordinary Spring MVC `ConversionService` `Converter` bean is not automatically used by `MappingCassandraConverter`.

## 7. Mapping an entity using the CourseCode type

Once the two converters and configuration are in place, the entity holds the value object instead of a raw string.

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.CassandraType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("courses_by_id")
public class Course {

    @PrimaryKey("course_id")
    private UUID courseId;

    @Column("course_code")
    @CassandraType(type = CassandraType.Name.TEXT)
    private CourseCode courseCode;

    @Column("title")
    private String title;

    @Column("published")
    private Boolean published;

    protected Course() { }

    public Course(
            UUID courseId,
            CourseCode courseCode,
            String title,
            Boolean published) {
        this.courseId = courseId;
        this.courseCode = courseCode;
        this.title = title;
        this.published = published;
    }

    public UUID getCourseId() { return courseId; }
    public CourseCode getCourseCode() { return courseCode; }
    public String getTitle() { return title; }
    public Boolean getPublished() { return published; }

    // Setters and domain methods if needed by the application.
}
```

`@CassandraType(type = CassandraType.Name.TEXT)` states the desired CQL type for the `course_code` column, which is especially helpful so mapping/schema derivation does not have to guess the store type from the value object. **It does not replace the converter** and does not alter an existing column in Cassandra.

With `schema-action: none`, the table must be created/migrated beforehand. If the actual CQL column is `course_code uuid` while the converter returns `String`, resolve the schema mismatch; do not merely add annotations to "force" the driver to accept it.

Repository:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseRepository
        extends CassandraRepository<Course, UUID> {
}
```

A service can call:

```java
import java.util.UUID;

public class CourseExampleService {
    private final CourseRepository repository;

    public CourseExampleService(CourseRepository repository) {
        this.repository = repository;
    }

    public Course create(String rawCode, String title) {
        Course course = new Course(
            UUID.randomUUID(),
            CourseCode.of(rawCode),
            title,
            Boolean.FALSE
        );
        return repository.save(course);
    }

    public Course find(UUID id) {
        return repository.findById(id).orElseThrow();
    }
}
```

Write path: `Course` → `MappingCassandraConverter` → `CourseCodeWriteConverter` → `String` → Java Driver → CQL `text`. The reverse read path uses `CourseCodeReadConverter`.

Note: Cassandra's `save()` normally has upsert semantics; converters do not turn it into "insert only if not exists" or create cross-table transactions.

## 8. Reading/writing the same type via CassandraTemplate and CqlSession

### CassandraTemplate

When choosing `CassandraTemplate` to operate on entities:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;

public class CourseTemplateService {
    private final CassandraTemplate template;

    public CourseTemplateService(CassandraTemplate template) {
        this.template = template;
    }

    public Course findById(UUID id) {
        return template.selectOneById(id, Course.class);
    }

    public Course insert(Course course) {
        return template.insert(course);
    }
}
```

When `CassandraTemplate` uses the same configured `CassandraConverter`, mapping `CourseCode` still flows through the converters. `selectOneById` can return `null` when no row exists; the repository `findById` method returns `Optional`. Distinguish "entity not found" from "the `course_code` column in an existing row has a NULL value".

### Direct CqlSession

If full control over CQL/statements is required, you can read using the Java Driver:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public class CourseCodeLookup {
    private final CqlSession session;

    public CourseCodeLookup(CqlSession session) {
        this.session = session;
    }

    public CourseCode findCode(UUID courseId) {
        Row row = session.execute(SimpleStatement.newInstance(
            "SELECT course_code FROM courses_by_id WHERE course_id = ?",
            courseId
        )).one();

        if (row == null || row.isNull("course_code")) {
            return null;
        }
        return CourseCode.of(row.getString("course_code"));
    }
}
```

Here we **explicitly call `CourseCode.of`**; `CqlSession` does not automatically apply Spring Data converters. The example assumes the session has a default keyspace `learning`. You can use the qualified table name `learning.courses_by_id` if there is no default keyspace.

Consider returning a dedicated DTO or `Optional` for a real API instead of returning `null`: `null` in this example can represent both "no row found" and "row missing `course_code`"; if those two states must be distinguished, design a different result type.

### Comparison with Java Driver TypeCodec

`TypeCodec<CourseCode>` (if implemented and registered with the driver) handles **protocol-level value encoding/decoding**; it can serve direct driver calls that bypass Spring Data. This is a different mechanism from `Converter<CourseCode, String>` in Spring Data.

Do not write both just for a simple case when all access goes through entities/repositories. Pick the extension layer according to actual access paths:

- **Spring Data entities only**: consider `CassandraCustomConversions`.
- **Direct driver access in many places using a custom type**: consider `TypeCodec` per driver support.
- **HTTP JSON transformation only**: use appropriate JSON serialization/deserialization.
- **Only one field needs special storage**: consider a property-based converter instead of a global converter.

## 9. Choosing the right conversion direction: ReadingConverter and WritingConverter

Spring Data classifies converters based on source/target types and the native types Cassandra knows how to handle. When only one side is native, the framework can often infer the direction. Still, **explicitly marking** them with annotations clarifies intent and avoids ambiguity.

| Converter | Source | Target | Annotation | Role |
| --- | --- | --- | --- | --- |
| `CourseCodeWriteConverter` | `CourseCode` | `String` | `@WritingConverter` | Domain → CQL `text` |
| `CourseCodeReadConverter` | `String` | `CourseCode` | `@ReadingConverter` | CQL `text` → domain |
| Example `Converter<String, Long>` | `String` | `Long` | Must choose explicit direction if registered | Both are common types; easily mis-inferred |
| Example `Converter<Long, String>` | `Long` | `String` | Requires deliberate direction and scope | May affect many unrelated fields |

### 9.1. Type-based converters have broad impact

A converter for the pair `String ↔ CourseCode` can be applied to **every property of type `CourseCode`** in the mapping context. That is usually desirable if every `CourseCode` shares the same storage representation.

Conversely, a global `String → String` converter to "uppercase before saving" is dangerous: many `String` fields will be affected. It can alter user names, addresses, or notes unintentionally.

When a rule applies to **only one field of one entity**, consider a **property-based** converter.

### 9.2. Property-based converters

In Spring Data Cassandra versions supporting property conversions, `CassandraCustomConversions` provides an adapter to configure conversions for a **specific property**. Unlike broadly applied type converters, a property-based converter can handle one field without affecting all `String` fields in the application.

Example scenario: two fields `contactEmail` and `displayName` are both `String`. If only `contactEmail` needs special conversion, do not create a global `String → String` converter. Consider `@ValueConverter` or registering via `configurePropertyConversions(...)` depending on your Spring Data Cassandra version.

Key points:

- Property converters have dedicated APIs (e.g., `PropertyValueConverter`/`CassandraValueConverter`); merely adding `@ReadingConverter` to `String → String` does not restrict scope.
- Property converters receive a conversion context so they can coordinate read/write logic per property.
- When using lambda configuration, schema derivation may **not be able to infer column type from the lambda alone**; declare the CQL type explicitly and verify against real Cassandra.
- Do not pick a property converter to hide an unmigrated schema change.

The official documentation on property converters gives an example of `CassandraCustomConversions.create(adapter -> adapter.configurePropertyConversions(...))` and notes the constraints of property-name registration.

## 10. Nulls, missing values, and conversion errors

### 10.1. Null is not a valid value object by default

Cassandra allows regular columns to be unset, deleted, or expired via TTL. When reading, `course_code` may be CQL NULL. Do not silently treat `null` as `"UNKNOWN"` if business logic needs to distinguish missing data.

In Spring Data conversion, `Converter<S,T>.convert(...)` is typically not called with a NULL input; the mapping layer preserves missing values via the framework's mechanism. Still, if using a **property converter** or a custom mapper with custom null handling, check `readNull`/`writeNull` and the actual behavior along the data path.

### 10.2. Reading invalid legacy values

Suppose Cassandra previously stored `"sp cas 101"` before the app added a rule allowing only letters, digits, `-`, and `_`. The current reading converter:

```java
return CourseCode.of(source);
```

may throw `IllegalArgumentException`. This **exposes invalid data**, not a Cassandra connection error.

Handling options:

1. Run an audit and migration to normalize legacy data before tightening validation.
2. Support reading the legacy format during a time-bounded transition period, then remove it.
3. Quarantined records: log the offending ID/column (without sensitive data) and route to manual remediation if required by the business.

Do not catch every `RuntimeException` and return `CourseCode.of("UNKNOWN")`. Doing so hides data errors and can corrupt query or key logic.

### 10.3. Writing null can mean deletion

In CQL, writing NULL to a regular column normally has deletion semantics / creates a tombstone. Meanwhile, **UNSET** on a Java Driver bind variable usually means "do not update this column".

Do not assume a converter can solve PATCH semantics:

| Request | Intended meaning | How writes should represent it |
| --- | --- | --- |
| `courseCode` omitted | Keep existing code | Omit the column from the mutation or use UNSET appropriately |
| `courseCode: null` | Delete code (if business allows) | CQL NULL/DELETE with explicit rules |
| `courseCode: "spr-cas-101"` | Write valid new code | Parse into `CourseCode` then convert to `String` |
| `courseCode: ""` | Invalid value per sample rules | Reject request before writing |

If a partial entity containing only a few fields from a PATCH request is saved via `repository.save`, unintended NULL fields risk entering the write statement. Check how Spring Data generates statements in your actual version, and prefer explicit column updates when an API has partial-update semantics.

### 10.4. Primitives and wrappers

Converters cannot make primitive `int` or `boolean` represent NULL. For fields that might be unset, consider `Integer` and `Boolean`, or explicit domain states.

A reading converter should not silently turn CQL NULL into `0`/`false` if those two values have a distinct meaning from "unknown".

## 11. Converting time, money, and complex types

### 11.1. Do not reinvent converters for already supported types

Spring Data Cassandra and the Java Driver already support many common CQL types with built-in converters. Before writing custom converters for `UUID`, `Instant`, `LocalDate`, or `BigDecimal`, check the **mapping table for your version** and data semantics.

| Data | Typical CQL type | Notes |
| --- | --- | --- |
| UUID identifier | `uuid` | Keep `UUID`; avoid converting to text just for easier debugging |
| Absolute point in time | `timestamp` | Typically use `Instant`/solutions with explicit timezone semantics |
| Calendar date | `date` | Fits `LocalDate` if semantics match |
| Monetary amount requiring exact decimals | `decimal` | Consider `BigDecimal` and scale/rounding rules |
| Counts/quantities | `int`/`bigint` | Use wrappers if values may be unset |
| Fixed multi-field structure | UDT | Use `@UserDefinedType` mapping when appropriate |
| Multi-element collections | `list`/`set`/`map` | Account for collection size and access patterns |

Do not use `double` to represent exact monetary values under financial rules when decimal precision is required. Before writing `Converter<Money, String>`, consider storing amount/currency in **two explicit columns** or a UDT, depending on actual query and type requirements.

### 11.2. Avoiding timezone bugs

`LocalDateTime` does not carry a timezone itself. A converter turning `LocalDateTime` into `Date`/`timestamp` using the machine's default timezone can produce different results across local, CI, and production environments. Prefer `Instant` for absolute timestamps or set an explicit timezone in the conversion logic.

Example principle:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;

Instant instant = LocalDateTime
        .parse("2026-11-25T09:30:00")
        .toInstant(ZoneOffset.UTC);
```

Choosing UTC in this example is only valid if the input data **is defined to be in UTC**; do not arbitrarily treat every local calendar time as UTC. Confirm domain semantics before converting.

### 11.3. UDTs vs. custom converters

If the CQL is:

```sql
CREATE TYPE IF NOT EXISTS learning.course_contact (
    email text,
    phone text
);
```

and the table has a `contact frozen<course_contact>` column, mapping via `@UserDefinedType` usually reflects the schema more clearly than forcing the entire object into a JSON string. Choose a UDT when you want a structured CQL type with explicit fields; choose custom conversion when you genuinely want a different storage representation.

Conversely, if the system intentionally stores a JSON blob/text to avoid querying individual fields, a converter can be appropriate. Even then, establish a format versioning policy, validation, and payload size limits.

## 12. Converters and query-driven table design

Suppose the application wants a new API:

```text
GET /tenants/{tenantId}/courses/by-code/{courseCode}
```

Here, using `CourseCode` as the parameter type in the service makes sense. However, the `courses_by_id` table only has `course_id` as its partition key, so a Spring Data custom converter does not create an index on `course_code`.

A table serving lookups by code within a tenant can be designed as follows:

```sql
CREATE TABLE IF NOT EXISTS learning.courses_by_code (
    tenant_id uuid,
    course_code text,
    course_id uuid,
    title text,
    published boolean,
    PRIMARY KEY ((tenant_id, course_code))
);
```

When reading by `(tenant_id, course_code)`:

```sql
SELECT course_id, title, published
FROM learning.courses_by_code
WHERE tenant_id = ? AND course_code = ?;
```

At the service layer, `CourseCode.of(raw)` normalizes the code and extracts `value()` as the bind parameter if using the driver directly. With Spring Data mapping, you can pass the value object, yet you **still must verify the generated CQL and how parameters are converted** in the specific repository/template API, especially with custom `@Query` methods.

### Impact on primary keys

Changing the normalization logic of `CourseCode` can affect primary keys if `course_code` is part of the partition key:

- `"spr-cas-101"` and `"SPR-CAS-101"` might previously have been stored as **two distinct CQL keys**.
- A new converter that uppercases inputs will point to the new key and fail to find rows stored under the old key until migrated.
- Changing a primary key is not like updating a regular column: you typically must write the row under the new key and delete the old key according to plan.
- If data is denormalized across multiple query tables, all related representations must be updated and reconciled.

Therefore, **converters must not silently change identifier rules in production** just to "normalize more cleanly". Audit old keys, handle duplicates, and design migrations and compatible rollouts.

## 13. Testing converters as a data contract

### 13.1. Unit testing fundamental properties

Unit tests for both converters can run fast without Cassandra:

```java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CourseCodeConverterTest {
    private final CourseCodeWriteConverter writer =
            new CourseCodeWriteConverter();
    private final CourseCodeReadConverter reader =
            new CourseCodeReadConverter();

    @Test
    void roundTripPreservesDomainValue() {
        CourseCode original = CourseCode.of(" spr-cas-101 ");

        String stored = writer.convert(original);
        CourseCode restored = reader.convert(stored);

        assertThat(stored).isEqualTo("SPR-CAS-101");
        assertThat(restored).isEqualTo(original);
    }

    @Test
    void invalidCodeIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> reader.convert("invalid with spaces")
        );
    }
}
```

This tests converter logic. It **does not prove** Spring Boot registered the bean properly or that repositories actually use that converter.

### 13.2. Integration testing with real Cassandra

Use Testcontainers Cassandra or an isolated test cluster to verify the complete path:

1. Create the keyspace and `courses_by_id` table with CQL in the test environment.
2. Start the Spring Boot context containing `CassandraCustomConversions` and the repository.
3. Save a `Course` holding `CourseCode.of("spr-cas-101")`.
4. Read the `course_code` column directly with `CqlSession` and verify the CQL `text` contains `"SPR-CAS-101"`.
5. Read the same key back via the repository and confirm the field has type `CourseCode` and the exact expected value.
6. Test a row with NULL `course_code`, if permitted by the schema.
7. Test malformed legacy data and verify how the application responds per migration policy.
8. If the application uses separate templates and repositories, confirm both use the right converters.

Example core assertions in an integration test **where entity, schema, and injection are already prepared**:

```java
import static org.assertj.core.api.Assertions.assertThat;

UUID id = UUID.randomUUID();
Course saved = repository.save(
    new Course(id, CourseCode.of("spr-cas-101"), "Cassandra", true)
);

Row raw = session.execute(SimpleStatement.newInstance(
    "SELECT course_code FROM courses_by_id WHERE course_id = ?", id
)).one();

assertThat(raw).isNotNull();
assertThat(raw.getString("course_code")).isEqualTo("SPR-CAS-101");

Course loaded = repository.findById(id).orElseThrow();
assertThat(loaded.getCourseCode()).isEqualTo(CourseCode.of("SPR-CAS-101"));
```

You need to import `UUID`, `Row`, `SimpleStatement` and provide `repository`/`session` through the test class. This is a condensed assertion snippet; it proves the contract only when executed in a realistically configured integration test.

**Do not use a unit test that calls converters directly to conclude Spring Data registration succeeded.**

### 13.3. Inspecting the conversion registry when configuration is suspect

You can verify that the container actually holds the `CassandraCustomConversions` bean and that the mapping converter was constructed with the expected configuration. However, **having the bean does not mean every read/write path uses it**: if you manually create another `MappingCassandraConverter` or `CassandraTemplate`, make sure it receives the proper conversions.

For conversion errors, check:

- Which beans were created, and whether competing beans exist.
- Whether `Converter<S, T>` has the right generic source/target types.
- Whether `@ReadingConverter`/`@WritingConverter` have the right directions.
- Whether the actual CQL column type matches the target type.
- Whether the entity field has the right `@Column`/`@CassandraType`.
- Whether the query passes through entity mapping or uses `CqlSession` directly.
- Whether malformed legacy data or CQL NULLs exist.

## 14. Common pitfalls

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Saving `CourseCode` reports unknown CQL type | Writing converter unregistered/unused, unclear field type | Register `CassandraCustomConversions`, check mapping and `@CassandraType` |
| Reading text column does not yield `CourseCode` | Reading converter missing or wrong generics/annotation | Check `Converter<String, CourseCode>` and active beans |
| Annotated with `@Component` yet converter does not run | Ordinary converter bean is not registered with Cassandra conversion registry | Register explicitly in `CassandraCustomConversions` |
| Some requests work, some fail mapping | Multiple custom converters/templates or legacy data | Inspect bean graph and offending data |
| Direct `CqlSession` call does not accept `CourseCode` | Driver does not use Spring Data converters | Bind native type or register an appropriate driver `TypeCodec` |
| `@Query` accepts object but bind fails | Bind/query API path does not apply converter as expected | Inspect actual binding path; consider passing native CQL type |
| Changing normalization rule makes rows unfindable | Values stored inside primary key changed representation | Controlled key migration and backfill/reconciliation |
| CQL column is `uuid` while converter returns `String` | Schema/target type mismatch | Choose exact Java ↔ CQL pair, migrate if needed |
| Temporal values drift between local and prod | Using default timezone or context-less converter | Standardize time and timezone semantics |
| Null wipes out data on PATCH | Saving partial entity containing unintended NULLs | UPDATE only modified fields or use UNSET appropriately |
| A `String → String` converter corrupts other fields | Overly broad global converter | Use a value object or property converter |
| Auto-generated schema differs from desired CQL | Missing store type metadata, version differences | Declare CQL types and explicit schema migrations |
| Tests pass yet production fails | Tests do not use real Cassandra or lack legacy data | Integration tests + realistic migration testing |

## 15. Safe workflow for adding a new converter

A practical checklist to apply during code reviews:

1. **Document the business rationale**: why does the field need a value object instead of `String` or an existing CQL/native type?
2. **Choose the storage representation**: `text`, `uuid`, `decimal`, UDT, or multiple columns? Consider queryability and payload size.
3. **Define direction and preservation**: write a `Converter<Domain, Store>` and `Converter<Store, Domain>` pair, avoiding unintended lossy conversions.
4. **Set the appropriate scope**: global type converter or property-based converter? Do not apply globally when only one field needs special handling.
5. **Register with `CassandraCustomConversions`** following the application's Spring Data configuration approach.
6. **Align entity with schema**: `@Column`, `@CassandraType`, CQL migrations, and keyspace; do not expect annotations to modify the cluster automatically.
7. **Define null and legacy data handling**: legacy validation, TTL, PATCH semantics, parsing errors, and recovery strategy.
8. **Test from converter through real Cassandra**: round-trip, raw CQL column type, entity read/write, missing values, and legacy data.
9. **Measure and observe**: does conversion run on hot paths, allocate unnecessary objects/JSON, or increase latency?
10. **Roll out compatibly** when changing stored formats or affecting partition keys; support reading old data, backfill, and reconcile before removing old logic.

### Self-practice exercises

A learning platform has a `Student` entity and an `email text` column. The team wants to use a `StudentEmail` domain type to guarantee email addresses are normalized according to **application policy**. There is also a `display_name text` column that must not be normalized by the same rules.

Answer the following:

1. Should you create `Converter<StudentEmail, String>` or `Converter<String, StudentEmail>` for the write direction?
2. What annotations do the two converter classes need, and where should they be registered?
3. If you add `@Component` to both classes without registering them in `CassandraCustomConversions`, is mapping guaranteed to run?
4. Why is a global `Converter<String, String>` to normalize emails a dangerous choice?
5. If code uses `CqlSession` directly, will Spring Data converters automatically apply when binding a `StudentEmail` parameter?
6. If the `email` column is part of the partition key, how can changing email normalization rules break lookups for historical data?
7. If legacy rows have emails considered invalid by the new validator, what should the reading converter do and what migration must the team prepare?
8. Which test confirms that both the **CQL `text`** value and the **`StudentEmail` entity** value are correct?
9. If only one property needs special handling while many other fields are also `String`, what conversion option fits best?
10. If a PATCH API omits the email field, why must you not automatically convert `null` into an empty string and save it?

**Hint:** the write direction is `StudentEmail → String` with `@WritingConverter`; the read direction is `String → StudentEmail` with `@ReadingConverter`. Register both in `CassandraCustomConversions`, and use a value object or property-based converter to restrict scope. Spring Data conversions and Java Driver codecs are separate mechanisms. Changing the format of primary key data requires migration and reconciliation; integration tests must check both raw CQL and entity mapping.

## 16. Takeaways

**`CassandraCustomConversions` is the converter registration hub for Spring Data Cassandra.** To store a Java value object in a CQL column, define the storage type clearly, implement both write and read directions, register them explicitly, and verify the actual mapping path.

**`@WritingConverter` and `@ReadingConverter` establish direction**, especially when source and target are both common types or when Spring Data cannot safely infer it. Type-based converters apply broadly, whereas property-based converters fit better when only a single property has custom rules.

**Converters do not replace Cassandra schemas and data modeling.** They do not create partition keys, indexes, cross-table transactions, paging, or consistency policies. Whenever a converter affects primary keys or stored representations, treat it as a versioned data contract change with migrations, tests, and a rollout plan.

### Official references

- [Spring Data Cassandra — Custom Conversions](https://docs.spring.io/spring-data/cassandra/reference/cassandra/converters.html)
- [Spring Data Cassandra — Property-based Converters](https://docs.spring.io/spring-data/cassandra/reference/cassandra/property-converters.html)
- [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data Cassandra — CassandraCustomConversions API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/convert/CassandraCustomConversions.html)
- [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html)
