# Managing Multiple JSON Policy Sets in the Same Application

An application may exchange JSON with multiple groups of systems, and each group can have a different data contract. A public API may use camelCase and return only exposed fields; a legacy partner may require snake_case; internal storage may need to preserve full details; an external webhook may require a lenient read policy to accept new fields.

If every flow uses a single JSON configuration, these requirements easily conflict. Changing field naming for one partner could break the public API. Ignoring unknown fields for webhook compatibility could mask internal data errors. A database-oriented serializer might also accidentally expose properties that should never appear in a response.

The proper organization is to define **JSON policy sets aligned with data contracts and usage boundaries**, then bind each policy to the appropriate ObjectMapper, ObjectReader/ObjectWriter, or HTTP codec. Every policy needs its own name, purpose, configuration, and tests.

## 1. Why Does an Application Need Multiple JSON Policies?

ObjectMapper does not only decide how objects become JSON. It also governs how JSON is read, how unknown fields, null fields, property names, dates/times, enums, polymorphic types, custom serializers, and many other rules are handled.

Those rules can differ across data boundaries.

Example of an e-commerce application:

| Boundary | JSON Requirement | Applicable Policy |
|---|---|---|
| Public API | Stable contract, expose only published fields | Dedicated DTOs, camelCase, standardized date/time format |
| Partner API | Compatible with legacy contract | snake_case, contract-defined null and unknown-field rules |
| Inbound webhook | Accept new fields from provider | Controlled lenient reading, business validation after parsing |
| Internal snapshot storage | Preserve full state for restoration | Versioned internal schema, do not use public DTOs |
| Audit/event log | Consistent representation for traceability | Fixed time format, enum, and business type representations |
| Legacy system integration | Compatible with historical format | Custom serializers/deserializers or dedicated adapter DTOs |

A JSON policy should answer the following questions:

- Which contract does the data belong to?
- Who are the producer and consumer?
- Is this inbound or outbound data?
- Which fields are allowed to appear?
- How are missing, null, or unknown fields handled?
- How are field names and date/time formats specified?
- Which special data types require dedicated modules or serializers?
- Where is the contract version tested?

Once these questions are answered, deciding whether a separate mapper is required or whether a dedicated reader/writer suffices becomes much clearer.

## 2. Distinguishing ObjectMapper, ObjectReader, and ObjectWriter

Jackson provides multiple configuration levels. Not every JSON difference requires creating another ObjectMapper.

| Component | Role | When to Use |
|---|---|---|
| ObjectMapper | Overall configuration for serialization and deserialization | A policy set sharing many common rules |
| ObjectReader | JSON read configuration bound to target type and read options | Multiple reading styles sharing the same mapper |
| ObjectWriter | JSON write configuration bound to source type and write options | Multiple output formats sharing the same mapper |
| JsonFactory | Low-level component creating parsers/generators | Need control over token reading/writing or factory behavior |
| Module | Adds serializers, deserializers, and data type support | Data types or formats needing extra support |

### 2.1. Using One ObjectMapper with Multiple ObjectReader/ObjectWriter Instances

If flows share modules, naming strategies, and most settings, differing only in a few read or write features, consider ObjectReader/ObjectWriter.

For example, an application has one standard mapper, but needs a writer that pretty-prints JSON only when exporting files:

~~~java
ObjectMapper mapper = createApplicationMapper();

ObjectWriter compactWriter =
    mapper.writerFor(OrderResponse.class);

ObjectWriter prettyWriter =
    mapper.writerFor(OrderResponse.class)
        .with(SerializationFeature.INDENT_OUTPUT);

String compactJson = compactWriter.writeValueAsString(response);
String prettyJson = prettyWriter.writeValueAsString(response);
~~~

Both writers use the same base mapper while carrying distinct write configurations. There is no need to create two ObjectMappers just to toggle INDENT_OUTPUT.

Similarly, ObjectReader can apply per-read features:

~~~java
ObjectReader strictReader = mapper.readerFor(PartnerRequest.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectReader compatibleReader = mapper.readerFor(PartnerRequest.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

This works well when two read modes share modules, field naming, and data type rules, differing only in unknown-field handling.

ObjectReader and ObjectWriter are immutable configuration objects under normal usage: calling with/without creates a new reader/writer configuration. They can be pre-created and reused, making the intent of each flow explicit in code.

### 2.2. Using Multiple ObjectMappers When Contracts Genuinely Differ

Create separate mappers when flows have substantially different rule sets, such as:

- One partner uses snake_case while internal systems use camelCase.
- One contract requires a different date/time format.
- One flow needs a custom serializer for currency types while another uses standard representation.
- One boundary requires a fundamentally different unknown-field policy.
- A legacy system needs dedicated mix-ins or compatibility rules.
- Different trust boundaries require different polymorphic type and allowlist configurations.

Example:

~~~text
                     Application
                          |
              +-----------+-----------+
              |           |           |
              v           v           v
        Public API    Partner API   Internal Store
              |           |           |
              v           v           v
        publicMapper partnerMapper internalMapper
              |           |           |
              v           v           v
        Public DTO   Partner DTO   Storage Model
~~~

Each mapper should be named after its contract or usage boundary, such as publicApiMapper, partnerApiMapper, webhookMapper, or internalSnapshotMapper. Names like defaultMapper2 or specialMapper make it hard for readers to tell whom the mapper serves.

Do not create a new mapper per request. A mapper is a long-lived application configuration component, created at startup and reused after configuration completes.

## 3. Designing Policies Before Writing Configuration

A policy set should have a clear scope. You can document it with a table before implementation:

| Policy Attribute | Public API | Partner API | Inbound Webhook |
|---|---|---|---|
| DTO type | Public request/response | Partner request/response | Event DTO |
| Naming | camelCase | snake_case | Per provider payload |
| Unknown fields | Per public contract | Per partner version | May ignore unknown fields |
| Null output | Per contract | Per legacy contract | Not applicable to reads |
| Date/time | Agreed ISO-8601 | Partner-required format | Parse per provider format |
| Unknown enums | Handle per contract | Compatibility adapter if needed | Map to error or controlled unknown state |
| Custom types | Public types | Partner adapter types | Dedicated event types |
| Security | Public DTOs, no broad typing | Necessary type allowlist | Do not trust input |

This table is not Jackson configuration. It is contract design documentation that helps decide which rules belong in the mapper and which belong in DTOs or the business layer.

### 3.1. Separating Read and Write Policies When Necessary

Input and output often have different requirements.

For example:

- An inbound webhook may ignore unknown fields so the provider can add fields the consumer does not yet use.
- An outbound API response needs strict control over which fields are emitted.
- Internal snapshots must be able to deserialize multiple historical data versions.
- An event producer must emit the exact schema consumers expect.

Do not assume a read/write feature pair must match simply because both use the same ObjectMapper. You can use dedicated readers/writers or separate mappers per direction if configurations diverge significantly.

### 3.2. Separating DTOs by Contract

Many differences should not be solved by multiplying mappers. If the public API and database model have different fields, use separate DTOs or storage models.

Example:

~~~java
public record UserPublicResponse(
    String id,
    String displayName
) {}

public record UserStorageDocument(
    String id,
    String displayName,
    String email,
    String passwordHash,
    String internalStatus
) {}
~~~

The public response lacks passwordHash and internalStatus. Thus, the mapper does not have to struggle to strip sensitive fields from a large Entity to produce an API response.

DTOs express the contract in Java types. The mapper handles formatting and JSON conversion for those types.

## 4. Creating Multiple ObjectMappers in a Java Application

With Jackson 2.x, you can use the JsonMapper builder to create mappers and register modules. The example below creates an internal mapper and a partner mapper.

~~~java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jdk8.Jdk8Module;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class JsonPolicies {

    private JsonPolicies() {
    }

    public static ObjectMapper createInternalMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .addModule(new Jdk8Module())
            .build();
    }

    public static ObjectMapper createPartnerMapper(
        ObjectMapper internalMapper
    ) {
        ObjectMapper mapper = internalMapper.copy();

        mapper.setPropertyNamingStrategy(
            PropertyNamingStrategies.SNAKE_CASE
        );
        mapper.configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            false
        );
        mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);

        return mapper;
    }
}
~~~

The partner mapper is created by copying the internal mapper, so it inherits existing modules and base settings. It then adds its own rules for property naming, unknown fields, and null values.

In the example, the partner allows ignoring unknown fields. This is a contract-driven decision, not a default that should be applied to every API. If a partner requires detecting schema-mismatched payloads, keep strict mode enabled and return clear integration errors.

### 4.1. When to Use copy()?

ObjectMapper.copy() creates an independent mapper initialized with the source mapper's configuration. This is helpful when two policies share most modules and settings.

Use copy() when:

- Two mappers share handling for JavaTime, Optional, and common data types.
- Only a few features or the naming strategy differ.
- You want to retain registered modules without repeating the module list.

Build a mapper from scratch when two boundaries have substantially different modules, factories, or security rules. Creating a separate mapper should be treated as a contract decision, not a quick fix for every serialization error.

copy() should not be called per request. Create the primary mappers at application startup, finish configuring them, and then share them.

### 4.2. Avoid Mutating a Mapper After Putting It into Use

ObjectMapper is designed for concurrent use once configuration completes. Therefore, register modules, naming strategies, features, mix-ins, and serializers before the mapper is shared across processing threads.

Avoid writing:

~~~java
public String serialize(Object value, ObjectMapper mapper) throws Exception {
    mapper.setPropertyNamingStrategy(
        PropertyNamingStrategies.SNAKE_CASE
    );
    return mapper.writeValueAsString(value);
}
~~~

If one request changes the naming strategy on a shared mapper, another request may receive unintended configuration. Create a dedicated reader/writer or use a dedicated mapper for that contract.

## 5. Configuring Multiple Mappers in Spring Boot

In Spring Boot applications, ObjectMapper is normally configured by the framework for use with HTTP message converters. When multiple mappers exist, distinguish two tasks:

1. Registering multiple ObjectMapper beans so services or adapters can inject the right policy.
2. Properly configuring HTTP converters or codecs so requests are actually read/written with the intended mapper.

Merely declaring two ObjectMapper beans does not automatically make Spring MVC choose a mapper per endpoint.

### 5.1. Declaring Clearly Named Mapper Beans

Example:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;

@Configuration
public class JsonMapperConfiguration {

    @Bean("defaultJsonMapper")
    @Primary
    public ObjectMapper defaultJsonMapper() {
        return JsonMapper.builder()
            .addModule(new JavaTimeModule())
            .build();
    }

    @Bean("partnerJsonMapper")
    public ObjectMapper partnerJsonMapper(
        @Qualifier("defaultJsonMapper") ObjectMapper defaultMapper
    ) {
        ObjectMapper mapper = defaultMapper.copy();

        mapper.setPropertyNamingStrategy(
            PropertyNamingStrategies.SNAKE_CASE
        );
        mapper.configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            false
        );

        return mapper;
    }
}
~~~

The defaultJsonMapper bean is marked Primary as the default selection when a component injects ObjectMapper without specifying a qualifier. Components needing the partner policy must explicitly specify partnerJsonMapper.

Example injecting into an adapter:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class PartnerPayloadAdapter {

    private final ObjectMapper mapper;

    public PartnerPayloadAdapter(
        @Qualifier("partnerJsonMapper") ObjectMapper mapper
    ) {
        this.mapper = mapper;
    }

    public PartnerRequest parse(String json) throws Exception {
        return mapper.readValue(json, PartnerRequest.class);
    }
}
~~~

Qualifier makes the contract used by the adapter explicit. Missing qualifiers when multiple beans of the same type exist can cause Spring to fail with ambiguous bean errors or accidentally inject the Primary bean.

### 5.2. Binding a Dedicated Mapper to an HTTP Converter

Spring MVC uses HttpMessageConverter to convert request/response bodies. MappingJackson2HttpMessageConverter can be instantiated with a specific ObjectMapper.

A clean way to select a policy by media type is using a vendor media type:

~~~java
import java.util.List;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.MediaType;
import org.springframework.http.converter.HttpMessageConverter;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class PartnerJsonHttpConfiguration
        implements WebMvcConfigurer {

    private final ObjectMapper partnerJsonMapper;

    public PartnerJsonHttpConfiguration(
        @Qualifier("partnerJsonMapper") ObjectMapper partnerJsonMapper
    ) {
        this.partnerJsonMapper = partnerJsonMapper;
    }

    @Override
    public void extendMessageConverters(
        List<HttpMessageConverter<?>> converters
    ) {
        MappingJackson2HttpMessageConverter converter =
            new MappingJackson2HttpMessageConverter(partnerJsonMapper);

        converter.setSupportedMediaTypes(List.of(
            MediaType.valueOf("application/vnd.example.partner+json")
        ));

        converters.add(0, converter);
    }
}
~~~

The partner endpoint can declare:

~~~java
@PostMapping(
    path = "/partner/orders",
    consumes = "application/vnd.example.partner+json",
    produces = "application/vnd.example.partner+json"
)
public PartnerResponse receive(
    @RequestBody PartnerRequest request
) {
    return partnerService.process(request);
}
~~~

The prioritized converter supports only the partner's vendor media type. Requests/responses using that media type are handled by partnerJsonMapper; endpoints using application/json continue going through the converter matching the default policy.

Media types are part of the HTTP contract. If both converters accept application/json, converter ordering can influence which mapper gets selected. Do not register a converter accepting all JSON and expect Spring to guess which endpoint needs which policy.

### 5.3. When Media Type Is Identical Across Endpoints

Some systems cannot change the media type because external contracts mandate application/json. In those cases, consider:

- Using dedicated DTOs and @JsonView or @JsonFilter if the difference is limited to the set of emitted fields.
- Using custom converters/argument resolvers conditional on the endpoint.
- Routing parsing/serialization through an explicit adapter in the controller or integration layer.
- Separating service boundaries or sub-applications if the two policies effectively represent two distinct protocols.

Do not rely on global converter ordering to guess routes. If the same content type and DTO require two different formats, establish an explicit policy selection signal and test it.

## 6. Using Multiple Mappers for WebClient and Outbound Integrations

An application may call multiple partner systems. Each WebClient can be configured with its own codecs using the mapper corresponding to the target system's contract.

Example with Spring WebFlux:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.codec.json.Jackson2JsonDecoder;
import org.springframework.http.codec.json.Jackson2JsonEncoder;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class PartnerWebClientConfiguration {

    @Bean
    public WebClient partnerWebClient(
        @Qualifier("partnerJsonMapper") ObjectMapper partnerMapper
    ) {
        ExchangeStrategies strategies = ExchangeStrategies.builder()
            .codecs(codecs -> {
                codecs.defaultCodecs().jackson2JsonEncoder(
                    new Jackson2JsonEncoder(partnerMapper)
                );
                codecs.defaultCodecs().jackson2JsonDecoder(
                    new Jackson2JsonDecoder(partnerMapper)
                );
            })
            .build();

        return WebClient.builder()
            .baseUrl("https://partner.example")
            .exchangeStrategies(strategies)
            .build();
    }
}
~~~

This is an illustrative configuration; the base URL must come from application environment configuration. This WebClient uses the partner mapper for both encoding requests and decoding responses. Another WebClient can use the internal mapper or another provider's mapper.

Do not share one global WebClient across all partners if each partner has different naming strategies, date formats, or custom serializers. Naming beans by partner or contract makes injection and testing clear.

## 7. Choosing the Right Configuration Level

Not every difference needs a separate mapper. You can follow this decision tree:

~~~text
Do two JSON flows share the same contract and modules?
                  |
             +----+----+
             |         |
            Yes        No
             |         |
             v         v
     Only read/write   Create a separate mapper
     features differ?  per contract
             |
        +----+----+
        |         |
       Yes        No
        |         |
        v         v
   ObjectReader/  Consider separate
   ObjectWriter   mapper or DTOs
~~~

### 7.1. Only Output Formatting Differs

If only pretty printing, root type, or a write feature differs, use ObjectWriter.

~~~java
ObjectWriter auditWriter = mapper
    .writerFor(AuditEvent.class)
    .with(SerializationFeature.INDENT_OUTPUT);
~~~

### 7.2. Only Read Mode Differs

If only unknown-field acceptance differs, use ObjectReader.

~~~java
ObjectReader tolerantReader = mapper
    .readerFor(WebhookEvent.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
~~~

### 7.3. Different Naming Strategy or Modules

If one contract uses snake_case and another uses camelCase, or different serializers/deserializers are needed, separate mappers are usually clearer.

### 7.4. Different Sets of Exposed Fields

If the same object has different data views, prefer dedicated DTOs for critical APIs. @JsonView or @JsonFilter can suit some cases, but must have tests confirming which fields are emitted. Never use a separate mapper as a way to hide sensitive fields on an Entity not designed for responses.

## 8. Security and Trust Boundaries

Having multiple mappers does not automatically make an application safer. Each policy must reflect its trust boundary.

### 8.1. Do Not Use a Permissive Mapper for All Flows

A webhook may need to ignore unknown fields to stay compatible when a provider adds properties. That does not mean internal requests should also ignore unknown fields.

For example, if an internal API receives a misspelled field name from a client, strict mode helps catch the bug early. If the mapper ignores all unknown fields, the request may silently proceed with default values without anyone noticing.

Choose FAIL_ON_UNKNOWN_PROPERTIES per contract and test the unknown-field case.

### 8.2. Do Not Enable Broad Polymorphic Typing for External Inputs

Polymorphic deserialization is useful when a contract defines clear subtypes. However, never enable broad default typing for data arriving from untrusted HTTP, webhooks, file uploads, or message brokers.

If subtypes are needed, define an explicit allowlist via annotations or subtype configuration, validate permitted types, and test invalid payloads. A partner-specific mapper should have strict data-type boundaries.

### 8.3. Do Not Use Serializers to Mask Sensitive Data

Do not serialize an Entity containing passwordHash, accessToken, and internalNote expecting a global custom serializer to always strip the right fields. Use DTOs containing only fields permitted for exposure.

Mappers and views/filters can assist presentation, but safe data boundaries should start with the data type passed outward.

### 8.4. Do Not Share Custom Modules Holding Mutable State

Modules and serializers are often shared across mappers. Avoid keeping per-request mutable state inside serializers/deserializers. When per-operation context is needed, use SerializerProvider/DeserializationContext, ContextAttributes, or an explicit adapter rather than storing request data in fields of a shared serializer.

## 9. Testing Each JSON Policy

Every significant mapper or reader/writer should have tests proving its contract. Do not just test that JSON parses without throwing; verify fields, naming, nulls, dates/times, and behavior on unexpected input.

### 9.1. Testing a Dedicated Naming Strategy

~~~java
@Test
void partnerMapperUsesSnakeCase() throws Exception {
    ObjectMapper mapper = createPartnerMapper(createInternalMapper());

    PartnerRequest request = new PartnerRequest("CUS-10", "new");

    String json = mapper.writeValueAsString(request);

    assertTrue(json.contains("\"customer_id\""));
    assertFalse(json.contains("\"customerId\""));
}
~~~

This test confirms the partner policy actually emits snake_case. Merely testing that the mapper builds would miss cases where a converter ends up using a different mapper.

### 9.2. Testing Unknown Fields per Contract

~~~java
@Test
void webhookReaderAcceptsUnknownFields() throws Exception {
    ObjectReader reader = mapper
        .readerFor(WebhookEvent.class)
        .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    WebhookEvent event = reader.readValue("""
        {
          "eventId": "EVT-1",
          "newProviderField": "future-value"
        }
        """);

    assertEquals("EVT-1", event.eventId());
}
~~~

Meanwhile, tests for internal APIs can assert that unknown fields are rejected. The two tests explicitly capture two intentional policies.

### 9.3. Testing Converters or Client Integrations

With Spring MVC, use MockMvc to send requests with a specific Content-Type and inspect the returned JSON. With WebClient, use a mock HTTP server or stubbed ExchangeFunction to verify request and response bodies are converted accurately.

Integration tests catch a common mistake: the mapper bean is configured properly, yet the converter/codec still uses the default mapper.

### 9.4. Contract Version Compatibility Testing

If an API is already consumed by external clients, store representative sample JSON payloads for published contract versions. Whenever changing mappers, modules, or serializers, re-run tests to confirm no fields or formats changed unexpectedly.

## 10. Common Design Mistakes

| Mistake | Consequence | Suitable Organization |
|---|---|---|
| Mutating features on one ObjectMapper per request | Other requests can suffer unintended configuration | Use dedicated readers/writers or separate mappers |
| Creating a new mapper in every controller/service | Scattered settings, hard to standardize, initialization overhead | Register mappers as shared beans |
| Multiple ObjectMapper beans injected without Qualifier | Ambiguous dependency or wrong Primary selected | Name beans clearly and use Qualifier |
| Adding a converter supporting all application/json | Converter may intercept unintended requests | Use distinct media types or explicit selection conditions |
| Using a partner mapper to read internal data | Permissive policies or naming rules can mask errors | Separate mappers along boundaries |
| Using an Entity across multiple JSON contracts | Internal fields and ORM relationships leak | Use dedicated DTO/storage models |
| Using a custom serializer holding per-request state | Race conditions and cross-request data leaks | Keep serializers stateless, pass context per call |
| Creating too many mappers for minor differences | Configuration and tests become hard to maintain | Use ObjectReader/ObjectWriter when appropriate |

## 11. Process for Adding a New JSON Policy

When integrating a new system, follow this workflow:

1. **Define the contract:** gather sample payloads, media types, field names, date/time formats, and null/unknown-field rules.
2. **Create dedicated DTOs:** model the system's exact input/output data.
3. **Compare with existing policies:** determine whether an existing mapper with reader/writer suffices or a separate mapper is needed.
4. **Declare the mapper bean:** name it after the contract, configure modules and features once at startup.
5. **Bind to adapters:** use Qualifier, HTTP converters, or WebClient codecs appropriately.
6. **Write contract tests:** verify real JSON and invalid-payload behavior.
7. **Check the dependency graph:** ensure Jackson modules are compatible with no unintended version overrides.
8. **Track contract evolution:** when partners upgrade versions, update DTOs and tests for supported versions.

Do not add a new mapper before knowing how the contracts differ. Creating a mapper is the outcome of policy design, not the first step.

## 12. Comprehensive Example: Public API and Partner API Sharing JSON

Suppose an application has two endpoints:

- Public API uses camelCase and returns only PublicOrderResponse.
- Partner API uses snake_case, accepts unknown fields, and uses PartnerOrderRequest.

You can structure it as:

~~~text
src/main/java
└── integration
    ├── json
    │   ├── JsonMapperConfiguration.java
    │   ├── PartnerJsonHttpConfiguration.java
    │   └── PartnerWebClientConfiguration.java
    ├── publicapi
    │   ├── PublicOrderController.java
    │   └── PublicOrderResponse.java
    └── partner
        ├── PartnerOrderController.java
        ├── PartnerOrderRequest.java
        ├── PartnerOrderResponse.java
        └── PartnerPayloadAdapter.java
~~~

Mappers are created once:

~~~java
@Bean("publicApiMapper")
@Primary
ObjectMapper publicApiMapper() {
    return JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .build();
}

@Bean("partnerApiMapper")
ObjectMapper partnerApiMapper(
    @Qualifier("publicApiMapper") ObjectMapper publicMapper
) {
    ObjectMapper mapper = publicMapper.copy();
    mapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
    mapper.configure(
        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
        false
    );
    return mapper;
}
~~~

The public controller accepts and returns public DTOs. The partner controller is bound to a converter using the partner media type or uses an adapter to parse payloads with partnerApiMapper. Outbound adapters use dedicated WebClients with matching mappers.

When the partner changes formats, only the partner policy and tests need review. The public contract keeps its own mapper, DTOs, and tests, so changes do not spill over into other APIs.

## 13. Checklist Before Introducing a New Mapper

- [ ] Contract and JSON owner have been identified.
- [ ] Read and write directions have been distinguished.
- [ ] Determined whether differences can be handled via ObjectReader/ObjectWriter or require a separate mapper.
- [ ] DTOs carry no internal fields outside the contract.
- [ ] Mapper has a clear bean name and is injected with Qualifier.
- [ ] Module and dependency versions are compatible.
- [ ] Mapper completes configuration before concurrent use.
- [ ] HTTP converters or client codecs actually use the selected mapper.
- [ ] Broad polymorphic typing is not enabled for untrusted input.
- [ ] Tests cover naming, nulls, unknown fields, dates/times, and invalid payloads.
- [ ] Integration tests verify the correct converter/codec is selected.
- [ ] Tests protect JSON shapes of published contracts.

An application can maintain multiple JSON policy sets cleanly if each set is named, scoped to its contract, and tested independently. Use ObjectReader/ObjectWriter for minor variations within one policy; use a separate ObjectMapper when naming, modules, formats, or trust boundaries differ significantly. Spring MVC and WebClient must be explicitly wired to the intended mapper, because the mere existence of an ObjectMapper bean does not decide which converter handles a request.
