# Distinguishing Connection Initiator from Requester and Responder

In RSocket, a single connection can be used for multiple concurrent interactions, and data can flow in both directions. Therefore, it is necessary to distinguish three roles that are often conflated as "client" and "server":

- **Connection initiator** establishes the connection at the transport layer, such as TCP or WebSocket.
- **Requester** initiates a specific RSocket interaction.
- **Responder** receives that interaction and produces the corresponding response.

These three roles describe different responsibilities. The connection initiator is usually determined only when setting up the transport; requester and responder are determined separately for each stream. Once the RSocket connection is ready, either end can initiate requests. One endpoint can simultaneously act as responder for one stream and requester for another stream.

## 1. Connection Initiator: Role at the Transport Layer

The connection initiator is the endpoint that actively creates the initial network connection.

- With **TCP**, the client-side application usually initiates a connection to the address and port where the server is listening. The server side accepts incoming sockets.
- With **WebSocket**, the client side usually starts the HTTP handshake and requests upgrading the connection to WebSocket. The server side accepts the handshake.
- Once the transport is established, RSocket performs protocol initialization. In a new RSocket connection, the initiating side sends a `SETUP` frame to negotiate parameters such as protocol version, keepalive intervals, and metadata/data MIME types.

At this stage, "initiator" and "acceptor" refer to the connection-creation process. They do not dictate which endpoint will send all future application requests. Once `SETUP` is accepted and the connection is ready, both ends can exchange RSocket streams in either direction.

## 2. Requester: Role of an Interaction

**Requester** is the endpoint that initiates an RSocket interaction by sending a request on a stream. The request may be to fetch a single result, send an event, receive a data stream, or open a bidirectional exchange channel.

The requester is typically responsible for:

1. Choosing the interaction model suited to the need.
2. Sending the initial payload and required metadata, such as route or context information.
3. Receiving the result, elements of the response stream, or errors from the responder.
4. Managing demand-driven data consumption (*demand*) when the interaction is stream-based.

Requester is not synonymous with TCP client or WebSocket initiator. If the server needs to ask the client for status or send a notification expecting a response, the server can become the requester over the already established connection.

## 3. Responder: The Counterpart Role

**Responder** is the endpoint that receives the initial request of a stream and handles that interaction. Depending on the request type, the responder can return a single payload, return no response payload, emit multiple payloads, or participate in bidirectional data exchange.

The responder typically performs the following tasks:

- Routing the request to the appropriate handler, such as a handler mapped by route in Spring Boot.
- Validating metadata, input data, and permission to perform the operation.
- Producing the response result or response data stream.
- Completing the stream or signaling an error when the request cannot be handled.

The responder does not have to be the TCP connection server. A client can act as the responder when receiving a request initiated by the server on the same connection. With `request-channel`, the responder can also continuously emit data back to the requester while receiving data from the requester.

## 4. Comparing the Three Roles

| Aspect | Connection Initiator | Requester | Responder |
|---|---|---|---|
| Scope | One transport/RSocket connection | One interaction or stream | One interaction or stream |
| When determined | During connection establishment | When an endpoint initiates a request | When the other endpoint receives and processes the request |
| Primary responsibility | Open TCP/WebSocket and initialize RSocket | Send requests, consume results | Handle requests, emit results |
| Can roles swap? | Does not change within the same connection establishment | Can be responder on another stream | Can be requester on another stream |
| Must it be client/server? | Usually aligns with client at the transport layer | No | No |

A helpful way to remember this is: **the initiator opens the transport channel; the requester opens an interaction; the responder handles that interaction**. The word "initiator" in these two contexts should not be understood as the same role.

## 5. Example: One Connection, Two Request Directions

Suppose endpoint A opens a TCP connection to endpoint B. A sends `SETUP`, B accepts, and the RSocket connection becomes ready. Then:

1. A sends a `REQUEST_RESPONSE` request to B. On this stream, A is the requester and B is the responder.
2. B proactively sends a `REQUEST_STREAM` request to A over the same connection. On this new stream, B is the requester and A is the responder.

The connection-initiator role still belongs to A, but the requester/responder roles reversed on the second interaction.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: Open TCP or WebSocket connection
    A->>B: RSocket SETUP
    Note over A,B: RSocket connection ready, bidirectional
    A->>B: REQUEST_RESPONSE (stream 1)
    B-->>A: PAYLOAD or ERROR
    B->>A: REQUEST_STREAM (stream 2)
    A-->>B: PAYLOAD ... (0 to many elements)
```

The diagram shows that the transport connection is not re-created when B initiates the second stream. RSocket can multiplex multiple streams on one connection, so both ends can handle multiple independent interactions concurrently.

## 6. Viewing Requester and Responder Through the Four Interaction Models

| Interaction Model | Requester Sends | Responder Performs | Outcome on Requester Side |
|---|---|---|---|
| `request-response` | One request | Processes and returns at most one response payload | One result or error |
| `fire-and-forget` | One request payload | Receives and processes on a best-effort handler basis | No standard response payload |
| `request-stream` | One initial request | Emits a stream of zero, one, or many payloads | Consumes elements of the stream |
| `request-channel` | A stream of payloads | Receives input stream and can emit output stream concurrently | Sends data and receives data within the same interaction |

In `request-channel`, the names requester and responder are still determined by which side initiated the interaction and which side received the initial request. The fact that both sides send payloads while running does not change that naming. This is an important point when designing chat, status updates, or bidirectional event streams.

## 7. Example with Spring Boot

Suppose application B runs an RSocket server over TCP. The server configuration can declare the port as follows:

```yaml
spring:
  rsocket:
    server:
      port: 7000
      transport: tcp
```

The handler on B receives the `greeting` route:

```java
@Controller
public class GreetingController {

    @MessageMapping("greeting")
    public Mono<GreetingReply> greet(GreetingRequest request) {
        return Mono.just(
            new GreetingReply("Hello " + request.name())
        );
    }
}

public record GreetingRequest(String name) {}

public record GreetingReply(String message) {}
```

Side A creates the connection and sends the request:

```java
Mono<GreetingReply> reply = RSocketRequester.builder()
    .connectTcp("localhost", 7000)
    .flatMap(requester -> requester
        .route("greeting")
        .data(new GreetingRequest("Lan"))
        .retrieveMono(GreetingReply.class));
```

In this example:

- A is the **connection initiator** because A calls `connectTcp` to B.
- A is the **requester** of the `greeting` interaction because A sends the request to that route.
- B is the **connection acceptor** at the transport layer and the **responder** of the `greeting` interaction because the handler on B processes the request.

If B needs to call a route on A after the connection is established, B can use an `RSocketRequester` bound to peer A (for example, the requester provided in a `@ConnectMapping` handler flow) to initiate a new interaction. In that case, B is the requester and A needs a corresponding handler to act as responder. This reuses the existing RSocket connection; it should not be understood as B having to open a new TCP connection to A.

With `request-channel`, the responder-side handler can accept an incoming `Flux` and return a response `Flux`:

```java
@MessageMapping("chat")
public Flux<ChatEvent> chat(Flux<ChatEvent> incoming) {
    return incoming.map(this::process);
}
```

The requester sends events via the input stream while simultaneously consuming the response stream. Even though data flows in both directions, the endpoint that initiated `chat` remains the requester of that interaction.

## 8. Common Misconceptions

**"The client is always the requester, and the server is always the responder."** Incorrect. The terms client/server usually describe transport configuration or application deployment roles. Once an RSocket connection is established, either peer can initiate requests.

**"The connection initiator sends all requests."** Incorrect. The connection initiator only initiates the transport and the initial RSocket session. The other endpoint can proactively create new streams over that connection.

**"One connection corresponds to one request."** Incorrect. One RSocket connection can carry many independent streams, which can run concurrently and be initiated from either end.

**"The responder only sends a response once."** Only true for `request-response`. With `request-stream`, the responder emits multiple elements; with `request-channel`, both ends can send payloads throughout the lifetime of the stream.

**"Once connected, any peer is allowed to call any route."** Incorrect. The protocol's bidirectional capability does not replace authentication and authorization. Applications must still verify identity, metadata, and access permissions for each appropriate operation.

## 9. How to Identify Roles When Designing and Debugging

When reading logs or designing an RSocket flow, answer three questions in order:

1. **Who opened the transport?** Check which side called TCP/WebSocket connect and which side was listening/accepting. This is connection-level information.
2. **Who sent the first request of the stream in question?** The endpoint that sent the request frame is the requester of that stream.
3. **Which handler received the request and emitted the result?** The endpoint processing the stream is the responder of that interaction.

When logging, include the connection identifier, stream or route, along with the sending endpoint and receiving endpoint. This logging approach helps separate connection-setup errors from errors handling a specific request. When an endpoint sends a request in the reverse direction, record it as a new interaction with new roles—do not interpret it as a new connection.

Finally, separate communication roles from security permissions: the requester is the side requesting an operation, but that side's identity and permissions must be verified independently. This mindset helps design RSocket true to its bidirectional nature while making logs, error handling, and access control easier to understand.
