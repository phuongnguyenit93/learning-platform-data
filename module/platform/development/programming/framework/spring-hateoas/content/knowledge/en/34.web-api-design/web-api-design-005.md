# Relation Naming

## Objectives

After this lesson, you will be able to name link relations according to API semantics, choose between IANA standard relations and extension relations, standardize names for single resources and collections, configure names with `@Relation` or `LinkRelationProvider` in Spring HATEOAS, and test relations serialized in HAL.

## 1. Relation Naming Is a Semantic Decision

A link represents a relationship between the resource containing the link (the context) and the target resource. The relation name names that relationship.

For example, an order representation might advertise:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "collection": {
      "href": "/orders"
    },
    "acme:customer": {
      "href": "/customers/customer-7"
    },
    "acme:approval": {
      "href": "/orders/order-42/approval"
    }
  }
}
```

The relations in this example each carry specific meaning:

- `self` points to the order itself.
- `collection` points to the collection containing the order.
- `acme:customer` points to the associated customer.
- `acme:approval` points to the order approval resource or workflow.

A relation is not a URL, controller name, Java property name, or HTTP method. It describes the target's role relative to the context. Clients can use relations to locate the right link without knowing the server's internal path structure.

Therefore, a relation name is part of the hypermedia contract. Once clients rely on a relation for navigation, renaming it or changing its meaning can break existing clients even if the URL and payload remain intact.

## 2. Start with a Sentence Describing the Relationship

Before picking a name, write out the sentence clearly:

> How does the current resource relate to the target resource?

Examples:

| Context | Target | Relationship statement | Suitable relation |
|---|---|---|---|
| An order | That same order | This is the URI of the current resource | `self` |
| An order | The orders collection containing it | This is the collection containing the current resource | `collection` |
| An order | The associated customer | This is the customer for the order | Extension relation if `related` is too generic |
| An order | The approval workflow | This is the entry point to the order approval workflow | Extension relation `approval` |
| A collection | The next page | This is the next item in the series | `next` |
| A collection | The previous page | This is the previous item in the series | `prev` |

Writing out the statement prevents overly generic or inverted names. For example, if an order representation points to a document describing orders, the right relation is `describedby`; if the documentation points to an order, the relation is `describes`.

Do not pick a name merely because it resembles the endpoint path. The `/orders/{id}/customer` endpoint could be advertised with `customer`, `related`, or an extension URI depending on the semantics the API commits to. The URL can change independently of the relation.

## 3. Prefer Standard Relations When Semantics Match

The IANA Link Relations Registry defines relations that can be reused across APIs. Spring HATEOAS provides constants in `IanaLinkRelations`.

Examples:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42", IanaLinkRelations.SELF);
Link collection = Link.of("/orders", IanaLinkRelations.COLLECTION);
Link next = Link.of("/orders?page=1", IanaLinkRelations.NEXT);
Link search = Link.of("/orders/search", IanaLinkRelations.SEARCH);
```

Guidelines when choosing standard relations:

- Use `self` for the URI identifying the context.
- Use `collection` when the target is actually the collection containing the context.
- Use `next`, `prev`, `first`, and `last` for the corresponding positions in a series.
- Use `search` for a search resource matching the registry semantics.
- Use `related` when the target is simply a related resource and no more specific relation fits.

Do not stretch a standard relation to fit an approximate meaning. For example, `item` denotes a member of a collection context; it is not a generic substitute for any single resource. When semantics do not match, choose a different relation or define an extension relation.

Registered relation names are specified as lowercase ASCII tokens and compared case-insensitively per RFC 8288. In responses, serialize them in lowercase to keep the vocabulary consistent.

## 4. When Do You Need an Extension Relation?

If IANA has no relation that expresses a domain-specific relationship accurately enough, the application can define an extension relation. Per RFC 8288, an extension relation must be a unique identifying URI and should belong to a domain controlled by the organization defining it.

Examples:

- `https://api.example.com/rels/customer`
- `https://api.example.com/rels/approval`
- `https://api.example.com/rels/line-items`

The relation URI identifies the relationship kind; the link's `href` attribute identifies the specific target resource.

In Spring HATEOAS:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link customer = Link.of(
        "/customers/customer-7",
        LinkRelation.of("https://api.example.com/rels/customer")
);

Link approval = Link.of(
        "/orders/order-42/approval",
        LinkRelation.of("https://api.example.com/rels/approval")
);
```

Do not invent a bare token like `approval` and treat it as a standard relation. `LinkRelation.of(...)` only creates a relation value in Java; it does not register that name with IANA. If a relation is an extension, use a URI per RFC 8288 or a CURIE form defined by a media type such as HAL.

Relation URIs should be stable, lowercase, and within a namespace controlled by your organization. Documentation at that URI can describe the context, target, semantics, and conditions under which the relation appears. Clients do not need to dereference that URI on every response; they can rely on API documentation or cached metadata.

## 5. Naming Conventions for Items and Collections

For a representation model, two names are typically needed:

- **Item relation**: the relation name when a single resource of that type is referenced.
- **Collection relation**: the relation name when a collection of that type is referenced.

A clear convention uses a singular noun for items and the collection form for lists:

| Resource type | Item relation | Collection relation |
|---|---|---|
| Order | `order` | `orders` |
| Customer | `customer` | `customers` |
| Line item | `line-item` | `line-items` |
| Invoice | `invoice` | `invoices` |

This is a design convention, not a requirement of HTTP or HAL. An API may use its own domain vocabulary as long as item and collection names are clear, stable, and unambiguous.

Adopt one consistent style across the entire API:

- Keep relation names short and meaningful in the business domain.
- Use lowercase for relation tokens; for extension URIs, prefer fully lowercase URIs.
- Do not put package names, Java class names, database table names, or internal codes into public relations.
- Avoid abbreviations understood only by the development team.
- Do not reuse one relation for two different meanings just because both happen to point to similar URLs.

For example, `line-items` describes a collection of order line items better than `details` if the API needs to distinguish line items from other detailed information. If a name requires numerous exceptions to explain, revisit the vocabulary.

## 6. Naming Relations for Embedded Resources with @Relation

Spring HATEOAS provides the `@Relation` annotation in the `org.springframework.hateoas.server.core` package. This annotation configures the relation used when embedding objects in HAL representations of `EntityModel` and `CollectionModel`.

Example:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(
        itemRelation = "order",
        collectionRelation = "orders"
)
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;
    private final BigDecimal total;

    public OrderModel(UUID id, String status, BigDecimal total) {
        this.id = id;
        this.status = status;
        this.total = total;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

You can use the `value` attribute as an alias for `itemRelation`:

```java
@Relation(value = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {
    // Representation properties.
}
```

When a collection of `OrderModel` instances is serialized, the collection relation can be used as the key under `_embedded.orders`. When an `OrderModel` object is embedded as an item, the item relation is `order`.

Collection example:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "order-42",
        "status": "PENDING"
      }
    ]
  }
}
```

Important point: `@Relation` controls the relation name inferred from a type when embedding objects. It does not change the relation of a link where code explicitly specifies `withRel(...)` or `Link.of(..., relation)`.

For example, the link below has an explicitly assigned relation:

```java
Link customer = Link.of(
        "/customers/customer-7",
        LinkRelation.of("https://api.example.com/rels/customer")
);
```

This link's name is not taken from `@Relation` on `CustomerModel`. To change the link relation, change the `LinkRelation` passed to the link itself.

## 7. LinkRelationProvider and Default Inference Rules

When Spring HATEOAS needs to infer a relation from a Java type, `LinkRelationProvider` supplies two values:

- `getItemResourceRelFor(Class<?>)`: relation for a single resource.
- `getCollectionResourceRelFor(Class<?>)`: relation for a collection.

In current Spring HATEOAS, the algorithm works as follows:

1. If the type carries `@Relation`, use the values declared in the annotation.
2. Without the annotation, use the simple class name with a lowercase initial letter for the item; the collection defaults to appending the `List` suffix.
3. If the Evo Inflector library is on the classpath, the collection relation is generated using the library's pluralization algorithm.
4. Controllers annotated with `@ExposesResourceFor` resolve relations via the resource type the controller exposes.

For example, an `OrderModel` type without `@Relation` may produce item relation `orderModel` and collection relation `orderModelList`. With Evo Inflector present, the collection name may be pluralized according to the library's rules.

This is why you should declare relations explicitly for public representations. Renaming a class or adding a pluralization dependency can alter inferred names. If clients already rely on the old name, that change becomes a breaking change.

You can inject the provider to inspect which relations are applied:

```java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;
import org.springframework.stereotype.Component;

@Component
public class RelationInspector {

    private final LinkRelationProvider provider;

    public RelationInspector(LinkRelationProvider provider) {
        this.provider = provider;
    }

    public void inspect() {
        LinkRelation item =
                provider.getItemResourceRelFor(OrderModel.class);

        LinkRelation collection =
                provider.getCollectionResourceRelFor(OrderModel.class);

        // With @Relation in the example above:
        // item = "order"
        // collection = "orders"
    }
}
```

`LinkRelationProvider` is registered in Spring HATEOAS hypermedia configuration. You can customize the algorithm by providing your own implementation as a Spring bean.

## 8. Creating a Custom Naming Policy with LinkRelationProvider

When a group of representations needs centralized naming rules, you can implement `LinkRelationProvider`. The current interface defines `getItemResourceRelFor`, `getCollectionResourceRelFor`, and `supports(LookupContext)`.

Example custom provider for invoices:

```java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;
import org.springframework.stereotype.Component;

@Component
public class InvoiceRelationProvider implements LinkRelationProvider {

    @Override
    public LinkRelation getItemResourceRelFor(Class<?> type) {
        return LinkRelation.of("invoice");
    }

    @Override
    public LinkRelation getCollectionResourceRelFor(Class<?> type) {
        return LinkRelation.of("invoices");
    }

    @Override
    public boolean supports(LookupContext context) {
        return context.handlesType(InvoiceModel.class);
    }
}
```

`supports(...)` indicates which types this provider handles. `DelegatingLinkRelationProvider` uses the lookup context to select the matching implementation; normal application code does not need to call `supports(...)` directly.

This example merely illustrates a naming policy replacing annotations on `InvoiceModel`. Avoid having both a custom provider and `@Relation` compete for naming the same type. Establish one authoritative source per model group so results do not depend on provider ordering.

In the example, `invoice` and `invoices` are short names from the application vocabulary. When serializing to HAL, configure a `CurieProvider` to namespace non-IANA relations (for instance into `acme:invoice` and `acme:invoices`), or have the provider return appropriate extension relation URIs. Do not treat self-defined tokens as IANA standard relations.

A custom provider fits when an organization enforces a shared convention—for instance, all models in a Billing bounded context use a dedicated vocabulary. If only one or two models need custom names, `@Relation` is usually simpler and easier to maintain.

## 9. Linking a Controller to a Domain Type with @ExposesResourceFor

Controllers are often organized around the domain type they expose. `@ExposesResourceFor` declares the resource type that a controller represents:

```java
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
@ExposesResourceFor(Order.class)
public class OrderController {
    // Order collection and item endpoints.
}
```

When `LinkRelationProvider` looks up relations by controller class, Spring HATEOAS can delegate the lookup to the declared domain type. This is useful with `EntityLinks` and controller-based link-building APIs.

However, the controller class, domain entity, and representation DTO may be three distinct types. If HAL embeds `OrderModel`, place the relation on `OrderModel` or configure a provider that handles that exact type. Do not rely on the controller name to determine relations for every representation.

## 10. Using CURIEs to Advertise Extension Relations in HAL

HAL supports CURIEs (Compact URIs) to shorten extension relation URIs. A CURIE consists of a prefix and a short name; the response must advertise a `curies` link so clients can expand that name back into the full URI.

For example, the full relation URI:

```text
https://api.example.com/rels/approval
```

can be serialized as `acme:approval` if the `acme` prefix maps to the URI template `https://api.example.com/rels/{rel}`.

Spring HATEOAS provides `DefaultCurieProvider`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
public class HalRelationConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "acme",
                UriTemplate.of("https://api.example.com/rels/{rel}")
        );
    }
}
```

When a `CurieProvider` is configured, Spring HATEOAS can add the `curies` link to HAL responses and apply the prefix to extension relations. Standard IANA relations keep their plain form, such as `self`, `next`, or `collection`.

This rule also applies to item and collection relations supplied by `@Relation` or `LinkRelationProvider`. For example, `order` and `orders` can be serialized as `acme:order` and `acme:orders` if they are not IANA relations and `CurieProvider` uses the `acme` prefix.

Example response:

```json
{
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "acme:approval": {
      "href": "/orders/order-42/approval"
    }
  }
}
```

Spring HATEOAS currently supports one `CurieProvider` per application scope. Therefore, choose a prefix and URI template broad enough for your API's extension vocabulary. The prefix is part of the representation clients parse, so it must remain stable too.

A CURIE is a shorthand mechanism in HAL; it does not change the semantics of the underlying relation URI, nor does it create a new IANA relation.

## 11. Distinguishing Link Relations from Property Names and Affordances

Three kinds of names are frequently confused:

| Component | Role | Example |
|---|---|---|
| JSON property | Data field name in the representation | `status`, `total` |
| Link relation | Meaning of the link between context and target | `self`, `acme:approval` |
| Affordance/template name | Name of an action or form the client can execute | `cancel`, `updateOrder` |

For example, an order might have a `status` field, an `acme:approval` link relation, and a `cancel` affordance. These three names are not interchangeable.

The `acme:approval` relation states that the target relates to the approval workflow. An affordance can describe the HTTP method, inputs, and outputs for submitting to that target. In HAL-FORMS, template names can be inferred from controller methods or set explicitly using the affordances API.

Do not cram a full action description into a relation like `postCancelOrderWithReason`. Keep relations concise and focused on the relationship; use affordances and appropriate metadata to describe how to interact.

## 12. Keeping Relations Stable as the API Evolves

Once clients depend on a relation, treat it as a public identifier:

- Do not rename `orders` to `orderList` just because you refactored a class name.
- Do not change a relation from "collection containing items" to "collection with related items" without assessing client impact.
- Do not reuse an old relation URI for new semantics.
- Keep extension URIs under your organization's control and maintain documentation describing them.
- If the vocabulary must change, allow a transition period so clients have time to adopt the new relation.
- Do not translate relations based on `Accept-Language`; relation names are machine-readable identifiers, while `title` can be localized.

Relations should preserve stable semantics even when URLs, controllers, services, databases, or DTO names change. This is a core benefit of hypermedia: clients rely on advertised relationships rather than internal implementation structure.

## 13. Testing Relation Naming

Verify both the relations returned by providers and the final HAL JSON output.

Testing item and collection relations:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;

@SpringBootTest
class RelationNamingTest {

    @Autowired
    private LinkRelationProvider provider;

    @Test
    void exposesStableOrderRelations() {
        assertThat(provider.getItemResourceRelFor(OrderModel.class))
                .isEqualTo(LinkRelation.of("order"));

        assertThat(provider.getCollectionResourceRelFor(OrderModel.class))
                .isEqualTo(LinkRelation.of("orders"));
    }
}
```

This example tests inside a Spring test context containing the `LinkRelationProvider` bean. For plain JUnit tests without a Spring context, instantiate the specific implementation or supply an appropriate test configuration.

Testing the HAL response:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._links.self.href").exists());
```

If the API uses CURIEs, verify both the prefix mapping and shortened relations:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.curies.name").value("acme"))
    .andExpect(jsonPath("$._links['acme:approval'].href").exists());
```

Additional tests to include:

1. Item and collection relations conform to the naming policy.
2. Renaming a Java class does not change public relations when explicitly configured.
3. Relations assigned via `withRel(...)` are not confused with `@Relation`.
4. Empty collections still retain the expected relation when the model provides a fallback type.
5. Extension relations serialize properly as URIs or CURIEs.
6. CURIE prefixes are advertised with a valid URI template.
7. Standard IANA relations keep their standard names.
8. No two distinct domain concepts share the same relation name.

## 14. Common Mistakes

**Using class names as public relations.** Renaming a DTO can break the relation. Declare `@Relation` or an explicit naming provider.

**Specifying the item relation while forgetting the collection relation.** Collections may fall back to an inferred name like `orderModelList`. Declare both whenever the API exposes both items and collections.

**Confusing `@Relation` with `withRel(...)`.** The annotation configures relations inferred for embedded models; `withRel(...)` sets the relation of a specific link.

**Using standard relations when semantics do not match.** Clients may misinterpret the target. Pick an accurate IANA relation or an extension URI.

**Using arbitrary bare tokens for extension relations in HAL.** A token does not become a standard relation on its own. Use extension URIs and CURIEs when shorthand is needed.

**Letting Evo Inflector decide the contract untested.** Adding or removing a dependency can alter pluralization. Declare collection relations explicitly when names are part of the public contract.

**Registering an overly broad custom provider.** The provider might intercept unexpected types. Restrict `supports(...)` to the intended model group.

**Using the same relation for multiple meanings.** Clients cannot distinguish targets semantically. Create distinct vocabulary entries for each distinct relationship.

**Changing relations without considering existing clients.** Relation names are part of the public contract. Plan compatibility before changing them.

## 15. Design Principles

- Write out the `context → target` relationship clearly before choosing a name.
- Prefer IANA relations when semantics match accurately.
- Use organization-controlled extension URIs when a relationship carries domain-specific meaning.
- Keep relations concise, clear, consistent, and independent of class or endpoint names.
- Choose a clear item/collection convention, such as `order` and `orders`.
- Use `@Relation` to name items and collections for representation models.
- Use `LinkRelationProvider` when centralized rules are needed across multiple types.
- Use `@ExposesResourceFor` to connect a controller to the domain type it exposes.
- Use CURIEs to shorten extension relation URIs in HAL.
- Distinguish relations from JSON properties, URLs, HTTP methods, and affordance names.
- Test serialized relations as part of the API contract.

## Conclusion

Relation naming determines how clients understand the relationship between the current resource and a target. Choose names based on semantics, prefer IANA relations when appropriate, and use extension URIs for domain-specific vocabularies. Spring HATEOAS supports naming embedded relations with `@Relation`, applying centralized policies with `LinkRelationProvider`, and shortening extension URIs with `CurieProvider`. Keep relations stable, decouple them from class and endpoint names, and verify actual HAL JSON output to protect the hypermedia contract.

## References

- [Spring HATEOAS Reference – Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations)
- [Spring HATEOAS Reference – LinkRelationProvider](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-relation-provider)
- [Spring HATEOAS Reference – CurieProvider](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal.curie-provider)
- [Spring HATEOAS API – @Relation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html)
- [Spring HATEOAS API – LinkRelationProvider](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkRelationProvider.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
