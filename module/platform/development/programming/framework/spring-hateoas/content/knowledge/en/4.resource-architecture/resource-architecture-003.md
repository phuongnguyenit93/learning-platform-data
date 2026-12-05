# Resource Identifier

In REST, a resource is identified by an identifier, typically a URI (Uniform Resource Identifier). Clients use the URI to reference the resource they want to read or interact with. For example, `/orders/42` can be the URI of an order; `/orders` can be the URI of the orders collection.

Resource identification is the foundation of REST architecture and hypermedia. When URIs are designed clearly, the server can serve different representations of the same resource, and clients can follow links returned by the server to discover related resources. Spring HATEOAS supports creating these links based on controller mappings, avoiding scattered, duplicated URI strings throughout application code.

After this lesson, you will be able to:

- Distinguish between resources, resource identifiers, representations, and internal data keys.
- Design understandable, stable URIs that accurately reflect the resource.
- Choose natural identifiers, surrogate identifiers, or UUIDs according to business requirements.
- Organize URIs for collections, items, and sub-resources.
- Create links to resources using Spring HATEOAS.
- Recognize risks when identifiers change, leak information, or are misused as an authorization mechanism.

## How Are Resources Identified?

A resource is a concept that a system wants to expose through its REST interface. It can be a single object such as an order, a collection such as a list of orders, or a business concept such as an invoice and payment.

The URI identifies the resource. When a client sends a request to that URI, the server handles the request and can return a representation of the resource. Representations are typically JSON, XML, or a hypermedia format such as HAL JSON. URIs and representations serve different roles:

| Concept | Answers the question | Example |
| --- | --- | --- |
| Resource | Which concept is the system exposing? | Order number 42 |
| URI | Where does the client reference the resource? | `/orders/42` |
| Representation | Which data describes the resource? | JSON containing ID, status, and total amount |
| Representation format | Which rules encode the data? | `application/hal+json` |
| Storage key | Which value does the database use to locate the record? | `order_pk = 91827` |

A resource can have multiple representations. At the same URI `/orders/42`, a client may receive HAL JSON or another representation depending on `Accept` and what the server supports. Changing the representation format does not necessarily create a new resource.

A resource identifier also does not have to match the primary key of a database table. For example, an order may have internal key `91827`, while the API exposes order code `ORD-2026-0042` or a UUID. The server maps the public identifier to the internal object while processing the request. This separation allows storage structures to change while the URI contract remains stable.

## URI and URL

A URI is a resource identifier. A URL (Uniform Resource Locator) is a type of URI that specifies how to locate a resource. In HTTP APIs, links are usually absolute URLs or relative URI references that can be resolved into URLs.

An HTTP URI can consist of the following parts:

```text
https://api.example.com/v1/orders/42?expand=items#summary
|---- scheme ---| |---- authority ----| |-- path --| |query| |fragment|
```

- **Scheme:** how the resource is accessed, typically `https`.
- **Authority:** the host and optionally the port, for example `api.example.com`.
- **Path:** the path identifying the resource or part of the resource hierarchy, for example `/v1/orders/42`.
- **Query:** additional request parameters, commonly used for filtering, sorting, pagination, or requesting representation options.
- **Fragment:** an internal locator within a representation or document; fragments are not sent in HTTP requests to the server.

In API design, the path typically expresses the identity of a collection or item. The query typically expresses how to filter the collection or request a specific view. For example:

```text
GET /orders/42
GET /orders?status=PENDING_PAYMENT
GET /orders?page=0&size=20&sort=createdAt,desc
```

The first request references a specific order. The next two query the orders collection with different filtering or pagination conditions. Queries should not become a dumping ground for a long list of core item-identifying attributes when a clear item URI is more appropriate.

## Principles for Designing Resource URIs

A URI is part of the API contract. Clients may store, share, log, or follow URI links over long periods. Therefore, design URIs to be meaningful, consistent, and maintainable.

### Use Nouns to Represent Resources

Paths should generally be named with plural nouns for collections and item identifiers for individual elements:

```text
/orders
/orders/42
/customers
/customers/7
/products
/products/sku-ABC-001
```

These URIs represent resources. HTTP methods describe operations on the resources:

| Request | Common meaning |
| --- | --- |
| `GET /orders` | Read the orders collection |
| `POST /orders` | Create a new order in the collection |
| `GET /orders/42` | Read the order with identifier 42 |
| `PUT /orders/42` | Replace the order representation per the API contract |
| `PATCH /orders/42` | Partially update the order |
| `DELETE /orders/42` | Delete or request deletion of the order per API policy |

You do not need to create separate paths for every verb like `/getOrders`, `/createOrder`, or `/deleteOrder`. Using HTTP methods with proper semantics keeps the interface consistent and helps HTTP intermediaries understand requests better.

Some business actions that do not fit simple CRUD operations can still be modeled as resources. For example, a payment can be a `/payments` resource, or a payment action can be advertised via an affordance pointing to the appropriate endpoint. Choose the model based on business semantics and the contract you need to provide, not merely on service method names.

### Use Hierarchy When Relationships Are Meaningful

Nested URIs can express relationships between parent and child resources:

```text
/customers/7/orders
/customers/7/orders/42
/orders/42/items
/orders/42/items/3
```

This structure can be useful when a child item only makes sense within a parent's scope or when the API wants to state the access context explicitly. However, avoid deep nesting just to mirror database table structures or internal object graphs.

Consider: does order 42 have an independent identifier, or can it only be identified through the customer? If an order has an independent URI `/orders/42`, clients can reference it from many contexts. Link relations can connect `/customers/7` to `/orders/42` without forcing clients to maintain full nested paths.

### Maintain Identifier Stability

Public URIs should remain stable throughout a resource's lifecycle. If a display name, email, status, or owner changes, the URI should not change along with it unless the business identifier itself is designed to change.

For example, do not use a customer's name as the primary identifier:

```text
/customers/Nguyen-Van-An
```

Names can collide, change diacritics, change spelling, or be updated. You can use a more stable identifier instead:

```text
/customers/8f2c6d80-6c6d-4a22-9c4d-7d4d20a0d101
```

The customer's name can still appear in the representation for display. If an API must support an old URI after an identifier change, define explicit alias or redirect rules and test them.

### Keep Paths Readable and Consistent

Some helpful conventions:

- Choose either singular or plural for collections and stay consistent.
- Use lowercase in paths to avoid confusion, since paths may be treated case-sensitively by servers or proxies.
- Use hyphens to separate words in slugs when needed, such as `/purchase-orders`.
- Avoid putting spaces, special syntactic characters, or hard-to-encode strings in paths.
- Do not include table names, Java class names, service names, or package structures in public URIs.
- Keep URIs reasonably short; path depth should reflect genuine resource relationships.

URI paths are strings subject to encoding rules. Reserved characters such as `/`, `?`, `#`, and `%` carry syntactic meaning. If an identifier contains such characters, encode each URI component properly. Never concatenate arbitrary input strings directly into URLs, as that can produce malformed URIs or unexpectedly alter path/query structure.

## Choosing an Identifier Type

Public identifiers can be natural keys, surrogate keys, or UUIDs. No single choice fits every system; consider stability, readability, uniqueness, security, and integration requirements.

| Identifier type | Example | Advantages | Limitations |
| --- | --- | --- | --- |
| Natural key | SKU code, public order code | Business-meaningful, easy to communicate | Rules may change, uniqueness must be guaranteed |
| Sequential number | `42`, `1008` | Short, readable, storage-efficient | Predictable, may reveal scale or ordering |
| UUID | `8f2c6d80-...` | Extremely low collision probability, easy to generate distributedly | Long, hard to read and copy |
| Slug | `spring-hateoas-guide` | Readable, good for public resources | May change, collide, or require normalization |

### Natural Keys

Natural keys come from the business domain, such as a book's ISBN, a product SKU, or an invoice code. Choose this type when the code already has stable rules, is unique, and is widely used across integrations.

Before putting a natural key in a URI, answer:

- Can the code change when business rules change?
- Can the code be reused after a resource is deleted?
- Is the code case-sensitive?
- Does it contain characters that require encoding?
- Does the code contain personal or internal information?

If the code can change, you can treat it as a lookup attribute instead of the resource's primary identifier. A stable surrogate identifier is usually better suited for public URIs.

### Surrogate Keys and Sequential Numbers

Surrogate keys are values generated solely to identify records, carrying no business meaning. Sequential numbers are simple and short, but they can allow users to infer resource volume or enumerate IDs sequentially.

An unpredictable URI is no substitute for authentication and authorization. The API must verify whether the caller has permission to access a specific resource regardless of whether the identifier is `42` or a long random string.

### UUIDs and Distributed Identifiers

UUIDs fit well when multiple services or nodes need to generate identifiers without consulting a central sequence generator. UUIDs also make it harder for users to guess the next ID, though they are neither secrets nor access tokens.

Example of UUID in Java:

```java
import java.util.UUID;

UUID orderId = UUID.randomUUID();
String publicId = orderId.toString();
```

If you use UUIDs in URIs, keep their representation and parsing consistent. Do not change UUID formats across versions without a compatibility strategy.

### Tenant-Scoped Identifiers

In multi-tenant systems, resources can be accessed via tenant-scoped URIs:

```text
/tenants/acme/orders/42
```

Alternatively, the system can keep the URI `/orders/42` and obtain the tenant from authentication claims or request context. The choice depends on the resource model and public contract. Either way, the server must verify that the resource belongs to a tenant the caller is authorized to access. Do not trust a tenant ID simply because the client sent it in the path.

## Collections, Items, and Sub-resources

A common API structure has collections and items:

```text
/orders             collection
/orders/42          item
/orders/42/items    child collection
/orders/42/items/3  child item
```

Collections can support filtering, searching, sorting, and pagination via query parameters. For example:

```text
GET /orders?status=PAID&sort=createdAt,desc&page=0&size=20
```

These parameters alter the result set or how the collection is presented. They do not necessarily create a new business resource with an independent lifecycle.

If a search result needs to be saved, shared, or referenced long-term, the application can model it as its own resource, such as `/saved-searches/abc123`. In that case, the search result has a clear identifier and lifecycle instead of relying on a long query string.

### Nested URIs vs. Standalone URIs

Choose a nested URI when parent context is an essential part of identifying the child resource. Choose a standalone URI when the child resource can be referenced from multiple places or has its own lifecycle.

A design can provide both URIs if there is a clear need:

```text
/orders/42/items/3
/order-items/3
```

If two URIs represent the same resource, define the canonical URI, which relation leads to it, and how alternative URIs are handled. Avoid letting two endpoints return conflicting representations or apply different update rules for the same resource.

## Stable URIs and API Evolvability

Identifiers are part of the external contract. Once a URI is published, clients may store it in databases, bookmarks, caches, logs, or message queues. Therefore, changing URIs can impact systems outside server deployment control.

Ways to manage change:

- Use stable identifiers independent of display names or storage locations.
- Separate API versioning from internal resource identifiers. If using a `/v1` prefix, clearly specify whether versioning applies to the contract or endpoints.
- When a URI must move, publish the new link and maintain aliases or redirects according to your compatibility policy.
- Update clients to follow links from responses rather than constructing URLs manually.
- Do not reuse a deleted resource's URI for another resource if doing so could cause older clients to misinterpret the reference.
- Use link relations and canonical links to advertise the official URI when multiple access paths exist.

A URI can remain stable while its representation changes over time. For example, `/orders/42` still identifies the same order, while `status`, `total`, or available links change as the order moves through business states.

## Resource Identifiers in Spring HATEOAS

Spring HATEOAS helps controllers and assemblers build links from declared mappings. This reduces errors from hand-written paths and lets the application adjust URI structure in one place.

### Using `linkTo` and `methodOn`

Suppose a controller provides a collection and an item endpoint:

```java
import java.util.Optional;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<Order> one(@PathVariable Long id) {
        Order order = orderService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("collection"));
    }

    @GetMapping
    CollectionModel<EntityModel<Order>> all() {
        var items = orderService.findAll().stream()
            .map(order -> EntityModel.of(order,
                linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()))
            .toList();

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

This snippet assumes `OrderService.findById` returns `Optional<Order>` and `findAll` returns a list of orders. `@PathVariable` binds the identifier from the path. `methodOn(OrderController.class).one(id)` creates a proxy invocation so Spring HATEOAS can inspect the method's mapping and parameters; the controller method is not executed as a real request during link creation. `withSelfRel()` marks the link to the item itself, while `withRel("collection")` describes the link to the collection.

When the mapping changes from `/orders/{id}` to another structure, links generated from the controller mapping automatically follow the new structure. Clients consuming the `self` or `collection` relations do not need to know how the concrete path changed.

### UUID Identifiers in Controllers

If the application uses UUIDs as public identifiers, the controller can declare a `UUID` parameter type:

```java
import java.util.UUID;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping("/{id}")
EntityModel<Order> one(@PathVariable UUID id) {
    Order order = orderService.findByPublicId(id);
    return assembler.toModel(order);
}
```

Spring MVC can convert the path variable to a `UUID`. The service maps the public ID to the domain object or internal storage key. Return an appropriate status code if the ID format is invalid or the resource is not found; do not let conversion or lookup failures turn into unexplained server errors.

### Centralizing Link-Building Rules with an Assembler

When multiple endpoints need to create the same kind of representation, `RepresentationModelAssembler` centralizes how a resource is mapped to an `EntityModel`. The assembler can attach the `self` link, collection link, and links to related resources. This keeps all responses using the same relations and identifier rules.

Avoid letting the assembler build URLs by concatenating IDs into path strings. Use `linkTo(methodOn(...))` or an appropriate URI builder so the framework handles mappings and encoding. When creating links with query parameters, use a builder that properly encodes parameters rather than concatenating strings directly.

### Reference URIs and Application Host

Links in responses can be relative or absolute URIs. Relative URIs such as `/orders/42` are typically resolved by the client against the response URI. Absolute URIs include scheme and host, which is useful when the API needs to publish full addresses or is accessed through a gateway.

In environments with reverse proxies or API gateways, the application must be configured properly to emit the external host, scheme, and prefix. Otherwise, the server might emit internal links such as `http://localhost:8080/orders/42` or HTTP links while clients connect over HTTPS. Verify forwarded headers and proxy configuration for your deployment environment; never accept arbitrary hosts from untrusted headers.

## Security and Privacy of Identifiers

Public identifiers should be treated as information others may learn. A URI is not a secret, and knowing a URI does not mean the caller has permission to access the resource.

Important considerations:

- **Do not rely on ID unpredictability for authorization.** Sequential IDs and UUIDs alike must be accompanied by server-side access control checks.
- **Avoid IDs containing personal data.** Do not put emails, phone numbers, document numbers, or sensitive details in paths.
- **Avoid leaking internal data.** Do not expose raw record sequence numbers directly if they reveal business metrics you do not intend to publish.
- **Prevent horizontal privilege escalation (IDOR/BOLA).** For every request with an ID, verify that the caller is allowed to access that specific resource and tenant.
- **Do not use URIs as authentication tokens.** If a link grants temporary access, design a dedicated token with scoped permissions and expiration, and protect it from leaking via logs or referrers.
- **Validate and encode inputs.** Never concatenate path segments directly from untrusted data; validate ID formats and use URI builders.

For example, two customers may both call `GET /orders/42`. The server must verify whether order 42 belongs to the scope each caller is permitted to view. Otherwise, guessing or swapping IDs in the URL can expose another user's data.

## Testing Identifiers and Links

Testing URIs is not just verifying that an endpoint returns status `200`. You should verify that identifiers resolve properly, links point to the right resources, and the contract remains intact when mappings change.

Example with Spring MVC Test:

```java
@Test
void orderHasStableSelfLink() throws Exception {
    mockMvc.perform(get("/orders/{id}", 42)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith("/orders/42")));
}
```

In real applications, avoid hardcoding the host if it varies by environment. The example above checks the trailing path segment of the URI; you can add URI parsing assertions to verify scheme, host, or prefix according to your deployment contract. Test data must be set up so ID 42 maps to the expected order.

Cases worth testing:

1. Valid ID returns the expected resource.
2. Malformed ID returns an appropriate client error, such as `400 Bad Request`.
3. Well-formed but nonexistent ID returns `404 Not Found`.
4. Unauthorized users cannot access resources by substituting IDs.
5. `self` link points to the right item and collection link points to the right collection.
6. URIs are properly encoded when IDs or queries contain special characters.
7. Links are generated accurately after controller mappings or proxy settings change.
8. Legacy URI aliases or redirects work according to the published compatibility policy.

## Common Mistakes

**Using database primary keys as public identifiers without thought.** Internal keys can change during system migrations, reveal data ordering, or couple the API too tightly to storage structure. Choose public identifiers based on lifecycle and integration requirements.

**Using mutable names or attributes as the primary URI.** Display names and emails can change or collide. Prefer stable identifiers; use names as representation data or search criteria.

**Stuffing every filter condition into the path.** Paths should identify resources and resource relationships. Queries are better suited for filtering, pagination, sorting, and collection query options.

**Nesting URIs too deeply to match database structure.** APIs model business resources and relationships, not raw storage schemas.

**Assuming UUIDs guarantee security.** UUIDs are harder to guess than sequential numbers, yet they can still leak through logs, browser history, or responses. Authentication and authorization remain mandatory.

**Building URLs by string concatenation.** String concatenation invites slash, encoding, query, and host bugs. Use the framework's link builders and URI builders.

**Assuming a resource has only one representation.** The same URI can serve multiple media types. Distinguish resource identity from representation format and use content negotiation properly.

## Conclusion

Resource identifiers are the foundation for clients to reference resources in REST. Public URIs should reflect meaningful resources and relationships, stay stable across their lifecycle, remain cleanly decoupled from storage keys, and avoid sensitive information. Collections, items, and sub-resources should be organized according to business semantics; query parameters handle collection queries and representation options.

In Spring HATEOAS, build links from controller mappings or assemblers instead of concatenating URI strings. In testing, verify ID resolution, relations, target URIs, authorization, and link preservation when the API evolves. A well-designed identification scheme lets clients reference resources reliably while allowing the server to evolve its internal implementation.
