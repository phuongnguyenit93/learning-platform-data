# Serialization errors

## Objectives

In Spring MVC, controllers typically return a DTO, `EntityModel`, `CollectionModel`, or `PagedModel`. Before sending the response, an HTTP message converter uses Jackson to convert objects into JSON or HAL JSON. If the object graph contains a data type Jackson cannot handle, circular references, persistence proxies, or improper hypermedia configuration, writing the response can fail.

The error often surfaces as `HttpMessageNotWritableException` at the Spring MVC layer, though the root cause usually lies deeper in an exception from Jackson or the persistence provider. To fix it properly, read the root cause exception and identify the specific object/property causing the failure.

After this lesson, you will be able to:

- Identify serialization errors in Spring MVC's response-handling flow.
- Distinguish missing serializer errors, circular references, lazy proxies, and Jackson module errors.
- Avoid serializing JPA entities directly in HATEOAS representations.
- Configure Jackson and Spring HATEOAS properly.
- Handle date/time types, custom types, and internal properties that should not be exposed.
- Test JSON/HAL responses to catch errors before deployment.

## Where does serialization happen?

A controller does not necessarily construct JSON strings itself. When a controller returns an object, Spring MVC selects an `HttpMessageConverter` matching the response type and the media type requested by the client. For JSON, the converter typically uses a Jackson `ObjectMapper` to traverse properties and write them as JSON.

Simplified flow:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Controller]
    B --> C[Service and assembler]
    C --> D[DTO or RepresentationModel]
    D --> E[Spring HttpMessageConverter]
    E --> F[Jackson ObjectMapper]
    F --> G[JSON or HAL JSON]
    G --> H[HTTP response]
~~~

If Jackson cannot serialize a property, the failure happens while writing the response. Thus, the controller may have finished executing and the service may have returned data, yet the client still receives an HTTP error because the serialization step failed.

In Spring MVC, the outer exception can be `HttpMessageNotWritableException`. Inspect the nested root causes:

- `InvalidDefinitionException`: Jackson has no way to serialize the declared data type or structure.
- `JsonMappingException`: error while mapping a specific property or branch of the object graph.
- `StackOverflowError` or cycle-detection error: the object graph references itself circularly.
- `LazyInitializationException`: the serializer accesses a lazy JPA association after the persistence context has closed.

Do not read only the first line of the stack trace. Details such as class names, property paths, and nested causes usually pinpoint the exact field causing the error.

## Missing serializer errors

A common error looks like:

~~~text
InvalidDefinitionException:
No serializer found for class ... and no properties discovered
to create BeanSerializer
~~~

Jackson encountered an object but found no serializable properties. Common causes:

- The class has no public getters and is not a record with Jackson-recognized components.
- Fields are hidden under visibility configuration.
- The return type is an empty object or custom wrapper with no exposed properties.
- A library or special type requires a dedicated Jackson module.
- The application uses a manually created `ObjectMapper`, missing modules provided by Spring Boot or Spring HATEOAS.

Example class without getters:

~~~java
public class OrderResponse {

    private final String id;
    private final String status;

    public OrderResponse(String id, String status) {
        this.id = id;
        this.status = status;
    }
}
~~~

Jackson may not see properties under default visibility. Expose getters or use a record:

~~~java
public record OrderResponse(String id, String status) {
}
~~~

If property names or visibility need customization, use Jackson annotations such as `JsonProperty` or intentional visibility configuration. Do not change global visibility just to make one broken class serialize, as that can accidentally expose internal fields in other responses.

Do not apply a quick fix by disabling `SerializationFeature.FAIL_ON_EMPTY_BEANS` application-wide. That setting can turn an explicit error into empty JSON or objects with no useful data, making API contract bugs harder to detect. Fix the actual class or serializer instead.

## Infinite circular references in the object graph

Jackson traverses the object graph through serializable properties. JPA entities with bidirectional relationships frequently form cycles:

~~~text
Customer
  -> orders
      -> customer
          -> orders
              -> customer
                  ...
~~~

Example:

~~~java
class Customer {
    private List<Order> orders;
}

class Order {
    private Customer customer;
}
~~~

If both directions are serialized, Jackson can recurse infinitely and trigger a `StackOverflowError` or self-reference detection error.

### Prefer DTOs for responses

In HATEOAS APIs, convert entities into DTOs or representation models before serializing. DTOs only contain the data to be exposed and do not hold back-references to the entire persistence object graph:

~~~java
public record CustomerSummary(
        Long id,
        String name,
        int orderCount) {
}

public record OrderSummary(
        Long id,
        String status,
        String customerName) {
}
~~~

The assembler extracts needed data from the entity and builds the representation:

~~~java
EntityModel<OrderSummary> toModel(Order order) {
    OrderSummary response = new OrderSummary(
            order.getId(),
            order.getStatus().name(),
            order.getCustomer().getName());

    return EntityModel.of(response)
            .add(linkTo(methodOn(OrderController.class)
                    .findById(order.getId())).withSelfRel());
}
~~~

Clients navigate through hypermedia links rather than receiving the entire entity object graph. This is also how you control which fields are exposed.

### When bidirectional relationships must be serialized

Jackson provides annotations to manage references:

- `JsonManagedReference` marks the forward side that gets serialized.
- `JsonBackReference` marks the back side so it is omitted as a nested object.
- `JsonIdentityInfo` represents objects by identifier to handle repeated references.
- `JsonIgnore` excludes a property from JSON when the inverse relationship does not need to be exposed.

Example:

~~~java
class Customer {

    @JsonManagedReference
    private List<Order> orders;
}

class Order {

    @JsonBackReference
    private Customer customer;
}
~~~

These annotations are helpful in certain serialization models, but they tightly couple entities to JSON formats. For REST APIs with dedicated contracts and HATEOAS links, DTO/model responses are usually easier to control and evolve.

## LazyInitializationException when Jackson accesses an entity

A response can fail with:

~~~text
LazyInitializationException:
could not initialize proxy - no Session
~~~

This error usually happens when Jackson invokes a getter on a lazy relationship after the transaction or persistence context has closed. For example, a controller returns an entity directly, and the serializer calls `order.getLines()` to build JSON. Accessing the getter during serialization triggers lazy loading outside a session.

Do not treat enabling Open Session in View as a default fix. That approach can hide queries fired during serialization and cause responses to execute unpredictable SQL queries.

Fetch the required data in the service and map to DTOs while the persistence context is still active:

~~~java
@Transactional(readOnly = true)
public OrderDetailResponse getOrder(UUID id) {
    Order order = repository.findDetailById(id)
            .orElseThrow(OrderNotFoundException::new);

    return OrderDetailResponse.from(
            order,
            order.getLines().stream()
                    .map(OrderLineResponse::from)
                    .toList());
}
~~~

Repositories can use fetch joins, `EntityGraph`, or projections depending on the query. The goal is to load the data needed for the response intentionally, then serialize session-independent DTOs.

If using an assembler, perform mapping inside the service transaction or ensure required data is loaded before the transaction ends. Never let Jackson decide when to query the database.

## Errors with dates, times, and special types

Jackson requires appropriate modules to serialize certain data types. For example, the Java Time API has `LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `Instant`. Without the Java Time module, you may encounter `InvalidDefinitionException` stating that `java.time` types are not supported.

For Jackson 2, the corresponding dependency and module are `jackson-datatype-jsr310` and `JavaTimeModule`:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.datatype</groupId>
    <artifactId>jackson-datatype-jsr310</artifactId>
</dependency>
~~~

In a Spring Boot application, dependencies and Jackson auto-configuration normally register the appropriate module. If creating an `ObjectMapper` manually, make sure it registers `JavaTimeModule` or is built from Spring-managed Jackson configuration.

Specific properties can be formatted with `JsonFormat`:

~~~java
public record OrderResponse(
        UUID id,
        @JsonFormat(pattern = "yyyy-MM-dd")
        LocalDate expectedDeliveryDate) {
}
~~~

Only use `JsonFormat` when the contract requires a specific format. For timestamps with time zones, choose types like `OffsetDateTime` or `Instant` matching the data's semantics; do not turn timestamps into arbitrary strings merely to avoid serializer errors.

Other library types such as monetary values, geometry, or custom value objects may also need dedicated modules or serializers. Verify dependencies, registered modules, and the JSON format expected by clients.

## Configuring Jackson and Spring HATEOAS

Spring HATEOAS uses its own Jackson modules and configuration to serialize `Link`, `RepresentationModel`, HAL links, and embedded resources. If the application uses Spring Boot with the HATEOAS starter, prefer the framework's auto-configuration.

For manually configured Spring MVC applications, enable hypermedia support:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
~~~

When this configuration is enabled, Spring HATEOAS registers the components needed for HAL serialization. In Spring Boot, the HATEOAS starter typically auto-configures hypermedia support; inspect existing configuration before adding a second `ObjectMapper` or hypermedia configuration.

A common mistake is instantiating `ObjectMapper` via `new ObjectMapper()` and using it to serialize responses. A standalone mapper may lack `JavaTimeModule`, HATEOAS modules, naming strategies, custom serializers, or settings managed by Spring Boot.

Example of what not to do manually in a controller:

~~~java
// Avoid doing this in a controller.
String json = new ObjectMapper().writeValueAsString(model);
return ResponseEntity.ok(json);
~~~

Return the representation object and let Spring MVC select the message converter:

~~~java
@GetMapping(
        value = "/api/orders/{id}",
        produces = "application/hal+json")
EntityModel<OrderResponse> findById(@PathVariable UUID id) {
    return assembler.toModel(orderService.findById(id));
}
~~~

If Jackson needs customization, prefer configuration mechanisms provided by Spring Boot/Spring Framework such as builder customizers, module beans, or serializer beans. Avoid completely replacing the framework-configured `ObjectMapper` unless you intentionally re-register every required module and component.

## Checking content negotiation and HAL media type

A response with links that omits `_links` may result from the client requesting an unsuitable media type or the endpoint returning plain JSON.

HAL JSON uses the `application/hal+json` media type. In tests, request the media type with `MediaTypes.HAL_JSON`:

~~~java
mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists());
~~~

If the endpoint declares `produces`, ensure that media type is compatible with the client's `Accept` header. If the application supports both `application/json` and `application/hal+json`, test each representation to verify the right converter and serializer are selected.

Do not verify HAL by invoking a fresh `ObjectMapper` in a simple unit test and concluding the HTTP configuration is correct. Testing through MockMvc or `WebTestClient` verifies content negotiation, message converters, and hypermedia serialization together.

## Properties that should not be exposed and custom serializers

Some errors or unintended output happen because responses contain properties that should not be serialized:

- Passwords, tokens, or internal data fields.
- Proxies, sessions, or library objects outside the API contract.
- Large entity associations or circular references.
- Custom types lacking an appropriate serializer.

Use DTOs to define the exact response shape. For properties to exclude from JSON, use `JsonIgnore` or `JsonProperty(access = JsonProperty.Access.WRITE_ONLY/READ_ONLY)` depending on the goal. Do not use annotations merely to mask a lazy loading bug if the root cause is that the response is serializing an inappropriate entity.

When a custom type is genuinely needed, write a `JsonSerializer` and register it via a Jackson module or Spring configuration mechanism:

~~~java
public class MoneySerializer extends JsonSerializer<Money> {

    @Override
    public void serialize(
            Money value,
            JsonGenerator generator,
            SerializerProvider serializers) throws IOException {

        generator.writeStartObject();
        generator.writeStringField("currency", value.currencyCode());
        generator.writeNumberField("amount", value.amount());
        generator.writeEndObject();
    }
}
~~~

The serializer should have a stable format and be tested independently. Only create a custom serializer when DTOs or built-in serializers cannot satisfy the JSON contract being exposed.

## Workflow for diagnosing serialization errors

1. Identify which response, media type, and property failed.
2. Read the root cause exception and property path in `JsonMappingException`/`InvalidDefinitionException`.
3. If no serializer is found, check getters, record components, visibility, and modules for special types.
4. If there is a cycle, inspect bidirectional relationships and convert entities to DTOs or configure appropriate identity/reference annotations.
5. If encountering `LazyInitializationException`, load data inside the service transaction and map to DTOs before returning the response.
6. If HAL links or embedded resources disappear, inspect the Spring-managed `ObjectMapper`, hypermedia support, and `Accept` header.
7. Write HTTP tests verifying status, content type, data, links, and embedded resources.

## Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| No serializer found for class | No Jackson-visible properties or missing serializer/module. | Add getters/record components, `JsonProperty`, or the appropriate module. |
| Infinite recursion / StackOverflowError | Bidirectional relationships or cyclic object graph. | Return DTOs; consider `JsonManagedReference`/`JsonBackReference` or `JsonIdentityInfo` if appropriate. |
| LazyInitializationException | Jackson accesses a lazy relation after session close. | Fetch needed data in the service and map to DTOs. |
| Java time type not supported | Missing `JavaTimeModule` or custom mapper missing the module. | Add `jackson-datatype-jsr310` and use a properly configured mapper. |
| `_links` or `_embedded` missing | Wrong media type, missing HATEOAS module, or standalone `ObjectMapper`. | Enable hypermedia support and verify `Accept`/content type. |
| Sensitive properties appear in JSON | Response serializes an entity or object with too many fields. | Create a DTO and use `JsonIgnore`/`JsonProperty` deliberately. |
| Custom type serializes in wrong format | Jackson lacks a matching serializer or serializer breaks the contract. | Write and register a `JsonSerializer`, then test JSON output. |

## Testing response serialization

An integration test should verify both data and hypermedia:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$.id").value(orderId.toString()))
        .andExpect(jsonPath("$.expectedDeliveryDate").exists())
        .andExpect(jsonPath("$._links.self.href").exists());
~~~

For collections, verify `_embedded` and collection links. For responses with dates/times, verify formatting against the contract. For entities with bidirectional relationships, verify responses do not contain cyclic object graphs or unexposed persistence fields.

When testing a custom serializer, you can inspect the JSON produced by the `ObjectMapper` from the Spring application context. Use the exact mapper configured in the application; do not instantiate a new mapper solely for tests, because doing so can miss production configuration bugs.

## Conclusion

Most serialization errors in HATEOAS APIs stem from the returned object graph, unconfigured Jackson modules, or mismatched media types. Keep response models separate from persistence entities, load needed data before serializing, use the Spring-managed `ObjectMapper`, and test through HTTP converters. Once you identify the exact root cause exception and offending property, fixing serialization becomes targeted and yields a more stable JSON/HAL contract.

## References

- Spring Framework Reference Documentation, HTTP message conversion: https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- Spring HATEOAS Reference Documentation: https://docs.spring.io/spring-hateoas/docs/current/reference/html/
- Jackson Databind documentation: https://github.com/FasterXML/jackson-databind
- Jackson Java 8 date/time module: https://github.com/FasterXML/jackson-modules-java8
