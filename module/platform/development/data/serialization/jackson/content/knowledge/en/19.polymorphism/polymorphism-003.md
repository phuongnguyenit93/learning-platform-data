# Designing a Type Discriminator Based on Business Values

When a JSON field can hold multiple object types, Jackson needs a signal to know which Java class to instantiate. For instance, a transaction might be paid by card, bank transfer, or digital wallet; a message might be a user creation, invoice update, or order cancellation event. If only a base type like `PaymentMethod` or `DomainEvent` is declared, Jackson lacks enough information to pick the concrete subtype during deserialization.

A common approach is placing a **type discriminator** in the JSON. This field's value describes the business type, such as `"method": "bank_transfer"` or `"eventType": "user.registered"`. Jackson maps those business values to Java subtypes via its polymorphic type handling mechanism.

Good discriminator design decouples the data contract from implementation class names. A value like `bank_transfer` should stay stable even if the class is renamed from `BankTransferPayment` to another name. This article focuses on choosing discriminator field names and values, configuring `@JsonTypeInfo`, registering subtypes, handling compatibility, and controlling input data.

## 1. Why Is a Type Discriminator Needed?

Suppose a system has an abstract payment type:

```java
public abstract class PaymentMethod {
    private BigDecimal amount;

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
```

Two subtypes carry their own data:

```java
public class CardPayment extends PaymentMethod {
    private String lastFourDigits;

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    public void setLastFourDigits(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }
}

public class BankTransferPayment extends PaymentMethod {
    private String bankCode;
    private String reference;

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }

    public String getReference() {
        return reference;
    }

    public void setReference(String reference) {
        this.reference = reference;
    }
}
```

If the JSON only has data fields:

```json
{
  "amount": 125000,
  "bankCode": "VCB",
  "reference": "TX-900"
}
```

Jackson cannot always infer that this object should become a `BankTransferPayment`. Specific fields could be extension fields, omitted, or shared with another type. Guessing subtypes based on field presence easily leads to ambiguous behavior.

Adding a discriminator makes the intent explicit:

```json
{
  "method": "bank_transfer",
  "amount": 125000,
  "bankCode": "VCB",
  "reference": "TX-900"
}
```

Now, `method = "bank_transfer"` is an explicit instruction for Jackson to select `BankTransferPayment`.

A discriminator serves three roles:

1. **Variant identification:** indicates which business type the object belongs to.
2. **Subtype selection:** maps the wire value to a concrete Java class.
3. **Contract stability:** allows renaming classes or packages without forcing producers to alter JSON.

## 2. Choosing Business Values Instead of Class Names

For polymorphism, Jackson has multiple ways to encode a type id. When JSON arrives from external systems, prefer stable logical names via `JsonTypeInfo.Id.NAME`.

For example:

| Discriminator Value | Java Subtype |
|---|---|
| `card` | `CardPayment` |
| `bank_transfer` | `BankTransferPayment` |
| `digital_wallet` | `WalletPayment` |

These values describe the payment method in business terminology. They do not expose packages or class names.

Avoid values like:

```json
{
  "@class": "com.example.payment.BankTransferPayment"
}
```

Class names are implementation details. When packages change, modules split, or classes are refactored, old payloads may fail to deserialize. Furthermore, class-name type ids and default typing widen the risk surface when handling untrusted JSON.

A good discriminator should have these qualities:

- **Stable:** does not change simply due to code refactoring.
- **Business-meaningful:** integrators can understand the value without knowing Java classes.
- **Short and consistent:** follows a convention such as snake_case or dotted names.
- **Independent of display language:** avoid localized labels like `"Chuyển khoản"` or `"Bank transfer"` that might change.
- **Independent of internal database IDs:** IDs can differ across environments or deployments.
- **Governed by a versioning policy:** when a business type's meaning changes, define clear aliases or version the contract.

For example, `bank_transfer` is better than `BankTransferPayment`, `com.acme.payments.BankTransferPayment`, or `"Chuyển khoản ngân hàng"`.

## 3. Configuring a Discriminator with @JsonTypeInfo

In Jackson 2.x, the `@JsonTypeInfo` annotation belongs to package `com.fasterxml.jackson.annotation`. It describes how type metadata is stored in JSON and how Jackson resolves subtypes.

Basic example:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "method"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransferPayment.class, name = "bank_transfer"),
        @JsonSubTypes.Type(value = WalletPayment.class, name = "digital_wallet")
})
public abstract class PaymentMethod {
    // Shared properties
}
```

Key components:

- `use = JsonTypeInfo.Id.NAME`: uses logical names instead of class names.
- `include = JsonTypeInfo.As.PROPERTY`: writes the type id as a JSON property inside the object.
- `property = "method"`: discriminator field name on the wire.
- `@JsonSubTypes`: maps each business value to the corresponding Java subtype.

Input JSON:

```json
{
  "method": "bank_transfer",
  "amount": 125000,
  "bankCode": "VCB",
  "reference": "TX-900"
}
```

When deserializing into `PaymentMethod.class`, Jackson reads `method`, finds the `bank_transfer` mapping, and instantiates `BankTransferPayment`. The remaining properties are then bound according to the selected class.

### 3.1. Placing Annotations on the Base Type

Placing `@JsonTypeInfo` on an abstract class or interface lets every property declared with the base type share the same rules:

```java
public class PaymentRequest {
    private String requestId;
    private PaymentMethod payment;

    public String getRequestId() {
        return requestId;
    }

    public void setRequestId(String requestId) {
        this.requestId = requestId;
    }

    public PaymentMethod getPayment() {
        return payment;
    }

    public void setPayment(PaymentMethod payment) {
        this.payment = payment;
    }
}
```

JSON:

```json
{
  "requestId": "REQ-100",
  "payment": {
    "method": "card",
    "amount": 99000,
    "lastFourDigits": "1234"
  }
}
```

Because the declared type of the `payment` property is `PaymentMethod`, Jackson uses the metadata on the base type to select `CardPayment`.

### 3.2. Placing Annotations on a Specific Property

If only one property needs polymorphism, you can place the annotations on the property field or getter:

```java
public class WorkflowStep {
    private String name;

    @JsonTypeInfo(
            use = JsonTypeInfo.Id.NAME,
            include = JsonTypeInfo.As.PROPERTY,
            property = "action"
    )
    @JsonSubTypes({
            @JsonSubTypes.Type(value = EmailAction.class, name = "send_email"),
            @JsonSubTypes.Type(value = WebhookAction.class, name = "call_webhook")
    })
    private Action action;
}
```

This scopes the polymorphism rule to that property. When annotations are placed on the base type, other places using the base type also inherit the same policy. Choose where to declare it based on the actual contract scope.

## 4. Type Id Values Are Logical Names, Not Class Names

Subtype names can be declared directly inside `@JsonSubTypes`:

```java
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransferPayment.class, name = "bank_transfer")
})
```

The `name` value is the exact type id the producer sends in JSON. Jackson does not require the class name to match this string.

You can use `@JsonTypeName` on the subtype to declare its logical name:

```java
@JsonTypeName("bank_transfer")
public class BankTransferPayment extends PaymentMethod {
    // ...
}
```

`@JsonTypeName` is useful when you want the type name to live with the subtype class. However, the subtype still needs to be known to Jackson via `@JsonSubTypes`, programmatic registration, or an appropriate subtype discovery mechanism. Adding `@JsonTypeName` alone is not always enough for every mapper to discover the class automatically.

### 4.1. Choosing One Clear Mapping Source

You can declare the name in `@JsonSubTypes.Type(name = ...)` or use `@JsonTypeName` on the class. Avoid declaring two different sources for the same subtype without a clear reason.

An easy-to-maintain convention:

- Base type declares the discriminator property and list of allowed subtypes.
- Each subtype has one stable logical id.
- Unit tests verify that JSON output uses the right id and input maps to the right class.

### 4.2. Registering Subtypes in Code

If you do not want to list subtypes in annotations, you can register them on the mapper:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransferPayment.class, "bank_transfer"),
        new NamedType(WalletPayment.class, "digital_wallet")
);
```

This is useful when subtypes come from modules/plugins or when the variant list is configured at the composition root. Only register subtypes that the application actively supports; never take arbitrary class names from the payload to load classes.

## 5. Designing the Discriminator Field Name

The field name should accurately reflect the business domain. Common names:

| Field Name | Typically Appropriate Scope | Example Values |
|---|---|---|
| `type` | A generic structure or general message | `created`, `updated` |
| `kind` | Categorizing a group of objects | `individual`, `company` |
| `eventType` | Domain event kind | `order.shipped`, `user.registered` |
| `method` | Execution method | `card`, `bank_transfer` |
| `channel` | Communication or delivery channel | `email`, `sms`, `push` |
| `provider` | Provider when provider determines subtype structure | `provider_a`, `provider_b` |

Do not pick an overly generic field like `type` if the object already has another business property named `type`. For example, an event might have:

```json
{
  "eventType": "invoice.paid",
  "status": "completed",
  "data": {
    "paymentType": "bank_transfer"
  }
}
```

Here, `eventType` selects the subtype of the event envelope; `paymentType` describes the payment method in the payload. Each field has a distinct responsibility.

### 5.1. Using Stable Codes Instead of Display Labels

Do not use UI labels as type ids:

```json
{
  "method": "Chuyển khoản ngân hàng"
}
```

If the UI switches language to English or changes phrasing, the contract is affected. Replace it with a stable code:

```json
{
  "method": "bank_transfer"
}
```

Display labels can be looked up from an enum or localization table at the application layer.

### 5.2. Do Not Use Values That Vary Per Record

A discriminator selects the structure type, not the instance ID. For example, `"eventType": "user.registered"` is a type id; `"eventId": "evt-100"` is the identifier of a specific event. Never use an event ID, database ID, or username as a discriminator.

## 6. Using As.PROPERTY When Jackson Adds the Discriminator Automatically

`JsonTypeInfo.As.PROPERTY` is the standard choice when you want Jackson to include the type id in the JSON object as a metadata field.

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "method"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransferPayment.class, name = "bank_transfer")
})
public abstract class PaymentMethod {
}
```

When serializing a value declared with the base type, Jackson can emit:

```json
{
  "method": "card",
  "amount": 99000,
  "lastFourDigits": "1234"
}
```

The `method` field is added by Jackson as type metadata. If the subtype class also has a business property named `method`, explicitly decide whether to use that same field as the discriminator. If so, see `As.EXISTING_PROPERTY` below to avoid two sources emitting the same name.

### 6.1. visible Defaults to false

`@JsonTypeInfo` has a `visible` attribute that defaults to `false`. When `false`, the type id is used to select the subtype and stripped from the property stream before the bean deserializer processes normal fields.

This fits when the discriminator is strictly metadata:

```json
{
  "method": "card",
  "amount": 99000,
  "lastFourDigits": "1234"
}
```

The `CardPayment` class does not need a `method` field if the application only needs to know the subtype is `CardPayment`.

### 6.2. When Is visible = true Needed?

If the subtype also needs to store the discriminator value as a Java property, enable `visible = true`:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "eventType",
        visible = true
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = UserRegisteredEvent.class, name = "user.registered"),
        @JsonSubTypes.Type(value = InvoicePaidEvent.class, name = "invoice.paid")
})
public abstract class DomainEvent {
    private String eventType;

    public String getEventType() {
        return eventType;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }
}
```

With `visible = true`, Jackson both uses `eventType` to select the subtype and passes that field to the subtype's deserializer for binding as a normal property.

Only enable `visible` when the class has a matching field/setter or handling mechanism. If the subtype has no matching property, the type id field may become an unknown property or fail to be handled as expected depending on configuration.

## 7. Using As.EXISTING_PROPERTY When the Discriminator Is Already a Business Property

Many domain models already have a property such as `eventType`, `method`, or `kind`. In that case, you can use `JsonTypeInfo.As.EXISTING_PROPERTY`: Jackson uses the existing property as the type id instead of emitting a separate standalone metadata property.

For example:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.EXISTING_PROPERTY,
        property = "eventType"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = UserRegisteredEvent.class, name = "user.registered"),
        @JsonSubTypes.Type(value = InvoicePaidEvent.class, name = "invoice.paid")
})
public abstract class DomainEvent {
    @JsonProperty("eventType")
    public abstract String getEventType();
}
```

The subtype returns a fixed code:

```java
public class UserRegisteredEvent extends DomainEvent {
    private String userId;

    @Override
    public String getEventType() {
        return "user.registered";
    }

    public String getUserId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }
}
```

Serialization produces a single `eventType` field through the regular getter:

```json
{
  "eventType": "user.registered",
  "userId": "U-100"
}
```

With `EXISTING_PROPERTY`, the serializer does not generate a separate type-id property alongside the existing property. Consequently, the value returned by the getter must match the registered subtype name.

### 7.1. What Does visible Mean with EXISTING_PROPERTY?

`visible` still determines whether the type id is forwarded into property binding. By default it is `false`: Jackson uses `eventType` to select the subtype and does not forward that token as a regular property. This fits the read-only getter example above.

If the class needs to store the incoming value, you can set `visible = true` and provide a matching setter/field. In that case, validate that the received value matches the selected subtype so a `UserRegisteredEvent` object never stores `eventType = "invoice.paid"`.

### 7.2. Avoiding Two Sources for the Discriminator Value

Do not have Jackson insert the type id via `As.PROPERTY` while also having a regular getter emit a property of the same name with a different value. That easily causes conflicts or contract-violating output.

Selection rule:

- Discriminator is purely metadata managed by Jackson: use `As.PROPERTY`, usually keeping `visible = false`.
- Discriminator is already a business field and the DTO's serializer is responsible for emitting it: consider `As.EXISTING_PROPERTY`.
- Discriminator needs to be retained in a Java field on deserialization: enable `visible = true` and provide an explicit mutator.

## 8. Complete Example: Payment Methods

Define the base type with logical ids:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "method"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransferPayment.class, name = "bank_transfer"),
        @JsonSubTypes.Type(value = WalletPayment.class, name = "digital_wallet")
})
public abstract class PaymentMethod {
    private BigDecimal amount;

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
```

Subtypes:

```java
public class CardPayment extends PaymentMethod {
    private String lastFourDigits;

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    public void setLastFourDigits(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }
}

public class BankTransferPayment extends PaymentMethod {
    private String bankCode;
    private String reference;

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }

    public String getReference() {
        return reference;
    }

    public void setReference(String reference) {
        this.reference = reference;
    }
}

public class WalletPayment extends PaymentMethod {
    private String walletProvider;
    private String walletAccount;

    public String getWalletProvider() {
        return walletProvider;
    }

    public void setWalletProvider(String walletProvider) {
        this.walletProvider = walletProvider;
    }

    public String getWalletAccount() {
        return walletAccount;
    }

    public void setWalletAccount(String walletAccount) {
        this.walletAccount = walletAccount;
    }
}
```

Request containing the base type:

```java
public class PaymentRequest {
    private String requestId;
    private PaymentMethod payment;

    public String getRequestId() {
        return requestId;
    }

    public void setRequestId(String requestId) {
        this.requestId = requestId;
    }

    public PaymentMethod getPayment() {
        return payment;
    }

    public void setPayment(PaymentMethod payment) {
        this.payment = payment;
    }
}
```

Bank transfer JSON:

```json
{
  "requestId": "REQ-100",
  "payment": {
    "method": "bank_transfer",
    "amount": 125000,
    "bankCode": "VCB",
    "reference": "TX-900"
  }
}
```

Deserialize:

```java
ObjectMapper mapper = new ObjectMapper();

PaymentRequest request = mapper.readValue(json, PaymentRequest.class);

PaymentMethod payment = request.getPayment();

if (payment instanceof BankTransferPayment bankTransfer) {
    System.out.println(bankTransfer.getBankCode());
    System.out.println(bankTransfer.getReference());
}
```

Jackson reads the discriminator and creates the appropriate subtype. Business code can work against the interface/base class and only check subtypes when subtype-specific behavior is genuinely needed.

## 9. Serializing Polymorphic Objects with the Right Declared Type

When deserializing into a base type, Jackson has an explicit target type. When serializing, pay attention to the declared type seen by the serializer.

If an object is written via a property declared as `PaymentMethod`, type metadata is applied according to the base type. For a root value, if you call the mapper directly with a variable whose runtime type is `BankTransferPayment`, the serializer may see only the concrete runtime type and bypass polymorphic metadata declared on the base type.

When root output needs a discriminator, provide the declared type:

```java
PaymentMethod payment = new BankTransferPayment();

ObjectWriter writer = mapper.writerFor(PaymentMethod.class);
String json = writer.writeValueAsString(payment);
```

Or wrap the object in a DTO with a property of type `PaymentMethod`. For collections, declare the full element type:

```java
List<PaymentMethod> payments = loadPayments();

ObjectWriter writer = mapper.writerFor(
        new TypeReference<List<PaymentMethod>>() {}
);

String json = writer.writeValueAsString(payments);
```

Each element is serialized using the base type and receives its corresponding type id. When reading, also use `TypeReference<List<PaymentMethod>>` to preserve the element type.

## 10. Discriminators in Lists and Nested Objects

A list can contain multiple different subtypes:

```json
[
  {
    "method": "card",
    "amount": 99000,
    "lastFourDigits": "1234"
  },
  {
    "method": "bank_transfer",
    "amount": 125000,
    "bankCode": "VCB",
    "reference": "TX-900"
  },
  {
    "method": "digital_wallet",
    "amount": 50000,
    "walletProvider": "wallet_x",
    "walletAccount": "A-88"
  }
]
```

Deserialize:

```java
List<PaymentMethod> payments = mapper.readValue(
        json,
        new TypeReference<List<PaymentMethod>>() {}
);
```

Jackson handles each element based on that element's own type id.

With nested structures, the discriminator resides inside the corresponding polymorphic object:

```json
{
  "orderId": "ORD-1",
  "payment": {
    "method": "card",
    "amount": 99000,
    "lastFourDigits": "1234"
  }
}
```

Here, `method` selects the subtype of the `payment` property, not the subtype of `Order`.

If the discriminator needs to sit outside the property object, Jackson provides `JsonTypeInfo.As.EXTERNAL_PROPERTY`. This fits schemas structured like:

```json
{
  "actionType": "send_email",
  "action": {
    "to": "user@example.test",
    "subject": "Welcome"
  }
}
```

With `EXTERNAL_PROPERTY`, the type id is a sibling of the polymorphic property rather than inside that object. Configure the annotation on the property and test the exact discriminator position; this mode is not equivalent to `As.PROPERTY`.

## 11. Handling Unknown or Missing Type Ids

A real-world contract must define what happens when a producer sends a type id the consumer does not yet support.

For example:

```json
{
  "method": "crypto_wallet",
  "amount": 50000,
  "walletAddress": "..."
}
```

If `crypto_wallet` is not registered, Jackson normally raises an invalid subtype/type id error when deserializing into the base type. This is good behavior for strict contracts because it prevents silently creating the wrong type.

### 11.1. Keeping Strict Behavior When Data Must Match Schema

By default, `DeserializationFeature.FAIL_ON_INVALID_SUBTYPE` is typically enabled. For missing or unrecognized discriminators, the mapper rejects the input rather than guessing a class.

This is the right choice for:

- Payment orders.
- Events that must be dispatched to the right handler.
- Commands with business side effects.
- APIs where the subtype governs validation or authorization.

### 11.2. defaultImpl as a Deliberate Fallback

`@JsonTypeInfo` has a `defaultImpl` attribute to specify a fallback class when the type id is missing or unresolvable, within the limits supported by polymorphic type handling:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "eventType",
        defaultImpl = UnknownEvent.class
)
```

A fallback is only safe if the fallback class represents unknown data and the application handles it explicitly as an unknown kind. Never use a valid subtype like `UserRegisteredEvent` as the default for unrecognized type ids; doing so can cause invalid payloads to be misinterpreted as a different business action.

`defaultImpl` also does not automatically preserve the entire JSON as a raw payload. If unknown events need to be stored or forwarded, a tree model or an unknown DTO with a `JsonNode` field expresses that intent more clearly.

### 11.3. Do Not Disable Errors and Assume Data Was Processed

Disabling `FAIL_ON_INVALID_SUBTYPE` can cause unresolvable subtypes to return `null` depending on context. This is not equivalent to supporting unknown subtypes. If downstream code does not check for `null`, records may be dropped or fail later.

For extensible data, a clear pattern is reading the outer envelope with `JsonNode`, checking the discriminator against an allowlist, and converting known payloads into DTOs. Unknown type ids go into a quarantine flow, preserve the raw payload, or are handled as unknown events according to policy.

## 12. Versioning and Compatibility of Business Values

A discriminator is part of the wire contract. Once published, changing its value can prevent older consumers from reading new payloads.

Initial example:

```json
{
  "eventType": "user.created",
  "data": {}
}
```

Later, the team wants to rename it to `account.registered`. There are three design options:

1. Keep the old id if the business meaning has not changed.
2. Accept both old and new names during a transition period using an explicit alias mapping.
3. If the semantics truly changed, create a new type id and version the contract rather than reusing the old id for a different meaning.

Do not change a type id merely because a class was renamed. If `UserCreatedEvent` is refactored to `AccountRegisteredEvent` while wire semantics remain identical, you can keep `user.created` for consumer compatibility.

### 12.1. Aliases for Old Names

If you must accept multiple values for the same subtype, define aliases at the deserialization boundary using a controlled resolver or adapter. Do not assume that repeating `@JsonSubTypes.Type` for the same class always produces the desired serialization behavior: one class should have a single canonical name when written out.

A clear policy:

- Canonical id is used when serializing.
- Old alias is only used when deserializing.
- Metrics/logs track which producers still send the old alias.
- A cutoff time is set to remove the alias once migration completes.

### 12.2. Never Reuse a Discriminator for Two Subtypes

One type id must never map to two different classes within the same scope. If `"created"` means both `UserCreatedEvent` and `InvoiceCreatedEvent`, the consumer cannot choose the right subtype.

Use business namespaces like `user.created`, `invoice.created`, and `order.shipped` to avoid collisions and make logs easier to inspect.

## 13. Centralized and Modular Subtype Registration

In large applications, subtype lists can be managed at the composition root instead of placing everything in annotations:

```java
ObjectMapper mapper = JsonMapper.builder()
        .build();

mapper.registerSubtypes(
        new NamedType(UserRegisteredEvent.class, "user.registered"),
        new NamedType(InvoicePaidEvent.class, "invoice.paid"),
        new NamedType(OrderShippedEvent.class, "order.shipped")
);
```

If each business module owns its own subtypes, that module can provide a registration function or a Jackson `Module`. This avoids making the central package depend on every concrete class.

However, a controlled registry is still required. Do not scan the entire classpath and automatically register every subtype found if the application has untrusted plugins. Registration is a decision about which data types the boundary accepts.

## 14. Security: Avoid Class-Name Type Ids from Untrusted JSON

Jackson supports type id choices such as:

- `JsonTypeInfo.Id.NAME`: registered logical name.
- `JsonTypeInfo.Id.CLASS`: fully qualified class name.
- `JsonTypeInfo.Id.MINIMAL_CLASS`: shortened class name relative to package context.
- `JsonTypeInfo.Id.CUSTOM`: custom resolver.

For JSON from HTTP clients, webhooks, or external message brokers, prefer `Id.NAME` paired with a subtype allowlist. Avoid enabling broad default typing or using class-name type ids purely for convenience.

Reasons:

- Payloads should not directly control which Java classes the application instantiates.
- Class names couple payloads to packages and implementation layout.
- Classpath changes from dependencies can alter which classes can be selected.
- Unsafe polymorphic deserialization can open paths to gadget chains if configuration permits instantiating dangerous types.

If a specialized system strictly requires class-based type ids, configure a `PolymorphicTypeValidator` with a tight package/type allowlist and carefully audit the input data. For typical business contracts, logical names are easier to govern and more durable.

## 15. Distinguishing a Discriminator from a Regular Enum Property

An enum field such as:

```java
public enum PaymentMethodCode {
    CARD,
    BANK_TRANSFER,
    DIGITAL_WALLET
}
```

can describe the payment method in the domain. However, a regular enum property does not automatically cause Jackson to instantiate subtypes. For that value to select a polymorphic class, it must be tied to a type id via `@JsonTypeInfo`, subtype mapping, or a custom deserializer.

For example:

```json
{
  "method": "bank_transfer",
  "bankCode": "VCB"
}
```

If `method` is only bound to an enum field, Jackson instantiates the declared class and assigns the enum. If `method` is a discriminator, Jackson uses it to choose `BankTransferPayment`.

You can keep an enum property in the model at the same time, but you must explicitly choose `As.EXISTING_PROPERTY` and binding rules. Do not create two fields with the same name or two out-of-sync data sources.

## 16. Validation After Subtype Selection

A discriminator only selects the object type; it does not guarantee that subtype-specific fields are valid.

For example, `method = "bank_transfer"` may select `BankTransferPayment` properly, yet `bankCode` could still be missing or `reference` blank. Separate validation is required:

```java
public class BankTransferPayment extends PaymentMethod {
    @NotBlank
    private String bankCode;

    @NotBlank
    private String reference;

    // Getters/setters
}
```

With Spring or integrated Bean Validation, trigger validation at the boundary, such as `@Valid`. If processing outside a framework, invoke the validator after Jackson finishes deserializing.

Also verify invariants between the discriminator and subtype if using `visible = true` or `EXISTING_PROPERTY`. For instance, a `CardPayment` object should never carry `method = "bank_transfer"`.

## 17. Domain Event Example Using a Business-Value Discriminator

Base event:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "eventType"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = UserRegisteredEvent.class, name = "user.registered"),
        @JsonSubTypes.Type(value = InvoicePaidEvent.class, name = "invoice.paid"),
        @JsonSubTypes.Type(value = OrderShippedEvent.class, name = "order.shipped")
})
public abstract class DomainEvent {
    private String eventId;
    private Instant occurredAt;

    public String getEventId() {
        return eventId;
    }

    public void setEventId(String eventId) {
        this.eventId = eventId;
    }

    public Instant getOccurredAt() {
        return occurredAt;
    }

    public void setOccurredAt(Instant occurredAt) {
        this.occurredAt = occurredAt;
    }
}
```

A subtype:

```java
public class UserRegisteredEvent extends DomainEvent {
    private String userId;
    private String email;

    public String getUserId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

JSON:

```json
{
  "eventType": "user.registered",
  "eventId": "evt-900",
  "occurredAt": "2025-01-01T10:00:00Z",
  "userId": "U-100",
  "email": "an@example.test"
}
```

Reading the event:

```java
DomainEvent event = mapper.readValue(json, DomainEvent.class);

switch (event) {
    case UserRegisteredEvent registered ->
            handleUserRegistered(registered);
    case InvoicePaidEvent paid ->
            handleInvoicePaid(paid);
    case OrderShippedEvent shipped ->
            handleOrderShipped(shipped);
}
```

In this example, `eventType` is a business code independent of class names. Classes can be renamed or moved between packages without changing the JSON as long as the mapping stays intact.

If the application needs to read multiple events in an array:

```java
List<DomainEvent> events = mapper.readValue(
        json,
        new TypeReference<List<DomainEvent>>() {}
);
```

Each element has its own discriminator, so the list can contain multiple subtypes.

## 18. Testing the Discriminator Contract

Test both directions as well as error cases.

### 18.1. Reading the Right Subtype

```java
@Test
void shouldResolveBusinessTypeIdToBankTransferSubtype() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    PaymentMethod payment = mapper.readValue(
            """
            {
              "method": "bank_transfer",
              "amount": 125000,
              "bankCode": "VCB",
              "reference": "TX-900"
            }
            """,
            PaymentMethod.class
    );

    assertInstanceOf(BankTransferPayment.class, payment);
    BankTransferPayment bank = (BankTransferPayment) payment;
    assertEquals("VCB", bank.getBankCode());
}
```

### 18.2. Serializing the Right Logical Id

To test a root polymorphic value, write via the declared base type:

```java
@Test
void shouldWriteStableBusinessTypeId() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    PaymentMethod payment = new BankTransferPayment();

    String json = mapper.writerFor(PaymentMethod.class)
            .writeValueAsString(payment);

    JsonNode root = mapper.readTree(json);

    assertEquals("bank_transfer", root.path("method").asText());
}
```

This test assumes the object has been initialized with the necessary valid values. The key is checking the wire value `bank_transfer`, not the Java class name.

### 18.3. Rejecting Unregistered Type Ids

```java
@Test
void shouldRejectUnknownBusinessTypeId() {
    ObjectMapper mapper = new ObjectMapper();

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(
                    """
                    {
                      "method": "unknown_method",
                      "amount": 100
                    }
                    """,
                    PaymentMethod.class
            )
    );
}
```

If the contract has a fallback, write a dedicated test confirming that unknown types go into the fallback subtype properly and are not mistakenly processed as a known payment type.

### 18.4. Testing Contract Changes

Beyond basic tests, verify:

- Missing discriminator.
- Discriminator is `null` or wrong type.
- Misspelled values or wrong casing.
- Old alias values during migration.
- Known subtype missing required fields.
- Root serialization via base type and serialization inside collections.
- Old consumers reading new payloads or vice versa according to compatibility policy.

## 19. Discriminator Design Checklist

When introducing a type discriminator into a JSON contract:

1. **Choose business scope:** payment method, event type, channel, or resource kind?
2. **Name the field clearly:** avoid colliding with another `type` property in the payload.
3. **Choose stable logical ids:** `bank_transfer`, `user.registered`, `send_email`.
4. **Map ids to a subtype allowlist:** use `Id.NAME`, `@JsonSubTypes`, `@JsonTypeName`, or an explicit registry.
5. **Choose discriminator placement:** `As.PROPERTY` if Jackson adds the field; `As.EXISTING_PROPERTY` if the DTO already has the field; `As.EXTERNAL_PROPERTY` if the schema puts the id next to the object.
6. **Decide on visible:** keep the default `false` if the type id is purely metadata; enable `true` if the subtype needs to receive it as a property.
7. **Define unknown policy:** reject, fall back, or deliberately handle raw payload.
8. **Ensure canonical id:** each subtype emits one stable value when serialized; old aliases serve migration only.
9. **Never use class names from untrusted input:** avoid `Id.CLASS` and broad default typing.
10. **Test the wire contract:** verify exact discriminator values, instantiated subtypes, and missing/invalid cases.

## 20. Conclusion

A type discriminator helps Jackson choose the subtype when a property or root object has multiple variants. A durable design uses a stable business value such as `bank_transfer` or `user.registered` and maps it to a Java class via `JsonTypeInfo.Id.NAME` and a controlled list of subtypes. Consequently, the wire contract does not depend on class or package names.

`As.PROPERTY` fits when Jackson inserts the type id; `As.EXISTING_PROPERTY` fits when the discriminator is already a business property; `visible` determines whether the type id continues to be bound into the object or is only used to select the subtype. Define clear policies for missing/unknown type ids, keep canonical ids stable across refactorings, and test both serialization and deserialization. For external JSON, a logical name allowlist is safer and easier to maintain than class-name type ids.

## References

- [Jackson Annotations — JsonTypeInfo API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonTypeInfo.html)
- [Jackson Annotations — JsonSubTypes API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonSubTypes.html)
- [Jackson Annotations — JsonTypeName API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonTypeName.html)
- [Jackson Databind — Polymorphic Deserialization](https://github.com/FasterXML/jackson-docs/wiki/JacksonPolymorphicDeserialization)
- [Jackson Databind — PolymorphicTypeValidator API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/jsontype/PolymorphicTypeValidator.html)
