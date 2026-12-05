# Missing Self Links

## Objectives

After this lesson, you will be able to recognize hypermedia responses that are missing a `self` link, identify common causes, and add the link using Spring HATEOAS. You will also be able to distinguish a resource's `self` link from a collection's `self` link, verify the `href` generated from controller mappings, and write tests to prevent regressions.

## 1. What role does a self link play?

The `self` relation points to the resource or representation currently being described. It tells clients the canonical address for re-accessing the resource, refreshing data, or storing a reference to that resource.

Example HAL response for an order:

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
    }
  }
}
```

The `self` link points to the current order. The `customer` link points to a related resource. The two links have distinct roles: clients can follow `self` to re-access the order and follow `customer` to discover customer information.

If a response lacks `self`, clients can still read the payload and use other links, but they lose a direct, consistent way to navigate back to the current resource itself. This is particularly inconvenient for generic clients, caches, or API browsers that rely on relations rather than assembling URLs manually.

## 2. Recognizing a response missing a self link

In HAL, the self link typically lives at `_links.self.href`. A response can be missing a self link in several ways:

**Only related links are present:**

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "customer": {
      "href": "/customers/7"
    }
  }
}
```

**Links exist, but a different relation is used:**

```json
{
  "id": "42",
  "_links": {
    "current": {
      "href": "/orders/42"
    }
  }
}
```

In the second example, the client cannot find the standard `self` relation, even though the URL points to the order itself. The `current` relation does not automatically carry the same semantics as `self`.

**No hypermedia section at all:**

```json
{
  "id": "42",
  "status": "PENDING"
}
```

This response is plain data JSON. If the API promises HAL, check the media type, message converters, and the return type of the controller method.

## 3. Common causes

Self links are commonly missing due to how representations are built or how responses are configured:

1. **Creating an `EntityModel` without passing links.** `EntityModel.of(order)` only wraps data. It cannot infer which endpoint should serve as the self link.
2. **The assembler adds only related links.** An assembler might add `customer`, `orders`, or `payment` while forgetting `self`.
3. **Using a custom relation for the resource itself.** For instance, `withRel("current")` creates a `current` relation, not `self`.
4. **Building URLs via strings or wrong arguments.** The `href` might miss a path variable, use the wrong mapping, or point to the wrong resource.
5. **Returning a plain DTO or entity.** If the controller does not return a hypermedia model, Spring HATEOAS has no link collection to serialize.
6. **Checking the wrong response format.** If the client receives plain JSON instead of HAL, the `_links` structure will not appear as expected.

When diagnosing, inspect from the controller down to the assembler and actual HTTP response. Verify what type the controller returns, which relations the assembler attaches, and which media type the request negotiates.

## 4. Adding a self link with linkTo and methodOn

With Spring MVC, the standard approach is to use `WebMvcLinkBuilder`. `methodOn(...)` references the controller method, while `linkTo(...)` generates the `href` from that method's mapping and arguments.

Example controller:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<Order> getOrder(@PathVariable UUID id) {
        Order order = orderService.getRequired(id);
        return assembler.toModel(order);
    }
}
```

The assembler always attaches the `self` relation when creating the model:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        Link self = linkTo(methodOn(OrderController.class)
                .getOrder(order.getId()))
                .withSelfRel();

        return EntityModel.of(order, self);
    }
}
```

Relevant imports:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

The key point is that `withSelfRel()` creates the standard `self` relation. Referencing `getOrder(order.getId())` ensures the `href` uses the exact mapping and identifier of the order being turned into a representation.

If the controller changes its mapping from `/orders/{id}` to another path, the link builder automatically follows the new mapping when the application is updated. This avoids bugs caused by assembling URL strings manually in the assembler.

## 5. Adding a self link directly to the model

If you do not need a dedicated assembler, you can add the link to the model right where the response is constructed:

```java
@GetMapping("/{id}")
public EntityModel<Order> getOrder(@PathVariable UUID id) {
    Order order = orderService.getRequired(id);

    EntityModel<Order> model = EntityModel.of(order);

    model.add(linkTo(methodOn(OrderController.class)
            .getOrder(id)).withSelfRel());

    return model;
}
```

This fits small controllers or simple examples. When multiple endpoints construct the same kind of representation, centralize the rules in an assembler so controllers do not build self links inconsistently.

You can add both a self link and related links:

```java
return EntityModel.of(
        order,
        linkTo(methodOn(OrderController.class)
                .getOrder(order.getId())).withSelfRel(),
        linkTo(methodOn(OrderController.class)
                .getOrders()).withRel("collection")
);
```

Here `self` points to the current order, while `collection` points to the list containing it. Do not use a single link to represent both relations.

## 6. Collection self link and item self links

A collection response may need self links at two levels:

- The collection's self link points to the endpoint returning the list.
- Each element's self link points to that element's detail endpoint.

Example HAL:

```json
{
  "_links": {
    "self": {
      "href": "/orders"
    }
  },
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      },
      {
        "id": "43",
        "_links": {
          "self": {
            "href": "/orders/43"
          }
        }
      }
    ]
  }
}
```

The item assembler can add the self link as follows:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .getOrder(order.getId())).withSelfRel()
        );
    }
}
```

The controller creates the collection and adds the collection-level self link:

```java
@GetMapping
public CollectionModel<EntityModel<Order>> getOrders() {
    CollectionModel<EntityModel<Order>> model =
            orderAssembler.toCollectionModel(orderService.findAll());

    model.add(linkTo(methodOn(OrderController.class)
            .getOrders()).withSelfRel());

    return model;
}
```

If you only add a self link to the collection, individual items may still lack self links. Conversely, if you only add self links to items, clients have no standard link to reload the entire collection. Identify which resource levels exist in the response and add self links at the appropriate levels.

## 7. Checking mappings and hrefs

When a self link is still incorrect after adding `withSelfRel()`, check the following:

- Does the method passed to `methodOn` refer to the right resource-reading endpoint?
- Does the path variable receive the current object's exact ID?
- Does the controller have a class-level mapping such as `@RequestMapping("/orders")`?
- Is the link builder matched to the web stack? Spring MVC uses `WebMvcLinkBuilder`; WebFlux uses the corresponding link builder API.
- Is the application behind a reverse proxy or context path where absolute hrefs need forwarded headers?
- Is the request asking for the HAL media type and is the application configured with the right converter?

Do not fix issues by hardcoding `http://localhost:8080/orders/42` in the assembler. That address will break in staging, production, or behind a proxy. A link builder derived from controller mappings is usually the right choice for internal endpoints.

If the API uses relative URIs, clients must resolve `href` against the response's base URI. If the API publishes absolute URIs, ensure scheme and host reflect the public address clients can reach.

## 8. Testing self links with MockMvc

Tests on HAL responses should verify that the `self` relation exists and its `href` points to the right resource:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith(
                    "/orders/" + orderId)));
```

If the API returns a collection, verify both the collection's self link and each element's self link:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
            .exists());
```

You can add the following assertions:

1. Different IDs produce self hrefs matching each respective resource.
2. Empty collections still include a collection-level self link.
3. Every item in a collection carries a self link when required by the API contract.
4. Self hrefs remain accurate when controller mappings change.
5. Responses return the exact media type requested by the client.

Assert the relations and meaningful URI portions per the contract, avoiding hardcoding test environment schemes or hosts unless they are part of the public contract.

## 9. Mistakes to avoid

**Returning plain entities or DTOs from hypermedia endpoints.** When an API promises HAL representations, return a Spring HATEOAS model type or a custom representation supporting links.

**Assuming `EntityModel` creates a self link automatically.** `EntityModel.of(order)` does not know which controller represents that object. Add the link explicitly.

**Using another relation instead of `self`.** `current`, `detail`, or `resource` do not share the standard semantics of `self`.

**Adding a self link pointing to the wrong level.** The collection link and each item link must point to their respective endpoints.

**Concatenating hrefs from IDs.** This easily drifts out of sync with mappings, context paths, and deployment configuration. Prefer `linkTo(methodOn(...))`.

**Treating a self link as a security mechanism.** A self link merely exposes a resource's URI. The server must still enforce authentication, authorization, and state checks when receiving requests.

## 10. Checklist for troubleshooting missing self links

When a HAL response lacks `_links.self`, check in order:

1. Confirm the client requests the HAL media type and the response carries the matching `Content-Type`.
2. Confirm the controller returns `EntityModel`, `CollectionModel`, or a representation model supporting links.
3. Check whether the assembler calls `withSelfRel()` or adds the `self` relation.
4. Verify `methodOn` references the right method and the right ID.
5. Check the collection-level self link and item-level self links separately.
6. Use MockMvc to inspect the actual relations and hrefs.

## Conclusion

A self link is the relation pointing to the current resource or representation. Spring HATEOAS does not automatically know every domain object's endpoint when you only call `EntityModel.of(order)`; add `withSelfRel()` via `linkTo(methodOn(...))` in an assembler or controller. For collections, verify both the list-level self link and each item's self link. Testing `_links.self.href` protects navigability and consistency across your hypermedia contract.
