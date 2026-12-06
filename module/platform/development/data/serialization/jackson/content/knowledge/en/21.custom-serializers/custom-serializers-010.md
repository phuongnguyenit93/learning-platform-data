# Keeping Shared Serializers Free of Per-Request Mutable State

Jackson typically instantiates and reuses serializers throughout the lifetime of an `ObjectMapper`. Serializers can be cached so subsequent JSON writes do not have to rebuild metadata and serialization logic. Therefore, a custom serializer must be designed as a safely reusable component: it must never hold state that changes per request, per user, or per write operation.

A common bug is placing the current locale, timezone, logged-in user, field-hiding flag, or a temporary value into a serializer field. When multiple requests run concurrently, the same serializer instance may be invoked interleaved across threads. One request can overwrite another request's state, producing wrong JSON, leaking data across requests, or creating hard-to-reproduce bugs.

The core principle is that **shared serializers only hold immutable configuration; data that varies per write must live in local variables or the context of that specific write**. For configuration fixed per property, use `ContextualSerializer` to create new instances holding immutable settings. For dynamic per-operation data, pass it via `ObjectWriter` and read it from `SerializerProvider`.

## 1. Why can a serializer be shared?

Custom serializers are typically registered through a module:

~~~java
SimpleModule module = new SimpleModule();
module.addSerializer(Money.class, new MoneySerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
~~~

Once configured, the mapper can be reused for many serializations. Jackson also caches resolved serializers for data types. Thus, never assume each call to `writeValueAsString()` constructs a fresh serializer.

`ObjectMapper` is designed to be safely reused across multiple threads once configuration is complete. The critical condition is not mutating mapper configuration while read/write operations are occurring. Custom serializers inside that pipeline must follow the same concurrency discipline.

For example, the same mapper can serve two requests:

~~~java
String first = mapper.writeValueAsString(orderA);
String second = mapper.writeValueAsString(orderB);
~~~

If both requests run on different threads, Jackson may invoke the same serializer instance on two objects almost simultaneously. When the serializer holds no shared mutable state, this is normal and safe.

## 2. Distinguishing immutable configuration and per-request state

Not every field in a serializer is wrong. Distinguish what kind of data the field holds:

| Data type | Example | Safe to store in a shared serializer? |
|---|---|---|
| Immutable configuration | Fixed decimal scale, fixed format name | Yes, if set before use and never mutated |
| Property metadata | Field annotation, property name, per-property rule | Yes, via immutable contextual serializers |
| State of a single serialization | Request locale, request timezone, current user | No |
| Mutable buffers | `StringBuilder`, shared `DateFormat`, temporary char arrays | No, unless synchronization and lifecycle are tightly controlled |
| Request-dependent objects | `HttpServletRequest`, `SecurityContext`, session | No |
| Immutable precomputed data | Unmodifiable lookup tables, immutable formatters | Yes |

A serializer may contain `final` fields referencing immutable configuration. What must be avoided is mutating a field inside `serialize()` to reflect the current request.

Example of immutable configuration:

~~~java
public final class FixedScaleSerializer
        extends JsonSerializer<BigDecimal> {

    private final int scale;

    public FixedScaleSerializer(int scale) {
        this.scale = scale;
    }

    @Override
    public void serialize(
            BigDecimal value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {
        generator.writeNumber(
            value.setScale(scale, RoundingMode.HALF_UP)
        );
    }
}
~~~

`scale` is passed to the constructor and never changes after the serializer is created. Multiple threads can read this field concurrently without locking.

## 3. Dangerous pattern: storing mutable state in fields

Suppose an application wants to format numbers according to the user's locale. The following code is problematic:

~~~java
public class UnsafeMoneySerializer extends JsonSerializer<Money> {

    private Locale currentLocale;
    private NumberFormat formatter;

    public void setLocale(Locale locale) {
        this.currentLocale = locale;
        this.formatter = NumberFormat.getNumberInstance(locale);
    }

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeString(
            formatter.format(value.amount())
        );
    }
}
~~~

Suppose request A calls `setLocale(Locale.US)`, request B calls `setLocale(Locale.GERMANY)`, and both serialize. Request A may receive request B's formatter. Moreover, `NumberFormat` is not safe when used and mutated concurrently by multiple threads.

Another variant is mutating fields directly inside `serialize()`:

~~~java
// Do not do this:
this.currentLocale = localeFromRequest;
this.formatter = createFormatter(currentLocale);
~~~

This is shared mutable state. One write operation can corrupt the result of another.

The consequence may be worse than wrong formatting. If state is used to decide which fields to emit, private data from one request can leak into the JSON of another request.

## 4. Correct pattern: use local variables inside serialize()

If a value only needs to exist while serializing a single object, make it a local variable:

~~~java
public class SafeMoneySerializer extends JsonSerializer<Money> {

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        NumberFormat formatter =
            NumberFormat.getNumberInstance(Locale.US);
        formatter.setMinimumFractionDigits(2);
        formatter.setMaximumFractionDigits(2);

        generator.writeString(formatter.format(value.amount()));
    }
}
~~~

Each call to `serialize()` gets its own formatter. Two threads never share that formatter, so there are no modification races.

On the other hand, creating a formatter per invocation has allocation cost. If optimization is needed, use an immutable, thread-safe formatter, or pass dynamic configuration via context and construct a local mutable object accordingly. Do not optimize by storing a mutable object in a shared field without an explicit synchronization design.

Different formatting APIs have different thread-safety characteristics:

| API | Characteristics | Appropriate usage |
|---|---|---|
| `NumberFormat` / `DecimalFormat` | Stateful and not thread-safe | Create locally per use or manage per-thread |
| `SimpleDateFormat` | Mutable, not thread-safe | Avoid keeping in singleton serializers |
| `DateTimeFormatter` | Immutable and thread-safe | Can be shared if pattern/locale are fixed |
| `StringBuilder` | Mutable | Create locally in each serialization |
| `ObjectMapper` | Reusable once fully configured | Do not mutate configuration while in use |

## 5. Complete stateless serializer

Example of a serializer writing `Money` as a JSON object with `amount` and `currency`:

~~~java
public record Money(BigDecimal amount, String currency) {
}
~~~

~~~java
public final class MoneySerializer extends JsonSerializer<Money> {

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeStartObject();
        generator.writeNumberField("amount", value.amount());
        generator.writeStringField("currency", value.currency());
        generator.writeEndObject();
    }
}
~~~

The serializer has no mutable fields. Each call simply reads `value`, uses the passed-in `generator` and `provider`, and writes JSON.

Register the serializer:

~~~java
SimpleModule moneyModule = new SimpleModule();
moneyModule.addSerializer(Money.class, new MoneySerializer());

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(moneyModule);
~~~

The `MoneySerializer` instance can be shared safely. It retains no reference to the `Money` object, `JsonGenerator`, or `SerializerProvider` after the method returns.

## 6. Do not retain JsonGenerator or SerializerProvider in fields

`JsonGenerator` and `SerializerProvider` belong to a single write operation. Jackson passes them into `serialize()` so the serializer works inside the active context.

Avoid doing this:

~~~java
public class UnsafeSerializer extends JsonSerializer<Money> {
    private JsonGenerator lastGenerator;
    private SerializerProvider lastProvider;

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {
        lastGenerator = generator;
        lastProvider = provider;
        // ...
    }
}
~~~

Retaining these references can leak resources, hold onto old request objects, and cause cross-operation access. The generator may also already be closed once writing finishes.

Use them directly within the method scope:

~~~java
@Override
public void serialize(
        Money value,
        JsonGenerator generator,
        SerializerProvider provider) throws IOException {
    Object option = provider.getAttribute("display-option");
    // Use option for the current write
}
~~~

A serializer should never close the generator or flush output managed by Jackson. It only writes its value's contents according to the generator protocol.

## 7. Passing dynamic data via ObjectWriter attributes

Sometimes a serializer genuinely needs a value that varies per write operation, such as display locale, report export timezone, or presentation mode. There is no need to store that value in a serializer field. You can attach attributes to an `ObjectWriter`.

`ObjectWriter` is the configuration object for a write operation. Methods like `withAttribute()` return a new writer with the corresponding context attribute without mutating the original writer.

~~~java
ObjectWriter vietnameseWriter = mapper.writer()
    .withAttribute(
        MoneySerializer.DISPLAY_LOCALE,
        Locale.forLanguageTag("vi-VN")
    );

ObjectWriter usWriter = mapper.writer()
    .withAttribute(
        MoneySerializer.DISPLAY_LOCALE,
        Locale.US
    );
~~~

The serializer reads the attribute from the active operation's `SerializerProvider`:

~~~java
public final class MoneySerializer extends JsonSerializer<Money> {

    public static final Object DISPLAY_LOCALE =
        MoneySerializer.class.getName() + ".displayLocale";

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        Object attribute = provider.getAttribute(DISPLAY_LOCALE);
        Locale locale = attribute instanceof Locale
            ? (Locale) attribute
            : Locale.US;

        NumberFormat formatter = NumberFormat.getNumberInstance(locale);
        formatter.setMinimumFractionDigits(2);
        formatter.setMaximumFractionDigits(2);

        generator.writeStartObject();
        generator.writeNumberField("amount", value.amount());
        generator.writeStringField(
            "displayAmount",
            formatter.format(value.amount()) + " " + value.currency()
        );
        generator.writeStringField("currency", value.currency());
        generator.writeEndObject();
    }
}
~~~

Using the two writers:

~~~java
Money money = new Money(new BigDecimal("1234.50"), "USD");

String viJson = vietnameseWriter.writeValueAsString(money);
String usJson = usWriter.writeValueAsString(money);
~~~

With different locales, `displayAmount` can use different thousands and decimal separators. The `amount` value remains a standard, locale-independent JSON number.

The key point is that `locale` is never written to a field on `MoneySerializer`. It is attached to the writer's context and read during the corresponding serialization. The mutable formatter is created as a local variable so it is never shared across threads.

## 8. Attributes are not global ObjectMapper configuration

Do not mutate a static variable or mapper configuration before each request to pass dynamic information:

~~~java
// Avoid using global state like this:
CurrentRequest.setLocale(requestLocale);
String json = mapper.writeValueAsString(value);
~~~

If two requests simultaneously update `CurrentRequest` or a shared field, data can overwrite each other. `ThreadLocal` does not automatically solve everything either: thread pools reuse threads, values can linger if not cleared properly, and asynchronous execution can hop threads.

Instead, create a writer with its own attribute:

~~~java
String json = mapper.writer()
    .withAttribute(
        MoneySerializer.DISPLAY_LOCALE,
        requestLocale
    )
    .writeValueAsString(value);
~~~

Each writer holds configuration for one operation or group of operations. You can create a writer per request, or reuse a writer if its attributes are fixed.

`ObjectWriter` is immutable; calling `withAttribute()` returns a new writer. This lets multiple writers with different attributes safely share one configured `ObjectMapper`.

## 9. When to use ContextualSerializer?

`ContextualSerializer` fits when a serializer needs fixed metadata about the property being serialized. For example:

- One monetary property has scale 0 while another has scale 2.
- A field has a custom display rule declared via an annotation.
- A property needs formatting according to a fixed pattern in the model.

This information is tied to the bean's structure and does not change from request to request. Jackson calls `createContextual()` so the serializer can return an instance tailored to the current property.

Annotation example:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.FIELD, ElementType.METHOD})
public @interface DecimalScale {
    int value();
}
~~~

Serializer:

~~~java
public final class ScaledDecimalSerializer
        extends JsonSerializer<BigDecimal>
        implements ContextualSerializer {

    private final int scale;

    public ScaledDecimalSerializer() {
        this(2);
    }

    private ScaledDecimalSerializer(int scale) {
        this.scale = scale;
    }

    @Override
    public JsonSerializer<?> createContextual(
            SerializerProvider provider,
            BeanProperty property) throws JsonMappingException {

        if (property == null) {
            return this;
        }

        DecimalScale annotation =
            property.getAnnotation(DecimalScale.class);

        if (annotation == null || annotation.value() == scale) {
            return this;
        }

        return new ScaledDecimalSerializer(annotation.value());
    }

    @Override
    public void serialize(
            BigDecimal value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        generator.writeNumber(
            value.setScale(scale, RoundingMode.HALF_UP)
        );
    }
}
~~~

Applied on a model:

~~~java
public class Invoice {
    @DecimalScale(0)
    @JsonSerialize(using = ScaledDecimalSerializer.class)
    private BigDecimal itemCount;

    @DecimalScale(2)
    @JsonSerialize(using = ScaledDecimalSerializer.class)
    private BigDecimal totalAmount;

    // Getters and setters
}
~~~

Jackson can create contextual serializers with the matching scale for each property. The returned instance holds a `final` field that is never mutated inside `serialize()`.

## 10. ContextualSerializer must return a new instance, not mutate the existing one

An incorrect implementation keeps one serializer and updates its field when Jackson contextualizes a property:

~~~java
// Avoid:
public JsonSerializer<?> createContextual(
        SerializerProvider provider,
        BeanProperty property) {
    this.scale = findScale(property);
    return this;
}
~~~

Jackson may reuse the original serializer or cache contextualized serializers. If the instance is shared across multiple properties, updating `scale` for a later property can alter the result of an earlier property.

The right pattern is:

~~~java
return new ScaledDecimalSerializer(configuredScale);
~~~

The new instance carries immutable configuration. The original serializer stays untouched. If the metadata matches the current configuration, returning `this` is fine because no state changes.

`createContextual()` is the place to inspect property metadata and build the matching serializer configuration. It is not the place to store the current request's locale or user. Property metadata is generally static over the mapper's lifetime, whereas request data must be passed per operation.

## 11. Distinguishing ContextualSerializer and SerializerProvider attributes

The two mechanisms serve different kinds of information:

| Mechanism | Used for | Lifetime |
|---|---|---|
| `ContextualSerializer` | Configuration tied to a property, such as scale, pattern, annotation | Tied to property metadata and contextual serializer |
| `ObjectWriter` attributes | Data varying per write operation, such as locale or display mode | Tied to the writer/context of the write |
| Local variables in `serialize` | Temporary values or mutable objects used only during one call | Exists only during the method invocation |
| `final` fields on the serializer | Shared immutable configuration | Serializer lifetime |

You can combine a contextual serializer and provider attributes if both are genuinely needed. For instance, a property has a fixed scale while its display locale varies per request. Then `scale` resides in the contextual serializer and `locale` resides in a provider attribute.

Do not use contextualization to pass request data, because serializers can be created or cached before any request arrives. Likewise, do not use provider attributes for static property metadata when annotations express it more clearly.

## 12. Passing multiple attributes for a single write

`ObjectWriter` supports attaching multiple attributes:

~~~java
Map<Object, Object> attributes = new HashMap<>();
attributes.put(MoneySerializer.DISPLAY_LOCALE, Locale.GERMANY);
attributes.put("display-mode", "verbose");

ObjectWriter writer = mapper.writer()
    .withAttributes(attributes);
~~~

The serializer can then read the needed values:

~~~java
Object localeValue =
    provider.getAttribute(MoneySerializer.DISPLAY_LOCALE);

Object displayMode = provider.getAttribute("display-mode");
~~~

Use stable keys and avoid generic strings that could collide across modules. A private `static final` constant on the serializer or a dedicated key class reduces collisions.

Do not put an entire request or session object into attributes if the serializer only needs one small value. Passing only the required data, such as a `Locale` or a presentation-mode enum, reduces coupling and avoids accidentally holding large references.

## 13. Attributes should not replace domain object data

A serializer can use attributes to adjust presentation, but should not turn them into a required source of business data.

Reasonable examples:

- Locale affecting only a `displayAmount` field.
- Timezone affecting only a UI-oriented timestamp string.
- Verbose mode deciding whether extra presentation metadata is emitted.

Examples to reconsider:

- A user ID in an attribute deciding the object's owner value.
- An attribute deciding whether a payment is accepted.
- A serializer querying a database to check permission state.
- A serializer using context to change the business meaning of a field.

A serializer should be responsible for representing data already decided by the business layer. If output values depend on permissions, transaction state, or queried data, prepare the appropriate DTO/response model before serialization.

## 14. Do not use serializers to enforce authorization

A dangerous design flaw is hiding sensitive fields by checking the current user inside a serializer:

~~~java
// Avoid using a serializer as an authorization check point:
if (SecurityContextHolder.getContext()
        .getAuthentication().getAuthorities().contains(adminRole)) {
    generator.writeStringField("secret", value.secret());
}
~~~

The serializer then becomes coupled to global security state, hard to test in isolation, and prone to picking up the wrong context in async or background jobs.

Perform authorization checks in the controller/service and build the proper response DTO:

~~~java
UserResponse response = userService.createResponseFor(currentUser, user);
String json = mapper.writeValueAsString(response);
~~~

If a system has permission-based presentation policies and still chooses a shared serializer, context must be passed explicitly and must not be treated as a substitute for authorization. Permission checks must still happen before sensitive data ever enters the response.

## 15. Avoid storing request, session, and ThreadLocal in serializers

Serializers typically live in the shared infrastructure layer, while requests and sessions are short-lived. Keeping such references in fields can:

- Retain request objects after the request has finished.
- Cause request A's data to appear inside request B.
- Fail when the serializer is called from a thread without a request context.
- Couple unit tests to a web environment.
- Fail when serializing in background jobs or message consumers.

Avoid writing:

~~~java
public class RequestAwareSerializer extends JsonSerializer<Report> {
    private HttpServletRequest request;
    private UserSession session;
}
~~~

Instead, pass the needed data via the response model or `ObjectWriter` attributes:

~~~java
ObjectWriter writer = mapper.writer()
    .withAttribute("report-locale", locale);

String json = writer.writeValueAsString(report);
~~~

In web frameworks, extract request details in the controller/service layer, then pass explicit values down to the serialization layer.

## 16. ThreadLocal is not a default choice

`ThreadLocal` can isolate data per thread, but it does not automatically make a serializer safe in every environment.

Problems:

- Thread pools reuse threads across requests.
- Without timely `remove()` calls, stale values can be reused.
- `CompletableFuture`, reactive pipelines, and async execution can switch threads.
- Context passing becomes implicit and hard to inspect.
- Tests may execute on different threads from the real application.

If a legacy library forces `ThreadLocal` usage, explicitly manage setting, restoring, and removing in `finally`. With Jackson, however, `ObjectWriter.withAttribute()` or explicit response DTOs are usually much clearer.

## 17. Are shared formatters and caches safe?

Not every cache is dangerous. A read-only cache holding immutable values that is safely constructed can be shared. What matters is what the cache holds and whether items mutate after sharing.

For example, `DateTimeFormatter`:

~~~java
private static final DateTimeFormatter FORMATTER =
    DateTimeFormatter.ofPattern("uuuu-MM-dd");
~~~

`DateTimeFormatter` is immutable and thread-safe, so it can be shared when pattern and locale are fixed.

Conversely:

~~~java
private static final SimpleDateFormat FORMATTER =
    new SimpleDateFormat("yyyy-MM-dd");
~~~

`SimpleDateFormat` is mutable and not thread-safe. Concurrent calls to `format()` can produce corrupted results.

For per-locale formatter caches, a concurrent cache can be used if cached values are safe under concurrent access. However, a `Map<Locale, NumberFormat>` is still unsafe if multiple threads use and mutate the same `NumberFormat`. You can cache a factory or immutable configuration and build local formatters instead.

## 18. Configure serializers before ObjectMapper is used

`ObjectMapper` should be completely configured before handling requests. For example:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(moneyModule)
    .build();
~~~

Once the mapper is shared:

- Do not register additional serializers ad hoc while requests are running.
- Do not change naming strategies or visibility settings per request.
- Do not toggle global features to serve a single response.
- Do not alter the module registry between writes.

If different operations need different configurations, create `ObjectWriter` or `ObjectReader` instances instead of mutating the shared mapper.

~~~java
ObjectWriter compactWriter = mapper.writer()
    .with(SerializationFeature.INDENT_OUTPUT, false);

ObjectWriter prettyWriter = mapper.writer()
    .with(SerializationFeature.INDENT_OUTPUT);
~~~

The two writers have different configurations while sharing one already-configured mapper. This is the proper way to separate write options without racing on mapper state.

## 19. Can a serializer hold dependencies?

A custom serializer may need another service or component, provided shared dependencies are also safe for concurrent access.

For example, a serializer using an immutable lookup table:

~~~java
public final class StatusSerializer extends JsonSerializer<Status> {

    private final Map<Status, String> names;

    public StatusSerializer(Map<Status, String> names) {
        this.names = Map.copyOf(names);
    }

    @Override
    public void serialize(
            Status value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {
        generator.writeString(names.get(value));
    }
}
~~~

`Map.copyOf()` creates an unmodifiable copy of the input map. If values in the map are also immutable, the serializer can read the map safely from multiple threads.

Do not inject a mutable service holding request state into a serializer. If data must be queried, query it before serialization and place the result into the response object.

## 20. Cases where a serializer needs per-property configuration

A class may have two properties of the same Java type with different serialization formats. For example:

~~~java
public class Product {
    @DecimalScale(0)
    @JsonSerialize(using = ScaledDecimalSerializer.class)
    private BigDecimal unitCount;

    @DecimalScale(2)
    @JsonSerialize(using = ScaledDecimalSerializer.class)
    private BigDecimal unitPrice;
}
~~~

Do not create a singleton serializer and call `setScale()` each time a property is processed. `ContextualSerializer` solves per-property metadata cleanly.

Execution flow:

~~~text
Jackson looks up serializer for property
          |
          v
createContextual(provider, property)
          |
          v
Read annotation on property
          |
          v
Create new serializer with final config
          |
          v
serialize() only reads config and writes value
~~~

Property A receives an instance with scale 0; property B receives an instance with scale 2. There is no state mutation back and forth on a single serializer.

## 21. A serializer needing both property metadata and request attributes

For example, a decimal value has a fixed scale per property, yet needs a display string formatted by the request's locale:

~~~java
public final class LocalizedDecimalSerializer
        extends JsonSerializer<BigDecimal>
        implements ContextualSerializer {

    private final int scale;
    public static final Object LOCALE_KEY =
        LocalizedDecimalSerializer.class;

    public LocalizedDecimalSerializer() {
        this(2);
    }

    private LocalizedDecimalSerializer(int scale) {
        this.scale = scale;
    }

    @Override
    public JsonSerializer<?> createContextual(
            SerializerProvider provider,
            BeanProperty property) throws JsonMappingException {
        if (property == null) {
            return this;
        }

        DecimalScale annotation =
            property.getAnnotation(DecimalScale.class);

        return annotation == null
            ? this
            : new LocalizedDecimalSerializer(annotation.value());
    }

    @Override
    public void serialize(
            BigDecimal value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        BigDecimal normalized =
            value.setScale(scale, RoundingMode.HALF_UP);

        Object configuredLocale = provider.getAttribute(LOCALE_KEY);
        Locale locale = configuredLocale instanceof Locale
            ? (Locale) configuredLocale
            : Locale.US;

        NumberFormat formatter = NumberFormat.getNumberInstance(locale);
        formatter.setMinimumFractionDigits(scale);
        formatter.setMaximumFractionDigits(scale);

        generator.writeStartObject();
        generator.writeNumberField("value", normalized);
        generator.writeStringField(
            "display",
            formatter.format(normalized)
        );
        generator.writeEndObject();
    }
}
~~~

`scale` is property metadata stored in a `final` field on the contextual serializer. `locale` is dynamic per-write data read from the provider. The mutable formatter is created locally.

Usage example:

~~~java
ObjectWriter writer = mapper.writer()
    .withAttribute(
        LocalizedDecimalSerializer.LOCALE_KEY,
        Locale.GERMANY
    );

String json = writer.writeValueAsString(invoice);
~~~

This design keeps a clean boundary between model configuration and request context.

## 22. Avoid side effects inside serialize()

`serialize()` should convert an input value into JSON. Do not use it to:

- Mutate domain objects.
- Write to a database.
- Send messages or make HTTP calls.
- Change mapper configuration.
- Mutate shared state.
- Write to per-request static variables.

Jackson may serialize the same object multiple times, serialize for logging, or invoke a serializer in an unexpected flow. If serialization has side effects, system behavior becomes unpredictable.

Avoid:

~~~java
@Override
public void serialize(
        Order order,
        JsonGenerator generator,
        SerializerProvider provider) throws IOException {

    auditService.markExported(order.getId());
    order.setLastExportedAt(Instant.now());
    // Write JSON
}
~~~

Perform auditing or state updates in the service layer before serialization. A serializer simply takes prepared data and emits its JSON representation.

## 23. Handling errors without storing errors in fields

If a value is invalid, the serializer can report an error through `SerializerProvider`:

~~~java
if (value.amount() == null) {
    provider.reportMappingProblem(
        "Money amount must not be null"
    );
    return;
}
~~~

Or throw an appropriate `JsonMappingException`. Do not store exceptions or error information in a serializer field for later invocations to inspect. Each serialization must determine errors independently for the value currently being processed.

If path information is needed, Jackson typically attaches path info as exceptions propagate through databind. You can use `JsonMappingException.from(...)` with the appropriate context depending on your API version.

## 24. Testing shared serializers

A useful test serializes repeatedly with different attributes using the same mapper and verifies outputs do not mix:

~~~java
class MoneySerializerTest {

    private final ObjectMapper mapper = createMapper();

    @Test
    void writerAttributesDoNotLeakBetweenCalls() throws Exception {
        Money money = new Money(
            new BigDecimal("1234.50"),
            "USD"
        );

        ObjectWriter usWriter = mapper.writer()
            .withAttribute(
                MoneySerializer.DISPLAY_LOCALE,
                Locale.US
            );

        ObjectWriter germanWriter = mapper.writer()
            .withAttribute(
                MoneySerializer.DISPLAY_LOCALE,
                Locale.GERMANY
            );

        JsonNode us = mapper.readTree(
            usWriter.writeValueAsString(money)
        );
        JsonNode german = mapper.readTree(
            germanWriter.writeValueAsString(money)
        );

        assertEquals("1,234.50 USD",
            us.get("displayAmount").asText());
        assertEquals("1.234,50 USD",
            german.get("displayAmount").asText());
    }

    private static ObjectMapper createMapper() {
        SimpleModule module = new SimpleModule();
        module.addSerializer(Money.class, new MoneySerializer());

        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(module);
        return mapper;
    }
}
~~~

This test uses the same mapper and the same serializer class with two writers having different contexts. The first writer's result is unaffected by the second writer.

## 25. Testing serializers across multiple threads

To catch shared-state bugs, run multiple concurrent tasks with different contexts:

~~~java
@Test
void concurrentWritersKeepTheirOwnAttributes() throws Exception {
    Money money = new Money(
        new BigDecimal("1234.50"),
        "USD"
    );

    ObjectWriter usWriter = mapper.writer()
        .withAttribute(
            MoneySerializer.DISPLAY_LOCALE,
            Locale.US
        );

    ObjectWriter germanWriter = mapper.writer()
        .withAttribute(
            MoneySerializer.DISPLAY_LOCALE,
            Locale.GERMANY
        );

    ExecutorService executor = Executors.newFixedThreadPool(4);
    try {
        List<Callable<String>> tasks = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            ObjectWriter selected =
                i % 2 == 0 ? usWriter : germanWriter;
            tasks.add(() -> selected.writeValueAsString(money));
        }

        List<Future<String>> results = executor.invokeAll(tasks);
        for (int i = 0; i < results.size(); i++) {
            JsonNode node = mapper.readTree(results.get(i).get());
            String display = node.get("displayAmount").asText();

            if (i % 2 == 0) {
                assertEquals("1,234.50 USD", display);
            } else {
                assertEquals("1.234,50 USD", display);
            }
        }
    } finally {
        executor.shutdown();
    }
}
~~~

The example focuses on verifying that concurrent writes with independent contexts retain their formatting. In real tests, ensure task order and results correlate properly; this example builds an ordered task list and `invokeAll()` returns futures in matching order.

A concurrency test cannot mathematically prove the absence of race conditions, but it can expose bugs caused by shared mutable fields. More importantly, design the serializer with no per-request state in its fields.

## 26. Testing contextual serializers per property

With `ContextualSerializer`, verify that one property's configuration does not affect another's:

~~~java
class Invoice {
    @DecimalScale(0)
    @JsonSerialize(using = ScaledDecimalSerializer.class)
    private BigDecimal quantity = new BigDecimal("2.6");

    @DecimalScale(2)
    @JsonSerialize(using = ScaledDecimalSerializer.class)
    private BigDecimal price = new BigDecimal("10.456");

    public BigDecimal getQuantity() {
        return quantity;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

Expected output per configuration:

~~~json
{
  "quantity": 3,
  "price": 10.46
}
~~~

Tests should check both fields within the same serialization. If a serializer mutates a `scale` field on a shared instance, output can depend on the order in which properties are processed.

## 27. Per-request configuration in Spring or web frameworks

In web applications, controllers/services usually know the locale, timezone, or format requested by the user. Obtain that information at the web layer and pass it down to the writer:

~~~java
@GetMapping("/invoice/{id}")
public ResponseEntity<String> getInvoice(
        @PathVariable long id,
        Locale locale) throws JsonProcessingException {

    InvoiceResponse response = invoiceService.findResponse(id);

    String json = mapper.writer()
        .withAttribute(
            MoneySerializer.DISPLAY_LOCALE,
            locale
        )
        .writeValueAsString(response);

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_JSON)
        .body(json);
}
~~~

This example uses `ObjectMapper` directly to illustrate context passing. If an application relies on Spring `HttpMessageConverter` to serialize responses automatically, you may need a custom integration to construct writers with attributes or prepare a DTO already containing formatted display fields. Do not mutate the singleton `ObjectMapper` inside a controller to set locale for a single request.

If an API needs stable machine-readable JSON, keep numbers and timestamps in canonical, locale-independent forms. Locale-specific display strings can be additional fields or formatted at the UI layer.

## 28. When is creating separate serializer instances reasonable?

You do not always have to use a single serializer instance. When fixed configurations differ by type or property, creating separate immutable instances is appropriate:

- A scale-0 serializer and a scale-2 serializer.
- Serializers using fixed date/time patterns A and B.
- Contextual serializers per property.

What must be avoided is reusing one mutable instance and updating its configuration before each call. One immutable instance per configuration is safer.

For example:

~~~java
JsonSerializer<BigDecimal> integerSerializer =
    new FixedScaleSerializer(0);

JsonSerializer<BigDecimal> decimalSerializer =
    new FixedScaleSerializer(2);
~~~

Both serializers can be shared safely because their configuration fields are `final` and `serialize` never mutates them.

## 29. Do not use synchronized to mask a stateful design

You could synchronize `serialize` to prevent two threads from accessing a mutable formatter concurrently:

~~~java
@Override
public synchronized void serialize(
        Money value,
        JsonGenerator generator,
        SerializerProvider provider) throws IOException {
    // Use shared mutable formatter
}
~~~

This might prevent certain race conditions, but it forces all requests using the serializer to queue behind one another. It also leaves per-request field mutation as a source of logic bugs if `setLocale()` and `serialize()` are not synchronized together end-to-end.

`synchronized` does not stop request A and request B from overwriting each other's locale if `setLocale()` is outside the lock or called before `serialize()`. Nor does it prevent state leakage between invocations.

Prefer stateless designs or per-call context. Only synchronize when a truly shared mutable resource exists and lock scope, performance, and lifecycle are clearly defined.

## 30. Using controlled caches when optimization is genuinely needed

If creating a formatter per serialization incurs significant cost, consider caching across a finite set of configurations. The cache must be explicitly managed and must only return objects safe for sharing.

Avoid:

~~~java
private static final Map<Locale, NumberFormat> FORMATTERS =
    new HashMap<>();
~~~

That map is mutable and not thread-safe, and the `NumberFormat` instances inside it are also mutable and not thread-safe.

Safer options:

- Cache patterns or immutable configurations and build local formatters.
- Use `DateTimeFormatter` where appropriate for the data type.
- Use a concurrent cache whose values are immutable or not shared mutably.
- Only optimize after measuring with profiling.

If locales are unbounded, an unbounded cache can grow memory indefinitely. Consider eviction or restricting the value domain.

## 31. Common pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Request receives another request's locale format | Serializer stores locale in a shared field | Use `ObjectWriter` attributes |
| Unstable number/date results under high load | Sharing `NumberFormat` or `SimpleDateFormat` | Create locally or use immutable formatters |
| Two properties using the same serializer get wrong scales | `ContextualSerializer` mutates existing instance | Return a new serializer with `final` config |
| Old request data appears in background jobs | Serializer holds request/session or `ThreadLocal` | Pass required data explicitly |
| JSON changes after a previous serialization | Serializer has side effects or retains state | Make serializer stateless |
| Bugs only appear under multi-threading | Shared mutable fields | Eliminate per-request mutable state |
| Mapper changes behavior between requests | Mutating features/modules on singleton mapper | Configure mapper before use; create separate `ObjectWriter`s |
| Memory grows over many requests | Serializer retains generator, provider, or request | Do not store per-call references in fields |
| Tests pass alone but fail in suite | Residual shared state across calls | Clean up design; test repeatedly and concurrently |

## 32. Design process for shared serializers

When writing a custom serializer, decide where each category of data belongs in sequence:

1. List the configurations needed to represent the value.
2. Identify which configuration is fixed for the serializer.
3. Identify which configuration belongs to a property and can be read via annotations.
4. Identify which data varies per write operation.
5. Keep temporary data in local variables.
6. Pass per-call data via `ObjectWriter` attributes where appropriate.
7. Never store `JsonGenerator`, `SerializerProvider`, or request objects in fields.
8. Never call services or mutate domain state inside `serialize()`.
9. Ensure all shared fields are `final` or safe for concurrent reads.
10. Test the same mapper with multiple writers/contexts and multiple threads.

Classification diagram:

~~~text
Information needed by the serializer
          |
          +--> Fixed for every write?
          |       |
          |       +--> Final, immutable field
          |
          +--> Fixed per property?
          |       |
          |       +--> ContextualSerializer
          |            returns new, immutable instance
          |
          +--> Varies per write?
          |       |
          |       +--> ObjectWriter.withAttribute()
          |            read via SerializerProvider
          |
          +--> Purely temporary variable?
                  |
                  +--> Local variable in serialize()
~~~

## 33. Practical principles

- Treat custom serializers as components that can be cached and invoked concurrently.
- Never assume Jackson constructs a new serializer instance per request.
- Keep serializers stateless or restrict them to immutable configuration.
- Never mutate serializer fields inside `serialize()`.
- Use local variables for mutable formatters, buffers, and temporary values.
- Use `ContextualSerializer` for static per-property metadata.
- Inside `createContextual()`, return a new instance with `final` configuration instead of mutating the existing instance.
- Use `ObjectWriter.withAttribute()` for dynamic per-write data.
- Read attributes via `SerializerProvider.getAttribute()`.
- Never store requests, sessions, generators, providers, or domain objects in fields.
- Never use `ThreadLocal` as the default context-passing mechanism.
- Never use serializers for authorization, database queries, or side effects.
- Configure `ObjectMapper` and modules before sharing the mapper.
- Verify behavior with multiple writers and multiple threads.

A shared serializer is safe when its state never changes per request. Fixed configuration can live in `final` fields; property metadata should become immutable contextual instances; dynamic data should travel with the write context or stay in local variables. This separation lets a single `ObjectMapper` serve many concurrent requests without mixing data, while keeping custom serializers easier to test and maintain.
