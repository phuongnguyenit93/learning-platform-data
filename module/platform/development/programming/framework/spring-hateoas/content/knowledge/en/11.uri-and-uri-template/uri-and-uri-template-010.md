# Testing URIs

In Spring HATEOAS, URIs are generated from controller mappings and placed into `Link` objects so clients can navigate between resources. When mappings, path variables, query parameters, context paths, or reverse proxy configurations change, links in the response can change as well. Therefore, testing URIs is an essential part of protecting the hypermedia contract.

A solid test suite verifies that URIs point to the right resources, relations are attached properly, URI templates declare the right variables, and expanding templates encodes values validly. For links built from controller mappings, tests must also catch route changes that break links or drop query parameters. This lesson presents how to test `Link`, `UriTemplate`, `WebMvcLinkBuilder`, HAL responses, and deployment scenarios with context paths or reverse proxies.

## 1. Goals of URI Testing

URIs in a hypermedia API may be constructed manually, generated from controller mappings, or contain template variables. Each case requires checking a distinct set of properties.

| Target Under Test | What to Verify |
|---|---|
| Regular link | Valid href and correct relation |
| Self link | URI points to the current resource itself |
| Link to related resource | Path and relation accurately reflect the business relationship |
| URI with path variable | Identifier value is placed in the right position and properly encoded |
| URI template | Has the right variable names, variable types, and can be expanded |
| Query parameter | Names, values, and multi-value representation match the contract |
| Link from controller mapping | URI follows current mapping without broken hardcoding |
| URI in HAL response | Client receives the expected href, rel, and metadata |
| URI behind proxy/context path | Scheme, host, port, and base path reflect the public address |

Do not assert only a single absolute URI string in every case. Host, scheme, port, and context path can differ between test, staging, and production environments. Identify which parts belong to the fixed contract and which depend on the environment, and write assertions accordingly.

## 2. Testing Link Directly

Spring HATEOAS provides `Link` as a value object. You can test `href`, relation, and `templated` status without starting a web server.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

import static org.assertj.core.api.Assertions.assertThat;

class LinkTest {

    @Test
    void createsSelfLink() {
        Link link = Link.of(
            "/orders/ORD-42",
            IanaLinkRelations.SELF
        );

        assertThat(link.getHref()).isEqualTo("/orders/ORD-42");
        assertThat(link.getRel()).isEqualTo(IanaLinkRelations.SELF);
        assertThat(link.isTemplated()).isFalse();
    }
}
~~~

This test verifies three basic properties:

- `href` points to the expected URI.
- `rel` is the `self` relation.
- The link does not contain a URI template.

For custom relations, you can assert against `LinkRelation`:

~~~java
Link link = Link.of(
    "/customers/CUS-7",
    "customer"
);

assertThat(link.getRel().value()).isEqualTo("customer");
assertThat(link.getHref()).isEqualTo("/customers/CUS-7");
~~~

When testing relations, verify both the relation and `href`. A valid URI attached to the wrong relation can still cause clients to navigate semantically wrong.

## 3. Testing URI Templates

A URI template is a URI pattern containing variables that must be substituted before sending a request. Spring HATEOAS provides `UriTemplate` to create, inspect, and expand URI patterns.

Example of a pattern with path variables and query variables:

~~~java
import org.springframework.hateoas.UriTemplate;

UriTemplate template =
    UriTemplate.of("/orders/{id}{?projection,page}");

assertThat(template.getVariableNames())
    .containsExactly("id", "projection", "page");
~~~

`getVariableNames()` returns the variables discovered in the template. Testing this list helps catch accidental variable renames or dropped variables in the URI.

You can check whether a string is a URI template using `UriTemplate.isTemplate(...)`:

~~~java
assertThat(UriTemplate.isTemplate("/orders/{id}")).isTrue();
assertThat(UriTemplate.isTemplate("/orders/ORD-42")).isFalse();
~~~

If the API uses `Link` instead of working directly with `UriTemplate`, you can check the corresponding properties on `Link`:

~~~java
Link search = Link.of("/orders{?status,page}", "search");

assertThat(search.isTemplated()).isTrue();
assertThat(search.getVariableNames())
    .containsExactly("status", "page");
~~~

Test template variables by name and meaning. Avoid asserting only raw template strings across all tests if variable ordering is not part of the API contract.

## 4. Testing URI Template Expansion

A template is only useful when clients can substitute variables to build the final URI. `UriTemplate.expand(...)` accepts values in variable order or a `Map` keyed by variable name.

~~~java
import java.net.URI;
import java.util.Map;

UriTemplate template =
    UriTemplate.of("/orders/{id}{?projection,page}");

URI expanded = template.expand(Map.of(
    "id", "ORD-42",
    "projection", "summary",
    "page", 2
));

assertThat(expanded.getPath()).isEqualTo("/orders/ORD-42");
assertThat(expanded.getQuery())
    .contains("projection=summary")
    .contains("page=2");
~~~

Using a `Map` keeps tests independent of argument ordering in the call. When a template has many variables, this is easier to read and reduces the risk of misassigning values.

You can also test `Link.expand(...)`:

~~~java
Link templateLink = Link.of(
    "/orders{?status,page}",
    "search"
);

Link expandedLink = templateLink.expand(Map.of(
    "status", "PROCESSING",
    "page", 2
));

assertThat(expandedLink.isTemplated()).isFalse();
assertThat(expandedLink.getHref())
    .contains("status=PROCESSING")
    .contains("page=2");
assertThat(expandedLink.getRel()).isEqualTo(templateLink.getRel());
~~~

Once all required variables are expanded, the resulting link is no longer an unexpanded template. Its relation must remain unchanged because substituting URI values does not alter the link's semantics.

If a query variable is optional and omitted, the template can omit that variable from the resulting URI. Write tests for both the presence and absence of optional variables to confirm the behavior expected by clients.

## 5. Testing Encoding of Path Variables and Query Parameters

Values passed into a URI may contain spaces, non-ASCII characters, plus signs, slashes, or reserved characters. Manual string concatenation easily creates malformed URIs or alters the meaning of values.

Use `UriTemplate` to test path variable encoding:

~~~java
URI uri = UriTemplate.of("/orders/{id}")
    .expand(Map.of("id", "ORD 42"));

assertThat(uri.getRawPath()).contains("ORD%2042");
~~~

`getRawPath()` returns the path in encoded form. If a test uses `getPath()`, `URI` may return the decoded value; choose the getter that matches what you want to assert.

For query parameters, assert the value after parsing the query or inspect the raw query when verifying encoding:

~~~java
URI uri = UriTemplate.of("/orders{?keyword}")
    .expand(Map.of("keyword", "new order"));

assertThat(uri.getRawQuery()).isNotBlank();
assertThat(uri.getRawQuery()).contains("keyword=");
~~~

Do not assume every character is encoded identically in paths and queries. Verify behavior against URI standards and the application's contract. In particular, plus signs can carry different meanings depending on how queries are decoded; tests should assert the final value received by the controller when encoding is critical to the use case.

For collection-valued query parameters, Spring MVC can represent multiple values as repeated parameter names or comma-separated values. Rendering depends on configuration and annotations such as `@NonComposite`. If the endpoint supports value lists, test both link generation and server-side query parsing.

## 6. Testing URIs Generated by WebMvcLinkBuilder

`WebMvcLinkBuilder` creates links based on controller mappings. While this reduces reliance on manually written URLs, tests are still necessary to ensure links point to the right mappings.

Example controller:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        // Return order representation
    }

    @GetMapping
    CollectionModel<EntityModel<OrderRepresentation>> search(
            @RequestParam(required = false) String status,
            @RequestParam(required = false) Integer page) {
        // Return collection according to filters
    }
}
~~~

Test creating a `self` link from the method mapping:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

class OrderLinkTest {

    @Test
    void createsLinkFromControllerMapping() {
        UUID id = UUID.fromString(
            "7f2d8a6e-3f16-4f41-9a73-1f0b4e6c9a20"
        );

        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/orders");
        request.setScheme("https");
        request.setServerName("api.example.test");
        request.setServerPort(443);
        RequestContextHolder.setRequestAttributes(
            new ServletRequestAttributes(request)
        );

        try {
            Link link = linkTo(
                methodOn(OrderController.class).one(id)
            ).withSelfRel();

            assertThat(link.getRel()).isEqualTo(IanaLinkRelations.SELF);
            assertThat(link.getHref()).endsWith("/orders/" + id);
        } finally {
            RequestContextHolder.resetRequestAttributes();
        }
    }
}
~~~

`methodOn(...)` creates a proxy that records the controller invocation so Spring HATEOAS can inspect the mapping and URI parameters. It does not execute the method's business logic. `LinkBuilder` uses the mapping to build `href`.

The test uses `endsWith(...)` so it does not lock in scheme, host, and port when the request context varies. If the base URI is a mandatory part of the contract in the deployment environment, write a separate integration test to assert the full URI.

Note: when using `methodOn(...)`, arguments are normally ignored except those used as path variables. Request parameters are handled via mapping metadata to generate URI templates. Therefore, template tests should verify the generated variable names rather than passing values to `methodOn` and expecting all arguments to become hardcoded values in `href`.

## 7. Testing Query Templates Generated from Controllers

A search endpoint typically has optional query parameters. Links to this endpoint can advertise a template so clients can supply values themselves.

Example of building a search link:

~~~java
Link search = linkTo(
    methodOn(OrderController.class).search(null, null)
).withRel("search");

assertThat(search.isTemplated()).isTrue();
assertThat(search.getVariableNames())
    .contains("status", "page");
~~~

Building links with `WebMvcLinkBuilder` must run inside a request context, just like when a controller handles a request. In unit tests, configure `MockHttpServletRequest` and `RequestContextHolder` as shown in the previous section; in integration tests, perform requests through `MockMvc` so Spring sets up the context automatically.

Tests should verify:

1. The link is marked as templated.
2. Variable names match the query parameters advertised by the API.
3. No extraneous variables are introduced by mapping changes.
4. Expanding the template produces a query string accepted by the endpoint.
5. Optional values are omitted or retained according to the rules.

You can expand and verify:

~~~java
Link expanded = search.expand(Map.of(
    "status", "PROCESSING",
    "page", 2
));

URI uri = URI.create(expanded.getHref());

assertThat(uri.getQuery())
    .contains("status=PROCESSING")
    .contains("page=2");
~~~

If the test needs to confirm that the server actually receives the query, send the expanded URI through `MockMvc` and verify the filtered results or service arguments. This acts as an integration test complementing template creation tests.

## 8. Testing URIs in HAL Responses with MockMvc

Testing `Link` objects verifies link-building logic at the Java level. `MockMvc` tests the HTTP response after the controller, assembler, serializer, and content negotiation work together.

Example:

~~~java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href",
        endsWith("/orders/" + orderId)))
    .andExpect(jsonPath("$._links.orders.href").exists());
~~~

For template links, you can assert the `templated` metadata and `href`:

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href").exists());
~~~

If the serializer and relation provider have specific configurations, tests can assert exact relation names in JSON. Treat relation names, link presence, and URI structure as part of the API contract.

Do not merely assert that the response contains a `_links` property. A response with `_links` that lacks `self` or uses the wrong relation still fails hypermedia navigation goals.

## 9. Testing Base URIs, Context Paths, and Reverse Proxies

`WebMvcLinkBuilder` obtains base URI information from the current request. Thus links may include the request's scheme, host, port, and context path. In production, the application may run behind a reverse proxy or API gateway; internal addresses may differ from the addresses accessed by clients.

Cases to test:

- HTTP and HTTPS: links carry the scheme matching the request or proxy configuration.
- Host: `href` uses the public host when deployed behind a gateway.
- Port: default and non-default ports are handled properly.
- Context path: application runs under a prefix such as `/shop` or `/api`.
- Forwarded headers: `X-Forwarded-Host`, `X-Forwarded-Proto`, or `Forwarded` are processed according to trusted proxy configuration.
- Nested mappings: path variables are appended properly after the context path.

With `MockMvc`, you can test links within the application's request context. Example:

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").value(
        org.hamcrest.Matchers.endsWith("/orders/" + orderId)
    ));
~~~

If the application uses a context path or proxy headers, configure them in the test setup and assert the corresponding URI components. Do not add forwarded headers arbitrarily to every test; tests should accurately simulate the proxy configuration of the deployment environment.

Spring WebFlux uses a reactive request context and `WebFluxLinkBuilder`. If endpoints run on WebFlux, use `WebTestClient` and `WebFluxLinkBuilder` to test links; do not use `WebMvcLinkBuilder` just to reuse an MVC test.

## 10. Testing URIs in Spring WebFlux

With WebFlux, controllers return `Mono` or `Flux` and links can be created with `WebFluxLinkBuilder`. `WebTestClient` verifies HTTP responses and HAL JSON.

Example:

~~~java
webTestClient.get()
    .uri("/orders/{id}", orderId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectHeader()
        .contentTypeCompatibleWith(MediaTypes.HAL_JSON)
    .expectBody()
    .jsonPath("$._links.self.href").exists()
    .jsonPath("$._links.orders.href").exists();
~~~

If you need to inspect the body as a representation model rather than JSONPath, apply `HypermediaWebTestClientConfigurer` to `WebTestClient`. Then use `TypeReferences.EntityModelType` or `CollectionModelType` to decode the response into Spring HATEOAS types.

Example configuration:

~~~java
WebTestClient client = builder
    .apply(hypermediaConfigurer)
    .build();

client.get()
    .uri("/orders/{id}", orderId)
    .exchange()
    .expectStatus().isOk()
    .expectBody(new TypeReferences.EntityModelType<OrderRepresentation>() {})
    .consumeWith(result -> {
        EntityModel<OrderRepresentation> model = result.getResponseBody();

        assertThat(model).isNotNull();
        assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
    });
~~~

`WebTestClient` is an immutable value type. Calling `apply(...)` on the builder produces a configured client; if mutating an existing client, keep the returned mutated client rather than assuming the old instance updated itself.

In WebFlux, link creation should happen inside the reactive pipeline or use an explicit `ServerWebExchange` when needed. Integration tests should verify that links are generated with the right request context, especially when the application runs behind a proxy.

## 11. Regression Testing When Mappings Change

One benefit of creating links from controller mappings is that URIs are not manually duplicated across many places. However, when a mapping changes, tests must detect whether that change affects the client contract.

For example, an old route:

~~~java
@GetMapping("/orders/{id}")
~~~

is changed to:

~~~java
@GetMapping("/sales/orders/{id}")
~~~

If the contract allows URI changes and clients follow the `self` link, tests should verify that `self` points to the new route. If a specific client still depends on the old route, that change may be a breaking change requiring versioning or redirection.

Organize tests into two groups:

- **Link structure tests**: relations `self`, `customer`, `orders`, `cancel` exist under the right conditions.
- **URI mapping tests**: `href` ends with or matches the path advertised by the current mapping.

When changing a mapping, update tests based on the API contract decision. Do not mechanically change assertions just to make tests pass; first verify whether the new URI is compatible with clients.

## 12. Common Pitfalls When Testing URIs

| Pitfall | Consequence | Fix |
|---|---|---|
| Comparing absolute host and port in every unit test | Tests become environment-dependent | Assert paths or isolate base URI tests |
| Checking only `href` while ignoring `rel` | Link may point to the right URI with the wrong semantics | Assert both `href` and relation |
| Not checking template variable names | Clients cannot expand templates per contract | Assert `getVariableNames()` |
| Using `URI.create()` directly on templates with curly braces | URI parser may reject unexpanded template characters | Expand template before parsing URI |
| Concatenating strings to assert URIs | Tests duplicate URI-building logic and can mask bugs | Use `UriTemplate` or a link builder |
| Ignoring encoding | Values with special characters break URIs | Assert raw path/query and value received by server |
| Testing only `Link` objects | Misses serializer or content negotiation bugs | Add HTTP tests with `MockMvc`/`WebTestClient` |
| Not testing context paths/proxies | Production links may expose internal addresses | Write integration tests matching deployment config |
| Using the wrong builder between MVC and WebFlux | Links fail to pick up the request context | Choose the builder matching the web stack |

## 13. Checklist for a URI Test Suite

Before completing a hypermedia endpoint, verify:

1. The `self` link has relation `self` and an `href` pointing to the right resource.
2. Links to related resources have the expected relations and paths.
3. Path variables are placed in the right positions and validly encoded.
4. Query templates include all variable names meant to be published.
5. Expanding templates yields valid URIs and preserves the relation.
6. Optional query parameters and multi-value parameters are handled properly.
7. HAL responses advertise `href` and relations per the contract.
8. Context paths, schemes, hosts, and proxy headers are tested when used.
9. Mapping changes are caught by regression tests.
10. MVC uses `MockMvc`/`WebMvcLinkBuilder`; WebFlux uses `WebTestClient`/`WebFluxLinkBuilder`.

Testing URIs protects the navigation layer of a REST API, where clients depend on server-published links to discover resources. Combining unit tests for `Link` and `UriTemplate` with integration tests for controllers and HAL responses catches both URI construction errors and serialization bugs. When tests focus on relations, paths, template variables, and request context, the hypermedia contract can evolve cleanly without forcing clients to guess URL structures.

## References

- [Spring HATEOAS Reference Documentation – URI templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [UriTemplate API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/UriTemplate.html)
- [Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [WebFluxLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.html)
- [URI Template – RFC 6570](https://www.rfc-editor.org/rfc/rfc6570)
