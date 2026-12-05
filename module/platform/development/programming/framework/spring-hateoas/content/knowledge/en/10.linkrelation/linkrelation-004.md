# Extension Relations

In hypermedia, a **link relation** indicates what a link means in relation to the current resource. `self` typically points to the resource itself; `next` points to the next page; `customer` might point to a related customer. When an API needs to advertise a domain-specific relationship such as approving an order, canceling a reservation, or requesting a refund, it can define an **extension relation**.

Spring HATEOAS represents this relationship using the `LinkRelation` type. When creating a link, the application attaches the relation to `Link`; when serialized to HAL JSON, the relation becomes the key name inside `_links`. Clients rely on the relation to understand the link's meaning and on `href` to navigate to the target.

## Standard Relations and Extension Relations

Standard relations are registered in the IANA Link Relation Type Registry. Familiar names like `self`, `next`, `prev`, `first`, `last`, `collection`, `item`, `related`, and `search` have published semantics so that diverse systems can interpret them consistently.

When the required relationship is not in the registry, an API can define an extension relation. By Web Linking conventions, an extension relation is identified by an absolute URI. That URI should be stable and should point to documentation explaining the meaning, usage conditions, and behavior that the relation signifies.

Example:

| Relation | Type | Meaning |
| --- | --- | --- |
| `self` | Standard relation | The current resource |
| `next` | Standard relation | The next page in a navigation sequence |
| `https://api.example.com/rels/approve` | Extension relation | Entry point to request approval of the resource |
| `https://api.example.com/rels/cancel` | Extension relation | Entry point to request cancellation of the resource |

Do not use a short word like `approve` or `cancel` as a custom relation in a public API that may be integrated by multiple systems, because such a name does not identify its namespace or shared semantics. An extension URI prevents name collisions and lets the API own the relation definition documentation. The domain in the example is illustrative; in practice, use a domain controlled by your organization.

## Distinguishing Relation from Href and Affordance

A link typically has at least two essential components:

- **Relation (`rel`):** describes the relationship or purpose of the link.
- **Href:** the target URI that the client can navigate to.

For example, `rel="https://api.example.com/rels/approve"` indicates that the link represents an approval action; `href="/orders/42/approval"` tells the client where to send the request or navigate. The server can change the target path without changing the relation if the interaction semantics remain the same.

A relation by itself does not fully describe the HTTP method, request body, data types, or required fields. If the client needs to know whether an operation uses `POST` or `PATCH`, or what content to send, the API can attach an **affordance** to the link and use a media type capable of expressing interaction metadata, such as HAL-FORMS. The relation identifies the meaning; the affordance describes the detailed interaction.

## `LinkRelation` in Spring HATEOAS

Spring HATEOAS provides `LinkRelation` as a value object representing a relation type. You can create an extension relation using `LinkRelation.of(...)`. For standard relations, use constants from `IanaLinkRelations` to avoid manual typing and keep semantics clear.

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

class OrderLinks {

    static final LinkRelation APPROVE =
        LinkRelation.of("https://api.example.com/rels/approve");

    Link selfLink(String uri) {
        return Link.of(uri, IanaLinkRelations.SELF);
    }

    Link approveLink(String uri) {
        return Link.of(uri, APPROVE);
    }
}
```

In this example, `IanaLinkRelations.SELF` represents the standard `self` relation, while `APPROVE` is an API-defined relation. Declaring relations in one place ensures controllers, assemblers, and processors share the exact same value, avoiding discrepancies from duplicating strings across multiple files.

## Attaching Extension Relations to Controller Links

Suppose a pending order can be approved. The controller exposes an approval endpoint:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderPolicy orderPolicy;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderPolicy orderPolicy,
                    OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.orderPolicy = orderPolicy;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable Long id) {
        Order order = orderService.findById(id);
        EntityModel<OrderRepresentation> model = assembler.toModel(order);

        if (orderPolicy.canApprove(order)) {
            model.add(linkTo(methodOn(OrderController.class).approve(id))
                .withRel(OrderLinks.APPROVE));
        }

        return model;
    }

    @PostMapping("/{id}/approval")
    ResponseEntity<Void> approve(@PathVariable Long id) {
        orderService.approve(id);
        return ResponseEntity.noContent().build();
    }
}
```

`OrderRepresentation`, `OrderService`, `OrderPolicy`, and `assembler` are assumed domain/representation components of the application. The link is only added when the policy allows approval. `methodOn(...)` helps Spring HATEOAS derive the URI from the controller's mapping; this proxy invocation does not actually execute the `approve` method.

In a larger application, you can place link creation inside a `RepresentationModelAssembler` if the relation is tightly coupled to the order representation, or inside a `RepresentationModelProcessor` if it is a shared post-processing rule for a model type. Either way, share the same `LinkRelation` constant so relations remain consistent.

## Extension Relations in HAL JSON

In HAL JSON, links are placed under `_links`, and the relation serves as the key name. A representation might look like:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "https://api.example.com/rels/approve": {
      "href": "https://api.example.com/orders/42/approval"
    }
  }
}
```

Clients look up the URI relation `https://api.example.com/rels/approve` to see whether the current resource has an approval link. Clients do not need to infer the URL from `id` or guess the `/approval` route. If the relation is absent, clients should understand that the API does not advertise that interaction in the current representation.

## Compacting URI Relations with CURIEs in HAL

Extension URIs can be long. HAL supports **CURIEs** (Compact URIs) to shorten how URI relations are written inside `_links`, while preserving the relation's namespace and meaning. A CURIE declares a prefix and a URI template; clients can expand the shortened name back to the full URI.

```json
{
  "_links": {
    "curies": [
      {
        "name": "ex",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "ex:approve": {
      "href": "https://api.example.com/orders/42/approval"
    }
  }
}
```

Here, `ex:approve` is the compacted form of the URI relation obtained by substituting `approve` for the `{rel}` variable in the CURIE template. CURIEs only make the representation more compact; they do not create a new relation or alter the semantics of the original URI. Clients must support HAL CURIE rules to resolve compacted relations.

Spring HATEOAS provides the `CurieProvider` mechanism for HAL applications that want to publish CURIEs. When enabling CURIEs, configure the prefix and URI template consistently with the extension relations emitted by the application. If shortening is unnecessary, using full URI relations is simpler for both server and client.

## Relations for Embedded Resources and Collections

In Spring HATEOAS, link relations and relations used to name embedded resources are related but not identical. `LinkRelation` is attached to a `Link`; `@Relation(itemRelation = ..., collectionRelation = ...)` determines the item and collection relation names when representations are embedded, such as under `_embedded` in HAL.

```java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderRepresentation(
    Long id,
    String status
) {}
```

In this example, `order` and `orders` control the item/collection names in embedded representations. If you want a link leading to the orders collection from another resource, create a `Link` with the appropriate relation. Do not confuse the collection name inside `_embedded` with a link's target URI.

## Design Rules for Extension Relations

- **Define a clear meaning:** the relation must describe a relationship or interaction explainable independently of the current URL.
- **Use absolute URIs for extension relations:** choose a domain controlled by your organization and keep the URI stable.
- **Publish documentation:** describe the purpose, appearance conditions, target, and how clients should use the relation.
- **Keep semantics stable:** you may change `href` when routes change, but never silently change the meaning of a relation.
- **Do not use relations as an authorization mechanism:** a link may be omitted from the response, but the target endpoint must still authenticate and check permissions.
- **Do not embed HTTP methods into relation names:** relations should express business semantics; affordances or media type docs describe request details.
- **Use standard relations when available:** do not invent a new extension for a concept already well-described by the standard registry.
- **Test with real clients:** verify that clients recognize full relations or expand CURIEs properly.

## Testing Extension Relations

Tests should verify that the relation is serialized properly and only appears when business conditions are met. You can inspect the model directly in unit tests:

```java
import static org.assertj.core.api.Assertions.assertThat;

Link approve = model.getLink(OrderLinks.APPROVE).orElseThrow();

assertThat(approve.getRel()).isEqualTo(OrderLinks.APPROVE);
assertThat(approve.getHref()).endsWith("/orders/42/approval");
```

In integration tests, check that the HAL response contains the expected URI relation key inside `_links`, the right `href`, and that the relation is absent when the order cannot be approved. If using CURIEs, verify both the `curies` entry and the compacted relation received by the client.

Extension relations allow Spring HATEOAS to publish domain relationships not covered by standard relations. By using `LinkRelation` consistently, defining documented URIs, and testing actual responses, clients can discover interactions via stable semantics while the server retains flexibility to evolve internal URL structures.
