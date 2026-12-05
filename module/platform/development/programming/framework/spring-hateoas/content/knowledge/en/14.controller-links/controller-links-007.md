# Links for DELETE

In a REST API, deleting a resource is typically performed using HTTP `DELETE`. In Spring MVC, the handler for this operation is declared with `@DeleteMapping`. Spring HATEOAS can generate a hypermedia link pointing to that handler so clients can discover the delete action from the current representation.

When building the link, distinguish between the operation's URI and the actual HTTP method. A basic HAL link contains an `href` and a relation, but has no standard field stating that the client must send `DELETE`. If you only publish a link with a relation such as `delete`, the client needs to understand that convention from the API contract. If you want to describe the HTTP method and input data as an affordance, you can use Spring HATEOAS's affordance mechanism and a media type that supports operation descriptions, such as HAL-FORMS.

## 1. DELETE Endpoint in Spring MVC

Suppose an API manages orders and allows deleting an order by identifier. The controller can declare:

```java
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(@PathVariable UUID id) {
        orderService.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

The class-level mapping establishes the `/orders` prefix; `@DeleteMapping("/{id}")` maps `DELETE /orders/{id}` requests. When the operation succeeds and no new representation needs to be returned, `204 No Content` is an appropriate response.

`ResponseEntity<Void>` is also a useful return type when referencing the handler with `methodOn(...)`: the invocation is recorded to build the link, without executing the service or deleting data while constructing the link.

## 2. Creating a Link Pointing to a DELETE Handler

Spring HATEOAS can generate the URI from the controller mapping using `WebMvcLinkBuilder`:

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link deleteLink = linkTo(methodOn(OrderController.class)
        .delete(order.getId()))
        .withRel("delete");
```

`methodOn(OrderController.class).delete(order.getId())` describes the `delete` handler and passes the path variable value. `linkTo(...)` reads the Spring MVC mapping to generate the URI, while `withRel("delete")` attaches the relation to the link.

This example creates a link pointing to `/orders/{id}`. `methodOn(...)` does not invoke the controller body, does not execute `orderService.delete(...)`, and does not delete the resource. It only supplies information about the handler method and arguments to build the URI.

The `delete` relation is a label clients can use to recognize the link's meaning. If the API uses a custom relation, document its meaning and how to invoke the operation. Do not assume every client infers the HTTP method solely from the relation name.

## 3. Publishing the DELETE Link in a Representation

An assembler can include the delete link in the order representation:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;
import org.springframework.hateoas.server.RepresentationModelAssembler;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        Link self = linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel();

        EntityModel<OrderRepresentation> model = EntityModel.of(
                OrderRepresentation.from(order), self);

        if (order.canBeDeleted()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .delete(order.getId())).withRel("delete"));
        }

        return model;
    }
}
```

This example assumes `Order` has `canBeDeleted()` and `OrderRepresentation.from(...)`, and the controller has an `one(...)` handler to retrieve order details. The assembler always adds `self`; the `delete` link is added only when the order's state permits deletion.

When serialized as HAL, the client may receive a representation like:

```json
{
  "id": "b35e8d4d-10e1-4c17-9d5f-6e8f0d13c024",
  "status": "DRAFT",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/b35e8d4d-10e1-4c17-9d5f-6e8f0d13c024"
    },
    "delete": {
      "href": "https://api.example.test/orders/b35e8d4d-10e1-4c17-9d5f-6e8f0d13c024"
    }
  }
}
```

In this example, both `self` and `delete` can point to the same URI because they share the same order identifier. The operation's meaning is distinguished by the relation and HTTP contract. The client follows the `delete` link and sends a request using the `DELETE` method.

## 4. Basic HAL Links Do Not Describe the HTTP Method

A basic HAL link provides a URI and link metadata such as relation, title, or type. It does not have a standard `method` property stating that the link must be called with `DELETE`.

This means:

- `href` indicates the target URI.
- `rel` indicates the link's meaning in the representation.
- `DELETE` is the HTTP method the client needs to send per the API contract.
- The server emitting the link does not itself execute the deletion.

If the API uses only basic HAL, the contract documentation must explain that the `delete` relation corresponds to HTTP `DELETE`, along with possible conditions and responses. Clients can rely on the documented convention to send the right method.

If you want the response to describe the action more explicitly, including the HTTP method and input properties, use affordances with a media type that supports affordances. Do not add an arbitrary `method` field to a HAL link and expect standard HAL clients to understand it.

## 5. Describing DELETE with Affordances

Affordances in Spring HATEOAS allow attaching a description of available operations to a link. For a `DELETE` handler, you can attach the affordance to the resource's self link:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> toModel(Order order) {
    Link self = linkTo(methodOn(OrderController.class)
            .one(order.getId()))
            .withSelfRel()
            .andAffordance(afford(methodOn(OrderController.class)
                    .delete(order.getId())));

    return EntityModel.of(OrderRepresentation.from(order), self);
}
```

`afford(...)` describes the operation of the `delete(...)` handler; `andAffordance(...)` attaches that description to the `self` link. Clients can identify the resource via the self link and discover the delete affordance attached to that resource.

An affordance does not itself delete the resource, nor does it replace server-side checks. It describes an operation that the API advertises at the time the representation is created. If the state changes before the client sends the request, the endpoint must still re-verify conditions.

## 6. Choosing a Media Type to Expose Affordances

The media type determines how affordances are rendered in the response. Basic HAL mainly describes links; HAL-FORMS can render operations as templates with information about the HTTP method and input properties.

Clients can request HAL-FORMS via the header:

```http
GET /orders/b35e8d4d-10e1-4c17-9d5f-6e8f0d13c024 HTTP/1.1
Host: api.example.test
Accept: application/prs.hal-forms+json
```

If the application has configured serializers and content negotiation for HAL-FORMS, the response can render the affordance attached to the self link as a template describing the `DELETE` operation. The exact structure depends on the Spring HATEOAS version and media type configuration. Clients need to support HAL-FORMS to consume this metadata.

If a client only supports `application/hal+json`, it can still use the `delete` link per the API contract, but should not assume a basic HAL response will automatically contain full affordance descriptions.

## 7. Only Expose DELETE When the Action Is Available

Not every order can be deleted. For example, an order in `DRAFT` status can be deleted, whereas an order already paid or shipped must be retained for auditing. The assembler can reflect that condition by adding the link or affordance only when appropriate:

```java
EntityModel<OrderRepresentation> toModel(Order order) {
    Link self = linkTo(methodOn(OrderController.class)
            .one(order.getId())).withSelfRel();

    EntityModel<OrderRepresentation> model = EntityModel.of(
            OrderRepresentation.from(order), self);

    if (order.canBeDeleted()) {
        model.add(linkTo(methodOn(OrderController.class)
                .delete(order.getId())).withRel("delete"));
    }

    return model;
}
```

The `canBeDeleted()` condition must reflect business rules. If deletion rights also depend on the current user, the application must factor in the caller's permissions when deciding whether to publish the link. However, hiding links only helps clients discover valid capabilities; it is not a security mechanism.

The `DELETE` endpoint must still verify authentication, authorization, resource state, and business constraints at the moment a request is received. A client might cache an old link or construct a request directly to a known URI.

## 8. HTTP DELETE Semantics

HTTP `DELETE` requests that the server remove the association between the target URI and its current resource functionality. This does not require the server to physically delete all data from the database; the system may use soft deletes, mark items inactive, or apply archiving workflows per business requirements.

Key points to keep in mind:

- `DELETE` is an idempotent method: sending the same operation multiple times has the same intended effect on resource state. This does not mean every call must return the same status code.
- The server typically returns `204 No Content` if the operation succeeds and returns no body.
- `200 OK` may be returned if the response includes a representation describing the result.
- `202 Accepted` may be returned if the delete request is accepted but processing will complete asynchronously.
- `404 Not Found` can be used when the resource does not exist; the policy for already-deleted resources should be consistent.
- `409 Conflict` may be appropriate if the current state or business constraints prevent deletion.

Do not use `GET` to perform deletions. `GET` is expected to be safe; clients, crawlers, or caches may invoke GET without expecting a business state change. Deletions must be performed with `DELETE` per the contract.

## 9. Error Handling and Access Control

When receiving a `DELETE` request, the server must determine whether the caller has permission to delete the resource and whether the resource is in a state that allows deletion. For example:

```java
@DeleteMapping("/{id}")
ResponseEntity<Void> delete(@PathVariable UUID id) {
    Order order = orderService.getRequired(id);
    authorizationService.requireCanDelete(order);
    orderService.delete(order);
    return ResponseEntity.noContent().build();
}
```

This is an illustrative example; in a real application, permission checks may be performed in the service, via method security, or in an appropriate business layer. What matters is that checks apply to every request, even if a client calls the URI directly.

If the operation cannot be performed, the API must return a status code and error following a consistent contract. Avoid returning `204` if the operation was actually rejected or not executed, unless the API intentionally defines custom semantics and documents them clearly.

## 10. Testing the DELETE Link and Endpoint

You can verify the link published in the HAL response:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.delete.href").exists());
```

Then verify the delete endpoint with a `DELETE` request:

```java
mockMvc.perform(delete("/orders/{id}", orderId))
    .andExpect(status().isNoContent());
```

These test snippets are illustrative; real tests need to prepare data, mock services, or repositories appropriately. You should verify both cases where the link is omitted and where the endpoint rejects the operation:

- Orders in a non-deletable state do not include the `delete` link in their representation.
- Unauthorized users are rejected when calling the endpoint, even if they know the URI.
- Successful deletion returns the right status code and updates resource state.
- Repeating the operation adheres to the API's idempotency policy.
- If affordances are used, the chosen response media type renders the DELETE metadata and expected clients can read it.
- If basic HAL is used, API documentation clearly explains that the `delete` relation requires HTTP `DELETE`.

## 11. Common Mistakes

**Thinking the link itself performs DELETE:** a link only exposes the URI and relationship. The client must send a separate `DELETE` request.

**Assuming HAL links have a method property:** basic HAL links have no standard field to describe the HTTP method. Use affordances and a suitable media type if you need to describe operations.

**Using GET to delete a resource:** GET is expected to be safe. Use `@DeleteMapping` and HTTP `DELETE` for deletion operations.

**Hiding the link and skipping endpoint authorization checks:** clients can save old links or call URIs directly. The server must still verify permissions and business conditions.

**Publishing the delete link for every state:** links should reflect the current capabilities of the resource and caller. Apply business rules when building representations.

**Confusing idempotency with identical responses:** DELETE is idempotent in intended effect, though the first call and subsequent calls may receive different status codes depending on API policy.

## 12. Implementation Checklist

- Declare the endpoint with `@DeleteMapping` and use HTTP `DELETE`.
- Generate the URI from the controller using `linkTo(methodOn(...).delete(id))`.
- Choose a clear relation such as `delete` and document how clients invoke the link.
- Use affordances if you need to expose the HTTP method and operation metadata to clients.
- Choose a media type supporting affordances, such as HAL-FORMS, if clients need to read operation descriptions.
- Expose the link/affordance only when resource state and caller permissions permit.
- Verify permissions and business conditions inside the DELETE handling flow.
- Return consistent status codes such as `204`, `200`, `202`, `404`, or `409` based on the outcome.
- Test the representation, the endpoint, rejected cases, and repeated requests.

Links for DELETE help clients discover the capability to delete a resource within a hypermedia context. When generating URIs from controller mappings, publishing clear relations, and using affordances when the HTTP method must be described, Spring HATEOAS lets the API express actionable operations; the server remains responsible for verifying permissions, state, and executing the operation safely.
