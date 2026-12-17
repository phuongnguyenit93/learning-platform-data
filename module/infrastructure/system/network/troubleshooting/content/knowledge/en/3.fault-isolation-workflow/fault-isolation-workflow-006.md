# Testing Forward Path and Return Path as Two Separate Halves of a Connection

A network connection can fail even when request packets **have already reached the right server**. The server still has to generate a reply, send it toward the right destination address, and traverse devices that allow the reply packet back to the requester. Therefore, when diagnosing network faults, you cannot only ask “did client packets reach the server?”; you must independently verify the **forward path** and the **return path**, while accounting for address, port, and connection-state transformations in between.

This lesson belongs to the **Fault Isolation Workflow** chapter of **NETWORK_TROUBLESHOOTING**. The method used throughout is defining symptoms and impact scope, gathering evidence across DNS, IP, routing, TCP, TLS, and HTTP, and isolating faults with measurement commands, device records, and packet captures before considering configuration changes.

## Learning Objectives

After this lesson, you will be able to:

1. Separate the request direction and reply direction of the same connection, even across NAT, load balancers, or proxies.
2. Explain why packets can reach a destination host while TCP/TLS/HTTP sessions still time out; distinguish valid path asymmetry from fault-inducing asymmetry.
3. Design bidirectional checks using observed addresses, routing/policy tables, firewall state, packet captures, and logs.
4. Correlate packets by timestamp, address/port, and TCP sequence numbers to determine the **last hop that saw the packet** before investigating or altering configuration.
5. Write incident reports specifying which direction is confirmed, which lacks evidence, and how post-fix verification will be run.

## 1. Every Connection Has at Least Two Journeys

### 1.1. Separating Request Direction and Reply Direction

For example, workstation `10.10.1.25` opens HTTPS to `203.0.113.80:443`:

- **Forward path:** client emits TCP SYN toward the server; once TCP handshakes, client sends TLS ClientHello and HTTP requests. At each hop, packets are routed by destination and active policies.
- **Return path:** server emits SYN-ACK, followed by TLS messages and HTTP responses. At each return hop, forwarding decisions depend on the **new destination address** (the client or the NAT/proxy address seen by the server), and do not have to traverse the exact same devices encountered outbound.

Conceptual diagram:

~~~mermaid
flowchart LR
    C["Client 10.10.1.25"] -->|"Request: SYN, TLS, HTTP"| A["Gateway A"]
    A --> F["Firewall/NAT"]
    F --> S["Server 203.0.113.80"]
    S -->|"Response: SYN-ACK, TLS, HTTP"| B["Gateway B"]
    B --> F
    F --> C
~~~

Gateways A and B in the diagram may be separate hops. The diagram shows a **logical flow**, not an assertion that both gateways share identical configurations. If devices along the paths permit the flow, asymmetric routing can work normally. If a firewall requires seeing both directions yet sees only one, the connection may be dropped.

To avoid mistakes:

- “Request packets reached the server” must be evidenced at the **ingress** of the server or right load balancer. A DNS lookup returning an IP or a successful `ping` does not prove it.
- “The server replied” must be confirmed via **egress** capture or matching counters/logs. An application logging “sent” does not guarantee packets left the interface.
- “Reply returned to client” must be checked at the client’s receiving interface and, with NAT, on the inside after translation.
- Either direction can shift paths over time due to ECMP, failover, BGP, policy routing, backup links, or intermediaries. Never infer the return path solely from a forward routing diagram.

### 1.2. TCP Handshake Shows Where to Check

In TCP, the three initial packets have clear directions:

~~~text
Client                           Server
  | ---- SYN  seq=x ------------> |  (forward path)
  | <--- SYN-ACK seq=y ack=x+1 -- |  (return path)
  | ---- ACK ack=y+1 -----------> |  (forward path)
  |                               |
  | ---- TLS/HTTP request ------> |
  | <--- TLS/HTTP response ------ |
~~~

- Client repeatedly retransmits SYN without seeing SYN-ACK: SYN might not reach server, server might not reply, **or SYN-ACK is lost on the return path**. Additional captures are needed to separate these.
- Server sees SYN and emits SYN-ACK, yet client never sees SYN-ACK: evidence leans toward a fault **on the return journey** (route, NAT, ACL, firewall, link, tunnel, etc.).
- Client sees SYN-ACK and sends ACK, yet server never sees ACK: **outbound ACK path** or hop processing has an issue; never assume the entire forward path is healthy just because the earlier SYN got through.
- TCP handshake finishes, yet TLS/HTTP times out: inspect subsequent packets in **both directions**, packet sizes, PMTU/MSS, proxies, timeouts, and the application. Completing a TCP handshake proves only that one stage completed.

This is a model for reasoning. Real TCP involves retransmissions, sequence/ack numbers, connection reuse, and middleboxes; correlate **timestamp + 5-tuple + TCP flags + seq/ack**, rather than loosely matching packets by timestamp alone.

## 2. Addresses and Ports Can Change Between Ends

### 2.1. Track the 5-Tuple at Every Hop

A TCP flow is typically identified by the 5-tuple:

`(source IP, source port, destination IP, destination port, protocol)`

Hypothetical HTTPS access example:

| Observation point | Outbound SYN packet | Return SYN-ACK packet |
| --- | --- | --- |
| Client before NAT | `10.10.1.25:52341 → 203.0.113.80:443` | `203.0.113.80:443 → 10.10.1.25:52341` |
| Outside interface of NAT | `198.51.100.25:62010 → 203.0.113.80:443` | `203.0.113.80:443 → 198.51.100.25:62010` |
| Server interface | `198.51.100.25:62010 → 203.0.113.80:443` | `203.0.113.80:443 → 198.51.100.25:62010` |

In this example, the NAT device maps `10.10.1.25:52341` to `198.51.100.25:62010` and must reverse-translate upon receiving replies. The ranges `198.51.100.0/24` and `203.0.113.0/24` are reserved for documentation; **never use them as production test targets**.

An easily missed detail: the server’s return route usually needs to reach the **source IP actually seen by the server** (`198.51.100.25` in the table), not the client’s original private IP. Behind a layer-7 reverse proxy or load balancer, the backend may see only the **proxy’s IP**; the `X-Forwarded-For` header describes forwarded HTTP identity, **not** the destination IP of the backend’s TCP reply packets. For L4 load balancers, SNAT, DSR, or source-IP preservation dictates different return paths.

### 2.2. NAT and Firewalls Are Often Stateful

Stateful NAT/firewall devices normally record mappings or connection state when observing the initiating flow. Replies must return to the device holding that state, or the system must have proper state synchronization.

For example:

~~~text
Client -> NAT-A -> Server        (NAT-A creates mapping)
Server -> NAT-B -> Client        (NAT-B has no mapping)
~~~

If NAT-B lacks state and cannot translate addresses/ports, return packets may be dropped. A separate stateful firewall may also treat a SYN-ACK without a previously observed session as invalid. However, **not every device requires symmetric paths**: pure IP routing can allow distinct paths, some firewall clusters sync state, and many network architectures deliberately use asymmetric paths. Conclusions must rest on actual device policies and logs.

**Do not** rush to disable stateful inspection or turn off firewalls just to “see if it works.” Analyze state tables, rules, and drop logs first, then fix routing/policy/NAT via change management.

## 3. Why Checking Only One Direction Leads to Wrong Conclusions

| Observed evidence | Valid conclusion | Invalid conclusion |
| --- | --- | --- |
| DNS resolves target IP | Resolver answered the name; have an IP to test connecting. | TCP port is open or replies can reach client. |
| Client can `ping` gateway | ICMP path to gateway and gateway reply worked at test time. | Path to server and HTTPS app are healthy. |
| `traceroute` from client shows multiple hops replying | Some routers answered the chosen probe type. | Return path of TCP 443 follows those same hops. |
| Server capture sees SYN | SYN traversed the path to the capture location. | Server TCP stack processed SYN, or SYN-ACK reached client. |
| Server capture sees SYN-ACK leaving NIC | Server emitted reply at the capture point. | Intermediate firewall/NAT allowed it through and client received it. |
| Client capture sees SYN-ACK | Reply reached that exact capture location. | Application completed TCP/TLS/HTTP. |
| Client receives HTTP 200 | HTTP reply reached client and endpoint returned 200 on that run. | All other nodes, addresses, ISPs, or times are error-free. |

Additionally, traceroute often crafts probes with source ports, destination ports, protocols, or 5-tuples differing from production traffic. On **ECMP** networks (hash-based load sharing), probes may take a different path. Routers may deprioritize or block ICMP Time Exceeded; an asterisk `*` at a hop does not by itself prove that hop drops application traffic.

## 4. Setting Up a Verifiable Bidirectional Check

### Step 1 — Pinpoint Exactly “Who Is Talking to Whom”

Record at minimum:

- Client IP and interface where packets leave; does the client use VPN, proxy, containers, or multiple routing tables?
- Hostname, **actual connected** target IP, TCP/UDP port, IPv4/IPv6 version, and application protocol.
- Intermediaries that may translate addresses or terminate connections: NAT, WAF, reverse proxy, L4/L7 load balancer, service mesh, VPN gateway.
- Timestamp with timezone, attempt count, displayed error, and **impact scope**: one client, one subnet, one AZ/region, one ISP, or everyone?
- Readable capture/log points on client, ingress/egress gateways, firewalls, load balancers, and server.

Through a proxy, the client establishes TCP to the proxy; the proxy opens a **separate connection** to the server. Investigate each connection pair as two distinct flows, linking them via request ID/trace ID if available.

### Step 2 — Check Each Side’s Routing Decision

On an authorized Linux client, for instance:

~~~bash
# Identify local addresses and interfaces.
ip -br address

# Inspect intended actual route toward the server IP.
ip route get 203.0.113.80

# If the host has multiple source IPs, specify the valid source IP in use.
ip route get 203.0.113.80 from 10.10.1.25

# Inspect policy routing and routing tables.
ip rule show
ip route show table all
~~~

On the **server**, run the corresponding check toward the **post-NAT source IP the server sees**:

~~~bash
# Example on server: return path toward public NAT address.
ip route get 198.51.100.25

# When multiple source addresses exist, specify the server source IP in use.
ip route get 198.51.100.25 from 203.0.113.80
ip rule show
ip route show table all
~~~

These commands show **host-level routing decisions at the time of invocation**, not the entire network or intermediate router policies. Use `from` only with an IP actually assigned to the host in a valid context; if the IP is a VIP not bound directly to the machine, inspect routes on the device owning the VIP. With policy routing based on marks, VRFs, input interfaces, or tunnels, reproduce the relevant attributes; a plain `ip route get` may not fully simulate real flows.

To inspect IPv6, use `ip -6 route get <target_IPv6>` and evaluate IPv6 firewalls, address selection, and IPv6 routes separately. Never treat a passing IPv4 check as proof IPv6 works.

### Step 3 — Measure Paths with Appropriate Probes and Know Their Limits

On Linux systems with matching tools:

~~~bash
# Traditional ICMP/UDP traceroute (depends on tool and platform).
traceroute 203.0.113.80

# Use TCP SYN to service port to better resemble HTTPS.
traceroute -T -p 443 203.0.113.80

# Run multiple probes over time if MTR supports these flags.
mtr -n -T -P 443 203.0.113.80
~~~

In these examples, IPs are illustrative. TCP traceroute still need not match the failing connection’s exact 5-tuple and still relies on ICMP replies from intermediate routers. `mtr` runs continuously unless bounded; stop after an appropriate interval and avoid heavy probing on production networks.

**To check the return direction**, if authorized to run from the server or an equivalent point, run a probe **from the server toward the source IP the server observes**. In the NAT example, the probe target is `198.51.100.25`, **not** `10.10.1.25`. However, probing from the server to the NAT IP reflects only **an independent test**: probe packets may differ in protocol/port and may be answered directly by the NAT box itself. It does not prove the failing TCP session’s reverse path. Only packet captures at intermediate points show how far actual reply packets travel.

### Step 4 — Capture Packets Simultaneously at Both Ends

Test with a fresh TCP HTTPS flow using a short time window and saved timestamps. On a Linux client (pre-NAT):

~~~bash
# Replace eth0 with the right interface and IP for the flow under investigation.
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 203.0.113.80 and port 443'
~~~

On a Linux server, assuming the server sees the SNATed source IP:

~~~bash
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 198.51.100.25 and port 443'
~~~

The two filters are **intentionally different** because of SNAT. If many concurrent sessions exist, add the matching source port, trace ID, or capture/flow logs so connections are not mismatched. Using `-i any` on Linux can display duplicate packet copies across interfaces and obscure which interface actually sent traffic on the wire; pick specific interfaces when verifying ingress/egress.

To save PCAPs for deeper inspection, do so only when authorized and bounded in duration/filter:

~~~bash
# Capture few packets, stop once sufficient evidence is gathered. PCAP files may hold sensitive data.
sudo tcpdump -ni eth0 -s 128 -c 200 -w return-path.pcap \
  'tcp and host 198.51.100.25 and port 443'
~~~

`-s 128` only caps bytes stored per packet; it does not guarantee data safety, and may truncate payload needed for TLS/HTTP inspection. Protect PCAPs per organizational policy and never upload them to public services. A one-way capture at a single point is insufficient to verify the full bidirectional path.

For TCP SYN/SYN-ACK, inspect handshakes in Wireshark—for example, matching SYN with `tcp.flags.syn == 1`; since TCP SYN-ACK also sets SYN, combine with `tcp.flags.ack == 1` to separate them. Correlate source/destination IPs and ports via NAT mappings, TCP sequence/acknowledgment numbers, and timestamps. If clocks across capture points differ, adjust or at least note the offset before concluding “which packet arrived first.”

### Step 5 — Populate Observation Points in a Bidirectional Table

Fill in the table for the **exact same TCP session**, never comparing user A’s request with user B’s response:

| Point | Request seen passing? | Reply seen passing? | Evidence |
| --- | --- | --- | --- |
| Client NIC | SYN emitted | SYN-ACK received? | Capture + pre-NAT 5-tuple |
| Client-side NAT/firewall, inside | SYN from private client | SYN-ACK after reverse translation? | Mapping, state, capture, drop log |
| Client-side NAT/firewall, outside | SYN post-SNAT | SYN-ACK arriving at public IP/port? | Outside capture, translated tuple |
| Server-side firewall/edge | SYN toward server | SYN-ACK returning out? | Rules/state and per-flow logs |
| Server NIC | SYN received? | SYN-ACK emitted? | TCP flags/seq on exact interface |

A point missing a packet may mean **the packet never traversed it, wrong filter, wrong capture interface, SPAN packet loss, or differing clocks/sampling**. Verify capture conditions before inferring a drop at that hop.

## 5. Diagnostic Matrix When the TCP Handshake Fails

Isolate TCP faults first before expanding to TLS/HTTP:

| Client capture | Server capture | Plausible explanation | What to check next |
| --- | --- | --- | --- |
| SYN sent, no SYN-ACK | No SYN seen | Fault may be on forward path, wrong target/route, ACL, NAT, or misplaced capture. | Check actual DNS/IP, client route, and intermediate ingress points. |
| SYN sent, no SYN-ACK | SYN arrived, **no** SYN-ACK left NIC | Server did not generate/emit reply; possible host firewall, service, kernel, reply route, reverse-path filtering. | Check listening socket, host firewall, return route to source, kernel counters, logs. |
| SYN sent, no SYN-ACK | SYN arrived **and SYN-ACK left** | Reply lost between server and client or not NAT-translated back to the right flow. | Capture along return path at firewall/NAT/tunnel and check state/routes. |
| SYN and SYN-ACK seen, ACK sent | Server has SYN, SYN-ACK, **no ACK** | Outbound ACK did not reach server, dropped/misrouted, or capture missed it. | Trace ACK hop path, firewall state, NAT mapping, drop logs. |
| Both client and server see all 3 packets | TCP handshake completed | Fault lies after handshake, or in other sessions. | Inspect TLS, HTTP payloads, packet sizes, proxy/backend. |

Always compare the same session; a retransmitted SYN may take a different path due to failover. If the server has a full backlog, firewall/synproxy, or SYN cookies, observed packet patterns can differ from normal TCP connections. Those cases require kernel metrics or device telemetry for accurate interpretation.

## 6. Typical Causes of Return-Path Anomalies

### 6.1. Wrong or Missing Return Route

A server has two interfaces: `eth0` facing the service network and `eth1` facing the management network. SYN arrives on `eth0`, yet the route toward the client’s source IP picks `eth1` or a default gateway with no path back to the client. The server still receives requests; misrouted replies may be dropped or lost.

Verification sequence:

1. Capture on the interface receiving SYN to confirm **real source IP** and **real destination IP**.
2. Run `ip route get <observed_source_IP>` on the server and inspect `ip rule show`, VRFs, route tables, and policy marks.
3. Capture **both suspect interfaces**; check whether SYN-ACK exits out the other interface.
4. Inspect routes and ACLs at the chosen next hop. If a route fix is needed, document target destination, expected interface/gateway, and rollback plan, then re-test from the failing source.

Routes selected by the kernel do not always reflect what exits the NIC if local firewalls, tunnels, policies, or intermediary services alter paths. Combine routing inspection with captures/counters.

### 6.2. Stateful Firewall or NAT Missing Mapping

Outbound, SYN traverses firewall A; on return, SYN-ACK traverses firewall B, which does not share state, or arrives outside the corresponding NAT port. Device B may drop the packet because it never saw the initiating session.

Collect:

- NAT mapping: original and translated address/port, mapping timeout, creation/expiration time.
- Firewall flow/session table: observed packet directions, state, timeout, drop reason.
- Routing, ECMP hashing, policy-based routing, HA failover per direction.
- Captures on inside and outside of NAT; confirm SYN-ACK hits the right external IP/port and translates back to the client.

On Linux using conntrack, inspect relevant entries when appropriately authorized:

~~~bash
# Status-reading command; output and flags depend on conntrack version.
sudo conntrack -L -p tcp
~~~

An entry marked `UNREPLIED` means conntrack **at that observation point** has not seen a reply in the reverse direction; it is not proof the server failed to reply entirely. Avoid dumping massive conntrack tables on heavily loaded hosts; filter by address/port and prefer existing monitoring tools.

### 6.3. Reverse Path Filtering on Linux

Linux includes `rp_filter` to validate the return path to the **source address** when receiving IPv4 packets. In strict mode, if the best route back to the source IP does not exit through the interface that just received the packet, the kernel can drop the **incoming packet**. Symptoms can include interface captures seeing SYN while the TCP stack never emits SYN-ACK.

Check active mode, for example:

~~~bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
sysctl net.ipv4.conf.eth1.rp_filter
~~~

Common values: `0` disables checking; `1` strict; `2` loose. Linux computes the effective value based on `all` and per-interface settings (consult kernel documentation for the running version). **Do not arbitrarily change `rp_filter`** to push past a fault; first confirm asymmetric routing, actual ingress interface, counters/kernel logs, and anti-spoofing requirements. `rp_filter` under `net.ipv4` applies to IPv4 and should not be assumed to work identically for IPv6.

### 6.4. ECMP, Failover, Multiple ISPs, or VPN

The two directions can choose different providers, next hops, or tunnels. The fault appears only on a subset of flows or immediately after a route shift. When analyzing:

- Record 5-tuples of failing and passing flows; changing source port can shift the ECMP branch.
- Correlate BGP/OSPF/route policies, tunnel encapsulation, route advertisements, link state, and failover timestamps.
- Compare traffic on expected vs actual paths; inspect ACLs, MTU, and state per branch.
- Never rely on a single traceroute to conclude “reply packets definitely follow this path.”

If the return path arrives via a tunnel, source/destination IPs of the **outer packet** differ from those of the **inner packet**. When capturing, explicitly note pre/post-encapsulation points, or you can mistakenly think packets vanished.

### 6.5. Return Path Works for Small Packets but Fails for Large Ones

Small TCP handshakes succeed; large HTTPS responses drop due to MTU or broken PMTU discovery in one direction, especially over VPNs/tunnels. Symptoms include stalled TLS handshakes, truncated HTTP responses, rising retransmissions, or small requests still succeeding.

Hypotheses to check:

- Large packets carry the Don't Fragment bit (IPv4), or IPv6 traffic requires resizing, while needed ICMP errors are blocked.
- Forward and return paths have different MTUs; tunnels add encapsulation overhead.
- MSS negotiation mismatches route/interface MTU; failures depend on payload size rather than load alone.

On Linux you can run `tracepath <destination>` to inspect PMTU hints, though results still depend on devices passing ICMP and do not prove fault direction alone. Prioritize dual-sided captures comparing packet sizes, TCP retransmissions, ICMP Packet Too Big/Fragmentation Needed, and MTU/MSS config. Never disable TLS checks or shrink network-wide MTU without evidence.

## 7. Analyzing Both Forward and Return Directions at DNS, TLS, and HTTP Layers

### DNS

DNS lookup is also a request/reply exchange: the client sends a query to a resolver and awaits a reply (commonly UDP/53, or TCP, DoT/DoH depending on config). Queries reaching the resolver while replies are blocked on return cause timeouts; by contrast, NXDOMAIN/SERVFAIL is a **received DNS reply**, completely different from receiving no return packet.

~~~bash
# DNS A/AAAA with bounded timeout and retry count.
dig +time=2 +tries=1 app.example.com A
dig +time=2 +tries=1 app.example.com AAAA
~~~

When isolating, capture requests and responses at client/resolver; inspect DNS ID, IP/port, protocol, and the resolver actually used. When testing directly with `dig`, keep in mind browsers/apps may use caches or other DNS mechanisms; do not generalize one `dig` output to every application’s DNS path.

### TLS

The TLS handshake starts only after TCP reaches the destination (in HTTPS/TCP). A client can send ClientHello cleanly yet receive no ServerHello because return packets are lost or the TLS stack/server rejects it. Inspect both packet timelines and TLS alerts/logs:

~~~bash
# Print handshake info; keep SNI matched to hostname.
openssl s_client -connect app.example.com:443 \
  -servername app.example.com -brief </dev/null
~~~

A TLS alert or certificate validation error is a **substantive reply**, not a broken return path. If handshakes fail on cert/SNI, inspect the endpoint, certificate chain, and TLS settings. If no reply packets arrive at the client, use dual-sided captures to pinpoint where they drop.

### HTTP

An HTTP 502, 503, or 504 proves an **HTTP component** replied to the client, but does not tell whether the final server received the request. A gateway may accept the client’s request and then fail on a **separate TCP connection** to upstream; split the investigation into two forward/return pairs:

~~~text
Client <-- TCP/TLS/HTTP A --> Gateway
Gateway <-- TCP/TLS/HTTP B --> Backend
~~~

Use request IDs, upstream statuses, gateway logs, and traces to link A to B. If connection A is healthy while B fails on its return path, running `curl` only on the client and reading 504 is insufficient to locate the fault.

## 8. Three Practical Fault-Isolation Cases

### Case A — SYN Reaches Server, SYN-ACK Never Reaches Client

**Hypothetical context:** a branch machine accesses an HTTPS system through branch NAT. The client times out at TCP connect; operators see SYN in server logs.

**Evidence after capturing:**

| Observation point | Result |
| --- | --- |
| Client private `10.10.1.25:52341` | Sent SYN three times, saw no SYN-ACK. |
| NAT outside `198.51.100.25:62010` | Saw SNATed SYN leaving. |
| Server `203.0.113.80:443` | Received SYN, emitted SYN-ACK toward `198.51.100.25:62010`. |
| NAT outside | **Did not see** matching SYN-ACK. |

**Reasoning:** forward path to server and server-emitted reply are evidenced. The undetermined gap begins **between server egress and branch NAT egress**. Do not blame NAT for dropping packets when NAT never saw the reply; collect captures/logs at server-side hops, ISPs, firewalls, and routers along the return path. If a return router picked the wrong default gateway, that hypothesis must be proven with routes/captures at that hop.

**Verification:** after remediating the proven cause, re-run the same flow; verify SYN-ACK arrives at NAT outside, translates back to client, and TCP/TLS/HTTP complete from the originally failing source.

### Case B — Two Firewalls Without State Synchronization

**Hypothetical context:** a datacenter network uses firewalls A and B. After a failover, requests traverse A while responses route back through B. IP routes all exist; TCP still times out.

**Evidence:**

1. Firewall A logs receiving SYN and creating connection state.
2. Server capture receives SYN and emits SYN-ACK.
3. Firewall B logs dropping SYN-ACK due to missing state/flow (exact wording varies by vendor).
4. Client receives no SYN-ACK; original and translated IPs/ports are matched to rule out mis-correlated connections.

**Conclusion:** the return path passes through a firewall lacking required state. Inspect HA/state-sync design, policy routing, and device symmetry requirements. Remediation depends on architecture and must follow change management with rollback. Do not add broad “allow any” rules to paper over the issue.

**Verification:** post-fix, both forward and return directions pass under policy; state logs, dual-sided captures, and HTTPS transactions confirm; re-test during failover, not solely in steady state.

### Case C — TCP Handshakes Cleanly, Large Responses Hang Over VPN

**Hypothetical context:** over a site-to-site VPN, `/health` returns 200 while downloading large reports hangs. TCP handshakes and initial TLS usually succeed.

**Evidence to gather:**

1. Record request/response sizes and success rate by payload size.
2. Capture before and after the tunnel, separating outer and inner packets.
3. Compare large packets, MSS, TCP retransmissions, and PMTU-related ICMP; inspect forward/return paths and per-interface MTUs.
4. Check gateway/proxy/server logs to verify whether the backend emitted the response or timed out processing.

**Provisional conclusion:** signs correlate with packet size and the tunnel path, **not yet sufficient to confirm PMTU** without seeing dropped packets or blocked ICMP notices. Only if measurements confirm PMTU/MSS is the cause should you adjust the appropriate point and re-test from the client.

**Verification:** both small requests and large downloads work over the same VPN and previously failing path; abnormal retransmissions, timeouts, and matching app errors cease.

## 9. Operational Questions When Data Is Unclear

When you only have logs from one side, use these questions to request exact evidence:

1. **“Which packet?”** SYN, SYN-ACK, ACK, TLS record, HTTP payload, or ICMP error? Each packet travels a different direction.
2. **“What are source and destination at that exact measurement point?”** NAT, load balancers, proxies, or tunnels rewrite addresses/ports. Do not read only the user’s original IP.
3. **“Where were packets seen entering and leaving?”** A PCAP at server ingress does not prove replies exited the right interface.
4. **“Is this the exact same session?”** Match translated 5-tuples, seq/ack, timestamps, and NAT mappings. Retries may open new sessions with new source ports.
5. **“Which route was actually chosen?”** Check `ip route get`, rules/VRFs, gateway policies, and post-failover flows; do not check only the default route.
6. **“Which devices require bidirectional state?”** Stateful firewalls, SNAT, load balancers, and conntrack create state dependencies.
7. **“Is the capture data trustworthy?”** Verify interface, filter, timing, capture drops, and clock sync; understand limits of SPAN or cloud flow logs.
8. **“Did we separate network from service?”** Healthy TCP/TLS can still time out in upstream/database calls; HTTP 503 can come from application or gateway.

Never alter configuration merely because traceroute shows a “missing hop”; change settings only when a hypothesis makes clear predictions backed by correlated logs/captures from relevant points.

## 10. Incident Record and Post-Fix Verification Template

~~~text
Incident ID:
Start/end time, timezone:
Symptoms and user/site scope:
Endpoint, protocol/IP version, and timeout duration:
Client IP/port before NAT:
Observed IP/port outside NAT or proxy:
Actual target IP/port on server:
Involved intermediaries, tunnels, VIPs, VRFs:

FORWARD PATH:
- Which request packets were sent by client (timestamp, 5-tuple)?
- Where was the request packet last seen?
- Verified outbound route/policy/NAT state:
- Which points lack captures or logs:

RETURN PATH:
- Did server/proxy generate response packets? Evidence:
- Where was the response packet last seen?
- Return route/policy/firewall state/NAT mapping:
- Which points lack captures or logs:

HYPOTHESIS / TEST:
- Possible cause:
- Prediction if hypothesis is true:
- Control test and result:
- Conclusions still uncertain:

REMEDIATION / VERIFICATION:
- Change made and rollback plan:
- Re-measured with same source/dest/IP version, load, and endpoint:
- Are both request and response seen at both ends?
- Did TCP, TLS, HTTP, and user action complete?
- Tested after failover/peak/cycle that originally triggered the fault:
~~~

A good report states the exact level of evidence. For example: **“SYN reached the server and SYN-ACK left the server at 10:12:05 UTC, yet SYN-ACK was not seen at the branch NAT outside interface in the same session; checking return-path routing and firewalls.”** This identifies the gap to investigate without prematurely blaming an unobserved device.

## 11. Practice Exercises with Suggested Answers

**Exercise 1.** Client sees SYN sent to `203.0.113.80:443` without SYN-ACK. Server sees both SYN and SYN-ACK on the service interface. What is the strongest conclusion you can state?

*Suggested answer:* Forward path of SYN to the server and server emission of SYN-ACK are evidenced. SYN-ACK did not reach the client observation point; isolate return-path hops, NAT, and firewall state. You cannot yet assert NAT dropped the packet without captures or logs at NAT.

**Exercise 2.** A user at `10.10.1.25` accesses the server via SNAT `198.51.100.25`. An engineer runs traceroute from the server to `10.10.1.25` and sees it fail. Does that confirm the HTTPS connection’s return path is broken?

*Suggested answer:* No. The server receives the post-SNAT source IP `198.51.100.25`, so real TCP replies route toward the translated IP/port. Traceroute to the private IP does not reflect that flow; even traceroute to the public NAT IP is only an independent probe. Inspect NAT mappings and actual SYN-ACK packets across observation points.

**Exercise 3.** Firewall A sees outbound SYN; firewall B sees return SYN-ACK and logs a “no session” drop. Must you force both directions onto the same path in every architecture?

*Suggested answer:* No. Asymmetric paths can be valid, though the device in the example requires state that B lacks. Verify policies, HA/state synchronization design, and routing before proposing an appropriate fix. The “no session” evidence on B is far more central than a blanket assumption that networks always require symmetry.

**Exercise 4.** TCP handshake succeeds and TLS handshake with small data succeeds, yet large HTTP responses hang over VPN. Propose three pieces of evidence to collect.

*Suggested answer:* (1) Dual-sided packet captures and both sides of the tunnel looking for large packets, retransmissions, MSS/MTU, and PMTU ICMP; (2) gateway/proxy/backend logs to see whether the response was emitted or still processing; (3) payload-size comparison with the same source/dest/tunnel, followed by inspecting relevant routes and MTU/MSS config. Do not rush to change MTU from the symptom alone.

**Exercise 5.** A Linux machine has `rp_filter=1` on the SYN-receiving interface while the best route back to the source IP exits another interface. Why might the server fail to send SYN-ACK even though `tcpdump` sees SYN arriving at the NIC?

*Suggested answer:* Strict reverse-path filtering can drop IPv4 packets **on ingress** when the reverse route to the source IP does not match the receiving interface. Cross-check effective config values, routes/policies, logs/counters, and captures on the exact interface. Never default to changing `rp_filter` before confirming security requirements and routing topology.

## Summary of Fault-Isolation Thinking

A network session can involve multiple transmissions and differing replies; each packet takes **its own path**, shaped by routing, policies, address translation, firewall state, and proxy devices. A reliable investigation approach is:

- Pick **one concrete failing session** with exact timestamps and real address/port pairs.
- Trace requests from client to server, then trace replies from server back to client as **two independent checks**.
- Identify the **last point still seeing the packet** and **first point no longer seeing it**, verifying capture limits before blaming the middle segment.
- Verify causes via routes/state/logs/captures, remediate under control, and re-measure **TCP, TLS, HTTP, and user experience**.

The goal is not finding a neat-looking traceroute output, but explaining **which packet went where, which packet returned via where, which device processed it, and what evidence proves connectivity is truly restored**.
