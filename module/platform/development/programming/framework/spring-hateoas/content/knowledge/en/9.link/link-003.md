# Link rel

In hypermedia, `rel` (link relation) describes the relationship between the current resource and the target resource of a link. `href` tells the client where to go; `rel` explains what that link means. For example, from an order, a link with `rel="customer"` leads to the customer who owns the order, while `rel="self"` leads to the current order itself.

Spring HATEOAS uses `Link` and `LinkRelation` to represent these links. When returning a representation in HAL, the relation value becomes the key under `_links`. Clients rely on relations to discover resources instead of inferring meaning from URL structure.

## rel and href have different roles

A link can be understood through two components:

- **`rel`:** the relation name between the source resource and the target resource.
- **`href`:** the URI referencing the target resource.

For example, an order response has links:

```json
{
  "id": "ORD-2048",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/api/orders/ORD-2048"
    },
    "customer": {
      "href": "/api/customers/C-100"
    },
    "items": {
      "href": "/api/orders/ORD-2048/items"
    },
    "cancel": {
      "href": "/api/orders/ORD-2048/cancel"
    }
  }
}
```

Here:

- `self` indicates the current order resource.
- `customer` indicates the customer resource associated with the order.
- `items` indicates the collection of order line items.
- `cancel` advertises the interaction path to cancel the order.

Clients can look up `_links.customer.href` to open the customer, regardless of how the customer URL is structured. The server can change the path while keeping the `customer` relation intact, as long as the relation's meaning and contract do not change.

`rel` is not an HTTP method. The `cancel` relation does not by itself tell the client whether to use `POST`, `DELETE`, or what payload to send. Basic HAL expresses relations and link targets; if the client needs to discover the method, content type, or input fields, the API must publish additional affordances through a supporting media type such as HAL-FORMS.

## Standard relations registered with IANA

IANA maintains a registry of standard link relation types so that multiple APIs and clients can share a consistent understanding. When a standard relation matches the intended meaning, prefer using it rather than inventing a new name.

Some common relations:

| rel | Meaning | Use case |
|---|---|---|
| `self` | Current resource | Primary link of the representation |
| `next` | Next part | Next page in a paginated collection |
| `prev` | Previous part | Previous page |
| `first` | First part | First page of a collection |
| `last` | Last part | Last page of a collection |
| `alternate` | Alternate representation | Another format or presentation of the resource |
| `author` | Author | Author resource of the current content |
| `related` | Related resource | A resource associated with the current resource |
| `describedby` | Descriptive document | Schema or documentation explaining the resource |
| `collection` | Collection containing the resource | The collection to which the current resource belongs |
| `search` | Search entry point | Endpoint supporting resource search |
| `up` | Parent resource | Parent or higher-level resource in a navigation hierarchy |

The complete catalog is published in the IANA Link Relation Types Registry. The meaning of a registered relation must be preserved; do not reuse `author` to mean an approver or use `next` for an operation unrelated to the next part.

## Extension relations defined by the API

When no standard relation fits, an API can define an extension relation type. Following Web Linking rules, an extension relation should use an absolute URI to avoid name collisions and help clients recognize semantics across systems.

For example, a sales API defines a relation leading to an invoice:

```text
https://api.example.com/rels/invoice
```

This URI serves as the relation identifier. The development team can provide documentation at that URI describing its meaning, conditions of appearance, and usage. The relation URI does not have to be the invoice endpoint URL; the link target still resides in `href`.

Distinguish between these two URIs:

| Component | Example | Role |
|---|---|---|
| Relation URI | `https://api.example.com/rels/invoice` | Identifies the meaning of the relationship |
| Link target (`href`) | `/api/orders/ORD-2048/invoice` | Address of the target resource |

For internal APIs with a controlled set of clients, short names like `invoice` may be agreed upon in a private contract. For public APIs or cross-organization integrations, extension relation URIs help prevent naming collisions and clarify where definitions are published.

## Using rel in Spring HATEOAS

Spring HATEOAS provides `LinkRelation` to represent a relation as its own type. You can create links from controller mappings using `WebMvcLinkBuilder`:

```java
import org.springframework.hateoas.LinkRelation;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link customerLink = linkTo(
        methodOn(OrderController.class).customer(orderId)
).withRel("customer");

Link invoiceLink = linkTo(
        methodOn(OrderController.class).invoice(orderId)
).withRel(LinkRelation.of(
        "https://api.example.com/rels/invoice"
));
```

`withRel("customer")` uses a short relation name agreed upon by the API. `LinkRelation.of(...)` creates a relation from a string, which is suitable when using an extension relation URI. The `customer(...)` and `invoice(...)` methods are illustrative endpoints that must be declared in the controller.

Standard relations can use the constants in `IanaLinkRelations`:

```java
import org.springframework.hateoas.IanaLinkRelations;

Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withRel(IanaLinkRelations.SELF);

Link next = linkTo(methodOn(OrderController.class).page(1))
        .withRel(IanaLinkRelations.NEXT);
```

For self-referencing links, `withSelfRel()` is a concise and readable shorthand:

```java
Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();
```

Using `IanaLinkRelations` constants helps avoid typos and makes it clear that the relation belongs to the standard registry. For custom relations, centralize names and definitions in one place, such as constants or a utility class:

```java
import org.springframework.hateoas.LinkRelation;

public final class ApiRelations {

    public static final LinkRelation INVOICE = LinkRelation.of(
            "https://api.example.com/rels/invoice");

    public static final LinkRelation CUSTOMER = LinkRelation.of("customer");

    private ApiRelations() {}
}
```

Assemblers then use `ApiRelations.INVOICE` instead of repeating the relation string across multiple places. This allows controlled changes to definitions and reduces the risk of different endpoints using different names for the same meaning.

## Choosing a rel with clear semantics

A good relation must help the client understand the relationship without parsing the URL. When designing relation names, consider:

1. **Express the relationship from the current resource to the target.** `customer` indicates the related customer; `items` indicates the collection of line items.
2. **Prefer standard relations when the meaning matches.** Use `self`, `next`, `prev`, or `author` according to their exact definitions.
3. **Define a URI for extension relations when interoperability is needed.** Avoid short tokens that might collide with naming in other APIs.
4. **Keep semantics stable.** If `invoice` points to the order's invoice today, do not change it to a shipping document in a later version.
5. **Document custom relations.** Describe the meaning, when it appears, the target resource type, and how clients use it.

The relation should describe the relationship, while state and permissions determine whether the link is published in the response. For example, two orders may both understand `cancel` as the cancellation relation, but the server only adds that link for a pending order when the user has permission to cancel.

## CURIEs in HAL for shortening relation URIs

Extension relation URIs can be long. HAL supports CURIEs (Compact URI Expressions) to represent them with a short prefix in the relation name. For example, `ex:invoice` can represent the URI `https://api.example.com/rels/invoice`.

A HAL response can declare CURIEs in `_links`:

```json
{
  "_links": {
    "self": {
      "href": "/api/orders/ORD-2048"
    },
    "curies": [
      {
        "name": "ex",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "ex:invoice": {
      "href": "/api/orders/ORD-2048/invoice"
    }
  }
}
```

Clients can expand `ex:invoice` by substituting `{rel}` in the URI template, thereby determining the full relation URI. CURIEs keep responses shorter while preserving the global identifier of the relation.

Spring HATEOAS supports `CurieProvider` for HAL. You can declare a `DefaultCurieProvider` to map a prefix to a URI template:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;
import org.springframework.web.util.UriTemplate;

@Configuration
public class HalConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "ex",
                new UriTemplate("https://api.example.com/rels/{rel}")
        );
    }
}
```

When a CURIE provider is configured, relation URIs can be rendered in compact relation form according to the HAL configuration. Align the prefix and URI template with clients; do not change how a prefix expands while clients depend on it.

## rel in collections and embedded resources

In a HAL collection, `collectionRelation` names the relation for the list of items under `_embedded`. Spring HATEOAS's `@Relation` annotation can specify this name along with the relation name for individual items:

```java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {
    // Order data fields.
}
```

With this configuration, the HAL collection uses `_embedded.orders` to hold the items. This is the relation of the collection/embedded resource, which differs from the link relations of links in `_links`. Name both the collection relation and link relations consistently in terms of semantics.

## Testing rel in responses

Contract tests should verify that relations appear with the right names and under the right conditions. With MockMvc, you can check both standard and extension links:

```java
mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

If the API uses an extension relation URI in HAL, check the exact relation key or published CURIE:

```java
mockMvc.perform(get("/api/orders/{id}", paidOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links['https://api.example.com/rels/invoice'].href")
            .exists());
```

If the response uses CURIEs, test both the `curies` declaration and the compact relation such as `ex:invoice`. For an order that cannot be canceled, verify that `cancel` does not appear. These tests catch unintended relation renames, semantic shifts, or links published in the wrong state.

## Common mistakes when designing rel

| Mistake | Consequence | Resolution |
|---|---|---|
| Treating `rel` as part of the URL | Clients depend on path structure | Separate relation from `href` |
| Using standard relations with the wrong meaning | Clients misinterpret the relationship | Follow the definitions in the IANA registry |
| Using colliding short names across APIs | Hard to integrate and prone to conflicts | Use extension relation URIs for interoperable contracts |
| Changing the meaning of a published relation | Existing clients behave incorrectly | Keep semantics stable or introduce a new relation |
| Assuming `cancel` describes the HTTP method | Clients do not know how to send the request | Publish affordances when method and payload are needed |
| Not documenting custom relations | Clients do not know the meaning or usage conditions | Provide clear relation definitions |
| Using CURIEs without publishing the prefix | Clients cannot expand relation URIs | Return the `curies` declaration per HAL |

## Workflow for choosing and using rel

When adding a link to a representation, follow this sequence:

1. Identify the current resource and the target resource.
2. Describe the relationship between the two resources with a meaningful name.
3. Check the IANA registry to see if a suitable standard relation already exists.
4. If an extension relation is needed, choose an absolute URI and publish its definition documentation.
5. Use `IanaLinkRelations` or `LinkRelation.of(...)` in Spring HATEOAS.
6. Build `href` from controller mappings using `linkTo(methodOn(...))`.
7. Test the relation name, semantics, appearance conditions, and client compatibility.

## Conclusion

`rel` describes the meaning of a hypermedia link, while `href` is the target address to access. Choose standard relations from IANA when appropriate; for custom relationships, use URI-based extension identifiers and keep semantics stable. Spring HATEOAS provides `IanaLinkRelations`, `LinkRelation`, and link-building APIs to represent relations consistently. When shortening relation URIs in HAL is needed, CURIEs help publish compact names while preserving full identifiers. Testing relations in `_links` protects the navigation contract that clients rely on.
