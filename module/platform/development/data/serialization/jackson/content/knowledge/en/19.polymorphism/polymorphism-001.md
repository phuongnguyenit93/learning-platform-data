# When a Data Contract Needs Subtype Identification

A JSON contract needs subtype identification when the same data position can contain multiple object variants, and the consumer must know which specific type each object belongs to in order to deserialize or process it correctly.

For example, a system receives multiple types of payment events: card payment, bank transfer, or digital wallet. The event types may inherit from a common `PaymentEvent` class, but each type has its own properties and processing rules. If the JSON only contains fields with no way to identify the variant, the consumer may not know whether to create a `CardPaymentEvent` or a `BankTransferEvent`.

Jackson supports polymorphic deserialization through type information. A JSON contract typically carries a discriminator such as `kind` or `eventType` to explicitly indicate the subtype. Jackson uses that value to select the appropriate Java class.

Not every object needs a discriminator. If an endpoint always receives a specific type, or if variants are separated into distinct endpoints or schemas, the subtype may already be determined from context. Only add type identification when it solves a real requirement of the contract.

## 1. Polymorphism in Java and JSON

In Java, a variable with a parent type can reference multiple subtypes:

~~~java
abstract class PaymentEvent {
    private String eventId;

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }
}

class CardPaymentEvent extends PaymentEvent {
    private String cardLastFour;

    public String getCardLastFour() {
        return cardLastFour;
    }

    public void setCardLastFour(String cardLastFour) {
        this.cardLastFour = cardLastFour;
    }
}

class BankTransferEvent extends PaymentEvent {
    private String bankReference;

    public String getBankReference() {
        return bankReference;
    }

    public void setBankReference(String bankReference) {
        this.bankReference = bankReference;
    }
}
~~~

A variable of type `PaymentEvent` can hold a `CardPaymentEvent` or `BankTransferEvent` instance:

~~~java
PaymentEvent event = new CardPaymentEvent();
~~~

When working in Java, the runtime object reveals the actual type. However, JSON has no concept of Java classes. JSON only contains objects, arrays, strings, numbers, booleans, and null.

For example:

~~~json
{
  "eventId": "evt-100",
  "cardLastFour": "4242"
}
~~~

If the declared target type is `PaymentEvent`, Jackson needs to know whether to instantiate `CardPaymentEvent`. Looking only at the fields may allow inference in some designs, but that inference is easily ambiguous when subtypes share overlapping fields or when the schema evolves.

A discriminator makes the contract explicit:

~~~json
{
  "eventType": "card-payment",
  "eventId": "evt-100",
  "cardLastFour": "4242"
}
~~~

The `eventType` value identifies the variant. The consumer does not need to guess from field names.

## 2. When Does a Contract Need Subtype Identification?

Consider a type discriminator when one or more of the following situations apply:

- A property or collection element is declared as an interface or abstract class, but the payload has multiple subtypes.
- An endpoint receives multiple event types sharing a common envelope.
- A message queue or webhook carries multiple message types through the same topic/endpoint.
- A field can hold multiple different JSON structures and the consumer must select the corresponding DTO.
- The contract needs to remain stable when adding a new subtype without changing the endpoint or envelope.
- The consumer needs to dispatch to separate handlers based on payload type.

Examples of positions that commonly need polymorphism:

| Position in Contract | Variants | Reason Identification Is Needed |
|---|---|---|
| Event payload | OrderCreated, OrderCancelled, OrderShipped | Each event has its own data and handler |
| Payment method | Card, BankTransfer, Wallet | Each method has its own fields |
| Notification content | Email, SMS, Push | Each type has a different recipient/content structure |
| Rule configuration | RangeRule, RegexRule, ThresholdRule | Each rule has its own parameters |
| Workflow action | Approve, Reject, Escalate | Each action has its own data and behavior |
| Document item | Invoice, Receipt, CreditNote | The same list contains multiple document types |

Example of an event list:

~~~json
[
  {
    "eventType": "order-created",
    "eventId": "e-1",
    "orderId": "o-10"
  },
  {
    "eventType": "order-cancelled",
    "eventId": "e-2",
    "orderId": "o-11",
    "reason": "CUSTOMER_REQUEST"
  }
]
~~~

A `List<OrderEvent>` can contain multiple subtypes. A discriminator helps Jackson instantiate each element in the list correctly.

### 2.1. When a Discriminator Is Not Needed

Polymorphic type metadata is not needed if the target type is already clear from context:

- The `/orders` endpoint only receives `CreateOrderRequest`.
- The `/customers` endpoint only receives `CustomerRequest`.
- A property always has type `Address` and has no subtypes.
- Variants have already been separated into distinct endpoints or message channels.
- The consumer only needs to handle a single fixed JSON structure.

If each endpoint already has a concrete DTO, adding a type discriminator only complicates the payload and introduces extra rules to maintain.

### 2.2. When to Use Separate DTOs Instead of Polymorphism

If two payloads share little in common and have independent behavior, two separate DTOs/endpoints can be easier to understand than a polymorphic hierarchy.

For example, `CreateEmployeeRequest` and `CreateSupplierRequest` might both have a `name` field but completely different validation and authorization rules. It is not necessary to create a `PersonRequest` with multiple subtypes just to reuse a few properties.

Polymorphism fits when subtypes genuinely belong to the same domain concept and can be processed through a shared abstraction.

## 3. A Discriminator Is Part of the Data Contract

A discriminator is a property or structure in JSON used to identify the subtype. Common names include:

- `type`
- `kind`
- `eventType`
- `messageType`
- `payloadType`
- `schemaType`

For example:

~~~json
{
  "kind": "bank-transfer",
  "eventId": "evt-200",
  "bankReference": "BNK-8891"
}
~~~

The discriminator value should be a stable logical identifier published in the schema or API documentation.

Use names like `card-payment` or `bank-transfer` instead of Java class names like `com.example.payment.CardPaymentEvent`. Class names are implementation details; changing packages or refactoring classes should not force producers to change their JSON.

A good discriminator should:

- Be unique within the hierarchy.
- Follow a clear casing convention.
- Remain stable across refactorings.
- Have documented semantics and required fields for each subtype.
- Have a policy when the consumer receives an unknown identifier.
- Have a compatibility plan when adding new subtypes.

## 4. Declaring Subtypes with @JsonTypeInfo and @JsonSubTypes

A common approach in Jackson is placing `@JsonTypeInfo` on the base class or interface, then declaring the allowed subtypes.

For example:

~~~java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType"
)
@JsonSubTypes({
    @JsonSubTypes.Type(
        value = OrderCreatedEvent.class,
        name = "order-created"
    ),
    @JsonSubTypes.Type(
        value = OrderCancelledEvent.class,
        name = "order-cancelled"
    )
})
public abstract class OrderEvent {
    public String eventId;
}
~~~

Subtypes:

~~~java
public class OrderCreatedEvent extends OrderEvent {
    public String orderId;
}

public class OrderCancelledEvent extends OrderEvent {
    public String orderId;
    public String reason;
}
~~~

JSON for the first subtype:

~~~json
{
  "eventType": "order-created",
  "eventId": "e-1",
  "orderId": "o-10"
}
~~~

JSON for the second subtype:

~~~json
{
  "eventType": "order-cancelled",
  "eventId": "e-2",
  "orderId": "o-11",
  "reason": "CUSTOMER_REQUEST"
}
~~~

Reading the JSON:

~~~java
OrderEvent event = mapper.readValue(json, OrderEvent.class);
~~~

Jackson reads `eventType`, looks up the registered subtype, and instantiates the corresponding class.

### 4.1. Role of Each Annotation

| Annotation | Role |
|---|---|
| `@JsonTypeInfo` | Enables type information handling and specifies how to locate/include the type id |
| `@JsonSubTypes` | Lists the subtypes and their corresponding logical names |
| `@JsonTypeName` | Assigns a logical name to a subtype |
| `@JsonCreator` | Specifies the constructor/factory to instantiate a subtype if needed |
| `@JsonProperty` | Sets the name or metadata for a regular property |

`@JsonSubTypes` only declares subtypes; it is typically paired with `@JsonTypeInfo` so Jackson knows to use the type id during deserialization.

### 4.2. Using @JsonTypeName on a Subtype

The subtype name can be moved into the subclass itself:

~~~java
import com.fasterxml.jackson.annotation.JsonTypeName;

@JsonTypeName("order-created")
public class OrderCreatedEvent extends OrderEvent {
    public String orderId;
}
~~~

Base class:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType"
)
@JsonSubTypes({
    @JsonSubTypes.Type(OrderCreatedEvent.class),
    @JsonSubTypes.Type(OrderCancelledEvent.class)
})
public abstract class OrderEvent {
    public String eventId;
}
~~~

`@JsonTypeName` lets the class declare its own logical name. If no explicit name is given, Jackson may use the simple class name in certain registration styles; for public contracts, declare a clear and stable identifier.

You can declare the name in `@JsonSubTypes.Type` or `@JsonTypeName`. Standardize on one place as the source of truth to prevent the two names from drifting apart.

## 5. Choosing How to Represent the Type Id with @JsonTypeInfo.As

`@JsonTypeInfo` has an `include` attribute to specify where the type id appears in JSON.

Common options:

| Include mode | JSON Structure | When Appropriate |
|---|---|---|
| `PROPERTY` | Discriminator is a property inside the object | Standard API/event envelopes |
| `EXISTING_PROPERTY` | Uses a real property of the subtype as the type id | DTO already has a `type`/`kind` field |
| `WRAPPER_OBJECT` | Type id name is the key wrapping the object | Formats requiring a wrapper object |
| `WRAPPER_ARRAY` | Type id and payload are placed in an array | Compact formats or specified protocols |
| `EXTERNAL_PROPERTY` | Type id sits alongside the payload property | A field whose subtype is determined by a sibling field |

### 5.1. PROPERTY: Discriminator Inside the Object

This is usually the most readable option:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
~~~

JSON:

~~~json
{
  "kind": "card",
  "numberLastFour": "4242"
}
~~~

Consumers can inspect the payload and immediately tell which variant the object belongs to.

With `PROPERTY`, the type id is normally used by Jackson as metadata and is not automatically bound as a regular Java property. If you need to retain the discriminator value in a subtype field, see the `visible` option later.

### 5.2. EXISTING_PROPERTY: Using an Existing Property in the DTO

If the subtype already has a `kind` property as business data, you can use `EXISTING_PROPERTY`:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.EXISTING_PROPERTY,
    property = "kind",
    visible = true
)
public abstract class Notification {
    public String kind;
}
~~~

Subtype:

~~~java
public class EmailNotification extends Notification {
    public String email;
    public String subject;
}
~~~

The object needs to provide the `kind` value matching the subtype, for example:

~~~java
EmailNotification email = new EmailNotification();
email.kind = "email";
email.email = "user@example.com";
email.subject = "Welcome";
~~~

JSON:

~~~json
{
  "kind": "email",
  "email": "user@example.com",
  "subject": "Welcome"
}
~~~

`EXISTING_PROPERTY` is useful when the discriminator is a real field of the data model and is serialized as a regular property. Ensure the field value matches the subtype; if the `kind` field can be set incorrectly, the output can become self-contradictory.

Depending on usage, `visible=true` allows the type id to continue into property binding instead of being consumed purely as metadata. If the subtype needs to keep the `kind` field, test both reading and writing.

### 5.3. WRAPPER_OBJECT

With `WRAPPER_OBJECT`, the type id becomes the property name wrapping the payload:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.WRAPPER_OBJECT
)
~~~

JSON:

~~~json
{
  "card": {
    "numberLastFour": "4242"
  }
}
~~~

The key name `card` identifies the subtype. Inside is the subtype object.

This approach fits some protocols that mandate a wrapper, but it is usually less intuitive than `PROPERTY` when shared fields like `eventId` need to sit alongside the discriminator.

### 5.4. WRAPPER_ARRAY

`WRAPPER_ARRAY` places the type id and payload inside an array:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.WRAPPER_ARRAY
)
~~~

The JSON looks like:

~~~json
[
  "card",
  {
    "numberLastFour": "4242"
  }
]
~~~

The consumer must know that the first element is the type id and the second element is the object. This is a positional structure, so the contract must be strictly followed.

### 5.5. EXTERNAL_PROPERTY

`EXTERNAL_PROPERTY` places the type id outside the payload object, typically as a sibling property:

~~~java
public class MessageEnvelope {

    public String messageId;

    @JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.EXTERNAL_PROPERTY,
        property = "payloadType"
    )
    @JsonSubTypes({
        @JsonSubTypes.Type(value = InvoicePayload.class, name = "invoice"),
        @JsonSubTypes.Type(value = RefundPayload.class, name = "refund")
    })
    public MessagePayload payload;
}
~~~

JSON:

~~~json
{
  "messageId": "m-10",
  "payloadType": "invoice",
  "payload": {
    "invoiceNumber": "INV-100",
    "amount": 250000
  }
}
~~~

`EXTERNAL_PROPERTY` fits when the discriminator is metadata of the envelope rather than part of the payload content. This mode is used in a property context; do not expect it to behave like `PROPERTY` when placed on a base class in every position.

If `payload` is missing or `payloadType` does not match, deserialization should be tested to determine the error and fallback policy.

## 6. Choosing the Type Id Mechanism with JsonTypeInfo.Id

`@JsonTypeInfo.use` determines how Jackson resolves the subtype from the type id.

| Id | Resolution Mechanism | Contract Design Assessment |
|---|---|---|
| `NAME` | Registered logical name | Usually well-suited for APIs/events |
| `CLASS` | Fully qualified Java class name | Tightly couples contract to implementation, carries security risk |
| `MINIMAL_CLASS` | Shortened class name relative to base package | Still depends on class/package names |
| `DEDUCTION` | Deduced from property set | Only suitable when subtypes have sufficiently distinct structures |
| `CUSTOM` | Application-defined resolver | Used when special mapping rules are required |

### 6.1. NAME: Logical Type Id

This is usually the best choice for public contracts:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "type"
)
~~~

JSON:

~~~json
{
  "type": "bank-transfer",
  "reference": "BNK-100"
}
~~~

The name `bank-transfer` does not expose packages or class names. The application can rename `BankTransferPayload` to `BankTransferCommand` without changing the contract as long as the logical name stays the same.

### 6.2. CLASS and MINIMAL_CLASS

`CLASS` uses the fully qualified class name, such as `com.example.payment.CardPayment`. `MINIMAL_CLASS` uses a shortened form relative to the package context.

Both approaches create a direct dependency between JSON and the Java class structure. Refactoring packages, renaming classes, or moving modules can break stored payloads or older clients.

In particular, never accept arbitrary class names from untrusted data and let Jackson instantiate types by those names. This is a sensitive deserialization boundary and can open up unintended type instantiation risks.

For APIs, webhooks, message brokers, and file uploads, prefer logical `NAME` with an explicit list of allowed subtypes.

### 6.3. DEDUCTION: Inferring Subtype from Properties

Since Jackson 2.12, `Id.DEDUCTION` can be used in some cases:

~~~java
@JsonTypeInfo(use = JsonTypeInfo.Id.DEDUCTION)
@JsonSubTypes({
    @JsonSubTypes.Type(CardPayload.class),
    @JsonSubTypes.Type(BankPayload.class)
})
public interface PaymentPayload {}
~~~

For example, `CardPayload` has field `cardLastFour`, while `BankPayload` has field `bankReference`. Jackson can deduce the subtype based on the set of property names appearing in the JSON.

This approach requires no separate discriminator, but only works when subtypes have sufficiently distinct property sets to identify them.

If two subtypes both have `amount` and `reference` fields, or a payload contains only common fields, Jackson may fail to identify a unique subtype. Unknown properties, optional fields, and schema evolution can also make deduction fragile.

`DEDUCTION` does not inspect field values like `"method": "card"` the way an explicit discriminator does; it relies on the structural signature of property names. Therefore, only use it when subtype structures are genuinely distinct and thoroughly tested.

## 7. Identifying Subtypes in List and Map

Polymorphic metadata is especially useful when collections contain multiple subtypes of the same base type.

For example:

~~~java
List<OrderEvent> events = mapper.readValue(
    json,
    new TypeReference<List<OrderEvent>>() {}
);
~~~

JSON:

~~~json
[
  {
    "eventType": "order-created",
    "eventId": "e-1",
    "orderId": "o-10"
  },
  {
    "eventType": "order-cancelled",
    "eventId": "e-2",
    "orderId": "o-11",
    "reason": "DUPLICATE"
  }
]
~~~

Jackson processes each element against the base type `OrderEvent`, reads the discriminator, and instantiates the appropriate subtype.

A `Map` can also contain polymorphic values:

~~~java
Map<String, PaymentEvent> eventsById =
    mapper.readValue(
        json,
        new TypeReference<Map<String, PaymentEvent>>() {}
    );
~~~

Each value needs the corresponding type metadata. If the collection is declared with `Object` or `Map<String, Object>`, Jackson will not necessarily know which hierarchy to apply; declare the base type explicitly in the DTO or `TypeReference`/`JavaType`.

## 8. Retaining the Discriminator in a Java Property with visible

By default, Jackson consumes the type id as metadata to select the subtype. Once selected, it is normally not bound as a regular property.

If the application needs to retain `eventType` in the object:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType",
    visible = true
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = OrderCreatedEvent.class, name = "order-created"),
    @JsonSubTypes.Type(value = OrderCancelledEvent.class, name = "order-cancelled")
})
public abstract class OrderEvent {
    public String eventType;
    public String eventId;
}
~~~

`visible=true` allows the type id to continue into subtype deserialization. The `eventType` property can then receive the value `order-created`.

Only enable `visible` when the application actually needs that field on the object. If the type id is only used to choose the subtype, leaving it at the default `false` avoids storing duplicate metadata in the Java model.

Verify that the `eventType` property cannot be mutated to a value contradicting the subtype during serialization. If a fixed getter is needed for each subtype, implement it explicitly on the subclass.

## 9. Handling Unknown Subtypes or Missing Type Ids

A polymorphic contract must define what happens when the consumer receives:

- A missing discriminator.
- A discriminator present with value `null`.
- A discriminator with an unregistered value.
- A discriminator with the wrong JSON type.
- A valid discriminator, but payload missing required subtype fields.
- A valid discriminator, but payload containing inappropriate fields.

Example of a new type id:

~~~json
{
  "eventType": "order-returned",
  "eventId": "e-9",
  "orderId": "o-20"
}
~~~

If the consumer has not registered `OrderReturnedEvent`, Jackson normally throws an error indicating the subtype/type id was not found. This strict behavior helps detect new schemas.

### 9.1. defaultImpl

`@JsonTypeInfo` has a `defaultImpl` attribute to specify a fallback class in certain cases where the type id is absent or cannot be resolved:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType",
    defaultImpl = UnknownOrderEvent.class
)
~~~

The default implementation must be capable of receiving the payload in a way Jackson can deserialize. You can use a DTO holding common fields or `JsonNode` if dynamic payloads must be preserved.

However, a fallback does not automatically preserve the raw type id in every configuration. If you need to store the exact unknown identifier, design a dedicated field or preserve the raw JSON. Also verify the behavior for missing vs. unknown discriminators according to your Jackson version and enabled features.

Do not use `defaultImpl` to turn every invalid payload into an empty object and proceed with business logic. Unknown subtypes may need to be quarantined or rejected with an error.

### 9.2. FAIL_ON_INVALID_SUBTYPE

`DeserializationFeature.FAIL_ON_INVALID_SUBTYPE` controls certain cases where a subtype cannot be resolved. Disabling this feature can yield `null` for unresolved cases instead of an error, depending on context and configuration.

Do not disable the feature globally just to ignore one new subtype. If a `null` fallback is part of the contract, reflect it clearly in the DTO/service and test that `null` does not corrupt business logic.

### 9.3. Recommended Policies by Data Type

| Data | Typically Appropriate Handling |
|---|---|
| Payment orders or transactions | Strict, reject unknown subtypes |
| Events that can be forwarded without processing | Preserve raw payload/type id or quarantine |
| Auxiliary UI metadata | Can fall back if safe |
| Workflow configuration | Strict to avoid executing wrong actions |
| Versioned events | Logical type id, schema version, and compatible rollout |

## 10. Security in Polymorphic Deserialization

Polymorphic deserialization causes Jackson to instantiate classes based on input data. Therefore, the list of allowed types is a critical part of the trust boundary.

### 10.1. Prefer Logical NAME and Subtype Allowlists

For example:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = SafeCardPayload.class, name = "card"),
    @JsonSubTypes.Type(value = SafeBankPayload.class, name = "bank")
})
public interface PaymentPayload {}
~~~

The consumer only accepts subtypes published in the hierarchy. The producer cannot arbitrarily instruct Jackson to instantiate any class simply by sending a package name.

Subtype registration should be centralized in a clear configuration module and reviewed as a contract change.

### 10.2. Avoid Broad Default Typing for Untrusted Input

Jackson has default typing to add type metadata for certain broadly declared types. Do not enable broad default typing for JSON arriving from HTTP, webhooks, message brokers, file uploads, or untrusted sources.

Configurations using `CLASS`/`MINIMAL_CLASS` or default typing can allow input data to control which Java types are instantiated. This poses a significant risk if the classpath contains types with dangerous behavior when instantiated or deserialized.

If an application genuinely needs default typing within a controlled boundary, use a `PolymorphicTypeValidator` with a narrow allowlist and understand its scope thoroughly. For typical API contracts, logical type names paired with explicitly registered subtypes are simpler and safer.

### 10.3. Do Not Use Object as an Overly Broad Base Type

If a property is declared as `Object`, many different value types can be accepted. This reduces schema control and increases the complexity of polymorphic binding.

Create a base interface/abstract class containing only variants that truly belong to the same domain. A small, purposeful hierarchy makes the allowlist easier to review and test.

## 11. Distinguishing Discriminator from Schema Version

A discriminator answers the question: which variant does the object belong to?

A schema version answers the question: which structural version does the payload follow?

Both concepts can appear together:

~~~json
{
  "eventType": "order-created",
  "schemaVersion": 2,
  "eventId": "e-100",
  "orderId": "o-20",
  "source": "mobile"
}
~~~

`eventType` selects the `OrderCreatedEvent` subtype. `schemaVersion` indicates the contract version of that event.

Avoid stuffing the version into the subtype name if both dimensions can change independently. For example, `order-created-v2` mixes event type and version. It can be used when a version genuinely creates a distinct subtype, but the convention must be clearly published.

A consumer may need both steps:

1. Select the event type from `eventType`.
2. Choose how to read or migrate data according to `schemaVersion`.

If only new fields are added while the old subtype remains compatible, creating a new subclass is not necessarily required. If structure and semantics change significantly, a versioned DTO or adapter may be needed.

## 12. When to Use a Custom Type Resolver?

Standard annotations suffice for most contracts. A custom resolver may fit when:

- Type ids are encoded with specialized rules.
- Multiple aliases map to the same subtype.
- Type ids are looked up from an internal allowlisted registry.
- Compatibility rules exist between old and new codes.
- Subtype selection depends on normalized metadata.

A custom resolver must be constrained and carefully tested. Do not use a resolver to load arbitrary classes by names sent in the payload. Map strictly through a list of allowed subtypes.

A simpler alternative is a static registry in code:

~~~java
Map<String, Class<? extends PaymentPayload>> TYPES = Map.of(
    "card", CardPayload.class,
    "bank", BankPayload.class
);
~~~

An adapter can inspect the type id in a `JsonNode` and select the class from the registry. This is useful when dispatch logic is needed before invoking databinding. However, if `@JsonTypeInfo` already satisfies the contract, do not write a custom resolver just to replace a few lines of annotations.

## 13. Designing Subtypes for a Clear Contract

A well-designed hierarchy should have:

- A base type holding shared fields and semantics.
- Subtypes holding variant-specific fields.
- A discriminator with a clear name and stable values.
- An owner for the list of allowed subtypes.
- Dedicated validation for each subtype.
- Documented rules for unknown subtypes and versioning.

For example:

~~~text
PaymentEvent
    |
    +-- CardPaymentEvent
    |      - cardLastFour
    |      - authorizationCode
    |
    +-- BankTransferEvent
    |      - bankReference
    |      - bankCode
    |
    +-- WalletPaymentEvent
           - walletProvider
           - walletTransactionId
~~~

Corresponding JSON:

~~~json
{
  "type": "card",
  "amount": 150000,
  "cardLastFour": "4242"
}
~~~

~~~json
{
  "type": "bank-transfer",
  "amount": 150000,
  "bankReference": "BNK-8891",
  "bankCode": "VCB"
}
~~~

~~~json
{
  "type": "wallet",
  "amount": 150000,
  "walletProvider": "ExamplePay",
  "walletTransactionId": "w-100"
}
~~~

Do not push subtype-specific fields up into the base class just to avoid polymorphic binding. Doing so creates many nullable fields and allows an object to carry invalid combinations of fields.

## 14. Combining Polymorphism with Validation

Jackson selects the subtype and binds fields. That alone does not prove the payload is valid for business rules.

For example:

~~~java
public class CardPaymentEvent extends PaymentEvent {
    @NotBlank
    public String cardLastFour;

    @NotBlank
    public String authorizationCode;
}
~~~

After deserialization, the application still needs to run Bean Validation or domain validation for the corresponding subtype.

Handlers can be organized by subtype:

~~~java
public void handle(PaymentEvent event) {
    switch (event) {
        case CardPaymentEvent card -> handleCard(card);
        case BankTransferEvent bank -> handleBank(bank);
        case WalletPaymentEvent wallet -> handleWallet(wallet);
    }
}
~~~

Pattern matching for `switch` depends on the Java version. For older Java versions, use `instanceof` or the visitor pattern.

The key point is that validation and business processing should receive the resolved subtype. Do not just check `event.getClass().getSimpleName()` or guess the type from an arbitrary field.

## 15. Testing a Polymorphic Contract

A test suite should verify both subtype selection and JSON shape.

Example base type:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = OrderCreatedEvent.class, name = "order-created"),
    @JsonSubTypes.Type(value = OrderCancelledEvent.class, name = "order-cancelled")
})
public abstract class OrderEvent {
    public String eventId;
}
~~~

### 15.1. Testing Deserialization of the Right Subtype

~~~java
@Test
void readsOrderCreatedSubtype() throws Exception {
    String json = """
        {
          "eventType": "order-created",
          "eventId": "e-1",
          "orderId": "o-10"
        }
        """;

    OrderEvent event = mapper.readValue(json, OrderEvent.class);

    assertInstanceOf(OrderCreatedEvent.class, event);
    assertEquals("o-10", ((OrderCreatedEvent) event).orderId);
}
~~~

### 15.2. Testing Another Subtype

~~~java
@Test
void readsOrderCancelledSubtype() throws Exception {
    String json = """
        {
          "eventType": "order-cancelled",
          "eventId": "e-2",
          "orderId": "o-11",
          "reason": "DUPLICATE"
        }
        """;

    OrderEvent event = mapper.readValue(json, OrderEvent.class);

    assertInstanceOf(OrderCancelledEvent.class, event);
}
~~~

### 15.3. Testing Serialization Preserves the Discriminator

When serializing via the base type, use a writer declaring the root type to make the context explicit:

~~~java
@Test
void writesTypeIdForBaseType() throws Exception {
    OrderCreatedEvent event = new OrderCreatedEvent();
    event.eventId = "e-1";
    event.orderId = "o-10";

    String json = mapper.writerFor(OrderEvent.class)
        .writeValueAsString(event);

    JsonNode tree = mapper.readTree(json);

    assertEquals("order-created", tree.path("eventType").asText());
}
~~~

### 15.4. Testing Unknown and Missing Discriminators

Verify:

- `eventType` has a registered value.
- `eventType` is unknown.
- `eventType` is missing.
- `eventType` is `null`.
- `eventType` has a number or object type.
- Payload is missing required fields of the subtype.
- Payload has fields with invalid types.
- Collection contains multiple subtypes.
- Serialization and deserialization round-trip.
- Old type ids remain supported when renaming classes or bumping versions.

Testing literal JSON is more important than testing only round-trip behavior. Serializer and deserializer could both change in the same way so round-trip still passes while breaking external contracts.

## 16. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Base type is abstract/interface without type metadata | Jackson does not know which subtype to instantiate | Add a discriminator or use a concrete DTO |
| Declaring only `@JsonSubTypes` | Subtype list exists, but no mechanism to select type id | Combine with `@JsonTypeInfo` or an appropriate resolver |
| Using class names as public type ids | Package/class refactoring breaks the contract | Use `Id.NAME` with stable identifiers |
| Using `DEDUCTION` when subtypes share fields | Cannot deduce or selection is unstable | Add an explicit discriminator |
| Enabling broad default typing | Input can control instantiated classes | Use subtype allowlists and logical names |
| Not specifying unknown type behavior | Consumer may crash or silently drop data | Choose strict, fallback, or raw payload handling |
| Using `defaultImpl` to swallow all errors | Invalid payloads still enter business logic | Only fall back when semantics are clear |
| Discriminator mismatches subtype field | Serialized object contradicts itself | Test type id and existing properties |
| Overly broad base type declaration | Unrelated types leak into the hierarchy | Use domain-specific interfaces/abstract classes |
| Not testing polymorphic collections | Elements may be deserialized to the wrong type | Test `List<BaseType>` and `Map` values |

## 17. Decision Flow for Subtype Identification

1. Determine whether the JSON position can hold multiple variants.
2. Determine whether the variants genuinely share the same domain abstraction.
3. If the target type is always fixed per endpoint, use a concrete DTO.
4. If one base type has multiple subtypes, decide on a discriminator.
5. Choose stable logical type ids using `JsonTypeInfo.Id.NAME` for external contracts.
6. Choose where to place the type id: `PROPERTY` is usually the clearest default; pick other modes when the schema requires them.
7. Register the subtype allowlist and define an unknown type policy.
8. Separate the discriminator from the schema version if the two concepts evolve independently.
9. Validate subtype-specific fields after binding.
10. Test known subtypes, new subtypes, missing/null/wrong-type discriminators, and polymorphic collections.
11. Verify compatibility when adding subtypes or renaming classes.
12. Do not enable broad default typing for untrusted input.

## 18. Principles to Follow

- Only use polymorphic type metadata when a JSON position genuinely holds multiple subtypes.
- Fixed endpoint target types generally do not need a discriminator.
- Use logical discriminators like `eventType` or `kind`, without coupling the contract to Java packages.
- `@JsonTypeInfo` enables type identification; `@JsonSubTypes` or a registry defines allowed subtypes.
- `PROPERTY` is the readable choice for most APIs/events.
- `EXISTING_PROPERTY` fits when the discriminator is already a DTO field.
- `EXTERNAL_PROPERTY` fits when the type id sits in the envelope outside the payload property.
- `DEDUCTION` only fits when subtypes have sufficiently distinct property sets.
- Define clear behavior for missing or unknown type ids.
- Prefer allowlists and avoid broad default typing on untrusted data.
- Separate discriminators from schema versions when they have different lifecycles.
- Test deserialization, serialization, collections, unknown subtypes, and backward compatibility.

A contract needs subtype identification when a consumer receives multiple object variants at the same position and must instantiate the right class to handle each one. An explicit discriminator lets producer and consumer agree on the payload type, while Jackson uses `@JsonTypeInfo` together with a subtype list to perform binding. Choose stable logical type ids, register only allowed subtypes, define unknown type handling, and test schema changes before release.
