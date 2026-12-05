# Verifying JSON output

When using Spring HATEOAS, verifying JSON output is not just about asserting DTO data fields. Responses can also contain `_links`, `_embedded`, collection relations, affordance metadata, and Jackson-formatted values. An API can return HTTP `200 OK` and still break the client contract if a relation is renamed, a link is serialized in the wrong structure, dates change format, or an important field disappears.

A reliable way to verify output is to call the endpoint via `MockMvc` or `WebTestClient`, request the proper media type, and assert against the actual response. With HAL, verify `Content-Type`, data, `_links`, `_embedded`, and serialization configuration cases that affect the JSON structure. You can use the `JsonMapper` or `ObjectMapper` configured by Spring Boot to test serialization directly, but HTTP tests remain necessary because they cover content negotiation and HTTP message converters.

## JSON output is part of the API contract

Suppose an endpoint returns an order as HAL. Clients depend on both data and hypermedia:

```json
{
  "id": "ORD-2048",
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": { "href": "http://localhost:8080/api/orders/ORD-2048" },
    "customer": { "href": "http://localhost:8080/api/customers/C-100" }
  }
}
```

When verifying output, confirm the names and types of data fields; enum, monetary, date/time, and nullable values; media type; relations and `href` values; collection names in `_embedded`; single/multi-link shapes; and affordance templates if the endpoint exposes them.

Treat these elements as the contract consumed by clients. If a field or relation is renamed, evaluate the impact just as you would when renaming an endpoint or changing an HTTP status.

## Verifying responses via MockMvc

`MockMvc` dispatches requests through Spring MVC inside the test context. As a result, tests cover the controller, assembler, processor, content negotiation, Jackson module, and HTTP message converter together.

Example endpoint reading an order and returning `EntityModel<OrderResponse>`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderResponse> one(@PathVariable UUID id) {
        return assembler.toModel(service.findRequired(id));
    }
}
```

Test asserting status, media type, data, and links:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderJsonOutputTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsOrderAsHalJson() throws Exception {
        UUID orderId = UUID.fromString("c4126a60-0d15-4df3-9d9d-5bb9b88a2a10");

        mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(orderId.toString()))
            .andExpect(jsonPath("$.status").value("PENDING"))
            .andExpect(jsonPath("$.total").value(1250000))
            .andExpect(jsonPath("$._links.self.href")
                    .value(endsWith("/api/orders/" + orderId)))
            .andExpect(jsonPath("$._links.customer.href").exists());
    }
}
```

The `endsWith(...)` matcher verifies the trailing path without locking the test to a scheme, hostname, or port. This is usually a good choice when test environments use different addresses. If the public host or HTTPS scheme is part of a configuration that must be protected, write dedicated tests for those properties.

`contentTypeCompatibleWith(...)` checks media type compatibility without tying the test to charset parameters. For HAL JSON, use `MediaTypes.HAL_JSON` instead of typing raw strings to avoid typos.

## Verifying JSON with JsonPath

JsonPath lets you inspect specific parts of JSON directly without comparing the entire string. Common assertions:

| Target | JsonPath example |
|---|---|
| Top-level field | `$.id` |
| Self link | `$._links.self.href` |
| Related link | `$._links.customer.href` |
| Embedded object | `$._embedded.customer.id` |
| Embedded collection | `$._embedded.items` |
| Element count | `$._embedded.items.length()` |
| Unexposed field | `$.internalSupplierCode` with `doesNotExist()` |

Example asserting a collection:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders.length()").value(2))
    .andExpect(jsonPath("$._embedded.orders[0].id").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

The name `orders` depends on the collection relation configured by the application via `@Relation` or `LinkRelationProvider`. If the API's relation is `orderList`, tests must use the exact published name. Do not infer relation names from class names when those names are part of the client contract.

JsonPath also helps verify that fields are not leaked:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.internalSupplierCode").doesNotExist())
    .andExpect(jsonPath("$.databaseVersion").doesNotExist());
```

This is a useful check when responses are built from DTOs or representation models that risk accidentally exposing internal fields after a refactoring.

## Verifying empty collections

Empty collections need dedicated checks because Java type erasure can prevent the serializer from inferring the element's relation. If the contract requires `_embedded.orders` to always exist as an array, create `CollectionModel` with a fallback type:

```java
CollectionModel<OrderResponse> emptyOrders =
        CollectionModel.<OrderResponse>empty()
                .withFallbackType(OrderResponse.class);
```

Test verifying an empty array:

```java
mockMvc.perform(get("/api/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders.length()").value(0));
```

If the API intentionally omits `_embedded` when the collection is empty, test that exact behavior. What matters is that output matches the chosen contract consistently, so clients can tell the difference between an empty collection and an unpublished relation.

## Verifying link shape in HAL

In HAL, `_links` is an object whose keys are relations. A relation's value can be a single link object or an array of link objects.

By default, Spring HATEOAS serializes a single link as an object:

```json
{
  "_links": {
    "self": { "href": "/api/orders/ORD-2048" }
  }
}
```

When a relation has multiple links, the value is an array:

```json
{
  "_links": {
    "item": [
      { "href": "/api/cart/items/1" },
      { "href": "/api/cart/items/2" }
    ]
  }
}
```

HAL allows configuring single links to also render as arrays. If the application enables `RenderSingleLinks.AS_ARRAY`, tests must read `$._links.self[0].href` instead of `$._links.self.href`:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self").isArray())
    .andExpect(jsonPath("$._links.self[0].href").exists());
```

Example global configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.mediatype.hal.HalConfiguration;
import org.springframework.hateoas.mediatype.hal.HalConfiguration.RenderSingleLinks;

@Configuration
class HalRenderingConfiguration {

    @Bean
    HalConfiguration halConfiguration() {
        return new HalConfiguration()
                .withRenderSingleLinks(RenderSingleLinks.AS_ARRAY);
    }
}
```

Do not write tests expecting object or array shapes before checking the application's `HalConfiguration`. Changing single-link rendering policy can break existing clients reading JSON at the old path, so treat it as a contract change.

## Verifying content negotiation

JSON output depends on the `Accept` header sent by the client and the media types supported by the endpoint. A test should explicitly request HAL:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON));
```

If an endpoint only supports HAL and the client requests an unconfigured media type, you can assert a `406 Not Acceptable` response:

```java
import org.springframework.http.MediaType;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.APPLICATION_XML))
    .andExpect(status().isNotAcceptable());
```

Only use the `406` assertion if the application genuinely has no converter or XML media type registered for that endpoint. If the API supports multiple representations, test each corresponding `Accept` header.

Spring Boot may default to returning HAL when the client sends `Accept: application/json`. This behavior is controlled by the `spring.hateoas.use-hal-as-default-json-media-type` setting. If the application sets this property to `false`, responses for `application/json` may differ from HAL. Tests should reflect the application's actual configuration rather than assuming every JSON request returns HAL.

## Verifying Jackson-serialized data

Beyond hypermedia, Jackson determines how data fields are written to JSON. Verify aspects meaningful to clients:

| Data | What to verify |
|---|---|
| Enum | String name or other configured value |
| Date/time | ISO-8601, timezone, and precision |
| Monetary amount | Number type, scale, and unit |
| Null | Whether fields are retained as `null` or omitted |
| Property names | `camelCase`, `snake_case`, or custom naming strategy |
| Collection | Empty array or omitted field |
| Boolean | `true`/`false` and default-value omission rules |

Example response with order creation timestamp:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderResponse(
        UUID id,
        OrderStatus status,
        BigDecimal total,
        Instant createdAt,
        String note
) {}
```

Tests can verify date/time formatting and null inclusion policies:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.createdAt").value("2026-11-26T04:30:00Z"))
    .andExpect(jsonPath("$.status").value("PENDING"))
    .andExpect(jsonPath("$.note").doesNotExist());
```

The assertion on `note` depends on Jackson's inclusion settings and annotations on the DTO. If the contract requires `"note": null`, use `jsonPath("$.note").value(nullValue())` with Hamcrest's `nullValue()` matcher instead of `doesNotExist()`. These two JSON forms are different and can carry different meanings for clients.

If the application uses a property naming strategy such as `SNAKE_CASE`, assert the actual output name, such as `created_at`, rather than the Java name `createdAt`. With HAL, verify both `_embedded` relations and content field names separately; do not assume all names in JSON are transformed identically.

## Verifying serialization directly with the application's mapper

Sometimes you need to test serializing a representation model without sending an HTTP request. In that case, inject the mapper configured by Spring Boot so the application's modules and customizers are preserved.

With Spring Boot 4.x defaulting to Jackson 3, the mapper is `tools.jackson.databind.json.JsonMapper`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

@SpringBootTest
class OrderMapperSerializationTest {

    @Autowired
    JsonMapper jsonMapper;

    @Test
    void serializesEntityModelWithHalLinks() throws Exception {
        UUID id = UUID.fromString("c4126a60-0d15-4df3-9d9d-5bb9b88a2a10");
        EntityModel<OrderResponse> model = EntityModel.of(
                new OrderResponse(
                        id,
                        OrderStatus.PENDING,
                        new BigDecimal("1250000"),
                        Instant.parse("2026-11-26T04:30:00Z"),
                        null
                ),
                Link.of("/api/orders/ORD-2048").withSelfRel()
        );

        String json = jsonMapper.writeValueAsString(model);
        JsonNode root = jsonMapper.readTree(json);

        assertEquals("PENDING", root.path("status").asText());
        assertEquals("/api/orders/ORD-2048",
                root.path("_links").path("self").path("href").asText());
        assertTrue(root.path("_links").path("self").isObject());
    }
}
```

With Spring Boot 3.x using Jackson 2, inject `com.fasterxml.jackson.databind.ObjectMapper` instead of `tools.jackson.databind.json.JsonMapper`; `JsonNode` also uses package `com.fasterxml.jackson.databind.JsonNode`. Use the exact mapper the application uses for HTTP serialization.

Direct mapper tests are useful for serialization unit tests, but do not confirm that the endpoint chose the right converter, media type, or headers. If an application defines a new mapper manually without inheriting Spring HATEOAS configuration, HAL modules may not be registered. Do not create a mapper with `new ObjectMapper()` or `JsonMapper.builder().build()` and use it to conclude that HTTP responses will have the same structure.

## Verifying complete JSON responses

In some cases, the contract requires verifying the entire JSON structure. You can extract the body from `MvcResult` and parse it into `JsonNode` to assert structurally:

The test snippet below assumes the class has injected `MockMvc` and `JsonMapper` as in the previous section, as well as a valid `orderId`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MvcResult;

@Autowired
JsonMapper jsonMapper;

MvcResult result = mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

JsonNode root = jsonMapper.readTree(result.getResponse().getContentAsString());

assertEquals(orderId.toString(), root.path("id").asText());
assertTrue(root.path("_links").has("self"));
assertTrue(root.path("_links").has("customer"));
```

When comparing against sample JSON, use a structural JSON comparison tool instead of raw string comparison. Raw string comparison is easily affected by whitespace, line breaks, property ordering, and escaping. Only use strict comparison when array ordering, property ordering, or every field is part of the contract under test.

Example with JSONAssert (if the project already includes the corresponding dependency):

```java
import org.skyscreamer.jsonassert.JSONAssert;
import org.skyscreamer.jsonassert.JSONCompareMode;

JSONAssert.assertEquals(
        expectedJson,
        result.getResponse().getContentAsString(),
        JSONCompareMode.LENIENT
);
```

`LENIENT` ignores object property ordering and allows certain non-critical differences per the comparison mode; it still checks JSON contents. For arrays such as item lists, decide explicitly whether element order is part of the contract.

## Verifying affordances and HAL-FORMS output

If a controller attaches affordances and the client requests HAL-FORMS, the output may include `_templates`. Tests should request the HAL-FORMS media type and assert the template, method, and properties:

```java
mockMvc.perform(get("/api/employees/{id}", employeeId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates.default.method").value("put"))
    .andExpect(jsonPath("$._templates.default.properties[?(@.name == 'email')]")
            .isNotEmpty());
```

HAL-FORMS is a separate media type, not standard HAL JSON. Do not assert `_templates` when an endpoint only returns `application/hal+json`, unless the API uses a custom format that exposes that structure.

## Common mistakes when verifying JSON output

| Mistake | Consequence | Resolution |
|---|---|---|
| Checking only status `200` | Fails to catch malformed JSON structure | Verify content type, fields, links, and embedded resources |
| Comparing the entire raw JSON string | Tests break easily due to whitespace or object property order | Use JsonPath or parse into `JsonNode` |
| Hard-coding host/port | Tests become environment-dependent | Check paths or resolve base URI from test config |
| Assuming a single link is always an object | Tests break when `HalConfiguration` renders arrays | Align assertions with the link rendering policy |
| Not checking collection relations | `_embedded` can change names while tests still pass | Assert the exact relation key from the contract |
| Skipping empty collections | Relations may disappear due to type erasure | Use a fallback type and test empty arrays if required |
| Using a manually constructed mapper | Missing HAL Jackson module or customizers | Inject the application's mapper or test through MockMvc |
| Not checking `Accept`/`Content-Type` | Confuses plain JSON with HAL or HAL-FORMS | Send an explicit `Accept` header and assert content type |
| Treating `null` and absent fields as identical | Clients may process data incorrectly | Verify the exact null inclusion policy |
| Ignoring internal fields | May accidentally expose data not meant for clients | Assert sensitive fields do not appear |

## Checklist for verifying JSON output

1. Send requests with `Accept` matching the media type clients use.
2. Verify response status and `Content-Type`.
3. Verify names, types, and values of key data fields.
4. Verify enums, dates/times, monetary amounts, and null policies.
5. Verify `_links`, relations, `href` values, and object/array shapes.
6. Verify `_embedded`, relation names, element counts, and empty collections.
7. Verify `_templates` if the endpoint exposes HAL-FORMS affordances.
8. Verify internal or sensitive fields do not appear in JSON.
9. Use the application's mapper for direct serialization tests; use MockMvc/`WebTestClient` to verify HTTP responses.
10. Avoid raw JSON string comparison unless whitespace and object property ordering are part of the contract.

## Conclusion

Verifying Spring HATEOAS JSON output requires checking both Jackson-serialized data and the hypermedia structure clients rely on. `MockMvc` combined with JsonPath verifies HTTP responses, media types, `_links`, `_embedded`, and affordances; the mapper configured by Spring Boot helps test representation model serialization directly. When tests account for single-link rendering policies, collection relations, empty collections, date/time formatting, and null inclusion, teams can catch unintended changes in the JSON/HAL contract early.

## References

- [Spring HATEOAS Reference – Representation Models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models): how `RepresentationModel`, `EntityModel`, and `CollectionModel` are rendered per media type.
- [Spring HATEOAS Reference – Configuring HAL Link Rendering](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.link-rendering): single-link shapes, multi-link rendering, and `HalConfiguration`.
- [Spring Boot – Spring HATEOAS](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html): auto-configuration and mappers configured for hypermedia.
- [Spring Framework – Defining MockMvc Expectations](https://docs.spring.io/spring-framework/reference/testing/mockmvc/hamcrest/expectations.html): verifying HTTP responses and hypermedia JSON with JsonPath.
- [Spring Boot – JSON](https://docs.spring.io/spring-boot/reference/features/json.html): integration of Jackson 3 `JsonMapper` and Jackson 2 `ObjectMapper`.
