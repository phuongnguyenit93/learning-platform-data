# Domain Relations

In a hypermedia-driven REST API, a link has an `href` to indicate the navigation target and a `rel` to describe the relationship between the current resource and that target. Standard relations such as `self`, `next`, `collection`, or `search` already have community-agreed semantics. However, a system's domain often has its own relationships: an order may link to payments, delivery notes, invoices, or approval history. When no standard relation fits, the API can define a **custom relation** to express these business relationships accurately.

Spring HATEOAS represents relations with `LinkRelation`, attaches relations to `Link` objects, and supports namespacing custom relations in HAL via CURIEs. A stably designed vocabulary helps clients understand link semantics without parsing URLs, controller names, or the server's database schema.

## 1. What Does a Link Relation Express?

A relation describes the relationship between the resource containing the link and the resource at `href`. For example, an order has a link to a collection of payments:

```json
{
  "id": "ORD-2026-1042",
  "_links": {
    "self": {
      "href": "https://api.acme.example/orders/ORD-2026-1042"
    },
    "payments": {
      "href": "https://api.acme.example/orders/ORD-2026-1042/payments"
    }
  }
}
```

The `payments` relation tells the client that the link leads to the set of payments associated with the current order. It does not say that the target is implemented by `PaymentController`, the `order_payment` table, or a specific microservice. Those details belong to the server's implementation.

A relation should answer the question: "What does this target mean for the current resource?" A relation name should not merely describe how the server stores data or the name of an internal function.

## 2. Using Standard Relations When Semantics Fit

IANA maintains a registry of standard link relations. Spring HATEOAS provides `IanaLinkRelations` to reference commonly used relations without typing strings manually:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("https://api.acme.example/orders/ORD-1042",
        IanaLinkRelations.SELF);

Link collection = Link.of("https://api.acme.example/orders",
        IanaLinkRelations.COLLECTION);
```

Only use a standard relation when the link's meaning matches that relation's definition. Do not use `next` for a link to a payment, or `item` merely because the target is an object. Misusing standard relations causes clients to misinterpret links and makes the API contract harder to evolve.

If a domain relationship is not in the registry, define your own extension relation. There is no need to create custom relations for every link: prefer standard relations when they already express the right meaning.

## 3. When Are Domain Custom Relations Needed?

Custom relations are useful when an API needs to describe a domain-specific relationship not covered by standard relations. Examples:

| Current Resource | Custom Relation | Target Resource |
| --- | --- | --- |
| Order | `payments` | The order's payments |
| Order | `invoice` | The invoice issued for the order |
| Order | `shipment` | Delivery information |
| Payment | `refunds` | Related refunds |
| Approval | `reviewer` | Person responsible for approval |

Relation names should have clear, stable semantics and be used consistently across all representations. For instance, if `payments` always means the collection of payments for an order, do not use it elsewhere for a single payment.

Choose singular or plural according to the target resource type and API conventions. Most importantly, maintain a consistent meaning rather than forcing a single naming rule across unrelated systems.

## 4. Extension Relations and Identifying URIs

Under Web Linking rules, an extension relation should be identified by an absolute URI to avoid name collisions with relations from other systems. That URI is a semantic identifier, not necessarily the API endpoint executing an operation.

Example Acme vocabulary:

```text
https://api.acme.example/rels/payments
https://api.acme.example/rels/invoice
https://api.acme.example/rels/shipment
```

Relation URIs should remain stable over time. If possible, let the URI resolve to a documentation page explaining:

- The meaning of the relationship between the source resource and target resource.
- The resource type the link typically points to.
- Expected cardinality: a single resource or a collection.
- Business conditions under which the link appears or disappears.
- How clients should use the link and related media types.

Do not use URLs containing implementation versions, internal hostnames, or database names. If infrastructure changes, the relation identifier must stay the same because clients may already rely on those semantics.

## 5. Declaring the Vocabulary in Java

Centralizing domain relations in one class prevents typos and provides a single place to look up meanings:

```java
import org.springframework.hateoas.LinkRelation;

public final class OrderRelations {

    public static final LinkRelation PAYMENTS =
            LinkRelation.of("https://api.acme.example/rels/payments");

    public static final LinkRelation INVOICE =
            LinkRelation.of("https://api.acme.example/rels/invoice");

    public static final LinkRelation SHIPMENT =
            LinkRelation.of("https://api.acme.example/rels/shipment");

    private OrderRelations() {
    }
}
```

`LinkRelation.of(...)` creates a relation object from a relation name or URI. Using constants instead of string literals across multiple assemblers keeps vocabulary changes controlled and easy to audit.

You can split vocabularies by bounded context in larger systems, such as `OrderRelations`, `PaymentRelations`, and `CustomerRelations`. Avoid creating one class holding hundreds of unrelated relations or defining the same relation multiple times with different URIs.

## 6. Attaching Custom Relations to a Link

Spring HATEOAS lets you attach a `LinkRelation` to a link via `withRel(...)` or construct a link directly via `Link.of(...)`:

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link paymentsLink = linkTo(methodOn(PaymentController.class)
        .allForOrder(order.getId()))
        .withRel(OrderRelations.PAYMENTS);
```

`methodOn(...)` references the handler so Spring HATEOAS derives the URI from the controller mapping. `withRel(OrderRelations.PAYMENTS)` attaches domain semantics to the link. When routes change, the link builder relies on the mapping instead of a hardcoded concatenated URL string.

If only the target URI is available, you can create the link directly:

```java
Link invoiceLink = Link.of(
        invoiceUri,
        OrderRelations.INVOICE);
```

In both cases, the relation remains the semantic contract. Clients should follow the `href` returned by the server and use the relation to identify the type of relationship.

## 7. Domain Example: Order Linking to Payments and Invoice

Suppose an order can have multiple payments and at most one invoice. The controller declares the relevant endpoints:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class PaymentController {

    private final PaymentService paymentService;

    PaymentController(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @GetMapping("/{orderId}/payments")
    CollectionModel<EntityModel<PaymentRepresentation>> allForOrder(
            @PathVariable("orderId") UUID orderId) {
        // Return the payments for the order.
        return paymentService.findAllForOrder(orderId);
    }
}
```

This example illustrates the endpoint mapping; the actual return value can be constructed with a corresponding `RepresentationModelAssembler`. In the Order assembler, add links conditionally based on business rules:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> toModel(Order order) {
    EntityModel<OrderRepresentation> model = EntityModel.of(
            OrderRepresentation.from(order),
            linkTo(methodOn(OrderController.class)
                    .one(order.getId())).withSelfRel());

    if (order.hasPayments()) {
        model.add(linkTo(methodOn(PaymentController.class)
                .allForOrder(order.getId()))
                .withRel(OrderRelations.PAYMENTS));
    }

    if (order.hasInvoice()) {
        model.add(Link.of(order.getInvoiceHref(), OrderRelations.INVOICE));
    }

    return model;
}
```

The `payments` link appears when the order has payments; the `invoice` link appears when an invoice has been issued. Link publication conditions are part of the business state that the API exposes for client discovery. Clients do not need to know internal rules to decide whether to show options for viewing payments or invoices.

`OrderController`, `Order`, `OrderRepresentation`, and `PaymentService` in this example are illustrative domain/application types. When integrating, follow your project's actual assembler and controller structure.

`Order.getInvoiceHref()` in the example returns the invoice URL as a `String`; if your domain model holds a `URI`, convert it to a representation compatible with the `Link.of(...)` overload used by your application.

## 8. CURIE: Shortening Custom Relations in HAL

An extension relation identified by an absolute URI can be fairly long. HAL supports CURIEs (Compact URIs) to represent relations with a shorter namespace. For example, the relation URI:

```text
https://api.acme.example/rels/payments
```

can be serialized as:

```text
acme:payments
```

The HAL response can include a CURIE declaration and the shortened link:

```json
{
  "_links": {
    "curies": [
      {
        "name": "acme",
        "href": "https://api.acme.example/rels/{rel}",
        "templated": true
      }
    ],
    "self": {
      "href": "https://api.acme.example/orders/ORD-1042"
    },
    "acme:payments": {
      "href": "https://api.acme.example/orders/ORD-1042/payments"
    }
  }
}
```

CURIEs do not change the semantics of a relation. They simply provide a compact notation in HAL representations. Clients can expand `acme:payments` using the CURIE declaration to obtain the full relation URI and its documentation.

## 9. Configuring CurieProvider in Spring HATEOAS

Spring HATEOAS provides `CurieProvider` and `DefaultCurieProvider` to generate CURIEs for custom relations when using HAL. You can register the provider as a bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
class HypermediaConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
                "acme",
                UriTemplate.of("https://api.acme.example/rels/{rel}"));
    }
}
```

The namespace name `acme` is placed before the colon. The URI template `{rel}` defines how to expand the relation name into the full URI. When HAL is configured in Spring HATEOAS, the provider enables the serializer to emit the `curies` section and shorten matching custom relations.

Only configure CURIEs when the HAL media type is used and HAL hypermedia support is enabled. With the Spring Boot starter, HAL support is typically auto-configured; in manual configuration, enable the corresponding HAL hypermedia type. Other media types may emit full relation URIs or apply their own rules. Do not assume plain JSON automatically understands CURIEs.

## 10. Choosing Relation Names and Namespaces

A good vocabulary helps clients understand relationships without knowing the implementation. When designing, follow these consistent guidelines:

- Use nouns or noun phrases describing the target resource or relationship, such as `payments`, `invoice`, `shipment`.
- Use the same relation for the same semantics across all endpoints.
- Do not reuse one relation for different kinds of targets just because they share a URI pattern.
- Prefer standard relations if a standard definition matches completely.
- Use stable absolute URIs for extension relations.
- Pick a short, unique CURIE prefix within the representation, such as `acme`.
- Document each relation so consumers understand its semantics and cardinality.

Avoid relations like `getPayment`, `loadInvoice`, or `clickToShip` when the goal is to describe a relationship to a resource. Such names mix data relationships with actions or UI details. When you need to describe actions, use affordances along with HTTP methods and input metadata.

## 11. How Do Relations Differ from Affordances?

Relations and affordances are related, but they do not replace each other:

| Concept | Description | Example |
| --- | --- | --- |
| Link relation | Semantic relationship between the source resource and target resource | `acme:payments` |
| Affordance | Operation a client can perform, including method and input/output data | `GET`, `POST`, or `DELETE` with corresponding metadata |
| URI template | Variables that can be expanded in a URI | `{?status,page,size}` |

An `acme:payments` link may point to a payments collection. If that collection supports creating a payment, an affordance can describe `POST` and the request body. The relation still says the link points to payments; the affordance tells the client how it can interact with the endpoint.

Do not encode HTTP methods into relation names. The same target resource may support multiple operations, and available operations may change depending on state or caller permissions.

## 12. How Should Clients Consume Custom Relations?

Hypermedia clients should treat a relation as a semantic identifier. For example, a client receiving `acme:payments` can:

1. Read the CURIE declaration to expand the relation name into the full URI.
2. Consult relation documentation if deeper understanding of semantics is needed.
3. Use `href` in the link to navigate to the payments collection.
4. Read links and affordances in the new response to discover subsequent capabilities.

Clients should not parse `href` to guess that `/orders/{id}/payments` is the payment endpoint. The server may move the route to another service or change the URI structure while keeping the relation and semantics stable.

Generic clients do not necessarily need to understand every custom relation. They can still store or display the link as an unrecognized relation, while specialized clients can recognize documented relation URIs and deliver a tailored experience.

## 13. Managing Vocabulary Changes

Custom relations are part of the public contract. Once released, clients may depend on their names and semantics. Therefore:

- Do not change a relation URI just because a class or package was renamed.
- Do not alter existing semantics to fit a new feature.
- If different semantics are needed, create a new relation and retain the old one during a compatibility period.
- Update relation documentation and representation examples.
- Test key consumers when changing how relations are serialized.
- Use the same CURIE prefix and URI template across the entire API.

If you only want to change the target URL, update `href` while keeping the relation. This is a major benefit of decoupling semantics from resource addresses.

## 14. Testing Custom Relations

Unit tests can verify that relations are properly attached to the model:

```java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.assertj.core.api.Assertions.assertThat;

class OrderModelAssemblerTest {

    @Test
    void addsPaymentsRelationWhenOrderHasPayments() {
        Order order = OrderFixtures.withPayments();
        EntityModel<OrderRepresentation> model =
                new OrderModelAssembler().toModel(order);

        Link payments = model.getRequiredLink(OrderRelations.PAYMENTS);

        assertThat(payments.getRel()).isEqualTo(OrderRelations.PAYMENTS);
        assertThat(payments.getHref()).contains("/payments");
    }
}
```

`OrderFixtures` is an assumed test fixture. The `href` assertion here only checks the example's current route; the most important contract test remains verifying the right relation and that the link has a valid target.

With HAL, test the serialized response to verify CURIEs and relation names:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderCustomRelationTest {

    private static final UUID ORDER_ID = UUID.fromString(
            "a6a1f2b4-1f0d-4a7c-8e12-123456789abc");

    @Autowired
    MockMvc mockMvc;

    @Test
    void serializesCustomRelationWithCurie() throws Exception {
        mockMvc.perform(get("/orders/{id}", ORDER_ID)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.curies[0].name").value("acme"))
                .andExpect(jsonPath("$._links['acme:payments'].href").exists());
    }
}
```

`ORDER_ID` needs to be prepared in test data with an order that has payments so the assembler adds the link. If the application has multiple CURIE providers or CURIE ordering is not fixed, test using a JSONPath filter by `name` instead of hardcoding index `[0]`.

Additional checks to consider:

- Standard relations are used with accurate semantics.
- Custom relation URIs are absolute and stable.
- CURIE prefixes do not collide with other prefixes in the representation.
- CURIE URI templates expand to the exact relation URI.
- Links appear and disappear according to domain state as specified by the contract.
- Clients still follow `href` if the target route changes.
- Relations are not confused with affordances or HTTP methods.

## 15. Common Mistakes

**Using arbitrary relation names as UI labels:** relation names must express stable link semantics, not button text.

**Misusing standard relations:** clients may misinterpret the link. Only use IANA relations when the meaning matches their definition.

**Defining extension relations with un-namespaced short names:** names can collide with relations from other APIs. Use absolute URIs, and CURIEs in HAL when compact forms are needed.

**Embedding methods in relations:** relations do not replace affordances. Use affordance metadata to describe operations.

**Changing the semantics of an already published relation:** older clients may handle it incorrectly. Create a new relation when semantics change.

**Assuming a CURIE is an endpoint URL:** a CURIE expands a relation name into a semantic identifier URI; it is not necessarily the target resource's URL.

**Configuring CURIEs while returning plain JSON:** CURIEs are a HAL serialization convention. Clients only understand them when the response uses a supporting media type and structure.

**Testing solely based on `href`:** routes can change while semantics stay the same. Test relations and hypermedia structure alongside link targets.

## 16. Custom Relation Design Checklist

- Check the IANA registry before defining a new relation.
- Choose a relation name that clearly describes domain semantics.
- Use stable absolute URIs for extension relations.
- Centralize relation constants in a vocabulary class.
- Attach relations with `LinkRelation` when building links in Spring HATEOAS.
- Use `WebMvcLinkBuilder` or method mappings to construct `href`.
- Configure `DefaultCurieProvider` if relation namespacing is needed in HAL.
- Keep relation semantics independent of routes and implementation.
- Use affordances to describe methods and inputs instead of stuffing them into relation names.
- Document semantics, cardinality, and link appearance conditions.
- Test relations, CURIE serialization, and business conditions.
- Manage vocabulary changes with backward compatibility in mind.

Custom relations allow an API to describe domain-specific relationships using an extensible vocabulary. When relations are stably identified, properly attached to `Link` objects, and serialized with CURIEs in HAL when needed, clients can understand link meanings without depending on URL structures or the internal implementation of the Spring application.

## References

- [Spring HATEOAS Reference – HAL support and CURIEs](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring HATEOAS API – LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Spring HATEOAS API – DefaultCurieProvider](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/DefaultCurieProvider.html)
- [IANA Link Relation Types Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
