# Inbound Messages, Heartbeats, Outbound Messages, and Defining Inactivity

When combining Spring Session with WebSocket/STOMP, a connection can outlive a typical HTTP request. The browser sends the session cookie during the connection handshake; afterward, data is exchanged over WebSocket without resending the cookie in every frame. Therefore, the application needs to distinguish connection activity, STOMP protocol activity, business messages, and HTTP session inactivity time.

Spring Session can track WebSocket connections linked to an HTTP session and update the last-accessed time when messages are received from the client via the corresponding WebSocket integration. This allows a shared session in Redis or JDBC to continue extending when the client genuinely sends data. However, server-sent messages and protocol-level heartbeats do not necessarily count as business activity or refresh the session idle timeout.

## 1. Distinguishing Four Types of Activity

In a WebSocket connection using STOMP, at least four concepts must be kept separate:

1. **Inbound message:** STOMP frames or messages sent by the client to the application, such as sending a chat message, updating status, or requesting a subscription.
2. **Heartbeat:** periodic signals so both ends know the connection/protocol is still alive. WebSocket ping/pong and STOMP heartbeats are two different mechanisms.
3. **Outbound message:** data pushed by the server to the client, such as new messages, notifications, or status updates.
4. **Inactivity:** a period without activity measured according to a specific policy, such as the HTTP session idle timeout or missing heartbeats.

A connection can remain open at the TCP/WebSocket layer while the HTTP session has expired. Conversely, a user might send no business messages yet keep answering heartbeats, making the connection appear alive. Do not use a single `last activity` counter to represent all of these concepts.

| Activity | What does it indicate? | Does it automatically refresh Spring Session? |
| --- | --- | --- |
| Client sends STOMP message to application | Client is sending data over the WebSocket channel | Spring Session WebSocket integration can update last-accessed time on inbound messages |
| WebSocket ping/pong | Transport connection is still responsive | Should not be assumed to update the HTTP session |
| STOMP heartbeat | Peer is still active at the STOMP layer | Should not be assumed to turn into an application message or refresh the session |
| Server sends message to client | Server has data to push out | Does not refresh the session's last-accessed time simply because the server sent data |
| Client closes connection | Connection is no longer maintained | Can trigger disconnect events; socket closing and session expiration are two separate lifecycles |

## 2. WebSocket and HTTP Session Flow

Initially, the client performs an HTTP handshake to the WebSocket endpoint. The session cookie is sent with the handshake request and Spring Security can identify the logged-in principal. After upgrading to WebSocket, subsequent messages travel over the open connection.

With Spring Session WebSocket integration, the HTTP session is linked to the WebSocket connection. Spring Session can keep track of these connections and close them when the HTTP session is destroyed. `SessionRepositoryMessageInterceptor` helps update the session's last-accessed time when messages arrive from the client.

Overview flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant W as WebSocket/STOMP
    participant I as Spring Session interceptor
    participant R as SessionRepository
    participant A as Application handler

    B->>W: HTTP handshake + session cookie
    W->>R: Load HTTP session
    W-->>B: Upgrade to WebSocket
    B->>W: STOMP SEND / SUBSCRIBE
    W->>I: Inbound message
    I->>R: Update last accessed time
    W->>A: Route message to handler
    A->>W: Send outbound message
    W-->>B: STOMP MESSAGE
    Note over B,W: Heartbeat is a separate protocol signal
~~~

The key point is that cookies are typically used at the handshake to identify the session. Once the connection is open, WebSocket frames do not resend the HTTP cookie like a new request. Therefore, if a session is invalidated or expires, the application must have a mechanism binding the WebSocket lifecycle to the session lifecycle; it cannot rely solely on the browser stopping cookie transmission.

## 3. Integrating Spring Session with STOMP

In a Servlet application using Spring WebSocket/STOMP, Spring Session provides extensions to link WebSocket with `HttpSession`. In versions providing `AbstractSessionWebSocketMessageBrokerConfigurer`, a specialized configuration can be used to register the necessary components:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.Session;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;
import org.springframework.session.web.socket.config.annotation.AbstractSessionWebSocketMessageBrokerConfigurer;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;

@Configuration
@EnableRedisHttpSession
class WebSocketSessionConfiguration
        extends AbstractSessionWebSocketMessageBrokerConfigurer<Session> {

    @Override
    protected void configureStompEndpoints(StompEndpointRegistry registry) {
        registry.addEndpoint("/ws");
    }

    @Override
    protected void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/topic", "/queue");
        registry.setApplicationDestinationPrefixes("/app");
    }
}
~~~

This is an integration pattern following the API of Spring Session versions that include the abstract configurer noted above. Package names, generic session types, and support status vary by version. On newer versions, if this API is no longer recommended or is absent from dependencies, use the WebSocket integration components documented for that version; do not copy old configuration verbatim into a project with a different API.

The specialized integration can register `SessionRepositoryMessageInterceptor` on the inbound channel, record the link between the WebSocket connection and the HTTP session, and watch for session destruction to close associated connections. If configuring `WebSocketMessageBrokerConfigurer` manually, verify that these components are registered; simply enabling a STOMP broker does not automatically ensure sessions are extended or sockets are closed when sessions are revoked.

## 4. Inbound Messages and Updating Last Accessed Time

When a client sends a STOMP message into the application, Spring Session WebSocket integration can use `SessionRepositoryMessageInterceptor` to look up the session ID bound at the handshake and update the session's access time in the repository.

Example message-receiving handler:

~~~java
import java.security.Principal;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.messaging.simp.annotation.SendToUser;
import org.springframework.stereotype.Controller;

record ChatMessage(String text) {}
record ChatAck(String status) {}

@Controller
class ChatMessageController {

    @MessageMapping("/chat.send")
    @SendToUser("/queue/ack")
    ChatAck receive(@Payload ChatMessage message, Principal principal) {
        // Business processing; authentication and authorization must be configured separately.
        return new ChatAck("accepted");
    }
}
~~~

The client can send a message to the `/app/chat.send` destination. The inbound message traverses Spring Messaging channels and is routed to the handler. With compatible Spring Session integration, this flow can also update the HTTP session's last-accessed time.

Not every frame is a business message. `CONNECT`, `SUBSCRIBE`, `UNSUBSCRIBE`, `SEND`, and other message types pass through the inbound channel in their own ways. STOMP heartbeats are typically empty/line-feed frames at the protocol layer and do not necessarily become a `Message<?>` routed through channel interceptors. Therefore, do not rely on STOMP heartbeats to refresh the session without verifying the behavior of your specific version and stack.

If the application needs a business signal to extend the session, design an explicit application message, such as `SEND /app/presence` with a small payload. However, do not send dummy messages too frequently just to keep sessions alive forever; weigh security policies and the idle timeout.

## 5. WebSocket Heartbeats and STOMP Heartbeats

WebSocket has ping/pong control frames at the transport layer. Pings can be sent by the client, server, or infrastructure; pongs confirm the peer is still responsive. These control frames are not STOMP messages and are not dispatched to `@MessageMapping`.

STOMP defines heartbeats at the protocol layer. Once both sides negotiate heartbeats in `CONNECT`/`CONNECTED`, they can send periodic line-feed characters if no other frame is sent during that interval. Heartbeats help detect STOMP connections that are no longer active.

Distinction:

- **WebSocket ping/pong:** checks responsiveness of the WebSocket connection.
- **STOMP heartbeat:** checks activity of the STOMP protocol session between client and server.
- **Application heartbeat:** an application-defined message, which can carry user presence or business state.

Not every client, proxy, and broker handles all three mechanisms identically. Choose the mechanism suited to the layer being monitored. If you only need to detect dead sockets, use ping/pong or STOMP heartbeats. If you need to update whether the user is actively interacting with the application, use an application message with clear rules.

## 6. Configuring Heartbeats for the Simple Broker

With Spring Messaging's simple broker, you can configure heartbeats and a `TaskScheduler` so the broker sends heartbeats and checks client liveness:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
class BrokerHeartbeatConfiguration implements WebSocketMessageBrokerConfigurer {

    @Bean
    ThreadPoolTaskScheduler stompHeartbeatScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("stomp-heartbeat-");
        scheduler.setRemoveOnCancelPolicy(true);
        return scheduler;
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.enableSimpleBroker("/topic", "/queue")
            .setHeartbeatValue(new long[] {10_000, 10_000})
            .setTaskScheduler(stompHeartbeatScheduler());
        registry.setApplicationDestinationPrefixes("/app");
    }
}
~~~

In the example, both heartbeat values are set to 10 seconds in milliseconds. The scheduler runs the broker's periodic tasks. Exact configuration must match your Spring Framework version; if the application already has a `WebSocketMessageBrokerConfigurer`, merge configurations in one place or use intentional ordering to avoid overwriting the broker registry.

Heartbeats are negotiated per the STOMP protocol, and actual timing depends on values advertised by both peers. The client also needs to enable corresponding send/receive heartbeats. Configuring the server alone does not guarantee the client will send heartbeats if the client does not request them or the client library lacks support.

If using an external STOMP broker relay, heartbeats also depend on the connection between the Spring application and the external broker, as well as that broker's heartbeat settings. Do not mechanically apply simple broker settings to a broker relay.

## 7. Outbound Messages Do Not Equal Client Activity

The server can send messages to clients via `SimpMessagingTemplate`, the broker, or `@SendTo`. Example:

~~~java
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Service;

@Service
class NotificationPublisher {

    private final SimpMessagingTemplate messagingTemplate;

    NotificationPublisher(SimpMessagingTemplate messagingTemplate) {
        this.messagingTemplate = messagingTemplate;
    }

    void publishToUser(String username, String text) {
        messagingTemplate.convertAndSendToUser(
            username,
            "/queue/notifications",
            text
        );
    }
}
~~~

This is outbound activity: the server pushes data to the user. It does not prove the user is interacting and should not automatically extend the HTTP session's idle timeout. A server can send thousands of notifications to a connection without the client sending a single message back.

If you need to know whether the client received or processed a message, design an application-layer acknowledgement. For example, the client sends an ACK for a notification ID after processing. That ACK is an inbound application message and can count as activity per application policy. Do not treat the server calling `convertAndSendToUser` as proof that the browser received the message.

## 8. Defining Inactivity for the Right Purpose

A system should define at least three activity milestones:

1. **Transport last seen:** the last time ping/pong or heartbeats indicated the socket is alive.
2. **Application last activity:** the last time the client sent a business or presence message.
3. **Session last accessed:** the last time Spring Session recorded activity refreshing the HTTP session.

These milestones can diverge. For example:

- The client sends STOMP heartbeats every 10 seconds yet sends no business messages for 30 minutes.
- The server sends notifications every minute while the client never responds.
- The client sends business messages regularly, so the inbound interceptor refreshes the HTTP session.
- The socket stays open while the session has already been invalidated in the repository.

A common policy:

| Goal | Signal source | Action |
| --- | --- | --- |
| Detect dead network connections | WebSocket ping/pong or STOMP heartbeat | Close connection or mark transport offline |
| Know whether user is still interacting | Application heartbeat/presence or business message | Update presence separately |
| Keep login session alive | Inbound messages via Spring Session integration | Update last-accessed time in repository |
| Expire authenticated session | Session idle timeout/absolute lifetime | Reject requests and close associated WebSockets |

Do not equate a live socket with an active user. A tab can send automatic heartbeats after the user has stepped away from the machine. If policy requires automatic logout after inactivity, measure application activity or absolute lifetime separately rather than relying solely on transport heartbeats.

## 9. Session Timeouts and WebSocket Connections Have Separate Lifecycles

An HTTP session can expire due to idle timeout or be invalidated on logout. A WebSocket connection can remain open at the network layer after the session has expired if the application does not link the two lifecycles.

Spring Session WebSocket integration can track WebSocket connections tied to an HTTP session and close them when the session is destroyed. This is vital when sharing sessions across multiple instances: a logout or revocation on instance A must be able to terminate sockets bound to that session, including sockets opened via instance B, within the scope supported by the integration mechanism and cluster configuration.

Points to check:

- Does the handshake carry a valid session cookie?
- Is the WebSocket connection registered with the HTTP session?
- Is `SessionRepositoryMessageInterceptor` attached to the inbound channel?
- Are session destroyed/expired events received and linked to the WebSocket registry?
- On logout, does the session repository actually delete/invalidate the session?
- Do instances share the same repository and notification mechanism to detect destroyed sessions?

Closing the socket does not replace deleting the session. Conversely, deleting the session without closing the socket can leave an open connection behind. Test both states.

## 10. Heartbeats and Proxies / Load Balancers

A WebSocket connection may pass through a reverse proxy, ingress controller, or load balancer. If infrastructure timeouts are shorter than the heartbeat interval, the proxy can close the connection even while client and server remain active.

When configuring:

- Choose a heartbeat interval smaller than the proxy/load balancer idle timeout with a safe buffer.
- Check timeouts on ingress, reverse proxies, and firewalls.
- Ensure both client and server support STOMP heartbeats or WebSocket ping/pong.
- Monitor reconnects to distinguish network errors from session timeouts.
- Do not make heartbeats overly frequent, causing unnecessary load on clients, servers, and brokers.

Heartbeats only prove the transport path is still responsive under the chosen mechanism. They do not re-authenticate requests, refresh cookies, or restore deleted sessions.

## 11. Securing Inbound and Outbound Messages

WebSockets are typically authenticated at the HTTP handshake using session cookies. Afterward, STOMP messages must have separate authorization controls. Do not assume every message arriving on an authenticated socket is permitted to access every destination.

Principles:

- Allow only necessary origins at the handshake.
- Authenticate users based on a valid session/security context.
- Configure message authorization for `CONNECT`, `SUBSCRIBE`, and `SEND` by destination.
- Do not trust a username or principal sent by the client in the payload.
- For private messages, send to the authenticated principal rather than a public destination.
- Maintain CSRF protection for the handshake and related HTTP flows per Spring Security configuration.
- When a session is revoked, close the socket and reject subsequent messages.

If the application uses a broker relay, secure both the connection from Spring to the broker and destination permissions on the broker. Authenticating at the HTTP handshake does not automatically configure external broker ACLs.

## 12. Testing Inbound, Heartbeat, Outbound, and Inactivity

Tests must distinguish business messages from heartbeats. A test that merely confirms the socket stays connected does not prove Spring Session was extended.

| Scenario | Action | What to verify |
| --- | --- | --- |
| Inbound message | Client sends STOMP `SEND` | Inbound interceptor receives message and last-accessed time updates per integration |
| Outbound message | Server sends notification while client sends nothing back | Outbound traffic is not mistaken for inbound activity |
| STOMP heartbeat | Client and server exchange heartbeats | Connection is monitored; do not assume heartbeats refresh the HTTP session |
| WebSocket ping/pong | Send control ping and receive pong | Transport is responsive; not treated as application activity |
| Idle session | Send no inbound messages past timeout | Session expires per repository policy |
| Active session | Send inbound messages periodically | Session is extended if integration updates last access |
| Logout | Invalidate HTTP session while socket is open | Associated connection closes and subsequent messages are not processed |
| Multiple instances | Connected on instance A, log out from B | Repository and registry coordinate to terminate session/socket per configuration |
| Proxy timeout | Set heartbeat larger than proxy idle timeout | Observe disconnect; tune intervals and timeouts accordingly |

Use integration tests with a real WebSocket/STOMP client and a real test Redis/JDBC repository. Mocking `SimpMessagingTemplate` only tests message-sending code; it does not test heartbeats, session refresh, brokers, or socket closure.

## 13. Monitoring and Troubleshooting

Monitor each layer separately:

- Open WebSocket connection count, reconnects, and abnormal disconnects.
- STOMP heartbeat timeouts and protocol errors.
- Inbound application message counts by type.
- Outbound message counts, and delivery/ack counts if the application has acknowledgements.
- Session `lastAccessedTime`, expired session counts, and invalidated session counts.
- Sockets closed due to session destruction/expiration.
- Message processing latency, queue backlog, and broker errors.
- Redis/JDBC errors when updating sessions from the inbound interceptor.

When a socket closes, determine the cause in order:

1. Was the transport disconnected by the client, proxy, or server?
2. Did the STOMP heartbeat time out?
3. Does the HTTP session still exist and remain valid?
4. Do inbound messages refresh `lastAccessedTime`?
5. Does the WebSocket registry observe session destruction/expiration?
6. Is there a separate message broker or network error?

Do not write session IDs, cookies, or sensitive payloads to logs. Use a connection correlation ID and protected principal identifiers for investigation.

## 14. Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| WebSocket stays open yet HTTP requests ask to log in again | Socket and HTTP session have separate lifecycles; session expired | Enable/check Spring Session WebSocket integration and timeout policy |
| Session expires even though client sends heartbeats | STOMP heartbeats do not pass through inbound message interceptor or do not update session | Use inbound application messages if policy requires counting that activity |
| Session lives forever despite no user interaction | Automatic heartbeats mistaken for business activity or timeout too long | Separate transport liveness from application inactivity |
| Server sends notifications yet session still expires | Outbound messages do not refresh `lastAccessedTime` | Have the client send inbound messages when genuinely active |
| Client disconnects repeatedly | Heartbeat larger than proxy timeout or unstable network | Adjust intervals and inspect infrastructure |
| After logout, socket still receives messages | Connection registry not linked to session or session destroy fails to close socket | Check WebSocket integration and registry listener |
| Inbound messages cause high Redis/JDBC load | High message frequency triggers continuous last-access updates | Reduce application heartbeat frequency and measure repository load |

## 15. Implementation Guidelines

- Distinguish WebSocket ping/pong, STOMP heartbeats, inbound application messages, and outbound messages.
- Use Spring Session WebSocket integration to link WebSocket connections to the HTTP session.
- Confirm `SessionRepositoryMessageInterceptor` or an equivalent component is registered on the inbound channel.
- Do not assume heartbeats or outbound messages automatically refresh the session idle timeout.
- Use an application heartbeat only when genuinely needed to track business presence, at a reasonable interval.
- Align heartbeat intervals with proxy/load balancer timeouts.
- Close WebSocket connections when the HTTP session is invalidated/expired via the integration mechanism.
- Enforce authorization on inbound `SEND` and `SUBSCRIBE`, not just authentication at the handshake.
- Test transport liveness, session timeouts, logout, and multiple instances separately.

In a system combining Spring Session and WebSocket, inbound messages, heartbeats, and outbound messages represent different kinds of activity. Inbound messages can refresh `lastAccessedTime` through Spring Session integration; heartbeats primarily check the connection/protocol; outbound messages merely indicate the server is sending data. To define inactivity accurately, clearly specify whether you are measuring connectivity, business interaction, or authentication lifetime, then align interceptors, repositories, WebSocket registries, and timeout policies accordingly.
