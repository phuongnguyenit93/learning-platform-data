# Limitations of HATEOAS

HATEOAS (Hypermedia as the Engine of Application State) places links and navigation metadata inside resource representations. Instead of having to know every URI upfront, clients can start from an agreed entry point, read the representation returned by the server, and follow links appropriate to the current state.

Spring HATEOAS supports this design with types such as `RepresentationModel`, `EntityModel`, `CollectionModel`, `Link`, and link builders for Spring MVC. However, the library helps construct hypermedia representations; it does not automatically solve every API design problem. Understanding its limitations helps you choose where to apply HATEOAS and avoid adding complexity that clients cannot leverage.

## 1. What problem does HATEOAS solve?

A data-only API often forces clients to know path structures and call sequences in advance. For instance, after reading an order, an application might construct `/orders/{id}/cancel` itself to cancel the order. When the server changes URI structure, clients must be updated even when business rules have not changed.

With HATEOAS, the server returns the resource along with links meaningful in that context. The client reads the `self` link to identify the resource, `next` to move to the next page, or a domain relation like `cancel` to discover a path related to cancellation. The server can change target URIs without forcing clients to reassemble paths, provided clients actually rely on links and relation semantics.

HATEOAS is most useful when an API has multiple states, steps depend on current state, or the server needs to control which capabilities clients can discover at any given moment.

## 2. Things HATEOAS does not guarantee on its own

| Misleading expectation | Reality |
| --- | --- |
| Clients need to know nothing about the API | Clients still need to know the initial entry point, media type, how to parse representations, and the meaning of the relations they care about. |
| Having a link means the client knows how to perform the operation | A typical HAL link primarily supplies a relation and a URI. It does not necessarily describe the HTTP method, request body structure, data types, or preconditions. |
| If the server changes URIs, all clients adapt automatically | This holds only for clients that follow links and do not depend on fixed URIs. Clients that ignore links remain coupled to the old structure. |
| Links guarantee the operation is permitted | Links do not replace authentication, authorization, or server-side state validation. |
| HATEOAS replaces API documentation and testing | Clients still need contracts for media types, relations, payloads, and errors; the development team still needs behavioral tests. |
| HATEOAS eliminates the need for versioning | Changes to relation semantics, representation structure, or business rules can still break clients. |

These limitations do not diminish the value of HATEOAS. They clarify what hypermedia handles and what still belongs to API contracts, security, operations, and client design.

## 3. A link is not a complete operation specification

In HAL, links usually take the form of a relation (`rel`) paired with an `href`, sometimes with extra attributes such as `type`, `title`, or `hreflang`. The relation states what the link means in the representation. However, a link like `cancel` does not by itself tell the client that it must send `POST`, which fields to include in the body, whether `If-Match` is required, or which error codes it may receive.

For example, a HAL representation might contain:

```json
{
  "id": "8b3b1b2a-9a77-4d8a-a5d8-9fd57d3b0b4a",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/8b3b1b2a-9a77-4d8a-a5d8-9fd57d3b0b4a"
    },
    "cancel": {
      "href": "/orders/8b3b1b2a-9a77-4d8a-a5d8-9fd57d3b0b4a/cancel"
    }
  }
}
```

A client can recognize that the order has a link with the `cancel` relation, yet plain HAL does not fully describe how to submit the cancel request. Both sides still need an agreed contract for this relation or a format capable of expressing richer forms and operations. In the Spring HATEOAS ecosystem, you can explore affordances and HAL-FORMS when richer interaction descriptions are needed. OpenAPI also remains useful for publishing request/response schemas, error codes, and technical details for tooling, tests, or generated clients.

Relation names also require stable semantics. Standard IANA relations fit common meanings like `self` or `next`. Domain-specific relations such as `cancel`, `approve`, or `shipment` must be clearly defined and consistently used. If clients merely rely on arbitrary relation strings without shared conventions, hypermedia cannot establish mutual understanding.

## 4. Implementation and maintenance costs increase

For HATEOAS to be beneficial, the server must produce links that accurately match resources and business state. When an API spans many resource types, each with its own state transitions and relationships, representation construction can become verbose and hard to keep uniform.

Spring HATEOAS provides mechanisms such as `RepresentationModel`, `EntityModel`, `CollectionModel`, `WebMvcLinkBuilder`, and `RepresentationModelAssembler` to organize this work. They reduce manual URI string assembly and support reuse, but they do not decide which business rules cause a link to appear. The development team must still define conditions, keep relation names stable, and test emitted links.

An API with few endpoints, fixed flows, and internal clients deployed in lockstep may not gain enough value to justify this cost. If links are added while clients continue calling hardcoded URLs, the system incurs the effort of generating and maintaining links without achieving the goal of reduced URI coupling.

## 5. Example: state-dependent links in Spring HATEOAS

Suppose an order management API. An order in the `PENDING` state can be canceled; a delivered or canceled order cannot. The controller can add the `cancel` link only when business rules allow:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderMapper orderMapper;

    OrderController(OrderService orderService, OrderMapper orderMapper) {
        this.orderService = orderService;
        this.orderMapper = orderMapper;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> getOrder(@PathVariable UUID id) {
        Order order = orderService.getRequired(id);
        EntityModel<OrderView> model = EntityModel.of(orderMapper.toView(order));

        model.add(linkTo(methodOn(OrderController.class).getOrder(id)).withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class).cancelOrder(id))
                    .withRel("cancel"));
        }

        return model;
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancelOrder(@PathVariable UUID id) {
        orderService.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

The snippet assumes `Order`, `OrderView`, `OrderService`, and `OrderMapper` are application types. `linkTo(methodOn(...))` generates URIs from controller mappings, while `EntityModel` packages order data together with links. The `canBeCancelled()` condition is the business rule determining whether the link appears.

This example illustrates both a benefit and a limitation at the same time:

- The client can discover whether cancellation is currently advertised for that order, rather than inferring it from status strings.
- The client still needs to know the contract for the `cancel` relation to send `POST` properly. A basic HAL link does not automatically supply the operation schema.
- The server must still check permissions and state when receiving `POST`. Order state can change after the client reads the representation; link presence is not a license to execute the operation.

Hiding links helps clients navigate according to currently advertised state, but does not replace checks at the endpoint. Enough time can pass between two requests for data to change; therefore, cancellation must be re-validated inside `OrderService` or the corresponding business layer.

## 6. Impact on clients, performance, and caching

Clients must be capable of parsing the media type and traversing links. For flexible web clients, this may fit well. For mobile apps using SDKs generated from OpenAPI, legacy integrations, or clients with rigid data models, supporting multiple relations and media types can increase complexity. Some clients will continue using fixed endpoints because that is simpler for their needs.

Every additional link enlarges the representation and may require extra work on the server to determine which capabilities are permitted to be advertised. When a collection contains many resources, the number of links can grow rapidly. Select links that are genuinely useful for the client's next step rather than turning representations into a directory of every possible endpoint.

Links can also vary by user, role, resource state, or configuration. This affects caching: two users reading the same URI may receive representations with different links. Cache policies must reflect whatever factors vary the representation, such as via `Cache-Control`, `Vary`, and caching strategies suited to private data. Do not publicly cache representations containing links personalized by access permissions.

## 7. HATEOAS is not a security mechanism

Omitting a `delete` link from a representation does not mean the delete endpoint is protected. Clients can still send requests to a URI they know or guess. Likewise, an `approve` link emitted earlier does not guarantee the user still has approval permission when the request reaches the server.

The server must authenticate identity, verify permissions on the specific resource, and validate business preconditions on every request. Generating links based on permissions improves discoverability and client experience; it does not replace endpoint authorization. For sensitive operations, also consider concurrency control, preconditions, and audit logging as required by the business.

## 8. HATEOAS does not eliminate contract changes and versioning

Links decouple clients from concrete URIs, yet clients still depend on:

- The media type and representation structure they parse.
- The names, semantics, and appearance rules of the relations they consume.
- Data types and meanings of fields in the resource.
- Operation rules, error formats, and state transition conditions.

Changing a target URI usually has minimal impact when clients follow links. Conversely, renaming `rel="cancel"` to something else, changing what `cancel` means, removing a field clients use, or changing the representation format can still cause errors. Thus, hypermedia relations and media types are also part of the contract requiring compatibility management.

When planning changes, identify which relations, fields, and media types clients rely on. You can retain old relations during a transition period, introduce new relations, or publish updated profiles and documentation. HATEOAS supports API evolution when conventions are upheld; it does not make every change backward-compatible automatically.

## 9. How to reduce overhead and use HATEOAS where it fits

Several practices help leverage hypermedia without overcomplicating the API:

1. **Start from client navigation needs.** Identify entry points, states, and next steps clients need to discover. Emit only links that serve those steps.
2. **Define relations clearly.** Use standard relations when semantics align; for custom relations, agree on names and meanings across server, clients, and API documentation.
3. **Separate representation-building logic.** Use `RepresentationModelAssembler` or shared model factories when multiple controllers produce the same kind of links. Keep business rules in the business layer so link construction does not become where state rules are decided.
4. **Pick the right media type.** HAL works well for links and embedded resources. If clients need to know how to submit forms or operation metadata, evaluate affordances and HAL-FORMS. Use OpenAPI alongside to document schemas, error codes, and tooling details.
5. **Test both payload content and navigation.** Verify relations, URIs, appearance conditions, and link removal when state no longer allows an action. Avoid testing only that responses return `200`.
6. **Secure endpoints independently of links.** Verify authentication, permissions, and state in every state-changing operation.
7. **Evaluate caching and response size.** Pay attention to representations varying by user or state; avoid emitting excessive links that offer no value to clients.

## 10. When should you apply it?

| Context | Guidance |
| --- | --- |
| Public API with diverse clients and potentially changing URIs | HATEOAS can reduce client coupling to fixed paths, provided clients actually traverse links. |
| Business workflows with multiple states and transitions | State-driven links help clients discover currently executable steps. |
| APIs with pagination, resource relationships, or discovery flows | Relations like `next`, `prev`, `self`, and resource links generally bring clear benefits. |
| Small internal API, fixed client, and rarely changing endpoints | Plain REST with contract documentation may suffice; add hypermedia only when a concrete need exists. |
| Clients needing strict operation schemas or generated SDKs | Combine hypermedia with OpenAPI or suitable affordance formats; do not expect a HAL link alone to replace full schemas. |

There is no rule requiring every REST API to implement HATEOAS to the same extent. You can apply it selectively: use links for pagination, resource navigation, or stateful workflow steps; keep static contracts where clients require strict, fixed schemas.

## 11. Design checklist

Before introducing HATEOAS into a Spring API, ask yourself:

- From which URI and media type do clients begin discovering the API?
- Do clients actually follow returned links, or do they still assemble URIs manually?
- Does each relation have an agreed-upon name and meaning?
- Do clients have enough information to execute operations, including method, body, data types, and prerequisites?
- Are links generated based on current business state?
- Do endpoints independently verify permissions and state when requests arrive?
- Do links bloat responses or cause user-dependent caching issues?
- Do tests verify both advertised relations and absent relations in each state?
- Are changes to relations, media types, and payload fields treated as API contract changes?

HATEOAS delivers value when server and client both adhere to a clear hypermedia contract. Spring HATEOAS helps implement that contract in Spring applications, while overall quality depends on how the team defines relations, advertises capabilities, secures operations, and tests navigation flows.
