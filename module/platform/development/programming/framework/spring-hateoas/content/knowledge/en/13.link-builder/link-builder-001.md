# WebMvcLinkBuilder

`WebMvcLinkBuilder` is a Spring HATEOAS tool used to create hypermedia links from Spring MVC controller mappings. Instead of manually concatenating URI strings, you can reference a controller and a request-handling method to generate a `Link` with the corresponding path, path variables, and request parameters.

In a REST API, links need to reflect the mappings currently exposed by the application. If a controller's path changes, links generated from the mapping automatically update to match the new configuration. `WebMvcLinkBuilder` is commonly used together with `EntityModel`, `CollectionModel`, and `RepresentationModelAssembler` to produce navigable representations.

## Objectives

After this lesson, you will be able to:

- Explain the role of `WebMvcLinkBuilder` in Spring HATEOAS.
- Use `linkTo(Class<?>)` to create links from class-level controller mappings.
- Use `slash(...)` to append path segments.
- Use `methodOn(...)` to create links based on a controller method mapping.
- Combine the builder with `EntityModel` and assemblers.
- Test generated URIs and handle context paths or reverse proxies appropriately.

## Why generate links from controller mappings?

Suppose an order detail endpoint has the following mapping:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    OrderView one(@PathVariable long id) {
        // Read order by ID.
        return OrderView.from(orders.findById(id));
    }
}
```

One manual way to build a link is string concatenation:

```java
String href = "/orders/" + orderId;
```

This approach duplicates the URI structure across multiple places. If the mapping changes to `/sales/orders/{id}`, the old concatenation code still produces `/orders/42` and can return an invalid link.

`WebMvcLinkBuilder` reads mapping metadata from Spring MVC to build URIs. As a result, the controller remains the single source of truth for paths, while assemblers or resource representation services can reference those mappings without duplicating URI strings.

## Key APIs

Commonly used classes and methods are in the `org.springframework.hateoas.server.mvc` package:

| API | Role |
|---|---|
| `WebMvcLinkBuilder.linkTo(Class<?>)` | Creates a builder from a controller-level mapping |
| `WebMvcLinkBuilder.linkTo(methodOn(...))` | Creates a builder from a proxy invocation describing a controller method |
| `WebMvcLinkBuilder.methodOn(Class<T>)` | Creates a proxy to describe a controller invocation and its arguments |
| `slash(Object)` | Appends a path segment to the builder |
| `withSelfRel()` | Finalizes the link with the standard `self` relation |
| `withRel(String)` | Finalizes the link with the specified relation |
| `toUri()` | Retrieves a concrete URI from the builder |

In most cases, the most readable and maintainable approach is `linkTo(methodOn(...).method(args))`, because the code explicitly specifies the target endpoint and its arguments.

The order examples in this lesson use the following minimal data types and service contract:

```java
import java.util.List;

record Order(long id, String status) {
    boolean canCancel() {
        return status.equals("NEW");
    }
}

record OrderView(long id, String status) {
    static OrderView from(Order order) {
        return new OrderView(order.id(), order.status());
    }
}

interface OrderService {
    List<Order> findAll();
    Order findById(long id);
    List<Order> search(String status, int page);
    void cancel(long id);
}
```

## Creating links from class-level mappings with `linkTo(Class<?>)`

`linkTo(OrderController.class)` creates a builder based on the class-level mapping, such as `@RequestMapping("/orders")`:

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

Link orders = linkTo(OrderController.class).withRel("orders");
```

If the controller has the `/orders` mapping, the link points to the URI corresponding to that mapping. This approach works well when referencing the root endpoint of a controller.

### Appending path segments with `slash(...)`

The builder can append a segment using `slash(...)`:

```java
Link order = linkTo(OrderController.class)
    .slash(42)
    .withSelfRel();
```

With the class-level `/orders` mapping, the generated link points to `/orders/42`. Multiple segments can be appended sequentially:

```java
Link cancel = linkTo(OrderController.class)
    .slash(42)
    .slash("cancellation")
    .withRel("cancel");
```

With the class-level `/orders` mapping, this example produces the URI `/orders/42/cancellation`. `slash(...)` appends path components; it is not a tool for constructing query parameters. For mappings with multiple variables, complex mappings, or query parameters, reference the controller method directly with `methodOn(...)` so Spring HATEOAS handles them according to the mapping metadata.

## Creating method-based links with `methodOn(...)`

`methodOn(...)` creates a proxy that describes the controller. When a method is invoked on the proxy, Spring HATEOAS records the method and arguments to resolve the mapping. The actual controller method is not executed during link creation.

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(OrderController.class).one(42L))
    .withSelfRel();
```

Spring HATEOAS reads the class-level `@RequestMapping("/orders")` and the method-level `@GetMapping("/{id}")`, then expands the `id` path variable with the value `42`. The result is a link to the `/orders/42` resource.

`methodOn(...)` is useful because you do not have to hardcode the path or call the service directly just to obtain a URI. The referenced method must be a Spring MVC handler mapping with mapping annotations that Spring HATEOAS can inspect.

### Controller with multiple endpoints

Example controller with list, detail, and order cancellation endpoints:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orders, OrderModelAssembler assembler) {
        this.orders = orders;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        List<EntityModel<OrderView>> items = orders.findAll().stream()
            .map(assembler::toModel)
            .toList();

        return CollectionModel.of(
            items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel()
        );
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable("id") long id) {
        return assembler.toModel(orders.findById(id));
    }

    @GetMapping("/search")
    CollectionModel<EntityModel<OrderView>> search(
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "0") int page) {
        List<EntityModel<OrderView>> items = orders.search(status, page).stream()
            .map(assembler::toModel)
            .toList();

        return CollectionModel.of(
            items,
            linkTo(methodOn(OrderController.class).search(status, page)).withSelfRel()
        );
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<Void> cancel(@PathVariable("id") long id) {
        orders.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

The `Order`, `OrderView`, and `OrderService` types represent the domain model, DTO, and service contract provided by the application. The assembler converts an order into a representation with links:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        EntityModel<OrderView> model = EntityModel.of(
            OrderView.from(order),
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()
        );

        if (order.canCancel()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(order.id()))
                .withRel("cancel"));
        }

        return model;
    }
}
```

The assembler creates a `self` link pointing to the `one(id)` method. If the business rules allow cancellation, the assembler adds a `cancel` relation pointing to the `cancel(id)` method. When an endpoint mapping changes, the builder picks up the new mapping and generates the updated URI. The server must still validate state and permissions when receiving a cancellation request.

## Path variables and query parameters

When a controller method has `@PathVariable`, Spring HATEOAS uses the corresponding argument to construct the concrete path:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping("/{id}")
OrderView one(@PathVariable("id") long id) {
    return OrderView.from(orders.findById(id));
}

Link detail = linkTo(methodOn(OrderController.class).one(42L))
    .withSelfRel();
```

With `@RequestParam`, the builder can use the method invocation and parameter values to construct the query string according to the mapping:

```java
import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping("/search")
List<OrderView> search(
        @RequestParam(required = false) String status,
        @RequestParam(defaultValue = "0") int page) {
    return orders.search(status, page).stream()
        .map(OrderView::from)
        .toList();
}

Link search = linkTo(methodOn(OrderController.class)
    .search("NEW", 0))
    .withRel("search");
```

The search link is built from the `/orders/search` mapping along with the passed query parameters. If an optional parameter is `null`, Spring HATEOAS may omit that value when constructing the URI; verify the expected behavior with tests, especially when an endpoint has multiple optional parameters or default values.

When you need to expose a template for clients to supply their own query values, you can build a URI template link separately. `WebMvcLinkBuilder` is generally better suited for building concrete URIs for an invocation that already has arguments.

## Converting the builder into a `Link` or `URI`

The builder can be finalized into a `Link` with a relation:

```java
Link self = linkTo(methodOn(OrderController.class).one(42L))
    .withSelfRel();

Link related = linkTo(methodOn(OrderController.class).all())
    .withRel("orders");
```

If a concrete `URI` is needed, you can call `toUri()`:

```java
var uri = linkTo(methodOn(OrderController.class).one(42L)).toUri();
```

In hypermedia APIs, it is usually best to keep the result as a `Link` to attach a relation and include it in an `EntityModel`. Only convert to a `URI` when you need the address for another API or internal logic.

## Absolute URIs, context paths, and reverse proxies

`WebMvcLinkBuilder` builds URIs based on the current servlet request and controller mapping. Therefore, links can include the scheme, host, port, and context path of the request being handled. In deployment environments with a reverse proxy or load balancer, the application must be configured so Spring properly recognizes forwarded headers if links are expected to advertise the external host and scheme.

For example, a client accesses `https://api.example.test/app`, while the application behind the proxy runs HTTP on an internal port. If forwarded headers are not handled properly, absolute links may reflect the internal address instead of the address reachable by the client. Test links in an environment with the same proxy/context path setup as deployment.

Avoid building links based on the current request inside background jobs where no servlet request context exists. For work running outside an HTTP request, use an explicitly configured base URI or a URI-building mechanism appropriate for that context.

## Testing generated links

You can inspect responses with MockMvc to verify the relations and URIs generated from the mappings:

```java
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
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
@Import(OrderModelAssembler.class)
class OrderControllerLinkTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void publishesSelfLinkForOrder() throws Exception {
        given(orders.findById(42L))
            .willReturn(new Order(42L, "NEW"));

        mockMvc.perform(get("/orders/{id}", 42).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href").value("http://localhost/orders/42"));
    }
}
```

This example assumes `Order` has a constructor `(long id, String status)` and `OrderService.findById` returns that object. The absolute URI in the assertion depends on the MockMvc configuration and test servlet context; if the test configures a different context path or host, adjust the assertion accordingly. When possible, assert both the relation and the expected path portion rather than hardcoding the environment's host/port.

Additional tests should cover these cases:

- `self` is generated from the detail method mapping.
- The `cancel` relation only appears when the order can be canceled.
- Collection links use the proper class-level mapping.
- Path variables and query parameters expand properly.
- Context paths and forwarded headers produce environment-appropriate URLs.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Manually concatenating URI strings in an assembler | Mapping changes break old links | Use `linkTo` and `methodOn` |
| Using `linkTo(Controller.class)` for a child endpoint | The link only reflects the class-level mapping | Use `methodOn(...).method(args)` or deliberately append segments |
| Using `slash(...)` to build a query string | The query gets appended as a path segment | Use a mapping with `@RequestParam` or a URI template |
| Assuming `methodOn(...)` calls the real controller method | Confuses URI creation with business execution | `methodOn` creates a proxy to inspect the mapping and arguments |
| Exposing action links without checking state | Clients see invalid actions | Check business rules and permissions before adding the link |
| Not handling forwarded headers behind a proxy | Absolute links may contain internal host or scheme | Configure forwarded headers and test in an equivalent environment |
| Calling the builder outside a request context | No servlet request information is available to build an absolute URI | Use a configured base URI for background tasks |

## Key Takeaways

`WebMvcLinkBuilder` creates links from Spring MVC mappings. `linkTo(Controller.class)` references a class-level mapping; `slash(...)` appends path segments; `methodOn(Controller.class).method(args)` describes a specific handler and lets Spring HATEOAS expand path variables or query parameters according to the mapping. Results can be finalized into a `Link` with `withSelfRel()` or `withRel(...)`, then attached to an `EntityModel` or `CollectionModel`. Using the builder instead of manual URI concatenation keeps links aligned with controller mappings and makes API evolution easier.
