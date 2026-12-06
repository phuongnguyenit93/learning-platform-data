# Handling Unrecognized Subtypes and Missing Discriminators

In polymorphic JSON, a property can represent multiple distinct Java types. For instance, `payment` might be a card payment, bank transfer, or digital wallet; `event` might be an order-created, order-cancelled, or refund event. Jackson must know which subtype to instantiate during deserialization. That information is typically conveyed by a **type discriminator**, such as `kind`, `type`, or `eventType`.

Problems occur when the discriminator is missing or holds a value the consumer has not registered. These are two different situations: a missing discriminator means the JSON did not supply subtype selection info; an unrecognized discriminator means an ID was supplied, but it does not map to any subtype the consumer knows. A newer producer may introduce a subtype while older consumers are still running, so the handling policy must be designed explicitly.

Jackson supports handling options such as `defaultImpl` in `@JsonTypeInfo`, the `FAIL_ON_INVALID_SUBTYPE` feature, `visible`, `@JsonAnySetter`, named subtype registration, and property-based subtype deduction. No single choice fits every API. Choose between rejecting, falling back, preserving unknown payloads, or versioned handling based on compatibility needs and data criticality.

## 1. Discriminators in Polymorphic JSON

A polymorphic contract typically uses one property to indicate the subtype:

```json
{
  "payment": {
    "kind": "card",
    "cardNumber": "****1234",
    "lastFour": "1234"
  }
}
```

The `kind` value is the discriminator. Jackson uses it to pick the `CardPayment` class. Another payload might use the same `payment` property but pick the bank transfer subtype:

```json
{
  "payment": {
    "kind": "bank-transfer",
    "bankCode": "ABC",
    "accountReference": "ref-82"
  }
}
```

If the consumer only knows `card` and `bank-transfer`, the following situations must be addressed:

| Input JSON | Situation | Question |
|---|---|---|
| Has `"kind": "card"` | Registered type ID | Instantiate `CardPayment`. |
| Has `"kind": "crypto"` | Unknown type ID | Reject, fall back, or preserve payload? |
| Lacks `kind` | Missing type ID | Is there a default subtype? |
| Has `"kind": null` | Explicit null | Treat like missing or reject? |
| Has `"kind": ""` | Empty ID | Is it a valid ID? |

Do not lump all cases together as "Jackson could not find the class." An unknown ID usually indicates the producer extended the schema; a missing ID may stem from a legacy payload, a producer bug, or a client omitting a required field.

## 2. Declaring Subtypes with @JsonTypeInfo and @JsonSubTypes

Payment model example:

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
})
public abstract class Payment {
}

public class CardPayment extends Payment {
    private String cardNumber;
    private String lastFour;
    // Getters and setters
}

public class BankTransfer extends Payment {
    private String bankCode;
    private String accountReference;
    // Getters and setters
}
```

When deserializing:

```java
Payment payment = mapper.readValue(json, Payment.class);
```

Jackson reads the `kind` property, looks up the subtype name in metadata, and instantiates the matching class. `Id.NAME` uses application-defined logical names rather than forcing JSON to carry Java class names.

You can set the subtype name via `@JsonTypeName` on the class instead of putting all names in `@JsonSubTypes`:

```java
@JsonTypeName("card")
public class CardPayment extends Payment {
    // ...
}
```

Whether using annotations or registering via `ObjectMapper.registerSubtypes(...)`, keep the allowed subtype list explicit. IDs in JSON are part of the API contract, so they should stay stable and independent of internal package/class names.

## 3. Distinguishing Missing Type IDs from Unrecognized Type IDs

Two illustrative payloads:

```json
{
  "amount": 1200
}
```

```json
{
  "kind": "crypto",
  "amount": 1200,
  "wallet": "wallet-9"
}
```

The first payload lacks a discriminator. The second payload has a discriminator, but `crypto` has not been registered by the consumer. Without an appropriate fallback, Jackson normally throws a mapping error for both cases because no concrete subtype can be resolved.

Under typical defaults, `DeserializationFeature.FAIL_ON_INVALID_SUBTYPE` is enabled. This feature instructs Jackson to raise an error when a type ID cannot map to a valid subtype, including when the type ID is absent in polymorphic configurations that require an ID. Mapper or framework settings can alter defaults, so verify the actual mapper used by the application.

```java
ObjectMapper strictMapper = new ObjectMapper()
    .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);
```

If you disable the feature without declaring `defaultImpl`, Jackson can return `null` for an unresolvable polymorphic value:

```java
ObjectMapper lenientMapper = new ObjectMapper()
    .disable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);
```

This behavior can silently lose data. The `payment` property may become `null` even though JSON contained a populated object. If the application does not check for `null` after deserialization, errors may surface only at a later processing step.

Do not disable `FAIL_ON_INVALID_SUBTYPE` globally just to ignore a new subtype. If you want to support unknown payloads, use an explicit fallback or a representation capable of preserving the data.

## 4. Using defaultImpl as a Fallback Subtype

`@JsonTypeInfo` has a `defaultImpl` attribute. It specifies the class to use when the type ID is absent or cannot map to any registered subtype. The fallback class must be compatible with the base type and instantiable by Jackson.

For example:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind",
    defaultImpl = UnknownPayment.class
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
})
public abstract class Payment {
}

public class UnknownPayment extends Payment {
    // Fallback implementation
}
```

With this configuration, `card` and `bank-transfer` still map to their respective subtypes. A type ID such as `crypto` or a payload missing `kind` can map to `UnknownPayment`.

### 4.1. Fallbacks Must Have Clear Business Meaning

Do not use a default subtype that pretends to be a known subtype. For example, if a `crypto` payload is mapped to `CardPayment`, the application may misread fields or execute incorrect payment logic.

A fallback should clearly reflect its unrecognized state, for example:

- Retain the received subtype ID if present.
- Store unknown properties for later processing or forwarding.
- Disallow executing business actions that require a verified subtype.
- Supply details for logging/metrics to track new producers.

If a payload must be processed immediately to change financial state, permissions, or critical data, rejecting unknown subtypes is usually safer than falling back and continuing execution.

### 4.2. defaultImpl Does Not Automatically Preserve the Entire Payload

`defaultImpl` only selects the fallback class. It does not automatically capture every property that the class does not declare. To preserve future fields, the fallback class needs an extension map, for instance using `@JsonAnySetter`:

```java
public class UnknownPayment extends Payment {
    private final Map<String, JsonNode> extra = new LinkedHashMap<>();

    @JsonAnySetter
    public void capture(String name, JsonNode value) {
        extra.put(name, value);
    }

    public Map<String, JsonNode> getExtra() {
        return extra;
    }
}
```

`JsonNode` preserves the JSON structure of unknown values, including objects, arrays, strings, numbers, booleans, and null. This is useful when the consumer needs to store or forward payloads while not yet understanding the new schema.

If extension fields need to be serialized back at the same object level, you can add `@JsonAnyGetter` on the map. Test round-trip behavior with the discriminator and colliding field names to ensure output matches the contract; do not assume every type metadata setup flattens the extension map automatically as desired.

## 5. Retaining the Discriminator in the Object via visible = true

By default, when Jackson uses a property as a type ID, that property is consumed to pick the subtype and is not necessarily bound as a regular POJO property. If the class needs to read the discriminator value, set `visible = true`.

For example:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind",
    visible = true,
    defaultImpl = UnknownPayment.class
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
})
public abstract class Payment {
    private String kind;

    public String getKind() { return kind; }
    public void setKind(String kind) { this.kind = kind; }
}
```

With `visible = true`, the type ID is passed into deserialization as a regular property. `UnknownPayment` can retain `kind = "crypto"` so you know which unsupported subtype the producer sent. When the discriminator is missing, `kind` stays unset.

If `visible` remains `false` (the default), do not expect the POJO's `getKind()` getter to hold the type ID simply because JSON has a `kind` property. If storing the ID is required, enable `visible` and declare the matching property, or use a dedicated handling mechanism.

When `visible = true` is enabled, known subtypes also receive the discriminator as a regular property. Either the base class or subtypes need a matching property or an intentional any-setter; otherwise, strict unknown-property handling may treat the discriminator as an unrecognized field after the type resolver has used it.

## 6. Handling Missing Type IDs Differently from Explicit Null

The following payloads are not identical:

```json
{ "amount": 1200 }
```

```json
{ "kind": null, "amount": 1200 }
```

```json
{ "kind": "", "amount": 1200 }
```

The first has a missing discriminator. The second has the property with a `null` value. The third has an empty string, not `null`. Depending on the type resolver path and Jackson version, `null`/empty may go through the invalid type ID branch; never treat them as valid subtype IDs.

If the contract must strictly distinguish missing from explicit `null`, inspect presence at the tree/token layer or use a custom deserialization strategy. `defaultImpl` provides a fallback for absent/unresolvable type IDs, but it is not a full validation tool for all business rules on discriminators.

Example pre-check using a tree:

```java
JsonNode root = mapper.readTree(json);

if (!root.has("kind")) {
    // Discriminator is absent.
} else if (root.get("kind").isNull()) {
    // Discriminator is present with explicit null.
} else if (!root.get("kind").isTextual()
        || root.get("kind").textValue().isBlank()) {
    // Wrong type or blank ID.
} else {
    // Has a string ID; still need to verify whether the ID is registered.
}
```

For large payloads needing streaming, you can inspect `FIELD_NAME` tokens named `kind`, then validate the value token and text value. If you need to deserialize the subtype after checking, buffer the payload or build a replayable parser strategy so you do not try to read the input stream twice.

## 7. Using Id.DEDUCTION When There Is No Explicit Discriminator

In some schemas, producers do not send a `kind` field. Jackson can infer the subtype from distinguishing property names using `JsonTypeInfo.Id.DEDUCTION` (supported since Jackson 2.12).

For example:

```java
@JsonTypeInfo(use = JsonTypeInfo.Id.DEDUCTION)
@JsonSubTypes({
    @JsonSubTypes.Type(CardPayment.class),
    @JsonSubTypes.Type(BankTransfer.class)
})
public abstract class Payment {
}

public class CardPayment extends Payment {
    private String cardToken;
    private String lastFour;
    // Getters and setters
}

public class BankTransfer extends Payment {
    private String bankCode;
    private String accountReference;
    // Getters and setters
}
```

JSON with `CardPayment`'s distinguishing properties can be deduced as the card subtype; JSON with `bankCode` and `accountReference` can be deduced as bank transfer.

`DEDUCTION` does not inspect property values to infer business intent; the mechanism primarily relies on the set of property names present in the input. Therefore:

- If a payload lacks sufficient distinguishing fields, Jackson may fail to differentiate subtypes.
- If two subtypes have overlapping property sets, the payload can be ambiguous.
- If a payload is empty or holds only shared fields, there is not enough information to pick a subtype.
- Adding new properties can impact deduction capability and compatibility.

`DEDUCTION` is not a general-purpose way to guess classes when a discriminator is forgotten. Only use it when schemas have sufficiently distinct and controlled identifying fields. If a new subtype appears, old consumers still cannot deduce it.

## 8. Registering Subtypes with Stable Names

Subtype names are part of the protocol. For example:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerSubtypes(
    new NamedType(CardPayment.class, "card"),
    new NamedType(BankTransfer.class, "bank-transfer")
);
```

This registration can be used instead of or alongside annotations depending on architecture. Use IDs with stable business meaning such as `card`, `bank-transfer`, `refund`; avoid sending fully qualified class names like `com.example.payment.CardPayment`.

### 8.1. Why Be Cautious with Id.CLASS

`JsonTypeInfo.Id.CLASS` uses the Java class name as the type ID. It exposes package layout and tightly couples the JSON contract to internal class names. With untrusted input, broad polymorphic typing can also widen the attack surface if unintended types are allowed to be instantiated.

For public APIs or messages from external systems, generally use `Id.NAME` paired with a list of allowed subtypes. If using default typing or class-based polymorphism, configure type restrictions following the security guidance for your Jackson version.

## 9. Handling Unknown Subtypes with an Explicit Policy

No single policy fits every system. You can choose:

| Policy | When Appropriate | How to Implement |
|---|---|---|
| Strict reject | Commands, payments, permissions, data requiring full comprehension | Do not declare fallback; keep `FAIL_ON_INVALID_SUBTYPE` enabled. |
| Fallback subtype | Consumer must continue receiving messages while isolating unknown kinds | `defaultImpl` pointing to an explicit class like `UnknownEvent`. |
| Capture unknown payload | Gateway/event relay needs to store or forward new schemas | Fallback class using `@JsonAnySetter`/`JsonNode`. |
| Version-specific handling | Subtype changes represent a major contract change | Separate DTOs and mappings per API/event version. |
| Custom resolution | IDs come from a registry or special mapping rules | `TypeIdResolver` or custom deserializer with an allowlist. |

Do not pick a fallback simply to prevent exceptions from being thrown. If the consumer does not understand the subtype's semantics, continuing to process it like a known subtype can cause severe data corruption.

### 9.1. Strict Reject

With a strict policy, omit `defaultImpl` and keep the feature enabled:

```java
ObjectMapper mapper = new ObjectMapper()
    .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);
```

Producers sending a new type ID will trigger a mapping error. At the API/message boundary, translate this error into an appropriate response or dead-letter policy; never return internal stack traces to clients.

### 9.2. Fallback and Isolating Business Processing

If using `UnknownEvent`, make the business flow recognize that state:

```java
if (event instanceof UnknownEvent unknown) {
    unknownEventStore.save(unknown);
    return;
}

processKnownEvent(event);
```

This example saves/quarantines the unknown payload and skips known-subtype processing logic. The subtype name, raw fields, source, and version can be stored alongside metadata to support replay after the consumer is upgraded.

## 10. Fallback Classes and Unknown Fields with JsonNode

A useful fallback can preserve unknown properties:

```java
public class UnknownEvent extends DomainEvent {
    private final Map<String, JsonNode> fields = new LinkedHashMap<>();

    @JsonAnySetter
    public void addField(String name, JsonNode value) {
        fields.put(name, value);
    }

    public Map<String, JsonNode> getFields() {
        return fields;
    }
}
```

If the base class declares the `kind` discriminator with `visible = true`, the type ID value can be assigned to the base class property while the remaining properties are captured by the any-setter. Ensure the discriminator name is not captured as an extension field or unintentionally overwritten.

If payload round-trip is needed, consider `@JsonAnyGetter`:

```java
@JsonAnyGetter
public Map<String, JsonNode> getFields() {
    return fields;
}
```

When serializing back, the extension map can be written at the same object level. Check the case where keys in the map collide with known properties or the discriminator; do not allow extension data to overwrite standard fields.

For byte-for-byte preservation or preserving original formatting/order, `JsonNode` is insufficient because it preserves JSON structure rather than exact whitespace, escaping, or lexical key order in every scenario. If preserving the raw payload is required, store the raw JSON bytes/string separately or use a raw message storage mechanism.

## 11. Custom TypeIdResolver and DeserializationProblemHandler

When subtype names come from a registry or require mapping by tenant/version, static `@JsonSubTypes` may be insufficient. Jackson allows implementing `TypeIdResolver` to map between type IDs and `JavaType`.

A resolver should:

- Return only permitted subtypes.
- Handle unknown IDs per published policy.
- Never load arbitrary classes based on client-sent strings.
- Include the list of valid IDs in errors/logs when appropriate.
- Have tests for valid IDs, unknown IDs, `null`, and missing.

`DeserializationProblemHandler` also provides hooks for the application to intervene when a type ID cannot be resolved or is missing, depending on the Jackson version's API. This is an advanced option when a centralized policy is required. For a single DTO or simple fallback subtype, `defaultImpl` is usually easier to configure and understand.

If writing a resolver/handler, avoid returning a default subtype just to swallow errors. Record the unknown ID and ensure the returned object clearly reflects its unrecognized state.

## 12. As.PROPERTY, As.EXISTING_PROPERTY, and As.EXTERNAL_PROPERTY

The discriminator can reside in different places in JSON:

### 12.1. As.PROPERTY

The type ID sits inside the object itself:

```json
{
  "kind": "card",
  "cardNumber": "****1234"
}
```

This is common and readable. `property = "kind"` specifies the discriminator name.

### 12.2. As.EXISTING_PROPERTY

The discriminator is also a real property of the subtype, and the serializer uses that property as the type ID:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.EXISTING_PROPERTY,
    property = "kind",
    visible = true
)
```

This fits when the model already has a `kind` property and you want it to serve as both domain data and discriminator. Ensure the property value always matches the subtype; if `CardPayment` holds `kind = "bank-transfer"`, the representation becomes contradictory.

### 12.3. As.EXTERNAL_PROPERTY

The type ID sits outside the polymorphic object:

```json
{
  "paymentKind": "card",
  "payment": {
    "cardNumber": "****1234"
  }
}
```

This style is useful when the discriminator belongs to the parent object. Place the annotation on the proper property and test both orderings of the external type ID relative to the value property. A missing external type ID also needs an explicit policy; do not assume it will be inferred from inner fields.

## 13. Handling Discriminators When Deserializing via Tree or Streaming

If you need to distinguish missing, `null`, empty, and unknown before instantiating a subtype, you can read an outer layer into `JsonNode`:

```java
JsonNode root = mapper.readTree(json);
JsonNode paymentNode = root.path("payment");

if (!paymentNode.isObject()) {
    throw new IllegalArgumentException("payment must be an object");
}

JsonNode kindNode = paymentNode.get("kind");
if (kindNode == null) {
    throw new IllegalArgumentException("Missing payment kind");
}
if (!kindNode.isTextual() || kindNode.textValue().isBlank()) {
    throw new IllegalArgumentException("Invalid payment kind");
}

Payment payment = mapper.treeToValue(paymentNode, Payment.class);
```

This example fits moderate payloads where schema validation is needed before binding. `treeToValue` still uses `Payment`'s polymorphic metadata, so unrecognized IDs follow the configured policy.

For large payloads, you can use `JsonParser` to read the object and check the discriminator without materializing the entire tree. However, if you want to switch to databinding after reading through the stream, you must buffer the JSON portion or use a replayable parser strategy. You cannot arbitrarily consume the stream and expect `ObjectMapper` to re-read from the start of input with the same parser.

## 14. Versioning When Producers Add New Subtypes

Suppose producer v1 only sends:

```json
{ "kind": "card", "lastFour": "1234" }
```

Producer v2 adds:

```json
{ "kind": "crypto", "wallet": "wallet-9", "network": "chain-x" }
```

Consumer v1 does not recognize `crypto`. Deployment options include:

1. Upgrade consumers to register the new subtype before producers emit that message type.
2. Create a new event/schema version if the subtype significantly alters semantics.
3. Use a fallback solely to store/quarantine messages, then replay once consumers are upgraded.
4. If the consumer acts merely as a relay, capture raw fields and forward without interpreting the payload.

Adding a subtype can be compatible if consumers are designed to ignore or store unknown type IDs. However, for consumers executing business logic, a new subtype usually cannot be handled properly simply by ignoring it.

### 14.1. Deploying Consumers Before Producers

A typical safe rollout order is:

1. Release consumers capable of recognizing the new subtype or isolating unknown subtypes.
2. Confirm the new consumer is active across all required instances/partitions.
3. Only then enable producers to emit the new subtype.
4. Monitor fallback rates, type ID errors, and dead-letter queues.
5. Remove temporary fallbacks if final policy requires strictness and all producers are aligned.

If producers deploy first, old consumers may start failing immediately when new messages arrive. For event queues, decide retry, dead-letter, and replay policies so messages are neither lost nor retried endlessly.

### 14.2. Never Reuse a Type ID for Different Semantics

A published type ID should preserve the same meaning across versions. If `card` initially meant bank card but is later repurposed for digital wallet, old consumers might instantiate the right class while misinterpreting semantics. Create a new ID or version the event when meaning changes incompatibly.

## 15. Testing Polymorphic Scenarios

Tests should cover known subtypes, unknown IDs, missing discriminators, and invalid payloads.

### 15.1. Registered Subtype

```java
@Test
void readsKnownSubtype() throws Exception {
    String json = """
        {"kind":"card","lastFour":"1234"}
        """;

    Payment payment = mapper.readValue(json, Payment.class);

    assertInstanceOf(CardPayment.class, payment);
}
```

### 15.2. Unknown Subtype with Strict Policy

```java
@Test
void rejectsUnknownSubtypeWhenNoFallbackExists() {
    ObjectMapper strict = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_INVALID_SUBTYPE);

    String json = """
        {"kind":"crypto","wallet":"wallet-9"}
        """;

    assertThrows(JsonMappingException.class, () ->
        strict.readValue(json, PaymentWithoutFallback.class)
    );
}
```

`PaymentWithoutFallback` is a base type configured with known subtypes and no `defaultImpl`. The exact exception class may vary by read path/version; API-layer tests should verify that mapping errors turn into the contracted response or dead-letter outcome.

### 15.3. Missing Discriminator with Fallback

```java
@Test
void usesFallbackWhenTypeIdIsMissing() throws Exception {
    String json = """
        {"amount":1200}
        """;

    Payment payment = mapper.readValue(json, Payment.class);

    assertInstanceOf(UnknownPayment.class, payment);
}
```

### 15.4. Retaining Unknown Discriminator

```java
@Test
void capturesUnknownTypeIdAndAdditionalFields() throws Exception {
    String json = """
        {
          "kind": "crypto",
          "wallet": "wallet-9",
          "network": "chain-x"
        }
        """;

    UnknownPayment payment =
        (UnknownPayment) mapper.readValue(json, Payment.class);

    assertEquals("crypto", payment.getKind());
    assertEquals("wallet-9", payment.getExtra().get("wallet").asText());
    assertEquals("chain-x", payment.getExtra().get("network").asText());
}
```

This test requires `visible = true` and a fallback class with a `kind` property plus an appropriate any-setter.

### 15.5. Missing vs. Explicit Null

If the contract distinguishes these cases, test separately:

- JSON without `kind`.
- JSON with `"kind": null`.
- JSON with `"kind": ""`.
- JSON with `"kind": 123`.
- JSON with `"kind": "not-registered"`.

Verify each case reaches the defined fallback or validation error. Do not test only one unknown-ID payload and assume all invalid discriminator cases are covered.

### 15.6. Testing Round-Trip and Nested Polymorphism

If subtypes appear in lists, maps, or nested objects, test the enclosing structure as well:

```json
{
  "events": [
    { "kind": "created", "orderId": "o-1" },
    { "kind": "cancelled", "reason": "duplicate" }
  ]
}
```

Verify that type IDs are emitted properly during serialization and subtypes are instantiated properly during deserialization. If using fallback capture, test re-serializing to verify extension fields do not overwrite the discriminator or standard fields.

## 16. Common Errors

| Symptom | Cause | Remedy |
|---|---|---|
| Deserialization reports missing type ID | JSON lacks discriminator under `As.PROPERTY` | Add the field or configure an intentional fallback. |
| Unknown subtype causes request failure | Type ID unregistered and strict feature is enabled | Register subtype, version, or use fallback/capture. |
| Polymorphic object becomes `null` | `FAIL_ON_INVALID_SUBTYPE` disabled without fallback | Avoid disabling feature globally; check null or use `defaultImpl`. |
| Fallback loses type ID | `visible` is `false` | Enable `visible = true` and declare discriminator property. |
| Fallback drops future fields | Fallback class lacks any-setter/tree map | Capture extension fields using `JsonNode`. |
| Unknown fields bind to wrong property | Inappropriate default subtype used | Create a dedicated `Unknown` subtype instead of masquerading as a known subtype. |
| `DEDUCTION` reports ambiguity | Subtypes have overlapping property sets | Use an explicit discriminator or design distinct identifying fields. |
| Subtype ID changes on package refactor | Using `Id.CLASS` or class names as contract | Use `Id.NAME` with stable IDs. |
| Fallback message processed like valid subtype | Service lacks `UnknownPayment` branch | Isolate/store message and avoid running known-subtype logic. |

## 17. Process for Choosing a Handling Approach

1. Determine whether the discriminator is required or optional per the contract.
2. List allowed subtypes and assign stable IDs with `Id.NAME`.
3. Decide whether unknown IDs should error, fall back, capture, or go through a new version.
4. If using a fallback, create a dedicated class representing the unknown state; never map to a similar-looking subtype.
5. If the type ID must be kept on the object, enable `visible = true` and declare the discriminator property.
6. If unknown fields must be retained, use `@JsonAnySetter` with `JsonNode`; consider `@JsonAnyGetter` if re-serializing.
7. Keep `FAIL_ON_INVALID_SUBTYPE` enabled for flows requiring strictness; avoid silently returning `null`.
8. Only use `Id.DEDUCTION` when subtypes have sufficiently distinct identifying property sets.
9. For dynamic registries or complex rules, consider `TypeIdResolver`/handlers with an allowlist.
10. Test known IDs, unknown IDs, missing, `null`, empty, wrong types, nested subtypes, and round-trips.
11. Roll out consumers supporting new subtypes before producers when the system permits.
12. Monitor fallback/dead-letter rates to know when temporary compatibility mechanisms can be removed.

Handling unrecognized subtypes and missing discriminators is a decision about the polymorphic contract. `defaultImpl` selects a fallback, `visible` retains the type ID as object data, and `@JsonAnySetter` can preserve future fields. For flows requiring exact semantics, maintain strict mode and reject unknown subtypes. For gateways or consumers needing message preservation, capture and quarantine payloads. Whichever option you choose, never allow an unknown type ID to silently turn into a known subtype or `null` without an explicit signal.
