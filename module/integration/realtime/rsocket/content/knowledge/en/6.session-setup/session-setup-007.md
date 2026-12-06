# Rejecting SETUP, Checking Connection Permissions, and Releasing Resources

Before a client can send request-response, request-stream, or request-channel interactions, both sides must complete the RSocket connection setup phase. During this phase, the server needs to inspect initialization information, authenticate identity, and decide whether to accept the connection. If setup is invalid or the client lacks permission to connect, the server can reject `SETUP` and terminate the connection right from the start.

In Java and Spring Boot applications, the decision to accept a connection should be tied to resource lifecycles. A rejected connection must not leave behind subscriptions, timers, database sessions, or background tasks. An accepted connection must also release its resources when the peer closes the connection, when an error occurs, or when the application actively stops the session.

## 1. The SETUP Phase and the Connection Acceptance Decision

`SETUP` is a connection-level frame sent by the initiator when starting an RSocket session. The frame has stream ID equal to `0` and contains connection parameters such as protocol version, keepalive, lifetime, data MIME type, metadata MIME type, and optionally a setup payload.

The server processes this phase before receiving application interactions on regular streams. This is the right moment to:

- Check whether the protocol version and setup parameters are supported.
- Check whether data MIME type and metadata MIME type match the connection contract.
- Read authentication credentials from the setup payload or metadata according to the agreed convention.
- Authenticate identity and check the policy permitting opening a connection.
- Create session context and handlers only after required checks succeed.

```mermaid
flowchart TD
    A[Receive SETUP] --> B{Structure and parameters valid?}
    B -- No --> X[Return setup error and close connection]
    B -- Yes --> C[Read authentication credentials]
    C --> D{Identity valid?}
    D -- No --> X
    D -- Yes --> E{Allowed to open connection?}
    E -- No --> X
    E -- Yes --> F[Create session context and handler]
    F --> G[Accept connection]
```

Not every connection error is a `SETUP` rejection. DNS, TCP handshake, or TLS handshake can fail before RSocket receives a `SETUP` frame. In those cases, the client only observes a connection error or TLS error at the transport layer. Rejecting `SETUP` is an RSocket protocol-layer decision made after the transport connection has been created.

## 2. SETUP Rejection Cases

RSocket uses an `ERROR` frame with stream ID equal to `0` to report connection-level errors. If the responder rejects setup, the connection is not transitioned to a ready state for application interactions. Some common setup error codes:

| Error Code | When Used |
| --- | --- |
| `INVALID_SETUP` | Setup frame or required fields are invalid, malformed, or violate protocol constraints. |
| `UNSUPPORTED_SETUP` | The receiver does not support the requested protocol version, MIME type, or feature. |
| `REJECTED_SETUP` | The receiver actively rejects setup by policy, e.g., identity is not allowed to open a connection. |
| `REJECTED_RESUME` | A resume request is not accepted; this is a session-recovery case, not a regular setup rejection. |

Classifying errors accurately helps the client know how to react. Configuration or version errors typically require adjusting client configuration. Authentication or access errors require refreshing credentials or requesting permissions. Transient network errors can be retried according to a bounded retry policy.

Do not use `REJECTED_SETUP` for every error. If a frame is malformed, use invalid setup; if a version or feature is unsupported, use the corresponding unsupported error. Consistent classification makes logs, metrics, and retry behavior meaningful.

### Error Content Returned to the Client

The server should return enough information for the client to classify the error without exposing internal details. For example, the client might receive a generic message like `Connection setup rejected`. Do not put into error data details such as the received token, where the token signature failed, whether an account name exists, internal policies, or authentication-system internals.

More detailed information can be recorded in server-side security logs with correlation ID, timestamp, error type, and verified identity if available. Avoid logging secrets or entire setup payloads.

## 3. Authenticating Identity at Setup Time

Authentication answers the question of who the connecting client is. Credentials can come from a TLS client certificate, a token in metadata, or an authentication mechanism agreed upon by both sides.

Common implementation approaches:

- **TLS/mTLS:** TLS protects data in transit; with mutual TLS, the server can verify the client certificate and bind the connection to the corresponding identity.
- **Bearer token:** the client sends a token in setup metadata or setup payload. The server verifies signature, issuer, audience, expiration, and required claims.
- **System-specific credentials:** the application can use API keys or custom credentials, but must store and compare them safely with rotation and revocation mechanisms.

The metadata MIME type only describes byte formatting. It does not validate tokens or make metadata trustworthy. The server must verify credentials using an authoritative authentication component.

Do not treat fields like `userId`, `tenantId`, or `role` self-sent by the client as proof of identity. Those values can be forged. The server should derive identity and permissions from verified credentials or a trusted data source, and only use client-sent metadata as reference data if policy permits.

## 4. Checking Permission to Open a Connection

Authorization answers whether an authenticated identity is allowed to perform an action. At the setup step, the server can check permission to open an RSocket session or permission to use a connection-level feature group.

For example, a realtime application might have these policies:

| Identity or Client Type | Connection Policy |
| --- | --- |
| Registered device | Allowed to open a connection to send its own telemetry. |
| Internal dashboard | Allowed to open a connection to subscribe to authorized monitoring streams. |
| Client with expired credentials | Rejected before creating a session. |
| Revoked or locked client | Rejected even if token has not expired when revocation status is checked. |

Permission to open a connection does not replace per-request permission checks. A single connection can send multiple routes and multiple operation types. For example, a dashboard may have permission to read device data but not to send control commands. The server still needs to enforce permissions in handlers or the service layer for each action.

For long-lived connections, permissions can change after setup has been accepted. Applications need to specify how to handle token expiration, revoked user permissions, or disabled tenants: re-check per request, close the connection, or require the client to establish a new session. Do not assume permissions checked once stay valid forever.

## 5. Decoupling Authentication Logic from the RSocket Adapter

Place authentication and connection-permission rules in an independently testable service. The RSocket adapter reads the setup payload/metadata, translates them into an authentication request, and maps the result to an accept or reject decision.

The example below illustrates the business logic portion; `SetupRequest`, `Principal`, `Authenticator`, and `ConnectionAuthorizer` are application types:

```java
Mono<Principal> authenticateAndAuthorize(SetupRequest request) {
    return authenticator.authenticate(request.credentials())
        .flatMap(principal ->
            connectionAuthorizer.canOpenConnection(principal)
                .flatMap(allowed -> {
                    if (allowed) {
                        return Mono.just(principal);
                    }
                    return Mono.error(
                        new ConnectionNotAllowedException("Connection rejected")
                    );
                })
        );
}
```

The RSocket socket acceptor invokes this service while processing `ConnectionSetupPayload`. Only if the service returns a valid, authorized identity does the acceptor create the `RSocket` handler for the session. If authentication or authorization fails, the adapter translates the result into a protocol-level setup rejection error, typically `REJECTED_SETUP` for policy rejections.

Do not create handlers or long-lived subscriptions before finishing validation. This reduces the risk of an unauthorized client consuming application resources.

## 6. Performing Safe and Bounded Checks

Setup is a network entry point that can be called by untrusted clients. Beyond authentication and authorization, the server needs to bound processing costs before accepting a connection.

Checks to consider:

- **Timeouts:** bound the time spent reading credentials, calling the authentication service, and checking permissions. A hung authentication service must not hold connection resources indefinitely.
- **Payload size:** bound data and metadata sizes in setup to avoid excessive memory allocation or parser abuse.
- **Connection limits:** cap total connections and connections per IP, identity, or tenant according to system capacity.
- **Rate limits:** throttle failed setup rate from a source to mitigate brute force or DoS risk.
- **MIME type validation:** accept only supported formats; do not attempt to decode arbitrary data.
- **TLS:** require TLS when credentials or data traverse untrusted networks; use mTLS if transport-level client verification is needed.
- **Observability:** record metrics for succeeded, rejected, timed-out, and auth-failed setups without logging secrets.

If authentication requires calling an external system, set timeouts and concurrency limits on those calls. Do not allow a surge of concurrent setups to generate unbounded authentication queries.

## 7. Releasing Resources When SETUP Is Rejected

If setup is rejected, the server must not leave behind resources allocated for an unaccepted session. The best practice is to defer allocating long-lived resources until after authentication and authorization succeed.

Before acceptance, you may only need to read the payload, check MIME types, verify tokens, and query policies. Avoid creating resources such as:

- Subscriptions to brokers or device data streams.
- Timers, scheduler tasks, or polling jobs.
- Long-lived database sessions or transactions.
- Large buffers, dedicated queues, or per-connection caches.
- Registering listeners in a global registry.

If authentication opened a temporary resource, such as an identity-service client call or lease acquisition, that resource must be closed when authentication fails, times out, or is canceled. Asynchronous operations should have cleanup branches for both errors and cancellation.

A safe sequence is:

1. Read and validate setup payload/metadata within size limits.
2. Authenticate credentials and obtain a verified principal.
3. Check the connection-opening policy.
4. If rejected, emit the appropriate setup error and terminate processing; release any temporary resources created.
5. If accepted, create the session context and resources needed for the connection.
6. Bind cleanup to the connection lifecycle to release resources when the connection closes or errors.

## 8. Releasing Resources When a Connection Has Been Accepted

After acceptance, a connection can live for a long time. The server may have registered source streams, listeners, timers, and per-principal resources. These resources must be closed when the connection ends.

Termination events to handle include:

- Client actively closes or disposes of the connection.
- Peer closes the connection or the transport drops.
- Keepalive/lifetime detects the peer is no longer active.
- Transport-level connection error or fatal protocol error.
- Server actively closes the session due to permission revocation, maintenance, or resource limits.
- Application shuts down and needs to close active connections.

A session context can manage a list of allocated resources:

```java
final class ConnectionResources implements AutoCloseable {
    private final List<AutoCloseable> resources = new ArrayList<>();

    void register(AutoCloseable resource) {
        resources.add(resource);
    }

    @Override
    public void close() {
        for (int i = resources.size() - 1; i >= 0; i--) {
            try {
                resources.get(i).close();
            } catch (Exception error) {
                // Log cleanup error; continue closing remaining resources.
            }
        }
        resources.clear();
    }
}
```

This is a simple example showing a centralized place to manage cleanup. In reactive applications, asynchronous resources should have close methods returning `Mono<Void>` and be coordinated in proper order. Closing multiple resources should be idempotent so that a connection terminating via multiple signals does not cause errors or double-release.

With RSocket Java, cleanup logic can be attached to the socket's close signal such as `RSocket.onClose()`. When this signal completes, the session context closes registered subscriptions, listeners, and resources. If using Spring, cleanup can be bound to the connection/session lifecycle managed by the adapter; hook details depend on the Spring version and how RSocket handlers are created.

Do not use `doFinally` on the acceptor `Mono` as though it were the connection-end event. The acceptor `Mono` usually completes right after returning the handler; at that point the connection may have just been accepted. Session resource cleanup must be tied to the actual socket or session lifecycle.

## 9. Cancellation, Errors, and Cleanup in Reactor

Reactor distinguishes completion, error, and cancellation signals. Cleanup must be designed for all three cases:

| Outcome | Meaning | Action |
| --- | --- | --- |
| Complete | Flow ended normally. | Close resources tied to the flow or session if no longer needed. |
| Error | Flow ended due to error. | Log cleanly, close resources, and propagate an appropriate error. |
| Cancel | Subscriber no longer wants data. | Cancel upstream, stop tasks, and release subscription-specific resources. |

For a resource living only within a single pipeline, operators such as `using` or `usingWhen` can manage acquisition and cleanup on complete, error, or cancel. For resources living for the entire connection, place the lifecycle outside a single request pipeline and tie it to the socket close event.

For example, when a client cancels a device-monitoring stream, the server should cancel the telemetry-source subscription dedicated to that stream. If the client closes the entire connection, all streams and connection-scoped resources must be cleaned up. These two cleanup scopes are not identical: canceling one stream must not accidentally release a resource shared by another stream.

## 10. Managing Session Lifecycle in Spring Boot

In Spring Boot, a client-side `RSocketRequester` represents a connection that can be reused for many requests. Applications should manage the requester with an appropriate lifecycle rather than creating a new connection for every message.

The server side can receive connection info via connection mapping or configuring `SocketAcceptor` at the RSocket layer. Whichever approach is chosen, the flow still needs clear steps:

- Read setup payload and metadata.
- Authenticate the principal using the application's security component.
- Check permission to open a connection.
- Create handler context once permitted.
- Monitor close state and release session resources.

If using `@ConnectMapping`, treat it as the point for handling connection info at setup time, not a handler replacing per-route authorization checks. If using `SocketAcceptor`, the same process can run at a lower level and map errors to the appropriate setup rejection type.

The client side must also handle setup rejection. Do not retry continuously with the same wrong credentials or incompatible MIME type configuration. Classify the error before deciding whether to retry:

- Authentication error: acquire new credentials or end the login session.
- Authorization error: stop retrying and report unauthorized status.
- Configuration or version error: fix client/server configuration.
- Transient network error: retry with backoff, jitter, and a maximum attempt limit.

## 11. Testing SETUP Rejection and Resource Release

Setup tests must verify both protocol outcomes and resource effects. A test checking only that the client received an error is insufficient if the server still leaves a subscription or session behind.

Scenarios to test:

- Setup payload missing credentials or containing malformed credentials.
- Expired token, wrong issuer/audience, or revoked token.
- Valid principal without permission to open a connection.
- Unsupported data MIME type, metadata MIME type, or protocol version.
- Authentication service times out or errors.
- Client cancels connection while authentication is in progress.
- Setup rejection creates no long-lived handler, subscription, or timer.
- Temporary resources are released when authentication fails, times out, or is canceled.
- Connection is accepted and then closed; all connection-scoped resources are closed exactly once.
- Canceling one stream releases only that stream's resources without affecting other streams.
- Client does not retry infinitely on authentication or non-self-healing configuration errors.

A fake authenticator and fake resource registry can be used to verify acquire/release counts. For example, after a rejected setup, active resource count must return to the baseline. After an accepted connection closes, the registry holds no remaining resources for that connection ID.

In integration tests, spin up a real RSocket server and requester to verify the server returns a setup error on stream ID `0`, the client cannot send interactions on the rejected connection, and the transport is closed properly.

## 12. Common Design Mistakes

**Checking permissions only after the first request.** When policy restricts connection opening as well, reject right during setup. After acceptance, still enforce permissions for each business action.

**Trusting client-sent user ID or role.** Metadata does not prove identity. Authenticate credentials and derive permissions from a trusted source.

**Creating subscriptions before authentication.** Unauthorized clients could cause the server to subscribe to data sources or hold unnecessary resources. Authenticate and authorize before creating long-lived handlers.

**Using the wrong setup error type.** Structural errors, unsupported features, and policy rejections have different meanings. Classify accurately so clients handle them properly.

**Cleaning up right when the acceptor Mono completes.** The acceptor completes when returning the handler, not when the connection ends. Bind cleanup to the socket/session lifecycle.

**Cleaning up only on complete.** A stream can end due to error or cancellation. Handle all three signals and make closing safe when invoked multiple times.

**Retrying all errors identically.** Bad credentials and incompatible MIME types usually do not resolve via retries. Retry only transient errors with backoff and limits.

## 13. Key Takeaways

- `SETUP` is the initial checkpoint before RSocket accepts application interactions.
- `ERROR` with stream ID `0` represents a connection-level error; `INVALID_SETUP`, `UNSUPPORTED_SETUP`, and `REJECTED_SETUP` carry distinct meanings.
- Authentication verifies identity; authorization decides whether that identity may open a connection or perform an action.
- Do not trust client-sent `userId`, `tenantId`, or roles; verify credentials and obtain permissions from a trusted source.
- Create handlers and long-lived resources only after setup is accepted.
- On rejection, timeout, or cancellation, release temporary resources; when the connection closes, close all connection-scoped resources.
- Session cleanup must be bound to the socket/session lifecycle, not mistakenly bound to when the acceptor Mono completes.
- Tests should verify setup error codes, client retry behavior, and remaining resources after each scenario.
