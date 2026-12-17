# Comparing Security Groups and Network ACLs by Cloud Provider Semantics

A cloud VM resolves DNS successfully and initiates a TCP/443 connection to the Internet, yet repeatedly times out. The security group already allows outbound 443, so the operations team concludes the target website is at fault. However, in an architecture with a **stateless network ACL** on the subnet, the return direction to the client's **ephemeral source port** must also be permitted. In another project, an administrator searches for a "subnet NACL" in Azure or Google Cloud just like in AWS, even though those platforms **do not implement the exact same pair of mechanisms**. You therefore cannot diagnose issues by copying rules or tool names from one provider to another.

This lesson belongs to the **Cloud Networking** chapter of the **NETWORK_TROUBLESHOOTING** module. The objective is to compare **security groups**, **network ACLs**, **network security groups**, and **VPC firewall policies** by enforcement scope, connection handling, and verification tools on each platform. Practice starts from symptoms, DNS, IP/routes, TCP/TLS/HTTP, live traffic, and logs/counters—**never altering firewalls by guesswork**.

**Scope note:** terminology, features, and tools differ across **AWS, Microsoft Azure, Google Cloud**, and across resource types/product versions. This lesson focuses on the common models for **EC2 in VPC**, **Azure VM/NIC in VNet**, and **Google Compute Engine VM in VPC**; do not apply all of these rules verbatim to serverless, managed databases, Kubernetes, firewall appliances, or private endpoints. IPs **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, **2001:db8::/32**, instance names, and logs are illustrative only, **not real workload addresses**. Cloud lookup commands may require read permissions and must replace project/region/resource names with authorized values.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **stateful rules** from **stateless ACLs**, understanding why TCP/UDP reply ports are especially critical in stateless ACLs.
2. Correctly map the scope of **AWS security groups on ENIs/instances**, **AWS network ACLs on subnets**, **Azure NSGs on subnets/NICs**, and **Google Cloud VPC firewall rules/policies**.
3. Recognize **priority, rule order, default/implicit rules, source/destination scope, and IPv4/IPv6** handling per provider.
4. Construct a path from the client through DNS, Internet gateway/NAT, VPC/VNet routes, virtual NICs, guest firewall, and application socket.
5. Distinguish **outbound HTTPS**, **inbound servers**, **load balancer → target**, **VPN/peering/private connectivity**, and the **return path**.
6. Collect **effective rules, reachability tests, flow logs, packet captures, and cloud audit/change logs** at the right layer.
7. Write an evidence-backed report before proposing a rule change with minimal source/destination/protocol/port scope and rollback.

## 2. General Model: Where Traffic Can Be Blocked

~~~mermaid
flowchart LR
    C["Client"] --> D["DNS: name → IP"]
    D --> R["Route, NAT, LB, VPN, or peering"]
    R --> P["Cloud policy at subnet/NIC/network"]
    P --> G["Guest firewall / host stack"]
    G --> A["Application socket: IP:port"]
    A --> B["Response path"]
    B --> P
    P --> C
~~~

This is a **logical diagram**, not a guaranteed packet-processing order across all clouds. Some layers may be absent in a given deployment; rules/NAT may also reside on a firewall appliance, load balancer, transit gateway, or service mesh. **A successful request requires both a forward path and a return path**, not merely an outbound rule.

### Separating Four Concepts

| Concept | Actual question | Cannot be inferred |
| --- | --- | --- |
| **Firewall policy** | Is the flow allowed by source/destination/protocol/port/identity? | That a route and listener exist |
| **Route table** | Does a packet have a next hop/path to the destination network? | That the firewall permits it |
| **NAT / load balancer** | Which address/port or endpoint is translated/selected? | That the backend has a listening socket |
| **Guest OS firewall + app** | Does the host accept the packet; which IP:port does the service bind? | That cloud policy passes simply because the app is Running |

A security rule saying **Allow TCP/443** does not create a default route, configure NAT, make the server listen on TCP/443, or fix TLS certificates.

## 3. Stateful vs. Stateless: The Difference That Dictates Verification

### Stateful Filtering

A **stateful** firewall typically tracks allowed connections/flows. When a client initiates:

~~~text
VM client 192.0.2.10:53120 → server 203.0.113.80:443  SYN
server 203.0.113.80:443 → VM 192.0.2.10:53120  SYN-ACK
~~~

Once the outbound flow is allowed and tracked, **return traffic belonging to that flow** is normally permitted by state without **adding a separate inbound allow rule for the ephemeral port**. This is a common characteristic of **AWS security groups**, **Azure NSGs**, and **Google Cloud VPC firewall rules** in typical scenarios.

### Stateless Filtering

With a **stateless** ACL, each packet/direction is evaluated independently:

~~~text
Outbound: VM:53120 → server:443   requires matching outbound rule
Inbound:  server:443 → VM:53120   requires matching inbound rule
~~~

**AWS VPC network ACLs are a stateless mechanism at the subnet level**, so if a client initiates an outbound TCP/443 connection, the subnet ACL must allow both outbound to **destination 443** and inbound replies to the VM's **destination ephemeral port** with the right CIDR/protocol. In the **Internet → public server TCP/443** direction, it needs inbound destination 443 and outbound replies to the **client ephemeral port**.

**Stateful does not mean "every reply packet is permitted regardless of configuration."** Flows must be recognized/tracked under policy, timeouts, NAT/connection tracking, and actual resources. Clouds have specific implementation behaviors and exceptions that must be checked against the failing flow.

## 4. AWS Security Groups: Per-ENI Rules, Normally Stateful

**Amazon VPC security groups (SGs)** attach to the **network interface (ENI)** of resources such as EC2. Rules specify **allow** entries for inbound/outbound by protocol, port range, source/destination CIDR, or supported references; **there are no explicit deny rules** in the way AWS NACLs have them.

| Characteristic | AWS SG |
| --- | --- |
| Scope | Resource **ENI**; an instance may have multiple ENIs/SGs |
| Directional handling | Inbound and outbound rules |
| State | **Stateful connection tracking** in standard cases |
| Rule type | **Allow** only; no explicit Deny inside an SG |
| Order | Rules are a set of allows; **no linear rule-number evaluation** like NACLs |
| If not allowed | Denied by policy behavior |
| Multiple SGs on one ENI | **Union of allow permissions** across attached SGs |
| Defaults on new SG | Inbound usually has no allows; outbound often defaults to broad allow, **though it may have been modified** |

**Never say "outbound is always open" just because it is a new SG.** Inspect current effective SG rules on the exact ENI. An instance may have multiple ENIs or multiple SGs; reading only one SG and concluding for the whole machine can miss rules attached to the receiving interface.

### Inbound Server Example

~~~text
EC2 ENI: 192.0.2.10
SG inbound: TCP 443 from 198.51.100.0/24
Client 198.51.100.25:53120 → 192.0.2.10:443
Reply 192.0.2.10:443 → 198.51.100.25:53120
~~~

Once inbound is allowed and the flow is tracked by SG connection tracking as expected, the **SG does not require a separate outbound ephemeral allow rule for the response**. However, the **AWS subnet NACL**, routes, and guest firewall must still align.

### SG References and Identity

AWS supports referencing SGs as source/destination across certain VPC/peering/transit topologies, **subject to limits by connection type, direction, region, and product**. Do not assume SG references work across every TGW, peering, or Internet path; verify validity and semantics for your exact topology. An SG reference **does not replace routing** and does not permit traffic to resources outside the referenced policy.

## 5. AWS Network ACLs: Subnet-Level, Stateless, Rule-Numbered

A **Network ACL (NACL)** associates with a **subnet**, applying to traffic **entering/leaving the subnet** per AWS dataplane scope. It has separate **inbound rules** and **outbound rules**, **allow/deny** actions, and **rule numbers**.

| Characteristic | AWS NACL |
| --- | --- |
| Scope | Each subnet associates with **one NACL** at a time; one NACL can associate with multiple subnets |
| State | **Stateless** |
| Rule types | **Allow or Deny** |
| Order | **Lowest rule number evaluated first; first matching rule decides** |
| Final default | **Asterisk (*)** rule denies if no prior rule matches |
| Return flow | Must evaluate both directions independently; **ephemeral destination port** matters |
| Default vs. custom | **Default NACL starts with Allow all**; **new custom NACLs start with Deny until allow rules are added** |

**NACLs are not like SGs**: they have explicit denies, ordered evaluation, independent two-way checks, and apply at the subnet boundary. A **Deny rule #90** blocks packets before an **Allow rule #100** even when the SG allows them.

### Illustrative Rule Set for a Web Server

~~~text
Web subnet:
NACL inbound #100 ALLOW TCP 443 from 198.51.100.0/24
NACL outbound #100 ALLOW TCP 49152-65535 to 198.51.100.0/24
Remaining traffic: denied unless another rule matches
~~~

This is merely a **scoped example**, not guaranteed to fit every client OS or NAT/LB. **Actual client ephemeral ports** can differ from 49152–65535 (Linux, NAT devices, LBs, older Windows, custom ranges, etc.). Measure **actual client source ports** and business needs; avoid ranges so narrow they cause random failures or unnecessarily wide openings.

## 6. NACL Inbound/Outbound Must Be Read by Each Packet's Destination Port

A common mistake is thinking if inbound allows TCP/443, outbound must also open TCP/443 for the server. For a TCP client → server flow:

~~~text
Public client: 198.51.100.25:53120
                  |
          SYN dst 192.0.2.10:443
                  v
       Web subnet NACL IN:
       dst TCP 443, src 198.51.100.25
                  |
             EC2 server
                  |
        SYN-ACK dst 198.51.100.25:53120
                  v
       Web subnet NACL OUT:
       dst TCP 53120, dst client IP
~~~

**NACL port rules must be interpreted by the packet's direction at the evaluation point.** For the server, **outbound return packets carry destination port 53120 (the client's ephemeral port)**. If the outbound NACL allows only TCP/443, replies from `server:443` **do not match** and can be denied.

For outbound HTTPS from a VM client, the ports flip:

~~~text
VM client:53120 → Internet server:443
  Subnet NACL outbound: TCP destination 443
Internet server:443 → VM client:53120
  Subnet NACL inbound: TCP destination 53120
~~~

A stateless ACL cannot recognize a response as a "valid reply" just from SYN/ACK, so **editing only one direction is insufficient** for a flow to complete.

## 7. Ephemeral Ports: Do Not Assume One Default Range for Every OS

**Ephemeral source ports** are typically chosen by the OS or NAT when a client opens a connection. Common ranges serve as reference only:

| Context | Commonly seen range | How to use in investigation |
| --- | --- | --- |
| Modern Windows common default | **49152–65535** | Verify actual config; can be customized |
| Many Linux distributions | E.g., **32768–60999** | Read `ip_local_port_range` on host; do not assume |
| Containers/Kubernetes | Depends on kernel/namespace/NAT/SNAT | Capture tuples pre-/post-SNAT |
| Load balancer, NAT gateway, proxy | Source port may be rewritten | Check flow logs/captures at comparison point |
| Other devices/OSes | May pick different ranges | Use live traffic and system documentation |

On an authorized Linux host:

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range
ss -tn
~~~

On Windows:

~~~powershell
netsh int ipv4 show dynamicport tcp
netsh int ipv6 show dynamicport tcp
~~~

**Do not alter ephemeral ranges to match an ACL.** Doing so can affect vast numbers of client connections; instead inspect actual source ports and craft ACLs matching approved sources/requirements.

## 8. When an AWS Path Crosses Multiple Subnets, Check NACLs at Every Boundary

~~~text
Internet client
  |
  v
Internet Gateway / Public Load Balancer (subnet A)
  |
  v
Backend EC2 (private subnet B)
  |
  v
Dependency DB (subnet C)
~~~

Do not inspect only **backend subnet B's NACL**. Traffic may traverse **load balancer subnets**, private subnet boundaries, and NAT/transit/firewall appliances; **each subnet attaches its own NACL**. Depending on sources/destinations and NAT/LB, observed addresses and ports at each boundary **may differ**.

A reliable approach is to draw **both directions**:

- Client → LB frontend/listener.
- LB → backend target IP:targetPort.
- Backend → LB or client return path per LB type, target mode, and preserve-client-IP semantics.
- If the backend calls a DB, that is a **separate flow** with different source/destination/port; do not infer it from the HTTPS frontend.

**LB health checks do not necessarily use the same port, path, source, or L7 policy as user requests.** A healthy target status does not prove every source/subnet/VPN path can reach it.

## 9. AWS: Security Groups/NACLs Differ from Routing, NAT, and Guest Firewalls

| Component | Common failure mode | Verification check |
| --- | --- | --- |
| **SG on ENI** | Missing inbound/outbound allow for right port/source | Describe ENI + SG rules, Reachability Analyzer |
| **NACL on subnet** | Higher-priority deny, missing ephemeral return | Describe subnet association + both rule directions |
| **Route table** | Missing route to IGW/NAT/TGW/peering | Effective routes and actual next hop/target |
| **IGW/NAT gateway** | Private subnet lacks egress or NAT return | NAT/LB route/state/metrics, path probes |
| **VPC endpoints/PrivateLink** | Private DNS and endpoint policy/SG differ from expected | Endpoint ENI, private DNS/SG, service policy |
| **Host firewall** | Cloud allows, Windows/Linux DROPs | Windows firewall/nftables, guest logs |
| **Application socket** | App binds localhost, wrong port, not started | `ss`/`Get-NetTCPConnection`, app logs |

A cloud resource having a **public IP** does not guarantee it receives inbound traffic: it still needs public routing/IGW, SGs/NACLs, guest firewalls, and an app listener, or an appropriate load balancer. Conversely, a **private IP** can be reachable over VPN/Direct Connect/peering/TGW when routes/policies align, without needing a public IP.

## 10. Three Providers Do Not Have Isomorphic "SGs and NACLs"

| Question | **AWS VPC** | **Azure VNet** | **Google Cloud VPC** |
| --- | --- | --- | --- |
| Workload-adjacent rule | **Security group** on ENI | **Network Security Group** on NIC/subnet | **VPC firewall rules** targeting VMs/NICs via targets |
| Separate stateless subnet NACL like AWS? | **Yes, NACL** | **Not the NSG model**; NSGs are normally stateful | **No default stateless subnet NACL equivalent** |
| Normally stateful rules? | SG **Yes**; NACL **No** | NSG **Yes** | VPC firewall rules **Yes** |
| Explicit deny | SG **No**; NACL **Yes** | NSG **Yes** | VPC firewall rules/policies **Yes** |
| Rule priority | SG ignores rule order; NACL lowest number wins | NSG **lowest priority number wins** | VPC firewall rule priority and policy hierarchy; not identical to Azure |
| Effective scope | ENI + subnet | Subnet, NIC, other policies | VPC instance targets, network/policy hierarchy |
| Investigation | SG + NACL + route + guest | Effective NSG rules + route + guest | Firewall policy/rules + target tags/SA + route + guest |

**Never translate "Azure NSG" as "AWS NACL,"** even though an NSG can attach to a subnet. Azure NSGs are normally **stateful**, whereas AWS NACLs are **stateless**. Nor should you hunt for a "Google NACL" and assume the cloud lacks firewalls; Google Cloud uses **VPC firewall rules/policies** with its own targets and evaluation order.

## 11. Azure Network Security Groups: Stateful at Subnet and NIC

An **Azure Network Security Group (NSG)** contains inbound/outbound security rules with **Allow** and **Deny** actions, attached to a **subnet and/or network interface (NIC)** depending on topology. NSGs are **stateful**: for a permitted and tracked connection, **return traffic is normally handled by flow state**, so you do not need an inbound ephemeral range solely because a VM makes outbound HTTPS calls.

| Characteristic | Azure NSG |
| --- | --- |
| Scope | VM subnet and/or NIC, per association |
| Actions | **Allow / Deny** |
| Priority | **Lower number means higher priority**; first matching rule wins within an NSG |
| State | **Stateful** for tracked flows |
| Source/destination | Address/prefix, service tag, application security group, port/protocol |
| Default rules | Built-in Azure default rules; custom rules can override |
| If both subnet NSG and NIC NSG exist | Initial flow must pass all enforced layers; **one Deny is enough to block** |

**Not every Azure subnet has an NSG**, and a workload may also face **Azure Firewall**, UDR routes, Load Balancers, private endpoint policies, guest firewalls, or virtual network appliances. Azure NSG rules do not replace those layers.

### Inbound and Outbound Order

On a typical **inbound path to a VM**, Azure evaluates NSGs at the **subnet** and **NIC** in the appropriate direction; **outbound** also involves NIC/subnet NSGs, and the key diagnostic principle is that **no enforced layer may deny the initial flow**. If a subnet NSG allows TCP/443 while the NIC NSG denies the source, the flow can still be blocked.

Do not merge rules from two NSGs into a single global priority list: **priorities are evaluated within each NSG**, and all effective NSG layers affect the final verdict. Query **effective security rules** on the exact NIC and flow.

## 12. Azure NSG Defaults: Built-In Does Not Mean "Open to the Internet"

In many Azure NSGs, the **default rules** include behaviors such as:

- Inbound allowing certain traffic from **VirtualNetwork** and **AzureLoadBalancer** service tags, then denying unmatched inbound by default.
- Outbound allowing **VirtualNetwork** and Internet traffic per default rules, then denying remaining traffic.

This is the baseline model; **higher-priority custom rules** can alter the outcome. The **VirtualNetwork service tag** has broader semantics than a single subnet based on configuration/peering/routes; do not assume it covers only IPs in the same subnet. Similarly, the **Internet service tag** is not an immutable synonym for "every IPv4/IPv6 endpoint"; check documentation and effective rules.

**Security warning:** Do not rely on default `AllowVNetInBound` to assume east–west communication is always intended or safe. A higher-priority custom Deny rule can isolate a source subnet; conversely, default allowances may be broader than security requirements and require additional policy controls.

### Azure Inbound Example

~~~text
Subnet NSG:
  priority 200 ALLOW TCP 443 from 198.51.100.0/24
NIC NSG:
  priority 150 DENY TCP 443 from 198.51.100.0/24
VM app:
  LISTEN 0.0.0.0:443
~~~

**Candidate outcome:** packets are denied by the **NIC NSG**, despite the subnet NSG allow and app listener. The fix is not adding a higher-priority allow on the subnet; verify **effective rules and the owner of the NIC-level deny**, then adjust the proper layer under approval.

## 13. Azure: Path Diagnostic Tools

Common evidence sources:

| Tool | What it is for | Limitations |
| --- | --- | --- |
| **Effective security rules** on NIC | Aggregates relevant NSG rules and associations | Does not prove routes or app listeners |
| **Network Watcher IP flow verify** | Checks if an inbound/outbound 5-tuple is blocked/allowed by NSG rules | Requires exact source/destination and context; not a packet capture |
| **Connection troubleshoot** | Probes reachability between endpoints | Results depend on probe path/time |
| **Next hop/effective routes** | Identifies UDRs, gateway/NVA, default route | Route may be valid while policy denies |
| **Virtual Network flow logs** | Network flow telemetry per feature/config | Depends on logging enabled, sampling/schema, and timing |
| **VM guest logs/capture** | Reveals SYN/RST/app/host firewall | Does not replace Azure fabric inspection |

A read-only Azure CLI command **requires the exact resource group and NIC name**:

~~~bash
az network nic list-effective-nsg --resource-group RG_DEMO --name nic-demo
az network nic show-effective-route-table --resource-group RG_DEMO --name nic-demo
~~~

These are **hypothetical parameters**; tools may require specific VM states, Azure RBAC permissions, regions, and matching Azure CLI versions. Never sign in to or read unauthorized subscriptions. In the portal, navigate to the exact **VM → NIC → Effective security rules** and Network Watcher for the matching region/target, recording analysis type and timestamp.

**Do not look only at "Allow TCP/443" in a single NSG portal blade**; a Deny in another NSG, Azure Firewall, NVA, or guest firewall can still block traffic. Conversely, IP flow verify reporting "Allowed" at the NSG does not prove TCP handshakes or applications succeed.

## 14. Azure Load Balancer, UDR, and Private Link Add More Layers

An inbound path may include:

~~~text
Public client
  → Azure Load Balancer frontend
  → backend VM private IP:target port
  → subnet NSG / NIC NSG
  → Windows/Linux guest firewall
  → application
~~~

An **Azure Application Gateway** or reverse proxy can terminate TLS/HTTP and originate a new backend connection; do not map client source IP:port 1:1 with the backend TCP tuple if proxying/NAT changes it. Azure Load Balancer is L4 and has different frontend/backend semantics from Application Gateway; confirm the actual load balancer type.

An outbound VM may traverse **NAT Gateway, Azure Firewall, NVA, UDR, or VPN/ExpressRoute**. **NSG outbound Allow TCP/443** does not guarantee an outbound SNAT public IP or valid default route. When traffic targets a **Private Endpoint** or PaaS service, DNS may return a private IP, and routes/network policies have specific features/limits; check the endpoint type and actual configuration.

## 15. Google Cloud VPC Firewall Rules: Stateful, Targeting VMs

**Google Cloud VPC firewall rules** are the common firewall mechanism for **Compute Engine VMs** and related endpoints per product semantics. Rules evaluate by **network, direction, priority, action, source/destination conditions, and target selection**, and can target **network tags or service accounts** depending on rule type. They **are not AWS subnet NACLs**.

| Characteristic | Google Cloud VPC firewall rules |
| --- | --- |
| Scope | Selected **VPC network and VM targets**, not an isolated subnet ACL |
| Action | **Allow / Deny** |
| Direction | Ingress / Egress |
| State | **Stateful** for applicable traffic/flows |
| Priority | Typically **lower number has higher priority** within the corresponding rule tier |
| On tie in VPC rules | **Deny** can take precedence over Allow for matching flows |
| Implied rules | **Implied deny ingress** and **implied allow egress** at lower priority than explicit rules per model |
| Targeting | Targets such as all instances, network tags, or service accounts depending on feature |

Defaults do not replace **organization/folder policies, network firewall policies, Cloud Router/VPC routes, hierarchical firewall rules, guest firewalls, or external security appliances**. **Implied allow egress does not guarantee Internet egress** without routes, NAT/public IP/proxy, or if a higher-priority policy denies it.

### Wrong Rule Target Example

~~~text
Rule: ALLOW ingress TCP/443 from 198.51.100.0/24
Target: instances with tag web-prod
Failing VM: tag web-staging
Guest app: LISTEN 0.0.0.0:443
~~~

**Candidate mechanism:** the rule does not apply to the VM because of a **target tag mismatch**, even though CIDR and port match. Inspect effective target tags/service accounts, VPC network, priorities, and higher-tier policies. Do not widen the rule to all instances when only one VM needs access.

## 16. Google Cloud: Hierarchical and Network Firewall Policies

Beyond VPC firewall rules, Google Cloud provides **hierarchical firewall policies** at the organization/folder level and **global/regional network firewall policies** depending on configuration. They apply from broad scopes down to networks and use evaluation behaviors including **allow, deny, goto_next, apply_security_profile_group**, or other actions depending on policy type/version.

**Do not sort all Google Cloud rules into a single flat priority list** to draw conclusions. Check:

1. Is any **hierarchical firewall policy** inherited from the organization/folder?
2. Which **network firewall policy** is attached to the network, and at what region/scope?
3. Which **VPC firewall rules** match the target and priority?
4. Do rule actions use **continue/goto_next** to pass evaluation to the next tier?
5. Does an **implied rule** take effect if no explicit rule matches?
6. Are **firewall policy logs** or VPC Flow Logs enabled to prove the real decision?

An **org-level Deny** can block a VM even when a local VPC firewall rule explicitly Allows the source/port. **Do not propose changing VPC rules** to bypass org-level policies; escalate to the proper owner/security team through the exception process if business-justified.

## 17. Google Cloud: Checking Targets, Routes, and Network Intelligence

Read-only Google Cloud CLI examples:

~~~bash
gcloud compute instances describe vm-demo --zone=asia-southeast1-a --project=PROJECT_DEMO
gcloud compute firewall-rules list --project=PROJECT_DEMO
gcloud compute routes list --project=PROJECT_DEMO
~~~

These are **hypothetical names**; never use them to infer real projects. Instance output can contain IPs, tags, service accounts, and sensitive metadata; extract only fields needed for the incident. To inspect higher-tier policies, use **Google Cloud Console Firewall Policies, Firewall Insights, Connectivity Tests / Network Intelligence Center**, or commands matching your organization's policy types/versions.

**Connectivity Tests** help model/analyze segments against cloud configuration, yet do not replace live packet captures, guest firewalls, or application state; results depend on supported topologies. **Firewall Rules Logging** must be enabled on the relevant rule/feature to record decisions; empty logs do not prove packets never arrived.

### GCP VPC Flow Logs vs. Firewall Rules Logging

- **VPC Flow Logs** provide network flow visibility per configuration, potentially with sampling/aggregation; they do not capture every packet or denied rule by default.
- **Firewall Rules Logging/Firewall policy logs** can record matched rules and actions when logging is enabled; you must still note scope, logging granularity, and retention.
- **Cloud Audit Logs** show who changed rules/policies, not which packets were dropped.

To claim "rule X blocked flow Y," you need **logs/actions/counters matching source/destination/protocol/port/time** or equivalent provider-supported analysis—never infer it merely from a deny rule's existence.

## 18. Oracle Cloud Infrastructure: Another Example to Avoid Conflating Terms

**OCI** has **Network Security Groups (NSGs)** attached to VNICs/resources and **Security Lists** attached to subnets. Both can contain **stateful** or **stateless rules** per configuration; this clearly demonstrates that the term **"security list" does not automatically mean a stateless AWS NACL**.

In OCI, check rule types, the stateless flag, source/destination, VNIC/NSG membership, subnet security lists, and service routes/security policies. Do not copy Azure NSG or AWS NACL assumptions straight onto OCI without verifying **stateful/stateless** per rule. The main hands-on sections below focus on AWS/Azure/GCP, yet the universal rule is **read the real implementation, never guess from product names**.

## 19. Map the 5-Tuple Before Hunting for Rules

A TCP flow requires at minimum:

\[
(\mathrm{protocol},\ \mathrm{source\ IP},\ \mathrm{source\ port},\ \mathrm{destination\ IP},\ \mathrm{destination\ port})
\]

To interpret an SG/NACL/NSG/firewall verdict, add:

- **Direction** at the boundary under inspection: ingress or egress?
- **Source/Destination pre- and post-NAT/LB** (e.g., SNAT at NAT GW, DNAT at frontend).
- **IP family**: IPv4/IPv6; separate CIDRs per family.
- **NIC/ENI/subnet/VPC/VNet/network** containing source or destination.
- **Identity/target**: SG membership, Azure ASGs/service tags, GCP network tags/service accounts.
- **Time**: when did the flow start and when were rules/policies updated?
- **TCP state**: SYN, SYN-ACK, established, reset, retransmission; UDP/ICMP differ.

**Never decide "inbound port 443 is needed" when the flow is a VM client making an outbound HTTPS call.** For outbound, destination port 443 is on the remote side; inbound return packets target the **client ephemeral port** in a stateless ACL. That is the single most critical diagnostic point when moving between stateful SGs and stateless NACLs.

## 20. Distinguishing TCP Timeout, Refused, Reset, and HTTP Status

| Symptom | Hypotheses to separate | Next evidence |
| --- | --- | --- |
| **DNS NXDOMAIN/timeout** | Destination IP unresolved | Resolver, private zones, A/AAAA, DNS policies |
| **TCP SYN retry/timeout** | Routing, SG/NACL/NSG/firewall drop, peer down, return path | Two-sided packet captures, flow logs, effective routes |
| **Connection refused/RST** | No listener, host reject, middlebox active reset | RST origin, socket state, host/cloud logs |
| **SYN-ACK leaves server, client misses it** | Return route, stateless ACL egress, NAT/conntrack/firewall | Server/host edge capture, return rules |
| **TCP established, TLS failure** | SNI/certificate/trust/TLS mode | TLS handshake, cert SAN/chain, proxy logs |
| **HTTPS returns 403** | HTTP app/WAF/auth/L7 policy | Response origin, WAF/application logs |
| **HTTP 502/503/504** | Proxy/backend availability, upstream connection/timeout | LB/proxy logs, target health, backend requests |

**SGs/NACLs/NSGs are normally L3/L4** and cannot substitute for checking **TLS SNI, HTTP Host, or gRPC status**. A CDN/WAF/Cloud Firewall operating at L7 can return 403 before packets ever reach the host; do not blame the EC2 SG for an HTTP 403 from WAF.

## 21. A Passing Test from the Server Does Not Prove the Remote Path

~~~text
S1: VM → 127.0.0.1:443                    loopback
S2: VM → VM private IP:443                 local host/network stack
S3: VM A same VPC/VNet → VM B private:443  east-west
S4: VM other subnet/zone → VM B:443        cross-subnet/node
S5: Internet client → public LB/IP:443     north-south
~~~

These tests **differ in source, route, security policy, and NAT**. Passing only S1/S2 cannot prove public ingress SG/NACL/NSG works. S3 passing while S4 fails suggests a subnet boundary/route/firewall issue, though source identity/port must still be verified. S5 failing while S3 passes may stem from the public LB, external routing, WAF, SG source CIDR, or **public IP assignment**; do not assume the app is dead.

**Verify with the same endpoint and the exact failing source**: record hostname, actual egress source IP behind VPN/NAT, DNS-returned destination IP/port, protocol, timestamp, and error. An office laptop may traverse a corporate VPN/proxy, so the **source IP seen in the cloud** may not match the laptop's local IP.

## 22. Steps to Read an Inbound HTTPS Flow

Example client **198.51.100.25:53120** calling public frontend TCP/443:

~~~text
Client/ISP/VPN
    |
    v
Public IP or Load Balancer frontend :443
    |
    +-- route / cloud firewall / subnet boundary
    |
    v
Backend ENI/NIC target 192.0.2.10:8443
    |
    v
Guest firewall → app socket
    |
    v
Response via matching path/state
~~~

**Do not merge frontend :443 with backend :8443.** In ALB/Application Gateway, the **frontend TCP/TLS session may terminate at the LB**, and the LB opens a **new TCP/TLS session** to the backend. In that case:

- The LB's security rules govern **client→LB:443**.
- The backend's security rules govern **LB→backend:8443**, where the source may be the LB private address or a supported SG/source abstraction.
- The backend app receives `Host`/`X-Forwarded-For`/trace IDs depending on proxy config, rather than assuming the TCP peer is the public client.
- Stateless NACLs on LB/backend subnets must be checked for **return ephemeral ports** on each leg.
- Health checks may use **`/health` or another port**, and cannot substitute for real business requests.

**Never open backend ingress `0.0.0.0/0:8443`** just to fix an LB-to-backend failure; prefer allowing from the exact LB identity/source prefix or security group reference when supported and aligned with design.

## 23. Steps to Read Outbound HTTPS from a Private Subnet

~~~text
Private VM 192.0.2.10:53120
   → SG/NSG/VPC firewall outbound decision
   → subnet NACL outbound if AWS
   → default route/UDR/NAT gateway/egress proxy
   → Internet service 203.0.113.80:443
   ← reply to public SNAT IP:translatedPort
   ← NAT state back to VM:53120
   ← subnet inbound NACL or stateful policy
~~~

Check each item:

1. Does DNS resolution return the **right private/public IP** under split-horizon DNS?
2. Does the VM have a **route** to the destination via NAT/firewall/VPN or Internet gateway per design?
3. Does SG/NSG/GCP firewall **outbound** allow the initial flow and match the target?
4. If an AWS stateless subnet NACL applies, are **outbound dst port 443** and **inbound response dst ephemeral port 53120** allowed?
5. Does the NAT gateway/proxy have capacity and state; what are the source address/port after SNAT?
6. Does the return path route back to the right NAT/public frontend and state?
7. Once TCP connects, do TLS and HTTP succeed?

**Never assume "a NAT gateway exists in the VPC so the subnet must use NAT."** Route tables, associations, and route priorities determine the next hop. On Azure/GCP, egress may use public IPs, Cloud NAT/NAT Gateway, firewalls/NVAs, proxies, or custom routes; each has distinct policies and return semantics.

## 24. Stateful Does Not Eliminate Asymmetric Routing and Flow-State Risks

Tracked flows generally require forward and return packets to pass through matching state/NAT context. When forward and return paths traverse **two different firewalls or NAT devices**, the return device may lack state and drop/reset packets:

~~~text
Forward: VM A → Firewall F1 → VM B
Return:  VM B → Firewall F2 → VM A
                (F2 may lack flow state)
~~~

Provider-managed stateful models for SG/NSG/GCP rules have cloud-specific handling details, yet **self-managed firewalls/NVAs, transit/inspection appliances, or NAT appliances along the path** can lose state. Never use "SGs are stateful so replies must pass" to dismiss intermediate devices.

Variables to record: route tables at both ends, symmetric/asymmetric LB behavior, SNAT, failover, zone/node paths, TCP SYN/SYN-ACK captures, and state/counters. Seeing SYN leave the client without a SYN-ACK **is insufficient to conclude the SG dropped it**.

## 25. Separate Policies for IPv4 and IPv6

IPv6 has distinct addresses, routes, and security rules from IPv4; do not assume **`0.0.0.0/0`** automatically permits **`::/0`**, or that an IPv4 TCP/443 rule also permits IPv6. A host with a public IPv6 address may bypass IPv4 NAT while still being subject to cloud firewalls, subnet policies, and guest firewalls.

| Symptom | Check |
| --- | --- |
| IPv4 TLS succeeds, IPv6 TCP times out | DNS AAAA, IPv6 route, IPv6 SG/NSG/GCP firewall, IPv6 ACL, guest IPv6 |
| IPv6 TCP succeeds, TLS cert mismatch | URL hostname/SNI/SAN/CA, not routing |
| IPv6 Path MTU fails on large payloads | ICMPv6 Packet Too Big, PMTU/tunnels, ICMPv6 policy |
| Only clients preferring AAAA fail | Client address selection/Happy Eyeballs, IPv6 listener and ACL |
| IPv6 ping blocked while TCP works | ICMP policy differs from TCP; do not infer host offline from ping |

With IPv6, **Neighbor Discovery and ICMPv6 are essential for network operation**; blocking all ICMPv6 to "tighten the firewall" can break neighbor discovery or PMTU depending on topology. Inspect scope per message type. Never disable IPv6 or strip AAAA records when dual-stack is required.

## 26. Private Endpoint DNS, Peering, and Service Discovery

One FQDN can resolve differently across networks:

~~~text
Internet client: api.example.test → public LB IP
VM in VPC A:     api.example.test → private endpoint IP
VM in VPC B:     api.example.test → public LB IP because private zone is unlinked
~~~

When two clients report different results, **do not compare only security rules**. Check:

- Is the **private DNS zone** linked to the right VPC/VNet, or is conditional forwarding/split horizon configured?
- Which **VPC endpoint/PrivateLink/Private Service Connect** type does the service use?
- Do the endpoint ENI/NIC/forwarder have separate security rules, routes, or connection policies?
- Does traffic traverse peering/TGW/VPN/ExpressRoute/Cloud Interconnect as designed, or hair-pin out to the public Internet?
- Are there **overlapping CIDRs** or missing return routes across connected networks?

**A security group allow does not create a peering route.** Nor do Azure NSG Allow or GCP firewall Allow create route entries automatically. Likewise, a "Connected" peering/tunnel does not guarantee every private subnet IP has bidirectional routes, DNS, and matching firewalls.

## 27. Network ACLs Do Not Necessarily Control Every Flow Within the Same Subnet

In **AWS VPC**, NACLs attach at the subnet boundary under product semantics; **do not treat a NACL as a filter replacing SGs between every pair of instances in the same subnet**. Intra-subnet flows may not cross the subnet NACL boundary the way an operator expects.

Therefore, if **EC2 A and EC2 B in the same subnet** cannot connect via TCP:

1. Check **SGs on both ENIs** (initial flow and state).
2. Check **guest firewalls and listeners**.
3. Check instance IPs/routes, ENIs, application policies, or load balancers.
4. Confirm whether packets actually cross a subnet boundary/NACL before blaming the NACL.

Conversely, **cross-subnet** traffic on AWS can traverse each subnet's NACL in both directions. Map **A's subnet/NACL and B's subnet/NACL**, not only the server's NACL.

In Azure, NSGs attached to NICs/subnets may govern inter-VM traffic under their own scoping; **do not copy AWS NACL exceptions** onto Azure NSGs.

## 28. Network Logs Are Not Full Packet Captures

Cloud flow logs typically record **flow descriptions/aggregates** rather than every individual SYN, ACK, or FIN:

| Log | Useful for | Limitations to note |
| --- | --- | --- |
| **AWS VPC Flow Logs** | ACCEPT/REJECT and tuple/ENI/time per enabled format | Does not distinguish SG vs. NACL for REJECT; has gaps/sampling and service limits |
| **AWS CloudTrail** | Who modified SG/NACL/routes and when | Does not prove which packet was blocked |
| **Azure Virtual Network flow logs** | Network flows/decisions per enabled feature | Schema, retention, and aggregation depend on config |
| **Azure NSG/effective rules diagnostics** | Effective NIC rules and probing a tuple | Not live application traffic or capture |
| **Google VPC Flow Logs** | Network flows after aggregation/sampling | Not a per-packet firewall deny log |
| **Google Firewall Rules Logging** | Decision/rule match when logging enabled | Missing log line does not prove traffic never occurred |
| **Guest tcpdump/Wireshark** | TCP flags, sequences, RST, handshake, TLS metadata | Can miss packets dropped before NIC; offload/filter/time skew |

**Flow Logs recording REJECT are insufficient to declare which AWS NACL blocked traffic** because an SG could also block it; correlate SG/NACL associations and reachability checks. Conversely, **having no ACCEPT/REJECT log** does not prove no traffic occurred; logging may be disabled, on the wrong ENI/project/subnet, or delayed.

Providers rename or evolve telemetry features over time; record the **exact product name, version/schema, and query timestamp** rather than mechanically following outdated guides.

## 29. Tracing the Allow/Deny Decision on AWS

**Read-only** AWS CLI commands:

~~~bash
aws ec2 describe-network-interfaces --filters Name=private-ip-address,Values=192.0.2.10
aws ec2 describe-security-groups --group-ids sg-EXAMPLE
aws ec2 describe-network-acls --filters Name=association.subnet-id,Values=subnet-EXAMPLE
aws ec2 describe-route-tables --filters Name=association.subnet-id,Values=subnet-EXAMPLE
aws ec2 describe-flow-logs
~~~

**EXAMPLE IDs are placeholders** requiring the right region/account/profile, IAM permissions, and the flow's subnet/ENI; do not run verbatim expecting real data. For route tables, a subnet may use the **main route table** rather than an explicit association; an empty association-filtered query **does not prove the subnet has no routes**. In real investigations, determine main-route associations and effective routing.

AWS **Reachability Analyzer** can analyze paths across supported resources (SGs/NACLs/routes), yet **does not prove an app is listening, what IP DNS returned, or that TLS handshakes succeed**. Reachability conclusions should be verified with probes/live telemetry while the issue is active.

### AWS Rule Correlation Example

~~~text
TCP flow: 198.51.100.25:53120 -> 192.0.2.10:443
ENI: eni-demo, attached SGs: sg-web, sg-shared
Subnet: subnet-web, attached NACL: acl-web
SG effective inbound: ALLOW TCP 443 from 198.51.100.0/24
NACL inbound: #80 DENY TCP 443 from 198.51.100.0/24
NACL inbound: #100 ALLOW TCP 443 from 198.51.100.0/24
NACL outbound: #100 ALLOW TCP 49152-65535 to client CIDR
~~~

**Direct candidate mechanism:** NACL inbound **Deny #80** matches before **Allow #100**, so policy blocks packets in this flow. Verify **source CIDR, subnet association, protocol/port/time**, and comparison controls; do not "fix" it by adding an SG allow or NACL Allow #200 because #80 still wins.

## 30. Tracing the Decision on Azure

**Do not simply open one NSG in the Azure Portal and look at an Allow rule.** Follow this sequence:

1. Identify the **exact VM network interface**, IP, subnet, effective routes, and NSGs attached at both NIC and subnet.
2. Check **effective security rules** to see both NSG sets plus default rules.
3. Run **Network Watcher IP flow verify** with the exact flow: direction, TCP/UDP, local IP:port, remote IP:port.
4. If NSG permits, inspect **UDRs, Azure Firewall/NVA, and Load Balancer/private endpoint paths**.
5. Cross-check **guest Windows/Linux firewall** and app listeners via logs/captures.
6. Correlate recent NSG/UDR/LB changes via **Azure Activity Log** on the resource scope.

Example:

~~~text
VM private IP: 192.0.2.10, NIC nic-demo
TCP inbound from 198.51.100.25:53120 to 192.0.2.10:443
Subnet NSG priority 200: Allow
NIC NSG priority 150: Deny
IP flow verify result: Denied, rule identified for NIC
~~~

**Only when effective policy and tuple checks align** is there a basis to edit the NIC NSG. Request owner/approval and modify only the relevant rule; never add a high-priority Any/Any Allow for all sources.

## 31. Tracing the Decision on Google Cloud

Corresponding workflow:

1. Identify the **project/VPC network/VM/network interfaces**, zone, and IPs.
2. Check VM **network tags, service accounts**, and applicable target selectors.
3. List applicable **VPC firewall rules** and **hierarchical/network firewall policies**.
4. Determine **direction, priority, allow/deny, source/destination, targets**, and policy-tier behavior (continue/goto_next).
5. Use **Connectivity Tests/Firewall Insights** if supported by the org; note configuration-analysis output and limits.
6. Inspect **firewall logging, flow logs, and guest logs** by source/destination/time.
7. If policy permits, check **VPC routes, Cloud NAT, external/internal LBs, guest firewalls, and sockets**.

An Allow TCP/443 rule targeting **network tag `web-prod`** does not apply to a VM carrying only **`api-staging`**. A higher-tier policy Deny can also nullify a VPC Allow. Avoid turning an investigation into "add allow tag `all-instances`," which exposes the network unnecessarily.

## 32. Scenario A — High-Priority AWS NACL Deny Blocks Inbound HTTPS

**Context:** An EC2 web instance has SG inbound Allow TCP/443 from the office. Office clients time out; the guest firewall and app listener are confirmed healthy from a client in another subnet.

~~~text
AWS web subnet NACL inbound:
#70   DENY  TCP 443 src 198.51.100.0/24
#100  ALLOW TCP 443 src 0.0.0.0/0
*     DENY  ALL

Client public IP behind VPN: 198.51.100.25
Flow: 198.51.100.25:53120 -> 192.0.2.10:443
~~~

**Candidate mechanism:** Rule **#70** matches before #100, so Allow #100 **cannot win**. SG allows and an active app listener do not override the NACL. Check the NACL association to the **right subnet**, actual source IP/CIDR, IPv4/IPv6, and flow logs during the failure window.

**Right action:** Verify whether Deny #70 is intentional (security incident, quarantine, compliance?) and notify the owner. If an exception is needed, follow policy—never delete the Deny or open inbound to all-world just to test.

## 33. Scenario B — AWS Client Outbound 443 Works, Ephemeral Return Blocked by NACL

**Context:** A private EC2 VM has SG outbound TCP/443 Allow and a default route to a NAT gateway. The VM sends TCP SYN to a partner API, yet receives no SYN-ACK.

~~~text
VM client 192.0.2.10:53120 → 203.0.113.80:443
NACL client subnet outbound: ALLOW dst TCP 443
NACL client subnet inbound:  ALLOW dst TCP 443, rest DENY
VM tcpdump: SYN retransmissions, no SYN-ACK seen
~~~

**Candidate mechanism:** Return packets entering the subnet carry **destination port 53120**, not 443. Because **AWS NACLs are stateless**, inbound Allow dst 443 does not allow replies to 53120. Still verify that NAT/routing/remote peer actually returned SYN-ACK and the NACL is applied; **do not blame the ACL solely because the VM saw no reply**.

**Discriminating evidence:** ENI/NAT-path flow logs/counters, post-SNAT client tuple, return path, and inbound NACL rules. Once missing ephemeral return is proven, scope the rule to the **valid ephemeral source port range** of the client/NAT minimally rather than Any/Any.

## 34. Scenario C — AWS Public ALB Healthy, Target SG Blocks Backend

**Context:** A public ALB HTTPS/443 listener accepts requests and returns HTTP 503; the backend EC2 app listens on TCP/8080. ALB target health reports **unhealthy** or proxy upstream connect errors.

~~~text
Internet client -> ALB:443             frontend TCP/TLS path
ALB node        -> EC2 target:8080     separate backend TCP path
EC2 SG inbound: only Allow 443 from public client CIDR
EC2 app: LISTEN 0.0.0.0:8080
~~~

**Hypothesis:** Target SG does not allow **LB→target TCP/8080**, even though client→ALB:443 works. NACLs on ALB/backend subnets, health-check paths, and target registration can also contribute.

**Checks:** Target group protocol/port, target health reason, ALB SG, target ENI SG, subnet NACLs, routes between ALB and target, guest firewall, and HTTP health endpoint. Never open target EC2 TCP/8080 to the entire Internet; prefer scoping rules to the ALB SG/source per architecture.

## 35. Scenario D — AWS Same-Subnet TCP Fails: Do Not Immediately Blame the NACL

**Context:** EC2 A and B share the same subnet and internal DNS works; ping may pass, yet TCP/5432 to B times out. Both share a subnet NACL set to Allow all; B's app listens on `0.0.0.0:5432`.

**Key reminder:** NACLs operate at the **subnet boundary** and should not be assumed to filter traffic between every pair of ENIs in the same subnet. Inspect **B's SG inbound TCP/5432**, A's SG outbound, actual ENIs, guest firewalls, and host routes/captures.

If B's SG allows only source **SG `db-clients`** while EC2 A lacks that SG, that is a well-founded candidate. Do not "solve" it by editing the NACL or opening `0.0.0.0/0` when SG identity referencing is the intended policy.

## 36. Scenario E — AWS Private Subnet Lacks NAT Route While SG/NACL Are Correct

**Context:** A private EC2 VM has no public IP, SG outbound 443 Allow, and bidirectional NACLs allowing ephemerals. Yet `curl` to a public HTTPS endpoint still times out.

~~~text
Subnet route table:
  192.0.2.0/24 -> local
  NO 0.0.0.0/0 via NAT gateway, egress appliance, or valid path
~~~

**Direct candidate mechanism:** Missing route to the public destination. Adding more SG Allow rules will not create a network path. Check **effective subnet route association/main route**, NAT gateway placement/routing to IGW, NACL return path, and cloud reachability analysis.

**Safety:** Adding a default route is a major egress-scope change; before modifying it, verify whether the subnet is intentionally **isolated** or permitted to reach the Internet. If only specific AWS services are needed, a **VPC endpoint** may be the architectural alternative to NAT—do not decide unilaterally.

## 37. Scenario F — AWS SG Reference Fails to Match Because Traffic Traverses a Proxy

**Context:** The backend SG allows inbound TCP/8080 from the application instances' SG. Actual requests traverse a reverse proxy/NAT/LB and arrive at the backend from a different source/ENI identity. The operator sees the application instance has the right SG and concludes the backend SG must allow it.

**Candidate mechanism:** The SG source reference or source CIDR **does not match the packet source evaluated at the backend** in the real topology; SG referencing across peering/TGW also carries product restrictions.

**Comparison checks:** Map each connection leg and the backend's actual source IP/ENI/SG association; check LB type, NAT/preserve-client-IP, peering/TGW support, and actual SG rules. Never open TCP/8080 to the whole VPC when only a proxy/LB identity is needed.

## 38. Scenario G — Azure Subnet NSG Allows, NIC NSG Denies

**Context:** An Azure VM listens on TCP/443; the subnet NSG has Allow at priority 200 from the management subnet. However, the **NIC NSG** has Deny TCP/443 from the same source range at priority 150.

~~~text
Subnet NSG: priority 200 ALLOW  TCP 443 from 198.51.100.0/24
NIC NSG:    priority 150 DENY   TCP 443 from 198.51.100.0/24
Network Watcher IP flow verify: Denied by NIC-level rule
~~~

**Mechanism:** The flow is blocked at the NIC NSG layer. **A subnet Allow does not override a NIC Deny.** Do not merge priorities across two NSGs into a single global list; check effective security rules on the exact NIC and flow tuple.

**Action:** Find the owner of the NIC Deny and the security rationale; if business requires it, adjust scope/priority on that exact policy under change approval. Never disable NSGs or add a priority-100 Allow Any/Any to mask the error.

## 39. Scenario H — Azure NSG Permits, Yet UDR Steers Packets to a Faulty NVA

**Context:** Source Azure VM has NSG outbound TCP/443 Allow, and the public destination resolves properly. Network Watcher IP flow verify reports Allowed; VM TCP connect still times out.

**Effective routes** reveal default route **`0.0.0.0/0 → virtual appliance`**; the appliance recently changed configuration or has an asymmetric return path.

**Candidate mechanism:** The route through the **NVA/Firewall** fails to forward or lacks state/return routing. An NSG Allowed result only verifies the NSG layer under the probe, not that the NVA handles it.

**Evidence:** Source VM packet/flow logs, effective routes, NVA ingress/egress/drop logs, Azure Firewall diagnostics if used, NAT, and destination replies. Never remove the UDR to "try direct Internet" when the UDR enforces mandatory inspection/compliance.

## 40. Scenario I — Azure Default `AllowVNetInBound` Overridden by Custom Deny

**Context:** VM A and B in the same VNet communicated previously. After hardening, VM A calling B on TCP/8443 times out. An administrator asserts default **`AllowVNetInBound`** will permit it.

~~~text
B's Subnet/NIC NSG:
priority 300 DENY TCP 8443 from A's address range
default 65000 AllowVNetInBound (if reached)
~~~

**Mechanism:** Custom rule priority 300 evaluates before the higher-numbered default priority; default Allow never **overrides Deny**. Verify effective NSG rules on NIC B, source ASG/service tag matches, IP flow verify, and guest listener.

**Recommendation:** Adjust source/port cleanly for authorized segments rather than opening all of `VirtualNetwork`. When Azure ASGs are used, inspect VM/NIC membership rather than just group names.

## 41. Scenario J — Azure Private Endpoint DNS Resolves to the Public Path

**Context:** An app in a VNet is expected to call a PaaS service via **Private Endpoint**, yet DNS from the VM returns a public IP. The app subnet NSG permits private ranges, and public HTTPS times out at the corporate firewall.

**Candidate mechanism:** Misconfigured **private DNS zone linkage/forwarding** sends the app down an **unintended path**, which does not prove the private NSG path is broken.

**Comparison checks:** `Resolve-DnsName` from the source VM, private endpoint NIC/IP, private DNS zone association, effective routes to private/public IPs, and Azure Firewall/NVA egress. Private endpoint paths have specific network policies and endpoint behaviors depending on config/features; do not assume they behave identically to regular VM NICs.

**Do not fix** by opening all public IP:443 if the architecture mandates private access; fix DNS/links/endpoints with the owner and verify using the real FQDN.

## 42. Scenario K — GCP Rule Matches Source, Target Tag Does Not Apply

**Context:** A Google Cloud VPC firewall rule Allows ingress TCP/443 from `198.51.100.0/24` targeting VMs with tag **`web-prod`**. The failing VM carries only tag **`web-blue`**. The guest app listens on port 443; another VM tagged `web-prod` works.

**Direct candidate mechanism:** **Target selector mismatch.** This is not a stateless ephemeral return issue, as GCP VPC firewall rules are stateful in typical cases.

**Verification:** VM network tags, service account selection if the rule uses service accounts, VPC network, direction, priority, firewall policy tier, and guest firewall; Connectivity Tests/Firewall Rules Logging. Update target/rule scope only per design—never enable `all-instances` ingress.

## 43. Scenario L — GCP Organization Deny Precedes VPC Allow

**Context:** A project has a VPC rule Allowing TCP/22 from the bastion range. However, an inherited firewall policy at the folder or organization level has a Deny action for that source at its evaluation tier. VM SSH times out even though the VPC Allow exists.

**Candidate mechanism:** The higher-level policy blocks traffic before the VPC rule ever gets a chance to allow it. **Lowering the priority number on the VPC rule cannot fix it** when a higher policy tier has authority over the flow.

**Evidence:** Effective firewall policies/hierarchy, target scope, actions (`allow`/`deny`/`goto_next`), decision logs, and real source IP behind VPN/NAT. Never delete org-level denies; contact the security/policy owner if a business exception is justified.

## 44. Scenario M — GCP Egress Firewall Allows, Yet Cloud NAT or External IP Is Missing

**Context:** A VM has no public external IPv4 in a private VPC, and the outbound VPC firewall allows TCP/443. The route to the Internet exists, yet no Cloud NAT or egress service is configured for the private source.

**Hypothesis:** There is no address translation mechanism for public IPv4 reachability (or egress is supposed to use a proxy/private path), rather than a firewall deny.

**Verification:** Actual VM external IP, effective routes, Cloud NAT gateway/router config and NAT logs/metrics, firewall rules/policies, and packet output. **Do not attach a public IP directly** just to test if the workload is private-only; propose an egress gateway/NAT with the owner.

## 45. Scenario N — Empty GCP Flow Logs Do Not Prove the Firewall Saw No Traffic

**Context:** VM A fails to reach VM B on TCP/5432. Subnet B's VPC Flow Logs have no entries over a short window. The operator concludes traffic never reached the VPC.

**Assessment:** VPC Flow Logs may need enabling, or may suffer sampling/aggregation, wrong subnet/interface, or window mismatch. **Absence of logs is not conclusive proof of packet absence.**

**Next steps:** Confirm log config/sampling/retention and timestamps, check Firewall Rules Logging if enabled, Connectivity Tests, guest captures on A/B, effective firewall policies, and routes. Denied flows may log differently from accepted flows; never expect VPC Flow Logs alone to identify the exact rule.

## 46. Scenario O — IPv4 443 Works, IPv6 443 Times Out

**Context:** `api.example.test` has both A and AAAA records. An IPv6-preferring client repeatedly times out, while `curl -4` succeeds. The cloud workload has an IPv6 address, yet SG/NSG/GCP firewall rules allow only IPv4 ranges, or IPv6 routes/guest listeners are missing.

**Candidate mechanism:** IPv6 firewall/routing/listeners differ from IPv4. Check **`::/0` and specific IPv6 source CIDRs**, IPv6 subnet/VNet/VPC design, routes/next hops, ICMPv6 PMTU, and guest firewalls. Never assume an IPv4 SG Allow TCP/443 also permits IPv6.

**Comparison checks:** DNS A/AAAA, `-4`/`-6` connections, IPv4 and IPv6 packet captures/flow logs, and TLS SNI/certificates once TCP succeeds. Never disable IPv6 or delete AAAA just to avoid investigating.

## 47. Scenario P — TCP Connect Succeeds, WAF/TLS Returns an Error

**Context:** A client reaches the public HTTPS LB, completes TCP and the TLS handshake, and receives HTTP 403 from the WAF with a request ID. Inbound SG TCP/443 allows the exact source.

**Direct mechanism:** An L7 HTTP/WAF policy processed and rejected the request—**this is not evidence of SG/NACL dropping TCP**. Check WAF rules/actions, HTTP Host/path/headers, app auth, and proxy logs.

In another variation, the client hits a certificate hostname mismatch after TCP handshake: check **SNI/SAN/CA/trust chain and TLS termination**. Never widen inbound ACLs to fix an L7 error once TCP/TLS are proven to pass.

## 48. Scenario Q — Hybrid VPN, Asymmetry, and the Return Path

**Context:** An on-prem client connects over VPN to a private VM; initial TCP SYN arrives at the VM, and the VM emits SYN-ACK, yet the on-prem client never sees it. Cloud firewall policies permit inbound TCP/8443 and the guest app is listening.

**Hypotheses to examine:** Missing return route to the on-prem CIDR, route propagation/TGW/Virtual WAN/Cloud Router gaps, asymmetric inspection firewalls, NAT state, overlapping CIDRs, AWS stateless NACL egress, or a security appliance blocking replies.

**Evidence:** Packet captures on the on-prem gateway and cloud VM, VPN/tunnel metrics, effective cloud route tables, AWS outbound ephemeral NACL if applicable, NVA logs, and pre-/post-NAT source/destination. **An inbound SG Allow does not guarantee a return path**; nor does a VPN tunnel being UP guarantee all CIDRs forward properly.

## 49. Scenario R — AWS NACL Boundary Blocks Load Balancer Ephemeral Ports

**Context:** An ALB accepts client TCP/443 reliably, yet connections to targets on TCP/8080 are flaky. Target app logs occasionally see requests while clients time out. A backend subnet NACL allows inbound target port, while outbound allows only TCP/8080.

**Analysis:** For **separate backend TCP connections** between LB and target, replies normally target an **LB-side ephemeral destination port**. Stateless AWS NACLs must permit return destination ports for that flow, not just target port 8080. However, ALBs may reuse connections and span multiple subnets/nodes and source ranges; measure the **actual LB source tuple and NACLs across relevant subnets**.

**Verification:** Target health logs, ALB metrics/access logs, backend packet/flow logs, target inbound/outbound NACLs and SGs, rule numbers, and IP family. Update rules for approved LB port/source scopes—never open all TCP/UDP 0–65535 by guessing ports.

## 50. Misconceptions to Eliminate Before Changing Policy

| Misconception | Accurate fact to verify |
| --- | --- |
| "Security groups and network ACLs are two names for the same rule." | AWS SG is stateful on ENI; AWS NACL is stateless on subnet |
| "AWS NACLs track connections like SGs." | NACLs evaluate both directions independently, including return ephemeral ports |
| "SG outbound Allow TCP/443 means NACL inbound only needs TCP/443." | Return traffic targets the **client ephemeral destination port** |
| "Server TCP/443 replies also use destination port 443." | Server response dst is the **client source ephemeral port** |
| "NACL allow #200 beats deny #80." | Lowest rule number matches first; deny #80 wins |
| "AWS SGs have explicit deny like NACLs." | SGs use an allow-rule model; unmatched traffic is implicitly denied |
| "One SG lacking Allow means the entire ENI is blocked." | An ENI may attach multiple SGs whose allows combine |
| "Default AWS NACLs always deny." | Default NACLs initially allow all; custom NACLs deny until allow rules are added |
| "Two EC2s in the same subnet always pass through the NACL." | Do not assume subnet-boundary NACLs filter every intra-subnet flow |
| "Having an SG Allow creates a route automatically." | Routing, NAT/IGW/TGW/VPN are separate layers |
| "Azure NSGs attach to subnets so they are stateless like AWS NACLs." | Azure NSGs are stateful for standard flows |
| "Subnet NSG Allow overrides NIC NSG Deny." | Both layers can enforce; a Deny still blocks |
| "Priorities across multiple Azure NSGs merge into one list." | Priorities evaluate within each NSG; check effective rules |
| "Default `AllowVNetInBound` beats any custom Deny." | Higher-priority custom rules override defaults |
| "Azure NSG Allowed means the Internet reaches the app." | UDR/NVA/LB/NAT, guest firewalls, and sockets can still fail |
| "Google Cloud must have a subnet NACL like AWS." | GCP uses VPC firewall rules and network/hierarchical policies |
| "VPC firewall Allow applies to every VM in the subnet." | GCP target tags/service accounts/network scope matter |
| "Checking GCP priority is enough without org-level policies." | You must inspect all policy tiers and continue/deny actions |
| "GCP implied egress allow guarantees public egress." | External IP/NAT/proxy and valid routes are still required |
| "OCI security lists are always stateless." | OCI rules carry an explicit stateful/stateless flag per rule |
| "TCP refused must be SG/NACL DROP." | RST usually stems from no listener, active reject, or a middlebox |
| "TCP timeout must mean wrong DNS." | DNS may be right while SYN/SYN-ACK paths are blocked |
| "Cloud firewall Allow TCP/443 fixes TLS certificates." | TLS SNI/SAN/CA are a separate layer |
| "HTTP 403 proves NACL blocked it." | WAF/proxy/application normally emit HTTP responses |
| "Empty flow logs mean no packets existed." | Logging may be off, sampled/lagged, or scoped elsewhere |
| "AWS Flow Logs REJECT identifies which NACL failed." | SG can also cause REJECT; check policy associations and tuples |
| "One VM packet capture proves which cloud hop dropped it." | Must correlate captures, flow logs, routes, and vantage points |
| "My laptop's local IP is the source IP the cloud sees." | VPN, NAT, LB, or egress proxies can alter source IP |
| "An IPv4 `0.0.0.0/0` rule covers IPv6." | IPv6 uses `::/0` and separate rules/families |
| "Switching the firewall to Any/Any is a safe test." | Exposes data and systems to unauthorized sources |
| "Two VMs in the same VPC/VNet share the same effective policy." | SGs/NSGs/targets/subnet routes/labels can differ |
| "Having a Public IP means the Internet can connect." | IGW/LB/public routes/firewalls/guest listeners are still needed |
| "VPN tunnel UP guarantees return routes are right." | Routing/propagation/asymmetry and policies can still fail |
| "One HTTP 200 probe proves all requests succeed." | Host/path/auth/TLS/backends and error rates may differ |

## 51. Multi-Cloud Boundary-by-Boundary Diagnostic Workflow

~~~mermaid
flowchart TD
    A["User reports timeout/refused/TLS/HTTP error"] --> B["Record source, FQDN/IP, TCP/UDP port, timestamp"]
    B --> C["DNS A/AAAA, private/public endpoint and true IP"]
    C --> D["Map route, NAT/LB/VPN, subnet/NIC and packet direction"]
    D --> E{"Provider and security layers?"}
    E -->|AWS| F["ENI stateful SG + bidirectional stateless subnet NACL"]
    E -->|Azure| G["Effective NSG at subnet/NIC and UDR/NVA"]
    E -->|Google| H["VPC firewall targets + policy hierarchy + routes"]
    F --> I["Inspect effective rules + match 5-tuple"]
    G --> I
    H --> I
    I --> J{"Evidence of cloud policy DENY?"}
    J -->|Yes| K["Verify rule/counter/log and owner"]
    J -->|No or unclear| L["Probe/capture at source, cloud edge, guest"]
    L --> M{"TCP handshake completes?"}
    M -->|No| N["Route, NAT, return, guest firewall, app listener"]
    M -->|Yes| O["TLS SNI/cert, HTTP Host/WAF/LB/backend"]
    K --> P["Hypothesis, falsifying checks, scoped mitigation"]
    N --> P
    O --> P
    P --> Q["Approval + rollback + verify from failing source"]
~~~

### 18-Step Checklist

1. **Pin down symptom and time:** DNS failure, TCP timeout/refused, TLS alert, HTTP/gRPC status, frequency.
2. **Identify true source:** client subnet, VPN/egress NAT IP, proxy, source port, IPv4/IPv6.
3. **Identify true destination:** FQDN, A/AAAA, private/public endpoint, listener/targetPort, Service/LB DNS.
4. **Draw forward and return paths:** subnet/zone, Internet gateway, NAT, peering/TGW/VPN, UDR/Cloud Router/NVA.
5. **Identify cloud/provider/resources:** AWS ENI/subnet, Azure NIC/subnet, GCP target instance/VPC/policy tiers.
6. **Identify initial flow tuple:** TCP/UDP, source IP:port, destination IP:port, ingress/egress at boundary.
7. **Identify NAT/LB translations:** original and translated IPs/ports at each hop.
8. **AWS SG:** all attached SGs on the exact ENI, inbound/outbound allows, and state.
9. **AWS NACL:** associations across all traversed subnets, rule numbers, allow/deny in both directions, and ephemeral replies.
10. **Azure NSG:** subnet + NIC associations, effective security rules, and IP flow verify.
11. **Google Firewall:** target tags/service accounts, rule priority/action, hierarchical/network/VPC policies.
12. **Inspect effective routes:** right next hop for destination and return prefixes; never assume policy allow creates a route.
13. **Check the host:** guest firewall, routes, app listen/bind IP, process/service health.
14. **Probe from the true source:** DNS result, TCP SYN/SYN-ACK/RST, TLS cert/Host, HTTP response, timeout.
15. **Collect logs/counters:** cloud flow/firewall logs, reachability analysis, NVA/NAT/LB metrics, guest captures aligned by time.
16. **Separate L7:** WAF/CDN/Ingress, TLS SNI/SAN, HTTP Host, gRPC status, backend dependency logs.
17. **Correlate changes:** rule revisions, route/NAT/LB changes, identity tags/ASGs/SGs, deployments.
18. **Conclude and verify:** direct mechanism, root cause if proven, change approval, rollback, and re-test the failing cohort.

**If exact source IP/port or NAT mapping cannot be determined**, report the evidence gap honestly rather than writing an overly broad rule to compensate. In multi-tier cloud firewall policies, **the rule owner may be a different team from VM ops**; clarify change authority before remediation.

## 52. Per-Layer Observation Matrix Before Proposing Changes

| State | SG/NACL/NSG/VPC policy | Route/NAT | TCP at VM | Next diagnostic direction |
| --- | --- | --- | --- | --- |
| DNS NXDOMAIN | Insufficient basis | Insufficient basis | No flow yet | DNS/private zone/resolver |
| Clear matching Deny rule | Strong candidate | May be fine | No SYN seen | Verify policy/log/time/source |
| Rule Allow, missing route | Policy not primary blocker | **Missing path** | No SYN reaches target | Effective routes/NAT |
| Policy/route OK, SYN missing on guest | Mid-path drop not excluded | Monitor | No SYN seen | LB/NVA/host boundary logs |
| SYN reaches guest, no SYN-ACK | Inbound leg succeeded | May be sufficient | **Host/app/guest firewall** | Socket, guest logs, server capture |
| Guest sends SYN-ACK, client misses | Check return policy | **Return route/NAT suspect** | Server replied | Two-sided captures, NACL ephemerals |
| TCP established, TLS alert | L3/L4 mostly traversed | L3/L4 traversed | TLS handshake fails | SNI/cert/trust/proxy |
| HTTP 403 after TLS | Cloud L3/L4 doesn't explain it | Network passed HTTP | L7 response | WAF/auth/HTTP routes |
| HTTP 502/503 | Could be upstream network | LB/proxy/upstream | Gateway responded | Health check/backend trace |

### Distinguishing a "Rule Match on Paper" from an "Enforced Rule"

A rule may match as you read it yet **not be part of the effective policy** because:

- It is attached to the **wrong ENI/NIC/subnet** or a different account/project/VPC.
- The VM **does not belong to the target tag/ASG/service account/SG**.
- A **higher-priority rule** or **organization policy** blocks earlier.
- NAT rewrites the source IP so it no longer matches the original CIDR.
- Actual packets use **UDP** or **IPv6**, whereas the rule specifies TCP/IPv4.
- The target is a **Load Balancer frontend** rather than a backend private IP.
- A **different route path** avoids the boundary where that rule is enforced.

That is why **effective rules and packet/flow evidence** are essential, not merely a screenshot of an Allow rule.

## 53. Multi-Cloud Security Policy Incident Report Template

~~~text
Incident ID, UTC time window, investigator, and owner:
Provider, account/subscription/project, region/zone, RBAC scope:
Actual symptom and user/service impact:
FQDN, DNS A/AAAA, private/public endpoint, and TTL:
True source at client, behind proxy/NAT, protocol/source port:
Destination IP:port and LB/frontend/backend mapping:
Forward route/next-hop and return route per subnet/network:
IPv4/IPv6, subnet/NIC/ENI/instance identities:
AWS attached SG list and effective inbound/outbound allows:
AWS NACL association, numbered IN/OUT rules, and ephemerals:
Azure subnet NSG, NIC NSG, effective rules, IP flow verify:
Azure UDR/effective route, Firewall/NVA/LB/Private Endpoint:
Google VPC rules, tags/service account, and policy hierarchy:
Google network firewall policy actions/priorities:
OCI NSG/security list stateful/stateless if relevant:
Cloud NAT, IGW, VPN, peering, transit, gateway state:
Client DNS/connect/TLS/HTTP/gRPC tests and source/time:
Guest socket listener, host firewall, and app dependency logs:
Packet capture points, interface, pre-/post-NAT 5-tuples:
SYN/SYN-ACK/RST, loss/retrans, capture drop counts:
Flow logs ACCEPT/REJECT/action and sampling limitations:
Reachability/Connectivity Test results and limitations:
Cloud audit/change history and rule owner:
Current hypotheses and falsifying evidence:
Verified direct mechanism / root cause if proven:
Proposed change, least privilege, review/approval:
Rollback, blast radius, post-change verification:
Verify failing client cohort, IPv4/IPv6, SLO, and logs:
~~~

### Example of an Insufficiently Grounded Conclusion

> "Client 198.51.100.25 sent TCP SYN to VM:443 and timed out. We saw SG inbound allows TCP/443, though we lack the NACL subnet association, post-NAT IP/ACL logs, or guest packet captures. **Insufficient evidence to blame NACL, routing, or the app.** Must verify effective bidirectional subnet ACLs and SYN arrival at the ENI before changing security policies."

### Example Conclusion with Proven AWS NACL Mechanism

> "During the outage window, client VM initiated outbound TCP SYN from port 53120 to API:443. Subnet NACL outbound Allows destination 443, while inbound only Allows destination 443 and Denies all ephemeral destination ports. The VM observed no SYN-ACK; correlated network telemetry/routing shows replies to the subnet carry destination port 53120. The identified policy mechanism is **stateless inbound NACL missing an allow for the flow's return ephemeral port**. Changes must scope source/protocol/port to the actual range with approval; do not alter SG if SG already permits."

### Example Conclusion with Azure NSG Mechanism

> "VM NIC nic-demo has both a subnet NSG and a NIC NSG attached. Subnet NSG Allows TCP/443 from the management source, yet the NIC NSG has an active Deny for the same source/port; Network Watcher IP flow verify and effective rules confirm Denied at the NIC during testing. The direct mechanism is NIC-level NSG policy, not a missing listener. Perform policy review before adjusting rule scope."

## 54. Behavior Over Time: Policy Changes and Flow Tracking

With **stateful firewalls**, already established connections may continue running under existing state or react differently when policy updates. Behavior depends on **provider, rule, connection tracking, flow timeouts, and path**:

~~~text
10:00  Client TCP/443 Established while rule allowed
10:01  Operator changes policy to deny new flows
10:02  Old connection may keep working via tracked state
10:03  A new TCP SYN from the same client is blocked by policy
~~~

**Do not conclude a rule failed to take effect simply because an old TCP session stayed alive after a policy edit.** Test an authorized **new connection**, recording tuple/time and behavior; never kill live production sessions just to check.

### Platform Notes

- **AWS SG:** connection tracking is the dominant behavior, though certain **untracked flows** can occur under broad/specific rule conditions. Never treat statefulness as absolute across every flow or rule update.
- **AWS NACL:** stateless, evaluating packets in each direction against current rules; NAT/NVAs along the path may still maintain separate state.
- **Azure NSG:** stateful flow records can cause rule updates to affect existing vs. new connections differently.
- **Google Cloud VPC firewall:** connection tracking, policy order, and state timeouts can alter existing-flow behavior.

Verify version-specific exceptions against **official documentation for the deployed version**. Prefer a small, approved test flow rather than sweeping port scans.

## 55. Safe Remediation, Least Privilege, and Acceptance Criteria

| Verified mechanism | Potentially appropriate change | Risk of reckless fix |
| --- | --- | --- |
| AWS NACL missing return ephemerals | Allow exact source/destination/protocol/port range; mind rule numbers | Over-exposing the subnet |
| AWS NACL high-priority Deny | Request exception via security owner | Removing compliance/quarantine blocks |
| AWS SG wrong ENI/missing reference | Fix association/allow by identity | Expanding lateral access |
| AWS private subnet missing NAT route | Add proper egress architecture if permitted | Exposing private subnet to Internet |
| Azure NIC NSG Deny | Adjust exact rule/priority/scope | Allow Any/Any breaks segmentation |
| Azure UDR/NVA broken return route | Fix route/inspection state per runbook | Bypassing security or routing loops |
| Azure private DNS wrong | Fix DNS zone/link/forwarding | Redirecting endpoints for many workloads |
| GCP wrong target tag/service account | Align target per design | Rule hits too many VMs |
| GCP hierarchical policy Deny | Request exception via org/folder owner | Breaking central guardrails |
| GCP private egress missing NAT | Configure approved Cloud NAT/egress proxy | Public exposure or altered SNAT source |
| Wrong LB/target/backend port | Fix mapping/health check with owner | Widespread 503s |
| TLS/WAF/HTTP error | Fix the exact L7/TLS layer | Pointless firewall edits |

**Avoid as a first test:** opening inbound **`0.0.0.0/0` or `::/0`** for all ports, high-priority Allow Any/Any, deleting NACL/NSG/org Denies, disabling WAF, bypassing inspection routes, assigning public IPs to private VMs, flushing conntrack, or modifying ephemeral ranges. These actions introduce security risk and downtime.

### Change Rules

1. **Document evidence** for the exact flow, source, port, rule, and owner.
2. **Restrict scope** using source CIDR/SG/ASG/tag/service account, destination, protocol, port, and IP family.
3. **Evaluate all layers:** SG + NACL, subnet + NIC NSG, GCP hierarchy + network/VPC rules, routes/NAT/NVA.
4. **Describe blast radius:** single VM, subnet, VPC/VNet, multiple accounts/projects, and live connections.
5. **Store in IaC/config/rollback** via the org's source of truth rather than ad-hoc console edits outside change control.
6. **Obtain approval** from Network/Security owners before applying.
7. **Verify from the affected source**, not merely by seeing the rule appear in the console.

### Acceptance Criteria

- **DNS** returns endpoints matching the intended public/private and IPv4/IPv6 architecture.
- **Source/destination tuples** and NAT translations are accurately verified.
- **Matching rules allow** within required scope while unauthorized sources remain denied.
- **Forward and return routes** traverse the right NAT/LB/VPN/inspection paths.
- **TCP handshake** succeeds from the failing client, not just localhost.
- **TLS SNI/cert and HTTP/gRPC** satisfy the application contract.
- **Error rates/latency/flow telemetry** recover without granting unapproved access.
- Failovers/rollouts do not reintroduce missing ephemeral returns or backend policy mismatches.

## 56. Self-Practice Exercises and Hints

### Exercise 1 — Stateful Behavior and Return Traffic

An AWS EC2 client is allowed outbound TCP/443 by its SG. Why is a separate SG inbound Allow TCP 49152–65535 usually unnecessary for replies?

**Hint:** SG **stateful connection tracking** normally recognizes responses belonging to an allowed connection. A **stateless AWS subnet NACL** still requires an inbound rule allowing the ephemeral return if packets cross that boundary.

### Exercise 2 — First Matching AWS NACL Rule

Inbound NACL has **#50 Deny TCP/443 from 198.51.100.0/24** and **#100 Allow TCP/443 from 0.0.0.0/0**. Which rule applies to client `198.51.100.25`?

**Hint:** **#50 Deny** matches first; Allow #100 does not override it. Verify NACL association, actual source IP, and IP family.

### Exercise 3 — Inbound HTTPS to AWS EC2

Client `198.51.100.25:53120` connects to EC2:443. For the server subnet's stateless NACL, which outbound destination port is needed for the reply?

**Hint:** **53120**, the client's ephemeral source port, not server port 443. Allow the proper response protocol/CIDR/ephemeral range.

### Exercise 4 — Outbound HTTPS from an AWS VM

VM `192.0.2.10:53120` calls `server:443`. NACL outbound allows dest 443, and NACL inbound allows only dest 443. Why might the return SYN-ACK be blocked?

**Hint:** Replies target **client destination port 53120**. Check inbound ephemeral NACL rules and return-path evidence rather than blaming ACL purely from timeout.

### Exercise 5 — AWS ENI with Multiple SGs

An ENI attaches two SGs. SG A lacks inbound TCP/8443, while SG B Allows TCP/8443 from the right source. Can you conclude the ENI is blocked by SG A?

**Hint:** No. Attached SGs **aggregate their allow rules**; inspect all SGs, source conditions, and the exact flow's ENI.

### Exercise 6 — AWS Default vs. Custom NACL

A new custom AWS NACL has no allow rules yet. Should you assume Internet traffic flows like the default NACL?

**Hint:** No. **Custom NACLs** default to deny when lacking allows, unlike **default NACLs** which initially allow all. Inspect associations and live rules.

### Exercise 7 — Two AWS EC2s in the Same Subnet

EC2 A cannot reach TCP/5432 on EC2 B in the same subnet; NACL is Allow all. What should you inspect first?

**Hint:** **SGs on ENI A/B, guest firewalls, listeners, routes, and source/destination IPs**. NACLs are not the default filter for every intra-subnet flow.

### Exercise 8 — Missing NAT Route

An AWS private VM has valid SGs/NACLs, yet its route table lacks an Internet path. Will adding SG outbound Allow Any/Any fix it?

**Hint:** No. You need the proper **route/NAT/egress architecture** per design; opening an SG does not create a next hop.

### Exercise 9 — Azure Stateful NSG

An Azure VM has outbound TCP/443 permitted by NSG Allow. Must you create an inbound NSG Allow for ephemerals just to receive replies like an AWS NACL?

**Hint:** Normally **no**; Azure NSGs are stateful. If it fails, inspect effective NSGs, UDR/NVA, NAT, guest firewall, and packet evidence.

### Exercise 10 — Azure Subnet and NIC

Subnet NSG Allows inbound 443; NIC NSG Denies inbound 443 from the same source. Does the flow succeed?

**Hint:** **No** under the example's rules; NIC Deny enforces. Use effective security rules and Network Watcher IP flow verify.

### Exercise 11 — Azure Priority

An NSG has Allow TCP/8443 priority 200 and Deny TCP/8443 priority 150, both matching the same source. Which rule wins?

**Hint:** **Deny 150**, because lower numbers have higher priority within that NSG.

### Exercise 12 — Azure Default `AllowVNetInBound`

A custom Deny inbound 8080 priority 300 matches source subnet A; default `AllowVNetInBound` exists. Can default Allow bypass the Deny?

**Hint:** No. Custom Deny has higher priority than the default rule; check NSG associations and effective scope.

### Exercise 13 — Azure UDR/NVA

Network Watcher IP flow verify reports Allowed TCP/443, yet the effective route sends default traffic to an unresponsive NVA. Is the NSG definitely at fault?

**Hint:** No. NSG allows within the probed scope, whereas **UDR/NVA/firewall appliance/return path** may drop traffic. Inspect routes and NVA logs before touching the NSG.

### Exercise 14 — Azure Private Endpoint

An Azure VM needs to call PaaS over a Private Endpoint, yet the FQDN resolves to a public IP. First check?

**Hint:** Private DNS zone linkage/forwarding and actual endpoint IP, followed by routes/proxies. Adding NSG public TCP/443 rules is unlikely to align with the intended architecture.

### Exercise 15 — Google Cloud Target Tag

A GCP VPC firewall rule Allows ingress TCP/443 targeting tag `web-prod`; the VM carries tag `web-stage`. Does the rule apply?

**Hint:** Not under that target selector. Inspect instance tags/service accounts, VPC network, and higher-tier policies before editing rules.

### Exercise 16 — GCP Hierarchy

A GCP folder-level firewall policy Deny matches SSH from the source, while a project VPC firewall rule Allows it. Can you lower the priority number of the VPC Allow to override the folder policy?

**Hint:** No. Policies have **separate evaluation tiers**; an active Deny in the hierarchy can take precedence. Verify policy order/actions with the security owner.

### Exercise 17 — GCP Implied Egress

A private GCP VM has implied egress allow, yet lacks an external IPv4 and Cloud NAT/proxy/egress path. Can it definitely reach public HTTP?

**Hint:** No. **Firewall allowance differs from reachability.** Valid routes and an authorized egress/NAT mechanism are still required.

### Exercise 18 — OCI Security List

An OCI subnet Security List contains a rule marked stateless. Can you assume all OCI Security List/NSG rules are stateless like AWS NACLs?

**Hint:** No. OCI supports **stateful and stateless per-rule configuration**. Read the exact flag and flow scope.

### Exercise 19 — Empty Flow Logs

You see no GCP VPC Flow Logs or AWS VPC Flow Logs for a failing SYN. Can you write "packets never left the client"?

**Hint:** Not yet. Logging may be disabled, sampled/aggregated, wrong scope/ENI/time window, or dropped before the capture point. Correlate with other captures/logs.

### Exercise 20 — AWS Flow Logs REJECT

An AWS ENI logs REJECT for TCP/443. Can you assert NACL #80 blocked it without inspecting SG and NACL associations?

**Hint:** No. REJECT can relate to **SG or NACL**; check effective rules, rule numbers, subnet/ENI associations, IP family, and source tuple.

### Exercise 21 — Separate IPv6

An AWS SG allows TCP/443 from `0.0.0.0/0`; IPv4 works, IPv6 times out. Does that IPv4 rule open access for IPv6 clients?

**Hint:** No. **`::/0` and IPv6 rules/paths** are separate; inspect DNS AAAA, IPv6 routes/guest listeners, and IPv6 NACLs.

### Exercise 22 — HTTP 403

A client completes TCP connect and TLS handshake to a public HTTPS LB, then receives 403 from the WAF. Is widening AWS NACL inbound 443 appropriate?

**Hint:** No. TCP/TLS already reached an L7 responder; inspect **WAF rules, HTTP Host/path/auth**, and request IDs first.

### Exercise 23 — Test from the Wrong Source

An Azure VM calls `localhost:443` successfully, while an off-site laptop times out hitting the public endpoint. Does the local test prove the NSG inbound public path works?

**Hint:** Not yet. Source and path differ; test remotely, checking LB/frontend bindings, UDR/NSG effective rules, NAT, and the real public source IP.

### Exercise 24 — Writing a Conclusion with Incomplete Evidence

Data observed: an AWS EC2 private client sends SYN from port 53120 to `server:443`; SG outbound Allows; subnet NACL outbound Allows 443; client sees no SYN-ACK; NAT logs, inbound NACL, and server-side evidence are missing. Write a cautious conclusion.

**Hint:** "SG outbound and NACL outbound do not explain the TCP timeout; **return packets to client ephemeral 53120** must be inspected in the stateless inbound NACL alongside NAT/state/routing and server responses. Evidence is insufficient to confirm NACL as the root cause; correlate tuple/time and return-path telemetry before modifying rules."

## 57. Key Takeaways

**Cloud network troubleshooting must follow the exact provider and true packet path rather than mechanically comparing rule names.** In **AWS**, security groups are normally **stateful on ENIs**, whereas **network ACLs are stateless on subnets** with **rule numbers** requiring allows for **both the request and the return ephemeral destination port**. In **Azure**, NSGs are **stateful**, attach to **subnets and NICs**, evaluate by **priority within each NSG**, and combine across effective layers. In **Google Cloud**, VPC firewall rules are typically **stateful**, target VMs/tags/service accounts, and obey a **policy hierarchy** with no default AWS-style subnet NACL equivalent. For other providers like OCI, check actual stateful/stateless flags instead of guessing from names.

Connectivity requires **accurate DNS, forward/return IP routing, proper NAT/LB/VPN paths, permitting cloud security policies, guest firewalls, and active application listeners**. Once TCP establishes yet TLS/HTTP/gRPC fails, pivot to **SNI/certs/Host/WAF/backend** rather than opening SG/NACL rules. When TCP times out, use **5-tuple, direction, two-sided packet captures, effective rules, flow/firewall logs, and change timelines** to pinpoint the block; missing logs or seeing one Allow rule is never conclusive proof. **Never open Any/Any, delete security policies, or alter default routes by guesswork.** Fix only the proven mechanism via the proper owner with least privilege, approval/rollback, and verification **from the failing source**.
