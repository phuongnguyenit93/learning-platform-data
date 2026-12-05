# linkTo

`linkTo(...)` is the familiar entry point in Spring HATEOAS for generating URIs from Spring MVC mappings. Instead of manually concatenating strings like `"/orders/" + id`, an application can ask Spring HATEOAS to read the mapping on the controller and method, and then create a `Link` pointing to the corresponding endpoint.

When `linkTo(...)` is combined with `methodOn(...)`, the link is generated from the controller-level mapping, the method-level mapping, and the arguments of the simulated invocation. This approach keeps links aligned with the HTTP contract exposed by the controller, reducing errors when changing paths or adding query parameters.

In a Spring HATEOAS API, generated links are typically attached to an `EntityModel`, `CollectionModel`, or a class extending `RepresentationModel`. Clients read the relation to understand the meaning of the link and use the href to navigate. This lesson focuses on the `linkTo` API: creating links for controllers and methods, passing path variables and request parameters, integrating into assemblers, handling URI encoding, context paths, and testing the output.

After this lesson, you will be able to:

- Explain the role of `WebMvcLinkBuilder.linkTo(...)` in Spring HATEOAS.
- Distinguish between links to a controller-level mapping and links to a specific method.
- Use `methodOn(...)` to generate links from controller mappings and arguments.
- Create self, collection, and action links using appropriate relations.
- Build links for path variables, query parameters, and endpoints with nested mappings.
- Organize link-building logic inside a `RepresentationModelAssembler`.
- Avoid manual URI concatenation and properly handle context paths and forwarded headers.
- Test generated hrefs from controller mappings using MockMvc.

## 1. Why use linkTo?

Suppose an order management application has the following endpoint:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public OrderRepresentation one(@PathVariable UUID id) {
        // ...
    }
}
~~~

The path to an order is formed from the class-level mapping `/orders` and the method-level mapping `/{id}`. If an assembler manually concatenates the URI:

~~~java
String href = "/orders/" + order.getId();
~~~

then the `/orders` string and path structure are duplicated in multiple places. When the controller changes to `/api/orders`, manually concatenated strings can easily be missed during updates.

Use `linkTo(...)` to derive the path from mapping metadata:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();
~~~

Spring HATEOAS reads the mapping of `OrderController.one(...)`, takes the `id` value, and builds the URI for that endpoint. If the mapping changes, the link is generated from the new mapping instead of depending on a path string duplicated in the assembler.

This reduces path duplication and keeps links consistent with the controller. It does not automatically guarantee that every API change is backward compatible; relations, payloads, and HTTP semantics still need to be managed as part of the public contract.

## 2. WebMvcLinkBuilder and its main methods

In Spring MVC applications, the commonly used class is:

~~~java
org.springframework.hateoas.server.mvc.WebMvcLinkBuilder
~~~

Two important static methods:

- `linkTo(...)`: creates a link builder from a controller class, method invocation, or mapping information.
- `methodOn(...)`: creates a proxy simulating the controller to record the invoked method along with its arguments.

Typically, both methods are statically imported:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

### 2.1. linkTo with a controller class

When passing a controller class, the link builder determines the URI from the class-level mapping:

~~~java
Link orders = linkTo(OrderController.class)
    .withRel("orders");
~~~

If the controller declares:

~~~java
@RequestMapping("/orders")
public class OrderController {
    // ...
}
~~~

then the link points to the URI associated with the `/orders` mapping in the current request context. This works well when creating a link to a controller's collection or entry point.

`linkTo(OrderController.class)` does not specify a particular method. If you need a path with path variables, query parameters, or a method-level mapping, use `methodOn(...)`.

### 2.2. linkTo with methodOn

Common pattern:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();
~~~

There are two steps:

1. `methodOn(OrderController.class).one(orderId)` describes the call to the `one` method with the `orderId` value.
2. `linkTo(...)` reads the mapping and arguments of the simulated call to create a link builder.

Then `withSelfRel()` turns the builder into a `Link` with the `self` relation.

Calling `methodOn(...)` does not execute business logic inside the controller. It creates a proxy and records invocation details so Spring HATEOAS can build the URI. Therefore, you should not place database queries, authorization checks, or side effects inside expressions used to describe links.

### 2.3. Controller methods must have mappings

For the link builder to resolve a URI, the method must be mapped with Spring MVC annotations such as:

- `@GetMapping`
- `@PostMapping`
- `@PutMapping`
- `@PatchMapping`
- `@DeleteMapping`
- `@RequestMapping`

Example:

~~~java
@GetMapping("/{id}")
public OrderRepresentation one(@PathVariable("id") UUID id) {
    // ...
}
~~~

Spring HATEOAS uses the mapping and parameter annotations to determine how values are placed into the path or query. A Java method not mapped by Spring MVC does not provide enough metadata to generate a URI this way.

## 3. Creating links for path variables

A path variable is a dynamic segment in an endpoint's path. For example:

~~~java
@GetMapping("/{id}")
public OrderRepresentation one(@PathVariable("id") UUID id) {
    // ...
}
~~~

Creating a link for a specific order:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();
~~~

Spring HATEOAS uses the value passed to `one(...)` to substitute the `id` variable in the mapping. You do not need to manually append the UUID to a string.

### 3.1. Multiple path variables

Suppose an endpoint has a nested mapping:

~~~java
@RestController
@RequestMapping("/customers/{customerId}/orders")
public class CustomerOrderController {

    @GetMapping("/{orderId}")
    public OrderRepresentation one(
            @PathVariable("customerId") UUID customerId,
            @PathVariable("orderId") UUID orderId) {
        // ...
    }
}
~~~

Creating the link:

~~~java
Link orderLink = linkTo(
    methodOn(CustomerOrderController.class)
        .one(customerId, orderId)
).withSelfRel();
~~~

Values are passed according to the Java method's parameter order. The path variable name in the annotation tells Spring MVC which parameter corresponds to which placeholder. For readability and to avoid depending on compiled parameter names, explicitly declare the name in `@PathVariable("...")`.

### 3.2. Class-level and method-level mappings are combined

In the example above, the URI is formed from two parts:

~~~text
@RequestMapping("/customers/{customerId}/orders")
@GetMapping("/{orderId}")
~~~

The result has the form:

~~~text
/customers/{customerId}/orders/{orderId}
~~~

`linkTo(methodOn(...))` takes into account both class-level and method-level mappings. If the class-level prefix changes, the link is still generated from the new mapping.

### 3.3. Path variables with special values

If a path variable is a string containing spaces, slashes, or reserved characters, avoid manual string concatenation because the URI structure may break. Spring HATEOAS builds URIs from mapping metadata and handles parameters through Spring's URI builder mechanism.

Even so, the application should still define a valid contract for IDs. For example, an ID formatted as a UUID or integer makes paths predictable and less ambiguous than an arbitrary string that might contain delimiters.

## 4. Creating links for query parameters

Query parameters are declared using `@RequestParam`. Example:

~~~java
@GetMapping("/search")
public CollectionModel<OrderRepresentation> search(
        @RequestParam(name = "status", required = false) String status,
        @RequestParam(name = "sort", defaultValue = "createdAt") String sort) {
    // ...
}
~~~

Creating a link to the corresponding search results:

~~~java
Link search = linkTo(
    methodOn(OrderController.class).search("OPEN", "createdAt")
).withRel("search");
~~~

Spring HATEOAS uses the `@RequestParam` annotation to place values into the query string. The link can take the form:

~~~text
/orders/search?status=OPEN&sort=createdAt
~~~

Clients following this link reach the collection filtered by status OPEN and sorted by createdAt.

### 4.1. Preserving filter criteria in links

When returning a filtered collection page, the self link should represent that exact collection variant:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).search(status, sort)
).withSelfRel();
~~~

If the user is viewing `status=OPEN`, the self link must retain that condition. When generating next links or links to other pages, filtering and sorting parameters must also be preserved.

Do not mechanically create links to `search(null, null)` if doing so drops the active parameters. Pass the effective values of the current request so the link accurately represents the result set.

### 4.2. Optional parameters

With `@RequestParam(required = false)`, a parameter may be absent. If `null` is passed into the simulated invocation, Spring HATEOAS handles it according to the mapping metadata and the URI-building rules of the library version in use. Explicitly test both cases—with and without the parameter—to verify that the href matches the contract.

For parameters with default values, decide whether the API should advertise the default value as a query parameter. If you prefer shorter URIs, you may construct links only with explicitly chosen parameters; if you want explicit links, you can include the default value in the href.

### 4.3. Pagination parameters

A controller can accept `Pageable`:

~~~java
@GetMapping
public PagedModel<EntityModel<OrderRepresentation>> all(Pageable pageable) {
    // ...
}
~~~

Spring Data Web and `PagedResourcesAssembler` are generally the right choice for generating first, prev, next, and last links for pages. If you need to build a link to a specific query with `linkTo(methodOn(...))`, use the exact parameter types and mappings exposed by the controller, and test that filters, sort, and query parameters are preserved.

Do not manually concatenate pagination query strings when request-based link generation or a dedicated assembler is already available.

## 5. linkTo for different endpoint types

The link builder does not only create GET links. It can generate URIs for endpoints using different HTTP methods. The HTTP method is determined by the controller mapping and the request the client sends when following the link.

Controller example:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(@PathVariable("id") UUID id) {
        // ...
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable("id") UUID id) {
        // ...
    }
}
~~~

Creating a link to the cancel operation:

~~~java
Link cancel = linkTo(
    methodOn(OrderController.class).cancel(orderId)
).withRel("cancel");
~~~

The link with relation `cancel` points to the URI of the cancellation endpoint. When a client uses the link, it must still send a POST according to the endpoint contract. A basic link primarily provides a relation and href; if clients need to discover the HTTP method, content type, or input payload structure, you can add affordances and a supporting hypermedia media type.

### 5.1. Link relations carry semantics

Do not reuse the same relation for different actions. Some examples:

| Relation | Meaning |
|---|---|
| `self` | The current resource |
| `collection` | The collection containing the member |
| `search` | Search entry point |
| `cancel` | Request to cancel the resource |
| `approve` | Approval |
| `receipt` | Receipt representation |

For standard relations, you can use `IanaLinkRelations`. For domain-specific relations, clearly define their meaning in the API contract and keep the semantics stable.

### 5.2. One URI can have multiple actions

The same resource can include multiple links to different operations:

~~~java
model.add(
    linkTo(methodOn(OrderController.class).cancel(id))
        .withRel("cancel")
);

model.add(
    linkTo(methodOn(OrderController.class).approve(id))
        .withRel("approve")
);
~~~

Clients look up links by relation to discover capabilities. The server can choose to add only the links that match the current state and user permissions.

## 6. linkTo in RepresentationModelAssembler

In real-world APIs, avoid duplicating link-building logic across multiple controllers. `RepresentationModelAssembler` centralizes converting a domain object into a hypermedia representation.

Suppose the DTO is:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

Assembler:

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

The assembler has three main responsibilities:

1. Convert domain data into a public DTO.
2. Create self and collection links from controller mappings.
3. Add action links when business state permits.

`linkTo(OrderController.class)` creates a link to the controller-level mapping. `linkTo(methodOn(...).one(id))` creates a link to a specific mapping with a path variable.

### 6.1. Integrating into the controller

The controller can return the model built by the assembler:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(@PathVariable("id") UUID id) {
        return assembler.toModel(service.getRequired(id));
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        return assembler.toCollectionModel(service.findAll())
            .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable("id") UUID id) {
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

The `Order` and `OrderService` types represent the domain components in this example. In a real project, replace them with your corresponding model and service. The controller orchestrates HTTP handling; the assembler constructs representations and links; the service executes business logic.

### 6.2. Creating a self link for a queried collection

If the collection supports filtering and sorting, the controller can include the current values in the self link:

This is a variant of the `all()` method from the previous example: use the parameterized signature when the endpoint supports filtering and sorting, instead of the no-argument version. Do not declare both methods mapped to GET `/orders` without mapping conditions to distinguish them.

~~~java
@GetMapping
public CollectionModel<EntityModel<OrderRepresentation>> all(
        @RequestParam(name = "status", required = false) String status,
        @RequestParam(name = "sort", defaultValue = "createdAt") String sort) {

    List<Order> orders = service.findAll(status, sort);

    return assembler.toCollectionModel(orders)
        .add(linkTo(methodOn(OrderController.class).all(status, sort))
            .withSelfRel());
}
~~~

Additional imports for this variant:

~~~java
import java.util.List;

import org.springframework.web.bind.annotation.RequestParam;
~~~

Here `methodOn(...).all(status, sort)` uses the exact parameters of the request. The self link represents the filtered and sorted collection. If additional query parameters affect the results, include them in both the controller method and the corresponding `methodOn` call.

## 7. URI encoding and parameters

One benefit of a link builder is reducing manual string manipulation for URIs. When parameters are placed into paths or queries, Spring HATEOAS combines the mapping and parameter values to construct the URI.

For example, searching by keyword:

~~~java
@GetMapping("/search")
public CollectionModel<OrderRepresentation> search(
        @RequestParam("q") String query) {
    // ...
}
~~~

Creating the link:

~~~java
Link search = linkTo(
    methodOn(OrderController.class).search("blue & green")
).withRel("search");
~~~

Values containing spaces and `&` characters must be encoded so they are not misinterpreted as multiple query parameters. Let the link builder handle parameters based on annotations instead of concatenating strings:

~~~java
// Avoid:
String href = "/orders/search?q=" + query;
~~~

If you need to build a URI independently of a controller mapping, `UriComponentsBuilder` is a suitable choice for constructing paths and queries with encoding. However, when the endpoint is already mapped in a controller, `linkTo(methodOn(...))` generally maintains a stronger link-to-mapping relationship.

## 8. Class mapping, method mapping, and context path

A URI generated by `linkTo(...)` typically combines:

- Scheme and authority of the current request.
- Context path or servlet path seen by the application.
- Controller-level mapping.
- Method-level mapping.
- Path variable and query parameter values.

Example:

~~~java
@RequestMapping("/api/orders")
public class OrderController {

    @GetMapping("/{id}")
    public OrderRepresentation one(@PathVariable("id") UUID id) {
        // ...
    }
}
~~~

The link generated from:

~~~java
linkTo(methodOn(OrderController.class).one(id)).withSelfRel();
~~~

will reflect the `/api/orders/{id}` mapping and the ID value. There is no need to repeat the `/api/orders` prefix inside the assembler.

### 8.1. Running behind a reverse proxy

In production environments, an application may receive internal requests from a proxy while being accessed via a different public host and scheme. If the link builder only sees internal request information, generated absolute URIs may contain an incorrect host or scheme.

Configure the proxy and application to process forwarded headers such as `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and corresponding prefixes. Only trust these headers from controlled proxies. Then test links in an environment matching the actual proxy configuration.

### 8.2. Context path differs from controller mapping

The context path is the application's deployment prefix; controller mappings are the paths defined by the application. The link builder typically combines them based on the request. When hardcoding URIs, developers easily forget the context path; when using `linkTo`, link construction stays centralized around mappings and request context.

Still, verify behavior under the actual deployment configuration, especially if a proxy adds or strips prefixes before forwarding requests to the application.

## 9. Limitations and caveats when using methodOn

`methodOn(...)` is convenient, but must be used for its intended purpose.

- It describes a controller invocation to extract mapping and argument details; it is not a way to invoke the controller to run business logic.
- Methods must have valid Spring MVC mappings.
- Passed arguments must match the method signature and mapping annotations.
- If a controller has overloaded methods, call the exact overload using the desired parameter types.
- Do not put logic with side effects inside expressions describing links.
- Do not assume exposing a link implies the user is authorized to perform the action.

If you need to create a URI for a non-Spring MVC endpoint or an external service, you can build a `Link` from a known URI or use an appropriate URI builder. `WebMvcLinkBuilder` is designed for Spring MVC mappings; WebFlux applications have a corresponding link builder API in Spring HATEOAS WebFlux.

## 10. Testing linkTo with MockMvc

Tests should verify that links are generated from the right mapping, carry the right relation, and include the expected parameters in their href. For example, for a cancellable order, verify both self and cancel links:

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
            .andExpect(jsonPath("$._links.collection.href")
                .exists())
            .andExpect(jsonPath("$._links.cancel.href")
                .value(endsWith("/orders/" + id + "/cancellation")));
    }
}
~~~

The fixture `cancellableOrder(id)` is a test helper method. If the collection relation is created using `IanaLinkRelations.COLLECTION`, HAL serializes the key as `collection`.

Commonly used imports:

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

### 10.1. Testing state-dependent links

If an order has already been delivered or canceled, the cancel link should not appear:

~~~java
.andExpect(jsonPath("$._links.cancel").doesNotExist());
~~~

This confirms that the assembler only exposes actions valid for the current state. The cancel endpoint must still validate state and permissions when receiving requests.

### 10.2. Testing query parameters

For the `all(status, sort)` collection variant from section 6.2:

~~~java
mvc.perform(get("/orders")
        .param("status", "OPEN")
        .param("sort", "createdAt")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(containsString("status=OPEN")));
~~~

Verifying that the self relation preserves filter conditions helps catch cases where a link is generated without important query parameters. For parameters with characters that require encoding, parse the URI or assert the encoded value rather than assuming a single string formatting.

### 10.3. Testing mapping changes

One benefit of `linkTo` is that links are derived from mappings. When changing a controller prefix or method path, update tests to confirm that hrefs reflect the new mapping. This helps catch any hardcoded links left behind in other assemblers.

MockMvc verifies integration between controller, assembler, and serializer within the Spring MVC context. With a reverse proxy or gateway, add integration tests to verify the public scheme, host, and prefix.

## 11. Common Mistakes when using linkTo

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating URI strings even when a controller mapping exists | Links drift when mappings change | Use `linkTo(methodOn(...))` |
| Using `linkTo(Controller.class)` for an endpoint with an ID | Link only points to the class-level mapping | Use `methodOn(...).method(id)` |
| Forgetting to pass path variables | URI does not represent the intended member | Pass values matching the method signature |
| Passing wrong query parameters | Self or search links have wrong criteria | Use matching controller parameters and annotations |
| Treating methodOn as a business call | May lead to misunderstanding proxy behavior | Use it only to describe mappings and arguments |
| Omitting explicit PathVariable names | Fragile reliance on compiled parameter names | Use `@PathVariable("id")` |
| Dropping filter/sort when building next links | Client jumps to a different result set | Preserve current query parameters |
| Not testing HAL links | Href or relation bugs go unnoticed | Assert relation, href, and media type |
| Not configuring forwarded headers | Absolute links may use internal host | Configure proxy and application carefully |

## 12. Workflow for applying linkTo

When creating a link for a Spring MVC endpoint, you can follow these steps:

1. Identify the controller and its class-level mapping.
2. Identify the HTTP method and method-level mapping.
3. Check path variables, query parameters, and required arguments.
4. Use `linkTo(Controller.class)` for class-level mappings or `linkTo(methodOn(Controller.class).method(args))` for specific endpoints.
5. Choose an appropriate relation with `withSelfRel()` or `withRel(...)`.
6. Attach the link to an `EntityModel`, `CollectionModel`, or representation assembler.
7. Conditionally create links based on state and permissions when representing business actions.
8. Test href, relation, query parameters, context path, and media type.
9. Ensure the target action endpoint still enforces authorization and business rules.

## 13. Conclusion

`linkTo(...)` in Spring HATEOAS builds URIs from Spring MVC mappings. Use `linkTo(Controller.class)` to build links to class-level mappings; use `linkTo(methodOn(Controller.class).method(args))` to build links to specific methods with path variables and query parameters. `methodOn(...)` only describes the invocation so Spring HATEOAS can read mappings and arguments—it does not execute controller business logic.

By placing link construction in assemblers, choosing stable relations, and testing hrefs, an API keeps its links consistent with controllers as mappings evolve. Configure context paths and forwarded headers properly when deploying behind a proxy, and always enforce authorization and business rules at the target endpoints.

## References

- [Spring HATEOAS Reference — Building Links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder): how to use the link builder in Spring MVC.
- [Spring HATEOAS API — WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html): `linkTo(...)` API and overloads.
- [Spring HATEOAS API — DummyInvocationUtils](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/DummyInvocationUtils.html): proxy mechanism used by `methodOn(...)`.
- [Spring Framework — RequestMapping](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html): controller mappings and request parameters.
