# Lazy Association Links

In a REST API, resources frequently relate to other resources. For example, an order (`Order`) belongs to a customer (`Customer`). The order representation can expose a `customer` link relation pointing to the customer resource without embedding all customer data into the response.

When the domain model uses JPA/Hibernate with `LAZY` associations, pay close attention to how you obtain the related resource's identifier to build the link. If you read properties of the related object, the ORM may initialize the proxy and issue extra queries. A **lazy association link** is a link generated from the relationship's identifier information while the target entity's state remains unloaded.

Spring HATEOAS provides `Link`, `EntityLinks`, `WebMvcLinkBuilder`, and representation models to expose these relationships. HATEOAS does not automatically turn every JPA association into links in custom controllers; an assembler or processor must explicitly build links according to the API contract.

## Associations, Lazy Loading, and Association Links

Three related concepts serve distinct roles:

| Concept | Meaning | Example |
| --- | --- | --- |
| JPA association | Relationship between entities in the persistence model | `Order.customer` mapped with `@ManyToOne` |
| Lazy loading | Deferring loading a related entity's state until accessed | `Customer` held as an uninitialized proxy |
| Hypermedia association link | Link in a representation letting clients navigate to a related resource | `_links.customer.href` pointing to `/customers/{id}` |

Lazy loading is a server-side data-retrieval strategy. An association link is part of the HTTP contract. A link only requires the target URI and relation; it does not require the server to load every field of the target entity.

For instance, an order response can contain:

```json
{
  "id": "a7c1f4d2-55a1-4e51-93a2-88a12d1e1001",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/a7c1f4d2-55a1-4e51-93a2-88a12d1e1001"
    },
    "customer": {
      "href": "https://api.example.com/customers/6d2b8e4a-2a10-4d10-a5d3-9b9f5e3a2002"
    }
  }
}
```

Clients can follow the `customer` link when they need customer details. The order response does not need to embed the customer's name, address, or other fields if the current use case does not require them.

## Lazy Associations in JPA

An order entity can map a many-to-one relationship to a customer:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class Order {

    @Id
    private UUID id;

    private String status;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    protected Order() {}

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public Customer getCustomer() {
        return customer;
    }
}
```

With `FetchType.LAZY`, the persistence provider can return a proxy representing `Customer`. When accessing a property that requires the customer's actual state, Hibernate may issue a query to initialize the proxy. Thus, the following code can trigger an extra query:

```java
String customerName = order.getCustomer().getName();
```

If the assembler only needs the customer's URI, loading the customer's name is unnecessary. Obtain the association's ID and use that ID to build the link.

## Creating Links from IDs with EntityLinks

`EntityLinks` allows creating links to collection or item resources based on domain type. Controllers exposing resources should declare `@ExposesResourceFor` so mapping-based implementations know which resource type the controller manages:

```java
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.UUID;

@RestController
@ExposesResourceFor(Customer.class)
@RequestMapping("/customers")
class CustomerController {

    @GetMapping("/{id}")
    CustomerRepresentation one(@PathVariable UUID id) {
        return customerQueryService.findRepresentation(id);
    }
}
```

The order controller should also expose the right domain type so `EntityLinks` can build self links:

```java
@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/orders")
class OrderController {
    // Collection and item endpoints for Order.
}
```

Once `customerId` is available, the assembler can build the link without loading `Customer`:

```java
import java.util.UUID;

public record OrderRepresentation(UUID id, String status) {}
```

The assembler can take a projection and build links as follows:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler {

    private final EntityLinks entityLinks;

    OrderModelAssembler(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    EntityModel<OrderRepresentation> toModel(OrderView order) {
        OrderRepresentation body = new OrderRepresentation(
            order.id(), order.status());

        Link self = entityLinks
            .linkForItemResource(Order.class, order.id())
            .withSelfRel();

        EntityModel<OrderRepresentation> model = EntityModel.of(body, self);

        if (order.customerId() != null) {
            Link customer = entityLinks
                .linkForItemResource(Customer.class, order.customerId())
                .withRel("customer");
            model.add(customer);
        }

        return model;
    }
}
```

`OrderView` is a projection containing `id`, `status`, and `customerId`; `OrderRepresentation` is the DTO published via the API. This keeps the assembler independent of JPA proxies: the assembler simply receives the related resource's ID and generates the `customer` link. Both the order's `self` link and the `customer` link are built from declared resource mappings.

## Ways to Obtain IDs Without Loading Related Entities

Several approaches exist. Prefer the one that fits your application's queries and persistence provider.

### Approach 1: Use a projection to fetch the foreign key

This is usually the most predictable approach when the API only needs the related resource's ID. The query fetches only the required fields and the relationship ID:

```java
import java.util.UUID;

public record OrderView(
    UUID id,
    String status,
    UUID customerId
) {}
```

The example assumes `OrderView` resides in package `com.example.orders`, matching the fully qualified class name in the JPQL expression; adjust the package for your project.

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

interface OrderReadRepository extends Repository<Order, UUID> {

    @Query("""
        select new com.example.orders.OrderView(
            o.id, o.status, customer.id)
        from Order o
        left join o.customer customer
        where o.id = :id
        """)
    Optional<OrderView> findViewById(@Param("id") UUID id);
}
```

The query may join the customer table to fetch the foreign key, yet does not hydrate the full `Customer` entity. The assembler receives `customerId` as a scalar and creates the link. This fits large collections well because related IDs can be retrieved in one projection query rather than firing a separate query per association.

For collections, consider a similar projection across all elements. That way, query count does not grow with the number of orders just to generate customer links.

### Approach 2: Extract the identifier from a proxy

If the service already holds an `Order` entity and the association is represented by a proxy, you can extract the ID via `PersistenceUnitUtil`:

```java
import jakarta.persistence.PersistenceUnitUtil;
import jakarta.persistence.EntityManagerFactory;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler {

    private final EntityLinks entityLinks;
    private final PersistenceUnitUtil persistenceUnitUtil;

    OrderModelAssembler(EntityLinks entityLinks,
                        EntityManagerFactory entityManagerFactory) {
        this.entityLinks = entityLinks;
        this.persistenceUnitUtil = entityManagerFactory.getPersistenceUnitUtil();
    }

    EntityModel<OrderRepresentation> toModel(Order order) {
        EntityModel<OrderRepresentation> model = EntityModel.of(
            new OrderRepresentation(order.getId(), order.getStatus()),
            entityLinks.linkForItemResource(Order.class, order.getId())
                .withSelfRel());

        Customer customer = order.getCustomer();
        if (customer != null) {
            Object customerId = persistenceUnitUtil.getIdentifier(customer);
            if (customerId != null) {
                Link customerLink = entityLinks
                    .linkForItemResource(Customer.class, customerId)
                    .withRel("customer");
                model.add(customerLink);
            }
        }

        return model;
    }
}
```

This is a proxy-based assembler variant illustrating `PersistenceUnitUtil`; it is an alternative to the `OrderView`-based assembler in the projection section above. In an application, register only one implementation for the same `OrderModelAssembler` role.

`PersistenceUnitUtil.getIdentifier(...)` returns the entity's ID. With Hibernate proxies, reading the identifier typically does not require initializing the entire target entity. However, the JPA contract specifies the ID result without guaranteeing that every provider performs this without issuing SQL. Verify behavior for your project's persistence provider, ID access type, and ORM version using integration tests.

This code should only run when the entity/proxy belongs to the corresponding persistence unit. If the association does not exist, do not create a link. If the API needs to display customer data rather than just linking to it, load that data intentionally via a projection or appropriate fetch plan.

### Approach 3: Use a separately queried scalar ID

Some domain models store the related ID directly in a read model or projection. The assembler can then receive `customerId` directly. Avoid mapping the same foreign key column to two independent writable properties; if you need a read-only ID property alongside the association, configure the mapping consistently—for example, marking the secondary ID column `insertable = false, updatable = false`—and verify synchronization after modifying the association.

## Distinguishing Links to Entities from Association Resources

A relation link can point directly to the related entity's item resource:

```text
rel="customer"  href="/customers/{customerId}"
```

This is the common pattern in hand-written Spring HATEOAS controllers. Clients follow the link to fetch the customer representation.

Spring Data REST has its own **association resource** concept. When a repository exports an association, it can publish a sub-resource at `/orders/{id}/customer`; that association endpoint supports reading or modifying the relationship via the HTTP methods Spring Data REST provides. This is a Spring Data REST contract and differs from a custom HATEOAS controller linking directly to `/customers/{customerId}`.

Therefore, choose link targets based on API semantics:

| Purpose | Illustrative target URI | Used by client to |
| --- | --- | --- |
| Access customer entity | `/customers/{customerId}` | Read the customer representation |
| Access association resource | `/orders/{orderId}/customer` | Read or manipulate the order's customer relationship per Spring Data REST contract |

Do not point the `customer` relation to a URI returning data different from what clients expect. Relations and link targets need clear semantics.

## Avoiding N+1 Queries When Creating Association Links for Collections

Suppose an endpoint returns 100 orders. If the assembler accesses `order.getCustomer().getName()` for each order, the ORM may fire additional queries to load each customer. This is the N+1 pattern: one query for orders plus many additional queries for associations.

If you only need the `customer` link, retrieve the related ID in a projection and build the link from the ID. If you also need the customer's name in the representation, choose an intentional fetch plan:

- Projections selecting only the required columns from both tables.
- `JOIN FETCH` or `EntityGraph` when related entities are needed for a specific use case.
- Batch fetching when loading a group of associations and the provider supports appropriate configuration.

Do not switch every association to `EAGER` just to build links. Global eager loading can pull excess data, bloat queries, and cause problems when multiple relationships are expanded together.

## Transactions and When Representations Are Built

If an assembler accesses proxies, it needs an active persistence context. After an entity is detached or the persistence context closes, accessing unloaded state can throw `LazyInitializationException` in Hibernate. Do not rely on Open Session in View to accidentally load associations during response serialization.

A cleaner flow runs queries and maps to DTOs/projections inside a read-transactional service, then returns a completed representation with links. When assemblers work solely with DTOs and IDs, serialization does not depend on proxy lifecycles or persistence contexts.

## Testing That Association Links Are Truly Lazy

Tests should verify both the HTTP contract and association load state. With JPA, `PersistenceUnitUtil.isLoaded(entity, "customer")` can check whether an association has been loaded:

```java
import static org.assertj.core.api.Assertions.assertThat;

import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.PersistenceUnitUtil;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;

@SpringBootTest
class LazyCustomerLinkTests {

    @Autowired
    OrderRepository orderRepository;

    @Autowired
    EntityManagerFactory entityManagerFactory;

    @Autowired
    OrderModelAssembler assembler;

    @Test
    @Transactional
    void createsCustomerLinkWithoutLoadingCustomerState() {
        Order order = orderRepository.findById(EXISTING_ORDER_ID)
            .orElseThrow();
        PersistenceUnitUtil persistenceUnitUtil =
            entityManagerFactory.getPersistenceUnitUtil();

        assertThat(persistenceUnitUtil.isLoaded(order, "customer"))
            .isFalse();

        assembler.toModel(order);

        assertThat(persistenceUnitUtil.isLoaded(order, "customer"))
            .isFalse();
    }
}
```

`EXISTING_ORDER_ID` must point to a fixture with a non-null customer and a lazy association. The test uses a transaction to keep the persistence context open during the assertion. If the assembler uses a projection instead of an entity proxy, verify that the projection query selects only the required columns and does not hydrate `Customer` entities.

`isLoaded` inspects association load state; to verify exact SQL statement counts, use Hibernate Statistics, datasource-proxy, or a SQL statement inspector in integration tests. For example, capture SQL counts before and after calling the assembler and assert no extra select statements hit the `customers` table just to build links.

Test HAL responses to protect relations and `href` values:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders/{id}", EXISTING_ORDER_ID)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.customer.href")
        .value(endsWith("/customers/" + EXISTING_CUSTOMER_ID)));
```

If the association is optional and no customer exists, the test should verify that the `customer` link does not appear. Never create links with a null ID or a URL string missing an identifier.

## Common Pitfalls

- **Accessing unnecessary properties:** calling `getName()` or serializing an entire proxy just to build a link, forcing the association to load.
- **Returning entities directly as responses:** Jackson may traverse association getters, triggering lazy loading or circular references.
- **N+1 queries:** each item in a collection triggers a query to load its related entity.
- **Generating links from missing IDs:** an optional association or unsaved record lacks an ID, yet the assembler still emits a URI.
- **Confusing entity links with association resources:** clients follow a link and receive a different resource type or behavior than the expected contract.
- **Depending on persistence context during serialization:** proxies are accessed after the session closes and throw `LazyInitializationException`.
- **Enabling EAGER globally:** loading excessive data to satisfy a small linking need.
- **Treating links as authorization:** links only describe navigation paths; target endpoints must still authenticate and check permissions.

Lazy association links allow representations to expose relationships between resources without embedding or loading full related entities. The most reliable approach is fetching foreign keys via projections and using `EntityLinks` to build URIs; when working with proxies, verify identifier extraction against your persistence provider. Combining load-state tests, SQL counts, and HAL response assertions keeps the hypermedia contract clear while controlling query cost.

## References

- [Jakarta Persistence – PersistenceUnitUtil](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/PersistenceUnitUtil.html)
- [Spring HATEOAS API – EntityLinks](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/EntityLinks.html)
- [Spring Data REST – Repository resources and association resources](https://docs.spring.io/spring-data/rest/reference/repository-resources.html)
