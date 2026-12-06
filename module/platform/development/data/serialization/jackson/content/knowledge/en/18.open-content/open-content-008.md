# Assessing Risks When Mixing Static Properties with Extension Data

In many APIs, an object has a set of stable properties and a set of properties that can vary by partner, version, or event type. For example, an event always has `id`, `type`, and `createdAt`, while the payload may carry specific extra fields such as `campaignCode`, `deviceModel`, or `partnerRegion`.

Jackson supports this model with `@JsonAnySetter` and `@JsonAnyGetter`. `@JsonAnySetter` receives JSON properties that do not match declared properties and places them into an extension structure, usually a `Map`. `@JsonAnyGetter` emits entries from that map as JSON properties at the same level as static properties.

This approach is flexible, yet mixing static data and extension data inside the same object introduces several risks: duplicate keys, schema drift over time, unvalidated data, mass assignment, leakage of unfamiliar fields, unstable runtime types, and resource-consuming payloads. You need to design a clear boundary between properties understood by the application and properties retained solely for compatibility.

## 1. What Are Static Properties and Extension Data?

**Static properties** are fields declared in the Java model with stable names, types, and meanings. For example:

```java
public class PartnerEvent {
    private String id;
    private String type;
    private Instant createdAt;
}
```

The application knows `id` is the identifier, `type` is the event type, and `createdAt` is the occurrence timestamp. These fields can be validated, used in business logic, and checked by the compiler.

**Extension data** consists of properties outside the static schema that still need to be retained or forwarded. For example, a partner also sends:

```json
{
  "id": "evt-1001",
  "type": "order.created",
  "createdAt": "2026-11-12T09:00:00Z",
  "partnerRegion": "south",
  "campaignCode": "NOV26",
  "deviceModel": "terminal-x"
}
```

The fields `partnerRegion`, `campaignCode`, and `deviceModel` may vary across partners. If the DTO declares only three fixed fields, Jackson typically treats the remaining fields as unknown. `@JsonAnySetter` allows collecting them into a map instead of rejecting or ignoring them.

## 2. Using @JsonAnySetter to Accept Undeclared Properties

Example of a DTO with a map holding extensions:

```java
import com.fasterxml.jackson.annotation.JsonAnySetter;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

public class PartnerEvent {
    private String id;
    private String type;
    private Instant createdAt;
    private final Map<String, Object> extensions = new LinkedHashMap<>();

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getType() {
        return type;
    }

    public void setType(String type) {
        this.type = type;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }

    @JsonAnySetter
    public void addExtension(String name, Object value) {
        extensions.put(name, value);
    }

    public Map<String, Object> getExtensions() {
        return extensions;
    }
}
```

When Jackson reads an object, recognized properties such as `id`, `type`, and `createdAt` are mapped to their corresponding fields. Remaining properties are passed to the `addExtension(name, value)` method.

Example:

```java
ObjectMapper mapper = new ObjectMapper();
PartnerEvent event = mapper.readValue(json, PartnerEvent.class);

Object region = event.getExtensions().get("partnerRegion");
```

`@JsonAnySetter` is typically placed on a method taking two parameters: the property name and value. Jackson invokes this method for every property not handled by a static property. You can use `Object` to accept multiple JSON types, or use a more concrete type when extensions have a well-defined schema.

Without an any-setter, and when the mapper has `FAIL_ON_UNKNOWN_PROPERTIES` enabled, an unknown field can cause deserialization to fail. If that feature is disabled, unfamiliar fields may be ignored. `@JsonAnySetter` creates a third option: accepting and retaining extension data.

## 3. Using @JsonAnyGetter to Write Extensions as Sibling Properties

`@JsonAnySetter` only solves the read side. If you want map entries to appear as JSON keys at the same level as static fields, use `@JsonAnyGetter`:

```java
import com.fasterxml.jackson.annotation.JsonAnyGetter;

public class PartnerEvent {
    // Other fields and getters/setters.

    private final Map<String, Object> extensions = new LinkedHashMap<>();

    @JsonAnySetter
    public void addExtension(String name, Object value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, Object> any() {
        return extensions;
    }
}
```

If the map contains:

```java
event.getExtensions().put("partnerRegion", "south");
event.getExtensions().put("campaignCode", "NOV26");
```

The output JSON looks like:

```json
{
  "id": "evt-1001",
  "type": "order.created",
  "partnerRegion": "south",
  "campaignCode": "NOV26"
}
```

Map entries are written as properties of the outermost object, not under an `extensions` key. If you want JSON shaped like:

```json
{
  "id": "evt-1001",
  "extensions": {
    "partnerRegion": "south",
    "campaignCode": "NOV26"
  }
}
```

simply declare the map as a regular property and do not use `@JsonAnyGetter` for that map. The two forms represent different JSON contracts; choose one consistently.

## 4. Risk of Extension Keys Colliding with Static Properties

This is a major risk when mixing both property groups. Suppose a DTO has a static `id` field, yet the extension map also contains the key `id`:

```java
event.setId("evt-1001");
event.getExtensions().put("id", "attacker-controlled-id");
```

When `@JsonAnyGetter` emits the map, the output may contain two members named `id` or yield results dependent on how the serializer processes properties and the generator. A JSON object should not have duplicate keys; different parsers may pick the first value, pick the last value, or handle it differently. Never rely on that behavior.

On the read side, if JSON contains duplicate keys:

```json
{
  "id": "evt-1001",
  "id": "evt-overwritten"
}
```

the parser or databind may accept it and let the last value overwrite the earlier value, depending on configuration. This makes data difficult to audit and can cause discrepancies across system components.

### 4.1. Enforcing a Namespace or Prefix for Extensions

One way to reduce collisions is requiring extensions to use a dedicated namespace:

```json
{
  "id": "evt-1001",
  "type": "order.created",
  "x_partner_region": "south",
  "x_campaign_code": "NOV26"
}
```

Or placing all extensions inside a separate object:

```json
{
  "id": "evt-1001",
  "type": "order.created",
  "extensions": {
    "partnerRegion": "south",
    "campaignCode": "NOV26"
  }
}
```

A nested `extensions` object creates the clearest boundary: keys inside cannot be mistaken for top-level fields. If you must use `@JsonAnyGetter` for compatibility with a flat protocol, define a prefix or a reserved key list.

### 4.2. Checking Reserved Keys

The any-setter can reject disallowed names:

```java
private static final Set<String> RESERVED = Set.of(
    "id", "type", "createdAt", "extensions"
);

@JsonAnySetter
public void addExtension(String name, JsonNode value) {
    if (RESERVED.contains(name)) {
        throw new IllegalArgumentException(
            "Extension key is reserved: " + name
        );
    }
    extensions.put(name, value);
}
```

In many cases, Jackson handles known properties via static setters/fields instead of calling the any-setter. Checking reserved keys remains useful when the map is constructed or modified in Java code, when aliases/naming strategies exist, or when data is merged from multiple sources. Before serializing, verify that the map contains no keys matching static properties.

## 5. Schema Evolution Risk: Today's Extension May Become Tomorrow's Static Field

Suppose version one does not know `partnerRegion`, so it stores it in the map:

```json
{
  "id": "evt-1",
  "partnerRegion": "south"
}
```

In a later version, the application decides `partnerRegion` is an official property and adds a field:

```java
private String partnerRegion;
```

Older records in the database might still store `partnerRegion` in extension JSON, while newer objects also have the static field. If code loads old data and re-serializes it, there is a risk of having two data sources for the same concept or of the map value shadowing the static value during a merge step.

When an extension is promoted to an official field, a transition plan is needed:

1. Choose the canonical data source when both the static field and extension exist.
2. Read old data and move the extension value into the new field.
3. Remove the promoted key from the extension map before serializing.
4. Define how to handle payloads containing both the old name and the new name.
5. Attach a schema version or migration version if needed.
6. Test data before and after migration, including records with conflicting values.

Do not automatically assume the value in the map is always newer or always older. Precedence rules must be defined based on data sources and contract history.

## 6. Extension Data Weakens Type Checking

With static fields:

```java
private long quantity;
private BigDecimal amount;
private boolean active;
```

Jackson knows the target types and can report errors if data cannot be converted per configuration. The application can also use Bean Validation or domain logic to validate values.

With `Map<String, Object>`, a value's runtime type depends on JSON:

- JSON string becomes `String`.
- JSON boolean becomes `Boolean`.
- JSON number can become `Integer`, `Long`, `BigInteger`, or `Double` depending on value and configuration.
- JSON object becomes `Map`.
- JSON array becomes `List`.
- JSON null becomes Java null.

Therefore, code like the following is unsafe:

```java
String region = (String) event.getExtensions().get("partnerRegion");
```

If a partner sends `partnerRegion: 12`, the cast will throw `ClassCastException`. Similarly, casting a number to `Double` can fail if Jackson produces an `Integer` or `Long`.

### 6.1. Using JsonNode to Preserve Explicit JSON Types

If extensions may contain nested objects/arrays or require type checking prior to processing, `Map<String, JsonNode>` is usually clearer than `Map<String, Object>`:

```java
public class PartnerEvent {
    private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> any() {
        return extensions;
    }
}
```

When processing:

```java
JsonNode region = event.getExtensions().get("partnerRegion");

if (region != null) {
    if (!region.isTextual()) {
        throw new IllegalArgumentException(
            "partnerRegion must be a string"
        );
    }
    String value = region.textValue();
}
```

`JsonNode` explicitly preserves JSON types and nested structures. It does not automatically make data valid, but it helps code inspect values before converting them to Java types. For decimals requiring precision, configure `USE_BIG_DECIMAL_FOR_FLOATS` before reading or use a static schema with `BigDecimal`.

### 6.2. Using Concrete Extension Types When the Schema Is Known

If certain extensions are well defined, they do not have to live in a generic map. You can create a child class or dedicated DTO:

```java
public class PartnerAExtensions {
    private String partnerRegion;
    private String campaignCode;
}
```

That way, known data has concrete types, making it easy to validate and document. Open maps should be reserved for parts that are genuinely unstable or need to be retained for forward compatibility.

## 7. Validation Risks and Uncontrolled Data

Annotations such as `@NotNull`, `@Size`, and `@Pattern` are typically placed on static fields or getters. They do not automatically apply to every entry inside an extension map.

Example:

```java
public class PartnerEvent {
    @NotBlank
    private String id;

    private final Map<String, JsonNode> extensions = new LinkedHashMap<>();
}
```

`id` can be validated using Bean Validation, whereas extensions need dedicated logic:

- Limit the number of keys.
- Limit key name length.
- Allow only valid characters or namespaces.
- Limit nested object depth.
- Limit string, array, and object sizes.
- Constrain numbers and value ranges if used by the application.
- Validate any extensions that business logic actually reads.

Do not trust that successful deserialization means an extension is valid. Jackson only proves it can be represented as a map/node; contract validation remains the application's responsibility.

## 8. Mass Assignment Risk When Updating Models with Extensions

A dangerous mistake is taking the entire extension map and applying it to an entity or configuration via reflection:

```java
for (Map.Entry<String, Object> entry : extensions.entrySet()) {
    BeanUtils.setProperty(entity, entry.getKey(), entry.getValue());
}
```

If a client sends keys such as `role`, `isAdmin`, `balance`, `ownerId`, or `status`, the code may inadvertently allow modifying sensitive properties. This is a form of mass assignment: input data is bound to too many properties without an allowlist and proper authorization checks.

Do not use an extension map as an arbitrary update script. Explicitly select permitted keys and translate them into a typed command:

```java
Set<String> allowedExtensions = Set.of(
    "partnerRegion", "campaignCode"
);

for (String key : extensions.keySet()) {
    if (!allowedExtensions.contains(key)) {
        throw new IllegalArgumentException(
            "Unsupported extension: " + key
        );
    }
}
```

If extensions are stored for forwarding rather than business processing, keep them separated from entities and update commands. Read registered keys only through a dedicated adapter.

## 9. Data Leakage Risk When Echoing Extensions in Responses

An application may receive a partner payload, save the extension map, and serialize it back using `@JsonAnyGetter`. While convenient for forward compatibility, this also means any retained unfamiliar field may appear in subsequent responses.

For example, a client sends:

```json
{
  "id": "evt-1",
  "debugToken": "secret-value",
  "internalNote": "do not expose"
}
```

If the map is serialized intact, `debugToken` and `internalNote` may be returned to another client or written into logs/exports. Unfamiliar data could contain tokens, personal information, internal data, or fields meaningful only within the original partner's scope.

Safeguards:

- Do not automatically echo all extensions into public responses.
- Use separate response DTOs or restrict `@JsonAnyGetter` to adapters that must forward data.
- Use an allowlist for extensions permitted in output.
- Strip or mask sensitive keys before logging.
- Do not serialize extension maps directly to public audits/events without data classification.
- Test that responses contain no out-of-contract keys.

If the raw payload must be retained for storage or forwarding, clearly separate the protected raw payload from filtered response DTOs.

## 10. Risk of Duplicate JSON Keys

JSON objects should have unique member names. Payloads with two identical keys can create discrepancies across parsers, gateways, validators, and services:

```json
{
  "role": "user",
  "role": "admin"
}
```

One component might keep the last value while another keeps the first value or raises an error. If a gateway checks the first value while the backend uses the last value, an access-control flaw can arise.

Jackson Core supports duplicate field name detection. You can configure the factory at initialization:

```java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
```

Builder APIs and features can vary by Jackson version; use the API matching your dependency. For untrusted data, strict duplicate detection is worth considering because it rejects objects with duplicate keys rather than silently overwriting.

Checking duplicates on input is still not enough. Before serializing, ensure the extension map contains no key matching a static property. This check is especially important when the map is constructed or updated from Java code, legacy databases, or merged sources.

## 11. Schema Change and Forward Compatibility Risks

Extension maps are often used for compatibility when producers add new fields unknown to older consumers. Three common handling policies exist:

| Policy | Behavior with Unfamiliar Fields | Suitable When |
|---|---|---|
| Strict schema | Reject unfamiliar fields | Closed contract, strictly controlled data |
| Ignore unknown | Discard unfamiliar fields | Consumer only needs the known schema portion |
| Capture unknown | Keep unfamiliar fields in extension map | Gateways, event relays, or systems needing to forward new fields |

Capturing unknown fields prevents data loss as producers expand schemas, yet consumers still have to decide whether to use, store, or re-emit those fields. Keeping a field does not equate to understanding its meaning.

Consider:

- Whether a version/schemaVersion field exists in the envelope.
- Which producer namespace owns the extension.
- Whether an extension might become a static property in the future.
- Whether the system has migrations for stored data.
- Whether older consumers are allowed to re-emit fields they do not understand.
- Whether original types, order, or exact text must be preserved, or only JSON structure.

If exact original text—including whitespace, numeric formatting, or key ordering—must be preserved, `JsonNode`/Map does not guarantee preserving input bytes. Store the original raw payload separately if audit requirements or digital signatures depend on exact source text.

## 12. Data Type and Numeric Precision Risks

With `Map<String, Object>`, a JSON number may map to `Integer`, `Long`, `BigInteger`, or `Double` depending on value and configuration. A monetary amount extension could be read as `Double`, leading to floating-point precision loss.

If extensions can contain decimals needing exact precision, use `JsonNode` alongside `USE_BIG_DECIMAL_FOR_FLOATS`, or move known fields into a DTO using `BigDecimal`.

Do not write code assuming all numbers are `Integer` or `Double`:

```java
Double amount = (Double) extensions.get("amount");
```

Instead, check the actual type or use the node API:

```java
JsonNode amountNode = extensions.get("amount");
if (amountNode == null || !amountNode.isNumber()) {
    throw new IllegalArgumentException("amount must be numeric");
}

BigDecimal amount = amountNode.decimalValue();
```

If the application must preserve extension data types across multiple serialize/deserialize cycles, test round-tripping for strings, booleans, large integers, decimals, nulls, arrays, and nested objects. Structural round-tripping does not necessarily preserve original text formatting.

## 13. Null and Missing Value Risks in Extension Maps

An extension may be absent, present with null, or have a concrete value:

```json
{}
```

```json
{"partnerRegion": null}
```

```json
{"partnerRegion": "south"}
```

In an any-setter, if a property appears with JSON null, the method may receive Java null or `NullNode` depending on parameter type and configuration. If the property does not appear, the any-setter is not invoked for that key.

With `Map<String, JsonNode>`, JSON null is represented by `NullNode`, while a key missing from the map returns Java null on `get(key)`. This helps distinguish them:

```java
if (!extensions.containsKey("partnerRegion")) {
    // Not provided.
} else if (extensions.get("partnerRegion").isNull()) {
    // Provided as null.
} else {
    // Has value.
}
```

With `Map<String, Object>`, JSON null typically becomes Java null, so `containsKey()` is needed to distinguish a missing key from a null key. Do not rely solely on `map.get(key) == null` if the two states carry different meanings.

## 14. Size Limits and Preventing Resource Exhaustion

An extension map can become an unbounded data intake point. A client could send thousands of keys, very long key names, huge strings, deep arrays, or deeply nested objects.

You should limit:

- Total request/body size after decompression.
- Maximum number of extension keys.
- Key name length.
- Nested object/array depth.
- String and number length.
- Child array and object sizes.
- Permitted node kinds for known extensions.
- Processing time and concurrent requests.

Example of enforcing limits in an any-setter:

```java
private static final int MAX_EXTENSION_KEYS = 100;
private static final int MAX_KEY_LENGTH = 80;

@JsonAnySetter
public void addExtension(String name, JsonNode value) {
    if (name == null || name.isBlank() || name.length() > MAX_KEY_LENGTH) {
        throw new IllegalArgumentException("Invalid extension key");
    }
    if (!extensions.containsKey(name)
            && extensions.size() >= MAX_EXTENSION_KEYS) {
        throw new IllegalArgumentException("Too many extension properties");
    }
    extensions.put(name, value);
}
```

Limits inside the setter only check key counts after the parser has already read tokens and created nodes. Combine them with parser limits like `StreamReadConstraints` and HTTP-layer request limits to protect the system before the any-setter is even called.

## 15. Example of Controlled Extension Design

A DTO can combine static fields, extension nodes, allowlists, and reserved key checks:

```java
import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.databind.JsonNode;
import java.time.Instant;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

public class PartnerEvent {
    private static final Set<String> RESERVED_KEYS = Set.of(
        "id", "type", "createdAt", "extensions"
    );

    private String id;
    private String type;
    private Instant createdAt;
    private final Map<String, JsonNode> extensions = new LinkedHashMap<>();

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getType() {
        return type;
    }

    public void setType(String type) {
        this.type = type;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(Instant createdAt) {
        this.createdAt = createdAt;
    }

    @JsonAnySetter
    public void addExtension(String name, JsonNode value) {
        if (RESERVED_KEYS.contains(name)) {
            throw new IllegalArgumentException(
                "Reserved property cannot be stored as extension: " + name
            );
        }
        if (name.length() > 80) {
            throw new IllegalArgumentException("Extension name is too long");
        }
        if (!name.startsWith("x_")) {
            throw new IllegalArgumentException(
                "Extension properties must use the x_ prefix"
            );
        }
        if (!extensions.containsKey(name) && extensions.size() >= 100) {
            throw new IllegalArgumentException("Too many extension properties");
        }
        extensions.put(name, value);
    }

    @JsonAnyGetter
    public Map<String, JsonNode> any() {
        return Collections.unmodifiableMap(extensions);
    }
}
```

This example uses the `x_` prefix as an illustrative contract convention. The actual prefix should be agreed upon by producers and consumers. Returning an unmodifiable view prevents callers from adding/removing entries via the getter, though child `JsonNode` instances may still be mutable in some implementations; if deep immutability is required, copy or convert into an appropriate immutable structure.

In production applications, do not rely solely on generic exceptions from the any-setter. Translate errors into proper validation/API errors, including field names while omitting sensitive values from messages and logs.

## 16. Choosing Map<String, Object> or Map<String, JsonNode>?

| Criterion | `Map<String, Object>` | `Map<String, JsonNode>` |
|---|---|---|
| Ease of use with Java code | Convenient for scalars after type checks | Requires calling node API to extract values |
| Preserves explicit JSON kinds | Natural Java type varies by value/config | Provides `isTextual()`, `isNumber()`, `isArray()`, etc. |
| Nested objects/arrays | Typically becomes nested Map/List | Becomes a `JsonNode` tree |
| Distinguishing JSON null | Usually Java null; needs `containsKey()` | Has dedicated `NullNode` |
| Type checking | `instanceof` and concrete `Number` checks | `isXxx()` methods |
| Numeric precision | Depends on untyped mapping and features | Can configure BigDecimal when reading trees |
| Best fit | Simple extensions, Java logic knows expected types | Dynamic payloads needing structure preservation and explicit type checks |

There is no single map type suited for every system. If extensions are just a few controlled scalars, `Object` can be simple. If you need to keep unfamiliar payloads, inspect nested structures, or validate types before conversion, `JsonNode` is generally safer and clearer.

## 17. When Should You Avoid @JsonAnySetter/@JsonAnyGetter?

Avoid an open model if:

- The contract requires a closed schema and every unfamiliar field must be rejected.
- Data affects permissions, money, state, or critical rules without per-key schemas/validation.
- Consumers do not need to retain or forward unfamiliar fields.
- Extension data might contain secrets or information that must not be emitted externally.
- Fields already have stable structures and should be modeled as static properties or dedicated DTOs.
- There are no limits on key count, nesting depth, or payload size.

In those cases, strict deserialization, dedicated DTOs, or a nested `extensions` property with a specific schema is usually more appropriate.

## 18. Testing Static and Open Behavior

Test at least these cases:

- Static fields map correctly.
- Unknown fields are captured into extensions.
- Extensions are written back via `@JsonAnyGetter` in the exact contract shape.
- Reserved or out-of-namespace keys are rejected.
- Keys colliding with static properties cannot appear in output.
- JSON nulls, scalars, arrays, and nested objects are handled properly.
- Large integers and decimals are preserved per policy.
- Exceeding key count or key length limits is rejected.
- Sensitive extensions do not appear in public responses or logs.
- Payloads with duplicate field names are handled per the chosen policy.

Basic round-trip test example:

```java
class PartnerEventTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void capturesAndWritesUnknownProperties() throws Exception {
        String json = """
            {
              "id": "evt-1",
              "type": "order.created",
              "x_region": "south",
              "x_retry": 2
            }
            """;

        PartnerEvent event = mapper.readValue(json, PartnerEvent.class);

        assertEquals("evt-1", event.getId());
        assertTrue(event.getExtensions().containsKey("x_region"));

        JsonNode output = mapper.readTree(mapper.writeValueAsString(event));
        assertEquals("south", output.path("x_region").asText());
        assertEquals(2, output.path("x_retry").asInt());
    }
}
```

The example above assumes `PartnerEvent` uses `Map<String, JsonNode>` and has the necessary fields configured. If the class requires `JavaTimeModule` for `Instant`, register the module on the test mapper just like in production configuration.

Do not test round-tripping alone. Separately test rejection conditions, collisions, and output allowlists; a passing round-trip does not prove extension data is safe.

## 19. Workflow for Designing Extension Data

When a DTO needs both static fields and dynamic data, clearly define:

1. Which fields belong to the official schema and must have concrete Java types.
2. Which fields may be extended, and which producer owns that namespace.
3. Whether extensions are flattened via `@JsonAnyGetter` or placed inside a separate `extensions` object.
4. The list of static/reserved keys and collision handling rules.
5. Whether the map type is `Object`, `JsonNode`, or a strongly typed extension DTO.
6. Limits on key count, name length, payload size, and data depth.
7. Validation rules for extensions actually consumed by business logic.
8. Mass assignment policy: extensions must never be auto-assigned to entities or commands.
9. Output policy: which extensions may be emitted to responses, logs, or downstream events.
10. How an extension is promoted to a static field when the schema evolves.
11. How duplicate keys, nulls, and precise numeric types are handled.
12. Tests covering deserialization, serialization, collisions, boundary data, and data protection.

## 20. Reference Table

| Need | Approach |
|---|---|
| Capture undeclared JSON properties | `@JsonAnySetter` |
| Write map as sibling properties | `@JsonAnyGetter` |
| Keep extensions in a child object | Regular `Map` property, do not flatten with any-getter |
| Check dynamic types and structures | `Map<String, JsonNode>` |
| Handle simple extensions with natural Java types | `Map<String, Object>` with `instanceof` checks |
| Avoid colliding with static fields | Reserved keys, namespace/prefix, and pre-serialization checks |
| Detect duplicate input keys | Strict duplicate detection on `JsonFactory` |
| Prevent mass assignment | Allowlist and translate into typed commands |
| Prevent extension leakage | Separate response DTOs and output allowlist |
| Support schema evolution | Versioning, migration, and rules for promoting extensions to static fields |
| Guard against oversized open payloads | Limit body size, key count, depth, lengths, and concurrency |

## 21. Conclusion

`@JsonAnySetter` and `@JsonAnyGetter` allow a DTO to combine static properties with extension data. They are useful for events, webhooks, gateways, and integrations that need to forward new fields not yet understood by older consumers. However, an open map also weakens schema boundaries: keys can collide with static fields, data may go unvalidated, runtime types can vary, and extensions might be re-emitted unintentionally.

Keep critical business fields in strongly typed DTOs; place extensions in a dedicated namespace or separate object; check reserved and duplicate keys; enforce size limits; validate any extensions used; never mass-assign maps onto entities; and emit only permitted extensions. When an extension becomes an official field, establish clear migration and data-precedence rules. An open model is safe only when extension scope, key ownership, and schema lifecycle are intentionally governed.
