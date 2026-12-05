# Comparing Relations

In Spring HATEOAS, a link relation indicates which relationship a link describes between the current resource and the target resource. The same target URI can be given different relations depending on semantics; conversely, the same relation can point to different URIs across responses or deployment environments.

When designing a hypermedia REST API, choosing relations directly impacts discoverability and client coupling to the server. Spring HATEOAS provides `LinkRelation` to represent relations, `IanaLinkRelations` for registered standard relations, and custom relation mechanisms for domain-specific semantics.

This lesson compares standard relations with custom relations, distinguishes relations with similar meanings, explains how Spring HATEOAS represents and compares `LinkRelation` instances, and guides you in choosing stable relations for your API contract.

## 1. What Does a Relation Describe?

A `Link` typically has `href` and `rel`:

- `href` specifies the target URI.
- `rel` describes the meaning of the relationship between the current resource and that target.

For example, an order might publish:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    },
    "collection": {
      "href": "/orders"
    },
    "customer": {
      "href": "/customers/CUS-7"
    },
    "cancel": {
      "href": "/orders/ORD-42/cancellation"
    }
  }
}
~~~

The relations serve different roles:

- `self` identifies the order resource currently being represented.
- `collection` leads to the collection to which the order belongs.
- `customer` leads to the related customer resource.
- `cancel` publishes a business path for the cancellation operation.

A relation is not a URL, controller name, method name, or database table name. Clients should look up links by relation and then use the `href` published by the server. If the server changes the order's path, the `self` relation retains its meaning and clients do not need to construct URIs from the order ID.

## 2. Two Relation Groups: IANA Standard and Custom

Relations can be divided into two broad groups based on where they are defined.

| Criterion | IANA Standard Relation | Custom Relation |
|---|---|---|
| Definition source | Registered in IANA Link Relation Types | Defined by the API or business domain |
| Semantics | Shared meaning published in the registry | Meaning defined by the API's contract |
| Reusability | High across different APIs | Depends on clients understanding the custom contract |
| Examples | self, collection, item, next, describedby, profile | customer, cancel, invoice, shipment |
| Usage in Spring HATEOAS | Constants in IanaLinkRelations | LinkRelation.of("...") |
| When to choose | When a standard relation accurately expresses the intent | When no standard relation fits or clearer domain terminology is needed |

Standard relations allow generic clients to understand common relationships without API-specific knowledge. For instance, `next` means navigating to the next part in a sequence; `self` identifies the current resource.

Custom relations fit concepts like `customer`, `invoice`, or `cancel`. These relations can be very clear to clients of the system, but must be documented so clients know what they mean.

Do not use a standard relation merely because its name sounds close to your need. The semantics must match the relation's definition. If no standard relation has the exact right meaning, a well-defined custom relation is clearer and safer.

## 3. Using IanaLinkRelations for Standard Relations

Spring HATEOAS provides the `IanaLinkRelations` class containing `LinkRelation` constants for the IANA registry. Example:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of(
    "/orders/ORD-42",
    IanaLinkRelations.SELF
);

Link collection = Link.of(
    "/orders",
    IanaLinkRelations.COLLECTION
);

Link next = Link.of(
    "/orders?page=2",
    IanaLinkRelations.NEXT
);
~~~

Some common relations:

| Spring HATEOAS Constant | Relation Value | Meaning |
|---|---|---|
| SELF | self | Identifies the current resource |
| COLLECTION | collection | Collection containing or representing the current context |
| ITEM | item | The target resource is an item of the collection |
| NEXT | next | Next resource in a sequence |
| PREV | prev | Previous resource in a sequence |
| FIRST | first | First resource in a sequence |
| LAST | last | Last resource in a sequence |
| SEARCH | search | Resource that can be used for searching |
| PROFILE | profile | Profile describing the semantics of the representation |
| DESCRIBED_BY | describedby | Resource providing descriptive information about the link's context |

Using constants prevents typos in relation names and makes it clear that it is a standard relation. `IanaLinkRelations` is a class holding constants, not an enum that applications have to redefine.

If you only have a relation string from an external source, Spring HATEOAS also provides `IanaLinkRelations.isIanaRel(...)` to check whether the relation belongs to the IANA registry, and `IanaLinkRelations.parse(...)` to convert a string into the corresponding standard `LinkRelation`. Parsing relations against the IANA registry follows the case-insensitive rules of RFC 8288.

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;

String suppliedRel = "NEXT";

boolean standard = IanaLinkRelations.isIanaRel(suppliedRel);

LinkRelation parsed = IanaLinkRelations.parse(suppliedRel);
~~~

In application code, prefer `IanaLinkRelations` constants when the relation is known at compile time. `isIanaRel` and `parse` are more useful when handling relations coming from configuration or external data.

## 4. Using LinkRelation for Custom Relations

When you need a domain-specific relation, create it using `LinkRelation.of(...)`:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link customer = Link.of(
    "/customers/CUS-7",
    LinkRelation.of("customer")
);

Link cancel = Link.of(
    "/orders/ORD-42/cancellation",
    LinkRelation.of("cancel")
);
~~~

`LinkRelation` is the abstraction representing a relation value. It can represent either a standard relation or a custom relation; `IanaLinkRelations` provides common standard values, while `LinkRelation.of(...)` creates a relation from a string.

You should define custom relations in a shared location instead of scattering strings across controllers:

~~~java
import org.springframework.hateoas.LinkRelation;

public final class ApiRelations {

    private ApiRelations() {
    }

    public static final LinkRelation CUSTOMER =
        LinkRelation.of("customer");

    public static final LinkRelation CANCEL =
        LinkRelation.of("cancel");

    public static final LinkRelation INVOICE =
        LinkRelation.of("invoice");
}
~~~

Usage:

~~~java
model.add(customerLink.withRel(ApiRelations.CUSTOMER));
model.add(cancelLink.withRel(ApiRelations.CANCEL));
~~~

Centralizing relations reduces spelling mistakes and gives a single place to review the contract. Relation names should be stable, follow a consistent naming convention, and have documented semantics.

If a relation needs to be globally identifiable or used independently across multiple organizations, you can use URI relations following Web Linking rules. In HAL, CURIEs can shorten long URI relations into a compact relation form. URI relations are useful when an API needs to prevent name collisions across domains or organizations.

## 5. Comparing Relations with Similar Meanings

Some relations have similar names or roles but carry different semantics. Choosing the right relation helps clients understand the API structure accurately.

### 5.1. self and related

- `self` points to the exact resource currently being represented.
- `related` indicates a resource related to the current resource, without carrying self-identification semantics.

For example, an order response should have `self` pointing to `/orders/ORD-42`. The link to the customer can use the domain relation `customer`, or `related` if the API only wants to express a general relationship.

Do not use `related` when the API can publish a specific relation such as `customer`, `invoice`, or `shipment`. Specific relations help clients understand the target resource without having to infer it from the URL.

### 5.2. collection and item

- `collection` describes a link to a collection resource related to the current context.
- `item` describes a link to a resource that is a member of a collection.

Example collection response:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders"
    }
  },
  "_embedded": {
    "orders": [
      {
        "id": "ORD-42",
        "_links": {
          "self": {
            "href": "/orders/ORD-42"
          }
        }
      }
    ]
  }
}
~~~

In HAL, the `orders` relation name in `_embedded` is typically the collection relation resolved by the relation provider. Meanwhile, `item` is the standard Web Linking relation describing a target as a member of a collection. Do not confuse the relation name of embedded items in HAL with every use case of `IanaLinkRelations.ITEM`.

### 5.3. next, prev, first, and last

These relations describe positions in a sequence of resources or paginated results:

- `next` leads to the next part.
- `prev` leads to the previous part.
- `first` leads to the first part.
- `last` leads to the last part.

Example:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders?page=2"
    },
    "first": {
      "href": "/orders?page=0"
    },
    "prev": {
      "href": "/orders?page=1"
    },
    "next": {
      "href": "/orders?page=3"
    },
    "last": {
      "href": "/orders?page=8"
    }
  }
}
~~~

Clients should follow the provided links rather than incrementing or decrementing page parameters manually. With cursor pagination, `href` may contain a cursor instead of a page number; the relation semantics remain sequential navigation.

### 5.4. describedby and profile

Both of these relations can lead to descriptive resources, but their meanings differ:

- `describedby` leads to a resource providing information describing the link's context.
- `profile` identifies a profile to which the representation conforms, adding semantics without altering the fundamental semantics of the media type.

For example, `describedby` can point to documentation or a resource description. `profile` typically references a profile defining additional conventions or semantics that the representation adheres to.

Do not use `profile` as a generic synonym for documentation. Choose the relation according to the actual purpose of the linked resource.

### 5.5. create-form and create

`create-form` is an IANA relation pointing to a resource where the client can obtain a form to submit a creation request. A custom relation such as `create` may be used by an API to point to a creation path or operation according to its own contract.

If an API only wants to publish a resource creation endpoint, clearly define the semantics of the custom relation. If an API wants to point to a submission form, consider `create-form` and an appropriate media type.

## 6. Comparing LinkRelation Instances in Spring HATEOAS

`LinkRelation` is an interface that can have multiple implementations. You should not depend on a concrete implementation class when you only need to compare relation values.

The `isSameAs(...)` method checks whether two `LinkRelation` instances have the same string value, independently of their implementations:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;

LinkRelation fromIana = IanaLinkRelations.NEXT;
LinkRelation fromString = LinkRelation.of("next");

boolean same = fromIana.isSameAs(fromString);
~~~

This is appropriate when one relation comes from an IANA constant and the other is created from a string. `isSameAs(...)` focuses on comparing the relation value rather than requiring both objects to share the same implementation class.

You can read the string value using `value()`:

~~~java
String relValue = IanaLinkRelations.NEXT.value();
~~~

To check whether a relation is an IANA standard relation:

~~~java
boolean isStandard =
    IanaLinkRelations.isIanaRel(LinkRelation.of("next"));

boolean isCustom =
    !IanaLinkRelations.isIanaRel(LinkRelation.of("customer"));
~~~

Distinguish between these two questions:

- `isSameAs(...)` answers whether two `LinkRelation` instances have the same relation value.
- `isIanaRel(...)` answers whether a relation belongs to the IANA registry.

A custom relation can be compared using `isSameAs(...)` just like a standard relation. A successful comparison does not turn a custom relation into an IANA relation.

### 6.1. Transforming Relation Values

`LinkRelation` has a `map(...)` method to create a relation from a string transformation. For IANA relations, this method preserves the standard relation instead of altering the registered name.

~~~java
LinkRelation custom = LinkRelation.of("customer");

LinkRelation namespaced = custom.map(value -> "shop-" + value);

LinkRelation standard = IanaLinkRelations.SELF
    .map(value -> "my-" + value);
~~~

`namespaced` is the custom relation transformed by the function. `standard` still keeps the `self` relation because `map(...)` does not alter IANA relations. This behavior prevents accidentally changing standard relation names when applying a general mapping function.

Do not use `map(...)` to arbitrarily rename published relations per response. If a relation must change, treat it as an API contract change with a migration plan for clients.

## 7. LinkRelation and LinkRelationProvider Are Two Different Concepts

These two names look similar but serve two distinct responsibilities:

| Component | Role |
|---|---|
| LinkRelation | Represents a specific relation value, such as self or customer |
| IanaLinkRelations | Provides IANA standard relations as constants |
| LinkRelationProvider | Determines the appropriate relation for a resource type or collection of resources |
| @Relation | Allows specifying item and collection relation names for a representation type |

DTO example:

~~~java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderRepresentation(
    UUID id,
    String status
) {}
~~~

`@Relation` tells Spring HATEOAS which relation names to use when representing a single item and a collection. `LinkRelationProvider` is the abstraction that resolves those relations. This is a naming mechanism for resource types; it is not a mechanism for comparing two `LinkRelation` instances.

Without `@Relation`, Spring HATEOAS uses the default relation provider and naming rules based on the resource type. If your API needs stable, meaningful relations independent of Java class names, declare them explicitly with `@Relation` or provide an appropriate `LinkRelationProvider`.

## 8. Which Relation to Choose for a Use Case?

You can use the following decision table when designing links:

| Question | Relation to Consider |
|---|---|
| Does the link point to this resource itself? | self |
| Does the link lead to the related collection? | collection |
| Does the link lead to an element of the collection? | item |
| Does the link lead to the next element in a sequence? | next |
| Does the link lead to the previous element? | prev |
| Does the link lead to a profile describing representation semantics? | profile |
| Does the link lead to documentation describing the context? | describedby |
| Does the link lead to a specific domain resource? | Custom relation such as customer, invoice |
| Does the link publish a business action with no suitable standard relation? | Custom relation such as cancel or approve |
| Does the link lead to a resource creation form? | create-form |

For example, an order might use:

~~~java
Link self = Link.of(
    "/orders/ORD-42",
    IanaLinkRelations.SELF
);

Link customer = Link.of(
    "/customers/CUS-7",
    LinkRelation.of("customer")
);

Link invoice = Link.of(
    "/invoices/INV-9",
    LinkRelation.of("invoice")
);
~~~

`self` uses a standard relation because of its universal semantics. `customer` and `invoice` are domain relationships of the API and are therefore explicitly defined as custom relations.

## 9. Testing Relations and Relation Comparisons

Tests should verify both the relation value in the model and the JSON received by the client.

Checking `LinkRelation`:

~~~java
LinkRelation customCustomer = LinkRelation.of("customer");

assertThat(customCustomer.isSameAs(LinkRelation.of("customer"))).isTrue();
assertThat(IanaLinkRelations.isIanaRel(IanaLinkRelations.SELF)).isTrue();
assertThat(IanaLinkRelations.isIanaRel(customCustomer)).isFalse();
~~~

Checking that a `Link` is created with the right relation:

~~~java
Link customer = Link.of(
    "/customers/CUS-7",
    LinkRelation.of("customer")
);

assertThat(customer.getRel().isSameAs(LinkRelation.of("customer"))).isTrue();
assertThat(customer.getHref()).isEqualTo("/customers/CUS-7");
~~~

Checking HAL JSON via MockMvc:

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists())
    .andExpect(jsonPath("$._links.invoice.href").exists());
~~~

Another test should confirm that the `cancel` link only appears when the order status permits it. In addition to checking `href`, verify the relation has the right name, because clients look up links by relation rather than by position in the JSON.

## 10. Common Pitfalls When Choosing Relations

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using a similar-sounding standard relation with the wrong semantics | Clients misinterpret the relationship | Read the IANA registry definition before choosing |
| Using a custom relation for semantics covered by a standard relation | Generic clients fail to recognize the relation | Prefer standard relations when semantics match |
| Using `related` for every relationship | Loss of specific business semantics | Use relations like `customer` or `invoice` when appropriate |
| Using `self` for a link to another resource | Clients mistake the target for the current resource | Choose the relation matching the actual relationship |
| Confusing `LinkRelation` with `LinkRelationProvider` | Placing relation lookup logic in the wrong layer | Distinguish relation values from type-based relation lookup |
| Comparing by concrete implementation class | Code becomes coupled to implementation | Use `LinkRelation.isSameAs(...)` |
| Assuming a custom relation is IANA because `isSameAs` returns true | Confusing value comparison with registry membership | Use `IanaLinkRelations.isIanaRel(...)` to check standard status |
| Changing a published relation without a transition plan | Old clients cannot find the link | Manage relations as an API contract with a deprecation plan |

## 11. Workflow for Designing and Comparing Relations

When adding links to a Spring HATEOAS API, follow these steps:

1. Identify the exact relationship between the current resource and the target resource.
2. Search for an IANA standard relation with matching semantics.
3. If no suitable standard relation exists, define a custom relation using domain terminology.
4. Use `IanaLinkRelations` for standard values and `LinkRelation.of(...)` for custom values.
5. Use `isSameAs(...)` when comparing `LinkRelation` instances independently of implementation.
6. Use `IanaLinkRelations.isIanaRel(...)` when determining whether a relation belongs to the IANA registry.
7. Keep relation names stable, document them, and test them in HAL responses.
8. If a relation changes, treat it as an API contract change and provide a transition path.

Relations are the semantic layer of hypermedia. Choosing the right relation helps clients understand the relationships published by the server, while `href` provides the navigation target. Spring HATEOAS supports both standard and custom relations, and offers the `LinkRelation` abstraction for consistent comparison and manipulation. When relations are clear and stable, an API can evolve its URI structure while preserving discoverability for clients.

## References

- [Spring HATEOAS Reference Documentation – Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [LinkRelationProvider API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkRelationProvider.html)
- [IANA Link Relation Types Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [Web Linking – RFC 8288](https://www.rfc-editor.org/rfc/rfc8288)
