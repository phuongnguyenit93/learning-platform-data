# Planning WebSocket Security Tests Across Handshakes, Messages, and Sessions

## Learning Objectives

After this lesson, you can:

- Explain how a standard HTTP request differs from a **bidirectional, long-lived WebSocket** connection, especially across the handshake, frames/messages, and session lifecycle.
- Build a **three-layer test plan**: connection acceptance (handshake), per-message authentication/authorization and data validation, and session management while open or reconnecting.
- Construct a test matrix across **origin, user, role, tenant, channel/topic, message type, object, and session state**.
- Identify risks of **Cross-Site WebSocket Hijacking (CSWSH)** in cookie-based models, missing Origin checks, handshake-only authentication, and missing authorization on subscribe or publish.
- Design controlled tests with **OWASP ZAP**, WebSocket clients, fixtures, and logs; recognize what tools cannot prove on their own.
- Combine **Semgrep/CodeQL (SAST)** with live application testing (DAST), triage false positives/inconclusive results, and integrate WebSocket tests into CI/CD.

## 1. Why Does WebSocket Require a Dedicated Test Plan?

In the **DEVSECOPS_SAST_DAST** module, SAST surfaces structures, handlers, and notable data paths in source code; DAST observes how the running application receives and handles requests. For **WebSockets**, a plain HTTP scan easily misses behavior occurring after the connection is established.

Common HTTP applications exchange independent request/response pairs. WebSockets typically open with a **handshake**, then switch to a persistent bidirectional connection where client and server exchange many messages over the same socket. Testing therefore cannot stop at HTTP status codes.

~~~mermaid
sequenceDiagram
    participant C as Test client
    participant G as Gateway / application
    participant S as Service / policy
    C->>G: HTTP handshake /ws
    G->>S: Authenticate and validate connection
    S-->>G: Allow or deny
    G-->>C: 101 Switching Protocols (if accepted over HTTP/1.1)
    C->>G: Subscribe message for report channel
    G->>S: Verify channel and resource permissions
    S-->>G: Allow or deny
    G-->>C: Result / event message
    C->>G: Another action message
    G->>S: Verify permissions for that action
    G-->>C: Reply message or close
~~~

**Three distinct security questions:**

1. **Handshake:** Who may open a connection and from which origin? Are TLS and the intended endpoint enforced?
2. **Message:** Who may send which message types, subscribe to which channels, and act on which resources?
3. **Session:** When permissions/tokens change, expire, or the user logs out, what access do open connections retain? How are reconnects checked?

Seeing **101 Switching Protocols** alone does not prove a user is permitted to subscribe to a private channel or execute an action. Conversely, a public endpoint accepting anonymous connections may completely match policy if sensitive features open only after authentication.

### 1.1. Communication Models to Distinguish

| Model | Concept | Testing implication |
|---|---|---|
| Plain HTTP REST | Individual request–response pairs | Tested per method/path and attached token |
| Raw WebSocket | Long-lived socket with custom-defined messages | Requires knowing schema, actions, channels, and states |
| STOMP over WebSocket | Messaging protocol layered over WebSocket | Must test `CONNECT`, `SUBSCRIBE`, `SEND`, and destinations |
| Socket.IO | Application-layer library/protocol that may use WebSocket or other transports | Never equate Socket.IO events directly with raw WebSocket frames |
| Server-Sent Events (SSE) | Unidirectional server-to-client stream over HTTP | Not WebSocket; handshake/action testing differs |
| gRPC streaming | HTTP/2 RPC streaming in many implementations | Not tested like WebSocket by default |

**Never infer the protocol solely from a `/ws` prefix.** Confirm whether raw WebSocket, STOMP, Socket.IO, or a custom protocol is in use, because message formats, auth, and tool support differ sharply.

## 2. Defining Scope and Plan Inputs

Before sending requests, record:

| Field | Example used in lesson | What to verify |
|---|---|---|
| Authorized origin | `wss://app-staging.example.test/ws` | Exact host, port, scheme, path |
| Environment | Dedicated staging, commit-pinned deploy | Never scan production merely due to similar URLs |
| Protocol | Raw WebSocket with JSON messages | Or confirmed STOMP/Socket.IO |
| Login | Session cookie or test user access token | How credentials are issued and verified |
| Test principals | `ANON`, `MEMBER_A`, `MEMBER_B`, `ADMIN_T1` | Separate roles/tenants and isolated sessions |
| Test resources | `ROOM-A`, `ROOM-B`, `REPORT-A` | Synthetic data and explicit ownership |
| Channels/destinations | `report/T1/ROOM-A` | Subscribe/publish permission checks |
| Message types | `ping`, `subscribe`, `publish`, `update` | Schemas, side effects, workflow preconditions |
| Limits | 1–2 connections/account; low rate | No unapproved load testing |
| Exclusions | Third-party partners, real transactions, destructive admin | Approved by owner |
| Evidence | Handshake, frames, event IDs, fixture outcomes | Redact tokens, cookies, PII |

**Running example:** A reporting platform uses WebSockets to notify users when documents finish. `MEMBER_A` belongs to tenant `T1` and owns `ROOM-A`; `MEMBER_B` also belongs to `T1` yet lacks rights on `ROOM-A`; `MEMBER_T2` belongs to tenant `T2`; `ADMIN_T1` holds tenant administration rights inside `T1` per policy. There is no implicit “global admin” if contracts grant only tenant-scoped access.

Plans must include both **positive cases** (valid access) and **negative cases** (missing permission), not merely confirming connection success. State-mutating actions require fixtures and isolated integration test suites rather than live data.

## 3. Layer 1 — Handshake: Is Connection Upgrade Valid?

### 3.1. HTTP/1.1 Upgrade

For classic HTTP/1.1 WebSockets, the client sends an HTTP request resembling:

~~~http
GET /ws HTTP/1.1
Host: app-staging.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app-staging.example.test
Cookie: session=<REDACTED_TEST_COOKIE>
~~~

If the server accepts, sample response:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

**`Sec-WebSocket-Key`/`Sec-WebSocket-Accept`** validate **the protocol-level handshake**, confirming both sides understand WebSocket Upgrade; they **are not user identity authentication** or authorization signatures. A `101` connection may serve `ANON` guests or logged-in users depending on policy.

WebSocket over HTTP/2 may use **extended CONNECT** mechanics instead of HTTP/1.1 Upgrade/`101`. Verify the actual transport version during testing; never flag “missing 101” as a defect if a valid alternate transport mechanism is used.

### 3.2. Handshake Checks

| Case | Condition | Expected per policy | What to record |
|---|---|---|---|
| H1 | Valid user, WSS, allowed origin | Accept if route allows that user | URL, protocol, identity, status/transport |
| H2 | No cookie/token | Reject or limit to public channels per policy | Never assume one rule fits every route |
| H3 | Invalid/expired token | Reject session or require reauth | Pre-upgrade response or post-upgrade close |
| H4 | Disallowed Origin | Reject per browser client origin policy | Never treat Origin as an auth mechanism |
| H5 | Plaintext WS instead of WSS | Disallowed at public edge when policy requires TLS | Note reverse-proxy TLS termination |
| H6 | Unsupported subprotocol | Reject or omit subprotocol per contract | `Sec-WebSocket-Protocol` |
| H7 | Out-of-scope path/host | **Send zero requests** | Mark `OUT_OF_SCOPE` |
| H8 | Missing/malformed handshake headers in dedicated lab | Reject safely without internal leaks | Do not fuzz shared infrastructure |

Not every application returns **`401` or `403`** before upgrading. Some allow the handshake, then emit an error/close frame if authentication fails. During triage, inspect **policies at both phases**; what matters is that unauthorized clients cannot perform private actions.

### 3.3. Origin and Cross-Site WebSocket Hijacking (CSWSH)

Browsers normally attach the **`Origin`** header when opening a WebSocket. When an application relies on **browser-automatically-sent cookies** for authentication, another site can try opening a WebSocket to the app's endpoint. If cookies are included in that context and the server fails to enforce Origin/appropriate policies, the external site may read messages or send actions using the victim's session. This is the **Cross-Site WebSocket Hijacking (CSWSH)** risk model.

**Key takeaways:**

- **Origin checks** should compare browser origins against a trusted allowlist when relying on browser/cookie auth; never match hostnames via loose substring checks.
- Origin signals browser source, **not user authentication**. Non-browser clients can spoof `Origin`; backends still require real auth and authz.
- Cookie attributes (**`SameSite`, `Secure`, `HttpOnly`**), cross-site policies, SSO, and browser behavior determine whether cookies are sent. Do not declare CSWSH merely from a missing Origin check if cookies/privileges cannot be sent cross-site.
- Cookies sent during handshake may bind the socket to a session, yet **cookies alone** do not prove the server checks per-action/channel permissions.
- For multi-origin public sites, explicitly govern allowlists checking full scheme/host/port rather than uncontrolled wildcards.

**Safe testing:** use a synthetic disallowed origin and a **test session** in the lab; observe whether the server accepts/rejects the handshake and exposes synthetic private channels. Never use real third-party sites, real cookies, or real documents.

### 3.4. Cookies, Bearer Tokens, and Browser WebSocket API Limits

Standard browser WebSocket APIs do not let JavaScript attach arbitrary HTTP headers like **`Authorization`** during handshake. Some systems therefore use session cookies, short-lived tickets, or an application-level authentication message. Non-browser HTTP clients support headers differently.

**Avoid placing access tokens in query strings by default**, since URLs are often logged in access logs, proxy logs, browser history, or telemetry. If a contract requires URL tickets, keep them narrow in scope, short-lived, single-use, and redacted from logs.

Do not stuff secret tokens into subprotocol names merely to work around header limits unless the protocol was explicitly designed and reviewed for logging/length/exposure risks. `Sec-WebSocket-Protocol` negotiates **protocol names**, not credentials by default.

### 3.5. WSS, Proxies, and Upgrades

**`wss://`** protects confidentiality/integrity in transit via TLS; **`ws://`** lacks TLS. When TLS terminates at a reverse proxy, verify how proxy→backend links are secured, which forwarded headers are trusted, and whether the backend is reachable directly.

Handshakes may be blocked by CDNs, WAFs, ingresses, or load balancers. If HTTP `403/404` appears, determine **which layer** responded before claiming app controls worked. A `101` at the gateway also does not prove messages reach an authorized handler.

## 4. Layer 2 — Messages: Payloads, Actions, and Permissions

### 4.1. Frames vs. Messages

WebSockets carry text/binary data frames alongside control frames like **ping, pong, close**; a single logical message may span multiple fragmented frames. Applications typically process logical **messages** rather than raw frames, depending on the framework.

| Item | What to check |
|---|---|
| Text JSON messages | Schema, required fields, types, lengths, action allowlist |
| Binary messages | Format, size, version, parser safety, and quotas |
| Ping/Pong control | Timeouts and heartbeats; do not confuse with business permissions |
| Close | Close codes, reasons, cleanup, and reconnect handling |
| Fragmentation | Cap **total reassembled message size**, not just single-frame size |
| Compression | Cap decompressed sizes and resources; weigh compression side channels if secrets mix with untrusted input |
| Invalid messages | Fail safely; never crash or leak stack traces |

Functional validity checks focus on schemas and policies; **high-rate parser fuzzing** or giant frames can exhaust resources and require a separate approved resilience program outside default functional tests.

### 4.2. Example JSON Protocol

Suppose the service defines messages:

~~~json
{
  "type": "subscribe",
  "requestId": "REQ-1001",
  "roomId": "ROOM-A"
}
~~~

Server event message:

~~~json
{
  "type": "event",
  "requestId": "REQ-1001",
  "roomId": "ROOM-A",
  "event": "report-ready",
  "reportId": "RPT-A"
}
~~~

Client message requesting another action:

~~~json
{
  "type": "approve",
  "requestId": "REQ-1002",
  "reportId": "RPT-A",
  "decision": "APPROVE"
}
~~~

This is strictly an **illustrative protocol**, not a default WebSocket or ZAP schema. STOMP uses commands and destinations; Socket.IO uses distinct event/packet framing. Read the target API contract to learn real messages/actions.

### 4.3. Verifying Permissions per Message and Channel

A connection opened by `MEMBER_A` does not grant access to every `roomId`. On receiving `subscribe` for `ROOM-A`, the server must verify `ROOM-A` belongs to A or is shared with A. On receiving `approve`, the server must check **action**, role, and report state.

**Illustrative matrix:**

| Case | Principal | Message | Resource | Expected |
|---|---|---|---|---|
| M1 | `MEMBER_A` | `subscribe` | A's `ROOM-A` | Allow |
| M2 | `MEMBER_B` | `subscribe` | A's `ROOM-A` | Deny if unshared |
| M3 | `MEMBER_T2` | `subscribe` | T1's `ROOM-A` | Deny across tenant |
| M4 | `ANON` | `subscribe` | Private `ROOM-A` | Deny |
| M5 | `MEMBER_A` | app `ping` | Public channel per contract | Reply per schema, no extra privileges |
| M6 | `MEMBER_A` | `approve` | `RPT-A` requiring `MANAGER` | Deny |
| M7 | `MANAGER_T1` | `approve` | Assigned `RPT-A`, `SUBMITTED` | Allow if test fixture permits |
| M8 | `MANAGER_T1` | `approve` | T2's `RPT-C` | Deny |
| M9 | `MEMBER_A` | `subscribe` | Nonexistent room | Deny cleanly without leaking internal details |

M6–M8 represent **isolated integration test designs**; never send state-changing messages into shared environments without authorization and rollbacks.

### 4.4. Do Not Trust Client-Supplied Subject/Tenant/Role

A message might contain:

~~~json
{
  "type": "subscribe",
  "roomId": "ROOM-A",
  "tenantId": "T1",
  "role": "ADMIN"
}
~~~

Client-supplied `tenantId`/`role` fields carry **zero authority**. The backend must bind requests to the principal verified from a valid session/credential, then check permissions against the real `roomId` and tenant. Never let JSON `role` fields authorize ADMIN-only operations.

### 4.5. Distinguish Denial Responses from Zero Execution

On read/subscribe messages, an error reply may indicate denial, yet verify the server **stops emitting private events** afterward. On mutating messages, an `accepted`-style reply does not prove workers stayed idle. Tests must verify **events, object state, and fixture logs**, not just acknowledgment messages.

## 5. Testing Schemas, Data Limits, and Error Handling

### 5.1. Standardizing Message Contracts

For each message type, build a table:

| Type | Input fields | Validation rules | Expected result |
|---|---|---|---|
| `subscribe` | `requestId`, `roomId` | Bounded string, `roomId` exists and principal is authorized | Subscribes to events for that room only |
| `unsubscribe` | `requestId`, `roomId` | Active subscription held by this connection | Unsubscribes cleanly without affecting other users |
| app `ping` | `requestId` | Per app schema if defined | Application-level pong/ack |
| `approve` | `requestId`, `reportId`, `decision` | Role, tenant, team, workflow state, enum `decision` | Executes only if workflow allows |
| `getStatus` | `requestId`, `reportId` | Permission to read report | Returns status of the right object |

**Do not confuse application-level `ping` messages with WebSocket `ping`/`pong` control frames.** Both may coexist: one belongs to the application contract, the other to the transport protocol.

### 5.2. Benign Inputs to Test

- Missing or null required fields, e.g., absent `roomId`.
- Correct field name with wrong type, e.g., `roomId` as array instead of string.
- Unknown schema fields or nonexistent actions.
- Valid Unicode strings, whitespace, and casing per contract.
- Nonexistent fixture IDs or IDs owned by another user/tenant.
- Duplicate `requestId` if the app implements idempotency/reply correlation.
- Payloads slightly above **published limits** in a controlled lab test.
- Binary frames when the protocol allows only text (or vice versa).

When testing these, verify **deterministic errors, zero data leaks, zero state changes, and zero impact on other connections**. Never use XSS exploits, complex deserialization gadgets, compression bombs, or parser-crashing payloads in baseline lab exercises.

### 5.3. Size Limits and Backpressure

WebSockets can stream messages continuously without HTTP REST request–response pacing. Verify:

- **Reassembled message size across fragments**, not single-frame size alone.
- Messages per second or quotas per **connection, user, and tenant**.
- Max subscriptions per connection and total subscriptions per user.
- Pending inbound messages, outbound queues, and slow-consumer handling.
- Compression/decompression bounds, memory, and CPU; watch small compressed frames expanding massively.
- Idle timeouts, heartbeats, and resource cleanup on close.

When clients send faster than servers process or consume events too slowly, enforce **backpressure, queue caps, and disconnect policies** per design. Never open thousands of sockets or flood messages on shared staging; load/stress tests require separate planning and approval.

### 5.4. Error Messages Must Not Leak Internal Details

Example clean error message:

~~~json
{
  "type": "error",
  "requestId": "REQ-1004",
  "code": "ACCESS_DENIED",
  "message": "Action is not permitted"
}
~~~

Never emit stack traces, filesystem paths, connection strings, or secrets inside error frames. Also note whether “room not found” vs. “access denied” leaks resource existence; error design depends on policy and does not always force identical codes.

## 6. Layer 3 — Sessions: Do Permissions Update While a Socket Remains Open?

### 6.1. Critical Difference from REST

In REST, resource servers normally inspect tokens/cookies on **every request**. In WebSockets, after the handshake a socket may remain open for **tens of minutes or hours**. If the server authenticates once upfront and caches a static principal, events may keep flowing even after:

- The access token used to open the socket expired.
- The user logged out in another tab.
- An admin revoked room access or changed roles.
- Tenant membership was deactivated.
- The server-side session was revoked or the account locked.
- Viewing rights on a resource were removed mid-connection.

**Never assume token expiration automatically closes a WebSocket.** HTTP `Authorization` headers are not resent with each WebSocket message; applications need dedicated policies for long-lived sessions, revalidation, logout/revocation, and privileged messages.

### 6.2. Clarify the System's Session Policy

Before testing, ask the service owner:

1. Does authentication occur at handshake, via a post-connect `AUTH` message, or both?
2. How is the principal bound to the connection? Are tenant and channel rights tracked?
3. When an access token expires, does the server close the socket, demand reauthentication, or allow up to a max connection lifetime?
4. When a user logs out or a session is revoked, does the system close sockets or drop subscriptions?
5. When `ROOM-A` permissions are revoked, does the server stop private events promptly per policy?
6. If a client reconnects using an old cookie/token, is the connection rejected?
7. What idle timeouts, heartbeats, max connection lifetimes, cleanup hooks, and message queues exist?
8. If the same user opens multiple tabs, do permission changes propagate across all open sockets?

No single rule like “every expired token must close at the exact `exp` second” fits every protocol. **What matters is an explicit policy, acceptable privilege-revocation latency, and zero unauthorized access outside policy.**

### 6.3. Recommended Session State Machine

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: Start handshake
    CONNECTING --> UNAUTHENTICATED: Public connection
    CONNECTING --> AUTHENTICATED: Valid verified auth
    CONNECTING --> DENIED: Handshake rejected
    UNAUTHENTICATED --> AUTHENTICATED: Valid AUTH if protocol supports
    UNAUTHENTICATED --> DENIED: Private action attempted
    AUTHENTICATED --> REVALIDATING: Expiry / permission change / checkpoint
    REVALIDATING --> AUTHENTICATED: Revalidation succeeded
    REVALIDATING --> REVOKED: No longer authorized
    AUTHENTICATED --> REVOKED: Logout / revoke
    REVOKED --> DISCONNECTED: Close and cleanup
    AUTHENTICATED --> DISCONNECTED: Close / network drop
    DENIED --> DISCONNECTED: Close or upgrade refused
~~~

This diagram shows a **testing model**, not an RFC state standard. Apps may require upfront authentication with no `UNAUTHENTICATED` post-upgrade state.

### 6.4. Timing and Permission-Change Matrix

| Case | Before connection | While connected | Expected to verify |
|---|---|---|---|
| S1 | `MEMBER_A` has `ROOM-A` access | Keeps access | Continues receiving valid events |
| S2 | `MEMBER_A` has `ROOM-A` access | Logout/session revoked | Stops receiving private data past policy threshold |
| S3 | Token near expiry | Token expires | Revalidates/closes per policy; doesn't run indefinitely |
| S4 | `MEMBER_A` subscribed to `ROOM-A` | Loses `ROOM-A` access | Subscriptions/events enforce new permissions |
| S5 | `MEMBER_A` belongs to `T1` | `T1` membership revoked | Receives no private `T1` events past approved threshold |
| S6 | Session revoked | Reconnect with old credential | Rejected once credential is invalid |
| S7 | Network disconnects | Client auto-reconnects | Re-authenticates; never trusts client-claimed old roles |
| S8 | Two tabs same user | Logout on first tab | Second tab also obeys revocation policy |

Cases S2–S5 require **synthetic permission-toggling hooks in a test harness**; never revoke real users' access or disrupt production connections. Without authorization to modify memberships, mark `BLOCKED_SCOPE`.

### 6.5. Test Accounts and Token Rotation

With short-lived access tokens, clients may refresh before reconnecting or via custom app messages. Never assume an open socket updates its handshake `Authorization` header after refresh; sockets normally **do not re-run the handshake** per message.

If the protocol defines a `REAUTH` message, verify:

- Is `REAUTH` bound cleanly to the exact connection and principal?
- How are the new token's issuer/audience/signature/expiry and role/tenant verified?
- Are prior subscriptions audited or dropped when identity/roles change?
- When reauth fails, are subsequent private messages blocked?
- Are tokens omitted from WebSocket History, stdout, HARs, and CI artifacts?

When using **refresh token rotation**, never share one refresh token across parallel sockets/workers refreshing concurrently: that triggers reuse detection and invalidates sessions. Use a centralized per-identity refresh coordinator; scanners only use issued credentials and redact secrets.

### 6.6. Reconnect Is a Fresh Authentication Event

Clients often auto-reconnect after flaky networks, and libraries may auto-replay subscriptions or queued messages. During testing:

1. Record sanitized session/logical connection IDs and disconnect timestamps.
2. Verify credentials sent in the new handshake are valid.
3. Verify the server does not restore revoked access merely because the client remembers an old `roomId`.
4. Never automatically replay state-mutating messages if pre-drop execution state is unknown.
5. Verify resume/replay mechanisms only deliver events the client is currently permitted to see.

A socket drop immediately after sending `approve` does not prove `approve` went unprocessed; workers may have already picked it up. Check transaction/event fixtures before retrying, and retry safely only when the contract supports idempotency.

## 7. Authoring Three-Layer, Evidence-Driven Test Cases

### 7.1. Test Case Template

~~~yaml
test_id: WS-AUTHZ-SUBSCRIBE-001
environment: staging
revision: "<COMMIT_SHA>"
transport: "wss"
endpoint: "wss://app-staging.example.test/ws"
protocol: "json-messages-v1"
phase: "message"
principal: "MEMBER_B"
tenant: "T1"
precondition:
  - "MEMBER_B authenticated and session verified"
  - "ROOM-A belongs to MEMBER_A and is not shared with B"
message:
  type: "subscribe"
  requestId: "REQ-TEST-0001"
  roomId: "ROOM-A"
expected:
  authorized: false
  data_leak: false
  effect: "No subscription created"
limits:
  max_connections: 1
  max_messages: 5
  no_parallel_scan: true
classification: "NOT_RUN"
~~~

This is an **illustrative test profile**, not runnable ZAP YAML. `authorized`/response assertions must adapt to your test runner; some apps deny via error frames, others close sockets or silently withhold events.

### 7.2. Evidence to Preserve

| Layer | Evidence | Conclusions **never** to infer automatically |
|---|---|---|
| Handshake | URL, Origin, auth context, request/response, transport | `101` does not prove subscribe/action rights |
| Message | Type, `requestId`, principal, room/object, ack/error, server event | Error messages do not prove zero side effects |
| Session | Auth/revoke/expiry timestamps, close/reconnect, post-change events | Zero events do not prove revocation if no test event fired |
| System | Fixture state, audit logs, owner/tenant, release revision | Missing log does not prove action didn't run |
| Tooling | ZAP version/add-on, client version, scan scope | Tool completion does not prove all messages tested |

All evidence must use **synthetic data**, be minimized, and redact Cookies/Authorization/tokens/tickets. Avoid putting PII or real private room content in logs.

### 7.3. Positive and Negative Controls

Every solid negative test needs a **paired positive control**. If `MEMBER_B` receives no `ROOM-A` events, that could reflect proper authz, or merely that the server emitted no events, subscription syntax failed, or the socket broke.

Control workflow:

1. `MEMBER_A` subscribes to `ROOM-A` successfully.
2. Test harness emits a **synthetic event with a unique `requestId`** into `ROOM-A`.
3. A receives the event matching schema.
4. `MEMBER_B` attempts to subscribe to `ROOM-A` in an isolated session.
5. Harness emits a second synthetic event, distinguishable from the first.
6. Verify B receives no private event and the server creates no unauthorized subscription.

If the harness failed to emit events or subscription logs are unavailable, mark **`INCONCLUSIVE`**, never PASS.

## 8. Controlled WebSocket Testing with OWASP ZAP

### 8.1. Practical Capabilities and Limits of ZAP

ZAP observes HTTP handshakes and—with the appropriate WebSocket component in your installed version—captures WebSocket messages via proxy. Verify your ZAP version, add-ons, protocol style, and browser/client proxy settings.

**Never assume that**:

- Traditional spiders discover all message actions or destinations.
- OpenAPI imports fully describe WebSocket messages.
- HTTP passive scans cover WebSocket frames/payloads.
- Active scans understand per-connection roles, owners, tenants, subscriptions, and state.
- An HTTP scan returning 0 alerts proves WebSockets are secure.

WebSocket workflows require **dedicated test clients and integration harnesses** to produce valid messages, events, states, and accounts; ZAP supports observation and analysis rather than replacing business assertions.

### 8.2. Proxied Observation Workflow

1. Set **approved staging origin and context**, excluding IdPs or third-party hosts.
2. Route browsers/test clients through the ZAP proxy where supported by tools/protocols.
3. Log in with test accounts; verify identity/tenant via an appropriate read-only HTTP endpoint.
4. Open one in-scope WSS connection; record handshake status and subprotocol.
5. Send one predefined **read-only/subscribe** message using synthetic data.
6. Inspect client→server and server→client messages, `requestId`, `roomId`, ack/error.
7. Run negative cases under separate accounts—**never reuse positive-case sessions/cookies**.
8. Test close/reconnect per policy and correlate with events, fixtures, and authorized backend logs.
9. Save redacted traces, recording `PASS`/`FAIL`/`BLOCKED`/`INCONCLUSIVE`.

Never blindly replay side-effecting `approve`/`publish` messages merely because they appeared in History. Side-effecting features require integration tests and dedicated cleanup.

### 8.3. Keep Observation Levels Distinct

**Handshake accepted:** Connection upgraded or established over valid transport. Does not prove principal authorization.

**Message accepted:** Server received or acknowledged the message at protocol level. Does not guarantee subscription succeeded or action ran.

**Authorized effect:** Server executed the expected action or delivered data per principal/resource policy; compare against test goals.

**Negative authorization:** When a principal lacks permission, prove **zero unauthorized data or side effects** under test conditions. Absence of a client ack is insufficient if background work ran.

### 8.4. Controlling Rates, Timeouts, and Connections

Long-lived WebSocket connections consume sockets, memory, buffers, and subscription slots. Enforce:

- Concurrent connection caps per account and across the whole run.
- Low message rates and total budgets; retries count toward quotas.
- Sensible timeouts for ack/event waits, heartbeats, and total test cases.
- Max lab connection lifetimes so stray sockets do not leak.
- Stop criteria on `429/5xx`, unexpected closes, rising server errors, queue growth, or owner request.

**Never open thousands of sockets or flood messages** to probe capacity without a separate approved load/stress test. Safe WebSocket DAST never tests unplanned DoS.

## 9. Reading and Reviewing Java/Spring WebSocket Code

### 9.1. Handshake Auth and Message Auth Are Two Responsibilities

In Spring, apps may use raw WebSocket handlers or **STOMP over WebSocket** with `@MessageMapping`, broker destinations, and interceptors. Principals may inherit from the HTTP handshake or be established during protocol `CONNECT`/auth frames depending on design.

Illustrative WebSocket handler registration:

~~~java
@Configuration
@EnableWebSocket
class WebSocketConfig implements WebSocketConfigurer {
    private final WebSocketHandler reportHandler;
    private final HandshakeInterceptor authenticationInterceptor;

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(reportHandler, "/ws/reports")
                .addInterceptors(authenticationInterceptor)
                .setAllowedOrigins("https://app-staging.example.test");
    }
}
~~~

This snippet illustrates **configuration placement**, not a complete implementation. Verify whether `authenticationInterceptor` genuinely validates credentials, rejects unauthorized handshakes, and binds the right principal to the session. `setAllowedOrigins` handles browser Origin checks only—never replacing authentication. Also review Spring Security filters, gateways, or STOMP brokers where used.

### 9.2. A Handler Exposed to BOLA Risks

~~~java
// Java/Spring pseudocode: UNSAFE if permissions are unchecked.
void onMessage(WebSocketSession session, SubscribeRequest request) {
    String roomId = request.roomId();
    roomSubscriptions.subscribe(session.getId(), roomId);
}
~~~

If `roomId` comes from the client and the system relies solely on a logged-in connection without checking principal read access on `roomId`, any `MEMBER` can subscribe to unauthorized rooms. **Subscribing** is an action requiring authorization even though it mutates no database records.

Illustrative safer design:

~~~java
void onMessage(WebSocketSession session, SubscribeRequest request) {
    Principal principal = session.getPrincipal();
    if (principal == null) {
        rejectMessage(session, request.requestId(), "AUTH_REQUIRED");
        return;
    }

    Room room = rooms.findById(request.roomId()).orElse(null);
    if (room == null || !accessPolicy.canRead(principal, room)) {
        rejectMessage(session, request.requestId(), "ACCESS_DENIED");
        return;
    }

    roomSubscriptions.subscribe(session.getId(), room.id());
}
~~~

This is **reference logic** using hypothetical classes/methods and omitting full concurrency, error, close/revoke, quota, and async handling. In production:

- `accessPolicy` must use **server-verified principals and memberships**, never client-supplied message roles.
- Enforce permissions at subscribe and at event dispatch if policy demands immediate revocation.
- Never retain stale subscriptions indefinitely after logout or privilege changes.
- Verify tenant, owner, share grants, state, and business constraints.
- Cap subscription counts, `roomId` lengths, and channel actions.

### 9.3. STOMP: `CONNECT`/`SUBSCRIBE`/`SEND` and Brokers

In STOMP over WebSocket, **HTTP handshake** and **STOMP `CONNECT`** are separate steps. Apps can inherit users from HTTP sessions or handle credentials in inbound channel interceptors. Never assume STOMP `login`/`passcode` headers are authenticated unless code actually validates them.

Boundaries to inspect:

| STOMP frame / path | Security question |
|---|---|
| `CONNECT` | Where does the principal come from? When are credentials verified? |
| `SUBSCRIBE` to `/topic/...` | Is the user permitted to **receive** data from that destination? |
| `SEND` to `/app/...` | Is the user permitted to **invoke** that action? |
| `SEND` to `/topic/...` | Are clients prevented from publishing directly to broadcast destinations? |
| `@MessageMapping` messages | How do services check action/object/tenant? |
| Broker relay / user destinations | Are routing, session cleanup, and receive rights consistent? |
| `DISCONNECT` | How are subscriptions canceled, resources freed, and audits logged? |

**Guarding only `@MessageMapping` does not stop unauthorized private subscriptions** if broker/destination policies permit arbitrary `SUBSCRIBE`. Inspect both inbound `SUBSCRIBE`/`SEND` guards and outbound message dispatch, especially with simple brokers or relays.

Annotated controller example:

~~~java
@Controller
class ReportMessageController {
    private final ReportService reports;

    @MessageMapping("/reports.status")
    void getStatus(StatusRequest request, Principal principal) {
        if (principal == null) {
            throw new AccessDeniedException("Authentication required");
        }
        Report report = reports.findById(request.reportId()).orElseThrow();
        if (!reports.canRead(principal, report)) {
            throw new AccessDeniedException("Not permitted");
        }
        // Dispatch status to verified principal/connection.
    }
}
~~~

This is not a complete runnable program. Inspect response routing, topic/subscription permissions, serialization, where `Principal` originates, and STOMP exception handlers.

### 9.4. Authorization During Event Dispatch

Scenario:

~~~text
09:00 MEMBER_A subscribes to ROOM-A validly.
09:05 MEMBER_A's permission on ROOM-A is revoked.
09:06 Worker dispatches report-ready event into ROOM-A.
~~~

If the server checks permissions only at subscribe time, A may still receive the 09:06 event. Depending on policy, the system should cancel subscriptions on permission changes, check permissions before dispatch, limit lifetimes, or apply another consistent control. Test plans should measure **the acceptable window for new permissions to take effect** rather than merely asking “is the socket still open?”.

A socket may validly stay open for public channels while blocking private events. Revocation does not always require closing the entire socket, provided data and action policies are enforced.

## 10. Combining Semgrep and CodeQL in the Plan

### 10.1. Use SAST for Inventory, Not Immediate Vulnerability Claims

Semgrep can flag route/handler registrations and where user input flows into subscribe/publish operations. Small syntactic rule to review Spring WebSocket endpoint registrations:

~~~yaml
rules:
  - id: spring-websocket-handler-registration-review
    languages: [java]
    severity: INFO
    message: >-
      Review WebSocket handler: handshake auth, Origin,
      session, subscription, and message authorization.
    pattern: $REGISTRY.addHandler($HANDLER, ...)
~~~

**Limitations:** This rule matches only one `addHandler` pattern; it misses STOMP endpoints, bean-based wiring, wrappers, and other frameworks, and cannot tell if the handler is safe. Safe handlers still match. Test rules on fixtures matching your Semgrep/Java versions rather than treating a snippet as a complete rule suite.

For STOMP, add rules reviewing `@MessageMapping` or `ChannelInterceptor` to locate policy points. Avoid rules claiming “missing annotation => vulnerability”, since auth can sit in HTTP filters, channel interceptors, or services.

### 10.2. CodeQL and Message Source-to-Sink Analysis

In dataflow models, focus on:

| Element | Examples | What to verify |
|---|---|---|
| Source | `roomId`, `reportId`, `action`, `tenantId` from JSON/STOMP messages | Is data client-controlled? |
| Propagation | Handler → service → repository or broker | Through which layers is data transformed/passed? |
| Sink | Record lookups, event dispatches, state updates, subscriptions | Is authorization decided right before the action? |
| Identity | `WebSocketSession.getPrincipal()`, `SecurityContext` | Is it verified and still valid per policy? |
| Guard | `accessPolicy.canRead`/`canApprove` and scoped queries | Bound to the right principal and resource? |
| Runtime | Deployed endpoint/protocol/profile | Is this code reachable in live deployments? |

CodeQL supports AST, call graph, and dataflow/taint queries depending on language/framework/query libraries. **Never assume CodeQL or Semgrep understands every business rule** in STOMP, Socket.IO, raw WebSockets, brokers, and queued downstream services.

### 10.3. Static Finding Triage Example

SAST flags a handler taking `roomId` and calling `subscribe(sessionId, roomId)` with no visible guard in the handler. At least three possibilities exist:

1. **Genuine missing authorization:** no layer checks permissions on `roomId`.
2. **Guard sits in service/interceptor:** SAST missed or lacked modeling for it.
3. **Unreachable or non-user-controlled route:** verify runtime/sources.

To conclude, inspect handlers, interceptors, policy services, subscription managers, broker routes, deployed builds, and run dual-account tests against synthetic `ROOM-A`. Observing zero events once **is not enough to close a false positive** without a control event.

## 11. Integrated Testing Workflow and Outcome Classification

### 11.1. Six Operational Steps

1. **Lock contract:** WSS host, protocol, origin, auth, message schemas, roles, tenants, rooms/fixtures, limits, and allowed impact.
2. **Inventory:** inspect endpoint configs, OpenAPI/protocol docs, controllers/handlers, broker destinations, and client-used events.
3. **Handshake:** run valid and out-of-policy handshake checks with test sessions; record TLS, HTTP status/transport, Origin, subprotocols, and auth steps.
4. **Message:** run positive/negative tests for subscribe/publish/approve, schemas, object IDs, and tenants, backed by control fixture events.
5. **Session:** test token expiry, logout, revocation, reconnect, and cleanup using approved safe test controls.
6. **Triage & regression:** compare responses/messages/effects against policy, add automated tests, and archive revision-pinned evidence.

Do not collapse everything into one fuzz run. Side-effecting cases need dedicated integration harnesses with cleanup and final-state observability.

### 11.2. Result Labels

| Label | When to use |
|---|---|
| `PASS` | Test path evidenced behavior compliant with policy |
| `FAIL` | Out-of-policy behavior confirmed with valid accounts/fixtures |
| `BLOCKED_AUTH` | Failed to verify test principal/session in this case |
| `BLOCKED_SCOPE` | Lacked permission to test target endpoint, message, or effect |
| `BLOCKED_ENV` | Endpoint, broker, fixture, or observability unavailable |
| `BLOCKED_THROTTLED` | Blocked by rate/quota policies; cannot continue |
| `INCONCLUSIVE` | Sent/received messages yet could not verify effects or data source |
| `NOT_RUN` | Not executed |

**A negative case receiving zero events** may be `INCONCLUSIVE` if no event fired or the test room never existed. **A positive case missing an ack** may be a network/session failure rather than permission denial. Reporting rules must define **clear decision criteria**.

### 11.3. Common False-Positive / False-Negative Pitfalls

| Observation | Common mistake | Further investigation |
|---|---|---|
| HTTP `101` | “Passed all auth” | Test message and subscription permissions |
| Origin rejected | “No CSWSH anywhere” | Inspect allowlists, cookies, non-browser clients |
| `200` on `/login` | “Socket authenticated” | Check redirects and actual WS state |
| Zero events for `MEMBER_B` | “Properly blocked” | Did a test event fire and did A receive it? |
| `MEMBER_B` receives `ROOM-A` event | “Confirmed BOLA” | Is valid sharing enabled, and is B's session genuine? |
| Expired token keeps socket open | “Always a bug” | Check policy limits and revalidation windows |
| Socket closes after revoke | “All subscriptions canceled” | Check queues/events post-close and other open sockets |
| Error message claims success | “Action succeeded” | Verify database/worker fixtures |
| `429`/timeouts in tests | “No vulnerabilities” | Slow down, mark blocked, and restore observability |

### 11.4. Security Impact Conclusions

A **private message from `ROOM-A` delivered to an unauthorized `MEMBER_B`** over a verified B session on an unshared fixture is strong evidence of an authorization defect. Identify whether the flaw sits in handlers, brokers, routing, or caches, while **the leakage impact** remains significant.

An `ANON` connection upgrading cleanly may be completely valid if restricted to public channels; never assign high severity solely from `101`. A missing Origin check is likewise a candidate requiring cookie/cross-site/policy verification before claiming exploitable CSWSH.

## 12. Integrating WebSocket Security into CI/CD

### 12.1. Appropriate Test Layers

~~~mermaid
flowchart TD
    A[PR modifies WebSocket handler/protocol] --> B[SAST Semgrep/CodeQL and policy review]
    B --> C[Unit tests: validators + authorization policy]
    C --> D[Integration tests: broker, fixtures, and sessions]
    D --> E[Deploy staging by revision]
    E --> F[WebSocket client + limited ZAP observation]
    F --> G[Handshake / message / session evidence]
    G --> H[Triage PASS/FAIL/BLOCKED]
    H --> I[CI gate and coverage report]
~~~

**Unit tests** target schemas, validation, and permissions over synthetic principals/rooms/reports. **Integration tests** verify brokers, session stores, event dispatch, and resource states. **DAST** on staging verifies TLS/proxies, auth, Origin, reconnects, and live message flows. Never replace dedicated policy tests with “ZAP reported 0 alerts”.

### 12.2. Illustrative Test Manifest

~~~yaml
service: reports-websocket
environment: staging
deployment_revision: "<COMMIT_SHA>"
endpoint: "wss://app-staging.example.test/ws"
protocol: "json-messages-v1"
allowed_origins:
  - "https://app-staging.example.test"
test_identities: [ANON, MEMBER_A, MEMBER_B, MEMBER_T2, ADMIN_T1]
phases:
  handshake: [valid_session, anonymous, invalid_token, origin_policy]
  message: [subscribe_owner, subscribe_other, subscribe_other_tenant]
  session: [expiry, logout, permission_revoke, reconnect]
effects:
  read_only_messages: [subscribe, getStatus]
  state_changing_messages: "isolated-integration-test-only"
limits:
  connections_per_account: 1
  messages_per_case: 5
  global_deadline_minutes: 20
report:
  capture_handshake: true
  capture_message_outcomes: true
  capture_identity_at_test: true
  redact_credentials: true
~~~

This is an **illustrative policy manifest**, not YAML directly executable by ZAP Automation Framework. Implement it using test clients, integration runners, and ZAP components compatible with your protocol/version.

### 12.3. Measuring Coverage Separately by Layer

~~~text
Handshake coverage =
  in-scope handshake cases validly evaluated
  / approved handshake cases

Message authorization coverage =
  principal + message type + destination + object + state cases
  executed with valid evidence
  / approved message authorization cases

Session lifecycle coverage =
  evidenced expiry + logout + revoke + reconnect cases
  / approved session lifecycle cases
~~~

Never collapse denominators into one undefined “WebSocket coverage” percentage. One valid connection and one owner subscribe do not cover cross-tenant subscribes or mid-socket permission revocation.

For example, **24 message cases** yield 13 PASS, 3 FAIL, 5 BLOCKED, and 3 NOT_RUN. Cases with valid evaluative evidence equal **(13 + 3) / 24 = 66.7%** (rounded). The remaining eight are not PASS, and the three FAILs require investigation. Job completion does not equal full message coverage.

### 12.4. Release Gates and Impact Controls

- Block releases per policy when **private data leakage or unauthorized action execution is confirmed**.
- For `BLOCKED`/`INCONCLUSIVE` cases, track owner, cause, and next steps; never quietly fold into PASS.
- Whenever auth, broker routing, or role/tenant policies change, rerun negative same-role/other-object and cross-tenant cases.
- Whenever timeouts, token TTLs, reconnect, or logout change, rerun session lifecycle cases.
- Never store tokens/cookies/tickets or private payloads inside CI artifacts.
- Never run load tests or flood connections against shared staging; resource tests need separate approval.

## 13. Hands-On Exercise: Test Plan for a Report Notification Channel

**Context:** A staging reporting app serves WebSockets at `wss://app-staging.example.test/ws`. The frontend uses session cookies and browsers send `Origin`; the backend accepts JSON messages. Three synthetic accounts exist: `MEMBER_A` in `T1` owning `ROOM-A`, `MEMBER_B` in `T1` lacking `ROOM-A` rights, and `MEMBER_T2` in `T2`. `MANAGER_T1` may approve reports for assigned teams. `ROOM-A` receives synthetic event `REPORT-READY-01`. The system supports logout and permission revocation inside an isolated test harness.

**Test permissions:** Max one concurrent connection per account; low message rates; run only `subscribe`, `getStatus`, and prepared session-admin operations. State-changing `approve` messages run solely in isolated integration tests with rollback. Never target production or out-of-scope IdPs.

### Initial Data

**Recorded handshake for `MEMBER_A`:**

~~~http
GET /ws HTTP/1.1
Host: app-staging.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app-staging.example.test
Cookie: session=<REDACTED_MEMBER_A_TEST_COOKIE>
~~~

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

**Client message sent:**

~~~json
{"type":"subscribe","requestId":"REQ-A1","roomId":"ROOM-A"}
~~~

**Server reply after fixture event:**

~~~json
{"type":"event","requestId":"REQ-A1","roomId":"ROOM-A","event":"report-ready","reportId":"RPT-A"}
~~~

### Task A — Analyze the Handshake

Answer:

1. What does HTTP 101 prove, and what does it **fail to prove** about permission to read `ROOM-A`?
2. Is `Sec-WebSocket-Key` user authentication?
3. List three conditions to inspect when assessing CSWSH in cookie-authenticated apps.
4. If `ANON` also receives `101` yet can only read public channels, is that automatically a vulnerability?

### Task B — Subscribe Authorization Matrix

Create at least six cases across `ANON`, `MEMBER_A`, `MEMBER_B`, and `MEMBER_T2` subscribing to `ROOM-A`, `ROOM-B`, a nonexistent room, and a public channel. Document:

- Verified actual identity and tenant before sending requests.
- Room ID, ownership, and sharing status.
- Sent message with unique `requestId`.
- Expected ack/error and **received/unreceived events**.
- Positive control proving the fixture event actually fired.

**Follow-up question:** Why is seeing `MEMBER_B` receive zero events for five seconds insufficient to conclude the backend properly denied access?

### Task C — Testing Permissions on Session Changes

Starting with `MEMBER_A` subscribed to `ROOM-A`:

1. Test harness revokes A's access to `ROOM-A`.
2. Fire a second fixture event into `ROOM-A`.
3. Check whether A receives the private event past the policy-allowed enforcement delay.
4. Attempt reconnect using the revoked or expired credential.
5. Verify connections/subscriptions clean up per policy.

Distinguish **socket stays open while private data stops** from **socket continues delivering private events**. Never assume every socket must close instantly if policy requires canceling subscriptions instead.

### Task D — Interpreting Anomalous Observations

| Observation | What can you conclude? |
|---|---|
| `MEMBER_A` handshake 101 | ? |
| `MEMBER_B` handshake 101, subscribe `ROOM-A` returns `ACCESS_DENIED` | ? |
| `MEMBER_B` receives no event, yet A also receives none | ? |
| Fake Origin rejected by server | ? |
| Token A expired yet A still receives private messages | ? |
| After revoke, A's socket stays open yet receives no private events | ? |
| `MEMBER`'s `approve` message returns `accepted`, no job log yet | ? |

### Task E — Finding Review Points in Spring

Suppose a handler contains:

~~~java
void handleSubscribe(WebSocketSession session, SubscribeRequest req) {
    subscriptions.add(session.getId(), req.roomId());
}
~~~

Identify potentially missing checks: authentication, principal source, room rights, tenant, subscription limits, cleanup, and post-revocation enforcement. List other configurations you must inspect before asserting the handler is vulnerable at runtime.

### Task F — Computing Coverage

The team designed three sets:

| Set | Total cases | Validly evaluated | Blocked/Not run |
|---|---:|---:|---:|
| Handshake | 8 | 7 | 1 |
| Message authorization | 24 | 16 | 8 |
| Session lifecycle | 10 | 4 | 6 |

Calculate per-layer coverage rates. Why shouldn't they be combined into a single number claiming “WebSockets fully tested”?

### Suggested Answers

1. **A:** HTTP 101 over HTTP/1.1 proves protocol upgrade succeeded; it does not prove role/room authorization. `Sec-WebSocket-Key` is not a user token. For CSWSH, check cross-site cookie delivery, Origin validation, and message authorization; anonymous 101 can be valid for public channels.
2. **B:** Include positive `MEMBER_A` receiving `ROOM-A` events, negative `MEMBER_B` and `MEMBER_T2` receiving no `ROOM-A` events when unauthorized, plus public/`ANON` per contract. If A also missed events, fixtures may have failed to emit or the connection broke; negative evidence is `INCONCLUSIVE`.
3. **C:** After revocation, the server must apply updated rights within the published window—by closing the socket, canceling subscriptions, or checking rights at dispatch. Reconnects with invalid credentials must reject or restrict to public channels per policy.
4. **D:** 101 does not prove authz; `ACCESS_DENIED` shows denial in that context, yet still confirm B receives zero private events. Rejected Origin proves only the tested case. Expired token still receiving data must be judged against revalidation policy. Open socket receiving no private events may match policy. `accepted` does not prove action completion.
5. **E:** No guard is visible in the snippet, though guards may sit in handshakes/filters/interceptors/services or the subscription manager. Inspect deployed code and test with principal/room fixtures before concluding.
6. **F:** Handshake = **7/8 = 87.5%**; message = **16/24 ≈ 66.7%**; session = **4/10 = 40%**. Each layer has distinct denominators, behaviors, and risks; many cases remain unverified.

### Completion Criteria

- Plan includes at least one **valid handshake** and one **policy-rejected handshake**.
- Includes positive/negative **subscribe/publish or action** cases on test rooms/objects.
- Describes how principal identity and token/session state are reliably verified.
- Includes **logout/revoke/reconnect** tests and criteria proving zero unauthorized private data arrives.
- Specifies connection/message caps, scope, timeouts, stop criteria, owner, and synthetic data.
- Reports coverage and `PASS`/`FAIL`/`BLOCKED`/`INCONCLUSIVE` separately per layer.

## 14. Checklist Before Certifying WebSocket Security

### Handshake

- [ ] Host, `wss` scheme, path, protocol, and environment are within scope.
- [ ] Confirmed raw WebSocket, STOMP, or Socket.IO and exact transport version.
- [ ] Never inferred authentication solely from `101` or `Sec-WebSocket-Key`.
- [ ] Tested valid, invalid, expired, and anonymous tokens/cookies per policy.
- [ ] Assessed Origin/cookies/`SameSite` in browser contexts without treating Origin as user auth.
- [ ] Checked allowed origins/subprotocols, gateway/TLS termination, and pre-upgrade errors.
- [ ] Avoided active-scanning IdPs or out-of-scope hosts.

### Messages and Subscriptions

- [ ] Cataloged message types, schemas, destinations, actions, and side-effect levels.
- [ ] Tested role, owner, tenant, group, and state on every sensitive message.
- [ ] Never trusted client-supplied role/tenant/`ownerId` without verification.
- [ ] Tested both subscribe rights **and** private event delivery rights.
- [ ] Used control fixture events/acks/errors to separate denial from missing events.
- [ ] Verified limits on reassembled fragmented payloads, compression, queues, rates, and subscriptions.
- [ ] Handled mistyped JSON/binary, missing fields, and unknown actions safely.
- [ ] Never stopped at `accepted` responses without verifying worker side effects.

### Sessions and Lifecycle

- [ ] Documented policies for token expiry, logout, revocation, and role/tenant changes.
- [ ] Verified reconnect performs fresh authentication without silently restoring revoked access.
- [ ] Verified subscription cancellation and event blocking on permission changes.
- [ ] Isolated sessions per account; redacted tokens/cookies in logs and artifacts.
- [ ] Verified heartbeats/idle timeouts, close cleanup, and connection budgets.
- [ ] Never retried side-effecting messages when prior outcome was uncertain.

### SAST/DAST and CI/CD

- [ ] SAST located handlers, policies, message flows, and brokers for the exact framework.
- [ ] DAST/ZAP recorded handshake, message, and session evidence on the target deploy.
- [ ] Used dedicated accounts, fixtures, `requestId`s, and event IDs for positive/negative pairs.
- [ ] Never equated code review, 0 alerts, or socket `101` with full coverage.
- [ ] Classified `PASS`/`FAIL`/`BLOCKED`/`INCONCLUSIVE`/`NOT_RUN` strictly by evidence.
- [ ] Preserved revision, protocol/tool versions, policy, owner, stop criteria, and per-layer coverage.
- [ ] Never generated load, corrupted data, or accessed out-of-scope resources.

## Summary

WebSocket security testing requires **three separate layers of evidence**: **handshakes** prove connection establishment and initial auth; **messages** prove schemas, action/subscription authorization, and real data boundaries; and **sessions** prove policies remain enforced when tokens expire, rights are revoked, or clients reconnect. An HTTP `101` does not prove room-read permission, receiving zero events does not prove denial, and an open socket after logout is not automatically a bug if private access was disabled per policy.

In **DEVSECOPS_SAST_DAST**, Semgrep and CodeQL locate review points across controllers, handlers, interceptors, services, and brokers; OWASP ZAP paired with WebSocket test clients observes the live application; and integration tests with synthetic fixtures verify side effects and session transitions. A strong plan explicitly defines **origins, identities, tenants, channels, message types, states, impact bounds, and evidence**, while tracking handshake/message/session coverage in CI/CD rather than relying on connection counts or “0 alerts”.
