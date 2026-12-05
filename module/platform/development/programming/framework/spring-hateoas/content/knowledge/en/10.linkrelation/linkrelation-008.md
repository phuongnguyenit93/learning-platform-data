# Collection Relations

When a REST API returns a collection of resources, clients need to know what type of resource the items in that collection represent. In HAL, embedded items live inside the `_embedded` property and are grouped under a relation name. This relation name is called the collection relation.

Spring HATEOAS lets you define the collection relation name using the `@Relation` annotation. This allows an API to publish a collection of orders under the name `orders`, a collection of customers under `customers`, or a collection of line items under `items`. That name becomes part of the representation structure that clients use to read data.

This lesson focuses on the meaning of collection relations, how Spring HATEOAS selects relation names, how to customize them with `@Relation`, how to distinguish names inside `_embedded` from link relations inside `_links`, and how to test the HAL contract.

## 1. What Is a Collection Relation?

A collection resource represents a set of resources of the same kind. For example, `/api/orders` represents the collection of orders, while `/api/orders/42/items` represents the line items of order 42.

When the server returns a collection in HAL, items are typically represented inside `_embedded`. The property name holding the list is the collection relation:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PENDING"
      },
      {
        "id": 43,
        "status": "PAID"
      }
    ]
  }
}
~~~

In this example, `orders` is the collection relation. It tells the client that the embedded items are orders. This name is significant in the representation contract because clients access the list via the `_embedded.orders` key.

Collection relations serve three important roles:

- Distinguishing the type of items embedded within a representation.
- Helping clients locate collections by domain meaning rather than Java class name.
- Keeping the response structure stable when internal implementations change.

Relation names should reflect the resource semantics published by the API. Do not name them after database tables, repositories, or application packages.

## 2. Distinguishing Collection Relations from Link Relations

HAL has two areas that commonly contain relation names:

- `_embedded` holds embedded resources; the key name underneath is the collection relation.
- `_links` holds navigation links; the key name underneath is the link relation.

For example, a customer representation might publish a link to the customer's orders collection:

~~~json
{
  "id": 7,
  "name": "Nguyen An",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/customers/7"
    },
    "orders": {
      "href": "https://api.example.com/api/customers/7/orders"
    }
  }
}
~~~

Here, `orders` is a link relation. It tells the client that the link leads to the customer's collection of orders.

When the client follows that link, the server might return:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/api/customers/7/orders"
    },
    "customer": {
      "href": "https://api.example.com/api/customers/7"
    }
  }
}
~~~

In the second response, `orders` is a collection relation inside `_embedded`. The `orders` in the first response and `orders` in the second response share the same name, yet their locations and roles differ: one describes a link to a collection, and the other describes the type of elements in an embedded collection.

The two names may match to keep semantics consistent, but they are neither the same field nor the same operation. `@Relation(collectionRelation = "orders")` controls the collection relation name; it does not automatically add an `orders` link into `_links`. To publish a link, the controller or assembler must still create the link separately.

## 3. Customizing Collection Relations with @Relation

Spring HATEOAS provides the `@Relation` annotation in the `org.springframework.hateoas.server.core` package. This annotation lets you specify the relation for a single resource and the relation for a collection containing that resource type.

Order DTO example:

~~~java
import org.springframework.hateoas.server.core.Relation;

@Relation(
        value = "order",
        collectionRelation = "orders"
)
public record OrderRepresentation(
        Long id,
        String status,
        long total
) {
}
~~~

In the annotation:

- `value` sets the relation name for a single item when a relation provider needs to represent that resource type.
- `collectionRelation` sets the relation name used for a collection containing items of that type.

When the collection is serialized to HAL, the `orders` collection relation produces the `_embedded.orders` key. Declaring this makes the relation name explicit right on the representation type and avoids relying on name inference from the class name.

If you only need to customize the collection name, you can declare:

~~~java
@Relation(collectionRelation = "orders")
public record OrderRepresentation(
        Long id,
        String status
) {
}
~~~

In a Java project, each public type in these examples belongs in its own source file. Apply the annotation to the representation type used to serialize collection items, not to a persistence entity merely because it is stored in the database.

## 4. How Does Spring HATEOAS Choose Relation Names?

Spring HATEOAS uses `LinkRelationProvider` to determine relation names for representation types. The provider can read metadata from `@Relation` or infer relations according to configured rules.

When a type has `@Relation`, the declared values provide explicit relation names. Without the annotation, the name may be inferred from the content type and the active provider. The outcome depends on configuration and the Spring HATEOAS version, so do not assume every class name will automatically pluralize under one fixed rule.

For instance, if a class is named `OrderRepresentation`, a provider might infer a relation from the type name. If the API requires the exact name `orders`, declaring `collectionRelation` explicitly keeps the contract clear and less dependent on the provider.

For applications with global relation conventions, Spring HATEOAS lets you configure a custom `LinkRelationProvider`. This is useful when applying a shared naming policy across many resources. However, for a specific collection whose business name must be guaranteed, `@Relation` is usually easier to read and test.

## 5. Combining @Relation with RepresentationModelAssembler

An assembler converts domain objects into representations. The collection relation is declared on the representation type; the assembler populates the data and links for each item.

Illustrative domain object:

~~~java
import java.time.Instant;

public record Order(
        Long id,
        String status,
        long total,
        Instant createdAt
) {
}
~~~

Representation:

~~~java
import org.springframework.hateoas.server.core.Relation;
import java.time.Instant;

@Relation(value = "order", collectionRelation = "orders")
public record OrderRepresentation(
        Long id,
        String status,
        long total,
        Instant createdAt
) {
}
~~~

Assembler:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<
                Order,
                EntityModel<OrderRepresentation>
        > {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        OrderRepresentation representation = new OrderRepresentation(
                order.id(),
                order.status(),
                order.total(),
                order.createdAt()
        );

        return EntityModel.of(
                representation,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel()
        );
    }
}
~~~

The assembler returns `EntityModel<OrderRepresentation>`. Each item carries the fields selected for the API and a `self` link. When `EntityModel` instances are placed into a collection, the relation provider can use the `collectionRelation` declared on `OrderRepresentation` to name the embedded section.

The assembler does not need to construct `_embedded.orders` manually. Resolving the collection name belongs to relation metadata and hypermedia serialization. Thus, the same assembler can be reused across multiple collections while preserving the representation type's relation rules.

## 6. Building Collections and Publishing Links

Suppose a service returns a list of orders:

~~~java
import java.util.List;

public interface OrderService {
    List<Order> findAll();
    Order getRequired(Long id);
}
~~~

The controller uses the assembler to build the collection:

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
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler
    ) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderRepresentation> one(@PathVariable Long id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        return assembler.toCollectionModel(orderService.findAll())
                .add(linkTo(methodOn(OrderController.class)
                        .all()).withSelfRel());
    }
}
~~~

`toCollectionModel` converts each `Order` into an `EntityModel<OrderRepresentation>` via `toModel`. `CollectionModel` wraps the elements and carries the collection-level `self` link. When Spring HATEOAS serializes the HAL response, the collection relation name is obtained from the representation type's metadata.

Illustrative response:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PENDING",
        "total": 1250000,
        "createdAt": "2026-11-20T08:30:00Z",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders"
    }
  }
}
~~~

Here, `@Relation` produces the embedded `orders` key; the `self` link is added separately in the controller. If another resource needs a link to this collection, that resource's assembler can add an `orders` relation pointing to the `all` endpoint.

## 7. Nested Collection Relationships

A parent resource can link to a child collection. For example, a customer has a collection of orders:

~~~java
@RestController
@RequestMapping("/api/customers")
public class CustomerController {

    @GetMapping(value = "/{customerId}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<CustomerRepresentation> one(
            @PathVariable Long customerId
    ) {
        Customer customer = customerService.getRequired(customerId);

        return EntityModel.of(
                customerAssembler.toRepresentation(customer),
                linkTo(methodOn(CustomerController.class)
                        .orders(customerId)).withRel("orders")
        );
    }

    @GetMapping(
            value = "/{customerId}/orders",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public CollectionModel<EntityModel<OrderRepresentation>> orders(
            @PathVariable Long customerId
    ) {
        customerService.getRequired(customerId);
        return orderAssembler.toCollectionModel(
                orderService.findByCustomer(customerId)
        ).add(
                linkTo(methodOn(CustomerController.class)
                        .orders(customerId)).withSelfRel()
        );
    }
}
~~~

This is an integration snippet; the corresponding services and assemblers are assumed to be declared. The customer resource publishes the `orders` link relation. When the client follows the link, the returned collection uses the `orders` collection relation inside `_embedded` thanks to the metadata on `OrderRepresentation`.

Separating a child collection endpoint is advantageous when the collection is large, needs filtering or pagination, or needs to be accessed independently by clients. If the set is small and always needed alongside the parent resource, the API can choose to embed simple DTOs directly in the parent representation. In that case, the embedded data does not necessarily need individual links per item.

## 8. Choosing Collection Relation Names

A collection relation name is part of the API contract. Choose a name that is meaningful to clients and keep it stable.

| Resource Type | Suggested Collection Relation |
| --- | --- |
| Order | orders |
| Customer | customers |
| Line item | items |
| Comment | comments |
| Transaction | transactions |

Some guidelines:

1. Use a noun or relation name that describes the type of elements in the collection.
2. Use the same name for the same concept across corresponding endpoints.
3. Avoid exposing Java class names, repository names, or table names as part of the contract.
4. Avoid renaming relations already used by clients; if a rename is necessary, treat it as an API contract change.
5. Test the actual relation name in the HAL output.

For standard relationships, you may use registered names from the IANA Link Relation Registry when the semantics match. For extension relationships, pick clear names and avoid collisions. In HAL, extension relationships can be identified by URI; CURIEs can help represent URI relations in a compacted form when the API configures that mechanism.

Do not use a standard relation just because its name looks convenient. For example, `self` means a link to the current resource itself; never use `self` as a collection relation name for a list of orders. Relation names must follow their published semantics.

## 9. Collection Relations and API Evolution

Clients may rely on `_embedded.orders` to read the list. If the server renames it to `_embedded.orderList` without a compatibility strategy, clients can fail to read the collection even if the URI and data remain unchanged.

Therefore, collection relations should be treated as part of the representation contract:

- Keep relation names stable when only internal implementations change.
- Consider how older clients handle unknown properties before introducing new relations.
- Manage renaming or removing a relation in use by clients as a breaking/compatibility change.
- If an API needs multiple distinct representations, clearly define a media type or versioning strategy and test each contract.

Hypermedia reduces coupling to URI structure by providing link relations and `href`, but that does not mean relation names can change arbitrarily. Clients still depend on a shared vocabulary to interpret data and navigate.

## 10. Testing Collection Relations

Tests should verify item data, the relation name inside `_embedded`, and collection-level links.

Example with MockMvc:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.time.Instant;
import java.util.List;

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
    void usesOrdersAsCollectionRelation() throws Exception {
        when(orderService.findAll()).thenReturn(List.of(
                new Order(
                        42L,
                        "PENDING",
                        1250000,
                        Instant.parse("2026-11-20T08:30:00Z")
                )
        ));

        mockMvc.perform(get("/api/orders")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._embedded.orders.length()").value(1))
                .andExpect(jsonPath("$._embedded.orders[0].id").value(42))
                .andExpect(jsonPath(
                        "$._embedded.orders[0]._links.self.href").exists())
                .andExpect(jsonPath("$._links.self.href").exists());
    }
}
~~~

This is an illustrative example. `Order`, `OrderService`, `OrderController`, and the assembler must be defined in the application's package. `@Import` registers the assembler in the test slice; the service is mocked to control the test data.

Additional scenarios to test:

- An empty collection still produces valid HAL structure and a `self` link.
- The `_embedded.orders` key matches the annotation.
- Each element has its own `self` link.
- The `orders` link on a parent resource points to the collection endpoint if the API advertises that relationship.
- Paginated collections still use the expected collection relation.
- The returned media type is `application/hal+json` when requested by the client.

Do not test link relations solely against a hardcoded absolute URL. Hostnames, ports, and context paths can vary across environments. Verify the relation name and the behavior of the endpoint the relation leads to.

## 11. Common Pitfalls

**Confusing collection relations with link relations.** `_embedded.orders` names the embedded item array; `_links.orders` describes a link to a target. The two names may be identical, yet they serve different roles.

**Adding `@Relation` and assuming the collection link is created.** The annotation names the relation when serializing a collection. The controller or assembler must still add the link if clients need to navigate to the collection endpoint.

**Using class names as a contract.** Class names can change during refactoring. Use explicit `collectionRelation` values for collections important to clients.

**Not checking the relation provider.** Without `@Relation`, relation names depend on the configured provider. Test the HAL output to know the exact emitted name.

**Renaming a collection relation without evaluating clients.** `_embedded` names are part of the representation contract. Manage renames as an API change.

**Using a semantically wrong relation.** A relation must describe the link's meaning or collection type. Do not pick a standard name merely for convenience.

## 12. Key Takeaways

A collection relation is the relation name used to identify elements of an embedded collection in HAL. It appears under `_embedded`, such as `_embedded.orders`. Spring HATEOAS uses `LinkRelationProvider` to determine the name; `@Relation(value = "order", collectionRelation = "orders")` lets you declare the item relation and collection relation names explicitly.

A collection relation is different from a link relation inside `_links`. `@Relation(collectionRelation = "orders")` names the collection inside the representation, whereas `withRel("orders")` creates a link relation pointing to a URI. An API may use the same name for both roles to preserve consistent semantics, but you must understand the placement and function of each.

Choose relation names based on business semantics, keep them stable as part of the API contract, and test the HAL output. By combining `CollectionModel`, `EntityModel`, and `RepresentationModelAssembler`, Spring HATEOAS produces clean collection representations that help clients recognize collections and follow server-published links.
