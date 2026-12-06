# Periodic Disconnects Caused by Keepalive, Proxies, or Idle Timeouts

An RSocket application may work properly right after connecting, only to drop the connection after a period of inactivity. This pattern often repeats on a fairly consistent schedule: dropping after 60 seconds, 5 minutes, or 1 hour; sending continuous requests hits no errors, yet leaving the connection idle disconnects it. The client then reconnects and everything works until the next idle window.

The cause usually lies in one of these layers: RSocket `KEEPALIVE`, TCP keepalive, WebSocket ping/pong, proxies/load balancers, NAT/firewalls, or application timeouts. These mechanisms check different forms of liveness and may enforce independent timeout values. Raising the timeout at just one layer does not guarantee the connection stays alive across the entire path.

## 1. Identify the Exact Symptom Pattern

Before changing settings, classify the failure pattern:

| Symptom | Initial investigation direction |
|---|---|
| Drops after a nearly fixed idle interval | Proxy/LB/NAT idle timeout or RSocket keepalive lifetime. |
| Drops even while requests run continuously | Network reset, server restart, overload, request timeout, or transport error. |
| Only WebSocket fails while direct TCP is stable | WebSocket proxy, HTTP Upgrade, ping/pong, or L7 idle timeout. |
| Only specific networks/VPNs fail | Firewall, NAT, VPN gateway, or intermediate network policy. |
| Only background browser tabs or mobile devices fail | Timer throttling, page suspension, or browser lifecycle. |
| Reconnecting to another node fails resume | Session/resumption state pinned to old node or missing routing affinity. |
| Client and server log timeouts around the same time | Inspect keepalive interval/lifetime and event-loop stalls. |

A helpful signal is comparing idle connections against active traffic. If actively streaming connections stay up while idle connections drop after a fixed duration, inspect idle timeouts before adjusting business timeouts.

## 2. Keepalives and Timeouts Come in Different Forms

Do not lump every mechanism under the word "heartbeat." Each layer serves a distinct purpose and scope:

| Mechanism | Layer | Purpose |
|---|---|---|
| RSocket `KEEPALIVE` | RSocket protocol | Checks whether the RSocket peer/session is alive; can carry position for resumption. |
| WebSocket Ping/Pong | WebSocket | Checks the WebSocket transport between two endpoints. |
| TCP keepalive | TCP/OS | Detects dead TCP peers after prolonged idleness. |
| Proxy/LB idle timeout | Intermediate infrastructure | Closes connections/tunnels with no traffic within the configured limit. |
| NAT/firewall state timeout | Network | Drops flow mappings or state after prolonged inactivity. |
| Application heartbeat | Business layer | Verifies a service or business flow remains responsive. |
| Request timeout | Request layer | Caps wait time for a specific request's result. |

For example, an RSocket over WebSocket connection may traverse:

```text
RSocket client
    |
    | RSocket KEEPALIVE frame
    v
WebSocket transport
    |
    | TLS / TCP
    v
Ingress / reverse proxy / load balancer
    |
    | NAT / firewall / VPN
    v
RSocket server
```

RSocket `KEEPALIVE` can keep tunnels active if frames travel over WebSocket and proxies count them as traffic. TCP keepalive can detect dead TCP peers, yet generally cannot replace RSocket protocol keepalive. Proxies may still close tunnels if their idle timeout is shorter than the actual traffic interval observed by the proxy.

## 3. How Does RSocket KEEPALIVE Work?

The RSocket protocol defines a `KEEPALIVE` frame for peers to check session liveness. Frames travel over the same transport connection and can carry received-frame positions for session resumption.

Key points to remember:

- `KEEPALIVE` is an RSocket-layer frame, not TCP keepalive or a WebSocket control Ping.
- The frame carries a `RESPOND` flag; when set, the receiving peer must reply with a `KEEPALIVE` frame with the respond flag cleared.
- When resumption is enabled, the frame can carry the last received frame position to support tracking/replay.
- The runtime uses the keepalive interval and max lifetime to detect silent peers.
- Settings are negotiated/exchanged during RSocket SETUP per protocol and implementation rules.

Illustration:

```text
Requester                                      Responder
    |                                               |
    |---------- KEEPALIVE (RESPOND) --------------->|
    |                                               |
    |<--------- KEEPALIVE (response) ---------------|
    |                                               |
    |---------- KEEPALIVE ------------------------->|
    |                                               |
    |        no response if not requested           |
```

Not every keepalive frame necessarily demands a reply. Periodic sending and response flags depend on runtime/flags. When diagnosing, inspect actual frames or implementation logs rather than assuming every keepalive exchange is a request-response pair.

### Keepalive Interval and Max Lifetime

Two crucial values:

- **Keepalive interval:** how long the runtime waits before sending the next keepalive.
- **Keepalive max lifetime:** maximum duration a peer can go unobserved before the session is considered lost.

Illustrative timeline:

```text
Keepalive interval = 20 seconds
Max lifetime       = 90 seconds

0s       20s       40s       60s       80s       90s
|---------|---------|---------|---------|---------|
SETUP   KA #1     KA #2     KA #3     KA #4    lifetime
```

This is a conceptual timeline only. Runtimes are also affected by schedulers, network delay, and whether replies are requested. `maxLifetime` must be large enough to tolerate jitter and occasional delayed keepalives, yet short enough to detect dead connections within product tolerances.

## 4. Distinguish TCP Keepalive from RSocket KEEPALIVE

TCP keepalive is a socket/OS feature. When enabled, the OS can send probes on a TCP connection to detect an unresponsive peer. It knows nothing about active RSocket streams, does not verify business handlers, and cannot replace application-layer timeouts.

RSocket `KEEPALIVE` runs at the protocol layer. It checks the RSocket peer and can participate in resumption semantics. It is sent as transport data managed by the RSocket runtime.

| Criterion | TCP keepalive | RSocket KEEPALIVE |
|---|---|---|
| Managed by | OS/socket | RSocket runtime |
| Layer | TCP | Transport payload/frame at RSocket layer |
| Checks | Whether TCP peer responds to probes | Whether RSocket peer/session responds per protocol |
| Aware of business streams | No | Does not check handler logic; session/protocol layer only |
| Default timing | Depends on OS and socket options, often quite long | Configured by RSocket setup/runtime |
| Interchangeable? | No | No |

TCP keepalive may be enabled while its first probe fires after a longer delay than the load balancer's idle timeout. In that case, the proxy closes the flow before TCP keepalive ever detects anything. To keep a flow alive, choose traffic intervals matching the path's timeouts and verify frames actually cross the proxy.

## 5. WebSocket Ping/Pong Differs from RSocket KEEPALIVE

WebSocket defines Ping and Pong control frames. An endpoint can send a Ping and the peer must respond with a Pong per the WebSocket protocol. These belong to the WebSocket transport, not RSocket payload frames.

RSocket running inside WebSocket typically sends `KEEPALIVE` as RSocket transport data. Browser WebSocket APIs do not expose a universal JavaScript method for applications to send control Pings manually; browsers/runtimes may manage internal WebSocket ping/pong depending on implementation.

Consequently:

- WebSocket Ping/Pong checks the peer at the WebSocket layer.
- RSocket KEEPALIVE checks the session at the RSocket layer.
- A proxy may handle or generate WebSocket Ping/Pong independently of the RSocket runtime.
- JavaScript applications should not assume they can call `socket.ping()` on browser WebSocket APIs.

When running WebSocket through a reverse proxy, verify the proxy supports HTTP Upgrade, preserves long-lived tunnels, and does not enforce an idle timeout shorter than the traffic interval. Check both upstream read and upstream write timeouts because some proxies configure the two directions independently.

## 6. Proxy and Load Balancer Idle Timeouts

Proxies and load balancers usually cap how long a connection can remain idle without data. For short HTTP requests, this timeout rarely shows up; for long-lived WebSocket or RSocket connections, it becomes critical.

Common setting names:

- `idle timeout` or `connection idle timeout`.
- `backend timeout`, `upstream timeout`, or `read timeout`.
- `stream idle timeout`.
- `WebSocket idle timeout`.
- `client timeout` and `server timeout`.
- `maximum connection duration` or connection lifetime.

Names and semantics vary by vendor. Some proxies measure silence since the last byte in one direction; others reset the idle timer on traffic in either direction; some enforce separate caps for upstream reads, downstream writes, or maximum connection age.

Do not simply find any field containing "timeout" and raise it. Determine:

1. When does the timeout start counting: accept, handshake completion, or last byte?
2. Does client-to-server traffic reset the timer?
3. Does server-to-client traffic reset the timer?
4. Do WebSocket control frames count as activity?
5. Do binary RSocket `KEEPALIVE` frames count as data activity for the proxy?
6. Is there an absolute maximum connection age regardless of ongoing traffic?
7. Does the timeout apply at the listener, frontend, backend pool, or per route?

## 7. NAT, Firewalls, and VPNs Can Also Expire Flows

Even when both client and server keep the socket open, intermediate network devices can purge flow state after idle periods. When the client next sends data, the old NAT mapping is gone or the firewall rejects the flow, causing resets, timeouts, or dropped packets.

Common scenarios:

- Mobile clients switching cells or changing IP addresses.
- Wi-Fi routers expiring NAT mappings after idle periods.
- VPN gateways applying their own idle timeouts.
- Firewall state tables filling up or policies closing stale flows.
- Corporate proxies allowing WebSocket only under specific policies.
- TLS inspection appliances imposing tunnel limits.

TCP keepalive or RSocket keepalive can help keep state fresh if probes/frames are sent frequently enough and pass through. However, some networks block or handle keepalives differently; test over the real network path.

## 8. Aligning Timeout Values

Suppose the shortest proxy idle timeout along the path is 60 seconds. If the RSocket keepalive interval is 90 seconds, the proxy can close the tunnel before the next keepalive is sent.

A common design rule of thumb:

```text
keepAliveInterval + worstCaseScheduling/networkDelay
    < shortestIdleTimeoutOnPath
```

Leave generous headroom rather than setting the interval right up against the timeout. For example, if the shortest verified idle timeout is 60 seconds, you might start testing an interval of 15–20 seconds, then measure CPU, traffic, and real-device behavior. This is a tuning example, not a universal default for every system.

At the same time:

- `maxLifetime` must exceed the interval by enough to tolerate multiple delayed or lost keepalives.
- `maxLifetime` must align with how quickly the application expects to detect dead peers.
- Request timeouts should remain independent of session keepalive lifetime.
- Proxy maximum connection duration may close connections despite steady keepalives; a reconnect/resume strategy is still mandatory.
- Background browser tabs can be throttled or suspended, so overly short intervals cannot guarantee timers fire on schedule.

Illustrative configuration table:

| Component | Illustrative value | Relationship to verify |
|---|---|---|
| Proxy idle timeout | 60 seconds | Shortest idle timeout on the path. |
| RSocket keepalive interval | 20 seconds | Shorter than proxy timeout with headroom. |
| RSocket max lifetime | 90 seconds | Larger than interval and tolerates jitter. |
| TCP keepalive initial delay | Per OS/socket config | Do not let first probe arrive after proxy idle timeout if relying on it to keep flows alive. |
| Request timeout | 3 seconds | Applies to a single request, not connection lifetime. |

Do not copy this table verbatim into production. Gather actual timeouts from your LB vendor, gateway, NAT/firewall, and deployed runtime.

## 9. Configuring Keepalive in RSocket Java

In RSocket Java, the client connector allows configuring keepalive interval and max lifetime. Exact API names can vary by library version, so check the Javadoc for your dependency.

```java
Duration keepAliveInterval = Duration.ofSeconds(20);
Duration keepAliveMaxLifetime = Duration.ofSeconds(90);

RSocketConnector connector = RSocketConnector.create()
    .keepAlive(keepAliveInterval, keepAliveMaxLifetime);
```

When connecting over TCP, the connector can be paired with a TCP transport:

```java
Mono<RSocket> connection = connector.connect(
    TcpClientTransport.create("rsocket.internal", 7000));
```

The server side must also configure keepalive compatible with clients and deployment constraints:

```java
RSocketServer server = RSocketServer.create(acceptor)
    .keepAlive(keepAliveInterval, keepAliveMaxLifetime);
```

This is a Java-level RSocket API example; transport binding and Spring Boot configuration depend on the application. When using Spring Boot starters, verify how your version exposes server/client properties before adding custom YAML keys. Do not assume an undocumented YAML property takes effect at runtime.

### Choosing Initial Values

1. Find the shortest known idle timeout along the entire path.
2. Set keepalive interval lower than that timeout with headroom.
3. Set max lifetime large enough for jitter and scheduling delays while meeting failure-detection goals.
4. Measure added overhead from periodic frames at peak connection count.
5. Test behavior when event loops stall or browser tabs are suspended.
6. Measure reconnect rates and false timeouts before and after changes.

## 10. Reverse Proxy Configuration for WebSocket

Nginx example illustrating components commonly needed for WebSocket tunnels:

```nginx
location /rsocket {
    proxy_pass http://rsocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";

    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;
}
```

`proxy_read_timeout` and `proxy_send_timeout` govern intervals between read/write operations; they are not necessarily a global maximum connection lifetime. Exact settings also depend on Nginx version, upstream, ingress controller, and any load balancers in front or behind it.

With multi-hop proxies, raising timeouts in Nginx will not help if an upstream cloud load balancer still drops tunnels after 60 seconds. Map the entire path and check timeouts at every hop.

## 11. Why Do Periodic Disconnects Happen on a Schedule?

Timing patterns help narrow down causes:

| Drop timing | Hypothesis to check |
|---|---|
| Roughly 30/60 seconds | Short idle timeout on a proxy, gateway, or NAT. |
| Roughly 5 minutes | Default idle timeout of a load balancer/firewall or VPN policy. |
| Roughly RSocket `maxLifetime` | Peer missed keepalives beyond the session threshold. |
| Exact maximum connection age despite traffic | LB connection lifetime/rotation policy. |
| Only after deploy/scale events | Drain, pod termination, backend health, or session affinity. |
| Irregular timing, worsens under server load | Event-loop starvation, GC pauses, CPU saturation, or network congestion. |

These timings are clues to investigate, not definitive fingerprints of a particular vendor. Multiple systems can share identical timeout defaults.

## 12. Half-Open Connections and Silent Peers

A half-open connection occurs when one side believes the socket is still open while the other side or network path has disappeared. Examples include a laptop switching Wi-Fi, a router rebooting, or a server process being killed without FIN/RST reaching the client.

When that happens:

- `isConnected()` or local object state may still report connected.
- No immediate exception fires while idle.
- The next request may hang until TCP retransmission timeout or application timeout.
- Keepalive can detect the unresponsive peer once lifetime expires.
- A proxy/NAT may already have dropped state unbeknownst to either process.

Never rely on a single local boolean as the source of truth for connection health. Track close/error signals, keepalive timeouts, request timeouts, and reconnect state; always enforce appropriate deadlines on critical requests.

## 13. Distinguish Keepalive Timeouts from Request Timeouts

A request timeout means a single interaction did not finish within its allotted window. A session keepalive timeout means the peer/session was no longer observed as alive. The two failures can occur independently:

| Situation | Request | Session |
|---|---|---|
| Slow handler on a healthy connection | May time out | Remains connected |
| Dead peer or closed tunnel | Pending requests fail | Session lost |
| Proxy idle timeout while no requests run | No pending requests | Connection closed |
| Server event loop blocked | Slow requests; keepalives also delayed | May trigger false keepalive timeout |

Do not raise request timeouts to cure idle disconnects. Likewise, do not raise keepalive max lifetime to excuse slow handlers when the session itself is healthy.

## 14. Layer-by-Layer Diagnosis

An ordered workflow isolates the failing layer:

### Step 1: Record Timing and State

Capture:

- Connection open timestamp, close timestamp, and last idle duration.
- Whether traffic flowed or the connection sat idle before dropping.
- Client/server close codes, error types, and reasons if available.
- RSocket error/keepalive timeouts and transport errors.
- Server instance ID handling the connection.
- Browser/OS, network type, and whether tabs were backgrounded.

Never log access tokens, resume tokens, or sensitive payloads.

### Step 2: Compare Direct Paths vs. Proxied Paths

If possible, run the same client against a direct endpoint in a controlled environment and against the ingress/LB endpoint. If direct stays stable while proxied drops after a fixed idle interval, focus on the proxy/LB and WebSocket tunnel.

Do not ignore firewalls or NATs just because you checked the proxy; those devices may sit on both paths.

### Step 3: Compare Idle vs. Active Traffic

Test three scenarios:

1. Keep the connection open without sending application payloads.
2. Send periodic application heartbeats.
3. Enable RSocket keepalive only without application payloads.

If case 3 is stable while case 1 drops, RSocket keepalive is keeping the tunnel alive. If both 2 and 3 drop, check whether the proxy sees frames, keepalive settings, directionality, and actual timers.

### Step 4: Correlate Logs Across Hops

Compare timestamps across client, proxy, load balancer, and server. Identify which side closed first or logged a timeout first. Sync clocks with NTP and match entries using correlation/connection IDs.

### Step 5: Inspect Packets/Frames

In a test environment, packet captures or protocol logs can confirm:

- Which side sent TCP FIN/RST.
- Whether RSocket KEEPALIVE traffic is crossing the wire.
- Whether WebSocket Ping/Pong frames appear when used by the transport.
- Whether traffic gaps exceed any idle timeout.
- Whether closure immediately follows a proxy-generated close/reset or keepalive lifetime expiration.

With TLS, packet captures usually hide RSocket frame contents without proper decryption; you can still observe timing, sizes, and packet direction. Never disable TLS in production just to read payloads.

## 15. Logging and Metrics Checklist

Helpful indicators:

| Metric | Meaning |
|---|---|
| `rsocket.connections.active` | Count of open RSocket connections. |
| `rsocket.connections.closed` | Count of closed connections over time. |
| `rsocket.keepalive.sent` | Count of sent keepalive frames. |
| `rsocket.keepalive.received` | Count of received keepalive frames. |
| `rsocket.keepalive.timeout` | Sessions closed due to keepalive lifetime. |
| `rsocket.transport.error` | TCP/WebSocket/transport errors. |
| `websocket.close.count` | WebSocket closures, broken down by close code if possible. |
| `proxy.upstream.reset` | Resets from backends or upstreams per proxy metrics. |
| `connection.duration` | Connection lifetime prior to closing. |
| `reconnect.attempt` | Client reconnection attempts. |
| `resume.success` / `resume.rejected` | Resumption outcomes when supported by runtime. |

Logs should include connection ID, permitted remote endpoint, transport, server instance, close code/reason, elapsed idle duration, and timeout type. Avoid high-cardinality metric labels like connection IDs or full IPs; keep those details in logs/traces.

If reconnect rates spike alongside deploys, scaling events, or proxy config changes, correlate with operational events before tuning keepalive.

## 16. Background Browser Tabs and Mobile Sleep

Browsers can throttle timers when tabs move to the background. On mobile, operating systems can freeze or suspend browser processes when locking screens or switching apps. If an RSocket JavaScript runtime relies on event-loop timers to emit keepalives, frames can be delayed or suppressed while suspended.

The server may then conclude the client died after `maxLifetime` even though the user merely switched apps briefly. Upon returning to the foreground, the client should inspect the connection, attempt resume if supported and valid, or reconnect and restore subscriptions/cursors at the application layer.

Do not set `maxLifetime` overly tight just to detect dead browser peers quickly. Balance failure-detection speed against platform background behavior. If the product needs events when the browser is inactive, use an appropriate push mechanism rather than relying on an always-open WebSocket inside suspended tabs.

## 17. Reconnect and Resumption After Idle Disconnects

Keepalive detects dead connections; it does not restore sessions by itself. When a connection closes:

1. Stop sending new requests on the broken connection.
2. Signal errors to active requests/streams per runtime contract.
3. Wait to reconnect using exponential backoff with jitter.
4. Attempt RSocket resumption if supported by client/server and session state remains available.
5. If resume fails, establish a new session.
6. Restore subscriptions using cursors or application checkpoints.
7. Retry side-effecting commands using the same idempotency key.

If a load balancer routes reconnects to another node, the new node may lack the resume state/replay buffer. You need affinity back to the original node or a shared state mechanism actually supported by the implementation. Never assume enabling resumption automatically creates a cluster-wide session store.

## 18. Reconnect Policies to Avoid Connection Storms

When a proxy closes thousands of connections simultaneously, all clients may try reconnecting at once. That creates traffic spikes across TLS handshakes, authentication, SETUP, service discovery, and subscription restoration.

Use exponential backoff with jitter:

\[
delay_n = \min(maxDelay, baseDelay \times 2^n) + jitter
\]

For instance, a client might wait 0.5s, 1s, 2s, 4s up to a 30s cap, adding random jitter so clients stay desynchronized. Reset backoff only after a connection stays healthy for a sustained period, not immediately after handshake.

Never retry authentication or authorization failures infinitely. Refresh credentials if needed and open a new session per security policy.

## 19. Check Server Event Loops and GC Pauses

Keepalive timeouts are not always network issues. A server may have healthy connectivity while its event loop is blocked by:

- Blocking database/HTTP API calls on event-loop threads.
- Unoffloaded CPU-bound computation.
- Long GC pauses or native memory pressure.
- Too many connections/streams sharing one event loop.
- Scheduler starvation or thread pool exhaustion.
- Slow synchronous logging.

If keepalive frames arrive yet the event loop cannot process or reply in time, the peer can time out. Compare keepalive timeouts against CPU, GC pauses, event-loop pending tasks, and latency over the same window. Do not just raise intervals when the cause is a stalled event loop; eliminate blocking work and bound concurrency.

## 20. Controlled Idle-Timeout Testing

Build a test matrix for the real path:

| Scenario | What to verify |
|---|---|
| Connection idle below timeout | Not closed prematurely. |
| Connection idle past proxy timeout with RSocket keepalive | Proxy keeps tunnel alive if frames count as activity. |
| RSocket keepalive disabled in test | Observe actual idle timeout and identify which hop closes. |
| Keepalive interval longer than proxy idle timeout | Reproduce failure to confirm hypothesis. |
| Keepalive replies blocked/dropped | Runtime detects dead peer at max lifetime. |
| Controlled event-loop blocking | Evaluate false timeouts under scheduler lag. |
| Background browser tab / mobile sleep | Observe timer throttling and foreground reconnect. |
| Node restart or connection drain | Client reconnects/resumes or resyncs cleanly. |
| Resume hitting a different node | Verify affinity or shared-state behavior. |
| Many clients reconnecting together | Backoff/jitter prevents connection storms. |

For Reactor unit tests, virtual time works for timeouts/retries. However, virtual time does not drive proxy, TCP stack, or Netty event-loop timers. Real idle-timeout scenarios require integration tests in wall-clock time with clear test timeouts.

## 21. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Keepalive interval exceeds proxy idle timeout | Proxy closes tunnel before next keepalive. | Lower interval with headroom or raise proxy timeout. |
| Enabling only TCP keepalive | OS probes may fire too late; does not verify RSocket session. | Configure RSocket keepalive appropriately and manage TCP options separately. |
| Confusing WebSocket Ping/Pong with RSocket KEEPALIVE | Wrong layer and API diagnosed. | Distinguish WebSocket frames from RSocket frames. |
| Raising only `maxLifetime` | Proxy can still close tunnel on idle timeout. | Align traffic interval with every hop's timeout. |
| Setting max lifetime too short | False disconnects during scheduler/network lag. | Account for jitter, latency, browser backgrounding, and event-loop delay. |
| Overlooking timeout at an intermediate hop | Another LB/NAT still closes connections. | Map the whole route and inspect every timeout. |
| Testing only under continuous requests | Misses idle timeouts completely. | Test silent connections over extended durations. |
| Overly frequent application heartbeats | Unnecessary traffic and load. | Prefer protocol keepalives when appropriate; measure frequency. |
| Assuming browsers always send keepalives in background tabs | Timers can be throttled or suspended. | Test real browsers/mobile and implement reconnect/resume. |
| Retrying reconnect immediately | Connection storms when many clients drop together. | Exponential backoff with jitter. |
| Assuming keepalive timeout auto-resumes sessions | Connection closes without restoring state. | Implement resume or reconnect plus app-level resync. |
| Checking only client logs | Cannot tell whether proxy or server closed first. | Correlate logs across client, ingress, LB, and server. |

## 22. Incident Handling Procedure

When production reports "RSocket disconnects every few minutes," follow these steps in order:

1. Collect connection open/close timestamps and last idle duration.
2. Identify TCP vs. WebSocket transport and list every hop.
3. Gather idle timeouts, maximum connection ages, and read/write timeouts at every hop.
4. Gather actual runtime keepalive interval/max lifetime on client and server, not just config file defaults.
5. Compare active traffic against idle connections.
6. Correlate close/error/timeout logs across components.
7. Test direct vs. proxied endpoints in a controlled environment.
8. Check event-loop lag, GC pauses, and CPU if failures are not strictly periodic.
9. Test an interval shorter than the shortest timeout with headroom.
10. Test reconnect/resumption and safe command retries.
11. Monitor connection duration, timeout counts, and reconnect rates after changes.

Document before/after settings, rollout scope, and behavior per client type. Change one timeout group at a time to identify which factor actually resolves the symptom.

## 23. Prevention Checklist

- Distinguish RSocket KEEPALIVE, WebSocket Ping/Pong, TCP keepalive, and application heartbeats.
- Know the shortest idle timeout across the entire path.
- Set keepalive interval lower than that timeout with sufficient headroom.
- Set max lifetime appropriately for interval, jitter, and dead-peer detection goals.
- Verify which traffic directions proxies track and whether RSocket frames count as activity.
- Inspect read timeouts, write timeouts, idle timeouts, and maximum connection durations.
- Check NAT, firewall, VPN, and mobile network policies.
- Monitor close codes, transport errors, keepalive timeouts, and connection durations.
- Never block Netty event loops; monitor GC and event-loop lag.
- Implement reconnect backoff/jitter, resumption, or app-level resync.
- Keep idempotency keys stable when retrying side-effecting commands.
- Test real idle connections, browser backgrounding, and node restarts.
- Never use virtual time to claim proxy/TCP/Netty timers are tested.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/) — KEEPALIVE frames, SETUP, and connection resumption.
- [RSocket Java](https://github.com/rsocket/rsocket-java) — connector/server APIs and runtime configuration.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455) — WebSocket Ping/Pong and control frames.
- [RFC 1122 — Requirements for Internet Hosts](https://www.rfc-editor.org/rfc/rfc1122) — TCP keepalive behavior and requirements.
- [NGINX WebSocket proxying](https://nginx.org/en/docs/http/websocket.html) — configuring WebSocket tunnels through reverse proxies.

## Conclusion

Periodic disconnects while idle usually stem from a timeout at a path layer or an RSocket peer missing keepalives within its allowed lifetime. RSocket KEEPALIVE, WebSocket Ping/Pong, and TCP keepalive verify different layers; proxies, NATs, and firewalls enforce their own idle timeouts. Identify the shortest timeout across the path, configure a lower keepalive interval with headroom, choose an appropriate max lifetime, and confirm frames pass through proxies. When investigating, compare idle connections against active traffic, correlate logs across hops, and inspect event loops/GC when drops are irregular. Keepalive only detects lost sessions; applications still require reconnect/resumption, subscription recovery, and idempotent command retries to withstand disruptions.
