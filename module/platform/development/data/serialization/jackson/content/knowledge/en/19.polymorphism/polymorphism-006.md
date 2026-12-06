# Choosing Where Type Information Is Stored in JSON

In a polymorphic model, a Java property can reference multiple subclasses. For example, an order may hold a card or cash payment method; a notification may carry an email or SMS payload. During serialization, Jackson needs a way to record the actual subclass. During deserialization, it needs enough information to select the right Java class and instantiate the corresponding object.

The information used to identify the subclass is commonly called a type id, type discriminator, or type metadata. Jackson lets you choose where this information is placed in JSON using the `include` attribute of the `JsonTypeInfo` annotation. The same set of subclasses can be represented in several JSON shapes: the type id inside the object, wrapping the object in a wrapper, sitting next to the object as an external property, or deduced from property names.

Choosing where to store the type id directly impacts the JSON contract, compatibility with other systems, handling of nested objects, and safety when reading data. This article focuses on strategies for placing type metadata and how to choose the right one.

## 1. Why Does JSON Need Type Information for Polymorphism?

Java can declare a variable with a parent class or interface while the actual object is a subclass:

~~~java
Payment payment = new CardPayment();
~~~

If only the object's properties are written, JSON might look like this:

~~~json
{
  "amount": 250000,
  "lastFourDigits": "1234"
}
~~~

The JSON above does not clearly indicate that this is a `CardPayment`. When reading into type `Payment`, Jackson cannot automatically infer a concrete subclass from the Java variable declaration alone without an appropriate subtype rule or metadata.

Type information can be written directly inside JSON:

~~~json
{
  "kind": "card",
  "amount": 250000,
  "lastFourDigits": "1234"
}
~~~

Or by wrapping the object in an outer structure:

~~~json
{
  "card": {
    "amount": 250000,
    "lastFourDigits": "1234"
  }
}
~~~

Both representations can indicate `CardPayment`, but the placement of the type id differs. This is controlled by `JsonTypeInfo.As`.

## 2. Declaring Subtypes and Logical Type Names

Before choosing the type id placement, declare the subclasses Jackson is allowed to recognize. A common approach is combining `JsonTypeInfo` with `JsonSubTypes` and `JsonTypeName`.

~~~java
public abstract class Payment {
    private long amount;

    public long getAmount() {
        return amount;
    }

    public void setAmount(long amount) {
        this.amount = amount;
    }
}
~~~

~~~java
@JsonTypeName("card")
public class CardPayment extends Payment {
    private String lastFourDigits;

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    public void setLastFourDigits(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }
}
~~~

~~~java
@JsonTypeName("cash")
public class CashPayment extends Payment {
    private String currency;

    public String getCurrency() {
        return currency;
    }

    public void setCurrency(String currency) {
        this.currency = currency;
    }
}
~~~

The names `card` and `cash` are logical type names used in the JSON contract. They do not force clients to know Java packages or class names.

Subtypes can be declared directly on the parent type:

~~~java
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
~~~

Once names are declared in `JsonSubTypes.Type`, `JsonTypeName` on the subclass may be unnecessary for that configuration. You can choose centralized or distributed declaration, as long as subtype names stay consistent.

Another approach is registering subtype names on `ObjectMapper`:

~~~java
mapper.registerSubtypes(
    new NamedType(CardPayment.class, "card"),
    new NamedType(CashPayment.class, "cash")
);
~~~

Programmatic registration is useful when subtypes come from separate modules or when you prefer not to attach annotations to domain classes. Regardless of the approach, Jackson needs a mapping table between type ids and Java classes allowed to be instantiated.

## 3. What Is JsonTypeInfo.As?

The `JsonTypeInfo` annotation has an `include` attribute that accepts a value from the `JsonTypeInfo.As` enum. This attribute determines where the type id is placed relative to the object's data.

Common strategies:

| Include mode | Type Id Location | General Shape |
|---|---|---|
| `PROPERTY` | A property inside the object | `{"kind":"card", ...}` |
| `EXISTING_PROPERTY` | A regular property already present in the object | `{"kind":"card", ...}` |
| `WRAPPER_OBJECT` | Property name of a wrapper object enclosing the payload | `{"card": {...}}` |
| `WRAPPER_ARRAY` | First element of a wrapper array | `["card", {...}]` |
| `EXTERNAL_PROPERTY` | Property sitting next to the property holding the payload | `{"payloadType":"card","payload":{...}}` |
| `DEDUCTION` | No type id written; deduced from field names | `{"lastFourDigits":"1234", ...}` |

`PROPERTY`, `EXISTING_PROPERTY`, `WRAPPER_OBJECT`, `WRAPPER_ARRAY`, and `EXTERNAL_PROPERTY` can all carry an explicit type id. `DEDUCTION` infers from structure and adds no discriminator to JSON.

Choosing an include mode does not replace choosing how the type id is generated. The `use` attribute of `JsonTypeInfo` decides where the type id value comes from, while `include` decides where it is placed.

## 4. PROPERTY: Placing the Type Id as a Property Inside the Object

`As.PROPERTY` is a common strategy. Jackson adds a property into the subtype's JSON object. The property name is specified via `property`; if omitted, Jackson uses the annotation's default name.

Declaration on the parent type:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public abstract class Payment {
    // Shared properties
}
~~~

When writing `CardPayment` via type `Payment`, the JSON takes the shape:

~~~json
{
  "kind": "card",
  "amount": 250000,
  "lastFourDigits": "1234"
}
~~~

With `CashPayment`:

~~~json
{
  "kind": "cash",
  "amount": 50000,
  "currency": "VND"
}
~~~

When reading, Jackson inspects `kind`, looks up the matching registered subtype, and maps the remaining fields into the subclass.

~~~java
Payment payment = mapper.readValue(json, Payment.class);
~~~

If `kind` is `card`, the result can be `CardPayment`; if `cash`, the result can be `CashPayment`. The caller still declares type `Payment`, yet can check the runtime type or use polymorphic logic.

`PROPERTY` generally fits REST APIs well because JSON remains a standard object, easy for humans to read, easy to query with JSONPath, and compatible with many tools.

## 5. WRAPPER_OBJECT: Using a Wrapper Object Name as the Type Id

With `As.WRAPPER_OBJECT`, Jackson creates an outer object. The wrapper property's name is the type id itself; the value of that property is the subtype's data object.

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.WRAPPER_OBJECT
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public abstract class Payment {
}
~~~

Output JSON:

~~~json
{
  "card": {
    "amount": 250000,
    "lastFourDigits": "1234"
  }
}
~~~

For cash:

~~~json
{
  "cash": {
    "amount": 50000,
    "currency": "VND"
  }
}
~~~

When reading, Jackson takes the wrapper key name as the type id and maps the inner object to the corresponding subtype:

~~~java
Payment payment = mapper.readValue(json, Payment.class);
~~~

A wrapper object differentiates the payload kind at the outer level without reserving a field inside the business object for a discriminator. It also alters the root shape: the data is no longer a direct payment object, but an object with a single named wrapper branch.

Choose this strategy when the contract wants to express each variant as a named branch, or when the payload needs to keep the subtype's own schema untouched.

## 6. WRAPPER_ARRAY: Type Id as the First Array Element

`As.WRAPPER_ARRAY` represents a subtype using a JSON array of two main elements:

1. Type id.
2. Subtype payload.

Declaration:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.WRAPPER_ARRAY
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public abstract class Payment {
}
~~~

JSON:

~~~json
[
  "card",
  {
    "amount": 250000,
    "lastFourDigits": "1234"
  }
]
~~~

Or:

~~~json
[
  "cash",
  {
    "amount": 50000,
    "currency": "VND"
  }
]
~~~

Reading data:

~~~java
Payment payment = mapper.readValue(json, Payment.class);
~~~

`WRAPPER_ARRAY` is compact and places the type id at a fixed position, but JSON readers must know the first element is not business data, rather type metadata. Some tools or simple schemas also find this contract harder to express than an object with a discriminator.

Use it when a protocol already specifies a tuple format or when wrapper-array compactness is an explicit requirement. For human-facing APIs or extensible fields, `PROPERTY` is usually easier to understand.

## 7. EXISTING_PROPERTY: Using an Existing Discriminator Property

In some models, the discriminator is already a business property of the object. For instance, each payment has a `kind` field and the subclass also needs to retain that field as part of its normal data.

`As.EXISTING_PROPERTY` tells Jackson to use a property already present in the object as the type id. Jackson does not need to insert a separate standalone type property under the `PROPERTY` mechanism; that property is written as a normal bean property.

For example:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.EXISTING_PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public abstract class Payment {
    public abstract String getKind();
}
~~~

The subclass supplies the discriminator value:

~~~java
public class CardPayment extends Payment {
    private long amount;
    private String lastFourDigits;

    @Override
    public String getKind() {
        return "card";
    }

    public long getAmount() {
        return amount;
    }

    public void setAmount(long amount) {
        this.amount = amount;
    }

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    public void setLastFourDigits(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }
}
~~~

The JSON looks like:

~~~json
{
  "kind": "card",
  "amount": 250000,
  "lastFourDigits": "1234"
}
~~~

The difference between `PROPERTY` and `EXISTING_PROPERTY` lies in who owns writing the discriminator property. With `PROPERTY`, the type serializer writes the type id. With `EXISTING_PROPERTY`, the `kind` field must be provided by the bean as a normal property; if the getter does not return the right type id or the property is not serialized, metadata may be missing or wrong.

`EXISTING_PROPERTY` is useful when the discriminator is a genuine part of the business schema, shared across systems, or needed as a normal field in the DTO.

## 8. visible: Should the Type Id Be Passed into Property Assignment?

By default, the type id is used to select the subtype and then consumed by polymorphic handling. It is not necessarily forwarded to the deserializer as a regular data property.

The `visible` attribute of `JsonTypeInfo` controls this behavior when reading:

- `visible = false` (default): the type id is used to select the subtype and is not forwarded as a regular field token to the bean deserializer.
- `visible = true`: the type id is still used to select the subtype, and is also forwarded so a matching property in the subclass can receive its value.

For example:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind",
    visible = true
)
~~~

If the subclass has a `kind` field and matching setter, it can receive the value `card` from JSON:

~~~java
public class CardPayment extends Payment {
    private String kind;

    public String getKind() {
        return kind;
    }

    public void setKind(String kind) {
        this.kind = kind;
    }
}
~~~

Only enable `visible` when the application needs to keep the discriminator as object data. Otherwise, leaving the default avoids duplicating metadata in the Java model.

`visible` does not alter where the type id appears in JSON. It only affects whether the type id continues to be forwarded to the subtype's deserializer.

## 9. EXTERNAL_PROPERTY: Placing the Type Id Alongside the Payload

`As.EXTERNAL_PROPERTY` places the type id as a sibling property next to the property holding the polymorphic object. Instead of embedding the discriminator inside the payload, the JSON has two fields at the same level:

~~~json
{
  "eventName": "payment-created",
  "payloadType": "card",
  "payload": {
    "amount": 250000,
    "lastFourDigits": "1234"
  }
}
~~~

Here `payloadType` describes the type of `payload`. This is the key difference from `PROPERTY`, where the type id resides inside the `payload` object.

It can be configured on the property:

~~~java
public class Event {
    private String eventName;

    @JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.EXTERNAL_PROPERTY,
        property = "payloadType"
    )
    @JsonSubTypes({
        @JsonSubTypes.Type(value = EmailPayload.class, name = "email"),
        @JsonSubTypes.Type(value = SmsPayload.class, name = "sms")
    })
    private NotificationPayload payload;

    public String getEventName() {
        return eventName;
    }

    public void setEventName(String eventName) {
        this.eventName = eventName;
    }

    public NotificationPayload getPayload() {
        return payload;
    }

    public void setPayload(NotificationPayload payload) {
        this.payload = payload;
    }
}
~~~

Parent type and subtypes:

~~~java
public abstract class NotificationPayload {
}

public class EmailPayload extends NotificationPayload {
    private String recipient;
    private String subject;

    // Getters and setters
}

public class SmsPayload extends NotificationPayload {
    private String phoneNumber;
    private String message;

    // Getters and setters
}
~~~

When serializing an `Event` containing an `EmailPayload`, Jackson can produce JSON like:

~~~json
{
  "eventName": "payment-created",
  "payloadType": "email",
  "payload": {
    "recipient": "mai@example.com",
    "subject": "Receipt"
  }
}
~~~

When reading, Jackson uses `payloadType` to select `EmailPayload` or `SmsPayload` for the `payload` property.

`EXTERNAL_PROPERTY` typically suits envelope or event schemas where metadata describing the payload lives at the enclosing level. It lets child objects keep their own schema without adding a discriminator inside the child object itself.

### Limitations of EXTERNAL_PROPERTY

`EXTERNAL_PROPERTY` relies on a parent property capable of holding the type id alongside the payload. Therefore, it is an option meant for property metadata inside an enclosing object. It is not a general-purpose way to place a type id outside a standalone root value, since a root has no parent object to hold a sibling property.

Do not place `EXTERNAL_PROPERTY` on a parent type expecting it to behave like `PROPERTY` in every context. Declare it on the property needing polymorphism and inspect the actual JSON shape.

For properties with `null` values, whether the type id is emitted depends on payload state and how the serializer handles nulls; do not assume both fields are always present. If the schema requires a type id even when `payload` is `null`, design an explicit representation and test it.

## 10. How Do PROPERTY and EXTERNAL_PROPERTY Differ?

Both strategies can use the exact same type id while producing two different placements:

`PROPERTY`:

~~~json
{
  "eventName": "notification",
  "payload": {
    "kind": "email",
    "recipient": "mai@example.com",
    "subject": "Hello"
  }
}
~~~

`EXTERNAL_PROPERTY`:

~~~json
{
  "eventName": "notification",
  "payloadType": "email",
  "payload": {
    "recipient": "mai@example.com",
    "subject": "Hello"
  }
}
~~~

| Criterion | PROPERTY | EXTERNAL_PROPERTY |
|---|---|---|
| Type id location | Inside the payload object | At the same level as the payload property |
| Standalone payload | Carries its own discriminator | Payload contains no discriminator |
| Usage context | Parent type or property | Primarily on a property of an enclosing bean |
| Ease of standalone processing | High, payload is self-describing | Requires both envelope or sibling metadata |
| Best suited for | APIs returning subtype objects directly | Events/envelopes with metadata outside payload |

If the payload can be stored, transmitted, or processed independently of the envelope, `PROPERTY` is usually more convenient because the object describes its own type. If type metadata belongs to the envelope and the payload must keep a purely business schema, `EXTERNAL_PROPERTY` can fit well.

## 11. DEDUCTION: Inferring Subtypes from Field Names

`JsonTypeInfo.Id.DEDUCTION` lets Jackson select a subtype by inspecting which field names appear in the object. No type id is written into the JSON.

~~~java
@JsonTypeInfo(use = JsonTypeInfo.Id.DEDUCTION)
@JsonSubTypes({
    @JsonSubTypes.Type(CardPayment.class),
    @JsonSubTypes.Type(CashPayment.class)
})
public abstract class Payment {
}
~~~

If `CardPayment` has field `lastFourDigits` and `CashPayment` has field `cashDeskCode`, the following JSON payloads can be distinguished:

~~~json
{
  "amount": 250000,
  "lastFourDigits": "1234"
}
~~~

~~~json
{
  "amount": 50000,
  "cashDeskCode": "COUNTER-2"
}
~~~

Jackson builds signatures from the property names of known subtypes. When field names are distinct enough to identify one subtype, it picks the corresponding class.

### When Does DEDUCTION Work Well?

`DEDUCTION` works well when:

- The JSON schema does not permit adding a discriminator.
- Subtypes have clearly distinct sets of field names.
- Field names have stable semantics and are well controlled.
- The application accepts subtype deduction instead of explicit declaration.

### When Does DEDUCTION Fail or Become Ambiguous?

If two subtypes share the same field names or a payload contains only common fields, Jackson may fail to identify a unique subtype.

For example:

~~~json
{
  "amount": 50000
}
~~~

If `amount` is a shared field on both `CardPayment` and `CashPayment`, this data lacks sufficient signal to pick one subclass. Jackson can report an error because it cannot deduce a unique subtype.

`DEDUCTION` relies on field names, not value types or whether fields have non-null values. Renaming fields, adding shared fields, or changing subtype schemas can break deduction. Therefore, test minimal payloads and cases containing only overlapping fields.

`DEDUCTION` is supported starting in Jackson 2.12. It is a helpful mechanism when the JSON schema cannot be modified, though an explicit type id is generally easier to manage and less ambiguous in long-lived APIs.

## 12. Choosing How Type Ids Are Generated with JsonTypeInfo.Id

Where the type id sits (`include`) and how the type id is generated (`use`) are two independent decisions.

Common `JsonTypeInfo.Id` values:

| Id mode | Where Type Id Comes From | Example |
|---|---|---|
| `NAME` | Registered logical name for the subtype | `card`, `cash` |
| `CLASS` | Fully qualified Java class name | `com.example.CardPayment` |
| `MINIMAL_CLASS` | Shortened class name relative to base package | `.CardPayment` |
| `DEDUCTION` | Deduced from field names | No type id in JSON |
| `CUSTOM` | Custom resolver | Application-defined code |
| `NONE` | No type id used | No discriminator |

For public APIs, `Id.NAME` is usually the easiest choice to control because type ids are stable and do not expose Java packages. `Id.CLASS` and `Id.MINIMAL_CLASS` tie JSON to class names and application package layout; package changes can affect the data contract.

Do not assume Java class names are safe type ids to accept from untrusted data. Reading class names from JSON introduces risks if the system allows unintended classes to be instantiated.

## 13. Using Id.NAME with JsonTypeName and JsonSubTypes

This is the recommended pattern for most polymorphic models with a pre-known list of subtypes:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public abstract class Payment {
}
~~~

The names `card` and `cash` form the contract between producer and consumer. If the `CardPayment` class moves to another package or is renamed, JSON retains type id `card` as long as the name configuration stays unchanged.

You can declare the name on the subclass:

~~~java
@JsonTypeName("card")
public class CardPayment extends Payment {
}
~~~

This name is used when Jackson needs to identify the subtype under `Id.NAME`, provided the subtype is discovered/registered in the corresponding configuration.

## 14. Registering Subtypes via ObjectMapper

In some systems, subtypes arrive from plugins or other modules and declaring all of them via annotations is inconvenient. You can register them:

~~~java
ObjectMapper mapper = new ObjectMapper();

mapper.registerSubtypes(
    new NamedType(CardPayment.class, "card"),
    new NamedType(CashPayment.class, "cash")
);
~~~

If the parent type already has `JsonTypeInfo(use = Id.NAME, ...)`, the registry provides the subtype name mapping. Registration can be grouped into a module:

~~~java
SimpleModule paymentModule = new SimpleModule();
paymentModule.registerSubtypes(
    new NamedType(CardPayment.class, "card"),
    new NamedType(CashPayment.class, "cash")
);

ObjectMapper mapper = JsonMapper.builder()
    .addModule(paymentModule)
    .build();
~~~

The subtype registration API can be invoked directly on the mapper or through a module depending on application structure and Jackson version. The key is finishing registration before the mapper is shared and used.

## 15. Using Id.CUSTOM with TypeIdResolver

If type ids must follow a proprietary code scheme, you can implement `TypeIdResolver`. For instance, an external system uses code `P01` for card and `P02` for cash instead of readable logical names.

A custom resolver provides bidirectional mapping:

- From Java class to type id during serialization.
- From type id to `JavaType` during deserialization.

Implementation skeleton:

~~~java
public class PaymentTypeIdResolver extends TypeIdResolverBase {

    @Override
    public String idFromValue(Object value) {
        if (value instanceof CardPayment) {
            return "P01";
        }
        if (value instanceof CashPayment) {
            return "P02";
        }
        throw new IllegalArgumentException(
            "Unsupported payment type: " + value.getClass()
        );
    }

    @Override
    public String idFromValueAndType(Object value, Class<?> suggestedType) {
        if (CardPayment.class.isAssignableFrom(suggestedType)) {
            return "P01";
        }
        if (CashPayment.class.isAssignableFrom(suggestedType)) {
            return "P02";
        }
        throw new IllegalArgumentException(
            "Unsupported payment class: " + suggestedType
        );
    }

    @Override
    public JavaType typeFromId(
            DatabindContext context,
            String id) throws IOException {
        return switch (id) {
            case "P01" -> context.constructType(CardPayment.class);
            case "P02" -> context.constructType(CashPayment.class);
            default -> throw new IllegalArgumentException(
                "Unknown payment type id: " + id
            );
        };
    }

    @Override
    public JsonTypeInfo.Id getMechanism() {
        return JsonTypeInfo.Id.CUSTOM;
    }
}
~~~

Attaching the resolver:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.CUSTOM,
    include = JsonTypeInfo.As.PROPERTY,
    property = "paymentCode"
)
@JsonTypeIdResolver(PaymentTypeIdResolver.class)
public abstract class Payment {
}
~~~

Example JSON:

~~~json
{
  "paymentCode": "P01",
  "amount": 250000,
  "lastFourDigits": "1234"
}
~~~

A custom resolver must handle all allowed subtypes cleanly and reject unknown type ids. Never construct classes by concatenating a package string with a client-sent class name.

Method signatures of `TypeIdResolver` and how resolvers are instantiated may vary across Jackson versions; implement the exact interface from your project's dependency version.

## 16. Type Metadata Placement at Root, Property, and Collection

Annotation placement determines the scope of polymorphism. You can declare type info on the parent type so every usage of that parent type carries metadata, or on a single property if only that spot needs polymorphism.

### On the Parent Type

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public abstract class Payment {
}
~~~

When serializing a root variable whose declared type is `Payment`, the type info can be applied:

~~~java
Payment payment = new CardPayment();
String json = mapper.writeValueAsString(payment);
~~~

### On a Property

If only one property needs polymorphism, you can place the annotation directly on the property:

~~~java
public class Order {
    @JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
    )
    @JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
    })
    private Payment payment;
}
~~~

Property-level annotations let the same Java class follow different contracts in different locations, provided the model and configuration are designed appropriately.

### Inside a Collection or Map

When the element type is a polymorphic parent type, metadata is applied to each element:

~~~java
public class PaymentBatch {
    private List<Payment> payments;
    private Map<String, Payment> byReference;
}
~~~

If `Payment` has `JsonTypeInfo`, each `Payment` value in the `List` or `Map` is serialized with its corresponding subtype's type id.

When placing `JsonTypeInfo` on a container-typed property, Jackson applies the metadata to the container's content values (collection elements or `Map` values), rather than using the type id to describe the `List` or `Map` class itself. If polymorphism is needed for the container type itself, use an appropriate model or wrapper.

## 17. Collisions Between Type Id and Property Names

With `PROPERTY`, the discriminator name can collide with a data property on the subtype. For example, the subtype already has a `kind` field while the annotation also requests `property="kind"`.

In this case, clarify who is responsible for writing that field:

- `PROPERTY` lets Jackson write the type id as metadata.
- `EXISTING_PROPERTY` lets the existing bean property supply the type id value.

Do not create two sources writing the same field name expecting Jackson to always merge them cleanly. Pick one mechanism and write tests confirming JSON contains only a single discriminator with the right value.

If you need to keep the type id value in a Java property after reading, consider `visible = true` and ensure the subtype has a property to receive that value.

## 18. defaultImpl When the Type Id Is Missing or Unrecognized

`JsonTypeInfo` has a `defaultImpl` attribute to specify a default class in certain cases where the type id is missing or cannot be resolved per configuration. For example:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind",
    defaultImpl = LegacyPayment.class
)
~~~

This can be a way to support legacy data lacking a discriminator or a backward-compatible schema that mandates a fallback class.

However, `defaultImpl` should not be used to silently turn any invalid type id into an arbitrary business class. Distinguish between:

- Type id missing because the payload comes from an older version.
- Type id unknown because a producer sent a new subtype.
- Type id invalid or forged.

If a fallback masks invalid data, integration bugs may go unnoticed and payloads can be misinterpreted. Define clear policies for each case and test them.

## 19. Do Not Use Arbitrary Class Names from JSON as a Subtype Mechanism

The `Id.CLASS` and `Id.MINIMAL_CLASS` strategies can place Java class names into JSON. When reading, Jackson must resolve the class name to a Java type. This creates tight coupling between the JSON contract and package/class layout.

A bigger risk arises when an application enables overly broad polymorphic default typing or lets type ids from untrusted data control which classes get instantiated. Unexpected classes may be selected, risking dangerous initialization logic or deserializer execution.

For JSON from clients, message brokers, or external sources:

- Prefer `Id.NAME` with an explicit list of allowed subtypes.
- Never accept arbitrary class names simply because the class is loadable.
- Never enable broad default typing for untrusted data.
- If default typing is unavoidable, configure a `PolymorphicTypeValidator` restricting allowed packages or subtypes.
- Reject unknown type ids instead of dynamically loading classes.

Example validator configuration for default typing tailored to a valid class domain:

~~~java
PolymorphicTypeValidator validator = BasicPolymorphicTypeValidator.builder()
    .allowIfSubType("com.example.payment")
    .build();

ObjectMapper mapper = JsonMapper.builder()
    .activateDefaultTyping(
        validator,
        ObjectMapper.DefaultTyping.NON_FINAL,
        JsonTypeInfo.As.PROPERTY
    )
    .build();
~~~

This snippet only illustrates restricting subtypes by package. Do not copy a broad package policy without inspecting every class in that package. For a small hierarchy, explicit `Id.NAME` registration is usually easier to govern.

## 20. Can a Type Id Be Read Without Being Written?

Some contracts only need metadata on read or have custom write rules. Jackson offers several ways to customize serializers/deserializers and type resolvers, but do not assume every include mode can be swapped back and forth without affecting the schema.

For instance, `EXISTING_PROPERTY` relies on a getter supplying the discriminator during serialization, whereas `PROPERTY` lets the type serializer emit the discriminator. If you only read external JSON without re-emitting the type id the same way, consider an intermediate DTO or a custom serializer for output.

When reading and writing follow two different contracts, verify both directions:

1. Does JSON output place the type id in the right spot?
2. Does JSON input pick the right subtype?
3. Is the type id preserved in a Java property when required?
4. Do unknown/missing type ids have clear behavior?

Do not test only one direction and assume the other behaves identically.

## 21. Backward Compatibility When Changing Type Id Placement

Changing from `PROPERTY` to `WRAPPER_OBJECT` or `EXTERNAL_PROPERTY` is a JSON schema change. Producers and consumers must align before rollout.

Old example:

~~~json
{
  "kind": "card",
  "amount": 250000
}
~~~

New schema:

~~~json
{
  "card": {
    "amount": 250000
  }
}
~~~

Consumers expecting a `kind` field will fail to read the wrapper schema unless updated. Similarly, a consumer expecting the type id inside the payload cannot automatically look for it on a sibling property unless reconfigured.

When migration is needed:

- You can version the endpoint or event schema.
- You can place an adapter at the integration boundary to convert old shapes to new ones.
- You can support both versions during a transition window via DTOs or a custom deserializer.
- Retire the old schema only after producers and consumers have upgraded.

Never change the include mode silently in a published API.

## 22. Choosing Placement Based on Contract Characteristics

| Requirement | Strategy to Consider | Reason |
|---|---|---|
| Object self-describes its subtype | `PROPERTY` | Discriminator sits right inside the payload |
| Avoid adding fields to the subtype schema | `WRAPPER_OBJECT` | Type id resides in the wrapper key |
| Protocol represents data as a tuple | `WRAPPER_ARRAY` | Type id is the first element |
| Discriminator is already a business field | `EXISTING_PROPERTY` | Reuses existing property |
| Metadata belongs to the envelope wrapping the payload | `EXTERNAL_PROPERTY` | Type id is a sibling of the payload |
| Cannot add discriminator, subtypes have distinct fields | `DEDUCTION` | Infers from property names |
| Type id uses proprietary system codes | `CUSTOM` | Resolver maps codes and subtypes |

Selection guidelines:

- If JSON needs to be readable and easy to process with common tools, `PROPERTY` is usually a sensible default.
- If the child object must preserve an independent schema, consider `EXTERNAL_PROPERTY` or a wrapper.
- If the discriminator is a business field, `EXISTING_PROPERTY` avoids two metadata writers.
- If the input schema cannot be altered, `DEDUCTION` can help, provided subtypes are distinguishable.
- If subtype names must survive package renames, use `Id.NAME` instead of class names.

## 23. Verifying JSON Shapes for Each Include Mode

Write specific assertions rather than merely checking that deserialization does not throw. Example with `PROPERTY`:

~~~java
String json = mapper.writeValueAsString(payment);
JsonNode root = mapper.readTree(json);

assertEquals("card", root.get("kind").asText());
assertTrue(root.has("amount"));
~~~

With `WRAPPER_OBJECT`:

~~~java
JsonNode root = mapper.readTree(json);

assertTrue(root.has("card"));
assertTrue(root.get("card").has("amount"));
~~~

With `WRAPPER_ARRAY`:

~~~java
JsonNode root = mapper.readTree(json);

assertTrue(root.isArray());
assertEquals("card", root.get(0).asText());
assertTrue(root.get(1).isObject());
~~~

With `EXTERNAL_PROPERTY`, check that the type id sits next to the payload:

~~~java
JsonNode root = mapper.readTree(json);

assertEquals("email", root.get("payloadType").asText());
assertTrue(root.get("payload").has("recipient"));
assertFalse(root.get("payload").has("payloadType"));
~~~

With `DEDUCTION`, verify the runtime subtype after reading:

~~~java
Payment restored = mapper.readValue(json, Payment.class);
assertInstanceOf(CardPayment.class, restored);
~~~

Adjust assertions to match your actual schema and JUnit version. The goal is confirming type metadata sits in the exact position specified by the contract, not just confirming an object was created.

## 24. Testing Unknown Subtypes and Invalid Type Ids

With `Id.NAME`, test type ids missing from the registry:

~~~json
{
  "kind": "crypto",
  "amount": 1000
}
~~~

If `crypto` is not a registered subtype, Jackson normally throws an invalid subtype error when `FAIL_ON_INVALID_SUBTYPE` is enabled. Do not turn this error into arbitrary class instantiation.

Also test JSON missing the discriminator:

~~~json
{
  "amount": 1000
}
~~~

Behavior depends on include mode, `defaultImpl`, mapper configuration, and subtype resolver. If the schema requires a type id, make missing type ids an observable error instead of guessing a subtype.

With `DEDUCTION`, test:

- Object with fields exclusive to subtype A.
- Object with fields exclusive to subtype B.
- Object with only common fields.
- Object containing unknown fields.
- Object containing overlapping fields from multiple subtypes.

Ambiguous cases must be caught and handled explicitly.

## 25. Comprehensive Example: Envelope Holding Multiple Notification Types

An event may hold payloads belonging to several subclasses:

~~~java
public abstract class NotificationPayload {
}

public class EmailPayload extends NotificationPayload {
    private String recipient;
    private String subject;

    // Getters and setters
}

public class SmsPayload extends NotificationPayload {
    private String phoneNumber;
    private String message;

    // Getters and setters
}
~~~

Placing the type id outside the payload:

~~~java
public class NotificationEvent {
    private String eventId;
    private String eventName;

    @JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.EXTERNAL_PROPERTY,
        property = "payloadType"
    )
    @JsonSubTypes({
        @JsonSubTypes.Type(value = EmailPayload.class, name = "email"),
        @JsonSubTypes.Type(value = SmsPayload.class, name = "sms")
    })
    private NotificationPayload payload;

    // Getters and setters
}
~~~

Output for email:

~~~json
{
  "eventId": "evt-100",
  "eventName": "notification-created",
  "payloadType": "email",
  "payload": {
    "recipient": "mai@example.com",
    "subject": "Welcome"
  }
}
~~~

Output for SMS:

~~~json
{
  "eventId": "evt-101",
  "eventName": "notification-created",
  "payloadType": "sms",
  "payload": {
    "phoneNumber": "+84000000000",
    "message": "Your code is 123456"
  }
}
~~~

Reading back:

~~~java
NotificationEvent event = mapper.readValue(
    json,
    NotificationEvent.class
);

NotificationPayload payload = event.getPayload();

if (payload instanceof EmailPayload email) {
    sendEmail(email.getRecipient(), email.getSubject());
} else if (payload instanceof SmsPayload sms) {
    sendSms(sms.getPhoneNumber(), sms.getMessage());
}
~~~

In this example, `payload` retains each notification type's own structure, while `payloadType` belongs to the envelope. This is why `EXTERNAL_PROPERTY` fits event wrappers well.

## 26. Same Hierarchy Example with PROPERTY

If the payload must describe its own subtype when detached from the event, place the discriminator on the parent class:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "payloadType"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = EmailPayload.class, name = "email"),
    @JsonSubTypes.Type(value = SmsPayload.class, name = "sms")
})
public abstract class NotificationPayload {
}
~~~

Then the JSON is:

~~~json
{
  "eventId": "evt-100",
  "payload": {
    "payloadType": "email",
    "recipient": "mai@example.com",
    "subject": "Welcome"
  }
}
~~~

If the payload alone is transmitted, the receiver still knows it is `EmailPayload` without needing the envelope. In return, the type id becomes part of the payload schema.

## 27. Configuring Root Types and Wrappers

For a root value with parent type `Payment`, include modes such as `PROPERTY`, `WRAPPER_OBJECT`, or `WRAPPER_ARRAY` can represent metadata alongside the root value. For example:

~~~java
Payment payment = new CardPayment();
String json = mapper.writeValueAsString(payment);
~~~

The output shape depends on annotations on the parent type and the chosen include mode. When reading, pass the parent type as the target type:

~~~java
Payment restored = mapper.readValue(json, Payment.class);
~~~

If reading the root into `Object` without appropriate metadata or polymorphic configuration, Jackson will not necessarily select the desired subtype. The target type passed in and the type metadata must align.

`EXTERNAL_PROPERTY` is a special case because it requires an enclosing property to hold the type id. For a standalone root, there is no sibling property at a parent level, so choose `PROPERTY` or a wrapper if the root must carry its own metadata.

## 28. Notes on Using Polymorphism with Map and Collection

Suppose an API returns a list of `Payment`:

~~~java
List<Payment> payments = List.of(cardPayment, cashPayment);
String json = mapper.writeValueAsString(payments);
~~~

If `Payment` has `JsonTypeInfo`, each element can carry its type id according to the include mode. With `PROPERTY`, each object in the array has a `kind` field. With `WRAPPER_OBJECT`, each element is a wrapper object. With `WRAPPER_ARRAY`, each element is an array containing type id and payload.

When reading:

~~~java
List<Payment> restored = mapper.readValue(
    json,
    new TypeReference<List<Payment>>() {}
);
~~~

The full generic type tells Jackson elements must be `Payment`; type metadata determines each element's subclass.

For `Map`:

~~~java
Map<String, Payment> byReference = mapper.readValue(
    json,
    new TypeReference<Map<String, Payment>>() {}
);
~~~

Each `Payment` value can resolve its own subtype. `Map` keys remain JSON object keys; a value's type id is not metadata for the key.

## 29. Choosing the Property Name for the Discriminator

The discriminator name should be stable, concise, and avoid colliding with business properties. Common names include `kind`, `type`, `eventType`, or `payloadType`.

For example:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "eventType"
)
~~~

When choosing a name:

- Avoid using an existing business field name unless deliberately using `EXISTING_PROPERTY`.
- Maintain consistent spelling across producers and consumers.
- Do not rename arbitrarily since it is part of the JSON schema.
- If multiple nested payloads have distinct hierarchies, pick discriminator names clear enough in context.

The type id property name does not have to match the Java interface or class name. It belongs to the JSON contract.

## 30. Handling New Subtypes in Distributed Systems

In systems with multiple producers and consumers, a producer may emit a new type id before consumers are updated. This is a schema compatibility problem.

For example, a consumer knows `card` and `cash`, while a newer producer sends `bankTransfer`. If the consumer does not recognize `bankTransfer`, default behavior is typically an error when resolving the subtype.

Options:

- Upgrade consumers to register the new subtype before producers emit the new data.
- Version the event or API so old consumers do not receive the new schema.
- Use `defaultImpl` only when a safe, business-meaningful fallback exists.
- Read the payload into `JsonNode` or a generic envelope at the boundary to preserve unknown subtype data, then process once support is added.

Never map an unknown subtype to a known subclass just to avoid errors if the two schemas have different meanings. Misinterpreting data can be more dangerous than rejecting the payload.

## 31. Common Errors

| Symptom | Cause | Remedy |
|---|---|---|
| Jackson cannot instantiate abstract parent type | Missing type info or no default subtype | Declare `JsonTypeInfo` and valid subtypes |
| Could not find subtype for type id | Name in JSON is not in registry | Align `Id.NAME`, `JsonSubTypes`, `JsonTypeName`, or registry |
| JSON has discriminator, but Java field stays unset | `visible` defaults to `false` | Enable `visible` if the type id must be kept in a property |
| Discriminator appears twice | `PROPERTY` and bean property both write the same name | Choose `EXISTING_PROPERTY` or a single writer source |
| Consumer fails to read wrapper | Both sides disagree on include mode | Synchronize `As` mode and schema |
| `EXTERNAL_PROPERTY` fails at root | No parent object exists to hold sibling type id | Use `PROPERTY` or wrapper for root |
| `DEDUCTION` fails to select subtype | Subtypes share fields or payload lacks distinguishing fields | Use explicit type id or make schemas distinct |
| Package change breaks old data | Using `Id.CLASS`/`MINIMAL_CLASS` | Use stable `Id.NAME` |
| Unknown type id triggers error | Subtype not yet registered | Version schema or add controlled subtype support |
| Deserializing untrusted data instantiates unwanted types | Class names/default typing permitted too broadly | Use `Id.NAME` allowlist and an appropriate validator |

## 32. Thoroughly Testing Type Id Placement

For every polymorphic hierarchy, verify at least:

1. Serialize each subtype and confirm the type id is in the right location.
2. Deserialize each subtype and confirm its runtime class.
3. Read JSON missing the type id.
4. Read JSON with an unknown type id.
5. Read nested subtypes inside objects.
6. Read subtypes inside `List` and `Map`.
7. Check `null` payloads.
8. Check fields sharing the discriminator name if the model has a corresponding property.
9. Test old data when changing include modes.

Round-trip verification example:

~~~java
Payment original = new CardPayment();

String json = mapper.writeValueAsString(original);
Payment restored = mapper.readValue(json, Payment.class);

assertInstanceOf(CardPayment.class, restored);
~~~

Checking the runtime class is essential; comparing raw JSON strings alone can depend on field order or formatting. For type id placement, reading the output into a `JsonNode` and asserting the structure is usually more resilient.

## 33. Practical Guidelines

- Separate the decision on type id source (`use`) from type id placement (`include`).
- Prefer `Id.NAME` with stable subtype names for external JSON contracts.
- Use `PROPERTY` when the payload should self-describe its subtype.
- Use `WRAPPER_OBJECT` or `WRAPPER_ARRAY` when the schema requires the type id outside the payload.
- Use `EXISTING_PROPERTY` when the discriminator is inherently a property of the model.
- Use `EXTERNAL_PROPERTY` when type metadata belongs to the envelope enclosing the payload.
- Only use `DEDUCTION` when subtypes have sufficiently distinct field name sets.
- Enable `visible` when you need to bind the type id into a subtype property.
- Only use `defaultImpl` when the fallback has clear business semantics.
- Never let untrusted data pick arbitrary Java classes.
- Test serialization, deserialization, unknown subtypes, and nested structures.
- Treat changing the include mode as a schema change requiring producer/consumer coordination.

Where type information is stored determines how self-describing polymorphic JSON is and whether metadata belongs to the payload or the envelope. `PROPERTY` is straightforward for self-describing objects; wrappers fit when enclosing payloads; `EXISTING_PROPERTY` leverages business discriminators; `EXTERNAL_PROPERTY` places metadata alongside payloads; `DEDUCTION` infers when a type id cannot be added. Choosing the right placement, using stable subtype names, and restricting allowed classes makes JSON contracts clearer, more compatible, and safer.
