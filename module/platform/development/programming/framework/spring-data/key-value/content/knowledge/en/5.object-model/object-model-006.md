# Distinguishing Mapping Metadata from Data Conversion or Serialization

When Spring Data KeyValue stores an entity, three distinct concerns are frequently confused: **mapping metadata** describes the structure and meaning of the entity; **data conversion** transforms a Java value or type into a form the storage layer can use; **serialization** encodes data into a transport or storage format such as JSON or a byte array. These three concerns may cooperate in the same flow, yet they solve different problems.

In `SPRING_DATA_KEY_VALUE`, metadata helps Spring Data recognize the entity, ID, and keyspace. The template and adapter collaborate to perform storage operations. Specific conversion and serialization details depend on the configured converters, adapter, and backend. With `MapKeyValueAdapter`, values can be kept directly as in-memory objects, so a JSON or byte-array encoding step is not necessarily present.

## 1. Three Concepts Answering Three Different Questions

| Concept | Question It Answers | Example |
|---|---|---|
| Mapping metadata | What is the entity's structure? Which property is the ID? Which keyspace does the entity belong to? Which properties matter to persistence mapping? | `@Id`, `@KeySpace`, metadata from `MappingContext` |
| Data conversion | How is one Java value or type represented using another type? | `Money` to `BigDecimal`, `String` to `UUID`, enum to string |
| Serialization | What format is the data encoded into for transport or storage? | Object to JSON string, JSON to UTF-8 bytes, object to BSON |

Metadata describes; converters convert; serializers encode. An adapter may use one or more of these mechanisms depending on its contract and backend.

## 2. Mapping Metadata Describes the Entity

Spring Data uses metadata to understand a domain class's structure without requiring every repository to hand-write access rules for each property. The mapping infrastructure can analyze the class, properties, and annotations to build a model describing the entity along with its persistent properties.

Example:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class Order {

    @Id
    private UUID id;

    private String customerId;
    private BigDecimal total;
    private String status;

    @Transient
    private String displayLabel;

    protected Order() {
    }

    public Order(UUID id, String customerId,
                 BigDecimal total, String status) {
        this.id = id;
        this.customerId = customerId;
        this.total = total;
        this.status = status;
    }
}
```

From this model, metadata can indicate that:

- The entity type is `Order`.
- The entity's keyspace is specified as `orders`.
- The `id` property is annotated with `@Id` and serves as the record identifier.
- `customerId`, `total`, and `status` are persistent data properties of the entity.
- `displayLabel` is annotated with `@Transient`, so it is excluded from persisted data according to Spring Data's mapping rules.

Metadata does not turn a `UUID` into a string, produce JSON, or write data to a backend on its own. It provides information so mapping and storage components know how to handle the entity.

### Metadata Is Not Database Schema

In some database systems, metadata may be used to generate or validate schemas. In the KeyValue model, there is no universal relational schema that Spring Data generates automatically across all adapters. `@KeySpace("orders")` designates the keyspace according to KeyValue rules; it does not automatically create a SQL table named `orders`, an index on `customerId`, or foreign key constraints.

Similarly, `@Id` identifies the entity's identifier property in mapping. It does not imply every backend automatically creates a physical unique index in the exact same way. Final storage semantics depend on the adapter and backend.

## 3. Data Conversion Changes How Values Are Represented

Conversion typically happens between two data types. For instance, the domain model might use a `Money` type to represent an amount and currency, while the storage layer or backend protocol needs a simpler type.

```java
import java.math.BigDecimal;

public class Money {

    private final BigDecimal amount;
    private final String currency;

    public Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

A converter can convert `Money` into a string using a clear convention:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class MoneyToStringConverter
        implements Converter<Money, String> {

    @Override
    public String convert(Money source) {
        return source.getAmount().toPlainString()
                + " " + source.getCurrency();
    }
}
```

A reading-direction converter can restore the domain type:

```java
import java.math.BigDecimal;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public class StringToMoneyConverter
        implements Converter<String, Money> {

    @Override
    public Money convert(String source) {
        String[] parts = source.split(" ", 2);
        return new Money(new BigDecimal(parts[0]), parts[1]);
    }
}
```

`@WritingConverter` and `@ReadingConverter` describe the conversion direction once registered in the custom conversions mechanism used by the mapping infrastructure. Simply declaring a converter class does not mean Spring automatically applies it; the converter must be registered with the appropriate mapping/conversion configuration of the adapter or application.

Conversion must preserve data semantics. The example above assumes the string always has the form `amount currency`. In a real application, validate input, handle malformed formats, and standardize decimal formatting, currency codes, and data versioning.

## 4. Serialization Encodes Data into a Storage or Transport Format

Serialization typically converts an object or data structure into a string or byte sequence. Example with Jackson:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper objectMapper = new ObjectMapper();

byte[] payload = objectMapper.writeValueAsBytes(order);
Order restored = objectMapper.readValue(payload, Order.class);
```

Here, `writeValueAsBytes` produces a JSON payload as a byte array; `readValue` decodes the payload and constructs a Java object. Which property names the serializer uses, how date/time types are handled, or how polymorphic type information is written depends on serializer configuration and registered modules.

A serializer does not necessarily know that `Order` belongs to the `orders` keyspace or which property serves as the key under Spring Data KeyValue rules. That information belongs to metadata and the adapter. Conversely, metadata does not dictate JSON braces, field naming, or UTF-8 encoding.

Not every adapter requires serialization. If an adapter stores objects directly in an in-process Map, values can be kept as object references without producing JSON bytes. A backend communicating over a network or storing raw bytes may require a dedicated serializer/codec. Inspect the actual boundary where the adapter transforms objects into the format required by the backend.

## 5. A Storage Flow Can Combine All Three

Suppose an application saves an `Order` with a `UUID` ID, keyspace `orders`, and a `total` field of domain type `Money`. Conceptually, the flow can look like this:

```mermaid
flowchart TD
    A[Order domain object] --> B[Mapping metadata]
    B --> C[Identify entity, keyspace, ID, and persistent properties]
    C --> D[Conversion]
    D --> E[Convert Money or special types to storage types]
    E --> F{Does adapter/backend require payload bytes?}
    F -->|Yes| G[Serialization: JSON or binary]
    F -->|No| H[Keep object or value structure]
    G --> I[Backend]
    H --> I
```

These steps can be implemented differently depending on the adapter. The diagram clarifies the purpose of each stage; it is not a promise that every `KeyValueTemplate` invokes a specific serializer or always converts entities to JSON.

On the read path, data flows in reverse: the adapter retrieves the value; if the value is an encoded payload, the serializer decodes it; mapping/conversion restores property types; metadata guides entity instantiation, type recognition, and ID/keyspace interpretation. The exact order and responsible components depend on the implementation.

## 6. Comparing Through a Concrete Example

Suppose an entity holds the following data:

```text
Order
  id = UUID("...")
  customerId = "C-100"
  total = Money(1250000, "VND")
  displayLabel = "Recent order"
```

| Component | What It Determines or Produces | Example Output |
|---|---|---|
| Metadata | Entity, keyspace, ID, persistent properties | `Order`, `orders`, `id`, ignores `displayLabel` |
| Conversion | Alternative representation of property types | `Money` to `"1250000 VND"`; `UUID` to `String` if a converter is configured |
| Serialization | Encodes the prepared structure into a payload format | JSON bytes containing fields processed by mapping/conversion |
| Adapter | Writes value into or reads value from the store | Writes under key `id` in keyspace `orders` per adapter contract |

Do not conclude from a JSON payload that the keyspace or key is extracted from the JSON. Keyspace and key are determined via metadata and template/adapter logic; the payload is the value content representation when the backend uses that format.

## 7. Choosing the Right Extension Point

When you need to change storage behavior, first determine which layer the requirement belongs to:

| Requirement | Extension Point to Examine |
|---|---|
| Change an entity's keyspace or ID property | Entity annotations/metadata and mapping rules |
| Exclude a property from persistence mapping | Metadata, such as `@Transient` |
| Convert a domain type to another storage type | Spring conversion / custom converters used by the mapping layer |
| Switch JSON to binary or change encoding | Serializer/codec at the adapter/backend boundary |
| Replace Map with another backend | `KeyValueAdapter` and corresponding template configuration |
| Change key structure, partitioning, or value addressing | Adapter/backend together with keyspace/key rules |

For example, wanting to store `Money` as an object with two fields `amount` and `currency` may be a mapping converter decision. Wanting to compress JSON or encrypt payloads before sending them to the backend is the responsibility of the serializer/codec or backend integration layer. Wanting the `Order` entity to move from keyspace `orders` to `purchase-orders` means adjusting metadata or the appropriate keyspace configuration.

Avoid embedding serialization logic inside the entity solely to accommodate a specific backend if doing so couples the domain model to the storage protocol. Likewise, do not use a converter to mask a keyspace or identifier change that metadata should describe explicitly.

## 8. Common Mistakes When Confusing the Three Concepts

| Symptom | Possible Cause | Diagnostic Direction |
|---|---|---|
| Data lands in the wrong keyspace | Incorrect metadata or keyspace resolution rule | Check `@KeySpace`, entity metadata, and adapter configuration |
| Entity not found by ID | Inconsistent `@Id` property, ID type, or ID conversion | Inspect the ID on write and read, along with related converters |
| Domain field stored with wrong type | Missing converter or conversion in the wrong direction | Check custom conversions and reading/writing rules |
| JSON lacks an expected field | Serializer config, JSON annotations, or mapping excluded the field | Inspect the post-mapping object and serializer configuration |
| Reading old payloads fails after format change | Serializer or payload schema is not backward compatible | Establish data versioning and a migration strategy |
| Map adapter retains object state differently than expected | Misconception that the adapter always serializes/clones objects | Verify whether the adapter holds objects directly and check Map lifecycle |

A change to metadata, converters, or serializers can affect previously written data. If you rename a property, change an ID type, or alter payload formats, assess legacy data and plan compatible reads or migrations. Changing an annotation does not automatically transform existing values already stored in the backend.

## 9. Testing Each Layer Separately

To pinpoint the exact cause when data is wrong, tests can be divided into groups:

1. **Metadata tests:** verify that the entity is recognized properly, keyspace and ID are correct, and transient properties do not participate in persistence mapping.
2. **Converter tests:** test both write and read directions, including boundary values and malformed inputs.
3. **Serializer tests:** confirm payloads have the expected format, round-trip cleanly, and handle prior-version data if needed.
4. **Adapter/template tests:** save and read back the entity through the exact configured template and adapter; check keyspace, key, and value.
5. **Integration tests:** boot the ApplicationContext and confirm the repository uses the expected template, adapter, and mapping configuration.

With `MapKeyValueAdapter`, integration tests can verify repository paths and in-memory operations. They do not verify serializers of another backend, nor do they prove that data survives process termination.

## 10. Key Takeaways

- Mapping metadata describes the entity, persistent properties, ID, and keyspace; it is not the data payload itself.
- Conversion changes the representation or type of a value, such as `Money` to `String` or `UUID` to a backend-supported type.
- Serialization encodes data structures into JSON, binary, or another transport/storage format; not every adapter needs this step.
- `@Id`, `@KeySpace`, and `@Transient` supply mapping information; custom converters handle type conversion; serializers/codecs handle encoding.
- `KeyValueTemplate` and `KeyValueAdapter` connect metadata/mapping to the backend. Converter and serializer details depend on the chosen adapter.
- `MapKeyValueAdapter` can hold objects directly in memory. Do not assume that saving to a Map implies JSON serialization or durable storage.
