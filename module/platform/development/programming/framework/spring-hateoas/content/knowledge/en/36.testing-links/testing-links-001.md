# Testing href

In Spring HATEOAS, a link consists of two core components: **relation**, which describes the meaning of the link, and **href**, which specifies the target URI. A response can contain the right relation such as `self`, `next`, `customer`, or `approve-order`, yet still have a wrong href due to changed mappings, missing context paths, incorrect public hosts, improper path variable encoding, or lost query parameters.

Testing href requires confirming that the client actually receives a usable URI according to the API contract. Assert the relation and href together, and distinguish between absolute URIs, relative URIs, and URI templates. With Spring MVC, you can use MockMvc and JsonPath; with the Spring HATEOAS client API, `LinkDiscoverer` helps find links by relation without depending directly on the JSONPath structure.

## Why test href?

Links are generated from controller mappings, the current request, the context path, and sometimes forwarded headers from a reverse proxy. These factors can change the URI even when the assembler code stays the same.

For example:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/v1/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/v1/customers/7"
    },
    "cancel": {
      "href": "https://api.example.com/v1/orders/42/cancellation"
    }
  }
}
~~~

A good link test should verify:

- Whether the required relation is present.
- Whether the href points to the right resource or action.
- Whether path variables are replaced with the right values.
- Whether required query parameters are preserved and properly encoded.
- Whether the host, scheme, port, and context path match the deployment contract if the API requires absolute URIs.
- Whether a URI template is marked as templated and contains the right variables if the link has not been expanded.
- Whether a link appears only when the action is available, if the link depends on state or permissions.

You should not merely check that the response has an href string. An incorrect href can still be a valid string and cause an existence-only test to pass.

## Testing Link directly in unit tests

If the goal is to verify the link-building logic of an assembler or a dedicated component, you can test the `Link` object before it is serialized to HAL. For example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.net.URI;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

class OrderLinkFactoryTests {

    @Test
    void buildsSelfLinkForTheSelectedOrder() {
        UUID orderId = UUID.fromString(
            "f1d3a2c4-5b6e-4d7f-8a9b-0c1d2e3f4a5b");

        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setScheme("https");
        request.setServerName("api.example.test");
        request.setServerPort(443);
        request.setRequestURI("/");
        request.setServletPath("");
        RequestContextHolder.setRequestAttributes(
            new ServletRequestAttributes(request));

        try {
            Link self = linkTo(
                methodOn(OrderController.class).one(orderId)
            ).withSelfRel();

            assertThat(self.getRel()).isEqualTo(IanaLinkRelations.SELF);
            assertThat(URI.create(self.getHref()).getPath())
                .endsWith("/orders/" + orderId);
        } finally {
            RequestContextHolder.resetRequestAttributes();
        }
    }
}
~~~

The example assumes `OrderController.one(UUID)` is mapped to `/orders/{id}`. `methodOn(...)` lets the link builder inspect the mapping and substitute path variables based on the controller method. The test asserts the `self` relation separately from the path so that a failure in one part is not masked by the other.

`WebMvcLinkBuilder` reads the base URI from the current request, so pure unit tests need to set up a request context before calling the builder. In a real application, the MockMvc integration tests shown later provide the request context naturally.

Unit tests are well suited for verifying standalone link-building rules. They do not replace HTTP tests because they do not verify the serializer, content negotiation, servlet context, or forwarded header handling.

## Testing href in a HAL response with MockMvc

For Spring MVC endpoints returning `EntityModel`, assert directly against the serialized response. Example controller:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

record OrderRepresentation(UUID id, String status) {}

interface OrderService {
    OrderRepresentation findRepresentation(UUID id);
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        OrderRepresentation body = orderService.findRepresentation(id);

        return EntityModel.of(
            body,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );
    }
}
~~~

The test verifies the media type, relation, and trailing part of the href:

~~~java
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
class OrderHrefTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsSelfHrefForRequestedOrder() throws Exception {
        UUID orderId = UUID.fromString(
            "f1d3a2c4-5b6e-4d7f-8a9b-0c1d2e3f4a5b");

        mockMvc.perform(get("/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/orders/" + orderId)));
    }
}
~~~

`EXISTING_ORDER_ID` or the UUID in the example needs to be prepared in a test fixture if the endpoint reads data from a repository. Use `endsWith` when the host, scheme, and port are determined by the test environment while the path is the contract under verification. If the application has a fixed base path, verify that prefix as well.

HAL places links inside `_links`, where each relation is usually a key. Therefore, JsonPath for HAL uses `$._links.self.href`. Do not use an expression like `$.links[?(@.rel == 'self')].href` from a different JSON representation for HAL responses.

## Testing a full absolute href

If the contract requires the server to publish absolute URIs, checking only the path is not enough. Parse the href into a `URI` and assert each component:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.net.URI;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MvcResult;

@Test
void publishesTheConfiguredPublicBaseUri() throws Exception {
    MvcResult result = mockMvc.perform(get("/orders/{id}", EXISTING_ORDER_ID)
            .with(request -> {
                request.setScheme("https");
                request.setServerName("api.example.test");
                request.setServerPort(443);
                return request;
            })
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andReturn();

    String body = result.getResponse().getContentAsString();
    String href = JsonPath.read(body, "$._links.self.href");
    URI uri = URI.create(href);

    assertThat(uri.isAbsolute()).isTrue();
    assertThat(uri.getScheme()).isEqualTo("https");
    assertThat(uri.getHost()).isEqualTo("api.example.test");
    assertThat(uri.getPath()).endsWith("/orders/" + EXISTING_ORDER_ID);
}
~~~

The example assumes the application builds absolute links from the request's scheme/host and does not enable configuration forcing HTTPS. If the application always runs behind an HTTPS proxy, the test should configure forwarded headers matching the infrastructure and verify the public scheme/host sent by the proxy. Do not trust an arbitrary client-supplied header in production; forwarded headers should only be processed when requests arrive from a trusted proxy.

If a test does not need to verify the host, do not hardcode `localhost`, random ports, or the test environment's scheme. Conversely, if the public base URI is a critical deployment contract, verify it in an integration test with the corresponding configuration.

## Using LinkDiscoverer to find href by relation

Spring HATEOAS provides `LinkDiscoverer` to locate a link by relation in a representation. For HAL, use `HalLinkDiscoverer`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

class HalLinkDiscovererTests {

    @Test
    void discoversSelfHrefFromHalDocument() {
        String document = """
            {
              "_links": {
                "self": {
                  "href": "https://api.example.test/orders/42"
                },
                "customer": {
                  "href": "https://api.example.test/customers/7"
                }
              }
            }
            """;

        LinkDiscoverer discoverer = new HalLinkDiscoverer();
        Link self = discoverer.findLinkWithRel("self", document);

        assertThat(self.getHref())
            .isEqualTo("https://api.example.test/orders/42");
    }
}
~~~

`LinkDiscoverer` decouples link lookup from a specific JSONPath structure. This is useful when you want to verify relations and hrefs using the Spring HATEOAS API. If the application supports multiple hypermedia media types, choose the `LinkDiscoverer` matching the media type under test.

In an application with `@EnableHypermediaSupport` enabled, Spring HATEOAS can automatically register `LinkDiscoverer` beans if JSONPath is on the classpath. You can inject `LinkDiscoverers` and look up the implementation by media type instead of instantiating `HalLinkDiscoverer` directly.

## Testing links with custom relations

For business relations, tests need to confirm both the right relation and the right endpoint:

~~~java
@Test
void exposesApproveLinkWithExpectedHref() throws Exception {
    mockMvc.perform(get("/orders/{id}", PENDING_ORDER_ID)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/approve-order'].href")
            .value(endsWith("/orders/" + PENDING_ORDER_ID + "/approval")));
}
~~~

In HAL, a full-URI custom relation is usually a key in `_links`; because the key contains `:` and `/`, use bracket notation in JsonPath. If the server compacts the relation with a CURIE, the key might be `acme:approve-order`; in that case, the test must verify both the `curies` link and the compacted relation.

Action links can depend on state:

~~~java
@Test
void doesNotExposeApproveLinkForCompletedOrder() throws Exception {
    mockMvc.perform(get("/orders/{id}", COMPLETED_ORDER_ID)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/approve-order']")
            .doesNotExist());
}
~~~

This test confirms that the server does not advertise an affordance when the action is unavailable. It does not replace endpoint authorization tests: clients can still send requests directly, so the controller or service must still check permissions and state.

## Testing path variables and URI encoding

Hrefs are often generated from controller mappings and `@PathVariable` values. Verify that the actual ID is inserted in the right place:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();

assertThat(URI.create(self.getHref()).getPath())
    .endsWith("/orders/" + orderId);
~~~

If a path variable contains special characters, do not concatenate strings manually to construct the href. The URI builder must encode values properly. Tests should use a value with spaces, `?`, or Unicode characters if the domain allows them in the path, then confirm that the href does not alter the path structure. The `/` character acts as a path segment separator; an encoded slash may also be rejected by servlet containers or reverse proxies, so only use it if the API and infrastructure explicitly support it.

For example, if the API allows `/` within a path segment, you must verify the encode/decode rules across the server, proxy, and client. Use `URI.getRawPath()` to inspect the encoded form on the wire; `URI.getPath()` returns the decoded path.

## Testing query parameters

Links to collections or search endpoints may include query parameters. Tests should verify that contract parameters are present and preserve their values:

~~~java
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

@Test
void keepsSearchParametersInSelfHref() throws Exception {
    mockMvc.perform(get("/orders")
            .param("status", "PENDING")
            .param("sort", "createdAt,desc")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href")
            .value(allOf(
                containsString("status=PENDING"),
                containsString("sort="))));
}
~~~

The example assumes the controller builds the self link from the current request and returns a HAL collection response. If query parameter ordering is not part of the contract, do not compare the entire href against a string with a fixed parameter order. Instead, parse the query string and assert each parameter name and value.

~~~java
URI selfUri = URI.create(selfHref);
MultiValueMap<String, String> query =
    UriComponentsBuilder.fromUri(selfUri).build().getQueryParams();

assertThat(query.getFirst("status")).isEqualTo("PENDING");
assertThat(query.getFirst("sort")).isEqualTo("createdAt,desc");
~~~

Relevant imports:

~~~java
import org.springframework.util.MultiValueMap;
import org.springframework.web.util.UriComponentsBuilder;
~~~

If a link contains a URI template rather than expanded values, check the template variables first. Do not expect a concrete query parameter to already be present when the server intentionally advertises template variables.

## Testing URI templates

A Spring HATEOAS `Link` can contain an RFC 6570 URI template. Example search link:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link search = Link.of(
    "/orders{?status,page,size}",
    LinkRelation.of("search")
);
~~~

Verify that the link is templated and contains the expected variables:

~~~java
assertThat(search.isTemplated()).isTrue();
assertThat(search.getVariableNames())
    .containsExactlyInAnyOrder("status", "page", "size");

Link expanded = search.expand(Map.of(
    "status", "PENDING",
    "page", 0,
    "size", 20
));

assertThat(expanded.getHref())
    .isEqualTo("/orders?status=PENDING&page=0&size=20");
~~~

In HAL, URI templates are usually serialized with the `templated: true` attribute:

~~~json
{
  "_links": {
    "search": {
      "href": "/orders{?status,page,size}",
      "templated": true
    }
  }
}
~~~

With MockMvc, you can verify both the href and the templated flag:

~~~java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value("/orders{?status,page,size}"));
~~~

Only assert variables that the client is allowed to supply. URI templates can be expanded according to RFC 6570 encoding rules; do not replace placeholders via manual string concatenation.

## Testing collection self and item self separately

A collection response can include self links at two levels:

- The outer `_links.self` identifies the collection or current view.
- `_embedded.orders[n]._links.self` identifies each individual item.

For example:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-42",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/orders?page=0"
    }
  }
}
~~~

Tests should assert at the proper level:

~~~java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(endsWith("/orders?page=0")))
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
        .value(endsWith("/orders/" + FIRST_ORDER_ID)));
~~~

Do not substitute the collection's self link for an item's self link. Clients need to know which URI reloads the entire view and which URI accesses a specific entity.

## Testing other Link attributes

Beyond href and rel, a Spring HATEOAS `Link` can carry RFC 8288 attributes such as `type`, `hreflang`, `title`, `name`, `profile`, or `deprecation`. If clients rely on these attributes, test them:

~~~java
Link link = Link.of("/orders/42")
    .withRel("order")
    .withTitle("Order details")
    .withType("application/hal+json");

assertThat(link.getTitle()).contains("Order details");
assertThat(link.getType()).contains("application/hal+json");
~~~

In a HAL response, these attributes can be serialized alongside href:

~~~json
{
  "_links": {
    "order": {
      "href": "/orders/42",
      "title": "Order details",
      "type": "application/hal+json"
    }
  }
}
~~~

There is no need to assert every attribute on every link. Only verify metadata that clients or the API contract actually use; tests should not become brittle over a presentational attribute that does not affect navigation.

## Testing href in WebFlux with WebTestClient

For reactive applications, `WebTestClient` can deserialize responses into Spring HATEOAS models. You need to apply `HypermediaWebTestClientConfigurer` so the test client understands hypermedia media types:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.server.core.TypeReferences;
import org.springframework.hateoas.config.HypermediaWebTestClientConfigurer;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveOrderHrefTests {

    @Autowired
    WebTestClient.Builder builder;

    @Autowired
    HypermediaWebTestClientConfigurer configurer;

    @Test
    void deserializesAndVerifiesSelfLink() {
        WebTestClient client = builder.apply(configurer).build();

        client.get()
            .uri("/orders/{id}", EXISTING_ORDER_ID)
            .accept(MediaTypes.HAL_JSON)
            .exchange()
            .expectStatus().isOk()
            .expectBody(new TypeReferences.EntityModelType<OrderRepresentation>() {})
            .consumeWith(result -> {
                EntityModel<OrderRepresentation> model =
                    result.getResponseBody();

                assertThat(model).isNotNull();
                assertThat(model.getRequiredLink("self").getHref())
                    .endsWith("/orders/" + EXISTING_ORDER_ID);
            });
    }
}
~~~

The example assumes the application uses Spring WebFlux and the endpoint returns an `EntityModel<OrderRepresentation>`. `WebTestClient` is immutable; capture the instance returned by `builder.apply(configurer).build()` to execute requests. If using Spring MVC, prefer MockMvc to test the actual running stack.

## Testing forwarded headers and public base URI

When an application runs behind a reverse proxy, absolute hrefs may be generated from the public scheme, host, and port forwarded by the proxy. If the filter or transformer is misconfigured, links might contain `http` instead of `https`, an internal host, or the container's port.

If the application enables `ForwardedHeaderFilter`, write an integration test using `Forwarded` or `X-Forwarded-*` headers matching your trusted proxy configuration. Verify the `scheme`, `host`, `port`, and context path of the href. Do not enable forwarded header processing in production if the application receives traffic directly from untrusted clients without a proxy layer controlling those headers.

A test that only sends a `Host` header does not prove that forwarded-header configuration works. Test the actual filter/transformer and the exact headers used by your real environment's proxy.

## Common pitfalls when testing href

- **Checking only that the link exists:** the href could have the wrong path, host, or query.
- **Hardcoding unstable host and port values:** tests fail across local, CI, and deployment environments even when routes are right.
- **Ignoring the relation:** a right href attached to the wrong relation prevents clients from finding it.
- **Comparing query strings by order:** two equivalent URIs may order parameters differently.
- **Confusing collection self and item self:** verifying the right URI at the wrong level in HAL.
- **Not checking templated:** the client assumes the href is ready to use while the server expects variable expansion.
- **Building expected URLs via string concatenation:** tests duplicate the same fragile assumptions as production code.
- **Unit testing only the link builder:** does not verify the serializer and real request context.
- **Using JSONPath for the wrong media type:** HAL uses `_links`, not the link structure of another representation.
- **Testing forwarded headers in the wrong environment:** sending a Host header without going through the filter that handles forwarded headers.

## Checklist for testing href

| Item | What to verify |
| --- | --- |
| Relation | Does the link have the exact relation the client looks for? |
| Path | Does the href have the right resource and path variables? |
| Query | Are required filters, sorts, and parameters preserved? |
| Encoding | Are special characters encoded into a valid URI? |
| Base URI | Are scheme, host, port, and context path right when required by the contract? |
| Template | Are `templated` and the variable list accurate? |
| Cardinality | Does the relation have one or multiple links as specified by the contract? |
| State | Does an action link appear only when the action is available? |
| Media type | Does the test send the right Accept header and check Content-Type? |
| Collection | Are the collection self and item self verified separately? |

Testing href in Spring HATEOAS requires verifying both the relation and the target URI. Use unit tests for `Link` construction rules, MockMvc or WebTestClient to check the actual representation, and `LinkDiscoverer` when you want to locate links by relation without coupling to JSONPath structure. Only assert the absolute host when it is part of the deployment contract; otherwise, focus on path, query, encoding, and templates so tests remain resilient across environment changes.

## References

- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – LinkDiscoverer](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/LinkDiscoverer.html)
- [Spring HATEOAS API – HalLinkDiscoverer](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalLinkDiscoverer.html)
- [Spring Framework – MockMvc testing](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 6570 – URI Template](https://www.rfc-editor.org/rfc/rfc6570.html)
