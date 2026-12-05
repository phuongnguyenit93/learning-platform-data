# String-Based Relations

In Spring HATEOAS, a link (`Link`) consists of a target URI (`href`) and a link relation (`rel`). The relation specifies how the current resource is related to the target resource. Spring represents the relation value using the `LinkRelation` type, a string-based abstraction. This allows applications to use standard relations such as `self`, `next`, `collection`, or define custom business-specific relations.

You can pass a string directly into the link creation API, such as `withRel("orders")`, or create a `LinkRelation` instance with `LinkRelation.of("orders")`. Both attach the relation to the link; using `LinkRelation` is clearer when you need to pass, compare, or reuse relations across multiple components.

This lesson belongs to the **LinkRelation** chapter of the **SPRING_HATEOAS** module, focusing on using string-based relations, distinguishing IANA standard relations from extension relations, naming rules, inspecting relations, and publishing custom relations in HAL.

After this lesson, you will be able to:

- Explain `LinkRelation` and the role of a relation in a `Link`.
- Create relations from strings using `LinkRelation.of(...)` and `LinkRelation.manyOf(...)`.
- Use the `String` and `LinkRelation` overloads of `Link`.
- Choose standard relations from `IanaLinkRelations`.
- Design custom relations with stable semantics compatible with Web Linking.
- Use CURIEs to represent custom URI relations more compactly in HAL.
- Test relations semantically instead of relying on ordering or hardcoded URLs.

## 1. A Relation Describes the Relationship Between Two Resources

A link is not just a URL address. It describes a relationship from the resource currently being represented to a target resource. For example, in an order representation:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    },
    "customer": {
      "href": "https://api.example.com/customers/7"
    },
    "https://api.example.com/rels/cancel": {
      "href": "https://api.example.com/orders/42/cancellation"
    }
  }
}
```

The relations carry different meanings:

- `self`: link pointing to the order currently being represented.
- `orders`: link to the orders collection.
- `customer`: link to the related customer.
- `https://api.example.com/rels/cancel`: extension relation identifying the target of the cancel operation according to the API contract.

`href` answers the question "where do I go?", while `rel` answers "how does that target relate to the current resource?". Clients should look up links by relation, then follow the `href` provided by the server. This reduces coupling to URL structures and allows the server to change paths without breaking how clients discover resources.

A relation by itself does not describe the entire HTTP request. For example, `cancel` tells the client the link's meaning, but does not specify whether the request uses `POST` or `DELETE`, or what payload is required. If the client needs metadata about the HTTP method and input fields, use affordances or an appropriate media type.

## 2. LinkRelation as the String-Based Relation Type

`LinkRelation` resides in the `org.springframework.hateoas` package. It is an interface representing a link relation type. It provides factory methods to create relations from strings and methods to read or compare their values.

```java
import org.springframework.hateoas.LinkRelation;

LinkRelation orders = LinkRelation.of("orders");

String relationValue = orders.value();
System.out.println(relationValue); // orders
```

`LinkRelation.of(...)` requires a non-null, non-empty value. This type gives relations a distinct name and type in method signatures, instead of passing an undifferentiated `String` alongside other strings such as URIs, status names, or messages.

`LinkRelation` is an abstraction used in the Java model; during serialization, the serializer writes the relation value into the corresponding hypermedia format. In HAL, the relation name typically becomes a key inside `_links`.

### Commonly Used Methods

| API | Role |
|---|---|
| `LinkRelation.of(String)` | Creates a relation from a string. |
| `LinkRelation.manyOf(String...)` | Creates an iterable of relations from multiple strings. |
| `value()` | Returns the string representation of the relation. |
| `isSameAs(LinkRelation)` | Compares relation values independently of concrete implementation. |
| `map(Function<String, String>)` | Creates a new relation from a string transformation; IANA relations are not transformed in the same way. |

Example of creating multiple relations:

```java
import org.springframework.hateoas.LinkRelation;

Iterable<LinkRelation> relations = LinkRelation.manyOf(
        "orders", "customer", "cancel");

for (LinkRelation relation : relations) {
    System.out.println(relation.value());
}
```

`manyOf` is useful when you need to pass multiple relations to an API that accepts a collection of relations. When creating a single link, `LinkRelation.of(...)` is sufficient.

## 3. Passing Strings Directly to Link

Spring HATEOAS provides `String` overloads for quick link creation:

```java
import org.springframework.hateoas.Link;

Link ordersLink = Link.of("/orders", "orders");

Link customerLink = Link.of("/customers/7")
        .withRel("customer");
```

Both approaches create a link with the same meaning: a target URI and its corresponding relation. `Link.of(href)` without a relation defaults to the `self` relation.

If you already have a `LinkRelation`, you can pass it directly:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

LinkRelation relation = LinkRelation.of("customer");
Link customerLink = Link.of("/customers/7", relation);

Link sameMeaning = Link.of("/customers/7")
        .withRel(relation);
```

`Link` is immutable. Methods like `withRel(...)`, `withHref(...)`, and `withTitle(...)` return a new `Link` with the updated attribute without mutating the original object. You can leverage the fluent API to construct links:

```java
Link helpLink = Link.of("/docs/orders")
        .withRel("help")
        .withTitle("Order guide")
        .withType("text/html");
```

## 4. Reading and Comparing Relations

When retrieving the relation from a link, `getRel()` returns a `LinkRelation`, not a `String`:

```java
Link link = Link.of("/orders", "orders");

LinkRelation relation = link.getRel();
String value = relation.value();
```

To compare two relations, use `isSameAs(...)` to express intent clearly:

```java
LinkRelation actual = link.getRel();
LinkRelation expected = LinkRelation.of("orders");

if (actual.isSameAs(expected)) {
    // This is the orders relation.
}
```

`isSameAs` compares the string values of two relations without requiring them to be created from the same implementation. For compatibility with standard relations, use `IanaLinkRelations` constants instead of manually constructing a matching string.

RFC 8288 specifies that relation types are compared case-insensitively. However, you should not rely on a Java API normalizing every casing automatically. Use standard relation names in lowercase and keep custom URI relations consistently lowercase across the entire application.

The hypermedia model also lets you look up links by relation:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.Link;

EntityModel<OrderResponse> model = EntityModel.of(orderResponse);
model.add(Link.of("/orders/42", "self"));
model.add(Link.of("/orders/42/cancellation", "cancel"));

boolean canCancel = model.hasLink("cancel");

model.getLink(LinkRelation.of("cancel"))
        .ifPresent(cancelLink -> System.out.println(cancelLink.getHref()));
```

In an application, the presence of the `cancel` link can drive whether a cancel button is displayed. However, the server must still check permissions and state when handling the request. A relation only describes capabilities advertised in the representation.

## 5. Prefer Standard Relations from IANA

IANA maintains a registry of standardized link relations. Spring HATEOAS provides `IanaLinkRelations` to reference these values as `LinkRelation` constants.

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42", IanaLinkRelations.SELF);
Link next = Link.of("/orders?page=1", IanaLinkRelations.NEXT);
Link collection = Link.of("/orders", IanaLinkRelations.COLLECTION);
```

Some common standard relations:

| Spring Constant | Relation Value | General Meaning |
|---|---|---|
| `SELF` | `self` | The current resource. |
| `COLLECTION` | `collection` | A collection containing or related to the current resource. |
| `ITEM` | `item` | An item within a collection. |
| `NEXT` | `next` | The next page or item. |
| `PREV` | `prev` | The previous page or item. |
| `FIRST` | `first` | The first page. |
| `LAST` | `last` | The last page. |
| `EDIT` | `edit` | A target that can be used to edit the current resource. |
| `HELP` | `help` | Help documentation for the resource or operation. |

You can check whether a relation belongs to the IANA set known by Spring:

```java
boolean registered = IanaLinkRelations.isIanaRel(link.getRel());
```

Prefer standard relations whenever the link's meaning matches an existing definition. This helps generic clients understand the relation without requiring per-API documentation. Do not use `next` to indicate a business operation unrelated to sequential navigation.

## 6. Custom Relations and Web Linking Rules

When the domain needs a relationship not in the registry, the application can define an extension relation. Spring HATEOAS allows creating relations from strings:

```java
Link cancel = Link.of(
        "/orders/42/cancellation",
        LinkRelation.of("cancel")
);
```

The Java API accepts arbitrary relation strings for convenience. However, you must distinguish between the library's ability to construct a string and the rules of the hypermedia format on the wire. According to RFC 8288, relation types fall into two categories:

- **Registered relation type:** a registered token name, such as `self`, `next`, `collection`. Standard names are compared case-insensitively; registered names must be lowercase ASCII.
- **Extension relation type:** an absolute URI uniquely identifying an application-defined relation. This URI should be under the control of the organization defining the relation and should be lowercase for consistent comparison.

Therefore, for APIs needing broad interoperability, custom relations should use a URI with stable semantics:

```java
Link cancel = Link.of(
        "/orders/42/cancellation",
        LinkRelation.of("https://api.example.com/rels/cancel")
);
```

A short string like `cancel` can still be used in internal contracts or environments with clear conventions, and Spring HATEOAS can represent it. However, if you need to follow Web Linking's rules for extension relations, use an absolute URI or a CURIE form supported by the media type.

### Naming Custom Relations

A good relation should:

1. Describe the relationship between the current resource and the target, not merely repeat the path.
2. Have a single, stable meaning across the entire API.
3. Not collide with or distort the meaning of registered IANA relations.
4. Not be renamed merely because a controller, class, or internal URL is refactored.
5. Be documented clearly in the API contract, especially when clients need to know the HTTP method or payload of the operation.

For example, `customer` fits a link from an order to its customer; `cancel` can describe the target of a cancellation action; `invoice` can point to the order's invoice. Avoid naming relations after Java methods such as `getCustomerByOrderId`, because implementation details are not contract semantics.

## 7. Using CURIEs for Extension Relations in HAL

A custom URI relation can be verbose. HAL supports CURIEs (*Compact URIs*) to represent URI relations with a prefixed short name. Spring HATEOAS provides `CurieProvider` and `DefaultCurieProvider` to generate CURIEs and automatically add the `curies` link to HAL resources.

Configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "ex",
                new UriTemplate("https://api.example.com/rels/{rel}")
        );
    }
}
```

With the `ex` prefix, the URI relation `https://api.example.com/rels/cancel` can be represented as `ex:cancel`. The HAL response looks like:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "curies": [
      {
        "name": "ex",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "ex:cancel": {
      "href": "https://api.example.com/orders/42/cancellation"
    }
  }
}
```

Clients can use the `curies` declaration to resolve which full URI relation `ex:cancel` corresponds to. CURIE is a compact serialization mechanism specific to HAL; do not assume every media type supports this prefix. If the API serves multiple hypermedia formats, test how relations are represented in each format.

## 8. String-Based Relations in Controllers and Assemblers

In a Spring MVC application, relations are typically attached when building links in controllers or assemblers:

Suppose `OrderResponse` is a DTO with `id()` and `status()`, and `OrderController` has corresponding `one`, `all`, and `cancel` mappings.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler {

    EntityModel<OrderResponse> toModel(OrderResponse order) {
        EntityModel<OrderResponse> model = EntityModel.of(order);

        model.add(linkTo(methodOn(OrderController.class).one(order.id()))
                .withRel(IanaLinkRelations.SELF));

        model.add(linkTo(methodOn(OrderController.class).all())
                .withRel("orders"));

        if ("PENDING".equals(order.status())) {
            model.add(linkTo(methodOn(OrderController.class).cancel(order.id()))
                    .withRel(LinkRelation.of("https://api.example.com/rels/cancel")));
        }

        return model;
    }
}
```

This example illustrates combining standard relations with custom relations. If using CURIEs in HAL, configure `CurieProvider` as shown previously so the URI relation can be serialized with a prefix. In a real controller, the `one`, `all`, and `cancel` methods must have appropriate mappings.

To avoid duplicating relation strings across multiple classes, you can define constants in one place:

```java
import org.springframework.hateoas.LinkRelation;

public final class ApiRelations {

    private ApiRelations() {}

    public static final LinkRelation ORDERS = LinkRelation.of("orders");
    public static final LinkRelation CANCEL =
            LinkRelation.of("https://api.example.com/rels/cancel");
    public static final LinkRelation CUSTOMER =
            LinkRelation.of("https://api.example.com/rels/customer");
}
```

Constants reduce typos, centralize documentation, and enable controlled contract changes. Only create a constant when a relation is reused across multiple places or carries important semantics; there is no need to create a separate registry class for every simple link.

## 9. Testing Relations

Hypermedia tests need to verify that relations are published accurately and point to the right targets. Do not merely check that the JSON contains `_links`, because relation names could be renamed or missing.

Example with MockMvc and JSONPath:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderRelationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void pendingOrderPublishesCancelRelation() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.orders.href").exists())
                .andExpect(jsonPath("$._links['https://api.example.com/rels/cancel'].href")
                        .exists());
    }
}
```

JSONPath expressions and how URI relations serialize may depend on CURIE configuration. If the `ex` CURIE prefix is enabled, check `_links['ex:cancel']` and the corresponding `curies` link. Always match the exact relation name published in the actual response.

In addition to structural checks, verify that:

- Standard relations are chosen with accurate semantics, such as `self`, `next`, `first`.
- Custom relations have stable names and do not conflict with standard relations.
- Action relations only appear when business conditions allow.
- Clients can look up links by relation without constructing URLs.
- Changing a URI does not change the relation if the relationship semantics stay the same.
- HAL CURIEs are published and resolvable when the API uses compacted URI relations.

## 10. Common Pitfalls

| Mistake | Consequence | How to Handle |
|---|---|---|
| Treating `rel` as merely a display label | Clients do not understand the link's semantics. | Choose a relation that describes the relationship between context and target. |
| Using a standard relation with the wrong meaning | Generic clients may mishandle the link. | Pick the IANA relation with the right semantics or define a custom relation. |
| Creating a custom relation with the same name as an IANA relation | Ambiguous contract or conflicts with clients. | Check the registry before naming. |
| Using Java method names as relations | Code refactoring can accidentally break the contract. | Use domain-oriented names and keep them stable. |
| Scattering relation strings throughout the codebase | Typos and out-of-sync changes. | Use `LinkRelation` constants for shared relations. |
| Assuming `LinkRelation.of` validates standard relations | Arbitrary strings can be used without shared definitions. | Distinguish between the relation factory API and relation registration/identification rules. |
| Using short strings for extension relations in broad contracts | Relations may not be uniquely identified under Web Linking. | Use absolute URIs and CURIEs when appropriate for HAL. |
| Clients constructing URLs from relations | Clients remain coupled to endpoint structure. | Follow the `href` returned by the server. |

## 11. Workflow for Designing String-Based Relations

When adding a new relationship, follow these steps:

1. Identify the current resource and the target resource.
2. Write a sentence describing the relationship between the two resources.
3. Check the IANA registry to see if an appropriate relation already exists.
4. If yes, use the corresponding constant from `IanaLinkRelations`.
5. If not, define an extension relation with a stable identifier; prefer absolute URIs for interoperability.
6. Create a `LinkRelation` using `LinkRelation.of(...)` or use the `withRel(String)` overload where appropriate.
7. If using URI relations in HAL, consider `CurieProvider` to shorten names during serialization.
8. Document the meaning, conditions of appearance, and expected client behavior.
9. Test the relation, target link, and media type across relevant states.

String-based relations are a small API surface with significant impact on the hypermedia contract. When relations are named properly, reused consistently, and adhere to format rules, clients can understand links semantically instead of relying on URL structures or server method names.

## References

- [Spring HATEOAS – Link relations](https://docs.spring.io/spring-hateoas/reference/fundamentals.html#fundamentals.link-relations)
- [Spring HATEOAS – LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Spring HATEOAS – IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS – CURIE support in HAL](https://docs.spring.io/spring-hateoas/reference/mediatypes.html#mediatypes.hal.curie-provider)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [IANA – Link Relation Types registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
