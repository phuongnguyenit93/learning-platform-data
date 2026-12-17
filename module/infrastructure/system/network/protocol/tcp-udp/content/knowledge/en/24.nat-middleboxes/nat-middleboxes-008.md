# Layer 4 Load Balancers, Session Persistence, and Path Changes

A Layer 4 (L4) load balancer distributes traffic based on transport-layer information such as IP addresses, source ports, destination ports, and TCP/UDP protocol. It can select a backend for a flow, remember that flow mapping, and forward subsequent packets to the same backend. This tracking mechanism is especially critical for TCP: an established connection must continue reaching the endpoint that holds the connection's state.

When routes change, a backend fails, or a load balancer node switches roles, session mappings may be lost or paths may become asymmetric. TCP cannot automatically migrate an open connection to another backend simply because a load balancer picks a new path. UDP also has no built-in transport-layer session, yet load balancers typically create temporary flow state using IP/port tuples and timeouts. QUIC has a Connection ID and path validation/migration mechanisms, though middleboxes must still allow and handle the new path.

After this lesson, you will be able to:

- Explain how L4 load balancers distribute flows using 5-tuples or hashes.
- Distinguish forwarding/NAT, Direct Server Return (DSR), and full-proxy L4 modes.
- Describe connection tracking and why packets of the same TCP connection must reach the right backend.
- Distinguish TCP connection persistence from UDP pseudo-sessions and application sessions.
- Explain source NAT, destination NAT, client IP preservation, and their impact on return paths.
- Choose session affinity, consistent hashing, timeout, and backend draining policies.
- Analyze failovers, route changes, asymmetric routing, and state replication.
- Explain QUIC path migration and limitations when traversing NAT/load balancers.
- Use packet captures, socket state, conntrack, and load balancer logs to diagnose session failures.

## 1. What does an L4 load balancer do?

A load balancer receives packets destined for a service address (VIP — Virtual IP), picks a backend from a pool, and forwards traffic. At Layer 4, decisions are typically based on IP headers, TCP/UDP headers, and flow state. An L4 load balancer does not necessarily understand HTTP paths, cookies, or application content.

For example, a TCP service listening at `203.0.113.10:443` has three backends:

```text
                       +----------------+
Client A ------------>|                |----> Backend 1
Client B ------------>| L4 Load        |----> Backend 2
Client C ------------>| Balancer       |----> Backend 3
                       +----------------+
                        VIP :443 / TCP
```

The load balancer can distribute new flows using round-robin, least-connections, hashing, or other algorithms. Once a backend is chosen, it needs to preserve that decision for subsequent packets belonging to the same flow.

### L4 does not mean a single deployment model

An L4 load balancer can operate as:

- **NAT-based forwarding:** modifies destination IP and/or port, and sometimes source, then forwards packets.
- **Direct Server Return (DSR):** requests pass through the load balancer to the backend, while responses can travel directly from the backend back to the client.
- **Full proxy:** the load balancer terminates the client's transport connection and opens a separate connection to the backend.

These three models have different semantics for observed source addresses, state, return paths, TCP handshakes, and connection control.

## 2. Flows are typically identified by a 5-tuple

A TCP/UDP flow is typically identified by five components:

1. Source IP address.
2. Source port.
3. Destination IP address.
4. Destination port.
5. Protocol (TCP or UDP).

Example:

```text
TCP  198.51.100.25:51000 -> 203.0.113.10:443
UDP  198.51.100.25:51001 -> 203.0.113.20:50000
```

Two packets sharing the same IP addresses but differing in port or protocol belong to two separate flows. Many load balancers hash this tuple to select a backend. When the hash is stable and the backend list does not change, packets of the same flow usually produce the same result.

### Why not balance each packet independently?

For TCP, packets belonging to the same connection carry sequence numbers, ACKs, and related protocol state. If the first packet goes to Backend A while the next goes to Backend B, Backend B lacks the corresponding TCP state and may send an RST, drop the packet, or misprocess it.

For UDP, each datagram is independent at the transport layer, yet applications often keep upper-layer state. If datagrams of a game session or request/response are scattered across different backends, a server may fail to find the session or associated data.

Therefore, L4 load balancers usually preserve **flow affinity**: packets of the same flow are routed to the same backend for as long as the mapping remains valid.

## 3. Connection tracking and the flow table

A stateful load balancer stores mappings from client-side flows to chosen backends. For NAT-based load balancers, the mapping also holds address/port translation details so return packets can be processed.

Example of a DNAT/SNAT mapping:

```text
Client tuple:
198.51.100.25:51000 -> 203.0.113.10:443
                         VIP

Mapping:
198.51.100.25:51000 -> 10.0.1.21:8443
                         Backend 1

Reverse mapping:
10.0.1.21:8443 -> 198.51.100.25:51000
is translated back to:
203.0.113.10:443 -> 198.51.100.25:51000
```

Mappings typically store:

- Original flow tuple and post-NAT tuple.
- Selected backend.
- Protocol and flow state.
- Timestamp of the latest packet or expiration time.
- Information needed to reverse-translate return packets.
- Metadata such as zone, interface, or mapping-owning node.

Specific names may be connection table, conntrack table, NAT table, flow table, or session table depending on the product.

### Stateful vs. stateless

A stateless device can compute the backend from each packet's hash without storing detailed mappings. This can suit certain stable-hash or DSR architectures, though backend membership changes can remap many flows.

A stateful device stores mappings to keep the chosen backend even if the balancing algorithm changes. In return, the state table consumes memory and must handle timeouts, state sync, failovers, and capacity limits.

## 4. NAT-based L4 load balancing

In NAT-based forwarding, the load balancer modifies one or more address fields in the IP/TCP/UDP headers and forwards packets to the backend.

### 4.1. Destination NAT (DNAT)

DNAT replaces the VIP destination address with the backend's address. The destination port can also be changed.

```text
Before DNAT:
Client 198.51.100.25:51000
  -> VIP 203.0.113.10:443

After DNAT:
Client 198.51.100.25:51000
  -> Backend 10.0.1.21:8443
```

The backend receives the client's true source address if there is no SNAT or additional proxy protocol. However, if the backend replies directly to the client through a different default gateway, responses may route around or bypass the load balancer. With stateful NAT, the return path must be compatible so the device can apply reverse translation.

### 4.2. Source NAT (SNAT)

SNAT replaces the client source address with the load balancer's address or a pool address. The backend sees packets arriving from the load balancer rather than the client's real IP.

```text
Before SNAT:
198.51.100.25:51000 -> 10.0.1.21:8443

After SNAT:
10.0.0.5:62000 -> 10.0.1.21:8443
Load balancer source IP/port
```

SNAT helps ensure responses return to the load balancer in many topologies because the backend views the load balancer as its direct peer. The load balancer can reverse-translate responses and send them back to the client.

In return, the backend does not see the real client IP at the IP layer. If the application needs the client address, a controlled client-info passing mechanism is required, such as PROXY protocol in supporting architectures or other trusted metadata. Do not trust headers sent by clients unless the proxy strips and rewrites those headers.

### 4.3. DNAT and SNAT together

Some deployments use both DNAT and SNAT. Requests have the VIP translated to the backend and the client source translated to a load balancer address. Responses reliably return to the load balancer over the local network, and are then reverse-NATed to preserve the VIP view for the client.

The advantage is an easily controlled return path. The trade-off is that backends see only the SNAT address and the load balancer must process both traffic directions.

## 5. Direct Server Return (DSR)

In DSR, requests pass through the load balancer to select a backend, while responses from the backend travel directly back to the client without going back through the load balancer.

```text
Request:
Client ------> L4 LB ------> Backend

Response:
Client <-------------------- Backend
            direct return
```

DSR can reduce outbound bandwidth passing through the load balancer, especially for services with large responses. However, the backend must send responses with the appropriate source address so the client still sees the service VIP. Implementation techniques can use IP aliases/loopback VIPs, MAC rewriting, tunneling, or equivalent mechanisms depending on the system.

DSR requires careful routing and ARP/neighbor advertisement design so backends do not advertise the VIP in ways that cause conflicts. Because responses bypass the load balancer, some return-direction observation, filtering, or NAT policies may not apply.

DSR is not a full proxy. The load balancer does not necessarily maintain two independent TCP connections; the backend may participate directly in the client's TCP connection, depending on implementation.

## 6. Full-proxy L4 load balancers

A full proxy terminates the transport connection from the client and opens another connection to the backend. For TCP, there are two independent connections:

```text
TCP connection A                     TCP connection B
Client <----------> L4 Proxy <----------> Backend
       handshake A         handshake B
       seq/ACK A           seq/ACK B
```

The proxy manages TCP state on both sides. Sequence numbers, ACKs, retransmissions, and congestion control of the two connections do not belong to a single end-to-end state machine. The proxy reads bytes from connection A and forwards them over connection B.

Advantages:

- Can hide backend topology and control both sides of the connection.
- Can enforce timeouts, connection limits, rate limits, and per-flow policies.
- Can drain backends by stopping new connections while keeping existing connections alive.
- Can log, measure latency, and enforce health/policies at the proxy.

Trade-offs:

- Proxy consumes sockets and state on both sides per client.
- Adds a processing hop in the data path and can add latency.
- Proxy must manage backpressure between the two connections.
- When the proxy restarts or loses state, open connections may be dropped.

An L4 full proxy does not necessarily understand HTTP. It can simply forward the TCP byte stream after terminating transport on each side.

## 7. Comparing NAT forwarding, DSR, and full proxy

| Characteristic | NAT Forwarding | DSR | Full Proxy |
|---|---|---|---|
| TCP connection | Usually one client–backend connection; LB tracks/transforms packets | Usually one client–backend connection; responses go direct | Two separate connections: client–proxy and proxy–backend |
| Backend destination address | DNAT or equivalent mapping | LB picks backend via forwarding/encapsulation | Proxy opens its own connection to backend |
| Response path | Usually must traverse LB for reverse NAT | Backend replies directly to client | Responses pass through proxy |
| Client IP at backend | Can be preserved if no SNAT | Usually preserved by design | Backend usually sees proxy; separate metadata can be passed |
| State at LB | NAT/flow state | May need selection/flow state depending on implementation | TCP state for both sides |
| Strengths | Common, less payload processing than proxy | Reduces response-side load through LB | Strong session and policy control |
| Trade-offs | Return path must be symmetric through NAT node | Complex routing; responses bypass LB | Consumes sockets/state and proxy resources |

Naming and implementation details differ across appliances, cloud load balancers, Linux IPVS, eBPF, and proxy software. Always verify the actual packet path instead of inferring solely from the label "L4 LB."

## 8. TCP connection persistence

Once the TCP handshake finishes, both endpoints maintain connection state: sequence numbers, ACKs, receive windows, congestion state, retransmission timers, and open/close states. A NAT-based load balancer or stateful forwarding LB must keep the mapping so every packet of the connection continues reaching the selected backend.

Example flow:

```text
Client -> VIP: SYN
LB     -> Backend A: forward SYN per mapping
Backend A -> Client: SYN-ACK (via LB or per topology)
Client -> Backend A: ACK

Afterward:
Client <========== TCP data ==========> Backend A
every packet belonging to this connection must retain the matching mapping.
```

If subsequent data packets get sent to Backend B, Backend B lacks the state of connection A. It cannot resume that TCP byte stream merely because it shares the same service port. Typically the client will see a timeout, RST, or connection reset.

### Persistence differs between connection affinity and application sessions

- **Connection affinity:** the same TCP connection continues going to the same backend.
- **Client/IP affinity:** new connections from the same IP are steered toward the same backend for a period of time.
- **Cookie/session affinity:** usually an L7 feature based on cookies or application session tokens; pure L4 does not read HTTP cookies.
- **Application session:** login/cart/business session state. It must be shared or persisted durably if clients can switch backends.

A TCP connection pinned to a backend does not guarantee the next connection from the same client reaches that backend as well. If an application needs sessions to survive across multiple connections, use a shared session store, stateless tokens, or an intentional affinity mechanism.

## 9. UDP pseudo-sessions and timeouts

UDP has no handshake or connection state in the protocol. However, load balancers typically create a pseudo-session based on the 5-tuple after seeing the first datagram.

Example:

```text
UDP 198.51.100.25:51001 -> 203.0.113.20:50000
                   |
                   v
          LB selects Backend B
                   |
          stores flow mapping B
                   |
       subsequent datagrams of same flow
                   |
                   v
              Backend B
```

UDP mappings usually expire after an idle timeout if no new datagrams arrive. If the application sends datagrams less frequently than the timeout, the mapping may be deleted; the next datagram could be distributed to a different backend.

This is why long-lived UDP applications must understand NAT/LB/firewall timeouts. Reasonably paced heartbeats/keepalives or session designs recoverable on another backend may be needed. Heartbeats that are too frequent create load; too sparse may fail to keep the mapping alive.

### Not every UDP datagram is a session

A DNS query/response may be just a brief UDP transaction. A game session or media flow may persist long and use many datagrams. Without deeper protocol awareness, a load balancer sees only tuples and timeouts. Do not assume all UDP traffic needs long-term affinity.

## 10. Hashing, affinity, and backend distribution

Common algorithms:

- **Round robin:** picks backends sequentially for each new flow.
- **Least connections:** prefers the backend with fewer tracked connections.
- **5-tuple hash:** hashes the tuple for stable flow-to-backend selection.
- **Source IP hash:** uses client IP to keep connections from the same address near the same backend.
- **Consistent hashing:** reduces how many keys remap when the backend set changes.
- **Weighted balancing:** backends with higher capacity receive a higher share of flows.

### 10.1. 5-tuple hash

A 5-tuple hash usually distributes many flows well when clients use varied source ports. One client opening many connections can spread across multiple backends because source ports differ.

Drawback: if a client NAT aggregates many users behind one IP and the algorithm hashes only source IP, everyone can pile onto one backend. 5-tuple hashing partially avoids this while still requiring proper flow state/affinity.

### 10.2. Source IP affinity

Source IP affinity keeps connections from the same IP address on the same backend. It helps when applications hold local session state without a session-sharing mechanism.

Drawbacks:

- Many users behind the same NAT/proxy can overload one backend.
- Mobile users switching networks or changing addresses can jump to another backend.
- One client opening many connections can unbalance backends.
- Does not preserve UDP persistence if mappings expire or source tuples change.

### 10.3. Consistent hashing

Consistent hashing maps keys and backends onto a hash ring or similar structure. When adding/removing a backend, only a fraction of keys need to move rather than nearly all keys as in simple modulo hashing.

Consistent hashing reduces remapping without eliminating it. If a backend is removed, flows/keys tied to it still have to move or wait to expire. For open TCP connections, remapping to another backend generally cannot preserve TCP state unless the new backend receives the corresponding state.

## 11. Backend health checks and draining

Load balancers typically probe backends via TCP connects, UDP probes, or configured health endpoints. When a backend is unhealthy, it can stop selecting that backend for new flows.

**Backend draining** is the process of stopping new connections to a backend while allowing existing connections to finish during a grace period.

Typical workflow:

1. Mark the backend as draining/disabled for new flows.
2. Stop routing new flows to that backend.
3. Let existing connections continue during the drain window.
4. Monitor remaining active connections.
5. Once connections finish or the deadline arrives, shut down the backend or force-terminate per policy.

For TCP, draining avoids abruptly cutting off downloads, WebSockets, or in-flight requests. For UDP pseudo-sessions, keep mappings long enough or have the application migrate sessions per protocol; UDP has no FIN to signal flow end.

A passing health check only proves a probe received a reply under probe conditions. It does not guarantee all business requests on the backend are healthy. Combine health checks with application metrics and failover timeouts.

## 12. What happens when a backend fails?

If a backend dies mid-TCP connection, the load balancer cannot automatically transfer the open byte stream to another backend unless the architecture has specialized TCP/application state synchronization. Normally the current connection fails; the client or application layer must reconnect and retry under safe semantics.

New flows can be distributed to other healthy backends. However, an in-flight request may have already been partially processed by the old backend. If the client retries a non-idempotent operation, the transaction may execute twice.

Recovery design should include:

- Request IDs or transaction IDs.
- Idempotency keys for retryable operations.
- Timeouts and retry budgets.
- Backoff with jitter to avoid retry storms.
- Shared session/state stores if sessions must survive backend changes.
- Distinguishing pre-send connection errors from errors after the request may have been processed.

For UDP, applications usually need timeouts and to re-query state or resend requests. If new datagrams map to a different backend, the new backend must be able to restore the session or ask the client to re-establish it.

## 13. Route changes and asymmetric routing

**Asymmetric routing** occurs when outbound and return directions of a flow traverse different paths or devices. It is not always an error in IP networks, yet it can break stateful middleboxes.

Example of a NAT-based load balancer:

```text
Request:
Client -> LB-A -> Backend

Response:
Client <- Other router <- Backend
          (bypasses LB-A)
```

If responses bypass LB-A, reverse NAT may not be applied. The client sent to the VIP yet receives a response from a backend address; the TCP tuple no longer matches the connection the client opened. The client may drop packets or the connection fails.

With a full proxy, the backend connection terminates at the proxy so responses must return to the proxy to be bridged onto the client connection. With DSR, direct responses are part of the design and backends must emit matching source addresses. You cannot apply a single symmetry rule to every architecture.

### Causes of path changes

- Routing protocol convergence after a link/router failure.
- ECMP hash or next-hop changes.
- Load balancer node failover.
- Backend subnet or gateway changes.
- NAT state deleted or unsynchronized.
- Client switching networks, IP addresses, or NAT mappings.
- Cloud route table, security group, or overlay network changes.

When investigating, determine the actual packet path in both directions and see which device holds the required state.

## 14. Load balancer HA and state synchronization

A load balancer service can run multiple active/standby or active/active nodes. When the node handling a flow fails, the replacement node needs the mapping to continue processing return packets or open flows.

Some systems replicate connection/NAT state between nodes. State replication can reduce disruption during failover, though you must examine:

- Whether state is synced synchronously or asynchronously.
- Whether replication lag can leave the standby node missing the latest mappings.
- Whether the standby node has identical backend reachability and routing.
- How the VIP moves to the new node.
- How long MAC/ARP/neighbor caches and routes take to converge.
- Which TCP state is synced: NAT mappings only, or full TCP proxy state as well.

Syncing NAT mappings is not the same as syncing full TCP proxy state. A TCP proxy has sequence numbers, buffers, congestion state, and two separate sockets. Merely transferring a 5-tuple mapping is not enough for another proxy node to seamlessly continue two open connections.

For many applications, failover drops open connections and clients reconnect. Practical goals may focus on minimizing recovery time and ensuring safe retries rather than promising every connection survives every fault.

## 15. NAT rebinding and source address changes

A client's source IP or source port can change when:

- Switching from Wi-Fi to cellular data.
- A NAT mapping expires and is recreated.
- A home router or carrier-grade NAT allocates a different port.
- The client reconnects from another interface.
- A VPN device alters the path.

With a 5-tuple-hashing load balancer, a changed source tuple typically creates a new flow and may pick a different backend. If the application binds sessions to source IP/port, the old session may go unrecognized.

Do not use source IP/port as a long-term user identity. Use session tokens or application-layer authentication. For UDP, protocols need a way to re-establish or resume sessions when tuples change.

## 16. QUIC path migration across NAT and load balancers

QUIC runs over UDP yet uses Connection IDs (CIDs) to identify connections at the QUIC layer rather than relying solely on the 5-tuple. This enables a QUIC endpoint to migrate a connection to a new IP/port under certain conditions, such as a client switching network interfaces.

When paths change, a QUIC endpoint can validate the new path with PATH_CHALLENGE/PATH_RESPONSE before using it for data as specified. Connection IDs let peers keep identifying the connection despite tuple changes.

However, QUIC path migration does not guarantee every NAT or load balancer automatically understands CIDs:

- An L4 LB hashing purely on 5-tuples may route the new tuple to a different backend.
- The new backend may lack QUIC connection state and fail to continue the connection.
- Some deployments use CID-aware routing or shared/portable connection state to steer connections to the right node.
- Firewalls/NATs may have short UDP timeouts or policies blocking the new tuple.
- Servers may opt out of migration or enforce CID policies to prevent unwanted path switches.

Therefore, when deploying QUIC behind an L4 LB, verify how backends are selected when CIDs/tuples change, how CIDs are protected, UDP idle timeouts, and path validation support. Do not assume QUIC automatically survives every network shift simply because it has Connection IDs.

## 17. NAT and load balancer timeouts

NAT/LBs must release flow mappings once flows become inactive. Timeouts that are too short can drop connections/sessions while the application still considers them open. Timeouts that are too long bloat state tables and consume memory.

Timeout types can vary:

- TCP embryonic/SYN timeout for flows with incomplete handshakes.
- TCP established idle timeout for established connections with little/no traffic.
- TCP closing timeout for FIN/RST and teardown states.
- UDP idle timeout for pseudo-sessions with no new datagrams.
- QUIC/UDP timeout per middlebox policy and recognized connection state.

Exact values depend on product, cloud provider, firewall, and configuration. Do not apply a single timeout across every environment.

### Keepalive and heartbeats

TCP keepalive can help detect unresponsive peers after an idle interval per OS configuration. Application heartbeats can detect whether business-layer sessions are still active. UDP heartbeats can keep NAT mappings alive if sent before idle timeouts expire.

Heartbeats are not free: they consume bandwidth, CPU, and state. Set intervals based on middlebox timeouts, client scale, and failure-detection requirements. Add jitter so many clients do not send heartbeats simultaneously.

## 18. Client IP preservation and PROXY protocol

When a load balancer uses SNAT or full proxy, backends may see only the load balancer's IP. If applications need the client address for logging or policy enforcement, options include:

- Omitting SNAT if topology ensures responses return through the right LB.
- Using DSR if the architecture satisfies routing and source-address requirements.
- Using PROXY protocol between load balancer and backend if both sides support it.
- Passing custom metadata authenticated and written by the proxy.

PROXY protocol transmits client address metadata at the start of a stream/connection before application data in an agreed format. It is not an HTTP header and does not inherently encrypt or authenticate content. Backends should accept PROXY protocol only from trusted proxies; if exposed directly to untrusted clients, clients can spoof address metadata.

Do not parse PROXY protocol if the load balancer does not send it. Conversely, if the backend expects a PROXY header while the LB omits it, the application may misinterpret initial request bytes or hang waiting for data.

## 19. Diagnosing a TCP connection reset after a route change

Suppose a client connects to a VIP and transfers data normally. After a router or LB node failover, the client receives an RST or times out.

Investigation workflow:

1. Record the client tuple, VIP, pre-/post-incident backend, and time of the route change.
2. Capture SYN/ACK/data at the client, LB ingress/egress, and backend if possible.
3. Inspect flow/conntrack mappings before and after failover.
4. Determine whether post-failover packets reached the old backend or a new backend.
5. Check whether the new node holds matching NAT mapping/TCP proxy state.
6. Check whether responses return through the node needed for reverse NAT.
7. Compare sequence numbers/ACKs to tell whether the RST came from the backend, LB, or a middlebox.
8. Check whether health checks and backend draining removed the backend prematurely.
9. Inspect TCP idle timeouts and socket states at both endpoints.
10. Verify client reconnects/retries are safe and do not execute transactions twice.

RSTs can come from a backend not recognizing the connection, an LB rejecting the flow, firewall policy, or an application actively closing. Identify the RST-generating device using MAC/IP, TTL/Hop Limit, multi-point captures, and device logs; do not infer the source solely from RST content.

## 20. Diagnosing a UDP session switched to another backend

Suppose a game client sends UDP datagrams steadily to a VIP. After an idle gap, the next datagram gets forwarded to a different backend and the server reports no session.

Check:

1. Identify the 5-tuple before and after idle.
2. Check UDP idle timeouts on NAT/LB/firewalls.
3. See whether the flow table mapping expired or was evicted due to table pressure.
4. Identify the affinity algorithm: 5-tuple, source IP hash, or another policy.
5. Check whether the client changed source port/IP due to NAT rebinding.
6. Check whether the new backend can read a shared session store or resume tokens.
7. Verify the heartbeat interval is shorter than the idle timeout with sufficient margin.
8. Check whether datagrams were dropped due to rate limits, firewalls, or receive buffers.

Solutions can include adjusting idle timeouts, jittered heartbeats, session tokens for resumption, or storing state in a shared store. Simply raising timeouts is not always right if the state table is under pressure.

## 21. Observation tools

### Linux: sockets and connection state

```bash
ss -tanp
ss -uanp
ss -tn state established
```

`ss` shows TCP/UDP sockets on the host and owning processes with sufficient privileges. It does not necessarily show all NAT mappings on an external load balancer.

### Linux: conntrack

On systems using netfilter conntrack, inspect the flow table with `conntrack` if installed and permitted:

```bash
sudo conntrack -L
sudo conntrack -L -p tcp
sudo conntrack -L -p udp
```

Output usually includes original/reply tuples and states/timeouts. Exact syntax and fields depend on conntrack-tools and kernel versions. On systems using IPVS, nftables, eBPF, or other appliances, use the corresponding tools for that data plane.

### Linux: routes and packet capture

```bash
ip route get 10.0.1.21
ip route show
sudo tcpdump -ni any host 198.51.100.25
```

`ip route get` shows the route chosen for a destination from the current host; it does not describe the entire network path. Captures on both interfaces/network points are needed to see NAT and asymmetric routing.

### Wireshark filters

| Display Filter | Purpose |
|---|---|
| `tcp.flags.syn == 1` | Find TCP SYNs to observe new connections |
| `tcp.flags.reset == 1` | Find TCP RSTs |
| `tcp.stream == 0` | Follow a specific TCP stream |
| `udp` | Display UDP datagrams |
| `ip.addr == 198.51.100.25` | Filter IPv4 packets with source or destination matching example client |
| `tcp.analysis.retransmission` | Find TCP retransmissions detected by Wireshark |
| `icmp` | Inspect IPv4 ICMP related to path/port unreachable errors |
| `icmpv6` | Inspect IPv6 ICMPv6, including Packet Too Big and other IPv6 errors |

If NAT modifies addresses mid-path, the same flow has different tuples on each side. When correlating captures, note the capture point and use timestamps/sequences to match packets.

### Load balancer and cloud control plane

Depending on the product, inspect:

- Backend health and draining state.
- Connection/flow counts per backend.
- New flow rate and active flow count.
- NAT/conntrack table occupancy and allocation failures.
- UDP/TCP idle timeouts.
- Drop/reset reasons and policy counters.
- HA roles, state replication lag, and failover events.
- Route tables, ECMP next hops, and security policies.

There is no single universal command for every load balancer. Use the deployed product's dashboard, API, CLI, or logs and correlate them with data-plane captures.

## 22. Architecture examples and choices

### Internal HTTPS service

A TCP L4 LB DNATs VIP port 443 to backends. If backends need to see client IPs, SNAT can be omitted provided return routes pass back through the LB. If full proxy is chosen, backends see the proxy IP; PROXY protocol can pass client addresses inside a trusted network.

### UDP game service

An L4 LB uses 5-tuple affinity to keep datagrams of a client flow on the same backend. The UDP idle timeout must align with heartbeats/game traffic. If clients change NAT mappings, the session layer must allow resumption or new backends must access shared state.

### QUIC media service

QUIC endpoints can switch paths and tuples. If an L4 LB hashes only 5-tuples, a new tuple can pick a different backend. CID-aware routing, shared connection state, or migration-limiting policies may be needed; verify specific support in both the LB and QUIC stack.

### Deploying new backends

Bring new backends into the pool after health checks pass. Put old backends into draining state—accepting no new flows while letting existing connections finish or reach a drain deadline—then remove them. For long-lived UDP sessions, have a plan to handle pseudo-sessions that lack a FIN.

## 23. Common misconceptions

- **"L4 load balancers always read HTTP."** No. L4 primarily uses IP, port, and protocol; reading URLs/cookies is an L7 function.
- **"The same client IP always goes to the same backend."** No. This holds only if source-IP affinity policy is enabled and mappings remain valid.
- **"Same TCP port means the same connection."** No. Connections are distinguished by tuple and protocol state; source ports also matter.
- **"You can move an open TCP connection to another backend just by updating a NAT mapping."** Generally no. The new backend lacks the TCP state of the old connection.
- **"UDP has no connections so LBs need no state."** No. LBs usually create pseudo-sessions/flow mappings with timeouts to keep datagrams of a flow on one backend.
- **"UDP pseudo-sessions have a FIN to signal closure."** No. Mappings typically expire by idle timeout or LB policy.
- **"SNAT and DNAT are the same."** No. DNAT changes destination; SNAT changes source and affects return paths/client IP visibility.
- **"DSR and full proxy handle responses the same way."** No. DSR usually sends responses directly; full proxy relays responses through the proxy over a separate connection.
- **"Health check failover preserves in-flight requests."** No. A backend dying mid-request usually breaks the current connection; applications need safe retries.
- **"NAT state replication means a proxy can seamlessly continue any TCP connection."** No. A full proxy also has two TCP state machines, buffers, and sequence states.
- **"QUIC Connection IDs make every L4 LB handle migration automatically."** No. The LB must support CID-based routing or compatible state architecture; pure 5-tuple hashing can remap.
- **"Asymmetric routing is always wrong."** No. It can be valid in stateless networks or DSR, yet causes failures when bypassing middleboxes requiring state/reverse NAT.
- **"TIME_WAIT is a NAT flow mapping."** No. TIME_WAIT is an endpoint TCP state; NAT/LB flow mappings are separate middlebox state.

## 24. Hands-on exercises

1. **Read the 5-tuple:** capture a TCP connection to a VIP in a lab. Record source/destination IPs, ports, and protocol before/after the load balancer if dual-side captures are available.
2. **Observe DNAT/SNAT:** build a NAT lab or use an authorized simulation environment. Compare client-side and backend-side tuples; identify which fields change.
3. **Check the response path:** use routing tables and captures to confirm responses return through the NAT node when the architecture requires reverse translation.
4. **Compare TCP and UDP affinity:** create multiple TCP and UDP flows and observe backend selection. Pause a UDP sender longer than the idle timeout, send again, and observe the new mapping.
5. **Test backend draining:** mark a backend to stop accepting new flows while keeping current connections. Watch active connections drain down before removing the backend.
6. **Simulate backend failure:** in a lab, terminate a backend serving a TCP connection. Observe the current connection failing and the client reconnecting; verify retries avoid double-processing transactions.
7. **Test asymmetric routing:** alter routes in a lab or simulate two gateways. Capture both directions to check whether response packets bypass a stateful middlebox.
8. **QUIC path change:** use a QUIC tool/app in a test environment to observe CIDs and tuples when switching interfaces. Verify whether the LB keeps the connection on the right backend.
9. **Measure timeouts:** measure how long an idle UDP flow lasts before its mapping expires. Compare against heartbeat intervals and record session impact.

Test only on networks and load balancers you are authorized to administer. Do not modify routes, NAT, health checks, or backends of production services merely to reproduce issues. Record topology, tuples, timeouts, backend selections, and capture points for every test.

## 25. Mastery check

Before moving on to the next NAT/middlebox topic, answer for yourself:

- [ ] What information does an L4 load balancer typically use to select a backend?
- [ ] Which fields make up a 5-tuple?
- [ ] Why must packets of a TCP connection reach the backend holding the right state?
- [ ] What information does connection tracking store?
- [ ] How do DNAT and SNAT differ?
- [ ] How do DSR and full proxy differ in response path and TCP state?
- [ ] How does TCP connection persistence differ from application session persistence?
- [ ] Why does UDP need pseudo-sessions/idle timeouts on many load balancers?
- [ ] How can source IP affinity cause imbalance when clients sit behind NAT?
- [ ] How does backend draining protect existing connections?
- [ ] Why does a backend failure usually break the current TCP connection?
- [ ] How can asymmetric routing break reverse NAT?
- [ ] How does NAT state replication differ from syncing full-proxy TCP state?
- [ ] How do QUIC Connection IDs enable path migration and why must LBs still support it?
- [ ] How do you use conntrack, `ss`, Wireshark, and LB logs to find mapping errors?

You have mastered this topic when you can trace a flow from client through VIP to backend and back, explain how mappings are retained, predict the impact of route/backend changes, and pinpoint why a TCP connection or UDP session was disrupted.

## Key terminology

| Term | Meaning |
|---|---|
| L4 load balancer | Device that distributes flows based on IP and transport information such as TCP/UDP |
| VIP | Virtual IP representing the load-balanced service |
| 5-tuple | Source IP, source port, destination IP, destination port, and protocol |
| Flow affinity | Maintaining mappings so packets of the same flow go to the same backend |
| Connection tracking | Tracking flow/connection state and NAT mappings |
| DNAT | Destination NAT; replaces destination address/port |
| SNAT | Source NAT; replaces source address/port |
| DSR | Direct Server Return; backend sends responses directly to client |
| Full proxy | Proxy terminates client-side connection and opens a separate connection to backend |
| Persistence | Policy keeping clients/flows on a backend by a given criterion and duration |
| Consistent hashing | Hashing that reduces keys remapped when the backend set changes |
| Backend draining | Stopping new flows while letting existing flows finish within an allowed window |
| Asymmetric routing | Outbound and return directions of a flow traversing different paths/devices |
| UDP pseudo-session | UDP flow mapping created and maintained by a middlebox via timeouts |
| NAT rebinding | Client's NAT tuple changes, typically source port or address |
| QUIC Connection ID | QUIC connection identifier independent of the current network 5-tuple |
| Path migration | Moving a QUIC connection to a new path/tuple after path validation |
| PROXY protocol | Way for a proxy to pass client address metadata to a backend in a trusted environment |
