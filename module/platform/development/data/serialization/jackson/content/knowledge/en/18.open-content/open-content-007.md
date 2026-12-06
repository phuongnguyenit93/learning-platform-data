# Distinguishing Business Keys from Dynamic Field Names

When designing JSON, an object may contain predefined properties or a set of keys that vary with the data. Two concepts that are easily confused are **business keys** and **dynamic field names**.

- **A business key** is a meaningful identifier within the business domain, such as a product code, region code, currency code, or metric code. It has validation rules, normalization rules, and stable semantics.
- **A dynamic field name** is a JSON property name not statically declared in a DTO. That name may vary by partner, configuration, or schema extensions.

A business key is sometimes placed in the property-name position of a JSON object, such as a region code in a Map. In that case, it is both a property name at the JSON syntax level and a business key semantically. Jackson turns the property name into a Map key; the domain model still needs to validate the key's meaning.

This lesson explains how to distinguish those cases and choose among DTOs, Maps, @JsonAnySetter, @JsonAnyGetter, key serializers/deserializers, and entry array structures.

## 1. Two Concepts at Different Layers

A JSON object is composed of property name and value pairs:

```json
{
  "sku": "SKU-1001",
  "name": "Keyboard",
  "stock": 25
}
```

In the example above, sku, name, and stock are property names. SKU-1001 is the value of the sku property, and also a business key because it identifies a product under the system's rules. The property name sku is usually fixed in the schema; the SKU value changes per product without introducing new properties into the schema.

Another JSON object might use the SKU code itself as the property name:

```json
{
  "SKU-1001": {
    "name": "Keyboard",
    "stock": 25
  },
  "SKU-1002": {
    "name": "Mouse",
    "stock": 80
  }
}
```

Here, SKU-1001 and SKU-1002 are dynamic property names in JSON syntax. In business terms, they are also product codes. Each key can be mapped to an entry in Map<BusinessKey, ProductStock>.

Another case:

```json
{
  "eventId": "evt-100",
  "eventType": "USER_CREATED",
  "x-partner-trace": "trace-abc",
  "customColor": "blue",
  "vendorFlag": true
}
```

The names x-partner-trace, customColor, and vendorFlag are extension properties unknown to the current DTO. They are dynamic field names. They are not necessarily business keys; they may simply be metadata added by a data source.

| Concept | Question to Answer | Example |
| --- | --- | --- |
| Fixed property name | Which fields does the schema define? | sku, eventId, createdAt |
| Business key value | Which value identifies an entity/group? | SKU-1001, VN, USD |
| Dynamic field name | What unknown property names can the payload add? | x-partner-trace, customColor |
| Map key | What identifies each entry in a dictionary? | Map<BusinessKey, BigDecimal> |

Do not treat every varying property name as a business key. Likewise, do not treat every business key as a dynamic property. Meaning depends on the data contract and the value's position in JSON.

## 2. Identifying the JSON Shape Before Choosing a Java Type

The three payloads below may look similar, yet they represent three different contracts.

### 2.1. Business Key as the Value of a Fixed Property

```json
{
  "sku": "SKU-1001",
  "quantity": 25
}
```

This is an object with a fixed schema. The SKU code sits inside the value of the sku property. A DTO/record is the natural choice:

```java
public record StockItem(
    String sku,
    int quantity
) {}
```

Jackson does not need a Map key serializer or @JsonAnySetter for this case.

### 2.2. Business Key Used as a Dictionary Key

```json
{
  "SKU-1001": 25,
  "SKU-1002": 80
}
```

This is a JSON object using SKU codes as property names. If all values share the same meaning and type, a Map model fits:

```java
Map<String, Integer> stockBySku = mapper.readValue(
    json,
    new TypeReference<Map<String, Integer>>() {}
);
```

If you want the domain model to enforce SKU formatting, you can use a dedicated key type and register a key deserializer.

### 2.3. Payload with Unknown Extension Properties

```json
{
  "eventId": "evt-100",
  "eventType": "USER_CREATED",
  "x-partner-trace": "trace-abc",
  "customColor": "blue"
}
```

This is an object with a fixed schema portion and an extension property portion. @JsonAnySetter can receive undeclared properties into a Map; @JsonAnyGetter can emit that Map back as properties at the object level.

Do not put all cases into a Map<String, Object> merely because they all appear as JSON property names. Choose the Java type based on the data's semantics and rules.

## 3. When to Use DTOs and Fixed Properties?

If a field name is a stable part of the contract, declare it in a DTO/record:

```java
public record ProductDto(
    String sku,
    String name,
    BigDecimal price,
    int stock
) {}
```

Advantages:

- The compiler checks data types.
- IDEs support navigation and refactoring.
- Per-property validation can be applied.
- The JSON contract is easy to read and document.
- Missing or wrongly typed fields can be caught during deserialization or validation.

Use @JsonProperty when the JSON name differs from the Java component/field name:

```java
public record ProductDto(
    @JsonProperty("product_code") String sku,
    String name
) {}
```

Here product_code is still a fixed property name. sku is the Java component name. The annotation does not turn the property into a dynamic field.

@JsonAlias can accept multiple compatible input names:

```java
public record ProductDto(
    @JsonProperty("product_code")
    @JsonAlias({"sku", "legacyCode"})
    String sku
) {}
```

Aliases are predefined alternative names for the same property. They do not mean the DTO can accept arbitrary new property names.

If a field name is defined by the API contract, declare it explicitly via a DTO, @JsonProperty, or naming strategy. Do not use dynamic field mechanisms to hide a schema that is actually fixed.

## 4. Business Keys in a Map

A JSON object can be used as a dictionary when every entry follows the same rule:

```json
{
  "USD": 1.0,
  "EUR": 0.92,
  "JPY": 150.25
}
```

The keys can be currency codes. The values are exchange rates following a defined convention.

Java model:

```java
Map<String, BigDecimal> rates = mapper.readValue(
    json,
    new TypeReference<Map<String, BigDecimal>>() {}
);
```

Property names in JSON are always strings. Therefore, Map<String, ...> is the most direct mapping.

If the key has its own domain type, such as CurrencyCode, represent that type in Java to validate and avoid passing arbitrary strings by mistake:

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

Then you can declare:

```java
Map<CurrencyCode, BigDecimal> rates;
```

However, Jackson needs to know how to convert a String property name into CurrencyCode. This is the job of a key deserializer.

### 4.1. Do Not Confuse Map Keys with Map Values

With JSON:

```json
{
  "USD": 1.0,
  "EUR": 0.92
}
```

USD and EUR are keys; 1.0 and 0.92 are values. A key is not an independent JSON object and cannot hold multiple properties. If a key needs additional metadata, such as code, display name, source, and effective timestamp, a JSON object keyed by code may no longer be the right structure.

When keys carry their own metadata, consider an array of entries:

```json
{
  "rates": [
    {
      "currency": "USD",
      "rate": 1.0,
      "source": "provider-a"
    },
    {
      "currency": "EUR",
      "rate": 0.92,
      "source": "provider-b"
    }
  ]
}
```

Here currency is a strongly typed property inside each element. An array structure is more flexible when each entry requires more information than just a key and a value.

### 4.2. Checking Uniqueness and Normalizing Business Keys

A business key needs clear normalization rules. For example, the strings usd, USD, and whitespace-padded variants might be considered the same code after trimming/uppercasing.

If the application normalizes keys while reading, it must detect collisions:

- usd and USD both normalize to USD.
- Two distinct entries in JSON could overwrite each other after normalization.
- A blank or malformed key should not silently become a valid key.

Do not use Map.put to overwrite an already existing post-normalization key without a policy. Reject duplicate data or explicitly define precedence rules.

Additionally, the parser can be configured to detect duplicate JSON property names at the Core layer. That catches repeated identical key names in JSON text. It does not replace collision checks after the application normalizes two different key strings into the same business key.

## 5. Key Serializers and Key Deserializers

Jackson Databind uses dedicated serializers/deserializers for Map keys because JSON object keys are always written in property-name position, not as regular values.

- JsonSerializer is used for regular values.
- A key serializer writes Map property names.
- KeyDeserializer converts a property name from JSON into a Java key type.

For Map<CurrencyCode, BigDecimal>, you need to define how to write CurrencyCode as a property name and how to read a property name into CurrencyCode.

### 5.1. Creating a Key Deserializer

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

The deserializer receives the key as a String because JSON object property names are text. It creates the domain key after the constructor validates the format.

If the key is invalid, raise a mapping error with key details instead of returning a default value or skipping the entry.

### 5.2. Creating a Key Serializer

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

A key serializer must write the field name using writeFieldName. Do not use writeString because that writes a JSON string value, not an object property name.

### 5.3. Registering Serializers and Deserializers with SimpleModule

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

After registration, Jackson can read:

```java
Map<CurrencyCode, BigDecimal> rates = mapper.readValue(
    json,
    new TypeReference<Map<CurrencyCode, BigDecimal>>() {}
);
```

And serialize the Map back into an object whose property names are currency codes:

```java
String output = mapper.writeValueAsString(rates);
```

Result:

```json
{
  "USD": 1.0,
  "EUR": 0.92
}
```

Register the module on the exact ObjectMapper the application uses. In Spring Boot, the mapper used for HTTP may be configured via a builder/customizer; a newly instantiated mapper created in a service does not automatically inherit the framework mapper's modules.

### 5.4. Property-Level Key Serializer/Deserializer

If only one Map property needs custom rules, you can configure it directly on the property:

```java
public record ExchangeRates(
    @JsonSerialize(keyUsing = CurrencyCodeKeySerializer.class)
    @JsonDeserialize(keyUsing = CurrencyCodeKeyDeserializer.class)
    Map<CurrencyCode, BigDecimal> rates
) {}
```

This scopes the rule to a single property instead of applying it to every Map keyed by CurrencyCode. Choose a global module when the rule is a shared convention for the key type; choose annotations when individual properties have distinct contracts.

## 6. Dynamic Field Names with @JsonAnySetter

A DTO can contain fixed properties and accept additional properties not known in advance. @JsonAnySetter lets Jackson route remaining properties to an appropriate method or field.

Example payload:

```json
{
  "eventId": "evt-100",
  "eventType": "USER_CREATED",
  "x-partner-trace": "trace-abc",
  "customColor": "blue",
  "vendorFlag": true
}
```

The DTO can keep standard fields separate and store extensions in a Map:

```java
public class PartnerEvent {

    private String eventId;
    private String eventType;

    private final Map<String, JsonNode> extensions =
        new LinkedHashMap<>();

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public String getEventType() {
        return eventType;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> extensionProperties() {
        return extensions;
    }
}
```

During deserialization:

- eventId is assigned to the fixed property.
- eventType is assigned to the fixed property.
- Unrecognized properties such as x-partner-trace, customColor, and vendorFlag are passed into extensions.

JsonNode preserves the JSON shape of each dynamic value. An extension can be a string, number, boolean, null, array, or object without forcing everything into a String.

If the dynamic structure is known to contain only simple scalars, Map<String, Object> can be used. If payloads have nested structures or require exact type checks, Map<String, JsonNode> is usually more convenient.

### 6.1. @JsonAnySetter Is Not a Regular Map Property

If you declare:

```java
public class PartnerEvent {
    private Map<String, JsonNode> extensions;
}
```

Jackson treats extensions as a regular property if appropriate accessors and visibility configuration exist. The JSON would have to contain a wrapper:

```json
{
  "eventId": "evt-100",
  "extensions": {
    "x-partner-trace": "trace-abc",
    "customColor": "blue"
  }
}
```

Meanwhile, @JsonAnySetter captures unknown properties at the same level as eventId. It does not require a property named extensions in JSON.

This is a crucial distinction between a nested Map under a property and a Map holding dynamic properties of the object itself.

## 7. Emitting Dynamic Field Names with @JsonAnyGetter

@JsonAnyGetter enables Jackson to write Map entries as properties at the current object level.

With the class from the previous section, extensions serialize as:

```json
{
  "eventId": "evt-100",
  "eventType": "USER_CREATED",
  "x-partner-trace": "trace-abc",
  "customColor": "blue",
  "vendorFlag": true
}
```

The Map does not appear as a property named extensions. Its entries are flattened into the object.

If you do not want flattening, omit @JsonAnyGetter and declare the Map as a normal property:

```java
public record PartnerEvent(
    String eventId,
    Map<String, JsonNode> extensions
) {}
```

The JSON then has an extensions wrapper:

```json
{
  "eventId": "evt-100",
  "extensions": {
    "x-partner-trace": "trace-abc"
  }
}
```

Choose the shape based on the contract. A flat object fits when dynamic properties are genuinely extension properties of the same object. An explicit wrapper fits when extensions form a separate data group.

### 7.1. Avoiding Collisions with Fixed Properties

If the dynamic Map contains a key matching a fixed property name like eventId, serialization may produce duplicate property names or unpredictable output.

Define a namespace for dynamic properties, such as:

- x-... for partner-supplied extensions.
- custom... for configuration attributes.
- A dedicated prefix for application-managed metadata.

You can validate keys before adding them:

```java
private static final Set<String> RESERVED_NAMES =
    Set.of("eventId", "eventType");

@JsonAnySetter
public void addExtension(String name, JsonNode value) {
    if (RESERVED_NAMES.contains(name)) {
        throw new IllegalArgumentException(
            "Extension name is reserved: " + name
        );
    }

    extensions.put(name, value);
}
```

Also decide whether names are case-sensitive. If the system normalizes property names to lowercase, two distinct names may collide after normalization.

## 8. How Do @JsonAnySetter, ignoreUnknown, and Map Differ?

The three mechanisms serve different purposes:

| Mechanism | Behavior on Unknown Property | Retains Data? |
| --- | --- | --- |
| @JsonAnySetter | Passes property into designated method/Map | Yes |
| @JsonIgnoreProperties(ignoreUnknown = true) | Ignores unknown property | No |
| Map<String, JsonNode> as a regular property | Only reads entries inside a known Map property | Yes, but requires a wrapper in JSON |

Example of ignoreUnknown:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public record SimpleEvent(
    String eventId,
    String eventType
) {}
```

Payloads with an extra x-partner-trace are still read, but that extension is discarded. If you need to forward data, log payloads, or process extensions later, use @JsonAnySetter instead of ignoring them.

FAIL_ON_UNKNOWN_PROPERTIES can generally remain enabled to detect unexpected fields. When a class has an any-setter, unknown properties are routed to the any-setter and are not treated as standard unknown errors. This lets the application keep a strict schema for standard fields while allowing controlled extensibility for dynamic parts.

## 9. Distinguishing Dynamic Fields from Business Keys with Practical Examples

Consider three structures:

### 9.1. Region Code as a Fixed Property Value

```json
{
  "regionCode": "VN",
  "taxRate": 0.10
}
```

regionCode is a fixed property; VN is a business key in value form. Use a DTO:

```java
public record RegionTax(
    String regionCode,
    BigDecimal taxRate
) {}
```

### 9.2. Region Code as a Map Key

```json
{
  "VN": 0.10,
  "SG": 0.09,
  "TH": 0.07
}
```

Each region code is an entry key. Use:

```java
Map<String, BigDecimal> taxRateByRegion;
```

If region codes must be validated against a domain catalog, use RegionCode with a key deserializer.

### 9.3. Partner-Defined Extension Names

```json
{
  "eventId": "evt-100",
  "partnerRegionLabel": "South East",
  "x-tenant-context": {
    "tenant": "tenant-a",
    "environment": "staging"
  }
}
```

The names partnerRegionLabel and x-tenant-context are extension properties. They are not automatically business keys. They can be accepted via @JsonAnySetter with values stored as JsonNode.

Decision table:

| Data | How to Model |
| --- | --- |
| Identifier inside a fixed field | Strongly typed DTO property |
| Set of same-kind codes used to look up values | Map with explicit key type |
| Additional fields unknown ahead of time on an object | @JsonAnySetter / @JsonAnyGetter |
| Unfamiliar fields that do not need storing | ignoreUnknown = true if contract permits |
| Keys requiring substantial dedicated metadata | Array of entry DTOs |
| Completely dynamic schema | JsonNode or validated Map |

## 10. When Should You Use an Array of Entries Instead of Dynamic Property Names?

A JSON object fits when keys are simple strings and every entry shares the same value structure. However, if keys have multiple attributes or require per-entry metadata, an array of objects is usually clearer.

Dictionary form:

```json
{
  "VN": 0.10,
  "SG": 0.09
}
```

Entry list form:

```json
{
  "taxRates": [
    {
      "regionCode": "VN",
      "rate": 0.10,
      "effectiveFrom": "2026-01-01"
    },
    {
      "regionCode": "SG",
      "rate": 0.09,
      "effectiveFrom": "2026-01-01"
    }
  ]
}
```

The entry list form has advantages:

- Each field can have an explicit declared type.
- Metadata such as effective date, source, or status can be added.
- Keys can be validated like regular properties.
- Does not depend on converting keys into JSON property names.
- Easy to represent composite or multi-part keys.

In return, looking up an entry by key may require iterating or building a Map in the application layer. Choose based on how consumers access data and the interchange contract.

## 11. Map Keys Are Not Always String in Java

JSON object property names are always strings, yet Java Map keys can be many types:

- String
- Integer, Long
- Enum
- Value object types such as CurrencyCode
- Custom types with key serializers/deserializers

Enum Map example:

```java
public enum Environment {
    DEV,
    TEST,
    PROD
}

Map<Environment, String> endpoints;
```

Jackson supports enum keys by enum name in many cases. If the system uses codes differing from enum names, such as P for production, use explicit mapping rather than relying on default names or ordinals.

Do not use numeric ordinals as business keys because enum declaration order can change. Use clearly specified stable codes.

With numeric keys:

```json
{
  "1001": "Keyboard",
  "1002": "Mouse"
}
```

Can be read into:

```java
Map<Long, String> names = mapper.readValue(
    json,
    new TypeReference<Map<Long, String>>() {}
);
```

Jackson uses a key deserializer to convert text "1001" into Long. If a property name cannot parse as Long, mapping fails.

## 12. Dynamic Property Names and Special Characters

JSON property names can contain spaces, dots, hyphens, or Unicode characters if properly quoted under JSON rules:

```json
{
  "x-vendor-id": "v-100",
  "display.name": "Keyboard",
  "thuộc_tính_mở_rộng": true
}
```

Jackson handles escaping property names during serialization. Never manually concatenate JSON strings by interpolating dynamic names between quotes:

```java
// Do not manually concatenate field names and values into JSON.
String json = "{\"" + dynamicName + "\":\"" + dynamicValue + "\"}";
```

If dynamicName contains double quotes, backslashes, or control characters, the string can become syntactically invalid or alter its meaning. Use Map, @JsonAnyGetter, JsonGenerator.writeFieldName(...), or Databind APIs so Jackson escapes properly.

Dynamic property names should also be constrained in length, character set, namespace, and count. An external source could send thousands of random field names, inflating memory usage, payload size, or processing complexity.

## 13. Controlling Open Schemas and Protecting Data Contracts

Extending a schema does not mean accepting unbounded properties.

For dynamic fields, define:

- Which prefixes or namespaces are allowed?
- What is the maximum field name length?
- Is there a limit on the number of extensions?
- How deeply can object/array values nest?
- Are names matching standard properties forbidden?
- Should extensions be retained when re-serializing or used only during processing?
- Should extensions be forwarded to other systems?
- Must sensitive or unpermitted fields be stripped?

Example of validating extension names:

```java
private static final Pattern ALLOWED_EXTENSION =
    Pattern.compile("x-[a-z0-9-]{1,60}");

@JsonAnySetter
public void addExtension(String name, JsonNode value) {
    if (!ALLOWED_EXTENSION.matcher(name).matches()) {
        throw new IllegalArgumentException(
            "Unsupported extension name: " + name
        );
    }

    if (extensions.size() >= 100) {
        throw new IllegalArgumentException(
            "Too many extension properties"
        );
    }

    extensions.put(name, value);
}
```

This is a simple policy example. In real applications, errors from an any-setter should be translated into appropriate mapping/API errors; payload size and nesting depth limits should also be enforced at the parser or HTTP server layer.

For business keys, validation must follow domain rules: format, catalog existence, active status, tenant ownership, or access permissions. A syntactically valid key can still be invalid in business terms.

## 14. Checking for Duplicate Keys and Collisions

Two forms of duplication must be distinguished:

1. **Duplicate property names in JSON text**: the payload contains the same key name multiple times in the same object.
2. **Post-conversion/normalization collisions**: two different names become the same business key after parsing or normalization.

Example of duplicate-name JSON:

```json
{
  "USD": 1.0,
  "USD": 1.1
}
```

Duplicate key detection can be enabled on the parser:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Example of post-normalization collision:

```json
{
  "usd": 1.0,
  "USD": 1.1
}
```

The parser does not treat this as a duplicate because the property names differ. If CurrencyCode automatically uppercases all keys, both keys collapse to the same value. The key deserializer or conversion layer must detect and reject this case.

For dynamic fields, also detect duplicate names after applying lowercase rules, Unicode normalization, or aliases. Do not silently overwrite a Map entry if doing so can cause data loss.

## 15. Testing Map Keys and Dynamic Properties

Test the two paths separately:

- JSON property name → Java Map key or extension name.
- Java Map key or extension name → JSON property name.

### 15.1. Testing Business Keys in a Map

```java
@Test
void readsBusinessKeysIntoTypedMap() throws Exception {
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

### 15.2. Testing Malformed Keys

```java
@Test
void rejectsInvalidBusinessKey() {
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

### 15.3. Testing Retained Dynamic Fields

```java
@Test
void capturesUnknownFieldsAndWritesThemBack() throws Exception {
    String json = """
        {
          "eventId": "evt-100",
          "customColor": "blue",
          "vendorFlag": true
        }
        """;

    PartnerEvent event = mapper.readValue(json, PartnerEvent.class);

    String output = mapper.writeValueAsString(event);
    JsonNode root = mapper.readTree(output);

    assertEquals("evt-100", root.path("eventId").asText());
    assertEquals("blue", root.path("customColor").asText());
    assertTrue(root.path("vendorFlag").asBoolean());
}
```

### 15.4. Testing Collisions with Reserved Names

Write tests confirming that extensions cannot use names reserved for fixed fields. If name normalization exists, also test casing differences and Unicode equivalents.

### 15.5. Testing Round-Trip

For a Map with a custom domain key, verify:

1. Read JSON into a typed-key Map.
2. Write the Map back to JSON.
3. Read the JSON again.
4. Compare keys/values after round-tripping.

With any-setter/any-getter, test nested extensions, nulls, arrays, objects, and ordering if ordering matters to consumers.

## 16. Common Mistakes

| Symptom | Cause | Solution |
| --- | --- | --- |
| Map key stays String despite wanting domain type | Key deserializer not registered or generic type unclear | Use Map<BusinessKey, V> with a key deserializer |
| Map key serializes in wrong shape | Created value serializer only, missing key serializer | Use addKeySerializer or keyUsing |
| Key serializer writes a string value inside object | Used writeString instead of writeFieldName | Write key name using writeFieldName |
| Unknown property causes error | DTO lacks any-setter and unknown-property failure is enabled | Declare any-setter or decide to ignore/reject |
| Extensions lost after deserialization | Using ignoreUnknown = true or not storing properties | Use @JsonAnySetter with a Map |
| JSON contains unwanted extensions object | Map declared as a regular property | Use any-getter if flattening is needed, or keep wrapper per contract |
| JSON has duplicate property names | Dynamic Map contains key matching fixed field | Reserve names and validate before serializing |
| Two business keys overwrite each other | Key normalization causes collision | Detect duplicates after normalization |
| Accented or special-character keys break JSON | Manual JSON string concatenation | Use Jackson serializer/generator |
| Map key fails conversion to number/enum | Text key invalid for key deserializer | Validate format and return clear error |
| Payload has too many dynamic fields | No extension limits | Enforce namespace, count, length, and value size limits |

When debugging, identify whether the fault lies in JSON property names, Map key conversion, any-setter handling, or business validation. These layers have distinct responsibilities.

## 17. Model Selection Workflow

When designing a payload with varying keys:

1. Determine whether property names are statically defined in the contract.
2. If names are fixed, use a DTO/record and @JsonProperty when needed.
3. If the object is a dictionary with keys sharing the same meaning and values sharing the same shape, use a Map.
4. If keys carry domain meaning, create a dedicated key type and key deserializer/serializer to validate them.
5. If the object has standard fields plus unknown extensions, use @JsonAnySetter and @JsonAnyGetter.
6. If unfamiliar fields do not need storing, consider ignoreUnknown = true; if schema mistakes must be caught, keep strict unknown-property policy.
7. If each key needs dedicated metadata or cannot be represented cleanly as a string, use an array of entry DTOs.
8. Define rules for duplicates, normalization, reserved names, and count limits.
9. Test serialization, deserialization, round-tripping, and malformed inputs.

A sound design clarifies what belongs to the stable contract, what is a business-keyed dictionary, and what is an evolving extension.

## 18. Comprehensive Practice Exercise

Build payloads for an inventory and partner-event system.

### Part A — Fixed Properties and Value-Form Business Key

Create a record:

```java
public record ProductStock(
    String sku,
    int quantity
) {}
```

Read JSON containing sku and quantity. Validate SKU via validation or a value object. Confirm that sku is the value of a fixed property, not a dynamic field name.

### Part B — Dictionary Keyed by Business Key

Create BusinessKey or CurrencyCode, then:

1. Write a KeyDeserializer to read keys from JSON property names.
2. Write a KeySerializer to write keys back.
3. Register them via SimpleModule.
4. Read Map<BusinessKey, Integer>.
5. Reject malformed keys.
6. Check for post-normalization collisions.

### Part C — Extension Fields

Create PartnerEvent with eventId, eventType, and an extension Map.

1. Use @JsonAnySetter to receive unknown fields.
2. Store values as JsonNode.
3. Use @JsonAnyGetter to write extensions at the same level.
4. Reject reserved names.
5. Limit prefixes and extension count.
6. Round-trip payloads with strings, numbers, booleans, nulls, arrays, and objects.

### Part D — Structure Comparison

Represent the same data in two forms:

- A JSON object using business keys as property names.
- A JSON array containing entries with key, value, and metadata properties.

Compare validation capability, schema extensibility, key lookup, and consumer compatibility.

The exercise is complete when you can explain why a JSON name can be a fixed property, a business-meaningful Map key, or a dynamic extension, and pick the right Jackson mechanism for each case.

## 19. Key Takeaways

- JSON property names and business keys are two distinct concepts; a string can serve both roles depending on position.
- Business keys need formatting rules, normalization, uniqueness, and domain validation.
- Fixed properties should be declared via DTO/record, @JsonProperty, or naming strategies.
- Dictionaries use Maps when entries share the same structure; key types may require KeySerializer and KeyDeserializer.
- @JsonAnySetter captures unknown properties into a Map/method; @JsonAnyGetter emits a Map as properties at the object level.
- ignoreUnknown = true discards unfamiliar data; an any-setter retains data for processing or forwarding.
- A nested Map as an extensions property differs from an any-getter flattening extensions into the parent object.
- JSON object keys are always text; complex keys or keys needing rich metadata should be represented as an array of entries.
- Never manually concatenate field names/values into JSON; let Jackson escape names and serialize values.
- Detecting duplicate JSON keys and post-normalization collisions are two separate tasks.
- Constrain namespace, length, count, and size of dynamic fields from external sources.
- Test round-tripping, malformed keys, reserved names, and collisions.

When distinguishing business keys from dynamic field names, start from domain semantics and the JSON contract: business keys identify data under business rules; dynamic fields extend the schema's property names. Then choose a DTO, Map, or any-setter/any-getter and configure the corresponding key conversion so data is read, validated, and written back faithfully.
