# Resource Relationships

A REST API rarely consists only of isolated resources. Orders belong to a customer, an order contains order items, each order item references a product, and a customer may have multiple addresses or belong to multiple groups. These relationships form a resource graph that clients discover through hypermedia.

When designing with Spring HATEOAS, you need to decide which relationships are exposed as links, which should be embedded in the representation, and which should become standalone resources. That decision affects how clients navigate, request counts, access control, and how the API contract evolves.

This lesson explains how to model relationships between resources, distinguish business relationships from database relationships, create links with Spring HATEOAS, use embedded representations, and design association resources when a relationship itself has its own data or lifecycle.

## 1. Resource Relationships in REST

A resource represents a concept that an API exposes via a URI. Relationships between resources indicate which resources a given resource relates to and how clients can navigate between them.

For example, in a sales system:

- A Customer can have many Orders.
- Each Order belongs to a Customer.
- An Order has many OrderItems.
- Each OrderItem references a Product.
- A Product can appear in many OrderItems.

You can visualize the resource graph:

~~~mermaid
flowchart TD
    C["Customer<br/>/api/customers/7"]
    O["Order<br/>/api/orders/42"]
    I["OrderItem<br/>/api/orders/42/items/3"]
    P["Product<br/>/api/products/100"]
    C -->|"orders"| O
    O -->|"items"| I
    I -->|"product"| P
~~~

This graph describes how a client moves from one resource to another. It does not require every relationship to correspond to a foreign key or a join table. An API can represent a relationship with a link, embedded data, or an intermediate resource depending on its business meaning.

## 2. Distinguishing Domain, Persistence, and Resource Relationships

Three kinds of relationships are often related, yet serve different goals:

| Relationship type | Purpose | Example |
| --- | --- | --- |
| Domain association | Expresses business rules and ownership | Order belongs to Customer |
| Persistence association | Defines how data is stored and queried | Column customer_id in the orders table |
| Resource relationship | Lets clients discover and interact over HTTP | Link customer in the Order representation |

The domain model can use aggregates, entities, and value objects to protect business rules. The persistence model can use JPA relationships such as @ManyToOne or @OneToMany. The resource model, meanwhile, needs to answer what clients need to discover and which resources have their own URI.

You should not copy the JPA structure verbatim into the API contract. For instance, an Order entity might have a customer field and a Hibernate lazy proxy. The API must not accidentally serialize that entire object graph. Instead, a DTO selects the public data and an assembler creates the necessary links.

A domain association also does not have to be exposed as a standalone resource. An OrderItem line item might only be managed through Order, whereas Product is an independent resource with its own URI. Choose resource boundaries based on lifecycle, semantics, and client needs.

## 3. Determining Relationship Type and Direction

Before creating links, determine the cardinality and meaning of the relationship:

| Cardinality | Meaning | Example |
| --- | --- | --- |
| One-to-one | One resource relates to at most one other resource | Customer has one personal profile |
| One-to-many | One resource relates to many other resources | Customer has many Orders |
| Many-to-one | Many resources reference the same resource | Many Orders belong to one Customer |
| Many-to-many | Many resources on both sides can relate to each other | Product belongs to many Categories |

Relationships can be exposed unidirectionally or bidirectionally. An Order having a customer link does not mean the Customer representation must embed all Orders. If clients need to traverse from Customer back to Order, Customer can expose a separate orders link.

Link direction should reflect navigation needs. There is no need to create every bidirectional link just because the domain model can access both sides. Every link you add becomes part of the contract that clients may depend on.

## 4. Choosing Between Links, Embedded Representations, and Association Resources

There are three common ways to expose a relationship:

| Representation style | Contents | Best suited when |
| --- | --- | --- |
| Link to related resource | Representation contains href and relation | The resource has an independent lifecycle, large data, or is accessed separately |
| Embedded representation | Parent representation contains part of the related resource's data | Clients frequently need a small projection alongside the parent resource |
| Association resource | The relationship has its own URI, data, or lifecycle | The relationship itself has attributes, state, or dedicated operations |

### Use a link when the resource is independent

Order can expose a link to Customer:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/api/customers/7"
    }
  }
}
~~~

The client can follow the customer link to fetch the latest customer representation. This keeps Customer independent from Order and avoids forcing every order response to carry all customer information.

### Embed a projection when clients need summary data

If the order screen always needs the customer's name, the representation can embed a small projection:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "customerSummary": {
    "displayName": "Nguyen An"
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/api/customers/7"
    }
  }
}
~~~

A projection is only the slice of data selected for quick display. It does not turn Customer into part of the Order aggregate, nor is it necessarily the full Customer representation. The customer link still lets clients retrieve the primary resource.

If you want to expose an embedded resource in HAL, use the _embedded section and a clear relation. For example:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/api/customers/7"
    }
  },
  "_embedded": {
    "customer": {
      "id": 7,
      "displayName": "Nguyen An",
      "_links": {
        "self": {
          "href": "https://api.example.com/api/customers/7"
        }
      }
    }
  }
}
~~~

A regular JSON property such as customerSummary and an embedded resource inside _embedded are not the same HAL structure. Choose the form that matches the media type and contract your clients need. If using HAL, test the relation name inside _embedded and the self link of the embedded resource.

### Use an association resource when the relationship has its own meaning

If the relationship between two resources has attributes such as role, join time, or status, consider modeling the relationship as a standalone resource. For example, Membership connects User and Group and has fields role, joinedAt, status.

## 5. Link Relations Describe Relationship Semantics

In Spring HATEOAS, a link consists of a URI and a relation. The URI identifies the navigation target; the relation describes what the link means in the context of the representation.

Some common relations:

| Relation | Meaning in the example |
| --- | --- |
| self | The current resource itself |
| customer | The customer who owns the order |
| orders | The collection of related orders |
| items | The line items belonging to the order |
| product | The product referenced by the line item |
| payment | Payment information or payment resource |

Relations should have consistent names and reflect the semantics clients need to understand. Do not use Java class names, table names, or repository names as relations. If a relation is a custom API extension, pick a stable name and consider a URI relation when you need to avoid collisions.

Clients should look up links by relation and then follow href. Clients should not manually concatenate /api/customers/ with a customerId from the payload when the server already provides a customer link. Navigating by relation reduces coupling to internal URI structures.

## 6. Creating Relationship Links with Spring HATEOAS

Suppose Order has an order ID and a customer ID. Public DTO:

~~~java
import java.math.BigDecimal;

public record OrderDto(
        Long id,
        String status,
        BigDecimal total
) {
}
~~~

Domain model used in the example:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

~~~java
import java.math.BigDecimal;

public record Order(
        Long id,
        Long customerId,
        OrderStatus status,
        BigDecimal total
) {
}
~~~

In a Java project, each public type is placed in its own source file. A service can provide the operations used by the controller:

~~~java
import java.util.List;

public interface OrderService {
    Order getRequired(Long id);
    List<Order> findByCustomer(Long customerId);
}
~~~

The assembler creates the representation and links:

~~~java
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
                order.id(),
                order.status().name(),
                order.total()
        );

        EntityModel<OrderDto> model = EntityModel.of(
                dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.customerId())).withRel("customer"),
                linkTo(methodOn(OrderController.class)
                        .items(order.id())).withRel("items")
        );

        return model;
    }
}
~~~

The example assumes domain Order has id(), customerId(), status(), and total(). OrderController has methods one and items; CustomerController has method one. The services and controllers are declared in the application.

The assembler adds three relations:

- self pointing to the order itself.
- customer pointing to the related customer.
- items pointing to the order's line-item collection.

The assembler does not need to put customerId into JSON solely so clients can build URIs themselves. If the API contract requires the customer ID as business data, you can expose that field; navigation should still use the customer link.

OrderController needs to expose methods matching the mappings referenced by the assembler, such as one(Long id) for the detail endpoint and items(Long orderId) for the line-item collection. CustomerController needs a one(Long id) method. These methods can return their corresponding representations; the link builder only uses their signatures and mappings to generate URIs.

## 7. Representing One-to-Many Relationships

A customer can have many orders. The Customer resource can expose a link to the collection:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

@Component
public class CustomerModelAssembler {

    public EntityModel<CustomerDto> toModel(Customer customer) {
        CustomerDto dto = new CustomerDto(
                customer.id(),
                customer.name()
        );

        return EntityModel.of(
                dto,
                linkTo(methodOn(CustomerController.class)
                        .one(customer.id())).withSelfRel(),
                linkTo(methodOn(CustomerOrderController.class)
                        .orders(customer.id())).withRel("orders")
        );
    }
}
~~~

Sub-collection controller:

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
@RequestMapping("/api/customers/{customerId}/orders")
public class CustomerOrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    public CustomerOrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler
    ) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderDto>> orders(
            @PathVariable Long customerId
    ) {
        return orderAssembler.toCollectionModel(
                orderService.findByCustomer(customerId)
        ).add(
                linkTo(methodOn(CustomerOrderController.class)
                        .orders(customerId)).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(customerId)).withRel("customer")
        );
    }
}
~~~

OrderModelAssembler is reused to build each order in the sub-collection. The controller adds the self link of the current collection and a customer link back to the parent resource. By separating these two scopes, an individual Order's assembler does not need to know whether the order appears in a global collection or a customer's collection.

If the collection can grow large, the endpoint should support pagination. Clients follow the next or prev links returned by the server instead of constructing URLs for the next page themselves.

## 8. Representing One-to-One Relationships

A Customer can have a Profile or a default address. You can expose a profile link:

~~~java
EntityModel<CustomerDto> model = EntityModel.of(
        customerDto,
        linkTo(methodOn(CustomerController.class)
                .one(customer.id())).withSelfRel(),
        linkTo(methodOn(ProfileController.class)
                .forCustomer(customer.id())).withRel("profile")
);
~~~

If the profile has its own URI and independent lifecycle, a separate link is a clear choice. If clients only need a few fields such as language or avatar on the customer page, the representation can embed a profile summary.

A one-to-one relationship in the domain does not have to use a separate URI. If the other object is an inseparable part of the parent resource and has no need for independent access, embedding the appropriate fields can be simpler.

## 9. Representing Many-to-Many Relationships

Suppose a Product can belong to many Categories and a Category can have many Products. You can expose a categories link from Product and a products link from Category:

~~~java
EntityModel<ProductDto> productModel = EntityModel.of(
        productDto,
        linkTo(methodOn(ProductController.class)
                .one(product.id())).withSelfRel(),
        linkTo(methodOn(ProductCategoryController.class)
                .categories(product.id())).withRel("categories")
);
~~~

~~~java
EntityModel<CategoryDto> categoryModel = EntityModel.of(
        categoryDto,
        linkTo(methodOn(CategoryController.class)
                .one(category.id())).withSelfRel(),
        linkTo(methodOn(CategoryProductController.class)
                .products(category.id())).withRel("products")
);
~~~

Both links provide bidirectional navigation across the collections. However, there is no need to embed all Products inside Category and all Categories inside Product. Doing so could cause representations to duplicate data or create deep, hard-to-control serialization graphs.

For large collections, provide separate endpoints with filtering and pagination. Relationship links allow clients to discover the collection when needed.

## 10. When Should a Relationship Become an Association Resource?

Some relationships have their own attributes and lifecycle. For example, a User joining a Group can include:

- role: the user's role in the group.
- joinedAt: the time of joining.
- status: membership status.
- invitedBy: the person who sent the invitation.

In this case, the Membership relationship has independent meaning and can be modeled as a resource:

~~~text
/api/groups/5/memberships/18
~~~

Representation:

~~~json
{
  "id": 18,
  "role": "MODERATOR",
  "status": "ACTIVE",
  "joinedAt": "2026-11-20T08:30:00Z",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/groups/5/memberships/18"
    },
    "group": {
      "href": "https://api.example.com/api/groups/5"
    },
    "user": {
      "href": "https://api.example.com/api/users/12"
    }
  }
}
~~~

Membership is not just a link between Group and User. It has an identifier, state, and its own behaviors such as changing roles or revoking membership. An intermediate resource lets clients act directly on the relationship without directly editing a list of IDs inside Group.

Operations can be modeled through Membership's URI, such as creating a membership in the group's collection, updating a role, or canceling a membership. If you need to describe the HTTP methods and input fields clients are allowed to send, you can add corresponding affordances; a plain link mainly advertises a navigation target.

A controller can expose:

~~~java
@GetMapping(
        value = "/{groupId}/memberships/{membershipId}",
        produces = MediaTypes.HAL_JSON_VALUE
)
public EntityModel<MembershipDto> membership(
        @PathVariable Long groupId,
        @PathVariable Long membershipId
) {
    return membershipAssembler.toModel(
            membershipService.getRequired(groupId, membershipId)
    );
}
~~~

Create an association resource when the relationship has significant data, permissions, state, or lifecycle. If the relationship is just a simple reference with no dedicated operations, a link is usually enough.

## 11. Ownership Relationships and Aggregate Boundaries

A relationship in the API does not change domain data ownership. For instance, Order references Customer but does not own Customer's lifecycle. Deleting or updating an order should not accidentally delete the customer.

Similarly, OrderItem may belong to the Order aggregate. Clients can read line items through the sub-endpoint /api/orders/{orderId}/items/{itemId}, yet changing quantities still needs to go through the Order aggregate if business rules require recalculating totals, checking status, or enforcing quantity limits.

A few questions help determine boundaries:

1. Does the related resource have an independent identity and lifecycle?
2. Do clients need to access or modify it independently?
3. Do relationship changes have their own business rules?
4. Do you need to record metadata about the relationship?
5. Can the relationship change without modifying the parent resource?

Aggregate boundaries define the scope of business consistency; resource relationships define how clients navigate. The two boundaries can be related without having to be identical.

## 12. Avoiding Circular Embedding and Oversized Representations

A common mistake is embedding the full Customer inside Order while Customer embeds all Orders. During serialization, the graph can loop back to the starting resource, duplicate data, or produce very large responses.

An example not to design by default:

~~~text
Order
  └── Customer
        └── Orders
              └── Customer
                    └── ...
~~~

Limit embedded depth:

- Order can embed CustomerSummary.
- Customer exposes an orders link.
- Each Order in the collection has a customer link.
- Clients follow the link when they need detailed data.

This avoids cycles and keeps every resource with a clear URI. Embedded representations should be intentional projections, not the entire ORM object graph.

## 13. Access Control and Relationship Consistency

Not every client is allowed to view every related resource. For example, a user may be able to view an order but not view payment details or the shipping address.

The API can omit links to resources that the current user is not permitted to access. However, hiding links is not the sole security measure. If a client saved a URI earlier or knows the URI, the target endpoint must still authenticate and authorize incoming requests.

Relationships can also change over time. An Order may be reassigned to another Customer or a Membership may be revoked. Links in a representation reflect state at the time the response is built; the server must re-verify ownership and state on subsequent operations.

When generating links from relationship data, ensure the service has verified that parent and child resources belong to the proper scope. For example, the endpoint /api/orders/42/items/3 must confirm that item 3 actually belongs to order 42.

## 14. Evolving Relationships in the API Contract

Relation names and embedded structures are part of the API contract. Some principles:

- Keep relations stable when only storage entities or schemas change.
- You can add new links so newer clients can discover additional capabilities; older clients should ignore unknown relations.
- Changing the meaning of or removing an actively used relation must be treated as a breaking contract change.
- Do not replace a customer link with a customerId field without evaluating clients that depend on the link.
- If multiple representation formats are needed, clearly define the media type, profile, or versioning strategy.

Hypermedia reduces coupling to concrete URIs, yet clients still rely on relation semantics and representation structure. Therefore, manage relation names and embedded relations deliberately.

## 15. Testing Resource Relationships

Tests should verify that links point to the right resources, relations carry the right meaning, and sub-collections preserve each item's links.

Example with MockMvc:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderAssociationTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void orderExposesCustomerAndItemsRelations() throws Exception {
        Order order = new Order(
                42L,
                7L,
                OrderStatus.PENDING,
                BigDecimal.valueOf(1250000)
        );
        when(orderService.getRequired(42L)).thenReturn(order);

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.customer.href")
                        .value(org.hamcrest.Matchers.endsWith(
                                "/api/customers/7"
                        )))
                .andExpect(jsonPath("$._links.items.href")
                        .value(org.hamcrest.Matchers.endsWith(
                                "/api/orders/42/items"
                        )));
    }
}
~~~

This is an illustrative example. The types Order, OrderDto, OrderService, controllers, and assembler must be declared in the application's packages. @Import registers the assembler in the test slice; the service is mocked to control the data.

You should also test:

- Customer has an orders link pointing to the right customer's collection.
- Order item has a product link pointing to the referenced product.
- Sub-collection has a self link and a link back to the parent resource.
- A nonexistent related resource returns the appropriate status.
- Items not belonging to the parent resource are not returned.
- A revoked relationship or changed permission is no longer exposed in new representations.
- An empty collection still has a valid hypermedia structure.

Do not hardcode full hostnames and ports in tests if environments differ. Prefer verifying the relation and the required path suffix to prove the navigation target is correct.

## 16. Common Pitfalls

**Copying ORM relationships directly to JSON.** This can leak persistence fields, create cycles, or load unnecessary data. Use DTOs and assemblers to choose the public representation.

**Embedding entire related resources.** Responses easily become large and duplicate data. Use links to independent resources; only embed small projections when clients have a clear need.

**Using IDs so clients build URIs themselves.** Clients become coupled to path structures and can construct invalid links when the API changes mappings. Expose link relations and hrefs.

**Making every relationship bidirectional.** Unused links complicate the contract. Only expose the navigation directions that clients need.

**Failing to create an association resource when a relationship has its own state.** If a membership has a role, status, and lifecycle, simply linking User and Group will not suffice to describe operations on the relationship.

**Confusing links with access permissions.** A link is only navigation information. Target endpoints must still enforce authentication and authorization.

**Ignoring aggregate boundaries.** Child-resource update endpoints can break invariants if they mutate state directly without going through the aggregate root. Services must protect business rules.

**Creating cyclic embedded graphs.** Embedding parent-child resources back and forth can cause recursion or oversized responses. Limit embedding and use links for navigation.

## 17. Key Takeaways

Resource relationships form a hypermedia graph that clients can discover using link relations. Distinguish between domain associations, persistence associations, and resource relationships; they are related, yet do not need to share the same structure.

Use links when related resources have independent lifecycles or need separate access. Use embedded projections when clients need a small slice of data alongside the parent resource. Create an association resource when the relationship itself has attributes, state, identity, or dedicated operations. With Spring HATEOAS, assemblers build EntityModel instances and add links with linkTo(methodOn(...)); controllers or collection assemblers add links for collection context.

Keep relations stable, avoid embedding entire object graphs, enforce permissions and aggregate boundaries in services, and test links across parent resources, child resources, and collections. Hypermedia lets clients navigate by relationship semantics rather than guessing URI structures.
