# Evaluating TCP or UDP State Timeouts on Middleboxes

An API service responds normally when called continuously, yet the first call after 10 minutes of idleness frequently hits `connection reset` or a timeout. An immediate retry succeeds. Another system sends data over UDP/QUIC and occasionally gets no response after a fixed period of silence. Operators conclude "the server hung" or "the network dropped" and rush to raise application timeouts. Yet one cause to verify is that **a middlebox evicted the flow-tracking state (connection tracking / NAT mapping) while both endpoints still kept their own state**.

This lesson belongs to the **NAT and Conntrack** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to understand **TCP/UDP state timeouts** on NAT devices, firewalls, load balancers, and stateful appliances; distinguish idle timeouts from absolute lifetimes, application timeouts, packet loss, route changes, or resource exhaustion; and then use packet captures, state tables, stats, and bidirectional logs to locate the failure boundary. Core rule: **measure actual state and packet timestamps traversing the device before changing timers or security policies by guesswork**.

> **Illustrative data:** `10.10.1.20` is an example private IP; `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are documentation IP ranges. Time values and mappings below are **not default configurations of every device**. Only run measurements on authorized networks and services, and protect logs/pcaps containing sensitive metadata.

## 1. Distinguishing Endpoint Sockets from Middlebox State

A TCP connection can remain `ESTABLISHED` in both the client and server OS stacks while **the firewall/NAT in the middle has forgotten that flow**. Conversely, a device may still hold a conntrack entry for a flow the application already closed or can no longer process.

~~~mermaid
flowchart LR
    C["Client\n10.10.1.20:53000\nTCP ESTABLISHED"] --> F["NAT / Firewall\nConntrack table and timers"]
    F --> S["Server\n198.51.100.20:443\nTCP ESTABLISHED"]
    F -. "Idle timeout:\ndeletes mapping/state" .-> F
    C -. "Client socket unaware state is gone" .-> S
~~~

**Socket state** is managed by the TCP stack on each endpoint: `SYN_SENT`, `ESTABLISHED`, `CLOSE_WAIT`, `TIME_WAIT`, etc., depending on role and events. **Conntrack state** is managed by the middlebox based on **what it observes**; usually keyed by 5-tuple (source IP/port, destination IP/port, protocol), direction, routing domain or zone, and NAT translation. Some devices apply TCP-state-specific timeouts or proprietary heuristics.

| Object | What Information It Holds | What Can Cause Expiration / Closure |
| --- | --- | --- |
| **Client TCP socket** | Sequence/ACK, retransmissions, buffers, app usage | App close, TCP error, retransmission timeout, keepalive failure |
| **Server TCP socket** | The server's half of the TCP session | Server close, process restart, local resource limits |
| **Stateful firewall** | Which flows are permitted by state, which flow replies belong to | Idle timer, session close/teardown, unsynced failover, table full |
| **SNAT/DNAT gateway** | Pre/post-NAT IP:port mappings and flow state | UDP/TCP timers, reset, missing mapping, port allocation, conntrack eviction |
| **L4 load balancer** | Client/flow-to-backend mapping and connection state if tracked | Idle/lifetime limits, backend drain, policy, node failover |
| **L7 proxy** | HTTP/2/gRPC/WebSocket connection pools, upstream/downstream sockets | Idle/read timeouts, max connection age, request timeout, draining, app close |

Not every middlebox on a path performs NAT. A stateful firewall can **track connections without rewriting IP:ports**; an L7 load balancer can **terminate TCP and open a new connection**, rather than merely rewriting addresses. Before hunting for a "NAT timeout," determine the exact **hops the application actually traverses**.

## 2. How Is an SNAT Flow Mapped?

Example: internal client `10.10.1.20:53000` opens TCP to `198.51.100.20:443` through a NAT device with external IP `203.0.113.10`:

~~~text
Pre-SNAT packet (LAN):
  10.10.1.20:53000 -> 198.51.100.20:443   TCP

Post-SNAT packet (WAN):
  203.0.113.10:41000 -> 198.51.100.20:443 TCP

Reply before reverse translation (WAN):
  198.51.100.20:443 -> 203.0.113.10:41000 TCP

Reply after reverse translation (LAN):
  198.51.100.20:443 -> 10.10.1.20:53000   TCP
~~~

The mapping `10.10.1.20:53000 ↔ 203.0.113.10:41000` is illustrative; NAT may preserve the source port or alter it based on allocation algorithm, policy, and collisions. The state entry must let the device **distinguish this session from others** and route replies properly.

~~~mermaid
sequenceDiagram
    participant C as Client 10.10.1.20:53000
    participant N as NAT 203.0.113.10
    participant S as Server 198.51.100.20:443
    C->>N: SYN to 198.51.100.20:443
    Note over N: Create mapping 53000 -> 41000
    N->>S: SYN source 203.0.113.10:41000
    S-->>N: SYN-ACK to 203.0.113.10:41000
    N-->>C: SYN-ACK to 10.10.1.20:53000
    C->>S: TCP segments through NAT
    Note over C,S: Connection stays idle for a long time
    Note over N: Timer expires, state/mapping deleted
    C->>N: DATA on old TCP socket
    Note over N: No valid state remains: drop/reject or handle per policy
~~~

In some implementations, packets from an old TCP session **can be picked up and recreate state**; in others, they are dropped, rejected, or routed to an invalid-packet rule. Therefore, **you cannot assume every conntrack expiration produces a TCP RST**. Inspect actual device behavior, state-validation policy, NAT mappings, and the first packet sent after idle.

### What Happens Once State Disappears?

- **At the client:** writing to the old socket may initially succeed at the API layer, then wait for ACK, retransmit, and time out; occasionally a TCP RST arrives if some node injects resets.
- **At the gateway:** packets enter without finding prior state; they may be marked invalid, get an incompatible new mapping, be rejected, or simply not be forwarded, depending on product/config.
- **At the server:** it may see no data from the post-idle send, or see packets with a different tuple/mapping and reject them because they do not belong to the held session.
- **On retry:** a **new TCP connection with a fresh SYN** can establish new state and succeed, making "first attempt after idle fails, second succeeds" a **suggestive symptom**, not standalone proof of a NAT timer.

## 3. Idle Timeout, Absolute Lifetime, and Resource-Driven Cleanup

**Idle timeout** is the period without **traffic qualifying to refresh the device's timer**. On many devices, bidirectional data on the flow refreshes the timer; however, never assume **every** packet (payloadless ACKs, TCP keepalives, ICMP, packets marked invalid, or one-way traffic) resets every timer on every product.

**Maximum connection lifetime / absolute timeout** is a cap measured from when the connection or state was created, **capable of expiring even under continuous traffic**. **State-table pressure cleanup (eviction)** removes or blocks state when the table nears capacity, exceeds quotas, or triggers defensive policies.

| Phenomenon | Timing Signal in Data | Distinguishing Measurement |
| --- | --- | --- |
| **Idle timeout** | Failures occur after a nearly constant quiet interval since the last valid byte/packet | Record gateway `last_seen`/remaining timeout and packet timestamps across both interfaces |
| **Absolute lifetime** | Failures occur after a nearly constant connection age even with active traffic | Compare `created_at` → `expired_at`, traffic during the interval, and max-age policy |
| **Conntrack table pressure/eviction** | Failures rise under high connection/flow volume, not only after idle | `count/max`, `insert_failed`/`drop`/`early_drop`, quotas, CPU/memory |
| **NAT port exhaustion** | New flow creation fails during concurrent bursts, especially to one target | Port allocation/translation counters, create-session errors, source-port reuse |
| **Failover missing state sync** | Many live flows break simultaneously when HA switches nodes | HA events, pre/post-failover paths, state tables, and replication |
| **Server/proxy idle close** | Endpoint/proxy sends FIN/Close/GOAWAY at its own threshold | Direction of FIN/RST, app/proxy logs, session pools |
| **Network loss/routing asymmetry** | Retransmissions, forward/return paths hit different devices, incomplete state | Bidirectional captures, routes/ECMP/PBR, firewall session tables |

**Important:** a timeout clustering near 60 seconds could reflect a client timeout, proxy idle timeout, load balancer idle timeout, NAT timeout, or app watchdog. A **round number alone** never identifies the culprit component.

### Measuring the Three Key Timestamps

~~~text
T0: Flow created on the gateway
T1: Last packet the gateway considered eligible to refresh the timer
T2: Entry expired/deleted or post-idle packet dropped

Lifetime = T2 - T0
Idle     = T2 - T1
~~~

If deletion events are unavailable, take **read-only snapshots** of the conntrack table at short intervals to observe whether **remaining timeout** counts down or refreshes on packets. Never delete state in production to "prove" a hypothesis; doing so cuts live flows and can cause data loss.

## 4. TCP Stateful Timeouts: `ESTABLISHED` Does Not Mean Data Is Flowing

TCP moves through multiple lifecycle states. Stateful firewalls and conntrack typically assign different timeouts by state and protocol event. State names in **kernel conntrack** and **endpoint TCP sockets** can look identical while referring to different structures.

| TCP Phase | Observed at Packet Level | Meaning for Timer Diagnostics |
| --- | --- | --- |
| **SYN_SENT / SYN_RECV** | SYN, SYN-ACK, handshake incomplete | State often uses a shorter timeout than established; missing SYN-ACK is not an established-idle bug |
| **ESTABLISHED** | 3-way handshake complete, data/ACKs pass | Can stay idle for long periods; timers vary by product across firewall/NAT/LB |
| **FIN_WAIT / CLOSE_WAIT / LAST_ACK** | One or both endpoints initiated close via FIN | Cleanup timers post-close; do not equate with idle timeout of active apps |
| **TIME_WAIT / CLOSE** | Connection near or past close/reset | Entries may linger briefly; do not treat lingering entries as active app connections |
| **TCP reset / invalid packets** | RST, out-of-window, state mismatch | Can force rapid cleanup or drops; inspect sequence/ACK and policy |

Inside an HTTP/2 or WebSocket connection, the application may **send zero bytes for minutes**, while TCP on both ends remains `ESTABLISHED`. A stateful firewall may drop state due to inactivity; the next event or first keepalive then exposes the failure. With HTTP/gRPC **connection pools**, the library may reuse an old socket and fail only on the **first post-idle request**, while a retry opening a fresh socket succeeds.

### TCP Keepalive vs. Application Heartbeats

- **TCP keepalive:** probes sent by the TCP stack when `SO_KEEPALIVE` is enabled and the socket stays idle per OS settings. Many OS defaults are far longer than middlebox timeouts, or apps may leave keepalive off.
- **HTTP/2 PING:** an HTTP/2 connection-level frame commonly used in gRPC/HTTP2 keepalive; endpoints/proxies may rate-limit frequency and send `GOAWAY` if pings are too aggressive.
- **WebSocket Ping/Pong:** WebSocket-layer control frames that can verify peer liveness and generate traffic through supporting proxies.
- **Application heartbeat:** small explicit request/message designed to confirm the event loop/handler still responds.

A heartbeat prevents NAT timeout only if **packets actually traverse the device and its policy counts them as timer-refreshing activity**. If traffic flows only between client and reverse proxy while the threatened state is **proxy → backend**, downstream heartbeats may never touch the upstream segment. Likewise, TCP keepalives can keep a NAT mapping alive yet **cannot** prevent absolute max connection age or app read/write hangs.

## 5. UDP: No TCP Handshake, Yet NAT Mapping/State Still Exists

UDP transmits independent datagrams with no SYN/SYN-ACK or FIN. Nevertheless, NAT/firewalls generally must remember the IP/port translation of a **UDP flow** to deliver replies along the right path.

~~~text
Client                 SNAT Gateway                 UDP Service
10.10.1.20:54000       203.0.113.10:42000           198.51.100.20:443

T=0s     UDP datagram  --------->  create mapping --->   receives datagram
T=0.1s   receives reply <--------- reverse NAT   <---    UDP reply
T=...    No datagram eligible to refresh timer
T=120s   Gateway deletes hypothetical mapping
T=140s   Server uses old mapping/address ------->        may be dropped
~~~

**A UDP timeout does not mean a "UDP connection" formally closed.** It is the timeout of **device-tracked state**, not a UDP teardown. Devices may apply different timers for:

- **One-way flows:** no reply seen yet from the peer; Linux conntrack may display `[UNREPLIED]`.
- **Replied flows:** may be promoted to a UDP "stream" tier with a longer timer; `[ASSURED]` is an implementation-specific conntrack tag, not confirmation of application success.
- **Specific protocols/ports:** DNS, VoIP, VPN, QUIC, or other protocols may receive custom NAT/firewall policies, dynamic pinholes, or helpers/ALGs.

Never take a number from `nf_conntrack_udp_timeout` and declare **all** UDP flows on all devices expire in that exact number of seconds: timers can be reconfigured, vary by state, be managed by flow/hardware offload, or follow provider policy.

### QUIC and NAT Rebinding

**QUIC runs over UDP** yet includes its own handshake, ACKs, connection IDs, and loss detection/recovery. When a NAT mapping changes, the **external IP:port can shift** while the logical QUIC connection persists. If both client and server support appropriate path validation/connection migration, QUIC **may** continue on the new path.

However:

- Not every QUIC application allows migration/rebinding in all scenarios.
- Replies sent to an **expired old mapping** may be dropped before the peer detects the new path.
- Packet captures may show a changed source port and look like a "new connection"; cross-check QUIC Connection IDs and endpoint telemetry/decrypted logs when authorized.
- HTTP/3 over UDP/443 succeeds or fails differently from HTTP/2 over TCP/443; results on one transport **do not substitute** for the other.

With DNS/UDP, a query receiving no reply after idle could also reflect an unresponsive resolver, DNS policy, UDP fragmentation/path MTU, or blocked ICMP. Conclude NAT mapping timeout only with state/packet evidence at the middlebox—**not from a single DNS timeout**.

## 6. Conntrack Table: Reading State and Remaining Timeout

On a Linux gateway using **netfilter conntrack**, `conntrack-tools` lets you inspect active entries. This is the **state table of the host/namespace where you run the command**, not the whole network. Hardware firewalls, cloud NAT, L4 LBs, or flow-offload devices may behave differently.

~~~bash
# Current configuration values and conntrack usage:
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# Linux TCP/UDP timeouts if supported by kernel/modules:
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_tcp_timeout_syn_sent
sysctl net.netfilter.nf_conntrack_tcp_timeout_time_wait
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream

# Error/drop/table-full statistics when authorized:
sudo conntrack -S
~~~

**Do not treat common numbers from online docs as "guaranteed defaults" on the device under test.** Sysctl names and availability depend on kernel and modules; per-zone/per-flow policies, helpers, flow offload, or HA appliances may differ. Low `nf_conntrack_count` in one snapshot does not rule out saturation during the incident; examine time series and counters like `insert_failed`, `drop`, and `early_drop` if present.

### 6.1. Query Only the Flow Under Investigation

~~~bash
# Filter by TCP original direction:
sudo conntrack -L -p tcp \
  --orig-src 10.10.1.20 --orig-dst 198.51.100.20

# Filter UDP flows by the same principle:
sudo conntrack -L -p udp \
  --orig-src 10.10.1.20 --orig-dst 198.51.100.20

# Inspect ruleset if authorized and within approved scope:
sudo nft list ruleset
~~~

`conntrack -L` or `nft list ruleset` can produce huge output, consume resources, or expose configuration details. Filter by address and port and only within authorized diagnostic windows. If no entry appears, check **network namespace, conntrack zone, VRF, real interface, and flow offload** before concluding the gateway deleted it.

A hypothetical, abbreviated TCP entry for illustration:

~~~text
tcp 6 295 ESTABLISHED
  src=10.10.1.20 dst=198.51.100.20 sport=53000 dport=443
  src=198.51.100.20 dst=203.0.113.10 sport=443 dport=41000
  [ASSURED] mark=0 use=1
~~~

- **`tcp 6`** denotes TCP's IP protocol number 6.
- **`295`** is the remaining timer value for the entry **in this example**, not connection age or RTT.
- **`ESTABLISHED`** is conntrack's observed TCP state, not proof the application is reading/writing.
- The two tuples generally describe **original and reply directions**, with different addresses/ports post-NAT.
- **`[ASSURED]`** is a tracking-state tag, not confirmation data reached the handler or committed to a DB.

### 6.2. Observing Countdown and Refresh

~~~text
T=00s   TCP ESTABLISHED remaining=300s
T=10s   TCP ESTABLISHED remaining=290s
T=20s   TCP ESTABLISHED remaining=280s
T=25s   A valid TCP packet traverses the gateway
T=26s   TCP ESTABLISHED remaining=300s
T=...   No further timer-refreshing packets
T=...   Entry deleted, or no longer found
~~~

A countdown followed by a reset upward on traffic indicates an **activity-based timer**; however, disappearance could stem from FIN/RST, manual deletion, absolute lifetime expiration, failover, or memory pressure. On offloaded gateways, kernel timers may lag or represent only part of the dataplane. Always cross-check actual packets at **ingress and egress**.

### 6.3. Conntrack Events: NEW / UPDATE / DESTROY

~~~bash
# Bound the monitoring window; busy gateways can still emit high event volume.
sudo timeout 10s conntrack -E -p udp
~~~

Where supported, `NEW`, `UPDATE`, and `DESTROY` log entry lifecycle timestamps. **`DESTROY` alone does not state why the entry was removed**; correlate timers and logs/policies at the same timestamp. If netlink buffers overflow, privileges are insufficient, or flows are offloaded, events may be missing. **Never** run `conntrack -F` or `conntrack -D` in production to test: those destroy live sessions and can disrupt real transactions.

## 7. Pre- and Post-NAT Captures: Finding Where Packets Stop Being Forwarded

For the SNAT example `10.10.1.20:53000` via `203.0.113.10:41000` to `198.51.100.20:443`, pick matching capture points:

| Point | Expected Tuple | Question |
| --- | --- | --- |
| Client and NAT LAN ingress | `10.10.1.20:53000 → 198.51.100.20:443` | Did the client actually transmit on the old socket? |
| NAT WAN egress | `203.0.113.10:41000 → 198.51.100.20:443` | Is the gateway still forwarding with the right mapping? |
| Server ingress | `203.0.113.10:41000 → 198.51.100.20:443` | Did the server receive it and send a response? |
| NAT WAN ingress | `198.51.100.20:443 → 203.0.113.10:41000` | Did the reply reach the gateway? |
| NAT LAN egress | `198.51.100.20:443 → 10.10.1.20:53000` | Are reverse NAT and routing back to the client intact? |

~~~bash
# Check IPs and routes before picking interfaces:
ip -br address
ip route get 198.51.100.20

# Replace LAN_IF and WAN_IF with actual interfaces within authorized scope:
sudo tcpdump -ni LAN_IF -s 160 -c 150 \
  'host 10.10.1.20 and host 198.51.100.20 and tcp port 443'

sudo tcpdump -ni WAN_IF -s 160 -c 150 \
  'host 203.0.113.10 and host 198.51.100.20 and tcp port 443'
~~~

For UDP, change the filter to `udp` and the actual port. For QUIC, supplement with CID observations from tools/protocol logs where authorized; external source ports may change on NAT rebinding. Across NAT, **do not filter on the same source IP on both LAN and WAN**. Correlate TCP sequence/ACK numbers, timestamps, and IP/port translations per direction to track the exact flow.

Hypothetical event sequence:

~~~text
00:00   NAT creates mapping; TCP SYN/SYN-ACK/ACK succeed.
00:30   Last DATA/ACK crosses both LAN and WAN.
05:31   Gateway logs session aged-out; conntrack entry gone.
05:40   Client sends TCP DATA on old socket; seen in LAN capture.
05:40   WAN capture sees no DATA; firewall logs drop for same tuple/timestamp.
05:45   Client opens fresh TCP SYN; NAT creates new state and request succeeds.
~~~

This sequence is **strong evidence** that gateway state expired and blocked forwarding on the old socket. However, **merely seeing no packet in the WAN capture does not prove NAT dropped it**: the filter might be wrong, offload might bypass kernel capture, traffic might use another interface, or a fresh flow used another source port. Verify with logs/counters and confirm capture points.

### Who Closed the Connection First?

| Fact | Initial Explanatory Direction |
| --- | --- |
| Server sent FIN, client received FIN | Server/app/LB initiated close; not automatically a NAT idle timeout |
| Proxy sent FIN/RST, logged idle timeout | Proxy/L7 policy may have decided to close |
| Client sent FIN/RST first | Client SDK or connection pool proactively tore it down |
| No FIN/RST, DATA retransmits without ACK | Suspect blackhole/state drop/route/return path; measure across hops |
| Response appears on WAN but not LAN | Check reverse NAT, ACLs, state, return route |
| External port changes while app keeps old flow | Check NAT remapping/rebinding and application state |

TCP `RST`, HTTP/2 `RST_STREAM`, and WebSocket Close frames are **mechanisms at different layers**. Middleboxes sometimes spoof the endpoint's source IP when emitting TCP RST, so the RST's source IP **alone does not** assign blame to the server vs. firewall; inspect logs and per-interface captures.

## 8. Checking Endpoints: An Open Socket Does Not Mean NAT Still Has State

### 8.1. Linux: TCP/UDP Sockets and Kernel Timers

On the actual client or server, inside the application's network namespace:

~~~bash
# Established TCP connections and process/socket details:
ss -tnpi

# Inspect TCP socket timers and endpoints:
ss -tno

# Inspect UDP sockets, processes, and bound addresses:
ss -uanp

# Check interface errors/drops if suspecting link issues:
ip -s link show

# Read OS-level TCP keepalive settings if applicable:
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

These commands **do not read the NAT table on another gateway**. `ss` can show `ESTABLISHED` while firewall conntrack already expired. The three `tcp_keepalive_*` sysctls only show system defaults; an app may **not have enabled `SO_KEEPALIVE`** or may override socket options. `ss -tno` can reveal keepalive/retransmission timers if exposed by the TCP stack.

A TCP keepalive probe sent per socket options does not guarantee middleboxes refresh all timers; capture to verify packets cross the gateway and policy actually refreshes state. `TCP_USER_TIMEOUT` on supporting stacks controls how long unACKed data waits before failing the socket, which **differs** from NAT state timeout and does not keep NAT mappings alive.

### 8.2. Windows: Separating New TCP Probes from Old Sockets

~~~powershell
# Currently established connections on the local machine:
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess

# Local UDP endpoints; not the gateway's NAT table:
Get-NetUDPEndpoint |
  Select-Object LocalAddress,LocalPort,OwningProcess

# A fresh TCP probe to the service port:
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection` opens a fresh TCP probe, so its success **does not rule out** stale sockets in a pool after NAT timeout. `Get-NetUDPEndpoint` shows only host endpoints, not whether the peer received datagrams or NAT state remains. If the middlebox is a firewall, Windows NAT, or cloud gateway, inspect **that product's session table and logs** rather than expecting PowerShell on the client to see remote conntrack.

### 8.3. Application and Connection Pool Logs

Post-idle incident reports should include:

- **Connection generation ID**, when the socket opened, and when it was reused.
- **Actual** local IP:port and remote IP:port; if behind a proxy, tuple for each hop.
- Last successful send/receive timestamp and idle duration prior to the failed request.
- Send outcome, TCP retransmissions/timeouts/resets, and verbatim SDK exception.
- Retry attempts, whether a **new socket** opened or the old one was reused, business outcome, and request ID.
- Client deadlines/connection timeouts, server/proxy idle policies, NAT logs, and when state disappeared.

Hypothetical example:

~~~text
09:00:00  pool_conn=42 connect OK local=10.10.1.20:53000
09:00:30  pool_conn=42 response OK; last_io=09:00:30
09:05:40  pool_conn=42 reused_after_idle=310s; write() accepted
09:05:45  pool_conn=42 response timeout; server log shows no new request
09:05:46  pool_conn=43 NEW TCP SYN; policy retry succeeded
~~~

These logs only establish a **suspect stale-connection pattern**; they do not yet prove a NAT timer. When the gateway also logs session aged-out at 09:05:31 and drops matching the tuple at 09:05:40, the conclusion becomes much stronger. If the firewall still forwarded normally while the handler stalled on a queue/GC/DB lock, pivot the investigation to the application.

## 9. Designing an Idle-Timeout Reproduction Test

The goal is to compare an **old flow** against a **new flow** while observing NAT state, not merely firing isolated requests.

| Test | Held Constant | Varied | What Can Be Concluded |
| --- | --- | --- | --- |
| **A — Continuous traffic** | Host, endpoint, session if preserved | Steady data/heartbeats | If no failure, inactivity is a hypothesis; exact timer still unknown |
| **B — Idle then reuse** | Same established socket | Wait X seconds quietly, then send | If first post-idle call fails, check state and packets on both sides of NAT |
| **C — Open fresh socket after idle** | Client, target, auth | New TCP SYN / UDP flow | New socket works while old fails suggests stale mapping/pool |
| **D — Alternate network path** | Method/payload, app behavior | LAN/VPN/WAN, gateway/node | Isolates NAT/firewall differences, provided DNS/real IP are verified |
| **E — Approved heartbeat** | Same flow/path and load | Activity at explicit cadence | Tests whether gateway timer refreshes when heartbeat traverses it |
| **F — State load check** | Protocol, endpoint | Flow count within allowed test bounds | Checks conntrack count, drops, port exhaustion; avoid prod load tests |

**You cannot reproduce connection pooling by running separate `curl` processes and assuming they share a TCP socket.** Each process maintains its own pool. Use the real app, a client SDK with keep-alive pooling, or an authorized harness capable of holding one socket across idle periods; document client auto-retries because they can hide first-attempt failures.

When suspecting ~5-minute timers, you might test **2, 4, 6, and 8 minutes** with the same client/endpoint/load, checking conntrack timers after each interval with full timestamps. These intervals are **illustrative test designs**, not recommended configurations. Avoid overly aggressive heartbeats that trigger rate limits or unnecessary load.

### Measure Precisely What Counts as "Activity"

If a server still sends HTTP/2 PINGs yet the middlebox deletes state, check:

1. Do the frames/packets actually cross the **exact** NAT connection and interface in question?
2. Does the device recognize that packet as a **state refresh**, or filter/rate-limit it?
3. Does a proxy maintain **two independent TCP sessions** where pings run on only one?
4. Is this an **absolute maximum lifetime** or HA cleanup that packets cannot extend?
5. Does the gateway timer apply to **UDP flows** while testing measured TCP/443, or vice versa?

Never use an app log saying "heartbeat sent" as proof the gateway saw it; confirm actual packets and remaining state/timeout.

## 10. Causes Commonly Misdiagnosed as NAT Idle Timeout

### 10.1. Asymmetric Routing or Missing State on One Firewall

~~~text
Client -> FW-A -> Server  (SYN and outbound data)
Server -> FW-B -> Client  (SYN-ACK or return data)
~~~

If FW-B is a stateful firewall that never saw the session created on FW-A and the two do not sync state, returning packets may be dropped as `INVALID` or `no session` even though **FW-A's timer has not expired**. After ECMP/PBR/route shifts or HA failovers, this can start abruptly. Use bidirectional captures, state tables on both FW-A and FW-B, routing tables, and failover logs to separate **state never created on return path** from **state created then aged out**.

### 10.2. NAT Port Exhaustion and Conntrack Table Exhaustion

Two distinct issues:

- **NAT source-port exhaustion:** the gateway lacks suitable external IP:ports to create new mappings within a constrained scope, such as many concurrent clients hitting the same server/port. Inspect mapping allocation failures, source port ranges, external IP pools, and conntrack/NAT logs.
- **Conntrack table exhaustion:** state count nears or exceeds limit; kernel/appliance rejects new states, raising `drop`/`insert_failed` or evicting entries per policy. Inspect `count/max` peaks, flow create/delete rates, timeout policies, and burst sources.

Both mainly affect **new connections**, whereas failures of an existing connection strictly after idleness point elsewhere. Still, memory pressure can **evict older states**, mimicking age-out symptoms; check counters and logs to tell them apart.

### 10.3. NAT Mapping Timeout Differs from NAT Filtering Timeout

A NAT device can enforce separate **mapping** (address/port translation) and **filtering** (which reply sources are allowed inbound) logic per endpoint/address. Two devices may keep an external mapping alive yet restrict which remote IPs/ports may respond to it. Never look at a surviving mapping entry and conclude **any** peer can send packets to that external port.

If a server changes IP/port due to load balancing, post-idle replies may be filtered as no longer matching an allowed peer while the mapping itself has not expired. QUIC migration/rebinding and multi-peer UDP workloads easily expose this distinction.

### 10.4. DNS, TLS, Proxy, or Server Self-Closing Sessions

- **DNS:** new destination IP differs from the old socket's IP after DNS/CDN rotation; retries succeed by reaching another node, unrelated to NAT timers.
- **TLS/HTTP:** cert, SNI, ALPN, or application deadlines can fail even when TCP and NAT state are healthy.
- **HTTP/2/gRPC:** a `GOAWAY` from server draining or `RST_STREAM` from an internal timeout **does not** mean NAT deleted the mapping.
- **WebSocket/SSE:** proxies enforce read/stream timeouts or max durations; heartbeats only help if real bytes cross the idle-counting hop.
- **Server socket:** app restarts, load balancer reloads, and endpoint TCP keepalives/timeouts also terminate old connections.

The key differentiators are **who closed first, which packet failed to reach the next hop, and whether the state entry existed at that moment**.

## 11. Seven Evidence-Based Diagnostic Scenarios

### Case A — TCP Connection Pool: First Request After Idle Consistently Fails

**Hypothetical observation:** a Java client uses an HTTP/2/TCP connection pool. After ~6 minutes with no requests, the SDK reuses a socket and reports `UNAVAILABLE` or socket timeout. Retrying on a new TCP connection succeeds.

**Supporting evidence:** gateway logged the `ESTABLISHED` mapping aged-out after 300s idle; DATA on the old socket appears on LAN but not WAN, with drop logs matching the tuple; SYN on the new connection forwards and the server replies.

**Interpretation:** matches **stale pooled TCP connection caused by middlebox state timeout**. Review SDK reuse/reconnect policies, whether keepalive hits the right hop, idle intervals, and gateway policy. Before retrying a write RPC, verify **idempotency and side effects**: not receiving a response does not guarantee the server never executed it.

**What not to do:** blindly raise gRPC deadlines or reset firewalls without knowing whether mappings expire by design or fault. Simply lengthening timers shifts pressure into higher concurrency, holding more entries and consuming resources.

### Case B — UDP Telemetry Replies Intermittently Fail After Silence

**Hypothetical observation:** an IoT device sends UDP telemetry and awaits an app-level ACK. Initial send gets an ACK; after 90 seconds of silence, the server sends a datagram to the old external tuple, yet NAT deleted the mapping at 60 seconds. The device never sees the late ACK.

**Evidence:** server capture shows the UDP response sent to `203.0.113.10:42000`; NAT WAN ingress sees the datagram, LAN egress does not, and conntrack lookup shows no state; opening a new flow from the client restores replies.

**Interpretation:** the old UDP mapping did not survive until the server replied. Design the **real exchange cadence, retry/request-response mechanism, mapping lifetime, and application expectations** rather than assuming UDP holds connections like TCP. A UDP heartbeat can sustain a mapping if it crosses the gateway under refresh policy, yet may not suffice if the server enforces an absolute timeout or separate app state.

### Case C — QUIC/HTTP/3 Changes Source Port on NAT Rebinding

**Hypothetical observation:** an active QUIC connection on UDP/443 experiences Wi-Fi roaming or NAT state expiry; the external UDP port shifts from `42000` to `43000`. HTTP/3 stalls briefly, then recovers.

**Evidence needed:** pre/post-NAT packet captures recording the changed tuple; endpoint QUIC logs showing Connection ID, path validation, and migration/rebinding events; TCP/HTTP2 probe as a cross-transport control.

**Interpretation:** a source-port change can represent **NAT rebinding**. QUIC may recover if endpoints/path validation/application allow it, though continuity is not guaranteed for all QUIC connections. If the server only replies to the old mapping or a firewall filters the new peer, inspect NAT policy and path validation rather than just raising HTTP timeouts.

### Case D — WebSocket Drops at Exactly One Hour Despite Steady Ping/Pong

**Hypothetical observation:** client sends WebSocket Ping/Pong every 30 seconds; captures confirm they cross the gateway and refresh conntrack timers. Yet every connection drops ~3,600 seconds after creation; the load balancer logs `max connection duration`.

**Interpretation:** this is an **absolute lifetime**, not idle aging. Increasing heartbeat frequency cannot override a max-age cap. Remediation involves **graceful reconnect**, jittered backoff, subscription/state recovery, and reviewing LB policy with approval; track missed or duplicate events across reconnects.

### Case E — Thousands of New Connections Fail Simultaneously

**Hypothetical observation:** during peak load, gateway flows climb near `nf_conntrack_max` and `insert_failed`/`drop` rise; new connections time out while several older flows proceed normally. As load drops, new connections succeed.

**Interpretation:** evidence leans toward **table pressure** or quotas rather than idle timeout of a single stable flow. Check flow creation rate, concurrent sessions, applied timeouts, NAT port allocations, and resource pressure. Never just bump `nf_conntrack_max`: evaluate RAM, hash tables, hardware limits, anomalous traffic, and multi-service impact.

### Case F — Live Flows Break Immediately After HA Failover

**Hypothetical observation:** redundant firewalls swap roles. Client and server still hold TCP sockets, but the new active unit lacks matching state or return traffic hits another node. Many long-lived connections get RST or go silent right at failover.

**Interpretation:** verify **HA state synchronization, bidirectional routing, NAT ownership, and invalid-state policy**. This pattern does not indicate short timers: events cluster around the failover timestamp. New connections through the new active work because fresh state is created—mimicking stale pooled connections but with a different root cause.

### Case G — UDP DNS Queries Time Out While TCP DNS Responds

**Hypothetical observation:** `dig` to a resolver on UDP/53 times out after idleness; `dig +tcp` to the same resolver succeeds, and new TCP SYNs work. No gateway capture exists yet.

**Interpretation:** this only shows a **protocol difference**. Candidates include UDP NAT mappings, firewall policy, DNS listeners, rate limiting, ICMP/PMTU, or return paths. Capture UDP queries/responses at client, gateway, and resolver, checking RCODE/responses before blaming NAT. `NXDOMAIN` or `SERVFAIL` is a **structured DNS response**, not a UDP transport timeout.

## 12. Decision Tree: Locating Where State Expired

~~~mermaid
flowchart TD
    A["App reports timeout/reset after idle interval"] --> B["Record 5-tuple/flow, timestamp, TCP or UDP"]
    B --> C{"Did socket/app actually send packet after idle?"}
    C -- "No" --> D["Check app scheduler, pool, DNS, proxy, local firewall"]
    C -- "Yes" --> E["Capture ingress/egress at stateful device"]
    E --> F{"Packet entered without exiting?"}
    F -- "Yes" --> G["Read conntrack entry/timer, drop reason, NAT mapping"]
    G --> H{"State age-out matches timestamp and tuple?"}
    H -- "Yes" --> I["Distinguish idle / absolute age / eviction / HA"]
    H -- "No" --> J["Check ACL, invalid state, routing, port/quota, offload"]
    F -- "No" --> K["Check server receipt/reply and return path"]
    K --> L["Check NAT reverse translation, TCP seq/ACK, app timeout"]
    D --> M["Design controlled comparison test"]
    I --> M
    J --> M
    L --> M
    M --> N["Apply approved fix and verify bidirectional live traffic"]
~~~

Minimum workflow:

1. **Lock down the flow:** hostname, actual A/AAAA, source/dest IPs, source/dest ports, TCP/UDP protocol, network namespace, proxy, VRF, zone, and stateful devices traversed.
2. **Measure the behavior:** flow creation timestamp, last responded packet, idle duration, error event, and retry timestamp. Keep **client timeouts** distinct from **conntrack timers**.
3. **Check endpoints:** did the client send a request on the old socket; did the server receive/send; where are actual TCP FIN/RST/ACK or UDP responses?
4. **Read middlebox state:** entry presence, NAT tuples, remaining timeout, TCP/UDP state, counters/drop reasons, aged-out logs, and HA/routing change timestamps.
5. **Compare both sides of the gateway:** which interface receives packets, which interface transmits, how tuples change, and does return traffic enter without exiting?
6. **Distinguish mechanisms:** idle timeout, max lifetime, memory pressure, NAT port exhaustion, failover, asymmetric routing, proxy timeout, or app/DB stalls.
7. **Control one variable at a time:** reuse the same socket after idle, open a new socket, add a policy-compliant heartbeat, compare the flow on an alternate path.
8. **Change config only after evidence**, monitor state load and recovery, and ensure retries do not trigger duplicate side effects.

## 13. Choosing Fixes Without Compromising Network Safety

| Once Proven | Remediation Direction to Consider | Risks to Evaluate |
| --- | --- | --- |
| TCP socket pool goes stale after idle | Validate sockets before reuse, recycle early, TCP keepalive or app heartbeat **traversing the right hop** | Reconnect overhead, connection churn, gateway load, keepalive not reaching upstream |
| UDP mapping expires before valid response | Adjust send/receive cadence, per-flow timeout, or protocol refresh/retry logic | Higher load, reduced NAT scaling, UDP filtering rules |
| LB enforces max connection lifetime | Graceful reconnect, resume tokens/cursors, jitter to avoid reconnect storms | Lost/duplicate data, synchronized reconnect spikes |
| Conntrack nearly full | Fix flow leaks/bursts, review timeouts, resource allocation, capacity planning | Growing table beyond RAM/CPU; evictions impacting other services |
| NAT source port pool exhausted | Reduce concurrent mappings, adjust IP pool, curb connection churn | Infrastructure impact; does not resolve table-size pressure |
| HA lacks state sync | Check replication and session ownership, symmetric routes, or matching design | Route changes can affect broad traffic |
| Proxy closes upstream | Align timeouts/heartbeats across client–proxy–backend, check connection pools | Raising timeouts can hold thousands of hanging sockets/streams |
| App stops reading or server closes | Investigate queues, CPU/GC, DB, deploys, and shutdown sequence | Tuning NAT timers has no effect on app-level causes |

A **longer timeout** can raise session counts and memory, creating exhaustion risk; a **shorter heartbeat** can increase traffic, CPU, or trigger gateway rate limits. Never disable stateful inspection or open public ACLs just to keep an undiagnosed session alive. For operations with side effects, retries need **idempotency keys**, transaction checks, or an API-owner-approved retry policy.

### Post-Change Verification Criteria

- **Existing** flows survive the idle duration that previously failed, or the client detects stale connections and reconnects **cleanly** without dropping transactions.
- Post-idle packets traverse outbound and return paths with valid NAT translations; timers/entries and counters behave as expected.
- No notable `insert_failed`/`drop`, NAT port allocation failures, reconnect storms, or abnormal CPU/RAM spikes appear.
- For UDP/QUIC, application replies, session migration, or retry logic succeed—not merely local `sendto()`.
- HTTP/TLS/gRPC/WebSocket/SSE and **business outcomes** succeed without unintended duplicate writes or lost events.

## 14. Self-Assessment Exercises and Answers

| Scenario | Question | Evidence-Based Answer |
| --- | --- | --- |
| Client and server both `ESTABLISHED`, gateway has no entry | Is the connection guaranteed usable? | **No**; endpoint state differs from conntrack; capture when sending on the old socket |
| `conntrack -L` shows `295 ESTABLISHED` | Is 295 the connection age? | **No**; it is typically the remaining timer value |
| A UDP entry shows `[UNREPLIED]` | Proof the server rejected it? | **No**; it only indicates tracking has not observed a matching reply |
| A UDP entry shows `[ASSURED]` | Did the app process the request OK? | **No**; it is a conntrack tag, distinct from app responses |
| Old flow fails after idle, fresh SYN succeeds | Is NAT timeout proven? | **Not yet**; connection pooling, app/proxy closes, routes, and HA remain candidates |
| Steady traffic, yet connections close at exactly 60 minutes | What to suspect? | **Absolute lifetime**, deployment drains, or equivalent policy |
| `conntrack_count` is low after the incident | Does that rule out prior saturation? | **No**; you need time series and peak counters |
| `insert_failed` climbs while thousands of new connections fail | What to check? | Table/quota pressure, flow creation rate, NAT port allocation |
| UDP datagram `sendto()` succeeded | Did the server definitely receive it? | **No**; it only proves the local OS accepted the send |
| Client sends heartbeats yet NAT still ages out | Is increasing heartbeat frequency guaranteed to work? | **No**; verify packets hit the right flow/hop and refresh the timer |
| WAN capture misses packet, LAN sees it | Declare NAT drop immediately? | **Not yet**; verify filters, routes, offload, and policy logs |
| Many old sockets break simultaneously after HA failover | Just raise TCP timeout? | **No**; check session sync and bidirectional routing |
| QUIC changes external source port while keeping CID | Could it be rebinding? | **Possibly**, check endpoint QUIC logs and path validation |
| New `Test-NetConnection` TCP probe succeeds | Is the old pooled HTTP/2 socket healthy? | **No**; those are two flows with independent states |
| Server sent FIN before NAT state vanished | Conclude NAT deletion caused close? | **No**; the server may have initiated close |
| TCP retransmits while server sees no DATA | What to measure? | Client/GW LAN/WAN/server, conntrack state, routes, and return path |

### Open-Ended Scenario Exercises

**Exercise A.** A TCP API works under steady load, fails on the first call after 4 minutes idle, and retries cleanly. The gateway timeout is configured at 180 seconds, yet the proxy also has a 180-second idle timeout. Is there enough evidence to blame NAT?

**Hint:** not yet. Check FIN/RST, session aged-out logs, drop logs, and ingress/egress packets for the **exact flow**; compare client pool vs. proxy upstream connection. Two timers having the same numerical value does not identify which one triggered the close.

**Exercise B.** After raising the UDP timeout from tens of seconds to several minutes, entry count and RAM spike sharply. Should you raise it further because the app is still slow?

**Hint:** no. Check actual UDP replies, NAT mapping/port quotas, flow creation/expiry rates, and application queues. Consider heartbeat/response patterns, capacity planning, client retries, and protocol-appropriate timers rather than sacrificing shared resources to mask application slowness.

**Exercise C.** A client receives `DEADLINE_EXCEEDED` on an order-creation call, retries, and creates two orders. Should timeouts be treated as connection failures and retried blindly?

**Hint:** no. A deadline means the client did not receive the result in time; the server may already have committed. Cross-check transaction IDs, idempotency keys, and retry policies while investigating NAT/proxy/DB using the request ID.

## 15. Conntrack Timeout Incident Record Template

~~~text
Timestamps and timezone; are client/server/gateway clocks synced:
Application, TCP/UDP/QUIC type, hostname, A/AAAA, and remote endpoint:
Client-side 5-tuple; NAT WAN mapping/tuple; reply tuple:
Network namespace, VRF, zone, ingress/egress interfaces, and proxy:
Client/server socket states, last successful I/O, idle duration:
Conntrack entry, TCP/UDP state, remaining timeout, NEW/DESTROY timestamps:
Active idle timeout / absolute lifetime / per-flow policies:
Gateway count/max, drop/insert_failed, NAT port allocation, HA events:
Packets sent by client before/after idle, captures on both sides of NAT:
Packets received/sent by server, reverse translation, FIN/RST/ICMP:
Verbatim application error, retries, connection ID, and side effects:
What is proven and supporting capture/log points:
Open hypotheses; next single-variable test:
Approved change, rollback, post-change metrics:
~~~

## 16. Things to Remember

**TCP/UDP state on a NAT, firewall, or load balancer is not the same as an endpoint socket.** TCP can stay `ESTABLISHED` on the client even after the gateway mapping disappears; UDP has no TCP handshake, yet NAT still must remember translations and filtering rules to route replies back properly. Timeouts may stem from **inactivity**, **maximum connection age**, protocol states, or resource pressure—never guess solely from a round second count in client logs.

Isolate using **one specific flow: last packet before idle → conntrack timer/entry → post-idle packet at ingress/egress → return path → retry/side effects**. Distinguish age-out from server FIN/RST, proxy timeouts, HA failovers, asymmetric routing, and table/port exhaustion. Only modify timers, heartbeats, connection pooling, or NAT policies once evidence from the right hop supports it; afterward verify **connection stability, state utilization, and business outcomes** rather than tuning by guesswork.
