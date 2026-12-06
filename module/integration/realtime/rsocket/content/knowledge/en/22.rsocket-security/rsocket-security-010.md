# Handling Token Expiration, Permission Revocation, and Active Connections

An RSocket connection can outlive the access token used to open it. Consequently, succeeding at authentication during `SETUP` does not mean the token remains valid for the entire lifetime of the connection. Similarly, an already open stream can keep running after a user's permissions change, because authorization is typically evaluated when a request starts rather than on every subsequent payload in the stream.

To handle token expiration and permission revocation properly, you must define the scope at which identity is authenticated, when tokens are checked, and what happens to connections or streams opened before permissions changed. This lesson focuses on Spring Security RSocket, JWTs, revocation checks, and actively terminating ongoing interactions.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish authentication at `SETUP` from per-request authentication.
- Explain why an expired token does not automatically close an open RSocket connection.
- Configure JWT authentication and authorization for RSocket with Spring Security.
- Send bearer tokens in setup metadata or request metadata.
- Handle token expiration, refresh, and revocation using `jti`, denylists, or permission versions.
- Re-check current permissions instead of trusting stale role claims inside a JWT.
- Track active connections and streams to terminate them when required.
- Design failure policies for unreachable revocation stores, race conditions, and security tests.

## 1. The Problem: Token Lifecycles and Connection Lifecycles Differ

Access tokens are usually short-lived, whereas RSocket connections are designed to stay open long-term and multiplex many requests. These two lifecycles do not synchronize automatically.

For example:

- 09:00: the client opens an RSocket connection with a JWT expiring at 09:15.
- 09:10: the client opens a request-stream and receives continuous data.
- 09:15: the JWT expires.
- 09:20: the stream can still remain active if the server only authenticated the token at `SETUP` or only checked authorization when the stream started.
- 09:22: an administrator revokes the user's permissions.

If the system lacks re-checking and interaction termination policies, the connection can remain active after token expiration or permission revocation.

Separate three concepts:

| Concept | Question to Answer |
|---|---|
| Authentication | Is the token valid and who does it represent at check time? |
| Authorization | Is that principal currently permitted to access this route/resource? |
| Connection/session lifecycle | Which connections and streams should continue, be restricted, or be closed? |

A valid token does not automatically grant permission for every route. Conversely, revoking a permission does not automatically close sockets unless the application implements connection termination logic.

## 2. Authentication at SETUP vs. Per Request

Spring Security RSocket supports authenticating at connection setup, per request, or both.

| Model | Where Credentials Are Sent | Suitable When | Limitations |
|---|---|---|---|
| Authentication at `SETUP` | `SETUP` frame metadata | One connection represents a single user or device | Token checked at session open; not automatically re-checked on expiry |
| Per-request authentication | Individual request metadata | One connection is shared by multiple users or request identities | New requests authenticate separately; open streams need re-check/termination |
| Combining both | Service credentials at `SETUP`, user token per request | Backend uses shared connections yet needs service and user auth | Must clearly define which principal governs each decision |

Spring Security notes that when a connection is shared among multiple users, credentials should be sent per request so authorization relies on the identity of the user executing that request. A combined model can require `SETUP` authority for the connecting service, then authenticate each user via request metadata. In such setups, the service principal should not be granted `devices.read` scopes; that prevents a missing user token from accidentally using the service's permissions to invoke user routes.

### Per-Request Authentication Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    participant A as Spring Security
    C->>S: SETUP (service credential)
    S->>A: Authenticate setup
    A-->>S: Service principal
    C->>S: REQUEST (route + user bearer token)
    S->>A: Authenticate JWT
    A->>A: Check signature, exp, issuer, claims
    A-->>S: User Authentication
    S->>A: Authorize route/resource
    A-->>S: Allow or deny
    S-->>C: Response or stream
~~~

With request-stream and request-channel, the initial request carries metadata for authentication and authorization. Subsequent payloads in the same interaction do not automatically trigger a new authorization check.

## 3. Configuring JWT Authentication and Route Authorization

Spring Security provides `RSocketSecurity` to configure payload authentication and authorization. For JWT, the `jwt(...)` DSL uses `ReactiveJwtDecoder` to verify tokens. A decoder configured with a trusted issuer is required.

Example configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.rsocket.EnableRSocketSecurity;
import org.springframework.security.config.annotation.rsocket.RSocketSecurity;
import org.springframework.security.config.Customizer;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoders;
import org.springframework.security.rsocket.core.PayloadSocketAcceptorInterceptor;

@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfiguration {

    @Bean
    ReactiveJwtDecoder issuerJwtDecoder() {
        return ReactiveJwtDecoders.fromIssuerLocation(
                "https://identity.example.com");
    }

    @Bean
    PayloadSocketAcceptorInterceptor rsocketSecurity(
            RSocketSecurity rsocket) {

        rsocket
            .authorizePayload(authorize -> authorize
                .setup().hasRole("SERVICE")
                .route("devices.admin.*").hasRole("ADMIN")
                .route("devices.private.*").hasAuthority("SCOPE_devices.read")
                .anyRequest().authenticated()
                .anyExchange().denyAll()
            )
            .jwt(Customizer.withDefaults());

        return rsocket.build();
    }
}
~~~

In this example:

- `issuerJwtDecoder()` loads key and issuer configuration from the identity provider.
- `.jwt(...)` enables bearer token metadata support.
- `.setup().hasRole("SERVICE")` requires the connecting principal to hold role `SERVICE`.
- Route `devices.admin.*` requires role `ADMIN`.
- Route `devices.private.*` requires scope `devices.read` mapped to authority `SCOPE_devices.read`; remaining requests require an authenticated principal.
- `.anyExchange().denyAll()` denies unmatched exchanges, including payloads without authentication metadata if no explicit rule covers them.

Rules are evaluated in order; the first matching rule applies. Place specific rules before general rules. `ReactiveJwtDecoder` must verify signatures and required claims such as `iss`, `exp`, and `nbf`; if the application requires checking `aud`, configure an appropriate audience validator.

In Spring Boot with matching RSocket Security dependencies, auto-configuration registers `SecuritySocketAcceptorInterceptor` on the server. Without auto-configuration, attach this interceptor to the server socket acceptor manually. Do not register it twice when Boot already auto-configures it.

## 4. Sending Bearer Tokens at SETUP

In a one-connection-per-principal model, the client can send the token in setup metadata. Spring Security uses the RSocket Authentication Metadata Extension MIME type.

~~~java
import io.rsocket.metadata.WellKnownMimeType;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;
import reactor.core.publisher.Mono;

MimeType authMimeType = MimeTypeUtils.parseMimeType(
        WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

BearerTokenMetadata token = new BearerTokenMetadata(accessToken);

Mono<RSocketRequester> requesterMono = RSocketRequester.builder()
        .setupMetadata(token, authMimeType)
        .connectTcp("rsocket.internal", 7000);
~~~

The server validates the token while processing `SETUP`. If the token is already expired when opening the connection, authentication fails and the connection is not established per security policy.

However, if the token was valid at `SETUP` and expires later, passing the `exp` timestamp does not automatically emit a connection-close frame. The server needs a session TTL policy, re-authentication, or active connection closure upon expiry.

Never use one user's setup token to represent multiple different users over the same connection. If the connection is shared by a backend service, use service credentials at `SETUP` and pass user tokens on each request.

## 5. Sending Bearer Tokens Per Request

For shared connections, the client can send the user's token in each request's metadata:

~~~java
import io.rsocket.metadata.WellKnownMimeType;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;
import reactor.core.publisher.Mono;

private static final MimeType AUTH_MIME_TYPE = MimeTypeUtils.parseMimeType(
        WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString());

public Mono<DeviceStatus> findStatus(
        RSocketRequester requester,
        String accessToken,
        String deviceId) {

    return requester
            .route("devices.private.status")
            .metadata(new BearerTokenMetadata(accessToken), AUTH_MIME_TYPE)
            .data(new DeviceStatusQuery(deviceId))
            .retrieveMono(DeviceStatus.class);
}
~~~

On each method invocation, the client passes the current token. Once the access token refreshes, the next request can use the new token without creating a new connection just because the user token changed.

`BearerTokenMetadata` represents a bearer token in the authentication metadata extension. Use the exact `MESSAGE_RSOCKET_AUTHENTICATION` MIME type and compatible Spring Security versions on client and server.

Tokens must never appear in logs, metric tags, or tracing baggage. In production environments, protect the transport with TLS; authentication metadata does not encrypt wire data by itself.

## 6. Expired Tokens: What Happens to New Requests?

The JWT decoder checks token expiration when the token is verified. If `exp` has passed or the token is not yet valid per `nbf`, authentication fails. With per-request authentication, subsequent requests sending the old token are rejected.

| Scenario | Expected Outcome |
|---|---|
| Token already expired before `SETUP` | Authenticated connection is not established |
| Token valid at `SETUP`, expires later | Connection can stay open without a session-expiry policy |
| Request-level token expires before a new request | New request rejected by authentication |
| Request-level token expires while a stream is running | Running stream can continue without a re-check mechanism |
| Client sends new token after refresh | New request can authenticate with the fresh token |
| Client keeps sending old token after refresh | New request rejected once old token is invalid |

An expired access token does not inherently invalidate the transport connection. The JWT decoder runs only when the authentication interceptor processes credentials; if a connection authenticated once at `SETUP` and has no re-authentication step, the server does not run the decoder on a timer for that connection.

### Refresh Tokens and Reconnects

Refresh tokens are used with the identity provider to obtain fresh access tokens. Never send refresh tokens to the RSocket server as bearer credentials. Keep refresh tokens inside a secure identity component, exchange them for a new access token, and then:

- With request-level auth: send the new access token in the metadata of subsequent requests.
- With setup-level auth: open a new connection/session with the new access token, per the application's reconnect policy.
- With running streams: decide whether to let the stream finish naturally, require reopening the stream with the fresh token, or cancel and resubscribe.

Do not retry indefinitely with an expired access token. When the server returns an authentication error, the client must refresh via the identity provider; if refresh fails, prompt the user to re-authenticate or end the session.

## 7. JWTs and Token Revocation

JWTs are typically validated locally using signatures and claims. Without server-side state, an issued JWT remains acceptable until `exp`, even if the user logged out or an administrator wanted to revoke it early.

To support early revocation, the application needs server-side state or online checks. Common approaches:

| Approach | Data Checked | Characteristics |
|---|---|---|
| Denylist by `jti` | Unique ID of each token | Revokes a specific token |
| Token/session version | Current token version of the user | Bulk-revokes old tokens for a principal |
| Account/session status | Account or session status | Locks accounts or ends all sessions |
| OAuth2 token introspection | Token status at authorization server | Knows if token is still active; adds latency and service dependency |
| Short access token TTL | `exp` | Limits exposure window without immediate revocation |

Denylists should store `jti` rather than raw tokens. Entry TTLs can expire at the token's expiration timestamp to avoid retaining data longer than needed. When permissions are revoked, emit invalidation events so caches and connection registries update quickly.

If using JWTs without `jti`, a token hash can serve as the denylist key, factoring in overhead and retention policy. Never write plaintext tokens to logs or databases merely for lookup.

## 8. Integrating Revocation Checks into ReactiveJwtDecoder

One implementation wraps the signature/claim decoder with an asynchronous denylist lookup. `TokenRevocationStore` is an application-defined interface, e.g., querying Redis or a central store. When adopting this pattern, replace the earlier `issuerJwtDecoder` bean with the `jwtDecoder` bean below so Spring Security has one primary `ReactiveJwtDecoder`.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoders;
import reactor.core.publisher.Mono;

interface TokenRevocationStore {
    Mono<Boolean> isRevoked(String tokenId);
}

@Configuration
public class RevocationJwtDecoderConfiguration {

    @Bean
    ReactiveJwtDecoder jwtDecoder(
            TokenRevocationStore revocationStore) {

        ReactiveJwtDecoder issuerDecoder =
                ReactiveJwtDecoders.fromIssuerLocation(
                        "https://identity.example.com");

        return token -> issuerDecoder.decode(token)
                .flatMap(jwt -> {
                    String tokenId = jwt.getId();

                    if (tokenId == null || tokenId.isBlank()) {
                        return Mono.error(
                                new BadJwtException("JWT must contain jti"));
                    }

                    return revocationStore.isRevoked(tokenId)
                            .flatMap(revoked -> revoked
                                    ? Mono.error(new BadJwtException("JWT revoked"))
                                    : Mono.just(jwt));
                });
    }
}
~~~

This example assumes tokens include a `jti` claim and `TokenRevocationStore.isRevoked(jti)` returns `Mono<Boolean>`. The underlying decoder still verifies signatures and standard claims; the wrapper simply adds a revocation check.

The store must always emit `true` or `false`; never return `Mono.empty()`, as the decoder would then fail to produce a verified JWT result. Store access errors must follow the chosen fail-open or fail-closed policy.

If the revocation store becomes unreachable, decide between fail-closed and fail-open. For sensitive routes, fail-closed is normally safer: if status cannot be verified, do not grant access. If choosing fail-open for low-risk routes, cap cache duration and emit clear metrics/alerts. Never silently treat Redis or introspection errors as valid tokens.

## 9. Revoking Permissions Differs from Revoking Tokens

A token can remain valid in signature and expiration while the user has lost a specific permission. For instance, a user may still read telemetry while losing device control rights.

If roles/permissions are read exclusively from JWT claims, stale permissions can remain usable until the token expires or is revoked. Three options exist:

1. Issue a new access token with updated claims and revoke the old token.
2. Check current permissions in an authorization manager on each request.
3. Compare a permission-version claim in the JWT against the current version stored on the server.

Example using a custom access rule to check current permissions:

~~~java
rsocket.authorizePayload(authorize -> authorize
    .route("devices.control.{deviceId}")
        .access((authentication, context) ->
                devicePermissionService.canControl(
                        authentication,
                        context.getVariables().get("deviceId")))
    .anyRequest().authenticated()
    .anyExchange().denyAll()
);
~~~

This snippet illustrates a custom `ReactiveAuthorizationManager`; context signatures and route variable retrieval must match your Spring Security version. Checking current permissions on new requests applies changes faster than relying on stale role claims.

Another approach adds an `authz_ver` claim to tokens. When an admin updates permissions, increment the version on the user record. Requests succeed only if the JWT's version matches the current version. This invalidates all tokens carrying stale permissions without storing individual token IDs, though it still requires looking up or caching the current version.

## 10. Why Running Streams Are Not Automatically Revoked

Spring Security RSocket authorization executes on requests carrying metadata. With request-stream, metadata appears when the request starts; subsequent payloads in the stream are not new requests and do not automatically re-run authorization rules.

This means:

- New requests after token expiration may be denied.
- A request-stream opened prior to expiration can keep running.
- Revoked permissions do not automatically signal already open streams.
- If immediate revocation is needed, the application must track subscriptions and actively terminate them.

This is a critical distinction between checking authorization at request start versus enforcing it continuously over a stream's lifetime.

### Binding Streams to Principals and Sessions

When a stream opens, store the minimal metadata needed to terminate the right stream when required:

- Subject or principal ID.
- `jti` or token/session version.
- Internal connection/session ID.
- Route and resource ID.
- Token expiration timestamp.
- Stream cancellation handle or revocation signal.

Never store raw access tokens in the registry. A registry can map `jti` or principal IDs to active session/stream handles.

## 11. Terminating Streams on Token Expiration or Permission Revocation

For long-lived streams, combine the expiration timestamp with a publisher emitting revocation signals. The example below uses `takeUntilOther` to terminate the stream when a revocation signal fires:

`tokenExpiresAt` must be taken from the verified JWT's `exp` claim, never directly from a client-supplied payload.

~~~java
public Flux<DeviceReading> streamReadings(
        String deviceId,
        String subject,
        String tokenId,
        Instant tokenExpiresAt) {

    Mono<Void> tokenExpired = Mono.delay(
            Duration.between(Instant.now(), tokenExpiresAt).isNegative()
                    ? Duration.ZERO
                    : Duration.between(Instant.now(), tokenExpiresAt))
            .then();

    Mono<Void> revoked = revocationEvents
            .whenPrincipalRevoked(subject);
    Mono<Void> tokenRevoked = revocationEvents
            .whenTokenRevoked(tokenId);

    return readingService.stream(deviceId)
            .takeUntilOther(Mono.firstWithSignal(
                    tokenExpired, revoked, tokenRevoked));
}
~~~

This example shows three stop signals: token expiration, principal revocation, and specific token revocation. `whenPrincipalRevoked` and `whenTokenRevoked` are illustrative application APIs returning publishers that complete upon a revocation event. In production code, account for clock skew, cancellation, and how stream termination is signaled. If the client should receive a terminal error instead of a normal completion, emit a domain error from the stop signal.

When a single principal holds multiple tokens, track both token ID and principal. Revoking one `jti` should stop only streams tied to that token; locking an account or revoking all sessions should stop every stream belonging to that principal.

### Closing the Entire Connection

If a token was authenticated at `SETUP` and represents a single principal, policy may require closing the entire connection when the token expires or is revoked. To do this, the server needs a connection/session registry and a handle able to close the connection from the server side.

When a revocation event arrives:

1. Look up sessions by `jti`, principal, or session ID.
2. Prevent new requests from being accepted on those sessions.
3. Cancel running streams or send terminal errors per policy.
4. Close the connection if the `SETUP` identity is no longer valid.
5. Remove the session from the registry and release resources.

Which close API to call depends on whether the application uses raw `RSocket`, server-side Spring `RSocketRequester`, or a custom connection manager. Never assume removing an entry from a registry automatically closes the transport.

## 12. Race Window Between Permission Checks and Opening Streams

A race condition can occur:

1. The request is authenticated and authorized.
2. An admin revokes permissions.
3. The stream finishes registering in the registry after the revocation event.
4. The stream continues running because it missed the revocation signal.

To prevent missed revocations:

- Register the stream handle immediately after authorization succeeds.
- After registering, re-check revocation/version status before emitting the first item.
- Use an ordered store or version/epoch to detect revocation events that arrived before stream registration.
- During revocation, mark the principal/session status as revoked first, then emit cancellation signals.
- Clean up the registry when the stream completes, errors, or cancels.

In distributed systems, one node may receive revocation events slightly later than another. If immediate revocation is critical, use guaranteed event delivery, shared state, or direct status lookups on sensitive requests. Local caches need short TTLs and invalidation mechanisms.

## 13. Client Handling of Expired Tokens and Refresh

Clients must distinguish authentication errors from network or business errors. A typical handling flow:

~~~mermaid
flowchart TD
    A[RSocket Request] --> B{Authentication succeeded?}
    B -->|Yes| C[Execute request]
    B -->|Token expired| D[Refresh access token]
    D --> E{Refresh succeeded?}
    E -->|Yes| F[Send new request with new token]
    E -->|No| G[End session and require login]
    B -->|Revoked / disabled| H[Do not retry with old token]
    H --> I[Log out or request re-authorization]
    C --> J{Connection or stream still valid?}
    J -->|Yes| K[Continue]
    J -->|Terminated by server| L[Reopen interaction per policy]
~~~

With request-level auth, the client can keep its shared requester and attach the fresh token to the next request's metadata. With setup-level auth, the client may have to create a new connection because identity was bound at session start.

Do not blindly retry every `AccessDeniedException`. An error caused by token expiration can be resolved via refresh; an error caused by a revoked token or locked user requires stopping retries and prompting for re-login/re-authorization. For requests with side effects, retry only with idempotency keys or reconciliation state.

## 14. Caching Policy and Availability

Checking revocation on every request provides fast reaction but can add load to Redis, databases, or identity providers. Caching reduces load yet creates a lag window between revocation and when all nodes observe the new state.

| Policy | Advantage | Risk |
|---|---|---|
| Store lookup per request | Revocation takes effect quickly | Higher latency and store dependency |
| Short-lived active status cache | Fewer store lookups | Stale window during TTL |
| Push invalidation events to all nodes | Fast updates once events arrive | Requires delivery guarantees, retries, and offline-node handling |
| Short token TTL | Limits stale token validity window | Not immediate revocation and increases refresh frequency |

For sensitive data or device control commands, prefer checking current state or caches with reliable invalidation. For lower-risk telemetry, short TTLs may be acceptable if explicitly documented in the threat model.

## 15. Testing Token Expiry, Revocation, and Active Streams

An integration test suite should test each layer independently:

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Token expired before `SETUP` | Send JWT with `exp` in the past | `SETUP` authentication fails |
| Token expires after `SETUP` | Open connection with valid token, advance past `exp` | Connection does not auto-close without a session-expiry policy |
| Request-level token expired | Send new request with old token after `exp` | Request rejected by authentication |
| Token refresh succeeds | Next request carries fresh JWT | New request authenticates |
| Token with denylisted `jti` | Mark ID revoked then send request | Authentication fails |
| Route permission revoked | Update permission store or `authz_ver` | New request rejected by authorization |
| Stream opened before revocation | Open stream, emit revocation event | Stream completes/errors per policy |
| Connection identity revoked | Open session with setup token then revoke | Registry closes connection and stops streams |
| Revocation store unreachable | Trigger Redis/introspection timeout | Fail-open/fail-closed behavior matches policy |
| Race during revocation | Emit revocation concurrently with opening stream | No new stream continues once revoked state takes effect |
| Logout | Revoke token/session then send next request | Old token/session rejected |

Use mocked clocks or short-lived test JWTs to test expiration without waiting long wall-clock durations. For streams, use `StepVerifier` and test publishers to trigger revocation signals and confirm streams terminate properly.

## 16. Logging, Metrics, and Auditing

Monitor:

- Expired tokens rejected by route and client type.
- Revoked tokens and denied requests.
- Active connections per principal/session.
- Streams terminated due to expiry or permission changes.
- Revocation event propagation lag across nodes.
- Revocation store errors or timeouts.
- Successful/failed token refreshes on the client.
- Elapsed time from revocation to stream/connection termination.

Audit logs should capture subject, hashed `jti` or non-sensitive ID, route, authorization decision, termination reason, and timestamp. Never log bearer tokens, refresh tokens, passwords, or full authentication metadata.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Authenticating JWT only at `SETUP` for long-lived connections | Token expires while connection remains active | Use per-request auth or session-expiry policy |
| Assuming stateless JWTs revoke automatically | Logged-out tokens remain valid until `exp` | Denylist, token version, or introspection |
| Checking authorization only at stream start | Streams continue after permissions are revoked | Monitor and cancel streams via revocation signals |
| Updating roles in DB while trusting stale claims | Old JWTs still carry removed roles | Re-check permissions or compare `authz` version |
| Using raw tokens as registry keys | Credential exposure and management issues | Use `jti`, subject, and session ID |
| Caching active tokens too long | Revocation takes effect slowly | Short TTLs and push invalidation |
| Failing open on revocation store errors without policy | Sensitive requests may be wrongly authorized | Fail-closed for high-risk operations |
| Deleting session registry entry without closing connection | Connections/streams stay alive | Invoke actual close/cancel on underlying resources |
| Unsynchronized revoke and stream registration | New streams can slip through race | Register then re-check; use versions/epochs |
| Retrying revoked tokens | Wasted load and possible duplicate side effects | Stop retries; refresh or re-authorize |

## 18. Implementation Checklist

- [ ] Explicitly choose `SETUP`, per-request, or combined authentication.
- [ ] Connections shared across multiple users must carry credentials on every request.
- [ ] JWT decoder verifies signature, issuer, expiration, and audience as required.
- [ ] Route authorization has explicit rules and appropriate default-deny.
- [ ] Token revocation strategy exists using `jti`, token version, or introspection.
- [ ] Permission changes are re-checked on new requests.
- [ ] Long-lived streams have TTLs or revocation signals for termination.
- [ ] Revoked connection identities have a registry and close policy.
- [ ] Revocation store has timeouts, cache TTLs, and a fail-open/fail-closed policy.
- [ ] Race between revocation and stream registration is handled.
- [ ] Clients refresh tokens appropriately and do not retry revoked tokens.
- [ ] Metrics, audits, and integration tests cover expiry/revocation/active streams.

## Conclusion

Tokens, permissions, and connections have separate lifecycles. Expired JWTs are detected when a token is verified; if authentication runs only at `SETUP`, open connections do not close automatically when the clock passes `exp`. For shared connections, per-request token authentication ensures new requests reflect the latest validation decision, though already open streams still need dedicated TTLs or revocation signals because authorization does not automatically re-run on each payload. To revoke early, add `jti` denylists, token versions, or introspection; to revoke permissions, check current permissions; and to stop active sessions, maintain a registry with explicit cancel/close policies.

## References

- [Spring Security Reference – RSocket Security](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
- [Spring Security API – RSocketSecurity](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/rsocket/RSocketSecurity.html)
- [Spring Security – Reactive JWT Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html)
- [RSocket Protocol](https://rsocket.io/about/protocol/)