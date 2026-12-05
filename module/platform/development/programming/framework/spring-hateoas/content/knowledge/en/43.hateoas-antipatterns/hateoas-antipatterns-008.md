# Uncontrolled embedding

Spring HATEOAS allows a representation to contain both navigation links and embedded resources. In HAL, links live under _links while embedded content lives under _embedded. Embedding helps clients retrieve related data in the same response, reducing follow-up requests and providing a smoother experience.

The problem arises when an API embeds every relationship present in the domain model, without bounding count, depth, or data size. A single order response may pull in the customer, address, every line item, product, supplier, inventory, history, and related orders. The result is oversized payloads, query counts growing with item count, duplicated data, hard-to-enforce access controls, and clients tightly coupled to internal structures.

This is the **uncontrolled embedding** anti-pattern: the server turns a resource into a dump of the entire object graph instead of designing representations tailored to the client's navigation needs.

## Embedding and linking solve different problems

Links tell the client where to reach a related resource and what relationship it bears to the current resource. Embedding delivers part of the related resource's content directly inside the current response.

Example HAL response for an order:

~~~json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "customer": {
      "href": "/customers/customer-7"
    },
    "items": {
      "href": "/orders/order-42/items"
    }
  },
  "_embedded": {
    "customer": {
      "name": "Nguyễn An",
      "tier": "GOLD"
    }
  }
}
~~~

In this example, the client immediately receives the customer's name to display beside the order, while still having links to the full customer resource and the line-items collection. The embedded customer is a preview; the customer link is the entry point to the standalone resource.

These two approaches are not mutually exclusive. A relation can have both a link for navigation and an embedded preview for immediate use. However, the preview must have a well-defined scope so clients do not mistake it for the complete target resource.

## Why does embedding everything cause harm?

Suppose one page contains 30 orders. Each order has 5 line items; each line embeds a product; each product embeds a supplier and warehouse list. A single collection request can generate hundreds or thousands of objects and links.

Multiple costs tend to rise together:

| Cost | Consequence of unbounded embedding |
| --- | --- |
| Database | Lazy loading and N+1 queries as the assembler traverses relationships |
| CPU | Converting many objects, building many links, and serializing JSON |
| Memory | Holding large object graphs in heap for a single response |
| Network | Larger payloads, higher transfer times, and slower client parsing |
| Cache | A minor change to a child resource forces parent responses to update or revalidate |
| Security | Easy to accidentally include sensitive fields or data outside the caller's permissions |
| API contract | Clients couple to deeply nested structures and become hard to evolve independently |

Response size does not depend solely on the root collection's item count. If each item embeds a child collection, object counts can multiply across every level's cardinality. For example, 30 orders × 5 line items × 2 related records already creates hundreds of nodes before counting links and metadata.

## Manifestations of the anti-pattern

### Embedding the entire object graph

An assembler takes a JPA entity and returns its relationships directly. Jackson or the HAL serializer keeps traversing getters and inadvertently loads additional data.

~~~java
// Anti-pattern example: returning an entity with broad relationships.
@GetMapping("/orders/{id}")
Order get(@PathVariable UUID id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

Entities may have bidirectional relationships such as Order → Customer → Orders → Customer. Without controls, serialization can recurse deeply, fail with serialization errors, or force JSON annotations just to dodge reference cycles.

The API should define dedicated representations and explicitly choose which fields appear. Never use persistence entities as the HTTP contract.

### Embedding unbounded collections

An order might have thousands of line items, or a customer might have tens of thousands of transactions. Embedding the entire collection in an item response turns what looks like a small GET request into a bulk download.

If a collection can grow over time, treat it as a separate resource with its own URI and pagination. The parent representation only needs a link to that collection, or a strictly bounded preview if there is a clear product reason.

### Embedding the same resource repeatedly across a collection

A page has 50 orders belonging to only 4 customers. If each order re-embeds the full customer object, the response duplicates the same data dozens of times. When customer data updates, copies within the same response could even become inconsistent if fetched at different moments.

You can embed a small, stable preview such as display name and tier. For large profiles or independently changing data, use a customer link so clients fetch the resource when needed.

### Embedding data unrelated to the task

A client rendering an order list may only need order code, status, total amount, and customer name. Embedding audit history, full addresses, payment details, and warehouse information inflates the payload with data the screen never uses.

Representations should reflect the resource and common client tasks. When a client needs deep details, expose a sub-resource with its own link.

### Embedding sensitive data simply because the caller can read the parent

Permission to read an order does not automatically grant permission to read all customer fields, payment details, or internal notes. When an assembler embeds entire related objects, the API can inadvertently bypass authorization boundaries.

Every embedded resource and sensitive field must obey its corresponding access policy. Omitting a link or skipping embedded data only aids discoverability; the target resource endpoint must still check permissions when called directly.

## Rules for deciding whether to embed or link

Embed a resource only when that content is small, bounded, directly relevant to the current task, and permitted for the caller. If any of those conditions does not hold, prefer a link.

| Criterion | Embedding fits when | Linking fits when |
| --- | --- | --- |
| Size | Small preview with few fields | Large resource or many relationships |
| Cardinality | Single resource or small, hard-bounded collection | Collection can grow without bound |
| Usage | Most clients need it immediately | Only some clients or screens need it |
| Lifecycle | Data changes rarely and is tightly bound to the task | Resource changes independently or has separate caching |
| Authorization | Same verified access scope | Separate policy or independent permission checks needed |
| Pagination | No separate pagination required | Has its own sorting, filtering, or pagination |
| Evolution | Preview contract is small and stable | Resource can evolve independently |

There is no rule that every to-one relationship must be embedded or every to-many relationship must be linked. Cardinality is a strong signal, yet the final choice depends on client needs, size, permissions, and data lifecycle.

## Designing bounded previews

A preview should:

- Include only fields clients commonly need in the current context.
- Have a defined maximum size and item count.
- Exclude secrets or fields belonging solely to the target resource.
- Have a clear relation name.
- Include a link to the full resource when clients need more detail.
- Avoid nesting further large collections or unbounded object graphs.

For example, an order can embed a customer preview containing displayName and tier while keeping the customer link. Line items might embed only sku, productName, and quantity; stock levels, long descriptions, and price history live in separate resources.

If you need to display the three most recent line items, give them a distinct relation such as recentItems and publish an items link to the full collection. Do not reuse the same relation for a partial subset and mislead clients into thinking it is the full list.

## Using HalModelBuilder for intentional embedding

Spring HATEOAS provides HalModelBuilder to construct HAL representations containing embedded documents and link-associated previews. The following example embeds only a customer summary while the customer link points to the full resource:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

record CustomerPreview(String displayName, String tier) {}

record OrderSummary(UUID id, String status, BigDecimal total) {}

@RestController
class OrderController {

    private final OrderQueryService orderQueryService;
    private final TenantResolver tenantResolver;

    OrderController(
            OrderQueryService orderQueryService,
            TenantResolver tenantResolver) {
        this.orderQueryService = orderQueryService;
        this.tenantResolver = tenantResolver;
    }

    @GetMapping(
        value = "/orders/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    RepresentationModel<?> one(
            @PathVariable UUID id,
            Authentication authentication) {
        UUID tenantId = tenantResolver.tenantId(authentication);
        OrderView view = orderQueryService.findView(tenantId, id);

        Link self = linkTo(
            methodOn(OrderController.class).one(id, null)
        ).withSelfRel();

        Link customer = linkTo(
            methodOn(CustomerController.class).one(view.customerId())
        ).withRel("customer");

        return HalModelBuilder.halModelOf(
                new OrderSummary(id, view.status(), view.total()))
            .preview(new CustomerPreview(
                view.customerName(),
                view.customerTier()))
            .forLink(customer)
            .link(self)
            .build();
    }
}
~~~

preview(...).forLink(customer) places the preview into _embedded under the link's relation while keeping the customer link in _links. The client can display the customer name immediately, then follow the link for the detailed profile.

OrderView is a DTO prepared beforehand by the query service; it contains only the data needed for this response. This example assumes OrderQueryService retrieves both the order and customer preview using a query projection or bounded fetch plan. Never issue separate repository calls per field from the assembler.

## Embedding small collections while linking to the full collection

When the product needs to display a few recent items directly on the order page, you can embed a strictly bounded preview collection. The items link still leads to the paginated collection:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

record OrderItemPreview(String sku, String name, int quantity) {}

RepresentationModel<?> toOrderModel(
        OrderView order,
        List<OrderItemPreview> recentItems,
        Link self,
        Link itemsLink) {

    if (recentItems.size() > 3) {
        throw new IllegalArgumentException(
            "Preview must contain at most 3 items");
    }

    return HalModelBuilder.halModelOf(order.summary())
        .embed(
            recentItems,
            LinkRelation.of(
                "https://api.example.com/rels/recent-order-items"))
        .link(self)
        .link(itemsLink)
        .build();
}
~~~

The three-item cap is an example API contract rule; choose the limit based on UI requirements and measured data. The query fetching the preview must also apply the corresponding LIMIT at the database rather than loading the entire collection and slicing in Java.

The recent-order-items relation makes clear that this is a preview. The items link leads to the full collection resource, where clients can use sorting, filtering, and pagination. If the preview is empty and the API still wants to publish an empty collection, HalModelBuilder.embed(collection, LinkRelation) lets you specify the relation explicitly.

## Do not let bidirectional relationships create embedded cycles

Domain models may contain bidirectional relationships:

~~~text
Customer
  └── orders[]
        └── customer
              └── orders[]
                    └── ...
~~~

Do not map this structure directly into embedded representations. Choose one direction for embedding a preview and use links in the reverse direction. For example:

- An Order can embed a customer preview.
- A Customer only has an orders link to its orders collection.
- An Order does not re-embed the full customer inside every item of that collection.

Embedded depth should be capped by contract, typically one or two intentional levels. If the client needs to drill deeper, it can follow links on child resources.

## Do not let JPA lazy loading dictate the response

Passing entities with lazy associations into an assembler and letting the serializer invoke getters is an easy way to trigger N+1 queries:

~~~java
// Anti-pattern: reading the customer each time may trigger a separate query.
List<EntityModel<Order>> models = orders.stream()
    .map(order -> EntityModel.of(order)
        .add(customerLink(order)))
    .toList();
~~~

If the representation needs the customer name, fetch that field via a projection or dedicated query before assembly. If a preview collection is needed, query by page IDs with bounded row counts. Avoid applying EAGER fetching globally to fix a single endpoint; that can cause other use cases to over-fetch data.

Example interface projection:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

interface OrderPreviewRow {
    UUID getId();
    String getStatus();
    BigDecimal getTotal();
    UUID getCustomerId();
    String getCustomerName();
    String getCustomerTier();
}
~~~

The repository can join customer to fetch only the preview fields:

~~~java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface OrderRepository extends JpaRepository<Order, UUID> {

@Query("""
    select o.id as id,
           o.status as status,
           o.total as total,
           c.id as customerId,
           c.displayName as customerName,
           c.tier as customerTier
    from Order o
    join o.customer c
    where o.id = :orderId
      and o.tenantId = :tenantId
    """)
Optional<OrderPreviewRow> findPreview(
    @Param("tenantId") UUID tenantId,
    @Param("orderId") UUID orderId
);
}
~~~

The query enforces the tenant condition directly in the database. The service can convert the projection into an immutable DTO and pass it to the assembler. This keeps query counts predictable and prevents the serializer from touching the persistence layer.

## Embedded collections must be bounded

Before embedding a collection, define:

1. Maximum number of embedded items.
2. Which fields are permitted to appear.
3. Whether deterministic sorting is needed for the preview to make sense.
4. Which query loads the preview without loading the rest.
5. Which relation describes the preview and which link points to the full collection.
6. How empty collections or limit overflows are handled.

If a collection can grow large, supports filtering or sorting, or needs pagination metadata, represent it as an independent resource. The parent only needs a link to that collection. Never assume an array inside _embedded carries child-resource pagination semantics on its own.

## Allowing client-requested embedding in a controlled way

Some APIs allow clients to opt into previews via a query parameter, for example:

~~~http
GET /orders/42?include=customer
Accept: application/hal+json
~~~

This can be a valid part of the contract when designed clearly. However, never let clients request arbitrary object graph paths such as include=customer.orders.items.product.supplier. That turns internal domain structure into public API surface, creates query amplification risks, and makes authorization hard to enforce.

If you support include, make sure to:

- Use an allow-list of relations such as customer and recentItems.
- Limit how many relations can be requested in a single call.
- Bound depth and item count for each preview.
- Enforce authorization independently for each embedded data type.
- Retain links to the full resources.
- Include the include parameter variations in cache keys; different query URIs represent distinct representations.
- Reject or ignore unsupported relations according to a consistent, documented rule.

Example allow-list validation:

~~~java
import java.util.Set;

private static final Set<String> ALLOWED_INCLUDES =
    Set.of("customer", "recentItems");

Set<String> validateIncludes(Set<String> requested) {
    if (!ALLOWED_INCLUDES.containsAll(requested)) {
        throw new InvalidIncludeException();
    }

    return requested;
}
~~~

Do not expose Java field names or JPA association names as public include values. API relations are part of the hypermedia contract and should be named according to semantics clients understand.

## Embedding and access control

If a caller is permitted to read an order but not the customer profile, do not embed a customer preview containing private information. You can:

- Embed only public fields, such as a display name approved for sharing.
- Omit the preview and publish only the link if the caller has permission to access the target resource.
- Omit the link as well if the caller is not allowed to discover that resource, per API policy.

Never rely on the client not seeing a link to protect an endpoint. When clients craft URIs or retain old links, the target resource's controller/service must still verify permissions.

For collections, access control must be applied before querying and paginating. Never load all rows and filter out unauthorized embedded items at the serializer layer; doing so can leak counts, metadata, or data through logs.

## How embedding affects caching and consistency

When an order response embeds a customer preview, the order response depends on both order data and part of the customer data. If the customer changes their name, a cached order representation can become stale even though the order itself did not change.

This raises several questions:

- Does the order's cache validator change when the customer preview changes?
- Does a customer update need to invalidate order collections containing previews?
- Does the response TTL match the update frequency of both resources?
- Is embedded data loaded in the same consistent snapshot or at different times?

When related data changes independently and requires separate freshness, linking to the child resource keeps caches and lifecycles cleanly separated. If you still embed, the ETag must reflect the entire representation, including embedded data and links. Do not use only the parent entity's version as a validator if it does not change when a child preview changes.

## Embedding and API evolution

When clients rely on deeply nested fields, schema changes on a child resource can impact every endpoint embedding it. For example, CustomerProfile might be used inside order, invoice, shipment, and support case responses. Expanding the profile can bloat all four responses at once.

Extracting previews into small DTOs keeps parent contracts stable:

~~~java
record CustomerPreview(
    String displayName,
    String tier
) {}
~~~

The preview DTO contains only fields published for that context. The /customers/{id} resource can continue evolving independently without forcing every parent response to change.

If multiple parents need different fields, do not share one massive Customer model across all of them. Define projections or previews per use case and assign clear relation semantics.

## Testing bounded embedding

MockMvc can assert that the preview is embedded while the link to the full resource remains present:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders/{id}", ORDER_ID)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.customer.displayName").exists())
    .andExpect(jsonPath("$._links.customer.href").exists())
    .andExpect(jsonPath("$._links.items.href").exists());
~~~

Exact JSONPath expressions depend on the configured relation names. The example assumes the customer preview is serialized under _embedded.customer.

Verify that a collection preview does not exceed its bound:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders/{id}", ORDER_ID)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._embedded['https://api.example.com/rels/recent-order-items'].length()")
        .value(org.hamcrest.Matchers.lessThanOrEqualTo(3)));
~~~

If the relation URI is shortened via a CURIE, the JSONPath must match the serialized relation name. Tests should also assert that the items link points to the full collection rather than a preview URI.

## Testing query counts and payloads

Do not inspect only JSON structure. Measure query counts when returning collections with embedded previews. Increasing page size from 10 to 30 should not trigger an additional query per item.

With Hibernate Statistics, you can reset counters after fixture setup and then execute the HTTP request or call the read service. Assert that the query count stays within the expected threshold, while verifying the response contains no relations outside the allow-list.

Monitor response size:

~~~java
MvcResult result = mockMvc.perform(get("/orders")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

int responseBytes = result.getResponse().getContentAsByteArray().length;
assertThat(responseBytes).isLessThan(MAX_ORDER_PAGE_BYTES);
~~~

MAX_ORDER_PAGE_BYTES should be chosen from realistic requirements and measured baselines. Do not pick an arbitrary threshold and strip necessary data just to make a test pass.

Additional tests should verify:

- Embedded previews omit sensitive fields.
- Preview relations and full resource links have clear, distinct names.
- Collection previews enforce limits directly in the query.
- Responses contain no embedded cycles or unexpected object graphs.
- include accepts only allow-listed values.
- Access control on embedded resources is enforced properly.
- ETags change when embedded data changes if the API uses conditional caching.

## When should embedding be kept?

Embedding is a good choice when clients almost always need a small subset of data right alongside the parent, item counts are bounded, and access permissions align. Examples include:

- Creator display name on a task card.
- Avatar thumbnail in a user list.
- The first few line items in an order preview.
- Shipping address summary needed to confirm an order.

Even in these cases, keep preview representations small and provide links to standalone resources when clients need deeper details.

## Common mistakes

- **Embedding every domain relationship:** responses expose persistence structure rather than an API contract.
- **Embedding unbounded collections:** payloads grow continuously with data and time.
- **Using JPA entities as representations:** lazy loading and reference cycles become hard to control.
- **Repeating large resources inside every item:** inflates payloads and duplicates data.
- **Embedding rarely used data:** clients download and parse unnecessary content.
- **Skipping authorization checks on embedded data:** can leak data from related resources.
- **Omitting links to full resources:** clients become stuck with incomplete previews.
- **Using the same relation for a preview and the complete collection:** clients cannot tell whether embedded content is complete.
- **Allowing arbitrary include paths:** query graphs and request costs become unbounded.
- **Using global eager fetching:** fixes one endpoint while causing other use cases to over-fetch.
- **Ignoring cache dependencies:** updates to child resources leave stale previews cached too long.
- **Testing only HTTP 200:** fails to catch payload bloat, N+1 queries, or leaked embedded data.

## Checklist for controlling embedding

| Question | Decision needed |
| --- | --- |
| Does the client truly need this data immediately? | Embed only what serves the current task |
| Are size and cardinality bounded? | Set max items, max depth, and allowed fields |
| Does the child resource have its own lifecycle? | Keep a link to the standalone resource |
| Does it need separate pagination/filtering/sorting? | Expose a collection link instead of embedding everything |
| Does the data share the same permission scope? | Enforce authorization for both previews and target endpoints |
| Could queries trigger N+1? | Use projections, joins, or batch queries |
| Does the relation accurately describe a preview? | Use clear preview relations and full resource links |
| Does caching reflect changes to embedded data? | Validators and invalidation cover the whole representation |
| Can clients choose what to embed? | Enforce allow-lists, depth, and size limits |
| Have payloads and query counts been measured? | Maintain regression tests and realistic baselines |

Uncontrolled embedding turns a REST API into a massive object graph that is hard to cache, hard to secure, and hard to evolve. In Spring HATEOAS, use HalModelBuilder to embed intentional previews, retain links to full resources, and bound collections by clear cardinality rules. Load data via DTO projections or batch queries before assembly; apply authorization to every piece of data; and measure query counts, payloads, and caching behavior. Hypermedia delivers value when clients receive enough information to navigate while each representation keeps its size and responsibilities under control.

## References

- [Spring HATEOAS – Reference Documentation, HAL representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring HATEOAS – HalModelBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalModelBuilder.html)
- [Spring HATEOAS – Relation annotation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html)
- [Spring Data JPA – Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
