# Isolating WebSocket or SSE Disconnections on Long-Lived Connections

A dashboard using WebSockets for live metrics drops roughly after one minute of idle time. Another screen using Server-Sent Events (SSE) keeps showing HTTP `200`, yet receives no updates for minutes; upon refreshing the page, a flood of updates arrives all at once. Both symptoms look like “the network cannot hold long-lived connections,” yet **they do not necessarily share the same cause**: WebSockets may be closing due to a proxy idle timeout, while SSE may remain connected with responses buffered or the application failing to emit events.

This lesson belongs to the **HTTP and gRPC** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to pinpoint **where, at which layer, and under what condition a long-lived connection drops or stalls**, using DevTools, CLI tools, packet captures, telemetry, and client–proxy–server logs. Practice emphasizes observing DNS, IP, routing, TCP, TLS, and HTTP while avoiding guesswork timeout bumps or disabling safeguards.

> **Convention:** `stream.example.test` is an illustrative service name; `10.20.30.40` and `10.0.0.53` are simulated internal addresses. Log lines, timestamps, statuses, and metrics in this lesson are not real network test outputs. Probe only authorized endpoints and avoid exposing cookies, bearer tokens, secret query parameters, or sensitive event payloads.

## 1. Distinguishing WebSocket, SSE, and Ordinary HTTP Connections

| Feature | WebSocket | Server-Sent Events (SSE) |
| --- | --- | --- |
| **Communication model** | Bidirectional over a single connection | **Server → client** event stream; client sends initial HTTP request |
| **Common setup** | HTTP/1.1 `Upgrade: websocket` returning `101 Switching Protocols`; or HTTP/2/HTTP/3 mechanisms where supported | HTTP GET returning `200 OK` and `Content-Type: text/event-stream` |
| **In-session data** | WebSocket frames: text, binary, Ping, Pong, Close | UTF-8 text formatted with `data:`, `event:`, `id:`, `retry:`, and blank line ending each event |
| **Keepalive** | WebSocket-layer Ping/Pong or app-layer heartbeats | May send `: heartbeat` comments or events when business data is quiet |
| **Close detection** | Close frame/codes, `close` event, TCP FIN/RST, timeouts | `EventSource.onerror`, connection state, HTTP status, stream read errors |
| **Reconnection** | App or library must implement reconnect policy | Browser `EventSource` typically auto-reconnects unless stopped per spec or explicit `close()` |
| **Data recovery** | App-designed: offsets, sequence numbers, resume tokens | May use `id:` and `Last-Event-ID` to resume, **if server supports it** |
| **When quiet** | May be healthy and waiting for messages | May be healthy and waiting for events |

**Never use absence of messages as proof a connection closed.** For WebSockets, verify whether a Close frame, network error, or closed socket state occurred. For SSE, distinguish the server generating no events, proxies buffering chunks, the client failing to dispatch events, and silent reconnects unnoticed by the UI.

WebSocket over HTTP/1.1 uses `101 Switching Protocols`. However, WebSocket over **HTTP/2** can use **extended CONNECT** per RFC 8441 (when both sides support it), and HTTP/3 has an equivalent mechanism per RFC 9220. **Do not expect `101` or HTTP/1.1 `Connection: Upgrade` headers on HTTP/2 or HTTP/3 sessions.** Record the actual negotiated protocol and never apply another HTTP version’s rules mechanically.

### Two Illustrative Exchanges

WebSocket over HTTP/1.1:

~~~text
GET /ws HTTP/1.1
Host: stream.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: <client base64 nonce>
Sec-WebSocket-Version: 13

HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: <server value computed from key>

... subsequent WebSocket frames ...
~~~

SSE:

~~~text
GET /events HTTP/1.1
Host: stream.example.test
Accept: text/event-stream

HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache

: heartbeat

id: evt-105
event: metric
data: {"active_users":42}

id: evt-106
data: ready

~~~

In SSE, a **blank line** terminates an event block so the browser can dispatch the event. A comment line starting with `:` does not fire a JavaScript event yet still places **bytes on the wire** if flushed to the client. `Cache-Control: no-cache` helps per implementation, though it does not automatically disable buffering on every reverse proxy.

## 2. Mapping the Full Path of a Long-Lived Connection

A connection can traverse multiple hops with different timeout limits:

~~~mermaid
flowchart LR
    B["Browser / mobile client"] --> W["Wi-Fi / VPN / NAT"]
    W --> L["Load balancer / CDN / WAF"]
    L --> P["Ingress / reverse proxy / service mesh"]
    P --> A["App / WebSocket-SSE handler"]
    A --> Q["Message broker / DB / event source"]
~~~

From this diagram, separate **one logical application connection** from **independent TCP/TLS connections** on each hop. A load balancer or proxy can terminate the client connection and open a separate upstream connection. For example:

- Browser receives TCP FIN from the edge after 60 seconds of silence, while edge↔backend remains open.
- Backend closes upstream during a deploy; edge translates that into a browser-facing close.
- Server emits heartbeats, yet a proxy **buffers** them so the edge sees zero bytes during its idle window.
- Edge–browser stays alive, yet the broker emits no new events; UI assumes “disconnected” because its app watchdog is too short.

**Collect timestamps and close reasons from both sides of each proxy**, not solely origin logs. With HTTP/2 multiplexing, multiple SSE streams share one TCP connection; one stream closing does not mean the whole connection closed.

### Evidence Table to Record at the Start of Investigation

| Field | Illustrative example | Why needed? |
| --- | --- | --- |
| Protocol | `wss://.../ws` or `https://.../events` | WebSocket frames and SSE events obey different rules |
| Actual endpoint | `stream.example.test:443` → `10.20.30.40:443` | DNS/CDN/VPN may route to different nodes |
| Client path | Office, VPN, mobile data, guest Wi-Fi | NAT, firewalls, proxies, and roaming vary |
| HTTP version | `h1`, `h2`, `h3` | WebSocket setup and SSE stream handling differ |
| Timestamps | Open, last message, last heartbeat, close, reconnect | Distinguishes idle timeout from max connection age |
| Closure signal | Close frame/code, HTTP response end, TCP FIN/RST, timeout | Identifies who closed and at which layer |
| Proxy/upstream | Request ID, connection/stream ID, backend node | Correlates logs across hops |

Never equate **the browser’s remote IP** with the backend IP in server logs. NAT, CDNs, and LBs alter addresses at each boundary; with multi-region or multi-node routing, some sessions fail while others stay healthy.

## 3. WebSocket: Reading Handshakes, Close Frames, and Close Codes

In WebSocket over HTTP/1.1, `101` confirms the server **agreed to upgrade protocols**. If the browser receives `400`, `401`, `403`, `404`, `426`, or `502` instead of `101`, investigate handshake, auth, route/proxy, and upstream before calling it a **long-lived connection** bug.

Once the handshake succeeds, WebSocket exchanges data frames and control frames. Either peer can send a **Close frame**, and the other typically replies with a Close frame before shutting down TCP cleanly. If TCP drops without a completed close handshake, the browser often reports **1006**.

| WebSocket close code | Common meaning | Diagnostic notes |
| ---: | --- | --- |
| **1000** | Normal Closure | May be intentional client/server close, business condition, or lifecycle |
| **1001** | Going Away | Tab/page closing, server shutdown, endpoint leaving |
| **1002** | Protocol Error | Invalid WebSocket frame/protocol violation |
| **1003** | Unsupported Data | Receiver rejects received data type |
| **1005** | No Status Received (reserved) | **Never sent on the wire**; denotes no status code in Close frame |
| **1006** | Abnormal Closure (reserved) | **Never sent on the wire**; API reports when connection drops without valid close handshake |
| **1007** | Invalid Frame Payload Data | Payload fails format/UTF-8 requirements |
| **1008** | Policy Violation | App/server policy, e.g., authorization |
| **1009** | Message Too Big | Message exceeds allowed size limit |
| **1011** | Internal Error | Server hit an unexpected condition |
| **1012** | Service Restart | Used in some implementations to signal service restart |
| **1013** | Try Again Later | Suggests temporary overload; retry per policy |
| **1015** | TLS Handshake Failure (reserved) | **Never sent on the wire**; synthesized client status |

**Never write “server sent close code 1006” or “firewall sent Close 1006.”** It is a reserved code **never transmitted in a WebSocket Close frame**. `close.code === 1006` merely states the browser did not witness a clean WebSocket close handshake; the cause may be RST, network change, proxy timeout, device sleep, server crash, or blocked return path.

Code `1000` is also **insufficient** to prove everything is healthy. An app can close sessions intentionally due to an application-layer idle timeout using 1000; read the reason string, server logs, and policies. Conversely, `1011` can be sent cleanly by the server when a handler throws while TCP remains healthy.

### WebSocket Ping/Pong Is Not TCP Keepalive

WebSocket has dedicated **Ping** and **Pong control frames**. A peer receiving Ping must reply with Pong per protocol while open. Many servers/libraries use periodic Ping/Pong to detect dead peers and refresh idle timers on middleboxes **provided frames actually traverse them**.

In standard browser WebSocket APIs, JavaScript **has no method to send protocol Ping frames directly**. For browser-initiated heartbeats, apps often send **application messages** like JSON `{"type":"ping"}` and expect an application pong; this is **distinct from WebSocket protocol Ping/Pong**.

| Mechanism | Layer | What it helps with | What it does not guarantee |
| --- | --- | --- | --- |
| WebSocket Ping/Pong | WebSocket frame | Detects live peer, generates path traffic | Every proxy inspects or logs it automatically |
| Application heartbeat | Custom WebSocket message | Tests event loop/handler if designed well | Equivalent to protocol Ping/Pong |
| TCP keepalive | TCP/kernel | Detects unresponsive TCP peer on OS schedule | Beats shorter proxy idle timeouts or proves app health |
| HTTP/2 PING | HTTP/2 connection | Measures HTTP/2 connection health | Replaces per-stream WebSocket/SSE heartbeats |
| SSE comment/event | HTTP response body | Pushes bytes on SSE stream, can reset idle read timers | Beats absolute max age or proxy buffering |

**Never crank ping frequencies aggressively by guesswork.** Gateways may throttle excessive keepalives, and apps may face vendor limits. Before picking an interval, determine per-hop idle timeouts, flush behavior, and system cost.

## 4. SSE: HTTP 200 and an Open Stream Do Not Guarantee Stability

With browser `EventSource`, a valid SSE response is typically HTTP `200` with `Content-Type: text/event-stream`. The response **stays open** to push events over time. Unlike WebSocket, SSE relies on an event-stream text format over HTTP rather than WebSocket frames.

### 4.1. How Are Events Terminated?

~~~text
id: 501
event: order-update
data: {"order":"123","state":"processing"}

: heartbeat

id: 502
event: order-update
data: {"order":"123","state":"paid"}

~~~

A blank line ends an event block. One event can span multiple `data:` lines joined per event-stream rules. If the server writes bytes into an application buffer **without flushing**, the browser won’t see events promptly. If a proxy buffers entire chunks or compresses without flushing, the client receives **clumps of events all at once** even though the server emitted them steadily.

**HTTP 200 in access logs is written either at response start or completion depending on logger**, which does not mean all events reached the client. Correlate actual bytes transferred, flush timestamps, event timestamps, and client receive times.

### 4.2. Comment Heartbeats and `Last-Event-ID`

The server can periodically emit a comment:

~~~text
: keepalive 2026-12-08T10:00:00+07:00

~~~

This is **valid SSE data**; the browser does not fire a `message` event for comments, yet bytes help proxies see activity on the stream if flushed across every hop. Comments do not replace testing **business event delivery**.

When SSE events include `id:`, browser `EventSource` remembers the last event ID and sends `Last-Event-ID` on reconnect. If the server supports replay from that ID, the client can catch up after drops.

~~~text
Client GET /events
Server sends:
  id: evt-105
  data: paid

Connection drops, client reconnects:
  Last-Event-ID: evt-105

Server can resume from id: evt-106 ... if replay/data exists.
~~~

`Last-Event-ID` **does not automatically guarantee zero lost or duplicate events**. The server must maintain proper cursors/retention, and the client must handle idempotency and expired cursors. If events omit `id` or the backend lacks replay, reconnects drop intermediate updates.

### 4.3. EventSource Reconnection Does Not Always Continue

Browser `EventSource` usually auto-reconnects after disconnects and applies delays from `retry:` fields (in **milliseconds**) when valid. However:

- If the app calls `eventSource.close()`, it **intentionally closes** and will not reconnect that instance.
- Per EventSource spec, HTTP **204 No Content** instructs the client to **stop reconnecting**.
- Wrong Content-Type, invalid CORS, auth errors, or client policies can **fail** the stream instead of reconnecting indefinitely.
- Browsers, proxies, service workers, and mobile networks vary; inspect **Network logs and `readyState`** rather than guessing from a single `onerror`.

Native `EventSource` normally opens connections via **GET** and does not allow arbitrary custom HTTP headers (such as Bearer tokens) like `fetch`. Use valid auth designs (cookies, CORS/`withCredentials`, or managed streaming clients)—never stick tokens in URLs just for easy testing.

## 5. Timeout Groups and Faults That Sever Long-Lived Sessions

| Cause | Triggering condition | Distinguishing clues |
| --- | --- | --- |
| **Proxy idle/read timeout** | No bytes from upstream for a threshold window | Time from **last byte** to disconnect is nearly constant; proxy logs timeout |
| **LB/NAT idle timeout** | Flow carries no traffic long enough to preserve state | Old connections drop after quiet gaps; reset/timeout depends on path |
| **Max connection age limit** | Enforced cap regardless of heartbeats | Time **from open** to close is nearly constant, independent of last message |
| **Proxy/ingress drain or deploy** | Endpoint replaced, connections closed/shifted | Coincides with rollout, service restart, GOAWAY/Close, clustered by node/time |
| **Heartbeat/liveness policy failure** | Missed Ping/Pong or heartbeats blocked | Missed-ping logs, event-loop blocks, RTT, or app timeouts |
| **SSE buffering / missing flush** | Data written yet proxy holds chunks | HTTP stays open, events arrive in bursts; upstream bytes precede client bytes |
| **App stops emitting/reading** | Broker quiet, stuck queue, GC pause, stalled reader | Socket stays `ESTABLISHED`, abnormal app metrics/queues |
| **HTTP/2 stream reset/flow control** | Individual stream cancelled, reset, or starved of window | `RST_STREAM`, `GOAWAY`, missing `WINDOW_UPDATE`, stream logs |
| **Auth/session expiry** | Token/session expired, policy changed | Server closes by policy, 401/403 on reconnect, close code/reason |
| **Wi-Fi/VPN/roaming/NAT rebinding** | Client changes network, return path invalid | Network events at exact timestamp; 1006/TCP RST/timeout depending on case |
| **Path MTU or packet loss** | Large packets or lossy path stalls traffic | Retransmissions, RTT/loss, varies by payload size/path, two-sided captures |

**Idle timeouts** and **absolute connection lifetimes** must be separated with data. If every session drops **60 seconds after the last frame**, suspect idle timeout; if every session drops **one hour after opening despite steady heartbeats**, suspect max lifetime or lifecycle draining. Numbers here are **illustrative**, not defaults for every proxy/CDN.

### Which Hop’s Timeout Is Triggering at the Proxy?

A reverse proxy maintains separate timers: timeout between **upstream reads**, timeout on **client writes**, upstream connect timeout, connection-wide idle timeout, and overall request/stream max duration. Seeing the word “timeout” on a dashboard is insufficient. Read the exact log field, active config, and traffic direction.

In NGINX, for example, `proxy_read_timeout` bounds intervals between successive reads from the proxied server where applicable—**not simply total lifetime of every request**. `proxy_buffering` can dictate whether SSE events flush immediately or accumulate. CDNs, ALBs, Envoy, HAProxy, and service meshes each have distinct knobs—never copy one product’s assumptions onto another.

### TCP FIN, RST, and Silent Drops

- **TCP FIN:** one side signals no more bytes in that direction as part of connection teardown. FIN can follow a WebSocket Close frame or the end of an SSE response, yet FIN **does not explain application-level cause**.
- **TCP RST:** connection forcibly reset. Could come from endpoint, proxy, or middlebox; check **direction**, TCP 5-tuple, source address, and logs. Never assume RST always means firewall.
- **No FIN/RST at client:** could be blackholed path, expired NAT state, client network drop, or incomplete capture; app timeouts still appear.
- **HTTP/2 `RST_STREAM`:** resets **one stream**, not TCP RST. `GOAWAY` stops new streams on an HTTP/2 connection and may represent graceful draining.

Standard TLS packet captures **hide WebSocket Close frames and encrypted SSE payloads**. Use DevTools, app instrumentation, TLS termination points, or authorized decryption. Never dump production session keys solely to inspect frames.

## 6. Classification Workflow: Closed, Silent, or Silently Reconnected?

A report of “connection dropped” can actually mean three different phenomena:

1. **Transport/protocol truly ended:** WebSocket received Close frame or TCP closed; SSE stream ended, reset, or `EventSource` entered reconnect state.
2. **Connection still open yet data stops arriving:** server emits nothing, proxy buffers, flow control stalls, backpressure hits, or client stops dispatching.
3. **App reconnected yet lost continuity:** browser opened a fresh socket so UI looks alive, while events during the gap vanished or arrived duplicated.

To classify, capture at least four timestamps:

~~~text
T0: 10:00:00.000  Connection opens, handshake succeeds
T1: 10:00:45.100  Last byte/event/frame received at client
T2: 10:01:45.200  Client observes close/error
T3: 10:01:46.000  Client reconnects / new stream opens
~~~

Here, **T2−T1 ≈ 60 seconds** suggests an **inactivity threshold**, yet does not prove which device closed. If server measurements show a heartbeat sent at T2−30s that never reached the client, suspect **buffering or transit path**. If no heartbeat was sent because a handler hung, investigate the app. If T2 always occurs a fixed interval after T0 regardless of T1 activity, suspect **maximum lifetime / connection draining**.

### Comparing Four Key Intervals

| Measurement | Conceptual formula | Question |
| --- | --- | --- |
| **Connection age** | `close_time - open_time` | Is there an absolute lifetime cap? |
| **Client-side silence** | `close_time - last_client_received_byte` | Was the client cut after a no-data threshold? |
| **Upstream-leg silence** | `proxy_close_time - last_upstream_read` | Did the proxy read bytes from backend within timeout? |
| **Recovery time** | `new_open_time - close_time` | Are reconnect/backoff clean, and were events lost? |

With timestamps from only one side, never assume the server’s last-byte timestamp equals the client’s. Clocks must be synchronized; when uncertain, rely on **per-component durations** and trace IDs before subtracting timestamps across hosts.

## 7. Browser DevTools and Application Telemetry

### 7.1. Tracking WebSocket via the Network Tab

In supported browser DevTools:

1. Open **Network**, filter by **WS** or locate the live WebSocket request.
2. Record **Request URL**, handshake status (e.g., `101` for HTTP/1.1), response headers, remote address, and protocol if shown.
3. Open **Messages/Frames** to watch timestamps of data/Ping/Pong/Close frames (visibility depends on browser/version).
4. On failure, record **Close code, reason, `wasClean`** from the app and inspect requests triggered during reconnect.
5. Cross-check `Console` with Network events; a JS exception or component unmount may explicitly call `close()`.

Example temporary instrumentation on a controlled test page:

~~~javascript
// Use only on authorized endpoints; never log sensitive message payloads.
const startedAt = Date.now();
const ws = new WebSocket("wss://stream.example.test/ws");
let lastMessageAt = null;

ws.addEventListener("open", () => {
  console.info("ws_open", { at: new Date().toISOString() });
});
ws.addEventListener("message", (event) => {
  lastMessageAt = Date.now();
  console.info("ws_message_received", {
    at: new Date().toISOString(),
    length: typeof event.data === "string" ? event.data.length : null
  });
});
ws.addEventListener("error", () => {
  console.warn("ws_error", { at: new Date().toISOString() });
});
ws.addEventListener("close", (event) => {
  console.warn("ws_close", {
    code: event.code,
    reason: event.reason,
    wasClean: event.wasClean,
    lifetimeMs: Date.now() - startedAt,
    silenceMs: lastMessageAt === null ? null : Date.now() - lastMessageAt
  });
});
~~~

This snippet is **sample instrumentation**; it omits reconnection logic and does not reflect all apps. Browser JavaScript cannot inspect low-level control frames the way a server WebSocket library can. The `error` event omits detailed network diagnostics due to API/security restrictions. **Never infer root cause from `onerror` alone**; correlate DevTools with endpoint logs.

For real applications with reconnect logic, also instrument **attempt number, backoff, connection generation ID, and time to first message post-reconnect**. Avoid opening endless test WebSockets just to observe, as probes themselves consume connections and quotas.

### 7.2. Tracking SSE/`EventSource`

In the Network tab, locate `/events` and check status, content-type, **Pending** status, timings, and live streamed chunks if DevTools exposes them. “Pending” on an active SSE stream **can be completely normal**, not a hung request.

~~~javascript
// Test within an authorized page; never log live event payloads.
const source = new EventSource("/events");
let opens = 0;
let lastReceivedId = "";

source.addEventListener("open", () => {
  opens++;
  console.info("sse_open", {
    attemptsSeen: opens,
    at: new Date().toISOString(),
    readyState: source.readyState
  });
});
source.addEventListener("message", (event) => {
  lastReceivedId = event.lastEventId || lastReceivedId;
  console.info("sse_message", {
    at: new Date().toISOString(),
    id: lastReceivedId,
    readyState: source.readyState
  });
});
source.addEventListener("error", () => {
  console.warn("sse_error", {
    at: new Date().toISOString(),
    readyState: source.readyState
  });
});

// When the component truly unmounts, the app should call:
// source.close();
~~~

`readyState` values represent `0 = CONNECTING`, `1 = OPEN`, `2 = CLOSED`. An `error` event can fire when the browser is about to reconnect rather than permanently closing SSE. For **named events** like `event: metric`, the app must attach `addEventListener("metric", ...)`; `onmessage` alone misses named events.

**Note:** comment heartbeats starting with `:` **do not trigger `message` events**. To verify whether SSE heartbeats reach the browser, inspect the Network response stream/timing or raw HTTP tools instead of relying solely on `onmessage` timestamps.

### 7.3. Separating Client Lifecycle from Network Faults

Browsers and mobile apps close sockets on tab navigation, component unmount, logout, backgrounding, device sleep, Wi-Fi handoff, or VPN reconnects. Check:

- Did page lifecycle or component teardown invoke `ws.close()` / `source.close()`?
- Do errors cluster on a specific device type, browser, or foreground/background state?
- Did DNS/IP, proxy, or network interface change when a phone switched networks?
- Did the client reopen the socket before or after session expiry, and what cookies/credentials did reconnect send?

A `close.code=1006` right as a host switches networks strongly points to a **transport break**, though logs/captures are needed to pinpoint router, NAT, or local device.

## 8. Probing SSE with curl Without Mistaking Test Limits for App Timeouts

Against an authorized SSE endpoint:

~~~bash
# --no-buffer/-N reduces curl output buffering in the terminal.
# --max-time 30 intentionally stops after at most 30s: not a server error.
curl --no-buffer --include \
  --header 'Accept: text/event-stream' \
  --connect-timeout 5 --max-time 30 \
  https://stream.example.test/events
~~~

Record **when each chunk prints** alongside status and headers. Setting `--max-time 30` on a long-lived SSE stream causes `curl` to exit with a timeout error after 30 seconds **by test design**, even when the server is healthy. Never cite that exit code as proof the LB dropped the connection.

Compare HTTP versions if supported by your curl build:

~~~bash
# SSE over HTTP/1.1:
curl --http1.1 --no-buffer --include --max-time 30 \
  -H 'Accept: text/event-stream' \
  https://stream.example.test/events

# SSE over HTTP/2, only when curl/TLS stack supports it:
curl --http2 --no-buffer --include --max-time 30 \
  -H 'Accept: text/event-stream' \
  https://stream.example.test/events
~~~

This comparison reveals proxy, buffering, or stream-policy differences between HTTP/1.1 and HTTP/2. It **does not prove** the browser uses the exact same IP, cookies, CORS, transport, or auth. When auth is required, use owner-approved mechanisms and protect credentials; never embed bearer tokens or session IDs in shared commands.

### Pinning IP While Keeping Hostname/SNI

When suspecting a specific ingress node:

~~~bash
# Only after substituting a real authorized node IP.
curl --no-buffer --include \
  --resolve stream.example.test:443:10.20.30.40 \
  --max-time 30 -H 'Accept: text/event-stream' \
  https://stream.example.test/events
~~~

`--resolve` preserves the URL hostname, typically keeping SNI and certificate validation intact while pinning the target IP. Putting the raw IP in the URL can cause TLS SAN mismatches or select a wrong virtual host. If an HTTP proxy is active, the proxy may choose DNS/endpoints independently, so inspect actual connection info in tool logs.

### Using Timestamps to Separate Steady Emission from Batched Delivery

If events carry server timestamps:

~~~text
Server emit:  10:00:05  id=101
Server emit:  10:00:10  id=102
Server emit:  10:00:15  id=103

Client sees:  10:00:16  id=101
Client sees:  10:00:16  id=102
Client sees:  10:00:16  id=103
~~~

This suggests **possible buffering or delayed flushing**, though it does not yet identify which proxy held the bytes. You need timestamps at **server write/flush**, proxy upstream ingress, proxy client-facing egress, and client receive. Clocks must be synced; otherwise compare relative inter-event intervals and single-device logs.

## 9. Controlled WebSocket Testing Using the Proper Protocol

`curl -I` or ordinary HTTPS GET **does not fully test WebSocket**, because they skip WebSocket handshakes and frame exchanges. Use an actual WebSocket tool if available:

~~~bash
# If wscat is installed and endpoint testing is authorized:
wscat -c wss://stream.example.test/ws

# Or with websocat:
websocat -v wss://stream.example.test/ws
~~~

Flags vary by tool/version; do not install unapproved tools if policy forbids. Match the real app’s authentication, Origin/Subprotocol, and network environment; a CLI tool connecting while browsers fail may reflect differences in **cookies, CORS/Origin checks, extensions/subprotocols, or proxies**.

During the probe, record:

- Handshake status (`101` for HTTP/1.1), start time, and responding node.
- Send/receive times of **application messages/heartbeats**; does the server emit WebSocket Ping/Pong?
- Close frame/code/reason if present; on abrupt drop, record that no valid Close frame appeared rather than claiming `1006` was sent on the wire.
- How long the socket lived, reconnect duration, and whether missed events recovered afterward.

If authenticated, never put credentials in URLs or stdout. An unauthenticated probe succeeding **does not prove** authenticated production sockets will stay open. To test longevity, run past the **suspected timeout threshold** rather than disconnecting right after handshake.

## 10. Observing TCP, TLS, Routes, and Sockets on Linux/Windows

On Linux client/server inside **the proper network namespace**:

~~~bash
# DNS and expected route to selected IP:
getent ahosts stream.example.test
ip route get 10.20.30.40

# Inspect live TCP sockets and owning processes if privileged:
ss -tnpi

# Inspect socket queues, retransmissions, and state summary:
ss -tnmi

# Inspect interface drops/errors:
ip -s link show

# Bounded TCP capture to endpoint to spot FIN/RST and retransmissions:
sudo tcpdump -ni eth0 -c 150 \
  'host 10.20.30.40 and tcp port 443'
~~~

Replace illustrative `eth0` and `10.20.30.40` with real host details. `ss` captures an instant snapshot; processes/sockets may reside in another container/pod. **Seeing no socket in the host namespace** does not prove no connection exists if traffic terminates in a proxy, sidecar, or container. For QUIC/HTTP/3, TCP captures on 443 miss UDP/443 traffic; capture the actual transport.

Reference Wireshark display filters:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.lost_segment
http2.type == 3
http2.type == 7
~~~

The two `http2.type` filters apply only when HTTP/2 is decrypted or running over `h2c`. They represent `RST_STREAM` and `GOAWAY`, **not WebSocket Close frames**. Wireshark can decode WebSocket frames only when viewing post-TLS plaintext under proper WebSocket framing; passive TLS pcaps show TCP/TLS records only.

On Windows:

~~~powershell
# Check DNS, TCP reachability to endpoint, and remote address:
Resolve-DnsName -Name stream.example.test -Type A
Test-NetConnection -ComputerName stream.example.test -Port 443 -InformationLevel Detailed

# List established TCP sockets on this host:
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess

# Map to process if permitted:
Get-Process -Id 1234
~~~

`1234` is an illustrative PID. `Test-NetConnection -Port 443` **checks TCP only**, not WebSocket handshakes, SSE payloads, TLS SANs, idle timeouts, or HTTP/2 streams. On browsers, DevTools and client telemetry are needed for message/Close details.

### Note on TCP Keepalive and Timeouts

Checking kernel TCP keepalive, WebSocket Ping/Pong, SSE comment heartbeats, and proxy idle timeouts are **distinct steps**. If kernel keepalives fire less often than NAT/proxy idle thresholds, they won’t keep sessions alive. If a proxy timer watches **HTTP-layer upstream reads**, TCP keepalive on another leg won’t reset that timer either. Never tune `tcp_keepalive_time`, `proxy_read_timeout`, or heartbeat intervals without proper logs/measurements; changes impact load and stability.

## 11. Logging at the Right Points to Find the First Close

Diagnostic flow:

~~~mermaid
flowchart TD
    A["Browser/client logs open, last event, close/error, reconnect"] --> B["Edge/CDN: client-facing close time and reason"]
    B --> C["Proxy/ingress: upstream request/stream state"]
    C --> D["App: handler start, last flush/Ping, close, cancellation"]
    D --> E["Broker/DB: event produced and queue/backpressure"]
    E --> F["Correlate: which side stopped sending or closed first?"]
~~~

| Log source | Fields to include | Question to answer |
| --- | --- | --- |
| Client WebSocket | Open/close time, code, reason, `wasClean`, last frame, reconnect attempt | Did client close actively or observe a drop? |
| Client SSE | HTTP status, `readyState`, `lastEventId`, last event, error/reopen time | Did SSE auto-reconnect, replay, or drop events? |
| CDN/LB | Remote/source, client-facing duration, idle/lifetime timeout, close reason | Under which policy and when did the edge cut? |
| Reverse proxy | Request path, upstream node, bytes in/out, response time, close/reset reason, buffer config | Did upstream bytes reach edge and flush to client? |
| Server WebSocket | Connected client ID, Ping/Pong, last send/read, close reason, handler exception | Did handler close, stop reading, or crash? |
| Server SSE | Response headers, event ID, write/flush time, cancellation, dropped connection | Were events written and flushed to the next hop? |
| Event broker/DB | Event generated, queue depth, consumer lag, delivery offset | Are new events arriving and subscribers consuming? |
| TCP/TLS telemetry | FIN/RST direction, retransmissions, TLS/ALPN, socket lifetime | Transport/path fault or application only? |

Not every system logs “close reason” or per-chunk bytes. **Absence of logs is not proof an event didn’t happen**: sampling, log levels, offloading, multiple nodes, or dropped request IDs can omit records. Add authorized telemetry at the closest hop and state confidence bounds.

### Watch Timestamps and Two-Way Connection Timing

A browser WebSocket can traverse CDN, ingress, and backend. When the edge closes the client leg, the backend may **notice only later**; close log ordering across hosts can mislead if clocks drift or paths are asymmetric. Prefer **monotonic durations** and trace ID/node correlation before comparing wall-clock timestamps across hosts.

To prove proxy buffering on SSE, show evidence of **upstream bytes arriving earlier than edge-emitted bytes**. An event `id:` or `data:` appearing in app logs does not guarantee it left the kernel, cleared middleware, and reached the browser.

## 12. Matching Proxy Settings to Symptoms Without Blind Edits

Once a suspect node/hop is isolated, inspect the **live active configuration** and product-specific logs. Sample config files may not reflect what is loaded across all nodes. Key areas to verify:

| Location / mechanism | WebSocket | SSE | Warning |
| --- | --- | --- | --- |
| **Ingress HTTP version** | HTTP/1.1 needs Upgrade; HTTP/2/3 require respective WS support | HTTP/1.1 or HTTP/2 streams both work depending on stack | Never inject HTTP/1.1 hop-by-hop headers into HTTP/2 |
| **Idle read timeout** | Requires real traffic if policy permits | SSE heartbeats must flush through the proxy | Do not confuse total connection age with time since last byte |
| **Absolute lifetime** | Forces reconnect despite steady Ping/Pong | Forces client to open a fresh SSE stream | Heartbeats cannot bypass a hard lifetime cap |
| **Buffering and compression** | Post-HTTP/1.1 Upgrade, frames flow specially | Buffering/unflushed compression causes batched delivery | Disabling buffering has resource costs and may be overridden at other layers |
| **LB health/draining** | Client and upstream sockets close during node replacement | SSE requests drop during rollouts | Correlate deploys/restarts, graceful drain, and reconnects |
| **Auth/session** | Auth at handshake or per message per design | Auth at HTTP GET and reconnects | Expired credentials cause 401/403 on reconnect |
| **HTTP/2 flow control** | Impacts WebSocket over HTTP/2 if used | Can stall stream `DATA` | Separate stream window from TCP receive window |
| **Per-connection/stream quotas** | Max active connections, message size, rate limits | Max streams, event rate, response duration | Quota limits can legitimately close sockets |

**Example NGINX fields to inspect**—not a blanket production fix:

~~~text
WebSocket HTTP/1.1:
  proxy_http_version
  Upgrade/Connection header forwarding
  proxy_read_timeout
  upstream keepalive / gateway routing

SSE:
  proxy_buffering
  X-Accel-Buffering (if supported in environment)
  proxy_read_timeout
  HTTP protocol/version and compression

Other Load Balancers/CDNs or Service Meshes:
  downstream idle timeout
  upstream idle/read timeout
  max connection duration
  stream idle timeout
  draining / deployment policy
~~~

`X-Accel-Buffering: no` is an NGINX mechanism controlling response buffering under applicable conditions; **it is not a universal standard across all proxies**. `proxy_read_timeout` also cannot guarantee infinite longevity if an upstream/downstream CDN enforces a hard cap. For third-party/managed systems, verify **documented/approved limits** and reconnect handling instead of raising thresholds endlessly.

### Heartbeats Must Reach the Hop Enforcing the Timeout

Suppose a server sends an SSE comment every 20 seconds, yet a proxy buffers chunks and flushes to the client only every 90 seconds. Server logs show “steady heartbeats,” while **the edge receives/emits in bursts**; an adjacent gateway timing intervals between reads/writes can still drop the socket. Measure **bytes/flushes at each hop**, not just an app timer.

If server WebSocket Pings receive Pongs yet browsers still drop at a fixed offset from `open_time`, suspect a **maximum lifetime** or deployment drain; faster Pings cannot fix that. Likewise, keepalives need **liveness detection and controlled reconnects** when the network actually breaks, not merely keeping dead sockets open.

## 13. Eight Real-World Scenarios

### Case A — WebSocket Drops After Exactly One Quiet Minute

**Simulated observation:** WebSocket connects and receives a message at 10:00:10; no frames follow. Around 10:01:10 the client sees `close.code=1006`. With messages every 10 seconds, sessions survive many minutes. Proxy logs `upstream idle read timeout` ~60 seconds after the last byte.

**Assessment:** Data supports **proxy idle/read timeout**. Code 1006 is purely the browser’s abnormal-close observation, not a proxy-sent close frame. Check why upstream sent no heartbeats, whether heartbeats flushed, and whether proxy limits match design; adjust timers or Ping/Pong only with approval and load review.

### Case B — SSE HTTP 200 Yet Events Arrive in Bursts

**Simulated observation:** Backend emits and flushes `id=101` at 10:00:05, `102` at 10:00:10, `103` at 10:00:15; browser receives all three together near 10:00:30. Probing SSE at an authorized upstream point shows steady arrival, while edge delivery is batched. HTTP remains open.

**Assessment:** Suspected **response buffering, unflushed compression, or chunk-buffering middleware** between upstream and edge. Do not classify as a “dropped connection” since the stream stays open. Inspect buffering configs, `X-Accel-Buffering` if NGINX, Content-Type, and flush calls; verify per-event end-to-end latency after approved fixes.

### Case C — SSE Ends with HTTP 204 and Stops Reconnecting

**Simulated observation:** `EventSource` fires `error` and moves to `readyState=2`. Network tab shows the final response was HTTP **204 No Content**, intentionally returned by the service when the account loses subscription rights.

**Assessment:** This is a **spec-compliant signal to stop reconnecting**, not a NAT idle timeout. Check auth/policy logs, why the server returned 204, and whether the UI informs the user clearly. Never wrap `EventSource` in a loop bypassing access control.

### Case D — SSE Reconnects Cleanly Yet Loses Intermediate Events

**Simulated observation:** Browser receives event ID 501, then mobile shifts to Wi-Fi. `EventSource` reconnects with `Last-Event-ID: 501`; backend retains data only from ID 506 onward and resumes from there, dropping 502–505.

**Assessment:** Reconnecting **does not equal full data recovery**. Design cursor/replay retention, gap detection, snapshot resync, and idempotent deduplication. Investigate event store/broker logs and sequence IDs rather than tuning network timeouts.

### Case E — Session Closes One Hour After Open Despite Steady Heartbeats

**Simulated observation:** Every WebSocket closes ~3,600 seconds after handshake despite steady server Ping/Pong. CDN logs reveal a **maximum connection duration** policy.

**Assessment:** This is an **absolute connection age limit**, distinct from idle timeouts. Implement jittered reconnects and state/subscription recovery so thousands of clients don’t reconnect simultaneously. Faster heartbeats cannot bypass a hard age limit.

### Case F — WebSocket 1006 Happens Only During VPN/Wi-Fi Switching

**Simulated observation:** Client loses WebSocket right as routes and source IP change; no valid Close frame is seen. On stable networks sessions stay up; server logs notice the dead client only after heartbeat expiry.

**Assessment:** Suspected **path/NAT state change** or client networking lifecycle. Correlate interface transition timestamps, DNS/IP, routes, firewall/NAT return paths, and reconnect handshakes. Never claim the server sent 1006, nor treat missing FIN/RST as proof the network was fault-free.

### Case G — SSE Over HTTP/2 Resets One Stream While Other Requests Succeed

**Simulated observation:** TCP socket to ingress stays `ESTABLISHED`, and other HTTP/2 requests continue succeeding; the SSE stream alone gets `RST_STREAM` after a quiet interval. Proxy logs **stream idle timeout**.

**Assessment:** Fault is at the **HTTP/2 stream** layer, not the TCP connection or entire service. Check stream ID, reset direction, stream timeout, and which side sent the last byte; never treat TCP `RST` and `RST_STREAM` as identical. Flushed SSE heartbeats may prevent stream-idle resets if permitted by design.

### Case H — WebSocket Closes Due to App Overload, Not Firewall

**Simulated observation:** Server sends WebSocket Close **1011** on handler failures; logs align with cgroup CPU throttling and growing queues. Proxy shows zero TCP drops/timeouts, and sibling nodes stay healthy.

**Assessment:** Evidence points to **application/server failures**. Investigate handlers, brokers, event loops, quotas, and resources instead of altering routes or firewalls. If the server intentionally sends `1013` asking clients to retry later, clients must honor bounded backoff to prevent reconnect storms.

## 14. Decision Workflow from Symptom to Disconnect Point

~~~mermaid
flowchart TD
    A["Record protocol, URL/IP, client, open/last-byte/close times"] --> B{"WebSocket or SSE?"}
    B -- "WebSocket" --> C["Check handshake, Close frame/code, Ping/Pong, and reconnect"]
    B -- "SSE" --> D["Check HTTP 200 + text/event-stream, bytes/flush, onerror/reconnect"]
    C --> E{"Did connection actually close/reset or merely go quiet?"}
    D --> E
    E -- "Only quiet" --> F["Compare server emit, flush, proxy buffering, queues, HTTP/2 flow control"]
    E -- "Closed/reset" --> G["Compare connection age against time since last byte"]
    G --> H{"Drop/timeout/restart log found at a hop?"}
    H -- "Yes" --> I["Pinpoint idle/lifetime/stream timeout, policy, or deployment"]
    H -- "Not yet" --> J["Add two-sided capture/logs; inspect NAT/VPN/TCP/TLS"]
    F --> K["Identify component that stopped emitting/forwarding/reading"]
    I --> L["Propose approved fix; add reconnect/resume if needed"]
    J --> L
    K --> L
    L --> M["Verify long-lived connection and event continuity post-fix"]
~~~

Ordered diagnostic steps:

1. **Record the exact transaction:** `ws://`/`wss://` or HTTP SSE, URL, hostname, target IP, HTTP version, source network, proxy, client/device, and failure window.
2. **Verify setup:** WebSocket HTTP/1.1 `101` + protocol frames (or HTTP/2/3 equivalents); SSE `200`, right Content-Type, open stream. If handshake fails, troubleshoot DNS/TCP/TLS/auth/routes first.
3. **Measure activity milestones:** open, last frame/event/byte **arriving at client**, last server heartbeat, close/error time, and reconnect. Separate absolute lifetime from time since last byte.
4. **Classify closure signal:** WebSocket Close frame/code/`wasClean`, SSE HTTP response end/`204`, HTTP/2 `RST_STREAM`/`GOAWAY`, TCP FIN/RST, or silent blackhole.
5. **Walk every hop:** client → CDN/LB → reverse proxy/mesh → app → broker; inspect logs for the exact node, connection, stream, request ID, ingress/egress bytes, and termination reason.
6. **Check held data:** is the server emitting and flushing, is a proxy buffering/compressing, or is HTTP/2 flow control or an app queue stalled? When SSE is `200` yet events stop arriving, never assume a dead network prematurely.
7. **Controlled comparison:** same endpoint via a specific authorized ingress node with `--resolve` for SSE; WS with proper protocol tools; alternate network or load. Change one variable per test.
8. **Remediate the exact mechanism:** policy-compliant heartbeats/timeouts, buffering/flushing, safe reconnect/resume, graceful drain, auth refresh, or app/backpressure fixes. Never set infinite timeouts to hide hangs.
9. **Verify continuity too:** connection survives past the problematic threshold with zero unintended lost/duplicate events, bounded event latency, clean reconnect state, and clean logs post-change.

### Do Not Stop at “Reconnect Succeeded”

A dashboard might reconnect within seconds yet **drop dozens of orders/commands/events**, or receive duplicates and process them twice. Post-fix verification must check **sequence numbers/event IDs, recovery latency, gap/replay, idempotency**, and concurrent client behavior. Aggressive retries during proxy rollouts trigger reconnect storms that worsen outages. Use **exponential backoff with jitter** and bounded limits, while honoring access denials and stop-reconnect signals.

## 15. Self-Assessment Exercises with Solutions

| Fact | Question | Evidence-backed solution |
| --- | --- | --- |
| WebSocket HTTP/1.1 gets `101`, then 60s later `close.code=1006` | Did the server send Close 1006? | **No**. 1006 is never sent on the wire; inspect Close frames, TCP/proxy logs |
| Last frame at 10:00:10, close at 10:01:10; steady messages never drop | What is suspected? | Idle/read timeout; check close-point logs and last-byte timestamps per hop |
| WebSocket always closes at 1 hour despite steady Ping/Pong | Will faster Pings fix it? | Not if **maximum lifetime**; inspect CDN/LB policy and reconnects |
| SSE gets HTTP 200, stays Pending, no new events | Did connection definitely drop? | **Not yet**. Could be no new events, buffering, or missing flush |
| Server SSE sends `: keepalive`, client `onmessage` doesn’t fire | Did the comment fail? | Cannot conclude that; SSE comments do not fire `message` events |
| SSE sends `id: 150` and client reconnects with `Last-Event-ID: 150` | Guaranteed zero lost events? | No. Server must support replay/cursors; client must handle gaps and duplicates |
| Browser receives HTTP `204` for SSE | Should it reconnect endlessly? | No; 204 instructs `EventSource` to stop reconnecting per spec |
| SSE events emitted at 00:05, 00:10, 00:15 arrive together at 00:20 | Where to measure? | Check flushes, compression, buffering, and proxy ingress/egress timestamps |
| Browser WS sends JSON `ping` message | Equivalent to WebSocket protocol Ping frame? | **No**; that is an application-layer heartbeat |
| TCP socket stays open while HTTP/2 SSE stream gets `RST_STREAM` | Did TCP receive RST? | **Not necessarily**; `RST_STREAM` is stream-level |
| WebSocket gets Close 1011, server logs exception | Next step? | Inspect app handler/queue/dependencies; don’t blame network by default |
| WebSocket drops on mobile network switch with no Close frame | Must be the server? | Not yet. Check network transition, NAT, routes, client lifecycle |
| `curl --max-time 30` stops SSE at 30 seconds | Did LB cut it? | Not yet. That may be the probe’s own timeout flag |
| `Test-NetConnection -Port 443` succeeds | Are WebSocket and SSE healthy? | No. Only confirms TCP, not HTTP, streaming, or timeouts |
| NGINX `proxy_buffering` on, SSE emits steadily yet arrives slowly | Is raising idle timeout enough? | No. Prove flushing/buffering behavior and adjust the right layer |
| Upon reconnect, event ID 150 arrives twice | Must be a network bug? | No; at-least-once/replay may redeliver. Clients need idempotency |

### Scenario Analysis Exercises

**Exercise A.** Office WebSockets drop after 60s of silence; VPN WebSockets drop after 120s, while the server remains healthy in both cases. Propose the first measurement.

**Guided answer:** Keep endpoint, auth, and workload identical; record last-frame/close timestamps, routes, and source IPs; collect proxy/LB timeout logs per network path and compare NAT/firewalls along each path. Different thresholds suggest path-specific policies, yet don’t name the exact device yet.

**Exercise B.** SSE reaches the browser 20 seconds late while the backend logs `flush done` immediately. Can you conclude the CDN held the data?

**Guided answer:** Not yet. Collect logs/packet traces at backend egress, proxy upstream ingress, proxy downstream egress, and client; the app calling flush successfully does not prove bytes cleared every middleware immediately.

**Exercise C.** After a deploy, 10,000 SSE clients reconnect at once and overload the system, without losing data. What adjustments besides adding server capacity?

**Guided answer:** Inspect graceful drain, staggered reconnects, exponential backoff with jitter, resume cursor/`Last-Event-ID`, max concurrent connections, quotas, and event batching per design. Measure recovery time, re-subscribe rate, and downstream impact.

## 16. WebSocket/SSE Investigation Report Template

~~~text
Timestamp, timezone, whether clocks are synchronized across hosts:
Type: WebSocket / SSE; URL/hostname/path and HTTP version:
Client/browser/SDK/OS, tab foreground/background, VPN/network:
DNS A/AAAA, remote IP, source IP, proxy/ingress/CDN node:
Handshake: WS 101 or extended CONNECT; SSE 200 + content-type:
Open time, last frame/event/byte, close/error time, reconnect time:
WebSocket: Close code/reason/wasClean, Ping/Pong, application heartbeat:
SSE: event id/lastEventId, retry policy, readyState, HTTP response end/204:
TCP: FIN/RST direction, retransmissions; HTTP/2 RST_STREAM/GOAWAY:
Proxy/LB: upstream/downstream bytes, idle/read/lifetime timeout, close reason:
App: handler state, last emit, flush, crash/restart, auth/session policy:
Broker/DB: event generation, queue lag, replay cursor, idempotency:
Authorized captures/logs, timestamps, and observation points:
Proven facts:
Hypotheses requiring further measurement:
Approved change, rollback plan, verification results:
~~~

## 17. Key Principles to Remember

**A quiet long-lived connection is not necessarily broken; a successful reconnect does not guarantee zero lost data.** WebSocket has its own handshake, Close frames, and Ping/Pong; SSE relies on HTTP event streams, flushing, and reconnect/`Last-Event-ID`. WebSocket code **1006 is never sent on the wire**, HTTP/2 `RST_STREAM` differs from TCP RST, and SSE HTTP `200` does not prove all events reached the browser.

To isolate, measure **open time → last byte → close/error → reconnect**, read each layer’s signals properly, and connect evidence across **client → CDN/LB → proxy → backend → broker**. Separate **idle timeouts** from **max connection lifetimes**, **transport closes** from **buffering or app stalls**, and **reconnecting** from **complete event recovery**. Adjust timeouts, heartbeats, proxy buffering, or retry logic only after logs/captures identify the failure mechanism, then verify both connection stability and data continuity.
