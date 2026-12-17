# Analyzing Conntrack, Reverse Path Filtering, and Packet Forwarding

A Linux host acts as a gateway between application network `10.10.1.0/24` and service network `10.60.2.0/24`. Client-to-server TCP SYNs are visible on the incoming interface, the kernel reports a valid outbound route, and the firewall even has `accept tcp dport 443`, yet the server never receives the SYN. In another incident, the server receives the SYN and sends SYN/ACK, yet the gateway fails to forward the reply back to the client. An operator guesses "iptables is missing a rule" and prepares to open all forwarding. **That approach is dangerous and unproven**: packets can be dropped by **reverse path filtering (`rp_filter`)**, policy-routing mismatches, disabled `ip_forward`, forward rules, conntrack/NAT state, XDP/tc, or simply capturing on the wrong interface/direction.

This lesson belongs to the **Linux Diagnostics** chapter of the `NETWORK_TROUBLESHOOTING` module. We connect **packet paths, route lookups, conntrack, NAT, Linux source validation, and firewall hooks** to explain why a packet can arrive on ingress yet never exit egress. The objective is **collecting logs, counters, and packet captures at the exact boundaries** before proposing controlled changes, rather than disabling `rp_filter` or opening all rules by intuition.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Trace the conceptual packet path through `PREROUTING`, **routing decision**, `INPUT`, `FORWARD`, `OUTPUT`, and `POSTROUTING`; distinguish packets **destined for the host itself** from packets **forwarded by the host**.
- Distinguish **conntrack states** (`NEW`, `ESTABLISHED`, `RELATED`, `INVALID`, `UNTRACKED`) from TCP socket states (`SYN-SENT`, `SYN-RECV`, `ESTABLISHED`).
- Read **original/reply tuples**, SNAT/DNAT, conntrack zones, timeouts, table capacity, and differences between pre- and post-NAT packets of the same flow.
- Explain **IPv4 reverse path filtering** in modes 0/1/2; understand why asymmetric routing, multihoming, VPNs, VRFs, and firewall marks can cause strict mode to reject legitimate packets.
- Correlate `ip route get`, `ip rule`, `sysctl`, `conntrack`, `nft`/`iptables`, `tcpdump`, `ss`, and kernel logs using a read-only workflow.
- Distinguish **`rp_filter` drops**, disabled IPv4/IPv6 forwarding, `FORWARD` rules, conntrack table full, NAT return-path issues, socket listening issues, and MTU/PMTUD.
- Design bidirectional tests, ingress/egress matrices, and incident reports with sufficient evidence for change approvers.

## 2. Four Layers to Analyze Separately

When a packet "disappears on a Linux gateway," always separate four questions:

| Layer | Question | Evidence Source |
| --- | --- | --- |
| **L2 / ingress point** | Which NIC/veth/tunnel did the packet actually enter? Are neighbor/ARP states healthy? | `tcpdump` at ingress, link counters, neighbor table |
| **L3 / routing & source validation** | Which route serves the destination? Does `rp_filter` accept the source IP? Is forwarding enabled? | `ip route`, `ip rule`, `ip route get`, `sysctl`, martian logs |
| **Netfilter / state / NAT** | Which hook/rule matched? Is there a conntrack entry? Are original/reply tuples and NAT mappings valid? | `nft -a list ruleset`, `iptables -nvL`, `conntrack -L/-S/-C`, logs |
| **L4–L7** | How far did SYN/SYN-ACK/ACK, TLS, HTTP, or UDP responses progress? | `ss`, two-sided captures, service/proxy logs, `curl` |

Do not inspect `ss -ltn` on the gateway and conclude the target server isn't listening; if the gateway only **forwards** packets, the target socket lives on the **backend host**. Nor should `conntrack ESTABLISHED` be treated as proof of HTTP 200 or full end-to-end packet delivery.

### 2.1. Three Paths to Distinguish

~~~mermaid
flowchart TD
    IN["Packet arrives at Linux NIC / veth / tunnel"] --> PRE["PREROUTING: hooks, conntrack, DNAT if any"]
    PRE --> RT{"Kernel route / source validation / local delivery?"}
    RT -->|"Local host destination"| INPUT["INPUT hooks"]
    INPUT --> LOCAL["Local socket/process"]
    RT -->|"Forwarded"| FWD["FORWARD hooks"]
    FWD --> POST["POSTROUTING: SNAT if any"]
    POST --> OUTIF["Egress interface / next hop"]
    PROC["Local process sends packet"] --> OUTPUT["Local OUTPUT + routing"]
    OUTPUT --> POST
~~~

This diagram shows the **general logical IP path**. Hooks may be implemented via nftables, iptables, conntrack, NAT, tc, XDP, bridges, eBPF, virtual switches, or hardware offload in varying positions. Never treat one diagram as the absolute ordering of every hook/driver across all kernels.

## 3. When Does a Packet Traverse INPUT, FORWARD, or OUTPUT?

| Flow | What the Kernel Does | Chain/Hook to Prioritize |
| --- | --- | --- |
| Client → SSH/TCP service **on the gateway itself** | Local delivery | `PREROUTING → INPUT` |
| Client subnet A → server subnet B, routed by gateway | Transit forwarding | `PREROUTING → FORWARD → POSTROUTING` |
| Process on gateway calling remote API | Locally originated | `OUTPUT → POSTROUTING` (plus applicable routing/local hooks) |
| Remote response back to gateway process socket | Local delivery | `PREROUTING → INPUT` |
| Bridged traffic inside a Linux bridge | Layer 2 forwarding, per bridge/netfilter config | Bridge-family hooks; possible IPv4/IPv6 netfilter interaction depending on `br_netfilter` |

**Common pitfall:** Having `INPUT accept tcp dport 443` **does not mean** client → backend transit packets through the gateway are permitted; transit traffic normally hits `FORWARD`. Conversely, opening `FORWARD` does not fix connections to **the gateway itself** if `INPUT` blocks them or no local listener exists.

### 3.1. Forwarding Is a Separate Kernel Prerequisite

On Linux, a standard IPv4 gateway requires IP forwarding to be enabled. Read, **do not modify**:

~~~bash
# Read IPv4 forwarding toggle
sysctl net.ipv4.ip_forward

# Read active IPv6 forwarding settings
sysctl net.ipv6.conf.all.forwarding
sysctl net.ipv6.conf.default.forwarding

# Read interfaces, addresses, and routes
ip -br link
ip -br address
ip -4 route show
ip -6 route show
~~~

`net.ipv4.ip_forward=0` indicates IPv4 forwarding is disabled via the standard sysctl mechanism; `=1` **is only a necessary condition**, not a guarantee that firewalls, NAT, routing, neighbors, or return paths work. For IPv6, forwarding and RA acceptance interact differently than IPv4 and have per-interface settings; inspect the exact host/network namespace rather than extrapolating another router's output to a pod or VM forwarding traffic.

**Do not run** `sysctl -w net.ipv4.ip_forward=1` or alter IPv6 forwarding just because one SYN went missing: that alters host/router behavior and can expose forwarding paths outside security design.

## 4. A Packet's Journey Through Netfilter: Where Conntrack and NAT Sit

For standard routed IPv4 forwarding:

1. NIC/driver hands the packet to Linux (XDP/tc or offloads may act beforehand).
2. Netfilter **PREROUTING hooks** may run `raw`, `conntrack`, and destination NAT; exact order follows **hook priority**.
3. The kernel evaluates destination, source validation, and routing tables to pick **local `INPUT`** vs. **`FORWARD`**.
4. `FORWARD` rules decide whether transit traffic may proceed.
5. **POSTROUTING hooks** may execute SNAT/masquerading and related actions.
6. NIC/tunnel/neighbor processing sends the packet onto the wire or overlay; return packets traverse corresponding paths.

### 4.1. Common nftables Priorities

| Logical Stage | Typical Netfilter Priority | Explanation |
| --- | ---: | --- |
| Raw PREROUTING | `raw = -300` | May mark `notrack` or perform early handling |
| Conntrack | `-200` | Tracks connections/state when enabled and not `notrack` |
| Destination NAT | `dstnat = -100` | DNAT prior to routing decision in `PREROUTING` |
| Filter FORWARD/INPUT | `filter = 0` | Standard filter base chains typically sit at priority 0 |
| Source NAT | `srcnat = 100` | SNAT typically runs in `POSTROUTING` |

These are **typical/default netfilter values**, not a rule that every ruleset defines all chains or uses identical priorities. nftables supports base chains with arbitrary priorities; one hook can host **multiple base chains**, and packets still traverse subsequent chains even after an earlier chain returns `accept`. Drops in XDP/tc, routing, or off-host devices can also prevent packets from **ever reaching the inspected chain**.

### 4.2. Key Questions When Seeing an Ingress Packet

- Which **interface** did the packet enter, and is it IPv4 or IPv6?
- Is the **final target** a gateway IP, a DNAT VIP, or a backend IP?
- After DNAT, which egress interface does **routing to the new destination** select?
- Does reverse-path/source validation accept **this source IP arriving on this ingress interface**?
- Does the `FORWARD` hook see the packet, and which rule matches?
- Does postrouting SNAT rewrite the source IP/port?
- Will return traffic arrive at **the same gateway/conntrack zone** or follow an asymmetric path?

## 5. What Conntrack Is—and What It Is Not

**Connection tracking (conntrack)** monitors **related packet flows** inside netfilter, letting stateful firewalls distinguish whether a packet starts a flow, belongs to an observed bidirectional exchange, relates to another flow, or is invalid per tracking logic. It also lets NAT maintain mappings between original and reply directions.

**Conntrack is not the application socket table.** A gateway kernel tracks forwarded flows between two external hosts without **owning any TCP socket** for them. Conversely, a host TCP socket might lack a conntrack entry if `notrack` rules, flow offloads, namespaces, or alternative paths apply.

### 5.1. Netfilter States Used in Rules

| `ct state` | Practical Interpretation | Caveat |
| --- | --- | --- |
| **NEW** | Packet belongs to a flow not yet seen bidirectionally by conntrack; may be an initial SYN or new UDP request | **Not strictly TCP SYN**; some systems enable loose TCP pickup |
| **ESTABLISHED** | Conntrack has observed traffic in **both directions** / met criteria for established classification | **Does not guarantee** TCP 3-way handshake completed or app received data |
| **RELATED** | Packet belongs to a distinct yet legitimately linked flow, e.g., ICMP errors quoting an original flow or helper-mediated flows | Do not blindly allow all ICMP errors or secondary traffic |
| **INVALID** | Packet cannot be validly matched to tracked state per tracking logic/policy (e.g., sequence, checksum, missing state) | Does not automatically prove malicious traffic or network loss |
| **UNTRACKED** | Packet deliberately bypassed tracking via `notrack` or matching config | Has no tracked state to match `ESTABLISHED,RELATED` rules |

In nftables, you see expressions like `ct state established,related`. In legacy iptables, the corresponding matches are `conntrack` or `state` depending on version/backend. **Conntrack state is tracking state**, not the TCP socket state displayed by `ss`.

### 5.2. Example of a Normal TCP Handshake

~~~mermaid
sequenceDiagram
    participant C as Client A
    participant G as Linux gateway with conntrack
    participant S as Server B
    C->>G: SYN A:53001 → B:443
    Note over G: New conntrack flow / original direction
    G->>S: SYN
    S-->>G: SYN/ACK B:443 → A:53001
    Note over G: Reply direction seen; tracking state updates
    G-->>C: SYN/ACK
    C->>G: ACK
    G->>S: ACK
    Note over C,S: TCP sockets may reach ESTABLISHED after handshake
~~~

A rule like `ct state established accept` lets **return** traffic pass once conntrack observes a valid reply. Yet seeing SYN/ACK in a capture does not guarantee every state or counter looks as assumed: kernel TCP tracking, checksum validation, flow offloads, timeouts, and capture location determine exact behavior. Read **live entries and counters**.

### 5.3. UDP and ICMP Also Have Conntrack

- **UDP** lacks a 3-way handshake, yet conntrack still uses tuples, timeouts, and original/reply packets to track a datagram flow.
- **ICMP Echo** is tracked by identifier and direction; replies match without TCP ports.
- **ICMPv4 Fragmentation Needed** and **ICMPv6 Packet Too Big** can be classified `RELATED` when the quoted original packet matches a tracked flow and policy permits.
- QUIC runs over **UDP**, so examine UDP conntrack/NAT idle timeouts and QUIC logs rather than assuming TCP state rules.

## 6. Reading a Conntrack Entry: Original and Reply Tuples

On Linux with `conntrack-tools` and appropriate privileges:

~~~bash
# Read entry count and subsystem stats; does not flush/delete
sudo conntrack -C
sudo conntrack -S

# In low-traffic labs, list TCP entries; large production hosts require tight scoping
sudo conntrack -L -p tcp

# Filter by original source/destination when supported by the tool
sudo conntrack -L -p tcp --orig-src 10.10.1.20 --orig-dst 10.60.2.30
~~~

`conntrack -L` can generate huge output, spike CPU/IO, and **expose IPs/ports/metadata of many flows**; avoid dumping the whole table on busy production hosts without strict scoping. Never run `conntrack -F` or `-D` to "clear state" while diagnosing, as it can sever live connections.

### 6.1. Outbound Internet SNAT Example

Suppose the gateway performs SNAT:

~~~text
Client LAN:     10.10.1.20:53001
Public server:  203.0.113.50:443
Gateway WAN:    198.51.100.10:62001  (SNAT port may vary)

On LAN:  10.10.1.20:53001    → 203.0.113.50:443
On WAN:  198.51.100.10:62001 → 203.0.113.50:443

WAN Reply: 203.0.113.50:443 → 198.51.100.10:62001
LAN Reply: 203.0.113.50:443 → 10.10.1.20:53001
~~~

`203.0.113.0/24` and `198.51.100.0/24` are **documentation-reserved ranges**, not real Internet services. The example assumes gateway addresses and mappings are routable in a lab.

An abbreviated entry might look like:

~~~text
tcp 6 431999 ESTABLISHED
  src=10.10.1.20 dst=203.0.113.50 sport=53001 dport=443
  src=203.0.113.50 dst=198.51.100.10 sport=443 dport=62001
  [ASSURED] ...
~~~

- The **first tuple** is normally the **pre-NAT original direction** recorded by conntrack.
- The **second tuple** describes the **expected reply direction** (including post-NAT IP/port); use it to correlate NAT mappings against PCAPs.
- `[ASSURED]` is a status flag governing protocol tracking/eviction, **not** certification that no packets were lost or that the app succeeded.
- Timeout value `431999` is **illustrative** and changes with protocol state, kernel config, and traffic.
- Real output varies by kernel, `conntrack-tools`, namespace, zone, NAT mode, and flags; never build brittle parsers around a single sample line.

### 6.2. Why Does the Reply Tuple Differ from the Original Tuple?

Because SNAT rewrites the **source** outbound, return packets arrive addressed to the **public SNAT IP/port**, not the original private source. Conntrack remembers that translation to reverse-map return traffic back to the client.

With **DNAT**, the gateway rewrites the **destination** from a VIP to a backend. Reply tuples/flags reflect the backend and client mapping. Thus, **comparing PCAPs before/after NAT requires aligning translated tuples**; naively grepping `src=client-private dst=server-public` on the WAN side may return zero packets even when traffic flows cleanly.

### 6.3. Conntrack Zones and Network Namespaces

In containers, Kubernetes CNIs, multi-tenant overlays, bridges, or policy gateways, **conntrack zones** can isolate flows sharing overlapping tuples. State in zone A does not apply to zone B. Different namespaces maintain **separate network stacks and views**; `conntrack -L` in one namespace will not show state living in another.

When debugging, record **host/node, namespace, conntrack zone, pre/post-NAT tuples, and timestamps**. With flowtables or hardware offload, **slow-path rule packet counters may stop incrementing per data packet** even while the flow transfers normally.

## 7. Conntrack Status, Timeouts, and "Table Full"

A gateway may run smoothly under light load and fail when connection/UDP flow rates climb. Check **utilization** and **errors**, rather than simply seeing `ct state INVALID` on one packet:

~~~bash
# Sysctls available when nf_conntrack is loaded
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# Common timeouts to inspect; vary by kernel/protocol
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream

# Stats from conntrack-tools (if installed and authorized)
sudo conntrack -S

# Check kernel logs within a bounded window; avoid unbounded system-wide greps
journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:10:00' --no-pager
~~~

**Note:** Namespaces, kernel modules, and system settings may hide or reformat certain sysctls or `conntrack -S` fields. `nf_conntrack_count/max` is a **point-in-time observation**, not proof a specific packet dropped. Never bump `nf_conntrack_max` without reviewing RAM, hash buckets, timeouts, workload churn, and endpoint behavior.

### 7.1. Signs of Table Pressure

| Observation | What It Fits | Follow-Up Evidence |
| --- | --- | --- |
| `nf_conntrack_count` persistently near `nf_conntrack_max` | Conntrack capacity pressure | `insert_failed`/`drop` stats if present, kernel logs, flow rate |
| Kernel log `nf_conntrack: table full, dropping packet` | Tracking table saturated when logged | Timestamp, ingress flow, count/max, affected zone |
| New TCP SYNs fail while existing flows continue | New entries failing creation or policy drop | SYN capture, insert error counters, `FORWARD`/NAT rules |
| UDP/QUIC fails after idle or burst | NAT/conntrack timeout, state churn, or table pressure | Filtered `conntrack -L -p udp`, client/server logs, tuple |
| `ct state invalid` rising | Packets fail tracking validation; multiple causes | Sequence/fragments/checksums, routes, table, timeouts |
| High gateway CPU, rising pps | Conntrack/IRQ/NIC/crypto pressure | CPU/softirq, NIC stats, authorized perf telemetry |

**Do not misread:** Some `insert_failed` or drop stats can stem from collisions or issues other than a full table; counter names vary across drivers/kernels. Always examine **deltas across the fault window** alongside logs/captures rather than total cumulative values.

### 7.2. Why Timeouts Must Be Read Per Protocol

- Established TCP normally holds a much longer default timeout than a one-way UDP flow, though exact numbers are **kernel/config-specific**.
- UDP mappings can expire during idle periods; late server replies or QUIC NAT rebinding may fail to match the expired entry.
- TCP FIN/RST, half-open states, retransmissions, and loose pickup track differently from "ESTABLISHED socket = forever."
- Flows behind NAT can encounter **port reuse** after expiry, causing naive IP/port PCAP correlation without timestamps to mix sessions.

Adjust timeouts only with traffic pattern evidence, memory analysis, and approval; changing global timeouts can exhaust memory or break other services.

## 8. Reverse Path Filtering: Validating Source Addresses via Return Routes

**Reverse path filtering (RPF)** checks the **source IP** of an incoming packet against a lookup of the **return route**: if the kernel wanted to send a packet **back to that source IP**, which interface would it pick? For Linux IPv4, `rp_filter` is configured via `net.ipv4.conf.*.rp_filter`.

Model:

~~~mermaid
flowchart TD
    A["IPv4 packet src=S, dst=D enters interface I"] --> B["Kernel checks reverse route toward source S"]
    B --> C{"Applicable rp_filter mode?"}
    C -->|"0 off"| D["Not dropped by this check<br/>other routes/firewalls still apply"]
    C -->|"1 strict"| E{"Best reverse route uses interface I?"}
    E -->|"Yes"| F["Passes source validation"]
    E -->|"No"| G["May drop as martian/source validation failure"]
    C -->|"2 loose"| H{"Does S have a valid route via any interface?"}
    H -->|"Yes"| F
    H -->|"No"| G
~~~

This is a **general model**. Real behavior depends on policy routing, marks, namespaces, route types, tunnels/VRFs, and kernel version; **`rp_filter` does not replace firewall anti-spoof policies** and does not prove a packet is business-valid.

### 8.1. Values 0/1/2 in Linux IPv4

| `rp_filter` | Name | General Condition | Typical Suitable Topology |
| ---: | --- | --- | --- |
| **0** | Disabled | Source check disabled for this mode | Requires alternative anti-spoof routes/firewalls/ACLs |
| **1** | Strict | Best reverse route to source must use **the same interface the packet arrived on** | Single-homed networks, relatively symmetric routing |
| **2** | Loose | Source must be **reachable via some valid route**, not necessarily the ingress interface | Multihomed/asymmetric networks with matching policy |

**Never assume "loose equals allow all":** unreachable sources can still be dropped; and even when `rp_filter` passes, `INPUT`/`FORWARD` firewalls, switch ACLs, XDP/tc, or routing can still drop packets.

### 8.2. How Linux Combines `all` and Per-Interface Settings

For IPv4, the effective mode typically takes the **numerically larger value** between:

\[
\mathrm{effective\ rp\_filter}(I)
=\max\bigl(\mathrm{conf/all/rp\_filter},\ \mathrm{conf/I/rp\_filter}\bigr).
\]

**Common misreading:** `0 = off`, `1 = strict`, `2 = loose`; because **2 is numerically greater than 1**, if `all=2` and `eth1=1`, the numeric maximum produces **loose**, **not strict**. The name "strict" does not win precedence over `max()`.

`conf/default` sets **defaults for newly created interfaces** in many setups; do not read `default` in place of the live ingress interface's settings.

### 8.3. Reading the Actual Interface and Related Parameters

~~~bash
# Assuming packet enters eth1; read-only, never run sysctl -w
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
sysctl net.ipv4.conf.default.rp_filter

# Source validation with firewall mark; check both all and interface
sysctl net.ipv4.conf.all.src_valid_mark
sysctl net.ipv4.conf.eth1.src_valid_mark

# Martian/source validation logging if enabled by policy
sysctl net.ipv4.conf.all.log_martians
sysctl net.ipv4.conf.eth1.log_martians
~~~

The live interface isn't always `eth1`; it may be `ens5`, `wg0`, `vxlan100`, `veth...`, or another virtual NIC. **Confirm real ingress from packet captures**, rather than assuming the gateway receives traffic on the default-route interface.

## 9. Why Asymmetric Routing Causes Strict rp_filter to Drop Packets

Suppose a Linux gateway has two uplinks:

~~~text
Client source S = 198.51.100.25
Packet enters gateway on eth1 (ISP-B)

Routing table:
  default via 203.0.113.1 dev eth0    (ISP-A, preferred route)
  default via 192.0.2.1 dev eth1      (ISP-B, backup route)

When kernel looks up reverse route to 198.51.100.25:
  best reverse route → eth0 (per current policy/metric)
Yet the actual packet arrived on eth1.

rp_filter strict (1) → may reject packet as wrong-path source.
rp_filter loose (2)  → may accept if source is reachable,
                       subject to other routes/marks/policies.
~~~

The three public prefixes (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`) are **documentation-reserved ranges**, not real ISPs.

**Accurate conclusion:** Strict RPF may clash with networks **designed for asymmetric forward/return paths**. Yet **never blindly turn off `rp_filter`**: review routing tables, IP rules, ingress interfaces, anti-spoof policies, and intended network design. If the source really is spoofed or arriving on the wrong port per design, strict RPF is doing part of its security job.

### 9.1. A Two-Way Question

For packet **A → B** entering `eth1`, strict `rp_filter` asks: **"If the gateway sent to A/source, which interface would it use?"** That differs from the forwarding lookup: **"To reach B/destination, which interface do we exit?"**

The route to B via `eth2` can be completely right while **source validation** drops the packet because the return path to A prefers `eth0` instead of `eth1`. Always inspect **both the forward route to destination and reverse route to source**.

## 10. Policy Routing, fwmark, VRF, and rp_filter

In multi-uplink setups, routing may rely on **ip rules, fwmark, source addresses, VRF/l3mdev, or separate routing tables**. Inspect `ip rule show` and `ip route show table ...` rather than reading default `ip route` alone.

~~~bash
# View IPv4/IPv6 policy rules
ip -4 rule show
ip -6 rule show

# View main, local, and rule-referenced tables as needed
ip -4 route show table main
ip -4 route show table local

# Forward route toward destination (example; depends on namespace/VRF/mark)
ip -4 route get 10.60.2.30 from 10.10.1.20

# Reverse route toward source (manual cross-check)
ip -4 route get 198.51.100.25

# Confirm actual packet ingress interface:
ip -br link
ip -4 address show
~~~

`ip route get <source>` is an **approximation showing routing lookup in the command's context**; it does not fully simulate kernel `rp_filter` when live packets carry marks, `iif`, VRFs, policy rules, or conntrack state. If a rule uses `fwmark`, confirm the **packet skb mark** at the relevant stage and run authorized lookups with matching parameters.

### 10.1. `src_valid_mark` and Packet Marks

- Linux provides IPv4 sysctl `src_valid_mark` to control whether **packet `fwmark`** is included during reverse-path validation.
- Policy routing driven by `fwmark` can send reverse lookups to a **different table than `main`**. In asymmetric setups, this is key to understanding why `rp_filter` passes or fails.
- **Conntrack mark (`ct mark`)** and **packet/skb mark (`meta mark`)** are **two distinct values**; rules may copy/restore between them, though they are not automatically identical.
- The mark must exist **at the exact moment source validation runs**; seeing a mark at a later hook/capture does not prove the kernel saw it during earlier validation.
- `src_valid_mark` may combine `conf/all` and `conf/interface` depending on kernel behavior; record both and check platform documentation/implementation.

**Do not recommend enabling `src_valid_mark=1` everywhere.** It works when marks are applied **symmetrically in both directions** with matching route policies; one-sided marking can break validation unexpectedly.

### 10.2. VRF and Network Namespaces

A gateway inside a VRF, pod/CNI, or container can have distinct routing tables, `rp_filter` settings, conntrack zones, and interface views from the default host shell. This creates a trap:

~~~text
Operator on default host:
  ip route get 10.60.2.30 → via eth0

Real packet from pod/netns/veth:
  policy route/tunnel → via vxlan100

Real RPF:
  checked on the flow's ingress in that specific network context
  ≠ inferred from route get in the default management namespace
~~~

Record **node, interface, VRF, namespace, zone, and network path owner**. Run `ip netns exec ...` or CNI tools strictly within authorized scope; never switch namespaces or create routes ad hoc.

## 11. Does IPv6 Have an "rp_filter" Like IPv4?

**Never mechanically apply** `net.ipv4.conf.*.rp_filter` to assume IPv6 performs the same source check. These `rp_filter` sysctls are **an IPv4 Linux mechanism**. IPv6 relies on **Neighbor Discovery, Router Advertisements, source-address selection, forwarding, firewalls, policy routing**, and separate anti-spoofing designs; there is no identical `net.ipv6.conf.*.rp_filter` equivalent behaving identically across Linux systems.

For IPv6, source validation often uses **firewall/FIB-based checks**, ingress prefix policies, router ACLs/uRPF on network gear, or platform-specific mechanisms. In nftables, a `fib` expression can compare lookup output against ingress interface, yet **strict/loose** matching must be crafted carefully for the protocol family and policy; never copy untested example rules into production.

### 11.1. IPv6 Forwarding and Return Path

~~~bash
# Read-only IPv6 forwarding/route/neighbor inspection
sysctl net.ipv6.conf.all.forwarding
ip -6 route show
ip -6 rule show
ip -6 neigh show

# Check ICMPv6 messages needed for ND/PMTUD in capture
sudo tcpdump -i eth1 -nn -tttt -vvv -c 80 'icmp6'
~~~

IPv6 routers **do not fragment transit packets**; when a packet exceeds a hop's MTU, it must emit ICMPv6 **Packet Too Big (Type 2, Code 0)** per standard rules and policy. If a firewall drops returning PTB messages, large TCP/QUIC transfers can stall even though small SYN handshakes succeed. **That is a PMTUD failure**, not IPv4 `rp_filter` dropping IPv6.

## 12. Reading Firewall Rulesets Without Confusing Hooks, Families, or Backends

On nftables systems:

~~~bash
# Read-only, prints handles for rule ID correlation
sudo nft -a list ruleset

# If reading only a known table/chain to limit output
# Illustrative example; do not assume this table name exists:
sudo nft list table inet filter
~~~

On iptables or compatibility backend systems:

~~~bash
# Read-only FORWARD policy with counters
sudo iptables -t filter -nvL FORWARD
sudo ip6tables -t filter -nvL FORWARD

# Read-only rules and NAT tables (chain names vary by platform)
sudo iptables -S
sudo iptables -t nat -S
sudo ip6tables -S
~~~

**Never assume a host uses both tools as two independent rulesets.** Many Linux distros back `iptables` with `iptables-nft`, while some use legacy; Kubernetes CNI, `firewalld`, `nftables`, and network managers can all install rules. Check **backend, family (`ip`/`ip6`/`inet`), hook, priority, chain policy, interfaces, and counters**.

### 12.1. `accept` in One Chain Does Not Clear Every Layer

In nftables, packets can traverse multiple **base chains on the same hook at different priorities**. An `accept` verdict in one chain **does not skip subsequent base chains**; drops can still occur at another layer. With `iptables-nft`/legacy plus eBPF/tc/host firewalls/cloud SGs, evaluation paths grow even deeper.

When diagnosing, identify **where the packet was last observed**, `accept`/`drop` counters at the exact hook, and egress visibility. Never claim "the firewall accepted it, so the router definitely sent it" solely from one rising counter.

### 12.2. Conntrack Rules and Uncreated State

| Rule / Design | Meaning | Caveat |
| --- | --- | --- |
| Scoped `ct state new accept` | Permits flow-initiating packets | Does not open the return path if reply route/state differs |
| `ct state established,related accept` | Permits valid return/related traffic | Requires state on that exact node/zone; fails on asymmetric paths |
| `ct state invalid drop` | Drops packets conntrack deems invalid | Investigate why invalid rises when services fail |
| `notrack` in `raw` hook | Intentionally skips conntrack for matching packets | Never expect `ESTABLISHED` state for those flows |
| NAT rule | Installs/applies NAT mapping via conntrack | NAT **does not replace** `FORWARD accept` or route/neighbor |

**If RPF or routing drops a packet before `FORWARD`**, `FORWARD` drop counters will not increment. Inspect source validation and earlier paths rather than claiming "`FORWARD` didn't trigger so the packet never reached the machine."

## 13. NAT and FORWARD: Order of Interpreting Pre- and Post-Translation Packets

Consider a client packet hitting a DNAT VIP:

~~~text
Client:   10.10.1.20:53001
VIP:      192.0.2.100:443
Backend:  10.60.2.30:8443

PREROUTING ingress: src=10.10.1.20:53001 dst=192.0.2.100:443
DNAT logic:         dst=10.60.2.30:8443
Routing/FORWARD:    lookup backend 10.60.2.30
Egress to backend:  src=10.10.1.20:53001 dst=10.60.2.30:8443

Backend reply:      src=10.60.2.30:8443 dst=10.10.1.20:53001
Conntrack reverse NAT on return through gateway:
Client sees:        src=192.0.2.100:443 dst=10.10.1.20:53001
~~~

This illustrates **simple DNAT without SNAT**, assuming the backend **replies through the same gateway**. If the backend's default route points elsewhere, replies can bypass the gateway, arriving at the client **from the backend IP** instead of the VIP or getting dropped by network policy. Remedies per architecture include **fixing return routing or adding scoped SNAT**; avoid blanket SNAT without evaluating audit/source-IP visibility and security.

### 13.1. NAT Runs Per Connection, Not Necessarily Incrementing Rule Counters Per Packet

In standard stateful netfilter NAT, the **first packet of a connection** creates the mapping, and conntrack applies it to subsequent packets. Hence **NAT rule counters** may stay at 1 while thousands of NATed packets transfer cleanly. Meanwhile, filter `FORWARD` counters may rise across packets—or stay low if flowtable offloads shift later packets to a fast path.

Never conclude "only one packet got NATed" just because the NAT rule counter incremented once while WAN captures show thousands of SNATed packets.

### 13.2. One Packet Can Appear Under Two Destination IPs Across Hooks

A `tcpdump` on ingress before DNAT sees VIP `192.0.2.100`, while an nft `FORWARD` rule after DNAT matches backend `10.60.2.30`. When correlating firewall rules with PCAPs, note the **hook stage and pre/post-NAT tuple**; otherwise you may wrongly think the firewall "matched the wrong IP."

## 14. Bidirectional TCP: Outbound SYN Alone Is Not Enough

A TCP connection traversing a gateway:

~~~mermaid
sequenceDiagram
    participant C as Client LAN 10.10.1.20
    participant G as Linux router/firewall
    participant S as Server 10.60.2.30
    C->>G: SYN: client:53001 → server:443
    Note over G: Route, RPF, conntrack NEW, FORWARD
    G->>S: SYN
    S-->>G: SYN/ACK: server:443 → client:53001
    Note over G: Reverse ingress, RPF, conntrack reply, FORWARD
    G-->>C: SYN/ACK
    C->>G: ACK
    G->>S: ACK
    Note over C,S: Verify live packets/ACK/TLS on both sides
~~~

### 14.1. Packet Loss Isolation Matrix

| Client TX | Gateway LAN Ingress | Gateway WAN Egress | Server RX | Priority Investigation Focus |
| --- | --- | --- | --- | --- |
| SYN present | Missing | Missing | Missing | Local routing, ARP/ND, client firewall, wrong capture |
| SYN present | SYN present | Missing | Missing | RPF, forwarding flag, route, netfilter `FORWARD`, NAT, tc |
| SYN present | SYN present | SYN present | Missing | Underlay/VPN/WAN, server ingress policy, MTU, capture |
| SYN present | SYN present | SYN present | SYN present | Check return SYN/ACK, listener/server policy |
| Server SYN/ACK sent | Reply hits gateway | Gateway doesn't exit LAN | Client misses it | Reverse RPF, conntrack zone/state, return route, SNAT/DNAT, `FORWARD` |
| TCP established | Large data repeats | One hop lacks data | HTTP/TLS stalls | PMTUD/ICMP PTB, packet loss, queues, proxy/backend |

**"Packet not seen" is a conditional observation.** Filters may fail after NAT, capture drops may occur, packets may offload, use another interface, or follow a different path. Confirm drops with **counters/logs/drop reasons** at the boundary.

## 15. Diagnosing `rp_filter` When Ingress Sees Packets Yet Egress Does Not

Suppose captures show:

~~~text
10:00:00.100 eth1 RX:
  IPv4 src=198.51.100.25 dst=10.60.2.30 tcp SYN 53124→443

10:00:00.101 gateway forwarding lookup to 10.60.2.30:
  routed via eth2 (per config; not yet seen on wire)

10:00:00.102 eth2 TX capture:
  no matching SYN seen during measurement window

10:00:00.103 reverse ip route lookup to 198.51.100.25:
  default via eth0, not ingress eth1

sysctl all.rp_filter=1; eth1.rp_filter=1
~~~

**Strong hypothesis:** Strict IPv4 `rp_filter` may be rejecting the source because the reverse route to `198.51.100.25` picks `eth0`. To confirm:

1. Verify packets **truly** arrive on `eth1` (not a virtual address on another overlay).
2. Read effective `rp_filter` combining `all` and `eth1`.
3. Inspect `ip rule`, routing tables, and **fwmark/`src_valid_mark`** to evaluate lookup in the live context.
4. Check `martian source` logs if enabled and specific enough to match IP/time/interface.
5. Check kernel/hook drop counters and `FORWARD` rules to rule out other drops.
6. If testing another setting is needed, do so in a **lab or approved change**, preserving anti-spoofing and return-path integrity before relaxing RPF.

### 15.1. How to Read Martian Logs

A kernel log may look like:

~~~text
IPv4: martian source 198.51.100.25 from 198.51.100.25,
       on dev eth1
ll header: ...
~~~

This output is **illustrative**; message formats, verbosity, and logging conditions vary by kernel. "Martian source" signals a **source validation/routing anomaly**; do not assume every martian log is strict `rp_filter`, and **absence of logs does not prove RPF didn't drop packets** because logging may be off or rate-limited.

## 16. Reading Counters and Logs Without Altering the System

A read-only incident collection bundle, run strictly on the **real gateway/namespace**:

~~~bash
# 1) Links, routes, policy, and forwarding
date -u '+%Y-%m-%dT%H:%M:%S%z'
ip -br link
ip -4 route show
ip -4 rule show
sysctl net.ipv4.ip_forward

# 2) Reverse-path filtering: on actual ingress interface
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
sysctl net.ipv4.conf.all.src_valid_mark
sysctl net.ipv4.conf.eth1.src_valid_mark

# 3) Conntrack table/counters
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
sudo conntrack -C
sudo conntrack -S

# 4) Netfilter rules and counters
sudo nft -a list ruleset

# 5) L4 sockets (meaningful only for local sockets)
ss -tinp

# 6) Kernel logs around fault timestamp
journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:05:00' --no-pager
~~~

Commands like `conntrack`, `nft`, and `journalctl` may require elevated privileges and expose sensitive metadata (IPs, service topology, marks, rules). Collect strictly within authorized incident scope, and never paste full rulesets or conntrack tables into public channels.

### 16.1. Recording Counter Deltas

| Source | Before | After | Delta | Valid Interpretation |
| --- | ---: | ---: | ---: | --- |
| `nft` `drop` rule in `FORWARD` | 2,000 | 2,005 | +5 | Five packets matched this rule in the window; uncertain if same flow if filter is broad |
| `conntrack -S` `insert_failed` | 100 | 102 | +2 | Two insert failures per kernel stats; do not equate directly to two HTTP errors |
| `ip -s link` RX errors | 10 | 10 | 0 | No change in this aggregate counter; does not rule out all errors |
| `tcpdump` dropped by kernel | 0 | 120 | +120 | Capture may **miss packets**; absence/sequence conclusions are weakened |

All numbers are **illustrative**. Counters can reset on restarts/driver reloads, split by CPU/namespace/queue, or carry backend-specific semantics. Record **timestamps and counting scopes**; never subtract pre-reboot counts from post-reboot counts.

## 17. Packet Capture Across Multiple Interfaces: Boundary Evidence

~~~bash
# Cap at 150 packets, basic headers, real interfaces
# A: client ingress
sudo tcpdump -i eth1 -nn -tttt -vvv -s 192 -c 150 \
  'tcp and host 198.51.100.25 and port 443'

# B: backend egress; since DNAT may apply, filter by backend IP at this hook
sudo tcpdump -i eth2 -nn -tttt -vvv -s 192 -c 150 \
  'tcp and host 10.60.2.30 and port 443'

# C: ICMP errors should not filter strictly on server IP (intermediate routers emit them)
sudo tcpdump -i eth1 -nn -tttt -vvv -s 192 -c 100 \
  'icmp or icmp6'
~~~

IPs/interfaces are examples, and **command A may miss packets** if ingress uses another VIP/backend or NAT rewrites ports. Match on the exact **4-tuple at each observation point** using proper capture filters. While `tcpdump -i any` helps discover which interface carries traffic, `any` uses cooked headers, obscures physical egress, and may log packets multiple times; **never** use `-i any` as standalone proof of on-wire traffic.

### 17.1. Capture Checksums, Offloads, and NAT

On a TX host, GSO/TSO can produce `tcp.len` larger than interface MTU, and uncomputed TX checksums may appear as `incorrect` in Wireshark. **Never infer wire checksum corruption or jumbo frames** solely from a TX host capture. Under NAT, source/destination IPs/ports change between observation points. Captures inside tunnels show **inner** packets, while physical NICs show **outer** IP packets.

### 17.2. When Deeper Tracing Is Needed

In approved environments, admins may enable **nft trace**, kernel drop-monitoring, or eBPF tracing to pinpoint the exact hook/rule/drop reason. However, **enabling tracing/debug logs alters operational behavior and overhead**, generating heavy log volume and exposing metadata; this lesson does not require doing so. With read-only access, preserve PCAPs, counters, and routing state, and document the evidence gaps.

## 18. Six Diagnostic Scenarios

### Scenario A — Multi-Homed Gateway Strict RPF Drops Valid Packets

**Symptom:** A client branch via ISP-B sends TCP SYN into `eth1`, `eth2` never transmits SYN to the backend, while ISP-A clients work fine.

**Evidence:** Effective `rp_filter=1` on `eth1`; reverse route to client source picks `eth0`; martian logs/counters correlate while `FORWARD` shows no matching drops.

**Provisional conclusion:** Strict RPF conflicts with the current asymmetric route; verify packet identity and policy routing/marks. **Remediation:** Redesign source routing/ingress policy or apply scoped RPF adjustment with approval while preserving anti-spoofing; never blindly set `rp_filter=0` network-wide.

### Scenario B — FORWARD Accepts, Yet IPv4 Forwarding Is Disabled

**Symptom:** `accept tcp dport 443` exists in nft `FORWARD`, packets enter the gateway, yet none reach the backend.

**Evidence:** `net.ipv4.ip_forward=0` in that exact network namespace/router, route to backend exists, and ingress sees SYN.

**Provisional conclusion:** The kernel is not forwarding IPv4 per current config; firewall rules cannot override the forwarding flag. **Next step:** Confirm host role, network ownership, and change review; never turn on forwarding unilaterally as it may violate security segmentation.

### Scenario C — Conntrack Table Saturates Under Connection Burst

**Symptom:** New TCP SYNs fail intermittently while established connections keep working; UDP/NAT flow counts jumped after a rollout.

**Evidence:** `nf_conntrack_count` hugs `nf_conntrack_max` during the fault window; kernel logs report table full, `conntrack -S` insert/drop counters climb concurrently; PCAP shows new-flow SYNs arriving at gateway and never exiting.

**Provisional conclusion:** Conntrack capacity pressure. **Next step:** Evaluate connection churn, UDP timeouts, flow ownership, memory/hash bucket sizing, and rules/conntrack zones; consider approved tuning rather than flushing the table or raising max arbitrarily.

### Scenario D — DNAT to Backend, Yet Replies Take Another Path

**Symptom:** SYN to VIP is DNATed to backend; backend emits SYN/ACK, yet the client never completes the connection.

**Evidence:** Gateway receives/forwards SYN; backend's default route points to a different gateway; return packets bypass the box holding the conntrack/NAT mapping and reach the client from the wrong source or get dropped.

**Conclusion:** Asymmetric return path breaks stateful NAT. **Next step:** Route replies back through the stateful gateway or implement scoped SNAT/architectural adjustment per policy; adding `ESTABLISHED accept` on a gateway that never sees replies will not fix it.

### Scenario E — Policy Mark and rp_filter Mismatch Route Table

**Symptom:** Tunnel traffic marked via `fwmark` uses a dedicated routing table, yet a group of return/inbound packets log martians; unmarked `ip route get` points out a different interface.

**Evidence:** `ip rule` uses `fwmark`, `src_valid_mark` is disabled/mismatched or mark is applied after source validation; captures and debug counters confirm one-way handling.

**Provisional conclusion:** Mismatch between reverse-path lookup and policy marking, **not** automatic proof to disable RPF. **Next step:** Trace mark hook timing, route tables, and ingress, and test controls in a lab; any mark/RPF changes must align bidirectionally.

### Scenario F — UDP/QUIC Replies Time Out Behind NAT

**Symptom:** QUIC works immediately on initial requests yet times out for some clients after idle periods; TCP/HTTPS remains healthy.

**Evidence needed:** UDP conntrack tuples/zones before and after idle, timeout config, NAT mappings, client/server QUIC logs, and return paths; replies fail to match expired mappings after idle.

**Provisional conclusion:** NAT/conntrack idle timeout or path/state churn is worth investigating. **Do not** blame `rp_filter` or claim "UDP has no connection state"; QUIC runs over UDP with distinct session/ACK/application handling. **Next step:** Pinpoint where packets drop, then evaluate scoped, approved keepalive/policy/timeout changes.

## 19. Hypothetical Data Lab: Pinpointing Where the Packet Drops

Suppose a Linux gateway has:

~~~text
Gateway ingress: eth1
Gateway backend egress: eth2
Gateway other uplink: eth0
Client source: 198.51.100.25:53124
Backend:       10.60.2.30:443

sysctl net.ipv4.ip_forward = 1
sysctl net.ipv4.conf.all.rp_filter  = 1
sysctl net.ipv4.conf.eth1.rp_filter = 1
sysctl net.ipv4.conf.all.src_valid_mark  = 0
sysctl net.ipv4.conf.eth1.src_valid_mark = 0

Routing:
  to backend 10.60.2.30: via eth2
  best reverse route to 198.51.100.25: via eth0
  actual client packet enters on eth1

Observation UTC:
  10:00:00.100 eth1 tcpdump: inbound SYN client→backend
  10:00:00.101 eth2 tcpdump: no SYN seen
  10:00:00.102 kernel log: martian/source validation for client src iif eth1
  10:00:00.103 FORWARD drop counter: no increase in 5s window
  10:00:00.104 conntrack -C: far below max limit
~~~

**Questions and Answers:**

**Q1.** Is this a local `INPUT` packet or routed `FORWARD` per the topology?

*Answer:* Destination is backend `10.60.2.30` via `eth2`, so it is **routed forwarding** if it passes source validation and routing—not a local gateway socket.

**Q2.** Does `ip_forward=1` guarantee the packet exits `eth2`?

*Answer:* No. It only enables the forwarding mechanism; source validation, routing policy, firewalls, conntrack, tc, and neighbors can still drop it.

**Q3.** What is the effective `rp_filter` on `eth1`?

*Answer:* `max(all=1, eth1=1) = 1`, i.e., **strict** under standard Linux IPv4 semantics.

**Q4.** Why might strict RPF drop it?

*Answer:* The packet arrived on `eth1`, yet the **best reverse route to the source** uses `eth0`. Strict source validation requires the reverse interface to match ingress per the described policy.

**Q5.** If `all.rp_filter=2` and `eth1.rp_filter=1`, what is the effective mode?

*Answer:* `max(2, 1) = 2`, i.e., **loose**, not strict. Do not assume loose mode is safe on every network.

**Q6.** Does `FORWARD` drop counter staying flat prove netfilter/firewall isn't involved?

*Answer:* No. Packets may drop **before `FORWARD`**, in another base chain, XDP/tc, routing/RPF, or an unmatched filter. Verify the exact path and hooks.

**Q7.** Should you run `sysctl -w net.ipv4.conf.all.rp_filter=0` immediately?

*Answer:* No. That disables source validation host-wide and introduces spoofing risks. Confirm root cause, review return routing design, and use scoped, approved changes.

**Q8.** If `conntrack -C` is far below max, does that rule out all conntrack faults?

*Answer:* No. State mismatches, different zones, `INVALID`, timeouts, sub-second burst pressure, `notrack`, or bad NAT rules can still happen. It only weakens a sustained table-full hypothesis.

**Q9.** If packets enter `eth1` and `ip route get dest` uses `eth2`, why still check the route to the source?

*Answer:* Forward route to **destination** and reverse route to **source** are separate lookups; strict RPF checks the reverse direction toward the source to validate ingress.

**Q10.** If client and backend run IPv6, is checking `net.ipv4.conf.all.rp_filter` sufficient?

*Answer:* No. That is an **IPv4** setting. IPv6 requires separate routing, forwarding, ND, firewall, and source-validation review, plus ICMPv6 PTB for PMTUD.

**Q11.** Does conntrack showing `ESTABLISHED` prove the TCP 3-way handshake and HTTP response succeeded?

*Answer:* No. Conntrack `ESTABLISHED` reflects bidirectional tracking; check TCP ACKs, TLS, HTTP, and socket logs to confirm completion.

**Q12.** Why can NAT replies mismatch when a backend replies via a different gateway?

*Answer:* The other gateway lacks the **same conntrack/NAT mapping/zone**; the expected client source IP/port isn't reverse-NATed or policy drops the reply. Fix return routing or use compatible state/architecture.

**Q13.** Is `conntrack -L` missing a UDP flow after 60s idle standalone proof that QUIC failed from timeout?

*Answer:* Not yet. Confirm the flow was tracked earlier, check timeouts, zone/namespace, logs, NAT mappings, QUIC keepalives, return packets, and timestamps.

**Q14.** If gateway capture on `eth2` shows a 32 KiB TCP IP length despite MTU 1500, can you conclude the route is sending jumbo frames?

*Answer:* No. That can be a GSO/TSO super-packet **prior to NIC segmentation**; compare post-segmentation wire captures and offload settings rather than altering MTU from a host capture.

**Q15.** Why can ICMPv6 PTB be dropped despite a TCP `established,related` allow rule?

*Answer:* Conntrack state may be missing/mismatched, the quoted ICMP packet may not match, replies may traverse a different firewall, or an earlier chain/policy drops it; check ICMPv6 Type 2 Code 0, quoted flows, and two-sided counters.

## 20. Comparing Competing Causes to Avoid Fixing the Wrong Layer

| Symptom | Could Be RPF? | Could Be Conntrack/NAT? | What to Verify |
| --- | --- | --- | --- |
| SYN enters `eth1`, never exits `eth2`, reverse route on `eth0` | **Strongly fits strict RPF** | Could coexist | Effective RPF, marks, martians, routes, counters |
| SYN never reaches gateway ingress | Hasn't reached gateway RPF | Hasn't reached gateway conntrack | Client route/L2, upstream ACL, right capture |
| SYN reaches backend, SYN/ACK reaches gateway, misses client | Possible reply RPF fail | **Strongly fits return state/NAT/path issue** | Reply ingress, tuples, zone, reply route, `FORWARD` |
| New TCP fails in bursts, conntrack table near max | Not typical | **Table pressure** suspect | Count/max, insert errors/drop logs over time |
| TCP socket `ESTAB`, TLS verification fails | Does not explain | Does not explain | SAN/SNI/chain/trust store/clock |
| UDP/QUIC fails after idle | Not typical | UDP state/timeout possible | Conntrack tuple, timing, NAT rebinding, app logs |
| IPv6 global exists, no default router/neighbor | IPv4 `rp_filter` doesn't explain | Insufficient | RA/RS, NS/NA, IPv6 routes, local firewall |
| Small packets OK, large downloads hang, ICMP PTB blocked | RPF not needed to explain | Policy may block `RELATED` PTB | PMTU, ICMP type/code, does sender receive it? |
| `tcpdump` shows oversized length or bad checksum on TX host | Not proof of RPF | Not proof of table issue | TSO/GSO/checksum offload, wire capture |
| `FORWARD` accept counter rises, nothing on egress | Doesn't rule out other layers | Possible state/offload issue | Multiple hooks, postrouting, routing, tc/NIC/neighbor |

## 21. Linux Gateway Diagnostic Decision Diagram

~~~mermaid
flowchart TD
    A["App fails connecting across Linux gateway"] --> B["Confirm src/dst/port, IPv4/IPv6, path, NAT, netns, UTC"]
    B --> C["Capture on exact ingress interface"]
    C --> D{"Original packet seen at ingress?"}
    D -->|"No"| E["Client route/L2/upstream firewall/capture filter"]
    D -->|"Yes"| F{"Local host target or transit?"}
    F -->|"Local"| G["INPUT hooks, local listener, socket, TLS/HTTP"]
    F -->|"Transit"| H["ip_forward/IPv6 forwarding, route, ip rule, RPF"]
    H --> I{"Kernel source/route valid?"}
    I -->|"Unclear"| J["all+iface rp_filter, source reverse route, marks, martian logs"]
    I -->|"Yes"| K["FORWARD hooks, conntrack zone/state, NAT mapping"]
    J --> K
    K --> L{"Egress packet appears?"}
    L -->|"No"| M["Rule/drop counters, tc/XDP, neighbor, conntrack pressure"]
    L -->|"Yes"| N["Capture server ingress and reply direction"]
    N --> O{"Reply returns via same gateway/zone?"}
    O -->|"No"| P["Asymmetric route/NAT state/path issue"]
    O -->|"Yes"| Q["TCP ACK, PMTUD, TLS/HTTP, app/proxy logs"]
    E --> R["Control check/time window, update hypothesis"]
    G --> R
    M --> R
    P --> R
    Q --> R
    R --> S["Propose only evidence-backed change with scope & rollback"]
~~~

**When a branch remains unclear, never jump straight to editing configs.** You may need additional captures at gateway egress and client/server, time-aligned rule counters, or route/mark/netns verification before concluding.

## 22. Field Investigation Runbook

1. **Pin down app symptom:** DNS resolution, SYN timeout, TCP reset, TLS verify, HTTP 502/504, QUIC idle, one-way vs. two-way data.
2. **Identify real flow:** source/destination IP:port, IPv4/IPv6, VIP/backend, SNI/URL, NAT mapping, source pod/namespace/VRF.
3. **Determine Linux's role:** local receiver, router, NAT gateway, tunnel endpoint, bridge, proxy, or load balancer.
4. **Inspect ingress packet:** right interface, packet length, TCP flags, timestamps, filters, offload/capture drops.
5. **Inspect routing and forwarding:** `ip route`, `ip rule`, reverse route to source, interface MTU, and `ip_forward`/IPv6 forwarding.
6. **Check IPv4 RPF:** `conf/all` + `conf/ingress`, 0/1/2, `src_valid_mark`, fwmarks, asymmetric/ECMP/VRF paths, martian logs if any.
7. **Inspect netfilter and conntrack:** hook/family/priority, `FORWARD` vs. `INPUT`, `ct state`, conntrack original/reply tuples, zone, NAT, `notrack`.
8. **Check capacity/state:** conntrack count/max, windowed event/drop counters, TCP/UDP timeouts, and server/gateway CPU.
9. **Verify both directions:** server SYN capture, reply SYN/ACK, return path, reverse NAT, and TCP ACK; for large data stalls, inspect PMTUD/ICMP.
10. **Propose fixes strictly on the proven layer:** route policy, RPF scope, source validation, NAT, forwarding, or firewall per evidence, with approver and rollback.
11. **Verify positive and negative tests:** permitted flows complete TCP/TLS/HTTP or UDP app checks; unauthorized flows stay blocked; anti-spoofing remains intact.
12. **Monitor for recurrence:** new/established flows, conntrack pressure, martian/drop counters, and TCP retrans/HTTP errors across multiple load windows.

### 22.1. Distinguishing Positive and Negative Tests

- **Positive test:** an authorized client reaches the backend using the right IP/port/SNI, TCP handshake and TLS verify pass, and HTTP business responses succeed; test large payloads if relevant.
- **Negative test:** unauthorized sources/zones **remain** blocked by the firewall; anti-spoofing holds per design. Never generate spoofed-IP traffic in production to test without explicit authorization.
- **Observability:** After rule changes, track packet counters and conntrack state, though never declare success from "counter incremented" while the app still fails.

## 23. Technical Investigation Report Template

~~~text
Incident ID / UTC time / clock uncertainty:
Symptom: SYN timeout / reset / TLS / HTTP / UDP/QUIC:
Client host/pod/namespace, source IP:port, IP family:
VIP/dest IP/port, backend IP, SNI/Host, proxy/LB:
Linux node, ingress/egress interfaces, VRF/tunnel/bridge:
Ingress capture file/time/filter, pre-NAT packet:
Egress capture file/time/filter, post-NAT packet:
IPv4/IPv6 routes and policy rules; reverse route to source:
IPv4 forwarding / IPv6 forwarding in exact context:
all.rp_filter / ingress.rp_filter / effective mode:
src_valid_mark, fwmark/ct mark, and hook where mark is set:
Martian/rp_filter/source validation logs and counter deltas:
nft/iptables backend, table family, hook, priority, rule ID:
FORWARD/INPUT/OUTPUT match/drop counters with timestamps:
nf_conntrack_count/max; conntrack -S, timeouts:
Conntrack original/reply tuple, zone, NAT translation:
NEW/ESTABLISHED/RELATED/INVALID/UNTRACKED state and meaning:
Server saw SYN? Where did reply SYN/ACK travel? TCP ACK received?:
ICMP Frag Needed/PTB, tunnel PMTU if large data stalls:
NIC/queue/capture drops, TSO/GSO/GRO checksum offload:
TLS/HTTP/UDP app logs, request ID/trace ID:
Evidence of packet present/absent per boundary:
Supported hypothesis, open competing hypotheses:
Proposed change: scope, security impact, approver:
Rollback, positive + negative validation, performance:
Conclusion with confidence level, owner, and follow-up:
~~~

### 23.1. Sample Report with Bounded Conclusions

> **Symptom:** A group of clients via ISP-B cannot reach TCP/443 on the backend across the Linux gateway; ISP-A clients succeed. SYNs from ISP-B are seen on `eth1`, yet no matching SYNs appear on `eth2` in the capture window. `ip_forward=1`, conntrack usage is well below limit.
>
> **Evidence:** Effective IPv4 `rp_filter` is strict on `eth1` (`all=1, eth1=1`). Reverse route to client source in the current context prefers `eth0`, not `eth1`. Kernel martian logs match client IP/source/interface and timestamp; `FORWARD` drop counters did not rise during failing flows. Live mark/policy routing must still be confirmed before finalizing.
>
> **Provisional conclusion:** **Reverse-path validation via strict `rp_filter` on asymmetric ingress is the strongest hypothesis.** There is no evidence that a missing TCP/443 rule caused it. We do not recommend opening all `FORWARD` or disabling RPF host-wide.
>
> **Controlled next plan:** Review multi-uplink architecture, route policies/`fwmark`, anti-spoofing, and symmetric return feasibility; propose scoped source-validation/route fixes after approval, validate both valid and unauthorized traffic, and re-measure TCP/TLS/HTTP from affected clients.

## 24. Key Takeaways

**Linux forwarding, conntrack, NAT, and IPv4 `rp_filter` solve distinct problems.** `ip_forward=1` enables IPv4 forwarding without guaranteeing packets pass firewalls or reach destinations. Conntrack tracks **original/reply flows** to support NAT and stateful filtering; `ct ESTABLISHED` is neither a TCP socket `ESTABLISHED` state nor proof of HTTP success. `rp_filter` validates **IPv4 source addresses via reverse routing**, so strict/loose behavior must be evaluated against **ingress interface, `all`+interface values, policy routing, fwmarks, and path asymmetry**. IPv6 maintains its own routing/forwarding/ND/PMTUD mechanisms—never infer them from IPv4 RPF sysctls.

Remember the sequence: **identify flow/namespace/interface → capture ingress → inspect destination route and reverse source route → check forwarding flags and effective `rp_filter` → read conntrack original/reply tuples, zones, states, NAT, and counters → review `INPUT`/`FORWARD`/`POSTROUTING` hooks → capture egress and return path → isolate other TCP/TLS/HTTP or UDP/QUIC errors → change only the proven point with positive/negative validation**. That is how you explain a "vanishing" packet with facts rather than blindly toggling Linux protections.
