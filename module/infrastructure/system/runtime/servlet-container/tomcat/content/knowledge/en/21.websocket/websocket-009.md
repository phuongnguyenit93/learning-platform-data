# Load Balancing and Long-Lived Connection State

A WebSocket application on Apache Tomcat usually works fine on a single server: the browser opens a connection, Tomcat keeps a `jakarta.websocket.Session`, and messages flow bidirectionally. When deploying multiple Tomcat instances behind a reverse proxy or load balancer, the **long-lived connection** nature fundamentally changes load balancing, operations, and state management.

Unlike short HTTP requests, after a successful WebSocket handshake, the bidirectional data stream is pinned to **one network connection going to one specific backend**. A load balancer cannot move an already-open WebSocket connection to another node merely by changing routing algorithms. If a node stops, the connection drops; the client must open a new connection and restore application state. Open connections across multiple nodes also do not automatically share online user lists, chat rooms, subscriptions, or messages.

This lesson belongs to the **WebSocket** chapter of the module on architecting and operating Apache Tomcat in Java production systems. The goal is designing load balancing properly for HTTP Upgrade, distinguishing connection affinity from session stickiness, scaling state across nodes, controlling timeouts/heartbeats, executing safe rolling deployments, and building practical tests and monitoring metrics.

Examples reference **Apache Tomcat 11.0.29**, Jakarta WebSocket API, RFC 6455, and Nginx. All addresses, domains, timeouts, or capacities in this lesson are illustrative only; never treat them as default values for every environment.

## 1. How does WebSocket differ from regular HTTP requests?

### 1.1. From HTTP handshake to long-lived connection

WebSocket over HTTP/1.1 starts with a request intending to Upgrade:

```http
GET /chat/ws HTTP/1.1
Host: chat.example.test
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://chat.example.test
```

If valid and accepted, the server responds:

```http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

From that moment on, the same connection carries **WebSocket frames**, no longer a series of independent HTTP/1.1 request/response pairs as before. RFC 6455 describes text/binary messages, Ping/Pong/Close control frames, and the close handshake.

Examples use HTTP/1.1 Upgrade because it is the common configuration with reverse proxies. Mechanisms for WebSocket over other HTTP versions exist in some ecosystems, but never assume every gateway/Connector supports them automatically; test your real stack's path.

### 1.2. A connection is not a short request

| Aspect | Short HTTP request | Upgraded WebSocket |
|---|---|---|
| Unit typically routed | One request | Connection chosen at establishment |
| Lifespan | Usually short | Can last minutes or hours |
| Load balancing | Each request can pick a different node | Open connection stays on the receiving node |
| Data direction | Client request, server response | Bidirectional at any time |
| State in RAM | May be stateless | `Session`, subscriptions, buffers, and resources |
| Node failure | Current request fails; next request can retry | Connection lost; needs reconnect and resume |
| Deployment drain | Stop new requests, wait for active requests | Needs application-layer connection close/migration plan |
| Load metrics | RPS, latency, in-flight HTTP | Active connections, message rate, queue bytes, connection age |

**WebSocket connections do not automatically move nodes when load balancer weights change.** Only a new connection attempt can select a different backend.

### 1.3. What does WSS protect?

`wss://` is WebSocket over TLS; `ws://` has no TLS. TLS can terminate at the reverse proxy, directly on the Tomcat Connector, or be re-encrypted between hops.

```text
Browser --WSS:443--> Reverse proxy --WS/HTTP:8080--> Tomcat A
                                      |
                                      +--------------> Tomcat B
```

Public TLS does not guarantee the proxy → Tomcat hop is encrypted. If the backend path crosses untrusted networks, use HTTPS/TLS or mTLS per policy. Also manage forwarded headers and IP identification per proxy trust boundaries; they do not become trustworthy simply because the public request used WSS.

## 2. What happens when a load balancer has multiple Tomcat nodes?

### 2.1. Selecting one backend at the start

Suppose a cluster has three nodes:

```mermaid
flowchart LR
    U1[Client A] --> LB[HTTPS / WebSocket Load Balancer]
    U2[Client B] --> LB
    U3[Client C] --> LB
    LB --> T1[Tomcat A]
    LB --> T2[Tomcat B]
    LB --> T3[Tomcat C]
    T1 --> S1[A's WebSocket sessions]
    T2 --> S2[B's WebSocket sessions]
    T3 --> S3[C's WebSocket sessions]
```

When Client A is assigned by the LB to Tomcat A, frames of **that exact connection** continue going to Tomcat A. Client B may be placed on Tomcat B. Both can access `wss://chat.example.test/chat/ws`, yet they share no application memory simply by sharing a domain.

### 2.2. Load balancers do not inspect every WebSocket message to pick a new backend

After HTTP 101, a typical LB forwards data inside the connection's tunnel. Even if a system supports L7 WebSocket inspection, switching the target server mid-stream on an open connection is not an automatic capability provided by RFC 6455/Tomcat.

Therefore:

- Changing the LB algorithm from round-robin to least-connections does not move existing open sockets.
- Lowering a node's weight does not automatically migrate 5,000 connections already attached to that node.
- Failing health checks stop the node from receiving **new connections**, but do not save existing connections if the process/backend dies.
- Reconnect is a **new** connection and may be routed to a different node.

### 2.3. Defining “session” to avoid confusion

| Session/state type | Owner | Automatically moves to another node? |
|---|---|---|
| TCP connection | Client, LB, and chosen backend | No |
| TLS session | Hop's TLS endpoints | Not WebSocket application state |
| `jakarta.websocket.Session` | Node's WebSocket endpoint/container | Does not migrate/replicate live sockets |
| `HttpSession` | Servlet container/session manager or store | May replicate depending on config; **excludes sockets** |
| `JSESSIONID` cookie | Browser + HTTP session mapping | Helps routing, does not replace connection |
| User identity/JWT | Auth framework/identity provider | Can be re-verified on reconnect |
| Room membership, subscriptions | Application, maybe in RAM or store | Exists cross-node only if designed |
| Event history/offset | Database/broker/event log | Can support resume if durably stored |

**HTTP session replication is not WebSocket connection replication.** Tomcat Cluster may support certain forms of HttpSession replication, yet a TCP/WebSocket socket is never “copied” to another JVM to keep sending frames.

## 3. Connection affinity differs from sticky sessions

### 3.1. Connection affinity is a natural property of a stream

While a WebSocket connection stays active, it is always served by the initial backend. This holds even when the load balancer has no sticky session cookies enabled.

Therefore saying “WebSocket needs sticky sessions so every frame reaches the same node” is **inaccurate**: all frames of an open connection naturally travel over that same connection path.

### 3.2. Sticky sessions apply on the next connection attempt

Sticky sessions, session affinity, or LB persistence route **new connections/requests** from a client to a backend using:

- LB-issued cookies.
- Servlet session `JSESSIONID` cookie/route.
- Source IP hash.
- Verified headers or routing keys.
- Consistent hashing.

If Client A loses connectivity and reopens, sticky sessions can bring A back to Tomcat A while that node remains healthy. However, it **does not guarantee** reconnecting to A if node A fails, a Pod is replaced, cookies are lost, the session expires, or LB config changes.

### 3.3. When is stickiness needed, and when is it not?

| Architecture | Needs stickiness for business correctness? | Remarks |
|---|---|---|
| Only in-memory session on one Tomcat | May be needed for HTTP login and reconnect | Does not survive node failure |
| WebSocket using shared identity store and broker | Not strictly needed | Any new connection can land on any node |
| Users with subscriptions only in a JVM map | Stickiness can mask bugs | Easily loses subscriptions when nodes swap |
| Stateless handshake + durable event replay | Usually not needed | Easier to scale and roll out |
| Multi-node running by room ownership | Must route to owner or suitable backplane | Must handle owner migration |
| CDN/LB persistence by source IP | Insufficient guarantee of user affinity | NAT, VPN, mobile IPs change |

**Good cluster design:** allow reconnecting to any healthy node, re-authenticate, re-register subscriptions, and resume events from a durable source if business requires.

### 3.4. Side effects of long-lived stickiness

- One node may accumulate many “hyper-active” users while another node sits idle.
- With IP hashing, thousands of clients behind the same NAT can pile onto one node.
- After deploys, old nodes hold many connections for a long time even after new HTTP traffic moves away.
- Moving users causes anomalies if state lives only in RAM.

Do not treat stickiness as automatic connection-count balancing; measure active connection distribution and real reconnect behavior.

## 4. Proxies must support WebSocket Upgrade properly

### 4.1. `Upgrade` and `Connection` headers are hop-by-hop

RFC 6455 uses HTTP/1.1 Upgrade. Nginx notes that `Upgrade` and `Connection` are **hop-by-hop headers**, not forwarded automatically across a reverse proxy. You must configure them so backend Tomcat receives the protocol-switch request.

Common mistakes:

- Request reaches Tomcat as a normal HTTP GET.
- Backend returns `400` or `404`, no `101`.
- Browser reports `Error during WebSocket handshake`.
- Connection opens but is closed by the proxy's default timeout.

### 4.2. Basic complete Nginx example

```nginx
# Declare inside http{} context, never place map inside location{}.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream tomcat_websocket {
    least_conn;
    server 10.24.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.24.0.12:8080 max_fails=3 fail_timeout=10s;
}

server {
    listen 443 ssl;
    server_name chat.example.test;

    ssl_certificate     /etc/nginx/tls/chat-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/chat.key;

    location /chat/ws {
        proxy_pass http://tomcat_websocket;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host chat.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host chat.example.test;
        proxy_set_header X-Forwarded-Port 443;

        # If this is the first public ingress, do not trust client XFF.
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_read_timeout 90s;
        proxy_send_timeout 90s;
    }
}
```

This is a directional example; also configure unknown Host/default server rejection, HTTP→HTTPS, backend network restrictions, ACLs, logging, and topology testing. Newer Nginx versions may differ in default HTTP version for `proxy_pass`, yet setting `proxy_http_version 1.1` explicitly keeps HTTP/1.1 Upgrade clear.

### 4.3. When the proxy is not the first public ingress

If a CDN or L7 LB sits in front of Nginx, `$remote_addr` will be the CDN/LB IP rather than the browser's. Establish an explicit proxy trust contract:

1. CDN authenticates/identifies the client and overwrites metadata from external requests.
2. Nginx trusts client-origin headers only when the TCP peer belongs to verified CDN/LB IP ranges.
3. Nginx normalizes headers forwarded to Tomcat.
4. Tomcat uses RemoteIpValve or equivalent proxy config with the exact allowlist.

Never copy `$proxy_add_x_forwarded_for` at the outer ingress if clients can inject forged headers. Never allow Internet clients to connect directly to the origin backend.

### 4.4. Nginx's 60-second timeout and heartbeats

Per official Nginx docs, in a WebSocket tunnel, if upstream transmits no data for **60 seconds** by default, the proxy may close the connection. `proxy_read_timeout` applies to the **quiet interval between consecutive reads**, not the total socket lifetime limit.

For example:

```nginx
proxy_read_timeout 90s;
```

does not mean “every WebSocket connection can only live 90 seconds.” If the server regularly sends meaningful frames or appropriate Ping/Pong frames, a connection can persist much longer.

Do not raise timeouts to infinity to “fix” disconnect errors. Balance idle cleanup, resource protection, and reconnect needs.

### 4.5. Configure across the entire path

A WebSocket path may consist of:

```text
Browser
  -> CDN idle timeout
  -> Load balancer connection idle timeout
  -> Nginx proxy_read_timeout / proxy_send_timeout
  -> Tomcat WebSocket session idle timeout
  -> Application heartbeat / timeout
```

**The effective limit** can come from any hop. If an LB in front of Nginx cuts off after 45 seconds of silence, raising Nginx's `proxy_read_timeout` to 300 seconds will not fix the problem.

## 5. Timeouts, heartbeats, and dead connection detection

### 5.1. There is no single universal “WebSocket timeout” for all layers

| Layer | Timeout/condition | What happens? |
|---|---|---|
| Browser/network | Disconnect, sleep, network switch | Connection may vanish or be detected late |
| LB/CDN | Idle connection policy | Can close tunnel even while Tomcat runs |
| Nginx | `proxy_read_timeout`, `proxy_send_timeout` | Closes if unable to read/write within configured window |
| Tomcat WebSocket | `Session.setMaxIdleTimeout()` | Closes idle session per API |
| Tomcat read/write idle | `READ_IDLE_TIMEOUT_MS`, `WRITE_IDLE_TIMEOUT_MS` | Manages idleness per read/write direction |
| Application | Heartbeats, leases, subscription TTL | Decides if user remains active at business level |
| Deployment | Drain grace/deadline | Proactively ends connections to roll releases |

These layers may define “idle” differently: one observes **bytes on the socket**, another observes **WebSocket messages**, and another cares only about **business events**.

### 5.2. Tomcat WebSocket configuration

Tomcat 11 supports:

- `Session.setMaxIdleTimeout(long milliseconds)` from Jakarta WebSocket.
- `org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS`: timeout when no WebSocket message is received within a ms window.
- `org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS`: timeout when no WebSocket message is sent within a ms window.
- `org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT`: timeout for blocking sends; Tomcat documents a 20,000 ms default.
- `org.apache.tomcat.websocket.SESSION_CLOSE_TIMEOUT`: wait time for close reply, default 30,000 ms.

Tomcat-specific properties are placed in `Session.getUserProperties()` as `Long` values when documented as such. Never pass a string like `"60000"` for a property where Tomcat expects a `Long`.

### 5.3. Illustrative timeout selection example

If Nginx `proxy_read_timeout=90s`, one might design:

```text
Application sends periodic heartbeat or Ping: 25s
Tomcat read idle timeout:                      75s
Nginx proxy_read_timeout:                      90s
Application detects broken connection:         after 2-3 missed heartbeats
Client reconnect backoff:                      with jitter, sensible cap
```

These numbers **only illustrate relationships**, not optimal settings for every production workload. Verify whether heartbeats cross the proxy in both directions, whether Tomcat's idle timer counts control frames or application messages, and check CDN/LB policies before applying.

### 5.4. Ping/Pong in the WebSocket protocol

RFC 6455 defines Ping and Pong control frames. The server can send Ping to probe the peer, and the peer answers Pong per protocol. From Tomcat's Jakarta WebSocket API you can send:

```java
session.getBasicRemote().sendPing(ByteBuffer.allocate(0));
```

This is a single illustrative line; import `java.nio.ByteBuffer`, handle `IOException`, never invoke multiple concurrent sends violating the contract, and schedule heartbeats using a lifecycle-managed/cleaned-up scheduler.

Browsers using the standard JavaScript WebSocket API **do not expose a function to send protocol Ping frames directly**. If the client needs to initiate heartbeats, use an **application-level message** like `{"type":"ping"}` and have the server reply. Do not equate a JSON “ping” message with an RFC 6455 Ping control frame.

### 5.5. Heartbeats do not replace reconnect

Even when sending Pings regularly, situations still arise:

- Browser sleep slows or pauses timers.
- Mobile networks switch IPs.
- NAT state disappears.
- Node gets killed immediately without time for a Close frame.
- LB closes the tunnel before one side notices.

Thus clients must still support `onclose`/error handling, liveness detection timeouts, and backoff reconnects.

## 6. Which state stays on a node, and which state must be shared?

### 6.1. A WebSocket Session is a local object

Jakarta WebSocket `Session` represents a specific conversation. It holds:

- ID, open/closed status.
- Remote endpoint used to send messages.
- Connection user properties.
- Principal information and URL parameters if present.
- Buffers/metadata needed for WebSocket.

It is **not** an object you can serialize and resurrect on another Tomcat node to continue the old TCP connection.

### 6.2. Classifying state by lifecycle

| State type | Appropriate storage | When node dies |
|---|---|---|
| `Session` object and socket | RAM of the node owning the connection | Lost; must reconnect |
| Temporary per-connection outbound queue | RAM, strictly bounded | May be lost; app decides replay |
| Local connection list per user | Node RAM | Recreated when client reconnects |
| User identity/permissions | IdP/DB/auth service | Re-authenticated and permissions checked |
| Restorable subscriptions/room memberships | Shared DB/cache or re-sent on reconnect | Can be restored |
| “Online” presence | TTL/lease store or per-node aggregation | Lease expires automatically if node dies |
| Chat message/notification history | Durable DB/event log | Can be retrieved again |
| Offset/last acknowledged event | Client + durable checkpoint per design | Used to resume |
| Node routing directory | Store with TTL or control plane | Dead node removed |
| Metrics/traces | Observability pipeline | Never used as business data source |

Do not shove everything into Redis just because there are multiple nodes. Only items requiring cross-node sharing or recovery across failures need a multi-node storage model.

### 6.3. `Session.getOpenSessions()` is not a global list

Jakarta WebSocket provides `Session.getOpenSessions()`, returning a copy of open sessions for the same endpoint within the runtime scope managed by the implementation. In an independent Tomcat cluster, it does **not** represent all sockets across other JVMs.

Architecturally flawed example:

```java
for (Session candidate : session.getOpenSessions()) {
    candidate.getAsyncRemote().sendText("global announcement");
}
```

This code sends to connections known to the current node, yet **does not guarantee** users connected to Tomcat B receive messages emitted from Tomcat A.

## 7. Multi-node broadcasting and subscriptions

### 7.1. The chat room problem

Suppose room `support-42` has:

- User A connected to Tomcat 1.
- User B connected to Tomcat 2.
- User C connected to Tomcat 3.

If A sends `"hello"`, Tomcat 1 must find a way for B and C to receive the event too. Sending directly to node 1's local `Session` map is insufficient.

### 7.2. Pub/sub backplane

A common architecture:

```mermaid
flowchart TB
    A[User A] --> T1[Tomcat 1]
    B[User B] --> T2[Tomcat 2]
    C[User C] --> T3[Tomcat 3]
    T1 --> Broker[(Message broker / Pub-sub)]
    Broker --> T1
    Broker --> T2
    Broker --> T3
    T1 --> L1[Local WebSocket sessions]
    T2 --> L2[Local WebSocket sessions]
    T3 --> L3[Local WebSocket sessions]
    DB[(Durable event store)] -.-> T1
    DB -.-> T2
    DB -.-> T3
```

Flow:

1. Tomcat 1 receives A's message, authenticates, and checks A's permission to send to the room.
2. Application persists the event per durability requirements (if zero-loss is needed).
3. Publisher sends the event to the matching broker/topic.
4. Nodes holding room subscribers receive the event.
5. Each node sends only to its matching **local WebSocket sessions**.
6. Clients acknowledge processing or save checkpoints per application protocol.

### 7.3. Not every broker guarantees replay

| Distribution approach | Strengths | Additional design needed |
|---|---|---|
| Standard Redis Pub/Sub | Simple, low latency | No replay guarantee when subscribers are offline |
| Durable stream/message log | Has offsets/replay | Consumer groups, ordering, retention, duplicates |
| Worker load-sharing queue | Fits single-execution jobs | Does not mean broadcast to every node |
| Direct node-to-node RPC | Direct routing control | Service discovery, retries, node failures |
| Shared database polling | Easy to integrate in small systems | Latency, DB load, watermarks, and races |

**Never use a single competing-consumer queue to deliver events to every node**, because a message may reach only one consumer. Distinguish *broadcast fan-out* from *work distribution*.

### 7.4. Node-local registry model

Each Tomcat node can maintain:

```text
Node 1:
  room:support-42 -> [Session A, Session D]
  room:alerts     -> [Session E]

Node 2:
  room:support-42 -> [Session B]
  room:alerts     -> [Session F]
```

The broker delivers events to nodes; receiving nodes then fan out to sessions present on that node. The local registry can be a concurrent map, requiring cleanup in `@OnClose`, `@OnError`, timeouts, and shutdown.

If using a shared subscription registry, entries need node ID/lease or liveness mechanisms because a dead node can leave behind stale “user online” records.

### 7.5. Presence and “online” are not absolute states

A user may open multiple tabs/devices, each holding a distinct WebSocket. Presence should derive from the set of active connections/leases, not flip a single boolean when one tab triggers `@OnClose`.

Example:

```text
user-42:
  connection-1 -> Tomcat 1, laptop tab
  connection-2 -> Tomcat 2, phone
```

When the laptop tab closes, the user still has connection-2. With distributed stores, use TTL/heartbeats/leases so presence expires automatically after node crashes without relying strictly on `@OnClose`.

## 8. Sample Jakarta WebSocket endpoint for a single node

### 8.1. Example illustrating local connection lifecycle

Below is an illustrative endpoint using the Jakarta WebSocket API on Tomcat 11:

```java
package com.example.chat;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.io.IOException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

@ServerEndpoint("/ws")
public class ChatEndpoint {
    // LOCAL to this WAR/classloader/JVM, NOT a cluster-wide registry.
    private static final ConcurrentMap<String, Session> LOCAL =
            new ConcurrentHashMap<>();

    @OnOpen
    public void onOpen(Session session) throws IOException {
        if (session.getUserPrincipal() == null) {
            session.close(new CloseReason(
                    CloseReason.CloseCodes.VIOLATED_POLICY,
                    "authentication-required"));
            return;
        }

        // Example policy only; tune with proxy and heartbeat timeouts.
        session.setMaxIdleTimeout(120_000L);
        session.getUserProperties().put(
                "org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS",
                90_000L);

        LOCAL.put(session.getId(), session);
        // In a real app: authorize room subscription separately.
    }

    @OnMessage
    public void onText(String message, Session session) {
        // Demo only: do not trust the client payload.
        // Authenticate/authorize, validate size/schema and publish via
        // a shared broker if this is meant for other Tomcat nodes.
        if (session.isOpen()) {
            session.getAsyncRemote().sendText("ack");
        }
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        LOCAL.remove(session.getId(), session);
        // Release local subscriptions and leases as appropriate.
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Send sensitive details to protected logs, not to clients.
        if (session != null) {
            LOCAL.remove(session.getId(), session);
        }
    }
}
```

Production notes:

- The endpoint must be protected right at the HTTP handshake via security constraints/framework/Configurator; closing in `@OnOpen` is only defense-in-depth, not a replacement for blocking unauthenticated upgrades.
- `@OnMessage` needs data validation, rate limits, per-room/action authorization, message size control, and slow-consumer management.
- `LOCAL` is only a registry within **one WAR's classloader on one JVM**; not a shared session store.
- Never retain static maps indefinitely across redeploys; clean up all sessions and resources on shutdown.
- `getAsyncRemote().sendText()` needs callback/failure observation and bounded pending writes in real apps; never send messages without limits.
- Authenticated Principal may be missing if the app authenticates outside container integration; provide the matching handshake authentication mechanism.

### 8.2. `@OnClose` is not always invoked when expected

A node can receive `SIGKILL`, lose power, suffer a network partition, or have its container killed before a close handshake. Other nodes cannot trust that a local callback will always execute to clear global presence.

If using a shared presence store, use **TTL/leases** and reconciliation instead of depending solely on `@OnClose`.

### 8.3. `@OnMessage` is not where long work belongs

A WebSocket endpoint can receive a rapid stream of events. Running heavy processing or slow downstream calls directly in callbacks increases latency, ties up threads, or builds queues.

Best practices:

- Run authz and schema validation quickly.
- Offload heavy processing to bounded executors/services/brokers.
- Use controlled asynchronous sends.
- Apply backpressure when clients cannot keep up.
- Cap outstanding tasks per user/room/node.
- Avoid holding transactions/database connections for the lifetime of a socket.

## 9. Recovering state after reconnect

### 9.1. Reconnecting alone is not enough

Suppose Client A receives events 101, 102, 103 and then the node dies. The client opens a new WebSocket on node B. If B simply replies “connected” and continues with event 110, A **missed** events 104–109.

If the application must not miss notifications, provide a resume/replay mechanism.

### 9.2. Event identifiers and checkpoints

An event can carry:

```json
{
  "eventId": "room42-00000104",
  "roomId": "support-42",
  "type": "message.created",
  "schemaVersion": 2,
  "payload": {
    "messageId": "m-104",
    "text": "Xin chào"
  }
}
```

The client saves `lastProcessedEventId` **after** processing the event. Upon reconnecting:

```json
{
  "type": "resume",
  "roomId": "support-42",
  "afterEventId": "room42-00000104"
}
```

The new server:

1. Re-authenticates the client.
2. Checks current room subscription permissions.
3. Reads the event log starting from the checkpoint.
4. Replays events still within retention.
5. Merges seamlessly with live events without creating a gap between replay and live stream.

### 9.3. Ordering, duplicates, and exactly-once

Distributed event delivery can experience:

- Events re-sent after reconnect.
- Two copies emitted for the same event.
- Broker out-of-order delivery across partitions.
- Client receives ACK while server has not committed or vice versa.
- Message processed yet client lost its checkpoint.

Do not promise **end-to-end exactly-once** solely by using WebSocket or a broker. A practical approach is:

- Unique event IDs for deduplication.
- Sequence/offset per room or stream needing ordering.
- Operation idempotency keys for write commands.
- Durable commit prior to business confirmation.
- Replay within defined retention.
- Gap detection and fallback to reloading snapshots when replay is unavailable.

### 9.4. Snapshot + incremental events

If a client disconnects for days and its checkpoint falls outside retention, do not keep every event forever just for reconnects. You can:

1. Fetch the current snapshot via an authorized HTTP API.
2. Receive the current watermark/sequence.
3. Subscribe over WebSocket with that offset/watermark.
4. Catch up on events emitted between snapshot and subscription.

The snapshot/subscribe setup order must be designed **without creating a race gap**; many systems use backend-issued cursors/snapshot versions to guarantee consistency.

## 10. Client reconnect with backoff and jitter

### 10.1. Never reconnect in lockstep

If a deployment disconnects 30,000 sockets simultaneously, 30,000 clients retrying immediately creates a **reconnect storm**, spiking:

- TCP/TLS handshakes and CPU.
- HTTP 101 requests on Nginx/Tomcat.
- Identity/JWT verification and session lookups.
- Broker subscriptions and replay reads.
- Database queries or cache misses.

RFC 6455 recommends backoff when recovering from abnormal closures; clients should use **exponential backoff + jitter** and a sensible retry cap.

### 10.2. Illustrative browser client

```javascript
const URL = "wss://chat.example.test/chat/ws";
let socket = null;
let attempt = 0;
let stopped = false;
let lastEventId = null; // Persist safely if business continuity needs it.

function scheduleReconnect() {
    if (stopped) return;
    const capMs = 30000;
    const baseMs = 500;
    const exp = Math.min(capMs, baseMs * (2 ** Math.min(attempt, 8)));
    const delayMs = Math.random() * exp; // Full jitter.
    attempt += 1;
    setTimeout(connect, delayMs);
}

function connect() {
    if (stopped) return;
    socket = new WebSocket(URL);

    socket.onopen = () => {
        attempt = 0;
        if (lastEventId) {
            socket.send(JSON.stringify({
                type: "resume",
                roomId: "support-42",
                afterEventId: lastEventId
            }));
        } else {
            socket.send(JSON.stringify({
                type: "subscribe",
                roomId: "support-42"
            }));
        }
    };

    socket.onmessage = (event) => {
        const message = JSON.parse(event.data);
        // Validate event schema, deduplicate before applying to UI.
        if (message.eventId) {
            // In real code, persist only AFTER successful application.
            lastEventId = message.eventId;
        }
    };

    socket.onclose = (event) => {
        if (stopped) return;
        // Example: application-defined policy code; use real protocol rules.
        if (event.code === 1008) {
            // Authentication or policy failure: refresh auth/user action.
            return;
        }
        scheduleReconnect();
    };

    socket.onerror = () => {
        // Browsers normally do not reveal detailed transport errors.
        // Do not force multiple parallel reconnect attempts here.
    };
}

connect();
```

This is **illustrative** rather than a production reconnect library. Add timer cancellation/single-connection guards, re-authentication on token expiry, heartbeats, pausing when offline or backgrounded, proper persistent checkpoints, retry caps, and handling server-requested backoff. Never put sensitive access tokens in query strings to avoid exposure in logs/history.

### 10.3. Browsers do not guarantee steady timers in background

Background tabs, mobile browsers, and sleeping devices can delay `setTimeout`. Clients must not assume reconnect or heartbeat timing is exact. When a tab returns to the foreground, verify liveness and resync state if needed.

### 10.4. Retries must not create duplicate writes

If a client sends a `createOrder` command, loses connectivity before seeing ACK, and resends after reconnecting, the server may have already processed the first command. Use operation IDs/idempotency keys and proper transaction constraints before retrying write operations.

## 11. Rolling deployment and connection draining

### 11.1. The challenge of very long-lived connections

When deploying a new release, you may see:

```text
Tomcat A (release 001) -- 8,000 open sockets
Tomcat B (release 002) -- 500 new sockets
```

Even though the LB stops sending new connections to A, old sockets can remain on A for a long time. Keeping old releases around indefinitely makes resources, maintenance, and security patching hard to control.

### 11.2. Controlled draining workflow

```mermaid
flowchart TD
    A[Select Tomcat node to update] --> B[Transition state to draining]
    B --> C[LB stops sending new WebSocket handshakes]
    C --> D[App stops accepting new subscriptions]
    D --> E[Notify prepare-to-reconnect if protocol supports]
    E --> F[Close remaining connections with appropriate code]
    F --> G[Clients reconnect with backoff + resume]
    G --> H[Monitor open connections and errors]
    H --> I{Reached threshold or deadline?}
    I -->|No| H
    I -->|Yes| J[Stop Tomcat and deploy new version]
    J --> K[Health/readiness/handshake tests]
    K --> L[Return node to LB]
```

Key principle: **stop new connections first, resolve existing connections second**, then stop the process. You cannot drain a socket merely by removing the endpoint from the LB and expecting open sockets to migrate elsewhere on their own.

### 11.3. Proactively closing with a WebSocket Close frame

RFC 6455 defines `1001 (Going Away)` for when a server departs or an endpoint shuts down. Example:

```java
try {
    session.close(new CloseReason(
            CloseReason.CloseCodes.GOING_AWAY,
            "server-maintenance"));
} catch (IOException e) {
    // Log internally; connection may already be lost.
}
```

A Close frame gives the client an intentional signal if the network is still up. There is no guarantee every client receives it because crashes, network partitions, and timeouts can still occur.

Some systems use additional registered WebSocket codes, though client library compatibility must be checked. Never use `1006` in a Close frame: RFC 6455 reserves this code to **represent abnormal closure**, never transmitted on the wire.

### 11.4. Finite deadlines

If the server waits for every socket to close on its own, deployments may never finish. Set a drain deadline per SLO and policy:

- Stop new upgrades.
- Allow connections mid-critical-transaction to finish within a cap.
- Send reconnect-hint events where appropriate.
- Close remaining sockets with `1001`.
- After the deadline, stop the process per procedure and observe reconnects.

Never call close while a business transaction is uncommitted and assume data is safe. Event delivery and operation commits require explicit contracts.

### 11.5. Kubernetes: readiness, preStop, and grace

For Tomcat workloads in Kubernetes:

- Setting readiness false causes Service/Ingress to stop sending new traffic per system mechanics.
- EndpointSlice may reflect terminating status and `ready=false` during termination.
- `preStop` executes before the TERM signal is sent to the container per kubelet sequencing.
- `terminationGracePeriodSeconds` governs **the entire preStop + shutdown sequence**, defaulting to 30 seconds in Kubernetes if unspecified.
- When grace expires, the container may be killed; any remaining open sockets are lost.

Skeleton Pod spec example:

```yaml
spec:
  terminationGracePeriodSeconds: 120
  containers:
    - name: tomcat
      image: registry.example.test/chat/tomcat:release-id
      ports:
        - containerPort: 8080
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
        periodSeconds: 5
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: 8080
```

This is only a **model**, not a ready-to-use configuration. The `/internal/drain` endpoint must exist, be internally authenticated/restricted, and **initiate** draining while the process is alive; ensure the preStop hook/response does not trigger Kubernetes TERM before traffic has stopped arriving. Timeouts and drain schedules must be tested with your actual ingress/service.

### 11.6. Tomcat parallel deployment does not migrate live sockets

Tomcat offers parallel deployment via versioned WARs like `chat##001.war` and `chat##002.war`, letting multiple versions coexist and routing requests by HTTP session where applicable.

However, WebSocket sockets created in Context `001` remain attached to that Context/JVM, **never automatically migrating to become Sessions of `002`**. When undeploying the old version, close or let old connections terminate per policy. Never infer from HTTP session stickiness that WebSockets will migrate to the new version.

## 12. Resource limits: capacity is not just RPS

### 12.1. Idle connections still consume resources

An open WebSocket connection can consume:

- File descriptor/socket handle.
- Memory for connection state, WebSocket Session, buffers, and TLS state.
- Application pools/objects for subscriptions and user metadata.
- Queued outbound messages.
- Counters, timers, heartbeat/timeout checks.
- Resources on proxies, LBs, and the OS.

NIO lets Tomcat handle many connections without dedicating a blocking Java thread to **each idle socket**, yet message processing and I/O still require CPU/thread pools. Do not use `maxThreads` as the maximum number of WebSocket connections a node can serve.

### 12.2. Connector and OS limits

When sizing capacity, check:

| Limit | Impact |
|---|---|
| Tomcat Connector `maxConnections` and upgraded connection handling per version | Concurrent connection count |
| `maxThreads` and executors | Capacity for handshakes, callbacks, and HTTP requests |
| OS open-file limit / socket handles | Ability to open connections |
| Proxy/LB connection cap | Upstream ceiling in front of Tomcat |
| Heap and direct memory | Sessions, queues, buffers, and network I/O |
| TLS handshake CPU | Reconnect storms |
| Broker throughput | Cross-node event fan-out |
| Per-user/per-room limits | Protecting the application from abuse |
| Network egress bandwidth | High-volume messaging/broadcasting |

Do not assume every Connection limit in Connector configs covers WebSocket identically to HTTP keep-alive across all Tomcat versions. Measure via load tests on your exact Tomcat/JDK/Connector and consult version-specific docs.

### 12.3. Load capacity must be measured by concurrent connections

A workload benchmark should simulate:

1. Target open connection count.
2. Connection establishment rate per second.
3. Client message send/receive rates.
4. Message sizes and distributions.
5. Broadcast fan-out ratio.
6. Reconnect rate after node failures.
7. Slow consumer ratio and network throttling.
8. Lifespan/heartbeat bounds.

A node handling 10,000 idle sockets **does not necessarily** handle 10,000 sockets simultaneously sending large JSON or receiving continuous broadcasts.

### 12.4. Protecting against slow consumers

Suppose a client reads slowly while a room emits 1,000 events/second. If the server enqueues indefinitely for that client, memory grows until OOM.

Strategies:

- Cap outstanding messages/bytes per Session.
- Monitor send latency and queue depth.
- Coalesce/snapshot certain state updates where appropriate.
- Drop non-critical ephemeral events per a documented policy.
- Close overly slow clients and let them reconnect/resume.
- Separate durable events from “typing indicators” that do not need replay.
- Use `AsyncRemote` with send callbacks and bounded concurrency.

Never silently drop financial or critical business messages without a retry/replay contract.

### 12.5. Message size and buffer limits

Tomcat WebSocket How-To notes that when an application has no partial handler and must buffer entire text/binary messages, the default buffer for each is **8,192 bytes**; servlet context init parameters exist:

```text
org.apache.tomcat.websocket.textBufferSize
org.apache.tomcat.websocket.binaryBufferSize
```

Tune per actual needs, though raising buffers too high for every session increases memory pressure. For large payloads, consider streaming/partial handlers, app-level size caps, and offloading large file uploads to HTTP/object storage rather than pushing huge files uncontrolled over WS.

## 13. Security during handshakes and long-lived connections

### 13.1. Authentication right at Upgrade

A WebSocket handshake is an HTTP request, so enforce authn/authz properly before or when the endpoint is created:

- HttpSession cookies if design is session-based.
- Tokens via framework/gateway-supported and protected mechanisms.
- mTLS/client identities if system requires.
- Origin validation for browser connections.
- Room/topic access validation upon receiving subscription messages.

When user permissions are revoked after the handshake, the connection can still remain open. Define policies to re-check permissions, close invalidated connections, or bound connection lifetimes; never treat one-time authentication as perpetual authorization for every action.

### 13.2. Checking Origin to mitigate Cross-Site WebSocket Hijacking

Browsers send `Origin` when opening WebSocket from a web page. If the server relies on cookies and accepts every origin, an external website can abuse the logged-in user's browser to open a socket if cookie/auth policies permit.

Requirements:

- Allowlist permitted origins.
- Protect credential cookies with Secure, HttpOnly, SameSite per design.
- Enforce server-side authentication and authorization.
- Never rely on ordinary HTTP CORS as the sole defense for WebSocket.
- Never treat Origin as strong authentication: non-browser clients can spoof Origin.

With Jakarta WebSocket, use `ServerEndpointConfig.Configurator.checkOrigin(String originHeaderValue)` or an equivalent handshake guard.

### 13.3. Avoid putting sensitive tokens in URLs whenever possible

Example not to use by default:

```text
wss://chat.example.test/ws?access_token=eyJ...
```

Query strings can appear in access logs, metrics, reverse proxies, tracing, or tickets. The browser WebSocket constructor does not let you freely attach `Authorization` headers like `fetch`, so design authentication intentionally: secure cookies, short-lived one-time tickets from an HTTPS endpoint, or a framework supporting an appropriate protocol.

Never cram bearer tokens into `Sec-WebSocket-Protocol` without an explicit protocol design and leak controls.

### 13.4. Per-message authorization

An already logged-in client can still send:

```json
{"type":"subscribe","roomId":"finance-secret"}
```

The server must verify the user has access to `finance-secret`, not rely on the WebSocket handshake having succeeded. Likewise, when roles/tenants are revoked, decide whether existing subscriptions are closed or new messages rejected.

### 13.5. Rate limiting and input controls

Essential limits:

- Handshakes per IP/user.
- Concurrent connections per user/device.
- Message rate per connection/tenant.
- Payload size and JSON nesting depth.
- Subscription counts and fan-out per room.
- Send queue bytes and broker publish rate.
- Parse/authz errors structured to avoid leaking internals.

Never log raw tokens, JSESSIONID, or private messages during load tests.

## 14. Observing multi-node WebSocket systems

### 14.1. Core metrics

| Metric | Meaning |
|---|---|
| `websocket_connections_active` | Open sockets by node/release |
| `websocket_connections_opened_total` | Successful handshakes |
| `websocket_connections_closed_total{code}` | Close events by code |
| `websocket_connection_age_seconds` | Connection age; helps spot old nodes failing to drain |
| `websocket_handshake_failures_total` | 400/401/403/429/5xx on Upgrade |
| `websocket_messages_in_total/out_total` | Message throughput |
| `websocket_send_queue_bytes` | Backpressure |
| `websocket_send_failures_total` | Asynchronous send errors |
| `websocket_reconnections_total` | Network/deployment churn |
| `websocket_resume_gap_total` | Failed replays due to stale cursors |
| `broker_lag_seconds` | Cross-node delivery latency |
| `draining_connections_remaining` | Drain progress |

These are **application-defined suggested metric names**, not built-in metrics automatically emitted by Tomcat. For each metric, use bounded-cardinality labels such as node, release, endpoint, and close-code. Never put raw user IDs/session IDs/IPs into labels for every connection.

### 14.2. Counting active connections does not equal active users

One user can have three tabs, five devices, or connections to multiple endpoints. Therefore:

```text
Active sockets != Online unique users != Authenticated sessions
```

If a dashboard shows 15,000 WebSocket connections, you cannot conclude there are 15,000 users. Maintain a separate distinct-user metric if permitted to collect, using privacy-compliant aggregation.

### 14.3. HTTP access logs do not see all messages

HTTP access logs normally observe handshakes and connection metadata; they do not log every WebSocket frame as a new HTTP request line. To see message rates, send errors, or subscriptions, emit telemetry from endpoints/brokers.

Access logs can show status `101` and connection duration depending on log configuration; never infer WebSocket message counts from them.

### 14.4. Correlation/connection IDs

Attach:

```text
requestId           HTTP handshake ID (non-sensitive)
connectionId        Random application-generated ID
nodeId              Tomcat instance owning the socket
releaseId           Running artifact/version
userRef             Pseudonymized identifier if policy allows
roomCount           Subscription count
lastEventId         Business cursor (contains no secrets)
closeCode           Close code or error category
```

Never use raw WebSocket session IDs or auth tokens as public tracing IDs, and never use private event payloads as metric labels.

## 15. Health checks and readiness should not rely on WebSocket

### 15.1. Liveness and readiness differ

- **Liveness:** process is healthy enough to keep running; failure may restart the container.
- **Readiness:** whether the node should accept **new connections/handshakes**.
- **Connection draining:** node rejects new handshakes while continuing to process/close existing sockets per plan.

Readiness for WebSocket should reflect broker status, capacity, and draining state according to real dependencies. Do not check only HTTP 200 on Tomcat's ROOT page.

### 15.2. Health checks via dedicated HTTP endpoints

Example:

```text
GET /health/live     -> 200 when Tomcat/app is alive
GET /health/ready    -> 200 when ready for new handshakes
GET /health/ready    -> 503 when draining
```

Do not have the LB open a real WebSocket connection on every probe, as it wastes resources and skews socket metrics. Some LBs offer WebSocket-aware health checks; if used, account for their cost and test-connection cleanup.

### 15.3. Avoid hard-coupling health to every dependency

If a broker has a brief blip while the app can buffer boundedly or enter a deliberate degraded mode, readiness policies should follow actual SLOs. Do not design health checks that yank every node out of the LB pool together when a shared dependency hiccups, unless complete refusal is truly intended.

## 16. Load-balancing testing in staging

### 16.1. Setting up the topology

Use two Tomcat instances:

```text
Tomcat A: 10.24.0.11:8080
Tomcat B: 10.24.0.12:8080
Nginx:   chat.example.test:443
```

Have each node return `nodeId` and `releaseId` in a welcome message **only in staging or under a protected diagnostic endpoint**. Ensure connection counters from both nodes are collected separately.

### 16.2. Testing HTTP Upgrade

`curl` can be used strictly to inspect the HTTP/1.1 handshake, never as a substitute for a real WebSocket client:

```bash
curl --http1.1 --max-time 5 --include \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://chat.example.test" \
  "https://chat.example.test/chat/ws"
```

Expected on an allowed endpoint with proper credentials: `101 Switching Protocols` and the `Sec-WebSocket-Accept` header. Once upgraded, `curl` in this command may exit on timeout after a few seconds; that by itself is not proof of handshake failure.

A full WebSocket-protocol client (browser or approved CLI tool) must be used to test frames, heartbeats, and close handshakes.

### 16.3. Testing new connection distribution

Open many new connections from multiple clients and inspect node IDs. Expect reasonable distribution per algorithm, while **not assuming strict round-robin for everything** when using `least_conn`, sticky cookies, or differing node capacities.

Once a connection lands on node A, send multiple messages over it; it must stay on node A.

### 16.4. Testing node loss and reconnect

1. Open a connection to Tomcat A.
2. Record the last processed event.
3. In staging, bring A down or drain it in a controlled manner.
4. Observe the client receiving `onclose`/timeout.
5. Verify reconnect lands on node B.
6. Re-authenticate/re-subscribe.
7. Verify missed events are replayed or UI resynchronizes.
8. Verify no duplicate writes occurred from retries.

If the client reconnects yet loses room memberships or messages, the design does not yet meet high-availability requirements.

### 16.5. Testing heartbeats and idle timeouts

- Send no data for less than the timeout.
- Wait past the lowest timeout to observe proxy closure.
- Enable periodic heartbeats and verify the connection stays alive.
- Simulate browser sleep/network interruptions.
- Record close codes, reasons, and detection times.
- Verify reconnects do not spawn multiple parallel sockets.

Never bulk-modify production timeouts just to pass a staging test.

### 16.6. Testing rolling updates and draining

- Turn off node A readiness.
- Ensure no new handshakes hit A.
- Existing sockets continue running up to the drain deadline.
- Server sends intentional notice/Close frames at deadline.
- Clients reconnect with jitter to B or new nodes.
- Verify replay/dedup and no prolonged 5xx spikes.
- Deploy new release, verify health, and return A to service.

## 17. An illustrative production scenario

### 17.1. Context

Customer support service:

- 3 Tomcat instances running the same `chat.war`.
- Nginx distributes WebSocket connections.
- JWT/session identity verified at handshake.
- Durable room membership data with per-node local subscriptions.
- Events persisted per room with sequences.
- Broker distributes events to nodes holding subscribers.

### 17.2. Path of a message

```mermaid
sequenceDiagram
    participant A as Browser A
    participant LB as Nginx LB
    participant T1 as Tomcat 1
    participant Store as Event store
    participant Bus as Broker
    participant T2 as Tomcat 2
    participant B as Browser B

    A->>LB: WSS handshake
    LB->>T1: HTTP/1.1 Upgrade
    T1-->>A: 101 Switching Protocols
    A->>T1: Message to room-42
    T1->>T1: Validate identity and room permission
    T1->>Store: Persist eventId 105
    Store-->>T1: Committed
    T1->>Bus: Publish event 105
    Bus->>T1: Event 105
    Bus->>T2: Event 105
    T2->>B: Send event 105 on local socket
    B-->>T2: Application ack or checkpoint
```

This is an example flow. Real systems need transactional consistency between the event store and broker (e.g., outbox), duplicate handling, and controlled fan-out; exactly-once is not achieved automatically merely from the order shown in the diagram.

### 17.3. When Tomcat 1 is lost

1. Socket A drops; Nginx cannot move that socket to Tomcat 2.
2. Browser A reconnects with backoff.
3. Nginx may pick Tomcat 3.
4. Tomcat 3 re-authenticates and re-subscribes to room-42.
5. A sends checkpoint `eventId=104`.
6. Server replays event 105 from the durable store.
7. A deduplicates if it had partially processed event 105 earlier.

Tomcat 1 does not need to stay alive to serve durably stored events.

### 17.4. When deploying a new release

Put Tomcat 1 into draining, stop accepting new upgrades, and close connections with an appropriate reason. Clients reconnect to other nodes and resume by event ID. Once drained or at deadline, stop/redeploy A and return it to the LB.

The new version must keep event/message schemas compatible with the old version during rolling updates; never introduce breaking payload format changes while multiple releases coexist.

## 18. Diagnosing common errors

| Symptom | Possible cause | Resolution direction |
|---|---|---|
| Browser reports handshake failed | Proxy failed to forward `Upgrade`/`Connection` | Check HTTP/1.1 and 101 response |
| HTTP GET returns 200 instead of 101 | Request missed WS endpoint or upgrade headers stripped | Check mapping, proxy config |
| Browser disconnects every 60 seconds | Default Nginx `proxy_read_timeout` or other idle hop | Identify hop; align heartbeats and timeouts |
| Only one node sees users in room | `Session` registry kept in node RAM | Add pub/sub backplane or shared routing |
| Stickiness enabled yet node death loses state | Stickiness only picks nodes for new connections | Reconnect and durable replay |
| HTTP login OK yet WS returns 401/403 | Handshake credentials/cookies/Origin/authorization | Inspect auth config and proxy headers |
| WS connects yet room subscribe rejected | Missing room-level permissions | Check object-level authz |
| During deploy, all sockets drop instantly | Process stopped before drain | Readiness, drain deadline, close codes |
| Simultaneous reconnects spike CPU | Missing backoff/jitter | Exponential backoff and rate limits |
| Duplicate messages after reconnect | Non-idempotent retry/replay | Event IDs, dedup, and checkpoints |
| Messages lost between two nodes | Used competing queue or non-durable pub/sub | Pick broadcast topology and event retention |
| Presence shows user online forever | Dead node never ran `@OnClose` | TTL leases and reconciliation |
| Memory rises with slow-reading clients | Unbounded async send queues | Backpressure and per-client quotas |
| One node overloaded, another idle | Long-lived connections + sticky hashing | Measure active sockets, tune LB and draining |
| Tomcat has few threads yet many sockets | NIO handles idle connections | Capacity-test sockets, memory, FDs, CPU |
| Client receives `1006` | Abnormal socket close without Close frame | Investigate network/process; never send 1006 on wire |
| App sees proxy IP instead of client | RemoteIpValve/trust chain misconfigured | Check ingress sanitization and RemoteIpValve |
| Broker healthy yet WS sends nothing | Node-local fan-out/queue/send errors | Check subscriptions and async callbacks |
| Client loses session on browser sleep | Idle timeout/NAT/mobile policy | Heartbeats and resume after reconnect |

## 19. Production checklist

### Proxy and network

- [ ] LB/proxy supports HTTP/1.1 Upgrade properly on the WebSocket path.
- [ ] `Upgrade` and `Connection` are forwarded per hop-by-hop configuration.
- [ ] TLS/WSS and trust boundaries of each hop are defined.
- [ ] Backend Connector is not unintentionally exposed to the Internet.
- [ ] Proxy read/send timeouts satisfy heartbeats and application requirements.
- [ ] Do not confuse HTTP request affinity with WebSocket connection lifetime.
- [ ] Plans exist for when CDN/ingress switches nodes or applies idle policies.

### Tomcat application

- [ ] Endpoints enforce proper authn/authz at handshake and per subscription/action.
- [ ] Validate Origin, cookies, and tokens per threat model.
- [ ] WebSocket `Session` managed as local state, never assumed replicated.
- [ ] `@OnOpen`, `@OnClose`, `@OnError` clean up registries cleanly.
- [ ] Enforce message size, concurrent connection, and rate limits.
- [ ] Backpressure implemented for slow clients.
- [ ] Heartbeat/idle timeouts match across all hops.
- [ ] Never hold JDBC transactions or threads long merely because a socket is open.
- [ ] Never use raw messages/PII/tokens as metric labels.

### State and resilience

- [ ] Rooms/subscriptions have a recovery strategy after node failures.
- [ ] Cross-node broadcasting uses an appropriate pub/sub or backplane.
- [ ] Durable events and replay are defined if business requires.
- [ ] Clients maintain checkpoints/event IDs, dedup, and retry policies.
- [ ] Business commands have idempotency to avoid duplicate execution.
- [ ] Presence uses TTL/leases for abrupt node deaths.
- [ ] Reconnect uses backoff, jitter, and sensible caps.
- [ ] Expired JWTs/sessions are re-handled on new connections.

### Deployment and monitoring

- [ ] Readiness blocks new handshakes while draining.
- [ ] Draining does not rely on the LB magically migrating open sockets.
- [ ] Server closes sockets with valid close codes and finite deadlines.
- [ ] Clients handle `1001` and abnormal closes properly.
- [ ] Pod preStop and grace allow enough time for shutdown on Kubernetes.
- [ ] Per-node metrics exist: active connections, connection age, reconnects, send queues.
- [ ] Alerts exist for handshake errors, idle disconnects, and broker lag.
- [ ] Load-tested connection counts, message throughput, and reconnect storms.
- [ ] Tested rolling upgrades, node kills, and replay in staging.

## 20. Key takeaways

- WebSocket is a **long-lived connection**: after HTTP 101, frames stay on the chosen backend.
- LBs do **not** automatically move open sockets to another node; node failures require reconnection.
- Sticky sessions can influence **new connections**, not why individual frames stay on the same backend.
- `jakarta.websocket.Session` and local session registries live inside one JVM; they do not replicate cross-node automatically.
- Tomcat HTTP session replication does **not** transfer TCP sockets or full live WebSocket state.
- Broadcasting to users on multiple nodes requires pub/sub/backplanes or proper message-routing architectures.
- For zero message loss, you need durable event stores, sequences/checkpoints, replay, and deduplication.
- Nginx must forward hop-by-hop Upgrade headers properly, and idle timeouts must align with heartbeats.
- `Session.setMaxIdleTimeout` alongside Tomcat read/write idle properties must be configured deliberately; never raise to infinity.
- Browser WebSocket APIs do not send protocol Ping frames directly; application-level heartbeats are the alternative.
- Connection draining: block new handshakes → notify/close cleanly → reconnect/resume → stop node.
- Close code `1001` signals server going away; `1006` must never be sent in a Close frame.
- Capacity planning requires connection counts, FDs, memory, message rates, broker lag, and slow consumers, not just RPS.
- Authentication/authorization must be checked at handshake **and** per action; Origin is not auth.
- Validate effectiveness via fault injection, load tests, and per-node/release observability, not merely checking HTTP 200.

## Official references

Content cross-checked against **Apache Tomcat 11.0.29 (09/11/2026)**, Jakarta WebSocket API, RFC 6455, Nginx, and Kubernetes documentation, accessed **28/11/2026**. When operating Tomcat 9/10, other Jakarta/Java EE branches, or specific vendor LBs, verify the corresponding APIs, configuration properties, and timeouts.

- [Apache Tomcat 11 — WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Tomcat Clustering/Session Replication](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — Load Balancer How-To](https://tomcat.apache.org/tomcat-11.0-doc/balancer-howto.html)
- [Apache Tomcat 11 — Proxy Support](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Jakarta WebSocket — Session API](https://jakarta.ee/specifications/websocket/2.2/apidocs/client/jakarta/websocket/Session.html)
- [Jakarta WebSocket — OnOpen/OnClose specification](https://jakarta.ee/specifications/websocket/2.2/jakarta-websocket-spec-2.2.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [NGINX — WebSocket Proxying](https://nginx.org/en/docs/http/websocket.html)
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)
- [OWASP — WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
