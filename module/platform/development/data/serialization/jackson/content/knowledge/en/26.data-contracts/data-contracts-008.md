# Managing New Enum Values and Subtypes

Enums and polymorphic subtypes are commonly used to represent statuses, event types, payment methods, or variants of a data model. When an application exchanges JSON with multiple services or client versions, these value sets can evolve over time: a producer starts sending a new enum constant or a new subtype while older consumers have not yet been updated.

If a consumer does not recognize a new value, Jackson can reject deserialization. That is often safe behavior because data is not misinterpreted. However, a data contract needs an explicit compatibility policy: when to reject, when to map to UNKNOWN, when to preserve the payload for later handling, and how to roll out changes without breaking running consumers.

Two cases must be distinguished:

- **New enum value**: the discriminator is a value within an enum set, such as status = "ON_HOLD".
- **New subtype**: the discriminator selects a concrete class in a hierarchy, such as type = "shipment-delayed".

The two cases involve different Jackson APIs and fallback strategies. This lesson explains how to manage both so a JSON contract can evolve while remaining explicit and safe.

## 1. Why Can New Values Break Older Consumers?

Suppose an order service initially publishes:

~~~json
{
  "id": "ORD-100",
  "status": "PENDING"
}
~~~

Java enum:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

After an upgrade, the producer adds ON_HOLD:

~~~json
{
  "id": "ORD-100",
  "status": "ON_HOLD"
}
~~~

The older consumer lacks an ON_HOLD constant. Under default settings, Jackson usually throws a mapping error when it cannot convert that string to an enum constant.

The same situation occurs with polymorphic types. Initially a consumer knows these events:

~~~json
{
  "type": "order-created",
  "orderId": "ORD-100"
}
~~~

A new producer starts sending:

~~~json
{
  "type": "order-paused",
  "orderId": "ORD-100",
  "reason": "inventory-check"
}
~~~

If the order-paused subtype is not registered in the consumer, Jackson does not know which class to instantiate.

This is a version compatibility issue between producers and consumers. Adding an enum constant or subtype in one service alone does not ensure the entire system can read the new data.

## 2. Distinguishing Enums from Polymorphic Subtypes

| Aspect | Enum Value | Polymorphic Subtype |
|---|---|---|
| JSON representation | A scalar, usually a string | Discriminator inside an object or wrapper structure |
| Example | "PAID" | {"type":"card-payment", ...} |
| Java type | A constant inside an enum | A concrete class in a hierarchy |
| Jackson mechanism | Enum deserializer | Type resolver and subtype deserializer |
| Fallback configuration | Enum default/null/custom creator | defaultImpl or problem handler |
| Primary risk | New value rejected or misinterpreted | New class unrecognized or fallback drops data |

Do not handle unknown enums and unknown subtypes with the same trick. An enum is a finite set of values, whereas subtypes can have different fields, behaviors, and payload structures.

## 3. How Jackson Reads Enums by Default

Jackson typically maps enum constant names from JSON strings:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

~~~java
OrderStatus status = mapper.readValue(
        "\"PAID\"",
        OrderStatus.class
);
~~~

The result is OrderStatus.PAID.

If the JSON contains a non-existent value:

~~~java
OrderStatus status = mapper.readValue(
        "\"ON_HOLD\"",
        OrderStatus.class
);
~~~

Jackson normally throws a mapping error such as InvalidFormatException. This is the strict choice: the consumer immediately catches values outside the known set.

Strict mode is appropriate when every status carries specific business semantics and the consumer cannot safely handle an unknown status. For instance, a payment processor must not treat a new payment status as PAID or CANCELLED.

## 4. Defining Stable Enum Names on the Wire

Java enum constant names do not have to be the names emitted on the wire. A JSON contract should use stable, readable names independent of code refactoring.

### 4.1. Using @JsonProperty on enum constants

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public enum OrderStatus {

    @JsonProperty("pending")
    PENDING,

    @JsonProperty("in-progress")
    IN_PROGRESS,

    @JsonProperty("completed")
    COMPLETED,

    @JsonProperty("cancelled")
    CANCELLED
}
~~~

JSON:

~~~json
{
  "status": "in-progress"
}
~~~

Jackson maps in-progress to OrderStatus.IN_PROGRESS. Renaming the Java constant later does not automatically change the wire name as long as the annotation stays unchanged.

### 4.2. Using @JsonValue and @JsonCreator

When clearer conversion logic is needed, define the wire value with @JsonValue and the parser with @JsonCreator:

~~~java
public enum OrderStatus {
    PENDING("pending"),
    IN_PROGRESS("in-progress"),
    COMPLETED("completed"),
    CANCELLED("cancelled");

    private final String wireValue;

    OrderStatus(String wireValue) {
        this.wireValue = wireValue;
    }

    @JsonValue
    public String wireValue() {
        return wireValue;
    }

    @JsonCreator
    public static OrderStatus fromWireValue(String value) {
        for (OrderStatus status : values()) {
            if (status.wireValue.equals(value)) {
                return status;
            }
        }

        throw new IllegalArgumentException(
                "Unsupported order status"
        );
    }
}
~~~

This controls:
- JSON names independent of constant names.
- Legacy alias support in the factory.
- Value normalization if allowed by the contract.
- Explicit choice of whether unknown values are rejected or mapped to UNKNOWN.

Never use enum ordinals as a JSON contract. Constant order can change when adding or reordering enum entries, causing old numeric values to point to different statuses.

Also be cautious with toString() as a wire format. toString() is often meant for display/debugging and may be edited for internal reasons. Use an explicitly defined wire value.

## 5. Accepting Unknown Enum Values with UNKNOWN

If a consumer can continue operating safely upon seeing an unfamiliar status, you can define a fallback constant:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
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

When Jackson encounters an enum value without a matching constant, it can use the constant annotated with @JsonEnumDefaultValue:

~~~java
OrderStatus status = mapper.readValue(
        "\"ON_HOLD\"",
        OrderStatus.class
);

assert status == OrderStatus.UNKNOWN;
~~~

This fits cases where:
- The consumer can display "unknown status".
- The consumer only records or forwards the message.
- Business rules do not require a specific action for every status.
- The system monitors the frequency of unknown values.

Do not use UNKNOWN if downstream code treats it like an ordinary business status. For example, never default UNKNOWN into a status eligible for shipping or refunding.

### 5.1. Feature READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE

This feature uses the enum constant marked @JsonEnumDefaultValue as a fallback. If no constant is marked, do not expect Jackson to pick an arbitrary value; verify configuration and write tests to confirm desired behavior.

The annotation only marks the fallback constant. You must enable the corresponding DeserializationFeature for Jackson to use it for unknown enum values.

### 5.2. Converting unknown enums to null

Jackson also provides:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(
                DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_AS_NULL
        )
        .build();
~~~

When encountering an unrecognized enum value, Jackson can return null.

This is appropriate only when null has a clear meaning in the model and the business layer handles null safely. If null is also interpreted as "not selected", "no data yet", or "use default", distinct meanings can get conflated.

There is also a practical limitation: certain collections like EnumSet and EnumMap do not allow null elements/keys. Unknown enums mapped to null may be skipped or fail to insert into collections as expected. Test collection cases rather than only single enum fields.

### 5.3. Comparing the three enum policies

| Policy | Behavior on New Value | When to Use |
|---|---|---|
| Default strict | Throws mapping error | New value cannot be handled safely |
| READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE | Uses @JsonEnumDefaultValue constant | A clear UNKNOWN state exists |
| READ_UNKNOWN_ENUM_VALUES_AS_NULL | Returns null | Null is permitted by contract and handled cleanly |

Do not enable a feature globally just because one enum needs a fallback. If different enums under the same ObjectMapper have different requirements, consider a custom deserializer or a mapper/reader configured for the appropriate scope.

## 6. Custom Enum Creators for Aliases and Unknown Values

A @JsonCreator factory can support both old and new names:

~~~java
public enum OrderStatus {
    PENDING,
    IN_PROGRESS,
    COMPLETED,
    CANCELLED,
    UNKNOWN;

    @JsonCreator
    public static OrderStatus fromJson(String value) {
        if (value == null) {
            return null;
        }

        return switch (value) {
            case "pending" -> PENDING;
            case "in-progress", "processing" -> IN_PROGRESS;
            case "completed", "done" -> COMPLETED;
            case "cancelled", "canceled" -> CANCELLED;
            default -> UNKNOWN;
        };
    }

    @JsonValue
    public String toJson() {
        return switch (this) {
            case PENDING -> "pending";
            case IN_PROGRESS -> "in-progress";
            case COMPLETED -> "completed";
            case CANCELLED -> "cancelled";
            case UNKNOWN -> "unknown";
        };
    }
}
~~~

Here processing and done act as input aliases. When serializing, each constant has one official wire value.

Benefits:
- Preserves compatibility with legacy names during transition.
- Can normalize casing according to explicit rules.
- Can map unknowns to UNKNOWN.
- Does not depend on Java constant names.

Understand that a custom @JsonCreator controls the conversion itself. If the factory returns UNKNOWN for every unfamiliar value, READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE no longer governs the strings handled by the factory. Choose one mechanism as the source of truth rather than layering multiple fallbacks.

## 7. Enum Value Case Sensitivity

By default, enum names are usually matched case-sensitively. For instance, PENDING and pending can be treated as two different values unless wire mapping defines aliases.

You can enable case-insensitive enum reading via MapperFeature.ACCEPT_CASE_INSENSITIVE_ENUMS:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_ENUMS)
        .build();
~~~

When enabled, consumers may accept variations such as PAID, paid, or Paid depending on the enum mapping mechanism.

Enable this only when allowed by the contract. Broader matching can mask producer mistakes or allow multiple representations for the same value. For hyphenated wire values or custom aliases, @JsonCreator usually provides finer control.

## 8. Adding Enum Constants While Preserving Compatibility

When a producer adds a new enum constant, consider both old and new directions:

~~~mermaid
flowchart TD
    A[Producer adds enum value] --> B{Does consumer know the value?}
    B -->|Yes| C[Deserialize into matching constant]
    B -->|No| D{Unknown policy configured?}
    D -->|Strict| E[Mapping error]
    D -->|UNKNOWN fallback| F[Receive UNKNOWN and monitor]
    D -->|Null fallback| G[Receive null, handle null safely]
~~~

Example matrix:

| Producer | Consumer | Result |
|---|---|---|
| Old version sends only PENDING/PAID | New version also knows ON_HOLD | New consumer reads old values |
| New version sends ON_HOLD | Strict old consumer | Old consumer errors |
| New version sends ON_HOLD | Old consumer with UNKNOWN fallback | Old consumer continues with UNKNOWN |
| New version sends ON_HOLD | Old consumer mapping unknown to null | Old consumer must handle null safely |

A fallback does not automatically make the system business-compatible. A consumer receiving UNKNOWN may still need to reject the operation, request an upgrade, or route the message to a queue for later processing.

## 9. Polymorphic Subtypes and Type Discriminators

For interfaces or abstract classes, Jackson needs type metadata to choose the concrete class during deserialization.

Example hierarchy:

~~~java
public interface DomainEvent {
    String getEventId();
}

public class OrderCreated implements DomainEvent {
    private String eventId;
    private String orderId;

    // Constructor, getters, and setters.
}

public class OrderCancelled implements DomainEvent {
    private String eventId;
    private String orderId;
    private String reason;

    // Constructor, getters, and setters.
}
~~~

Subtype declaration:

~~~java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "type"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = OrderCreated.class, name = "order-created"),
        @JsonSubTypes.Type(value = OrderCancelled.class, name = "order-cancelled")
})
public interface DomainEvent {
    String getEventId();
}
~~~

JSON:

~~~json
{
  "type": "order-created",
  "eventId": "EVT-001",
  "orderId": "ORD-100"
}
~~~

Jackson uses the type ID order-created to select OrderCreated.

Type ID names are part of the wire contract. Use stable logical names rather than fully qualified class names. When renaming packages or classes during refactoring, producers can continue sending order-created.

### 9.1. Using @JsonTypeName for subtypes

~~~java
@JsonTypeName("order-created")
public class OrderCreated implements DomainEvent {
    // Fields and methods.
}
~~~

@JsonTypeName assigns a logical name to a subtype. Jackson still needs the subtype to be known via @JsonSubTypes, registerSubtypes, or an equivalent resolver mechanism.

### 9.2. Registering subtypes on a module or mapper

If you cannot modify the base class or want to register subtypes centrally:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .build();

mapper.registerSubtypes(
        new NamedType(OrderCreated.class, "order-created"),
        new NamedType(OrderCancelled.class, "order-cancelled")
);
~~~

Registration must occur before the mapper is used to handle requests. Once configured, ObjectMapper should be reused rather than mutating the registry across requests.

## 10. What Happens When a Consumer Encounters a New Subtype?

Suppose a new producer sends:

~~~json
{
  "type": "order-paused",
  "eventId": "EVT-900",
  "orderId": "ORD-100",
  "reason": "inventory-check"
}
~~~

An older consumer only knows order-created and order-cancelled. Type ID order-paused maps to no class.

Under typical strict settings, Jackson reports an error such as InvalidTypeIdException (a subtype of JsonMappingException). This is reasonable when the consumer has no rules for processing the new event.

Never guess classes from type ID names or load classes named directly by the payload. Always use an allowlist of registered subtypes.

## 11. Handling Unknown Subtypes with defaultImpl

@JsonTypeInfo provides the defaultImpl attribute to specify a fallback type when a type ID is unrecognized or missing, depending on configuration and context.

Example:

~~~java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "type",
        visible = true,
        defaultImpl = UnknownEvent.class
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = OrderCreated.class, name = "order-created"),
        @JsonSubTypes.Type(value = OrderCancelled.class, name = "order-cancelled")
})
public interface DomainEvent {
    String getEventId();
}
~~~

The fallback class can retain the type ID and unrecognized fields:

~~~java
public class UnknownEvent implements DomainEvent {

    private String type;
    private String eventId;
    private Map<String, JsonNode> additionalProperties =
            new LinkedHashMap<>();

    @Override
    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public String getType() {
        return type;
    }

    public void setType(String type) {
        this.type = type;
    }

    @JsonAnySetter
    public void addProperty(String name, JsonNode value) {
        additionalProperties.put(name, value);
    }

    @com.fasterxml.jackson.annotation.JsonAnyGetter
    public Map<String, JsonNode> getAdditionalProperties() {
        return additionalProperties;
    }
}
~~~

With visible = true, the type ID is passed forward into deserialization like a normal property. This allows UnknownEvent to retain the unrecognized subtype name. @JsonAnySetter can store undeclared properties in a map.

This fits consumers that must:
- Receive new messages without crashing the whole stream.
- Record the unrecognized type ID.
- Store or forward the payload for later handling.
- Track the emergence of new event types.

### 11.1. A fallback does not mean the new event is understood

UnknownEvent only holds data. It does not carry the business behavior of OrderPaused.

Do not treat UnknownEvent like OrderCreated or OrderCancelled. The consumer should:
- Park the message in a holding area.
- Forward it to a component that understands that type ID.
- Emit metrics/alerts for unknown subtypes.
- Intentionally skip it if permitted by contract and the event does not affect state.
- Reject it if it cannot be skipped safely.

If the new event affects inventory, payments, or access permissions, skipping it can corrupt system state.

### 11.2. Controlling unknown field data

UnknownEvent uses a JsonNode map to retain extra properties. This preserves structured payloads, yet you still must bound JSON size and depth per system requirements.

Do not log the entire map. Store payloads in access-controlled storage or log only the type ID, request ID, and field count.

### 11.3. Re-serializing UnknownEvent

Being able to deserialize an unknown subtype into UnknownEvent does not automatically guarantee that re-serializing it emits the exact original type ID. If round-tripping or message forwarding is needed, explicitly design how serializers preserve the type ID and original properties. A custom serializer/type resolver or storing the raw JSON separately may be necessary.

Test both read and write directions; do not assume defaultImpl automatically yields a wire representation that round-trips cleanly.

## 12. Handling Unknown Subtypes with DeserializationProblemHandler

In systems needing a centralized policy, Jackson provides DeserializationProblemHandler. A handler can intercept unresolved type IDs and return a JavaType permitted by the application.

This mechanism is useful when:
- Multiple base types share the same unknown policy.
- You need to emit metrics or alerts when new type IDs appear.
- You want to choose fallbacks from an application-controlled registry.
- You want to keep subtype policy logic out of model annotations.

A handler should only return concrete types from an allowlist. Never pass a JSON type ID to Class.forName() or dynamically load arbitrary classes.

Another option is to leave strict mode active and catch InvalidTypeIdException at the message consumer layer. When no genuinely safe fallback strategy exists, rejecting the message and sending it to a dead-letter queue is usually clearer than constructing a placeholder object.

## 13. FAIL_ON_INVALID_SUBTYPE and Strict Policy

Jackson has DeserializationFeature.FAIL_ON_INVALID_SUBTYPE. When enabled, failing to resolve a polymorphic type ID normally causes deserialization to fail. This is a safe default in many configurations.

If this feature is disabled, unresolved subtypes may be represented as null when no suitable default implementation exists. That can trigger delayed errors in business code if null is unhandled.

Do not disable the feature globally just to avoid exceptions. If a fallback is desired, use defaultImpl or a handler with an explicit unknown type. Without a safe fallback, keep strict mode so invalid messages fail right at the deserialization boundary.

## 14. Using Unknown Subtypes and Unknown Enums Responsibly

Both kinds of fallbacks can be designed alongside each other, each with distinct semantics.

For example:
- OrderStatus.UNKNOWN: an order status unknown to the consumer.
- UnknownEvent: an event with an unregistered type ID, retaining its payload for forwarding or later processing.

Never map all unfamiliar subtypes onto an existing event. Likewise, never map unfamiliar enums onto a status with specific business behavior.

~~~mermaid
flowchart TD
    A[JSON input] --> B{Discriminator}
    B -->|Enum field| C[Enum deserializer]
    B -->|Polymorphic type| D[Type resolver]
    C --> E{Enum value known?}
    E -->|Yes| F[Known enum constant]
    E -->|No| G[Reject / UNKNOWN / null]
    D --> H{Subtype known?}
    H -->|Yes| I[Known concrete subtype]
    H -->|No| J[Reject / UnknownEvent / handler]
~~~

Fallbacks must yield a state that all downstream consumers interpret accurately. If downstream code fails to handle UNKNOWN or UnknownEvent, the fallback merely turns an exception into a harder-to-detect bug.

## 15. Compatibility When Adding a New Subtype

When adding a new subtype to a hierarchy, consider version combinations:

| Producer | Consumer | Outcome |
|---|---|---|
| Old producer sends order-created | New consumer knows both old and new | Reads normally |
| New producer sends order-paused | New consumer has registered the subtype | Reads as the new subtype |
| New producer sends order-paused | Strict old consumer | Reports unknown type ID |
| New producer sends order-paused | Old consumer with UnknownEvent fallback | Receives fallback, lacks new subtype logic |
| New producer sends old subtype with a new field | Old consumer | Depends on unknown-property policy |

A new subtype is usually an additive change for updated consumers, yet it is not automatically compatible with strict older consumers.

With message queues, older consumers may still run after a new producer deploys. Check all consumer groups, retry queues, and dead-letter queues before emitting new producer events.

## 16. Safe Rollout Strategy

A common workflow:

1. **Expand consumers first**: deploy versions that understand the new enum value or subtype.
2. **Preserve old values**: do not rename already published wire values.
3. **Verify backward reading**: new consumers must continue reading previous-version payloads.
4. **Deploy producers afterward**: begin emitting new values only once required consumers are ready.
5. **Monitor unknowns**: track metrics for UNKNOWN enums, unknown subtypes, InvalidFormatException, and InvalidTypeIdException.
6. **Keep a rollback plan**: producers can stop emitting new values if consumers hit widespread errors.
7. **Retire aliases/fallbacks on a schedule**: remove legacy names only after all consumers and stored data have transitioned.

In event-driven systems, deploying consumers before producers usually lowers risk. If all consumers cannot be upgraded simultaneously, use contract versions or capability negotiation so producers know which type IDs consumers support.

## 17. Preserving Old Wire Values When Renaming Enums or Subtypes

Do not change a published wire value directly just to rename a Java class or enum constant.

For example, Java renames IN_PROGRESS to PROCESSING while JSON must keep in-progress:

~~~java
public enum OrderStatus {
    PENDING,
    PROCESSING,
    COMPLETED;

    @JsonCreator
    public static OrderStatus fromJson(String value) {
        return switch (value) {
            case "pending" -> PENDING;
            case "in-progress", "processing" -> PROCESSING;
            case "completed" -> COMPLETED;
            default -> throw new IllegalArgumentException(
                    "Unsupported order status"
            );
        };
    }

    @JsonValue
    public String toJson() {
        return switch (this) {
            case PENDING -> "pending";
            case PROCESSING -> "in-progress";
            case COMPLETED -> "completed";
        };
    }
}
~~~

Consumers accept both old and new names during transition, while serialization emits only one official wire value.

For subtypes, keep the old type ID in @JsonSubTypes or register an alias pointing to the same class. Never reuse an old type ID for a different meaning, because stored payloads or queued messages could be misinterpreted.

## 18. Unknown Properties Are Separate from Unknown Subtypes

Once a type ID is recognized, the subtype may still contain a new field unknown to older consumers.

Example:

~~~json
{
  "type": "order-created",
  "eventId": "EVT-001",
  "orderId": "ORD-100",
  "sourceRegion": "ap-southeast-1"
}
~~~

The older consumer knows OrderCreated but does not know sourceRegion. Behavior depends on unknown-property configuration:
- Strict: errors upon encountering unmapped property.
- Ignore: skips unknown field.
- @JsonAnySetter: saves extra fields into a map.
- Tree/DTO: keeps payload per flexible schema.

This differs from unknown subtypes:
- Unknown property: class is known, but has a new field.
- Unknown subtype: discriminator selects an unregistered class.

A forward-compatible system must decide both independently. Ignoring unknown properties does not help Jackson instantiate a class when the type ID itself is unrecognized.

## 19. Testing Enum Evolution

Tests should cover:
- Old enum values remain readable.
- New values map to the matching constant in new consumers.
- Unknown values are rejected in strict mode.
- Unknown values map to UNKNOWN when the default feature is enabled.
- Nulls are handled per contract.
- Wire values during serialization remain stable.
- Legacy aliases remain readable during migration.

Example with default enum:

~~~java
@Test
void mapsUnknownEnumValueToUnknown() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
            .enable(
                    DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE
            )
            .build();

    OrderStatus status = mapper.readValue(
            "\"ON_HOLD\"",
            OrderStatus.class
    );

    assertEquals(OrderStatus.UNKNOWN, status);
}
~~~

Strict mode test:

~~~java
@Test
void rejectsUnknownEnumValueByDefault() {
    assertThrows(
            JsonProcessingException.class,
            () -> strictMapper.readValue(
                    "\"ON_HOLD\"",
                    OrderStatus.class
            )
    );
}
~~~

## 20. Testing Unknown Polymorphic Subtypes

For a known subtype:

~~~java
@Test
void readsKnownSubtype() throws Exception {
    String json = """
            {
              "type": "order-created",
              "eventId": "EVT-001",
              "orderId": "ORD-100"
            }
            """;

    DomainEvent event = mapper.readValue(json, DomainEvent.class);

    assertInstanceOf(OrderCreated.class, event);
}
~~~

For an unknown subtype in strict mode:

~~~java
@Test
void rejectsUnknownSubtypeInStrictMode() {
    String json = """
            {
              "type": "order-paused",
              "eventId": "EVT-900",
              "orderId": "ORD-100"
            }
            """;

    assertThrows(
            InvalidTypeIdException.class,
            () -> strictMapper.readValue(json, DomainEvent.class)
    );
}
~~~

When using an UnknownEvent fallback, also test:
- Actual class is UnknownEvent.
- Type ID order-paused is preserved.
- Unknown fields are stored per policy.
- Downstream handlers do not process UnknownEvent as a known event.
- Re-serializing preserves the type ID and payload per contract if forwarding is required.

Do not only test that the fallback throws no exception. Test that the fallback retains enough information for the system to handle it safely.

## 21. Common Design Mistakes

| Practice | Problem | Fix |
|---|---|---|
| Adding enum constant without checking old consumers | Old consumers may throw mapping errors | Choose strict or UNKNOWN before producer emits it |
| Using enum ordinals in JSON | Reordering constants changes meaning | Use stable wire strings |
| Using class names as public type IDs | Refactoring packages/classes breaks contract | Use Id.NAME and logical types |
| Mapping unknown enum to PAID/PENDING | New data misinterpreted in business logic | Use UNKNOWN or reject |
| Mapping any unknown subtype to a known subtype | Produces objects with wrong semantics | Use UnknownEvent or strict mode |
| Disabling FAIL_ON_INVALID_SUBTYPE globally | Can produce unexpected nulls | Use controlled defaultImpl/handler |
| Enabling defaultImpl without saving type ID | Loses original subtype info | Use visible=true and store discriminator if needed |
| Ignoring unknown fields and assuming unknown subtypes are supported | Two distinct issues | Configure properties and type resolvers separately |
| Letting payloads pick arbitrary classes | Risk of instantiating unauthorized classes | Use a subtype allowlist |
| Changing published type IDs | Old messages become unreadable | Keep aliases or legacy mappings |
| Deploying producer before consumer | New messages hit unready consumers | Roll out consumers before producers |
| Using UNKNOWN while downstream ignores it | Errors turn into silent wrong states | Define UNKNOWN handling at every layer |

## 22. Security Principles for Polymorphic Deserialization

Type discriminators can influence which class gets instantiated. Therefore, allow only subtypes that the application explicitly registers.

Best practices:
- Use JsonTypeInfo.Id.NAME with logical names.
- Explicitly register subtypes with @JsonSubTypes or NamedType.
- Keep the subtype list small and controlled.
- Reject unknown type IDs when no safe fallback exists.
- Use a dedicated unknown class for defaultImpl if payloads must be preserved.
- Limit size and depth of unknown data.
- Never call Class.forName() from JSON type IDs.
- Avoid broad default typing for untrusted client input or messages.

Do not use Id.CLASS as a shortcut letting producers supply arbitrary Java class names. Wire contracts should describe logical types, not expose internal class organization.

## 23. Checklist for Designing Enum and Subtype Contracts

Before releasing new values, verify:

- Enums have stable wire values independent of ordinals or class names.
- Unknown enums have an explicit policy: reject, UNKNOWN, or null.
- If using UNKNOWN, every downstream consumer knows how to handle it.
- New subtypes have stable logical type IDs.
- Required consumers have registered the subtype before producers emit the type ID.
- Unknown subtypes have a clear strict, defaultImpl, or problem-handler policy.
- If unknown payloads must be forwarded, type IDs and unrecognized fields are preserved.
- Unknown properties are configured independently from unknown subtypes.
- Legacy type IDs and enum aliases remain supported during migration.
- Class names from payloads are never used to instantiate arbitrary objects.
- Metrics/alerts exist for unknown enums or subtypes.
- Tests cover old data, new data, unknown values, and round-trips.
- A producer rollback plan exists if consumers fail.

Managing new enum values and subtypes is part of JSON contract versioning. Enum fallbacks must accurately reflect the semantics of an unfamiliar state; subtype fallbacks must preserve the type ID and sufficient data for forwarding or deferred handling. With stable wire names, subtype allowlists, explicit unknown policies, and consumer-first rollouts, systems can absorb new versions without misinterpreting new data as an old state with the wrong meaning.
