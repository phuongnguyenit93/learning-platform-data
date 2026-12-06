# Introduction to Spring Integration Inbound and Outbound Gateways

## Lesson Objectives

Spring Integration uses message channels to connect components inside an application. When an external system needs to call into an internal processing flow and receive a result, you use an **inbound gateway**. When the application needs to send a request to an external system and wait for a result, you use an **outbound gateway**.

For RSocket, Spring Integration provides `RSocketInboundGateway` and `RSocketOutboundGateway`. These two endpoints connect RSocket request/reply interactions with Spring Integration message flows.

After this lesson, you will be able to:

- Distinguish an inbound gateway from an outbound gateway by request direction.
- Distinguish gateways from inbound/outbound channel adapters.
- Understand messages, channels, request channels, and reply channels.
- Configure an RSocket inbound gateway to receive requests from clients.
- Configure an RSocket outbound gateway to call another RSocket service.
- Choose the RSocket interaction model matching a processing flow.
- Manage payload types, metadata, timeouts, and errors in a flow.
- Know when to use a gateway and when one-way messaging suffices.

## Where Does a Gateway Sit in Spring Integration Architecture?

Spring Integration provides a message-driven model for connecting systems. A message typically has a payload and headers. Messages travel through channels from one endpoint to another.

A gateway is the request/reply communication boundary between an external system and an application's message flow. It turns incoming requests into internal messages, and turns flow replies back to the caller.

~~~mermaid
flowchart LR
    E[External system] <-->|Request / Reply| G[Gateway]
    G <-->|Message| C[Message Channel]
    C --> H[Service Activator / Transformer]
    H --> C
~~~

With RSocket, message channels remain the internal coordination mechanism inside the application; RSocket is the protocol at the communication boundary. Gateways bridge the two models so the system can process requests in independent steps, making it easy to add transformers, filters, routers, or service activators.

## How Do Inbound Gateways and Outbound Gateways Differ?

The inbound/outbound names are viewed from the perspective of the Spring Integration application:

- **Inbound gateway:** requests originate from an external system and enter the application. The application processes them and returns replies to the calling system.
- **Outbound gateway:** requests originate from the application and are sent to an external system. External results are brought back into the message flow.

~~~mermaid
flowchart TB
    subgraph Inbound["Inbound gateway"]
      A[Remote RSocket client] -->|Request| B[RSocketInboundGateway]
      B --> C[Request channel]
      C --> D[Internal integration flow]
      D --> E[Reply]
      E --> B
      B -->|Response| A
    end
    subgraph Outbound["Outbound gateway"]
      F[Internal integration flow] --> G[Request channel]
      G --> H[RSocketOutboundGateway]
      H -->|RSocket request| I[Remote RSocket service]
      I -->|Response| H
      H --> J[Reply channel]
      J --> K[Next internal handler]
    end
~~~

| Criterion | Inbound gateway | Outbound gateway |
|---|---|---|
| Request origin | External client/system | Spring Integration application |
| Direction | External → application | Application → external |
| Role | Exposes an internal flow as an endpoint | Calls an external service from an internal flow |
| Outcome | Reply is sent back to the requester | Reply is placed onto the next channel |
| RSocket component | `RSocketInboundGateway` | `RSocketOutboundGateway` |

Examples:

- A device sends `inventory.lookup` over RSocket. An inbound gateway receives the request, routes it into the inventory-checking flow, and returns the result.
- An order-processing flow needs to query a remote pricing service. An outbound gateway sends `pricing.quote` over RSocket, receives the quote, and feeds it back into the order-processing flow.

## How Does a Gateway Differ from a Channel Adapter?

Gateways and channel adapters are both integration endpoints, yet their exchange contracts differ.

| Endpoint | Communication direction | Business reply in same interaction? | Example |
|---|---|---|---|
| Inbound channel adapter | External system → application | No | Receiving one-way telemetry |
| Outbound channel adapter | Application → external system | No | Emitting a one-way event |
| Inbound gateway | External system → application | Yes | Client queries device status and gets result |
| Outbound gateway | Application → external system | Yes | Flow calls pricing service and receives quote |

If no reply is needed, a channel adapter usually expresses intent better. If the caller needs a result or request/reply correlation must be preserved, a gateway is the right choice.

In Spring Integration, `RSocketInboundGateway` can accept different interaction models. For fire-and-forget, it sends the message one-way into the flow. For interactions with responses, the gateway correlates the flow's reply with the RSocket response.

## Components in a Message Flow

A simple flow can consist of:

- **Message:** payload plus headers, such as `InventoryRequest` and correlation ID.
- **MessageChannel:** path carrying messages between endpoints.
- **Gateway:** entry or outbound call point of the system.
- **Transformer:** converts a payload from one type to another.
- **Filter:** decides whether a message continues forward.
- **Router:** selects a target channel based on content or headers.
- **Service Activator:** invokes a business method or service.
- **Reply channel:** where the result of a request/reply endpoint arrives.

Common channels:

| Channel | Characteristics | When to use |
|---|---|---|
| `DirectChannel` | Invokes subscriber on the sender thread; commonly links direct steps | Simple flows, synchronous handling |
| `ExecutorChannel` | Offloads processing to an executor | Decoupling execution threads; requires configuring an executor |
| `QueueChannel` | Holds messages in a queue for later consumption | Buffering and decoupling producers/consumers |
| `FluxMessageChannel` | Reactive channel supporting Publisher and demand | Reactive data streams, RSocket streams/channels |

Choose channels based on concurrency and backpressure requirements. A `DirectChannel` does not automatically turn blocking calls into non-blocking ones. If handlers perform blocking I/O, design an appropriate scheduler or executor.

## Adding the Spring Integration RSocket Dependency

Spring Integration's RSocket module is provided via the `spring-integration-rsocket` artifact.

Maven:

~~~xml
<dependency>
    <groupId>org.springframework.integration</groupId>
    <artifactId>spring-integration-rsocket</artifactId>
</dependency>
~~~

Gradle:

~~~kotlin
implementation("org.springframework.integration:spring-integration-rsocket")
~~~

To avoid locking a version that conflicts with Spring Boot, use Spring Boot dependency management or import the Spring Integration BOM. If managing versions independently, choose a Spring Integration release compatible with the application's Spring Framework, Reactor, and RSocket versions.

This module provides components such as:

- `ServerRSocketConnector`: starts an RSocket server listener and registers inbound endpoints.
- `ClientRSocketConnector`: manages connections/requesters to an RSocket server.
- `RSocketInboundGateway`: bridges RSocket requests into message flows.
- `RSocketOutboundGateway`: sends requests from message flows to an RSocket peer.
- `RSocketStrategies`: codecs and payload/metadata conversion strategies.

## Inbound Gateway: Receiving Requests from RSocket Clients

Suppose an inventory service needs to expose route `inventory.lookup`. An RSocket client sends a request to this route. On the Spring Integration side, the inbound gateway receives the request and forwards the payload into the internal flow.

~~~mermaid
sequenceDiagram
    participant C as RSocket client
    participant G as RSocketInboundGateway
    participant Q as request channel
    participant S as Inventory service
    C->>G: REQUEST_RESPONSE route=inventory.lookup
    G->>Q: Message<InventoryRequest>
    Q->>S: Invoke business logic
    S-->>Q: InventoryView
    Q-->>G: Reply message
    G-->>C: RSocket response
~~~

### Configuring the Server Connector

Example starting an RSocket server listener:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.rsocket.ServerRSocketConnector;

@Configuration
class RSocketServerConfiguration {

    @Bean
    ServerRSocketConnector serverRSocketConnector() {
        return new ServerRSocketConnector("0.0.0.0", 7000);
    }
}
~~~

The connector manages the RSocket server and auto-detects inbound RSocket endpoints in the application context. In deployment environments, select bind address, port, TLS, and security policies according to network topology. The example above illustrates only a basic TCP listener.

### Declaring an Inbound Gateway with Java DSL

Example flow handling a request-response:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.rsocket.RSocketInteractionModel;
import org.springframework.integration.rsocket.dsl.RSockets;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Bean
IntegrationFlow inventoryInboundFlow(InventoryService inventoryService) {
    return IntegrationFlow
        .from(RSockets.inboundGateway("/inventory.lookup")
            .interactionModels(RSocketInteractionModel.requestResponse))
        .<Flux<InventoryRequest>, Mono<InventoryView>>transform(requests ->
            requests.next()
                .flatMap(request -> inventoryService.find(request.sku()))
        )
        .get();
}
~~~

Here:

- `RSockets.inboundGateway(...)` creates an endpoint receiving requests at the path.
- `interactionModels(...)` restricts which RSocket interaction types the endpoint accepts.
- The gateway forwards the request into the message flow. RSocket Integration represents inbound payloads as a reactive publisher.
- `transform(...)` takes the first request, calls the service, and produces a Mono reply.
- The gateway sends the reply back to the RSocket client.

RSocket inbound gateways support multiple interaction models. Without explicit restriction, an endpoint may support whichever models the implementation permits. Enable only the interaction types that the flow actually handles properly.

### Configuring with an RSocketInboundGateway Bean

You can declare the endpoint and channel explicitly:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.integration.rsocket.inbound.RSocketInboundGateway;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.support.DirectChannel;

@Bean
MessageChannel inventoryRequestChannel() {
    return new DirectChannel();
}

@Bean
RSocketInboundGateway inventoryInboundGateway() {
    RSocketInboundGateway gateway =
        new RSocketInboundGateway("/inventory.lookup");
    gateway.setRequestChannelName("inventoryRequestChannel");
    return gateway;
}
~~~

A transformer or service activator subscribed to the channel processes the message. When request/reply is needed, the downstream flow must produce a reply properly so the gateway sends it back to the requester. Connector configuration can auto-detect endpoints, or you can bind the connector directly to the gateway for explicit registration.

### Inbound Payloads and Data Types

The inbound gateway receives RSocket data and uses `RSocketStrategies` to decode the payload. You can configure a request element type or supply strategies with the matching decoders.

If no target type is configured, default conversion depends on content type: text data may decode as String; other content is typically kept as a byte array. For business DTOs, register appropriate codecs and ensure clients send the matching MIME type.

For inbound publishers, each element can be decoded individually. Depending on requirements, `decodeFluxAsUnit` can change how the gateway handles the entire Flux. Never assume a multi-element stream is automatically collapsed into a single object.

## Outbound Gateway: Calling an RSocket Service from a Message Flow

Suppose an order flow needs to query a pricing service at host `pricing-service`, port 7000, route `pricing.quote`. The outbound gateway takes messages from a request channel, sends requests over RSocket, and returns responses to the flow.

~~~mermaid
sequenceDiagram
    participant F as Order integration flow
    participant Q as pricingRequestChannel
    participant G as RSocketOutboundGateway
    participant R as Pricing RSocket service
    participant P as pricingReplyChannel
    F->>Q: Message<QuoteRequest>
    Q->>G: Request message
    G->>R: REQUEST_RESPONSE route=pricing.quote
    R-->>G: QuoteResponse
    G-->>P: Reply message
    P-->>F: Continue order processing
~~~

### Configuring the Client Connector

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.rsocket.ClientRSocketConnector;

@Configuration
class PricingRSocketClientConfiguration {

    @Bean
    ClientRSocketConnector pricingRSocketConnector() {
        return new ClientRSocketConnector("pricing-service", 7000);
    }
}
~~~

`ClientRSocketConnector` holds the requester built from the RSocket connection to the target service. The connector is reused by the outbound gateway instead of opening a new connection per message.

### Declaring an Outbound Gateway with Java DSL

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.rsocket.RSocketInteractionModel;
import org.springframework.integration.rsocket.ClientRSocketConnector;
import org.springframework.integration.rsocket.dsl.RSockets;

@Bean
IntegrationFlow pricingOutboundFlow(
        ClientRSocketConnector pricingRSocketConnector) {

    return IntegrationFlow
        .from("pricingRequestChannel")
        .handle(RSockets.outboundGateway("/pricing.quote")
            .interactionModel(RSocketInteractionModel.requestResponse)
            .expectedResponseType(QuoteResponse.class)
            .clientRSocketConnector(pricingRSocketConnector))
        .channel("pricingReplyChannel")
        .get();
}
~~~

Configuration parts:

- Route `/pricing.quote` identifies the endpoint on the remote RSocket service.
- `requestResponse` selects the one-request, one-response interaction model.
- `expectedResponseType(QuoteResponse.class)` specifies the response decoding type.
- `clientRSocketConnector(...)` provides the connection to the peer.
- The reply is sent to the next channel in the flow.

If the route varies per message, the outbound gateway supports a route expression evaluated against payload or headers. Use dynamic routes only with a clear contract and input validation; never let untrusted client input dictate internal routes without authorization.

## Choosing the RSocket Interaction Model for a Gateway

A gateway is a request/reply concept at the integration level, while RSocket has multiple interaction models. Pick the model matching the input data and response.

| RSocket model | Behavior | How it is used with a gateway |
|---|---|---|
| Request-response | One request, at most one response | Most common for gateways querying a service and receiving a result |
| Fire-and-forget | One request, no business response | Inbound flow receives one-way messages; outbound gateway has no business result |
| Request-stream | One request opens many responses | Used when the flow needs continuous data |
| Request-channel | Bidirectional request and response streams | Used when both sides exchange multiple payloads |

The outbound gateway defaults to request-response. When choosing another interaction model, declare it explicitly to prevent contract misunderstandings.

Outbound request-stream example:

~~~java
.handle(RSockets.outboundGateway("/prices.watch")
    .interactionModel(RSocketInteractionModel.requestStream)
    .expectedResponseType(PriceTick.class)
    .clientRSocketConnector(marketDataConnector))
~~~

For request-channel, the message payload must be a Publisher, and you should declare the publisher element type so the encoder picks the right codec. The gateway supports `publisherElementType` or a corresponding expression.

### Note on Outbound Gateway Flux Replies

`RSocketOutboundGateway` is asynchronous. Reply payloads are wrapped inside a Mono to preserve request scope. For request-stream or request-channel, the response Flux sits inside the reply Mono. Downstream must consume the publisher properly.

If the flow needs to flatten the response into individual messages, you can use a `FluxMessageChannel` and a passthrough service activator:

~~~java
@ServiceActivator(
    inputChannel = "rsocketReplyChannel",
    outputChannel = "fluxMessageChannel"
)
Flux<?> flattenResponse(Flux<?> payload) {
    return payload;
}
~~~

Do not call `subscribe()` manually mid-flow without explicit lifecycle management. Let channels and the reactive pipeline coordinate demand, cancellation, and errors.

## When Is a Gateway Effectively One-Way?

Gateways are normally used for request/reply. However, an RSocket inbound gateway also accepts fire-and-forget. Under this model, the gateway sends the message to the output channel without waiting for a business reply.

An outbound gateway can also be configured for fire-and-forget. There is then no business response to place on a reply channel. The gateway still returns a publisher representing completion/failure of the send operation; if subscription triggering and error handling are needed, configure an appropriate output channel.

If the use case is purely emitting telemetry or notifications, consider a one-way channel adapter rather than using a gateway just to ignore replies.

## Metadata and Headers in Gateways

RSocket metadata can carry routes, authentication, correlation IDs, or application-specific context. Spring Integration outbound gateways support metadata expressions evaluated from the request message. The expression must return a Map mapping metadata values to MIME types.

Conceptual example:

~~~java
import java.util.Map;

import org.springframework.util.MimeType;

.handle(RSockets.outboundGateway("/orders.create")
    .interactionModel(RSocketInteractionModel.requestResponse)
    .expectedResponseType(OrderReceipt.class)
    .metadata(message -> Map.of(
        message.getHeaders().get("correlationId"),
        MimeType.valueOf("text/plain")
    ))
    .clientRSocketConnector(orderConnector))
~~~

This sketches metadata configuration; use MIME types and data types matching the peer's decoder. Do not mistake Spring message headers for automatically propagated RSocket metadata. Only metadata configured/encoded per contract reaches the remote peer.

With inbound gateways, metadata can be extracted into message headers depending on `RSocketStrategies` and metadata extractors. Flows can use correlation IDs for logging or reply correlation, yet never treat client-supplied headers as proof of authentication.

## Error Handling, Timeouts, and Replies

A gateway forms a request/reply boundary, so you must define what happens when the flow or remote peer does not answer.

Common error categories:

- **Connection error:** unable to open or maintain an RSocket connection.
- **Setup error:** peers disagree on session, MIME types, or security settings.
- **Route error:** remote peer lacks the target route.
- **Decode error:** payload or metadata mismatches the codec.
- **Handler error:** internal or remote service throws an error.
- **Timeout:** request receives no reply within the allowed window.
- **Cancellation:** caller stops waiting and cancels the interaction.

Configure timeouts according to business SLAs. A timeout does not prove the remote service did not process the request; if the response is lost after a transaction commits, the outcome may be unknown. For operations with side effects, use a command ID/idempotency key and a status lookup API.

Spring Integration supports an error channel for routing flow errors. Inbound gateways can configure timeouts/reply timeouts and `errorOnTimeout` to emit `MessageTimeoutException` when downstream fails to reply in time. Decide which errors translate into business responses, which terminate the RSocket interaction, and which require retries.

## Gateways Do Not Replace Security

An RSocket gateway opens an entry point or calls an external system. It does not automatically grant authorization across all routes.

Principles:

- Authenticate peers or requesters using TLS/mTLS, RSocket authentication, or an appropriate mechanism.
- Authorize routes by identity and business rules.
- Validate metadata before admitting it into the flow.
- Never trust a correlation ID, tenant ID, or user ID just because it sits in a message header.
- Never write tokens or sensitive data to logs.
- Limit payload sizes, concurrency, and processing duration.
- Validate dynamic routes before calling target services.

For outbound gateways, target endpoints and routes are also trust boundaries. Never allow untrusted messages to pick host/port or RSocket connectors dynamically.

## Testing Inbound and Outbound Gateways

Testing should cover both transport and message flows.

**Inbound gateway:**

1. Start the server connector.
2. Connect an RSocket client.
3. Send a request to the registered path.
4. Verify the message enters the expected request channel.
5. Verify transformers/service activators process the payload.
6. Verify the reply returns to the client.
7. Test nonexistent routes, handler errors, timeouts, and wrong payload MIME types.

**Outbound gateway:**

1. Start a mock RSocket peer or test server.
2. Send a message onto the request channel.
3. Verify the gateway invokes the right route.
4. Verify payload and metadata are encoded properly.
5. Verify the response arrives on the reply channel.
6. Test connection errors, route errors, timeouts, and response decoding errors.
7. Verify demand and cancellation behavior for streams/channels.

Do not unit-test service methods alone. Integration tests through connectors and the RSocket transport are what actually verify routing, codecs, metadata, and request/reply correlation.

## Choosing the Right Gateway

| Question | Choice |
|---|---|
| An RSocket client calls into the application and expects a result? | RSocket inbound gateway |
| The application needs to call an RSocket service and get a result? | RSocket outbound gateway |
| Only receiving one-way RSocket events with no reply? | RSocket inbound gateway with `fireAndForget` |
| Only sending one-way RSocket notifications? | RSocket outbound gateway with `fireAndForget` |
| Need multiple responses from one request? | Gateway with request-stream |
| Need two payload streams interacting together? | Gateway with request-channel |
| Need to invoke an internal flow from a Java interface? | Spring Integration messaging gateway, not an RSocket gateway |

Do not confuse a **messaging gateway** with an **RSocket inbound/outbound gateway**. A messaging gateway is usually a Java interface enabling application code to call an internal message flow. An RSocket gateway is an endpoint integrating the RSocket protocol with a message flow.

## Implementation Checklist

Before deploying a gateway into an application, answer:

1. Does the request originate from an external system or from an internal flow?
2. Is a business reply needed, or only a one-way send?
3. Are inbound paths or outbound routes agreed upon by both peers?
4. Are server/client connectors configured with proper lifecycle management?
5. Do request/reply channels have matching names and payload types?
6. Does the interaction model match the cardinality of the Publisher and response?
7. Are codecs, MIME types, and metadata extractors compatible?
8. Are policies in place for timeouts, error channels, and cancellation?
9. Does the gateway cap concurrency and payload sizes?
10. Are authentication and authorization enforced on the corresponding routes?
11. Do integration tests verify transport, routes, codecs, and replies?
12. If a response times out after the remote side commits, does the system support idempotency or status queries?

An inbound gateway brings RSocket requests into a message flow and sends replies back to the peer. An outbound gateway takes internal messages, calls remote RSocket routes, and feeds responses back into the flow. By cleanly distinguishing communication direction, picking the right interaction model, and managing channels, codecs, timeouts, and security, Spring Integration connects RSocket systems while preserving clean message-processing structure.

## References

- [Spring Integration Reference: Integration Endpoints](https://docs.spring.io/spring-integration/reference/endpoint-summary.html)
- [Spring Integration Reference: RSocket Support](https://docs.spring.io/spring-integration/reference/rsocket.html)
- [Spring Integration API: RSockets Java DSL](https://docs.spring.io/spring-integration/api/org/springframework/integration/rsocket/dsl/RSockets.html)
- [Spring Integration API: RSocketInboundGateway](https://docs.spring.io/spring-integration/api/org/springframework/integration/rsocket/inbound/RSocketInboundGateway.html)
- [Spring Integration API: RSocketOutboundGateway](https://docs.spring.io/spring-integration/api/org/springframework/integration/rsocket/outbound/RSocketOutboundGateway.html)