# Self Link for an Entity

A response representing a single resource typically needs to tell the client the URI to re-access that resource itself. In HATEOAS, this relationship is represented by a link with the `self` relation. With Spring HATEOAS, you can attach a self link to an `EntityModel` using `withSelfRel()` and build the URI from a controller mapping using `linkTo(...)` combined with `methodOn(...)`.

The self link is an important part of the hypermedia contract. Clients can use it to re-open the resource, refresh data, store a reference, or continue discovering other relations. Clients do not need to construct URLs from entity IDs and server route conventions.

## What does `self` signify?

A link has two primary pieces of information:

- `rel` describes the relationship between the link and the resource being represented.
- `href` provides the target URI for the client to follow that relationship.

With the `self` relation, the target URI identifies the current resource itself. For example, an order response might contain:

```json
{
  "id": "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042",
  "status": "PENDING",
  "totalAmount": 125000,
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042"
    }
  }
}
```

`id` is the identifier data published by the API; `self.href` is the address for the client to access the resource. The two pieces of information are related but do not replace each other. A client can display the order ID from `id` while following `self` to fetch the latest representation.

`self` is also not synonymous with every operation that can be performed on the resource. For example, `self` typically points to the resource-reading endpoint; a cancel action should be advertised using a separate relation such as `cancel`. Having a self link does not mean the user is authorized to invoke every HTTP method on that URI.

## Creating a self link from a controller mapping

Spring HATEOAS provides `WebMvcLinkBuilder` to build URIs from Spring MVC mappings. Commonly used APIs are:

- `methodOn(Controller.class).method(arguments)` describes the controller method and routing arguments.
- `linkTo(...)` converts the method description into a link based on the declared mapping.
- `withSelfRel()` assigns the standard `self` relation to the link.

Suppose a controller exposes an order detail endpoint at `GET /api/orders/{id}`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderDto> one(@PathVariable UUID id) {
        Order order = service.findById(id);
        return assembler.toModel(order);
    }
}
```

The assembler builds the response data and self link:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(
                order.getId(),
                order.getStatus().name(),
                order.getTotalAmount());

        return EntityModel.of(dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel());
    }
}
```

`OrderDto` is the response DTO, while `Order` is the domain object returned by the service. The DTO can be defined as a record:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderDto(
        UUID id,
        String status,
        BigDecimal totalAmount
) {
}
```

When `toModel` is called, the assembler extracts the ID from the entity to invoke the matching controller method. Spring HATEOAS inspects the `/api/orders` and `/{id}` mappings, then generates a URI containing that ID. If the route changes, the link builder uses the new mapping without requiring the assembler to manually update URL strings.

## Attaching a self link directly to EntityModel

If a separate assembler is not needed, you can create `EntityModel` directly in the controller or a small mapper:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;

EntityModel<OrderDto> model = EntityModel.of(dto);
model.add(linkTo(methodOn(OrderController.class)
        .one(order.getId())).withSelfRel());
```

`EntityModel.of(content, links...)` also lets you pass links upon initialization:

```java
EntityModel<OrderDto> model = EntityModel.of(
        dto,
        linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel());
```

Both approaches produce an `EntityModel` containing data and links. Initializing with links is concise when there are few links; calling `add(...)` is useful when links are added conditionally or across multiple steps. For applications with multiple endpoints returning the same resource type, an assembler keeps self-link creation rules consistent.

## Self links for collections and items

A collection and each entity inside that collection are resources at two different levels. The collection has a self link pointing to the collection itself; each element has a self link pointing to that element's detail resource.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

public CollectionModel<EntityModel<OrderDto>> all() {
    List<EntityModel<OrderDto>> orders = service.findAll().stream()
            .map(assembler::toModel)
            .toList();

    return CollectionModel.of(orders,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
}
```

In this example, `assembler.toModel` creates an individual self link for each order. `CollectionModel.of` adds a self link for the collection. Thus, clients can follow the collection's self link to access the list and follow an item's self link to open that order's details.

## Reading the self link in HAL

When a response is serialized as HAL, Spring HATEOAS places links inside `_links`. The relation is the property name inside this section:

```json
{
  "id": "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042"
    }
  }
}
```

Clients should look up `_links.self.href` by relation rather than assuming the URI always follows `/api/orders/{id}`. When the server moves the route to `/v2/purchases/{id}`, a client following the self link can still obtain the new URI from the response. This is one of the key benefits of hypermedia: the server controls addresses, while the client relies on advertised relations.

For standard relations, Spring HATEOAS also provides the `IanaLinkRelations.SELF` constant. `withSelfRel()` is a direct and readable way to create a self link; relation constants are helpful when comparing or looking up relations in code.

## Self links and other relations

A representation typically has multiple links with distinct meanings. For example:

| Relation | Meaning in an order resource |
| --- | --- |
| `self` | URI of the current order itself. |
| `orders` | Order collection. |
| `customer` | Customer associated with the order. |
| `invoice` | Invoice for the order. |
| `cancel` | Endpoint or affordance to cancel the order if available. |

An assembler can create multiple links at once:

```java
EntityModel<OrderDto> model = EntityModel.of(dto,
        linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel(),
        linkTo(methodOn(OrderController.class)
                .all()).withRel("orders"));

if (order.canBeCancelled()) {
    model.add(linkTo(methodOn(OrderController.class)
            .cancel(order.getId())).withRel("cancel"));
}
```

The self link identifies the current resource; other relations open related resources or capabilities. Do not assign `self` to a link pointing to a collection or an action. Each relation must accurately reflect the link's relationship to the returned representation.

## Testing the self link

HTTP tests verify that the controller returns the right media type, includes the self link, and points to the right entity. Example with MockMvc:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void detailContainsSelfLinkToRequestedOrder() throws Exception {
        String id = "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042";

        mockMvc.perform(get("/api/orders/{id}", id)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href")
                        .value(endsWith("/api/orders/" + id)));
    }
}
```

The test needs order data with the corresponding UUID in a fixture or test database. If the application runs behind a reverse proxy or uses a context path, configure forwarded headers appropriately and test the generated URI in the deployment environment. Avoid locking tests to a local hostname if the hostname can change; check the path portion or verify the URI based on environment configuration.

Common mistakes when creating self links:

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Missing `_links.self` | Returning a plain DTO or forgetting to add the link to the model. | Return `EntityModel`/`RepresentationModel` and add the self link. |
| Self link points to the collection | Using `all()` instead of the detail method when building an entity link. | Use `methodOn(...).one(entity.getId())`. |
| URI contains the wrong ID | Reading the wrong ID, passing the wrong parameter, or mapping to the wrong controller method. | Use the ID of the entity being converted and test href. |
| URL breaks when routes change | Concatenating URL strings manually. | Build links from mappings with `linkTo` and `methodOn`. |
| Treating the self link as access permission | Client assumes having a link means calling it is always allowed. | Verify authentication, authorization, and state at the endpoint on every request. |

## Design principles

- Every resource representation should have a self link accurately identifying that resource.
- Generate hrefs from controller mappings so URIs stay in sync with route changes.
- Use `withSelfRel()` for the `self` relation; reserve distinct relations for collections and actions.
- Generate self links for each item and a separate self link for the collection when returning a list.
- Test both the presence and target of the self link in HAL responses.
- Treat the self link as navigation metadata; the endpoint remains responsible for authentication and authorization checks.

When `EntityModel` carries an accurate self link, clients can discover the entity's URI from the response and continue working with the resource without needing to know the server's internal route structure in advance. This clarifies the API contract and lets the server reorganize URIs while keeping the meaning of the `self` relation intact.
