# Roles of Serializers and Deserializers

In Jackson's architecture, **serializers** and **deserializers** are the two components that directly perform the mapping between Java data and JSON structure. A serializer reads a Java value and writes its representation to a data stream. A deserializer reads tokens from a data stream and constructs the corresponding Java value.

These two components reside in Jackson's **Databind** layer. They cooperate with the streaming APIs in the Core layer: `JsonGenerator` emits data, while `JsonParser` reads data. `ObjectMapper` connects these components so applications can call high-level methods such as `writeValueAsString()` and `readValue()`.

## 1. Position of Serializers and Deserializers in Jackson's Architecture

Jackson can be viewed through two layers of responsibility directly involved in the mapping process:

- **Streaming/Core:** provides `JsonFactory`, `JsonGenerator`, `JsonParser`, and tokens. This layer works with data streams without needing to know specific business class structures.
- **Databind:** understands Java types, properties, annotations, and mapping rules. Serializers and deserializers belong to this layer.

Serialization flow:

```mermaid
flowchart LR
    A[Java Object] --> B[ObjectMapper]
    B --> C[SerializerProvider]
    C --> D[Select matching JsonSerializer]
    D --> E[JsonGenerator]
    E --> F[JSON or output stream]
```

Deserialization flow moves in the opposite direction:

```mermaid
flowchart LR
    A[JSON or input stream] --> B[JsonParser]
    B --> C[ObjectMapper]
    C --> D[DeserializationContext]
    D --> E[Select matching JsonDeserializer]
    E --> F[Java Object]
```

`ObjectMapper` coordinates the conversion. It does not hardcode separate read or write logic for every class in the application. Instead, Jackson looks up the serializer or deserializer matching the data type and current configuration, then delegates the mapping work to that component.

## 2. Serializers Are Responsible for Writing Java Values

A serializer is the component that converts a Java value into tokens of the output format. In the case of JSON, tokens can be object start, field names, string values, numbers, booleans, null, array start, and structural endings.

The foundational API type is `JsonSerializer<T>`:

```java
public abstract class JsonSerializer<T> {
    public abstract void serialize(
            T value,
            JsonGenerator gen,
            SerializerProvider serializers
    ) throws IOException;
}
```

The three parameters clearly express the serializer's responsibilities:

- `value`: the Java object or value to convert.
- `gen`: the token writer. The serializer calls methods such as `writeStartObject()`, `writeStringField()`, and `writeEndObject()` to produce the output structure.
- `serializers`: `SerializerProvider`, providing supporting services such as looking up serializers for nested types, writing default values, and handling serialization configuration.

In applications, you usually extend `StdSerializer<T>` instead of implementing `JsonSerializer<T>` directly. `StdSerializer` is a Jackson utility class that simplifies some declarations.

### 2.1. Default Serializers

Jackson already includes serializers for many common groups of data types, such as:

- Primitives and wrappers like `int`, `long`, `Integer`, `Boolean`.
- `String`, enums, and numeric types.
- Arrays, collections, and `Map`.
- POJOs recognized by Jackson through properties, getters, fields, and annotations. Constructors/creators primarily participate in object instantiation during deserialization.
- Date/time types or extended types when the corresponding module is registered.

For example, given the class:

```java
public class Customer {
    private long id;
    private String name;

    public Customer() {
    }

    public Customer(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Jackson can use property information to produce the corresponding JSON:

```json
{
  "id": 7,
  "name": "Lan"
}
```

You do not need to write a dedicated serializer for every ordinary POJO. A custom serializer is only needed when the JSON representation must differ from default mapping rules, or when special control over how data is written is required.

### 2.2. Custom Serializer Example

Suppose an application has a `Product` class and wants to represent the Java properties `id`, `name`, `price` using the JSON names `product_id`, `label`, `price`.

```java
import java.math.BigDecimal;

public final class Product {
    private final long id;
    private final String name;
    private final BigDecimal price;

    public Product(long id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
```

Custom serializer:

```java
import com.fasterxml.jackson.core.JsonGenerator;
import com.fasterxml.jackson.databind.SerializerProvider;
import com.fasterxml.jackson.databind.ser.std.StdSerializer;

import java.io.IOException;

public final class ProductSerializer extends StdSerializer<Product> {
    public ProductSerializer() {
        super(Product.class);
    }

    @Override
    public void serialize(
            Product value,
            JsonGenerator gen,
            SerializerProvider serializers
    ) throws IOException {
        gen.writeStartObject();
        gen.writeNumberField("product_id", value.getId());
        gen.writeStringField("label", value.getName());
        gen.writeNumberField("price", value.getPrice());
        gen.writeEndObject();
    }
}
```

Inside the `serialize()` method:

1. `writeStartObject()` begins a JSON object.
2. `writeNumberField()` writes a field with a numeric value.
3. `writeStringField()` writes a field with a string value.
4. `writeEndObject()` ends the JSON object.

With `new Product(12L, "Keyboard", new BigDecimal("1250000.00"))`, the serializer produces an equivalent representation:

```json
{
  "product_id": 12,
  "label": "Keyboard",
  "price": 1250000.00
}
```

A serializer should write data using `JsonGenerator` rather than manually concatenating JSON strings. The generator handles string escaping, brackets, delimiters, and writing values according to the active format. When writing a nested object, you can ask `SerializerProvider` to serialize that value so Jackson continues using the appropriate serializer.

## 3. Deserializers Are Responsible for Creating Java Values

A deserializer performs the reverse conversion: reading tokens from `JsonParser`, interpreting field names and values, and constructing a Java object or value.

The foundational API type is `JsonDeserializer<T>`:

```java
public abstract class JsonDeserializer<T> {
    public abstract T deserialize(
            JsonParser p,
            DeserializationContext ctxt
    ) throws IOException;
}
```

The two parameters have distinct roles:

- `p`: the `JsonParser` pointing to the token to read. The deserializer uses it to read field names, token types, and corresponding values.
- `ctxt`: `DeserializationContext`, providing target type information, configuration, error-handling services, injectable values, and the ability to look up deserializers for nested values.

In practice, you usually extend `StdDeserializer<T>`, a utility class implementing common deserializer behavior.

### 3.1. Default Deserializers

Jackson has deserializers for basic types, collections, maps, arrays, enums, and POJOs. When reading JSON into a Java class, Jackson relies on the target type to determine how to instantiate the object and assign values.

For example, if the JSON is:

```json
{
  "id": 7,
  "name": "Lan"
}
```

and the target type is `Customer.class`, Jackson can instantiate `Customer` and assign data to matching properties based on constructors, setters, fields, and active configuration. If a class has a special structure, ambiguous constructors, or custom mapping rules, annotations or a custom deserializer may be needed.

### 3.2. Custom Deserializer Example

The deserializer for `Product` needs to read the JSON names produced by the serializer in the previous section:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.deser.std.StdDeserializer;

import java.io.IOException;
import java.math.BigDecimal;

public final class ProductDeserializer extends StdDeserializer<Product> {
    public ProductDeserializer() {
        super(Product.class);
    }

    @Override
    public Product deserialize(
            JsonParser p,
            DeserializationContext ctxt
    ) throws IOException {
        if (!p.isExpectedStartObjectToken()) {
            throw JsonMappingException.from(
                    p,
                    "Expected a JSON object for Product"
            );
        }

        Long id = null;
        String name = null;
        BigDecimal price = null;

        JsonToken token = p.nextToken();
        while (token != JsonToken.END_OBJECT) {
            if (token == null) {
                throw JsonMappingException.from(
                        p,
                        "Unexpected end of JSON while reading Product"
                );
            }

            String fieldName = p.getCurrentName();
            JsonToken valueToken = p.nextToken();
            if (valueToken == null) {
                throw JsonMappingException.from(
                        p,
                        "Missing value for field " + fieldName
                );
            }

            switch (fieldName) {
                case "product_id" -> {
                    if (valueToken == JsonToken.VALUE_NULL) {
                        id = null;
                    } else if (valueToken == JsonToken.VALUE_NUMBER_INT) {
                        id = p.getLongValue();
                    } else {
                        throw JsonMappingException.from(
                                p,
                                "Field 'product_id' must be an integer"
                        );
                    }
                }
                case "label" -> {
                    if (valueToken == JsonToken.VALUE_NULL) {
                        name = null;
                    } else if (valueToken == JsonToken.VALUE_STRING) {
                        name = p.getText();
                    } else {
                        throw JsonMappingException.from(
                                p,
                                "Field 'label' must be a string"
                        );
                    }
                }
                case "price" -> {
                    if (valueToken == JsonToken.VALUE_NULL) {
                        price = null;
                    } else if (valueToken == JsonToken.VALUE_NUMBER_INT
                            || valueToken == JsonToken.VALUE_NUMBER_FLOAT) {
                        price = p.getDecimalValue();
                    } else {
                        throw JsonMappingException.from(
                                p,
                                "Field 'price' must be a number"
                        );
                    }
                }
                default -> p.skipChildren();
            }

            token = p.nextToken();
        }

        if (id == null || name == null || price == null) {
            throw JsonMappingException.from(
                    p,
                    "Product requires product_id, label and price"
            );
        }

        return new Product(id, name, price);
    }
}
```

This deserializer illustrates key responsibilities:

- Checking whether the starting token is a JSON object.
- Reading field names and value tokens sequentially.
- Checking the token type before extracting a value to avoid misinterpreting structure.
- Skipping unknown fields via `skipChildren()`. This command also skips nested content if a field contains an object or array.
- Checking required fields before calling the constructor to create `Product`.

If the data does not match the expected structure, the deserializer throws `JsonMappingException` so Jackson reports a mapping error. In real applications, error messages and required-field policies should match the API's data contract.

## 4. How Does Jackson Find and Use Serializers/Deserializers?

Applications typically only call `ObjectMapper`; Jackson handles finding the appropriate mapping component.

During serialization, `SerializerProvider` works with serializer factories and caches to locate a `JsonSerializer` for the data type. The serializer may be determined from declared type, runtime type, annotations, registered modules, and configuration. Once selected, Jackson invokes it with the value to write, `JsonGenerator`, and `SerializerProvider`.

During deserialization, `DeserializationContext` works with deserializer factories and caches to locate a `JsonDeserializer` for the target type. Jackson passes the `JsonParser` reading the data to the deserializer, then receives the constructed Java value.

| Component | Role in Serialization | Role in Deserialization |
|---|---|---|
| `ObjectMapper` | Coordinates write operations and produces output | Coordinates read operations according to target type |
| `JsonGenerator` / `JsonParser` | Writes tokens to the stream | Reads tokens from the stream |
| `SerializerProvider` / `DeserializationContext` | Provides configuration, lookup, and supporting services | Provides configuration, lookup, and supporting services |
| `JsonSerializer<T>` / `JsonDeserializer<T>` | Converts Java values into tokens | Converts tokens into Java values |

Lookup and caching allow Jackson to reuse constructed serializers/deserializers instead of re-analyzing all rules for every write or read. Therefore, applications typically configure an `ObjectMapper` once and reuse it.

## 5. Registering Custom Serializers and Deserializers

There are two common ways to specify custom mapping components: registering via a module or declaring annotations on the data type.

### 5.1. Registering with `SimpleModule`

A module is appropriate when you want to bundle mapping rules into a configuration unit, or keep model classes independent of serializer/deserializer classes.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.module.SimpleModule;
import java.math.BigDecimal;

public class ProductMapperExample {
    public static void main(String[] args) throws Exception {
        SimpleModule productModule = new SimpleModule("product-module");
        productModule.addSerializer(Product.class, new ProductSerializer());
        productModule.addDeserializer(Product.class, new ProductDeserializer());

        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(productModule);

        Product product = new Product(
                12L,
                "Keyboard",
                new BigDecimal("1250000.00")
        );

        String json = mapper.writeValueAsString(product);
        Product restored = mapper.readValue(json, Product.class);

        System.out.println(json);
        System.out.println(restored.getName());
    }
}
```

In the example, `addSerializer()` registers a serializer for `Product.class`, and `addDeserializer()` registers a deserializer for the same type. When `writeValueAsString(product)` is called, Jackson uses `ProductSerializer`; when `readValue(json, Product.class)` is called, Jackson uses `ProductDeserializer` per the registered configuration.

Register modules before using the mapper to process data. Once configuration is complete, reuse the mapper instead of continuously mutating configuration while the application is running.

### 5.2. Declaring via Annotations

If custom rules belong directly to a model type, they can be declared on the class:

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;
import com.fasterxml.jackson.databind.annotation.JsonSerialize;

@JsonSerialize(using = ProductSerializer.class)
@JsonDeserialize(using = ProductDeserializer.class)
public final class Product {
    // Product properties and constructors
}
```

When Jackson processes `Product`, the annotations provide information about which serializer and deserializer to use. This makes the link between the model and its mapping rules explicit, but it also couples the model to Jackson annotations.

Choose one intentional place of configuration per type. If the same type is configured in multiple places, you must understand Jackson's combination and precedence rules in your active configuration to avoid ambiguity over which serializer is actually selected.

## 6. Cases Where Serializers/Deserializers Need Extra Coordination

The base `JsonSerializer` and `JsonDeserializer` classes cover most mapping scenarios. Jackson also provides several extension mechanisms for data types with complex contexts.

### 6.1. Nested Values

An object may contain other objects, collections, or maps. A custom serializer does not need to reimplement logic for every child type. It can call `SerializerProvider.defaultSerializeValue(value, gen)` to let Jackson choose the appropriate serializer for nested values.

On the read side, a deserializer can ask `DeserializationContext` to find a deserializer for the target type, or use `JsonParser` to convert child structures into suitable types. This allows reusing Jackson's modules, annotations, and default serializers/deserializers.

### 6.2. Property Context

Sometimes the same Java type needs to be represented differently depending on the property containing it. For instance, a `Money` type might be written with one currency rule on one property and a different rule on another.

Jackson supports `ContextualSerializer` and `ContextualDeserializer` so mapping components receive information about the property holding the value. They can create a serializer/deserializer instance tailored to that context. This is useful when rules depend on per-property annotations or metadata rather than solely on the Java type.

### 6.3. Null Values

`null` values are handled by Jackson through a dedicated null-value mechanism. Do not assume that standard `serialize()` or `deserialize()` methods are always invoked for a null value. Serializers can configure a null serializer; deserializers can customize `getNullValue()` if the target type requires a special null representation.

For properties missing from JSON, behavior also depends on constructors, default values, configuration, and absent-value handling. A missing property and a property present with a JSON `null` value are two distinct situations.

### 6.4. Polymorphic Types and Type Information

When a property is declared using a supertype but the actual value belongs to a subclass, Jackson may need metadata to know the concrete type when reading it back. Type information mechanisms and APIs such as `serializeWithType()` support polymorphism. This is an additional responsibility around serialization/deserialization, and does not mean serializers/deserializers should arbitrarily instantiate classes from any type name present in input data.

## 7. Responsibility Boundaries and Common Pitfalls

Serializers and deserializers are responsible for converting data structures. They should not become places for executing application business logic.

- **Do not manually concatenate JSON strings:** use `JsonGenerator` to avoid escaping bugs and malformed structure.
- **Do not assume field order:** a JSON object is a collection of name/value pairs; deserializers should rely on field names, not fixed positions.
- **Do not skip type checks:** read numbers, strings, booleans, and nested structures according to matching tokens.
- **Do not create a new `ObjectMapper` per mapping call:** use a pre-configured mapper and reuse it.
- **Do not run database queries or external service calls inside serializers/deserializers:** conversion operations should be predictable, easy to test, and free of unintended side effects.
- **Do not treat successful conversion as business-valid data:** after a deserializer creates a DTO, the application still needs to validate data constraints and business rules at the appropriate layer.
- **Do not forget generic types:** when reading `List<Product>` or nested generic types, supply full type info with `TypeReference` or `JavaType` so Jackson knows what elements to construct.

When Jackson cannot map data, errors usually surface as `JsonMappingException` or a subclass, accompanied by location/path info when available. Custom serializers/deserializers should raise meaningful mapping errors so callers can handle them consistently.

## 8. When Should You Write a Custom Serializer or Deserializer?

Start with Jackson's default serializers/deserializers. Extend them only when there is a clear representation requirement that default configuration cannot conveniently satisfy.

| Need | Usually Suitable Approach |
|---|---|
| Rename a JSON field | `@JsonProperty` |
| Ignore a field | `@JsonIgnore` or appropriate visibility configuration |
| Format date/time by standard rules | Corresponding datatype module or configuration; formatting annotation if suitable |
| Convert a type into a special JSON structure | Custom `JsonSerializer` |
| Read a non-standard JSON structure into a model | Custom `JsonDeserializer` |
| Same type with rules varying by property | `ContextualSerializer` / `ContextualDeserializer` |
| Multiple types sharing a rule set | Package and register a `Module` |

A serializer is responsible for deciding which tokens a Java value is written as; a deserializer is responsible for interpreting tokens and deciding which Java value to construct. `SerializerProvider` and `DeserializationContext` provide the environment for both components to work consistently with Jackson's configuration, data types, and other components. Understanding this boundary clarifies when to use default mapping, when to use annotations, and when a custom serializer or deserializer is truly warranted.
