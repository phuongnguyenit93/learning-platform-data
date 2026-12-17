# Distinguishing an Active Tunnel from an Actually Reachable Destination Network

## Learning Objectives

In the **VPN and Hybrid Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module, a very common scenario is that the cloud console reports **VPN tunnel UP**, the on-premises appliance reports IKE/IPsec connected, and even the BGP neighbor is in `Established` state — yet employee workstations or applications in the data center still **cannot connect** to servers in the cloud network. An ineffective approach is restarting tunnels, changing routes, or opening firewalls broadly. Those changes can mask the cause, drop active connections, and destroy evidence.

An **active tunnel** only describes one or a few components of the connectivity channel having reached a state according to the product's criteria. An **actually reachable destination network** requires multiple conditions simultaneously: traffic is routed into the right tunnel path, falls within valid traffic selectors or IP ranges, is forwarded across the cloud/on-premises network, is permitted across security layers, reaches the right IP/port of the destination process, and **the response can return to the source**. For applications, it must also pass TCP, TLS, HTTP/gRPC, or another protocol.

This lesson helps you separate those layers into concrete checks, collect bounded logs, counters, route tables, and packet captures to **isolate the root cause with evidence**, aligned with the goal of the NETWORK_TROUBLESHOOTING module.

After completing it, you can:

1. Distinguish the states of **IKE_SA**, **IPsec/CHILD_SA**, **DPD/keepalive**, **BGP session**, **routes installed in the FIB**, and **an application path actually succeeding**.
2. Draw the path **source → LAN/on-prem router → VPN gateway → encrypted transport → cloud gateway → VPC/VNet route → destination**, together with the **return path**.
3. Analyze route-based VPN/VTI/XFRM interfaces and policy-based VPN/traffic selectors without misapplying another product's model.
4. Check BGP advertised/received/accepted/best routes, static routes, longest-prefix match, ECMP, and tunnel failover.
5. Detect overlapping CIDRs, NAT/SNAT, asymmetric routing, stateful security rules, stateless subnet ACLs, and guest firewalls.
6. Distinguish **failed ICMP ping** from real TCP/443, TLS, and HTTP; avoid treating a hidden traceroute as proof of a broken tunnel.
7. Read tunnel TX/RX counters, IKE logs, BGP logs, VPC/VNet flow logs, and PCAPs from the **correct measurement point**.
8. Identify PMTU/MTU, IPsec overhead, DF, ICMP Packet Too Big, and the symptom where small handshakes succeed but large payloads stall.
9. Use **read-only/low-impact** commands while protecting configurations, pre-shared keys, certificates/private keys, IP topology, and user data.
10. Write an incident report separating **Observed (measured)**, **Configured (declared)**, and **Hypothesis (needs verification)**, proposing changes only with a baseline, approval, and rollback.

> **Core Principle:** `UP` is a label for **one component**, not an end-to-end certification. A tunnel UP and BGP Established can still coexist with **no route to the destination subnet**, a prefix filtered by policy, one-way-only transmission, incorrect NAT, a blocked TCP port, or an application not listening.

## 1. Two Different Questions: Is the VPN Channel Alive and Is the Service Usable?

Ask two independent questions:

**Question A — In what sense is the tunnel active?** Can the IKE peers exchange messages? Is the IKE_SA still valid? Is the IPsec CHILD_SA installed? Are there data-plane encapsulation/decapsulation counters? Do DPD/keepalives respond? Is the public Internet path to the peer intact? Is the BGP TCP session Established? Each answer belongs to a different layer.

**Question B — Does the actual application traffic reach the right destination and receive a response?** What is the actual source IP/port? What is the destination IP/port after DNS and NAT? Which tunnel does routing select? Which traffic selector/policy covers the packet? Do the firewall/cloud SG/ACL permit both appropriate directions? Does the server have a listener? Does SYN-ACK/TLS/HTTP response make it back to the client?

### 1.1. Evidence Table Not to Conflate

| Observation | What it proves within a narrow scope | What it does **not** prove |
| --- | --- | --- |
| Cloud console `Tunnel UP` | Health status according to the cloud VPN service at the update timestamp | That the application route is selected and the backend is reachable |
| IKE_SA `ESTABLISHED` | Peers have negotiated the IKE control channel | CHILD_SA, correct traffic selectors, or data packets reaching the server |
| CHILD_SA `INSTALLED` | An IPsec SA serving one direction/selector set is installed according to the system | That real traffic is matching, routing is right, and the return path works |
| DPD responds | VPN peer responds to liveness probes | That an IP in a subnet behind the gateway is reachable |
| BGP `Established` | TCP/BGP session and FSM are active | That the target prefix is advertised, accepted, selected, and installed into the FIB |
| Tunnel encrypted TX increases | Traffic passed the outbound counter per provider/device | That the remote side decapsulated and forwarded it to the server |
| Tunnel RX increases | Traffic received at the inspected inbound counter | That it is the reply for the right flow or that the app returned success |
| VPC/VNet flow log `ACCEPT` | Flow was logged as permitted at that specific scope | That TCP/TLS/HTTP succeeded across every hop |
| Client sees SYN-ACK | A reply packet reached the client capture point for that connection | That TLS/HTTP/gRPC succeeded |
| Client HTTP 200 on the right request | One specific application test succeeded | That all prefixes/ports/endpoints or times are healthy |

### 1.2. The Word “Up” Must Be Read with Source and Timestamp

A gateway might display a tunnel as `UP` based on IKE liveness, BGP state, or product health. At the same time, the remote device might call phase 1 up while CHILD_SA is rekeying or the data-plane path is broken. Always record **the provider, VPN type, tunnel name, nature of the health metric, UTC timestamp, and where it was read**; do not substitute a dashboard screenshot from T+10 minutes for the state at T0.

## 2. Hybrid Diagram: Looking at Both Directions Completely

Hypothetical example: office network `10.20.0.0/16`, cloud application subnet `10.80.0.0/16`, source server `10.20.1.10`, destination `10.80.2.20:443`.

~~~text
                  ON-PREMISES                               CLOUD
   +-------------------------+                    +-------------------------+
   | Client 10.20.1.10       |                    | App 10.80.2.20:443      |
   | DNS / TCP / TLS / HTTP  |                    | Listener + guest FW     |
   +------------+------------+                    +-------------^-----------+
                |                                               |
                v                                               |
   LAN ACL / host route / FW                        VPC/VNet route table
                |                                               ^
                v                                               |
   On-prem VPN gateway  == encrypted transit ==  Cloud VPN gateway
   (IKE/IPsec + BGP)        public Internet     (IKE/IPsec + BGP)
                |                                               |
         Public peer A                                    Public peer B

   REQUEST: 10.20.1.10:ephemeral -> 10.80.2.20:443
   REPLY:   10.80.2.20:443      -> 10.20.1.10:ephemeral
~~~

This is a **logical** diagram. The cloud gateway may sit behind an attachment/transit hub, a dedicated VPN concentrator, a route-based endpoint, or NAT in front of a firewall. In a real environment, you must draw **VPC/VNet/subnet route tables, transit attachments, on-prem VRFs, policy routing, firewall zones, and NAT** according to the actual topology; do not assume every cloud has exactly one gateway and one route table.

### 2.1. Hops Before Entering the Tunnel Can Also Fail

If the source server has a host route pointing to the wrong default gateway, or the on-prem router lacks a route to `10.80.0.0/16`, the SYN may **never reach the VPN gateway**, even while the tunnel is UP. Tunnel counters not incrementing for that flow is a sign to examine **the path from source to gateway**, though you still must know whether the counter reflects the right selector/SA group.

### 2.2. Many Hops Remain After Exiting the Tunnel

The cloud VPN gateway decapsulating traffic does not mean the destination server NIC receives it. Route propagation into the subnet route table may be missing, the transit route table may have a blackhole, a security group may block it, a network ACL may deny it, a private load balancer may select a different backend, or the OS firewall may block it.

### 2.3. The Return Path Is an Independent Path That Must Be Drawn

A SYN may reach the destination while the SYN-ACK leaves via another default route, gets blocked on an ephemeral port by a stateless ACL, hits an unmatched NAT state, or the cloud subnet lacks a route back to `10.20.0.0/16`. Looking only at the request direction and concluding “the tunnel is healthy” can make you miss the real cause.

## 3. IPsec: IKE_SA, CHILD_SA, ESP, and DPD Are Not One State

In typical IKEv2-style IPsec:

~~~text
IKEv2 negotiation
  IKE_SA_INIT / IKE_AUTH
        |
        v
  IKE_SA established   (control/security association)
        |
        +--- CHILD_SA installed (ESP transport for protected traffic)
                   |
                   +--- traffic selectors / algorithms / lifetimes
                   |
                   v
             Encapsulate -> encrypted transport -> decapsulate
~~~

An implementation may display `Phase 1`/`Phase 2` using familiar naming, but with IKEv2 you must distinguish **IKE SA and CHILD SA**. IKEv1 has different procedures/terms; avoid reading both identically.

### 3.1. IKE_SA Established Is Only the First Step

If IKE_SA is established but **CHILD_SA is absent** or has different selectors, there is no suitable IPsec data path for `10.20.1.10 → 10.80.2.20`. Symptoms may be timeouts, zero encrypted bytes for the flow, traffic selector negotiation failures, or policy mismatch.

### 3.2. IPsec Has Two SA Directions and Corresponding Counters

In many displays, inbound/outbound SAs, SPIs, bytes/packets, and replay/drop counters are distinct. **Encrypted TX increasing while RX does not** may suggest missing return traffic or that the peer is not sending, but does not by itself prove an Internet drop. You must distinguish counters **by which tunnel, which SA, and which direction**, whether background/keepalive traffic is present, before and after a controlled probe.

### 3.3. DPD/Keepalive Proves Peer Liveness, Not Subnet Liveness

DPD (Dead Peer Detection) confirms the liveness of the **VPN peer**, not by pinging individual servers in the network behind it. NAT keepalives help keep a UDP/NAT-T mapping open, and likewise do not prove Service/TCP reachability. A tunnel can stay up and report peer alive while the route to the subnet is withdrawn or the backend is dead.

### 3.4. IKE, ESP, and NAT Traversal Seen at the Outer Layer

Common transports:

| Function | Common form | Note |
| --- | --- | --- |
| IKE | UDP/500 | May switch to UDP/4500 under NAT-T |
| NAT Traversal | UDP/4500 | May carry IKE and ESP-in-UDP |
| Native ESP | IP protocol 50 | **Not TCP/UDP port 50** |
| AH | IP protocol 51, rarely used in common VPN deployments | Do not assume default support |
| Inner application | TCP/443, ICMP, UDP/53... | Encrypted over outer IPsec transit |

A packet capture **on the public WAN before/after IPsec encapsulation** usually sees outer peer addresses and ESP/UDP4500, and **cannot read the inner TCP destination/HTTP payload**. Capturing **on the LAN/private interface after decapsulation** can show the inner IP tuple if permitted.

### 3.5. Rekeying and SA Lifetimes Cause Intermittent Failures

IKE_SA/CHILD_SA have lifetimes, rekey, and rotate SPIs. If errors only occur at regular intervals or after failover, inspect **rekey overlap, lifetimes, proposed algorithms, NAT state, DPD, clocks, replay counters, and peer logs**. Do not treat a single `UP` check between two rekeys as proof the tunnel was never interrupted.

## 4. Route-Based VPN vs. Policy-Based VPN: Where Are Protected Packets Selected?

### 4.1. Route-Based VPN

Route-based VPNs typically use a **virtual tunnel interface (VTI), XFRM interface, or route association mechanism** to steer packets into the tunnel based on routing/policy routing. IPsec traffic selectors in some designs can be broad (for example `0.0.0.0/0`), while **route tables** decide which traffic enters the interface. However, implementation details depend on the device/cloud.

~~~text
Source 10.20.1.10
     |
     v
Route lookup: 10.80.2.20 -> tunnel interface vti0
     |
     v
IPsec SA/selectors match -> encrypted outer peer
     |
     v
Cloud gateway -> subnet route -> 10.80.2.20
~~~

A tunnel interface being `UP` does not prove the route `10.80.0.0/16` points to it. If a longer route `10.80.2.0/24` points elsewhere, **longest-prefix match** can pull traffic outside the tunnel.

### 4.2. Policy-Based VPN

Policy-based VPN selects traffic via an **encryption domain/traffic selectors** matching source/destination prefixes/protocol and possibly ports depending on implementation. If a test connection from `10.20.1.10` to `10.80.2.20` does not fall under an actual selector pair, an existing CHILD_SA for other prefixes **will not allow that flow to pass**.

Example for logical reading only:

~~~text
Valid CHILD_SA selectors:
  local  10.20.0.0/16
  remote 10.80.0.0/16

Flow A: 10.20.1.10 -> 10.80.2.20    match
Flow B: 10.30.1.10 -> 10.80.2.20    no match
~~~

Do not modify selectors or open `0.0.0.0/0` without authorization; such a change can pull unintended traffic into the tunnel, causing asymmetry and security impact.

### 4.3. Distinguishing Selectors from Firewall Rules

A packet can **match an IPsec selector** yet be denied by the LAN firewall before entering the gateway or denied by a cloud security group after decapsulation. Conversely, a firewall allow still cannot encrypt a packet that **does not match the selector**. These are two completely separate sets of checks.

### 4.4. Do Not Mix Route-Based IPsec with WireGuard AllowedIPs

With WireGuard, `AllowedIPs` configuration typically participates in **cryptokey routing** — determining the matching peer and source IP acceptance, which has different semantics from IKE/CHILD_SA traffic selectors. A recent WireGuard handshake and `latest handshake` also **do not prove an application behind the peer is reachable**. Read according to the actual tunnel type deployed; do not apply all IKEv2 commands to WireGuard/OpenVPN/TLS VPN.

## 5. BGP Established Can Still Lack a Route to the Destination Subnet

BGP runs over TCP between peers to exchange reachability information. **BGP neighbor Established** only says the session is up; you still must verify **prefixes advertised, received, accepted, selected as best, installed into routing/FIB, propagated across cloud tables, and actually used by the source subnet**.

~~~text
On-prem routing policy                     Cloud routing policy
  local 10.20.0.0/16                            cloud 10.80.0.0/16
          |                                               |
          v                                               v
     BGP advertised ---> tunnel session ---> BGP received
          |                                               |
     Filter/prefix-list                              Import policy
          |                                               |
     Best-path selection                           Best-path selection
          |                                               |
     FIB/VRF/routing table                        Cloud route propagation
          |                                               |
          +------------ actual IP dataplane ---------------+
~~~

### 5.1. Three Route Tables Should Not Be Merged into One

1. **BGP Adj-RIB-In/Out or received/advertised route view:** what the peer sent/received, before/after filters depending on the CLI.
2. **Local RIB/best route:** which path the router selected after policies, preference/metric/local-pref/AS path?
3. **FIB and cloud subnet/transit route table:** where will a packet from the **exact source/interface/VRF/subnet** actually be forwarded?

BGP receiving `10.80.0.0/16` does not mean the kernel/router uses it if there is a better route, a filter, an invalid next hop, or cloud route propagation is not enabled.

### 5.2. Static VPN and BGP VPN Behave Differently

With **static routes**, there is no BGP session to check; examine static prefixes on both sides, return routes, and priority. With **dynamic BGP**, prefixes can be withdrawn or the best path can change while tunnels remain up. Do not try to troubleshoot BGP when the product/VPN uses static routing.

### 5.3. Longer Routes and Blackholes

If `10.80.0.0/16` goes via VPN while `10.80.2.0/24` points to the wrong transit attachment or a blackhole route, host `10.80.2.20` can be unreachable. Longest-prefix match picks the **longest prefix**, before comparing metrics in many systems. Read the exact routing domain/subnet/VRF, rather than just checking whether the `/16` route exists.

### 5.4. BGP Health Differs from Per-Port Reachability

Even when the route to `10.80.2.0/24` is in the FIB, TCP/443 still depends on cloud SG, guest firewall, app bind, and reply. BGP ping/keepalive may use tunnel/link-local addresses, so it does not prove the destination server's private IP is reachable.

## 6. Return Path, Asymmetric Routing, and NAT

A TCP flow requires both directions:

~~~text
Source socket:
  10.20.1.10:52018 --> 10.80.2.20:443     SYN
                         via Tunnel A
Backend socket:
  10.80.2.20:443 --> 10.20.1.10:52018     SYN-ACK
                         must reach source through valid return path
~~~

If the cloud subnet route only knows the local VPC CIDR and has no route for `10.20.0.0/16` to the VPN/transit gateway, SYN may **reach the server**, while SYN-ACK takes a different Internet default route/wrong attachment or gets dropped. Tunnel A UP does not guarantee the return path.

### 6.1. Asymmetric Routing Is Not Always Broken, but Requires Matching State

Some topologies use two tunnels or ECMP to share load. A SYN packet taking Tunnel A and reply taking Tunnel B **can still be valid** if routing/cryptographic policies and stateful devices allow it, but can be dropped by firewall/NAT state if they only see one direction. Do not claim every asymmetric path is broken; verify actual statefulness and policies.

### 6.2. NAT Can Change Both Selectors and Firewall Matches

For example, on-prem source `10.20.1.10` is SNATed to `172.20.10.10` before IPsec:

~~~text
App view:
  10.20.1.10:52018 -> 10.80.2.20:443

VPN/cloud view:
  172.20.10.10:some-port -> 10.80.2.20:443
~~~

Traffic selectors, BGP return prefixes, security rules, and flow-log filters may need to use the **translated IP/prefix** depending on position. Do not filter only `10.20.1.10` in cloud logs and conclude the flow never arrived.

### 6.3. Overlapping CIDRs in Hybrid Networks

If both on-prem and cloud use `10.0.0.0/16`, a router/client may prefer the local/on-link route for the cloud destination or route advertisements may be blocked due to overlap. The VPN tunnel stays UP. Design options such as **renumbering, non-overlapping prefixes, or controlled NAT** require full impact analysis; do not modify cloud CIDRs/routes haphazardly during an incident.

### 6.4. TTL/Hop Limits and Policy Routing

A host may have different routing tables/VRFs, policy routing by source/marks, or process-bound interfaces. A simple `ip route get` does not always match the path of an application with source binding/VRF/container namespace. Record **exact source IP, netns, and policy routing context**.

## 7. Traffic Selectors, SG/NACL, Guest Firewall, and App Listener

For the application `10.20.1.10 → 10.80.2.20:443` to actually succeed, all of the following conditions may have to be true:

| Layer | Condition to check | Failure example despite tunnel UP |
| --- | --- | --- |
| Source OS/app | Actual destination, source IP, route, proxy | Client uses IPv6/HTTP proxy outside tunnel |
| On-prem LAN | Internal ACL, VRF, firewall zones | Cloud subnet blocked from user VLAN |
| VPN gateway | Traffic selector, SA, route/interface | CHILD_SA covers only another subnet |
| BGP/static | Prefix advertisement, accepted/best/FIB | Cloud route not propagated to subnet |
| Underlay | IKE/ESP/NAT-T transport, fragmentation | ESP blocked or UDP4500 filtered |
| Cloud gateway/transit | Attachment, route table, association | Cloud VPN UP but transit route blackholed |
| Cloud subnet | Forward/return routes | Destination subnet lacks route back to on-prem |
| Cloud SG/NSG | Ingress TCP/443 from actual translated source | SG only allows old CIDR |
| Subnet ACL | Both directions, ephemeral ports if stateless | Reply port 52018 denied |
| Guest OS firewall | Local rule/process/interface | TCP SYN arrives at VM but OS drops it |
| Application | Bind IP:port, protocol, TLS, HTTP | Process listens only on 127.0.0.1 or wrong TLS cert |

### 7.1. Stateful and Stateless Must Be Distinguished by Product

A stateful security group typically allows return traffic according to connection state, whereas a stateless subnet ACL may require separate rules for both directions. Cloud providers have **different semantics and rule evaluation**; do not apply “if one SG accepts, every hop accepts” or mechanically apply AWS rules to Azure/GCP.

### 7.2. ICMP Does Not Represent Every Application

`ping` can fail because ICMP is blocked even while TCP/443 still works. Conversely, a successful ping to the destination server **does not prove port 443 is listening**, the certificate is valid, or the HTTP service is healthy. Every test must match the **protocol and port** of the original symptom.

### 7.3. Not Every Tunnel Carries All Traffic

A site-to-site VPN tunnel might route only private prefixes; `curl` to a cloud service's public hostname may go **directly over the Internet**, succeeding without using the tunnel. To test the VPN, you must know the hostname resolved to the **actual private IP that needs to traverse the tunnel** and have capture/routing proving the right path.

## 8. DNS, Test Source, and Real Destination: Do Not Test the Wrong Path

An application may call `api.internal.example.test`, not an IP directly. **The VPN path is involved only if the address the application actually uses is routed over the VPN**. If split-horizon DNS returns a public address instead of a private one, the client may use the Internet; a good `curl` result does not prove the tunnel carries traffic.

### 8.1. Check in Order: Name → IP → Route → TCP

~~~text
App URL: https://api.internal.example.test:443
        |
        v
Actual DNS record on source machine
  A 10.80.2.20
  AAAA? Present or not?
        |
        v
Source socket: 10.20.1.10:52018 -> 10.80.2.20:443
        |
        v
Local routing/VRF: next hop to on-prem VPN gateway?
        |
        v
Gateway SA + tunnel routing + cloud subnet route
        |
        v
Backend TCP/443 -> TLS -> HTTP response
~~~

Record **DNS answers where the application executes**, not just from an admin laptop or debug host in another subnet. Resolver cache, split DNS, hosts overrides, HTTP proxies, and IPv4/IPv6 selection can cause an app to use a different IP than an `nslookup` test.

### 8.2. DNS OK Does Not Prove VPN OK

If DNS correctly returns `10.80.2.20`, the next step is route/connect. A valid A record does not ensure the cloud subnet route knows the on-prem network or the security group permits TCP/443.

### 8.3. DNS Failure Can Also Be Caused by the Tunnel

If the DNS resolver sits **on the other side of the VPN**, DNS UDP/TCP 53 itself needs bidirectional routes/selectors/policy. An NXDOMAIN from DNS is not the same as a timeout from failing to reach the resolver. Distinguish:

| Symptom | Investigation direction |
| --- | --- |
| `NXDOMAIN` | Name/zone/split-horizon/search suffix |
| `SERVFAIL` | Resolver/upstream/authoritative failure |
| DNS timeout | Reachability to resolver, UDP/TCP 53, VPN route/policy |
| A returns private IP but TCP timeouts | VPN data path, cloud route, security, application |
| A returns public IP outside VPN | DNS split view, proxy/destination selection |
| A OK, AAAA timeout | Dual-stack routing/selectors/IPv6 policy |

Do not modify BGP because DNS returned a valid NXDOMAIN answer, nor restart DNS because TCP/443 timed out after resolving correctly.

### 8.4. Must Start from the Right Source Network

A probe from the **VPN gateway** might use a gateway source IP (e.g., `169.254.x.x` link-local/BGP address or WAN/loopback), unlike the source server `10.20.1.10`. Cloud firewalls/traffic selectors might allow the gateway but not the server. Conversely, a probe from a cloud bastion to a backend is completely internal to the VPC and **does not traverse the VPN**.

In the report, state **source device/netns, actual source IP, subnet/VRF, interface, NAT policy, and test target**. Do not say “the gateway can ping, so users must be able to get in”.

## 9. Dual VPN Tunnels, HA, BGP Failover, and ECMP

Many hybrid connections have **two or more tunnels/peers** for redundancy or load sharing. Both reporting UP does not mean both are selected for every flow.

~~~text
       On-prem source 10.20.1.10
                    |
            On-prem routing
                /       \
           Tunnel A   Tunnel B
           (UP)       (UP)
             \         /
              Cloud gateway/transit hub
                       |
                  Cloud subnet
                       |
                Backend 10.80.2.20
~~~

### 9.1. Tunnel UP Does Not Prove the Tunnel Is Being Used

The device may select Tunnel A as the best route and Tunnel B as backup. TX/RX counters on B not incrementing for application flows is expected. When A fails, BGP/route convergence can take time; existing application TCP connections can time out even though the new path is ready.

### 9.2. ECMP Can Send Different Flows Over Different Paths

In an ECMP-enabled setup, routing hashes over tuples or header combinations can choose different tunnels across connections. One successful `ping` or TCP test only exercises the **flow hashed onto one branch**, not guaranteeing the other branch is healthy. Also, the gateway using two tunnels does not mean packets of **one TCP flow** are split randomly per packet; behavior depends on implementation.

### 9.3. Outbound via A, Return via B

Asymmetric routing can work if cloud/on-prem policies and device state support it, but with some stateful firewalls or per-tunnel NAT, replies over B may be dropped even while A is UP. Match traffic by **source/dest 5-tuple, selected tunnel, ingress/egress counters, and NAT state** on each side.

### 9.4. Failover Testing Is an Operational Change, Not a Default Diagnostic Check

Intentionally shutting down Tunnel A, withdrawing a BGP prefix, or changing preference in production is a **change** that can disrupt traffic. Do not do it as a first diagnostic step; read route/health/events and use an approved lab/canary setup if failover truly must be verified.

### 9.5. BGP Established on Both Tunnels Can Still Lack Prefixes

A BGP neighbor can have an active TCP session with **zero received routes**, a route-map filtering prefixes, or an unreachable next hop. Gather evidence per neighbor: advertised/received/accepted/best, RIB/FIB, and cloud route propagation/association. Do not infer from two green dashboard dots that the application has two working paths.

## 10. MTU and PMTUD: Tunnel UP, Small TCP Works, Large Payload Stalls

IPsec encapsulation, NAT-T, GRE/VXLAN, and other overlay layers add overhead, making the **effective path MTU for the inner packet smaller than the underlay link MTU**. Therefore a VPN path may permit small DNS/ping and TCP SYN, while a **large TLS certificate flight, large HTTP POST, or file transfer** hits retransmissions/timeouts.

### 10.1. Distinguish Key Sizes

| Term | Meaning |
| --- | --- |
| Link MTU | Maximum IP packet size on a specific interface |
| Inner IP MTU | IP packet size before tunnel encapsulation |
| Outer packet size | Inner + ESP/UDP/NAT-T/outer IP and other overhead |
| Path MTU/PMTU | Largest packet size traversing the end-to-end path |
| TCP MSS | Maximum TCP segment payload advertised/negotiated, depending on IP/TCP headers |
| ICMP Echo payload | Ping data size, **different from total IP packet size** |

**There is no single fixed IPsec overhead number for every VPN**: it varies with IPv4/IPv6 outer headers, ESP transforms/algorithms/padding, NAT-T UDP, tunnel mode, and device. Do not assume `1500 - 60` as the standard tunnel MTU for every cluster.

### 10.2. Size-Specific Tests Must Count Headers Correctly

For standard IPv4 **with no IP options** and ICMP Echo, total IP size equals payload + 20-byte IPv4 header + 8-byte ICMP header. Thus MTU 1500 on a **path with no added overhead** corresponds to a 1472 Echo payload. On a tunnel path, however, effective PMTU is lower; results must be measured, not guessed.

On Linux iputils, commonly used:

~~~bash
# Only for permitted destinations where ICMP is allowed; limit to 3 packets.
# -M do sets DF to probe PMTU on IPv4.
ping -4 -M do -s 1300 -c 3 -W 2 10.80.2.20

# Increase/decrease size within approved test limits.
# Timeout alone does not prove MTU; ICMP may be blocked by a firewall.
~~~

**Do not run `ping -f` on Linux to test DF**: on Linux it means flood ping; `-f` on Windows is used for IPv4 Don't Fragment, a different syntax.

### 10.3. IPv6 Has ICMPv6 Packet Too Big

IPv6 routers do not fragment transit packets; the source needs proper PMTUD/PLPMTUD and ICMPv6 Packet Too Big when needed. If only IPv6 over a hybrid tunnel fails on large payloads, inspect **IPv6 routes, selectors, firewalls, and ICMPv6 PTB** rather than treating an IPv4 tunnel UP as proof IPv6 VPN works.

### 10.4. MTU Black Hole Differs from Missing Route

- **Missing route/selector:** even a small TCP SYN cannot pass.
- **PMTU black hole:** SYN/TCP handshake can succeed; large payloads or a multi-byte TLS handshake stall.
- **Application read timeout:** TCP/TLS already completed, backend is slow; not necessarily MTU.

Concluding PMTU requires packet sizes, DF/ICMP PTB, retransmission patterns, and captures at authorized points. **MSS clamping, lowering MTU, or permitting ICMP** are change proposals requiring an owner and validation, not self-applied in production.

## 11. Linux Tools: Reading Routes, Sockets, Tunnels, and IPsec

The commands below apply to a **Linux on-prem host or VPN gateway** when authorized. No single command applies to every gateway appliance; if using a commercial firewall/router, use the equivalent read-only command from the device documentation.

### 11.1. Identifying Source, Route, and Policy Routing

~~~bash
# Observe local configuration, do not modify.
ip -br address
ip route show
ip rule show

# Output from the right source host, right network namespace.
ip route get 10.80.2.20

# When 10.20.1.10 is actually an authorized local address:
ip route get 10.80.2.20 from 10.20.1.10

# If policy tables/VRFs exist, inspect the corresponding table/VRF.
~~~

Check **dev, via, src, and table/rule** (if any) to see the route decision at the source. `ip route get` does not prove packets were IPsec-encrypted or received by the cloud backend; kernel routing can also differ from the actual app flow when policy routing, marks, netns, proxies, or source binding are used.

### 11.2. Reading IPsec State by Implementation

Example with strongSwan and appropriate privileges:

~~~bash
# Status query only, does not modify SAs/config.
sudo swanctl --list-sas

# Some environments use ipsec statusall instead of swanctl.
sudo ipsec statusall
~~~

Observe IKE_SA/CHILD_SA, traffic selectors, SPIs, lifetimes/rekey, bytes/packets, and DPD status if shown by the tool. **Do not run** commands that dump secrets/private keys; output may expose peer identifiers, IP topology, cert metadata, or internal tunnel details, which must be redacted in reports.

On Linux, `ip xfrm policy` can help inspect selectors when authorized, but **do not arbitrarily dump `ip xfrm state`**, because depending on environment it can display cryptographic material/keys; prefer approved status tools.

### 11.3. Tunnel Interface Counters Are Only One Clue

~~~bash
# If the real device uses a VTI/interface named vti0.
ip -s link show dev vti0

# Record baseline, run one safe probe, then read again.
# If the interface does not exist, verify tunnel type before concluding.
~~~

Some route-based VPNs use XFRM interfaces, and some gateways do not expose Linux interfaces to operators. Not seeing `vti0` **does not** prove the tunnel is broken.

### 11.4. Sockets and Listeners at the Right Endpoints

~~~bash
# On source host:
ss -tn

# On backend when authorized and a Linux shell is available:
ss -lnt
~~~

An `ESTAB` socket can prove a TCP connection exists but does not prove TLS/HTTP requests succeeded. Not seeing port 443 LISTEN can occur because the listener is in another container/netns, another proxy/backend IP, or the real process is not listening; verify the observation point first.

## 12. Windows Tools: Route Decisions and TCP, Without Confusing Ping Flags

In Windows PowerShell, on a **source host in the right subnet**:

~~~powershell
# Read-only IP and route inspection.
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4

# Find the route Windows chooses to the target if the cmdlet is available.
Find-NetRoute -RemoteIPAddress 10.80.2.20

# DNS from the Windows client perspective.
Resolve-DnsName -Name api.internal.example.test -Type A

# Test the exact TCP port within the cmdlet's default bounds.
Test-NetConnection -ComputerName 10.80.2.20 -Port 443 -InformationLevel Detailed

# Inspect sockets if needed.
Get-NetTCPConnection -RemoteAddress 10.80.2.20 -ErrorAction SilentlyContinue
~~~

### 12.1. What Does Test-NetConnection Return?

`TcpTestSucceeded: True` indicates the TCP connect check from the machine running the command to IP:port succeeded under test conditions. It **does not** prove the HTTP/TLS certificate is valid, or that another app (running via a proxy/different credentials) succeeds.

### 12.2. Windows DF Syntax Differs from Linux

~~~powershell
# -f: sets DF for IPv4 ping on Windows.
# -l: ICMP Echo data size (bytes).
# -n 3: number of Echo probes.
ping -4 -f -l 1300 -n 3 10.80.2.20
~~~

ICMP limits and firewalls can cause timeouts; **do not use ping failure as proof the tunnel is down**. `tracert -d 10.80.2.20` may show some hops, but routers/VPNs may not emit Time Exceeded; asterisks `*` are not automatically application packet loss.

### 12.3. Windows VPN Client Differs from a Site-to-Site Gateway

If the source is a Windows user laptop using remote-access VPN, routes/DNS/split-tunnel policy may be applied **per client**, unlike site-to-site tunnels on a gateway. Do not use gateway/BGP commands to diagnose a client that has no BGP session. Check the VPN profile, routes, and effective source IP within authorized scope.

## 13. Read-Only Cloud Control-Plane Queries (Sample Examples)

The following examples illustrate **how to gather state**, not mandatory commands for every provider. Use the right cloud account/project/subscription, region, IDs, and least-privilege IAM permissions. Metadata read commands **do not prove the data path succeeded**; console health also does not replace packet/flow evidence.

### 13.1. AWS: VPN Telemetry and Route Tables

~~~bash
# Read-only; replace placeholder IDs with real IDs when authorized.
aws ec2 describe-vpn-connections \
  --vpn-connection-ids vpn-0123456789abcdef0 \
  --region ap-southeast-1

aws ec2 describe-route-tables \
  --route-table-ids rtb-0123456789abcdef0 \
  --region ap-southeast-1

# If using a transit gateway, inspect the appropriate attachment/route table.
aws ec2 describe-transit-gateway-route-tables \
  --transit-gateway-route-table-ids tgw-rtb-0123456789abcdef0 \
  --region ap-southeast-1
~~~

In AWS, a VPN connection can have multiple tunnels; a tunnel's state differs from BGP routes/attachment state. A VPC subnet route table differs from a Transit Gateway route table. **Describing a TGW route table does not automatically list all effective routes**; if routes are needed, use the appropriate route search/inspection mechanism. Do not conclude a VPC subnet received a route solely from VPN telemetry.

### 13.2. Azure: Connection, Gateway, and Route Table

~~~bash
# Names are illustrative only. Run in a confirmed subscription.
az network vpn-connection show \
  --resource-group RG-HYBRID \
  --name conn-onprem

az network vnet-gateway show \
  --resource-group RG-HYBRID \
  --name gw-hybrid

az network route-table route list \
  --resource-group RG-HYBRID \
  --route-table-name rt-app-subnet
~~~

Route table resources and **effective routes on a NIC/subnet** can differ when system/BGP/UDR routes exist; listing routes configured in a table is not sufficient by itself to know the chosen path. Azure Virtual WAN, VPN Gateway, private endpoints, and NVA firewalls have different topologies and must be drawn accurately.

### 13.3. Google Cloud: Tunnel and Cloud Router Status

~~~bash
# Read-only info within an authorized project and region.
gcloud compute vpn-tunnels describe vpn-tunnel-a \
  --region=asia-southeast1 \
  --project=example-project

gcloud compute routers get-status cloud-router-a \
  --region=asia-southeast1 \
  --project=example-project
~~~

HA VPN tunnel health, BGP peers/advertised/learned routes, and VPC effective routes are separate layers. Do not infer from one tunnel status that Cloud Router injected the right prefix into every workload route domain. Region/project names are examples.

### 13.4. Securing Route/VPN Data

Cloud CLI output can return peer public IPs, BGP ASNs, route CIDRs, certificate references, and sensitive identifiers. Export only **necessary fields** into incident reports and redact per policy; never share PSKs, private keys, full gateway configs, or access credentials.

## 14. Packet Capture: Below and Above IPsec Are Two Different Worlds

A packet traversing IPsec has an **inner** IP packet (application), **outer** IPsec transport (tunnel peer addresses), and possibly NAT-T UDP encapsulation.

~~~text
On-prem LAN:                  Underlay WAN:                Cloud subnet:
  10.20.1.10 -> 10.80.2.20     peer-A -> peer-B             10.20.1.10 -> 10.80.2.20
  TCP SYN / TLS / HTTP         ESP or UDP/4500              TCP SYN / TLS / HTTP
        |                           |                              |
  Capture point L              Capture point W             Capture point C
        |                           |                              |
  See inner headers       Usually encrypted inner          See decapsulated inner
~~~

### 14.1. WAN Capture Proves Only Outer Packets at the Measurement Point

~~~bash
# Run on the authorized WAN interface, headers only,
# max 10 seconds / 120 packets. BPF for IPv4 ESP or UDP IKE/NAT-T.
sudo timeout -s INT 10 tcpdump -ni wan0 -c 120 -s 96 \
  'udp port 500 or udp port 4500 or ip proto 50'
~~~

This command does **not** display destination `10.80.2.20:443` in the clear when the inner packet is encrypted, nor does it decrypt ESP. `ip proto 50` applies only to IPv4 outer headers; for IPv6/native ESP, use an appropriate filter per tool/provider. The interface name `wan0` is a placeholder, not guaranteed to exist.

### 14.2. LAN/Private-Side Capture to See Inner TCP

~~~bash
# On the right LAN/private interface before encryption or after decryption;
# max 12 seconds / 150 packets, do not capture full payload.
sudo timeout -s INT 12 tcpdump -ni lan0 -c 150 -s 128 \
  'host 10.20.1.10 and host 10.80.2.20 and (tcp port 443 or icmp)'
~~~

If NAT occurs before/between capture points, the filter must use the corresponding **pre-NAT or post-NAT IP tuple**. If the destination goes through an L7 LB, the backend port/connection differs; do not use only the client-side filter on the backend and say no traffic was seen.

### 14.3. Distinguish Capture Loss from Network Packet Loss

`tcpdump` may report `packets dropped by kernel`. NIC/driver/SPAN/copy/mirror collectors can also drop copies before `tcpdump` counts them. A PCAP missing SYN-ACK when the capture had drops **does not prove** the packet was dropped inside the VPN. Record interface, filter, snaplen, UTC, capture health, and counters.

### 14.4. Do Not Alter Devices Just to Capture Easily

Do not clear SAs, disable encryption, enable broad promiscuous mode, disable checksum offload, set a firewall `accept any`, or send heavy load traffic just to generate a capture. If network permissions are restricted, use existing logs/counters/flow telemetry and state the limitation clearly.

## 15. Counters, Logs, and Correlation: Reading in the Right Order

An incident usually needs three layers of evidence:

1. **Control plane:** tunnel/IKE/CHILD_SA/BGP status, route policy, cloud tables.
2. **Dataplane network:** encrypted TX/RX, ESP/NAT-T traffic, LAN/private-side SYN/SYN-ACK, firewall/cloud flow logs.
3. **Application:** TCP connect result, TLS handshake, HTTP/gRPC status, server listener/logs.

### 15.1. Counter Deltas, Not Just Cumulative Values

If gateway TX bytes shows 200 GB, that may be traffic from many workloads over many days. Record baseline **t0**, run one safe authorized probe, record **t1**, and compare the delta for the **right tunnel/SA/direction**. Still, a delta can include background traffic, DPD/NAT-T, or SA rekeying depending on counter semantics; it is a clue, not proof the application reached the destination.

### 15.2. Sample Measurement Table Between Two Gateways

| Point | Before probe | After probe | Safe statement |
| --- | --- | --- | --- |
| Client SYN counter | 0 | 1 | Client emitted SYN according to tool |
| On-prem LAN capture | not measured | SYN seen | Packet reached capture point L |
| VPN outbound encrypted packets | 1000 | 1001 | Outbound traffic on measured SA/counter |
| Cloud inbound decap counter | 500 | 501 | One packet decapsulated per that counter |
| Backend guest capture | not measured | not seen | **Not observed** at capture point; check health |
| Backend application log | 0 | 0 | Request not seen in app log; TCP/TLS stage unknown |
| Cloud return route | missing route to 10.20/16 | unchanged | Return-path hypothesis insufficient |

Do not treat hypothetical examples in the table as “real evidence”. On real systems you need clocks/counters, metadata, timestamps, and independent traffic identification.

### 15.3. When Encrypted TX Increases but RX Is 0

Hypotheses include: peer did not receive outer ESP/UDP4500, selector/SA decrypt issue, remote did not send a reply, downstream firewall/route drop, or a different counter view. Test **whether inner SYN is decapsulated by the cloud gateway and reaches the backend NIC**; do not simply restart the tunnel.

### 15.4. When RX Increases but App Fails

The cloud gateway may have received traffic while the app server has no listener, SG/ACL/guest firewall blocks it, NAT is wrong, or TLS/HTTP fails. Shift investigation from the outer tunnel to **private route → backend socket → application protocol**.

### 15.5. Do Not Expose Secrets When Reading IPsec Logs

IKE logs can print peer identity, proposals, certificates, traffic selectors, public IPs, and sometimes sensitive configs. Do not paste full logs containing credentials; do not dump PSKs/private keys, and do not send `ip xfrm state` or verbatim VPN profiles over unsecured channels.

## 16. Symptom Matrix to Select the Next Check

| User symptom | What is **not yet proven** | Priority check point |
| --- | --- | --- |
| Tunnel UP but all private IPs time out | That route/source/SA/selectors are right | Source route, gateway route, selectors, cloud prefixes |
| IKE UP, no CHILD_SA | That IPsec data plane exists | IKE negotiation/Phase 2/CHILD_SA logs |
| CHILD_SA UP, outbound encrypted TX=0 on probe | That traffic reaches VPN and matches SA | Source route/VRF, selector, gateway LAN |
| Encrypted TX rises, cloud RX does not rise | That outer ESP/NAT-T reaches peer and decrypts | Underlay, peer IP, UDP4500/ESP, SA/replay/log |
| Cloud RX rises, backend sees no SYN | Cloud route/NAT/SG/ACL to backend | VPC/VNet effective route, backend NIC flow/capture |
| Backend sees SYN and sends SYN-ACK, client times out | That reply returns to source | Return route, cloud/on-prem ACL, NAT state, source capture |
| TCP/443 connects, TLS fails | That VPN at application layers is complete | SNI, trust, mTLS, cipher, backend logs |
| Ping fails but HTTPS OK | That tunnel is broken | No need to fix ICMP; note per-protocol policy |
| Small ping OK, large TLS payload stalls | That MTU is suitable | TCP size/DF/PMTU, ICMP PTB, tunnel overhead |
| Only one on-prem subnet fails | That entire VPN is broken | Source-specific route, NAT, selectors, SG/ACL |
| Only one cloud backend fails | That VPN tunnel is broken | Destination subnet route, SG, listener/host firewall |
| Tunnel B UP, counter 0 | That B is selected | Best-route/ECMP/standby policy |
| BGP Established but no private routes | That prefix was advertised/received/installed | BGP advertised/accepted/best/FIB, route propagation |
| Only IPv6 fails | That IPv4 tunnel status represents IPv6 | AAAA, source IPv6, IPv6 selectors/BGP/ACL |
| Tunnel rekey causes drops every fixed interval | Application problem | SA lifetime/rekey/DPD/NAT state logs |
| Client calls public IP OK, private IP fails | That VPN was tested | Split DNS, private route, SG, direct private-IP TCP |

### 16.1. One Successful Test Applies Only to an Equivalent Flow

For example, `ping` from the gateway to a cloud VM succeeds while `curl https://api.internal.example.test` from the source server fails. The two tests may differ in **source address, selectors, FIB, destination IP, transport protocol, port, and firewall policy**. Do not call that a “contradiction”; build a table of differences first.

### 16.2. Do Not Equate Route Errors with DNS or Listeners

If the client reports `No route to host`, it may be a local route, an ICMP error from a router/firewall, or how the OS translates a network error. If TCP reports `Connection refused`, there may be an RST from the server or an intermediate device. If `Operation timed out`, you cannot deduce the exact drop hop. Read **packet/route/host logs** rather than decoding the entire network path from one error string.

## 17. Ten-Step Hybrid VPN Troubleshooting Workflow

### Step 1 — Define the Exact Flow, Scope, and Timestamp

Record the application source/hostname, source IP:ephemeral port if known, destination hostname/IP:port, TCP/UDP protocol, original error code, actual RTT/timeout, UTC time, and affected subnet/node/zone. If a hostname has multiple A/AAAA records, obtain the **actual remote IP** the app connects to.

### Step 2 — Identify Actual Topology and Tunnel Type

Record site-to-site IPsec IKEv1/IKEv2, route-based/policy-based, static/BGP, tunnel count, NAT-T vs. native ESP, transit gateway/VNet gateway/Cloud Router, VRF/VPC/VNet/subnet routes, firewall/NAT/LB/proxy. If WireGuard/OpenVPN/remote access, choose the right model rather than forcing it into IKEv2.

### Step 3 — Record Control-Plane Baseline, Do Not Rush to Edit

Read tunnel health/peer liveness, IKE_SA, CHILD_SA/selectors, BGP neighbor/session, advertised/accepted routes, selected route, and cloud route propagation. Only move deeper into packet filters/app once routing is verified; if BGP is Established without the target prefix, return to route policy.

### Step 4 — Read Routing **from the Actual Source Host**

On the actual client host/subnet/VRF/netns, check the DNS result, `ip route get`/`Find-NetRoute`, selected source IP, and default gateway. If the route goes to the Internet/wrong interface, tunnel UP is irrelevant to this flow. Do not substitute a ping from the VPN gateway for the real source.

### Step 5 — Read Encryption Policy and Trace Outbound to Gateway

For IPsec, compare post-NAT source/destination prefixes against CHILD_SA traffic selectors or VTI/XFRM routing. Collect an encrypted TX baseline, send **one bounded-timeout probe** from the source, and measure the counter delta; if needed, take a short LAN capture before encryption. Do not conclude from “large tunnel TX bytes” without a window/probe.

### Step 6 — Follow the Outer Tunnel and Cloud Decapsulation Point

If inner packets reach the gateway but the cloud has no decapsulation evidence, investigate IKE/ESP/NAT-T/underlay/SA/replay/peer routing. Filter only ESP/UDP4500 on WAN; do not expect a PCAP on the outer interface to show inner TCP/443 in the clear.

### Step 7 — Check Cloud Routes and Security to Destination

Read the effective route from the cloud gateway/transit attachment to the destination subnet/NIC, the return route to the on-prem prefix, SG/NSG, stateless subnet ACL/firewall/NVA, and NAT translations. If traffic goes to a load balancer, check target health and port mapping. Avoid treating a source-side cloud flow log `ACCEPT` as end-to-end proof.

### Step 8 — Check TCP Listener and Application Layer

If the backend NIC sees SYN, check for SYN-ACK/RST/timeout and backend `ss -lnt` or Windows listeners. If TCP is established, move to TLS SNI/cert/ALPN and HTTP/gRPC; **do not restart the VPN when certificate verification fails**.

### Step 9 — Check Return Path and Path-Specific Differences

If the server sends SYN-ACK but the client does not receive it, check cloud return routes, reverse selectors, NAT state, asymmetric tunnels, ACL ephemeral ports, and source capture. If only one endpoint or one ECMP flow fails, determine the selected tunnel path per direction. If only large payloads fail, check PMTU/ICMP.

### Step 10 — Report Accurately and Choose the Lowest-Risk Action

Compile evidence in UTC, tag O/C/H, document each confirmed hop, missing hops, and the next discriminating check. If route/SG/NACL/NAT/MSS/policy changes are needed, obtain an owner, approval, baseline, canary, maintenance window, and rollback. Do not shut down tunnels, reset SAs, or withdraw BGP routes arbitrarily to test.

## 18. Eighteen Diagnostic Scenarios with Solutions

### Scenario A — IKE_SA Up, CHILD_SA Not Installed

**Facts:** VPN dashboard reports peer connected; strongSwan shows IKE_SA Established but `swanctl --list-sas` shows no matching CHILD_SA. Host `10.20.1.10` calling cloud `10.80.2.20:443` times out.

**Interpretation:** The IKE control channel may be healthy while the data-plane SA/selectors for traffic are not ready. Read IKE/CHILD_SA negotiation, proposals, traffic selectors, rekey logs, and permissions; do not modify the app/backend or SG before understanding why no SA exists.

### Scenario B — Phase 2 Exists, Selectors Exclude Source Subnet

**Facts:** CHILD_SA local `10.10.0.0/16`, remote `10.80.0.0/16`; actual source is `10.20.1.10`. Tunnel reports UP, encrypted TX does not increment on probe.

**Interpretation:** The source is outside the local traffic selector if the policy-based device uses those selectors. Check route/NAT/selector in the proper mode; do not widen selectors to `0.0.0.0/0` in production.

### Scenario C — BGP Established, Cloud Prefix Not Received

**Facts:** BGP neighbor between gateways is Established; on-prem received routes lack `10.80.0.0/16`, and the route to `10.80.2.20` uses the default Internet gateway.

**Interpretation:** The BGP session is active, but the prefix has not been advertised/accepted or is filtered. Inspect prefix-lists/route-maps/BGP advertisements, best path, and kernel FIB; VPN tunnel health does not guarantee the flow routes into the tunnel.

### Scenario D — BGP Receives Prefix, FIB Selects Wrong Longer Route

**Facts:** BGP learned `10.80.0.0/16` via VPN, but a `10.80.2.0/24` route points to a non-working transit attachment.

**Interpretation:** Longest-prefix match prefers `/24` over `/16`. Inspect the effective route of the **exact VRF/subnet** and make an approved change; do not increase BGP keepalive to fix a FIB error.

### Scenario E — Source Route and Gateway Route Differ

**Facts:** The gateway pings `10.80.2.20` successfully from the gateway loopback source. A server in `10.20.1.0/24` times out on connect; the server's route goes to a different firewall.

**Interpretation:** A gateway ping test does not represent the server's source/route/selector/ACL. Read `ip route get` on the server, the actual source IP, and LAN firewall, instead of concluding “the server app is broken”.

### Scenario F — Tunnel TX Increases, Cloud Tunnel RX Does Not

**Facts:** During TCP testing, on-prem gateway ESP TX delta is positive, while cloud VPN receive/decap counters show no reliable delta.

**Interpretation:** Outer IPsec packets may not be reaching the cloud peer, NAT-T/ESP may be blocked, there may be an SA/replay/decrypt issue, or counters have a different scope. Capture below IPsec on WAN on both sides (if authorized) and inspect IKE/ESP logs; do not blame ISP packet loss from one-sided counters alone.

### Scenario G — Cloud Receives/Decrypts, Guest Backend Sees No SYN

**Facts:** Cloud tunnel RX increases at the same time, backend VM PCAP sees no SYN; cloud subnet has a route, but transit attachment route table or SG/ACL is unverified.

**Interpretation:** The cloud gateway decrypting traffic does not mean the backend NIC receives it. Read effective routes, attachment route propagation, SG/ACL/NVA, NAT, and capture point quality. Do not change MTU before confirming forwarding to the backend.

### Scenario H — SYN Reaches Server, SYN-ACK Returns Another Way

**Facts:** Backend guest capture sees SYN, app listens on TCP/443 and sends SYN-ACK. Client sees only SYN retransmissions; cloud return route for `10.20.0.0/16` points to the default/NAT Internet gateway.

**Interpretation:** Supports **return-route asymmetry/misconfiguration**. Check cloud subnet routes and on-prem source routes; do not open all SG inbound rules when SYN already arrived and the backend already replied.

### Scenario I — Security Group Allows Original IP, Source Was SNATed

**Facts:** Cloud backend SG permits only `10.20.0.0/16`. On-prem NAT translates the flow to `172.20.10.10` before the VPN, and backend logs show source `172.20.10.10`.

**Interpretation:** SG/selectors/return routes must match the **address seen at that exact point**, not just the source in the application. Obtain NAT translation evidence and security review before editing rules.

### Scenario J — CIDR Overlap

**Facts:** Both on-prem and cloud have `10.0.0.0/16`; host tries to call cloud `10.0.2.20`, but local/on-link routing matches directly on the LAN.

**Interpretation:** The tunnel may be active while the route for the cloud IP is not selected. The problem is **overlapping address space** design; renumbering or a controlled NAT design may be required, not resetting IKE.

### Scenario K — ICMP Ping Fails, TCP/443 and HTTPS Succeed

**Facts:** On-prem `ping` to the cloud server times out; TCP `Test-NetConnection -Port 443` is true and HTTPS health returns 200.

**Interpretation:** ICMP may be filtered/disabled while the application remains reachable. Do not call the VPN down because ping failed; verify ICMP policy only if it is a symptom requiring attention.

### Scenario L — Small Ping OK, TLS Handshake Stalls

**Facts:** Small-payload ICMP and TCP handshake over VPN work; large TLS certificate flight or HTTP POST retransmits and fails to complete.

**Interpretation:** Suspect **PMTU black hole**, tunnel overhead, or blocked ICMP PTB; however, proxy/application timeouts are also possible. Collect packet lengths, TCP retransmissions, DF/ICMP PTB, and effective MTU; do not reduce the entire VPC MTU by guesswork.

### Scenario M — Both Tunnels UP, Only One Path Works

**Facts:** Both Tunnel A and B are UP. Connections from one group of sources time out; routing/ECMP hash selects B, and B lacks return state through the firewall.

**Interpretation:** Tunnel liveness on B does not prove end-to-end flow on branch B. Correlate source/destination tuples with selected route/tunnel and stateful firewalls; do not shut down tunnel B in production to “test”.

### Scenario N — BGP Failover Succeeded, Old Sessions Still Fail

**Facts:** Tunnel A drops, routing converges to B, new HTTP requests succeed; some long-lived TCP/gRPC connections still time out.

**Interpretation:** Routing convergence does not recover **every existing TCP connection**; stateful NAT/firewall, idle connection pools, or app retry semantics can preserve the failure. Record failover timing and old/new TCP attempts; do not claim BGP is still broken when new flows already work.

### Scenario O — Recent WireGuard Handshake, Subnet Unreachable

**Facts:** `wg show` reports a latest handshake a few seconds ago; source cannot reach the subnet behind the peer. `AllowedIPs` lacks the needed route prefix or forwarding firewall does not permit it.

**Interpretation:** A handshake proves peer cryptographic interaction, not that cryptokey routing/`AllowedIPs`, system routes, IP forwarding, and remote subnet policy are valid. Do not apply IKEv2 CHILD_SA diagnostics to WireGuard.

### Scenario P — Split DNS Returns Public IP Instead of Private Endpoint

**Facts:** Laptop on LAN resolves `api.internal.example.test` to a public IP, and `curl` succeeds over the Internet; internally, the team wants to validate the hybrid VPN.

**Interpretation:** The test has not proven traffic uses the VPN. Compare split-horizon DNS, actual remote IP, routing, and private endpoint; do not use public HTTPS results to confirm private tunnel access.

### Scenario Q — IPv4 VPN Tunnel UP, IPv6 Traffic Fails

**Facts:** IPv4 TCP connection to cloud succeeds; client picks AAAA IPv6 and times out. BGP IPv6 address family or IPv6 selectors/firewalls are not properly deployed.

**Interpretation:** Draw and inspect the **IPv6 path separately**: source IPv6, routing, IPsec/peer capability, IPv6 prefix advertisement/acceptance, cloud IPv6 SG/ACL, and reply. Do not treat an IPv4 tunnel UP as representing all IPv6 traffic.

### Scenario R — Guest OS Firewall or App Listener Failure

**Facts:** Cloud guest PCAP sees SYN on the NIC, VPN/cloud SG permitted it, yet the service listens only on `127.0.0.1:443` or Windows Firewall blocks it.

**Interpretation:** The fault is at the **destination host/application boundary**, not the tunnel. Check listener bind address, guest firewall events, and app logs; any change to open listeners/ports requires owner and security approval.

## 19. Controlled Comparison Testing: Increasing Confidence Instead of Probe Volume

If you have two sources `10.20.1.10` and `10.30.1.10`, one destination `10.80.2.20:443`, and two tunnels A/B, do not send thousands of SYNs to “find probabilities”. Design **small tests with clear differentiating conditions**:

| Probe | Source (actual) | Destination | Question |
| --- | --- | --- | --- |
| P1 | 10.20.1.10 | 10.80.2.20:443 | Does the failing flow reproduce? |
| P2 | 10.30.1.10 | 10.80.2.20:443 | Is there a source-prefix-specific selector/route/policy? |
| P3 | 10.20.1.10 | 10.80.2.21:443 | Is there a destination-specific SG/listener/route issue? |
| P4 | 10.20.1.10 | 10.80.2.20 ICMP | Are there ICMP policy/PMTU clues, without replacing TCP proof? |
| P5 | Source gateway IP | 10.80.2.20:443 | How does peer/gateway source differ from application source? |

**Keep protocol/port/hostname/SNI constant when comparing connectivity where possible.** If P1 and P2 differ, while source prefixes and NAT/ACLs differ, suspect source-specific policy/route rather than total tunnel loss. If P1 and P3 differ, suspect destination subnet/host/SG/backend rather than the overall VPN path. All probes must be **authorized and bounded**, not port scans.

## 20. Twenty Self-Assessment Exercises with Answers

### Exercise 1 — What Exactly Does Tunnel UP Say?

The cloud VPN dashboard reports Tunnel A `UP`. Can you immediately conclude that TCP/443 from an on-prem server to a cloud database works?

**Answer:** No. `UP` belongs to a tunnel/peer health metric; you still lack source/destination routing, CHILD_SA/selectors, cloud subnet/SG/ACL, guest listener, and return path. Test from **the right source IP to the right destination IP:port**.

### Exercise 2 — IKE_SA and CHILD_SA

The device has IKE_SA Established but no matching CHILD_SA. Why does traffic still fail?

**Answer:** IKE_SA only proves the control/security association for IKE; IPsec ESP needs a matching CHILD_SA/SA and traffic selectors to protect the flow. Inspect Phase 2/CHILD_SA negotiation instead of treating IKE UP as data-plane proof.

### Exercise 3 — Does DPD Replace Pinging the Backend?

The VPN peer replies to DPD consistently. Does this prove host `10.80.2.20` in the network behind the peer is reachable?

**Answer:** No. DPD confirms peer liveness; it does not check routes/security policies/listeners of servers in the destination subnet.

### Exercise 4 — Does ESP Have Port 50?

The firewall permits only UDP/500 and “TCP/50”. Will native ESP definitely pass?

**Answer:** No. ESP is **IP protocol number 50**, not TCP/UDP port 50. NAT-T typically encapsulates ESP over UDP/4500; inspect tunnel mode/policy rather than opening ports by guesswork.

### Exercise 5 — BGP Established and Route Selection

BGP neighbor is Established and receives `10.80.0.0/16`, but the source FIB selects `10.80.2.0/24` via a broken route. Which route wins?

**Answer:** Under standard longest-prefix match routing, `10.80.2.0/24` is more specific than `/16` and is preferred for `10.80.2.20`. BGP Established does not change this rule.

### Exercise 6 — BGP Session Without Prefixes

BGP is Established, yet received/accepted routes for the cloud CIDR equal 0. Should you increase BGP keepalive to get connectivity?

**Answer:** No. Inspect advertisements, prefix-lists/route-maps/import/export policy, next-hop, and cloud route propagation; keepalives do not create missing prefixes.

### Exercise 7 — Does a Static VPN Need BGP?

The cloud VPN uses static routes with no BGP peer. Should you report “BGP Down” as the root cause?

**Answer:** No. Static setups do not rely on a BGP session; check static routes on both sides, gateway attachment, selectors, and return path.

### Exercise 8 — Does a Route-Based VPN Automatically Route All Traffic?

Interface `vti0` is UP and the IPsec SA is installed. Is traffic from the app to `10.80.2.20` guaranteed to go through VTI?

**Answer:** Not yet. Check source host FIB/VRF, policy routing, static/BGP routes, and selectors, even when the interface is operational.

### Exercise 9 — Policy-Based Selector Mismatch

CHILD_SA local subnet is `10.10.0.0/16`, remote `10.80.0.0/16`, while the application source is `10.20.1.10`. Can traffic match that policy?

**Answer:** No, unless another NAT/selector rule translates the source. You must evaluate the actual post-NAT source and the policy-based VPN encryption domain.

### Exercise 10 — Missing Return Route

The backend sees SYN from `10.20.1.10` and sends SYN-ACK, yet the cloud subnet has no route back to `10.20.0.0/16`. Can you fix this simply by opening inbound SG?

**Answer:** No. SYN already got through; missing a suitable return route can prevent replies from returning to the source. Check outbound/reply path, subnet/transit route tables, NAT, and policy; do not change inbound without evidence.

### Exercise 11 — Does NAT IP Affect SG?

On-prem server `10.20.1.10` is SNATed to `172.20.10.10` before the VPN; cloud SG only allows `10.20.0.0/16`. On the cloud side, what is the source usually seen as?

**Answer:** Depending on where NAT/decap/capture happens, in this example the cloud may see `172.20.10.10`. Compare policies and return routes against the right translated tuple; NAT translation evidence is required.

### Exercise 12 — CIDR Overlap and Tunnel UP

Both on-prem and cloud use `10.0.0.0/16`. Why does a host calling cloud `10.0.2.20` fail even while the tunnel is UP?

**Answer:** The host/router may select the local/on-link prefix or overlapping route and never send traffic into the tunnel. This requires a proper non-overlapping/controlled NAT or routing architecture, not restarting IKE.

### Exercise 13 — Ping vs. HTTPS

ICMP ping to the cloud VM times out, but HTTPS to the right URL from the same client returns HTTP 200. Can you call the VPN Down?

**Answer:** No. ICMP policy differs from TCP/443. Success proves only that specific HTTPS flow at the measurement time; other prefixes/ports still require separate checks.

### Exercise 14 — Ping from Gateway Succeeds

The VPN gateway can ping the backend, while user machines on the LAN cannot connect. Is the user application definitely broken?

**Answer:** Not yet. The gateway source differs in IP/subnet/VRF/selector/policy from user machines. Test from the user host and inspect host routes and LAN ACL/NAT.

### Exercise 15 — One Tunnel UP with No TX Delta

Tunnel B is UP, and SA bytes do not increment while a request succeeds over Tunnel A. Is Tunnel B broken?

**Answer:** Insufficient evidence. Routing may be using A via active/standby/best-path/ECMP hashing. Testing B requires an actual flow over B or an approved test, not arbitrarily shutting down A.

### Exercise 16 — Does an Asymmetric Path Always Fail?

SYN goes via Tunnel A, reply via Tunnel B. Is TCP guaranteed to fail?

**Answer:** No. If routing, IPsec policies, and stateful devices allow it, an asymmetric path can be valid; however, it can be dropped when firewalls/NAT see only one direction. Measure actual return state.

### Exercise 17 — MTU and Ping Payload

IPv4 interface MTU is 1500, no options. What is the total IPv4 packet size for an ICMP Echo payload of 1472?

**Answer:** `1472 + 20 IPv4 + 8 ICMP = 1500 bytes`. Over a VPN, effective PMTU may be lower, so a DF test of that size can fail; ICMP filtering can also cause timeouts.

### Exercise 18 — TLS Stalls After TCP Connect

TCP handshake succeeds, but a large TLS certificate flight retransmits and times out. Is the backend definitely missing a certificate?

**Answer:** Not yet. Suspect PMTU/ICMP PTB/path overhead, though TLS logs, backend CPU, and timeouts are also needed. Measure packet lengths/DF/PTB/captures on both sides before modifying MTU.

### Exercise 19 — WireGuard Differs from IKEv2

`wg show` has a recent latest handshake, but the cloud prefix is missing from `AllowedIPs`. Does the handshake ensure traffic is cryptokey-routed to the peer?

**Answer:** No. `AllowedIPs` governs peer selection/source acceptance; OS routing, forwarding, and return paths are still needed. Do not diagnose WireGuard using CHILD_SA.

### Exercise 20 — Choosing Low-Impact Checks

Tunnel UP, BGP Established, application timing out. A colleague wants to withdraw the BGP route, toggle IPsec down/up, and open all SG ports to see what happens. What is a better step?

**Answer:** Collect source route/FIB, selectors/SA, BGP prefixes/cloud effective routes, tunnel counter deltas, source/backend SYN/SYN-ACK, return route, firewall, and listener logs within a UTC window. Propose changes only with an owner, approval, baseline, canary, and rollback.

## 21. Synthesis Lab: Tunnel UP but Backend Does Not Receive SYN

Assume an enterprise has:

~~~text
Source:  10.20.1.10 (on-prem web service)
Target:  10.80.2.20:443 (cloud private API)
Cloud:   10.80.0.0/16
On-prem: 10.20.0.0/16
VPN:     IKEv2 IPsec, route-based, BGP
Peer A:  public underlay endpoint A
Peer B:  public underlay endpoint B
Symptoms:
  - Tunnel A displays UP at 02:10Z
  - BGP peer Established
  - web service connect timeout ~5s
  - on-prem gateway shows CHILD_SA installed
  - first observer has not checked source route, cloud subnet route
~~~

### 21.1. Initial Evidence Table

| ID | Type | Hypothetical value | Proven | Not yet proven |
| --- | --- | --- | --- | --- |
| O1 | Application | TCP connect timeout ~5 s | Client did not complete connect within budget | At which hop the packet dropped |
| O2 | Dashboard | Tunnel A UP | Peer/tunnel health per provider metric when measured | Inner flow is routed via tunnel |
| O3 | Gateway | IKE_SA/CHILD_SA present | SAs exist with certain selectors | Web flow matches selectors |
| O4 | BGP | Session Established | TCP/BGP peer is up | Required prefix is in RIB/FIB |
| C1 | Desired config | On-prem 10.20/16, cloud 10.80/16 | Design prefixes | Actual advertised/accepted prefixes |
| H1 | Hypothesis | Source route does not steer flow into tunnel | Needs checking | Source FIB not yet read |
| H2 | Hypothesis | Cloud return route missing | Needs checking | No backend SYN evidence yet |
| H3 | Hypothesis | Guest listener/ACL blocks | Needs checking | Not yet measured at backend |

### 21.2. One Discriminating Check at a Time

1. **On the exact source:** `ip route get 10.80.2.20 from 10.20.1.10`, recording source IP, interface, next hop, and route table.
2. **On the VPN gateway:** read BGP best/FIB, selectors/CHILD_SA, and encrypted TX baseline.
3. **Generate one small request:** timeout-bounded TCP connect/HTTPS health, recording UTC. Do not substitute a public endpoint for the private backend.
4. **Read TX delta and cloud RX evidence:** if TX does not increment, check source route/selector; if cloud RX increments, check cloud route/ACL.
5. **On the backend:** read `ss -lnt` and a short capture on the right NIC/port when authorized; if SYN arrives, check RST or SYN-ACK.
6. **On the return path:** if backend emits SYN-ACK, inspect cloud return route/SG/ACL/transit attachment and on-prem inbound filters.
7. **Move to TLS/HTTP:** only once TCP is established, inspect certificates/SNI/app logs.

Do not run all probes continuously. Each check answers **one discriminating hypothesis** and records observation limits.

### 21.3. Two Opposite Conclusions with the Same Tunnel UP

**Case X:** The source route lacks `10.80.0.0/16` into the VPN and the flow goes to the Internet; gateway CHILD_SA counters do not increment. Then you have grounds to state the fault lies **before entering the tunnel** (source routing), not the cloud firewall.

**Case Y:** Source routing is right, gateway TX increments, cloud decap RX increments, backend sees SYN and sends SYN-ACK, yet the source receives no reply. Then you have grounds to investigate **return routing, NAT, stateful firewall, and reply path**, not IKE negotiation.

An identical tunnel health metric can accompany **two root causes at two completely different hops**.

### 21.4. Sample Conclusion Permitted When Data Is Incomplete

> At 02:10–02:12 UTC, site-to-site VPN tunnel A was reported UP by the cloud; the on-premises device showed IKE_SA and CHILD_SA installed, and the BGP neighbor Established. Source application `10.20.1.10` still reported TCP connect timeouts to private IP `10.80.2.20:443`. Whether the target prefix entered the FIB on the source, whether the flow matches the SA, and whether cloud subnet/return routes are correct have not yet been verified. **Current observations are insufficient to conclude the VPN data plane or cloud firewall is the cause.** Next steps are comparing source routing, BGP advertised/accepted routes, tunnel counter deltas, and a bounded capture at the backend; no configuration changes have been made.

## 22. VPN and Hybrid Connectivity Incident Report Template

~~~text
Incident ID / owner / investigator:
UTC time and clock skew if known:
Original symptom, URL/hostname, protocol, timeout/status:
Scope: affected users/subnets/ports/regions:
Actual DNS A/AAAA, source IP:port and dest IP:port:
Source host/network namespace, on-prem subnet, VRF/route table:
On-prem gateway, public peer IPs, cloud VPN gateway/attachment:
Tunnel type IKEv1/IKEv2, IPsec, WireGuard/TLS VPN:
Route-based/policy-based, static/BGP, tunnel count:
Tunnel health status from both sides and timestamps:
IKE_SA/CHILD_SA/SPIs/selectors/DPD/rekey status:
Traffic selectors, post-NAT source/dest IP prefixes:
Encrypted TX/RX counters baseline and post-probe delta:
WAN underlay ESP/UDP500/UDP4500 captures/logs if available:
BGP peer/session, received/advertised/accepted/best prefixes:
On-prem effective route/VRF/FIB to dest:
Cloud effective route/transit/subnet route to dest:
Cloud return route to source prefix:
NAT/SNAT/DNAT pre/post mappings, overlapping CIDR:
Cloud SG/NSG, stateless ACL/firewall, guest firewall:
Backend listener, service port, proxy/LB target port/health:
Packet capture source LAN, gateway WAN, cloud subnet, backend:
Capture duration/filter/snaplen/loss counters and interface:
TCP SYN/SYN-ACK/RST/FIN, ICMP PTB/fragmentation:
TLS/HTTP/gRPC result, backend application logs:
Tunnel A/B path, ECMP/hash/active-standby, return path:
Observed O1/O2/O3 and source/timestamp:
Configured C1/C2 and source/timestamp:
Hypotheses H1/H2, supporting/refuting evidence:
Telemetry limitations: counters, sampling, capture drops:
Next low-impact check and required permissions:
If changing: owner, approval, baseline, canary, rollback:
Scoped conclusion, unknowns, confidence level:
~~~

### 22.1. When Packet Captures Are Unavailable, Do Not Invent Hops

If you only have tunnel UP, BGP status, and a flow log ACCEPT, you cannot accurately state whether SYN reached the backend or at which hop SYN-ACK was lost. Write **“no backend data-plane evidence yet”**. If capture permissions are unavailable, combine cloud flow logs, on-prem firewall logs, backend listener/app logs, and counters; explain that the evidence is weaker than a trace correlated on both sides.

### 22.2. Sensitive Data to Redact in Reports

Public/private peer addresses, topology, BGP ASNs, CIDRs, workload identities, and transaction metadata can be sensitive. Redact unnecessary parts; **do not export pre-shared keys, private keys, full IPsec profiles, certificate secrets, or access tokens**, and do not attach PCAPs containing payload outside authorized channels.

## 23. Operational Safety: Changes Not to Use as First Checks

### 23.1. Do Not Reset Tunnels or Withdraw Routes to Trigger Incidents

The following actions can impact every application using the hybrid connection:

- Clearing IKE/IPsec SAs, restarting gateways, resetting BGP sessions.
- Withdrawing prefixes, changing local preference/AS path/route priority.
- Disabling an HA tunnel to test failover.
- Broadening traffic selectors or assigning `0.0.0.0/0` via VPN.
- Disabling stateful firewalls, opening entire security groups/ACLs.
- Disabling NAT-T, lowering all MTUs, or disabling PMTUD.
- Enabling full packet payload capture, verbose IKE key logging, or heavy packet replay.

These are **changes**, not read-only diagnostics. If evidence shows a change is needed, analyze blast radius, maintenance window, approval, canary/rollback, and save baseline evidence first.

### 23.2. Send Test Traffic Only Within Authorized Scope

Even a `curl` or TCP connect generates network traffic; choose a health endpoint with no side effects, set timeouts, limit attempts, and do not scan CIDRs/subnets. If testing ICMP packet sizes, document exact sizes, source/destination, and small counts; do not use Linux flood ping.

### 23.3. Avoid Impacting VPN State During Collection

Some VPN appliances have limited CPU; long debug-level logging or WAN-wide packet capture can hurt crypto throughput/latency. Prefer log metadata/counter snapshots and narrow, time-bounded captures on the right interface. After the incident, follow procedures to restore log levels and retention, without editing configs if lacking permission.

### 23.4. Do Not Mistake Temporary Recovery for Root-Cause Confirmation

Restarting a tunnel can cause SAs to rekey, NAT state to refresh, and BGP sessions to rebuild; symptoms may disappear **because state was refreshed**, without proving which component was wrong. A proper incident review needs pre-restart logs, SA lifecycle, route/path evidence, and a timeline.

## 24. Final Checklist: From VPN “UP” to Application

- [ ] I recorded the exact **IP/port/protocol/source host** of the failing request.
- [ ] I checked DNS/split-horizon and actual A/AAAA, without using a public endpoint to test a private VPN.
- [ ] I confirmed the exact VPN type: IPsec IKEv1/IKEv2, WireGuard/OpenVPN, or remote-access.
- [ ] I did not treat `Tunnel UP` as end-to-end reachability.
- [ ] I separated IKE_SA and CHILD_SA, along with the installed selector set.
- [ ] I know DPD/NAT keepalive only reflects peer liveness/mapping.
- [ ] I did not confuse ESP protocol 50 with TCP/UDP port 50.
- [ ] I checked route-based VTI/XFRM or policy-based selectors according to mode.
- [ ] I know the post-NAT source IP may differ from the application's IP.
- [ ] I checked the source host route and the right VRF/network namespace.
- [ ] I checked the on-prem gateway FIB and BGP advertised/received/accepted/best routes.
- [ ] I did not treat BGP Established as proof the prefix is installed in the FIB.
- [ ] I checked longer routes, blackholes, prefix filters, and cloud route propagation.
- [ ] I identified the relevant cloud VPC/VNet/subnet/transit route tables.
- [ ] I drew the **return path** back to on-prem, not just the outbound SYN path.
- [ ] I considered asymmetric routing, firewall/NAT state, and split tunnels.
- [ ] I checked SG/NSG/ACL/guest firewall against the actual post-NAT source and backend port.
- [ ] I distinguished stateless ACLs requiring reply ports from stateful connection policies.
- [ ] I checked the backend listener bind IP:port, not just dashboard health.
- [ ] I did not use failed ping as proof TCP/443 is broken.
- [ ] I did not use a successful gateway ping to represent a different application source.
- [ ] I checked counters on the exact SA/tunnel/direction before and after a bounded probe.
- [ ] I did not infer from increasing TX that the remote server received the request.
- [ ] I understand a WAN IPsec PCAP sees only outer ESP/UDP4500, not inner HTTP in the clear.
- [ ] I chose the right LAN/private capture point when needing to view inner SYN/SYN-ACK.
- [ ] I recorded capture drops and did not claim packet loss from an incomplete pcap.
- [ ] I examined IPv4/IPv6 separately and WireGuard AllowedIPs where applicable.
- [ ] I did not shut down an HA tunnel or withdraw a BGP route to test failover.
- [ ] I checked MTU/PMTU/DF/ICMP PTB if small traffic succeeds while large payloads stall.
- [ ] I did not expose pre-shared keys, private keys, or secret configs when reading state.
- [ ] I separated **Observed / Configured / Hypothesis** and stated only evidence-backed causes.
- [ ] If changes are required, there is an owner, baseline, approval, canary, monitoring, and rollback.

### 24.1. Five Questions to Answer Before Concluding

1. **Which tunnel is UP and what metric is “UP” based on?** IKE, CHILD_SA, DPD, BGP, or an end-to-end probe?
2. **Does the real application flow enter the tunnel?** Source IP, actual dest IP, route/selector/NAT, and TX delta?
3. **After decryption, where does the packet go?** Cloud route/transit, SG/ACL, backend NIC, and listener?
4. **Can the reply return to the same source?** Return route, stateless/stateful policy, asymmetric tunnel, and NAT state?
5. **At which layer is it failing?** DNS, IP routing, TCP, TLS, HTTP/gRPC, or large-payload/PMTU?

Only when these five groups of questions are separated should you call a component the root cause; if evidence is still missing, state **the next single check capable of refuting the leading hypothesis**.

## Conclusion

**Lesson takeaway:** Tunnel UP is the state of **one connectivity layer**; reaching the destination network succeeds only when **prefixes, SAs/selectors, routes on both sides, forwarding, security policies, application sockets, and the return path** are all consistent. Read control-plane health, dataplane counters, route tables, and packet traces at concrete points — do not equate liveness with end-to-end reachability and do not alter VPN/firewalls by guesswork.
