# Scope of Use, Limitations, and Prerequisites Before Practicing RSocket

## Lesson Objectives

After this lesson, you will be able to:

- Explain what communication needs RSocket solves in Java applications.
- Choose the right interaction model: request-response, fire-and-forget, request-stream, or request-channel.
- Recognize when to use TCP and when WebSocket is needed.
- Evaluate limitations around reliability, security, operations, and compatibility.
- Identify the prerequisites to prepare before building clients and servers with Java or Spring Boot.

## Where Does RSocket Sit in Application Architecture?

RSocket is an application protocol for asynchronous and reactive communication between two connected endpoints. It supports exchanging data across multiple interaction models, allows one connection to carry multiple concurrent logical streams, and provides a mechanism to regulate how much data the receiver requests.

Within this module, we focus on RSocket over **TCP** and **WebSocket**, along with how to implement clients and servers using Java and Spring Boot. RSocket is typically suitable when two components need to exchange data continuously, need to send and receive within the same communication session, or need to transmit a data stream that can be regulated according to the receiver's processing capacity.

For example, a market-pricing service can answer a request for the current price and then continuously emit price changes. A collaborative application can both send user actions and receive updates from the server. These scenarios can be modeled naturally using RSocket's interaction models.

RSocket is not a message broker, nor does it define your application's business logic, data structures, or storage policies. It provides communication between peers; the application must still design data contracts, authentication, error handling, and appropriate reliability.

## Four Interaction Models to Distinguish

RSocket defines four core interaction models. Choosing the right model helps the API clearly express data flow and expectations on both sides.

| Interaction Model | Data Flowing Over Connection | When Suitable |
|---|---|---|
| Request-response | One request, one response | Looking up information, computing, or invoking an operation needing a result |
| Fire-and-forget | One request, no interaction-level response | Sending a signal or command where the sender does not need to wait for a result |
| Request-stream | One request, multiple responses | Monitoring prices, statuses, logs, or continuously updating data |
| Request-channel | A stream of requests and a stream of responses | Continuous bidirectional exchange, such as collaborative sessions or real-time control |

These models do not represent four different transport protocols. They are interaction patterns running over an RSocket connection.

### Request-response

The client sends one payload and receives at most one response payload. This is the easiest model to start with and generally fits operations with a deterministic single result.

### Fire-and-forget

The client sends a payload without waiting for a response from the server-side application. Because there is no business response, the client cannot rely on this interaction model to be certain the operation was processed successfully. If you need confirmation, a transaction ID, or safe retries, design additional mechanisms at the application layer.

### Request-stream

The client sends an initial request and receives multiple response elements over time. The stream can complete, produce an error, or be canceled. This is an appropriate choice for continuous data that the client subscribes to with a filter or condition—for example, the price of a stock ticker.

### Request-channel

Both sides can simultaneously send elements in their respective streams. This model fits a bidirectional interactive communication session. Because both sides can emit data, the design must clearly specify message meanings, processing order, and how the session terminates.

## Connections, Transports, and Logical Streams

An RSocket session begins by establishing a connection and exchanging initialization information. Thereafter, the two peers can open multiple logical streams over the same physical connection. Each stream has its own identifier so requests, payloads, errors, and cancellation signals are matched accurately to the corresponding activity.

High-level diagram:

```mermaid
flowchart LR
    C[Java client] -->|TCP or WebSocket| T[RSocket connection]
    T --> S[RSocket server]
    C -.->|Request-response / Stream / Channel| S
    S -.->|Payload / Error / Complete| C
```

**TCP** is usually suitable for direct communication between Java services or applications when both ends can open a TCP connection. TCP provides an ordered byte stream; RSocket adds frame structure and application-layer interaction semantics.

**WebSocket** fits when integrating with web environments or infrastructure that already supports WebSocket. Web browsers cannot open arbitrary TCP connections from JavaScript, so WebSocket is the typical choice for browsers to communicate with an RSocket server. When deploying over WebSocket, verify proxy settings, load balancers, Origin rules, and environment security policies.

RSocket separates the interaction protocol from the transport, but support for each transport depends on the library and deployment configuration. In the module's hands-on exercises, check which transports your library version supports rather than assuming every environment has identical capabilities.

## Appropriate Scope of Use

RSocket is worth considering when a system has one or more of the following needs:

- **Bidirectional real-time exchange:** the client both sends actions and receives update events in the same session.
- **Continuous data emission:** the server provides a data stream to one or more clients, such as telemetry, device statuses, or market prices.
- **Service-to-service communication with multiple interaction models:** one connection needs to support both single requests and data streams.
- **Flow regulation:** the receiver needs to control how many more elements are emitted to avoid overload.
- **Web application integration:** a client running in the browser needs to communicate with the backend over WebSocket.

| Need | Initial Direction of Choice | Reason |
|---|---|---|
| Simple CRUD, minimal real-time interaction | REST/HTTP is usually easier to implement | Tooling, caching, gateways, and observability are already widespread |
| One request needing one result | RSocket request-response or HTTP | Choose based on architecture and need for long-lived connections |
| Server emitting continuous data to client | RSocket request-stream or raw WebSocket | RSocket has explicit stream and demand models |
| Both sides sending data over time | RSocket request-channel | Built-in defined bidirectional interaction model |
| Durable queues, processing while consumer is offline | Message broker like Kafka or RabbitMQ | Requires persistence, distribution, and consumption independent of connection sessions |
| Broadcasting events to a large number of independent consumers | Message broker or event streaming platform | Requires fan-out, retention, and scaling by consumer |

The table above serves as guidance, not an absolute rule. A system can use REST for public APIs, RSocket for internal real-time flows, and a message broker for events needing persistence or background processing.

## Limitations to Take Into Account

### RSocket Does Not Automatically Create Business Reliability

Fire-and-forget has no processing acknowledgment response. Even with request-response, receiving an error or losing a connection does not always tell the client how far the server progressed with the business logic. Retrying a request can create duplicate side effects.

For critical operations, design request identifiers, idempotency, processing-state persistence, and retry rules at the business layer. If messages must be stored for consumers to retrieve after being offline, use an appropriate storage mechanism or message broker.

### Backpressure Must Be Supported End-to-End

RSocket has a demand mechanism so the receiver can request how many more elements it wants on applicable streams. This regulates data flow, but does not automatically make every piece of application code non-blocking.

If a handler invokes blocking queries, waits on synchronous I/O, or holds resources too long, the processing pipeline can still stall. Understand how the reactive library schedules work, how to bound resources, and how to handle slow consumers.

### Long-Lived Connections Carry Operational Costs

A long-lived connection requires lifecycle management: timeouts, keepalive, heartbeats, connection closing, reconnection, and resource cleanup. When deploying multiple instances, account for concurrent connection counts, load-balancer connection distribution, and draining during deployments.

RSocket includes a resumption mechanism in the protocol, though resuming a session after disconnect is not enabled automatically in every application. Check implementation support, resume configuration, and how frame state is stored. Resumption also does not replace durable business state persistence.

### Multiplexing Does Not Eliminate Transport Limits

Many logical streams can share one connection. This reduces the need to open separate connections, yet streams still share connection resources. With TCP, packet loss can delay delivery across the entire ordered byte stream, affecting streams on the same connection.

Monitor load, payload sizes, latency, concurrent stream counts, and connection limits. Do not treat multiplexing as a guarantee that all streams are always performance-isolated.

### Security Must Be Designed in Multiple Layers

RSocket does not automatically authenticate caller identities or grant permissions for individual business operations. Applications must determine how to authenticate, authorize by route or data, manage credentials, and audit activity.

When data traverses untrusted networks, configure TLS for TCP or WSS for WebSocket according to deployment infrastructure. With WebSocket, check Origin policies, proxies, and browser connection policies. Do not put tokens or sensitive data into metadata or logs without appropriate protection.

### Ecosystem and Compatibility Must Be Checked

Not every API gateway, proxy, monitoring tool, or client library understands RSocket. WebSocket may be more broadly supported in web infrastructure, yet still requires properly configuring timeouts, frame limits, and connection upgrades.

Additionally, RSocket does not replace schema design and payload versioning. Both sides must still agree on serialization, MIME types, metadata, handling of new fields, and compatibility during independent deployments.

## Prerequisites Before Practicing

You do not need to master every topic below before starting. However, understanding the core fundamentals will help you read code, analyze errors, and avoid confusing the protocol with the framework.

| Knowledge Area | Preparation Level Needed | Why It Is Needed |
|---|---|---|
| Basic Java | Familiarity with classes, interfaces, generics, exceptions, lambdas, and app structure | Reading and writing Java clients/servers |
| Basic Spring Boot | Familiarity with app config, dependency injection, beans, and controllers | Integrating RSocket server and client in applications |
| Reactive Streams and Reactor | Understanding `Publisher`, `Subscriber`, `Subscription`, demand; distinguishing `Mono` and `Flux` | Grasping data streams, backpressure, cancellation, and async errors |
| Computer Networking | Understanding addresses, ports, TCP, connections, and timeouts | Diagnosing connection errors and choosing transports |
| HTTP and WebSocket | Basic understanding of handshakes, WebSocket connections, Origin, and proxies | Integrating web clients and deploying over web infrastructure |
| Serialization | Familiarity with DTOs, JSON, and MIME type concepts | Ensuring both sides decode payloads consistently |
| Testing and Observability | Familiarity with logs, integration tests, and reading stack traces | Verifying communication, errors, and connection lifecycles |

### Reactive Concepts to Grasp

In the Reactor ecosystem commonly seen with Spring:

- `Mono<T>` represents an asynchronous result with at most one element.
- `Flux<T>` represents an asynchronous stream that can emit multiple elements.
- `Publisher` is the data source; `Subscriber` receives the data.
- `Subscription` allows the subscriber to request more data or cancel the subscription.
- Backpressure is how the subscriber regulates the amount of data it wants to receive.

Do not merely memorize `Mono` and `Flux`. Understand when data is emitted, how errors travel down the stream, which operations can block, and what happens when the subscriber cancels a subscription.

## Guiding Example: A Request-Response in Spring

The minimal example below illustrates how an RSocket route maps to a handler. The snippet assumes the project already has the appropriate RSocket dependencies and a pre-configured `RSocketRequester`.

Server side:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

record GreetingRequest(String name) {}
record GreetingResponse(String message) {}

@Controller
class GreetingController {

    @MessageMapping("greetings")
    Mono<GreetingResponse> greet(GreetingRequest request) {
        return Mono.just(
            new GreetingResponse("Hello " + request.name())
        );
    }
}
```

Client side:

```java
Mono<GreetingResponse> response = requester
    .route("greetings")
    .data(new GreetingRequest("Lan"))
    .retrieveMono(GreetingResponse.class);
```

The route `greetings` is the logical address for the client to select the handler. The payload is serialized and deserialized according to both sides' codec configuration. The return value is `Mono`, representing a single asynchronous response.

When moving to request-stream, the handler can return `Flux<T>` and the client receives with `retrieveFlux(...)`. For request-channel, both sides work with data streams. Subsequent lessons will dive deeper into each interaction model, metadata, flow control, security, and connection recovery.

## How to Decide Whether to Use RSocket

Before choosing RSocket for a feature, answer the following questions:

1. Do both sides need real-time communication or continuous data exchange?
2. Does data only flow one way, require a single response, or require two simultaneous streams?
3. Does the receiver need to regulate the data emission rate?
4. Is the client a Java application or a browser? Does the network environment support TCP or WebSocket?
5. When a connection drops, does the business logic need to ignore it, retry, resume the session, or replay from stored data?
6. How will the system authenticate, authorize, limit resources, and observe each route/stream?

If the answers indicate a need for real-time streams, bidirectional interactions, or backpressure, RSocket is worth trying. If the primary requirement is durable message persistence, fan-out to independent consumers, or handling offline receivers, add a message broker or dedicated storage mechanism.

## Preparing for the Hands-On Exercises

Before writing code, make sure you can:

- Run a Spring Boot application and add dependencies matching your project version.
- Distinguish `Mono` from `Flux`, and read a simple Reactor pipeline.
- Run client and server in a local environment, identifying host and port.
- Explain how payloads are serialized and which route will handle a given payload.
- Read logs when connections fail, when handlers emit errors, and when streams are canceled.

Once you have this foundation, you can practice connection setup, request-response, fire-and-forget, request-stream, and request-channel step by step; then expand to metadata, flow control, security, resumption, testing, and real-time operations.
