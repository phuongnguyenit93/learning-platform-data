# Checking Forwarding Between On-Premises Networks, VPNs, and Cloud Networks

Seeing a VPN tunnel show **Connected/Up** does not guarantee an office workstation can reach a cloud server. Packets must still be sent by the source host to the right gateway, forwarded by internal routers, matched by tunnel policies, transmitted across the VPN, received by the cloud, and routed to the service subnet; replies must then return along a valid path. At any hop, route errors, firewalls, NAT, overlapping address ranges, DNS resolution, MTU, or asymmetric path selection can cause timeouts.

This lesson belongs to the **Routing** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to practice the workflow from symptom and impact descriptions to DNS, IP, routing, TCP, TLS, HTTP, log, and packet measurements, thereby **isolating the cause with evidence** instead of changing configs by guesswork.

> **Example scope:** the name `app.internal.example` and ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` are reserved for documentation, not live Internet servers for real testing. Private IPs `10.24.8.0/24`, `10.70.0.0/16`, and `172.31.255.0/30` create a hypothetical lab topology only. Replace everything with authorized addresses and services.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Map the **bidirectional** path from a LAN client through gateways/routers, VPNs, and cloud route tables/attachments to an application server.
2. Distinguish a VPN **control plane** coming up (IKE, SA, BGP neighbor, handshake) from the **data plane** actually transporting packets for a specific prefix and protocol.
3. Verify addresses, prefixes, longest-prefix match, static routes/BGP, route propagation, policy routing, subnet-associated route tables, return routes, and NAT points.
4. Distinguish blocks by firewall/site ACLs, cloud security policies, subnet ACLs, and host firewalls from route-selection faults; never assert a cause from a timeout alone.
5. Select capture points before and after tunnels, match pre-/post-NAT tuples, and read network/cloud logs to pinpoint the last boundary where the flow was seen.
6. Troubleshoot hard scenarios: split tunnels, overlapping CIDRs, MTU/MSS, BGP failover, asymmetric routes, private/public DNS, and IPv4/IPv6.
7. Write a report with a timeline, evidence, scoped conclusions, and confirmation tests from the affected client itself.

## 2. Sample Topology: LAN → VPN → Cloud

Suppose an organization has a LAN at branch A and a virtual private network in the cloud:

| Component | Illustrative Value | Role |
| --- | --- | --- |
| Client C | `10.24.8.42/24` | User workstation at the office |
| LAN Gateway | `10.24.8.1` | Default gateway for C |
| Site VPN gateway | Has LAN and WAN interfaces; tunnel `vti0` if route-based VPN | Routes `10.24.8.0/24` toward the cloud |
| Cloud private network (VPC/VNet) | `10.70.0.0/16` | Cloud address space |
| Application subnet | `10.70.2.0/24` | Hosts the server |
| Server S | `10.70.2.20:443` | HTTPS service in the cloud |
| Hostname | `app.internal.example` | Internal DNS record must point to expected target |
| Site/cloud tunnel IPs (if using VTI) | `172.31.255.1/30` and `172.31.255.2/30` | Example *inner* tunnel addresses; depends on implementation |
| Outer VPN peer IPs | `203.0.113.10` and `198.51.100.10` | Example public IPs of both VPN endpoints |

```mermaid
flowchart LR
    C["Client C<br/>10.24.8.42"] --> L["LAN router<br/>10.24.8.1"]
    L --> V["Site VPN gateway<br/>route + firewall"]
    V == "IPsec / WireGuard tunnel" ==> G["Cloud VPN attachment<br/>routing domain"]
    G --> R["Cloud route tables<br/>subnet 10.70.2.0/24"]
    R --> P["Security policy<br/>cloud subnet / VM"]
    P --> S["Server S<br/>10.70.2.20:443"]
    N["Internal DNS resolver"] -. "private A/AAAA" .-> C
```

The **C → S** path requires independent decisions:

1. C resolves the hostname to `10.70.2.20` and routes to `10.24.8.1` or the designed gateway.
2. The router/site gateway selects VPN for `10.70.0.0/16` (or a more specific prefix). Firewalls permit `10.24.8.42 → 10.70.2.20:443`.
3. The tunnel can transport packets for this prefix; IPsec selectors, WireGuard AllowedIPs, BGP/static routes, and NAT do not drop the flow.
4. The cloud VPN endpoint/attachment receives the **inner-tunnel** packet, the relevant route table delivers it to subnet `10.70.2.0/24`, and network/host policies accept it.
5. Server S replies to `10.24.8.42` (or post-SNAT IP). The cloud route table and attachment for the **source network** must direct replies back to the right VPN; the site gateway forwards back to the LAN.

A commonly missed detail: **routes on the LAN gateway, routes on the VPN attachment, and routes on the cloud subnet can live in three separate tables**. A valid route in one table does not substitute for the others. Cloud providers may also add routing layers like transit gateways/hubs, virtual network gateways, route distribution, or appliances; inspect the **exact effective route table bound to the flow**.

## 3. How Much Does "Tunnel Up" Actually Prove?

A tunnel can operate at the security-establishment layer while failing to carry traffic for a prefix. Distinguish:

| Observation | Confirmed | Not Yet Proven |
| --- | --- | --- |
| IKE/IPsec peer is established | Both ends negotiated some/all needed SAs per implementation | Routes, LAN/cloud selectors, and bidirectional data work |
| IPsec CHILD_SA exists | Data SA/policy exists for the negotiated selectors | Client packets actually match selectors, pass filters, and reach VM |
| WireGuard shows a recent handshake | Both peers exchanged a handshake | AllowedIPs, routes, firewalls, and app replies are right |
| BGP neighbor `Established` | BGP session is active | Needed prefixes are advertised, received, unfiltered, and installed in FIB |
| Route to `10.70.0.0/16` exists in table | Control plane has a seemingly valid path | Selected path is the right tunnel, tunnel passes packets, return path works |
| VPN "bytes sent" counter increases | Some traffic entered the VPN mechanism | That it is the **target app flow** and the cloud received it |
| `ping` across tunnel succeeds | ICMP to one target replied during measurement | TCP/443, TLS, hostname, and all subnets work |
| `curl` from VPN gateway to S succeeds | Gateway itself can originate a flow to S | **Transit** flows from C with another source are forwarded |

A **policy-based** VPN can use IPsec XFRM/traffic selectors with no visible `vti0` interface. With a **route-based VPN**, routes point to a tunnel interface or attachment. These two architectures do not use identical verification commands; determine the deployment type before reading routing tables and pcaps.

## 4. Step 0: Describe Symptom and Scope

Do not start with "VPN is green yet cloud is down." Rewrite into measurable terms:

> "09:17–09:23 ICT, C (`10.24.8.42`, branch A LAN) times out on TCP/443 to `10.70.2.20`; C reaches internal DNS and LAN services. A VM in the same cloud subnet reaches S fine. VPN monitoring shows established. Have not verified the return route from cloud back to `10.24.8.0/24`."

Minimum details to collect:

- **Source, destination, protocol:** actual source IP, post-DNS destination IP, port, TCP/UDP, URL/Host/SNI/method when TLS/HTTP applies.
- **Location and timing:** site/SSID/VLAN, cloud region/VPC/VNet/subnet, UTC or ISO 8601 with offset; start time and frequency.
- **Scope:** one client, entire subnet, one site, one cloud subnet, one region, IPv4 vs. IPv6; one HA tunnel or both.
- **Recent changes:** route propagation/BGP policies, new prefixes, security groups/NACLs/NSGs, firewalls, NAT, VPN peers, DNS, failover, or deployments.
- **Controls:** another client on the same VLAN; source at another site; VM in the same cloud subnet; another service in the cloud; comparable destination IP/port.
- **Accessible components:** site router, VPN device, cloud route tables, flow logs, host firewalls, server logs, packet capture tools.

A failure and a success several minutes apart may reflect failover or load shifts. Measure in the **same time window** and record specific conditions.

## 5. Routing Principles: Prefix, Next Hop, and Effective Tables

Routers primarily decide paths using **longest-prefix match**: a route with a longer prefix is more specific and preferred for a given destination IP. Among routes with identical prefix, protocol/priority/metric/policy determines which is chosen depending on platform. Do not explain every route selection solely as "lowest metric" without inspecting route origin, routing table, VRF, policies, and forwarding plane.

Suppose the site gateway has:

```text
10.24.8.0/24    directly connected via lan0
10.70.0.0/16    via VPN tunnel
10.70.2.0/24    via WAN/default  (wrong route, more specific)
0.0.0.0/0       via ISP next hop
```

Packets to `10.70.2.20` match `10.70.2.0/24`, which is longer than `10.70.0.0/16`, so they may **bypass the VPN** even though `10.70.0.0/16` exists. Simply "having a VPN route" is not enough; check the **route actually selected for the real destination IP**.

### 5.1. Three Route Types Often Requiring Correlation

| Route | Where Is It Needed? | If Missing or Wrong |
| --- | --- | --- |
| Client → gateway and site → cloud prefix | Client LAN, router/site VPN gateway, relevant firewalls | Packets fail to enter VPN or hit ISP/blackhole |
| Cloud VPN attachment → destination subnet | Cloud routing domain/attachment, hub/transit route table if present | Tunnel receives packets yet fails to forward to subnet/VM |
| Cloud subnet → LAN source network | Route table bound to S's subnet/egress; reverse hub/attachment | Server replies in the wrong direction or lacks return path |

In cloud architectures, routes on the **VM's subnet** usually govern **egress** for replies from the VM, while routes on the hub/VPN attachment control cross-network transit. Depending on provider, inbound traffic to a VM may follow separate attachment/route tables; do not assume one single route table controls both directions.

### 5.2. BGP Does Not Automatically Mean Routes Are Used

For dynamic VPN routing, verify each layer:

1. Is the BGP session `Established`? Peer IP/ASN and flap timestamps.
2. Does the site **advertise** LAN prefix `10.24.8.0/24` and **receive** cloud prefix `10.70.0.0/16`?
3. Are prefixes rejected by route-maps/filters/prefix-lists, max-prefix limits, communities, or cloud policies?
4. Did the route enter the **routing information base**, become best path, and enter the **forwarding information base**?
5. With two tunnels, which next hop is active? On failover, does forwarding shift cleanly in both outbound and return directions?

Example: BGP comes up with three older prefixes yet filters `10.24.8.0/24`. The tunnel stays up and old subnets work, while the new LAN subnet gets no replies. Findings point to **route propagation/advertisement for the new prefix**, rather than an IKE failure by default.

### 5.3. Policy Routing and Source-Selected Routes

On Linux, `ip route get 10.70.2.20` run **on the gateway** simulates traffic originated by the gateway itself. Transit traffic from `10.24.8.42` can be affected by `ip rule` entries matching source, mark, ingress interface, or VRF. Simulate the ingress context where applicable, then confirm with real packets on both sides:

```bash
# Read routes/policies on a Linux site gateway without modifying
ip -4 rule show
ip -4 route show table all

# Predict route when the gateway itself originates packets
ip -4 route get 10.70.2.20

# Simulate lookup for packets received from client on lan0
ip -4 route get 10.70.2.20 from 10.24.8.42 iif lan0
```

`ip route get` returns the kernel decision for the provided inputs; it **sends no real packets** and does not prove firewalls/tunnels/cloud policies pass traffic. With `fwmark`/VRF/namespaces or tunnels handled outside standard tables, include the relevant context.

## 6. Checking the Client: Does Traffic Reach the Site Gateway?

A fault blamed on the VPN can actually start at the source. On a Linux client:

```bash
ip -br addr
ip -4 route show
ip -4 route get 10.70.2.20
ip neigh

# Assuming internal hostname is configured, query A/AAAA
getent ahosts app.internal.example
```

In Windows PowerShell:

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
Get-DnsClientServerAddress
Resolve-DnsName app.internal.example -Type A
Resolve-DnsName app.internal.example -Type AAAA
Test-NetConnection 10.70.2.20 -Port 443
```

Check: does the client have the right prefix, default gateway, or dedicated route to the cloud; does egress traverse a **VPN client on the laptop itself** or a proxy; did DNS return the right private regional IP or a public/CDN address? Routes present on the client may come from a VPN client, corporate policy, or virtual adapter rather than going through the site gateway you are investigating.

**Check limitations:** gateway ping failure does not prove link down because ICMP can be filtered. A successful `Test-NetConnection -Port 443` confirms TCP to the tested target, not TLS or HTTP. If the cloud app sits behind a load balancer or TLS-terminating proxy, identify the real peer to test the right target.

### 6.1. Separating Private DNS from Routing

Split-horizon DNS / private DNS zones may return `10.70.2.20` from corporate resolvers while returning a different public IP externally. If host C uses the wrong resolver, it may send requests to the ISP even when VPN routes for `10.70.0.0/16` are right.

Record hostname, DNS server IP, and A/AAAA answers, and check application proxy/DoH settings. To **isolate DNS from the path to a known valid cloud IP**, use `curl` while preserving the hostname for HTTP Host and TLS SNI:

```bash
# Run only against an authorized backend/ingress IP supporting this hostname
curl -v --connect-timeout 3 --max-time 12 \
  --resolve app.internal.example:443:10.70.2.20 \
  'https://app.internal.example/health'
```

`--resolve` creates a temporary name mapping for that single `curl` invocation and **does not alter system-wide DNS**. With an HTTP proxy, the connection may still go to the proxy and not force the upstream IP as intended; check `curl -v` / proxy logs. Calling the raw IP URL `https://10.70.2.20/` alters SNI/hostname checks and is not equivalent.

## 7. Checking the Site Gateway and VPN Tunnel

This layer commonly produces "VPN is up yet one subnet fails." Take a config/telemetry snapshot **before making changes**:

- LAN interface, ingress VLAN, IP forwarding state, routes/policies, and route to `10.70.2.20` for source C.
- Tunnel endpoint, VPN type (route-based/policy-based IPsec, WireGuard, SSL/app VPN), phase/SA states, selectors/allowed prefixes.
- Forward firewall/zones, source–destination ACLs, post-NAT addresses if any.
- BGP neighbors, advertised/received/installed prefixes, active path choice across HA tunnels if any.
- Tunnel errors/rekeys, DPD/keepalives, directional packet/byte counters, timestamps, and drop logs; save counter **deltas** when needed.
- Public underlay to outer peer, ISP routing, allowed UDP/TCP/protocols for the actual VPN.

### 7.1. Linux: Basic Read-Only Status Tools

```bash
# IPv4 forwarding inside the right namespace/router
sysctl net.ipv4.ip_forward

# Addresses, interfaces, routes, and policies
ip -br addr
ip -4 route show table all
ip -4 rule show
ip -4 route get 10.70.2.20 from 10.24.8.42 iif lan0

# If Linux IPsec XFRM, view states and policies (requires appropriate privileges)
sudo ip xfrm state
sudo ip xfrm policy

# If using WireGuard, requires wg tools and appropriate privileges
sudo wg show
```

With strongSwan using `swanctl`, inspect SAs via `swanctl --list-sas` if installed and authorized. On dedicated appliances or cloud-managed VPNs, use the **vendor's official CLI/API/telemetry**; never interpret an empty Linux `ip xfrm` as "cloud VPN is down." On gateways with hardware offload, kernel counters may not reflect all packets.

`ip_forward = 1` only proves the kernel permits standard IPv4 forwarding in that namespace; it does not prove routes or firewalls allow the flow. In **policy-based** IPsec, packets may be handled by selectors/XFRM even without a visible tunnel interface; never assume `ip route` must point to `vti0`.

### 7.2. Outer VPN Path Differs from Inner Flow

An IPsec tunnel can use:

- **IKE:** commonly UDP/500 for SA setup control.
- **NAT-T:** commonly UDP/4500 when encapsulating ESP over UDP.
- **ESP:** IP protocol 50 without NAT-T encapsulation, depending on config and path.

WireGuard uses UDP on an **administrator-configured port** (e.g., 51820 in some deployments); do not assume every peer uses that port. **Inner** tunnel data still carries source IP `10.24.8.42` and destination IP `10.70.2.20` if not NATed inside; on the underlay, pcaps may show only **outer** packets between the two public VPN peers.

Thus, a log showing "UDP/4500 to peer works" only speaks to part of the underlay; it does not confirm an inner subnet passes through the tunnel. To verify, correlate **SAs/selectors, routes, counters, and pcaps** at both appropriate ends.

### 7.3. Site-Side Firewalls and NAT

| Case | What to Verify |
| --- | --- |
| LAN → VPN blocked at site | Forward policies/zones/ACLs for source `10.24.8.0/24`, dest `10.70.0.0/16`, port, and state |
| Firewall allows outbound, blocks return | State tracking, reverse rules, per-interface policies, asymmetric routing |
| Unintended SNAT applied | Source changed to another IP entering tunnel; cloud SG/route did not expect it |
| Policy-based VPN misses new prefix | Traffic selectors / local–remote network lists exclude the new subnet |
| Route-based VPN is up, cloud route hits WAN | More-specific route, policy route, tunnel metric/health check |
| Underlay reaches peer, inner tunnel fails | SAs/selectors, routes, keys/rekeys, MTU, inner policy/firewall, dataplane counters |

**Do not add SNAT to "fix a VPN."** If both sides use non-overlapping ranges and have bidirectional routes, routed VPNs can work **without NAT**, preserving true source IPs for ACLs/auditing. When NAT is required by design (e.g., overlapping address ranges), explicitly document pre-/post-NAT source/destination and maintain consistent routes/ACLs.

## 8. Checking Cloud: Attachments, Route Tables, and Policies

In the cloud, a VPN connection/peering/attachment showing `available` does not guarantee a VM in a subnet can reach the site LAN. Resource names vary by provider (VPC, VNet, transit gateway, virtual network gateway, hub), yet the engineering questions stay the same:

1. **Ingress:** did the cloud VPN attachment/hub receive the route for site prefix `10.24.8.0/24`? Is route propagation/association to the right table enabled and free of filters/blackholes?
2. **Path to destination:** from the VPN attachment/hub, is there a route to `10.70.2.0/24` tied to the right VPC/VNet/subnet holding S?
3. **Return path:** does the effective route table **bound to S's subnet** have a `10.24.8.0/24` route pointing to the right VPN/hub/attachment? Is there a more specific route pointing elsewhere?
4. **Cloud policies:** do security groups/NSGs, subnet ACLs/NACLs, cloud firewalls, and appliance routes permit the **exact source, destination, port, and replies**?
5. **Destination host:** do the host firewall, service listener, bound IP, local routes, VM gateway, instance state, and app logs align?
6. **Observability:** do VPC/VNet flow logs, gateway route diagnostics, tunnel counters, firewall deny logs, and server logs pinpoint where traffic stops?

### 8.1. Never Confuse Route Tables with Security Rules

| Component | Question to Answer | If Misconfigured |
| --- | --- | --- |
| VPC/VNet subnet route table | From a VM in this subnet, which target receives packets to `10.24.8.42`? | Replies hit NAT gateway/Internet/default or blackhole instead of VPN |
| VPN/hub/transit route table | Which attachment handles ingress/egress; are propagation & association right? | VPN is up yet hub cannot link to the right VPC/subnet |
| Security group / NSG | Inbound TCP/443 from which prefix; what is outbound/return policy? | Packets reach cloud yet policy blocks delivery to app |
| Subnet ACL/NACL | Stateless or stateful; rule order and ephemeral return ports per provider? | SYN passes yet SYN-ACK or return data gets filtered |
| Host firewall | Does OS allow TCP/443 and outbound replies? | Cloud rules allow yet VM still fails to receive/process request |
| Service / load balancer | Listener, health, target group, and actual backend? | TCP reaches edge yet another backend fails |

**Provider specifics:** for example, in AWS, security groups are stateful via connection tracking, whereas network ACLs are stateless and require explicit allowance for return/ephemeral ports. Other clouds model NSGs/firewalls differently; never mechanically apply AWS rules across every platform. Always inspect **effective rules/routes** attached to the actual VM or subnet.

A working path to **VM A in the same VPC** does not prove routes and rules to **VM S in another subnet** are right. Two subnets may bind different route tables or security policies.

### 8.2. What Do Flow Logs Tell You?

Flow logs can capture source–dest–port tuples, protocol, accept/reject, interface/ENI or subnet, timestamps, and byte/packet counts; exact fields vary by cloud and configuration.

- **ACCEPT** indicates the flow was permitted at the logging point per policy; it **does not prove** the process received the request, TLS succeeded, or HTTP returned `200`.
- **REJECT/DENY** at a specific point is valuable for isolation; verify post-NAT source, destination IP, port, and timestamp.
- **No record** does not prove packets never arrived: logs may be sampled, aggregated, field-limited, delayed, not enabled on the right interface, or dropped earlier.
- Correlate logs from instances, gateways, cloud firewalls, and VPN tunnels by **timestamp and pre-/post-NAT tuples**. With a load balancer or proxy, the source IP seen by the backend may be the proxy's address.

### 8.3. Checking Actual State from Host S

On an authorized Linux VM:

```bash
ip -br addr
ip -4 route show
ip -4 rule show

# Which path will replies to the LAN client take?
ip -4 route get 10.24.8.42

# Is the service listening on TCP/443? Run with appropriate permissions
ss -lnt
```

`ip route get` on the VM shows the VM's kernel decision; in the cloud, the network fabric applies route tables and policies outside the VM. Do not see a default route on the VM and conclude the cloud subnet will steer replies back over the VPN. `ss -lnt` showing a listener does not guarantee TLS, Host/SNI, or application responses work as expected.

## 9. Purposeful Multi-Point Observation

The goal is not to capture everywhere possible, but to place **two observation points on either side of a suspect boundary**.

| Observation Point | Useful Measurements | When to Move to Next Point? |
| --- | --- | --- |
| **A. Client LAN** | Source IP, DNS, route, TCP/443, `curl` TLS/HTTP | When packets pick the right site gateway yet service fails to reply |
| **B. Site gateway, LAN ingress** | Does SYN from `10.24.8.42` to `10.70.2.20` arrive? | If yes, inspect route/firewall/tunnel egress |
| **C. Site VPN inner egress** | Do inner packets enter tunnel; do SA/encap counters tick at the right time? | If yes, inspect cloud tunnel receive |
| **D. Cloud VPN/hub ingress** | Received/decrypted inner packet for prefix; which subnet route? | If yes, check cloud route tables/flow logs |
| **E. Cloud subnet/VM S** | Does VM receive SYN, send SYN-ACK, and have a working listener? | If VM sees request, investigate return path or application |
| **F. Return path S → C** | Do subnet/hub/site routes and NAT state match; where does SYN-ACK appear? | Isolate exact return segment and direction lost |

### 2-Way Test Matrix

| Test Source | Target S: `10.70.2.20:443` | Target T: Another Service in Same Cloud Region | Preliminary Interpretation |
| --- | --- | --- | --- |
| C on LAN `10.24.8.0/24` | Timeout | Succeeds | Possibly specific to subnet/backend/ACL/route or destination IP |
| Client on another LAN `10.24.9.0/24` | Succeeds | Succeeds | Suspect source prefix differences, route propagation, policy, or NAT |
| VM in same cloud subnet as S | Succeeds | Succeeds | Listener and local path to S likely work |

This is **hypothetical** data. Because different sources may use different post-NAT egress addresses, verify **actual destination and actual source** before inferring. Internal VM → S success does not prove the VPN works; C → T success proves **a different flow**, not the entire cloud range.

## 10. Layer-by-Layer Verification Command Set

The following commands are **read-only state checks or authorized service calls**, altering no network configuration. Replace interfaces, IPs, and service names with lab data.

### 10.1. Checking Routing and Service from the Client

On Linux:

```bash
ip -4 route get 10.70.2.20

# If traceroute is present and that probe type is permitted
traceroute -T -p 443 10.70.2.20

# Measure HTTP/TLS, recording peer IP and cumulative timings
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://app.internal.example/health'
```

On Windows:

```powershell
Get-NetRoute -AddressFamily IPv4 | Sort-Object DestinationPrefix, RouteMetric
Test-NetConnection 10.70.2.20 -Port 443
tracert 10.70.2.20

curl.exe -v --connect-timeout 3 --max-time 12 https://app.internal.example/health
```

`traceroute -T` (if supported by your tool build) sends TCP probes to port 443, whereas Windows `tracert` uses ICMP by default. Each probe type may traverse different paths or ACLs. Moreover, tunnels can hide inner hops, and `*` is not proof that application packets dropped at that hop.

`curl` timing variables are **cumulative milestones** from request start, not independent durations you can add together. `http=000` means no HTTP status was received; inspect stderr and exit code to separate DNS, TCP, TLS, and timeouts. Use `curl.exe` in Windows PowerShell to avoid the `curl` alias on older PowerShell versions.

### 10.2. Checking Inner/Outer Tunnel and Site-Side Routes

For a Linux route-based VPN assuming interface `vti0`:

```bash
# Relevant routes/counters only; do not toggle interfaces
ip -4 route get 10.70.2.20 from 10.24.8.42 iif lan0
ip -s link show dev lan0
ip -s link show dev vti0
ip -s link show dev wan0

# If using strongSwan/swanctl with permissions
sudo swanctl --list-sas

# If using FRRouting BGP daemon, view via vtysh when authorized
vtysh -c 'show bgp summary'
vtysh -c 'show bgp ipv4 unicast 10.70.0.0/16'
```

**Tool-dependent syntax:** `vti0` exists only in certain route-based VPNs; `swanctl` and `vtysh` may not be installed. Per-prefix BGP route lookup syntax depends on FRR version. If unavailable, use your gateway's official management API/CLI. Never interpret the absence of `vti0` as "IPsec is broken."

### 10.3. Capturing the Same Flow Across Boundaries

On an authorized Linux gateway:

```bash
# Terminal 1: frames/inner packets entering from client on LAN
sudo tcpdump -i lan0 -nn -s 0 -w site-lan.pcap \
  'host 10.24.8.42 and host 10.70.2.20 and tcp port 443'

# Terminal 2: for a route-based tunnel with an inner interface
sudo tcpdump -i vti0 -nn -s 0 -w site-tunnel-inner.pcap \
  'host 10.70.2.20 and tcp port 443'

# Terminal 3: underlay to VPN peer (e.g., public peer), outer traffic
sudo tcpdump -i wan0 -nn -s 0 -w site-vpn-outer.pcap \
  'host 198.51.100.10 and (udp port 500 or udp port 4500 or proto 50)'
```

Run captures **simultaneously during a brief reproduction window**, stopping with Ctrl+C once enough is captured. The outer filter matches IPsec IKE/NAT-T/ESP and **does not apply** to other VPNs such as WireGuard. With NAT, tuples on the inner LAN and tunnel/cloud may differ; with policy-based IPsec lacking `vti0`, pick the right kernel/SA/tunnel observation points.

Note that interfaces and offloading can make host captures look different from wire traffic. If captures miss SYN, double-check interfaces, filters, NAT, policy routing, and capture scope before claiming packets were dropped.

In Wireshark, use **display filters**:

```text
ip.addr == 10.24.8.42 && ip.addr == 10.70.2.20
tcp.port == 443 && ip.addr == 10.70.2.20
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
icmp
esp
isakmp
```

Wireshark display filter syntax differs from `tcpdump` BPF **capture filters**. Post-NAT or on the underlay, use the addresses visible at **that measurement point**. `esp` and `isakmp` may hide inner content when encrypted, or when the VPN uses UDP encapsulation or another format.

### 10.4. Correlating Logs Instead of Guessing Paths

| Log Source | Fields to Look For | Limitations |
| --- | --- | --- |
| Site firewall | Pre-/post-NAT src/dst, port, interface, rule/allow/deny, bytes | Aggregate counters may combine multiple flows |
| VPN gateway | SA/tunnel ID, peer, traffic selectors, encap/decap bytes, rekeys, DPD, failover | Tunnel status does not guarantee the exact flow |
| BGP/router | Adjacent peer, advertised/received prefixes, best/installed routes, withdrawals | Control-plane route does not prove data plane |
| Cloud VPN/hub | Attachment, effective/propagated routes, tunnel metrics, error/logs | Product-specific details and potential lag |
| Cloud subnet/ENI flow logs | Src/dst IP, protocol, port, allow/reject, timestamp | May be sampled/aggregated and lacks L7 insight |
| Server S | Firewall, listener, TCP resets, TLS, HTTP status, request ID | Absence of request log alone does not prove packet never reached VM |

**Match flows by timestamp, IP/port/protocol, and correlation IDs where present.** Site SNAT or a cloud proxy can cause server logs to show a source different from the original client. If a proxy accepts a request and opens a separate upstream connection, track **two distinct related connections** rather than assuming one continuous 5-tuple.

## 11. Distinguishing Outbound Path Loss from Return Path Loss

Practice reading pcaps/logs against these scenarios:

```mermaid
sequenceDiagram
    participant C as Client 10.24.8.42
    participant V as Site VPN gateway
    participant G as Cloud VPN / routing
    participant S as Server 10.70.2.20
    C->>V: TCP SYN :443
    V->>G: Inner SYN via tunnel
    G->>S: TCP SYN to subnet S
    S-->>G: TCP SYN-ACK to source
    G-->>V: Reply via cloud route & tunnel
    V-->>C: SYN-ACK to LAN
    C->>S: ACK, then TLS/HTTP over same path
```

| Last Boundary with Evidence | Bounded Interpretation | Next Check |
| --- | --- | --- |
| Client sends SYN, site LAN does not see it | Unconfirmed whether packet reached site gateway | Client routes, ARP/VLAN, client VPN, capture |
| Site LAN sees SYN, tunnel inner does not | Packet may be filtered or routed elsewhere before tunnel | Source-based route lookup, FORWARD rules, NAT/selectors, alternate interface |
| Site tunnel sends, cloud VPN sees no inner packet | Unconfirmed whether cloud received/decrypted | Underlay peer reachability, SAs/selectors, counters on both ends, MTU |
| Cloud VPN receives, VM sees no SYN | Fault likely in cloud routing/security/attachment or capture point | Hub/subnet route tables, cloud firewall/flow logs, VM capture |
| VM sees SYN, sends SYN-ACK, site receives none | Suspect return path: cloud subnet return route, NAT, tunnel, policy | Cloud egress/hub/SA counters, bidirectional pcaps |
| Site receives SYN-ACK, client does not | Reply traversed VPN to site, failed returning to LAN | Site FORWARD, NAT state, LAN routes, firewall, VLAN |
| Client completes TCP yet TLS/HTTP fails | TCP for test flow worked both ways | TLS SNI/cert, HTTP Host, proxy, application and logs |

**Important:** seeing SYN on the VM only confirms packets reached the VM's capture point. If the VM sees no SYN, it may be blocked by a cloud firewall **upstream** of the VM, or due to an incomplete capture, wrong filter, or wrong target IP. Add cloud logs before assigning cause.

## 12. Return Route Failure: A Quantitative Example

**Hypothetical context:** C (`10.24.8.42`) sends SYN to `10.70.2.20:443`; site VPN has route `10.70.0.0/16` via tunnel, and the cloud receives the packet. VM S sees:

```text
09:21:13.220  10.24.8.42:53120 -> 10.70.2.20:443 SYN
09:21:13.221  10.70.2.20:443 -> 10.24.8.42:53120 SYN,ACK
```

However, the route table bound to subnet `10.70.2.0/24` **lacks a route** to `10.24.8.0/24` via the VPN/hub, choosing an unsuitable route instead. The site gateway sees no SYN-ACK inside the tunnel.

**Well-grounded conclusion:** Outbound delivery from site to VM succeeded at least to S's measurement point; replies left the VM with no evidence of reaching the site. A missing or mis-targeted **cloud return route** is a strong hypothesis; verify effective route tables and egress flow logs. Do not blame TLS or DNS since TCP never completed.

Once the cloud owner updates the route per design, re-test **from C**, observe bidirectional SYN/SYN-ACK, and verify expected HTTPS responses. A successful `curl` from VM S to itself cannot substitute for this check.

## 13. Overlapping CIDRs and NAT: An Especially Subtle Cause

Suppose a new LAN uses `10.70.8.0/24` while the cloud already has VPC/VNet `10.70.0.0/16`. By longest-prefix match, many devices treat `10.70.8.x` as belonging to a local or specific internal route rather than the VPN. Inter-network links may also reject/skip advertising overlapping prefixes per platform policy.

**Signs:** Tunnel stays up; non-overlapping subnets work while the overlapping subnet fails. On the site or cloud, routes to disputed addresses pick unexpected paths. The same IP can refer to two different machines on the two sides.

Typical architectural fixes:

1. **Re-address one side** to eliminate overlap; usually easier to administer long-term and preserves end-to-end routing.
2. **Explicitly scoped NAT** at one or both boundaries when re-addressing is not immediately feasible: use dedicated translation subnets, map source/destination, and route consistently; requires managing bidirectional mappings, ACLs, logs, and DNS.
3. **Place services behind proxies/load balancers** or expose dedicated endpoints depending on architecture, avoiding routing entire overlapping IP spaces.

Do not add `10.70.0.0/16` expecting it to override a more specific `10.70.8.0/24` route in the same table. Also never blindly SNAT an entire site network just to "make it work" without evaluating real-source-IP audit/ACL requirements.

### NAT and Observation Points

| Observation Point | Source IP:Port | Destination IP:Port |
| --- | --- | --- |
| Client/site LAN pre-NAT | `10.24.8.42:53120` | `10.70.2.20:443` |
| Inside tunnel after hypothetical SNAT | `172.31.255.1:60020` | `10.70.2.20:443` |
| Seen by cloud VM | `172.31.255.1:60020` | `10.70.2.20:443` |
| Reply to site pre-reverse-translation | `10.70.2.20:443` | `172.31.255.1:60020` |

Address `172.31.255.1` merely illustrates NAT in this topology; real setups may use dedicated pools, another source NAT, or **no NAT**. Post-NAT ports may change or stay the same. During analysis, match using state/flow IDs, timestamps, tuples, and gateway logs; do not claim packets "vanished" simply because the source IP changed.

## 14. MTU, MSS, and PMTUD: When Ping Works Yet HTTPS Hangs

VPNs add encapsulation headers (IPsec ESP/UDP NAT-T, WireGuard/UDP, or overlays), so **effective MTU inside the tunnel can be lower than the underlay MTU**. If devices block Path MTU Discovery messages, small packets like SYN or DNS succeed while large TLS/HTTP payloads drop or retransmit.

Common symptoms:

- Small-payload pings work, while file downloads, large HTTPS responses, or TLS handshakes with long certificate chains hang.
- TCP SYN/SYN-ACK succeed, followed by repeated retransmissions on large segments.
- Flows from other networks or over a failover tunnel work because that path's MTU differs.
- IPv4 **Fragmentation Needed** or IPv6 **Packet Too Big** ICMP messages appear at some points, or are noticeably absent when expected.

**Controlled tests**:

```bash
# Linux: tracepath can indicate PMTU if installed
tracepath 10.70.2.20

# IPv4 probe with DF and illustrative payload size; run only when authorized
ping -M do -s 1200 -c 3 10.70.2.20
```

`ping -M do`/`-s` may not exist on all platforms; it tests ICMP with DF for a given payload size and **does not** directly simulate TCP or pinpoint exact MTU when ICMP is blocked. In IPv4, total IP packet size exceeds ping payload due to IP/ICMP headers (and possible options). Never treat "MSS 1360" as a universal rule for every VPN: actual overhead depends on encapsulation, IPv4/IPv6, VLANs, crypto, offload, and underlay.

If an MTU black hole is suspected, coordinate with network owners to inspect interface MTUs, tunnel overhead, TCP MSS clamping (if needed by design), PMTUD, and required ICMP firewall rules. Adjust MTU/MSS only after gathering evidence and a verification plan; arbitrarily lowering values can mask bugs while hurting performance.

## 15. HA Tunnels, BGP Failover, and Asymmetric Routing

Many site-to-site VPNs run two independent tunnels for redundancy. Tunnel A may be primary and B backup; providers select paths via route preference, AS-path, MED, static-route priority, or ECMP depending on support.

| Symptom | Questions to Investigate |
| --- | --- |
| Tunnel A down, B up, yet C times out | Were site/cloud prefixes advertised over B? Did site switch next hop? Did cloud return route pick B? |
| BGP `Established` on both A/B yet only one direction works | Is there asymmetric routing or stateful firewall/NAT across two different devices? |
| Some connections work, some time out | ECMP hashing across tunnels, different endpoints/backends, source policy routes, or state changes? |
| Failures after adding a LAN subnet | Do route filters/prefix lists, cloud propagation/association, or policy-based selectors cover the new subnet? |
| Minutes-long outages during rekey | SA lifetime, DPD, dead-peer/failover behavior, packet loss during SA swap and routing updates? |

**Asymmetric routing** is not automatically an error: pure L3 routed networks can use different outbound and return paths if routes are valid. It becomes a problem when stateful firewalls/NAT, anti-spoofing routes, policies, or tunnel SAs only allow traffic in one direction/device. Document **actual paths** and state at each point rather than forcing symmetric routing solely because both directions differ.

Deliberately tearing down tunnels, clearing BGP, or deleting routes can disrupt multiple services. Test failover only in planned labs or authorized windows; prioritize reading logs, prefix tables, route selections, and transition timestamps first.

## 16. IPv6 and Multi-Protocol Environments

When both LAN and cloud support IPv6, follow a parallel logic for **`2001:db8::/32` (for illustration only)**:

- Does the client have a valid IPv6 source, prefix, and proper IPv6 default route/RA?
- Does the site/cloud VPN **support IPv6 forwarding** by design? Are v6 prefixes routed/advertised across the tunnel and cloud attachment?
- Are IPv6 firewall/cloud policies and return routes complete?
- Are Neighbor Discovery, ICMPv6 Packet Too Big, and PMTUD appropriately permitted?
- Does the app choose A or AAAA, and does IPv4/IPv6 fallback mask errors or inflate timeouts?

```bash
# Linux: inspect v6 routes separately; do not infer from IPv4
ip -6 addr show
ip -6 route show
ip -6 rule show

# If hostname has AAAA and endpoint supports it, compare both families
curl -4 -sS -o /dev/null -w 'v4=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 12 'https://app.internal.example/health'

curl -6 -sS -o /dev/null -w 'v6=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 12 'https://app.internal.example/health'
```

If the application publishes no AAAA record or the cloud VPN only supports IPv4, `curl -6` failing may simply be **unsupported by design**, not an operational bug. Never conclude IPv6 is healthy because the IPv4 VPN is up. IPv6 typically uses end-to-end routing; **do not assume NAT66 is required** to connect to the cloud.

## 17. Real-World Diagnostic Scenarios

### Scenario A — VPN Up, Only One Cloud Subnet Fails

**Hypothetical data:** cloud subnet `10.70.1.0/24` works; `10.70.2.0/24` times out from LAN. BGP received aggregate `10.70.0.0/16`. The route table of subnet `10.70.2.0/24` has `10.24.8.0/24` pointing to the wrong target; subnet `10.70.1.0/24` has the right route. VM at `10.70.2.20` logged SYN from the client and sent SYN-ACK.

**Conclusion:** Outbound path to the VM is proven; the discrepancy in the **failing subnet's return route** is a strong suspect. Verify via effective routes and cloud egress/flow logs before the admin fixes it; re-test from C and confirm TCP/TLS/HTTP.

### Scenario B — New LAN Subnet Has Not Reached Cloud

**Hypothetical data:** old LAN `10.24.8.0/24` reaches cloud; new LAN `10.24.9.0/24` fails. Tunnels and older services still work. Site has not advertised `10.24.9.0/24` over BGP, or policy-based VPN lacks a selector for the new subnet.

**Conclusion:** There is no basis to claim the VPN is totally broken. Compare prefix advertisements/filters and selectors, check which routes the cloud receives, and confirm return paths for the new subnet. If routes exist yet cloud SG only allows the old source, investigation shifts to policies.

### Scenario C — Traffic Unintentionally SNATed

**Hypothetical data:** site intends to preserve source `10.24.8.42`, yet the firewall SNATs to `192.0.2.2` before tunnel processing. Cloud only permits ingress from `10.24.8.0/24`, and logs show requests from `192.0.2.2` denied.

**Conclusion:** The **post-NAT source IP** discrepancy matches policy deny logs; inspect NAT ordering and design intent so admins can adjust it. Do not simply open all cloud ingress; re-verify with tuple logs and successful HTTPS.

### Scenario D — Only Large Payloads Fail

**Hypothetical data:** TCP handshakes work and small requests return HTTP `200`, while requests with large bodies/downloads hang. Tunnel adds encapsulation while the network blocks ICMP Fragmentation Needed; pcaps show retransmissions of large segments.

**Conclusion:** **MTU/MSS/PMTUD** is a strong hypothesis to test. Compare packet sizes, overhead, DF, needed ICMP, and tunnel logs; if config is tuned under change control, re-test both small and large payloads plus throughput. Never assign cause from a single retransmission alone.

### Scenario E — Failover Breaks One Direction

**Hypothetical data:** tunnel A fails, B comes up; site shifts routes to B, yet cloud still sends `10.24.8.0/24` toward attachment/tunnel A, or A's stateful NAT/firewall holds stale state. C times out while internal cloud probes stay green.

**Conclusion:** Verify **both outbound and return paths after failover**, BGP installed routes, active cloud attachments, and firewall state. Never rely solely on tunnel B's green icon.

### Scenario F — DNS Returns Public IP Instead of Private Cloud IP

**Hypothetical data:** C resolves `app.internal.example` to a public IP when private DNS design should return `10.70.2.20`. Directly targeting the private IP with hostname via `curl --resolve` succeeds across the VPN.

**Conclusion:** There is evidence routing/VPN to the private IP works for that specific test; DNS/split-DNS resolution is a strong suspect. Inspect the actual DNS resolver, VPN client DNS policies, records, and caches. Do not edit VPN routes to fix a request sent to the wrong destination.

## 18. Common Mistakes

| Wrong Inference or Action | Why Insufficient | Proper Verification |
| --- | --- | --- |
| "VPN is up, so the network passes traffic" | SAs/handshakes are only part of control plane | Routes/selectors/prefixes, inner pcaps, return path |
| "BGP `Established`, so prefixes arrived" | Prefixes may be filtered or not installed as best path | Advertised/received/installed routes and forwarding lookup |
| "Gateway can ping VM, so LAN can too" | Source and firewall/routes differ from transit flows | Test from C, capture LAN and tunnel |
| "Having an aggregate route is enough" | A more specific route can win and misdirect | Longest-prefix lookup for exact IP |
| "Cloud VM can call S itself, so VPN is healthy" | Test does not use site VPN | Test from site and at attachment |
| "Just add NAT" | Can mask return-route/ACL faults and lose real source IPs | Check bidirectional routes and policies first |
| "No packets on WAN means VPN didn't send" | Policy-based VPN, wrong interface, filter, NAT/offload | Check interfaces/SAs/counters and capture point |
| "Flow log ACCEPT means HTTPS works" | Flow log only reflects policy at one point | Check TLS/HTTP and server logs/request IDs |
| "Asterisks in traceroute mean hop blocks app" | ICMP/traceroute may be filtered or hidden by tunnel | Test exact TCP port and pcaps/logs |
| "SYN enters tunnel, so it succeeded" | SYN-ACK may never return | Match both directions and exact tuples |
| "Raise MTU for speed" | Overhead and PMTUD have physical/policy limits | Measure path MTU, fragmentation behavior, and TCP |
| "Try all changes at once" | Impossible to prove which factor fixed/caused it | Keep baseline, change one variable under control |

## 19. Diagnostic Report and Handoff Checklist

Every case should include a hop-ordered matrix noting **seen**, **not seen at measurement point**, or **not measured**, rather than a hasty conclusion.

```text
Incident ID:
Time window (ISO 8601 + timezone):
Exact symptom / impact scope:
Source C: site, VLAN, IP/prefix, source route, proxy/VPN client:
Destination: hostname, DNS resolver, actual IP, protocol/port, SNI/HTTP Host:
On-prem LAN prefix and cloud VPC/VNet/subnet prefix:
Site gateway: selected route, policy routing, firewall, NAT:
VPN type / tunnel peers / inner selectors / SAs / BGP peers:
Prefixes advertised by site, received/installed by cloud; cloud reverse prefixes:
Cloud VPN attachment/hub route association & propagation:
Cloud subnet/VM effective return route:
Security rules: site firewall, cloud SG/NSG, NACL, host firewall:
Client/site LAN pcap: SYN/request seen? timestamp/tuple:
Inner/outer tunnel pcap: packets seen? pre-/post-NAT:
Cloud ingress/flow logs: accepted/rejected? right interface?
VM pcap and app logs: SYN received, SYN-ACK sent, TCP/TLS/HTTP:
Points traversed by cloud -> site -> client replies:
MTU/PMTUD/FEC/tunnel errors if relevant:
Supported or disproven hypotheses:
Evidence limits, unmeasured points, authorized owners to verify:
Authorized change/rollback and timestamp:
Re-measurement from exact client C: DNS, TCP, TLS, HTTP, latency:
```

### Quick Decision Table

| Boundary Result | Next Priority Point |
| --- | --- |
| C picks wrong IP/route | Client DNS, VPN client, split tunnel, and routes |
| Site LAN receives no request | Client–gateway, VLAN, ARP, local routes |
| Site receives yet fails to enter tunnel | Forwarding, policy routes, firewall, selectors |
| Site tunnel sends yet cloud receives nothing | SAs, underlay, peer, encapsulation, MTU |
| Cloud receives yet VM sees nothing | Hub/VPC routes, subnet association, cloud firewall/flow logs |
| VM replies yet site sees nothing | Cloud return routes, policies, tunnel, NAT state |
| Site sees reply yet C does not | Site firewall/LAN route, reverse NAT, VLAN/client |
| TCP completes, TLS/HTTP fails | Certificate/SNI, proxy, auth, gateway/backend, and app logs |

## 20. Practice Exercises and Self-Assessment

Practice in an isolated lab or authorized environment. Never deliberately drop tunnels, clear BGP, delete routes, or open entire cloud firewalls in production to "see if it fixes it."

### Exercise 1 — Identifying a Missing Return Path

**Facts:** C sends SYN to S. Both site gateway LAN and tunnel record SYN; VM S sees SYN and emits SYN-ACK. Site never sees SYN-ACK return. Cloud subnet route table bound to S lacks a `10.24.8.0/24` route to VPN.

**Question:** Where is connectivity proven? Where is it not? What evidence is needed before fixing?

**Guided answer:** Outbound C→S reached the VM; return S→C to the site is unproven. Check effective return routes, cloud egress/attachment flow logs, and pcaps near cloud VPN; then an admin updates the route per design and re-measures from C.

### Exercise 2 — BGP Tunnel Up, New Subnet Fails

**Facts:** `10.24.8.0/24` works, `10.24.9.0/24` fails; BGP is `Established` and receives `10.70.0.0/16`. Cloud does not see prefix `10.24.9.0/24`.

**Question:** Why is BGP `Established` insufficient? Which commands/concepts must be compared?

**Guided answer:** Inspect advertised/received/installed prefixes and filters; check route policies, prefix lists, cloud propagation/attachments, and selectors if policy-based IPsec. Ensure cloud return path includes the new source prefix.

### Exercise 3 — NAT Alters Source IP, Breaking ACL

**Facts:** LAN logs source `10.24.8.42`, cloud flow logs show `172.31.255.1`, and the rule only allows `10.24.8.0/24`.

**Question:** Is the right action opening all ingress or finding the NAT cause?

**Guided answer:** Review SNAT and private path design, check cloud rules against actual source and audit requirements. Never open all ingress; adjust NAT or policy per authorized owner decision and record post-fix tuples.

### Exercise 4 — Longer Route Beats VPN Route

**Facts:** Site gateway has `10.70.0.0/16` via tunnel and `10.70.2.0/24` via WAN. Client to `10.70.2.20` times out.

**Question:** Which path is selected by longest-prefix match and how do you verify?

**Guided answer:** The more specific `/24` route is typically selected; run an actual route lookup for `10.70.2.20` with source/ingress context, and check egress pcaps and policies. Do not assert behavior solely from having `/16` in the table.

### Exercise 5 — Only Large Transfers Fail

**Facts:** TCP SYN finishes and small requests work; large bodies hang after IPsec encapsulation. Traceroute shows a few `*` hops.

**Question:** Which hypothesis should be checked, and why are `*` entries insufficient to conclude?

**Guided answer:** Check path MTU/MSS, PMTUD, ICMP Fragmentation Needed/Packet Too Big, underlay path, and retransmissions; traceroute probes may be restricted or hidden by the tunnel. Record packet sizes and tunnel overhead/logs before changing anything.

### Exercise 6 — Distinguishing DNS Faults from VPN Routing

**Facts:** Private hostname resolves to a public IP for C, yet `curl --resolve` to `10.70.2.20` with proper Host/SNI succeeds over VPN.

**Question:** What is proven, and what must be inspected?

**Guided answer:** Private IP/port/TLS/HTTP work for that pinned test; default application name resolution or IP choice differs. Inspect actual DNS resolver, split DNS, private zones, caches, proxy/DoH, and verify DNS returns the right IP without `--resolve`.

### Exercise 7 — Failover Incomplete in Both Directions

**Facts:** Site switches to tunnel B; cloud return route still points to A. Pings from cloud gateway to site gateway partially succeed.

**Question:** What must be verified before declaring the incident resolved?

**Guided answer:** Best routes/forwarding on both site and cloud, bidirectional BGP prefixes, stateful NAT/firewalls, bidirectional inner pcaps for C→S flows, and HTTPS replies at C; control-plane pings cannot replace end-to-end validation.

### Quick Self-Check Questions

1. **Does "tunnel up" mean cloud prefixes are installed in the routing table?** No. Routes/selectors/propagation and forwarding selection are still needed.
2. **If a cloud VM has `10.70.2.20` yet lacks a route to the LAN, can requests reach the VM?** Yes, they may reach the VM while replies fail to return along the right path.
3. **Routes `10.70.2.0/24` and `10.70.0.0/16` both match `10.70.2.20`; which wins?** Usually `/24` by longest-prefix match within the same routing context.
4. **Does flow log ACCEPT prove HTTP `200`?** No. Check TCP/TLS/HTTP and application logs.
5. **Can a VPN operate without NAT?** Yes, if bidirectional routes and policies are complete, CIDRs do not overlap, and design permits it.
6. **Does a working IPv4 VPN mean IPv6 works too?** No. Both address families need their own prefixes, forwarding, routes, and policies per VPN capabilities.
7. **If packets leave the site tunnel and aren't seen on the cloud VM, did the tunnel definitely drop them?** Not necessarily. Verify cloud receipt/decryption, cloud routes/ACLs, and capture points.

## 21. Completion Criteria

An investigation of **forwarding across on-premises networks, VPNs, and cloud networks** meets quality standards when it includes:

- **Specific target flow:** actual source IP, subnet, destination IP/hostname, protocol/port, failure timestamps, and measurement points.
- **Outbound and return paths:** client/site routes and policies, tunnel/selector/BGP state, attachment/hub/cloud subnet routes and return routes, including NAT if present.
- **Boundary evidence:** last point packets were seen; time- and tuple-matched pcaps/logs pre-/post-NAT; unmeasured points explicitly noted.
- **Layer separation:** routing, VPN data plane, security policies, MTU, or DNS/TCP/TLS/HTTP—never treating ping or tunnel status as sole proof.
- **Recovery confirmed from original client:** same URL/port, matching DNS and peer IP, TCP/TLS/HTTP succeeding over an appropriate window; if tunnel failover is involved, verified in both directions.

A well-founded conclusion reads: **"SYN from LAN reached the cloud VM and the VM sent SYN-ACK; no reply arrived at the site. The route table attached to the cloud subnet lacks a return route to the LAN prefix; correlate cloud egress/hub logs before adjusting the route."** This level of precision helps network, VPN, and cloud teams collaborate on controlled changes. That is the **NETWORK_TROUBLESHOOTING** method: tracing DNS, IP, routing, TCP, TLS, and HTTP alongside logs and packets to isolate incidents rather than guessing configuration changes.
