# Threat Model for Long-Lived Connections and Bidirectional Data Streams

RSocket supports long-lived connections, multiplexing multiple streams, and exchanging data in both directions. After `SETUP` completes, both peers can send requests and handle requests from the other peer. Request-stream and request-channel also maintain long-lived data streams, which may keep subscriptions, buffers, access permissions, and authentication state alive much longer than a typical HTTP request.

This characteristic creates a distinct threat model. Successful authentication when opening a connection does not mean every subsequent request is permitted. An authorized route also does not mean every element inside a channel is valid. Long-lived connections increase the window of exposure if tokens expire, permissions are revoked, or resources are not released. The security model must evaluate **transport, connection, interaction, individual messages, and resources** simultaneously.

## 1. Scope and Model Assumptions

This lesson considers a Java/Spring Boot application using RSocket over TCP or WebSocket, which may implement request-response, fire-and-forget, request-stream, and request-channel. Typical components include:

- Browser, mobile app, or service client.
- RSocket server using Spring Messaging and Spring Security.
- Reverse proxy, load balancer, or API gateway if present.
- Downstream services, databases, event brokers, and storage systems.
- Peers receiving reverse requests from the server over the same connection.

RSocket is a bidirectional, multiplexed protocol that can run over TCP or WebSocket. Once a connection is established, the requester/responder roles can change per interaction; one peer is not always only the client while the other is always the server. Therefore, each endpoint must also protect the requests it receives from its peer.

### Trust Boundary Diagram

~~~mermaid
flowchart LR
    A[Browser / Mobile / Service] -->|TLS or WSS| B[Proxy / Load Balancer]
    B -->|Protected internal channel| C[RSocket Server]
    C --> D[Spring Security + Message Handler]
    D --> E[Domain Authorization]
    E --> F[Database / Event Broker]
    D <--> |Bidirectional RSocket requests| G[Downstream RSocket Peer]
    G --> H[Other services]
~~~

Trust boundaries to evaluate:

1. **Client to transport:** data travels over the network and can be eavesdropped on or modified if unencrypted.
2. **Transport to RSocket session:** the connection is opened, but the peer still needs to be authenticated.
3. **Session to request:** a single session can carry many requests from the same or multiple users.
4. **Request to stream:** a request-stream/channel can live for a long time and emit many payloads.
5. **Handler to domain/data:** an authorized route does not replace per-resource permission checks.
6. **Server to downstream peer:** the server can proactively send reverse requests, so this data direction also requires authentication and authorization.

## 2. Assets to Protect

Threat modeling begins by identifying valuable data and resources:

| Asset | Examples | Impact if compromised |
|---|---|---|
| Identity | User ID, service identity, tenant | Impersonation of users or services |
| Credentials | JWT, refresh token, certificates, session | Connection and request hijacking |
| Business data | Profiles, orders, telemetry, device commands | Data leakage, modification, or deletion |
| Access permissions | Scope, role, resource-level permissions | Privilege escalation or cross-tenant access |
| Event streams | Subscriptions, command channels, streams | Eavesdropping, command injection, ordering corruption |
| Connection resources | Sockets, streams, buffers, queues, workers | Memory, CPU, and connection pool exhaustion |
| Recovery state | Cursors, sequences, resume state | Data replay or duplicate processing |
| Audit trail | Route, Stream ID, authorization decisions | Inability to investigate incidents |

A long-lived connection can hold credentials and session state for an extended period. A stream can retain resources even after the user has left the page or a downstream service has lost processing capacity. These assets must be factored into the design from the start.

## 3. Threat Actors and Attack Goals

Not all attacks come from unauthenticated users. In realtime systems, an authenticated peer that has been compromised or behaves abusively remains a source of risk.

| Threat Actor | Capabilities | Potential Goals |
|---|---|---|
| Network attacker | Eavesdrop, modify bytes, replay traffic if transport is weak | Steal tokens, alter messages |
| Unauthenticated client | Open many connections, send malformed or oversized payloads | Exhaustion, route probing |
| Valid but malicious client | Send unauthorized commands, flood streams, spoof tenant ID | Unauthorized access, DoS |
| Malicious browser origin | Initiate WebSocket from an untrusted page using the victim's cookie session | Realtime session hijacking |
| Compromised downstream service | Send spoofed reverse requests or responses | Lateral movement, data exfiltration |
| Insider or stolen account | Abuse valid permissions beyond intended purpose | Data leakage and business logic abuse |
| Misconfigured proxy or gateway | Terminate TLS, log credentials, wrong timeouts | Data exposure or stream disruption |

## 4. RSocket Characteristics That Change Risk

### Long-Lived Connections

A typical HTTP request ends once the response completes. An RSocket session can stay alive for hours. During that time:

- Tokens can expire.
- Users can log out.
- Roles or resource permissions can be revoked.
- A tenant can be suspended.
- A subscription can continue emitting data that the user is no longer permitted to view.
- A socket can retain buffers and resources even when the client is no longer using it.

Therefore, the initial authentication time is not sufficient to manage the entire session lifecycle.

### Multiplexing Multiple Streams

A single connection can carry multiple concurrent streams. An error or malicious behavior in one stream can impact other streams if they share queues, schedulers, buffers, or connection pools.

Limits must be enforced per connection and per principal: number of active streams, concurrent requests, byte volume, message rate, and resource retention duration.

### Bidirectional Data Flow

In request-channel, the client sends a stream of commands and the server emits a stream of responses. Additionally, either peer can proactively initiate requests in the reverse direction. Therefore, you must protect:

- Data the client sends to the server.
- Data the server sends back to the client.
- Requests the server sends in reverse to the client.
- Data the client replies with for server-initiated requests.

Do not assume the outbound direction is safe simply because it originates from the server. Permission to view individual records and permission to receive each event type must still be checked.

## 5. STRIDE: Threat Categorization

STRIDE helps review risk categories by attack objective.

| Category | Examples in RSocket | Key Mitigations |
|---|---|---|
| Spoofing | Using stolen tokens or spoofing service identity | TLS, JWT/mTLS, SETUP and per-request authentication |
| Tampering | Modifying data, metadata, tenant, or commands | TLS, schema validation, authorization, and integrity checks |
| Repudiation | Unable to prove who sent a command | Audit logs containing principal, route, Stream ID, request ID |
| Information Disclosure | Reading another tenant's stream or leaking tokens in logs | Resource-level authorization, tenant isolation, redaction |
| Denial of Service | Opening too many sockets/streams, sending large payloads, slowing down consumers | Quotas, size limits, rate limits, timeouts, backpressure, and bounded queues |
| Elevation of Privilege | Authorized route but unauthorized command inside a channel | Per-action and per-resource permission checks |

STRIDE is a classification method to avoid missing risk categories; it does not replace data flow analysis and testing against the actual architecture.

## 6. Authenticate at SETUP or Per Request?

Spring Security supports RSocket authentication at SETUP time, at request time, or a combination of both.

**Authentication at SETUP** fits when a connection is bound to a single identity, such as one user's mobile app or a service identity. The peer sends credentials in SETUP; the server authenticates them and associates the identity with the session.

**Per-request authentication** fits when a connection is shared across multiple users. For example, a backend gateway holds one RSocket connection to a downstream service while serving many end users. Each request must carry the corresponding user's credentials or authentication context.

**Two-layer combination** fits when both the connecting service and the user originating each request need authentication. Credentials at SETUP can prove the gateway is allowed to connect; credentials at the request level identify the end user and business permissions.

| Model | Suitable When | Risk if Misused |
|---|---|---|
| Auth at SETUP | One connection binds to one identity | A user's permissions are revoked while the old session remains active |
| Auth at request | Shared connection across multiple users | Missing credentials on a route or request type |
| Auth at both | Gateway identity and end-user identity differ | Confusing gateway permissions with user permissions |

Do not share a requester authenticated with user A's token and use it to serve user B without per-request authentication. Doing so can cause all requests to be bound to the same principal.

### Example: Sending JWT in SETUP

~~~java
MimeType authenticationMimeType =
    MimeTypeUtils.parseMimeType(
        WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

String accessToken = tokenProvider.currentAccessToken();

RSocketRequester requester = RSocketRequester.builder()
    .setupMetadata(accessToken, authenticationMimeType)
    .tcp("rsocket.internal", 7000);
~~~

This is an example of configuring a token for a connection. In a real application, the token must come from a secure credential management source, have an expiration time, and never be written to logs.

### Example: Sending JWT Per Request

~~~java
Mono<OrderView> findOrder(
        RSocketRequester requester,
        String accessToken,
        String orderId) {

    MimeType authenticationMimeType =
        MimeTypeUtils.parseMimeType(
            WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

    return requester
        .route("orders.find")
        .metadata(accessToken, authenticationMimeType)
        .data(new FindOrderRequest(orderId))
        .retrieveMono(OrderView.class);
}
~~~

This example uses the default composite metadata of Spring `RSocketRequester` to send routing metadata and authentication metadata in the same request. Both peers must configure compatible Spring Security and codecs.

## 7. Route-Based Authorization Is Not Enough for Channels

Spring Security can apply rules based on SETUP, route, and request metadata. For example:

~~~java
@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfiguration {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
            RSocketSecurity security) {

        security
            .authorizePayload(authorize -> authorize
                .setup().hasRole("SETUP")
                .route("orders.find")
                    .hasAuthority("SCOPE_orders.read")
                .route("orders.commands")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .jwt(Customizer.withDefaults());

        return security.build();
    }
}
~~~

The example above specifies:

- SETUP requires the `SETUP` authority.
- The `orders.find` route requires the order-read scope.
- The `orders.commands` route requires the command-write scope.
- Requests to other routes still must be authenticated.
- JWTs are validated via the `ReactiveJwtDecoder` configured in the application.

The authorities in the example must match how the application maps JWT claims to `GrantedAuthority`. Spring Security maps scopes to authorities prefixed with `SCOPE_` by default; if using `hasRole("SETUP")`, the token or `JwtAuthenticationConverter` must provide the corresponding `ROLE_SETUP`.

Spring Boot can auto-register the security interceptor when the appropriate RSocket Security dependencies are present. If configuring the RSocket server manually, ensure `SecuritySocketAcceptorInterceptor` is actually attached to the server's `SocketAcceptor`.

**Special note for request-channel:** route rules are evaluated on the request that opens the interaction, i.e., the message carrying route metadata. Subsequent payloads in the channel do not repeat the route metadata. Spring Security documentation distinguishes the initial request from additional exchange payloads. Therefore, route authorization cannot be treated as a permission check for every command inside a channel.

Check permissions on each command element inside the handler or domain service:

~~~java
@MessageMapping("orders.commands")
public Flux<CommandResult> commands(
        @Payload Flux<OrderCommand> commands) {

    return commands.concatMap(command ->
        ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Missing identity")))
            .flatMap(authentication ->
                orderAuthorization.requireCanExecute(
                    authentication, command))
            .then(Mono.defer(() ->
                orderService.execute(command)))
    );
}
~~~

In this example, each command checks the principal and resource permissions before execution. If business rules allow skipping a denied command and continuing the stream, the error can be converted into a failed `CommandResult`; otherwise, emit an error to terminate the channel. The policy must be explicit to avoid continuing to execute commands after a security error.

For a channel, the identity is established on the stream-opening request. If multiple users share one connection, each channel should be bound to a clear identity. Do not mix commands from multiple users into the same channel and rely on the opening frame's metadata to determine permissions for all of them.

## 8. Token Expiration, Logout, and Permission Revocation

A long-lived connection can outlive an access token or login session. A token valid at SETUP does not mean it will remain valid throughout the socket's lifetime.

Scenarios to handle:

- The access token expires while a request-stream is still emitting data.
- The user logs out while a subscription remains open.
- A role is revoked while a channel is actively receiving commands.
- A tenant is suspended while the client retains its connection.
- A service identity is rotated or a certificate is revoked.

The design needs clear policies:

1. Define whether an expired token rejects new requests or closes the session.
2. Track logout and credential revocation events.
3. Revalidate identity/authorization periodically or before sensitive operations.
4. Cancel streams and subscriptions emitting data that the principal is no longer allowed to view.
5. Close the connection when the identity is revoked or the session expires per policy.
6. Issue a new token and re-establish the session when needed.

Do not assume Spring Security automatically re-validates the JWT on every element of an already open `Flux`. Token validation occurs at security integration points; if immediate revocation is required, there must be a mechanism to detect it and stop active streams.

## 9. TLS, mTLS, and Transport Protection

RSocket over TCP requires TLS when traversing untrusted networks. If using WebSocket, use WSS to protect the HTTP handshake and subsequent WebSocket data.

TLS protects data confidentiality and integrity on each TLS hop. It does not replace application-layer authentication and does not determine which routes a user is authorized to call.

Items to verify:

- Verify the server certificate on the client; do not disable hostname verification.
- Use mTLS when service authentication is required at both ends.
- Manage certificate lifecycle, rotation, and revocation.
- If TLS terminates at a proxy/load balancer, protect the hop from the proxy to the RSocket server as well.
- Never send credentials over unencrypted TCP or WebSocket in production environments.
- Restrict ciphers/protocols according to the organization's TLS policy.

mTLS is suitable for establishing service identity between workloads. JWT or RSocket authentication mechanisms may still be required to identify users, scopes, and business permissions inside the service.

## 10. Specific Risks When Using WebSocket from Browsers

When RSocket runs over WebSocket, the initial handshake goes over HTTP. If the browser automatically sends session cookies, a malicious web page can attempt to open a WebSocket connection to the server using the victim's logged-in session. This is the Cross-Site WebSocket Hijacking (CSWSH) risk category.

Required mitigations:

- Only allow `Origin` values in a specific allowlist.
- Do not use wildcards or loose substring checks.
- Combine `SameSite` cookies and CSRF protection according to the authentication model.
- Authenticate the peer before sending protected data.
- Close the connection upon logout or session expiration.
- Do not put tokens in URL query strings because URLs can appear in access logs.
- Do not log tokens or cookies in handshake logs.

Origin validation applies to the WebSocket browser handshake; it does not replace RSocket authentication and does not apply in the same way to pure TCP transport. For service-to-service TCP, rely on TLS/mTLS and corresponding identity mechanisms.

## 11. Input Validation and Deserialization

All data and metadata from a peer are untrusted input, even when the peer is authenticated. A legitimate client can still be compromised or send malformed data.

Risks include:

- Payloads containing out-of-schema fields or unexpected data types.
- Deeply nested JSON, oversized collections, or extremely long strings.
- Unexpected MIME types causing decoders to misbehave or fail.
- Data containing SQL injection, command injection, or dangerous expressions.
- Byte payloads misinterpreted as a different file type or binary format.
- Metadata containing spoofed tenant IDs or roles.

Mitigations:

- Register only necessary codecs and avoid Java native serialization for untrusted data.
- Validate DTOs with Bean Validation and domain checks.
- Limit payload and metadata sizes before deep decoding.
- Limit the number of collection elements, nesting depth, and string lengths.
- Validate enums, IDs, ranges, and business states using allowlists.
- Use prepared statements or safe APIs for database queries.
- For binary uploads, verify content type via file signatures and scan if required by business rules.
- Standardize errors so stack traces or internal details are never returned.

Client-side validation only helps catch errors early; the server must always revalidate.

## 12. DoS and Resource Exhaustion on Long-Lived Connections

An attacker does not need to send malicious payloads to cause disruption. Simply opening many connections, creating many streams, or causing slow consumption can exhaust resources.

| Surface | Abusive Behavior | Controls |
|---|---|---|
| Connection | Opening many sockets or holding idle sockets | Connection quotas per IP/principal, handshake timeout, idle policy |
| Stream | Opening many request-streams/channels | Active stream limits per connection and principal |
| Payload | Sending large frames/data/metadata | Max frame size, payload size, and metadata size |
| Producer | Emitting faster than the consumer | Demand, bounded buffers, concurrency limits |
| Consumer | Not reading or processing very slowly | Timeouts, cancellation, slow-consumer policy |
| CPU | Sending deep JSON, expensive deserialization | Depth, size, and rate limits |
| Downstream | Opening too many queries/commands | Bulkheads, connection pool limits, concurrency caps |

Backpressure prevents a producer from emitting beyond the granted demand. However, demand counts messages, not bytes; a single payload can still be huge. A malicious client can also request a huge demand. Therefore, backpressure does not replace rate limits, payload size limits, or resource quotas.

Use bounded queues and cap concurrency for operators like `flatMap`. Avoid unbounded buffers in realtime pipelines. When thresholds are exceeded, reject requests or cancel streams per defined policy rather than letting memory grow without bound.

## 13. Cancellation, Timeouts, and Subscription Lifecycle

Clients can cancel streams when closing a screen or when data is no longer needed. The server must react to cancellation to stop database cursors, listeners, timers, and downstream tasks.

Questions to answer:

- Do timeouts apply to connection setup, individual requests, or the entire stream?
- How long can a stream go without emitting data before being closed?
- Does cancellation stop downstream work or merely stop sending responses?
- If a channel is cancelled mid-command, is the business transaction rolled back?
- Who cleans up buffers and subscriptions when the transport closes?

Protocol-level cancellation does not mean business rollback has occurred. A command may already have been committed before the client cancelled or lost connection. Write operations need idempotency keys and queryable result states.

Use appropriate timeouts for each dependency, idle stream, and overall session. Do not confuse `KEEPALIVE` with authorization or session expiry: keepalive detects an unresponsive peer, but does not determine whether the user still has access rights.

## 14. Resume, Reconnect, and Data Replay

If the application enables RSocket Resumption, peers can resume a session after an interruption while the recovery state remains valid. This is useful for realtime systems but introduces additional questions around state and replay.

Must be defined:

- Where resume state is stored and for how long.
- Whether the session remains bound to the exact original principal/tenant.
- Whether resume is rejected when a token expires or is revoked.
- From which position an active stream is restored.
- How the application handles an event or command being re-sent.
- Whether cursors/sequences are checked to prevent gaps or duplicate processing.

Do not rely on transport resume to guarantee business-level exactly-once semantics. Use event IDs, idempotency keys, sequence numbers, or durable cursors at the application layer. When an identity is no longer valid, close or reject resume per policy; do not continue an old session merely because the transport can recover.

## 15. Protecting Outbound Data and Reverse Requests

With RSocket, the server can send requests to a client or downstream peer over an existing connection. This means:

- The client must authenticate reverse requests from the server per trust policy.
- The server should restrict which routes a peer is allowed to invoke in reverse.
- Response streams must only contain records within the subscriber's permission scope.
- Do not emit another tenant's data merely because the initial subscription was valid.
- Downstream services must be authenticated; do not trust every internal peer.
- Each direction needs its own timeouts, concurrency limits, and quotas.

If a client is authorized to subscribe to telemetry for device A, the server must verify device A belongs to a tenant the principal is allowed to access. Do not take `deviceId` from the payload and stream data while skipping ownership checks.

## 16. Logging, Auditing, and Anomaly Detection

Plain HTTP handshake logs are insufficient to investigate a long-lived RSocket session. Both connection lifecycle and message activity must be recorded, without storing full sensitive payloads.

Fields to log:

- Connection/session ID.
- Authenticated principal or service identity.
- Route, interaction model, and Stream ID.
- Timestamps for open, close, reconnect, resume, and cancellation.
- Authentication/authorization decisions and denial reasons as safe codes.
- Payload/metadata sizes, message counts, and processing duration.
- Rate limits, quotas, timeouts, protocol errors, and downstream failures.
- System-generated/validated correlation ID or trace ID.

Do not log access tokens, passwords, cookies, session secrets, or message contents with sensitive data. Client-sent trace IDs should only be used for correlation after validation; never use them as proof of identity.

Metrics and alerts should include open connections, active streams per principal, authentication failures, denied routes, payload size distribution, queue depth, direct memory, cancellation counts, and failed reconnect/resume attempts.

## 17. Testing the Threat Model

Testing must cover both normal scenarios and failure branches across the connection lifecycle.

| Test Case | Expected Result |
|---|---|
| SETUP without credentials | Connection rejected if policy requires authentication |
| Expired JWT | New requests rejected; existing streams/sessions handled per expiry policy |
| User logout | Associated streams cancelled or connection closed |
| User A's token used for User B's request | Cannot access B's resources |
| Route without required scope | Authorization denies request |
| Channel sends unauthorized command on second element | Unauthorized command is not executed |
| Spoofed Tenant ID in metadata | Server uses authenticated identity and denies unauthorized tenant |
| WebSocket from unknown Origin | Handshake rejected |
| Connections/streams exceed quota | Server rejects or closes per limits |
| Oversized payload or metadata | Rejected before consuming excessive resources |
| Slow consumer | Queue remains bounded; producer throttled or stream timed out |
| Cancel channel while command is running | Resources cleaned up; business state clearly defined |
| Resume after token revocation | Session cannot resume with revoked identity |
| Client sends duplicate events after reconnect | Idempotency/dedup prevents duplicate side effects |

Have integration tests over real TCP and WebSocket, testing the Spring Security interceptor, per-command domain authorization, and load tests with many concurrent streams. Security tests must not only check whether a route opens; they must verify that outbound data is also scoped to the principal.

## 18. Threat Modeling Process for a New Route

When adding a new route or channel, the development team can use the following process:

1. **Describe data:** what data the route accepts, which metadata it uses, and what data the response contains.
2. **Identify principals:** who opens the connection, who sends the request, and who receives the response.
3. **Identify trust boundaries:** transport, proxy, server, downstream, and tenant boundaries.
4. **List actions:** whether the route only reads, writes, subscribes, or controls devices.
5. **Define authorization rules:** route scopes, resource permissions, and per-command checks inside channels.
6. **Set limits:** payload bytes, metadata bytes, active streams, rate, concurrency, and timeouts.
7. **Handle lifecycle:** token expiry, logout, cancellation, reconnect, resume, and shutdown.
8. **Define auditing:** correlation, principal, route, Stream ID, decision, and error codes.
9. **Write abuse cases:** spoofing, cross-tenant access, flooding, replay, injection, and slow consumers.
10. **Test before release:** success paths, negative paths, and concurrent load.

Do not treat the checklist as paperwork. Each decision should map to a specific route, code path, or configuration so it can be audited later.

## 19. Security Checklist for Long-Lived RSocket Connections

- Use TLS for TCP or WSS for WebSocket over untrusted networks.
- Authenticate peers at SETUP, per request, or both depending on the identity model.
- Do not use a single user principal on a connection shared by multiple users.
- Enforce route-level authorization and resource-level permissions.
- Validate every command inside `request-channel`.
- Filter outbound data by tenant and subscriber permissions.
- Revalidate upon token expiration, logout, or permission revocation.
- Close connections and cancel streams when identities become invalid.
- Validate `Origin` when using WebSocket from browsers.
- Cap connections, streams, payloads, metadata, rates, and concurrency.
- Use bounded buffers and handle slow consumers.
- Enforce idempotency/cursors for reconnect and resume.
- Never log tokens, credentials, or sensitive payloads.
- Have auditing/metrics for auth, authorization, cancellation, and reconnects.
- Test denial branches and high load.

## 20. Conclusion

An RSocket threat model must account for long-lived connections, multiplexed streams, and bidirectional data. Authentication at SETUP may fit single-user connections; connections shared across multiple users require per-request identification. Route authorization protects interaction initiation, while `request-channel` also needs permission checks on every command and emitted data item.

Protect the system in layers: TLS/mTLS, authentication, authorization, validation, quotas, backpressure, timeouts, cancellation cleanup, idempotency, auditing, and testing. In particular, maintain explicit policies for token expiry, logout, permission revocation, and resume so an old session does not continue accessing data after identity or permissions have changed.

References:
- [Spring Security Reference – RSocket Security](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
- [Spring Framework Reference – RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [OWASP WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
