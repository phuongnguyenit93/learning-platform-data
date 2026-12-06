# Registering `JsonSubTypes` or Subtypes via Module Configuration

Polymorphism in JSON arises when a property has a declared type of a parent class or interface, yet its actual value can belong to multiple subclasses. For example, a payment system might receive `CardPayment`, `BankTransferPayment`, or `CashPayment` through the same `payment` property whose Java type is `Payment`.

When deserializing JSON into the parent type, Jackson needs to know which subclass to instantiate. When serializing, Jackson also needs to know which type name to write into the JSON so the reading side can restore the right subclass. The common mechanism is using a **type discriminator** such as `"kind": "card"` paired with a list of allowed subtypes.

Jackson supports declaring subtypes directly on the parent class using `@JsonSubTypes`, or registering subtypes with `NamedType` through `SimpleModule`/`ObjectMapper`. Both approaches handle mapping logical type names to Java classes. How the discriminator is represented is usually declared separately with `@JsonTypeInfo`.

Examples in this article use Jackson 2.x with the `com.fasterxml.jackson` package. Choose an explicit list of subtypes with stable wire names and permit only the types the application actively supports.

## 1. The Polymorphism Problem During Deserialization

Suppose there is an abstract parent class:

```java
public abstract class Payment {
    private String reference;

    public String getReference() {
        return reference;
    }

    public void setReference(String reference) {
        this.reference = reference;
    }
}
```

Two subclasses represent two payment methods:

```java
public class CardPayment extends Payment {
    private String last4;

    public String getLast4() {
        return last4;
    }

    public void setLast4(String last4) {
        this.last4 = last4;
    }
}

public class BankTransferPayment extends Payment {
    private String bankCode;
    private String accountNumber;

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }

    public String getAccountNumber() {
        return accountNumber;
    }

    public void setAccountNumber(String accountNumber) {
        this.accountNumber = accountNumber;
    }
}
```

A request may declare:

```java
public class PaymentRequest {
    private String orderId;
    private Payment payment;

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public Payment getPayment() {
        return payment;
    }

    public void setPayment(Payment payment) {
        this.payment = payment;
    }
}
```

JSON can contain one of these shapes:

```json
{
  "orderId": "ORD-100",
  "payment": {
    "kind": "card",
    "reference": "PAY-100",
    "last4": "4242"
  }
}
```

Or:

```json
{
  "orderId": "ORD-101",
  "payment": {
    "kind": "bank_transfer",
    "reference": "PAY-101",
    "bankCode": "VCB",
    "accountNumber": "0123456789"
  }
}
```

If you simply call `readValue(json, PaymentRequest.class)` without polymorphic configuration, Jackson knows the `payment` property expects type `Payment` but cannot decide whether to create `CardPayment` or `BankTransferPayment`. Since `Payment` is abstract, direct instantiation is impossible.

## 2. Distinguishing `@JsonTypeInfo` and `@JsonSubTypes`

These two annotations are frequently used together, but have different responsibilities:

| Component | Responsibility |
|---|---|
| `@JsonTypeInfo` | Specifies how type information is represented in JSON and how Jackson locates the type id |
| `@JsonSubTypes` | Lists supported subclasses and their corresponding logical names |
| `@JsonTypeName` | Assigns a default logical name to a subclass |
| `NamedType` | Registers a subclass with a logical name via Java/module configuration |

For example, `@JsonTypeInfo` can specify that the discriminator resides in the `kind` property; `@JsonSubTypes` specifies that `"card"` maps to `CardPayment.class` and `"bank_transfer"` maps to `BankTransferPayment.class`.

Declaring `@JsonSubTypes` alone without a polymorphic type information mechanism is not enough for Jackson to know when to read a discriminator. Conversely, declaring `@JsonTypeInfo` without an appropriate subtype mapping allows Jackson to read the type id, but it will not know which subclasses are permitted to be instantiated.

## 3. Registering Subclasses with `@JsonSubTypes`

The most direct approach is placing `@JsonTypeInfo` and `@JsonSubTypes` on the parent class or interface:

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
        @JsonSubTypes.Type(value = BankTransferPayment.class, name = "bank_transfer")
})
public abstract class Payment {
    private String reference;

    public String getReference() {
        return reference;
    }

    public void setReference(String reference) {
        this.reference = reference;
    }
}
```

Configuration breakdown:

- `use = JsonTypeInfo.Id.NAME`: JSON holds application-defined logical names rather than Java class names.
- `include = JsonTypeInfo.As.PROPERTY`: the type id is written as a property inside the JSON object.
- `property = "kind"`: the discriminator field name is `kind`.
- `@JsonSubTypes.Type(..., name = "card")`: type id `card` maps to `CardPayment`.
- `@JsonSubTypes.Type(..., name = "bank_transfer")`: type id `bank_transfer` maps to `BankTransferPayment`.

The names `card` and `bank_transfer` are part of the JSON contract. They should remain stable even if Java class names change.

### 3.1. Deserializing into the Corresponding Subclass

```java
ObjectMapper mapper = new ObjectMapper();

PaymentRequest request = mapper.readValue(json, PaymentRequest.class);
Payment payment = request.getPayment();

if (payment instanceof CardPayment card) {
    System.out.println(card.getLast4());
} else if (payment instanceof BankTransferPayment transfer) {
    System.out.println(transfer.getBankCode());
}
```

When JSON has `"kind": "card"`, Jackson creates `CardPayment`; when it has `"kind": "bank_transfer"`, Jackson creates `BankTransferPayment`. After deserialization, the property still has declared type `Payment`, while the actual object is the corresponding subclass.

### 3.2. Serializing Subclass Objects with Type Ids

When `payment` is a property with declared type `Payment`, Jackson obtains polymorphic information from the parent class:

```java
PaymentRequest request = new PaymentRequest();
request.setOrderId("ORD-100");

CardPayment card = new CardPayment();
card.setReference("PAY-100");
card.setLast4("4242");

request.setPayment(card);

String output = mapper.writeValueAsString(request);
```

The output can look like:

```json
{
  "orderId": "ORD-100",
  "payment": {
    "kind": "card",
    "reference": "PAY-100",
    "last4": "4242"
  }
}
```

Jackson writes the discriminator so the receiver can restore the subtype. Property ordering in JSON should not be treated as fixed unless explicitly specified by the contract.

## 4. Registering Type Names with `@JsonTypeName`

If you want to place the logical name directly on each subclass, use `@JsonTypeName`:

```java
import com.fasterxml.jackson.annotation.JsonTypeName;

@JsonTypeName("card")
public class CardPayment extends Payment {
    private String last4;

    public String getLast4() {
        return last4;
    }

    public void setLast4(String last4) {
        this.last4 = last4;
    }
}
```

```java
@JsonTypeName("bank_transfer")
public class BankTransferPayment extends Payment {
    private String bankCode;
    private String accountNumber;

    // getters and setters
}
```

Once the parent class declares `@JsonTypeInfo`, `@JsonTypeName` supplies the logical name for the subtype. However, Jackson still needs to know which subclasses belong to the polymorphic hierarchy. You can list them with `@JsonSubTypes` or register them through a module as shown next.

If `@JsonSubTypes.Type` already declares `name` explicitly, adding `@JsonTypeName` with the same value duplicates information. Pick one canonical source for names and keep it consistent.

## 5. Registering Subtypes via `SimpleModule`

In large projects, you sometimes do not want the parent class to depend directly on subclasses. For instance, `Payment` resides in a domain module while payment methods are added by integration modules. In that case, keep `@JsonTypeInfo` on the parent class and register subtypes in Jackson configuration.

The parent class only declares how to read the discriminator:

```java
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind"
)
public abstract class Payment {
    private String reference;

    public String getReference() {
        return reference;
    }

    public void setReference(String reference) {
        this.reference = reference;
    }
}
```

Create a module that registers the subtype names:

```java
import com.fasterxml.jackson.databind.jsontype.NamedType;
import com.fasterxml.jackson.databind.module.SimpleModule;

public class PaymentSubtypeModule extends SimpleModule {
    public PaymentSubtypeModule() {
        super("payment-subtypes");

        registerSubtypes(
                new NamedType(CardPayment.class, "card"),
                new NamedType(BankTransferPayment.class, "bank_transfer")
        );
    }
}
```

Register the module with the mapper:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new PaymentSubtypeModule());
```

When deserializing `Payment`, Jackson uses the `kind` type id specified by `@JsonTypeInfo` and looks up the name in the subtype registry registered by the module.

### 5.1. Using `SimpleModule` Directly Without Creating a Separate Module Class

For small configurations, you can create the module where the mapper is initialized:

```java
SimpleModule module = new SimpleModule("payment-subtypes");
module.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransferPayment.class, "bank_transfer")
);

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

This fits when the subtype list is short and belongs to a single application. If the list is reused across places or the module represents a dedicated integration group, creating a `PaymentSubtypeModule` class makes the configuration named and reusable.

### 5.2. Registering Directly via `ObjectMapper.registerSubtypes()`

Creating a `SimpleModule` is not strictly necessary just to register subtypes. `ObjectMapper` also provides a direct API:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransferPayment.class, "bank_transfer")
);
```

This API serves the same goal of registering known subtypes upfront. Choose `SimpleModule` when grouping subtype registration with other module settings; use `ObjectMapper.registerSubtypes()` when configuration is simple and centralized where the mapper is created.

**Note:** subtype registration only provides the subclass mapping. It does not automatically enable polymorphic typing for every property. The base type still needs `@JsonTypeInfo`, an equivalent annotation on the property, a mix-in, or an explicitly configured type resolver mechanism.

## 6. Registering Subclasses Using Only `Class<?>` and `@JsonTypeName`

If subtypes declare their own names via `@JsonTypeName`, you can register the classes without repeating names in `NamedType`:

```java
@JsonTypeName("card")
public class CardPayment extends Payment {
    // ...
}

@JsonTypeName("bank_transfer")
public class BankTransferPayment extends Payment {
    // ...
}
```

```java
SimpleModule module = new SimpleModule("payment-subtypes");
module.registerSubtypes(
        CardPayment.class,
        BankTransferPayment.class
);

mapper.registerModule(module);
```

The logical name is taken from `@JsonTypeName`. If no explicit name is declared, Jackson may fall back to the simple class name as the default name depending on configuration/annotation discovery; do not rely on that default name as a long-term wire contract. For public APIs, `NamedType(MySubtype.class, "stable-name")` or `@JsonTypeName("stable-name")` keeps the contract explicit.

## 7. Comparing Annotation Registration and Module Registration

| Criterion | `@JsonSubTypes` on Parent Class | `SimpleModule.registerSubtypes()` / `ObjectMapper.registerSubtypes()` |
|---|---|---|
| Where declared | Parent class/interface | Jackson configuration |
| Coupling between domain module and subclasses | Parent class must reference subclasses | Registry can stay in the configuration module |
| Readability of subtype list | Immediately visible at base type | Visible at mapper/module initialization |
| Best suited for | Small, stable hierarchies | Applications/modules with extensible subtypes or configuration-driven wiring |
| Wire name | `name` in `@JsonSubTypes.Type` or `@JsonTypeName` | `NamedType` or `@JsonTypeName` |
| How type metadata is enabled | Still requires `@JsonTypeInfo` or equivalent | Still requires `@JsonTypeInfo` or equivalent |

Both approaches can coexist in the same application, but avoid registering the same type id from multiple sources with inconsistent semantics. Keep a single authoritative source mapping wire names to Java classes.

## 8. Using Subtype Registration with Interfaces

Polymorphism does not require the parent type to be an abstract class. An interface can also serve as the declared type:

```java
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "eventType"
)
public interface DomainEvent {
}
```

Concrete events:

```java
public class UserCreated implements DomainEvent {
    private Long userId;
    private String email;

    // getters and setters
}

public class OrderPlaced implements DomainEvent {
    private String orderId;
    private BigDecimal total;

    // getters and setters
}
```

Registration:

```java
SimpleModule eventModule = new SimpleModule("domain-events");
eventModule.registerSubtypes(
        new NamedType(UserCreated.class, "user_created"),
        new NamedType(OrderPlaced.class, "order_placed")
);
mapper.registerModule(eventModule);
```

Deserialize:

```java
DomainEvent event = mapper.readValue(json, DomainEvent.class);
```

Jackson creates the implementation matching `eventType`. This is a common pattern in event-driven architecture, where a topic can carry multiple event kinds while consumers require a shared parent type to process them.

## 9. Polymorphism in Collections and Generic Wrappers

If an array contains multiple different subtypes, declare the element type as the parent class and preserve full generic metadata:

```java
List<Payment> payments = mapper.readValue(
        json,
        new TypeReference<List<Payment>>() {}
);
```

JSON:

```json
[
  {
    "kind": "card",
    "reference": "PAY-1",
    "last4": "4242"
  },
  {
    "kind": "bank_transfer",
    "reference": "PAY-2",
    "bankCode": "VCB",
    "accountNumber": "0123456789"
  }
]
```

Each element is processed according to its own type id. The result is a `List<Payment>`, where each element has its corresponding runtime class.

With a generic wrapper:

```java
ApiResponse<List<Payment>> response = mapper.readValue(
        json,
        new TypeReference<ApiResponse<List<Payment>>>() {}
);
```

The condition is that the generic property inside the wrapper must resolve to the base type `Payment` so Jackson applies polymorphic type information. Passing `ApiResponse.class` or `List.class` discards the necessary generic information.

## 10. Controlling Discriminator Placement with `JsonTypeInfo.As`

`include` decides where the type id is placed. Common options:

| Include Mode | Illustrative JSON Shape | When Appropriate |
|---|---|---|
| `As.PROPERTY` | `{"kind":"card","last4":"4242"}` | Discriminator is a property of the object |
| `As.EXISTING_PROPERTY` | Uses discriminator property already in subtype | Model already has a `kind` field and wants to reuse it |
| `As.WRAPPER_OBJECT` | `{"card":{"last4":"4242"}}` | Type id becomes the object key wrapping the payload |
| `As.WRAPPER_ARRAY` | `["card",{"last4":"4242"}]` | Type id and payload are wrapped into a two-element array |
| `As.EXTERNAL_PROPERTY` | `{"paymentKind":"card","payment":{"last4":"4242"}}` | Discriminator sits alongside the polymorphic property in the parent object |

Wrapper object example:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.WRAPPER_OBJECT
)
public abstract class Payment {
    // ...
}
```

The JSON looks like:

```json
{
  "card": {
    "reference": "PAY-100",
    "last4": "4242"
  }
}
```

When choosing an include mode, consider the schema expected by other systems. `As.PROPERTY` is generally readable and compatible with regular API objects; wrappers suit protocols that keep the type id separate from subtype fields.

### 10.1. What Does `visible = true` Mean?

With `As.PROPERTY`, by default Jackson uses the type id to pick the subtype and does not forward it as a regular property to the subclass deserializer. If you also want the discriminator property assigned to a field on the subtype, set `visible = true`:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind",
        visible = true
)
```

Only enable `visible = true` if the subclass actually has a `kind` property that needs to receive the value. Otherwise, leave it at the default to avoid duplicate handling or creating unnecessary properties.

### 10.2. `As.EXISTING_PROPERTY`

If every subtype already has a `kind` property, you can use that property directly as the type id:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.EXISTING_PROPERTY,
        property = "kind",
        visible = true
)
```

In this case, the subtype must provide the `kind` property with the corresponding value. Ensure that value matches the subtype registry name; if the property is missing or mismatched, reading/writing may fail or produce JSON that violates the contract.

## 11. Placing Type Information on the Parent Class vs. a Property?

Normally, place `@JsonTypeInfo` on the base class/interface when all usages of that type need polymorphism:

```java
@JsonTypeInfo(use = JsonTypeInfo.Id.NAME,
              include = JsonTypeInfo.As.PROPERTY,
              property = "kind")
public abstract class Payment {
}
```

If only one property needs polymorphism, you can place the annotation on that property:

```java
public class AuditRecord {
    private String id;

    @JsonTypeInfo(
            use = JsonTypeInfo.Id.NAME,
            include = JsonTypeInfo.As.PROPERTY,
            property = "kind"
    )
    private Payment payment;

    // getters and setters
}
```

Subtypes of `Payment` are still registered via `@JsonSubTypes` on the base type or via `NamedType` in a module. Placing `@JsonTypeInfo` on a property scopes discriminator handling strictly to that spot when the base class does not need polymorphic typing everywhere. If `Payment` is used in many places with the same contract, placing the annotation on the base type avoids duplicating configuration.

## 12. Using Mix-ins When the Parent Class Cannot Be Modified

If the base class belongs to an external library or generated code, you can supply `@JsonTypeInfo` via a mix-in:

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
        @JsonSubTypes.Type(value = BankTransferPayment.class, name = "bank_transfer")
})
abstract class PaymentMixin {
}
```

Register:

```java
mapper.addMixIn(Payment.class, PaymentMixin.class);
```

Alternatively, the mix-in can declare only `@JsonTypeInfo`, while subtypes are registered via `NamedType` in a module. This combination is useful when keeping source classes independent of Jackson while still maintaining full control over type metadata in the application.

## 13. Handling Unrecognized Type Ids

When JSON sends a type id not present in the subtype registry, for example:

```json
{
  "kind": "crypto_wallet",
  "reference": "PAY-999"
}
```

while the mapper only has `card` and `bank_transfer` registered, Jackson normally raises an invalid subtype/type id error rather than instantiating an arbitrary class. This is the behavior to keep for untrusted input.

You can configure `defaultImpl` in `@JsonTypeInfo` to choose a fallback class for missing or invalid type ids:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind",
        defaultImpl = UnknownPayment.class
)
```

Only use a fallback if business logic has a safe representation for unknown data. `UnknownPayment` must be designed to hold or reject data appropriately and must never accidentally turn an unrecognized payment into a valid one.

Another option is preserving fail-fast behavior and translating the error into a controlled API response. For commands or payment requests, rejecting unknown subtypes is usually safer than silently assigning a default type.

## 14. Keeping Subtype Names Stable and Unique

Subtype names are part of the JSON contract. Use short, clear logical names that do not depend on Java packages/classes:

```text
card
bank_transfer
cash
```

Avoid using full class names such as `com.example.payment.CardPayment` as public type ids. If packages are renamed or classes refactored, stored payloads or older clients may fail to read them.

Logical names within the same base type must be unique. Do not register two different classes under the same type id like `card`. If a type id must be renamed, you can support input aliases during a transition period via corresponding subtype registration or a custom type resolver, but clearly decide which name is written in new outputs.

Maintain a mapping table in contract documentation:

| JSON Type Id | Java Class | Status |
|---|---|---|
| `card` | `CardPayment` | Supported |
| `bank_transfer` | `BankTransferPayment` | Supported |
| `cash` | `CashPayment` | Supported |

Do not use locale-translated display names as discriminators. Type ids must stay stable across languages and application versions.

## 15. Avoid `Id.CLASS` or Broad Default Typing for Untrusted JSON

Jackson supports type id styles beyond `Id.NAME`, such as `Id.CLASS` or `Id.MINIMAL_CLASS`. With `Id.CLASS`, JSON can carry fully qualified Java class names. This couples payloads to code structure and widens the risk surface if external data is allowed to suggest which classes to instantiate.

For client requests, message queues, or externally supplied files, prefer:

- `JsonTypeInfo.Id.NAME` with application-controlled logical names.
- An explicitly registered list of subtypes.
- Only subclasses genuinely permitted in that use case.
- Error handling when type ids are invalid or unrecognized.

Do not enable global default typing for untrusted data just to handle one polymorphic property. If a system genuinely needs broad polymorphic typing, configure a strict `PolymorphicTypeValidator`, restrict allowed classes, and evaluate risks for the Jackson version in use. For most APIs, an explicit logical-name registry is easier to control.

## 16. Registering Subtypes Along Application Module Boundaries

An application may split parent classes and subclasses across different modules:

```text
payment-domain
  └── Payment (abstract)

payment-card
  └── CardPayment

payment-bank
  └── BankTransferPayment

application-json
  └── PaymentSubtypeModule
```

The JSON configuration module can depend on subtype modules and register the subtypes allowed for the application:

```java
public final class ApplicationJacksonConfiguration {
    public ObjectMapper createMapper() {
        ObjectMapper mapper = new ObjectMapper();

        SimpleModule paymentTypes = new SimpleModule("payment-types");
        paymentTypes.registerSubtypes(
                new NamedType(CardPayment.class, "card"),
                new NamedType(BankTransferPayment.class, "bank_transfer")
        );

        mapper.registerModule(paymentTypes);
        return mapper;
    }
}
```

The advantage is that the domain module does not need to know every concrete implementation. The application decides which subtypes are enabled by wiring the appropriate modules. Any implementation not registered will not be in that mapper's polymorphic allowlist.

Do not automatically scan and register every implementation found on the classpath. Which subtypes are accepted should be an intentional configuration decision.

## 17. Registering Modules Before Using the Mapper

An `ObjectMapper` can be reused across multiple threads once configuration is complete. Therefore, register modules and subtypes during initialization:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new PaymentSubtypeModule());

// Only after configuration is complete should the mapper be shared with the application.
```

Do not add subtypes to a mapper already serving concurrent requests as a way to mutate the registry per request. If two endpoint groups need different subtype lists, create separately configured mappers/readers or define clear type boundaries per use case.

If a framework manages `ObjectMapper`, register the module through the framework's configuration mechanism so the mapper used by HTTP message converters receives the same subtype registry. Instantiating a new mapper inside a service may cause unit tests to pass while live requests still use a different mapper.

## 18. Testing Both Reading and Writing

A test should verify:

1. A valid type id produces the right subclass.
2. Subclass-specific fields are mapped.
3. Serializing via the parent type writes the right logical type id.
4. Unsupported type ids are rejected per policy.

JUnit 5 example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

class PaymentPolymorphismTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void readsCardSubtype() throws Exception {
        String json = """
                {
                  "kind": "card",
                  "reference": "PAY-100",
                  "last4": "4242"
                }
                """;

        Payment payment = mapper.readValue(json, Payment.class);

        CardPayment card = assertInstanceOf(CardPayment.class, payment);
        assertEquals("PAY-100", card.getReference());
        assertEquals("4242", card.getLast4());
    }

    @Test
    void writesLogicalTypeIdForBaseType() throws Exception {
        CardPayment card = new CardPayment();
        card.setReference("PAY-100");
        card.setLast4("4242");

        String json = mapper.writerFor(Payment.class)
                .writeValueAsString(card);

        assertEquals("card", mapper.readTree(json).path("kind").asText());
    }
}
```

In this example, the mapper must be configured with `@JsonSubTypes` as in Section 3 or module registration as in Section 5. `writerFor(Payment.class)` makes the declared root type explicit so Jackson applies the base type's polymorphic metadata.

### 18.1. Testing Module Registration

If subtypes are registered via a module, tests should use the application's actual mapper factory:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new PaymentSubtypeModule());

Payment payment = mapper.readValue(json, Payment.class);
```

Do not just check whether `registerModule()` was called. Verify that real JSON deserializes into the right subtype and serializes with the right discriminator.

### 18.2. Testing Unknown Type Ids

```java
String unknown = """
        {
          "kind": "crypto_wallet",
          "reference": "PAY-999"
        }
        """;

assertThrows(JsonProcessingException.class,
        () -> mapper.readValue(unknown, Payment.class));
```

The exact exception type may be a subclass of `JsonMappingException` depending on the situation and version. In detailed tests, you can catch the specific Jackson exception to inspect the cause; at the API layer, translate it into a controlled input error.

## 19. Common Errors

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Cannot construct instance of abstract class | Only base type declared, missing polymorphic metadata | Add `@JsonTypeInfo` or configure a type resolver |
| Could not resolve type id | Type id missing from subtype registry | Register the subtype with the right name or reject invalid payloads |
| `@JsonSubTypes` present, yet subtype still not selected | Missing `@JsonTypeInfo` or wrong discriminator property | Check `use`, `include`, `property`, and input JSON |
| Module registered, yet type id still unrecognized | Runtime mapper is not the mapper with the module registered | Register on the mapper actually used by the framework |
| Serialization omits discriminator at root | Root serialized using concrete type instead of base type, or metadata not applied at that position | Use `writerFor(BaseType.class)` or wrap in a base-typed property |
| Type id changes after package refactoring | Using `Id.CLASS` or default class names | Use `Id.NAME` with explicit wire names |
| Subclass does not receive discriminator property | `visible` defaults to `false` | Enable `visible = true` if the subtype needs the discriminator field |
| Two subtypes share the same logical name | Registry contains duplicate type id | Assign unique names and manage mappings in one place |
| Client can select unexpected subtypes | Registry too broad or unsafe default typing | Register only subtypes permitted for the use case |

## 20. Selection and Configuration Flow

When designing a polymorphic hierarchy, follow this sequence:

1. Determine whether the base type is an abstract class or interface and which properties need polymorphism.
2. Choose a stable discriminator name, e.g., `kind`, `eventType`, or `paymentType`.
3. Use `JsonTypeInfo.Id.NAME` to separate wire names from Java class names.
4. If the subtype list is small and fixed, declare `@JsonSubTypes` on the base type.
5. If subtypes are wired per module or the parent class should not depend on subclasses, register `NamedType` via `SimpleModule` or `ObjectMapper.registerSubtypes()`.
6. Assign an explicit name to each subtype; ensure no duplicates.
7. Register modules before the mapper is shared.
8. Test deserialization, serialization, generic collections, and invalid type ids.
9. Never enable broad default typing or allow arbitrary class names from untrusted JSON.

## 21. Key Takeaways

Polymorphism in Jackson requires both a way to represent type ids and a mapping from type ids to subclasses. `@JsonTypeInfo` defines the discriminator; `@JsonSubTypes` declares subtypes directly on the base type; `NamedType` registers subtypes via `SimpleModule` or `ObjectMapper`. `@JsonTypeName` can place the logical name directly on the subclass.

Use stable logical names with `JsonTypeInfo.Id.NAME`, register only permitted subclasses, and configure the mapper before use. Test both serialization and deserialization, especially for root values, nested properties, and generic collections. This approach lets the system add subtypes in a controlled way without coupling the JSON contract directly to Java class names.
