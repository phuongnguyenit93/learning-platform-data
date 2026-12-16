# Verifying That Changing the User Interface Does Not Alter Business Rules or Outcomes

## Learning outcomes

After this lesson, you will be able to:

- Explain why a REST API, web UI, mobile app, or CLI can share the same use case.
- Separate use case contracts from HTTP requests, forms, view models, and UI frameworks.
- Design adapters to map input data and output results without putting business rules into controllers.
- Test that different interfaces construct the same business command and receive the same business result under identical conditions.
- Distinguish valid presentation differences from unintended changes in business behavior.

The examples use Java 17 or newer. The focus is keeping business policy stable when changing how users or external systems interact with the application.

## 1. What must remain stable when changing the UI

A system may offer the same order placement capability through a REST API, a web page, a mobile app, and an admin tool. Each interface has its own input style, validation, error display, and navigation. Yet if all of them execute the same business intent—such as placing an order—the ordering rules must be enforced consistently.

Clean Architecture places use cases inside the communication boundary. Controllers or UIs merely convert external requests into data the use case understands. The use case coordinates the domain and output ports to perform the work. Business results are returned as protocol-independent models; each adapter decides how to present them.

~~~text
                  REST API
              HTTP Controller
                    |
                    v
             +----------------------+
             |  PlaceOrderUseCase   |----> Domain
             |                      |----> Output ports
             +----------------------+
                    ^
                    |
              Web UI Controller
                    |
                 Web Form

REST adapter: HTTP request -> command -> application result -> HTTP response
UI adapter:   form input    -> command -> application result -> view model
~~~

The arrows from adapters pointing into the use case show the source code dependency direction. The use case does not need to know whether a request came from a browser, a mobile app, or an integration service.

What must remain stable:

- Invariants and rules inside the domain.
- Sequencing and decisions of the use case.
- Business meaning of results and errors.
- Effects requested through output ports under identical inputs and environment conditions.

What may vary across interfaces includes layout, labels, language, date/time formatting, HTTP status codes, JSON structure, navigation, and error phrasing. None of these may silently alter authorization, pricing calculations, order status transitions, or other policies.

## 2. Defining the boundary between interface and business logic

### 2.1. Inbound adapters handle translation

Inbound adapters receive data formatted for a specific protocol or framework:

- REST controllers read paths, queries, headers, and JSON bodies.
- Web controllers handle forms, sessions, and navigation data.
- Mobile API adapters process mobile app payloads.
- CLI adapters parse command-line arguments.
- Message consumers convert messages into application commands.

Adapters can check structure and protocol validity, such as whether JSON types match, required fields are present, and quantity is an integer. Afterward, the adapter maps the data into an application command or query.

Adapters should never decide business rules such as whether a customer is allowed to place an order, whether an order qualifies for a discount, or whether a paid order can be canceled. Those decisions belong to the use case and domain.

### 2.2. The application defines a stable contract

Input ports describe the capabilities the application provides. Commands express business intent and carry the data needed to fulfill that intent. They must not contain `HttpServletRequest`, `ResponseEntity`, framework form objects, or UI annotations.

Example order placement contract:

~~~java
package com.acme.shop.order.application;

import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
    UUID customerId,
    List<Line> lines
) {
    public record Line(String sku, int quantity) {}
}
~~~

~~~java
package com.acme.shop.order.application;

import java.math.BigDecimal;
import java.util.UUID;

public record PlaceOrderResult(
    UUID orderId,
    String status,
    BigDecimal total,
    String currency
) {}
~~~

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderResult;

public interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
~~~

`PlaceOrderCommand` describes what the caller wants to do; `PlaceOrderResult` describes the business result published by the application. Both types belong to the application. They are neither HTTP-specific DTOs nor web page view models.

In real systems, never trust a `customerId` arbitrarily sent by the client if customer identity must come from an authenticated session. The adapter authenticates identity and passes the verified actor/customer via a suitable context or input field. Permission to perform the action must still be checked in the use case or inner policy, where business access rules are enforced.

In the next two examples, `CurrentCustomer` is an adapter dependency that reads the customer ID from an authenticated principal (such as Spring Security). It does not read the ID from a JSON body or form.

### 2.3. Use case executes rules once

The use case calls the domain and application-defined output ports. The example below is a skeleton to clarify responsibilities:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderResult;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.Order;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        var order = Order.place(
            command.customerId(),
            command.lines().stream()
                .map(line -> new Order.Line(line.sku(), line.quantity()))
                .toList()
        );

        orders.save(order);

        return new PlaceOrderResult(
            order.id().value(),
            order.status().name(),
            order.total().amount(),
            order.total().currency().getCurrencyCode()
        );
    }
}
~~~

`Order.place` is responsible for enforcing aggregate invariants. `OrderRepository` is an output port required by the application; a persistence adapter implements it using JPA, JDBC, or another storage technology. The example omits inventory checks, payment, and transactions to focus on the boundary between UI and use case.

The persistence output port is defined on the application side:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;

public interface OrderRepository {
    void save(Order order);
}
~~~

Do not place pricing logic or status decisions into a controller merely because a screen needs to display them. If multiple interfaces need the same rule, that is a strong signal the rule belongs in the domain or appropriate use case.

## 3. Two interfaces, one use case contract

### 3.1. REST adapter

REST DTOs reflect the HTTP contract. The adapter converts DTOs into commands, calls the input port, and maps results into responses:

Adapter contract reading identity from the authenticated principal:

~~~java
package com.acme.shop.security.adapter.in;

import java.util.UUID;

public interface CurrentCustomer {
    UUID id();
}
~~~

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.security.adapter.in.CurrentCustomer;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.UUID;

record PlaceOrderHttpRequest(List<Line> lines) {
    record Line(String sku, int quantity) {}
}

record PlaceOrderHttpResponse(
    UUID orderId,
    String status,
    String total,
    String currency
) {}

@RestController
@RequestMapping("/orders")
final class PlaceOrderController {
    private final PlaceOrderUseCase placeOrder;
    private final CurrentCustomer currentCustomer;

    PlaceOrderController(
        PlaceOrderUseCase placeOrder,
        CurrentCustomer currentCustomer
    ) {
        this.placeOrder = placeOrder;
        this.currentCustomer = currentCustomer;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    PlaceOrderHttpResponse create(@RequestBody PlaceOrderHttpRequest request) {
        var command = new PlaceOrderCommand(
            currentCustomer.id(),
            request.lines().stream()
                .map(line -> new PlaceOrderCommand.Line(
                    line.sku(), line.quantity()
                ))
                .toList()
        );

        var result = placeOrder.execute(command);

        return new PlaceOrderHttpResponse(
            result.orderId(),
            result.status(),
            result.total().toPlainString(),
            result.currency()
        );
    }
}
~~~

`PlaceOrderHttpRequest` and `PlaceOrderHttpResponse` belong to the web adapter. You can replace JSON with a GraphQL schema or another API version without altering the command, use case, or domain just because protocol structure changed.

### 3.2. Web UI adapter

A web UI may accept a form and return a view model for a template. It invokes the same input port:

~~~java
package com.acme.shop.order.adapter.in.webui;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.security.adapter.in.CurrentCustomer;

import java.util.List;
import java.util.UUID;

record PlaceOrderForm(List<Line> lines) {
    record Line(String sku, int quantity) {}
}

record OrderConfirmationView(
    String reference,
    String displayTotal,
    String message
) {}

final class PlaceOrderPageController {
    private final PlaceOrderUseCase placeOrder;
    private final CurrentCustomer currentCustomer;

    PlaceOrderPageController(
        PlaceOrderUseCase placeOrder,
        CurrentCustomer currentCustomer
    ) {
        this.placeOrder = placeOrder;
        this.currentCustomer = currentCustomer;
    }

    OrderConfirmationView submit(PlaceOrderForm form) {
        var command = new PlaceOrderCommand(
            currentCustomer.id(),
            form.lines().stream()
                .map(line -> new PlaceOrderCommand.Line(
                    line.sku(), line.quantity()
                ))
                .toList()
        );

        var result = placeOrder.execute(command);

        return new OrderConfirmationView(
            result.orderId().toString(),
            result.total().toPlainString() + " " + result.currency(),
            "Order has been received"
        );
    }
}
~~~

View models can hold formatted strings, message text, or navigation metadata. Those fields serve presentation; they must never be pushed back into the domain.

The REST adapter returns JSON and an HTTP status. The UI adapter constructs a view model and user message. Both translate the same business intent into `PlaceOrderCommand` and invoke `PlaceOrderUseCase`.

### 3.3. When is a Presenter or Output Boundary needed?

For simple use cases, returning an immutable application result suffices. Adapters convert that result into responses or view models themselves.

When presentation grows complex, the application can define an output boundary and response model. The interactor calls that interface; an adapter-side presenter implements it and converts the response model into a structure suited to the interface. Each request needs its own presenter/context if the presenter holds temporary state. Never allow a singleton presenter to store one request’s data and accidentally overwrite another request’s data.

Whether returning a result or using a presenter, the principle stays identical: the application defines the inner contract; adapters implement outer conversions; the use case never imports UI types.

## 4. Composition root connects adapters to the same use case

The bootstrap is where concrete dependencies are wired. Both adapters can receive the same implementation of `PlaceOrderUseCase`:

~~~java
package com.acme.shop.bootstrap;

import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.application.service.PlaceOrderService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderConfiguration {
    @Bean
    PlaceOrderUseCase placeOrderUseCase(OrderRepository orders) {
        return new PlaceOrderService(orders);
    }
}
~~~

Spring can inject this bean into both the REST controller and the web UI controller. Use case services should keep per-request state inside local method variables; never store a request’s command, actor, or result in a shared field. Stateful dependencies such as presenters or transaction contexts need appropriate scoping.

The composition root is also where persistence adapters, payment gateways, clocks, or environment-specific implementations are selected. When replacing a UI framework, the bootstrap can add or swap adapters while leaving the use case intact.

## 5. Defining what “same business result” means

Do not compare an entire HTTP response against raw HTML or a view model. Two interfaces intentionally differ in format. Compare at the application boundary:

| Element | REST API | Web UI | Evaluation criterion |
|---|---|---|---|
| External input | JSON request | Form | Structure may differ |
| Mapped intent | PlaceOrderCommand | PlaceOrderCommand | Must be equivalent |
| Executed rules | PlaceOrderUseCase + domain | PlaceOrderUseCase + domain | Same policy |
| Application result | PlaceOrderResult | PlaceOrderResult | Same business meaning and data |
| External output | JSON + HTTP status | View model + page | Allowed to differ in presentation |

For instance, the API may return HTTP 201 Created while the web UI redirects to a confirmation page. Those behaviors differ at the protocol level yet remain equivalent if both create a valid order with the same status and total.

Conversely, if the UI skips a limit check that the API enforces, that is a business divergence. If one adapter rounds prices before building the command while the other does not, results can drift. Conversions such as rounding, currency conversion, discount application, or actor resolution must have explicit rules and sit at the right boundary.

## 6. Testing to prove the UI does not alter business logic

A sound testing strategy tests each boundary and includes a parity comparison across adapters.

### 6.1. Domain unit tests

Verify invariants and rules independently of any interface:

- Cannot create an order with no line items.
- Quantity must be greater than zero.
- Total respects pricing and currency rules.
- Only valid transitions advance to the next state.

These tests require no Spring, HTTP client, browser, or real database.

### 6.2. Use case unit tests with fake output ports

Use fake repositories, clocks, pricing services, or payment gateways to control external conditions. Verify that the use case produces the right result and emits the right side effects:

~~~java
@Test
void placesOrderAndReturnsBusinessResult() {
    var repository = new InMemoryOrderRepository();
    var useCase = new PlaceOrderService(repository);

    var command = new PlaceOrderCommand(
        CUSTOMER_ID,
        List.of(new PlaceOrderCommand.Line("SKU-1", 2))
    );

    var result = useCase.execute(command);

    assertEquals("PLACED", result.status());
    assertEquals(1, repository.savedOrders().size());
    assertEquals(result.orderId(),
        repository.savedOrders().get(0).id().value());
}
~~~

This is an illustrative example; fixtures, `Order` types, and fake repositories must be defined per the actual domain. Tests should fix time, prices, inventory, and external responses so results are repeatable.

### 6.3. Mapping tests for each adapter

Each adapter needs its own tests to ensure external data is translated accurately:

- REST mappers preserve customer, SKU, quantities, and business-significant fields.
- UI mappers do not drop required fields or inject values that alter intent.
- Application results map cleanly to JSON, status codes, view models, and messages.
- Business errors map to corresponding error codes or messages rather than turning into false successes.

Extract mapping into plain Java methods/classes when mapping has multiple rules or is reused across places. Pure functions are easier to test than framework-coupled controllers.

### 6.4. Parity testing across interfaces

Create a canonical set of business inputs and the same authenticated actor. Feed that input through both the REST mapper and the UI mapper, and verify that both produce equivalent commands. Next, run the use case in two independent fixtures with identical initial data, clocks, prices, inventory, and external port responses; compare application results and business side effects.

~~~java
@Test
void restAndUiMapTheSameIntentToTheSameBusinessOutcome() {
    var actorId = CUSTOMER_ID;
    var restCommand = restMapper.toCommand(restRequestFixture(), actorId);
    var uiCommand = uiMapper.toCommand(uiFormFixture(), actorId);

    assertEquals(restCommand, uiCommand);

    var restResult = newTestUseCase().execute(restCommand);
    var uiResult = newTestUseCase().execute(uiCommand);

    assertEquals(restResult, uiResult);
}
~~~

`newTestUseCase` must build independent fixtures with identical configuration, such as empty repositories, fixed clocks, and matching fake pricing. If the use case generates random IDs, inject an ID generator so tests can control values; otherwise compare equivalent business fields and verify side-effect counts rather than asserting equal random IDs.

The test above proves that both adapters map the same intent and the use case yields the same outcome under identical conditions. It does not replace domain unit tests, error tests, or integration tests against real systems.

### 6.5. Contract and integration tests

- Contract tests verify API requests/responses, HTTP codes, schemas, and API version compatibility rules.
- Persistence adapter integration tests verify mapping and queries against an appropriate database.
- UI integration tests verify forms, validation display, navigation, and rendering of results.
- End-to-end tests verify key flows end-to-end through the bootstrap and real adapters.

You do not need an end-to-end test for every combination of interface × use case × framework. Keep most tests in the domain, application, and mappers; select a few end-to-end flows to confirm everything is wired properly.

## 7. Consistent error handling and security

### Errors

The application should report errors with business meaning, such as `InsufficientStock`, `OrderNotAllowed`, or `InvalidOrderState`. The REST adapter may map them to HTTP 409 or 422; the UI adapter may display an inline form error or error page. Never let the domain throw `ResponseStatusException` or let the application return HTTP status codes.

Distinguish input format errors from business errors. Wrong JSON types can be rejected in the adapter. A nonexistent SKU or an order exceeding a credit limit is the outcome of a business check. Two interfaces may phrase them differently, yet must preserve the same error meaning.

### Security

Adapters authenticate credentials and pass verified identity into the application. Rules like “only the order owner or an authorized staff member may cancel an order” must be enforced in the use case or inner policy. Hiding a button in the UI improves usability; it does not replace server-side authorization.

If REST and UI legitimately have different permissions per product requirements, model actors, roles, or policies explicitly. Never let such differences emerge accidentally inside controllers.

## 8. Common design mistakes

| Practice | Problem | Remedy |
|---|---|---|
| Controller computes prices or applies discounts | Each interface may apply a different rule | Move rules into domain/use case |
| Application accepts `HttpServletRequest` or form DTOs | Use case depends on UI | Map to independent commands/queries |
| Returning JPA entities straight as JSON | Database schema leaks into API | Use response DTOs in adapters |
| UI hides buttons instead of enforcing authorization | Other APIs can bypass the check | Enforce permissions in use case/policy |
| Comparing HTML with JSON in parity tests | Compares wrong layer; brittle tests | Compare commands, application results, and side effects |
| Singleton presenter stores request outcomes | Concurrent requests can overwrite each other | Use stateless or request-scoped presenters |
| Forcing every UI to share one use case despite different intent | Business flow becomes convoluted | Create separate use cases when policies or intents genuinely differ |

Not every interface must share one use case. If a staff member performs “place order on behalf of customer” with distinct permissions and rules, that may be a different use case from “customer places own order”. Reuse appropriate domain policies while keeping use case names and contracts true to their business intent.

## 9. Safe interface migration path

1. Document current use case behavior: inputs, rules, outputs, errors, and system side effects.
2. Separate what is protocol/presentation from what is business policy.
3. Define input ports, commands/queries, and results in the application; move rules into the domain or use case.
4. Build the new adapter, map inputs to the application contract, and translate results to the interface format.
5. Run the same business test suite against the use case; add mapper and contract tests per adapter.
6. Run parity tests with controlled data and conditions; investigate any difference in commands, results, or side effects.
7. Shift traffic or users to the new interface gradually, monitor errors, and reconcile business outcomes.

Before retiring the old interface, verify critical flows, access control, error handling, idempotency, and external integrations. For operations with side effects, do not run both adapters concurrently on the same live request just to compare them; use test fixtures, simulated data, or safe shadow mechanisms to avoid duplicate transactions.

## 10. Review checklist

- [ ] Every interface invokes an application input port rather than calling repositories or domain adapters directly.
- [ ] Commands/queries do not depend on HTTP, template engines, or UI frameworks.
- [ ] Business rules are enforced inside the domain/use cases.
- [ ] REST DTOs and view models belong strictly to their respective adapters.
- [ ] Application results carry stable business meaning without presentation formatting.
- [ ] Identity and access rights are verified on the server side.
- [ ] Business errors preserve consistent meaning across interfaces.
- [ ] Tests verify mapping, use cases, side effects, and business outcomes.
- [ ] Parity tests control clocks, ID generators, and responses from output ports.
- [ ] Composition root wires adapters to use cases without placing business logic in configuration.

## 11. Applied exercise

An order management system currently has a REST API. The team wants to add a web UI for customer support staff. Staff can search orders, view details, and request order cancellation; customers may cancel only their own orders before shipment.

Design the Clean Architecture organization and describe how to verify that the new web UI does not alter business rules.

In your solution:

1. Identify which use cases can be shared and which require a separate contract for staff operations.
2. Propose input ports, commands/queries, and application results for order cancellation.
3. Specify which data REST and the web UI must map into the command, and where actor identity comes from.
4. Identify which adapter is responsible for converting business errors into HTTP responses or UI messages.
5. Write a test plan covering domain, use case, mappers, and parity tests under identical input conditions.
6. Explain how to verify that users cannot bypass authorization rules by calling the API directly.

An acceptable design must demonstrate that the UI only changes interaction and presentation, while all business decisions remain enforced at an independently testable application/domain boundary.
