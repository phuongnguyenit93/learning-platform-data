# Distinguishing Stateful Firewalls from Stateless Packet Filters

An application on an internal network connects to a TCP/443 API. Packet capture shows the client's SYN reaching the server and the server sending SYN/ACK, yet the client still reports `connect timeout`. Someone checks an ACL, sees a rule allowing `client → server:443`, and claims the firewall cannot be the cause. That assessment **is incomplete**: if the filter is **stateless**, the return packet `server:443 → client:ephemeral_port` may need its own reverse rule. If the firewall is **stateful**, return packets are typically permitted based on the previously accepted flow, but only if state was created, still exists, and **the reply traverses the stateful device**.

This lesson belongs to the **Firewall and Policies** chapter of the `NETWORK_TROUBLESHOOTING` module. The goal is not to debate which firewall type is "better" in general, but to **accurately identify the decision mechanism along the flow's path**, analyze rules by direction, TCP/UDP/ICMP, NAT, and conntrack, and use counters, logs, and packet captures to prove where packets drop before changing configurations.

## 1. Learning Outcomes

After this lesson, you can:

- Explain how **stateless packet filtering** matches each individual packet against an ACL versus how a **stateful firewall** uses a flow/connection state table.
- Distinguish **initiating** packets from **reply** packets in TCP, UDP, and ICMP; avoid confusing conntrack state with a TCP socket `ESTABLISHED` state or application health.
- Determine when an explicit reverse ACL is required versus when `ESTABLISHED/RELATED` rules or equivalent stateful mechanisms permit replies.
- Read policies by **source/destination IP, port, protocol, interface, direction, rule order, action**, and state; account for NAT, proxies, load balancers, and zones/VRFs.
- Distinguish **missing return rule**, **missing state**, **expired state**, **asymmetric routing**, **overloaded conntrack table**, **blocking by another ACL**, and server/TLS/HTTP failures.
- Design read-only/low-intrusion tests, record timelines and 4-tuples, and verify results in **both directions** of a flow.

## 2. Two Mechanisms for Deciding Whether to Permit or Block Packets

### 2.1. Stateless Packet Filters

A stateless packet filter evaluates **each packet independently** using fields present in that packet and metadata at the inspection point, such as:

- Source and destination IP addresses (or prefixes/subnets).
- Network/transport protocol: TCP, UDP, ICMP/ICMPv6, etc.
- Source and destination ports for TCP/UDP; ICMP type/code if supported by the ACL mechanism.
- Ingress/egress interface, `ingress/egress` direction, zone, pre/post-NAT addresses depending on filter placement.
- Sometimes TCP flags, DSCP, or other header fields.

Each packet is matched against rules; **accepting a prior packet does not automatically grant permission to a return packet**. A stateless config opening only outbound TCP/443 without an appropriate inbound rule can let SYN reach the server while blocking SYN/ACK.

**Stateless does not mean "permit everything,"** nor does it mean a device lacks logging/counters. Stateless ACLs can be very strict with explicit rules and ordering; they simply do not rely on a flow-tracking state machine to determine whether a packet is a reply to an already permitted flow.

### 2.2. Stateful Firewalls

A stateful firewall can **remember permitted initiating flows** and use a state table to recognize reverse or subsequent packets. On Linux Netfilter, the mechanism commonly used is **connection tracking (conntrack)**. Other platforms have session tables or proprietary mechanisms.

Example: client `10.20.1.15:52346` opens a connection to `10.60.2.30:443`:

1. SYN from client to server is checked against **rules permitting new connections**.
2. When processed by conntrack, the tracker creates an entry matching the tuple and context.
3. SYN/ACK from the server traverses **the same tracking domain**; the firewall can recognize it as a valid reply and allow it under stateful policy.
4. Subsequent packets are evaluated against state, TCP validity, and relevant rules.

This **does not mean every packet from the server is allowed**. A new connection **initiated by the server itself** still requires a policy permitting that initiating direction. The firewall can also reject packets that do not match state, whose state expired, or that are invalid.

### 2.3. Comparison Diagram at a Single Boundary

~~~mermaid
flowchart TB
    P["Packet arrives at firewall"] --> X{"How does the device operate?"}
    X -->|"Stateless"| A["Compare headers + interface + ACL"]
    A --> B{"Does this packet match an ALLOW rule?"}
    B -->|"Yes"| C["Pass current packet"]
    B -->|"No"| D["DROP / REJECT per policy"]
    X -->|"Stateful"| E["Look up flow/session/conntrack state"]
    E --> F{"Does packet belong to a permitted flow?"}
    F -->|"Yes, valid"| G["Apply stateful rule for packet"]
    F -->|"No / no state"| H["Check rules for NEW or INVALID flow"]
    H --> I{"Is there an allow rule?"}
    I -->|"Yes"| J["Pass and optionally create/update state"]
    I -->|"No"| D
~~~

This is a **conceptual model**. Whether state is created before or after filtering, NAT hook ordering, `INVALID` handling, entry lifetimes, rule evaluation order, and default actions **depend on the platform and chain position**; never use the diagram to assume a specific implementation always creates state after an accept rule.

## 3. Quick Comparison Table

| Criterion | Stateless Filter | Stateful Firewall |
| --- | --- | --- |
| Decision unit | Individual packet | Packet **plus** flow/session state table |
| Inputs | Headers, interface, zone, ACL | Headers/ACL **and** state, timeouts, certain protocol checks |
| Return packets | Must match a corresponding return rule | Can be permitted via state of a valid flow |
| TCP SYN/SYN-ACK/ACK | Packets evaluated independently | Tracks handshake/sequence and bidirectional flow |
| UDP | Stores no relationship across datagrams | Can create **UDP pseudo-state** with idle timeout |
| ICMP | May require explicit type/code and direction rules | Can classify Echo replies or ICMP errors linked to related flows |
| Sensitivity to asymmetric routing | Independent of local state, though still dependent on ACLs on both paths | Highly sensitive if both directions cross firewalls **without shared state** |
| Per-flow memory | No mandatory per-flow entry storage | Requires state table and timeout/capacity management |
| Failure when table fills | No equivalent mandatory state table mechanism | May fail creating new flows or evict/drop |
| Return-rule risks | Overly broad ephemeral port rules if poorly designed | Overly broad NEW policy, stale state, confusing `ESTABLISHED` with "allow everything" |
| Logging/counters | Yes, platform-dependent | Yes, platform-dependent; adds per-flow state/counters |
| Relation to NAT | May coexist on same device, not NAT itself | Often integrated with NAT/conntrack, **not synonymous with NAT** |
| L7 inspection | Does not validate HTTP/TLS automatically | **Statefulness alone does not understand HTTP/TLS**; needs separate proxy/IPS/L7 features |
| Primary diagnostic issues | Rule/direction/interface/ACL matching | Rule/direction **plus** state table, timeouts, asymmetry, capacity |

**Core conclusion:** Stateful firewalls make policies that **permit replies for allowed sessions** far more convenient; stateless ACLs are simple and predictable per packet, but must be designed **explicitly in both directions**. Both can still suffer from misconfigured rules, implicit denies, missing logs, or placement at the wrong hop.

## 4. TCP Handshake Viewed Through Both Firewall Types

Example using internal network addresses:

- Client: `10.20.1.15:52346`.
- Server: `10.60.2.30:443`.
- Firewall F in between, defaulting to blocking packets that do not match allow rules.
- Policy intent: **client may initiate connections to server TCP/443**, server must not initiate new connections back to client.

~~~mermaid
sequenceDiagram
    participant C as Client 10.20.1.15:52346
    participant F as Firewall F
    participant S as Server 10.60.2.30:443
    C->>F: SYN 52346 → 443
    Note over F: Forward rule permits NEW client → server
    F->>S: SYN
    S-->>F: SYN/ACK 443 → 52346
    alt F stateless, missing inbound reply rule
        Note over F: No return ACL match → DROP
        Note over C: Waits for SYN/ACK; usually SYN-SENT/retransmits
    else F stateless with bidirectional ACLs
        F-->>C: SYN/ACK via explicit return rule
        C->>F: ACK
        F->>S: ACK if rule matches
    else F stateful, valid state on F
        F-->>C: SYN/ACK matches created flow
        C->>F: ACK
        F->>S: ACK if valid per policy
    end
~~~

**Note:** the diagram shows three conditional branches for comparison, **not one connection executing all three ways simultaneously**. Client TCP state `SYN-SENT` is a **TCP socket state**, not synonymous with `NEW` in conntrack.

### 4.1. Per-Packet Evaluation Example

| Packet | Packet-Direction 4-Tuple | Stateless with Outbound TCP/443 Allow Only | Stateless with Proper Bidirectional ACLs | Stateful Allow NEW Client→Server + Valid Replies |
| --- | --- | --- | --- | --- |
| SYN | `10.20.1.15:52346 → 10.60.2.30:443` | Passes | Passes | Passes; may create flow state |
| SYN/ACK | `10.60.2.30:443 → 10.20.1.15:52346` | **Blocked** without return rule | Passes | Passes if matching state/policy |
| Final ACK | `10.20.1.15:52346 → 10.60.2.30:443` | Could pass per ACL, if SYN/ACK had arrived | Passes | Passes if state/policy valid |
| TLS/HTTP data | Both directions, same tuple | Per headers/rules in each direction | Per headers/rules in each direction | Per state/policy; does not prove TLS payload valid |
| Server opens **new** TCP to `10.20.1.15:52346` | `10.60.2.30:<new_port> → 10.20.1.15:52346` | Per packet rules | If inbound rule is broad, may **pass accidentally** | Not treated as a reply; requires matching NEW policy |

In the last row, **the client's ephemeral port is not an "open service port."** A stateless inbound ACL like `server TCP source port 443 → client destination ports 1024–65535` may accept **spoofed packets resembling replies** outside a real session, depending on scope and policy. Stateful filtering reduces this risk by verifying state, though it does not eliminate all security risks or all spoofing vectors.

### 4.2. Why Checking Only One Direction Is Not Enough

On the client, a TCP connection timeout can result from:

1. SYN **never leaving the client** due to routing/local firewall.
2. SYN leaving the client but **blocked before the server**.
3. SYN reaching the server, which has no listener or blocks it, returning RST or nothing.
4. Server emitting SYN/ACK, which a **return-path firewall blocks** or a different return route drops.
5. SYN/ACK reaching the client, while the final ACK **never reaches the server**; both ends see inconsistent state.

Therefore, capture packets **before and after the firewall** in both directions, and inspect rules/state at the same timestamp. "SYN reached the server" only rules out some forward-path failures—it **does not rule out a return-path firewall**.

## 5. What Does “State” Mean in Practice?

Many Linux systems use **conntrack states** to evaluate packets, commonly `NEW`, `ESTABLISHED`, `RELATED`, `INVALID`, and sometimes `UNTRACKED`. These are **classification labels of the flow tracker**, not directly the `ss` output of an application.

| Conntrack State | General Meaning | Correct Interpretation |
| --- | --- | --- |
| `NEW` | Packet belongs to a flow seen as new / not yet observing valid bidirectional traffic | Not strictly equivalent to TCP `SYN`; occurs in UDP or other packets per tracking logic |
| `ESTABLISHED` | Tracker considers packet part of a flow with bidirectional exchange per its criteria | **Does not prove TCP sockets are ESTABLISHED** at both ends or HTTP 200 |
| `RELATED` | Packet/flow has a recognized relationship to another flow, e.g., some ICMP errors quoting original headers | Not all ICMP is RELATED; requires valid association/protocol and policy |
| `INVALID` | Conntrack cannot determine the packet is valid for a flow per applied logic | Can result from state timeout, asymmetric paths, out-of-window packets, or other errors |
| `UNTRACKED` | Packet exempted from tracking at a given hook/policy | No conntrack state is built for that traffic at that observation point |

**Warning about `ESTABLISHED`:** In `ss -tan`, `ESTAB` is the TCP endpoint socket state. In `nftables ct state established`, it is the conntrack state. In `conntrack -L -p tcp`, there is also a **TCP protocol state** inside the record. These three displays do not align one-to-one at every instant. A firewall may classify the return direction as established before the server receives the final ACK.

### 5.1. TCP: How State Is Created, Updated, and Expired

A stateful firewall generally tracks:

- **Original direction:** tuple of the initiating packet.
- **Reply direction:** tuple matching the return path, possibly affected by NAT.
- TCP metadata and phase-appropriate timeouts, implementation-dependent: SYN, data, FIN/RST.
- Conditions for subsequent packets by state/sequence window/policy and offload capabilities.

An entry can be removed upon idle timeout, session teardown, administrative policy, unsynchronized failover, or overload. **No state** on a firewall does not prove no socket exists on the client/server.

### 5.2. UDP: Stateful Without a TCP Handshake

UDP has no SYN/SYN-ACK/ACK. A stateful firewall can still create a **UDP flow state** when a client sends a datagram to a peer, then permit reply datagrams **matching the address/port and policy**. Once the idle timeout expires, inbound packets from outside may no longer be recognized as replies.

Example:

~~~text
Client 10.20.1.15:54000  →  DNS server 10.60.2.53:53     UDP query
DNS    10.60.2.53:53     →  Client 10.20.1.15:54000      UDP response
... silence, state expires ...
DNS    10.60.2.53:53     →  Client 10.20.1.15:54000      late UDP packet
~~~

The last packet can be dropped by policy for lacking matching state even though the client's UDP socket remains open. Conversely, **sending a new UDP query from the client** can create fresh state and make the app "suddenly work again"; that test **does not prove** the old state stayed alive.

With **QUIC over UDP**, QUIC-layer connection IDs and path validation can handle some NAT rebinding scenarios, yet typical firewalls still evaluate primarily **IP/UDP tuples, state, and timeouts**, unless a QUIC-aware component exists. An active QUIC connection in the application does not guarantee the firewall keeps UDP state forever.

### 5.3. ICMP/ICMPv6 and RELATED Traffic

Certain **ICMP errors** (such as IPv4 Fragmentation Needed or ICMPv6 Packet Too Big) embed the header of the triggering packet, allowing stateful firewalls to mark them `RELATED` when information suffices and policy allows. Do not blindly block all ICMP: **Path MTU Discovery** and other network functions may depend on them.

ICMP Echo Request/Echo Reply can be tracked as matching flows; however, **ICMP types/codes** and IPv6 messages like Neighbor Discovery have distinct requirements. Simply "opening ESTABLISHED,RELATED" **does not substitute** for designing essential ICMPv6 policies in real deployments.

## 6. Stateful Firewalls Are Neither NAT Nor L7 Proxies

**NAT** is an address/port translation mechanism; **firewall filtering** decides whether packets pass; **conntrack** stores flow information. They often cooperate but perform distinct roles:

| Component | Primary Function | Diagnostic Questions |
| --- | --- | --- |
| Stateless ACL | Matches packets independently against rules/headers/interface | Is the packet using **pre- or post-NAT** IP/port? Does a return rule exist? |
| Stateful firewall | Evaluates rules and flow/session state | Was initiation permitted? Where is the entry? Does reply match? Is state still active? |
| NAT/SNAT/DNAT | Translates source/destination IP:port | What are original/reply mappings? Are public ports exhausted? |
| L4 load balancer | Distributes TCP/UDP flows per policy | Does the LB alter tuples, terminate TCP, or forward packets? |
| Reverse proxy/L7 gateway | Can terminate TLS/HTTP and open new upstream connections | Are client→proxy and proxy→backend **two separate flows** needing independent checks? |
| TLS inspection/IDS/IPS | Applies higher-layer checks when configured | Which inspection/certificate/app-specific policy is intervening? |

Illustrative SNAT example (both public addresses are in **documentation ranges**, not real Internet targets):

~~~text
Pre-SNAT on LAN:
  TCP 10.20.1.15:52346  →  198.51.100.30:443

Post-SNAT on WAN:
  TCP 203.0.113.5:61004  →  198.51.100.30:443

Reply on WAN:
  TCP 198.51.100.30:443  →  203.0.113.5:61004

Reply post-reverse-NAT on LAN:
  TCP 198.51.100.30:443  →  10.20.1.15:52346
~~~

If a WAN capture filters only on `10.20.1.15`, the result may be empty because the source IP **was SNATed**. You cannot conclude the firewall dropped packets just from not seeing a private IP on the WAN.

A packet can match a stateful session yet still be blocked by **another rule, policy zone, IPS, or routing condition** depending on design. An "allow ESTABLISHED" does not bypass every other mechanism on the device; inspect **hook/chain order and actual decision logs**.

## 7. Reading Rules by Direction: The Most Practical Difference

Suppose the policy is: "Client subnet `10.20.1.0/24` may initiate HTTPS to `10.60.2.30:443`; server may not initiate new TCP connections to client."

### 7.1. **Stateless** Description (Pseudocode, Not Configuration Commands)

~~~text
At boundary F, evaluate both packet directions independently:

ALLOW forward:
  source 10.20.1.0/24, destination 10.60.2.30,
  TCP, destination port 443,
  direction client-side → server-side

ALLOW reverse (if needed and safely designed):
  source 10.60.2.30, TCP source port 443,
  destination 10.20.1.0/24, appropriate destination port range,
  direction server-side → client-side

DEFAULT: DENY packets matching no rule
~~~

**Security limitation:** a reverse ACL relying on **source port 443** merely states "the packet looks like a reply" from headers; **it does not verify** it belongs to a client-initiated flow. Stateless designs can tighten subnet/port/interface/TCP flag constraints per device, yet checking the ACK bit **is not cryptographic proof** of a valid connection. In practice, choosing an ephemeral port range must align with client OS/NAT and policy, rather than blindly opening the entire Internet inbound.

### 7.2. **Stateful** Description (Pseudocode, Not Configuration Commands)

~~~text
ALLOW NEW flow:
  original source 10.20.1.0/24, destination 10.60.2.30,
  TCP destination port 443, direction client → server

ALLOW packets belonging to ESTABLISHED / RELATED state
  (only when corresponding state and policy are valid)

HANDLE INVALID / UNTRACKED explicitly per platform design
DEFAULT: DENY unauthorized NEW and non-conforming traffic
~~~

Here the firewall validates return packets using **flow state** established by an authorized initiating packet, rather than relying solely on the server's source port. This design reduces the need for broad inbound ACLs covering all client ephemeral ports.

### 7.3. Two nftables Expression Examples for **Identification**, Not Deployment

When **reading an existing Linux ruleset**, you may encounter lines like:

~~~text
ct state established,related accept
ip saddr 10.20.1.0/24 ip daddr 10.60.2.30 tcp dport 443 ct state new accept
ct state invalid drop
~~~

These are **expression fragments inside a chain**, not a complete production config; they omit family/table/hook/priority/interface/zone, default policy, forward rules, and NAT controls. Never paste them directly onto a gateway to test. Line order affects behavior; a `ct state invalid drop` rule also needs careful evaluation of path/conntrack quirks before deployment. In troubleshooting, prioritize **reading current state and counters**.

### 7.4. Rule Order and Default Action

One device may evaluate ACLs via **first match**, while another uses **priority/last match/implicit deny** or multiple combined policy layers. Do not guess from UI display order. Clarify:

1. Which interface/zone does the packet enter, and in which direction?
2. Are the packet's IP/port at the **evaluated hook** pre- or post-NAT?
3. Which rule evaluates first, and is the action `allow`, `drop`, `reject`, `log`, or a chain jump?
4. Is the `ESTABLISHED/RELATED` rule in the **actual processing path**?
5. What is the default policy when no rule matches? Are there global/security group/NACL layers elsewhere?
6. Are **rule logging/counters** present at the exact decision point?

With multiple filtering layers, an allow at one layer **does not guarantee** packets pass the next layer. For instance, a stateful policy on a VM may permit replies while an upstream stateless subnet ACL still blocks them.

## 8. Asymmetric Routing: A Common Diagnostic Blind Spot

A stateful firewall must see the packets needed to build and use state; if forward and return traverse **two independent devices that do not share state**, replies may be treated as **flows with no history**.

~~~mermaid
flowchart LR
    C["Client 10.20.1.15"] -->|"Forward SYN"| FA["Firewall A<br/>has conntrack state"]
    FA --> S["Server 10.60.2.30"]
    S -->|"Return SYN/ACK"| FB["Firewall B<br/>has no state"]
    FB -. "DROPs due to missing flow" .-> C
~~~

**Typical indicators:**

- Capture at firewall A: shows SYN and forward-allowing state.
- Capture at server: shows SYN; server sends SYN/ACK.
- Capture at firewall B: shows SYN/ACK without valid state; may log `INVALID`/no-session/policy deny depending on device.
- Client receives no SYN/ACK or keeps retransmitting SYN.
- A's conntrack table **has** the entry; B's table **lacks** the entry (or has a different zone/tuple).

This differs from a **full conntrack table**: both tables may still have plenty of free capacity. Resolving it requires checking routes/FIB, ECMP/policy routing, NAT ownership, and state synchronization across the firewall pair, not blindly increasing `nf_conntrack_max`.

**Nuance:** HA firewall pairs may **synchronize sessions**, or distributed stateful systems may have mechanisms for asymmetry; do not assume every active/active pair automatically fails. Check actual sync status, failover events, and platform rules.

## 9. Expired State: When the Firewall Sees Traffic “Without History”

Suppose after a TCP handshake or an initial UDP exchange, both sides stay **idle** long enough:

- The stateful firewall may delete the entry via idle timeout or resource reclamation.
- Client/server may still hold the socket/app session open (especially UDP, keepalives, or long-idle TCP).
- The first packet after silence may be treated as `NEW`, `INVALID`, or fail policy match, depending on protocol/state machine.

Thus, **"connections work initially but fail after 5 minutes idle"** does not automatically mean DNS or TLS failed. Check:

| Observation | Hypotheses to Distinguish |
| --- | --- |
| Entry expired on the firewall before new packet arrived | Consistent with idle state timeout |
| Entry still exists, yet inbound packet drops | Rule/filter/zone/path/tuple mismatch, not just timeout |
| Client sends new UDP packet and everything works again | Outbound may create fresh state; does not prove old entry survived |
| TCP established on client, firewall lacks state | Timeout/HA failover/flush/different route; check where packet drops |
| QUIC reports app idle timeout while UDP state remains | Application/QUIC policy issue, not table lifetime |

**Never fix by setting infinite timeouts.** Holding too much state can exhaust the table and increase memory/CPU load. Conversely, overly short timeouts break legitimate WebSocket, VoIP, QUIC, or long-idle TCP sessions.

## 10. When Are ICMP and Path MTU Discovery Affected?

A stateless rule allowing only TCP/443 forward and back can **block essential ICMP errors**, even while the TCP handshake succeeds. For instance, if a path has a smaller-MTU hop and a router emits ICMPv4 `Fragmentation Needed` or ICMPv6 `Packet Too Big`, blocking those error packets can cause "TCP connects, large TLS transfers stall" due to a **PMTU black hole**.

A stateful `RELATED` rule can help deliver **related** ICMP errors back to the endpoint if the tracker correlates them and policy permits. However:

- Not every ICMP message is RELATED.
- IPv6 Neighbor Discovery and essential ICMPv6 require proper policies—you cannot simply "allow RELATED" for everything.
- ICMP can be rate-limited; missing replies do not mean the destination is down.
- Pre/post-firewall capture locations and ICMP type/code matter more than a single successful ping.

**Lesson:** Diagnosing a TCP/TLS/HTTP flow must include **control/error traffic** when symptoms appear only on large packets or after the handshake.

## 11. Linux Observation Tools: Read First, Never Flush Rules or State

Run these on the **authorized Linux firewall/gateway**, rather than assuming the laptop running commands is the flow's firewall:

~~~bash
# View current ruleset if device uses nftables
sudo nft list ruleset

# If using iptables legacy/nft compatibility, view rules and counters:
sudo iptables -S
sudo iptables -nvL
sudo iptables -t nat -S

# Conntrack details when conntrack-tools is installed
sudo conntrack -C
sudo conntrack -S
sudo conntrack -L -p tcp
sudo conntrack -L -p udp

# Read-only limits/counts and common TCP/UDP timeouts
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_tcp_timeout_established

# Routes, addresses, and interface counters
ip -br address
ip route show
ip -s link show
~~~

Some commands may **not exist** on systems using other firewalls/cloud NAT, lacking kernel modules, or running in restricted containers. `conntrack -L` on very large tables can create **significant read load** and expose IP/port data: filter by protocol/source/destination or prefer existing telemetry; avoid repeatedly dumping the full table on an overloaded gateway.

### 11.1. Identifying Whether Rules Match by State or by Headers

When reading `nft list ruleset` or `iptables -S`:

- Presence of `ct state established,related` or `-m conntrack --ctstate ESTABLISHED,RELATED` → **that specific rule path uses conntrack state**.
- A rule `ip saddr ... tcp dport 443 accept` evaluates only source/dest/port headers in that condition → **that rule itself is a packet match**, though it **does not prove the whole device is stateless**.
- A firewall can combine **both stateless and stateful rules**, even across different chains/hooks, and may bypass tracking for selected traffic.
- NAT/filter ordering and whether conntrack actually attaches to the real path must be confirmed; seeing a line in a ruleset does not prove it matched a specific flow.

**Read counters over time**: a `drop` rule incrementing from 120 to 145 right inside the failing request window is far more meaningful than `145` in isolation. Still, a rule can count packets from other flows; correlate **source/destination/port/flow** with the incident.

### 11.2. Reading Conntrack Records by Tuple

~~~text
# Abbreviated illustrative sample; not output from a live machine:
tcp 6 112 ESTABLISHED \
src=10.20.1.15 dst=10.60.2.30 sport=52346 dport=443 \
src=10.60.2.30 dst=10.20.1.15 sport=443 dport=52346 \
[ASSURED]

udp 17 25 src=10.20.1.15 dst=10.60.2.53 sport=54000 dport=53 \
src=10.60.2.53 dst=10.20.1.15 sport=53 dport=54000 \
[UNREPLIED]
~~~

Explanation:

1. `tcp 6`/`udp 17` are protocol numbers.
2. `112` or `25` are typically **remaining timeout seconds**, not flow age.
3. The first `src/dst/sport/dport` set is the **original tuple**; the second set is the **reply tuple**, which changes if SNAT/DNAT applies.
4. `[ASSURED]` is a conntrack tracking flag—**it does not prove bidirectional application health**.
5. `[UNREPLIED]` means **that device has not yet observed a matching reply** at capture time, which alone cannot prove the server failed to reply or where packets were lost.

Compare with `ss -tanp` on the **endpoint**, noting that `ESTAB` in `ss` is a socket state, not every row in conntrack. Missing an entry can stem from wrong namespace/zone, offload, packets taking another path, or expired state; do not assume the firewall is stateless.

### 11.3. Kernel Logs and Timing

~~~bash
# Kernel logs in an illustrative incident window; adjust to actual UTC/timezone
sudo journalctl -k --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:20:00' --no-pager

# To monitor conntrack creation/destruction events if supported:
sudo conntrack -E -p tcp -o timestamp
~~~

`conntrack -E` streams events until stopped; events can drop under buffer/load pressure. Events and logs may have **different timezones, clocks, or ingestion latency** from captures; record clock sources and offsets. Never use logs from device A to infer device B's behavior without correlating the path.

## 12. Observing on Windows and Non-Netfilter Devices

Windows has a stateful firewall with its own mechanisms and interfaces; the following commands only **read status/rules and test TCP** from the exact Windows client/host:

~~~powershell
# Active firewall profile details and default actions
Get-NetFirewallProfile |
    Select-Object Name, Enabled, DefaultInboundAction, DefaultOutboundAction

# List of effective rules (can be very long)
Get-NetFirewallRule -PolicyStore ActiveStore |
    Select-Object DisplayName, Direction, Action, Enabled, Profile

# Port conditions linked to rules; correlate via InstanceID/rule as needed
Get-NetFirewallRule -PolicyStore ActiveStore -Enabled True |
    Get-NetFirewallPortFilter

# Client-side TCP states; does not represent intermediate firewall conntrack
Get-NetTCPConnection -State SynSent,Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State

# TCP connect test; does not substitute for TLS/HTTP
Test-NetConnection -ComputerName 10.60.2.30 -Port 443 -InformationLevel Detailed
~~~

On Windows, `Get-NetFirewallRule`/`Get-NetFirewallPortFilter` availability depends on OS, permissions, and GPO. One port-allow line does not prove packets clear other layers like domain policies, proxies, VPN filters, or upstream firewalls. Use **logs/counters from the platform actually blocking packets**; never assume `nf_conntrack_count` exists on Windows or cloud firewalls.

In the cloud, **two different layers can sit on the same path**: a stateful per-interface/instance layer and a stateless subnet ACL layer. Names and execution order depend on provider and configuration; do not generalize every "security group" or "network ACL" into one universal standard without checking documentation for the actual platform.

## 13. Two-Sided Packet Capture to Separate Missing ACL from Missing State

When authorized to test, capture on the **firewall's exact interfaces**, synchronizing timestamps with client/server. Example TCP client `10.20.1.15:52346` calling `10.60.2.30:443`:

~~~bash
# Firewall client-side — both directions of relevant TCP
sudo tcpdump -i lan0 -nn -tttt -S -c 150 \
  'tcp and host 10.20.1.15 and host 10.60.2.30 and port 443'

# Firewall server-side (no NAT in this example)
sudo tcpdump -i wan0 -nn -tttt -S -c 150 \
  'tcp and host 10.20.1.15 and host 10.60.2.30 and port 443'

# Read-only route lookup and socket tracking at exact source if authorized
ip route get 10.60.2.30
ss -tan state syn-sent
~~~

`lan0`/`wan0` are **hypothetical** names—substitute real interfaces. If NAT changes IPs/ports, adjust the post-NAT interface filter to the **public tuple** instead of filtering private IPs on the WAN. In Kubernetes, service meshes/overlays/VPNs, or with NIC offload, capture points may show packets differently from the wire; check namespaces/VRFs before declaring "packets dropped."

### 13.1. Observation Matrix at the Firewall Boundary

| SYN at Client | SYN at F Ingress | SYN at F Egress | SYN/ACK at F Return Ingress | SYN/ACK at Client | Diagnostic Direction |
| --- | --- | --- | --- | --- | --- |
| Yes | No | No | No | No | Route/L2/local firewall before F, or wrong capture |
| Yes | Yes | No | No | No | Forward policy, NAT/route, flow state creation, ACL drop |
| Yes | Yes | Yes | No | No | Server / path to server / return path before F; cannot yet blame return ACL at F |
| Yes | Yes | Yes | Yes | No | **Return path through F:** missing stateless reply ACL, unmatched/expired state, another rule |
| Yes | Yes | Yes | Yes | Yes | SYN/ACK arrived; check final ACK, TCP/TLS/HTTP, and app |

**Do not confuse "packet not seen" with "packet does not exist."** Verify timestamps and filters, exact ingress/egress, and proxy/NAT translations. Replies may take an entirely different path due to ECMP/asymmetric routing.

### 13.2. Signals of TCP RST, ICMP Reject, and Silent Drop

- **DROP**: firewall may generate no reply; client usually sees retransmissions then timeout.
- **REJECT**: depending on policy/firewall, may return TCP RST or ICMP error causing fast failure.
- **Server has no listener**: server can return RST, causing `connection refused` on client.
- **Intermediate device**: can also generate RST/ICMP with source addresses mimicking the server.

If RST appears on the client, find **which boundary first emits RST** and correlate rules/logs; never infer solely from source IP that the server process sent RST. Never assume **timeout = firewall DROP** because routing, packet loss, and listeners can also lose replies.

## 14. Six Diagnostic Scenarios

### Scenario A — Stateless ACL Missing Return Direction

**Symptom:** Client `10.20.1.15` calling `10.60.2.30:443` repeatedly times out. TCP SYN reaches server; server has a listener and sends SYN/ACK.

**Evidence:** Capture on the server side of F shows SYN/ACK entering F; client side of F sees no SYN/ACK. Subnet ACL rule list permits only client→server TCP destination 443; return packets from server source port 443 → client ephemeral port hit default deny, and the deny rule counter increments accordingly.

**Conclusion:** Strong evidence that a **stateless return ACL does not permit replies** at F. **Next action:** design a **properly scoped** return rule via change control rather than opening all inbound from the Internet; re-measure SYN/SYN-ACK/ACK and HTTPS.

### Scenario B — Stateful Firewall Has Reply Rule, Asymmetric Route

**Symptom:** Firewall A has a session entry, server sees SYN, yet client receives no SYN/ACK.

**Evidence:** SYN crosses A; return routing sends SYN/ACK through B. Firewall B lacks a corresponding session, logs no-session/invalid, and drops. Both A and B have ample free capacity.

**Conclusion:** Missing state on the **return path** is the probable cause, not a missing `ESTABLISHED` rule on A. **Action:** verify FIB/ECMP/NAT ownership, configure supported failover/state-sync, and run bidirectional captures post-fix.

### Scenario C — Stateful UDP Reply Lost After Idle Period

**Symptom:** Outbound DNS/voice/QUIC initially works; after a silent interval, packets from server to client stop returning.

**Evidence:** Before idle, original/reply UDP tuples had state; post-idle, the entry is gone. Server sends UDP to the old external tuple; F ingress sees it but F egress does not; client socket remains open.

**Tentative conclusion:** Fits **expired UDP flow state/NAT mapping** or filtering policy. **Test:** in lab, keep the client completely silent and have the server send a reply from the **exact source IP/port** after idle intervals while reading conntrack/logs; do not test by having the client send a new datagram post-timeout.

### Scenario D — Stateful Table Full: Old Flows Run While New Flows Fail

**Symptom:** New TCP connections time out en masse while already-open connections keep working.

**Evidence:** `nf_conntrack_count` nears `nf_conntrack_max`, `insert_failed`/`drop` increment during the failure window, kernel reports table full, capture sees SYN enter F without exiting; old entries keep matching.

**Conclusion:** Consistent with **exhausted capacity for new flow state**. **Not yet proven:** that every packet is dropped or that simply raising table size suffices. Classify connection churn, NAT ports, memory/CPU, and other limits before choosing a fix.

### Scenario E — Stateful Permits Replies, Essential ICMPv6 Blocked

**Symptom:** IPv6 TCP handshakes succeed sometimes; large HTTPS payloads hang while small packets work.

**Evidence:** Router emits ICMPv6 Packet Too Big when packet size exceeds path MTU, firewall blocks it; no proper PMTU adjustment reaches the client.

**Tentative conclusion:** Suspect a **PMTU black hole** from ICMPv6/error policy rather than blaming certs or server from HTTP timeout alone. **Test:** capture ICMPv6 before/after policy, inspect type/code and RELATED/allow ICMPv6 rules; remediate per procedure.

### Scenario F — TCP/443 Allowed, TLS Certificate Error

**Symptom:** `Test-NetConnection -Port 443` PASSes; HTTPS `curl` without `-k` reports `certificate verify failed`.

**Evidence:** Three-way TCP handshake completes, firewall shows no related drops, client received certificate chain, yet SAN hostname/issuer/trust fails validation.

**Conclusion:** **No evidence of a firewall blocking the TCP handshake** for this flow; investigate TLS SNI/SAN/CA/clock/client trust store. Do not add baseless firewall rules or use `curl -k` as acceptance proof.

## 15. Paper Lab: Reading Exact Direction and Mechanism

**Scenario:** Device F sits between `10.20.1.0/24` and `10.60.2.0/24`. Client `10.20.1.15:52346` calls server `10.60.2.30:443`. Server accepts TCP/443 only from authorized client networks. Rules below are **simulated**—do not create or edit real firewalls.

Three hypothetical configurations:

~~~text
CASE S1 — Stateless:
  Rule 10 ALLOW client-subnet → server-ip, TCP dport 443, forward
  Default DENY

CASE S2 — Stateless:
  Rule 10 ALLOW client-subnet → server-ip, TCP dport 443, forward
  Rule 20 ALLOW server-ip → client-subnet, TCP sport 443,
                TCP dport 49152–65535, reverse
  Default DENY

CASE F1 — Stateful:
  ALLOW NEW TCP from client-subnet to server-ip:443
  ALLOW valid ESTABLISHED/RELATED packets
  DENY other NEW and unmatched packets
~~~

Assume client source port `52346` lies within the reverse rule range, **there is no NAT**, and stateful F1 observes both directions.

### Practice Questions

**Q1.** In S1, what happens to the forward SYN and returning SYN/ACK?

*Answer:* Forward SYN matches Rule 10. Return SYN/ACK has no matching rule, hitting default deny; the client may sit in `SYN-SENT`/retransmit and time out.

**Q2.** In S2, is SYN/ACK from server `10.60.2.30:443` to client `10.20.1.15:52346` permitted? Does this prove the reply genuinely belongs to a client flow?

*Answer:* It matches reverse Rule 20 and passes based on packet headers. **No**: S2 holds no state, so it cannot verify a corresponding valid outbound connection exists.

**Q3.** In F1, how does SYN/ACK match if the original SYN was allowed to initiate by the firewall?

*Answer:* If F1 created/retained matching state and the reply traverses F1, SYN/ACK can pass under stateful policy. No broad S2-style rule opening all inbound ephemeral ports is needed.

**Q4.** F1 has `ALLOW ESTABLISHED/RELATED`, yet SYN/ACK returns via a **different firewall B lacking state**. What may happen?

*Answer:* B may drop the packet because it finds no valid session; inspect asymmetry/state sync rather than assuming F1 dropped it.

**Q5.** A UDP client→DNS flow succeeds, and after 90 seconds of silence a packet from the DNS server fails to reach the client. Can we confirm the NAT mapping was deleted?

*Answer:* Not yet. Check UDP state/mapping, inbound rules, peer IP/port, timestamps, pre/post-F captures, and client socket. It may be expired state, or another filter/route.

**Q6.** `ss -tan` on the client shows `ESTAB`, while firewall logs show `ct state invalid` for a return packet. Do these two facts contradict?

*Answer:* No. `ss` shows endpoint socket state; `ct state` is the firewall's packet/flow classification. A firewall can lose state due to timeout, path shift, failover, or anomalous packets.

**Q7.** Seeing `ct state established,related accept` in `nft list ruleset`—is that enough to claim every reply for every service is accepted?

*Answer:* Not yet. Check chain/hook/interface/zone/order, other rules, and whether state was created on the right path; upstream firewalls may also exist.

**Q8.** S1 lacks a reverse ACL, yet the server sends RST due to no listener. The client receives RST instead of timing out. Does that fit S1's default deny logic?

*Answer:* If RST truly traversed the same default-deny reverse filter without exceptions, **no**: RST would also be denied. If the client received RST, look for another rule/path, an intermediate device generating RST, incomplete captures, or wrong case assumptions.

**Q9.** Why does a successful ping not prove TCP/443 is permitted by the firewall?

*Answer:* ICMP Echo uses a different protocol/type than TCP/443; rules and state tracking can differ. Test exact TCP and capture both forward and return paths.

**Q10.** TLS handshake finishes, yet HTTP returns 504. Should you immediately change the firewall to allow inbound port 443?

*Answer:* No. TCP/TLS on the tested hop already succeeded. Check proxy/upstream, backend latency, retransmissions, and logs; open firewall branches only when evidence shows traffic between hops is blocked.

## 16. Evidence-Based Troubleshooting Workflow

~~~mermaid
flowchart TD
    A["Client times out or application reports error"] --> B["Record src/dst IP:port, protocol, timestamp, network path"]
    B --> C["Test DNS, routes, and TCP/UDP from real source"]
    C --> D["Locate all firewalls/NATs/proxies along path"]
    D --> E["Determine stateless ACL vs. stateful flow per layer"]
    E --> F["Capture ingress and egress, both directions"]
    F --> G{"Packet reaches F but does not leave F?"}
    G -->|"No"| H["Inspect next hop, server, and return path"]
    G -->|"Yes"| I["Check rule/action/counter and flow state at F"]
    I --> J{"Deny rule or missing state?"}
    J -->|"Missing reverse ACL"| K["Isolate return-direction stateless rule"]
    J -->|"Missing state"| L["Check asymmetry, timeout, NAT, capacity"]
    J -->|"Other / unclear rule"| M["Read policy order, zones, packet tuple"]
    H --> N["Layer TCP → TLS → HTTP when network path works"]
    K --> O["Minimal fix, approval, test, and monitoring"]
    L --> O
    M --> O
    N --> O
~~~

### Eight Operational Steps

1. **Identify the real flow.** Record host/pod/namespace, DNS hostname and selected IP, src/dst port, TCP/UDP/ICMP, IPv4/IPv6, request ID, and timezone-aware timestamps.
2. **Identify every filtering point.** Client local firewall, subnet ACL, gateway, cloud security policy, NAT, load balancer, host firewall; never skip the proxy→backend hop.
3. **Read policies by direction and placement.** Ingress/egress, interface, zone/VRF, IP/port **at the evaluated hook**, pre/post-NAT, rule order/default deny.
4. **Determine evaluation type.** Header-only per packet or state/session lookup; are the two mixed or are there untracked exceptions?
5. **Capture both directions.** SYN → SYN/ACK → ACK or UDP request/reply; capture pre/post-firewall with synchronized clocks.
6. **Correlate counters/logs/state.** Rule matches/drops, conntrack original/reply tuples, timeouts, `INVALID`, NAT mappings, count/max if exhaustion is suspected.
7. **Keep competing hypotheses alive.** Server listener, asymmetric routing, TCP retransmissions, NAT ports, TLS verification, backend HTTP timeout.
8. **Change only with evidence.** Choose the minimal restrictive rule, verify recovery for the exact flow from the real source, re-measure counters and TLS/HTTP, monitor impact, and have a rollback.

## 17. Testing After Policy Remediation

A firewall change is not considered successfully verified merely because `ping` works or a TCP port "opens." Simultaneously verify:

| Test | What It Ensures |
| --- | --- |
| **Permitted flow**: client A → server TCP/443, full 3-way handshake | Forward and return paths follow design |
| **HTTPS transaction without skipping verify** | TCP + TLS hostname/chain + HTTP health check on tested hop |
| **Unpermitted flow**: server initiates new connection back to client | Least-privilege holds; no unintended broad inbound access |
| **Related UDP/ICMP** | Essential DNS/QUIC/ICMP errors are not unexpectedly blocked |
| **Real load and idle** | State does not expire prematurely; tracking/port tables do not saturate as flows scale |
| **Multiple paths**: site, NAT, LB, failover/ECMP | Replies still process properly or have proper state synchronization |
| **Logs/counters observation** | Valid packets no longer hit deny; intended rule counters increment on test |
| **Change/rollback record** | Before/after evidence, approver, risks, and recovery criteria if errors occur |

**Negative testing** only on authorized environments and paths: confirm unauthorized traffic **remains blocked**. A fix that makes HTTPS work while accidentally allowing inbound traffic from all sources fails safe operational standards.

## 18. Mistakes to Avoid

| Wrong Inference | Why Wrong | How to Verify |
| --- | --- | --- |
| “Allow outbound 443 and replies return automatically” | Holds only with stateful matching or valid reverse ACL at every layer | Identify policy type and capture return SYN/ACK |
| “Stateful automatically allows all inbound” | Allows only valid replies/flows; NEW still requires policy | Test server-initiated NEW and read state rules |
| “Having `ct state established accept` means all traffic works” | Rule may sit in wrong chain, state may not exist, or another firewall blocks | Hook/priority/interface, conntrack, logs, topology |
| “`ss ESTAB` equals `ct ESTABLISHED` on firewall” | TCP sockets and conntrack differ in source and timing | Read both places, compare 4-tuples and packets |
| “UDP is connectionless so stateful firewalls can't track it” | UDP can have **timeout-based flow state** | Check conntrack original/reply/UNREPLIED and timers |
| “Conntrack count near max means all flows fail” | Near-full table doesn't locate drops; old states can still run | Counter deltas, table-full logs, and pcaps |
| “Packet absent on WAN = drop” | May be SNATed, routed elsewhere, or wrong interface/namespace capture | Correlate NAT mapping and capture point |
| “Asymmetry only hurts stateless firewalls” | Missing return state on stateful firewalls is a common major failure | Compare A/B state, routes/FIB, failover sync |
| “Stateful firewalls understand HTTPS and certs” | L3/L4 conntrack does not verify TLS/HTTP | Use `curl`/`openssl` and application logs |
| “Good ping means good TCP” | Different protocols/rules | Test TCP/443 and handshake |
| “Dropping all ICMP is safe” | Can break PMTU, IPv6 ND/error traffic | Check ICMP type/code and policy requirements |
| “Add allow all for a quick check” | Alters attack surface, masks root-cause rule | Capture counters/packets first; approved changes only |
| “Flushing conntrack doesn't affect services” | Can sever active session state and destroy evidence | Never flush without a plan and rollback |

## 19. Firewall Incident Record Template

~~~text
Incident ID; ISO 8601 UTC timestamp and timezone:
Application, source host/pod/namespace, request ID:
DNS-selected dest hostname/IP, source IP:port, dest IP:port:
Protocol IPv4/IPv6, TCP/UDP/ICMP, SNI, and service port:
Path diagram: client → F1 → NAT/LB → F2 → server:
Firewall/filter at each point: stateless/stateful/mixed:
Ingress/egress interface, zone/VRF, direction, hook/policy order:
Rule match/decision/default action, pre/post rule counters:
Flow state/original/reply tuple/timeout/ct zone (if any):
Private/public NAT mapping, session state, and source port:
Ingress/egress packets: SYN, SYN/ACK, ACK, or UDP request/reply:
ICMP type/code and RELATED/PMTU if affected:
RST/REJECT/DROP/INVALID/no-session logs and timestamps:
NTP/clock offset across app, firewall, LB, and captures:
Last hop seeing packet, first hop missing packet:
Hypotheses: missing reverse ACL / missing state / timeout / asymmetry:
Other hypotheses: NAT port / routing / server / TLS / HTTP:
Approved change, least-privilege scope, rollback:
Positive and negative tests; post-change end-to-end verification:
Conclusion, confidence level, verifier, and monitoring:
~~~

## 20. Short Self-Assessment Questions

1. **Core difference?** Stateless checks **headers/rules of each packet**; stateful also checks **flow/session state** and policy.
2. **Can stateless block SYN/ACK even if it lets SYN pass?** Yes, if a reverse rule is missing or a rule at another boundary blocks it.
3. **Does stateful automatically let the server open a new TCP connection to the client?** No; a rule for NEW flows or equivalent policy is required.
4. **Does conntrack `ESTABLISHED` prove HTTP works?** No. You must measure actual TLS and HTTP.
5. **Why is asymmetric routing dangerous for stateful firewalls?** Replies may hit a firewall **that has no record of the flow**.
6. **Can UDP have state?** Yes, stateful firewalls can track UDP tuples with idle timeouts even though UDP has no handshake.
7. **If count/max is low, is NAT guaranteed error-free?** No. Public SNAT ports could be exhausted or policies/routes misconfigured.
8. **What must be checked when SYN isn't seen post-NAT?** Pre/post-NAT mapping, exact IP/port and capture interface, policy/conntrack counters/logs.
9. **Why not allow all inbound TCP source port 443 instead of stateful?** Source port does not prove a packet belongs to a valid session; broad rules increase risk.
10. **Why not blame the firewall when HTTPS returns 504?** 504 can come from proxy/upstream/backend; separate TCP, TLS, data transfer, and logs first.

## 21. Key Takeaways

**Stateless filters** decide on **each packet independently**, so rules must be evaluated for **both forward and return directions**. **Stateful firewalls** also rely on **flow/session state**, allowing automatic recognition of replies to permitted connections, yet can still fail when **state expires, tables saturate, replies cross a different firewall, NAT changes tuples, or another policy blocks**. Do not confuse `ct state ESTABLISHED` with TCP socket `ESTABLISHED`, and never treat a passing TCP flow as proof of TLS/HTTP health.

Evidence-based remediation workflow: **identify sources/destinations and paths → determine stateless/stateful layers at each point → read rules with direction/interface and order → capture pre/post-firewall in both directions → correlate state, NAT, counters, and logs with exact timestamps → rule out routing/server/TLS/HTTP → apply approved minimal change → verify allowed flows work and unauthorized flows remain blocked**.
