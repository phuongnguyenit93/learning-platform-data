# WebSocket Handshake, Connection Sessions, and Message Exchange

## 1. WebSocket Is Not a "Long-Lived HTTP Request"

An ordering application might use HTTP `POST /api/orders` to place an order, while using WebSocket to push `OrderCreated` notifications and status updates to the browser. On the same server address, the two connection types follow completely different rules:

- Standard HTTP executes one request and returns one response.
- WebSocket starts with a **handshake** to establish a bidirectional channel; after the upgrade, both sides can send **messages** over the same session until the connection closes.
- If the application runs **STOMP over WebSocket**, there is also a STOMP `CONNECT`/`CONNECTED` negotiation and subscription step **after** the WebSocket handshake succeeds. HTTP 101 does not guarantee the client has subscribed or received business events.
- The HTTP request creating an order might commit PostgreSQL, have an outbox relay publish to Kafka, and only then have the WebSocket gateway deliver the event to the right session. A test that observes only `101 Switching Protocols` does not verify that entire chain.

Within the **Service Protocols** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, this lesson focuses on designing integration tests that verify real interactions across **APIs, services, databases, messaging, and external dependencies**. We use **JUnit 5, Spring TestContext, Spring WebSocket, Testcontainers, fixtures, transactions, session isolation, and CI verification suites** to test real boundaries rather than mocking handler methods alone.

**Principle:** a reliable WebSocket test must separate at least three events: **handshake succeeded**, **session operates properly**, and **business messages are processed/routed properly**. When persistence or a broker is involved, verify outcomes there as well.

### Learning Objectives

After this lesson, you will be able to:

1. Interpret WebSocket HTTP/1.1 Upgrade, 101 responses, `Sec-WebSocket-Key`/`Accept`, subprotocols, and Origin.
2. Distinguish the WebSocket protocol, STOMP, SockJS, application JSON messages, control Ping/Pong frames, and heartbeats.
3. Build tests that open real connections to Spring Boot `RANDOM_PORT` using `StandardWebSocketClient`.
4. Test the `WebSocketSession` lifecycle: establish, send/receive, close, transport errors, and cleanup.
5. Verify authentication/authorization, Origin policies, message schemas, session isolation, ordering, timeouts, and backpressure.
6. Design JUnit tests around readiness milestones to avoid races between subscribe and publish.
7. Combine PostgreSQL Testcontainers, outbox/Kafka, and WebSocket notifications without confusing database commits with message delivery.
8. Diagnose failures across handshakes, STOMP negotiation, routing, persistence, client lifecycles, and CI environments.

## 2. Multiple Protocol Layers: Separating Evidence Properly

An endpoint `ws://localhost:randomPort/ws/events` can involve the following layers:

```mermaid
flowchart TD
    C["WebSocket client"] --> H["HTTP/1.1 Upgrade handshake"]
    H -->|"101 Switching Protocols"| W["WebSocket connection"]
    W --> P{"Subprotocol?"}
    P -->|"Raw WebSocket"| J["JSON/Text/Binary application messages"]
    P -->|"STOMP"| S["CONNECT → CONNECTED"]
    S --> U["SUBSCRIBE / SEND / MESSAGE / RECEIPT"]
    J --> B["Business handler/service"]
    U --> B
    B --> D[("PostgreSQL / Transaction")]
    B --> M[("Kafka / Broker")]
```

These are distinct protocol levels:

| Layer | Contract | Testing Goal |
|---|---|---|
| HTTP handshake | Upgrade/Origin/auth/subprotocol | Is connection establishment allowed, and at the right endpoint? |
| WebSocket connection | Text/binary/control frames, close | Does the bidirectional channel work, and are frames and lifecycle handled? |
| STOMP (if used) | `CONNECT`, `SUBSCRIBE`, `SEND`, `MESSAGE`, `ACK` | Are subscriptions, destinations, headers, heartbeats, and send/receive permissions accurate? |
| Application schema | JSON/Avro/Protobuf or other message format | Are `type`, `version`, `eventId`, `requestId`, payload, and validation accurate? |
| Business state | SQL/Kafka/HTTP dependencies | Are transactions, message production/consumption, and final state accurate? |

**Never use `HTTP 101` as an assertion substitute for STOMP `CONNECTED` or a business `ack`; likewise, never conclude PostgreSQL committed merely because a JSON message arrived without reading the real database.**

### Different Testing Levels

- **Handler unit test:** mock `WebSocketSession`, call `handleTextMessage` directly; verifies a logic branch without opening a socket.
- **Socket integration test:** use a real WebSocket client against a server on an ephemeral port; verifies handshake, messages, and lifecycle.
- **API → DB/broker → WebSocket integration:** open a real socket, seed/act via HTTP/service, assert DB/outbox/Kafka and the event arriving at the client.
- **System test through production-like ingress:** traverses reverse proxy/TLS/load balancer and multi-node topology; outside the default evidence of `@SpringBootTest(RANDOM_PORT)`.

## 3. WebSocket Handshake Over HTTP/1.1

### 3.1. The Upgrade Request

For WebSocket over HTTP/1.1 per RFC 6455, the client sends an HTTP request with key headers:

```http
GET /ws/events HTTP/1.1
Host: localhost:49152
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: http://localhost:3000
Sec-WebSocket-Protocol: v12.stomp
Cookie: SESSION=<redacted>
```

This is an **illustrative text example**, not a request you construct manually in JUnit. A proper WebSocket client generates valid handshakes, random nonces, and keys, while controlling headers through the client API. `Sec-WebSocket-Protocol` is sent only when both sides negotiate a subprotocol such as STOMP.

- `Upgrade: websocket` and `Connection: Upgrade` request switching protocols on the HTTP/1.1 connection.
- `Sec-WebSocket-Version: 13` selects the WebSocket version.
- `Sec-WebSocket-Key` is a client-generated random nonce for the handshake; **it is not a credential or auth key**.
- `Origin` indicates the browser origin initiating the connection; the server should enforce an Origin policy to mitigate cross-site WebSocket hijacking.
- Cookies/sessions/tokens are validated per the application's authentication model.
- `Sec-WebSocket-Protocol` negotiates the subprotocol, not a business channel name.

### 3.2. Successful Response

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
Sec-WebSocket-Protocol: v12.stomp
```

`Sec-WebSocket-Accept` is computed from `Sec-WebSocket-Key` and the WebSocket standard GUID to prove the server completed the handshake; it **does not authenticate the user**. The client library validates the handshake and returns a WebSocket session only when the connection is accepted.

**Technical scope:** the example above describes **HTTP/1.1 Upgrade**, common in Spring/Tomcat. WebSocket over HTTP/2 extended CONNECT (RFC 8441) sets up differently; do not claim every WebSocket connection returns 101 when running over another HTTP version.

### 3.3. When the Handshake Fails

| Situation | Common Symptom | How to Analyze |
|---|---|---|
| Wrong path | HTTP 404 or failed upgrade | Check `/ws/events` mapping, context path |
| Missing permissions/credentials | 401, 403, or handshake exception | Authenticate before opening connection; distinguish authn/authz |
| Disallowed Origin | 403 or handshake rejection | Check WebSocket endpoint allowlist |
| Wrong/missing Upgrade headers | HTTP 400/426 or non-upgraded response | Check client and proxy |
| Subprotocol mismatch | Handshake rejected or no protocol selected | Check `Sec-WebSocket-Protocol` and server config |
| Invalid TLS/hostname | `wss://` fails before handshake | Trust store, certificate, SNI, proxy |
| Server not listening on port | Connection refused/timeout | Server startup and mapped/random port |

Exact HTTP codes can vary by Spring/container/security configuration; tests should rely on **the application's actual status or rejection contract**, rather than assuming every server returns the identical code.

### 3.4. After HTTP 101, There Are No Per-Message HTTP Responses

Once the channel upgrades, application data flows in WebSocket frames. Never use `201`/`409` per message like REST; design a message schema instead:

```json
{
  "type": "order.create.v1",
  "requestId": "it-req-42",
  "payload": {"sku": "SKU-42", "quantity": 2}
}
```

The application response can look like:

```json
{
  "type": "order.accepted.v1",
  "requestId": "it-req-42",
  "eventId": "evt-42",
  "payload": {"orderId": "ord-42"}
}
```

And a business error can be `type=error.v1` with `code` and `requestId`, rather than a second HTTP 4xx.

## 4. Authentication, Origin, and Subprotocol During Handshake

### 4.1. Authenticating Before or During Handshake

A WebSocket endpoint can authenticate via a session cookie established by HTTP login, tokens/certificates, or another mechanism. With Spring Security, the principal can be propagated from the HTTP handshake into `WebSocketSession.getPrincipal()` depending on configuration.

Testing requirements:

- Missing credentials → handshake rejected or connection remains unauthorized per contract.
- Valid credentials → connection opens and session holds the right principal.
- User A's credentials → cannot read user B's private messages.
- Expired token / revoked permissions → reconnect or close behavior follows an explicit policy.
- Never trust a client-supplied `userId` field to identify who receives events.

**Browser specifics:** the browser `new WebSocket(url, protocols)` API generally cannot attach arbitrary custom `Authorization` headers the way server-side HTTP clients do. Many apps use secure cookies or another controlled token strategy. Never put tokens in query strings without assessing logs, browser history, and secret-exposure risks.

### 4.2. Origin Is Not Authentication

The `Origin` header helps servers block unauthorized web pages from abusing a user's cookies to open WebSockets. However, non-browser clients can spoof `Origin` arbitrarily. Therefore:

- Verify identity and permissions at the application/security boundary.
- Use an Origin allowlist as a defense layer for browsers.
- Never treat `Origin: https://trusted.example` as proof a user logged in.
- When allowing credentials via cookies, evaluate SameSite and CSRF/cross-site WebSocket hijacking under your security model.

### 4.3. Subprotocol Negotiation

A client can request `Sec-WebSocket-Protocol: v12.stomp`, and the server picks a protocol it supports. If the app exchanges raw JSON only, STOMP is unnecessary. If the app uses Spring STOMP messaging, tests must verify the subprotocol and subsequent frames.

In JUnit, separate:

1. WebSocket handshake accepted.
2. Correct subprotocol selected (if used).
3. STOMP `CONNECT` receives `CONNECTED`, or raw handler is ready.
4. Subscription/authorization completes (if needed).
5. Business message carries accurate `eventId`/`requestId`.

## 5. `WebSocketSession` Lifecycle from Open to Close

A connection typically transitions as follows:

```mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> Open: HTTP upgrade succeeded
    Connecting --> Rejected: auth/origin/path/protocol failed
    Open --> Open: Text/Binary/Ping/Pong
    Open --> Closing: client/server sends Close
    Closing --> Closed: close handshake/transport cleanup
    Open --> Abnormal: network error/peer lost
    Rejected --> [*]
    Closed --> [*]
    Abnormal --> [*]
```

In Spring servlet WebSocket handlers, the primary callbacks are:

| Callback / API | Meaning | What to Verify |
|---|---|---|
| `afterConnectionEstablished(session)` | WebSocket session is ready | Handler does not treat CONNECTING as OPEN; session resources registered |
| `handleTextMessage(session, message)` | Receives a text message from a session | Parse, validate, route, return accurate ack/error |
| `handleBinaryMessage` | Handles binary message (if supported) | Never confuse text/binary; check format/size |
| `handleTransportError(session, error)` | Transport error detected | Cleanup, logging, no session leak |
| `afterConnectionClosed(session, closeStatus)` | Connection closed | Remove session from registry, release resources |
| `session.sendMessage(...)` | Send message to client | Never send on a closed session; synchronize writes properly |
| `session.close(CloseStatus.NORMAL)` | Intentional close | Observe close and release resources |

### 5.1. Never Use Session ID as Business Identity

`session.getId()` identifies a specific connection. A user may open multiple tabs, reconnect, or use multiple devices—each session gets a new ID. Business user ID, tenant ID, and authorized channels must derive from principal/authorization, never from the session ID.

### 5.2. Session State and Lifecycle Tests

If the server keeps `Map<sessionId, WebSocketSession>`, it must clean up on close or transport error. A solid session lifecycle test:

1. Open connection A → active session count rises.
2. Open connection B → two distinct sessions exist.
3. Send message from A → ack arrives only on A per contract.
4. Close A → registry removes A; B continues working.
5. Close B → no fixture sessions remain.

Do not assert the entire global registry size equals 0 if other tests share the server; use a test-specific namespace/user/probe or an isolated class/container.

## 6. WebSocket Frames, Messages, and Ping/Pong

WebSocket transmits **frames**, while applications usually handle **messages** (text/binary), which may span multiple frames when fragmented. Libraries/server containers reassemble fragments before handing them to `TextWebSocketHandler`.

| Component | Role | Common Mistake |
|---|---|---|
| Text message | UTF-8 text, usually JSON | Only checking substring keywords, ignoring schema/type |
| Binary message | Bytes/custom protocol | Trying to parse text when contract specifies binary |
| Ping frame | Protocol-level liveness check | Mistaking it for JSON `{"type":"ping"}` |
| Pong frame | Response to Ping or unsolicited | Assuming Pong always hits the business handler |
| Close frame | Close with valid code/reason | Confusing close with HTTP 500 |
| Continuation frame | Fragment of a large message | Assuming every fragment is a complete business message |

**Important:** application-defined JSON `{"type":"ping"}` is **not** a WebSocket Ping control frame. STOMP `heart-beat` is also a separate mechanism, typically expressed as newline bytes per STOMP negotiation rather than WebSocket-layer Ping/Pong.

### Close Codes to Know

| Code | Typical Meaning | Notes |
|---|---|---|
| `1000` | Normal closure | Intentional termination |
| `1001` | Going away | Endpoint leaving/restarting |
| `1002` | Protocol error | WebSocket protocol violation |
| `1003` | Unsupported data | Unsupported data type |
| `1007` | Invalid payload data | Invalid payload, e.g., bad text encoding |
| `1008` | Policy violation | Policy/security violation |
| `1009` | Message too big | Message exceeded size limit |
| `1011` | Server internal error | Unexpected error preventing fulfillment |
| `1006` | Abnormal closure | **Internally reported status code**, never sent in a Close frame |

Do not assert that every business error closes the connection. A well-designed protocol might return an `error.v1` message and keep the connection open, or close with 1008 on abuse/security violations. The contract must specify which errors keep the socket open and which close it.

## 7. Raw WebSocket vs. STOMP: Do Not Mix the Two Flows

### 7.1. Raw WebSocket: Application Defines Its Own JSON

```json
{
  "type": "ping",
  "requestId": "it-123",
  "payload": "hello"
}
```

Handler responds:

```json
{
  "type": "ack",
  "requestId": "it-123",
  "connectionId": "websocket-session-id"
}
```

The contract is entirely application-defined. There are no built-in `/topic/orders` destinations, subscription semantics, receipts, ACK/NACK, or message broker routing.

### 7.2. STOMP Over WebSocket

After HTTP 101, a STOMP client can send:

```text
CONNECT
accept-version:1.2
host:localhost
heart-beat:10000,10000

^@
```

`^@` illustrates the frame-terminating NUL byte, not literal characters to paste into a normal WebSocket `TextMessage`. The server accepts and replies:

```text
CONNECTED
version:1.2
heart-beat:10000,10000

^@
```

The client then sends `SUBSCRIBE` to `/topic/orders` or `/user/queue/notifications`, and receives `MESSAGE` frames. With `@MessageMapping("/place")` and application destination prefix `/app`, clients can `SEND` to `/app/place`.

**Distinguish:**

- **HTTP handshake 101**: WebSocket connection is open.
- **STOMP CONNECTED**: STOMP session established at application/broker layer.
- **SUBSCRIBE active**: client registered destination; may need acknowledgment/synchronization before publishing.
- **MESSAGE received**: event delivered to a subscribed client.
- **Business ack/durable processing**: depends on broker/application config; never inferred automatically from `MESSAGE` received.

### 7.3. Simple Broker vs. Broker Relay

Spring can use a simple in-memory STOMP broker for small apps or a broker relay to an external message broker. With the simple broker, an integration test on one application instance **does not prove** multi-node fan-out, durability, or replay. With a broker relay, test real broker connection/readiness and subscription routing.

SockJS is a fallback library/mechanism that can pick HTTP transports when WebSocket is unavailable; plain `ws://...` WebSocket tests do not verify SockJS fallback transports.

## 8. Designing a Testable Message Contract

An application template might add an envelope:

```json
{
  "type": "order.status.v1",
  "eventId": "evt-c0c2",
  "requestId": "req-42",
  "occurredAt": "2026-12-12T02:30:00Z",
  "tenantId": "tenant-7",
  "payload": {
    "orderId": "ord-42",
    "status": "accepted"
  }
}
```

### Meaningful Fields

| Field | Purpose | What Tests Should Check |
|---|---|---|
| `type`/`version` | Distinguish schema type/version | Wire types do not change during Java enum refactors |
| `eventId` | Deduplication, correlation/diagnostics | Format/uniqueness matches contract |
| `requestId` | Match action and response | Ack is never matched to the wrong request |
| `occurredAt` | Business timestamp | Explicit ISO/UTC/offset, not default system timezone |
| `tenantId` | Data boundary | Never trust client-supplied field for routing |
| `payload` | Business data | Required fields, enums, decimal numbers, size/type validity |

### Two-Sided Validation

- Client message missing `type` → return `error.v1` or close per contract.
- Malformed JSON → must not crash the server; define explicit error handling.
- Oversized payload → enforce size/memory limits, optionally close 1009 by design.
- Duplicate `requestId` → enforce idempotency or error policy; never process twice by default.
- Unknown version/type → reject with a clear error code rather than silently treating it as another type.
- Different tenant/insufficient permissions → never route into another user's channel.

### Receiving a Message Does Not Mean the Message Was Persisted

If a business message triggers a SQL write or Kafka publish, tests must inspect the database/broker after the transaction completes. If the server sends `ack` before commit, the ack may mean "accepted for processing" rather than "durably committed". Contracts must distinguish `accepted`, `committed`, `delivered`, or `processed` when required.

## 9. Spring WebSocket Raw Handler: Self-Contained Server Example

This example uses Spring Boot servlet WebSocket with `spring-boot-starter-websocket` on a compatible embedded server. We build a `/ws/echo` endpoint to understand handshake and message exchange before extending to order notifications.

### 9.1. Handler Returning Session-Scoped Ack

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import org.springframework.stereotype.Component;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.handler.TextWebSocketHandler;

@Component
public class JsonEchoWebSocketHandler extends TextWebSocketHandler {

    private final ObjectMapper json;

    public JsonEchoWebSocketHandler(ObjectMapper json) {
        this.json = json;
    }

    @Override
    protected void handleTextMessage(
            WebSocketSession session, TextMessage message)
            throws Exception {

        JsonNode input = json.readTree(message.getPayload());

        // Example contract: accept only JSON object ping + textual requestId.
        if (!input.isObject()
            || !"ping".equals(input.path("type").asText())
            || !input.path("requestId").isTextual()
            || input.path("requestId").asText().isBlank()) {
            session.close(CloseStatus.BAD_DATA);
            return;
        }

        ObjectNode reply = json.createObjectNode();
        reply.put("type", "ack");
        reply.put(
            "requestId", input.path("requestId").asText()
        );
        reply.put("connectionId", session.getId());

        session.sendMessage(
            new TextMessage(json.writeValueAsString(reply))
        );
    }
}
```

**Scope note:** this illustrative handler only returns an ack and closes the session on contract violations. It does not include authentication, authorization, persistence, a message broker, or rate-limiting policies for fast senders. For syntactically invalid JSON, `json.readTree(...)` throws and goes through framework error handling; a production handler should map parse errors to an explicit close/error policy rather than relying on defaults.

### 9.2. Registering the Endpoint and Origin Policy

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;

@Configuration(proxyBeanMethods = false)
@EnableWebSocket
public class RawWebSocketConfiguration implements WebSocketConfigurer {

    private final JsonEchoWebSocketHandler echoHandler;

    public RawWebSocketConfiguration(
            JsonEchoWebSocketHandler echoHandler) {
        this.echoHandler = echoHandler;
    }

    @Override
    public void registerWebSocketHandlers(
            WebSocketHandlerRegistry registry) {

        registry.addHandler(echoHandler, "/ws/echo")
            .setAllowedOrigins("http://localhost:3000");
    }
}
```

Allowing `http://localhost:3000` here is **only for local testing**. Production must allowlist real permitted web origins; never lazily use wildcard `*` when browser credentials are involved.

### 9.3. Real Handler vs. Mock Server

In the integration test below, Spring Boot starts an embedded server and **this actual handler** processes real messages over a socket. Never use `@MockitoBean JsonEchoWebSocketHandler`, because doing so mocks out the very code path under test. When unit testing a single JSON branch, mocking the session is fine, provided you do not claim handshake or WebSocket transport was tested.

## 10. JUnit Integration Test Opening a Real WebSocket Socket

This test uses **Spring Boot 3.2+/Spring Framework 6.1+** and JUnit Jupiter. `StandardWebSocketClient` in servlet WebSocket setups uses a Jakarta WebSocket client implementation from the test runtime. Appropriate starters/dependencies are required, not just `spring-websocket` APIs lacking an underlying client container.

### 10.1. Testing Request/Ack and Graceful Close

```java
import java.net.URI;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.handler.TextWebSocketHandler;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RawWebSocketLiveIT {

    @LocalServerPort int port;
    @Autowired ObjectMapper json;

    @Test
    void successfulHandshake_receivesAck_onSameLiveSession()
            throws Exception {

        StandardWebSocketClient client =
            new StandardWebSocketClient();

        CapturingClientHandler receiver =
            new CapturingClientHandler();

        WebSocketHttpHeaders headers = new WebSocketHttpHeaders();
        headers.setOrigin("http://localhost:3000");

        URI endpoint = URI.create(
            "ws://localhost:" + port + "/ws/echo"
        );

        // TCP connect + HTTP Upgrade handshake.
        WebSocketSession session = client.execute(
                receiver, headers, endpoint)
            .get(5, TimeUnit.SECONDS);

        try {
            assertThat(session.isOpen()).isTrue();

            String requestId = "it-" + UUID.randomUUID();

            session.sendMessage(new TextMessage("""
                {"type":"ping","requestId":"%s"}
                """.formatted(requestId)));

            // Wait for event via signal, never Thread.sleep.
            String incoming =
                receiver.messages.poll(5, TimeUnit.SECONDS);

            assertThat(incoming).isNotNull();

            JsonNode ack = json.readTree(incoming);
            assertThat(ack.path("type").asText())
                .isEqualTo("ack");
            assertThat(ack.path("requestId").asText())
                .isEqualTo(requestId);
            assertThat(ack.path("connectionId").asText())
                .isNotBlank();

        } finally {
            if (session.isOpen()) {
                session.close(CloseStatus.NORMAL);
            }
        }

        assertThat(
            receiver.closed.await(5, TimeUnit.SECONDS)
        ).isTrue();
    }

    private static final class CapturingClientHandler
            extends TextWebSocketHandler {

        final BlockingQueue<String> messages =
            new LinkedBlockingQueue<>();

        final CountDownLatch closed =
            new CountDownLatch(1);

        @Override
        protected void handleTextMessage(
                WebSocketSession session, TextMessage message) {

            messages.offer(message.getPayload());
        }

        @Override
        public void afterConnectionClosed(
                WebSocketSession session, CloseStatus status) {

            closed.countDown();
        }
    }
}
```

### 10.2. Why Does This Test Truly Verify the Protocol?

- `@SpringBootTest(RANDOM_PORT)` runs a real embedded HTTP/WebSocket server.
- `StandardWebSocketClient.execute(...)` opens a TCP connection to the real port, performs the HTTP Upgrade, and returns a session once the handshake succeeds.
- An allowed Origin is transmitted during the handshake.
- `session.sendMessage(...)` sends a WebSocket text message from client to server.
- `JsonEchoWebSocketHandler` parses the JSON and sends an ack back to **the exact session** that sent it.
- `BlockingQueue.poll(timeout)` awaits the message without fixed sleeps; assertions inspect the application payload.
- `session.close(...)` and the `closed` latch verify the client receives the termination callback; cleanup runs in `finally` even if an assertion fails.

Do not assume the server sent Close frame 1000 and that the client observed code 1000 solely because the test called `close(NORMAL)`. To prove a specific close code, record the `CloseStatus` in the client callback, verify state per contract, and distinguish network loss from graceful close.

### 10.3. What This Test Does Not Prove

- Production security using JWT/OAuth/session cookies.
- RDBMS transactions, Kafka/outbox, or message replay.
- STOMP `CONNECTED`, `SUBSCRIBE`, `MESSAGE` (the test uses raw JSON).
- Binary frame limits or WebSocket compression/fragmentation.
- Ingress proxies, `wss://` TLS termination, load balancers, or multi-node routing.

Never name a test `completeEndToEndOrderMessagingIT` if it only hits a ping/ack endpoint.

## 11. Negative Handshake Tests: Origin and Access Control

### 11.1. Disallowed Origin

With Section 9's configuration allowing only `http://localhost:3000`:

```java
@Test
void unapprovedOrigin_cannotOpenSocket() {
    StandardWebSocketClient client =
        new StandardWebSocketClient();

    WebSocketHttpHeaders headers = new WebSocketHttpHeaders();
    headers.setOrigin("https://untrusted.example");

    URI uri = URI.create(
        "ws://localhost:" + port + "/ws/echo"
    );

    assertThatThrownBy(() ->
        client.execute(
            new TextWebSocketHandler() {}, headers, uri
        ).get(5, TimeUnit.SECONDS)
    ).isInstanceOf(java.util.concurrent.ExecutionException.class);
}
```

This is a **snippet belonging inside the same test class** from Section 10, requiring static import of `assertThatThrownBy`. Wrapper exceptions may vary across servers/containers/libraries; the core objective is **failing to obtain an open `WebSocketSession`**, and if an exact HTTP 403 check is required, use a client/handshake probe that records HTTP status instead of hardcoding an implementation-specific exception chain.

### 11.2. Authentication/Authorization Differs from Origin

In a production endpoint test protected by Spring Security, use valid principal fixtures as well as rejected cases:

| Case | Expectation | Evidence |
|---|---|---|
| Missing credentials | Reject handshake or restrict session per contract | No authorized session established |
| Invalid/expired token | Reject or close per policy | No business messages; appropriate error |
| User A subscribes to channel A | Allowed | Event A arrives at A |
| User A tries to access channel B | Denied | No B events; authorization evidence |
| Invalid Origin with browser credentials | Rejected | Handshake fails |
| Token revoked after connecting | Revalidate/close per policy | Session closed or messages rejected |

Never test merely that a custom `userId` in JSON gets copied into session attributes: that is **client-claimed data**, not identity proof.

### 11.3. HTTP 401/403 Exists Only Before Upgrade

Once a WebSocket connection upgrades, the application cannot return HTTP 403 per JSON message as in REST. Post-handshake authorization failures should be expressed via STOMP `ERROR`/application error messages or Close frames depending on contract and security requirements.

## 12. Testing Session Isolation and Message Ordering

Two browser tabs belonging to one user create two distinct sessions; two different users must be isolated even more strictly.

### Case A: Two Sessions, Two requestIds

```text
Given:
  Session A open, client correlation=A
  Session B open, client correlation=B

When:
  A sends {"type":"ping","requestId":"req-A"}
  B sends {"type":"ping","requestId":"req-B"}

Then:
  A receives ack(req-A), not ack(req-B)
  B receives ack(req-B), not ack(req-A)
  A.connectionId != B.connectionId
```

### Case B: One Session Closes, the Other Keeps Working

```text
Given A/B connected
When A sends close(1000)
Then server removes A from active session registry
And B can still send ping and receive ack
And A must not receive future business events
```

### Case C: Message Ordering

WebSocket over TCP preserves byte/frame order on **a single connection**. However, applications may process messages asynchronously or fan out across sessions, so there is **no automatic system-wide total order**. When business rules require ordering:

- Add an `eventSequence` or aggregate version.
- Assert monotonic sequence per **key/orderId**, never randomly by wall-clock timestamps.
- Specify duplicate/out-of-order handling from Kafka, retries, or multi-node pushes.
- If only eventual consistency is needed, wait for final state within a finite deadline rather than demanding global message ordering.

### Concurrent Send Warning

In several Spring `WebSocketSession` implementations, multiple threads calling `sendMessage` concurrently on the same session require proper serialization/buffering policies. Spring provides `ConcurrentWebSocketSessionDecorator` to bound send time and buffer size. Integration tests should cover slow clients when broadcasting high volumes instead of assuming concurrent sends from worker threads are safe without bounds.

## 13. Disconnection and Recovery: Graceful, Abnormal, and Reconnect

### 13.1. Three Categories of Session Termination

| Type | Source | Appropriate Test |
|---|---|---|
| Graceful close | Client/server sends Close frame | Assert close code, session registry cleanup |
| Policy close | Bad payload, oversized frame, revoked user | Assert code/message/error per contract |
| Abnormal disconnect | Network drop, process crash, proxy timeout | Assert eventual cleanup, reconnect/replay policy |

If a client disconnects abruptly, the server may not get an immediate callback in all network failure modes; applications need heartbeats/idle timeouts and bounded cleanup. Tests must not wait forever for a callback when simulating a network drop.

### 13.2. Reconnect Does Not Equal Replay

WebSocket itself **does not guarantee** messages emitted while the client was disconnected are saved and resent. When business rules require history recovery, an application-level protocol is needed:

```json
{
  "type": "resume.v1",
  "lastSeenEventId": "evt-120",
  "requestId": "resume-req-1"
}
```

After reconnecting, the server can read from an outbox/event store and send missed events from the cursor. Tests must verify:

1. Client receives event 120, then disconnects.
2. DB/outbox commits events 121 and 122 while the client is offline.
3. Client reconnects with a valid principal and cursor 120.
4. Receives 121/122 per policy with nothing dropped; if duplicates can occur, client deduplicates by eventId.
5. Never receives events from another tenant/user.

**Never claim "WebSocket exactly-once" simply because a test received one message once.** End-to-end exactly-once involves durable storage, deduplication, consumer acknowledgments, replay, and idempotency outside the WebSocket protocol.

### 13.3. Reconnect Backoff

Production clients should retry/reconnect with backoff and jitter, bound attempts/elapsed time, and refresh auth tokens as needed. Tests must not trigger infinite connect loops when the server is down. Use clear deadlines, track attempt counts, and verify no leaked sessions accumulate across retries.

## 14. Heartbeats, Ping/Pong, and Idle Timeouts: Three Different Mechanisms

- **WebSocket Ping/Pong:** protocol-level control frames; often handled automatically by clients/containers.
- **STOMP heartbeats:** negotiated byte/signal frequency between STOMP peers after `CONNECT`/`CONNECTED`.
- **Application heartbeats:** business messages such as `{"type":"ping"}` verifying application logic; they do not substitute for protocol-level Ping/Pong or STOMP heartbeats.

### Idle Lifecycle Test

```text
Given: authenticated session open
And: server idle timeout = configured T
When: client sends no heartbeat/activity beyond T
Then: server closes or marks session stale per contract
And: active session state is cleaned
And: reconnect can establish a new session
```

Avoid `Thread.sleep(T + hugeMargin)` across the entire suite when short test timeouts can be configured and observed with a finite deadline. Regarding virtual time, remember that Reactor virtual schedulers do not speed up TCP, Tomcat, Jetty, or OS clocks.

### Note on STOMP

STOMP heartbeat negotiation can cause flaky tests if client/server schedulers are unstable in CI or the client library has no task scheduler enabled. Configure a `TaskScheduler` explicitly on `WebSocketStompClient` when testing heartbeats, rather than assuming it is active merely because `heart-beat` headers were requested.

## 15. STOMP Integration Tests: CONNECT, SUBSCRIBE, SEND, MESSAGE

A Spring STOMP application might register:

```java
@Configuration
@EnableWebSocketMessageBroker
class StompWebSocketConfiguration
        implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(
            StompEndpointRegistry registry) {
        registry.addEndpoint("/ws-stomp")
            .setAllowedOrigins("http://localhost:3000");
    }

    @Override
    public void configureMessageBroker(
            MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.enableSimpleBroker("/topic", "/queue");
        registry.setUserDestinationPrefix("/user");
    }
}
```

With `@MessageMapping("/ping")`, clients send `SEND destination:/app/ping`; the controller may use `@SendTo("/topic/pong")`. **This is an illustrative configuration**; do not assume it tests a broker relay, persistence, or user authorization.

### Testing with `WebSocketStompClient`

A STOMP test should use a client that speaks STOMP frames instead of parsing manually in a raw `TextWebSocketHandler`. Skeleton example:

```java
StandardWebSocketClient transport =
    new StandardWebSocketClient();

WebSocketStompClient stomp =
    new WebSocketStompClient(transport);

stomp.setMessageConverter(
    new MappingJackson2MessageConverter()
);

BlockingQueue<PongMessage> replies =
    new LinkedBlockingQueue<>();

StompSessionHandler handler = new StompSessionHandlerAdapter() {};
StompHeaders connectHeaders = new StompHeaders();
connectHeaders.add("accept-version", "1.2");

StompSession session = stomp.connectAsync(
        "ws://localhost:" + port + "/ws-stomp",
        new WebSocketHttpHeaders(),
        connectHeaders,
        handler
    ).get(5, TimeUnit.SECONDS);

try {
    session.subscribe("/topic/pong", new StompFrameHandler() {
        @Override
        public Type getPayloadType(StompHeaders headers) {
            return PongMessage.class;
        }

        @Override
        public void handleFrame(
                StompHeaders headers, Object payload) {
            replies.offer((PongMessage) payload);
        }
    });

    // Synchronization is needed to ensure the subscription is
    // active before SENDing events (receipt/ack per contract).
    session.send("/app/ping", new PingMessage("it-1"));

    PongMessage actual =
        replies.poll(5, TimeUnit.SECONDS);

    assertThat(actual).isNotNull();
    assertThat(actual.requestId()).isEqualTo("it-1");
} finally {
    session.disconnect();
    stomp.stop();
}
```

This code is a **guiding skeleton** using Spring 6.1+/STOMP client APIs; it needs matching imports, `PingMessage`/`PongMessage` DTOs, controllers/routes, Origin, and auth fixtures. Some library versions differ on `connect`/`connectAsync`; match your project version. `connectHeaders` can carry broker-required headers; never trust a client-provided `userId` header for authentication.

**Important race:** `session.subscribe(...)` returning a client subscription handle does not mean the server has processed the subscription by the time the call returns. Sending an event immediately can cause the client to miss it. Wait for subscription readiness (STOMP `receipt` supported by the broker or an application-level ready/ack) before the Act phase; never paper over it with `Thread.sleep(500)`.

### STOMP Acknowledgment Is Not Business Commit

STOMP `ACK`/`NACK` semantics depend on the broker and subscription mode (auto/client/client-individual). It does not prove a PostgreSQL business transaction committed or that the client rendered the message. When end-to-end confirmation is needed, add business receipts/acks and outbox/DB assertions.

## 16. Connecting WebSocket to APIs, PostgreSQL, and Kafka in Integration Tests

Real systems normally emit notifications after an order commits rather than immediately inside an echo handler. Example flow:

```mermaid
sequenceDiagram
    participant C as WebSocket client
    participant W as Spring WebSocket gateway
    participant A as HTTP Order API
    participant D as PostgreSQL
    participant O as Outbox relay
    participant K as Kafka
    participant L as Event listener
    C->>W: HTTP Upgrade / Connect
    W-->>C: Session established
    C->>W: Subscribe order notifications
    W-->>C: Ready/receipt per contract
    C->>A: POST /api/orders requestId=R
    A->>D: INSERT order + outbox transaction
    D-->>A: COMMIT
    A-->>C: HTTP 201 orderId
    O->>D: Read committed outbox event
    O->>K: Publish OrderCreated eventId=E
    K->>L: Consume event E
    L->>W: Push to authorized session(s)
    W-->>C: order.status.v1 (E, R)
    C->>C: Assert eventId/requestId/status
```

This is an **asynchronous** design; the order between the HTTP response and the WebSocket notification is not always fixed when work proceeds in parallel. Tests must specify an explicit contract: the API returns 201 after commit while the notification arrives eventually within a deadline, or the API returns 202 while processing.

### 16.1. Three Kinds of Evidence to Separate

| Boundary | Assertion | Not Yet Proven |
|---|---|---|
| WebSocket handshake | Session open, right principal | Whether subscriptions/notifications work |
| HTTP → PostgreSQL | Order/outbox row committed for `requestId` | Whether Kafka relay published event |
| Kafka → listener → socket | Client receives event with `eventId`/`orderId`, right user | Whether offline clients receive replay |
| Reconnect/replay | Cursor, dedup, missed events | Whole-system exactly-once unless proven |
| Security | User B does not receive A's events | No leaks on other destinations if untested |

### 16.2. PostgreSQL and Kafka Testcontainers

A test class might look like:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderWebSocketMessagingIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Depending on Testcontainers library/version:
    // static KafkaContainer kafka = ...;

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );

        // When actually using KafkaContainer:
        // registry.add("spring.kafka.bootstrap-servers",
        //              kafka::getBootstrapServers);
    }

    // Real WebSocket client + real HTTP client.
    // 1) seed committed DB fixture;
    // 2) connect + wait for subscription-ready;
    // 3) HTTP POST /api/orders;
    // 4) JDBC assert order/outbox commit;
    // 5) await message via BlockingQueue/Awaitility;
    // 6) assert eventId/requestId and tenant ownership;
    // 7) disconnect/cleanup.
}
```

This is a **structural skeleton**, not a standalone compilable class: add Kafka container lifecycle, fixtures, security clients, STOMP/raw WebSocket implementations, broker readiness, and product assertions. Never claim Kafka is real if the Kafka container/config is commented out. Choose a Testcontainers Kafka module compatible with your version and container image.

### 16.3. Fixtures, Transactions, and Async Kafka

- A fresh PostgreSQL container does not mean migrations ran; verify Flyway/Liquibase versions and schemas.
- Fixtures must **commit** before HTTP server threads or Kafka listeners read them.
- `@Transactional` on JUnit does not roll back HTTP server or consumer thread transactions.
- A DB rollback does not unsend an already-published Kafka message.
- Outbox relays can redeliver messages on retry; test `eventId` and consumer idempotency when required by business rules.
- Use isolated DBs/schemas/topics/consumer groups per test class to minimize cross-test contamination.
- Never delete rows/projections while consumers are still processing events from an earlier scenario.
- When final state is eventually consistent, use finite deadlines + ID-scoped queries rather than demanding fixed millisecond latencies.

## 17. Avoiding Races: Connect and Subscribe Must Be Ready Before Publishing

A test can fail intermittently even when the product is bug-free:

```text
JUnit: connectAsync completes
JUnit: SUBSCRIBE /topic/orders
JUnit: immediately POST /api/orders
Server: publishes OrderCreated
Broker: subscription processed later
Client: no MESSAGE received
```

The bug here lies in **test/fixture timing**, not a lost business event under valid contract usage.

### Reliable Ways to Build a Readiness Barrier

1. **Application-ready acknowledgment:** client sends `subscribe.v1`, server replies `subscription.ready.v1` once registered.
2. **STOMP receipt:** if the broker/STOMP config supports receipts on subscribe, await `RECEIPT` before the Act step.
3. **Replay/cursor:** design event streams with replay so clients can recover events emitted before the subscription became active.
4. **Client-side ready state:** valid only if the implementation proves the broker/handler is ready; local callback completion does not always equal server readiness.

**Never use `Thread.sleep(1000)` as your primary synchronization.** It wastes time and offers no guarantee under CI load.

### Awaitility or BlockingQueue

For Java WebSocket client callbacks on another thread from JUnit, `BlockingQueue.poll(5, SECONDS)` is a clean waiting mechanism. When asserting database projections, use Awaitility:

```java
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM order_projection
            WHERE event_id = ?
            """,
            Long.class, eventId
        );
        assertThat(count).isEqualTo(1L);
    });
```

Use polling only when genuine eventual consistency exists; for synchronous API commits, querying directly after the response is clearer. Timeouts must be large enough to distinguish slow apps from poorly synchronized harnesses.

## 18. Backpressure, Message Sizes, and Slow Clients

WebSockets hold long-lived connections, so a single slow client can cause buffer buildup or degrade throughput.

### Essential Cases for High-Volume Push Systems

| Case | Goal | Observation |
|---|---|---|
| Text message over size limit | Protect memory/CPU | Close 1009 or error policy; server stays healthy |
| Binary frame to text-only handler | Prevent wrong format parsing | Unsupported data or close per contract |
| Burst of 100 messages | Verify routing and bounded queues | No events lost outside delivery policy |
| Very slow reading client | Buffer/send timeout | Connection bounded/dropped cleanly, no OOM |
| Two sessions for same user | Fan-out to all or one per contract | No cross-tenant/user mixing |
| Ping/Pong timeout | Liveness/cleanup | Stale session released |
| Client cancels/closes while server sends | Race-safe cleanup | No dead session retained, no retry spam |

**Never assume a successful `sendMessage` return means the client processed the message.** It may only indicate data entered the send layer or buffer. If business rules require end-user application acknowledgment, define an explicit ack message.

### App Limits vs. Container Limits

Spring handlers/session decorators, servlet containers, reverse proxies, and brokers can have **different buffer and time limits**. Embedded-server integration tests catch local bugs; production topologies with proxies/ingress may enforce tighter idle timeouts. Verify deployment configs in appropriate system tests.

## 19. Tracing and Diagnosing Failures from Handshake to Event

When a test fails, "WebSocket timeout after 5 seconds" is not enough. Capture a minimal diagnostic bundle (sanitized of sensitive data):

| Phase | Data to Retain | Typical Failure |
|---|---|---|
| Handshake | Endpoint path, scheme, Origin, subprotocol, HTTP result | 403, wrong path, TLS handshake |
| Session | Connection ID/test ID, principal/tenant, open/close timestamps, close code | Session leak, reset race |
| Subscription | Destination, subscription ID, receipt/ready state | Missed event because subscribe wasn't active |
| Send/receive | `type`, `eventId`, `requestId`, sequence, direction | Wrong user, duplicate, malformed payload |
| Persistence | DB image/schema version, row/outbox state | Uncommitted event, rollback |
| Messaging | Topic, group, key, offset, consumer readiness | Consumer lag, missed partition assignment |
| Timing | Timeouts, deadlines, retry/reconnect attempts | Heartbeat/idle, CI load |
| Security | Authorized principal/roles without tokens | Cross-tenant data leak |

Never save raw bearer tokens, real cookie values, raw PII, or full sensitive payloads in CI artifacts. Log correlation IDs, message types, and sanitized field values sufficient to reproduce.

### Distinguishing Four Failure Layers

1. **Provisioning:** Docker/DB/Kafka/WebSocket server not ready.
2. **Handshake/auth:** request rejected before WebSocket session opened.
3. **Session/protocol:** connected, yet STOMP CONNECT/SUBSCRIBE or frame handling failed.
4. **Business integration:** event/DB outcome wrong after preconditions were valid.

Fix the layer indicated by the evidence; do not blindly increase all timeouts when the real failure is Origin policy or a missing subscription receipt.

## 20. Recommended Test Matrix for Your Suite

| Test Case | Test Type | What Must Be Asserted |
|---|---|---|
| Valid Origin, handshake succeeds | Live WebSocket | Open session, correct endpoint |
| Blocked Origin | Live WebSocket | Handshake fails, no authorized session |
| Missing/bad credentials | Live WebSocket + security | Rejected or error per policy |
| Raw JSON `ping` → `ack` | Live WebSocket | Accurate type/requestId/correlation |
| Malformed JSON / unknown version | Live WebSocket | Error/close policy, no leaked session |
| Two independent sessions | Live WebSocket | Acks isolated; closing A leaves B intact |
| Normal close 1000 | Live WebSocket | Client/server cleanup per lifecycle |
| Idle/heartbeat | Timed integration | Appropriate close/reconnect, finite deadline |
| STOMP CONNECT/SUBSCRIBE | STOMP client | Accurate CONNECTED/receipt/route |
| SEND/MESSAGE | STOMP client | Accurate destination, payload, headers, subscription |
| HTTP create order → WebSocket notification | Full integration | HTTP/DB commit, matching eventId/requestId received |
| Kafka duplicate/replay | Broker integration | Key-based idempotency/ordering, no duplicate side effects |
| User A/B isolation | Security integration | No cross-user/tenant messages |
| Reconnect/replay | State/recovery integration | Cursor, missed events, and dedupe per contract |
| Burst/slow client | Load/robustness integration | Bounded queues/memory, close/error policy |
| Multi-node routing/WSS proxy | System integration | TLS, sticky sessions, or shared broker routing |

**Not every test needs to run on every pull request.** Keep a small socket/contract integration set running frequently, and run load/reconnect/multi-node scenarios in dedicated pipelines. Never collapse everything into unit tests and claim the protocol was verified.

## 21. Common Mistakes and How to Fix Them

### Mistake 1 — "We received HTTP 101 so notifications work"

Handshake only verifies the connection upgraded. **Fix:** continue checking session lifecycle, subscription readiness, and correlated messages.

### Mistake 2 — Using a Mock `WebSocketSession` to Prove Real TCP/WebSocket

Mocks skip HTTP Upgrade, Origin/TLS, and network framing. **Fix:** use `StandardWebSocketClient` or an equivalent client against `RANDOM_PORT`.

### Mistake 3 — Calling JSON `{"type":"ping"}` a WebSocket Ping

That is an application message; Ping/Pong control frames have separate semantics. **Fix:** separate protocol-level liveness from app-level health messages.

### Mistake 4 — Sending an Event Right After `subscribe()` and Seeing Intermittent Timeouts

The subscription may not be active on the server/broker yet. **Fix:** await a receipt, application-ready signal, or cursor replay.

### Mistake 5 — Trusting `Origin` as User Authentication

Non-browser clients can spoof Origin. **Fix:** enforce authentication/authorization separately and verify tenant and principal on the server.

### Mistake 6 — Trusting Client `userId` to Route Private Messages

Clients can tamper with JSON fields. **Fix:** derive user identity from the authenticated principal and enforce destination authorization.

### Mistake 7 — Closing Every Business Error with Code 1006

1006 denotes abnormal closure and **must never be sent** in a Close frame. **Fix:** return application error messages or valid close codes per policy.

### Mistake 8 — Skipping Session/Consumer Cleanup When a Test Fails

Lingering sockets can receive events from the next test and make suites flaky. **Fix:** use `try/finally`, close sessions, wait for lifecycle completion, and dispose test resources.

### Mistake 9 — Using `Thread.sleep` to Wait for Kafka Events

Sleeping does not prove listener/topic/subscription readiness. **Fix:** use readiness barriers and eventual assertions with bounded deadlines.

### Mistake 10 — Assuming Global Message Order Matches Send Order

A single connection preserves transport order, whereas fan-out, concurrent producers, and Kafka partitions have separate ordering rules. **Fix:** use event sequences or aggregate keys and test the true ordering scope.

### Mistake 11 — Sending Ack Before DB Commit and Calling It "Saved Successfully"

Ack may only mean accepted. **Fix:** distinguish `accepted`/`committed` message types or read the committed database.

### Mistake 12 — Running Only with Simple Broker and Claiming Cluster Readiness

One instance proves nothing about multiple nodes, proxies, or broker relays. **Fix:** run system tests on the matching topology.

## 22. Practice Exercise: From Handshake to OrderCreated Notification

**Context:** A Spring Boot application provides:

- Raw endpoint `/ws/echo` for transport and session checks.
- STOMP endpoint `/ws-stomp` (if STOMP is used) for notifications.
- HTTP `POST /api/orders`, PostgreSQL `purchase_order`, and `outbox_event`.
- Kafka event `OrderCreated`, with a listener pushing `order.status.v1` to authorized WebSocket users.

### Task A — Handshake and Raw Messages

**Given:** origin `http://localhost:3000` is allowed.

**When:** `StandardWebSocketClient` connects to `ws://localhost:<port>/ws/echo` and sends `{"type":"ping","requestId":"R"}`.

**Then:** connection succeeds, receives `ack` with matching `R` and a non-blank `connectionId`. Close session with 1000 and assert callback/cleanup. With a disallowed Origin, connection must be rejected.

### Task B — Two Sessions, No Message Mixing

**Given:** sessions A and B are open.

**When:** A sends `requestId=A`, B sends `requestId=B`.

**Then:** each session receives only its own ack. Close A, send again from B, and verify B still works. Never rely on session ID as user identity.

### Task C — STOMP Readiness

**Given:** an authenticated client connects via STOMP and subscribes to `/user/queue/orders`.

**When:** the broker/app confirms the subscription is active, then HTTP POST creates an order.

**Then:** the client receives one `order.status.v1` message with matching `requestId`/`eventId`/user, and never another user's events. Wait for readiness before POST rather than sleeping.

### Task D — HTTP / DB / Kafka / WebSocket

**Given:** PostgreSQL Testcontainers is migrated and fixtures are committed; Kafka broker/listener is ready; WebSocket client is subscribed.

**When:** creating an order with `requestId=R` via HTTP.

**Then:** DB contains one order and outbox row per contract; Kafka event is consumed; WebSocket client receives the notification carrying `R` and the same `eventId`; no "committed" notification is sent if DB rolls back.

### Task E — Reconnect and Replay

**Given:** client receives through event 120, then disconnects; while offline, the system commits events 121 and 122.

**When:** client reconnects and sends cursor 120.

**Then:** per replay contract, client receives 121/122, deduplicates any duplicates, and never receives another tenant's events. If the system **does not support replay**, document the actual committed behavior instead of writing an impossible test.

### Evidence Sheet

| Boundary | Expected | Evidence |
|---|---|---|
| HTTP handshake | Upgraded/blocked accurately | Live client connect result/status |
| Session lifecycle | Open → send/receive → close | Handler callbacks, queue/latch |
| STOMP session | CONNECTED, SUBSCRIBE ready | Receipt/ready signal, subscription ID |
| Business payload | type, eventId, requestId, tenant | JSON/STOMP headers and body assertions |
| PostgreSQL | Order/outbox committed or rolled back | JDBC readback by requestId |
| Kafka | Published/consumed with matching eventId | Topic/group/consumer evidence |
| Security | User A does not receive B | Auth fixtures + negative routing |
| CI | Tests actually run and clean up | JUnit XML, resource lifecycle, sanitized logs |

**Passing criteria:** at least one test must connect over a **real WebSocket socket**, exchange application messages, and close cleanly; for full integration, include clear DB/broker readback and explicitly identify any mocked boundaries.

## 23. Pre-Merge Review Checklist

- [ ] Does the test name state clearly whether it tests handshake, session, STOMP, messages, or full workflow?
- [ ] Does the client really connect via `ws://`/`wss://` to a server, not just mock a session?
- [ ] For HTTP/1.1 Upgrade, is 101 distinguished from STOMP CONNECTED?
- [ ] Are Origin/auth/subprotocols verified when part of the contract?
- [ ] Are Origin and client `userId` avoided as authentication substitutes for a real principal?
- [ ] Do tests distinguish raw JSON messages, WebSocket Ping/Pong, and STOMP heartbeats?
- [ ] Does the message schema include type/version/eventId/requestId, validation, and error policy?
- [ ] Do request/ack tests correlate accurately without mixing two sessions?
- [ ] Are sockets closed and resources cleaned up in `finally` even when assertions fail?
- [ ] Are close codes, timeouts, and abnormal disconnects interpreted per protocol?
- [ ] With STOMP, is subscription readiness confirmed **before** publishing?
- [ ] Are `Thread.sleep` calls avoided as barriers for async events?
- [ ] Are finite timeouts applied to connect, message polling, heartbeats, and eventual state?
- [ ] Does multi-client/user/tenant isolation include negative test cases?
- [ ] Are exactly-once/replay claims withheld unless persistence + deduplication policies exist?
- [ ] When PostgreSQL is present, are migrations and fixtures committed and state queried after the use case?
- [ ] When Kafka/outbox is present, are producer, listener, socket send, and client business ack separated?
- [ ] Are concurrency, send buffers, and backpressure bounded under heavy push?
- [ ] Do tests pass reliably standalone, in suites, and in CI with dynamic ports?
- [ ] Do Spring TestContext caches and container/socket lifecycles avoid holding stopped endpoints?
- [ ] Are auth tokens/cookies, PII, and sensitive payloads excluded from artifacts?
- [ ] Do JUnit/Gradle/Maven discovery runs actually execute the tests without skipping due to Docker/network issues?

## 24. Self-Check Questions

**1. What status code does an HTTP/1.1 WebSocket handshake return on successful upgrade?** `101 Switching Protocols`. WebSocket over other HTTP mechanisms may use different handshakes.

**2. Is `Sec-WebSocket-Key` a credential?** No. It is a protocol handshake nonce used to compute `Sec-WebSocket-Accept`.

**3. Does receiving 101 prove STOMP is CONNECTED?** No. STOMP CONNECT/CONNECTED happens after the WebSocket transport opens.

**4. Once STOMP `SUBSCRIBE` returns, has the server definitely processed the subscription?** Not by default. You need a receipt, application-ready signal, or contract synchronization mechanism.

**5. Is JSON `{"type":"ping"}` the same as a WebSocket Ping frame?** No. One is an application text message; the other is a WebSocket control frame.

**6. Is `session.getId()` a userId?** No. Session ID identifies one connection; users can have multiple sessions, and reconnects generate new IDs.

**7. Does the Origin header replace authentication?** No. Non-browser clients can spoof Origin; separate server-side authentication and authorization are required.

**8. After HTTP 101, can the server return HTTP 403 for each business message?** Not via ordinary HTTP responses on the upgraded connection; use application error messages, STOMP ERROR frames, or close policies.

**9. Can close code 1006 be sent in a Close frame?** No. It represents abnormal closure observed locally on the receiving side.

**10. Does a successful `sendMessage` prove the client displayed the notification?** No. It is neither an application acknowledgment nor durable delivery.

**11. Why might a WebSocket test time out even when the event was published?** Subscription wasn't active yet, wrong route, user/tenant mismatch, broker/consumer unready, or event arrived while the client was offline.

**12. Is message order across two sessions guaranteed to match order on one TCP connection?** No. Ordering must be defined per session, producer, partition, or aggregate key depending on architecture.

**13. If a client is offline when Kafka emits an event, does WebSocket replay it automatically?** No. The application must implement an event store, cursor, replay, and deduplication.

**14. Does JUnit's `@Transactional` roll back DB rows committed by the HTTP server?** Not when the server handles transactions on its own thread; clean up explicitly and assert after commit.

**15. Why do full WebSocket integration tests also need PostgreSQL/Kafka assertions?** Because receiving a frame does not prove data/transactions/brokers behaved properly; outcomes must be observed at each protected boundary.

**16. When should you use Spring `StandardWebSocketClient`?** When testing raw WebSocket sockets and handlers; for STOMP messaging, use a STOMP-aware client such as `WebSocketStompClient`.

**17. Does `@SpringBootTest(RANDOM_PORT)` test production ingress/TLS?** Not by default. It tests the embedded server on a test port; proxies, ingress, WSS, and multi-node topologies require dedicated system tests.

**18. What matters most when testing WebSocket?** Separating handshake, session, subscription, business messages, and persistence/delivery—asserting each boundary accurately instead of inferring everything from one signal.

**Conclusion:** WebSocket starts with an **HTTP/1.1 Upgrade handshake**, then maintains a **bidirectional session** exchanging text/binary/control frames and optionally running STOMP at the application layer. A trustworthy integration test does not stop at connection establishment: it opens real sockets, tests session lifecycles, message schemas/correlation, security, and subscription readiness, handles close/reconnect properly, and observes PostgreSQL/Kafka when notifications depend on transactions or brokers. With Spring TestContext, JUnit, Testcontainers, and isolated fixtures, your test suite provides sound evidence at every boundary and runs repeatably in CI.
