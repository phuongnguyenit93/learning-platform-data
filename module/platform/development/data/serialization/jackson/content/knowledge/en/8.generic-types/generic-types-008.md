# Handling Non-String Map Keys

In Java, `Map<K, V>` allows the key type `K` to be many kinds of data: `Integer`, `Long`, enums, `UUID`, or an application-defined class. However, JSON objects only allow property names to be strings. Therefore, when Jackson converts a `Map` into a JSON object, Java keys must be converted into JSON field names; when reading back, Jackson must convert those field names back into the key type requested by the application.

Jackson handles this using **key serializers** and **key deserializers**. They have separate roles from the serializers/deserializers for map values:

- A key serializer converts a Java key into a JSON `String` field name.
- A key deserializer converts a JSON `String` field name into a Java key.
- A value serializer/deserializer processes the value `V` of each entry.

For common key types, Jackson usually already provides default conversions. For keys that are domain objects or have special formats, the application needs to define explicit encoding and decoding rules.

## 1. Why Must Map Keys Be Converted to String?

A JSON object has the form:

```json
{
  "name": "An",
  "active": true,
  "age": 25
}
```

The name of every object member (`name`, `active`, `age`) is a string. JSON has no syntax for object member names directly carrying Java number, enum, or object types.

Consequently, a Java map like this:

```java
Map<Integer, String> labels = new LinkedHashMap<>();
labels.put(10, "Ten");
labels.put(20, "Twenty");
```

can be written by Jackson as the JSON object:

```json
{
  "10": "Ten",
  "20": "Twenty"
}
```

The keys `10` and `20` have become JSON field names `"10"` and `"20"`. The values remain strings as originally stored. When reading the JSON, if the target type is `Map<Integer, String>`, Jackson can use the key deserializer for `Integer` to convert the field names back into integer keys.

It is important to distinguish keys from values. A key serializer does not write a JSON number token for the key; it writes a **field name**. The value serializer writes the token corresponding to the value type, such as string, number, object, or array.

## 2. Using Built-in Common Key Types

Jackson provides default key handling for many common types. Frequent examples include strings, numeric types, booleans, enums, and certain JDK types such as UUID. Extension modules can also add key serializers/deserializers for their own data types.

### 2.1. Integer Keys

```java
ObjectMapper mapper = new ObjectMapper();

Map<Integer, String> source = new LinkedHashMap<>();
source.put(10, "Ten");
source.put(20, "Twenty");

String json = mapper.writeValueAsString(source);
// {"10":"Ten","20":"Twenty"}

Map<Integer, String> restored = mapper.readValue(
        json,
        new TypeReference<Map<Integer, String>>() { }
);
```

During deserialization, the target type `Map<Integer, String>` tells Jackson to select the key deserializer for `Integer`. If read into a raw `Map.class`, Jackson lacks information about the desired key type and field names are usually kept as `String`.

### 2.2. Enum Keys

```java
enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}

Map<OrderStatus, Integer> counts = new EnumMap<>(OrderStatus.class);
counts.put(OrderStatus.NEW, 5);
counts.put(OrderStatus.PAID, 12);

String json = mapper.writeValueAsString(counts);

Map<OrderStatus, Integer> restored = mapper.readValue(
        json,
        new TypeReference<Map<OrderStatus, Integer>>() { }
);
```

Jackson can represent enum keys using their string names and restore keys when the target type is known to be `OrderStatus`. If the data contract uses a custom enum code instead of the constant name, configure an explicit key serializer/deserializer and test both directions. Do not assume every annotation or feature intended for enum values affects enum map keys in the exact same way.

### 2.3. UUID Keys

UUIDs are typically represented as standard strings, e.g. `"550e8400-e29b-41d4-a716-446655440000"`. With target type `Map<UUID, V>`, Jackson can use the corresponding key conversion support:

```java
Map<UUID, String> sessions = new LinkedHashMap<>();
UUID sessionId = UUID.fromString(
        "550e8400-e29b-41d4-a716-446655440000"
);
sessions.put(sessionId, "ACTIVE");

String json = mapper.writeValueAsString(sessions);

Map<UUID, String> restored = mapper.readValue(
        json,
        new TypeReference<Map<UUID, String>>() { }
);
```

When using types from external modules or a different Jackson version, verify that the corresponding module is registered and the required key codec is available. If no default support exists, register a custom key deserializer/serializer.

## 3. Generic Target Types Still Matter Greatly

Both map keys and map values can be generic or typed parameters. When reading JSON, Jackson needs to know both `K` and `V` to pick the right key deserializer and value deserializer.

For example:

```java
ObjectReader reader = mapper.readerFor(
        new TypeReference<Map<Integer, User>>() { }
);

Map<Integer, User> users = reader.readValue(json);
```

In this case:

- JSON field names are converted to `Integer`.
- Each field's JSON object value is deserialized into `User`.

If the type structure is built at runtime, you can use `JavaType`:

```java
JavaType mapType = mapper.getTypeFactory().constructMapType(
        Map.class,
        Integer.class,
        User.class
);

ObjectReader reader = mapper.readerFor(mapType);
Map<Integer, User> users = reader.readValue(json);
```

Do not use `Map.class` when the application needs to preserve concrete key or value types. Java type erasure discards generic information if only a raw class is passed.

## 4. How Key Serializers and Key Deserializers Work

Jackson handles map keys with a dedicated API because JSON keys sit in the field-name position rather than as value tokens.

| Component | API | Responsibility |
|---|---|---|
| Key serializer | `JsonSerializer<K>` registered as a key serializer | Writes the key as a field name via `JsonGenerator.writeFieldName(...)` |
| Key deserializer | `KeyDeserializer` | Receives the JSON field name as `String` and creates the Java key |
| Value serializer | `JsonSerializer<V>` | Writes the map value as a JSON token/object/array |
| Value deserializer | `JsonDeserializer<V>` or default mechanism | Reads the map value into type `V` |

A custom key serializer still extends `JsonSerializer`, but is registered in the key slot. Inside `serialize`, it must write an appropriate field name. Do not call `writeStartObject()` or write an independent JSON object for the key, because that position in a JSON object only accepts a field name.

## 5. Creating a Key Serializer for a Domain Key Type

Suppose a system tracks product quantities by SKU and warehouse ID. A Java key has two components:

```java
public record ProductKey(String sku, int warehouseId) {
}
```

If `ProductKey` is used as a map key, a JSON object cannot directly contain a Java object as a field name. The application needs a unique string representation for the `sku` and `warehouseId` pair.

In this example, we encode the SKU using URL-safe Base64 and join it with the warehouse ID using a dot. The URL-safe Base64 alphabet does not contain dots, so the separator cannot be confused with SKU data.

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.JsonSerializer;
import com.fasterxml.jackson.databind.SerializerProvider;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class ProductKeyKeySerializer
        extends JsonSerializer<ProductKey> {

    @Override
    public void serialize(
            ProductKey value,
            JsonGenerator gen,
            SerializerProvider serializers
    ) throws IOException {
        String encodedSku = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(value.sku().getBytes(StandardCharsets.UTF_8));

        String fieldName = encodedSku + "." + value.warehouseId();
        gen.writeFieldName(fieldName);
    }
}
```

For example, `ProductKey("SKU/RED|2026", 7)` is converted into a field name like `U0tVL1JF RHwyMDI2.7` under URL-safe Base64 encoding (without spaces in the actual value). The SKU part can contain common delimiters without breaking the key string structure.

The key serializer does not decide how map values are serialized. If the map is `Map<ProductKey, Integer>`, the key serializer produces the field name while the serializer for `Integer` writes the quantity as a JSON number.

## 6. Creating a Key Deserializer to Restore the Key Type

When reading a JSON object, the parser supplies field names as strings. The key deserializer receives that string and converts it back into `ProductKey`:

```java
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.KeyDeserializer;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class ProductKeyKeyDeserializer extends KeyDeserializer {

    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext ctxt
    ) throws IOException {
        int separator = key.lastIndexOf('.');
        if (separator <= 0 || separator == key.length() - 1) {
            throw ctxt.weirdKeyException(
                    ProductKey.class,
                    key,
                    "Expected Base64URL(SKU).<warehouseId>"
            );
        }

        try {
            String encodedSku = key.substring(0, separator);
            String sku = new String(
                    Base64.getUrlDecoder().decode(encodedSku),
                    StandardCharsets.UTF_8
            );
            int warehouseId = Integer.parseInt(
                    key.substring(separator + 1)
            );

            return new ProductKey(sku, warehouseId);
        } catch (IllegalArgumentException exception) {
            throw ctxt.weirdKeyException(
                    ProductKey.class,
                    key,
                    "SKU must be Base64 URL-safe and warehouseId must be an integer"
            );
        }
    }
}
```

The deserializer checks the separator, decodes the SKU, and parses the trailing part into an integer. If the string is malformed, it throws a contextual key-mapping exception rather than returning an invalid key object.

The key format is part of the JSON contract. If the application changes the encoding from `Base64URL(SKU).warehouseId` to another format, stored JSON or payloads sent by other systems must also be handled compatibly. For long-lived data, consider versioning the format or maintaining support for reading the old format during transition periods.

## 7. Registering Key Codecs with SimpleModule

You can register key serializers and key deserializers at the module level so that all maps using the same key type follow one consistent rule:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;

SimpleModule productKeyModule = new SimpleModule("product-key-module");
productKeyModule.addKeySerializer(
        ProductKey.class,
        new ProductKeyKeySerializer()
);
productKeyModule.addKeyDeserializer(
        ProductKey.class,
        new ProductKeyKeyDeserializer()
);

ObjectMapper mapper = new ObjectMapper()
        .registerModule(productKeyModule);
```

After registering the module, you can serialize and deserialize the map:

```java
Map<ProductKey, Integer> stock = new LinkedHashMap<>();
stock.put(new ProductKey("SKU/RED|2026", 7), 15);
stock.put(new ProductKey("SKU-BLUE", 8), 4);

String json = mapper.writeValueAsString(stock);

Map<ProductKey, Integer> restored = mapper.readValue(
        json,
        new TypeReference<Map<ProductKey, Integer>>() { }
);
```

Processing flow:

```text
Serialize
Map<ProductKey, Integer>
        |
        +--> ProductKeyKeySerializer
        |       ProductKey -> JSON field name (String)
        |
        +--> Integer value serializer
                Integer -> JSON number
        |
        v
      JSON object

Deserialize
      JSON object
        |
        +--> field name (String)
        |       ProductKeyKeyDeserializer
        |       String -> ProductKey
        |
        +--> JSON number
                Integer value deserializer
        |
        v
Map<ProductKey, Integer>
```

For a successful round-trip, the deserialization target type must include `ProductKey`. If you read the same JSON into `Map<String, Integer>`, Jackson keeps the field names as `String` and does not invoke the key deserializer for `ProductKey`.

## 8. Registering Codecs Directly on a Map Property

If a key type is used only on one property, you can configure it directly on the property with annotations:

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import com.fasterxml.jackson.databind.annotation.JsonSerialize;

public class InventorySnapshot {
    @JsonSerialize(keyUsing = ProductKeyKeySerializer.class)
    @JsonDeserialize(keyUsing = ProductKeyKeyDeserializer.class)
    private Map<ProductKey, Integer> quantities;

    public Map<ProductKey, Integer> getQuantities() {
        return quantities;
    }

    public void setQuantities(Map<ProductKey, Integer> quantities) {
        this.quantities = quantities;
    }
}
```

`keyUsing` specifies the codec for map keys. It differs from `using`, which specifies the serializer/deserializer for the property's value. If the map is `Map<ProductKey, Integer>`, `keyUsing` handles `ProductKey`, while Jackson still uses the standard serializer/deserializer for `Integer`.

Choose an appropriate place to manage codecs:

- Register with `SimpleModule` when the key rule is a general policy for `ProductKey` across the application.
- Use `keyUsing` on a property when one specific map requires a custom rule.

When combining module registration and property annotations, be aware that annotations can supply property-specific configuration. Avoid duplicate configuration without a clear reason, as it makes it harder for readers to tell which codec controls the outcome.

## 9. Non-String Keys Can Lose Information or Collide

Converting Java keys into JSON field names is an encoding step. To round-trip cleanly, the encoding must be distinguishable and decodable.

### 9.1. Do Not Rely on toString() Without a Clear Contract

A class might inherit `Object.toString()`, which returns a string containing the class name and hash code. That string is not a stable format for storing, exchanging, or restoring objects. Even if `toString()` is overridden, it may only serve logging and not guarantee uniqueness or reversible parsing.

For example, two distinct keys could both turn into the string `"unknown"` if a serializer carelessly calls `toString()`. The resulting JSON object could contain two fields with the same name; parsers or consumers might keep only the last value and silently drop the earlier entry.

### 9.2. Check for Collisions After Encoding

With `Map<Object, String>`, Java distinguishes `Integer.valueOf(1)` and `"1"` because they are not equal. However, if both are converted into the JSON field name `"1"`, the JSON output has two members with the same name:

```json
{
  "1": "numeric key",
  "1": "string key"
}
```

JSON objects should not rely on duplicate member names. Parsers can handle them differently; many configurations keep one value and lose the other. Therefore, a key serializer must ensure distinct keys in the map encode into distinct field names.

### 9.3. The Format Must Be Stable

If a key contains dates, decimals, or locale-dependent strings, do not use the machine's default locale format. For example, the same date could be formatted differently as `dd/MM/yyyy` or `MM/dd/yyyy`; decimal separators can also vary by locale.

Pick a fixed format, clear escaping rules, and symmetric parsing logic. For composite keys with multiple parts, choose a delimiter that cannot appear in the data or use an escaping/encoding scheme to avoid ambiguity.

## 10. When Should You Not Use Map Keys as JSON Object Fields?

A custom key serializer is suitable when a key can be represented as a short, stable, reversible string. However, if the key is a complex object with many fields, cramming that object into a field name often makes the JSON hard to read and hard to extend.

Example structured key:

```java
public record ProductKey(String sku, int warehouseId) {
}
```

If you need to express the key structure explicitly in JSON, you can change the data contract to a list of entries:

```java
public record InventoryEntry(ProductKey key, int quantity) {
}

public record InventoryDocument(List<InventoryEntry> entries) {
}
```

The JSON then looks like:

```json
{
  "entries": [
    {
      "key": {
        "sku": "SKU/RED|2026",
        "warehouseId": 7
      },
      "quantity": 15
    },
    {
      "key": {
        "sku": "SKU-BLUE",
        "warehouseId": 8
      },
      "quantity": 4
    }
  ]
}
```

This model represents the key as a normal JSON object without turning it into a field name. It also makes it easy to add attributes to each entry, such as `unit`, `updatedAt`, or `source`.

After deserializing the entry list, the application can rebuild the map in the business layer:

```java
Map<ProductKey, Integer> stock = document.entries().stream()
        .collect(Collectors.toMap(
                InventoryEntry::key,
                InventoryEntry::quantity
        ));
```

If the data can contain multiple entries with the same `ProductKey`, define a duplicate-handling policy before calling `toMap`—for example, reject the data, keep the first value, keep the last value, or sum quantities. Do not let duplicate-key behavior be determined accidentally by the collection structure.

## 11. Error Handling When Reading Map Keys

The key deserializer receives the field name string. If the string is malformed, deserialization can fail with a key-mapping error. JSON example:

```json
{
  "U0tVL1JF RHwyMDI2.invalid": 15
}
```

If the key deserializer expects the trailing part to be an integer and receives `invalid`, it should throw an error containing the key type and the invalid value. Do not return `null` or a default key, as that could silently accept bad data.

At the application layer, you can catch `JsonProcessingException` or the appropriate Jackson exception and translate it into a clear request/import error. Logs should capture enough context for tracing, while avoiding logging entire payloads if payloads contain sensitive information.

## 12. Takeaways

JSON objects only have string field names, so non-`String` `Map` keys must be converted by Jackson via key serializers and key deserializers. Jackson supports many common key types; domain key types require custom codecs registered via `SimpleModule` or declared on properties with `keyUsing`.

For accurate round-tripping, supply the complete generic target type such as `Map<ProductKey, Integer>`, design a unique and stable key format, and ensure encoded key strings do not collide. If a key is a richly structured object, representing the map as a list of entries is often a clearer and more extensible JSON contract.
