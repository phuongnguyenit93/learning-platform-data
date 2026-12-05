# Testing self links

## Objectives

In a HATEOAS API, the self link identifies the URI of the current representation. For an item resource, this link points to that item itself; for a collection resource, it points to the collection along with its current query state. A response can contain accurate data yet still have a broken hypermedia contract if the self link is missing, points to the wrong resource, or drops search parameters.

Testing a self link requires verifying both the relation and the target href. With Spring HATEOAS, the reliable approach is to call the endpoint via MockMvc, receive the HAL JSON, and assert the contents of `_links.self.href`. This covers controller mappings, `WebMvcLinkBuilder`, the request context, message converters, and the Jackson hypermedia module.

After this lesson, you will be able to:

- Explain the self relation in a HATEOAS representation.
- Test the self link of an item resource using MockMvc.
- Verify that the href contains the right path variable and points to the current resource.
- Test the self link of a collection and a paginated page.
- Distinguish assembler unit tests from HTTP integration tests.
- Test links when the application uses a context path or proxy.
- Identify common mistakes when testing HAL links.

## Self links as part of the API contract

In HAL, links are placed inside `_links`. The `self` relation identifies the URI of the current resource representation:

~~~json
{
  "id": "order-42",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/order-42"
    }
  }
}
~~~

Clients can follow the self link to reload or refresh the representation. Therefore, the self link must point to the exact resource described in the response.

When testing, do not merely check that `_links` exists. An assertion such as `jsonPath("$._links").exists()` will not catch cases where the self link points to the wrong collection, the wrong ID, or a stale endpoint. Tests must check the specific relation and target URI.

Items to verify:

- The response has the `self` relation.
- The href is non-empty and is a valid URI.
- The href path points to the right resource.
- The path variable in the href matches the ID in the response.
- The href has not been replaced with an old hardcoded URL.
- For collections with filters or pagination, the self link preserves the query context.
- The response is serialized in the media type requested by the client.

## Creating a self link with WebMvcLinkBuilder

Suppose a controller manages orders at `/api/orders/{id}`. An assembler converts the domain object into a DTO and attaches a self link based on the controller's mapping:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse response = new OrderResponse(
                order.id(),
                order.status());

        return EntityModel.of(
                response,
                linkTo(methodOn(OrderController.class)
                        .findById(order.id()))
                        .withSelfRel());
    }
}
~~~

`methodOn(...)` creates a proxy so Spring HATEOAS can inspect the method mapping. It does not invoke the real controller method. `linkTo(...)` uses the mapping together with the request context to generate the URI. `withSelfRel()` assigns the standard `self` relation to the link.

The controller returns the representation built by the assembler:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> findById(@PathVariable UUID id) {
        return assembler.toModel(orderService.findById(id));
    }
}
~~~

The domain types in this example can be simple records:

~~~java
import java.util.UUID;

record Order(UUID id, String status) {
}

record OrderResponse(UUID id, String status) {
}
~~~

When the `/api/orders/{id}` mapping changes, the link builder continues reading the new mapping from the controller. Self link tests will catch cases where code accidentally falls back to a hardcoded URL that no longer matches the mapping.

## Testing an item self link with MockMvc

MockMvc creates a simulated servlet request and runs it through Spring MVC. Because `WebMvcLinkBuilder` needs a request context to construct full URIs, this is the right way to inspect links emitted in HTTP responses.

Example using `@WebMvcTest` to load only the web layer:

~~~java
import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerLinkTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;

    @Test
    void returnsSelfLinkForRequestedOrder() throws Exception {
        UUID id = UUID.fromString(
                "a4b3f5c2-91d7-4b80-9f2a-123456789abc");

        given(orderService.findById(id))
                .willReturn(new Order(id, "PAID"));

        mockMvc.perform(get("/api/orders/{id}", id)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value(id.toString()))
                .andExpect(jsonPath("$._links.self.href")
                        .value(endsWith("/api/orders/" + id)));
    }
}
~~~

The `endsWith(...)` assertion allows the host and port in MockMvc to vary by test environment while still confirming that the trailing path points to the exact ID. If the API has a different base path or context path, update the suffix to match the application's public contract.

`MockitoBean` belongs to Spring Framework 6.2 and later. For older Spring Boot projects, you can use `MockBean` from Spring Boot Test. `@WebMvcTest` loads only the web slice; `@Import` brings the real assembler into the test so links are generated by the actual production code.

The test above verifies multiple layers at once:

1. The `GET /api/orders/{id}` mapping is matched.
2. The service returns the order with the requested ID.
3. The assembler builds the `EntityModel` and the `self` relation.
4. `WebMvcLinkBuilder` creates the href from the controller mapping.
5. The message converter serializes the model into HAL JSON.

If a test manually builds an `EntityModel` and only checks `hasLink("self")`, it neither verifies the URI produced by the mapping nor exercises the HAL serializer.

## Verifying the self link points to the right resource

You can increase confidence by reading the href from the response and invoking that URI again. This confirms that the link is not only well-formed but also leads to a reachable endpoint.

~~~java
import java.net.URI;

import com.jayway.jsonpath.JsonPath;
import org.springframework.test.web.servlet.MvcResult;

MvcResult result = mockMvc.perform(get("/api/orders/{id}", id)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andReturn();

String body = result.getResponse().getContentAsString();
String selfHref = JsonPath.read(body, "$._links.self.href");
URI selfUri = URI.create(selfHref);

mockMvc.perform(get(selfUri.getRawPath())
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(id.toString()));
~~~

In this example, the test extracts the path from the href to issue a request within the same MockMvc instance. If the link contains a meaningful query string, preserve the raw query when building the second request. If the application is deployed under a context path, preserve the context path according to your test configuration.

When an endpoint requires authentication, the follow-up request to the self link must carry appropriate credentials. A self link does not bypass security filters and does not guarantee that the user still has permission on subsequent calls.

Not every self link needs to be tested with a follow-up call. For endpoints with side effects or volatile data, assertions on the URI combined with a dedicated reachability test are usually clearer.

## Testing a collection self link

Collection resources also have self links. For an unpaginated collection:

~~~java
mockMvc.perform(get("/api/orders")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/api/orders")));
~~~

The collection's self link represents the current collection, not an item within it. If the collection response has embedded items, each item can have its own self link:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "order-42",
        "_links": {
          "self": {
            "href": "/api/orders/order-42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/api/orders"
    }
  }
}
~~~

Tests need to distinguish the two levels:

- `$._links.self.href` is the collection's self link.
- `$._embedded.orders[0]._links.self.href` is the first item's self link.

If you only check `$.._links.self.href` with JSONPath recursive descent, the test might match an item's self link and miss that the collection-level self link is absent.

## Testing the self link of a paginated page

With `PagedModel`, the self link must reflect the current page and filters. Example request:

~~~http
GET /api/orders?status=PAID&page=1&size=10
Accept: application/hal+json
~~~

The self link needs to preserve the parameters defining the representation:

~~~text
/api/orders?status=PAID&page=1&size=10
~~~

You can assert each query parameter without depending on the order they appear in the URI:

~~~java
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;

mockMvc.perform(get("/api/orders")
                .param("status", "PAID")
                .param("page", "1")
                .param("size", "10")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.page.number").value(1))
        .andExpect(jsonPath("$.page.size").value(10))
        .andExpect(jsonPath("$._links.self.href")
                .value(allOf(
                        containsString("status=PAID"),
                        containsString("page=1"),
                        containsString("size=10"))));
~~~

Do not compare the entire href against an absolute string if the host, port, context path, or query parameter order varies across environments. Verify the exact parts that belong to the contract: resource path, filters, page, and size.

For filters with special characters or Unicode, the URI may encode values. In that case, parse the URI and check the decoded query parameters rather than searching for raw substrings. This keeps tests from coupling to how percent-encoding is formatted.

## How do assembler unit tests and HTTP tests differ?

You can test an assembler in isolation to verify that the model contains the `self` relation:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

EntityModel<OrderResponse> model = assembler.toModel(order);

assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
~~~

This unit test is fast and helpful when the assembler has multiple branching rules for building links. However, `WebMvcLinkBuilder` requires a request context to construct URIs. Calling the assembler outside a request context can fail with a missing `ServletRequestAttributes` error or force you to set up a mock request manually.

Avoid building complex fake request contexts just to test an href already covered by MockMvc. Use:

- Unit tests for relation selection logic, state rules, and model data.
- MockMvc tests for actual URIs, controller mappings, request contexts, and HAL serialization.
- Integration tests with the full application context when you need to verify proxy configuration, context paths, security, or custom message converters.

If you want to unit test an assembler independently, you can separate relation decision logic from URI generation. That way, unit tests verify business decisions while MockMvc verifies the link builder.

## Testing context paths and forwarded headers

In production, an API may be deployed behind a gateway or reverse proxy. External URIs may include a context path or host different from the servlet container's. The self link must match the public URI clients use to call the API.

For example:

~~~text
https://gateway.example.com/store/api/orders/order-42
~~~

While the internal application receives the request at:

~~~text
http://orders-service:8080/api/orders/order-42
~~~

If the proxy sends forwarded headers and Spring Framework is configured to handle them, the link builder can produce the public URI. Only trust forwarded headers from a trusted proxy; never accept arbitrary client-supplied host or scheme headers.

In tests, configure the context path or forwarded headers to match your deployment setup and then assert the href. Avoid hardcoding internal hosts inside assemblers because doing so breaks links when the application runs behind a gateway.

## Common pitfalls

- **Checking only that `_links` exists:** assert `_links.self.href` specifically and verify the target URI.
- **Checking self with recursive JSONPath:** may accidentally match an item's self link instead of the collection's; use level-specific JSONPath.
- **Comparing full absolute URLs:** tests become brittle when host, port, or context path changes; assert the contract path and query parameters.
- **Not sending Accept HAL JSON:** the test may receive a different media type or fail to verify HAL serialization.
- **Unit testing `WebMvcLinkBuilder` outside a request context:** use MockMvc to supply a realistic request context.
- **Hardcoding URLs in assemblers:** build links from controller mappings using `linkTo(methodOn(...))`.
- **Self link using the wrong ID:** verify the href contains the exact path variable from the response.
- **Collection self link pointing to an item:** distinguish collection-level and item-level self links.
- **Paged self link losing filters:** verify the current request's filters, page, and size.
- **Trusting forwarded headers unconditionally:** configure trusted proxies before relying on forwarded host or scheme values.
- **Assuming a self link grants permissions:** endpoints must still authenticate and authorize every request.

## Self link testing workflow

1. Determine whether the resource under test is an item, a collection, or a paginated collection.
2. Send a request through MockMvc with the hypermedia media type advertised by the API.
3. Verify the response status and `Content-Type`.
4. Assert `$._links.self.href` at the proper representation level.
5. Confirm that the path variable, collection path, or query parameters match the request.
6. When appropriate, follow the href to verify the link resolves to the right resource.
7. Test context paths and forwarded headers according to the deployment configuration.
8. Keep unit tests for assembler logic and HTTP tests for URIs and serialization.

The self link is part of the hypermedia contract that clients rely on to identify and access the current representation. Testing with MockMvc verifies that links are generated from actual mappings, serialized properly in HAL, and continue to work when URIs, context paths, or deployment topologies change.

## References

- Spring HATEOAS Reference Documentation, Building links in Spring MVC: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder
- Spring HATEOAS Reference Documentation, Representation models: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models
- Spring Framework Reference Documentation, MockMvc: https://docs.spring.io/spring-framework/reference/testing/mockmvc.html
- Spring Boot Reference Documentation, Testing Spring MVC applications: https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html
