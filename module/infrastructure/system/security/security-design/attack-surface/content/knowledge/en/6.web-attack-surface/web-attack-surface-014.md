# WebSocket endpoint

A WebSocket endpoint is an endpoint enabling clients and servers to maintain a bidirectional connection for exchanging messages within a single connection session. Unlike the standard HTTP request/response model, WebSocket keeps a connection open and transmits data in both directions without requiring clients to issue a new HTTP request per message. This suits chat, live notifications, continuously updating dashboards, real-time collaboration, and streaming state data.

In web attack surface management, a WebSocket endpoint must be inventoried as an application interface with its own authentication, authorization, data contract, and lifecycle. A single endpoint such as `/ws` can serve many distinct functions or channels; recording only hostname and port fails to capture who can connect, which messages are accepted, which rooms users can join, or what data is broadcast.

WebSocket connections usually begin with an HTTP handshake and then upgrade to a WebSocket connection. Controls at handshake time are only part of security. The application must also verify individual messages, cap resources, manage long-lived sessions, and revoke privileges when identities or business states change.

## 1. What is a WebSocket endpoint?

WebSocket is a bidirectional protocol defined in RFC 6455. Clients typically initiate connections using URIs with scheme `ws://` or `wss://`. In traditional HTTP/1.1, the client sends a handshake request with protocol-upgrade headers; the server accepts with `101 Switching Protocols` if negotiation succeeds. Both sides then exchange WebSocket frames over the established connection.

`wss://` uses TLS to protect data in transit, playing a role analogous to HTTPS for HTTP. In production environments, connections may traverse CDNs, reverse proxies, load balancers, or API gateways before reaching the application. Intermediaries must properly support and configure WebSocket upgrades, timeouts, and required headers.

A WebSocket endpoint is typically characterized by:

- **Host/domain:** the virtual host or domain name receiving connections.
- **Path:** paths such as `/ws`, `/realtime`, or `/socket`.
- **Scheme and transport:** `ws` or `wss`, typically over TCP and TLS when using `wss`.
- **Subprotocol:** application protocol negotiated via `Sec-WebSocket-Protocol`, if any.
- **Handshake policy:** accepted Origins, initial authentication, and connection limits.
- **Message contract:** message types, schemas, sizes, actions, and responses.
- **Channel or room:** data scope the connection is allowed to join.
- **Identity and authorization:** which users or workloads may connect and what they may do.
- **Lifecycle:** lifetime, heartbeats, re-authentication, close codes, and revocation mechanisms.

For example, `wss://realtime.example.test/ws` may let logged-in users receive order notifications. Another connection to the same path might subscribe to customer support channels or dashboard updates. Despite identical URLs, required actions and permissions can differ by message type and channel.

## 2. How WebSockets differ from HTTP polling and Server-Sent Events

Real-time technologies differ in connection models and security surfaces.

| Mechanism | Data direction | Characteristics | Points to review |
|---|---|---|---|
| HTTP polling | Client asks, server answers | Each update usually creates a new request | Rate limits, per-request auth, caching, and request load |
| Long polling | Client sends request; server holds until data or timeout | Long-lived HTTP requests recreated repeatedly | Proxy timeouts, concurrent requests, and sessions |
| Server-Sent Events (SSE) | Server pushes to client | One-way HTTP stream; clients typically use separate requests to send data | Auth, stream lifetime, reconnects, and data permissions |
| WebSocket | Bidirectional | Long-lived connection; messages can flow from either side | Handshake, Origin, auth, per-message permissions, backpressure, and connection lifecycle |

Do not choose WebSockets merely because fast updates are desired. If the application only needs server-to-client one-way events, SSE may be simpler. When continuous low-latency bidirectional communication is needed, WebSockets fit well yet require managing connection state, resources, and long-lived permissions.

## 3. Path of a WebSocket connection

A connection may pass through multiple layers before upgrading and forwarding to the application.

```mermaid
flowchart LR
    C[Browser / Client] --> D[DNS]
    D --> T[TLS termination]
    T --> E[CDN / WAF / Load Balancer]
    E --> P[Reverse Proxy / Gateway]
    P --> H[WebSocket handshake handler]
    H --> A[Authentication]
    A --> Z[Connection authorization]
    Z --> M[Message dispatcher]
    M --> R[Room / Channel service]
    R --> S[Application services]
    S --> DB[(Database / Event store)]
```

At each layer, understand which component is responsible and what data is forwarded:

- DNS resolves the hostname to the service or edge address.
- TLS protects transport up to the TLS termination point; when TLS terminates at a proxy, secure the proxy-to-backend hop per architecture.
- CDNs, WAFs, and load balancers must support WebSocket upgrades, maintain appropriate timeouts, and forward necessary headers.
- Reverse proxies route paths and may add or alter headers. Backends should trust proxy headers only from verified proxies.
- Handshake handlers verify protocol, Origin, and connection conditions.
- Authentication identifies the caller; authorization determines whether the caller may connect or join scopes.
- Message dispatchers validate message types, schemas, permissions, and limits before invoking services.
- Channel services route data to exact recipients or rooms.

Do not assume a WAF or gateway inspects every message after the handshake. Some edge layers evaluate only the initial request; post-upgrade WebSocket frames may bypass standard HTTP inspection rules. Verify per-product message inspection capabilities and place essential controls inside the application.

## 4. Handshake and connection negotiation

The handshake is the stage where a client requests upgrading from HTTP to WebSocket. In HTTP/1.1, requests typically carry `Upgrade: websocket`, `Connection: Upgrade`, `Sec-WebSocket-Key`, and `Sec-WebSocket-Version`. The server returns `101` when accepting the upgrade. Newer HTTP protocols may use extended CONNECT depending on client and infrastructure support; do not assume every path uses identical handshake mechanics.

In the inventory, record:

- URL and path used for handshake.
- Supported HTTP versions and upgrade mechanisms.
- Headers or metadata needed for routing.
- Accepted Origin policy and subprotocols.
- Pre-handshake or handshake authentication mechanisms.
- Rejection conditions and error codes on invalid handshakes.
- Timeouts, header size limits, and connection caps.

Subprotocols align client and server on an application protocol, such as a concrete message format or real-time API. Servers should accept only defined subprotocols, and clients should verify the server selected an expected value. Never treat a subprotocol as a secret or authentication substitute.

A successful handshake proves only that a connection was established. It does not mean the client is permitted to read all data or send every message type. Those permissions must be checked in subsequent steps.

## 5. Classifying WebSocket endpoint groups

An application can use WebSockets for varied purposes. Classify by function and caller type rather than collapsing everything into one generic record.

| Group | Examples | Risks to consider |
|---|---|---|
| Chat and messaging | Private chat, support rooms, internal messaging | Cross-room leakage, sender spoofing, spam, and message retention |
| Notifications | Order status, alerts, account notifications | Misdelivering data to wrong users or tenants |
| Real-time dashboards | Metrics, transaction status, operations | Internal info disclosure and administrative data access rights |
| Collaboration | Document editing, cursors, presence | Unauthorized document access, update conflicts, and message abuse |
| Trading or transactions | Pricing, order status, financial events | Data integrity, event ordering, and action authorization |
| Device/IoT gateways | Telemetry, device control commands | Device identity, command authorization, and operational safety |
| Admin/operations | Job control, log streams, consoles | Elevated privileges, auditing, session lifetime, and access control |
| Service-to-service | Internal event streams between workloads | Workload identity, mTLS, channel permissions, and network segmentation |

Endpoints controlling devices or privileged jobs must be assessed by message consequences. A read-only notification connection has different requirements than one accepting state-changing commands.

## 6. Designing a WebSocket inventory

Each record should describe the endpoint, handshake, callers, message contract, and data scope. When one URL serves multiple subprotocols or features, link separate operations and policies so permission differences are not obscured.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identifier | Endpoint ID, application ID, service ID | Link to application inventory |
| Address | Host, path, scheme, port, environment | Identify connection endpoint |
| Protocol | WebSocket version, HTTP handshake mode, subprotocol | Define negotiation mechanics |
| Exposure | Internet, partner, internal, admin-only | Identify reachable sources |
| Origin | Allowed origins, validation policy | Identify which web origins may initiate connections per policy |
| Authentication | Cookie session, bearer token, mTLS, workload identity | Define how callers are identified |
| Authorization | Role, tenant, room/channel, message action | Define permissions across each scope |
| Message contract | Message types, schema/version, size limit | Define accepted data |
| Lifecycle | Idle timeout, max duration, heartbeat, re-auth | Manage long-lived connections |
| Resource limits | Connections/user/IP, rate, queue, payload size | Curb resource abuse |
| Controls | TLS, validation, auditing, origin check, backpressure | Document controls |
| Dependencies | Gateway, broker, pub/sub, database, downstream services | Understand data flows and impact |
| Ownership | Business owner, technical owner, operations | Assign reviews and remediation |
| Evidence | Source, observed_at, review date, change reference | Traceability and freshness assessment |

Example record:

```yaml
endpoint_id: customer-notification-ws-prod
application: commerce-web
service: realtime-notification
endpoint:
  scheme: wss
  host: realtime.example.test
  path: /ws/notifications
  port: 443
subprotocols:
  - notification.v1
exposure: internet
origin_policy:
  mode: exact_allowlist
  allowed_origins:
    - https://shop.example.test
authentication:
  method: session_cookie
  revalidation: on_sensitive_action
authorization:
  scope: user_and_tenant
  channels: user_notifications
message_contract:
  schema_version: 1
  max_message_bytes: 16384
  allowed_types: [subscribe, unsubscribe, acknowledge]
lifecycle:
  idle_timeout_seconds: 300
  heartbeat_seconds: 30
  max_connection_seconds: 3600
controls:
  tls: required
  per_message_authorization: true
  audit_events: enabled
owner: commerce-platform
lifecycle_status: active
```

Values are illustrative only. Concrete schemas should standardize enums and units. Never store session cookies, bearer tokens, private keys, or secrets in the inventory; record only mechanism types and references to credential management systems when needed.

## 7. Authenticating connections

WebSockets generally start with an HTTP handshake, letting applications reuse existing auth mechanisms while accounting for how browsers and clients transmit credentials.

Common approaches:

- **Session cookies:** browsers may automatically attach cookies matching domain/path during the handshake. Convenient, yet requires evaluating CSWSH, cookie flags, and Origin validation.
- **Bearer tokens:** clients attach tokens if libraries support custom headers. Standard browser WebSocket APIs cannot arbitrarily set all request headers, so browser architectures often use alternative patterns.
- **Token in first message:** clients send an auth message immediately after connecting. The server must hold the connection unauthenticated, emitting no data and blocking channel joins until verification succeeds.
- **Short-lived tickets:** clients fetch a single-use or very short-lived ticket via an authenticated HTTP endpoint and present it in the handshake. Tickets must bind to purpose, audience, and lifetime.
- **Mutual TLS or workload identity:** suited for machine-to-machine connections; verify certificate or workload identity and map to application permissions.

Avoid putting long-lived bearer tokens in query strings when alternatives exist. URLs can appear in access logs, proxy logs, telemetry, or monitoring tools. If architecture necessitates URL tickets, make them short-lived, single-use, narrowly scoped, and redacted from logs.

### Post-handshake authentication

When authentication occurs via an initial message, servers should enforce explicit connection states:

1. New connections start in an `unauthenticated` state.
2. Accept only auth messages with bounded schema and size.
3. Verify ticket/token, audience, expiry, issuer, and revocation status.
4. Bind principal, tenant, and credential expiry into connection context.
5. Allow channel subscriptions or business messages only after verification succeeds.
6. Close connections failing to authenticate within a timeout or hitting repeated auth errors.

Never let unauthenticated connections subscribe to channels, receive broadcasts, or call business services. Authenticating once also does not guarantee privileges stay valid for the connection's entire duration.

## 8. Origin validation and Cross-Site WebSocket Hijacking

Browsers normally send an `Origin` header when opening a WebSocket from a web page. If the server relies on automatically sent session cookies without verifying `Origin` properly, a malicious page can make a logged-in user's browser open a connection to the application. This scenario is called Cross-Site WebSocket Hijacking (CSWSH): the connection uses the victim's session while initiated by an untrusted origin.

Measures to consider:

- Enforce an exact origin allowlist by scheme, host, and port when relying on browser cookies.
- Compare origins using a standard parser; avoid substring checks or overly broad wildcards.
- Reject invalid or missing `Origin` headers in browser flows if policy requires `Origin`.
- Never treat `Origin` as user identity; non-browser clients can forge this header arbitrarily.
- Pair with true authentication and authorization on every action.
- Use appropriate `Secure`, `HttpOnly`, and `SameSite` cookie attributes; account for cross-site behavior and architectural needs.
- Verify Origin policies across all hostnames and proxy paths.

Origin validation is a supplementary control for browser models. It does not replace token authentication, mTLS, or access controls. For non-browser clients, rely on appropriate authentication rather than trusting `Origin`.

## 9. Authorization at connection, channel, and message levels

A common design mistake is authenticating users at connect time and then permitting any message or channel. WebSockets can remain open for long periods while roles, permissions, or tenant memberships change. Authorization must therefore operate across multiple levels.

**Connection-level authorization** decides whether a caller can open a connection to the endpoint. For instance, only logged-in users or workloads with valid certificates may connect.

**Channel/room authorization** decides whether a caller can join a data scope. For example, a user can subscribe only to chat rooms they belong to; a support agent can view only tickets within assigned scope.

**Message/action authorization** decides whether a caller can execute a specific operation. For example, a user may receive notifications yet lack permission to send order-status mutation commands; a room member may read messages without permission to add other users.

Principles to apply:

- Derive user ID, tenant ID, and role from verified identity context; never trust client-supplied values inside messages.
- Verify object and action permissions server-side before reading or mutating data.
- On room subscription, verify current membership before adding the connection to the room.
- Never use hard-to-guess room names as a security control.
- Re-check permissions on sensitive messages and when privileges can change mid-session.
- Revoke or update memberships when users are locked, leave tenants, are removed from rooms, or have sessions revoked.
- Never broadcast sensitive data across all connections merely because they share an endpoint.

## 10. Message schemas and data handling

Post-handshake, applications receive messages containing JSON, binary, or custom formats. Every message type should have an explicit schema, version, bounds, and business rules.

Example valid subscribe message:

```json
{
  "type": "subscribe",
  "version": 1,
  "channel": "order-status",
  "resourceId": "order-123"
}
```

In this example, `resourceId` is client-supplied data, not proof that the client may access that order. The server must extract the principal from connection context and verify resource permissions before registering the channel.

Message controls should include:

- Allowlist of supported message types and schema versions.
- Validation of types, required fields, string lengths, numeric ranges, and nesting depth.
- Frame/message size caps and collection element limits.
- Rejecting unsupported fields when they risk confusion or logic bypass.
- Context-aware encoding normalization and data handling; escape output when placed into HTML.
- Verifying permissions and business rules before calling downstream services.
- Capping message counts, rates, processing depth, and concurrent tasks per connection.
- Using idempotency or sequence/version checks for actions that may be retried.
- Safe error handling returning no stack traces, queries, or internal details.

Never trust client-supplied `userId`, `tenantId`, `role`, `isAdmin`, or `channel` to decide privileges. These fields are request inputs; the server must verify and map them against current identity and permissions.

## 11. Channel, room, and broadcast management

Channels or rooms distribute messages to groups of connections. They represent critical data boundaries, particularly in multi-tenant applications.

A secure design should:

- Define who may create, join, leave, and administer channels.
- Map channels to resources or tenants server-side.
- Verify membership and permissions prior to subscribing.
- Separate public, tenant-specific, user-specific, and administrative channels.
- Never let client-chosen channel names serve as the sole criterion for distributing data.
- Verify permissions before broadcasting events and resolve recipient lists server-side.
- Handle users leaving tenants, getting locked, or losing rights while connections remain open.
- Clean up memberships when connections close abnormally or nodes restart.

For broadcasts, know whether messages contain private data. An event merely stating "order updated" differs greatly in sensitivity from a payload carrying shipping addresses or payment amounts. Send only fields required for each recipient.

## 12. Connection lifecycle and long-lived session management

WebSocket connections outlive individual HTTP requests. Sessions may expire, users may log out, tokens may be revoked, or permissions may change while sockets stay open.

Lifecycle properties to design:

- **Idle timeout:** close connections inactive beyond a defined threshold.
- **Maximum connection age:** cap lifetime to force periodic re-authentication where appropriate.
- **Heartbeat/ping-pong:** detect dead connections and reclaim unused resources.
- **Re-authentication:** require re-verification when credentials expire or before sensitive actions.
- **Revocation:** close connections when sessions, users, devices, or workload identities are revoked.
- **Membership refresh:** update channels and permissions when users switch tenants or leave rooms.
- **Graceful close:** emit appropriate close codes and reasons without leaking sensitive details.
- **Reconnect policy:** cap retries and use exponential backoff to prevent connection storms.

Never rely solely on clients sending logout messages to revoke sessions. Servers need mechanisms linking connections to sessions/principals and closing affected connections on revocation events or failed permission checks.

## 13. Resource limits and abuse prevention

WebSockets hold resources for the duration of the connection. A single client can open many connections, flood messages, send large payloads, or stop reading server-pushed bytes. Rate-limiting the HTTP handshake alone is therefore insufficient.

Limits to consider:

| Limit | Objective |
|---|---|
| Connections per user/device/IP | Curb excessive connection opening |
| Handshake rate | Reduce connection churn and handshake abuse |
| Message rate | Curb spam and processing overload |
| Message/frame size | Prevent oversized payloads and memory exhaustion |
| Concurrent operations | Cap in-flight tasks per connection |
| Queue/buffer size | Prevent unbounded queuing for slow clients |
| Idle/max connection duration | Reclaim unneeded connections |
| Reconnect backoff | Prevent connection storms during outages |
| Per-channel subscription count | Limit how many rooms one client joins |

Apply backpressure when clients fail to consume data fast enough. Options include throttling frequency, coalescing events, dropping non-critical updates, or closing connections past thresholds. For critical business messages, design retry or event persistence so records are not lost.

Compression reduces bandwidth yet increases CPU overhead and carries risks around secret data under certain shared compression contexts. Enable only when needed, assess configurations, and avoid mixing secrets with attacker-controlled data in the same compression context if inference risk arises.

## 14. TLS, proxies, and infrastructure configuration

For endpoints crossing untrusted networks, prefer `wss://` to encrypt transport and authenticate servers. If TLS terminates at a CDN or load balancer, secure and authenticate the hop from that layer to the backend per network architecture.

Review infrastructure components:

- Do CDNs/WAFs support WebSockets and apply appropriate policies?
- Do load balancers have matching idle and max connection timeouts?
- Do reverse proxies properly forward `Upgrade`/`Connection` headers or equivalent mechanisms?
- Can backends be accessed directly to bypass edge policies?
- Are TLS certificates, SNI, hostnames, and protocol versions accurate?
- Do health checks verify service health without leaking internal details?
- Do autoscaling and deployments drain connections gracefully before terminating nodes?
- Do logs and tracing preserve correlation IDs without recording tokens or sensitive messages?

A proxy's default idle timeout may be shorter than the application's. Misaligned timeouts cause frequent disconnects and reconnect loops. Conversely, overly long timeouts retain unneeded connections and consume resources. Align timeouts end-to-end and test under realistic operational conditions.

## 15. Logging, auditing, and monitoring

WebSocket logging must support investigation without storing full message streams by default. Payloads can contain chat messages, personal data, tokens, or transaction info.

Events to record:

- Handshake successes/failures and general reasons.
- Endpoint, subprotocol, normalized `Origin`, and policy outcomes.
- Verified principal or service identity, tenant, and internal connection ID.
- Channel subscribe/unsubscribe events and authorization outcomes.
- Message type, processing status, duration, and error codes; prefer metadata over payloads.
- Rate limits, message size violations, queue overflows, and connection closures.
- Re-authentication, token/session revocations, and membership changes.
- Administrative events or critical business actions.

Never log session cookies, bearer tokens, auth tickets, private keys, or raw sensitive payloads. Use secret-free correlation IDs and connection IDs to trace across gateways, applications, and downstream services. Restrict log access, set retention periods, and protect logs from tampering.

Operational metrics should track active connections, handshake rate, handshake failure rate, messages per second, message size, queue depth, send latency, reconnect rate, close codes, CPU, and memory. Slice by endpoint, tenant, or version to spot anomalies without collecting unnecessary user content.

## 16. Common WebSocket risks

| Risk | Cause | Control direction |
|---|---|---|
| Cross-Site WebSocket Hijacking | Session cookies sent automatically while Origin goes unverified | Exact Origin allowlist, auth, and appropriate cookie policies |
| Broken authorization | Authenticating handshake only, skipping per-message/resource checks | Authorization at connection, channel, and message/action levels |
| Cross-tenant data leakage | Client picks rooms or server broadcasts across broad scopes | Server-side tenant/channel mapping and membership checks |
| Token leakage | Long-lived tokens in query strings or logs | Short-lived tickets, redaction, and secret-safe telemetry |
| Denial of service | Excessive connections, oversized messages, or unbounded queues | Rate limits, size/concurrency caps, backpressure, and timeouts |
| Session remains active | Token expires or user revoked while socket remains open | Re-auth, revoke events, and closing affected connections |
| Message injection/invalid state | Weak schemas or unvalidated messages | Schema validation, state machines, and business rules |
| Backend bypass | Origin server directly reachable outside gateway | Network segmentation and trusting only verified proxies |
| Information disclosure | Errors or broadcasts expose internal data | Safe error handling, minimal payloads, and recipient validation |
| Unsafe compression/configuration | Compression or timeouts enabled without impact assessment | Configure per threat model and run appropriate load tests |

A successful handshake never proves an endpoint is safe. Risks commonly reside in how applications authenticate, route messages, and maintain permissions over long sessions.

## 17. Scoped WebSocket endpoint verification

Testing requires explicit authorization, concrete endpoints, test accounts, and connection/message caps. The goal is verifying configs and controls safely.

A test plan should document:

- Host, path, environment, subprotocol, and owner.
- Client/scanner location and network zone.
- Permitted test accounts, tenants, and roles.
- Valid Origins and rejected Origins used in the test environment.
- Message types and channels approved for verification.
- Limits on connections, message rates, payload sizes, and schedule windows.
- Excluded actions such as issuing real commands, mutating production data, or generating high load.
- Stop conditions, contacts, and evidence protection.

Verification steps may include:

1. Reconcile endpoint against service catalog, router, gateway, and deployment configs.
2. Verify TLS, certificates, handshake, and subprotocols.
3. Test Origin policy with a test client in an approved environment.
4. Verify unauthenticated connections cannot subscribe or receive data.
5. Use test accounts and tenants to verify channel-join permissions.
6. Verify each message type enforces schema, permissions, and limits.
7. Test timeouts, heartbeats, reconnects, revocations, and closures.
8. Cross-check logs/audits to confirm events record safely without secret leaks.
9. After remediation, repeat targeted checks and update the inventory.

Never test against real users' rooms or out-of-scope data. Never issue real device-control or transactional messages to prove permissions. If unauthorized access appears, stop at minimal evidence and escalate to the owner per security procedures.

## 18. Lifecycle and endpoint change management

WebSocket endpoints evolve when adding message types, subprotocols, rooms, gateway routes, or real-time providers. Legacy endpoints may remain supported after frontends migrate; a message type may disappear from documentation while still accepted by the backend.

Changes to monitor:

- Adding/removing hosts, paths, subprotocols, or handshake modes.
- Changing Origin allowlists, auth mechanisms, cookie policies, or token lifetimes.
- Adding message types, channels, rooms, schema versions, or permissions.
- Changing rate limits, payload sizes, timeouts, heartbeats, or compression.
- Changing CDNs, WAFs, load balancers, reverse proxies, and backend mappings.
- Adding brokers, pub/sub systems, queues, or third-party real-time providers.
- Changing session revocation, membership refresh, or tenant mapping.
- Deprecated endpoints, old client versions, and expiring exceptions.

For code-managed endpoints, place schema, route, and policy changes in pull requests and update service catalogs and client docs simultaneously. For gateway or provider configs, maintain change records and owners. When retiring an endpoint or subprotocol, identify remaining clients, close migration paths, revoke related credentials, and retain history per policy.

## 19. WebSocket endpoint management metrics

Metrics should measure inventory coverage, control quality, and operational health.

| Metric | Meaning |
|---|---|
| Percentage of WebSocket endpoints with an owner | Measures management accountability |
| Percentage of endpoints with documented Origin policies | Measures clarity of browser-origin controls |
| Percentage of endpoints with reviewed auth and authorization | Measures caller and message control coverage |
| Number of channels without owners or policies | Uncovers unclear data scopes |
| Number of message types without schemas or limits | Uncovers unmanaged processing interfaces |
| Number of endpoints lacking WSS when transport protection is needed | Tracks transport security posture |
| Number of anomalous or limit-exceeding connections | Tracks resource abuse |
| Rate of session revocations closing connections on time | Measures privilege revocation effectiveness |
| Percentage of endpoints with recent lifecycle testing | Measures timeout/reconnect/re-auth verification |
| Time to remediate critical findings | Measures risk reduction effectiveness |

Define scope, denominators, sources, and cadences for each metric. Do not optimize by suppressing legitimate connections; the goal is delivering required functionality with appropriate limits and permissions.

## 20. Practical example: reviewing an order notification WebSocket

A commerce app uses `wss://realtime.example.test/ws/notifications` to push order updates to browsers. The service catalog lists the endpoint as public using session-cookie authentication. Upon review, the team discovers the server verifies the session during handshake yet lets clients send `subscribe` messages with client-supplied `tenantId` and `orderId` values. The server fails to check whether the user has permission to view that order.

The team maps the path and controls:

| Observation | Risk | Action |
|---|---|---|
| Cookies sent automatically in handshake | CSWSH risk if Origin is unchecked | Enforce exact Origin allowlist and session auth |
| Client-supplied `tenantId` | Could select another tenant scope | Derive tenant from verified identity context |
| Direct `orderId` subscription | Could access unauthorized order data | Verify per-order permissions before joining channel |
| Connections stay alive after session revocation | Users may retain stale privileges | Emit revoke events and close matching connections |
| Unbounded message rate | Can drive load or spam | Enforce rate limits, payload caps, and backpressure |

The team creates two test accounts in two separate tenants using synthetic order data and confirms the server permits subscribing only to orders in the matching tenant. After fixes, the team re-verifies Origin, channel permissions, session revocation, and audit logs. The inventory is updated with message types, channel policies, owner, and review date.

This example illustrates that one-time connection authentication never replaces per-message and per-resource authorization. A WebSocket endpoint must be managed as a long-lived application interface with its own state and data relationships.

## 21. Common mistakes

- **Inventorying only the `/ws` URL:** misses subprotocols, message types, channels, and actual permissions.
- **Treating a successful handshake as authorizing all actions:** overlooks per-message and per-resource authorization.
- **Skipping Origin checks when using cookie sessions:** creates CSWSH risk.
- **Treating Origin as authentication:** non-browser clients can spoof the header arbitrarily.
- **Trusting client-supplied user/tenant/channel values:** can cause cross-tenant or cross-room access.
- **Failing to manage long-lived sessions:** revoked privileges leave open connections running.
- **Rate-limiting only the handshake:** misses message floods and queue/buffer growth.
- **Omitting message size limits:** increases memory and CPU exhaustion risk.
- **Logging full payloads:** can expose tokens, personal data, or private messages.
- **Skipping proxy path checks:** backend endpoints may bypass edge controls.
- **Neglecting reconnect and close handling:** causes connection storms or orphaned resources.
- **Skipping permission checks before broadcasting:** pushes data to the wrong recipients or tenants.

## 22. WebSocket endpoint management checklist

- [ ] Host, path, scheme, port, environment, and owner are recorded.
- [ ] Handshake mode, subprotocols, and CDN/proxy/gateway paths are recorded.
- [ ] Caller sources and exposure (Internet, partner, internal, or admin) are defined.
- [ ] Authentication mechanism and credential protections are documented.
- [ ] Origin policy is explicitly defined and strictly checked where appropriate.
- [ ] Unauthenticated connections cannot receive data or execute business actions.
- [ ] Authorization is enforced at connection, channel/room, and per-message/action levels.
- [ ] User, tenant, and resource identities are derived from verified context.
- [ ] Message types have schemas, versions, size bounds, and business rules.
- [ ] Channels/rooms have owners, membership policies, and broadcast rules.
- [ ] Session expiry, re-authentication, revocation, and membership refreshes are handled.
- [ ] Connection, message rate, payload, queue, and reconnect limits are enforced.
- [ ] TLS/WSS, proxy timeouts, heartbeats, and graceful closures are properly configured.
- [ ] Logs/audits capture required metadata without storing secrets or sensitive payloads.
- [ ] Testing has explicit scope, test accounts, tenants, messages, and stop conditions.
- [ ] Changes to endpoints, subprotocols, message schemas, and channel policies are tracked.

A WebSocket endpoint is a stateful, long-lived entry point with bidirectional data exchange. Effective management requires inventorying handshakes, Origin, identities, channels, messages, permissions, resources, and dependencies within one unified model. When every connection and message is controlled by caller and context, organizations reduce cross-data access and resource abuse risks while keeping the real-time attack surface aligned with application needs.
