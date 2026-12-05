# Standalone Association Resources

In a REST API, two resources can be linked to each other without embedding all of one resource's data inside the other. For example, an order references a customer and contains many products. Clients need URIs to discover related resources, and may also need to change the customer association or the list of products.

Spring Data REST provides an **association resource**: a sub-resource with its own URI representing the relationship between an item resource and its linked resources. Clients can read or manipulate the relationship through this URI using supported HTTP methods. This approach lets clients manage links without resending the entire order payload.

This lesson belongs to the **Associations** chapter in the **SPRING_HATEOAS** module, focusing on how Spring Data REST exposes association resources, distinguishing one-to-one/one-to-many/many-to-many relationships, operating via `GET`, `PUT`, `POST`, and `DELETE`, customizing relations and paths, and testing hypermedia contracts.

After this lesson, you will be able to:

- Explain association resources and the role of independent relationship URIs.
- Distinguish item resources, related resources, and association resources.
- Declare JPA relationships so Spring Data REST exposes the corresponding links.
- Use `text/uri-list` to bind resources by URI.
- Distinguish how `PUT`, `POST`, and `DELETE` work for single-value versus collection associations.
- Customize paths and relations with `@RestResource`.
- Choose when to use an association resource versus modeling the relationship as its own entity.
- Test links, binding operations, and disallowed cases.

## 1. What Is an Association Resource?

An association describes a relationship between resources. For example:

- An order belongs to a customer.
- An order has many products.
- A user belongs to many groups.
- A post has many tags.

If an API only returns nested data, clients may have to fetch or resend the entire parent object just to change one relationship. An association resource separates relationship operations into a dedicated URI. In Spring Data REST, that URI is typically a sub-resource beneath the item resource's URI:

```text
/orders/42                 item resource of the order
/orders/42/customer        association resource to the customer
/orders/42/products       association resource to the products
```

`/orders/42/customer` represents the customer relationship of order 42; `/orders/42/products` represents that order's products relationship. These are endpoints that clients can discover via links in HAL representations.

An association resource is an HTTP resource that can be addressed and acted on independently in the API contract. It **does not automatically become a separate entity or table in the database**. How the relationship is persisted is still determined by JPA mappings and the persistence layer.

## 2. Distinguishing Item Resources from Association Resources

Suppose an API manages orders and customers. Three URIs carry distinct meanings:

| URI | Resource type | Meaning |
|---|---|---|
| `/orders/42` | Item resource | Contents of order 42. |
| `/customers/7` | Item resource | Contents of customer 7. |
| `/orders/42/customer` | Association resource | Current customer relationship of order 42. |

When a client issues `GET /orders/42`, Spring Data REST can return a HAL representation with links:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "http://localhost:8080/orders/42"
    },
    "customer": {
      "href": "http://localhost:8080/orders/42/customer"
    },
    "products": {
      "href": "http://localhost:8080/orders/42/products"
    }
  }
}
```

The `customer` link does not necessarily point directly to `/customers/7`. It points to the association resource, where clients can inspect relationship state or change the linked resource. Clients can follow that link to discover further targets.

This is a key HATEOAS principle: clients use the relation and `href` published by the server, rather than constructing `/orders/{id}/customer` manually or guessing endpoints from Java property names.

## 3. How Spring Data REST Creates Association Resources

Spring Data REST exports repositories as REST resources. For each item resource, the framework inspects the domain type's associations and publishes links to the corresponding association resources. Default link names and paths are derived from association property names and can be customized with `@RestResource` on the property.

Repository example:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;

@RepositoryRestResource(path = "orders")
public interface OrderRepository extends JpaRepository<Order, Long> {
}

@RepositoryRestResource(path = "customers")
public interface CustomerRepository extends JpaRepository<Customer, Long> {
}

@RepositoryRestResource(path = "products")
public interface ProductRepository extends JpaRepository<Product, Long> {
}
```

These repositories are exported by Spring Data REST as collection resources `/orders`, `/customers`, and `/products`, along with their corresponding item resources. Association resources are exposed based on the association properties of the entities managed by the repositories.

To enable this mechanism, the application needs Spring Data REST, typically via the `spring-boot-starter-data-rest` dependency, along with Spring Data JPA when using JPA. Adding only `spring-boot-starter-hateoas` provides hypermedia abstractions such as `Link`, `EntityModel`, and assemblers, but on its own does not export repositories or create Spring Data REST association resources.

## 4. Declaring Associations in Entities

Suppose `Order` has one customer and many products. An order might not have a customer assigned yet, so the customer association is optional:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.FetchType;

import org.springframework.data.rest.core.annotation.RestResource;

import java.util.LinkedHashSet;
import java.util.Set;

@Entity
public class Order {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = true)
    @JoinColumn(name = "customer_id")
    @RestResource(path = "customer", rel = "customer")
    private Customer customer;

    @ManyToMany
    @JoinTable(
            name = "order_product",
            joinColumns = @JoinColumn(name = "order_id"),
            inverseJoinColumns = @JoinColumn(name = "product_id")
    )
    @RestResource(path = "products", rel = "products")
    private Set<Product> products = new LinkedHashSet<>();

    // Constructors, getters and setters.
}
```

`Customer` and `Product` are entities exported through their own repositories:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    // Constructors, getters and setters.
}

@Entity
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    // Constructors, getters and setters.
}
```

Important annotations:

- `@ManyToOne` declares an association from many orders to one customer.
- `@ManyToMany` declares a collection association between orders and products.
- `@JoinColumn` and `@JoinTable` define how the relationship is stored in JPA.
- `@RestResource` customizes the path and relation name exposed by Spring Data REST.

JPA cardinality determines how the association resource is manipulated:

| JPA mapping | Relationship shape | Primary operation pattern |
|---|---|---|
| `@OneToOne` | To-one | `PUT` to bind one URI; `DELETE` if the relationship is nullable. |
| `@ManyToOne` | To-one | `PUT` to bind one URI; `DELETE` if the relationship is nullable. |
| `@OneToMany` | Collection | `POST` to add an item to the collection. |
| `@ManyToMany` | Collection | `POST` to add an item to the collection. |

With this configuration, clients can discover the `customer` and `products` links from an order's item resource. Spring Data REST handles associations based on persistence metadata and exported repositories.

## 5. Single-Resource Association: Updating the Relationship with PUT

For a to-one association such as `Order.customer`, the client binds a customer URI to the association resource. Spring Data REST uses `PUT` with the `text/uri-list` media type:

```http
PUT /orders/42/customer
Content-Type: text/uri-list

http://localhost:8080/customers/7
```

Example with cURL:

```bash
curl -i -X PUT \
  http://localhost:8080/orders/42/customer \
  -H "Content-Type: text/uri-list" \
  --data-binary "http://localhost:8080/customers/7"
```

The request body is the URI of the customer resource, not JSON containing the full customer. Spring Data REST resolves that URI to the resource and binds it to the order's association.

For a to-one association, send only one URI. If multiple URIs are sent for an association that accepts only a single resource, Spring Data REST returns `400 Bad Request`.

To read the association state, clients can call:

```http
GET /orders/42/customer
Accept: application/hal+json
```

Association resources support `GET` with `application/hal+json` and `application/json`. Clients should follow the `customer` link obtained from the item resource instead of constructing the URI manually.

## 6. Removing a To-One Association

If the association is optional, clients can send `DELETE` to the association resource to unlink it:

```bash
curl -i -X DELETE \
  http://localhost:8080/orders/42/customer
```

This operation removes the link between the order and the customer. It does not delete the customer resource at `/customers/7`, nor does it delete the order at `/orders/42`.

Whether removal is permitted depends on whether the association is optional. For non-nullable associations, `DELETE` may return `405 Method Not Allowed`. Therefore, if business rules require every order to have a customer, clients cannot use the association resource to unlink it.

The entity example in the previous section uses `optional = true` to illustrate a removable relationship. If changed to `optional = false`, keep the required-customer rule in the schema and business logic, and do not advertise removal as a valid capability.

## 7. Collection Association: Adding Elements with POST

For a collection association such as `Order.products`, `POST` adds a resource to the collection association. The request still uses `text/uri-list`:

```http
POST /orders/42/products
Content-Type: text/uri-list

http://localhost:8080/products/11
```

Example with cURL:

```bash
curl -i -X POST \
  http://localhost:8080/orders/42/products \
  -H "Content-Type: text/uri-list" \
  --data-binary "http://localhost:8080/products/11"
```

Spring Data REST supports `POST` specifically for collection associations. This operation adds the specified resource to the collection; it does not create a new `Product` because the URI in the body points to an already exported resource.

To read the collection association state:

```http
GET /orders/42/products
Accept: application/hal+json
```

The response represents the current relationship state. Clients can discover the linked product resources from that representation.

## 8. PUT and DELETE on Collection Associations

Association resources support `PUT` to bind resources specified by a URI or list of URIs. The media type remains `text/uri-list`. When using `PUT` on a collection, the client sends the URIs to bind into the association. The documentation describes the operation as binding the submitted URI(s); do not assume how full-collection replacement behaves without verifying the exact behavior of your framework version and mapping.

Example body with multiple URIs, one URI per line:

```http
PUT /orders/42/products
Content-Type: text/uri-list

http://localhost:8080/products/11
http://localhost:8080/products/12
```

`DELETE` on an association resource means unbinding the association. Spring Data REST documentation describes this operation as unbinding the association; do not interpret it as deleting the linked product entities. For a collection association, if the UI needs to remove one specific item, design and test the exact item-removal URI supported by your framework version, or create a dedicated business endpoint. Do not assume `DELETE` on the collection URI removes only a single item.

For large collection relationships, consider pagination, payload size limits, and designing per-element add/remove operations. Avoid sending a massive URI list just to change one small link.

## 9. Customizing Paths and Relations with RestResource

By default, Spring Data REST derives paths and relations from property names. You can customize them with `@RestResource`:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "customer_id")
@RestResource(path = "buyer", rel = "buyer")
private Customer customer;
```

With this configuration, the association resource is exposed under `/orders/{id}/buyer`, and the HAL link uses the `buyer` relation. `path` controls the URI segment; `rel` controls the relation name clients use to discover the link.

If you want to hide an association from the API, set `exported = false`:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "internal_customer_id")
@RestResource(exported = false)
private Customer internalCustomer;
```

When an association is not exported, clients do not receive a link to the corresponding association resource. Hiding links must accompany proper security configuration and export rules; never treat omitting a link as your sole authorization mechanism.

## 10. Client Workflow for Discovering and Modifying Relationships

A HATEOAS client does not need to know the association path structure ahead of time. General flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Spring Data REST
    C->>API: GET /orders/42
    API-->>C: HAL with _links.customer and _links.products
    C->>API: GET via customer link
    API-->>C: Association state
    C->>API: PUT via customer link, Content-Type text/uri-list
    API-->>C: Result of binding customer URI
    C->>API: GET /orders/42
    API-->>C: Updated order representation
```

Steps:

1. Call the item resource and read the target relation, such as `customer`.
2. Follow the relation's `href` to access the association resource.
3. Use the HTTP method matching the relationship's cardinality.
4. Send the related resource's URI via `text/uri-list` when binding.
5. Re-read the association or item resource to confirm the new state.

Clients should not manually concatenate `/orders/42/customer` when the server already returns the link. If the path is changed via `@RestResource`, clients continue working when they follow the `buyer` relation and its new `href`.

## 11. Association Resources Are Not Always the Right Domain Model

An association resource fits well when a relationship is primarily about linking an existing resource to another resource—for example, an order referencing a customer, a post tagged with categories, or an employee belonging to a department.

If the relationship itself has its own business data and lifecycle, consider modeling the relationship as an independent entity. For instance, an order line item has:

- Product quantity.
- Unit price at order time.
- Applied discount.
- Line-item fulfillment status.
- Timestamp when the line item was added or canceled.

In that case, the Order–Product relationship is no longer a pure link. You can create an `OrderLine` entity with its own ID, repository, and resource:

```java
import java.math.BigDecimal;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;

@Entity
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(optional = false)
    private Order order;

    @ManyToOne(optional = false)
    private Product product;

    private int quantity;

    private BigDecimal unitPrice;
}
```

Then `/orderLines/{id}` represents an order line with its own identity and data. The API can enforce rules for updating quantity, price, status, and permissions at the line-item level. Association resources can still link Order to OrderLine, rather than using a plain `@ManyToMany` that hides business attributes of the relationship.

## 12. JPA Relationships, Owning Side, and Consistency

Association resources are the HTTP layer; JPA mappings still control how relationships are persisted. When using bidirectional relationships, identify the *owning side* and the inverse side (`mappedBy`). Modifying a collection on the inverse side without updating the owning side may fail to persist to the database as expected.

For example, with `Order.products`, if `Order` is the owning side of `@ManyToMany`, the association endpoint updates that collection. If you move the mapping to `mappedBy`, verify how Spring Data REST updates the association and ensure domain logic keeps both sides synchronized.

Additionally, decide clearly:

- Whether empty/null associations are allowed (`optional`, `nullable`, database constraints).
- Which cascades are genuinely needed; do not enable cascade remove just because the API allows unlinking.
- What happens to relationships when a target resource is deleted.
- Whether both sides must be updated in memory before saving.
- Whether tenant matching, ownership, or business preconditions must be checked before binding a URI.

Unlinking an association does not mean deleting the target entity. Cascade configurations and database constraints must accurately reflect the domain lifecycle.

## 13. Security and Export Boundaries

Association resources can alter relationships between resources, so they must be protected just like any other write endpoint.

- Authenticate clients before allowing reads or modifications to associations.
- Authorize against both the parent resource and the target resource; do not only check whether the user can call the endpoint generally.
- Verify that URIs inside `text/uri-list` point to resources the user is permitted to link.
- Hide repositories, methods, or associations that should not be exposed using `@RestResource(exported = false)` where appropriate.
- Do not rely on clients not seeing a link to prevent direct requests.
- Enforce integrity rules such as active customers, sellable products, or preventing illegal circular dependencies.

Spring Data REST only exports repository methods that exist and are allowed to be exported; methods marked `exported = false` are not exposed by that mechanism. However, authorization must still be configured separately in the application.

## 14. Testing Association Resources

Tests should verify both link discovery and binding operations. Example with MockMvc:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAssociationResourceTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderRepresentationPublishesAssociationLinks() throws Exception {
        mockMvc.perform(get("/orders/42").accept("application/hal+json"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.customer.href",
                        endsWith("/orders/42/customer")))
                .andExpect(jsonPath("$._links.products.href",
                        endsWith("/orders/42/products")));
    }

    @Test
    void putBindsCustomerByResourceUri() throws Exception {
        mockMvc.perform(put("/orders/42/customer")
                        .contentType("text/uri-list")
                        .content("http://localhost/customers/7"))
                .andExpect(status().is2xxSuccessful());
    }
}
```

The example assumes test fixtures created order `42`, customer `7`, the repositories are exported, and the `customer` association is optional. The URL in the body must match the base URI and mappings used by the application. Depending on configuration for returning a body on update, a successful response may be `200 OK` or `204 No Content`; therefore the test checks the 2xx status family.

Additional cases to test:

| Case | What to verify |
|---|---|
| `GET` item resource | Contains relations to association resources. |
| `GET` association resource | Returns relationship state and supported media types. |
| `PUT` to-one with one URI | Binds the target resource accurately. |
| `PUT` to-one with multiple URIs | Returns `400 Bad Request`. |
| `POST` to-many | Adds element to the collection association. |
| `DELETE` optional association | Unlinks the relationship without deleting the target resource. |
| `DELETE` required association | Rejected according to association rules. |
| `exported = false` | Association link/endpoint is not exposed. |
| Nonexistent or unauthorized target URI | Request is rejected according to resolution and security rules. |

## 15. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Confusing association resources with item resources | Clients call the wrong endpoint to read or edit the target entity. | Distinguish entity URIs from relationship URIs. |
| Sending entity JSON to an association endpoint | Wrong media type or payload violates contract. | Send URIs using `Content-Type: text/uri-list`. |
| Sending multiple URIs to a to-one association | Request rejected with `400 Bad Request`. | Send only one URI for single-valued relationships. |
| Using POST for a to-one association | Method does not match cardinality. | Use PUT to bind a to-one resource. |
| Assuming DELETE deletes the target entity | Leads to misunderstanding data lifecycles. | DELETE unbinds the relationship; delete entities via their item resource. |
| Assuming every association can be removed | Required relationships may return `405 Method Not Allowed`. | Define optionality and domain rules explicitly. |
| Using ManyToMany for relationships with business attributes | No clear place to store quantity, price, or status. | Create an association entity such as `OrderLine`. |
| Hardcoding paths on the client | Client breaks when `@RestResource` changes paths. | Follow relations and `href` returned by the server. |
| Testing only repositories without HTTP tests | Export, relation, or media-type bugs go undetected. | Add MockMvc integration tests. |

## 16. Design and Implementation Workflow

When exposing relationships between resources, follow this sequence:

1. Determine whether the relationship is a to-one or collection association.
2. Determine whether the relationship has its own data or lifecycle, or is purely a link between existing entities.
3. Declare JPA mappings with the right owning side, optionality, and database constraints.
4. Export the necessary repositories with Spring Data REST.
5. Use `@RestResource` to set paths/relations or hide associations that must not be exposed.
6. Inspect the HAL item resource to discover association links.
7. Use `GET`, `PUT`, `POST`, and `DELETE` according to cardinality and supported media types.
8. Verify permissions, target URIs, cascades, and data integrity.
9. Write integration tests for links, binding, unbinding, and rejected cases.

Association resources turn a relationship between resources into an independently addressable endpoint. When clients follow links and submit target resource URIs with the proper media type, they can modify relationships without knowing entity internals or resending the entire parent resource. When a relationship carries its own data and business rules, elevate it into a domain resource with a clear identity.

## References

- [Spring Data REST – Repository resources, The Association Resource section](https://docs.spring.io/spring-data/rest/reference/repository-resources.html)
- [Spring Data REST – Configuring the REST URL Path](https://docs.spring.io/spring-data/rest/reference/customizing/configuring-the-rest-url-path.html)
- [Spring Data REST – RestResource API](https://docs.spring.io/spring-data/rest/reference/api/java/org/springframework/data/rest/core/annotation/RestResource.html)
- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
