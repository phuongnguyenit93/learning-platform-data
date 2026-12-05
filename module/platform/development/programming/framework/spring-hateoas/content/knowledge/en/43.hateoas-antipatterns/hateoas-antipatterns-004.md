# Wrong link relations

In a REST API using Spring HATEOAS, a link is not merely a URL for the client to call. A link also describes the relationship between the current resource and the target resource via a **link relation** (`rel`). Clients can rely on the relation to find the next page, open a collection, access a related resource, or recognize an action that can be performed.

A common anti-pattern is setting the relation to a controller method name, HTTP method, field name, or an arbitrary label without defined semantics. Another mistake is using a standard relation such as `next`, `self`, `edit`, or `item` for a relationship with a different meaning. The link may still return HTTP 200 when opened directly, yet the client misunderstands the API structure and may navigate incorrectly.

This lesson explains relation semantics, how to choose IANA or extension URI relations, how to construct links properly in Spring HATEOAS, how to distinguish relations from affordances, and how to test the hypermedia contract.

## 1. Relations describe the relationship between two resources

According to RFC 8288, a link is a typed connection between two resources. It consists of:

- **Link context**: the resource publishing the link.
- **Link relation type**: the type of relationship between the context and the target.
- **Link target**: the resource the link points to.
- **Target attributes**: optional metadata describing the link or target.

You can read a link as a sentence: "The current resource has a related resource under relation X at URI Y."

Example:

~~~json
{
  "id": 42,
  "number": "SO-0042",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/api/customers/7"
    }
  }
}
~~~

In this representation:

- The context is order 42.
- The `self` relation points to the current order resource itself.
- The `customer` relation describes the related customer resource.
- `href` specifies where the client can access the target resource.

`rel` answers the question "what is this relationship?", whereas `href` answers "where do I go?". If these two values do not match semantically, the client can call the wrong flow even when the URL is valid.

A relation is not a media type. It does not describe whether JSON, XML, or HAL is returned. The target representation's media type is negotiated via HTTP and can be hinted using the link's `type` attribute.

## 2. Why do wrong relations break navigation?

HATEOAS clients typically do not need to know the server's internal routes. Instead, the client looks up links by relations it understands:

~~~java
Link nextPage = model.getRequiredLink(IanaLinkRelations.NEXT);
~~~

The client expects `next` to lead to the next item in a sequence of resources, such as the next page of a collection. If the server attaches `next` to an order cancellation URL, the client could treat the cancel action as the next page.

Wrong relations create the following problems:

- The client cannot find the required link because the server used a name different from the agreed vocabulary.
- The client picks the wrong link because different purposes share the same relation.
- The client calls a URL with incorrect expectations about semantics or outcomes.
- Renaming a controller method changes the relation even when business meaning has not changed.
- Independent clients cannot reuse the vocabulary because the relation only makes sense inside one codebase.
- Tests check only that the URL responds while ignoring the hypermedia contract.

A link can be syntactically valid and semantically wrong. Therefore, checking that `href` exists is not enough; you must verify that the relation expresses the right relationship.

## 3. Anti-pattern: using method names or HTTP methods as relations

The following example sets relations based on method names:

~~~java
model.add(
        linkTo(methodOn(OrderController.class).cancel(orderId))
                .withRel("cancel")
);

model.add(
        linkTo(methodOn(OrderController.class).delete(orderId))
                .withRel("delete")
);
~~~

Names like `cancel` or `delete` may help a reader guess the intent, but they do not establish a shared vocabulary. In particular, `delete` often merely repeats the HTTP method the client should use, whereas a relation needs to express the meaning of the target.

Do not treat `rel` as a `method` field:

~~~json
{
  "_links": {
    "POST": {
      "href": "/api/orders/42/cancellation"
    },
    "DELETE": {
      "href": "/api/orders/42"
    }
  }
}
~~~

`POST` and `DELETE` are HTTP methods. They do not describe the target's relationship to the order. Basic HAL links also do not declare the HTTP method or request body the client must send.

For a business action such as cancelling an order, define a stable extension relation, for example:

`https://api.example.com/rels/cancel-order`

Then describe the method and inputs using affordances or a form-capable media type when clients need that information. The relation preserves the semantics of the action; the affordance describes how to execute the action.

## 4. Anti-pattern: using field names or dynamic data as relations

A relation should not vary with resource values:

~~~java
model.add(customerLink.withRel(order.getCustomer().getName()));
model.add(orderLink.withRel("order-" + order.getId()));
model.add(statusLink.withRel(order.getStatus().name().toLowerCase()));
~~~

Relations such as `Nguyen An`, `order-42`, or `pending` cause several issues:

- The client must know the data value in advance just to look up the relation.
- The relation changes whenever the customer name, ID, or status changes.
- The number of relations grows with data rather than with the API vocabulary.
- Relations are misused as data containers, making it hard for clients to separate metadata from resource content.

If the client needs the customer's name, return a `customerName` field in the representation or provide a `customer` link relation. If it needs the status, return a `status` field. If it needs a link to the current order, use `self`.

Example:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.math.BigDecimal;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

public record OrderSummary(
        Long id,
        String number,
        OrderStatus status,
        BigDecimal total,
        String customerName
) {
}

Link customerLink = Link.of(
        linkTo(methodOn(CustomerController.class)
                .one(order.getCustomer().getId()))
                .toUri()
                .toString(),
        LinkRelation.of("https://api.example.com/rels/customer")
);

OrderSummary summary = new OrderSummary(
        order.getId(),
        order.getNumber(),
        order.getStatus(),
        order.getTotal(),
        order.getCustomer().getName()
);

EntityModel<OrderSummary> model = EntityModel.of(summary, customerLink);
~~~

The relation remains constant across orders; specific data lives in the payload or target URI.

## 5. Anti-pattern: using standard relations with the wrong semantics

Registered relations have predefined meanings. Do not repurpose them merely because the name looks convenient.

| Relation | Standard meaning | Common misuse |
| --- | --- | --- |
| `self` | Link to the current resource itself | Pointing to a collection or another action |
| `collection` | Target is the collection containing or representing the context | Using it for a link to a single item |
| `item` | Target is a member of the collection context | Using it for a link to an overview page |
| `next` | Next resource in a series | Using it for the next action in a workflow |
| `prev` | Previous resource in a series | Using it for a rollback/back-state operation |
| `edit` | Target can be used to edit the context | Using it for a delete or cancel endpoint |
| `edit-form` | Target provides a form to edit the related resource | Using it for a plain JSON detail endpoint |
| `canonical` | Preferred version of a resource | Using it as an alias for `self` |
| `related` | A related resource | Using it for every relationship even when a more specific relation exists |

Wrong example: an order exposes its cancellation link with the `next` relation:

~~~java
Link cancelLink = linkTo(
        methodOn(OrderController.class).cancel(orderId)
).withRel(IanaLinkRelations.NEXT);
~~~

`next` does not mean "the next action the user can take." It describes the next resource in a series. If this is a cancellation action, use an extension relation designated for cancelling.

Another example is attaching `self` to a collection link inside an order representation. `self` must point to the order being represented. A link from the order back to the collection can use `collection`:

~~~java
Link self = linkTo(
        methodOn(OrderController.class).one(orderId)
).withSelfRel();

Link collection = linkTo(OrderController.class)
        .withRel(IanaLinkRelations.COLLECTION);
~~~

When a collection points to individual elements, the `item` relation states that the target is a member of the collection. Choose based on the direction of the relationship between context and target.

## 6. Choosing IANA relations when semantics already exist

IANA maintains a registry of standard relations so applications can share a common vocabulary. Before inventing a custom relation, check this registry.

Spring HATEOAS provides `IanaLinkRelations` with typed `LinkRelation` constants. For example:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of(orderUri.toString(), IanaLinkRelations.SELF);
Link collection = Link.of(collectionUri.toString(), IanaLinkRelations.COLLECTION);
Link next = Link.of(nextPageUri.toString(), IanaLinkRelations.NEXT);
Link edit = Link.of(editUri.toString(), IanaLinkRelations.EDIT);
~~~

Commonly useful relations in APIs include:

| Relation | When to use |
| --- | --- |
| `self` | Identifies the URI of the current representation |
| `collection` | From a member resource pointing back to its collection |
| `item` | From a collection pointing to a member |
| `next`, `prev`, `first`, `last` | Navigating within a series or paginated collection |
| `edit` | Points to a resource that can be used to edit the context |
| `edit-form` | Points to a form resource for editing the context |
| `describedby` | Points to documentation describing the context |
| `profile` | Identifies the profile to which the representation conforms |
| `related` | A related resource when no more specific relation fits |

Registered relation names are compared case-insensitively under RFC 8288, though lowercase should be used to stay consistent with the registry. In Java, prefer `IanaLinkRelations` constants instead of typing raw strings manually.

Do not turn a standard relation into a URI by prepending a base URL. For instance, `https://api.example.com/rels/next` is not automatically equivalent to the registered relation `next`. If the semantics are IANA `next`, use `next` directly.

## 7. Creating extension relation URIs for domain-specific semantics

If IANA has no suitable relation, an application may define an extension relation. According to RFC 8288, an extension relation is a unique URI identifying the semantics of the relationship. The URI should be under the control of the organization defining the relation.

Examples:

~~~text
https://api.example.com/rels/cancel-order
https://api.example.com/rels/approve-order
https://api.example.com/rels/request-refund
~~~

The URI can resolve to documentation explaining its semantics, for example:

~~~text
https://api.example.com/rels/cancel-order
~~~

Clients should not automatically fetch relation URIs at runtime just to learn their meaning. Clients should be built against the published API contract and documentation. If a relation URI is used for documentation, keep its definition stable and never reuse the URI for new semantics.

In Spring HATEOAS, create custom relations with `LinkRelation.of(...)`:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link cancelOrder = Link.of(
        cancellationUri.toString(),
        LinkRelation.of("https://api.example.com/rels/cancel-order")
);
~~~

The RFC recommends lowercase extension URIs. Even though extension relation comparisons are case-insensitive under RFC 8288, using one consistent casing reduces mismatches in logs, tests, and documentation.

Do not use generic strings like `action`, `operation`, `do-it`, or `custom-link` for multiple meanings. A relation must be specific enough for the client to understand what the target represents.

## 8. Creating links properly in Spring HATEOAS

The example below builds an order representation with a self link, a collection link, and a cancellation action. The action relation is an API-defined extension URI:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler {

    private static final LinkRelation CANCEL_ORDER =
            LinkRelation.of(
                    "https://api.example.com/rels/cancel-order"
            );

    public EntityModel<OrderSummary> toModel(Order order) {
        OrderSummary summary = new OrderSummary(
                order.getId(),
                order.getNumber(),
                order.getStatus(),
                order.getTotal(),
                order.getCustomer().getName()
        );

        Link self = linkTo(
                methodOn(OrderController.class).one(order.getId())
        ).withSelfRel();

        Link collection = linkTo(OrderController.class)
                .withRel(IanaLinkRelations.COLLECTION);

        EntityModel<OrderSummary> model =
                EntityModel.of(summary, self, collection);

        if (order.getStatus() == OrderStatus.PENDING) {
            Link cancel = Link.of(
                    linkTo(methodOn(OrderController.class)
                            .cancel(order.getId()))
                            .toUri()
                            .toString(),
                    CANCEL_ORDER
            );

            model.add(cancel);
        }

        return model;
    }
}
~~~

This example assumes the controller exposes `one(id)` and `cancel(id)` methods, while `OrderSummary` holds the public fields to return. The cancel link appears only when the order is in `PENDING` state. The relation keeps one stable meaning; the presence of the link indicates the action is currently available according to server policy.

Do not rely on link presence as the sole security mechanism. The `cancel` endpoint must still authenticate the caller, verify permissions, and check state when the request executes. Clients may hold stale representations or call URIs directly.

## 9. Relations do not replace affordances

A basic HAL link usually conveys only a relation and a target. It does not necessarily describe:

- Which HTTP method to use.
- Request body structure or required fields.
- Request media type.
- Validation rules.
- Business preconditions for the action to succeed.

Do not try to encode those details into relations such as `post-cancel-order`, `delete-order`, or `patch-order-status`. Names like those mix relationship meaning with transport mechanics.

If the client needs to know how to execute an action, use affordances or a form-capable media type such as HAL-FORMS. The relation still describes the action or target resource; the affordance supplies the method and payload metadata.

A vocabulary can be organized as follows:

| Component | Responsibility |
| --- | --- |
| `rel` `.../cancel-order` | Identifies the order cancellation action |
| `href` | URI of the endpoint performing the action |
| Affordance | Describes the HTTP method, inputs, and outputs |
| `type` | Hints the media type of the target representation or contextual payload |
| `title` | User-friendly label for display |

Do not use `title` as a substitute for the relation. `title` may be localized or rephrased; the relation must remain stable for client identification.

## 10. Distinguishing relation from title, type, and property names

Each link attribute has a distinct role:

| Component | Question it answers |
| --- | --- |
| `rel` | What relationship does the target have with the context? |
| `href` | Where is the target located? |
| `title` | What label should humans read for this link? |
| `type` | What media type does the target representation use? |
| `hreflang` | What language is associated with the target representation? |
| Affordance | How can the client submit a request? |

Another anti-pattern is using a media type as a relation:

~~~json
{
  "_links": {
    "application/json": {
      "href": "/api/orders/42"
    }
  }
}
~~~

`application/json` describes a representation format, not the relationship of the target resource to the context. Use an appropriate relation and negotiate media types via `Accept`; if needed, use the link's `type` attribute as a hint.

Similarly, `customerName` is data, not a relation. If a link points to a customer, the relation should describe the customer relationship.

## 11. Do not confuse link relations with embedded collection relations

In HAL, `_links` and `_embedded` can use relation names to represent two different concepts:

- `_links.customer` is a link to the customer resource.
- `_embedded.customer` is the embedded customer representation.
- `_embedded.orders` can be an embedded collection of orders.

Spring HATEOAS provides the `@Relation` annotation to customize the relation names used when representing an embedded item or collection:

~~~java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {

    private Long id;
    private String number;
}
~~~

`itemRelation` and `collectionRelation` control the relation names inside collection/embedded representations under Spring HATEOAS conventions. They do not automatically replace choosing relations for links added via `Link` or `RepresentationModel.add(...)`.

Do not modify `@Relation` with the intent of changing an action link's semantics. Be explicit about whether you are naming an embedded item, an embedded collection, or a link target.

## 12. Relations must remain stable when implementation changes

A relation is part of the public contract. Do not let Java method names or package structures dictate relations:

~~~java
// Likely to break the contract when refactoring method names.
model.add(linkTo(methodOn(OrderController.class).cancel(id))
        .withRel("cancelOrderV2"));
~~~

If the method is renamed from `cancel` to `requestCancellation`, the relation should not change with it. Clients care about the meaning of the action, not internal method names.

Define relations in a shared location:

~~~java
import org.springframework.hateoas.LinkRelation;

public final class ApiRelations {

    private ApiRelations() {
    }

    public static final LinkRelation CANCEL_ORDER =
            LinkRelation.of(
                    "https://api.example.com/rels/cancel-order"
            );

    public static final LinkRelation CUSTOMER =
            LinkRelation.of(
                    "https://api.example.com/rels/customer"
            );
}
~~~

Assemblers, controllers, and tests share these constants. This organization reduces typos and makes vocabulary changes easier to review.

Do not change the semantics of an already published relation URI. If a new action has a different meaning, create a new relation. If only the target URL or implementation changes while the meaning stays the same, keep the old relation and update the link target.

## 13. Testing relations, not just hrefs

A test that only checks an endpoint returns HTTP 200 will not catch an incorrect relation:

~~~java
mockMvc.perform(get("/api/orders/42"))
        .andExpect(status().isOk());
~~~

Verify the key relations in the HAL response:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderRelationTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;

    @BeforeEach
    void setUp() {
        when(orderService.getOrder(42L)).thenReturn(TestOrders.order42());
    }

    @Test
    void exposesRelationsWithTheirDocumentedMeaning() throws Exception {
        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.collection.href").exists())
                .andExpect(jsonPath(
                        "$._links['https://api.example.com/rels/cancel-order'].href"
                ).exists())
                .andExpect(jsonPath("$._links.next").doesNotExist());
    }
}
~~~

This test example assumes fixture order `42` is in `PENDING` state and that the controller and service are configured for a slice test. In complete tests, mock the service or supply deterministic test data to avoid database coupling.

Beyond checking relation presence, verify the target:

- `self` points to the URI of the resource being represented.
- `collection` points back to the collection resource.
- `next` points to the next page or resource in the sequence.
- Action relations point to endpoints matching their semantics.
- Action links appear only when the action is available by state and permissions.

Include negative tests: when an action is unavailable, the corresponding relation must not appear. This catches assemblers that add links unconditionally.

## 14. Using client tests to verify discoverability

Server-side contract tests can confirm that relations are emitted. A small client test can confirm the client locates the right relation and follows that link:

~~~java
Link cancelLink = representation.getRequiredLink(
        LinkRelation.of(
                "https://api.example.com/rels/cancel-order"
        )
);

assertThat(cancelLink.getHref())
        .endsWith("/api/orders/42/cancellation");
~~~

Do not let clients depend on link ordering in JSON or array element positions. Look up links by relation and handle missing links gracefully.

If the client uses `LinkDiscoverer` or `Traverson`, test with the exact media type published by the API. Clients may process multiple representations; contract tests should confirm that relations remain recognized even when the server changes its implementation.

## 15. Relation design workflow

Before adding a new link, follow these steps:

1. Identify the context: which resource is publishing the link?
2. Identify the target: which resource or action lives at the target URI?
3. Write one sentence describing the relationship from context to target.
4. Check the IANA registry to see if an appropriate relation already exists.
5. If not, create an extension relation URI under the API's control.
6. Compute `href` using `WebMvcLinkBuilder` or a suitable URI builder.
7. If it is an action, add affordance/form metadata when the client needs method and input details.
8. Check authorization and business preconditions before publishing an action link.
9. Write contract tests for both the relation and its target.
10. Record the relation in a catalog and keep its semantics stable across versions.

A small catalog helps the whole team share one vocabulary:

| Relation | Kind | Meaning | Target |
| --- | --- | --- | --- |
| `self` | IANA | The current resource itself | Order details |
| `collection` | IANA | Collection containing the order | Orders list |
| `next` | IANA | Next page | Next page |
| `.../customer` | Extension URI | Customer of the order | Customer details |
| `.../cancel-order` | Extension URI | Order cancellation action | Cancellation endpoint |
| `.../approve-order` | Extension URI | Order approval action | Approval endpoint |

## 16. Common mistakes and fixes

**Using `next` for the next workflow action.** `next` denotes the relationship to the next resource in a sequence. Use an extension relation such as `.../approve-order` or `.../submit-order` for business actions.

**Using `self` for the collection from an item.** `self` must point to the item being represented. Use `collection` when the target is the item's collection.

**Using `item` for a link to the collection.** `item` means the target is a member of the collection context. Choose `collection` when navigating from an item back to its collection.

**Using `delete` as a relation because the endpoint uses HTTP DELETE.** HTTP methods and relations have different responsibilities. Name the relation after the semantics of the resource or action; use affordances to describe the method if needed.

**Using field names as relations.** Fields are payload data. Relations must describe relationships to other resources.

**Using dynamic relations per ID or state.** Relations must be stable. Put IDs in `href`, state in the representation, and publish action links only when applicable.

**Using `related` for every link.** `related` is too generic when the API already knows the target is a customer, invoice, or shipment. Create specific extension relations or select a more exact IANA relation.

**Creating extension relations that duplicate IANA semantics.** Use the standard relation so clients can reuse a common vocabulary.

**Using an application relation URI to replace an IANA relation.** `https://api.example.com/rels/next` is not equivalent to `next`. Keep the proper relation type.

**Using `title` instead of `rel`.** Title is a display label that may change or be translated. Clients need stable relations for discovery.

**Testing only URLs.** A URL can be valid while the relation is wrong. Test both relation semantics and targets.

## 17. Takeaways

A link relation is the public semantics of the connection between the current resource and the target resource. Do not use relations as method names, HTTP methods, field names, dynamic data, or display labels. Standard relations must be used with their defined meanings; domain-specific relations require stable extension URIs controlled by the API.

In Spring HATEOAS, use `IanaLinkRelations` for IANA relations and `LinkRelation.of(...)` for extension relations. Use `WebMvcLinkBuilder` to derive URIs from controller mappings. For actions that need method or input descriptions, add affordances or HAL-FORMS instead of cramming that information into the relation name.

Finally, test both `rel` and `href`, verify action link presence by state, and maintain a shared relation catalog. An accurate vocabulary enables clients to navigate the API reliably even as the server changes routes or implementations.

## References

- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [IANA – Link Relation Types Registry](https://www.iana.org/assignments/link-relations/)
- [Spring HATEOAS Reference – Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations)
- [Spring HATEOAS API – LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Spring HATEOAS API – IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS API – Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring HATEOAS API – LinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkBuilder.html)
- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS Reference – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
