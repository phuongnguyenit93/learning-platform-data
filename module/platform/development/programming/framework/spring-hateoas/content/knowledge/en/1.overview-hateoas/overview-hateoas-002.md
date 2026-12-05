# The Problem HATEOAS Solves

An API can return the right data yet still force the client application to know many details about how to proceed: URLs of related resources, paths to perform operations, the next page of a list, or which actions are allowed in the current state. When those details are hardcoded in the client application, the client and server become tightly coupled to each other's URL structure and internal workflows.

HATEOAS solves that navigation problem by placing links and hypermedia controls into resource representations. The server returns the resource along with paths or actions that are meaningful in the current context. The client starts from a known entry point, reads the links, and follows them instead of constructing URLs from path conventions.

In Spring, Spring HATEOAS provides model types and link-building tools to construct such representations consistently.

## 1. The problem when clients must know API paths upfront

Consider an order management system. The client calls:

```http
GET /api/orders/42
```

The server returns:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000
}
```

To display a cancel button, the client application might infer that the cancellation action resides at:

```http
POST /api/orders/42/cancel
```

This approach seems simple, but it forces the client to know the server's URL conventions and business rules. When the API changes a path, every client application using similar URL construction may need to be updated. When the workflow changes, clients may have to duplicate conditions such as which orders can be canceled, which are paid, or which are in transit.

Several problems commonly arise:

- **Coupling to URL structure:** the client constructs `/orders/{id}/cancel`, `/orders/{id}/payments`, or paths of related resources. URLs become an implicit part of client code.
- **Duplicating state rules:** the client has to infer which operations are available based on `status`. If business rules change, multiple clients may need corresponding changes.
- **Difficult workflow navigation:** a workflow with multiple branches such as creating an order, paying, canceling, shipping, and refunding forces the client to know each path and state transition condition in advance.
- **Difficult discovery of related resources:** from an order, the client has to know how to locate the customer, payment, shipment, or list of orders.
- **Rigid list handling:** the client may construct URLs for the next page, previous page, filters, or sorting instead of receiving the corresponding links from the server.

The core problem is not whether the URLs look clean. The problem is that the client must know the routing scheme and part of the workflow owned by the server in advance.

## 2. HATEOAS embeds navigation information into resource representations

HATEOAS stands for *Hypermedia as the Engine of Application State*. It is a constraint of the REST architectural style: application state and subsequent navigation possibilities are expressed through hypermedia controls included in the representations sent by the server.

Instead of returning only order data, the server can return the data together with links:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "/api/orders/42"
    },
    "collection": {
      "href": "/api/orders"
    },
    "https://api.example.com/rels/cancel": {
      "href": "/api/orders/42/cancel"
    }
  }
}
```

In this example:

- `self` points to the current order resource itself.
- `collection` points to the related collection of orders.
- `https://api.example.com/rels/cancel` indicates the ability to navigate to the cancel action in the current context.

If the order has already been shipped and cannot be canceled, the server can omit the cancel link. The client can rely on the presence of the link to decide whether to display the corresponding action. The server must still validate state and access permissions when receiving a request to perform the action; the presence or absence of a link does not replace security and business checks.

The key point is that the client uses the *link relation* (commonly abbreviated as `rel`) to understand the meaning of the link, and then follows the `href` provided by the server. The client does not need to construct URLs from IDs and guessed path structures.

### Link relations are part of the contract

A URL specifies the destination, while a link relation specifies what that link means. For example:

| Relation | Common meaning |
|---|---|
| `self` | The current resource |
| `next` | The next page |
| `prev` | The previous page |
| `collection` or an API-defined collection relation | The collection containing the resource |
| `payment` | Standard relation for a payment link |
| `https://api.example.com/rels/cancel`, `https://api.example.com/rels/tracking` | API-defined extension relations |

Standard relations can use registered relation names. For application-specific relations, HAL recommends relation URIs or CURIEs; for instance, `https://api.example.com/rels/cancel` can be documented to describe the cancel operation. Short names like `cancel` or `tracking` in a state table are merely readable labels. HATEOAS does not make clients automatically understand all business logic; clients still need to know how to handle the relations they support.

## 3. HATEOAS helps workflows reflect the current state

Suppose an order has the following states and capabilities:

| Order status | Links or actions that may be provided |
|---|---|
| Pending payment | `payment`, `cancel` |
| Paid | `tracking`, possibly no longer `cancel` |
| Shipping | `tracking` |
| Delivered | `review` |
| Canceled | `self`, `collection` |

The table merely illustrates one workflow. An actual system decides which links appear based on state, policies, and user permissions.

When the state changes, the resource representation can change accordingly. The client receives a set of links reflecting the next steps currently advertised by the server. This is useful for workflows with multiple steps, branches, or changes over time.

HATEOAS is also useful for collection resources. A list response can provide `self`, `next`, `prev`, or links to filters. The client only needs to follow the returned link rather than inferring pagination schemes or query structures for the next step.

## 4. Spring HATEOAS supports building link-enabled representations

Spring HATEOAS provides classes and APIs to attach links to resource representations:

| Component | Role |
|---|---|
| `RepresentationModel<T>` | Base class for representation models that can contain links |
| `EntityModel<T>` | Wraps an object or a single resource along with its links |
| `CollectionModel<T>` | Represents a collection of resources along with links |
| `PagedModel<T>` | Represents a collection with pagination metadata |
| `Link` | Represents a link and its relation |
| `RepresentationModelAssembler` | Separates domain-object-to-representation-model conversion logic |

Spring HATEOAS also provides `WebMvcLinkBuilder` to build links based on controller mappings. Consequently, link-building code can reference controller methods rather than concatenating URL strings manually.

The example below illustrates returning an order and adding the cancel link only when the current state permits it:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<Order> one(@PathVariable Long id) {
        Order order = orderService.findById(id);

        EntityModel<Order> model = EntityModel.of(order);

        model.add(
            linkTo(methodOn(OrderController.class).one(id))
                .withSelfRel()
        );

        model.add(
            linkTo(methodOn(OrderController.class).all())
                .withRel("collection")
        );

        if (order.canBeCancelled()) {
            model.add(
                linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("https://api.example.com/rels/cancel")
            );
        }

        return model;
    }

    @GetMapping
    CollectionModel<EntityModel<Order>> all() {
        // Return the collection of orders along with appropriate links.
        throw new UnsupportedOperationException("Illustrative example");
    }

    @PostMapping("/{id}/cancel")
    EntityModel<Order> cancel(@PathVariable Long id) {
        // Execute cancellation logic and return the updated order representation.
        throw new UnsupportedOperationException("Illustrative example");
    }
}
```

In this example:

- `EntityModel.of(order)` creates a representation model for an order.
- `linkTo(...).withSelfRel()` creates the `self` link.
- `withRel("collection")` assigns the standard relation for the link to the collection.
- `withRel("https://api.example.com/rels/cancel")` is added only when the order can be canceled.
- `methodOn(...)` references the controller method so Spring HATEOAS can resolve the URL from the mapping.

The `all()` and `cancel()` methods are abbreviated to focus on link creation. In a real application, you should return DTOs aligned with the API contract and can use `RepresentationModelAssembler` when multiple resources need to be converted using the same rules.

## 5. How do clients use links?

A client typically knows an entry-point URI for the API, such as a root URI configured in the application. From that entry point, it reads the needed relation and follows the link provided by the server.

A processing flow might look like this:

1. Call the entry-point URI to fetch the root representation.
2. Read the link with the `collection` relation.
3. Call the URI in that link to retrieve the order list.
4. Select an order and read the order's links.
5. If the `https://api.example.com/rels/cancel` relation is present, display the cancel action according to the contract supported by the client.
6. Send a request to the URI provided for that relation.

Client-side pseudocode example:

```javascript
const order = await get(orderUrl);
const cancelRelation = "https://api.example.com/rels/cancel";
const cancelLink = order._links[cancelRelation];

if (cancelLink) {
  showCancelAction(async () => {
    await post(cancelLink.href);
  });
}
```

The example assumes the application already knows that the `https://api.example.com/rels/cancel` relation corresponds to a POST operation. A basic HAL link primarily supplies the target and link metadata; it does not fully self-describe the HTTP method, request body structure, or input validation rules. When a client needs to discover both forms and input fields for an operation, the API must use affordances and a representation format that supports that information, such as HAL-FORMS, and the client must support the corresponding format.

## 6. Distinguishing HATEOAS, HAL, and Spring HATEOAS

These three concepts are related but not synonymous:

| Concept | Nature | Question answered |
|---|---|---|
| HATEOAS | REST architectural constraint | How does the client discover state and the next navigation steps? |
| HAL | Hypermedia representation format | How are links and resources encoded in JSON? |
| Spring HATEOAS | Java/Spring library | How do you build resource models, links, and affordances in a Spring application? |

HAL typically represents links inside the `_links` property. The examples above use the HAL structure for illustration. Spring HATEOAS supports building link-enabled models and multiple hypermedia formats; the application must configure or negotiate the media type matching the format the client uses.

Therefore, adding an arbitrary `url` field to JSON does not automatically create a HATEOAS API. What matters is that representations provide hypermedia controls with clear relations and semantics, and that clients actually use them for navigation.

## 7. How far does HATEOAS support API evolution?

When clients rely on relations and follow URIs returned by the server, the server can change path structures without forcing clients to reassemble URLs, as long as the relations and contract semantics the clients depend on are preserved.

For example, the server can move an internal path from `/api/orders/42/cancel` to another path. If the response still provides the `https://api.example.com/rels/cancel` relation with the new URI and the client follows that link, the client does not need to know about the routing change.

However, HATEOAS does not eliminate all forms of coupling:

- The client still needs to understand the media type and data structure it consumes.
- The client still needs to know the semantics of the relations it processes.
- Changes in business semantics or data structures can still affect clients.
- Clients that do not follow links and continue constructing URLs themselves will not receive this navigation benefit.
- Provided links do not replace server-side authentication, authorization, and business checks.

HATEOAS reduces dependence on routing schemes and exposes navigation workflows more explicitly. It is not an automatic mechanism that makes every API change backward-compatible.

## 8. When should you apply it?

HATEOAS is often beneficial when an API has one or more of the following characteristics:

- Multi-step or branching business workflows.
- Action availability depends on resource state.
- Multiple types of clients need to navigate under the same contract.
- The API includes related resources, collections, pagination, or filters.
- The server needs to change routing while preserving published relations.

For a very small internal API with a fixed workflow and a single client deployed in lockstep, the cost of designing relations, media types, and navigation logic may outweigh the benefits. Adoption should be based on actual navigation and contract evolution needs.

## 9. Checklist when designing

When designing a HATEOAS API with Spring HATEOAS, check the following points:

- Every link has a clear and stable relation.
- Clients can start from an entry-point URI and discover subsequent resources.
- Links reflect the current state and context of the resource.
- Pagination or collection navigation links are provided consistently.
- Clients use relations and URIs in responses rather than constructing paths themselves.
- If the HTTP method or input payload for an operation must be described, the chosen hypermedia format and affordances support that information.
- The server still authenticates, authorizes, and checks business conditions for every request.

**Key takeaway:** HATEOAS solves the problem of clients having to know an API's URL structure and navigation steps ahead of time. The server embeds meaningful links into resource representations, while the client discovers and follows those links to continue interacting. Spring HATEOAS helps implement this approach using `RepresentationModel`, `EntityModel`, `CollectionModel`, `Link`, and link-building utilities.
