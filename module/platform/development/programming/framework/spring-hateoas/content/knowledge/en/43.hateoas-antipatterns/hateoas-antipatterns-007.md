# Controller creating too many links in Spring HATEOAS

When a controller loads data, checks business state, checks permissions, and builds a whole list of links all at once, it quickly becomes the bottleneck holding every API decision. Every endpoint repeats `linkTo(methodOn(...))` calls, the list of relations grows ever longer, and changing a route forces edits across multiple controllers.

This is the **controller creating too many links** anti-pattern. The problem is not a fixed numeric threshold on how many links a representation has. The problem arises when the controller owns all hypermedia logic, links are duplicated across endpoints, or responses advertise every route regardless of whether the client can actually use them.

Spring HATEOAS provides `RepresentationModelAssembler`, `RepresentationModelProcessor`, and `WebMvcLinkBuilder` to organize link creation around each representation's responsibilities. This lesson uses an Orders API to spot the warning signs, extract link creation out of controllers, choose where action conditions live, and test the HAL contract after refactoring.

## 1. Links are part of the API contract

In HATEOAS, links tell clients which resources they can navigate to and what relationship exists between the current resource and the link target. A link has at least two essential parts:

- `href`: the URI or URI template of the target resource.
- `rel`: the semantics of the relationship between the current resource and the target.

Example of an order:

~~~json
{
  "id": 42,
  "number": "ORD-0042",
  "state": "AWAITING_PAYMENT",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    },
    "payment": {
      "href": "https://api.example.com/orders/42/payment"
    }
  }
}
~~~

The client does not need to assemble `/orders/{id}/payment` from a URL convention. It reads the `payment` relation and uses the `href` published by the server.

The names `orders` and `payment` in the JSON above are shortened for readability. For API-defined relations, a real contract should use extension relation URIs or clearly published CURIEs.

Because links are part of the contract, every relation needs clear, stable meaning. A response with many links but vague relations makes the API harder for clients to understand. A response with few links that fails to guide clients to the next step also falls short of hypermedia goals.

## 2. Signs the controller is holding too much link logic

A controller begins to bloat when every endpoint method manually constructs all links:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    @GetMapping("/{id}")
    EntityModel<Order> one(@PathVariable Long id) {

        Order order = orderService.findById(id);

        EntityModel<Order> model = EntityModel.of(order);

        model.add(linkTo(methodOn(OrderController.class)
            .one(id)).withSelfRel());

        model.add(linkTo(methodOn(OrderController.class)
            .all()).withRel("orders"));

        model.add(linkTo(methodOn(OrderController.class)
            .cancel(id)).withRel("cancel"));

        model.add(linkTo(methodOn(OrderController.class)
            .changeAddress(id, null)).withRel("changeAddress"));

        model.add(linkTo(methodOn(InvoiceController.class)
            .byOrder(id)).withRel("invoice"));

        model.add(linkTo(methodOn(ShipmentController.class)
            .byOrder(id)).withRel("shipment"));

        model.add(linkTo(methodOn(PaymentController.class)
            .byOrder(id)).withRel("payment"));

        model.add(linkTo(methodOn(OrderHistoryController.class)
            .history(id)).withRel("history"));

        return model;
    }
}
~~~

This code may work, yet the controller is doing too many things at once:

1. Loading the order.
2. Selecting the response payload.
3. Deciding which links are exposed.
4. Knowing the routes of many other controllers.
5. Naming relations.
6. Building each link and attaching it to the model.

When `all()`, `one()`, and `search()` endpoints all return orders, shared links often get copy-pasted. When an invoice route changes, every place building an invoice link may need updating. When cancellation policy changes, conditions for showing the `cancel` link can diverge across controllers.

A controller also easily turns into an append-only link list: whenever a new endpoint appears, someone adds another `model.add(...)` call even if that link does not fit every state or every representation.

## 3. Having many links is not automatically wrong

An order in progress can legitimately have several useful relationships: customer, payment, shipment, invoice, history, and parent collection. Link count depends on the domain and the client's navigation needs.

Evaluate links with these questions:

- Does the client need this relationship to continue its workflow?
- Does the relation accurately describe the purpose of the link target?
- Is the link valid for the resource's current state?
- Is the link added in one consistent place?
- Does the link expose information about resources or actions the client should not know about?
- Are there duplicate links with the same relation and target that add no new semantics?

Do not enforce a rigid limit such as "each resource may have at most five links." Reduce redundant links and unclear relations. If a resource genuinely has several important relationships, the representation can publish them in an organized way.

It is also important to distinguish costs. Creating a `Link` with `WebMvcLinkBuilder` does not automatically execute a database query. However, every serialized link enlarges the payload and increases the number of relations clients must understand. If link-creation logic calls services or repositories per item, query overhead is a separate issue that must be addressed.

## 4. Distinguish three categories of links

Before structuring code, classify the links a representation needs to provide.

| Link category | Purpose | Example |
|---|---|---|
| Navigation | Move to a related resource | `self`, `orders`, `customer`, `invoice` |
| Action | Initiate a business operation | `cancel`, `pay`, `submit`, `approve` |
| Discovery | Find entry points or documentation | `search`, `profile`, `describedby` |

Navigation links are usually tied to resource structure. Action links depend on state and execution permissions. Discovery links help clients locate starting points or understand the contract.

Do not include every controller endpoint in every representation merely because it exists. Choose relationships that are meaningful in the current context.

## 5. Controllers should coordinate requests and responses

A controller should stay focused on the HTTP boundary:

- Accept path variables, query parameters, and request bodies.
- Call application services to execute use cases.
- Select appropriate HTTP status codes and headers.
- Return the representation built by an assembler.

Example after extracting link logic:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderQueryService queryService;
    private final OrderCommandService commandService;
    private final OrderModelAssembler assembler;

    OrderController(
            OrderQueryService queryService,
            OrderCommandService commandService,
            OrderModelAssembler assembler) {
        this.queryService = queryService;
        this.commandService = commandService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable Long id) {
        return assembler.toModel(queryService.findView(id));
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        return assembler.toCollectionModel(queryService.findViews());
    }

    @PostMapping("/{id}/cancel")
    EntityModel<OrderView> cancel(@PathVariable Long id) {
        OrderView updated = commandService.cancel(id);
        return assembler.toModel(updated);
    }
}
~~~

The controller does not need to know whether an order has invoice, shipment, or payment links. It only needs to know which use case to run and which representation to return.

Do not push business logic into the assembler just to make the controller shorter. Cancellation eligibility belongs to a domain/application policy. The assembler uses that policy outcome to decide whether to publish the action link.

## 6. Use RepresentationModelAssembler per representation type

Spring HATEOAS provides `RepresentationModelAssembler<T, D>` to convert a domain object or read model into a `RepresentationModel`. The interface defines `toModel()` and a default `toCollectionModel()` method to convert an iterable of items into a `CollectionModel`.

For the Orders API, create a view model holding only the data to return:

~~~java
public record OrderView(
    Long id,
    String number,
    OrderState state,
    Long shipmentId,
    boolean invoiceAvailable
) {}
~~~

The assembler takes responsibility for building the model and links:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    private static final LinkRelation ORDERS_REL =
        LinkRelation.of("https://api.example.com/rels/orders");

    private static final LinkRelation CANCEL_REL =
        LinkRelation.of("https://api.example.com/rels/order-cancellation");

    private static final LinkRelation INVOICE_REL =
        LinkRelation.of("https://api.example.com/rels/order-invoice");

    private final OrderActionPolicy actionPolicy;

    OrderModelAssembler(OrderActionPolicy actionPolicy) {
        this.actionPolicy = actionPolicy;
    }

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {

        Long id = order.id();
        EntityModel<OrderView> model = EntityModel.of(order);

        model.add(linkTo(
            methodOn(OrderController.class).one(id)
        ).withSelfRel());

        model.add(linkTo(OrderController.class).withRel(ORDERS_REL));

        if (actionPolicy.canCancel(order)) {
            model.add(linkTo(
                methodOn(OrderController.class).cancel(id)
            ).withRel(CANCEL_REL));
        }

        if (order.invoiceAvailable()) {
            model.add(linkTo(
                methodOn(InvoiceController.class).byOrder(id)
            ).withRel(INVOICE_REL));
        }

        return model;
    }

    @Override
    public CollectionModel<EntityModel<OrderView>> toCollectionModel(
            Iterable<? extends OrderView> orders) {

        CollectionModel<EntityModel<OrderView>> collection =
            RepresentationModelAssembler.super.toCollectionModel(orders);

        collection.add(linkTo(OrderController.class).withSelfRel());

        return collection;
    }
}
~~~

Here, the assembler has a clear scope: building the Order representation. It owns `self`, the link back to the collection, and direct actions or relationships of an Order.

`toCollectionModel()` reuses `toModel()` for each element and then adds the collection link. When both list and detail endpoints need the same representation of an order, they share one assembler rather than duplicating link lists.

If an application uses `RepresentationModelAssemblerSupport`, it can leverage helpers for creating models and self links. However, you do not need to extend the support class just to save a few lines of code. Implementing the `RepresentationModelAssembler` interface is usually sufficient for a typical assembler.

## 7. Use methodOn and linkTo instead of hard-coded URLs

Do not build links with scattered URL strings:

~~~java
model.add(Link.of("/orders/" + id).withSelfRel());
model.add(Link.of("/orders/" + id + "/cancel").withRel("cancel"));
~~~

When mappings change, these strings are easy to miss. Manual URI construction also tends to drop the current context path or host.

With Spring MVC, `WebMvcLinkBuilder` provides `linkTo(...)` and `methodOn(...)`:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(id)
).withSelfRel();

Link cancel = linkTo(
    methodOn(OrderController.class).cancel(id)
).withRel(CANCEL_REL);
~~~

`methodOn(...)` creates a controller proxy to record the method mapping being referenced. It does not invoke the real controller method and does not execute the cancellation use case. `linkTo(...)` uses the controller and method mappings to construct the URI.

This keeps links aligned with mappings declared via `@RequestMapping`, `@GetMapping`, `@PostMapping`, and `@PathVariable`. When a route changes, method-referenced link building continues producing the right URI after the application updates.

`methodOn(...)` records an invocation on a proxy; it does not run the controller method. Arguments participate in the URI only according to mappings and annotations, especially `@PathVariable`. For complex query parameters or URI templates, declare `@RequestParam` explicitly and test the generated URI. `WebMvcLinkBuilder` is for Spring MVC; WebFlux applications use the corresponding reactive link builder API.

Do not call controller methods directly as ordinary Java methods to fetch data and build links from the return value. Use the `methodOn(...)` proxy strictly for its intended purpose of URI construction.

## 8. Separate action conditions from link construction

A common mistake is writing business conditions directly inside multiple controllers:

~~~java
if (order.getState() == OrderState.NEW
        || order.getState() == OrderState.PENDING) {
    model.add(cancelLink);
}
~~~

If the same rule appears in multiple endpoints, copies can drift apart when workflows evolve.

Move action eligibility into a shared policy:

~~~java
@Component
class OrderActionPolicy {

    private final CurrentActor currentActor;

    OrderActionPolicy(CurrentActor currentActor) {
        this.currentActor = currentActor;
    }

    boolean canCancel(OrderView order) {
        boolean stateAllowsCancellation =
            order.state() == OrderState.NEW
                || order.state() == OrderState.PENDING;

        return stateAllowsCancellation
            && currentActor.hasAuthority("order:cancel");
    }
}
~~~

The assembler simply asks the policy:

~~~java
if (actionPolicy.canCancel(order)) {
    model.add(linkTo(
        methodOn(OrderController.class).cancel(order.id())
    ).withRel(CANCEL_REL));
}
~~~

The policy should rely on business state and the current actor's permissions. If permission checks require database or remote service calls, avoid calling them once per model inside a collection. Preload or compute permissions by a batch of IDs, or build a capability map for the whole page before running the assembler.

Hiding a link does not replace authorization. The `POST /orders/{id}/cancel` endpoint must still validate permissions and state when a request arrives. Clients can store old links or craft requests directly, so the server must always enforce action rules on the command path.

## 9. Do not publish all actions in every state

A controller may declare `cancel`, `pay`, `ship`, `deliver`, `refund`, and `close` endpoints. That does not mean every order should contain all of those links.

Example:

| Order state | Appropriate actions |
|---|---|
| `NEW` | `submit`, `cancel` |
| `AWAITING_PAYMENT` | `pay`, `cancel` if policy permits |
| `PAID` | `ship`, `cancel` if fulfillment has not started |
| `SHIPPED` | `track`, `confirm-delivery` |
| `DELIVERED` | `request-return`, `download-invoice` |
| `CANCELLED` | Likely only `self`, `orders`, `history` |

This table only illustrates a workflow. Actual rules depend on the domain and the caller's permissions.

A representation with state-aware action links tells the client which next steps are valid. The client does not need to hard-code the entire state machine by inferring from enum names. Still, the state field in the body remains useful for display, reporting, and UI-specific logic.

Do not add action links "just in case." If an operation is not currently available, omit its action link. If an operation is available only to certain roles, the link policy should account for the current actor.

## 10. Choose relations with stable semantics

Relations such as `self`, `next`, `prev`, and `edit` have registered semantics in the IANA Link Relation Registry. When a standard relation accurately describes the relationship, prefer it.

For application-specific relationships such as cancelling an order or accessing an order invoice, define extension relations with stable URIs:

~~~java
private static final LinkRelation CANCEL_REL =
    LinkRelation.of("https://api.example.com/rels/order-cancellation");

private static final LinkRelation INVOICE_REL =
    LinkRelation.of("https://api.example.com/rels/order-invoice");
~~~

Avoid vague relations such as `link1`, `action`, `data`, `related2`, or `button`. Clients need to understand the relationship and purpose of a link without relying on its position in JSON.

Relation documentation should explain:

- What kind of resource or action the relation points to.
- When the server advertises the relation.
- The associated HTTP method and media type if it represents an action.
- Required input data.
- Expected outcomes and possible errors.
- Authorization rules and business state preconditions.

If you want compact extension relation names in HAL, configure CURIEs so clients can resolve the relation URI. Whether using short names or full URIs, semantics must remain stable across route changes.

## 11. Extract shared links into a component when genuinely reused

Some links appear across multiple representation types, such as links to a support page, API documentation, or root collections. If several assemblers build the same link using the same rule, you can extract a small collaborator:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.stereotype.Component;

@Component
class ApiNavigationLinks {

    Link orders() {
        return linkTo(OrderController.class)
            .withRel(LinkRelation.of(
                "https://api.example.com/rels/orders"
            ));
    }

    Link documentation() {
        return Link.of(
            "https://api.example.com/docs",
            IanaLinkRelations.DESCRIBED_BY
        );
    }
}
~~~

Assemblers can use this component:

~~~java
model.add(apiNavigationLinks.orders());
model.add(apiNavigationLinks.documentation());
~~~

Extract only when multiple places genuinely share one rule. If a link appears in only one assembler, keeping it inside that assembler is usually easier to read.

Do not create a catch-all `LinkFactory` with dozens of tiny methods that merely forward one-line `linkTo(...)` calls. Abstractions should capture meaningful rules, such as entry point links, a relation catalog, or resource-type link policies.

## 12. Use RepresentationModelProcessor for links owned by another module

Sometimes an Order representation needs a link owned by a different module. For example, the Payment module wants to add a payment link to an Order while it is awaiting payment. Importing `PaymentController` details into every Order controller and assembler couples the Order module to Payment's route structure.

`RepresentationModelProcessor` can add links after the assembler has built the representation:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class PaymentLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderView>> {

    private static final LinkRelation PAYMENT_REL =
        LinkRelation.of("https://api.example.com/rels/order-payment");

    @Override
    public EntityModel<OrderView> process(EntityModel<OrderView> model) {

        OrderView order = model.getContent();

        if (order != null
                && order.state() == OrderState.AWAITING_PAYMENT) {

            model.add(linkTo(
                methodOn(PaymentController.class).byOrder(order.id())
            ).withRel(PAYMENT_REL));
        }

        return model;
    }
}
~~~

A processor fits well when an independent component needs to enrich a specific representation type with its own links. It prevents dragging every related controller into the core resource's assembler.

Assign a single owner for each relation. If the assembler already adds the payment relation, the processor should not add the same relation and href again.

Do not use processors as a global bucket for every link in the system. If each processor attaches unrelated relations, models become unpredictable again. Each processor should have a clear scope, such as payment links or support links.

A processor should inspect data already on the model and build URIs. Do not call repositories per model inside `process()`, because processors may run across many responses and cause N+1 queries.

With an empty `CollectionModel`, Spring HATEOAS cannot always infer the payload type due to Java type erasure. If a processor must run on empty collections, declare a fallback payload type via `withFallbackType(...)` or construct the collection with an explicit type.

## 13. Split assemblers when a representation spans multiple responsibility areas

If an Order representation genuinely needs several distinct groups of links, split them along business relationships:

- `OrderModelAssembler`: self, collection, and order actions.
- `ShipmentModelAssembler` or a shipment link contributor: shipping relationships.
- `PaymentLinkProcessor`: payment relationships owned by the Payment module.
- `InvoiceLinkContributor`: invoice relationships if they have dedicated rules.

You can create a collaborator accepting the model and required data:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderShipmentLinks {

    void addLinks(EntityModel<OrderView> model, OrderView order) {
        if (order.shipmentId() == null) {
            return;
        }

        model.add(linkTo(
            methodOn(ShipmentController.class)
                .one(order.shipmentId())
        ).withRel(
            LinkRelation.of(
                "https://api.example.com/rels/order-shipment"
            )
        ));
    }
}
~~~

The assembler coordinates the contributors:

~~~java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    private final OrderActionPolicy actionPolicy;
    private final OrderShipmentLinks shipmentLinks;

    OrderModelAssembler(
            OrderActionPolicy actionPolicy,
            OrderShipmentLinks shipmentLinks) {
        this.actionPolicy = actionPolicy;
        this.shipmentLinks = shipmentLinks;
    }

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {
        EntityModel<OrderView> model = EntityModel.of(order);

        model.add(linkTo(
            methodOn(OrderController.class).one(order.id())
        ).withSelfRel());

        if (actionPolicy.canCancel(order)) {
            model.add(linkTo(
                methodOn(OrderController.class).cancel(order.id())
            ).withRel(
                LinkRelation.of(
                    "https://api.example.com/rels/order-cancellation"
                )
            ));
        }

        shipmentLinks.addLinks(model, order);
        return model;
    }
}
~~~

This is a good option when link groups carry separate logic or are reused. If there are only a few simple links, keeping the code inside the assembler is easier to follow. Do not split things up merely because the assembler grew by a few lines.

## 14. Use affordances when links must describe how to perform an action

A standard HAL link communicates a relation and a target URI. It does not by itself fully describe the HTTP method, request body, or input schema.

If the client needs to know whether an action uses `POST`, `PUT`, or `PATCH`, or needs to know the payload structure, consider affordances and a metadata-supporting media type such as HAL-FORMS.

Example attaching an affordance to the self link:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(
    methodOn(OrderController.class).one(order.id())
).withSelfRel()
 .andAffordance(afford(
    methodOn(OrderController.class).cancel(order.id())
));
~~~

The controller method `cancel` must declare the corresponding HTTP mapping and appropriate input/output types. Spring HATEOAS inspects the controller method to generate affordance metadata for supporting media types.

Do not add numerous action links and expect clients to guess HTTP methods and bodies from relations alone. Use affordances when the contract needs to describe interactions, while keeping relations semantically stable.

## 15. Do not use hidden links as a substitute for access control

A design mistake is assuming that omitting a `cancel` link prevents the client from cancelling an order. Clients can keep old links, call known URIs directly, or craft manual requests.

Therefore:

- The assembler only decides which actions should be discoverable in the current representation.
- The application service and security layer check permissions when a request actually arrives.
- The domain layer checks whether state permits the transition.
- The endpoint returns an appropriate error if the action is no longer valid.

Link visibility improves navigation experience and helps clients avoid presenting invalid operations. It is not an authorization mechanism.

Also avoid exposing links to sensitive resources simply because a user can view an Order. Each relation should be evaluated against both read permissions and action execution permissions.

## 16. Avoid link generation that triggers per-item queries

An assembler can produce many links without generating SQL if it relies only on IDs and controller mappings. However, if it calls repositories to check each relationship, query counts grow linearly with the number of items.

Example to avoid:

~~~java
for (OrderView order : orders) {
    boolean hasShipment =
        shipmentRepository.existsByOrderId(order.id());

    if (hasShipment) {
        // Add shipment link.
    }
}
~~~

With 50 orders, this code can issue 50 queries just to check shipments.

Load the required information in batch by ID set:

~~~java
Set<Long> orderIds = orders.stream()
    .map(OrderView::id)
    .collect(Collectors.toSet());

Set<Long> ordersWithShipment =
    shipmentQueryService.findOrderIdsWithShipment(orderIds);
~~~

Then the assembler or link contributor uses that preloaded ID set:

~~~java
if (ordersWithShipment.contains(order.id())) {
    model.add(shipmentLink(order.id()));
}
~~~

The same principle applies to permissions, invoice availability, and payment status. Link construction should never be a reason to issue an extra query per item.

## 17. Test relations rather than counting lines of link-building code

Refactoring can make a controller shorter while accidentally dropping a relation or exposing a link in the wrong state. Tests should focus on the representation contract.

### Unit testing the assembler

~~~java
@Test
void exposesCancellationOnlyWhenPolicyAllowsIt() {

    OrderView order = new OrderView(
        42L,
        "ORD-0042",
        OrderState.NEW,
        null,
        false
    );

    EntityModel<OrderView> model = assembler.toModel(order);

    assertThat(model.getLinks().hasLink(IanaLinkRelations.SELF)).isTrue();
    assertThat(model.getLinks().hasLink(
        LinkRelation.of(
            "https://api.example.com/rels/order-cancellation"
        )
    )).isTrue();
}
~~~

Another test verifies a state where cancellation is disallowed:

~~~java
@Test
void hidesCancellationForDeliveredOrder() {

    OrderView order = new OrderView(
        42L,
        "ORD-0042",
        OrderState.DELIVERED,
        501L,
        true
    );

    EntityModel<OrderView> model = assembler.toModel(order);

    assertThat(model.getLinks().hasLink(IanaLinkRelations.SELF)).isTrue();
    assertThat(model.getLinks().hasLink(
        LinkRelation.of(
            "https://api.example.com/rels/order-cancellation"
        )
    )).isFalse();
}
~~~

These tests verify relationships and business conditions. They do not depend on how many `model.add(...)` lines appear in the implementation.

### MockMvc contract tests

Verify HAL responses at the HTTP level to ensure serialization preserves the expected relations:

~~~java
mockMvc.perform(
        get("/orders/42")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_JSON
    ))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/order-cancellation'].href"
    ).exists());
~~~

For a delivered order, assert that the cancellation relation does not appear:

~~~java
mockMvc.perform(
        get("/orders/43")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/order-cancellation']"
    ).doesNotExist());
~~~

In real tests, prepare fixtures with the appropriate state and actor. If custom relations are shortened with CURIEs, JSONPath assertions must match the exact relation name produced by the serializer.

### Verifying links are actually navigable

Beyond checking `href`, you can read the link from the response and invoke that URI in an integration test. This catches cases where an assembler produces a well-formed URI string whose route does not exist or whose mapping changed.

Do not test by manually concatenating URLs in tests. Read the `href` from the relation in the representation and call the exact URI published by the server.

## 18. Related anti-patterns

| Anti-pattern | Consequence | Resolution |
|---|---|---|
| Each controller builds all links itself | Duplicated logic, hard to change routes | Use per-representation assemblers |
| One giant assembler for all resources | Hard to test and hard to split responsibilities | Split by resource or relationship group |
| Creating links for every endpoint | Noisy payloads and contracts | Choose relations useful in the current context |
| Always publishing actions regardless of state | Clients attempt invalid operations | Use an action policy |
| Using vague relations like `action`, `link1` | Clients cannot infer semantics | Use IANA relations or extension URIs |
| Hard-coding URLs inside controllers | Mappings and URLs easily drift | Use `WebMvcLinkBuilder` |
| Calling repositories inside assemblers/processors | N+1 queries when building collections | Batch-load data by ID set |
| Treating link visibility as authorization | Stale or crafted requests can still hit endpoints | Enforce permissions at the endpoint |
| Unscoped processors adding links | Duplicate relations or links on wrong models | Scope by representation type and ownership |
| Using plain HAL links to describe request bodies | Clients must guess inputs | Use affordances or HAL-FORMS |

## 19. Roadmap for refactoring a controller with too many links

When encountering a controller crowded with `model.add(...)` calls, proceed in order:

1. List existing relations and classify them as navigation, action, or discovery.
2. Determine which relations each representation genuinely needs.
3. Audit for duplicate relations, vague names, and state-invalid links.
4. Move entity/read-model mapping into a `RepresentationModelAssembler`.
5. Move action preconditions into a domain/application policy.
6. Use `WebMvcLinkBuilder` and `methodOn` to reference controller mappings.
7. Extract small collaborators when a link group shares common rules.
8. Use `RepresentationModelProcessor` for cross-cutting links owned by other modules.
9. Preload data and permissions by ID set when needed to avoid per-item queries.
10. Keep the controller focused on requests, use cases, and HTTP responses.
11. Test relations, hrefs, visibility conditions, and link traversal.
12. Document extension relations so clients can rely on them long term.

A controller creating too many links is a sign that hypermedia responsibilities are misplaced or that representations are exposing too many semantically weak relationships. Let controllers coordinate HTTP, assemblers build resource representations, policies decide action availability, and processors add clearly scoped cross-cutting relationships. When relations are chosen for navigation needs, links are built from mappings, and contracts are tested, the API evolves more smoothly while clients continue discovering next steps reliably.

## References

- [Spring HATEOAS Reference — Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder)
- [Spring HATEOAS Reference — Representation model assembler](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-assembler)
- [Spring HATEOAS Reference — Representation Model Processors](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.model-processors)
- [Spring HATEOAS Reference — Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations)
- [Spring HATEOAS API — RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring HATEOAS API — RepresentationModelProcessor](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelProcessor.html)
- [Spring HATEOAS API — WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [IANA — Link Relation Types](https://www.iana.org/assignments/link-relations/)
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
