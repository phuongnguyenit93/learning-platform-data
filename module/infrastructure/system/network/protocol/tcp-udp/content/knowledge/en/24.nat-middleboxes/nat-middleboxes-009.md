# Asymmetric Routing and Its Impact on Stateful Devices

In IP networks, packets traveling from A to B are not required to return along the exact reverse path. When the outbound and return paths differ, we have **asymmetric routing**. TCP and UDP themselves can operate across two different paths, yet stateful firewalls, NATs, and some load balancers need to observe or maintain state for both directions. If return packets pass through a device lacking the corresponding state, that device may drop the packets, fail to apply reverse NAT, or record incorrect flow state.

Therefore, when diagnosing TCP/UDP connections that time out even though a one-way route looks clear, check both directions' paths and the placement of middleboxes. Distinguish endpoint/transport issues from issues caused by an intermediary device seeing only half of a flow.

## 1. What is asymmetric routing?

Asymmetric routing occurs when packets from A to B traverse a different set of routers/interfaces than packets returning from B to A.

```text
Outbound path:
Client A ---- Router R1 ---- Firewall F1 ---- Server B

Return path:
Client A <--- Router R2 <--- Firewall F2 <--- Server B
```

In the diagram, outbound packets traverse `F1`, while return packets traverse `F2`. This can occur because of:

- Both sides using different default gateways or routing policies.
- BGP choosing outbound and return paths based on different policies or attributes.
- ECMP distributing the two directions across different next hops.
- Multi-homing, multiple ISPs, or multiple uplinks.
- Policy-based routing (PBR) selecting routes by source, destination, mark, or interface.
- Failover shifting one direction of traffic to a backup router/firewall.
- A load balancer or Direct Server Return (DSR) architecture intentionally creating a different return path.

Asymmetry is not necessarily an error. IP routers forward packets independently and do not need to store TCP state to route. Problems arise when an intermediary device enforces policies based on flow state yet fails to see enough packets to build or look up that state.

## 2. Stateful middleboxes need to know flow state

Stateful firewalls track flows to decide whether a packet belongs to a permitted connection. For TCP, devices typically observe SYN, SYN-ACK, ACK, FIN, RST, and data packets to build connection state. For UDP, even though the protocol lacks a handshake, conntrack/firewalls can still create an entry based on tuples and timeouts.

A stateful device typically stores information such as:

- Protocol: TCP, UDP, or other protocols.
- Source/destination IP and port.
- Packet direction and flow state.
- Timeout or last-activity timestamp.
- NAT mapping if the device performs address/port translation.
- Zone, interface, or policy that permitted the flow.

If outbound packets create state on `F1` while return packets arrive at `F2`, `F2` may lack the corresponding entry. Depending on policy, it may treat the packet as `NEW`, `INVALID`, or not belonging to a valid connection and drop it.

```mermaid
sequenceDiagram
    participant C as Client
    participant F1 as Stateful firewall F1
    participant S as Server
    participant F2 as Stateful firewall F2
    C->>F1: TCP SYN
    F1->>S: SYN (F1 creates state)
    S->>F2: SYN-ACK
    Note over F2: No state for SYN
    F2--xC: May drop SYN-ACK
    Note over C: SYN retransmits then times out
```

If both directions pass through the same firewall or firewall nodes share state accurately, the flow can work normally. However, state synchronization must update promptly and consistently; simply having identical policy configuration does not mean two nodes share the same conntrack state.

## 3. Does TCP itself require the return path to be symmetric?

No. TCP endpoints can send data and receive ACKs across different IP paths. TCP relies on sequence numbers, acknowledgment numbers, and connection state at both ends, not on routers choosing the exact same path for both directions.

However, asymmetry can affect performance or connectivity:

- SYN crosses firewall A while SYN-ACK returns across firewall B lacking state.
- The return path has different latency, loss, or MTU, changing RTT and retransmissions.
- ACKs travel a different path from data; packet captures on one interface see only one direction.
- A packet-filtering device may drop segments because it never saw the initial handshake.
- Path MTU Discovery can break if ICMP error messages return over a disallowed path or device.

Thus, do not conclude "TCP requires symmetric routing." TCP requires both endpoints to receive valid packets; symmetry requirements usually come from stateful middleboxes or network policies, not TCP rules.

## 4. NAT makes asymmetry even more sensitive

NAT changes IP addresses and may change ports. For return packets to be reverse-translated, the NAT device needs the mapping corresponding to the created flow.

For example, a private client reaches a server through firewall/NAT `F1`:

```text
Outbound:
Client 10.0.0.10:51000
    -> NAT F1: 203.0.113.5:62001
    -> Server 198.51.100.20:443

Return through right device:
Server 198.51.100.20:443
    -> NAT F1: 203.0.113.5:62001
    -> Client 10.0.0.10:51000
```

`F1` knows the mapping `203.0.113.5:62001` corresponds to `10.0.0.10:51000`, so it can translate return packets. If the return path goes through `F2` without that mapping, `F2` does not know which private address to translate the public destination back to. Packets may be dropped or misrouted.

Common solutions:

- Ensure both directions of a flow pass through the same NAT instance.
- Use a NAT/firewall cluster with proper state replication.
- Adjust routing, PBR, or next hops to keep return paths flowing through the mapping owner node.
- Redesign addressing and NAT boundaries to avoid two independent nodes handling separate directions of one flow.

You cannot solve NAT asymmetry simply by opening ports on the second firewall. The device needs the exact mapping, or packets must return through the node that owns the mapping.

## 5. UDP is also affected by stateful firewalls and NAT

UDP has no handshake or connection state at the transport layer like TCP, yet NAT/firewalls still typically track UDP flows by address/port tuple and timeout. Outbound packets can create mappings; inbound packets must match mappings or allow policies.

If a UDP request goes through NAT `F1` while the response returns through `F2` lacking a mapping, the response can be dropped or improperly translated. Because UDP lacks transport-layer ACKs/retransmissions, applications usually see only timeouts.

UDP mappings can also expire when there is no traffic for a period. Long-running UDP applications across NAT therefore need awareness of device timeouts, appropriate keepalives if required, and lost-response handling. Keepalives cannot fix two directions traversing two independent NATs that do not share state.

## 6. ECMP and bidirectional paths

Equal-Cost Multi-Path (ECMP) lets routers use multiple next hops with equal cost. Devices usually hash flow fields such as IP addresses and ports to choose a next hop.

Key points to keep in mind:

- Per-flow hashing keeps packets in one direction on the same next hop, preserving order better than per-packet distribution.
- Reverse-direction hashing can yield a different result because source/destination are swapped; the two directions do not necessarily pick the same next hop.
- Per-packet load balancing can send packets of the same flow over paths with different latencies, causing out-of-order arrivals.
- Changing ECMP members or hash policies can shift new or active flows onto different paths.

If stateful middleboxes sit on only some next hops, ECMP must be designed so bidirectional flows reach the same state owner or nodes with state sync. Symmetric hashing can help pick the same path for paired directions, though capability and configuration depend on the device; do not assume every ECMP implementation does this.

## 7. Policy-based routing and multi-homing

PBR can pick routes based on source address, destination, firewall mark, incoming interface, or other selectors. It is useful when a server has multiple uplinks or needs traffic separated by tenant/service.

A common mistake is specifying a route for one direction while forgetting the return direction. For example:

- Server receives requests on `eth0` from ISP A.
- The default route sends responses out `eth1` to ISP B.
- ISP B or an upstream firewall lacks state, rejects the source address, or lacks a matching route.

As a result, response packets may leave the server yet never reach the client. Networks enforcing strict source validation or anti-spoofing can also drop packets whose source address does not match the interface/route.

When using PBR, inspect route lookups by both source and destination, routing tables, rule priorities, and policies on routers/firewalls at both ends. Checking only `ip route` on the main table can miss rules selecting other tables.

## 8. Reverse path filtering on Linux

Linux IPv4 has Reverse Path Filtering (`rp_filter`) to verify whether an incoming packet's source address matches the reverse route. This helps prevent certain forms of source address spoofing, yet strict mode can drop legitimate packets in asymmetrically routed or multi-homed networks.

Common values:

| Value | Mode | General Meaning |
| ---: | --- | --- |
| `0` | Disabled | Do not perform reverse path checking via `rp_filter` |
| `1` | Strict | Best route back to source must match the receiving interface |
| `2` | Loose | Source must be reachable via some interface; does not require the exact receiving interface |

Checking configuration:

```bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.default.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
```

On Linux, the effective value is governed by both `all` and per-interface settings per kernel rules; check both instead of reading a single sysctl. Interfaces created later can inherit from `default`.

If you confirm strict `rp_filter` is dropping legitimate traffic due to an asymmetric design, consider loose mode (`2`) on relevant interfaces while maintaining proper anti-spoofing measures on firewalls/routers. Do not disable checks (`0`) host-wide indiscriminately as a guess; evaluate threat models and network policies before changing settings.

## 9. Load balancers, persistence, and Direct Server Return

A stateful load balancer may store mappings between clients and backends. If a request arrives at load balancer node A while the response returns through node B lacking session/persistence state, the client may miss the response or node B mishandles the flow.

Some architectures deliberately use **Direct Server Return (DSR)**: requests pass through the load balancer to the server, while responses return directly from the server to the client without traversing the load balancer. This is intentional asymmetry requiring appropriate design, such as virtual IPs on loopback, ARP adjustments, routing, and source/destination preservation per the deployment model.

DSR is not equivalent to accidentally bypassing a stateful NAT. It works when the load balancer only needs to process the request direction and servers can send responses directly by design. If the load balancer needs reverse NAT, payload inspection, or bidirectional tracking, DSR may be unsuitable without supporting mechanisms.

## 10. State synchronization in firewall clusters

An HA firewall pair can share or synchronize conntrack/session state. When a flow is created on the active node, the standby node or a node handling the other direction needs matching state to accept packets.

Items to verify:

- Is state replication enabled for the right flow types and policies?
- Are state updates delayed or lost during failover?
- Do both nodes share the same NAT pools, rules, zones, and interface mappings?
- Are flows pinned to the same node or can they cross between nodes?
- When a node takes over active duty, is old state retained long enough?
- Are UDP timeouts and TCP state timeouts consistent across nodes?

State sync does not automatically guarantee every flow survives failover. If packets shift nodes before state replicates, some connections may reset or time out. Test failover under load and measure the affected flow rate.

## 11. Symptoms of asymmetric routing

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Client sends SYN yet receives no SYN-ACK | SYN-ACK takes another path and is dropped by a stateless-missing firewall/NAT | Capture on both firewalls and server; check conntrack |
| Server sees requests yet client times out | Responses leave via a different gateway/ISP or are dropped at a middlebox | Capture on server and each uplink; check return routes |
| Firewall reports `INVALID` or `no session` | Device sees only one direction or state is unsynced | Check flow tuples, state tables, zones, and state sync |
| Outbound NAT works yet responses do not return | Return packets hit a NAT node lacking the mapping | Check NAT translation tables and return paths |
| Connections fail only during uplink switches/failover | Routing or state ownership changed mid-session | Check PBR, ECMP, HA sync, and failover timing |
| TCP retransmissions spike even though server sent responses | Responses may be lost on return path; ACKs never return | Capture both ends and correlate sequences/ACKs |
| UDP requests appear on server yet responses miss client | UDP NAT mapping or firewall state mismatch | Capture both directions, inspect UDP conntrack timeouts/mappings |
| Only certain sources or interfaces fail | `rp_filter`, anti-spoofing, or policy routing | Check ingress interface, reverse routes, and policies |

## 12. Bidirectional diagnostic workflow

1. Record the complete flow tuple: protocol, source IP/port, and destination IP/port at each pre-/post-NAT segment.
2. Determine the path from client to server and the return path from server to client; do not infer the return path merely by reversing a logical diagram.
3. Capture simultaneously at client, server, and both sides of middleboxes if possible.
4. Check firewall state/conntrack entries on the node receiving packets in each direction.
5. If NAT exists, match translation mappings and identify which node owns each mapping.
6. Inspect routing tables, PBR, ECMP next hops, default gateways, and source validation policies.
7. On Linux, check `rp_filter` on `all`, `default`, and relevant interfaces.
8. Check failover/state synchronization and when state was created relative to packet arrival.
9. Test a new flow after adjusting routes/state; verify both TCP handshakes or UDP request/responses pass policy properly.

## 13. Observation tools on Linux

Inspect routes and policy routing:

```bash
# Main routing table
ip route show

# All routing tables
ip route show table all

# Policy rules
ip rule show

# Route lookup to peer packet source address
ip route get 198.51.100.20
```

In multi-interface networks, you can use `ip route get` with appropriate source/interface arguments to simulate lookups; exact syntax depends on iproute2. Check routes in both directions and in the exact routing table selected by rules.

Capture packets per interface:

```bash
# Capture on interface receiving from client
sudo tcpdump -nn -i eth0 'host 198.51.100.20 and (tcp or udp)'

# Capture on another uplink
sudo tcpdump -nn -i eth1 'host 198.51.100.20 and (tcp or udp)'
```

Inspect conntrack:

```bash
# Search flows by address or port when conntrack-tools is present
sudo conntrack -L

# Watch new/changed conntrack events
sudo conntrack -E
```

`conntrack` commands can produce large output on busy gateways; filter by specific tuples when investigating. With nftables, `nft monitor trace` can help trace rule traversal once tracing is enabled for matching packets.

## 14. Wireshark and packet captures

Useful filters:

```text
# TCP handshake and connection resets
tcp.flags.syn == 1 || tcp.flags.reset == 1

# TCP retransmissions
tcp.analysis.retransmission

# A flow by IP
ip.addr == 198.51.100.20

# UDP flow to service port
udp.port == 9000

# ICMP errors related to PMTU or unreachable
icmp.type == 3
```

To prove asymmetry, compare captures across multiple points. For example:

- Client capture shows SYN leaving the machine.
- Server capture shows SYN arriving and SYN-ACK sent.
- Capture outside the firewall shows SYN-ACK leaving the server, while capture inside the firewall shows no packet reaching the client.

This chain of observations narrows packet loss to the return path or a middlebox between the two capture points. A single capture is usually insufficient to conclude which device dropped packets.

If NAT is present, tuples on both sides of the middlebox will differ. Correlate translations before comparing packets rather than filtering by the exact same source/destination IPs on every interface.

## 15. Key points to remember

- Asymmetric routing means outbound and return paths differ; this alone does not violate TCP or UDP.
- Stateful firewalls need matching state for flows; return packets crossing another node without state may be dropped.
- NAT needs mappings to reverse-translate; two independent NATs not sharing mappings can strand responses.
- UDP is also impacted by stateful firewalls/NAT even though UDP lacks a transport handshake.
- ECMP, PBR, multi-homing, and failovers can create differing bidirectional paths.
- TCP can operate across two paths, yet RTT, loss, PMTU, and middlebox policies can still disrupt connections.
- Strict Linux `rp_filter` can drop valid packets in some asymmetric designs; adjust only after verification and maintain proper anti-spoofing.
- Load balancer DSR is intentional asymmetry requiring appropriate route/ARP/backend design.
- Firewall HA needs timely state synchronization for the right flow types; identical policies do not mean identical state.
- Diagnose using bidirectional captures, conntrack/NAT state, route lookups, policy rules, and middlebox logs.
