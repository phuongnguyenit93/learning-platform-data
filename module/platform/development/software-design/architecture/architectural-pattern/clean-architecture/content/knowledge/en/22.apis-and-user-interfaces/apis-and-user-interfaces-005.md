# Supporting REST, GraphQL, CLI, or Other Interfaces via Inbound Adapters

## 1. One use case, many ways to send requests into the system

An order management application has a feature to **view order details**. Users may access that feature via a REST API for mobile, GraphQL for a web client, a CLI for operations staff, or a desktop/server-rendered UI.

If each channel queries the database and checks permissions on its own, the same rule gets implemented multiple times and gradually drifts. If every channel is forced to share one controller or one HTTP DTO, new interfaces get bound to the old contract.

Clean Architecture solves this with **inbound adapters** (*driving adapters*): each channel translates its own request into an application command/query and calls an **input port**. The use case enforces policy; the adapter converts results and errors back into its respective protocol.

**Core idea:** REST, GraphQL, CLI, and UI can invoke the same input port when they request the same application action. They still keep their own routes, schemas, arguments, responses, authentication mechanisms, and error conventions.

This lesson belongs to the **APIs and User Interfaces** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module aims to separate business policy from user interfaces, databases, and frameworks under the **Dependency Rule**, while designing entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system stays easy to change.

After this lesson, you will be able to identify inbound adapters, design input ports usable from multiple channels, map REST/GraphQL/CLI/UI into commands/queries, keep authorization checks at the proper boundary, and test each adapter without duplicating business policy.

## 2. What is an inbound adapter?

An **inbound adapter** is a component that receives external signals and converts them into calls to an application’s input port. It is an entry point to a use case, not the owner of core policy.

| Channel | Common inbound adapter | Adapter’s job |
| --- | --- | --- |
| REST | Controller/resource handler | Read path, query, headers, body; map HTTP status and JSON |
| GraphQL | Query/mutation resolver | Read arguments, context; map result and GraphQL errors |
| CLI | Command handler/command runner | Parse arguments, options, stdin; map output and exit code |
| Server-rendered UI | Page/action controller | Read form, session, route; build view model/redirect |
| In-process desktop/mobile | UI event handler/view controller | Convert events into commands and update view state |
| Message broker | Consumer/message handler | Decode message, verify metadata, invoke use case, and ack/retry |

A web frontend running in a browser and calling a REST API is a **client of a server-side inbound adapter**. JavaScript in the browser does not directly become an adapter of the application server. If the UI runs in the same process (such as JavaFX or a desktop app), the event handler can act directly as an inbound adapter.

### 2.1. An inbound adapter is not an input port

- **Input port** belongs to the application, named after the action/use case: `GetOrderDetailsInputPort`, `PlaceOrderInputPort`.
- **Inbound adapter** belongs on the outside: `OrderRestController`, `OrderGraphQlController`, `OrderCliCommand`.
- **Interactor** implements the input port, coordinating the domain and output ports.

Adapters may depend on input ports; the reverse must never happen. The application does not need to know whether a request arrived from a URL, a GraphQL field, or a terminal command.

### 2.2. Architecture diagram

```mermaid
flowchart TB
    REST["REST Controller"]
    GQL["GraphQL Resolver"]
    CLI["CLI Command"]
    UI["Desktop / Server UI"]
    PORT["GetOrderDetailsInputPort"]
    UC["GetOrderDetailsInteractor"]
    DOMAIN["Order / access policy"]
    READER["OrderReader output port"]
    DB["Persistence Adapter"]

    REST --> PORT
    GQL --> PORT
    CLI --> PORT
    UI --> PORT
    UC -.->|"implements"| PORT
    UC --> DOMAIN
    UC --> READER
    DB -.->|"implements"| READER
```

Channels do not call each other. The REST controller does not call the GraphQL resolver; the CLI does not call the controller to reuse business logic. **All of them call the same input port** when the application intent is the same.

## 3. Deciding when to share an input port

Do not choose a port merely because two endpoints return similar data. Compare the **business intent** and the rules that must be protected.

| Two requests | Can they share a port? | Reason |
| --- | --- | --- |
| REST GET order by ID and GraphQL `order(id)` both view an order per user permissions | Yes | Same view-details use case |
| CLI `orders show` and desktop UI opening the order details page | Yes | Different UI, same intent |
| REST create order and GraphQL `createOrder` both create an order with the same rules | Possibly | Same use case; each adapter maps its own input |
| GraphQL list query and a report-export use case with different filtering policies | Probably not | Goals and data requirements may differ |
| REST `cancelOrder` and CLI `force-cancel` bypassing certain conditions | Do not force together if semantics differ | Forced cancellation needs its own use case and permissions |

**Do not create a generic input port** such as `execute(Map<String,Object>)` to serve every channel. It erases types, obscures intent, and pushes contract errors to runtime. Each input port should express a named action with explicit input data.

## 4. Running example: view order details

Assumptions:

1. An order has an ID, an owning customer ID, a total amount in VND, and a status.
2. Users may only view orders that belong to them.
3. If the order is not found or the user does not own it, the use case throws the same `OrderUnavailable` error to avoid disclosing whether the order exists.
4. REST, GraphQL, and CLI all require the same business information but have different presentation contracts.

Examples use Java 17. Each code block corresponds to a file in its package; the code focuses on boundaries and mapping, omitting full authentication/serialization wiring for each framework.

### 4.1. Domain and application contract

```java
// example/domain/Order.java
package example.domain;

public record Order(
        String id,
        String ownerId,
        long totalVnd,
        Status status) {

    public enum Status { DRAFT, CONFIRMED, CANCELLED }

    public Order {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()
                || totalVnd < 0 || status == null) {
            throw new IllegalArgumentException("Invalid order");
        }
    }

    public boolean belongsTo(String actorId) {
        return ownerId.equals(actorId);
    }
}
```

```java
// example/application/GetOrderDetailsQuery.java
package example.application;

public record GetOrderDetailsQuery(String orderId, String actorId) {
    public GetOrderDetailsQuery {
        if (orderId == null || orderId.isBlank()
                || actorId == null || actorId.isBlank()) {
            throw new IllegalArgumentException("Missing query information");
        }
        orderId = orderId.strip();
        actorId = actorId.strip();
    }
}
```

```java
// example/application/OrderDetails.java
package example.application;

import example.domain.Order;

public record OrderDetails(
        String orderId, long totalVnd, Order.Status status) {}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String orderId);
}
```

```java
// example/application/GetOrderDetailsInputPort.java
package example.application;

@FunctionalInterface
public interface GetOrderDetailsInputPort {
    OrderDetails execute(GetOrderDetailsQuery query);
}
```

```java
// example/application/OrderUnavailable.java
package example.application;

public final class OrderUnavailable extends RuntimeException {
    public OrderUnavailable() {
        super("Unable to access order");
    }
}
```

```java
// example/application/GetOrderDetailsInteractor.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public final class GetOrderDetailsInteractor
        implements GetOrderDetailsInputPort {

    private final OrderReader orders;

    public GetOrderDetailsInteractor(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public OrderDetails execute(GetOrderDetailsQuery query) {
        Objects.requireNonNull(query, "query");
        Order order = orders.findById(query.orderId())
                .filter(found -> found.belongsTo(query.actorId()))
                .orElseThrow(OrderUnavailable::new);

        return new OrderDetails(
                order.id(), order.totalVnd(), order.status());
    }
}
```

The use case receives `actorId` from the application query and enforces access rights itself. The adapter must obtain the actor ID from a **trusted authentication source** and translate it into an identifier the application understands. Never allow clients to supply `actorId` in JSON or GraphQL arguments to claim ownership.

`OrderReader` is an output port owned by the application; the persistence adapter implements it. If the database fails, the adapter must signal an infrastructure error separately rather than turning connection errors into `Optional.empty()`, because “not found” and “unable to read” are two distinct situations.

## 5. REST adapter: routes and HTTP contract on the outside

The REST controller receives path and principal, builds the query, calls the input port, and maps the result to an HTTP DTO.

```java
// example/adapter/rest/OrderRestResponse.java
package example.adapter.rest;

public record OrderRestResponse(
        String id, long totalVnd, String status) {}
```

```java
// example/adapter/rest/OrderRestController.java
package example.adapter.rest;

import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderDetails;
import example.adapter.security.ActorIdMapper;
import java.security.Principal;
import java.util.Objects;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public final class OrderRestController {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final ActorIdMapper actorIds;

    public OrderRestController(
            GetOrderDetailsInputPort getOrderDetails,
            ActorIdMapper actorIds) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.actorIds = Objects.requireNonNull(actorIds);
    }

    @GetMapping("/{id}")
    public OrderRestResponse get(
            @PathVariable("id") String id,
            Principal principal) {
        String actorId = actorIds.fromPrincipal(principal);
        OrderDetails result = getOrderDetails.execute(
                new GetOrderDetailsQuery(id, actorId));
        return new OrderRestResponse(
                result.orderId(),
                result.totalVnd(),
                result.status().name());
    }
}
```

`ActorIdMapper` belongs to the security/web adapter, mapping an authenticated principal to an internal ID:

```java
// example/adapter/security/ActorIdMapper.java
package example.adapter.security;

import java.security.Principal;

public interface ActorIdMapper {
    String fromPrincipal(Principal principal);
}
```

The example declares only the mapper contract. A real implementation must rely on the identity provider and how the application maps subject/username to a customer ID. Do not assume `Principal.getName()` is always the customer ID itself.

REST can map application errors to HTTP:

```java
// example/adapter/rest/OrderRestErrors.java
package example.adapter.rest;

import example.application.OrderUnavailable;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class OrderRestErrors {
    public record ErrorBody(String code) {}

    @ExceptionHandler(OrderUnavailable.class)
    public ResponseEntity<ErrorBody> unavailable() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorBody("ORDER_NOT_FOUND"));
    }
}
```

HTTP 404 is the contract choice in this example to conceal whether an order exists yet belongs to someone else. Another API might choose 403; what matters is that the policy is intentional and consistent. Validation, authentication, rate-limiting, and infrastructure errors need separate mappings; never return stack traces or SQL to the client.

## 6. GraphQL adapter: resolver invokes the same input port

A GraphQL resolver is not a use case. It is an adapter that translates GraphQL fields/arguments/context into an application call.

Illustrative schema:

```graphql
type Query {
  order(id: ID!): OrderView
}

type OrderView {
  id: ID!
  totalVnd: String!
  status: String!
}
```

The schema uses `String` for money to avoid the signed 32-bit limit of GraphQL `Int`. A production contract can use a custom scalar or a clearly documented integer/decimal convention.

```java
// example/adapter/graphql/OrderGraphQlView.java
package example.adapter.graphql;

public record OrderGraphQlView(
        String id, String totalVnd, String status) {}
```

```java
// example/adapter/graphql/OrderGraphQlController.java
package example.adapter.graphql;

import example.adapter.security.ActorIdMapper;
import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderDetails;
import java.security.Principal;
import java.util.Objects;
import org.springframework.graphql.data.method.annotation.Argument;
import org.springframework.graphql.data.method.annotation.QueryMapping;
import org.springframework.stereotype.Controller;

@Controller
public final class OrderGraphQlController {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final ActorIdMapper actorIds;

    public OrderGraphQlController(
            GetOrderDetailsInputPort getOrderDetails,
            ActorIdMapper actorIds) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.actorIds = Objects.requireNonNull(actorIds);
    }

    @QueryMapping
    public OrderGraphQlView order(
            @Argument String id, Principal principal) {
        String actorId = actorIds.fromPrincipal(principal);
        OrderDetails result = getOrderDetails.execute(
                new GetOrderDetailsQuery(id, actorId));
        return new OrderGraphQlView(
                result.orderId(),
                Long.toString(result.totalVnd()),
                result.status().name());
    }
}
```

The code follows Spring for GraphQL; how `Principal` is supplied to the resolver depends on the application’s security/context configuration. You can use `@AuthenticationPrincipal` or extract the authenticated context according to your integration. Never accept an actor ID from a client-controlled GraphQL argument.

GraphQL typically reports errors via the `errors` field in the GraphQL response and may still return HTTP 200 when a field errors. Therefore, configure a dedicated exception resolver/error handler to map `OrderUnavailable` to an appropriate error code rather than bringing HTTP `ResponseEntity` into the application. If a GraphQL query has multiple fields needing the same data, consider batching/DataLoader in the adapter to avoid N+1 queries; that is a query optimization, not a reason to put GraphQL types into a use case.

## 7. CLI adapter: parse command, invoke use case, return exit code

A CLI is a true inbound adapter. It receives arguments and converts them into a query; the use case needs no knowledge of terminal syntax.

```java
// example/adapter/cli/OrderCli.java
package example.adapter.cli;

import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderDetails;
import example.application.OrderUnavailable;
import java.io.PrintStream;
import java.util.Objects;

public final class OrderCli {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final CliActorProvider actorProvider;
    private final PrintStream out;
    private final PrintStream err;

    public OrderCli(
            GetOrderDetailsInputPort getOrderDetails,
            CliActorProvider actorProvider,
            PrintStream out,
            PrintStream err) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.actorProvider = Objects.requireNonNull(actorProvider);
        this.out = Objects.requireNonNull(out);
        this.err = Objects.requireNonNull(err);
    }

    public int run(String[] args) {
        if (args == null || args.length != 2
                || !"show".equals(args[0])
                || args[1].isBlank()) {
            err.println("Usage: orders show <order-id>");
            return 2;
        }
        try {
            String actorId = actorProvider.currentActorId();
            OrderDetails result = getOrderDetails.execute(
                    new GetOrderDetailsQuery(args[1], actorId));
            out.printf("Order: %s%n", result.orderId());
            out.printf("Total VND: %d%n", result.totalVnd());
            out.printf("Status: %s%n", result.status());
            return 0;
        } catch (OrderUnavailable ex) {
            err.println("Unable to access order");
            return 4;
        }
    }
}
```

```java
// example/adapter/cli/CliActorProvider.java
package example.adapter.cli;

public interface CliActorProvider {
    String currentActorId();
}
```

`CliActorProvider` must obtain identity from a verified login session, credential, or service account. Never treat an arbitrary `--actor-id` argument as proof that the user has permission to view an order. For an admin CLI, define explicit permissions for admin commands instead of skipping checks inside the application.

Exit codes belong to the CLI contract: `0` for success, `2` for syntax errors, `4` for inaccessible order in this example. REST and GraphQL do not need these codes; each adapter expresses the same outcome according to its own protocol.

## 8. Desktop or server-rendered UI

In a JavaFX/Swing app or server-side UI, the event handler can call the input port directly:

```java
// example/adapter/ui/OrderScreenController.java
package example.adapter.ui;

import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderUnavailable;
import java.util.Objects;

public final class OrderScreenController {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final UiActorProvider actorProvider;
    private final OrderScreenView view;

    public OrderScreenController(
            GetOrderDetailsInputPort getOrderDetails,
            UiActorProvider actorProvider,
            OrderScreenView view) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.actorProvider = Objects.requireNonNull(actorProvider);
        this.view = Objects.requireNonNull(view);
    }

    public void onOpenOrder(String orderId) {
        try {
            var result = getOrderDetails.execute(
                    new GetOrderDetailsQuery(
                            orderId, actorProvider.currentActorId()));
            view.showOrder(
                    result.orderId(),
                    result.totalVnd(),
                    result.status().name());
        } catch (OrderUnavailable ex) {
            view.showError("Unable to load order");
        }
    }
}
```

```java
// example/adapter/ui/UiActorProvider.java
package example.adapter.ui;

public interface UiActorProvider {
    String currentActorId();
}
```

```java
// example/adapter/ui/OrderScreenView.java
package example.adapter.ui;

public interface OrderScreenView {
    void showOrder(String orderId, long totalVnd, String status);
    void showError(String message);
}
```

`UiActorProvider` and `OrderScreenView` are UI adapter abstractions to be implemented by the specific framework. For asynchronous operations, the handler must manage loading, cancellation, UI toolkit thread affinity, and errors according to the UI lifecycle; never block the UI thread with a long network/database call. The example catches only `OrderUnavailable`; other technical errors must be handled at an appropriate error boundary instead of being masked as “not found”.

If the UI is an SPA running in a browser, the frontend calls REST/GraphQL over the network; it does not inject a Java input port into the browser. **Server controllers/resolvers remain the inbound adapters of the backend application.**

## 9. Configuring multiple adapters to share one use case

The composition root constructs one implementation of the input port and injects it into the required adapters:

```java
// example/bootstrap/OrderEntryPointsConfiguration.java
package example.bootstrap;

import example.adapter.cli.CliActorProvider;
import example.adapter.cli.OrderCli;
import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsInteractor;
import example.application.OrderReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderEntryPointsConfiguration {
    @Bean
    public GetOrderDetailsInputPort getOrderDetails(OrderReader orders) {
        return new GetOrderDetailsInteractor(orders);
    }

    @Bean
    public OrderCli orderCli(
            GetOrderDetailsInputPort input,
            CliActorProvider actorProvider) {
        return new OrderCli(input, actorProvider, System.out, System.err);
    }
}
```

The configuration above illustrates the input port and CLI beans; REST/GraphQL controllers can be picked up via Spring component scanning. `ActorIdMapper`, `CliActorProvider`, and `OrderReader` must be configured per environment. There is no need to instantiate a desktop UI in a process that only serves the REST API.

A stateless use case can be a singleton if its dependencies are thread-safe and hold no per-request state. Each adapter receives the same input port; commands/queries are created fresh per invocation. The composition root decides which adapters are enabled in each process/profile.

## 10. Maintaining boundaries when channel contracts differ

Sharing a use case does not mean sharing a single request/response DTO across every channel.

| Concern | Where handled |
| --- | --- |
| REST path, query string, JSON fields, HTTP status | REST adapter |
| GraphQL schema, fields/arguments, nullability, resolver errors | GraphQL adapter |
| CLI flags, stdin, text output, exit codes | CLI adapter |
| UI events, loading/error states, view models | UI adapter |
| Order access rights, business policy, result data | Application/domain |
| SQL, ORM, caching, transactions | Output/persistence adapter |

### 10.1. Two-layer validation

- **Transport validation:** checks protocol syntax, such as non-empty REST paths, right JSON types, present GraphQL arguments, or enough CLI arguments.
- **Application/domain validation:** checks action preconditions, access permissions, and invariants; never assume every request passes through the same controller.

REST can reject malformed JSON before invoking the use case. Yet the use case must still enforce conditions like valid order IDs and actor permissions, because the CLI, GraphQL, or a message consumer can also invoke it.

### 10.2. Authentication and authorization

Authentication identifies **who is calling**; authorization decides **what that caller is allowed to do on which resource**.

- Adapters/frameworks can verify tokens, sessions, certificates, or CLI credentials.
- Adapters translate the verified identity into an application context/actor ID.
- The use case/domain checks permissions against the resource and business policy.
- Output adapters must not let persistence errors leak unauthorized data.

Never trust a client-supplied actor ID as an arbitrary input field. If the same use case is invoked by a background job, service account, or admin CLI, represent the actor/context and its corresponding permissions explicitly.

### 10.3. Errors and semantics per channel

| Application outcome | REST | GraphQL | CLI/UI |
| --- | --- | --- | --- |
| Order unavailable | HTTP 404 per example contract | GraphQL error code `ORDER_UNAVAILABLE` or null field per schema | Error exit code / friendly message |
| Invalid input | HTTP 400 | GraphQL validation/input error | Usage error exit code or field validation |
| Unauthorized action | HTTP 403 or 404 per policy | GraphQL authorization error | Insufficient permission message |
| Storage unavailable | Appropriate HTTP 5xx | GraphQL error hiding infrastructure details | System exit code, safe message |
| Success | JSON + status | GraphQL data | Output/view state |

Do not let the application return `ResponseEntity`, GraphQL `DataFetcherResult`, or call `System.exit`. The application expresses outcomes/errors using neutral types; each adapter chooses its protocol representation.

### 10.4. Idempotency, retries, and concurrency

A REST client may retry on timeout; a message consumer may redeliver a message; a CLI command may be re-run. For **read queries**, retries are usually simpler yet still need timeouts and rate limits. For commands with side effects (placing orders, payments, cancellations), multiple inbound adapters must obey the same idempotency and concurrency rules.

Do not assume two requests arriving from two protocols are two distinct business actions. If the business intent is the same, the use case must handle idempotency keys, optimistic locking, or transactions as required. Adapters can extract an idempotency key from an HTTP header or message metadata and pass it into the command per the application contract.

### 10.5. Versioning contracts per channel

REST may require path/header versioning; GraphQL typically evolves its schema by adding fields and deprecating old ones; a CLI may need backward-compatible flags/exit codes for scripts; a UI may deploy simultaneously against a different backend version. **You do not need to version the input port every time a JSON field is renamed.** Keep the application contract stable when use case semantics are unchanged, and handle versioning/compatibility in adapters and API contracts.

## 11. Testing: one use case, each adapter tested independently

### 11.1. Use case unit tests only need fake output ports

```java
// example/application/GetOrderDetailsInteractorTest.java — JUnit 5
package example.application;

import example.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetOrderDetailsInteractorTest {
    @Test
    void returnsDetailsForOwner() {
        OrderReader fake = id -> Optional.of(
                new Order("O-42", "C-7", 250_000L,
                        Order.Status.CONFIRMED));
        var useCase = new GetOrderDetailsInteractor(fake);

        var result = useCase.execute(
                new GetOrderDetailsQuery("O-42", "C-7"));

        assertEquals("O-42", result.orderId());
        assertEquals(250_000L, result.totalVnd());
        assertEquals(Order.Status.CONFIRMED, result.status());
    }

    @Test
    void doesNotRevealMissingVersusNotOwned() {
        OrderReader missing = id -> Optional.empty();
        OrderReader otherOwner = id -> Optional.of(
                new Order("O-42", "C-999", 250_000L,
                        Order.Status.CONFIRMED));

        var missingUseCase = new GetOrderDetailsInteractor(missing);
        var otherUseCase = new GetOrderDetailsInteractor(otherOwner);
        var query = new GetOrderDetailsQuery("O-42", "C-7");

        assertThrows(OrderUnavailable.class,
                () -> missingUseCase.execute(query));
        assertThrows(OrderUnavailable.class,
                () -> otherUseCase.execute(query));
    }
}
```

This unit test verifies the shared policy in one place. It has no dependency on REST, GraphQL, CLI, or Spring.

### 11.2. Adapter tests verify channel-specific mapping

Each adapter must test what belongs to its channel:

- **REST:** path/body/headers into query; principal maps to the right actor; result into JSON; errors into expected statuses/bodies.
- **GraphQL:** fields/arguments/context into query; selection set returns expected fields; errors have expected codes/schema.
- **CLI:** command syntax, actor provider, output, and exit codes.
- **UI:** events into queries, loading/error states, and view updates; test on the UI toolkit if needed.

For example, a REST adapter test using `MockMvc` can verify mapping without a database:

```java
// example/adapter/rest/OrderRestControllerTest.java — JUnit 5 + MockMvc
package example.adapter.rest;

import example.adapter.security.ActorIdMapper;
import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderDetails;
import example.domain.Order;
import java.security.Principal;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class OrderRestControllerTest {
    @Test
    void mapsHttpRequestToApplicationQuery() throws Exception {
        GetOrderDetailsInputPort input = mock(GetOrderDetailsInputPort.class);
        ActorIdMapper actors = principal -> "C-7";
        when(input.execute(new GetOrderDetailsQuery("O-42", "C-7")))
                .thenReturn(new OrderDetails(
                        "O-42", 250_000L, Order.Status.CONFIRMED));
        MockMvc mvc = standaloneSetup(
                new OrderRestController(input, actors)).build();

        mvc.perform(get("/api/orders/O-42")
                .principal((Principal) () -> "subject-C7"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("O-42"))
            .andExpect(jsonPath("$.status").value("CONFIRMED"));

        verify(input).execute(new GetOrderDetailsQuery("O-42", "C-7"));
    }
}
```

The test uses a fake mapper and a mocked input port to verify REST adapter mapping. It does not test token validation or the filter chain; that requires integration tests with real authentication configuration. Compiling the test requires Mockito and Spring MVC Test on the test classpath.

### 11.3. Contract/integration tests per protocol

When adapters serve independent consumers:

- REST contract tests protect status codes, JSON field names, optional fields, and versioning.
- GraphQL schema tests protect field names, nullability, error extensions, and query shapes.
- CLI tests protect syntax, exit codes, and output relied upon by operational scripts.
- UI tests protect critical interactions and accessibility semantics.
- Integration tests confirm adapters connect properly to input ports and persistence output ports.

A shared use case test **does not replace** contract tests for each API. Conversely, contract tests do not replace domain/use case tests.

## 12. Common design mistakes

1. **Each adapter implements business logic on its own:** REST checks permissions, GraphQL forgets to check, CLI skips them. Move policies into use cases/domain.
2. **Using a controller as a shared service:** GraphQL calls the REST controller internally, or CLI calls a web controller method. Both should invoke the input port directly.
3. **Application imports protocols:** input port takes `HttpServletRequest`, GraphQL `DataFetchingEnvironment`, or CLI `String[]`. Convert them into neutral commands/queries.
4. **One DTO for every channel:** REST, GraphQL, and UI have different needs. Keep application responses neutral; each adapter defines its own DTO/view model.
5. **Trusting identity from request bodies:** actor IDs must come from trusted security contexts/credentials, and then the use case checks resource permissions.
6. **Creating generic input ports:** `execute(Map)` loses semantics. Name ports after actions and use structured types.
7. **Enabling every adapter in every process:** a CLI does not need a GraphQL server; a desktop process does not need a message consumer if unused. The composition root wires only needed entry points.
8. **Collapsing all error differences into one string:** REST statuses, GraphQL errors, and CLI exit codes each have their own contracts; map them consistently from application errors.

## 13. Process for adding a new inbound adapter

1. Determine whether the new adapter serves the **same use case or a different action**.
2. If the same action, reuse the existing input port and command/query; if semantics differ, define a separate input port/use case.
3. Define authentication, actor mapping, and transport validation.
4. Create adapter-specific request/response/view models; never let framework types enter the application.
5. Invoke the input port via constructor injection; never instantiate interactors directly or call another adapter.
6. Map errors and results according to the channel’s contract.
7. Add adapter tests and contract/integration tests; keep use case unit tests independent.
8. Register the adapter in the composition root/process that needs it and verify lifecycle/configuration.

## 14. Self-assessment exercises

**Exercise A — Same port or new use case?** REST views an order by ID, GraphQL queries an order by ID, and CLI displays an order, all viewing details. Sketch the three adapters calling one input port, indicating each protocol’s specific data.

*Hint:* Same view-details intent, so they can share `GetOrderDetailsInputPort`; each adapter constructs `GetOrderDetailsQuery` from a trusted identity source and produces its own output.

**Exercise B — Adding a mutation.** GraphQL needs `cancelOrder(id)` while REST already has a cancellation endpoint.

*Hint:* If the cancellation policy is the same, both adapters invoke a shared `CancelOrderInputPort`; domain/use case checks state and permissions. The GraphQL resolver does not call the REST controller.

**Exercise C — Protecting actor identity.** A request sends a forged actor ID to view another user’s order.

*Hint:* Never take actor ID from the body. Verify principal/token, map subject to internal actor ID in the adapter, pass it into the application query; the use case checks ownership.

**Exercise D — Multi-channel error design.** The use case throws `OrderUnavailable`; map it to REST, GraphQL, and CLI without importing any protocol types into the application.

*Hint:* REST chooses status/body, GraphQL chooses error code/extensions, CLI chooses stderr/exit code. Keep a single semantically neutral application error.

**Exercise E — Testing.** List which tests use fake output ports, which need `MockMvc`/`GraphQlTester`/CLI harnesses, and which must verify real security.

*Hint:* Use case unit tests protect policy; adapter tests protect mapping; contract/integration tests protect protocol; security integration tests protect identity/filter chains.

## 15. Takeaways

**Inbound adapters are the entry points to a use case.** REST controllers, GraphQL resolvers, CLI commands, and UI handlers translate protocol-specific requests into commands/queries and invoke an application input port. When sharing the same business intent, multiple adapters can use the same input port without calling one another.

Keep routes, schemas, CLI syntax, view models, authentication mapping, and error presentation on the adapter side. Keep resource access control and business rules in the use case/domain; keep persistence and frameworks in output adapters. With these boundaries, the system can add or swap a communication channel without duplicating policy or pulling frameworks into the core.
