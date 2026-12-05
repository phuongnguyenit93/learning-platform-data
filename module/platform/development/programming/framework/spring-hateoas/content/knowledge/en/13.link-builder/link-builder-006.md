# Path variables

In a REST API, the URI of a single resource typically includes an identifier in the path. For example, /api/orders/42 references order 42; /api/orders/42/items/3 references item 3 belonging to order 42. Spring MVC binds these identifier segments using the PathVariable annotation.

When using Spring HATEOAS, the server needs to create links to resources based on those same controller mappings. WebMvcLinkBuilder provides linkTo(...) and methodOn(...) to build URIs from controller methods. This ensures links are constructed from actual mappings, including class-level paths, method-level paths, and path variable values.

This lesson focuses on building links for one or more path variables, combining RequestMapping with GetMapping, using link builders in assemblers, and testing the generated URIs.

## 1. Path variables in REST and Spring MVC

A path variable is part of the URI path, commonly used to identify a resource. For example:

~~~http
GET /api/orders/42
~~~

In the controller, the segment 42 is mapped to a parameter:

~~~java
@GetMapping("/{orderId}")
public OrderDto one(@PathVariable("orderId") Long orderId) {
    return orderService.getRequired(orderId);
}
~~~

@PathVariable("orderId") tells Spring MVC to extract the value from the orderId variable in the mapping and convert it to Long. The name in the annotation must match the path placeholder. The annotation name can be omitted if Java parameter names are preserved and discoverable at runtime, but declaring it explicitly generally makes mappings easier to read and less dependent on compiler configuration.

A controller typically combines class-level and method-level mappings:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @GetMapping("/{orderId}")
    public OrderDto one(
            @PathVariable("orderId") Long orderId
    ) {
        return orderService.getRequired(orderId);
    }
}
~~~

Spring combines both mappings into the path /api/orders/{orderId}. When a client calls /api/orders/42, the orderId parameter receives the value 42.

## 2. Why should links be generated from controller mappings?

If an assembler manually concatenates strings:

~~~java
String href = "/api/orders/" + orderId;
~~~

then the path is duplicated across multiple places. When an endpoint changes from /api/orders/{orderId} to /api/purchases/{orderId}, old strings inside assemblers may be missed. Similarly, if a controller has a context path or class-level mapping that varies by configuration, manually concatenated strings may become inaccurate.

Spring HATEOAS lets you reference controller methods directly to resolve mappings. When a mapping changes, the link builder uses the new mapping without duplicating paths inside the assembler.

Two commonly used methods:

| Method | Role |
| --- | --- |
| linkTo(...) | Creates a builder from a controller, controller method, or resolved URI |
| methodOn(...) | Creates a proxy to reference a controller method invocation and its arguments |

For path variables, the common pattern is:

~~~java
linkTo(methodOn(OrderController.class)
        .one(orderId))
        .withSelfRel();
~~~

methodOn(OrderController.class) creates a proxy referencing the controller. Calling .one(orderId) provides the method and argument value so Spring HATEOAS can resolve the mapping. linkTo(...) creates a link builder from that information; withSelfRel() attaches the self relation to the link.

Calling a method on the proxy does not execute the controller's business logic. It is only used to resolve the mapping and path arguments.

## 3. Creating a link for a single path variable

Suppose a controller has a detail endpoint:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @GetMapping("/{orderId}")
    public EntityModel<OrderDto> one(
            @PathVariable("orderId") Long orderId
    ) {
        Order order = orderService.getRequired(orderId);
        return orderAssembler.toModel(order);
    }
}
~~~

Assembler creating the self link:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler {

    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(
                order.id(),
                order.status(),
                order.total()
        );

        return EntityModel.of(
                dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel()
        );
    }
}
~~~

If order.id() equals 42, the generated link points to /api/orders/42 on the current request's origin. When HAL is configured, the response may contain:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    }
  }
}
~~~

The absolute address in the example depends on the request, application configuration, and any upstream proxy. Never hardcode hostnames inside assemblers.

## 4. Combining multiple path variables

An endpoint can contain multiple path variables. For example:

~~~java
@GetMapping("/{orderId}/items/{itemId}")
public EntityModel<OrderItemDto> item(
        @PathVariable("orderId") Long orderId,
        @PathVariable("itemId") Long itemId
) {
    OrderItem item = orderService.getItem(orderId, itemId);
    return itemAssembler.toModel(item);
}
~~~

The full mapping is /api/orders/{orderId}/items/{itemId}. To build a link to a specific order item, pass both values to the controller method:

~~~java
Link itemLink = linkTo(methodOn(OrderController.class)
        .item(order.id(), item.id()))
        .withSelfRel();
~~~

If order.id() equals 42 and item.id() equals 3, the corresponding resulting URI is:

~~~text
/api/orders/42/items/3
~~~

The order of arguments passed to methodOn(...).item(...) must match the Java method parameter order. The variable name in @PathVariable determines which placeholder Spring MVC maps; the argument position determines which value is passed to each parameter when the link builder constructs the URI.

When a method has multiple path variables, use explicit annotation names:

~~~java
@GetMapping("/{customerId}/orders/{orderId}")
public EntityModel<OrderDto> customerOrder(
        @PathVariable("customerId") Long customerId,
        @PathVariable("orderId") Long orderId
) {
    // Handle request.
}
~~~

This helps prevent confusion between placeholders of the same data type.

## 5. Organizing a complete controller and assembler

The example below combines the order endpoint, the order items collection, and the item detail endpoint:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;
    private final OrderItemModelAssembler itemAssembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler,
            OrderItemModelAssembler itemAssembler
    ) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
        this.itemAssembler = itemAssembler;
    }

    @GetMapping(value = "/{orderId}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderDto> one(
            @PathVariable("orderId") Long orderId
    ) {
        return orderAssembler.toModel(
                orderService.getRequired(orderId)
        );
    }

    @GetMapping(
            value = "/{orderId}/items",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public CollectionModel<EntityModel<OrderItemDto>> items(
            @PathVariable("orderId") Long orderId
    ) {
        return itemAssembler.toCollectionModel(
                orderService.findItems(orderId)
        ).add(
                linkTo(methodOn(OrderController.class)
                        .items(orderId)).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .one(orderId)).withRel("order")
        );
    }

    @GetMapping(
            value = "/{orderId}/items/{itemId}",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public EntityModel<OrderItemDto> item(
            @PathVariable("orderId") Long orderId,
            @PathVariable("itemId") Long itemId
    ) {
        return itemAssembler.toModel(
                orderService.getItem(orderId, itemId)
        );
    }
}
~~~

The order item assembler can build these links:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

@Component
public class OrderItemModelAssembler {

    public EntityModel<OrderItemDto> toModel(OrderItem item) {
        OrderItemDto dto = new OrderItemDto(
                item.id(),
                item.productName(),
                item.quantity()
        );

        return EntityModel.of(
                dto,
                linkTo(methodOn(OrderController.class)
                        .item(item.orderId(), item.id())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .one(item.orderId())).withRel("order")
        );
    }
}
~~~

The Order, OrderItem, DTO, service, and assembler types are assumed to be declared in the application. In a Java project, each public type resides in its own source file. The example focuses on generating links from mappings and path variables.

In the assembler, item.orderId() is passed to the orderId variable, and item.id() is passed to itemId. The self link points to the line item; the order link points back to the parent order. Clients can navigate via relations without constructing URIs manually.

## 6. Creating links with linkTo(Class).slash(...)

For simple paths, Spring HATEOAS also lets you create a builder from the controller class and append a path segment:

~~~java
Link orderLink = linkTo(OrderController.class)
        .slash(order.id())
        .withSelfRel();
~~~

If the controller has @RequestMapping("/api/orders"), the link above creates a URI based on the class-level mapping and appends the order ID. This is concise when you only need to append a single path segment to the root mapping.

Comparing both approaches:

| Approach | Strength | When to use |
| --- | --- | --- |
| linkTo(methodOn(...).one(id)) | Follows the method's specific mapping, including path variables | Endpoints with explicit mappings or multiple variables |
| linkTo(Controller.class).slash(id) | Concise, appends a segment to the class-level mapping | Simple paths built from a base mapping |

For endpoints with multiple variables, nested mappings, or where adherence to method signatures matters, methodOn is usually clearer. The slash approach has no awareness of which parameter belongs to which endpoint; the author is responsible for ensuring segment order matches the contract.

## 7. Path variables and query parameters are two different parts

A path variable is a component of the path:

~~~text
/api/orders/42
~~~

A query parameter is data after the ? mark:

~~~text
/api/orders?status=PENDING&page=0
~~~

In Spring MVC, path variables use @PathVariable; query parameters use @RequestParam. When building links, methodOn can reference both parameter types via mappings, but you must distinguish which parameters belong in the path and which belong in the query.

Example:

~~~java
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping("/{orderId}/items")
public CollectionModel<EntityModel<OrderItemDto>> items(
        @PathVariable("orderId") Long orderId,
        @RequestParam(required = false) Integer page,
        @RequestParam(required = false) Integer size
) {
    // Return paginated collection of order items.
}
~~~

When creating a link to the collection:

~~~java
Link itemsLink = linkTo(methodOn(OrderController.class)
        .items(orderId, null, null))
        .withRel("items");
~~~

Passing null for optional query parameters can produce a templated link where supported by the mapping mechanism and Spring HATEOAS version. Inspect the actual href and templated flag in the response. If you only want a link to a specific page, pass concrete page and size values.

## 8. Encoding path variable values

Path variable values may contain characters that require encoding. Never manually concatenate URI strings, because characters like /, ?, #, or % can alter the URI structure.

When using linkTo(methodOn(...)), Spring HATEOAS combines the mapping and parameter values to construct the URI. Pass raw values of the proper data type and let the URI builder handle expansion, rather than percent-encoding beforehand and risking double encoding.

With numeric identifiers like Long, link generation is straightforward. If an identifier is a string with spaces or Unicode characters, test with realistic values and confirm the generated URI parses properly when a client follows the link.

Path variables also require clear business validation. Successfully generating a URI does not guarantee the resource exists. The service must still validate the identifier and return an appropriate error if the resource is not found.

## 9. Handling base paths, context paths, and reverse proxies

An application may run under a context path such as /store, or sit behind a reverse proxy with a public host and scheme different from the internal address. Generated links must reflect the address reachable by clients.

Key items to configure properly:

- Class-level and method-level mappings must reflect the actual endpoints.
- The application's context path must be factored into URIs when the framework builds links.
- If a proxy changes the scheme, host, or prefix, the application must process forwarded headers according to the deployment setup.
- Do not hardcode hostnames and ports inside assemblers.

For example, an internal application might listen on HTTP on a dedicated port, while clients connect via HTTPS at api.example.com. If forwarded headers are not processed correctly, absolute links may expose the internal scheme or host. Test links in an environment matching the proxy setup.

## 10. Testing links with path variables using MockMvc

Tests should verify that the endpoint accepts the path variable properly and that generated links point to the right mapping.

Example:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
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
@Import(OrderModelAssembler.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void returnsSelfLinkUsingOrderPathVariable() throws Exception {
        Order order = new Order(42L, "PENDING", 1250000);
        when(orderService.getRequired(42L)).thenReturn(order);

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value(42))
                .andExpect(jsonPath("$._links.self.href")
                        .value(org.hamcrest.Matchers.endsWith(
                                "/api/orders/42"
                        )));
    }
}
~~~

This is a test slice example. The Order, OrderDto, OrderService, controller, and assembler types must match the application's package structure. @Import registers the assembler in @WebMvcTest; the service is mocked to control the result.

For endpoints with two path variables, verify both values in the link:

~~~java
mockMvc.perform(get("/api/orders/42/items/3")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith(
                    "/api/orders/42/items/3"
            )));
~~~

Additional scenarios to cover:

- Valid path variables are converted to the expected data types.
- Invalid values return conversion errors per the HTTP contract.
- Missing resources return 404 Not Found.
- Self links contain the resource's exact identifier.
- Relation links to parent resources preserve the parent's path variable.
- Context paths and forwarded headers produce accurate public URIs in deployment environments.

Prefer checking the path portion or link relations rather than locking down the entire hostname and port in tests. Hosts can vary across development, testing, and production environments.

## 11. Common Mistakes

**Placeholder name does not match @PathVariable.** A mapping using {orderId} while the annotation references id can prevent Spring from binding the parameter. Keep names explicit and consistent.

**Passing variables in the wrong order to methodOn.** When a method has multiple path variables of the same type, the compiler will not catch swapped arguments. Cross-check the method signature and use descriptive parameter names.

**Manual URL string concatenation in assemblers.** Paths become duplicated and break easily when mappings change. Use linkTo(methodOn(...)) to generate links from mappings.

**Using slash for complex endpoints without checking the result.** slash simply appends segments to the builder. With multiple variables or nested mappings, use methodOn to reference the exact method.

**Hardcoding host or context path.** Links can break when the application runs behind a proxy or changes environments. Use request-based link generation and configure forwarded headers.

**Encoding values before passing them to the link builder.** Double encoding can corrupt identifiers. Pass raw values and let the URI builder handle context-appropriate encoding.

**Assuming a link proves a resource exists or the user has access.** Links only describe navigation targets. Services must still validate existence, authorization, and business rules on incoming requests.

## 12. Key Takeaways

@PathVariable maps placeholders in Spring MVC paths to method parameters. Spring HATEOAS uses WebMvcLinkBuilder.linkTo(methodOn(Controller.class).method(pathValue)) to construct links based on controller mappings and path variable values. With multiple variables, pass all values in the exact parameter order of the method.

linkTo(Controller.class).slash(id) is a concise way to append a segment to a class-level mapping; for complex endpoints, methodOn is usually clearer because it directly references the method and its signature. Query parameters are handled via @RequestParam, distinct from path variables, though both can participate in link building.

Keep placeholder and annotation names consistent, avoid manual URI concatenation, handle encoding properly, and configure forwarded headers when running behind a proxy. Test self links and relation links to confirm all path variables are placed accurately and clients can navigate via the URIs published by the server.
