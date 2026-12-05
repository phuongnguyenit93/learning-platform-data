# Testing link builders

Spring HATEOAS link builders generate URIs and relations for links in representations. A link might look right in source code yet still be wrong at runtime: controller mappings can change, path variables can be placed incorrectly, query parameters can be dropped, or absolute URIs can contain a host unsuitable for the deployment environment. Therefore, testing link builders requires verifying the actual links appearing in HTTP responses.

With Spring MVC, a reliable approach is using `MockMvc` to invoke endpoints and inspect hypermedia responses. Unit tests for assemblers can complement this to verify relations and conditional link generation. Together, these two layers of testing catch issues in both representation logic and mapping-based URI construction.

## What needs to be tested

A link typically contains a relation (`rel`) and a target URI (`href`). With Spring HATEOAS, tests should focus on the following properties:

| Component | What to verify | Example |
|---|---|---|
| Relation | The link carries the expected relation | `self`, `customer`, `cancel` |
| Path | The URI reflects the controller mapping | `/api/orders/{id}` |
| Path variable | The identifier value is substituted properly | ID of the current order |
| Query parameter | Filters, sorting, and pagination are preserved properly | `status`, `page`, `size` |
| Media type | The response is serialized in the expected hypermedia format | `application/hal+json` |
| Business condition | Links only appear when actions are advertised | `cancel` is only present on pending orders |
| Environment URI | Scheme, host, context path, and proxy handling are accurate | `https://api.example.com/...` |

Avoid asserting only a single fixed full URL string in every test. Host, port, and context path can differ across developer machines, CI, and deployment environments. Usually you should assert the relation, path, and query parameters; only assert scheme/host when verifying that specific configuration.

## Setting up a sample endpoint and assembler

Suppose an API has an endpoint to read a single order and an endpoint to search orders:

```java
import java.util.UUID;
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> one(@PathVariable UUID id) {
        Order order = service.findRequired(id);
        return assembler.toModel(order);
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderResponse>> search(
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size
    ) {
        List<EntityModel<OrderResponse>> orders = service.search(status, page, size)
                .stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(
                orders,
                linkTo(methodOn(OrderController.class)
                        .search(status, page, size)).withSelfRel()
        );
    }
}
```

The assembler uses `WebMvcLinkBuilder` to build links from controller mappings:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        UUID id = order.getId();
        OrderResponse content = new OrderResponse(
                id,
                order.getStatus().name(),
                order.getTotal()
        );

        EntityModel<OrderResponse> model = EntityModel.of(
                content,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel"));
        }

        return model;
    }
}
```

In this example, `one(...)` and `cancel(...)` are controller methods referenced by the assembler. `methodOn(...)` creates references so Spring HATEOAS can read mappings and arguments; it does not execute endpoint business logic. The `Order`, `OrderResponse`, service types, and the rest of the controller are application components.

## Integration testing with MockMvc

`MockMvc` executes requests through Spring MVC inside a test context. Because the link builder is evaluated within an actual request and mapping context, this verifies both generated URIs and response serialization.

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;
import org.junit.jupiter.api.Test;

@SpringBootTest
@AutoConfigureMockMvc
class OrderLinkBuilderTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void detailResponseContainsCorrectSelfLink() throws Exception {
        UUID orderId = UUID.fromString("8a31f7a0-45a1-4a8c-9d9e-3b28e5f16d10");

        mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(orderId.toString()))
            .andExpect(jsonPath("$._links.self.href",
                    endsWith("/api/orders/" + orderId)));
    }
}
```

The test confirms the response uses HAL JSON, the body carries the matching ID, and the self link points to the order detail endpoint's path. The `endsWith(...)` matcher avoids coupling to the host and port supplied by the test environment.

If the application uses a context path such as `/store`, adjust the matcher to verify the path includes that context path. When the context path is configuration under test, you can parse the URI and assert the exact path portion rather than hardcoding the full absolute URL.

## Testing links with path variables

Path variables must be placed in the right positions of the URI. A test can verify both `self` and a related link:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href",
            endsWith("/api/orders/" + orderId)))
    .andExpect(jsonPath("$._links.customer.href",
            endsWith("/api/customers/" + customerId)));
```

This test applies when the assembler creates a `customer` link from the order's customer ID. If a URI contains characters requiring encoding, verify the URI is encoded properly per URI rules rather than comparing against an unencoded string. Using `URI` to inspect path/query helps tests distinguish URI structure from character representation.

## Testing query parameters

For search endpoints, the `self` link should reflect the parameters defining the result set. Example request:

```http
GET /api/orders?status=PENDING&page=0&size=20
Accept: application/hal+json
```

Testing with MockMvc:

```java
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;

mockMvc.perform(get("/api/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").value(
            allOf(
                    containsString("status=PENDING"),
                    containsString("page=0"),
                    containsString("size=20")
            )));
```

If the assembler builds links via `methodOn(OrderController.class).search(status, page, size)`, this test confirms those parameters appear in the URI. For query values containing spaces, `&`, `+`, or Unicode characters, parse the URI and inspect decoded query string values. Do not assume special characters appear as raw unencoded text inside `href`.

## Testing relations and conditional presence

Link builders construct URIs, while assemblers typically decide which links are added to the model. Response tests must verify both relations and business conditions.

For a pending order:

```java
mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For a delivered order:

```java
mockMvc.perform(get("/api/orders/{id}", deliveredOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

These two tests protect the hypermedia contract: the `cancel` relation appears when the operation is advertised and is absent when the state no longer allows it. The `cancel` endpoint must still validate permissions and state when receiving requests; link presence is not an authorization mechanism.

## Testing link builders inside assemblers

Unit tests can be written for assemblers to verify that relations are added to the model based on state. For example, using a pre-constructed domain object:

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@BeforeEach
void bindRequestContext() {
    MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/orders");
    request.setScheme("http");
    request.setServerName("localhost");
    request.setServerPort(8080);
    RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(request));
}

@AfterEach
void clearRequestContext() {
    RequestContextHolder.resetRequestAttributes();
}

@Test
void assemblerAddsCancelLinkForPendingOrder() {
    Order order = new Order(
            orderId,
            OrderStatus.PENDING,
            new BigDecimal("1250000")
    );

    EntityModel<OrderResponse> model = assembler.toModel(order);

    assertTrue(model.hasLink(IanaLinkRelations.SELF));
    assertTrue(model.hasLink("cancel"));
}

@Test
void assemblerOmitsCancelLinkForShippedOrder() {
    Order order = new Order(
            orderId,
            OrderStatus.SHIPPED,
            new BigDecimal("1250000")
    );

    EntityModel<OrderResponse> model = assembler.toModel(order);

    assertTrue(model.hasLink(IanaLinkRelations.SELF));
    assertFalse(model.hasLink("cancel"));
}
```

In the test class, `assembler` and `orderId` are initialized beforehand. `RequestContextHolder` is bound to a mock servlet request so `WebMvcLinkBuilder` has context to build URIs; `@AfterEach` clears the context to avoid leaking state across tests. These unit tests verify model construction and link relation logic. To confirm that final URIs accurately reflect mappings and serialization, at least one MVC test like the ones above is still needed.

If an assembler invokes `WebMvcLinkBuilder` outside a request context, how request context is set up in unit tests can depend on Spring version and MVC configuration. When the goal is verifying final URIs, `MockMvc` is usually simpler and closer to runtime behavior.

## Testing pagination links

When using `PagedResourcesAssembler`, verify that navigation links match the current page. On the first page, `self`, `next`, and `last` are typically present; middle pages can include `prev` and `next`; the final page can include `prev` and `first`.

Example testing the first page:

```java
mockMvc.perform(get("/api/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.last.href").exists())
    .andExpect(jsonPath("$.page.number").value(0));
```

Link presence depends on total page count and page position. Create test data with enough items to span multiple pages; with only a single page, `next` and `last` may not appear. Also test the last page to ensure the `next` link is omitted when no subsequent page exists.

## Testing URIs with context paths or reverse proxies

In deployment, an application may run under a context path or behind a reverse proxy. Links generated from requests must reflect the public URI used by clients.

With proxy configurations, test these scenarios:

- The public scheme is `https` even though the proxy-to-app internal connection uses HTTP.
- The host and port in links match the configured public address.
- The context path or gateway-managed prefix is preserved properly.
- `Forwarded` or `X-Forwarded-*` headers are only trusted when requests originate from trusted proxies.

You can send forwarded headers in MockMvc if the application has `ForwardedHeaderFilter` or the corresponding forwarded header handling configured. Tests must mirror actual deployment configuration; merely adding headers to a test request does not enable forwarded header processing in the application.

## Testing that links are followable

A well-formatted link can still point to a nonexistent endpoint. You can write a two-step test: call the source endpoint, read `href`, and then call the target URI in a test request.

```java
import java.net.URI;

import com.jayway.jsonpath.JsonPath;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

MvcResult result = mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

String href = JsonPath.read(
        result.getResponse().getContentAsString(),
        "$._links.self.href"
);

URI selfUri = URI.create(href);
String pathAndQuery = selfUri.getRawPath();
if (selfUri.getRawQuery() != null) {
    pathAndQuery += "?" + selfUri.getRawQuery();
}

mockMvc.perform(get(pathAndQuery).accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk());
```

This snippet illustrates a self link whose host belongs to the test server. If the URI includes a context path, ensure the MockMvc request is sent with that corresponding context path. For links pointing to external systems, do not make network calls in unit tests; verify the relation, URI, and target contract in appropriate tests.

## Common Mistakes when testing link builders

| Mistake | Why it falls short | Fix |
|---|---|---|
| Only asserting the response has `_links` | Does not verify whether relations and URIs are accurate | Assert each key `rel` and `href` |
| Comparing the entire absolute URL | Tests break easily due to differing host/port across environments | Parse the URI and assert path/query; assert host when needed |
| Unit-testing only the assembler | Does not verify HTTP mapping and serialization | Add MockMvc integration tests |
| Testing only the first page with one page of data | Cannot verify `next` and `last` | Seed multiple pages and test first/middle/last |
| Ignoring query encoding | Special characters can corrupt links | Parse URIs and verify decoded queries |
| Sending forwarded headers when the app does not process them | Test results do not reflect proxy behavior | Configure the filter/strategy before testing |
| Only asserting that a link exists | The link could point to the wrong endpoint | Follow links in internal tests or verify target routes |

## Checklist for testing link builders

1. Verify relations of required links such as `self` and business action links.
2. Verify paths generated from controller mappings and accurate path variables.
3. Verify query parameters are preserved and encoded properly.
4. Verify hypermedia media types and `_links` structure.
5. Test conditional links based on business state.
6. Test pagination links on first, middle, and last pages.
7. Test context path, scheme, and host when running with a proxy or gateway.
8. Verify key internal links resolve to working endpoints.

## Conclusion

Testing link builders requires verifying the relation, URI, query parameters, and presence conditions of every link in responses. Unit tests validate assembler logic; MockMvc verifies controller mappings, request context, and HAL serialization. By also testing pagination, context paths, and forwarded headers under realistic configurations, development teams can catch navigation bugs early and keep the hypermedia contract stable as the API evolves.
