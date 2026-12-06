# Protecting Reverse Requests from Server to Client Connections

## Context: The Server Can Also Call Back to the Client

RSocket is a bidirectional protocol. Once a connection is established, both peers can send requests and handle requests from the other side. Therefore, an application commonly referred to as a client can still act as a responder and receive requests initiated by the server.

For example, a device management service maintains RSocket connections to gateways. When needing to sync configuration or instruct a gateway to snapshot its status, the server uses the connection's requester to send a reverse request back to the gateway. The gateway receives the request through its local responder and executes the action on the device.

This flow creates a distinct security boundary:

- In the normal direction, the client sends requests to the server; the server authenticates and authorizes incoming requests.
- In the reverse direction, the server sends requests to the client; the client must authenticate the server's identity and verify whether the server is permitted to call that route.

Security configurations protecting server-side routes do not automatically protect client-side responders. If a client accepts reverse requests without verifying the peer's identity, any component capable of sending requests over the connection or hijacking the connection can trigger sensitive handlers.

This lesson focuses on registering client-side responders, placing the security interceptor accurately at the point receiving reverse requests, authenticating the server via tokens or transport identity, authorizing by route, and testing rejection scenarios.

## 1. Understanding Request Direction in RSocket

In traditional HTTP, the client sends requests and the server returns responses. RSocket keeps a bidirectional connection and allows either peer to initiate requests after `SETUP` completes. Thus, the terms "client" and "server" only describe connection-initiation roles or deployment roles; they do not permanently dictate which side may send requests.

Example connection between a management server and a gateway:

~~~mermaid
sequenceDiagram
    participant G as Gateway (client)
    participant S as Management Server
    G->>S: SETUP + gateway credentials
    Note over G,S: RSocket connection established
    G->>S: REQUEST_RESPONSE gateway.status
    S-->>G: PAYLOAD status
    S->>G: REQUEST_RESPONSE gateway.apply-config
    Note over G: Gateway authenticates server and checks route permissions
    G-->>S: PAYLOAD apply result
~~~

In this example:

- The gateway is the requester when sending `gateway.status`.
- The server is the responder for the `gateway.status` request.
- The server becomes the requester when calling `gateway.apply-config`.
- The gateway becomes the responder for the reverse `gateway.apply-config` request.

Each interaction has a specific requester and responder. These two roles flip according to request direction, not according to the names client or server.

### Three Layers to Distinguish

| Layer | Question to Answer | Example |
|---|---|---|
| Connection | Which peer established the session? | Gateway connects to server |
| Authentication | Who is sending the current request? | Service `device-orchestrator` |
| Authorization | Which routes is that peer allowed to call? | Only allowed to call `gateway.refresh` and `gateway.apply-config` |

Authenticating the gateway in `SETUP` lets the server know which gateway is connecting. It does not inherently prove to the gateway that a reverse request genuinely came from a trusted server. The gateway needs an independent server authentication mechanism.

## 2. Identifying the Exact Reverse Request Entry Point

The client side needs a responder to handle requests sent by the server. Spring Framework lets you use `RSocketMessageHandler` with `@MessageMapping` methods to build a client-side responder.

Example handler:

~~~java
class GatewayReverseHandler {

    private final GatewayCommandService commandService;

    GatewayReverseHandler(GatewayCommandService commandService) {
        this.commandService = commandService;
    }

    @MessageMapping("gateway.refresh")
    Mono<CommandAck> refresh(@Payload RefreshCommand command) {
        return commandService.refresh(command);
    }

    @MessageMapping("gateway.apply-config")
    Mono<CommandAck> applyConfig(@Payload ConfigCommand command) {
        return commandService.apply(command);
    }
}
~~~

These routes form the API the gateway exposes for server callbacks. Register only required routes; never create a generic handler capable of executing arbitrary commands.

Create the responder and attach it to `RSocketRequester.Builder`:

~~~java
SocketAcceptor clientResponder =
    RSocketMessageHandler.responder(
        strategies,
        new GatewayReverseHandler(commandService)
    );

RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .rsocketConnector(connector ->
        connector.acceptor(clientResponder)
    )
    .tcp(serverHost, serverPort);
~~~

`RSocketMessageHandler.responder(...)` creates a `SocketAcceptor` from annotated handlers. `RSocketConnector.acceptor(...)` registers the local responder to handle incoming requests from the peer. `RSocketRequester.Builder.rsocketConnector(...)` exposes the low-level connector configuration point.

The code above only registers the responder. It does not yet enforce authentication or authorization on reverse requests. Security must be attached directly to the connector's acceptor, where the gateway receives requests from the server.

### Why Protecting Only Server Controllers Is Not Enough

Spring Security RSocket is typically attached to `RSocketServer` to protect incoming requests to the server. That configuration governs client-to-server calls. Reverse requests are handled by the client-side responder inside the gateway's `RSocketConnector`.

Consequently, a security interceptor is needed on the gateway's connector. Configuring `RSocketSecurity` solely on the server without attaching a policy to the client responder leaves reverse routes unprotected against the gateway's intended policy.

## 3. Authenticating the Server Separately from Client SETUP Auth

RSocket uses the `SETUP` frame sent by the connection initiator to negotiate MIME types and session parameters. In a gateway-to-server model, authentication metadata in `SETUP` typically allows the server to authenticate the gateway.

This creates two distinct identities:

- **Gateway identity:** authenticated by the server when the gateway connects.
- **Server identity:** must be authenticated by the gateway before the gateway executes reverse requests.

Do not take a `clientId` in payloads or information the gateway sent in `SETUP` and treat it as proof of the server's identity. That data was provided by the connection initiator.

There are two common ways to authenticate the peer sending reverse requests:

### Option A: Authenticating the Server via Per-Request Tokens

The server attaches a bearer token issued by the authorization system to the metadata of each reverse request. The gateway verifies the token's signature, issuer, audience, and expiration before authorizing the route.

This fits when:

- One connection is shared across multiple services or tenants.
- Server permissions can vary per request.
- Tokens need to be revoked or rotated without closing the entire connection.
- Each route requires a separate scope.

### Option B: Authenticating the Server at the Transport Layer

Mutual TLS (mTLS) allows the gateway to verify the server's certificate while the server verifies the gateway's certificate. After the handshake, the application maps the verified certificate identity into the connection or request security context.

mTLS authenticates the peer at the transport layer and encrypts data in transit. It does not automatically grant the server permission to call every route on the gateway. The gateway still needs application-layer authorization policies.

In many systems, mTLS and per-request tokens are combined: mTLS secures the connection and authenticates services at the transport layer; tokens carry specific scopes or permission contexts for each request.

## 4. Sending Tokens in Reverse Request Metadata

Spring RSocket supports bearer tokens via metadata extensions. The server can send a token as metadata on each request.

Example of the server sending a configuration command to the gateway:

~~~java
private static final MimeType BEARER_AUTH_MIME =
    MimeTypeUtils.parseMimeType(
        "message/x.rsocket.authentication.bearer.v0"
    );

Mono<CommandAck> sendConfig(
        RSocketRequester gatewayRequester,
        ConfigCommand command,
        String serverAccessToken) {

    return gatewayRequester
        .route("gateway.apply-config")
        .metadata(serverAccessToken, BEARER_AUTH_MIME)
        .data(command)
        .retrieveMono(CommandAck.class);
}
~~~

`gatewayRequester` is the requester representing the connection to the gateway. The server can obtain this requester in Spring's `@ConnectMapping` or `@MessageMapping` and manage it across the connection lifecycle.

The token in the example must be issued to the server service by a trusted issuer. The token needs an audience targeting the gateway or corresponding gateway group. Do not use an end-user token if the gateway needs to authenticate the service identity issuing the command.

Metadata is encoded with the authentication extension MIME type. When using composite metadata, the token can travel alongside the route and other metadata entries on the same request.

### The Token Must Represent the Right Service

Example JWT claims might contain:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "device-orchestrator",
  "aud": ["gateway-control"],
  "scope": "gateway:refresh gateway:apply-config",
  "exp": 1795350000
}
~~~

The gateway must verify at least:

- Token signature is valid against a trusted issuer key.
- `iss` matches the configured issuer.
- `aud` includes the receiving gateway application or group.
- `exp` is unexpired and `nbf` is effective if present.
- Scopes or authorities suffice for the called route.

A JWT with a valid signature yet wrong audience must still be rejected. Never check only that the token can be decoded.

## 5. Configuring Spring Security for the Client-Side Responder

Spring Security provides `RSocketSecurity` to configure payload authentication and authorization. With JWT, `jwt()` registers the mechanism converting bearer metadata into `Authentication` via `BearerPayloadExchangeConverter`. The gateway can apply the same mechanism to reverse requests by attaching the interceptor to its connector.

Example policy dedicated to routes the gateway receives from the server:

~~~java
@Configuration
@EnableRSocketSecurity
class GatewayReverseSecurityConfiguration {

    @Bean
    PayloadSocketAcceptorInterceptor reversePayloadSecurity(
            RSocketSecurity security) {

        security
            .authorizePayload(authorize -> authorize
                // SETUP sent by the gateway when connecting to the server.
                .setup().permitAll()

                // Only services with the matching scope can call these routes.
                .route("gateway.refresh")
                    .hasAuthority("SCOPE_gateway:refresh")
                .route("gateway.apply-config")
                    .hasAuthority("SCOPE_gateway:apply-config")

                // Reject new requests without an allowed route.
                .anyRequest().denyAll()

                // Continuing payloads of an already opened interaction.
                .anyExchange().permitAll()
            )
            .jwt(Customizer.withDefaults());

        return security.build();
    }

}
~~~

This configuration assumes the JWT authority converter maps scopes into `SCOPE_`-prefixed authorities. If the system uses different claim rules or prefixes, configure the converter and authority names accordingly.

`ReactiveJwtDecoder` must also be configured to verify tokens:

~~~java
@Bean
ReactiveJwtDecoder jwtDecoder() {
    return ReactiveJwtDecoders.fromIssuerLocation(
        "https://identity.example.com"
    );
}
~~~

In real systems, add validators for the `gateway-control` audience and organization-specific claim rules. Do not rely solely on the issuer if tokens can be issued for multiple different resource servers.

The JWT example requires Spring Security RSocket and OAuth 2.0 Resource Server/JWT support. In Spring Boot projects, use `spring-security-rsocket` together with `spring-boot-starter-oauth2-resource-server`; let Spring Boot manage dependency versions via the project BOM.

### Why Are Both anyRequest() and anyExchange() Present?

A request-stream or request-channel starts with a request frame containing route and metadata. Subsequent payloads in the same interaction may not repeat routing metadata.

- `anyRequest()` applies to opening requests. Routes not matching specific rules are rejected.
- `anyExchange()` applies to remaining exchanges, including continuing payloads of an already opened interaction.

Thus, the policy above allows continuing payloads once the opening request has been authenticated and authorized. If the application does not use reverse streams or channels, a simpler policy can be designed, while still rejecting new requests lacking permitted routes.

In the illustrative configuration, `anyExchange().permitAll()` also permits non-request exchanges, including metadata push. If the application uses `METADATA_PUSH` to alter session state or connection permissions, add a dedicated `PayloadInterceptor` to inspect metadata type, principal, and contents before handling; do not rely on request route rules.

Rule order matters greatly: specific route rules must precede general rules. Spring Security applies the first rule matching the payload.

## 6. Attaching the Interceptor to the Client-Side RSocketConnector

Declaring `PayloadSocketAcceptorInterceptor` is not enough. The interceptor must be attached to the gateway's connector to protect the responder processing incoming requests.

~~~java
@Configuration
class GatewayRSocketClientConfiguration {

    @Bean
    RSocketRequester gatewayRequester(
            RSocketStrategies strategies,
            PayloadSocketAcceptorInterceptor reversePayloadSecurity,
            GatewayReverseHandler handler) {

        SocketAcceptor clientResponder =
            RSocketMessageHandler.responder(strategies, handler);
        SocketAcceptorInterceptor reverseSecurityInterceptor =
            new SecuritySocketAcceptorInterceptor(reversePayloadSecurity);

        return RSocketRequester.builder()
            .rsocketStrategies(strategies)
            .rsocketConnector(connector -> {
                connector.acceptor(clientResponder);
                connector.interceptors(registry ->
                    registry.forSocketAcceptor(
                        reverseSecurityInterceptor
                    )
                );
            })
            .tcp("rsocket-control.internal", 7000);
    }
}
~~~

The key detail is `forSocketAcceptor(...)` registered on the gateway's `RSocketConnector`. That is where the connector handles `SETUP` and creates the responder handling requests from the server.

`SecuritySocketAcceptorInterceptor` wraps `PayloadSocketAcceptorInterceptor` to enforce security context and policy on the acceptor. In applications having only a client responder, create and attach this interceptor explicitly. Spring Boot's RSocket Security auto-configuration primarily registers the interceptor for RSocket servers opened by the application; do not assume it automatically applies policies to every client-side responder.

If an application both opens a server endpoint and connects to another server, define separate policies for each acceptor. Never reuse a single broad configuration across both directions if route permissions and peer identities differ.

## 7. Retrieving the Authenticated Identity in the Handler

After the interceptor verifies the JWT, the handler can retrieve `Authentication` from the Reactor Security Context for auditing or further business checks.

~~~java
class GatewayReverseHandler {

    private final GatewayCommandService commandService;

    GatewayReverseHandler(GatewayCommandService commandService) {
        this.commandService = commandService;
    }

    @MessageMapping("gateway.apply-config")
    Mono<CommandAck> applyConfig(@Payload ConfigCommand command) {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .flatMap(authentication ->
                commandService.apply(
                    authentication.getName(),
                    command
                )
            );
    }
}
~~~

`authentication.getName()` here represents the service authenticated via the bearer token. Never read a `requestedBy` field from the payload and treat it as the identity. Payloads carry only business data; identity must come from the security context produced by the authentication mechanism.

Audits can record:

- Authenticated principal/service name.
- Invoked route.
- Target device or tenant.
- Operation ID and correlation ID.
- Allow or deny decision.
- Timestamp and processing duration.

Never write raw tokens or secrets to logs.

## 8. Server Capturing the Connection Requester and Calling Back to the Client

The server side needs to retain the requester representing a gateway connection. Spring allows accepting `RSocketRequester` inside `@ConnectMapping` or `@MessageMapping` methods.

Example connection registration:

~~~java
@Controller
class GatewayConnectionController {

    private final GatewayConnectionRegistry registry;

    GatewayConnectionController(GatewayConnectionRegistry registry) {
        this.registry = registry;
    }

    @ConnectMapping
    Mono<Void> connected(RSocketRequester requester,
                         @Payload GatewayHello hello) {
        // clientPrincipal must come from connection authentication on the server.
        return registry.register(
            authenticatedGatewayId(),
            requester
        );
    }
}
~~~

`authenticatedGatewayId()` in this example is a placeholder for the principal authenticated by the server from the connection context. Never trust `hello.gatewayId()` as a registry key without matching it against the verified identity.

Once the connection is registered and `@ConnectMapping` finishes, services can retrieve the requester and send reverse commands:

~~~java
Mono<CommandAck> requestGatewayRefresh(
        RSocketRequester gatewayRequester,
        RefreshCommand command,
        String serverAccessToken) {

    return gatewayRequester
        .route("gateway.refresh")
        .metadata(serverAccessToken, BEARER_AUTH_MIME)
        .data(command)
        .retrieveMono(CommandAck.class);
}
~~~

Do not synchronously fire reverse requests right inside `SETUP` processing if the flow requires the connection to complete first. Store the requester after authentication and initiate work once connection establishment finishes.

When the connection closes, the registry must remove the corresponding requester. Never keep stale requesters and send commands to an expired session.

## 9. Protecting Each Route with Least Privilege

Not every reverse request carries the same risk level. A route requesting a status refresh is typically less sensitive than a route updating firmware or unlocking a device.

Design authorities per action:

| Route | Suggested Authority | Impact |
|---|---|---|
| `gateway.refresh` | `SCOPE_gateway:refresh` | Requests gateway to sync status |
| `gateway.apply-config` | `SCOPE_gateway:apply-config` | Modifies device configuration |
| `gateway.restart` | `SCOPE_gateway:restart` | Restarts the gateway |
| `gateway.unlock` | `SCOPE_gateway:unlock` | Sensitive control action |

A service that only syncs status should not receive restart or unlock permissions. Tokens should contain only the exact scopes the service requires, with short lifetimes and explicit audiences.

### Checking Both Route and Business Permissions

Route authorization decides whether the peer can call the operation. The business service still needs to verify specific conditions:

- Does the gateway belong to a tenant or group the service is allowed to manage?
- Is the command valid for the device's current state?
- Did a user or business workflow approve the sensitive action?
- Has the Operation ID already been processed?
- Has the command expired or exceeded rate limits?

Having permission to call `gateway.apply-config` does not mean every configuration payload is valid. Route security and business validation are complementary layers.

## 10. Handling Reverse Request-Stream and Request-Channel

A reverse request can be request-response, request-stream, or request-channel. Initial authentication rules still apply before any handler runs.

With request-stream, the server opens a stream and the gateway emits multiple responses. The gateway should authenticate the route and token on the opening request. Subsequent response payloads belong to that same interaction and follow that stream's lifecycle.

With request-channel, both sides can send payloads in both directions. Authenticate and authorize the opening request; if the channel carries commands of varying sensitivity across payloads, add business-level checks on each element rather than relying solely on the opening route.

Example channel receiving a batch of commands:

~~~java
@MessageMapping("gateway.command-channel")
Flux<CommandAck> commands(@Payload Flux<GatewayCommand> input) {
    return input.concatMap(command ->
        commandService.validateAndExecute(command)
    );
}
~~~

Even when this route is authorized, every command in the channel still requires checks for command type, device scope, sequence, idempotency key, and execution rights. Do not treat single-time channel authentication as carte blanche for arbitrary payloads.

## 11. Security Boundaries to Watch

### SETUP Credentials Are Not Server Identity

In a gateway-to-server connection, authentication metadata in `SETUP` is usually the gateway sending credentials to the server. It does not authenticate the server to the gateway. To authenticate the server, use tokens presented by the server on each reverse request or transport authentication via mTLS.

### HTTP Security Does Not Automatically Protect RSocket Responders

An HTTP `SecurityWebFilterChain` does not apply to RSocket requests over TCP or WebSocket connections. RSocket needs its own interceptor attached to the `SocketAcceptor` or connector. When using WebSocket transport, never assume RSocket routes are automatically protected just because the handshake endpoint passes through HTTP infrastructure.

### Metadata Push Is Not a Routed Request

`METADATA_PUSH` is a connection-scoped metadata notification, not a standard routed request. `route(...)` rules do not replace a policy for metadata push. If the application uses metadata push to change session state, authenticate the sender and inspect metadata types with a dedicated interceptor or logic. In the sample policy, non-request exchanges are permitted so continuing stream/channel payloads work; therefore, add explicit checks if metadata push has security impact.

### Never Trust Payload-Declared Routes or Identities

Routes select handlers and drive authorization, yet payloads can still contain spoofed `tenantId`, `deviceId`, or `requestedBy` values. Verify these values fall within the authenticated principal's scope.

### Preventing Replay and Duplicate Requests

A valid JWT can be replayed within its validity window. For commands with side effects, include an operation ID or idempotency key—plus timestamp/nonce if needed—and track execution state. Never treat a token as a unique per-command identifier.

## 12. Testing Reverse Request Protection

Test directly against the client-side responder, not just server-side policies.

| Scenario | Expected Result |
|---|---|
| Server sends valid token with route scope | Handler is invoked |
| Expired token | Request rejected before handler runs |
| Invalid token signature | Request rejected |
| Wrong issuer or audience | Request rejected |
| Valid token lacking authority | Request rejected |
| Route not in allowlist | Request rejected |
| Request without bearer metadata | Request rejected |
| Server calls permitted route with invalid business payload | Service rejects per validation |
| Connection closes | Requester removed from registry |
| Another connection calls route | Policy evaluated under that connection's identity |

Example integration test using `StepVerifier` to check permitted and denied routes:

~~~java
@Test
void acceptsReverseRequestWithRequiredScope() {
    StepVerifier.create(
        serverRequester.route("gateway.refresh")
            .metadata(validRefreshToken, BEARER_AUTH_MIME)
            .data(new RefreshCommand("gateway-01"))
            .retrieveMono(CommandAck.class)
    )
    .expectNextMatches(CommandAck::accepted)
    .verifyComplete();
}

@Test
void rejectsReverseRequestWithoutRequiredScope() {
    StepVerifier.create(
        serverRequester.route("gateway.apply-config")
            .metadata(refreshOnlyToken, BEARER_AUTH_MIME)
            .data(new ConfigCommand("gateway-01", "safe-mode"))
            .retrieveMono(CommandAck.class)
    )
    .expectError()
    .verify();
}
~~~

These two tests require a test RSocket server connected to a client responder wired with the interceptor. `validRefreshToken` and `refreshOnlyToken` must be signed by the test issuer with different claims. The second test confirms an authenticated token lacking the required permission still cannot execute.

Additionally, use spies or counters to confirm the service handler is never invoked in rejected cases. Checking only that the client receives an error is insufficient if the handler might have executed before the error returned.

### Testing When Connections Are Replaced

When a gateway reconnects, the new requester must be wired with the exact same security policy. Verify that:

- Every new connection attaches the client responder and security interceptor.
- Old expired tokens are rejected after reconnect.
- Stale requesters are removed from the registry when connections close.
- No alternate code path creates an auxiliary requester bypassing the interceptor.
- One gateway's token cannot invoke another gateway's routes if audience or scope mismatches.

## 13. Common Implementation Mistakes

| Practice | Risk | Resolution |
|---|---|---|
| Protecting only the RSocket server | Reverse requests to the client lack equivalent policy | Attach the interceptor to the client-side connector |
| Assuming client `SETUP` credentials authenticate the server | Mistakenly trusting peer identity | Authenticate the server with separate tokens or mTLS |
| Checking only JWT signature | Wrong-audience tokens still accepted | Validate issuer, audience, expiry, and scopes |
| Permitting all routes after connecting | Server can invoke unintended operations | Allowlist routes and enforce least privilege |
| Using one authority for all commands | Overly broad control privileges | Split scopes by action |
| Trusting `clientId` or `requestedBy` in payloads | Tenant or sender spoofing | Use verified `Authentication` |
| Attaching interceptor to server while forgetting connector | Server-to-client direction left unprotected | Register `forSocketAcceptor` on `RSocketConnector` |
| Using HTTP filter chain instead of RSocket security | RSocket routes may go unchecked | Use `PayloadSocketAcceptorInterceptor` |
| Assuming route matchers protect metadata push | Connection-level notifications have no route | Write dedicated policies for `METADATA_PUSH` |
| Not removing requester on connection close | Server sends to stale sessions | Manage registry alongside connection lifecycle |
| Skipping per-command permission checks in channels | Valid route can carry unauthorized commands | Validate every payload per business rules |
| Not verifying whether the handler executed | Side effects may leak despite client errors | Use spies/counters to confirm rejection before handler |

## Conclusion

RSocket allows servers to proactively send requests back to clients after a connection is established. In that direction, the client becomes the responder and must protect the routes it exposes. Server-side route protection policies do not automatically apply to client-side responders.

Register the client responder using `RSocketMessageHandler` and `RSocketConnector`, attach `SocketAcceptorInterceptor` to the connector, authenticate the server's identity via per-request bearer tokens or trusted transport identity, and authorize by route and least-privilege scopes. Never confuse client-sent `SETUP` credentials with server identity; validate audience, issuer, expiry, routes, business payloads, and requester lifecycles.

When the reverse request direction is independently protected, each connection will execute only commands that an authenticated peer is explicitly authorized to send. This prevents a server or connected service from becoming an unrestricted command channel to clients.

## References

- [Spring Framework RSocket — Client Responders and Server Requester](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Security — RSocket Authentication and Authorization](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
- [RSocketMessageHandler API](https://docs.spring.io/spring-framework/docs/6.2.18/javadoc-api/org/springframework/messaging/rsocket/annotation/support/RSocketMessageHandler.html)
- [RSocketRequester.Builder API](https://docs.spring.io/spring-framework/docs/6.2.6/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.Builder.html)
- [RSocketConnector API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [SecuritySocketAcceptorInterceptor API](https://docs.spring.io/spring-security/site/docs/6.2.8/api/org/springframework/security/rsocket/core/SecuritySocketAcceptorInterceptor.html)