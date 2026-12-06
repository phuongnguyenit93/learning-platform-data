# Writing Structured Output via JsonGenerator

When Jackson serializes an object, the serializer must turn Java data into properly structured JSON tokens: starting an object or array, writing property names, writing values, and closing structures. JsonGenerator is the low-level Jackson Core API used to perform those operations directly.

Inside a custom serializer, JsonGenerator gives precise control over the emitted JSON. Instead of letting Jackson infer names and structure from POJO getters, a serializer can rename fields, flatten nested objects, construct arrays, write computed values, or omit attributes that do not belong in the public representation. This API is also useful when streaming output without building an intermediate Map or JsonNode.

A proper custom serializer must respect JSON token structure, let Jackson manage string escaping and number formatting, and avoid closing the generator passed in by the framework. This article covers writing objects, arrays, and nested values, integrating with ObjectMapper, handling null, and practical considerations when implementing serializers in real applications.

## 1. Where does JsonGenerator sit in Jackson's architecture?

Jackson is commonly divided into three layers:

| Component | Role |
|---|---|
| Jackson Core | Reads tokens with JsonParser and writes tokens with JsonGenerator. |
| Jackson Databind | Maps between JSON and POJOs/records/trees through ObjectMapper, serializers, and deserializers. |
| Jackson Annotations | Supplies metadata such as JsonProperty, JsonSerialize, JsonInclude, and JsonTypeInfo. |

When calling:

```java
String json = mapper.writeValueAsString(product);
```

Jackson Databind looks up an appropriate serializer for the `Product` type. That serializer may be the default serializer generated from bean metadata or a custom serializer registered by the application. The serializer receives a JsonGenerator and writes output tokens through it.

General flow:

```text
Java object
    |
    v
ObjectMapper / SerializerProvider
    |
    v
JsonSerializer<T>
    |
    v
JsonGenerator
    |
    v
JSON bytes or characters
```

JsonGenerator does not understand Java models itself. It provides token-writing operations. The serializer is responsible for deciding which tokens to write and in what order.

## 2. JSON token structure

JSON has two composite structures: objects and arrays. An object contains property name/value pairs; an array contains a sequence of values.

For example:

```json
{
  "id": "p-10",
  "name": "Keyboard",
  "price": {
    "amount": 49.90,
    "currency": "USD"
  },
  "tags": ["office", "wireless"]
}
```

Corresponding key tokens:

```text
START_OBJECT
  FIELD_NAME("id")
  VALUE_STRING("p-10")
  FIELD_NAME("name")
  VALUE_STRING("Keyboard")
  FIELD_NAME("price")
  START_OBJECT
    FIELD_NAME("amount")
    VALUE_NUMBER_FLOAT(49.90)
    FIELD_NAME("currency")
    VALUE_STRING("USD")
  END_OBJECT
  FIELD_NAME("tags")
  START_ARRAY
    VALUE_STRING("office")
    VALUE_STRING("wireless")
  END_ARRAY
END_OBJECT
```

The generator tracks the current context. Inside an object, a field name must be written before its corresponding value. Inside an array, values are written directly without field names. Once an object or array is opened, that structure must be closed properly.

## 3. Commonly used JsonGenerator methods

| Purpose | Method |
|---|---|
| Start an object | writeStartObject() |
| End an object | writeEndObject() |
| Start an array | writeStartArray() |
| End an array | writeEndArray() |
| Write a property name | writeFieldName(String) |
| Write a string | writeString(String) |
| Write an integer | writeNumber(int), writeNumber(long), writeNumber(BigInteger) |
| Write a decimal number | writeNumber(double), writeNumber(float), writeNumber(BigDecimal) |
| Write a boolean | writeBoolean(boolean) |
| Write null | writeNull() |
| Write binary as Base64 | writeBinary(...) |
| Write an object via codec | writeObject(Object) |
| Write a JSON tree | writeTree(TreeNode) |

Beyond the basic methods, the generator has helpers such as `writeStringField`, `writeNumberField`, `writeBooleanField`, `writeNullField`, `writeObjectField`, and `writeArrayFieldStart`. These helpers are convenient when writing flat or simple object structures.

For example:

```java
gen.writeStartObject();
gen.writeStringField("id", "p-10");
gen.writeNumberField("quantity", 3);
gen.writeBooleanField("available", true);
gen.writeEndObject();
```

Output:

```json
{
  "id": "p-10",
  "quantity": 3,
  "available": true
}
```

Method names and overloads can vary across Jackson Core versions. Check the Javadoc for your project's exact version, especially for overloads accepting a current value object or array length.

## 4. Writing a custom JsonSerializer

A custom serializer typically extends `JsonSerializer<T>` and overrides `serialize`.

Example model:

```java
public class Product {
    private String id;
    private String name;
    private BigDecimal price;
    private boolean available;

    // Constructor, getters and setters
}
```

Serializer:

```java
public class ProductSerializer extends JsonSerializer<Product> {
    @Override
    public void serialize(
            Product product,
            JsonGenerator gen,
            SerializerProvider serializers) throws IOException {

        gen.writeStartObject();
        gen.writeStringField("productId", product.getId());
        gen.writeStringField("title", product.getName());

        gen.writeFieldName("price");
        if (product.getPrice() == null) {
            gen.writeNull();
        } else {
            gen.writeNumber(product.getPrice());
        }

        gen.writeBooleanField("inStock", product.isAvailable());
        gen.writeEndObject();
    }
}
```

This serializer produces a representation with field names `productId`, `title`, and `inStock`, differing from the Java property names. The `BigDecimal` value is written with the decimal number overload to preserve numeric semantics rather than converting it to a string.

Example output:

```json
{
  "productId": "p-10",
  "title": "Keyboard",
  "price": 49.90,
  "inStock": true
}
```

A custom serializer must explicitly decide:

- Which properties appear and in what order.
- The JSON name of each property.
- Which Java values map to which JSON types.
- Whether null is written as null, omitted, or replaced with another value.
- How nested object/array structures are represented.

Avoid invoking getters or writing potentially sensitive data if the current representation is not allowed to contain it.

## 5. Registering a serializer with ObjectMapper

There are two common ways to attach a custom serializer.

### 5.1. Using the JsonSerialize annotation

If a serializer always applies to a specific type or property, an annotation can be used:

```java
@JsonSerialize(using = ProductSerializer.class)
public class Product {
    // ...
}
```

Or placed on a property:

```java
public class OrderResponse {
    @JsonSerialize(using = ProductSerializer.class)
    private Product featuredProduct;
}
```

A type-level annotation is suitable when every serialization of that type needs the same representation. A property-level annotation scopes the behavior to one location, which is useful when the same Java type appears in multiple places requiring different outputs.

### 5.2. Using SimpleModule

If you do not want the model to depend on Jackson annotations or want to configure everything at the composition root, register the serializer through a module:

```java
SimpleModule module = new SimpleModule("product-serialization");
module.addSerializer(Product.class, new ProductSerializer());

ObjectMapper mapper = new ObjectMapper()
    .registerModule(module);
```

Once the module is registered, the mapper can serialize any `Product` using the provided serializer, unless another configuration or property-specific serializer takes precedence.

Configure the mapper and register modules before putting the mapper into concurrent use. `ObjectMapper` is designed to be reused once configuration is complete; mutating configuration between requests can cause unpredictable behavior.

### 5.3. When to choose annotations vs. modules?

| Need | Choice |
|---|---|
| Serializer is a fixed characteristic of the model | `JsonSerialize(using = ...)` on the type |
| Only one property needs a custom representation | Annotation on the property |
| Model belongs to an external library or annotations are undesirable | `SimpleModule` or mix-in |
| Multiple independent mapper configurations needed | Separate module per mapper |
| Serializer used across the application | Module registered in shared mapper configuration |

Do not register serializers for the same type in multiple places without understanding precedence. If the output is unexpected, check annotations, mix-ins, modules, and property-level configurations on the mapper actually in use.

## 6. Writing nested objects

A custom serializer can write child objects manually using the generator:

```java
public class Address {
    private String city;
    private String country;
    // Getters and setters
}

public class Customer {
    private String id;
    private String name;
    private Address address;
    // Getters and setters
}
```

The serializer can control the nested structure:

```java
public class CustomerSerializer extends JsonSerializer<Customer> {
    @Override
    public void serialize(
            Customer customer,
            JsonGenerator gen,
            SerializerProvider serializers) throws IOException {

        gen.writeStartObject();
        gen.writeStringField("customerId", customer.getId());
        gen.writeStringField("fullName", customer.getName());

        gen.writeFieldName("address");
        Address address = customer.getAddress();
        if (address == null) {
            gen.writeNull();
        } else {
            gen.writeStartObject();
            gen.writeStringField("city", address.getCity());
            gen.writeStringField("country", address.getCountry());
            gen.writeEndObject();
        }

        gen.writeEndObject();
    }
}
```

Output:

```json
{
  "customerId": "c-21",
  "fullName": "An Nguyen",
  "address": {
    "city": "Da Nang",
    "country": "VN"
  }
}
```

Manually writing child objects gives complete control over the representation, but it also means the parent serializer must maintain the child object's rules. If `Address` has its own serializer and you want to reuse it, delegate to `SerializerProvider` instead of duplicating logic.

## 7. Delegating to default serializers via SerializerProvider

Inside a custom serializer, not every value needs to be written by hand. `SerializerProvider` can locate the right serializer and write the nested value:

```java
gen.writeFieldName("address");
serializers.defaultSerializeValue(customer.getAddress(), gen);
```

`defaultSerializeValue` uses the serializer matching the value's runtime type and handles null via the provider's null serializer. This approach reuses mapper configuration, annotations, modules, naming, and child-type serializers.

The same works for collections:

```java
gen.writeFieldName("items");
serializers.defaultSerializeValue(order.getItems(), gen);
```

Or for a property with a specific serializer:

```java
JsonSerializer<Object> serializer =
    serializers.findValueSerializer(value.getClass());
serializer.serialize(value, gen, serializers);
```

In most cases, `defaultSerializeValue` is cleaner and less error-prone than manually looking up serializers. Use `findValueSerializer` when you need to retain a serializer reference for reuse or invoke it directly with custom logic.

Do not re-invoke the serializer of the current object by calling `defaultSerializeValue(thisValue, gen)` inside that type's custom serializer; doing so can cause infinite recursion. Delegate only child values or intentionally invoke a different default serializer.

## 8. Writing arrays and collections

A JSON array starts with `writeStartArray()` and ends with `writeEndArray()`. Each element is written directly:

```java
gen.writeStartArray();
gen.writeString("red");
gen.writeString("green");
gen.writeString("blue");
gen.writeEndArray();
```

Output:

```json
["red", "green", "blue"]
```

Inside a custom serializer:

```java
gen.writeFieldName("tags");
gen.writeStartArray();
for (String tag : product.getTags()) {
    if (tag == null) {
        gen.writeNull();
    } else {
        gen.writeString(tag);
    }
}
gen.writeEndArray();
```

If per-element custom logic is not needed, you can delegate:

```java
gen.writeFieldName("tags");
serializers.defaultSerializeValue(product.getTags(), gen);
```

The second approach preserves serializers and inclusion policies configured for the collection/element type. The first lets you filter, transform, or substitute elements using custom rules.

### 8.1. Empty arrays and null collections

Be explicit about how a null collection is represented:

```json
{ "tags": null }
```

is different from:

```json
{ "tags": [] }
```

If a null field means `null` in the contract, call `writeNull()`. If the API wants null treated as an empty collection, write `writeStartArray()` followed by `writeEndArray()`. Do not silently turn null into empty simply out of convenience; clients may depend on this distinction.

### 8.2. Arrays with known length

Some `writeStartArray` overloads accept a current object and an expected size. When the element count is known, supplying the size allows the generator or backend to optimize. This is only a size hint and does not replace writing every element and closing the array properly.

## 9. Writing scalar values and preserving JSON types

JSON has strings, numbers, booleans, and null. Serializers should use the corresponding methods:

```java
gen.writeString("42");          // JSON string
gen.writeNumber(42);            // JSON number
gen.writeBoolean(false);        // JSON boolean
gen.writeNull();                // JSON null
```

The following values are not equivalent:

```json
{
  "count": 42,
  "countText": "42",
  "enabled": false,
  "description": null
}
```

If a number is written with `writeString`, clients receive a string instead of a number. When decimal precision is needed for money, use `BigDecimal` and `writeNumber(BigDecimal)` instead of converting through `double`.

For example:

```java
BigDecimal total = new BigDecimal("1234567890.123456789");
gen.writeNumber(total);
```

Avoid `double` for money or numbers requiring exact decimal precision because binary floating-point cannot represent all decimal numbers accurately.

## 10. String escaping and Unicode

When writing strings, use `writeString` or its corresponding helper. The generator automatically escapes characters that require escaping in JSON, such as double quotes, backslashes, and control characters.

```java
gen.writeStringField("message", "He said: \"Hello\"\nNext line");
```

Valid JSON output may look like:

```json
{
  "message": "He said: \"Hello\"\nNext line"
}
```

Do not concatenate JSON strings manually:

```java
// Avoid:
String json = "{\"message\":\"" + message + "\"}";
```

If `message` contains quotes, newlines, or control characters, string concatenation can produce invalid JSON or alter the content. `writeString` handles escaping according to generator standards.

Unicode is written according to the output target's encoding. The generator may emit Unicode characters directly or escape them depending on configuration/encoding; JSON clients must decode UTF-8 properly per the contract. You do not need to manually convert Vietnamese text into `\uXXXX` sequences unless specifically required.

## 11. Writing null and null serializer handling

Inside a custom serializer for a non-null object, child properties can still be null. Three common options exist:

```java
// Write an explicit JSON null.
gen.writeFieldName("description");
gen.writeNull();

// Use the provider's default null serializer.
gen.writeFieldName("comment");
serializers.defaultSerializeNull(gen);

// Omit the property altogether.
if (product.getInternalNote() != null) {
    gen.writeStringField("internalNote", product.getInternalNote());
}
```

The outcomes differ:

- Explicit null: the client knows the property is present but has no value.
- Omitted: the client does not receive the property.
- Empty string/empty array: the property is present with an empty value.

When `JsonInclude` is used with the default bean serializer, Jackson can apply inclusion policies automatically. When a custom serializer writes the entire object manually, the property-filtering logic is decided by the serializer code itself; do not assume field-level inclusion annotations are automatically enforced for manual `gen.write...` calls.

To reuse a null serializer or mapper-wide null configuration, use `SerializerProvider` and the appropriate APIs. If a property needs its own null serializer, consider `JsonSerialize(nullsUsing = ...)` or configuring a property writer in the corresponding serializer architecture.

## 12. Writing dates, times, and special data types

For `java.time`, let serializers registered via `JavaTimeModule` handle values when no custom format is needed:

```java
gen.writeFieldName("createdAt");
serializers.defaultSerializeValue(order.getCreatedAt(), gen);
```

If converting to a string manually, clearly define format, offset/timezone, and precision:

```java
gen.writeStringField(
    "createdAt",
    order.getCreatedAt().toString()
);
```

The second approach relies on the Java type's `toString()`. This may be an appropriate ISO representation for some types, but it does not replace an explicit API format contract. If UTC or fixed precision is required, normalize the value before writing and test the output string.

For `byte[]`, you can write Base64:

```java
gen.writeFieldName("document");
gen.writeBinary(binaryData);
```

JSON has no native binary type; `writeBinary` encodes data into a Base64 representation according to the configured variant. For large payloads, consider size limits and streaming binary data rather than keeping everything in memory.

## 13. Writing objects via codec and writeObject

`JsonGenerator` can write an object using a codec attached to the generator:

```java
gen.writeObject(address);
```

Or:

```java
gen.writeTree(node);
```

These operations require the generator to have an appropriate codec. Inside a serialization flow managed by `ObjectMapper`, the codec is usually already attached. If creating a generator directly from `JsonFactory`, you can attach the mapper:

```java
JsonGenerator gen = factory.createGenerator(outputStream);
gen.setCodec(mapper);
```

Inside a custom serializer, `serializers.defaultSerializeValue(value, gen)` is usually preferred because it uses the active `SerializerProvider` and preserves databind settings for the current serialization. `gen.writeObject` is useful when working at the generator layer with a codec, provided the codec is configured.

Do not call `writeObject` on the very object currently being handled by the serializer, as it can invoke the same serializer again and create recursion. Only write child objects or independent values.

## 14. Distinguishing writeRaw, writeRawValue, and standard write methods

`writeString` writes a valid JSON string and escapes its content. `writeNumber`, `writeBoolean`, and `writeNull` write the corresponding typed tokens. These should be your default choices.

`writeRaw` writes raw characters to the output without applying full JSON token semantics. `writeRawValue` writes a raw fragment as a JSON value. They can be useful when embedding an already-validated JSON fragment, but they can easily produce invalid output if the input is not valid JSON.

Dangerous example:

```java
// Do not use external data like this:
gen.writeRawValue(userSuppliedText);
```

If `userSuppliedText` is `hello`, the output is not a valid JSON value. If content comes from untrusted data, injection or document corruption can occur.

If you need to write a pre-existing JSON fragment, parse/validate it into a `JsonNode` and use `writeTree`, or copy tokens using a parser/generator pair. Only use raw output when you control the source and have verified the fragment's syntax, position, and semantics.

## 15. Writing conditional structures

A custom serializer can decide which properties to write based on object state:

```java
public class InvoiceSerializer extends JsonSerializer<Invoice> {
    @Override
    public void serialize(
            Invoice invoice,
            JsonGenerator gen,
            SerializerProvider serializers) throws IOException {

        gen.writeStartObject();
        gen.writeStringField("invoiceId", invoice.getId());
        gen.writeNumberField("total", invoice.getTotal());

        if (invoice.isPaid()) {
            gen.writeStringField("paymentStatus", "paid");
            gen.writeStringField("paidAt", invoice.getPaidAt().toString());
        } else {
            gen.writeStringField("paymentStatus", "pending");
        }

        gen.writeEndObject();
    }
}
```

When `paid` is false, the `paidAt` property is not written. When `paid` is true, the serializer also writes `paidAt`. This fits representations whose structure depends on state.

However, if properties have distinct semantics, validation, or are reused across endpoints, explicit response DTOs can be easier to maintain than a large serializer with many branches.

## 16. Property-contextual serializers

A Java type may need different formatting depending on the containing property. For instance, `Money` on a display page might be an object `{amount, currency}`, while in another payload it might be a string. The serializer then needs property metadata.

Jackson provides `ContextualSerializer` to create a serializer per `BeanProperty`:

```java
public class MoneySerializer
        extends JsonSerializer<Money>
        implements ContextualSerializer {

    private final boolean compact;

    public MoneySerializer() {
        this(false);
    }

    private MoneySerializer(boolean compact) {
        this.compact = compact;
    }

    @Override
    public JsonSerializer<?> createContextual(
            SerializerProvider provider,
            BeanProperty property) {
        if (property == null) {
            return this;
        }

        // Can read annotations on the property and create an appropriate serializer.
        return new MoneySerializer(compact);
    }

    @Override
    public void serialize(
            Money money,
            JsonGenerator gen,
            SerializerProvider serializers) throws IOException {
        if (compact) {
            gen.writeString(money.toString());
            return;
        }

        gen.writeStartObject();
        gen.writeNumberField("amount", money.amount());
        gen.writeStringField("currency", money.currency());
        gen.writeEndObject();
    }
}
```

The example above illustrates the contextualization lifecycle; the `compact` variable is not yet driven by an annotation because reading annotations depends on the application's design. In a real implementation, define a custom annotation or inspect `BeanProperty` metadata, then return a new immutable serializer for that property.

Do not store `BeanProperty` or mutable request data in a shared serializer in a way that mutates state across serializations. Serializers are cached and reused; all contextual configuration should be immutable.

## 17. Custom serializers and polymorphic type information

If a serialized type uses `JsonTypeInfo` or polymorphic typing, the serializer must cooperate with the type metadata writing mechanism. A custom serializer that simply writes an object with `writeStartObject()`/`writeEndObject()` may fail to emit the type ID Jackson needs.

For a serializer that needs to support polymorphic type metadata, implement `serializeWithType` and use `TypeSerializer` to write the type prefix/suffix matching the JSON shape. Modern APIs use `WritableTypeId`:

```java
WritableTypeId typeId =
    typeSer.typeId(value, JsonToken.START_OBJECT);

typeSer.writeTypePrefix(gen, typeId);
// Write object fields here.
typeSer.writeTypeSuffix(gen, typeId);
```

This sketches where to invoke type prefix/suffix; field writing must use the same generator and must not manually emit a second discriminator when `TypeSerializer` is already responsible for it. Check the API against your Jackson version and test real polymorphic JSON.

If polymorphic serialization is not needed, you can avoid customizing `serializeWithType`. However, when a base type is used across multiple subtypes and the contract requires a discriminator, do not omit type metadata just because the custom serializer produces syntactically valid JSON.

## 18. Pretty printing and output formatting

A generator can use a `PrettyPrinter` to format readable JSON:

```java
ObjectWriter prettyWriter = mapper.writerWithDefaultPrettyPrinter();
String json = prettyWriter.writeValueAsString(product);
```

Pretty printing only changes whitespace and layout, not data structure. For production API responses, compact JSON typically reduces payload size; for logs, debugging, or exports, pretty output can be easier to read.

If creating a generator directly, you can configure a pretty printer on the generator or writer. Do not insert newlines/indentation manually using `writeRaw` in a custom serializer; let the generator manage formatting consistently.

## 19. Streaming directly with JsonFactory

You can use `JsonFactory` to create a generator that writes directly to an `OutputStream` or `Writer`, without buffering the entire JSON string in memory:

```java
JsonFactory factory = new JsonFactory();

try (JsonGenerator gen = factory.createGenerator(outputStream)) {
    gen.writeStartObject();
    gen.writeStringField("id", "batch-1");
    gen.writeFieldName("items");
    gen.writeStartArray();

    for (Item item : items) {
        gen.writeStartObject();
        gen.writeStringField("code", item.getCode());
        gen.writeNumberField("quantity", item.getQuantity());
        gen.writeEndObject();
    }

    gen.writeEndArray();
    gen.writeEndObject();
}
```

This is streaming output: the generator emits data incrementally to the output target. It can reduce peak memory when writing large datasets because no complete JSON string needs to be constructed before writing.

In applications using `ObjectMapper`, custom serializers typically do not create a new generator. The mapper creates the generator and passes it into the serializer. Only create a generator yourself when the application explicitly owns the output stream at an outer layer.

When a generator is passed in by the framework, do not call `close()` or `flush()` inside a custom serializer. The framework or caller manages the lifecycle. When your own code creates the generator, use try-with-resources to close it properly and release the target as configured.

## 20. Generator state and structural errors

The generator enforces several structural rules. For example:

- Writing a field name at the root or inside an array is an invalid context.
- Writing a value inside an object without a preceding field name is invalid.
- Calling `writeEndObject()` when no object is open is invalid.
- Ending output with unclosed objects/arrays can produce incomplete JSON or cause errors when closing the generator.

Invalid example:

```java
gen.writeStartObject();
gen.writeString("p-10"); // Invalid: an object requires a field name before a value.
gen.writeEndObject();
```

Valid example:

```java
gen.writeStartObject();
gen.writeStringField("id", "p-10");
gen.writeEndObject();
```

When a `JsonGenerationException` occurs, check token ordering and structural state first. Do not catch the exception and continue writing as if the generator were still in a valid state; the output may already be unusable.

## 21. Testing custom serializers

Test output at the JSON tree level rather than comparing raw strings if whitespace and field order are not part of the contract.

### 21.1. Testing structure and value types

```java
@Test
void writesProductRepresentation() throws Exception {
    Product product = new Product();
    product.setId("p-10");
    product.setName("Keyboard");
    product.setPrice(new BigDecimal("49.90"));
    product.setAvailable(true);

    String json = mapper.writeValueAsString(product);
    JsonNode root = mapper.readTree(json);

    assertEquals("p-10", root.path("productId").asText());
    assertEquals("Keyboard", root.path("title").asText());
    assertTrue(root.path("price").isNumber());
    assertEquals(new BigDecimal("49.90"), root.path("price").decimalValue());
    assertTrue(root.path("inStock").asBoolean());
}
```

### 21.2. Testing null and empty

Check separately:

- Whether null properties are written as JSON null or omitted.
- Whether null collections are written as null or empty arrays.
- Whether empty collections output `[]`.
- Whether null elements in collections are kept or dropped per the contract.

Do not rely only on `asText()`, as tree accessors can mask the difference between null, missing, and empty strings. Use `has`, `hasNonNull`, `isNull`, `isArray`, and type-specific methods.

### 21.3. Testing escaping

Write strings containing double quotes, backslashes, newlines, tabs, and Vietnamese characters. Parse the output back with `ObjectMapper.readTree` to verify valid JSON and that the parsed content matches the input.

### 21.4. Testing nested objects and serializer delegation

If the serializer calls `defaultSerializeValue` for child objects, register a serializer for the child type and verify that the child representation is reused. Also test null child values.

### 21.5. Testing polymorphic output

If the serializer supports type metadata, verify that the discriminator appears exactly once, the subtype is right, and deserializing back produces the expected type.

## 22. Common pitfalls

| Symptom | Common cause | Resolution |
|---|---|---|
| JSON missing braces or malformed structure | Unclosed object/array or writing a token in the wrong context | Pair start/end calls and track token state. |
| Field written without a name | Calling `writeString`/`writeNumber` directly inside an object | Call `writeFieldName` first or use field helpers. |
| Strings break JSON | Concatenating JSON manually or using raw output | Use `writeString` so the generator escapes properly. |
| Monetary values lose precision | Converting `BigDecimal` to `double` | Write using `writeNumber(BigDecimal)`. |
| Child objects have inconsistent formats | Duplicating child serializer logic | Use `SerializerProvider.defaultSerializeValue`. |
| Null accidentally becomes empty | Serializer fails to distinguish null from empty collection | Choose and test semantics of each state clearly. |
| Generator closed mid-request | Custom serializer closes the generator passed to it | Let the caller/framework manage lifecycle. |
| Type discriminator disappears | Custom serializer does not integrate `TypeSerializer` | Support `serializeWithType` if the polymorphic contract requires it. |
| JSON fragment inserted incorrectly | Using `writeRaw`/`writeRawValue` with unvalidated input | Parse/validate the fragment or write tokens normally. |

## 23. Implementation checklist

1. Define the JSON contract to produce and the data type for each property.
2. Choose a custom serializer only when output structure requires custom control.
3. Extend `JsonSerializer<T>` and override `serialize`.
4. Write objects/arrays in proper token order: start, field/value, nested structures, and end.
5. Use typed methods such as `writeString`, `writeNumber`, `writeBoolean`, and `writeNull` to preserve JSON types.
6. Use `SerializerProvider.defaultSerializeValue` to reuse child object serializers where appropriate.
7. Register the serializer via `JsonSerialize` or `SimpleModule` before the mapper is used.
8. Do not close the generator passed in by Jackson/the framework.
9. If polymorphic type metadata is needed, integrate `TypeSerializer` rather than manually writing duplicate discriminators.
10. Test JSON trees, null, empty, escaping, precision, nested objects, and real output.

`JsonGenerator` enables custom serializers to construct JSON at the token level with fine-grained control. When structures are written properly and the right method is used for each value type, output remains valid, preserves data semantics, and can leverage streaming to reduce memory usage. Let the generator handle escaping and formatting, use the provider to delegate child serializers, and keep generator lifecycle in the layer that owns it.
