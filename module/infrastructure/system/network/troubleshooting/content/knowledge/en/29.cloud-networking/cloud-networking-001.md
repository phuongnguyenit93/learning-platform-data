# Reading a Path Across Subnets, Route Tables, Gateways, and Virtual Interfaces

A virtual machine in a private subnet calls `https://api.example.com` and times out. The subnet route table already has `0.0.0.0/0` pointing to a NAT gateway, yet the application still receives no response. One technician concludes "the gateway is broken"; another proposes opening all inbound firewall rules. Both are overlooking several key questions: which **virtual interface and source IP** is the VM actually sending from, which destination IP did DNS select, which route table is in effect, is the next hop valid in the corresponding network/zone, is NAT translating the address, and do return packets have a valid path under policy?

In cloud networking, a path is not just a list of physical routers. Data also traverses a **virtual network interface**, subnet/route associations, the provider's virtual routing system, NAT, an Internet gateway, a private endpoint, peering/hubs, load balancers, and security enforcement points independent of routing. A route with the right destination **does not mean** the next hop is operational; a VM having both private and public IPs **does not mean** the operating system sees the public IP; a successful TCP connect **does not prove** TLS, HTTP, or the backend is healthy.

This lesson belongs to the **Cloud Networking** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal of the module is to practice a diagnostic workflow moving from symptoms and blast radius to DNS, IP, routing, TCP, TLS, and HTTP using tools, logs, and packet captures—isolating the root cause instead of editing configurations by guesswork.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Trace a path from a **source machine's virtual NIC/IP** through the subnet, route table, next hop, gateway, destination network, and **return path**.
2. Distinguish private IP addresses, public IPs, secondary IPs, subnet CIDRs, route destination prefixes, next hops, and interface attachments.
3. Apply **longest prefix match** to eligible routes, distinguishing local routes, default routes, and more specific routes.
4. Identify Internet gateways, NAT gateways, VPN gateways, transit/hub routers, VPC/VNet peering, private endpoints, service endpoints, and load balancers by function without conflating them.
5. Understand the different route/subnet models across AWS VPC, Azure VNet, and Google Cloud VPC, avoiding treating one provider's syntax or precedence as a universal rule.
6. Determine when packets are rejected by a **security group, NSG, NACL, firewall, host firewall, or endpoint policy** rather than missing a route.
7. Interpret source/destination probes across IPv4/IPv6, true source IPs, NAT translation, TCP SYN/SYN-ACK, TLS, and HTTP.
8. Use **read-only** commands on the VM and cloud control plane to cross-check routes, effective routes, NICs, and flow logs.
9. Design a comparison matrix by subnet/AZ/route/next hop to distinguish forward-path, return-path, DNS, and application issues.
10. Deliver an evidence-based conclusion, propose the smallest targeted change, and verify positive/negative controls and rollback.

The hostnames `api.example.com`, `db.example.com` and the ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` are **documentation-reserved ranges**, not real endpoints to probe on the Internet. The private addresses `10.42.0.0/16` in examples represent a hypothetical topology. Only run commands against authorized accounts/projects/subscriptions and resources; never modify production routes, firewalls, or gateways on your own.

## 2. Mental Model: Reading a Flow Hop by Hop

### 2.1. A Sample Cloud Path

~~~mermaid
flowchart LR
  APP["App on source VM"] --> OS["OS network stack\nroute + source IP"]
  OS --> NIC["Virtual NIC / vNIC"]
  NIC --> SUB["Subnet / VPC-VNet dataplane"]
  SUB --> RT["Effective route\nprefix -> next hop"]
  RT --> GW["Gateway / virtual appliance\nor local/private path"]
  GW --> DEST["Target network / LB / peer"]
  DEST --> PEER["Target NIC or endpoint"]
  PEER -. "Response: separate route and policy" .-> NIC
~~~

In many clouds, the guest OS typically has a "logical" default gateway belonging to the subnet or routes through an interface; the cloud network dataplane may determine the next hop according to route tables in the control plane. Therefore, **`ip route` inside the VM and the cloud route table do not necessarily contain the same type of next hop**. You must inspect **both layers** and never take a single output as the complete answer.

### 2.2. Five Mandatory Investigation Questions

1. **True source:** Which machine/Pod/NIC emits the packet, and with what source IP/port and security identity? Are there multiple NICs, secondary IPs, policy routing, a VPN, or a proxy?
2. **True destination:** Which IPv4/IPv6 address, port, and protocol does the hostname resolve to? Is there a load balancer, private DNS override, private endpoint, or public endpoint?
3. **Route decision:** After selecting the destination IP, which prefix and next hop does the effective route table of the subnet/NIC/VPC select?
4. **What the next hop does:** Local delivery, Internet gateway, NAT, firewall appliance, peering, transit hub, VPN/ExpressRoute/Interconnect, or blackhole?
5. **Return path and enforcement:** How does the destination send SYN-ACK/responses back to the source, how does NAT translate it, and is there any SG/NSG/NACL/host firewall/L7 deny?

If any of these five pieces of data is missing, concluding "the network path is healthy" from a ping command or "a route exists so it cannot be a routing issue" is insufficient.

### 2.3. Control Plane and Data Plane

- **Control plane**: route table resources, NICs/ENIs, associations, gateways, peering attachments, firewall rules, IP allocations, deployment states. A listed route is evidence of **configuration/intent**, not confirmation that every packet forwards successfully.
- **Data plane**: packets actually traversing interfaces, forwarding, NAT, and filtering—part of which may reside in the cloud's virtual fabric and not appear in a guest PCAP.
- **Observability**: effective routes, VPC/VNet flow logs, reachability/connectivity analysis, packet captures inside the VM, LB metrics, and application traces. These sources differ in scope, latency/sampling, and granularity.

**Rule:** Compare configuration intent against **the exact same flow** (source IP, destination IP, source port, destination port, protocol, timestamp); do not combine today's route with yesterday's failed capture and treat them as the same event.

## 3. Subnets, CIDRs, and IPs on Virtual Interfaces

### 3.1. Which Address Belongs to Which Subnet?

Consider a VPC/VNet with CIDR `10.42.0.0/16` and subnets:

| Resource | CIDR / IP | Role |
| --- | --- | --- |
| Virtual network | `10.42.0.0/16` | Overall private IP space |
| Public/edge subnet A | `10.42.1.0/24` | Where NAT/LB/VMs reside by design |
| App subnet A | `10.42.10.0/24` | Where application VMs reside |
| App subnet B | `10.42.20.0/24` | Application in another zone/subnet |
| Source NIC | `10.42.10.25` | Private IP of source VM |
| Backend NIC | `10.42.20.40` | Private IP of destination VM |

A `/24` prefix has 24 network bits, corresponding arithmetically to 256 IPv4 addresses; **do not assume all 256 addresses can be assigned to VMs**. Cloud providers may reserve several addresses in each subnet; the count and rules depend on the provider. A VM with IP `10.42.10.25` resides in subnet `10.42.10.0/24` and not in `10.42.20.0/24`.

### 3.2. Do Not Equate a Subnet with an Availability Zone

- In many AWS VPC setups, a subnet is tied to **one Availability Zone**; a route table can be associated specifically with that subnet.
- In Azure VNet and Google Cloud VPC, subnet/zone scope and network objects differ by provider; do not apply the assumption "subnet = one AZ" universally.
- Two VMs in the same subnet with different security identities can still be blocked by policy; two VMs in different subnets within the same VPC/VNet can communicate via local/system routes **without going through an Internet gateway**.

When stating "same subnet/cross subnet," record the **exact CIDR, region/zone, and provider**, not just the display name shown in the portal.

### 3.3. Virtual Interfaces Are Where IPs and Identity Attach

A VM may have one or more virtual NICs (AWS ENI, Azure NIC, GCP VM network interface), primary/secondary private IPs, provider-specific public-IP mappings, DNS configuration, and security group/NSG/service account rules. From the guest OS:

~~~bash
# Linux VM: read-only check of addresses, interfaces, and local routing.
ip -br addr
ip -4 addr show
ip -6 addr show
ip -4 route
ip -6 route
ip rule show
~~~

Do not assume the interface is named `eth0` on every VM; it may be `ens5`, `enp0s...`, or another name. Public IPs are often NATed/mapped in the cloud fabric and **may not appear in `ip addr`**. Therefore, seeing only `10.42.10.25` inside the guest does not prove the machine lacks public Internet access.

### 3.4. Primary, Secondary, and Source IP Selection

A VM with multiple NICs/IPs may select a source IP based on OS routes, socket bind, policy routing, or the application. Cloud firewalls may evaluate the target NIC/subnet/security group, while a NAT gateway sees the private source IP after those steps. If a shell test uses `SourceAddress=10.42.10.25` while the application binds `10.42.10.26`, the two tests are **not equivalent**.

Do not add IP addresses, change the default route, or disable NICs on a production VM just to guess the cause. First record the **effective source IP** of the flow via OS sockets/captures and cloud flow logs.

## 4. Reading a Route Table: Destination Prefix and Next Hop

### 4.1. A Route Table Is Not a Sequential List of Gateways

A route table typically contains a **destination prefix** and a **target/next hop**. Selecting the matching route relies on longest prefix match and each system's priority/status/route-origin rules.

| Destination | Next hop / target | Meaning in example |
| --- | --- | --- |
| `10.42.0.0/16` | local/VNet | Traffic within the virtual network |
| `10.99.0.0/16` | peering/transit/firewall | Remote private network |
| `203.0.113.128/25` | security appliance | Specific destination range routed to firewall |
| `0.0.0.0/0` | NAT/Internet gateway | Default route for IPv4 not matching a more specific route |

**Do not assume:** a `0.0.0.0/0` route permits every packet to reach the Internet. The next hop also needs attachments, public egress, state/NAT, firewalls, a return path, and service policies. Blackhole/invalid/disabled routes can still appear in the control plane even though they cannot forward traffic.

### 4.2. Longest Prefix Match — Manual Calculation Example

Suppose the destination IP is `203.0.113.180`:

- `203.0.113.128/25` matches `203.0.113.180` (range 128–255).
- `203.0.113.0/24` also matches.
- `0.0.0.0/0` matches all IPv4 addresses.

The **/25** route has the longest prefix, so it is the preferred candidate when the corresponding routes are valid; do not pick the default route just because it appears last in the management UI.

For destination `203.0.113.40`, `203.0.113.128/25` **does not match**. In that case `203.0.113.0/24` or `0.0.0.0/0` may be chosen depending on the actual table.

### 4.3. Longest Prefix Is Not the Whole Story

Different providers have different semantics for **effective routes**, propagated routes, route priority, system routes, and equal-prefix routes. For example, Azure has route-source precedence rules (UDR/BGP/system), GCP has priorities and route categories, and AWS has specific rules for propagated/static routes and target states. **Do not build a provider-independent route selection algorithm based solely on prefix length when multiple routes share the same prefix.** Inspect the effective routes and provider rules at the time of investigation.

The **IPv4 `0.0.0.0/0` and IPv6 `::/0`** paths are two separate route families. Configuring an IPv4 default route does not guarantee IPv6 has a next hop; an application using AAAA records may take a different path even for the same hostname.

### 4.4. Where Does a Route Table Take Effect?

- A route table may be **associated with a subnet** or have system/implicit associations, depending on the provider.
- Some systems use routes scoped to the **VPC network** and apply them to VMs via tags/priorities/next-hops, rather than one table per subnet like AWS.
- **Guest OS routes** decide which local interface/next hop a packet leaves through, while **cloud virtual routing** decides the packet's next hop inside the virtual network.
- Multiple NICs and policy routing make "which route table?" depend on the **actual source NIC, IP, and resource attachment**.

Do not draw conclusions from a route table found by name without verifying it is the **effective route for the exact source NIC/subnet**.

## 5. Gateways, Next Hops, and Commonly Confused Functions

### 5.1. Classify by Function Rather Than Name

| Component | Primary job | Does not automatically guarantee |
| --- | --- | --- |
| Local/VPC/VNet routing | Connects routed private addresses within the same virtual network | Security policy allows it, or service is listening |
| Internet gateway / internet next hop | Internet connectivity for resources with public reachability under the provider's model | Public IP, NAT, firewall, or return route |
| NAT gateway / managed outbound NAT | Translates private source to public egress for outbound connections in supported modes | Unsolicited inbound connections to a private VM |
| VPN gateway | Encrypted site-to-site/VPN connectivity to external networks | Correct peer routes, firewall, BGP, or traffic selectors |
| Transit gateway / hub router | Transits multiple VPCs/VNets/spokes/attachments | Propagation/associations or symmetric routing |
| VPC/VNet peering | Private connectivity between networks under provider constraints | Automatic transitive routing or overlapping CIDRs |
| Virtual appliance / firewall NVA | Inspects/forwards packets, sometimes NAT/inspection | IP forwarding enabled or valid return route |
| Private endpoint / PrivateLink-style service | Accesses services via private addresses per provider | Automatic correct DNS or access from all subnets |
| Load balancer / proxy | Selects backend or terminates L4/L7 | Backend is healthy just because frontend accepts TCP |
| Internet-facing public IP mapping | Allows traffic to reach endpoint via public address | Guest OS necessarily sees the public IP |

A "gateway" may be a managed resource, a logical route target, or a next-hop network—not always a VM/router you can ping and see in traceroute. During investigation, record the exact attachment type/ID and **provider operational requirements** instead of guessing from a hostname labeled "gw".

### 5.2. A NAT Gateway Is Not an Internet Gateway

In the familiar AWS model, a **public NAT gateway** is typically placed in a public subnet and uses the VPC's Internet Gateway to reach the Internet; private subnets point their default route to the NAT gateway. The NAT gateway provides **outbound SNAT** for connections initiated by private workloads; it **does not allow arbitrary unsolicited inbound traffic** from the Internet to private VMs. A NAT gateway also requires appropriate configuration, IPs, and capacity.

Azure NAT Gateway, Google Cloud NAT, and other services have routing, attachment, and egress semantics that **are not identical** to the AWS public-subnet NAT gateway model. Do not create an AWS-style `0.0.0.0/0 -> nat-...` route in Azure or GCP simply because the service name also includes "NAT".

### 5.3. A Route to a Next Hop Does Not Prove the Next Hop Forwards

A route may match the right destination, yet the next hop:

- Lacks an attachment or is in a failed/blackhole state.
- Forwards only certain addresses, ports, or address families per policy.
- Lacks a return route or SNAT state.
- Suffers capacity, port exhaustion, or conntrack pressure.
- Is an NVA requiring IP forwarding on both the cloud NIC and the OS, which was not enabled properly.
- Chooses a different path when a more specific destination, IPv6, or peering route takes precedence.

Thus **route-table PASS is only a necessary condition in many cases, not sufficient for end-to-end connectivity**.

## 6. Reading an Outbound Path from a Private Subnet to the Internet

### 6.1. Sample Topology with a NAT Gateway

Consider virtual network `10.42.0.0/16`, private subnet `10.42.10.0/24` containing VM `10.42.10.25`, and public/egress subnet `10.42.1.0/24` containing a NAT gateway. In an **AWS-style public NAT gateway design**, the path may look like this:

~~~mermaid
flowchart LR
  VM["App VM\n10.42.10.25"] --> NIC["Private virtual NIC"]
  NIC --> RT["Private subnet route\n0.0.0.0/0 -> NAT gateway"]
  RT --> NAT["Public NAT Gateway\nSNAT to egress public IP"]
  NAT --> IGW["VPC Internet Gateway"]
  IGW --> NET["Public API endpoint\n203.0.113.80:443"]
  NET -. "Reply to NAT public IP" .-> IGW
  IGW -. "Reverse NAT and deliver" .-> NAT
  NAT -. "Reply to private NIC" .-> NIC
~~~

**This is an AWS-like model, not a universal configuration rule for every cloud.** With Azure NAT Gateway or Google Cloud NAT, outbound egress association, routing, and NAT implementation differ; you must inspect provider-specific effective routes and NAT configs.

### 6.2. Tracing a Specific TCP Connection

~~~text
App socket on VM:
  src=10.42.10.25:51834
  dst=203.0.113.80:443
  proto=TCP

Guest OS:
  Selects NIC and subnet default next hop

Cloud private route:
  0.0.0.0/0 -> NAT egress service

NAT mapping (illustrative):
  10.42.10.25:51834 -> NAT_PUBLIC_IP:42019

Seen externally:
  src=NAT_PUBLIC_IP:42019
  dst=203.0.113.80:443

Response:
  dst=NAT_PUBLIC_IP:42019 -> NAT state -> 10.42.10.25:51834
~~~

The addresses and ports in the flow are illustrative only; NAT may preserve or change the source port, use multiple IPs, and allocate ports depending on the implementation. Do not assume NAT always changes the port or uses a fixed port mapping. When correlating flow logs on both sides, **you must distinguish pre-NAT and post-NAT tuples**.

### 6.3. A Correct Route Table That Still Times Out

Possible causes include:

1. The VM guest sends out a different NIC due to policy routing or the app binding a secondary IP.
2. The **actual private subnet's** route does not point to NAT, or the route is in a blackhole state.
3. The NAT gateway is invalid, missing mapping/association on the egress path, in the wrong zone, or out of capacity/ports.
4. A security group/NSG/NACL/firewall blocks egress, the tunnel, or return packets.
5. The destination service or ISP blocks the NAT gateway's public egress IP.
6. DNS returns AAAA so the app tries IPv6, while only an IPv4 default route exists.
7. TCP connects, but TLS SNI/certificate or HTTP auth fails.
8. A corporate proxy intercepts the flow first; the app does not dial the IP from the DNS answer directly.

**Comparison steps:** record the source NIC/IP and selected remote IP; inspect effective routes and NAT associations/metrics; compare TCP handshake against cURL TLS/HTTP; read flow logs where the NAT tuple is visible.

### 6.4. Do Not Use Inbound Failure to Judge Outbound NAT

An outbound NAT gateway permits replies to initiated connections; it **does not automatically allow unrelated inbound TCP connections** to a private VM. A failed `nc NAT_PUBLIC_IP 22` test from the Internet does not prove outbound NAT is broken—that is a different traffic pattern. Conversely, a VM reaching the Internet does not prove the VM can receive inbound webhooks.

## 7. Reading an Inbound Path from the Internet to a Public Workload

### 7.1. The Public Endpoint Is Usually an LB/Ingress, Not the Private VM

A common architecture:

~~~mermaid
flowchart LR
  USER["Internet client"] --> DNS["Public DNS"]
  DNS --> VIP["Public address / Load balancer"]
  VIP --> FW["Cloud firewall/SG/NSG + L4/L7 policy"]
  FW --> FE["Front-end listener / proxy"]
  FE --> BE["Private backend NIC\n10.42.20.40:8080"]
  BE -. "Response through relevant proxy/LB path" .-> USER
~~~

Public DNS points `app.example.com` to a public endpoint. A gateway/Internet next hop delivers traffic to the public address per the provider model; the load balancer/proxy accepts the request and forwards it to a private backend. **Not every backend VM needs a public IP**, nor does the client necessarily see the private IP in the TCP flow.

### 7.2. Three Hops That Can Fail Independently

| Hop | Probe/telemetry | Example failures |
| --- | --- | --- |
| Client → public VIP:443 | DNS, TCP connect, TLS cert, edge access logs | Wrong public IP, SG/NSG deny, TLS mismatch |
| LB/proxy → backend:8080 | Backend health, selected target, upstream TCP/HTTP logs | Target unhealthy, route/NACL block, wrong targetPort |
| Backend → dependency (DB/private API) | App traces, private route, firewall, DNS | DB route/peering/policy, connection pool, timeout |

A frontend returning **TCP SYN-ACK** to a client while the backend is unhealthy is normal in reverse proxy/LB architectures. HTTP `502/503/504` requires tracing upstream rather than declaring the cloud Internet gateway broken.

### 7.3. Public IPs Mapped Outside the Guest OS

In some models, a public IP is mapped by the cloud fabric to a private NIC. Guest `ip addr` only shows the private IP; that is not proof the public IP is missing. To verify, cross-check the control plane IP association with the effective NIC/private IP, the **listener**, and firewall policies. A VM with a public address is also unreachable if security groups/NACLs/host firewalls disallow inbound traffic or the guest service only binds `127.0.0.1`.

### 7.4. Avoid Comparing Different Hostnames/Paths

Running `curl https://203.0.113.80` can fail certificate verification due to missing SNI/Host hostname even when `https://app.example.com` works. When you need to pin an IP to compare individual VIPs, use cURL `--resolve` to preserve the hostname/certificate along the exact path, avoiding `-k` to bypass TLS verification.

## 8. East–West Paths: Two Subnets in the Same Virtual Network

### 8.1. Same VPC/VNet Does Not Necessarily Use an Internet Gateway

For example, VM A `10.42.10.25` and VM B `10.42.20.40` are in the same virtual network `10.42.0.0/16`. If local/system routes permit:

~~~text
VM A -> virtual NIC -> virtual network local route -> VM B NIC
VM B -> virtual NIC -> virtual network local return route -> VM A NIC

Destination = 10.42.20.40
Matched prefix = 10.42.0.0/16 -> local/virtual network
No default route to the Internet is needed for this path.
~~~

The fact that private traffic bypasses the Internet gateway **does not mean it bypasses firewalls**: security groups/NSGs/NACLs, virtual appliances, routing overrides, and OS host firewalls can still block it.

### 8.2. Two Subnets Can Have Two Different Effective Route Tables

An app subnet may have a specific route `10.42.20.0/24 -> firewall appliance` for inspection, while the destination subnet still uses the local/system route back to `10.42.10.0/24`. If the firewall is **stateful** and the return path bypasses it, state inspection may drop packets or cause asymmetric traffic. Failures may appear one-way or only after a UDR/route association change.

**Mandatory check:** read not only the route table attached to the source subnet, but also the **effective route on the destination/return source side**, intermediate subnets, and appliance forwarding/health.

### 8.3. Same-Subnet Does Not Imply a Traditional L2 Broadcast Domain

Cloud virtual networking has its own implementation; ARP/ND/hypervisor dataplanes may be virtualized. Do not assume guest captures see all Ethernet broadcasts or that traceroute must display every virtual hop like a physical switch. VMs in the same subnet can be denied by NSG/SG; `ping` failing while TCP/443 passes can still conform to policy.

### 8.4. What If Local Routing Is Correct but TCP Is Refused?

The server may **have received SYN and returned RST** because no listener is bound on the port, it bound the wrong interface, or a firewall issued REJECT. Routing is not the prime suspect when a matched-destination RST occurs. On TCP timeout, you do not yet know which direction dropped the packet; VM captures and flow logs on both sides are needed.

## 9. Private Paths to Another Virtual Network: Peering, Hubs, and Transit

### 9.1. Direct Peering Does Not Imply Transitivity by Default

Suppose VPC/VNet A has `10.42.0.0/16`, B has `10.99.0.0/16`, and C has `10.77.0.0/16`. A is peered with hub B; B is peered with C. **Do not assume A→B→C transit works** solely from those two peering relationships, because many cloud platforms do not allow transitive peering that way. Transit requires a gateway, hub, router, route propagation, and forwarding aligned with the provider's architecture.

~~~mermaid
flowchart LR
  A["Network A\n10.42.0.0/16"] -->|"Peering A-B"| B["Network B\n10.99.0.0/16"]
  B -->|"Peering B-C"| C["Network C\n10.77.0.0/16"]
  A -. "A-C transit is not automatic" .-> C
~~~

The actual transit path may pass through AWS Transit Gateway, an Azure hub/firewall/Virtual WAN, Google Cloud NCC, or an appliance/route exchange depending on the design. **Service names are not interchangeable configurations**, though they share the requirement to inspect source routes, attachments, destination routes, security, and the reverse path.

### 9.2. A Route in One Network Is Not Enough

For A→C:

1. Do the source and destination CIDRs overlap? Overlapping CIDRs can cause route ambiguity or peering constraints.
2. Does A have an effective route to C via the right peering/transit attachment?
3. Does B/hub have the appropriate route, forwarding, and inspection for A→C?
4. Does C have a route **back to source A**, or does return traffic take the wrong next hop?
5. Do SG/NSG/NACL/host firewalls and route propagation/attachment statuses allow the right protocol/port?
6. Does DNS in A return **C's private IP**, or a public IP that sends traffic out to the Internet?

If the flow uses a private endpoint or provider service network, next-hop semantics may differ from inter-VPC/VNet peering.

### 9.3. Site-to-Site VPN or Private Connectivity

For on-prem ↔ cloud, the path also traverses a VPN Gateway, private connectivity, BGP/static routes/traffic selectors, customer edge firewalls, and return routes. A tunnel reporting "up" does not guarantee the required prefixes are advertised/received, routing preference is right, or the application is unblocked. Tunnel health is control-plane/transport evidence, not end-to-end health.

### 9.4. Transit Hubs Can Introduce Route Asymmetry

One spoke may route `10.99.0.0/16` through a firewall/hub while the other spoke returns `10.42.0.0/16` via direct peering or another next hop. A stateful firewall at the hub seeing only one direction will fail or log invalid state. You must compare **route tables across every attachment/association**, plus forward and return flow logs, not just the source subnet table.

## 10. Private Endpoints, Service Endpoints, and How DNS Changes the Destination

### 10.1. Why the Same Service Name Can Take Different Routes

A SaaS or managed database named `db.example.com` returns a public IP from a VM outside the cloud, whereas inside a VNet via a private DNS zone it returns private endpoint IP `10.42.20.50`. Same FQDN, yet **different destination IP**, so longest-prefix match and the firewall/route path also differ. Reading only the `0.0.0.0/0` route without checking DNS can misanalyze the entire path.

~~~text
Outside network:
  db.example.com -> PUBLIC_IP
  route -> internet path

Inside VNet private DNS:
  db.example.com -> 10.42.20.50
  route -> local/private endpoint path
~~~

Private endpoint behavior, DNS zone associations, and network paths depend on AWS PrivateLink interface endpoints, Azure Private Endpoint, or Google Cloud Private Service Connect/Private Google Access and the specific service. **Do not assume these services share identical mechanisms or routing requirements.**

### 10.2. Which Endpoint Was Actually Selected?

Record the hostname, A/AAAA/CNAME records, resolver, TTL/cache, actual remote IP, and the interface/source IP of the **application client**, not just an admin machine. A browser, VM, container, or VPN client may use different resolvers; split-horizon DNS can route one group over a private path and another over public NAT.

### 10.3. Separate Security and Private Endpoint Policies

Resolving to a private IP does not guarantee TCP connect: the endpoint also has NIC/SG/NSG/firewall rules, routing, endpoint approval/connection state, and service access policies. A TLS/HTTP request can still be denied by auth even when TCP succeeds. Never open a database's public endpoint to "fix" a private endpoint DNS issue.

### 10.4. Endpoint Routes Are More Specific Than the Default Route

If `db.example.com` resolves to `10.42.20.50` inside virtual network `10.42.0.0/16`, the local/private route has a longer prefix than `0.0.0.0/0`. The default NAT route **is not necessarily used** for DB requests, even though both exist in the table. Verify the resolved IP before claiming "traffic went through NAT."

## 11. NAT, Stateful Flows, and the Return Path

### 11.1. The Return Path Must Match the Translated Address

Suppose a private VM calls a public API and NAT changes the source:

~~~text
Pre-NAT:  src 10.42.10.25:52001 -> dst 203.0.113.80:443
Post-NAT: src NAT_PUBLIC_IP:41001 -> dst 203.0.113.80:443

Return:   src 203.0.113.80:443 -> dst NAT_PUBLIC_IP:41001
NAT maps: dst NAT_PUBLIC_IP:41001 -> 10.42.10.25:52001
~~~

The public server **does not need a direct route back to the RFC1918 source** because it replies to the public NAT IP. Anyone demanding "the Internet target must have a route to `10.42.10.0/24`" for outbound NAT to work is confusing which address the destination sees. However, the **NAT device** still needs state/return associations and a path from NAT back to the private subnet.

### 11.2. Not Every Connection Goes Through NAT

- Local traffic between private IPs within a VPC/VNet may not require NAT.
- Private peering/transit may route private IPs directly, depending on topology.
- A service proxy/LB may perform SNAT or preserve the source IP, depending on mode.
- Cloud-provider managed NAT may handle outbound translation in the fabric; the guest never sees the translation.
- IPv6 may be routed end-to-end or use other mechanisms; **do not assume NAT66 exists**.

Therefore, before reading logs at the destination, know **which source the peer sees**. If an LB/Proxy accepts TCP at the edge and opens a new connection to the backend, those may be **two separate TCP connections**, not a single flow preserving the 5-tuple.

### 11.3. When Asymmetric Paths Cause Failures

Suppose outbound SYN passes through a stateful firewall appliance, but the return SYN-ACK takes another local/peering route and bypasses the firewall. The appliance sees only one direction, while another part of the system sees unexpected connection state, or state policy is violated. You must inspect **both route directions** and state by interface/zone, not just the source route table.

### 11.4. NAT Port Exhaustion, Idle Timeout, and Connection Reuse

Managed NAT services have limits on concurrent connections/ports per public IP/destination/implementation; workloads opening many outbound flows may hit uneven timeouts or failures. Some NAT/firewalls enforce idle timeouts, causing resets or timeouts on long-idle connections. Measure SNAT connection metrics, error counters, source/destination tuple distribution, and traffic/time windows. Do not claim "NAT is out of ports" from a single `curl` timeout, and do not add NAT IPs without proving a capacity issue.

## 12. Routes and Firewalls: Two Different Questions

### 12.1. Routes Direct Traffic; Policies Allow or Deny It

A flow `10.42.10.25:52000 -> 10.42.20.40:443 TCP` can:

1. Match a local/private route and have a valid next hop.
2. Be rejected by a **security group/NSG** based on source/dest/port/identity.
3. Be blocked by a **stateless NACL** on ephemeral return ports at the subnet.
4. Be dropped by an **NVA firewall** based on state or inspection policy.
5. Reach the host but be blocked by the **guest OS firewall** or have no listener.
6. Pass TCP but be rejected by TLS mTLS/auth/WAF at a higher layer.

Thus **a route is not a permission**, and a permission does not create a route when no path exists.

### 12.2. SGs, NSGs, and NACLs Are Not the Same

| Component | Typical scope | What to check |
| --- | --- | --- |
| AWS Security Group | Attached ENI/resource, stateful | Inbound/outbound rules, referenced SGs, source/dest, protocol, ports |
| AWS Network ACL | Subnet boundary, stateless | Both directions and ephemeral return port ranges, ordered deny/allow |
| Azure NSG | Subnet/NIC depending on attachment, stateful | Effective security rules, priority, source/dest/service tags, ASGs |
| GCP VPC firewall rules/policies | VPC/network targets/identities per model | Direction, priority, target tags/service accounts, allow/deny |
| Guest OS firewall | Inside VM namespace | nftables/iptables, Windows Defender Firewall, listener |
| NVA/cloud firewall | Explicit inspected hop or managed firewall | Route steering, rule verdict, SNAT/state, and return symmetry |

This table is indicative; cloud platforms continually add policy types and monitoring features. Inspect the **effective policies** of the exact NIC/subnet/project rather than just reading a rule named "allow-443".

### 12.3. Stateless Return Ports: A Common Trap

When a TCP client connects to `destination:443`, the source uses an **ephemeral source port**, such as 52000. The server's response has `source port 443` and **destination port 52000**. A stateless NACL must allow both outbound and return directions with the appropriate port ranges and directions, not just inbound destination 443. Allowances should match workload/OS NAT characteristics and corporate policy rather than being opened unrestrictedly if unnecessary.

### 12.4. Do Not Use Ping as a TCP Health Check

ICMP Echo can be filtered or rate-limited independently of TCP. Ping failing while TCP/443 and HTTPS pass is a valid configuration. Ping passing while TCP connect is refused may simply mean no listener is running. Use the **application's actual protocol/port** and record DNS/TCP/TLS/HTTP status separately.

## 13. IPv4, IPv6, and Dual-Stack: Two Different Paths

### 13.1. One Hostname Can Select Two Address Families

~~~text
api.example.com -> A    203.0.113.80
api.example.com -> AAAA 2001:db8:100::80

Guest OS:
  IPv4 destination -> IPv4 route table, 0.0.0.0/0 or another v4 prefix
  IPv6 destination -> IPv6 route table, ::/0 or another v6 prefix
~~~

A VM with IPv4 outbound via NAT but lacking a suitable IPv6 route/gateway may succeed over A and fail over AAAA. Conversely, IPv6 might exit directly via a separate gateway and policy; DNS/Happy Eyeballs/fallback can make behavior appear intermittent over time.

**Do not run `curl https://api.example.com` once and conclude both IPv4 and IPv6 work.** In authorized tests, force the family with `curl -4`/`curl -6` and record the remote IP, route, and HTTP outcome.

### 13.2. IPv6 Egress-Only vs. IPv4 SNAT

Some clouds provide IPv6-only egress constructs (such as AWS egress-only Internet Gateway) to permit outbound IPv6 connections and return state under the provider's model. That **is not an IPv4 NAT gateway**, and the IPv6 source address may remain untranslated rather than becoming a public IPv4 IP. Other clouds have their own semantics for IPv6 public/private addressing and Internet access.

Do not assume `::/0` points to the same Internet Gateway/IPv4 NAT, do not add NAT66 unless the architecture requires it, and do not block all ICMPv6 since Neighbor Discovery and Packet Too Big play essential operational roles.

### 13.3. Dual-Stack Security and Subnet Routes

A firewall rule allowing only `10.42.0.0/16` (IPv4) does not automatically apply to IPv6 destinations. An application listener bound to `0.0.0.0` does not necessarily bind `::` across all OSes/socket modes. Verify A/AAAA records, virtual NIC IPv6 assignments, effective IPv6 routes, security rules, and listeners for the right family.

### 13.4. Avoid Mis-Simulating HTTPS When Pinning an IP

When forcing a destination IP, you still need the hostname for SNI/certificate verification. Use `curl --resolve api.example.com:443:203.0.113.80 https://api.example.com/` to test a candidate IPv4 address while keeping the hostname. For IPv6 literals, cURL typically uses bracket notation in `--resolve`; confirm your build/tool version. Do not add `-k` to hide certificate failures when checking HTTPS health.

## 14. Comparing Route Table Models Across AWS, Azure, and Google Cloud

### 14.1. Brief Comparison Table

| Aspect | AWS VPC | Azure VNet | Google Cloud VPC |
| --- | --- | --- | --- |
| Virtual network unit | VPC | VNet | VPC network |
| Subnet | Bound to an Availability Zone | Subnet inside VNet/region per provider semantics | Subnet is a regional resource |
| Basic routing mechanism | Route tables with subnet associations (main/explicit), local routes, and targets | System routes + UDR (route table attached to subnet) + BGP/effective routes | VPC network routes, route priorities/tags, dynamic and policy-based routes per model |
| Internet outbound | IGW/public IP; private workloads typically NAT gateway per architecture | Default/system route and outbound connectivity via NAT Gateway/LB/Firewall/provider config | Default internet gateway next hop + external IP or Cloud NAT for eligible resources |
| Security | Security Groups, NACLs, host controls | NSG, Azure Firewall/NVA, host controls | VPC firewall rules/policies, tags/service accounts, host controls |
| Private service access | Interface/gateway endpoints, PrivateLink | Private Endpoint/Private Link, service endpoints | Private Service Connect, Private Google Access, and other constructs |
| Inter-network | Peering, Transit Gateway, VPN/Direct Connect | Peering, hub-spoke, Virtual WAN, VPN/ExpressRoute | VPC peering, Network Connectivity Center, VPN/Interconnect |

This is a **conceptual map**, not a claim of feature or policy equivalence. Cloud networking varies by region, tier, and version; during real deployments, verify effective configurations and the provider's current official documentation.

### 14.2. Differences That Frequently Cause Misdiagnosis

- **AWS:** A subnet route table uses either the main association or an explicit association; finding no explicit association does not mean the subnet has no routes. AWS public NAT Gateways are typically targeted from private subnets, while public subnets route to the IGW.
- **Azure:** Subnets use **system routes and UDRs**, and may receive BGP routes; NIC effective routes show the combined outcome. Azure NAT Gateway is **associated with a subnet** for outbound NAT, not simply configured as an AWS-style `0.0.0.0/0 -> nat-id` route. An explicit UDR to an NVA can alter the egress path.
- **Google Cloud:** Routes are typically network-scoped, without AWS-style "one route table associated per subnet." Cloud NAT is configured on a Cloud Router, yet **Cloud Router is not a dataplane router traversed by all NAT packets**; Cloud NAT is not a route next hop like an AWS NAT Gateway. You must inspect VM interfaces/VPC, the default internet gateway route, NAT eligibility, and firewalls.
- **All providers:** The return route, policies, source IP, and destination DNS determine the end-to-end flow; a dashboard route entry alone cannot validate the application.

## 15. AWS VPC: Reading Subnet Associations, Targets, and Interfaces

### 15.1. Hop by Hop in a Common AWS Design

~~~text
Instance A:
  ENI eni-client, private IP 10.42.10.25
  Subnet subnet-app-a (10.42.10.0/24)
  VPC vpc-demo (10.42.0.0/16)

VPC subnet route table:
  10.42.0.0/16 -> local
  0.0.0.0/0 -> nat-gw-example

NAT gateway:
  Located in a public subnet with relevant egress association
Public subnet route table:
  0.0.0.0/0 -> igw-example

Remote:
  Public destination 203.0.113.80:443
~~~

In this AWS-style **public NAT Gateway** example, public destinations travel through NAT → Internet Gateway. Destination `10.42.20.40` inside the VPC matches the local route and skips NAT. Private destination `10.99.0.20` may match a peering/transit route more specific than the default.

### 15.2. Read-Only AWS CLI Commands

~~~bash
# Replace REGION/VPC/SUBNET/ENI with real authorized resource IDs.
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-EXAMPLE \
  --region REGION

# List VPC route tables and verify both main and explicit associations.
aws ec2 describe-route-tables \
  --filters "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION

aws ec2 describe-nat-gateways \
  --filter "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION

aws ec2 describe-security-groups \
  --filters "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION

aws ec2 describe-network-acls \
  --filters "Name=vpc-id,Values=vpc-EXAMPLE" \
  --region REGION
~~~

The IDs `eni-EXAMPLE`/`vpc-EXAMPLE` and `REGION` are placeholders; they will **not succeed** until replaced with real values. Run only under an authorized role/account. Describing all route tables in a VPC can produce large output; filter to relevant tables once associations are known, and avoid pasting full IAM/network inventories into tickets.

### 15.3. Read Associations, Not Just Table Names

A route table may hold the **main association** serving subnets without explicit associations. When a subnet "shows no attached route table," inspect the VPC's main route table and route associations. Also check target states; a route pointing to a deleted peering/VPN/ENI becomes a blackhole.

### 15.4. ENI, Security Groups, NACLs, and Source/Dest Checks

AWS Security Groups attach to ENIs/resources with stateful semantics; subnet NACLs use stateless rules. An EC2 instance acting as a router/firewall generally requires **source/destination checks** configured for its forwarding role, along with OS IP forwarding, bidirectional routes, and policies; do not disable source/dest checks on normal application instances just because TCP times out.

### 15.5. Reachability Analysis and Flow Logs

AWS provides reachability/configuration analysis tools and VPC Flow Logs to aid investigation. **Reachability Analyzer validates paths based on configuration**, not whether the real application returns HTTP 200. Flow Logs may have aggregation, sampling, or delay and omit payloads; matched ACCEPT/REJECT entries must be aligned to the right ENI, direction, 5-tuple, UTC time, and NAT stage. Absence of log records does not prove no packets existed.

## 16. Azure VNet: Reading Subnet UDRs, NIC Effective Routes, and Next Hops

### 16.1. Visualizing an Azure Configuration

~~~text
VNet address space: 10.42.0.0/16
Subnet app: 10.42.10.0/24
VM NIC: 10.42.10.25

Effective routes may include:
  Virtual network route -> 10.42.0.0/16
  Custom UDR for 10.99.0.0/16 -> Virtual appliance 10.42.1.10
  Default route/system or UDR depending on design
NAT Gateway (if used): subnet-level association for outbound
NSG: at subnet/NIC depending on configuration
~~~

Azure has system routes, user-defined routes (UDRs), and potentially BGP routes. In many cases, **NIC effective routes** are a more reliable clue than looking at a UDR route table that exists in the portal without being attached to the source subnet.

### 16.2. Azure CLI: Read Without Modifying Resources

~~~bash
# Replace placeholders with real authorized subscription/resource group names.
az account show

az network nic show \
  --resource-group RG --name NIC

az network nic show-effective-route-table \
  --resource-group RG --name NIC

az network nic list-effective-nsg \
  --resource-group RG --name NIC

az network vnet subnet show \
  --resource-group RG --vnet-name VNET --name SUBNET

az network route-table route list \
  --resource-group RG --route-table-name ROUTETABLE
~~~

Some **effective route/NSG** commands require the VM/NIC to be in a supported state and appropriate RBAC permissions; if a command returns unsupported/permission denied, document the limitation rather than assuming an empty route table. Account/subscription context is critical, especially across multiple subscriptions with identical resource names.

### 16.3. Network Watcher and Path Diagnostics

Azure Network Watcher provides next-hop analysis, connection troubleshoot, packet capture, and IP flow verify depending on region, feature, and permissions. An example next-hop check specifying source/destination and VM:

~~~bash
# Run only with proper authorization, subscription, and exact resources.
az network watcher show-next-hop \
  --resource-group RG \
  --vm VMNAME \
  --source-ip 10.42.10.25 \
  --dest-ip 10.99.0.20
~~~

The next-hop output is a **routing analysis** under Azure config/semantics; it does not prove a complete HTTPS request succeeds. If Azure Firewall/NVA is the next hop, you still need policy verdicts, OS IP forwarding, and the return path.

### 16.4. Azure NAT Gateway Is Not an AWS-Style UDR Target

Azure NAT Gateway attaches to a subnet to provide outbound SNAT under Azure networking rules; do not look for an AWS-style UDR `0.0.0.0/0 -> NAT Gateway resource` to prove NAT is active. A default UDR pointing to Azure Firewall/NVA or a virtual network gateway can steer traffic down a different path. Inspect subnet NAT associations, effective routes, and firewall/flow logs.

## 17. Google Cloud VPC: Reading Routes by Network and VM Interface

### 17.1. Do Not Assume AWS-Style Subnet Route Tables

Google Cloud VPC has route types, system subnet routes, and custom static/dynamic/policy-based routes with priorities, next hops, and applicability per model. The VPC network is global in scope while subnets are regional; route selection and firewall policies have their own semantics. Do not assume "every subnet has its own attached route table like AWS" when troubleshooting GCP.

### 17.2. Read-Only Google Cloud CLI

~~~bash
# Replace PROJECT/VM/ZONE/NETWORK with verified resources.
gcloud config get-value project

gcloud compute instances describe VM \
  --zone ZONE --project PROJECT \
  --format='json(networkInterfaces)'

gcloud compute routes list \
  --project PROJECT

gcloud compute firewall-rules list \
  --project PROJECT

gcloud compute networks subnets list \
  --project PROJECT
~~~

`gcloud compute routes list` does not necessarily cover all dynamic/policy routes or effective forwarding in advanced networking scenarios; cross-check the model, Network Intelligence Center/Connectivity Tests, and effective routes in force. Only list resources in authorized projects, and avoid storing unnecessary sensitive output.

### 17.3. Cloud NAT, Default Internet Gateway, and External Addresses

In GCP, VMs without external IPs can make eligible outbound connections via **Cloud NAT** when routes, eligible subnet ranges, and NAT configurations apply; the default route to **default internet gateway** can remain part of the routing path. Cloud NAT is configured alongside Cloud Router, yet **Cloud Router acts as the control plane**, not a dataplane hop through which every NAT packet passes like a VM router. Do not look for an AWS-style `0.0.0.0/0 -> Cloud NAT ID` route.

VMs with external IPs generally follow direct Internet egress via VPC routing and the corresponding cloud NAT/1:1 mapping rather than necessarily traversing managed Cloud NAT. Confirm whether the VM has an external IP, its IP family, project/VPC, applicable firewalls, and NAT eligibility before proposing egress changes.

### 17.4. Connectivity Tests and VPC Flow Logs

Connectivity Tests/Network Intelligence Center help model/analyze route and firewall paths; VPC Flow Logs help observe traffic per resource and logging config. Limitations remain: telemetry snapshots, granularity, sampling, and no proof of TLS/HTTP responses. A "reachable" config test can point to a backend with no listening port.

## 18. VM Guest OS: First Evidence at the Real Source

### 18.1. Linux: Route and Source IP Selection for a Destination

~~~bash
# Actual addresses/interfaces.
ip -br addr
ip -4 route
ip -6 route
ip rule show

# Linux route lookup for an IPv4 destination (sends no packets).
ip -4 route get 203.0.113.80

# To simulate a specific local source IP:
ip -4 route get 203.0.113.80 from 10.42.10.25

# IPv6 route lookup when valid addresses and routes exist.
ip -6 route get 2001:db8:100::80
~~~

`ip route get` is a route lookup inside the **guest namespace**; it does not include cloud fabric route tables, network virtual appliances, or firewall policies. Output like `via 10.42.10.1 dev ens5 src 10.42.10.25` does not prove packets actually traversed NAT or the Internet—it only shows the OS's choice of logical source, interface, and next hop.

### 18.2. Linux: Checking Listeners and Sockets

~~~bash
ss -lnt
ss -tn
# With permissions, ss -tnp or ss -ti reveals process/cwnd/RTT.
~~~

If a remote client gets TCP connection refused while the listener only binds `127.0.0.1:443`, fix the bind/listener per architecture rather than altering cloud routes. Do not run `ss -lnt` on the source VM as proof the target server is listening; run it on the actual target VM or check corresponding server telemetry.

### 18.3. Windows: Interfaces, Effective Routes, and TCP Ports

~~~powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4

Test-NetConnection -ComputerName api.example.com -Port 443 -InformationLevel Detailed

# SourceAddress, InterfaceAlias, and RemoteAddress help correlate the probe.
Test-NetConnection -ComputerName 203.0.113.80 -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection -Port 443` tests **TCP connect**, not HTTP or TLS certificates. `PingSucceeded` (when present) is a separate ICMP signal; never conclude a port is closed solely because ping fails. If a Windows VM has two NICs, map `SourceAddress`/`InterfaceAlias` to the corresponding cloud NIC and subnet.

### 18.4. Containers/Pods Do Not Share the Host VM's Network Namespace

If the workload runs in Docker/Kubernetes, `ip route` in the host VM can differ from the Pod/container process's routes. Pods involve CNIs/overlays, egress NAT, network policies, and Service proxies; cloud flow logs see host IPs, SNAT, or tunnel packets. Record the **real source namespace** and pre-/post-translation addresses; never treat a host-level `curl` pass as equivalent to the application Pod path.

## 19. Testing DNS, TCP, TLS, and HTTP Against the Right Endpoint

### 19.1. DNS Determines the Destination IP Before Routing Is Evaluated

An FQDN can return multiple A/AAAA records, a CNAME through a CDN, a public IP, or a private endpoint via split DNS. Therefore:

~~~bash
# Linux VM or environment with matching tools.
getent ahosts api.example.com
dig api.example.com A
dig api.example.com AAAA

# Observe remote IP, HTTP status, and timings (where curl supports these variables).
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.example.com/health
~~~

These are syntax examples only; documentation addresses are not real Internet targets. Probe only authorized read-only endpoints. `time_namelookup`, `time_connect`, `time_appconnect`, and `time_total` are **cumulative timestamps** in cURL—do not add them together. An HTTP `code=000` requires reading stderr and the exit status; do not assume every failure is a TCP route issue.

### 19.2. Separate TCP Checks from TLS/HTTP

~~~text
1) Hostname -> selected IP?       DNS
2) Source NIC/IP -> next hop?      guest route + cloud effective route
3) TCP connect IP:443?            SYN/SYN-ACK/ACK
4) TLS handshake verify?          SNI, cert SAN/trust, ALPN, TLS version
5) GET /health right Host/path?    HTTP status/body and backend application
~~~

- TCP refused indicates no listener or active reject; **different** from timeout.
- TCP timeout can stem from forward/return path drops, an unreachable next hop, a firewall, or an unresponsive peer; a single boolean cannot pinpoint the hop.
- A TLS certificate mismatch after TCP connect is a TLS identity error, not something to "fix" by guessing route changes.
- HTTP 403/404/503 proves an HTTP response came from a responder, though not necessarily from the **intended backend**.

### 19.3. Pinning an IP While Preserving the TLS Hostname

~~~bash
# Replace documentation address with an authorized remote IP.
curl --resolve api.example.com:443:203.0.113.80 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -v https://api.example.com/health
~~~

Unlike `curl https://203.0.113.80/`, this keeps the **hostname in the URL** for Host/SNI/certificate verification. However, through a **forward proxy**, cURL may connect to the proxy first and let the proxy resolve/dial the origin; `--resolve` may not affect the hop you expect. Check proxy environment/config, CONNECT tunneling, and the selected IP.

### 19.4. Compare Each IP and Address Family Individually

If DNS returns `203.0.113.80` and `203.0.113.81`, each IP may belong to a different edge or zone. Build a comparison table from the same VM and URL/port:

| UTC | Source NIC/IP | Remote IP | TCP | TLS | HTTP | Next hop |
| --- | --- | --- | --- | --- | --- | --- |
| 09:00:00 | ens5/10.42.10.25 | 203.0.113.80 | Pass | Pass | 200 | NAT A |
| 09:00:05 | ens5/10.42.10.25 | 203.0.113.81 | Timeout | Not tested | Not tested | NAT A |
| 09:00:10 | ens5/10.42.10.25 | 2001:db8:100::80 | No route | Not tested | Not tested | IPv6 missing |

This hypothetical table shows that **a single IP or IPv6 path can fail independently**; do not lump it into "Internet connectivity is completely down."

## 20. Reading Packet Captures, Flow Logs, and Matched Verdicts

### 20.1. On the VM: Which Packets Actually Leave the Guest?

In an authorized Linux capture environment:

~~~bash
# Narrow 5-tuple, illustrative destination in documentation range.
sudo tcpdump -ni any 'host 203.0.113.80 and tcp port 443'

# View only ICMP/ICMPv6 for routing/PMTU when authorized.
sudo tcpdump -ni any 'icmp or icmp6'
~~~

**Warning:** `tcpdump` requires capture privileges and can expose IPs, hostname metadata, cleartext, cookies, or tokens; capture only the needed flow, enforce retention/ACLs, and never attach secrets to public tickets. Do not run unbounded captures across an entire VM/network without approval.

If SYN leaves `ens5` without a SYN-ACK returning, the fault could lie at any hop **after guest egress or on the return path**; this alone does not identify which gateway dropped it. If SYN-ACK arrives and the TCP ACK completes, TCP connect succeeded; focus next on TLS/app layers.

### 20.2. Flow Logs Can Observe at Different Sides of NAT

~~~text
Client guest capture:
  10.42.10.25:51834 -> 203.0.113.80:443 TCP SYN

VPC flow/NAT telemetry:
  Pre-NAT or post-NAT tuple depending on provider logging point
  Decision ACCEPT / REJECT or routing metadata (if supported)

Remote app:
  NAT_PUBLIC_IP:42019 -> 203.0.113.80:443
~~~

There is no universal rule that every cloud flow log displays **both pre-NAT and post-NAT** in a single record. Fields, directions, aggregation, sampling, and supported resources vary. Read the schema of the enabled flow log type and correlate translations via NAT telemetry when available.

### 20.3. "ACCEPT" Is Not "HTTP 200"

A flow log `ACCEPT` usually means policy permitted traffic at the observed point—it does not prove the packet reached the destination, TLS succeeded, the backend is healthy, or the response returned. A `REJECT` matching tuple/time/policy is stronger evidence of a denial point, though a rejection can belong to a **different flow** if the source port/IP differs. Never rely solely on aggregate ACCEPT/REJECT counts without the 5-tuple.

### 20.4. Traceroute Does Not Reveal Every Virtual Gateway

~~~bash
# From an authorized source: observed packet paths at hops that respond.
traceroute 203.0.113.80

# Or on Windows:
# tracert -d 203.0.113.80
~~~

Virtual gateways, hypervisor hops, or security middleboxes may not return TTL-exceeded messages or appear like traditional routers. `*` entries can reflect ICMP rate-limiting or filtering, **not proof** that TCP/443 is dropped at that hop. Actual TCP paths may also differ from ICMP/UDP traceroute due to QoS/ECMP, proxies, or tunnels.

### 20.5. Cloud Configuration Analyzers Are Not Packet Captures

Tools like AWS Reachability Analyzer, Azure Network Watcher, or Google Cloud Connectivity Tests can rely on **configuration models/telemetry** to report routing/firewall decisions. A configuration result of "reachable" does not mean the application is listening, TLS completes, or the cloud gateway is free of runtime/load issues. Conversely, an empty flow log may result from disabled logging, delay, or sampling rather than zero packets.

## 21. Designing a Comparison Matrix by Subnet, Zone, Gateway, and Destination

### 21.1. Hold the Workload Constant While Changing One Variable

| Test | Source | Destination | Intentional difference |
| --- | --- | --- | --- |
| T1 | VM A in app-subnet A | Private backend in VPC | Local/private path |
| T2 | VM B in app-subnet B | Same private backend | Source subnet/route association |
| T3 | VM A | Public endpoint IP X TCP/443 | Default egress path |
| T4 | VM B | Same public IP X TCP/443 | Different NAT/egress AZ/subnet |
| T5 | VM A | Public endpoint IP Y TCP/443 | Different destination/remote edge |
| T6 | VM A | Private endpoint IP TCP/443 | Private endpoint route/DNS |

Do not conclude "NAT A is broken" from T3 failing and T4 passing if VM A and B have **different SGs, different apps, or different IP families**. Standardize security identity and test clients (or document differences), compare per-subnet effective routes/next hops, and verify whether VMs share the same zone.

### 21.2. Always Record the Return Path

A TCP test from A→B is not a one-way physical test: it requires packets A→B and B→A. If A→B times out while B→A TCP connect succeeds, source/dest roles, ports, or rules may differ; you cannot claim "the A→B link is broken one way" without captures and policy verdicts.

In private networks, check the **destination subnet and transit attachment** routes back to the source prefix. With outbound SNAT, the remote server replies to the public NAT IP; the return mapping lives in NAT state rather than a remote route back to RFC1918.

### 21.3. When Are Zone-Specific Measurements Needed?

If failures occur only in one AZ/zone, inspect per-subnet effective routes and NAT placement, gateway health/availability, cloud firewall rules, region-specific DNS answers, and node/NIC attachments. If a source reaches backends in the same subnet but not cross-subnet backends, prioritize routes/ACLs/NVAs. If failures start right after attaching a secondary NIC, prioritize guest source-selection and policy routing.

### 21.4. Minimum Observation Table

~~~text
UTC | Src VM/NIC/IP | Src subnet/zone | Dest IP:port/proto
    | Guest route result | Cloud effective next hop
    | SG/NSG/NACL/firewall verdict | NAT before/after
    | SYN sent? SYN-ACK received? | TLS/HTTP result
    | LB/upstream ID | Trace/request ID | Limitations
~~~

Record each test run individually rather than a single "pass/fail" summary. If a cloud API returns routes at T+20 minutes while the incident occurred at T0, explicitly note the config snapshot timing.

## 22. Route Selection Examples You Can Calculate by Hand

### 22.1. Local, Private Peer, and Default

~~~text
Effective route table (conceptual model):
10.42.0.0/16       -> local
10.99.0.0/16       -> transit hub
10.99.30.0/24      -> inspection appliance
203.0.113.128/25  -> inspection appliance
0.0.0.0/0          -> default egress/NAT
~~~

Lookup by destination:

| Destination IP | Longest matching prefix | Expected next hop |
| --- | --- | --- |
| `10.42.20.40` | `10.42.0.0/16` | Local virtual network |
| `10.99.50.15` | `10.99.0.0/16` | Transit hub |
| `10.99.30.20` | `10.99.30.0/24` | Inspection appliance |
| `203.0.113.180` | `203.0.113.128/25` | Inspection appliance |
| `203.0.113.40` | `0.0.0.0/0` | Default egress |
| `198.51.100.25` | `0.0.0.0/0` | Default egress |

**Condition:** this table illustrates eligible routes and longest-prefix logic only. In a real cloud, a more specific static route may be constrained by policy/provider target-type rules, or equal-prefix routes may differ in priority/status; inspect actual effective routes instead of copying this model as a deployment configuration.

### 22.2. DNS Can Cause a Different Route to Be Selected

~~~text
db.example.com -> 10.99.30.20 (private zone)
=> takes inspection appliance via /24

db.example.com -> 203.0.113.40 (different public resolver)
=> takes default egress/NAT via /0
~~~

This is why running DNS lookup **from the actual source VM** is mandatory before reading route tables. An IP copied from a laptop outside the VPN can cause you to inspect the wrong routes entirely.

### 22.3. A Specific Route May Intentionally Steer Through a Firewall

Suppose the network team adds `10.99.30.0/24 -> inspection appliance`, taking precedence over `10.99.0.0/16 -> transit hub`. If the appliance lacks IP forwarding or a return route, only database subnet `10.99.30.0/24` fails, while services in `10.99.40.0/24` continue working. You do not need to modify the default NAT route to fix this DB outage.

### 22.4. Prefix Length Is Not a Performance Metric

A `10.99.30.0/24` route has a longer prefix than `10.99.0.0/16`; **do not assume** "24 is bigger than 16 so this path is faster." Prefix length determines match specificity, not latency or bandwidth. Route priority/metric is a separate attribute, and traffic performance must be measured independently.

## 23. 12-Step Cross-Layer Diagnostic Workflow

1. **Pin down the symptom:** URL/hostname, port, protocol, verbatim error, UTC timestamp, affected VM/region/zone count, most recent deployment/network change.
2. **Identify the source:** specific VM/Pod/client, cloud account/project/subscription, virtual NIC, primary/secondary IP, OS routes/policies, and any proxy/VPN in use.
3. **Identify the destination:** actual DNS A/AAAA answers from the same client, actual remote IP selected by the app, public/private endpoint, selected LB/backend if any.
4. **Inspect IP family and guest routes:** `ip route get`/Windows `Get-NetRoute`, source/interface/next-hop, evaluating IPv4 and IPv6 separately.
5. **Inspect effective cloud routes:** exact subnet/NIC/VPC network/attachment, longest matching prefix, route priority/state, next hop, and actual route-table association.
6. **Follow the next hop:** local, IGW, NAT, NVA, VPN, peering, transit, private endpoint, or blackhole; verify attachment/zone/route propagation.
7. **Inspect policies:** source egress, destination ingress, stateless NACL return ports, cloud firewall/NVA, host firewall, and endpoint authorization.
8. **Check the return path:** source prefix or NAT public IP, reverse route, stateful firewall symmetry, NAT mapping, and source/dest transformations.
9. **Check the TCP packet path:** Did SYN leave the client? Reach the target? Return SYN-ACK? Any RST/ICMP errors or drop logs? Record exact tuple/UTC.
10. **Check TLS/HTTP/gRPC:** certificate/SNI/ALPN, Host/path/status, proxy/backend/request ID; do not stop at TCP connect True.
11. **Controlled comparison:** same destination from another subnet/zone, same source to another IP, same API over private/public paths, changing one variable without flooding production.
12. **Change and verify:** pick the smallest fix with an owner/canary/rollback; compare the same source/dest/protocol before and after, along with p95/error rate and security negative controls.

### 23.1. Branching Decision Flow

~~~mermaid
flowchart TD
  A["Actual destination IP known?"] -->|No| DNS["Check DNS, split-horizon, cache"]
  A -->|Yes| RT["OS route and effective cloud route"]
  RT -->|No route or blackhole| R["Fix route/attachment under change control"]
  RT -->|Valid next hop| P["Policy/return route/NAT evidence"]
  P -->|Matched deny| F["Address exact rule/zone/protocol"]
  P -->|No deny yet| T["TCP SYN/SYN-ACK, two-sided evidence"]
  T -->|TCP fail| L["Listener/firewall/route/NAT/return path"]
  T -->|TCP pass| H["TLS/HTTP/gRPC/business response"]
~~~

This diagram is an **investigation workflow**, not a recommendation to automatically modify infrastructure. Absence of a matched deny log does not rule out policy; a missing packet capture may reflect missing permissions or observability rather than absence of traffic.

## 24. Symptom → Hypothesis → Discriminating Evidence Matrix

| Symptom | Hypothesis worth checking | Minimum evidence |
| --- | --- | --- |
| Private VM cannot reach public Internet | Default egress route/NAT/SG/DNS | Source NIC, selected IP, effective /0, NAT state, SYN |
| Private VM only fails to reach one CIDR | More specific route/peering/transit/NVA | Destination prefix, next hop, return route |
| Same-subnet passes, cross-subnet fails | UDR/NACL/NSG/NVA/local subnet policy | Route associations of both subnets, matching denies |
| VM in AZ A passes, AZ B fails | NAT AZ placement/association, subnet routes, ACL | Compare effective routes and gateway health by source |
| Public DNS name works, private FQDN fails | Split DNS/private zone association | A/AAAA/CNAME from source, selected remote IP |
| TCP refused | Service not listening or policy REJECT | RST/source, listener, host firewall |
| TCP timeout with outbound SYN observed | Drop on forward/return path | Destination VM capture, flow logs, and NAT mapping |
| SYN-ACK leaves server, never reaches client | Return route/NAT/stateful firewall | Two-sided captures, matching reverse path |
| Ping passes, TCP/443 fails | Separate L4 listener/rules | TCP port probe/SYN-RST, do not substitute ICMP |
| TCP/443 passes, TLS fails | Cert/SNI/trust/ALPN/mTLS | TLS stderr/cert/edge logs |
| TLS passes, HTTP 503 | LB/backend/health/upstream | Request ID, selected backend, LB/app logs |
| Public API passes, private endpoint fails | Private DNS/endpoint policy/routing | Private IP resolution, endpoint connection status |
| Private VM outbound passes, unsolicited inbound fails | Intended NAT behavior | Stateful mapping/inbound architecture, do not blame NAT |
| HTTP slow under load, no drops | Queue/CPU/proxy/backend/scale | p95, socket counters, gateway saturation |
| Same hostname passes IPv4, fails IPv6 | IPv6 route/ACL/listener | A/AAAA, effective ::/0, v6 TCP/TLS |
| Route present but next hop down | Blackhole/attachment/VPN peer | Route state + gateway/tunnel/attachment telemetry |
| Admin VM test passes, app Pod fails | Different source identity/namespace/proxy | Guest/container source IP, policies, NAT |
| NAT public IP denied by partner | Source SNAT egress identity | Remote logs, public egress IP, allowlist |
| Traceroute shows `*` yet HTTPS passes | ICMP hop replies filtered | TCP/TLS/HTTP success proves otherwise |
| Takes minutes after route change | Control-plane convergence, caches, connections | Route modification time, flow state, retry timeline |

This table only helps prioritize checks; a single symptom may involve multiple layers at once, and routes/NAT/security may change during the incident window. Clearly separate **what has evidence** from **what is only a hypothesis**.

## 25. Scenario A — Private Subnet Cannot Reach the Internet Despite a Default Route

**Hypothetical context:** An application on VM `10.42.10.25` in an AWS-style private subnet needs to call `203.0.113.80:443`. Guest `ip route` shows a default gateway; DNS returns the right IP. TCP connect times out to all public APIs, while reaching backend `10.42.20.40` inside the VPC passes.

**Simulated data:**

~~~text
VM client: 10.42.10.25 (subnet-app-a)
Guest route: default via subnet logical gateway, dev ens5
Cloud private subnet effective route:
  10.42.0.0/16 -> local
  0.0.0.0/0 -> nat-gw-old (state: blackhole/invalid)
Public subnet:
  0.0.0.0/0 -> igw-main
NAT gateway expected:
  nat-gw-new (healthy, different resource ID)
TCP to remote 203.0.113.80:443 -> timeout
TCP to local VPC 10.42.20.40:443 -> pass
~~~

**Analysis:** The guest default route only points to the cloud logical gateway; the effective cloud route points to an old NAT target that cannot forward. The local VPC route works because its prefix is more specific, so private traffic passes. If the real cloud API shows the route in `blackhole` or a nonexistent target, that is strong evidence of an egress route issue. Do not open SG `0.0.0.0/0` to fix an invalid next hop.

**Verification:** Confirm the right subnet association (not confusing with the main route table), route state/target, NAT subnet/Elastic IP/IGW path, and all firewall controls. Compare against a VM in another private subnet using a healthy NAT and the same API/port. **Change:** update the private subnet egress route/attachment under change approval with a rollback to the verified config.

**Post-check:** TCP/TLS/HTTPS to the approved endpoint passes, public egress IP is as expected, NAT errors decrease, and local VPC and negative controls still enforce policy.

## 26. Scenario B — Azure UDR Forces Traffic Through an NVA, Asymmetric Return Path

**Hypothetical context:** VM A `10.42.10.25` in the app subnet calls database VM B `10.42.20.40:5432`. Azure effective routes on NIC A have a specific UDR `10.42.20.0/24 -> VirtualAppliance 10.42.1.10`; NIC B still has a direct route back to `10.42.10.0/24`. The NVA is a stateful firewall that must see both directions.

~~~text
A guest sends: 10.42.10.25:53000 -> 10.42.20.40:5432
A effective route: /24 -> NVA 10.42.1.10
NVA sees SYN and forwards to B
B sees SYN, sends SYN-ACK to A
B effective route to A: direct VNet path, not NVA
NVA state for this flow is incomplete/asymmetric relative to policy
Client result: intermittent timeout or stateful filtering failure
~~~

**Note:** Lack of symmetry does not automatically break every flow; it depends on the appliance, NSGs, and forwarding path. This is an investigation model—trace on the NVA and check NIC/flow logs to confirm **actual packets diverge**.

**Verification:** `az network nic show-effective-route-table` for both A and B, subnet UDR associations, NVA IP forwarding in both cloud and guest OS, appliance session logs, Azure NSGs, and two-sided captures. Do not conclude from A's route table alone.

**Change:** Fix return steering/UDR or inspection architecture so both directions traverse the stateful hop per policy; ensure change ownership and rollback. **Post-check:** TCP handshake stabilizes, DB app queries succeed, both forward and return paths appear in logs, and unrelated networks are not unexpectedly forced through the NVA.

## 27. Scenario C — Public Load Balancer Accepts TCP but Backend Returns HTTP 503

**Hypothetical context:** Users access `https://app.example.com`, and DNS returns a public VIP. From the client, TCP/443 connects and the TLS certificate is valid, yet HTTP returns 503. A technician thinks the user's default route is wrong.

~~~text
Client -> Public VIP TCP/443: connected
TLS hostname/certificate: valid
HTTP GET /api/items: 503
Edge access log:
  frontend accepted, request-id=demo-506
  selected upstream pool: no healthy targets
Backend health:
  target VM 10.42.20.40:8080 marked unhealthy
Backend app log:
  service not listening after rollout, or upstream dependency failed
~~~

**Analysis:** Because HTTP 503 and a request ID were received from the edge, the client→public frontend path already works at least up to L7. Inspect the **second leg** (LB→backend), selected target, container port, subnet routes/NSGs, and app readiness. The fault likely lies in app health rather than the cloud network.

**Verification:** Check probes from the LB/health mechanism toward the backend (via supported telemetry), VM listeners, routes/SG/NSG/NACL between edge and backend, endpoint health, and app logs. Do not assume the backend is down solely from 503; `no healthy targets` may stem from a wrong health-check path.

**Fix:** Update the target group/health check/port or fix the app/backend based on evidence. **Post-check:** edge HTTP/2xx business paths pass, TLS is not bypassed, backend health remains steady, 5xx rates drop, and policies remain intact if no route deny was found.

## 28. Scenario D — Peering Exists Without a Return Route to the Source

**Hypothetical context:** Network A `10.42.0.0/16` is peered/connected via transit with Network B `10.99.0.0/16`. VM `10.42.10.25` in A calls VM `10.99.20.30:443` in B; A's effective route has a next hop toward B. Server logs/captures in B show SYN arriving, yet the client times out.

~~~text
A effective route to 10.99.0.0/16 -> peering/transit attachment
B capture: SYN src=10.42.10.25 -> dst=10.99.20.30:443 arrives
B TCP listener: SYN-ACK emitted
B effective route to 10.42.0.0/16 -> default egress/NVA wrong next hop
A capture: no SYN-ACK
~~~

**Analysis:** A→B forward routing exists, but the **B→A return path is wrong**. A control-plane peering relationship does not create every subnet/attachment route propagation or communication permission. If IP ranges overlap, ambiguity and peering restrictions must also be checked.

**Verification:** Read B's routes back to the source prefix, transit attachment associations, and cloud flow logs in both directions; track actual SNAT/source IP if an NVA is present. Avoid altering the entire VPC's default route just to "let A return."

**Fix:** Add or correct the return route or transit propagation per design and firewall policies, without introducing transitive routing that violates provider constraints. **Post-check:** A→B TCP/TLS/HTTP passes; B→A traffic still adheres to policy; non-peered networks are not exposed unintentionally.

## 29. Scenario E — IPv4 Egress Is Healthy, IPv6 Is Selected Without a Path

**Hypothetical context:** `api.example.com` returns both A and AAAA records. A dual-stack Linux VM has healthy IPv4 default egress/NAT, but its IPv6 NIC/route is incomplete. Browsers or runtimes try AAAA first and occasionally fall back to IPv4, causing slowness or intermittent failures.

~~~text
dig api.example.com A:
  203.0.113.80

dig api.example.com AAAA:
  2001:db8:100::80

ip -4 route get 203.0.113.80:
  dev ens5 src 10.42.10.25 default path OK

ip -6 route get 2001:db8:100::80:
  Network is unreachable (in this example)

curl -4 https://api.example.com/health:
  TCP/TLS/HTTP pass

curl -6 https://api.example.com/health:
  connect/route fail
~~~

**Analysis:** An IPv4 NAT route does not automatically provide `::/0` or IPv6 egress. When the app picks AAAA, the failure comes not from wrong DNS—it received an IPv6 address—but from the **network/address family path**. IPv6 firewalls/SGs and listeners must also be checked if a v6 route exists.

**Remediation:** Properly design IPv6 egress gateways/routing/security for the workload or adjust record/address-family strategy with approval; do not disable IPv6 organization-wide or strip public AAAA records without evaluating IPv6-only clients.

**Post-check:** Both A and AAAA paths work as required, HTTPS verification passes on both families, and PMTUD ICMPv6 is not blocked causing large-payload failures.

## 30. Scenario F — Private Endpoint DNS Zone Mismatch Sends Requests to the Internet

**Hypothetical context:** VNet A is allowed to access a managed database via private endpoint `10.42.20.50`. A VM in the app subnet uses a corporate resolver that fails to forward the private zone properly; the same hostname `db.example.com` resolves to a public IP instead of the private IP. Firewalls block public DB access, causing the app to time out.

~~~text
Expected inside VNet:
  db.example.com -> 10.42.20.50
  route: private/local endpoint path

Observed on client VM:
  db.example.com -> 203.0.113.90
  route: 0.0.0.0/0 -> Internet/NVA egress
  TCP/443 to public DB endpoint -> policy deny

Test forcing private endpoint IP with hostname:
  TCP/TLS check depends on private endpoint connection/policy
~~~

**Analysis:** Here **DNS chooses the wrong destination**, causing route lookup to direct the flow through default egress instead of the private endpoint path. Fixing the NAT gateway will not solve the root cause as long as the hostname resolves to a public IP. Conversely, resolving the private IP while endpoint approval or NSG denies it can also fail—requiring two separate layers of evidence.

**Verification:** DNS answers from the actual source VM/resolver, private DNS zone links/forwarders, endpoint connection status, NIC effective routes to the private IP, NSGs/firewalls, and TLS SNI. Do not alter the managed service's public DNS or open public access to work around broken split DNS.

**Fix:** Correct the private DNS zone association/forwarding with owner approval and rollback; validate across multiple VMs/subnets/private endpoint names, confirm TLS/DB auth succeeds, and verify the public endpoint remains blocked under security policy.

## 31. Scenario G — GCP Cloud NAT Has the Right Route but Egress Is Unusable

**Hypothetical context:** A GCP VM without an external IP sits in the app subnet. The VPC has a default route to the default internet gateway. Cloud NAT is configured, yet the VM's subnet/source ranges are excluded, or NAT port allocation hits pressure under load spikes.

~~~text
VM IP: 10.42.10.25, no external IP
Guest route: default via virtual subnet gateway
VPC effective/default route: next-hop default internet gateway
Cloud NAT config: NAT applies only selected subnets/ranges
VM's subnet/range: not included (scenario 1)

Or:
Cloud NAT metrics: port allocation/connection failures at load peak
NAT flow logs: relevant drops/failures
~~~

**Analysis:** In GCP, Cloud NAT does not necessarily appear as a **route target**. Having a default route is insufficient for a private VM to get usable public egress; NAT eligibility, public IP/port allocation, and egress firewall rules are also required. If NAT works but the remote API blocks the public egress IP, routing/NAT may be fine while the application suffers a remote deny.

**Verification:** VM network interface/external IP, VPC routes, Cloud Router NAT config/coverage, NAT metrics/logs, egress firewalls, and selected remote IP. Distinguish lack of source NAT coverage from port exhaustion, DNS failure, or remote allowlist failure.

**Fix:** Add the proper subnet/IP ranges or capacity/port allocation per approved architecture without unconditionally opening egress for all subnets. **Post-check:** HTTP/TLS passes from the exact VM, public egress identity matches expectations, NAT errors drop, and out-of-scope sources gain no extra access.

## 32. Scenario H — Multi-NIC VM Picks the Wrong Source IP and Cloud Route

**Hypothetical context:** A gateway/application VM has `ens5` in app subnet `10.42.10.0/24` and `ens6` in management subnet `10.42.50.0/24`. Even though the app subnet's cloud table has a private route to `10.99.0.0/16`, the application binds source IP `10.42.50.25` and OS policy routing sends packets via `ens6`. Connections to the peer fail.

~~~text
NIC ens5:
  IP=10.42.10.25, subnet-app, cloud next hop -> transit hub for 10.99/16

NIC ens6:
  IP=10.42.50.25, subnet-mgmt, different route/default policy

Command shell without bind:
  ip route get 10.99.20.30 -> dev ens5 src 10.42.10.25

Application bind:
  src=10.42.50.25
  ip route get 10.99.20.30 from 10.42.50.25 -> dev ens6

App TCP connect:
  timeout / source not permitted by peer firewall
~~~

**Analysis:** An operator inspecting only the **app subnet** route table sees everything looking correct, yet the actual flow leaves from the **mgmt NIC and a different source IP**. Security groups/NSGs and route associations apply to the wrong NIC/subnet, and peer ACLs and return paths also depend on the source prefix.

**Verification:** Application socket binding/OS routing rules, `ip route get DEST from SOURCE`, VM NIC inventory, and source-destination tuples from flow logs. For forwarding appliances, check IP forwarding/source-dest checks and return routes, without disabling these protections on regular VMs.

**Fix:** Adjust application bind/source selection or policy routing/NIC attachments per architecture with change approval. **Post-check:** correct source NIC/subnet/identity, business TCP/TLS/HTTP passes, and the management network does not become an unintended public egress path.

## 33. Self-Check Exercises with Answers

### Exercise 1 — Reading a Subnet from CIDR

A VM has IP `10.42.10.25/24`. What is its subnet network address? Does it belong to `10.42.20.0/24`?

**Answer:** Its subnet is `10.42.10.0/24`. It does not belong to `10.42.20.0/24`. In the cloud, usable IPs may be fewer than 256 due to provider-reserved addresses.

### Exercise 2 — VPC Local Route vs. Default

A route table has `10.42.0.0/16 -> local` and `0.0.0.0/0 -> NAT`. Which route does traffic from `10.42.10.25` to `10.42.20.40` take?

**Answer:** `10.42.0.0/16 -> local` because /16 is more specific than /0. In this model, it bypasses NAT and the Internet gateway.

### Exercise 3 — Simple Longest Prefix Match

Routes are `10.99.0.0/16 -> transit` and `10.99.30.0/24 -> firewall`. Which is chosen for destination `10.99.30.20`?

**Answer:** `10.99.30.0/24 -> firewall` when the route is eligible. /24 is longer than /16—not because "the firewall is faster than transit."

### Exercise 4 — /25 Prefix

Routes are `203.0.113.128/25 -> inspection` and `0.0.0.0/0 -> egress`. Which route does `203.0.113.180` select?

**Answer:** `203.0.113.128/25`, since its last-octet range is 128 to 255. Destination `203.0.113.40` does not match this /25 and falls back to default if no other specific route matches.

### Exercise 5 — Equal-Prefix Routes

Two routes with the same `10.99.0.0/16` appear from different origins/priorities. Can you choose solely by longest prefix?

**Answer:** No. You need priority rules, origin (system/UDR/BGP/static), route eligibility, and cloud provider semantics. Inspect effective routes from the exact source.

### Exercise 6 — No Explicit AWS Association

An AWS subnet shows no explicit route table association. Can you conclude the subnet has no route table?

**Answer:** No. It may be using the VPC's **main route table**; check main/explicit associations and actual routes rather than only searching by subnet name.

### Exercise 7 — Guest Default Route

On a Linux VM, `ip route get 203.0.113.80` returns `via 10.42.10.1 dev ens5 src 10.42.10.25`. Is this enough to determine which specific NAT gateway packets traverse?

**Answer:** Not yet. That is guest routing, which does not reflect the full cloud route table/fabric. You need the source subnet association, effective route, next-hop target, and NAT/flow evidence.

### Exercise 8 — Does a Private VM Have Its Public IP Inside the Guest?

The portal shows a VM has a public IP attached via cloud mapping/association; guest `ip addr` only displays `10.42.10.25`. Is the portal definitely wrong?

**Answer:** No. Public IPs can be mapped in the cloud fabric without being configured directly inside the guest OS. Inspect NIC associations/NAT and flows per provider.

### Exercise 9 — Outbound NAT and Inbound Access

A private VM's outbound HTTPS via NAT gateway passes. You try an unsolicited SSH connection from the Internet to the private IP and it fails. Does that prove the NAT gateway is broken?

**Answer:** No. Outbound SNAT and return state differ from inbound access design. Inbound access requires an LB, bastion, public endpoint/VPN, or an appropriate policy-compliant solution.

### Exercise 10 — NAT Port Translation

Client VM sends `10.42.10.25:52000 -> 203.0.113.80:443`. Public NAT egress uses `198.51.100.9:41000`. To which address does the Internet destination send SYN-ACK?

**Answer:** The Internet destination replies to `198.51.100.9:41000`; NAT state translates it back to `10.42.10.25:52000`. The remote server does not need to know the RFC1918 source.

### Exercise 11 — NAT Gateway vs. Internet Gateway

Why does an AWS-style private subnet route `0.0.0.0/0 -> NAT` while the NAT's public subnet routes to IGW?

**Answer:** Private VMs need outbound SNAT; the public NAT gateway receives private traffic and sends it via the IGW to reach the Internet. NAT and IGW perform different functions and cannot be swapped by name.

### Exercise 12 — Is Azure NAT Gateway a UDR Next Hop?

An Azure subnet has a NAT Gateway attached, and you look for an AWS-style UDR `0.0.0.0/0 -> nat-id` and do not find it. Can you conclude NAT is inactive?

**Answer:** No. Azure NAT Gateway is a subnet-associated outbound SNAT service, not equivalent to an AWS NAT Gateway route target. Check subnet association, NIC effective routes/UDRs, and NAT behavior/metrics.

### Exercise 13 — Google Cloud NAT Next Hop

In GCP, a private VM has a default route to the default internet gateway and a Cloud NAT config. Do you need to add an AWS-style route with next-hop Cloud NAT ID?

**Answer:** No. Cloud NAT is not an AWS-style route next hop; it applies to eligible sources/outbound paths based on NAT config, VPC routes, and external-address conditions.

### Exercise 14 — Is Cloud Router a Dataplane NAT Router?

In GCP, Cloud NAT is configured through Cloud Router. Must every NAT payload pass through a user-managed physical "Cloud Router" VM?

**Answer:** No. Cloud Router is a control-plane component for routing/BGP/NAT configuration under GCP's model; it is not a dataplane proxy VM that every byte traverses.

### Exercise 15 — Private Endpoint and Split DNS

The same `db.example.com` returns `10.42.20.50` inside a VNet and a public IP outside the network. Is DNS definitely broken?

**Answer:** No. Split-horizon DNS may be the intended design to direct private clients to the private endpoint. When a private VM unexpectedly receives a public IP, investigate resolver/zone linking and actual routes first.

### Exercise 16 — Is Peering Transitive by Default?

A is peered with B, and B is peered with C; can A reach C through B by default?

**Answer:** No. Transitive routing is not guaranteed over peering; you need a transit/hub/gateway/appliance with proper route propagation/forwarding and nonoverlapping CIDRs per provider constraints.

### Exercise 17 — Return Path Routing

A has a route to B; B's capture receives SYN from A and sends SYN-ACK, yet A times out. Which hop should you investigate?

**Answer:** Return path B→A, true source IP, transit/NVA state, NAT/ACL/routes, and capture gaps. Do not prioritize fixing DNS once the source has already sent an IP/TCP SYN to the destination.

### Exercise 18 — NACL Stateless Return Ports

A client uses source TCP/52000 to call server TCP/443. If a stateless NACL only opens inbound port 443 without allowing reply traffic in the right direction, what symptom can occur?

**Answer:** Replies from source 443 carrying **destination port 52000** can be denied by the return ACL; the TCP handshake times out even though SYN reached the server. Open only the appropriate return flow/ephemeral ranges per policy, not all/any blindly.

### Exercise 19 — "Local" Route vs. Security Deny

A local route for `10.42.0.0/16` exists, yet VM A calling VM B in that network is denied by SG/NSG. Is that a contradiction?

**Answer:** No. Routes determine forwarding paths, while security decides allow/deny. Inspect effective rules on source/destination, direction/identity, and host firewalls.

### Exercise 20 — TCP Refused vs. Timeout

SYN immediately receives RST/ACK from the destination. Can you conclude a next-hop router is silently dropping packets?

**Answer:** No. An active response came from the server or a rejecting middlebox; inspect the listener, port, and RST source. Timeouts without SYN-ACK or RST warrant deeper drop/return-path tracing.

### Exercise 21 — LB Accepts TCP but Returns HTTP 503

Client TCP/TLS to a public VIP passes, and HTTP returns 503 due to an empty target group. Should you fix the client's IGW first?

**Answer:** No. The frontend path already reaches an HTTP responder. Investigate the LB's selected backend, target health, LB→backend routes/policies, and the app service.

### Exercise 22 — Cloud Route Blackhole

A subnet route `0.0.0.0/0 -> NAT target` is in blackhole state. Guest `ip route` still shows a default route. Why?

**Answer:** The guest default route only sends packets to the virtual subnet gateway; the cloud next hop can still be invalid. Fix the route target/attachment in the cloud control plane rather than altering the guest default route unless guest routing has its own fault.

### Exercise 23 — Multiple NICs

The app binds source `10.42.50.25` on the management NIC, while a technician runs `ip route get` without `from` and sees source `10.42.10.25`. Are the two results equivalent?

**Answer:** No. Inspect app binding, source-specific routes/policies, cloud NIC attachments, and destination firewalls. Use `ip route get DEST from SOURCE` for a read-only comparison on Linux.

### Exercise 24 — IPv6 Default Route

A VM has `0.0.0.0/0` via IPv4 NAT, and the hostname returns an AAAA record. Does that prove IPv6 traffic also has an Internet path?

**Answer:** No. You need an IPv6 address, `::/0` or a specific route, a gateway, security rules, and IPv6 PMTUD. IPv4 NAT does not create an IPv6 route.

### Exercise 25 — Ping/Traceroute Fails While HTTPS Passes

A traceroute shows many `*` hops, yet HTTPS GET/443 returns 200 with a valid certificate. Is the route to the application definitely broken at the `*` hop?

**Answer:** No. Routers/virtual hops may ignore ICMP/TTL or rate-limit replies. TCP/TLS/HTTP passing proves that specific request completed along its path.

### Exercise 26 — Flow Log ACCEPT

VPC Flow Logs record ACCEPT for TCP/443 source→destination. Does that prove the backend returned HTTP 200?

**Answer:** Not yet. ACCEPT is only a policy verdict/telemetry at the logging location; it does not verify a complete TCP handshake or TLS/HTTP. Application, response, and return-flow evidence are needed.

### Exercise 27 — Failures Only Under NAT Load

A private VM succeeds with 1 TCP/443 connection, yet thousands of short-lived flows time out at peak hours. Is a missing route definitely the cause?

**Answer:** Not yet. You need NAT port allocation/connection counters, gateway errors, host ephemeral port exhaustion, app concurrency, and destination rate limiting for the same source/dest/time. An existing route can be healthy while state/resources saturate.

### Exercise 28 — AWS NAT Routes per AZ

A VM in app subnet AZ A reaches the Internet, while AZ B fails. Should you declare "the Internet in region B is down"?

**Answer:** No. Compare subnet associations, NAT gateways/zone placement, route targets, NACLs/SGs, VM NICs, effective source/dest, and test the same remote IP/protocol. Perhaps only subnet B points to a broken NAT.

### Exercise 29 — Same-Subnet Passes, Cross-Subnet Fails

VM A reaches VM B in the same subnet on TCP/443, but times out calling VM C in another subnet of the same VNet. What should you compare?

**Answer:** Source and C's return effective routes/UDRs, NSG/NACL/NVA firewalls, matching port/listeners, actual IP family, and server health. Do not conclude inter-subnet routing is broken merely because another VM is not Ready.

### Exercise 30 — Ready to Close the Incident?

After fixing the return route, TCP/443 passes, yet the HTTPS app still reports a certificate hostname mismatch. Should you close the network/app incident as fully fixed?

**Answer:** Not if the business requirement is HTTPS. Document that the transport path is restored while TLS hostname identity still fails; proceed to fix the certificate/SNI/edge properly. Sign-off requires the real URL, cert, HTTP/gRPC result, and security negative controls.

## 34. Subnet, Route, Gateway, and Virtual NIC Investigation Report Template

Use this template for a **specific flow**. Do not simply attach a portal screenshot of a route table and conclude "the network is healthy." One incident may span multiple flows across LB/proxy/NAT hops; each flow has its own source and destination.

~~~text
INCIDENT:
Ticket ID, owner, UTC timestamp, duration, business impact:
Application URL/method/path/protocol and verbatim error:
SLO/error rate/p95, affected user/region/zone count:
Recent changes: DNS, route association, NIC, gateway, firewall, deploy:

CLOUD CONTEXT:
Cloud provider (AWS/Azure/GCP/other), account/project/subscription:
Region/zone, virtual network ID and CIDR:
Source VM/workload ID, source subnet ID/CIDR and route association:
Destination workload/LB/private endpoint ID, subnet/network:
Any peering/transit/VPN/NVA/managed NAT/proxy/service mesh?
Cloud platform/version/route model notes:

SOURCE INTERFACE / GUEST OS:
Guest hostname/OS/VM identifier:
Primary NIC, secondary NIC, MAC/interface alias and attachment:
Private IPv4/IPv6; secondary IP/public IP mappings:
Application socket bind/source IP/source port:
ip route get / Windows effective source/interface:
Guest local routes and policy routing:
Container/Pod namespace different from host VM if applicable:
Guest firewall and listener/process if server:

DESTINATION IDENTITY:
Hostname called by application, actual DNS resolver:
A/AAAA/CNAME, private/public DNS split-horizon:
Selected remote IP (not just list of DNS answers):
Destination port/protocol; SNI/HTTP Host if HTTPS:
Public VIP, NAT, private endpoint or backend Pod/VM:
Source IP seen by actual destination (pre/post NAT):
Selected LB backend/upstream, request/trace ID:

FORWARD ROUTE:
Guest routing result: prefix, interface, next hop, source:
Effective cloud route for exact NIC/subnet/network:
All matching prefixes, selected most-specific/priority rules:
Route origin: local/system/static/UDR/BGP/propagated:
Next hop target ID/state: local, IGW, NAT, NVA, peering, hub, VPN:
Route association and attachment health:
Underlay/VPN/transit peers, zone/subnet placement:
Firewall/SG/NSG/NACL/endpoint policy applied to forward flow:
Known NAT translations, flow logs, acceptance/denial:
Do config and telemetry timestamps match the incident?

RETURN ROUTE:
Destination/subnet route back to source prefix or NAT public IP:
Firewall/session state, NAT mappings and ports:
NACL stateless return port and direction:
NVA inspection symmetry, peering/transit attachment routes:
Matched return packets/allow-deny verdict:
Any asymmetric routing or changed source IP due to SNAT?

TRANSPORT / APPLICATION:
Did TCP SYN leave source? Reach destination?
SYN-ACK/RST/ICMP error on return path?
Any retrans/timeouts, TTL/PMTU/IPv6 issues?
TLS SNI, cert trust/hostname, ALPN if applicable:
HTTP status/body, gRPC status, backend application log:
Flow log type/point, sample/aggregation/delay, capture completeness:
Have exact source subnet/zone and remote IP been verified?

CONTROLLED TESTS:
T1 source A -> dest X : IP/port/protocol/result:
T2 source B -> dest X : same app/identity, different subnet/zone:
T3 source A -> dest Y : different remote IP in DNS:
T4 source A -> private endpoint vs public endpoint:
T5 return path tests and negative controls:
Variables held constant, bounded probes, time windows:
RBAC/visibility limits and unverified items:

HYPOTHESIS / CHANGE:
First failing point with packet/log evidence:
Other uneliminated hypotheses:
Source subnet/route/NIC/gateway/firewall of proposed change:
Approval/owner/security reviewer/blast radius:
Canary/stop conditions/rollback, resource impact:
Do not open access outside allowed source/dest/port/network:
Do not change cloud-wide default routes/NAT if only one prefix fails:

POST-CHANGE:
Same source/NIC/subnet/dest IP/port/protocol and workload:
Guest route and effective cloud route valid after change:
Gateway/NAT/flow logs confirm valid path/return state:
TCP/TLS/HTTP or business RPC actually passes:
Negative controls and network segmentation remain intact:
Error rate/latency/CPU/gateway saturation show no regression:
Verifier, UTC end time, monitoring window:
Outstanding unknowns / lessons learned:
~~~

### 34.1. Example of a Weak Conclusion

"VM has a default route, SG allows all outbound; ping to the API works from my laptop. The cloud NAT gateway must be faulty. Propose deleting and recreating the entire NAT."

**What is missing:** true source NIC/IP, effective route of the exact subnet, selected API IP and family, route state/attachment, NAT association, firewall/return path, TCP/TLS/HTTP evidence, and justification for a high-blast-radius change.

### 34.2. Example of an Evidence-Based Conclusion

"During the 09:00–09:15 UTC window, VM `10.42.10.25` in subnet `10.42.10.0/24` (NIC `ens5`) sent TCP SYN to public API `203.0.113.80:443`; packet capture on the VM confirmed SYN left the NIC with no SYN-ACK received. DNS picked the right A record, and guest route lookup chose ens5/source `10.42.10.25`. The cloud route table **associated with this subnet** had `0.0.0.0/0` pointing to NAT target `nat-old` in blackhole/invalid state. A control VM in another subnet with a healthy NAT passed TCP/TLS/HTTP to the same remote IP. Evidence supports an egress next-hop failure on the app subnet rather than DNS or TLS issues. Propose updating the route target per architecture, canarying one VM, monitoring NAT metrics, and re-verifying HTTPS and negative controls; do not open inbound public access."

This paragraph is a **simulated example**. In a real incident, do not use the word "proven" if cloud APIs/PCAPs/flow logs did not verify it, and explicitly list observation gaps.

## 35. Verification Checklist

- [ ] Focused on **paths across subnets, route tables, gateways, and virtual interfaces** and module `NETWORK_TROUBLESHOOTING`.
- [ ] Identified exact cloud account/project/subscription/region/zone before checking.
- [ ] Recorded actual source VM/workload, virtual NIC, primary/secondary IP, source address/port.
- [ ] Distinguished guest OS routes from **effective cloud routes** in the virtual fabric.
- [ ] Read subnet ID/CIDR, network CIDR, and route association belonging to the **exact source**.
- [ ] Avoided confusing subnet with AZ/region across different cloud models.
- [ ] Recorded exact selected destination IP, DNS resolver, A/AAAA/CNAME, and private/public endpoint.
- [ ] Inspected route destination prefix/next hop and applied **longest-prefix match** to valid routes.
- [ ] Checked route priority/propagation/status on equal prefixes rather than relying solely on prefix length.
- [ ] Checked both IPv4 routes and IPv6 routes if the application is dual-stack.
- [ ] Distinguished local routes, default routes, gateways, NAT, NVAs, peering, and transit/hubs.
- [ ] Understood outbound NAT does not automatically permit unsolicited inbound access to private VMs.
- [ ] On AWS, checked **main or explicit subnet route table association** and target state.
- [ ] On Azure, read NIC effective routes/UDRs/system/BGP along with subnet NAT Gateway association.
- [ ] On GCP, avoided looking for AWS-style subnet route tables or Cloud NAT route next hops under the wrong model.
- [ ] Confirmed gateway/next-hop/attachment/NAT route is **usable**, not merely existing as an object.
- [ ] Checked private endpoint DNS/zone links/connection state when an FQDN resolves to a private IP.
- [ ] With peering/transit, checked overlapping CIDRs, attachments, propagation, and return routes.
- [ ] Inspected SG/NSG/NACL/cloud firewall/host firewall by **source-dest-protocol-port-direction**.
- [ ] Did not treat a valid route as proof that the firewall allows traffic.
- [ ] With stateless NACLs, checked ephemeral return ports and both directions.
- [ ] Distinguished pre-NAT and post-NAT tuples and the source IP seen by the remote peer.
- [ ] Verified the return route or NAT reply state instead of only the forward route.
- [ ] If a stateful NVA is present, verified route symmetry and IP forwarding/source-dest checks per role.
- [ ] Separated DNS failure, no route/blackhole, TCP refused, timeout, TLS error, and HTTP status.
- [ ] Did not use ping or traceroute `*` hops as final proof about TCP/443.
- [ ] Gathered SYN/SYN-ACK/RST evidence, cloud flow logs/verdicts, and capture vantage when pinpointing hops.
- [ ] Understood flow log ACCEPT or reachability config "reachable" does not equal HTTP 200.
- [ ] On HTTP 502/503, inspected the LB/proxy→backend leg and selected upstream.
- [ ] Varied one variable at a time: source subnet/zone, target IP, route next hop, or protocol.
- [ ] Did not test from a different account/proxy/NIC and claim it represents the same flow.
- [ ] Kept probes read-only/low-volume and targeted only authorized endpoints.
- [ ] Did not change default routes, NAT, upstream DNS, or firewall any/any without evidence/approval.
- [ ] Ensured every change has an owner, security review, canary, stop criteria, and rollback.
- [ ] Post-checked with the exact source/NIC/dest/IP family, TLS/HTTP/business outcome, latency, error rate, and NAT resources.
- [ ] Confirmed negative controls outside authorized sources/zones/ports remain blocked per policy.
- [ ] Documented **observations, conditional inferences, limitations, and unverified items**.

**Core principle:** **Reading a cloud path must start at the exact workload and source virtual NIC/IP, select the true destination IP, and then verify step by step: guest route → subnet/network effective route → next hop/gateway → NAT or peering/transit → destination NIC/endpoint → return path.** A route table entry with a matching prefix is insufficient for successful connectivity: next-hop health, SGs/NSGs/NACLs, stateful firewalls, NAT mappings, split-horizon DNS, TLS, and the application itself also apply. Only make narrow configuration changes after correlating **source/destination IP, port/protocol, timestamp, route, and packet/log evidence**, and always verify the forward path, return path, and business outcome rather than changing the network by guesswork.
