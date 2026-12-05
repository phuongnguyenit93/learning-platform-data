# Links for GET in Spring HATEOAS

In a REST API, clients often need a way to discover resource retrieval endpoints. Instead of concatenating paths from identifiers or hardcoding URLs in the application, the server can expose links pointing to `GET` controller methods. Spring HATEOAS supports building these links from Spring MVC mappings using `WebMvcLinkBuilder`, `linkTo(...)`, and `methodOn(...)`.

A GET link can point to the current resource itself via the `self` relation, to a collection via a domain relation such as `orders`, or to a related resource such as `customer`. When serialized to HAL, the client reads the relation and `href` to continue navigating. This lesson focuses on creating links for GET endpoints, handling query parameters, organizing links in controllers/assemblers, and testing responses.

## 1. What Is a GET Link?

A GET link is a hypermedia link leading to a URI that the client uses to retrieve a representation via HTTP `GET`. For example, an order representation might expose:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/customers/7"
    },
    "orders": {
      "href": "/orders"
    }
  }
}
```

The client can send a GET to `/orders/42` to read the order, follow the `customer` link to read the associated customer, or follow the `orders` link to return to the collection.

In basic HAL, a link typically exposes a relation and a target URI. It does not always carry an HTTP method field. That a link points to a GET endpoint is determined by resource design, mappings, and the API contract. If you need to describe additional operations or affordances, consider Spring HATEOAS's advanced capabilities and media types that support them.

## 2. Why Build Links from Controller GET Mappings?

If the client constructs URIs manually like `"/orders/" + id`, it must know the server's path structure. When the server changes a mapping, the client may keep calling the old URL. Links published by the server allow the client to obtain the current URI from the response.

In a Spring MVC application, `WebMvcLinkBuilder` creates links based on controller mapping annotations. This approach offers several benefits:

- Reduces path duplication across multiple places in the application.
- Links automatically reflect mappings when paths or path variables change.
- Path variable and query parameter values can be passed to construct concrete URIs.
- Helps controllers or assemblers express navigation paths with meaningful relations.
- Makes it easy to test links exposed alongside representations.

Building links from mappings does not by itself guarantee client compatibility. Clients still have to read relations and follow `href`; if a client ignores links and continues concatenating URIs manually, it remains coupled to the URL structure.

## 3. Declaring a GET Endpoint in a Controller

Suppose an order management API has an endpoint to read a single order by ID:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    OrderView getOrder(@PathVariable UUID id) {
        Order order = orderService.getRequired(id);
        return new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );
    }
}
```

`@RequestMapping("/orders")` declares the controller's base path; `@GetMapping("/{id}")` declares the endpoint to read a single item. The combined URI has the form `/orders/{id}`.

To create a link to this method, reference the right controller and pass arguments corresponding to the mapping. Spring HATEOAS will use the annotation metadata to build the URI.

## 4. Creating a Self Link for a GET Endpoint with linkTo and methodOn

Two commonly used methods in Spring MVC are:

- `methodOn(Controller.class).method(arguments...)` creates a reference to the controller method and the arguments needed to analyze the mapping.
- `linkTo(...)` turns that reference into a builder to construct the URI and attach a relation.

Example of creating a self link to the order's GET endpoint:

```java
Link self = linkTo(methodOn(OrderController.class).getOrder(orderId))
        .withSelfRel();
```

Then add the link to the model:

```java
OrderView view = orderService.getOrderView(orderId);

EntityModel<OrderView> model = EntityModel.of(
        view,
        linkTo(methodOn(OrderController.class).getOrder(orderId)).withSelfRel()
);
```

`methodOn` does not execute the `getOrder` method and does not query the database. It creates a reference so Spring HATEOAS can read the mapping metadata. Therefore, do not use `methodOn` as a way to invoke services or execute business logic.

`withSelfRel()` attaches the standard `self` relation, meaning the generated URI points to the resource being represented. For links to other resources, use an appropriate relation such as `customer` or a custom relation defined in the API contract.

## 5. Creating GET Links for a Collection

A controller often has a GET endpoint that returns a collection:

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> listOrders() {
    List<Order> orders = orderService.findAll();

    List<EntityModel<OrderView>> items = orders.stream()
            .map(order -> {
                OrderView view = new OrderView(
                        order.getId(),
                        order.getStatus().name(),
                        order.getTotal()
                );

                return EntityModel.of(
                        view,
                        linkTo(methodOn(OrderController.class)
                                .getOrder(order.getId())).withSelfRel()
                );
            })
            .toList();

    return CollectionModel.of(
            items,
            linkTo(methodOn(OrderController.class).listOrders()).withSelfRel()
    );
}
```

In this example, each item has a self link pointing to the detail GET endpoint, while `CollectionModel` has a self link pointing to the list GET endpoint. The two links belong to two different representations.

For larger applications, move creating `EntityModel<OrderView>` into a `RepresentationModelAssembler`. Then the assembler creates the self link for each item, while the controller or a dedicated component adds collection-level links. Do not add an item's self link a second time after the assembler has already created it.

## 6. Creating GET Links to Related Resources

A representation can expose links to GET endpoints of related resources. For example, an order has a customer who owns the order:

```java
@GetMapping("/{id}")
EntityModel<OrderView> getOrder(@PathVariable UUID id) {
    Order order = orderService.getRequired(id);

    OrderView view = new OrderView(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
    );

    return EntityModel.of(
            view,
            linkTo(methodOn(OrderController.class).getOrder(id)).withSelfRel(),
            linkTo(methodOn(CustomerController.class)
                    .getCustomer(order.getCustomerId())).withRel("customer")
    );
}
```

`customer` is a relation describing the relationship between the order and the customer. The target controller needs a corresponding GET mapping, such as `@GetMapping("/{id}")` in `CustomerController`.

Relations should have stable and clear semantics. Use standard relations when a suitable relationship exists; if using a custom relation such as `customer`, define it in the API contract and use it consistently.

## 7. GET Links with Query Parameters

GET endpoints often accept query parameters for filtering, searching, or pagination. Spring HATEOAS can build links by passing query parameter values into the controller method.

Example controller searching orders by status:

```java
@GetMapping("/search")
CollectionModel<EntityModel<OrderView>> searchOrders(
        @RequestParam(required = false) OrderStatus status) {
    // Search orders by status.
}
```

Creating a link to search results:

```java
Link pendingOrders = linkTo(methodOn(OrderController.class)
        .searchOrders(OrderStatus.PENDING))
        .withRel("pending-orders");
```

Values passed to `methodOn` are used to build the URI according to the method's mapping and parameters. If an optional parameter is `null`, how the query parameter is rendered depends on the mapping and URI builder rules; check the actual URI in the response.

If the API lets clients fill in search values themselves, a URI template may be more appropriate, such as `/orders/search{?status}`. When the server already knows a specific value such as `PENDING`, a concrete link is usually easier to use.

With multiple filtering, sorting, and pagination parameters, preserve the full query context in navigation links. Avoid creating links that keep `page` while dropping `status` or `sort`, as the client could navigate into a different result set.

## 8. GET Links and HTTP GET Semantics

HTTP GET is designed to retrieve representations and has safe semantics: the request does not ask the server to perform a business state change. GET is also idempotent: sending the same request again does not change the business outcome requested by that request itself.

Therefore, links used for reading resources, viewing collections, searching, or fetching the next page typically point to GET endpoints. Actions that mutate data such as creating, cancelling, approving, or paying for an order need endpoints and HTTP methods aligned with their semantics.

Do not declare a state-mutating endpoint with `@GetMapping` just to make navigation look simple. Clients, proxies, and caches may assume GET is a read operation and automatically retry or cache responses. State-changing actions must use an appropriate method, such as POST, PUT, PATCH, or DELETE depending on the contract.

A basic HAL link does not necessarily include an HTTP method. Thus, a `cancel` relation in plain HAL does not by itself tell the client whether to send POST or DELETE. If you need to describe affordances or richer operations, evaluate affordances in Spring HATEOAS and media types like HAL-FORMS, while maintaining contract documentation for methods and payloads.

## 9. Organizing GET Links in an Assembler

When multiple controllers need to create representations for the same resource type, `RepresentationModelAssembler` helps centralize conversion and link-building logic in one place.

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        UUID id = order.getId();
        OrderView view = new OrderView(
                id,
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class).getOrder(id)).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .getCustomer(order.getCustomerId())).withRel("customer")
        );
    }
}
```

Controller using the assembler:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> listOrders() {
        CollectionModel<EntityModel<OrderView>> collection =
                assembler.toCollectionModel(orderService.findAll());

        collection.add(linkTo(methodOn(OrderController.class).listOrders())
                .withSelfRel());
        return collection;
    }
}
```

The assembler creates the self link and customer link for each item. The controller creates the self link for the collection. This separation avoids code duplication and reduces the risk of an item receiving multiple self links.

## 10. Checking Public URIs and Deployment Environments

`WebMvcLinkBuilder` generally relies on the current request to build URIs. If the application runs behind a reverse proxy, ingress, or load balancer, internal requests may use a different host and port than the public address clients access.

Verify that generated links have the correct scheme, host, port, context path, and public path. Forwarded-header configuration should only trust controlled proxies; do not trust forwarded headers from untrusted clients because they can cause the application to generate forged URIs.

In development environments, links may be relative or absolute URIs depending on configuration and request context. Tests should not assume a fixed host if the host is not part of the contract. If the contract requires absolute URIs, verify the public host in an appropriate integration environment.

## 11. Testing GET Links with MockMvc

HTTP tests should verify that the response has the proper status, HAL media type, and links pointing to the correct GET endpoints.

Example checking an item's self link:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/orders/" + orderId)));
```

Checking collection and item links:

```java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

`orders` must match the collection relation configured in the application. Beyond checking that `href` exists, verify that item URIs differ across different items and that each URI can actually be called with GET.

A traversal test can read an `href` from the HAL response and then call that URI using MockMvc or an HTTP client. This confirms the client can navigate based on server-provided links rather than relying on paths hardcoded in the test client.

## 12. Common Mistakes When Creating GET Links

**Concatenating URIs with strings.** Paths get duplicated in multiple places and easily break when mappings change. Use `linkTo(methodOn(...))` when building links from Spring MVC controllers.

**Using the wrong relation.** Links to the current resource should use `self`; links to collections or related resources need relations with appropriate semantics.

**Confusing item links with collection links.** A collection's self link points to the list; each item's self link points to that item's detail endpoint.

**Adding the self link multiple times.** If the assembler already creates the self link for each item, the controller should only add collection-level links or other relations.

**Using GET to mutate state.** GET must preserve safe and idempotent read semantics. Actions that modify data must use an appropriate HTTP method.

**Assuming a HAL link fully describes method and payload.** Basic links primarily provide a relation and URI; operation contracts need additional description when clients require them.

**Failing to verify URIs behind a proxy.** Links may contain an internal host or wrong scheme. Test forwarded-header configuration and public addresses.

## 13. Practical Exercise and Completion Criteria

Build an order API with the following GET links:

1. Create a detail GET endpoint `/{id}` and expose a self link from the controller mapping.
2. Create a collection GET endpoint and expose a self link for the collection.
3. Ensure each item in the collection has its own self link.
4. Add a `customer` relation pointing to the related customer's GET endpoint.
5. Create a GET search link with a status query parameter.
6. Move representation creation and item link logic into a `RepresentationModelAssembler`.
7. Verify the HAL response has the expected `_links` and `_embedded`.
8. Use a test client to read relations and invoke the received URIs.
9. Change the detail GET mapping, re-run tests, and verify that links update accordingly.
10. Confirm that GET endpoints only read data and do not perform business state mutations.

You have mastered creating links for GET when you can use `WebMvcLinkBuilder` to generate URIs from mappings, choose the right relations for items and collections, include query parameters in links, organize logic in assemblers, and test HAL over HTTP. When clients genuinely follow `href`, the API can evolve its URI structure with minimal client coupling to internal paths.
