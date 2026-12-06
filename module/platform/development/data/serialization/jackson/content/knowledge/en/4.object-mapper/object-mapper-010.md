# Separating Library Configuration from Business Logic

`ObjectMapper` sits at the center of Jackson Databind: it reads JSON into Java data and writes Java data into JSON. In a small application, instantiating an `ObjectMapper` right where conversion is needed might seem convenient. Yet as the application grows, many places end up needing the same conventions for dates/times, property names, `null` values, unknown fields, enums, or special data types. If each service creates and configures its own mapper, conversion behavior becomes scattered and hard to control.

A maintainable design places Jackson configuration at the infrastructure boundary, finalizes configuration at startup, and supplies the configured mapper or reader/writer objects to consumers. Business logic focuses on domain rules: validating data, deciding state transitions, performing calculations, and persisting state. It does not need to know whether JSON is parsed by Jackson or another library.

This separation serves three goals:

- **One place to manage conversion conventions:** modules, annotations, naming strategies, date/time formats, and parsing policies are organized centrally.
- **Stable behavior throughout the application lifecycle:** the mapper is configured before use and never mutated arbitrarily between requests.
- **Low infrastructure coupling in business logic:** services do not instantiate mappers, handle low-level Jackson exceptions, or embed JSON formatting logic.

## 1. Distinguishing Jackson Configuration from Business Logic

These two responsibilities often appear side by side but solve different problems.

| Data Processing Configuration | Business Logic |
|---|---|
| Registering `JavaTimeModule` to read/write Java date/time types | Deciding when an order is considered overdue |
| Mapping key `customer_id` to property `customerId` | Checking whether a customer is permitted to place an order |
| Specifying whether unknown JSON fields are accepted | Deciding whether a new field is accepted under product policy |
| Specifying how enums are represented in JSON | Deciding which order status transitions are allowed |
| Omitting technical properties when serializing DTOs | Deciding whether a user has permission to view sensitive data |
| Formatting numbers or dates on the API contract | Calculating taxes, discounts, shipping fees, or balances |
| Converting JSON tokens into Java types | Enforcing domain invariants and executing transactions |

Jackson can handle syntactic and type conversions, but should not become the place where product rules are decided. For example, a serializer can format an `Instant` as an ISO 8601 string; it should not query the database for a customer's timezone and decide whether a delivery date is valid.

A helpful litmus test is asking: "If the application replaced Jackson with a different JSON library, would this rule still hold true and need to be preserved?" If yes, that rule usually belongs to business logic or the application contract. If the rule merely describes how data is represented on the wire or in a file, it usually belongs to the data conversion layer.

## 2. Why Avoid Creating and Configuring ObjectMapper Everywhere?

A common anti-pattern looks like this:

```java
public class OrderService {
    public Order loadOrder(String json) throws JsonProcessingException {
        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        return mapper.readValue(json, Order.class);
    }
}
```

This snippet may work in a small example, but causes multiple problems when repeated across services:

1. **Duplicated configuration:** every call site must remember to register modules, set naming strategies, and toggle the same features.
2. **Inconsistent behavior:** two services can read the same JSON yet handle `null`, dates/times, or unknown fields differently.
3. **Unnecessary initialization cost:** creating a new mapper per call repeats configuration construction and internal caching.
4. **Hard-to-change policies:** when the API contract changes, developers must hunt down every mapper creation site to update it.
5. **Harder testing:** service tests accidentally depend on local Jackson settings, mixing conversion errors with business errors.
6. **Blurred boundaries of responsibility:** a service both processes orders and decides how JSON is represented.

A fully configured `ObjectMapper` can be reused across multiple threads. Jackson documentation recommends finalizing mapper configuration before read/write operations begin. Once the mapper enters service, do not continue changing shared configuration. Calling `configure`, `registerModule`, or toggling features per request can cause results to depend on execution timing and order.

## 3. Centralizing Configuration at a Clear Initialization Point

In a plain Java application, you can create a dedicated class responsible for building the mapper:

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class JacksonConfiguration {
    private JacksonConfiguration() {
    }

    public static ObjectMapper createObjectMapper() {
        ObjectMapper mapper = new ObjectMapper();

        mapper.registerModule(new JavaTimeModule());
        mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
        mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);

        return mapper;
    }
}
```

The application invokes `createObjectMapper()` during initialization and then shares the fully configured instance:

```java
public class Application {
    public static void main(String[] args) {
        ObjectMapper mapper = JacksonConfiguration.createObjectMapper();

        StudentJsonAdapter adapter = new StudentJsonAdapter(mapper);
        StudentApplicationService service = new StudentApplicationService();

        // Assemble components and start the application.
    }
}
```

The features in the example merely illustrate a centralized policy. Do not assume every project should ignore unknown fields or omit all `null` values. Pick policies based on your data contracts and system compatibility requirements.

A vital principle: **do not create a new mapper per request or per service invocation**. A mapper should be created and configured once per conversion rule set, then reused. If multiple genuinely distinct JSON contracts exist, separate mappers can be created at startup, each with a clear name and purpose.

## 4. Shared ObjectMapper and Thread Safety

`ObjectMapper` is a configurable object. It can be used concurrently by multiple threads once configuration is completed prior to use. This makes a shared application instance a sensible default.

Example of an adapter receiving a mapper via constructor:

```java
public final class StudentJsonAdapter {
    private final ObjectMapper mapper;

    public StudentJsonAdapter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public StudentResponse read(String json) throws JsonProcessingException {
        return mapper.readValue(json, StudentResponse.class);
    }

    public String write(StudentResponse response) throws JsonProcessingException {
        return mapper.writeValueAsString(response);
    }
}
```

Other components receive the adapter or mapper via constructor injection instead of creating their own mappers. Never mutate the mapper's configuration after the adapter has begun serving requests.

Example of what to avoid:

```java
public String write(Object value, boolean pretty) throws JsonProcessingException {
    mapper.configure(SerializationFeature.INDENT_OUTPUT, pretty);
    return mapper.writeValueAsString(value);
}
```

Two concurrent requests may need different output styles. Mutating a feature on the shared mapper allows one request to affect another. Create a separate `ObjectWriter` for each write policy or configure writers during adapter initialization.

## 5. Using ObjectReader and ObjectWriter for Per-Operation Policies

Jackson provides `ObjectReader` and `ObjectWriter` to derive specialized read/write behaviors from an `ObjectMapper`.

- `ObjectReader` holds the target type and deserialization options.
- `ObjectWriter` holds the source type and serialization options.
- Both are immutable under normal usage: `with` or `without` methods return a new reader/writer configuration without mutating the base mapper.
- Created readers/writers can be reused, avoiding per-request changes to the shared mapper.

Example of two distinct read policies:

```java
ObjectReader strictReader = mapper.readerFor(PartnerEvent.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectReader compatibleReader = mapper.readerFor(LegacyEvent.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

A human-readable write policy for report exports:

```java
ObjectWriter reportWriter = mapper.writerFor(Report.class)
    .with(SerializationFeature.INDENT_OUTPUT);

String reportJson = reportWriter.writeValueAsString(report);
```

Meanwhile, the default API writer can keep JSON compact:

```java
ObjectWriter apiWriter = mapper.writerFor(ApiResponse.class)
    .without(SerializationFeature.INDENT_OUTPUT);
```

These readers/writers should be created when assembling adapters or inside adapter constructors, and then reused. If individual requests need different options, creating a new reader/writer from the mapper is cleaner and safer than mutating the shared mapper.

Example of an adapter holding dedicated reader/writer instances:

```java
public final class PartnerEventCodec {
    private final ObjectReader reader;
    private final ObjectWriter writer;

    public PartnerEventCodec(ObjectMapper mapper) {
        this.reader = mapper.readerFor(PartnerEvent.class)
            .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
        this.writer = mapper.writerFor(PartnerEvent.class);
    }

    public PartnerEvent decode(String json) throws IOException {
        return reader.readValue(json);
    }

    public String encode(PartnerEvent event) throws JsonProcessingException {
        return writer.writeValueAsString(event);
    }
}
```

## 6. Organizing the Boundary Between Application and Jackson

A layered architecture can divide responsibilities cleanly:

```text
                 HTTP / Message / File
                         |
                         v
              Inbound Data Adapter
                         |
                         v
               DTO / Request Model
                         |
                         v
              Convert to Command
                         |
                         v
               Application Service
                         |
                         v
               Domain Model / Rules

      Jackson Configuration
              |
              v
       Jackson Adapter / Framework
```

Jackson operates at the read/write boundary. The Application Service receives commands or application-level types, executes the use case, and invokes the domain. The domain model does not need to know which JSON keys exist, which `ObjectMapper` parsed them, or which serializers are registered.

### 6.1. Using DTOs for Exchange Contracts

Example external request:

```json
{
  "customer_id": "b9c7e4e4-7e32-4e0e-bce1-1f9c4f1f9c10",
  "quantity": 2
}
```

The DTO can reflect the contract's key names:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.UUID;

public record CreateOrderRequest(
    @JsonProperty("customer_id") UUID customerId,
    int quantity
) {
}
```

After Jackson constructs the DTO, an adapter or controller maps it to an application command:

```java
public record CreateOrderCommand(CustomerId customerId, int quantity) {
}

public final class CreateOrderMapper {
    public CreateOrderCommand toCommand(CreateOrderRequest request) {
        return new CreateOrderCommand(
            new CustomerId(request.customerId()),
            request.quantity()
        );
    }
}
```

The Application Service works with the command:

```java
public final class CreateOrderService {
    public OrderId create(CreateOrderCommand command) {
        if (command.quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        // Validate customer, pricing, inventory, and create the order.
        return createOrder(command);
    }
}
```

The service needs no imports for `ObjectMapper`, `JsonProperty`, or `JsonProcessingException`. The rule that quantity must be positive holds equally whether the command originates from HTTP, a message queue, a batch job, or a direct unit test.

### 6.2. Keep Business Logic Out of Serializers

Custom serializers/deserializers are helpful when converting specialized representations, such as formatting a `Money` type as an object with `amount` and `currency`, or representing an ID type as a string. However, serializers should perform deterministic conversions with no side effects.

A serializer should not:

- Query a database for supplemental data.
- Call an HTTP service or message broker.
- Perform user authorization checks.
- Mutate entity state or execute transactions.
- Decide discount, fee, or order-status rules.

Such behaviors make serialization unpredictable, hard to test, and prone to N+1 queries or hidden side effects during simple JSON output. Prepare required data in the application/service layer, then map it to a well-structured DTO for Jackson to serialize.

## 7. Integration in Spring Boot Applications

In Spring Boot, Jackson is typically already wired into HTTP message converters. When a controller declares `@RequestBody` or returns a DTO, the framework uses the mapper configured in the application context. Therefore, do not instantiate a separate `ObjectMapper` inside controllers or services when following global application settings.

You can customize configuration centrally via `Jackson2ObjectMapperBuilderCustomizer`:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JacksonConfiguration {
    @Bean
    Jackson2ObjectMapperBuilderCustomizer jacksonCustomizer() {
        return builder -> builder.featuresToDisable(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES
        );
    }
}
```

The customizer adjusts the builder Spring Boot uses to build the mapper. This is the appropriate place for application-wide policies. Verify your Spring Boot version, as integration details and auto-configured modules can differ across releases.

To register custom serializers, deserializers, or modules, expose a `Module` bean or configure the builder using the mechanism supported by your Spring Boot version. Prefer framework extension points to keep one consistent mapper across MVC, WebFlux, and other consumers.

Controllers can then focus on accepting requests, invoking use cases, and returning responses:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final CreateOrderService service;
    private final CreateOrderMapper requestMapper;

    public OrderController(
            CreateOrderService service,
            CreateOrderMapper requestMapper) {
        this.service = service;
        this.requestMapper = requestMapper;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        CreateOrderCommand command = requestMapper.toCommand(request);
        OrderId id = service.create(command);
        return ResponseEntity.ok(new OrderResponse(id.value()));
    }
}
```

In this flow, Spring/Jackson deserializes the body into `CreateOrderRequest`; the controller converts the DTO to a command; the service executes business logic. JSON configuration lives in the application context and stays out of order-processing code.

## 8. When Are Multiple ObjectMappers Needed?

A single shared mapper is a sensible default when the application follows one unified JSON contract. However, multiple external integrations sometimes follow different conventions:

- Internal APIs require unknown fields to fail.
- A legacy partner requires ignoring new fields for compatibility.
- A historical file format uses custom date/time or enum conventions.
- A protocol requires property names differing from the public API.
- One system needs a specialized serializer for a specific data type.

Do not alter the global mapper for individual partners. Create separate configurations per contract with clear names, such as `internalApiMapper`, `legacyPartnerMapper`, or `auditFileMapper`. Each mapper must be created and configured once at startup.

Example of two mappers with different read policies:

```java
public final class JsonMapperRegistry {
    private final ObjectMapper internalApiMapper;
    private final ObjectMapper legacyPartnerMapper;

    public JsonMapperRegistry() {
        this.internalApiMapper = createBaseMapper()
            .copy()
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        this.legacyPartnerMapper = createBaseMapper()
            .copy()
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
    }

    private ObjectMapper createBaseMapper() {
        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        return mapper;
    }

    public ObjectMapper internalApiMapper() {
        return internalApiMapper;
    }

    public ObjectMapper legacyPartnerMapper() {
        return legacyPartnerMapper;
    }
}
```

`copy()` creates an independent mapper based on the existing configuration. Do not call `copy()` per request; if multiple stable policies are needed, construct those instances during initialization. When differences involve only a few options for a target type, `ObjectReader` or `ObjectWriter` is usually lighter and clearer than adding another mapper.

Each separate mapper must have a well-defined usage scope. If partner A's mapper is accidentally used to read an internal request, lenient unknown-field handling or date/time formats can unexpectedly alter behavior.

## 9. Managing Modules, Annotations, and Naming Strategies

Centralized Jackson configuration typically covers the following categories:

| Category | Examples | Appropriate Management Location |
|---|---|---|
| Modules | `JavaTimeModule`, custom modules | Mapper or builder configuration |
| Read features | `FAIL_ON_UNKNOWN_PROPERTIES`, coercion | Mapper or reader configuration per contract |
| Write features | `INDENT_OUTPUT`, empty value handling | Mapper or writer configuration per purpose |
| Inclusion | Omit `null`, `NON_EMPTY` | Global configuration or contract-specific DTO/type |
| Naming strategy | `SNAKE_CASE`, `LOWER_CAMEL_CASE` | Mapper dedicated to the corresponding contract |
| Annotations | `@JsonProperty`, `@JsonAlias`, `@JsonIgnore` | Controlled DTOs or data types |
| Mix-ins | Attach Jackson rules to types whose source cannot be edited | Adapter/mapper configuration |
| Serializers/deserializers | Custom type conversions | JSON infrastructure module or package |
| Read constraints | Nesting depth, string/number length limits | `JsonFactory`/mapper at data ingestion boundary |

Not every rule belongs in global configuration. For example, a public API DTO can use `@JsonProperty` because key names are part of that DTO's specific contract. A naming strategy should only be applied to a mapper if every contract handled by that mapper shares that convention.

If using `@JsonIgnore` to exclude a field, ensure that field truly falls outside the contract. When one model must look different across multiple APIs, separate DTOs are usually easier to understand than piling complex annotations or views onto a single entity.

### 9.1. Using Mix-ins When You Do Not Own the Source Class

Sometimes you need to configure Jackson for a class from an external library whose source code cannot be annotated. Mix-ins let you declare annotations on a separate class:

```java
abstract class ExternalUserMixin {
    @JsonProperty("user_name")
    abstract String getName();
}

ObjectMapper mapper = new ObjectMapper();
mapper.addMixIn(ExternalUser.class, ExternalUserMixin.class);
```

Mix-ins should be registered in the corresponding mapper configuration. Avoid adding mix-ins ad hoc inside business logic, as mapping rules become hard to locate and can affect multiple flows sharing that mapper.

## 10. Handling Errors at the Data Boundary

Jackson can detect malformed JSON, unconvertible types, disallowed fields under current settings, or payloads exceeding parser limits. These errors usually arise before business use cases are invoked.

At the adapter layer, you can translate library exceptions into integration-layer exceptions:

```java
public final class JacksonPartnerEventAdapter {
    private final ObjectReader reader;

    public JacksonPartnerEventAdapter(ObjectMapper mapper) {
        this.reader = mapper.readerFor(PartnerEvent.class);
    }

    public PartnerEvent decode(String json) {
        try {
            return reader.readValue(json);
        } catch (JsonProcessingException exception) {
            throw new InvalidPartnerPayloadException(
                "Partner event does not match the expected format",
                exception
            );
        }
    }
}
```

With a `String` input, the example translates `JsonProcessingException` into an integration exception because the primary error is content failing to match the expected format. If the adapter reads directly from an `InputStream`, also handle I/O errors since the stream itself can fail independently of JSON syntax. `InvalidPartnerPayloadException` is an illustrative application-defined exception type.

The HTTP layer can map `InvalidPartnerPayloadException` to a 400 response or an appropriate integration error code. Business services do not need to depend on `JsonMappingException` to decide order states.

When logging, avoid dumping the entire input JSON if payloads contain tokens, passwords, personal data, or payment details. Log correlation IDs, integration source, error category, and necessary error location; sensitive data must be masked or omitted per the application's logging policy.

## 11. Testing Configuration and Business Logic Independently

Separating configuration clarifies where tests belong.

### 11.1. Contract Testing JSON at the Adapter Layer

Adapter tests should verify that real JSON converts according to the contract:

- Key names map accurately.
- Dates/times are read/written per timezone and format conventions.
- Unknown-field policies behave as intended.
- `null` values, missing fields, and enums follow the contract.
- Custom serializers/deserializers produce the expected representation.
- Malformed or mismatched JSON translates into appropriate integration errors.

Simple test example:

```java
class StudentJsonAdapterTest {
    private final ObjectMapper mapper =
        JacksonConfiguration.createObjectMapper();

    private final StudentJsonAdapter adapter =
        new StudentJsonAdapter(mapper);

    @Test
    void readsStudentJson() throws Exception {
        String json = """
            {"id": 23, "name": "Lan", "active": true}
            """;

        StudentResponse student = adapter.read(json);

        assertEquals(23L, student.getId());
        assertEquals("Lan", student.getName());
        assertTrue(student.isActive());
    }
}
```

For critical contracts, maintain fixed JSON samples (golden files or fixtures) representing agreed request/response shapes. Do not rely solely on `Java -> JSON -> Java` round-trip tests, because if both directions share the same wrong convention, round-trip tests can still pass.

### 11.2. Testing Business Logic Without Jackson

If the application service accepts commands or domain objects, its unit tests can instantiate those types directly:

```java
class CreateOrderServiceTest {
    @Test
    void rejectsNonPositiveQuantity() {
        CreateOrderService service = new CreateOrderService();
        CreateOrderCommand command = new CreateOrderCommand(
            new CustomerId(UUID.randomUUID()),
            0
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.create(command)
        );
    }
}
```

This test verifies business rules without constructing JSON, mappers, or serialization fixtures. When the JSON contract changes while the quantity rule stays unchanged, business tests do not break.

If an application component genuinely requires a JSON conversion port, it can be tested through an interface with a fake implementation in unit tests. Still, do not create abstractions merely to wrap every Jackson call. Introduce a boundary when it clarifies responsibilities, supports multiple adapters, or keeps business code decoupled from infrastructure libraries.

## 12. Anti-Patterns to Avoid

### 12.1. Creating ObjectMapper Inside Every Method

```java
public Result handle(String json) throws JsonProcessingException {
    ObjectMapper mapper = new ObjectMapper();
    return mapper.readValue(json, Result.class);
}
```

This scatters configuration and repeats initialization. Inject a configured mapper or inject a dedicated adapter.

### 12.2. Using a Static Mutable Mapper Application-Wide

A static variable may feel convenient for sharing, yet anyone can toggle features or register modules on the same instance. When multiple packages modify the mapper, the final configuration becomes hard to determine. Prefer dependency injection or a registry with clear ownership and finalized configuration.

### 12.3. Mutating a Shared Mapper per Request

Do not toggle `SerializationFeature` or `DeserializationFeature` on a singleton mapper during request handling. Create dedicated `ObjectReader`/`ObjectWriter` instances, or a separate mapper for a contract with an independent policy.

### 12.4. Making Domain Entities the Default JSON Contract

Serializing persistence entities directly can leak internal fields, trigger lazy loading, cause circular references, or couple the API to database schemas. DTOs clearly control public data and allow persistence models to evolve independently from APIs.

### 12.5. Putting Business Rules Inside Custom Serializers

Serializers with side effects or service calls turn JSON writing into a hidden business operation. Prepare data prior to serialization and keep serializers scoped to representation conversion.

### 12.6. Swallowing Parse Errors or Returning Empty Objects

```java
try {
    return mapper.readValue(json, Request.class);
} catch (Exception ignored) {
    return new Request();
}
```

This turns invalid data into an apparently valid request, making bugs hard to trace and risking corrupt business behavior. Translate errors into explicit failures at the integration boundary and let callers decide the appropriate response.

## 13. Process for Designing Jackson Configuration

When adding a new JSON integration, follow this sequence:

1. Define the data contract: field names, types, missing/null values, dates/times, enums, extension fields, and versioning.
2. Determine policy scope: application-wide, API-specific, or partner-specific.
3. Design DTOs for inbound/outbound data; do not let persistence structures dictate external contracts.
4. Place Jackson configuration in the composition root, framework configuration, or infrastructure module.
5. Finalize the mapper before sharing; use readers/writers for per-operation variations.
6. Place DTO-to-command/domain mapping in adapters or assemblers; keep services and domain models focused on business logic.
7. Translate Jackson errors into integration-boundary errors; avoid leaking sensitive data in logs or responses.
8. Test JSON contracts separately from use-case tests; include fixtures for critical compatibility cases.
9. When changing shared configuration, assess the impact on every adapter using that mapper.

## 14. Reference Responsibility Matrix

| Component | Should Be Responsible For | Should Not Be Responsible For |
|---|---|---|
| Jackson configuration | Creating mappers, registering modules, features, naming strategies, and constraints | Deciding access permissions or business state |
| JSON adapter / HTTP converter | Reading/writing JSON, mapping DTOs, translating library errors into integration errors | Executing business transactions or issuing arbitrary queries inside serializers |
| DTO / request-response model | Describing external data contract, annotations needed for representation | Containing full business logic and persistence behavior |
| Assembler / application mapper | Mapping DTOs to commands or domain inputs, mapping results to responses | Managing global Jackson configuration |
| Application service | Orchestrating use cases, enforcing application rules, invoking domain/repositories | Creating mappers or directly parsing JSON tokens |
| Domain model | Protecting invariants, domain behaviors, and domain rules | Depending on Jackson annotations or exceptions |
| Repository / persistence adapter | Reading/writing stored data per persistence contract | Dictating public API JSON formatting |

Depending on application scale, a controller may act as both a simple adapter and assembler. What matters is keeping the boundary clear: business logic receives data already converted into application types, while library configuration is managed at infrastructure initialization.

## 15. When Should an Abstraction for JSON Be Created?

If the entire application only uses Jackson in a few adapters, injecting `ObjectMapper` directly into adapters may be clear enough. There is no need to create an interface for every library purely to satisfy dependency inversion.

A dedicated interface is useful when:

- Multiple application modules need a conversion contract independent of a specific library.
- The application has multiple implementations, such as Jackson for JSON and another adapter for a different exchange format.
- You want to mock or swap the adapter in tests without pulling Jackson dependencies into application classes.
- You want to standardize error translation and integration payload logging.

Example of a simple conversion port:

```java
public interface JsonCodec {
    <T> T decode(String json, Class<T> targetType);
    String encode(Object value);
}
```

The Jackson implementation lives in the infrastructure package:

```java
public final class JacksonJsonCodec implements JsonCodec {
    private final ObjectMapper mapper;

    public JacksonJsonCodec(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public <T> T decode(String json, Class<T> targetType) {
        try {
            return mapper.readValue(json, targetType);
        } catch (JsonProcessingException exception) {
            throw new JsonCodecException("Invalid JSON payload", exception);
        }
    }

    @Override
    public String encode(Object value) {
        try {
            return mapper.writeValueAsString(value);
        } catch (JsonProcessingException exception) {
            throw new JsonCodecException("Cannot encode JSON payload", exception);
        }
    }
}
```

`JsonCodecException` is an application-defined exception. If complex generic types like `List<Order>` must be supported, design an application type-token contract or use-case-specific methods; avoid leaking Jackson's `TypeReference` into the interface if the goal is decoupling library dependencies.

Do not apply `JsonCodec` mechanically everywhere. With Spring MVC, the framework already converts request bodies into DTOs before calling controllers; adding another codec layer inside controllers may add no value. Introduce abstractions where they represent a real integration boundary.

## 16. Summary

`ObjectMapper` should be treated as an infrastructure component with clear configuration and lifecycle. Construct mappers at startup, finalize modules and features before sharing, and reuse them inside adapters. For minor differences per type or operation, use `ObjectReader` and `ObjectWriter`; for multiple independent contracts, create dedicated mappers per contract instead of mutating a global mapper per request.

JSON adapters handle representation conversion and parse error handling. DTOs describe external contracts. Assemblers translate DTOs into commands or domain inputs. Application services and domain models retain business rules. This separation allows changing Jackson, updating JSON formats, or adding new integration channels without modifying core application rules.
