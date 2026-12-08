# Changing Communication Channels While Reusing the Same Use Case

A system can expose the same business action through multiple channels: a user places an order via a REST API, an operator runs the operation from a command-line tool, or another system sends a request through a message broker. If each channel re-implements the ordering workflow itself, rules and execution sequences quickly diverge. Layered architecture solves this by giving each channel an adapter in the presentation layer, while those adapters all invoke a single use case contract in the application layer.

Within the scope of the SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED module — learning how to organize software with layered architecture — this lesson focuses on keeping the presentation layer tied to each channel's protocol while reusing orchestration and business rules in the inner layers. The goal is not to force every channel to share the exact same request or response, but to ensure they ask the system to perform a business action with the same meaning.

## 1. Communication Channels and Use Cases Are Two Different Concerns

A **communication channel** describes how an actor interacts with the system. For example:

- A REST API receives HTTP requests and returns HTTP responses.
- A web UI submits forms and displays results.
- A CLI reads arguments or data from stdin, then prints output and returns an exit code.
- A message consumer receives messages from Kafka, RabbitMQ, or another broker.
- A scheduled job invokes the system to process a batch of work at a designated time.

A **use case** describes a goal the system needs to accomplish, such as placing an order, cancelling an order, registering a member, or issuing a refund. A use case should not depend on whether the request came from HTTP, a terminal, or a message broker. If the same business request can be initiated from multiple channels, those channels can call the same application contract.

For instance, placing an order via REST and placing an order from a CLI both need to validate product data, create an order according to business rules, and persist the order. Those steps belong to application and business logic. The difference lies in how data is received, how the caller is authenticated, how errors are presented, and how results are returned.

Separating these two concerns lets communication channels change with minimal impact on business workflows. When adding a CLI to a system that originally had only a REST API, we can build a CLI adapter and map arguments into commands for the existing use case. When migrating from REST to another protocol, business logic remains intact as long as the use case's meaning stays the same.

## 2. Organizing the Presentation Layer into Adapters

The presentation layer sits at the system boundary. Each adapter is responsible for translating between an external protocol and the contract provided by the application layer.

| Adapter / Channel | What the Adapter Does | Data Passed into Application | How Result Is Returned |
|---|---|---|---|
| REST controller | Reads path, query, headers, and JSON body; validates request structure; maps errors to HTTP. | Command or input model of the use case. | HTTP status, headers, and JSON response. |
| CLI adapter | Reads arguments, environment variables, or stdin; checks syntax and displays help. | Same command if the action has the same meaning. | Text or JSON on stdout/stderr and exit code. |
| Message consumer | Decodes message, validates envelope and metadata, handles ack/retry per broker config. | Command constructed from message payload. | Ack, retry, or route failed message to dead-letter queue per operational policy. |
| Web adapter | Receives form data, manages interaction state, and drives UI navigation. | Use case command. | View model, HTML page, or UI data. |

An adapter typically performs four tasks:

1. Receive data in the channel's format.
2. Validate at the protocol and structural level.
3. Convert the data into a use case command/input model and invoke the application contract.
4. Translate application results or errors into a response appropriate for the channel.

An adapter may hold small amounts of conversion logic, but should not become the place where the entire business workflow runs. If a REST controller and a CLI both load products, calculate totals, and create orders on their own, the two flows will drift into two different implementations of the same use case.

## 3. Defining a Protocol-Independent Application Contract

Suppose the system has an order placement use case. We define a contract describing inputs and outputs in the application's language:

~~~java
public record PlaceOrderItem(
    UUID productId,
    int quantity
) {}

public record PlaceOrderCommand(
    UUID customerId,
    List<PlaceOrderItem> items,
    String idempotencyKey
) {
    public PlaceOrderCommand {
        items = List.copyOf(items);
    }
}

public record PlaceOrderResult(
    UUID orderId,
    String status
) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult handle(PlaceOrderCommand command);
}
~~~

PlaceOrderCommand represents the information required to execute the use case. PlaceOrderResult represents the result the application wants to provide. These types do not contain HttpServletRequest, ResponseEntity, Kafka ConsumerRecord, or web UI objects. Consequently, the application layer does not need to know who sent the request or which protocol initially encoded the data.

The idempotencyKey field is needed only if business or operational contracts require detecting duplicate submissions. For a use case without that requirement, this field can be omitted. When a key is present, the application must clearly define the key's scope and retention window, how duplicates are detected, and what result is returned. The fact that a broker may redeliver messages does not automatically mean every command must share the same idempotency mechanism.

The application service implements the contract and coordinates the steps:

~~~java
@Service
class PlaceOrderService implements PlaceOrderUseCase {
    private final ProductCatalog products;
    private final OrderRepository orders;

    PlaceOrderService(ProductCatalog products, OrderRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Override
    @Transactional
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        List<OrderLine> lines = command.items().stream()
            .map(item -> {
                Product product = products.findById(item.productId())
                    .orElseThrow(ProductNotFoundException::new);

                return OrderLine.of(
                    product.id(), item.quantity(), product.price());
            })
            .toList();

        Order order = Order.place(
            CustomerId.of(command.customerId()), lines);

        orders.save(order);

        return new PlaceOrderResult(
            order.id().value(), order.status().name());
    }
}
~~~

This is a condensed example to illustrate boundaries. ProductCatalog and OrderRepository are contracts required by the application service; infrastructure adapters supply concrete implementations. Domain Order is responsible for protecting invariants such as ensuring an order has valid line items. The application service coordinates fetching products, creating the order, and saving the result within a transaction.

The core point is that every adapter calls PlaceOrderUseCase. If JPA is later replaced with a different persistence mechanism, presentation adapters do not need to change because the application contract remains unchanged. If a new channel is added, that channel only needs to convert its input data into an appropriate PlaceOrderCommand.

## 4. Two Different Channels Calling the Same Use Case

### REST Channel

The REST controller handles HTTP and maps the request into a command. HTTP DTOs can reflect the API structure, including field names or backward-compatibility rules of the API:

~~~java
public record PlaceOrderRequest(
    @NotNull UUID customerId,
    @NotEmpty List<@Valid PlaceOrderLineRequest> items,
    String idempotencyKey
) {}

public record PlaceOrderLineRequest(
    @NotNull UUID productId,
    @Positive int quantity
) {}

public record PlaceOrderResponse(UUID orderId, String status) {}
~~~

The controller calls the same application contract:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<PlaceOrderResponse> create(
            @Valid @RequestBody PlaceOrderRequest request) {
        PlaceOrderCommand command = new PlaceOrderCommand(
            request.customerId(),
            request.items().stream()
                .map(item -> new PlaceOrderItem(
                    item.productId(), item.quantity()))
                .toList(),
            request.idempotencyKey()
        );

        PlaceOrderResult result = placeOrder.handle(command);

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new PlaceOrderResponse(
                result.orderId(), result.status()));
    }
}
~~~

Annotations such as @NotNull, @NotEmpty, and @Positive validate structure, types, and input conditions at the HTTP boundary. The controller does not decide whether the order is allowed to be placed; business conditions must be checked in the application or domain layer so every channel is protected.

### Command-Line Channel

A CLI has a different way of receiving input and responding. The adapter can read arguments, convert them into a command, and print the result:

~~~java
@Component
class PlaceOrderCli implements CommandLineRunner {
    private final PlaceOrderUseCase placeOrder;
    private final CliOrderParser parser;

    PlaceOrderCli(PlaceOrderUseCase placeOrder, CliOrderParser parser) {
        this.placeOrder = placeOrder;
        this.parser = parser;
    }

    @Override
    public void run(String... args) {
        if (!parser.isPlaceOrderCommand(args)) {
            return;
        }

        PlaceOrderCommand command = parser.toCommand(args);
        PlaceOrderResult result = placeOrder.handle(command);

        System.out.println("Created order: " + result.orderId());
    }
}
~~~

CliOrderParser is responsible for understanding command-line syntax and converting data into a command. The CLI does not need to know the order is stored using JPA, nor does it need to implement product validation or order creation itself. In a real-world application, the CLI adapter can also turn syntax errors into help output and appropriate exit codes.

### Message Channel

A message consumer can also invoke the same use case when the message payload expresses the same order placement action:

~~~java
@Component
class PlaceOrderListener {
    private final PlaceOrderUseCase placeOrder;

    PlaceOrderListener(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @KafkaListener(topics = "orders-to-place")
    public void receive(OrderRequestedMessage message) {
        PlaceOrderCommand command = new PlaceOrderCommand(
            message.customerId(),
            message.items().stream()
                .map(item -> new PlaceOrderItem(
                    item.productId(), item.quantity()))
                .toList(),
            message.messageId()
        );

        placeOrder.handle(command);
    }
}
~~~

The message listener decodes the message and maps its content into a command. Ack, retry, and dead-letter mechanics are usually handled by the adapter and container/broker configuration. If processing fails, the listener can let the error propagate so the configured retry policy runs. For messages that may be delivered more than once, the system needs to decide how to protect the operation from creating duplicate orders; the message key/ID can be used as an idempotency key if the business contract specifies it.

All of the examples above invoke PlaceOrderUseCase. They do not need to share input DTOs or external output formats. HTTP can return JSON and status 201; the CLI can print the order ID; the message consumer can acknowledge processing. What is reused is the use case and inner rules, while how each channel exchanges data remains with its corresponding adapter.

## 5. Dependency Flow and Execution Flow

The structure can be visualized as follows:

~~~mermaid
flowchart LR
    HTTP[REST controller]
    CLI[CLI adapter]
    MSG[Message consumer]

    PORT[PlaceOrderUseCase]
    APP[PlaceOrderService]
    DOMAIN[Order domain model]
    REPO[OrderRepository port]
    DB[Persistence adapter and database]

    HTTP --> PORT
    CLI --> PORT
    MSG --> PORT
    PORT -.implemented by.-> APP
    APP --> DOMAIN
    APP --> REPO
    REPO -.implemented by.-> DB
~~~

At runtime, a request flows from a presentation adapter to the application service, then to the domain and required infrastructure ports. Presentation adapters depend on the application contract. Source-code dependencies can be arranged so that infrastructure adapters implement interfaces defined by the inner layers; thus, JPA or broker details do not become requirements of the presentation layer.

These layers are logical boundaries. The REST controller, CLI adapter, and application service can live inside the same Spring Boot application. If needed, an adapter can also be packaged or deployed separately, as long as it can invoke the application contract across a defined boundary. Having multiple communication channels does not mean deploying multiple tiers or multiple servers.

## 6. Keeping Channel Differences in the Right Place

Reusing the same use case does not mean every channel must handle everything identically. Certain differences must be kept at the boundary:

- **Format and syntax:** HTTP checks JSON, CLI parses arguments, consumer decodes messages. Each adapter converts data into application input types.
- **Error reporting:** REST maps errors to HTTP statuses and response bodies; CLI prints messages with exit codes; consumer applies retry or dead-letter handling per message processing policy.
- **Identity authentication:** Each channel can use its own mechanism such as tokens, OS accounts, or identity metadata in messages. Identifying the caller belongs to the security boundary. Permission to perform the action must be checked in the use case context or business policy, because another channel could invoke the same action.
- **Request context:** Locale, correlation ID, tracing info, and protocol metadata can be extracted in the adapter. Pass into the application only data that genuinely affects the use case or auditing.
- **Repeatability and ordering:** HTTP clients may resend requests, message brokers may deliver messages multiple times, and CLIs may be re-run by operators. Duplicate-execution safeguards must fit the operation's semantics and be placed where consistency can be guaranteed.

Two types of validation also need to be distinguished. Checking that a request has a `customerId` field, a non-empty `items` list, and a properly typed and formatted `quantity` is communication contract validation. Checking whether the customer is permitted to place an order, whether products are still sellable, and whether the order violates no invariants is application/business validation. A check in the controller can provide early error feedback, but cannot replace rules that must hold across every channel.

Errors must also be clearly categorized. An HTTP request syntax error can become 400; a missing resource error can become 404; a business state violation can be mapped to 409 depending on the API contract. A CLI can use distinct exit codes for argument errors and business errors. With messaging, transient errors can be retried, while unprocessable data errors can be routed to dead-letter queues. The mapping policy belongs to the adapter; the cause and business meaning of the error should be represented stably in the application/domain layer.

## 7. When Not to Force Two Channels onto the Same Use Case

A use case should be shared only when two channels request the same business action. Having the same label in external interfaces is not enough to conclude they are identical.

For example, a "Place Order" button on a website and a "place-order" CLI command may both create an order under the same rules. However, an "OrderPaid" message announcing that an order has been paid may represent a different action: recording payment and transitioning order status. Do not invoke PlaceOrderUseCase just because both mention orders.

If one channel requires an extra business step, determine whether that is a separate use case or merely an additional orchestration step. For example, a staff operation may need to check approval permissions or record a change reason. If that condition is a rule of an administrative action, it needs to be expressed in the application contract or business policy, rather than hidden only inside an internal controller.

Avoid two extremes:

- **Duplicating workflows per channel:** Results in multiple implementations of the same action, leading to drift in rules, transactions, and error handling.
- **One catch-all use case for everything:** Creating commands with numerous flags like `isFromWeb`, `isFromCli`, or `isInternal`, then scattering channel-specific branches across the application service. This forces the application layer to know too much about protocols and makes the use case hard to understand.

If two channels share the same goal but have different input requirements, adapters can transform different inputs into the same command. If goals or rules differ, create separate use case contracts and share the truly common business components.

## 8. Testing Reusability and Channel Swapping

This boundary can be verified with several types of tests:

| Test Scope | What to Verify |
|---|---|
| Application/domain unit tests | The same command yields identical results and business rules, independent of HTTP or CLI. |
| REST adapter tests | JSON maps properly to commands; results and errors become HTTP responses per the API contract. |
| CLI adapter tests | Arguments parse properly; the adapter invokes the use case and outputs appropriate results/exit codes. |
| Message adapter tests | Messages map properly; errors propagate or are handled per configured retry/ack policies. |
| Integration tests | Application contract and infrastructure adapters work together properly with a real database or broker. |

A useful test is to invoke the same PlaceOrderUseCase with two datasets converted from two different adapters and verify that the same business rules are enforced. There is no need to test that the two channels produce identical responses; they may have different formats according to their own contracts.

A sign of weak design is when adding a CLI channel requires copying all logic from the REST controller, or when changing the JSON API forces the application service to change even though the use case's meaning has not changed. Another sign is the domain needing to import HTTP or message broker types. Those signs indicate the boundary between presentation and the inner layers has not been kept clear.

When implementing, start by defining the business action and application contract. Next, build an adapter for each channel to translate input into the contract and results back into the corresponding protocol. Keep business rules in domain, sequencing and coordination in application, and request ingestion, data parsing, and response formatting in the presentation layer. Organizing the system this way lets you add or change communication channels while maintaining the same use case, as long as the business goal of the action remains unchanged.
