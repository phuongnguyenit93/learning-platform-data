# Preventing Shared DTOs from Masking Wire Format Changes

## 1. Identical Java DTOs do not mean identical JSON over the wire

In multi-project Java/Spring systems, teams often create a shared library such as `api-models.jar` to share DTOs between provider and consumer. This looks convenient: the provider returns `ProductDto`, the consumer receives the exact same `ProductDto`; the IDE checks types, the compiler catches missing fields, and both projects build cleanly together.

Yet communication between two applications does not happen via in-memory Java objects. It happens over HTTP, a message broker, or another protocol, with data serialized into JSON, XML, Avro, or another concrete format. **Shared DTOs align Java types only at compile time; they do not prove that actual bytes/JSON on the wire are compatible across application versions.**

A change can be masked when both provider and consumer upgrade the DTO library version simultaneously, while production still runs an older consumer that has not upgraded. Conversely, two projects can use the exact same DTO class yet configure Jackson differently, causing one side to emit renamed fields, drop `null` fields, serialize enums to different strings, or format timestamps differently.

Within the **contract testing in Java/Spring** module, this lesson belongs to the **Multi-Project Integration** chapter. We use three components:

- `product-provider`: Spring Boot application providing a product API.
- `checkout-consumer`: Spring Boot application calling that API to create orders.
- `api-models`: Java library containing the shared DTO that both projects depend on.

The objective is to understand the boundary between Java types and wire contracts, recognize hidden coupling caused by shared DTOs, test actual JSON wire formats using Pact/Spring Cloud Contract, and design versioning so changes in one project do not silently break another.

After this lesson, you will be able to:

1. Explain why successful compilation does not prove JSON compatibility over the network.
2. Identify wire changes caused by Jackson, annotations, modules, and Spring configuration.
3. Verify wire formats independently of shared DTO classes.
4. Design contract tests at HTTP/message boundaries across projects.
5. Version DTO libraries and consumers/providers without creating deployment coupling.
6. Choose when to share domain models versus maintaining separate API models per application.

## 2. One DTO, many ways to serialize

Suppose `api-models` defines:

```java
public record ProductDto(
        String id,
        String name,
        BigDecimal unitPrice,
        Instant updatedAt
) {}
```

The provider uses this DTO as its response:

```java
@RestController
@RequestMapping("/products")
class ProductController {
    @GetMapping("/{id}")
    ProductDto find(@PathVariable String id) {
        return productService.findProduct(id);
    }
}
```

The consumer also depends on the same artifact and deserializes the response into the same class:

```java
ProductDto product = restClient.get()
        .uri("/products/{id}", id)
        .retrieve()
        .body(ProductDto.class);
```

At the Java level, both projects know `unitPrice` is a `BigDecimal` and `updatedAt` is an `Instant`. Yet the wire format also depends on:

- Jackson version and registered modules.
- Whether `ObjectMapper` is auto-configured by Spring Boot or manually instantiated.
- Naming strategies, inclusion rules, and visibility.
- Annotations on the DTO, mix-ins, and custom serializers/deserializers.
- The Java Time module and how timestamps are written.
- Enum, number, locale, and timezone settings.
- Which `HttpMessageConverter` the endpoint actually uses.

For example, the provider might emit:

```json
{
  "id": "sku-42",
  "name": "Keyboard",
  "unitPrice": 49.90,
  "updatedAt": "2026-12-12T10:15:30Z"
}
```

After a configuration change, the provider might emit:

```json
{
  "id": "sku-42",
  "name": "Keyboard",
  "unit_price": 49.90,
  "updated_at": 1797070530.000000000
}
```

The Java class has not changed at all, yet field names and temporal representation have shifted. If a consumer still expects `unitPrice` and an ISO-8601 string timestamp, integration can fail or silently misread data.

**The wire contract is what actually travels across the protocol. A DTO is merely one code-level representation.**

## 3. Compile-time coupling hides older consumer versions

Suppose both projects use `api-models:2.0.0`:

```text
product-provider
  -> api-models:2.0.0
  -> Jackson config A

checkout-consumer
  -> api-models:2.0.0
  -> Jackson config B
```

In development, both projects might upgrade together. Yet production could be running:

| Application | Deployed version | DTO library | Wire configuration |
|---|---|---|---|
| `product-provider` | `provider-205` | `api-models:2.0.0` | Jackson config A |
| `checkout-consumer` | `checkout-108` | `api-models:1.8.0` | Older Jackson config |
| `checkout-mobile` | `mobile-42` | No Java JAR; own model | Mobile JSON decoder |

If the provider alters JSON based on a new annotation in `api-models:2.0.0`, new consumer builds may read it fine, while `checkout-108` and older mobile apps fail to parse the response.

A shared DTO tricks teams into assuming all consumers upgrade simultaneously. In reality, every consumer is an independent application with its own build, release, and rollout schedule. Mobile apps can remain in use months after a backend release.

### Three kinds of coupling to distinguish

| Coupling type | Manifestation | Risk |
|---|---|---|
| Source/API coupling | Consumer compiles directly against classes in a shared JAR | Class changes break consumer builds or force dependency bumps |
| Serialization coupling | Both sides share assumptions about annotations, modules, and mappers | JSON changes even when method signatures stay identical |
| Release coupling | Projects must upgrade together to stay compatible | Hard to deploy independently, complex rollbacks, larger blast radius |

Contract testing aims to surface release coupling at communication boundaries. Consumers must test the data they actually receive, and providers must prove the data they actually emit.

## 4. DTO changes that commonly alter wire format

### 4.1. Renaming fields via naming strategy

The DTO has field `unitPrice`. The provider configures `PropertyNamingStrategies.SNAKE_CASE`, turning JSON into `unit_price`. A consumer using a matching mapper may still parse it if it also uses snake case; an older consumer expecting camel case fails to read it.

The hazard is that compilation stays green because Java field names never changed.

### 4.2. Adding annotations or mix-ins

`@JsonProperty("price")` renames a JSON property. `@JsonIgnore` drops a field from responses. A mix-in configured in one project can alter serialization without touching the shared DTO.

### 4.3. Changing null/default inclusion

The provider switches from `Include.ALWAYS` to `Include.NON_NULL`. Previously `"description": null` was sent; now it vanishes completely. Consumers may distinguish `null` from missing to apply different defaults.

### 4.4. Changing enum serialization

Enum:

```java
public enum ProductStatus {
    IN_STOCK,
    BACKORDER,
    DISCONTINUED
}
```

Jackson by default serializes enums by name, yet `WRITE_ENUMS_USING_TO_STRING`, `@JsonValue`, or a custom serializer can emit different labels. Consumers using strict Java enums may reject new values.

### 4.5. Changing date/time types

`Instant`, `OffsetDateTime`, and `LocalDateTime` represent different temporal semantics. On the same DTO class, Java Time module configuration, timestamp flags, or custom serializers can shift JSON from offset strings to epoch numbers or timezone-less strings.

### 4.6. Changing numbers and precision

`BigDecimal` can be emitted as a JSON number or string depending on configuration. Scale, trailing zeros, and rounding can also affect consumers. If prices serialize as strings when a consumer expects numbers, DTO mapping can fail.

### 4.7. Changing constructors, records, or property visibility

Replacing a mutable class with a `record`, changing getters, field visibility, or creator annotations can affect deserialization. A shared JAR may compile in both projects while a consumer runtime on a different Jackson module/version fails to instantiate the DTO.

| Code/config change | Can wire format change? | Can compile stay green? |
|---|---|---|
| Snake case naming strategy | Yes, JSON keys change | Yes |
| `@JsonIgnore` or mix-in | Yes, fields disappear | Yes |
| `NON_NULL` inclusion | Yes, null fields disappear | Yes |
| Custom enum serializer | Yes, enum values change | Yes |
| Java Time module/config | Yes, timestamps change | Yes |
| Jackson version/config | Yes, defaults or module behavior change | Yes |
| Changing DTO field type | Usually yes | Can fail compile if sources upgrade together; older consumers may still fail at runtime |

## 5. Verifying the real wire format at the provider boundary

A unit test calling `objectMapper.writeValueAsString(dto)` helps, provided you are certain that mapper is the exact one used by Spring's HTTP endpoint. If the controller routes through a different `MappingJackson2HttpMessageConverter`, testing a standalone mapper may not reflect real responses.

### Testing serialization with the Spring-configured ObjectMapper

```java
@SpringBootTest
class ProductJsonContractTest {
    @Autowired
    ObjectMapper objectMapper;

    @Test
    void serializesProductWithExpectedWireNames() throws Exception {
        ProductDto dto = new ProductDto(
                "sku-42",
                "Keyboard",
                new BigDecimal("49.90"),
                Instant.parse("2026-12-12T10:15:30Z")
        );

        JsonNode json = objectMapper.readTree(
                objectMapper.writeValueAsString(dto));

        assertTrue(json.has("unitPrice"));
        assertFalse(json.has("unit_price"));
        assertEquals("sku-42", json.path("id").asText());
    }
}
```

This test checks the mapper injected into the Spring context. It still does not prove the entire HTTP response because endpoints may also apply controller advice, response wrappers, converters, or headers. For contract testing, send requests across the HTTP boundary or through `MockMvc`/`WebTestClient` configured with the full application.

### Testing HTTP responses through Spring

Example with `MockMvc`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProductEndpointWireTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsProductUsingPublishedJsonNames() throws Exception {
        mockMvc.perform(get("/products/sku-42")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value("sku-42"))
            .andExpect(jsonPath("$.unitPrice").value(49.90))
            .andExpect(jsonPath("$.unit_price").doesNotExist());
    }
}
```

This illustrates endpoint response testing; set up matching fixtures/provider states and project imports accordingly. With Pact provider verification running over a random-port HTTP server, tests verify the exact same boundary using requests derived from Pacts.

## 6. Consumers must test responses independently of shared DTOs

If a consumer only deserializes JSON into the same DTO class used by the provider, tests can accidentally reuse the same faulty assumption. For instance, both projects upgrade `api-models` together and test with directly constructed Java objects, performing no JSON serialization at all.

To verify the wire format, consumer tests should receive JSON via a real HTTP client:

```java
ProductDto product = restClient.get()
        .uri("/products/{id}", id)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(ProductDto.class);

assertEquals("sku-42", product.id());
assertEquals(new BigDecimal("49.90"), product.unitPrice());
```

In a Pact consumer test, the mock server returns JSON responses matching the interaction; the production client executes the request and the consumer's Jackson configuration deserializes it. Even if provider and consumer have different Jackson setups, Pact checks the HTTP boundary rather than comparing in-memory Java objects.

### Why not just mock the DTO?

The following test does not verify the wire contract:

```java
when(productService.findProduct("sku-42"))
        .thenReturn(new ProductDto(
                "sku-42",
                "Keyboard",
                new BigDecimal("49.90"),
                Instant.now()
        ));

ProductDto result = controller.find("sku-42");
```

It only confirms the controller returns a Java object. If Jackson renames `unitPrice` to `unit_price`, the test still passes. Serialization/HTTP response tests or contract verification are required to observe the real representation.

## 7. Pact: protecting wire format across projects

Pact describes the interactions a consumer truly needs. For example, a consumer requires:

```java
@Pact(consumer = "checkout-consumer")
RequestResponsePact productDetails(PactDslWithProvider pact) {
    return pact
            .given("product sku-42 exists")
            .uponReceiving("a request for product details")
            .path("/products/sku-42")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("id", "sku-42")
                    .stringType("name")
                    .decimalType("unitPrice", 49.90))
            .toPact();
}
```

Consumer tests must invoke the production HTTP client against the Pact mock server and assert against actual DTOs/logic. The Pact file captures request/response interactions independently of whether provider and consumer share a JAR.

Provider verification fetches Pacts from the Broker and fires requests against the real Spring application. If the provider alters its naming strategy so responses emit `unit_price` instead of `unitPrice`, Pact matchers catch the mismatch.

### Do not let matchers hide changes

If a consumer depends on the exact key `unitPrice`, the contract must constrain that key. Never use overly loose matchers just to accept any JSON object. Conversely, if a consumer needs only a numeric field without depending on a fixed sample value, matchers should be flexible on value while still validating key and type.

Pact protects only the interactions it describes. If no Pact requires `updatedAt`, a provider changing timestamp format may go undetected. Add interactions/contracts for fields whenever consumers actually rely on them.

### Versioning and deployment

Consumer versions and provider versions must be immutable identifiers. The Broker stores Pact contents, verification results, and deployment/release metadata. Providers must verify Pacts for deployed/released consumer versions—not just the newest consumer build in a workspace sharing a DTO.

Before deployment, `can-i-deploy` asks whether a candidate version is compatible with relevant versions in the target environment. Results are trustworthy only when Pacts, verifications, and deployment metadata are accurately published.

## 8. Spring Cloud Contract: contracts and stubs independent of shared Java objects

With Spring Cloud Contract, providers define interactions via a DSL and generate provider tests and stub mappings. Contracts describe JSON sent over HTTP; consumers use stub artifacts to test HTTP clients.

Groovy DSL example:

```groovy
Contract.make {
    name "product_details"
    request {
        method GET()
        urlPath("/products/sku-42")
        headers {
            accept(applicationJson())
        }
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "sku-42",
            name: "Keyboard",
            unitPrice: 49.90
        )
    }
}
```

Contracts hold the wire representation. Generated provider tests send requests to the Spring app and compare actual responses; stub mappings return responses per contract for consumer tests. Both sides traverse HTTP/JSON, catching discrepancies introduced by Jackson and converters.

If a shared DTO JAR changes an annotation while the contract remains unchanged, provider-generated tests reveal whether the implementation still matches its committed response. Consumer stub tests continue checking the client against the published contract response.

Never treat stub tests as proof that the real provider implementation works. Generated provider tests must run against the real application before publishing stub artifacts.

## 9. Shared DTOs: when helpful and when risky?

Not every shared DTO library is wrong. They are useful with clear conventions and proper versioning. Risk emerges when teams treat shared Java classes as the sole source of the API contract and ignore what crosses the wire.

### Safe to share when

- Projects belong to the same release train and upgrade in coordination.
- DTOs are stable schema value objects with minimal runtime-dependent annotations.
- Artifact versioning is clear, immutable, and governed by a compatibility policy.
- Contract tests verify the wire format independently of compile-time types.
- Consumers still test against real/stub JSON responses rather than instantiating DTO objects directly.

### Consider separate models when

- Provider and consumer release independently on different schedules.
- Mobile or external consumers have long lifetimes.
- Two projects need different representations of the same concept.
- Jackson settings differ, or annotations for one app impact another.
- A shared JAR pulls in heavy dependency graphs, causes Jackson/Spring conflicts, or forces unnecessary upgrades.

A generally safer design gives the provider its own internal response model and the consumer its own request/response model, protecting the wire contract with Pact, OpenAPI, or Spring Cloud Contract. You can share specifications/schemas or versioned generated clients without sharing the exact same runtime classes.

| Option | Advantage | Risk / cost |
|---|---|---|
| Single shared DTO JAR | Less class duplication, easy refactoring for synchronized releases | Compile/runtime/release coupling; annotations and Jackson can affect multiple projects |
| Separate DTOs, shared contract | Each app controls mapping; contracts describe wire format | Requires mapping code and keeping contracts aligned |
| Generated client from OpenAPI | Reduces boilerplate HTTP DTOs/clients | Generated models still require versioning; specs can drift from implementation |
| Schema registry / message schema | Manages schema versions and compatibility for events/data | Does not automatically verify all business behaviors or HTTP interactions |

## 10. Auditing Jackson configuration across multiple projects

When provider and consumer share DTOs, inspect these settings in their actual configurations:

| Setting | Wire format impact | Question to check |
|---|---|---|
| `PropertyNamingStrategy` | JSON key names | Camel case or snake case? |
| `JsonInclude` | Whether null/empty fields are emitted | Does missing vs. `null` matter? |
| `JavaTimeModule` | Date/time representation | ISO strings or numeric timestamps? Timezone included? |
| `WRITE_DATES_AS_TIMESTAMPS` | Numeric/array/string timestamps | Does the consumer parser accept it? |
| `WRITE_ENUMS_USING_TO_STRING` | Enum values | Enum name or business label? |
| `@JsonProperty` / mix-ins | Property names and mappings | Differ across services? |
| `FAIL_ON_UNKNOWN_PROPERTIES` | Deserializing new fields | Will older consumers reject unknown keys? |
| Custom serializer/deserializer | Values on the wire | Registered in every application context? |
| Number formatting | Number/string, precision | Does `BigDecimal` keep expected scale/precision? |

Do not assume Spring Boot defaults match across two projects. One project may declare a custom `ObjectMapper` and inadvertently drop modules or features normally registered by auto-configuration. Test the mapper injected into each application context as well as real HTTP endpoints and clients.

### Where should configuration live?

The provider should own serialization rules for its responses. The consumer owns deserialization rules for the requests and responses it uses. Shared DTOs should never force one side to adopt the other side's Jackson configuration wholesale.

If a field needs a fixed wire name, annotations such as `@JsonProperty("unitPrice")` can help, yet must still be verified across the HTTP boundary. Annotations do not stop a custom serializer, mix-in, or different converter from altering output.

## 11. Multi-project integration in CI/CD

A suitable workflow may include:

1. Build `api-models` if projects still share a DTO library; publish an immutable version.
2. Build the provider and run serialization/HTTP wire tests.
3. Run Pact provider verification or Spring Cloud Contract generated tests.
4. Publish verification results and versioned artifacts/stubs/specs.
5. Build consumers with explicitly pinned DTO/client versions.
6. Run consumer Pact tests with the real HTTP client or SCC stubs.
7. Check consumer versions currently deployed or released.
8. Invoke `can-i-deploy` before deploying the exact artifact.
9. Record the deployment after rollout succeeds.

```mermaid
flowchart TD
    A[Change DTO / Jackson config] --> B[Provider wire-format tests]
    B --> C[Provider contract verification]
    C --> D[Publish versioned evidence]
    E[Consumer build with pinned dependency] --> F[Consumer HTTP/Pact tests]
    F --> D
    D --> G[Pact Broker]
    G --> H[can-i-deploy for target environment]
    H --> I{Compatible?}
    I -->|Yes| J[Deploy exact artifact]
    I -->|No / Unknown| K[Block and investigate]
    J --> L[Record deployment]
```

When a shared DTO artifact changes, you do not have to force every project to upgrade in the same commit. Still, the provider must never emit a new wire format before active consumers can read it or a compatible migration plan is in place.

### Pin versions and avoid dynamic dependencies

Never use dynamic versions such as `latest` or `+` in release builds requiring exact reproducibility. Consumer builds should pin verified versions of `api-models` or generated clients. Provider artifacts, consumer artifacts, Pact versions, and stub artifacts must map to exact commits/builds.

If CI dynamically re-resolves a shared JAR at build time, two builds from identical sources can pull different bytes. This makes contract test outcomes hard to trace and can cause deployments to differ from verified artifacts.

## 12. Changing DTOs safely via Expand–Migrate–Contract

When wire formats must change, follow the three-phase process:

### Expand

- Provider adds the new field/representation while retaining the old field.
- Provider wire tests confirm both fields appear properly.
- Both old and new Pact/SCC contracts are verified by the provider.
- New consumers can begin reading the new field without forcing older consumers to upgrade immediately.

### Migrate

- Consumers gradually switch to the new field.
- Each consumer version tests against HTTP responses/stubs matching its contract.
- The Broker tracks deployed and released consumer versions.
- Monitor mapping errors and usage of the old field.
- Provider retains the legacy representation as long as dependent consumers remain.

### Contract

- Confirm no supported consumer version still uses the legacy field.
- Update selectors, retirement policies, and API documentation.
- Remove the old field and drop the old contract from required checks once retirement is confirmed.
- Run provider verification against remaining active contracts and gate before deployment.

Never use "every project compiles against the new shared DTO" as the sole condition to contract. Consumers may not yet be deployed, mobile apps may not have updated, and external clients may not live in the Java workspace.

## 13. Common pitfalls and how to investigate

| Symptom | Possible cause | How to check |
|---|---|---|
| Provider and consumer share DTO yet JSON keys differ | Different Jackson naming strategy or mix-in | Capture actual HTTP response; compare keys and mapper config |
| Compilation green yet consumer fails mapping at runtime | Different Jackson/module/constructor versions | Test deserialization with `ObjectMapper` in consumer context |
| Controller test green yet HTTP response wrong | Test inspects only Java objects | Call endpoint via `MockMvc`/`WebTestClient` or Pact |
| New consumer works, old consumer fails | Shared JAR upgraded alongside provider; old consumers overlooked | Verify Pacts for deployed/released consumer versions |
| Null fields disappear after Spring Boot upgrade | `JsonInclude` or auto-configuration changed | Test missing/`null` semantics and real responses |
| Timestamps shifted in time | Module, timezone, or format changed | Inspect raw JSON, offsets, and `Instant` parsing |
| New enum breaks older consumer | Deserializer rejects unknown values | Add unknown-enum tests and compatibility plans |
| Stub test green yet provider response differs | Stub not generated from current contract or provider tests skipped | Run generated provider tests/verification |
| Consumer uses wrong shared JAR | Dynamic dependency or build cache | Inspect resolved dependencies and artifact digest |
| Only one project's test fails after annotation edit | Annotations affect serialization vs. deserialization differently | Test each application context; never assume identical mappers |

When investigating, collect sanitized request/response JSON, provider/consumer versions, shared JAR version, Jackson version, and mapper configuration. Compare **wire payloads** first before inspecting Java classes. Never diff only DTO sources and conclude the wire format did not change.

## 14. Hands-on lab with three projects

Create or use three modules:

- `api-models` containing `ProductDto`.
- `product-provider` using the DTO to return responses.
- `checkout-consumer` using the DTO to receive responses.

Steps:

1. Publish `api-models:1.0.0` and pin that version in both provider and consumer.
2. Create endpoint `GET /products/sku-42` and inspect raw JSON over HTTP.
3. Write a consumer Pact test calling the production client against the Pact mock server.
4. Write provider verification against the published Pact; confirm the provider emits exact keys/types.
5. Change the provider's Jackson naming strategy to snake case while leaving the Java DTO untouched; observe compilation stays green while wire tests and verification catch the mismatch.
6. Add `JsonInclude(NON_NULL)` or change the Java Time module; observe differences between `null`/missing and timestamps.
7. Upgrade the shared JAR in the provider while keeping the older consumer version in the matrix; demonstrate why testing a synchronized workspace does not represent production.
8. Restore a compatible wire contract or perform Expand–Migrate–Contract with a new field.
9. Run consumer tests with a real HTTP client and provider verification on a real application context.
10. Record versions of the shared JAR, provider, consumer, and Pact so any specific response can be traced.

### Result tracking table

| Change | Provider/consumer compile | Provider wire test | Consumer mapping test | Pact/provider verification |
|---|---|---|---|---|
| DTO unchanged, naming strategy changed | May PASS | Record PASS/FAIL | Record PASS/FAIL | Record PASS/FAIL |
| Optional field added to DTO | May PASS | Check JSON contains field | Check older reader | Verify old/new contracts |
| Jackson timestamp format changed | May PASS | Check raw JSON | Parse with consumer mapper | Verify matcher/format |
| Consumer on older shared JAR | May PASS | Provider emits new output | Check older DTO | Verify Pact of older consumer version |

Never record `PASS` solely because both projects compiled cleanly. Wire test, mapping test, and contract verification columns must reflect checks actually executed against the right versions.

## 15. Completion criteria

You have mastered this topic when you can explain:

- Shared DTOs are not wire contracts; HTTP JSON is the representation two applications actually exchange.
- Jackson, Spring message converters, annotations, modules, and mapper configuration can alter JSON without changing Java classes.
- Consumers and providers release independently, so a shared JAR does not prove all consumers upgraded.
- Pact and Spring Cloud Contract test interactions at the network boundary, whereas compile-time checks validate only code dependencies.
- Wire tests must exercise each application's real mapper and HTTP boundary.
- Versioning artifacts, Pacts/stubs, and deployment records uncovers mismatches across projects.
- Expand–Migrate–Contract enables format evolution while continuing to support older consumers during transition.

**Core takeaway:** verify what actually travels over the wire. Shared DTOs can cut boilerplate, yet never replace independent contracts, wire-format tests, and per-application version management. When providers verify real responses, consumers test with real HTTP clients, and CI/CD tracks deployed consumer versions, DTO or Jackson changes will no longer be mistaken for safe simply because the compiler stayed quiet.
