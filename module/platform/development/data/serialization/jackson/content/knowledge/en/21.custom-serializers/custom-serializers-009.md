# Coordinating Custom Serializers with Polymorphic Type Information

When a Java property has a declared type that is an interface or superclass capable of holding multiple subclasses, Jackson needs a way to identify the subtype in order to deserialize JSON back into the actual concrete type. This mechanism is typically declared with `@JsonTypeInfo` and `@JsonSubTypes`, or an equivalent type resolver.

If the application also uses a custom serializer, that serializer must coordinate with the type metadata writing mechanism. A regular serializer only knows how to write an object's fields; a type serializer is responsible for writing the discriminator such as `kind = "card"`. If a serializer writes the whole object manually without handling type metadata, the JSON may lose its discriminator, contain duplicate discriminators, or break the structure Jackson expects when reading it back.

This lesson focuses on the boundary between those two responsibilities:

- **Custom serializer**: decides how a subtype's data is written.
- **Polymorphic type handling**: decides how the subtype is identified in JSON so the actual type can be restored during deserialization.

When both parts work together properly, Jackson can emit custom JSON formatting while preserving polymorphic type information.

## 1. Why must serializers coordinate with type metadata?

Suppose an application handles multiple payment methods:

~~~java
public interface PaymentMethod {
    String getReference();
}

public class CardPayment implements PaymentMethod {
    private String reference;
    private String lastFourDigits;
    private String network;

    public CardPayment() {
    }

    // Getters and setters.
}

public class BankTransfer implements PaymentMethod {
    private String reference;
    private String bankCode;
    private String accountNumber;

    public BankTransfer() {
    }

    // Getters and setters.
}
~~~

A class holding a payment method:

~~~java
public class PaymentRequest {
    private String requestId;
    private PaymentMethod method;

    public PaymentRequest() {
    }

    // Getters and setters.
}
~~~

The `method` property has declared type `PaymentMethod`, while the actual runtime object may be `CardPayment` or `BankTransfer`.

If only the subtype's fields are serialized, the JSON may contain properties like `lastFourDigits` or `bankCode`. However, when deserializing back to `PaymentMethod`, Jackson needs to know which concrete class to instantiate.

You can use a discriminator property:

~~~json
{
  "requestId": "REQ-100",
  "method": {
    "kind": "card",
    "reference": "PAY-001",
    "lastFourDigits": "4242",
    "network": "VISA"
  }
}
~~~

The value `kind` indicates that the `method` object is a `CardPayment`. If `method` is a `BankTransfer`, `kind` might be `bank-transfer`.

A custom serializer must preserve this structure. Writing the payment fields is performed by the serializer; writing the discriminator is performed by Jackson's `TypeSerializer`.

## 2. Declaring subtypes and discriminators

### 2.1. Using @JsonTypeInfo on the supertype

~~~java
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
public interface PaymentMethod {
    String getReference();
}
~~~

Key attributes:

| Component | Role |
|---|---|
| `use = Id.NAME` | Uses logical subtype names instead of Java class names |
| `include = As.PROPERTY` | Writes the discriminator as a property inside the JSON object |
| `property = "kind"` | Key name holding the type ID |
| `@JsonSubTypes` | Registers subtypes and their corresponding logical names |

The names `card` and `bank-transfer` are part of the JSON contract. They do not depend on package or Java class names. You can refactor `CardPayment` into another class while keeping `kind = "card"` as long as the mapping is maintained.

### 2.2. Using @JsonTypeName on subtypes

Instead of declaring all names in `@JsonSubTypes`, you can declare the logical name on each subtype:

~~~java
@JsonTypeName("card")
public class CardPayment implements PaymentMethod {
    // Fields and methods.
}
~~~

~~~java
@JsonTypeName("bank-transfer")
public class BankTransfer implements PaymentMethod {
    // Fields and methods.
}
~~~

Jackson still needs to know the valid subtypes through metadata, module registration, or a subtype resolver. `@JsonTypeName` names a subtype; it does not always auto-discover every subclass in the application.

### 2.3. JSON with type metadata

When writing a `CardPayment` through the `PaymentMethod` type, the desired JSON looks like:

~~~json
{
  "kind": "card",
  "reference": "PAY-001",
  "lastFourDigits": "4242",
  "network": "VISA"
}
~~~

When reading, Jackson uses `kind = card` to select `CardPayment`. If the discriminator is missing or unrecognized, deserialization can fail depending on configuration and default implementation settings.

## 3. What does a custom serializer normally write?

A custom serializer typically extends `StdSerializer` or `JsonSerializer`. Example serializer for `CardPayment`:

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;

public class CardPaymentSerializer extends StdSerializer<CardPayment> {

    public CardPaymentSerializer() {
        super(CardPayment.class);
    }

    @Override
    public void serialize(
            CardPayment value,
            JsonGenerator gen,
            SerializerProvider provider
    ) throws IOException {

        gen.writeStartObject();
        writeFields(value, gen);
        gen.writeEndObject();
    }

    private void writeFields(CardPayment value, JsonGenerator gen)
            throws IOException {

        gen.writeStringField("reference", value.getReference());
        gen.writeStringField("lastFourDigits", value.getLastFourDigits());
        gen.writeStringField("network", value.getNetwork());
    }
}
~~~

The `serialize()` method creates a JSON object and writes the business fields. Without polymorphic type handling, the output only contains `reference`, `lastFourDigits`, and `network`.

However, when the serializer is used for a type configured with `@JsonTypeInfo`, Jackson can call `serializeWithType()` so the serializer writes the data along with type metadata. This is what must be handled.

## 4. Role of serializeWithType()

In Jackson, a serializer has two distinct responsibilities:

- `serialize()`: writes the value's representation when polymorphic type metadata is not needed at that position.
- `serializeWithType()`: writes the value's representation in a context that requires type metadata.

If a custom serializer only overrides `serialize()` without supporting `serializeWithType()`, it may fail when Jackson needs to write type information. Depending on the Jackson version and serializer base class, the default call may throw an exception stating the serializer does not support polymorphic type handling.

In modern Jackson, the implementation typically uses `WritableTypeId` with `TypeSerializer`:

~~~java
@Override
public void serializeWithType(
        CardPayment value,
        JsonGenerator gen,
        SerializerProvider provider,
        TypeSerializer typeSer
) throws IOException {

    WritableTypeId typeId = typeSer.writeTypePrefix(
            gen,
            typeSer.typeId(value, JsonToken.START_OBJECT)
    );

    writeFields(value, gen);

    typeSer.writeTypeSuffix(gen, typeId);
}
~~~

Additional imports:

~~~java
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.type.WritableTypeId;
import com.fasterxml.jackson.databind.jsontype.TypeSerializer;
~~~

`TypeSerializer` writes the opening and closing wrappers containing type metadata. With `As.PROPERTY`, the prefix can write the `kind` discriminator into the object. The custom serializer simply writes `CardPayment`'s fields between the prefix and suffix.

### 4.1. Why should you not write kind manually inside writeFields()?

Do not write:

~~~java
private void writeFields(CardPayment value, JsonGenerator gen)
        throws IOException {

    gen.writeStringField("kind", "card");
    gen.writeStringField("reference", value.getReference());
}
~~~

when `TypeSerializer` is also managing the `kind` discriminator.

If both the serializer and `TypeSerializer` write `kind`, the output can contain duplicate properties or type metadata that disagrees with the subtype resolver. If the type ID changes in configuration, a hardcoded `"card"` string can also drift from the actual mapping.

Let `TypeSerializer` write the type ID. The custom serializer should only write subtype-specific data.

### 4.2. Do not open the object twice inside serializeWithType()

In ordinary `serialize()`, the serializer itself calls `writeStartObject()` and `writeEndObject()`.

In `serializeWithType()`, `TypeSerializer` already manages the prefix/suffix for the object. Therefore, `writeFields()` must only write the inner fields—it must not call `writeStartObject()` or `writeEndObject()`.

Structural corruption can occur if:
- `TypeSerializer` opens the object.
- The serializer opens the object a second time.
- The serializer closes the object before `TypeSerializer` writes the suffix.

Extract the shared field-writing logic into a helper method that does not manage object braces.

## 5. Complete serializer example with polymorphic support

~~~java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.type.WritableTypeId;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.jsontype.TypeSerializer;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;

public class CardPaymentSerializer extends StdSerializer<CardPayment> {

    public CardPaymentSerializer() {
        super(CardPayment.class);
    }

    @Override
    public void serialize(
            CardPayment value,
            JsonGenerator gen,
            SerializerProvider provider
    ) throws IOException {

        gen.writeStartObject();
        writeFields(value, gen);
        gen.writeEndObject();
    }

    @Override
    public void serializeWithType(
            CardPayment value,
            JsonGenerator gen,
            SerializerProvider provider,
            TypeSerializer typeSer
    ) throws IOException {

        WritableTypeId typeId = typeSer.writeTypePrefix(
                gen,
                typeSer.typeId(value, JsonToken.START_OBJECT)
        );

        writeFields(value, gen);

        typeSer.writeTypeSuffix(gen, typeId);
    }

    private void writeFields(CardPayment value, JsonGenerator gen)
            throws IOException {

        gen.writeStringField("reference", value.getReference());
        gen.writeStringField("lastFourDigits", value.getLastFourDigits());
        gen.writeStringField("network", value.getNetwork());
    }
}
~~~

With the `card` subtype mapping declared, output serialized through `PaymentMethod` looks like:

~~~json
{
  "kind": "card",
  "reference": "PAY-001",
  "lastFourDigits": "4242",
  "network": "VISA"
}
~~~

If a custom serializer is also used for `BankTransfer`, that serializer must likewise implement `serializeWithType()` following the same principle: `TypeSerializer` writes the discriminator, and the serializer writes the subtype's own fields.

### 5.1. A serializer should not be responsible for choosing subtypes

`CardPaymentSerializer` only knows how to write `CardPayment`. It should not inspect a `PaymentMethod` object and guess whether it is `CardPayment` or `BankTransfer`.

Selecting the serializer for a runtime subtype belongs to Jackson's serializer lookup. Writing the discriminator belongs to `TypeSerializer` and polymorphic type configuration. Keeping these responsibilities separate keeps each serializer simple and avoids repeating type-dispatch logic across many places.

## 6. Registering the custom serializer

You can register the serializer via annotation on the subtype:

~~~java
@JsonSerialize(using = CardPaymentSerializer.class)
public class CardPayment implements PaymentMethod {
    // Fields and methods.
}
~~~

Or register via a module:

~~~java
SimpleModule module = new SimpleModule();

module.addSerializer(
        CardPayment.class,
        new CardPaymentSerializer()
);

ObjectMapper mapper = JsonMapper.builder()
        .addModule(module)
        .build();
~~~

Common imports:

~~~java
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;
~~~

Annotations are appropriate when the class is under the application's control and the serializer is a rule tied directly to the model. Modules are appropriate when the class belongs to a third-party library, source cannot be modified, or you want mapping configuration centralized in one place.

Choose one clear registration approach. Avoid declaring competing serializers for the same subtype unless you clearly understand precedence among annotations, modules, and serializer factories in your Jackson version.

## 7. Deserialization: discriminator selects subtype first, deserializer processes data afterward

A custom serializer determines how JSON is written. When reading, Jackson must handle two steps:

1. Use the discriminator to select the concrete class.
2. Use the appropriate deserializer to instantiate and populate that class.

If the subtypes are ordinary POJOs, Jackson can use the default `BeanDeserializer` to read fields. You do not necessarily have to write a custom deserializer solely because you wrote a custom serializer.

For example:

~~~java
PaymentMethod method = mapper.readValue(
        """
        {
          "kind": "card",
          "reference": "PAY-001",
          "lastFourDigits": "4242",
          "network": "VISA"
        }
        """,
        PaymentMethod.class
);
~~~

With `@JsonTypeInfo` and proper subtype mapping, the result is a `CardPayment`.

~~~java
assert method instanceof CardPayment;
~~~

A custom serializer may shorten, rename, or transform output. Still, the emitted JSON must follow a schema the deserializer can understand. If the serializer writes `lastFourDigits` as `maskedPan`, the POJO subtype needs an annotation or custom deserializer to read `maskedPan` correspondingly.

## 8. When a subtype needs a custom deserializer

If a subtype's JSON has a special structure, you can write a deserializer for the concrete subtype itself.

For example, card JSON uses a nested object:

~~~json
{
  "kind": "card",
  "reference": "PAY-001",
  "card": {
    "last4": "4242",
    "brand": "VISA"
  }
}
~~~

Custom deserializer for `CardPayment`:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;

public class CardPaymentDeserializer
        extends StdDeserializer<CardPayment> {

    public CardPaymentDeserializer() {
        super(CardPayment.class);
    }

    @Override
    public CardPayment deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {

        JsonNode root = parser.getCodec().readTree(parser);
        JsonNode card = root.path("card");

        CardPayment result = new CardPayment();
        result.setReference(root.path("reference").asText());
        result.setLastFourDigits(card.path("last4").asText());
        result.setNetwork(card.path("brand").asText());

        return result;
    }
}
~~~

Register on the subtype:

~~~java
@JsonDeserialize(using = CardPaymentDeserializer.class)
public class CardPayment implements PaymentMethod {
    // Fields and getters/setters.
}
~~~

Or use `SimpleModule`:

~~~java
SimpleModule module = new SimpleModule();

module.addDeserializer(
        CardPayment.class,
        new CardPaymentDeserializer()
);
~~~

Jackson still needs type metadata on the supertype to know to dispatch to `CardPayment`. Once the subtype is chosen, `CardPayment`'s deserializer handles its custom structure.

Inside a custom deserializer, validate required nodes, nulls, and data types per the contract. Do not blindly call `asText()` if missing fields or wrong types must raise an error.

### 8.1. Why attach custom deserializers to subtypes?

If a custom deserializer is attached directly to the base type `PaymentMethod` and reads the entire JSON manually, it can accidentally replace or bypass the polymorphic type resolution Jackson normally runs for that base type.

A more controllable pattern is:
- Put `@JsonTypeInfo` on the base type.
- Register valid subtypes.
- Put custom deserializers on individual subtypes needing special handling.
- Let the type resolver select the subtype before the concrete deserializer reads the content.

If a custom deserializer truly must sit on the base type, its implementation must coordinate explicitly with `TypeDeserializer` and `deserializeWithType`. Do not read the discriminator using ad-hoc logic while Jackson also runs a separate type resolver.

## 9. Choosing the appropriate type metadata style

Jackson supports several ways to include type IDs in JSON:

| Inclusion style | Representation | Conceptual example |
|---|---|---|
| `As.PROPERTY` | Discriminator inside the object | `{"kind":"card","reference":"..."}` |
| `As.EXISTING_PROPERTY` | Reuses a property already in the model | `{"kind":"card","reference":"..."}` |
| `As.WRAPPER_OBJECT` | Subtype name wraps the object | `{"card":{"reference":"..."}}` |
| `As.WRAPPER_ARRAY` | Type ID and value inside an array | `["card",{"reference":"..."}]` |
| `As.EXTERNAL_PROPERTY` | Discriminator sits alongside the polymorphic property | `{"method":{...},"methodType":"card"}` |

`As.PROPERTY` is usually readable and fits APIs well. `As.EXISTING_PROPERTY` can be useful when the model already has a `kind` field and the application wants that field to act as ordinary data as well. When using a custom serializer, understand that `TypeSerializer` writes prefixes/suffixes according to the chosen inclusion mode.

A serializer that hardcodes assumptions that a JSON object always starts with a curly brace may be incompatible with `WRAPPER_ARRAY` or `WRAPPER_OBJECT`. Let `TypeSerializer` manage outer wrappers instead of hardcoding discriminators.

## 10. Do not write the discriminator twice

A common mistake is configuring `@JsonTypeInfo` while also manually writing a `kind` field inside the custom serializer.

For instance, the serializer writes:

~~~java
gen.writeStringField("kind", "card");
~~~

While `TypeSerializer` also writes `kind` from the subtype resolver.

This can produce output with duplicate properties or unexpected parser behavior. A JSON object with duplicate keys is a poor contract because different parsers handle duplicate keys differently.

Rules:
- `TypeSerializer` manages the discriminator when Jackson calls `serializeWithType()`.
- The custom serializer writes business properties.
- If the type ID should come from an existing field, configure `@JsonTypeInfo` accordingly (such as `As.EXISTING_PROPERTY`), and ensure the model/serializer writes that field exactly once.
- Do not hardcode type IDs in multiple places.

## 11. Declared types affect whether Jackson requires type metadata

Consider two calls:

~~~java
CardPayment card = new CardPayment();
PaymentMethod method = card;
~~~

Serializing through the supertype:

~~~java
String polymorphicJson = mapper
        .writerFor(PaymentMethod.class)
        .writeValueAsString(method);
~~~

The writer type is `PaymentMethod`, so polymorphic type handling for the base type is applied as configured.

Serializing through the concrete type:

~~~java
String concreteJson = mapper
        .writerFor(CardPayment.class)
        .writeValueAsString(card);
~~~

Different declared type contexts can affect how Jackson selects serializers and applies type metadata. If the JSON is a polymorphic contract, test the exact invocation paths used by the application: root values, wrapper properties, collections, or maps.

Do not only test serializing an object via its concrete type and assume a base-typed API property produces identical output.

## 12. Polymorphic type handling in collections

A collection can hold multiple subtypes:

~~~java
public class Checkout {
    private List<PaymentMethod> methods;

    public Checkout() {
    }

    public List<PaymentMethod> getMethods() {
        return methods;
    }

    public void setMethods(List<PaymentMethod> methods) {
        this.methods = methods;
    }
}
~~~

Example data:

~~~java
Checkout checkout = new Checkout();
checkout.setMethods(List.of(
        new CardPayment("PAY-001", "4242", "VISA"),
        new BankTransfer("PAY-002", "VCB", "123456")
));
~~~

JSON carries a discriminator on each element:

~~~json
{
  "methods": [
    {
      "kind": "card",
      "reference": "PAY-001",
      "lastFourDigits": "4242",
      "network": "VISA"
    },
    {
      "kind": "bank-transfer",
      "reference": "PAY-002",
      "bankCode": "VCB",
      "accountNumber": "123456"
    }
  ]
}
~~~

Each subtype can use its own serializer, but each serializer must support `serializeWithType()` if Jackson requires type metadata at the element position.

When deserializing, the generic type `List<PaymentMethod>` tells Jackson that the declared element type is `PaymentMethod`; each element's discriminator selects `CardPayment` or `BankTransfer`.

## 13. Using SimpleModule for both serializers and deserializers

Subtype serializers and deserializers can be registered in the same module:

~~~java
SimpleModule paymentModule = new SimpleModule("payment-module");

paymentModule.addSerializer(
        CardPayment.class,
        new CardPaymentSerializer()
);

paymentModule.addSerializer(
        BankTransfer.class,
        new BankTransferSerializer()
);

paymentModule.addDeserializer(
        CardPayment.class,
        new CardPaymentDeserializer()
);

paymentModule.addDeserializer(
        BankTransfer.class,
        new BankTransferDeserializer()
);

ObjectMapper mapper = JsonMapper.builder()
        .addModule(paymentModule)
        .build();
~~~

Subtype mappings must still be declared on the base type or registered via an appropriate subtype mechanism. The module supplies serializers/deserializers; it does not automatically replace all subtype metadata unless the application also configures a type resolver.

For classes outside the application's control, modules are a useful extension mechanism because no source model annotations need editing.

## 14. Security when deserializing polymorphic types

A discriminator is input data that can influence which class gets instantiated. For JSON arriving from clients or external systems, restrict allowed subtypes.

Prefer:
- `JsonTypeInfo.Id.NAME` with logical subtype names.
- An explicitly registered list of subtypes.
- Stable, controlled type IDs.
- Rejecting unknown type IDs unless there is a safe fallback.
- Custom deserializers that only construct subtypes permitted by the application.

Avoid enabling unrestricted default typing for untrusted data. In particular, never allow arbitrary payloads to specify full Java class names and instruct Jackson to instantiate them.

Custom serializers do not solve security issues on the read path. Deserialization must still validate type IDs, schemas, and incoming data.

## 15. Common pitfalls when combining custom serializers and polymorphism

| Symptom | Common cause | Resolution |
|---|---|---|
| Missing discriminator | Serializer only implements `serialize()` | Implement `serializeWithType()` |
| Error that serializer does not support type IDs | Serializer does not handle polymorphic calls | Use `TypeSerializer` prefix/suffix |
| Duplicate `kind` in JSON | Serializer writes `kind` manually while `TypeSerializer` also writes it | Let a single mechanism manage the discriminator |
| Malformed nested JSON objects | Calling `writeStartObject()`/`writeEndObject()` inside prefix/suffix | Extract a field-writing helper |
| Subtype not found when reading | Type ID unregistered or misspelled | Check `@JsonSubTypes`/`@JsonTypeName`/module |
| Reading into base type fails | Base is interface/abstract and lacks type metadata | Configure a type resolver or pass concrete type |
| Custom deserializer not called as expected | Attached to base type and conflicts with type resolution | Attach to concrete subtype or coordinate with `TypeDeserializer` |
| Root output differs from property output | Writer/static types differ | Test root and properties under actual declared types |
| Unknown `kind` fails | Discriminator not in subtype allowlist | Define a fallback or reject intentionally |

## 16. Testing serializers and type metadata together

Checking only that JSON contains the right fields is not enough. You must verify the discriminator and the actual restored type after reading back.

### 16.1. Testing serialization

~~~java
@Test
void writesSubtypeFieldsAndTypeId() throws Exception {
    PaymentMethod method =
            new CardPayment("PAY-001", "4242", "VISA");

    String json = mapper
            .writerFor(PaymentMethod.class)
            .writeValueAsString(method);

    JsonNode root = mapper.readTree(json);

    assertEquals("card", root.path("kind").asText());
    assertEquals("PAY-001", root.path("reference").asText());
    assertEquals("4242", root.path("lastFourDigits").asText());
    assertEquals("VISA", root.path("network").asText());
}
~~~

The test verifies:
- The type ID is present.
- Fields written by the custom serializer are present.
- The type ID is not written twice.
- Output has a valid object structure.

### 16.2. Testing deserialization

~~~java
@Test
void readsCardSubtypeFromTypeId() throws Exception {
    String json = """
            {
              "kind": "card",
              "reference": "PAY-001",
              "lastFourDigits": "4242",
              "network": "VISA"
            }
            """;

    PaymentMethod method =
            mapper.readValue(json, PaymentMethod.class);

    assertInstanceOf(CardPayment.class, method);
    assertEquals("PAY-001", method.getReference());

    CardPayment card = (CardPayment) method;
    assertEquals("4242", card.getLastFourDigits());
}
~~~

The test verifies that the discriminator selects the right subtype and the deserializer restores the data.

### 16.3. Round-trip testing

~~~java
@Test
void roundTripsCustomPolymorphicSerializer() throws Exception {
    PaymentMethod original =
            new CardPayment("PAY-001", "4242", "VISA");

    String json = mapper
            .writerFor(PaymentMethod.class)
            .writeValueAsString(original);

    PaymentMethod restored =
            mapper.readValue(json, PaymentMethod.class);

    assertInstanceOf(CardPayment.class, restored);
    assertEquals(original.getReference(), restored.getReference());

    CardPayment restoredCard = (CardPayment) restored;
    assertEquals("4242", restoredCard.getLastFourDigits());
    assertEquals("VISA", restoredCard.getNetwork());
}
~~~

Round-trip tests are valuable because serializer and deserializer must agree on property names, data types, and discriminators. One direction passing does not guarantee the reverse direction is also right.

### 16.4. Testing unknown type IDs

~~~java
@Test
void rejectsUnknownPaymentType() {
    String json = """
            {
              "kind": "crypto-wallet",
              "reference": "PAY-999"
            }
            """;

    assertThrows(
            JsonProcessingException.class,
            () -> mapper.readValue(json, PaymentMethod.class)
    );
}
~~~

If the system defines a default subtype or custom unknown handler, test the published fallback behavior rather than expecting an exception.

## 17. API differences across Jackson versions

The type serializer API has evolved across Jackson versions. Modern versions use `WritableTypeId` and the `writeTypePrefix()`/`writeTypeSuffix()` pair. Older code may show methods like `writeTypePrefixForObject()` or `writeTypeSuffixForObject()`, which have been replaced/deprecated in newer versions.

Before copying examples:
- Check the `jackson-databind` and `jackson-core` versions selected by your dependency management.
- Keep Jackson modules on the same compatible release line.
- Check `TypeSerializer` signatures for your exact version.
- Run both root serialization and collection serialization tests.
- Do not mix old-API snippet code with newer dependencies without checking compilation.

If a project uses modern Jackson 2.x, `WritableTypeId` is the clear way to express type prefix/suffix handling. For Jackson 3.x, check package/API changes in the specific version's documentation.

## 18. Practical design process

When needing custom serializers for a polymorphic hierarchy, follow this sequence:

1. Identify the base type exposed by the property or API.
2. List the subtypes allowed to appear.
3. Choose stable type IDs, such as `card` or `bank-transfer`.
4. Declare `@JsonTypeInfo` and subtype mappings.
5. Write serializers for each subtype needing a custom representation.
6. Implement both `serialize()` and `serializeWithType()`.
7. Let `TypeSerializer` manage the discriminator; the custom serializer only writes data fields.
8. If custom deserializers are needed, attach them to concrete subtypes and keep type resolution on the base type.
9. Register serializers/deserializers consistently via annotations or a module.
10. Test root values, base-typed properties, collections, unknown type IDs, and round-trips.
11. Inspect actual JSON to make sure the discriminator appears exactly once.
12. Restrict subtypes allowed when deserializing untrusted sources.

## 19. Key takeaways

- A declared base class/interface does not tell Jackson which concrete subtype to instantiate when reading JSON.
- `@JsonTypeInfo` and subtype mapping supply the discriminator so Jackson can pick the actual type.
- Custom serializers write the subtype's representation.
- When polymorphic type metadata is required, serializers must support `serializeWithType()`.
- `TypeSerializer.writeTypePrefix()`/`writeTypeSuffix()` manage the outer wrapper and discriminator.
- Do not manually write the discriminator again if `TypeSerializer` is already managing it.
- Shared field-writing helpers should not open/close objects inside `serializeWithType()`.
- Custom deserializers on subtypes can handle special schemas after the type resolver has picked the concrete type.
- `TypeReference` preserves collection generic types but does not replace per-element subtype discriminators.
- Prefer logical type names and subtype allowlists when reading untrusted data.
- Test serialization, deserialization, and round-trips using the exact declared types your application uses.

Coordinating custom serializers with polymorphic type information requires both parts to follow one JSON contract. The type resolver identifies which subtype an object belongs to; `TypeSerializer` writes the discriminator; the custom serializer writes the subtype's own fields. On the reading side, the discriminator chooses the concrete class and the corresponding deserializer restores the data. When responsibilities are cleanly separated and both directions are tested, applications can customize JSON while keeping the ability to restore concrete runtime types.
