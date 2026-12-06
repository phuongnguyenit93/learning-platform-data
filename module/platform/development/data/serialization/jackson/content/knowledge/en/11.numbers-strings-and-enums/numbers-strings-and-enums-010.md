# Distinguishing Enum Properties as Values and as Map Keys

Enums can appear in several positions in JSON: a regular property, an array element, a `Map` value, or the key of a `Map` itself. These positions look similar in Java, yet they go through different Jackson serialization/deserialization mechanisms.

For example, `OrderStatus.IN_PROGRESS` as a property value may be written as the JSON string `"IN_PROGRESS"`. However, when used as a key of `Map<OrderStatus, Integer>`, it becomes a property name of a JSON object:

```json
{
  "IN_PROGRESS": 3
}
```

JSON objects always use string member names. Therefore, enums as values and enums as keys must be understood as two separate roles. Jackson has `EnumSerializer`/`EnumDeserializer` for enum values and key serializer/key deserializer mechanisms for map keys. This article presents how to configure each role, how to keep wire names stable, and how to handle cases where one enum needs two different representations.

The examples use Jackson 2.x with package `com.fasterxml.jackson`. `@JsonKey` was introduced in Jackson 2.12; if your project uses an older version, check the Javadoc and consider a custom key serializer.

## 1. Enums as JSON values

Suppose we have an enum:

```java
public enum OrderStatus {
    NEW,
    IN_PROGRESS,
    COMPLETED,
    CANCELLED
}
```

When the enum is a POJO property:

```java
public class OrderResponse {
    private long id;
    private OrderStatus status;

    public OrderResponse() {
    }

    public OrderResponse(long id, OrderStatus status) {
        this.id = id;
        this.status = status;
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }
}
```

Under the default configuration, Jackson writes the enum name using `Enum.name()`:

```java
ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(
        new OrderResponse(1001, OrderStatus.IN_PROGRESS));
```

Corresponding JSON:

```json
{
  "id": 1001,
  "status": "IN_PROGRESS"
}
```

When reading back, Jackson finds the enum constant with the matching name:

```java
OrderResponse response = mapper.readValue(json, OrderResponse.class);
OrderStatus status = response.getStatus(); // IN_PROGRESS
```

This is simple and predictable when the Java constant name is also the communication name the API intends to publish. However, if a constant is renamed in source code, the JSON contract may also change. For public APIs or long-lived stored data, consider a stable wire name independent of code names.

## 2. Enums as `Map` keys

Consider a map counting orders by status:

```java
Map<OrderStatus, Integer> counts = new EnumMap<>(OrderStatus.class);
counts.put(OrderStatus.NEW, 4);
counts.put(OrderStatus.IN_PROGRESS, 3);
counts.put(OrderStatus.COMPLETED, 12);
```

Jackson writes the map as a JSON object. Enum keys become member names:

```json
{
  "NEW": 4,
  "IN_PROGRESS": 3,
  "COMPLETED": 12
}
```

During deserialization, JSON object member names are strings, and Jackson uses a key deserializer to convert those strings into enum constants:

```java
Map<OrderStatus, Integer> restored = mapper.readValue(
        json,
        new TypeReference<Map<OrderStatus, Integer>>() {}
);

Integer inProgressCount = restored.get(OrderStatus.IN_PROGRESS); // 3
```

Two points to remember:

- JSON keys are always strings, even when the Java key type is an enum, number, or another type.
- `Map<OrderStatus, Integer>` requires full generic information when reading; using `Map.class` loses specific key/value types.

An enum as a value goes through regular enum serialization rules. An enum as a key goes through map key name conversion rules. Do not assume that changing how an enum value is written will always change map keys the same way.

## 3. Comparison table of the two roles

| Role in Java | Position in JSON | Jackson mechanism | Example |
|---|---|---|---|
| `OrderStatus` as a property value | Value of a field | Enum value serializer/deserializer | `{"status":"IN_PROGRESS"}` |
| `OrderStatus` as an array element | A value inside a JSON array | Enum value serializer/deserializer | `["NEW","COMPLETED"]` |
| `OrderStatus` as a `Map` key | Member name of a JSON object | Key serializer/key deserializer | `{"NEW":4}` |
| `OrderStatus` as a `Map` value | Value of a member | Enum value serializer/deserializer | `{"latest":"COMPLETED"}` |

Example of a map with enums as both key and value:

```java
Map<OrderStatus, OrderStatus> transitions = new EnumMap<>(OrderStatus.class);
transitions.put(OrderStatus.NEW, OrderStatus.IN_PROGRESS);
transitions.put(OrderStatus.IN_PROGRESS, OrderStatus.COMPLETED);
```

JSON:

```json
{
  "NEW": "IN_PROGRESS",
  "IN_PROGRESS": "COMPLETED"
}
```

In each entry, the key on the left is a member name produced by the key serializer; the value on the right is a JSON string produced by the enum serializer. When reading, both parts are likewise converted by their respective mechanisms.

## 4. Setting explicit wire names for enum values with `@JsonProperty`

If you want the JSON name to differ from the Java constant name, you can annotate each constant with `@JsonProperty`:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public enum OrderStatus {
    @JsonProperty("new")
    NEW,

    @JsonProperty("in_progress")
    IN_PROGRESS,

    @JsonProperty("completed")
    COMPLETED,

    @JsonProperty("cancelled")
    CANCELLED
}
```

When the enum is a value:

```java
String json = mapper.writeValueAsString(OrderStatus.IN_PROGRESS);
// "in_progress"

OrderStatus status = mapper.readValue("\"in_progress\"", OrderStatus.class);
// IN_PROGRESS
```

`@JsonProperty` keeps wire names from relying completely on constant naming. This is a clear choice when each enum constant has a fixed external name.

For enum keys in maps, Jackson may also use enum names defined by enum metadata. However, because map keys pass through a separate key serializer, verify the output of your exact Jackson version and test both reading and writing. If keys need different rules from values, use `@JsonKey` or a dedicated key serializer rather than relying on side effects of value annotations.

## 5. Using `@JsonValue` for custom enum value representations

When each enum constant has its own business code or string, you can use `@JsonValue` on a field/getter:

```java
import com.fasterxml.jackson.annotation.JsonValue;

public enum PaymentMethod {
    CARD("card"),
    CASH("cash"),
    BANK_TRANSFER("bank_transfer");

    private final String wireValue;

    PaymentMethod(String wireValue) {
        this.wireValue = wireValue;
    }

    @JsonValue
    public String getWireValue() {
        return wireValue;
    }
}
```

When serializing the enum as a value:

```java
String json = mapper.writeValueAsString(PaymentMethod.BANK_TRANSFER);
// "bank_transfer"
```

For enums, Jackson can use `@JsonValue` values for reverse lookup during deserialization (from Jackson 2.9 onward), provided the values are unique:

```java
PaymentMethod method = mapper.readValue(
        "\"bank_transfer\"",
        PaymentMethod.class
);
// BANK_TRANSFER
```

`@JsonValue` is suitable for enum value representation. If the same enum is also used as a map key and needs a different key string, separate the key representation.

## 6. Using `@JsonKey` when an enum needs a different name as a Map key

Since Jackson 2.12, `@JsonKey` marks the accessor used when an object is serialized as a map key. It solves the case where a type needs one representation as a JSON value and another representation as a JSON object key.

`@JsonValue` and `@JsonKey` can be combined on the same enum:

```java
import com.fasterxml.jackson.annotation.JsonKey;
import com.fasterxml.jackson.annotation.JsonValue;

public enum PaymentMethod {
    CARD("card", "payment-card"),
    CASH("cash", "cash-payment");

    private final String valueName;
    private final String keyName;

    PaymentMethod(String valueName, String keyName) {
        this.valueName = valueName;
        this.keyName = keyName;
    }

    @JsonValue
    public String valueName() {
        return valueName;
    }

    @JsonKey
    public String keyName() {
        return keyName;
    }
}
```

Output depending on usage position:

```java
String valueJson = mapper.writeValueAsString(PaymentMethod.CARD);
// "card"

Map<PaymentMethod, Integer> fees = Map.of(PaymentMethod.CARD, 1000);
String mapJson = mapper.writeValueAsString(fees);
// {"payment-card":1000}
```

Here:

- `@JsonValue` provides the representation when the enum is a value.
- `@JsonKey` provides the representation when the enum is a map key.

This is useful when an API wants the value to be a short code `card` while the key must be namespaced as `payment-card`. Key names and value names can remain independent without creating two different enums.

`@JsonKey` is an annotation for map key serialization. Do not assume that merely declaring `@JsonKey` makes Jackson automatically know how to convert custom key strings back into enums in all cases. If the key representation does not match what the default enum key deserializer recognizes, register a `KeyDeserializer` as shown in the next section.

## 7. Deserializing Map keys with `KeyDeserializer`

JSON objects do not have a distinct key type in syntax. Jackson receives field names as strings, then converts those strings into the Java key type. For enums, Jackson by default looks up enum constants by configured name/metadata. When keys use a custom convention like `payment-card`, you can write a `KeyDeserializer`.

```java
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.KeyDeserializer;

import java.io.IOException;

public class PaymentMethodKeyDeserializer extends KeyDeserializer {
    @Override
    public Object deserializeKey(String key, DeserializationContext context)
            throws IOException {
        return switch (key) {
            case "payment-card" -> PaymentMethod.CARD;
            case "cash-payment" -> PaymentMethod.CASH;
            default -> context.handleWeirdKey(
                    PaymentMethod.class,
                    key,
                    "Expected payment-card or cash-payment"
            );
        };
    }
}
```

Register the key deserializer using `SimpleModule`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;

SimpleModule module = new SimpleModule();
module.addKeyDeserializer(
        PaymentMethod.class,
        new PaymentMethodKeyDeserializer()
);

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

Reading the map:

```java
Map<PaymentMethod, Integer> fees = mapper.readValue(
        "{\"payment-card\":1000,\"cash-payment\":0}",
        new TypeReference<Map<PaymentMethod, Integer>>() {}
);

Integer cardFee = fees.get(PaymentMethod.CARD); // 1000
```

A custom key deserializer should reject invalid keys rather than returning an arbitrary default enum. If business logic permits a fallback value, define the policy clearly and log unrecognized keys.

### 7.1. Difference between `JsonDeserializer` and `KeyDeserializer`

`JsonDeserializer<T>` reads a regular JSON value such as a string, number, object, or array. `KeyDeserializer` reads JSON object member names to construct map keys.

| Component | Input | Used for |
|---|---|---|
| `JsonDeserializer<PaymentMethod>` | JSON value such as `"card"` | Property value, array element, map value |
| `KeyDeserializer` | Field name such as `"payment-card"` | `Map<PaymentMethod, V>` key |

Writing only a custom `JsonDeserializer<PaymentMethod>` does not automatically replace the key deserializer of `Map<PaymentMethod, V>`. You must register the appropriate extension point for the enum's position.

## 8. Using `@JsonCreator` for enum values with custom reading rules

When enum values need letter case normalization, alias support, or custom error handling, you can use a factory method with `@JsonCreator`:

```java
import com.fasterxml.jackson.annotation.JsonCreator;

public enum PaymentState {
    PENDING,
    PAID,
    FAILED;

    @JsonCreator
    public static PaymentState fromJson(String value) {
        if (value == null) {
            return null;
        }

        return switch (value.trim().toLowerCase(Locale.ROOT)) {
            case "pending", "waiting" -> PENDING;
            case "paid", "success" -> PAID;
            case "failed", "error" -> FAILED;
            default -> throw new IllegalArgumentException(
                    "Unknown payment state: " + value);
        };
    }
}
```

The factory above applies when the enum is read as a JSON value. If the same aliases must be accepted as map keys, verify the key deserializer behavior in your version; when custom rules are needed, implement the corresponding `KeyDeserializer`.

Do not automatically normalize all input strings if the contract requires exact matching. Alias and case-insensitive rules must be treated as part of the API contract.

## 9. Common enum features and their scope

Jackson has several features affecting how enum values are written/read:

| Feature | Main effect | Notes |
|---|---|---|
| `WRITE_ENUMS_USING_TO_STRING` | Uses `toString()` instead of `name()` when serializing enums; may also affect enum map keys | Only override `toString()` if you genuinely want it to be the wire representation; test map keys separately by version |
| `READ_ENUMS_USING_TO_STRING` | Uses `toString()` when reading enum values | Must keep `toString()` stable and unique |
| `WRITE_ENUMS_USING_INDEX` | Writes enum values by ordinal/index | Easily changes the meaning of old data when constants are added/reordered; usually unsuitable for long-term APIs |
| `READ_UNKNOWN_ENUM_VALUES_AS_NULL` | Turns unrecognized enum values into null | May lose signals of invalid data |
| `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` | Uses constant marked `@JsonEnumDefaultValue` for unrecognized enum values | Must declare a meaningful business default |

Example configuring `toString()`:

```java
ObjectMapper mapper = new ObjectMapper()
        .enable(SerializationFeature.WRITE_ENUMS_USING_TO_STRING)
        .enable(DeserializationFeature.READ_ENUMS_USING_TO_STRING);
```

`WRITE_ENUMS_USING_TO_STRING` is a mapper-level setting and may also affect how enums are written as `Map` keys; `READ_ENUMS_USING_TO_STRING` controls reading enums via `toString()`. They do not create two independent names for the same enum in the value and key roles. If values need one string and keys need another, use a separate key representation via `@JsonKey` or `KeySerializer`, and register a `KeyDeserializer` if custom keys must be read back. Always test both roles with your actual Jackson version.

### 9.1. Why shouldn't enums be written by ordinal?

Suppose an initial enum is:

```java
enum Priority {
    LOW,
    NORMAL,
    HIGH
}
```

If written by ordinal, `HIGH` may become `2`. Later adding `URGENT` in the middle or reordering constants means the same number `2` can take on a different meaning. Data already stored in databases, files, or caches will become hard to keep compatible.

For long-lived exchanged data, explicit wire names like `low`, `normal`, `high` are usually more stable than ordinals. If numeric codes are mandatory, declare dedicated immutable codes rather than using `ordinal()` as a business identifier.

## 10. Enum keys must have unique representations

JSON objects should not have two members with the same name. If two enum constants convert to the same key, data may be written as duplicate members and upon reading back one value may overwrite the other depending on parser/configuration.

Example of a dangerous design:

```java
enum Channel {
    WEB("online"),
    MOBILE("online");

    private final String key;

    Channel(String key) {
        this.key = key;
    }

    @JsonKey
    public String key() {
        return key;
    }
}
```

Both constants return `online`. When used as map keys, they are no longer distinguishable in a JSON object. Ensure every enum constant used as a key has a unique wire key. If two states need the same display label, create distinct non-colliding key codes.

Furthermore, do not use locale-translated display labels as map keys if payloads must remain stable. `"Đang xử lý"` can change by language or phrasing; keys should be stable technical codes like `in_progress`.

## 11. When should a map key be an enum and when should another structure be used?

Enum map keys are suitable when:

- The key set is finite and defined in code.
- Each key has a unique, stable string code.
- A JSON object is a natural form for lookup-style data.

Example:

```json
{
  "NEW": 4,
  "IN_PROGRESS": 3,
  "COMPLETED": 12
}
```

If a key needs to carry multiple fields, lacks a unique string representation, or must retain complex metadata, a JSON object may no longer fit. Use an array of entries:

```json
[
  {
    "status": "NEW",
    "count": 4
  },
  {
    "status": "IN_PROGRESS",
    "count": 3
  }
]
```

Here the enum becomes a property value of each entry, so normal enum value serializers/deserializers can be used. An array structure also allows adding fields to each entry without cramming all information into the key name.

## 12. Combined example: an enum with separate value and key

Suppose a payment system requires:

- When `PaymentMethod` is a value, use `"card"` or `"cash"`.
- When `PaymentMethod` is a map key, use `"payment-card"` or `"cash-payment"`.

Enum:

```java
public enum PaymentMethod {
    CARD("card", "payment-card"),
    CASH("cash", "cash-payment");

    private final String valueName;
    private final String keyName;

    PaymentMethod(String valueName, String keyName) {
        this.valueName = valueName;
        this.keyName = keyName;
    }

    @JsonValue
    public String valueName() {
        return valueName;
    }

    @JsonKey
    public String keyName() {
        return keyName;
    }
}
```

Enum value:

```java
String valueJson = mapper.writeValueAsString(PaymentMethod.CARD);
// "card"
```

Map:

```java
Map<PaymentMethod, Integer> fees = new EnumMap<>(PaymentMethod.class);
fees.put(PaymentMethod.CARD, 1000);
fees.put(PaymentMethod.CASH, 0);

String feesJson = mapper.writeValueAsString(fees);
```

JSON:

```json
{
  "payment-card": 1000,
  "cash-payment": 0
}
```

When reading the map back, register `PaymentMethodKeyDeserializer` as in section 7 to convert the two key names back into enums. When reading a property value such as `"card"`, `@JsonValue` can be used for reverse lookup of the enum constant.

This example illustrates why you should not assume an enum has only a single JSON name. Value names and map key names can be two different contracts, and each direction must be configured accordingly.

## 13. Testing enum values and enum map keys separately

A test should verify both roles rather than only serializing a standalone enum:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

class EnumJsonTest {
    private final ObjectMapper mapper = createMapperWithPaymentKeyDeserializer();

    @Test
    void writesEnumAsValueUsingValueName() throws Exception {
        String json = mapper.writeValueAsString(PaymentMethod.CARD);
        assertEquals("\"card\"", json);
    }

    @Test
    void writesEnumMapKeyUsingKeyName() throws Exception {
        Map<PaymentMethod, Integer> fees = Map.of(PaymentMethod.CARD, 1000);
        String json = mapper.writeValueAsString(fees);
        assertEquals("{\"payment-card\":1000}", json);
    }

    @Test
    void readsEnumMapKeyUsingKeyDeserializer() throws Exception {
        Map<PaymentMethod, Integer> fees = mapper.readValue(
                "{\"payment-card\":1000}",
                new TypeReference<Map<PaymentMethod, Integer>>() {}
        );
        assertEquals(1000, fees.get(PaymentMethod.CARD));
    }
}
```

`createMapperWithPaymentKeyDeserializer()` creates the mapper and registers the module as in section 7. If an output object has multiple entries, avoid asserting string ordering unless ordering is part of the contract; instead, parse the JSON and compare keys/values structurally.

Boundary cases should have dedicated tests:

- Valid enum values and valid enum keys.
- Unrecognized values/keys.
- Two constants with colliding keys.
- Null keys if allowed by the application.
- Legacy aliases during contract transitions.
- Empty maps and maps with multiple entries.

## 14. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Enum property writes `IN_PROGRESS` instead of `in_progress` | Wire name not declared for enum value | Use `@JsonProperty` or `@JsonValue` |
| Enum value is right, but map key is still unexpected | Value serializer and key serializer are separate mechanisms | Use `@JsonKey` or a custom key serializer |
| Map key fails to read after renaming | Key deserializer does not recognize custom wire string | Register a `KeyDeserializer` |
| `Map.class` returns wrong key/value types | Generic type information was lost | Use `TypeReference<Map<EnumType, ValueType>>` or `JavaType` |
| Two entries have duplicate JSON names | Two enum constants share the same key representation | Ensure unique wire keys |
| Old data changes meaning after adding an enum constant | Ordinal/index was used as identifier | Use explicit, stable string or numeric codes |
| Changing `toString()` alters JSON | `WRITE_ENUMS_USING_TO_STRING` enabled or `toString()` used as wire value | Separate wire method and control the contract |

## 15. Selection rules

| Need | Suitable approach |
|---|---|
| Enum value uses exact constant name | Jackson default |
| Enum value has its own API name | `@JsonProperty` on constant or `@JsonValue` on accessor |
| Enum value needs aliases/input normalization | `@JsonCreator` for enum value |
| Enum map key uses same constant name | Default enum key serializer/deserializer |
| Enum map key needs a different name from enum value | `@JsonKey` for writing and `KeyDeserializer` for reading when needed |
| Complex or system-dependent map key rules | Custom key serializer/deserializer or convert JSON to an entry array |
| Long-term stable schema needed | Explicit, unique wire names; avoid ordinals and display labels |

## 16. Conclusion

Enums in a JSON value and enums in a `Map` key go through two separate processing paths. For values, Jackson uses enum serializers/deserializers and can apply `@JsonProperty`, `@JsonValue`, `@JsonCreator`, or enum features. For map keys, Jackson converts enums into string member names and uses key serializers/key deserializers. `@JsonKey` specifies the representation when an enum is used as a key, while `KeyDeserializer` handles converting custom key names back into enums.

Identify clearly which role the enum plays before configuring, keep wire names unique and stable, and test both reading and writing for property values and map keys. This prevents a change intended only for enum values from breaking JSON objects that use the enum as a key.
