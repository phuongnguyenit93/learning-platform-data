# Designing Policies for Unrecognized Enum Values

Enums are commonly used to represent states, event types, payment methods, or a named set of values. When Jackson reads JSON into an enum, the string in JSON must map to a constant declared in Java.

Example:

~~~java
public enum OrderStatus {
    NEW,
    PROCESSING,
    COMPLETED,
    CANCELLED
}
~~~

JSON:

~~~json
{
  "status": "PROCESSING"
}
~~~

This payload maps to `OrderStatus.PROCESSING`. However, if a producer sends `"IN_TRANSIT"` while the consumer does not yet have a matching constant, Jackson must apply a designed policy: reject the data, convert to null, use a default constant, or preserve the original code in an extensible data type.

This is a contract compatibility issue between producer and consumer. **There is no single way to handle unknown enums that is right for every system.** The policy must be based on business semantics, version extensibility, and whether the consumer needs to retain unrecognized values for later processing.

## 1. Why can an enum go unrecognized?

A Java enum is a set of constants declared before the program runs. Example:

~~~java
public enum PaymentMethod {
    CASH,
    CARD,
    BANK_TRANSFER
}
~~~

The consumer only recognizes these three values. If JSON sends:

~~~json
{
  "method": "WALLET"
}
~~~

Jackson cannot find the `WALLET` constant and by default reports a mapping error during deserialization.

Common causes:

- The producer adds a new enum constant, but the consumer has not been upgraded yet.
- Two systems use different enum codes, such as `BANK_TRANSFER` and `BANK`.
- The JSON value has a typo or wrong casing.
- The producer changes a constant name without keeping the old alias.
- One system sends an external business code while the Java enum uses internal names.
- Historical data contains values no longer supported by the current version.

You must distinguish unknown enums from malformed JSON. The JSON can be completely syntactically valid while the enum value falls outside the set understood by the consumer.

## 2. Default behavior of Jackson

Given the enum:

~~~java
public enum OrderStatus {
    NEW,
    PROCESSING,
    COMPLETED
}
~~~

Jackson maps JSON strings to enum names by default:

~~~json
{
  "status": "COMPLETED"
}
~~~

If it receives:

~~~json
{
  "status": "IN_TRANSIT"
}
~~~

Jackson typically throws an `InvalidFormatException` (a subclass of `JsonMappingException`), indicating that the value cannot be converted to the target enum type.

This strict behavior is helpful for contracts where every value must be understood by the consumer. It detects out-of-sync producers and consumers rather than silently turning a new state into a different value.

However, for event streams or integrations requiring forward compatibility, rejecting an entire event solely because of a new enum can disrupt the consumer. In such cases, you need to choose a fallback policy or preserve the original code.

## 3. Four approaches to handling unknown enums

There are four common strategies:

| Policy | Implementation | When appropriate |
|---|---|---|
| Strict: reject | Keep default behavior | Unknown values could break business logic or must be detected immediately |
| Convert to null | READ_UNKNOWN_ENUM_VALUES_AS_NULL | Field is optional and null has safe semantics |
| Use default constant | @JsonEnumDefaultValue and READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE | There is a clear business fallback state |
| Preserve original code | Use String or value object instead of a closed enum | Need to forward, store, or reprocess unknown values |

Do not choose a fallback merely to avoid exceptions. An unknown value may carry important meaning that the consumer does not yet understand.

## 4. Strict policy: rejecting unrecognized values

If the consumer must understand every state before processing, keeping the default behavior is the safe choice.

Example:

~~~java
public record PaymentEvent(
    String eventId,
    PaymentStatus status
) {}

public enum PaymentStatus {
    PENDING,
    PAID,
    FAILED,
    REFUNDED
}
~~~

Valid payload:

~~~json
{
  "eventId": "EVT-100",
  "status": "PAID"
}
~~~

Payload with an unrecognized value:

~~~json
{
  "eventId": "EVT-101",
  "status": "REVERSED"
}
~~~

Jackson will report an error when it cannot map `REVERSED` to `PaymentStatus`.

Strict mode is suitable when:

- The enum determines permissions or security flows.
- The enum controls payment, refund, or transaction state.
- Every value needs a specific business processing branch.
- The consumer must reject unrecognized events so the producer fixes them or resends after an upgrade.
- The contract requires producer and consumer to be deployed at the same version.

At the API layer, mapping errors can be translated into a 400 response with an appropriate validation message. Do not return stack traces or Jackson internals to clients.

Strict does not mean every enum must reject unknown values. It is a choice based on the boundary and risk level of each contract.

## 5. Converting unknown enums to null

Jackson has `DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_AS_NULL`. When this feature is enabled, unrecognized enum values are converted to `null` instead of throwing an error.

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(
        DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_AS_NULL
    )
    .build();
~~~

Given the enum:

~~~java
public enum NotificationChannel {
    EMAIL,
    SMS,
    PUSH
}
~~~

JSON:

~~~json
{
  "channel": "IN_APP"
}
~~~

After deserialization, `channel` can be `null`.

### 5.1. When to use null fallback?

Consider it when:

- The field is genuinely optional.
- The consumer does not need to act on unknown values.
- `null` already has clear semantics in the data model.
- Downstream processing can distinguish and handle the undefined state.
- Ignoring the value does not corrupt business logic.

For example, a display channel field used solely for secondary UI. If the consumer does not know the new channel, it can skip displaying that detail.

### 5.2. Risks of null fallback

Converting unknown to `null` loses the original value. The consumer does not know whether the producer sent `IN_APP`, `MOBILE_APP`, or another code.

Additionally, `null` can be misinterpreted as:

- The field was omitted.
- The producer sent an explicit `null`.
- No value actually exists.
- An unknown value was converted to `null` by Jackson.

If business logic needs to distinguish these cases, null fallback does not provide enough information.

Note that `null` cannot be placed in specialized enum structures such as `EnumSet` or used as a valid key in `EnumMap`. Therefore, an unknown-to-null policy must be tested separately if the enum resides in those structures.

## 6. Using a default constant with @JsonEnumDefaultValue

If you want the consumer to receive a value representing an unknown state, Jackson supports `@JsonEnumDefaultValue`.

Example:

~~~java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;

public enum OrderStatus {
    NEW,
    PROCESSING,
    COMPLETED,
    CANCELLED,

    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

Enable the feature:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(
        DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE
    )
    .build();
~~~

When JSON sends:

~~~json
{
  "status": "IN_TRANSIT"
}
~~~

Jackson maps `status` to `OrderStatus.UNKNOWN`.

### 6.1. The meaning of UNKNOWN must be defined

`UNKNOWN` is a constant in the Java model, but it should not automatically be treated as a business state eligible for every operation.

Example:

~~~java
switch (event.status()) {
    case NEW -> handleNew(event);
    case PROCESSING -> handleProcessing(event);
    case COMPLETED -> handleCompleted(event);
    case CANCELLED -> handleCancelled(event);
    case UNKNOWN -> recordUnrecognizedStatus(event);
}
~~~

The `UNKNOWN` branch can log the event, raise an alert, or route it to a manual handling flow. Do not default `UNKNOWN` to mean `NEW`, `FAILED`, or `CANCELLED` without explicit business rules.

### 6.2. Stay cautious when using a default enum

A default enum lets the consumer keep reading payloads, but it also loses the original unknown code. If diagnostics or event forwarding are needed, storing only `UNKNOWN` is insufficient.

One option is storing the raw payload or original enum code in a separate field. Better yet, if the system must preserve every future code, use a `String` or a value object holding the raw code.

### 6.3. The feature requires a marked default enum

`READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` requires an enum constant annotated with `@JsonEnumDefaultValue` so Jackson knows which value to use.

If the enum has no default constant, do not rely on this feature to produce an automatic fallback. Define the default constant and test that configuration.

## 7. Distinguishing unknown enums from letter casing differences

The following values may represent the same meaning under some contracts:

~~~json
"PAID"
"paid"
"Paid"
~~~

By default, Jackson is normally case-sensitive when mapping enum names. If the contract permits case-insensitivity, you can enable `MapperFeature.ACCEPT_CASE_INSENSITIVE_ENUMS`:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_ENUMS)
    .build();
~~~

Then casing variants can map to the same constant.

However, case-insensitivity does not solve completely unknown values. `"IN_TRANSIT"` remains unknown if the enum has no matching constant.

Do not enable case-insensitivity if casing is part of a meaningful distinguishing identifier. For codes from partner systems, it is better to specify casing explicitly in the contract or normalize in the integration adapter.

## 8. Mapping external codes with @JsonCreator and @JsonValue

Java enum names do not have to match JSON codes.

For example, a system wants Java to use readable names while JSON uses short codes:

~~~java
public enum PaymentMethod {
    CASH("C"),
    CARD("CC"),
    BANK_TRANSFER("BANK");

    private final String code;

    PaymentMethod(String code) {
        this.code = code;
    }

    @JsonValue
    public String code() {
        return code;
    }

    @JsonCreator
    public static PaymentMethod fromCode(String code) {
        for (PaymentMethod method : values()) {
            if (method.code.equals(code)) {
                return method;
            }
        }
        throw new IllegalArgumentException(
            "Unknown payment method code: " + code
        );
    }
}
~~~

Serialization:

~~~java
PaymentMethod.CARD
~~~

is represented as:

~~~json
"CC"
~~~

Deserialization receives `"CC"` and invokes the `fromCode` factory.

For enums, `@JsonValue` can be used by Jackson to look up the constant during deserialization in supported cases. However, when custom aliases, casing normalization, or a dedicated unknown policy are needed, a static `@JsonCreator` factory makes the intent clearer.

If the factory throws `IllegalArgumentException` for unknown codes, the error will be wrapped by Jackson into a mapping error. This is the strict approach. It can be replaced with an `UNKNOWN` fallback if the contract permits, though the raw code will be lost unless stored separately.

Do not use Java enum names as long-term wire codes if renaming constants could break clients. A stable code such as `"BANK"` or `"CC"` decouples the external contract from internal implementation names.

## 9. When unrecognized enum values must be preserved

Java enums are closed types: the constant set is fixed at compile time. If the consumer must retain every code sent by the producer, a plain enum is not enough.

You can use `String`:

~~~java
public record PartnerEvent(
    String eventId,
    String statusCode
) {}
~~~

The business layer converts known codes into an enum:

~~~java
public enum KnownStatus {
    NEW,
    PROCESSING,
    COMPLETED
}

public Optional<KnownStatus> knownStatus(String code) {
    try {
        return Optional.of(KnownStatus.valueOf(code));
    } catch (IllegalArgumentException | NullPointerException ex) {
        return Optional.empty();
    }
}
~~~

This preserves the raw `statusCode`. The consumer can:

- Process known codes using the enum.
- Record unknown codes for observability.
- Persist the original event verbatim.
- Forward the event to other consumers.
- Wait to update the mapping once the new code is understood.

It can be encapsulated in a value object:

~~~java
public record StatusCode(String value) {

    public StatusCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Status code is required");
        }
    }

    public Optional<KnownStatus> knownValue() {
        try {
            return Optional.of(KnownStatus.valueOf(value));
        } catch (IllegalArgumentException ex) {
            return Optional.empty();
        }
    }
}
~~~

A value object can add normalization, validation, and mapping rules. Crucially, it retains the raw code instead of replacing every unrecognized value with one generic constant.

Do not use `String` for all internal enums if the value set is truly closed and the compiler can help detect missing switch branches. Use enums for controlled value sets; use `String`/value objects for external codes that can evolve independently of the consumer version.

## 10. Enums in collections and Maps

Unknown enum policies must also be considered when enums reside inside collections:

~~~java
public record BatchRequest(
    List<OrderStatus> statuses
) {}
~~~

JSON:

~~~json
{
  "statuses": ["NEW", "PROCESSING", "IN_TRANSIT"]
}
~~~

If `READ_UNKNOWN_ENUM_VALUES_AS_NULL` is used, the unknown element may be converted to `null`. The consumer must decide whether `null` elements inside the `List` are acceptable.

If `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE` is used, the unknown element can become `UNKNOWN`. This lets the collection continue holding valid enum constants, though the raw code is still lost.

For `EnumSet`, `null` is not a valid element. Therefore, converting unknown enums to `null` does not fit this structure; use strict mode or a deliberate default enum and test directly.

For `Map<OrderStatus, Integer>`, the enum is the key. JSON keys are represented as string property names. Unknown key behavior may differ from enum values in fields or collections because Jackson uses a key deserializer. Write dedicated tests for `Map`/`EnumMap` if the contract uses enum keys; do not assume enum-value features necessarily apply identically to keys.

## 11. Unknown enums and producer/consumer version compatibility

Suppose a producer releases version 2 with a new enum constant:

~~~java
public enum DeliveryStatus {
    CREATED,
    PACKED,
    SHIPPED,
    DELIVERED
}
~~~

Consumer version 1 only knows:

~~~java
public enum DeliveryStatus {
    CREATED,
    PACKED,
    SHIPPED
}
~~~

Producer version 2 sends `DELIVERED`. Consumer version 1 can:

- Reject the event: safe when not understanding the state impacts business logic.
- Convert to null: suitable if the field is secondary and null has clear meaning.
- Convert to `UNKNOWN`: suitable if the consumer has a safe unknown-handling branch.
- Preserve raw code: suitable if the consumer needs to store/forward or process later.

This is a forward compatibility problem: an older consumer receives data from a newer producer.

Backward compatibility is the reverse direction: a newer producer still sends data that older consumers can understand. When adding an enum constant, the producer must consider whether older consumers can tolerate that value.

A safe rollout workflow might be:

1. Upgrade consumers to recognize or handle unknown values first.
2. Deploy the appropriate fallback/forwarding policy.
3. Once consumers are ready, the producer releases the new enum value.
4. Monitor the volume of unknown values to observe which versions are communicating.
5. Only remove fallbacks once all producers/consumers have moved to the new contract and operational evidence confirms it.

Not every system needs this rollout order. Yet for events or financial states, enum changes should be managed as schema changes, not just adding a line to a Java enum.

## 12. Do not confuse unknown enums with null or missing

Three states need to be distinguished:

| JSON | Meaning |
|---|---|
| `status` field absent | Producer omitted the property |
| `"status": null` | Producer sent an explicit null |
| `"status": "FUTURE_STATE"` | Producer sent an enum value not yet known to the consumer |

`READ_UNKNOWN_ENUM_VALUES_AS_NULL` only handles unrecognized enum values during conversion; it does not give missing and explicit null a distinct presence state.

If all of them turn into `null` in the DTO, the application cannot tell whether the producer sent `null` or an unrecognized enum code was converted to `null`.

When this distinction matters, you can:

- Use `JsonNode` to check whether the field exists and whether it is null before converting.
- Use `String`/value object to keep the original code.
- Use a wrapper representing presence/value/unknown.
- Store the raw payload or raw enum code for audit.

Do not choose null fallback if business logic subsequently needs to know the exact code that was sent.

## 13. Testing unknown enum policies

A contract test should verify all branches published by the contract.

Example enum:

~~~java
public enum OrderStatus {
    NEW,
    PROCESSING,
    COMPLETED,

    @JsonEnumDefaultValue
    UNKNOWN
}
~~~

Fallback mapper:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(
        DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE
    )
    .build();
~~~

Test known value:

~~~java
@Test
void readsKnownEnumValue() throws Exception {
    OrderStatus status = mapper.readValue(
        "\"PROCESSING\"",
        OrderStatus.class
    );

    assertEquals(OrderStatus.PROCESSING, status);
}
~~~

Test unknown value:

~~~java
@Test
void mapsUnknownEnumToDefault() throws Exception {
    OrderStatus status = mapper.readValue(
        "\"IN_TRANSIT\"",
        OrderStatus.class
    );

    assertEquals(OrderStatus.UNKNOWN, status);
}
~~~

Test strict mapper:

~~~java
@Test
void rejectsUnknownEnumWhenStrict() {
    ObjectMapper strictMapper = JsonMapper.builder().build();

    assertThrows(JsonMappingException.class, () ->
        strictMapper.readValue("\"IN_TRANSIT\"", OrderStatus.class)
    );
}
~~~

Test casing if the contract allows it:

~~~java
@Test
void acceptsDifferentEnumCasingWhenConfigured() throws Exception {
    ObjectMapper caseInsensitiveMapper = JsonMapper.builder()
        .enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_ENUMS)
        .build();

    OrderStatus status = caseInsensitiveMapper.readValue(
        "\"processing\"",
        OrderStatus.class
    );

    assertEquals(OrderStatus.PROCESSING, status);
}
~~~

Beyond unit tests for a single enum, test enums inside DTOs, Lists, Map keys, and actual API structures.

### 13.1. Recommended test matrix

| Case | Strict | Unknown-to-null | Default enum |
|---|---|---|---|
| Known value | Matching enum | Matching enum | Matching enum |
| Unknown value | Mapping exception | null | Default constant |
| JSON null | Per null policy | Per null policy | Per null policy |
| Missing field | Per creator/default | Per creator/default | Per creator/default |
| Wrong JSON type | Mapping exception or coercion policy | Not automatically treated as unknown enum | Not automatically treated as unknown enum |
| Different casing | Per case policy | Per case policy | Per case policy |

Key point: unknown enum, null, missing, and wrong JSON type are four distinct cases. Tests should not lump them together into one "invalid input" case.

## 14. Observability and operations when using fallbacks

If choosing `UNKNOWN` or null fallback, establish visibility into occurrence frequency:

- Count unknown codes by producer or integration.
- Log raw codes in a controlled manner, avoiding logging sensitive data.
- Attach producer/schema version if available.
- Alert when a new value appears unexpectedly frequently.
- Track how long unknown codes persist to decide when to update the enum.

Do not simply log the string `"Unknown enum"` and drop the actual code. Without the raw code or original payload, operations teams will struggle to determine what the producer sent.

Also do not log entire raw payloads by default. Payloads may contain personal information, tokens, or sensitive data. Log only necessary fields, properly sanitized and governed by an appropriate retention policy.

## 15. Selection principles

- **Strict** when every enum has mandatory business meaning that must be understood.
- **Unknown-to-null** when the field is optional and null is a safe fallback without needing to retain the raw code.
- **Default enum** when an `UNKNOWN` branch is explicitly handled and losing the original code is acceptable.
- **String/value object** when unrecognized codes must be preserved, forwarded, or processed later.
- **Case-insensitive** only when the contract permits casing differences.
- **Versioned rollout** when producer/consumer can be upgraded independently.

An unrecognized enum value signals a divergence between the contract emitted by the producer and the consumer's understanding. Jackson provides mechanisms to reject, fall back, or map codes, yet the final decision belongs to business design and compatibility requirements. Choose a policy for each boundary, test both known and unknown values, and retain the raw code when the system must preserve information.
