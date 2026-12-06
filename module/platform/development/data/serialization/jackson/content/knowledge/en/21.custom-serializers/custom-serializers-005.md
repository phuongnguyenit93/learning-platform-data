# Reusing Standard Serializers for Inner Components

When writing a custom serializer for a Java class, an application often only needs to change how a few parts of the object are represented. The remaining parts should still be serialized according to rules Jackson already knows: getters, annotations, naming strategies, modules, registered custom serializers, and generic type handling.

Jackson provides `SerializerProvider` so a custom serializer can delegate serialization of child values to appropriate serializers. Instead of rewriting logic for every field, you can use `defaultSerializeValue()` or `defaultSerializeField()` to reuse standard serializers under the same `ObjectMapper` configuration.

This technique lets the custom serializer focus on special formatting while preserving consistent behavior for nested objects, collections, maps, date/time types, and types that already have their own serializers.

## 1. Custom serializers do not need to serialize every field manually

Suppose an invoice has these components:

```java
public class Invoice {
    private String number;
    private Customer customer;
    private List<InvoiceLine> lines;
    private Money total;

    // Constructor, getters and setters
}
```

Jackson already knows how to serialize `Customer`, `InvoiceLine`, `List`, and `Money` via default serializers or application-registered serializers. If the custom serializer for `Invoice` only wants to rename fields, add metadata, or alter the outer structure, there is no need to rewrite how each nested object is serialized.

A custom serializer typically opens the object, writes the fields it controls, and delegates nested values to `SerializerProvider`:

```java
public class InvoiceSerializer extends StdSerializer<Invoice> {
    public InvoiceSerializer() {
        super(Invoice.class);
    }

    @Override
    public void serialize(
            Invoice value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("invoice_number", value.getNumber());

        provider.defaultSerializeField("customer", value.getCustomer(), generator);
        provider.defaultSerializeField("items", value.getLines(), generator);
        provider.defaultSerializeField("total", value.getTotal(), generator);

        generator.writeEndObject();
    }
}
```

Here the serializer explicitly decides the field name `invoice_number`, while `customer`, `items`, and `total` are serialized using Jackson's active mechanisms. If `Money` has a custom serializer, that serializer is still invoked when writing `total`.

## 2. Role of SerializerProvider

`SerializerProvider` is the serialization context Jackson passes into a custom serializer. It provides serializer lookup, null handling, contextualization, and settings associated with the current serialization pass.

Common responsibilities:

- Finding the serializer for the Java type of a value to be written.
- Using serializers registered in modules or built by Jackson via introspection.
- Applying serializers for nested element types in collections, maps, or nested objects.
- Writing null values with the appropriate null serializer.
- Providing APIs so a custom serializer never has to manage another `ObjectMapper`.

Jackson passes the provider into `serialize()`:

```java
@Override
public void serialize(
        Invoice value,
        JsonGenerator generator,
        SerializerProvider provider) throws IOException {
    // Use generator and provider here
}
```

Use the exact provider passed in. It belongs to the active serialization context and knows all serializers, modules, mix-ins, and settings configured on the mapper.

## 3. Two commonly used delegation APIs

### 3.1. defaultSerializeValue()

`defaultSerializeValue(value, generator)` serializes a value at the generator's current position. It does not write a field name; the caller must ensure the generator is expecting a JSON value.

```java
generator.writeFieldName("customer");
provider.defaultSerializeValue(value.getCustomer(), generator);
```

If `customer` is a POJO, Jackson finds the serializer matching its runtime type. If it is a collection, Jackson uses the collection serializer and element serializers. If it is a type with a registered custom serializer, that custom serializer is invoked.

This method is useful when code needs exact control over when the field name is written or when writing an element inside an array.

### 3.2. defaultSerializeField()

`defaultSerializeField(fieldName, value, generator)` writes a field name and then serializes the corresponding value:

```java
provider.defaultSerializeField("customer", value.getCustomer(), generator);
```

Conceptually, this is equivalent to:

```java
generator.writeFieldName("customer");
provider.defaultSerializeValue(value.getCustomer(), generator);
```

This API is concise when a custom serializer is writing an object and wants to delegate both the field name and value.

### 3.3. Quick comparison

| API | Writes field name? | Writes value? | Use case |
|---|---|---|---|
| `defaultSerializeValue(value, gen)` | No | Yes | Write a value at the current position, e.g., inside an array or after `writeFieldName()` |
| `defaultSerializeField(name, value, gen)` | Yes | Yes | Write a complete property inside an object |
| `defaultSerializeNull(gen)` | No | Writes JSON `null` | Write explicit null at a value position |

Do not call `defaultSerializeField()` when the generator is inside an array and not expecting a field name. Inside an array, every element is a JSON value; use `defaultSerializeValue()`.

## 4. Complete example: custom serializer changing only the outer structure

Suppose the nested types have ordinary getters and setters:

```java
public class Customer {
    private long id;
    private String name;

    public long getId() { return id; }
    public void setId(long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}

public class InvoiceLine {
    private String sku;
    private int quantity;

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }
    public int getQuantity() { return quantity; }
    public void setQuantity(int quantity) { this.quantity = quantity; }
}

public class Invoice {
    private String number;
    private Customer customer;
    private List<InvoiceLine> lines;

    // Getters and setters
}
```

Custom serializer:

```java
public class InvoiceSerializer extends StdSerializer<Invoice> {
    public InvoiceSerializer() {
        super(Invoice.class);
    }

    @Override
    public void serialize(
            Invoice value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("type", "invoice");
        generator.writeStringField("number", value.getNumber());

        provider.defaultSerializeField("bill_to", value.getCustomer(), generator);
        provider.defaultSerializeField("line_items", value.getLines(), generator);

        generator.writeEndObject();
    }
}
```

Registering the serializer:

```java
SimpleModule module = new SimpleModule("invoice-module");
module.addSerializer(Invoice.class, new InvoiceSerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

When serializing `Invoice`, the custom serializer controls the names `type`, `number`, `bill_to`, and `line_items`. The fields inside `Customer` and each `InvoiceLine` are still processed by their respective serializers.

The JSON looks like:

```json
{
  "type": "invoice",
  "number": "INV-2026-001",
  "bill_to": {
    "id": 25,
    "name": "An"
  },
  "line_items": [
    {
      "sku": "BOOK-01",
      "quantity": 2
    }
  ]
}
```

If `Customer` later changes naming strategy or gains annotations, `Invoice`'s serializer does not need to know those details. It simply delegates child values to the provider.

## 5. Reusing custom serializers registered for child types

"Standard serializer" here does not strictly mean a Jackson-generated default serializer. It can also be an application custom serializer registered in the same mapper.

For example, `Money` has its own JSON format:

```java
public class Money {
    private BigDecimal amount;
    private String currency;

    public Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() { return amount; }
    public String getCurrency() { return currency; }
}
```

Custom serializer for `Money`:

```java
public class MoneySerializer extends StdSerializer<Money> {
    public MoneySerializer() {
        super(Money.class);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeNumberField("amount", value.getAmount());
        generator.writeStringField("currency", value.getCurrency());
        generator.writeEndObject();
    }
}
```

Register both serializers:

```java
SimpleModule module = new SimpleModule("billing-module");
module.addSerializer(Money.class, new MoneySerializer());
module.addSerializer(Invoice.class, new InvoiceSerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

When `InvoiceSerializer` calls:

```java
provider.defaultSerializeField("total", value.getTotal(), generator);
```

the provider finds the registered `MoneySerializer` and uses it for the `total` property. The output can be:

```json
{
  "total": {
    "amount": 125.50,
    "currency": "USD"
  }
}
```

Thus, an outer custom serializer can compose with multiple inner serializers according to the mapper's configuration.

## 6. Reusing serializers for collections, arrays, and Maps

When a property is a collection or map, delegating the entire container is usually sufficient:

```java
provider.defaultSerializeField("items", value.getItems(), generator);
provider.defaultSerializeField("attributes", value.getAttributes(), generator);
```

Jackson selects the serializer for the container type and continues selecting appropriate serializers for each element or value.

### 6.1. Collections containing POJOs

```java
List<InvoiceLine> lines = value.getLines();
provider.defaultSerializeField("items", lines, generator);
```

Jackson writes a JSON array and serializes each `InvoiceLine`. If `InvoiceLine` has a custom serializer, that serializer is called for each element.

If you need per-element control, you can write the array manually while still delegating each value:

```java
generator.writeArrayFieldStart("items");
for (InvoiceLine line : value.getLines()) {
    provider.defaultSerializeValue(line, generator);
}
generator.writeEndArray();
```

This is useful when you want to filter out certain elements based on business rules or insert extra values into the array. If no such requirement exists, serializing the whole collection with `defaultSerializeField()` is more concise.

### 6.2. Maps containing objects

You can delegate the whole map:

```java
provider.defaultSerializeField("metadata", value.getMetadata(), generator);
```

Jackson uses the map serializer and the serializer for each value. If you want to write the map in a custom order or structure, you can iterate over entries:

```java
generator.writeObjectFieldStart("metadata");
for (Map.Entry<String, Object> entry : value.getMetadata().entrySet()) {
    generator.writeFieldName(entry.getKey());
    provider.defaultSerializeValue(entry.getValue(), generator);
}
generator.writeEndObject();
```

Ensure map keys are valid for JSON objects. JSON objects use string property names; Jackson has dedicated key serializers for map keys when serializing the entire map.

### 6.3. Java arrays

Arrays can also be delegated directly:

```java
provider.defaultSerializeField("scores", value.getScores(), generator);
```

Jackson writes an array and serializes each element according to its type. There is no need to loop over the array manually unless you want to alter the structure or filtering policy.

## 7. Null and omission policies for inner components

`defaultSerializeValue()` and `defaultSerializeField()` handle null through the provider's null serializer. When the value is null, the typical result is JSON `null`.

```java
provider.defaultSerializeField("customer", value.getCustomer(), generator);
```

If `getCustomer()` returns null, the output normally includes `"customer": null`.

If the contract requires omitting the field when null, the custom serializer must check before writing:

```java
if (value.getCustomer() != null) {
    provider.defaultSerializeField("customer", value.getCustomer(), generator);
}
```

Similarly, you can omit empty collections:

```java
if (value.getLines() != null && !value.getLines().isEmpty()) {
    provider.defaultSerializeField("items", value.getLines(), generator);
}
```

### 7.1. Do not assume @JsonInclude on parent fields applies automatically

When a custom serializer writes fields manually, it takes over deciding which fields are written. `@JsonInclude` placed on a parent bean's property is normally enforced by the standard bean serializer when that serializer processes the property. If a custom serializer bypasses the bean serializer and calls `defaultSerializeField()` directly, do not assume property-level annotations on the parent field will automatically apply as they would in the bean serializer.

For example:

```java
public class Invoice {
    @JsonInclude(JsonInclude.Include.NON_NULL)
    private Customer customer;
}
```

If `InvoiceSerializer` unconditionally calls:

```java
provider.defaultSerializeField("customer", value.getCustomer(), generator);
```

then the custom serializer code is explicitly writing the field. To omit null fields reliably inside a custom serializer, check for null and write only when appropriate.

Annotations on nested objects, such as `@JsonInclude` placed on properties inside `Customer`, are still processed when the provider invokes `Customer`'s standard serializer.

## 8. Preserving child serializers with polymorphic type information

A nested object may be serialized polymorphically. For example:

```java
public abstract class PaymentMethod {
}

public class CardPayment extends PaymentMethod {
    private String last4;
    // Getters and setters
}

public class BankTransfer extends PaymentMethod {
    private String iban;
    // Getters and setters
}
```

The base type configures type information:

```java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = BankTransfer.class, name = "bank")
})
public abstract class PaymentMethod {
}
```

The invoice custom serializer only needs to delegate:

```java
provider.defaultSerializeField("payment", value.getPaymentMethod(), generator);
```

The provider uses the serializer matching the runtime value and configured type information. If direct control over a typed serializer is needed, the provider has `findTypedValueSerializer()`; however, for most custom serializers, `defaultSerializeValue()` or `defaultSerializeField()` is less error-prone.

Do not manually look up a subtype's plain serializer and assume type IDs will be written. When looking up a serializer yourself and calling `serialize()` directly, you can bypass the typed serializer/type serializer Jackson uses to add the discriminator. Prefer default delegation APIs if you want to preserve polymorphic behavior.

## 9. Contextual serializers and property-specific metadata

A serializer can depend on the property it is serializing. For example, the same `Money` type might need minor units on one property and rounded formatting on another. Jackson supports contextual serializers so a serializer can receive property metadata.

When a parent custom serializer calls `provider.defaultSerializeField("total", value.getTotal(), generator)`, the provider finds a serializer based on the value's runtime type and the active serialization context. However, manual field-writing code does not automatically carry all `BeanProperty` metadata that the standard bean serializer would use, such as `@JsonSerialize(using = ...)` placed only on the parent class's property.

If you need to honor a property-specific serializer or converter, you can:

- Let the standard bean serializer handle that property instead of writing the field manually.
- Design the custom serializer to inspect property metadata and contextualize the child serializer appropriately.
- Use `SerializerProvider.findValueSerializer(type, property)` or `findTypedValueSerializer(...)` when you genuinely need the serializer bound to a `BeanProperty`.

Invoking serializers directly requires careful handling of typed serialization and nulls. Do not use manual serializer lookup APIs merely to replace a simple `defaultSerializeField()` call.

## 10. Manual serializer lookup for advanced control

`SerializerProvider` exposes serializer lookup APIs. For example:

```java
JsonSerializer<Object> serializer = provider.findValueSerializer(
    value.getCustomer().getClass()
);

serializer.serialize(value.getCustomer(), generator, provider);
```

This is a minimal example for a non-null value. It is useful when a custom serializer needs to hold a serializer reference for repeated calls or run logic before/after invoking the serializer.

However, calling `JsonSerializer.serialize()` directly does not automatically handle all cases the way default delegation APIs do. You must handle nulls yourself, and if the type requires polymorphic type IDs, you must use an appropriate typed serializer. When a serializer with type information is needed:

```java
JsonSerializer<Object> serializer = provider.findTypedValueSerializer(
    value.getCustomer().getClass(),
    true,
    null
);

serializer.serialize(value.getCustomer(), generator, provider);
```

Overloads can accept `JavaType` and `BeanProperty` to describe generic types or property context. Use them when actually required; if you just want to serialize a child object under the current mapper, `defaultSerializeValue()` is clearer and safer.

## 11. Avoid creating a new ObjectMapper inside a custom serializer

A common mistake is instantiating a new mapper each time a child object is serialized:

```java
@Override
public void serialize(
        Invoice value,
        JsonGenerator generator,
        SerializerProvider provider) throws IOException {

    ObjectMapper mapper = new ObjectMapper();
    mapper.writeValue(generator, value.getCustomer());
}
```

This approach has several issues:

- The new mapper may lack modules registered in the application.
- Naming strategies, mix-ins, custom serializers, and inclusion configs may differ.
- Repeated mapper initialization incurs unnecessary cost.
- Easy to trigger recursion if the new mapper also uses the serializer of the type being handled.
- Can complicate output control and exception handling.

Use instead:

```java
provider.defaultSerializeValue(value.getCustomer(), generator);
```

The provider belongs to the exact mapper serializing `Invoice`, so child objects are processed under the same configuration.

## 12. Avoid recursion when serializing the current type

Suppose a custom serializer handles `Invoice`. The following is wrong:

```java
provider.defaultSerializeValue(value, generator);
```

`value` is still an `Invoice`, so the provider looks up `InvoiceSerializer` again. The serializer calls `defaultSerializeValue(value, generator)` again, creating an infinite recursive loop until a stack overflow or related error occurs.

Inside a custom serializer, delegate **inner components** such as `Customer`, `List<InvoiceLine>`, or `Money`—do not re-invoke serialization on the object currently being serialized.

If the goal is to keep the default bean serializer for the same class while modifying only a few properties, consider `BeanSerializerModifier`, `BeanPropertyWriter`, or an intentionally designed delegating custom serializer. Do not use the provider to call the active serializer recursively.

## 13. Combining custom serializers with modules and mappers

Register serializers in `SimpleModule` before the mapper is used:

```java
SimpleModule module = new SimpleModule("invoice-module");
module.addSerializer(Invoice.class, new InvoiceSerializer());
module.addSerializer(Money.class, new MoneySerializer());

ObjectMapper mapper = JsonMapper.builder()
    .addModule(module)
    .build();
```

Once configured, any `Invoice` serialized through this mapper uses `InvoiceSerializer`; nested `Money` objects use `MoneySerializer` when delegated through the provider.

In applications with dependency injection, configure mappers/modules at the composition root or use the framework-provided mapper. Do not create separate mappers inside individual services if the goal is to share a common JSON contract.

### 13.1. Do not register modules after the mapper is in use

Mappers and serializer providers cache serializers. Register modules, mix-ins, and required configurations before sharing the mapper across threads. Late configuration changes can cause unpredictable or inconsistent behavior across serializations.

### 13.2. Reuse ObjectWriter when separate output configs are needed

If the same mapper needs multiple serialization configurations, create immutable `ObjectWriter` instances:

```java
ObjectWriter invoiceWriter = mapper.writerFor(Invoice.class);
String json = invoiceWriter.writeValueAsString(invoice);
```

`ObjectWriter` does not replace `SerializerProvider` inside a custom serializer. It is a caller-side API for fixing the root type and writer configuration; the provider remains the mechanism for a custom serializer to delegate child objects.

## 14. JUnit example testing child serializer reuse

You can verify that a child serializer is invoked by inspecting the JSON structure it produces.

```java
class InvoiceSerializerTest {
    private final ObjectMapper mapper;

    InvoiceSerializerTest() {
        SimpleModule module = new SimpleModule();
        module.addSerializer(Money.class, new MoneySerializer());
        module.addSerializer(Invoice.class, new InvoiceSerializer());

        mapper = new ObjectMapper();
        mapper.registerModule(module);
    }

    @Test
    void delegatesNestedMoneyToRegisteredSerializer() throws Exception {
        Invoice invoice = sampleInvoiceWithTotal(
            new Money(new BigDecimal("125.50"), "USD")
        );

        JsonNode json = mapper.readTree(mapper.writeValueAsString(invoice));

        assertEquals("125.50", json.get("total").get("amount").decimalValue().toPlainString());
        assertEquals("USD", json.get("total").get("currency").asText());
    }
}
```

This test confirms the `total` field is serialized in the format defined by `MoneySerializer`. If `InvoiceSerializer` manually wrote `Money` as a string or map, the test would catch the unexpected structure.

Another test can verify the custom serializer's null policy:

```java
@Test
void omitsCustomerWhenCustomSerializerChoosesToSkipNull() throws Exception {
    Invoice invoice = sampleInvoiceWithCustomer(null);

    JsonNode json = mapper.readTree(mapper.writeValueAsString(invoice));

    assertFalse(json.has("customer"));
}
```

This test only holds if `InvoiceSerializer` conditionally omits null fields. If the serializer always calls `defaultSerializeField()`, the JSON may contain `"customer": null`.

## 15. Common pitfalls

**Rewriting serializers for every child object.** This duplicates Jackson logic and easily misses modules, annotations, or custom serializers. Use `SerializerProvider` to delegate.

**Calling `writeString()` with pre-serialized JSON strings.** For nested objects, write the field name and call `defaultSerializeValue()` or `defaultSerializeField()`. Writing JSON as a string produces a JSON string, not an object.

**Instantiating a new `ObjectMapper` inside a custom serializer.** A new mapper can lose configuration and cause recursion. Use the passed-in provider.

**Calling the provider with the object currently being serialized.** This can invoke the custom serializer infinitely. Only delegate inner components or use a specially designed delegate.

**Using `defaultSerializeField()` inside an array.** Arrays have no field names; use `defaultSerializeValue()` for each element.

**Forgetting to handle null per the output contract.** The provider usually writes JSON null. If a property must be omitted, check for null before writing.

**Assuming parent field annotations automatically run when a custom serializer writes fields manually.** Custom serializers must enforce inclusion policies or delegate bean properties appropriately.

**Looking up a serializer manually and calling `serialize()` without type information.** For polymorphic values, prefer `defaultSerializeValue()`/`defaultSerializeField()` or typed serializers.

**Registering modules after the mapper is already in use.** Configure mappers and serializers before sharing the mapper.

## 16. Process for writing a delegating custom serializer

1. Identify which parts of the JSON actually require custom formatting.
2. List the inner components that already have standard or registered custom serializers.
3. Use `JsonGenerator` to write the outer structure and scalars you need to control.
4. Use `defaultSerializeField()` for properties inside objects; use `defaultSerializeValue()` for values at the current position or array elements.
5. Let the provider select serializers for POJOs, collections, maps, Java Time types, and nested types.
6. Decide explicitly how nulls, omitted fields, and empty collections are handled inside the custom serializer.
7. Avoid re-invoking the serializer of the current object.
8. Look up serializers manually only when you need property context, typed serializers, or intentional optimization.
9. Register the module on the application's mapper before sharing the mapper.
10. Write tests confirming that registered child serializers are used and the JSON has the expected structure.

## Conclusion

A custom serializer can control specialized JSON sections while still reusing all of Jackson's serializers for inner components. `SerializerProvider.defaultSerializeValue()` writes a value at the current position; `defaultSerializeField()` writes both field name and value. The provider locates the appropriate serializer in the same serialization context, including default serializers, registered child-type serializers, and collection/map serializers. Use the provider instead of creating new mappers, handle nulls and inclusion intentionally when writing fields manually, and avoid calling back into the serializer of the object currently being processed so you do not trigger recursion.
