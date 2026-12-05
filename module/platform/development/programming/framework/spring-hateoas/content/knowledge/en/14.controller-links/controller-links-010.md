# Keeping Links Free from Hardcoding

In a REST API, clients should obtain URIs from hypermedia links published by the server. On the server side, internal links should be generated from controller mappings instead of repeating path strings in assemblers or services. Spring HATEOAS supports this via `linkTo(...)` and `methodOn(...)`: the application describes the controller method along with arguments, and the library reads Spring MVC mappings and builds the corresponding URI.

For example, when multiple places in an application manually build the path `"/orders/" + id`, changing the mapping from `/orders/{id}` to `/api/orders/{id}` requires finding and updating every duplicated string. If links are built from controller mappings, you only update the mapping in one place; links generated from the new mapping automatically follow that change.

This lesson explains how to eliminate hardcoded URIs from hypermedia generation, organize links inside `RepresentationModelAssembler`, handle path variables and query parameters, distinguish internal URIs from external links, and write tests to catch links drifting from controllers.

After this lesson, you will be able to:

- Identify duplicated URI strings and the risks when routes change.
- Use `linkTo(Controller.class)` for controller-level mappings.
- Use `linkTo(methodOn(Controller.class).method(args))` for specific endpoints.
- Build self, collection, and action links from Spring MVC mappings.
- Centralize link-building logic in an assembler for consistent responses.
- Keep query parameters, path variables, and context paths accurate.
- Handle links to external systems via configuration instead of assuming they belong to internal controllers.
- Test hrefs and relations to protect the hypermedia contract.

## 1. The Problem with Hardcoded URIs

Suppose an order management application has a controller:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public OrderRepresentation one(@PathVariable("id") UUID id) {
        // ...
    }
}
~~~

An assembler might concatenate the URI manually:

~~~java
String href = "/orders/" + order.getId();
Link self = Link.of(href).withSelfRel();
~~~

This snippet works while the route is `/orders/{id}`. However, the path is already defined on the controller and then duplicated in the assembler. If additional services, mappers, or other controllers also concatenate the same path, the application ends up with multiple sources of truth for a single route.

Common issues that arise:

- Routes change while some old strings remain un-updated.
- Endpoints adopt a different prefix, such as `/api/v2`, while assemblers still emit the old path.
- Path variables are concatenated incorrectly or lack URL encoding.
- Self links and action links become inconsistent across responses.
- Tests verify data payloads without catching hrefs pointing to endpoints that no longer exist.

The problem is not that string URIs are always wrong. A fixed URI can make sense when it identifies an external resource or an environment-configured endpoint. The risk arises when an internal path managed by a controller gets duplicated as multiple hardcoded strings.

## 2. Using Controller Mappings as the Source for Link Creation

Spring HATEOAS provides `WebMvcLinkBuilder` to build links from Spring MVC mappings.

Two commonly used methods:

- `linkTo(...)` creates a link builder from a controller class or method mapping.
- `methodOn(...)` describes an invocation on a controller method and its arguments.

Static imports:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

### 2.1. Linking to a Controller-Level Mapping

When linking to a controller's collection or entry point, you can use the controller class:

~~~java
Link orders = linkTo(OrderController.class)
    .withRel(IanaLinkRelations.COLLECTION);
~~~

If the controller has a class-level mapping:

~~~java
@RequestMapping("/orders")
public class OrderController {
    // ...
}
~~~

the link is built from that mapping in the current request context. This works well when the class-level mapping itself is the collection URI the API wants to expose.

If the controller has a class-level path variable, such as `/customers/{customerId}/orders`, passing the class alone may not suffice to populate the variable value. When a concrete URI is needed, use a parameterized method mapping with `methodOn(...)`.

### 2.2. Linking to a Specific Method

Common pattern for creating a self link:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();
~~~

Spring HATEOAS combines:

1. The class-level mapping of `OrderController`.
2. The method-level mapping of `one(...)`.
3. The `orderId` value passed into the simulated call.

If the route changes from `/orders/{id}` to `/api/orders/{id}`, links are generated from the new mapping once the controller is updated. The assembler does not need to know or store that path string.

`methodOn(...)` does not invoke the controller method to execute business logic. It creates a proxy and records the method and arguments so Spring HATEOAS can analyze the mapping. Do not place data writes or side effects inside this expression.

## 3. Refactoring from String Concatenation to linkTo

Compare two ways of building links to the same order.

**Manual URI concatenation**

~~~java
Link self = Link.of(
    "/orders/" + order.getId()
).withSelfRel();

Link cancel = Link.of(
    "/orders/" + order.getId() + "/cancellation"
).withRel("cancel");
~~~

The `/orders` path and `/{id}/cancellation` structure are duplicated in link-building code.

**Using controller mappings**

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();

Link cancel = linkTo(
    methodOn(OrderController.class).cancel(order.getId())
).withRel("cancel");
~~~

Both links are generated from the mappings of the `one` and `cancel` methods. When routes change, the controller mapping is the single place to update.

### 3.1. Required Mappings on Controller Methods

Complete example:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(
            @PathVariable("id") UUID id) {
        // ...
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(
            @PathVariable("id") UUID id) {
        // ...
    }
}
~~~

The `@GetMapping` and `@PostMapping` annotations define the routes that the link builder reads. Parameter types/positions in `methodOn` must match the Java signature; the name in `@PathVariable("id")` explicitly identifies the placeholder to fill.

A basic link contains a relation and an href. The `cancel` relation conveys business meaning; the href points to the endpoint. Clients still need to follow the endpoint's HTTP contract, which in this example is POST. If you need to describe the method, content type, or body structure for clients, add affordances and an appropriate hypermedia format.

## 4. Centralizing Link Creation in an Assembler

If multiple endpoints return the same resource type, build links in a shared assembler. This prevents each controller from constructing a slightly different URI variant.

Suppose the API exposes a DTO:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

The assembler converts the domain object into an `EntityModel`:

~~~java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        UUID id = order.getId();

        EntityModel<OrderRepresentation> model = EntityModel.of(
            new OrderRepresentation(
                id,
                order.getStatus().name(),
                order.getTotal()
            ),
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
            linkTo(OrderController.class)
                .withRel(IanaLinkRelations.COLLECTION)
        );

        if (order.canBeCancelled()) {
            model.add(
                linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel")
            );
        }

        return model;
    }
}
~~~

The assembler has three responsibilities:

- Convert domain data into the public DTO.
- Build self and collection links from controller mappings.
- Add business action links when the resource's state permits.

The `cancel` link is built from the mapping of `cancel(...)`. The `canBeCancelled()` condition decides whether the action is advertised in the current representation.

### 4.1. Controller Using the Assembler

The controller returns the representation built by the assembler:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService service,
            OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(
            @PathVariable("id") UUID id) {
        return assembler.toModel(service.getRequired(id));
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        return assembler.toCollectionModel(service.findAll())
            .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(
            @PathVariable("id") UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

Key imports:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

The `Order` and `OrderService` types are illustrative domain components. In a real project, replace them with the corresponding model and service. The controller coordinates HTTP, the service executes business logic, and the assembler builds representations.

### 4.2. CollectionModel Should Also Derive Links from Mappings

The collection's self link can be built from the `all()` method:

~~~java
CollectionModel<EntityModel<OrderRepresentation>> result =
    assembler.toCollectionModel(service.findAll())
        .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
~~~

If the controller changes its collection mapping, the self link updates accordingly. When a collection supports filtering, sorting, or pagination, the method signature should accept those parameters and the `methodOn(...)` call must pass the current values.

With Spring Data pagination, `PagedResourcesAssembler` is usually a better fit than building each page link manually. It can generate navigation links based on the current request and `Page` metadata.

## 5. Avoiding Hardcoded Query Parameters

Hardcoded URIs can also appear in query strings:

~~~java
String href = "/orders?status=" + status + "&sort=" + sort;
~~~

This approach is error-prone when values contain special characters, when query parameter names change, or when new filters are added.

Endpoint declaration:

~~~java
@GetMapping("/search")
public CollectionModel<EntityModel<OrderRepresentation>> search(
        @RequestParam(name = "status", required = false) String status,
        @RequestParam(name = "sort", defaultValue = "createdAt") String sort) {
    // ...
}
~~~

Building links from the mapping and parameters:

~~~java
Link search = linkTo(
    methodOn(OrderController.class).search(status, sort)
).withRel("search");
~~~

Import for query parameters:

~~~java
import org.springframework.web.bind.annotation.RequestParam;
~~~

Spring HATEOAS reads `@RequestParam` and places values into the query string. The URI is generated according to the actual mapping, reducing parameter name duplication and manual encoding.

### 5.1. Preserving Filter and Sort in the Self Link

If the response represents a filtered collection, the self link must accurately reflect those criteria:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).search("OPEN", "createdAt")
).withSelfRel();
~~~

Do not create a self link pointing to the default collection when the response holds a filtered result set. For next links, preserve active filter and sort parameters. Clients follow the href as-is instead of manually appending query parameters.

### 5.2. Pagination

For a controller accepting `Pageable`, you can use:

This is a variant of the `all()` method in section 4.1: using a signature with `Pageable` and returning `PagedModel` instead of the unpaginated collection version. Within the same controller, declare only one handler for the same route and HTTP method unless mapping conditions distinguish them clearly.

~~~java
@GetMapping
public PagedModel<EntityModel<OrderRepresentation>> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = service.findAll(pageable);
    return pagedAssembler.toModel(page, assembler);
}
~~~

Pagination-related types:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;
~~~

`PagedResourcesAssembler` builds first, prev, next, and last links from the request and page results. This avoids hardcoding `?page=...` and reduces the risk of losing sort or filter parameters when clients change pages.

## 6. Using Stable Relations, Not Confusing Relations with URIs

Eliminating hardcoded URIs does not mean ignoring relations. A relation tells what a link means; an href is the address generated from a mapping.

Example:

~~~java
model.add(
    linkTo(methodOn(OrderController.class).one(id))
        .withSelfRel()
);

model.add(
    linkTo(OrderController.class)
        .withRel(IanaLinkRelations.COLLECTION)
);

model.add(
    linkTo(methodOn(OrderController.class).cancel(id))
        .withRel("cancel")
);
~~~

Relations in the example:

| Relation | Meaning |
|---|---|
| `self` | The current order |
| `collection` | The collection containing the order |
| `cancel` | Entry point to request order cancellation |

`self` and `collection` can use standard constants from `IanaLinkRelations`. Business relations like `cancel` should be clearly defined in the API contract. You can centralize custom relations as constants in a dedicated class to avoid typos:

~~~java
public final class OrderRelations {

    public static final String CANCEL = "cancel";

    private OrderRelations() {
    }
}
~~~

Then:

~~~java
model.add(
    linkTo(methodOn(OrderController.class).cancel(id))
        .withRel(OrderRelations.CANCEL)
);
~~~

Relation constants prevent repeating relation names. They do not replace generating hrefs from controller mappings.

Clients should look up links by relation and use the href provided by the server. Clients should not concatenate `/orders/` with an ID or infer the cancel endpoint from order status.

## 7. Internal URIs and Links to External Systems

`linkTo(methodOn(...))` is suited for endpoints belonging to the current Spring MVC application. Not every link belongs to an internal controller.

For example, an order may link to a supplier's support page or an external payment service. For this kind of link, the URI can be sourced from configuration:

~~~yaml
integration:
  payment:
    status-uri: https://payments.example.com/status
~~~

Read the configuration into a properties class and create the link:

~~~java
Link paymentStatus = Link.of(
    paymentProperties.statusUri()
).withRel("payment-status");
~~~

Do not hardcode environment-specific URLs in assemblers. Use configuration for external domains, since addresses can differ across local, staging, and production.

Distinguish between:

- Internal Spring MVC routes: build from `linkTo(methodOn(...))`.
- Internal controller-level entry points: build from `linkTo(Controller.class)`.
- External service URIs: obtain from configuration or an appropriate discovery mechanism.
- Business-supplied URIs: validate and apply trust policies before publishing.

Do not force an external URI onto an internal controller just to use the link builder. Choose the mechanism based on who owns the URI.

## 8. Context Path, API Prefix, and Reverse Proxy

An application can be deployed at multiple addresses:

~~~text
Local:       http://localhost:8080/orders
Staging:     https://staging.example.com/api/orders
Production:  https://api.example.com/v2/orders
~~~

If an assembler hardcodes `https://staging.example.com/api/orders`, the link will be wrong in production. When links are built from controller mappings, application-level paths are managed on the controller and absolute URIs are constructed from the current request.

Example controller with a prefix:

~~~java
@RequestMapping("/api/v2/orders")
public class OrderController {
    // ...
}
~~~

The link:

~~~java
linkTo(methodOn(OrderController.class).one(id)).withSelfRel();
~~~

will reflect the new mapping. There is no need to copy `/api/v2/orders` into the assembler.

### 8.1. Forwarded Headers

When the application runs behind a reverse proxy, internal requests may have a different scheme or host than the public address. If the link builder sees internal details, absolute URIs may contain the wrong host or scheme.

Configure the proxy and application to process forwarded headers such as `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and corresponding prefixes. Only trust these headers from controlled proxies. Then test links in the actual deployment configuration.

### 8.2. Context Path and Controller Mapping Are Separate

The context path is the application's deployment prefix; the controller mapping is the route declared by the application. The link builder uses both the request context and the mapping to construct URIs. Check cases where a proxy adds or strips prefixes to ensure public hrefs remain reachable.

## 9. Testing to Catch Hardcoded Links

Hypermedia tests should verify that relations and hrefs are built properly. For example, a detail endpoint returns self, collection, and cancel links:

~~~java
@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    OrderService service;

    @Test
    void createsLinksFromControllerMappings() throws Exception {
        UUID id = UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        given(service.getRequired(id)).willReturn(cancellableOrder(id));

        mvc.perform(get("/orders/{id}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/orders/" + id)))
            .andExpect(jsonPath("$._links.collection.href").exists())
            .andExpect(jsonPath("$._links.cancel.href")
                .value(endsWith("/orders/" + id + "/cancellation")));
    }
}
~~~

The `cancellableOrder(id)` fixture is a test data helper in the application. Common imports:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

### 9.1. Testing When Mappings Change

To verify links do not depend on old path strings, you can change the class-level mapping in the controller, e.g., from `/orders` to `/api/orders`, then update the test request and expected href:

~~~java
.andExpect(jsonPath("$._links.self.href")
    .value(endsWith("/api/orders/" + id)));
~~~

If links are generated via `linkTo(methodOn(...))`, the href will be built from the new mapping. Any leftover `"/orders/" + id` string in the assembler will cause the test to fail.

### 9.2. Testing State-Based Action Links

When an order cannot be cancelled, the cancel relation should not appear:

~~~java
.andExpect(jsonPath("$._links.cancel").doesNotExist());
~~~

The cancel endpoint must still enforce permissions and state on the server. Testing the absence of the link confirms the client is offered the right capabilities; it does not replace testing endpoint protection.

### 9.3. Testing Query Parameters

For filtered collections, verify that the self link preserves the criteria:

~~~java
.andExpect(jsonPath("$._links.self.href")
    .value(containsString("status=OPEN")));
~~~

If values contain characters that need encoding, parse the URI and query parameters in the test rather than relying on a single encoded string. You can verify that next links retain filters and sorts when using pagination.

### 9.4. Integration Testing Through a Proxy

MockMvc verifies mappings, assemblers, and serialization within the Spring MVC application. If the system runs behind a gateway or reverse proxy, add integration tests to verify the scheme, host, context path, and public prefix. Inspect the href in the final response that clients actually receive.

## 10. When Are Literal URIs Still Needed?

Not every literal URI needs to be eliminated. Some cases have valid reasons:

- URIs of external services managed via configuration.
- Published profile URIs or contract documentation URLs.
- Links to static resources or public documents with stable addresses.
- URIs returned from a discovery service or registry.

What to avoid is duplicating internal routes already defined by a controller. If a link belongs to a Spring MVC mapping, let the mapping serve as the source for generating the URI. If a URI is owned by another system, obtain it from configuration or the source responsible for managing that address.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating `"/orders/" + id` in an assembler | Links break when routes change | Use `linkTo(methodOn(...))` |
| Duplicating controller prefixes across classes | Multiple sources of truth for URIs | Let controller mappings manage routes |
| Using `linkTo(Controller.class)` for a member with an ID | Missing path variable | Use `methodOn(...).method(id)` |
| Dropping query parameters in self/next links | Links point to a different result set | Pass current parameters or use PagedResourcesAssembler |
| Using unstable custom relations | Clients struggle to interpret links | Define relations and preserve semantics |
| Treating links as granted permissions | Direct requests can bypass client assumptions | Enforce permissions at the endpoint |
| Using linkTo for external service URLs | URI does not belong to current mappings | Use configuration or discovery |
| Ignoring forwarded headers | Absolute links may use an internal host | Configure proxy and test deployments |
| Asserting only JSON data | Wrong hrefs go undetected | Test relations, hrefs, and media types |

## 12. Adoption Workflow

When refactoring an API to avoid hardcoded links, follow this sequence:

1. Find internal URI strings currently concatenated in controllers, assemblers, or services.
2. Identify the controller method that owns each endpoint.
3. Build links using `linkTo(Controller.class)` for controller-level mappings or `linkTo(methodOn(Controller.class).method(args))` for specific endpoints.
4. Move shared link-building logic into `RepresentationModelAssembler`.
5. Keep relations meaningful and stable; use constants for repeated custom relations.
6. For filtering and sorting, pass active values into the self link; use `PagedResourcesAssembler` for pagination links.
7. Move external service URLs into configuration or a discovery mechanism.
8. Test hrefs after mapping changes, state-based links, query parameters, and media types.
9. Verify absolute links in environments with context paths or reverse proxies.

## 13. Conclusion

Keeping links free from hardcoding means using Spring MVC mappings as the source for generating URIs for internal endpoints. `linkTo(Controller.class)` creates links to controller-level mappings; `linkTo(methodOn(Controller.class).method(args))` creates links to specific methods with path variables and query parameters. Centralizing link creation in `RepresentationModelAssembler` ensures responses of the same type share consistent relations and hrefs.

Literal URIs remain appropriate for external resources or addresses managed by configuration. For internal routes, rely on controller mappings, test hrefs when routes change, and let clients navigate via the relations and hrefs published by the server. The server must still enforce permissions and business rules at the target endpoint.

## References

- [Spring HATEOAS Reference — Building Links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder): building links from Spring MVC mappings.
- [Spring HATEOAS API — WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html): `linkTo(...)` API and overloads.
- [Spring HATEOAS API — RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html): converting objects into hypermedia representations.
- [Spring Framework — Request Mapping](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html): declaring mappings for controllers and handler methods.
