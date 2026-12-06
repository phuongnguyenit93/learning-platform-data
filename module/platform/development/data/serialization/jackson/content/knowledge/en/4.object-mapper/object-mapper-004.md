# Distinguishing Global Configuration from Per-Read/Write Configuration

`ObjectMapper` is typically used as a shared component for reading and writing JSON in a Java application. However, not every read or write needs the exact same set of rules. Sometimes the entire application needs a shared naming strategy, date/time module, or default mapping rules; other times a single import stream needs stricter validation, a single export needs pretty printing, or a single read needs a specific JSON View.

Jackson provides two primary configuration scopes to address this need:

- **Global configuration** is placed on `ObjectMapper`, defining default behavior for read/write operations using that mapper.
- **Per-operation configuration** is created via `ObjectReader` or `ObjectWriter`, applying a set of options to a specific type or group of operations.

Understanding these two scopes keeps application configuration consistent while still supporting cases that require different behavior without mutating the shared mapper at runtime.

## 1. Global Configuration on ObjectMapper

`ObjectMapper` is the central configuration point of Jackson Databind. The mapper holds settings used as defaults during serialization and deserialization, while also managing components like modules, naming strategies, and property discovery rules.

For example, an application can configure the mapper once at startup:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = new ObjectMapper();

mapper.registerModule(new JavaTimeModule());
mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

These settings apply at the mapper level:

- `registerModule(...)` adds support for data types or mapping capabilities.
- `setPropertyNamingStrategy(...)` sets the default property naming rule, such as `customerName` to `customer_name`.
- `disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)` allows ignoring JSON properties not recognized by the Java model.
- `enable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)` selects timestamp representation for supported date/time types affected by this feature.

When calling `mapper.readValue(...)` or `mapper.writeValueAsString(...)` directly, operations use the mapper's current default configuration.

### 1.1. When to Use Global Configuration?

Place configuration on `ObjectMapper` when the rule is a general policy for most or all data handled by that mapper. For example:

- The entire application standardizes JSON property names to `snake_case`.
- Types like `LocalDate` and `Instant` must follow a unified rule.
- A set of modules must be active for every read/write.
- Getter, field, or constructor discovery rules are standardized across the data model.
- Default serialization/deserialization features are standardized for the application.

Shared configuration prevents callers from repeating the same setup everywhere. When multiple controllers or services share a configured mapper, default behavior stays more consistent.

## 2. Per-Read Configuration: ObjectReader

`ObjectReader` is a specialized object for deserialization. It can hold a target type and dedicated read options, built atop the `ObjectMapper` that created it.

For example, suppose the global mapper is configured to ignore unknown JSON fields:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

This is a tolerant policy for accepting data from systems that may add new fields. However, a critical data ingestion stream may need strict checking to detect fields outside the contract. We can create a dedicated reader:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectReader;

ObjectReader lenientReader = mapper.readerFor(Order.class);

ObjectReader strictReader = mapper.readerFor(Order.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Both readers share the same underlying mapper, but have different policies for handling unrecognized properties. `lenientReader` inherits the default of ignoring unknown fields; `strictReader` re-enables the feature to catch data that does not match the model.

Example JSON with an extra `campaign` field:

```json
{
  "id": "DH-1001",
  "amount": 129.50,
  "paid": true,
  "campaign": "SUMMER"
}
```

When `Order` does not declare a `campaign` property, the lenient reader can read the data and skip that field. The strict reader throws `UnrecognizedPropertyException` because the feature is enabled. This is useful when one API needs compatibility with payload extensions while another flow requires strict input structure validation.

Beyond features, `ObjectReader` can also hold a target type, JSON View, injectable values, root name, schema, or attributes for the read context. As a result, code reading data does not have to mutate configuration on the shared mapper.

## 3. Per-Write Configuration: ObjectWriter

`ObjectWriter` is a specialized object for serialization. It holds a data type or dedicated write options, built atop the original mapper's configuration.

Suppose the default mapper writes compact JSON. One place needing logs or file exports for human inspection can use a writer with pretty printing enabled; another place keeps using a compact writer:

```java
import com.fasterxml.jackson.databind.ObjectWriter;
import com.fasterxml.jackson.databind.SerializationFeature;

ObjectWriter compactWriter = mapper.writerFor(Order.class)
        .without(SerializationFeature.INDENT_OUTPUT);

ObjectWriter prettyWriter = mapper.writerFor(Order.class)
        .with(SerializationFeature.INDENT_OUTPUT);
```

Using the two writers:

```java
String compactJson = compactWriter.writeValueAsString(order);
String readableJson = prettyWriter.writeValueAsString(order);
```

`compactJson` omits extra whitespace and line breaks for formatting; `readableJson` is formatted across multiple lines for easier manual inspection. Both serialize the same object using the base mapper's configuration, differing only in the write feature configured on the writer.

`ObjectWriter` also supports options such as JSON View, root name, pretty printer, filter provider, schema, and attributes. This is the right approach when the same Java type must be emitted for multiple purposes, such as API responses, report files, or log entries.

## 4. ObjectReader and ObjectWriter Are Immutable Configurations

An important characteristic is that `ObjectReader` and `ObjectWriter` are designed to be immutable. Methods like `with(...)`, `without(...)`, `withView(...)`, or `withAttribute(...)` return a new configured reader/writer instead of mutating the existing object.

For example:

```java
ObjectWriter baseWriter = mapper.writerFor(Order.class);

ObjectWriter prettyWriter = baseWriter
        .with(SerializationFeature.INDENT_OUTPUT);

ObjectWriter compactWriter = baseWriter
        .without(SerializationFeature.INDENT_OUTPUT);
```

`baseWriter` retains its original configuration. The two new writers can be used independently. Because readers/writers are immutable and thread-safe, applications can pre-create and reuse commonly needed configuration variants.

This is especially useful in web applications serving concurrent requests. A request needing strict mode does not have to toggle a feature on the global mapper, which could inadvertently affect another request. Each request or service can use its own reader/writer.

## 5. Comparing the Two Configuration Scopes

| Criterion | Global Configuration | Per-Operation Configuration |
| --- | --- | --- |
| Configuration point | `ObjectMapper` | `ObjectReader`, `ObjectWriter` |
| Scope of impact | Operations using the mapper by default | The created reader or writer |
| Purpose | General policy for an application or data group | Intentional exception for a read/write or processing flow |
| Examples | Module registration, naming strategy, default features | Strict/lenient reader, pretty/compact writer, JSON View |
| Reusability | Mapper is shared after configuration completes | Immutable reader/writer can be reused |
| Configuration changes | Configuration calls mutate mapper state | `with`/`without` create a new variant |

A useful rule of thumb is to put what is genuinely shared on the mapper, and put choices depending on the purpose of a read/write on the reader or writer.

## 6. Which Configurations Belong on Mapper, Reader, or Writer?

Not every Jackson setting can be freely moved onto `ObjectReader` or `ObjectWriter`.

**Typically belongs in base mapper configuration:**

- Module registrations such as `JavaTimeModule`.
- Default naming strategies.
- Mix-in annotations.
- Visibility rules determining which fields/getters/creators are recognized.
- Subtype registrations and settings shaping model discovery.
- Shared default rules for serializers/deserializers.

**Typically can be placed on reader/writer:**

- `DeserializationFeature` on `ObjectReader`.
- `SerializationFeature` on `ObjectWriter`.
- Target type, JSON View, and root name.
- Attributes, injectable values, or schemas supported by the operation.
- Pretty printers or filter providers on the write side.

For example, if the entire application needs to understand `LocalDate`, register `JavaTimeModule` on the shared mapper. If only one write needs pretty printing, create a dedicated `ObjectWriter`. If only one read stream needs to reject unknown fields, create a strict `ObjectReader`.

When an entirely different set of modules, naming strategies, or introspection models is needed, consider a separate `ObjectMapper` initialized and configured independently. Reader/writer is not a replacement for all base mapper configuration.

## 7. Thread Safety and Configuration Timing

`ObjectMapper` is designed to be shared across multiple threads if its configuration is completed before read/write operations begin. Therefore, the standard usage pattern is:

1. Create the mapper during application initialization.
2. Register modules and set naming strategies, features, and default rules.
3. Once the mapper begins serving reads/writes, stop mutating the shared configuration.
4. Create `ObjectReader` and `ObjectWriter` instances for differing read/write needs.
5. Share and reuse immutable readers/writers where appropriate.

Avoid the following configuration pattern in request-handling code:

```java
// Avoid: mutating the shared mapper for a single request.
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
Order order = mapper.readValue(json, Order.class);
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

If the mapper is shared across multiple threads, one request can alter behavior that another request relies upon. Furthermore, changing configuration after the mapper has already been used can be unsafe due to Jackson's serializer/deserializer caching.

Replace this with a dedicated reader:

```java
ObjectReader strictOrderReader = mapper.readerFor(Order.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

Order order = strictOrderReader.readValue(json);
```

The reader carries its own strict configuration without altering the defaults of the shared mapper.

## 8. Organizing in Spring Boot Applications

In Spring Boot, `ObjectMapper` is typically configured centrally and used by HTTP message converters. Controllers should not arbitrarily toggle features on the shared mapper per request.

If an endpoint needs a special read policy, design a dedicated service or converter component using `ObjectReader`. If a file export task needs human-readable JSON formatting, use a dedicated `ObjectWriter`. Meanwhile, shared modules, naming strategies, and model rules should remain in mapper configuration during initialization.

When creating multiple mappers in an application, have a clear reason for each mapper—for example, one mapper for JSON APIs and one mapper for XML integration with a partner system. Avoid arbitrarily creating new mappers per request because building configuration and serializer/deserializer caches carries overhead.

## 9. Key Takeaways

- `ObjectMapper` defines the shared default configuration; finalize configuration before sharing for concurrent operations.
- `ObjectReader` is for deserialization; it can hold dedicated features and read context.
- `ObjectWriter` is for serialization; it can hold dedicated features and output formatting.
- Readers/writers are immutable: `with` and `without` create a new variant without altering the base mapper.
- Module, naming strategy, mix-in, and visibility settings generally belong on the base mapper; per-read/write features fit reader/writer.
- Do not toggle settings on a shared mapper during request handling. Choose a dedicated reader/writer, or a separately pre-initialized mapper if the underlying policy truly differs.

Whenever you need to change behavior for a single read or write, start by asking: is this setting supported by `ObjectReader` or `ObjectWriter`? If so, use an immutable variant to limit the scope of impact. If changing foundational mapping structures such as modules or naming strategies, configure a separate mapper upfront and share it once configuration is complete.
