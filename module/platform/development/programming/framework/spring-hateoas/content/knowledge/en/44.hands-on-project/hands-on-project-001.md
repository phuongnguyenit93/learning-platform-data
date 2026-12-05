# Choosing API Resources

Before writing controllers or assemblers, decide which resources the API will expose and how clients can discover them. If the resource model is poorly chosen, subsequent steps often lead to URIs mirroring database tables, CRUD endpoints for every class, confusing links, or an API where clients must manually assemble paths to complete a workflow.

This hands-on exercise initializes the Spring HATEOAS project with an online store order management problem. The goal is to turn business requirements into a resource model with clear identity, state, relationships, and navigation paths. The outcome of this lesson is a resource and URI design so that subsequent lessons can implement representations, links, collections, affordances, and tests.

## Project Context

The store needs an API for the following client groups:

- A web application for staff to view and process orders.
- A customer application to view orders, products, and delivery status.
- A warehouse/logistics service to receive approved orders and update shipments.
- A payment service to record payments and refund status.

Main flows:

1. Staff create an order for a customer.
2. Staff view order details and line items.
3. An authorized approver executes approve or cancel when the state allows.
4. After approval, the order can be handed over to logistics and a shipment is created.
5. Customers track their orders, shipments, and payments.
6. Staff search orders by status, customer, time, and pagination.

This scope is sufficient to practice resource modeling, without requiring modeling every detail of an e-commerce system. There is no need to include internal concepts in the API that lack a clear client need.

## Starting from Client Needs

Do not start by listing database tables. Record what clients want to see or perform:

| Need | Question to answer |
| --- | --- |
| View orders | Is there a collection resource for filtering and pagination? |
| View a single order | Does the order have a stable identity and self link? |
| View items in an order | Do items have their own lifecycle or exist only within an order's scope? |
| View customers | Can a customer be accessed independently from multiple flows? |
| Track delivery | Does a shipment have its own state and identity? |
| View payments | Does a payment have its own history, state, and operations? |
| Approve or cancel an order | Which actions are valid in each state and who is allowed to perform them? |

From each need, determine whether the client requires a readable representation, a collection to search, a referenceable resource, or an action that changes state. A noun appearing in the domain does not necessarily have to become a top-level API resource.

## Criteria for Selecting a Resource

A concept is suitable to expose as a resource when it has one or more of the following characteristics:

- **Identity:** clients need a stable reference to a specific object.
- **Lifecycle:** the object has an independently meaningful state and lifecycle.
- **Addressability:** clients need to read, track, or link to it via a URI.
- **Ownership/relationship:** the object has clear relationships with other resources.
- **Representation:** clients need a dedicated data view, not just a field in a parent resource.
- **Operations:** there are dedicated operations or state transitions that need to be exposed.

A resource API is a public model serving clients, not a mirror of persistence structures. One aggregate can be represented by multiple resources; multiple tables can be combined into one representation; a join table does not necessarily need its own URI.

### Resource or Attribute?

Ask yourself: do clients need to bookmark or share this concept's URI? Does it have its own state or access permissions? Can it continue to exist after the parent resource changes? If the answers are mostly no, it may simply be an attribute or an embedded item.

For example:

- Order.status is an attribute of order; there is no need for /statuses/{id} just to represent a status value.
- OrderItem usually belongs to the lifecycle of order. If clients only interact with items within an order's scope, the /orders/{orderId}/items collection is enough.
- Shipment has a tracking code and an independent delivery status. Clients have reason to follow a separate shipment resource.
- Payment has its own transaction ID, status, timestamp, and history. It usually fits a separate resource.

## Building the Resource Inventory

For the store problem, an initial inventory might look like this:

| Resource | Identity | Lifecycle | How to expose |
| --- | --- | --- | --- |
| Order | orderId | PENDING, APPROVED, SHIPPED, CANCELLED | Top-level item and collection. |
| Order item | itemId within an order | Usually follows order lifecycle | Subresource of order or embedded item. |
| Customer | customerId | Independent of order | Top-level item and collection. |
| Product | productId | Independent of order | Top-level item and collection. |
| Shipment | shipmentId | CREATED, IN_TRANSIT, DELIVERED, FAILED | Top-level item, linked from order. |
| Payment | paymentId | PENDING, AUTHORIZED, CAPTURED, REFUNDED, FAILED | Top-level item, linked from order. |

Order is the central aggregate in the ordering flow. OrderItem is typically managed inside this aggregate: quantity or price at the time of purchase belongs to the order's snapshot. Product is an independent catalog resource; a current product should not replace the locked-in price or name in an old order.

Shipment and Payment have their own lifecycles, updated by different processes. Therefore, order can link to them without embedding the entire history in every order response.

This inventory is an initial design hypothesis. If product requirements change, adjust it based on client needs and ownership, rather than keeping a resource just because it appeared in the table.

## Choosing Collection, Item, Subresource, and Association

Four common forms:

| Form | When to use | Example |
| --- | --- | --- |
| Collection resource | Clients need to search or create multiple items of the same type | /api/orders |
| Item resource | A single object with its own identity | /api/orders/{orderId} |
| Subresource | Data belonging to a parent resource's scope or lifecycle | /api/orders/{orderId}/items |
| Association resource/view | Clients need to navigate a relationship between two resources | /api/customers/{customerId}/orders |

### Collection and Item

Collection URIs typically use plural nouns:

~~~http
GET /api/orders
~~~

A collection response can contain embedded items and links to each item, along with pagination links:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-42",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "/api/orders/o-42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/api/orders?page=0&size=20"
    },
    "next": {
      "href": "/api/orders?page=1&size=20"
    }
  }
}
~~~

An item URI has a stable identity:

~~~http
GET /api/orders/o-42
~~~

Do not use a collection index as an identity such as /api/orders/0; collection order can change when filtering, sorting, or adding new data.

### Subresource

Order items usually only make sense within an order. Clients can retrieve them via:

~~~http
GET /api/orders/o-42/items
~~~

If an item has no separate lifecycle, there is no need to add /api/order-items/{itemId} just to mirror a database key. When an item truly needs to be referenced independently across multiple workflows or has its own permissions and lifecycle, consider a top-level URI.

Nested paths should express clear ownership or access scope. Avoid deep nesting such as /customers/{id}/orders/{id}/items/{id}/discounts/{id}. When URIs become deep, give independent-identity resources their own URIs and connect them via links.

### Association View

A customer has many orders, but orders are not child data created anew on every customer read. An association collection can be exposed:

~~~http
GET /api/customers/c-7/orders
~~~

This is a view of orders related to the customer. Each item still points to its canonical URI /api/orders/{orderId}. There is no need to duplicate orders under a nested URI if the same resource can be navigated via links.

## Initial URI Design

A clean URI map for the project:

~~~text
/api
  /orders
    /{orderId}
      /items
      /approval
      /cancellation
  /customers
    /{customerId}
      /orders
  /products
    /{productId}
  /shipments
    /{shipmentId}
  /payments
    /{paymentId}
~~~

Meaning:

- /api is the entry point for clients to discover top-level collections.
- /api/orders is the order collection; supports filtering, sorting, and pagination.
- /api/orders/{orderId} is the canonical item resource.
- /api/orders/{orderId}/items are the items belonging to the order.
- /api/orders/{orderId}/approval and /cancellation are targets for state transition operations in this example.
- /api/customers/{customerId}/orders is an association view.
- /api/products/{productId}, /api/shipments/{shipmentId}, and /api/payments/{paymentId} are independent item resources.

URIs are a public contract. Do not put table names, schemas, Java packages, or microservice names into paths. Use lowercase, plural nouns for collections, and identifiers that do not expose internal meaning.

### Filter and Pagination Belong to the Collection

Search criteria are query parameters of the collection:

~~~http
GET /api/orders?status=PENDING&customerId=c-7&page=0&size=20&sort=createdAt,desc
~~~

Filtering does not change an order's identity. The URI above represents a filtered collection result; each item still has its own self URI. When the server generates next, prev, first, and last links, preserve the necessary filters and sort parameters.

## Don't Turn Every Operation into a CRUD Resource

HTTP methods express how clients interact with a resource:

| Need | Design approach |
| --- | --- |
| Read collection | GET /api/orders |
| Read single order | GET /api/orders/{orderId} |
| Create order | POST /api/orders |
| Update allowed attributes | PATCH /api/orders/{orderId} or an appropriate update contract |
| Approve order | Follow the approve link on the order and send POST to the published target |
| Cancel order | Follow the cancel link when state allows and send POST to the published target |
| View shipment | Follow the shipment link to the shipment resource |
| View payment | Follow the payments link to the payment resource/collection |

Do not create endpoints like /getOrders, /createOrder, or /approveOrder just so the path repeats the HTTP method or function name. Likewise, do not let clients directly edit the status field via PATCH if state transitions must obey business rules such as inventory checks, approval permissions, or payment.

In the example, /approval and /cancellation are command targets. If an operation produces a decision record with its own identity and history, you can model Approval or Cancellation as a resource created via POST and returning the new resource's Location. Choose the representation based on lifecycle and history access needs.

A plain HAL link only provides a relation and an href; it does not self-describe the HTTP method or request schema. If clients need to discover methods and inputs, expose affordances using an appropriate format like HAL-FORMS or clearly document them in the API contract. Regardless of whether a link appears, the server must still check permissions and state when receiving a command.

## State Model for Deciding Links

Resource selection needs to consider the full lifecycle. For orders, an initial state machine:

~~~text
Order:
          approve
PENDING ------------> APPROVED ------------> SHIPPED
   |
   | cancel
   v
CANCELLED

Shipment:
CREATED ----------> IN_TRANSIT ----------> DELIVERED
   |
   +-------------------------------------> FAILED
~~~

This is a simplified model. Detailed delivery status belongs to Shipment; Order only keeps an aggregated status appropriate for store operations. Clearly decide the source of truth so that two resources do not own the same detailed state and produce conflicting updates.

Action links are exposed according to state and permissions:

| Order state | Links that can be exposed | Notes |
| --- | --- | --- |
| PENDING, authorized approver | approve, cancel | Only when business conditions still hold. |
| PENDING, read-only user | No approve/cancel | Still has self, customer, items. |
| APPROVED | Link to shipment or action to create shipment if eligible | No longer has approve. |
| SHIPPED | shipment, optionally track | Track status on Shipment. |
| CANCELLED | self, customer, items | Do not expose approval or shipping actions. |

Clients do not need to guess the next state by constructing URLs themselves. They inspect the available relations and follow the corresponding link. The absence of a link signals that the action is currently not advertised; the endpoint must still authenticate and reject unauthorized requests.

## Defining Relations for the API

A relation indicates the meaning of a link, not just the endpoint name. Prefer standard relations when semantics match:

| Relation | Meaning |
| --- | --- |
| self | Current representation. |
| collection | Collection containing the item. |
| item | An item in a collection. |
| next, prev, first, last | Page navigation. |

Relations such as customer, items, shipment, payments, approve, and cancel carry domain-specific semantics. Define stable relation URIs or use CURIEs to shorten them when serializing HAL. Relation documentation should state the purpose, target, associated HTTP method or affordance, and conditions for appearance.

HAL example for an order pending approval:

~~~json
{
  "id": "o-42",
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "/api/orders/o-42"
    },
    "collection": {
      "href": "/api/orders"
    },
    "curies": [
      {
        "name": "ex",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "ex:customer": {
      "href": "/api/customers/c-7"
    },
    "ex:items": {
      "href": "/api/orders/o-42/items"
    },
    "ex:approve": {
      "href": "/api/orders/o-42/approval"
    },
    "ex:cancel": {
      "href": "/api/orders/o-42/cancellation"
    }
  }
}
~~~

Once the order is APPROVED, the representation can omit ex:approve and add ex:shipment if the shipment has been created. Do not keep an old action link just because the route still exists.

The JSON example uses the CURIE ex to shorten relation URIs. When implementing in Spring HATEOAS, configure the corresponding CurieProvider; if not configured, serialize relations with full URIs or use registered relations. LinkRelation constants in the assembler use full URIs to preserve stable semantics.

## Mapping the Resource Model to Spring HATEOAS

After finalizing the resource inventory and URIs, begin creating representations. Example order DTO:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderSummary(
        UUID id,
        UUID customerId,
        String status,
        BigDecimal total) {
}
~~~

The assembler turns the DTO into an EntityModel and builds links using controller mappings:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<OrderSummary, EntityModel<OrderSummary>> {

    private static final LinkRelation CUSTOMER =
            LinkRelation.of("https://api.example.com/rels/customer");
    private static final LinkRelation ITEMS =
            LinkRelation.of("https://api.example.com/rels/items");
    private static final LinkRelation APPROVE =
            LinkRelation.of("https://api.example.com/rels/approve");
    private static final LinkRelation CANCEL =
            LinkRelation.of("https://api.example.com/rels/cancel");

    @Override
    public EntityModel<OrderSummary> toModel(OrderSummary order) {
        EntityModel<OrderSummary> model = EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .all()).withRel(IanaLinkRelations.COLLECTION));

        model.add(linkTo(methodOn(CustomerController.class)
                .one(order.customerId())).withRel(CUSTOMER));
        model.add(linkTo(methodOn(OrderController.class)
                .items(order.id())).withRel(ITEMS));

        if ("PENDING".equals(order.status())) {
            model.add(linkTo(methodOn(OrderController.class)
                    .approve(order.id())).withRel(APPROVE));
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.id())).withRel(CANCEL));
        }

        return model;
    }
}
~~~

In the example, OrderController needs mappings one(UUID), all(), items(UUID), approve(UUID), and cancel(UUID); CustomerController needs mapping one(UUID). These DTOs and controllers belong to your application.

Do not build URLs by concatenating strings like "/api/orders/" + id in an assembler when WebMvcLinkBuilder can be used. Calling methodOn(...) keeps links tied to controller mappings when paths change. Custom relations still need stable semantics and corresponding documentation.

The controller skeleton should reflect the chosen URI map:

~~~java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    @GetMapping("/api/orders/{id}")
    EntityModel<OrderSummary> one(@PathVariable UUID id) {
        throw new UnsupportedOperationException("Implement query and assembler");
    }

    @GetMapping("/api/orders")
    CollectionModel<EntityModel<OrderSummary>> all() {
        throw new UnsupportedOperationException("Implement collection query");
    }

    @GetMapping("/api/orders/{id}/items")
    CollectionModel<OrderItemModel> items(@PathVariable UUID id) {
        throw new UnsupportedOperationException("Implement item query");
    }

    @PostMapping("/api/orders/{id}/approval")
    ResponseEntity<Void> approve(@PathVariable UUID id) {
        throw new UnsupportedOperationException("Implement approval command");
    }

    @PostMapping("/api/orders/{id}/cancellation")
    ResponseEntity<Void> cancel(@PathVariable UUID id) {
        throw new UnsupportedOperationException("Implement cancellation command");
    }
}
~~~

This is a signature skeleton to clarify mappings; method bodies throwing UnsupportedOperationException must be replaced with application service calls before running the application. OrderItemModel is a project-defined DTO. Do not put all business logic into the assembler; the assembler determines representations and links based on provided data/policies. The controller receives requests, calls the application service, and returns the appropriate representation or status.

## API Root for Client Resource Discovery

Clients should start from a known entry point, then discover collections by relation:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

class ApiRootModel extends RepresentationModel<ApiRootModel> {
}

@RestController
class ApiRootController {

    @GetMapping("/api")
    ApiRootModel root() {
        ApiRootModel model = new ApiRootModel();

        model.add(linkTo(methodOn(OrderController.class)
                .all()).withRel(
                        LinkRelation.of("https://api.example.com/rels/orders")));
        model.add(linkTo(methodOn(CustomerController.class)
                .all()).withRel(
                        LinkRelation.of("https://api.example.com/rels/customers")));
        model.add(linkTo(methodOn(ProductController.class)
                .all()).withRel(
                        LinkRelation.of("https://api.example.com/rels/products")));

        return model;
    }
}
~~~

This is a minimal root. When the project implements shipment and payment, add the corresponding relations. Clients know /api from initial configuration; subsequent URIs are obtained from links. If using CURIEs, declare an appropriate CURIE provider so clients can understand extended relations.

## Finalizing Design Before Implementation

Before writing additional controllers, complete the following outputs:

### 1. Resource inventory

Record each resource name, identity, owner, lifecycle, and why clients need independent access. Mark which concepts are just fields or embedded items.

### 2. URI map

List collections, items, subresources, and association views. Each URI needs a clear purpose, not merely mirroring a database table.

### 3. Relation catalog

For each relation, record:

| Attribute | Content to specify |
| --- | --- |
| Relation name/URI | Standard name or extended URI. |
| Source | Which resource exposes the link. |
| Target | Whether the link points to a collection, item, or command target. |
| Condition | Which state, permission, or data makes the link appear. |
| Semantics | What the client can do when following the link. |
| Method/input | HTTP method and request metadata if it is an action. |

### 4. State transition map

List valid states, allowed commands, and corresponding relations. Do not force clients to infer an operation from a status field and construct URLs themselves.

### 5. Client traversal

Write a navigation flow without hard-coding child URIs:

1. GET /api.
2. Follow the orders relation.
3. Follow the item relation in the collection.
4. Follow the order's self link.
5. Follow customer or items when needed.
6. If the approve relation is present, send a request according to the advertised method/input.
7. After approval, read the new representation and discover the shipment link if present.

## Hands-on Exercise

Complete the resource model for the project yourself by answering:

1. Which resources have an independent identity and lifecycle?
2. Which concepts should be fields or embedded items?
3. Which collections need filtering and pagination?
4. Which associations need separate links?
5. Which commands change state and which conditions determine available links?
6. Which relations use IANA relations, and which need extended URIs?
7. Which URI does the client start from and which relations does it traverse to complete the approval/shipping flow?

After answering, create your own inventory table and URI map. Compare them with the reference approach in this lesson, and note any differences and reasons. You do not need to keep the sample approach if your project's client requirements justify a more fitting resource model.

## Acceptance Criteria

The resource design is considered ready for the next implementation lesson when:

- Each top-level resource has an independent identity and access purpose.
- Collections, items, subresources, and association views are clearly distinguished.
- URIs use nouns, are stable, and do not expose persistence structure.
- Order items are not separated into an independent resource unless there is a lifecycle/addressability need.
- Products, customers, shipments, and payments are referenced by links when appropriate.
- Action links only appear when state and policy allow.
- Custom relations have stable semantics and documented URIs.
- The API root provides an entry point to discover collections.
- Clients can follow links returned by the server without assembling URIs manually.
- Authorization is still checked at the endpoint, even when the client has received the action link.

## Mistakes to Avoid

| Mistake | Consequence | How to adjust |
| --- | --- | --- |
| Creating one resource per table | The API mirrors persistence and exposes concepts clients do not need. | Start from client needs and lifecycles. |
| Using function-named endpoints like /getOrders | URIs repeat the method and are hard to evolve. | Use collection/item URIs and HTTP methods. |
| Using collection index as ID | Links change when sorting/filtering or adding new items. | Use a stable identity. |
| Nesting URIs too deeply | Clients depend on internal relationship structures. | Give independent resources their own URIs and navigate via links. |
| Embedding all shipment/payment data in every order | Large responses, duplicated data, and poor freshness. | Link to resources with independent lifecycles. |
| Exposing all actions for every state | Clients see operations guaranteed to be rejected. | Generate links based on state and authorization. |
| Treating link hiding as authorization | Clients can call endpoints directly. | Check permissions and state on the server. |
| Using relations like related1, action2 | Clients do not know the semantics. | Use standard relations or documented relation URIs. |
| Letting clients construct /api/orders/{id}/approval | Clients depend on route implementation. | Expose action links/affordances in the representation. |

## Lesson Outcome

After this lesson, the project has an initial resource inventory, URI map, relation catalog, state transition map, and client traversal flow. This forms the foundation for implementing RepresentationModel, EntityModel, CollectionModel, assemblers, and controllers in subsequent parts.

Choosing good API resources enables Spring HATEOAS to express the exact concepts clients need while preserving the server's freedom to change storage and service organization. Finalize resources and semantics before expanding code; every link exposed afterward must accurately reflect the identity, relationships, states, and actions the API commits to.
