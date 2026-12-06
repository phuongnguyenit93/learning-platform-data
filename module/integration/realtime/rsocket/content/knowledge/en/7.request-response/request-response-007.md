# Practice: Querying Order Status with Request-Response

In an e-commerce system, a client often needs to ask the server for the current status of an order: whether the order has been accepted, paid, handed over to a carrier, or delivered successfully. This is a query with a single input and a single result, so the RSocket `request-response` interaction model is an appropriate choice.

In this hands-on lesson, we build an RSocket server with Spring Boot exposing the `orders.status` route, then write a Java client that sends an order ID and receives exactly one response. The exercise focuses on the data flow from client to handler and back, how to represent business outcomes, error handling, and testing reactive publishers.

## 1. Objectives and interaction contract

After completing this lesson, you can:

- Choose `request-response` for a query operation with one request and at most one response.
- Declare an RSocket route using `@MessageMapping` in Spring.
- Send payloads from a client using `RSocketRequester`.
- Receive results as a `Mono` and handle results asynchronously.
- Distinguish a non-existent order status from communication errors or processing errors.
- Test results using Reactor Test.

Contract for the example:

| Component | Value |
|---|---|
| Route | `orders.status` |
| Request | `OrderStatusRequest` containing `orderId` |
| Response | `OrderStatusResponse` containing `orderId`, `status`, `updatedAt`, `message` |
| Interaction model | Request-response |
| Transport | TCP |
| Response count | At most one response per request |

Request example:

```json
{
  "orderId": "ORD-1002"
}
```

Response example:

```json
{
  "orderId": "ORD-1002",
  "status": "SHIPPED",
  "updatedAt": "2026-11-22T08:30:00Z",
  "message": "Order has been handed over to the shipping carrier"
}
```

`status` is an application-defined business status. Values such as `CREATED`, `PAID`, `PACKING`, `SHIPPED`, `DELIVERED`, `CANCELLED`, and `NOT_FOUND` can be used. These values are not standard RSocket protocol error codes.

## 2. How does request-response work?

The client sends a `REQUEST_RESPONSE` frame on an RSocket stream. The server processes the request and returns at most one `PAYLOAD` response frame; the response marks completion with the `COMPLETE` flag. If processing fails, the stream ends with an `ERROR` frame.

```mermaid
sequenceDiagram
    participant C as Order Client
    participant S as RSocket Server
    participant O as OrderStatusService
    C->>S: REQUEST_RESPONSE orders.status
    Note over C,S: Payload contains orderId
    S->>O: findStatus(orderId)
    O-->>S: OrderStatusResponse
    S-->>C: PAYLOAD response
    Note over C,S: Stream ends after one response
```

In Spring, the client usually sees the result as `Mono<OrderStatusResponse>`. `Mono` represents at most one element or an error. It is neither a list nor a continuous stream of updates.

If the business requirement needs to receive multiple order status changes over time, `request-stream` would be more suitable. This lesson only queries the status at query time, so request-response is used.

## 3. Preparing the Spring Boot project

Create a Spring Boot application with the RSocket dependency. With Gradle and Spring Boot dependency management configured, the primary dependencies can be declared as follows:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rsocket'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
}
```

The starter provides RSocket integration for Spring Boot. The application uses Jackson or the corresponding message codec to convert Java DTOs into payloads and vice versa. Ensure the client and server agree on the data format, typically JSON in this example.

Configure the server in `src/main/resources/application.properties`:

```properties
spring.rsocket.server.transport=tcp
spring.rsocket.server.port=7000
```

The server will listen for RSocket connections over TCP on port `7000`. If the port is already used by another application, choose a different port and update the client address accordingly.

## 4. Declaring request and response DTOs

Create two data types to describe the contract. Place each `public record` in its own Java file (`OrderStatusRequest.java` and `OrderStatusResponse.java`). Using Java records keeps DTOs concise and immutable:

```java
import java.time.Instant;

public record OrderStatusRequest(String orderId) {
}

public record OrderStatusResponse(
    String orderId,
    String status,
    Instant updatedAt,
    String message
) {
}
```

`OrderStatusRequest` carries only the information needed for the lookup. `OrderStatusResponse` returns the order ID, current status, update timestamp, and display message. In a larger application, place DTOs in a separate contract package so client and server can share or version the contract clearly.

Avoid returning the entire order entity when the client only needs the status. A minimal response reduces transmitted data, prevents accidentally exposing internal fields, and keeps the API contract more stable when the storage model evolves.

## 5. Building the status lookup service

To stay focused on RSocket, we use in-memory sample data. In a real system, the service can query a database or call another order service via a reactive API.

```java
import java.time.Instant;
import java.util.Map;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class OrderStatusService {

    private final Map<String, OrderStatusResponse> orders = Map.of(
        "ORD-1001", new OrderStatusResponse(
            "ORD-1001", "PAID",
            Instant.parse("2026-11-22T08:00:00Z"),
            "Order has been paid"
        ),
        "ORD-1002", new OrderStatusResponse(
            "ORD-1002", "SHIPPED",
            Instant.parse("2026-11-22T08:30:00Z"),
            "Order has been handed over to the shipping carrier"
        )
    );

    public Mono<OrderStatusResponse> findStatus(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            return Mono.error(
                new IllegalArgumentException("orderId must not be blank")
            );
        }

        OrderStatusResponse response = orders.get(orderId);
        if (response != null) {
            return Mono.just(response);
        }

        return Mono.just(new OrderStatusResponse(
            orderId,
            "NOT_FOUND",
            null,
            "Order not found"
        ));
    }
}
```

The example returns `NOT_FOUND` as a business response so the client can display the query result normally. Conversely, a blank `orderId` is an invalid request, so the service emits an error. In a real system, agree on the error convention with the client: which cases are business outcomes and which terminate the stream with an RSocket error.

## 6. Creating an RSocket endpoint with @MessageMapping

Create a controller to receive requests on the `orders.status` route:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class OrderStatusController {

    private final OrderStatusService orderStatusService;

    public OrderStatusController(OrderStatusService orderStatusService) {
        this.orderStatusService = orderStatusService;
    }

    @MessageMapping("orders.status")
    public Mono<OrderStatusResponse> getStatus(
        OrderStatusRequest request
    ) {
        return orderStatusService.findStatus(request.orderId());
    }
}
```

Spring reads the route from the RSocket metadata, converts the data payload into `OrderStatusRequest`, and invokes the handler method. The `Mono<OrderStatusResponse>` value is converted by Spring into the response for the request-response interaction.

The route name is a contract between client and server. If the client sends `order.status` while the server registers `orders.status`, the connection can still be established, but the request will not find a matching handler. Manage routes as part of the API contract and avoid scattering route strings in multiple places.

## 7. Writing a client with RSocketRequester

The client creates a connection to the server, sends the request to the route, and requests decoding the response into `OrderStatusResponse`:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;

public class OrderStatusClient {

    private final RSocketRequester requester;

    public OrderStatusClient(String host, int port) {
        this.requester = RSocketRequester.builder()
            .connectTcp(host, port)
            .block();
    }

    public Mono<OrderStatusResponse> findStatus(String orderId) {
        return requester.route("orders.status")
            .data(new OrderStatusRequest(orderId))
            .retrieveMono(OrderStatusResponse.class);
    }
}
```

The constructor uses `.block()` so the example keeps synchronous client creation simple. In a reactive application, create the connection as a `Mono<RSocketRequester>` and compose it into the business pipeline, or initialize and manage the requester at an appropriate lifecycle point. Do not call `block()` on an event-loop thread.

The `findStatus` method returns a `Mono`, so it does not block a thread and executes only when the publisher is subscribed to. You can use the result in another service by composing `flatMap`, `map`, or other Reactor operators instead of blocking to get the value immediately.

Example of running the client standalone in a command-line task:

```java
OrderStatusClient client = new OrderStatusClient("localhost", 7000);

client.findStatus("ORD-1002")
    .doOnNext(System.out::println)
    .block();
```

This is a convenient way to demonstrate and test manually. A long-running application must manage connection lifecycles and close RSocket resources upon shutdown. Do not create a new connection for each query when an active requester can be reused.

## 8. Trying out the request-response flow

Start the Spring Boot server first. Once the server is listening on TCP port `7000`, run the client and query `ORD-1002`.

The processing flow runs as follows:

1. The client connects via TCP and completes RSocket setup.
2. The client sends a request to route `orders.status` with a payload containing `orderId = ORD-1002`.
3. Spring maps the route to `OrderStatusController.getStatus`.
4. The controller calls `OrderStatusService.findStatus`.
5. The service returns an `OrderStatusResponse` inside a `Mono`.
6. Spring encodes the response into an RSocket payload and sends it back to the client.
7. The client decodes the payload into `OrderStatusResponse`; the stream ends after that response.

Expected output has status `SHIPPED`:

```text
OrderStatusResponse[
  orderId=ORD-1002,
  status=SHIPPED,
  updatedAt=2026-11-22T08:30:00Z,
  message=Order has been handed over to the shipping carrier
]
```

Try querying `ORD-1001` to receive status `PAID`. Try querying `ORD-9999` to receive `NOT_FOUND`. These three outcomes demonstrate that client and server agree on the route, payload, and response schema.

## 9. Testing the publisher with StepVerifier

You can test the client publisher without calling `.block()` using Reactor Test. With the server running, test the real interaction over RSocket as follows:

```java
import org.junit.jupiter.api.Test;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.test.StepVerifier;

class OrderStatusClientIntegrationTest {

    @Test
    void shouldReturnCurrentOrderStatus() {
        RSocketRequester requester = RSocketRequester.builder()
            .connectTcp("localhost", 7000)
            .block();

        StepVerifier.create(
                requester.route("orders.status")
                    .data(new OrderStatusRequest("ORD-1002"))
                    .retrieveMono(OrderStatusResponse.class)
            )
            .expectNextMatches(response ->
                "ORD-1002".equals(response.orderId())
                    && "SHIPPED".equals(response.status())
            )
            .verifyComplete();
    }
}
```

This is an integration test requiring the sample server to be running at `localhost:7000`. In a project's automated test suite, start the server for tests using an appropriate test configuration and manage closing the requester after the test to avoid leaking connections.

Beyond the happy path, also test:

- A non-existent order ID returns `NOT_FOUND` per the business contract.
- A blank `orderId` causes the publisher to emit a validation error.
- An inactive server causes connect or request operations to emit a transport error.
- A wrong route sent by the client prevents the interaction from mapping to a handler.
- A codec-incompatible payload causes decoding to fail.

## 10. Handling timeouts and errors on the client

A status query usually needs a clear response time limit. You can apply `timeout` to the publisher and log errors:

```java
import java.time.Duration;

Mono<OrderStatusResponse> result = requester.route("orders.status")
    .data(new OrderStatusRequest("ORD-1002"))
    .retrieveMono(OrderStatusResponse.class)
    .timeout(Duration.ofSeconds(3))
    .doOnError(error -> log.warn(
        "Unable to query order status", error
    ));
```

Client-side timeout terminates the publisher's wait at the configured duration. Depending on timing and stream state, interaction cancellation may be sent to the peer. A timeout does not prove the server failed to process the request; the server may have completed, with the reply arriving late. For read-only status queries, bounded retries can be considered if appropriate for system load. Do not retry infinitely, as that can amplify load when the server is overloaded.

Distinguish between result categories:

| Scenario | Client-side manifestation | Handling approach |
|---|---|---|
| Order found | `Mono` emits one response | Display status |
| Order not found | Response has `status = NOT_FOUND` | Report non-existence |
| Invalid request | `Mono` emits an error | Validate input data |
| Server or transport error | `Mono` emits connection/protocol error | Log, check connection, and apply bounded retry if appropriate |
| Wait timeout expired | `TimeoutException` on client side | Display that status could not be retrieved; do not assume order failed |

Do not turn all errors into `NOT_FOUND`. Connection errors, timeouts, or server errors do not mean the order does not exist. Collapsing them into the same response causes the client to display the wrong business state.

## 11. Notes for production applications

The in-memory map example is solely for illustration. When moving to a real system, pay attention to several points:

- **Data source:** use a repository or business service to query current status; avoid synchronous queries that block the event loop.
- **DTO contract:** manage request/response versioning and JSON or other codec formats between client and server.
- **Security:** authenticate clients, verify permission to view orders per user/tenant, and protect transport with TLS.
- **Observability:** log route, correlation ID, processing duration, outcome, and error type; do not log tokens or sensitive payloads.
- **Connections:** reuse the requester, set reasonable timeouts, and manage closing connections according to the application lifecycle.
- **Scaling:** if continuous updates are needed, add a dedicated stream route instead of turning request-response into unbounded polling.

A request-response returns the status at the moment the server processes the request. It does not guarantee the client will automatically receive changes occurring after that point. If a UI needs to always display the latest status, you can combine an initial request-response query with a request-stream subscription to receive subsequent changes.

## 12. Conclusion

Querying order status is a classic example of `request-response`: the client sends one request containing an order ID, and the server processes it and returns at most one response. In Spring, `@MessageMapping("orders.status")` maps the route to the handler; `RSocketRequester` sends the request and receives the result as a `Mono<OrderStatusResponse>`.

When designing the contract, distinguish business outcomes like `NOT_FOUND` from communication or processing errors. Testing success cases, invalid data, wrong routes, and timeouts helps verify that the realtime flow works properly across transport, setup, route, payload, and response.
