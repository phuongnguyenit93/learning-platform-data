# Testing IDs, Versions, Data Types, and Converters

Testing Spring Data Neo4j (SDN) mapping must confirm that data round-trips in both directions: from Java entities down to Neo4j properties/nodes, and from the graph back into the right Java types. A test that only checks an object after calling its constructor does not prove that an ID was generated, a version was incremented, a temporal type was stored properly, or a custom converter was registered.

In the `SPRING_DATA_NEO4J` module, use integration tests against real Neo4j to verify critical persistence contracts. `@DataNeo4jTest` provides repositories, client, template, and transaction infrastructure; Testcontainers or Neo4j Test Harness supplies the database to execute actual mapping. Tests should check IDs, versions, reloaded values, and graph property representations whenever the stored type may differ from the Java type.

## 1. What Needs to Be Tested

A mapping test suite should cover at least four groups:

| Group | What to Verify | Examples |
|---|---|---|
| ID | IDs are generated or preserved according to the declared strategy | `@GeneratedValue`, business ID, `UUIDStringGenerator` |
| Version | Version is initialized, incremented on update, and rejects stale snapshots | `@Version Long`, `OptimisticLockingFailureException` |
| Data types | Java types convert into matching Neo4j properties and load back accurately | `LocalDate`, `ZonedDateTime`, enum, `BigDecimal` |
| Converters | Custom values are encoded on write and decoded on read | `Money` into a String or another native type |

Separate tests by responsibility. Unit tests verify the converter's pure encode/decode logic; integration tests verify the converter is registered with Spring and actually invoked by SDN during `save()` and entity loading. Optimistic locking tests must create two independent snapshots to test version conflicts.

## 2. Choosing the Neo4j Test Environment

`@DataNeo4jTest` is a Spring Boot test slice. It auto-configures the transaction manager, `Neo4jClient`, `Neo4jTemplate`, and declared repositories, while integrating JUnit Jupiter. This annotation does not start a database or supply a URI/credentials on its own. Tests must connect to a dedicated Neo4j instance.

Two common options:

| Environment | Best Suited For | Limitations to Remember |
|---|---|---|
| Neo4j Test Harness | Fast in-JVM mapping, procedure, or plugin tests | Timing and performance do not fully represent a deployed server |
| Neo4j Testcontainers | Testing repositories, transactions, and mapping against a containerized Neo4j server | Requires Docker and container startup time |

Testcontainers is usually suited for CI integration tests because it uses a real Neo4j server. Pin an image version compatible with the Neo4j version supported by the application; avoid `latest` so test results do not change unexpectedly.

### Configuring Testcontainers with @DataNeo4jTest

Test dependencies require Spring Boot Starter Test and the Testcontainers Neo4j module. Maven example:

This example assumes the Testcontainers version is managed by the BOM inside `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>${testcontainers.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-neo4j</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

Example test class connecting to Neo4j 5:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@DataNeo4jTest
@Testcontainers
class PersonRepositoryTest {

    private static final String PASSWORD = "test-password";

    @Container
    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5.26")
            .withAdminPassword(PASSWORD);

    @Autowired
    PersonRepository people;

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", () -> PASSWORD);
    }

    // Inject repositories/client and place tests here.
}
```

The static `@Container` keeps one Neo4j container for the whole test class; `@DynamicPropertySource` supplies the Bolt URL and credentials to the Spring context before creating the driver. If the project uses the Testcontainers BOM, let the BOM manage module versions instead of declaring separate versions.

`@DataNeo4jTest` applies `@Transactional` to tests by default. Test transactions normally roll back after each method, providing data isolation. However, this is an imperative transaction; when testing reactive transactions, use `TransactionalOperator` or a suitable reactive service. When testing two saves in separate committed transactions, disable the test-managed transaction for that method with `@Transactional(propagation = Propagation.NOT_SUPPORTED)` so repository operations run in their own transactions.

## 3. Testing Auto-Generated IDs

For generated IDs, entities typically declare `@Id` alongside `@GeneratedValue`. Type `Long` uses Neo4j's internal ID; type `String` uses `elementId` in Neo4j 5. You can use `UUIDStringGenerator` if you want application-generated surrogate IDs.

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Person() {
    }

    public Person(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {
}
```

Test verifying ID assignment after save and reloading the entity:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

// Placed inside PersonRepositoryTest with the Testcontainers config above.
@Test
void generatedIdIsAssignedAndCanLoadEntity() {
    Person saved = people.save(new Person("An Nguyen"));

    assertThat(saved.getId()).isNotNull();

    Person loaded = people.findById(saved.getId()).orElseThrow();
    assertThat(loaded.getId()).isEqualTo(saved.getId());
    assertThat(loaded.getName()).isEqualTo("An Nguyen");
}
```

Do not assert that the ID equals a specific number. Internal IDs are assigned by the database and depend on previously created/deleted data. Assert that the ID is non-null, remains consistent on reload, and points to the right entity. If the application needs durable public identifiers, consider UUIDs or business keys rather than exposing Neo4j internal IDs in APIs.

## 4. Testing Business IDs with @Version

A business ID already has a value as soon as the object is instantiated. Therefore, SDN cannot rely on `id == null` to distinguish new entities from existing ones. For entities using business IDs, `@Version` is required for SDN to detect new/existing state and perform optimistic locking.

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    private String customerNumber;

    @Version
    private Long version;

    private String name;

    protected Customer() {
    }

    public Customer(String customerNumber, String name) {
        this.customerNumber = customerNumber;
        this.name = name;
    }

    public String getCustomerNumber() {
        return customerNumber;
    }

    public Long getVersion() {
        return version;
    }

    public String getName() {
        return name;
    }

    public void rename(String name) {
        this.name = name;
    }
}
```

Repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {
}
```

Test verifying SDN-managed version handling:

```java
@Autowired
CustomerRepository customers;

@Test
void assignedIdUsesVersionToTrackNewAndUpdatedState() {
    Customer customer = new Customer("CUS-1001", "An Nguyen");
    assertThat(customer.getVersion()).isNull();

    Customer created = customers.save(customer);
    assertThat(created.getCustomerNumber()).isEqualTo("CUS-1001");
    assertThat(created.getVersion()).isZero();

    created.rename("An Tran");
    Customer updated = customers.save(created);

    assertThat(updated.getVersion()).isEqualTo(1L);
    assertThat(customers.findById("CUS-1001").orElseThrow().getName())
        .isEqualTo("An Tran");
}
```

For new entities, leave version as `null`; after the first save, SDN initializes version to `0`. On each successful update, version increments automatically. Do not initialize `version = 0` in constructors and do not increment version in business code.

If `@Version` is omitted from an entity with a business ID, SDN always treats the object as new. Saving an object whose business ID already exists may follow the create path instead of updating the existing node. Test both the node count per business key and database uniqueness constraints if the domain requires unique keys.

## 5. Testing Optimistic Locking with Two Snapshots

Optimistic locking prevents a stale object from overwriting changes saved by another transaction. The test needs to load the same entity twice to obtain two snapshots carrying the same initial version, save the first snapshot, and then attempt to save the second snapshot.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Test
@Transactional(propagation = Propagation.NOT_SUPPORTED)
void staleSnapshotCannotOverwriteNewerVersion() {
    Customer created = customers.save(
        new Customer("CUS-2001", "Original")
    );

    Customer firstSnapshot = customers.findById("CUS-2001").orElseThrow();
    Customer staleSnapshot = customers.findById("CUS-2001").orElseThrow();

    assertThat(firstSnapshot.getVersion()).isEqualTo(created.getVersion());
    assertThat(staleSnapshot.getVersion()).isEqualTo(created.getVersion());

    firstSnapshot.rename("Updated by first request");
    Customer saved = customers.save(firstSnapshot);
    assertThat(saved.getVersion()).isEqualTo(1L);

    staleSnapshot.rename("Updated by stale request");
    assertThatThrownBy(() -> customers.save(staleSnapshot))
        .isInstanceOf(OptimisticLockingFailureException.class);

    Customer current = customers.findById("CUS-2001").orElseThrow();
    assertThat(current.getName()).isEqualTo("Updated by first request");
    assertThat(current.getVersion()).isEqualTo(1L);
}
```

`Propagation.NOT_SUPPORTED` disables the test-managed transaction wrapping the entire method. Repository operations can then execute in separate transactions, letting the first save commit before the stale snapshot is saved. Keeping the whole test in one transaction can still check version conditions within that transaction, but does not fully simulate two independent committed requests.

Upon catching `OptimisticLockingFailureException`, the application should reload the fresh entity, re-evaluate changes, and retry only if business logic permits. Never blindly retry with the same stale object because its version remains outdated.

## 6. Testing Native Data Types

SDN supports many Java types and converts them to Neo4j property types. Some map directly to native Cypher types; others are stored as Strings. Tests should verify both the hydrated value and the stored representation if the application relies on that representation in Cypher.

| Java Type | Typical Neo4j Type | Testing Notes |
|---|---|---|
| `Boolean`, `Integer`, `Long`, `Double`, `String` | Boolean, Integer, Float, String | Direct mapping |
| `LocalDate` | Date | Verify date after reload |
| `LocalTime`, `OffsetTime` | LocalTime, Time | Distinguish local time and time with offset |
| `LocalDateTime` | LocalDateTime | Contains no timezone |
| `ZonedDateTime`, `Instant` | DateTime | Verify instant and zone/offset per domain requirements |
| `Duration`, `Period` | Duration | Verify units and values after conversion |
| Enum | String | Stored value defaults to `enum.name()` |
| `BigDecimal`, `BigInteger` | String | Not a numeric property for direct arithmetic operations |
| `UUID`, `URI`, `URL` | String | Verify stored string format |
| `java.util.Date` | ISO-8601 UTC String | Timezone normalized to UTC |
| `Point` | Point | Verify CRS and coordinate order |

Example entity with multiple data types:

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.ZonedDateTime;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("TypeSample")
public class TypeSample {

    @Id
    @GeneratedValue
    private Long id;

    private String code;
    private LocalDate issuedOn;
    private ZonedDateTime createdAt;
    private PaymentStatus status;
    private BigDecimal amount;

    protected TypeSample() {
    }

    public TypeSample(
        String code,
        LocalDate issuedOn,
        ZonedDateTime createdAt,
        PaymentStatus status,
        BigDecimal amount
    ) {
        this.code = code;
        this.issuedOn = issuedOn;
        this.createdAt = createdAt;
        this.status = status;
        this.amount = amount;
    }

    public Long getId() { return id; }
    public LocalDate getIssuedOn() { return issuedOn; }
    public ZonedDateTime getCreatedAt() { return createdAt; }
    public PaymentStatus getStatus() { return status; }
    public BigDecimal getAmount() { return amount; }
}
```

```java
public enum PaymentStatus {
    PENDING,
    PAID,
    REFUNDED
}
```

Repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface TypeSampleRepository
        extends Neo4jRepository<TypeSample, Long> {
}
```

In the test class, inject the repository and client:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.neo4j.core.Neo4jClient;

@Autowired
TypeSampleRepository samples;

@Autowired
Neo4jClient neo4jClient;
```

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.ZonedDateTime;

import org.junit.jupiter.api.Test;

@Test
void nativeAndConvertedTypesRoundTrip() {
    LocalDate issuedOn = LocalDate.of(2026, 3, 15);
    ZonedDateTime createdAt = ZonedDateTime.parse(
        "2026-03-15T10:30:00+07:00[Asia/Ho_Chi_Minh]"
    );
    BigDecimal amount = new BigDecimal("1250.50");

    TypeSample saved = samples.save(new TypeSample(
        "TYPE-001", issuedOn, createdAt, PaymentStatus.PAID, amount
    ));

    TypeSample loaded = samples.findById(saved.getId()).orElseThrow();
    assertThat(loaded.getIssuedOn()).isEqualTo(issuedOn);
    assertThat(loaded.getCreatedAt()).isEqualTo(createdAt);
    assertThat(loaded.getStatus()).isEqualTo(PaymentStatus.PAID);
    assertThat(loaded.getAmount()).isEqualByComparingTo(amount);

    String storedStatus = neo4jClient.query("""
            MATCH (s:TypeSample {code: $code})
            RETURN s.status AS value
            """)
        .bind("TYPE-001").to("code")
        .fetchAs(String.class)
        .one()
        .orElseThrow();

    String storedAmount = neo4jClient.query("""
            MATCH (s:TypeSample {code: $code})
            RETURN s.amount AS value
            """)
        .bind("TYPE-001").to("code")
        .fetchAs(String.class)
        .one()
        .orElseThrow();

    assertThat(storedStatus).isEqualTo("PAID");
    assertThat(storedAmount).isEqualTo("1250.50");
}
```

The test snippet assumes `TypeSampleRepository samples` and `Neo4jClient neo4jClient` are injected. Compare `BigDecimal` using `isEqualByComparingTo` when checking numeric value; if scale is part of the domain contract, also check `scale()` or the stored string as shown.

### Edge Cases to Watch Out For

- Enums are stored by constant name. Renaming `PAID` to `SETTLED` can prevent old data from deserializing; treat this as a data schema change with an appropriate migration.
- `BigDecimal`/`BigInteger` are stored as Strings under default conversions. If arithmetic is needed in Cypher, also store integer minor units or design an explicit numeric property.
- `java.util.Date` is normalized to UTC when stored as an ISO-8601 String. If business logic needs the original timezone, use `ZonedDateTime` or store the zone separately.
- A `null` value in Neo4j equates to a non-existent property; writing `null` can remove an existing property. Test property removal separately if logic depends on it.
- Neo4j properties are not meant for storing arbitrary nested POJOs directly. Use nodes/relationships, `@CompositeProperty` for suitable maps, or custom converters.

## 7. Testing Bidirectional Custom Converters

When the domain defines a custom value object, such as `Money`, SDN needs to know how to convert it into a Neo4j Driver-supported type and how to reconstruct the object on read. For entity properties, a converter must support both directions: `Money -> Value` and `Value -> Money`. If a converter only serves custom query parameters, the write direction to `Value` may suffice.

Example value object storing money in minor units to avoid floating-point errors:

```java
public record Money(long minorUnits, String currency) {

    public Money {
        if (minorUnits < 0) {
            throw new IllegalArgumentException("minorUnits must not be negative");
        }
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("currency must be an ISO code");
        }
    }
}
```

Converter encoding `Money` into a Neo4j Driver String `Value` in `CURRENCY:minorUnits` format:

```java
import java.util.Set;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.core.convert.TypeDescriptor;
import org.springframework.core.convert.converter.GenericConverter;

public class MoneyConverter implements GenericConverter {

    @Override
    public Set<ConvertiblePair> getConvertibleTypes() {
        return Set.of(
            new ConvertiblePair(Money.class, Value.class),
            new ConvertiblePair(Value.class, Money.class)
        );
    }

    @Override
    public Object convert(
        Object source,
        TypeDescriptor sourceType,
        TypeDescriptor targetType
    ) {
        if (Money.class.isAssignableFrom(sourceType.getType())) {
            Money money = (Money) source;
            return Values.value(money.currency() + ":" + money.minorUnits());
        }

        if (Value.class.isAssignableFrom(sourceType.getType())) {
            String encoded = ((Value) source).asString();
            String[] parts = encoded.split(":", 2);
            if (parts.length != 2) {
                throw new IllegalArgumentException("Invalid Money value: " + encoded);
            }
            return new Money(Long.parseLong(parts[1]), parts[0]);
        }

        throw new IllegalArgumentException(
            "Unsupported conversion from " + sourceType.getType()
        );
    }
}
```

Registering the converter in `Neo4jConversions`:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;

@Configuration(proxyBeanMethods = false)
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        return new Neo4jConversions(List.of(new MoneyConverter()));
    }
}
```

SDN uses this `Neo4jConversions` bean instead of just its internal default converter set. If the application has multiple converters, register them in the same collection. Do not expect a `Converter` class to be scanned and registered automatically merely because it has `@Component`; custom conversions must be supplied to `Neo4jConversions`.

Entity and repository using the value object:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Invoice")
public class Invoice {

    @Id
    @GeneratedValue
    private Long id;

    private String number;
    private Money total;

    protected Invoice() {
    }

    public Invoice(String number, Money total) {
        this.number = number;
        this.total = total;
    }

    public Long getId() { return id; }
    public Money getTotal() { return total; }
}
```

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface InvoiceRepository extends Neo4jRepository<Invoice, Long> {
}
```

The integration test must import the configuration containing the converter if it is not component-scanned in the test context:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.neo4j.core.Neo4jClient;

@DataNeo4jTest
@Import(Neo4jConversionConfiguration.class)
class InvoiceConversionTest {

    @Autowired
    InvoiceRepository invoices;

    @Autowired
    Neo4jClient neo4jClient;

    @Test
    void customValueObjectIsWrittenAndReadBack() {
        Invoice saved = invoices.save(
            new Invoice("INV-1001", new Money(125000, "VND"))
        );

        Invoice loaded = invoices.findById(saved.getId()).orElseThrow();
        assertThat(loaded.getTotal()).isEqualTo(new Money(125000, "VND"));

        String rawValue = neo4jClient.query("""
                MATCH (i:Invoice {number: $number})
                RETURN i.total AS total
                """)
            .bind("INV-1001").to("number")
            .fetchAs(String.class)
            .one()
            .orElseThrow();

        assertThat(rawValue).isEqualTo("VND:125000");
    }
}
```

This test verifies three independent things: the converter is registered by Spring, SDN uses the converter when writing the entity, and SDN uses the reverse direction when hydrating the entity. Reading the raw property via `Neo4jClient` confirms the storage contract rather than only asserting the object after reverse conversion.

## 8. Global Converters vs. Property-Level Converters

SDN provides two main ways to apply custom conversions:

| Approach | Scope | When to Use |
|---|---|---|
| `Neo4jConversions` with `GenericConverter` | Every property/parameter with a matching source type | A value object used consistently across multiple entities |
| `@ConvertWith` | A specific property on a node or relationship properties | Same Java type but different fields require different storage formats |

With `@ConvertWith`, the converter implements `Neo4jPersistentPropertyConverter` and is referenced via the annotation or a Spring bean. This is helpful when a single Java type needs different representations per field. Write integration tests for each annotated field, especially if the converter has property- or metadata-dependent logic.

If a converter is used for query method parameters without storing an entity property, test `@Query` parameter binding specifically. A one-way converter to Neo4j `Value` can suffice in that case; do not assume bidirectional entity mapping works without testing read-back.

## 9. Testing Unsupported Properties and Null Data

Not every Java object can become a Neo4j property. Node/relationship properties must be Neo4j-supported data types, such as scalars, temporals, points, or valid lists. A nested POJO, arbitrary map, or complex object structure must be modeled explicitly.

| Java Data | Appropriate Storage |
|---|---|
| A domain object with its own identity and relationships | Split into a `@Node` linked with `@Relationship` |
| Map to flatten into multiple properties | Consider `@CompositeProperty` |
| Value object to encode into a single property | Use a custom converter |
| Collection of valid scalars | Store as a list property and verify element types |
| `null` value | Property is absent in the graph |

Example test verifying that a null property is not stored:

```java
Boolean propertyIsAbsent = neo4jClient.query("""
        MATCH (i:Invoice {number: $number})
        RETURN i.optionalNote IS NULL AS absent
        """)
    .bind("INV-1001").to("number")
    .fetchAs(Boolean.class)
    .one()
    .orElseThrow();

assertThat(propertyIsAbsent).isTrue();
```

In Cypher, accessing a non-existent property returns `null`; this also makes `IS NULL` evaluate to true. If you need to distinguish an absent property from a specific domain state, use an explicit domain value instead of relying on null.

Do not test only the happy write path. For converters, add tests for malformed data, invalid currencies, unparseable strings, and out-of-range values. Errors should surface clearly during conversion instead of silently constructing an invalid object.

## 10. Unit Testing Converters vs. Integration Mapping Tests

Converter unit tests are fast and do not need Neo4j:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.neo4j.driver.Value;
import org.springframework.core.convert.TypeDescriptor;

class MoneyConverterTest {

    private final MoneyConverter converter = new MoneyConverter();

    @Test
    void convertsMoneyToDriverValueAndBack() {
        Money original = new Money(125000, "VND");

        Value encoded = (Value) converter.convert(
            original,
            TypeDescriptor.valueOf(Money.class),
            TypeDescriptor.valueOf(Value.class)
        );

        Money decoded = (Money) converter.convert(
            encoded,
            TypeDescriptor.valueOf(Value.class),
            TypeDescriptor.valueOf(Money.class)
        );

        assertThat(encoded.asString()).isEqualTo("VND:125000");
        assertThat(decoded).isEqualTo(original);
    }
}
```

Unit tests verify encode/decode logic, yet do not prove Spring has registered the converter. Integration tests with `@DataNeo4jTest` from the previous section verify that `Neo4jConversions`, entity converters, and the database work together.

## 11. Common Testing Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Generated ID remains `null` after save | Entity lacks `@GeneratedValue`, wrong ID type/strategy, or test does not inspect returned entity | Check annotations, use entity returned from `save()`, and verify repository mapping |
| ID changes or test depends on a specific number | Test assumes internal IDs have fixed values | Check non-null, reloadability, and entity identity only |
| Business ID creates duplicate node instead of updating | Missing `@Version` | Add `@Version Long` and keep null when creating new objects |
| Version does not increment | Code manually sets version, misconfigured mapping, or test ignores saved entity | Let SDN manage version and inspect save/read-back results |
| Stale save does not throw exception in test | Both saves share an unsuitable snapshot/transaction or fail to use two independent objects | Load entity twice and use separate transaction boundaries for concurrency tests |
| `@DataNeo4jTest` fails to connect to DB | Test slice does not create a database/URI automatically | Use Testcontainers or Test Harness and configure `@DynamicPropertySource` |
| Converter is not invoked | Not registered in `Neo4jConversions` or test context does not import configuration | Register bean and `@Import` configuration in the test |
| Converter writes cleanly but fails on read | Only implemented `CustomType -> Value` | Register `Value -> CustomType` as well for entity properties |
| Old enum values fail to deserialize | Enum constant renamed after data was already stored | Keep compatible names or migrate data before deployment |
| `BigDecimal` cannot be used in Cypher arithmetic | Stored as String by default | Store integer minor units or convert to a suitable numeric type |
| Date shifts timezone | Using `java.util.Date` expecting original timezone preservation | Use `ZonedDateTime` or store zone separately |
| Null property still appears in assertions | Confusing null with a populated property | Check `IS NULL` or `keys(node)` to verify property absence |
| Tests pass but production mapping differs | Tests use a different Neo4j/Testcontainers version than deployment | Pin compatible Neo4j image and run integration tests on target version |

## 12. Checklist for Reliable Mapping Tests

- [ ] Test database is isolated, never connected to a shared database.
- [ ] Neo4j container version matches the deployment environment.
- [ ] Generated IDs are checked after `save()` and after `findById()`.
- [ ] Business IDs are tested alongside `@Version Long`.
- [ ] Version starts at `0`, increments on update, and is never mutated manually in code.
- [ ] Two independent snapshots are used to test optimistic locking.
- [ ] Temporal types, enums, decimals, and UUIDs round-trip cleanly.
- [ ] Actual stored property types are checked when they differ from Java types.
- [ ] Custom converters are unit tested and integration tested via `Neo4jConversions`.
- [ ] Bidirectional conversion is tested when used on entity properties.
- [ ] Null values, malformed input, and unsupported types are tested.
- [ ] Test transactions/cleanup prevent data from leaking across tests.

## 13. Self-Check

1. Why should generated ID tests only check that the ID is non-null and reloadable instead of asserting a specific number?
2. When using a business ID, why is `@Version` necessary for SDN to distinguish new entities from existing ones?
3. Which Java data type does SDN use for versioning, and what is responsible for incrementing it?
4. How do you create two snapshots with the same version and prove the stale snapshot is rejected?
5. Why does `@DataNeo4jTest` require Testcontainers or Test Harness to have a real database?
6. What default transaction does `@DataNeo4jTest` apply, and how does it affect optimistic locking tests?
7. How are Enums and `BigDecimal` stored under default conversions?
8. Why might `BigDecimal` stored as a String be unsuitable for Cypher arithmetic?
9. When must a custom converter support both `Money -> Value` and `Value -> Money`?
10. How do `Neo4jConversions` and `@ConvertWith` differ in scope?
11. Why are converter unit tests insufficient to prove a converter is registered with Spring Data Neo4j?
12. How does Neo4j represent null properties, and how should tests verify them?

A strong mapping test suite verifies the two-way contract between Java entities and the graph. Test generated IDs and business IDs separately, use `@Version Long` to verify updates and stale snapshots, check both Java values and stored Neo4j properties, and test custom converters at both unit and integration levels. `@DataNeo4jTest` combined with Neo4j Testcontainers provides a realistic foundation to confirm repositories, mapping context, conversion service, and transaction infrastructure work together.

## References

- [Spring Data Neo4j — Testing with Spring Boot and `@DataNeo4jTest`](https://docs.spring.io/spring-data/neo4j/reference/testing/testing-with-spring-boot.html)
- [Spring Data Neo4j — Conversions and supported Java types](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Spring Data Neo4j — Metadata-based mapping, IDs and optimistic locking](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j — `Neo4jConversions` API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/Neo4jConversions.html)
- [Neo4j Java Driver Manual — Type mapping](https://neo4j.com/docs/java-manual/current/data-types/)
- [Testcontainers — Neo4j module](https://java.testcontainers.org/modules/databases/neo4j/)
