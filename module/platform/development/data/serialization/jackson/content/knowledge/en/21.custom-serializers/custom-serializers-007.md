# Customizing How Map Keys Are Written

In JSON, an object is represented by pairs of **property names** and **values**. Property names are always strings, even when a Java application uses another key type such as `Long`, an enum, or a custom value object. When serializing a `Map<K, V>`, Jackson must convert each Java key into a JSON property name.

For common types like `String`, `Integer`, `Long`, or enums, Jackson already has default representations. In a domain model, however, keys may be custom types such as currency codes, tenant codes, region/version pairs, or composite identifiers. In such cases, the default serialization may not match the JSON contract.

Jackson allows customizing this with a **key serializer**. A key serializer determines which string is written as the property name for each `Map` entry. If the application also needs to read JSON back into that key type, define a corresponding **key deserializer** to turn property names back into Java objects.

This lesson focuses on writing `Map` keys with Jackson Databind: JSON shapes, the key serializer API, global and property-level registration, stable encoding rules, collision handling, and round-trip testing.

## 1. Why do Map keys need a separate serializer?

Consider a `Map` in Java:

```java
Map<String, Integer> stock = new LinkedHashMap<>();
stock.put("SKU-1001", 25);
stock.put("SKU-1002", 80);
```

Jackson can write this directly as a JSON object:

```json
{
  "SKU-1001": 25,
  "SKU-1002": 80
}
```

Here, the Java key becomes the JSON property name; the Java value becomes the property value.

With numeric keys:

```java
Map<Long, String> names = Map.of(
    1001L, "Keyboard",
    1002L, "Mouse"
);
```

A JSON object must still use string property names:

```json
{
  "1001": "Keyboard",
  "1002": "Mouse"
}
```

If the domain model uses a custom type:

```java
public record CurrencyCode(String value) {}
```

and a `Map`:

```java
Map<CurrencyCode, BigDecimal> rates;
```

Jackson needs a rule to convert `CurrencyCode` into a field name. That is the job of a key serializer. A regular value serializer does not handle this position properly, because a JSON object requires keys to be written as property names rather than standalone JSON values.

## 2. Distinguishing key serializers and value serializers

An entry in a `Map` has two independent parts:

```text
Map entry
  ├── key   ──> JSON property name
  └── value ──> JSON value
```

Java example:

```java
Map<CurrencyCode, BigDecimal> rates = ...;
```

JSON:

```json
{
  "USD": 1.0,
  "EUR": 0.92
}
```

| Part | Java | Position in JSON | Jackson mechanism |
| --- | --- | --- | --- |
| Key | CurrencyCode | Property name, e.g., `"USD"` | Key serializer |
| Value | BigDecimal | Numeric value, e.g., `1.0` | Value serializer |

A key serializer must write the property name using the appropriate `JsonGenerator` API. A value serializer writes the value content using the appropriate JSON type.

For example, with a `Map` whose key is `CurrencyCode` and value is `BigDecimal`, a custom key serializer does not decide whether `BigDecimal` is written as a number or a string. Those two responsibilities are independent.

## 3. JSON objects only allow string property names

JSON does not directly support object keys that are arbitrary Java objects. The following are not valid JSON object representations:

```text
{
  CurrencyCode("USD"): 1.0
}
```

or:

```text
{
  {"region": "VN", "tenant": "A"}: 1.0
}
```

A JSON property name must be a quoted string per JSON syntax. Therefore, a custom key serializer must turn the Java key into a unique field-name string.

Valid example:

```json
{
  "VN": 0.10,
  "SG": 0.09
}
```

If a key consists of multiple components, the application must define how to encode them into a single string. If a key is too complex to represent cleanly as a stable string, consider changing the JSON structure to an array of entries instead of cramming complex objects into property names.

## 4. API for creating a key serializer

A key serializer is typically written by extending `JsonSerializer<K>`. Inside `serialize`, write the property name using `JsonGenerator.writeFieldName(...)`.

General structure:

```java
public final class CustomKeySerializer
        extends JsonSerializer<CustomKey> {

    @Override
    public void serialize(
            CustomKey value,
            JsonGenerator generator,
            SerializerProvider serializers
    ) throws IOException {
        String fieldName = ...;
        generator.writeFieldName(fieldName);
    }
}
```

Three parameters:

- `value`: the Java key of the current entry.
- `generator`: the generator writing JSON.
- `serializers`: the serializer context provided by Jackson; usable if logic needs information from the provider.

The critical point is calling `writeFieldName`. Calling `writeString` writes a string value in an object's value position; it does not create a property name for the `Map` entry.

Do not add quotes or escape manually. `JsonGenerator` is responsible for quoting and escaping the field name according to JSON syntax.

## 5. Example: writing CurrencyCode as a property name

Suppose the domain has a currency code type:

```java
public record CurrencyCode(String value) {
    public CurrencyCode {
        Objects.requireNonNull(value, "value");

        if (!value.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                "Currency code must contain three uppercase letters"
            );
        }
    }
}
```

This record uses its constructor to guarantee keys always consist of three uppercase letters. Because records automatically generate `equals` and `hashCode`, it can also serve as a `Map` key.

Create the key serializer:

```java
public final class CurrencyCodeKeySerializer
        extends JsonSerializer<CurrencyCode> {

    @Override
    public void serialize(
            CurrencyCode value,
            JsonGenerator generator,
            SerializerProvider serializers
    ) throws IOException {
        generator.writeFieldName(value.value());
    }
}
```

The serializer uses `value.value()` as the property name. Do not write a separate string value, because that string itself is the field name.

Create the `Map`:

```java
Map<CurrencyCode, BigDecimal> rates = new LinkedHashMap<>();

rates.put(
    new CurrencyCode("USD"),
    new BigDecimal("1.0000")
);

rates.put(
    new CurrencyCode("EUR"),
    new BigDecimal("0.9200")
);
```

After registering the serializer, Jackson can write:

```json
{
  "USD": 1.0000,
  "EUR": 0.9200
}
```

`BigDecimal` values are handled by the default value serializer. The key serializer only turns `CurrencyCode` into the property name.

## 6. Registering a key serializer with SimpleModule

A common way to register a custom key serializer for a type is `SimpleModule`:

```java
SimpleModule module = new SimpleModule();

module.addKeySerializer(
    CurrencyCode.class,
    new CurrencyCodeKeySerializer()
);

ObjectMapper mapper = new ObjectMapper()
    .registerModule(module);
```

After registration, any `Map` with the matching key type on this mapper can use the declared serializer:

```java
Map<CurrencyCode, BigDecimal> rates = ...;

String json = mapper.writeValueAsString(rates);
```

Module registration is appropriate when the representation of `CurrencyCode` is a shared convention across the application. When many DTOs and `Map` instances use the same key type, you avoid repeating annotations everywhere.

### 6.1. One module can register both key serializer and key deserializer

If the application also reads JSON back, register both directions in the same module:

```java
SimpleModule module = new SimpleModule("currency-code-module");

module.addKeySerializer(
    CurrencyCode.class,
    new CurrencyCodeKeySerializer()
);

module.addKeyDeserializer(
    CurrencyCode.class,
    new CurrencyCodeKeyDeserializer()
);

ObjectMapper mapper = new ObjectMapper()
    .registerModule(module);
```

The key serializer handles Java `Map` -> JSON property name. The key deserializer handles JSON property name -> Java `Map` key. They must follow the same representation convention so round-trips preserve keys.

### 6.2. Registering on the right ObjectMapper

A module only affects the mapper on which it is registered. If an application has multiple `ObjectMapper` instances—such as a mapper for HTTP APIs, a mapper for file imports, and a mapper for message queues—verify which mapper actually performs serialization.

In Spring Boot, prefer configuring the framework-managed mapper through builders/customizers or module beans per your project's convention. A mapper created with `new ObjectMapper()` inside a service will not automatically receive modules registered on Spring's mapper.

Do not mutate a mapper once it is in concurrent use. Finish module configuration before sharing the mapper across services or threads.

## 7. Attaching a key serializer at the property level

You may not always want to apply a key rule to every `Map` sharing the same key type. If only one property needs special formatting, use `@JsonSerialize(keyUsing = ...)`.

For example:

```java
public record ExchangeRateResponse(
    @JsonSerialize(keyUsing = CurrencyCodeKeySerializer.class)
    Map<CurrencyCode, BigDecimal> rates
) {}
```

This annotation specifies the key serializer for the `rates` `Map` property.

If you need to deserialize that property with a dedicated key deserializer:

```java
public record ExchangeRateResponse(
    @JsonSerialize(keyUsing = CurrencyCodeKeySerializer.class)
    @JsonDeserialize(keyUsing = CurrencyCodeKeyDeserializer.class)
    Map<CurrencyCode, BigDecimal> rates
) {}
```

Annotations come from the package:

```java
import com.fasterxml.jackson.databind.annotation.JsonSerialize;
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
```

Choosing configuration scope:

| Scope | Registration method | When appropriate |
| --- | --- | --- |
| Entire mapper/module | `SimpleModule.addKeySerializer` | A key type has an application-wide representation |
| Single Map property | `@JsonSerialize(keyUsing = ...)` | One `Map` needs a special rule |
| Single Map property in both directions | `keyUsing` paired with `keyUsing` on deserialize | Property contract has custom read/write rules |

If both a global module and a property annotation specify serializers, check precedence under your project's Jackson configuration. Avoid registering two competing rules for the same property without a clear reason.

## 8. Creating the corresponding key deserializer

When reading JSON:

```json
{
  "USD": 1.0000,
  "EUR": 0.9200
}
```

Jackson receives each property name as a `String`. A key deserializer turns that `String` into a `CurrencyCode`.

```java
public final class CurrencyCodeKeyDeserializer
        extends KeyDeserializer {

    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext context
    ) throws IOException {
        try {
            return new CurrencyCode(key);
        } catch (IllegalArgumentException ex) {
            throw context.weirdKeyException(
                CurrencyCode.class,
                key,
                ex.getMessage()
            );
        }
    }
}
```

The `deserializeKey` method receives:

- `key`: the JSON property name.
- `context`: deserialization context, used to construct mapping errors carrying the key type and offending value.

If a key is invalid, throw a mapping error rather than returning null or a default key. A malformed key should not silently turn into a different entry in the `Map`.

Registration:

```java
SimpleModule module = new SimpleModule();

module.addKeySerializer(
    CurrencyCode.class,
    new CurrencyCodeKeySerializer()
);

module.addKeyDeserializer(
    CurrencyCode.class,
    new CurrencyCodeKeyDeserializer()
);

ObjectMapper mapper = new ObjectMapper()
    .registerModule(module);
```

Reading a `Map` with full generic types:

```java
Map<CurrencyCode, BigDecimal> rates = mapper.readValue(
    json,
    new TypeReference<Map<CurrencyCode, BigDecimal>>() {}
);
```

If you only pass `Map.class`, Jackson lacks full key/value type information. Use `TypeReference` or `JavaType` to preserve generic types.

## 9. Key encoding rules must be stable and unambiguous

A good key serializer has these properties:

1. **Stable**: the same key always produces the same field name.
2. **Unambiguous**: two different keys must never accidentally produce the same field name.
3. **Reversible**: if deserialization is needed, the key deserializer must restore the exact original key.
4. **Locale-independent**: does not change based on the host machine's language or regional settings.
5. **Explicitly specified**: format and constraints must be defined in the contract.

A poor practice is relying on `toString()` when that method was written only for debugging; its format can change during refactoring. Do not use debug representations as a JSON contract.

Instead, call an explicit method such as `code()` or `toExternalForm()`:

```java
generator.writeFieldName(value.toExternalForm());
```

That method should be treated as part of the wire interchange format and covered by tests.

### 9.1. Do not use locale-dependent formatting

Do not use `NumberFormat` with the default locale to build numeric keys. The same value might be written as `1,000` or `1.000` depending on locale. Use a normalized, locale-independent format, such as a plain decimal integer representation or an explicitly defined format.

For dates and times, if a key includes temporal data, use a fixed format such as ISO-8601 with an explicit timezone. Never use machine-dependent formats.

### 9.2. Prevent two different keys from producing the same field name

Suppose a key serializer trims spaces and converts lowercase to uppercase:

- `CurrencyCode("usd")` -> `"USD"`.
- `CurrencyCode("USD")` -> `"USD"`.

If two distinct keys coexist in the `Map`, the JSON output may contain duplicate property names. Some consumers keep the last value, some parsers reject it, and others behave differently.

It is better to normalize keys upon domain object creation, ensure `equals`/`hashCode` match the canonical representation, and reject colliding data before serialization.

## 10. Encoding composite keys from multiple components

Some `Map` structures use multi-part keys:

```java
public record TenantRegionKey(
    String tenant,
    String region
) {}
```

You might want to write a `Map`:

```java
Map<TenantRegionKey, BigDecimal> taxRates;
```

as JSON:

```json
{
  "tenant-a|VN": 0.10,
  "tenant-b|SG": 0.09
}
```

The `|` character is a delimiter. This is only safe if the contract guarantees components cannot contain `|`, or if there is a delimiter escaping rule.

Example simple serializer forbidding the delimiter inside components:

```java
public final class TenantRegionKeySerializer
        extends JsonSerializer<TenantRegionKey> {

    @Override
    public void serialize(
            TenantRegionKey value,
            JsonGenerator generator,
            SerializerProvider serializers
    ) throws IOException {
        if (value.tenant().contains("|")
                || value.region().contains("|")) {
            throw new JsonMappingException(
                generator,
                "Tenant and region must not contain '|'."
            );
        }

        generator.writeFieldName(
            value.tenant() + "|" + value.region()
        );
    }
}
```

The key deserializer can split the string on exactly one delimiter:

```java
public final class TenantRegionKeyDeserializer
        extends KeyDeserializer {

    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext context
    ) throws IOException {
        String[] parts = key.split("\\|", -1);

        if (parts.length != 2
                || parts[0].isBlank()
                || parts[1].isBlank()) {
            throw context.weirdKeyException(
                TenantRegionKey.class,
                key,
                "Expected tenant|region"
            );
        }

        return new TenantRegionKey(parts[0], parts[1]);
    }
}
```

This example holds only under the stated delimiter rule. If component values can contain the separator character, use an unambiguous encoding such as length-prefixing, well-defined escaping, or another thoroughly tested encoding format.

If a key has arbitrary multiple fields, representing it as an array of entries is often clearer and easier to evolve:

```json
{
  "taxRates": [
    {
      "tenant": "tenant-a",
      "region": "VN",
      "rate": 0.10
    },
    {
      "tenant": "tenant-b",
      "region": "SG",
      "rate": 0.09
    }
  ]
}
```

In this structure, `tenant` and `region` are distinct properties; there is no need to encode both into a single property name.

## 11. Key serializers do not change regular DTO field names

A custom key serializer only applies to `Map` keys. It does not rename fixed properties on DTOs.

For example:

```java
public record Report(
    String reportName,
    Map<CurrencyCode, BigDecimal> rates
) {}
```

With a key serializer for `CurrencyCode`, the JSON looks like:

```json
{
  "reportName": "Daily rates",
  "rates": {
    "USD": 1.0,
    "EUR": 0.92
  }
}
```

`reportName` still follows DTO property naming. The key serializer only controls `"USD"` and `"EUR"` inside the `rates` object.

If you want to rename `rates` to `exchange_rates`, use `@JsonProperty("exchange_rates")` on that property. That is DTO property naming, distinct from customizing keys inside a `Map`.

## 12. Handling null keys and null values

Null keys and null values are two different cases.

```java
Map<CurrencyCode, BigDecimal> rates = new LinkedHashMap<>();
rates.put(new CurrencyCode("USD"), null);
```

This entry has a valid key and a null value. Writing null values is governed by `Map` value serialization settings, such as policies for writing or omitting null map values.

Conversely:

```java
rates.put(null, new BigDecimal("1.0"));
```

is a `Map` with a null key. A JSON object has no standard property name to represent a null key. Jackson handles null `Map` keys through a dedicated null-key serializer mechanism; the `CurrencyCode` serializer is not necessarily called for null. The default configuration normally rejects null keys.

In domain models, the simplest and safest approach is disallowing null keys. If an unknown state is valid, represent it with an explicit sentinel key with clear meaning, or use an array of entries whose key property is nullable per the contract.

Do not turn null into the string `"null"` if consumers cannot distinguish an actual null key from a key literally containing the text `"null"`.

## 13. Map ordering and output stability

Semantically, JSON objects should not depend on property ordering. However, output ordering can matter for snapshot tests, diffs, cache keys, or legacy systems.

When stable ordering is needed:

- Use `LinkedHashMap` to preserve insertion order.
- Use `TreeMap` to sort by a comparator.
- Configure property ordering where appropriate, keeping `Map` key order distinct from DTO property order.

For example:

```java
Map<CurrencyCode, BigDecimal> rates = new TreeMap<>(
    Comparator.comparing(CurrencyCode::value)
);
```

The key serializer still decides how each key is written. The comparator only determines `Map` iteration order.

If a serializer transforms keys into strings differently from domain ordering, the `Map` order and field-name order may not match. If serialized field-name order is required, sort by the canonical external representation before writing.

Do not treat JSON field order as an identification mechanism or a substitute for validation.

## 14. Controlling duplicate field names

Two distinct Java keys can cause a serializer to emit the same field name. For example:

```java
Map<CurrencyCode, BigDecimal> rates = new LinkedHashMap<>();

rates.put(new CurrencyCode("USD"), new BigDecimal("1.0"));
rates.put(new CurrencyCode("usd"), new BigDecimal("0.9"));
```

If the serializer uppercases every key, both entries may become `"USD"`.

This is a collision at serialization time. It differs from duplicate keys already present in incoming JSON.

You can address this by:

1. Normalizing keys inside the domain type's constructor/factory.
2. Defining `equals` and `hashCode` based on the canonical value.
3. Rejecting duplicate keys after normalization prior to writing.
4. Enabling generator duplicate field detection if your Jackson version/configuration supports it and you want an extra check at the writing layer.
5. Writing tests verifying the serializer never emits two identical property names.

Do not rely solely on generator duplicate detection. Validating in the domain before serialization produces clearer error messages and prevents bad data from traveling further down the pipeline.

## 15. Testing key serializers

Test both exact output and round-tripping.

### 15.1. Testing Map serialization

```java
@Test
void writesCurrencyCodeAsObjectFieldName() throws Exception {
    Map<CurrencyCode, BigDecimal> rates = new LinkedHashMap<>();
    rates.put(new CurrencyCode("USD"), new BigDecimal("1.0"));

    String json = mapper.writeValueAsString(rates);

    JsonNode root = mapper.readTree(json);

    assertEquals("1.0", root.path("USD").decimalValue().toPlainString());
}
```

The test uses `JsonNode` to verify the key appears in the object property position. Compare JSON trees rather than raw strings when whitespace or property order is not part of the contract.

### 15.2. Testing deserialization with a key deserializer

```java
@Test
void readsObjectFieldNameAsCurrencyCode() throws Exception {
    String json = """
        {
          "USD": 1.0,
          "EUR": 0.92
        }
        """;

    Map<CurrencyCode, BigDecimal> rates = mapper.readValue(
        json,
        new TypeReference<Map<CurrencyCode, BigDecimal>>() {}
    );

    assertEquals(
        new BigDecimal("1.0"),
        rates.get(new CurrencyCode("USD"))
    );
}
```

### 15.3. Round-trip testing

```java
@Test
void preservesTypedMapKeysAfterRoundTrip() throws Exception {
    Map<CurrencyCode, BigDecimal> original = new LinkedHashMap<>();
    original.put(new CurrencyCode("USD"), new BigDecimal("1.0"));
    original.put(new CurrencyCode("EUR"), new BigDecimal("0.92"));

    String json = mapper.writeValueAsString(original);

    Map<CurrencyCode, BigDecimal> restored = mapper.readValue(
        json,
        new TypeReference<Map<CurrencyCode, BigDecimal>>() {}
    );

    assertEquals(original, restored);
}
```

Round-trip tests prove the serializer and deserializer follow the same convention. If the application only emits JSON and never reads it back, you still need tests verifying output property names against the consumer contract.

### 15.4. Testing invalid keys

```java
@Test
void rejectsInvalidCurrencyCodeInPropertyName() {
    String json = """
        {
          "US": 1.0
        }
        """;

    assertThrows(
        JsonMappingException.class,
        () -> mapper.readValue(
            json,
            new TypeReference<Map<CurrencyCode, BigDecimal>>() {}
        )
    );
}
```

### 15.5. Testing key collisions

Create two distinct Java keys that share the same external form after canonicalization. Verify the domain or data-preparation layer rejects them before output is published. If using generator duplicate detection, test the behavior on your exact running Jackson version.

## 16. Common pitfalls when customizing Map key output

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Key appears as a string value instead of a property name | Key serializer calls `writeString` | Use `writeFieldName` |
| Jackson still writes default format | Module not registered on the actual mapper or annotation not on the serialized property | Check the exact `ObjectMapper` and annotation placement |
| Map key is not read back as domain type | Only key serializer registered, missing key deserializer | Register both directions if deserialization is needed |
| Key written in debug format | Relying on unstable `toString()` | Provide an explicit external-form method with a defined contract |
| Two different keys produce the same field name | Lossy encoding or uncontrolled normalization | Use an injective encoding and check for collisions |
| Composite key splits incorrectly | Delimiter can appear inside components | Escape the delimiter or use an unambiguous encoding |
| Keys with quotes produce invalid JSON | Manual JSON string concatenation | Use `writeFieldName` and let the generator escape |
| Null key causes an error | JSON objects have no standard null key representation | Disallow null keys or define an explicit representation |
| Generic key type lost | Using raw `Map` or `Map.class` | Use `TypeReference` or `JavaType` |
| Only one Map formatted wrongly | Global module configuration does not fit that property | Use `keyUsing` annotation at the property level |
| Output order unstable | Using a `Map` without guaranteed iteration order | Choose `LinkedHashMap`, `TreeMap`, or sort prior to writing |

When debugging, isolate whether the issue lies in serializer selection, field-name generation, generator escaping, or reverse conversion during deserialization. Each step has its own responsibility.

## 17. Key serializer design checklist

When customizing `Map` keys:

1. Identify the Java key type and the JSON shape required by consumers.
2. Define a unique external form for the key.
3. Ensure two distinct keys cannot produce the same field name.
4. Write `JsonSerializer<K>` and write via `writeFieldName`.
5. Register via `SimpleModule.addKeySerializer` or the `keyUsing` annotation.
6. If reading back is needed, write a `KeyDeserializer` using the same rule and register it correspondingly.
7. Decide policies for null keys, malformed keys, and collisions.
8. Preserve full generic types when reading `Map`s.
9. Test output, deserialization, round-tripping, and edge-case data.
10. Verify the application's actual mapper has the serializer configured.

If a key has multiple parts, define the encoding before writing the serializer. If you cannot craft a simple, stable, reversible encoding, switch the JSON structure to an array of entries.

## 18. Comprehensive practice exercise

Create a currency code key type:

```java
public record CurrencyCode(String value) {
    public CurrencyCode {
        Objects.requireNonNull(value);

        if (!value.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code");
        }
    }
}
```

Tasks:

1. Create a `Map<CurrencyCode, BigDecimal>` with `USD`, `EUR`, and `JPY`.
2. Write `CurrencyCodeKeySerializer` using `JsonSerializer<CurrencyCode>`.
3. Write field names via `JsonGenerator.writeFieldName`.
4. Register the key serializer through `SimpleModule`.
5. Serialize the `Map` and inspect the JSON object.
6. Write `CurrencyCodeKeyDeserializer`.
7. Register both directions and read the JSON back.
8. Attach `@JsonSerialize(keyUsing = ...)` and `@JsonDeserialize(keyUsing = ...)` on a separate `Map` property.
9. Test a malformed key and verify mapping fails.
10. Try a composite key containing `tenant` and `region`; define a reversible delimiter or encoding.
11. Create two keys whose external forms collide and test collision handling.
12. Test null keys and define the application's policy.
13. Compare output ordering of `HashMap`, `LinkedHashMap`, and `TreeMap`.
14. Write round-trip tests and contract tests for output property names.

The exercise is complete when you can explain accurately where the key serializer is invoked, why `writeFieldName` is required, how module vs. property registration works, and how to guarantee keys are written stably and unambiguously.

## 19. Principles to remember

- JSON objects always use strings as property names; Java `Map` keys must be converted into field names.
- Key serializers handle `Map` keys; value serializers handle entry values.
- Extend `JsonSerializer<K>` and write key names with `JsonGenerator.writeFieldName`.
- Do not use `writeString` to write property names and do not manually quote/escape.
- `SimpleModule.addKeySerializer` registers a rule by key type on an `ObjectMapper`.
- `@JsonSerialize(keyUsing = ...)` scopes a serializer to a single `Map` property.
- If reading back is needed, register a `KeyDeserializer` or use `@JsonDeserialize(keyUsing = ...)`.
- The external form must be stable, locale-independent, and reversible if round-tripping is required.
- Two different keys must never produce the same field name; check for collisions after normalization.
- Composite keys require an unambiguous delimiter/encoding; if overly complex, use an array of entries.
- Null keys have separate handling; do not assume regular key serializers receive null.
- Preserve generic types with `TypeReference`/`JavaType` when deserializing `Map`s.
- Test output, malformed keys, round-trips, collisions, and the actual mapper.

When customizing how `Map` keys are written, define the key's external form first, implement the key serializer with `writeFieldName`, register it at the right scope, and write tests so every Java key is always written as a stable, unique, contract-compliant JSON property name.
