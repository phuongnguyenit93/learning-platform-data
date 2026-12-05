# Resource Boundary in Spring HATEOAS

A **resource boundary** defines what an API resource represents, what identity it has, what data it exposes, and which resources or actions a client can navigate to. When designing a REST API, this boundary governs how endpoints are partitioned, representations are structured, link relations are placed, and access permissions are enforced.

In Spring HATEOAS, resource boundaries are expressed through representation models and hypermedia links. A resource can link to child resources, related resources, or available operations. Clients discover those links from the current representation instead of knowing the entire URL layout ahead of time.

Resource boundaries should reflect domain language and API usage needs. They should not be dictated solely by database table names, JPA entities, or controller counts.

## 1. What Is a Resource Boundary?

A REST resource is an identifiable concept that clients can reference via a URI. A resource typically has state, representations, and interactions defined by the API contract.

Example in a sales system:

- An order is a resource with its own identifier and state.
- The list of items in an order can be a sub-collection accessed in the order's context.
- A payment can be its own resource because it has an independent lifecycle, state, and business rules.
- Canceling an order can be advertised as a link to a command endpoint or a cancellation request resource.

Relationships between resources can be visualized as follows:

```mermaid
flowchart LR
    O["Order resource"] -->|"order-items relation"| I["Order items collection"]
    O -->|"payment relation"| P["Payment resource"]
    O -->|"cancel relation"| C["Cancellation operation/resource"]
```

The diagram illustrates navigation links. It does not require every resource to be stored in a separate table or a separate service. API boundaries are communication contract decisions; internal storage and implementation may differ.

A good resource boundary answers these questions:

1. What stable identity does the resource have?
2. Which state belongs to the resource?
3. Which operations make sense in the context of this resource?
4. Which resources should be accessed independently, and which only need to appear in a representation?
5. Who is allowed to view or modify the resource?
6. Which links does the client need to continue the workflow?

## 2. Distinguishing API Resource Boundaries from Domain and Aggregate Boundaries

These three kinds of boundaries are often related, yet they are not identical.

| Boundary type | Purpose | Example |
|---|---|---|
| Domain boundary | Partitions business scope and ubiquitous language | Sales, payments, shipping |
| Aggregate boundary | Protects invariants and state consistency in the domain model | Order aggregate managing OrderLine items |
| API resource boundary | Defines resources and representations accessible to clients | `/orders/42`, `/payments/91` |

An aggregate typically has an aggregate root as its entry point to protect invariants. However, you do not have to expose every aggregate as a separate API resource, nor create an endpoint for every entity inside an aggregate.

For example, `Order` can be the aggregate root and `OrderLine` its internal elements. The API can expose full line-item details inside the order representation, or expose the line-item collection at `/orders/{orderId}/items` when clients need to access, paginate, or filter them separately.

Conversely, a composite API representation can pull data from multiple aggregates. An order detail page might show order details, payment status, and shipping status even though that data belongs to different domains or services. In this case, the representation model acts as a read model serving a use case.

Therefore, determine API boundaries based on how clients use resources and the contract that must be maintained. Domains and aggregates supply business rules for the API to honor, while the representation model decides what gets exposed over HTTP.

## 3. Criteria for Choosing Resource Boundaries

No single formula fits every API. The criteria below help determine when a concept deserves its own URI, when it should be embedded data, and when it should be represented only via a link.

### Identity and Lifecycle

If a concept has a stable identity, can be referenced from multiple places, and has its own lifecycle, it usually fits well as an independent resource.

For example, a payment has its own ID and can be queried from an order, a transaction, or a reconciliation screen. Hence, `Payment` usually has its own URI such as `/payments/91`. The order can provide a `payment` relation pointing to that URI.

If an object only has meaning inside an aggregate and is not accessed independently, a nested representation or sub-collection may fit better. A line item might be identified only within an order's scope, such as `/orders/42/items/3`.

### Invariants and Business Ownership

If modifying an object must uphold invariants of the aggregate root, the API should keep the operation within that aggregate's context. For instance, updating a line item's quantity may require checking the order status and total amount. The endpoint can live under `/orders/{orderId}/items/{itemId}`, while the service still enforces the rules of the `Order` aggregate.

If a concept is owned by another bounded context, the API can represent it as a related resource and navigate via links. Do not let one service arbitrarily mutate internal data owned by another service.

### Data Volume and Query Patterns

Large collections requiring filtering, sorting, or pagination should generally have their own endpoint. Embedding thousands of elements in a parent representation makes responses bloated, hard to cache, and hard to load on demand.

Conversely, a few small attributes that are always needed to display the parent resource and do not require separate querying can be embedded in the representation model.

### Independence of Change

If a slice of data has a different contract, rate of change, or access policy from its parent resource, consider splitting it into a separate resource. This lets clients fetch only what they need and lets each resource evolve under its own contract.

### Access Permissions

If a resource has its own access policy, the API must reflect the corresponding security boundary. For example, a user may view an order without having permission to view detailed payment data. In that case, the order representation should not embed sensitive payment data just because the two objects are business-related.

Having a link to a related resource also does not mean every user has permission to access it. The target endpoint must authenticate and authorize independently.

## 4. Choosing Nested Resource, Top-Level Resource, or Embedded Data

The three common organizational approaches compare as follows:

| Organization style | When it fits | Example |
|---|---|---|
| Nested resource | Child object only makes sense within the parent resource's context | `/orders/42/items/3` |
| Top-level resource | Object has an independent identity, lifecycle, or access policy | `/payments/91` |
| Embedded representation | Small data frequently consumed together with the parent resource | Summary `items` inside the order response |

### Nested Resource

Example:

```http
GET /orders/42/items
GET /orders/42/items/3
```

The URI structure shows that items are accessed within the order's context. This is a reasonable choice if items lack global identity or every operation must check order invariants.

Avoid nesting paths deeply just to mirror object graphs. A URI like `/customers/7/orders/42/items/3/discounts/5` couples the API to the entire internal ownership tree. If a child resource has its own identity, give it a direct URI and link to it from the parent resource.

### Top-Level Resource

Example:

```http
GET /payments/91
```

A payment can be referenced from an order, a transaction, or a report. Giving the resource its own URI allows different clients to discover it through one consistent contract. The order simply provides a `payment` link relation pointing to the payment URI.

### Embedded Representation

For example, an order can return summary fields for its items:

```json
{
  "id": 42,
  "status": "PENDING",
  "items": [
    {
      "sku": "KB-01",
      "name": "Keyboard",
      "quantity": 2
    }
  ]
}
```

Embedded data saves client round-trips when fields are always consumed together. However, if items need pagination, separate editing, or distinct access control, expose a link to the item collection or item resource.

Embedded representations and links can coexist. A response can include a few summary fields along with an `order-items` relation so clients can open the full collection when needed.

## 5. Designing URIs and Relations Around Resource Boundaries

URIs should be stable and express resource identity. For example:

| URI | Meaning |
|---|---|
| `/orders` | Orders collection |
| `/orders/42` | A single order |
| `/orders/42/items` | Collection of items belonging to the order |
| `/orders/42/items/3` | A single item in the order |
| `/payments/91` | A payment |
| `/orders/42/cancellations` | Collection of cancellation requests or cancellation resources per API design |

Path names are only part of the contract. With HATEOAS, clients should obtain URIs from links inside representations. A client can start from a known entry point and then follow relations such as `orders`, `order-items`, `payment`, or a cancellation action relation.

Standard relations can use registered names such as `self`, `collection`, `next`, or `related`. Application extension relations should have stable URIs, such as:

- `https://api.example.com/rels/order-items`
- `https://api.example.com/rels/payment`
- `https://api.example.com/rels/cancel`

API documentation should describe relation meanings, target resource types, media types, and how clients use links. Changing an endpoint's URI can have minimal client impact if the relation remains stable and clients follow server-returned links. Changing relation semantics or data structures still constitutes a contract change.

## 6. Representing Resource Boundaries with Spring HATEOAS

Spring HATEOAS lets you define custom representation types extending `RepresentationModel`. These types contain only the data the API intends to expose; the assembler adds links to related resource boundaries.

Example defining an order model:

```java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

import java.math.BigDecimal;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderRepresentation
        extends RepresentationModel<OrderRepresentation> {

    private final Long id;
    private final String status;
    private final BigDecimal total;

    public OrderRepresentation(
            Long id,
            String status,
            BigDecimal total) {
        this.id = id;
        this.status = status;
        this.total = total;
    }

    public Long getId() {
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

The model exposes only ID, status, and total amount. Internal fields such as connection metadata, processing flags, audit columns, or sensitive payment details are not automatically exposed over HTTP.

Next, the assembler builds links for the parent resource, sub-collection, and related resources:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderRepresentationAssembler
        implements RepresentationModelAssembler<Order, OrderRepresentation> {

    private static final String ORDER_ITEMS_REL =
        "https://api.example.com/rels/order-items";
    private static final String PAYMENT_REL =
        "https://api.example.com/rels/payment";
    private static final String CANCEL_REL =
        "https://api.example.com/rels/cancel";

    @Override
    public OrderRepresentation toModel(Order order) {
        var model = new OrderRepresentation(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        model.add(
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel()
        );

        model.add(
            linkTo(methodOn(OrderItemController.class).all(order.getId()))
                .withRel(ORDER_ITEMS_REL)
        );

        if (order.getPaymentId() != null) {
            model.add(
                linkTo(methodOn(PaymentController.class)
                    .one(order.getPaymentId()))
                    .withRel(PAYMENT_REL)
            );
        }

        if (order.canBeCancelled()) {
            model.add(
                linkTo(methodOn(OrderCancellationController.class)
                    .create(order.getId()))
                    .withRel(CANCEL_REL)
            );
        }

        return model;
    }
}
```

In the example:

- `self` identifies the order resource itself.
- `order-items` navigates to the item collection within the order's context.
- `payment` points to the payment if the order has an associated payment.
- `cancel` is advertised when the order's state allows submitting a cancellation request.

`Order`, `OrderController`, `OrderItemController`, `PaymentController`, and `OrderCancellationController` are illustrative components representing the application's domain and controllers. When implemented, the methods referenced inside `methodOn` must exist and carry matching Spring MVC mappings.

## 7. Controllers and Endpoints Along Chosen Boundaries

Controllers expose endpoints per resource type. Abridged example:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderRepresentationAssembler assembler;

    OrderController(
            OrderService orderService,
            OrderRepresentationAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    OrderRepresentation one(@PathVariable Long id) {
        return assembler.toModel(orderService.findById(id));
    }
}

@RestController
@RequestMapping("/orders/{orderId}/items")
class OrderItemController {

    private final OrderItemService itemService;

    OrderItemController(OrderItemService itemService) {
        this.itemService = itemService;
    }

    @GetMapping
    CollectionModel<OrderItemRepresentation> all(
            @PathVariable Long orderId) {
        // Fetch the items belonging to the order and build the representation.
        throw new UnsupportedOperationException("Illustrative example");
    }
}

@RestController
@RequestMapping("/payments")
class PaymentController {

    private final PaymentService paymentService;

    PaymentController(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @GetMapping("/{id}")
    PaymentRepresentation one(@PathVariable Long id) {
        // Return the representation of the payment.
        throw new UnsupportedOperationException("Illustrative example");
    }
}
```

The structure above demonstrates two boundary styles: items are accessed in the order's context, whereas payments have a top-level URI. Another API might give items an independent URI if items need to be referenced and managed outside an order's context.

A state-changing operation can be modeled in several ways. For instance, `POST /orders/{id}/cancellations` creates a cancellation request as a business resource. A simpler API might use a command endpoint such as `POST /orders/{id}/cancel`. HATEOAS does not mandate a single URL pattern; what matters is consistent HTTP semantics, advertised relations, and request/response contracts.

## 8. HAL Representation for Related Boundaries

With HAL JSON, links are placed under `_links`. An order response can look like:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "https://api.example.com/rels/order-items": {
      "href": "https://api.example.com/orders/42/items"
    },
    "https://api.example.com/rels/payment": {
      "href": "https://api.example.com/payments/91"
    },
    "https://api.example.com/rels/cancel": {
      "href": "https://api.example.com/orders/42/cancellations"
    }
  }
}
```

The client does not need to assemble `/orders/{id}/items` or infer the payment URI from the order ID. It reads the appropriate relation and follows the provided `href`.

If the client needs only summary data, the representation can embed a portion of data while still providing a link to the full resource. For large sets, the relation points to a collection endpoint so the client can paginate and filter independently.

## 9. Resource Boundaries and Access Control

A resource boundary is also a security boundary that must be protected. A user permitted to view an order is not necessarily permitted to view every resource related to that order.

For example:

- The buyer can view the order status and items.
- The finance team can view payment details.
- The shipping carrier can view the shipping address and waybill details within its granted scope.
- Support staff can view limited data according to policy.

The assembler can receive user context or resolved permission details to decide which links appear. However, hiding a link is only a way of advertising navigation capabilities. The target endpoint must independently enforce authentication, authorization, resource ownership, and business preconditions. Never rely on a link being hidden from the client to protect data.

Pay special attention to direct access by ID. If a client swaps `/payments/91` for `/payments/92`, the server must verify the caller has access to payment 92. This is object-level access control, commonly associated with IDOR/BOLA vulnerabilities when omitted.

## 10. Resource Boundaries and API Evolvability

Clear resource boundaries help an API change its internal implementation while preserving how clients navigate. For example, payments might move from a monolithic module into a standalone service. As long as the orders API continues advertising the `payment` relation with a valid target URI, clients do not need to know which service handles that resource.

Similarly, the item collection can change how it paginates or routes requests. Clients follow the `order-items` link from the order and then follow pagination links returned by the collection. The contract still needs to preserve the relations and semantics clients rely on.

Changes that can break the contract include:

- Removing or changing the meaning of a relation that clients rely on.
- Changing public data structures in a way that breaks clients.
- Changing access policies such that clients can no longer reach a resource.
- Changing media types or affordance structures without a compatibility mechanism.

Therefore, treat resource boundaries as part of API contract design. Document and test URIs, relations, media types, representation data, and permission rules.

## 11. Testing Resource Boundaries

Tests should confirm that the API exposes the designed boundaries accurately. With MockMvc, you can test the link from an order to its item collection:

```java
mockMvc.perform(
        get("/orders/42").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/order-items'].href"
    ).exists());
```

Beyond link existence, verify:

- Child resources appear only within the proper context.
- Resources with independent lifecycles have their own URIs and relations from related resources.
- Embedded data contains no internal fields or sensitive information.
- Action links appear only when state and permissions allow advertising the action.
- Target endpoints still deny unauthorized access even when callers construct URIs manually.
- Collection endpoints preserve filters, sorting, and pagination in navigation links.
- Extension relations keep consistent semantics across API versions.

Test both success responses and out-of-scope access attempts. That confirms resource boundaries exist in actual API behavior, not merely in diagrams or controller names.

## 12. Resource Boundary Design Checklist

Before implementing a new resource, review:

- Does the resource have a stable identity and URI?
- Does it have an independent lifecycle or business rules?
- Which aggregate or bounded context does it belong to?
- Do clients need to access it independently, paginate it, or filter it?
- Which data should be embedded, and which should be exposed via links?
- Which relation accurately describes the link from the current resource?
- Which users may view and perform actions on the resource?
- Do endpoints enforce object-level authorization and business preconditions?
- Can the URI, relation, and representation contracts evolve without breaking clients?

Well-defined resource boundaries help an API expose the exact business concepts, data, and navigation capabilities clients need. Spring HATEOAS supports expressing those boundaries through representation models, assemblers, and link relations. When API boundaries are designed clearly, clients can discover related resources by contract while the application retains full control over its domain structure, storage model, and internal access policies.
