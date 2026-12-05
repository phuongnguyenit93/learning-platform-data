# Overlinking

Hypermedia links help clients discover related resources and the next steps advertised by the server. However, adding more links does not mean an API is more RESTful or easier to use. When a representation contains dozens of redundant links, links to every internal field, or actions that cannot be executed in the current state, clients must process unhelpful options and responses grow heavier.

In Spring HATEOAS, `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel` allow adding multiple `Link` instances. Adding links is technically easy; what is harder is deciding which links genuinely belong in the representation, what their relations mean, and whether the client can actually use them in the current context.

Overlinking is an anti-pattern when the number or semantics of links go beyond the client's navigation needs: links do not serve a clear resource relationship or capability, duplicate the same option, expose internal structure, or mislead clients about what can be executed. The goal is to provide enough paths for the workflows the API supports, keep relations stable, and avoid turning `_links` into an endpoint dump.

## What role do links play in HATEOAS?

A link has two core components:

- `href`: the URI or URI template of the target resource.
- `rel`: the link relation describing the relationship between the current representation and the target.

Example:

```json
{
  "id": "ORD-1001",
  "status": "OPEN",
  "_links": {
    "self": {
      "href": "/api/orders/ORD-1001"
    },
    "customer": {
      "href": "/api/customers/C-42"
    },
    "cancel": {
      "href": "/api/orders/ORD-1001/cancellation"
    }
  }
}
```

`self` identifies the resource itself; `customer` indicates the relationship to the customer; `cancel` describes the order cancellation capability published in this context. The client can follow links without assembling URIs according to internal server rules.

Spring HATEOAS represents a link with `Link` and a relation with `LinkRelation`. `RepresentationModel` is the container for links; media types such as HAL determine how they are serialized, for example under `_links`. A link relation carries semantics, not merely a decorative label for a URL. Therefore, a link is useful only when the client can understand the target's relationship and decide whether to follow it.

## When does the number of links become a problem?

There is no fixed number that determines when a response has too many links. A complex workflow resource may need more relations than a simple lookup resource. The problem appears when links add no meaningful navigation capability or force clients to filter through many irrelevant options.

An overlinked response typically exhibits one or more of these signs:

1. Links to every field, getter, or entity attribute, even when clients do not need to navigate to individual fields.
2. Multiple differently named relations pointing to the same URI and expressing the same meaning.
3. Publishing every conceivable operation regardless of resource state or current permissions.
4. Repeating collection, search, export, audit, and admin endpoint links on every item even though the workflow does not need them on every item.
5. Naming relations after controller/method names or implementation names, coupling clients to code structure.
6. Generating numerous URI templates with rarely used or resource-irrelevant parameters.
7. Embedding a large object while also providing multiple links to the same data when there is no need for independent loading.
8. Using a global `RepresentationModelProcessor` to unconditionally add links to every matching model type, even when a link is valid only in certain states.

Higher link counts can enlarge JSON payloads, increase representation construction and serialization time, add network transfer bytes, and force clients to scan more choices. For a collection of `N` items where each item has `L` links, the number of links in the body scales by `N × L`, not counting collection-level links and other metadata. This is why you should evaluate links at both the collection level and the per-item level.

## Anti-pattern 1: Turning _links into an endpoint directory

Some APIs add links for every controller operation simply because the endpoint exists:

```java
EntityModel<OrderView> model = EntityModel.of(OrderView.from(order));

model.add(linkTo(methodOn(OrderController.class).one(order.getId()))
        .withSelfRel());
model.add(linkTo(methodOn(OrderController.class).cancel(order.getId()))
        .withRel("cancel"));
model.add(linkTo(methodOn(OrderController.class).approve(order.getId()))
        .withRel("approve"));
model.add(linkTo(methodOn(OrderController.class).ship(order.getId()))
        .withRel("ship"));
model.add(linkTo(methodOn(OrderController.class).refund(order.getId()))
        .withRel("refund"));
model.add(linkTo(methodOn(OrderController.class).archive(order.getId()))
        .withRel("archive"));
model.add(linkTo(methodOn(OrderController.class).audit(order.getId()))
        .withRel("audit"));
model.add(linkTo(methodOn(OrderController.class).export(order.getId()))
        .withRel("export"));
```

This code exposes every endpoint the controller has, without considering the order's current state. A cancelled order may still receive a `cancel` link; an unpaid order may still receive `refund`; a user without approval rights still sees `approve`.

As a result, the client cannot tell which links are actually usable. The client may invoke an operation guaranteed to be rejected, or have to implement business logic itself to filter links. When that happens, the API has pushed decisions back onto the client that hypermedia is meant to support.

### Better approach: advertise only valid capabilities

Build the representation with a `self` link and add only operations valid in the current state:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    private final OrderPolicy policy;

    public OrderModelAssembler(OrderPolicy policy) {
        this.policy = policy;
    }

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        var id = order.getId();
        var model = EntityModel.of(OrderView.from(order));

        model.add(linkTo(methodOn(OrderController.class).one(id))
                .withSelfRel());

        model.addIf(order.isCancellable(), () ->
                linkTo(methodOn(OrderController.class).cancel(id))
                        .withRel(LinkRelation.of(
                                "https://api.example.com/rels/cancel-order")));

        model.addIf(policy.canApprove(order), () ->
                linkTo(methodOn(OrderController.class).approve(id))
                        .withRel(LinkRelation.of(
                                "https://api.example.com/rels/approve-order")));

        model.addIf(order.hasInvoice(), () ->
                linkTo(methodOn(OrderController.class).invoice(id))
                        .withRel(LinkRelation.of(
                                "https://api.example.com/rels/order-invoice")));

        return model;
    }
}
```

`Order`, `OrderView`, `OrderPolicy`, and the controller methods are example domain types. `isCancellable()`, `canApprove(...)`, and `hasInvoice()` should reflect actual business rules. `addIf(condition, supplier)` constructs and adds the link only when the condition holds; this API is available on Spring HATEOAS `RepresentationModel`.

The relations in the snippet are custom relation URIs owned by the API. If you want short names like `cancel` or `approve` in HAL, configure an appropriate CURIE mapping; do not force clients to guess undefined arbitrary relations.

If the order is `OPEN`, the user has approval rights, and no invoice has been issued yet, the representation can advertise `cancel` and `approve`. Once the order is `PAID`, the `cancel` link may disappear; once the invoice is issued, the `invoice` link may appear. The client reads capabilities from the response instead of inferring the entire state machine itself.

Link conditions should use the same policy as the executing endpoint. A link is only an indicator of current capability, not a security mechanism. The controller/service must still validate permissions and state when an operation request arrives, because clients can call a known URI, use a stale cached response, or bypass the UI.

## Anti-pattern 2: Adding links for every field or internal attribute

An `Order` resource has fields such as `id`, `status`, `createdAt`, `total`, `internalVersion`, and `riskScore`. You should not automatically generate separate links for each field:

```json
{
  "id": "ORD-1001",
  "status": "OPEN",
  "_links": {
    "self": { "href": "/api/orders/ORD-1001" },
    "id": { "href": "/api/orders/ORD-1001/id" },
    "status": { "href": "/api/orders/ORD-1001/status" },
    "createdAt": { "href": "/api/orders/ORD-1001/created-at" },
    "total": { "href": "/api/orders/ORD-1001/total" },
    "internalVersion": { "href": "/api/orders/ORD-1001/internal-version" },
    "riskScore": { "href": "/api/orders/ORD-1001/risk-score" }
  }
}
```

These links turn internal data structures into a set of public endpoints. Clients must make extra requests to read fields that could already be returned in the representation; the server must maintain many tiny endpoints; and the API risks exposing unnecessary implementation details.

Distinguish **data fields** from **resources with an independent lifecycle or relationship**:

- `status` is usually a field on the order; clients do not need a link to `/status` unless there is an independent status resource with its own behavior.
- `customer` can be a related resource with its own URI and lifecycle; a `customer` link is reasonable.
- `invoice` can be a separate document downloaded or viewed independently; an `invoice` link makes sense.
- `audit-history` should be advertised only when specific clients need to view history and are authorized to access it.

If a client needs to modify part of the data, describe the appropriate update capability (such as an affordance/form or action endpoint) instead of creating GET links for every property just to mirror object structure.

## Anti-pattern 3: Publishing links inconsistent with state

An action link is useful only when the action makes sense at the moment the response is produced. Consider an order state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> OPEN: submit
    OPEN --> APPROVED: approve
    OPEN --> CANCELLED: cancel
    APPROVED --> PAID: pay
    PAID --> FULFILLED: ship
    PAID --> REFUNDED: refund
    CANCELLED --> [*]
    FULFILLED --> [*]
    REFUNDED --> [*]
```

If a `FULFILLED` representation still includes `approve`, `cancel`, `pay`, and `ship` links, the client would have to know those links are meaningless in that state. That indicates the server is exposing the entire endpoint diagram rather than capabilities usable from the current state.

A capability table can help decide which links should appear:

| Current state | Capabilities that may be advertised | Capabilities that should not be advertised |
|---|---|---|
| `DRAFT` | `submit`, `edit`, `delete` | `ship`, `refund` |
| `OPEN` | `approve`, `cancel` | `ship`, `refund` |
| `APPROVED` | `pay`, `cancel` if policy permits | `approve`, `refund` |
| `PAID` | `ship`, `invoice`, `refund` if policy permits | `pay`, `approve`, `cancel` |
| `FULFILLED` | `invoice`, `tracking` | `ship`, `cancel` |
| `CANCELLED` | `self`, `collection` | `approve`, `pay`, `ship` |

This table is only an example. Actual rules depend on the domain and policy. You do not need to include links for every possible state transition in the model if clients do not need to know about them or cannot perform them.

## Anti-pattern 4: Confusing links with authorization

Hiding the `delete` link from a user without delete permission prevents the UI from showing an unavailable action. However, it does not stop a user from sending `DELETE` directly to a known URI.

Flawed designs often assume: "If we don't return the link, the user can't call the endpoint." This is an invalid security assumption.

A sound design has two layers:

1. **Hypermedia capability:** advertise only links/affordances appropriate to the state and permissions the server knows for the current request.
2. **Endpoint authorization:** every request still verifies the principal, permissions, tenant, ownership, and resource state before executing the operation.

If permission checks are expensive, avoid calling the same policy repeatedly for each individual link. You can compute an `OrderCapabilities` or policy result once, then use that result to add related links. However, do not cache permissions across users or across requests when security context may change.

## Anti-pattern 5: Duplicate links and inconsistent relations

Consider a response publishing multiple differently named relations that all point to the same operation:

```json
{
  "_links": {
    "cancel": { "href": "/api/orders/ORD-1001/cancellation" },
    "cancelOrder": { "href": "/api/orders/ORD-1001/cancellation" },
    "remove": { "href": "/api/orders/ORD-1001/cancellation" },
    "delete": { "href": "/api/orders/ORD-1001/cancellation" }
  }
}
```

The client does not know which relation represents the primary contract. If those relations are aliases added by the server to accommodate different client teams, each alias becomes a commitment that must be maintained and tested.

Choose a single relation with clear semantics. Use a standard IANA relation when its meaning matches; if you need a custom relation, define a stable custom relation, preferably using a documented URI controlled by the API. Do not introduce new relations merely because controller method names differ.

### Multiple links with the same relation are not always duplication

HAL allows a single relation to hold multiple links when they genuinely point to multiple targets under the same relationship. For example, a shopping cart can have multiple `item` links. Spring HATEOAS can serialize links sharing a relation as an array according to HAL rules.

What you should avoid is repeating the same `rel`/`href` pair or adding multiple relations as aliases for the same capability without reason. Do not merge distinct targets into a single link just to reduce link count; doing so can break navigation.

## Anti-pattern 6: Duplicating collection links on every item

A collection response can carry `self`, `next`, `prev`, and `search` links at the collection level. If every item repeats identical links to the collection or search endpoint, the response bloats without adding useful context.

Unnecessary example:

```json
{
  "_links": {
    "self": { "href": "/api/orders" },
    "search": { "href": "/api/orders/search{?status}" }
  },
  "_embedded": {
    "orders": [
      {
        "id": "ORD-1001",
        "_links": {
          "self": { "href": "/api/orders/ORD-1001" },
          "orders": { "href": "/api/orders" },
          "search": { "href": "/api/orders/search{?status}" }
        }
      },
      {
        "id": "ORD-1002",
        "_links": {
          "self": { "href": "/api/orders/ORD-1002" },
          "orders": { "href": "/api/orders" },
          "search": { "href": "/api/orders/search{?status}" }
        }
      }
    ]
  }
}
```

The `orders` and `search` links at the collection level are already sufficient for the client to initiate a new query. Inside each item, `self` and item-specific capabilities are usually far more valuable.

However, do not strip all collection links from items mechanically. When an item is returned individually from a detail endpoint, a link back to the collection can help the client navigate. Base the decision on the workflow and representation context.

## Anti-pattern 7: Embedding everything while still linking to everything

`_embedded` and `_links` solve different problems:

- Embed data when clients routinely need it alongside the current representation and the additional payload cost is acceptable.
- Use links when related resources can be fetched separately, have independent lifecycles, may be large, or are needed only by some clients.

Embedding the full customer, invoice, shipment, payment, audit log, and product details inside every order turns the response into a massive object graph. If you also include links to each embedded object, the client must choose between data it already received and another endpoint returning the same content.

For instance, an order detail representation can embed a customer summary while providing a link to the full customer resource:

```json
{
  "id": "ORD-1001",
  "customerSummary": {
    "displayName": "Nguyen An"
  },
  "_links": {
    "self": { "href": "/api/orders/ORD-1001" },
    "customer": { "href": "/api/customers/C-42" }
  }
}
```

The client receives the commonly displayed data and can still follow the link when full customer details are needed. How embedding and linking are organized must stay consistent with the media type and API contract; do not embed entire resources just to reduce link count.

## Anti-pattern 8: Creating URI templates for every possible filter

URI templates help clients discover variable names without knowing the URI structure. However, a template containing dozens of parameters unrelated to the current use case causes confusion and complicates the contract.

Overly broad template example:

```json
{
  "_links": {
    "search": {
      "href": "/api/orders/search{?status,customerId,from,to,sort,page,size,includeAudit,includePayments,includeShipment,internalFlag,debug}",
      "templated": true
    }
  }
}
```

Do not expose internal parameters such as `debug` or `internalFlag` to public clients. Include in the template only parameters that the API genuinely supports and that have stable semantics. You can split distinct use cases into separate links, such as `search` and `by-customer`, rather than one unwieldy catch-all template.

## Choosing links by workflow, not endpoint count

Before adding a link, answer these questions:

1. Does the client need to navigate to another resource or invoke a capability?
2. Does this relation have stable semantics that the client can understand without knowing controller names?
3. Is the link valid given the current resource state and authorization context?
4. Does the link duplicate the meaning of an existing relation?
5. Should the link sit at the resource, item, or collection level?
6. Does the client genuinely need the data inline in the response, or just a link to fetch on demand?
7. Does the link expose internal endpoints or implementation details?
8. When the link disappears or its target changes, can the client handle it according to documented semantics?

A practical rule of thumb is to prioritize:

- `self` for the resource itself.
- Links to related resources meaningful to the client.
- Collection or pagination navigation links at the appropriate level.
- Search/template links when clients need to discover query parameters.
- Capability links when an action is valid in the current state and context.
- Affordances when clients need descriptions of an operation's method, inputs, or form.

There is no need to create links just to mirror every controller method, every entity field, or every internal route.

## Organizing links in Spring HATEOAS

### Let the assembler own the resource representation

`RepresentationModelAssembler` is the right place to map a domain object into a representation and attach the links belonging to that resource. This ensures links are produced consistently whether the resource appears in a detail endpoint or inside a collection.

Avoid scattering link construction across controllers, services, and serializers, which can cause the same resource to expose different relation sets without reason. Extract capability calculation into a service or domain policy if state or permission rules are complex; the assembler uses that result to construct links.

### Use RepresentationModelProcessor for scoped cross-cutting concerns

`RepresentationModelProcessor` is useful when a family of resources needs links added from another concern, such as adding a payment link to order representations. However, a processor runs on every model matching its declared type. If a processor adds links unconditionally, it can create overlinking on every resource, including resources not in an eligible state.

Scope processors by model type and business conditions. If a link applies only to a single endpoint or workflow, keeping it in that resource's assembler may be clearer. Do not use a global processor as a dumping ground for every endpoint in the application.

### Use addIf to express conditional capabilities

Spring HATEOAS provides `RepresentationModel.addIf(boolean, Supplier<Link>)` and `addAllIf(...)`. The supplier is invoked only when the condition is true, avoiding unnecessary URI construction:

```java
model.addIf(order.isCancellable(), () ->
        linkTo(methodOn(OrderController.class).cancel(order.getId()))
                .withRel("cancel"));
```

If multiple links depend on the same permission check, evaluate the policy once:

```java
OrderCapabilities capabilities = policy.capabilitiesFor(order);

model.addIf(capabilities.canCancel(), () -> cancelLink(order));
model.addIf(capabilities.canApprove(), () -> approveLink(order));
model.addIf(capabilities.canRefund(), () -> refundLink(order));
```

`OrderCapabilities` is an application-defined type. Grouping policy outcomes avoids repeated permission checks and makes clear which capabilities the representation will advertise.

## Choosing relations with stable semantics

A relation is a contract between server and client. Key principles:

- Use an IANA link relation when a standard relation accurately expresses the relationship.
- Use a custom relation when the domain needs specific semantics; publish documentation or a stable relation URI.
- Do not name relations after Java class names, method names, database tables, or controller paths.
- Do not keep multiple synonymous relations just to support different naming preferences.
- Do not change a relation merely because an endpoint URI was refactored if semantics have not changed.
- Do not reuse one relation for two different behaviors simply because they happen to point to the same URI.

Example of creating standard link relations with `IanaLinkRelations`:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/api/orders/ORD-1001", IanaLinkRelations.SELF);
Link next = Link.of("/api/orders?page=2", IanaLinkRelations.NEXT);
```

For custom relations, you can use an API-owned relation URI:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link cancel = Link.of(
        "/api/orders/ORD-1001/cancellation",
        LinkRelation.of("https://api.example.com/rels/cancel-order")
);
```

The relation URI should remain stable, and documentation at that URI should explain the relationship's semantics. Clients should never have to guess whether `cancel`, `cancelOrder`, and `remove` mean the same thing.

## Measuring the impact of link count

When you suspect overlinking, measure actual responses rather than relying on intuition. Useful metrics include:

| Metric | How to use it |
|---|---|
| Total links per representation | Spot responses with an unusually high number of relations |
| Links per item | Detect collection links duplicated on every element |
| Payload bytes | Evaluate impact on network transfer and caching |
| Serialization duration | Check whether Jackson/HAL overhead grows with link count |
| Unique relation count | Detect relation proliferation |
| Link follow-through rate | Identify rarely used links when appropriate telemetry is available |

Do not remove a link solely because its follow-through rate is low over a short window. A link may be essential for a rare but critical workflow. Usage data should be weighed alongside business requirements, compatibility, and client roles.

For collections, measure both item count and links per item. If page size increases from 20 to 100 and each item carries 8 identical links, payload size can grow noticeably. You can reduce duplication by moving shared links to the collection level, or lower page size if responses become genuinely too large.

## Testing to prevent overlinking regressions

Tests should assert that required links appear, conditional links appear only in appropriate states, and internal links are not exposed.

MockMvc example for an open order:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/ORD-1001")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/cancel-order'].href").exists())
    .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/approve-order'].href").exists())
    .andExpect(jsonPath("$._links.internal-debug").doesNotExist());
```

For a paid or cancelled order, verify that the corresponding capabilities are no longer advertised:

```java
mockMvc.perform(get("/api/orders/ORD-1002")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/cancel-order']").doesNotExist())
    .andExpect(jsonPath(
            "$._links['https://api.example.com/rels/approve-order']").doesNotExist());
```

These snippets assume `mockMvc` is injected and the IDs in the example are backed by fixtures in the corresponding states. If the API allows multiple links under the same relation, tests should verify the expected set of targets rather than assuming every relation has only one link.

In an assembler unit test, you can verify the link count for a relation when the contract requires a single link:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.hateoas.EntityModel;

EntityModel<OrderView> model = assembler.toModel(openOrder);

assertThat(model.getLinks("self")).hasSize(1);
assertThat(model.getLinks(
        "https://api.example.com/rels/cancel-order")).hasSize(1);
assertThat(model.getLinks("internal-debug")).isEmpty();
```

If a relation is allowed to have multiple targets, assert the list of `href` values and relations rather than checking only the count.

## Common mistakes

| Anti-pattern | Consequence | Resolution |
|---|---|---|
| Adding links for every endpoint | Client receives a list of inapplicable operations | Advertise only workflow-relevant capabilities |
| Adding links for every field | Exposes entity structure and causes extra requests | Distinguish fields from independent resources |
| Action links ignoring state | Clients attempt operations guaranteed to fail | Use policy checks to add links conditionally |
| Treating hidden links as security | Endpoints can still be called directly | Endpoint authorization is always mandatory |
| Multiple alias relations for the same URI | Contract is hard to understand and maintain | Choose one stable relation with clear semantics |
| Repeating collection links on every item | Bloated payloads and redundant choices | Place shared links at the collection level when appropriate |
| Embedding the entire object graph | Heavy responses that are hard to cache | Embed what clients need immediately; link separately fetched resources |
| Templates containing every query parameter | Clients struggle to tell which parameters matter | Advertise only parameters supported for the use case |
| Processor adding links unconditionally | Links appear on every model of that type | Scope processors by state and policy |
| Naming custom relations after method names | Clients become coupled to implementation | Name relations after stable domain semantics |
| Stripping links solely to shrink payloads | Breaks client workflows | Measure and trim redundant links while preserving valuable ones |

## Just-enough link design checklist

1. Each link has a `rel` expressing a relationship or capability the client understands.
2. Retain the `self` link and core navigation links of the resource.
3. Add links to related resources only when the client has a reason to discover them.
4. Advertise action links only when current state and policy permit them.
5. Never use links as a substitute for authorization or validation at the endpoint.
6. Avoid relation aliases and purposeless duplicate URIs.
7. Place collection/search/pagination links at the proper representation level.
8. Choose between embedding and linking based on client data-fetching needs.
9. Restrict URI templates to public parameters with stable semantics.
10. Use assemblers or clearly scoped processors to manage links.
11. Measure link count, payload size, and serialization time when responses grow large.
12. Test both required links and links that must be absent based on resource state.

## Conclusion

Overlinking turns hypermedia into a long, redundant, and confusing directory of endpoints. A well-designed representation provides enough links for clients to discover related resources and valid capabilities in the current state. Spring HATEOAS supports organizing this cleanly through `RepresentationModel`, `RepresentationModelAssembler`, `RepresentationModelProcessor`, and `addIf(...)`. Keep relations semantically stable, place links at the right level, embed only what clients need immediately, and always enforce authorization at the endpoint. When links are evaluated against workflows, state, payload size, and client usability, the API stays easy to navigate while avoiding the overhead of unnecessary links.

## References

- [Spring HATEOAS Reference – Links](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.links): link structure, URI templates, and link relations.
- [Spring HATEOAS Reference – Representation Models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models): `RepresentationModel`, `EntityModel`, and `CollectionModel`.
- [Spring HATEOAS Reference – Representation Model Assembler](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.representation-model-assembler): centralizing entity-to-representation mapping.
- [Spring HATEOAS Reference – Representation Model Processors](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.representation-model-processors): adding links after assembly and handling cross-cutting concerns.
- [Spring HATEOAS – RepresentationModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html): `addIf`, `addAllIf`, link querying, and management.
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): link relations and Web Linking semantics.
- [Microsoft Azure Architecture Center – Web API Design Best Practices](https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design#implement-hateoas): discoverability goals and resource navigation via hyperlinks.
