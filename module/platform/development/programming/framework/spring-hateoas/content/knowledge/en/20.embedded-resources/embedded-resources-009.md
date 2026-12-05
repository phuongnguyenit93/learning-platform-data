# Avoiding Reference Cycles in Embedded Resources

Embedded resources help clients receive related data directly inside the current representation. For example, when reading an order, a client may need customer information or part of the order's item list. However, if resources embed each other in multiple directions, the representation can form a reference cycle: an order embeds a customer, the customer embeds a list of orders, and each order continues embedding the customer.

Reference cycles can cause responses to bloat, duplicate data, trigger serialization errors, or produce a confusing API contract. In Spring HATEOAS, the safe design approach is to decide explicitly which resources need to be embedded, limit the depth of embedded data, and use hypermedia links for relationships that require reverse navigation. This lesson explains how to identify reference cycles, choose embedding boundaries, and test representations to prevent unintended recursion.

## 1. How Do Embedded Resources Differ from Hypermedia Links?

An embedded resource includes the data of a related resource inside the current representation. A link only exposes a relationship and a URI so the client can fetch that resource when needed.

For example, an order representation can embed a customer summary:

```json
{
  "id": "42",
  "status": "PENDING",
  "customer": {
    "id": "7",
    "displayName": "Nguyen An"
  }
}
```

Or expose only a link to the customer:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": { "href": "/orders/42" },
    "customer": { "href": "/customers/7" }
  }
}
```

In the first example, customer data resides directly in the order response. In the second example, the client must follow the `customer` link if it needs detailed information. A link does not automatically serialize the customer's representation, so it does not create a data loop just because the customer also has a relationship back to orders.

In HAL, embedded resources are typically represented under `_embedded`, while links reside under `_links`. The exact structure depends on the model and how Spring HATEOAS serializes the representation. Not every nested object in Java automatically becomes a HAL embedded resource; design models according to the media type and contract published by the API.

## 2. How Do Reference Cycles Form?

Consider a domain model with two resource types:

- An `Order` belongs to one `Customer`.
- A `Customer` can have many `Order`s.

The domain relationship can be bidirectional:

```mermaid
flowchart LR
    O[Order] -->|customer| C[Customer]
    C -->|orders| O
```

If a serializer traverses the entire object graph and each representation embeds the full related object, serialization can proceed as follows:

```mermaid
flowchart TD
    A[Order 42] --> B[Customer 7]
    B --> C[Order 42]
    C --> D[Customer 7]
    D --> E[Order 42 ...]
```

This is a reference cycle. It often occurs when an API returns ORM entities with bidirectional relationships directly, or when representation models blindly embed all related resources without limiting depth.

Not every bidirectional relationship in the domain needs to be represented bidirectionally in an API response. The domain may need access to both `order.customer` and `customer.orders`, yet clients do not necessarily need both datasets in the same response.

## 3. Consequences of Recursive Embedding

A reference cycle is not merely a technical error in a JSON serializer. It also alters response size, latency, and the meaning of the API contract.

| Consequence | Why It Happens |
| --- | --- |
| Serialization error or deep recursion | The serializer keeps traversing a relationship that loops back to a previous object. |
| Oversized responses | One resource pulls in many others, each embedding further relationships. |
| Duplicate data | The same customer or order appears repeatedly across different branches. |
| Surge in ORM queries | Reading lazy relationships during serialization can trigger numerous queries. |
| Hard to cache | Representations are large and change whenever any related resource changes. |
| Hard-to-evolve contracts | Changing one resource can deeply affect the responses of many others. |

Even when a serializer has cycle detection and does not throw an error, the response can still contain redundant data or a structure poorly suited to client needs. Therefore, solve this at the representation boundary rather than relying solely on serializer configuration.

## 4. Principle: Embed in One Direction, Link in the Reverse Direction

An intuitive design approach is to choose one primary embedding direction. For example, an order response embeds a customer summary, whereas a customer response only provides a link to the orders collection.

```mermaid
flowchart LR
    O[Order representation] -->|embedded customer summary| C[Customer summary]
    C -.->|orders link| L[GET /customers/7/orders]
```

With this approach:

- Clients reading an order immediately receive the minimal customer information needed for display.
- Clients needing the customer's list of orders follow the `orders` relation.
- The customer resource does not re-embed all orders in every response.
- Data never loops back to the original resource along the same representation branch.

Illustrative HAL example:

```json
{
  "id": "42",
  "status": "PENDING",
  "_embedded": {
    "customer": {
      "id": "7",
      "displayName": "Nguyen An"
    }
  },
  "_links": {
    "self": { "href": "/orders/42" },
    "customer": { "href": "/customers/7" }
  }
}
```

This illustrates a contract with an embedded customer summary and a link to the full customer resource. Depending on how representations are constructed and serialized, model declarations for producing `_embedded` may vary. What must be preserved is keeping embedded sections bounded while navigation to full resources happens via links.

## 5. Use Projections or Summary DTOs Instead of Embedding Domain Entities

An effective way to prevent reference cycles is to avoid placing domain entities directly into representations. Instead, create projections containing only the fields clients need.

Example customer projection:

```java
public record CustomerSummary(
        UUID id,
        String displayName
) {}
```

The order representation keeps only the summary:

```java
public record OrderView(
        UUID id,
        String status,
        BigDecimal total,
        CustomerSummary customer
) {}
```

The assembler builds the view from the domain object:

```java
@Component
class OrderViewAssembler {

    OrderView toView(Order order) {
        Customer customer = order.getCustomer();

        CustomerSummary summary = new CustomerSummary(
                customer.getId(),
                customer.getDisplayName()
        );

        return new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal(),
                summary
        );
    }
}
```

`CustomerSummary` does not contain an `orders` list, so the representation branch stops there. If clients need full details or the customer's order list, the representation can expose relations to the corresponding endpoints.

The example above shows a nested DTO inside the payload. If the contract requires a true HAL embedded resource under `_embedded`, represent and serialize that part using Spring HATEOAS's appropriate hypermedia mechanism. Do not simply rename a Java property to `embedded` and assume the serializer will automatically produce the right HAL structure.

## 6. Use EntityModel and Links for Related Resources

If clients do not need related data immediately, exposing only a link is cleaner. Spring HATEOAS lets you wrap a DTO in `EntityModel` and add links to related resources:

```java
@Component
class OrderModelAssembler {

    EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class).one(order.getId()))
                        .withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.getCustomer().getId()))
                        .withRel("customer")
        );
    }
}
```

In this example, `customer` is a link to the customer endpoint. The model embeds neither `Customer` nor the customer's order list. Clients load related resources only when needed. `OrderView` contains only the order fields this response needs to expose.

## 7. Control Embedding Depth

There is no rule requiring every relationship to be embedded or restricting embedding to exactly one level. Determine maximum depth based on client needs and response cost.

A common policy:

| Level | Suggested Representation | Example |
| --- | --- | --- |
| Root resource | Full representation per contract. | `Order` with ID, status, and total. |
| Relationships needed immediately | Embedded summary or small projection. | Customer ID and name. |
| Deeper relationships | Links to related resources. | Customer's `orders` link or line item's `products` link. |
| Relationships pointing back to root | Link only, never re-embed. | Customer does not re-embed the Order just read. |

For example, an order can embed line items with product code and quantity, while each line item exposes only a link to the product. The product does not embed back all orders containing it.

Depth should be an API contract decision, not an accidental side effect of whichever object the serializer visits first. If multiple detail modes are needed, provide dedicated endpoints or bounded expansion parameters and document them clearly.

## 8. Embedded Collections Do Not Mean the Whole Object Graph

In HAL, a collection can be represented with `_embedded` and clearly named relations. Spring HATEOAS provides `CollectionModel` to represent a collection of representation models; each item can have its own links.

Example order collection:

```java
CollectionModel<EntityModel<OrderView>> model =
        orderAssembler.toCollectionModel(orders);

model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

This collection represents a list of orders. It does not mean every order must embed a customer, the customer must embed all orders, and those orders embed customers again. Each embedding layer must be decided intentionally in the representation model.

When building nested collections or embedded resources with their own relationships, verify the relations at each level and ensure child models do not pull in unnecessary collections. `@Relation` helps customize item and collection relation names; relation names should stay stable so clients can locate the right embedded sections.

## 9. Separate Domain Relationships from Representation Relationships

Relationships in the domain model reflect business rules and how the application accesses data. Relationships in representations reflect the information clients need to receive or navigation capabilities. The two graphs do not need to be identical.

For example, the domain might have:

```java
class Customer {
    private List<Order> orders;
}

class Order {
    private Customer customer;
}
```

This is a bidirectional relationship useful for business logic or ORM. Representations can be designed differently:

- `OrderView` contains `CustomerSummary`.
- `OrderModel` exposes a `customer` link to the full customer.
- `CustomerModel` exposes an `orders` link to the order collection.
- `OrderView` is not embedded back inside `CustomerSummary`.

Do not serialize entities with bidirectional relationships directly and expect JSON or HAL to decide how to break cycles automatically. Build dedicated representations where every field and every link is chosen deliberately.

## 10. Why JsonManagedReference and JsonBackReference Are Not the Primary Solution

Jackson provides annotations such as `@JsonManagedReference`, `@JsonBackReference`, and `@JsonIdentityInfo` to control serialization of object graphs with bidirectional references. They can be useful when an API intentionally serializes an object graph according to Jackson rules.

However, in hypermedia APIs, these annotations do not replace proper representation design:

- They couple serialization rules to domain classes or DTOs, increasing coupling between data models and the JSON contract.
- They do not decide which relationships should be embedded resources versus HAL links.
- They do not prevent oversized responses when many relationship branches are still serialized.
- ID-referenced JSON structures may not correspond to the hypermedia relations clients expect.

Prefer DTOs/projections and clearly structured representation models. Use Jackson annotations only when it is a deliberate serialization choice and the output structure has been thoroughly tested.

## 11. Avoiding Reference Cycles with JPA/Hibernate

Reference cycles frequently appear when a controller returns entities with bidirectional `@OneToMany` and `@ManyToOne` associations directly. Accessing lazy relationships during Jackson serialization can also trigger extra queries or fail when the session has closed.

Practices to avoid this issue:

1. Never return JPA entities directly from controllers.
2. Use projections or DTOs to fetch only the fields needed for the response.
3. Use appropriate queries to load required data, avoiding per-relationship queries inside assembler loops.
4. Do not have assemblers call repositories per item when data can be fetched in batches.
5. Turn reverse relationships into links instead of embedding the entire object graph.
6. Test query counts or monitor SQL when collections grow large.

If an order list needs customer summaries, use a targeted projection or fetch strategy to retrieve customer IDs and names in an appropriate query. There is no need to load the customer's entire order list just to build an order representation.

## 12. Ensuring Links Do Not Create Infinite Navigation Loops

Hypermedia links do not cause serialization loops like embedding does, yet an API can still form a very dense navigation graph. For instance, `Order` has a `customer` link, `Customer` has an `orders` link, and each `Order` again has a `customer` link. These are valid links if they reflect business relationships; clients follow links only when needed.

There is no need to eliminate all bidirectional links. Ensure each relation is meaningful and clients are not forced into automatic unbounded traversal. Clients should navigate based on user tasks, bound the number of steps, or avoid recursively expanding every link automatically.

Distinguish clearly:

- **Embedded data reference cycle:** the server serializes repeated or recursive data inside a single response. Break the graph with projections, depth limits, or replacing relationships with links.
- **Hypermedia link cycle:** resources contain links pointing back to each other. This can be completely valid; clients control navigation.

## 13. Testing Representations for Absence of Reference Cycles

Tests should verify that responses terminate, remain reasonably sized, and contain the exact expected embedding level. Do not just assert that the request returns `200`; the response could still contain unintended duplicate data.

With MockMvc, you can assert the fields and links clients need:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists())
    .andExpect(jsonPath("$._embedded.customer.orders").doesNotExist());
```

The JSONPath expressions in the example illustrate a sample contract; replace them with your API's actual relations and structure. If the customer is embedded as a summary, verify that the summary fields are present and the `orders` collection is not recursively embedded.

Checks to include:

- The response serializes cleanly and does not exceed expected size limits.
- Customer summary contains only necessary fields.
- Reverse relationships are exposed via links instead of re-embedding the root resource.
- Every embedded relation has a stable name.
- Large collections do not pull in unnecessary nested resource layers.
- Database query count does not scale in an N+1 pattern as item count grows.
- Clients can follow links to retrieve details without needing the entire object graph in the initial response.

## 14. Common Mistakes

**Directly embedding bidirectional entities.** `Order.customer` and `Customer.orders` associations can trigger serialization loops. Use DTOs/projections and choose an embedding direction.

**Embedding related resources too deeply.** A single item pulls in large collections and other child relationships. Limit depth and embed only data clients need immediately.

**Assuming every nested object is a HAL embedded resource.** Ordinary object properties and resources under `_embedded` have different serialization structures. Verify the actual media type and model.

**Using Jackson annotations to mask symptoms.** `@JsonBackReference` or `@JsonIdentityInfo` can alter serialization, but they do not produce a good hypermedia contract on their own.

**Re-embedding the root resource in reverse relationships.** If an order embeds a customer, the customer summary should not contain the full list of orders again.

**Confusing link cycles with serialization loops.** Links pointing back and forth form a navigation graph; they do not serialize the entire target resource into the current response.

**Letting assemblers query each relationship individually.** Loading data item-by-item can cause N+1 queries. Prepare projections or batch queries.

## 15. Practice Exercise and Completion Criteria

Design an API for `Order` and `Customer` with a bidirectional domain relationship:

1. Create a domain model with `Order.customer` and `Customer.orders` to model the business relationship.
2. Create `OrderView` containing only order ID, status, total amount, and `CustomerSummary`.
3. Omit `Customer.orders` from `CustomerSummary`.
4. Build the order representation with a self link and a `customer` link.
5. Build the customer representation with a self link and an `orders` link to the order collection.
6. If customer summary needs to be embedded in HAL, configure the representation/embedded relation for the media type and verify `_embedded` has the right structure.
7. Verify that the order response does not re-embed the customer's order list.
8. Verify that the customer response does not re-embed the full customer inside each order.
9. Use MockMvc to confirm navigation links still work when related data is not embedded.
10. Check query counts and response sizes as the collection grows.

You now know how to avoid reference cycles by distinguishing embedded data from links, choosing an intentional embedding direction, using projections to limit fields and depth, separating the domain graph from the representation graph, and testing real HAL responses. This design approach gives clients sufficient context while keeping responses compact, cacheable, and easy to evolve.
