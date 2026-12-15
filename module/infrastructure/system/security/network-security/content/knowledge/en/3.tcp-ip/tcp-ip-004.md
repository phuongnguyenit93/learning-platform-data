# Default Gateway in TCP/IP Networks

> **Chapter:** TCP IP  
> **Topic:** Default gateway  
> **Learning Scope:** SECURITY_NETWORK_SECURITY — understand network traffic paths to identify segmentation points, enforce firewall/VPN controls, detect anomalies, and design secure networks.

When a computer sends data to another machine, the most important initial question is not "how do I send this to the Internet?" but rather **"can the destination address be reached directly on the current network link, or must it be handed to a router?"** If the routing table has no more specific route to the destination network, the device can use its **default gateway** to forward packets outside the networks it knows directly. This is foundational for understanding network segmentation, inter-VLAN firewall rules, Internet egress, VPNs, and east–west flows in enterprise systems.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Explain what a default gateway is, when it is used, and why not all packets pass through it.
2. Read IPv4/IPv6 routing tables; distinguish **direct routes**, **specific routes**, and **default routes**.
3. Accurately describe destination IP, next-hop IP, frame destination MAC, ARP/Neighbor Discovery, TTL/Hop Limit, and return flows when traversing a router.
4. Inspect gateway configuration on Linux/Windows and diagnose connectivity failures layer by layer.
5. Identify security risks at the gateway and protections such as segmentation, ACLs, firewalls, DHCP/ARP/RA anti-spoofing, and log monitoring.
6. Distinguish a host's gateway from DNS, NAT, VPN, firewalls, and cloud route targets.

## 2. What Actually Is a Default Gateway?

A **default gateway** is the **next hop selected when a device cannot find a more specific matching route** in its routing table. In a typical IP network, this next hop is a router, a firewall routing interface, or a Layer 3 switch capable of forwarding IP packets to other networks.

- **IPv4:** the default route has prefix **0.0.0.0/0**.
- **IPv6:** the default route has prefix **::/0**.
- **Gateway address:** typically the IP address of a router **reachable on the current link**. In IPv6, this is commonly the router's link-local address, e.g., **fe80::1**, paired with the network interface.
- **Default route ≠ mandatory Internet path.** It can point to an internal router, VPN gateway, or security appliance. Subsequent routers decide whether a path to the destination exists.

A host can have multiple default routes (multiple NICs, Wi-Fi and Ethernet, VPN, redundant routers) or no default route at all. Without a default route, a host can still communicate with networks **for which it has direct or specific routes**; it simply lacks a default path to destinations without explicit routes.

**Terminology distinction:** "Gateway" in software systems can also refer to an API gateway, application gateway, or proxy. This lesson covers the **default IP gateway** in routing. Other appliances or software may perform both roles, but they are distinct functions.

## 3. Example Network Diagram and Initial Data

Suppose a lab system is segmented into two networks:

| Component | IP / Prefix | Role |
| --- | --- | --- |
| Client A | 10.10.10.25/24 | User workstation in VLAN 10 |
| Gateway on VLAN 10 | 10.10.10.1/24 | Router R, gateway to User network |
| Gateway on VLAN 20 | 10.20.20.1/24 | Router R, gateway to App network |
| Server B | 10.20.20.50/24 | Web/API server in VLAN 20 |
| Client C | 10.10.10.80/24 | Another host on the same network as A |

Addresses **10.10.10.0/24** and **10.20.20.0/24** are private lab examples only. Illustrative path:

~~~mermaid
flowchart LR
    subgraph U["VLAN 10 — User: 10.10.10.0/24"]
      A["Client A: 10.10.10.25"]
      C["Client C: 10.10.10.80"]
      GU["Router R: 10.10.10.1"]
    end
    subgraph S["VLAN 20 — App: 10.20.20.0/24"]
      GS["Router R: 10.20.20.1"]
      B["Server B: 10.20.20.50"]
    end
    A -->|"Send frame to gateway MAC"| GU
    GU -->|"Router routes across to VLAN 20"| GS
    GS -->|"New frame to MAC of B"| B
    A <-.->|"Same subnet: direct"| C
~~~

In this lab, R has the necessary routing interfaces, IP forwarding is enabled, and firewall policy permits the test flow. Connections could still be blocked by a host firewall on the destination; **having a route does not mean access is permitted**.

On Client A, a simple IPv4 routing table might show:

~~~text
Destination         Next hop       Interface
10.10.10.0/24       on-link        eth0
0.0.0.0/0           10.10.10.1     eth0
~~~

On Server B, a route must exist to send return traffic back to 10.10.10.0/24, such as default gateway 10.20.20.1. **The return path is essential:** A may deliver packets to B, yet a TCP session still fails if B lacks a return route or policy blocks it.

## 4. How Does a Packet Traverse the Default Gateway?

### 4.1. Same-Network Case: A Sends to C

Client A wants to send to **10.10.10.80**. Per its /24 address, A has a direct route to **10.10.10.0/24**. The OS selects this route:

1. A checks its routing table and sees 10.10.10.80 is on link eth0.
2. A checks its neighbor cache; if no mapping exists, it uses **ARP** (IPv4) to ask for the MAC of **10.10.10.80**.
3. A builds a frame whose **destination MAC is C's MAC**, while the destination IP inside the packet remains **10.10.10.80**.
4. The switch forwards the frame within the Layer 2 domain; the default router **does not need to participate** in this IP path.

Being "on the same network" here depends on **route selection outcome and link reachability**, not simply eyeballing the first digits of an IP. A wrong subnet mask, special route config, or VLAN mismatch can cause communication to fail.

### 4.2. Cross-Network Case: A Sends to B

Client A wants to reach **10.20.20.50**. Without a more specific route, the OS selects **0.0.0.0/0 via 10.10.10.1**.

1. A determines the **final destination IP remains 10.20.20.50**, while the **next hop** for the first hop is **10.10.10.1**.
2. A uses ARP to resolve the MAC of gateway **10.10.10.1** (it does not look up B's MAC in the remote subnet).
3. A encapsulates the IP packet into a frame with **A's source MAC** and the **destination MAC of the gateway's VLAN 10 interface**.
4. R receives the frame, strips the first-hop link layer, looks up R's own routing table, decrements IPv4 **TTL** (or IPv6 **Hop Limit**), and forwards if route and policy permit.
5. R sees B is on directly connected network **10.20.20.0/24**, resolves B's MAC via ARP on VLAN 20, and creates a **new frame** to send to B.
6. B processes the packet and sends a reply according to B's routing table; on the return path, R forwards back to A.

| Attribute | A → R (Hop 1) | R → B (Hop 2) |
| --- | --- | --- |
| Source IP | 10.10.10.25 | 10.10.10.25 |
| Destination IP | 10.20.20.50 | 10.20.20.50 |
| Source MAC | A's MAC | R's VLAN 20 interface MAC |
| Destination MAC | R's VLAN 10 interface MAC | B's MAC |
| TTL | Value set by A | Typically decremented by one when R forwards |

This table assumes **standard IP routing without NAT or tunnels**. NAT or VPN encapsulation can alter what is observed; those mechanisms must be analyzed separately.

**Key takeaway:** the default gateway only changes *where the frame is sent on the next hop*. In normal IP routing, it **does not change the destination IP into the gateway's IP** and does not automatically translate the source IP. Do not confuse the **next-hop address** with the **final destination address**.

### 4.3. What Is Different with IPv6?

Route selection logic mirrors IPv4, but instead of ARP, devices use ICMPv6-based **Neighbor Discovery (ND)** to find and maintain neighbors; hosts typically learn default routers via **Router Advertisements (RA)**. Example:

~~~text
default via fe80::1 dev eth0 proto ra
2001:db8:10:10::/64 dev eth0
~~~

Address **fe80::1** is link-local; it must be bound to the right interface because multiple independent links can use link-local addresses of the same form. ICMPv6 ND/RA plays an essential role, so indiscriminately blocking all ICMPv6 can break neighbor discovery or the default route.

## 5. Which Route Does a Device Pick First?

The OS consults its routing table and normally prefers **longest prefix match**: the route matching the greatest number of prefix bits toward the destination is evaluated first. When multiple competing routes have the same specificity, metrics, route preference, ECMP, and OS routing policies can affect selection. On systems with multiple routing tables (policy routing), rules can determine which table is consulted first.

Suppose a host has this table:

~~~text
10.10.10.0/24       dev eth0                 # directly connected
10.20.20.0/24       via 10.10.10.254 dev eth0
0.0.0.0/0           via 10.10.10.1   dev eth0
~~~

| Destination IP | Selected Route | Why? |
| --- | --- | --- |
| 10.10.10.80 | 10.10.10.0/24, direct | /24 is more specific than /0 |
| 10.20.20.50 | 10.20.20.0/24 via 10.10.10.254 | /24 is more specific than /0 |
| 203.0.113.25 | 0.0.0.0/0 via 10.10.10.1 | No more specific matching route |

Address **203.0.113.25** is in a documentation block; used for illustration only, not a real Internet service. Router **10.10.10.254** in the example is a hypothetical alternate next hop that must actually exist and have a path to 10.20.20.0/24 for that route to work.

Three rules follow from this:

- The default gateway **is not used** if a more specific matching route exists.
- Adding a static route can divert a flow through a different router even though the default gateway remains unchanged.
- Having a default gateway **does not guarantee** that the destination network exists, that the router can forward to it, or that the firewall permits it.

If two default routes coexist, inspect **metric/priority, interface, routing policy, and actual link state**. Do not conclude "Wi-Fi always beats Ethernet" or vice versa; route selection depends on system configuration.

## 6. Where Is the Default Gateway Configured?

### 6.1. IPv4: Manual or DHCP

A host can receive its IP address, subnet mask, and default router via DHCP. In DHCPv4, **Router Option (Option 3)** lists routers on the subnet; other route options, such as **Classless Static Route Option (Option 121)**, can alter how hosts install routes when the client supports them. A host can also use static configuration set by an administrator.

Logical configuration example:

~~~text
IPv4 address:    10.10.10.25
Subnet mask:     255.255.255.0
Default gateway: 10.10.10.1
DNS resolver:    10.10.40.53
~~~

In standard configurations, gateway **10.10.10.1** must be a next hop reachable on the eth0 link. Mistakenly entering **10.20.20.1** as the gateway for a host in **10.10.10.0/24** typically prevents the device from resolving the next hop on the link. Special cases exist using routes to a gateway or "on-link" settings, but these require explicit understanding and configuration rather than being assumed by default.

### 6.2. IPv6: Router Advertisement

In IPv6, hosts normally learn default routers via **RA**; RAs include a router lifetime and related information. DHCPv6 can assign addresses or other options, but **standard DHCPv6 does not serve as a default-router option provider like DHCPv4 Option 3**. Hosts can have multiple default routers learned from multiple RAs and adjust selection as routers expire.

Because the default route can come from the network, **autoconfiguration sources are a trust boundary**: an invalid DHCPv4 server or rogue RA can cause hosts to choose the wrong outbound gateway.

### 6.3. Redundant Gateways and Virtual Addresses

Enterprise networks typically avoid making a single physical router a single point of failure. Gateway redundancy mechanisms such as VRRP/HSRP can provide a **virtual gateway IP** and failover procedures across multiple devices. Workstations still use one logical gateway IP while the active router receives and forwards traffic.

**Gateway redundancy alone does not guarantee end-to-end connectivity:** downstream paths, return paths, firewall state synchronization where needed, and application failover behavior must also be verified.

## 7. Distinguishing Default Gateway from Easily Confused Components

| Component | Primary Function | Relationship to Default Gateway |
| --- | --- | --- |
| **DNS resolver** | Turns domain names into resolution data like IP addresses | DNS finds the **destination**; routing decides **which path to take**. DNS server need not match the gateway. |
| **DHCP** | Assigns network configuration automatically | DHCP can advertise the gateway IP; DHCP itself does not forward application packets. |
| **Router** | Selects paths and forwards packets across IP networks | A router often serves as a host's default gateway, while also handling other routes. |
| **Firewall / ACL** | Permits or blocks flows per policy | May reside on the router/gateway or elsewhere; having a route does not imply permission. |
| **NAT** | Translates addresses or ports per rules | May occur on an egress gateway, though routers do not perform NAT by default. |
| **VPN** | Creates tunnels and protects traffic over intermediate networks | VPNs can add specific routes, replace the default route, or use split/full tunnel. |
| **Proxy / API gateway** | Application-layer intermediary | Can be the destination of a TCP/TLS connection; distinct from an IP-layer next hop. |

For example, a **split-tunnel VPN** sends only traffic to internal subnet **10.20.20.0/24** through the tunnel, while other destinations continue using the access network's default gateway. With a **full tunnel**, most or all appropriate traffic is routed through the VPN per policy, sometimes with exceptions so the VPN endpoint itself remains reachable. When troubleshooting VPN issues, check installed routes and priorities; **having a connected VPN icon** does not prove packets are traversing the tunnel.

In the cloud, subnet/VPC routing tables may use a **target object** such as an Internet gateway, NAT gateway, transit gateway, or virtual appliance for the default route. These objects differ from how physical hosts specify a next-hop IP, yet still express the same principle: "if no more specific route matches, follow the default route." Cloud firewalls, security groups, NACLs, and application permissions still govern whether traffic is allowed.

## 8. Inspecting the Default Gateway in Practice

### 8.1. On Linux

The commands below are primarily **read-only inspection**, suitable for lab hosts. Replace interface name **eth0**, IPs, and hostnames to match your environment.

~~~bash
# Addresses/masks on each interface
ip -4 addr show
ip -6 addr show

# IPv4 and IPv6 routing tables
ip -4 route show
ip -6 route show

# Actual route the OS chooses for two destination IPs
ip -4 route get 10.10.10.80
ip -4 route get 10.20.20.50

# ARP/ND neighbor cache state
ip -4 neigh show
ip -6 neigh show

# Test reachability (ICMP may be filtered)
ping -c 3 10.10.10.1
ping -c 3 10.20.20.50

# Observe hops; * may indicate routers blocking or not replying to probes
traceroute -n 10.20.20.50
~~~

**Illustrative** sample output, not output run on the learner's machine:

~~~text
$ ip -4 route show
default via 10.10.10.1 dev eth0
10.10.10.0/24 dev eth0 proto kernel scope link src 10.10.10.25

$ ip -4 route get 10.20.20.50
10.20.20.50 via 10.10.10.1 dev eth0 src 10.10.10.25

$ ip -4 route get 10.10.10.80
10.10.10.80 dev eth0 src 10.10.10.25
~~~

The line with **via 10.10.10.1** is evidence the host intends to send the packet through the gateway. The line showing only **dev eth0** indicates the destination is treated as directly reachable on that link. **ip route get** shows the host's decision; it does not prove the gateway can actually forward or that the destination will reply.

When authorized to capture traffic in a lab, observe ARP and ICMP:

~~~bash
# Capture only within a lab network you manage
sudo tcpdump -ni eth0 -c 30 'arp or (icmp and (host 10.10.10.1 or host 10.20.20.50))'
~~~

To inspect frame destination MAC details, add the tool's Ethernet header flag (e.g., **tcpdump -e**) or view Ethernet II in Wireshark. With TLS, do not expect to see plaintext application payloads.

### 8.2. On Windows

~~~powershell
# Inspect DHCP or static IP and gateway config
ipconfig /all

# List routes and interfaces
route print
Get-NetRoute -AddressFamily IPv4

# Trace path and inspect ARP/neighbor table
tracert -d 10.20.20.50
arp -a
Get-NetNeighbor -AddressFamily IPv4

# Test a TCP session to an application port in the lab
Test-NetConnection 10.20.20.50 -Port 443
~~~

Do not interpret **PingSucceeded=False** or asterisks in traceroute as sole proof of a missing route: ICMP may be filtered or rate-limited by firewalls. Combine **routes**, **neighbors**, **firewall logs**, service state, and TCP/HTTPS tests to isolate faults.

### 8.3. Changing the Gateway in a Lab

Misconfiguring a default route can sever remote access to the machine being administered. Therefore, only make changes in an **isolated VM/lab with recovery console access** or under an approved network change procedure. A common Linux command:

~~~bash
# EXAMPLE FOR LAB VM ONLY: replace IPv4 default route
sudo ip route replace default via 10.10.10.1 dev eth0

# Verify after the change
ip -4 route show
ip -4 route get 10.20.20.50
~~~

This command changes runtime state; configuration may be overwritten by network managers (NetworkManager, netplan, systemd-networkd, or DHCP) or lost on reboot. For persistent changes, use the configuration tool supported by the managed environment.

## 9. Diagnostic Workflow When "Traffic Cannot Leave the Network"

Follow this order so gateway issues are not confused with application errors:

| Step | Check | Symptoms / Hypotheses |
| --- | --- | --- |
| 1. Host config | IP, prefix, interface, link state, VLAN | Wrong subnet mask or down interface causes wrong path selection. |
| 2. Route selection | ip route get / route print | Missing route, wrong default route, more specific VPN route taking precedence. |
| 3. Next hop | ARP/ND, neighbor state, switch port | Host cannot resolve next-hop MAC or is on wrong VLAN. |
| 4. Gateway | Interfaces/routes/forwarding, firewall, deny logs | Gateway receives packet but lacks route or policy blocks it. |
| 5. Return path | Routes on remote server/router, NAT state | Packet reaches destination, but reply takes wrong path or is blocked. |
| 6. Service | DNS, TCP/UDP port, TLS, app authentication | Network path may be fine while the service still fails. |

### Example A — Same VLAN Works, Different VLAN Fails

Client A can ping 10.10.10.80 but cannot connect to 10.20.20.50. Check **route get**: if it selects **via 10.10.10.1**, next verify neighbor state for 10.10.10.1, forwarding config, and rules between VLAN 10 ↔ VLAN 20. If A transmits but B does not reply, check routes and host firewall on B.

### Example B — IP Works, Domain Name Fails

If an appropriate HTTPS check by IP proves connectivity while name resolution fails, check **DNS resolvers**, queries, and DNS policies. Note that HTTPS access by raw IP can fail due to **TLS certificate/SNI hostname mismatch**; do not jump to the conclusion that routing is broken.

### Example C — After Enabling VPN, Some Destinations Take Another Path

Compare **routing tables before/after VPN**, especially specific prefixes and default route metrics. With split tunneling, an internal network can go through the VPN even though the default route still points to the Wi-Fi router; with full tunneling, the default route may be replaced or split into effectively covering prefixes. Check the route to **each specific destination IP** rather than looking only at the gateway shown in OS UI.

### Example D — Client Sends SYN, Sees No SYN-ACK

Outbound traffic went partway, yet the fault may lie in an intermediate firewall, a non-listening application, blocked replies, or an **incorrect return route**. Collect flow logs/captures on both sides or at the gateway if authorized. Do not add broad allow-all-ports rules just to test an unconfirmed hypothesis.

## 10. Why Is the Default Gateway a Sensitive Security Point?

Because the gateway commonly sits at the **boundary between subnets or between internal and external networks**, its position directly affects traffic visibility and control. However, hosts may have other routes bypassing the default gateway; therefore, **controlling the gateway alone is not sufficient to protect all traffic**.

### 10.1. Key Risk Scenarios

| Risk | What Can Happen | Appropriate Defenses |
| --- | --- | --- |
| **Rogue DHCP** | Unauthorized device serves IPv4 config, supplying a malicious default gateway or DNS. | DHCP snooping on supported switches, trusted port designation, 802.1X/NAC, lease and change monitoring. |
| **ARP spoofing/poisoning** | Host is tricked into mapping the gateway IP to another device's MAC; traffic may be redirected, eavesdropped where possible, or disrupted. | Dynamic ARP Inspection (DAI), DHCP snooping bindings, IP Source Guard where appropriate, L2 segmentation, and end-to-end encryption. |
| **Rogue IPv6 RA** | Host learns `::/0` route or network config advertised by a rogue device. | RA Guard at appropriate access points, port/device controls, RA monitoring, and proper IPv6 configuration. |
| **Compromised gateway** | Attacker modifies routes, ACLs, NAT, DNS forwarding, or disrupts service. | Isolate management plane, admin MFA/RBAC, patching, config backups, audit logs, and change monitoring. |
| **Overly broad routes/ACLs** | Users reach unnecessary subnets or services, increasing lateral movement risk. | Segmentation, zone default-deny, least-privilege rules, allow/deny testing, logging. |
| **Uncontrolled egress paths** | Compromised host communicates externally via gateway or poorly monitored secondary paths. | Egress filtering, DNS security, proxy/secure gateway per design, and outbound traffic monitoring. |

**Limitations to keep in mind:** DAI normally relies on binding entries collected by DHCP snooping, so static-IP hosts may need explicit bindings/ARP ACLs; RA Guard must also be properly deployed on switches and ports that truly support it. These features reduce risk but do not replace application-layer authentication and encryption.

### 10.2. Path of a Gateway Spoofing Attack

From a threat modeling perspective, an unauthorized machine appearing in the User VLAN may try to make Client A **pick the wrong next hop** via invalid DHCP responses, rogue RAs, or poisoned ARP mappings. Outcomes can include connectivity loss, routing through an unapproved device, or metadata exposure. In that model:

1. **Assets:** integrity of routing decisions, connection availability, and exchanged data.
2. **Trust boundary:** Layer 2 network control signals (DHCP/ARP/RA) arriving from devices on the same link.
3. **Control surface:** access switches, NAC, gateway config, firewalls, DNS/TLS, and endpoint management.
4. **Evidence:** changing gateway/DNS addresses, fluctuating IP–MAC mappings, DHCP/RA records, DAI/RA Guard alerts, changing traceroute paths, and switch logs.

The purpose of this analysis is to **detect and prevent misconfigurations/spoofing in networks you are authorized to administer**. Never attempt ARP, DHCP, or RA spoofing on networks belonging to others.

### 10.3. Gateway, Firewall, and Zero Trust

The default gateway provides a **control point between network zones**: a router/firewall can deny **User → Database** while allowing **App → Database** on the proper port. However, IP/port-only policies do not verify who the user really is, whether the device is trustworthy, or which application actions the user is authorized to perform.

A Zero Trust architecture adds **identity verification, device posture, resource-level permissions, policy decisions, enforcement points, and continuous context-aware monitoring**. Routers/gateways remain valuable for segmentation and east–west filtering; simply being "on the LAN" should never grant data access.

Minimal logical policy example:

~~~text
ALLOW  src=User subnet       dst=App gateway     service=HTTPS      purpose=web access
ALLOW  src=App workload      dst=Database        service=DB port    purpose=app data
DENY   src=User subnet       dst=Database        service=any        purpose=segmentation
DENY   src=unapproved source dst=Management      service=any        purpose=least privilege
~~~

This is an **intent description**, not vendor-specific firewall configuration syntax. Rules must be applied where the path is actually observed; if a host has extra NICs, VPNs, cloud peering, or static routes, those paths must also be checked so none are missed.

## 11. Lab Exercise: Identifying and Protecting the Default Gateway

### 11.1. Preparation

Use a VM environment or lab you have permission to administer. Prepare Client A (10.10.10.25/24), Router R (10.10.10.1/24 and 10.20.20.1/24), and Server B (10.20.20.50/24). Virtual switches/VLANs may be required. On R, enable IP forwarding and configure intentional firewall rules; on B, configure a return route via 10.20.20.1. **Do not use production addresses or alter production routes** for this exercise.

### 11.2. Practice Milestones

| Milestone | Task | Passing Evidence |
| --- | --- | --- |
| **A — Inventory** | Check IP/prefix, default route, ARP/ND on A and B. | Record of source addresses, next hops, interfaces, and return routes. |
| **B — Comparison** | Access C on the same subnet and B on a different subnet. | For C: on-link; for B: next hop R, backed by `route get` and ARP evidence. |
| **C — Frame observation** | Capture packets on A and, if authorized, on both ports of R. | Destination IP stays unchanged across router forwarding; destination MAC changes per hop. |
| **D — Block testing** | Set rules permitting only the required app flow between User and App. | Log showing allowed traffic on the right port and blocked traffic on a disallowed port. |
| **E — Safe fault simulation** | In a lab VM with recovery console, test an invalid gateway/route config and recover. | Document symptoms, expected route, neighbor state, and recovery steps. |
| **F — Security review** | Inventory where rogue DHCP/RA/ARP could arrive and protective switch features. | Table of risks, mitigations, limitations, and expected logs/tests. |

A good report includes **a path diagram, both actual routing tables, route lookup output, an ARP/ND trace, allow/deny tests, and a return-path explanation**. A screenshot of "ping succeeded" is not enough to prove the default gateway was selected and the network is segmented.

## 12. Self-Check Scenarios with Solutions

**Question 1.** Client 10.10.10.25/24 has default gateway 10.10.10.1. When sending to 10.10.10.99, whose MAC does it use?

**Solution:** Assuming direct route 10.10.10.0/24 takes precedence and both hosts share the link, the client resolves the MAC **of 10.10.10.99**; the default gateway does not participate in forwarding that packet.

**Question 2.** A client has route 10.20.20.0/24 via 10.10.10.254 and default gateway 10.10.10.1. Where does a packet to 10.20.20.50 go?

**Solution:** The host selects **10.10.10.254** because the /24 route is more specific than /0. For the connection to succeed, next hop .254 must have a valid forward path and return path.

**Question 3.** A host has no default route yet still connects to 10.10.10.80. Is that a contradiction?

**Solution:** No. The host still uses its direct same-subnet route; the default route is only a fallback when no more specific route matches.

**Question 4.** After joining guest Wi-Fi, IPv6 routes through an unexpected router even though the DHCPv4 gateway is correct. What should be checked?

**Solution:** Check the **IPv6 default route and RA**, the RA source, Wi-Fi segmentation config, and RA Guard. The DHCPv4 gateway does not govern IPv6 routing.

**Question 5.** A client can ping its gateway but cannot reach an HTTPS server on another VLAN. Is the claim "the gateway works, so it cannot be a network issue" correct?

**Solution:** False. Pinging the gateway verifies only part of the path. You must check R's routing/forwarding, firewalls on R and B, the return route, TCP, TLS, and the application.

**Question 6.** The gateway already blocks User → Database directly. Why is authentication still needed between App and Database?

**Solution:** If App is compromised, an attacker can leverage the permitted App → Database path. Service identity restriction, DB permissions, connection protection, and monitoring are required in addition to network segmentation.

## 13. Takeaways and References

**Mental checklist when encountering a packet:** **Destination IP → routing table lookup → select next hop/interface → resolve neighbor MAC → send frame → router checks route/policy → return path**.

- **Default gateway** is the fallback route for destinations without a more specific route; it is not another name for DNS, NAT, firewall, or "the Internet."
- When traversing a gateway, **MAC addresses change per hop**, while **source/destination IPs normally stay unchanged** unless NAT or another translation/encapsulation mechanism intervenes.
- **ARP (IPv4)** and **Neighbor Discovery (IPv6)** resolve or confirm the next hop on the local link; never confuse the next hop with the final IP destination.
- **A valid route does not guarantee connectivity**: forwarding, firewall policy, service state, and the return path also determine the outcome.
- In network security, DHCP/ARP/RA controls, segmentation, ACLs, egress filtering, logging, and identity-based access policies limit impact when a default gateway is misconfigured or abused.

Standard references for deeper study:

1. **RFC 1122 — Requirements for Internet Hosts: Communication Layers:** IP host principles and gateway interaction.
2. **RFC 1812 — Requirements for IP Version 4 Routers:** IPv4 router forwarding duties and behavior.
3. **RFC 2132 — DHCP Options and BOOTP Vendor Extensions:** defines DHCPv4 options, including Router Option.
4. **RFC 3442 — The Classless Static Route Option for DHCPv4:** represents specific routes delivered by DHCP.
5. **RFC 4861 — Neighbor Discovery for IP Version 6:** RA, default router, neighbor discovery.
6. **NIST SP 800-207 — Zero Trust Architecture:** separating network location from identity/context-based access decisions.

When applying to specific devices or clouds, consult vendor documentation for your exact version because metric selection, route enforcement, and firewall behavior vary across platforms.
