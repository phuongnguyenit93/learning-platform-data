# Testing Rejected Connections and Out-of-Scope Message Access

## Learning Objectives

In Spring Security, protecting the HTTP handshake is only the first layer of a WebSocket application. Once the socket upgrades successfully, clients also send STOMP frames such as `CONNECT`, `SUBSCRIBE`, `SEND`, and `DISCONNECT`. A logged-in user might still try to subscribe to another team's events, send commands to resources they do not own, or spoof system notifications. This lesson guides designing **negative tests** to confirm those behaviors are genuinely blocked.

After this lesson, learners can:

- Distinguish rejections at the **HTTP handshake**, **STOMP CONNECT**, and **per-message authorization**.
- Build a test matrix for `SUBSCRIBE` and `SEND`, including cross-project/cross-user access cases.
- Write unit tests for `AuthorizationManager<Message<?>>` and integration tests using a real WebSocket/STOMP client.
- Verify both **not receiving data** and **no business side effects occurring**, avoiding false conclusions just because the client sees an error or timeout.

The example scope is a Spring Boot app using **Spring MVC/Servlet, Spring Security, and Spring Messaging STOMP**. WebFlux has its own `WebSocketHandler` model; do not assume Servlet STOMP's `@EnableWebSocketSecurity` and `MessageMatcherDelegatingAuthorizationManager` configuration applies verbatim to WebFlux.

## 1. Understanding the Three Blocking Points

Suppose a project management app has two projects `alpha` and `beta`. User `alice` belongs to `alpha` but not `beta`; `bob` belongs to `beta`. The app has these destinations:

| Path | Meaning | Who Is Allowed? |
| --- | --- | --- |
| `GET /ws` with `Upgrade: websocket` | Handshake creating the WebSocket connection | Users with a valid HTTP session; allowed Origin |
| STOMP `CONNECT` | Initializes protocol session on the socket | Valid principal and valid STOMP CSRF token when required by protection layer |
| `SUBSCRIBE /topic/projects/{projectId}/events` | Receives project events | Only members with read permission on that project |
| `SEND /app/projects/{projectId}/commands` | Sends business commands to `@MessageMapping` | Only users with write permission on that project |
| `SUBSCRIBE /user/queue/notifications` | Receives notifications bound to current user | Authenticated user |
| `SEND /topic/projects/{projectId}/events` | Attempts sending directly to broker to spoof events | No client permitted |

Overview flow:

```mermaid
flowchart TD
    A[Client opens WebSocket] --> B{Valid HTTP handshake?}
    B -- No --> C[HTTP rejects or redirects to login page]
    B -- Yes --> D[Socket upgrades successfully]
    D --> E{Valid STOMP CONNECT?}
    E -- No --> F[No STOMP session accepted]
    E -- Yes --> G[Client sends SUBSCRIBE or SEND]
    G --> H{Authorized for frame type and destination?}
    H -- No --> I[Block message and record failure]
    H -- Yes --> J[Deliver to broker or business handler]
```

**An HTTP `101 Switching Protocols` does not prove STOMP CONNECT was accepted.** Conversely, a successful STOMP `CONNECTED` does not mean the client may `SUBSCRIBE` to all `/topic/**` or `SEND` to all `/app/**`.

Spring Security enforces message authorization primarily on the **client inbound channel**. For messages traveling from server/broker out to clients, do not assume the inbound filter continues filtering per recipient. Therefore, checking permissions right at `SUBSCRIBE` and allowing only the server to publish to broker destinations are two critical controls.

## 2. Creating a Testable Policy

The example below uses Spring Security's `AuthorizationManager` style, fitting modern Spring Security branches (5.8+, 6.x, and 7.x; verify matcher changes when upgrading versions). `{projectId}` is a variable extracted from the destination. `ProjectPermissionService` is a business service querying permissions from a trusted data store, never taking permissions from client-declared payloads.

```java
import java.util.function.BiPredicate;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.Message;
import org.springframework.messaging.simp.SimpMessageType;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.config.annotation.web.socket.EnableWebSocketSecurity;
import org.springframework.security.messaging.access.intercept.MessageAuthorizationContext;
import org.springframework.security.messaging.access.intercept.MessageMatcherDelegatingAuthorizationManager;

interface ProjectPermissionService {
    boolean canRead(String username, String projectId);
    boolean canWrite(String username, String projectId);
}

@Configuration
@EnableWebSocketSecurity
class MessageSecurityConfig {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
            MessageMatcherDelegatingAuthorizationManager.Builder messages,
            ProjectPermissionService permissions) {

        messages
            // CONNECT/DISCONNECT/UNSUBSCRIBE... have no destination:
            .nullDestMatcher().authenticated()

            // Allow subscribing only to the current principal's queue.
            .simpSubscribeDestMatchers("/user/queue/notifications")
                .authenticated()

            // A logged-in user still must have project read permission.
            .simpSubscribeDestMatchers("/topic/projects/{projectId}/events")
                .access(projectPermission(permissions::canRead))

            // Clients may SEND to handler only with project write permission.
            .simpMessageDestMatchers("/app/projects/{projectId}/commands")
                .access(projectPermission(permissions::canWrite))

            // Prevent clients from writing directly to /topic, /queue, or unknown destinations...
            .simpTypeMatchers(SimpMessageType.MESSAGE, SimpMessageType.SUBSCRIBE)
                .denyAll()
            .anyMessage().denyAll();

        return messages.build();
    }

    private static AuthorizationManager<MessageAuthorizationContext<?>> projectPermission(
            BiPredicate<String, String> policy) {

        return (authenticationSupplier, context) -> {
            Authentication authentication = authenticationSupplier.get();
            String projectId = context.getVariables().get("projectId");

            boolean granted = authentication != null
                    && authentication.isAuthenticated()
                    && !(authentication instanceof AnonymousAuthenticationToken)
                    && projectId != null
                    && policy.test(authentication.getName(), projectId);

            return new AuthorizationDecision(granted);
        };
    }
}
```

An accompanying STOMP broker configuration can declare `registry.enableSimpleBroker("/topic", "/queue")`, `registry.setApplicationDestinationPrefixes("/app")`, and `registry.addEndpoint("/ws")`. The HTTP security chain must also enforce authentication on `/ws` and related SockJS URLs if SockJS is used. Origin configuration should restrict to trusted frontend sources; `Origin` alone does not replace authentication and authorization because non-browser clients can craft headers themselves.

Matcher order matters: specific rules go first, `denyAll()` last. Use `simpSubscribeDestMatchers` for subscription channels and `simpMessageDestMatchers` for client-sent commands; overly broad `simpDestMatchers("/topic/**").authenticated()` can accidentally permit direct `SEND` to the broker too. When per-project permissions apply, generic `authenticated()` is insufficient to guarantee data isolation.

In the handler, keep validating command content and the real resource: a client could send to `/app/projects/alpha/commands` yet stuff `projectId=beta` into the JSON. Example:

```java
@MessageMapping("/projects/{projectId}/commands")
public void onCommand(@DestinationVariable String projectId,
                      @Payload ProjectCommand command,
                      Principal principal) {
    if (!projectId.equals(command.projectId()) ||
            !permissions.canWrite(principal.getName(), projectId)) {
        throw new AccessDeniedException("Project is not writable");
    }
    commandService.execute(projectId, command);
}
```

This is an additional business verification layer. Only let the handler execute after validating inputs and ensuring the payload object belongs to the exact project in the destination.

## 3. Rejection Test Matrix

Prepare at least two accounts with different permissions, two projects with distinguishable data, and one unauthenticated account. Each negative case should use its own connection because the server may close the connection immediately upon rejecting a frame.

| Code | Precondition and Action | Mandatory Verification |
| --- | --- | --- |
| H1 | No cookie/credentials, open WebSocket `/ws` | Handshake does not upgrade; no STOMP session |
| H2 | Logged in yet disallowed `Origin` | Handshake rejected if server restricts Origin |
| C1 | HTTP handshake allowed yet STOMP `CONNECT` lacks CSRF token | Never receives `CONNECTED`; server logs rejected STOMP connection |
| C2 | Replace CSRF with fake token or another session's token | Never receives `CONNECTED`; no usable session created |
| S1 | `alice` `SUBSCRIBE /topic/projects/alpha/events` | Accepted and receives `alpha` events (positive control) |
| S2 | `alice` `SUBSCRIBE /topic/projects/beta/events` | Rejected; **receives no** `beta` events |
| S3 | `alice` `SUBSCRIBE /user/bob/queue/notifications` | Rejected; **receives no** notifications of `bob` |
| S4 | `alice` `SUBSCRIBE /topic/projects/unknown/events` | Rejected by ACL, even when project does not exist |
| S5 | `alice` `SUBSCRIBE /topic/unlisted` or lookalike destination | Rejected by default rule |
| M1 | `alice` `SEND /topic/projects/alpha/events` | Blocked; cannot spoof server announcements |
| M2 | `alice` `SEND /app/projects/beta/commands` | Blocked; does not modify `beta` state |
| M3 | `alice` `SEND /app/projects/alpha/commands` yet JSON has `projectId=beta` | Handler rejects; does not modify `beta` |
| R1 | Revoke `alice`'s access to `alpha`, then reconnect/resubscribe | New permissions take effect; `SUBSCRIBE` rejected |

For apps using JWT in STOMP `CONNECT`, add cases for missing, expired, invalid-signature JWTs, and header-principal mismatches. Merely sending `Authorization` in STOMP headers **does not automatically** make Spring Security authenticate the token via HTTP mechanisms; if the architecture authenticates at the STOMP layer, a `ChannelInterceptor` must be registered in proper order to verify and attach the principal before authorization. Cases relying on HTTP/cookie sessions from the handshake must preserve the same cookie when fetching the CSRF token and when connecting.

## 4. Unit Tests: Catching Policy Mistakes Before Starting the Server

Testing `AuthorizationManager<Message<?>>` directly is fast and deterministic, especially for per-`projectId` authorization logic. This is a **message policy test**; it does not yet replace testing the HTTP handshake, STOMP CONNECT authentication, or real broker routing.

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.messaging.Message;
import org.springframework.messaging.simp.SimpMessageHeaderAccessor;
import org.springframework.messaging.simp.SimpMessageType;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.messaging.access.intercept.MessageMatcherDelegatingAuthorizationManager;

import static org.assertj.core.api.Assertions.assertThat;

class MessageSecurityConfigTest {

    private final Authentication alice = new UsernamePasswordAuthenticationToken(
            "alice", "n/a", List.of(new SimpleGrantedAuthority("ROLE_MEMBER")));

    private final ProjectPermissionService permissions = new ProjectPermissionService() {
        @Override
        public boolean canRead(String username, String projectId) {
            return "alice".equals(username) && "alpha".equals(projectId);
        }

        @Override
        public boolean canWrite(String username, String projectId) {
            return "alice".equals(username) && "alpha".equals(projectId);
        }
    };

    private final AuthorizationManager<Message<?>> manager =
            new MessageSecurityConfig().messageAuthorizationManager(
                    MessageMatcherDelegatingAuthorizationManager.builder(), permissions);

    private boolean granted(SimpMessageType type, String destination, Authentication user) {
        SimpMessageHeaderAccessor headers = SimpMessageHeaderAccessor.create(type);
        headers.setDestination(destination);
        Message<byte[]> message = MessageBuilder.createMessage(new byte[0],
                headers.getMessageHeaders());

        var result = manager.authorize(() -> user, message);
        // Null is not treated as granted; anyMessage().denyAll() is the final block.
        return result != null && result.isGranted();
    }

    @Test
    void subscribeChiDuocProjectCoQuyen() {
        assertThat(granted(SimpMessageType.SUBSCRIBE,
                "/topic/projects/alpha/events", alice)).isTrue();
        assertThat(granted(SimpMessageType.SUBSCRIBE,
                "/topic/projects/beta/events", alice)).isFalse();
        assertThat(granted(SimpMessageType.SUBSCRIBE,
                "/topic/projects/unknown/events", alice)).isFalse();
    }

    @Test
    void khongDuocDocQueueCuaNguoiKhacHoacDestinationLa() {
        assertThat(granted(SimpMessageType.SUBSCRIBE,
                "/user/queue/notifications", alice)).isTrue();
        assertThat(granted(SimpMessageType.SUBSCRIBE,
                "/user/bob/queue/notifications", alice)).isFalse();
        assertThat(granted(SimpMessageType.SUBSCRIBE,
                "/topic/unlisted", alice)).isFalse();
    }

    @Test
    void khongDuocGiaMaoBrokerVaGhiProjectKhac() {
        assertThat(granted(SimpMessageType.MESSAGE,
                "/topic/projects/alpha/events", alice)).isFalse();
        assertThat(granted(SimpMessageType.MESSAGE,
                "/app/projects/beta/commands", alice)).isFalse();
        assertThat(granted(SimpMessageType.MESSAGE,
                "/app/projects/alpha/commands", alice)).isTrue();
    }

    @Test
    void nguoiChuaXacThucKhongDuocSubscribe() {
        assertThat(granted(SimpMessageType.SUBSCRIBE,
                "/topic/projects/alpha/events", null)).isFalse();
    }
}
```

The `null` case here simulates a missing principal during message checks; real `CONNECT` tests must cover CSRF, sessions, and Spring Security interceptors. You can expand the suite with read-only permissions (`SUBSCRIBE` allowed yet `SEND` blocked), special characters in project names, case sensitivity, spoofed prefixes (`/topic/projects/alpha/events/extra`), and changing ACL data. Do not rely on `@WithMockUser` alone to claim a real handshake or STOMP session is protected.

## 5. Integration Test: Verifying Rejection at the Handshake

Testing the HTTP handshake requires starting a real HTTP server (`@SpringBootTest(webEnvironment = RANDOM_PORT)` or equivalent test environment), where `SecurityFilterChain` requires authentication for `/ws`. Open a real WebSocket via `StandardWebSocketClient` to confirm an anonymous client **cannot upgrade the connection**:

```java
import java.net.URI;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.handler.TextWebSocketHandler;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HandshakeDeniedIT {

    @LocalServerPort int port;

    @Test
    void anonymousCannotUpgradeSocket() {
        var client = new StandardWebSocketClient();
        var handshake = client.execute(
                new TextWebSocketHandler() {},
                new WebSocketHttpHeaders(),
                URI.create("ws://localhost:" + port + "/ws"));

        assertThatThrownBy(() -> handshake.get(5, TimeUnit.SECONDS))
                .isInstanceOf(ExecutionException.class);
    }
}
```

This is a test skeleton for an app that configured `/ws` and requires HTTP-layer authentication. In practice, also inspect the **inner exception cause**, server logs, and HTTP status (`401`, `403`, or `302` redirect to login depending on config). Avoid having tests pass falsely due to wrong URLs, unstarted servers, TLS errors, or network failures. For Origin rejection, set `Origin` to a disallowed domain and prove the same endpoint accepts a valid Origin. `MockMvc` is very useful for testing `SecurityFilterChain` yet does not perform a full WebSocket upgrade itself; never rely on a mock HTTP test alone to conclude STOMP is safe.

## 6. Integration Test: STOMP CONNECT, SUBSCRIBE, and SEND

`WebSocketStompClient` lets you pass **HTTP handshake headers** and **STOMP CONNECT headers** separately. This distinction must be maintained in tests when using login cookies, CSRF, and custom tokens:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.http.HttpHeaders;
import org.springframework.messaging.simp.stomp.StompHeaders;
import org.springframework.messaging.simp.stomp.StompSession;
import org.springframework.messaging.simp.stomp.StompSessionHandlerAdapter;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.messaging.WebSocketStompClient;

// sessionCookie, csrfHeaderName, and csrfToken are values obtained from
// the login + GET /csrf flow of the SAME HTTP session in the test fixture.
WebSocketHttpHeaders handshakeHeaders = new WebSocketHttpHeaders();
handshakeHeaders.add(HttpHeaders.COOKIE, sessionCookie);

StompHeaders connectHeaders = new StompHeaders();
connectHeaders.add(csrfHeaderName, csrfToken);

WebSocketStompClient client = new WebSocketStompClient(
        new StandardWebSocketClient());
try {
    StompSession session = client.connectAsync(
            "ws://localhost:" + port + "/ws",
            handshakeHeaders,
            connectHeaders,
            new StompSessionHandlerAdapter() {}).get(5, TimeUnit.SECONDS);

    // From here test SUBSCRIBE/SEND on the CONNECTED STOMP session.
    // Use a separate session for each negative case.
    session.disconnect();
} finally {
    client.stop();
}
```

`/csrf` is only an example endpoint securely supplying tokens to an authenticated frontend; never expose another session's token. On SockJS, some transports use HTTP `POST`: test the corresponding HTTP CSRF as well while still requiring STOMP `CONNECT` tokens per active policy. Never disable CSRF app-wide just to get tests passing.

Message testing flow with a real client:

1. **Positive control:** `alice` logs in, fetches the right CSRF token, connects, and receives STOMP `CONNECTED`; sends `SUBSCRIBE /topic/projects/alpha/events`, awaits processing confirmation if the broker supports receipts; server publishes an event with a unique `testId` and the client receives that exact `testId`.
2. **Out-of-scope attempt:** open an independent STOMP session with the same `alice` account, send `SUBSCRIBE /topic/projects/beta/events`, and register a `StompSessionHandler` to capture `ERROR` frames, transport errors, or socket closure. Server publishes `beta`'s `testId`; verify the client receives no payload while the server logs the denial decision.
3. **Event-source spoofing attempt:** on a fresh session, send `SEND /topic/projects/alpha/events` with a distinct marker. Observe authorization decision logs and prove other valid subscribers do not receive the spoofed marker.
4. **Unauthorized write attempt:** send `SEND /app/projects/beta/commands` using `alice`'s account; check records/database/audit and broadcast notifications, confirming zero updates to `beta`.
5. **Payload tampering attempt:** send to `alpha`'s destination while the payload points to `beta`; verify the handler rejects regardless of the destination check passing.
6. **Missing CSRF attempt:** keep the valid cookie yet omit the token or pass a random token in `StompHeaders`; verify `CONNECTED` never appears and server denial evidence exists.

STOMP has a `receipt` mechanism for `SEND`/`SUBSCRIBE`, yet how the broker handles and responds when permission is denied depends on configuration. Some systems emit an `ERROR` frame, while others close the transport or log an exception and drop the message. **Do not hardcode negative tests to one specific `ERROR` frame or HTTP status** unless the implementation commits to that behavior. Tests need a finite timeout plus a server-side signal (authorization denied, subscription never created, or zero side effects). “No message received within 1 second” alone could simply be a transport glitch or the test failing to emit the event.

To reduce test flakiness, use `CountDownLatch`, `CompletableFuture`, or a client handler queue; generate a distinct `testId` per run and wait for the positive control to receive before evaluating the negative case. If the server returns `ERROR` and closes the socket, open a fresh connection for the next case. With an external broker relay, confirm publishing and subscriptions are ready before emitting test messages; never rely on fixed sleep durations.

## 7. Mistakes Commonly Missed by Test Suites

| Mistake | Why It Is Dangerous | How to Add Test Coverage |
| --- | --- | --- |
| Testing only handshake, skipping `SUBSCRIBE` | Valid users can still read another project's topics | Two users/two projects, try guessing topic names |
| Using only role `USER` on `/topic/**` | Every user with that role reads out-of-scope resources | Check membership against the real destination |
| Allowing clients to `SEND` directly to `/topic/**` | Clients spoof system announcements | Send marker to broker prefix, assert never broadcast |
| Checking only path, ignoring payload | Handler may update another project via body ID | Send valid destination with unauthorized ID in body |
| Using CSRF token from another session | Test does not mirror real browser/session and can fail for wrong reasons | Attach the same cookie across token fetch and connect |
| Treating `101` as STOMP logged in | Handshake and `CONNECT` are two different stages | Track `CONNECTED`, `ERROR` frames, and session state |
| Treating timeout as sole proof | Timeouts can also stem from dropped network or slow broker | Combine server denial signal, positive control, and zero side effects |
| Checking `SUBSCRIBE` only at start | Permissions can be revoked while subscription stays alive | Test ACL changes, reconnects, and session/subscription revocation |

Additionally, test destination variants with extra `/` slashes, case sensitivity, wildcard patterns, encoded characters, lookalike routes, and unregistered commands. Under multi-tenancy, derive all scope metadata from server authentication and permission stores. Never infer privileges from STOMP `login`/`passcode` headers, client-declared project names, or JSON bodies.

## 8. Security Testing Completion Criteria

A meaningful test suite for WebSocket/STOMP features must show:

- HTTP handshakes are properly rejected when unauthenticated or violating Origin rules; clients cannot upgrade sockets.
- STOMP CONNECT lacking valid CSRF/identity never produces a connected STOMP session.
- Users can read/write valid projects per their permissions and **cannot** read/write other projects.
- Broker destinations never receive client-spoofed data; other users' queues cannot be eavesdropped on.
- Rejections are confirmed by server-side observations and business outcomes in addition to client symptoms.
- All negative cases have positive controls, finite timeouts, and isolated test data; tests pass deterministically on reruns.

In operations, you can monitor denial counts by frame type and normalized destination, while avoiding logging CSRF tokens, session cookies, JWTs, or sensitive payloads. When project permissions change, define clearly whether the system proactively cancels existing subscriptions or re-checks on the next connect/subscribe; tests must reflect that exact commitment.

## References

- [Spring Security Reference — WebSocket Security](https://docs.spring.io/spring-security/reference/servlet/integrations/websocket.html): inbound message protection model, STOMP `CONNECT`, CSRF, destination matchers.
- [Spring Framework Reference — STOMP Client](https://docs.spring.io/spring-framework/reference/web/websocket/stomp/client.html): `WebSocketStompClient`, session handlers, and receipts.
- [Spring Security API — `MessageMatcherDelegatingAuthorizationManager`](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/messaging/access/intercept/MessageMatcherDelegatingAuthorizationManager.html): builder API and message authorization.
