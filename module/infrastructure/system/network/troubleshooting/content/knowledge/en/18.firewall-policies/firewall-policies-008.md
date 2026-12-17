# Correlating Block Logs with Pre- and Post-Packet Captures

## Lesson Objectives

In the **Firewall and Policies** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson builds an essential skill: **correlating ALLOW/DROP/REJECT decisions in logs with the actual packet path before and after a control device**. When an application cannot connect, a "firewall blocked" log line can be useful evidence, yet it might also be an event from another flow, another timestamp, or an unrelated policy layer. Likewise, **seeing no block logs does not mean no packets were blocked**.

After this lesson, you can:

- Map measurement points **before the firewall, after the firewall, on the server side, and along the return path**, specifying interfaces, zones, sources, and pre/post-NAT addresses/ports.
- Match block logs by **5-tuple**, direction, timestamp, policy/rule ID, action, session/connection ID, and packet capture traces.
- Distinguish **silent DROP**, **REJECT via TCP RST/ICMP**, **ALLOW followed by downstream failure**, and **HTTP/WAF 403**, avoiding conflating layers.
- Use `tcpdump`, Wireshark, `tshark`, `ss`, `ip route`, `nft`, `iptables`, and `conntrack` strictly for **observation without altering policies**.
- Recognize limitations of firewall logs, counters, packet captures, conntrack state, hardware offload, eBPF, cloud flow logs, and sampled logs.
- Isolate packet loss locations using **two or more synchronized capture points**, formulate hypotheses, and run minimal controlled tests.
- Write evidence-backed reports separating verified findings from remaining unknowns.

> **Principle:** A `DROP` log shows **a decision or event at one observation point**. A PCAP shows **a packet present at one observation point**. To state accurately "this firewall dropped that request," you must prove **the log, packet, interface, tuple, and timestamp belong to the same flow**, while ruling out misplaced captures or address translations.

## 1. Why Must Logs Be Correlated with Packet Captures?

Sample scenario: client `10.10.1.15` calls `https://api.example.com/health`, DNS returns `203.0.113.80`, and `curl` reports a TCP connection timeout. Security finds hundreds of DENY TCP/443 records in the same timeframe. Is the root cause confirmed?

**Not yet.** Those DENY records could belong to another source, another destination, different pre/post-NAT IPs, different source ports, other flows, or a firewall not even on the real path. Conversely, an ALLOW log may confirm a packet passed one rule only to be blocked at the next interface or on the return path.

To conclude, you need at least:

1. Identify the **real flow** of the failing request from the exact process/network namespace.
2. Identify the actual addresses/ports and timestamps on **each edge**.
3. Know which **interface/zone/hook** the firewall uses to process traffic.
4. Capture packets **before and after** the suspected boundary.
5. Match decision logs and counters/sessions to that exact flow.
6. Trace the **reply**, not just the request direction.
7. Confirm how far TCP, TLS, HTTP/gRPC, or business logic progressed.

### 1.1. Distinguishing Four Types of Evidence

| Type | What Does It Prove? | What Does It Not Prove Alone? |
|---|---|---|
| **Interface packet capture** | Packets matching filter appeared at that capture point and time | Packets passed all policies or were processed by the app |
| **Firewall action log** | System recorded an action/policy decision in its context | Client received a reply, or the log belongs to the exact failing request |
| **Counters/rule hits** | Rule/hook counted matching packets over a period or since start | Which specific packet incremented it amid concurrent flows |
| **Client/proxy/backend log** | Application/protocol outcome or error at that endpoint | Which exact router/firewall packets traversed |

A strong conclusion typically combines **at least two independent sources**: e.g., ingress PCAP shows SYN, egress PCAP lacks SYN, and firewall logs record DENY with matching tuple, rule, and timestamp.

### 1.2. “Network Error” Labels That Must Be Reclassified

```text
A. DNS lookup failed         -> no valid destination IP yet in the test
B. TCP SYN timeout           -> TCP connect did not complete
C. TCP RST after SYN         -> a device/peer actively reset
D. TLS handshake failed      -> TCP connected, TLS did not finish
E. HTTP 403                  -> HTTP response arrived; check WAF/app/gateway
F. HTTP 502/504              -> gateway response arrived; check upstream
G. gRPC UNAVAILABLE          -> check gRPC transport/status, do not assume HTTP 503
```

If the client **received HTTP 403**, connectivity to the HTTP endpoint worked enough to read a response; you cannot simultaneously claim "this firewall completely dropped TCP SYN" for that exact connection without separate data on other attempts.

## 2. Draw Both Sides of the Firewall and the Return Path

Never draw a simplistic "Client → Firewall → Server" arrow without knowing NAT, interfaces, and proxies. A troubleshooting diagram has **explicitly named capture points**.

### 2.1. Basic Model Without NAT

```text
  Client A                Firewall                 Server B
  10.10.1.15                                       203.0.113.80
      |                     |                           |
      | SYN ---------------->|                           |
      |       P1: ingress    |                           |
      |                      |---- SYN ----------------->|
      |                      |    P2: egress     P3: receive
      |                      |                           |
      |                      |<--- SYN,ACK -------------|
      |                      |    P4: reply ingress      |
      |<----- SYN,ACK -------|                           |
      | P5: reply receive    | P5-before: reply egress   |
```

Standard labels for measurement points:

- **P0:** client egress.
- **P1:** firewall ingress on the client side.
- **P2:** firewall egress on the server side.
- **P3:** server ingress.
- **P4:** firewall ingress on the **return direction**.
- **P5:** client ingress after firewall return forwarding.

Below, P1/P2 and P4/P5 are logical labels; on a real firewall **ingress/egress may be different physical interfaces**, and whether captures occur before or after filtering hooks varies by platform.

### 2.2. What Must Be Proven at Each Pair of Points?

| Comparison | If Seen Before, Missing After | Possibilities to Distinguish |
|---|---|---|
| P0 → P1 | Leaves client, missing at firewall | Route/next hop, L2, wrong interface, tunnel/NAT, capture filter |
| P1 → P2 | Enters firewall, missing at egress | Policy drop, NAT/forwarding, routing fault, local delivery, offload, wrong capture |
| P2 → P3 | Leaves firewall, missing at server | Downstream network hop, LB, NAT, backend host firewall, measurement point |
| P3 → P4 | Server sends reply, firewall misses it | Asymmetric return route, different firewall, return path, filter |
| P4 → P5 | Firewall gets reply, client misses it | State/NAT mapping, reverse translation, reply policy, route/neighbor |

**Missing packets downstream do not automatically equal DROP.** A wrong interface or BPF filter, NAT-altered destination, or alternate path can produce the same gap. Use logs/counters/routes to raise confidence.

### 2.3. Illustrative Diagram With NAT

Suppose the firewall performs SNAT:

```text
INSIDE                        FIREWALL / SNAT                  OUTSIDE
P1 ingress                    mapping flow #demo-17          P2 egress
10.10.1.15:51500                                        198.51.100.25:62011
    -> 203.0.113.80:443                 ->                  -> 203.0.113.80:443

RETURN DIRECTION:
203.0.113.80:443 -> 198.51.100.25:62011
                   (pre-reverse-NAT reply)
           -> 203.0.113.80:443 -> 10.10.1.15:51500
                   (post-reverse-NAT reply)
```

Two captures of **the same flow** can show different source addresses/ports. Do not compare literal tuples mechanically. Use NAT mappings/session IDs, TCP sequence/ACK numbers, timestamps, and per-side addresses/ports.

**Note:** With `tcpdump` on Linux, packets are seen at hooks/interfaces depending on the packet path; there is no universal guarantee that "inside interface capture is always pre-NAT" and "outside is always post-NAT." Confirm capture placement and actual datapath (netfilter, tc, eBPF, NIC offload).

## 3. Identify the Flow Before Searching Logs

### 3.1. Flow Identity

For TCP/UDP, use the **5-tuple**:

```text
Protocol : TCP
Source   : 10.10.1.15:51500
Dest     : 203.0.113.80:443
Time     : 2026-12-08 09:10:07.351 +07:00  (illustrative)
Direction: client -> public VIP
```

For ICMP, record type/code and relevant identifiers; **do not blindly apply source/destination ports** like TCP. With NAT, add pre/post-NAT tuples, firewall zones, and translated ports. With a TCP-terminating proxy, there are **two distinct TCP flows**, not one NATed flow.

### 3.2. Why TCP/443 Alone Is Not Enough

Thousands of clients may access `203.0.113.80:443` concurrently. A firewall event:

```text
action=DENY proto=tcp src=10.10.2.20:53011 dst=203.0.113.80:443
```

**Is unrelated** to flow `10.10.1.15:51500`, despite sharing the destination port. Similarly, when a client retries, its source port normally changes; distinguish **attempt #1 from attempt #2**.

A socket may also be reused; a new HTTP request does not always produce a new SYN. With HTTP/2, many streams share one TCP connection. Never assume "one request = one TCP connection" when apps use connection pooling.

### 3.3. Synchronizing Timestamps and Timezones

Record:

- Timestamps from client, firewall, LB/proxy, and backend with **timezone/UTC offset**.
- Clock sync status (NTP or equivalent).
- Precision: microseconds/milliseconds, log exporter delay, batching/sampling.
- Event time versus **ingest time** in the log platform.

A record showing `09:10:07 UTC` can be mistaken for `09:10:07 ICT` if unadjusted; a seven-hour offset sends investigators to the wrong rules. In centralized logging systems, use **event timestamp**, not assuming upload/ingest time equals actual drop time.

### 3.4. Required Fields When Matching

| Group | Collect |
|---|---|
| Connection ID | Protocol, source/destination IP and port, IPv4/IPv6 family |
| Translation | Pre-NAT tuple, post-NAT tuple, NAT rule/session ID |
| Context | Interface, ingress/egress zone, VRF, tenant/network namespace |
| Policy | Rule/policy ID, action, match conditions, counters |
| State | Conntrack/session state, session owner, timeouts |
| Timing | Sufficiently precise timestamp, timezone, capture window |
| Application | Request ID, HTTP/gRPC method, outcome/attempt if available |

## 4. Understanding ALLOW, DROP, DENY, and REJECT

Firewall vendors use varying action names. There is no absolute mapping like "DENY is always TCP RST" or "BLOCK is always silent drop"; read policy and log definitions for the active platform.

### 4.1. DROP — Blocking Without Replying at the Processing Point

When a firewall decides **DROP** and emits no reject packet, TCP clients usually exhibit:

```text
Client                            Firewall
  | ---- SYN ---------------------> | X (DROP)
  | ---- SYN retransmission ------> | X
  | ---- SYN retransmission ------> | X
  | .... connect timeout .......... |
```

Still, **SYN retransmissions alone do not confirm a firewall drop**: server down, wrong route, dropped return SYN-ACK, ARP/NDP, another LB, or wrong capture can produce identical symptoms.

### 4.2. REJECT — Blocking with Optional Error Notification

Under a REJECT policy, the device may send:

- **TCP RST** for TCP if supported/configured.
- **ICMP Destination Unreachable** with matching type/code.
- Platform-specific reject messages.

```text
Client                             Firewall
  | ---- TCP SYN --------------------> |
  | <------------------------ RST ---- |   (one implementation)
  |  connect refused / reset          |
```

A TCP RST seen at the client **does not prove** the firewall created it: a non-listening service, proxy, or backend OS can also emit RST. Inspect captures before/after the firewall, reject logs matching the flow, and endpoint packets.

### 4.3. ALLOW — Permitted at One Point, Path Not Finished

Log:

```text
action=ALLOW src=10.10.1.15:51500 dst=203.0.113.80:443
```

speaks only for the logging mechanism's event/scope. The packet may still:

- Lack a route out of the expected interface.
- Be blocked by **another rule or hook** on the same host, or the next firewall.
- Drop on the return path due to missing conntrack/session state.
- Be forwarded, yet the backend isn't listening, TLS fails, or the app returns HTTP 500.
- Pass NAT/proxy and change addresses or destination.

Thus, "ALLOW" and "HTTPS succeeded" are two separate conclusions. Cross-verify with **egress PCAP, reply capture, and application logs**.

### 4.4. HTTP 403 Differs from Network-Layer Firewall DROP

A WAF/API gateway can **actively return HTTP 403**:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"request blocked by policy","rule":"waf-demo-17"}
```

This is a **valid HTTP response**; TCP and TLS to the HTTP-403 emitter worked well enough for the client to read it. Inspect WAF rule ID, HTTP Host/path, header/body classification, client identity, and gateway logs. You cannot use HTTP 403 alone to prove an L3/L4 firewall dropped TCP SYN on **the same connection**.

## 5. A Packet May Traverse Multiple Processing Points Before Exiting an Interface

### 5.1. Conceptual Forwarding Diagram

```text
NIC ingress
    |
    v
XDP / hardware / tc ingress (if present)
    |
    v
L3 routing and relevant netfilter hooks
    |
    +--> local INPUT path to socket on firewall
    |
    +--> FORWARD path through router/firewall
    |       |
    |       v
    |     NAT/filter/state/checks
    |       |
    +----> route / output interface
               |
               v
         tc egress / NIC offload (if present)
               |
               v
          NIC egress
```

This is a directional model, **not the exact hook ordering for every kernel/platform**. Linux netfilter has `prerouting`, `input`, `forward`, `output`, and `postrouting` hooks with distinct priorities. NAT, policy routing, connection tracking, bridges/overlays, and eBPF can route packets through different paths.

### 5.2. Why Does Capture See Ingress Yet Miss Egress?

There are at least six hypotheses:

1. **Policy drop** at a hook/stage after ingress.
2. **Missing route**, ARP/NDP, or neighbor resolution failure.
3. Packet is **local delivery** to the firewall itself rather than forwarded.
4. **NAT/DNAT** changed address/port so the egress filter no longer matches.
5. **Different interface/VRF/tunnel/path** from the captured one.
6. **Hardware/eBPF offload** or capture loss hid packets at the observation point.

Only **drop log matching tuple + counter/rule + ingress PCAP** combined with absent egress/destination packets provides strong grounds for a firewall drop. Without logs, add measurement points or inspect routes/hooks.

### 5.3. Why “Post-Firewall” Capture Still Does Not Guarantee Server Delivery

A packet appearing in egress PCAP shows the Linux stack/device pushed it to that capture point, yet ahead remain:

- Driver/NIC, switches, downstream routers, tunnels.
- L4 LBs or other firewalls.
- MTU/PMTUD, packet loss, L2 faults.
- Routing to backend and backend-local policies.

You need **server ingress capture** or next-device logs to state the packet reached the server. If server capture sees SYN while the server emits no SYN-ACK, inspect listeners, host firewalls, `rp_filter`, overload, and TCP stack.

## 6. Preparing Measurements Without Altering Policy

Before capturing packets, follow this sequence:

1. Verify **access authorization** and allowed capture scope.
2. Pick a **specific flow** and short window, with a request ID or timestamp.
3. Record all IPs/ports and **pre/post-NAT addresses** if known.
4. Select at least two interfaces/points **straddling the suspected boundary**.
5. Synchronize clocks and note interface/zone metadata.
6. Start captures **before** sending the test request.
7. Use a **read-only test**, few attempts, negligible load.
8. Save decision logs, rule IDs, and client/server outcomes.
9. Stop captures, analyze offline, and redact sensitive data.

**Never** flush conntrack, alter iptables/nftables, disable firewalls, add allow-all rules, restart proxies, or modify routes just to "see if it works" while gathering evidence. Those actions can trigger new outages and destroy forensic proof.

### 6.1. Addresses Used in This Lesson

Illustrative IPs used throughout:

```text
Client            10.10.1.15:51500
Firewall SNAT     198.51.100.25:62011
VIP / Server      203.0.113.80:443
DNS resolver      10.20.0.53
Backend private   10.30.0.20:8443
```

`192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are documentation example ranges. Never send commands directly toward systems outside authorized testing scope.

## 7. Pre- and Post-Firewall Packet Captures with tcpdump

### 7.1. Verify Interfaces and Routes

On a Linux firewall or host with read access:

```bash
# View interfaces, IPs, and link status.
ip -br address

# View routes and policy routing; read-only.
ip -4 route show table all
ip -4 rule show

# Look up route to VIP/destination in current namespace.
ip -4 route get 203.0.113.80

# Check IPv6 separately if app actually uses AAAA.
ip -6 route show
```

If the firewall uses multiple VRFs, network namespaces, or VPNs, a shell's default route lookup **may not reflect the flow**. Know the source interface, mark, zone, and namespace; request effective route/session lookups from the device's admin team if needed.

### 7.2. Capture Simultaneously on Inside and Outside Interfaces

Assume:

- `lan0` sees client traffic pre-SNAT.
- `wan0` sees public traffic post-SNAT.
- Application port is TCP 443.

Example:

```bash
# Client/inside capture, including SYN/TLS/ACK and related ICMPv4.
sudo tcpdump -ni lan0 -s 0 -w fw-inside.pcap \
  '((host 10.10.1.15 or host 203.0.113.80) and tcp port 443) or icmp'

# Outside capture; include public SNAT IP.
sudo tcpdump -ni wan0 -s 0 -w fw-outside.pcap \
  '((host 198.51.100.25 or host 203.0.113.80) and tcp port 443) or icmp'
```

**Run both commands in separate terminals/sessions to capture the same time window**—do not run sequentially and assume the same request appears on both sides.

**Important limits:**

- Capturing `tcp port 443` can miss **post-DNAT** ports if the target translates to `8443`. Adjust filters to the real tuple at each interface.
- ICMP errors may come from **intermediate routers**, whose source IP differs from the server; `or icmp` avoids missing them.
- For IPv6, add `icmp6` and filter matching IPv6 addresses/flows.
- Captures on bridges, overlays, containers, or offload NICs may show unexpected tuples or checksums.
- In high-volume production, bound duration/size and avoid capturing all traffic. Use `-c` to stop after a packet count or `-C`/`-W` per ops policy; check your `tcpdump` version's flags.

### 7.3. Capture on Client and Server to Narrow Hops

```bash
# Client: observe exact TCP connection to VIP.
sudo tcpdump -ni eth0 -s 0 -w client.pcap \
  'host 203.0.113.80 and tcp port 443'

# Server: if seeing public SNAT source.
sudo tcpdump -ni eth1 -s 0 -w server.pcap \
  'host 198.51.100.25 and tcp port 443'
```

If the VIP is an L4 LB and the backend is `10.30.0.20:8443`, backend captures must filter the **actual hop** `backend:8443` and the source IP the backend truly sees, rather than hardcoding `VIP:443`. With a TCP proxy or TLS termination, it is a **new connection** and must be correlated via request logs/upstream connection IDs rather than TCP sequence numbers.

### 7.4. Reading PCAPs After Capture

```bash
# List timestamps, IPs, and TCP flags.
tcpdump -nn -tttt -r fw-inside.pcap 'tcp port 443'

# SYN/FIN/RST only.
tcpdump -nn -tttt -r fw-inside.pcap \
  'tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0'

# Inspect ICMP in outside capture.
tcpdump -nn -tttt -r fw-outside.pcap 'icmp'
```

Inspect `S`, `S.`, `R`, `F`, ACK, and retransmissions carefully. In Wireshark, match the right conversation/`tcp.stream` inside each file; stream IDs across two PCAPs **are not guaranteed to match**. NAT also changes source IPs/ports, so correlate using mappings/counters/timestamps.

## 8. Wireshark and tshark: Finding Dropped Packets, Resets, and ICMP

### 8.1. Suggested Wireshark Filters

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.flags.fin == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
icmp
icmpv6
tcp.stream == 4
ip.addr == 203.0.113.80 && tcp.port == 443
```

These are **display filters** in Wireshark, not tcpdump BPF capture filter syntax. A `tcp.analysis.retransmission` label is inferred by the dissector from captured data; packet loss in the PCAP itself or offloading can cause inaccurate labels.

### 8.2. Extracting Fields with tshark

```bash
# Extract SYN/FIN/RST packets from a PCAP with timestamp and 5-tuple.
tshark -r fw-inside.pcap \
  -Y 'tcp.flags.syn == 1 || tcp.flags.fin == 1 || tcp.flags.reset == 1' \
  -T fields \
  -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.stream -e tcp.flags

# List TCP conversations in a file.
tshark -r fw-outside.pcap -q -z conv,tcp
```

The goal is not merely listing flags; correlate each packet **in the same flow and timeframe** with block logs and verify whether the downstream point saw it.

### 8.3. Observing ICMP Rejects and PMTUD

A TCP connection may complete its handshake yet stall during TLS because large packets over a tunnel fail to pass. Check related ICMP messages:

- IPv4 ICMP Destination Unreachable and type/code, including fragmentation-needed cases.
- IPv6 ICMPv6 Packet Too Big.
- ICMP administratively prohibited when policies return such signals.

**Do not assume seeing ICMP always means a firewall blocked traffic.** ICMP can reflect normal router MTU/route notices or diagnostic control-plane messages. Correlate router source, quoted original packet (if captured), and TCP state.

If suspecting a Path MTU Discovery black hole, record TCP sequence/ACK numbers and retransmissions on both sides; conclude only after ruling out server slowness and inspection policies.

## 9. Reading Firewall Logs Without Confusing Flows

An illustrative log line (not a fixed vendor format):

```text
timestamp=2026-12-08T09:10:07.355+07:00
device=fw-edge-01
direction=inbound
in_if=lan0 out_if=wan0
src=10.10.1.15 sport=51500
dst=203.0.113.80 dport=443
proto=tcp tcp_flags=SYN
action=DROP rule_id=deny-demo-214
conn_state=NEW
session_id=flow-demo-83
```

When investigating, cross-check:

| Field | Question |
|---|---|
| Timestamp | Does it fall in the same window as the failing request and SYN? Any timezone/clock skew? |
| Device/interface | Are this device and interface actually on the path? |
| Source/destination | Is the tuple pre-NAT or post-NAT? IPv4/IPv6? |
| Ports/protocol | TCP/UDP differ; matched the specific attempt? |
| Direction/zone | Which direction do vendor-defined inbound/outbound refer to? |
| Rule/action | What do DROP/REJECT/ALLOW and policy order mean in this product? |
| Session/conntrack | Is packet NEW/ESTABLISHED/INVALID? Existing or expired session? |
| Reason | Policy deny, threat prevention, quota, malformed packet, or timeout? |
| Bytes/packets | How much traffic, sampled or aggregated? |

Some logs record **pre-DNAT** destination ports, others **post-policy/NAT** destinations. Some `DENY` actions cover both silent drops and rejects depending on options. Know **product field semantics** rather than just grepping for "deny."

### 9.1. Why Block Logs Can Be Incomplete

- Logging may be **disabled** on default deny rules.
- Devices may **sample or rate-limit** logs.
- Some rules log **session start/end**, not every packet.
- Offload/fast paths can bypass standard logging paths.
- Aggregators have delay/batching; records may drop under overload.
- Another device blocked the packet before it reached the observed firewall.
- Rules log in a different zone or traffic bypassed the inspected policy.

Therefore, seeing no `DROP` record **does not prove ALLOW**. Combine captures/counters simultaneously and verify logging settings.

### 9.2. Using Counters Meaningfully

If a rule counter before and after a test shows:

```text
Before: rule deny-demo-214 packets=1000
After : rule deny-demo-214 packets=1001
```

If only **one controlled packet** was sent in that window and no other traffic matched the rule, an increment of one alongside logs/PCAP strengthens the conclusion. If many clients share the rule, an increment of 1 cannot be definitively tied to your flow.

Counters can reset on deploy/reload, generation change, or offload. Always note read timestamp, rule ID, and instance; never merge counters across active-active firewalls.

## 10. Linux nftables/iptables/conntrack: Prefer Read-Only Commands

### 10.1. nftables

```bash
# Read effective ruleset only, per granted permissions.
sudo nft list ruleset

# Read counters/rules in a specific table/chain once names are known:
# sudo nft list chain inet filter forward

# Observe trace events only if nftrace is ALREADY configured on the system.
sudo nft monitor trace
```

**Important:** `nft monitor trace` prints trace events only for packets where tracing was explicitly enabled by a matching rule/config. It **does not trace all packets by default**. Adding `meta nftrace set 1` or enabling logging can be a **configuration change** with resource/security impact, so never apply it on production in this lab without approval and a stop/rollback plan.

When reading `nft list ruleset`, note:

- Family/table: `ip`, `ip6`, `inet`, `bridge`, `netdev`.
- Base chain hook, priority, and policy.
- Rule order, sets/maps, source/destination matches.
- `ct state` and NAT actions.
- Whether logging and counters exist in the right chain.

Never assume an `accept` in the first chain means all subsequent base chains/hooks pass the packet. Read the entire **relevant processing path**.

### 10.2. iptables (Systems Using iptables or Compatibility Layer)

```bash
# Print rule definitions and chain order; read-only.
sudo iptables -S
sudo iptables -t nat -S

# Read FORWARD chain counters if used by system.
sudo iptables -L FORWARD -n -v --line-numbers

# IPv6 requires matching tools/rules.
sudo ip6tables -S
```

On modern Linux, `iptables` can be a frontend to nftables; in eBPF/CNI environments, not every rule/flow appears in iptables. Verify the real policy engine.

### 10.3. Conntrack and Stateful Rules

```bash
# List TCP entries; filter when tables are large.
sudo conntrack -L -p tcp

# Example filtering by original source/destination if supported.
sudo conntrack -L -p tcp \
  --orig-src 10.10.1.15 --orig-dst 203.0.113.80

# Pressure/drop stats from conntrack tool and kernel.
sudo conntrack -S

# Read-only entry count and limit.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

Items to verify:

- Original/reply tuples and SNAT/DNAT mappings.
- `NEW`, `ESTABLISHED`, `RELATED`, `INVALID`, `UNTRACKED` states in context.
- `[UNREPLIED]`: no matching reply yet observed at the state owner.
- `[ASSURED]`: conntrack flag, **does not prove HTTP succeeded**.
- State expiry, table insert/drop counters, zones/namespaces.
- Could flow state reside on another firewall, external NAT gateway, or eBPF datapath?

Never run `conntrack -F` (flush), `conntrack -D` (delete), or alter conntrack timers on live environments to "see if the error clears."

### 10.4. When a PCAP Does Not Match Expectations

Some packets traverse **XDP, tc/eBPF, bridges, IPsec, tunnels, NIC hardware offload**, or another network namespace. With offloading, outbound host captures may display bad checksums before the NIC computes them; never treat every "bad checksum" in an outbound PCAP as proof of wire corruption.

If `nft list ruleset` shows no blocking rule, do not assume the system has no policy; policies may sit in cloud security groups, LBs, switch ACLs, or CNI/eBPF. Ask the network path owner rather than probing blindly or swapping engines.

## 11. Tying Block Logs to Packets Across NAT, DNAT, and Proxies

### 11.1. Matching Flows Under SNAT

```text
CLIENT TRACE:
  10.10.1.15:51500 -> 203.0.113.80:443 SYN

FIREWALL NAT MAPPING:
  orig src 10.10.1.15:51500
  translated src 198.51.100.25:62011
  dst 203.0.113.80:443

OUTSIDE TRACE:
  198.51.100.25:62011 -> 203.0.113.80:443 SYN
```

To state an outside packet matches a client request, prioritize **actual session mappings**, backed by timestamps/TCP sequences. One public SNAT IP can be shared by many clients and source ports change, so matching "same public IP" is too weak.

### 11.2. Matching Under DNAT

```text
FRONTEND:
  Client -> VIP 203.0.113.80:443

DNAT RULE:
  VIP 203.0.113.80:443 -> backend 10.30.0.20:8443

BACKEND SIDE:
  Client/SNAT source -> 10.30.0.20:8443
```

Backend captures must filter **port 8443**, not just 443. Firewall logs may record VIP or backend depending on the hook; map both. If the load balancer runs as a **TCP proxy**, the backend connection has a **brand-new** source IP/port and TCP sequence—it cannot be matched as DNAT of one flow. Use upstream connection IDs, gateway logs, or trace IDs instead.

### 11.3. Return Path Through Another Device

```text
                     request
Client -> FW-A (state/NAT owner) -> Server
   ^                                 |
   |                                 |
   +-------------- FW-B <------------+
                    reply
```

FW-A may log `ALLOW` and `conntrack [UNREPLIED]`, while FW-B logs `DROP/INVALID` or policy rejects SYN-ACK. This is the **asymmetric routing breaking stateful inspection hypothesis**, but verify:

1. Did SYN reach the server and did the server actually send SYN-ACK?
2. Which interface/router did SYN-ACK take per real capture/routes?
3. Did FW-B receive and block that exact SYN-ACK?
4. Does FW-A hold the mapping/session state without seeing a reply?
5. Are the two firewalls designed with session synchronization/DSR?

Asymmetry is not automatically a bug; stateless or state-synchronized designs can work fine. What matters is **policy and NAT state ownership**.

## 12. Analyzing Return Paths and Unacknowledged Packets

### 12.1. SYN Passes, SYN-ACK Never Returns

A classic pattern:

```text
P0 client          : SYN sent
P1 firewall inside : SYN seen
P2 firewall outside: SYN forwarded
P3 server          : SYN received; SYN-ACK sent
P4 firewall reply  : SYN-ACK not seen
P5 client          : SYN retransmissions
```

This is no longer evidence of blocking the **SYN request** at the firewall. Check the return route from server **to post-SNAT source**, ECMP, other firewalls, NAT ownership, and the return path. If P4 sees no reply, that firewall may not lie on the return path.

### 12.2. Firewall Sees SYN-ACK Yet Does Not Forward to Client

```text
P4 outside reply   : SYN-ACK received
Firewall log       : DROP due to state/policy, matching flow
P5 inside/client   : no SYN-ACK
```

This provides stronger evidence of a firewall drop, yet still verify:

- Does the NAT reply tuple match the session?
- Is the log action a real decision or just a warning?
- Which rule/hook dropped it, and did the counter increment?
- Did routing send the packet out another interface?
- Was the inside capture positioned properly pre/post-reverse-NAT?

### 12.3. RST/ICMP Rejects: Pinpoint the Origin

If the client receives RST immediately on SYN:

- Do not assume endpoint identity solely from the packet's source IP; NAT/LB/firewalls can generate resets or proxies can close connections.
- Capture **before and after** the firewall to see where RST originates.
- For ICMP, read type/code and quoted original packet, checking routes/ACLs/MTU.
- Cross-check `REJECT` rules or backend listeners/logs.

The goal is not making RST disappear—it is **knowing who rejected and why**.

## 13. Multi-Layer Policies: Host Firewalls, CNI, WAF, Cloud, and Network Appliances

### 13.1. A Firewall Need Not Be a Physical Box

A request from a Kubernetes Pod may traverse:

```text
Pod process
  -> Pod namespace / host firewall
  -> CNI NetworkPolicy (iptables/eBPF)
  -> Node gateway / SNAT
  -> Cloud security group / network ACL
  -> Network firewall appliance
  -> Load balancer / WAF / ingress
  -> Backend host firewall
  -> Application
```

Not every system has all these layers. Map **only the layers actually present** and identify authorized measurement points. Even if one firewall logs `ALLOW`, packets can still be blocked by a later layer's policy.

### 13.2. Kubernetes NetworkPolicy and eBPF

Inside a cluster:

- A Pod can be blocked by **egress policy** before packets reach the node.
- A backend Pod can be blocked by **ingress policy** or listener.
- An eBPF datapath may process flows not fully visible in `iptables -S`.
- Conntrack/NAT state may reside in node namespaces, egress gateways, external firewalls, or BPF maps.

When one Pod fails while another in the same cluster works, record **node, Pod IP, namespace, policy selectors, post-SNAT source**, then compare captures/Hubble/flow logs **if provided by the platform**. Never run `conntrack -L` inside an unprivileged Pod and conclude the node holds no state.

### 13.3. Cloud Flow Logs Are Not Raw Packet Captures

Cloud flow logs normally record **aggregated metadata**: interface, source/destination IP/port, protocol, action like ACCEPT/REJECT, bytes/packets, window start/end. They may:

- Lack individual TCP flags or per-packet details.
- Have ingestion delay or sampling/aggregation.
- Use platform-specific action definitions.
- Omit drops occurring at another hop.

Thus, an `ACCEPT` record from cloud flow logs does not mean the client got HTTP 200; a `REJECT` record must be matched with exact interface, direction, tuple, and time. Never treat a cloud flow record as equivalent to one packet.

### 13.4. WAF and API Gateways

If the client receives HTTP 403 from a WAF, that is an **HTTP-layer error/policy**, not an IP firewall silently dropping SYN. Analyze:

- WAF rule ID, action, request path/Host, request ID.
- Where is TLS terminated?
- Did the WAF return a challenge, redirect, or direct response?
- Is there an internal-network bypass or different geo/IP policy?
- Did the request reach the backend or stop at the edge WAF?

Similarly, HTTP 429 can be rate limiting and HTTP 502/504 upstream errors; never interpret them as TCP DROPs when an HTTP response arrived.

## 14. DNS, TCP, TLS, HTTP: Layer Checks Before Blaming Firewalls

### 14.1. Client-Side Tests

```bash
# Host NSS/resolver results.
getent ahosts api.example.com

# Expected route to destination IP if no explicit proxy is used.
ip -4 route get 203.0.113.80

# Fresh TCP test; does not test TLS.
nc -vz -w 3 203.0.113.80 443

# HTTPS test with exact SNI/Host and pinned IP.
curl -v --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.80 \
  https://api.example.com/health
```

`curl --resolve` keeps the URL hostname to test SNI and Host against a specific IP, **but if the app/curl uses a forward proxy**, real TCP goes to the proxy. Check `curl -v` output to confirm which peer you connected to.

### 14.2. Reading Outcomes by Stage

| Result | Layer to Check | Blame Firewall DROP Immediately? |
|---|---|---|
| DNS `NXDOMAIN`/`SERVFAIL` | Resolver, authoritative DNS, split DNS, search suffix | No, no TCP evidence yet |
| SYN gets no SYN-ACK | TCP/IP/route/ACL/return path | Only with matching block log/capture on same flow |
| SYN→RST,ACK | Listener, firewall REJECT, LB/host reset | Unknown yet who sent RST |
| TCP OK, TLS ClientHello gets no reply | TLS endpoint, TLS byte path, MTU/inspection | Possible, needs two-sided capture |
| TLS verify failed | SNI, hostname, CA, certificate chain | Not an IP/TCP block if TLS exchanged data |
| HTTP 403 from WAF | Edge HTTP policy/rule | Not silent TCP DROP on that connection |
| HTTP 502/504 | Proxy/upstream connection or timeout | Check proxy→backend hop, not just client→proxy |
| gRPC `UNAVAILABLE` | gRPC transport/proxy/backend | Not automatically HTTP 503 or definite DROP |

If the client uses HTTP/3, transport is **QUIC/UDP**; TCP 443 captures will miss the app entirely. Record real protocol (HTTP/1.1/2/3), IPv4/IPv6, and proxy usage.

## 15. Three-Source Correlation Workflow: Logs, PCAP, and App Outcomes

### Step 1 — Pick a Failing Request

Select one or a few attempts with clear timestamps. Record source process/IP/port, destination IP/port, DNS answer, transport, verbatim error, request ID, and timezone.

### Step 2 — Map Forward and Return Paths

Draw client, gateway, firewall ingress/egress, NAT, LB/proxy, server, and return firewall. Mark **where TCP/TLS terminates**: if a proxy splits connections, map **each leg**.

### Step 3 — Confirm Client Really Emitted Packets

Capture before the request on the client to see if SYN/data leaves. If no SYN appears, suspect socket reuse, DNS/app error, or a proxy connection. Do not hunt for firewall DROPs of packets never sent.

### Step 4 — Capture Before/After Suspected Boundary

Collect P1/P2 simultaneously using NAT-appropriate BPF filters. Aim for P3/server capture to avoid concluding from one interface pair. Read `tcpdump` dropped packets / capture loss metrics.

### Step 5 — Find Firewall Events by Tuple and Timestamp

Match source/destination IP and port, protocol, zone/direction, rule ID, action, translated tuple, session ID, and event timestamp. If logging is rate-limited, explicitly note that not every packet appears.

### Step 6 — Check Routes, Conntrack, and Rule Order

If P1 sees SYN while P2 does not, read egress routes, NAT mappings, state, and effective policy rather than jumping to the first `DROP` rule in sight. On Linux, prefer `nft list ruleset`, counters, `conntrack -L/-S`; on appliances, read policies and session tables per operational guides.

### Step 7 — Check the Return Path

Did the server receive SYN and send SYN-ACK? Which firewall do return packets cross, and to which **post-SNAT** source? Does the state/translation live on that owner? If replies hit another firewall, inspect asymmetric routing and session sync.

### Step 8 — Check Application Layers

If TCP/TLS completed, check HTTP/gRPC status, WAF, and proxy/backend logs. An HTTP 502 does not mean client SYN dropped; upstream TCP/TLS may have failed.

### Step 9 — Form a Falsifiable Hypothesis

Example:

> “Firewall fw-edge-01 dropped SYN from 10.10.1.15:51500 to 203.0.113.80:443 via rule deny-demo-214 at 09:10:07.355 ICT.”

Evidence needed: P1 sees SYN with matching tuple; DROP rule/log matches tuple/time; P2 sees no SYN after checking filter/interface; client retransmits. If P2 sees SYN, **the hypothesis that this firewall dropped that packet is refuted**.

### Step 10 — Propose Changes Only Once Scoped

If a rule is verified blocking the wrong target, propose the smallest policy-compliant rule change with owner, approval, and rollback. If routing/reply/NAT state is the cause, **do not widen allow rules without basis**. After change, repeat the test under identical conditions and monitor other traffic and business outcomes.

## 16. Evidence-Based Drop Localization Table

| P1 Firewall Ingress | P2 Firewall Egress | Server Sees? | Matching Log | Defensible Conclusion |
|---|---|---|---|---|
| SYN present | No SYN | No | DROP matching flow/rule/time | Strong basis firewall blocked between P1–P2 |
| SYN present | No SYN | No | No log | Unclear: unlogged policy, route, NAT, other hook, capture/path |
| SYN present | SYN present | No | ALLOW matching flow | Packet reached P2; inspect P2→server or server filters |
| SYN present | SYN present | SYN seen, SYN-ACK out | Forward ALLOW | Forward path to server works; inspect return path |
| SYN present | SYN present | SYN seen, server RST | ALLOW | Reset at server/next hop; check listener/policy and RST source |
| SYN present | SYN present | SYN seen, TLS reply out | ALLOW | TCP progressed; error likely TLS/MTU/byte path post-connect |
| Not seen | Not seen | No | DENY on other flow | Unconfirmed packet; check client/socket/proxy/capture point |
| HTTP 403 at client | — | May not reach backend | WAF BLOCK | HTTP-layer error at WAF/proxy if log matches request |
| HTTP 502 at client | — | Unclear | Proxy upstream error | Investigate proxy→backend leg |

This table does not replace verifying exact interfaces and NAT. If P1/P2 captures are unsynchronized or misfiltered, both "yes" and "no" entries need re-checking.

## 17. Six Diagnostic Scenarios with Solutions

### Scenario A — Ingress Sees SYN, Rule Blocks, Egress Has No Packet

**Context:** A client in VLAN `10.10.1.0/24` cannot reach API `203.0.113.80:443`.

**Evidence:**

```text
Client capture    09:10:07.351 10.10.1.15:51500 -> VIP:443 SYN
Firewall P1       09:10:07.353 same SYN
Firewall log      09:10:07.355 DROP, rule deny-demo-214, same tuple
Firewall P2       no SYN in same window (filter verified)
Client            SYN retransmissions, TCP connect timeout
```

**Conclusion:** Strong evidence the packet dropped at the firewall between P1→P2 per that policy. Verify rule semantics and match order, confirm which port the app owner requires, and only then propose the smallest approved change. No need to alter DNS when the client already uses the right VIP.

**Verification check:** After a valid change, P1/P2 both see SYN, server sees SYN, client receives SYN-ACK, and TLS/HTTP complete.

### Scenario B — Firewall ALLOWs Forward, SYN-ACK Lost on Return Path

**Context:** Firewall log shows ALLOW TCP 443, server capture sees SYN and sent SYN-ACK. Client still times out.

```text
P1/P2           SYN forwarded
P3 server       SYN received; SYN-ACK sent to 198.51.100.25:62011
FW-A conntrack  original entry, reply [UNREPLIED]
FW-B            SYN-ACK observed; policy drop due to missing state
Client          SYN retransmissions
```

**Analysis:** Evidence points to **asymmetric return path and stateful firewall FW-B**, not FW-A blocking forward traffic. Check route server→post-SNAT IP, NAT ownership, session sync, and FW-B rules; do not alter frontend inbound rules baselessly.

**Caution:** `[UNREPLIED]` on FW-A only means it hasn't seen a reply yet; FW-B's drop evidence is what pinpoints the cause.

### Scenario C — No DENY Log, Yet TCP Still Times Out

**Context:** Firewall shows no DENY events; P1 sees SYN while P2 sees none. Firewall uses sampled rule logging and an expected interface had route changes.

**Analysis:** Missing logs do not prove allow. Check log sampling, effective rules/hooks, DNATed source/dest, egress routes/neighbors, offloading, and correct capture interfaces. Packets might exit a third interface or hit an unlogged policy.

**Test:** Record real routes/policies, capture with a broader filter briefly, compare pre/post-request counters, read NAT mappings, and capture the true interface. Blame a specific rule only when logs/counters support it.

### Scenario D — HTTP 403 from WAF, Not TCP/443 DROP

**Context:** `curl -v` shows TCP connect, TLS handshake, HTTP 403 with response body and request ID. WAF logs record a rule blocking a URI; L4 firewall logs ALLOW for the flow.

**Conclusion:** The WAF endpoint processed through HTTP and denied the request per policy. Investigate WAF rule, Host/path, authentication, or request signature rather than opening more TCP/443 or changing routes. Ensure the WAF event matches request ID and timestamp to avoid grabbing an unrelated deny.

**Control:** Use an authorized request/test endpoint per security process to verify rules and backend logs; never bypass the WAF arbitrarily.

### Scenario E — TCP Works, TLS Certificate Hangs on Large Packets

**Context:** SYN/SYN-ACK/ACK finish, ClientHello reaches server, server sends TLS handshake data, yet client fails to receive all of it over VPN. Firewall logs ALLOW TCP 443 with no matching deny.

**Hypothesis:** MTU/PMTUD, packet loss, TLS inspection, or anomalous return path; **cannot yet conclude** "firewall unrelated" or "bad certificate."

**Test:** Capture at both VPN ends, inspect TCP sequence/ACK/retransmissions, packet sizes, ICMP fragmentation needed/Packet Too Big, return paths, and inspection devices. If the server sends segments that enter firewall ingress without exiting egress, investigate firewall policy/MTU.

### Scenario F — Kubernetes NetworkPolicy Blocks Before External Firewall

**Context:** Pod A calling backend TCP 8443 times out; Pod B in another namespace succeeds. External firewall shows no DENY for Pod A. PCAP on Pod A shows SYN leaving the process; node egress sees no packet.

**Hypothesis:** CNI NetworkPolicy/eBPF or host firewall blocked on the node/Pod path before packets reached the external firewall.

**Test:** Compare Pod/node/namespace labels, egress policies, CNI flow logs if available, captures on veth/node interfaces, routes, SNAT, and namespaces. Never use an external firewall having "no logs" as proof the entire path permitted traffic.

**Conclusion:** If CNI logs record policy DENY on the same flow and node egress sees no SYN, the fault isolates to the **Pod→node/CNI hop**, not the backend API.

## 18. Incident Report Template with Two-Sided Evidence

Hypothetical learning example:

```text
INCIDENT              : INC-DEMO-108
Symptom               : HTTPS TCP connect timeout from VLAN 20 to API
Failure window        : 2026-12-08 09:10:00–09:12:00 ICT (UTC+07:00)
Source process        : client service orders, host 10.10.1.15
Client flow           : TCP 10.10.1.15:51500 -> 203.0.113.80:443
SNAT mapping          : N/A on dropped packet (not yet SNATed)
Firewall              : fw-edge-01, lan0 ingress, expected wan0 egress
Client PCAP           : SYN at 09:10:07.351, SYN retransmissions
Inside PCAP P1        : SYN matching tuple at 09:10:07.353
Outside PCAP P2       : No SYN seen (interface/filter/time verified)
Firewall event        : DROP, rule deny-demo-214, 09:10:07.355, matching tuple
Policy counter        : Incremented during isolated test
Server PCAP           : No SYN in same test window
Evidence-backed fact  : SYN dropped on fw-edge-01 P1 -> P2 segment
Undetermined          : Whether rule is intended design or misconfiguration
Proposed change       : Network/security owner verifies business requirement and
                        minimal rule scope by source/destination/service
Not performed         : No changes made to firewall rules, NAT, routes, or conntrack
Post-fix checks       : P1/P2/server all see SYN; client receives SYN-ACK;
                        TLS verify OK; HTTP response and business check OK
Risk                  : Logs/captures contain internal IPs; store with access control
```

**Confidence level:** If you lack a rule log and only observe SYN at P1 and none at P2, change "Evidence-backed fact" to **“Cannot yet distinguish policy drop from forwarding/route/capture issue.”** Never state rule/device names as fact before matching the exact flow.

### 18.1. Firewall Operations Support Request Template

```text
Please verify:
- Flow: src IP:port, dst IP:port, proto, timestamp, timezone
- Expected path: ingress and egress interface/zone, VRF, NAT mapping
- Logs: policy/rule ID, action, conntrack/session ID, drop reason
- Packets: two-sided PCAP, filters, window, loss counters
- Return path: post-NAT source, reverse translation, state owner
- Impact: single client/subnet or all sources? IPv4/IPv6?
- Change request: only after confirming rule violates intended policy
```

## 19. Mistakes to Avoid

- **Seeing any DENY on port 443 and blaming it immediately.** Missing source/dest/port, time, and NAT tuple correlation.
- **Seeing no DENY and concluding firewall ALLOW.** Logging may be off, rate-limited, sampled, or packets never reached the device.
- **Seeing ALLOW and concluding the server received it.** ALLOW is information at one point, not proof of egress or reply.
- **Capturing one interface and declaring a firewall drop.** Traffic may route out another interface, NAT may alter tuples, or capture may be wrong.
- **Capturing only the forward direction.** Return paths, conntrack, or asymmetric routing can lose SYN-ACK.
- **Matching two PCAPs by identical source IP/port across SNAT.** NAT can alter source/port.
- **Confusing a TCP proxy with NAT.** TCP proxies have two distinct connections with different sequences and ports.
- **Forgetting DNAT from VIP:443 to backend:8443.** Filtering egress only on `:443` misses it.
- **Assuming an RST with the backend's source IP came from the backend.** Middleboxes or proxies can reset flows on its behalf.
- **Assuming every ICMP is a firewall reject.** Could be routing/PMTUD.
- **Assuming HTTP 403/502 is a TCP firewall blocking client connect.** Those are HTTP responses from an endpoint; inspect WAF/proxy/upstream.
- **Treating TCP connect success as TLS/HTTP success.** Verify subsequent layers.
- **Trusting `tcp.analysis.retransmission` 100%.** Capture loss/offload skews heuristic labels.
- **Forgetting log ingestion delay and timezone.** Matches the wrong flows.
- **Skipping rule order and hook priorities.** ACCEPT in one chain does not guarantee end-to-end passage.
- **Failing to check whether packets hit eBPF/CNI/cloud SG vs. physical firewall.** Wrong device produces false negatives.
- **Checking host routes instead of Pod/VRF routes.** Real flows have different sources/routing domains.
- **Enabling full production nft tracing/logging unilaterally.** Spikes CPU/log volume and leaks sensitive data.
- **Flushing conntrack or opening allow-all to test.** Breaks other flows and destroys evidence.
- **Editing multiple rules/NATs/routes at once.** Impossible to attribute effect to one cause.
- **Sharing PCAPs, Authorization headers, cookies, TLS secrets, or user data.** Restrict and redact per access control.

## 20. Self-Assessment Exercises

### Exercise 1 — DROP Log Exists, Different Flow

Failing client tuple is `10.10.1.15:51500 → 203.0.113.80:443`. Firewall logs `DROP 10.10.2.20:53011 → 203.0.113.80:443` in the same minute. Can you treat that log as the cause of the client's request failure?

**Answer:** No. Source IP/port differ and the timestamp isn't precise enough. Find logs matching the exact or NAT-translated tuple, correlate request attempts, and inspect pre/post PCAPs.

### Exercise 2 — P1 Sees SYN, P2 Does Not, No Log

You capture SYN on firewall ingress, none on egress, and find no DROP log. Can you conclude policy blocked it?

**Answer:** Not yet. Check actual egress interface, routes, local delivery, NAT/DNAT, BPF filters, log sampling, offload, counters, and rule order. Only raise confidence once logs/counters prove the decision or other causes are ruled out.

### Exercise 3 — ALLOW Yet Client Still Times Out

Firewall logs ALLOW and egress capture sees SYN; server sees SYN and sends SYN-ACK; client receives nothing. What comes next?

**Answer:** Trace the **return path**: post-SNAT source IP, server→source route, firewall state owner, reverse NAT, and reply ingress/egress/client captures. Do not open extra inbound TCP 443 based solely on timeout.

### Exercise 4 — Receiving RST: Is It Firewall Reject?

Client SYN→RST; firewall policy has a REJECT rule on port 443 yet no event matches the tuple. Can you conclude the firewall emitted RST?

**Answer:** Not yet. A non-listening service, LB, or server can reset. Inspect REJECT rule logs/counters and captures on both sides of the firewall and backend to locate where RST originated.

### Exercise 5 — Two Captures Across SNAT Have Different Sources

Inside: `10.10.1.15:51500 → 203.0.113.80:443`. Outside: `198.51.100.25:62011 → 203.0.113.80:443`. Can these be the same flow?

**Answer:** Yes, if the NAT session mapping matches; verify original/reply tuples, timestamps, protocol, and packet sequences. Do not discard just because sources differ, and do not conclude solely from sharing the public IP.

### Exercise 6 — HTTP 403 and L4 Firewall

Client completes TLS handshake and receives HTTP 403 with a request ID from WAF. Is this an L4 firewall completely DROPPING TCP SYN on that same connection?

**Answer:** No. The client exchanged HTTP over that connection. Inspect WAF rules and HTTP context, unless separate attempts/hops need individual inspection.

### Exercise 7 — Pod Egress Blocked by CNI

Pod A sends SYN while node egress sees no packet; external firewall has no DENY. Can you rule out node-level policies?

**Answer:** No. CNI NetworkPolicy/eBPF, host firewall, or veth/routes can block before the external firewall. Check CNI flow logs, Pod/node captures, effective policies, and post-SNAT source.

### Exercise 8 — HTTP 502 with Good Frontend TCP

Client receives 502 from a reverse proxy; proxy logs `upstream connection reset`. Where should you capture packets?

**Answer:** Prioritize **proxy→backend**, beyond confirming frontend returned HTTP 502. Client→proxy TCP/TLS worked enough to return the HTTP status; the fault lies in the upstream connection or backend response.

### Exercise 9 — Timezone Offset

Client PCAP records `09:10:07 ICT`; SIEM log displays `02:10:07 UTC`. Could these events coincide?

**Answer:** Yes, because ICT is UTC+07:00. Convert to a common timezone and verify event-time precision before matching 5-tuple and rule ID.

### Exercise 10 — Why an Incrementing ACCEPT Counter Is Not Enough

An allow TCP 443 rule increments from 1000 to 1020 while you run one test request. Are you sure your request was allowed?

**Answer:** Not yet. Many other flows can match the rule. You need matching tuple, timestamp, per-flow session logs/captures, and checks for later hooks/policies. Aggregate counters alone never confirm a single request.

### Exercise 11 — TLS Timeout After TCP Connect

SYN/SYN-ACK/ACK finish; client sends ClientHello, server sends large TCP segments, and client fails to receive all of them. A firewall log shows ALLOW. What should you investigate?

**Answer:** Post-connect packet path, TLS records, retransmissions, MTU/PMTUD/ICMP, inspection, and return routes. ALLOW does not guarantee TLS bytes reached the client; nor does it prove a bad certificate.

### Exercise 12 — Why Not Flush Conntrack?

You suspect a stale conntrack entry; a colleague suggests running `conntrack -F` on the production firewall to test. Is that appropriate?

**Answer:** No. Flushing wipes state/NAT mappings for countless flows and causes outages. Prefer reading the entry by tuple, conntrack events/counters, two-sided captures, NAT ownership, and routes; make controlled changes only with approval, narrow scope, and rollback.

---

**Key takeaway:** To correlate block logs with packet captures **before and after a firewall**, answer in order: **(1) which flow and timestamp did the real request use, (2) what are the tuples on each side of NAT, (3) did the packet appear at ingress/egress of the right interface, (4) do logged rules/actions/counters match the flow, (5) did reply packets return to the right state owner and client, and (6) which stage of TCP/TLS/HTTP/gRPC completed?** Only with that chain of evidence can you pinpoint where packets are blocked and propose the smallest policy change rather than tweaking firewalls by guesswork.
