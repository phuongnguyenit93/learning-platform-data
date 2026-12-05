# The Hypermedia Constraint (HATEOAS)

The hypermedia constraint is part of the uniform interface in REST, commonly expressed as the principle **Hypermedia as the Engine of Application State (HATEOAS)**. According to this principle, the client discovers the next steps of an interaction by reading hypermedia controls in the response, such as links and forms. The server provides controls appropriate to the resource and current business state.

This changes how clients navigate an API. Instead of assembling URLs according to a path structure previously published by the server team, the client starts from a known entry point, reads the link relations, and follows the link that matches its goal. Responses therefore both carry data and guide meaningful transitions.

In Spring HATEOAS, `RepresentationModel`, `EntityModel`, `CollectionModel`, `Link`, and affordances are the building blocks used to construct those controls. This lesson focuses on the meaning of the hypermedia constraint, how clients use links, how the server advertises actions according to state, and how to test this contract.

After this lesson, you will be able to:

- Explain HATEOAS and its role in the REST uniform interface.
- Distinguish between a resource, a resource representation, a link relation, and an affordance.
- Describe an interaction flow where the client navigates using links provided by the server.
- Design links that reflect business state using Spring HATEOAS.
- Choose between HAL and HAL-FORMS depending on the level of interaction detail the client needs.
- Test navigability and stability of a hypermedia contract.

## Why is the hypermedia constraint needed?

An API can return valid JSON and use HTTP properly while still forcing clients to know every URL upfront. For example, a client always calls `/orders/42`, then assumes that paying requires sending `POST` to `/orders/42/pay`, and canceling requires sending `DELETE` to `/orders/42`. These paths and rules become duplicated knowledge across each web app, mobile app, or integration service.

When the server changes paths, moves payment to a separate resource, or updates the business workflow, every client encoding the old rules may have to be updated and re-released. It is also harder for the server to express that an action is only available in certain states.

HATEOAS solves the discovery problem by having responses advertise links and controls relevant to the current context. The client still needs to understand the meaning of link relations and its business goals, but it does not need to know the exact URL of every step in advance.

For example, a client processing an order can:

1. Call the API entry point URI configured in the application.
2. Read the link with the `orders` relation to fetch the order list.
3. Select an order and follow its `self` link.
4. Read the returned controls. If the order is awaiting payment, the response may provide a `pay` control; once paid, that control no longer appears.
5. Follow the appropriate control, sending a request using the method and payload described by the media type.
6. Read the new response to discover the updated state and next steps.

The server decides the business state and advertised actions at the moment the response is created. The client uses that information to navigate. This is a discovery and interaction-flow mechanism, not an authorization mechanism: the server must still authenticate, authorize, and re-check business conditions on every request.

## Hypermedia in the uniform interface

The REST uniform interface has four interrelated aspects:

| Aspect | Question answered | Example |
| --- | --- | --- |
| Resource identification | Which resource is being referenced? | URI `/orders/42` |
| Manipulation through representations | Which representation does the client exchange to read or modify the resource? | Order JSON and HTTP method |
| Self-descriptive messages | What information tells the recipient how to interpret the message? | Status code, headers, media type, and body |
| Hypermedia as the engine of application state | Where can we go or what step can be taken next? | Link relations, link templates, or forms/actions |

These aspects complement one another. URIs identify resources, representations describe data, metadata helps interpret messages, and hypermedia indicates available transitions. Merely adding an arbitrary `url` field to JSON is not enough to create a good hypermedia interface: the client needs to know how that link relates to the current resource and how to use it.

### Resources, representations, and application state

These three concepts should not be conflated:

- **Resource:** a concept exposed by the API, such as an order or a collection of orders.
- **Representation:** data exchanged to describe a resource at a point in time, such as JSON containing an order's ID, description, and status.
- **Client-side application state:** the client's current position in an interaction flow, such as viewing the order list, inspecting details, or performing payment.

HATEOAS enables the client to move from one interaction state to another through controls in the representation. An order response can describe the business status `PENDING_PAYMENT` while also providing a link to order details and a control to start payment.

Do not interpret this to mean the server must store all of the client's screen or session state. The client can still hold its own UI state. What matters is that resource transitions and API actions are discovered via hypermedia rather than hardcoded in client code.

## Links and link relations

A hypermedia link describes the relationship between the current resource (context) and a destination (target). In HTTP, link formats typically carry a URI alongside a link relation type. The relation tells what the link means, while the URI tells where the client can go.

Some commonly used relations:

| Relation | Common meaning |
| --- | --- |
| `self` | The current resource itself |
| `collection` | The collection containing the resource |
| `item` | An item within a collection |
| `next` | The next page or part |
| `prev` | The previous page or part |
| `first` / `last` | The first or last page |
| `related` | A related resource |
| `edit` | Destination used for editing according to the API contract |

Registered relations can use short names from the IANA registry. APIs can also define extension relations using organization-controlled URIs, such as `https://api.example.com/rels/pay`. Using URIs reduces the risk of two APIs assigning different meanings to the same custom name. API documentation should explain the semantics of extension relations so clients interpret them correctly.

A relation describes the relationship between context and target; the relation name alone does not fully define the HTTP method, request schema, or authorization rules. For example, a link with relation `payment` might point to a payment resource for reading details. To describe the operation that initiates payment, the API needs an explicit control contract, such as an affordance or form specifying the method and input fields.

Clients should select links by relation and business goal, then use the provided URI. Clients should not rely on the link's position in JSON, the order of entries inside `_links`, or how the server names path variables.

### Standard links and extension links

Standard relations have widely published semantics, enabling many clients and tools to share the same understanding. For domain-specific actions, extension relations expressed as URIs are a good choice. For example, an order management API might define:

```text
https://api.example.com/rels/pay
https://api.example.com/rels/cancel
https://api.example.com/rels/invoice
```

Documentation at relation URIs should describe purpose, availability conditions, related media types, and how clients use the control. A relation URI serves to identify semantics; it is not necessarily an endpoint to send requests to.

Do not reuse an existing relation for a new meaning merely because the old name sounds close. When semantics change incompatibly, define a new relation and allow clients to adopt it gradually. This preserves the contract across client and server versions.

## Hypermedia controls: links, templates, and affordances

A hypermedia control is an element in a representation that allows a client to discover or execute a transition. Common forms include:

- **Link:** indicates a destination and its relation to the current resource.
- **Templated link:** provides a URI template with variables for the client to fill in, commonly used for searching or filtering.
- **Form or affordance:** describes an operation, including the method and input data the client can send.
- **Embedded resource:** embeds the representation of a related resource inside the response so the client can read it immediately without issuing a separate request; embedded resources can still carry their own link relations.

Links and affordances serve different purposes. A link typically answers "where is the related resource?". An affordance additionally answers "how can I interact with the target and what data is required?". A hypermedia format supporting only basic links may suffice for navigation, whereas business flows requiring data entry often benefit from form/action representations.

### A link is not synonymous with an HTTP command

A basic HAL link typically provides an `href` and a relation. It does not by itself state that the client must use `POST`, which JSON fields to send, or which validation rules apply. Clients should not guess HTTP methods solely from a relation name.

If an API advertises an `edit` link, the client still needs a clear contract for how editing works. That information can come from media type documentation, affordances, forms, or accompanying API descriptions. When the server needs to advertise an available action directly in the response, affordances attach operation descriptions to the relevant link.

### Affordances and available actions

An affordance describes an interaction capability available on a resource. It can include the HTTP method, content type, operation title, and input properties. For example, an order awaiting payment can provide a `pay` affordance with `POST` and a required `paymentMethod` field. A paid order will no longer advertise that operation.

Affordances reflect what the server indicates is available when the response is generated. Between the time the client reads the response and sends the request, data may change. The server must always re-check conditions and return an appropriate status code if the operation is no longer valid.

## Hypermedia representations with HAL and HAL-FORMS

The representation format dictates how links and controls are encoded in the body. Spring HATEOAS supports HAL and HAL-FORMS, alongside other hypermedia representation styles.

### HAL: links and embedded resources

HAL JSON uses `_links` to represent links and `_embedded` to hold embedded related resources. Example:

```json
{
  "id": 42,
  "description": "Mechanical keyboard",
  "status": "PENDING_PAYMENT",
  "_links": {
    "self": { "href": "/orders/42" },
    "collection": { "href": "/orders" },
    "https://api.example.com/rels/pay": {
      "href": "/orders/42/payment"
    }
  }
}
```

In this example, `self` points to the current order, `collection` points to the collection, and the extension relation `pay` advertises a payment-related destination. This is an example of links; from this HAL structure alone, the client does not yet know the HTTP method or request schema for the payment operation.

HAL can represent multiple links for the same relation, link titles or type hints, templated links, and embedded resources. When using HAL, responses are typically sent with the `application/hal+json` media type. Clients should negotiate and check the media type rather than guessing formats from URL extensions.

### HAL-FORMS: describing operations and input data

HAL-FORMS extends the HAL representation to describe operation templates. A template can specify a name, HTTP method, content type, and properties the client must supply. Illustrative example:

```json
{
  "_links": {
    "self": { "href": "/orders/42" }
  },
  "_templates": {
    "pay": {
      "title": "Pay order",
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "paymentMethod",
          "prompt": "Payment method",
          "required": true
        }
      ]
    }
  }
}
```

This is a simplified example illustrating template semantics. Real HAL-FORMS responses must conform to the media type schema and application configuration. The commonly used HAL-FORMS media type is `application/prs.hal-forms+json`.

HAL fits when clients primarily need to discover resources and follow links. HAL-FORMS is useful when clients need to know which method an operation uses and which properties must be sent. Format selection should be guided by client interaction needs and support across the API consumer ecosystem.

## Applying the hypermedia constraint in Spring HATEOAS

Spring HATEOAS provides Java models for attaching links to resource representations. `RepresentationModel<T>` is the base class capable of holding links; `EntityModel<T>` wraps a single object; `CollectionModel<T>` represents a collection. `Link` holds a URI and relation. `RepresentationModelAssembler` centralizes converting domain objects into hypermedia representations.

A key aspect of applying HATEOAS is building links according to business state. For example, an order can only be paid when its status is `PENDING_PAYMENT`. The assembler can advertise the payment link when this condition holds:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        EntityModel<Order> model = EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("collection"));

        if (order.status() == OrderStatus.PENDING_PAYMENT) {
            model.add(linkTo(methodOn(PaymentController.class)
                .pay(order.id())).withRel("https://api.example.com/rels/pay"));
        }

        if (order.status() == OrderStatus.DRAFT) {
            model.add(linkTo(methodOn(OrderController.class)
                .cancel(order.id())).withRel("https://api.example.com/rels/cancel"));
        }

        return model;
    }
}
```

The snippet assumes the application already defines `Order`, `OrderStatus`, `OrderController`, `PaymentController`, and their corresponding methods. It illustrates how business conditions determine which links appear. `linkTo(methodOn(...))` builds URIs from controller mappings, while `withRel(...)` attaches semantics to the link.

The links in this example are still basic HAL links. If the client needs to know that `pay` uses `POST` with a `paymentMethod` field, add affordances and choose a media type capable of representing operations, such as HAL-FORMS. Do not assume a relation URI describes the entire request on its own.

The controller can use the assembler to return the representation model:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<Order> one(@PathVariable Long id) {
        Order order = orderService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return assembler.toModel(order);
    }
}
```

As a result, link-building rules live in one place and can be reused across multiple endpoints. For lists, the assembler can also convert each item into an `EntityModel` and wrap them in a `CollectionModel`, while adding pagination links such as `next` and `prev` when corresponding pages exist.

### Advertising controls by state, not client guesswork

Suppose an order lifecycle has the following states:

| State | Controls that may be advertised | Controls that should not be advertised |
| --- | --- | --- |
| `DRAFT` | `submit`, `cancel` | `ship`, `refund` |
| `PENDING_PAYMENT` | `pay`, `cancel` if policy permits | `refund`, `ship` |
| `PAID` | `ship`, `request-invoice` | `pay` |
| `SHIPPED` | `track` | `pay`, `ship` |
| `CANCELLED` | `self`, `collection` | `pay`, `ship`, `cancel` |

This table is only an illustrative business model. A real application must determine controls based on state, user permissions, inventory, deadlines, and other conditions. Two users with different permissions can receive different affordances for the same order state.

Omitting a control when an action is unavailable helps clients avoid offering futile choices. However, do not treat an omitted link as a security mechanism. A client might retain a URL from an older response or craft a request directly. The server must reject invalid operations even when the client knows the endpoint.

## How do clients consume hypermedia?

A HATEOAS client needs to know the entry point, supported media types, and the semantics of the relations it cares about. Upon receiving a response, the client follows a general process:

1. Inspect the status code and media type to determine how the response can be parsed.
2. Parse the representation according to the negotiated format, such as HAL.
3. Find the relation matching the business goal, such as `orders`, `self`, or the extension relation `pay`.
4. Extract the URI from the link instead of concatenating URL strings manually.
5. If an affordance/form is present, read the method, content type, and input properties before sending the request.
6. Send the request and read the subsequent response to continue navigating.

A client does not have to handle every relation the server may send. It can ignore unknown relations as long as it properly processes the required relations in the contract it supports. When encountering an unknown extension relation, the client can skip that control or display an appropriate fallback behavior.

HATEOAS also does not mean clients need zero domain knowledge. Clients still need to know goals such as "pay order" and understand which relation represents that goal. What is reduced is coupling to specific addresses and hardcoded URL sequences.

## HATEOAS supports API evolvability

When clients rely on relations and controls instead of URL structures, the server gains more room to reorganize endpoints. For example, payment might initially live at `/orders/42/pay`; later the server moves it to `/payments/9`. If responses continue advertising the `pay` relation with the new URI and clients follow the link, clients do not need to know about the path change.

Hypermedia supports contract evolution in several ways:

- **URI changes:** the server can change path structures while continuing to emit the corresponding relation.
- **Workflow changes:** the server can introduce a confirmation step or redirect to a new service by updating controls in the response.
- **State-driven controls:** clients receive the exact actions available at interaction time rather than inferring them from status codes or URLs.
- **Optional extensions:** the server can add new relations; older clients can ignore unfamiliar relations if the contract allows it.
- **Pagination and navigation:** `next`, `prev`, `first`, and `last` links let the server adjust pagination mechanics without clients computing URLs manually.

HATEOAS does not automatically make every change backward compatible. Changing a relation's semantics, removing a relation clients depend on, or altering a media type's schema can still break clients. APIs must publish stable relations, clearly document required/optional controls, and plan migrations for incompatible changes.

Design guidelines:

- Keep relation semantics stable across versions.
- Use dedicated relation URIs for extension semantics and publish descriptive documentation.
- Do not require clients to depend on the order or position of links in the body.
- Add new relations in a backward-compatible manner; clients should ignore relations they do not understand.
- Remove old relations only after executing a migration plan for active consumers.
- Use affordances/forms when clients need operation descriptions and input schemas, rather than expecting clients to guess HTTP methods.
- Maintain server-side permission and business rule checks for every request.

## Testing the hypermedia constraint

Hypermedia tests must verify discoverability and navigability, not merely check that JSON contains a `_links` field. A response might contain links with wrong relations, wrong URIs, or links that fail to reflect business state.

With Spring MVC Test, you can verify media types, relations, and advertised URIs:

```java
@Test
void pendingOrderExposesPayControl() throws Exception {
    mockMvc.perform(get("/orders/{id}", 42)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links['https://api.example.com/rels/pay'].href")
            .exists());
}
```

The test above assumes order 42 is in `PENDING_PAYMENT` state and test data has been prepared. Add a test for the paid state to verify the `pay` control is no longer advertised:

```java
@Test
void paidOrderDoesNotExposePayControl() throws Exception {
    mockMvc.perform(get("/orders/{id}", 43)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links['https://api.example.com/rels/pay']")
            .doesNotExist());
}
```

Beyond testing individual responses, include navigation flow tests. Start from the entry point URI, follow the `orders` relation, pick an item, follow `self`, read the `pay` relation, and execute the operation using affordances if available. Such tests confirm clients can discover the workflow from responses rather than relying on URLs hardcoded in tests.

Contract verification checklist:

1. Responses use the exact advertised media type and can be parsed by clients.
2. Resources contain valid `self` relations.
3. Relations point to the right targets and retain consistent semantics across versions.
4. Action links appear only for valid states and permissions.
5. Links or affordances describe enough information for clients to execute operations.
6. Custom relations have descriptive documentation and stable identifiers.
7. Clients can follow links through the business flow without constructing URIs themselves.
8. Clients safely ignore new relations they do not yet support.
9. The server still rejects unauthorized or invalid requests even when clients call endpoints directly.

## Common misconceptions

**HATEOAS means the client needs to know nothing about the API.** The client still needs to know media types, business goals, and the semantics of the relations it uses. HATEOAS reduces coupling to URLs and hardcoded navigation sequences.

**Returning a list of URLs is already hypermedia.** Clients need to know how each URL relates to the current resource. Relations and media types supply the semantics so clients understand the controls.

**A relation is the HTTP method.** A relation describes the relationship between context and target. Methods and input payloads must be described by an appropriate contract, such as affordances or forms.

**If a link appears, the user is definitely allowed to execute it.** Links are navigation hints emitted at the time the response is created. The server must still authenticate and authorize at request processing time.

**No link means the endpoint does not exist.** An absent link usually means that control is not advertised in the current context. The endpoint may still exist for other states, other users, or clients with different permissions.

**HATEOAS automatically guarantees backward compatibility.** Evolvability relies on stable relation semantics, clear media types, and contract compatibility rules. Changing semantics or dropping controls clients require can still break integrations.

**HAL fully describes every action.** Basic HAL describes links and embedded resources. When you need to describe HTTP methods and input properties, use affordances together with a suitable format like HAL-FORMS.

## Conclusion

The hypermedia constraint requires REST responses to provide controls enabling clients to discover resources and transition between interaction states. Link relations describe the meaning of targets; affordances and forms further describe how to perform actions. The server advertises controls based on state and context, while the client chooses matching relations and follows the provided URIs.

Spring HATEOAS supports building this contract with `RepresentationModel`, `EntityModel`, `CollectionModel`, `Link`, assemblers, and affordances. When designing, keep relation semantics stable, emit controls accurately according to business rules, select suitable media types, and test navigation flows as part of the API contract. As a result, clients can adapt far better when the server changes URIs or internal workflows.
