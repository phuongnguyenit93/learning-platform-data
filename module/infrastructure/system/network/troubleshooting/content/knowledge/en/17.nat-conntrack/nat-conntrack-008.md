# Checking the Return Path and Stateful Devices Under Asymmetric Routing

## Lesson Objectives

In the **NAT and Conntrack** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson teaches how to verify **whether reply packets return through the right path and the exact device holding connection state**. This step is frequently overlooked when investigators see SYN reach the destination or a firewall log `ALLOW`, yet the client still times out.

A TCP session consists of more than **outbound** packets. When a network has multiple routers, ECMP, VPNs, stateful firewalls, NAT, or load balancers, the **return path** may differ from the outbound path. Asymmetry is not always an error; it becomes a fault when a device requires **state/mapping for both directions**, or when **source validation, policy, or routing** blocks return packets.

After this lesson, you will be able to:

- Diagram **outbound path, return path**, NAT boundaries, and state-holding devices for a **specific flow** with pre/post-translation IPs and ports.
- Distinguish **valid asymmetric routing**, **session-breaking asymmetric routing**, and **intentional Direct Server Return (DSR)**.
- Explain the role of Linux **netfilter conntrack**, original/reply tuples, TCP states, `[UNREPLIED]`, `[ASSURED]`, and NAT mappings conceptually.
- Verify the return route toward the **source IP the destination actually sees**, rather than the original client IP when SNAT is active.
- Analyze **SYN arrives yet SYN-ACK never returns**, replies hitting the wrong firewall, RST/ICMP rejects, and packets dropped for missing state or `rp_filter`.
- Use `ip route`, `ip rule`, `ip neigh`, `ss`, `conntrack`, `tcpdump`, Wireshark, firewall/NAT logs, and route-change records to test hypotheses.
- Pick low-impact probes without flushing conntrack or changing policies/routes prematurely; re-verify DNS, TCP, TLS, and HTTP/gRPC post-fix.

> **Core principle:** "The destination received SYN" does not mean "the client will receive SYN-ACK." Look for **packets in both directions**, identify **who holds state**, **actual addresses at each boundary**, and **which return path was actually observed**.

## 1. One Connection Has Two Directions, Not Necessarily One Physical Path

A typical TCP connection:

```text
Client A                                         Server B
10.10.1.15:51500                                10.30.0.20:443

  | ---------------------- SYN --------------------> |
  | <------------------- SYN,ACK ------------------- |
  | ---------------------- ACK --------------------> |
  | ----------- request/application data ----------> |
  | <---------- response/application data ---------- |
```

This diagram shows only **two TCP endpoints**. On a live network, every packet is forwarded across routers/firewalls based on **per-hop route lookups**, policy routing, ECMP, VRFs, NAT, proxies, and device state. No general IP rule forces packets from B to A to traverse the exact routers that carried packets from A to B.

### 1.1. Asymmetric Routing Example

```text
                       OUTBOUND
       +---------- FW-A (holds state) ------ R1 ----------+
       |                                                  |
Client A                                               Server B
       |                                                  |
       +---------- FW-B (no state) --------- R2 ----------+
                        RETURN
```

If FW-A is a stateful firewall and FW-B requires packets to match a known session, SYN-ACK/response packets returning via FW-B may be judged stateless/invalid and dropped. Yet if FW-B applies a matching stateless policy, or the two firewalls **genuinely synchronize session state**, an asymmetric path can still work.

Therefore, **"asymmetric" describes topology/forwarding**, not a root-cause diagnosis. To conclude fault, verify which devices demand state, which interfaces packets hit, which rules apply, and whether state is created/synced.

### 1.2. Three Layers to Track Separately

| Layer | Question | Example |
|---|---|---|
| **Forwarding/routing** | What outbound and return routes exist at each hop? | B returns to A via FW-B instead of FW-A |
| **Stateful inspection/translation** | Which device tracks sessions, conntrack, NAT mappings; do replies match? | FW-A has the SNAT mapping; FW-B does not |
| **Application/outcome** | Did TCP/TLS/HTTP or gRPC complete? | Dropped SYN-ACK prevents TLS ClientHello |

Never skip the routing layer after looking at one conntrack line, nor blame the firewall when TCP/TLS succeeded and the backend HTTP handler is simply slow.

## 2. When Does the Return Path Differ from the Outbound Path?

Common causes:

- **ECMP:** routers share equal-cost next hops; forward and reverse hashes do not always pick the same link.
- **BGP/OSPF changes:** a route or link flap shifts return traffic onto another path.
- **Policy-based routing:** routing depends on source IP, ingress interface, mark, VRF, or routing table.
- **Multi-homing:** a server has multiple NICs/gateways; return traffic exits a different interface.
- **VPN/tunnel/overlay:** routes to prefixes via VPN may diverge from public Internet paths.
- **NAT and load balancers:** addresses change mid-path, making the return target a public/SNAT address or VIP with its own route.
- **Failover / active-active firewalls:** outbound and return packets can hit different firewalls before state syncs.
- **Cloud/cluster networking:** service VIPs, node SNAT, egress gateways, and CNI/eBPF policies create observation points separate from the app host.

Never assume asymmetry always causes outages. The real question is **whether the path traverses the exact devices needed to translate addresses and enforce stateful policy**.

### 2.1. Expected Path Is Not Always the Flow's Actual Path

`ip route get` reports the kernel's expected decision in that command's context; `traceroute` reports routers that **replied to probes** rather than proving how app TCP packets travel. When ECMP hashes by flow, UDP traceroutes with changing ports can take a different branch than TCP/443.

To determine the real flow, combine:

1. Source/destination IPs and ports of the **application connection**.
2. Routing/rule/FIB tables **on the exact router/namespace**.
3. Packet captures on outbound **and return** interfaces.
4. NAT/conntrack/session logs from stateful devices.
5. Timestamps aligned with any failover or route change.

## 3. Diagrams to Draw: Both Directions and Every NAT Boundary

Before running commands, sketch a logical diagram:

```text
CLIENT                         STATEFUL EDGE                      SERVER
10.10.1.15                     FW-A/NAT                          203.0.113.80
    |                              |                                   |
    | SYN 10.10.1.15:51500         |                                   |
    | -> 203.0.113.80:443          |                                   |
    +----------------------------->|  SNAT to                         |
    |                              | 198.51.100.25:62011              |
    |                              +---------------------------------->|
    |                              |                                   |
    |          expected return:    |<---- SYN,ACK to 198.51.100.25 ----+
    |          reverse SNAT        |                                   |
    |<-----------------------------+                                   |
```

This diagram is **incomplete** unless you mark where the reply lands. If SYN-ACK goes through FW-B instead of FW-A, the `198.51.100.25:62011` mapping may not exist there, or routing/policy may prevent returning to the client.

### 3.1. Flow Table Template

| Stage | Source IP:port | Destination IP:port | Observation Point |
|---|---|---|---|
| Pre-SNAT | `10.10.1.15:51500` | `203.0.113.80:443` | Client / FW-A inside |
| Post-SNAT | `198.51.100.25:62011` | `203.0.113.80:443` | FW-A outside |
| Reply pre-reverse NAT | `203.0.113.80:443` | `198.51.100.25:62011` | WAN side before FW-A |
| Reply post-reverse NAT | `203.0.113.80:443` | `10.10.1.15:51500` | FW-A inside / client |

This is an **SNAT example**; source ports may be preserved or rewritten by the mapping. Never assume every SNAT changes ports. For DNAT, proxies, or L4 load balancers, adjust the table accordingly.

### 3.2. Labeling Every Component

On the diagram, distinguish:

- **Routing-only:** IP forwarding; does not necessarily hold session state.
- **Stateful firewall:** checks session/conntrack per policy.
- **NAT gateway:** translates IPs/ports; typically relies on mappings on the return path.
- **L4 NAT load balancer:** rewrites destination/source per mode and needs reverse translation depending on config.
- **TCP/L7 proxy:** terminates one TCP connection and opens **another**, maintaining independent state per leg.
- **Stateless ACL:** requires no session state, though inbound and outbound rules can differ.
- **HA firewall cluster:** may or may not sync sessions; never assume "same cluster" guarantees full state sync.

## 4. What State Does Conntrack Hold?

**Connection tracking (conntrack)** in Linux netfilter tracks IP/transport flow state to back stateful firewalling, NAT, and related features. An entry may hold:

- Protocol: TCP/UDP/ICMP…
- **Original tuple:** flow direction conntrack saw when creating the entry, with source/destination IP, protocol, and port or appropriate identifier.
- **Reply tuple:** expected/observed tuple for the return direction.
- **Protocol-specific state:** such as `SYN_SENT`, `SYN_RECV`, `ESTABLISHED`, `FIN_WAIT`… for TCP as modeled by conntrack.
- **Timeout/expiry:** remaining lifetime based on state and activity.
- **Status flags:** e.g., reply seen, assured; plus NAT/offload flags depending on platform.
- Zone, mark, counters, or other metadata depending on config/kernel/tool.

Never confuse **conntrack state** with an application's **TCP socket state**: `ss` can report `ESTABLISHED` on the client while the NAT gateway's conntrack entry expired or sits off the return path. Conversely, conntrack can still hold an entry after the app closed.

### 4.1. Original and Reply Tuples Are Not Always Simple Reversals

Without NAT:

```text
Original: 10.10.1.15:51500 -> 203.0.113.80:443 TCP
Reply:    203.0.113.80:443 -> 10.10.1.15:51500 TCP
```

With SNAT:

```text
Original in initiating direction:
  10.10.1.15:51500 -> 203.0.113.80:443

Reply matching what NAT gateway expects to receive:
  203.0.113.80:443 -> 198.51.100.25:62011

Reverse NAT:
  Reply destination 198.51.100.25:62011 -> 10.10.1.15:51500
```

`conntrack -L` format depends on kernel/tool and printed fields; **never read the two tuples as two separate connections**. NAT state/mapping is essential for rewriting reply addresses back to the right client.

### 4.2. `NEW`, `ESTABLISHED`, `RELATED`, `INVALID`, and `UNTRACKED`

Policies commonly match `ct state` (`nftables`) or `--ctstate` (`iptables`). General meanings:

| State | Approximate Meaning | Caveats |
|---|---|---|
| `NEW` | Flow/packet starting or no reply seen yet by conntrack | Not identical to TCP SYN in every case; depends on protocol and config |
| `ESTABLISHED` | Conntrack observed bidirectional traffic in the flow | Does not prove HTTP/TLS completed |
| `RELATED` | A connection or message tied to a known flow | E.g., certain ICMP errors related to a flow |
| `INVALID` | Packet cannot be matched to valid state under processing rules | Multiple causes: asymmetry, sequence, timeout, malformed, resource pressure… |
| `UNTRACKED` | Packet excluded from conntrack by policy or mechanism | Do not treat as an error if stateless/`notrack` is intentional |

**Important:** For TCP, Linux conntrack includes connection pickup mechanisms, and settings like `nf_conntrack_tcp_loose` affect whether non-SYN packets can recreate state. Therefore, never assert "a SYN-ACK hitting a stateless firewall is always marked INVALID and dropped" on **every kernel/config**. Check **actual state, actual rules, and actual drop counters/logs**.

### 4.3. What Do `[UNREPLIED]` and `[ASSURED]` Tell You?

Commonly seen in Linux `conntrack -L` output:

- `[UNREPLIED]`: conntrack **has not yet seen matching reply traffic** for the entry.
- `[ASSURED]`: state marked sufficiently established per conntrack logic after valid exchange, affecting retention/eviction priority under certain conditions.

Never turn these flags into application statements: `[ASSURED]` does not prove HTTPS worked or the backend received HTTP. `[UNREPLIED]` could mean replies never reached this device, took an asymmetric path, or hit a filter/capture blind spot—it does not by itself pinpoint which hop dropped packets.

## 5. Source NAT: Why Must the Return Path Match the Mapping?

### 5.1. SNAT When Clients Exit to External Networks

Assume:

```text
Private client: 10.10.1.15:51500
SNAT gateway : 198.51.100.25:62011
Public server: 203.0.113.80:443
```

The server sees peer `198.51.100.25:62011` and replies to that peer. For the client to receive the reply on socket `10.10.1.15:51500`, the entity owning NAT state must apply **reverse translation** and forward back to the client.

When two edge gateways exist:

```text
Client 10.10.1.15
       |
       +-- outbound -> FW-A/SNAT 198.51.100.25 -> Server
       |
       +<- return   <- FW-B ? <- reply to 198.51.100.25
```

Verify whether the **SNAT address** routes to FW-A or FW-B, whether state sync/HA failover exists, and whether FW-B knows the mapping. In standard designs, replies must reach the device capable of reverse SNAT; however, **distributed NAT or state-synchronized designs** can differ.

### 5.2. Mistaking the Source Address Invalidates Measurements

If the destination records source `198.51.100.25`, running a route lookup on the server toward `10.10.1.15` answers the wrong question. For an SNATed flow, the destination genuinely sends replies to `198.51.100.25`.

To trace the return path:

1. Identify the source IP/port **seen by the server or LB** post-SNAT.
2. In the server-side network namespace/router, look up the route toward **that address**.
3. On the firewall/NAT owner, inspect the mapping from that external source back to the private client.
4. Trace the packet back to the client post-reverse NAT.
5. If a TCP/L7 proxy sits in between, diagram a **separate flow**: server replies to proxy, and proxy writes response onto the client's downstream socket.

### 5.3. NAT State Expiration After Idleness

Suppose TCP sockets on both endpoints stay `ESTABLISHED`, yet the firewall deleted the mapping after inactivity. New packets on that TCP flow may be dropped, reset, treated as a new flow, or hit different rules depending on the device. That is **state timeout**, not necessarily asymmetric routing.

To distinguish:

- If replies **traverse the same NAT owner** yet the mapping expired, check session expiry events and timers.
- If replies **bypass the NAT owner**, check routing, NAT ownership, and HA paths.
- If both happen post-failover, it may be **path shift combined with missing state synchronization**.
- If a fresh TCP connection works while the old TCP connection fails post-idle, compare 5-tuples, timeouts, and packet captures.

Never raise NAT timeouts from a single retransmission. Evaluate session-table capacity, connection churn, and resource impact.

## 6. DNAT/VIP and the Backend's Return Path

A gateway or LB can receive traffic to a **public VIP** and apply destination NAT:

```text
Client 192.0.2.10:51800
       |
       | TCP -> 203.0.113.80:443 (VIP)
       v
FW/LB performs DNAT
       |
       | TCP -> 10.30.0.20:8443 (backend)
       v
Backend 10.30.0.20:8443
```

In NAT-based load balancing, backend replies usually need **reverse translation** so the client sees the VIP source it connected to. If the backend sends replies directly with private source `10.30.0.20:8443` toward the client, the TCP tuple mismatches the expected connection and packets fail to reach/satisfy the client.

### 6.1. DNAT Does Not Mean Proxy

DNAT rewrites destination IP/port while forwarding packets of **the same TCP connection** in NAT mode. An L7 reverse proxy **terminates client TCP/TLS** and opens a fresh upstream connection to the backend; there, the "backend return path" goes to the **proxy's address**, not the original TCP client.

Always ask **whether the LB operates in NAT, DSR, TCP proxy, or HTTP reverse-proxy mode**. Never apply the same return-path assumptions to every LB.

### 6.2. Direct Server Return (DSR) Can Be Intentional Asymmetry

**Direct Server Return** architectures intentionally send requests through the load balancer while server responses **return directly to the client**, bypassing the LB. To work, backends and routing must be configured with matching VIP/source addresses and connection handling. Under DSR, replies bypassing the LB **are not an error**.

```text
Client ----> Load balancer ----> Backend
   ^                              |
   +--------- direct reply -------+
```

Still, other firewalls/NATs along the path may enforce stateful inspection. If a stateful firewall demands flow state while replies detour through another firewall, DSR can get blocked at that boundary. Confirm the **intended design** before forcing routes back through the LB.

## 7. Stateful Firewalls: Where Does Session State Live and Where Is It Missing?

### 7.1. Two Independent Firewalls

```text
                  R1 ---> FW-A ---> Network B
Client A ---------+                         |
                  |                         Server B
                  +<--- FW-B <--- R2 --------+
```

If FW-A stores state on SYN and FW-B never saw SYN, FW-B may treat returning SYN-ACK/ACK/data as out-of-session traffic. Exact behavior depends on **rules, policies, pickup modes, sequence validation, and session sync**. Never label a packet `INVALID` until observed.

Check:

- Does FW-B receive the reply packet?
- What state does it classify it as, which rule matches, and what drop reason logs?
- Does FW-A hold the flow entry, and what are its pre/post-NAT tuples?
- Is **asymmetric routing mode** or state sync enabled—and actually syncing entries fast enough?
- Is symmetric routing an architectural requirement or just one remediation option?

### 7.2. Active-Passive and Active-Active Firewall HA

| Deployment Type | What to Verify |
|---|---|
| **Active-passive** | On failover, do state and NAT mappings sync to the new active unit? Do old sessions continue? |
| **Active-active** | Are flow stickiness, session ownership, state synchronization, ECMP, and return routing consistent? |
| **Two non-clustered firewalls** | Never assume shared state or NAT mappings |
| **Stateless firewall / ACL** | Can permit asymmetric routing if bidirectional rules and routes align |
| **Cloud-managed stateful firewall** | Flow tracking and zone/attachment behavior are platform-defined; check logs and effective policies |

Sharing a brand name, cluster, or rulebase **does not guarantee stateful sessions actually synced**. Confirm via session tables, counters, logs, and post-failover packet traces.

### 7.3. `ALLOW` Does Not Mean Forwarding Succeeded

An `ALLOW` log may reflect only a policy check at one hook/stage, not proof packets left the far interface or replies came back. A packet can still drop due to:

- Conntrack state validation in another hook/rule.
- Reverse-path filtering (`rp_filter`).
- Route lookup failing to find a next hop.
- Missing NAT translation entry.
- Security policies on another router/LB.
- Down interface/tunnel or MTU/PMTUD issues.
- Backend not listening or application rejecting.

Even when logs say allow, verify with **ingress/egress captures** on the device at matching timestamps and tuples when authorized.

## 8. Linux Conntrack: Safe Observation Commands

These commands target Linux systems running netfilter conntrack; privileges and installed tools vary. **Read/monitor only**—never flush, delete state, or edit sysctls/rules during evidence gathering.

### 8.1. Listing Conntrack Entries for a Specific Flow

```bash
# Inspect sample TCP entries in the namespace where conntrack runs.
sudo conntrack -L -p tcp

# Filter by original source/destination if supported by tool version.
sudo conntrack -L -p tcp \
  --orig-src 10.10.1.15 \
  --orig-dst 203.0.113.80

# Filter further by address/port using your version's flags.
# Run conntrack --help on the host if an option is unsupported.
```

In high-traffic production, `conntrack -L -p tcp` can produce massive output and resource load. Run only inside approved windows, preferring filters and existing logs. Requires `CAP_NET_ADMIN` or equivalent. If conntrack runs on a **remote firewall or node**, checking on the client will not show that device's state.

### 8.2. Example SNAT Conntrack Output

Conceptual example (exact syntax/flags vary by kernel and tool):

```text
tcp 6 431999 ESTABLISHED
  src=10.10.1.15 dst=203.0.113.80 sport=51500 dport=443
  src=203.0.113.80 dst=198.51.100.25 sport=443 dport=62011
  [ASSURED]
```

The two `src/dst` blocks are not two packet captures. They represent **original and reply tuples** managed by conntrack; the reply tuple contains the NAT public address/port the server must reply to. Confirm mappings against tool output and NAT rules/session tables on the exact device.

Seeing `[UNREPLIED]` right after sending SYN means conntrack has not seen a matching reply. **Do not conclude the server definitely failed to send SYN-ACK**; it may have taken another path.

### 8.3. Viewing Counts and Counters

```bash
# Table status in the active namespace/kernel.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Per-CPU or aggregate conntrack counters depending on tool/kernel.
sudo conntrack -S

# Configured TCP tracking timeouts and options.
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_tcp_loose
```

`nf_conntrack_count` near `nf_conntrack_max` suggests state-table pressure; however, a high ratio **does not by itself prove** any specific connection dropped. Combine with insert/drop error counters, kernel logs, firewall logs, and flow-level checks.

`nf_conntrack_tcp_timeout_established` is the **Linux conntrack** state timer, not an app socket or HTTP proxy timeout. Defaults vary by distro and can be overridden per zone/device. Never tweak it to "keep TCP alive" when the real fault is an asymmetric return path.

### 8.4. Scoped Event Monitoring

```bash
# Watch conntrack changes if authorized; can produce high volume.
sudo conntrack -E -p tcp
```

`conntrack -E` monitors events, can emit high output, and is subject to event-delivery/buffer limits. Run only briefly in authorized environments or rely on selective firewall logging. **Never run `conntrack -F` or `conntrack -D` to test fixes**: flushing/deleting breaks other flows and destroys evidence.

### 8.5. Network Namespaces, Zones, and Alternate Datapaths

Conntrack state depends on **network namespace**, zone, and datapath. On Kubernetes hosts, proxies, eBPF CNIs, or offload hardware may track state outside default `conntrack -L` visibility. Some flows offload or bypass netfilter by architecture.

If no entry appears:

1. Are you querying the **right router/firewall/node/namespace**?
2. Does the flow even traverse this conntrack datapath?
3. Are custom zones, `NOTRACK`, or eBPF/service-mesh tables involved?
4. Did the entry expire before you queried it?
5. Did packets actually reach this device per live routing?

**Missing entries on an arbitrary host** never prove the whole system lacks tracking.

## 9. Verifying Return Routes by the Actual Seen Source IP

### 9.1. On a Linux Server

```bash
# Interfaces/addresses and effective routes/rules.
ip -br -4 address
ip -4 rule show
ip -4 route show table all

# Direct connection: server replies to private client (no SNAT).
ip -4 route get 10.10.1.15

# With SNAT: server actually replies to public source IP.
ip -4 route get 198.51.100.25

# With multiple local source IPs, specify the source IP in the lookup.
ip -4 route get 198.51.100.25 from 203.0.113.80

# When VRFs/tables are used, run in the appropriate context per system.
```

A server route lookup might return:

```text
198.51.100.25 via 10.30.0.1 dev eth1 src 10.30.0.20
```

This is the **expected route**, not proof packets reached FW-A. To confirm wire traffic, capture on `eth1` and the next-hop router, correlating tuples. On servers with `iptables`/`nftables`, egress marking, containers, or reverse proxies, a context-free lookup may differ from live traffic.

### 9.2. VRF, Policy Routing, and ECMP

When routing depends on source/mark/VRF:

```bash
ip rule show
ip route show table all
ip -d link show
```

Inspect policies by source address, incoming interface, fwmark, or VRF. For instance, a server with `eth0` for management and `eth1` for data might route SYN-ACK out `eth0` due to source policy even though SYN arrived on `eth1`. Verify the **source IP the kernel selects for the reply** per socket and policy—never draw conclusions from a shell in another namespace.

ECMP can also pick a different return path because the reversed 5-tuple hashes differently. ECMP asymmetry can be stable per flow, unlike route flaps over time. When suspecting failover, align router/BGP/OSPF/interface logs with packet timestamps.

### 9.3. Do Not Forget IPv6

IPv6 needs no NAT to experience asymmetric routing. Stateful firewalls, policy routing, and IPv4-style `rp_filter` behave differently in IPv6. Measure IPv6 routes and ICMPv6/NDP/Packet Too Big on IPv6 flows—never apply IPv4 lookups to explain `AAAA` connections.

```bash
ip -6 route get 2001:db8:20::20
ip -6 rule show
ip -6 neigh show
```

Many setups run IPv6 stateful firewalls without NAT; no NAT does not eliminate the requirement for return traffic to hit the state owner.

## 10. Reverse-Path Filtering (`rp_filter`): Sources Dropped Before Reaching the App

On Linux IPv4, **reverse-path filtering (RPF)** checks whether an incoming packet's source IP is reachable back through the interface it arrived on. It is an anti-spoofing control that can trip up multi-interface or policy-routed hosts.

Common `rp_filter` modes:

| Value | General Meaning | Impact on Asymmetry |
|---|---|---|
| `0` | Disables `rp_filter` source validation | Not dropped by this check, though other firewalls may still drop |
| `1` | **Strict** reverse-path check: incoming interface must match kernel's best reverse path | Easily conflicts with valid asymmetric paths |
| `2` | **Loose** reverse-path check: source must be reachable via some interface | More tolerant of asymmetry while still validating reachability |

**Note:** Effective Linux policy typically combines `conf/all/rp_filter` and `conf/<iface>/rp_filter` (using the maximum of the two). Reading only one interface can miss the effective mode. Policy routing, marks, and options like `src_valid_mark` also affect validation.

### 10.1. Read-Only Commands

```bash
# Check global and per-interface modes.
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.default.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter

# If the system uses fwmark for routing decisions:
sysctl net.ipv4.conf.all.src_valid_mark
sysctl net.ipv4.conf.eth0.src_valid_mark
```

When SYN arrives on `eth1` while the kernel's best reverse route to the source exits `eth0`, strict RPF can drop the packet **before the application ever sees it**. Do not confuse this with conntrack `INVALID`/drops. Verify packets at the ingress interface, reverse routes, matching counters/logs, and effective sysctls.

**Never disable `rp_filter` system-wide** as a first troubleshooting step: it weakens anti-spoofing protection and can hide broken routing. If asymmetry is intentional by design, coordinate changes with networking/security and ensure alternative source protections exist.

## 11. Bidirectional Packet Capture: Pinpointing Where Packets Vanish

### 11.1. Picking Capture Points from the Diagram

Example with source NAT via FW-A:

```text
A = Client capture
B = FW-A inside
C = FW-A outside
D = Server ingress
E = Server egress/reply
F = FW-A outside reply
G = FW-A inside reply
H = Client receive
```

Capturing all eight points is rarely practical. Pick at least **two strategic points** to bisect the path: client and server; FW-A outside and server; or FW-A outside and FW-B outside.

### 11.2. Capturing TCP for the Right Endpoints and Relevant ICMP

On Linux with proper privileges:

```bash
# On client: exact target IP and TCP port.
sudo tcpdump -ni eth0 -tttt -s 0 -w client-tcp.pcap \
  'host 203.0.113.80 and tcp port 443'

# On firewall outside: watch public SNAT IP and server IP.
sudo tcpdump -ni wan0 -tttt -s 0 -w firewall-outside.pcap \
  '((host 198.51.100.25 or host 203.0.113.80) and tcp port 443) or icmp'

# On server: post-SNAT client is the public IP actually seen by server.
sudo tcpdump -ni eth1 -tttt -s 0 -w server-reply.pcap \
  'host 198.51.100.25 and tcp port 443'
```

Interface names and addresses are illustrative. If port 443 is DNATed to 8443 or terminated by a proxy/LB, filter by the **actual IP/port on each side**. Overly narrow filters can miss ICMP errors from routers, replies arriving on another interface, or unexpected translations.

**Capture timing caveat:** `tcpdump` on a Linux interface sees packets at specific points relative to netfilter hooks/NAT and can be affected by offloading. Never assume every firewall capture always shows "pre-NAT" on inside and "post-NAT" on outside; verify by comparing tuples and logs.

### 11.3. Path-Based Packet Analysis Table

| Observation | What Can Be Inferred | Next Check |
|---|---|---|
| Client sends SYN, server never sees it | Lost before server or bad capture | FW ingress/egress, route, NAT, LB |
| Server sees SYN, sends SYN-ACK, client never sees it | Fault on **return path**, translation, or capture | Server route→seen source, FW state, NAT mapping |
| FW-A outside sees outbound SYN, no returning SYN-ACK | Reply never reaches FW-A | Server-side route, FW-B, upstream router, ECMP |
| FW-B sees SYN-ACK yet drops per state policy | Evidence of stateful asymmetry at FW-B | Session owner, routing symmetry, sync |
| FW-A outside sees SYN-ACK, FW-A inside misses it | Likely drop/translation/policy on FW-A | NAT/session logs, hooks/filters, egress |
| FW-A inside sees SYN-ACK, client misses it | FW-A→client segment | Route/ARP/VLAN/host firewall/capture |
| Client gets SYN-ACK, sends ACK; TLS stalls | TCP progressed; issue in TLS or post-connect data path | ClientHello/ServerHello and TLS endpoint logs |
| Client gets HTTP 504 | An HTTP endpoint returned 504; client TCP connect did not fail | Gateway upstream timeout, backend traces |

Never draw conclusions from packet-dropping captures or unsynchronized clocks. If server capture shows a packet that client capture missed, check interfaces and offload before blaming an intermediate hop.

### 11.4. Tracking TCP Flags, Retransmissions, and TTL

```bash
# View SYN/SYN-ACK/FIN/RST inside the captured file.
tcpdump -nn -tttt -r client-tcp.pcap \
  'tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0'

# In Wireshark: common display filters.
```

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
icmp
icmpv6
tcp.stream == 1
```

TCP retransmissions show data/SYN went unACKed at the **sender**, yet do not pinpoint the dropping hop. Compare sequence/ACK numbers, timestamps, and 5-tuples across observation points (matching NAT mappings), alongside stateful-device logs.

### 11.5. Clock Sync and Correlating Flows Across NAT

A common snag: client capture shows source `10.10.1.15:51500`; server capture shows `198.51.100.25:62011`. You cannot match by source port when NAT rewrote it.

Collect:

1. NAT mapping or conntrack entry with timestamps.
2. Destination IP/port and protocol.
3. TCP sequence/ACK numbers and tight packet timing (with synced clocks).
4. Source/translated ports and interface/zone.
5. Request IDs/logs if a proxy terminates TCP (since TCP sequences are independent across proxies).

Without a NAT mapping, label the flows **"suspected match"** rather than claiming verified correlation.

## 12. Separating Asymmetry from MTU, Firewall Policy, and App Bugs

A connection can be asymmetrically routed and still succeed. Conversely, TCP handshake can finish cleanly and TLS then hang because large packets fail across a tunnel.

| Symptom | Asymmetric Routing / Conntrack? | Control Needed |
|---|---|---|
| SYN reaches server, SYN-ACK takes another path and FW-B drops | Strong if logs show drop due to missing state | FW-B capture and FW-A session |
| SYN-ACK returns to same FW-A yet skips reverse NAT | NAT state/rule/hook may be misconfigured | FW-A inside/outside tuples and mapping |
| TCP handshake finishes, ClientHello arrives, ServerHello/cert retransmits | More likely path/MTU/inspection than SYN-state asymmetry | Bidirectional TCP segment captures, ICMP Packet Too Big |
| Client gets immediate TCP RST on connect | Possibly listener reject, firewall, or LB | Who emitted RST; capture at server and middleboxes |
| TCP/TLS and HTTP complete, returning HTTP 503 | Do not blame TCP return path directly | Gateway/backend health, app logs |
| Fails only post-failover; old connections break, new ones work | State sync/conntrack/NAT mapping is a strong hypothesis | HA session replication logs, old/new flow mappings |
| All hosts on one VLAN fail | Possibly subnet-based route/NAT/ACL | Source/prefix routes, FW policies |
| Only IPv6 fails | Possibly separate IPv6 routing/stateful firewall | IPv6 routes, NDP, ICMPv6, policies |

**The aim is to falsify wrong hypotheses before editing config.** If client TCP/TLS finished and returned HTTP 502 from a proxy, analyze TCP/TLS on the **proxy→backend** leg separately rather than staring at the client's SYN.

## 13. Kubernetes, Egress NAT, and Service VIPs

In Kubernetes, the actual path may cross Pod namespaces, veth pairs, node networks, CNI overlays/eBPF, Service VIPs, `kube-proxy` or alternate datapaths, egress gateways, and NAT layers.

### 13.1. Illustrative Path

```text
Pod A 10.42.5.17:51500
   |
   | policy / veth / CNI
   v
Node A / service translation / SNAT?
   |
   | node IP or egress IP
   v
External firewall/NAT / VPN
   |
   v
Destination LB / Service
   |
   v
Backend
```

Depending on CNI mode, `kube-proxy`, eBPF, underlay routing, and Service policies, no single diagram fits every cluster.

### 13.2. What to Measure in Pods and Nodes

- Which DNS did the pod query, and which target IP did the app pick?
- Real pod source IP/port, route, and network namespace.
- Does the packet's source IP change when exiting the pod onto the node?
- Where might CNI/NetworkPolicy drop outbound or return traffic?
- Which conntrack table holds state: pod netns, node, egress gateway, firewall, or eBPF datapath?
- Do Service `externalTrafficPolicy`, DSR routing, or source preservation intentionally alter the return path?
- If Pods on node A fail while Pods on node B succeed, do routes, NAT states, or conntrack pressure differ across nodes?

### 13.3. Do Not Assume `conntrack -L` in a Pod Shows All State

Running `conntrack -L` inside a Pod cannot view state on the **node or external firewall**; Pods rarely even hold `CAP_NET_ADMIN`. In eBPF CNIs, state/translations may reside in BPF maps or appliances outside netfilter.

Work with owners privileged to inspect the **right datapath**; never alter NodePort, NetworkPolicy, or reboot nodes just because no entry appears inside a Pod.

## 14. Cloud Networks, Security Groups, and VPNs

In the cloud, paths can traverse virtual network route tables, Internet/NAT gateways, security groups, network ACLs, peering/transit gateways, load balancers, and firewall appliances.

Distinguish:

- **Stateful security groups / firewalls:** enforce platform-managed connection tracking or stateful policy.
- **Stateless network ACLs:** must explicitly allow both outbound and return traffic; they do not track state like stateful firewalls.
- **Managed NAT gateways:** translation state is managed by the provider; Linux `conntrack` is inaccessible.
- **Firewall appliances:** session state lives on the VM/appliance and requires route symmetry or state sync.
- **VPN/Transit:** can alter routes toward public SNAT IPs or private prefixes; check route tables on both ends of the tunnel.

Never assume every cloud shares identical default state behavior; inspect **flow logs, route attachments, effective policies, and NAT/LB metrics** on the deployed provider. A flow log `ACCEPT` does not prove replies were reverse-translated and delivered to the client.

## 15. Ten-Step Diagnostic Workflow for Return Paths and Stateful Devices

### Step 1 — Pick One Specific Failing Flow

Record timestamp with timezone, client process/namespace, source IP/port, destination hostname/IP/port, protocol, exact timeout/error, VPN/proxy, and request ID if present. If the client uses a proxy, the **actual TCP destination** may be the proxy, not the backend.

### Step 2 — Sketch Both Directions and Mark NAT

Diagram client→FW/router→server and server→FW/router→client. Write source/destination **pre- and post-SNAT/DNAT**, TCP/TLS termination points, and NAT owners.

### Step 3 — Verify Outbound Path

Does SYN leave the client? Do FW ingress/egress see SYN? Does the server/LB/backend receive SYN? If the server never sees SYN, do not investigate the return path yet; bisect outbound routing and firewalls first.

### Step 4 — Verify Return Path

Does the server emit SYN-ACK, ACK, or application responses? Which interface do replies exit, toward which IP **as seen by the server**? Where do next-hop routers forward it? Does it reach the **state/NAT owner**?

### Step 5 — Check Conntrack/Session on the Right Device

On the FW/NAT/LB owning state:

- Original/reply tuples, NAT mapping, zone/VRF.
- Was the entry created, reply seen, and assured?
- Drop/reject reasons, interfaces/rules/counters/timeouts.
- HA state sync and failover events if applicable.
- Does a competing entry exist on another firewall that replies traverse?

### Step 6 — Check Routes and Source Validation

Look up the server's route toward the post-NAT source IP; inspect policy routing/VRFs, ECMP, and source-address selection. On multi-homed Linux hosts, check strict `rp_filter` mode and drop signals. For IPv6, use matching tools/architecture.

### Step 7 — Separate Path Shift from State Expiration

Did failures start after a route failover, after idle intervals, or always? If post-failover, check session sync and old flows. If post-idle, check conntrack/NAT timeouts. If fresh TCP connections also fail, prioritize routes/listeners/firewalls over stale reuse.

### Step 8 — Inspect Upper Layers If TCP Completes

Once TCP has SYN/SYN-ACK/ACK, check TLS ClientHello/ServerHello and certificates; if TLS is clean, read HTTP/gRPC statuses and backend logs. Never blame a missing SYN-ACK for an HTTP 504 when evidence contradicts it.

### Step 9 — Propose a Scoped Change with Rollback

For example, symmetric routing for a prefix through FW-A, HA session sync, or DSR-compliant policy if intended. Apply only after owners assess impact on **security, NAT state, existing flows, and failover**.

### Step 10 — Re-Measure Both Directions

Repeat with the same source, IP, port, path, and protocol; verify SYN, SYN-ACK, TCP/TLS/HTTP, NAT tuples, session entries, latency/packet loss. Simultaneously watch unrelated flows, resource pressure, and error rates post-change.

## 16. Six Real-World Scenarios

### Scenario A — SYN Reaches Backend, SYN-ACK Exits via Another Firewall

**Symptoms:** Client hits TCP 443 timeout. Server capture shows client SYN; server sends SYN-ACK out `eth1` toward FW-B. FW-A has the original SYN conntrack entry marked `[UNREPLIED]`. FW-B logs drop for nonexistent session.

**Explanation:** Evidences asymmetric routing **disrupting a stateful device**. FW-A holds outbound state; FW-B gets replies without matching state. Verify route selection and policy on FW-B.

**Verification:** server `ip route get <source-seen>`, route/VRF/ECMP, firewall logs and session tables on both FWs; capture at SYN-ACK time. Owners then restore route symmetry, enable state sync, or permit asymmetry **by architecture**—never open the entire firewall.

**Properly scoped conclusion:** "TCP SYN reached the server and SYN-ACK was dropped at FW-B due to missing session logs; cause is the return path bypassing the state owner or missing state sync," provided all evidence matches that exact flow.

### Scenario B — SNAT Flow Exits FW-A, Reply Returns to FW-B

**Symptoms:** Server sees source `198.51.100.25:62011` and replies there; FW-A holds the mapping back to `10.10.1.15:51500`. Post-failover BGP/routing shifts the public SNAT IP prefix toward FW-B, which lacks the mapping.

**Explanation:** Even if FW-B permits the traffic, it **does not know the reverse translation** back to the private client. Looking up routes to `10.10.1.15` from the server measures the wrong address; the server sends to `198.51.100.25`.

**Tests:** check server route to the public source, NAT/session tables on FW-A/B, BGP/route-change timestamps, and bidirectional captures. Check mapping migration/sync on failover. Never force the server to reply straight to private sources unless designed to.

### Scenario C — Strict `rp_filter` on Multi-Homed Linux

**Symptoms:** Server has `eth0` and `eth1`. Client TCP packets arrive on `eth1` in `tcpdump`, yet the process never receives them or emits SYN-ACK; best reverse route to the source exits `eth0`.

**Hypothesis:** IPv4 strict RPF on `eth1` drops the packet before conntrack/socket delivery.

**Verification:** check `rp_filter` on `all` and `eth1`, source routes/rules/tables, drop counters/logs, interface packets, and local sockets. Control-test packets arriving via the interface matching the reverse path in a lab.

**What not to do:** disable `rp_filter` in production immediately to "test" without authorization and anti-spoofing safeguards. Design source policies/VRFs or an approved filter mode with security review.

### Scenario D — Kubernetes Pod Fails on Node A, Works on Node B

**Symptoms:** Two Pods in the same Service/deployment call an external API. Pod on node A times out intermittently; Pod on node B succeeds. DNS and target IP match; post-SNAT source differs by node.

**Hypothesis:** Routing, NAT state, conntrack table, egress policy, or CNI datapath differs on node A—not necessarily a broken external API.

**Tests:** capture at Pod/node A and B, record post-SNAT sources, conntrack count/max/stats on the true state owner, routes/NetworkPolicies/egress GW, and external flow logs. If node A nears conntrack capacity, gather drop/`insert_fail` and resource evidence rather than claiming saturation from count alone.

**Conclusion:** Scope by **node/egress path** instead of editing cluster-wide DNS when DNS returns the same target.

### Scenario E — Firewall Failover Kills Old Connections While New Ones Succeed

**Symptoms:** After 09:07, TCP connections open pre-failover reset/time out; new connections to the same backend succeed.

**Hypothesis:** Old firewall session state/NAT mappings failed to sync to the new unit, or flow pinning shifted; also check whether the device intentionally closed connections while draining.

**Tests:** failover events, session sync success/failure, old/new device NAT mappings, captures of old flows and new TCP connections, FIN/RST/ACK, and route-change timestamps. Separate **old-connection state loss** from a **general routing failure**.

**Remediation direction:** validate stateful failover capabilities and NAT limits, ensure traffic aligns with its state owner, or confirm apps handle safe reconnect/retry. Never flush conntrack to "clean up."

### Scenario F — DNAT VIP with Unsuitable Direct Backend Return Path

**Symptoms:** Client SYN targets `203.0.113.80:443`, LB DNATs to `10.30.0.20:8443`; backend replies directly from `10.30.0.20:8443` via another gateway, bypassing reverse DNAT. Client never completes TCP.

**Hypothesis:** NAT-based LB requires reverse translation, yet return routing bypasses the LB. Also rule out **intentional DSR**.

**Tests:** confirm LB mode (NAT/DSR/TCP proxy), capture LB inbound/outbound, backend egress, backend return route to client, and reply source IP. In NAT mode, route replies via the NAT owner or apply an approved architectural change. In DSR mode, verify VIP/source addresses and compatible stateful policies without blindly forcing traffic back through the LB.

## 17. Quick Decision Flowchart

```text
Client hits TCP timeout/reset or HTTPS fails
      |
      v
Identify real IP/port/flow, proxy/NAT, and timestamp
      |
      v
Did SYN leave the client?
      |
     No --> app/socket/route/policy on client
      |
     Yes
      v
Did server or TLS endpoint receive SYN?
      |
     No --> bisect outbound: gateway, FW, NAT, LB, route
      |
     Yes
      v
Did server send SYN-ACK?
      |
     No --> listener, host firewall/rp_filter, TCP stack, policy
      |
     Yes
      v
Which interface/IP (post-SNAT) does SYN-ACK target?
      |
      v
Does it return to the right NAT/state owner?
      |
     No --> asymmetric route/ECMP/failover/DSR design
      |     check FW-B state and mapping
      |
     Yes
      v
Does reverse NAT/forwarding return to client?
      |
     No --> state timeout, policy/rp_filter, NAT mapping,
      |     conntrack invalid/drop, egress route
      |
     Yes
      v
Did client receive SYN-ACK and complete TCP?
      |
     No --> final hop, client firewall, capture/ACK
      |
     Yes
      v
Inspect TLS -> HTTP/gRPC -> business logic
```

**Note:** This diagram structures questions, not an automated root-cause solver. A TCP proxy can accept SYN and open a second connection; trace the flowchart **per leg**. An established flow breaking post-idle requires tracing **data/ACK/FIN/RST**, not expecting a fresh SYN.

## 18. Incident Report Template

The example below is entirely hypothetical; timestamps, IPs, and figures are for training:

```text
Incident              : TCP 443 timeout from subnet A after firewall failover
Time                  : 2026-12-08 09:05–09:20 ICT (UTC+07:00)
Actual source         : 10.10.1.15:51500, host A, VLAN 20
Application target    : api.example.com -> 203.0.113.80:443
IP family/protocol    : IPv4 / TCP 443 / HTTPS
SNAT mapping          : 10.10.1.15:51500 -> 198.51.100.25:62011
Expected state owner  : FW-A, inside/outside interfaces confirmed
Outbound path         : A -> GW-A -> FW-A -> Internet -> server
Actual return path    : Server -> R2 -> FW-B -> ... (per capture/logs)
Conntrack FW-A        : Original SYN entry, [UNREPLIED] at observation time
FW-B state/log        : Reply SYN-ACK dropped, missing session state
Server-side capture   : Received SYN, sent SYN-ACK to 198.51.100.25:62011
Client capture        : SYN retransmissions, no SYN-ACK received
Failover/routing log  : Route to 198.51.100.25 shifted via FW-B at 09:07
Conclusion            : Return path via FW-B lacks mapping/session ownership
Not yet verified      : Whether state sync failed; full scope of affected flows
Next tests            : Inspect HA sync and NAT session mappings between FW-A/FW-B
Proposed remediation  : Network/security owners review route ownership/stateful failover
Safety requirement    : Do not flush conntrack; do not widen rules blindly
Post-fix check        : Capture bidirectional SYN/SYN-ACK/ACK, verify NAT translation,
                        TCP/TLS/HTTP success, error rate, and unrelated flows
```

### 18.1. Handoff Checklist for Network/Security Teams

- **Flow identity:** original 5-tuple, post-NAT tuple, timezone, and timestamps.
- **Path:** source, gateway, VRF, outbound route, return route, and stateful devices.
- **Conntrack:** original/reply tuples, NAT owner, state, timeouts, and drop reasons if any.
- **Captures:** interfaces/edges captured, filters, clock sync, and capture blind spots.
- **Application:** how far DNS/TCP/TLS/HTTP progressed, request/transaction IDs.
- **Requested checks:** verify session sync, return routing, NAT ownership, `rp_filter`, or specific policy.
- **Risks:** unrelated flows affected by route, NAT, firewall, or state-timeout changes.
- **Expected outcome:** post-fix replies traverse the state owner and clients complete TCP/TLS/HTTP—not just a passing ping.

## 19. Common Mistakes

- **"Server got SYN so outbound and return paths are both healthy."** You only proved the outbound path to the server.
- **"Traceroute A→B matches design, so B→A matches too."** IP routing can be asymmetric; traceroute probes can also hit different ECMP/ICMP paths.
- **"Asymmetry is always an error."** It can be valid if stateful policies, NAT, and DSR are designed for it.
- **"FW-B never saw SYN so it definitely drops all SYN-ACKs."** Depends on rules, loose conntrack mode, and state sync; check actual logs/captures.
- **"Conntrack `[UNREPLIED]` proves the server didn't reply."** Replies may have gone through another device.
- **"Socket `ESTABLISHED` proves NAT state still exists."** Endpoint kernels do not know when a middlebox silently expires an entry.
- **"NAT always preserves source port."** Ports are frequently rewritten.
- **"Server must route back to the client's original private IP."** Under SNAT, the server replies to the post-NAT source IP.
- **"DNAT is like a TCP proxy."** NAT and proxies have distinct connection boundaries.
- **"DSR bypassing the LB is a bug."** Direct return can be the intended design.
- **"Firewall `ALLOW` means the client received the response."** Still verify egress captures and return paths.
- **"No conntrack entry inside the Pod means no conntrack on the node."** Wrong observation point/namespace/datapath.
- **"`INVALID` always means asymmetry."** `INVALID` has many causes including timeouts, sequences, malformed packets, and resources.
- **"High Count/Max proves drops."** Requires counters, logs, and flow-level evidence.
- **"Disable `rp_filter` to fix any asymmetry."** Weakens anti-spoofing defenses.
- **"Flush conntrack to test."** Can break system-wide connections; improper diagnostic practice.
- **"Capturing one interface pinpoints the drop."** Compare both sides, NAT tuples, timestamps, and capture filters.
- **"Only IPv4 has stateful return-path issues."** IPv6 still uses stateful firewalls and asymmetric routing.
- **"TCP connect works so TLS/HTTP must work."** Connections can fail at upper layers.
- **"Change routing, firewall, and NAT simultaneously."** Destroys causal isolation and increases outage risk.

## 20. Self-Assessment Exercises

### Exercise 1 — SYN Reaches Server Yet Client Times Out

Server capture shows SYN and SYN-ACK leaving `eth1`; client capture shows only SYN retransmissions. Can you conclude DNS failed?

**Answer:** No evidence of DNS failure; the client resolved an IP and sent SYN to the right endpoint in the test. Prioritize the return path: route from server to the source seen by the server, firewall/NAT owner, inter-hop captures, and client ingress.

### Exercise 2 — What Is `[UNREPLIED]`?

FW-A shows an `[UNREPLIED]` conntrack entry while server logs/captures prove SYN-ACK was sent. Do these records contradict?

**Answer:** No. FW-A has not seen a matching reply; the reply may have traversed FW-B or dropped before reaching FW-A. Check return routing, state owner, and captures.

### Exercise 3 — SNAT Changes Which Route to Look Up

Original client `10.10.1.15` is SNATed to `198.51.100.25`. On the server, which address must you look up for the reply route?

**Answer:** First trace the route toward **`198.51.100.25`**, the source the server actually sees. Then check the mapping on the NAT owner back to `10.10.1.15` and internal routing to the client.

### Exercise 4 — Stateful Firewall vs. Stateless ACL

Outbound goes through FW-A, return goes through FW-B. FW-B has a stateless ACL permitting replies without requiring conntrack state, and routing works. Must you force both directions through FW-A?

**Answer:** Not mandatory. Asymmetry can be valid when policy and translation do not rely on centralized state on FW-A. Verify architecture, anti-spoofing/observability requirements, and NAT before touching routes.

### Exercise 5 — Linux Strict `rp_filter`

A multi-homed server receives SYN on `eth1`, while the best reverse route to the source exits `eth0`, and effective `rp_filter` is strict. Which hypothesis to test?

**Answer:** Source validation may drop SYN before socket delivery; inspect `all` and `eth1` configs, routes/policies, and counters/logs. Never disable `rp_filter` in production without approval and alternative anti-spoofing controls.

### Exercise 6 — SNAT State Expires After Idleness

A TCP connection is reused after 10 minutes. Client/server kernels both show `ESTABLISHED`, yet no ACKs return and gateway logs show NAT state deleted. Is asymmetric routing necessarily the cause?

**Answer:** No. This may be **NAT session expiry even with an unchanged return path**. Verify on the old flow, expiry events, retransmissions, and a fresh TCP control. Fixes may involve pooling/keepalives/timers by design rather than changing routes.

### Exercise 7 — DNAT or DSR?

An LB receives requests on a VIP, backends reply directly to clients, and the service works. Should you force backends to reply through the LB for "symmetry"?

**Answer:** Not yet. If the LB intentionally runs properly designed DSR, direct return is expected. Only suspect a fault if the LB runs in NAT mode requiring reverse translation and replies bypass the NAT owner. Confirm LB mode and reply source IP first.

### Exercise 8 — Why Is Conntrack Empty Inside a Pod?

A Pod lacks privileges to read conntrack and the cluster runs an eBPF CNI. Can you conclude the node keeps no NAT state?

**Answer:** No. State may live in the node namespace, egress gateway, firewall, or BPF datapath, invisible to `conntrack -L` inside a Pod. Locate the true state holder before querying.

### Exercise 9 — Failover and Session Sync

Post-failover, existing connections reset while new connections succeed. Which two state-related causes should you check first?

**Answer:** Session/conntrack/NAT mappings failed to sync to the new unit, or route/flow ownership shifted so old flows hit an owner lacking state. Correlate failover logs, original/reply tuples, and old/new captures; also check whether the unit intentionally sent resets while draining.

### Exercise 10 — Reading HTTP Status in Return-Path Incidents

The client receives HTTP 504 from the gateway after frontend TLS succeeded. Did client→gateway SYN-ACK get lost?

**Answer:** No. The client received HTTP 504 over a functioning connection. If suspecting return-path/conntrack issues, inspect the **gateway→backend** leg—including upstream TCP, NAT/routing, and backend replies—rather than blaming the frontend.

---

**Key takeaways:** For NAT/conntrack and asymmetric routing, ask in order: **(1) Which interfaces, routers, and firewalls do outbound and return packets cross? (2) What are the actual pre/post-SNAT/DNAT sources and destinations? (3) Which device owns the session/NAT mapping? (4) Do replies return to the right state owner or follow valid sync/DSR? (5) Where are packets actually dropped/reset per captures and logs, versus simply unobserved? (6) Once TCP clears, do TLS/HTTP/gRPC succeed?** Choose safe remediations from those evidenced answers instead of editing routes, firewalls, or flushing conntrack by guesswork.
