# Evaluating Asymmetric Routing and Return Paths Through Different Devices

An internal application initiates a TCP connection to a server: the server sees the `SYN` packet, but the client never receives `SYN-ACK` and the connection times out. Outbound checks show every router has valid routes and active interfaces. One possible cause is that **return packets took a different path through a firewall that lacks session state**, causing them to be dropped. However, **asymmetric routing by itself is not a failure**: in IP networks, forward and return paths are not required to match, and many networks operate asymmetrically without issue.

This lesson belongs to the **Routing** chapter of the **NETWORK_TROUBLESHOOTING** module. It teaches how to evaluate *asymmetric routing* by identifying both actual flows, reading routes and routing policies, performing controlled TCP/ICMP measurements, and analyzing packets and logs at each observation point. The goal is to locate exactly where packets are dropped or rejected, rather than arbitrarily changing metrics, disabling firewalls, or forcing both directions through the same gateway.

## 1. What Is Asymmetric Routing?

*Asymmetric routing* occurs when packets for a single transaction travel from **A → B** across a different set of devices or paths than packets from **B → A**. The two paths may differ along a single segment or entirely. The Internet, multi-ISP WANs, ECMP networks, policy-based routing, VPNs, load balancers, and router/firewall clusters can all produce this behavior.

Illustrative example:

~~~mermaid
flowchart LR
    C["Client\n10.10.10.50"] -->|"1. SYN A → B"| FA["Firewall A"]
    FA -->|"2. SYN"| S["Server\n10.30.40.20:443"]
    S -->|"3. SYN-ACK B → A"| FB["Firewall B"]
    FB -->|"4. Reply if allowed"| C
~~~

In the diagram, the outbound path from client to server passes through **Firewall A**, while the return path passes through **Firewall B**. If both devices only perform IP forwarding/stateless filtering and have valid routes, the design can work fine. If Firewall B only permits packets belonging to sessions it tracks, yet the initial `SYN` passed only through Firewall A and the two firewalls do not synchronize state, Firewall B **may** drop `SYN-ACK` because it does not recognize the session.

Separate three questions:

1. **Is there actually asymmetry?** Prove that the forward and return paths of the **same flow** differ using routes, captures, or logs at the exact timestamp.
2. **Is the asymmetry causing the failure?** Identify which device needs to see both directions, or whether there are return-path, NAT, ACL, or reverse-path filtering constraints.
3. **Where are packets being dropped?** Point to evidence of packets entering a device without exiting, or a matching drop/deny log, rather than concluding from a single traceroute.

### Asymmetry vs. Missing Return Route

| Condition | Description | Observable Consequence |
| --- | --- | --- |
| **Different but valid forward and return paths** | A → B via R1, B → A via R2; routers/firewalls support the design | Transaction completes normally |
| **Missing return route** | Server or server-side router has no route to the client's source address | Reply cannot be sent or enters the wrong default route |
| **Return route exists but is filtered** | Reply traverses a stateful firewall without state, ACL, uRPF/`rp_filter`, or disallowing policy | Packet is dropped/rejected before reaching client |
| **NAT incompatible with return path** | Outbound traverses an SNAT device; return arrives at a different device lacking the mapping | Session can fail even though original destination IP was right |
| **Per-flow asymmetry** | ECMP/PBR/multi-WAN sends different 5-tuple flows over different next hops | Hard-to-reproduce failure; only some connections or sources/ports affected |

Do not use the phrase "asymmetric routing broke it" without identifying the **specific mechanism** dropping packets.

## 2. Both Directions Must Be Evaluated Separately

A TCP session from client `10.10.10.50:51432` to server `10.30.40.20:443` can be identified initially via its **5-tuple**:

~~~text
Protocol: TCP
Forward:   src=10.10.10.50:51432  dst=10.30.40.20:443
Return:    src=10.30.40.20:443   dst=10.10.10.50:51432
~~~

If NAT or a proxy is involved, addresses/ports at some points will differ; correlate NAT translation tables, logs, or request IDs to match both directions accurately.

~~~mermaid
flowchart TD
    A["Record source/dest IP, port, protocol, timestamp"] --> B["Forward path: A → B"]
    A --> C["Return path: B → A"]
    B --> D["Confirm next hop, interface, and traversed devices"]
    C --> E["Confirm next hop, interface, and traversed devices"]
    D --> F["Correlate both paths + firewall/NAT state"]
    E --> F
    F --> G["Find where drop occurs or packets fail to return"]
~~~

**Path selection is a per-hop decision**, not a single property of the client. The second router may have different routes or policies than the first. When evaluating the server's reply, look up routes **on the server and each return-path gateway** toward the source IP the server **actually sees**, which is not necessarily the client's original pre-NAT IP.

### Session Tracking Table

| Observation Point | Outbound SYN | Return SYN-ACK | What Can Be Inferred |
| --- | --- | --- | --- |
| Client | Sends SYN | Does not see SYN-ACK | Connection incomplete at client; drop point not yet identified |
| Firewall A | Sees SYN in and out | May not see SYN-ACK | Forward path traverses A; does not prove return dropped |
| Server | Sees SYN arrive and sends SYN-ACK | N/A at same point | Server received TCP open request and attempted to reply |
| Firewall B | May not see SYN | Sees SYN-ACK arrive; logs `invalid-state/drop` | Evidence reply traverses B and may be blocked by stateful policy |
| Client after controlled fix | Sends SYN | Sees SYN-ACK and sends ACK | TCP handshake completes; still need to verify TLS/HTTP |

The table above is a **hypothetical scenario**, not the default behavior of every firewall. Some devices allow asymmetric flows by policy, share state between HA nodes, or process return traffic at another layer. Always read the actual logs and operational documentation for your platform.

## 3. Why Do Devices Handle Asymmetry Differently?

### 3.1. Pure Routers and Stateless ACLs

An IP-routing router usually picks the next hop from the routing table at the moment a packet passes through. It does not need to see both directions of a TCP session to forward a valid packet. Static ACLs can evaluate IP, port, or protocol; if policy allows both forward and return traffic, asymmetric paths work properly.

However, an ACL allowing client TCP SYN while forgetting return packets, or an unsuitable anti-spoofing policy on an interface, can still cause failures. Thus **stateless does not automatically mean always permitted**.

### 3.2. Stateful Firewalls and Connection Tracking

Stateful firewalls typically track TCP/UDP sessions by address, port, state, and timeout. A device seeing only `SYN-ACK` for a session whose `SYN` went through a different device may judge the packet invalid. Symptoms may appear as logs like `out-of-state`, `invalid connection`, `no session`, `TCP state violation`, or vendor-specific codes.

With HA firewall clusters, distinguish **state synchronization**, **session ownership**, **dataplane paths**, and failover modes. Having state sync does not guarantee all asymmetric forwarding patterns are supported: node-selection hashing, NAT, zones, software versions, and policies still matter.

### 3.3. NAT Changes Addresses on the Return Path

Suppose internal client `10.10.10.50` connects to a public service via Firewall A:

~~~text
Client 10.10.10.50:51432
       |
       v
Firewall A SNAT: 198.51.100.17:62000  ---> Internet server 203.0.113.20:443
                                               |
                                               v
                                    SYN-ACK sent to 198.51.100.17:62000
                                               |
                                               v
                              Return path may hit Firewall B
~~~

`198.51.100.0/24` and `203.0.113.0/24` are documentation ranges. If Firewall B receives the reply without knowing the `198.51.100.17:62000 ↔ 10.10.10.50:51432` mapping, it may not know which client to forward to, or drop it due to policy/state. If gateways use floating/clustered public IPs, verify the actual HA/NAT architecture before concluding.

**Key question:** what source address does the server see **post-NAT**, and through which device does the route to that address direct return packets? A client-side `ip route get` for the public IP cannot answer the post-SNAT return path question.

### 3.4. Reverse Path Forwarding (RPF)

Reverse path checks can drop a packet if the ingress interface does not match the route back to the **packet's source IP**:

- **Strict RPF:** usually requires the best route back to the source to exit the exact same interface the packet arrived on. In multi-path asymmetric networks, this can drop even legitimate packets.
- **Loose RPF:** usually only requires the source IP to be reachable via some valid route, not necessarily the same interface. Actual policies may add further conditions.
- **No RPF at that hop:** asymmetry may pass if no other policies block it.

On Linux, `rp_filter` is an **IPv4** feature. Typical values: `0` disabled, `1` strict, `2` loose; effective config must consider both `all` and per-interface values per kernel behavior (typically taking the maximum). Do not extrapolate this logic to IPv6 without verifying its corresponding mechanism/policy. Never change `rp_filter` for a "quick test" on live systems: gather evidence that packets are dropped by reverse-path checks and assess source-spoofing impact first.

### 3.5. Load Balancers and Direct Server Return (DSR)

Some load-balancing architectures intentionally route **requests through the load balancer while server replies go directly to the client**. This is Direct Server Return or similar forwarding models. Asymmetry is **by design** here, provided addressing, NAT, ARP, routing, and firewalls are configured properly. Never force replies back through the load balancer simply because the two directions differ.

## 4. Common Causes of Asymmetric Paths

| Mechanism | How Paths Diverge | What to Check |
| --- | --- | --- |
| **Two default gateways / multi-uplink** | Outbound chooses WAN A; remote network prefers WAN B for return | Both sides' default routes, metrics, PBR, ISP state |
| **Policy-based routing (PBR)** | Source, DSCP, interface, port, or mark forces a custom table/next hop | Rules/policies, evaluation order, log hit counters |
| **ECMP** | Multiple equal-cost next hops; individual flows hash to different paths | Hash inputs, 5-tuple, next hops, route convergence events |
| **OSPF/IS-IS/BGP** | Each direction has different routing tables, advertisement policies, and path selection | Prefixes, next hops, route preferences, AS-paths, convergence events |
| **VPN / split tunnel / SD-WAN** | One direction uses a tunnel; the other uses Internet/MPLS or another tunnel | Selectors, overlay/underlay, routes, NAT, policies |
| **Multi-NIC host/server** | Server receives on NIC A but replies via default route on NIC B | Server routing table, source address, policy, socket |
| **Firewall HA or multiple zones** | Outbound and return enter different cluster members/zones | State sync, NAT ownership, zone policies, drop logs |
| **Load balancer / DSR** | Requests arrive via LB; replies may return directly | DSR design, VIP, ARP, security policies |

Multiple mechanisms can coexist. For example, ECMP sends SYN to Firewall A while policy-based routing on the server sends SYN-ACK back via Firewall B. To prove it, inspect the **exact flow** (same IP/port/protocol) at the same timestamp, as hashes, routes, and connection state can change.

## 5. Before Running Commands: Collecting Failing Session Context

Record these minimum facts:

1. **Actual source and destination:** pre-NAT and post-NAT IP:port if applicable, protocol TCP/UDP/ICMP; URL/hostname is only an input and does not replace the actual post-DNS IP.
2. **Caller context:** physical host, container, pod, VPN, VRF/network namespace, and interface. The host's routing table may differ from the application's inside a container.
3. **Time window:** timestamps with timezones from client, gateway, firewall, and server; check clock skew before correlating logs.
4. **Original symptom:** TCP timeout, RST, ICMP unreachable, TLS error, or HTTP 502/504. An HTTP status generated by a gateway does not prove the origin received the request.
5. **Control reference:** a working flow with comparable destination, port, and source; changing source port alters ECMP hashes, so document that variable.

In particular, avoid mixing up **TCP disconnect/failure** with **TLS/HTTP errors**. If the client gets an HTTP response from a server/gateway, some hop already completed a TCP connection; if the client only sends SYN and times out, focus on TCP, routing, and policy before investigating HTTP payloads.

## 6. Checking Outbound and Return Routes on Linux

Operate from the **exact host and network namespace** generating traffic, starting with read-only commands:

~~~bash
# Confirm addresses, interfaces, routes, and rules:
ip -br addr
ip -4 route show
ip -4 rule show
ip -4 route show table all

# Client: expected route to server:
ip -4 route get 10.30.40.20 from 10.10.10.50

# On server: expected route to client (use actual source IP seen on server):
ip -4 route get 10.10.10.50 from 10.30.40.20

# Each host/container may belong to a separate namespace:
readlink /proc/self/ns/net
~~~

Example result on client:

~~~text
10.30.40.20 via 10.10.10.1 dev eth0 src 10.10.10.50
~~~

Example result on server:

~~~text
10.10.10.50 via 10.30.40.2 dev ens192 src 10.30.40.20
~~~

If gateway `10.10.10.1` on the client side leads through Firewall A while `10.30.40.2` on the server side leads through Firewall B, this is a **possible sign** of asymmetry; you must still inspect downstream devices and subsequent hops. These outputs are only **expected routes of a single lookup**, not proof that actual packets traverse those exact hops.

With policy routing, `ip route get` must include relevant parameters such as source, mark, incoming interface, and VRF where applicable and supported. `ip rule` entries can pick a different routing table, while an application binding a source or using a proxy alters the actual source/destination. Always cross-check with sockets and captures.

### Viewing Live Connections on Client/Server

~~~bash
# View TCP sessions and local/peer addresses/ports:
ss -tn

# Include process info if permissions allow:
ss -ntp

# To check which source IP the client uses:
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

`api.example.test` is illustrative; substitute only an authorized service. `ss` lists socket addresses where the command runs, **not post-NAT addresses** on intermediate devices. `curl` may traverse a proxy or use IPv6 if the name has multiple records; read `-v` logs and the actual peer IP rather than guessing from the URL.

### Checking RPF on Linux When Drops Are Suspected

~~~bash
# Read configuration without changing anything:
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter

# Route back to the incoming packet's source IP to compare direction:
ip -4 route get 10.10.10.50
~~~

Replace `eth0` with the actual interface. RPF behavior depends on routes/policies for the packet context plus `all` and interface settings. Without confirming logs or counters, `rp_filter=1` is only a **suspect**, not proof packets were dropped by RPF. On some systems, marks/policies also affect how the reverse path is evaluated.

## 7. Checking on Routers, Firewalls, and Network Devices

### 7.1. Determining the Route to *Source* on Devices Receiving Replies

On applicable Cisco IOS/IOS XE devices, common **read-only** commands include:

~~~text
show ip route 10.30.40.20
show ip route 10.10.10.50
show ip cef 10.10.10.50
show ip cef exact-route 10.30.40.20 10.10.10.50
show interfaces
show logging
~~~

Commands and output vary by platform/version, VRF, and CEF forwarding config; `exact-route` commands simulate per-flow path selection using source/destination and do not exist on all devices. When paths use a **VRF**, specify the right VRF or equivalent command. Check both the forwarding plane and routing control plane in case they fell out of sync during an incident.

On firewalls, inspect the **session table**, **policy deny/drop**, **NAT translations**, **in-out interfaces/zones**, and drop reason counters within your authorized permissions. Exact commands differ greatly across Cisco ASA/FTD, Palo Alto, Fortinet, Juniper, and Linux conntrack/nftables; never blindly apply one vendor's commands to another.

If a Linux firewall uses `conntrack` and you have read permission:

~~~bash
# View tracked TCP flow states (may require root/CAP_NET_ADMIN).
sudo conntrack -L -p tcp

# View OS interface statistics, errors, and drops:
ip -s link show
~~~

Within a conntrack entry, origin and reply directions can carry pre- and post-NAT addresses; read each tuple and timeout accurately instead of just grepping a hostname. **Seeing no session** could mean querying the wrong namespace/zone, expired flow, hardware offload, or another device holding state; it does not prove the firewall dropped the packet.

### 7.2. Do Not Inspect Routing Tables on Just One Device

A systematic approach records:

| Segment | Route to Dest IP (Outbound) | Route to Source IP (Return) | Relevant Firewall/NAT/VRF? |
| --- | --- | --- | --- |
| Client & source gateway | Lookup to `10.30.40.20` | N/A | Default route, policy, VPN |
| Firewall A | Where is SYN forwarded? | Does it see return traffic? | NAT, state table, zone |
| Server & server gateway | Route back to `10.10.10.50` or SNAT IP | Which next hop? | Multi-NIC, host firewall, `rp_filter` |
| Firewall B | Does it receive SYN-ACK? | Can it forward to client? | Stateful deny, NAT translation, RPF |

Reading routing tables **after the incident ends** may not match decisions made during the failure due to BGP/OSPF, route flaps, failover, or policy changes. Record change timestamps and convergence logs rather than assuming the current snapshot reflects the past.

## 8. Traceroute, Ping, and Path Measurement Limits

On Linux, versions of traceroute support TCP probes:

~~~bash
# ICMP only checks echo/reply under current conditions:
ping -c 4 10.30.40.20

# UDP probe (depends on tool and config):
traceroute 10.30.40.20

# TCP probe to the port actually used by the service, if supported:
traceroute -T -p 443 10.30.40.20
~~~

On Windows:

~~~powershell
tracert 10.30.40.20
Test-NetConnection -ComputerName 10.30.40.20 -Port 443 -InformationLevel Detailed
~~~

**Important: traceroute from client to server does not reveal the return path.** Traceroute relies on TTL/hop-limit replies from hops; those ICMP replies themselves may take a different path than service traffic. Traceroute run in reverse from server to client is a measurement **from a different origin** and does not prove the exact path of SYN-ACK if probes have different 5-tuples, policies, NAT, or VRFs.

| Observation | Should Not Infer | How to Increase Confidence |
| --- | --- | --- |
| A hop displays `*` | That hop is dropping application TCP | Router may suppress TTL exceeded; check downstream hops and captures |
| Outbound/return traceroutes differ | Firewall is definitely broken | Check session/NAT/drop logs and actual TCP flows |
| Ping succeeds | TCP 443 and TLS/HTTP both work | Test exact service TCP port and application logs |
| TCP SYN times out | Definitely asymmetric routing | Capture both ends; check listener/ACL/firewall/NAT/routes |
| TCP receives RST | Router is dropping return packets | Identify who sent RST, at which device, and matching policy |

**ECMP hashing** mechanisms often use flow fields like source/destination IP, protocol, and source/destination ports. Ping, traceroute, and HTTPS may follow different paths simply because they are not the same flow. The closer your check matches the **actual 5-tuple**, the more trustworthy the conclusion.

## 9. Packet Capture: Pinpointing the Exact Drop Segment

When authorized and permitted, run bounded captures on the client, server, and relevant firewall/router interfaces. On Linux:

~~~bash
# On client: filter TCP to server, max 60 packets.
sudo tcpdump -ni any -c 60 \
  'host 10.30.40.20 and tcp port 443'

# On server: filter TCP from client, max 60 packets.
sudo tcpdump -ni any -c 60 \
  'host 10.10.10.50 and tcp port 443'

# When the actual interface on Linux is known:
sudo tcpdump -ni eth0 -c 60 \
  'host 10.30.40.20 and tcp port 443'
~~~

If NAT is present, filters on the server/gateway must use the **actual IP at that point**, not mechanically reuse internal IPs. If the flow is UDP, HTTP/3 (QUIC), or another protocol, `tcp port 443` will miss that traffic.

### Evidence Sequence of a TCP Handshake

~~~text
Client            FW-A                 Server              FW-B
  |-- SYN --------->|-- SYN ------------>|                   |
  |                 |                    |-- SYN-ACK -------->|
  |                 |                    |                   |-- DROP? (state)
  |  ... timeout ...|                    |                   |
~~~

This is a hypothetical model for analysis; actual device locations must be confirmed via topology and captures.

- **Client sends SYN, server does not see SYN:** search the client → server segment; do not blame the return path yet.
- **Server sees SYN and sends SYN-ACK, client does not see it:** prioritize checking the server → client segment, return path, NAT, and firewall state.
- **Firewall B sees SYN-ACK arrive with no exit packet, plus a drop log with matching 5-tuple:** strong evidence indicating a block at B.
- **Client receives SYN-ACK and sends ACK yet application fails:** the TCP handshake path worked for that session; investigate TLS, HTTP, MTU/PMTUD, app, or post-handshake data packets.
- **Only large data packets are lost:** could also be MTU/PMTUD, filtered ICMP "fragmentation needed," or transmission errors; asymmetry may relate, but is not the default conclusion.

**Capture limitations:** `-i any` may omit Layer 2 details; NIC offloading, policy routing, netns, tunnels, hardware offload, mirror/SPAN, and filters can hide packets from an observer even though the system still processes them. Capturing pre- and post-NAT at different points also yields different addresses. Always attach **timestamps**, addresses/ports, interface direction, and log state; bound capture duration/volume and protect data that may contain sensitive info.

## 10. Investigating Failures by Cause Category

### 10.1. Stateful Firewall Blocks Out-of-Path Reply

**Scenario:** Outbound traverses FW-A; return traverses FW-B. FW-B logs `SYN-ACK` from `10.30.40.20:443` to `10.10.10.50:51432` as `no-session`.

**Required evidence:** Client sees SYN, server sees SYN and sends SYN-ACK, FW-B sees the return packet with a drop log. Check A/B session tables and vendor-specific state/cluster sync mechanisms. If the devices do not share state by design, routes/policies must be adjusted **with approval** so traffic traverses the right device, or use an officially vendor-supported asymmetry feature; never arbitrarily disable TCP state checks.

### 10.2. Multi-NIC Server Replies via Different Gateway

**Scenario:** Server receives packets on `ens160`, but has a preferred default route on `ens192`. Replies go to a client network lacking a specific route; `ip route get <client-IP> from <server-IP>` picks the next hop on `ens192`.

**Checks:** IPs/prefixes on both interfaces, `ip rule`, routing tables, whether the app binds sockets, VRF, and captures on both ports. A default route used for Internet egress may not be right for replying to internal networks; specific routes or source-based policies may be needed **per design**, but never edit hastily without knowing the peer path.

### 10.3. Multi-WAN with SNAT and Mismatched Internet Return Path

**Scenario:** Traffic exiting WAN-A is SNATed to a public address managed by device A; return traffic to that address arrives at device B, which lacks a valid session or NAT mapping.

**Checks:** Actual SNAT IP/port, BGP/routes advertising the public IP, NAT table, and session ownership. Distinguish packets dropped due to a **missing mapping** from losing Internet routing before reaching the device. Forcing BGP advertisements or switching gateways can affect many sessions and must follow approved change processes.

### 10.4. ECMP: Only a Fraction of Connections Fail

**Scenario:** Same source/destination IP, yet some TCP connections with different source ports succeed while others time out, consistent with ECMP picking two paths. One path hits a firewall holding valid state; the other hits a device lacking state or with a faulty interface.

**Checks:** Record **5-tuples** for working and failing flows; correlate flow-based hashes and next hops on supporting routers; inspect per-path logs/counters. You cannot prove ECMP solely because retries succeed, as networks or applications can also change over time.

### 10.5. RPF/Anti-Spoofing Suspects Valid Packets

**Scenario:** Packets from `10.10.10.50` enter interface X on a Linux gateway, yet reverse lookup to `10.10.10.50` chooses interface Y; interface X has strict `rp_filter`.

**Checks:** Effective config, routes/rules, captures before the enforcement point, and RPF drop metrics/logs if available. If the design accepts asymmetry, choose an RPF/policy solution matching source-spoofing requirements. Never label every packet loss as RPF just because outbound and return paths differ.

## 11. Diagnostic Workflow from Symptom to Cause

~~~mermaid
flowchart TD
    A["Record flow 5-tuple, timestamp, source & dest networks"] --> B{"Did request reach server?"}
    B -- "No" --> C["Follow outbound: route, PBR/ECMP, firewall, NAT, ACL"]
    B -- "Yes" --> D{"Did server emit reply with right src/dst?"}
    D -- "No" --> E["Check listener, host firewall, TCP state, app & server routes"]
    D -- "Yes" --> F{"Did client receive reply?"}
    F -- "Yes" --> G["Check handshake, TLS, HTTP, and post-connect faults"]
    F -- "No" --> H["Follow return: next hop, stateful FW, NAT, RPF, route/ACL"]
    H --> I{"Drop/log matching flow seen on a device?"}
    I -- "Yes" --> J["Isolate mechanism and compare with design"]
    I -- "No" --> K["Add authorized capture/log points to narrow drop segment"]
    C --> K
    E --> K
    J --> L["Verify after controlled change"]
~~~

Concrete workflow:

1. **Reproduce an authorized test flow** and record timestamp, 5-tuple, and pre-/post-NAT IPs if applicable.
2. **Verify outbound direction** across client, gateway, firewall, and server. If the server does not receive SYN, you cannot assert the fault is on the return path.
3. **Verify the server emits a reply** and which source IP, interface, and next hop the server selects.
4. **Trace the reply across return-path hops**, especially devices that did not see the outbound path, logging session/NAT/ACL/RPF events.
5. **Read routes and policies at the right place and time**, including VRF, PBR, ECMP, VPN, and failover route changes.
6. **Distinguish asymmetry from the drop cause** before proposing changes. Review security policies and HA design; avoid weakening firewalls just to test.
7. **Verify after remediation** with the exact flow/application, TCP handshake, TLS/HTTP, zero drop logs, and regression tests from other sources.

## 12. Practice Exercises and Solutions

| Case | Facts | Conclusion and Next Measurement |
| --- | --- | --- |
| **1** | Client sends SYN; server receives SYN and sends SYN-ACK; FW-B logs `invalid-state` for SYN-ACK; FW-A has outbound session | Strong evidence of return path hitting a firewall without state. Confirm topology/session sync/NAT, then propose design-aligned fix |
| **2** | Traceroutes from client and server show different routers; HTTPS still returns HTTP 200 | Signs of asymmetric probe paths; **no error present**. Do not change routes just because traceroutes differ |
| **3** | On a dual-NIC server, `ip route get` back to client IP picks a different gateway than the interface receiving SYN | Possible asymmetric return. Verify capture of actual SYN-ACK packets, policy, and whether a stateful device sits on the return path |
| **4** | FW-A SNATs client to `198.51.100.17`; server replies to that IP; FW-B lacks NAT mapping | Return path/NAT ownership likely failing sessions. Correlate route to SNAT IP, mappings, and logs on both firewalls |
| **5** | Only certain source ports on TCP/443 fail; router uses ECMP | Suspected 5-tuple next-hop selection. Record working/failing flows, inspect hash/forwarding, and capture both branches |
| **6** | IPv4 strict `rp_filter` enabled on ingress interface; reverse route to source IP exits another interface; no drop logs | RPF risk; **not yet confirmed**. Check effective policy and counters/logs/traces before assigning cause |
| **7** | TCP handshake succeeds; HTTPS hangs loading large pages; bidirectional traceroutes differ | Do not jump to blaming a blocked return path. Check data/ACK packets, PMTUD, MTU/tunnel, TLS, and app |
| **8** | Gateway just failed over; routes are currently symmetric; logs before failover report TCP timeouts | Post-incident snapshot is not representative. Need route/failover history, timestamps, and logs/captures from the failure window |

### Asymmetric Incident Recording Template

~~~text
Time, timezone, and reproduction interval:
Caller context, namespace/VRF/VPN, pre-NAT source IP:
Actual destination IP:port, protocol; DNS answer if started from hostname:
Outbound and return 5-tuples at observation points:
NAT translation / source IP actually seen by server:
Outbound path: each next hop, interface, router/firewall, route/PBR/ECMP:
Return path: each next hop, interface, router/firewall, route/PBR/ECMP:
Firewall session owner, state sync, ACL/RPF/NAT logs and counters:
SYN, SYN-ACK, ACK, or data packet captures, timestamp, location:
What is proven:
Unproven hypotheses:
Approved change, rollback plan, and verification results:
~~~

## 13. Remember

**Asymmetric routing is a path characteristic, not an error by itself.** Failures occur when a component depends on seeing both directions (stateful firewalls, NAT, some anti-spoofing mechanisms) or when proper return routes/policies are missing. Therefore, measure both directions independently, using the **exact source and destination IPs after NAT points**, in the right namespace/VRF, and for the **exact flow and timestamp**.

A reliable sequence is **prove where the request reaches → confirm whether the destination emits a reply → trace the reply across devices → correlate state/NAT/RPF/routes with drop logs → verify after adjustments**. One-way traceroutes, current metrics, or isolated missing-session logs alone are insufficient to conclude. Making configuration changes only after identifying the drop point and mechanism keeps troubleshooting safe and repeatable.
