# Affordances for DELETE

A REST representation does more than tell the client where a resource lives. It can also describe the operations that the client is allowed to perform on that resource. For example, when a client reads an order, the API can advertise operations to update, pay for, or delete the order. These action descriptions are called affordances.

Spring HATEOAS allows attaching multiple affordances to the same link. For a delete operation, the common approach is to attach an affordance from the controller method annotated with @DeleteMapping to the resource's self link. Spring HATEOAS reads the mapping, HTTP method, and method signature to generate metadata. When a client requests a media type that supports affordances such as HAL-FORMS, the metadata can be represented as a DELETE template with no input fields.

This lesson focuses on affordances for DELETE: the meaning of the HTTP operation, how to define a delete endpoint, how to attach the affordance to the self link, how to read the HAL-FORMS template, how to advertise operations conditionally, and how to test the hypermedia contract.

## 1. What Is a DELETE Affordance?

Suppose a client reads order 42:

~~~http
GET /api/orders/42
Accept: application/prs.hal-forms+json
~~~

The representation can include order data, a self link, and an affordance describing that the client can send DELETE to the order's URI.

A DELETE affordance describes at least:

- HTTP method: DELETE.
- Target URI: URI of the resource to delete.
- Input: usually no request body or form properties.
- Operation name: for example deleteOrder, so the client can distinguish templates.

The key point is that an affordance describes an interaction capability advertised by the server in the representation. It does not perform the deletion itself, does not replace the endpoint, and does not grant access permissions to the client.

## 2. DELETE in HTTP

DELETE asks the server to remove the association between the target URI and the resource's current functionality. The implementation may be physical deletion, soft deletion (marking as deleted), archiving, or applying a corresponding business workflow. The API contract should clearly state the outcome the client can expect.

Common status codes:

| Status | Common meaning |
| --- | --- |
| 204 No Content | Deleted successfully and no response body returned |
| 200 OK | Deleted successfully and a representation describing the result is returned |
| 202 Accepted | Request accepted; deletion will be processed asynchronously |
| 404 Not Found | Resource not found at the URI |
| 409 Conflict | Cannot delete due to state or business constraints |
| 403 Forbidden | User is authenticated but lacks permission to delete |

DELETE is defined as an idempotent method: sending the same request multiple times must leave the server in the same final state as sending it once. This does not require every repeated request to return the same status code. For example, the first request may return 204, while a subsequent request may return 404 if the resource no longer exists.

DELETE typically does not need a request body because the URI already identifies the resource to delete. If business logic requires confirmation data or a deletion reason, design a dedicated contract intentionally. Do not assume that all clients or proxies handle a DELETE request body identically.

## 3. Declaring a DELETE Endpoint in Spring MVC

Suppose an API manages orders at /api/orders/{id}. The read endpoint and delete endpoint can share the same URI while using different HTTP methods:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public OrderDto one(@PathVariable Long id) {
        return orderService.getRequiredDto(id);
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteOrder(@PathVariable Long id) {
        orderService.delete(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

In this example:

- GET /api/orders/42 reads order 42.
- DELETE /api/orders/42 requests deleting order 42.
- @PathVariable supplies the same identifier to both methods.
- ResponseEntity.noContent() returns 204 No Content when the service completes the operation.

OrderService is responsible for checking resource existence, ownership, order state, and business rules. The controller simply forwards the HTTP request to the service and converts the result into a response.

## 4. Attaching a DELETE Affordance to the self Link

Spring HATEOAS provides afford(...) in WebMvcLinkBuilder. This function accepts a mock invocation to a controller method to extract the operation's mapping and metadata.

Example order representation:

~~~java
import java.math.BigDecimal;

public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}

public record OrderDto(
        Long id,
        OrderStatus status,
        BigDecimal total
) {
}
~~~

The two public types above are placed in two separate Java files. Service and policy used in the controller:

~~~java
public interface OrderService {
    OrderDto getRequiredDto(Long id);
    void delete(Long id);
}
~~~

~~~java
public interface OrderActionPolicy {
    boolean canDelete(OrderDto order);
}
~~~

The controller can attach the affordance to the self link:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderActionPolicy orderActionPolicy;

    public OrderController(
            OrderService orderService,
            OrderActionPolicy orderActionPolicy
    ) {
        this.orderService = orderService;
        this.orderActionPolicy = orderActionPolicy;
    }

    @GetMapping(
            value = "/{id}",
            produces = {
                    MediaTypes.HAL_JSON_VALUE,
                    MediaTypes.HAL_FORMS_JSON_VALUE
            }
    )
    public EntityModel<OrderDto> one(@PathVariable Long id) {
        OrderDto order = orderService.getRequiredDto(id);

        Link self = linkTo(methodOn(OrderController.class)
                .one(id))
                .withSelfRel();

        if (orderActionPolicy.canDelete(order)) {
            self = self.andAffordance(afford(methodOn(OrderController.class)
                    .deleteOrder(id)));
        }

        return EntityModel.of(order, self);
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteOrder(@PathVariable Long id) {
        orderService.delete(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

The code uses three steps:

1. methodOn(OrderController.class).one(id) references the resource's GET mapping.
2. withSelfRel() creates the self link pointing to the order URI.
3. andAffordance(afford(methodOn(...).deleteOrder(id))) attaches the DELETE method's metadata to that self link.

methodOn creates a mock invocation on a controller proxy so Spring HATEOAS can read the mapping. It does not execute the deleteOrder method and does not call the service. afford extracts information from the referenced handler method, including the HTTP method and input/output metadata.

Because the delete operation targets the exact resource being read, the affordance is attached to that self link. There is no need to create another URI solely to represent the DELETE action if the endpoint uses the same target URI.

In this example, OrderActionPolicy decides whether the current order can be deleted. If it cannot be deleted, the representation only has the self link and does not attach the DELETE affordance.

## 5. Why Does a DELETE Affordance Not Need an Input Model?

An update operation with PUT usually needs a request body describing the new state. POST may need a resource creation payload. DELETE usually only needs the URI identifying the resource.

Because the deleteOrder method has no @RequestBody parameter, Spring HATEOAS does not need to generate form fields for a request body. HAL-FORMS can represent this operation with a template having:

- method set to delete.
- properties as an empty array.
- Default target as the URI of the link to which the affordance is attached.

Example:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    }
  },
  "_templates": {
    "deleteOrder": {
      "method": "delete",
      "properties": []
    }
  }
}
~~~

The name deleteOrder is inferred from the name of the referenced controller method. If a resource has multiple affordances, each template needs a clear enough name for the client to distinguish operations.

## 6. HAL and HAL-FORMS Represent Affordances Differently

Basic HAL focuses on links and relations in _links. HAL does not define a standard structure to describe forms or complete metadata of HTTP operations attached to links.

HAL-FORMS is a media type extending HAL to describe operations via _templates. Therefore, the same model can produce different representations depending on the Accept header:

| Accept | Result |
| --- | --- |
| application/hal+json | HAL with data and links; affordance metadata is not rendered as form templates |
| application/prs.hal-forms+json | HAL-FORMS with data, links, and _templates describing operations |

For example, with regular HAL, the client might receive:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    }
  }
}
~~~

With HAL-FORMS, the same representation can include the template:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    }
  },
  "_templates": {
    "deleteOrder": {
      "method": "delete",
      "properties": []
    }
  }
}
~~~

If a client needs to discover the DELETE method and how to submit the operation via hypermedia, it must request a media type capable of representing affordances such as HAL-FORMS. Seeing only the self link in HAL is not enough to conclude that the resource supports DELETE.

## 7. Enabling HAL-FORMS Support

HAL-FORMS can be enabled with @EnableHypermediaSupport:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;

@Configuration
@EnableHypermediaSupport(
        type = {
                EnableHypermediaSupport.HypermediaType.HAL,
                EnableHypermediaSupport.HypermediaType.HAL_FORMS
        }
)
public class HypermediaConfiguration {
}
~~~

Once the configuration is registered, clients can request:

~~~http
GET /api/orders/42
Accept: application/prs.hal-forms+json
~~~

The controller in the example declares both MediaTypes.HAL_JSON_VALUE and MediaTypes.HAL_FORMS_JSON_VALUE in produces, so Spring can select the representation according to the Accept header. If the application supports only one media type, explicitly declare that media type in the mapping and API documentation.

Do not confuse application/prs.hal-forms+json with application/hal+json. The two media types have related structures yet are not interchangeable.

## 8. Advertising DELETE Affordances Conditionally

Not every order can be deleted. For example, a shipped or paid order may be locked to preserve transaction history. An API should advertise the affordance only when the operation makes sense in the current state and the current user is permitted to perform it.

Example in a controller:

~~~java
OrderDto order = orderService.getRequiredDto(id);

Link self = linkTo(methodOn(OrderController.class)
        .one(id))
        .withSelfRel();

if (orderActionPolicy.canDelete(order)) {
    self = self.andAffordance(afford(methodOn(OrderController.class)
            .deleteOrder(id)));
}

return EntityModel.of(order, self);
~~~

OrderActionPolicy is a business component or authorization policy determining whether the current user can delete the order. Conditions can depend on state, permissions, deadlines, or approval workflows.

When the affordance is not advertised, the client should not display the delete action. However, hiding an affordance is not a security mechanism. Clients can cache URIs from older responses or send DELETE on their own. The endpoint must still verify permissions and state at the time the request is received.

If the state changes after GET is returned, a subsequent DELETE request can be rejected with 409 Conflict or a status fitting the API contract.

## 9. Distinguishing Affordances from Link Relations

A link relation such as self, customer, or orders describes a navigation target. An affordance describes an operation that can be performed on that target, including the HTTP method and input/output metadata when supported by the media type.

| Component | Question It Answers |
| --- | --- |
| Link self | At what URI is the current resource located? |
| DELETE affordance | To which URI can a DELETE operation be sent? |
| HAL-FORMS template | Which HTTP method and which fields does the client need to send? |
| Controller @DeleteMapping | How does the server handle the DELETE request? |

Do not create a delete relation pointing to the same URI and assume clients already know it uses the DELETE method. A regular link does not carry HTTP method semantics by itself. Use an affordance to describe the operation and a controller mapping to execute it.

## 10. Handling Results and Errors on DELETE

The affordance advertised in a GET response only describes the expected operation. When the client sends DELETE, the server still needs to handle actual outcomes:

~~~java
@DeleteMapping("/{id}")
public ResponseEntity<Void> deleteOrder(@PathVariable Long id) {
    orderService.delete(id);
    return ResponseEntity.noContent().build();
}
~~~

The service can encounter cases such as:

- Order not found: return 404 Not Found.
- User lacks permission: return 403 Forbidden.
- Order is not in a deletable state: return 409 Conflict.
- Deletion is processed asynchronously: return 202 Accepted and provide a status-tracking link if needed.

Do not assume that seeing an affordance guarantees the operation will succeed. Between GET and DELETE, data, permissions, or business state may change.

## 11. Naming and Describing the DELETE Template

Template names should describe the action stably. If the controller has a deleteOrder method, the default name is usually inferred from the method name. If you need to control the name independently of the Java method name, build the affordance manually using the Affordances API:

~~~java
import org.springframework.http.HttpMethod;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.mediatype.Affordances;

Link deleteLink = Affordances.of(selfLink)
        .afford(HttpMethod.DELETE)
        .withName("deleteOrder")
        .toLink();
~~~

The manual API is useful when you cannot reference a controller method directly or need to describe an operation not fully inferred from a Spring MVC mapping. When using this approach, the application is responsible for providing the accurate target, method, input metadata, and output metadata.

If there is only one affordance, HAL-FORMS can use the name default per the media type's rules. When multiple templates exist, distinct names help clients distinguish operations such as updateOrder, cancelOrder, and deleteOrder.

You can add a friendly title for the template through the rest-messages.properties resource bundle:

~~~properties
OrderDto._templates.deleteOrder.title=Delete order
~~~

Titles help user interfaces display appropriate content to users. For multi-language applications, you can provide resource bundles per locale.

## 12. Testing DELETE Affordances with MockMvc

Tests should verify two separate things:

1. The GET representation advertises the DELETE template when state and permissions allow.
2. The DELETE endpoint actually performs the operation and returns the right status code.

HAL-FORMS test example:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(HypermediaConfiguration.class)
class OrderAffordanceTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @MockBean
    OrderActionPolicy orderActionPolicy;

    @Test
    void exposesDeleteTemplateWhenOrderCanBeDeleted() throws Exception {
        OrderDto order = new OrderDto(
                42L,
                OrderStatus.PENDING,
                BigDecimal.valueOf(1250000)
        );
        when(orderService.getRequiredDto(42L)).thenReturn(order);
        when(orderActionPolicy.canDelete(order)).thenReturn(true);

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_FORMS_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_FORMS_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._templates.deleteOrder.method")
                        .value("delete"))
                .andExpect(jsonPath(
                        "$._templates.deleteOrder.properties.length()"
                ).value(0));
    }
}
~~~

This is a test slice example. The types OrderDto, OrderStatus, OrderService, OrderActionPolicy, and OrderController must be defined in the application. @Import registers the HAL-FORMS configuration; dependencies are mocked to control state and permissions.

Testing the DELETE endpoint:

~~~java
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void deletesOrderAndReturnsNoContent() throws Exception {
    mockMvc.perform(delete("/api/orders/42"))
            .andExpect(status().isNoContent());

    verify(orderService).delete(42L);
}
~~~

Additional cases to include:

- For an order that cannot be deleted, HAL-FORMS does not include the deleteOrder template.
- An unauthorized user does not receive the affordance and DELETE is rejected.
- A non-existent order returns the appropriate status.
- An order in a locked state returns 409 Conflict.
- The HAL-FORMS template uses the right HTTP method and has no properties.
- Regular HAL still returns the self link, yet should not be assumed to contain _templates.
- The template is advertised only when the controller has a corresponding DELETE endpoint.

## 13. Common Mistakes

**Adding only the self link without declaring an affordance.** A self link gives the resource's URI; it does not describe that the URI supports DELETE. Attach afford(methodOn(...).deleteOrder(id)).

**Creating a delete relation instead of an affordance.** A regular relation does not describe the HTTP method or input/output metadata. Use an affordance to advertise the operation.

**Using the wrong controller mapping.** If @DeleteMapping has a different URI from the self link, the affordance may point to a different target. Let methodOn reference the right method and test the target.

**Expecting basic HAL to render templates.** HAL does not represent full affordance metadata. Request application/prs.hal-forms+json when the client needs templates.

**Creating form properties for an inputless operation.** DELETE usually only needs the URI. The HAL-FORMS template can have properties: [].

**Treating affordances as access permissions.** Seeing an action does not mean the action is guaranteed to be permitted when the request is sent. The server must check permissions and state in the endpoint.

**Not handling changed state.** An affordance can become stale if the resource changes after GET. The DELETE endpoint must re-check invariants and return appropriate errors.

**Confusing idempotency with identical responses.** DELETE is idempotent in state effect, yet the status code between the first and repeated requests may differ per API policy.

## 14. Key Takeaways

A DELETE affordance describes that a resource can be deleted with HTTP DELETE at the target URI. In Spring HATEOAS, create the self link with linkTo(methodOn(...)), then attach the delete operation using andAffordance(afford(methodOn(...).deleteOrder(id))). The controller needs a corresponding @DeleteMapping endpoint.

DELETE usually requires no request body. When clients request HAL-FORMS, the operation can be represented in _templates with method: delete and properties: []. Basic HAL still represents links, yet does not provide form templates to fully describe affordances.

Advertise the affordance only when the operation fits the resource's state and current permissions. Even so, the endpoint must still check permissions, existence, and business rules when receiving DELETE. Test both the HAL-FORMS template and the actual endpoint response to ensure clients discover and execute the operation properly.

## References

- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS Reference – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Affordances API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/Affordances.html)
- [HTTP Semantics – DELETE](https://www.rfc-editor.org/rfc/rfc9110.html#name-delete)
