# SYN Flood, SYN Cookies, and Queue Limits

TCP establishes connections using a three-way handshake: the client sends SYN, the server replies with SYN-ACK, and the client sends the final ACK. Before the handshake completes, the server typically has to hold temporary state for the connection request. A **SYN Flood** exploits the cost of holding this state by generating large volumes of incomplete handshake requests, exhausting the incomplete connection queue and making it difficult for legitimate clients to connect.

**SYN Cookies** reduce the need to store state for each pending SYN. The server encodes necessary information into the initial sequence number in the SYN-ACK; when the final ACK returns with a valid cookie, the server then allocates connection state. This mechanism helps prevent SYN backlog exhaustion, but does not replace resource limits, traffic filtering, upstream protection, or accept queue and application handling.

After this lesson, you can:

- Explain why a server holds state during the TCP handshake.
- Distinguish the SYN backlog from the accept queue.
- Describe how a SYN Flood exhausts incomplete connection resources.
- Explain how SYN Cookie validation works without storing state per initial SYN.
- Compare SYN Cookies, SYN Proxy, firewall rate limiting, and increasing backlog.
- Monitor `SYN_RECV`, ListenOverflows, ListenDrops, and related counters.
- Select layered defenses and verify effectiveness without disrupting the service.

## 1. TCP Handshake and Temporary Connection State

### 1.1. Three-Way Handshake

TCP uses a three-way handshake so both sides synchronize sequence numbers and confirm reachability. A normal connection follows this sequence:

```text
Client                                      Server
  |                                            |
  |------------- SYN, Seq=x ----------------->|
  |                                            | hold received SYN state
  |<------------ SYN-ACK, Seq=y, Ack=x+1 ------|
  |                                            |
  |------------- ACK, Ack=y+1 ---------------->|
  |                                            | handshake complete
  |<=========== bidirectional TCP data =======>|
```

SYN and ACK consume sequence numbers even without an application payload. After receiving a SYN, the server needs to remember state to validate the final ACK and instantiate the connected socket. In many TCP stacks, the server-side connection transitions through `SYN-RECEIVED` (`SYN_RECV`) before completing the handshake.

### 1.2. Why Hold State Before the Connection Completes?

The server must track details such as source/destination tuples, sequence numbers, negotiated TCP options, and SYN-ACK retransmission timers. If the client fails to send the final ACK, the server may still hold state for an interval before discarding the request.

This temporary state consumes memory and processing resources. The queue for incomplete connections is bounded; if too many incomplete SYNs accumulate simultaneously, new requests may be dropped or fail to be served on time.

### 1.3. SYN-ACK Can Be Retransmitted

If a SYN-ACK is lost or the final ACK does not return, the server can retransmit the SYN-ACK according to TCP timers. Holding time-bounded state is necessary to tolerate normal packet loss, but also creates an exploitable surface when flooded with incomplete handshakes.

A SYN Flood exploits this behavior by generating connection request loads exceeding the state-holding and processing capacity of the server or intermediary devices.

## 2. Which Queue Does a SYN Flood Affect?

### 2.1. Incomplete Connection Queue (SYN Backlog)

The SYN backlog is the common term for where the TCP stack tracks requests that have received a SYN but have not finished the handshake. Specific data structures and management depend on the operating system.

When the server receives a SYN, it may create `SYN_RECV` state and send a SYN-ACK. If the final ACK never arrives, that entry continues occupying resources until the handshake finishes or the state expires. A surge of incomplete requests can fill this queue.

### 2.2. Accept Queue (Completed Connection Queue)

Once the handshake finishes, the connection is placed into the queue of established connections waiting for the application to call `accept()`. This queue is commonly called the **accept queue** or completed connection queue.

If the application calls `accept()` too slowly, stalls, or lacks enough worker capacity, the accept queue can fill up even when the SYN backlog is not the bottleneck. This is a different overload mode from a SYN Flood.

### 2.3. Comparing the Two Queues

| Criterion | SYN Backlog | Accept Queue |
|---|---|---|
| What does it hold? | Incomplete handshake requests | Connections with completed handshakes awaiting `accept()` |
| Lifecycle stage | After SYN, before valid final ACK | After handshake completion |
| Common symptoms | Many `SYN_RECV`, SYN-ACK retransmissions, or rising syncookie counters | ListenOverflows/ListenDrops, listener Recv-Q growing, slow application accept |
| Investigation path | SYN rate, handshake completion, filtering, SYN Cookie/SYN Proxy | Accept loop, worker pool, scheduling, listener backlog, and processing time |

Do not lump both queues together under one generic "backlog" concept. During diagnostics, pinpoint which stage connections are stuck in.

### 2.4. `listen(backlog)` Is Not the Entire SYN Backlog Limit

An application calls `listen(fd, backlog)` to request a limit for the completed connection queue awaiting `accept()`. The effective value can be capped by the OS; on Linux, `net.core.somaxconn` caps the backlog requested by the application.

The incomplete SYN queue has its own mechanism and limits. On Linux, `net.ipv4.tcp_max_syn_backlog` is a parameter related to the number of tracked incomplete connection requests, though exact enforcement depends on the kernel and whether SYN Cookies are active.

Consequently, increasing `listen(backlog)` or `somaxconn` alone will not resolve every SYN Flood. Conversely, increasing `tcp_max_syn_backlog` will not fix an application that calls `accept()` too slowly.

## 3. Mechanics of a SYN Flood

### 3.1. State Exhaustion Principle

In a SYN Flood, the server or a stateful middlebox receives many SYNs without receiving the corresponding final ACKs. Incomplete requests occupy queue slots and resources during their timeout window.

Once concurrent requests exceed queue capacity, legitimate new SYNs may be dropped, SYN-ACKs may fail to be sent, or legitimate connections may stall. Depending on the system, impact can also spill over into CPU, memory, conntrack, firewalls, or load balancers.

### 3.2. Operational Indicators

Indicators warranting investigation include:

- Connections in `SYN_RECV` spike unusually above baseline.
- The ratio of received SYNs to completed handshakes drops.
- SYN-ACK retransmissions or related counters rise.
- Legitimate clients experience connection timeouts when reaching the service.
- ListenOverflows/ListenDrops increase, or listener queues stay persistently full.
- CPU, softirq, firewall/conntrack, or NIC queues show simultaneous load spikes.
- Many SYNs arrive from diverse source addresses or show abnormal rate/destination distributions.

No single indicator alone proves a SYN Flood. Flash crowds, broken health checks, return-path packet loss, unstable routing, or slow application accepts can produce some similar symptoms.

### 3.3. Why Can Source Address Spoofing Appear?

In some attacks, SYN source addresses are spoofed. The SYN-ACK is then sent to an address that never initiated the request, and the final ACK never returns to the server. However, not all SYN Floods use spoofing; traffic may originate from real sources or compromised machines.

Ingress/egress filtering at source networks (BCP 38/84) reduces the ability of spoofed packets to leave a network. This is a network/provider-level control, not something a single server can enforce across the entire Internet.

## 4. How Do SYN Cookies Work?

### 4.1. Avoiding State Storage for Initial SYNs

With SYN Cookies, the server does not need to allocate a full state entry for each SYN before knowing whether the client can complete the handshake. Instead, the server computes a cookie value from connection info and an internal secret, placing that cookie into the SYN-ACK's Initial Sequence Number (ISN).

At a high level:

```text
Client                                      Server
  |                                            |
  |------------- SYN, Seq=x ----------------->|
  |                                            | compute cookie from tuple,
  |                                            | time, and secret
  |<------------ SYN-ACK, Seq=cookie ----------|
  |                                            | do not store full state yet
  |                                            |
  |------------- ACK, Ack=cookie+1 ----------->|
  |                                            | verify cookie
  |                                            | valid: allocate connection state
  |<=========== connection established =======>|
```

The server validates the final ACK by recomputing the cookie from the tuple and encoded information in the sequence value. If the cookie is valid and within the accepted time window, the server creates the connection state.

### 4.2. Cookies Are Not Application Tokens

SYN Cookies are an internal TCP stack mechanism exchanged in the handshake sequence number. Applications do not need to create, store, or transmit a separate cookie token. They also do not replace TLS, user authentication, or application data protection.

Cookies help the server avoid retaining vast amounts of unverified state. They do not stop every kind of DDoS: attackers can still saturate bandwidth, packet-processing CPU, or upstream resources.

### 4.3. Cookies Depend on Tuple and Time

Cookie designs typically combine endpoint addresses/ports, essential TCP state, a timestamp or counter, and a server-only secret. The secret makes it hard for outsiders to forge valid ACKs; the time component bounds how long a cookie remains acceptable.

Exact encoding and bit layouts depend on the implementation. Do not invent or re-implement cookie algorithms in application code. Rely on vetted OS TCP implementations.

### 4.4. Trade-Offs Regarding TCP Options

Because the server does not retain full initial negotiation state, certain TCP options may be constrained when SYN Cookies are used. Modern kernels can encode or recover some parameters such as MSS and support additional options depending on version, yet you should not assume all options are preserved identically on every system.

When analyzing performance or noticing an option not negotiating as expected, inspect the kernel, configuration, and packet captures on the running system.

## 5. When Are SYN Cookies Used?

### 5.1. Fallback Mechanism Under Queue Pressure

On Linux, `net.ipv4.tcp_syncookies` controls SYN Cookie support. When enabled in the appropriate mode, the kernel can use cookies upon SYN backlog overflow rather than continuing to retain state for every incomplete SYN.

SYN Cookies are typically viewed as a defense mechanism under abnormal pressure on the SYN backlog. They should not be treated as a default performance optimization for every workload or a substitute for monitoring queues.

### 5.2. Checking Linux Configuration

```bash
sysctl net.ipv4.tcp_syncookies
sysctl net.ipv4.tcp_max_syn_backlog
sysctl net.core.somaxconn
```

These commands only read the current configuration. Default values and behaviors depend on kernel version, distribution, and system policy.

### 5.3. Verifying Cookies Are Actually Being Used

Do not merely look at `tcp_syncookies=1` and assume the server is emitting SYN Cookies. That setting shows the mechanism is enabled in configuration; to know whether it triggered during a measurement window, inspect counters such as `TcpExtSyncookiesSent`, `TcpExtSyncookiesRecv`, and `TcpExtSyncookiesFailed`.

Counters can be viewed via:

```bash
nstat -az | grep -E 'Syncookies|ListenOverflows|ListenDrops'
```

Or inspect TCP extended statistics rows in `/proc/net/netstat`. Record counters before and after an interval and compare deltas; cumulative values since boot alone do not indicate whether an attack is currently occurring.

### 5.4. Cookies Do Not Replace the Accept Queue

SYN Cookies reduce state during the incomplete SYN stage. Once a client sends a valid ACK and the connection is created, it still must pass through the accept workflow. If the application does not call `accept()` fast enough, the accept queue can still fill up.

Therefore, you may observe syncookie counters rising alongside ListenOverflows if the system simultaneously endures high SYN load and a slow-accepting application. Investigate each queue independently.

## 6. SYN Cookies, SYN Proxy, and Firewalls

### 6.1. SYN Cookies at the Destination TCP Stack

With SYN Cookies, the destination server itself returns the cookie SYN-ACK and validates the final ACK. This reduces half-open state on the server's TCP stack.

### 6.2. SYN Proxy on an Intermediary Device

A SYN Proxy is a mechanism where a firewall or intermediary sitting between client and server completes the client handshake first. Only after verifying the client can answer the SYN-ACK does the device initiate or permit the corresponding handshake toward the backend server.

The proxy may use cookies or its own state validation. The goal is to prevent unverified SYNs from reaching backend servers. SYN Proxies help protect legacy servers or offload filtering to the network edge, but introduce state, latency, and complexity on the intermediary device.

### 6.3. Comparing Defenses

| Measure | Location | Primary Effect | Limitation |
|---|---|---|---|
| SYN Cookie | Server TCP stack | Reduces state stored before final ACK | Does not stop bandwidth/CPU/upstream exhaustion; may constrain TCP options depending on implementation. |
| SYN Proxy | Firewall/load balancer | Validates handshakes at the edge before forwarding to backend | Intermediary must have sufficient capacity and proper configuration. |
| Rate limiting | Firewall, router, or edge | Caps rate/source/destination per policy | Overly tight limits can block legitimate clients during flash crowds or large NATs. |
| SYN backlog tuning | TCP stack | Absorbs more incomplete requests during bursts | Cannot handle sustained overload or saturated upstream links. |
| Accept-loop/worker tuning | Application | Drains completed queue faster | Does not directly fix SYN backlog exhaustion. |
| Upstream DDoS mitigation | ISP/scrubbing/CDN/edge | Filters before traffic reaches link/server | Requires infrastructure service and coordination; configuration must fit the service. |

These measures complement each other. A server configured with SYN Cookies can still become unreachable if the upstream link is saturated.

## 7. Queue Limits and Server Configuration

### 7.1. Increasing Backlog Can Help During Legitimate Bursts

If an application experiences legitimate connection bursts, increasing backlog within OS bounds can help absorb completed connections waiting for `accept()`. Increasing SYN backlog can help retain additional handshake requests in certain scenarios.

However, larger queues only buffer short-term spikes. If sustained arrival rates exceed processing speed, larger queues merely delay overflow and can increase client wait times.

### 7.2. Linux: Parameters to Distinguish

| Parameter | General Role |
|---|---|
| `net.ipv4.tcp_syncookies` | Enables/disables SYN Cookie mode per kernel support. |
| `net.ipv4.tcp_max_syn_backlog` | Limit associated with incomplete connection requests. |
| `net.core.somaxconn` | Upper bound for the backlog requested by applications via `listen()`. |
| `net.ipv4.tcp_synack_retries` | Number of SYN-ACK retries per kernel TCP policy. |
| `net.ipv4.tcp_abort_on_overflow` | Affects behavior when the accept queue overflows; understand thoroughly before changing. |

Parameter names and exact semantics can vary across kernel versions. Consult the documentation for your running kernel and test impacts before adjusting production.

### 7.3. Do Not Blindly Increase Every Limit

Increasing SYN backlog or accept backlog raises connection memory usage and holds state longer during stalls. If the root cause is an application failing to accept, saturated CPU, or an overwhelmed NIC, raising backlog may mask symptoms briefly without solving the cause.

Before altering configurations, identify which queue is filling, legitimate connection rate, handshake duration, accept rate, and CPU/memory headroom.

## 8. Diagnosing SYN Floods and Handshake Overload

### 8.1. Counting the SYN_RECV State

On Linux:

```bash
ss -ant state syn-recv
```

This lists TCP sockets in the `SYN_RECV` state. You can count lines or track them over time. An unusually high count is an indicator, yet does not alone prove an attack; high server load or client packet loss can also elevate this state.

Inspect listeners and queues:

```bash
ss -lnt
```

For Linux listeners, `Recv-Q` typically reflects completed connections awaiting `accept()`, while `Send-Q` displays the current effective max backlog. Exact display details depend on `ss`/kernel versions.

### 8.2. Tracking TCP Counters

```bash
nstat -az | grep -E 'Syncookies|ListenOverflows|ListenDrops|TCPReqQFull'
```

Useful counters depending on kernel include:

- `TcpExtSyncookiesSent`: Number of SYN Cookies sent.
- `TcpExtSyncookiesRecv`: Number of valid ACKs/cookies received and processed.
- `TcpExtSyncookiesFailed`: Number of failed cookie verifications.
- `TcpExtListenOverflows`: Recorded listen queue overflows.
- `TcpExtListenDrops`: Connection requests dropped related to the listen queue.
- `TcpExtTCPReqQFullDoCookies` or `TcpExtTCPReqQFullDrop`: Counters related to full request queues and cookie/drop actions on some kernels.

Not every kernel exposes all counters or identical names. Run `nstat -az` to see exact names on your system, record deltas, and correlate with application logs.

### 8.3. Capturing SYN and SYN-ACK

You can capture TCP headers on the server interface:

```bash
sudo tcpdump -ni eth0 'tcp[tcpflags] & (tcp-syn|tcp-ack) != 0'
```

Reference Wireshark filters:

```text
tcp.flags.syn == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.analysis.retransmission
```

Observe the ratio of incoming SYNs, outgoing SYN-ACKs, and returning final ACKs. A high volume of SYNs without completed handshakes must be cross-checked against source distribution, packet loss, asymmetric routing, firewalls, and legitimate clients.

### 8.4. Distinguishing Attacks from Flash Crowds

A flash crowd is a sudden spike in legitimate clients, such as during a service promotion or major event. It can also raise queue depths and CPU.

| Signal | Diagnostic Question |
|---|---|
| Many SYNs from diverse networks | Does this match a legitimate traffic surge or event? |
| SYNs rise while final ACKs drop | Is there return-path loss, firewall state issues, or sources failing to finish handshakes? |
| `SYN_RECV` rises and syncookie counters increase | Is the SYN backlog under pressure? What is the cookie verification ratio? |
| ListenOverflows rise while SYN_RECV stays low | Accept queue may be filling due to slow application accept(). |
| NIC/CPU/upstream link saturated | Could be a volumetric flood overwhelming processing before the TCP stack applies cookies. |
| Many requests from one NAT/proxy | Many legitimate users may share a source address; avoid simplistic per-IP blocking. |

### 8.5. Measuring Baselines and Deltas

Record SYNs/s, handshake completion rates, `SYN_RECV` counts, syncookie/listen counters, accept latency, CPU/softirq, NIC drops, and legitimate connection failure rates. Compare equivalent time intervals and save before/after checkpoints for changes.

Never rely on a single snapshot. Cumulative counters must be read as deltas; queue states change rapidly and can be missed in one-off checks.

## 9. Layered Defense

### 9.1. Enable and Verify SYN Cookies

On Linux, check configuration:

```bash
sysctl net.ipv4.tcp_syncookies
```

If system policy requires enabling it, apply changes through tested configuration management and change control processes. Never blindly tweak kernel parameters on production hosts; verify kernel version, workload, and baseline.

Once enabled, monitor `SyncookiesSent/Recv/Failed` counters alongside handshake completion rates. The goal is verifying protection activates when needed without degrading legitimate connectivity.

### 9.2. Rate Limiting at the Edge

Firewalls or edge providers can enforce rate limits and filtering by service, protocol, source, or traffic traits. Policies must account for large NATs/proxies, health checks, and flash crowds to avoid blocking legitimate users.

Overly tight rate limits on the server can trigger false positives when many users share one public IP. During volumetric attacks, upstream filtering or scrubbing services are typically more effective since packets already congest links before reaching the host.

### 9.3. SYN Proxy or Load Balancer

A firewall/load balancer can validate handshakes before forwarding connections to backends. The device must have adequate capacity for packet rates and state validation, proper timeout configurations, and must not become a new bottleneck.

Test compatibility with TCP options, Proxy Protocol, source address preservation, and health checks before rollout.

### 9.4. Optimize the Accept Path

If the accept queue fills due to a slow application, inspect:

- Does the listener call `accept()` consistently?
- Does the worker pool have enough capacity to take new connections?
- Is heavy synchronous work running before accepting the next connection?
- Are file descriptor or process/thread limits being hit?
- Is there excessive connection churn from clients reconnecting constantly?

A fast accept loop can accept new sockets and hand off processing to workers, though the worker queue must also be bounded to avoid simply shifting overload from the kernel to the application.

### 9.5. Upstream and Source Address Protection

If Internet bandwidth or edge routers are saturated, SYN Cookies on the server cannot recover packets dropped before arriving at the host. Coordinating with ISPs, CDNs, DDoS scrubbing, or cloud edges to filter upstream may be necessary.

Source address filtering on originating networks (BCP 38/84) helps curb spoofed traffic. Server operators should coordinate with network providers rather than expecting a host firewall alone to solve Internet-wide spoofing.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| SYN backlog and accept queue are the same | SYN backlog holds incomplete handshakes; accept queue holds completed connections waiting for the application. |
| Increasing `listen(backlog)` always stops SYN Floods | It primarily governs the completed queue; the SYN backlog has separate limits and mechanisms. |
| SYN Cookies stop all DDoS | Cookies reduce half-open state, yet do not prevent bandwidth, CPU, NIC, or upstream saturation. |
| SYN Cookies allocate connection state on SYN arrival | The core idea is deferring full state allocation until a valid cookie ACK returns. |
| Setting `tcp_syncookies=1` means cookies are always active | Enabling it does not mean counters always increment; SYN queue pressure is typically needed to trigger it. |
| High `SYN_RECV` guarantees a SYN Flood | It can result from legitimate bursts, packet loss, or slow servers; correlate multiple signals. |
| Syncookies fix a full accept queue | No. Post-handshake connections still need to be accepted by the application. |
| Unlimited backlog is always better | Huge queues consume resources and increase wait times; locate the bottleneck first. |
| Blocking every IP with high SYNs is safe | NAT/proxies can represent many legitimate clients; use context-aware policies and upstream telemetry. |
| SYN Proxy and SYN Cookie are identical | Cookies operate in the destination TCP stack; SYN Proxy validates handshakes at an intermediary. |

## 11. Incident Response Workflow

When a TCP service struggles to accept new connections, proceed in order:

1. Confirm scope: one listener or multiple services; one network zone or system-wide.
2. Check links, NIC drops, CPU/softirq, firewall/conntrack, and upstream bandwidth.
3. Count `SYN_RECV`, inspect `ss -lnt`, and identify whether SYN backlog or accept queue is under pressure.
4. Record deltas for `SyncookiesSent/Recv/Failed`, `ListenOverflows`, `ListenDrops`, and available counters.
5. Capture SYNs, SYN-ACKs, and final ACKs at the server or edge; inspect handshake completion rates and retransmissions.
6. Cross-check source distribution, asymmetric routing, packet loss, health checks, and legitimate traffic events.
7. If SYN backlog is exhausted, verify SYN Cookies/SYN Proxy and edge capacity; if accept queue is full, investigate the accept loop/workers.
8. If upstream is saturated, coordinate with ISP or DDoS mitigation services to filter before the host.
9. Apply one policy change at a time, record previous config, and re-measure legitimate connection rate, latency, and counters.
10. Post-incident, archive timelines, counter deltas, relevant captures, and verified fixes to update the runbook.

## 12. Self-Check

**Scenario 1:** The server receives SYN, sends SYN-ACK, and never receives the final ACK. What state may be held and why does it consume resources?

**Hint:** The server may hold the request in `SYN_RECV` waiting for the final ACK or retransmitting SYN-ACK. Each request consumes state/timers and queue resources.

**Scenario 2:** `SYN_RECV` is low, yet `ListenOverflows` rises and listener `Recv-Q` nears its limit. What should be investigated first?

**Hint:** The accept queue may be full because the application does not call `accept()` fast enough. Inspect the accept loop, workers, file descriptors, and connection processing times.

**Scenario 3:** `tcp_syncookies` is enabled, yet `SyncookiesSent` does not increment. Does that prove a misconfiguration?

**Hint:** No. The mechanism may only emit cookies when the SYN backlog experiences pressure/overflow. Check counters under load and consult documentation for your running kernel.

**Scenario 4:** SYN Cookies are active, yet clients still cannot connect because the upstream link is saturated. Why?

**Hint:** Cookies reduce half-open state at the TCP stack, but cannot recover packets dropped or bandwidth consumed before reaching the server. Upstream filtering/scrubbing is needed.

**Scenario 5:** There is a sudden spike in SYNs from one large public IP address. Should that IP be blocked immediately?

**Hint:** Insufficient evidence. The address could be a NAT/proxy serving many legitimate clients. Check handshake completion, traffic sources, event schedules, and rate-limit policies.

**Scenario 6:** `tcp_max_syn_backlog` was increased, yet connection errors persist and the application calls `accept()` very slowly. Why didn't the change solve the root cause?

**Hint:** That parameter relates to incomplete requests; slow application `accept()` fills the completed queue. Fix the accept path and worker capacity.

## Conclusion

SYN Floods pressure incomplete handshake state, whereas a full accept queue typically indicates the application is not picking up established connections fast enough. SYN Cookies use the ISN in SYN-ACK to validate the final ACK before creating full state, reducing SYN backlog exhaustion risk. They do not replace SYN Proxies, rate limiting, upstream DDoS mitigation, or a healthy accept loop. When investigating, separately measure `SYN_RECV`, accept queues, syncookie/listen counters, NIC/CPU, and handshake completion rates. Only tune backlogs or firewalls after pinpointing the exact queue and bottleneck, then validate via counter deltas and legitimate connectivity.
