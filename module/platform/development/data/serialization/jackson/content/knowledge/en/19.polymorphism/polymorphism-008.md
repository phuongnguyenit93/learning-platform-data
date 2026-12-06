# Combining Polymorphism with Collections and Generic Types

In Java applications, a collection can hold multiple objects belonging to subclasses of the same parent type. For example, an order might hold multiple payment methods, a notification list might contain emails and SMS messages, or a list of shapes might include circles and rectangles. When converting these structures to and from JSON with Jackson, two problems must be solved simultaneously:

- **Generic types:** Jackson needs to know the element type of a `List`, the value type of a `Map`, or the type parameter `T` inside a wrapper.
- **Polymorphism:** if the declared type is an interface or parent class, Jackson needs to know which concrete subclass each element belongs to in order to instantiate the right object when reading JSON.

These two pieces of information complement each other. `TypeReference` or `JavaType` preserves generic structure such as `List<PaymentMethod>`; `@JsonTypeInfo` and subtype registration specify whether each `PaymentMethod` value is a `CardPayment` or a `BankTransferPayment`. Having only the generic type still leaves Jackson unable to instantiate an abstract parent class; having subtype metadata without preserving the collection type leaves Jackson unsure which parent type list elements should map against.

## 1. Modeling a System with Multiple Subtypes

Suppose a payment system has two payment methods: card and bank transfer. Both are a `PaymentMethod`, yet each has its own properties.

```java
public abstract class PaymentMethod {
    private String reference;

    public String getReference() {
        return reference;
    }

    public void setReference(String reference) {
        this.reference = reference;
    }
}
```

Subclasses:

```java
public class CardPayment extends PaymentMethod {
    private String lastFourDigits;
    private String network;

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    public void setLastFourDigits(String lastFourDigits) {
        this.lastFourDigits = lastFourDigits;
    }

    public String getNetwork() {
        return network;
    }

    public void setNetwork(String network) {
        this.network = network;
    }
}
```

```java
public class BankTransferPayment extends PaymentMethod {
    private String bankCode;
    private String accountSuffix;

    public String getBankCode() {
        return bankCode;
    }

    public void setBankCode(String bankCode) {
        this.bankCode = bankCode;
    }

    public String getAccountSuffix() {
        return accountSuffix;
    }

    public void setAccountSuffix(String accountSuffix) {
        this.accountSuffix = accountSuffix;
    }
}
```

A list can be declared as:

```java
List<PaymentMethod> methods = new ArrayList<>();
methods.add(cardPayment);
methods.add(bankTransferPayment);
```

From Java's perspective, the declared element type is `PaymentMethod`, while the runtime objects can be `CardPayment` or `BankTransferPayment`. JSON must preserve subtype information so Jackson instantiates the right subclass when reading it back.

## 2. Declaring Subtype Metadata with `@JsonTypeInfo`

Jackson uses `@JsonTypeInfo` to specify how type information is included in JSON or extracted when reading. It can be paired with `@JsonSubTypes` to map type ID names to allowed Java classes.

```java
import com.fasterxml.jackson.annotation.JsonSubTypes;
import com.fasterxml.jackson.annotation.JsonTypeInfo;

@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "methodType"
)
@JsonSubTypes({
        @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
        @JsonSubTypes.Type(value = BankTransferPayment.class, name = "bank_transfer")
})
public abstract class PaymentMethod {
    // Shared properties.
}
```

When serializing an element treated as type `PaymentMethod`, Jackson adds the `methodType` property to distinguish the subtype. The JSON may look like:

```json
{
  "methodType": "card",
  "reference": "pay-100",
  "lastFourDigits": "4242",
  "network": "VISA"
}
```

Or:

```json
{
  "methodType": "bank_transfer",
  "reference": "pay-101",
  "bankCode": "ACB",
  "accountSuffix": "8899"
}
```

When reading, Jackson inspects `methodType`, finds the registered subtype, and instantiates `CardPayment` or `BankTransferPayment`. Shared fields map onto the parent class; subtype-specific fields map onto the subclass.

### 2.1. Why Use `Id.NAME`?

`JsonTypeInfo.Id.NAME` uses logical names such as `card` or `bank_transfer`. These names are part of the JSON contract and do not depend directly on Java package or class names.

`JsonTypeInfo.Id.CLASS` can write fully qualified class names, e.g., `com.example.payment.CardPayment`. That couples JSON to internal package structures and class names; it also widens the risk surface when processing untrusted data. For APIs or messages, prefer logical type IDs paired with an explicit list of allowed subtypes.

### 2.2. Using `@JsonTypeName` to Set Names on Subclasses

You can place the logical name directly on each subtype:

```java
import com.fasterxml.jackson.annotation.JsonTypeName;

@JsonTypeName("card")
public class CardPayment extends PaymentMethod {
    // Card-specific properties.
}
```

```java
@JsonTypeName("bank_transfer")
public class BankTransferPayment extends PaymentMethod {
    // Bank transfer-specific properties.
}
```

`@JsonSubTypes` on the parent class remains a clear place to see the list of accepted subtypes. `@JsonTypeName` supplies the logical name for the subclass. You can use `@JsonSubTypes` with explicit names without needing `@JsonTypeName`; pick one consistent convention within the project.

## 3. Collections Holding Polymorphic Values

Once the parent type has subtype metadata, a collection can hold multiple distinct objects while sharing the declared element type `PaymentMethod`.

JSON array:

```json
[
  {
    "methodType": "card",
    "reference": "pay-100",
    "lastFourDigits": "4242",
    "network": "VISA"
  },
  {
    "methodType": "bank_transfer",
    "reference": "pay-101",
    "bankCode": "ACB",
    "accountSuffix": "8899"
  }
]
```

Reading into `List<PaymentMethod>`:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

List<PaymentMethod> methods = mapper.readValue(
        json,
        new TypeReference<List<PaymentMethod>>() {}
);

for (PaymentMethod method : methods) {
    if (method instanceof CardPayment card) {
        System.out.println(card.getLastFourDigits());
    } else if (method instanceof BankTransferPayment transfer) {
        System.out.println(transfer.getBankCode());
    }
}
```

`TypeReference<List<PaymentMethod>>` supplies Jackson with the collection type and element type. The `methodType` metadata inside each object supplies the concrete subclass. After reading, each element has its corresponding runtime type.

### 3.1. Using `JavaType` When Constructing Types Dynamically

If the element type is only known at runtime, construct a `JavaType`:

```java
import com.fasterxml.jackson.databind.JavaType;

JavaType paymentType = mapper.constructType(PaymentMethod.class);
JavaType paymentListType = mapper.getTypeFactory()
        .constructCollectionType(List.class, paymentType);

List<PaymentMethod> methods = mapper.readValue(json, paymentListType);
```

`JavaType` holds the resolved type structure. It fits utility APIs where the collection class, element type, or wrapper type is assembled from runtime parameters.

### 3.2. Writing Polymorphic Collections

When serializing a collection in a property declared as `List<PaymentMethod>`, Jackson obtains element type information from the property and can apply `PaymentMethod`'s type serializer to each value.

For a root-level collection, the generic type can be lost due to type erasure if you only pass the runtime object to `writeValueAsString(Object)`. To explicitly specify the element type at the root, create a writer with the generic type:

```java
JavaType paymentListType = mapper.getTypeFactory()
        .constructCollectionType(List.class, PaymentMethod.class);

String output = mapper.writerFor(paymentListType)
        .writeValueAsString(methods);
```

Or use `TypeReference` if your Jackson version provides the matching overload:

```java
String output = mapper.writerFor(
        new TypeReference<List<PaymentMethod>>() {}
).writeValueAsString(methods);
```

Declaring the root type informs Jackson that elements are serialized under the `PaymentMethod` contract, so subtype metadata is applied consistently. Do not rely solely on the runtime type of `ArrayList`, because Java does not retain the `PaymentMethod` type argument inside a collection instance at runtime.

## 4. Combining Polymorphism with `Map`

A map can map business keys to objects of multiple subtypes. For example, an order stores payment methods by key:

```json
{
  "primary": {
    "methodType": "card",
    "reference": "pay-100",
    "lastFourDigits": "4242",
    "network": "VISA"
  },
  "backup": {
    "methodType": "bank_transfer",
    "reference": "pay-101",
    "bankCode": "ACB",
    "accountSuffix": "8899"
  }
}
```

Reading into `Map<String, PaymentMethod>`:

```java
Map<String, PaymentMethod> methodsByName = mapper.readValue(
        json,
        new TypeReference<Map<String, PaymentMethod>>() {}
);
```

Jackson sees keys are `String` and values are `PaymentMethod`. For each value object, `methodType` metadata identifies the subtype.

If constructing types dynamically:

```java
JavaType mapType = mapper.getTypeFactory().constructMapType(
        Map.class,
        String.class,
        PaymentMethod.class
);

Map<String, PaymentMethod> methodsByName = mapper.readValue(json, mapType);
```

### 4.1. Type Metadata Applies to Values, Not Keys

In JSON, object property names serve as map keys. `@JsonTypeInfo` on `PaymentMethod` governs value objects and does not automatically generate type IDs for keys. If keys are also complex Java types, specify how keys serialize to strings and use an appropriate key serializer/deserializer.

Typically, choose keys with stable JSON representations such as `String`, enum codes, or normalized IDs. Do not expect value subtype metadata to handle key conversion.

## 5. Polymorphism Inside Generic Wrappers

APIs commonly wrap data in an envelope holding status, message, and a generic payload:

```java
public class ApiEnvelope<T> {
    private String status;
    private T data;

    public ApiEnvelope() {
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public T getData() {
        return data;
    }

    public void setData(T data) {
        this.data = data;
    }
}
```

The payload may be a list of payment methods:

```json
{
  "status": "OK",
  "data": [
    {
      "methodType": "card",
      "reference": "pay-100",
      "lastFourDigits": "4242",
      "network": "VISA"
    },
    {
      "methodType": "bank_transfer",
      "reference": "pay-101",
      "bankCode": "ACB",
      "accountSuffix": "8899"
    }
  ]
}
```

Reading into `ApiEnvelope<List<PaymentMethod>>`:

```java
ApiEnvelope<List<PaymentMethod>> response = mapper.readValue(
        json,
        new TypeReference<ApiEnvelope<List<PaymentMethod>>>() {}
);
```

Jackson needs three layers of information:

1. The outermost type is `ApiEnvelope`.
2. The envelope's type argument `T` is `List<PaymentMethod>`.
3. Each `PaymentMethod` element uses `methodType` to pick its concrete subclass.

If you pass only `ApiEnvelope.class`, Java/Jackson lacks enough generic arguments to know `data` is a list of payment methods. If you pass only `List.class`, Jackson lacks both the wrapper type and element type. `TypeReference` preserves the full nested structure.

### 5.1. Constructing `JavaType` for Wrappers Nesting Collections

When types are assembled at runtime, build from the inside out:

```java
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.type.TypeFactory;

TypeFactory typeFactory = mapper.getTypeFactory();

JavaType paymentListType = typeFactory.constructCollectionType(
        List.class,
        PaymentMethod.class
);

JavaType envelopeType = typeFactory.constructParametricType(
        ApiEnvelope.class,
        paymentListType
);

ApiEnvelope<List<PaymentMethod>> response = mapper.readValue(
        json,
        envelopeType
);
```

`constructParametricType()` accepts the generic class alongside its parameter `JavaType` instances. This construction also works for wrappers nesting maps, such as `ApiEnvelope<Map<String, PaymentMethod>>`.

### 5.2. Serializing Wrappers with Polymorphic Collections

When writing a root wrapper, provide the full generic type to `ObjectWriter`:

```java
JavaType envelopeType = typeFactory.constructParametricType(
        ApiEnvelope.class,
        paymentListType
);

String json = mapper.writerFor(envelopeType)
        .writeValueAsString(response);
```

If `ApiEnvelope<T>` is a property on another class with concrete generic arguments, Jackson can normally obtain type information from that property. For root values or utility APIs accepting `Object`, `JavaType`/`TypeReference` prevents losing type information due to type erasure.

## 6. Nested Collections and Multi-Level Polymorphism

Complex structures follow the same rule: every position declared with a base type needs subtype metadata; every collection/map needs its full element/value type.

Example `Map<String, List<PaymentMethod>>`:

```java
TypeReference<Map<String, List<PaymentMethod>>> groupedType =
        new TypeReference<Map<String, List<PaymentMethod>>>() {};

Map<String, List<PaymentMethod>> grouped = mapper.readValue(
        json,
        groupedType
);
```

Or built dynamically:

```java
JavaType paymentListType = typeFactory.constructCollectionType(
        List.class,
        PaymentMethod.class
);

JavaType groupedType = typeFactory.constructMapType(
        Map.class,
        String.class,
        paymentListType
);

Map<String, List<PaymentMethod>> grouped = mapper.readValue(json, groupedType);
```

If `PaymentMethod` carries subtype metadata, every element in every list resolves using its own type ID. Maps and lists only describe container structure; they do not replace element subtype metadata.

## 7. Choosing the Shape of Type Metadata

`@JsonTypeInfo.include` determines where the type ID sits in JSON. With collections and generic wrappers, common options include:

### 7.1. `As.PROPERTY`

Places the type ID as a property inside the object:

```json
{
  "methodType": "card",
  "reference": "pay-100",
  "lastFourDigits": "4242"
}
```

This is usually the most readable and easiest option to integrate with JSON APIs.

### 7.2. `As.WRAPPER_OBJECT`

Uses the type ID as the property name wrapping the object:

```json
{
  "card": {
    "reference": "pay-100",
    "lastFourDigits": "4242"
  }
}
```

### 7.3. `As.WRAPPER_ARRAY`

Places the type ID and object in a two-element array:

```json
[
  "card",
  {
    "reference": "pay-100",
    "lastFourDigits": "4242"
  }
]
```

In a collection of polymorphic values, each element is wrapped according to the chosen rule. For example, an outer array can contain multiple wrapper arrays, one per element.

Pick a stable metadata shape for the API contract. Do not arbitrarily switch `As.PROPERTY` to a wrapper format between versions, as clients will have to change their parsers.

## 8. Type ID Is Metadata, Not Necessarily a Domain Field

With the default `visible = false`, the type ID is used by Jackson to choose the subtype and is not forwarded as a regular property to the POJO. For example, `methodType` does not need a field declared on `PaymentMethod`.

If the application wants to retain the type ID in a Java property, enable:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "methodType",
        visible = true
)
```

When `visible = true`, the type ID continues into deserialization as a normal property. Only enable it when the class actually needs to store or process that value; otherwise, leaving the default avoids duplicating information between metadata and domain fields.

If the discriminator is already a genuine domain property, consider `JsonTypeInfo.As.EXISTING_PROPERTY` paired with a field like `methodType`. With this form, the serializer relies on the existing property to write the type ID; ensure the field value matches the actual subtype and test both directions.

## 9. Registering Subtypes via Configuration Instead of Annotations

In some projects, the parent class cannot be modified or you want the subtype list centralized in configuration. You can register named subtypes with `NamedType`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.jsontype.NamedType;

ObjectMapper mapper = new ObjectMapper();
mapper.registerSubtypes(
        new NamedType(CardPayment.class, "card"),
        new NamedType(BankTransferPayment.class, "bank_transfer")
);
```

The parent type still must declare its type information mechanism, e.g., `@JsonTypeInfo(use = Id.NAME, property = "methodType")`, or have an appropriate type resolver configured. `registerSubtypes()` supplies the subtype/name list to the mapper; it does not add polymorphic metadata if the parent type lacks type info rules.

Registering subtypes per mapper gives each integration its own allowlist. Complete configuration before using the mapper concurrently in the application.

## 10. Handling Unrecognized Type IDs

If JSON contains a type ID missing from the subtype list, for example:

```json
{
  "methodType": "crypto_wallet",
  "reference": "pay-200"
}
```

while the mapper only registers `card` and `bank_transfer`, Jackson normally throws `InvalidTypeIdException` (a kind of `JsonMappingException`). This is helpful behavior when unrecognized subtypes must be rejected.

You can declare `defaultImpl` in `@JsonTypeInfo` if business logic has a safe fallback type:

```java
@JsonTypeInfo(
        use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "methodType",
        defaultImpl = UnknownPaymentMethod.class
)
```

`UnknownPaymentMethod` must be designed to hold appropriate data without executing sensitive behavior. A fallback should never turn an arbitrary type ID into a class with broad privileges. In many APIs, rejecting unknown type IDs and returning an explicit data error is the safer option.

If the consumer needs to retain new subtypes for forwarding, pair it with a controlled extension model, without ever automatically instantiating arbitrary Java classes named in JSON.

## 11. Security When Reading Polymorphic Data

Type metadata directly affects which Java classes get instantiated from JSON. Therefore, the list of accepted subtypes must be controlled.

- Prefer `JsonTypeInfo.Id.NAME` with logical names and a subtype allowlist.
- Never enable broad default typing for JSON arriving from clients or untrusted systems.
- Avoid `JsonTypeInfo.Id.CLASS` unless necessary; full class names couple the contract to packages and can widen which types are permitted to instantiate.
- If default typing must be used for an internal format, configure a `PolymorphicTypeValidator` restricting allowed packages/types and separately evaluate the risk of the data source.
- Validate unknown type IDs and handle errors at the API/message boundary.
- Do not treat type IDs as an authorization mechanism. A client sending `methodType: "admin"` does not mean the client is authorized to create or use privileged objects.

The `Id.NAME` configuration paired with two explicit subtypes constrains which payment types the mapper can create per the contract. Adding new subtypes should be an intentional, reviewed, and tested change.

## 12. Do Not Confuse Generic Types with Polymorphic Types

The two mechanisms answer two different questions:

| Mechanism | Question Solved | Example |
|---|---|---|
| `TypeReference<List<PaymentMethod>>` | What element type does the container hold? | This is a list of `PaymentMethod`. |
| `JavaType` | What is the full generic structure? | `ApiEnvelope<List<PaymentMethod>>`. |
| `@JsonTypeInfo` | Which specific subtype does each `PaymentMethod` belong to? | `card` or `bank_transfer`. |
| `@JsonSubTypes`/`registerSubtypes` | Which subtypes are allowed and what are their logical names? | `card` maps to `CardPayment`. |

If you only have `TypeReference<List<PaymentMethod>>` without type metadata or a custom resolver, Jackson knows elements have the parent type, but does not know which subclass to instantiate. If you have `@JsonTypeInfo` yet read using raw `List.class`, the generic element type can be lost and Jackson lacks enough information to bind each element against the desired base type.

## 13. Type Erasure and Generic Methods

Java erases most generic parameters at runtime. Thus, a utility method like the following cannot infer `T` from the call site:

```java
public <T> List<T> readList(String json) throws IOException {
    return mapper.readValue(
            json,
            new TypeReference<List<T>>() {}
    );
}
```

`T` here is merely a method type variable; `TypeReference` cannot know whether the caller wants `PaymentMethod`, `User`, or another class. Accept type information from the caller:

```java
public <T> List<T> readList(String json, Class<T> elementType)
        throws IOException {
    JavaType listType = mapper.getTypeFactory()
            .constructCollectionType(List.class, elementType);
    return mapper.readValue(json, listType);
}
```

For nested generic structures, accept a full `TypeReference<T>` or `JavaType`:

```java
public <T> T read(String json, TypeReference<T> targetType)
        throws IOException {
    return mapper.readValue(json, targetType);
}

public <T> T read(String json, JavaType targetType)
        throws IOException {
    return mapper.readValue(json, targetType);
}
```

For example, the caller passes `new TypeReference<ApiEnvelope<List<PaymentMethod>>>() {}`. The generic structure is preserved at runtime, while the type ID inside each element determines the subclass.

## 14. Example Testing Round-Trip on a Polymorphic Collection

Tests should verify both the JSON structure carrying type IDs and the runtime classes after reading back.

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class PaymentPolymorphismTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void collectionKeepsConcreteSubtypes() throws Exception {
        List<PaymentMethod> methods = List.of(
                cardPayment(),
                bankTransferPayment()
        );

        JavaType listType = mapper.getTypeFactory()
                .constructCollectionType(List.class, PaymentMethod.class);

        String json = mapper.writerFor(listType)
                .writeValueAsString(methods);

        JsonNode tree = mapper.readTree(json);
        assertEquals("card", tree.get(0).path("methodType").asText());
        assertEquals("bank_transfer", tree.get(1).path("methodType").asText());

        List<PaymentMethod> restored = mapper.readValue(
                json,
                new TypeReference<List<PaymentMethod>>() {}
        );

        assertInstanceOf(CardPayment.class, restored.get(0));
        assertInstanceOf(BankTransferPayment.class, restored.get(1));
    }

    private CardPayment cardPayment() {
        CardPayment value = new CardPayment();
        value.setReference("pay-100");
        value.setLastFourDigits("4242");
        value.setNetwork("VISA");
        return value;
    }

    private BankTransferPayment bankTransferPayment() {
        BankTransferPayment value = new BankTransferPayment();
        value.setReference("pay-101");
        value.setBankCode("ACB");
        value.setAccountSuffix("8899");
        return value;
    }
}
```

`assertInstanceOf()` is available in corresponding JUnit 5 versions; if the project uses an older version, you can use `assertTrue(restored.get(0) instanceof CardPayment)`. The test uses `writerFor(listType)` so the serializer knows the declared element type is `PaymentMethod`, then checks the type IDs in JSON and the runtime classes after deserialization.

## 15. Common Pitfalls

### 15.1. Declaring Only `List<PaymentMethod>` Without Configuring Subtypes

The generic type informs Jackson that the element type is `PaymentMethod`, but if it is an abstract class or interface, Jackson still needs type metadata or a custom deserializer to know the concrete class.

### 15.2. Having `@JsonTypeInfo` Yet Reading with Raw `List.class`

`List.class` retains no element information. Use `TypeReference<List<PaymentMethod>>` or `JavaType` so Jackson binds each element against the base type.

### 15.3. Serializing a Root Collection Without Preserving Generic Type

When the root object is seen merely as a runtime `ArrayList`, the `PaymentMethod` parameter may no longer exist in the type info. Use `writerFor(JavaType)` or `writerFor(TypeReference)` to supply the full root type when element type metadata is needed.

### 15.4. Using `Id.CLASS` to Avoid Registering Subtypes

Writing full class names couples the JSON contract to packages and increases risks when reading untrusted data. Use `Id.NAME` with explicitly allowed subtypes.

### 15.5. Missing Type ID on an Element

If the type ID is required and there is no default implementation, an element lacking a discriminator cannot be resolved. Validate the input schema and raise an explicit error rather than guessing the subtype.

### 15.6. Type ID Not Matching the Registered Name

A value like `bank-transfer` does not automatically equal `bank_transfer`. Type IDs are contract values; keep names stable or support intentional aliases if compatibility is required.

### 15.7. Assuming a Collection-Level Type ID Determines Every Element

Every polymorphic object needs metadata under the chosen mechanism, unless the application explicitly models a different convention. A type ID outside an array does not automatically determine the subtype for every element without a custom format/deserializer.

## 16. Choosing Combinations by Data Structure

| Structure to Handle | Generic Type | Polymorphic Configuration |
|---|---|---|
| `List<PaymentMethod>` | `TypeReference` or `JavaType` for list | `@JsonTypeInfo` on `PaymentMethod` and subtype allowlist |
| `Map<String, PaymentMethod>` | `Map` key `String`, value `PaymentMethod` | Type ID inside each value object |
| `ApiEnvelope<PaymentMethod>` | `TypeReference`/`JavaType` for wrapper | Type ID inside `data` |
| `ApiEnvelope<List<PaymentMethod>>` | Wrapper holding collection with element type | Type ID for each element inside `data` |
| `Map<String, List<PaymentMethod>>` | `Map` value is a list of base type | Type ID for each payment method |
| Collection of unrelated types | Needs a common base type or explicit union model | Define type IDs and list of allowed subtypes |

When combining polymorphism with collections and generic types, keep the two layers of information distinct: generic types describe container structure and the declared element type; polymorphic type metadata determines the concrete subclass of each value. Use `TypeReference` or `JavaType` for `List`, `Map`, and nested wrappers; use `@JsonTypeInfo` paired with a subtype allowlist so Jackson selects the right implementation. For root collections or wrappers, provide the full type to `ObjectWriter` when needed to avoid losing generic information to type erasure. Keep type IDs logical, handle unknown subtypes explicitly, and do not enable arbitrary class instantiation for untrusted JSON. Doing so keeps JSON structures both flexible and strongly contracted in both reading and writing directions.
