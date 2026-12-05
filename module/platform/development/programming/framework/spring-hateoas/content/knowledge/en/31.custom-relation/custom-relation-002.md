# Meaningful Relation Names

In HATEOAS REST APIs, clients navigate by link relations rather than relying on endpoint names or manually concatenating URLs. A relation answers the question: "What does this link mean for the current resource?" Therefore, relation names need to be stable, understandable, and accurately describe the relationship the server intends to expose.

Spring HATEOAS represents relations using `LinkRelation`. When creating links, an application can use standard IANA relations or define its own extension relations. In addition, Spring HATEOAS provides `@Relation` and `LinkRelationProvider` to name item resources and collection resources consistently, especially when serializing collections to HAL.

This lesson belongs to the **Custom relation** chapter in the **SPRING_HATEOAS** module, focusing on how to choose meaningful relation names, distinguish standard relations from extension relations, customize item/collection names with `@Relation`, use `LinkRelationProvider`, and avoid confusing relations with `title`, `name`, or URLs.

After this lesson, you will be able to:

- Explain the semantic role of relations in hypermedia.
- Choose standard IANA relations when the semantics match.
- Define stable extension relations using URIs.
- Create links with `LinkRelation` and `IanaLinkRelations`.
- Use `@Relation` to customize item relations and collection relations.
- Use `LinkRelationProvider` to resolve relations by representation type.
- Distinguish relation keys in `_links`, keys in `_embedded`, `title`, and `name`.
- Test that relations are serialized properly in HAL.

## 1. Relations Describe the Meaning of a Link

A resource can provide multiple links to different targets. For example, an order may have links to itself, the order collection, the customer, and a cancellation operation:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": { "href": "https://api.example.com/orders/42" },
    "orders": { "href": "https://api.example.com/orders" },
    "customer": { "href": "https://api.example.com/customers/7" },
    "cancel": { "href": "https://api.example.com/orders/42/cancellation" }
  }
}
```

The keys `self`, `orders`, `customer`, and `cancel` are relations. They tell the client what role the corresponding link plays. A client can look up the `customer` relation without needing to know whether the server uses the path `/customers/7`, `/clients/7`, or another URI.

A good relation needs clear semantics:

- `customer` denotes the relationship to the order's customer.
- `next` denotes the next page in a result set.
- `cancel` denotes the capability or entry point related to the cancellation action.
- `self` denotes the canonical URI of the resource being represented.

A relation is not a Java method name, controller name, or a copy of a URL. If an internal route changes while the meaning of the relationship stays the same, the relation should remain stable and only `href` should change.

## 2. Criteria for Meaningful Relation Names

When defining relations for an API, prioritize the following principles:

1. **Describe semantics, not implementation.** `customer` is more useful than `getCustomerById` because the client does not need to know the method or how data is queried.
2. **Use the same name for the same meaning.** If `payment` always refers to the related payment resource, do not change it to `payInfo` on another endpoint without a contract reason.
3. **Prefer standard relations when appropriate.** Relations such as `self`, `next`, `prev`, `first`, `last`, `collection`, `item`, and `related` already have well-defined semantics.
4. **Use extension relations with stable identifiers for custom semantics.** For business relations not in the registry, identify them with a URI controlled by your organization.
5. **Do not use relations as UI labels.** Use `title` to display human-friendly text; relations must remain stable for clients and code.
6. **Avoid internal abbreviations or cryptic names.** External clients should not have to know the development team's internal jargon.

Examples of choices:

| Relation Name | Assessment | Reason |
|---|---|---|
| `customer` | Good | Clearly identifies the related resource. |
| `next` | Good when semantically accurate | Standard relation for the next step. |
| `cancel` | Suitable as an extension relation | Describes a clear business action; should have a stable identifier if used as an extension. |
| `getCustomer` | Avoid | Coupled to implementation and method naming. |
| `cust_v2` | Avoid | Internal abbreviation, mixes semantics with versioning. |
| `link1` | Avoid | Conveys no meaning. |

A relation does not need to be a long sentence. A single word or short phrase with clear semantics is usually easier to use. Relation documentation can explain behavior and usage conditions in more detail.

## 3. Standard IANA Relations and Extension Relations

Relations typically fall into one of two groups:

- **Registered relation:** a relation registered in the IANA Link Relation Types registry. Examples include `self`, `next`, `prev`, `first`, `last`, `collection`, `item`, `related`, `edit`, and `help`.
- **Extension relation:** a relation defined by an API or organization to express custom semantics, typically identified by an absolute URI.

Spring HATEOAS provides `IanaLinkRelations` to use standard relations as constants:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42", IanaLinkRelations.SELF);
Link next = Link.of("/orders?page=1", IanaLinkRelations.NEXT);
Link help = Link.of("https://docs.example.com/orders", IanaLinkRelations.HELP);
```

Do not use a standard relation merely because its name sounds close to what you need. Use it only when the semantics in the registry genuinely match. For example, `edit` means a relationship to an editable resource according to its defined semantics; if an API wants to expose a specific business action such as issuing a refund, consider an extension relation `refund` rather than misusing a standard relation.

## 4. Defining Extension Relations with URIs

When no standard relation fits, define a custom relation using a URI that the organization can maintain long-term:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link cancel = Link.of("/orders/42/cancellation")
        .withRel(LinkRelation.of("https://api.example.com/rels/cancel"));
```

A HAL representation can use that URI as the relation key:

```json
{
  "_links": {
    "https://api.example.com/rels/cancel": {
      "href": "/orders/42/cancellation"
    }
  }
}
```

A relation URI serves as an identifier and documentation anchor for semantics. Clients do not necessarily have to fetch that URI on every API call; what matters is that the URI is stable and can point to documentation explaining the relation.

Do not use an endpoint URL as a relation just because the endpoint exists. The relation URI identifies the **meaning of the relationship**, while `href` specifies the **concrete target**. These two URIs can have different domains, paths, and lifecycles.

## 5. Using CURIEs to Shorten Extension Relations in HAL

Full relation URIs can be long. HAL supports CURIEs (*Compact URIs*) to declare a prefix and shorten relation keys. Example:

```json
{
  "_links": {
    "curies": [
      {
        "name": "acme",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "acme:cancel": {
      "href": "https://api.example.com/orders/42/cancellation"
    }
  }
}
```

`acme:cancel` is the shortened form of the relation URI according to the advertised template. Clients can use the `curies` declaration to determine which URI the `acme` prefix expands to.

Spring HATEOAS supports CURIEs via `CurieProvider`. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
class HalRelationConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "acme",
                new UriTemplate("https://api.example.com/rels/{rel}")
        );
    }
}
```

When a `CurieProvider` is configured, Spring HATEOAS can advertise the prefix and shorten matching extension relations when serializing HAL. CURIEs are a HAL convention; do not assume clients of other media types will understand this prefix.

## 6. Creating Custom Relations with LinkRelation

`LinkRelation` is a dedicated value type for relations. Use `LinkRelation.of(...)` to create a custom relation and pass it to `Link`:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link refund = Link.of("/orders/42/refund")
        .withRel(LinkRelation.of("https://api.example.com/rels/refund"));

Link invoice = Link.of("/orders/42/invoice")
        .withRel(LinkRelation.of("https://api.example.com/rels/invoice"));
```

You can group relations into constants to avoid repeating strings:

```java
import org.springframework.hateoas.LinkRelation;

public final class ApiRelations {

    private ApiRelations() {}

    public static final LinkRelation REFUND =
            LinkRelation.of("https://api.example.com/rels/refund");

    public static final LinkRelation INVOICE =
            LinkRelation.of("https://api.example.com/rels/invoice");
}
```

Then use it as:

```java
Link refund = Link.of("/orders/42/refund").withRel(ApiRelations.REFUND);
```

Centralizing relations prevents typos and supports reuse across assemblers, controllers, and processors. Constant names can follow Java conventions, while the relation URI values must preserve the public contract.

## 7. Customizing Item and Collection Names with @Relation

Spring HATEOAS provides the `@Relation` annotation to customize the relations used for item resources and collection resources of a representation type. This annotation is especially useful when the Java class name is not an appropriate name to expose to clients.

For example, the Java class is named `PurchaseOrderRepresentation`, while the API wants to expose the item relation as `order` and the collection relation as `orders`:

```java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class PurchaseOrderRepresentation
        extends RepresentationModel<PurchaseOrderRepresentation> {

    private Long id;
    private String status;

    // Constructors, getters and setters.
}
```

When using this representation in a collection, Spring HATEOAS uses `orders` as the collection relation:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PENDING",
        "_links": {
          "self": { "href": "/orders/42" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/orders" }
  }
}
```

The name `orders` in `_embedded` is the collection relation. Each element in the array is the representation of an item; HAL does not wrap each element in a separate object keyed by `order`.

`itemRelation` and `collectionRelation` each have their own role: `itemRelation` names a single representation of that type when embedded or referenced; `collectionRelation` names a collection of representations. For instance, an individually embedded order can appear under `_embedded.order`, while a list of orders appears under `_embedded.orders`. `value` is an alias for `itemRelation`, so you can write `@Relation(value = "order", collectionRelation = "orders")` if desired.

`@Relation` does not create links to endpoints by itself. It provides relation names per representation type for Spring HATEOAS to use when building collections or embedded resources. To create a link to a specific URI, still use `Link` and `.withRel(...)`.

## 8. LinkRelationProvider Resolves Relation Names by Type

`LinkRelationProvider` is an abstraction for retrieving relations for item resources and collection resources based on a Java type:

```java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;

class RelationNameService {

    private final LinkRelationProvider relationProvider;

    RelationNameService(LinkRelationProvider relationProvider) {
        this.relationProvider = relationProvider;
    }

    LinkRelation itemRelation() {
        return relationProvider.getItemResourceRelFor(PurchaseOrderRepresentation.class);
    }

    LinkRelation collectionRelation() {
        return relationProvider.getCollectionResourceRelFor(PurchaseOrderRepresentation.class);
    }
}
```

Spring HATEOAS registers an appropriate implementation in the application context. The relation resolution algorithm follows this order:

1. If the type has `@Relation`, use the declared `itemRelation` and `collectionRelation`.
2. If there is no annotation, `DefaultLinkRelationProvider` uses the lowercased-initial class name as the item relation and appends `List` for the collection relation. For example, `OrderResponse` can become `orderResponse` and `orderResponseList`.
3. If the Evo Inflector library is on the classpath, `EvoInflectorLinkRelationProvider` can produce more natural English plurals, such as `order` and `orders`.
4. For controllers with `@ExposesResourceFor`, `ControllerLinkRelationProvider` can resolve relations according to the domain type exposed by the controller.

`DelegatingLinkRelationProvider` selects the appropriate provider based on `LookupContext`. `@EnableHypermediaSupport` automatically exposes `LinkRelationProvider` as a Spring bean; an application can also add a custom provider by registering a bean implementing the interface.

Inject the `LinkRelationProvider` interface instead of instantiating `DefaultLinkRelationProvider` inside individual classes. Doing so ensures the application respects global relation configuration and declared annotations.

### When Is a Custom Provider Needed?

If naming rules cannot be expressed with `@Relation`, you can write a custom provider. The provider below handles only `OrderResponse`; other types are handled by other providers in the delegation chain:

```java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;
import org.springframework.stereotype.Component;

@Component
class OrderLinkRelationProvider implements LinkRelationProvider {

    @Override
    public boolean supports(LinkRelationProvider.LookupContext context) {
        return OrderResponse.class.equals(context.getType());
    }

    @Override
    public LinkRelation getItemResourceRelFor(Class<?> type) {
        return LinkRelation.of("order");
    }

    @Override
    public LinkRelation getCollectionResourceRelFor(Class<?> type) {
        return LinkRelation.of("orders");
    }
}
```

`supports` helps `DelegatingLinkRelationProvider` pick the implementation for the type being resolved. Keep the provider's scope narrow and tested; a provider that accepts every type can accidentally override default relation rules for other representations. If using a custom provider for a type, avoid simultaneously declaring `@Relation` on that same type unless you explicitly control provider selection order.

## 9. When to Use @Relation vs. withRel?

The two mechanisms address two different needs:

| Mechanism | Scope | Use When |
|---|---|---|
| `@Relation(itemRelation, collectionRelation)` | Relation names tied to a representation type | You want consistent item/collection names across multiple responses. |
| `Link.withRel(...)` | A specific link | You want to set the relation for an individual link such as `customer`, `cancel`, `refund`. |
| `IanaLinkRelations` | Standard IANA relations | You want to use built-in standard relations such as `self`, `next`, `help`. |
| `LinkRelationProvider` | Maps Java types to item/collection relations | You want to resolve relations via shared configuration rather than inferring from class names. |

For example, a DTO can use `@Relation` to specify the collection relation `orders`, while a link from an order to a customer still needs its own `customer` relation:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

EntityModel<PurchaseOrderRepresentation> model = EntityModel.of(order);
model.add(Link.of("/customers/7").withRel("customer"));
```

This snippet assumes `order` is a `PurchaseOrderRepresentation` created by a service.

Do not use `@Relation` to replace all link relations in a resource. The annotation focuses on item/collection naming; individual links still have their relations specified where the links are created.

## 10. Relation, title, and name Are Three Different Concepts

A HAL link object can contain `title` and `name`, but they do not replace the relation:

| Component | Purpose | Example |
|---|---|---|
| Relation | Semantic meaning that clients use to locate links | `customer`, `next`, `https://api.example.com/rels/refund` |
| `title` | Human-readable label for display | `Customer details`, `Refund` |
| `name` | Secondary name to distinguish links sharing the same relation | `primary`, `download-pdf` |
| `href` | Target URI | `/customers/7` |

Example:

```java
Link refund = Link.of("/orders/42/refund")
        .withRel("https://api.example.com/rels/refund")
        .withTitle("Refund order")
        .withName("refund-order");
```

HAL output:

```json
{
  "_links": {
    "https://api.example.com/rels/refund": {
      "href": "/orders/42/refund",
      "title": "Refund order",
      "name": "refund-order"
    }
  }
}
```

Clients use the relation to understand the link type, can use `title` as a UI label, and use `name` to differentiate multiple links with the same relation. Do not turn relations into localized display text that varies by locale; relation semantics should remain stable, whereas `title` can be internationalized.

## 11. Relations in _links and _embedded

HAL uses relations in two different places:

- `_links`: the relation names a link object, helping clients navigate to resources or actions.
- `_embedded`: the relation names a resource embedded directly in the response.

Example:

```json
{
  "_links": {
    "self": { "href": "/orders/42" },
    "customer": { "href": "/customers/7" }
  },
  "_embedded": {
    "customer": {
      "id": 7,
      "name": "Lan"
    }
  }
}
```

The `customer` relation appears in both sections, but its representational meaning differs: in `_links` it points to the customer URI; in `_embedded` it names the embedded customer representation. A collection relation such as `orders` is typically used as a key in `_embedded` to group items.

Relation names should be consistent between links and embedded resources when they refer to the same relationship, though clients still need to understand the different JSON structures of the two sections.

## 12. Testing Custom Relations

Test both the generated relation key and the relation key after HAL serialization. MockMvc example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CustomRelationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderResponseUsesMeaningfulRelationNames() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.customer.href", endsWith("/customers/7")))
                .andExpect(jsonPath("$._links.cancel.title").value("Cancel order"));
    }

    @Test
    void orderCollectionUsesConfiguredCollectionRelation() throws Exception {
        mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._embedded.orders").isArray());
    }
}
```

This example assumes the `/orders/42` endpoint returns the `customer` and `cancel` relations, and the collection endpoint uses a representation annotated with `@Relation(collectionRelation = "orders")`. Tests require fixtures and services matching the actual application.

For extension relations using full URIs or CURIEs, verify the exact relation key emitted by the serializer. If `CurieProvider` is enabled, verify both the `curies` declaration and the corresponding shortened relation.

## 13. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using a URL as a relation | The relation changes with routes and is hard to reuse. | Use a relation name or a URI that identifies semantics. |
| Misusing a standard relation | Generic clients misinterpret the link. | Check semantics against the IANA registry. |
| Using method names like `getCustomer` | The relation is coupled to the implementation. | Use `customer` or a clearly defined extension relation. |
| Using localized prose strings as relations | Hard for clients to handle localization and relations lack stability. | Use stable relations; put display wording in `title`. |
| Confusing `@Relation` with `Link.withRel` | Collection names do not change or individual links are wrong. | Use the annotation for items/collections, and `withRel` for individual links. |
| Assuming `@Relation` creates endpoints | Missing expected links or routes. | Declare controllers/repositories and create links explicitly. |
| Skipping extension relation URIs | Custom relations lack global identifiers. | Use a relation URI and document its semantics. |
| Confusing `title` or `name` with the relation | Clients look up the wrong key in `_links`. | The relation is the key; `title`/`name` are link object metadata. |
| Inconsistent collection relation naming | `_embedded` keys are unpredictable for clients. | Use `@Relation(collectionRelation = ...)`. |

## 14. Relation Naming Workflow

When designing relations for an API, follow this sequence:

1. Identify the exact relationship or action the link represents.
2. Check the IANA registry to see if a matching standard relation exists.
3. If not, create a stable extension relation URI and document its semantics.
4. Use `LinkRelation`/`IanaLinkRelations` to centralize relation values in code.
5. Use `@Relation` to customize the item relation and collection relation of representation types.
6. Inject `LinkRelationProvider` when you need to resolve relations by type instead of deriving names manually.
7. Use `title` for display labels and `name` to distinguish links, rather than using them in place of relations.
8. If using HAL and relation URIs are long, consider CURIEs to shorten keys.
9. Test `_links`, `_embedded`, CURIEs, and relation keys in actual responses.

Meaningful relation names help clients recognize link semantics independently of URLs and implementation details. By using standard relations with accurate semantics, extension relations with stable URIs, and `@Relation` for consistent item/collection names, a HATEOAS API becomes easier to discover, easier to integrate, and less coupled to internal server structure.

## References

- [Spring HATEOAS – Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – Relation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html)
- [Spring HATEOAS – LinkRelationProvider API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkRelationProvider.html)
- [Spring HATEOAS – LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [IANA – Link Relation Types registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
