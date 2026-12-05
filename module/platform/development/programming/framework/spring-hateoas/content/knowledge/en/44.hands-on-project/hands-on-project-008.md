# Hands-on Project: Adding Affordances

In this project, you will extend an Orders API with Spring HATEOAS so clients can not only read order state but also discover how to perform valid operations. You will add affordances for changing the delivery address and cancelling an order, describe inputs using HAL-FORMS, and write tests to ensure affordances appear strictly according to business state.

The target outcome is that a client can start from `GET /api/orders/{id}`, read the representation and server-advertised forms, and then send a request to the target with the appropriate HTTP method and payload. Clients do not have to infer endpoints or guess which fields to send.

## Project Context

You are building an order management API. Each order has an ID, status, total amount, and delivery address. The application already has an order read endpoint and a representation with a `self` link.

The product team requires clients to support two operations:

1. **Change delivery address:** users can update the address before the order is handed over to the shipping carrier.
2. **Cancel order:** users can cancel the order while it is still pending payment. The cancellation request must include a reason.

The two operations have different inputs and are only valid in certain states. Clients need to discover these conditions from the received representation. The server must still validate requests and enforce business rules when an operation arrives.

## Goals and Completion Criteria

Upon completion, the API must satisfy the following requirements:

- `GET /api/orders/{id}` returns an `EntityModel<OrderRepresentation>` with a `self` link.
- The `self` link carries an affordance for `PUT /api/orders/{id}/delivery-address` when the order has not yet been shipped.
- The `self` link carries an affordance for `POST /api/orders/{id}/cancellation` when the order is pending payment.
- The HAL-FORMS response describes the HTTP method, target, and request body properties.
- Affordances do not appear when an operation is invalid for the order's state.
- Controllers/services still check state and validation, even when a client calls an unadvertised URI directly.
- MockMvc verifies the correct media type, links, templates, properties, and state-dependent behavior.

## Project Setup

Use a Spring Boot application with Spring MVC and Spring HATEOAS. If the project already has the corresponding dependencies, keep the existing configuration. With Gradle, the required dependencies can be declared as follows:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

With Maven, use the equivalent starters and let Spring Boot dependency management manage versions. Do not add a standalone version for Spring HATEOAS if the project uses the Spring Boot BOM.

### Enabling HAL-FORMS

HAL-FORMS adds `_templates` to describe forms/actions attached to links. HAL and HAL-FORMS are two distinct media types; clients must request the right media type.

If the application has not configured hypermedia support yet, you can declare:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
public class HypermediaConfiguration {
}
```

If the application already has Spring HATEOAS configuration or Spring Boot auto-configuration, integrate HAL-FORMS into the existing configuration instead of registering duplicate hypermedia configurations. Verify that the `application/prs.hal-forms+json` media type is actually supported before writing tests.

Note on Spring Boot: HATEOAS auto-configuration already registers the appropriate mapper for hypermedia. When using `@EnableHypermediaSupport` to manually control media type configuration, Spring Boot hands configuration control over to the application and does not apply certain auto-configured `JsonMapper` customizations as before. If you choose this approach, ensure the mapper/customizers and required modules are configured for your project.

## Step 1: Define Order States and Capabilities

Use the following simplified state model for this hands-on exercise:

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAID: pay
    PENDING_PAYMENT --> CANCELLED: cancel
    PAID --> SHIPPED: dispatch
    SHIPPED --> DELIVERED: deliver
    DELIVERED --> [*]
    CANCELLED --> [*]
```

Rules for exposing affordances:

| Status | Change delivery address | Cancel order |
|---|---|---|
| `PENDING_PAYMENT` | Yes | Yes |
| `PAID` | Yes, if not yet handed over for shipping | No |
| `SHIPPED` | No | No |
| `DELIVERED` | No | No |
| `CANCELLED` | No | No |

Create the enum and domain object. You may adjust package names to match your project:

```java
public enum OrderStatus {
    PENDING_PAYMENT,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

```java
import java.math.BigDecimal;
import java.util.UUID;

public record Order(
        UUID id,
        OrderStatus status,
        BigDecimal total,
        String deliveryAddress
) {

    public boolean canChangeDeliveryAddress() {
        return status == OrderStatus.PENDING_PAYMENT
                || status == OrderStatus.PAID;
    }

    public boolean canCancel() {
        return status == OrderStatus.PENDING_PAYMENT;
    }
}
```

In a real system, the `PAID` status only allows address changes if fulfillment has not started yet. This lab uses the enum above to clearly demonstrate how state affects affordances.

## Step 2: Create Representation and Request DTOs

Do not pass domain entities directly as form inputs. Create separate DTOs for the read representation and each write operation.

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderRepresentation(
        UUID id,
        String status,
        BigDecimal total,
        String deliveryAddress
) {
    public static OrderRepresentation from(Order order) {
        return new OrderRepresentation(
                order.id(),
                order.status().name(),
                order.total(),
                order.deliveryAddress()
        );
    }
}
```

Address change request:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record ChangeDeliveryAddressRequest(
        @NotNull
        @NotBlank
        @Size(max = 160)
        String street,

        @NotNull
        @NotBlank
        @Size(max = 80)
        String city,

        @NotNull
        @NotBlank
        @Size(max = 20)
        String postalCode
) {}
```

Order cancellation request:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CancelOrderRequest(
        @NotNull
        @NotBlank
        @Size(max = 500)
        String reason
) {}
```

Validation annotations both protect requests arriving at the controller and provide metadata so Spring HATEOAS can describe part of the property constraints in HAL-FORMS. HAL-FORMS does not replace server-side validation.

## Step 3: Declare Controller Methods for Each Affordance

Spring HATEOAS inspects the referenced controller method to determine HTTP method, target, input, and output metadata. Therefore, declare the real endpoints before attaching affordances.

```java
import java.util.UUID;

import jakarta.validation.Valid;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import org.springframework.hateoas.EntityModel;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(service.findRequired(id));
    }

    @PutMapping(
            value = "/{id}/delivery-address",
            consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<EntityModel<OrderRepresentation>> changeDeliveryAddress(
            @PathVariable UUID id,
            @Valid @RequestBody ChangeDeliveryAddressRequest request
    ) {
        Order updated = service.changeDeliveryAddress(id, request);
        return ResponseEntity.ok(assembler.toModel(updated));
    }

    @PostMapping(
            value = "/{id}/cancellation",
            consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<EntityModel<OrderRepresentation>> cancelOrder(
            @PathVariable UUID id,
            @Valid @RequestBody CancelOrderRequest request
    ) {
        Order cancelled = service.cancel(id, request);
        return ResponseEntity.ok(assembler.toModel(cancelled));
    }
}
```

`OrderService` is the project's business service and needs to provide `findRequired`, `changeDeliveryAddress`, and `cancel`. In each command, the service must check the current state before updating. If the operation is invalid, return an appropriate business error (for example `409 Conflict`).

Minimal service contract:

```java
import java.util.UUID;

public interface OrderService {
    Order findRequired(UUID id);

    Order changeDeliveryAddress(
            UUID id,
            ChangeDeliveryAddressRequest request);

    Order cancel(UUID id, CancelOrderRequest request);
}
```

The implementation can use a repository or test fixture. In a complete project, check state and permissions in the service before writing data; do not rely on the assembler having hidden the affordance.

## Step 4: Attach Affordances to the self Link

This is the core part of the project. Create `OrderModelAssembler` to build the representation and describe operations attached to the `self` link.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        var id = order.id();

        Link self = linkTo(methodOn(OrderController.class).one(id))
                .withSelfRel();

        if (order.canChangeDeliveryAddress()) {
            self = self.andAffordance(afford(
                    methodOn(OrderController.class)
                            .changeDeliveryAddress(id, null)
            ));
        }

        if (order.canCancel()) {
            self = self.andAffordance(afford(
                    methodOn(OrderController.class)
                            .cancelOrder(id, null)
            ));
        }

        return EntityModel.of(OrderRepresentation.from(order), self);
    }
}
```

Key points to understand:

- `linkTo(methodOn(...).one(id))` creates the URI from controller mappings instead of concatenating URI strings manually.
- `withSelfRel()` marks the link as pointing to the order itself.
- `afford(methodOn(...))` extracts metadata from the specified controller method.
- `andAffordance(...)` attaches additional operations to the `self` link.
- The `null` argument in `methodOn` is a placeholder for `@RequestBody`; Spring HATEOAS inspects the method signature and annotations to describe inputs. That value is not sent during link creation.
- State conditions decide which affordances are advertised.

In HAL-FORMS, affordances are rendered into form templates. With proper configuration, templates can describe the HTTP method, target, content type, and request body properties. In plain HAL JSON, clients mainly see links; form metadata is not expressed as richly as in HAL-FORMS.

## Step 5: Inspect the Returned Representation

Start the application and send a request asking for HAL-FORMS:

```http
GET /api/orders/8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0 HTTP/1.1
Host: localhost:8080
Accept: application/prs.hal-forms+json
```

For a `PENDING_PAYMENT` order, the response generally looks like:

```json
{
  "id": "8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0",
  "status": "PENDING_PAYMENT",
  "total": 125000,
  "deliveryAddress": "12 Nguyen Trai, District 1",
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders/8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0"
    }
  },
  "_templates": {
    "changeDeliveryAddress": {
      "method": "put",
      "target": "http://localhost:8080/api/orders/8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0/delivery-address",
      "contentType": "application/json",
      "properties": [
        { "name": "street", "required": true },
        { "name": "city", "required": true },
        { "name": "postalCode", "required": true }
      ]
    },
    "cancelOrder": {
      "method": "post",
      "target": "http://localhost:8080/api/orders/8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0/cancellation",
      "contentType": "application/json",
      "properties": [
        { "name": "reason", "required": true }
      ]
    }
  }
}
```

This is an illustrative representation. Actual URIs are generated based on host, context path, and the current request; property metadata depends on DTOs, validation annotations, and HAL-FORMS configuration. Default template names are derived from controller method names; renaming a method may change the template name. If clients need stable names independent of method names, consider naming affordances explicitly using the appropriate builder API.

For a `SHIPPED` order, the response still has the `self` link, but should not contain `_templates.changeDeliveryAddress` or `_templates.cancelOrder`.

## Step 6: Send Requests Using Affordances

Clients read the template and send the matching method, target, and payload. Address change example:

```http
PUT /api/orders/8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0/delivery-address HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Accept: application/prs.hal-forms+json

{
  "street": "25 Le Loi",
  "city": "Ho Chi Minh City",
  "postalCode": "700000"
}
```

Order cancellation example:

```http
POST /api/orders/8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0/cancellation HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Accept: application/prs.hal-forms+json

{
  "reason": "Customer requested cancellation"
}
```

When the operation succeeds, the server returns the updated representation. Clients should re-read links and templates from the new response because the order state may have changed, causing some affordances to disappear.

## Step 7: Test Affordances with MockMvc

Tests should verify status, media type, target, and templates. The example below assumes test fixtures contain one `PENDING_PAYMENT` order and one `SHIPPED` order.

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAffordanceTest {

    private static final String HAL_FORMS = "application/prs.hal-forms+json";

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesBothActionsForPendingPaymentOrder() throws Exception {
        mockMvc.perform(get("/api/orders/8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0")
                .accept(HAL_FORMS))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(HAL_FORMS))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._templates.changeDeliveryAddress.method")
                    .value("put"))
            .andExpect(jsonPath("$._templates.changeDeliveryAddress.target")
                    .value(org.hamcrest.Matchers.containsString("/delivery-address")))
            .andExpect(jsonPath("$._templates.changeDeliveryAddress.properties")
                    .isArray())
            .andExpect(jsonPath("$._templates.cancelOrder.method")
                    .value("post"))
            .andExpect(jsonPath("$._templates.cancelOrder.properties[0].name")
                    .value("reason"));
    }

    @Test
    void hidesActionsForShippedOrder() throws Exception {
        mockMvc.perform(get("/api/orders/0eacfe70-fb1f-40c7-85b4-5bd55dd11f6d")
                .accept(HAL_FORMS))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._templates.changeDeliveryAddress")
                    .doesNotExist())
            .andExpect(jsonPath("$._templates.cancelOrder")
                    .doesNotExist());
    }
}
```

If you prefer not to reference `Matchers.containsString` directly in the assertion, add a static import for `containsString`. The IDs must be seeded in the fixture/test database with the corresponding statuses.

### Testing That the Server Still Blocks Invalid Operations

Hiding an affordance is not an authorization or business validation mechanism. Add a test sending a cancellation request directly for a shipped order:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.MediaType;

mockMvc.perform(post("/api/orders/0eacfe70-fb1f-40c7-85b4-5bd55dd11f6d/cancellation")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
                { "reason": "Too late" }
                """))
    .andExpect(status().isConflict());
```

This is an additional test in the same class; import `MediaType` and the necessary static request/result matchers. The service must reject the operation due to `SHIPPED` status, even if the client knows the URI directly.

## Step 8: Check Validation Metadata

Try sending an address change request missing `street` or with an overly long `postalCode`. The controller must reject the request via Bean Validation. Example:

```http
PUT /api/orders/8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0/delivery-address HTTP/1.1
Content-Type: application/json

{
  "street": "",
  "city": "Ho Chi Minh City",
  "postalCode": "700000"
}
```

The expected result is a validation error response following the application's exception handling mechanism. If the API standardizes errors with Problem Details, keep the media type and error schema consistent. Also check whether the HAL-FORMS template marks required properties based on the metadata recognized by Spring HATEOAS.

## Step 9: Try with an HTTP Client

You can use `curl` to quickly test the end-to-end flow:

```bash
curl -i \
  -H "Accept: application/prs.hal-forms+json" \
  http://localhost:8080/api/orders/8b8c6c22-4f9e-4e90-8f7c-6f53e2a1d1a0
```

After reading `_templates`, send a request to `target` with the `method` and body matching the template. When testing manually, do not hardcode targets from examples; take the target from the response because host, context path, and API mappings may differ.

## Deliverables

The project is complete when it includes all of the following:

1. `OrderController` with GET resource, PUT address change, and POST order cancellation.
2. Request DTOs with Bean Validation constraints.
3. `OrderModelAssembler` creating the `self` link and attaching affordances from controller methods.
4. HAL-FORMS enabled and responses containing `_templates`.
5. Affordances changing dynamically according to order state.
6. Tests verifying method, target, properties, and absent affordances.
7. Tests verifying the server rejects invalid operations even when called directly.
8. At least one live response check with an HTTP client.

## Grading Rubric

| Criterion | Points |
|---|---:|
| Clear controller mappings and request DTOs | 15 |
| Affordances attached to the right controller methods | 25 |
| HAL-FORMS accurately describes method, target, and inputs | 20 |
| Affordances exposed strictly according to state | 15 |
| Server-side validation and business rules | 10 |
| MockMvc tests covering present/absent affordances | 10 |
| Readable code separating assembler and service | 5 |
| **Total** | **100** |

## Extension Challenges

After completing the main requirements, try one or more of the following:

- Add a `PATCH` affordance to partially update delivery notes.
- Use `@InputType`, `@Pattern`, `@Size`, or `@NotNull` to enrich form metadata.
- Set titles and prompts for templates/properties using `rest-messages.properties`.
- Extract custom relations or action links into documented relation URIs.
- Add affordances dependent on the current user's permissions and write tests for two different principals.
- Compare HAL JSON and HAL-FORMS responses to see the difference between navigation links and action descriptions.
- Write a client test that reads the template and sends requests based on target/method instead of constructing URIs manually.

## Common Mistakes and Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| No `_templates` present | Client sends `Accept: application/hal+json` or HAL-FORMS is not configured | Check `Accept` header and hypermedia configuration |
| `self` exists but action templates are missing | Affordance not attached to link or controller method not mapped properly | Check `andAffordance(afford(methodOn(...)))` and mapping annotations |
| Template missing properties | Request DTO not recognized or properties lack appropriate metadata | Check `@RequestBody`, DTO accessors/record components, and validation annotations |
| Template missing contentType | Controller mapping does not declare `consumes` | Declare `consumes = application/json` if the endpoint accepts JSON |
| Action appears in wrong state | Assembler conditions diverge from business rules | Move capability rules into shared domain/policy logic |
| Direct requests succeed even without link | Endpoint does not check state/permissions | Add validation in service and authorization at endpoint |
| Target hardcoded with wrong host/context path | Concatenating URIs manually instead of using `WebMvcLinkBuilder` | Build links from `methodOn` and check forwarded headers behind proxies |

## Conclusion

Affordances enable a representation to describe how clients can interact with a resource, including the HTTP method, target, and required input. In Spring HATEOAS, you attach affordances to links using `afford(methodOn(...))` and `andAffordance(...)`; HAL-FORMS turns that metadata into `_templates` that clients can read to build forms or send requests. Combining assemblers, DTO validation, and state-based conditions lets clients discover valid actions from the current response. The server must still enforce permissions and business rules at endpoints so direct requests or stale cached responses cannot bypass business invariants.

## References

- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances): attaching controller methods to links with `afford(...)` and `andAffordance(...)`.
- [Spring HATEOAS Reference – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms): configuring HAL-FORMS, `_templates`, and property metadata.
- [Spring HATEOAS – WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html): building links and affordances from Spring MVC controller methods.
- [HAL-FORMS Specification](https://rwcbook.github.io/hal-forms/): structure of templates, methods, targets, and properties.
