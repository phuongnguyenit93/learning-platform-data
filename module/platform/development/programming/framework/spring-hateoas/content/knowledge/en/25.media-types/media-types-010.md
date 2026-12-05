# Testing negotiation

Content negotiation enables client and server to agree on the format of the representation exchanged over HTTP. In Spring HATEOAS, the same resource can be returned in HAL or HAL-FORMS depending on the media type the client requests. When an endpoint accepts data, the server must also check the request body's media type. Therefore, an API test needs to verify the input format, output format, and actual hypermedia structure.

Spring MVC provides the `produces` and `consumes` attributes on mappings; HTTP uses `Accept` for the client to specify the desired response format and `Content-Type` to describe the request body format. Spring HATEOAS adds media types such as `application/hal+json` and `application/prs.hal-forms+json`. Negotiation tests must prove the server chooses the right converter, returns the right status code when negotiation fails, and preserves the link or affordance contract.

This lesson focuses on testing content negotiation in Spring HATEOAS with MockMvc and WebTestClient, covering HAL, HAL-FORMS, wildcards, quality factors, 406/415 errors, and custom media types.

## 1. How does content negotiation work?

Client and server exchange two distinct pieces of information:

- Accept describes the media type the client wants to receive in the response.
- Content-Type describes the media type of the request body the client sends.

Example of a client wanting HAL:

~~~http
GET /api/orders/42
Accept: application/hal+json
~~~

Example of a client sending JSON to create an order and wanting HAL in return:

~~~http
POST /api/orders
Content-Type: application/json
Accept: application/hal+json

{
  "customerId": 7,
  "total": 1250000
}
~~~

These two headers are not interchangeable. `Accept: application/hal+json` does not state that the request body is HAL. Likewise, `Content-Type: application/json` does not require the server to return plain JSON.

In Spring MVC, `produces` restricts the media types an endpoint can return; `consumes` restricts the media types of request bodies an endpoint accepts. Spring uses this information alongside message converters to choose how to read requests and write responses.

## 2. Common media types in Spring HATEOAS

| Media type | Purpose |
| --- | --- |
| application/hal+json | Represents resources and links per HAL |
| application/prs.hal-forms+json | Represents HAL with templates describing operations and inputs |
| application/json | Plain JSON, does not inherently carry HAL structure |
| application/vnd.example.order+json | Example custom API media type, often used to distinguish representations by vendor or version |

HAL uses `_links` to advertise links and `_embedded` to contain embedded resources. HAL-FORMS keeps HAL's hypermedia structure and adds `_templates` to describe executable operations.

HAL example:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    }
  }
}
~~~

HAL-FORMS example:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    }
  },
  "_templates": {
    "default": {
      "method": "delete",
      "properties": []
    }
  }
}
~~~

Do not treat `application/json` and `application/hal+json` as two different names for the same contract. JSON is a data syntax; HAL also specifies how links and embedded resources are represented.

## 3. Configuring endpoints with produces and consumes

Example controller with endpoints to read and create an order:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping(
            value = "/{id}",
            produces = {
                    MediaTypes.HAL_JSON_VALUE,
                    MediaTypes.HAL_FORMS_JSON_VALUE
            }
    )
    public EntityModel<OrderDto> one(@PathVariable Long id) {
        OrderDto order = orderService.getRequired(id);

        Link self = linkTo(methodOn(OrderController.class)
                .one(id))
                .withSelfRel()
                .andAffordance(afford(methodOn(OrderController.class)
                        .delete(id)));

        return EntityModel.of(order, self);
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = {
                    MediaTypes.HAL_JSON_VALUE,
                    MediaTypes.HAL_FORMS_JSON_VALUE
            }
    )
    public EntityModel<OrderDto> create(
            @RequestBody CreateOrderRequest request
    ) {
        OrderDto order = orderService.create(request);

        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel()
        );
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable Long id) {
        orderService.delete(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

In the example:

- GET declares only HAL and HAL-FORMS in `produces`.
- POST accepts only `application/json` in `consumes`.
- POST can return HAL or HAL-FORMS depending on `Accept`.
- DELETE has no request body and returns `204 No Content`.
- The DELETE affordance is attached to the self link so HAL-FORMS can describe the operation.

`OrderDto`, `CreateOrderRequest`, and `OrderService` are assumed to be declared in the application. Each public type is placed in its own Java file.

Simplified data types and service used in the example:

~~~java
import java.math.BigDecimal;

public record OrderDto(Long id, String status) {
}

public record CreateOrderRequest(Long customerId, BigDecimal total) {
}

public interface OrderService {
    OrderDto getRequired(Long id);
    OrderDto create(CreateOrderRequest request);
    void delete(Long id);
}
~~~

If `produces` is omitted, Spring can pick a converter based on available converters and `Accept`. For hypermedia APIs, declaring supported media types on mappings keeps the contract clear and makes negotiation tests deterministic.

## 4. Enabling HAL and HAL-FORMS support

In Spring Boot, the appropriate Spring HATEOAS configuration can be set up automatically via auto-configuration. If you want to explicitly declare supported formats:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;

@Configuration
@EnableHypermediaSupport(
        type = {
                EnableHypermediaSupport.HypermediaType.HAL,
                EnableHypermediaSupport.HypermediaType.HAL_FORMS
        }
)
public class HypermediaConfiguration {
}
~~~

Only add configuration when the application is not already properly auto-configured. Avoid duplicate registration of hypermedia converter components or configurations incompatible with the Spring Boot version in use.

In a `WebMvcTest` test slice, the hypermedia configuration must be imported if it is outside the test's component scan scope:

~~~java
@WebMvcTest(OrderController.class)
@Import(HypermediaConfiguration.class)
~~~

Place these two annotations on the test class testing the controller.

## 5. Testing HAL responses with MockMvc

MockMvc lets you send requests with a specific `Accept` header and verify the returned `Content-Type` and JSON structure.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(HypermediaConfiguration.class)
class OrderControllerNegotiationTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void returnsHalWhenClientAcceptsHalJson() throws Exception {
        when(orderService.getRequired(42L))
                .thenReturn(new OrderDto(42L, "PENDING"));

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value(42))
                .andExpect(jsonPath("$._links.self.href").exists());
    }
}
~~~

This test verifies three things:

1. The server selects a successful response.
2. `Content-Type` is compatible with `application/hal+json`.
3. The payload has HAL structure with `_links.self`.

Checking only status 200 is not enough. If an endpoint accidentally returns plain JSON, a status check could still pass even though the hypermedia contract is broken.

## 6. Testing HAL-FORMS responses

When a client requests HAL-FORMS, the response must have the matching media type and can contain `_templates` if the representation has affordances:

~~~java
@Test
void returnsHalFormsWhenClientAcceptsHalForms() throws Exception {
    when(orderService.getRequired(42L))
            .thenReturn(new OrderDto(42L, "PENDING"));

    mockMvc.perform(get("/api/orders/42")
                    .accept(MediaTypes.HAL_FORMS_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_FORMS_JSON))
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._templates").exists());
}
~~~

If the controller attaches no affordances or has no corresponding operations, `_templates` may not appear. In that case, tests should verify the designed contract rather than assuming every HAL-FORMS response must contain templates.

HAL-FORMS is not simply HAL JSON with a renamed media type. It requires the appropriate converter and configuration to serialize affordance metadata into templates.

## 7. Testing 406 Not Acceptable

If an endpoint only declares `produces` as HAL and HAL-FORMS, a client requesting plain `application/json` has no matching representation. Spring MVC typically returns `406 Not Acceptable`.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.MediaType;

@Test
void returns406WhenAcceptHeaderIsUnsupported() throws Exception {
    mockMvc.perform(get("/api/orders/42")
                    .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isNotAcceptable());
}
~~~

A 406 error relates to the response format accepted by the client. It differs from `415 Unsupported Media Type`, which relates to a request body format the endpoint does not accept.

If the endpoint does not declare `produces`, converters might support `application/json`; in that case this test would no longer hold. Inspect the actual mapping before expecting 406.

## 8. Testing 415 Unsupported Media Type

With POST declaring:

~~~java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
public EntityModel<OrderDto> create(
        @RequestBody CreateOrderRequest request
) {
    // ...
}
~~~

a request body with `Content-Type: text/plain` does not match `consumes`. Spring MVC returns `415 Unsupported Media Type`.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import org.springframework.http.MediaType;

@Test
void returns415WhenRequestContentTypeIsUnsupported() throws Exception {
    mockMvc.perform(post("/api/orders")
                    .contentType(MediaType.TEXT_PLAIN)
                    .accept(MediaTypes.HAL_JSON)
                    .content("not-json"))
            .andExpect(status().isUnsupportedMediaType());
}
~~~

To test success, use the proper `Content-Type` and JSON body:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import org.springframework.http.MediaType;

@Test
void acceptsJsonRequestAndReturnsHal() throws Exception {
    when(orderService.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderDto(42L, "PENDING"));

    mockMvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaTypes.HAL_JSON)
                    .content("""
                            {
                              "customerId": 7,
                              "total": 1250000
                            }
                            """))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists());
}
~~~

The example uses Java 15+ text blocks. If the project uses an older Java version, replace it with a regular JSON string. Import `post` and `any` when placing these test snippets in a test class.

## 9. Testing Accept with multiple media types and quality factors

Clients can send multiple choices in `Accept`, accompanied by quality factors `q` indicating priority:

~~~http
Accept: application/hal+json;q=1.0, application/prs.hal-forms+json;q=0.7
~~~

The server must pick the best matching representation among media types supported by the endpoint. This can be tested with:

~~~java
import org.springframework.http.MediaType;

@Test
void prefersHalWhenItHasHigherQualityValue() throws Exception {
    MediaType hal = MediaType.parseMediaType(
            "application/hal+json;q=1.0"
    );
    MediaType halForms = MediaType.parseMediaType(
            "application/prs.hal-forms+json;q=0.7"
    );

    when(orderService.getRequired(42L))
            .thenReturn(new OrderDto(42L, "PENDING"));

    mockMvc.perform(get("/api/orders/42")
                    .accept(hal, halForms))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON));
}
~~~

A higher quality factor indicates higher priority. When choices share the same `q`, media range specificity and framework selection rules also affect the outcome. Do not rely on header string order if the test can declare `q` explicitly.

## 10. Testing wildcard Accept

Clients can send:

~~~http
Accept: */*
~~~

A wildcard means the client does not restrict the media type. Spring selects a representation supported by the endpoint and converters. If the endpoint declares multiple `produces`, the default outcome can depend on the mapping list and registered converters.

You can verify that a wildcard request is not rejected:

~~~java
import org.springframework.http.MediaType;

mockMvc.perform(get("/api/orders/42")
        .accept(MediaType.ALL))
    .andExpect(status().isOk());
~~~

If the application requires a specific default media type when the client omits `Accept` or sends a wildcard, configure and test that default policy. Do not write tests assuming a specific default format if the application has not defined one.

## 11. Testing Content-Type and Accept independently

A POST request can send JSON while requesting a HAL-FORMS response:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import org.springframework.http.MediaType;

@Test
void acceptsJsonInputAndNegotiatesHalFormsOutput() throws Exception {
    when(orderService.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderDto(42L, "PENDING"));

    mockMvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaTypes.HAL_FORMS_JSON)
                    .content("""
                            {
                              "customerId": 7,
                              "total": 1250000
                            }
                            """))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_FORMS_JSON));
}
~~~

This test clearly demonstrates the two directions of negotiation:

- `Content-Type: application/json` is checked by `consumes`.
- `Accept: application/prs.hal-forms+json` is checked by `produces` and the output message converter.

A request can pass the `consumes` check and still receive 406 if `Accept` does not match. Conversely, a valid `Accept` paired with a request body whose `Content-Type` is unsupported can receive 415.

## 12. Testing hypermedia structure, not just media type

After checking `Content-Type`, check the elements clients actually rely on:

| Media type | Assertions to include |
| --- | --- |
| HAL | _links.self, key relations, _embedded if present |
| HAL-FORMS | _links, _templates, method, properties |
| Vendor media type | Advertised versioned structure or profile |

Example with a HAL collection:

~~~java
mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._embedded.orders").exists())
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

Example with HAL-FORMS affordances:

~~~java
mockMvc.perform(get("/api/orders/42")
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._templates").exists());
~~~

Do not merely assert that the response is JSON. A JSON parser accepts both plain JSON and HAL, which does not prove clients can navigate via link relations or submit operations based on affordances.

## 13. Testing with WebTestClient for WebFlux

For Spring WebFlux applications, use `WebTestClient` to test negotiation similarly:

~~~java
import org.springframework.hateoas.MediaTypes;
import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class OrderWebFluxNegotiationTest {

    @Autowired
    private WebTestClient client;

    @Test
    void returnsHal() {
        client.get()
                .uri("/api/orders/42")
                .accept(MediaTypes.HAL_JSON)
                .exchange()
                .expectStatus().isOk()
                .expectHeader()
                    .contentTypeCompatibleWith(MediaTypes.HAL_JSON)
                .expectBody()
                    .jsonPath("$._links.self.href").exists();
    }

    @Test
    void rejectsUnsupportedAccept() {
        client.get()
                .uri("/api/orders/42")
                .accept(MediaType.APPLICATION_JSON)
                .exchange()
                .expectStatus().isEqualTo(406);
    }
}
~~~

This is an illustrative example; the test class must be configured with `@WebFluxTest` or bound to an appropriate application context. Negotiation principles remain the same as MVC: `Accept` selects the response, `Content-Type` describes the request body. The difference lies in the test client and request-processing stack.

## 14. Custom media types and versioning

An API can advertise a vendor media type:

~~~text
application/vnd.example.order-v1+json
~~~

Vendor media types can help distinguish representations by version or profile. However, the `+json` suffix only indicates JSON-based syntax; it does not automatically turn the payload into HAL or HAL-FORMS.

If the custom media type needs to preserve hypermedia structure, the application must register the corresponding mapping/converter configuration via Spring HATEOAS extension points, rather than merely adding the media type string to `produces` and assuming the HAL converter will handle it automatically.

If the vendor type is used only for plain JSON DTOs, it can be declared in `produces` and verified via response `Content-Type`. If used to distinguish versions, verify:

- V1 clients receive the exact V1 representation.
- V2 clients receive the exact V2 representation.
- Clients sending an unsupported media type receive the appropriate status.
- Links and relations remain consistent within each representation version.

Do not change representation structure under the same media type without a clear compatibility strategy.

## 15. Common mistakes

**Confusing Accept with Content-Type.** `Accept` chooses the response format; `Content-Type` describes the request body. Test both headers independently.

**Checking only status 200.** A response may succeed while returning the wrong media type or missing `_links`. Check `Content-Type` and hypermedia structure.

**Using application/json to test HAL.** Plain JSON does not prove the HAL converter was used. Send `Accept: application/hal+json`.

**Expecting HAL to have _templates.** Basic HAL does not render affordances as form templates like HAL-FORMS. Send `Accept: application/prs.hal-forms+json`.

**Confusing 406 and 415.** 406 relates to a response not satisfying `Accept`; 415 relates to a request body not satisfying `Content-Type`/`consumes`.

**Omitting produces when trying to restrict a contract.** If an endpoint does not restrict media types, other converters may allow requests with `Accept: application/json` to succeed. Explicitly define output policies.

**Assuming a wildcard always selects a fixed media type.** `*/*` allows multiple formats. If a deterministic default is required, configure and test it explicitly.

**Assuming the +json suffix is synonymous with HAL.** A vendor media type with a `+json` suffix still requires appropriate mappings/converters if it is to be serialized in a hypermedia format.

**Not testing a successful request with a valid Content-Type.** A 415 test should be accompanied by a test accepting a properly formatted request to confirm the endpoint works.

## 16. Summary

Content negotiation in Spring HATEOAS requires testing both directions: `Accept` determines the response media type, while `Content-Type` describes the request body. Spring MVC uses `produces` to constrain outputs and `consumes` to constrain inputs. HAL typically uses `application/hal+json`; HAL-FORMS uses `application/prs.hal-forms+json`.

With MockMvc, send explicit `Accept` headers and verify status, `Content-Type`, `_links`, `_embedded`, and `_templates` per contract. Use `406 Not Acceptable` when no response matches and `415 Unsupported Media Type` when the request body is not accepted. Also test quality factors and wildcards when the API supports multiple options.

With WebFlux, use `WebTestClient` to test the same negotiation rules. If the API advertises vendor media types, configure appropriate converters or hypermedia mappings; the `+json` suffix does not automatically produce HAL structure. Test both media types and hypermedia contents to ensure clients receive the exact contract published by the server.

## References

- [Spring Framework – Mapping Requests: consumes and produces](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Spring Framework – HTTP Message Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html)
- [Spring HATEOAS Reference – Media Types](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes)
- [Spring HATEOAS MediaTypes API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
- [Spring Boot – Spring HATEOAS](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)
