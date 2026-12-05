# Building links from methods

## Objectives

In a REST API, links should be generated from controller mappings rather than manual URL string concatenation. Spring HATEOAS provides WebMvcLinkBuilder to reference controllers and handler methods, inspect mapping annotations and input parameters, and generate the URI for a link. This approach keeps hypermedia links aligned with endpoint structures when paths or parameters change.

After this lesson, you will be able to:

- Create links from Spring MVC class mappings and method mappings.
- Use methodOn(...) to reference handler methods without executing business logic.
- Handle @PathVariable, query parameters, and methods with a request body when building links.
- Attach self, collection, and action links to representations via an assembler.
- Test URIs generated from method mappings and understand the impact of proxies/context paths.

## Why build links from methods?

Suppose a controller declares:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    OrderResponse findById(@PathVariable UUID id) {
        // ...
    }
}
~~~

If the assembler manually builds URLs with the string "/api/orders/" + id, the path is duplicated in multiple places. When the mapping changes to /api/v2/orders/{id}, manual strings can be overlooked and responses will contain broken links.

When building links from methods, Spring HATEOAS relies on the actual controller mapping. The assembler references OrderController.findById(id), and the library combines the class-level mapping, method-level mapping, and path variable value to construct the URI. When the mapping changes, the link builder reads the updated configuration instead of depending on a URL string copied elsewhere.

## WebMvcLinkBuilder and methodOn

For Spring MVC applications, the two commonly used APIs are:

- linkTo(...): starts building a link from a controller, method, or URI builder.
- methodOn(...): creates a proxy to reference a handler method along with its arguments.

Example creating a link to an order:

~~~java
import java.util.UUID;

import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

UUID orderId = UUID.fromString("4c6b8e70-4c1e-4f2f-a5b1-3d4e5f607182");

Link selfLink = linkTo(methodOn(OrderController.class)
        .findById(orderId))
        .withSelfRel();
~~~

methodOn(OrderController.class) creates a proxy for the controller. Calling findById(orderId) on the proxy gives Spring HATEOAS information about the method and arguments. It does not execute the method body, call services, or access the database. linkTo(...) uses that information to create the link; withSelfRel() attaches the self relation.

To create a link to a collection, you can reference a handler method with no parameters:

~~~java
Link collectionLink = linkTo(methodOn(OrderController.class)
        .findAll())
        .withRel("collection");
~~~

If you only need the controller's root URI, you can use linkTo(OrderController.class). This relies on the class-level mapping; when you need a path to a specific handler with parameters, reference the method using methodOn(...).

## How are mappings combined?

Spring MVC allows declaring mappings at both the class level and the method level:

~~~java
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    OrderResponse findById(@PathVariable UUID id) {
        // ...
    }
}
~~~

The final path is combined from /api/orders and /{id}. When calling:

~~~java
linkTo(methodOn(OrderController.class).findById(orderId))
~~~

Spring HATEOAS reads those mappings and substitutes {id} with the orderId value. As a result, the generated link matches the endpoint registered by Spring MVC.

| Component | Role when building links |
|---|---|
| @RequestMapping on controller | Provides the shared resource mapping segment. |
| @GetMapping, @PostMapping, ... | Specifies the handler method's mapping. |
| @PathVariable | Places the parameter value into the corresponding path segment. |
| @RequestParam | Describes a query parameter of the endpoint. |
| @RequestBody | Describes the request body; body data does not become part of the URI. |

Arguments passed to methodOn must match the method signature. For @PathVariable, pass an actual value to create a concrete URI. For optional query parameters, you can pass appropriate values according to the endpoint contract; if you need to advertise optional variables rather than a pre-filled URI, use a URI template and a templated Link.

## Building links for action methods

Action links are also generated from method mappings. For example, a pending order can be canceled:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    OrderResponse findById(@PathVariable UUID id) {
        // ...
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<Void> cancel(
            @PathVariable UUID id,
            @RequestBody CancelOrderRequest request) {
        // ...
        return ResponseEntity.noContent().build();
    }
}
~~~

The assembler can build the cancel link from the method:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler {

    EntityModel<OrderResponse> toModel(Order order) {
        EntityModel<OrderResponse> model =
                EntityModel.of(OrderResponse.from(order));

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId(), null))
                    .withRel("cancel"));
        }

        return model;
    }
}
~~~

The null argument in the CancelOrderRequest position only serves to reference the method and obtain its mapping. methodOn does not call the real controller and does not send a request body. The body is provided later by the client when issuing a POST to the link. The server must still validate permissions and order state when receiving the request; the presence of a link does not grant permission to execute the action.

If a method accepts multiple parameters, pass them in the exact order and types matching the signature. Only URI-relevant parameters affect the path or query string; @RequestBody is not serialized into the href.

## Links from methods with query parameters

A handler can accept query parameters:

~~~java
@GetMapping
CollectionModel<OrderModel> findAll(
        @RequestParam(required = false) String status,
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size) {
    // ...
}
~~~

When concrete values are known, you can reference the method to build a link to a specific query:

~~~java
Link pendingOrders = linkTo(methodOn(OrderController.class)
        .findAll("PENDING", 0, 20))
        .withRel("orders");
~~~

If you want clients to choose status, page, and size themselves, do not hardcode default values into the link. Publish a URI template instead:

~~~java
Link search = Link.of(
        "/api/orders{?status,page,size}",
        "search");
~~~

In a real application, the template href should be generated using the application's mapping and context path or a suitable URI builder mechanism, avoiding repeated path literals. Variable names in the template must match the parameters actually supported by the endpoint.

## Combining link builders with RepresentationModelAssembler

An assembler is the right place to convert domain objects into representations and attach links generated from controller methods. Example:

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
        EntityModel<OrderResponse> model =
                EntityModel.of(OrderResponse.from(order));

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());

        model.add(linkTo(methodOn(OrderController.class)
                .findAll(null, 0, 20)).withRel("collection"));

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId(), null)).withRel("cancel"));
        }

        return model;
    }
}
~~~

toModel creates links based on each order's state. The self link always points to the resource; the collection link allows returning to the list; the cancel link only appears when current business rules permit cancellation. Business rules determine which links are advertised, while the link builder simply constructs URIs from mappings.

For collections, toCollectionModel(...) calls toModel(...) for each element. Thus, each item receives links suited to its own state, while the controller can add collection-level links after the assembler converts the list.

## Context path, host, and reverse proxy

Link builders operate within a web request context to build URIs appropriate for the application handling the request. In environments with a context path, a public host differing from the internal host, or a reverse proxy, forwarded header configuration must be accurate so links do not point to the wrong address.

For example, an application runs internally at http://service:8080 but is exposed publicly at https://api.example.com/orders. If the proxy forwards requests and the application fails to recognize the forwarded host, scheme, or prefix, absolute links may reflect the internal address. Configure the proxy and forwarded header strategy for your deployment environment; never fix links by concatenating a hardcoded host string in an assembler.

For Spring WebFlux, Spring HATEOAS provides WebFluxLinkBuilder for reactive contexts. Use the link builder matching your application's web stack; examples in this lesson use Spring MVC and WebMvcLinkBuilder.

## Testing links built from methods

Testing endpoints with MockMvc verifies that final links reflect the declared mappings:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href")
                .value("http://localhost/api/orders/" + orderId))
        .andExpect(jsonPath("$._links.cancel.href")
                .value("http://localhost/api/orders/" + orderId + "/cancellation"));
~~~

The absolute address in assertions depends on the test's MockMvc, servlet context, and forwarded header configuration. If the test environment uses a different base URL, configure the request context or check the relevant path portion instead of hardcoding an unstable host.

Additional tests should cover:

- Changing class-level or method-level mappings and confirming links are generated from the new mappings.
- Checking that @PathVariable values are placed in the right positions.
- Checking that action links only appear when the state allows them.
- Checking that query parameters or templates match the endpoint contract.
- Checking absolute URLs when the application runs under a context path or behind a reverse proxy.

## Common Mistakes

- **Concatenating URLs as strings in assemblers:** mapping changes can invalidate old links. Use linkTo(methodOn(...)).
- **Assuming methodOn executes the controller:** methodOn creates a proxy to record the method and arguments; it does not call services or handle requests.
- **Passing wrong method arguments:** mismatched argument counts, order, or types relative to the signature can produce inaccurate links.
- **Putting a request body into href:** the body does not belong in the URI. Pass null when you only need to reference a mapping with @RequestBody; the client sends the body when making the request.
- **Advertising actions without checking state:** assemblers should filter links by state, while endpoints must still re-check permissions and business rules.
- **Hardcoding default query values when clients need choices:** use a templated Link to advertise query variables.
- **Ignoring forwarded headers:** absolute links may contain internal hosts, schemes, or missing prefixes.
- **Using a link builder for the wrong web stack:** choose WebMvcLinkBuilder for Spring MVC and the corresponding builder for WebFlux.

## Workflow for building links from methods

1. Identify the target controller and handler method for the link.
2. Use methodOn(Controller.class) to reference the method with arguments matching its signature.
3. Use linkTo(...) to create the link from the mapping and corresponding path/query values.
4. Attach the relation with withSelfRel() or withRel(...), then add metadata if needed.
5. Add the link to the representation inside an assembler; only advertise actions valid for the current state.
6. Test hrefs, path variables, query parameters, action links, and host/proxy configuration.

Building links from methods keeps hypermedia URIs aligned with actual Spring MVC mappings. When assemblers use linkTo(methodOn(...)), controllers remain responsible for defining endpoints, assemblers remain responsible for describing resources, and clients receive links that can evolve alongside the API structure.
