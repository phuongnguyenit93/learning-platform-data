# Meaningless links

## Objectives

After this lesson, you will be able to identify link relations that lack clear semantics, distinguish a relation from its target URI and display label, choose appropriate IANA or extension relations, design a stable vocabulary for a Spring HATEOAS API, document link availability conditions and affordances, and test hypermedia contracts so clients can navigate without guessing meaning from URLs.

## 1. Why must links have meaning?

HATEOAS allows clients to discover resources and available next capabilities through links in a representation. A link is only useful when the client understands the relationship it represents.

For example, consider a representation with the following links:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "link1": {
      "href": "/orders/order-42/cancel"
    },
    "action": {
      "href": "/orders/order-42/approve"
    },
    "related": {
      "href": "/orders/order-42/invoice"
    }
  }
}
```

The client sees three URIs but does not know:

- Does `link1` point to the order itself, a collection, an invoice, or a cancellation operation?
- Does `action` mean approve, cancel, submit, or some other operation?
- In what respect is `related` connected to this resource?
- Which HTTP method should the client use, and what request body should it send?
- Does the link appear for all states and all users?

The client could guess from the path, but doing so couples it to the server's internal URL structure. If a route changes, the client can break even though the resource semantics have not changed.

Meaningful link relations help the client understand relationships based on the hypermedia contract. The `href` URI indicates where the client can go; the relation states what relationship that link represents.

## 2. Distinguishing relation, href, and title

A link typically has three aspects that must be kept distinct:

| Component | Question it answers | Example |
|---|---|---|
| Relation (`rel`) | What is this relationship to the current resource? | `self`, `collection`, `cancel` |
| `href` | Which URI does the client navigate to? | `/orders/order-42/cancel` |
| `title` | Is there a human-readable label? | `Cancel order` |

Example:

```json
{
  "_links": {
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel",
      "title": "Cancel order"
    }
  }
}
```

Machine clients should rely on the relation to identify the relationship. `title` is a label meant for UI presentation or human readers; it may be localized, reworded, or shortened. Do not use `title` as a machine identifier.

`href` is not the relation either. The URI may change from `/orders/order-42/cancel` to `/order-actions/7f31` while the `cancel` relation remains unchanged. The client continues to look up the known relation and follow the new URI provided by the server.

## 3. Common forms of meaningless links

Several anti-patterns frequently appear when assemblers build links:

| Anti-pattern | Why it causes problems | How to improve |
|---|---|---|
| `link1`, `link2`, `link3` | Impossible to infer the relationship | Use relations with clear semantics |
| `action`, `operation` | Does not specify what the concrete action is | Use a relation describing the capability |
| `data`, `resource` | Too generic for the client to decide the next step | Use a standard relation or extension URI |
| `related` for every link | Fails to distinguish business relationships | Use specific relations such as `invoice`, `customer`, `payment` |
| `doIt`, `process` | Vague names tied to internal naming | Define a stable vocabulary |
| `cancel-order-42` | Relation embeds per-resource identifiers | The relation describes the relationship type; the ID belongs in the URI |
| `getOrder`, `postCancel` | Exposes method or controller names | Publish semantics independent of code |
| `nextPageUrl` as an arbitrary field | Client must know a custom schema instead of a link relation | Use pagination relations such as `next` |

A meaningless relation does more than make the representation hard to read. It forces clients to write conditional logic based on paths, titles, or element order. Those dependencies reduce the ability to change the server without releasing new clients.

## 4. Prefer standardized relations when semantics match

IANA maintains a registry of shared link relations. If a registered relation accurately describes the relationship, use that relation instead of inventing a new name.

Common relations include:

| Relation | General meaning | Usage example |
|---|---|---|
| `self` | The current resource | Link to the order representation |
| `collection` | The collection containing the resource | Link from an order to the orders list |
| `item` | An item within a collection | Link to an individual order in a collection |
| `next` | The next page or part | Next page of a collection |
| `prev` | The previous page | Previous page of a collection |
| `first` | The first page | First page of paginated results |
| `last` | The last page | Last page of paginated results |
| `related` | A related resource | A related resource when no more specific relation exists |

Only use a standard relation when the API's semantics genuinely match that relation's definition. Do not assign `next` to a workflow continuation step if it is not navigation to the next part in the registered sense. Do not use `collection` for an aggregate resource merely because it contains an array.

Spring HATEOAS provides constants in `IanaLinkRelations` for many standard relations. For commonly used relations like `self`, you can use it directly:

```java
model.add(linkTo(methodOn(OrderController.class)
        .getOrder(order.getId()))
        .withSelfRel());
```

This expresses the `self` relationship using the Spring HATEOAS API instead of manually writing relation strings.

If you use another standard relation, verify its name and semantics in the IANA registry and your library version. Do not create internal aliases that share the same name with a different meaning.

## 5. Creating extension relations for domain-specific semantics

Not every domain relationship exists in the IANA registry. Actions such as cancelling an order, approving a request, issuing a refund, or viewing an invoice may require custom relations.

An extension relation should be an absolute, stable URI with documented semantics. For example:

- `https://api.example.com/rels/cancel`
- `https://api.example.com/rels/approve`
- `https://api.example.com/rels/refund`
- `https://api.example.com/rels/invoice`

The relation URI is not the target URI of the operation. It identifies the type of relationship; the `href` inside the link is the URI the client actually calls.

In Spring HATEOAS, you can create a `LinkRelation`:

```java
import org.springframework.hateoas.LinkRelation;

public final class OrderRelations {

    private OrderRelations() {
    }

    public static final LinkRelation CANCEL =
            LinkRelation.of("https://api.example.com/rels/cancel");

    public static final LinkRelation INVOICE =
            LinkRelation.of("https://api.example.com/rels/invoice");
}
```

The assembler uses those relations:

```java
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
                order.getId(),
                order.getStatus()
        );

        model.add(linkTo(methodOn(OrderController.class)
                .getOrder(order.getId()))
                .withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId()))
                    .withRel(OrderRelations.CANCEL));
        }

        return model;
    }
}
```

This example assumes `Order`, `OrderModel`, and the methods in `OrderController` already exist. What matters is that the `CANCEL` relation has one shared definition, while the assembler builds the `href` from controller mappings.

Do not generate dynamic relations like `cancel-order-42` or `cancel-order-43`. A relation describes the kind of capability, whereas the order identifier belongs in the target URI.

## 6. Documenting relations as part of the API vocabulary

An extension relation needs documentation so clients know its semantics. Documentation should explain at least:

- The relation URI and the short name used in documentation.
- The source resource on which the relation appears.
- The target resource or endpoint.
- The business meaning of the relationship.
- Conditions under which the relation is published or omitted.
- The HTTP method and request media type if the link represents an action.
- Success responses and possible error responses.
- Compatibility policy when semantics evolve.

Example relation registry for orders:

| Relation URI | Source resource | Target | Publication condition |
|---|---|---|---|
| `https://api.example.com/rels/cancel` | Order | Cancellation request endpoint | Order is in a cancellable state and the principal has cancel permission |
| `https://api.example.com/rels/invoice` | Order | Invoice resource | Invoice has been issued and the principal has view permission |
| `https://api.example.com/rels/approve` | Approval request | Approval endpoint | Request is pending and the principal has approval authority |

You can publish a documentation page at the relation URI itself. When a client or developer opens the URI, the server can return content describing the relation or redirect to the corresponding documentation. This helps keep extension relations discoverable and maintainable over time.

If the relation URI is not directly dereferenceable, there should still be stable API documentation where that URI can be looked up. Do not change a relation URI merely because documentation moved to a new docs system.

## 7. Relations must remain stable when endpoint URIs change

A relation describes semantics, not route structure.

Suppose the API initially provides:

```json
{
  "_links": {
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel"
    }
  }
}
```

After the system refactors its endpoints:

```json
{
  "_links": {
    "https://api.example.com/rels/cancel": {
      "href": "/order-actions/act-91"
    }
  }
}
```

The client still looks up the relation `https://api.example.com/rels/cancel` and follows the new `href`. No new client release is required just because the route changed.

Conversely, if the semantics of the operation change significantly—for example, if the link previously performed an immediate cancellation but the new link initiates an approval workflow—evaluate whether the old relation is still accurate. If not, define a new relation, update the documentation, and maintain compatibility according to your versioning plan.

Do not use the same relation for two different behaviors depending on the endpoint or version without clear rules. Clients need to interpret a relation consistently wherever it appears.

## 8. Do not use a relation as a substitute for HTTP action descriptions

A relation like `cancel` tells the client that this is a cancellation capability. However, a plain HAL link containing only `href` does not fully describe:

- Which HTTP method to invoke.
- Whether a request body is required.
- Which media type the request body uses.
- Which fields are required.
- Validation rules or allowed values.

Example link:

```json
{
  "_links": {
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel"
    }
  }
}
```

The relation helps the client understand the intent, but if the operation requires `POST` and a confirmation body, the API must publish an affordance or corresponding form template. You can use HAL-FORMS or Spring HATEOAS affordance metadata to describe the method, content type, and input properties.

Illustrative HAL-FORMS example:

```json
{
  "_links": {
    "self": {
      "href": "/orders/order-42"
    }
  },
  "_templates": {
    "cancel": {
      "title": "Request order cancellation",
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "prompt": "Cancellation reason",
          "required": true
        }
      ]
    }
  }
}
```

The `cancel` template name and the structure above are part of the HAL-FORMS contract published by the API. Document the template, fields, and semantics; do not infer the request body solely from the relation.

If the endpoint is simply a GET navigation step to a descriptive resource or form, a HAL link may suffice. If the link represents a write operation, ensure the client has the metadata needed to make a valid request.

## 9. Avoid overly generic relations like related or action

`related` is a valid relation in the registry, yet its meaning remains broad. If the client needs to distinguish invoices, customers, and payments, using `related` for all of them does not tell the client which link to choose.

Ambiguous example:

```json
{
  "_links": {
    "related": [
      { "href": "/orders/order-42/invoice" },
      { "href": "/customers/customer-7" },
      { "href": "/payments/payment-5" }
    ]
  }
}
```

The client has to guess the target based on the URI or array order.

Representation with more specific semantics:

```json
{
  "_links": {
    "https://api.example.com/rels/invoice": {
      "href": "/orders/order-42/invoice"
    },
    "https://api.example.com/rels/customer": {
      "href": "/customers/customer-7"
    },
    "https://api.example.com/rels/payment": {
      "href": "/payments/payment-5"
    }
  }
}
```

You can use the `related` relation when the relationship truly only means "is related" and the client does not need deeper categorization. If the client must make decisions based on the relationship type, define specific relations.

Similarly, `action` does not say what the action is. Use `approve`, `cancel`, `refund`, or relation URIs with a clear vocabulary.

## 10. Do not let UI labels dictate semantics

Another anti-pattern is using a display label as the relation:

```json
{
  "_links": {
    "Cancel order now": {
      "href": "/orders/order-42/cancel"
    }
  }
}
```

Display labels can change with language, UX design, or wording adjustments. The client should not have to compare display strings to locate an operation.

Separate the machine-readable relation from the human-facing title:

```json
{
  "_links": {
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel",
      "title": "Cancel order now"
    }
  }
}
```

If the client needs a multilingual interface, you can provide a localized `title` or appropriate display metadata. The relation itself stays stable, independent of translations.

## 11. Using CURIEs to shorten extension relations in HAL

HAL supports CURIEs to represent long relation URIs with a prefix. For example:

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
      "href": "/orders/order-42/cancel"
    },
    "acme:invoice": {
      "href": "/orders/order-42/invoice"
    }
  }
}
```

Clients can expand `acme:cancel` using the CURIE template into the full relation URI. A CURIE only shortens how the relation is serialized; it does not alter the semantics or the underlying identifier URI.

In Spring HATEOAS, `CurieProvider` and `DefaultCurieProvider` can be configured to publish prefixes for extension relations. When using CURIEs:

- The prefix must be stable and advertised in the response.
- The template must expand to the correct relation URI.
- Do not reuse the same prefix for two different vocabularies.
- Documentation must still explain the relation's semantics.
- Clients must handle full relations or CURIEs according to the HAL conventions they support.

Do not use CURIEs to mask an undefined vocabulary. Shortening a name does not make a relation more meaningful.

## 12. Conditional relations must be documented

Some links appear only when business state or access permissions allow them. This is valid hypermedia behavior, but the conditions must be clear.

For example:

| Relation | State condition | Permission condition |
|---|---|---|
| `cancel` | Order is in `PENDING` or `CONFIRMED` state | Principal has cancel permission |
| `invoice` | Invoice has been issued | Principal has permission to view invoices |
| `approve` | Request is `WAITING_FOR_APPROVAL` | Principal has approval authority |
| `refund` | Payment is captured and not yet refunded | Principal has refund permission |

The client needs to understand that optional links may be absent. It should not treat a missing link as a serialization error when publication conditions are not met.

Conversely, if a relation is guaranteed to always appear for a resource type and the assembler accidentally omits it, that is a contract bug. Documentation should distinguish required links from optional links and describe the conditions for each.

Hiding a link does not replace authorization. A client might retain an old URI or construct a request directly; the target endpoint must still verify permissions and state at request time.

## 13. Designing a relation catalog

For APIs with many resources and actions, maintain a relation catalog to avoid duplicate names, inconsistent meanings, or relations defined inside a single assembler only.

A catalog entry can use the following structure:

| Attribute | Content |
|---|---|
| Relation URI | Stable URI identifying the relation |
| Short name | Short name used in internal discussion |
| Description | Semantics of the relationship |
| Source resource | Representation type that may contain the link |
| Target | Target resource type or endpoint |
| Method / affordance | GET, POST, PATCH... and request schema if it is an action |
| Availability | State, permission, and feature conditions |
| Errors | Status codes or problem types that may be returned |
| Compatibility | Rules for preserving or evolving semantics |

Example catalog:

| Relation URI | Short name | Source → target | Semantics |
|---|---|---|---|
| `https://api.example.com/rels/cancel` | `cancel` | Order → Cancel operation | Request cancellation of the current order |
| `https://api.example.com/rels/invoice` | `invoice` | Order → Invoice | Access the issued invoice |
| `https://api.example.com/rels/customer` | `customer` | Order → Customer | Access the customer owning the order |
| `https://api.example.com/rels/approve` | `approve` | Approval → Approval operation | Approve a pending request |

The relation catalog can be maintained alongside API documentation and reviewed during contract changes. When adding a new relation, verify whether older clients can safely ignore unknown relations. When changing semantics, evaluate versioning and migration.

## 14. Testing the relation contract with MockMvc

Tests should verify that meaningful relations appear in the right places, point to the right targets, and disappear when conditions no longer hold.

Example where a user allowed to cancel receives the relation:

```java
@Test
@WithMockUser(authorities = "ORDER_CANCEL")
void exposesCancelRelationWhenOrderCanBeCancelled() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath(
                    "$._links['https://api.example.com/rels/cancel'].href"
            ).exists());
}
```

A user with read-only permissions does not receive the cancel relation:

```java
@Test
@WithMockUser(authorities = "ORDER_READ")
void omitsCancelRelationForReadOnlyPrincipal() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath(
                    "$._links['https://api.example.com/rels/cancel']"
            ).doesNotExist());
}
```

Verify that the self relation is not replaced by a hard-coded URI or an arbitrary relation:

```java
@Test
void publishesSelfRelationForCurrentOrder() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href")
                    .value(endsWith("/orders/" + orderId)));
}
```

These examples assume the test context includes appropriate order fixtures, services, security configuration, and assemblers. If the API uses CURIEs, the JSON key for the extension relation may be `acme:cancel`; assertions must match the actual representation and also test that the CURIE template is published.

## 15. Testing semantics, not just link presence

A test that only asserts `_links` exists can miss an incorrect relation. For example, a `/orders/42/cancel` link appearing under the `invoice` relation would still pass an overly generic assertion.

For each important relation, tests should verify:

1. Exact relation key.
2. `href` points to the right target type.
3. `title`, if present, is display metadata only, not the relation identifier.
4. The link appears when business conditions are satisfied.
5. The link is omitted when state or permissions forbid it.
6. Affordances or form templates accurately describe the HTTP method and request media type for write operations.
7. The target endpoint still enforces authorization independently.

JSONPath can be used to assert a specific relationship:

```java
.andExpect(jsonPath(
        "$._links['https://api.example.com/rels/invoice'].href"
).value(endsWith("/invoice")));
```

For a large relation catalog, you can build data-driven contract tests from the project's registry. Every relation in the catalog needs at least one test verifying its representation and one test covering its absence condition if it is an optional relation.

## 16. Common mistakes

**Using `link1` or `action`.** Clients cannot tell which relationship is represented. Choose a standard relation or an extension URI with clear semantics.

**Inferring meaning from URL paths.** Clients become coupled to internal routes. Use the relation to identify the relationship and `href` for navigation.

**Using `title` as the relation.** Labels may change or be translated. Keep machine-readable relations stable and reserve `title` for humans.

**Using `related` for every resource.** Clients cannot distinguish invoices, customers, and payments. Use domain-specific relations when semantics need differentiation.

**Embedding resource IDs in relations.** The vocabulary explodes per instance. Keep IDs in `href`; the relation only describes the relationship type.

**Changing relation meaning while keeping the same URI.** Older clients may perform unintended behavior. Keep semantics stable or define a new relation with a migration plan.

**Using a `cancel` relation without describing the request.** Clients know the purpose but not the method or body. Publish an affordance or HAL-FORMS template.

**Publishing links without clear conditions.** Clients do not understand why a link appears intermittently. Document state and authorization conditions.

**Assuming a hidden link provides security.** Clients can still call an old URI directly. The endpoint must re-check permissions and state.

**Creating CURIEs without publishing a vocabulary.** Shortening an unclear relation still leaves its meaning ambiguous. Maintain a relation catalog and stable profiles/docs.

**Testing only that links exist.** A link may carry the wrong relation or point to the wrong target. Test the relation, href, conditions, and affordances.

## 17. Design principles

- Treat relations as part of the public API contract.
- Prefer IANA relations when their defined semantics match.
- Use stable extension URIs for domain-specific relationships.
- Keep relation, `href`, and `title` distinct.
- Avoid vague relations like `link1`, `action`, or `data`.
- Do not infer semantics from URLs or internal method names.
- Maintain a relation catalog and documentation for extension relations.
- Keep relations stable when routes change but semantics stay the same.
- Introduce a new relation when semantics change significantly.
- Use affordances or HAL-FORMS to describe the method and request body of actions.
- Document link publication conditions by state and permissions.
- Test relation keys, targets, availability, and endpoint authorization.

## Conclusion

Meaningless links force clients to guess from URLs, titles, or JSON positions, tying the hypermedia contract to implementation details. In Spring HATEOAS, use standard relations where appropriate and stable extension URIs for custom vocabularies; keep semantics separate from `href` and `title`; and document publication conditions along with operation affordances. A relation catalog and MockMvc contract tests help catch links with the wrong meaning, wrong target, or wrong context. When relations are clearly designed, clients can navigate by the API contract even as routes and internal structures change.

## References

- [IANA Link Relation Types Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 6573 – The Item and Collection Link Relations](https://www.rfc-editor.org/rfc/rfc6573.html)
- [Spring HATEOAS Reference – Links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links)
- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [JSON Hypertext Application Language (HAL) – Internet-Draft](https://datatracker.ietf.org/doc/html/draft-kelly-json-hal-11)
