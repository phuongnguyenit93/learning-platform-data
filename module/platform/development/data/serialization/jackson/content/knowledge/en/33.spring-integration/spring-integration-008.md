# Avoiding Mutating a Shared Mapper After Serving Begins

In a Spring application, an `ObjectMapper` is typically created once and then injected into controllers, services, message converters, or other integration components. This pattern lets the mapper be reused, preserves serializer/deserializer caches, and avoids repeated initialization cost.

However, `ObjectMapper` has mutable configuration. Before the application starts reading or writing data, you can register modules, change naming strategies, toggle features, add mix-ins, adjust visibility, or configure polymorphic typing. Once the mapper is already serving requests, continuing to alter shared configuration can produce inconsistent behavior across threads, expose different components to conflicting policies, and cause hard-to-reproduce bugs.

The core principle is to **construct and fully configure the mapper during startup, then reuse it without modifying its configuration**. When an operation needs its own policy, create a new `ObjectReader` or `ObjectWriter` from the mapper. When a subsystem requires a fundamentally different policy, create a separate mapper and finish configuring it before putting it into service.

## 1. Why Is ObjectMapper Commonly Shared?

`ObjectMapper` is Jackson's databind hub. It combines:

- `JsonFactory` for reading and writing tokens.
- Serializers and deserializers for Java types.
- Annotation introspection and naming strategies.
- Modules such as `JavaTimeModule` or `Jdk8Module`.
- Serialization and deserialization settings.
- Caches for serializer/deserializer lookups and type handling.

In Spring, the mapper is usually configured at startup and reused via dependency injection. For example, an HTTP converter uses the mapper to bind request bodies into DTOs and serialize response DTOs into JSON.

~~~text
Spring Application Context
          |
          v
  Configured ObjectMapper
          |
   +------+-------+----------+
   |              |          |
   v              v          v
Controller     Service    Message converter
   |              |          |
   +--------------+----------+
                  |
                JSON I/O
~~~

A shared mapper keeps naming strategies, modules, date/time formats, and coercion policies uniform across components. That consistency is valuable when endpoints share one JSON contract.

Reusing a mapper does not mean you can mutate it whenever you like. Treat the mapper as a component that is configured once and published to the application—akin to an immutable configuration object after initialization.

## 2. Under What Conditions Is ObjectMapper Thread-Safe?

`ObjectMapper` is designed for concurrent use from multiple threads **once configuration is complete**. The key requirement is that all configuration changes happen before the first read or write.

Appropriate example:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
    .build();

// After this point, reuse the mapper across requests.
~~~

The mapper is built with a complete policy. Multiple threads can invoke `readValue()`, `writeValueAsString()`, `readTree()`, or related APIs concurrently.

Inappropriate example:

~~~java
// The mapper has already been injected and may be serving requests.
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

// Another thread might be deserializing while the policy changes.
~~~

Changing configuration after the mapper is in use is not a safe way to apply per-request policies. Jackson maintains caches and reader/writer objects derived from earlier configuration; mutating configuration is also not an atomic transaction observed identically by all threads at a deterministic point.

A single mutation might appear to work in an isolated test, yet that does not prove it is safe under concurrent traffic or long-running execution.

### 2.1. Why is mutating after first use dangerous?

Several reasons:

- Serializers/deserializers have already been resolved and cached under prior settings.
- Previously created `ObjectReader` or `ObjectWriter` instances may retain settings from when they were built.
- Other threads may be reading/writing concurrently while configuration changes.
- One request may pass through a converter with cached settings while another sees the newly mutated state.
- Behavior can differ between the first run, subsequent runs, or separate mapper instances.
- Changes can have wider blast radius than expected because the mapper is shared across multiple beans.

Do not assume every setter flushes caches cleanly and transitions all in-flight operations to the new policy. The safe design is never mutating a mapper after publication.

### 2.2. Finish configuration before use

~~~text
Create mapper
    |
    v
Register modules
    |
    v
Configure features / naming / visibility
    |
    v
Add mix-ins / subtype policy
    |
    v
Finalize configuration
    |
    v
Publish bean to Spring
    |
    v
Concurrent use for requests
    |
    X  Do not mutate shared config
~~~

## 3. Which Changes Must Happen Before Serving Requests?

The following configuration APIs should be called only during mapper construction:

| Category | Example API / Configuration |
|---|---|
| Modules | `registerModule()`, `findAndRegisterModules()` |
| Naming strategy | `setPropertyNamingStrategy()`, `propertyNamingStrategy()` |
| Serialization features | `enable()`, `disable()`, `configure()` |
| Deserialization features | `enable()`, `disable()`, `configure()` |
| Mapper features | `configure(MapperFeature, ...)` |
| Visibility | `setVisibility()`, `visibility()` |
| Mix-ins | `addMixIn()`, `setMixIns()` |
| Date/time | `setDateFormat()`, registering `JavaTimeModule` |
| Inclusion | `setSerializationInclusion()` |
| Polymorphic typing | `activateDefaultTyping()`, `setDefaultTyping()` |
| Annotation introspector | `setAnnotationIntrospector()` |
| Creator handling | Configuring modules and constructor/creator behavior |

Do not call these APIs inside controllers, service methods, filters, or interceptors on a per-request basis.

For example, do not do this:

~~~java
@RestController
class ReportController {

    private final ObjectMapper mapper;

    ReportController(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @GetMapping("/report")
    String report() throws JsonProcessingException {
        mapper.enable(SerializationFeature.INDENT_OUTPUT);
        return mapper.writeValueAsString(loadReport());
    }
}
~~~

If other requests also use this mapper, their behavior can be affected by `/report`. One request must not alter the serialization policy for the entire application.

## 4. Configuring the Mapper at Spring Startup

In Spring Boot with Jackson 2, configure the mapper via auto-configuration and builder customizers.

Example using `Jackson2ObjectMapperBuilderCustomizer`:

~~~java
@Configuration
class JacksonConfiguration {

    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> {
            builder.propertyNamingStrategy(
                PropertyNamingStrategies.SNAKE_CASE
            );

            builder.featuresToDisable(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
            );

            builder.featuresToDisable(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
            );
        };
    }
}
~~~

The customizer runs when Spring constructs the mapper. Beans injecting `ObjectMapper` subsequently receive the unified configured policy.

Exact APIs depend on Spring Boot and Jackson versions. The example above illustrates a Spring Boot stack using Jackson 2; if your project uses Jackson 3 or a newer Spring Boot major release line, use the corresponding builder/customizer APIs of that version.

### 4.1. Prefer customizing the Spring-managed builder

Spring Boot can register modules automatically and apply settings from application properties. When you only need to adjust a few features, a customizer preserves existing auto-configured settings.

Example:

~~~yaml
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
    default-property-inclusion: non_null
    serialization:
      write-dates-as-timestamps: false
    deserialization:
      fail-on-unknown-properties: false
~~~

Exact supported properties depend on the Spring Boot version. Check the configuration reference for your project's release line.

Do not create a new `ObjectMapper` just to enable a feature Spring Boot already exposes via properties or builder customizers.

### 4.2. Avoid accidentally replacing the auto-configured mapper

An example that easily causes configuration drift:

~~~java
@Bean
ObjectMapper objectMapper() {
    return new ObjectMapper();
}
~~~

Declaring such a bean can cause Spring Boot to back off its auto-configured mapper. The new mapper may lack modules, naming strategies, or customizers the application depends on.

If you need a dedicated mapper, decide explicitly whether it replaces the default mapper or serves an independent format/policy. To retain Spring's modules and settings, build from Spring's builder/configuration rather than instantiating a bare mapper.

### 4.3. When do you need an explicit ObjectMapper bean?

A separate bean can be warranted when:

- The application has a JSON contract independent of default settings.
- You need a mapper for YAML, CBOR, or Smile.
- An integration boundary requires distinct strict coercion rules.
- A subsystem needs its own naming strategy or annotation mix-ins.
- Internal serializer/deserializer customization is needed.

In such cases, give the bean a clear name and inject it with `@Qualifier` so components do not accidentally receive the wrong mapper.

~~~java
@Bean("externalApiMapper")
ObjectMapper externalApiMapper(
        Jackson2ObjectMapperBuilder builder) {
    return builder
        .featuresToDisable(
            DeserializationFeature.ACCEPT_FLOAT_AS_INT
        )
        .build();
}
~~~

This is an example for Spring Boot / Jackson 2. Check the builder API for your project version. Finalize the separate bean's configuration before wiring it into controllers or converters.

## 5. Using ObjectReader for Per-Operation Read Policies

`ObjectReader` is an immutable configuration object for reading. Calling `with()`/`without()` never mutates the underlying mapper; they return a new reader with the requested policy.

For example, the default mapper rejects unknown properties, while a legacy integration must ignore new fields:

~~~java
ObjectReader strictReader =
    mapper.readerFor(PartnerMessage.class);

ObjectReader legacyReader = mapper
    .readerFor(PartnerMessage.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

Usage:

~~~java
PartnerMessage strictMessage =
    strictReader.readValue(strictJson);

PartnerMessage legacyMessage =
    legacyReader.readValue(legacyJson);
~~~

The shared mapper stays untouched. Both readers can be reused concurrently.

### 5.1. Readers per target type

~~~java
ObjectReader userReader = mapper.readerFor(UserDto.class);
ObjectReader orderReader = mapper.readerFor(OrderDto.class);
~~~

A reader bound to a target type avoids repeating class arguments and documents the operation's contract.

For generic types:

~~~java
JavaType responseType = mapper.getTypeFactory()
    .constructParametricType(ApiResponse.class, UserDto.class);

ObjectReader responseReader = mapper.readerFor(responseType);
~~~

### 5.2. Readers with specific features

~~~java
ObjectReader strictNumberReader = mapper
    .readerFor(QuantityRequest.class)
    .without(DeserializationFeature.ACCEPT_FLOAT_AS_INT);
~~~

You can create another reader for legacy payloads if that policy is predetermined:

~~~java
ObjectReader compatibleReader = mapper
    .readerFor(QuantityRequest.class)
    .with(DeserializationFeature.ACCEPT_FLOAT_AS_INT);
~~~

Apply only contract-approved coercion. Having per-reader policies does not mean accepting arbitrary inputs; document why a specific integration requires that behavior.

### 5.3. Readers with context attributes

Some serializers/deserializers need per-operation context. Pass attributes into the reader:

~~~java
ObjectReader reader = mapper
    .readerFor(Document.class)
    .withAttribute("sourceSystem", "partner-a");
~~~

A custom deserializer can read the attribute from `DeserializationContext` when needed. Attributes must carry operation context, not serve as shared mutable state inside the deserializer.

## 6. Using ObjectWriter for Per-Operation Write Policies

`ObjectWriter` is also an immutable configuration object. If a download endpoint needs pretty printing while regular API responses require compact JSON, create two writers:

~~~java
ObjectWriter compactWriter =
    mapper.writerFor(Report.class);

ObjectWriter prettyWriter = mapper
    .writerFor(Report.class)
    .with(SerializationFeature.INDENT_OUTPUT);
~~~

Usage:

~~~java
String apiJson = compactWriter.writeValueAsString(report);
String downloadJson = prettyWriter.writeValueAsString(report);
~~~

Never call `mapper.enable(INDENT_OUTPUT)` inside the download endpoint. A dedicated writer isolates the operation's policy without affecting other requests.

### 6.1. Writers by view

If the application uses JSON Views:

~~~java
ObjectWriter publicWriter = mapper
    .writerWithView(PublicView.class);

ObjectWriter internalWriter = mapper
    .writerWithView(InternalView.class);
~~~

These writers share the same mapper while emitting different property subsets per view. Views do not replace authorization; the service must still determine which data the caller is permitted to receive.

### 6.2. Writers with filters or root types

`ObjectWriter` can hold per-operation settings such as filter providers, root types, or attributes. This avoids mutating the global mapper just to serve one output variation.

If a filter provider or custom object passed to a writer contains mutable state, that object itself must also be concurrency-safe. Immutable readers/writers do not automatically make every collaborator thread-safe.

## 7. Why Should You Never Mutate a Mapper per Request?

A common anti-pattern is reading a header or tenant ID and changing mapper settings right before deserializing:

~~~java
// Do not do this: the mapper is a shared bean.
if (request.isLegacyClient()) {
    mapper.enable(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);
} else {
    mapper.disable(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);
}

return mapper.readValue(body, RequestDto.class);
~~~

Two requests can execute concurrently: Request A enables the feature while Request B disables it. One request may end up deserialized under the other request's policy.

Proper approach:

~~~java
ObjectReader modernReader = mapper
    .readerFor(RequestDto.class)
    .without(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);

ObjectReader legacyReader = mapper
    .readerFor(RequestDto.class)
    .with(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);

RequestDto dto = request.isLegacyClient()
    ? legacyReader.readValue(body)
    : modernReader.readValue(body);
~~~

The readers are pre-built or created per operation from the configured mapper. The global mapper is never mutated.

### 7.1. Choosing policies at integration boundaries

If a partner sends legacy payloads, keep compatibility policies inside that partner's adapter. Never relax coercion globally across the entire application for one legacy client.

~~~text
External API A
    -> strict ObjectReader
External API B (legacy)
    -> compatibility ObjectReader
Internal event
    -> event ObjectReader
             |
             v
       shared configured mapper
~~~

This keeps distinct behaviors scoped to the exact boundary, easier to review, and straightforward to retire when legacy clients are decommissioned.

## 8. ObjectMapper.copy() and Separate Mappers

When two subsystems need different baseline configurations, create separate mappers. `ObjectMapper.copy()` creates a copy of an existing mapper's configuration:

~~~java
ObjectMapper partnerMapper = mapper.copy();

partnerMapper.setPropertyNamingStrategy(
    PropertyNamingStrategies.KEBAB_CASE
);
~~~

Create and configure the copy completely before putting it into use. Never mutate the copy once it starts serving subsystem requests.

`copy()` is not cheap enough to call per request. It constructs a new mapper and copies configuration; Jackson documentation notes the cost can approach creating a new mapper. Use it when you truly need an independent mapper, not as a replacement for `ObjectReader`/`ObjectWriter`.

### 8.1. When to use reader/writer vs. a separate mapper?

| Need | Choice |
|---|---|
| Same serializers/modules, different read feature | Separate `ObjectReader` |
| Same mapper, different pretty printing or view | Separate `ObjectWriter` |
| Different target type | `readerFor()` / `writerFor()` |
| Different per-operation context | Reader/Writer attributes |
| Different modules, mix-ins, or base naming strategy | Separate mapper |
| Different `JsonFactory`/format such as JSON and CBOR | Separate mapper with matching factory |
| Fundamentally different security policy at trust boundary | Separate mapper configured from scratch |

Do not create a new mapper per DTO simply because DTOs differ. `ObjectReader`/`ObjectWriter` are built to reuse the same mapper across many target types.

## 9. Multiple Formats Require Multiple Dedicated Mappers/Factories

An application might handle JSON, YAML, CBOR, and Smile. Never swap the factory or configuration of a shared mapper based on the request's `Content-Type`.

Instead, create dedicated mappers:

~~~java
@Bean
@Qualifier("jsonMapper")
ObjectMapper jsonMapper() {
    return JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
}

@Bean
@Qualifier("yamlMapper")
YAMLMapper yamlMapper() {
    return new YAMLMapper()
        .registerModule(new JavaTimeModule());
}

@Bean
@Qualifier("cborMapper")
ObjectMapper cborMapper() {
    return new ObjectMapper(new CBORFactory())
        .registerModule(new JavaTimeModule());
}
~~~

The example above illustrates the idea. In real applications, apply consistent module/feature policies to each mapper, use your version's proper builder API, and avoid configuring beans after they are in use.

Inject the appropriate mapper:

~~~java
class BinaryMessageWriter {

    private final ObjectMapper cborMapper;

    BinaryMessageWriter(
            @Qualifier("cborMapper") ObjectMapper cborMapper) {
        this.cborMapper = cborMapper;
    }
}
~~~

A single mapper should not be repurposed across formats by swapping its `JsonFactory` after startup. The factory is integral to how the mapper parses and generates data.

## 10. Custom Serializers and Deserializers Must Also Be Concurrency-Safe

Even if `ObjectMapper` is never mutated, a custom serializer/deserializer holding mutable state can still cause race conditions.

Jackson typically caches and reuses serializers and deserializers. Therefore, never store current request data in serializer instance fields.

Unsafe example:

~~~java
public class UserSerializer extends JsonSerializer<User> {

    private String currentTenant;

    @Override
    public void serialize(
            User value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        currentTenant = TenantContext.currentTenant();

        generator.writeStartObject();
        generator.writeStringField("tenant", currentTenant);
        generator.writeStringField("name", value.name());
        generator.writeEndObject();
    }
}
~~~

If two threads serialize concurrently, `currentTenant` can be overwritten mid-call.

Better to pull per-operation data from context or pass it in the model/DTO:

~~~java
public class UserSerializer extends JsonSerializer<User> {

    @Override
    public void serialize(
            User value,
            JsonGenerator generator,
            SerializerProvider provider) throws IOException {

        String tenant = TenantContext.currentTenant();

        generator.writeStartObject();
        generator.writeStringField("tenant", tenant);
        generator.writeStringField("name", value.name());
        generator.writeEndObject();
    }
}
~~~

This example assumes `TenantContext` is implemented safely per request/thread or uses runtime-appropriate context propagation. In reactive execution, avoid `ThreadLocal` when execution can hop threads; use the framework's context mechanism or pass values explicitly.

### 10.1. Do not store JsonParser/JsonGenerator or request state in serializers

Serializers/deserializers must not store operation-specific objects in fields:

- The request's `JsonParser` or `JsonGenerator`.
- The DTO being serialized.
- Request headers or user identity.
- Shared temporary buffers.
- Collections being built for a single request.
- Mutable `DateFormat` or `NumberFormat` instances unsafe for sharing.

Use local variables inside methods, immutable formatters, or appropriate context APIs.

### 10.2. Contextual serializers/deserializers

When behavior depends on annotations or properties, implement `ContextualSerializer` or `ContextualDeserializer`. Jackson can instantiate property-specific instances during contextualization.

Contextual instances should hold only immutable configuration, such as a format pattern or flag read from an annotation. Never store per-serialization/deserialization state inside them.

If a serializer uses a formatter, pick a thread-safe formatter like `DateTimeFormatter`, or instantiate a per-operation formatter if a mutable one is required.

### 10.3. Module and serializer registration

Register modules, serializers, and deserializers before the mapper is used:

~~~java
SimpleModule module = new SimpleModule();

module.addSerializer(Money.class, new MoneySerializer());
module.addDeserializer(Money.class, new MoneyDeserializer());

ObjectMapper mapper = JsonMapper.builder()
    .addModule(module)
    .build();
~~~

Never call `registerModule()` inside a service method after the mapper is in use. Module registration is mapper configuration, not a request-level operation.

## 11. Mapper Configuration and Caching

Jackson uses caches to reduce the cost of looking up serializers/deserializers and building type metadata. Configuring the mapper upfront ensures caches are built on a stable policy.

Changing naming strategies, mix-ins, visibility, or modules after operations have started can leave caches out of sync with application expectations.

Do not attempt to manually clear or manage caches in business code to work around this. Create a new mapper with the desired configuration, or use readers/writers for operation-scoped differences.

Another reason not to mutate mappers is unpredictability when multiple framework components reference the same instance. A single `ObjectMapper` bean may be shared across MVC converters, message converters, services, and external libraries.

## 12. Separate Configuration by Trust Boundary

Not all JSON sources are equally trustworthy. Public APIs, internal messages, import files, and partner payloads may need different rules.

Examples:

- Public endpoints: strict coercion, bounded types, and unknown subtype rejection.
- Legacy partners: accept specific documented legacy formats.
- Internal events: readers per event type and schema version.
- Config files: strict unknown properties to catch typos.
- Admin exports: pretty-print writers or dedicated views.

You can share one base mapper if differences are limited to features supported by readers/writers. When trust boundaries require larger differences—such as modules, subtype validators, or annotation introspectors—use separate mappers.

Never enable broad default typing on a shared mapper just to serve one integration. Polymorphic typing has security implications and requires explicit allowlist configuration before the mapper is published.

## 13. Configuring ObjectMapper via Constructors or Factories

A factory centralizes all policy configuration in one place:

~~~java
public final class MapperFactory {

    private MapperFactory() {
    }

    public static ObjectMapper createApiMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .addModule(new Jdk8Module())
            .propertyNamingStrategy(
                PropertyNamingStrategies.SNAKE_CASE
            )
            .serializationInclusion(
                JsonInclude.Include.NON_NULL
            )
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
            .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
            .build();
    }
}
~~~

In Spring:

~~~java
@Configuration
class ApiMapperConfiguration {

    @Bean
    @Qualifier("apiMapper")
    ObjectMapper apiMapper() {
        return MapperFactory.createApiMapper();
    }
}
~~~

The factory produces a finalized mapper. Beans injecting `apiMapper` only use it; they never call setters to alter policy after startup.

If Spring Boot already supplies an auto-configured mapper and the application only needs minor adjustments, a customizer is usually better than a standalone factory. Dedicated factories fit when you genuinely need a mapper with an independent contract.

## 14. Operations to Avoid in Controllers/Services

The following operations must not appear in request processing paths against a shared mapper:

~~~java
mapper.registerModule(...);
mapper.setPropertyNamingStrategy(...);
mapper.setDateFormat(...);
mapper.addMixIn(...);
mapper.setVisibility(...);
mapper.enable(...);
mapper.disable(...);
mapper.activateDefaultTyping(...);
~~~

All of these mutate the mapper's configuration or behavior.

Services should receive already-configured mappers, readers, or writers:

~~~java
@Service
class PartnerPayloadService {

    private final ObjectReader reader;
    private final ObjectWriter writer;

    PartnerPayloadService(
            @Qualifier("partnerMapper") ObjectMapper mapper) {
        this.reader = mapper.readerFor(PartnerPayload.class);
        this.writer = mapper.writerFor(PartnerPayload.class);
    }

    PartnerPayload read(String json) throws IOException {
        return reader.readValue(json);
    }

    String write(PartnerPayload payload) throws JsonProcessingException {
        return writer.writeValueAsString(payload);
    }
}
~~~

The reader and writer are constructed once in the constructor and reused. There is no need to retain the mapper if the service only performs these two operations.

## 15. How to Handle Runtime-Varying Configuration Requirements

Some applications have configurations that vary at runtime, such as tenant-specific naming policies or new schema versions. That still does not justify mutating an active mapper.

### 15.1. Select from pre-built readers/writers

If the set of policies is finite, pre-build the readers/writers:

~~~java
final class PayloadReaders {

    private final ObjectReader strict;
    private final ObjectReader legacy;

    PayloadReaders(ObjectMapper mapper) {
        strict = mapper.readerFor(PartnerPayload.class)
            .without(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);

        legacy = mapper.readerFor(PartnerPayload.class)
            .with(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);
    }

    ObjectReader forLegacyClient(boolean legacyClient) {
        return legacyClient ? legacy : strict;
    }
}
~~~

Requests pick the reader based on client/version. The base mapper never changes.

### 15.2. Build a new mapper and swap snapshots

If a change genuinely requires a different underlying mapper, construct a complete new mapper, validate its configuration, and publish the new instance via a thread-safe provider/registry. In-flight requests holding the old reference finish with the old mapper; new requests pick up the new mapper.

Conceptual example:

~~~java
@Component
final class MapperRegistry {

    private final AtomicReference<ObjectMapper> current;

    MapperRegistry(ObjectMapper initialMapper) {
        this.current = new AtomicReference<>(initialMapper);
    }

    ObjectMapper current() {
        return current.get();
    }

    void replace(ObjectMapper fullyConfiguredMapper) {
        current.set(Objects.requireNonNull(fullyConfiguredMapper));
    }
}
~~~

Publish only fully configured mappers. Never expose a partially configured mapper. Consumers must fetch the snapshot from the registry at the start of an operation rather than caching the old mapper indefinitely.

This approach carries higher operational complexity. When configuration changes are infrequent, restarting/redeploying the application with the new configuration is usually simpler and safer.

## 16. ObjectReader/ObjectWriter Do Not Replace Separate Mappers in Every Case

Readers and writers fit operation-level options. They cannot convert a JSON mapper into a CBOR mapper or add new modules to an underlying mapper without altering serializer/deserializer structures.

When you need differences such as:

- Different `JsonFactory` or data format.
- Different modules.
- Different mix-ins or annotation introspectors.
- Different subtype validators or polymorphic typing policies.
- Different visibility or serializer registrations.

create a separate mapper and configure it before use.

Do not cram every trust boundary into one mapper controlled by mutable feature flags. Separate mappers with clear names and qualifiers make policies easier to audit.

## 17. Integration with Spring MVC and Message Converters

Spring MVC typically uses `HttpMessageConverter` to read request bodies and write response bodies. The Jackson converter holds an `ObjectMapper`. If the mapper is mutated after the converter is created, both the converter and other components still reference the same mutable instance.

Mapper configuration should be finalized before converters start handling requests.

If a separate converter is needed for a specific media type or DTO boundary, configure a separate mapper:

~~~java
@Bean
MappingJackson2HttpMessageConverter partnerJsonConverter(
        @Qualifier("partnerMapper") ObjectMapper partnerMapper) {

    return new MappingJackson2HttpMessageConverter(partnerMapper);
}
~~~

This is an example for Spring MVC with Jackson 2. Converter APIs may differ if framework or Jackson major versions change.

Never mutate the converter's mapper per request. If endpoints need strict vs. legacy policies, use pre-configured converters/readers or handle differences at the adapter boundary.

### 17.1. WebFlux and codecs

Spring WebFlux uses codecs rather than MVC `HttpMessageConverter`s in the same way. Jackson decoders/encoders must also be configured during startup.

Do not assume MVC configuration applies automatically to WebFlux. Inspect the actual registered codecs and the mappers they hold.

### 17.2. Verifying the actual mapper in the application context

An application context test can confirm the injected bean is the expected mapper with required modules/features:

~~~java
@SpringBootTest
class JacksonConfigurationTest {

    @Autowired
    ObjectMapper mapper;

    @Test
    void applicationMapperHasExpectedConfiguration() {
        assertFalse(
            mapper.isEnabled(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS
            )
        );
    }
}
~~~

The assertion above checks just one feature as an example. Verify necessary contracts rather than brittle implementation details. When multiple mapper beans exist, inject using `@Qualifier`.

## 18. Testing Concurrency When Reusing a Mapper

Since mappers are used concurrently, test independent operations sharing the same configured mapper.

JUnit example:

~~~java
@Test
void sharedConfiguredMapperSupportsConcurrentOperations() throws Exception {
    ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();

    ExecutorService executor = Executors.newFixedThreadPool(8);

    try {
        List<Callable<UserDto>> tasks = IntStream.range(0, 100)
            .mapToObj(index -> (Callable<UserDto>) () -> {
                UserDto source = new UserDto(index, "user-" + index);

                String json = mapper.writeValueAsString(source);

                return mapper.readValue(json, UserDto.class);
            })
            .toList();

        List<Future<UserDto>> results = executor.invokeAll(tasks);

        for (int index = 0; index < results.size(); index++) {
            UserDto result = results.get(index).get();

            assertEquals(index, result.id());
            assertEquals("user-" + index, result.name());
        }
    } finally {
        executor.shutdown();
    }
}
~~~

This test illustrates reusing a configured mapper. It does not prove every custom serializer in an application is thread-safe; custom extensions must be verified separately.

Never write tests that intentionally mutate a mapper during concurrent requests just to validate that behavior. The goal is keeping configuration immutable, not shipping a reproducible race condition.

## 19. Testing ObjectReader/ObjectWriter Independently

You can verify two readers apply different policies without interfering with each other:

~~~java
@Test
void readersCanHaveDifferentPoliciesWithoutMutatingMapper() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    ObjectReader strict = mapper.readerFor(UserDto.class);

    ObjectReader tolerant = mapper
        .readerFor(UserDto.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    String json = """
        {
          "id": 1,
          "name": "An",
          "extra": true
        }
        """;

    assertThrows(JsonProcessingException.class, () ->
        strict.readValue(json)
    );

    UserDto user = tolerant.readValue(json);

    assertEquals("An", user.name());
}
~~~

Similarly for writers:

~~~java
@Test
void writersCanUseDifferentOutputStyles() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    ObjectWriter compact = mapper.writerFor(UserDto.class);

    ObjectWriter pretty = mapper
        .writerFor(UserDto.class)
        .with(SerializationFeature.INDENT_OUTPUT);

    UserDto user = new UserDto(1, "An");

    String compactJson = compact.writeValueAsString(user);
    String prettyJson = pretty.writeValueAsString(user);

    assertFalse(compactJson.contains("\n"));
    assertTrue(prettyJson.contains("\n"));
}
~~~

These tests confirm operation-level configuration while the underlying mapper retains its baseline settings.

## 20. Testing That Custom Serializers Hold No Cross-Request State

If a serializer/deserializer uses contextual logic, test consecutive or concurrent operations with different contexts.

Never store request IDs, tenants, or locales in mutable serializer fields. Instead:

- Pass values in the DTO when they are domain data.
- Use `ContextAttributes`/`InjectableValues` per operation when appropriate.
- Use framework-appropriate context propagation.
- Build immutable contextual serializers per property.
- Avoid mutable singleton collaborators.

A concurrency test is only meaningful if it exercises the specific extension. Never assume Jackson core's thread safety automatically makes custom registered extensions safe.

## 21. Issues with Mutable Collaborators

Even when the mapper itself is not mutated, registered configuration objects or extensions can still be mutable:

| Collaborator | Risk | Mitigation |
|---|---|---|
| Custom serializer | Mutable fields holding request state | Use local variables and immutable configuration |
| Custom deserializer | Retaining parser/request state | Hold no state across invocations |
| Custom `DateFormat` | May not be thread-safe | Use thread-safe formatters or per-operation copies |
| `FilterProvider` | Mutating filter map at runtime | Pre-build filters or use dedicated writers |
| `InjectableValues` | Holding per-request mutable state | Use per-reader/per-operation instances |
| Context attributes | Holding mutable objects | Use immutable values or proper scope |
| `Module` | Registering serializers/deserializers | Register before the mapper is used |
| Subtype resolver | Mutable subtype list | Configure allowlist before startup |

Look beyond `ObjectMapper`; audit every object referenced by the mapper or its serializers.

## 22. Managing Multiple Mappers in Large Applications

When multiple contracts exist, name beans after their boundary or format:

~~~java
@Configuration
class MappingConfiguration {

    @Bean("publicApiMapper")
    ObjectMapper publicApiMapper() {
        return createPublicApiMapper();
    }

    @Bean("legacyPartnerMapper")
    ObjectMapper legacyPartnerMapper() {
        return createLegacyPartnerMapper();
    }

    @Bean("eventCborMapper")
    ObjectMapper eventCborMapper() {
        return createEventCborMapper();
    }
}
~~~

Each factory creates a finalized mapper. Services inject the right mapper using qualifiers:

~~~java
PartnerService(
    @Qualifier("legacyPartnerMapper") ObjectMapper mapper
) {
    this.reader = mapper.readerFor(PartnerPayload.class);
}
~~~

Avoid generic names like `mapper1`, `mapper2`. Bean names should convey contract, format, or trust boundary.

If two mappers differ only by a minor per-operation feature, readers/writers are usually sufficient and easier to maintain than separate mappers.

## 23. Logging and Observing Configuration

When investigating JSON errors, you need to know which mapper handled the payload and which policy applied. Avoid logging the entire mapper or sensitive payloads.

You can log:

- Boundary/mapper bean name.
- Schema version or event type.
- `Content-Type`.
- Correlation ID.
- Payload size.
- Mapping error category and property path.
- Application build/version.

Never log tokens, passwords, or full bodies containing sensitive data.

When multiple mappers exist, a log tag like `mapper=legacyPartnerMapper` identifies the active policy without dumping all internal settings.

## 24. Workflow for Safely Changing Mapper Configuration

When changing a naming strategy, module, or coercion policy:

1. Identify which contracts need the change.
2. Check which components inject the shared mapper.
3. Decide whether the change is global or belongs to one operation/boundary.
4. If operation-level, create a dedicated `ObjectReader`/`ObjectWriter`.
5. If mapper-level, update the factory/builder or Spring startup customizer.
6. Start the application with the newly finalized mapper.
7. Run contract tests for affected requests/responses.
8. Verify MVC converters/WebFlux codecs and message adapters.
9. Deploy the application so all beans receive the updated configuration.
10. Monitor binding and serialization errors after deployment.

Never expose an admin endpoint that calls setters on a mapper actively serving traffic. If policies must change at runtime, build a fresh snapshot mapper and swap the provider reference safely, or redeploy/restart with the new configuration.

## 25. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Calling `mapper.enable()`/`disable()` in controllers | Mutates shared policy per request | Use `ObjectReader`/`ObjectWriter` |
| Calling `registerModule()` after app startup | Late mapper mutation | Register modules in bean factory |
| Changing naming strategy in a service | Concurrent requests see inconsistent policies | Create separate mapper or configure at startup |
| Creating a new mapper per request | Loses reuse and caching benefits | Reuse configured mapper |
| Creating bare `ObjectMapper` in Spring Boot | Bypasses auto-configured modules/customizers | Use builder/customizer or explicit bean config |
| Sharing one mapper for JSON and CBOR | Factory cannot match both formats | Create separate mappers per factory |
| Assuming `ObjectReader` replaces modules | Readers do not alter base mapper structure | Create separate mapper when modules/factories differ |
| Storing tenant/request in serializer fields | Serializers are reused concurrently | Use context or local variables |
| Sharing mutable `DateFormat` | Formatters may not be thread-safe | Use thread-safe formatters or operation scope |
| Mutating shared `FilterProvider` | Other writers observe mutations | Pre-build filters or use dedicated writers |
| Testing only self-created mappers | Fails to reflect actual Spring mapper | Test application context and converters |
| Configuring inside `ApplicationRunner` | Other beans may have already used the mapper | Configure during bean creation |
| Hot-reloading via setters | Race conditions and unpredictable caching | Build new snapshot mapper and swap reference |
| Treating concurrency test pass as complete guarantee | Custom extensions may still be mutable | Audit serializers/deserializers and collaborators |

## 26. Implementation Checklist in Spring

### Startup phase

- Create mappers from builders or factories.
- Register required modules.
- Configure naming strategies, inclusion, and date/time settings.
- Configure coercion and unknown-property policies.
- Configure mix-ins, subtypes, and security validators.
- Verify mappers are wired into converters/codecs properly.
- Ensure no other bean mutates mappers after startup.

### Request processing

- Use only pre-configured mappers.
- Use per-operation readers/writers when distinct policies are needed.
- Never call setters, `enable`, `disable`, or `registerModule`.
- Store no request state in custom serializers/deserializers.
- Never mutate shared filters or modules.
- Select mappers explicitly by trust boundary and content type.

### Upgrading or changing policies

- Update startup configuration.
- Run contract and integration tests.
- Check multiple mappers and qualifiers.
- Verify compatible module versions.
- Deploy the new configuration snapshot.
- Monitor serialization/deserialization errors.

## 27. Principles to Keep

- `ObjectMapper` can be used concurrently once completely configured before its first use.
- Treat injected mappers as immutable configuration after startup.
- Never alter modules, features, naming strategies, mix-ins, or visibility on a mapper serving requests.
- Never mutate mappers by tenant, header, or request.
- Use `ObjectReader` for custom read policies and `ObjectWriter` for custom write policies.
- Readers/writers returned by `with()`/`without()` are new operation configs that never mutate the base mapper.
- Create separate mappers when different factories, modules, subtype policies, or base settings are needed.
- Use Spring builders/customizers to preserve auto-configuration when appropriate.
- Avoid creating bare mappers that unintentionally replace Spring Boot's configured mapper.
- Custom serializers/deserializers must avoid shared mutable state.
- Contextual serializers should hold only immutable configuration.
- Verify thread safety of every collaborator referenced by the mapper.
- When reloading is needed, construct a complete new mapper and publish a new snapshot.
- Test the real mapper inside the application context and adapters.
- Reuse mappers, readers, and writers instead of instantiating them per request.

Avoiding mutations to a shared mapper after serving begins keeps JSON contracts consistent across requests and threads. Spring can manage a singleton mapper, provided it is fully configured at startup. Operation-level variations belong in `ObjectReader`/`ObjectWriter`; differences in modules, formats, or trust boundaries deserve separate mappers. When custom serializers and collaborators also avoid mutable state, the application can reuse Jackson safely and predictably.
