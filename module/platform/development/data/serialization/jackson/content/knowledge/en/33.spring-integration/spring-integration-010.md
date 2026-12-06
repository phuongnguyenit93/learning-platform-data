# Designing Multiple Read/Write Policies When Integrations Have Different Contracts

A Spring application often communicates with multiple systems: Partner A's API, Partner B's webhooks, internal services, message brokers, and mobile clients. All of them may exchange JSON, yet their data contracts differ. One partner uses `snake_case`, another uses `camelCase`; one sends dates in ISO-8601, another uses a custom pattern; one API rejects unknown fields while another must ignore new fields for compatibility; one system requires serializing nulls while another expects nulls to be omitted from output.

If you share one global `ObjectMapper` and keep changing naming strategies, date formats, mix-ins, or features per request, integrations can interfere with each other. `ObjectMapper` is designed to be configured once and reused; mutating configuration after a mapper is already in use can also cause unpredictable bugs due to serializer/deserializer caches and concurrent requests.

Good design defines read/write policies along **integration contract boundaries**. Use a separate mapper per contract when differences involve modules, mix-ins, naming, subtypes, or multiple settings combined; use `ObjectReader` and `ObjectWriter` when you only need local read/write variations; configure dedicated HTTP/message converters when Spring needs to pick the right mapper at transport boundaries. After deserialization, translate partner DTOs into a stable internal model so the domain never depends on external formats.

This lesson uses Spring Framework 6 / Spring Boot 3 and Jackson 2.x in its examples. Some HTTP client, Kafka, and Jackson APIs may vary across versions; verify against the Javadoc of your active dependencies.

## 1. Why Do Multiple Integrations Require Multiple Policies?

Suppose an ordering application connects to three systems:

| Integration | Contract Characteristics |
|---|---|
| Partner A | Fields `order_id`, `customer_name`; date `dd/MM/uuuu`; ignore new unknown fields |
| Partner B | Fields `orderId`, `customerName`; ISO date; reject undeclared fields |
| Internal API | Internal DTOs, ISO dates, strict typing, and no coercion allowed |

The same order concept has different field names and binding rules. JSON from Partner A:

```json
{
  "order_id": "A-100",
  "customer_name": "An Nguyen",
  "created_date": "12/11/2026",
  "partner_note": "priority"
}
```

JSON from Partner B:

```json
{
  "orderId": "B-200",
  "customerName": "An Nguyen",
  "createdDate": "2026-11-12"
}
```

If you use a single mapper configured with `SNAKE_CASE`, Partner B may fail to map properly. If you enable tolerant unknown properties globally so Partner A can send extra fields, typos in the Internal API go unnoticed. If you set a global date format for Partner A, ISO endpoints get disrupted.

This is not merely a Jackson issue. It is a contract-boundary issue: each integration needs an explicit policy for incoming and outgoing data.

## 2. Parts of Jackson That Can Vary by Integration

A read/write policy can span:

| Policy Area | Examples |
|---|---|
| Property naming | `SNAKE_CASE`, `LOWER_CAMEL_CASE`, explicit names via `@JsonProperty` |
| Date/time | ISO-8601, custom patterns, timezone, precision |
| Unknown properties | Fail, ignore, or capture into a bounded extension map |
| Coercion | Whether numeric strings coerce to integers; whether enum ordinals are accepted |
| Null/inclusion | Write nulls, omit nulls, omit empty, or keep as-is |
| Access direction | `READ_ONLY`, `WRITE_ONLY`, output-only or input-only fields |
| Custom types | Money, partner codes, enum wire values, date wrappers |
| Polymorphism | Logical type IDs and subtype allowlists |
| Mix-ins/annotations | Applying metadata to classes you cannot edit |
| Views/filters | Permitted fields per representation |
| Security/resource limits | Trailing tokens, duplicate keys, nesting/string/number bounds |
| Data format | JSON, CBOR, Smile, XML, YAML, or other formats |

Not every difference requires a new `ObjectMapper`. Pick the narrowest configuration scope that satisfies the contract, without cramming incompatible policies into one shared mapper.

## 3. Architecture: Mapper per Contract, DTO per Partner

A maintainable structure:

```text
Partner A HTTP / webhook
        |
        v
Partner A message converter / reader
        |
        v
PartnerAOrderRequest DTO
        |
        v
Partner A adapter
        |
        v
Canonical Order command / domain model
        |
        +--------------------------+
        |                          |
        v                          v
Internal use case             Domain rules

Partner B HTTP / message
        |
        v
Partner B converter / reader
        |
        v
PartnerBOrderRequest DTO
        |
        v
Partner B adapter
        |
        +----> Canonical Order command
```

Each adapter is responsible for translating the external contract into the internal model. The domain never needs to know whether Partner A calls a field `order_id` or Partner B calls it `orderId`.

### 3.1. Why not use entities/domain models as every partner's DTO?

If all partners deserialize directly into one shared entity, that model accumulates annotations, aliases, custom serializers, ignore rules, and partner-specific exceptions. One change made for one partner can silently alter JSON for another partner.

Separate DTOs establish clear boundaries:

- Contain only fields that integration is permitted to send.
- Use types and date formats matching the contract.
- Prevent partners from updating internal administrative fields via mass assignment.
- Allow versioning DTOs without forcing domain model changes.
- Are easy to test with each partner's fixtures.

You do not necessarily need a distinct class per endpoint if endpoints genuinely share the exact same contract. Separate them when schemas, semantics, versions, or policies diverge meaningfully.

## 4. Choosing Between ObjectMapper, ObjectReader, and ObjectWriter

These three tools serve different scopes:

| Tool | Use When | Example |
|---|---|---|
| Separate `ObjectMapper` | Contracts differ in modules, mix-ins, naming, subtypes, date formats, or multiple settings | Separate mappers for Partner A and Partner B |
| `ObjectReader` | Per-target-type / per-read deserialization settings are needed | Strict reader vs. tolerant reader for the same DTO |
| `ObjectWriter` | Per-representation / per-write serialization settings are needed | Writer with view, pretty printing, or inclusion differences |

`ObjectReader` and `ObjectWriter` are immutable configuration objects that can be created from a configured mapper and reused. They fit features Jackson scopes at the reader/writer level.

Differences such as registered modules, naming strategies, mix-ins, subtype registries, or custom serializers normally belong to mapper configuration. Do not try to force them into readers/writers if the API does not expose that scope.

### 4.1. Reader/writer examples by use case

```java
ObjectReader strictPartnerReader = mapper.readerFor(PartnerEvent.class)
        .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

ObjectReader tolerantPartnerReader = mapper.readerFor(PartnerEvent.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter compactWriter = mapper.writerFor(PartnerEvent.class);

ObjectWriter prettyWriter = mapper.writerFor(PartnerEvent.class)
        .withDefaultPrettyPrinter();
```

Both readers share the same modules and naming strategy while enforcing different unknown-property policies. When two partners also differ in date formats and property naming, separate mappers are usually clearer.

### 4.2. Do not mutate mappers per request

Do not do this:

```java
// Never mutate a shared mapper per request.
mapper.setPropertyNamingStrategy(strategyFor(request.getPartner()));
mapper.configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);
```

Two concurrent requests can execute while configuration is changing. Serializer/deserializer caches may also have been built under earlier settings. Results will depend on request ordering and timing.

Create per-contract mappers at startup or select pre-configured readers/writers from a registry.

## 5. Building Multiple Mappers in Spring

Spring lets you declare multiple `ObjectMapper` beans and inject them by name using `@Qualifier`. Name beans to reflect contract boundaries:

- `internalApiObjectMapper`
- `partnerAObjectMapper`
- `partnerBObjectMapper`
- `legacyImportObjectMapper`

Avoid generic names like `mapper1` or `specialMapper`, which give readers no clue which system the mapper serves.

### 5.1. Configuring a shared Internal API mapper and two partner mappers

```java
@Configuration
public class JacksonIntegrationConfiguration {

    @Bean
    @Primary
    @Qualifier("internalApiObjectMapper")
    ObjectMapper internalApiObjectMapper(Jackson2ObjectMapperBuilder builder) {
        ObjectMapper mapper = builder.build();
        mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
        mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
        mapper.enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
        return mapper;
    }

    @Bean
    @Qualifier("partnerAObjectMapper")
    ObjectMapper partnerAObjectMapper(Jackson2ObjectMapperBuilder builder) {
        ObjectMapper mapper = builder.build();
        mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
        mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
        mapper.addMixIn(PartnerAOrderRequest.class, PartnerAOrderMixin.class);
        return mapper;
    }

    @Bean
    @Qualifier("partnerBObjectMapper")
    ObjectMapper partnerBObjectMapper(Jackson2ObjectMapperBuilder builder) {
        ObjectMapper mapper = builder.build();
        mapper.setPropertyNamingStrategy(PropertyNamingStrategies.LOWER_CAMEL_CASE);
        mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
        mapper.disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT);
        return mapper;
    }
}
```

`Jackson2ObjectMapperBuilder` is Spring's builder for Jackson 2.x. In Spring Boot, the builder is usually auto-configured with application modules, features, and customizers. Calling `build()` produces a fresh mapper; integration-specific policies are then applied before publishing the bean.

Here `@Primary` selects the internal mapper as the default candidate for unqualified type injection. Integrations must use explicit `@Qualifier`s. If there is no sensible default mapper, omit `@Primary` and require every injection site to specify a qualifier.

### 5.2. Why use `builder.build()` instead of `new ObjectMapper()`?

In a Spring Boot app, the builder may carry shared settings such as the Java Time module, Kotlin module, naming/customizers, date/time settings, or application-registered modules. Instantiating `new ObjectMapper()` directly can miss those settings.

`builder.build()` gives each mapper Spring's configured baseline before layering contract-specific policies. However, avoid mutating a shared builder repeatedly with `featuresToEnable`, `modules`, or `mixIn` before each `build()` call unless you control how settings accumulate. A clearer pattern is building from the baseline and applying custom changes directly on the newly built mapper before publishing the bean.

### 5.3. Notes on declaring multiple `ObjectMapper` beans

Spring Boot auto-configuration typically creates a default mapper only when no `ObjectMapper` bean is provided by the application. Once you declare your own mapper beans, auto-configuration conditions can change; do not assume a separate default mapper is still created automatically.

If the application needs a default mapper for HTTP MVC, declare a `@Primary` bean explicitly or configure the HTTP message converter directly. Also verify that `Jackson2ObjectMapperBuilder` and customizers are still created under your Spring Boot version.

## 6. Injecting the Right Mapper with `@Qualifier`

Partner A adapter example:

```java
@Component
public class PartnerAClient {
    private final ObjectMapper mapper;

    public PartnerAClient(
            @Qualifier("partnerAObjectMapper") ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public PartnerAOrderRequest readResponse(byte[] body) throws IOException {
        return mapper.readValue(body, PartnerAOrderRequest.class);
    }
}
```

Partner B adapter:

```java
@Component
public class PartnerBClient {
    private final ObjectMapper mapper;

    public PartnerBClient(
            @Qualifier("partnerBObjectMapper") ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public PartnerBOrderRequest readResponse(byte[] body) throws IOException {
        return mapper.readValue(body, PartnerBOrderRequest.class);
    }
}
```

`@Qualifier` clarifies which mapper belongs to which contract and avoids depending on bean creation order. Injecting plain `ObjectMapper` when multiple beans exist causes `NoUniqueBeanDefinitionException` unless `@Primary` or a qualifier resolves it.

Do not pass arbitrary mappers from controllers down into domain services. Keep deserialization at the adapter/transport boundary; internal services should receive translated canonical DTOs or commands.

## 7. Separating DTOs and Translating to Internal Models

Partner A DTO example:

```java
public record PartnerAOrderRequest(
        String orderId,
        String customerName,
        LocalDate createdDate,
        String partnerNote) {
}
```

Mix-ins or annotations on the DTO can describe its specific format. The adapter translates the DTO into an internal command:

```java
public record CreateOrderCommand(
        String externalOrderId,
        String customerName,
        LocalDate createdDate) {
}
```

```java
@Component
public class PartnerAOrderAdapter {
    public CreateOrderCommand toCommand(PartnerAOrderRequest request) {
        return new CreateOrderCommand(
                request.orderId(),
                request.customerName(),
                request.createdDate());
    }
}
```

`partnerNote` can be preserved in an adapter/audit model if needed, or intentionally dropped. The domain never needs to know whether that JSON key was `order_id` or `orderId`.

### 7.1. Do not share a DTO just because two JSON payloads look alike

Two partners might both send `id` and `name`, yet with different semantics: for one partner `id` is an order ID, while for the other it is a customer ID. Sharing a DTO invites maintainers to assume fields mean the same thing.

Share a DTO only when schemas and semantics are truly identical, share the same lifecycle/versioning, and enforce the same validation policy. Matching field names alone are not enough to prove identical contracts.

## 8. Date/Time Policies per Partner

Partner A sends dates as `dd/MM/uuuu`, while Partner B sends ISO dates. Declare the format on the dedicated DTO:

```java
public record PartnerAOrderRequest(
        String orderId,
        @JsonFormat(shape = JsonFormat.Shape.STRING, pattern = "dd/MM/uuuu")
        LocalDate createdDate) {
}
```

```java
public record PartnerBOrderRequest(
        String orderId,
        LocalDate createdDate) {
}
```

The mapper needs the Java Time module if the builder/Boot did not already register it:

```java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JavaTimeModule());
```

Property annotations work well when the format belongs to specific DTOs/properties. If all dates/times across an entire contract share one rule, configure the mapper or a custom module. Never set Partner A's custom date format globally on the `@Primary` mapper and hope Partner B stays unaffected.

For `Instant`, `OffsetDateTime`, and `LocalDateTime`, define timezone/offset semantics explicitly. `LocalDateTime` carries no timezone; never interpret it as UTC unless the contract states so.

## 9. Unknown Property and Coercion Policies

A partner may add new fields before consumers upgrade. Depending on the contract, consumers can ignore unknown fields or reject them.

Strict mapper:

```java
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Tolerant mapper:

```java
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Tolerant mode aids forward compatibility, yet it can hide typos—for instance, `quanity` might be silently ignored instead of raising an error. For strict contracts, reject unknown fields; for partner contracts with extension fields, consider a dedicated bounded `metadata` block rather than ignoring every typo.

Coercion is also an integration-level policy. For example, one partner might send `"3"` for an integer field; your system may accept it or require JSON number `3`. On supporting Jackson versions, configure coercion per logical type and test allowed token shapes explicitly.

Never relax coercion or unknown-property features globally just to make one partner payload parseable. Create a dedicated reader/mapper for that partner.

## 10. Null and Missing Field Policies

Different contracts may interpret states differently:

- Field absent: preserve current value.
- Field present with `null`: clear value or leave unchanged.
- Field present with empty string: set to empty string.
- Field present with value: replace.

For create requests, `null` may mean missing data. For PATCH, `absent` and `null` often differ in meaning. Plain DTOs using `String` or `Optional<String>` may collapse all three states depending on Jackson settings.

If semantics differ by partner, represent them explicitly using DTOs, patch wrappers, or tested custom deserializers. Do not attempt to use `@JsonInclude(NON_NULL)` to govern deserialization; `@JsonInclude` primarily controls output.

## 11. Serialization Policies Must Also Be Separated

Many applications think about mappers only when reading requests. Yet output is also a contract: which fields are emitted, how they are named, whether nulls are written, and how enums/dates are formatted.

For example, Partner A requires omitting nulls:

```java
ObjectMapper partnerAMapper = builder.build();
partnerAMapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
```

Partner B requires keeping nulls:

```java
ObjectMapper partnerBMapper = builder.build();
partnerBMapper.setSerializationInclusion(JsonInclude.Include.ALWAYS);
```

Never toggle inclusion on a shared mapper per response. Create dedicated writers when the difference is scoped to a single write path and Jackson supports it at writer scope:

```java
ObjectMapper partnerAOutputMapper = builder.build();
partnerAOutputMapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
ObjectWriter omitNulls = partnerAOutputMapper.writerFor(PartnerAOrderResponse.class);
```

This example uses a dedicated mapper because inclusion is part of Partner A's stable output policy. If only one property needs a different rule, use `@JsonInclude` on that DTO/property. Always verify the final JSON output.

## 12. HTTP MVC: Message Converters Select the Mapper

In Spring MVC, `@RequestBody` and `@ResponseBody` normally pass through `HttpMessageConverter`. The Jackson converter reads requests based on target Java type and request `Content-Type`; it writes responses based on return type and negotiated media type.

An important point: simply declaring multiple `ObjectMapper` beans does not tell Spring which mapper belongs to Partner A. Converters must be configured to use the matching mapper and accept only the matching media types.

### 12.1. Using vendor media types to separate contracts

If two integrations can use distinct media types, this is the cleanest approach:

```text
Partner A: application/vnd.example.partner-a+json
Partner B: application/vnd.example.partner-b+json
Internal:  application/json
```

Register the converters:

```java
@Configuration
public class PartnerMessageConverterConfiguration implements WebMvcConfigurer {
    private final ObjectMapper partnerAMapper;
    private final ObjectMapper partnerBMapper;

    public PartnerMessageConverterConfiguration(
            @Qualifier("partnerAObjectMapper") ObjectMapper partnerAMapper,
            @Qualifier("partnerBObjectMapper") ObjectMapper partnerBMapper) {
        this.partnerAMapper = partnerAMapper;
        this.partnerBMapper = partnerBMapper;
    }

    @Override
    public void extendMessageConverters(List<HttpMessageConverter<?>> converters) {
        MappingJackson2HttpMessageConverter partnerAConverter =
                new MappingJackson2HttpMessageConverter(partnerAMapper);
        partnerAConverter.setSupportedMediaTypes(List.of(
                MediaType.valueOf("application/vnd.example.partner-a+json")));

        MappingJackson2HttpMessageConverter partnerBConverter =
                new MappingJackson2HttpMessageConverter(partnerBMapper);
        partnerBConverter.setSupportedMediaTypes(List.of(
                MediaType.valueOf("application/vnd.example.partner-b+json")));

        converters.add(0, partnerAConverter);
        converters.add(0, partnerBConverter);
    }
}
```

`setSupportedMediaTypes()` scopes each converter to its contract's media type. The default JSON converter still handles `application/json` for the internal API.

Endpoint:

```java
@PostMapping(
        path = "/partner-a/orders",
        consumes = "application/vnd.example.partner-a+json",
        produces = "application/vnd.example.partner-a+json")
public PartnerAOrderResponse receivePartnerA(
        @RequestBody PartnerAOrderRequest request) {
    return partnerAService.handle(request);
}
```

Requests with other media types are rejected by the endpoint/converter per contract. `consumes` and `produces` govern mapping/content negotiation; the converter executes the Jackson binding.

### 12.2. Never register two converters supporting the same generic media type with conflicting policies

If both Partner A and Partner B send `application/json`, two converters both claiming `application/json` become ambiguous. Spring scans the converter list in order and picks the first match; behavior then depends on registration order rather than partner identity.

If you can adjust the contract, use vendor or versioned media types. If you cannot change the media type, pick one of these alternatives:

- Separate endpoints and use argument resolvers/handlers that choose the mapper explicitly.
- Accept `JsonNode` and bind using the endpoint's reader/mapper.
- Write a custom converter conditioned on target type and explicit context.
- Use dedicated adapters/clients on outbound paths rather than relying on shared MVC converters.

Never add two converters both handling `application/json` and hope Spring guesses the partner from the payload. Converter selection has no business-identity awareness unless the contract provides a signal.

### 12.3. Binding manually from `JsonNode` when media types cannot distinguish contracts

If two endpoints both accept `application/json` yet require different mappers, MVC can parse the body into a `JsonNode` and the endpoint can bind the tree with the right mapper:

```java
@RestController
public class PartnerWebhookController {
    private final ObjectMapper partnerAMapper;

    public PartnerWebhookController(
            @Qualifier("partnerAObjectMapper") ObjectMapper partnerAMapper) {
        this.partnerAMapper = partnerAMapper;
    }

    @PostMapping(path = "/webhooks/partner-a", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Void> partnerA(@RequestBody JsonNode body) throws IOException {
        try (JsonParser parser = body.traverse(partnerAMapper)) {
            PartnerAOrderRequest request = partnerAMapper
                    .readerFor(PartnerAOrderRequest.class)
                    .readValue(parser);
            partnerAService.handle(request);
        }
        return ResponseEntity.accepted().build();
    }
}
```

This is an illustrative approach; the controller must inject the service and handle errors per application rules. `JsonNode` is parsed by the default converter, and then Partner A's mapper performs tree-to-DTO binding. This avoids reading the raw body twice, though certain parser-level behaviors—such as duplicate keys or initial token coercion—have already been handled by the tree-building mapper. If those parser-level policies matter, use a custom argument resolver/converter reading the raw stream directly with Partner A's mapper.

### 12.4. When do you need a custom `HttpMessageConverter`?

A custom converter fits when you need to:

- Pick a mapper via an annotation on a controller parameter.
- Apply a specific reader for target DTOs.
- Inspect schema/version headers prior to binding.
- Handle custom envelopes or framing.
- Control specialized exception mapping or streaming.

Keep `canRead`/`canWrite` narrow and predictable. Avoid a converter matching `Object.class` and every media type, as it can intercept traffic meant for JSON/XML/binary converters.

## 13. Outbound HTTP: One Client per Partner

On outbound calls to partners, you do not need to rely on a global MVC converter. Configure a dedicated HTTP client per contract.

### 13.1. `RestClient` with a dedicated converter

Spring Framework 6.1 introduces `RestClient`. Example creating a client with Partner A's mapper:

```java
MappingJackson2HttpMessageConverter partnerAJsonConverter =
        new MappingJackson2HttpMessageConverter(partnerAMapper);
partnerAJsonConverter.setSupportedMediaTypes(List.of(
        MediaType.APPLICATION_JSON,
        MediaType.valueOf("application/vnd.example.partner-a+json")));

RestClient partnerAClient = RestClient.builder()
        .messageConverters(converters -> {
            converters.removeIf(
                    converter -> converter instanceof MappingJackson2HttpMessageConverter);
            converters.add(0, partnerAJsonConverter);
        })
        .build();
```

This replaces the client's default Jackson converter with one backed by Partner A's mapper, while keeping other converters (String, byte array, resource, form) intact if needed.

In Spring Boot, inject a pre-customized `RestClient.Builder` instead of calling `RestClient.builder()` directly. If one builder is shared across clients, clone or instantiate separate builders so customizations do not leak between partner clients.

Calling the API:

```java
PartnerAOrderResponse response = partnerAClient.post()
        .uri("/orders")
        .contentType(MediaType.valueOf("application/vnd.example.partner-a+json"))
        .accept(MediaType.valueOf("application/vnd.example.partner-a+json"))
        .body(partnerARequest)
        .retrieve()
        .body(PartnerAOrderResponse.class);
```

Because the client holds its own mapper, request serialization and response deserialization obey the same partner contract. If request and response follow different policies, configure separate readers/writers at the converter or client level.

### 13.2. `RestTemplate` with a dedicated message converter

For applications still using `RestTemplate`, create a separate instance and replace its Jackson converter:

```java
MappingJackson2HttpMessageConverter partnerBConverter =
        new MappingJackson2HttpMessageConverter(partnerBMapper);
partnerBConverter.setSupportedMediaTypes(List.of(
        MediaType.APPLICATION_JSON,
        MediaType.valueOf("application/vnd.example.partner-b+json")));

RestTemplate partnerBRestTemplate = new RestTemplate();
List<HttpMessageConverter<?>> converters =
        new ArrayList<>(partnerBRestTemplate.getMessageConverters());
converters.removeIf(
        converter -> converter instanceof MappingJackson2HttpMessageConverter);
converters.add(0, partnerBConverter);
partnerBRestTemplate.setMessageConverters(converters);
```

This configuration is scoped to the client instance. Never mutate a shared `RestTemplate` after serving begins. With Spring Boot's `RestTemplateBuilder`, construct the instance from the builder to keep standard timeouts, request factories, and interceptors, then swap the converter as the final configuration step.

## 14. Reactive HTTP: Configuring Dedicated `WebClient` Codecs

`WebClient` uses codecs instead of `HttpMessageConverter`s. To use Partner A's mapper, configure Jackson encoders/decoders:

```java
ExchangeStrategies partnerAStrategies = ExchangeStrategies.builder()
        .codecs(codecs -> {
            codecs.defaultCodecs().jackson2JsonEncoder(
                    new Jackson2JsonEncoder(partnerAMapper,
                            MediaType.APPLICATION_JSON,
                            MediaType.valueOf("application/vnd.example.partner-a+json")));
            codecs.defaultCodecs().jackson2JsonDecoder(
                    new Jackson2JsonDecoder(partnerAMapper,
                            MediaType.APPLICATION_JSON,
                            MediaType.valueOf("application/vnd.example.partner-a+json")));
        })
        .build();

WebClient partnerAWebClient = WebClient.builder()
        .exchangeStrategies(partnerAStrategies)
        .build();
```

Constructors and codec setup can differ across Spring Framework versions; verify `Jackson2JsonEncoder`/`Jackson2JsonDecoder` signatures for your version. In Spring Boot, start from an injected `WebClient.Builder` and apply `ExchangeStrategies` for the specific client.

Invocation:

```java
Mono<PartnerAOrderResponse> result = partnerAWebClient.post()
        .uri("https://partner-a.example.test/orders")
        .contentType(MediaType.valueOf("application/vnd.example.partner-a+json"))
        .accept(MediaType.valueOf("application/vnd.example.partner-a+json"))
        .bodyValue(partnerARequest)
        .retrieve()
        .bodyToMono(PartnerAOrderResponse.class);
```

Never mutate codecs on a `WebClient` shared across integrations. Create separately configured builders/clients at startup and reuse them.

## 15. Message Brokers Also Need Per-Contract Mappers

HTTP is not the only boundary. An application may consume events from Kafka or RabbitMQ with distinct naming, schema, and type policies.

### 15.1. Spring Kafka

Spring Kafka provides JSON serializers/deserializers that accept an `ObjectMapper`:

```java
JsonSerializer<PartnerAEvent> serializer =
        new JsonSerializer<>(partnerAMapper);

JsonDeserializer<PartnerAEvent> deserializer =
        new JsonDeserializer<>(PartnerAEvent.class, partnerAMapper);
```

Producer factories and consumer factories should be configured per event contract. If Topic A and Topic B use different mappers, construct separate serializers/deserializers and factories rather than flipping features on a global mapper before each record.

Depending on Spring Kafka version, constructors, type-header policies, and trusted-package settings differ. When using type headers, check whether consumers trust producer-sent headers; never let arbitrary metadata instantiate classes outside an allowlist. Prefer fixed target types or controlled subtype mappings.

### 15.2. RabbitMQ

With Spring AMQP, `Jackson2JsonMessageConverter` can be constructed with a dedicated mapper:

```java
Jackson2JsonMessageConverter partnerAMessageConverter =
        new Jackson2JsonMessageConverter(partnerAMapper);
```

Attach that converter to the `RabbitTemplate` or listener container factory for that integration. When multiple listeners require different contracts, create separate container factories/converters.

Verify message properties such as content type, type headers, and trusted packages for your Spring AMQP version. Dedicated converters do not replace producer authentication, schema-version checks, or business validation.

## 16. Read and Write Policies Can Differ Within the Same Integration

A partner may send inputs in an older format while expecting responses in a newer format. In that case, input and output do not need to share the exact same policy.

Example:

- Input: accept `created_date` and legacy alias `createdAt`.
- Output: emit only `created_date`.
- Input: tolerant of unknown new fields.
- Output: emit only allowlisted fields.

You can use separate `ObjectReader` and `ObjectWriter` instances:

```java
ObjectReader partnerAInputReader = partnerAMapper
        .readerFor(PartnerAOrderRequest.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter partnerAOutputWriter = partnerAMapper
        .writerFor(PartnerAOrderResponse.class)
        .with(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

The date feature example is purely illustrative; match the exact format specified by the partner. If output requires substantially different serializers/modules or mix-ins than input, use a separate mapper for the write path or separate output DTOs.

Never assume a mapper must apply identical serialization and deserialization policies. Document input and output contracts explicitly in integration specifications.

## 17. Mapper per Partner or Mapper per Format?

An application may slice mappers across multiple axes:

- By partner: Partner A, Partner B.
- By version: Partner A v1, Partner A v2.
- By data format: JSON, CBOR, XML.
- By purpose: public API, internal event, file import.

You do not need a mapper for every combination if several share the exact same policy. Neither should you force everything into one mapper just to minimize bean count.

A registry can model boundaries cleanly:

```java
public enum IntegrationContract {
    PARTNER_A_V1,
    PARTNER_A_V2,
    PARTNER_B_V1,
    INTERNAL_JSON
}
```

```java
public final class IntegrationMapperRegistry {
    private final Map<IntegrationContract, ObjectMapper> mappers;

    public IntegrationMapperRegistry(
            ObjectMapper partnerAV1,
            ObjectMapper partnerAV2,
            ObjectMapper partnerB,
            ObjectMapper internal) {
        this.mappers = Map.of(
                IntegrationContract.PARTNER_A_V1, partnerAV1,
                IntegrationContract.PARTNER_A_V2, partnerAV2,
                IntegrationContract.PARTNER_B_V1, partnerB,
                IntegrationContract.INTERNAL_JSON, internal);
    }

    public ObjectMapper mapperFor(IntegrationContract contract) {
        ObjectMapper mapper = mappers.get(contract);
        if (mapper == null) {
            throw new IllegalArgumentException("Unsupported contract: " + contract);
        }
        return mapper;
    }
}
```

In Spring applications, qualifiers handle direct injection; a registry is useful when the contract is selected from a verified logical code at runtime. Never use a payload-supplied class name string to look up or instantiate a mapper.

## 18. Selecting Contracts Safely from Requests

When an endpoint supports multiple contracts, the selection signal must be explicit and validated:

- Published route/path version.
- Vendor media type.
- Server-defined version header.
- Configured message topic/subject.
- Authenticated partner identity mapped via a server-side registry.

Never select a mapper from a `mapperClass`, `javaType`, or package name field sent inside the payload. Never let requests control module registration.

Example selecting an adapter after authentication:

```java
IntegrationContract contract = contractRegistry.contractFor(authenticatedPartnerId);
ObjectReader reader = readers.get(contract);
PartnerCommand command = reader.readValue(bodyBytes);
```

`authenticatedPartnerId` must come from verified credentials/security context, never from an unverified JSON field. Even when route or media type determines the contract, still verify the caller is authorized to use that contract.

## 19. Handling Schema Versions and Migrations

Partner contracts evolve over time. You can maintain versioned mappers/DTOs:

```text
Partner A v1 JSON -> PartnerAOrderV1 DTO --+
                                          +--> CanonicalOrderCommand
Partner A v2 JSON -> PartnerAOrderV2 DTO --+
```

The older version might use `order_id` while the newer uses `id`; the adapter handles conversion. The domain sees only one canonical command.

Workflow:

1. Determine version via route, media type parameter, or published metadata.
2. Select a fixed reader/mapper for that version.
3. Deserialize into the versioned DTO.
4. Validate against that version's schema/constraints.
5. Translate the DTO into the canonical command.
6. Record version metrics and deprecation dates for older versions.

Never mutate an active mapper to "temporarily support" a new version mid-request. Maintain separate version configurations and test fixtures per version.

## 20. Do Not Embed Arbitrary Partner Logic in Custom Serializers/Deserializers

A custom handler should represent a specific data type or wire-format rule. If a `MoneyDeserializer` checks a partner name from global state to choose a format, that handler becomes request-dependent and unsafe for concurrent execution.

Better approaches:

- Create `PartnerAMoneyDeserializer` and `PartnerBMoneyDeserializer` in separate modules.
- Use different DTO/property annotations when formatting differs only on specific properties.
- Use contextual deserializers driven by immutable property metadata.
- Convert in the adapter after deserializing raw DTOs when differences are business semantics rather than token formats.

Never call databases, HTTP endpoints, or external services from custom deserializers. If format resolution depends on dynamic system data, deserialize to raw values first and resolve them in the application service.

## 21. Shared Modules vs. Dedicated Modules

Some modules belong to every mapper (e.g., Java Time or Kotlin), while others belong to a single integration.

You can partition them as:

```text
Common Jackson modules
  - JavaTimeModule
  - ParameterNamesModule (if needed)
  - application-wide scalar modules

Partner A modules
  - PartnerA legacy date format
  - PartnerA enum serializer
  - PartnerA mix-ins

Partner B modules
  - PartnerB money format
  - PartnerB subtype mapping
```

With the Spring Boot builder, common modules can be registered in the baseline. Partner-specific modules are added after `builder.build()` on the dedicated mapper.

Do not register partner-specific modules on the `@Primary` mapper if the internal API does not follow that contract. If a domain type has different wire representations across partners, separate DTOs/adapters are usually clearer than global serializers on domain entities.

## 22. Controlling Mix-Ins per Mapper

Mix-ins are handy when applying annotations to uneditable classes. However, mix-ins bind to a specific mapper:

```java
partnerAMapper.addMixIn(
        LegacyPartnerOrder.class,
        PartnerAOrderMixin.class);
```

Do not register Partner A's mix-in on Partner B's mapper if it alters field names, visibility, or creators. Mix-ins can affect both serialization and deserialization, so test both directions.

If the same legacy class is used by two integrations with different contracts, use two separate mappers, each with its own mix-in. Still, separate adapter DTOs are usually easier to understand when the two contracts diverge heavily.

## 23. Controlling Subtypes and Polymorphic Policies per Integration

A partner may send multiple event variants distinguished by a `kind` field. That partner's subtype allowlist belongs in that integration's mapper/DTO:

```java
@JsonTypeInfo(use = JsonTypeInfo.Id.NAME,
        include = JsonTypeInfo.As.PROPERTY,
        property = "kind")
@JsonSubTypes({
        @JsonSubTypes.Type(value = PartnerAOrderCreated.class, name = "order_created"),
        @JsonSubTypes.Type(value = PartnerAOrderCancelled.class, name = "order_cancelled")
})
public interface PartnerAEvent {
}
```

Never enable broad default typing on external payloads. Never let partner-supplied type IDs or class names instantiate arbitrary classes on the classpath. If Partner B has a different event vocabulary, use a separate base type/DTO and allowlist.

## 24. Testing Each Mapper by Its Contract

Each mapper needs its own contract test suite. Partner A example:

```java
class PartnerAObjectMapperTest {
    private final ObjectMapper mapper = createPartnerAMapper();

    @Test
    void readsSnakeCaseAndPartnerDateFormat() throws Exception {
        String json = """
                {
                  "order_id": "A-100",
                  "customer_name": "An Nguyen",
                  "created_date": "12/11/2026"
                }
                """;

        PartnerAOrderRequest request = mapper.readValue(
                json, PartnerAOrderRequest.class);

        assertEquals("A-100", request.orderId());
        assertEquals("An Nguyen", request.customerName());
        assertEquals(LocalDate.of(2026, 11, 12), request.createdDate());
    }
}
```

Test Partner B separately using camelCase JSON and ISO dates. Never reuse the same fixture and simply swap mappers; fixtures should represent each partner's real payloads.

## 25. Testing That Mappers Do Not Interfere With Each Other

An important test checks that Partner A's payload deserializes cleanly with Mapper A while Mapper B enforces its own policy:

```java
@Test
void partnerPoliciesRemainIndependent() throws Exception {
    String partnerAJson = """
            {"order_id":"A-100","created_date":"12/11/2026"}
            """;

    PartnerAOrderRequest a = partnerAMapper.readValue(
            partnerAJson, PartnerAOrderRequest.class);
    assertEquals("A-100", a.orderId());

    assertThrows(JsonProcessingException.class,
            () -> partnerBMapper.readValue(
                    partnerAJson, PartnerBOrderRequest.class));
}
```

Exact conditions depend on DTO definitions and mapper strictness. The goal is proving Partner A's settings do not leak implicitly into Partner B.

Also test:

- Partner A unknown properties are ignored per policy; Partner B rejects them.
- Date format A is rejected by B.
- Partner A's custom enum rules do not change Partner B's enum output.
- Mix-in A does not alter internal mapper properties.
- Each partner's serialization output has its own field names and null policies.

## 26. Testing Spring HTTP Converters and Content Negotiation

Mapper unit tests do not prove MVC selects the right converter. Use `MockMvc` or `WebTestClient` to test the HTTP boundary:

```java
mockMvc.perform(post("/partner-a/orders")
        .contentType("application/vnd.example.partner-a+json")
        .accept("application/vnd.example.partner-a+json")
        .content(partnerAJson))
    .andExpect(status().isAccepted());
```

Also verify:

- Requests with the vendor media type bind using Mapper A.
- Unsupported media types are rejected (typically `415`).
- Malformed bodies return `400` per the error contract.
- Response `Content-Type` matches the negotiated representation.
- Unsupported `Accept` headers yield `406`.
- Internal endpoints still use the default mapper without being hijacked by partner converters.

If two converters both support `application/json`, explicitly test converter ordering and target types. Prefer distinct media types or argument resolvers whenever policies differ per endpoint.

## 27. Testing Outbound Clients

For `RestClient`/`WebClient`, tests should verify both bodies and headers:

- Request `Content-Type` is accurate.
- Request `Accept` is accurate.
- Request JSON bodies serialize with the partner mapper.
- Response JSON bodies deserialize with the partner mapper.
- Wrong response media types are rejected or handled per policy.
- Mapping failures never turn into successful responses.

Use `MockWebServer`, WireMock, or a mock HTTP server to capture raw bytes and headers. Do not mock `PartnerAClient` exclusively, because doing so skips the real serializer and message converter.

## 28. Testing Message Converters and Consumer Factories

For Kafka/RabbitMQ, verify:

- Producer serializers use the right mapper.
- Consumer deserializers use the right mapper and target type.
- Type headers and schema metadata are constrained.
- Unknown type IDs or untrusted classes are rejected.
- Older payload versions are handled per compatibility policy.
- Mappers for other topics/queues remain unaffected.
- Error handlers, retries, and dead-letter queues distinguish transient errors from invalid payloads.

Do not test only `mapper.readValue()` directly if production uses Spring Kafka/Rabbit converters. Integration tests should exercise the serializer/deserializer or converter configured on the container factory.

## 29. Managing Errors per Contract

Each integration may need distinct error mappings, yet internal errors should be classified uniformly:

| Error | Meaning | Handling |
|---|---|---|
| Unsupported media type | No mapper/converter matches format | Reject early without guessing format |
| Parse error | Bytes/text violate format syntax | Report malformed payload |
| Mapping error | Token/field incompatible with DTO | Report invalid field/type |
| Validation error | DTO instantiated yet violates constraints | Return validation error per contract |
| Business error | Structurally valid yet operation disallowed | Return business error code |
| Schema/version error | Unsupported version or unknown schema ID | Quarantine or reject per policy |
| Transport error | Timeout, connection failure, or truncated body | Bounded retry if appropriate |

Never return stack traces or sensitive raw payloads. Log integration name, contract version, correlation ID, exception type, and redacted field paths.

## 30. Performance and Mapper Count

Having multiple mappers does not mean instantiating a new mapper per request. Mappers carry initialization cost and serializer/deserializer caches. Build one instance per stable contract/configuration and reuse it.

An application might maintain a handful of mappers by partner, version, or format; that count is small and intentional. If the system supports thousands of dynamic tenants or schemas, do not allocate unbounded mappers per tenant. Use a shared base configuration with locally scoped readers/writers, bounded caches, or a different adapter/version strategy.

Never store mappers in an unbounded map keyed by client-sent headers. Select only from a server-managed allowlist registry.

## 31. Lifecycle and Thread Safety

Once configured, `ObjectMapper`, `ObjectReader`, and `ObjectWriter` are reusable per Jackson's design. To keep them safe:

- Register modules, mix-ins, and features before the mapper is used.
- Never mutate mappers after startup.
- Use immutable readers/writers for per-use-case variations.
- Keep custom serializers/deserializers stateless or backed by immutable configuration.
- Never store request-specific values in serializer/deserializer fields.
- Never retain `JsonParser`/`JsonGenerator` across calls.
- Never instantiate new mappers per request.

When contracts change, build a new bean/configuration version and roll it out cleanly. Never mutate a mapper actively shared across threads.

## 32. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| One global mapper for all partners | Conflicting naming/date/null/unknown policies | Mapper per contract or scoped readers/writers |
| Mutating mapper features per request | Race conditions and inconsistent caches | Configure mappers at startup |
| Declaring multiple mapper beans only | Spring converters still use a different mapper | Wire converters/clients/codecs explicitly |
| Two MVC converters both supporting `application/json` | Converter selection depends on ordering | Vendor media types or argument resolvers |
| Sharing domain entities across all partners | Annotations and sensitive fields get tangled | Separate DTOs and adapters |
| Using `@Primary` instead of qualifiers at integrations | Default bean injected by mistake | `@Qualifier` per partner/client |
| Creating a new mapper per request | Startup overhead and lost caches | Singleton mapper per contract |
| Using `JsonNode` without considering parser policies | Duplicates/coercion already handled by initial mapper | Custom converter if parser-level policy matters |
| Letting payloads pick mappers/classes | Can instantiate unauthorized types or policies | Allowlist registry and verified identity |
| Skipping real HTTP/message converter tests | Unit mapper passes while transport uses another mapper | Integration tests across real boundaries |

## 33. Workflow for Designing Multiple Read/Write Policies

When adding a new system integration, follow these steps:

1. Gather sample input/output payloads and the system's schema/version specs.
2. Document property naming, date/time, null, unknown-field, coercion, subtype, and format rules.
3. Determine which differences are mapper-wide vs. handled by `ObjectReader`/`ObjectWriter`.
4. Create separate DTOs if semantics or field allowlists differ from internal models.
5. Declare named mapper beans and inject them with `@Qualifier`.
6. For inbound HTTP, configure matching message converters or argument resolvers—never just the mapper bean alone.
7. For outbound HTTP, create dedicated `RestClient`, `RestTemplate`, or `WebClient` instances with matching converters/codecs.
8. For brokers, configure serializers/deserializers and container factories per contract.
9. Translate DTOs into canonical commands/domain models inside adapters.
10. Write contract tests, mismatch tests, and transport integration tests.
11. Document schema versions, error mappings, and compatibility windows.
12. Instantiate each mapper once, reuse it, and monitor errors per integration.

## 34. Pre-Production Checklist for Integrations

- [ ] Partner input/output contracts and payload fixtures are documented.
- [ ] DTOs contain only fields the partner is allowed to send.
- [ ] Mappers/readers/writers have clear names and scopes.
- [ ] Modules, mix-ins, date formats, and naming policies are finalized before use.
- [ ] Mappers are injected via `@Qualifier` in adapters/clients.
- [ ] Mappers are never mutated per request.
- [ ] `@Primary` is reserved intentionally for the default mapper.
- [ ] MVC converters match the right media types and mappers.
- [ ] No ambiguous converters compete over a shared media type with conflicting policies.
- [ ] Outbound HTTP clients use matching converters/codecs.
- [ ] Message brokers use dedicated serializers/deserializers and type policies.
- [ ] Input and output policies are tested independently.
- [ ] Unknown fields, coercion, nulls, and date formats have explicit tests.
- [ ] DTOs translate to canonical commands/domain models.
- [ ] Error responses omit raw payloads and stack traces.
- [ ] Integration tests verify real bytes, headers, and mappers.
- [ ] Schema versioning and compatibility transition plans are defined.

## 35. Key Takeaways

When multiple systems follow different contracts, place Jackson policies at each corresponding integration boundary. Use dedicated `ObjectMapper`s when differences involve modules, naming, mix-ins, subtypes, or broad settings; use `ObjectReader`/`ObjectWriter` when only local read/write variations are needed. In Spring MVC, declaring mapper beans alone does not control which converter runs: configure message converters and media types explicitly. For outbound HTTP or message brokers, create separate clients, converters, or codecs per contract.

Keep DTOs per partner and translate them to internal models via adapters. Never mutate mappers per request, never let payloads pick arbitrary classes or mappers, and never register ambiguous converters sharing the same media type. Test mappers, transport converters, headers, raw bytes, and schema versions independently per integration. When each boundary owns a clearly named and thoroughly tested read/write policy, changes from one partner are far less likely to break other integrations.
