# Serializing Relations to JSON

In Spring HATEOAS, `LinkRelation` represents the semantics of a hypermedia link, such as `self`, `next`, `orders`, or a domain-specific relationship defined by the API. When a `Link` is serialized as HAL JSON, the relation typically becomes a **property name inside the `_links` object**. The value of that property is the link object containing `href` and optionally additional metadata.

For example, the `self` relation does not appear as a `"rel": "self"` field inside a HAL link object. Instead, it is used as the key:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    }
  }
}
~~~

Clients read the relation name to understand the link's purpose and read `href` to find the target URI. Therefore, relations are a vital part of the hypermedia contract: renaming a relation can break clients even when the target URL remains unchanged.

After this lesson, you will be able to:

- Explain `LinkRelation` and the relationship between a relation and a `Link`.
- Read how relations are serialized as keys in `_links` in HAL JSON.
- Create links using IANA standard relations and extension relations.
- Understand how multiple links sharing a relation are serialized.
- Distinguish `_links` relations from relations used in `_embedded`.
- Generate and test hypermedia JSON with Spring HATEOAS.

## LinkRelation and Link

A hypermedia link has at least two conceptual components:

- **Target:** the URI the client can access, typically stored in the `href` property.
- **Relation:** the semantics of the relationship between the current resource and the target, such as the resource itself (`self`), the next page (`next`), or a collection (`orders`).

In Spring HATEOAS, `Link` describes the link; `LinkRelation` is the value object representing that link's relation. `Link.getRel()` returns a `LinkRelation`, while `LinkRelation.value()` returns the relation string.

Example:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link link = Link.of("/orders/42")
    .withRel(LinkRelation.of("self"));

String relationName = link.getRel().value(); // "self"
String target = link.getHref();              // "/orders/42"
~~~

A relation is neither an HTTP method nor a target URI. `self` does not mean GET; it only indicates that the link points to the current resource. The HTTP method and request payload must be defined by HTTP semantics and the corresponding interaction contract, such as affordances or forms.

### Why Do Relations Matter?

If a client only receives a list of URLs without relations, it cannot easily tell what each URL is for. Relations give links semantic meaning so clients can select the right target according to their business goal.

For example, a client can look for the `orders` relation to open the collection, `payment` to reach payment details, or `next` to fetch the next page. The client does not need to rely on link ordering or guess URLs from the current path.

Relations should have stable semantics. If an API renames `payment` to `pay-order` while a client still looks for `payment`, the client can no longer discover the link even if the `href` still works. When semantics must change, define a new relation, document it, and provide a transition strategy.

## Where Do Relations Appear in HAL JSON?

HAL JSON uses `_links` to represent a resource's links. Each relation is a key in the `_links` object; the value is either a link object or an array of link objects if there are multiple links for the same relation.

Example:

~~~json
{
  "id": 42,
  "status": "PENDING_PAYMENT",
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
~~~

In this response:

- `self` is the relation of the link to the order itself.
- `collection` is the relation to the collection containing the order.
- `payment` is a business relation pointing to the payment resource or interaction endpoint.
- Each link's `href` is the target URI.

HAL does not need to repeat the relation name inside each link object because the relation is already expressed as the key in `_links`. Therefore, the following structure is not standard HAL representation:

~~~json
{
  "_links": {
    "link": {
      "rel": "self",
      "href": "/orders/42"
    }
  }
}
~~~

In HAL, place the relation as the key name:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
~~~

The exact JSON layout depends on the media type. Using relations as keys in `_links` is the convention of HAL JSON (`application/hal+json`), not a universal rule across all JSON APIs or all hypermedia media types.

## Creating Standard Relations with IanaLinkRelations

IANA maintains a registry of standard link relations. Registered relations have published semantics, enabling clients and servers to share a common understanding.

Spring HATEOAS provides `IanaLinkRelations` with constants for common relations, such as:

| Spring HATEOAS Constant | Relation | Meaning |
| --- | --- | --- |
| SELF | self | The current resource |
| NEXT | next | Next resource or page |
| PREV | prev | Previous resource or page |
| FIRST | first | First page |
| LAST | last | Last page |
| COLLECTION | collection | Collection containing the item |
| ITEM | item | An item in the collection |

You can use constants instead of string literals to avoid typos in relation names:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42").withRel(IanaLinkRelations.SELF);
Link next = Link.of("/orders?page=1").withRel(IanaLinkRelations.NEXT);
~~~

For links built from controllers, you can use standard relations or string-based relations:

~~~java
return EntityModel.of(order,
    linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
    linkTo(methodOn(OrderController.class).all())
        .withRel(IanaLinkRelations.COLLECTION));
~~~

`withSelfRel()` is a convenient shorthand for the `self` relation. Using relation constants improves readability and reduces inconsistencies across controllers.

Do not pick a standard relation merely because its name sounds close to your domain concept. Read the registered semantics and use it only when the link's meaning truly fits.

## Extension Relations for Custom Business Logic

An API may need relationships outside the IANA registry, such as `payment`, `cancel`, `invoice`, or `approve`. Spring HATEOAS lets you create relations with `LinkRelation.of(...)` or pass strings directly to `withRel(...)`.

Example:

~~~java
import org.springframework.hateoas.LinkRelation;

LinkRelation payRelation = LinkRelation.of("https://api.example.com/rels/pay");

Link payLink = Link.of("/orders/42/payment")
    .withRel(payRelation);
~~~

For extension relations, use an absolute URI controlled by your organization, such as `https://api.example.com/rels/pay`. The URI relation identifies semantics and can point to documentation explaining its meaning, availability conditions, and usage. The URI relation does not have to be the endpoint where requests are sent.

When serialized to HAL, the URI relation becomes a key inside `_links`:

~~~json
{
  "_links": {
    "https://api.example.com/rels/pay": {
      "href": "/orders/42/payment"
    }
  }
}
~~~

Never reuse one custom relation for multiple different meanings. If `pay` means "initiate payment", do not change it to mean "view payment history" in a later version. Define a distinct relation when the purpose changes.

### Short Names vs. URI Relations

Short names like `payment` are easy to read in JSON, though their semantics may only be understood by clients that know the API's conventions beforehand. URI relations provide global identification and can link to descriptive documentation.

| Relation Form | Example | When Appropriate |
| --- | --- | --- |
| Standard relation | self, next, collection | When semantics match a registered relation |
| Custom short name | payment, cancel | Internal APIs with clear conventions and documentation |
| URI relation | https://api.example.com/rels/pay | Public APIs or when stable, interoperable extension semantics are needed |

Within an API, choose a consistent convention and document semantics so clients never have to guess.

## How Are Multiple Links with the Same Relation Serialized?

A resource can have multiple links with the same relation. For example, a resource might have multiple `item` links to related records or multiple `alternate` links for representation variants.

In HAL, if a relation has only one link, the value is typically an object. If a relation has multiple links, the value is represented as an array of link objects.

Single link:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
~~~

Multiple links with the same relation:

~~~json
{
  "_links": {
    "alternate": [
      {
        "href": "/orders/42",
        "type": "application/hal+json",
        "title": "HAL representation"
      },
      {
        "href": "/orders/42.xml",
        "type": "application/xml",
        "title": "XML representation"
      }
    ]
  }
}
~~~

Clients should handle both forms: a single object when there is one link and an array when there are multiple links. Never assume every relation value is always a single object. Key order in a JSON object carries no contract meaning; for arrays, ordering may be preserved in responses, yet clients should still select links by metadata and intent rather than fixed index positions.

In Java, you can add multiple `Link` instances with the same relation to a representation:

~~~java
EntityModel<OrderResponse> model = EntityModel.of(order,
    Link.of("/orders/42").withSelfRel(),
    Link.of("/orders/42?view=compact").withRel("alternate"),
    Link.of("/orders/42?view=full").withRel("alternate"));
~~~

When serialized to HAL, the two `alternate` links are grouped under the same relation. Use multiple links with the same relation when they share the same relationship semantics but differ in URI or metadata, such as representation format or language.

## Additional Metadata in Link Objects

The relation identifies the relationship type; the link object provides the URI and can include metadata. HAL supports several common link properties:

| Property | Meaning |
| --- | --- |
| href | Target URI of the link |
| templated | Indicates that `href` is a URI template requiring variable expansion |
| type | Expected media type of the target |
| deprecation | URI pointing to information about the link being deprecated |
| name | Name distinguishing a link when multiple links share the same relation |
| profile | Profile URI describing additional semantics of the target |
| title | Human-readable label |
| hreflang | Language of the target resource |

Example:

~~~json
{
  "_links": {
    "alternate": {
      "href": "/orders/42.xml",
      "type": "application/xml",
      "title": "Order in XML",
      "hreflang": "en"
    }
  }
}
~~~

`title` does not replace the relation. `title` is a display label; the relation is the semantic identifier clients use to understand the link. Likewise, `type` describes the target's media type, not the HTTP method used to call it.

Spring HATEOAS lets you add metadata to a `Link` through fluent methods such as `withTitle(...)`, `withType(...)`, `withHreflang(...)`, `withName(...)`, or corresponding methods in your library version.

## LinkRelation in Spring HATEOAS and Controllers

When constructing models in a controller, relations are attached to links. Example:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@GetMapping("/{id}")
EntityModel<OrderResponse> one(@PathVariable Long id) {
    OrderResponse order = orderService.findById(id)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

    return EntityModel.of(order,
        linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
        linkTo(methodOn(OrderController.class).all())
            .withRel(IanaLinkRelations.COLLECTION));
}
~~~

In the HAL response, the standard `self` and `collection` relations become keys inside `_links`. Paths are generated from controller mappings; relations are chosen in application code.

For domain actions, you can create extension relations:

~~~java
if (order.status() == OrderStatus.PENDING_PAYMENT) {
    model.add(linkTo(methodOn(PaymentController.class)
        .pay(order.id()))
        .withRel("https://api.example.com/rels/pay"));
}
~~~

A link should only appear when the action is advertised in the current state. However, the server must still validate permissions and state when the actual request arrives; clients might hold onto stale links or send requests directly.

## Relations of Embedded Resources in _embedded

HAL has two commonly used link/resource sections:

- `_links`: navigation links pointing to other resources.
- `_embedded`: representations of resources embedded in the current response.

Relations are also used as keys inside `_embedded`, though their purpose there is to name the embedded resource type. Example:

~~~json
{
  "_embedded": {
    "orders": [
      { "id": 42, "status": "PAID" },
      { "id": 43, "status": "PENDING_PAYMENT" }
    ]
  },
  "_links": {
    "self": { "href": "/orders" }
  }
}
~~~

Here `orders` is the relation used to name the embedded collection; `self` is the relation of the link to the collection. Do not confuse these two roles even though both use relation-named keys.

Spring HATEOAS includes `LinkRelationProvider` to determine relations for representation types, particularly when generating relation names for embedded collections. You can customize a model's relations using the `@Relation` annotation:

~~~java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(value = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {
    private Long id;
    private String status;

    // Constructors, getters and setters
}
~~~

`value` specifies the relation for a single item; `collectionRelation` specifies the relation for a collection of those items. When the application serializes a collection model, the relation provider can use this configuration to name the key inside `_embedded`. This avoids auto-generated relation names that do not match the public contract.

For empty collections, the serializer has no actual items from which to infer the representation type. When you need to keep embedded relations consistent, you can supply a fallback type to `CollectionModel` and test empty responses.

## Testing Relations in JSON

Hypermedia tests should verify both the relation and the URI together. Checking only that `href` exists is insufficient because a link might carry the wrong relation or an important relation might be renamed.

Example with Spring MVC Test:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderLinkRelationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void responseUsesExpectedRelations() throws Exception {
        mockMvc.perform(get("/orders/{id}", 42)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.collection.href").exists());
    }
}
~~~

This test assumes order 42 exists and the controller publishes `self` and `collection`. For URI-based extension relations, the JSONPath must quote the corresponding key, for example:

~~~java
jsonPath("$._links['https://api.example.com/rels/pay'].href").exists()
~~~

When there are multiple links with the same relation, verify the array structure and link count:

~~~java
jsonPath("$._links.alternate.length()").value(2)
~~~

The test above assumes the response has exactly two `alternate` links. For embedded collections, check the relation inside `_embedded`, such as `jsonPath("$._embedded.orders").isArray()`.

Cases that should be tested:

1. Standard relations are serialized under the right keys in `_links`.
2. Extension relations are serialized properly, including URI relations if used by the API.
3. `href` points to the right URI corresponding to the relation.
4. Multiple links with the same relation are represented as an array and handled properly by clients.
5. Business relations only appear when the action is available.
6. Collection relations inside `_embedded` stay stable both with and without items.
7. The media type is HAL JSON when the client requests `application/hal+json`.

## Common Pitfalls

**Looking for `rel` as a field inside a HAL link object.** HAL uses the relation as the key inside `_links`; the link object holds `href` and metadata.

**Confusing relation with `href`.** The relation answers "what does the link mean?", while `href` answers "where is the target?". Both are necessary.

**Confusing relation with HTTP method.** `self`, `payment`, or `next` do not specify whether requests use GET, POST, or DELETE. Methods must be described by HTTP semantics and affordances/forms when clients need operation details.

**Using arbitrary relation names without documentation.** Clients cannot understand semantics if the server changes or fails to publish relation meanings. Use IANA relations when appropriate; for extension relations, define and stabilize semantics.

**Assuming a relation always has a single link.** HAL allows a relation to have multiple links and represents that value as an array. Clients should handle both object and array forms.

**Confusing `_links` with `_embedded`.** `_links` publishes navigation links; `_embedded` contains embedded resource representations. Relations act as keys in both places but serve different roles.

**Renaming relations without considering compatibility.** Clients rely on semantic relations. Renaming a relation can break navigation flows even if old endpoints still work.

## Conclusion

`LinkRelation` is the semantic name of the relationship between the current resource and a link target. In HAL JSON, the relation is serialized as a key inside `_links`; the value is a link object or an array when multiple links share the same relation. `href` indicates the target URI, while metadata such as `type`, `title`, and `hreflang` provide supplemental link information.

In Spring HATEOAS, prefer `IanaLinkRelations` for standard relations, use `LinkRelation.of(...)` or documented URI relations for custom domain needs, and configure a relation provider when controlling resource names inside `_embedded`. Test both relations and URIs in responses to keep your hypermedia contract stable and help clients navigate accurately.
