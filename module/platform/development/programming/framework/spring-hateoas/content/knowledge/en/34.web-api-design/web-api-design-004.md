# Resource Naming

Resource naming is a key step when building a REST API. A well-chosen URI helps readers recognize the resource type, identify a specific resource, and understand relationships between resources. In a hypermedia API, URIs are also the targets of links advertised by the server. Clients should discover and follow links returned by the server rather than assembling URIs from an implicit convention.

Spring HATEOAS does not enforce a single URI naming scheme. Spring MVC provides mappings to define endpoints; Spring HATEOAS provides link builders to generate links based on those mappings. Therefore, the development team should agree on resource naming conventions first, then use mappings and link builders to keep the API contract consistent.

## Objectives

After this lesson, you will be able to:

- Distinguish a resource, a collection resource, and the URI identifying a resource.
- Name resources with nouns and represent collections with plural names.
- Choose flat or nested URI structures based on ownership and lifecycle scope.
- Distinguish path segments, query parameters, and link relations.
- Design stable, readable URIs independent of database structure.
- Use Spring MVC mappings and Spring HATEOAS link builders to generate links.
- Express business operations through HTTP methods, resources, and affordances.
- Spot naming mistakes that make an API hard to evolve.

## Resources and URIs

A resource is a concept the API wants to expose: an order, customer, product, payment, or cancellation request. A URI is the identifier used to reference that resource. The two concepts are related but distinct:

- A resource represents a domain object or concept.
- A URI identifies the resource within the API's address space.
- A representation is the data the server sends to describe the state or content of the resource at a point in time.
- A link tells the client which URI can be followed to discover a related resource or operation.

For example, an order might be identified by:

```text
/orders/8f4b2f9a-2e44-4f3d-9a2a-7f93c8c4b4d1
```

This URI does not need to reflect table names, class names, or database primary keys. If the system later migrates from a relational table to another data store, the public URI can stay unchanged.

In REST, clients interact with resources through representations and HTTP semantics. Avoid tying clients to how the server stores data or organizes its packages.

## Resource Naming Rules

### Use Nouns Instead of Verbs

Paths should represent resources. HTTP methods express the kind of operation the client wants to perform:

| Purpose | URI | HTTP method |
|---|---|---|
| List orders | `/orders` | `GET` |
| Create an order | `/orders` | `POST` |
| Retrieve an order | `/orders/{orderId}` | `GET` |
| Replace an order | `/orders/{orderId}` | `PUT` |
| Partially update an order | `/orders/{orderId}` | `PATCH` |
| Delete an order | `/orders/{orderId}` | `DELETE` |

Paths like `/getOrders`, `/createOrder`, or `/deleteOrder/42` repeat the action in the URI name. They force clients to learn a custom RPC convention and break consistency between resources and HTTP methods.

Resource names are usually plural nouns for collections and keep the same collection name for items:

```text
/orders
/orders/{orderId}
/customers
/customers/{customerId}
/products
/products/{productId}
```

The plural rule is not mandated by HTTP or REST. What matters is picking a clear convention and applying it consistently across the entire API. Avoid mixing `/order` and `/orders`, or `/customer/{id}` and `/customers/{id}`.

### Use Lowercase and Hyphens

Path segments should use lowercase letters. When a name has multiple words, separate them with hyphens:

```text
/purchase-orders
/shipping-addresses
/order-items
```

Avoid mixing uppercase letters, underscores, and camelCase within the same API:

| Prefer | Avoid |
|---|---|
| `/shipping-addresses` | `/ShippingAddresses` |
| `/order-items` | `/order_items` |
| `/payment-methods` | `/paymentMethods` |
| `/customer-preferences` | `/CustomerPreferences` |

URI paths are case-sensitive according to the server's URI matching rules. Two paths differing only in case can become two distinct URIs. Standardizing on lowercase reduces errors and avoids unnecessary aliases.

### Choose Meaningful Names in the Business Domain

Resource names should reflect the language understood by domain users and clients. For example, if the API exposes the concept of `shipment`, do not rename it to `logistics-records` or `tbl_ship_hdr` just because internal database tables are named that way.

Prefer stable names:

- `invoices` instead of `invoice_table`.
- `shipments` instead of `delivery_job_records`.
- `customers` instead of `crm_customer_entity`.

Internal names can change with architecture. Resource names are part of the public contract, so choose them from domain language and preserve them across refactors.

## Collection Resources and Item Resources

A collection resource represents a set of resources of the same type. An item resource represents an identified element within a collection.

```mermaid
flowchart TD
    A["/orders"] --> B["/orders/101"]
    A --> C["/orders/102"]
    A --> D["/orders/103"]
```

Collections typically support:

- `GET /orders` to read the list or a page of results.
- `POST /orders` to create an order.
- Query parameters to filter, search, paginate, or sort.

Items typically support:

- `GET /orders/{orderId}` to read a single order.
- `PUT` or `PATCH` to update according to endpoint semantics.
- `DELETE` to delete when business rules allow.

Do not create separate paths for every view of a collection if they are just variants of the same collection. For instance, instead of creating `/newest-orders` and `/expensive-orders`, use query parameters or advertise distinct link relations pointing to the same collection with the appropriate query state.

## Designing Nested URIs

Nested URIs express a clearly scoped relationship. For example, items belonging to an order:

```text
/orders/{orderId}/items
/orders/{orderId}/items/{itemId}
```

This structure fits when items are only accessed in the context of an order or when an item's lifecycle depends on the order. It communicates collection scope and item identity within the parent.

Avoid nesting URIs too deeply:

```text
/customers/{customerId}/orders/{orderId}/items/{itemId}/adjustments/{adjustmentId}
```

Such a long URI forces clients to know the entire relationship hierarchy to identify a single resource. It also causes URIs to change whenever ownership structure changes. If a resource has an independent identity, you can provide a flat canonical URI:

```text
/order-items/{itemId}
```

Then, order and item representations advertise links to navigate to each other. You can keep nested URIs as contextual entry points if they are meaningful to clients, while establishing one canonical URI for stable references.

### Choosing Nested vs. Independent URIs

| Question | Nested URI fits when | Independent URI fits when |
|---|---|---|
| Does the resource have its own identifier? | Identifier only makes sense within parent | Has an independent identifier |
| Lifecycle | Bound to the parent | Can exist independently |
| Access permissions | Always requires checking parent context | Can be accessed via its own identifier |
| Relationship | Ownership is part of identity | Relationship may change or have multiple parents |
| Example | `/orders/101/items/2` | `/order-items/2` |

Do not use nesting merely to mirror foreign keys. Public URIs should express a resource model meaningful to clients, not copy the relational schema.

## Path Segments and Query Parameters

Path segments normally identify a resource or collection scope. Query parameters vary how a collection is queried without creating a new resource type.

| Need | Example |
|---|---|
| Identify an order | `/orders/101` |
| Filter by status | `/orders?status=OPEN` |
| Search by keyword | `/orders?query=keyboard` |
| Paginate | `/orders?page=0&size=20` |
| Sort | `/orders?sort=createdAt,desc` |
| Combine criteria | `/orders?status=OPEN&sort=createdAt,desc&page=0&size=20` |

Do not create new paths for every filter combination:

```text
/open-orders
/closed-orders
/newest-open-orders
/oldest-closed-orders
```

Those variants multiply the endpoint count rapidly and create duplicated contracts. Use query parameters to express query criteria, then advertise corresponding links for client discovery.

If a query has its own semantics, it can be modeled as a search or report resource. For example, `/order-searches/{searchId}` fits when a query is saved, has state, and can be shared or revisited as an independent resource.

## Naming Business Operations

HTTP methods describe fundamental operations on resources. When the business domain has a specific action such as cancelling an order, approving an invoice, or resending an invitation, consider whether the operation can be modeled as a resource or a state change on an existing resource.

For example, if a cancellation request has its own state and history, you can create a cancellation resource:

```http
POST /orders/101/cancellations
Content-Type: application/json

{
  "reason": "Customer request"
}
```

The server can return `201 Created` with the URI of the cancellation resource:

```http
HTTP/1.1 201 Created
Location: /cancellations/9001
Content-Type: application/hal+json
```

The client then follows the link to `/cancellations/9001` to inspect processing status. The name `cancellations` remains a noun; the `POST` HTTP method expresses creating a cancellation request.

If the action only updates a simple status and does not need a separate request resource, `PATCH /orders/101` may be appropriate. Choose the model based on domain semantics rather than wanting an endpoint named after a verb.

Avoid URIs like:

```text
/orders/101/cancel
/orders/101/approveOrder
/orders/101/sendAgain
```

A dedicated action endpoint is occasionally still needed when integrating with legacy systems or protocols that cannot be expressed through resource state. If you take that route, clearly document its semantics, HTTP method, idempotency, and responses in the API contract.

## Link Relations Are Not URI Names

A URI identifies the target of a link. A link relation describes the semantic relationship between the current resource and that target. These two concepts should not be conflated.

For example, an order might advertise:

```json
{
  "_links": {
    "self": {
      "href": "/orders/101"
    },
    "items": {
      "href": "/orders/101/items"
    },
    "customer": {
      "href": "/customers/7"
    },
    "profile": {
      "href": "/profiles/orders"
    }
  }
}
```

The `customer` relation states that the link leads to the associated customer. It does not require the target URI to live under `/orders/101`. Likewise, the `items` relation indicates the order's item collection, while the specific URI is chosen by the server.

In Spring HATEOAS, `Link` pairs a URI with a relation. You can use standard relations from `IanaLinkRelations` or custom relations identified by URIs. When using HAL, `CurieProvider` can shorten custom relation URIs into CURIEs.

For a hypermedia client, what matters is looking up a link by relation and following the returned URI. Clients should not construct `/orders/{id}/items` themselves just because that path appears in documentation examples.

## Stable Resource Identifiers

A public URI needs to stay stable across implementation changes. When choosing identifiers, consider:

- Use identifiers that do not change over the resource's lifecycle.
- Avoid exposing internal sequential numbers if they reveal business scale or system structure.
- Avoid using mutable attributes such as customer name or email as the primary identifier.
- Choose UUIDs, business codes, or opaque identifiers according to domain requirements.
- Ensure identifiers are properly encoded when appearing in path segments.

Examples:

```text
/customers/7f5d1a3e-4f7d-4c6f-9c6f-1b3c4d5e6f70
/invoices/INV-2026-00421
```

Not every API needs UUIDs. A meaningful business order code can be a good choice if it is immutable, unique, and poses no security risk. Identifiers do not replace authorization: knowing a URI does not mean the client is authorized to access the resource.

### Avoid Exposing Implementation Structure

Avoid URIs that reflect internal details:

```text
/api/v2/tbl_order/row/101
/hibernate-proxy/order/101
/internal-service-a/orders/101
```

Names like `tbl_order` or `internal-service-a` couple the public contract to the database and topology. Choose resource names from the domain and keep the implementation layer free to change independently.

## Standardizing URIs Across the API

A naming convention should include the following decisions:

| Component | Recommended convention |
|---|---|
| Path | Lowercase, compound words separated by hyphens |
| Collection | Plural noun |
| Item | Collection path plus identifier |
| Identifier | Stable, independent of mutable attributes |
| Relationships | Moderate nesting or independent URI with links |
| Filters | Query parameters |
| Sorting and pagination | Query parameters or server-advertised link templates |
| Actions | HTTP methods and resource state; create an action resource when it has its own identity/lifecycle |
| Extensions | Avoid `.json` suffixes when content negotiation determines the media type |

Do not use trailing `/` inconsistently. Pick one redirect or canonical URI policy and apply it uniformly. Avoid letting `/orders` and `/orders/` behave differently if they represent the same collection.

### API Versioning

Do not embed versions inside resource names like `/v2-orders` or `/orders-v2`. If your organization chooses URI versioning, keep the version in one consistent position, such as `/api/v2/orders`. If using content negotiation or media type versioning, clearly advertise media types and keep resource URIs version-independent when architecture allows.

Versioning is an API-contract-level decision. Do not change URIs just because of code refactoring or framework upgrades. When a public path must change, you can maintain aliases or redirects during the transition period and use link relations so clients discover the new URI.

## Applying Resource Naming in Spring MVC

Spring MVC uses mappings to connect resource paths to handler methods. Example:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

record OrderSummary(UUID id, UUID customerId, String status, long total) {
}

interface OrderService {
    OrderSummary findById(UUID id);
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    EntityModel<OrderSummary> one(@PathVariable("orderId") UUID orderId) {
        OrderSummary order = orders.findById(orderId);

        return EntityModel.of(
            order,
            linkTo(methodOn(OrderController.class).one(orderId))
                .withSelfRel()
        );
    }
}
```

`@RequestMapping("/orders")` defines the collection path; `@GetMapping("/{orderId}")` defines the item path. Naming the parameter `orderId` makes the identifier clear in the method signature. `linkTo(methodOn(...))` generates the self link from the declared mapping, so when the path changes in the controller, the link builder follows the updated mapping.

### Building Links to Related Resources

If an item relates to a customer, advertise a link to the customer resource:

```java
Link customer = linkTo(
    methodOn(CustomerController.class).one(order.customerId())
).withRel("customer");
```

If an order has an items collection mapped as:

```java
@RestController
@RequestMapping("/orders/{orderId}/items")
class OrderItemController {

    record OrderItemView(java.util.UUID id, String sku, int quantity) {
    }

    @GetMapping
    org.springframework.hateoas.CollectionModel<OrderItemView> all(
            @PathVariable("orderId") java.util.UUID orderId) {
        return org.springframework.hateoas.CollectionModel.empty();
    }
}
```

you can build the link with:

```java
Link items = linkTo(
    methodOn(OrderItemController.class).all(orderId)
).withRel("items");
```

This snippet illustrates the mappings and link construction; querying and model conversion depend on the application. Using `methodOn()` avoids repeating path templates in multiple places.

## Naming Repository Resources with Spring Data REST

If using Spring Data REST, you can customize collection resource names with `@RepositoryRestResource`:

```java
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;

@RepositoryRestResource(
    path = "purchase-orders",
    collectionResourceRel = "purchaseOrders"
)
interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {
}
```

`path` defines the path segment of the repository resource. `collectionResourceRel` defines the collection relation in representations. These two settings serve different purposes: one sets the URI, the other sets the hypermedia relation.

If a query method needs its own path and relation, you can use `@RestResource`:

```java
@RestResource(path = "by-status", rel = "byStatus")
Page<PurchaseOrder> findByStatus(
    @Param("status") OrderStatus status,
    Pageable pageable
);
```

The path `by-status` sets the search resource URI; the `byStatus` relation is the name clients use to find the link in the search representation. Avoid exposing Java method names as the client contract if you want to retain the freedom to rename methods.

## Testing the Resource Naming Contract

Tests should verify both endpoint paths and serialized links. Do not only check that the controller returns `200`; an endpoint can return valid data while advertising the wrong relation or URI.

MockMvc example:

```java
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderResourceNamingTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void exposesCanonicalOrderPathAndSelfLink() throws Exception {
        UUID id = UUID.fromString(
            "8f4b2f9a-2e44-4f3d-9a2a-7f93c8c4b4d1"
        );
        UUID customerId = UUID.fromString(
            "7f5d1a3e-4f7d-4c6f-9c6f-1b3c4d5e6f70"
        );
        given(orders.findById(id))
            .willReturn(new OrderSummary(id, customerId, "OPEN", 1250000));

        mockMvc.perform(get("/orders/{orderId}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(id.toString()))
            .andExpect(jsonPath("$._links.self.href")
                .value(org.hamcrest.Matchers.endsWith("/orders/" + id)));
    }
}
```

This is a slice test for the example controller. In a real project, import HATEOAS configuration if the test slice does not pick up the corresponding auto-configuration. If the application uses a base path or reverse proxy, verify URIs against the deployment configuration rather than hardcoding the host.

Additional tests should verify:

- Collection resources and item resources follow the same naming convention.
- Paths use only lowercase letters and hyphens per the API convention.
- The `self` link points to the canonical URI.
- Link relations to `customer` or `items` exist and have valid URIs.
- Query parameters are not mistakenly turned into path segments.
- Legacy URIs continue to work during a migration window if existing clients depend on them.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using verbs in paths for basic CRUD | Mixes actions with resources and duplicates HTTP method semantics | Use nouns and HTTP methods |
| Mixing singular/plural | Clients struggle to predict collection and item URIs | Pick one convention, typically plural collections |
| Using table or class names as URIs | Contract depends on persistence and code | Use domain language |
| Deep nesting | URIs depend on the entire relationship tree | Choose flat canonical URIs and advertise links |
| Using mutable names as identifiers | Resource URI changes when data changes | Use stable identifiers |
| Creating a path per filter | Endpoint count grows rapidly | Use query parameters or search resources |
| Confusing relation with path | Clients attach semantics to URI structure | Look up links by relation and follow returned URIs |
| Hardcoding link strings in multiple places | Links break when mappings change | Use `WebMvcLinkBuilder` or assemblers |
| Putting version inside resource names | Creates duplicate, hard-to-maintain resource names | Apply a consistent API-level versioning strategy |
| Assuming knowing a URI grants access | Can introduce access-control vulnerabilities | Enforce authorization independently of identifiers |

## Key Takeaways

A resource is a domain concept; a URI is an identifier, and a representation is the data describing the resource. Use nouns, consistent collection names, lowercase letters, and hyphens. Keep nested URIs limited to what is needed for resource scope or lifecycle; use independent canonical URIs when resources have their own identity. Paths identify resources, query parameters vary how collections are queried, and link relations describe semantic relationships. In Spring MVC, declare clear mappings and use `WebMvcLinkBuilder` to build links from those mappings. For hypermedia clients, the server advertises links and the client follows them instead of concatenating URIs manually.

## References

- [RFC 3986 – Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [Spring HATEOAS – Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc.links)
- [Spring Data REST – Repository resources](https://docs.spring.io/spring-data/rest/reference/repository-resources.html)
