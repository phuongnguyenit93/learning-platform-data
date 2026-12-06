# Configuring JsonTypeInfo and Registering Subtypes

In an object-oriented model, a property can be declared with a parent class or interface while the actual object belongs to one of several subtypes. For example, an order might hold a payment method that is a bank card, bank transfer, or digital wallet. When serializing to JSON, Jackson must write enough information for the reader to know which subtype the object belongs to. When deserializing, Jackson must use that information to instantiate the right Java class.

Jackson solves this with **polymorphic type handling**. The `@JsonTypeInfo` annotation specifies how type information is written to or read from JSON. Subtypes can be declared using `@JsonSubTypes`, `@JsonTypeName`, or registered directly with `ObjectMapper` via `NamedType`.

The key is that both sides agree on the discriminator (type-identifying field) and the list of allowed subtypes. For data from external APIs, use stable logical names such as `card` or `bank-transfer`, rather than depending on Java class names.

## 1. Why Is Type Information Needed During Deserialization?

Suppose the application has a parent type `PaymentMethod` and two subtypes:

```java
public abstract class PaymentMethod {
    private String accountHolder;

    public String getAccountHolder() {
        return accountHolder;
    }

    public void setAccountHolder(String accountHolder) {
        this.accountHolder = accountHolder;
    }
}
```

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
```

```java
public class BankTransfer extends PaymentMethod {
    private String bankCode;

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }
}
```

A property declared with type `PaymentMethod` does not tell Jackson whether to instantiate `CardPayment` or `BankTransfer`:

```java
public class Order {
    private PaymentMethod paymentMethod;

    public PaymentMethod getPaymentMethod() {
        return paymentMethod;
    }

    public void setPaymentMethod(PaymentMethod paymentMethod) {
        this.paymentMethod = paymentMethod;
    }
}
```

If the JSON only contains:

```json
{
  "paymentMethod": {
    "accountHolder": "An",
    "lastFourDigits": "1234"
  }
}
```

Jackson sees the target type is `PaymentMethod`. Because it is an abstract type, Jackson cannot reliably infer the subtype solely from the field name `lastFourDigits`. Explicit type information is required, for example:

```json
{
  "paymentMethod": {
    "kind": "card",
    "accountHolder": "An",
    "lastFourDigits": "1234"
  }
}
```

Here `kind` is the **type id** or **discriminator**. The value `card` tells Jackson to instantiate `CardPayment`.

## 2. Configuring @JsonTypeInfo with Id.NAME

`@JsonTypeInfo` defines how type metadata is handled. A typical configuration for APIs is:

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
public abstract class PaymentMethod {
    // Shared properties...
}
```

In this configuration:

- `use = JsonTypeInfo.Id.NAME`: uses logical names to identify subtypes.
- `include = JsonTypeInfo.As.PROPERTY`: writes the type id as a property in the JSON object.
- `property = "kind"`: name of the property holding the type id.
- `@JsonSubTypes`: lists the allowed subclasses alongside their corresponding type id names.

When serializing a `CardPayment` via the declared type `PaymentMethod`, the JSON looks like:

```json
{
  "kind": "card",
  "accountHolder": "An",
  "lastFourDigits": "1234"
}
```

When deserializing JSON into `PaymentMethod.class`, Jackson reads `kind`, finds the subtype registered with name `card`, and instantiates `CardPayment`.

The name `card` is part of the data contract. You can rename the Java class or move packages without changing the JSON, as long as the type id mapping for `card` points to the corresponding subtype.

## 3. Roles of @JsonSubTypes and @JsonTypeName

`@JsonTypeInfo` specifies the polymorphism mechanism, while `@JsonSubTypes` supplies the list of subtypes and their identifying names.

You can set subtype names directly inside `@JsonSubTypes.Type` as in the previous example. Another option is putting the name on each subtype using `@JsonTypeName`:

```java
import com.fasterxml.jackson.annotation.JsonTypeName;

@JsonTypeName("card")
public class CardPayment extends PaymentMethod {
    // Card-specific properties...
}
```

```java
@JsonTypeName("bank-transfer")
public class BankTransfer extends PaymentMethod {
    // Bank transfer-specific properties...
}
```

Then the base type can declare the list of subclasses:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
@JsonSubTypes({
        @JsonSubTypes.Type(CardPayment.class),
        @JsonSubTypes.Type(BankTransfer.class)
})
public abstract class PaymentMethod {
}
```

`@JsonTypeName` supplies a default logical name for the subtype. If you want the contract to be explicit and readable in one place, you can declare the names right in `@JsonSubTypes.Type`. There is no need to duplicate both naming styles once a project picks a consistent convention.

## 4. Registering Subtypes with ObjectMapper and NamedType

It is not always possible to modify the source code of the base class or subtypes to add annotations. For example, classes from third-party libraries, plugin modules, or domain models that must remain decoupled from Jackson.

In that case, subtypes can be registered programmatically:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.NamedType;

ObjectMapper mapper = new ObjectMapper();

mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransfer.class, "bank-transfer")
);
```

The base type still needs `@JsonTypeInfo` or an equivalent configuration so Jackson knows to use type metadata:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
public abstract class PaymentMethod {
}
```

`NamedType` associates a class with a type id. When the mapper handles `PaymentMethod`, the registered names help Jackson locate the right subtype.

Register subtypes during mapper initialization before the mapper is shared across requests. Avoid mutating the subtype set of a shared mapper while the application is running.

### 4.1. Comparing Subtype Declaration Approaches

| Approach | Where Mapping Lives | Best Suited When |
| --- | --- | --- |
| `@JsonSubTypes.Type(value = ..., name = ...)` | On the base type | You can edit the base class and want the subtype list visible right on the model |
| `@JsonTypeName("...")` | On the subtype | You want each subtype to declare its own logical name |
| `mapper.registerSubtypes(new NamedType(...))` | Mapper configuration | You cannot edit the classes or want centralized subtype management |
| `mapper.registerSubtypes(Subtype.class)` | Mapper configuration | Default naming rules from metadata/class are acceptable; consider explicit stable names for APIs |

These approaches can work together in the Jackson ecosystem, but choose one clear mapping source to avoid ambiguous or duplicate type id names.

## 5. Reading and Writing a Parent-Typed Property

When `@JsonTypeInfo` is placed on a base class or interface, every location using that type can apply the corresponding polymorphic handling.

For example:

```java
ObjectMapper mapper = new ObjectMapper();

PaymentMethod payment = new CardPayment();
payment.setAccountHolder("An");
((CardPayment) payment).setLastFourDigits("1234");

String json = mapper.writeValueAsString(payment);

PaymentMethod restored = mapper.readValue(json, PaymentMethod.class);
System.out.println(restored.getClass().getSimpleName()); // CardPayment
```

This snippet assumes the mapper already has subtype metadata via annotations or programmatic registration. In real applications, avoid casting if you can design an appropriate API on the subtype or polymorphic methods.

When serializing, Jackson uses the object's runtime class to determine the subtype and write the type id. When deserializing into the base type, Jackson reads the type id to pick the concrete class. If the JSON lacks a type id or the type id is not in the list, Jackson normally throws an `InvalidTypeIdException` unless an appropriate fallback is configured.

## 6. Places Subtypes Can Appear: Properties, Lists, and Maps

Polymorphic type metadata is not limited to root objects. It is also useful for nested properties and collections declared with a base type.

For example, an order with a list of multiple payment methods:

```java
public class PaymentBatch {
    private List<PaymentMethod> methods;

    public List<PaymentMethod> getMethods() {
        return methods;
    }

    public void setMethods(List<PaymentMethod> methods) {
        this.methods = methods;
    }
}
```

JSON:

```json
{
  "methods": [
    {
      "kind": "card",
      "accountHolder": "An",
      "lastFourDigits": "1234"
    },
    {
      "kind": "bank-transfer",
      "accountHolder": "Binh",
      "bankCode": "VCB"
    }
  ]
}
```

When reading `PaymentBatch.class`, Jackson handles each element of `List<PaymentMethod>` based on its type id and instantiates `CardPayment` or `BankTransfer` accordingly.

Similarly, `Map<String, PaymentMethod>` can hold multiple different subtypes:

```java
Map<String, PaymentMethod> methods = mapper.readValue(
        json,
        new TypeReference<Map<String, PaymentMethod>>() {}
);
```

The condition is that the full target generic type is provided and each object value carries the type metadata required by the base type.

## 7. Choosing How Type Ids Are Included in JSON via include

The `include` attribute of `@JsonTypeInfo` determines the position and shape of type metadata. Common options:

| Value | Conceptual JSON Shape | When Appropriate |
| --- | --- | --- |
| `As.PROPERTY` | `{"kind":"card","lastFourDigits":"1234"}` | Discriminator is a sibling property alongside object data; common for APIs |
| `As.EXISTING_PROPERTY` | `{"kind":"card","lastFourDigits":"1234"}` | Discriminator is already a real property on the model and serialized normally |
| `As.WRAPPER_OBJECT` | `{"card":{"lastFourDigits":"1234"}}` | Subtype name wraps the data object |
| `As.WRAPPER_ARRAY` | `["card",{"lastFourDigits":"1234"}]` | Type id and object are placed in a two-element array |
| `As.EXTERNAL_PROPERTY` | `{"paymentKind":"card","payment":{"lastFourDigits":"1234"}}` | Type id sits beside the property holding the typed object; typically used at property level |

### 7.1. PROPERTY

This is the most common choice:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
```

Jackson adds the type id into the JSON object. Readers see an explicit discriminator alongside the remaining data fields.

### 7.2. EXISTING_PROPERTY

Choose `EXISTING_PROPERTY` when the subtype model already has a real discriminator property, e.g., `kind` is a field/getter on the class. The type serializer uses the existing property instead of emitting a separate type-id property.

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.EXISTING_PROPERTY,
        property = "kind"
)
```

In this case, ensure the `kind` property is serialized and has the appropriate value. If the property does not appear in the output, readers may not be able to identify the subtype.

### 7.3. WRAPPER_OBJECT and WRAPPER_ARRAY

With `WRAPPER_OBJECT`, the type id becomes the wrapping property name:

```json
{
  "card": {
    "accountHolder": "An",
    "lastFourDigits": "1234"
  }
}
```

With `WRAPPER_ARRAY`, the type id and payload are placed as two elements:

```json
[
  "card",
  {
    "accountHolder": "An",
    "lastFourDigits": "1234"
  }
]
```

Both styles highlight the type id in the outer structure, though they can be less convenient if an API already uses an object schema with a discriminator property.

### 7.4. EXTERNAL_PROPERTY

`EXTERNAL_PROPERTY` places the type id outside the classified object, typically as a sibling property of the property holding the object:

```java
public class Order {
    private String id;

    @JsonTypeInfo(
            use = JsonTypeInfo.Id.NAME,
            include = JsonTypeInfo.As.EXTERNAL_PROPERTY,
            property = "paymentKind"
    )
    private PaymentMethod payment;
}
```

The JSON can look like:

```json
{
  "id": "ORD-1001",
  "paymentKind": "card",
  "payment": {
    "accountHolder": "An",
    "lastFourDigits": "1234"
  }
}
```

`EXTERNAL_PROPERTY` is typically configured on a specific property because the type id sits alongside that property in the parent object. Do not assume it carries the same meaning when placed on an entire class; verify the annotation placement and the required JSON contract.

## 8. visible: Should the Discriminator Be Bound as a Java Property?

By default, when Jackson uses a property like `kind` as a type id, the type id is consumed for subtype selection and is not necessarily assigned to a regular Java property on the subtype.

If the subtype also has a `kind` field and the application wants that field to receive the discriminator value, you can enable `visible = true`:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind",
        visible = true
)
```

When `visible = true`, the type id is forwarded into deserialization as a regular property after being used to select the subtype. The subtype needs a corresponding property/accessor or handling mechanism if it wants to store that value.

If `kind` only helps Jackson pick the subtype and does not need to appear in the domain object, keeping the default `visible = false` is usually simpler.

## 9. Handling Missing or Unknown Type Ids

With `Id.NAME`, Jackson must find the type id name in the list of known subtypes. Two common errors:

- JSON lacks the `kind` discriminator while the base type requires type metadata.
- JSON has `kind`, but its value is unregistered, e.g., `"kind": "crypto-wallet"` when the mapper only knows `card` and `bank-transfer`.

Normally, Jackson throws `InvalidTypeIdException` or a corresponding subtype error. This is helpful behavior because an unrecognized payload is not silently mapped to the wrong type.

### 9.1. defaultImpl

`@JsonTypeInfo` has a `defaultImpl` attribute to specify a fallback class when the type id is missing or cannot be resolved per configuration. For example:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind",
        defaultImpl = UnknownPayment.class
)
```

`UnknownPayment` must be a concrete type compatible with the base type that Jackson can instantiate from the payload. A fallback can be useful when the contract requires accepting an unclassified data form, but it can also mask typos or invalid type ids sent by clients.

Do not set an arbitrary default subtype just so every payload deserializes successfully. If subtypes have different business rules, turning an invalid type id into a default class can lead to misprocessing data.

## 10. Id.NAME, Id.CLASS, and Safe Choices

`JsonTypeInfo.Id` determines how the type id is represented:

| Id | Identifying Data | Remarks |
| --- | --- | --- |
| `NAME` | Logical name registered by the application, e.g. `card` | Usually best suited for APIs and message contracts |
| `CLASS` | Fully qualified Java class name, including package | Couples JSON to package/class layout; requires extreme caution with untrusted input |
| `MINIMAL_CLASS` | Shortened class name relative to base package | Still depends on class names and package structure |
| `DEDUCTION` | Infers subtype from set of present properties | Uses no explicit discriminator; can be ambiguous when subtypes share fields |

For public APIs or data from external systems, `Id.NAME` is usually the easiest choice to control. The application registers only valid subtypes and maps them to stable logical names.

Do not use `Id.CLASS` or enable broad default typing for untrusted data just to avoid declaring subtypes. Class-name-based type metadata can expose implementation details, introduce coupling to packages, and expand the risk surface during deserialization. If broader polymorphic mechanisms are required, configure strict validators/allowlists per Jackson version and permit only the types genuinely needed.

## 11. Centralized Subtype Registration Across Multiple Modules

In applications with plugins or multiple business modules, each module can register its subtypes on a central mapper:

```java
public final class JacksonConfiguration {
    public static ObjectMapper createMapper() {
        ObjectMapper mapper = new ObjectMapper();

        mapper.registerSubtypes(
                new NamedType(CardPayment.class, "card"),
                new NamedType(BankTransfer.class, "bank-transfer")
        );

        return mapper;
    }
}
```

In large systems, group registration into a clear bootstrap step. It can be split by module, provided that:

- Type ids are unique within the relevant base type scope.
- Subtypes genuinely extend or implement the base type in use.
- All readable subtypes are registered before the mapper serves requests.
- Arbitrary classes are never accepted from client-sent names.
- Service versions maintain compatible type id mappings per contract.

If multiple modules register the same type id for different classes, configuration can become unpredictable. Establish namespaces or prefixes for type ids when multiple teams extend the system.

## 12. Using Mix-ins When Original Classes Cannot Be Modified

If the base class comes from an external library and `@JsonTypeInfo` cannot be attached directly, Jackson Mix-ins allow attaching annotations from a separate configuration class.

For example:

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
abstract class PaymentMethodMixin {
}
```

Register the mix-in:

```java
mapper.addMixIn(PaymentMethod.class, PaymentMethodMixin.class);
```

Mix-ins allow adding Jackson metadata without editing the original source class. This is useful when integrating third-party libraries or keeping domain models free of Jackson annotations.

## 13. Configuring on Property vs. Base Class?

Place `@JsonTypeInfo` on the base class/interface when every usage of that type needs polymorphic handling under the same rule.

Place the annotation on a specific property when only that location needs type metadata or needs a different discriminator format. For example, the same subclass might be used under one base type in message A and under a different property in message B; property-level configuration scopes it cleanly.

However, if configuring annotations in multiple places, keep the contract understandable. Having one class deserialized under different discriminators can increase debugging and integration complexity.

## 14. Complete Example: Polymorphic Payment List

Base class:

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
public abstract class PaymentMethod {
    private String accountHolder;

    public String getAccountHolder() {
        return accountHolder;
    }

    public void setAccountHolder(String accountHolder) {
        this.accountHolder = accountHolder;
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
```

```java
public class BankTransfer extends PaymentMethod {
    private String bankCode;

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }
}
```

DTO containing the list:

```java
import java.util.List;

public class PaymentBatch {
    private List<PaymentMethod> methods;

    public List<PaymentMethod> getMethods() {
        return methods;
    }

    public void setMethods(List<PaymentMethod> methods) {
        this.methods = methods;
    }
}
```

Reading and writing:

```java
ObjectMapper mapper = new ObjectMapper();

PaymentBatch batch = mapper.readValue(json, PaymentBatch.class);

for (PaymentMethod method : batch.getMethods()) {
    if (method instanceof CardPayment card) {
        System.out.println(card.getLastFourDigits());
    } else if (method instanceof BankTransfer transfer) {
        System.out.println(transfer.getBankCode());
    }
}

String output = mapper.writeValueAsString(batch);
```

For Java versions prior to 16, replace pattern matching `instanceof` with a regular cast after type checking. The example illustrates how Jackson instantiates concrete subtypes; business code can be better structured with polymorphic methods or the visitor pattern as the number of subtypes grows.

## 15. Common Errors and Troubleshooting

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| `InvalidTypeIdException` reporting missing type id | JSON lacks discriminator while base type requires it | Check `include`, property name, and actual payload |
| Could not find subtype for type id | Submitted name does not match registered mapping | Check `@JsonSubTypes`, `@JsonTypeName`, `NamedType`, and casing |
| Serialization writes type id, but deserialization fails | Reading mapper lacks the same subtype registration or contracts differ | Synchronize configuration across mappers/services |
| Type id is not assigned to subtype field | `visible` defaults to `false` | Enable `visible = true` if storing the discriminator as a property is genuinely needed |
| JSON has duplicate discriminator field | Both a real property and `As.PROPERTY` emit the same name | Consider `As.EXISTING_PROPERTY` and inspect output |
| A subtype is not recognized inside a collection | Collection declared too broadly or missing type metadata | Check generic type and annotations on base type |
| Type id changes after package refactoring | Using `Id.CLASS` or `MINIMAL_CLASS` | Switch to `Id.NAME` with stable logical names |

When debugging, check the input JSON, the target type passed to `readValue`, annotations on the base type/property, and the subtype list of the exact mapper being used. A test mapper created via `new ObjectMapper()` may not share the same subtype registrations as the framework-configured mapper.

## 16. Notes on Spring Boot Integration

Spring Boot typically provides a configured `ObjectMapper` for HTTP message converters. If the application has polymorphic DTOs, ensure subtype metadata and subtype registrations are present on the mapper that the converter actually uses.

You can configure it through a bean/customizer or via whatever mapper configuration mechanism your Spring Boot version supports. Avoid instantiating a separate mapper inside a controller just to read requests if doing so causes behavior to diverge from the application's standard mapper.

For public APIs:

- Document the discriminator and supported type ids in API documentation.
- Use stable logical names; do not use package/class names as the contract.
- Register only valid subtypes.
- Handle missing or unknown type ids according to a clear policy.
- Run subtype-specific validation after deserialization.
- Do not treat Jackson instantiating the right class as proof that the payload is valid for business rules.

## 17. Key Takeaways

- `@JsonTypeInfo` defines how Jackson reads/writes subtype information; `use` selects the type id kind, `include` selects placement, and `property` sets the discriminator name.
- `JsonTypeInfo.Id.NAME` paired with logical names like `card` and `bank-transfer` is usually well-suited for APIs.
- `@JsonSubTypes` lists subtypes and their corresponding names; `@JsonTypeName` sets the logical name on a subtype.
- `ObjectMapper.registerSubtypes(new NamedType(...))` registers subtypes in code when you do not want or cannot modify classes.
- `As.PROPERTY` adds the discriminator to the object; `EXISTING_PROPERTY`, wrappers, and external property address other JSON shapes.
- `visible = true` forwards the type id into regular property binding; by default the type id only serves subtype selection.
- Missing or unregistered type ids normally fail; `defaultImpl` should only be used when there is a clear business fallback.
- Avoid `Id.CLASS` and broad default typing for untrusted data; use a subtype allowlist.
- Register subtypes and configure the mapper before sharing it across requests.

When designing polymorphic JSON, determine the base type, allowed subtype list, discriminator name, and JSON shape first. Then choose annotations or `NamedType` registration to map type ids to subclasses. A contract using stable logical names and an explicit allowlist keeps data compatible across code refactorings while restricting which Java types external input can ask Jackson to instantiate.
