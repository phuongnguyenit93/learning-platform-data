# Avoiding relation misuse in Spring HATEOAS

In hypermedia, a link is not just a URI. The relation (`rel`) tells the client the relationship between the resource being represented and the resource at the link target. If a relation is misused, the URI may still be reachable, yet the client misinterprets the link's meaning, picks the wrong navigation step, or cannot reuse API discovery logic.

Spring HATEOAS provides `IanaLinkRelations` for common registered relations and `LinkRelation` to represent relations in models. When designing an API, choose relations based on the semantics of the relationship, not based on method names, Java fields, or HTTP methods. For domain-specific relationships, use a stable extension relation and document it clearly.

## 1. Relations describe relationships, not the URI itself

A link typically has two core components:

- `href`: the URI the client can access.
- `rel`: the meaning of the relationship between the context resource and the target resource.

Example order representation:

```json
{
  "id": "o-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/o-42"
    },
    "customer": {
      "href": "/customers/c-7"
    },
    "items": {
      "href": "/orders/o-42/items"
    }
  }
}
```

`self` states that the link points to the order itself being represented. `customer` states that the link target is the customer associated with the order. `items` states that the link target is the collection of order line items. A relation is neither a route name nor a duplicate of the URI.

Clients should rely on relations to understand link types and use `href` to navigate. If a client has to guess a link's meaning from URL paths or internal class names, the hypermedia contract has become too tightly coupled to the server's implementation.

## 2. Prefer registered standard relations when semantics fit

IANA maintains the Web Linking Relation Type Registry. Registered relations have public definitions so multiple APIs and clients can interpret them with the same meaning. Spring HATEOAS provides `IanaLinkRelations` to avoid typing standard relation names by hand.

Some commonly used relations:

| Relation | Typical usage meaning |
| --- | --- |
| `self` | URI of the resource currently being represented. |
| `next` | Next element or page in an ordered sequence. |
| `prev` | Previous element or page in an ordered sequence. |
| `first` | First element or page of the sequence. |
| `last` | Last element or page of the sequence. |
| `collection` | Collection of which the current resource is a member. |
| `item` | A member resource of the current collection. |
| `up` | Parent resource in a hierarchy. |
| `related` | A related resource when no more specific relationship applies. |
| `alternate` | An alternative for the current resource. |
| `canonical` | URI considered the canonical or preferred version of the resource. |
| `search` | Resource providing related search functionality. |
| `help` | Guide or help resource for the current context. |
| `license` | License information applicable to the current context. |

Do not choose a relation merely because its name sounds fitting. Read the registry definition and identify both the context resource and the target resource of your link. If the semantics do not match, choose another relation or define an extension relation.

When using registered relations, keep the standard spelling from the registry, usually lowercase such as `self`, `next`, and `collection`. Using `IanaLinkRelations` constants prevents typos and inconsistent spelling across the codebase.

## 3. Misusing self for related resources

A common mistake is attaching the `self` relation to every link created in a representation. `self` should only point to the resource currently being represented.

Incorrect example:

```java
return EntityModel.of(orderView,
        linkTo(methodOn(OrderController.class).one(orderId)).withSelfRel(),
        linkTo(methodOn(CustomerController.class).one(customerId)).withSelfRel());
```

An order representation cannot have two `self` URIs carrying two different meanings. The link to the customer must use the `customer` relation or a corresponding extension relation.

Correct example:

```java
return EntityModel.of(orderView,
        linkTo(methodOn(OrderController.class).one(orderId)).withSelfRel(),
        linkTo(methodOn(CustomerController.class).one(customerId))
                .withRel("customer"));
```

If a resource has multiple URI aliases, identify one canonical `self` URI. Alternative URIs can be advertised with an appropriate relation such as `alternate`, or handled via redirects according to the API's compatibility policy.

## 4. Do not use related when a specific relationship exists

`related` means the target resource relates to the context in an unspecified way. It is a valid relation, yet too generic if the client needs to know the type of relationship.

For example, in an order representation:

- `customer` clearly expresses the customer who owns the order.
- `items` clearly expresses the line-item collection.
- `shipping-address` clearly expresses the shipping address.

If all of them are given the `related` relation, the client must inspect the URI or fetch the target resource to tell which link is the customer and which is the line items. That diminishes the value of hypermedia.

Use `related` when the relationship genuinely has no more specific role or when the API intentionally advertises a generic related link. If the relationship has a clear, stable business name, use a specific relation.

## 5. Do not confuse collection with item

The `collection` and `item` relations describe two opposite directions:

- From an item, `collection` leads to the collection of which the item is a member.
- From a collection, `item` leads to a member resource.

For example, an order representation can advertise a `collection` link to `/orders`; the `/orders` collection representation can include embedded items and `item` links if the contract requires separate links.

```mermaid
flowchart LR
    O[Order o-42] -->|collection| C[Orders collection]
    C -->|item| O
```

Do not use `collection` to name a link from a collection to an item, and do not use `item` to point from an item back to the collection. If the API only needs a `self` link for each item inside `_embedded`, the item's `self` relation is usually sufficient; there is no need to add `item` mechanically.

## 6. Do not use next and prev for ordinary relationships

`next`, `prev`, `first`, and `last` describe positions in an ordered sequence. They are commonly used for pagination or resources organized as a series.

Do not use `next` merely because one resource was created chronologically after the current resource when there is no sequence the client is traversing. Similarly, do not use `prev` to refer to a parent resource or a preceding related resource in a business sense.

For pagination, the `next` link should point to the next page within the same query, preserving necessary filters, sorting, and page size. The `prev` link points to the previous page. `first` and `last` point to the two ends of the page sequence if supported by the API.

If the relationship is parent-child, use a structural relation such as `up`, or a specific business relation. If it is an unordered related resource, use a relation such as `customer`, `related`, or an appropriate extension relation.

## 7. Do not use relations to encode HTTP methods

A relation describes a relationship between resources, not an HTTP method name. Names like `GET`, `POST`, `PUT`, `PATCH`, or `DELETE` cannot replace a semantic relation.

For example, a link to an order creation endpoint should not have the `POST` relation simply because the endpoint accepts POST. The relation still needs to describe the meaning of the link to the target; if the client needs to know the HTTP method and input payload, advertise an affordance.

Spring HATEOAS lets you attach affordances to links:

```java
Link orders = linkTo(methodOn(OrderController.class).all())
        .withSelfRel()
        .andAffordance(afford(
                methodOn(OrderController.class).create(null)
        ));
```

An affordance references a controller method to describe the operation, including the HTTP method and derivable input/output metadata. HAL-FORMS can serialize that information into templates. Link relations and affordances address two different parts of the contract.

## 8. Do not mechanically use method names or field names as relations

Names such as `getCustomerById`, `order_customer_fk`, `customerEntity`, or `findItems` reflect implementation details. They are poor relations for clients.

Prefer short, stable names that express the target's role:

| Name to avoid | Clearer relation |
| --- | --- |
| `getCustomerById` | `customer` |
| `orderItemsList` | `items` |
| `customerEntity` | `customer` |
| `order_customer_fk` | `customer` |
| `findRelatedProducts` | `related-products` or a defined relation URI |

A relation does not need to match a Java property name. An API can use `buyer` instead of `customer` if that is the accurate, stable business term. Document the meaning clearly in the contract and keep relations stable when renaming classes, fields, or database tables.

## 9. Do not invent a short relation and treat it as an IANA relation

Standard relations have names registered in the IANA registry. If you use a name such as `customer`, `items`, or `cancel` that is not in the registry, it is an API extension relation, not an IANA relation just because it appears in `_links`.

According to Web Linking, extension relations should be identified by absolute URIs to avoid naming collisions across systems. Example:

```java
LinkRelation customerRel = LinkRelation.of(
        "https://api.example.com/rels/customer");

Link customer = linkTo(methodOn(CustomerController.class)
        .one(customerId)).withRel(customerRel);
```

For internal APIs, some systems use short relations by internal convention for simplicity. If you choose that approach, treat them as the API's private vocabulary, document them clearly, and do not claim they are IANA relations. For public APIs or broad interoperability, absolute relation URIs prevent collisions and allow clients to look up definitions.

HAL supports CURIEs to shorten long relation URIs. The server can advertise a prefix and URI template for relation documentation; clients can expand the CURIE to resolve the full relation. Only use CURIEs when server and clients follow HAL conventions and the configuration is tested.

## 10. Do not confuse rel with title, name, type, or profile

A HAL link object can contain several attributes besides `href` and the relation. Each attribute has its own role:

| Attribute | Role |
| --- | --- |
| `rel` | Meaning of the relationship between context and target. |
| `href` | Target URI of the link. |
| `title` | Descriptive label for human readers or UI display. |
| `name` | Additional identifier for the link in certain cases. |
| `type` | Hint for the media type of the target resource. |
| `hreflang` | Language of the target resource when meaningful. |
| `profile` | URI describing additional semantics of the target resource. |
| `deprecation` | URI with information about the link relation or link being deprecated. |

Do not use `title` in place of the relation, because titles can vary by language or presentation. Do not use `type` to say a link is a customer or order; `type` describes media types. Do not use `name` instead of the relation when clients need to determine the relationship's meaning.

## 11. Watch cardinality: a relation can have multiple links

Not every relation has only a single link. For example, a resource may have multiple `alternate` links to different variants or formats. HAL can represent multiple links with the same relation as an array.

However, some relations typically have a single primary link in a representation, such as `self`. If the same item receives two `self` links pointing to different URIs, the client may not know which URI is the canonical address.

When designing cardinality:

- Identify which relations are single-valued in the contract, such as `self`.
- Identify which relations may repeat, such as multiple `alternate` links.
- Avoid adding the same link multiple times across assemblers, controllers, and processors.
- Test link counts when a relation has cardinality rules.
- If one relation has multiple distinct targets, decide whether clients distinguish them via `name`, `title`, dedicated relation URIs, or other link attributes.

Do not assume every repeated relation is wrong; base the decision on semantics and the contract. However, duplicates caused by multiple layers adding the same link are usually a design or implementation bug.

## 12. Use IanaLinkRelations instead of hard-coded strings

Spring HATEOAS provides `IanaLinkRelations` constants for common IANA relations. Use them to avoid typos and make it clear that the code uses a standard relation.

Example:

```java
import org.springframework.hateoas.IanaLinkRelations;

model.add(linkTo(methodOn(OrderController.class).one(orderId))
        .withRel(IanaLinkRelations.SELF));

model.add(linkTo(methodOn(OrderController.class).all())
        .withRel(IanaLinkRelations.COLLECTION));
```

For `self` links, `withSelfRel()` is usually shorter and easier to read:

```java
model.add(linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel());
```

For custom relations, use `LinkRelation.of(...)` to make the relation type explicit:

```java
LinkRelation customerRel = LinkRelation.of(
        "https://api.example.com/rels/customer");
model.add(linkTo(methodOn(CustomerController.class).one(customerId))
        .withRel(customerRel));
```

There is no need to redeclare your own constants for IANA relations if Spring HATEOAS already provides them. If you create constants for your project's extension relations, centralize them in one place and document their semantics.

## 13. Testing semantically accurate relations

Tests should verify both the relation and the URI. Simply checking that a link exists is insufficient if the link might point to the wrong resource.

Assembler unit test:

```java
@Test
void exposesSelfAndCustomerWithCorrectRelations() {
    EntityModel<OrderView> model = assembler.toModel(order);

    assertThat(model.getRequiredLink(IanaLinkRelations.SELF).getHref())
            .endsWith("/orders/" + order.getId());

    assertThat(model.getRequiredLink("customer").getHref())
            .endsWith("/customers/" + order.getCustomer().getId());
}
```

This example uses the short `customer` relation for an internal API. If the API uses an extension URI, query using that `LinkRelation` in the test.

Testing the HAL response:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/orders/" + orderId)))
    .andExpect(jsonPath("$._links.customer.href")
            .value(endsWith("/customers/" + customerId)));
```

Add tests for these cases:

- `self` appears only once and points to the current resource.
- Links to related resources do not use `self`.
- `next` and `prev` appear only when the collection has the corresponding page.
- `collection` and `item` are used in the right direction.
- Custom relations are preserved through serialization.
- Repeated relations serialize according to the cardinality allowed by the contract.
- Clients can navigate by `href` and understand the target based on `rel`.

## 14. Reviewing relations as the API evolves

Relations are part of the public contract. Changing a route does not necessarily require changing a relation; changing a relation can break clients trying to find the link even when the URI still works.

For example, the server changes a mapping from `/customers/{id}` to `/people/{id}`. If the `customer` relation stays unchanged and the new target URI is generated from the controller mapping, clients can still find the link under the same relation.

Conversely, changing `customer` to `client` without maintaining compatibility can break clients looking for `customer`. Before changing a relation:

1. Identify which clients consume the old relation.
2. Evaluate whether the semantics truly changed or only the naming was suboptimal.
3. If a transition is required, advertise the new relation during a compatibility period when appropriate.
4. Update relation documentation and contract tests.
5. Remove the old relation according to the agreed versioning/deprecation policy.

Do not change a relation just to reflect an internally refactored class or field name.

## 15. Common mistakes

**Using `self` for links to other resources.** `self` only points to the context resource. Use a relation reflecting the target resource.

**Using `related` for every association.** Choose specific relations such as `customer`, `items`, or `shipping-address` when the semantics are clear.

**Swapping `collection` and `item`.** `collection` goes from an item to its containing collection; `item` goes from a collection to a member.

**Using `next` for unordered relationships.** `next`/`prev` describe position in a sequence, not parent-child or general related links.

**Using HTTP methods as rel.** A relation is not `GET` or `POST`; use affordances to describe operations and input/output metadata.

**Using method names or database names as rel.** Relations must be a stable vocabulary designed for clients.

**Treating short custom rels as IANA relations.** Relations not in the registry are extension relations; for public interoperability, prefer absolute URIs.

**Confusing rel with title or type.** Each link attribute has its own semantics; do not use display labels in place of a relation.

**Assuming a rel always has one link or can always repeat.** Determine cardinality from semantics and test it.

## 16. Practice exercise and completion criteria

Review the relations in an order API:

1. List the links of `Order`, `Customer`, `OrderItem`, and the `Orders` collection.
2. Mark which relations belong to the IANA registry and which are API extensions.
3. Replace hard-coded IANA strings with the corresponding `IanaLinkRelations` constants.
4. Ensure every representation has a `self` link pointing to itself.
5. Use specific relations for customer, line items, and shipping address.
6. Verify the direction of `collection` and `item`.
7. Verify that `next` and `prev` only describe navigation within a paginated sequence.
8. Move POST/PATCH operation descriptions to affordances when clients need method and input metadata.
9. Identify extension relations with absolute URIs and consider CURIEs for HAL.
10. Write unit tests and MockMvc tests confirming rel, href, cardinality, and compatibility when mappings change.

You know how to avoid relation misuse when you can accurately identify a link's context and target, select IANA relations by definition, create extension relations with clear identifiers, distinguish relations from affordances and display metadata, and test both semantics and URIs. Properly used relations allow clients to discover an API reliably even as the server changes its internal implementation structure.

## Official references

- [IANA Link Relations Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [Spring HATEOAS Reference Documentation – Links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links)
- [Spring HATEOAS API – IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS API – LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
