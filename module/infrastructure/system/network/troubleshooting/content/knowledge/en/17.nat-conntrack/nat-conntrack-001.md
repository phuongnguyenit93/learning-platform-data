# Tracking Addresses and Ports Before and After SNAT or DNAT

## Learning Objectives

In the **NAT and Conntrack** chapter of the **NETWORK_TROUBLESHOOTING** module, a network issue is easily misdiagnosed when the IP address and port sent by the client **differ** from the IP address and port received by the server. A TCP connection may succeed on the client → gateway segment but fail on the gateway → backend segment; captures taken on two interfaces may look like two separate flows even though they belong to the **same NAT session**. Reports such as "the server does not see the client IP," "SYN goes out but SYN-ACK never returns," "unexpected port changes," or "fails only after an idle period" often require reading **NAT mappings and conntrack** in both directions.

This lesson guides you through tracking **source IP, source port, destination IP, and destination port** before and after **SNAT** or **DNAT**, explaining how the Linux/netfilter kernel records session state and applies reverse translation on the reply path. The material aligns with the diagnostic workflow **DNS → IP/routing → TCP/UDP → TLS → HTTP**, using logs, state-inspection tools, and bounded packet captures without modifying configuration by guesswork.

After completing this lesson, you will be able to:

1. Read a **5-tuple** (protocol, source IP:port, destination IP:port) to identify a flow and recognize which fields change under NAT.
2. Distinguish **SNAT**, **DNAT**, **PAT/NAPT**, **MASQUERADE**, hairpin NAT, and combined SNAT + DNAT cases.
3. Diagram **both directions** of a connection before/after NAT, including reverse-translated return packets.
4. Read **conntrack original tuple, reply tuple, state, and timeout**, avoiding confusing them with the four address fields on a specific interface.
5. Understand the observation points **ingress/egress, PREROUTING/POSTROUTING**, the forward path, and the local output path in netfilter.
6. Use `ip route`, `ss`, `conntrack`, `nft`/`iptables`, `tcpdump`, and firewall/LB logs within safe operational scope.
7. Identify failures potentially caused by **NAT mapping expiration, port exhaustion, conntrack table saturation, asymmetric routing, misconfigured hairpinning, and incomplete packet captures**.
8. Write reports with evidence scoped to the **exact flow, direction, and timestamp**, along with the conditions requiring further verification.

> **Principle:** NAT rewrites the address or port of an **IP packet**; it does not by itself determine whether DNS, TLS, or HTTP succeeds. If a server does not respond, inspect the address/port the server **actually receives**, the return path, and session state rather than editing NAT rules based on a single ping line or error log.

## 1. Starting from the 5-Tuple: Which Flow Is Being Tracked?

A TCP or UDP flow is commonly described by five components:

~~~text
(protocol, source IP, source port, destination IP, destination port)

Example:
(tcp, 10.10.1.25, 51514, 203.0.113.20, 443)

Interpretation:
10.10.1.25:51514  --TCP-->  203.0.113.20:443
~~~

In TCP, a connection is identified by its transport endpoints and transitions through SYN, ESTABLISHED, and FIN/RST states. In UDP, there is no TCP handshake: a conntrack system may **create state from observed datagrams** and rely on timers to recognize reply packets.

### 1.1. Which Address Is Pre-NAT?

You must specify **before or after at which interface and in which direction**. For example:

- **LAN side of the gateway:** `10.10.1.25:51514 → 203.0.113.20:443`.
- **WAN side of the gateway after SNAT/PAT:** `198.51.100.5:40117 → 203.0.113.20:443`.
- **Reply packet from the Internet before reverse translation:** `203.0.113.20:443 → 198.51.100.5:40117`.
- **Reply packet after the gateway reverse-translates back to LAN:** `203.0.113.20:443 → 10.10.1.25:51514`.

This is one connection, yet snapshots show **different endpoint pairs** on the two sides of NAT. If you only compare IPs/ports without knowing the capture location, you might mistake these four snapshots for four separate connections.

### 1.2. Distinguishing Source Port, Destination Port, and Stream ID

- **Source port** is the TCP/UDP source port of the packet at the observation point; PAT may rewrite it.
- **Destination port** is the TCP/UDP destination port; DNAT/port forwarding may rewrite it, for example public 443 → private 8443.
- **TCP sequence/ACK** or **HTTP/2 stream ID** are distinct fields; a NAT port rewrite **does not mean** TCP sequence numbers are reset or a new HTTP/2 stream is created.
- **ICMP Echo** has no TCP/UDP source/destination ports. When tracking ICMP across NAT, tools may use identifier/type/code to maintain state depending on the implementation; do not force the TCP 5-tuple model onto every protocol.
- With **IPv6**, many networks route directly without NAT; only assume NAT if the system is actually configured for it. Determine IPv4 vs. IPv6 before investigating.

The ranges `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` in this lesson are **documentation-only addresses**, not real production public addresses.

## 2. How Do SNAT, DNAT, PAT, and MASQUERADE Differ?

| Mechanism | Attributes Modified | Typical Use Case | What to Watch Out For |
| --- | --- | --- | --- |
| **SNAT** | Source IP, sometimes source port | LAN hosts reaching the Internet via a shared egress IP | The server sees the translated IP/port, not the original source |
| **DNAT** | Destination IP, sometimes destination port | Public VIP:443 forwarded to backend private:8443 | The backend sees the post-DNAT destination |
| **PAT/NAPT** | NAT with port translation to distinguish multiple flows | Many hosts sharing a single public IP:port space | The port **may** change on collision or by policy |
| **MASQUERADE** | SNAT variant typically using the egress interface address | Dynamic egress IP, LAN gateway | Source address depends on interface/state |
| **Hairpin NAT / NAT reflection** | Internal client calls a public VIP and is routed back to an internal backend | Hosts on the same network using the service's public hostname | Usually requires checking DNAT, return path, and possibly SNAT |
| **Double NAT / CGNAT** | Two or more translation layers | CPE → ISP CGNAT, multi-tier WAN | Mappings differ per device; each hop must be traced |

**SNAT ≠ always rewriting the port.** A NAT device may try to preserve the source port if it is valid and free of conflicts; PAT may allocate a new port. Therefore, never treat an unchanged port as proof of "no NAT." **DNAT ≠ always rewriting the destination port**: it can rewrite only the IP while keeping port 443.

**NAT ≠ load-balancing proxy.** DNAT typically modifies IP/transport headers and forwards packets; an **L7 reverse proxy** may terminate client TCP/TLS/HTTP and open a separate TCP connection to the backend. With an L7 proxy, you must analyze **two sessions**, rather than trying to find a single conntrack tuple linking two independent TCP connections.

## 3. SNAT/PAT Example: Tracing All Four Observation Points

Suppose:

| Component | Illustrative Value |
| --- | --- |
| LAN Client A | `10.10.1.25:51514` |
| Gateway IP on LAN | `10.10.1.1` |
| Gateway public egress | `198.51.100.5` |
| Internet Server B | `203.0.113.20:443` |
| Port selected by NAT | `40117` |
| Protocol | TCP |

### 3.1. Outbound Packet A → B

~~~text
Client A                       NAT Gateway G                         Server B
10.10.1.25:51514               public 198.51.100.5                    203.0.113.20:443
       |                                |                                      |
       | TCP SYN                       |                                      |
       | src=10.10.1.25:51514          |                                      |
       | dst=203.0.113.20:443          |                                      |
       |------------------------------>|                                      |
       |                                | SNAT: rewrite source                 |
       |                                | 10.10.1.25:51514                    |
       |                                |   → 198.51.100.5:40117              |
       |                                | TCP SYN                              |
       |                                | src=198.51.100.5:40117              |
       |                                | dst=203.0.113.20:443                |
       |                                |------------------------------------->|
~~~

In this example, **source IP and source port change**; **destination IP and destination port remain unchanged**.

| Capture Point | Source | Destination |
| --- | --- | --- |
| A: immediately before gateway/NAT (LAN ingress) | `10.10.1.25:51514` | `203.0.113.20:443` |
| B: after NAT (WAN egress) | `198.51.100.5:40117` | `203.0.113.20:443` |

If PAT preserves the port in another flow, B could be `198.51.100.5:51514`; you must **read the actual mapping**, never guess the port solely from the public address.

### 3.2. Reply Packet B → A

~~~text
Server B                              Gateway G                            Client A
   |                                      |                                    |
   | TCP SYN-ACK                          |                                    |
   | src=203.0.113.20:443                 |                                    |
   | dst=198.51.100.5:40117               |                                    |
   |------------------------------------->|                                    |
   |                                      | Reverse SNAT mapping               |
   |                                      | public dst → internal dst          |
   |                                      | src=203.0.113.20:443                |
   |                                      | dst=10.10.1.25:51514                |
   |                                      |-----------------------------------> |
~~~

| Capture Point | Source | Destination |
| --- | --- | --- |
| C: Internet → WAN ingress before reverse translation | `203.0.113.20:443` | `198.51.100.5:40117` |
| D: LAN egress after reverse translation | `203.0.113.20:443` | `10.10.1.25:51514` |

**Conclusion from the diagram:** server B never sees the private source `10.10.1.25` in this connection. If the backend access log records source `198.51.100.5`, that **can be normal SNAT behavior** and does not by itself prove header spoofing or proxy misbehavior.

### 3.3. Cross-Check Table Must Record Both Directions

~~~text
SNAT A->B:
  Original forward: 10.10.1.25:51514  -> 203.0.113.20:443
  Translated out:   198.51.100.5:40117 -> 203.0.113.20:443

Reply B->A:
  Return at WAN:    203.0.113.20:443 -> 198.51.100.5:40117
  Restored at LAN:  203.0.113.20:443 -> 10.10.1.25:51514
~~~

A measurement **only on WAN** does not directly identify who A is without a corresponding conntrack mapping or log. A measurement **only on LAN** does not reveal which public source/port was used. That is why correlation requires **timestamp, 5-tuple, and NAT state**.

## 4. DNAT/Port Forwarding Example: Tracking Destination IP and Port

Suppose an external user calls a public VIP:

| Component | Illustrative Value |
| --- | --- |
| External Client X | `198.51.100.77:53000` |
| Public VIP at gateway G | `203.0.113.10:443` |
| Private Backend S | `10.20.0.8:8443` |
| Policy at G | DNAT VIP:443 → S:8443 |
| Protocol | TCP |

### 4.1. Outbound Packet client → VIP → backend

~~~text
Client X                          Gateway G                       Backend S
198.51.100.77:53000              VIP 203.0.113.10:443             10.20.0.8:8443
     |                                  |                                   |
     | SYN                              |                                   |
     | src=198.51.100.77:53000         |                                   |
     | dst=203.0.113.10:443            |                                   |
     |--------------------------------->|                                   |
     |                                  | DNAT destination:                 |
     |                                  | 203.0.113.10:443                 |
     |                                  |     → 10.20.0.8:8443             |
     |                                  | SYN                               |
     |                                  | src=198.51.100.77:53000          |
     |                                  | dst=10.20.0.8:8443               |
     |                                  |---------------------------------->|
~~~

| Point | Source | Destination |
| --- | --- | --- |
| A: WAN ingress before DNAT | `198.51.100.77:53000` | `203.0.113.10:443` |
| B: LAN egress after DNAT | `198.51.100.77:53000` | `10.20.0.8:8443` |

In this **DNAT-only** example, the source remains the real IP of client X. The backend can see that source at the IP layer if packets arrive directly and no other proxy/SNAT sits on the path.

### 4.2. Reply Packet backend → client

~~~text
Backend S                           Gateway G                       Client X
   |                                     |                                |
   | SYN-ACK                             |                                |
   | src=10.20.0.8:8443                  |                                |
   | dst=198.51.100.77:53000             |                                |
   |------------------------------------>|                                |
   |                                     | Reverse DNAT on reply path:    |
   |                                     | backend src → VIP src          |
   |                                     | src=203.0.113.10:443            |
   |                                     | dst=198.51.100.77:53000          |
   |                                     |-------------------------------> |
~~~

| Point | Source | Destination |
| --- | --- | --- |
| C: from backend, before reverse NAT | `10.20.0.8:8443` | `198.51.100.77:53000` |
| D: WAN egress after reverse DNAT | `203.0.113.10:443` | `198.51.100.77:53000` |

If the backend sends replies **via a different path bypassing gateway G**, the client may receive packets from `10.20.0.8:8443` (typically unroutable across the Internet) or receive nothing; **reverse DNAT never happens at G**. This is a common cause of **SYN reaching the backend while the TCP handshake never completes**.

### 4.3. Checking the Backend's Return Route

On the backend, ask:

- Will the route to `198.51.100.77` go through G or a different gateway?
- Is there policy routing, ECMP, VPN/VRF, or a static route causing SYN-ACK to bypass G?
- Does G see the incoming SYN, and does the backend send SYN-ACK?
- Does the return hop apply another SNAT/DNAT that alters the flow?
- Does the conntrack entry on G still exist when the reply arrives?

**Do not edit the DNAT rule merely because the backend's SYN-ACK does not reach the client.** Check the **return path** and state mapping first.

## 5. Reading Conntrack Original Tuple and Reply Tuple on Linux

**Conntrack** is the netfilter/Linux flow-state tracking mechanism and can store information used for NAT. An entry typically contains an **original direction tuple** (the initiator side as conntrack sees the flow) and a **reply direction tuple** (the response side conntrack uses to match the flow). When NAT is applied, the two tuples are **not necessarily simple address/port reversals** of one another.

### 5.1. Conntrack Example for SNAT

The record below is an **illustrative structural output**, not output from a live command run:

~~~text
tcp 6 431999 ESTABLISHED \
  src=10.10.1.25    dst=203.0.113.20 sport=51514 dport=443 \
  src=203.0.113.20 dst=198.51.100.5 sport=443   dport=40117 \
  [ASSURED] mark=0 use=1
~~~

Reading each part:

| Field | Interpretation |
| --- | --- |
| `tcp 6` | Protocol TCP, IP protocol number 6 |
| `431999` | Remaining timeout in the unit/display format of conntrack-tools, changing over time |
| `ESTABLISHED` | TCP state tracked by conntrack; does not prove the HTTP application returned data |
| Tuple 1 `src=10.10.1.25 dst=203.0.113.20 sport=51514 dport=443` | **Original tuple** in the initiating direction before SNAT in the example |
| Tuple 2 `src=203.0.113.20 dst=198.51.100.5 sport=443 dport=40117` | **Reply tuple**, matching packets returning to the post-SNAT public IP:port |
| `[ASSURED]` | Conntrack state/certainty flag; implementation/protocol-dependent, not a data delivery SLA |
| `mark=0 use=1` | Environment/version-dependent metadata, not the byte count exchanged |

**Very important note:** the second tuple of the record is **not** "the packet the server sends back after reverse NAT on the LAN." It describes the expected reply direction in conntrack; as the reply traverses G, NAT translates it to destination `10.10.1.25:51514` on LAN egress.

### 5.2. Conntrack Example for DNAT

~~~text
tcp 6 431999 ESTABLISHED \
  src=198.51.100.77 dst=203.0.113.10 sport=53000 dport=443 \
  src=10.20.0.8     dst=198.51.100.77 sport=8443 dport=53000 \
  [ASSURED] mark=0 use=1
~~~

How to read it:

- **Original tuple**: client `198.51.100.77:53000` calls VIP `203.0.113.10:443`.
- **Reply tuple**: conntrack matches the response from backend `10.20.0.8:8443` to client `198.51.100.77:53000`.
- When the reply leaves WAN through the same gateway, reverse DNAT makes the source IP/port on the wire become VIP `203.0.113.10:443`.

Do not assume "two tuples mean two independent NAT operations" or "the second tuple shows the final IP after leaving WAN." To know what a packet looks like at an interface, examine captures on that interface and the hook order.

### 5.3. How to Deduce Which Tuple Was Modified

Arrange original and reply as corresponding opposing directions:

~~~text
No NAT:
  Original: A:a -> B:b
  Reply:    B:b -> A:a

SNAT A:a -> P:p:
  Original: A:a -> B:b
  Reply:    B:b -> P:p

DNAT V:v -> S:s:
  Original: C:c -> V:v
  Reply:    S:s -> C:c
~~~

In standard forwarding with a single SNAT or DNAT, the difference between the mirrored pair reveals which direction was translated. However, **double NAT, hairpinning, policy routing, conntrack zones, helpers, or L7 proxies** can make situations more complex. Do not look at a single flag and ignore wire-level data.

### 5.4. Conntrack State Does Not Equal TCP/Application State

- A newly recorded flow may carry states such as **NEW**, **UNREPLIED**, or tracked TCP states depending on the tool and version.
- A UDP flow can be tracked by conntrack and become **replied/assured** per policy, even though **UDP has no TCP handshake**.
- TCP **ESTABLISHED** in conntrack does not prove a TLS handshake, HTTP 200 status, or backend business transaction succeeded.
- **[UNREPLIED]** suggests conntrack has not yet seen a matching reply packet at that point, not that the packet failed to reach the server.
- **[ASSURED]** is a conntrack flag, not a guarantee of zero packet loss or application health.

If no conntrack entry is visible, the flow may **not pass through that namespace/gateway**, the connection may have timed out/been evicted, hardware/flow offload may be active, a different conntrack zone or NOTRACK rule may apply, or the search used the wrong tuple. **Not seeing an entry in one command** is insufficient to conclude the gateway is not performing NAT.

## 6. Processing Order of DNAT, Routing, and SNAT in Netfilter

For **IPv4 forwarded traffic** traversing a typical Linux gateway using netfilter NAT:

~~~text
Ingress interface
    |
    v
PREROUTING: conntrack identifies the flow; DNAT may occur
    |
    v
Routing decision (inspects post-DNAT destination)
    |
    v
FORWARD: filter policy for forwarded traffic
    |
    v
POSTROUTING: SNAT/MASQUERADE may occur
    |
    v
Egress interface
~~~

**Key points:**

- **DNAT typically occurs before the routing decision** in `PREROUTING` for forwarded traffic: the gateway needs the **post-DNAT destination** to choose the route toward the private backend.
- **SNAT typically occurs after the routing decision**, near `POSTROUTING` before leaving the egress interface.
- Packets **originating from the gateway itself** traverse the **local OUTPUT** path and associated hooks, which is not identical to forwarded traffic.
- NAT is **stateful** in typical netfilter deployments: the mapping is usually established when the flow starts, and conntrack is then used to handle subsequent packets and the reply direction.

**Do not equate** `PREROUTING` with "packet capture before NAT" across all kernel/bridge/tunnel contexts. `tcpdump` on NIC ingress generally provides an early view of the packet and post-forwarding egress usually shows the modified packet, but **offload, bridges, namespaces, tunnels, virtual interfaces, XDP/TC, and hardware acceleration** can shift observation points. Verify actual hook behavior when results appear contradictory.

### 6.1. Watch Out for Rule Selection and Existing NAT Mappings

In stateful NAT, subsequent packets of a connection that already has a mapping typically follow the conntrack mapping; **changing a NAT rule** does not guarantee immediate remapping of already established connections. That is why editing a rule live to "test" can yield ambiguous results and disrupt open sessions.

In this lesson, only read rules/counters; **do not delete conntrack entries, flush NAT tables, or restart the firewall**. If an intervention is approved, it must have a baseline, an owner, a change window, and a rollback plan.

## 7. SNAT and DNAT Together: Both Directions May Differ in All Four Fields

A gateway may simultaneously **DNAT a public VIP to a backend** and **SNAT the client source** to ensure the backend replies via the gateway or for policy/hairpin reasons.

Example:

| Component | Value |
| --- | --- |
| Client X | `198.51.100.77:53000` |
| Public VIP | `203.0.113.10:443` |
| Gateway source used toward backend | `10.20.0.1:61000` |
| Backend S | `10.20.0.8:8443` |

~~~text
Before NAT (WAN ingress):
  TCP 198.51.100.77:53000 -> 203.0.113.10:443

After DNAT + SNAT (LAN egress to backend):
  TCP 10.20.0.1:61000 -> 10.20.0.8:8443

Backend reply (LAN ingress):
  TCP 10.20.0.8:8443 -> 10.20.0.1:61000

After reverse SNAT + reverse DNAT (WAN egress):
  TCP 203.0.113.10:443 -> 198.51.100.77:53000
~~~

**Result:** the backend only sees the **gateway source `10.20.0.1`**; client X sees the peer as **public VIP `203.0.113.10`**. If the backend application needs the client IP for auditing, **pure NAT does not automatically generate HTTP `X-Forwarded-For`**. Passing the original identity/address may require a separate mechanism such as **PROXY protocol** or a forwarding header inserted by a **trusted L7 proxy**, properly configured with spoofing/trust boundary validation. Never blindly trust an `X-Forwarded-For` header sent by an external client.

### 7.1. Conntrack Allows Deducing Both Translations

Illustrative record:

~~~text
tcp 6 431999 ESTABLISHED \
  src=198.51.100.77 dst=203.0.113.10 sport=53000 dport=443 \
  src=10.20.0.8     dst=10.20.0.1   sport=8443  dport=61000 \
  [ASSURED]
~~~

From the tuples:

- **Original** shows the client called the public VIP and port before NAT.
- **Reply** shows the backend and the endpoint the backend replies to after DNAT+SNAT.
- Actual packets on WAN/LAN are deduced from the mapping and verified via captures; **do not treat the tuples as packet captures at every interface**.

When both source and destination change, correlating flows by **comparing only source IP** will fail. Use conntrack state + timestamp + protocol/ports and the corresponding capture points.

## 8. Hairpin NAT: Why Do LAN Clients Calling a Public VIP Fail?

**Hairpin NAT (NAT reflection)** occurs when a client on the internal network accesses a **public VIP** whose backend is also inside the internal network.

Example:

~~~text
Client A:   10.20.0.25:50100
VIP:        203.0.113.10:443
Backend S:  10.20.0.8:8443
Gateway G:  10.20.0.1
~~~

### 8.1. DNAT Alone Can Cause an Asymmetric Return Path

~~~text
A -> G: 10.20.0.25:50100 -> 203.0.113.10:443
G -> S: 10.20.0.25:50100 -> 10.20.0.8:8443   (DNAT only)
S -> A: 10.20.0.8:8443   -> 10.20.0.25:50100 (direct if same subnet)
~~~

If S and A are in the same L2 network, S can reply directly to A **without going back through G**, so reverse DNAT is never applied. The client expects peer VIP `203.0.113.10:443` but receives packets from `10.20.0.8:8443`; the TCP handshake cannot match the socket.

### 8.2. Hairpin SNAT Keeps the Return Path Through the Gateway

One design applies SNAT in the G→S direction:

~~~text
A -> G:
  10.20.0.25:50100 -> 203.0.113.10:443

G -> S (DNAT + SNAT):
  10.20.0.1:61000 -> 10.20.0.8:8443

S -> G:
  10.20.0.8:8443 -> 10.20.0.1:61000

G -> A (reverse NAT):
  203.0.113.10:443 -> 10.20.0.25:50100
~~~

The backend sees the gateway IP instead of the client IP. This is an engineering trade-off, not a rule that **every hairpin NAT must use SNAT**: routing design, subnets, policies, and return-path guarantees may vary. Determine the actual topology before editing rules.

### 8.3. Hairpin NAT and Split-Horizon DNS

A network may use **split-horizon DNS** so internal clients resolve the hostname to a private VIP rather than the public VIP. That can avoid hairpinning in some designs, but makes **internal and external client paths differ**. During investigation, record the **actual DNS A/AAAA returned to each client** and the actual IP connected over TCP/UDP. Do not assume NAT is broken when two groups of hosts receive different IPs due to an intentional DNS policy.

## 9. Tracing NAT Across Multiple Gateways or CGNAT

Suppose a LAN client reaches the Internet through two devices:

~~~text
Client A:   10.10.1.25:51514
CPE egress: 100.64.1.10:45000
ISP CGNAT:  198.51.100.5:40117
Server B:   203.0.113.20:443

A -> CPE before NAT:
  10.10.1.25:51514 -> 203.0.113.20:443
CPE -> ISP:
  100.64.1.10:45000 -> 203.0.113.20:443
ISP -> Internet:
  198.51.100.5:40117 -> 203.0.113.20:443
~~~

The `100.64.0.0/10` range is reserved for shared address space in certain CGNAT contexts. The example only illustrates mapping structure. **A conntrack table on the CPE cannot definitively tell you which public port CGNAT selected**; you need data from the ISP device or authorized logs.

When investigating a request from a shared public IP, the public IP alone is **not enough** to identify the internal client: you need the **exact UTC timestamp, source port, destination IP/port, protocol, and NAT mapping/logs at each hop**. Watch out for port-reuse lifecycles: the same public IP:port may serve another flow at a different time. Handle identifying logs under security policies and do not expose subscriber data.

### 9.1. Per-Hop Mapping Map

| Hop | Source Before | Source After | Does Destination Change? | Source of Evidence |
| --- | --- | --- | --- | --- |
| Client → CPE | `10.10.1.25:51514` | `100.64.1.10:45000` | No, per example | CPE conntrack/capture |
| CPE → ISP CGNAT | `100.64.1.10:45000` | `198.51.100.5:40117` | No, per example | Authorized ISP NAT logs |
| ISP → server | `198.51.100.5:40117` | Unchanged | No | Server packet/access log |

When a server reports a source IP/port different from the client's, **do not assume the server log is wrong**; multi-tier NAT may be in play.

## 10. Linux State-Inspection Commands: Do Not Modify Rules in the First Step

All commands in this section are for **observation**. Reading NAT rules/conntrack usually requires elevated privileges; run them only on authorized gateways or namespaces. Do not run `conntrack -F`, `-D`, `nft flush`, change `sysctl`, or add rules for a "quick test" in production.

### 10.1. Identifying Routes, Interfaces, and Addresses

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Active interfaces and IPs (read-only).
ip -br address

# How this host selects a route to the illustrative destination IP.
ip route get 203.0.113.20

# Check routes to client/backend at different steps.
ip route get 10.10.1.25
ip route get 10.20.0.8

# Interface counters, read on the right NIC.
ip -s link show dev eth0
~~~

If the network uses **VRF, policy routing, network namespaces, containers, tunnels, or overlays**, an `ip route get` in the default namespace may not reflect the real packet routing decision. Record the **namespace, ingress/source interface, fwmark/VRF**, and applicable routing source; do not alter the default route on your own.

### 10.2. Reading Conntrack Counters

~~~bash
# On Linux with nf_conntrack and corresponding procfs/sysctl paths.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Global conntrack counters if the tool is installed and permitted.
sudo conntrack -S
~~~

`nf_conntrack_count` is the current number of entries; `nf_conntrack_max` is the table limit. The count/max ratio is **not a packet-loss rate**. You must monitor changes over time, `insert_failed`/`drop`/`early_drop` stats where available, kernel logs, and behavior on the flow under investigation. Exact names/counters depend on version and kernel; tables may be scoped per namespace/zone.

**Do not increase `nf_conntrack_max` solely because of one high count snapshot.** You must consider memory, hash sizing, flow count/rate, timers, NAT port capacity, and the root cause generating excessive flows.

### 10.3. Finding the Exact Entry by Original Tuple

On **conntrack-tools** versions that support filtering by original source/destination, for example:

~~~bash
# Read TCP entries from a LAN client to a specific destination IP.
# Output should be bounded by flow/time on real systems.
sudo conntrack -L -f ipv4 -p tcp \
  --orig-src 10.10.1.25 --orig-dst 203.0.113.20
~~~

If your installed version does not support the same syntax, check `conntrack --help` and pick the equivalent filter. Read both the **original tuple** and **reply tuple**; if multiple entries share the same IP, match source/destination ports, protocol, and time. Listing the table can be resource-intensive when entry counts are large; **do not continuously dump the entire table** on an overloaded gateway.

Some systems do not have the `conntrack` CLI installed even though kernel conntrack is active; in that case use authorized telemetry/firewall UI or logs, and **do not install tools directly on an incident host** if doing so requires package or privilege changes.

### 10.4. Reading Scoped NAT Rules

Some environments use nftables:

~~~bash
# Example only when table 'ip nat' actually exists.
sudo nft list table ip nat
~~~

Or environments using the iptables frontend:

~~~bash
# Read-only inspection of NAT policies/rules and counters; do not alter rules.
sudo iptables -t nat -S
sudo iptables -t nat -L -n -v --line-numbers
~~~

**Warning:** nftables table/chain names vary by system; `ip nat` in the example is **not** mandatory on every gateway. `iptables` may be legacy or a wrapper around nftables. A device may use iptables, nftables, eBPF/TC, appliance offload, or cloud-proprietary NAT; you must know **which dataplane actually enforces the rules**.

Reading rules alone is not enough to prove packets matched: you need **counters incrementing alongside the flow/time**, conntrack entries, capture points, and rule priority/policy. Broad rule dumps may contain internal IPs/security details; do not post raw output publicly.

### 10.5. Distinguishing Host-Local Sockets from Forwarded Traffic

~~~bash
# View TCP sockets belonging to the host running the command.
ss -tan
ss -tin
~~~

**`ss` on a gateway primarily displays the gateway's own TCP/UDP sockets**; it does not list every forwarded session passing through NAT. To inspect forwarded flows, you must use **conntrack or the corresponding dataplane telemetry**. Not seeing a connection in `ss` does not prove there is no forwarded NAT traffic.

## 11. Two-Sided Packet Capture: Correlating Packets Before and After NAT

To observe the real mapping, place capture points on **both sides of the gateway** in the right direction; record the interface, VLAN/VRF, and time bounds. A single pcap on `any` is not always sufficient: it can duplicate packets across interfaces, lose Ethernet headers, and make pre/post-NAT distinction harder.

### 11.1. Bounded Capture on LAN Ingress

Example following the SNAT flow in Section 3:

~~~bash
# Run only when authorized and LAN_IF is actually the interface receiving from A.
# Maximum 15 seconds or 100 packets, short snaplen.
sudo timeout 15 tcpdump -ni lan0 -c 100 -s 128 \
  'tcp and host 10.10.1.25 and host 203.0.113.20'
~~~

### 11.2. Bounded Capture on WAN Egress

~~~bash
# After SNAT, the public source and port may differ.
# This is an assumed mapping from the example, not a default value.
sudo timeout 15 tcpdump -ni wan0 -c 100 -s 128 \
  'tcp and host 198.51.100.5 and host 203.0.113.20'
~~~

**Note:** if the source NAT IP/port is **unknown**, do not hardcode port `40117` and then conclude no packets exist when the filter misses them. Obtain the mapping from conntrack/logs or filter on the appropriate host pair with bounds. When multiple concurrent flows exist, filter by TCP flags, ports, and timestamps to correlate accurately.

### 11.3. Four Points to Match

| Point | Interface/Direction | Source → Destination |
| --- | --- | --- |
| 1 | LAN ingress, outbound before SNAT | `10.10.1.25:51514 → 203.0.113.20:443` |
| 2 | WAN egress, outbound after SNAT | `198.51.100.5:40117 → 203.0.113.20:443` |
| 3 | WAN ingress, reply before reverse SNAT | `203.0.113.20:443 → 198.51.100.5:40117` |
| 4 | LAN egress, reply after reverse SNAT | `203.0.113.20:443 → 10.10.1.25:51514` |

The same logic applies to DNAT, except the changing fields are **destination on the outbound path** and **source on the reply path**. With both SNAT+DNAT, both endpoints can change.

### 11.4. When Captures Appear Not to Match Conntrack

Competing explanations:

- Capturing on the **wrong interface, namespace, VRF, VLAN, port mirror**, or traffic traverses a tunnel.
- A flow is still using an old mapping after a NAT rule change.
- NIC GRO/GSO/TSO, checksum offload, or hardware forwarding/flow offload makes captured packets differ from wire frames.
- Capture drops due to CPU/buffer/SPAN oversubscription or overly narrow filters.
- Packets are TCP retransmissions on the path; timestamps and ports from different attempts are mismatched.
- The capture was taken before/after a hook differently than assumed, or NAT occurs on **another device**.
- The connection traverses an **L7 proxy**, so it is actually two independent TCP connections.

When correlating TCP flows, also cross-check **TCP SYN/ACK sequence behavior, timing, flags, and checksums in light of offload**; normal NAT recalculates checksums due to header rewrites. However, **matching TCP sequences are insufficient** if a TCP proxy terminates the connection. For TLS/HTTP, passive packet capture is further constrained by encryption; prefer conntrack/proxy logs when needed.

### 11.5. Protecting Data During Capture

`tcpdump` can record internal IPs, ports, DNS, hostnames, and partial sensitive payloads/metadata. Use `-c`, `timeout`, `-s`, and narrow filters; store captures under organizational access/retention rules and never share pcaps containing tokens/cookies/PII. Do not enable network-wide long-term captures or disable offload in production just to "see NAT more easily."

## 12. NAT and UDP Connections: How Long Does a Mapping Last?

UDP has no TCP handshake, so NAT/conntrack usually relies on **datagrams and timers** to keep mappings alive. If an application sends UDP every few minutes but the NAT mapping expires sooner than the idle interval, return packets may be dropped because **no state remains**.

Example:

~~~text
T0   Client sends UDP 10.10.1.25:55000 -> 203.0.113.20:5000
T0   Gateway SNAT -> 198.51.100.5:42000
T0.1 Server replies -> mapping active, reply reaches client
T+N  Idle interval long enough to expire mapping (per policy)
T+N+1 Server proactively sends to public:42000
       Gateway has no entry or no permitting policy
       => may drop, cannot automatically know old private client
~~~

**Exact timeouts are deployment-configured values**, differing across UDP unreplied/replied states, NAT devices, and policies. Do not apply a fixed rule like "UDP NAT is always 30 seconds" across all platforms.

For QUIC, UDP/443 has connection IDs, ACKs, idle timeouts, and NAT rebinding/migration at the QUIC layer. A **QUIC Connection ID is not a NAT port**, and a source port change may relate to NAT rebinding, connection migration, or a new flow. Read application QUIC logs/transport metrics when needed; conntrack tracks only the **UDP/IP mapping** and does not confirm QUIC stream or HTTP/3 success.

### 12.1. DNS and UDP Replies from a Different Source

A UDP DNS query from a client to a resolver can traverse SNAT. When an authoritative server/anycast/forwarding resolver replies from a different IP/port than the tuple conntrack expects, a stateful firewall/NAT may fail to match the reply under its policy. Do not conclude "the DNS resolver is broken" just because the client times out; cross-check the query ID, actual resolver IP:port, NAT mapping, and reply source.

Some systems use DNS over TCP/TLS/HTTPS: in those cases, tracking behavior and timers differ. Record the **actual protocol and port** instead of assuming all DNS is UDP/53.

## 13. When Does NAT Fail Due to Port Exhaustion or a Full Conntrack Table?

### 13.1. SNAT/PAT Source Port Exhaustion

Many flows from the LAN accessing the same server IP:port through a single public IP can contend for the source port space available to NAT. For example, connections:

~~~text
10.10.1.25:51001 -> 203.0.113.20:443
10.10.1.26:51001 -> 203.0.113.20:443
10.10.1.27:51001 -> 203.0.113.20:443
...
Shared SNAT source: 198.51.100.5:?????
~~~

NAT must ensure **post-translation tuples do not collide** within the same connection context. Therefore it may rewrite source ports, distribute across multiple public IPs, or reject new mappings when resources run out.

**Possible symptoms:** only some new connects fail while active connections remain fine, errors rise as outbound flows to the same destination grow, and NAT allocation errors/port usage are high. Still, **do not claim port exhaustion solely from a high `conntrack_count`**: the port pool and total state table are two distinct limits.

### 13.2. Full Conntrack Table

When entry counts approach the limit and new flows cannot be allocated state:

- The kernel/firewall may log **table full/insert_failed/drop** depending on version and policy.
- New connections may fail while flows that already have state continue.
- New NAT mappings may fail to be created; not every stateless packet failure is caused by a wrong DNAT rule.
- Flow creation rate, long timeouts, scans/attacks, uncontrolled application retries, or connection leaks can all contribute.

**How to verify:** measure entry count, max, `insert_failed`/`early_drop`/`drop` over time, per-source/destination flow rates, memory, and capture points. Correlate with the failure window; **do not raise max or flush the table** without evaluating memory and session impact.

### 13.3. Public Port Reuse Does Not Always Mean an Error

Two connections with the **same public source IP:port but different destinations** may be allowed under certain NAT strategies depending on tuple uniqueness/policy. Therefore, do not label all port reuse a collision. You must identify the **complete protocol + source/destination IP:port**, NAT type, and device state.

## 14. Asymmetric Routing and NAT: Outbound Packets Go Through, Return Packets Vanish

Conntrack on a gateway needs to see **the relevant packets** to process reverse mappings. When the return path detours through another device, reply packets may miss the state:

~~~text
Client X -> Gateway G1 (DNAT) -> Backend S
                               |
                               +---- reply via Gateway G2 ----> Client X
                                     (G2 lacks G1's mapping)
~~~

Symptoms:

- G1 sees the client SYN and forwards it to S.
- S sees the SYN and sends SYN-ACK.
- G1 **does not see** the SYN-ACK from S.
- G2 may see an unexpected SYN-ACK with no matching conntrack state.
- The client cannot complete the TCP handshake to the public VIP.

Hypotheses to distinguish:

- The backend's default route or policy route differs from the expected path.
- Active-standby HA firewalls/LBs are not syncing state, or active-active splits flows inconsistently.
- ECMP is not sticky/symmetric per flow; overlay/VRF alters the return path.
- Missing hairpin SNAT allows the backend to reply directly instead of via the gateway.
- The NAT mapping expired before the reply arrived or was evicted.
- Packet capture was on the wrong interface or dropped packets.

**Do not change routes immediately.** First prove the path with route lookups, conntrack mappings, and **two-sided** captures; if a route change is required, evaluate overall traffic, HA, session continuity, and rollback.

## 15. NAT and Firewall Policy: Having a Mapping Does Not Mean Packets Are Permitted

NAT and stateful filtering are related, but **not synonymous**:

- A **DNAT rule match** may rewrite the destination to the backend, yet the subsequent **FORWARD filter** may DROP it.
- An **existing conntrack entry** does not prove packets reached the server or that the server returned application data.
- A **firewall ACCEPT in one chain** does not guarantee routing, interfaces, security groups, or another chain/device will pass the packet.
- An **incrementing NAT rule counter** does not prove every subsequent packet in the flow hits that rule; in stateful NAT, mappings are applied via conntrack.
- TCP **ESTABLISHED** in conntrack does not prove TLS handshakes, HTTP responses, or gRPC RPCs succeed.

Example when DNAT VIP:443 → S:8443:

~~~text
Ingress WAN packet:
  src=198.51.100.77:53000 dst=203.0.113.10:443

After DNAT:
  src=198.51.100.77:53000 dst=10.20.0.8:8443

FORWARD policy must inspect the post-DNAT destination per the applicable hook/flow.
If DROPPED at FORWARD:
  conntrack/NAT may record the flow, yet S never receives SYN.
~~~

You must know the rules/chains in your implementation and how pre/post-NAT matching works. A rule matching only the **public VIP** destination in a post-DNAT filter chain may not match as its author intended; inspect effective behavior and netfilter context without modifying rules while evidence is incomplete.

### 15.1. Conntrack Zones, Namespaces, and State Sync

In containers, Kubernetes, VRFs, or HA firewalls, flows may be managed within a **specific namespace/zone/dataplane**. Running `conntrack -L` in the host namespace may not show entries in another namespace; HA peers may require product-specific state synchronization.

If a conntrack entry "disappears," first check the **right device/namespace/zone, timeouts, and state sync**, rather than assuming the NAT table was wiped. Never flush/clear sessions across an HA cluster without authorization.

## 16. 8-Step Address and Port Tracking Workflow

### Step 1 — Identify the Application and Observation Points

Record the service/URL/RPC, UTC timestamp, client source, actual resolved IP after DNS, IPv4/IPv6, TCP/UDP transport, port, VPN/VRF/namespace, gateway, and proxy/LB infrastructure.

### Step 2 — Diagram the Flow's Original 5-Tuple

From the client or ingress capture:

~~~text
Proto:
Src IP:port:
Dst IP:port:
TCP flags (if any):
Timestamp:
Interface/namespace:
~~~

If the hostname returns multiple IPs, record the **actual IP connected**; do not use an IP guessed from another DNS cache as the destination.

### Step 3 — Locate the Device Actually Performing NAT

Inspect topology, routes, NAT rules/telemetry, and gateway ownership. There may be multiple NAT hops or an L7 proxy terminating connections; do not assume a single NAT based on folder or app names.

### Step 4 — Read Original and Reply Tuples

Use `conntrack` or the NAT session UI/logs filtered to the **exact flow**. Record the timeout, original/reply fields, NAT mapping/flags if shown, and timestamp. If not found, verify the right namespace/zone and timing first.

### Step 5 — Build the Four-Snapshot Table

Fill in **before NAT forward, after NAT forward, before reverse NAT reply, and after reverse NAT reply**. For DNAT, focus on outbound destination / reply source; for SNAT, focus on outbound source / reply destination.

### Step 6 — Correlate Captures and Bidirectional Routes

If needed, run bounded captures on both interfaces with synchronized UTC time and matching protocol/ports to inspect SYN/SYN-ACK or request/response packets. Check capture drops, offload, firewall policies, and return routes.

### Step 7 — Formulate Falsifiable Hypotheses

For example: "The server sends SYN-ACK directly via G2 instead of G1, so G1's reverse DNAT is never applied." This predicts **S sends SYN-ACK**, **G1 does not see it**, and **G2 may see it**. If G1 actually sees and reverse-translates SYN-ACK, the hypothesis must be revised.

### Step 8 — Do Not Change Configuration Before Establishing a Baseline

If changes to SNAT/DNAT, NAT timeouts, routes, state sync, pools, or firewalls are needed, record the prior configuration, owner, blast radius, canary plan, verification criteria, monitoring of existing connections, and rollback. NAT rule edits may not affect existing mappings and can break active sessions; never use flush as a "quick test."

## 17. Nine Practice Scenarios with Solutions

### Scenario A — Backend Logs Wrong Client IP After SNAT

**Context:** client `10.10.1.25` calls an external API through public gateway `198.51.100.5`. Server logs show only `198.51.100.5`.

**Observations:** conntrack original source `10.10.1.25:51514`, reply destination `198.51.100.5:40117`; WAN capture matches the public source. **Conclusion:** the backend sees the post-SNAT/PAT IP by design, with no evidence of a network fault. If client attribution is required, use NAT logs/telemetry or an appropriate trusted proxy mechanism rather than blindly trusting any `X-Forwarded-For`.

### Scenario B — DNAT VIP:443 to S:8443 but Client Times Out

Gateway observes:

~~~text
WAN: 198.51.100.77:53000 -> 203.0.113.10:443 (SYN)
LAN: 198.51.100.77:53000 -> 10.20.0.8:8443   (SYN)
Backend: receives SYN, sends SYN-ACK
Gateway LAN: does not see SYN-ACK
~~~

**Hypothesis:** the backend return path bypasses the gateway or the capture dropped it; DNAT is not necessarily broken since SYN reached S. **Check:** `ip route get` toward the client on the backend, default route, policy/VRF, captures on the return path, and HA state. Do not alter the DNAT rule merely because the client times out.

### Scenario C — Hairpin NAT Fails Only for Internal Clients

A LAN client calls `api.example.test`, which resolves to the public VIP; SYN reaches the backend after DNAT, but SYN-ACK returns directly from the private backend to the client.

**Interpretation:** consistent with **hairpin return-path asymmetry**. **Controls:** external WAN clients reaching the VIP succeed, and LAN clients reaching the private backend directly succeed; captures at A/G/S prove the reply bypasses G. **Potential approved options:** hairpin SNAT or routing/split-DNS design aligned with requirements, considering client IP logging.

### Scenario D — UDP Works Initially Then Fails After Idle

An application using UDP/5000 establishes a NAT flow and initially receives replies; after 90 seconds of inactivity, the server sends datagrams to the old public mapping, but the gateway no longer holds state.

**Observations:** verify conntrack timeout/mapping eviction and flow source/destination. **Hypothesis:** the idle mapping expired, not unstable DNS. Inspect UDP timeout policy, app keepalive/QUIC behavior, and NAT logs; do not extend gateway-wide idle timers before evaluating resources.

### Scenario E — Conntrack Table Near Capacity, New Connections Fail

Gateway `nf_conntrack_count` is near max, `insert_failed` rises in the same window, new outbound TCP connects fail, while several established flows continue working.

**Conditional conclusion:** signs point to exhaustion in conntrack state allocation; verify flow volume, rate, timeouts, memory, NAT port capacity, and traffic sources. Do not claim raising max alone is the fix; do not flush entries, as that can drop active sessions.

### Scenario F — Same Public IP but Different Ports Between Two Requests

Two LAN clients access `203.0.113.20:443`; WAN captures show `198.51.100.5:40117` and `198.51.100.5:40118`. Backend logs record both from one public IP.

**Explanation:** NAT/PAT distinguishes flows by tuple and can allocate different external ports. Do not call a source port change a TLS error. Use timestamps + protocol/source/destination/ports + NAT logs to correlate each client.

### Scenario G — After a Rule Change, Old Sessions Still Use Old Mapping

An admin changes SNAT policy during a maintenance window, yet active TCP connections continue showing the old public source while new connections follow the new policy.

**Interpretation:** consistent with **stateful NAT retaining mappings for existing sessions**. Do not rush to flush production conntrack to "force the rule" without assessing impact and authorization; test with a new/canary flow and monitor old mappings as they age out.

### Scenario H — Firewall Permits DNAT but Backend Never Receives SYN

Conntrack shows the original tuple to the VIP and a DNAT mapping is created; the FORWARD DROP counter increments, and backend capture shows no SYN.

**Conclusion:** evidence points to **post-DNAT filtering**; inspect the exact chain/hook/priority and match on the translated destination. Do not assume that because a DNAT mapping exists, the entire path is permitted.

### Scenario I — Internet Backend Accepts Connection but HTTPS Still Fails

Client A traverses SNAT to `203.0.113.20:443`; TCP SYN/SYN-ACK succeeds and conntrack shows ESTABLISHED, yet the client reports `certificate verify failed`.

**Interpretation:** NAT/TCP reachability is evidenced; proceed to inspect **SNI, certificate chain, SAN, trust store, system clock, and TLS alerts**. Do not change SNAT ports to "fix SSL"; TCP ESTABLISHED does not prove TLS succeeds.

## 18. Common Reasoning Mistakes

### 18.1. "The Reply Tuple Must Equal the Reversed Original Tuple"

Incorrect when NAT is present. With SNAT, the reply destination can be the public IP:port; with DNAT, the reply source can be the private backend IP:port. Compare only after accounting for direction and reverse translation.

### 18.2. "NAT Always Changes the Source Port"

Incorrect. NAT may preserve the port if there is no conflict and policy allows it. Always inspect the actual mapping.

### 18.3. "No TCP Session in `ss` Means NAT Has No Session"

Incorrect. `ss` on a gateway lists host sockets, not all forwarded flows. Use conntrack/NAT session telemetry.

### 18.4. "Ping to the VIP Works, So DNAT TCP/443 Is Correct"

Incorrect. ICMP and TCP/443 have different rules, states, and routing. A ping answered by the **gateway itself** may never reach the DNAT backend.

### 18.5. "DNAT Matched, So the Backend Definitely Received the Packet"

Incorrect. Routing, filtering, tunneling, transport, and return path still follow DNAT. Capture egress/ingress.

### 18.6. "Conntrack ASSURED Means HTTP 200"

Incorrect. ASSURED is a conntrack flag; TLS/HTTP/gRPC operate at higher layers.

### 18.7. "Client Public IP in Backend Logs Proves There Is No Proxy"

Not necessarily. L4 DNAT preserves source, PROXY protocol can pass it, or a trusted L7 proxy may log the client address in an application field. Verify whether the logged field is the **socket remote IP** or an **HTTP forwarded header**.

### 18.8. "Any `X-Forwarded-For` Provides a Trustworthy Original IP"

Incorrect. Client-sent headers can be spoofed without a trusted proxy boundary. Pure L3/L4 NAT does not insert HTTP headers.

### 18.9. "A Single Pcap on WAN Is Enough to Find Packet Loss"

Insufficient. A WAN capture shows translated addresses, but you need mappings and the LAN/backend path to identify the client and where replies are lost. Check capture drops and offload.

### 18.10. "Increasing `nf_conntrack_max` or Timeouts Is Always Good"

Not necessarily. It can increase memory usage, retain stale state longer, and mask port exhaustion. Identify which resource is scarce and why.

## 19. NAT/Conntrack Investigation Report Template

~~~text
Incident ID / recorder:
UTC time, failure window, log timezones:
Application, URL/RPC, original symptom, HTTP/gRPC/TCP/UDP status:
Actual client (IP:port), DNS-resolved server/VIP and actual chosen IP:
Protocol TCP/UDP/ICMP, IPv4/IPv6, initial 5-tuple:
NAT topology/hops, namespace/VRF/zone, ingress/egress interfaces:
Is a proxy terminating TCP/TLS? If yes, record both connections:
Conntrack original tuple:
Conntrack reply tuple:
Conntrack timeout and state at the time:
SNAT source before -> after (IP:port):
DNAT destination before -> after (IP:port):
Forward pre-NAT: source -> destination:
Forward post-NAT: source -> destination:
Reply pre-reverse-NAT: source -> destination:
Reply post-reverse-NAT: source -> destination:
Active NAT rule/policy and relevant counters:
Relevant FORWARD/firewall policies and counters:
Routing on gateway and return routing on backend:
TCP SYN/SYN-ACK/ACK, UDP datagram/response timestamps:
TLS/HTTP/gRPC outcomes if transport completed:
Conntrack count/max, allocation/drop stats (if relevant):
Source port/conntrack capacity and flow rate (if relevant):
Capture point, interface, filter, snaplen, dropped packets:
UTC clock sync across captures/logs, NAT port reuse:
Observations E1/E2/E3 with sources and timestamps:
Hypotheses H1/H2; supporting/refuting evidence:
Next low-impact verification test:
Approved change (if any), prior config, canary, rollback:
Conclusion bounded by flow/hop/time:
~~~

**Example of a well-supported conclusion:**

> Between 02:10:00 and 02:10:05 UTC, client `198.51.100.77:53000` sent a TCP SYN to public VIP `203.0.113.10:443`. Conntrack on G recorded that original tuple and a reply tuple from `10.20.0.8:8443`; LAN capture confirmed DNAT forwarded the SYN to backend S. Backend capture recorded SYN-ACK leaving S, but gateway G did not observe SYN-ACK in the same window; it is currently undetermined whether packets were lost on the return path, routed elsewhere, or dropped by capture. Next step is to check routing and captures on the path from S back to G. **There is currently no evidence requiring a DNAT rule change.**

A strong report distinguishes **"observed at point X"** from **"inferred at point Y,"** rather than pasting raw conntrack output without explaining the addresses and ports.

## 20. Self-Assessment Exercises with Answers

### Exercise 1 — Reading an SNAT Mapping

Client `10.10.1.25:51514` connects to `203.0.113.20:443`; the gateway SNATs it to `198.51.100.5:40117`. Which source does the server see?

**Answer:** `198.51.100.5:40117`. The server does not see `10.10.1.25:51514` as the IP/TCP source of that connection.

### Exercise 2 — SNAT Reply Packet

The server sends `203.0.113.20:443 → 198.51.100.5:40117` to the gateway. After reverse NAT, what is the destination on the LAN?

**Answer:** `10.10.1.25:51514`. The server source typically remains `203.0.113.20:443` in an SNAT-only scenario.

### Exercise 3 — Reading DNAT

Client `198.51.100.77:53000` calls VIP `203.0.113.10:443`, DNATed to `10.20.0.8:8443` with **no SNAT**. Which source/destination does the backend see?

**Answer:** source `198.51.100.77:53000`, destination `10.20.0.8:8443`. DNAT rewrites the destination, not the source, under this assumption.

### Exercise 4 — DNAT Reply

Backend S sends `10.20.0.8:8443 → 198.51.100.77:53000` through the same gateway. After reverse DNAT, what is the source on the WAN?

**Answer:** `203.0.113.10:443`, so the client continues seeing the public VIP as its peer.

### Exercise 5 — Distinguishing Original/Reply Tuples

Conntrack records:

~~~text
orig:  src=10.10.1.25 dst=203.0.113.20 sport=51514 dport=443
reply: src=203.0.113.20 dst=198.51.100.5 sport=443 dport=40117
~~~

Does this match SNAT or DNAT?

**Answer:** It matches **SNAT/PAT** translating source `10.10.1.25:51514` → `198.51.100.5:40117` outbound. The reply tuple describes the packet returning to the public mapping, not the post-reverse-NAT snapshot on the LAN.

### Exercise 6 — Same IP, Different Source Ports

Two LAN clients share `198.51.100.5` to a server, and outside captures show source ports 40117 and 40118. Is this necessarily an error?

**Answer:** No. PAT can allocate different ports to distinguish flows. Inspect the full 5-tuple and NAT logs.

### Exercise 7 — Hairpin Routing

Client and backend share a subnet. The gateway only DNATs the public VIP to the private backend, and the backend replies directly to the client. Why can TCP fail?

**Answer:** The reply bypasses the gateway and misses **reverse DNAT**, so the SYN-ACK source differs from the VIP the client expects. Verify with captures/routes; hairpin SNAT or routing/split-DNS design can be evaluated after investigation.

### Exercise 8 — Conntrack ESTABLISHED but HTTPS Fails

Gateway conntrack shows TCP ESTABLISHED, while cURL reports TLS certificate verify failed. Should you modify NAT?

**Answer:** Not yet. Transport shows signs of connecting; investigate **SNI, SAN, chain, CA trust, clock, and TLS alerts** instead of changing NAT by guesswork.

### Exercise 9 — DNAT Entry Exists but No Backend SYN

The gateway has original/reply tuples and a DNAT rule match, yet the FORWARD DROP counter increases. Can you conclude packets reached the backend?

**Answer:** No. Packets may be filtered after DNAT. Inspect the right filter chain and capture egress/backend traffic.

### Exercise 10 — UDP Reply After Idle

A UDP flow worked previously, but after a long idle period the server sends to the old public source port and the gateway has no conntrack entry. First hypothesis?

**Answer:** The **NAT mapping/conntrack state expired** or was evicted, leaving no private destination info for the reply. Check actual timers, flow state, logs, and the application rather than assuming a universal fixed NAT timeout.

### Exercise 11 — Count Near Max Means Port Exhaustion?

`nf_conntrack_count` is close to `nf_conntrack_max`, but there is no source-port usage data. Is that enough to assert SNAT public port exhaustion?

**Answer:** No. Conntrack table capacity and the SNAT source-port pool are two separate limits. You need allocation/drop/`insert_failed` counters, tuple distribution, and flow rates.

### Exercise 12 — Two NAT Layers

The CPE translates `10.10.1.25:51514` to `100.64.1.10:45000`, and ISP CGNAT translates it further to `198.51.100.5:40117`. Can conntrack on the CPE confirm the final public port on its own?

**Answer:** No. The CPE only knows the mapping at its own hop; you must correlate ISP CGNAT logs or authorized data from the next hop using timestamp, protocol, and full tuple.

## 21. Pre-NAT-Change Diagnostic Checklist

- [ ] Confirmed the **actual IP after DNS, protocol, port, 5-tuple, and UTC time**.
- [ ] Identified whether SNAT, DNAT, PAT, MASQUERADE, hairpin, double NAT, or a terminating proxy is present.
- [ ] Recorded **source/destination before and after NAT** on the outbound path.
- [ ] Recorded **source/destination before and after reverse NAT** on the return path.
- [ ] Avoided treating the conntrack reply tuple as the post-reverse-NAT packet on every interface.
- [ ] Cross-checked full original/reply tuples, timeout, state, and the exact namespace/zone.
- [ ] Distinguished forwarded flows in conntrack from host-local sockets in `ss`.
- [ ] Accounted for DNAT before routing and SNAT after routing in the applicable forwarded netfilter path.
- [ ] Checked firewall FORWARD/filter rules, outbound routes, and the backend's **return path**.
- [ ] If internal clients call a public VIP, checked hairpin NAT and what source IP the backend sees.
- [ ] If failures occur after idle, checked UDP/TCP conntrack timeouts and NAT mapping age.
- [ ] If failures occur only under high load, separated conntrack table exhaustion from SNAT port-pool exhaustion.
- [ ] With multiple NAT hops, mapped translations per device without attributing the final public port to the CPE.
- [ ] Bounded packet captures by count/time on the right interface/direction and checked for drops/offload.
- [ ] Separated NAT/TCP reachability from TLS/HTTP/gRPC success.
- [ ] Refrained from flushing conntrack, changing rules, restarting firewalls, or raising max/timeouts before gathering evidence.
- [ ] If changes are authorized, documented baseline, owner, impact on existing sessions, canary, and rollback.
- [ ] Conclusions specify flow/hop/direction, observed evidence, competing hypotheses, and next tests.

**Lesson takeaway:** When tracking **SNAT**, look for **source IP:port rewriting outbound** and destination restoration on return; for **DNAT**, look for **destination IP:port rewriting outbound** and source restoration when returning to the client. Conntrack records **original/reply tuples** to correlate state, but they do not replace interface packet captures. By comparing all four snapshots, checking bidirectional routes, filters, conntrack lifetimes, and NAT resource constraints, you can pinpoint where packets fail without editing SNAT/DNAT by guesswork.
