# Mixing layers in Spring HATEOAS payloads

A HATEOAS API quickly becomes hard to maintain when a single object has to simultaneously represent business data, persistence entities, UI state, HTTP links, pagination metadata, and control information. At first, this looks convenient because the controller only needs to return one DTO. Over time, however, database changes alter JSON output, route changes force domain model edits, links get serialized as business fields, and clients can no longer distinguish data from navigation controls.

In Spring HATEOAS, a representation can hold both data and hypermedia controls, but those two parts must live in the proper structure and be constructed at the proper layer. Resource data describes the published business state; links describe relationships and where the client can navigate; affordances describe discoverable actions; HTTP headers describe protocol metadata. This lesson examines forms of cross-layer payload mixing, how to separate domain/application/representation/HTTP concerns, and how to write tests that keep the contract clean.

## 1. Understand the layers before designing payloads

A request typically passes through multiple layers:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Controller]
    B --> C[Application use case]
    C --> D[Domain model]
    C --> E[Repository]
    E --> C
    C --> F[Response DTO]
    F --> G[HATEOAS assembler]
    G --> H[EntityModel / CollectionModel / PagedModel]
    H --> I[HTTP message converter]
    I --> J[HAL JSON response]
~~~

Each layer has a distinct responsibility:

| Layer | Responsibility | Example |
| --- | --- | --- |
| Domain | Business rules and state independent of HTTP. | Order, OrderStatus, cancel(). |
| Application | Orchestrating use cases, authorization, transactions, and data retrieval. | CancelOrderUseCase, FindOrdersQuery. |
| Persistence | Storing and querying data. | JPA entity, repository, projection. |
| Representation | Selecting public data exposed by the API. | OrderSummary, OrderDetail. |
| Hypermedia | Building relations, links, and affordances based on context. | self, customer, cancel, next. |
| HTTP | Status, headers, content negotiation, and serialization. | 200, ETag, Cache-Control, application/hal+json. |

One class may participate in several framework mechanisms, yet the contract must preserve clear boundaries. The domain should not depend on URIs or Spring HATEOAS; the representation should not accidentally expose the entity graph; the assembler should not become the place where business workflows execute; and the controller should not assemble JSON strings manually.

## 2. What is payload data and what are hypermedia controls?

With HAL, a resource representation typically has three groups:

- Resource data: fields describing the published state, such as id, status, and total.
- Links: relations inside _links, such as self, customer, and cancel.
- Embedded resources: related representations embedded inside _embedded.

Paged representations also contain collection-level pagination metadata, such as size, totalElements, totalPages, and number. HTTP headers such as Content-Type, ETag, and Cache-Control belong to the protocol layer.

Example of a representation with clear boundaries:

~~~json
{
  "id": "o-42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": { "href": "/api/orders/o-42" },
    "customer": { "href": "/api/customers/c-7" },
    "cancel": { "href": "/api/orders/o-42/cancel" }
  }
}
~~~

The fields id, status, and total are resource data. The relations in _links are hypermedia controls. The cancel link may appear only when the order is in a cancellable state and the caller has permission. The absence of a link is part of the representation's semantics.

## 3. Anti-pattern: serializing JPA entities directly

A common shortcut is returning an entity directly from the controller:

~~~java
@GetMapping("/{id}")
Order get(@PathVariable UUID id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

Entities are designed for persistence and domain behavior, not to serve as the public API schema. When Jackson serializes an entity, lazy associations may be triggered unexpectedly, bidirectional references can cause errors or force serialization annotations, and internal fields can leak out.

For instance, an entity might contain tenantId, internalNote, paymentProviderReference, or audit metadata. Clients should not necessarily be allowed to see these fields. Changes to JPA relationships can also alter the JSON output even when the API contract was never intentionally updated.

Convert entities into intentional DTOs/representations:

~~~java
public record OrderDetail(
        UUID id,
        String orderNumber,
        OrderStatus status,
        BigDecimal total
) {}
~~~

Application queries return a DTO or projection with selected fields. The HATEOAS assembler takes the DTO and attaches links. As a result, persistence mappings can change while the HTTP contract stays stable.

## 4. Anti-pattern: placing URLs in business DTOs

A layer-mixing DTO often looks like this:

~~~java
public record OrderResponse(
        UUID id,
        String status,
        BigDecimal total,
        String selfUrl,
        String customerUrl,
        String cancelUrl,
        String nextPageUrl
) {}
~~~

The fields selfUrl, customerUrl, and cancelUrl are not business data of an order. They depend on routes, context paths, hosts, proxies, versions, and per-request policies. If they are stored in or passed through application services, the business layer becomes aware of HTTP details.

In HAL, URLs should be expressed as relations inside _links. Page navigation belongs to the collection model, not to each individual OrderResponse. If an API deliberately adopts a custom JSON media type with URL fields, that should be an intentional, documented contract; do not randomly mix URLs into DTOs just because links need to be returned.

## 5. Anti-pattern: putting Spring HATEOAS Links into domain entities

Do not add Link fields or WebMvcLinkBuilder calls inside domain objects:

~~~java
class Order {
    private UUID id;
    private Link selfLink;
    private Link cancelLink;
}
~~~

The domain model should express business rules and state. URIs belong to the HTTP adapter and can vary with request context. When the domain imports Spring HATEOAS, domain unit tests end up dragging in the web framework, and business logic becomes harder to reuse in batch jobs, message consumers, or other applications.

Keep the domain pure:

~~~java
class Order {
    private UUID id;
    private OrderStatus status;

    boolean canBeCancelled() {
        return status == OrderStatus.PENDING;
    }
}
~~~

The application layer evaluates use cases and permissions. The HATEOAS adapter uses that outcome to decide whether to add the cancel relation. Never persist Link objects on entities or in the database.

## 6. Anti-pattern: mixing resource data with UI state

A response might include fields such as isSelected, isExpanded, currentTab, or buttonColor. These usually belong to the state of a specific screen, not the state of the server-side resource.

If the API serves as a dedicated backend for a single UI, certain presentation hints might be intentional. When building a hypermedia API for multiple consumers, however, UI-specific fields tie the contract to a particular frontend layout or framework. Other clients may not understand them.

Include a field in a representation only when it describes public data or semantics that consumers can meaningfully use. When an action is available, publish an appropriate relation/affordance; do not return buttonLabel, buttonColor, and isButtonEnabled to mimic a specific interface.

## 7. Anti-pattern: putting pagination metadata inside each item

Do not place totalPages, currentPage, nextPageUrl, or hasNext on every order in a collection. These are metadata of the collection result, not attributes of individual orders.

Incorrect example:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-42",
        "status": "PENDING",
        "currentPage": 0,
        "totalPages": 13,
        "nextPageUrl": "/api/orders?page=1"
      }
    ]
  }
}
~~~

Every item duplicates the same metadata and can create contradictions if an item representation is reused in another response. PagedModel places pagination metadata and navigation links at the collection level:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-42",
        "status": "PENDING",
        "_links": {
          "self": { "href": "/api/orders/o-42" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/api/orders?page=0&size=20" },
    "next": { "href": "/api/orders?page=1&size=20" }
  },
  "page": {
    "size": 20,
    "totalElements": 245,
    "totalPages": 13,
    "number": 0
  }
}
~~~

## 8. Anti-pattern: mixing action inputs with resource state

A resource representation describes current state. A request command describes intent to change state. If a response DTO includes placeholder fields used only for submitting actions, clients can mistake them for resource data.

Incorrect response example:

~~~json
{
  "id": "o-42",
  "status": "PENDING",
  "cancelReasonInput": "",
  "refundAmountInput": 0,
  "approveButtonEnabled": true
}
~~~

Inputs for actions should be described via affordances or form representations when supported by the API. With HAL-FORMS, templates can specify the method, target, content type, and properties:

~~~json
{
  "_links": {
    "cancel": { "href": "/api/orders/o-42/cancel" }
  },
  "_templates": {
    "cancel": {
      "title": "Cancel order",
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "type": "text",
          "required": true
        }
      ]
    }
  }
}
~~~

In this example, the cancel link relation provides the target URI; the cancel template describes the method, content type, and properties to submit to that target. Documentation should clearly specify how templates pair with their corresponding links under the API's published HAL-FORMS contract.

If HAL-FORMS is not used, document the action's request body and publish a link relation to the endpoint. Even when affordances are provided, the server must still validate inputs and enforce permissions when executing the action.

## 9. Anti-pattern: mixing HTTP metadata into JSON payloads

Content-Type, ETag, Cache-Control, Location, Retry-After, and status codes are HTTP metadata. Avoid duplicating them as arbitrary fields inside the business payload such as responseStatus, contentType, cachePolicy, or etagValue without an explicit contract reason.

Unnecessary response example:

~~~json
{
  "responseStatus": 200,
  "contentType": "application/hal+json",
  "etagValue": "\"orders-v42\"",
  "cachePolicy": "private",
  "data": {
    "id": "o-42",
    "status": "PENDING"
  }
}
~~~

The HTTP response already carries a status line and headers:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
ETag: "orders-v42"
Cache-Control: private, max-age=30
~~~

The body should focus on the representation. If an API uses a custom JSON envelope and intentionally mirrors certain metadata, document why that information cannot or should not reside solely at the HTTP layer. Do not copy headers into the body out of habit.

## 10. Anti-pattern: using one generic wrapper for every response

Some APIs enforce a fixed wrapper:

~~~json
{
  "success": true,
  "message": "OK",
  "data": {},
  "links": {},
  "pagination": {},
  "errors": []
}
~~~

Detail responses, collections, validation errors, and authentication errors all get forced into the same shape. This produces empty fields, status flags duplicating HTTP status codes, links outside HAL semantics, and forces clients to inspect success flags before reading any payload.

Not every envelope is wrong. A specialized media type may define an intentional envelope. The anti-pattern occurs when a generic wrapper obscures HTTP semantics, duplicates metadata, and blurs the line between resource representations and Problem Details. With HAL, use EntityModel, CollectionModel, or PagedModel; for errors, use ProblemDetail / application/problem+json if the contract adopts RFC 9457.

## 11. Anti-pattern: mixing error fields into success resources

Do not return a success resource containing fields like errorMessage, validationErrors, or exceptionClass just to avoid returning HTTP error responses. This makes it harder for clients to distinguish successful requests from failed ones and pollutes the success schema with error-only fields.

Example to avoid:

~~~json
{
  "id": "o-42",
  "status": "PENDING",
  "error": true,
  "errorCode": "ORDER_ALREADY_SHIPPED",
  "errorMessage": "Cannot cancel"
}
~~~

When an operation fails, return an appropriate HTTP status and a separate Problem Details response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-already-shipped",
  "title": "Cannot cancel a shipped order",
  "status": 409,
  "code": "ORDER_ALREADY_SHIPPED"
}
~~~

Clients can branch on type or code to classify the error. Never parse title or detail as programmatic logic keys.

## 12. Anti-pattern: embedding relations as business data

An association can be represented as a link or an embedded resource. Do not turn association URIs into a customerUrl field in a domain DTO, and do not embed the full customer object into every response without considering payload size and authorization.

Choose the representation style based on the use case:

| Approach | When appropriate |
| --- | --- |
| Association link | Clients need to discover or fetch the customer on demand. |
| Embedded customer | Clients routinely need part of the customer information in the same response. |
| Summary field such as customerName | Clients need only a display value and do not need to navigate to the customer. |

If you use a summary field, do not call it an embedded customer. If you use an embedded relation, document the payload and relation name clearly. If only a link is present, clients follow the href to retrieve the related resource.

## 13. Anti-pattern: duplicating data across layers

A payload may repeat the same piece of data under multiple names:

~~~json
{
  "status": "PENDING",
  "orderStatus": "PENDING",
  "state": "PENDING",
  "isPending": true
}
~~~

These fields can drift out of sync when one mapper updates a field and another forgets. Pick one canonical representation for state. If a derived property is needed, add it only when it has distinct semantics and document how it is computed.

Similarly, do not repeat the same href in both a selfUrl field and _links.self.href. Clients might read diverging values when routes change. Each relation should have one authoritative source.

## 14. Designing dedicated DTOs per use case

You do not need a single DTO for every endpoint. Collection summaries and detail representations serve different needs:

~~~java
public record OrderSummary(
        UUID id,
        String orderNumber,
        OrderStatus status,
        BigDecimal total
) {}

public record OrderDetail(
        UUID id,
        String orderNumber,
        OrderStatus status,
        BigDecimal total,
        Instant createdAt,
        String shippingAddress
) {}
~~~

The summary holds only fields needed for lists; the detail record holds information needed on the detail view. Both can be wrapped in EntityModel with dedicated assemblers. Avoid stuffing every possible field into one DTO and having controllers suppress fields with annotations or nulls.

Separate DTOs do not mean fragmenting resources arbitrarily. Each representation should have clear semantics and relations so clients can transition from summary to detail.

## 15. Separating application results from hypermedia assembly

Application use cases should return data or business outcomes, not JSON already stamped with URLs:

~~~java
public record FindOrderResult(
        OrderDetail order,
        boolean canCancel
) {}
~~~

Here, canCancel provides context for the adapter to decide whether to publish an action. It does not necessarily need to be serialized as a public field. The adapter can use it to add or omit a relation:

~~~java
EntityModel<OrderDetail> toModel(FindOrderResult result) {
    OrderDetail order = result.order();

    EntityModel<OrderDetail> model = EntityModel.of(
            order,
            linkTo(methodOn(OrderController.class)
                    .one(order.id()))
                    .withSelfRel()
    );

    if (result.canCancel()) {
        model.add(linkTo(methodOn(OrderController.class)
                .cancel(order.id(), null))
                .withRel("cancel"));
    }

    return model;
}
~~~

This illustrates the boundary: the application result carries data and policy outcomes; the assembler translates that result into a representation. In larger systems, you can separate policy decisions from queries and batch-load them to avoid an authorization check per item.

## 16. Using RepresentationModelAssembler in its proper role

An assembler takes a data model and builds a representation:

~~~java
@Component
class OrderSummaryAssembler implements
        RepresentationModelAssembler<OrderSummary,
                EntityModel<OrderSummary>> {

    @Override
    public EntityModel<OrderSummary> toModel(OrderSummary order) {
        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .one(order.id()))
                        .withSelfRel()
        );
    }
}
~~~

An assembler should not:

- Hit repositories to reload the same entity.
- Run business transactions.
- Call remote services per item.
- Read from or write to the database.
- Stuff URLs into DTOs to serialize as data fields.
- Make authorization decisions solely from client-supplied data.

Prepare all required data in the application/query layer. Keep the assembler focused on building links and representations from the provided context.

## 17. Placing page metadata on the collection model

With Spring HATEOAS, PagedResourcesAssembler converts a Spring Data Page into a PagedModel:

~~~java
@GetMapping
PagedModel<EntityModel<OrderSummary>> list(
        Pageable pageable,
        PagedResourcesAssembler<OrderSummary> pagedAssembler) {

    Page<OrderSummary> page = orderQueryService.findPage(pageable);
    return pagedAssembler.toModel(page, orderSummaryAssembler);
}
~~~

The controller returns a paged model. The item assembler builds representations for individual items; the paged assembler generates collection-level metadata and links. Do not attach nextPageUrl to each item and do not copy page metadata into individual DTOs.

If the API only needs next/prev navigation without a total count, consider Slice or a cursor model. Choose the model matching the semantics clients need rather than fabricating totalPages just to preserve a rigid wrapper.

## 18. Placing HTTP headers on the HTTP response

Controllers or filters can set headers without adding them to the resource payload:

~~~java
return ResponseEntity.ok()
        .contentType(MediaTypes.HAL_JSON)
        .eTag(etag)
        .cacheControl(CacheControl.cachePrivate()
                .maxAge(Duration.ofSeconds(30)))
        .body(orderModel);
~~~

This demonstrates where HTTP metadata belongs. ETag and Cache-Control belong on response headers; the HAL model remains focused on the resource and hypermedia. When conditional GET is used, status 304 and validators are handled at the HTTP layer.

Do not return a cacheControl field inside OrderDetail just to inform clients of caching rules. Clients read Cache-Control from headers per HTTP semantics.

## 19. Choosing the right media type for success and error

An API may use:

| Media type | Used for |
| --- | --- |
| application/hal+json | Resource, collection, and paged hypermedia representations. |
| application/problem+json | Errors following RFC 9457 Problem Details. |
| application/json | JSON without HAL controls if the API explicitly supports that contract. |
| application/prs.hal-forms+json | HAL-FORMS representations if the application configures and publishes this media type. |

Do not put _links into an application/json body and assume every client treats it as HAL. Nor should you force ProblemDetail into HAL by adding an undefined links field. If error representations need hypermedia links, define an appropriate media type and schema, or pair Link headers with Problem Details.

## 20. Controlling serialization and Jackson annotations

Jackson annotations are helpful for representation DTOs, but should not be used to paper over returning domain entities directly. Annotations such as JsonIgnore, JsonManagedReference, and JsonBackReference can prevent some circular references, yet they are no substitute for a DTO boundary.

Example:

~~~java
public record OrderDetail(
        UUID id,
        String status,
        BigDecimal total
) {}
~~~

The DTO contains only fields approved for publication, so the serializer does not need to understand entity relationships. Hypermedia links are handled by Spring HATEOAS serializers according to HAL media type rules. Avoid manually adding an _links field to a DTO while letting an assembler attach another set of links.

## 21. Handling nested resources properly

If an order has a customer and line items, identify what consumers actually need:

- If only the customer's name is needed in a list, include customerName in the summary DTO.
- If the client needs to open the customer resource, publish a customer link relation.
- If the client needs a customer snapshot in the same response, embed the customer representation inside _embedded.customer.
- If line items form a large collection, publish a link to the items collection with independent pagination.

Do not build a customer object containing data fields, a customerUrl, and hand-rolled nested links when the API already uses HAL. Choose one clear representation pattern per association and apply it consistently.

## 22. Testing to catch cross-layer payload mixing

Contract tests can detect unintended fields:

~~~java
mockMvc.perform(get("/api/orders/o-42")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").exists())
    .andExpect(jsonPath("$.status").exists())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$.selfUrl").doesNotExist())
    .andExpect(jsonPath("$.cancelUrl").doesNotExist())
    .andExpect(jsonPath("$.tenantId").doesNotExist())
    .andExpect(jsonPath("$.internalNote").doesNotExist());
~~~

This test locks down both the presence of contracted fields and the absence of unpublished fields. In real projects, you do not need to enumerate every internal field; focus on sensitive fields and names that have historically blurred payload and controls.

## 23. Testing page metadata and action links at the right level

For collections, assert that page metadata sits at the top level and is not repeated inside items:

~~~java
mockMvc.perform(get("/api/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").exists())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0].currentPage").doesNotExist())
    .andExpect(jsonPath("$._embedded.orders[0].nextPageUrl").doesNotExist());
~~~

Test state-dependent actions:

~~~java
mockMvc.perform(get("/api/orders/o-42")
        .with(user("buyer-7").roles("CUSTOMER"))
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel.href").exists());

mockMvc.perform(get("/api/orders/o-99")
        .with(user("buyer-7").roles("CUSTOMER"))
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
~~~

The two fixtures must represent distinct business states and permissions. Do not assume one role is always sufficient to cancel every order; policies should consider both resource state and ownership when required by the contract.

## 24. Testing the boundary between domain and web adapter

Domain unit tests should run without Spring MVC or Spring HATEOAS. You can verify business rules directly:

~~~java
@Test
void shippedOrderCannotBeCancelled() {
    Order order = Order.shipped(UUID.randomUUID());

    assertThat(order.canBeCancelled()).isFalse();
}
~~~

Web/assembler tests verify that policy outcomes translate into the expected links. This separation distinguishes business rule defects from hypermedia assembly bugs. If a domain test must initialize WebMvcLinkBuilder or mock an HTTP request to run, the domain model has likely taken on the wrong layer's dependencies.

## 25. Refactoring roadmap for mixed-layer payloads

When an API already has active consumers, avoid changing the entire JSON structure in one step without assessing compatibility. You can refactor incrementally:

1. Inventory current fields and classify them: domain data, presentation-only, link, pagination, HTTP metadata, error.
2. Identify which fields clients actually consume and which are duplicated.
3. Introduce dedicated collection/detail DTOs while preserving entity mappings.
4. Migrate URL fields into HAL relations while keeping equivalent link semantics.
5. Move page fields to collection-level PagedModel.
6. Move error fields to Problem Details or the published error contract.
7. Move headers such as ETag and Cache-Control to the HTTP layer.
8. Add contract tests covering both new relations and legacy responses during the transition period.
9. Publish deprecation and migration notices if clients need time to transition.
10. Remove legacy fields after the committed support window expires.

When backward compatibility is required, add the new relations first, migrate clients to follow hrefs, and then deprecate the old URL fields. Do not leave both representations around permanently without specifying which one is canonical.

## 26. Common mistakes

**Returning JPA entities directly.** Use DTO/representation models to control public fields and prevent unintended lazy loading.

**Putting selfUrl/cancelUrl into business DTOs.** Publish links using relations inside _links.

**Storing Spring HATEOAS Links in domain entities.** Construct links in the adapter after the application layer returns its result.

**Placing nextPageUrl on each item.** Put pagination links and metadata on the collection model.

**Putting form inputs into resource state.** Describe inputs with affordances/HAL-FORMS or the action's request schema.

**Placing status/ETag/cache policies inside the JSON body.** Use HTTP status codes and headers.

**Using a single success/error wrapper everywhere.** Keep success representations and Problem Details aligned with their proper media types.

**Embedding every association.** Choose summary fields, links, or embedded resources based on the use case.

**Having assemblers run queries or remote service calls.** Prepare data in the query/application layer and batch-load as needed.

**Creating duplicate fields for the same concept.** Pick one canonical name and enforce it with contract tests.

## 27. Hands-on exercise and completion criteria

Refactor an order endpoint currently returning a payload that mixes data, URLs, and metadata:

1. List every field in the old response and classify it by layer.
2. Create OrderSummary and OrderDetail DTOs free of URLs and HTTP metadata.
3. Map entities to DTOs using a query projection or appropriate mapper.
4. Create a RepresentationModelAssembler to add self and association links.
5. Publish the cancel link only when business state and authorization policy permit it.
6. Move pagination metadata and next/prev links into PagedModel.
7. Move ETag, Cache-Control, and Content-Type to HTTP response headers.
8. Use ProblemDetail for business errors according to the chosen contract.
9. Write tests verifying hidden internal fields, required relations, and optional relations.
10. Confirm that domain unit tests have no dependency on Spring HATEOAS.
11. Assess backward compatibility and draft a migration/deprecation plan if the old payload has consumers.

You have mastered avoiding mixed-layer payloads when you can distinguish business data, public DTOs, hypermedia controls, collection metadata, and HTTP metadata; construct links in adapters; keep assemblers focused on representation; and write contract tests that catch URL, UI, or internal fields leaking into responses. A clean payload helps clients understand resources and navigate through relations without forcing the domain model to depend on HTTP.

## Official references

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – Representation Models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS – Assembling links to controllers](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder.methods)
- [Spring Data JPA – Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
