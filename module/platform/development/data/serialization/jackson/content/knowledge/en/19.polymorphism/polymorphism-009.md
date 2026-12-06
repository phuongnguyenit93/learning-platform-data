# Mapping Hierarchies with Abstract Classes or Interfaces

In Java, an API often declares data types using an abstract class or interface so components can work with multiple implementations. For example, a payment system might accept `Payment`, while the actual object is `CardPayment` or `BankTransfer`. When serializing to JSON, Jackson must represent enough information so the consumer knows which subtype the object belongs to. When deserializing, Jackson must select the right concrete class to instantiate the object.

This is the **polymorphic deserialization** problem. Jackson solves it using type information and subtype registration mechanisms. For JSON contracts exchanged between systems, the standard approach is assigning a business-meaningful type ID such as `"card"` or `"bank-transfer"`, then mapping that ID to permitted classes.

## 1. Why Do Abstract Classes or Interfaces Need Type Information?

An interface cannot be instantiated directly:

```java
public interface Payment {
    BigDecimal amount();
}

public record CardPayment(
        String cardNumber,
        BigDecimal amount
) implements Payment {
}

public record BankTransfer(
        String bankCode,
        String accountNumber,
        BigDecimal amount
) implements Payment {
}
```

When the application holds a variable of type `Payment`, that variable can reference a `CardPayment` or `BankTransfer`. If the JSON only contains shared fields like `amount`, Jackson cannot know which implementation to create.

Example JSON lacking subtype information:

```json
{
  "amount": 1250.75
}
```

For target type `Payment`, this data is insufficient to choose a concrete class. Jackson needs a type discriminator or another rule to identify the subtype.

The type discriminator is typically a field like `type`:

```json
{
  "type": "card",
  "cardNumber": "****1234",
  "amount": 1250.75
}
```

Jackson reads `type`, looks up the registered subtype, and deserializes the rest into `CardPayment`.

## 2. Declaring Subtypes with @JsonTypeInfo and @JsonSubTypes

`@JsonTypeInfo` specifies how type information is represented in JSON. `@JsonSubTypes` declares which concrete classes can be selected and their corresponding type IDs.

For example:

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "type"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
})
public interface Payment {
    BigDecimal amount();
}
```

Options in the annotation:

- `use = JsonTypeInfo.Id.NAME`: uses an application-defined logical name as the type ID.
- `include = JsonTypeInfo.As.PROPERTY`: writes the type ID as a field inside the JSON object.
- `property = "type"`: name of the field containing the type ID.
- `@JsonSubTypes.Type`: associates the type ID with a concrete Java class.

Subtype records do not need to redeclare `@JsonTypeInfo`:

```java
public record CardPayment(
        String cardNumber,
        BigDecimal amount
) implements Payment {
}

public record BankTransfer(
        String bankCode,
        String accountNumber,
        BigDecimal amount
) implements Payment {
}
```

Jackson uses metadata on the base interface `Payment` to process values declared with type `Payment`.

## 3. Serializing and Deserializing Through the Base Type

When serializing, the application may hold a variable typed by the interface while the runtime object is a concrete subtype:

```java
ObjectMapper mapper = new ObjectMapper();

Payment payment = new CardPayment(
        "****1234",
        new BigDecimal("1250.75")
);

ObjectWriter paymentWriter = mapper.writerFor(Payment.class);
String json = paymentWriter.writeValueAsString(payment);
```

With the configuration above, output looks like:

```json
{
  "type": "card",
  "cardNumber": "****1234",
  "amount": 1250.75
}
```

When deserializing, instruct Jackson to read using the base type so the polymorphic mechanism is applied:

```java
Payment restored = mapper.readValue(json, Payment.class);

if (restored instanceof CardPayment card) {
    System.out.println(card.cardNumber());
}
```

Jackson reads the type ID `card`, selects `CardPayment`, and creates the corresponding instance. The receiving variable has declared type `Payment`, while the actual object is `CardPayment`.

For root values, `writerFor(Payment.class)` explicitly declares the base type the writer should serialize as. In a DTO, if a property is declared as `Payment`, Jackson also has the declared type to apply type metadata:

```java
public record PaymentRequest(String requestId, Payment payment) {
}
```

When serializing `PaymentRequest`, the `payment` property still carries type information per `Payment`'s configuration.

## 4. Mapping a Hierarchy Using an Abstract Class

Not only interfaces, abstract classes can also serve as base types:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = EmailNotification.class, name = "email"),
        @JsonSubTypes.Type(value = SmsNotification.class, name = "sms")
})
public abstract class Notification {
    private final String recipient;

    protected Notification(String recipient) {
        this.recipient = recipient;
    }

    public String getRecipient() {
        return recipient;
    }
}
```

Subtypes:

```java
public class EmailNotification extends Notification {
    private final String subject;

    @JsonCreator
    public EmailNotification(
            @JsonProperty("recipient") String recipient,
            @JsonProperty("subject") String subject
    ) {
        super(recipient);
        this.subject = subject;
    }

    public String getSubject() {
        return subject;
    }
}

public class SmsNotification extends Notification {
    private final String phoneNumber;

    @JsonCreator
    public SmsNotification(
            @JsonProperty("recipient") String recipient,
            @JsonProperty("phoneNumber") String phoneNumber
    ) {
        super(recipient);
        this.phoneNumber = phoneNumber;
    }

    public String getPhoneNumber() {
        return phoneNumber;
    }
}
```

Example JSON:

```json
{
  "kind": "email",
  "recipient": "ops@example.test",
  "subject": "Deployment complete"
}
```

When reading into `Notification.class`, Jackson picks `EmailNotification`. The constructor creator instantiates immutable classes with `final` fields; if classes use a default constructor and setters, the corresponding mutable model can be used.

## 5. Choosing Stable, Meaningful Type IDs

`JsonTypeInfo.Id.NAME` enables using logical names like `card`, `bank-transfer`, `email`, or `sms`. These names are part of the JSON contract, so they should be stable and independent of Java package/class names.

You can declare subtypes right inside `@JsonSubTypes`, or use `@JsonTypeName` on subtypes combined with subtype registration:

```java
@JsonTypeName("card")
public record CardPayment(
        String cardNumber,
        BigDecimal amount
) implements Payment {
}
```

Registering subtypes via the mapper:

```java
mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransfer.class, "bank-transfer")
);
```

Relevant import:

```java
import com.fasterxml.jackson.databind.jsontype.NamedType;
```

Pick one clear subtype management mechanism. If everything is already declared in `@JsonSubTypes`, re-registering the same subtypes elsewhere is usually unnecessary. Mapper registration fits when classes reside in separate modules/plugins or when the application wants centralized subtype configuration.

Do not use Java class or package names as public type IDs without a special reason. Class names can change during refactoring or package moves, breaking stored payloads and external consumers. Logical names decouple the JSON contract from source code structure.

## 6. Ways to Include Type Information in JSON

`JsonTypeInfo.As` determines where the type ID sits in JSON. The choice directly shapes the payload.

### 6.1. PROPERTY: Type ID Is a Field Inside the Object

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "type"
)
```

JSON:

```json
{
  "type": "card",
  "cardNumber": "****1234",
  "amount": 1250.75
}
```

This is readable and generally well-suited for REST APIs. The type ID lives in the same object as the business properties.

### 6.2. EXISTING_PROPERTY: Using an Existing Property in the Subtype

If each subtype already has a property holding its kind, you can use `As.EXISTING_PROPERTY` so Jackson uses that property as the type ID:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.EXISTING_PROPERTY,
        property = "type",
        visible = true
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardEvent.class, name = "card"),
        @JsonSubTypes.Type(value = CashEvent.class, name = "cash")
})
public interface PaymentEvent {
    String getType();
}
```

The subtype can provide the property value:

```java
public record CardEvent(
        String cardNumber,
        BigDecimal amount
) implements PaymentEvent {
    @Override
    @JsonProperty("type")
    public String getType() {
        return "card";
    }
}
```

`EXISTING_PROPERTY` fits when `type` is genuinely part of the model. `visible = true` instructs Jackson to keep the type ID in the property stream so it can bind to the subtype's property if needed. If the type ID only serves subtype selection and does not need to be assigned to the object, leave `visible` at its default `false`.

Do not configure an automatically generated type property alongside another property of the same name carrying conflicting values. Control a single source of truth for the discriminator.

### 6.3. WRAPPER_OBJECT: Subtype Sits in an Enclosing Field Name

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.WRAPPER_OBJECT
)
```

The JSON looks like:

```json
{
  "card": {
    "cardNumber": "****1234",
    "amount": 1250.75
  }
}
```

The outermost property name is the type ID. This form is compact and separates subtypes cleanly, though some consumers may find it less readable than a regular `type` field.

### 6.4. WRAPPER_ARRAY: Type ID Is the First Array Element

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.WRAPPER_ARRAY
)
```

JSON:

```json
[
  "card",
  {
    "cardNumber": "****1234",
    "amount": 1250.75
  }
]
```

This form makes the type ID explicit, yet is less intuitive than object properties for many API consumers.

### 6.5. EXTERNAL_PROPERTY: Type ID Sits Alongside the Object Property

`EXTERNAL_PROPERTY` places the type ID on the parent object, next to the property holding the polymorphic value. It is usually declared on a specific property:

```java
public class PaymentEnvelope {
    @JsonTypeInfo(
            use = JsonTypeInfo.Id.NAME,
            include = JsonTypeInfo.As.EXTERNAL_PROPERTY,
            property = "paymentType"
    )
    @JsonSubTypes({
            @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
            @JsonSubTypes.Type(value = BankTransfer.class, name = "bank-transfer")
    })
    private Payment payment;

    // Appropriate getter/setter or constructor.
}
```

JSON:

```json
{
  "paymentType": "card",
  "payment": {
    "cardNumber": "****1234",
    "amount": 1250.75
  }
}
```

The type ID sits at the same level as the `payment` field. This is useful when the schema wants to keep the subtype object clean while placing the discriminator in the envelope. `EXTERNAL_PROPERTY` depends on the parent object's property context and is not a general option for standalone root values or all nested structures.

## 7. visible: Is the Type ID Bound as a Regular Property?

With `include = As.PROPERTY`, Jackson by default uses the discriminator to choose the subtype and removes it from normal property binding. Thus, if the subtype also has a `type` field, that field may not receive the discriminator value unless `visible = true` is enabled.

For example:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "type",
        visible = true
)
```

Choose `visible = true` when the model needs to store the type ID in a property. If the type is purely metadata controlling deserialization, keeping the default `false` is simpler and avoids duplicating data in the model.

## 8. Id.NAME, Id.CLASS, and Subtype Selection Strategies

`JsonTypeInfo.Id` determines which value is used to identify the subtype.

| Strategy | Meaning | When to Consider |
|---|---|---|
| `NAME` | Registered logical name, e.g., `card` | API contracts, message events, long-lived stored data |
| `CLASS` | Fully qualified class name including package | Only in tightly controlled internal environments with a compatibility reason |
| `MINIMAL_CLASS` | Shortened class name relative to base package | Specialized internal cases; couples to package layout |
| `DEDUCTION` | Deduces subtype from the set of property names | Subtype schemas have distinct fields, explicit discriminator unwanted |
| `CUSTOM` | Application-defined resolver | Custom type ID rules needed |

For data from clients, queues, files, or external systems, `Id.NAME` is usually the easiest choice to control. The application maps only registered IDs to permitted classes.

`Id.CLASS` and `Id.MINIMAL_CLASS` put class names into the payload. If untrusted data can control which classes are instantiated, the risk of deserialization gadgets and unexpected behavior execution increases. Never enable broad default typing or accept arbitrary class names from untrusted JSON.

### 8.1. Using Id.DEDUCTION

Since Jackson 2.12, `Id.DEDUCTION` can select a subtype from a distinguishing set of property names without needing a type ID field:

```java
@JsonTypeInfo(use = JsonTypeInfo.Id.DEDUCTION)
@JsonSubTypes({
        @JsonSubTypes.Type(CardPayment.class),
        @JsonSubTypes.Type(BankTransfer.class)
})
public interface Payment {
}
```

For example, `CardPayment` has field `cardNumber`, while `BankTransfer` has `bankCode` and `accountNumber`. Jackson can use these properties to deduce the subtype.

`DEDUCTION` has limits: if subtypes lack sufficiently distinct property sets, Jackson cannot uniquely choose one subtype and throws an ambiguity error. The structure also becomes sensitive to adding/removing fields. For public APIs or message contracts requiring stability, an explicit discriminator like `type` is easier to maintain.

## 9. Centralized Subtype Registration with ObjectMapper

An application does not always want `@JsonSubTypes` on source classes. Subtypes can be registered when configuring the mapper:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransfer.class, "bank-transfer")
);
```

If the base type has `@JsonTypeInfo(use = Id.NAME, ...)`, the mapper uses the registered names to resolve subtypes. Centralized registration is useful when:

- The base interface belongs to a library the application cannot edit.
- Subtypes are supplied by modules/plugins.
- The application wants to control the allowlist in one place.
- The same base type has different allowed subtypes across deployment configurations.

Finish module/subtype registration before the mapper starts serving traffic and do not mutate shared mapper configuration per request.

## 10. Handling Unknown Type IDs

If JSON carries a type ID unknown to the mapper, Jackson normally throws `InvalidTypeIdException` (a type ID mapping error). For example:

```json
{
  "type": "crypto-wallet",
  "address": "..."
}
```

If `crypto-wallet` is not registered, Jackson cannot infer the right class. This is usually safe behavior: payloads invalid against the contract are rejected.

You can declare `defaultImpl` in `@JsonTypeInfo` to use a default class when the type ID is missing or unresolvable in configured cases:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "type",
        defaultImpl = UnknownPayment.class
)
```

`defaultImpl` must be designed carefully. If a payload with an unknown type ID still maps into a default class, the application might accidentally accept uncomprehended data or drop subtype details. For payments or permissions, rejecting unknown types is normally safer and clearer.

Do not use `defaultImpl` to mask contract errors. If forward compatibility with new subtypes is needed, explicitly define how `UnknownPayment` stores unknown data, whether business logic runs on it, and whether it can be re-serialized.

## 11. Handling Missing Type IDs

If `@JsonTypeInfo` requires a discriminator yet JSON omits that field, Jackson normally cannot select a subtype and reports an error. This is expected when an abstract/interface base has no default implementation.

Options include:

- Require senders to include the type ID per contract.
- Use `defaultImpl` if a concrete fallback is genuinely valid.
- Use `Id.DEDUCTION` if subtype schemas can be reliably distinguished by properties.
- Split endpoints or envelopes into concrete types if polymorphic payloads are not needed.

Never guess subtypes based on declaration order or an arbitrary field not defined in the contract.

## 12. Polymorphism in Collections and Nested Objects

When a collection declares its element type using a base type, each element can be a different subtype. Type information must be configured on the base type or the corresponding property.

For example:

```java
public record BatchRequest(List<Payment> payments) {
}
```

JSON:

```json
{
  "payments": [
    {
      "type": "card",
      "cardNumber": "****1234",
      "amount": 1250.75
    },
    {
      "type": "bank-transfer",
      "bankCode": "VCB",
      "accountNumber": "0012345678",
      "amount": 500.00
    }
  ]
}
```

Jackson handles each element using its own type ID and constructs a list holding the matching subtype objects:

```java
BatchRequest batch = mapper.readValue(json, BatchRequest.class);

for (Payment payment : batch.payments()) {
    switch (payment) {
        case CardPayment card -> processCard(card);
        case BankTransfer transfer -> processTransfer(transfer);
    }
}
```

Pattern matching in `switch` depends on the Java version; if your project does not support it yet, use an `instanceof` chain or the visitor pattern.

The key point: the collection's generic type must retain the `Payment` base type. If read into raw `List.class`, Jackson lacks enough element type information to apply polymorphic mapping as expected.

## 13. Polymorphism with Generic Wrappers

An API often wraps payloads in a generic envelope:

```java
public record ApiResponse<T>(
        String requestId,
        T data
) {
}
```

If `T` is `Payment`, supply the full generic type when deserializing:

```java
JavaType paymentResponseType = mapper.getTypeFactory()
        .constructParametricType(ApiResponse.class, Payment.class);

ApiResponse<Payment> response = mapper.readValue(
        json,
        paymentResponseType
);
```

Jackson knows `data` has declared type `Payment` and therefore applies the interface's type information to pick the subtype. If only `ApiResponse.class` is passed, the `Payment` generic parameter is lost and the payload may be read as a generic type such as `Map`.

## 14. Security in Polymorphic Deserialization

Polymorphic deserialization must be designed as an allowlist of instantiable types. JSON can control the type ID, so if the mapper permits arbitrary classes, untrusted input can cause the application to instantiate unexpected types.

Important principles:

1. Prefer `JsonTypeInfo.Id.NAME` with an explicitly registered subtype list.
2. Never use `Id.CLASS` or `Id.MINIMAL_CLASS` for untrusted data without strict controls.
3. Never enable broad default typing for all objects on a mapper receiving client or queue data.
4. If default typing is unavoidable for an internal system, configure `PolymorphicTypeValidator` with a narrow package/type allowlist and understand the allowed classes.
5. Never take class names from requests and invoke `Class.forName` or deserialize arbitrarily.
6. Validate type IDs, fields, and values against schema/business rules after subtype selection.
7. Limit input depth, size, and element counts appropriately for the system.

For example, type ID `card` should map only to the registered `CardPayment`. Never let a payload send `com.example.SomeUnexpectedClass` and instruct Jackson to load that class.

`Id.NAME` alone does not make all data safe. A registered subtype can still contain sensitive fields or risky logic if the model is poorly designed. Keep the allowlist narrow, use DTOs for input, and avoid directly deserializing domain objects with side effects.

## 15. Abstract Type Mapping Is Not Polymorphic Type IDs

Jackson also provides `AbstractTypeResolver` or `SimpleAbstractTypeResolver` to map an abstract type to a specific implementation. This mechanism differs from polymorphic type IDs.

Example mapping an interface always to one implementation:

```java
SimpleModule module = new SimpleModule();
module.addAbstractTypeMapping(Notifier.class, EmailNotifier.class);

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

This fits when the application has a single fixed default implementation for an abstract type. It does not distinguish multiple subtypes based on JSON content. If the same interface can receive `EmailNotifier`, `SmsNotifier`, or `PushNotifier` depending on the payload, polymorphic type information or dedicated subtype selection logic is needed.

Distinction:

| Mechanism | How Implementation Is Chosen |
|---|---|
| `@JsonTypeInfo` + subtype registration | Based on discriminator or type ID strategy in JSON |
| `SimpleAbstractTypeResolver` | Maps an abstract type to one configured concrete implementation |
| Custom deserializer | Application reads data itself and picks the class via custom rules |

Do not use one-to-one abstract type mapping when the contract actually requires multiple subtypes per record.

## 16. Using a Custom Deserializer When Subtype Selection Rules Are Specialized

In some legacy systems, the discriminator does not live in one simple field, or subtype selection depends on a combination of fields. In that case, a custom deserializer may fit.

A custom deserializer for a base type typically does:

1. Read payload into `JsonNode` or buffer tokens.
2. Extract the controlling fields.
3. Check them against an allowlist.
4. Choose a concrete class.
5. Delegate payload deserialization to an appropriate mapper/reader.

Conceptual example:

```java
JsonNode node = parser.getCodec().readTree(parser);
String kind = node.path("kind").asText();

Class<? extends Message> target = switch (kind) {
    case "created" -> CreatedMessage.class;
    case "deleted" -> DeletedMessage.class;
    default -> throw JsonMappingException.from(
            parser,
            "Unsupported message kind: " + kind
    );
};

return codec.treeToValue(node, target);
```

This snippet illustrates subtype selection logic, not a complete custom deserializer to copy verbatim. In real implementations, avoid calling back into the same base-type deserializer in a way that causes infinite recursion; use an `ObjectReader` for the subtype or appropriate delegation. Preserve parser context and handle errors cleanly.

If `@JsonTypeInfo` and `@JsonSubTypes` already satisfy the contract, prefer declarative configuration over a custom deserializer to reduce code and simplify maintenance.

## 17. Common Errors

| Symptom | Possible Cause | Remedy |
|---|---|---|
| `Cannot construct instance of abstract type` | Missing type info or no matching abstract mapping | Add a discriminator and register subtypes, or read using a concrete type |
| `InvalidTypeIdException` | Type ID missing or unregistered | Check the JSON discriminator and subtype allowlist |
| Deserializes always into an unwanted class | Using raw type, `defaultImpl`, or one-to-one abstract mapping | Check declared type and subtype selection mechanism |
| Discriminator field missing from object | `visible` defaults to `false` | Enable `visible = true` if the model needs to bind that field |
| Type ID written twice or conflicting | Both automatic type property and same-named property exist | Pick `PROPERTY` or `EXISTING_PROPERTY` and a single value source |
| `Id.DEDUCTION` reports ambiguity | Subtypes lack sufficiently distinct property sets | Add an explicit discriminator or design clearer schemas |
| Old payloads fail after refactor | Class/package names used as type IDs | Use stable logical names and a migration strategy |
| Risks when accepting external JSON | Overly broad class IDs/default typing enabled | Use `Id.NAME`, subtype allowlists, and validation |

## 18. Process for Designing a Polymorphic Hierarchy

When a property or root value has an abstract/interface type, follow this sequence:

1. Identify the base type and valid implementations.
2. Choose stable logical type IDs for each subtype.
3. Declare `@JsonTypeInfo` on the base type or matching property.
4. Register subtypes using `@JsonSubTypes`, `@JsonTypeName` paired with mapper registration, or a centralized module.
5. Choose how the discriminator appears in JSON: `PROPERTY`, `EXISTING_PROPERTY`, `EXTERNAL_PROPERTY`, or a wrapper.
6. Decide whether `visible = true` is needed to bind the discriminator into the model.
7. Deserialize using the full base type, even inside collections or generic wrappers.
8. Define behavior for missing/unknown type IDs; rejection is the safe default in many APIs.
9. Keep the subtype allowlist narrow and avoid class-name polymorphism for untrusted data.
10. Write tests for each subtype, unknown IDs, missing IDs, nested collections, and serialization/deserialization round-trips.

## 19. Example Test for Multiple Subtypes

A test can verify Jackson preserves the right subtype in both directions:

```java
@Test
void readsAndWritesPaymentSubtypes() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    Payment original = new CardPayment(
            "****1234",
            new BigDecimal("1250.75")
    );

    String json = mapper.writerFor(Payment.class)
            .writeValueAsString(original);

    assertTrue(json.contains("\"type\":\"card\""));

    Payment restored = mapper.readValue(json, Payment.class);

    assertInstanceOf(CardPayment.class, restored);
    assertEquals(original, restored);
}
```

Include additional tests for `BankTransfer`, `List<Payment>` collections, generic wrappers, unknown type IDs, and missing type IDs. If using `EXISTING_PROPERTY`, `EXTERNAL_PROPERTY`, or `DEDUCTION`, test those exact JSON shapes.

For untrusted data, test that unknown type IDs are rejected and cannot select classes outside the allowlist. If the contract needs `defaultImpl`, explicitly test that the fallback is only used in defined cases.

## 20. Key Takeaways

Jackson maps abstract classes or interfaces using polymorphic type information: JSON supplies a type ID, the mapper looks up the registered subtype, and instantiates the concrete class. `@JsonTypeInfo` defines the strategy and placement of the type ID; `@JsonSubTypes`, `@JsonTypeName`, or `ObjectMapper.registerSubtypes(...)` links IDs to implementations.

For APIs and external data, prefer `JsonTypeInfo.Id.NAME` paired with a subtype allowlist and stable discriminators. Pick an inclusion mode matching your schema, understand `visible`, handle missing/unknown type IDs explicitly, and preserve the generic base type when reading collections or wrappers. Avoid class-name polymorphism and broad default typing on untrusted data. If only one fixed implementation is needed, abstract type mapping may suffice; if multiple subtypes vary by payload, use type IDs or a controlled custom deserializer.
