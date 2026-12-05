# Limitations of EntityLinks in Spring HATEOAS

`EntityLinks` is a Spring HATEOAS abstraction that helps create links to item and collection resources based on resource type. It is useful when an application wants to build links without directly referencing controller classes. However, this abstraction only solves part of the problem of building hypermedia.

`EntityLinks` does not understand the entire business workflow, does not decide whether a user is allowed to perform an action, and does not fully describe the HTTP method or input payload of an operation. When an API has custom routes, nested resources, or state-dependent actions, it must be combined with other Spring HATEOAS tools and presentation logic.

## 1. What problem does EntityLinks solve?

In a resource-oriented API by convention, there are typically endpoints for collections and items:

~~~http
GET /orders
GET /orders/42
~~~

To create links to those two resources, code could reference the controller directly via `WebMvcLinkBuilder`. Yet in some cases, an assembler only needs to know the resource type and ID, without needing to know which controller implements the route.

`EntityLinks` provides an abstraction for this situation:

~~~java
Link item = entityLinks.linkToItemResource(Order.class, order.getId());
Link collection = entityLinks.linkToCollectionResource(Order.class);
~~~

These two calls express resource-level intent:

- `linkToItemResource(...)` creates a link to a specific item.
- `linkToCollectionResource(...)` creates a link to the collection of that resource type.

The application can attach relations after building the links:

~~~java
Link self = entityLinks
    .linkToItemResource(Order.class, order.getId())
    .withSelfRel();

Link orders = entityLinks
    .linkToCollectionResource(Order.class)
    .withRel(IanaLinkRelations.COLLECTION);
~~~

This approach reduces direct coupling to controller names and methods. However, it relies on metadata and conventions that the `EntityLinks` implementation can recognize.

## 2. Controllers must declare the resource type

For implementations based on Spring MVC controllers, `@ExposesResourceFor` indicates which resource type a controller exposes. The controller also needs mappings reflecting the collection and item routes.

~~~java
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
@ExposesResourceFor(Order.class)
public class OrderController {

    @GetMapping
    public CollectionModel<OrderDto> all() {
        // Return the orders collection.
        throw new UnsupportedOperationException("Illustrative example");
    }

    @GetMapping("/{id}")
    public EntityModel<OrderDto> one(@PathVariable Long id) {
        // Return a single order.
        throw new UnsupportedOperationException("Illustrative example");
    }
}
~~~

Once the controller is configured to expose `Order.class`, link-building components can use `Order.class` as the key to look up the matching mapping.

Example injecting the abstraction into an assembler:

~~~java
@Component
public class OrderLinks {

    private final EntityLinks entityLinks;

    public OrderLinks(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    public Link self(Order order) {
        return entityLinks
            .linkToItemResource(Order.class, order.getId())
            .withSelfRel();
    }

    public Link collection() {
        return entityLinks
            .linkToCollectionResource(Order.class)
            .withRel(IanaLinkRelations.COLLECTION);
    }
}
~~~

The example focuses on API usage. The application must enable the appropriate hypermedia configuration and ensure an `EntityLinks` implementation is registered in the application context. Configuration details may vary depending on the Spring HATEOAS version and web stack in use.

## 3. Limited to the item and collection model

The strength of `EntityLinks` is also its boundary: the abstraction is designed around locating item resources and collection resources by resource type.

It works well for paths with a relatively standard shape:

~~~text
/orders
/orders/42
~~~

However, many APIs have routes expressing richer business contexts:

~~~text
/orders/42/items
/orders/42/items/3
/orders/42/cancellations
/customers/7/orders
/reports/monthly
~~~

These routes may depend on multiple parameters, parent-child relationships, queries, or a specific action. A domain type like `Order.class` is not enough to describe every route related to an order.

For example, `linkToCollectionResource(Order.class)` can create a link to the orders collection, but it cannot infer on its own that in a specific context the client needs customer 7's order collection at `/customers/7/orders`.

For routes depending on multiple parameters or a specific method, reference the controller method directly using `WebMvcLinkBuilder`:

~~~java
Link customerOrders = linkTo(
    methodOn(CustomerOrderController.class).orders(customerId)
).withRel("https://api.example.com/rels/customer-orders");
~~~

This explicitly expresses the required endpoint and parameters. `EntityLinks` can still be used for standard item/collection links, while specialized route links are built with the appropriate builder.

## 4. Does not automatically create links for every business action

A resource may have many actions: cancel an order, confirm a payment, issue a refund, resend an invoice, or update a shipping address. These actions do not necessarily correspond to an item or collection resource.

Examples:

~~~http
POST /orders/42/cancel
POST /payments/91/refunds
PATCH /orders/42/shipping-address
~~~

`EntityLinks` cannot infer these action endpoints solely from `Order.class` or `Payment.class`. Nor does it know the HTTP method, request body, or business preconditions of each operation.

Use a link builder referencing a controller method or construct an explicit link:

~~~java
Link cancel = linkTo(
    methodOn(OrderController.class).cancel(order.getId())
).withRel("https://api.example.com/rels/cancel");
~~~

If you also need to advertise the HTTP method and input payload, use affordances together with a hypermedia format that supports affordances, such as HAL-FORMS. A plain link only provides a target and a relation; the relation must be documented so clients understand the operation's semantics.

## 5. Unaware of business state to decide links

`EntityLinks` builds links based on resource type and mapping. It does not check whether an order can be cancelled, whether payment has been confirmed, or which verification step a user has completed.

For example, only orders in the `PENDING` state can be cancelled:

~~~java
EntityModel<OrderDto> model = EntityModel.of(mapper.toDto(order));

model.add(orderLinks.self(order));

if (order.canBeCancelled()) {
    model.add(
        linkTo(methodOn(OrderController.class).cancel(order.getId()))
            .withRel("https://api.example.com/rels/cancel")
    );
}
~~~

Here, `EntityLinks` can build the self link. The `canBeCancelled()` condition from the domain/service decides whether the cancel link appears in the representation.

Keep the two responsibilities separate:

- EntityLinks locates resources by mapping.
- The domain/service or policy layer determines which actions are available in the current state.

Do not add action links merely because an endpoint exists. Clients should receive a set of links that accurately reflects the business context exposed by the API.

## 6. Does not replace authorization and security

The presence or absence of a link is not an authorization mechanism. Even if an API omits a cancel link, a client can still try sending a request directly to the cancel endpoint's URI.

The target endpoint must authenticate and authorize requests itself:

~~~java
@PostMapping("/{id}/cancel")
public EntityModel<OrderDto> cancel(@PathVariable Long id) {
    Order order = orderService.findById(id);

    authorizationService.assertCanCancel(order);
    Order updated = orderService.cancel(order);

    return orderAssembler.toModel(updated);
}
~~~

This snippet illustrates checking permissions before executing an operation. Actual checks may live in a service, method security, or policy layer depending on application architecture.

Check at least the following:

- Is the caller authenticated?
- Does the caller have permission on this specific object?
- Does the object belong to the caller's tenant or data scope?
- Does the current state permit the operation?
- Does the request satisfy any other business preconditions?

`EntityLinks` does not replace any of those steps. It only assists in constructing link addresses.

## 7. Dependent on controller metadata and mapping conventions

The controller-based implementation's ability to build links depends on controllers being declared consistently and the framework being able to recognize mappings.

Several situations can cause difficulties:

- The controller does not declare the resource type with the required annotation.
- Item or collection mappings do not follow conventions supported by the implementation.
- Multiple controllers expose the same domain type.
- Routes require parent parameters or extra parameters that the abstraction cannot infer.
- Mappings are generated dynamically or rely on special configuration.

For example, two controllers expose `Order.class` for two different APIs:

~~~java
@RestController
@RequestMapping("/orders")
@ExposesResourceFor(Order.class)
class PublicOrderController {
    // Public API.
}

@RestController
@RequestMapping("/admin/orders")
@ExposesResourceFor(Order.class)
class AdminOrderController {
    // Admin API.
}
~~~

In this case, knowing only `Order.class` is insufficient to specify whether to build a link to the public route or the admin route. Do not rely on component scan order or assume the implementation will pick the desired controller.

Choose an explicit approach: use a specific controller method, separate resource types/representations by contract, or configure an implementation that resolves a unique mapping.

## 8. Coupling between domain type and API contract

Public APIs usually use DTOs or representation models, whereas `EntityLinks` accepts a class as the resource type identifier. In examples, that class is often a domain type such as `Order.class`.

This creates a link between the presentation layer and domain types. That link can be convenient, but it also has limitations:

- One domain type may be represented by multiple different DTOs.
- One DTO may aggregate data from multiple domain types.
- One domain type may be exposed through multiple APIs with different URIs.
- Changes to domain structure should not necessarily change public URI contracts.

Do not return JPA entities directly over HTTP just because `EntityLinks` accepts `Order.class`. Still convert entities/domain objects to DTOs before building representations:

~~~java
OrderDto dto = mapper.toDto(order);

EntityModel<OrderDto> model = EntityModel.of(
    dto,
    entityLinks.linkToItemResource(Order.class, order.getId())
        .withSelfRel()
);
~~~

In this example, the domain type is only used as a lookup key to locate the mapping; the response content remains a DTO. If an API has multiple representations for the same domain type, decide clearly whether relations and links can be shared or require separate endpoints.

## 9. Does not guarantee URIs remain stable forever

`EntityLinks` generates URIs from existing mappings. If a mapping changes, the URIs produced in subsequent responses can also change.

For example:

~~~text
/orders/42
/api/v2/orders/42
~~~

A link-building tool saves code from assembling URLs manually, but it does not inherently guarantee URI permanence. URI stability is a commitment in API contract design and operations.

To keep clients less coupled to path structures:

- Maintain relations with stable semantics.
- Advertise links in representations rather than requiring clients to assemble URLs.
- Have a compatibility or redirect policy when URIs must change.
- Test relations and links as part of the API contract.
- Document changes that affect clients.

Relations and URIs play different roles: the relation describes what a link means; the href identifies the current target. Keeping relations stable does not automatically guarantee an endpoint always exists, but it helps clients recognize link types across routing changes.

## 10. Limitations when describing reactive APIs

`EntityLinks` is a general abstraction, yet its implementations and controller integration depend on the web stack and Spring HATEOAS version in use. Do not assume every configuration pattern based on Spring MVC controllers applies as-is to reactive controllers.

For WebFlux applications needing links from reactive controller methods and request contexts, `WebFluxLinkBuilder` is the dedicated tool:

~~~java
Mono<Link> self = linkTo(
    methodOn(ReactiveOrderController.class).one(orderId)
).withSelfRel();
~~~

The result is a `Mono<Link>`, so it must be combined with data using `flatMap`, `map`, or `Mono.zip`. Verify `EntityLinks` implementations and WebFlux support for the exact version you use; if you need to reference a specific reactive controller method, using the reactive builder is more direct.

## 11. Choosing the right tool for each link type

There is no need to force every link through a single abstraction. Choose the tool to fit the goal:

| Need | Suitable tool |
|---|---|
| Item/collection link by resource type | `EntityLinks` |
| Link to a specific Spring MVC method | `WebMvcLinkBuilder` |
| Link to a specific Spring WebFlux method | `WebFluxLinkBuilder` |
| URI outside controller mappings or configured URI | `Link.of(...)` or an appropriate URI builder |
| Search pattern with variables | URI template and templated `Link` |
| Describing action method and input payload | Affordances and an affordance-capable format |
| Deciding which links are published | Assembler combined with domain/service or policy |

An assembler can combine multiple link sources:

~~~java
EntityModel<OrderDto> model = EntityModel.of(mapper.toDto(order));

model.add(
    entityLinks.linkToItemResource(Order.class, order.getId())
        .withSelfRel()
);

model.add(
    linkTo(methodOn(OrderController.class).cancel(order.getId()))
        .withRel("https://api.example.com/rels/cancel")
);
~~~

The self link uses the resource-based abstraction; the cancel link directly references the endpoint method. This combination fits well when two links have different construction requirements.

## 12. Testing boundaries and link contracts

Tests should not merely verify that `EntityLinks` returns a URI. Verify that links point to the right route, carry the right relation, and are published in the right context.

Example testing a HAL response:

~~~java
mockMvc.perform(
        get("/orders/42").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.collection.href").exists());
~~~

For state-dependent actions, test both branches:

~~~java
// Order can be cancelled: cancel relation appears.
mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/cancel'].href"
    ).exists());

// Order cannot be cancelled: cancel relation does not appear.
mockMvc.perform(get("/orders/43").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/cancel']"
    ).doesNotExist());
~~~

Additionally, test that:

- Controllers expose the right resource type.
- Item and collection links are built from the intended mappings.
- No ambiguous mappings exist when multiple controllers expose the same type.
- Nested routes preserve both parent and child IDs.
- Action links respect state and policies.
- Endpoints reject unauthorized requests even when the caller knows the URI.
- Relations remain preserved when mappings change.
- DTOs do not leak internal fields just because links are built from domain types.

## 13. Controlled workflow for using EntityLinks

When considering `EntityLinks`, follow this sequence:

1. Identify resources that have collection and item routes following clear conventions.
2. Declare the resource type exposed by each controller.
3. Verify the `EntityLinks` implementation is configured and recognizes mappings.
4. Use `linkToItemResource` or `linkToCollectionResource` for standard links.
5. Use controller-method builders for nested routes, custom routes, or specific actions.
6. Use assemblers to combine links with DTOs and business conditions.
7. Use affordances if clients need to discover HTTP methods and input payloads.
8. Enforce authorization at target endpoints rather than relying on link presence.
9. Test relations, URIs, state conditions, and contract compatibility.

`EntityLinks` is useful when an API has a consistent item/collection model and wants to build links without directly depending on controller classes. Its limitations emerge when an API needs to express custom routes, multi-level relationships, business actions, or context-dependent access permissions. Combining `EntityLinks` with controller link builders, assemblers, affordances, and business policies keeps hypermedia representations accurate while maintaining a clear boundary between resource locating and business decisions.