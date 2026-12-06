# Authorizing by Route, Interaction Type, and Caller Permissions

An RSocket connection can carry many requests and concurrent streams. Therefore, authenticating a connection once is not enough to decide that every operation over that connection is allowed. A user may be permitted to read device status without being allowed to send control commands; a service may be allowed to open a request-stream without being allowed to open a request-channel; a user may view their own profile without reading someone else's profile.

Spring Security supports RSocket authorization per payload exchange. Applications can enforce checks at `SETUP`, by route, by interaction type such as request-response/request-stream/request-channel, and by the principal's permissions. For permissions on specific resources, such as device ownership or tenant membership, additional checks are needed at the service layer once the business target is resolved.

## 1. Authentication and Authorization Answer Different Questions

- **Authentication:** who is the caller? For example, user `alice`, service `telemetry-gateway`, or device `device-42`.
- **Authorization:** what is that caller allowed to do? For example, `DEVICE_READ`, `DEVICE_CONTROL`, `TELEMETRY_STREAM`, or `CHAT_CHANNEL`.

Authentication produces an `Authentication` containing the principal and authorities. Authorization uses this information alongside the route, exchange type, and business data to decide whether to allow or deny.

| Information | Typical Source | Used to Decide |
|---|---|---|
| Principal | JWT, credentials, or identity provider | Who the caller is |
| Authority/scope | Verified claims or user details | Which operations they can perform |
| Route | Routing metadata | Which function is being invoked |
| Interaction type | `PayloadExchangeType` | Whether opening a request-response, stream, channel, or sending a subsequent payload |
| Resource ownership | Database/domain service | Whether the caller has access to this exact resource |

Never take `userId`, `role`, or `tenantId` from the data payload and trust it directly. Client-sent values are merely input data. The server must derive identity and permissions from `Authentication`, then verify resource access against authoritative data sources.

## 2. Authenticate at SETUP or Per Request?

Spring Security RSocket supports authenticating at connection setup, per request, or both.

**Authenticating at SETUP** fits when a connection represents a single user or device. For example, a mobile app opens a dedicated connection for a signed-in user. The server authenticates credentials in setup metadata and binds the principal to that session.

**Per-request authentication** fits when a connection is shared among multiple callers. For example, a backend gateway opens one RSocket connection to a downstream service while forwarding requests for many different web users. Each request must carry the corresponding user's credentials so downstream authorization does not mistake all requests for the same service identity.

**Combining both layers** is useful when the server needs to verify both the connecting application and the end user. Credentials at SETUP prove the client service is allowed to open the connection; credentials on the request identify the end user and their permissions for the specific operation.

```mermaid
sequenceDiagram
    participant G as Gateway
    participant S as RSocket Server
    G->>S: SETUP + service credential
    S->>S: Authenticate service and connection permission
    Note over G,S: One connection can be shared
    G->>S: REQUEST_RESPONSE + user Alice credential
    S->>S: Authenticate Alice and check route/resource
    S-->>G: Response for Alice
    G->>S: REQUEST_STREAM + user Bob credential
    S->>S: Authenticate Bob and check stream permission
    S-->>G: Payloads of Bob's stream
```

Do not assume the principal at SETUP always represents each individual user if the connection is shared. Clearly design connection identity versus request identity.

## 3. Enabling Spring Security for RSocket

In Spring Boot, add the Spring Security dependencies compatible with the reactive stack and enable `@EnableRSocketSecurity`. Example JWT configuration:

```java
@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfiguration {

    @Bean
    ReactiveJwtDecoder jwtDecoder() {
        return ReactiveJwtDecoders.fromIssuerLocation(
            "https://identity.example.com/issuer");
    }

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
            RSocketSecurity rsocket) {

        rsocket
            .authorizePayload(authorize -> authorize
                .setup().hasAuthority("RSC_CONNECT")
                .anyRequest().authenticated()
                .anyExchange().denyAll()
            )
            .jwt(Customizer.withDefaults());

        return rsocket.build();
    }
}
```

`ReactiveJwtDecoder` verifies JWTs against the issuer. `.jwt(...)` configures the converter that authenticates bearer tokens in RSocket metadata. Authority `RSC_CONNECT` illustrates a connection-opening permission; the issuer must grant the corresponding claim/authority and the application must map claims to `GrantedAuthority` consistently.

When using Spring Boot with matching dependencies and auto-configuration, Spring Boot registers the security interceptor on the RSocket server. If building an RSocket server outside auto-configuration, attach `SecuritySocketAcceptorInterceptor` to the server using `RSocketServerCustomizer` per your version's documentation.

In production environments, never use `User.withDefaultPasswordEncoder()` as a real account store. In-memory user examples are only suitable for demonstrations or tests. Use an identity provider, reactive user store, or appropriate `ReactiveAuthenticationManager`.

## 4. Sending Credentials from RSocketRequester

With JWT bearer metadata, the client can send a token at setup:

```java
MimeType authMimeType = MimeTypeUtils.parseMimeType(
    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

BearerTokenMetadata token = new BearerTokenMetadata(accessToken);

Mono<RSocketRequester> requester = RSocketRequester.builder()
    .setupMetadata(token, authMimeType)
    .connectTcp(host, port);
```

Or send credentials per request over a shared connection:

```java
Mono<DeviceStatus> status = requester
    .route("devices.status")
    .metadata(new BearerTokenMetadata(userAccessToken), authMimeType)
    .data(new DeviceQuery("device-42"))
    .retrieveMono(DeviceStatus.class);
```

Choose the approach matching your designed identity model. If both service identity and user identity are needed, send service credentials at setup and user credentials on each request. Never log tokens, never place tokens in data DTOs, and use TLS to protect credentials in transit.

## 5. Authorization by Route

A route is the operation name in routing metadata, such as `devices.status`, `devices.command`, or `telemetry.watch`. Spring Security lets you apply rules per route:

```java
rsocket.authorizePayload(authorize -> authorize
    .setup().hasAuthority("RSC_CONNECT")
    .route("devices.status").hasAuthority("DEVICE_READ")
    .route("devices.command").hasAuthority("DEVICE_CONTROL")
    .route("telemetry.watch").hasAuthority("TELEMETRY_READ")
    .route("admin.*").hasRole("ADMIN")
    .anyRequest().denyAll()
    .anyExchange().denyAll()
);
```

The example defines distinct permissions for each functional area. `hasRole("ADMIN")` checks the `ROLE_`-prefixed authority `ROLE_ADMIN`; `hasAuthority("DEVICE_READ")` checks the exact specified authority string.

Rules are evaluated in declaration order and only the first matching rule applies. Place specific rules before general rules. If `.anyRequest().authenticated()` appears ahead of route rules, requests match the broad rule and never reach subsequent rules.

Do not use `.anyExchange().permitAll()` as a casual fallback. `anyExchange` can include exchanges lacking routing metadata, continuing channel payloads, and metadata pushes. For protected systems, deny by default and explicitly open truly public exchanges.

## 6. Authorization by Interaction Type

A single route can be invoked with different interaction models if the server allows it. Checking only the route may not distinguish whether a caller is permitted to read a single response or open a long-lived stream or bidirectional channel.

Spring Security provides `PayloadExchange` and `PayloadExchangeType`. `PayloadExchange.getType()` reports the exchange type under evaluation. Important values include:

| `PayloadExchangeType` | Meaning | Typical Required Permission |
|---|---|---|
| `SETUP` | Connection establishment | `RSC_CONNECT` |
| `REQUEST_RESPONSE` | Opening request-response | Read or command execution permission |
| `FIRE_AND_FORGET` | One-way send without response | Publish/submit permission |
| `REQUEST_STREAM` | Opening request-stream | Subscribe/stream permission |
| `REQUEST_CHANNEL` | Opening bidirectional channel | Permission to open channel and send bidirectional data |
| `PAYLOAD` | Subsequent payload in an interaction, e.g., follow-up channel messages | Authentication and continuation message policy |
| `METADATA_PUSH` | Connection-level metadata update | Permission to update session metadata |

Custom matchers can inspect exchange types:

```java
import org.springframework.security.rsocket.api.PayloadExchangeType;

rsocket.authorizePayload(authorize -> authorize
    .matcher(exchange ->
        exchange.getType() == PayloadExchangeType.REQUEST_STREAM)
        .hasAuthority("STREAM_ALLOWED")
    .matcher(exchange ->
        exchange.getType() == PayloadExchangeType.REQUEST_CHANNEL)
        .hasAuthority("CHANNEL_ALLOWED")
    .anyRequest().denyAll()
    .anyExchange().denyAll()
);
```

This applies a server-wide rule by exchange type. If you need to combine route and type so both conditions are enforced, use a route matcher with `.access(...)` and inspect `PayloadExchange.getType()` inside the authorization callback. This prevents a broad type-wide rule from matching early and shadowing route-specific rules.

## 7. Combining Route, Interaction Type, and Authority in One Rule

A policy for `telemetry.watch` may require all of the following simultaneously:

1. Exact route `telemetry.watch`.
2. Interaction must be `REQUEST_STREAM`.
3. Caller must hold authority `TELEMETRY_READ`.

Example using `.route(...).access(...)`:

```java
private Mono<AuthorizationDecision> authorizeTelemetryStream(
        Mono<Authentication> authentication,
        PayloadExchangeAuthorizationContext context) {

    if (context.getExchange().getType()
            != PayloadExchangeType.REQUEST_STREAM) {
        return Mono.just(new AuthorizationDecision(false));
    }

    return authentication.map(auth -> new AuthorizationDecision(
        auth.getAuthorities().stream().anyMatch(authority ->
            authority.getAuthority().equals("TELEMETRY_READ"))
    )).defaultIfEmpty(new AuthorizationDecision(false));
}
```

```java
rsocket.authorizePayload(authorize -> authorize
    .route("telemetry.watch").access(this::authorizeTelemetryStream)
    .anyRequest().denyAll()
    .anyExchange().denyAll()
);
```

The route matcher scopes the rule to `telemetry.watch`; the callback checks interaction type and authority. If a client calls the same route using `REQUEST_RESPONSE` or `REQUEST_CHANNEL`, the callback denies it. This illustrates custom authorization; imports and bean layout should match your project's Spring Security version.

If sharing one route across multiple interaction types, the callback can select authorities based on `exchange.getType()`. However, distinct routes such as `telemetry.latest`, `telemetry.watch`, and `telemetry.publish` usually keep contracts clearer and reduce the risk of accidental over-permissioning.

## 8. Dedicated Permissions per Interaction Model

Treat each interaction as a distinct capability:

| Business Operation | Suggested Route | Interaction | Example Authority |
|---|---|---|---|
| Read current status | `devices.status` | Request-response | `DEVICE_READ` |
| Control device and receive ack | `devices.command` | Request-response | `DEVICE_CONTROL` |
| Send telemetry event | `telemetry.publish` | Fire-and-forget | `TELEMETRY_PUBLISH` |
| Watch continuous data | `telemetry.watch` | Request-stream | `TELEMETRY_STREAM` |
| Exchange continuous commands and replies | `devices.session` | Request-channel | `DEVICE_CHANNEL` |

**Request-response:** verify read or command permission before the service runs. If the response contains user/tenant-scoped data, also verify permissions on the resource.

**Fire-and-forget:** has no business response to confirm results. Permissions must indicate the caller is allowed to publish or submit that command type. If the caller requires server confirmation of acceptance or execution, use request-response and return an operation ID/status.

**Request-stream:** verify stream-opening permission before emitting data. For long-lived streams, also cap stream count, subscription duration, and handle credential expiry or revocation. Never treat initial authentication as permission for a stream to live indefinitely.

**Request-channel:** verify channel-opening permission and permission to send the corresponding message types. Channels carry bidirectional data; beyond the opening `REQUEST_CHANNEL` frame, subsequent payloads can be represented as exchange type `PAYLOAD`. Define rules for continuing payloads and run business-level checks on every message if payloads can carry multiple command types.

## 9. Paying Attention to Continuing Payloads in Request-Channel

A common design mistake is securing only the channel-opening frame and assuming every subsequent payload is covered by the initial route rule. In Spring Security, `anyRequest()` focuses on interaction-opening requests with metadata; continuing payloads may be classified as `PAYLOAD`. Therefore, define an explicit rule for this exchange type.

Example requiring all continuing payloads to be authenticated:

```java
rsocket.authorizePayload(authorize -> authorize
    .route("devices.session").access(this::authorizeDeviceChannel)
    .anyRequest().denyAll()
    .matcher(exchange ->
        exchange.getType() == PayloadExchangeType.PAYLOAD)
        .authenticated()
    .anyExchange().denyAll()
);
```

This rule requires authentication on continuing payloads. It does not automatically verify whether each individual message belongs to the authorized channel, device, or command type. If a channel can carry multiple command types, the handler/service must inspect each message against the principal and established channel state. For fine-grained per-payload authorization, add a `PayloadInterceptor` or domain checks in the message-receiving pipeline.

Do not use `anyExchange().permitAll()` just to make a channel work. That can expose other payloads or metadata exchanges the application never intended to make public.

## 10. Caller Permissions on Specific Resources

Roles or authorities usually answer whether a caller can invoke an operation. They do not answer whether the caller can access the specific device, account, order, or tenant requested.

For example, a user holds `DEVICE_READ` but can only read devices belonging to their tenant. The service must verify ownership after loading the resource:

```java
public Mono<DeviceStatus> getStatus(String deviceId) {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .flatMap(authentication -> deviceRepository.findById(deviceId)
            .switchIfEmpty(Mono.error(
                new DeviceNotFoundException(deviceId)))
            .filterWhen(device -> permissionService.canRead(
                authentication, device))
            .switchIfEmpty(Mono.error(new AccessDeniedException(
                "Caller cannot read this device")))
            .map(deviceMapper::toStatus)
        );
}
```

This example assumes `permissionService.canRead(...)` returns `Mono<Boolean>` and the repository is reactive. It illustrates domain-layer verification after route-level authorization succeeds. In multi-tenant systems, take the tenant/principal from the security context and enforce permissions directly in queries or services; never filter solely by a client-supplied tenant ID.

For sensitive resources, decide whether to distinguish `NOT_FOUND` vs. `FORBIDDEN` or conceal resource existence. Regardless of the choice, never return data prior to checking permissions.

## 11. Ordered Route and Permission Rules

Spring Security evaluates authorization rules in declaration order and applies the first match. A production configuration should list specific rules first, followed by fallbacks:

```java
rsocket.authorizePayload(authorize -> authorize
    .setup().hasAuthority("RSC_CONNECT")
    .route("admin.*").hasRole("ADMIN")
    .route("devices.command").hasAuthority("DEVICE_CONTROL")
    .route("devices.status").hasAuthority("DEVICE_READ")
    .route("telemetry.watch").access(this::authorizeTelemetryStream)
    .matcher(exchange ->
        exchange.getType() == PayloadExchangeType.PAYLOAD)
        .authenticated()
    .anyRequest().denyAll()
    .anyExchange().denyAll()
);
```

When mixing custom matchers and route matchers, check which rule matches first. Do not place an overly broad matcher at the top of the list if it will intercept every exchange of a given type before route-specific rules are evaluated. If multiple conditions are required simultaneously, group them into `.access(...)` as shown in the earlier example.

Deny-by-default ensures newly added handler routes do not accidentally open to all callers if a developer forgets to add a policy. Every public route requires a deliberate decision: public, authenticated, or specific authority.

## 12. Combining Method Security and Business Authorization

Route-level authorization is suited to blocking unauthorized callers early. Method security or service-level authorization protects use cases invoked from multiple entry points.

Reactive method security can be enabled:

```java
@Configuration
@EnableReactiveMethodSecurity
public class MethodSecurityConfiguration {}
```

Then apply `@PreAuthorize` for authority-based conditions:

```java
@PreAuthorize("hasAuthority('DEVICE_CONTROL')")
public Mono<CommandResult> execute(DeviceCommand command) {
    return deviceCommandService.execute(command);
}
```

For complex ownership/tenant logic, a `PermissionService` or policy service is usually clearer than long annotation expressions. Ensure methods are invoked through Spring proxies so method security applies; self-invocation within the same bean bypasses proxy-based advice.

Do not rely solely on route authorization if the same service is also called from HTTP, schedulers, or message consumers. Critical data protection rules belong at the service/domain boundary.

## 13. Protecting Metadata and Identity

RSocket authorization relies heavily on authentication metadata and routing metadata. Treat these values as untrusted network input:

- Verify JWTs: signature, issuer, audience, expiration, and required claims.
- Use TLS for TCP or WebSocket when transmitting credentials and sensitive data.
- Never trust self-asserted `role`, `scope`, `tenantId`, or `userId` in custom metadata unless verified.
- Never write bearer tokens, passwords, or raw authentication metadata to logs.
- Cap metadata sizes and accept only supported MIME types.
- Maintain credential expiration/revocation policies for long-lived connections and streams.
- Separate connecting-service permissions from per-request end-user permissions.

If using connection-scoped authentication, define what happens when a user logs out or loses permissions. Long-lived connections can retain stale security contexts unless the application implements connection closure, credential updates, or per-request re-verification.

## 14. Handling Denials and Safe Responses

When a caller lacks permission, the server should return an authorization error per Spring Security/RSocket conventions. Do not catch `AccessDeniedException` and convert it into a successful response or empty completion, as the client would mistakenly assume the operation succeeded.

Guidelines:

- Use authentication failure for missing, invalid, or expired credentials.
- Use access denied for authenticated callers lacking required authorities.
- Use business rejection for disallowed business states, such as a device under maintenance.
- Never let errors expose tokens, sensitive claims, internal queries, or another tenant's data.
- Record audit events for control commands or sensitive operations, including principal, route, normalized resource ID, and outcome.

With fire-and-forget, clients receive no response payload, so maintain server-side metrics/audits and design retries/idempotency if callers must know whether a command was accepted. Do not use fire-and-forget for operations requiring synchronous permission/result confirmation on the client without a separate status mechanism.

## 15. Testing Authorization

Tests must cover routes, interaction types, and caller/resource checks:

1. No credentials: requests to protected routes are rejected.
2. Valid JWT lacking authority: route is rejected.
3. Caller with `DEVICE_READ`: `devices.status` request-response is permitted.
4. Caller with only `DEVICE_READ`: `devices.command` is rejected.
5. Caller holds route authority but uses wrong interaction type: custom access check denies.
6. Request-stream can only be opened by callers with stream permission.
7. Request-channel is denied if the caller only holds single-read permission.
8. Channel continuing payloads follow the `PAYLOAD` rule and per-message policy.
9. User with general permission accessing another tenant's resource is denied.
10. `SETUP` lacking connection authority is rejected even if requests carry valid routes.
11. Metadata push and routeless exchanges follow the default-deny policy.
12. Specific rules evaluate before fallbacks; new routes are not implicitly public.

Use real RSocket client/server tests to verify the security interceptor, setup metadata, request metadata, routing, and each interaction model. Unit tests for `PermissionService` alone do not prove the interceptor is attached to the server or that rule matchers work over the transport.

## 16. Observability and Auditing

Track metrics and audit events such as:

- Authentication successes/failures by credential type.
- Authorization denials by route, interaction type, and required authority.
- Active requests/channels/streams per normalized principal or tenant.
- Expired token, invalid issuer/audience, and malformed metadata errors.
- Sensitive commands allowed, denied, or blocked by business policy.
- Attempts to access resources outside the caller's ownership.

Never put access tokens, passwords, or personal data in metric labels. Use correlation IDs, log-safe principal IDs, routes, and policy codes for tracing. Audit logs must be sufficient for investigation without storing secrets.

## 17. Design Rules

1. Authenticate callers at `SETUP` when a connection belongs to one principal; authenticate per request when a connection is shared across callers.
2. Use route rules to restrict permission to invoke operations.
3. Use `PayloadExchangeType` when permissions depend on request-response, fire-and-forget, stream, channel, or continuing payloads.
4. Combine route and interaction type in the same custom `.access(...)` when both conditions are required.
5. Remember rules for continuing `PAYLOAD` frames in `request-channel`; do not protect only the opening frame.
6. Check authorities from `Authentication`; never trust client-asserted roles or tenants.
7. Enforce resource permissions at the service/domain boundary.
8. Place specific rules before general rules; default-deny undefined exchanges.
9. Protect credentials and metadata with TLS, validation, and safe logging.
10. Test authentication, routes, interaction types, resource permissions, and matcher order.

RSocket authorization requires viewing three layers together: the route identifies which operation the caller wants, the interaction type identifies how they want to communicate, and `Authentication` plus business policy determine whether they are allowed to perform that action on the specific resource. When these layers are explicitly verified and the default policy is deny, a multiplexed connection can serve realtime requests safely without inadvertently broadening caller privileges.

## References

- [Spring Security — RSocket Security](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
- [PayloadExchange API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/rsocket/api/PayloadExchange.html)
- [PayloadExchangeType API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/rsocket/api/PayloadExchangeType.html)
- [PayloadExchangeAuthorizationContext API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/rsocket/util/matcher/PayloadExchangeAuthorizationContext.html)