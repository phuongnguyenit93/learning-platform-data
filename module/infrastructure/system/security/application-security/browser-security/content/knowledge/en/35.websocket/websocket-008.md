# WebSocket abuse: identifying and preventing abuse of real-time connections

## Learning objectives

After this lesson, learners will be able to:

1. Describe the WebSocket handshake, `ws`/`wss` connections, and long-lived connection lifecycles.
2. Explain why Same-Origin Policy and CORS do not automatically protect servers from Cross-Site WebSocket Hijacking (CSWSH).
3. Verify Origin using an exact allowlist and distinguish Origin validation from user authentication.
4. Design authentication using sessions, cookies, or short-lived tickets without exposing credentials in URLs/logs.
5. Enforce per-message permissions and validate schemas, sizes, and data types.
6. Prevent injection, DOM XSS, replay, message flooding, and resource exhaustion.
7. Cap connection counts, message rates, frame sizes, queues, and idle time.
8. Design heartbeats, reconnects, session revocation, and idempotent message handling.
9. Combine CSP `connect-src`, TLS, reverse proxies, logging, and monitoring to protect WebSocket endpoints.
10. Test abuse scenarios in staging environments using DevTools and controlled testing tools.

> **Context:** The Browser Security module analyzes security boundaries between browsers, origins, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; while practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical verification. WebSocket opens a long-lived bidirectional communication channel, so protection must cover the handshake, every message, and the entire connection lifecycle.

## 1. WebSocket and its attack surface

WebSocket is a bidirectional communication protocol between a client and a server over a long-lived connection. After the handshake, both sides can exchange messages back and forth without creating a new HTTP request for each exchange.

Applications commonly use WebSocket for:

- Chat and real-time notifications.
- Dashboards and continuous status updates.
- Multiplayer games.
- Trading or high-frequency market data.
- Collaboration tools, simultaneous editing, and device monitoring.

A WebSocket connection can stay open much longer than an ordinary HTTP request. This introduces distinct risks:

- Cookies or sessions can expire while the socket stays open.
- User permissions can change after the handshake.
- A client can send rapid messages or oversized payloads.
- The server must retain memory, file descriptors, queues, and state per connection.
- Connections can be held open by slow or inactive clients.
- XSS can leverage the page's privileges to open sockets and send messages.
- A malicious page can try opening a socket to another service using the victim's cookies.

Checking only the handshake is insufficient. Every message and business operation over the socket must be treated as a request needing authentication, authorization, validation, and resource limits.

## 2. How does the WebSocket handshake work?

In HTTP/1.1, the client typically begins with an Upgrade request:

    GET /realtime HTTP/1.1
    Host: socket.example.test
    Upgrade: websocket
    Connection: Upgrade
    Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
    Sec-WebSocket-Version: 13
    Origin: https://app.example.test

The server accepts the handshake with a corresponding response:

    HTTP/1.1 101 Switching Protocols
    Upgrade: websocket
    Connection: Upgrade
    Sec-WebSocket-Accept: ...

Once the handshake succeeds, both sides exchange WebSocket frames over that connection.

A browser can initiate a connection with:

    const socket = new WebSocket(
      "wss://socket.example.test/realtime"
    );

`ws://` URLs do not encrypt transport. Production should use `wss://` to protect data and credentials in transit via TLS.

### Handshake is not login

HTTP 101 only indicates the server agreed to switch protocols. It does not prove the sender is a valid user or has permission to access channels.

The server must authenticate before allowing business operations. If the architecture authenticates after the socket opens, the connection must start in an unauthenticated state with a short timeout and accept only defined authentication messages. Never process business messages before authentication completes.

### WebSocket and HTTP/2

WebSocket does not always use HTTP/1.1 Upgrade. In some HTTP/2 architectures, connections can be established via extended CONNECT depending on browser, server, and proxy support. Never hard-code an assumption that every handshake is a GET returning status 101 when observing multi-protocol infrastructure.

## 3. CSWSH: Cross-Site WebSocket Hijacking

Cross-Site WebSocket Hijacking (CSWSH) occurs when an attacker-controlled website opens a WebSocket to a victim service and the browser automatically sends matching cookies/sessions in the handshake. If the server accepts the connection without validating Origin and lacks appropriate CSRF defenses, the attacker's page can communicate over the socket under the victim's session identity.

Example scenario:

1. The user logs into `app.example.test`.
2. The browser holds a valid session cookie for `socket.example.test` or an appropriate domain.
3. The user opens `attacker.example`.
4. JavaScript on the attacker page creates a WebSocket to the application's real-time service.
5. If cookies are sent and the server does not verify Origin, the connection can be accepted using the user's session.
6. The attacker page can send messages and read messages returned by the server over the socket.

### Why is Same-Origin Policy insufficient?

Same-Origin Policy restricts scripts from reading data from other origins across many APIs. However, WebSocket has its own rules: browsers permit pages to open connections to cross-origin WebSocket endpoints. The server must decide whether to accept the incoming Origin.

Once the handshake succeeds, the page that opened the socket can read messages received on that very socket. Thus, you must never assume Same-Origin Policy automatically blocks CSWSH.

### Why does CORS not protect WebSocket?

The WebSocket handshake does not use the CORS preflight/response mechanism like standard Fetch or XHR. Servers cannot rely on `Access-Control-Allow-Origin` in place of Origin validation.

- There is no standard CORS `OPTIONS` preflight for WebSocket handshakes.
- `Access-Control-Allow-Origin` is not a WebSocket origin control mechanism.
- Browsers send `Origin` in the handshake; the server must validate it itself.
- Servers must still authenticate sessions and enforce authorization.

HTTP API CORS policies may still be needed for other endpoints, but they do not replace Origin validation on WebSocket endpoints.

## 4. Verifying Origin with an exact allowlist

Browsers send the `Origin` header in the WebSocket handshake. The server should compare it against a list of allowed origins.

Example:

    const allowedOrigins = new Set([
      "https://app.example.test",
      "https://admin.example.test"
    ]);

    function isAllowedOrigin(origin) {
      return typeof origin === "string" &&
        allowedOrigins.has(origin);
    }

Match the exact origin including scheme, host, and port. Never check only whether the hostname ends with `example.test`.

### Dangerous checks

Do not use simple suffix checks:

    origin.endsWith("example.test")

Because an attacker could use a hostname such as:

    https://example.test.attacker.invalid

Do not use substring containment:

    origin.includes("example.test")

Do not accept every Origin:

    Access-Control-Allow-Origin: *

The header above is not a way to verify WebSocket Origin.

Never reflect an arbitrary Origin from the request into the response or allowlist. If the server echoes back whatever origin the client sent without checking, attackers can add themselves to the permitted list.

### Null Origin and missing Origin

Some browsing contexts can send an Origin of `null`, such as documents with opaque origins. Requests from non-browser clients can also omit Origin.

For endpoints intended for browser apps:

- Reject `null` Origin unless a specific evaluated use case exists.
- Reject missing Origin if the application protocol requires a browser Origin.
- Never automatically allow `null` to support sandboxed iframes or file URLs.
- If supporting native clients, design a separate authentication mechanism instead of relaxing the browser Origin allowlist.

### Origin validation is not authentication

The Origin header is a signal about the initiating source in a browser. Non-browser clients can craft or spoof this header. Therefore:

- An Origin allowlist helps prevent CSWSH from browsers.
- Sessions/tokens authenticate client identity.
- Authorization decides what the client is allowed to do.
- Rate limits and quotas control usage volume.

Never use Origin as the sole proof that a client is a legitimate user or application.

## 5. Secure WebSocket authentication

The browser WebSocket API does not provide an arbitrary parameter to set the `Authorization` header like many HTTP clients. Therefore, choose an appropriate authentication model.

### Model 1: session cookies

If the web app and WebSocket endpoint use session cookies, the server can authenticate the session during the handshake:

- Cookies should have `Secure` and `HttpOnly`.
- Use `SameSite` suited to the architecture and navigation flows.
- Scope cookie `Domain`/`Path` strictly to what is required.
- The server must verify the Origin allowlist before accepting the socket.
- The server must verify the session remains active.
- Never assume cookie presence is enough; verify the session on the backend.

`HttpOnly` prevents JavaScript from reading cookies directly, but does not prevent XSS from acting through the user's session. XSS prevention remains a separate requirement.

### Model 2: short-lived, single-use tickets

If the WebSocket endpoint is on a separate origin or session cookies cannot be used by design:

1. The browser calls an authenticated HTTPS endpoint to request a ticket.
2. The server generates a random, very short-lived, single-use ticket.
3. The ticket is bound to the user, audience, purpose, and potentially channel.
4. The browser uses the ticket to open the WebSocket.
5. The WebSocket server verifies the ticket and marks it used before granting access.

Tickets must have strong entropy, a short TTL, an explicit audience, and no reuse. If the ticket appears in the query string, reverse proxies, servers, APM, and access logs can record the URL; redaction is required across all logging layers, and mechanisms avoiding long-lived credentials in URLs are preferred.

### Avoid long-lived tokens in query strings

Avoid using:

    wss://socket.example.test/realtime?access_token=LONG_LIVED_TOKEN

URLs can be recorded in:

- Reverse proxy access logs.
- WebSocket server logs.
- APM and tracing.
- Error reports or debug output.
- Connection monitoring systems.

If forced to use a ticket in the URL, use only short-lived, single-use, audience-restricted tickets and redact logs. Never use refresh tokens or long-lived bearer tokens.

### Subprotocols are not an authentication mechanism

WebSocket has the `Sec-WebSocket-Protocol` header to negotiate subprotocols:

    const socket = new WebSocket(
      "wss://socket.example.test/realtime",
      ["shop-events-v2"]
    );

The server should select only a subprotocol from the list requested by the client that the server actually supports. Never use the subprotocol name as a secret or proof of authorization. This value can appear in handshakes/logs and does not replace authentication.

### Post-open socket authentication

Some systems send an initial auth message after connecting:

    socket.send(JSON.stringify({
      type: "authenticate",
      ticket: oneTimeTicket
    }));

If choosing this approach:

- Keep the connection in an unauthenticated state.
- Accept only `authenticate` messages before a deadline expires.
- Cap message size and attempt counts.
- Emit no private data before authentication succeeds.
- Mark the ticket single-use on the server.
- Close the socket if authentication fails or times out.

Tickets can still be read by same-origin JavaScript if XSS occurs. Prefer session architectures that minimize credentials exposed to JavaScript whenever possible.

## 6. Cookies, SameSite, and CSRF defense

Browsers can send matching cookies during the WebSocket handshake. Consequently, if the server relies on session cookies without validating Origin, CSWSH can occur.

### SameSite reduces risk but does not replace Origin validation

SameSite governs sending cookies in same-site/cross-site contexts per cookie rules. It is a helpful defense layer, but:

- Real domain/site boundaries must be evaluated.
- Subdomains on the same site are not necessarily the same origin.
- Deployment flows and browser privacy policies can vary.
- Cookies may require `SameSite=None; Secure` for certain cross-site integrations.
- Never treat SameSite as the sole defense against CSWSH.

The strong server-side control is verifying an exact Origin allowlist in the handshake alongside session authentication.

### No default CSRF token in WebSocket

The WebSocket protocol does not automatically provide CSRF tokens for applications. If using session cookies, design CSWSH defenses:

1. Check Origin during the handshake.
2. Authenticate the session on the server.
3. Reject unknown, `null`, or missing Origins per policy.
4. Emit no data before authentication completes.
5. Check permissions for every channel and message.
6. Use short-lived tickets or session-bound nonces if the architecture requires an extra verification layer.

Custom CSRF headers cannot be arbitrarily set via the browser WebSocket constructor. Never blindly copy XHR's `X-CSRF-Token` solution directly to WebSocket.

## 7. Per-message authorization

An authenticated socket does not mean every message is authorized. A user may have permission to read a channel without permission to publish, or permissions may change while the connection stays open.

Example message:

    {
      "type": "subscribe",
      "channel": "orders:customer-123"
    }

Do not trust the channel sent by the client. The server must verify the current user has permission to read that specific resource.

### Never trust userId, role, or tenantId from clients

Unsafe example:

    {
      "type": "delete-order",
      "userId": "admin",
      "role": "administrator",
      "orderId": "123"
    }

Clients can modify any field in a message. The server must retrieve user identity, role, and tenant from the verified session/token, then check ownership of `orderId` on the backend.

### Check permissions per action type

| Message | Required check |
| --- | --- |
| subscribe | Does the user have permission to read the channel/resource? |
| publish | Does the user have permission to send data into the channel? |
| update | Does the user have permission to modify the specific object and fields? |
| delete | Does the user have permission to delete the object? |
| admin action | Do server-side roles and policies permit it? |
| presence | Is the user permitted to view the member list? |

Never rely on the fact that a client successfully subscribed to permit every action on that channel.

### Revalidate permissions and sessions

For long-lived sockets:

- Monitor session expiration and revocation.
- Close the socket when the user logs out.
- Update or revoke channel subscriptions when roles change.
- Check permissions at the moment sensitive messages are processed.
- Enforce a maximum connection age if needed.

Never authenticate once at handshake and preserve permissions indefinitely.

## 8. Message validation and payload limits

Every message from a client is untrusted input. Never parse and trust the entire object.

Example message schema:

    {
      "type": "chat.send",
      "version": 1,
      "messageId": "a1b2c3",
      "roomId": "room-42",
      "text": "Xin chào"
    }

The server should verify:

- The message is valid JSON if the protocol requires JSON.
- The root value is an object of the expected type.
- `type` is in the allowlist.
- `version` is supported.
- Required fields have valid types and bounds.
- Unknown fields are rejected if the protocol enforces a strict schema.
- `messageId` has a valid format and length.
- `roomId` exists and the user has permission.
- `text` is within length limits and treated as untrusted text.

### Message size limits

Enforce maximum caps at multiple layers:

- Reverse proxy/gateway.
- WebSocket server library.
- Application parser.
- Per-message-type limits.

Do not wait until a massive payload is parsed before checking size. Reject frames/messages exceeding thresholds as early as possible. For binary messages, check byte length before decoding or allocating additional buffers.

### Never use eval or dynamic code

Never execute messages as JavaScript:

    eval(message.data);

Never build SQL statements, shell commands, or HTML templates from messages via string concatenation. Use structured parsers, parameterized queries, and operation allowlists.

### Versioning and unknown messages

Define protocol versions and compatibility policies:

- Reject messages with unsupported versions.
- Reject unrecognized types or return a generic protocol error.
- Never return stack traces or internal info to clients.
- Log error codes and correlation IDs for investigation.
- Never let clients force the server into overly broad fallback handling.

## 9. Injection and XSS via messages

Chat messages, usernames, notifications, and payloads from WebSocket are all untrusted data. A syntactically valid JSON message can still contain malicious HTML or JavaScript.

Unsafe example:

    socket.onmessage = (event) => {
      chatLog.innerHTML += event.data;
    };

If an attacker sends:

    <img src=x onerror=alert(1)>

concatenating the message into `innerHTML` can cause DOM XSS.

Prefer creating nodes and assigning `textContent`:

    socket.addEventListener("message", (event) => {
      const item = document.createElement("li");
      item.textContent = String(event.data);
      chatLog.append(item);
    });

If the protocol uses JSON:

    socket.addEventListener("message", (event) => {
      let message;

      try {
        message = JSON.parse(event.data);
      } catch {
        return;
      }

      if (message.type !== "chat.message") return;
      if (typeof message.text !== "string") return;
      if (message.text.length > 2000) return;

      const item = document.createElement("li");
      item.textContent = message.text;
      chatLog.append(item);
    });

If rich text is needed, use a maintained sanitizer configured with a minimal allowlist. CSP and Trusted Types are supplementary defense layers, not replacements for context-aware output encoding.

### Backend injection

WebSocket messages often feed into business logic, databases, search engines, or command handlers. The server must:

- Use parameterized queries.
- Never concatenate messages into SQL or shell commands.
- Validate enums, IDs, and numeric ranges.
- Cap array/object element counts.
- Check permissions before accessing objects.
- Avoid logging raw messages when they may contain secrets or personal data.

## 10. DoS and resource exhaustion

WebSocket holds resources open long-term. Attackers can exploit this by opening many connections, holding idle connections, sending rapid messages, or sending oversized payloads.

### Connection limits

Apply quotas across multiple dimensions:

- Concurrent connections per IP.
- Connections per user/session.
- Connections per tenant.
- Total connections per instance/cluster.
- Handshake creation rate.

Do not rate-limit solely by IP because many users may share a NAT/proxy. Combine authenticated identity with system-wide caps.

### Message rate limits

Illustrative policy example:

    perConnection:
      messagesPerSecond: 20
      burst: 40
      maxMessageBytes: 65536

Numbers must reflect legitimate traffic and actual capacity. Set distinct limits for chat messages, presence, typing indicators, and binary uploads.

When limits are exceeded:

- Reject the message or close the connection per policy.
- Apply cooldowns/backoff.
- Log rate-limited events safely, avoiding log floods.
- Avoid returning detailed errors that let attackers probe internal thresholds.

### Slow consumers and backpressure

A slow client can cause the server to accumulate message queues. If queues are unbounded, attackers can exhaust memory.

Mitigations:

- Cap byte counts and message counts in outbound queues.
- Monitor send rates and consumption rates.
- Drop replaceable messages like presence/typing when overloaded.
- Close slow consumer connections when thresholds are exceeded.
- Never broadcast large payloads to thousands of sockets without a fan-out strategy.

In browsers, `WebSocket.bufferedAmount` reports the number of bytes queued to be sent:

    if (socket.bufferedAmount > 512 * 1024) {
      pauseSending();
    } else {
      socket.send(payload);
    }

Client-side checks help avoid choking the browser, but do not replace server-side queue and rate limits.

### Frame limits and compression

Enforce limits on frame/message size, fragment counts, and payload reception time. If enabling per-message compression, evaluate CPU/memory amplification risks and configure the library to prevent small compressed payloads from expanding enormously upon decompression.

Do not enable compression purely to save bandwidth. When secrets and attacker-controlled content share a compression context, assess side-channel risks before enabling it.

## 11. Heartbeats, idle timeouts, and reconnects

Connections can drop due to mobile networks, NATs, proxies, or devices going to sleep. The server must detect dead connections and free resources.

### Ping/Pong control frames

The WebSocket protocol includes Ping and Pong control frames. Servers can send Ping and expect Pong within a deadline; if none arrives, the server closes the connection.

The browser JavaScript WebSocket API provides no function to send Ping control frames or listen for Pong control frames directly. Browsers handle Pong at the protocol layer. If the application needs client-initiated heartbeats, define separate application messages.

### Application heartbeats

Example:

    socket.send(JSON.stringify({
      type: "heartbeat",
      sentAt: Date.now()
    }));

The server should:

- Accept only schema-valid heartbeats.
- Never treat heartbeats as authentication or indefinite session extension.
- Enforce frequency limits.
- Never echo unbounded messages.
- Track idle duration and close overdue connections.

### Reconnects with backoff and jitter

Never reconnect continuously in an unbounded loop. Use exponential backoff, jitter, and maximum retry counts:

    function reconnectDelay(attempt) {
      const base = 500;
      const cap = 30000;
      const exponential = Math.min(cap, base * (2 ** attempt));
      return Math.floor(exponential * (0.5 + Math.random()));
    }

Reconnects must:

- Stop when the user logs out or explicitly closes.
- Never retry infinitely when the server rejects authentication.
- Refresh tickets/sessions properly.
- Limit new connections per client.
- Never resend operations with side effects without idempotency.

## 12. Replay, duplicate messages, and ordering

A connection can drop after the server processes a message but before the client receives an ACK. The client does not know whether the operation succeeded and may resend after reconnecting.

Example client payload:

    {
      "type": "payment.create",
      "messageId": "order-attempt-8f31",
      "amount": 100
    }

If the same `messageId` is resent, the server needs idempotency to avoid creating duplicate transactions. The server must store processing state scoped by user/tenant and operation, rather than trusting a client-chosen `messageId` alone.

Mitigations:

- Use a `messageId` unique per operation.
- Record processed results on the backend.
- Return ACKs containing correlation IDs.
- Check permissions and business state before executing.
- Use sequences/versions if ordering matters.
- Deduplicate within a defined time window.
- Never use client timestamps as the source of truth for transaction order or timing.

WebSocket preserves frame order within a single connection, but reconnects create new connections, so applications must handle pending messages, duplicates, and cross-session ordering themselves.

## 13. Closing connections and session management

WebSocket has four states:

| State | Meaning |
| --- | --- |
| CONNECTING | Performing handshake |
| OPEN | Connection is open |
| CLOSING | Closing in progress |
| CLOSED | Closed |

Closing a connection:

    socket.close(1000, "Normal closure");

Some standard close codes:

| Code | Meaning |
| --- | --- |
| 1000 | Normal closure |
| 1001 | Going away |
| 1002 | Protocol error |
| 1003 | Unsupported data |
| 1008 | Policy violation |
| 1009 | Message too big |
| 1011 | Unexpected server condition |

Never send close reasons containing secrets, tokens, personal data, or stack traces. Applications can define custom close codes within allowed ranges, provided they respect protocol limits and never send codes reserved for control frames.

### Logout and session revocation

When a user logs out:

1. End or revoke the session on the backend.
2. Locate and close sockets bound to that session/user.
3. Clear server-side subscriptions and state.
4. Prevent old sockets from continuing to publish or subscribe.
5. Notify related tabs to update UI.

Never rely on the browser deleting cookies to automatically close an open socket. Cookies are sent during the handshake; once a connection exists, deleting the cookie does not automatically terminate the connection.

### Session expiration while the socket stays OPEN

The server needs mechanisms to enforce session expiration/revocation:

- Timers set to expiration timestamps.
- Revalidation before sensitive operations.
- Closing sockets when tokens/sessions are revoked.
- Maximum connection lifetime caps.
- Revoking channels when permissions change.

## 14. CSP, TLS, and reverse proxy infrastructure

### CSP connect-src

The Content Security Policy `connect-src` directive restricts destinations a page can connect to, including WebSockets:

    Content-Security-Policy: default-src 'self'; connect-src 'self' wss://socket.example.test

Explicitly declare `wss://` for required WebSocket endpoints. Historical support for mapping between `'self'` and `ws`/`wss` differs across browsers; do not rely solely on `'self'` if you want clear cross-browser behavior.

CSP restricts connections initiated from the page. It does not replace authentication, Origin validation, or server-side authorization.

### TLS and wss

Production should use `wss://`:

- Encrypts data in transit.
- Authenticates the server via its certificate.
- Reduces the risk of eavesdropping and message tampering on the network.
- Avoids mixed content when HTTPS pages connect to unencrypted endpoints.

TLS does not protect against XSS, CSWSH, unauthorized users, or weak server logic.

### Reverse proxies

Reverse proxies/load balancers must support WebSocket upgrades or corresponding extended CONNECT mechanisms. Configure:

- Proper forwarding of `Upgrade`/`Connection` when using HTTP/1.1.
- Preserving accurate `Host` and trusted scheme/origin info.
- Preventing clients from spoofing forwarded headers that the backend trusts directly.
- Timeouts aligned with heartbeats and idle policies.
- Request/handshake rate limits and header size caps.
- Connection caps per upstream/instance.
- Proper forwarding of close events and errors.

Never treat `X-Forwarded-For` or `X-Forwarded-Proto` directly from clients as trusted data. Trust only forwarded headers overwritten by controlled proxies.

## 15. Logging, monitoring, and abuse detection

Log enough for investigation without recording full messages or credentials by default.

Log:

- Connection open and close timestamps.
- Origin validation results.
- Verified internal user/session/tenant IDs, formatted per logging policy.
- Negotiated subprotocol.
- Message counts, bytes sent/received, and connection duration.
- Close codes and reason categories.
- Auth failures, rate limits, and schema violations.
- Correlation IDs for business operations.

Never log:

- Cookies or session tokens.
- Tickets or bearer tokens.
- Private chat contents without an explicit need and lawful basis.
- Payloads containing payment info or sensitive data.
- Full query strings that may contain credentials.

### Metrics to monitor

- Active connections and handshake rates.
- Handshake rejection rate by Origin.
- Authentication failure rate.
- Message rates by user, IP, tenant, and connection.
- Message/frame sizes.
- Server-side queue depth and buffered bytes.
- Slow consumers and idle connections closed.
- CPU/memory, event loop lag, and file descriptors.
- Reconnect rates and close codes.
- Message rejection rates due to schema/authorization.

Set alerts based on realistic baselines. A surge in connections may be legitimate traffic, whereas a surge paired with auth failures, message floods, or rapid queue growth can signal abuse.

## 16. Testing WebSocket abuse in staging

Run the following tests only on local/staging systems you control, using test accounts and agreed load limits. Never flood production endpoints or third-party services.

### Step 1 — Observe the handshake

1. Open Chrome DevTools → Network.
2. Select the WS filter.
3. Trigger the real-time feature in the application.
4. Select the connection and inspect Request URL, Request Headers, and Response Headers.
5. Confirm the scheme is `wss` over HTTPS.
6. Verify Origin and negotiated subprotocol.
7. Inspect Messages to understand the protocol, without recording or sharing sensitive payloads.

### Step 2 — Test invalid Origins

In staging, open a test page from an origin outside the allowlist and try creating a socket to the endpoint.

Expected results:

- The server rejects the handshake.
- No private data is emitted.
- Logs record the rejected Origin without logging credentials.
- Unknown Origins are never reflected as permitted values.

Also test `null` or missing Origin if supported by the environment. Confirm the server applies the defined policy.

### Step 3 — Test CSWSH

Create a lab page on another origin, log into the application with a test account, and then open the lab page. The lab page attempts to open a WebSocket to the endpoint.

Expected result: the server rejects because Origin is outside the allowlist, even though the browser may send matching cookies. Verify it cannot subscribe to or read private messages.

### Step 4 — Test message validation

Send test messages:

- Malformed JSON.
- Non-existent `type`.
- Missing required field.
- Wrongly typed field.
- `roomId` not belonging to the user.
- Message exceeding size limit.
- Unsupported message `version`.

Expected result: the server rejects safely, does not crash, does not leak stack traces, and executes no side effects.

### Step 5 — Test rate limits and slow consumers

In an environment with low quotas:

1. Send messages faster than the configured rate limit.
2. Open test connections up to the cap.
3. Simulate a client that does not read messages or reads slowly.
4. Observe queue depth and close/throttle behavior.
5. Confirm other legitimate clients continue operating normally.

Never generate load exceeding agreed staging thresholds. Testing must have clear time limits, client counts, and stop conditions.

### Step 6 — Test session revocation

1. Log in as a test user.
2. Open a WebSocket and subscribe to a permitted channel.
3. Log out or revoke the session on the backend.
4. Verify the socket closes or all subsequent messages are rejected.
5. Verify another user does not receive data from the old session.

### Test matrix

| Test case | Condition | Expected result |
| --- | --- | --- |
| Valid Origin | Origin in exact allowlist, valid session | Handshake accepted |
| Unknown Origin | Origin not in allowlist | Handshake rejected |
| Null Origin | Browser sends opaque origin | Rejected per default policy |
| Missing Origin | Client omits Origin | Rejected on browser-only endpoints |
| CSWSH | Cross-origin page opens socket with matching cookies | Server rejects handshake |
| Expired session | Cookie/session no longer valid | No privileged connection created |
| Session revoked while OPEN | Revoked after handshake | Socket closes or messages denied immediately |
| Unauthorized channel | User subscribes to another user's room | No subscription granted |
| Spoofed userId/role | Client sends admin role or another userId | Server ignores client identity and denies permission |
| Schema-invalid message | Invalid JSON/type/field | Rejected safely |
| Oversized message | Exceeds max payload | Rejected or closed per policy |
| Message flood | Exceeds rate limit | Throttled/closed and event logged |
| Slow consumer | Outbound queue exceeds threshold | Queue capped or client closed |
| Duplicate message | Same idempotency key resent | No duplicate side effects |
| XSS payload | Message contains test HTML | UI displays as text without execution |
| CSP blocks endpoint | `connect-src` disallows wss host | Browser blocks connection |

## 17. Handling WebSocket abuse incidents

When anomalous connections or abuse are detected:

1. Identify the affected endpoint, timestamp, Origin, user/session/tenant, and connection ID.
2. Temporarily reduce rates, block malicious Origins, or restrict endpoints per operational runbooks.
3. Revoke exposed sessions/tickets and close associated sockets.
4. Inspect auth failures, message types, channel subscriptions, and volumes.
5. Verify whether private data was sent to unauthorized Origins.
6. Check reverse proxy, WAF, load balancer, and logs to trace the handshake/message source.
7. Check for XSS or dependency compromise on the frontend if sockets are being abused from legitimate pages.
8. Fix Origin allowlists, authorization, schemas, quotas, or queue limits based on root cause.
9. Verify logout/revocation closes sockets and drops old subscriptions.
10. Add regression tests for the observed abuse scenario.

If tokens/tickets appear in logs, treat them as potentially compromised credentials: redact logs, revoke affected tickets/sessions, and investigate log/APM systems holding copies.

Do not merely block an IP and consider the incident resolved. Attackers can rotate IPs or use multiple sources; fix the root causes in authentication, Origin, authorization, and resource limits.

## 18. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Thinking SOP automatically blocks cross-origin WebSockets | Malicious pages can open sockets if the server accepts | Verify Origin at the handshake |
| Using CORS headers instead of Origin validation | CSWSH can still occur | Validate Origin against an exact allowlist |
| Checking only Origin without session auth | Clients spoofing Origin can connect | Origin is for CSWSH; authentication is a separate layer |
| Allowing all subdomains via suffix checks | Attacker-controlled domains can slip past allowlist | Match exact scheme/host/port |
| Unconditionally accepting `null` Origin | Opaque-origin contexts can access sockets | Reject by default or evaluate dedicated use cases |
| Placing long-lived tokens in query strings | Credentials appear in logs/APM | Session cookies or single-use short-lived tickets |
| Thinking HttpOnly stops XSS from using sockets | XSS can still act through the session | Prevent XSS, check Origin, and enforce authorization |
| Authenticating once and trusting all messages | Users can act beyond permissions | Per-message authorization and session revalidation |
| Trusting `userId`/`role` from payloads | IDOR and privilege escalation | Derive identity from server-side session |
| Unbounded message caches or queues | Memory exhaustion | Bounded queues, payload caps, and backpressure |
| Allowing unlimited reconnects | Connection storms | Exponential backoff, jitter, and caps |
| Retrying side-effect actions without idempotency | Duplicate transactions | Message IDs and server-side idempotency |
| Rendering messages with `innerHTML` | DOM XSS | `textContent` or a sanitizer |
| Logging full messages and URLs | Token and private data leaks | Structured logging, redaction, and data minimization |
| Treating JS ping as a control frame | Misunderstanding browser WebSocket API | Server Ping/Pong protocol; app heartbeats are separate messages |
| Thinking cookie deletion on logout closes sockets | Old sockets stay alive | Revoke sessions and explicitly close sockets |

## 19. Reinforcement questions

**Question 1.** Why can WebSocket be vulnerable to CSWSH even when Same-Origin Policy is enabled?

**Answer:** Browsers allow pages to open cross-origin WebSocket connections. If cookies are sent and the server does not verify Origin, a malicious page can use the socket under the victim's session.

**Question 2.** Does CORS protect the WebSocket handshake?

**Answer:** No. The WebSocket handshake does not use CORS preflight/`Access-Control-Allow-Origin` like Fetch/XHR. The server must verify Origin itself.

**Question 3.** Does an Origin allowlist replace authentication?

**Answer:** No. Origin helps identify browser sources to prevent CSWSH; non-browser clients can spoof Origin. Servers still need valid sessions/tokens.

**Question 4.** Why should long-lived access tokens not be placed in query strings?

**Answer:** URLs can appear in access logs, proxies, APM, and telemetry. If tickets are needed in URLs, they must be short-lived, single-use, and redacted.

**Question 5.** After a successful handshake, is per-message authorization still needed?

**Answer:** Yes. Permissions depend on channels, objects, and actions; sessions or roles can be revoked while the socket stays open.

**Question 6.** Can browser JavaScript send Ping control frames?

**Answer:** Not via the standard WebSocket API. Servers can send Ping and browsers handle Pong at the protocol layer; applications can create separate heartbeat messages.

**Question 7.** Why must outbound queues be bounded?

**Answer:** Slow clients can cause the server to accumulate messages, leading to memory exhaustion. Backpressure and closing slow consumers when thresholds are exceeded are required.

**Question 8.** Does logout automatically close an `OPEN` WebSocket?

**Answer:** No. The server must revoke the session, close sockets, and remove subscriptions bound to that session.

## 20. Summary

WebSocket is a long-lived bidirectional channel, so security must cover the handshake, every message, and the connection lifecycle. CSWSH risk arises when browsers send cookies in cross-origin handshakes while the server fails to verify Origin. CORS does not replace Origin validation for WebSocket; Same-Origin Policy also does not automatically prevent opening cross-origin sockets.

Use `wss`, an exact Origin allowlist, session or short-lived ticket authentication, per-message authorization, schema validation, and payload/rate/connection/queue limits. Never trust `userId` or `role` from clients, never render messages with `innerHTML`, never put long-lived credentials in URLs/logs, and never retry side effects without idempotency.

For long-lived connections, implement heartbeats, idle timeouts, bounded queues, backoff reconnects, session revocation, and closing sockets on logout. Combine CSP `connect-src`, properly configured reverse proxies, redacted logging, and staging tests for CSWSH/DoS to reduce abuse risks.

## References

1. [WHATWG — WebSockets Standard](https://websockets.spec.whatwg.org/): handshake, origin, protocol, and WebSocket API.
2. [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): frames, handshake, control frames, Ping/Pong, and close codes.
3. [OWASP — WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html): Origin validation, authentication, authorization, DoS, and logging.
4. [MDN — The WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API): browser WebSocket API, events, and `bufferedAmount`.
5. [MDN — CSP connect-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src): restricting WebSocket endpoints a page can connect to.
6. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): cookies, CSRF defense, and Origin checks.
