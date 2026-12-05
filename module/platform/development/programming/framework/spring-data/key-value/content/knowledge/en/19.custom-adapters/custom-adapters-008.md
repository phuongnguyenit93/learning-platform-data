# Defining Object Conversion and Serialization for the Target Store

A custom `KeyValueAdapter` must clearly define how data is represented so the target store can persist and return it. Application entities often contain domain types such as `Money`, `UUID`, `Instant`, enums, or nested objects; the backend may only support strings, numbers, byte arrays, hashes, or a proprietary value structure. Therefore, rules for **mapping**, **type conversion**, and **serialization** should be designed before implementing the adapter.

In `SPRING_DATA_KEY_VALUE`, `KeyValueTemplate` provides the general operations API, while `KeyValueAdapter` connects to the backend. An adapter may store objects directly, store individual properties as fields, or encode a representation into JSON/binary. There is no single mandatory serialization format for every adapter. The choice must match the target store's capabilities, query patterns, data-compatibility requirements, and operational lifecycle.

## 1. Distinguishing Mapping, Conversion, and Serialization

These three concepts are related but answer different questions:

| Concept | Question | Example |
|---|---|---|
| Entity metadata/mapping | What properties does the entity have? Where are the ID and keyspace? Which properties are persisted? | `@Id`, `@KeySpace`, `@Transient`, persistent property metadata |
| Type conversion | How is a domain value represented in a type the storage layer understands? | `Money` to `BigDecimal` or string; `UUID` to string |
| Serialization | Which format is an object/representation encoded into for storage or transport? | Object to JSON bytes, CBOR, BSON, or binary payload |

Metadata describes the entity's structure and meaning. A converter changes the type or representation of a value. A serializer encodes that representation into a transport/storage format. The adapter then uses the representation appropriate for the backend's API.

Example with a `Customer` entity:

```text
Customer domain object
  id: UUID
  name: String
  balance: Money
  updatedAt: Instant
```

One design might proceed as follows:

1. Metadata identifies the entity, ID, and keyspace `customers`.
2. A converter represents `Money` as a structure containing `amount` and `currency`.
3. A serializer encodes the structure into JSON bytes.
4. The adapter writes the byte array to the corresponding key in the backend.

Another adapter might write individual fields into a hash without serializing the whole entity. With `MapKeyValueAdapter`, objects can be held directly in memory, so JSON or byte arrays are not needed. Make it explicit which path your adapter uses.

## 2. Choosing Conversion Boundaries in the Architecture

When designing an adapter, decide which component is responsible for each step:

| Component | Expected responsibility |
|---|---|
| Domain model | Expresses business rules and domain data types |
| Spring Data mapping metadata | Identifies entities, IDs, keyspaces, and persistent properties |
| Mapping converter/custom conversions | Converts property types according to registered mapping rules |
| Serializer/codec | Encodes and decodes representations to/from JSON, byte arrays, or other formats |
| Custom `KeyValueAdapter` | Translates keyspace/key/value into concrete backend operations |
| Backend | Stores and returns data using the primitives/structures supported by the backend |

Not every project needs all of these as separate layers. If the backend accepts Java objects and the adapter holds objects directly, a serializer might not exist. If the backend accepts only bytes, the adapter needs a codec or a clearly configured mapping/serialization component.

It is important not to accidentally apply the same step twice. For example, if a converter already turned `Money` into a string, the serializer should encode that representation per the chosen contract; it should not re-serialize the string into a JSON string with unintended extra escaping.

## 3. Deciding Whether the Backend Stores Objects, Fields, or Payloads

Three common storage models have distinct trade-offs:

| Storage style | Representation | Advantages | Trade-offs |
|---|---|---|---|
| Direct object | Java object in memory or an object-capable backend | Simple, no custom codec needed in some cases | Coupled to runtime types, may hold mutable references, hard to share across processes |
| Individual fields | Hash/map/document with separate properties | Allows querying or updating individual fields if supported by the backend | Requires field naming rules, per-type conversion, and nested structure handling |
| JSON/binary payload | A string or byte array representing the entire object | Easy to transmit, store, back up, and version formats | Field queries depend on backend capabilities; schema changes require compatibility/migration |

For example, if business logic frequently filters by `status` and sorts by `updatedAt`, storing individual fields may fit better when the backend indexes those fields. If data is only read/written whole by ID, a JSON or binary payload can be simpler.

Decide based on actual access patterns, not merely the convenience of a serialization library.

## 4. Conversion Rules for Domain Types

Converters need clear rules for each specialized type. Common choices include:

| Domain type | Suggested representation | Key considerations |
|---|---|---|
| `UUID` | Canonical string or 16 bytes | Use the exact same format on write and read; do not change formatting across versions |
| `BigDecimal` | Decimal string or backend exact decimal type | Avoid converting through `double` when currency precision must be preserved |
| `Money` | Object with `amount` and `currency` | Never store only the amount and lose the currency unit |
| `Instant` | Epoch milliseconds/microseconds or ISO-8601 UTC | Standardize precision and time zone |
| `LocalDate` | ISO date `yyyy-MM-dd` or backend date type | Do not attach a time zone to a date-only type |
| Enum | Stable name/code | Avoid storing ordinals because reordering enum constants alters old data's meaning |
| Collection | Array/list or dedicated structure | Define ordering, duplicates, and empty representation |
| Nested object | Nested document or path-prefixed fields | Define handling for missing fields, nulls, and structural changes |

Write and read converters must be semantically symmetric. If `Money` is written as amount plus currency, reading must restore both fields. If enum codes are used, maintain a stable mapping table and handle codes that no longer exist.

## 5. Example Spring Converters for Domain Types

Spring Data can use `Converter<S, T>` for type conversion. `@WritingConverter` and `@ReadingConverter` explicitly mark write/read direction when converters are registered in the mapping conversion infrastructure.

Example converting `Money` to a fixed-format string:

```java
import java.math.BigDecimal;

public record Money(BigDecimal amount, String currency) {
}
```

Write-direction converter:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class MoneyToStringConverter implements Converter<Money, String> {

    @Override
    public String convert(Money source) {
        return source.amount().toPlainString() + "|" + source.currency();
    }
}
```

Read-direction converter:

```java
import java.math.BigDecimal;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public class StringToMoneyConverter implements Converter<String, Money> {

    @Override
    public Money convert(String source) {
        String[] parts = source.split("\\|", 2);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Invalid money representation");
        }

        return new Money(new BigDecimal(parts[0]), parts[1]);
    }
}
```

The two converters above illustrate a simple format. In a real application, validate currency codes, length limits, scale rules, and malformed data. The delimiter must also be escaped or replaced with a structured representation if values can contain that character.

**Declaring converters does not mean they are used automatically.** They must be registered with `CustomConversions`/mapping conversion infrastructure that `KeyValueTemplate` or the adapter actually uses. If a custom adapter receives an entity and serializes it directly with Jackson, Spring Data converters will not run automatically unless the adapter explicitly invokes the configured mapping converter.

Configuration class names and how `CustomConversions` is constructed may vary across Spring Data versions. Use the API for your project's version and verify that the active adapter shares the same converter registry.

## 6. JSON Serialization with Jackson

If the backend accepts byte arrays, an adapter can use a serializer to encode a storage document into JSON bytes. Consider storing a persistence-specific DTO rather than serializing domain aggregates directly.

Example storage document:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record CustomerDocument(
        int schemaVersion,
        String id,
        String name,
        BigDecimal balance,
        String currency,
        Instant updatedAt
) {
}
```

Jackson codec:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public class CustomerDocumentCodec {

    private final ObjectMapper mapper = JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .build();

    public byte[] encode(CustomerDocument document)
            throws JsonProcessingException {
        return mapper.writeValueAsBytes(document);
    }

    public CustomerDocument decode(byte[] payload)
            throws JsonProcessingException {
        return mapper.readValue(payload, CustomerDocument.class);
    }
}
```

`JavaTimeModule` supports Java date/time types such as `Instant`. Finish configuring `ObjectMapper` before use and do not mutate modules once serialization/deserialization has begun.

The codec above uses a fixed target type `CustomerDocument`. If a keyspace contains multiple entity types, the adapter needs a mechanism to resolve the target type, such as a keyspace-mapping registry or stable type aliases. Do not deserialize arbitrary class names taken directly from untrusted payloads.

## 7. Integrating the Codec into a Custom Adapter

A custom adapter must translate keyspace and ID into a backend address, then encode/decode the value per the chosen contract. The following snippet is **pseudocode illustrating the boundary**, not the complete API signature of a specific backend:

```java
public Object get(Object id, String keyspace) {
    byte[] payload = targetStore.get(
            keyspace,
            keyCodec.encode(id)
    );

    if (payload == null) {
        return null;
    }

    StoredDocument stored = documentCodec.decode(payload);
    Class<?> targetType = typeRegistry.requireType(stored.typeAlias());

    return mappingConverter.read(targetType, stored.document());
}

public void put(Object value, Object id, String keyspace) {
    Object document = mappingConverter.write(value);
    StoredDocument stored = documentEnvelope.wrap(
            typeRegistry.aliasFor(value.getClass()),
            document
    );

    byte[] payload = documentCodec.encode(stored);
    targetStore.put(keyspace, keyCodec.encode(id), payload);
}
```

In this example:

- `targetStore` represents the backend's API.
- `keyCodec` normalizes the ID into a key format accepted by the backend.
- `mappingConverter` is the component mapping objects and storage representations if the adapter is configured to use one.
- `typeRegistry` uses stable aliases to identify entity types rather than trusting arbitrary class names in payloads.
- `documentCodec` performs JSON/binary serialization.

A real custom adapter must implement the full `KeyValueAdapter` contract for the Spring Data version in use. In particular, ensure that write, read, retrieve-all, count, and delete methods consistently apply the exact same keyspace/key/value rules.

## 8. Separating Key Encoding from Value Serialization

Keyspace and ID form the storage address; the value serializer only encodes the content stored at that address. Do not mix these two responsibilities.

Example:

```text
keyspace = customers
id       = UUID("...")
backend key = "customers:<canonical-uuid>"
value        = CustomerDocument JSON bytes
```

Key rules must be stable:

- The same ID must produce the exact same representation on write and read.
- Never drop the keyspace if the backend shares a physical namespace across multiple entities.
- If keyspaces are tenant-scoped, validate tenant context and apply the same rule across all operations.
- Avoid unescaped delimiters if backend keys are concatenated from multiple parts.
- Evaluate backend key length limits and encoding rules.

Changing key encoding can prevent the application from finding existing data even when value payloads have not changed. That is a separate migration from JSON/document schema migration.

## 9. Rules for Fields, Nulls, and Missing Values

When storing objects as documents or hashes, distinguish three states:

1. Field absent.
2. Field present with value `null`.
3. Field present with a default value such as `0`, `false`, or an empty string.

These three states can carry different meanings. For example, an absent `discount` field may indicate data created under an older schema; `discount = null` may indicate unspecified; `discount = 0` may indicate no discount.

Define explicitly:

- Which fields are required and which may be absent.
- Whether nulls are stored or omitted.
- How default values are applied when reading legacy data.
- Whether unknown fields are ignored, preserved, or cause an error.
- How an empty collection differs from an absent collection.

If the backend stores individual fields, enforce these rules in the mapping layer or adapter. If storing JSON, configure and test the serializer/deserializer under the exact same conventions.

## 10. Schema Versioning and Legacy Data Compatibility

Storage formats outlive individual application deployments. When renaming fields, changing data types, or altering nested object structures, the adapter must either read data written by previous versions or run migrations.

A document can carry a schema version:

```json
{
  "schemaVersion": 2,
  "id": "C-100",
  "name": "Linh",
  "balance": "125000.00",
  "currency": "VND"
}
```

On read, the application checks `schemaVersion` and converts older documents to the current representation:

```java
CustomerDocument migrate(StoredDocument stored) {
    return switch (stored.schemaVersion()) {
        case 1 -> migrateV1ToV2(stored);
        case 2 -> readV2(stored);
        default -> throw new UnsupportedSchemaVersionException(
                stored.schemaVersion()
        );
    };
}
```

`StoredDocument`, `migrateV1ToV2`, `readV2`, and `UnsupportedSchemaVersionException` are application-defined types/methods illustrating the strategy. For critical data, maintain test fixtures for every legacy schema and an idempotent migration procedure that can be rerun safely.

Common strategies:

- **Backward-compatible reader:** new code reads both old and new formats.
- **Expand and contract:** add new fields, support reading both formats, backfill data, and only then remove old fields.
- **Batch migration:** read incrementally, transform, and rewrite with checkpoints.
- **Versioned keyspace:** write new data to a new namespace and switch reads after verification.

Never change a DTO alone and assume all previously persisted payloads will magically conform to the new schema.

## 11. Keeping Enum, Numeric, and Time Formats Stable

Several representation choices can silently corrupt the meaning of legacy data if left unspecified:

- **Enum:** store stable names or codes like `ACTIVE`, not ordinals `0`, `1`, `2`, since reordering enum declarations changes meaning.
- **Money:** store amounts as exact decimals alongside a separate currency; avoid floating-point types whenever exact precision is needed.
- **Time:** standardize on UTC and precision. If the backend stores epochs, specify milliseconds vs. microseconds; if storing strings, use a format with an explicit timezone.
- **Boolean:** do not arbitrarily mix `true/false`, `1/0`, and strings.
- **Binary:** explicitly document payload encoding, length, and version.
- **Collection:** specify whether lists preserve order, sets deduplicate, and maps normalize keys.

Read converters should surface contextual errors for obsolete or malformed data instead of silently returning default values that could corrupt business logic.

## 12. Safety When Decoding Data

The serializer is the boundary receiving data from the backend. If data can be modified by another process, external imports, or users with write access, treat payloads as untrusted input.

Key principles:

- Deserialize only into known types or types whitelisted through a type registry.
- Avoid enabling broad polymorphic default typing for untrusted payloads.
- Never use Java native deserialization for untrusted data.
- Bound payload size, object depth, and collection sizes to prevent excessive resource consumption.
- Validate schema version, required fields, enum codes, and numeric bounds before constructing domain objects.
- Do not write secrets, tokens, or sensitive data into payloads if backends/logs/backups lack corresponding controls.
- If encryption is required, manage encryption keys and key versions separately from schema versions, with a key rotation plan.

Encoding does not replace validation. A payload that decodes cleanly may still contain business-invalid data.

## 13. Handling Conversion and Serialization Errors

Errors can occur at multiple stages:

| Step | Example error | Resolution |
|---|---|---|
| Key encoding | Null or unrepresentable ID | Validate IDs before calling the backend |
| Mapping/conversion | Missing converter for a domain type | Register bidirectional converters and test round-trips |
| Serialization | Invalid JSON, unsupported type, oversized payload | Check codec, schema, and payload limits |
| Deserialization | Missing field, unknown type alias, unrecognized schema version | Run migration or report a contextual data error |
| Backend write/read | Timeout, rejected value type, or connection failure | Handle exceptions per translator and backend policy |

Do not catch every exception and return `null`. `null` typically means value not found; if deserialization fails and returns `null`, the application mistakes corrupted data for non-existent data.

When wrapping errors, preserve the original exception as the cause and attach the operation, keyspace, and schema version where appropriate. Avoid placing entire payloads that may contain sensitive data into messages or logs.

## 14. Testing Read and Write Rules

An adapter must test both its representations and round-trip behavior. Essential test categories:

1. **Round-trip:** encode then decode returns a domain-equivalent value.
2. **Precision:** `BigDecimal`, currency, and timestamps retain exact precision.
3. **Null/missing/default:** distinguish absent fields, nulls, and default values.
4. **Enum compatibility:** legacy enum codes still read cleanly after adding or renaming enum constants.
5. **Nested objects/collections:** nested structures and collection ordering are preserved per contract.
6. **Schema compatibility:** payloads from older versions are read or migrated properly.
7. **Unknown type/version:** unrecognized data is rejected in a controlled way.
8. **Malformed payload:** corrupted JSON/binary is never turned into a "not found" result.
9. **Key stability:** identical keyspace/ID always produces the identical backend key.
10. **Adapter integration:** put/get/delete/count apply the same mapping and codec rules on the real backend.

Keep sample payloads from released versions as golden fixtures. Whenever changing serializers or converters, re-run those fixtures to catch unintended format regressions.

## 15. Takeaways

- Metadata describes entity, ID, and keyspace; converters change types/representations; serializers encode representations into JSON or binary.
- `KeyValueAdapter` decides how values enter the backend. There is no rule requiring every adapter to serialize JSON.
- Spring Data converters only run when the mapping infrastructure/adapter registers and invokes them; a custom adapter that serializes objects directly will not apply converters automatically.
- Choose between storing objects, individual fields, or payloads based on query patterns, backend capabilities, and data-compatibility requirements.
- Keep key encoding separate from value serialization; changing either one may require its own migration.
- Explicitly define rules for nulls, missing fields, enums, decimals, timestamps, collections, and schema versions.
- Persisted data must stay compatible across application versions; use versioning, backward-compatible readers, or checkpointed migrations.
- Decode untrusted data using a type registry/whitelist, payload limits, and validation; avoid broad polymorphic deserialization.
- Test round-trips, legacy data, malformed payloads, and target backend integration before relying on the adapter in production.
