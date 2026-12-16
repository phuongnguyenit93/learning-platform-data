# Distinguishing Clean Architecture from MVC and Coordinating at the UI Layer

## Objectives

After this lesson, learners will be able to:

- Distinguish MVC as a UI interaction pattern from Clean Architecture as a system-wide dependency organization.
- Place MVC controllers in inbound adapters and views/presenters at the presentation boundary.
- Invoke use cases through input ports, then map results into ViewModels or response DTOs.
- Avoid putting entities, repositories, and business rules into controllers/views.
- Test use cases and MVC adapters independently.

## 1. Two Concepts Solving Two Different Scopes

**MVC (Model–View–Controller)** organizes UI interactions:

- **Model:** data/state that the UI needs to present. Depending on the framework, the word "Model" can refer to a domain object, application data, or a ViewModel.
- **View:** renders HTML, templates, or UI.
- **Controller:** receives user input, coordinates actions, and selects the data/view to return.

**Clean Architecture** organizes the entire system by boundaries and dependency direction:

- Entity/domain holds core business rules.
- Use cases orchestrate a business goal.
- Interface adapters translate between frameworks and inner contracts.
- Frameworks/drivers are details in the outer ring.

Therefore, MVC and Clean Architecture are **not mutually exclusive choices**. An application can use Spring MVC, ASP.NET MVC, or another MVC framework in the outer ring, while controllers call use cases through input ports. Views receive ViewModels constructed in adapters/presenters.

| Question | MVC Answers | Clean Architecture Answers |
| --- | --- | --- |
| Who receives user actions? | Controller | Inbound adapter/controller |
| What data is passed to the UI? | Model/ViewModel | Response model/ViewModel mapped by adapter |
| Where do ordering and refund rules live? | Not decided by MVC alone | Entity/use case |
| Does a use case depend on Spring MVC? | MVC does not dictate | No; dependencies point inward |
| Can the UI be swapped while keeping business logic? | MVC alone does not guarantee this | Use case/port boundaries enable it |

Common pitfall: **Model in MVC is not synonymous with Entity in Clean Architecture.** Do not pass JPA entities or domain aggregates directly into templates or JSON responses by default.

## 2. Coordination Flow at the UI Layer

Example of a user opening an order details page:

~~~mermaid
flowchart LR
    B["Browser"] --> C["MVC Controller"]
    C --> I["GetOrder input port"]
    I --> U["GetOrder use case"]
    U --> P["OrderReader output port"]
    P --> D[("Database adapter")]
    U --> R["Application result"]
    R --> C
    C --> V["ViewModel / Presenter"]
    V --> H["MVC View"]
    H --> B
~~~

1. The MVC controller receives the route, query/path parameters, and authenticated identity.
2. The controller converts input into an application request model.
3. The use case applies policy and calls an output port to read data.
4. The use case returns an application result, not `ModelAndView`, `HttpServletRequest`, or `ResponseEntity`.
5. The controller/presenter maps the result to a ViewModel or response DTO.
6. The MVC view renders the data.

The controller is a UI adapter. It may coordinate requests/responses, but it should not query the database directly, compute business permissions, or enforce state rules.

## 3. Use Case Contract Independent of MVC

Example using Java 17. Application defines the input port, query, output result, and output port for reading an order:

~~~java
// application/GetOrderInputPort.java
package example.application;

public interface GetOrderInputPort {
    GetOrderResult execute(GetOrderQuery query);
}

// application/GetOrderQuery.java
package example.application;

public record GetOrderQuery(
    String actorId, String tenantId, String orderId
) {}

// application/OrderReader.java
package example.application;

import java.util.Optional;

public interface OrderReader {
    Optional<OrderSnapshot> find(String tenantId, String orderId);
}

// application/OrderSnapshot.java
package example.application;

public record OrderSnapshot(
    String id, String tenantId, String ownerId,
    String customerName, long totalMinor,
    String currency, String status
) {}

// application/OrderAccessPolicy.java
package example.application;

public interface OrderAccessPolicy {
    boolean canRead(String actorId, OrderSnapshot order);
}

// application/OrderDetails.java
package example.application;

public record OrderDetails(
    String id, String customerName, long totalMinor,
    String currency, String status
) {}

// application/GetOrderResult.java
package example.application;

public sealed interface GetOrderResult
    permits GetOrderResult.Found, GetOrderResult.NotFound,
            GetOrderResult.Forbidden {
    record Found(OrderDetails order) implements GetOrderResult {}
    record NotFound() implements GetOrderResult {}
    record Forbidden() implements GetOrderResult {}
}
~~~

The use case knows nothing about HTML pages, template names, MVC sessions, or HTTP status codes:

~~~java
// application/GetOrderUseCase.java
package example.application;

import java.util.Objects;

public final class GetOrderUseCase implements GetOrderInputPort {
    private final OrderReader orders;
    private final OrderAccessPolicy access;

    public GetOrderUseCase(OrderReader orders, OrderAccessPolicy access) {
        this.orders = Objects.requireNonNull(orders);
        this.access = Objects.requireNonNull(access);
    }

    @Override
    public GetOrderResult execute(GetOrderQuery query) {
        var found = orders.find(query.tenantId(), query.orderId());
        if (found.isEmpty()) return new GetOrderResult.NotFound();

        var order = found.orElseThrow();
        if (!order.tenantId().equals(query.tenantId())) {
            return new GetOrderResult.NotFound();
        }
        if (!access.canRead(query.actorId(), order)) {
            return new GetOrderResult.Forbidden();
        }
        return new GetOrderResult.Found(new OrderDetails(
            order.id(), order.customerName(), order.totalMinor(),
            order.currency(), order.status()
        ));
    }
}
~~~

In the example, `actorId` and `tenantId` come from the verified identity mapped by the adapter, not from user-supplied parameters. The use case invokes `OrderAccessPolicy` before returning data; a tenant-scoped query does not replace full authorization. If owner/editor permissions are an aggregate invariant, place the check directly inside the domain; a policy port fits when decisions require grants or data from external systems.

## 4. MVC Controller Translating Requests and Results

The controller receives `Principal`, converts it into a trusted context, calls the input port, and builds data specifically for the view:

~~~java
// adapter/web/OrderPageModel.java
package example.adapter.web;

public record OrderPageModel(
    String orderNumber, String customer,
    String totalText, String statusText
) {}

// adapter/web/AuthenticatedActorMapper.java
package example.adapter.web;

import example.application.ActorContext;
import java.security.Principal;

public interface AuthenticatedActorMapper {
    ActorContext from(Principal verifiedPrincipal);
}

// application/ActorContext.java
package example.application;

public record ActorContext(String actorId, String tenantId) {}
~~~

~~~java
// adapter/web/OrderController.java
package example.adapter.web;

import example.application.*;
import java.security.Principal;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.ModelAndView;

@Controller
@RequestMapping("/orders")
public final class OrderController {
    private final GetOrderInputPort getOrder;
    private final AuthenticatedActorMapper actors;

    public OrderController(
        GetOrderInputPort getOrder, AuthenticatedActorMapper actors
    ) {
        this.getOrder = getOrder;
        this.actors = actors;
    }

    @GetMapping("/{id}")
    public ModelAndView show(
        @PathVariable String id, Principal principal
    ) {
        if (principal == null) {
            return new ModelAndView("errors/unauthorized");
        }
        ActorContext actor = actors.from(principal);
        GetOrderResult result = getOrder.execute(
            new GetOrderQuery(actor.actorId(), actor.tenantId(), id)
        );

        if (result instanceof GetOrderResult.NotFound) {
            return new ModelAndView("errors/not-found");
        }
        if (result instanceof GetOrderResult.Forbidden) {
            return new ModelAndView("errors/forbidden");
        }

        var details = ((GetOrderResult.Found) result).order();
        var page = new OrderPageModel(
            details.id(),
            details.customerName(),
            formatMoney(details.totalMinor(), details.currency()),
            displayStatus(details.status())
        );
        return new ModelAndView("orders/detail", "order", page);
    }

    private String formatMoney(long minor, String currency) {
        return currency + " " + minor; // Simplified; production uses a Money formatter.
    }

    private String displayStatus(String status) {
        return switch (status) {
            case "PLACED" -> "Placed";
            case "SHIPPED" -> "Shipped";
            case "CANCELLED" -> "Cancelled";
            default -> "Processing";
        };
    }
}
~~~

`OrderPageModel` is the MVC Model/ViewModel, containing only formatted data for the screen. `OrderDetails` is the application response model, which can be reused across multiple adapters. The controller is responsible for converting between these two types; the use case does not import Spring.

If REST is used instead of server-side views, the adapter still calls the same input port but maps `GetOrderResult` to a response DTO and HTTP status. Only the adapter layer needs `ResponseEntity`.

For complex UIs, a presenter can be extracted into a separate class to convert `GetOrderResult` into `OrderPageModel`; the controller then mainly receives requests, calls the input port, and returns the view. Whether combined with the controller or separated into a presenter, formatting and template selection remain in the outer ring.

## 5. Common Anti-Patterns in Coordination

| Practice | Problem | Appropriate Organization |
| --- | --- | --- |
| Controller calls JpaRepository directly | Bypasses use case, policy, and output port | Controller calls input port; use case calls repository port |
| Controller computes discounts/access permissions | Business rules become tied to HTTP/MVC | Move policy into domain/use case |
| Returning JPA entities directly to View/JSON | Leaks persistence schema, lazy loading, coupling | Map to application result then ViewModel/DTO |
| Use case returns ModelAndView | Application depends on MVC framework | Return plain result/response model |
| Putting all business logic in the MVC Model | Model becomes a dumping ground for everything | Separate entity, use case, persistence model, and view model |
| Creating one controller per operation without an input boundary | Hard to invoke from CLI/message/job | Define input ports by business goal |

An MVC controller can perform format validation on input (such as empty path parameters or malformed syntax) and adapter-level authentication. However, rules like "only the order owner or support staff may cancel an order in an allowed status" belong in application/domain so all adapters enforce the same rule.

## 6. Testing the Use Case Without MVC

Unit tests call the input port with a fake `OrderReader`. Tests focus on the application outcome:

~~~java
import example.application.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetOrderUseCaseTest {
    @Test
    void returnsOrderDetailsForTenantScopedOrder() {
        OrderReader fake = (tenant, id) -> {
            assertEquals("tenant-7", tenant);
            assertEquals("order-42", id);
            return Optional.of(new OrderSnapshot(
                id, "tenant-7", "user-1", "Lan",
                125000, "VND", "PLACED"
            ));
        };
        GetOrderInputPort input = new GetOrderUseCase(
            fake, (actorId, order) -> actorId.equals(order.ownerId())
        );

        var result = input.execute(
            new GetOrderQuery("user-1", "tenant-7", "order-42")
        );

        assertEquals(
            new GetOrderResult.Found(
                new OrderDetails(
                    "order-42", "Lan", 125000, "VND", "PLACED"
                )
            ),
            result
        );
    }

    @Test
    void returnsNotFoundWhenReaderHasNoOrder() {
        GetOrderInputPort input = new GetOrderUseCase(
            (tenant, id) -> Optional.empty(), (actor, order) -> true
        );

        assertEquals(
            new GetOrderResult.NotFound(),
            input.execute(new GetOrderQuery("user-1", "tenant-7", "missing"))
        );
    }

    @Test
    void returnsForbiddenWhenPolicyDeniesAccess() {
        OrderReader fake = (tenant, id) -> Optional.of(
            new OrderSnapshot(
                id, tenant, "owner-1", "Lan", 125000, "VND", "PLACED"
            )
        );
        GetOrderInputPort input = new GetOrderUseCase(
            fake, (actorId, order) -> false
        );

        assertEquals(
            new GetOrderResult.Forbidden(),
            input.execute(new GetOrderQuery("user-2", "tenant-7", "order-42"))
        );
    }
}
~~~

This test does not start Spring, needs no mock MVC, and does not know any view names. It protects use case behavior directly through the input port.

## 7. Testing the MVC Adapter Separately

Adapter tests verify routing, principal mapping, view names, and ViewModels. Example using standalone Spring MockMvc; `GetOrderInputPort` is replaced with a stub:

~~~java
import example.application.*;
import example.adapter.web.*;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.standaloneSetup;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class OrderControllerTest {
    @Test
    void mapsApplicationResultToMvcViewModel() throws Exception {
        GetOrderInputPort stub = query -> {
            if (!query.tenantId().equals("tenant-7")) {
                return new GetOrderResult.NotFound();
            }
            return new GetOrderResult.Found(new OrderDetails(
                "order-42", "Lan", 125000, "VND", "PLACED"
            ));
        };
        AuthenticatedActorMapper actors = principal ->
            new ActorContext("user-1", "tenant-7");
        MockMvc mvc = standaloneSetup(
            new OrderController(stub, actors)
        ).build();

        mvc.perform(get("/orders/order-42")
                .principal(() -> "verified-user"))
            .andExpect(status().isOk())
            .andExpect(view().name("orders/detail"))
            .andExpect(model().attribute(
                "order",
                new OrderPageModel(
                    "order-42", "Lan", "VND 125000", "Placed"
                )
            ));
    }

    @Test
    void mapsMissingOrderToNotFoundView() throws Exception {
        GetOrderInputPort stub = query -> new GetOrderResult.NotFound();
        AuthenticatedActorMapper actors = principal ->
            new ActorContext("user-1", "tenant-7");
        MockMvc mvc = standaloneSetup(
            new OrderController(stub, actors)
        ).build();

        mvc.perform(get("/orders/missing")
                .principal(() -> "verified-user"))
            .andExpect(status().isOk())
            .andExpect(view().name("errors/not-found"));
    }

    @Test
    void mapsForbiddenResultToForbiddenView() throws Exception {
        GetOrderInputPort stub = query -> new GetOrderResult.Forbidden();
        AuthenticatedActorMapper actors = principal ->
            new ActorContext("user-2", "tenant-7");
        MockMvc mvc = standaloneSetup(
            new OrderController(stub, actors)
        ).build();

        mvc.perform(get("/orders/order-42")
                .principal(() -> "verified-user"))
            .andExpect(status().isOk())
            .andExpect(view().name("errors/forbidden"));
    }
}
~~~

This is an adapter test: it checks HTTP/MVC mapping, not SQL. Test the not-found branch separately to verify the `errors/not-found` template; test authentication/security filters in the corresponding web security layer. Do not use this stub to claim business authorization has been tested—that requires unit tests on the use case/policy.

## 8. Splitting Tests by Boundary

| Test | Proves | Does Not Prove |
| --- | --- | --- |
| Use case unit | Policy, application results, output ports called properly | URL mapping, templates, SQL |
| MVC adapter test | Routes, request mapping, principal-to-context, ViewModel/view | Database transactions |
| Repository integration | SQL, mapping, transactions, and tenant scope | UI rules |
| End-to-end | Browser-to-persistence flow in an integrated environment | Every business branch or every provider failure |

There is no need to turn every use case test into `@SpringBootTest`. Use small tests per boundary; add full-application integration tests only for critical flows where wiring needs verification.

## 9. Review Checklist

- [ ] MVC handles only communication, navigation, and UI data mapping.
- [ ] Controllers call input ports, not repositories directly.
- [ ] Use cases/domain do not import MVC or web frameworks.
- [ ] Application results do not contain `ModelAndView`, `HttpServletRequest`, or JPA entities.
- [ ] Views receive presentation-specific ViewModels/DTOs.
- [ ] Authentication context is mapped from verified identity; tenant is never trusted from the request body.
- [ ] Resource policies reside in use cases/domain, shared across HTTP, CLI, and messages.
- [ ] Separate unit tests exist for use cases and adapter tests exist for MVC.

## Takeaways

**MVC organizes user interaction; Clean Architecture protects dependency direction and the placement of business policy.** Use MVC in the outer ring: the controller converts requests into commands/queries for input ports, the use case returns application results, and the presenter/controller maps them into ViewModels for the view to render.

Keep the MVC Model/ViewModel separate from entities and persistence models. When the UI switches from server-side MVC to REST or CLI, the use case stays intact because it does not depend on controllers, templates, or HTTP.
