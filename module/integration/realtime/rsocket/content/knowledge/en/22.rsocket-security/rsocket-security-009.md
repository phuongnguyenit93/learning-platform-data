# Propagating Identity When Multiple Users Share a Service Connection

In microservice architectures, a web application or API gateway can open a single RSocket connection to a backend service and reuse that connection to serve multiple end users. A shared connection reduces socket counts and session setup overhead, but introduces an important security requirement: the server must know which user a given request is being executed on behalf of.

You cannot place a single user's identity in the `SETUP` frame and reuse that identity for all requests if multiple users share the connection. `SETUP` is connection-scoped; user identity must be sent and authenticated per request. RSocket allows carrying tokens in each interaction's metadata, and Spring Security can verify that token to build a dedicated `Authentication` for the request.

This lesson builds a two-layer model: authenticating the service when opening the connection if needed, then passing each user's access token in the metadata of each request. The server uses the verified principal to enforce permissions and access the right user's data.

## 1. The Multi-User Problem on a Shared Connection

Suppose a web application receives requests from Alice and Bob. Instead of each user opening a separate RSocket connection to the Order Service, the web application maintains a single shared `RSocketRequester`. Requests from Alice and Bob are multiplexed across that same session.

~~~mermaid
flowchart TD
    A[Alice] --> GW[Web application / API gateway]
    B[Bob] --> GW
    GW -->|One shared RSocket connection| RS[Order Service]
    RS --> AUTH[Spring Security authenticates each request]
    AUTH --> SVC[Business service]
    SVC --> DA[Alice's data scope]
    SVC --> DB[Bob's data scope]
~~~

If the gateway sends Alice's access token in `SETUP`, the connection carries Alice's identity at the session level. When Bob sends a request over the same requester, the server may continue seeing Alice as the connection's identity. This is a design flaw that can lead to cross-user data leakage.

In a shared-connection model:

- The application/gateway identity can be authenticated once at `SETUP` to restrict who may open a session.
- End-user identity is sent in the metadata of each request.
- The server authenticates the request token and uses the corresponding `Authentication` when checking permissions.
- Never store a single `userId` or `Principal` in connection state and reuse it across all users.

## 2. Distinguishing SETUP Metadata and Request Metadata

RSocket has metadata at two scopes that must be distinguished:

| Metadata Location | Scope | Used For |
|---|---|---|
| `SETUP` metadata | Entire connection | Calling service identity, permission to open session, client info, or connection configuration |
| Request metadata | Single interaction/stream | Identity of the user making the request, route, and security data tied to the request |

`SETUP` is sent when establishing a new RSocket session. Metadata in this frame fits the identity of the component owning the connection, such as a gateway or service account.

Request metadata is sent with the frame initiating each interaction, such as `REQUEST_RESPONSE`, `REQUEST_STREAM`, `REQUEST_CHANNEL`, or `REQUEST_FNF`. One request can carry Alice's token, and the next request on the same connection can carry Bob's token. Both requests are still authenticated independently.

In Spring, request metadata is typically encoded as composite metadata containing multiple entries, such as route and authentication information. The authentication MIME type used for tokens must match the extension configured in Spring Security.

## 3. Per-Request Identity Processing Flow

~~~mermaid
sequenceDiagram
    participant U1 as Alice
    participant U2 as Bob
    participant G as Gateway
    participant S as RSocket service
    U1->>G: HTTP request with Alice's access token
    U2->>G: HTTP request with Bob's access token
    Note over G,S: Gateway maintains one RSocket connection
    G->>S: SETUP metadata: service token (if needed)
    G->>S: REQUEST profile.me + Alice auth metadata
    S->>S: Authenticate Alice's token
    S-->>G: Alice's response
    G->>S: REQUEST profile.me + Bob auth metadata
    S->>S: Authenticate Bob's token
    S-->>G: Bob's response
~~~

The gateway obtains the access token from each HTTP request's authentication context, then attaches that token to the metadata of the exact RSocket interaction. Tokens must never be held in a mutable variable shared across the entire requester.

The server checks signature, issuer, audience, expiration, and permissions of the token. When handling the request, the handler uses the authenticated principal to determine which data to access. A `userId` value inside the payload may serve as a business parameter, but must never replace the verified identity.

## 4. Configuring Spring Security for RSocket

Spring Security supports JWT authentication in RSocket via the Bearer Token Authentication Metadata Extension. When enabling `jwt` in `RSocketSecurity`, Spring configures converters to read bearer tokens from metadata and authenticate them with `ReactiveJwtDecoder`.

Server configuration example:

Required dependencies include RSocket server, Spring Security, and OAuth 2.0 Resource Server for JWT verification:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rsocket'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
~~~

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.rsocket.EnableRSocketSecurity;
import org.springframework.security.config.annotation.rsocket.RSocketSecurity;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoders;
import org.springframework.security.rsocket.core.PayloadSocketAcceptorInterceptor;

@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfig {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
        RSocketSecurity rsocket
    ) {
        rsocket
            .authorizePayload(authorize -> authorize
                .setup().hasAuthority("SCOPE_rsocket.connect")
                .route("profile.me").hasAuthority("SCOPE_profile.read")
                .anyRequest().authenticated()
                .anyExchange().permitAll()
            )
            .jwt(Customizer.withDefaults());

        return rsocket.build();
    }

    @Bean
    ReactiveJwtDecoder jwtDecoder() {
        return ReactiveJwtDecoders.fromIssuerLocation(
            "https://identity.example.com"
        );
    }
}
~~~

In this example:

- The service token sent in `SETUP` must hold authority `SCOPE_rsocket.connect` to be allowed to open a session.
- The user token sent in requests to `profile.me` must hold authority `SCOPE_profile.read`.
- Other requests require an authenticated caller.
- `ReactiveJwtDecoder` fetches key and issuer metadata from the Identity Provider; replace the example URL with the real issuer.

`SCOPE_...` authorities are mapped by Spring from JWT `scope` or `scp` claims by default. If your system uses custom claims or authority conventions, configure an appropriate converter. Verify dependencies and APIs for your project's Spring Security version, as DSL structure can change across releases.

With Spring Boot's RSocket Security auto-configuration, the security interceptor is integrated into the RSocket server when matching dependencies are present. If creating an RSocket server manually outside auto-configuration, register `SecuritySocketAcceptorInterceptor` with the server's `SocketAcceptor`.

## 5. Sending Each User's Token in Request Metadata

The client must use RSocket Bearer Token Authentication's MIME type. In Spring Security, the MIME type value comes from `WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION`.

~~~java
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;
import io.rsocket.metadata.WellKnownMimeType;

public final class RSocketAuthMetadata {

    private RSocketAuthMetadata() {
    }

    public static final MimeType AUTHENTICATION_MIME_TYPE =
        MimeTypeUtils.parseMimeType(
            WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION.getString()
        );
}
~~~

The following snippets assume the constant `AUTHENTICATION_MIME_TYPE` is statically imported from `RSocketAuthMetadata`.

Suppose `sharedRequester` is an `RSocketRequester` built once and reused for requests to the service. Each call receives the current user's token:

~~~java
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;

public class ProfileClient {

    private final RSocketRequester sharedRequester;

    public ProfileClient(RSocketRequester sharedRequester) {
        this.sharedRequester = sharedRequester;
    }

    public Mono<ProfileDto> findMyProfile(String userAccessToken) {
        return sharedRequester
            .route("profile.me")
            .metadata(userAccessToken, AUTHENTICATION_MIME_TYPE)
            .retrieveMono(ProfileDto.class);
    }
}
~~~

The critical point is that metadata is attached to each call's `RequestSpec`. The shared `RSocketRequester` does not mutate its identity when Alice or Bob sends requests. Obtain `userAccessToken` from the current request's security context after the gateway has authenticated the user.

In newer Spring Framework versions, the builder may provide the requester via `tcp(...)` or `webSocket(...)`. In older versions, connection methods may be `connectTcp(...)` or `connectWebSocket(...)` returning `Mono<RSocketRequester>`. That API difference does not alter the core principle: the user token must be set via `metadata(...)` on each individual request.

## 6. Authenticating Service Identity at SETUP and User Identity Per Request

A system may need to verify both identities:

1. Is the gateway service permitted to open a connection to the RSocket server?
2. Which end user is requesting the specific operation and what permissions do they have?

In that case, the gateway can send a service token in `SETUP`:

~~~java
RSocketRequester sharedRequester = RSocketRequester.builder()
    .setupMetadata(
        serviceAccessToken,
        AUTHENTICATION_MIME_TYPE
    )
    .tcp("rsocket.internal", 7000);
~~~

Then each request still carries the user's token:

~~~java
Mono<ProfileDto> aliceProfile =
    sharedRequester.route("profile.me")
        .metadata(aliceAccessToken, AUTHENTICATION_MIME_TYPE)
        .retrieveMono(ProfileDto.class);

Mono<ProfileDto> bobProfile =
    sharedRequester.route("profile.me")
        .metadata(bobAccessToken, AUTHENTICATION_MIME_TYPE)
        .retrieveMono(ProfileDto.class);
~~~

The service token and user token serve different purposes. The service token only proves the gateway component is allowed to open a session. It does not replace the user token and must not be used as Alice's or Bob's identity when accessing user data.

If the architecture does not need separate authentication of the connecting application, omit `setupMetadata(...)` and require authentication only per request. Conversely, if a connection serves only a single user and is never shared, `SETUP`-level authentication may fit. Choose authentication scope based on actual connection ownership.

## 7. Retrieving the Authenticated Identity in Handlers

After Spring Security authenticates request metadata, the handler should rely on the verified principal to identify the user. For example:

~~~java
import java.security.Principal;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class ProfileController {

    private final ProfileService profileService;

    public ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @MessageMapping("profile.me")
    public Mono<ProfileDto> currentUser(Principal principal) {
        return profileService.findBySubject(principal.getName());
    }
}
~~~

`Principal` here is the identity attached to the request as verified by Spring Security. The handler does not accept a client-declared `userId` and trust it blindly. If an API needs to read another user's profile, explicit routes and authorization rules—such as checking scopes or administrative relationships—must be enforced.

For multi-tenant systems, the tenant should be derived from verified claims or checked via server-side policy. Never allow clients to switch tenants simply by sending a `tenantId` field in the payload.

## 8. Preventing User Identity Leakage Across Requests

A common bug is storing the current user in a field on a bean or session object bound to the connection:

~~~java
// Avoid: one shared requester, but currentUserId is overwritten across requests.
class SharedConnectionState {
    private String currentUserId;
}
~~~

When Alice and Bob send concurrent requests, one request can overwrite `currentUserId` while the other is still executing. As a result, one user's data may be processed under another user's identity.

Safe practices:

- Never store `userId`, `Authentication`, or the current access token in shared mutable fields of a requester, singleton controller, or connection registry.
- Never attach an individual user's token to `SETUP` metadata of a connection serving multiple users.
- Send tokens in each request's metadata and let Spring Security create a per-interaction `SecurityContext`.
- Use `Principal`/`Authentication` inside the request processing pipeline instead of self-managed `ThreadLocal` variables.
- If passing context across asynchronous tasks, use Reactor Context / Spring Security-supported propagation rather than copying identity into global variables.
- Isolate data by verified subject and tenant in the service/repository layer.

RSocket multiplexes multiple streams over one connection. Requests can interleave or run concurrently, so any user-bound state must remain scoped to that request or reactive context.

## 9. Handling Token Expiration and Identity Changes

Tokens can expire while the RSocket connection remains active. This does not necessarily require closing the connection or recreating the requester. Subsequent requests can simply send a fresh token in metadata:

~~~java
Mono<ProfileDto> refreshAndFindProfile(
    String refreshedUserAccessToken
) {
    return sharedRequester
        .route("profile.me")
        .metadata(
            refreshedUserAccessToken,
            AUTHENTICATION_MIME_TYPE
        )
        .retrieveMono(ProfileDto.class);
}
~~~

If a token is expired or invalid, the server rejects that specific request. The gateway can request a refresh token or perform token exchange per Identity Provider policy, then send the next request with the new token.

Do not automatically retry a 401/unauthorized request using the same expired token. Distinguish authentication errors, authorization errors, network errors, and business errors. When a user logs out or a session is revoked, the gateway must stop sending requests on their behalf and clear the token from the user's context.

If the gateway forwards user tokens to downstream services, the token must carry an audience valid for the receiving service. Never forward an access token scoped exclusively for another API. In some systems, token exchange or an on-behalf-of flow is more appropriate than forwarding the client's raw token directly.

## 10. Protecting Metadata and Identity Data

Bearer tokens are credentials. Any component able to read metadata on the wire may be able to use that token while it remains valid. Therefore:

- Use TLS for TCP transport or WSS for WebSocket across untrusted networks.
- Never log access tokens, refresh tokens, or full authentication metadata.
- Never put tokens in routes, query strings, or data payloads exposed to business handlers.
- Restrict token permissions and audience to the exact target services.
- Use short-lived tokens with proper revocation/refresh mechanisms.
- Never treat a service token as authority to impersonate any user unless an explicit delegation policy exists.

Authentication metadata must be processed by the security interceptor layer. Do not manually parse tokens inside controllers to determine identity when Spring Security is already used; doing so risks creating two inconsistent authentication paths.

## 11. Testing Against Cross-User Identity Leakage

The most important test is firing concurrent requests for two users over the exact same `RSocketRequester` and confirming each receives only their respective principal's data.

Client-level example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<ProfileDto> alice = profileClient.findMyProfile(aliceToken);
Mono<ProfileDto> bob = profileClient.findMyProfile(bobToken);

StepVerifier.create(Mono.zip(alice, bob))
    .assertNext(pair -> {
        assertEquals("alice", pair.getT1().subject());
        assertEquals("bob", pair.getT2().subject());
    })
    .verifyComplete();
~~~

In integration tests, create two JWTs with different subjects and scopes, then send concurrent requests over the same requester. Beyond success paths, verify:

1. Requests lacking authentication metadata are rejected.
2. Tokens with bad signatures, issuers, or audiences are rejected.
3. Expired tokens cannot call authenticated routes.
4. Valid tokens missing required scopes are barred from restricted routes.
5. Alice cannot read Bob's data by altering `userId` in the payload.
6. Concurrent requests from Alice and Bob never mix up principals or tenants.
7. A valid service token can open `SETUP`, yet cannot replace user tokens on requests.
8. A refreshed token works on an already open connection if session and security policies allow.

Log the authenticated subject, route, authorization outcome, and correlation ID in security logs. Never log raw tokens. Metrics can count rejected requests by reason without exposing credentials.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Putting a user token in `SETUP` on a shared requester | Every request may carry the opener's identity | Pass user tokens in per-request metadata |
| Trusting `userId` in payloads | Users can impersonate others | Use verified `Principal`/`Authentication` |
| Storing `currentUserId` in a singleton field | Concurrent requests overwrite identities | Keep identity in request security context |
| Sharing a service token for all users | Loss of end-user attribution and individual permissions | Use token delegation or per-request user tokens |
| Sending tokens with wrong audience | Service receives tokens not intended for it | Validate `aud` or use token exchange |
| Skipping scope checks on routes | Authenticated users can invoke unauthorized actions | Declare `authorizePayload` rules by route/authority |
| Logging full metadata | Credentials may leak into logs | Mask or exclude tokens from logs |

## 13. Rules for Choosing Identity Scope

Start by asking who owns the RSocket connection:

- If each connection belongs to a single user, authenticate the user at `SETUP` and use that identity for the session.
- If a service/gateway shares a connection across multiple users, authenticate the service at `SETUP` if needed and pass user identity on each request.
- If both layers are required, use a service token with connection-opening permission and user tokens with separate business permissions; the server must check both connection rules and request rules.

No single identity-propagation model fits every architecture. The right boundary matches what the credential represents: connection-owner credentials belong in `SETUP`, while interacting-user credentials belong in request metadata.

## 14. Conclusion

When multiple users share one RSocket connection to a backend service, a fixed user principal cannot be used for the entire session. Send each user's token in the authentication metadata of every request so Spring Security can authenticate and establish the right identity per interaction.

You can add a service token in `SETUP` to control which component may open the connection. Handlers then rely on the verified `Principal` to access data and enforce subject/tenant permissions. Avoid mutable user state at the connection level, protect tokens with TLS, and test concurrent requests to ensure zero identity leakage across users.