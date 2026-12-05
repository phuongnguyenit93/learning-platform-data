# Registering Relations

In a hypermedia-driven REST API, a link relation tells clients what kind of resource or capability a link leads to relative to the current representation. For example, an order may advertise the `customer` relation to its customer, `payments` to its payments, or `cancel` to a cancellation action. Relation names are part of the public contract: clients rely on them to find the right links without knowing the server's internal routes.

Spring HATEOAS supports standard relations via `IanaLinkRelations` while also allowing custom relations via `LinkRelation`. When a relation is tied to a resource type, an application can declare names with `@Relation` or register centralized rules via `LinkRelationProvider`. For HAL, `CurieProvider` renders long relation URIs using a short prefix while preserving the full identifier for clients.

This lesson explains how to choose and define custom relations, how to use `LinkRelation.of()`, `@Relation`, and `LinkRelationProvider`, how to register a provider as a Spring bean, how to configure CURIEs in HAL, and how to test relations in responses.

## 1. Relations Describe Link Semantics

A link has two core parts:

- **Href**: the URI or URI template that the client can follow.
- **Relation**: the meaning of the relationship between the current resource and the link target.

Example of an order with a link to its customer:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    },
    "customer": {
      "href": "/customers/CUS-7"
    }
  }
}
~~~

The `customer` relation tells the client that the link points to the order's customer. The client does not need to derive a URL from `customerId` or manually concatenate `/customers/{id}`.

A relation does not describe the response format. It describes the relationship or navigation semantics. A media type such as `application/hal+json` determines how links are represented in JSON.

In Spring HATEOAS, relations are represented by the `LinkRelation` type. This type allows using relations as values with clear semantics rather than passing arbitrary strings everywhere.

## 2. Standard Relations vs. Custom Relations

RFC 8288 distinguishes two groups of relations:

| Group | Identification | When to Use |
|---|---|---|
| Registered relation | Registered token name, e.g., `self`, `next`, `edit` | When the semantics already exist in the IANA Link Relation Registry |
| Extension relation | Unique URI defined by the application | When the API needs custom semantics with no matching standard relation |

Before creating a new relation, check the IANA registry. If a matching standard relation already exists, use it rather than inventing a similar name.

For custom relations, RFC 8288 specifies that an extension relation type is a unique URI. The URI should be controlled by the organization defining the relation and should consistently use lowercase. The URI may point to documentation describing the semantics, though clients should not automatically fetch that URI merely because they see the relation.

For example, an API may define:

~~~text
https://api.example.com/rels/customer
https://api.example.com/rels/payments
https://api.example.com/rels/cancel
~~~

These URIs clearly distinguish relationships in the API contract. They are not data endpoints that must be called; they are identifiers for relation semantics.

You do not need to submit an IANA registration request for every internal application relation. Only go through the IANA registration process if you intend to propose a broadly shared relation with stable semantics and public specification documentation.

## 3. Creating Custom Relations Directly with LinkRelation.of()

When a relation is used only for a specific link, you can create it directly with `LinkRelation.of(...)`.

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link payments = Link.of(
    "/orders/ORD-42/payments",
    LinkRelation.of("https://api.example.com/rels/payments")
);
~~~

`LinkRelation.of()` creates a relation value from a non-empty string. It does not register the relation with IANA, store global configuration, or construct a target URI. It simply supplies the relation for the link being built.

If a custom relation is used multiple times, declare it as a constant to prevent spelling discrepancies:

~~~java
public final class ApiRelations {

    private ApiRelations() {
    }

    public static final LinkRelation PAYMENTS =
        LinkRelation.of("https://api.example.com/rels/payments");

    public static final LinkRelation CANCEL =
        LinkRelation.of("https://api.example.com/rels/cancel");
}
~~~

Usage:

~~~java
Link paymentLink = Link.of(
    "/orders/ORD-42/payments",
    ApiRelations.PAYMENTS
);

Link cancelLink = Link.of(
    "/orders/ORD-42/cancellation",
    ApiRelations.CANCEL
);
~~~

This approach fits relations for actions or specific links without depending on Java class names. If a relation is derived from a resource type and used across multiple collections or embedded representations, consider `@Relation` or `LinkRelationProvider`.

## 4. Using @Relation to Name Items and Collections

When a relation is tied to a representation type, Spring HATEOAS lets you declare item and collection names via the `@Relation` annotation in the `org.springframework.hateoas.server.core` package.

Example:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(
    itemRelation = "https://api.example.com/rels/order",
    collectionRelation = "https://api.example.com/rels/orders"
)
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

The two attributes serve different roles:

- `itemRelation`: the relation used when referencing a single resource.
- `collectionRelation`: the relation used when referencing a collection of that resource type.

The `value` attribute is an alias for `itemRelation`. If you want to declare the item name concisely, you can write:

~~~java
@Relation(
    value = "https://api.example.com/rels/order",
    collectionRelation = "https://api.example.com/rels/orders"
)
public record OrderRepresentation(
    UUID id,
    String status
) {}
~~~

Explicitly declaring both names avoids relying on pluralization inference rules. This is especially useful when domain names have irregular plurals or when public relations do not match Java class names.

### 4.1. How Relations Affect _embedded

When serializing collections to HAL, Spring HATEOAS uses the collection relation to name the key inside `_embedded`.

Example:

~~~java
List<OrderRepresentation> orders = service.findSummaries();

CollectionModel<OrderRepresentation> model =
    CollectionModel.of(orders);
~~~

With the CURIE configuration shown later, the response may look like:

~~~json
{
  "_embedded": {
    "acme:orders": [
      {
        "id": "ORD-42",
        "status": "PROCESSING"
      },
      {
        "id": "ORD-43",
        "status": "DELIVERED"
      }
    ]
  }
}
~~~

Without CURIEs, the full relation URI is used according to the media type's rules. The item relation is used when a single resource appears in a context requiring an item name, such as in a preview or corresponding embedded representation.

`@Relation` controls the relation names for a resource type. It does not rename JSON fields such as `id`, `status`, or `total`; field naming is handled by Jackson and serialization configuration.

## 5. Default Rules of LinkRelationProvider

Spring HATEOAS encapsulates mapping Java types to relations in the `LinkRelationProvider` interface. The interface provides two lookup methods:

~~~java
LinkRelation getItemResourceRelFor(Class<?> type);

LinkRelation getCollectionResourceRelFor(Class<?> type);
~~~

The default mechanism resolves relations in roughly this order:

1. If the type is annotated with `@Relation`, use the annotation values.
2. Otherwise, the default item name is derived from the class name with a lowercased initial letter; the default collection name may be formed by appending `List`.
3. If the EVO Inflector library is on the classpath, Spring HATEOAS can use English pluralization rules to generate the collection relation.
4. For controllers annotated with `@ExposesResourceFor`, relations can be resolved based on the resource type exposed by the controller.

For example, without the annotation, an `OrderRepresentation` type may produce an item relation based on the type name and a collection relation using the default rule. That output is convenient for prototypes, but not always suitable for a public contract.

If a class is renamed from `OrderRepresentation` to `OrderSummary`, the default relation could change accordingly. Because relations are part of the contract consumed by clients, declare them explicitly whenever names must remain stable across refactors.

## 6. When Is a Custom LinkRelationProvider Needed?

`@Relation` is appropriate when each resource type has a fixed pair of names. `LinkRelationProvider` is more suitable when mapping rules need to be centralized or computed per resource type.

Situations where a custom provider is commonly needed:

- Multiple Java types share relation naming conventions by module or bounded context.
- Relation names come from system metadata.
- Compatibility rules exist for a legacy API contract.
- You want separate item and collection relation mappings for a group of types.
- You want to decouple public relation names from class names and DTO annotations.

A provider only determines the relation for a resource type. It does not build `href`s, fetch data, or determine HTTP methods. URI construction remains the responsibility of link builders, controllers, or assemblers.

Spring HATEOAS includes built-in providers such as `AnnotationLinkRelationProvider`, `DefaultLinkRelationProvider`, `EvoInflectorLinkRelationProvider`, and `ControllerLinkRelationProvider`. Providers are selected using `LookupContext` to determine the lookup kind and resource type.

## 7. Implementing a Custom LinkRelationProvider

For example, suppose an application has a `ShipmentRepresentation` type and wants fixed relations for a single shipment and a shipment collection.

~~~java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;
import org.springframework.stereotype.Component;

@Component
public class ShipmentRelationProvider
        implements LinkRelationProvider {

    private static final LinkRelation SHIPMENT =
        LinkRelation.of("https://api.example.com/rels/shipment");

    private static final LinkRelation SHIPMENTS =
        LinkRelation.of("https://api.example.com/rels/shipments");

    @Override
    public boolean supports(LinkRelationProvider.LookupContext context) {
        return context.handlesType(ShipmentRepresentation.class);
    }

    @Override
    public LinkRelation getItemResourceRelFor(Class<?> type) {
        return SHIPMENT;
    }

    @Override
    public LinkRelation getCollectionResourceRelFor(Class<?> type) {
        return SHIPMENTS;
    }
}
~~~

`supports(...)` indicates which types this provider handles. This example only accepts `ShipmentRepresentation`; other types are handled by other matching providers.

`LookupContext` can represent an item lookup, a collection lookup, or both:

~~~java
LinkRelationProvider.LookupContext.forItemResourceRelLookup(
    ShipmentRepresentation.class
);

LinkRelationProvider.LookupContext.forCollectionResourceRelLookup(
    ShipmentRepresentation.class
);

LinkRelationProvider.LookupContext.forType(
    ShipmentRepresentation.class
);
~~~

In the implementation, `context.handlesType(...)` helps narrow the provider's scope. Avoid returning `true` for every type if the provider only understands a subset of resources, as doing so can shadow default providers or other specialized providers.

If multiple providers return `true` for the same `LookupContext`, selection depends on provider ordering in the registry. Avoid overlapping scopes among custom providers; if precedence is required, declare appropriate ordering with `Ordered` or `@Order` and verify the outcome in the `ApplicationContext`.

The methods retrieving item and collection relations are invoked after the provider is selected. Therefore, each method must return the exact relation for the type the provider handles.

The resource type handled by the provider must be an actual class in the application, for example:

~~~java
import java.util.UUID;

public record ShipmentRepresentation(
    UUID id,
    String status
) {}
~~~

## 8. Registering a Provider as a Spring Bean

When hypermedia support is enabled, Spring HATEOAS automatically registers a delegating `LinkRelationProvider`. This mechanism aggregates providers present in the `ApplicationContext` and selects the matching implementation based on `supports(LookupContext)`.

In a Spring MVC application with explicit configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;

@Configuration
@EnableHypermediaSupport(
    type = EnableHypermediaSupport.HypermediaType.HAL
)
public class HypermediaConfiguration {
}
~~~

A custom provider simply needs to be registered as a Spring bean, either using `@Component` as shown earlier or declared with `@Bean`:

~~~java
@Bean
ShipmentRelationProvider shipmentRelationProvider() {
    return new ShipmentRelationProvider();
}
~~~

Do not register an additional catch-all provider that replaces the delegation mechanism created by Spring HATEOAS. Let the default infrastructure aggregate providers and only register custom implementations for the types they actually handle.

With Spring Boot, which already provides auto-configuration for Spring HATEOAS, check existing configuration before manually adding `@EnableHypermediaSupport`. The goal is a consistent hypermedia infrastructure in the `ApplicationContext`, without duplicate converters or configuration.

## 9. Using LinkRelationProvider in Code

You can inject `LinkRelationProvider` to look up relations by resource type instead of hardcoding relation names:

~~~java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;
import org.springframework.stereotype.Component;

@Component
public class RelationLookup {

    private final LinkRelationProvider relations;

    public RelationLookup(LinkRelationProvider relations) {
        this.relations = relations;
    }

    public LinkRelation shipmentItemRelation() {
        return relations.getItemResourceRelFor(
            ShipmentRepresentation.class
        );
    }

    public LinkRelation shipmentCollectionRelation() {
        return relations.getCollectionResourceRelFor(
            ShipmentRepresentation.class
        );
    }
}
~~~

The result can be used to create a link:

~~~java
Link shipmentLink = Link.of(
    "/shipments/SHP-42",
    relationLookup.shipmentItemRelation()
);
~~~

In practice, assemblers or representation-building components are usually the consumers of the relation provider. This example separates the lookup to highlight that the provider returns the relation, while the link still needs an `href` determined by the application.

## 10. Controller Relations with @ExposesResourceFor

If you want to look up relations based on a controller class, Spring HATEOAS supports `@ExposesResourceFor`. This annotation declares the resource type managed by the controller.

~~~java
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.RequestMapping;

@Controller
@ExposesResourceFor(ShipmentRepresentation.class)
@RequestMapping("/shipments")
public class ShipmentController {
    // Handlers for shipment collection and item
}
~~~

When a controller is marked with this annotation, `ControllerLinkRelationProvider` can map the controller to the relations of the resource type the controller exposes. For example, when resolving relations for `ShipmentController.class`, the infrastructure can use the metadata of `ShipmentRepresentation.class`.

This is useful when link-building code operates on controller classes while relations are managed per representation type. Ensure the controller genuinely represents the declared type; do not bind a controller handling multiple unrelated resources to a single type if their semantics differ.

## 11. Using CURIEs to Shorten Custom Relations in HAL

Extension relations are URIs, so repeating full URIs in every relation key would make HAL JSON verbose and hard to read. HAL supports CURIEs (Compact URI Expressions) to represent relation URIs with a prefix.

For example, the CURIE `acme` maps to the template:

~~~text
https://api.example.com/rels/{rel}
~~~

The full relation:

~~~text
https://api.example.com/rels/orders
~~~

can be represented concisely as:

~~~text
acme:orders
~~~

In Spring HATEOAS, you can register a `CurieProvider`:

~~~java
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
            UriTemplate.of(
                "https://api.example.com/rels/{rel}"
            )
        );
    }
}
~~~

When serializing HAL, Spring HATEOAS automatically adds the `curies` link so clients know how to expand the prefix. Example:

~~~json
{
  "_links": {
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "acme:payments": {
      "href": "/orders/ORD-42/payments"
    }
  }
}
~~~

Clients can resolve `acme:payments` using the CURIE declared in the same response. A CURIE is not a new relation and does not change the semantics of the original relation URI; it is simply a compact form supported by the media type.

Spring HATEOAS allows only one `CurieProvider` per application scope. If the application needs multiple prefixes, use the constructor accepting a CURIE map rather than registering multiple `CurieProvider` beans.

## 12. Combining @Relation with CURIEs

You can use full URIs inside `@Relation` and let `CurieProvider` convert them into compact names during HAL serialization.

~~~java
@Relation(
    itemRelation = "https://api.example.com/rels/order",
    collectionRelation = "https://api.example.com/rels/orders"
)
public record OrderRepresentation(
    UUID id,
    String status
) {}
~~~

When a collection is serialized, the embedded key can be `acme:orders`. When a link uses the item relation, it can appear under the name `acme:order`.

Example representation:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders"
    },
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    }
  },
  "_embedded": {
    "acme:orders": [
      {
        "id": "ORD-42",
        "status": "PROCESSING"
      }
    ]
  }
}
~~~

This approach preserves full relation URIs in the application's metadata while sending more compact JSON to clients. Clients can still resolve the relations via the CURIE.

Do not use a CURIE prefix without publishing its mapping in the response. A client that only sees `acme:orders` without a `curies` declaration will not have enough information to expand the relation.

## 13. Choosing the Right Mechanism for Each Need

These mechanisms are used for different scopes:

| Need | Appropriate Mechanism | Scope |
|---|---|---|
| A specific link with its own relation | `LinkRelation.of(...)` | Individual link or reusable constant |
| A representation type with fixed item/collection rels | `@Relation` | Single Java type |
| Centralized or resource-type-based relation mapping rules | `LinkRelationProvider` | Group of types or application-wide |
| Shortening relation URIs in HAL | `CurieProvider` | HAL serialization in application scope |

You do not need to create a custom provider just to change one relation on a single link. Conversely, avoid scattering relation URI strings across many assemblers if the same rule applies to multiple resource types.

A maintainable approach is to start with `@Relation` for representation types with fixed names. Introduce `LinkRelationProvider` only when rules need to be centralized or depend on resource types. Add `CurieProvider` when the API uses HAL and you want to shorten extension relation URIs.

## 14. Testing Relation Providers

You can unit-test a custom provider in isolation to verify that it only accepts the intended types and returns the expected item/collection relations.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider.LookupContext;

import static org.assertj.core.api.Assertions.assertThat;

class ShipmentRelationProviderTest {

    private final ShipmentRelationProvider provider =
        new ShipmentRelationProvider();

    @Test
    void supportsShipmentRepresentationOnly() {
        assertThat(provider.supports(
            LookupContext.forItemResourceRelLookup(
                ShipmentRepresentation.class
            )
        )).isTrue();

        assertThat(provider.supports(
            LookupContext.forType(OrderRepresentation.class)
        )).isFalse();
    }

    @Test
    void returnsItemAndCollectionRelations() {
        assertThat(provider.getItemResourceRelFor(
            ShipmentRepresentation.class
        )).isEqualTo(
            LinkRelation.of("https://api.example.com/rels/shipment")
        );

        assertThat(provider.getCollectionResourceRelFor(
            ShipmentRepresentation.class
        )).isEqualTo(
            LinkRelation.of("https://api.example.com/rels/shipments")
        );
    }
}
~~~

This test checks the provider's logic. It does not prove that Spring discovered the bean or that the HAL serializer used those relations. Therefore, add integration tests through the `ApplicationContext` or `MockMvc`.

## 15. Testing Relations in HAL JSON

Integration tests should verify both the CURIE and the relations used in `_embedded` or `_links`.

Example:

~~~java
import org.springframework.hateoas.MediaTypes;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.curies.name").value("acme"))
    .andExpect(jsonPath("$._embedded['acme:orders']").isArray());
~~~

If an endpoint publishes a dedicated custom link, check that relation as well:

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._links['acme:payments'].href"
    ).exists());
~~~

These tests assume:

- The endpoint actually returns HAL JSON.
- The CURIE provider is registered.
- The relation URI falls under the base URI of the `acme` CURIE.
- Fixtures provide the corresponding collection or link.

If the response does not contain the expected relations, inspect in order: the Java type being serialized, the `@Relation` annotation, whether the provider is registered as a bean, the `supports(...)` result, and the CURIE configuration.

## 16. Common Mistakes When Registering Relations

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using a standard relation for custom semantics | Clients may misinterpret the capability or resource type | Use an extension relation URI |
| Creating custom relations with un-namespaced short strings | Easy name collisions with other APIs and lacks global identity | Use a URI under your organization's control |
| Declaring only `itemRelation` and forgetting `collectionRelation` | Collection relation falls back to default rules | Declare both if the contract needs stable names |
| Renaming a class while relying on default relations | Public relations may change with the class name | Use `@Relation` or a provider |
| Provider accepts every `LookupContext` | May shadow default providers or other providers | Restrict scope via `supports(...)` |
| Using a provider for a single action link | Creates unnecessary abstraction | Use `LinkRelation.of(...)` |
| Confusing `@Relation` with JSON field names | Changes relation without changing fields or vice versa | Use Jackson for fields, `@Relation` for relations |
| Using CURIEs without emitting the `curies` link | Clients cannot expand prefixes | Register `CurieProvider` and test the response |
| Registering multiple `CurieProvider` beans | Ambiguous or invalid HAL configuration | Use one provider with a map of multiple prefixes if needed |
| Treating a relation as access permission | Clients may follow the link, yet the server must still reject | Enforce authentication and authorization at the endpoint |

## 17. Workflow for Designing and Registering Custom Relations

When adding a new relation to an API, proceed in this order:

1. Define the exact semantics of the relationship between the current resource and the link target.
2. Check the IANA registry to see if an appropriate standard relation already exists.
3. If an extension relation is needed, create a stable URI controlled by your organization.
4. Choose `LinkRelation.of()` for individual links, `@Relation` for representation types, or `LinkRelationProvider` for centralized rules.
5. If using a provider, ensure it only accepts the resource types it actually manages.
6. Register the provider as a Spring bean and enable the appropriate hypermedia infrastructure.
7. If using HAL, configure a `CurieProvider` when you want to shorten extension relation URIs.
8. Test item relations, collection relations, CURIEs, and the `_links`/`_embedded` structure.
9. Document the relation as part of the API contract and keep its semantics stable across versions.

Custom relations allow an API to express domain-specific relationships not covered by the IANA set. Spring HATEOAS offers multiple levels of declaration: from a `LinkRelation` for a specific link, `@Relation` for a representation type, to `LinkRelationProvider` for application-wide rules. When relations are identified by stable URIs, optionally shortened with CURIEs in HAL, and tested as part of the public contract, clients can navigate by semantics rather than depending on class names or internal routes.

## References

- [Spring HATEOAS Reference Documentation – Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [LinkRelationProvider API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkRelationProvider.html)
- [LinkRelationProvider.LookupContext API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkRelationProvider.LookupContext.html)
- [Relation Annotation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html)
- [DelegatingLinkRelationProvider API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/DelegatingLinkRelationProvider.html)
- [CurieProvider API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/CurieProvider.html)
- [DefaultCurieProvider API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/DefaultCurieProvider.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
