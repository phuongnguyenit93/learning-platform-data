# Providing a Connection-Initiator Responder to Receive Reverse Requests

RSocket is a bidirectional protocol. The client is usually the party that actively opens the connection and sends requests to the server, but once the RSocket session is established, the server can also send requests back to the client over the same connection. To receive those requests, the client must provide a responder during connection creation.

With RSocket Java, the key configuration point is the acceptor method on RSocketConnector. The acceptor returns an RSocket or AbstractRSocket object to handle peer-initiated interactions. On the server side, SocketAcceptor also receives an RSocket representing the ability to send requests to the client. These two components form the bidirectional requester/responder pair of the same session.

## 1. Understanding Both Sides' Roles Correctly

The terms client and server describe how the connection is established and where the service normally listens. They do not restrict request initiation direction once the RSocket connection is ready.

- The client opens TCP or WebSocket to the server, sends SETUP, and typically uses the RSocket returned by the connector to invoke server-side routes.
- Simultaneously, the client provides a responder via RSocketConnector.acceptor(...). This responder receives requests proactively sent by the server to the client.
- The server provides a responder via SocketAcceptor to receive requests from the client.
- Inside the server-side SocketAcceptor, the sendingSocket parameter allows the server to send reverse requests back to the client.

~~~mermaid
flowchart LR
    subgraph Client
        CR[Requester to server]
        CP[Client responder]
    end
    subgraph Server
        SR[Server responder]
        SP[Requester to client]
    end
    CR -->|Client-initiated request| SR
    SR -->|Response| CR
    SP -->|Server-initiated reverse request| CP
    CP -->|Response| SP
~~~

Consequently, an RSocket connection has two independent request directions. Each direction has its own stream IDs and interaction lifecycle. The client does not need to open a second TCP connection just to receive requests from the server.

## 2. RSocketConnector.acceptor(...) on the Client Side

RSocketConnector is the component that creates client-side RSocket connections in RSocket Java. The connect(...) method opens the transport and establishes the session. The acceptor(...) method registers a local responder that the peer can call once the session is ready.

Example of a client providing a responder that handles a request-response from the server:

~~~java
import io.rsocket.AbstractRSocket;
import io.rsocket.Payload;
import io.rsocket.RSocket;
import io.rsocket.RSocketConnector;
import io.rsocket.util.DefaultPayload;
import io.rsocket.transport.netty.client.TcpClientTransport;
import reactor.core.publisher.Mono;

RSocket clientRequester = RSocketConnector.create()
    .acceptor((setup, sendingSocket) ->
        Mono.just(new AbstractRSocket() {
            @Override
            public Mono<Payload> requestResponse(Payload request) {
                String command = request.getDataUtf8();

                if ("client.status".equals(command)) {
                    return Mono.just(DefaultPayload.create(
                        "CLIENT_READY"
                    ));
                }

                return Mono.error(new IllegalArgumentException(
                    "Unsupported command: " + command
                ));
            }
        })
    )
    .connect(TcpClientTransport.create("localhost", 7000))
    .block();
~~~

The code serves two distinct roles:

- The return value from connect(...) is the RSocket requester that the client uses to send requests to the server.
- The AbstractRSocket returned from acceptor(...) is the client's responder, handling reverse requests sent by the server.

The setup parameter provides session information sent by the server during SETUP. The sendingSocket parameter inside the client-side callback is the requester for the client to send requests to the server while setting up the responder. If the example does not need to initiate requests immediately upon connecting, this parameter can go unused.

The acceptor is invoked during connection establishment to supply the responder for that session. The server should only send reverse requests after setup completes and the session is ready; the client side can wait for the connect(...) publisher to emit the RSocket before using the returned requester.

Do not confuse acceptor(...) with the server-side SocketAcceptor. Both provide responders, but they are configured on opposite sides of the connection.

## 3. Server Sending Reverse Requests Back to the Client

On the server side, SocketAcceptor receives two arguments: the SETUP information and an RSocket that can be used to send requests to the peer. The server returns an AbstractRSocket to handle client-initiated requests, while optionally saving the client-facing requester for calling back when needed.

~~~java
import io.rsocket.AbstractRSocket;
import io.rsocket.Payload;
import io.rsocket.RSocket;
import io.rsocket.core.RSocketServer;
import io.rsocket.transport.netty.server.TcpServerTransport;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Mono;

RSocketServer.create((setup, sendingSocket) -> {
    // Register this connection's dedicated requester so services can call the client.
    clientPeerRegistry.register(sendingSocket);

    return Mono.just(new AbstractRSocket() {
        @Override
        public Mono<Payload> requestResponse(Payload request) {
            String query = request.getDataUtf8();
            return Mono.just(DefaultPayload.create(
                "SERVER_HANDLED:" + query
            ));
        }
    });
})
.bind(TcpServerTransport.create("0.0.0.0", 7000))
.block();
~~~

clientPeerRegistry is an application-defined connection management component. Each connection needs its own requester; do not reuse one client's RSocket to send requests to another client. When a session closes, remove the corresponding requester from the registry to avoid holding references to expired connections.

When a business event needs to query the client, the service retrieves the requester for the right connection and calls requestResponse(...):

~~~java
import io.rsocket.Payload;
import io.rsocket.RSocket;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Mono;

Mono<String> askClientForStatus(RSocket clientRequester) {
    return clientRequester
        .requestResponse(DefaultPayload.create("client.status"))
        .map(Payload::getDataUtf8);
}
~~~

This request goes to the requestResponse(...) method in the AbstractRSocket registered by the client earlier. The response returns to the server as a Payload and is converted to a String inside the reactive pipeline.

In real applications, avoid calling subscribe() arbitrarily inside a handler just to trigger a reverse request. Return the publisher to the caller or chain it into the active pipeline so errors, timeouts, and interaction lifecycles are managed centrally.

## 4. Distinguishing the Two Types of RSocket in Callbacks

Parameters with similar names can easily cause directional confusion. Identify them by where the callback runs:

| Callback location | Passed-in RSocket | What is it used for? |
|---|---|---|
| Client: RSocketConnector.acceptor(...) | sendingSocket | Client sends requests to the server |
| Server: RSocketServer.create(SocketAcceptor) | sendingSocket | Server sends requests to the client |
| Client: RSocketConnector.acceptor(...) return value | AbstractRSocket | Client receives requests from the server |
| Server: SocketAcceptor return value | AbstractRSocket | Server receives requests from the client |
| Client connect(...) result | RSocket | Client sends requests to the server after connecting successfully |

The name sendingSocket indicates the sending direction from the side running the callback to the peer. The RSocket object returned from the acceptor is the responder for the opposite direction. This perspective makes it easy to identify direction when reading APIs and avoid calling methods on an object with the wrong role.

## 5. Receiving Multiple Interaction Types from the Server

AbstractRSocket allows overriding methods corresponding to the RSocket interaction models. If the server sends request-response, the client implements requestResponse(...). If the server sends request-stream, the client implements requestStream(...). Similarly, fire-and-forget and request-channel have their own handler methods.

Example of a client returning a data stream when requested by the server:

~~~java
import io.rsocket.AbstractRSocket;
import io.rsocket.Payload;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

AbstractRSocket clientResponder = new AbstractRSocket() {
    @Override
    public Mono<Payload> requestResponse(Payload request) {
        return Mono.just(DefaultPayload.create(
            "ACK:" + request.getDataUtf8()
        ));
    }

    @Override
    public Flux<Payload> requestStream(Payload request) {
        String topic = request.getDataUtf8();
        return Flux.just(
            DefaultPayload.create(topic + ":event-1"),
            DefaultPayload.create(topic + ":event-2"),
            DefaultPayload.create(topic + ":event-3")
        );
    }
};
~~~

The example shows a responder handling multiple interaction types. In real applications, stream data usually comes from a reactive service or event source rather than a fixed Flux.just. Ensure the publisher respects cancellation and backpressure; when the server cancels the stream, data production on the client should stop whenever possible.

There is no need to override every method if the client only supports a subset of reverse commands. Expose only the interactions required by the application contract and return clear errors for unsupported request types.

## 6. Encapsulating the Responder in a Dedicated Class

To avoid putting all business logic inside the connect callback, create a dedicated responder class. This class can depend on services, validators, and necessary components.

~~~java
import io.rsocket.AbstractRSocket;
import io.rsocket.Payload;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Mono;

public final class ClientCommandResponder extends AbstractRSocket {

    private final ClientCommandService commandService;

    public ClientCommandResponder(ClientCommandService commandService) {
        this.commandService = commandService;
    }

    @Override
    public Mono<Payload> requestResponse(Payload request) {
        String command = request.getDataUtf8();

        if (!"client.status".equals(command)) {
            return Mono.error(new IllegalArgumentException(
                "Unsupported client command"
            ));
        }

        return commandService.currentStatus()
            .map(DefaultPayload::create);
    }
}
~~~

Then register the responder class when creating the connector:

~~~java
RSocket clientRequester = RSocketConnector.create()
    .acceptor((setup, sendingSocket) ->
        Mono.just(new ClientCommandResponder(commandService))
    )
    .connect(TcpClientTransport.create("localhost", 7000))
    .block();
~~~

Separating the responder into its own class allows independent testing, restricts permitted commands, and makes logic easy to change without affecting transport configuration.

## 7. Combining the Responder with Spring

RSocketRequester is Spring's convenient API for clients to send outbound requests. It does not automatically turn every client into an endpoint capable of receiving reverse requests. When the server needs to call back to the client using the Spring Messaging model, the client must also provide a SocketAcceptor capable of dispatching requests to handler methods.

Spring RSocket provides RSocketMessageHandler to map `@MessageMapping` methods into a responder. On the client side, RSocketMessageHandler can supply a SocketAcceptor via the responder() API to integrate into RSocketConnector.acceptor(...), along with RSocketStrategies matching the codecs and metadata agreed upon by both sides. How the handler is initialized and beans are registered depends on the Spring version in use; check your project version's API before implementing.

Architecturally, the two directions can be organized as follows:

- The client uses RSocketRequester or a plain RSocket requester to call server-side routes.
- Client-side RSocketMessageHandler maps reverse requests to client controllers/handlers.
- RSocketConnector receives the SocketAcceptor created from that responder.
- The server holds each client's requester within session scope and calls reverse routes when needed.

If the application only needs a few simple commands, AbstractRSocket may involve fewer moving parts. If you want annotations, message conversion, and Spring's dispatch mechanisms, integrating RSocketMessageHandler unifies the programming model with the server side.

## 8. Managing Responder and Connection Lifecycles

A responder is registered for a specific connection. When a client opens multiple connections, each connection can have its own responder and context. When the connection closes, the peer-side requester is no longer usable either.

A server-side registry typically needs to manage:

- The authenticated client identity, not merely relying on self-declared client values.
- The RSocket requester bound to that connection.
- Connection creation timestamp and current state.
- A mechanism to remove entries when the connection closes or client access is revoked.
- Limits on concurrent reverse requests and per-request timeouts.

Do not keep requesters in a static map indefinitely. Without removing entries on session close, the registry holds references to stale objects and can cause memory leaks. When a client reconnects with a new session, the server must register the new requester and replace or evict the old entry according to application policy.

Reverse requests also need timeouts. If a client disconnects or its responder fails to emit a response, the server should not wait forever. Apply timeouts, log errors, and decide whether to resend based on the nature of the command.

## 9. Securing Reverse Requests

The ability for the server to proactively call the client is very useful, yet it opens a new permission surface. The client must authenticate the peer and verify each allowed command type. Responders must never arbitrarily execute method names or commands sent by the server.

Several principles should be applied:

- Connect only to trusted servers and verify TLS certificates when using TLS.
- Authenticate the session and bind client identity to the connection.
- Allowlist the commands/routes the client accepts.
- Check server authorization for each command, especially if the command has side effects on the client.
- Validate payloads and limit sizes and processing time.
- Do not log tokens, secrets, or full sensitive payloads.

If the server sends commands to update configuration or delete local data, the responder must check policy and permitted scope. An authenticated connection does not mean every action is authorized.

## 10. Error Handling and Testing

Errors in a client responder normally terminate the corresponding stream with an error. That does not necessarily close the entire connection. The calling server receives the error on that request's publisher and can handle it based on route, error type, and retry policy.

Example adding timeout and logging for a reverse request:

~~~java
import java.time.Duration;
import io.rsocket.Payload;
import io.rsocket.RSocket;
import io.rsocket.util.DefaultPayload;
import reactor.core.publisher.Mono;

Mono<String> requestClientStatus(RSocket clientRequester) {
    return clientRequester
        .requestResponse(DefaultPayload.create("client.status"))
        .timeout(Duration.ofSeconds(3))
        .map(Payload::getDataUtf8)
        .doOnError(error ->
            log.warn("Reverse request to client failed", error)
        );
}
~~~

Test at least the following cases:

1. Client connects to server and can still invoke request-response in the client-to-server direction.
2. Server sends request-response to client; the client-side responder returns the expected response.
3. Server sends request-stream to client; the client emits items according to demand and stops when cancelled.
4. Client returns an error for a reverse request; the server receives the error on the right publisher and the connection can continue.
5. Client closes the connection; the server-side registry removes the corresponding requester.
6. Server sends a command not on the allowlist; the client rejects it and logs a security event.
7. Multiple clients connect concurrently; the server sends requests to the right responder for each client.

A unit test can call the responder directly without opening a socket:

~~~java
import io.rsocket.Payload;
import io.rsocket.util.DefaultPayload;
import reactor.test.StepVerifier;

StepVerifier.create(
        clientResponder.requestResponse(
            DefaultPayload.create("client.status")
        )
    )
    .expectNextMatches(payload ->
        "CLIENT_READY".equals(payload.getDataUtf8())
    )
    .verifyComplete();
~~~

Unit tests verify responder logic. Integration tests are still necessary to verify that the connector registered the responder and the server actually sends requests over the transport to the right client.

## 11. Common Configuration Mistakes

| Symptom | Possible cause | How to check |
|---|---|---|
| Client can call server, but server cannot call back | Client has not configured acceptor | Check RSocketConnector.acceptor(...) before connect(...) |
| Reverse request to client returns unsupported error | Responder has not overridden the invoked interaction type | Verify requestResponse, requestStream, fireAndForget, or requestChannel |
| Server calls the wrong client | Shared requester or incorrect registry key | Store requester per authenticated session |
| Reverse request hangs | Responder fails to emit a terminal signal or lacks timeout | Check publisher, cancellation, and timeout |
| Client reconnects but server still uses old socket | Registry is not updated with lifecycle | Replace entry when new session is established and remove old entry |
| Payload decoding fails | Codecs or MIME types mismatch between both sides | Configure compatible RSocketStrategies/codecs |

## 12. Conclusion

In RSocket, the connection initiator is not strictly a requester. The client can provide a responder right when creating the connector via RSocketConnector.acceptor(...), enabling it to receive server-initiated requests on the same session. On the server side, SocketAcceptor returns the responder handling client requests and provides sendingSocket so the server can send reverse requests back.

Manage requesters per connection, restrict the commands a responder accepts, handle timeouts, and clean up when sessions close. When integrating with Spring, RSocketMessageHandler can map reverse requests to handlers following the Spring Messaging model. Proper bidirectional configuration lets applications leverage two-way realtime communication without opening a separate connection for each direction.
