# Authenticating at SETUP, Per Request, or Both

RSocket supports authentication at multiple points in the connection lifecycle. An application can authenticate once when sending the `SETUP` frame, re-authenticate the identity on every request, or combine both to control both the connection and the user operating over that connection.

The choice depends on how connections are shared. If a connection serves only a single user or a single device, authenticating at `SETUP` is usually appropriate. If a connection is shared among multiple users, authentication information should travel with each request. In gateway or service-to-service architectures, credentials at `SETUP` can authenticate the application opening the connection while separate credentials on each request authenticate the end user.

## 1. Distinguishing Authentication and Authorization

These two steps answer different questions:

- **Authentication:** who is the peer? For example, which user, device, or service is connecting/sending the request?
- **Authorization:** what is that identity allowed to do? For example, can it invoke route `orders.create`, read tenant data, or control a device?

A valid JWT only proves the token was issued by a trusted issuer and is still valid according to the verification conditions. The server must still apply authorization rules and check permissions on specific resources.

RSocket is a bidirectional protocol that multiplexes multiple streams over one connection. A single TCP or WebSocket connection can carry requests for many users if the application actively shares the requester. Therefore, do not assume a connection always corresponds to a single user.

## 2. Three Authentication Models

### 2.1. Authentication at SETUP

The client sends credentials in the metadata of the `SETUP` frame when opening the connection. The server authenticates the credentials before accepting the session; the authenticated identity is bound to the connection context and can be used for subsequent requests.

This model fits when:

- A single user or device owns its own RSocket connection.
- The connection lifecycle is tied to a login session or device session.
- Requests on the connection all belong to the same identity.
- Connections without valid credentials should be rejected immediately.

For example, a mobile app logs in and opens a dedicated RSocket connection. Realtime streams on that connection all operate under the logged-in user's identity.

Limitation: if a connection is shared by multiple users, the identity at `SETUP` only represents the entity opening the connection. It cannot be used to distinguish individual end users without separate per-request credentials.

### 2.2. Per-Request Authentication

The client sends credentials in the metadata of each request. The server authenticates each request independently, so multiple users can share a single connection while retaining distinct identities and permissions.

This model fits when:

- A web application or gateway maintains one connection to an RSocket server for many users.
- Each request can belong to a different user, tenant, or workload.
- Tokens can change while the connection stays open.
- Credential state needs to be verified on every call.

Authentication overhead may be higher because the server processes credentials repeatedly. Caching or appropriate verification mechanisms can optimize this, but any cache must respect token expiration, permission revocation, and boundaries between users.

Here, "per request" means each interaction initiated by `REQUEST_RESPONSE`, `REQUEST_FNF`, `REQUEST_STREAM`, or `REQUEST_CHANNEL`. For streams or channels, authentication metadata resides on the opening request of the interaction; subsequent `PAYLOAD` frames in the same stream are not new requests and do not automatically trigger re-authentication. If every message inside a channel requires its own identity, carry tokens or signatures at the message level and verify them in application logic.

### 2.3. Combining SETUP and Per-Request

A gateway can open a connection using the application's own credentials, then send the end user's credentials in each request:

- Credentials at `SETUP` prove the gateway or service is permitted to open the connection.
- Credentials on the request identify the end user performing the operation.
- Authorization can require both the connection permission `ROLE_SETUP` and user-specific permissions such as `ROLE_ORDER_READ`.

For example, a gateway has permission to connect to the RSocket server but does not have permission to read every user's orders on its own. Each request must carry the user's JWT, and the server checks permissions on the corresponding route.

```text
Gateway / RSocket client                 RSocket server
          |                                      |
          |---- SETUP + service credential ---->|
          |                                      | authenticate service
          |<----------- connection ready -------|
          |                                      |
          |---- REQUEST + user A JWT ----------->|
          |                                      | authenticate user A
          |                                      | check route permissions
          |<----------- response A --------------|
          |                                      |
          |---- REQUEST + user B JWT ----------->|
          |                                      | authenticate user B
          |                                      | check route permissions
          |<----------- response B --------------|
```

This model cleanly separates permission to open a connection from permission to execute business operations. Credentials at `SETUP` do not substitute for per-user credentials when a connection is shared.

## 3. Credentials Sent via Metadata

Spring Security RSocket supports authentication metadata extensions. The modern preferred choices are the Simple Authentication Metadata Extension or Bearer Token Authentication Metadata Extension.

For JWT bearer tokens, Spring Security uses `BearerPayloadExchangeConverter` to extract the token from metadata and `ReactiveJwtDecoder` to verify the signature, issuer, expiration, and configured JWT conditions.

Example creating the authentication MIME type:

```java
MimeType authenticationMimeType = MimeTypeUtils.parseMimeType(
        WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());
```

For Simple Authentication, credentials are usually a username/password encoded per the extension specification. Do not invent an arbitrary MIME type and expect Spring Security to understand it. Both client and server must use the same extension and matching encoders/decoders.

Do not send credentials in routes, query strings, or logs. When transmitting usernames/passwords or bearer tokens, the connection must be protected with TLS; RSocket over TCP or WebSocket does not automatically encrypt application data if the transport does not enable TLS.

## 4. Configuring Spring Security RSocket

Add the Spring Security RSocket dependency and configure `@EnableRSocketSecurity`. For JWT, the application needs a `ReactiveJwtDecoder` to verify tokens.

Example authorization configuration:

```java
@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfiguration {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(RSocketSecurity rsocket) {
        rsocket
                .authorizePayload(authorize -> authorize
                        .setup().hasRole("SETUP")
                        .route("admin.*").hasRole("ADMIN")
                        .anyRequest().authenticated()
                        .anyExchange().permitAll()
                )
                .jwt(Customizer.withDefaults());

        return rsocket.build();
    }

    @Bean
    ReactiveJwtDecoder jwtDecoder() {
        return ReactiveJwtDecoders.fromIssuerLocation(
                "https://identity.example.com/realms/platform");
    }
}
```

Rules are evaluated in order; the first matching rule applies. In the example:

- `setup().hasRole("SETUP")`: only a principal with the `ROLE_SETUP` authority may establish a connection.
- `route("admin.*").hasRole("ADMIN")`: admin routes require `ROLE_ADMIN`.
- `anyRequest().authenticated()`: remaining requests with metadata require an authenticated identity.
- `anyExchange().permitAll()`: exchanges not matching previous rules are allowed; if the application has no public exchanges, replace this with a stricter policy.

`jwt()` enables bearer token handling for payload exchanges. Tokens can be sent at `SETUP`, on requests, or both, depending on the chosen application model. If using Simple Authentication instead of JWT, configure `.simpleAuthentication(Customizer.withDefaults())` and provide a `ReactiveUserDetailsService` or suitable authentication mechanism.

Policies can be narrowed per model. For a single dedicated user per connection, authenticate at `SETUP` and use the connection identity for requests:

```java
.authorizePayload(authorize -> authorize
        .setup().authenticated()
        .anyRequest().authenticated()
        .anyExchange().denyAll())
.jwt(Customizer.withDefaults());
```

For shared connections, allow opening the transport session while requiring credentials on every request:

```java
.authorizePayload(authorize -> authorize
        .setup().permitAll()
        .anyRequest().authenticated()
        .anyExchange().denyAll())
.jwt(Customizer.withDefaults());
```

For the combined model, use `setup().hasRole("SETUP")` and `anyRequest().authenticated()` as shown in the full configuration above. These snippets are DSL configuration inside the `PayloadSocketAcceptorInterceptor` bean; they must be wired into `RSocketSecurity` with a matching authentication mechanism. If there are public routes or exchanges without metadata, add explicit rules for them rather than relaxing the global fallback.

Spring Boot automatically registers `SecuritySocketAcceptorInterceptor` when the required dependencies are present. If configuring the RSocket server outside auto-configuration, attach the interceptor to the socket acceptor:

```java
@Bean
RSocketServerCustomizer springSecurityRSocketSecurity(
        SecuritySocketAcceptorInterceptor interceptor) {
    return server -> server.interceptors(
            registry -> registry.forSocketAcceptor(interceptor));
}
```

If the interceptor is not attached to the server, declaring `@EnableRSocketSecurity` and the policy bean is not enough to protect live traffic.

## 5. Sending Credentials at SETUP

In the single-user or single-device-per-connection model, the client sends the token when building the requester:

```java
MimeType authMimeType = MimeTypeUtils.parseMimeType(
        WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

BearerTokenMetadata setupToken = new BearerTokenMetadata(accessToken);

Mono<RSocketRequester> requester = RSocketRequester.builder()
        .setupMetadata(setupToken, authMimeType)
        .connectTcp("rsocket.example.com", 7000);
```

`setupMetadata(...)` adds authentication metadata to the `SETUP` frame. The server validates credentials during session establishment. If credentials are invalid or lack setup permission, the connection is rejected.

When a connection belongs to a single user, subsequent requests can use the authenticated identity in the connection context. However, per-route authorization must still be applied; successful authentication does not mean the user is allowed to invoke every feature.

For WebSocket, adding setup metadata is similar; only the transport opening method differs. Never place tokens in the WebSocket URL because URLs can appear in access logs, proxy logs, or browser history.

## 6. Sending Credentials Per Request

For shared connections, the client attaches the user's token to each request:

```java
public Mono<OrderView> findOrder(
        RSocketRequester requester,
        String orderId,
        String userAccessToken) {

    MimeType authMimeType = MimeTypeUtils.parseMimeType(
            WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

    return requester
            .route("orders.find")
            .metadata(new BearerTokenMetadata(userAccessToken), authMimeType)
            .data(new FindOrder(orderId))
            .retrieveMono(OrderView.class);
}
```

The server validates the token attached to that request. Requests from user A and user B can travel over the same TCP/WebSocket connection yet be processed with two distinct `Authentication` objects.

Do not store the previous request's user token in a mutable field attached to a shared requester. Doing so lets concurrent requests overwrite each other's identities and breaks privilege separation. Attach credentials immutably to each request and let Spring Security create a security context per payload exchange.

## 7. Combining Credentials at SETUP and Per Request

Example of a gateway using a service token when opening the connection and a user token for each request:

```java
MimeType authMimeType = MimeTypeUtils.parseMimeType(
        WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

Mono<RSocketRequester> sharedRequester = RSocketRequester.builder()
        .setupMetadata(new BearerTokenMetadata(serviceAccessToken), authMimeType)
        .connectTcp("rsocket.example.com", 7000);
```

When handling each user request:

```java
Mono<OrderView> response = sharedRequester.flatMap(requester ->
        requester.route("orders.find")
                .metadata(new BearerTokenMetadata(userAccessToken), authMimeType)
                .data(new FindOrder(orderId))
                .retrieveMono(OrderView.class));
```

The server can require `ROLE_SETUP` at connection time and require an authenticated user for each request. The service token should carry authorities reserved for setup; the user token carries business authorities. Do not grant `ROLE_SETUP` to end users merely so they can use a gateway-managed connection.

In this example, both credentials use JWT bearer tokens so the same `.jwt(...)` configuration verifies them. If using two different authentication mechanisms, configure the corresponding converters/interceptors and verify interceptor ordering; do not assume every authentication metadata format can be processed simultaneously without configuration.

## 8. Simple Authentication with Username/Password

Spring Security supports the Simple Authentication Metadata Extension. The sender can add `SimpleAuthenticationEncoder` to `RSocketStrategies`:

```java
RSocketStrategies strategies = RSocketStrategies.builder()
        .encoder(new SimpleAuthenticationEncoder())
        .build();
```

Then send username/password in `SETUP`:

```java
MimeType authMimeType = MimeTypeUtils.parseMimeType(
        WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

UsernamePasswordMetadata credentials =
        new UsernamePasswordMetadata("device-agent", devicePassword);

Mono<RSocketRequester> requester = RSocketRequester.builder()
        .setupMetadata(credentials, authMimeType)
        .rsocketStrategies(strategies)
        .connectTcp("rsocket.example.com", 7000);
```

Server-side configuration:

```java
@Bean
PayloadSocketAcceptorInterceptor rsocketInterceptor(RSocketSecurity rsocket) {
    rsocket
            .authorizePayload(authorize -> authorize
                    .anyRequest().authenticated()
                    .anyExchange().permitAll())
            .simpleAuthentication(Customizer.withDefaults());

    return rsocket.build();
}
```

Simple Authentication fits certain username/password or device systems. For distributed systems with an identity provider and short-lived tokens, JWT bearer tokens are generally more convenient. The older Basic Authentication Metadata Extension has been replaced by Simple Authentication and should only be kept for legacy compatibility; do not start new designs based on deprecated Basic APIs.

## 9. Authorization by SETUP and Route

Authentication produces a principal and authorities. `authorizePayload` decides what that principal can do.

Example route policy:

```java
rsocket.authorizePayload(authorize -> authorize
        .setup().hasRole("SETUP")
        .route("orders.create").hasAuthority("ORDER_WRITE")
        .route("orders.*").hasAuthority("ORDER_READ")
        .route("admin.*").hasRole("ADMIN")
        .anyRequest().authenticated()
        .anyExchange().denyAll());
```

Rules are evaluated in order. Place specific rules before general rules so `orders.*` does not match requests before reaching `orders.create`. Align how JWT claims convert into authorities; for example, a `scope` claim may map to `SCOPE_`-prefixed authorities, whereas `hasRole("ADMIN")` checks `ROLE_ADMIN` by default.

Route authorization is insufficient for protecting resources by tenant or owner. For example, two users may both have `ORDER_READ`, yet user A must not read user B's orders. The service must retrieve the authenticated principal and verify permissions on the actual `orderId`.

## 10. Which Model Should You Choose?

| Criterion | SETUP | Per Request | Combined |
| --- | --- | --- | --- |
| Identity scope | Entire connection | Single request | Service/connection and user/request |
| Single connection serving multiple users | Unsuitable if only setup identity exists | Suitable | Suitable |
| Authentication cost | Lower after connection opens | Authenticated per request | Both connection and request |
| Changing user between requests | Not natural | Yes | Yes |
| Controlling which services can connect | Yes | Not directly | Yes |
| Examples | Mobile app, dedicated device | Multi-user gateway | Gateway calling internal services |

Questions to guide the decision:

1. Can a single connection be used by multiple end users?
2. Can the identity change while the connection stays open?
3. Does the server need to verify the service/gateway identity before accepting the connection?
4. When a token expires or is revoked, should the system drop the connection or only reject subsequent requests?
5. Is auditing required to know the exact user who executed each operation?

If the answer to the first question is yes, do not rely solely on the identity at `SETUP`. If you need to constrain both the service opening the connection and the user executing requests, choose the combined model.

## 11. Token Expiration, Revocation, and Connection Lifecycle

Authentication at `SETUP` happens once when opening the connection. Subsequent token expiration does not automatically mean Spring Security will re-authenticate setup credentials on every request. If policy requires an expired setup token to terminate the session, the application must manage session lifetime, close the connection, or force the client to reconnect with fresh credentials.

With per-request authentication, the JWT is validated when the request carrying the token is processed. An expired token fails that request, while other streams on the same connection can continue if policy and connection state permit.

When using the combined model:

- Track the lifetime of service credentials at `SETUP` and the connection lifecycle.
- Validate user tokens on every request.
- When service credentials are revoked, close or replace the connection per policy.
- When a user token expires, refresh only that user's credentials; there is no need to rotate the service identity if the connection remains valid.
- Upon logout, session revocation, or permission changes, enforce explicit revocation policies instead of assuming all connection contexts update automatically.

For offline JWT validation, revocation before `exp` may not be noticed immediately without a denylist, introspection, or additional checks. Consider short token lifetimes, bounded caches, and session termination strategies.

## 12. Protecting Credentials on the Transport and in Logs

Authentication metadata is data transmitted over the connection. Enable TLS for TCP or WSS for WebSocket when credentials traverse networks that are not fully trusted.

- Never write bearer tokens, usernames/passwords, or raw authentication metadata to logs.
- Never place tokens in routes, URLs, or query parameters.
- Never share a mutable token holder across concurrent user requests.
- Limit metadata size and reject malformed credentials.
- Use explicitly configured JWT issuers, audiences, signature algorithms, and lifetimes.
- Verify resource permissions on the server; never trust roles or tenant IDs self-asserted by the client in data.
- Never use TLS as a substitute for authentication/authorization; TLS protects the transport channel, while Spring Security determines identity and permissions.

## 13. Testing Authentication at SETUP and Per Request

Tests should cover valid credentials, invalid credentials, and boundaries between users on a shared connection.

| Case | Expected Result |
| --- | --- |
| Valid SETUP token with `ROLE_SETUP` | Connection accepted |
| Invalid SETUP token | Connection rejected |
| Missing SETUP credentials when required by policy | Session cannot be established |
| Valid request JWT | Request authenticated and proceeds to authorization |
| Expired or invalidly signed request token | Corresponding stream/request rejected |
| Users A and B share a requester | Each request authenticated by its own token, no principal mix-up |
| User lacks route authority | Request rejected even though token is valid |
| User has role but does not own resource | Service rejects at resource permission check |
| Valid SETUP service credentials, invalid user credentials | Connection stays open per policy; invalid request rejected |
| Token revoked or logged out | Connection closure / request rejection matches chosen policy |

An integration test should create a shared requester, send two requests with two different JWTs, and confirm each response/authorization matches the right user. Then send an invalid token and verify only that request is rejected without corrupting the security context of other requests.

For SETUP tests, test connecting with tokens that have and lack the `ROLE_SETUP` authority. For combined tests, the service token only holds setup permission while the user token holds business permissions. Verify that an end user cannot open a new connection using only a user token if policy requires `ROLE_SETUP`.

## 14. Implementation Checklist

- [ ] Determine whether a connection is dedicated to one user or shared by multiple users.
- [ ] Choose SETUP, per-request, or combined authentication based on the connection sharing model.
- [ ] Use authentication metadata extensions supported by Spring Security.
- [ ] Configure `@EnableRSocketSecurity`, `PayloadSocketAcceptorInterceptor`, and the appropriate JWT decoder or Simple Authentication.
- [ ] Ensure the interceptor is attached to the RSocket server; verify Spring Boot auto-configuration.
- [ ] Write authorization rules for SETUP, routes, and remaining requests ordered from specific to general.
- [ ] If combined, separate authorities for the connecting service and the requesting user.
- [ ] Do not share mutable authentication state across concurrent requests.
- [ ] Define handling for token expiration, logout, revocation, and reconnect.
- [ ] Enable TLS/WSS and do not log credentials.
- [ ] Test SETUP rejection, request rejection, multiple users on one connection, and resource permissions.

Authentication at `SETUP` fits connections with a single stable identity. Per-request authentication fits multiplexed connections shared by multiple users. Combining both controls both the service opening the connection and the end user performing operations. Choose based on real identity boundaries, then apply route and resource authorization to fully protect the RSocket application.

## References

- [Spring Security — RSocket Security](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
- [Spring Security — `RSocketSecurity`](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/rsocket/RSocketSecurity.html)
- [Spring Security — `BearerTokenMetadata`](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/rsocket/metadata/BearerTokenMetadata.html)
- [RSocket Protocol — Authentication Metadata Extension](https://github.com/rsocket/rsocket/blob/master/Extensions/Authentication.md)