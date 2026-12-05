# Links and Request Mappings

## Objectives

Spring MVC uses request mappings to decide which controller method handles an HTTP request. Spring HATEOAS can read those mappings to construct URIs for Links, so links in representations closely track the endpoints the application actually exposes. Understanding the relationship between mappings and links helps you avoid manual URL concatenation, handle path variables and query parameters properly, and know when affordances are needed to describe the HTTP method.

After this lesson, you will be able to:

- Explain how controller-level and method-level mappings form an endpoint path.
- Use WebMvcLinkBuilder and methodOn to build links from handler methods.
- Pass path variables and query parameters matching the method signature.
- Distinguish the URI in a Link from the HTTP method and request mapping conditions.
- Combine affordances to describe operations and test links in HAL responses.

## Request Mapping Defines the Endpoint

In Spring MVC, @RequestMapping and composed annotations such as @GetMapping, @PostMapping, @PutMapping, @PatchMapping, and @DeleteMapping define how requests are mapped to handler methods.

Mappings can be declared at two levels:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{orderId}")
    OrderResponse findById(@PathVariable("orderId") UUID orderId) {
        // ...
    }
}
~~~

The class-level mapping supplies the /api/orders prefix. The method-level mapping adds /{orderId} and restricts the HTTP method to GET. The combined endpoint is GET /api/orders/{orderId}.

A request mapping can include multiple conditions:

| Mapping Attribute | Role |
|---|---|
| path or value | Path that the request must match. |
| method | HTTP method such as GET, POST, or PATCH. |
| params | Condition based on query parameters, e.g., params = "view=full". |
| headers | Condition based on request headers. |
| consumes | Request body media type accepted by the handler. |
| produces | Media type that the handler can return. |

These conditions help Spring choose the right handler. For example, two methods can share the same path while differing in HTTP method or params. When building hypermedia links, remember that the URI is only one part of the mapping; conditions such as HTTP method and media type have their own role in handler selection.

## Spring HATEOAS Reads Mappings to Build Links

For Spring MVC, WebMvcLinkBuilder provides linkTo(...) and methodOn(...). methodOn creates a proxy to reference the controller method and capture arguments. linkTo uses the method metadata and Spring MVC mappings to build the URI.

~~~java
import java.util.UUID;

import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

UUID orderId = UUID.fromString("4c6b8e70-4c1e-4f2f-a5b1-3d4e5f607182");

Link self = linkTo(methodOn(OrderController.class)
        .findById(orderId))
        .withSelfRel();
~~~

methodOn does not execute the findById body, does not call services, and does not query the database. It merely creates a proxy call so Spring HATEOAS knows which method is referenced and its argument values. linkTo then combines the class-level mapping, method-level mapping, and path variable values to produce the href.

If the mapping changes from /api/orders to /api/v2/orders, links generated from the method still follow the new mapping once the application updates. This is a major advantage over concatenating URL strings manually in an assembler.

When you only need a link to the controller's class-level mapping, you can use linkTo(OrderController.class). When you need the URI of a specific handler, especially one with path variables or query parameters, reference the method using methodOn(...).

## Path Variables and Query Parameters

Parameters in a method signature can participate in the URI according to the annotations placed on them.

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{orderId}")
    OrderResponse findById(
            @PathVariable("orderId") UUID orderId) {
        // ...
    }

    @GetMapping
    CollectionModel<OrderModel> findAll(
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        // ...
    }
}
~~~

For path variables, pass the actual value when referencing the method:

~~~java
Link self = linkTo(methodOn(OrderController.class)
        .findById(orderId))
        .withSelfRel();
~~~

The orderId value is placed into the {orderId} placeholder. For query parameters, values passed into the method can be placed into the query string:

~~~java
Link pendingPage = linkTo(methodOn(OrderController.class)
        .findAll("PENDING", 0, 20))
        .withRel("orders");
~~~

This link represents a concrete query, equivalent to the collection path with the status, page, and size parameters. Check how optional or null parameters are handled in the Spring HATEOAS version you are using and in the application's endpoint signature.

If the client needs to choose values itself rather than receiving a fixed query, publish a URI template:

~~~java
Link search = Link.of(
        "/api/orders{?status,page,size}",
        "search");
~~~

The template indicates the query variables the client may supply. Variables must correspond to actual endpoint parameters; do not advertise sort or filter if the handler does not support them. When the application uses a context path or runs behind a reverse proxy, derive the template from mappings and appropriate URI context instead of hardcoding a path that may be wrong in another environment.

## Parameters That Do Not Become Part of the URI

Not every handler parameter is placed into the href:

~~~java
@PostMapping(
        path = "/{orderId}/cancellation",
        consumes = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<Void> cancel(
        @PathVariable UUID orderId,
        @RequestBody CancelOrderRequest request,
        @RequestHeader("X-Request-Id") String requestId) {
    // ...
    return ResponseEntity.noContent().build();
}
~~~

- orderId is used to build the path.
- CancelOrderRequest is the request body and is not serialized into the URI.
- X-Request-Id is a request header, not a path or query parameter.
- consumes specifies the body media type accepted by the endpoint; it is not part of the href.

When referencing a method that has a request body to build a link, you can pass null in the body position:

~~~java
Link cancel = linkTo(methodOn(OrderController.class)
        .cancel(orderId, null, null))
        .withRel("cancel");
~~~

The null values here only serve to reference the method mapping. methodOn does not send a request body or request headers. The client will supply the necessary body and headers when making the actual request. Never pass secrets or payloads in the URI.

## One URI Can Serve Multiple HTTP Methods

Request mappings can define multiple handlers with the same path but different HTTP methods:

~~~java
@GetMapping("/{orderId}")
OrderResponse findById(@PathVariable UUID orderId) {
    // ...
}

@PatchMapping("/{orderId}")
OrderResponse update(
        @PathVariable UUID orderId,
        @RequestBody UpdateOrderRequest request) {
    // ...
}
~~~

Both handlers use the /api/orders/{orderId} path. A single URI does not tell the client whether to send GET or PATCH. In HAL, a standard Link mainly exposes href and relation; relations such as self or edit do not by themselves enforce an HTTP method.

If the client needs to know the method and input data, use affordances. Spring HATEOAS lets you attach affordances derived from method mappings:

~~~java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(OrderController.class)
        .findById(orderId))
        .withSelfRel()
        .andAffordance(afford(methodOn(OrderController.class)
                .update(orderId, null)));
~~~

The affordance describes the PATCH operation based on the mapping and signature of the update method. When serialized using an affordance-capable format like HAL-FORMS, the response can provide information about the method and input properties. Basic HAL JSON does not automatically represent full forms or request schemas just because a link was built from a method.

For POST operations such as order cancellation, you can create a separate link and attach an affordance similarly. Choose a meaningful relation, such as cancel, and publish the link when the current business state permits it. The server must still authenticate, authorize, and verify the latest state when receiving the request.

## Mapping Conditions and Limitations of Links

A request mapping can constrain by params, headers, consumes, or produces. These conditions help Spring MVC select the right handler, though not all of them are represented in the URI:

- Path conditions appear directly in the href.
- Path variables are substituted with values when building a concrete link.
- Query parameters can be included in the href or published as a URI template.
- The HTTP method is defined by the handler and can be further described via affordances.
- consumes and produces relate to request/response media types; they do not become path segments.
- Header conditions may require clients to send matching headers; a bare href does not fully describe this requirement.

For example, if a handler only accepts requests with header X-API-Version: 2, a plain link does not by itself ensure clients know about that header. Document the requirement or expose it via appropriate affordance/profile mechanisms, and test the endpoint with the required header.

Do not treat successfully generating an href as proof that a request will be accepted. The handler can reject requests due to wrong HTTP method, media type, headers, access permissions, or business state.

## Organizing Controller Links in an Assembler

An assembler converts a domain object into a representation and uses method mappings to create consistent links:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler {

    EntityModel<OrderResponse> toModel(Order order) {
        EntityModel<OrderResponse> model =
                EntityModel.of(OrderResponse.from(order));

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());

        model.add(linkTo(methodOn(OrderController.class)
                .findAll(null, 0, 20)).withRel("collection"));

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId(), null, null))
                    .withRel("cancel")
                    .andAffordance(afford(methodOn(OrderController.class)
                            .cancel(order.getId(), null, null))));
        }

        return model;
    }
}
~~~

The assembler uses the same mappings as the controller to create self and collection links. The cancel link is added only when the order state permits it; the affordance adds information about the POST operation. If the controller signature changes, methodOn calls in the assembler must be updated accordingly, and the compiler/tests help detect discrepancies.

Do not place business rules inside link builders. The service/domain decides whether an order can be cancelled; the assembler reflects that decision by exposing or omitting the link; the controller receives the request and invokes the use case to re-validate.

## Testing Mappings and Links

MockMvc can assert on href values in HAL responses to confirm links are generated from mappings:

~~~java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{orderId}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/api/orders/" + orderId)))
        .andExpect(jsonPath("$._links.cancel.href")
                .value(endsWith("/api/orders/" + orderId + "/cancellation")));
~~~

Add test cases for:

- Changing the class-level or method-level path and confirming the href reflects the new mapping.
- Verifying path variables and query parameters are placed in the right positions.
- Verifying action links do not appear when state does not permit them.
- Verifying affordances or HAL-FORMS describe the right method and inputs if clients rely on them.
- Verifying actual requests are still rejected when headers, media type, permissions, or state are invalid.

If tests run under a context path or reverse proxy, avoid depending on a fixed absolute host. You can assert on path segments or configure the request context and forwarded headers so assertions match the environment.

## Common Mistakes

- **Concatenating URLs from strings:** mapping changes can leave links in assemblers outdated. Use linkTo(methodOn(...)).
- **Thinking methodOn calls the controller:** methodOn creates a proxy to record the method and arguments; it does not execute business logic.
- **Assuming href contains the HTTP method:** the URI identifies the destination; the method is a separate part of the request. Use affordances when operations need to be described.
- **Putting the request body in the href:** the body does not belong in the URI. Pass null when referencing a mapping with @RequestBody.
- **Ignoring query parameters:** a link may point to the collection while dropping active filters or pages. Pass parameters or publish a template matching the contract.
- **Treating consumes/produces as paths:** these are media type conditions, not path segments.
- **Publishing actions without checking state:** assemblers filter links by state, yet endpoints must still re-verify when requests arrive.
- **Ignoring header or proxy conditions:** the href may look right while requests still fail if clients omit required headers or absolute URIs are built from an internal host.

## Workflow for Building Controller Links

1. Identify the handler method and the endpoint's mapping conditions.
2. Use methodOn to reference the method with the right parameter types, order, and values.
3. Use linkTo to generate the URI from the mapping; pick an appropriate relation for the resource or action.
4. Publish concrete query parameters or a URI template depending on what clients need to discover.
5. Use affordances when clients need to know the HTTP method or input data; select a hypermedia media type supporting affordances.
6. Test hrefs, relations, affordances, and request behavior against actual mapping conditions.

Request mappings are the source of endpoint definitions in Spring MVC; controller links are how those endpoints are surfaced in hypermedia representations. By building links from method mappings and adding affordances in the right places, Spring HATEOAS helps clients discover URIs and available operations in line with the server's published API contract.
