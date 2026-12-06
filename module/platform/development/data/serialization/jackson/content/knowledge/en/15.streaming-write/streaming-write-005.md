# Combining Generator with Object Serializers

Jackson offers two complementary approaches when writing JSON. `JsonGenerator` writes tokens sequentially in order, while Jackson Databind serializers transform Java objects into JSON structures according to data types, annotations, modules, and registered configuration. Combining both mechanisms lets an application control the outer JSON frame while still reusing Jackson's object serialization capabilities.

For example, a message might have manually written metadata while the payload is a complex DTO:

```json
{
  "event": "user-created",
  "version": 1,
  "payload": {
    "id": 25,
    "name": "An"
  }
}
```

The program can use `JsonGenerator` to write `event` and `version`, open the `payload` field, and then ask Jackson to serialize the `User` DTO at the current position. This preserves sequential streaming efficiency and avoids manually constructing JSON strings or building an entire `JsonNode` tree.

## 1. Two Responsibilities: Writing Tokens and Serializing Objects

`JsonGenerator` belongs to Jackson Core. It writes JSON tokens such as:

- Start/end object: `writeStartObject()` and `writeEndObject()`.
- Start/end array: `writeStartArray()` and `writeEndArray()`.
- Write field name: `writeFieldName()`.
- Write scalar values: `writeString()`, `writeNumber()`, `writeBoolean()`, `writeNull()`.

Jackson Databind serializers are responsible for turning a Java type into corresponding tokens. For ordinary POJOs, Jackson can generate serializers from getters, fields, annotations, and configuration. For special types, the application can register custom serializers.

When combining both parts:

1. Application code or a custom serializer uses the generator to write the structural parts it wants to control.
2. At a field or array position, the code asks Jackson to serialize a nested object.
3. The corresponding serializer continues writing tokens into the same generator.
4. The generator continues writing the rest of the JSON.

The entire process writes sequentially to the same output target without creating intermediate JSON for each object.

## 2. Creating a JsonGenerator Bound to ObjectMapper

When you need to invoke Databind serializers from a generator, create the generator through `ObjectMapper`:

```java
ObjectMapper mapper = new ObjectMapper();

try (JsonGenerator generator = mapper.createGenerator(writer)) {
    // Write tokens and objects
}
```

A generator created by the mapper uses the mapper as its `ObjectCodec`. The codec is the bridge allowing the generator to invoke Databind serialization when encountering a Java object.

Another option is creating the generator from `JsonFactory` and attaching the codec:

```java
JsonGenerator generator = mapper.getFactory().createGenerator(writer);
generator.setCodec(mapper);
```

Typically, `mapper.createGenerator(...)` is clearer and more convenient because the mapper creates the generator from its own factory and attaches the appropriate codec configuration.

### 2.1. Writing a Java object with writeObject()

`JsonGenerator.writeObject(value)` asks the codec to serialize the object at the generator's current position. Example:

```java
StringWriter output = new StringWriter();

try (JsonGenerator generator = mapper.createGenerator(output)) {
    generator.writeStartObject();
    generator.writeStringField("event", "user-created");
    generator.writeNumberField("version", 1);

    generator.writeFieldName("payload");
    generator.writeObject(user);

    generator.writeEndObject();
}

String json = output.toString();
```

After `writeFieldName("payload")`, the generator is expecting the value of the `payload` field. `writeObject(user)` writes the `User` object at that exact position. Jackson applies `User`'s serializer, including rules such as `@JsonProperty`, `@JsonIgnore`, naming strategies, modules, and registered custom serializers.

The output looks like:

```json
{
  "event": "user-created",
  "version": 1,
  "payload": {
    "id": 25,
    "name": "An"
  }
}
```

Brackets, commas, and character escaping are handled by the generator. There is no need to concatenate strings manually for the nested object.

### 2.2. Writing objects as array elements

`writeObject()` can also write an object as an element of an array:

```java
try (JsonGenerator generator = mapper.createGenerator(output)) {
    generator.writeStartArray();
    generator.writeObject(user1);
    generator.writeObject(user2);
    generator.writeEndArray();
}
```

Each `writeObject()` call writes one complete JSON value. If the object is a POJO, Jackson invokes the corresponding serializer; if the object is a scalar type or collection, Databind handles it according to its data type and active configuration.

### 2.3. Requirements for writeObject() to work

`JsonGenerator` needs an `ObjectCodec` to serialize general Java objects. When created from `ObjectMapper`, the codec is already attached. If creating a generator from a standalone `JsonFactory`, attach a suitable mapper or codec using `setCodec()`.

Without a codec, basic token operations like `writeString()` or `writeNumber()` still work, but the generator cannot look up a Databind serializer for an arbitrary POJO. In that case, `writeObject()` may fail or fail to serialize POJOs as expected.

## 3. Combining Manual Tokens with Object Serializers

A useful pattern is writing an envelope with the generator and delegating the payload to Jackson.

Suppose we have a DTO:

```java
public class User {
    private long id;
    private String name;

    public User() {
    }

    public User(long id, String name) {
        this.id = id;
        this.name = name;
    }

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Code writing the envelope:

```java
static void writeEvent(
        ObjectMapper mapper,
        Writer output,
        String eventName,
        User user) throws IOException {

    try (JsonGenerator generator = mapper.createGenerator(output)) {
        generator.writeStartObject();
        generator.writeStringField("event", eventName);
        generator.writeNumberField("schemaVersion", 1);
        generator.writeFieldName("payload");
        generator.writeObject(user);
        generator.writeEndObject();
    }
}
```

The fixed-structure metadata is written directly. The payload is still serialized according to the `User` model, avoiding duplicating the logic for writing every field of the DTO.

### 3.1. Writing payloads of different types

If an envelope can carry different payload types, the generator can write common metadata and then serialize the object based on its runtime type:

```java
static void writeMessage(
        ObjectMapper mapper,
        JsonGenerator generator,
        String type,
        Object payload) throws IOException {

    generator.writeStartObject();
    generator.writeStringField("type", type);
    generator.writeFieldName("payload");
    generator.writeObject(payload);
    generator.writeEndObject();
}
```

Jackson selects a serializer based on the runtime type of `payload` and any polymorphism configuration if present. If the system needs an explicit type-discriminator contract, write the `type` field according to the application's rules and configure deserialization accordingly. Writing an event name manually does not automatically register subtypes or enable polymorphic deserialization.

### 3.2. Writing null values

If the nested object may be null:

```java
generator.writeFieldName("payload");
generator.writeObject(payload);
```

Jackson applies the configured null serializer and normally writes JSON `null`. If the contract requires omitting the field when null, the code controlling the envelope can check beforehand:

```java
if (payload != null) {
    generator.writeFieldName("payload");
    generator.writeObject(payload);
}
```

Note that `@JsonInclude` on a DTO controls properties inside that DTO. It does not automatically decide whether to write the envelope field `payload` when that field is written manually by the generator. That decision belongs to the code controlling the envelope.

## 4. Writing Objects Inside a Custom JsonSerializer

A custom serializer receives a `JsonGenerator` and a `SerializerProvider`:

```java
public class AuditEventSerializer extends StdSerializer<AuditEvent> {
    public AuditEventSerializer() {
        super(AuditEvent.class);
    }

    @Override
    public void serialize(
            AuditEvent value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("eventType", value.getEventType());

        generator.writeFieldName("actor");
        provider.defaultSerializeValue(value.getActor(), generator);

        generator.writeFieldName("payload");
        provider.defaultSerializeValue(value.getPayload(), generator);

        generator.writeEndObject();
    }
}
```

Here:

- `generator` writes the object structure and scalar fields.
- `provider` looks up the appropriate serializer for nested objects.
- `defaultSerializeValue()` writes the value using the default or custom serializer registered for that runtime type.

For instance, if `actor` is a `User`, Jackson uses `User`'s serializer. If `payload` is a type with its own custom serializer, that serializer is invoked without `AuditEventSerializer` needing to know the details of the payload structure.

### 4.1. Using defaultSerializeField()

When writing both a field name and a nested object value, `SerializerProvider.defaultSerializeField()` simplifies the code:

```java
provider.defaultSerializeField("actor", value.getActor(), generator);
provider.defaultSerializeField("payload", value.getPayload(), generator);
```

This is equivalent to calling `writeFieldName()` followed by `defaultSerializeValue()`. It also uses the provider's serializer and null-serializer mechanisms.

A complete serializer can be written as:

```java
public class AuditEventSerializer extends StdSerializer<AuditEvent> {
    public AuditEventSerializer() {
        super(AuditEvent.class);
    }

    @Override
    public void serialize(
            AuditEvent value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("eventType", value.getEventType());
        provider.defaultSerializeField("actor", value.getActor(), generator);
        provider.defaultSerializeField("payload", value.getPayload(), generator);
        generator.writeEndObject();
    }
}
```

### 4.2. Registering a custom serializer

You can register the serializer through a `SimpleModule`:

```java
SimpleModule module = new SimpleModule("audit-module");
module.addSerializer(AuditEvent.class, new AuditEventSerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
```

Once registered, any serialization of `AuditEvent` with this mapper uses the registered serializer, including when the object is written via `generator.writeObject(event)`.

Register modules and finish configuring the mapper before using the mapper concurrently. Do not register serializers per request or mutate a shared mapper after serialization has started.

## 5. SerializerProvider and Serializer Delegation

`SerializerProvider` supplies the current serialization context: resolved serializers, configuration, contextualization, null handling, and related services. Inside a custom serializer, use the provider to serialize nested objects instead of creating a new mapper.

Commonly used methods:

| Method | Effect |
|---|---|
| `defaultSerializeValue(value, generator)` | Writes a value using an appropriate serializer without a field name. |
| `defaultSerializeField(name, value, generator)` | Writes the field name and serializes the corresponding value. |
| `findValueSerializer(type, property)` | Finds a serializer for a value type in a property context. |
| `findTypedValueSerializer(type, cache, property)` | Finds a serializer that handles type information if configured. |
| `defaultSerializeNull(generator)` | Writes JSON null using the default null serializer. |

In most custom serializers, `defaultSerializeValue()` or `defaultSerializeField()` is sufficient. Look up serializers manually only when caching or controlling contextual/type serializers specifically.

### 5.1. Why not create a new ObjectMapper inside a serializer?

Do not do the following:

```java
@Override
public void serialize(
        AuditEvent value,
        JsonGenerator generator,
        SerializerProvider provider) throws IOException {

    ObjectMapper mapper = new ObjectMapper();
    mapper.writeValue(generator, value.getPayload());
}
```

A new mapper will not necessarily share the same modules, naming strategy, mix-ins, custom serializers, or settings as the application's mapper. It also incurs initialization overhead and can cause infinite recursion if it re-serializes the same type currently being handled.

Use `provider.defaultSerializeValue(value.getPayload(), generator)`. This keeps the payload in the same serialization context and reuses configured serializers.

### 5.2. Avoiding recursion by re-invoking the same serializer

Inside a custom serializer for `AuditEvent`, the following is wrong:

```java
provider.defaultSerializeValue(value, generator);
```

`value` is still an `AuditEvent`, so the provider looks up `AuditEventSerializer` again, calls `serialize()` again, and loops infinitely.

Inside a type's serializer, write the required fields or delegate to serializers for child types. If the goal is to extend the default bean serializer for the same type, a dedicated design such as a serializer modifier or delegating serializer is needed; do not directly call back into the current serializer through the provider.

## 6. Combining Default and Custom Serializers for Child Objects

A custom serializer does not need to know every object type that may appear inside. For example, `Envelope` contains `User`, `List<Order>`, and a timestamp:

```java
public class Envelope {
    private String requestId;
    private Instant createdAt;
    private User user;
    private List<Order> orders;

    // Constructors, getters, and setters
}
```

The serializer can write the metadata itself and delegate child objects:

```java
public class EnvelopeSerializer extends StdSerializer<Envelope> {
    public EnvelopeSerializer() {
        super(Envelope.class);
    }

    @Override
    public void serialize(
            Envelope value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("requestId", value.getRequestId());

        provider.defaultSerializeField("createdAt", value.getCreatedAt(), generator);
        provider.defaultSerializeField("user", value.getUser(), generator);
        provider.defaultSerializeField("orders", value.getOrders(), generator);

        generator.writeEndObject();
    }
}
```

If the mapper has `JavaTimeModule` registered, `Instant` is serialized according to Java Time settings. If `User` or `Order` has annotations or custom serializers, those rules still apply. The envelope serializer only determines the outer field order and structure.

This is a major benefit of delegation: the composite serializer does not have to duplicate logic for each nested type.

## 7. Writing Collections and Maps with Generator + Serializers

When you want to control the container while still using serializers for individual elements, you can open the array manually and write objects one by one:

```java
generator.writeArrayFieldStart("users");
for (User user : users) {
    generator.writeObject(user);
}
generator.writeEndArray();
```

For a map, write each entry's field name and then serialize its value:

```java
generator.writeObjectFieldStart("usersById");
for (Map.Entry<String, User> entry : usersById.entrySet()) {
    generator.writeFieldName(entry.getKey());
    generator.writeObject(entry.getValue());
}
generator.writeEndObject();
```

If container-level control is unnecessary, you can simply delegate the entire collection:

```java
generator.writeFieldName("users");
generator.writeObject(users);
```

Jackson serializes the collection and each element according to the configured serializers. Opening the array/map manually is only needed when inserting metadata, filtering elements, or changing structural order/formatting.

## 8. Pretty Printing and Generator Configuration

The generator can write compact or readable JSON. To use the default pretty printer:

```java
try (JsonGenerator generator = mapper.createGenerator(writer)) {
    generator.useDefaultPrettyPrinter();
    generator.writeStartObject();
    generator.writeStringField("event", "user-created");
    generator.writeFieldName("payload");
    generator.writeObject(user);
    generator.writeEndObject();
}
```

The pretty printer formats both manually written tokens and tokens emitted by object serializers, because all of them flow through the same generator.

Generator features can be configured before writing begins. For example, `StreamWriteFeature.AUTO_CLOSE_TARGET` controls whether the output target is closed when the generator closes. If the target is managed by the caller and must remain usable after closing the generator, disable auto-close appropriately or manage the target's lifecycle in an outer scope.

Do not change generator configuration midway through writing a JSON structure if doing so could produce inconsistent output. Formatting configuration should be set before emitting the first token.

## 9. Output and Resource Management

`JsonGenerator` implements `Closeable`. Closing the generator completes auto-closeable structures, flushes buffered data, and releases internal buffers. Use `try-with-resources` to prevent resource leaks:

```java
try (OutputStream output = Files.newOutputStream(path);
     JsonGenerator generator = mapper.createGenerator(output)) {

    generator.writeStartObject();
    generator.writeStringField("status", "ok");
    generator.writeEndObject();
}
```

If the generator is created on a `Writer` or `OutputStream` owned by another component, clarify who is responsible for closing the target. `AUTO_CLOSE_TARGET` is typically enabled by default; disable it when the target must remain open after the generator closes.

For byte output requiring a specific encoding, create the generator with the appropriate overload or provide an `OutputStreamWriter` with an explicit charset. Example:

```java
try (Writer writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8);
     JsonGenerator generator = mapper.createGenerator(writer)) {
    // Write JSON
}
```

Do not close the target before the generator finishes. If multiple components write to the same stream, ensure operations are sequential and jointly conform to a valid JSON structure.

## 10. Comparing Ways to Write Objects

| Approach | Appropriate when | Key considerations |
|---|---|---|
| `generator.writeObject(value)` | Writing tokens manually and inserting an object | Generator must have a suitable codec |
| `provider.defaultSerializeValue(value, generator)` | Inside a custom serializer and serializing a child object | Uses the current serialization context |
| `provider.defaultSerializeField(name, value, generator)` | Need to write a field name and serialize a child value | Useful inside custom serializers |
| `mapper.writeValue(output, value)` | Serializing a complete single value to output | Mapper controls the entire write operation |
| `mapper.writerFor(type).writeValue(generator, value)` | Need a writer with a specific root type/configuration | Must understand generator and writer lifecycles |

When controlling structure manually with a generator, `writeObject()` or `SerializerProvider` is usually the most natural. When simply writing a complete object, `ObjectMapper.writeValue()` is simpler.

## 11. Common Pitfalls

### Generator lacks a codec

Scalar tokens can still be written normally, but writing POJOs with `writeObject()` requires a codec. Create the generator via `mapper.createGenerator()` or attach the mapper via `generator.setCodec(mapper)`.

### Writing a field name in the wrong position

`writeFieldName()` is valid only when the generator is inside an object and expecting a field. Inside an array, write values directly with `writeObject()` or scalar methods. Track start/end structural state to avoid producing invalid JSON.

### Serializing a nested object into a JSON string

Do not call `mapper.writeValueAsString(child)` and write that string with `writeStringField()`. That produces a JSON string containing JSON text instead of a nested object. Use `writeObject(child)` or `defaultSerializeField()` to write the proper JSON type.

Incorrect example:

```java
generator.writeStringField("payload", mapper.writeValueAsString(user));
```

Output will look like `"payload": "{\"id\":25,...}"`, meaning payload is a string.

Correct example:

```java
generator.writeFieldName("payload");
generator.writeObject(user);
```

Output looks like `"payload": {"id":25,...}`, meaning payload is an object.

### Creating a new mapper inside a custom serializer

A new mapper can lose configuration/modules and cause recursion. Use `SerializerProvider` to delegate nested objects.

### Calling the serializer for the current type recursively

Calling `provider.defaultSerializeValue(value, generator)` inside the serializer for the same type can invoke that serializer infinitely. Write the fields directly or delegate to child types.

### Closing the generator too early

Once a generator is closed, no further tokens can be written to it. Close it only where the output lifecycle is owned; if a generator is passed into a helper, the helper should generally not close the caller's generator.

### Expecting @JsonInclude to affect manually written envelope fields

Inclusion annotations on a child DTO only affect properties inside that DTO. Envelope fields written directly by the generator must be conditionally written or omitted by the controlling code.

## 12. Complete Example: An Envelope Serializer Delegating the Payload

The following example combines a custom serializer module, a generator, and the default serializer of a child DTO:

```java
public class EventEnvelope {
    private final String event;
    private final Object payload;

    public EventEnvelope(String event, Object payload) {
        this.event = event;
        this.payload = payload;
    }

    public String getEvent() {
        return event;
    }

    public Object getPayload() {
        return payload;
    }
}

public class EventEnvelopeSerializer extends StdSerializer<EventEnvelope> {
    public EventEnvelopeSerializer() {
        super(EventEnvelope.class);
    }

    @Override
    public void serialize(
            EventEnvelope value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("event", value.getEvent());
        generator.writeNumberField("version", 1);

        if (value.getPayload() != null) {
            provider.defaultSerializeField("payload", value.getPayload(), generator);
        }

        generator.writeEndObject();
    }
}
```

Registering the serializer:

```java
SimpleModule eventModule = new SimpleModule("event-module");
eventModule.addSerializer(EventEnvelope.class, new EventEnvelopeSerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(eventModule);
```

Serializing the envelope:

```java
EventEnvelope envelope = new EventEnvelope(
    "user-created",
    new User(25, "An")
);

StringWriter output = new StringWriter();
try (JsonGenerator generator = mapper.createGenerator(output)) {
    generator.writeObject(envelope);
}

System.out.println(output);
```

Here, the generator invokes `EventEnvelopeSerializer` through the mapper. The serializer writes `event` and `version` using manual tokens, then uses the provider to serialize the `User` payload. The result looks like:

```json
{
  "event": "user-created",
  "version": 1,
  "payload": {
    "id": 25,
    "name": "An"
  }
}
```

If the payload is another Java type, the provider resolves the corresponding serializer registered on the mapper. The envelope serializer does not need to know the detailed structure of every payload.

## 13. Selection Principles

- Use a generator to control JSON structure, field order, metadata, or sequential processing.
- Use `generator.writeObject()` when outside a custom serializer and the generator has a codec attached.
- Use `SerializerProvider.defaultSerializeValue()` or `defaultSerializeField()` when writing a custom serializer and needing to serialize child objects.
- Register custom serializers via modules before sharing the mapper.
- Do not create a new `ObjectMapper` inside a serializer; keep the same serialization context.
- Do not serialize a child object to a String and write it as a JSON string when the goal is a nested object/array.
- Track object/array state and write field names only in valid positions.
- Clarify ownership of the generator and output target, and close resources in the appropriate scope.

## Conclusion

`JsonGenerator` and Databind serializers can write together to the same output. The generator controls the application-defined tokens and structure; `writeObject()` or `SerializerProvider` delegates nested objects to the appropriate serializers. Creating the generator from `ObjectMapper` preserves the shared codec and configuration, while custom serializers can use the provider to reuse default or registered serializers for child types. This combination produces JSON sequentially, cleanly, and extensibly without manual string building or duplicating object-mapping logic.
