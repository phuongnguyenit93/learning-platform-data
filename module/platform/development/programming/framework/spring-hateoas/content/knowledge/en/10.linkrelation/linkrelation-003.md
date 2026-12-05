# Standard Relations

## Objectives

After this lesson, you will be able to explain the role of link relations in hypermedia, identify commonly used standard relations, distinguish standard relations from extension relations, create links using `IanaLinkRelations` and `LinkRelation` in Spring HATEOAS, and test relations as part of the API contract.

## 1. What is a Link Relation?

A link in hypermedia REST typically has two core pieces of information:

- **Relation (rel):** describes the relationship or meaning of the link with respect to the current resource.
- **href:** a URI reference indicating the target that the client can access.

HAL example:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "collection": {
      "href": "/orders"
    },
    "payment": {
      "href": "/orders/42/payment"
    }
  }
}
```

In this example, `self`, `collection`, and `payment` are relations; the `href` values are the link targets. The relation answers "what does this link mean?", while `href` answers "where does it go?".

A relation is not a Java method name, an HTTP method, or a mandatory part of a URL. The `payment` relation may point to a payment resource, but that name alone does not tell the client whether to use GET or POST. If the client needs to know how to send data or which HTTP methods are supported, the API must provide affordances or hypermedia format metadata.

## 2. Why Use Standard Relations?

Standard relations are registered in the IANA Link Relation Type Registry and have publicly documented semantics. When server and client share an understanding of a standard relation, they can collaborate without having to redefine the meaning of that link.

For example:

- `self` identifies the URI of the current resource itself.
- `next` and `prev` navigate between adjacent parts or pages.
- `first` and `last` point to the beginning and end of a navigable collection.
- `collection` links to the collection containing the resource.
- `item` links to an item within a collection.
- `up` leads to a parent resource in a hierarchy.
- `related` indicates a related resource.
- `describedby` leads to documentation describing the resource or link.
- `alternate` provides an alternative representation or access method.
- `profile` indicates a profile describing the resource's semantics.
- `search` indicates a resource or form supporting search.

These are common examples, not the entire registry. When choosing a standard relation for a specific scenario, check its definition in the IANA registry rather than picking a name just because it sounds right.

## 3. Common Relations in APIs

| Relation | Intended Semantics | Target Example |
|---|---|---|
| `self` | The current resource itself | `/orders/42` |
| `collection` | Collection containing the resource | `/orders` |
| `item` | An item of a collection | `/orders/42` |
| `first` | First part of a paginated collection | `/orders?page=0` |
| `prev` | Previous page | `/orders?page=1` |
| `next` | Next page | `/orders?page=3` |
| `last` | Last page | `/orders?page=5` |
| `up` | Parent resource | `/customers/7` |
| `related` | Related resource | `/customers/7` |
| `describedby` | Descriptive documentation | `/docs/order-schema` |
| `search` | Search entry point | `/orders{?status}` |
| `alternate` | Alternative representation | `/orders/42.pdf` |

Some relations only make sense in certain contexts. For example, `next` is only useful when there is a sequence of results or pages to navigate; it should not be advertised on the last page. `collection` and `item` help clients understand the relationship between a collection and its items, though they do not replace content or pagination metadata.

## 4. Using IanaLinkRelations in Spring HATEOAS

Spring HATEOAS provides the `IanaLinkRelations` class containing constants for standard relations. Using these constants helps avoid typos in relation names and clarifies intent in code.

Example:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42")
        .withRel(IanaLinkRelations.SELF);

Link next = Link.of("/orders?page=1")
        .withRel(IanaLinkRelations.NEXT);

Link previous = Link.of("/orders?page=0")
        .withRel(IanaLinkRelations.PREV);
```

You can combine this with the link builder so the `href` is derived from controller mappings:

```java
Link self = linkTo(methodOn(OrderController.class)
        .getOrder(orderId))
        .withRel(IanaLinkRelations.SELF);

Link collection = linkTo(methodOn(OrderController.class)
        .getOrders())
        .withRel(IanaLinkRelations.COLLECTION);
```

If using helper methods, `withSelfRel()` is a concise way to create the `self` relation. For other standard relations, pass the corresponding constant to `withRel(...)`.

Imports for the link builder example:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

Use `IanaLinkRelations` when the relation exists in the registry. If a relation is not in the registry and carries domain-specific semantics, define an extension relation deliberately.

## 5. Standard Relations in Assemblers and Controllers

Suppose an order API has an endpoint to read a single order and an endpoint to list orders. An assembler can add standard relations for client navigation:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        Link self = linkTo(methodOn(OrderController.class)
                .getOrder(order.getId()))
                .withSelfRel();

        Link collection = linkTo(methodOn(OrderController.class)
                .getOrders())
                .withRel(IanaLinkRelations.COLLECTION);

        return EntityModel.of(order, self, collection);
    }
}
```

For paginated collections, `first`, `prev`, `next`, and `last` relations are typically generated from page metadata. In Spring Data MVC, `PagedResourcesAssembler` can generate pagination links and metadata for a `PagedModel`, avoiding manual URL and relation calculations in each controller.

Clients can follow `collection` to return to the list or follow `self` to revisit the current resource. When the current page is neither the first nor the last page, the response can advertise `prev` or `next` accordingly.

## 6. Standard Relations vs. Extension Relations

Not every business concept has a standard relation. For example, an order API might need relations such as:

- `payment`: payment information or resource for the order.
- `invoice`: invoice of the order.
- `shipment`: shipping information.
- `cancel`: entry point for the cancel action.

If no suitable standard relation exists, the application can define an extension relation. In Spring HATEOAS, use `LinkRelation.of(...)` to create a custom relation:

```java
import org.springframework.hateoas.LinkRelation;

Link payment = linkTo(methodOn(PaymentController.class)
        .getPayment(order.getId()))
        .withRel(LinkRelation.of("payment"));

Link invoice = linkTo(methodOn(InvoiceController.class)
        .getInvoice(order.getId()))
        .withRel(LinkRelation.of("invoice"));
```

Extension relation names should:

1. Have clear business semantics.
2. Be used consistently across the entire API.
3. Not overlap with the semantics of registered standard relations.
4. Be documented in the contract so clients know how to interpret them.

According to Web Linking rules, extension relations can use an absolute URI for unique identification. With HAL, URI-based extension relations can be published concisely through CURIEs (Compact URIs). If an API uses CURIEs, it must provide a `curies` link so clients can expand the relation name back to its identifying URI. Spring HATEOAS also lets applications use short relation names via `LinkRelation.of(...)`; treat those as your application contract's private vocabulary and document them for clients. If you need interoperable extension identifiers conforming to Web Linking/HAL standards, prefer URI relations and CURIEs.

Do not create a new relation merely to rephrase a standard relation. For example, use `self` for the resource itself rather than inventing `currentOrder`; use `next` for the next page rather than `nextPageLink`.

## 7. A Relation Can Appear Multiple Times

A resource can have multiple links with the same relation. For example, a document might have multiple alternate versions, or a collection might have multiple `item` links. When serialized to HAL, a relation can be represented as a single link object or an array of link objects depending on multiplicity.

Example:

```json
{
  "_links": {
    "item": [
      {
        "href": "/orders/42"
      },
      {
        "href": "/orders/43"
      }
    ]
  }
}
```

Clients should handle both the single-link case and the multi-link case if the API contract permits multiple targets. Do not assume every relation always corresponds to a single `href` string.

In Spring HATEOAS, you can add multiple links with the same relation to a representation. Inspect the serialized JSON to ensure clients can consume the structure emitted by the server.

## 8. Testing Relations in Responses

Tests should focus on the relations clients rely on and their navigation semantics. Example with MockMvc and HAL:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.collection.href").exists());
```

For paginated responses, test navigation links based on page position:

```java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.first.href").exists())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.prev").doesNotExist());
```

You should also test the last page to confirm `next` is not advertised, and a middle page to confirm both `prev` and `next` appear when previous and next pages exist.

For extension relations, test the relation name and target `href`:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.payment.href").exists())
    .andExpect(jsonPath("$._links.invoice.href").exists());
```

When testing contracts, prefer verifying meaningful relations and reachable targets rather than hardcoding every implementation detail. A relation can stay unchanged even if the target path changes, as long as the server updates the `href` properly and preserves the committed semantics.

## 9. Common Mistakes When Choosing Relations

**Using a relation name as an HTTP method.** Relations describe link meaning; they do not decide whether a request uses GET, POST, or DELETE. Use affordances when describing interactions.

**Creating a custom relation when a standard one exists.** This forces clients to learn unnecessary vocabulary. Check the registry before inventing a new name.

**Renaming relations arbitrarily.** Clients may depend on relation names to locate capabilities. Treat renaming a relation as an API contract change requiring a compatibility strategy.

**Using vague relations.** Names like `link1` or `other` do not help clients understand meaning. Pick names based on domain relationships or registered semantics.

**Assuming a relation always has a single href.** A relation can contain multiple links; clients should handle the structure defined by the media type properly.

## 10. Design Principles

- **Prefer standard relations:** use IANA relations when the semantics match.
- **Use extension relations deliberately:** choose stable names and document their semantics.
- **Separate relation from href:** relation states the meaning; href states the target.
- **Do not infer HTTP methods from relations:** use affordances or interaction contracts when needed.
- **Preserve semantics across versions:** changing URLs can remain compatible if the relation stays the same and the new href is valid.
- **Test key relations:** ensure links are advertised accurately according to resource state and navigation position.

You can browse the list of standard relations at <https://www.iana.org/assignments/link-relations/link-relations.xhtml> and the Web Linking specification in RFC 8288. When choosing a relation, check its official definition to apply the proper semantics in your API.

## Conclusion

Link relations form the vocabulary describing relationships between resources and link targets. Spring HATEOAS provides `IanaLinkRelations` for standard relations and `LinkRelation.of(...)` for extension relations. Choosing relations by semantics, keeping names stable, decoupling them from `href`, and testing the relations clients depend on will keep your hypermedia contract clear and evolvable.
