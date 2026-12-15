# Network ACLs and Stateless Filtering: Controlling Packets at Cloud Network Boundaries

A cloud application can open the right HTTPS port, have an allowing security group, and hold valid route tables—yet still time out. Sometimes the cause is simple: **a network access control list (Network ACL/NACL) allows the request packet into the subnet yet blocks the response packet leaving it**. Unlike a stateful firewall, a stateless filter does not remember established TCP connections or sent UDP queries to automatically permit reply traffic.

In this lesson, a **Network ACL** is a set of rules filtering network traffic based on packet attributes such as **direction, protocol, IP/CIDR address, and port or ICMP type**, depending on the platform. **Stateless filtering** means evaluating each packet/direction against rules **without relying on connection state** accumulated from prior packets. Used properly, it provides a complementary defense layer at subnet boundaries; misunderstood, it easily creates overly broad gaps or silent service outages.

Within the **SECURITY_NETWORK_SECURITY** module, this topic sits in the **Cloud Network Security** chapter and connects directly with network segmentation, stateful firewalls, VPNs, IDS/IPS, DNS, NAT, routing, and layered architectures. The lesson focuses on **least-privilege design, bidirectional matrices, testing, and evidence-backed operations**, rather than merely clicking through one cloud console screen.

> **Terminology scope:** AWS VPC **Network ACL** is a primary real-world example of a **stateless** subnet-level ACL. **Azure Network Security Groups (NSGs)** and **Google Cloud VPC firewall rules** include state-tracking mechanisms for permitted flows in their models; never treat them as stateless clones of AWS NACLs. Always verify rule syntax, association, logging, and evaluation order against current provider documentation and product versions.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **stateless packet filtering** from **stateful connection tracking**, and explain why reply traffic must be handled explicitly when using stateless NACLs.
2. Describe the roles of **subnet NACLs, security groups, firewalls/NGFWs, route tables, WAFs, IAM, and workload authorization** in the cloud.
3. Explain **ingress/egress, source/destination CIDRs, protocols, destination ports, rule priority, first-match, and implicit deny** in the AWS NACL model.
4. Design **bidirectional packet matrices** accounting for client ephemeral ports across TCP, UDP/DNS, and other applicable flows.
5. Build examples protecting **application subnets, databases, and client networks** without confusing routing reachability with application permissions.
6. Assess **IPv4/IPv6, ICMP/ICMPv6, PMTUD, NAT, load balancers, VPNs, peering, and transit routing**.
7. Identify flaws such as **shadowed rules, inverted port directions, overly broad CIDRs, rule drift, and missing reply rules**.
8. Design **logging, policy-as-code, ALLOW/DENY testing, runbooks, and rollbacks** in continuously changing cloud environments.

## 2. Mental model: a packet vs. a connection flow

A TCP/UDP packet is commonly represented in network filtering by its **5-tuple**:

~~~text
(source IP, source port, destination IP, destination port, protocol)

Example TCP request:
(10.10.10.25, 53000, 10.20.20.10, 8443, TCP)

Example TCP response:
(10.20.20.10, 8443, 10.10.10.25, 53000, TCP)
~~~

The two packets swap addresses and ports. With a stateful firewall, valid response packets are accepted because the device **records connection state** from the permitted session per platform mechanics. With a stateless ACL, the response packet must **independently match an allow rule in the direction it is traversing**.

### Stateless does not mean protocol-blind

A stateless filter can still inspect IP/TCP/UDP/ICMP header attributes where supported. What is **missing** is memory of prior session state to authorize the return direction. Consequently:

- A **SYN** packet entering a service port may pass due to an inbound rule.
- A **SYN-ACK** response may be dropped if outbound rules omit the client's destination port.
- Another packet from the same CIDR to an allowed port can pass the NACL even if **unrelated to any valid session**.
- Stateless NACLs never inspect **user identities, JWT tokens, database permissions, or business-logic validity**.

### Distinguishing three questions

| Question | Layer that typically answers |
|---|---|
| Is there a route to the destination IP? | Route tables, gateways, peering, VPN, transit |
| Is the packet allowed across the network boundary? | NACLs, SGs, firewalls, host firewalls |
| Is the user/workload authorized to call the API or access data? | IAM, mTLS identity, application authorization |

**Having a route does not mean having permission; passing a NACL does not mean being authenticated.**

## 3. Stateless vs. stateful: core comparison

| Dimension | Stateless NACL | Stateful SG/firewall |
|---|---|---|
| Decision basis | Per-packet/direction against rules | Packet combined with connection state and policy per product capabilities |
| Reply traffic | Requires explicit rule in response direction | Typically permitted automatically when belonging to an accepted session |
| Rule set | May support **ALLOW/DENY** and ordering, e.g., AWS NACL | Product-dependent; AWS SG is primarily **ALLOW** |
| Scope | For AWS NACL: **subnet association** | For AWS SG: attached to network interfaces/eligible resources |
| Identity permissions | Does not check IAM or app permissions | Stateful SGs also do not understand user/tenant accounts |
| Ephemeral port control | Must cover ephemeral range for return traffic | Connection tracking reduces need for separate reply rules |
| Operational cost | Easy to misconfigure direction, CIDRs, or precedence | Must account for state table limits, timeouts, and state exhaustion |

**Never assume "stateful is always safer" or "stateless is always faster."** Security depends on **policy scope, traffic types, implementation, platform limits, and monitoring**. Both layers typically complement each other.

### A warning on the phrase "network ACL"

In textbooks, **ACL** can mean permit/deny lists on routers, switches, firewalls, or other appliances. Actual behavior differs: there are stateless ACLs, ACLs paired with stateful firewalls, container network policies, and cloud APIs. **Never assume statelessness solely from the letters "ACL" in a product name.**

## 4. Layered cloud security: where do NACLs sit?

~~~text
                Internet / Partner / VPN
                          |
                     Route / Gateway
                          |
                  [Subnet boundary]
                    Network ACL
                   ingress / egress
                          |
                [Instance / Pod / ENI]
                Security Group / CNI
                          |
                     Host Firewall
                          |
                    TLS / mTLS / IAM
                          |
                Application / Database
~~~

This diagram is a **logical model**. In AWS, NACLs associate with subnets and SGs attach to network interfaces/supported resources; enforcement runs inside the provider's virtual network fabric. **Do not infer physical appliance placement, exact packet-processing sequence for all steps, or support for every feature from an illustrative diagram.**

### What does each layer stop?

| Layer | Design role |
|---|---|
| **Route table** | Selects next hop or reachable destination |
| **NACL/subnet ACL** | Filters packets at subnet boundaries by address, direction, protocol, and port |
| **Security group / microsegmentation** | Workload-adjacent network permissions and connection tracking where supported |
| **NGFW/NVA** | Centralized policy, inspection, egress control, and logging per capabilities |
| **WAF/API gateway** | HTTP/API inspection, rate limiting, and application-layer rules |
| **IAM/PKI/mTLS** | User, device, or workload identity and authentication |
| **Application authorization** | Enforces permissions by action, tenant, and data object |

**NACLs are not WAFs, IDS/IPS, DDoS shields, or complete Zero Trust engines.** They narrow the network plane at the packet header level and cannot verify whether an HTTPS request is business-authorized.

## 5. AWS VPC Network ACL: the model to master

In the standard AWS VPC NACL model:

1. A NACL associates with **one or more subnets**; each subnet associates with one NACL at a time.
2. It has **separate inbound and outbound rules**.
3. Rules have **numbers/priorities**, evaluated in ascending numerical order using **first-match**.
4. Rules specify **ALLOW** or **DENY**, plus conditions like protocol, CIDR, and port/ICMP type-code where supported.
5. If no numbered rule matches, the **default `*` rule** denies traffic per rule-set semantics.
6. NACLs are **stateless**: they do not auto-allow return traffic just because the request was permitted.
7. A VPC's **default NACL** is normally pre-configured to allow inbound/outbound traffic, whereas a newly created **custom NACL** typically starts denying everything until allow rules are added. Always inspect **actual effective config**, never trusting names like "default/custom" as immutable guarantees.

**Platform examples** in subsequent sections follow AWS NACL rule logic; do not copy them verbatim onto Azure NSGs or Google Cloud VPC firewalls, as semantics and attachment points differ.

### First-match and rule numbers

~~~text
Inbound rule  80: DENY  TCP/443 from 10.0.0.0/8
Inbound rule 100: ALLOW TCP/443 from 10.10.10.0/24
Inbound rule   *: DENY  all remaining traffic

Packet from 10.10.10.25 to TCP/443:
  - Matches rule 80 -> DENY
  - Does NOT evaluate rule 100
~~~

This is a **shadowed allow rule**: despite a more specific ALLOW, it has no effect because a broader DENY matched earlier. Therefore, always **read rules by priority** and test exact allow/deny flows rather than merely checking whether an ALLOW exists in the list.

## 6. Inbound, outbound, and ephemeral ports

Consider an **application** in subnet **10.20.20.0/24** receiving TCP requests from a client in **10.10.10.0/24** on port **8443**. The client picks source port **53000**.

~~~text
Client                               Application
10.10.10.25:53000                 10.20.20.10:8443
          |                                |
          |  TCP SYN  src 53000 dst 8443   |
          +------------------------------->|
          |                                |
          |  SYN-ACK src 8443 dst 53000    |
          |<-------------------------------+
          |                                |
          |  HTTPS application traffic     |
          |<------------------------------>|
~~~

### At the application subnet

| Direction | Counterpart CIDR | Protocol | **Destination port** | Purpose |
|---|---|---|---|---|
| **Inbound** | 10.10.10.0/24 | TCP | **8443** | Receive requests from client |
| **Outbound** | 10.10.10.0/24 | TCP | **client ephemeral port**, e.g., 53000 | Reply to client |

In the outbound rule, the destination address is the client and **the destination port is the client's ephemeral port**, no longer 8443. This is why "opening port 8443 on both inbound and outbound" still fails on a stateless NACL.

### At the client subnet if also governed by a stateless NACL

| Direction | Counterpart CIDR | Protocol | Destination port | Purpose |
|---|---|---|---|---|
| **Outbound** | 10.20.20.0/24 | TCP | 8443 | Send request |
| **Inbound** | 10.20.20.0/24 | TCP | client ephemeral port | Receive response |

**NACLs inspect packets only when crossing the associated subnet boundary**, and effective evaluation depends on source/destination locations, network implementation, and actual routes. Design rules **accurately at every subnet enforcing policy**.

## 7. Ephemeral port ranges have no single universal value

**Ephemeral ports** are selected by clients/OSes or NAT gateways for short-lived connections. Actual ranges vary by **OS, network stack, sysctl/config, NAT gateway, load balancer, container runtime, and client library**.

Examples of ranges you may encounter:

- **32768–60999** is a common local port range on many Linux distributions, though configurable.
- **49152–65535** appears across many modern clients and configured services.
- Some clients or cloud appliances use other ranges; cloud systems do not enforce a single uniform range everywhere.

**Never take one example range and assume every client uses it.** Before deploying, verify the actual ranges used by **all legitimate communicating peers**, including behind NAT/load balancers and along failover paths.

### Consolidated range example in a lab

In a bounded test exercise, if participating clients use ephemeral ports within **32768–65535**, the NACL may need to permit destination ports in that range for the response direction toward approved peer CIDRs.

**Opening broad ephemeral ranges is a trade-off.** Because stateless filters lack session awareness, that rule permits packets **that are not genuine replies** if they match the CIDR/protocol/port. Compensate with stateful SGs/host firewalls, identity, segmentation, and tight destination scoping.

## 8. Three-tier example: client, application, and database

This is a **hypothetical model** using private IPs and ports for learning. It is not a vendor preset or ready-to-paste production template.

~~~text
              Client subnet
               10.10.10.0/24
                     |
              TCP dst 8443
                     |
           +-------------------+
           | Application NACL  |
           | 10.20.20.0/24     |
           +-------------------+
                     |
             App 10.20.20.10
                     |
              TCP dst 5432
                     |
           +-------------------+
           | Database NACL     |
           | 10.30.30.0/24     |
           +-------------------+
                     |
             DB 10.30.30.10
~~~

### 8.1. Permitted business flows

| Flow | Source | Destination | Service port | Expectation |
|---|---|---|---|---|
| **F1** | Client 10.10.10.0/24 | App 10.20.20.0/24 | TCP 8443 | ALLOW |
| **F2** | App 10.20.20.0/24 | DB 10.30.30.0/24 | TCP 5432 | ALLOW |
| **F3** | Client 10.10.10.0/24 | DB 10.30.30.0/24 | TCP 5432 | DENY |
| **F4** | Guest/Untrusted | App admin port | TCP 22/3389 or other admin ports | DENY per policy |
| **F5** | DB 10.30.30.0/24 | Unapproved Internet | Any | DENY |

**An ALLOW expectation is bounded network reachability**, not a guarantee that HTTPS, DB credentials, or authorization succeed.

### 8.2. NACL for the application subnet (AWS-style logical pattern)

In this table, **Destination port** is the port the packet is heading toward; rules **evaluate in ascending order per direction**.

| Direction | Rule # | Protocol | Counterpart CIDR | Destination port | Action | Reason |
|---|---:|---|---|---|---|---|
| Inbound | 100 | TCP | **10.10.10.0/24** | **8443** | ALLOW | Client calls App |
| Inbound | 110 | TCP | **10.30.30.0/24** | **32768–65535** | ALLOW | DB replies to App-initiated connection |
| Inbound | * | ALL | All | All | DENY | No matching rule |
| Outbound | 100 | TCP | **10.10.10.0/24** | **32768–65535** | ALLOW | App replies to client |
| Outbound | 110 | TCP | **10.30.30.0/24** | **5432** | ALLOW | App calls DB |
| Outbound | * | ALL | All | All | DENY | No matching rule |

### 8.3. NACL for the database subnet (logical pattern)

| Direction | Rule # | Protocol | Counterpart CIDR | Destination port | Action | Reason |
|---|---:|---|---|---|---|---|
| Inbound | 100 | TCP | **10.20.20.0/24** | **5432** | ALLOW | App calls DB |
| Inbound | * | ALL | All | All | DENY | No matching rule |
| Outbound | 100 | TCP | **10.20.20.0/24** | **32768–65535** | ALLOW | DB replies to App |
| Outbound | * | ALL | All | All | DENY | No matching rule |

**Critical assumptions:** clients and app use the depicted ephemeral source ranges, the app uses 8443, the DB uses 5432, traffic does not traverse NAT/LBs altering 5-tuples, and supporting flows like DNS, NTP, CA, logging, and backups **are not yet included in the tables**. Real deployments must explicitly add every missing legitimate flow rather than falling back to allow-all "just to get it working."

### 8.4. Cross-checking security groups and the application

- **App SG:** inbound TCP/8443 only from policy-approved client sources/SGs; egress to DB TCP/5432 as needed.
- **DB SG:** inbound TCP/5432 only from app SG or approved sources; controlled egress.
- **Host firewall:** services listen only on intended interfaces/ports.
- **TLS/mTLS and database credentials:** authenticate clients/services and restrict account/data permissions.
- **Application policy:** never trust anyone coming from the client subnet to read/modify arbitrary data.

AWS SGs are stateful under SG semantics, so **you do not need to open reverse response rules in SGs the way you must in NACLs**; you still need appropriate rules for **newly initiated** sessions.

## 9. Reading a packet trace: why inverted port rules cause timeouts

Suppose application server **10.20.20.10:8443** receives a request from client **10.10.10.25:53000**. Inbound NACL permits port 8443, yet outbound NACL only has:

~~~text
Outbound ALLOW to 10.10.10.0/24, TCP destination port 8443
~~~

The response packet looks like:

~~~text
Src 10.20.20.10:8443  ->  Dst 10.10.10.25:53000
                                        ^^^^^
                              Destination port is 53000
~~~

The packet **fails to match the outbound port 8443 rule** because the filter checks **destination port 53000**, dropping the reply unless another allow rule matches. The client sees **TCP connect timeouts**, missing SYN-ACKs, or "network unreachable/timeout" errors depending on position and policy.

**Some tools only report "port 8443 is open" without verifying the response path.** Trace packets using **bidirectional 5-tuples** and match rules at every boundary.

## 10. First-match, rule shadowing, and priority

In numbered first-match NACLs, once a lower rule number matches, higher-numbered rules cannot "rescue" the packet:

~~~text
Inbound:
  100 DENY  TCP 10.0.0.0/8     -> port 8443
  110 ALLOW TCP 10.10.10.0/24 -> port 8443
    * DENY  ALL

Packet 10.10.10.25 -> 10.20.20.10:8443:
  Rule 100 matches -> DENY
  Rule 110 is never evaluated
~~~

### Common shadowing patterns

| Situation | Consequence |
|---|---|
| Broad CIDR DENY before narrow CIDR ALLOW | ALLOW is shadowed |
| Broad CIDR ALLOW before specific IP DENY | DENY is shadowed, permitting traffic meant to be blocked |
| Low-numbered allow-all rule | All stricter rules below it become dead code |
| New rule inserted at wrong priority | Valid path breaks or unintended path opens |
| IPv4 updated while IPv6 forgotten | IPv4/IPv6 policies diverge |

**Rule numbers are not risk levels or decorative labels; they decide packet fate.** Use diffs, lint/analysis, and test tables ordered by **effective precedence**, never just checking whether a rule exists in a list.

## 11. Default deny, explicit deny, and least privilege

**Default deny** means traffic matching no allow rule is rejected per filter implementation. **Explicit deny** is a rule explicitly blocking a specific source/destination/protocol. They are not identical:

- If a higher-precedence **broad explicit allow** exists, a trailing explicit deny has no effect.
- If relying on **default deny**, adding any new allow rule requires checking impact on previously blocked flows.
- Explicit deny rules clarify intent at key boundaries, yet cannot replace **minimal allowlists, security groups, and IAM**.

### Design questions before adding an ALLOW

1. What are the packet's **exact source and destination** after NAT/LB?
2. Are the port and protocol for the **forward or return packet**?
3. Should the flow allow **every workload in the subnet** or only one service? If one service, enforce closer to the workload.
4. Are **IPv6, UDP, DNS, PMTUD, and management traffic** involved?
5. Does a higher-priority rule already match first?
6. When opening this rule, which **unintended paths** could also pass?
7. Who owns, monitors, and tests this permission as workloads evolve?

Never insert **0.0.0.0/0 allow all** just to clear a timeout and forget to remove it. Public services may require broad CIDRs at the edge, yet backends need **tighter segmentation and policies at inner layers**.

## 12. DNS and UDP: no TCP handshake yet still has reply traffic

An application must resolve DNS names before calling APIs. For a standard UDP query, the client picks an ephemeral source port and sends to the resolver on UDP/53:

~~~text
App 10.20.20.10:54123    -> DNS 10.40.40.53:53    UDP query
App 10.20.20.10:54123    <- DNS 10.40.40.53:53    UDP response

Outbound at App subnet:
  destination = DNS resolver, port 53/UDP

Inbound at App subnet:
  source = DNS resolver, destination port 54123/UDP
~~~

### Example matrix for a resolver on a managed network

| Direction at App subnet | Counterpart CIDR | Protocol | Destination port | Purpose |
|---|---|---|---|---|
| Outbound | **10.40.40.53/32** | UDP | **53** | DNS query |
| Inbound | **10.40.40.53/32** | UDP | **App ephemeral range** | DNS response |
| Outbound | **10.40.40.53/32** | TCP | **53** | DNS over TCP if required by client |
| Inbound | **10.40.40.53/32** | TCP | **App ephemeral range** | TCP DNS response |

This logic applies only to a resolver **routed across the NACL boundary**. Some clouds use **internal/link-local/managed DNS resolvers** with special handling; never assume a NACL filters all traffic to the platform's default resolver. Check provider documentation and test on the live path.

### Why TCP/53 still matters

DNS does not use UDP/53 exclusively. Large responses, DNSSEC, zone transfers between DNS servers, or specific client configurations may use TCP/53. **Do not open TCP/53 to all networks "just in case"**: identify exact resolvers, client sources, traffic paths, and needs. Mechanisms like **DoT (typically TCP/853)**, **DoH (typically HTTPS)**, or other DNS transports use distinct protocols/ports/endpoints and are not handled by a UDP/53 rule alone.

### Stateless UDP and exposure trade-offs

For UDP, a stateless NACL does not know whether an inbound datagram is a reply to a prior query. An inbound rule targeting ephemeral ports **can accept unsolicited packets matching those headers**; security groups/hosts/applications must still validate sources and payloads appropriately. Never treat "packet arrived from resolver IP" as proof of a trustworthy DNS answer when spoofing or compromised resolvers remain in the threat model.

## 13. ICMP, ICMPv6, Path MTU Discovery, and reachability

When designing IP filters, teams often think only of TCP/UDP. Yet **ICMP/ICMPv6** carries essential error messages and control signals required for network operation.

### Path MTU Discovery (PMTUD)

When a large packet exceeds a path's smaller MTU, the network may need to signal **packet too big** so the sender shrinks packet sizes. **IPv4 ICMP Destination Unreachable/Fragmentation Needed** and **IPv6 ICMPv6 Packet Too Big** are key PMTUD examples in protocol context.

~~~text
App -> [VPN / overlay path with smaller MTU] -> Service
            |
       Packet too large
            |
      ICMP/ICMPv6 feedback
            |
       App adjusts size

If required feedback is blocked:
  small packets succeed;
  large HTTPS uploads / gRPC messages may time out.
~~~

**Do not block all ICMP/ICMPv6** simply because ping is unneeded. Classify messages needed for network operation, provider policies, and risk surface; permit **only the required types/codes/sources** where the platform allows and filtering actually sits on the path.

### IPv6 brings additional requirements

- **IPv6 does not use broadcast** like IPv4; many link-local functions rely on ICMPv6.
- Neighbor Discovery, Router Advertisements, and certain control mechanisms **may be handled by the cloud provider's virtual networking layer**.
- Do not assume a NACL rule can or should filter all platform-layer control traffic.
- With dual-stack, inspect **IPv6 CIDRs, `::/0` routes, IPv6 SGs/ACLs, security group behavior, and IPv6 return paths**.

**IPv4 rules do not apply to IPv6.** A service with an AAAA record and a public IPv6 address may be reachable over a different path than IPv4 unless matching policies exist.

## 14. How does NAT change what a NACL sees?

**Network Address Translation (NAT)** can alter source/destination IP addresses and, in many PAT setups, ports too. Rules must therefore match the **actual addresses and ports visible at the boundary the NACL inspects**, not necessarily the client's original identity.

~~~text
Private App:   10.20.20.10:54000
      |
      v
NAT mapping:   public-address:62000   (example)
      |
      v
External API:  198.51.100.30:443

Return packet from API:
  198.51.100.30:443 -> NAT public-address:62000

After reverse translation:
  198.51.100.30:443 -> 10.20.20.10:54000
~~~

This is a generic NAT model; **actual translated ports and addresses are chosen by the device/platform**, not fixed to examples.

### Document clearly on the diagram

1. Where does NAT occur: gateway, firewall, load balancer, public/private endpoint?
2. Which subnet does the NACL protect: workload subnet, NAT subnet, gateway subnet?
3. At each boundary, what are the packet's **source/destination IPs and destination port**?
4. Which rules are needed for requests and responses **pre- and post-translation**?
5. Is return traffic routed back through **the same stateful NAT appliance** or an alternate path?

**Do not write NACL source CIDR rules matching the original Internet client** at a hop after SNAT where the NACL sees only the proxy/NAT IP. Likewise, never assume a load balancer preserves source IP—verify listener type, targets, network mode, and exact architecture.

## 15. Load balancers, CDN/WAF, and TLS termination points

A cloud website might look like:

~~~text
Internet Client
       |
     CDN/WAF
       |
  Public Load Balancer Subnet
       |          [NACL-LB]
       v
  Private Application Subnet
       |          [NACL-APP] + SG
       v
    Backend API
       |
  Database Subnet
                  [NACL-DB] + SG
~~~

### Common mistakes

- Allowing **browser source IPs** on the App subnet when backends actually receive TCP connections from **LB nodes/proxies**.
- Opening inbound 443 for the LB while forgetting outbound responses to client ports or configured health-check/management flows.
- Allowing LB → App on port 443 when upstream apps actually listen on **8443/8080**, or confusing TLS termination with TCP pass-through.
- Checking only one AZ/region while overlooking HA nodes/paths with different CIDRs/ports/source IPs.
- Using HTTP `X-Forwarded-For` as the source IP for NACL rules; NACLs inspect **IP headers**, not application headers.

### TLS termination shifts trust boundaries

~~~text
Browser === TLS A ===> CDN/LB === TLS B ===> App
                          |
                      Proxy can inspect
                      HTTP after TLS A
~~~

NACLs do not evaluate **certificate chains, SNI matches, mTLS client identity, or HTTP authorization**. Protecting TLS between client and LB does not prove LB → App is encrypted; verify each TLS hop, SG, and network path.

### Load balancer health checks

Health checks may originate from provider-managed addresses/paths and use dedicated ports/protocols. If a NACL blocks health checks, the load balancer marks targets **unhealthy** even if the app answers direct calls. Never open entire CIDRs blindly to fix health checks before identifying **exact health-check sources/ports, routes, and rules**.

## 16. Cross-subnet, peering, transit, and hybrid VPN

In hybrid clouds, packets from on-premises to cloud may traverse firewalls, IPsec VPNs, transit hubs, route tables, and multiple subnet NACLs.

~~~text
On-prem client
    |
  On-prem Firewall
    |
    | VPN/IPsec protected path
    v
Cloud VPN gateway -> Transit/Hub routing
    |
    v
Application subnet NACL
    |
    v
App SG / workload
    |
    v
Application
~~~

### Elements to separate

| Issue | What to verify |
|---|---|
| **VPN SA** | Is the IPsec tunnel up with matching traffic selectors? |
| **BGP/routes** | Are prefixes to the app and return routes installed in forwarding tables? |
| **On-prem firewall** | Do stateful sessions enter and exit across the right boundary? |
| **Cloud NACL** | Are inbound service ports and outbound ephemeral returns permitted? |
| **Cloud SG** | Are source identity/CIDR and service ports authorized? |
| **NAT/translation** | Is the NACL seeing pre- or post-NAT sources? |
| **DNS** | Does the client resolve the true private IP or a public proxy? |
| **Application identity** | Are TLS/mTLS, service principals, and data permissions valid? |

**VPN tunnel UP and BGP Established do not prove the app is reachable.** Packets can still be dropped by NACLs, SGs, host firewalls, DNS, LBs, or the application.

### Peering does not imply transitive routing

Many clouds restrict transitive forwarding across peering/transit links. **Never assume every network attached to a hub can reach every other network.** NACLs provide one choke point, yet must work alongside route propagation, firewalls/SGs, and leak prevention across **Dev/Test/Prod/Management/Guest**.

### Do NACLs filter intra-subnet traffic?

Under the AWS NACL model tied to **subnet boundaries**, traffic between instances **in the same subnet** does not necessarily traverse NACL boundary checks like cross-subnet flows. Therefore, never rely on NACLs for **segmentation between two workloads in the same subnet**. Use SGs, host firewalls, workload identity, or architectural microsegmentation.

## 17. Do not equate NACLs across AWS, Azure, and Google Cloud

Product names easily cause confusion in multi-cloud designs or migrations.

| Platform / mechanism | Key traits | Assumptions to avoid |
|---|---|---|
| **AWS VPC Network ACL** | Subnet-level, **stateless**, inbound/outbound rules, numbered first-match, allow/deny | Does not auto-allow return traffic; not an SG |
| **AWS Security Group** | Workload/ENI-level, **stateful** per SG semantics, allow rules | Does not replace authz and lacks NACL-style deny |
| **AWS Network Firewall stateless rule groups** | Stateless filtering component in dedicated firewall architecture | Do not equate scope, ordering, or actions with VPC NACLs |
| **Azure Network Security Group (NSG)** | Prioritized rules at subnet/NIC, **stateful flow handling** | Does not require AWS NACL-style ephemeral return rules |
| **Google Cloud VPC firewall rules** | Firewall policies attached to networks/resources per provider model, **stateful** | Do not equate enforcement points, priorities, or identity with NACLs |
| **Kubernetes NetworkPolicy** | Ingress/egress intent by pod/namespace/IP/port enforced by CNI | Not an AWS subnet NACL; verify CNI behavior |

**Azure NSGs** feature inbound/outbound rules and priorities, yet **that does not make them stateless**. **Google Cloud VPC firewalls** apply rules by direction, priority, targets, and hierarchical policies depending on model—not as a clone of AWS NACLs. When migrating workloads, translate **policy intent and test matrices**, not merely resource names.

### Shared responsibility

Cloud providers manage underlying infrastructure per each product's shared responsibility model; customers remain responsible for **policy definition, account governance, CIDR/rule configuration, resource permissions, observability, and testing** within their scope. Exact boundaries vary across managed services.

## 18. Protecting IPv4 and IPv6 simultaneously

A dual-stack asset may hold:

~~~text
IPv4: 10.20.20.10       IPv4 CIDR policy
IPv6: 2001:db8:20::10  IPv6 CIDR policy (documentation prefix)
~~~

**2001:db8::/32** is reserved for documentation examples, not live deployment. If resources hold real IPv6 addresses, explicitly design:

- Inbound/outbound IPv6 CIDRs and matching ports.
- Routes to IPv6 gateways/egress mechanisms per platform.
- IPv6 security group/firewall policies.
- Required ICMPv6/PMTUD per path and provider capabilities.
- DNS AAAA records and client Happy Eyeballs fallback to IPv6 when IPv4 is blocked.
- Logs/alerts catching **v6 bypasses** if staging tested IPv4 only.

**IPv4 default route 0.0.0.0/0 differs from IPv6 ::/0.** Never cite an IPv4 rule to claim all Internet ingress/egress is closed. Whenever enabling IPv6 or adding AAAA records, rerun policy tests for both address families.

## 19. NACLs do not replace identity-based security or anti-DDoS

Stateless ACLs shrink **IP packet reachability**, yet know nothing about tokens, certificates, or tenant boundaries:

| Need | What can a NACL do? | Which complementary layers are needed? |
|---|---|---|
| Let only App subnet call DB port | Filter CIDR and TCP port by direction | SG/host firewall, DB auth, TLS/mTLS |
| Authorize API by user/tenant | Cannot read identity/claims | API gateway, OAuth/JWT, application authorization |
| Detect SQL injection | Cannot parse API/DB payloads | WAF/app validation and logging |
| Mitigate large-scale DDoS | Can drop some traffic at enforcement boundary | Provider anti-DDoS, edge capacity, rate limits, WAF |
| Block untrusted sources reaching subnet | Can filter by CIDR/protocol | Routing/SGs, platform anti-spoofing |
| Segment two pods in same subnet | Should not be relied upon as sufficient | SGs, CNI network policies, service identity |
| Record user identity per request | Not directly | IAM, app logs, traces, and SIEM |

**Dropping packets at a NACL does not stop traffic from consuming upstream bandwidth or capacity.** Hence NACLs are insufficient against volumetric DDoS. Nor should source CIDRs be treated as strong identity: NAT/proxies, IP rotation, and spoofing reduce the reliability of IP-only identification.

## 20. Designing rules from a flow inventory, not port guesswork

Before writing NACL rules, list **real application flows**:

1. **Initiating flow:** which service actively opens connections to which service?
2. **Source/Destination CIDRs:** including post-NAT/proxy IPs and HA subnet CIDRs.
3. **Transport/protocol/port:** TCP, UDP, ICMP/ICMPv6; request destination port.
4. **Return traffic:** response destination port, ephemeral policy, return routes.
5. **Cloud control dependencies:** DNS, NTP, CA/PKI, metadata/management, telemetry, backups where paths cross ACLs.
6. **Security boundaries:** which portions do NACLs, SGs, firewalls, and app IAM enforce?
7. **Owner and purpose:** which asset/team needs the flow, why, and until when?
8. **Verifiability:** logs, synthetic requests, negative tests, and rollback steps.

### Sample source-of-truth table

| Flow ID | Initiator | Target | Transport | Service port | Return ephemeral | Owner | Boundary |
|---|---|---|---|---|---|---|---|
| APP-API-01 | Client subnet | App subnet | TCP | 8443 | Client OS range | App team | NACL + SG |
| APP-DB-02 | App subnet | DB subnet | TCP | 5432 | App OS range | Data platform | NACL + DB SG |
| APP-DNS-03 | App subnet | Resolver | UDP/TCP | 53 | App client range | Infra/DNS | Path-dependent |
| APP-OBS-04 | App subnet | Logging collector | TCP | 443 | App client range | SRE | NACL + SG/egress |
| APP-PKI-05 | App subnet | Certificate/CA service | TCP | service-specific | App client range | PKI owner | Boundary-dependent |

These flows are illustrative only. **Never implicitly open DNS/NTP/PKI to the whole Internet**: identify exact services, cloud-managed mechanisms, endpoints, and routes.

### Deriving rules from flows

For a TCP/UDP flow initiated by A toward B, map at minimum:

~~~text
REQUEST:
  A subnet OUTBOUND -> B service destination port
  B subnet INBOUND  <- A source CIDR, service destination port

RESPONSE (stateless):
  B subnet OUTBOUND -> A ephemeral destination port
  A subnet INBOUND  <- B source CIDR, ephemeral destination port

Then verify:
  routes, NAT/proxy changes, SG/host policy, TLS/application
~~~

Not every path traverses both subnet ACLs (e.g., managed internal DNS or intra-subnet flows). This is a **bidirectional analytical model**; map it to the **actual packet path** before writing configurations.

## 21. Policy as Code and NACL change governance

NACLs are far easier to govern when **rule intent, owners, justifications, and live configs** stay inside an infrastructure pipeline. Infrastructure as Code (IaC) and policy-as-code enforce consistency, yet **a syntactically valid IaC file does not prove the policy is secure or traffic works**.

### Illustrative policy structure, not directly executable

~~~yaml
policy_id: app-subnet-nacl
environment: staging
subnet_cidr: 10.20.20.0/24
owner: cloud-network-team
rule_model: stateless-first-match
rules:
  inbound:
    - number: 100
      action: allow
      protocol: tcp
      source_cidr: 10.10.10.0/24
      destination_port: 8443
      purpose: "approved-client-to-app"
    - number: 110
      action: allow
      protocol: tcp
      source_cidr: 10.30.30.0/24
      destination_port_range: "32768-65535"
      purpose: "db-response-to-app"
  outbound:
    - number: 100
      action: allow
      protocol: tcp
      destination_cidr: 10.10.10.0/24
      destination_port_range: "32768-65535"
      purpose: "app-response-to-client"
    - number: 110
      action: allow
      protocol: tcp
      destination_cidr: 10.30.30.0/24
      destination_port: 5432
      purpose: "app-to-database"
default_action: deny
~~~

This is an **educational schema**, not Terraform, CloudFormation, or importable AWS config. Translating into real IaC requires mapping exact **fields, provider constraints, protocol/type-codes, IPv4/IPv6, and rule ordering**.

### Lint/validation checks to include

| Automated check | Purpose |
|---|---|
| **Rule number uniqueness** | Prevent priority collisions in the same direction |
| **Rule reachability** | Detect ALLOWs/DENYs shadowed by earlier rules |
| **CIDR overlap analysis** | Spot broad allows or unintended overlapping ranges |
| **Ephemeral return matrix** | Verify permitted requests have matching response paths |
| **IPv4/IPv6 policy parity** | Avoid omitting one address family |
| **Default rule posture** | Confirm unmatched traffic will be dropped |
| **Rule owner/expiry** | Catch expired temporary rules lacking accountability |
| **Diff against actual state** | Detect manual console edits/drift |
| **Negative test coverage** | Prove unwanted paths remain blocked |

**Some rule edits affect live traffic as soon as the API accepts them**, before full testing finishes. Do not assume multi-rule updates execute **atomically** unless the provider guarantees it. Use safe ordering, canary/blast-radius scoping where feasible, and rollback plans.

## 22. Managing drift, owners, and temporary permissions

**Configuration drift** occurs when live rules diverge from the approved **desired state**, e.g., an engineer temporarily opens UDP/53 to all CIDRs and forgets to revoke it.

~~~text
Approved security intent (desired)
                 |
                 v
       IaC / Change management
                 |
                 v
        Cloud NACL actual rules
                 |
            Read-only diff
                 |
          Unexpected change?
              /      \
            No        Yes
            |          |
         Monitor     Verify owner/ticket
                       |
                Review risk + revert plan
~~~

### Governance principles

- Every ALLOW/DENY change needs a **service owner, purpose, and source–destination documentation**.
- Temporary permissions carry **expiry/review dates**, never open-ended allow-alls.
- Re-review when **changing CIDRs, adding subnets, enabling IPv6, adding VPNs/peering, or changing LBs/regions**.
- Grant NACL management permissions via **least privilege**; do not let app operators rewrite VPC-wide policies unnecessarily.
- Retain cloud API/console audit logs linked to change tickets.
- When unexpected drift appears, verify whether it is an **approved active incident mitigation** before auto-reverting.

**Never let bots automatically delete "risky" rules unconditionally** without checking whether one is protecting an active emergency path. Auto-remediation works best when policies, scope, owners, blast radius, and rollback are well defined.

## 23. Flow logs and telemetry: what evidence is trustworthy?

When packets are dropped, cloud networks may emit telemetry such as **flow logs**, firewall logs, route analytics, traffic mirroring, and metric counters depending on product. In AWS, **VPC Flow Logs** can record ACCEPT/REJECT for observed traffic, yet **you should not infer that a REJECT record automatically identifies the exact NACL rule number**.

### Simulated log example

~~~text
timestamp=2026-11-28T12:00:00Z
interface=eni-example
srcaddr=10.20.20.10
srcport=8443
dstaddr=10.10.10.25
dstport=53000
protocol=6
action=REJECT
bytes=0
~~~

**This is an educational log, not a complete standard format of any specific provider.** In real flow log systems, **bytes/packets** follow specific counting rules and should not be mistaken for intact packet captures. In live logs, timestamps, aggregation windows, sampling/collection status, and observation interfaces all affect interpretation.

### Limitations to remember

1. **ACCEPT** at one point does not guarantee the application received the request or the client was authorized.
2. **REJECT** can originate from an **SG or NACL** depending on log source and fabric behavior; cross-check effective rules.
3. **Missing logs** do not prove zero packets: collection lag, sampling, wrong path, unlogged interfaces, or uncaptured traffic types can omit records.
4. Flow logs typically **lack HTTP/TLS payloads** and cannot show tenant permissions or business authorization.
5. Packets traversing **NAT/proxies** show different source/destination pairs depending on observation point.
6. Special cloud-managed traffic may not appear like normal application flows.

### Correlating evidence across layers

| Source | Evidence provided |
|---|---|
| **Route/FIB** | Can the source forward packets to the right next hop? |
| **Effective NACL/SG config** | Does the specific packet match ALLOW or DENY by direction/priority? |
| **Flow logs / authorized packet trace** | Are packets arriving/leaving, with what 5-tuple and action? |
| **Load balancer** | Do listeners/targets/health checks receive traffic? |
| **TLS/application** | Did handshake/call succeed, and with what status? |
| **IAM/DB auth** | Was the caller properly authenticated and authorized? |

**A sound RCA (root-cause analysis) identifies the exact policy dropping the packet, rather than vaguely writing "network issue."**

## 24. Runbook when an app times out and a NACL is suspected

### Phase 1 — Confirm request and path

1. Confirm **source, destination, service port, transport, timestamp, region, subnet, and network interface**.
2. Record **actual IPs post-DNS, NAT, CDN/LB, or VPN**, not hostnames alone.
3. Map request and response **5-tuples** at key boundaries.
4. Inspect forward and **return routes**; account for peering, transit, VPNs, and asymmetric routing.
5. Distinguish **DNS errors, connect timeouts, TLS handshakes, HTTP statuses, and application timeouts**.

### Phase 2 — Read the exact NACL rules

~~~text
Traffic fails
     |
     +-- Check packet path and affected subnet
     |
     +-- Check applicable INBOUND rules
     |     first matching numbered rule?
     |
     +-- Check applicable OUTBOUND rules
     |     response destination port = ephemeral?
     |
     +-- Check any second subnet NACL
     |
     +-- Check SG/host firewall, route, NAT and TLS/app
     |
     +-- Correlate flow logs and approved connection test
~~~

**Never stop at verifying that one ALLOW rule exists.** Determine **which rule matches first**, on the **exact subnet**, and in the **exact direction**.

### Phase 3 — Distinguish NACL errors from other faults

| Symptom | Possibilities to check |
|---|---|
| Inbound request logged ACCEPT, response REJECT at subnet | Outbound ephemeral NACL/SG or related policy |
| Packets never reach destination subnet | Routing, peering, VPN, LB, DNS, or upstream firewall |
| NACL allows both directions, SG still REJECTs | SG rules/connection tracking/endpoint |
| TCP connects, HTTPS fails | Certificates/trust/SNI/TLS or application |
| Only large packets fail | PMTUD/ICMP, VPN/overlay MTU, and app limits |
| Only IPv6 fails | AAAA, v6 routes/ACLs/SGs, or IPv6 gateway |
| Only AZ/region B fails | NACL association, CIDRs/routes, or LB in that zone |
| Ping fails yet HTTPS works | ICMP policy may differ from TCP; not automatically an outage |

### Phase 4 — Controlled change

1. Calculate the **minimal rule addition/edit**, confirming source CIDR and port range.
2. Check **rule precedence** to avoid shadowed allows or bypassed denies.
3. Assess **impact on all other workloads in the same subnet**, not just the failing host.
4. Ensure owner, change ticket, deployment window, rollback, and verifier.
5. If mitigating urgently, prefer a **time-bound narrow rule** over uncontrolled allow-all.
6. After applying, verify **ALLOW flows** work and **DENY flows** remain blocked.

### Phase 5 — Post-change verification

Record rule diffs, subnet associations, timestamps, app responses, flow logs, IPv6/DNS/monitoring impact, root cause, new policy tests, and temporary rule revocation. **Restoring connectivity is insufficient if the change accidentally exposed DB or management ports to unauthorized sources.**

## 25. Case study 1: HTTPS timeout due to missing outbound ephemeral rule

**Simulated context:** App sits at **10.20.20.10:8443**. Client at **10.10.10.25:53000** calls HTTPS over a private network; DNS and routes are right, inbound NACL permits port 8443, and SGs permit it too.

### Symptoms

~~~text
Inbound to App subnet:
  source 10.10.10.25:53000 -> destination 10.20.20.10:8443
  NACL result: ALLOW

Outbound from App subnet:
  source 10.20.20.10:8443 -> destination 10.10.10.25:53000
  Current NACL allows only destination TCP/8443
  NACL result: DENY (no matching allow for dst port 53000)
~~~

**Initial conclusion:** request traffic enters the subnet boundary, yet the response matches no active outbound rule. Clients see TCP connect timeouts or incomplete TLS handshakes. Opening Internet sources or changing certificates will not fix this error.

### Proper fix

1. Confirm the **real** ephemeral range of the client group and its CIDR.
2. Add/edit an outbound ALLOW matching the **partner CIDR** and **destination ephemeral range** at the right priority in the ordered rule set.
3. Verify the client subnet has an inbound rule for responses if its own stateless NACL would block them.
4. Keep SG, route, NAT, and application TLS verification intact.
5. Retest legitimate HTTPS and test an unauthorized network to confirm DENY persists.

### Lesson

**Opening the same service port on both inbound and outbound does not describe a bidirectional connection.** Response packets target the initiator's destination ephemeral port; 5-tuple analysis prevents this mistake.

## 26. Case study 2: higher-priority DENY rule shadows ALLOW

**Simulated context:** An application subnet should allow client CIDR **10.10.10.0/24** to TCP/8443. During a hardening push, operations inserts a broad DENY ahead of the allow rule.

~~~text
Inbound:
  80  DENY  TCP/8443 from 10.0.0.0/8
  100 ALLOW TCP/8443 from 10.10.10.0/24
  *   DENY  all

Client packet:
  src 10.10.10.25 -> dst 10.20.20.10:8443

First matching rule = 80 -> DENY
~~~

### Why this is easily missed

- The console still shows an **ALLOW rule from the client subnet**, so skimming looks fine.
- Application dashboards report timeouts and the DB shows zero request logs.
- Other subnets do not share the same NACL, so users fail in only one zone.

### How to resolve

1. Read the effective NACL **in rule-number order**, verifying subnet associations.
2. Find CIDR overlaps and rules that **can never match** because earlier rules shadow them.
3. Reorder rules cleanly per approved policy rather than deleting all DENYs just to restore service.
4. Run both **positive tests** for the client CIDR and **negative tests** for ranges meant to be blocked.
5. Add policy-as-code checks catching shadowing and over-broad ALLOWs pre-deploy.

**Lesson:** Rule precedence is part of the **effective security posture**, not a UI display detail.

## 27. Case study 3: multi-cloud migration confuses stateful behavior

**Simulated context:** A dev team runs an app in Azure where an NSG allows client → app TCP flows. When migrating the same app to AWS, the team copies the inbound allow idea into a stateless NACL without designing outbound ephemeral rules.

### Differences that emerge

| Component | Original environment | New environment |
|---|---|---|
| Network policy | Azure NSG, stateful flow handling | AWS VPC NACL, stateless |
| Inbound | Allow client → TCP/443 | Allow client → TCP/443 |
| Return traffic | Evaluated via NSG flow state | Requires explicit NACL outbound rule |
| Workload-level policy | NSG/NIC/subnet per architecture | Stateful SG attached to workload/ENI |
| Rule priority/semantics | Per NSG design | Numbered first-match NACL |

### Core mistake

The team carried **legacy resource semantics** onto a resource sharing **a similar broad category yet different decision mechanics**. What must transfer is **security intent**—"clients may call HTTPS and nobody else reaches the DB"—and then translate that into each provider's native semantics.

### Post-migration verification

1. Verify App subnet NACL inbound/outbound ports.
2. Verify post-LB/NAT source CIDRs and return paths.
3. Verify stateful SGs and host/application auth.
4. Test IPv4/IPv6, DNS, and health checks.
5. Test unauthorized sources and DB/management restrictions.

**Lesson:** A network policy is a **security and connectivity contract**; translating cloud syntax without translating semantics invites outages or excess permissions.

## 28. Safe lab exercise: building a packet matrix and evaluating rules

The goal of this lab is to **prove NACL decisions for bidirectional packets** from simulated data or an approved lab/staging environment. Never modify production NACLs, scan out-of-scope IPs, or generate disruptive traffic.

### Step 1 — Write down the flows to permit

~~~text
Environment:        isolated lab / staging
Client subnet:      10.10.10.0/24
Application subnet: 10.20.20.0/24
Database subnet:    10.30.30.0/24
Client:             10.10.10.25:53000
App:                10.20.20.10:8443
DB:                 10.30.30.10:5432

Expected:
  Client -> App TCP/8443: ALLOW
  App -> DB TCP/5432: ALLOW
  Client -> DB TCP/5432: DENY
~~~

### Step 2 — Compute request/response packet directions

| Packet | Source IP:port | Destination IP:port | NACL/Direction to check |
|---|---|---|---|
| P1 request | **10.10.10.25:53000** | **10.20.20.10:8443** | Client OUT; App IN |
| P2 response | **10.20.20.10:8443** | **10.10.10.25:53000** | App OUT; Client IN |
| P3 DB request | **10.20.20.10:54001** | **10.30.30.10:5432** | App OUT; DB IN |
| P4 DB response | **10.30.30.10:5432** | **10.20.20.10:54001** | DB OUT; App IN |
| P5 forbidden | **10.10.10.25:53002** | **10.30.30.10:5432** | Client OUT; DB IN |

If assuming the **client subnet custom NACL also defaults to deny**, the lab must include Client OUT/IN rules for P1/P2 before E2E testing. **Never conclude the App NACL is valid for the whole flow** solely because P1/P2 pass App.

### Step 3 — Manually trace first-match on a packet

~~~text
Packet:
  source       = 10.10.10.25
  destination  = 10.20.20.10
  protocol     = TCP
  dest port    = 8443
  direction    = App subnet INBOUND

Rules:
  80  DENY  10.10.10.0/25 TCP 8443
  100 ALLOW 10.10.10.0/24 TCP 8443
  *   DENY  all

10.10.10.25 belongs to 10.10.10.0/25
  => first match = 80, result DENY

Change source to 10.10.10.200:
  => does not match 10.10.10.0/25
  => matches 10.10.10.0/24 at rule 100, result ALLOW
~~~

**This test sends zero live packets.** It checks understanding of **CIDR containment and rule priority**, catching over-broad ALLOWs or shadowed DENYs pre-deploy.

### Step 4 — Read NACL via authorized cloud API (optional)

On an AWS account with **read permissions** on lab/staging, the CLI lets you inspect effective config against the exercise:

~~~bash
# Illustrative syntax only; substitute a NACL ID in an authorized lab account.
aws ec2 describe-network-acls \
  --network-acl-ids acl-0123456789abcdef0 \
  --region ap-southeast-1
~~~

This is a **describe/read-only** command that makes no edits. Running it requires AWS CLI, valid authentication/region, and IAM permissions. Inspect fields such as **Associations, Entries, RuleNumber, Egress, Protocol, CidrBlock/Ipv6CidrBlock, RuleAction, and PortRange** where applicable.

If a NACL attaches to multiple subnets, verify the **association** matches the target subnet. Reading rules from a similarly named NACL unattached to your subnet yields false conclusions.

### Step 5 — Connectivity test if environment allows

Run only a few targeted checks **to lab/staging destinations approved by the service owner**, such as an HTTPS health endpoint. `curl` helps separate connect failures from application responses:

~~~bash
# Illustrative hostname; never run against out-of-scope domains.
curl --connect-timeout 2 --max-time 5 \
  --silent --show-error --output /dev/null \
  --write-out 'connect=%{time_connect} total=%{time_total} http=%{http_code}\n' \
  https://app.example.test/health
~~~

**app.example.test** is a documentation name. Never pass **curl -k/--insecure** to skip certificate validation when the test aims to verify end-to-end TLS. `curl` primarily observes connection/app status and **does not identify which NACL rule blocked a packet**.

### Step 6 — Record the evidence report

~~~text
Test ID:            NACL-LAB-01
Environment:        lab/staging, owner
Date/timezone:      timestamp
Cloud/provider:     provider and resource type
Network path:       source, destination, subnet, route, NAT/LB
Source IP:port:     observed or hypothetical
Destination IP:port: observed or hypothetical
Protocol/family:    TCP/UDP/ICMP, IPv4/IPv6
Direction:          INBOUND/OUTBOUND per boundary
NACL association:   subnet -> actual NACL ID
First matched rule: rule number and action
SG/host policy:     relevant approved policy
Expected:           ALLOW or DENY
Observed:           flow/application evidence if actually tested
Verdict:            PASS/FAIL/INCONCLUSIVE
Evidence owner:     ticket/log references (no secrets)
~~~

**INCONCLUSIVE** is the accurate verdict when post-NAT source IP, packet path, rule association, or flow log state cannot be confirmed. Never claim "secure" solely because unauthorized traffic wasn't seen.

## 29. NACL and stateless filtering test matrix

This matrix verifies **valid service delivery alongside blocking unauthorized access**. Tests altering routes, blocking traffic, inducing failovers, or generating load must run in a lab or under an approved change window. Never spoof source IPs outside a lab.

| Test ID | Scenario | Expected outcome |
|---|---|---|
| **NACL-01** | Valid client subnet calls App TCP/8443 | App inbound and valid outbound response succeed |
| **NACL-02** | Unapproved client source calls App TCP/8443 | Blocked at exact boundary per policy |
| **NACL-03** | Valid client calls unapproved App admin port | DENY even when network route exists |
| **NACL-04** | App calls DB TCP/5432 | Forward and return packets permitted; DB auth separate |
| **NACL-05** | Client directly calls DB TCP/5432 | DENY; cannot bypass App |
| **NACL-06** | App receives response on destination ephemeral port | App INBOUND rule matches DB CIDR/client ephemeral range |
| **NACL-07** | Client receives response from App | Client INBOUND matches ephemeral range where NACL applies |
| **NACL-08** | Outbound rule opens service port only instead of ephemeral | Return-path flaw caught before production |
| **NACL-09** | Higher-priority DENY shadows ALLOW | First-match decides accurately and shadowing lint flags it |
| **NACL-10** | Over-broad ALLOW shadows DENY | Policy lint catches excessive permission scope |
| **NACL-11** | Higher-numbered rule added beneath broad deny | Traffic stays DENY; reviewer is not misled |
| **NACL-12** | DNS UDP/53 to approved resolver | Query and response succeed along real path |
| **NACL-13** | DNS TCP/53 when application requires it | Not inadvertently blocked |
| **NACL-14** | DNS to off-policy resolver | Rejected if design requires and boundary supports filtering |
| **NACL-15** | Large HTTPS payload over VPN/overlay | No PMTUD failure from blocking required feedback |
| **NACL-16** | IPv6 address/AAAA on dual-stack service | IPv6 routes and NACLs/SGs tested separately |
| **NACL-17** | IPv6 to unapproved management service | DENY per matching policy |
| **NACL-18** | Traffic via NAT gateway or SNAT proxy | Rules match actual observed source/destination at boundary |
| **NACL-19** | Health check from LB to backend | Target health and policy satisfy design |
| **NACL-20** | Backup LB/region receives traffic | Standby subnet NACL/SG matches policy intent |
| **NACL-21** | VPN peer/route failover drill | Valid flows recover; NACL does not widen permissions |
| **NACL-22** | Peered VPC/transit routes to other zones | Only authorized routes pass; no route leaks |
| **NACL-23** | Two workloads in the same subnet | Do not rely solely on NACL for microsegmentation |
| **NACL-24** | SG blocks flow even though NACL allows | Triage identifies exact denial layer |
| **NACL-25** | NACL blocks flow even though SG allows | Triage identifies exact direction/port/rule |
| **NACL-26** | Valid TLS connection yet app returns 403 | Do not treat NACL as business authorization |
| **NACL-27** | Flow Logs REJECT on an interface | Check SG/NACL and rules along path rather than assuming NACL |
| **NACL-28** | Rule edit via IaC in staging | Rule diff, priorities, CIDRs, associations match design |
| **NACL-29** | Temporary permission expires | Reviewed/revoked per change and regression tested |
| **NACL-30** | Collector/flow logs missing data | Status UNKNOWN/INCONCLUSIVE; do not assume zero traffic |
| **NACL-31** | Application uses unlisted port | Do not blindly widen rules; require owner review |
| **NACL-32** | End-to-end API after NACL edit | Authentication, TLS, responses, latency, and negative tests pass |

### Evaluation criteria

- **PASS:** tested behavior is evidenced across exact path, subnet/rule, and expected app outcome.
- **FAIL:** clear evidence shows a valid flow blocked or an unauthorized flow allowed.
- **INCONCLUSIVE:** missing post-NAT source/destination, wrong probe location, insufficient logs, or unverified routes.
- **NOT_APPLICABLE:** feature absent in real architecture, e.g., IPv6 not deployed.

A **successful DENY** is a positive security result when blocking **unauthorized flows**; a **successful ALLOW** is positive only when the flow is strictly required and downstream authentication/authorization layers remain intact.

## 30. Common misconceptions and errors

| Misconception | Why it is wrong/incomplete | Proper approach |
|---|---|---|
| "Having an inbound rule for the service suffices" | Stateless filters do not auto-allow responses | Map request/response 5-tuples |
| "Response port is also 8443" | Server source is 8443; client destination is ephemeral | Rule matches destination port of actual packet |
| "Ephemeral ports are always 49152–65535" | Ranges vary by OS/NAT/config | Verify generating source and failover path |
| "NACL remembers TCP SYN/ACK" | AWS NACLs are stateless | Stateful SG/host firewall continues session tracking |
| "NACL allow guarantees app is reachable" | Routes/SGs/TLS/DNS/apps can still fail | Inspect layer by layer |
| "Having a specific ALLOW in the list means permitted" | May be shadowed by an earlier DENY | Trace first-match by rule number |
| "Lower-priority ALLOW overrides higher-priority DENY" | False under AWS first-match NACLs | Order rules by policy and test |
| "Default NACL always denies" | Default VPC NACLs start allowing all per AWS model | Inspect real rules and posture |
| "New custom NACL always passes traffic" | Typically starts with zero allow rules | Read effective rules before associating |
| "Azure NSG is stateless like AWS NACL" | Azure NSGs handle stateful flows | Design per provider semantics |
| "Google VPC firewall needs NACL-style ephemeral return rules" | Google VPC firewall rules behave statefully | Do not copy AWS NACL model |
| "Security group and NACL are two names for one object" | Scopes, rules, and state differ | Use defense-in-depth with exact owners |
| "Same-subnet traffic is segmented by NACL" | Boundary NACLs may skip intra-subnet east–west | Use SG/CNI/host/identity policies |
| "NACL replaces WAF or IAM" | Cannot inspect JWT/API payloads or user identity | Enforce dedicated authn and authz |
| "Source CIDR is unspoofable identity" | NAT/proxies, IP churn, and threat model | Use mTLS/IAM and platform anti-spoofing |
| "Blocking all ICMP is more secure" | Can break PMTUD, especially on IPv6 | Filter selectively; check needed ICMP |
| "Open UDP/53 only because DNS never uses TCP" | DNS can use TCP/53 and other transports | Verify actual resolver/app behavior |
| "IPv4 rules also block IPv6" | Address families are governed separately | Test IPv4 and IPv6 separately |
| "Flow log REJECT points to one exact NACL rule" | REJECT rarely gives rule ID or separates SG vs. NACL | Correlate logs with effective policies |
| "No flow log means zero packets" | Missing source, window, or coverage | Check collection status and path |
| "One probe in one AZ represents the whole cloud" | Subnet NACLs/routes/SGs can vary by zone | Test active and standby paths |
| "Opening `0.0.0.0/0` fixes all connectivity errors" | Widens permissions while root bug may persist | Triage from DNS/routes to NACLs and app |
| "Editing a NACL affects nothing else" | One NACL can attach to multiple subnets/workloads | Check associations and blast radius |
| "IaC validate PASS means network is secure" | Valid syntax proves neither intent nor live behavior | Run positive/negative runtime tests |
| "VPN tunnel UP means all NACLs are right" | NACLs and SGs can still drop packets | Test return paths end-to-end |
| "NACL stops volumetric DDoS alone" | Cannot protect upstream links/layers | Use provider anti-DDoS and layered defenses |

## 31. Self-check questions

1. What does **stateless** mean, and how does it differ from **stateful connection tracking**?
2. What is the 5-tuple of a TCP packet from **10.10.10.25:53000** to **10.20.20.10:8443**, and what is the 5-tuple of its response?
3. Why does the App subnet need an **outbound destination ephemeral port** rule even when inbound 8443 is permitted?
4. If the Client subnet uses a custom default-deny NACL, which additional rules are needed?
5. What are AWS NACL's traits regarding **subnet association, rule priority, allow/deny, and return traffic**?
6. Why can rule **80 DENY 10.0.0.0/8** neutralize rule **100 ALLOW 10.10.10.0/24**?
7. In the App–DB example, why might **App INBOUND ephemeral from DB** be needed even though App initiates outbound 5432 to DB?
8. If App and DB reside in the same subnet, does a NACL remain a reliable segmentation boundary between them?
9. Why is there no single universal ephemeral port range across all OSes and NATs?
10. For DNS UDP/53, how do the request and response destination ports differ at the App subnet?
11. When using a cloud-managed DNS resolver, why should you not assume a NACL filters all DNS queries?
12. How do PMTUD and ICMP/ICMPv6 relate to "small pings work, large HTTPS uploads time out"?
13. Why does IPv6 require separate CIDRs, routes, and ACLs/SGs when dual-stack is enabled?
14. Which source IP does a NACL see on a connection traversing **SNAT or a load balancer**?
15. Does a WAF/CDN accepting an HTTP request prove App/DB NACLs allow the right internal flow?
16. How does a NACL differ from an AWS Security Group, Azure NSG, and Google Cloud VPC firewall?
17. Why can a Network ACL not control access to **another tenant's items** over an HTTPS API?
18. When a VPN tunnel is UP yet an API times out, which layers must be checked before editing NACLs?
19. Is a Flow Log **REJECT** record enough to claim NACL rule 110 caused the failure?
20. Which policy-as-code checks detect **shadowed rules and overly broad ALLOWs**?
21. When modifying a NACL attached to a subnet shared by multiple services, how should blast radius be assessed?
22. What is the difference between a **positive test** and a **negative test** for NACLs?
23. When App calls DB over TCP/5432, why are bidirectional NACL rules insufficient to prove the DB session is secure?
24. Which metrics confirm a NACL edit did not degrade **DNS, health checks, TLS, and applications**?
25. Why does a NACL not replace provider anti-DDoS or API-tier rate limiting?
26. If NACL policy looks right on paper yet flow logs are empty, should you conclude PASS, FAIL, or INCONCLUSIVE, and what additional data is needed?
27. Design a NACL matrix for an app subnet calling **two TCP services and one DNS resolver**, including reply traffic.
28. When migrating from Azure NSGs to AWS NACLs, which three assumptions must be re-evaluated?

## 32. Key takeaways

**Stateless Network ACLs decide per packet and per direction without remembering connection state.** In the AWS VPC NACL model, traffic entering and leaving a subnet is checked against **separate, ascending-numbered, first-match rule lists**, falling through to default deny if unmatched. For a TCP/UDP connection to work, account for **source/destination, protocol, service port, ephemeral return port, CIDR, subnet association, and actual path**. An inbound ALLOW on an application port **does not replace an outbound ALLOW for responses**.

NACLs are **one layer in defense-in-depth**, combined with **routing, stateful SGs/firewalls, NAT, VPN, TLS/mTLS, IAM, WAF/IDS/IPS, and application authorization**. Never treat source CIDRs as strong identity, never project AWS semantics blindly onto Azure/Google Cloud, and never overlook **DNS, UDP, IPv4/IPv6, ICMP/PMTUD, LB health checks, peering/transit, and HA paths**. In bidirectional networking, response packets carrying a **different destination port than request packets** are a classic source of errors.

Safe operations rest on **flow inventories, ordered rule analysis, IaC/policy-as-code, ownership/change control, drift detection, properly interpreted flow logs, positive/negative tests, runbooks, and rollbacks**. Never close an incident simply because a valid request started working: prove that **authorized traffic works along the right path, unauthorized traffic remains blocked**, and downstream authentication/observability layers are never bypassed.
