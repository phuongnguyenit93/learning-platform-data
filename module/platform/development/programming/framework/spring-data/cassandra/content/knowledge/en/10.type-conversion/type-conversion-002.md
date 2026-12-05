# Distinguishing Spring Converter from Java Driver TypeCodec

## 1. The type conversion problem in Spring Data Cassandra

A **Spring Data Cassandra** application stores data in Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, or CQL statements. On the Java side, a property may be a domain type such as `EmailAddress`, `Money`, `OrderStatus`, or a project-defined value object. In the Cassandra table, the corresponding value is typically a CQL type such as `text`, `decimal`, `uuid`, or a UDT.

Between the **Java domain object** and the **bytes transmitted over the native protocol**, there are two conversion layers with distinct responsibilities:

```mermaid
flowchart LR
    A["Domain object<br/>EmailAddress"] -->|Spring Converter| B["Storable Java type<br/>String"]
    B -->|Java Driver TypeCodec| C["CQL value on the wire<br/>text bytes"]
    C --> D["Cassandra table<br/>email text"]
    D -->|Driver TypeCodec decode| E["String"]
    E -->|Spring Converter read| F["EmailAddress"]
```

When you need to **transform a value object into a Java type that Spring Data Cassandra already understands for entity mapping**, you typically use `org.springframework.core.convert.converter.Converter` and register it with **Spring Data Cassandra custom conversions**. When you need to **define how the Java Driver encodes/decodes a Java type corresponding to a CQL type at the protocol level**, you use `com.datastax.oss.driver.api.core.type.codec.TypeCodec`.

These two mechanisms are not interchangeable in every situation. They address two different boundaries in the read/write pipeline; choosing the wrong layer can cause the repository to fail to recognize the type, `CqlSession` to fail to find a codec, or values to be converted twice.

## 2. Quick comparison table

| Criterion | Spring `Converter<S, T>` | Java Driver `TypeCodec<T>` |
| --- | --- | --- |
| Library | Spring Core / Spring Data Cassandra | Apache Cassandra Java Driver 4.x |
| Primary use | Mapping entity ↔ Cassandra-supported Java type | Java value ↔ binary representation of a **CQL type** |
| Context | `MappingCassandraConverter`, repositories, `CassandraTemplate` | `CqlSession`, bound statements, `Row`, driver |
| Main contract | `T convert(S source)` | `getCqlType`, `getJavaType`, `encode`, `decode`, `format`, `parse` |
| Need to handle `ByteBuffer` manually? | No | Possibly; usually delegate to a built-in codec |
| Understands entity annotations? | Can participate in mapping via Spring Data metadata | Unaware of `@Table`, `@Column`, `@PrimaryKey` |
| Registration | `CassandraCustomConversions` / Spring Data configuration | `CqlSessionBuilder.addTypeCodecs(...)` or appropriate codec registry config |
| Scope of effect | Read/write paths going through Spring Data mapping | Driver interaction paths where the registry selects a codec |
| Typical cases | `EmailAddress ↔ String`, `Money ↔ BigDecimal` | Customizing CQL `text` ↔ `EmailAddress` mapping when using the driver directly |

**Do not equate** `CassandraCustomConversions` with the driver's `CodecRegistry`. Registering a Spring `Converter` does not automatically make `row.get("email", EmailAddress.class)` in the driver understand `EmailAddress`. Conversely, registering only a driver `TypeCodec<EmailAddress>` **does not guarantee** that Spring Data treats `EmailAddress` as a simple property and maps the entity correctly; that still depends on the mapping metadata and Spring Data conversion configuration in use.

## 3. Example model: `EmailAddress` value object

Suppose an application manages contacts. Email is a domain type: instead of letting every service use raw strings, we define a value object.

```java
public record EmailAddress(String value) {

    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
    }
}
```

The `record` here illustrates **Java 17+**. Full email validation rules in a real system may be stricter. The goal of this lesson is type conversion, not building a complete email address validator.

CQL schema:

```sql
CREATE KEYSPACE IF NOT EXISTS demo_conversion
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS demo_conversion.contacts_by_id (
    contact_id uuid PRIMARY KEY,
    email text,
    display_name text
);
```

`SimpleStrategy` and replication factor 1 are **only for practicing on a local single-node Cassandra instance**. In an actual deployment cluster, choose `NetworkTopologyStrategy` and replication appropriate for your topology.

The goal is to store an `EmailAddress("user@example.com")` in the CQL column `email text`, then read it back as `EmailAddress` without forcing business logic to handle `String` everywhere.

The two approaches below are **two separate illustrative options**. You do not need to apply both simultaneously to the same property.

## 4. Approach A: Spring Converter for entity mapping

### 4.1. Create the write converter `EmailAddress → String`

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class EmailAddressWriteConverter
        implements Converter<EmailAddress, String> {

    @Override
    public String convert(EmailAddress source) {
        return source.value();
    }
}
```

The input is the **domain type**, and the output is a Java `String`. The driver already has a codec for `String ↔ text`, so the Spring Converter **does not need to know** about byte encoding or the native protocol.

### 4.2. Create the read converter `String → EmailAddress`

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class EmailAddressReadConverter
        implements Converter<String, EmailAddress> {

    @Override
    public EmailAddress convert(String source) {
        return new EmailAddress(source);
    }
}
```

`@WritingConverter` and `@ReadingConverter` help distinguish the **conversion direction** of a converter in Spring Data, especially when source/target types can be used in multiple contexts. They are not Java Driver annotations and do not automatically register the converter in Cassandra's registry unless the project explicitly registers it.

Spring conversion typically does not invoke `convert` for `null`; when data being read may be missing, design entity validation and null handling at the appropriate layer. Do not assume conversion will turn a `null` CQL cell into `new EmailAddress(null)` and succeed.

### 4.3. Register with CassandraCustomConversions

In a Spring Boot application using Spring Data Cassandra, the configuration can define a Cassandra-specific conversions bean:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.convert.CassandraCustomConversions;

@Configuration
public class CassandraConversionConfiguration {

    @Bean
    CassandraCustomConversions cassandraCustomConversions() {
        return new CassandraCustomConversions(List.of(
            new EmailAddressWriteConverter(),
            new EmailAddressReadConverter()
        ));
    }
}
```

In this snippet, the two converters are registered **with Spring Data Cassandra**; Spring Boot can provide `MappingCassandraConverter` and repositories that use that configuration. If the project already has a `CassandraCustomConversions` bean, **merge the converters into the existing bean** rather than creating competing beans or overriding active custom configuration.

The APIs for constructing and customizing `CassandraCustomConversions` may offer additional options across different Spring Data generations. When using a specific version, check its reference documentation and verify in an integration test that the converters are actually applied to the entity.

### 4.4. Entity and repository using the value object

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.CassandraType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("contacts_by_id")
public class Contact {

    @PrimaryKey("contact_id")
    private UUID contactId;

    @Column("email")
    @CassandraType(type = CassandraType.Name.TEXT)
    private EmailAddress email;

    @Column("display_name")
    private String displayName;

    protected Contact() {
    }

    public Contact(UUID contactId, EmailAddress email, String displayName) {
        this.contactId = contactId;
        this.email = email;
        this.displayName = displayName;
    }

    public UUID getContactId() {
        return contactId;
    }

    public EmailAddress getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

`@CassandraType(type = CassandraType.Name.TEXT)` specifies the **expected CQL type** for the mapped property. Whether the property is `EmailAddress` or `String`, it still requires the Spring Data layer converter shown above; the annotation does not automatically install a new `TypeCodec` into the driver.

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ContactRepository
        extends CassandraRepository<Contact, UUID> {
}
```

With the default keyspace `demo_conversion`, a service can use:

```java
UUID id = UUID.randomUUID();

repository.save(new Contact(
    id, new EmailAddress("user@example.com"), "User A"
));

Contact loaded = repository.findById(id).orElseThrow();
EmailAddress email = loaded.getEmail();
```

On the write path, Spring Data converts `EmailAddress → String`, and the Java Driver encodes `String → text`. The read path does the reverse. This is the **typical case for choosing a Spring Converter** because the requirement is primarily at the entity/repository level.

### 4.5. What does Spring Converter affect and not affect?

It can affect:

- The `EmailAddress` property of an entity through Spring Data Cassandra mapping.
- Corresponding operations in repositories or `CassandraTemplate` when using entity mapping.
- How Spring Data constructs/reads values through registered conversion paths.

It does **not** automatically change:

- The CQL column `email text` into a new Cassandra type.
- The Java Driver's default `text ↔ String` codec.
- Direct Java Driver `Row` reads requesting the `EmailAddress` type.
- Partition keys, clustering order, consistency levels, or the number of partitions read.

For example, `row.getString("email")` in direct Java Driver code still returns a `String` as usual. Spring custom conversions do not implicitly participate in that call.

## 5. Approach B: Java Driver TypeCodec for encoding/decoding

### 5.1. Why does the driver need TypeCodec?

The Java Driver knows how to convert between **CQL types** and **supported Java types**. When sending a bound statement, the driver must encode values into binary form according to the protocol; when receiving data from Cassandra, it decodes bytes into Java types.

Common mappings **already have default codecs**:

| CQL type | Common Java type | Need a custom TypeCodec? |
| --- | --- | --- |
| `text` | `String` | Usually no |
| `uuid`, `timeuuid` | `UUID` | Usually no |
| `timestamp` | `Instant` | Usually no |
| `decimal` | `BigDecimal` | Usually no |
| `list<text>` | `List<String>` | Usually no, if using default types |
| `text` | `EmailAddress` | May be needed if you want the driver to read/write `EmailAddress` directly |

**TypeCodec is not a schema manager.** Registering a codec for `text ↔ EmailAddress` does not change the `email` column into a new CQL type. The schema remains `text`; the codec simply tells the driver how to convert values.

### 5.2. Key methods of TypeCodec

A `TypeCodec<T>` in Java Driver 4.x typically provides:

```java
DataType getCqlType();
GenericType<T> getJavaType();
ByteBuffer encode(T value, ProtocolVersion protocolVersion);
T decode(ByteBuffer bytes, ProtocolVersion protocolVersion);
String format(T value);
T parse(String value);
```

Where:

- `getCqlType()` states **which CQL type** the codec serves.
- `getJavaType()` states **which Java type** the codec serves, including generic type information if needed.
- `encode` / `decode` handle the **binary format of the native protocol**.
- `format` / `parse` handle **textual CQL literal representations**, which are completely separate from encoding/decoding bytes on the wire.

Do not hand-write `UTF-8` manipulation, byte order handling, or binary layouts for a CQL type that already has a standard codec unless there is a genuine special protocol requirement. You can **delegate** to the standard codec and only convert the domain type at the outer boundary.

### 5.3. Writing a custom codec by delegating to `TypeCodecs.TEXT`

The following example is **an alternative approach** to the Spring custom conversions above when working directly with the Java Driver.

```java
import java.nio.ByteBuffer;

import com.datastax.oss.driver.api.core.ProtocolVersion;
import com.datastax.oss.driver.api.core.type.DataType;
import com.datastax.oss.driver.api.core.type.DataTypes;
import com.datastax.oss.driver.api.core.type.codec.TypeCodec;
import com.datastax.oss.driver.api.core.type.codec.TypeCodecs;
import com.datastax.oss.driver.api.core.type.reflect.GenericType;

public final class EmailAddressCodec implements TypeCodec<EmailAddress> {

    @Override
    public DataType getCqlType() {
        return DataTypes.TEXT;
    }

    @Override
    public GenericType<EmailAddress> getJavaType() {
        return GenericType.of(EmailAddress.class);
    }

    @Override
    public ByteBuffer encode(
            EmailAddress value, ProtocolVersion protocolVersion) {
        return TypeCodecs.TEXT.encode(
            value == null ? null : value.value(), protocolVersion);
    }

    @Override
    public EmailAddress decode(
            ByteBuffer bytes, ProtocolVersion protocolVersion) {
        String value = TypeCodecs.TEXT.decode(bytes, protocolVersion);
        return value == null ? null : new EmailAddress(value);
    }

    @Override
    public String format(EmailAddress value) {
        return TypeCodecs.TEXT.format(
            value == null ? null : value.value());
    }

    @Override
    public EmailAddress parse(String value) {
        String parsed = TypeCodecs.TEXT.parse(value);
        return parsed == null ? null : new EmailAddress(parsed);
    }
}
```

Here, the **standard codec `TypeCodecs.TEXT`** handles binary/literal encoding of the CQL `text` type, while `EmailAddressCodec` only adds wrapping or unwrapping of the value object. This reduces the risk of implementing the protocol incorrectly.

Guidelines when implementing a codec:

1. **Null:** `encode(null)` can return `null` to represent SQL/CQL null; `decode(null)` must return an appropriate value. Avoid constructing an invalid domain object from null.
2. **Stateless:** codecs are typically shared across multiple requests; keep them immutable and thread-safe.
3. **Type and representation:** `getCqlType()` must match the actual column; `getJavaType()` must match the Java type requested by statements/rows.
4. **Literals:** `format`/`parse` must properly handle CQL literal syntax, quotes, and escaping; delegate to standard codecs to avoid mistakes.
5. **Edge values:** test Unicode strings, empty strings, special characters, `null`, invalid values, and legacy data.

### 5.4. Registering the codec on `CqlSession`

When **creating a session manually** with the Java Driver:

```java
import com.datastax.oss.driver.api.core.CqlSession;

try (CqlSession session = CqlSession.builder()
        .addTypeCodecs(new EmailAddressCodec())
        // Add contact points, local DC, and auth appropriate for the environment.
        .build()) {

    // Perform direct Java Driver operations here.
}
```

In a Spring Boot application using an **auto-configured `CqlSession`**, avoid accidentally creating an extra session just to install a codec. Configure the builder/driver via the **extension point supported by Boot in your project's version**, so the codec lives in the **exact session used by Spring Data**. The hook name and configuration order depend on the Boot/driver version; verify with an integration test rather than assuming a customizer is automatically invoked.

### 5.5. Using the codec in prepared statements and Row

Assuming `CqlSession` has `EmailAddressCodec` registered, direct driver operations can use:

```java
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

UUID id = UUID.randomUUID();
EmailAddress email = new EmailAddress("user@example.com");

PreparedStatement insert = session.prepare(
    "INSERT INTO demo_conversion.contacts_by_id " +
    "(contact_id, email) VALUES (?, ?)"
);

BoundStatement bound = insert.boundStatementBuilder()
    .setUuid(0, id)
    .set(1, email, EmailAddress.class)
    .build();
session.execute(bound);

PreparedStatement select = session.prepare(
    "SELECT email FROM demo_conversion.contacts_by_id WHERE contact_id = ?"
);
Row row = session.execute(select.bind(id)).one();
EmailAddress readBack = row == null
    ? null
    : row.get("email", EmailAddress.class);
```

At `.set(1, email, EmailAddress.class)` and `.get("email", EmailAddress.class)`, the **Java Driver** looks up the codec matching the CQL type and the requested Java type. If the codec is not registered or the session does not use the configured registry, this direct conversion can fail with a missing codec error.

Conversely, `.getString("email")` or `.get("email", String.class)` can use the built-in `text ↔ String` codec. No custom codec is needed just to read a `String`.

## 6. One domain type, two paths — which one to choose?

For `EmailAddress`, we have two different paths:

```text
Approach A — Spring Data mapping:
Contact.email (EmailAddress)
    -> Spring WritingConverter<EmailAddress, String>
    -> driver codec TEXT<String>
    -> Cassandra column: email text

Approach B — Direct Java Driver:
EmailAddress
    -> EmailAddressCodec (TEXT<EmailAddress>)
    -> Cassandra column: email text
```

| Practical need | Mechanism to consider | Reason |
| --- | --- | --- |
| Entity has a value object field and is read/written primarily via repository | **Spring Converter** | Focuses on domain-to-persistence mapping |
| `CassandraTemplate` maps an entity containing a custom domain type | **Spring Converter** | Integrated at the Spring Data mapping layer |
| Direct use of `CqlSession`/`Row`/bound statements with a new Java type | **TypeCodec** | Requires the driver itself to convert types when binding and reading |
| Need Java ↔ CQL mapping where the driver has no codec | **TypeCodec** | This is the responsibility of the driver codec registry |
| CQL column is `text` and entity uses plain `String` | **No custom conversion needed** | Driver already has the codec; Spring Data already understands `String` |
| Enum/domain type used in a few entities | Usually start with **Spring Converter** or framework-supported mapping | No need to intervene in the native protocol without reason |
| Complex UDT/collections in a Spring Data entity | Prefer framework-supported UDT mapping/annotations; only write converter/codec when needed | Avoids replacing existing codec/UDT mapping infrastructure |

### Why should you not register both for the same value object out of habit?

Suppose you already have `WritingConverter<EmailAddress, String>`. When Spring Data writes the entity, the driver receives a **`String`** and the standard `TEXT` codec handles it. If you simultaneously register a `TypeCodec<EmailAddress>` with the driver, that codec might **never be used** on the entity path because the value was already converted to `String` beforehand.

In another configuration, Spring Data might treat a custom type as a driver simple type and alter the mapping path. Without confirming conversion order, the project may encounter codec mismatch errors, skipped conversions, or incorrect mapping. The reliable approach is to **choose one primary conversion boundary**, verify bind/readback results, and check the documentation for your exact Spring Data/Driver versions.

This is even more important when working with **UDTs**. Spring Data Cassandra has its own UDT mapping mechanism; writing a custom `TypeCodec` to handle a UDT and also writing a UDT ↔ domain converter can create two different paths that are very hard to maintain. Before customizing, check `@UserDefinedType`/framework-supported mapping, the CQL UDT shape, and schema evolution requirements.

## 7. Distinguishing Converter and codec from easily confused mechanisms

### 7.1. `ConversionService` is not the same as `CassandraCustomConversions`

Spring has a general-purpose type conversion system (`ConversionService`) used in many places: HTTP binding, configuration, validation, serialization, or other components. In Spring Data Cassandra, converters used for entity persistence must be **registered in `CassandraCustomConversions`** or the equivalent configuration point used by the framework.

Do not simply add `@Component` to a `Converter` and assume all repositories already use it. Similarly, registering a `Converter` for Spring MVC request binding **does not guarantee** it is used when reading/writing CQL columns.

### 7.2. Jackson JSON is not a Java Driver TypeCodec

If an application chooses to store JSON in a `text` column, serializing a domain object to JSON may happen inside a Spring converter or service. However, the driver ultimately still encodes the **JSON string as a CQL `text` value**. Jackson determines the JSON structure; `TypeCodecs.TEXT` determines the bytes for the CQL string.

Changing the JSON structure does not automatically update the Cassandra schema or indexes. A JSON `text` column does not allow arbitrary efficient queries by JSON field like a document database. Query-driven table design remains the priority.

### 7.3. `@CassandraType` does not replace a codec or converter

`@CassandraType(type = CassandraType.Name.TEXT)` is **CQL type metadata** for mapping. It helps identify the expected data type on the column, but:

- It does not automatically turn `EmailAddress` into `String`.
- It does not automatically register `TypeCodec<EmailAddress>`.
- It does not alter an existing CQL table.
- It does not create indexes, partition keys, or change clustering rules.

### 7.4. `TypeCodec` is not a query performance control mechanism

An optimized codec can reduce per-row encode/decode overhead, but it does **not** make a `WHERE` clause missing a partition key a good query. If an API reads 1,000 partitions to get 20 results, the main issue still lies in the schema, CQL, fan-out, tombstones, or paging — not domain type conversion.

## 8. Handling null, collections, generics, and conversion errors

### Nulls and legacy data

In Cassandra, a column can often have no value or have been deleted. For an `EmailAddress` field, decide clearly:

- Is `email` required at the business layer?
- When reading an old row missing `email`, should it return `null`, be skipped, or report invalid data?
- Should `EmailAddressReadConverter` validate the string on read? If legacy data is invalid, what is the data migration/remediation process?

Do not try to force `null` into a value object whose constructor rejects null. In `TypeCodec`, null handling must follow the driver contract. In Spring Converter, the mapping layer may skip invoking the converter when the source is null.

### Collections and generic types

Suppose the CQL column is `list<text>`. The Java Driver already has a codec for `List<String>`, but the application wants `List<EmailAddress>`:

- **In Spring Data:** consider element-level or collection-level mapping/converters depending on your framework version's capabilities; verify reading/writing a list with multiple elements.
- **In the Java Driver:** you may need a codec with a matching `GenericType<List<EmailAddress>>`, or convert each element before binding `List<String>`.

Do not assume a standalone `TypeCodec<EmailAddress>` is automatically composed into a codec for `List<EmailAddress>` across every version or every bind method. Java generic types undergo type erasure when only `Class<List>` is available; the driver uses `GenericType` to distinguish them when needed.

### Conversion errors must be diagnosed by layer

| Symptom | Layer to inspect first | Example causes |
| --- | --- | --- |
| Repository reports inability to convert `EmailAddress` | Spring Data mapping | Converter not registered, wrong converter direction, mismatched metadata type |
| `Row.get(..., EmailAddress.class)` reports missing codec | Java Driver | `EmailAddressCodec` not registered on session or type pair mismatch |
| Error encoding/decoding CQL data | Driver codec / schema | Codec declares wrong `DataTypes`, invalid byte format |
| Reading entity returns wrong `email` | Spring Data and schema | Wrong column name, wrong field read, converter bypassed, or legacy data |
| Only some elements in a collection fail | Generic mapping / data | Invalid element, incompatible collection codec |
| Slow when scanning history despite correct converter | Query/data model | Hot partition, fan-out, tombstones, unsuitable clustering range |

## 9. Testing conversions to avoid deployment-only surprises

You should test at **two levels**, matching the boundaries your project customizes.

### 9.1. Unit testing converters/codecs

For a Spring converter:

```java
EmailAddress source = new EmailAddress("user@example.com");

String cqlJavaValue = new EmailAddressWriteConverter().convert(source);
EmailAddress restored =
    new EmailAddressReadConverter().convert(cqlJavaValue);

assert cqlJavaValue.equals("user@example.com");
assert restored.equals(source);
```

For a Java Driver codec:

```java
import com.datastax.oss.driver.api.core.ProtocolVersion;

EmailAddressCodec codec = new EmailAddressCodec();
EmailAddress source = new EmailAddress("user@example.com");

var bytes = codec.encode(source, ProtocolVersion.V4);
EmailAddress restored = codec.decode(bytes, ProtocolVersion.V4);

assert restored.equals(source);
assert codec.getCqlType().equals(DataTypes.TEXT);
```

`assert` in the snippets above merely illustrates the idea; in a project, use JUnit/AssertJ per your team's conventions. Also test null, Unicode characters, long strings, strings with quotes, and invalid values.

### 9.2. Integration testing against real Cassandra

For the Spring Converter approach:

1. Create the keyspace, the `contacts_by_id` table, and configure the session to point to the right keyspace.
2. Save `Contact(UUID, EmailAddress, ...)` via the repository.
3. Read it back via the repository and verify the Java property is an `EmailAddress` with the expected value.
4. Query directly with CQL `SELECT email ... WHERE contact_id = ?`, verifying the column is actually stored as `text` with the expected content.
5. Test a legacy row with null or missing `email` to check whether mapping satisfies business rules.

For the Java Driver TypeCodec approach:

1. Create a `CqlSession` **with the proper codec registry**.
2. Bind `EmailAddress` into a prepared statement via `set(..., EmailAddress.class)`.
3. Read via `row.get("email", EmailAddress.class)` and compare objects.
4. Read via `row.getString("email")` to confirm the CQL representation is still a string.
5. Intentionally run the same operation on a session **without the custom codec registered** to confirm the failure mode that helps detect missing configuration.

If a project uses both repositories and the direct driver simultaneously, test **each read/write path**. An integration test through the repository alone does not prove direct driver code has the codec registered, and vice versa.

### 9.3. Testing consistency and operational boundaries

Especially when a `Converter` encodes data into JSON or a custom string format, check whether representation changes break reading older data. With denormalized tables, ensure the same domain type is mapped consistently across all write paths.

Technically correct codecs and converters **do not guarantee** that newly written data is immediately readable from every replica or that tables stay synchronized. You must still select a consistency level appropriate for the topology, use paging state properly for queries, and design tables around partition keys and clustering columns. Measure rows read, fan-out, and p95/p99 latency before blaming type conversion for performance issues.

## 10. Scenario exercises

**Exercise 1 — Domain value object:** The `accounts_by_id` table has columns `account_id uuid PRIMARY KEY` and `currency_code text`. The entity uses `CurrencyCode` instead of `String`. Write `CurrencyCodeWriteConverter`, `CurrencyCodeReadConverter`, register them via `CassandraCustomConversions`, and explain why no new `TypeCodec` is needed.

**Exercise 2 — Direct driver:** An application uses `CqlSession` to write `IPAddress` into a CQL `text` column; a developer wants to call `.set(..., IPAddress.class)` and `row.get(..., IPAddress.class)`. Explain what `TypeCodec<IPAddress>` is needed, how to leverage the built-in `TEXT` codec, and where it must be registered.

**Exercise 3 — Converter not applied:** A repository returns `String` instead of the expected value object, even though the team put `@Component` on two Spring converters. Propose steps to inspect the `CassandraCustomConversions` bean, property mapping, and integration tests to verify the conversion path.

**Exercise 4 — Schema change:** The team wants to replace `email text` with a Cassandra UDT containing `local_part` and `domain`. Does changing a `TypeCodec` or `Converter` automatically update the CQL schema? Describe the changes to consider across DDL, data migration, mapping, and compatibility with old rows.

**Exercise 5 — Performance:** An API reads hundreds of partitions to find the 20 latest transactions; the team wants to write a faster `TypeCodec`. Explain why the first priorities must be query-driven table design, pagination, and reducing the number of partitions read, and when measuring encode/decode actually becomes worthwhile.

### Self-check questions

1. At which boundaries on the write and read paths do Spring Converter and Java Driver TypeCodec sit?
2. When an entity contains `EmailAddress` while the table stores `text`, which mechanism is usually most appropriate?
3. Why does adding a Spring `Converter` not automatically enable `Row.get("email", EmailAddress.class)`?
4. What roles do `TypeCodec.getCqlType()` and `getJavaType()` play in codec selection?
5. How do `encode/decode` differ from `format/parse`?
6. Why is no custom codec needed for CQL `uuid` when the Java property is `UUID`?
7. Why does `@CassandraType` neither create schemas nor replace custom conversions?
8. How should a multi-field value object stored as a UDT be evaluated before writing a custom codec?
9. Which tests confirm that both the repository and direct driver paths read and write properly?

## Conclusion

**Spring Converter** handles **value transformation at the Spring Data entity mapping layer**; **Java Driver TypeCodec** handles **mapping between Java types and CQL types at the protocol/driver layer**. For value objects stored in simple CQL columns and accessed primarily through repositories or `CassandraTemplate`, typically start with `@WritingConverter`, `@ReadingConverter`, and `CassandraCustomConversions`. When code using `CqlSession`, `Row`, or bound statements directly needs to read/write a new Java type, use `TypeCodec` and register it on the right session. Customize only the layer that genuinely needs it; test both write and read paths, avoid double conversion, and continue designing schemas, partition keys, paging, and consistency levels according to distributed Cassandra query patterns.
