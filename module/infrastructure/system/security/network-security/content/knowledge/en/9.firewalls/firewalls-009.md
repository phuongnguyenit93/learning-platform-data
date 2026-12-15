# NAT and its impact on firewall policies

**Network Address Translation (NAT)** is a mechanism where a network device modifies the source or destination IP address of packets as they pass through a processing point. In some forms of NAT, the device also translates **TCP/UDP ports** so multiple flows can share a single IP address. NAT commonly appears at perimeter firewalls, routers, VPN gateways, load balancers, cloud Internet egress gateways, and networks handling overlapping addresses.

NAT directly affects **firewall policy**: at the point where a rule is evaluated, the device may see **pre-translation (pre-NAT)** or **post-translation (post-NAT)** addresses, depending on the platform and processing stage. Without clarifying this, engineers easily write rules against the wrong address object, grant overly broad permissions, or accidentally block legitimate flows.

In the **Firewall** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson places NAT within a defense-in-depth architecture: network segmentation, network ACLs, VPNs, IDS/IPS, connection authentication, DNS, cloud infrastructure, and monitoring. NAT aids connectivity and address-space management; **NAT itself is not an authentication, encryption, or firewall substitute**.

## 1. Learning objectives

After completing this lesson, you will be able to:

1. Explain SNAT, DNAT, PAT/NAPT, static/dynamic NAT, hairpin NAT, and the purpose of each.
2. Trace the **source IP, source port, destination IP, destination port, and protocol** tuple before and after translation.
3. Analyze how NAT interacts with routing, stateful firewalls, stateless ACLs, and return flows.
4. Determine whether policy must reference **original or translated addresses**, based on the enforcement point and platform documentation.
5. Evaluate risks of port forwarding, shared NAT, VPNs with overlapping addresses, logs lacking attribution, cloud NAT, and IPv6.
6. Design flow matrices, positive/negative test suites, troubleshooting workflows, and NAT change controls.

## 2. What does NAT change inside a packet?

### 2.1. Addresses, ports, and the 5-tuple

A TCP or UDP flow is commonly described using a **5-tuple**:

~~~text
(Source IP, Source port, Destination IP, Destination port, Protocol)
~~~

For example, an internal application server calls an HTTPS service:

~~~text
Before NAT:
(10.20.10.25, 52340, 192.0.2.80, 443, TCP)

After SNAT/PAT:
(203.0.113.20, 40001, 192.0.2.80, 443, TCP)
~~~

Addresses `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` in this lesson belong to ranges **reserved for documentation and examples (TEST-NET)**. They are not production Internet addresses assigned to an organization; use them only in diagrams or isolated labs.

In this example, the firewall replaces private source IP `10.20.10.25` with representative address `203.0.113.20` and source port `52340` with `40001`. The external server sees source **203.0.113.20:40001**. When replies return to that translated address/port, the NAT device looks up the mapping to deliver packets back to **10.20.10.25:52340**.

IP translation must update relevant packet header fields (and checksums as required). **NAT does not inherently parse application payloads**; protocols embedding IP addresses/ports inside payloads may need specialized helpers or fail if the device alters headers only.

### 2.2. NAT mappings and state tables

Many systems store NAT mappings in a **translation table** or connection tracking mechanism. Example:

| Field | Pre-NAT value | External post-NAT value |
| --- | --- | --- |
| Client/source | 10.20.10.25 | 203.0.113.20 |
| Source port | 52340 | 40001 |
| Server/destination | 192.0.2.80 | 192.0.2.80 |
| Destination port | 443/TCP | 443/TCP |
| Return mapping | 203.0.113.20:40001 | Forward replies back to 10.20.10.25:52340 |

The device can reuse one external IP for many internal hosts by assigning distinct external source ports. **You cannot attribute traffic to a user from a single external IP alone** when multiple hosts share NAT; you also need timestamps, protocol, translated ports, and mapping logs.

Do not equate the **NAT table** with the **firewall session table**: on many devices they are tightly linked, yet NAT translation and security-policy authorization are two separate functions. A translation mapping can exist while a specific flow is still blocked by policy.

### 2.3. Default ports and visibility limits

NAT can translate **TCP/UDP ports**, but does not convert TCP into UDP or vice versa. HTTP/3 runs on QUIC over UDP, so NAT/ACLs handling only TCP/443 will not cover HTTP/3 over **UDP/443**. Protocols without TCP/UDP port concepts, such as ICMP, are mapped and tracked differently depending on the device.

When NAT shares addresses and ports, it depends on finite resources such as available mappings and session lifetimes. **Source port exhaustion, full session tables, or overly short UDP timeouts** can break connections even when DNS, routing, and allow rules are all correct.

## 3. Common NAT types

| NAT type | What changes | Typical purpose | Policy considerations |
| --- | --- | --- | --- |
| **SNAT** (Source NAT) | Source address, optionally source port | Internal clients reach the Internet; hides internal IP layout | External side sees SNATed IP; logs need correlation back to source |
| **DNAT** (Destination NAT) | Destination address, optionally destination port | Publishes internal services on a public IP/port | Original and backend targets differ; rules match one or the other by platform |
| **PAT/NAPT** | Combines IP and port translation, especially for shared external IPs | Conserves IPv4, shares egress IP | Port mapping, connection limits, timeouts, attribution |
| **Static NAT** | Fixed 1:1 mapping between addresses/endpoints | Services needing stable address bindings | Static mapping does not automatically allow packets |
| **Dynamic NAT** | Allocates mappings from an IP pool on demand | Multiple clients share a pool of external IPs | Changing mappings, pool management, and logging |
| **Twice NAT / policy NAT** | Translates both source and destination conditionally | VPNs, overlapping IPs, multi-tenant setups | Very easy to confuse addresses seen at each hop |
| **Hairpin / NAT loopback** | Internal client accesses public IP and loops back to internal server | Same hostname works internally and externally | Hairpin path, extra SNAT, asymmetric replies |
| **NAT64** | Translates between IPv6 and IPv4 packets/addresses per spec | IPv6-only clients access IPv4 services | Pair with DNS64 or discovery where needed; policies must span both families |

**Port forwarding** is a DNAT case (often with port translation), e.g., public IP port 443 pointing to private IP port 8443. **Masquerading** usually refers to SNAT using the outbound interface's IP, handy when the external IP may change.

### 3.1. SNAT: translating source for outbound connections

~~~mermaid
sequenceDiagram
    participant A as App 10.20.10.25
    participant F as Firewall / SNAT
    participant S as Server 192.0.2.80
    A->>F: TCP 10.20.10.25:52340 -> 192.0.2.80:443
    Note over F: SNAT/PAT source to 203.0.113.20:40001
    F->>S: TCP 203.0.113.20:40001 -> 192.0.2.80:443
    S-->>F: TCP 192.0.2.80:443 -> 203.0.113.20:40001
    Note over F: Look up NAT mapping and session state
    F-->>A: TCP 192.0.2.80:443 -> 10.20.10.25:52340
~~~

The server typically sees the SNATed source IP. If a partner's access policy uses an **IP allowlist**, verify the actual egress IP and plan for IP changes across failover routes/devices. Still, an allowlisted source IP never proves user or application identity: many workloads may share one NAT IP.

### 3.2. DNAT: publishing an internal service

Suppose an organization has:

- Public service address: **203.0.113.10:443/TCP**.
- Reverse proxy in DMZ: **10.30.20.10:8443/TCP**.
- Only approved partners from **198.51.100.0/24** are authorized under contract.

~~~text
Before DNAT at firewall:
198.51.100.25:54000 -> 203.0.113.10:443 TCP

After DNAT forwarding to reverse proxy:
198.51.100.25:54000 -> 10.30.20.10:8443 TCP

Return path through same NAT path:
10.30.20.10:8443 -> 198.51.100.25:54000

External reply after reverse translation:
203.0.113.10:443 -> 198.51.100.25:54000
~~~

~~~mermaid
flowchart LR
    C["Partner\n198.51.100.25"] -->|"TCP to 203.0.113.10:443"| F["Firewall\nDNAT + security policy"]
    F -->|"TCP to 10.30.20.10:8443"| P["DMZ reverse proxy"]
    P -->|"TLS and app per config"| A["Internal API"]
~~~

**Important:** DNAT only changes the target IP/port. It does not ensure requests are authorized or authenticated. You need **firewall rules restricting sources**, valid TLS/certificates, API authentication/authorization, and protection between the proxy and backend.

### 3.3. Hairpin NAT and accessing via a shared hostname

Internal users may enter the same public URL used by external clients. If internal DNS also returns the public IP, packets travel to the firewall and **DNAT loops back to an internal server**. Some designs require additional **SNAT on the hairpin leg** so replies return through the NAT device; otherwise, the server might reply directly to the client and break the session.

Instead of enabling hairpin everywhere by default, consider **split-horizon DNS** so internal clients receive internal IPs. Which option fits best depends on TLS hostnames, routing, policy enforcement points, logging, and unified URL requirements; test both internal and external users.

## 4. Where does NAT impact firewall policy?

### 4.1. Difference between original and translated addresses

A device may perform multiple stages: receive packet, identify zone/interface, look up route, find NAT mapping, evaluate security policy, rewrite addresses, create connection state, and forward. **Exact ordering depends on platform, NAT type, connection direction, and config mode.**

Consequently, there is no universal answer across all firewalls that "ACLs always use pre-NAT addresses" or "policies always use post-NAT IPs." You must know:

1. **Where rules execute:** ingress interface, egress interface, host, subnet, VM, container, or cloud firewall.
2. **Which fields rules match:** original source/destination or translated source/destination; original port or new port.
3. **Whether NAT and security policy are independent:** some appliances require defining both NAT rules and access rules; some cloud services manage NAT at a separate network layer.
4. **Whether inspection is stateful:** are replies bound to sessions and NAT mappings, or do stateless ACLs need explicit return rules?
5. **Whether paths are symmetric:** does return traffic traverse the exact device holding the mapping and state?

### 4.2. Same requirement, two policy representations

In the DNAT example above, business intent is: **only partner 198.51.100.0/24 may access the reverse proxy via public service TCP/443**.

| Attribute | Pre-DNAT | Post-DNAT |
| --- | --- | --- |
| Source | 198.51.100.25 | 198.51.100.25 absent extra SNAT |
| Destination | 203.0.113.10 | 10.30.20.10 |
| Destination port | TCP/443 | TCP/8443 |
| Vantage point | Internet side pre-translation | DMZ side post-translation |

Two illustrative policy expressions:

~~~text
Expression A - enforcement point evaluates original fields:
ALLOW source=198.51.100.0/24
      destination=203.0.113.10/32
      tcp destination_port=443

Expression B - enforcement point evaluates translated fields:
ALLOW source=198.51.100.0/24
      destination=10.30.20.10/32
      tcp destination_port=8443
~~~

**Choosing A or B must follow platform documentation and empirical testing.** These are packet-match descriptions, not vendor commands to copy verbatim. Real deployments must also add direction, zones, IPv4/IPv6, applications, and state.

### 4.3. NAT does not automatically permit traffic

Distinguish three functions:

| Component | Question it answers | What it does not guarantee |
| --- | --- | --- |
| NAT | To which address/port are packets translated? | Does not grant user or app permissions |
| Routing | Across which path/next hop will packets travel? | Does not authorize connections by policy |
| Firewall/ACL | May the packet or session cross the protected point? | Does not replace app authentication/authorization |

A DNAT pointing to a database **does not mean** the database is exposed if firewall policy still blocks it; conversely, DNAT plus a broad ALLOW without app authorization can expose the service. Never treat non-routable private IP addresses as sufficient protection once a translation mapping points to them.

### 4.4. Stateful firewalls vs. stateless ACLs

On a **stateful** firewall, a valid connection typically creates session state. Matching replies can pass and undergo reverse NAT translation per the mapping. If replies take another path or the mapping expires, the session can fail.

On **stateless ACLs**, each direction may require explicit rules: initiating and return packets swap IPs/ports from each enforcement point's perspective. For instance, an HTTPS server replies from **source port 443** to the client's **destination ephemeral port**; with PAT, the externally visible port may differ from the client's original port.

Do not assume a stateless rule "allowing all high ports" is always required or safe. Identify **actual ephemeral port ranges, direction, and filter points**, then write the narrowest rules possible or use stateful filtering.

## 5. Designing NAT and security policies around business flows

Before creating NAT rules, build a matrix of **permitted session initiations**. Illustrative architecture:

| Component | Address / zone | Role |
| --- | --- | --- |
| External partner | 198.51.100.0/24 (illustrative) | Calls API over HTTPS |
| Public service IP | 203.0.113.10 | Entry address, DNATed to DMZ |
| Reverse proxy | 10.30.20.10 | Terminates TLS in DMZ and calls backend |
| App API | 10.30.30.10 | Business processing |
| Database | 10.30.40.10 | Internal data store |
| Egress NAT | 203.0.113.20 | Representative source IP for outbound Internet traffic |
| External update service | 192.0.2.80 | Illustrative HTTPS test target |

### 5.1. Flow and enforcement matrix

| ID | Actual source → destination | Protocol/port | NAT | Desired security policy |
| --- | --- | --- | --- | --- |
| F01 | Partner → Public service IP | TCP/443 | DNAT → Proxy:8443 | **ALLOW** from approved partner; deny other sources |
| F02 | Reverse proxy → App API | TCP/8443 | Not required | **ALLOW** proxy only |
| F03 | App API → Database | TCP/5432 | Not required | **ALLOW** from authorized App API |
| F04 | App API → update service | TCP/443 | SNAT/PAT → egress IP | **ALLOW** specific target/need |
| F05 | Partner → Database | Any | Do not publish DB | **DENY** |
| F06 | Internet → proxy admin port | SSH/RDP or other | Do not publish | **DENY**; manage only via authenticated zone |
| F07 | App API → arbitrary Internet | Any | May SNAT if exiting | **Default DENY** |

This is a **connection-intent** table, not the complete rule set of one device. With bidirectional stateless filtering, add return-traffic analysis; if a NAT gateway sits between two zones, convert source/destination addresses to the **exact perspective** of the gateway and downstream firewalls.

### 5.2. Vendor-neutral policy representation

The example below is **pseudo-YAML for review**, not a vendor deployment format:

~~~yaml
network_intent:
  - id: publish-partner-api
    original_flow:
      source: 198.51.100.0/24
      destination: 203.0.113.10/32
      protocol: tcp
      destination_port: 443
    translation:
      type: dnat
      new_destination: 10.30.20.10/32
      new_destination_port: 8443
    security:
      action: allow
      default_for_other_sources: deny
      identity_and_tls_checks: required_at_application
    owner: partner-integration

  - id: api-approved-egress
    original_flow:
      source: 10.30.30.10/32
      destination: 192.0.2.80/32
      protocol: tcp
      destination_port: 443
    translation:
      type: snat_pat
      public_source: 203.0.113.20/32
    security:
      action: allow
      other_egress: deny_by_default
    owner: api-operations
~~~

In live environments, partner endpoints may change IPs; allowlist or identity management must account for address updates, DNS, CDNs, and mTLS requirements. Checking partner IPs alone never substitutes for application authentication.

### 5.3. Rule order and mismatch risks

Firewalls can have complex rule ordering, NAT rule priorities, and conditions. Two common mistakes:

1. An overly broad NAT rule catches all sources/destinations ahead of a service-specific rule, translating traffic unintentionally.
2. An **ALLOW ANY** security rule precedes a targeted DENY rule on a first-match platform, nullifying the block.

Illustrative example:

~~~text
Intent:
Allow only 198.51.100.0/24 -> 203.0.113.10 TCP/443.

Over-privileged error:
ALLOW ANY -> ANY TCP/443

Aligned with intent:
ALLOW source=198.51.100.0/24
      destination=service-mapped-by-DNAT
      tcp=443-original-or-8443-translated-according-to-platform
DENY unauthorized sources to the service
~~~

Never assume scope solely from firewall object names: objects may aggregate multiple subnets/IPs, or addresses matched at that stage may be original or translated. Audit the **effective policy**, rule ordering, and live session data.

## 6. NAT combined with defense-in-depth layers

### 6.1. NAT and network segmentation

Segmentation typically uses subnets/VLANs, zones, firewalls, or workload policies to block unauthorized access. NAT does not erase those boundaries, yet it can **obscure source origins or alter observed destinations** at certain points.

For example, all workloads in an application zone share one SNAT egress IP. A partner network's firewall sees only that public IP and cannot identify which workload initiated a connection from the IP alone. You need egress policy in the app zone and NAT translation logs at the translating device.

Conversely, DNAT publishing a DMZ server creates a boundary-crossing path. If firewall rules permit any source instead of authorized peers, segmentation widens. **NAT rules and security rules must be reviewed together as a single reachability change.**

### 6.2. NAT and VPNs with overlapping addresses

When two organizations both use **10.0.0.0/8** or overlapping subnets, a site-to-site VPN may fail to route cleanly to partner IPs. One approach uses **policy NAT / twice NAT** to map each side onto non-overlapping ranges **within the VPN link scope**.

Hypothetical example:

~~~text
Company A: real server 10.10.1.20
Address A advertises/represents to B: 172.20.1.20

Company B: real server 10.10.1.20
Address B advertises/represents to A: 172.21.1.20

Applications at A access the partner at 172.21.1.20.
Gateways apply matching address translation per traffic direction.
~~~

Here `172.20.0.0/16` and `172.21.0.0/16` are assumed unused by connected networks; **verify in practice** before choosing ranges. Design also depends on routing, VPN traffic selectors/encryption domains, firewall policies, DNS, and NAT vs. IPsec processing order. Never apply one fixed translation recipe across every firewall or VPN.

NAT resolves IP collisions at the cost of extra complexity in logging, debugging, and peer attribution. If renumbering is feasible to eliminate overlaps, that can be cleaner operationally.

### 6.3. NAT, TLS, HTTP, and reverse proxies

Network/transport-layer NAT **does not terminate TLS**. When DNAT forwards TCP/443 to a TLS server, the handshake and certificates still run at the server or proxy terminating TLS. Changing destination IP/port does not rewrite requested hostnames inside TLS/HTTP.

A reverse proxy can **terminate TLS and open a new connection** to the backend, so the backend typically sees the proxy's IP as source—this **differs** from pure SNAT even when both appear together. Forwarded headers such as **X-Forwarded-For** or **Forwarded** are trustworthy only when set by a trusted proxy chain that strips/normalizes client-supplied headers. They never prove identity in place of tokens, mTLS, or authorization.

Translating ports **443 → 8443** still lets the backend speak HTTPS on 8443; port numbers do not automatically dictate whether traffic is encrypted. Configure TLS and verify end-to-end paths from client to termination point.

### 6.4. NAT, DNS, and domain-based access

A public service may resolve to a DNAT IP externally, while internal users receive private IPs via split-horizon DNS. DNS changes, TTLs, caching, and A/AAAA records can steer connections over **a different NAT path** or bypass NAT altogether.

Testing a firewall change only by raw IP can miss hostname, certificate SAN, or DNS issues. When verifying, check:

- Service IPs returned by DNS to **external clients** and **internal clients**.
- Hairpin placement/direction and matching rules if internal clients use the public IP.
- Whether IPv4 and IPv6 endpoints have equal protection.
- DNS query logging as needed, restricting viewer permissions and retention to mitigate privacy risks.

### 6.5. NAT with IDS/IPS and flow logs

Many IDS/IPS sensors and logging tools see **only one side of translation**. Pre-SNAT sensors see original client IPs; post-SNAT sensors see public IPs. Pre-DNAT sensors see public targets; post-DNAT sensors see internal targets.

Correlating events requires accurate observation points, timestamps, protocols, ports, and NAT mappings. If a monitoring system aggregates multiple sensors without normalizing pre/post addresses, duplicate alerts or misattributed source hosts can result. Avoid capturing excessive payloads, tokens, or sensitive data in logs/PCAPs.

## 7. NAT in cloud platforms and modern environments

### 7.1. NAT gateways for outbound Internet flows

Many clouds offer **managed NAT gateways** so private-subnet workloads can initiate outbound connections without public IPs. Typically, a NAT gateway handles source translation and replies for matching sessions—it is **not a general gateway for publishing internal services to the Internet**.

Having a NAT gateway **does not create safe egress access**: security groups, network ACLs, route tables, cloud firewalls, app policies, and service conditions still dictate allowed flows. Verify each provider's behavior regarding protocols, connection limits, SNAT ports, egress IPs, availability, and logging.

### 7.2. Distinguishing policies across cloud layers

| Policy point | What to inspect | Common mistake |
| --- | --- | --- |
| Subnet network ACL | Inbound/outbound direction, IP/port at point, stateless/stateful | Opening outbound and forgetting return path |
| Workload security group / NIC rule | Allowed sources/destinations and services per vendor semantics | Assuming NAT gateway grants connectivity permissions |
| NAT gateway / egress gateway | Source mapping, egress IP, timeouts, session limits | Sharing egress IP without port/time logs for attribution |
| Cloud firewall | Rules, NAT rules, routes, zones, evaluation order | Confusing pre-NAT and post-NAT IPs |
| Load balancer / proxy | TLS termination point, backend-observed source IP, health checks | Confusing new proxy connections with client NAT flows |
| Container / Kubernetes policy | Pod/namespace/labels, ingress/egress, CNI enforcement | Assuming pod policy governs all traffic crossing cloud NAT |

For instance, **AWS VPC Network ACLs** are stateless at the subnet boundary, whereas **AWS Security Groups** are stateful and resource-attached. **Azure NSGs**, **Google Cloud VPC firewalls**, and **Kubernetes NetworkPolicies** each have distinct semantics. Never copy a policy/NAT example from one platform to another without re-verifying enforcement points, visible addresses, and return handling.

### 7.3. Containers and service discovery

In Kubernetes or overlay networks, layers like **Service VIPs, kube-proxy/eBPF, CNIs, ingress gateways, and cloud load balancers** redirect and translate traffic. Pod IPs churn across container lifecycles, whereas Service IPs or identities/labels remain more stable.

Security rules at different checkpoints may see Service IPs or actual endpoint Pod IPs depending on the datapath and translation stage. Understand the **effective datapath** rather than assuming every policy inspects pre-NAT Service IPs or post-NAT Pod IPs. With network policies, configure both source pod egress and target pod ingress when both sides are isolated.

## 8. IPv6 and NAT: common sources of confusion

IPv6 provides vast address space; many IPv6 networks deploy **global routing with stateful firewalls** without IPv4-style address-sharing NAT44. **Not using NAT does not mean IPv6 hosts are open to inbound Internet connections**: firewalls still enforce default deny inbound.

| Mechanism | Purpose | Notes |
| --- | --- | --- |
| IPv4 NAT44/PAT | IPv4-to-IPv4 translation, often sharing public IPs | Source/port logs, mapping exhaustion, DNAT, and state |
| IPv6 routing + firewall | Direct routed IPv6 connectivity governed by policy | Must filter IPv6 explicitly; IPv4 rules do not cover IPv6 |
| NPTv6 | Translates IPv6 **prefixes** per specification | Not port-multiplexed NAT44/PAT |
| NAT66 | Translates IPv6-to-IPv6 addresses | Carefully weigh need, complexity, and end-to-end impact |
| NAT64 (often with DNS64) | IPv6-only clients access IPv4 services | Check translation, DNS64 if used, embedded-IP apps, and dual-family policy |

A hostname with both **A (IPv4)** and **AAAA (IPv6)** records can send clients over **different paths**. Tightening IPv4 DNAT/port forwarding while forgetting IPv6 can leave services unexpectedly reachable. Audit both address families and both TCP/UDP as needed.

In IPv6, **ICMPv6** handles critical functions such as Neighbor Discovery and MTU notifications; never block all ICMPv6 indiscriminately when writing policies.

## 9. Security risk analysis when combining NAT and firewalls

### 9.1. NAT is not a firewall

RFC 1918 private addresses are not publicly routed on the Internet, and SNAT prevents ordinary unsolicited inbound connections to internal hosts. However, that is **not authentication or authorization**:

- If a firewall rule is overly broad or DNAT publishes a service, external actors can connect per policy.
- If an internal host initiates a malicious outbound connection, SNAT happily forwards it when egress policy allows.
- If a service has app-layer vulnerabilities or stolen tokens, NAT does not stop abuse over a permitted connection.
- Intra-segment traffic often never traverses the edge NAT gateway; hiding internal IPs from the Internet does not shrink internal lateral movement surface.

Combine **default deny, purposeful allowlists, segmentation, connection authentication, TLS, app authorization, monitoring, and egress control**.

### 9.2. Port forwarding expands attack surface

A DNAT from an external IP to an internal server **opens a new access path** when security policy allows it. Evaluate:

1. Must the service truly be public, or can a VPN/ZTNA or hardened reverse proxy be used?
2. Is the DNAT target in a DMZ, or does it reach straight into the data zone?
3. Are allowed sources limited to exact partners or business needs?
4. Does the service enforce TLS, valid certificates, authentication/authorization, rate limiting, and monitoring?
5. Does the rule have an owner, justification, expiration/review cycle, and decommissioning process?

Never enable **UPnP or uncontrolled automatic port-opening** on sensitive networks. If dynamic mappings are required, restrict mapping privileges, monitor usage, and bind strict security policies.

### 9.3. Shared NAT IPs complicate attribution

Suppose two internal clients share `203.0.113.20` as their external source IP:

~~~text
10.20.10.25:52340 -> 203.0.113.20:40001 -> 192.0.2.80:443 TCP
10.20.10.26:52340 -> 203.0.113.20:40002 -> 192.0.2.80:443 TCP
~~~

The external server sees both sessions arriving from **203.0.113.20**. A log with only the public IP—lacking **post-NAT source port, protocol, destination, and timestamp**—cannot separate these two sessions. Under CGNAT or multi-layer NAT, correlating multiple translation tables may be necessary.

Investigative NAT logs should record fields per policy and governance:

| Field | Significance |
| --- | --- |
| Start/end timestamps and timezone | Correlates events across systems; clock synchronization is essential |
| Protocol | Distinguishes TCP, UDP, and other protocols |
| Original source IP:port | Identifies endpoint pre-translation |
| Translated source IP:port | Matches against external system logs |
| Original/translated destination | Critical with DNAT or twice NAT |
| Rule/policy, device, interface/zone | Explains where and why translation occurred |
| Session/flow identifier if available | Correlates cross-system events and handles reuse |

Protect **log read/export privileges**, clock accuracy, and retention periods. Connection logs can be sensitive depending on context; never collect payloads or credentials merely for NAT attribution.

### 9.4. Availability risk from mapping exhaustion

NAT gateways have finite capacity. An application opening high volumes of connections to the same target without connection reuse or with mismatched timeouts can trigger **SNAT port exhaustion**. Symptoms include intermittent outbound successes/timeouts, surging sessions, connect failures, or mapping allocation failures.

Mitigations:

- Use connection pooling/keep-alive properly where protocols support it.
- Monitor active mappings, available ports, per-target connections, retransmissions, and timeouts.
- Check platform limits, egress IP pool sizing, availability, and traffic distribution as needed.
- Avoid extreme timeouts without checking state capacity, and avoid overly short UDP timeouts that break apps.
- Tune **per protocol**: TCP state behavior differs from UDP/QUIC.

This is an **availability risk** tied to NAT resources, not direct proof of an attack. Separate legitimate load, misconfiguration, and anomalous traffic via observation.

### 9.5. Sample threat model

| Threat | Condition | Impact | Controls |
| --- | --- | --- | --- |
| DNAT accidentally exposes DB | Mapping targets DB directly; broad source allow rule | External access to data port | Never publish DB directly; DMZ/proxy, source allowlists, least-privilege DB rights |
| Internal API sends data to arbitrary endpoints | Broad SNAT egress and outbound policy | Data exfiltration over valid links | Egress filtering, workload identity, DLP/monitoring |
| Logs fail to identify post-NAT host | Shared IP across hosts; missing port/time | Misattribution, slow incident response | Complete translation logs and synchronized clocks |
| Rule filters public IP pre-DNAT while downstream is broad | Downstream tier sees translated IP without source limits | Reachability beyond intended scope | Map pre-/post-NAT points; audit effective policy end to end |
| SNAT port or state table exhaustion | High load, long-lived mappings, poor sizing | Outbound outages | Monitor capacity, connection pooling, NAT pool sizing |
| Overlapping VPN addresses | Identical ranges on both sides; wrong NAT/routing/selector | Connections hit wrong system or fail | Twice NAT, routing, DNS, and bidirectional testing |

A sound threat entry records **asset, source–destination flow, NAT point, policy enforcement point, preconditions, impact, controls, owner, and verification method**. Writing "enable NAT for security" is inadequate for threat modeling.

## 10. Verifying NAT and firewall policies in a lab

Test only on systems you own or are authorized to administer. Use lab addresses/hostnames and **synthetic dummy data**; never store passwords, session tokens, or customer records in packet captures or tickets.

### 10.1. Hands-on exercises

**Exercise A — Outbound SNAT**

Set up a simulated internal client, NAT gateway, and external server in a controlled lab.

1. Record the original client → server TCP 5-tuple: source IP/port and destination IP/port.
2. Record the 5-tuple observed outside the gateway; identify which IP/port changed.
3. Cross-check the mapping in firewall logs or authorized state tools.
4. Confirm return packets cross the gateway and translate back to the exact internal endpoint.
5. Attempt a connection outside the allowlist to verify that NAT existence does not imply permission.

**Exercise B — DNAT publishing DMZ web**

Deploy a test service with valid TLS on a DMZ host. Configure DNAT from the lab service IP/port to the permitted backend port. Test from an approved host and an **unapproved** source.

Expectation: approved client reaches the right HTTPS service; unlisted client is blocked by policy; database has no direct DNAT path; hostname and TLS certificate still validate.

**Exercise C — Determining whether policy matches pre-NAT or post-NAT**

Use the firewall's policy simulator or hit counters:

1. Pick a single test flow with fixed source IP, destination IP, and port.
2. Note the NAT rule and security rule expected to match.
3. Send the test flow from an authorized client.
4. Inspect **rule hits/flow logs** and session/NAT info to confirm whether policy evaluated original or translated addresses.
5. Document the finding in configuration docs instead of guessing from generic examples online.

### 10.2. Illustrative observation commands

In Windows PowerShell, test TCP reachability to **actual lab IPs**:

~~~powershell
Test-NetConnection -ComputerName 10.30.20.10 -Port 8443
Test-NetConnection -ComputerName 10.30.40.10 -Port 5432
~~~

Note that these IPs are examples; substitute your lab addresses. A successful TCP check proves only reachability to that port at test time—**it does not confirm** policy is tightly restricted for other sources.

To test HTTP and verify certificates by hostname before DNS is configured, use `curl` targeting an actual lab IP:

~~~bash
curl --resolve api.example.test:443:203.0.113.10 \
  --connect-timeout 5 --head https://api.example.test/
~~~

`203.0.113.10` is a **documentation address**; replace it with your lab gateway IP and valid hostname/certificate. `--resolve` overrides DNS resolution for the test connection without disabling TLS verification. Never use flags that skip certificate validation to hide configuration errors.

Where packet capture is authorized, observe the same flow on **inside and outside interfaces** to see translation directly:

~~~bash
tcpdump -nn -i eth0 'tcp port 443'
~~~

Adjust interface names and filters for your lab. On dedicated firewalls, use vendor-supported packet capture or flow debugging tools. Protect capture files as they may contain sensitive details.

### 10.3. Verification matrix

| Test | Source | Target/flow | Expected | Evidence |
| --- | --- | --- | --- | --- |
| T01 | Authorized partner | Public IP:443 → Proxy:8443 | ALLOW + proper DNAT | NAT mapping, rule hit, valid TLS & HTTP |
| T02 | Other Internet source | Public IP:443 → Proxy:8443 | DENY | Deny rule/flow log at enforcement point |
| T03 | Authorized partner | Public IP → DB:5432 | DENY | No DB DNAT mapping, effective policy |
| T04 | DMZ Proxy | App API:8443 | ALLOW | Valid TCP/TLS/app, rule hit |
| T05 | App API | Approved external service TCP/443 | ALLOW + SNAT | Source mapping and valid reply |
| T06 | App API | Unapproved external endpoint | DENY | Egress rule hit and test proof |
| T07 | Internal client | Public hostname resolving to internal service | Matches hairpin or split-DNS design | DNS, routes, bidirectional NAT mapping |
| T08 | IPv6 client if present | AAAA record of same service | Matches IPv6 policy | IPv6 flow log/routes, independent of IPv4 rule |
| T09 | Client via VPN | Target with overlapping range | Correct IP post policy NAT | Bidirectional mappings, VPN selectors, routing |
| T10 | Multiple internal clients | Same external target via shared SNAT | Connects cleanly & attributable | NAT logs including IP/port and timestamp |

In test reports, record **timestamp, actual source/destination, protocol/port, observation point, rule ID, expected/actual result, tester, and evidence path**.

## 11. Troubleshooting NAT and firewall issues

### 11.1. Layered fault-isolation diagram

~~~mermaid
flowchart TD
    A["Connection fails expectations"] --> B{"DNS / target IP right?"}
    B -- "No" --> B1["Check A/AAAA, split DNS, caches"]
    B -- "Yes" --> C{"Routes and forward/return paths right?"}
    C -- "No" --> C1["Check next hops, VPN, hairpin, NAT return path"]
    C -- "Yes" --> D{"NAT mapping right?"}
    D -- "No" --> D1["Check NAT rules, order, interfaces, IP/ports"]
    D -- "Yes" --> E{"Security policy matches pre/post NAT point?"}
    E -- "No" --> E1["Check rule hits, zones, direction, ACL/SG/firewall"]
    E -- "Yes" --> F{"State/ephemeral ports/timeouts healthy?"}
    F -- "No" --> F1["Check state table, ephemeral ports, SNAT capacity"]
    F -- "Yes" --> G{"TLS / app / permissions right?"}
    G -- "No" --> G1["Check listener, hostname, certificates, authorization"]
    G -- "Yes" --> H["Correlate packets, sessions, and logs on both sides"]
~~~

### 11.2. Common symptoms

| Symptom | Likely causes | What to inspect |
| --- | --- | --- |
| DNAT configured yet service unreachable | Security policy blocks; wrong public IP/port; no route to backend | Pre/post NAT, rule hits, listening port, return path |
| Only certain clients can connect | Source allowlists, ISP/paths, IPv4/IPv6, client-side NAT | Actual source at firewall, A/AAAA, logs |
| Packets reach backend but replies vanish | Wrong backend default gateway; asymmetric routing; lost NAT state | Return path, session table, HA peer |
| Internal client times out on public hostname | Missing hairpin NAT or misconfigured internal DNS | Split DNS, loopback path, SNAT if needed |
| Works initially then drops intermittently | State timeout, NAT port exhaustion, gateway overload | Session counts, port usage, per-protocol timeouts |
| Partner blocks traffic despite internal allow | SNATed egress IP differs from partner's allowlist | Actual external IP, SNAT pool, failover/multi-region IPs |
| Partner logs show one NAT IP | Multiple clients share IP; missing port translation logs | Translation logs and timestamps |
| Firewall allows TCP/443 yet HTTP/3 fails | QUIC uses UDP/443 | UDP policies, proxy/CDN, firewall HTTP/3 support |
| API returns HTTP 403 after TCP succeeds | Application authorization or proxy policy | Identity, tokens, app permissions; do not blame NAT immediately |
| IPv4 protected while IPv6 still reachable | Separate IPv6 path, missing IPv6 policy | AAAA records, routes, IPv6 firewall/SG |
| VPN connects yet traffic hits wrong system | IP overlap, translation/routing, mismatched selectors | Real/virtual subnets, VPN policy NAT, DNS, logs on both ends |

### 11.3. Dual-ended investigation method

When NAT is suspected:

1. **Record the original 5-tuple** from the client, including source port if available.
2. **Trace the path:** ingress interface/zone, gateways, routing tables, NAT gateways, proxies, and intermediate policy points.
3. **Compare addresses at each hop** against NAT/conntrack tables, flow logs, or authorized captures.
4. **Verify deciding rules** at the exact enforcement points: security policy, NAT rule, network ACL, cloud security group, and host firewall.
5. **Follow the return leg:** check stateful sessions, DNAT/SNAT reverse mappings, and asymmetric paths.
6. **Check upper layers:** listeners, TLS, DNS, HTTP responses, and app permissions.
7. **Close with evidence**, then apply the minimal change supporting valid flows and retest prohibited cases.

If devices operate in modes such as transparent/route-based VPN, policy-based VPN, inspection paths, or hardware offload, observations on one interface may omit internal stages. Consult vendor docs and effective datapath tools to avoid misdiagnosis.

## 12. Operational NAT and policy change governance

### 12.1. An auditable change record

| Field | Illustrative example |
| --- | --- |
| NAT Rule ID | NAT-PARTNER-009 |
| Security Rule ID | FW-PARTNER-HTTPS-009 |
| Purpose | Allow partner API calls via DMZ gateway |
| Approved sources | 198.51.100.0/24 |
| Original destination | 203.0.113.10:443/TCP |
| Translated destination | 10.30.20.10:8443/TCP |
| Enforcement point and match criteria | Specify zone/interface and pre/post NAT per platform |
| Owner, ticket, and expiration | Operations team, business justification, review deadline |
| Test evidence | Allows partner; blocks other sources; valid TLS |
| Logging and monitoring | NAT translations, security rule hits, anomaly alerts |
| Rollback | Revert exact NAT/security rules and retest |

### 12.2. Safe change workflow

1. **Assess current state:** inventory active NAT rules, security rules, address objects, subnets, ports, routes, and services.
2. **State intent:** who may connect to whom, protocol, ports, auth conditions, and lifetime.
3. **Confirm match points:** distinguish original vs. translated IPs/ports, direction, zones, and NAT/rule order.
4. **Assess risks:** does the mapping widen public surface, bypass segmentation, mask source identity, or strain HA/capacity?
5. **Prepare verification and rollback:** test allow, deny, return path, TLS, IPv6, logs, and load/timeouts; back up prior config.
6. **Controlled rollout:** follow change management with an owner and change window where needed.
7. **Post-change monitoring:** watch rule hits, packet drops, mapping errors, state tables, performance, and app telemetry.
8. **Periodic review:** remove obsolete mappings, narrow broad rules, update partner/egress IPs, and retire expired exceptions.

Whenever tempted to "fix" an issue by switching to **ALLOW ANY** or disabling TLS checks, keep investigating root cause instead. Every change must preserve **what must stay blocked**, not merely make one connectivity test succeed.

## 13. Applied scenarios

### Scenario A — Partner API accidentally opened to the entire Internet

An enterprise DNATs `203.0.113.10:443` to `10.30.20.10:8443`. The operator sets security rule source to `ANY`, thinking "NAT hides internal IPs."

**Analysis:** NAT forwards every matching destination/port packet to the backend per the mapping; a broad allow lets arbitrary clients reach the service. Restrict the security rule to approved partner sources, lock down ports, enforce TLS and app authentication, and test from both authorized and unauthorized sources.

### Scenario B — Monitoring cannot identify client behind SNAT

Multiple pods share one egress NAT gateway; an external system sees only one public IP. A suspicious request needs attribution, yet NAT logs lack ports and accurate timestamps.

**Analysis:** External IP alone cannot attribute the source. Collect source telemetry, NAT logs containing original/translated IP and port, protocol, timestamp, and session ID if available; consider dedicated egress per sensitive workload where supported. Restrict access to logs.

### Scenario C — Firewall allows traffic yet TLS reports certificate mismatch

DNAT `443 → 8443` works; clients connect over TCP, yet browsers report a certificate hostname mismatch.

**Analysis:** DNAT does not alter the hostname the client validates against the certificate. Check the certificate at the TLS termination point, SANs, SNI, reverse proxy settings, and DNS. Never disable certificate verification; this failure happens after network connectivity already works.

### Scenario D — VPN traffic hits the wrong system due to overlapping IPs

Both companies use `10.10.1.0/24`. The VPN comes up, yet requests hit a local server sharing the same IP instead of the partner's server.

**Analysis:** Check routes, policy NAT/twice NAT, selectors, and split DNS; assign non-overlapping mapped ranges if needed and test from both ends. Firewall rules must reference pre- or post-translation addresses per enforcement stage rather than simply opening more routes or ports.

### Scenario E — DNS returns AAAA, bypassing IPv4-only NAT44 restrictions

An application supports IPv4 and IPv6. Infrastructure blocks external access via IPv4 DNAT, yet direct connections still reach the backend's IPv6 address.

**Analysis:** NAT44 does not govern IPv6 paths. Inspect DNS records, IPv6 routing, and IPv6 firewall policies; define publishing requirements for both IPv4 and IPv6 and test each protocol separately.

## 14. Review questions

**Question 1.** An SNAT rule translates source `10.20.10.25` to `203.0.113.20`. Which source will the partner service's firewall observe?

*Hint:* Typically `203.0.113.20` downstream of SNAT. Checkpoints upstream of NAT may still see the original address; identify exact placement.

**Question 2.** If DNAT maps `203.0.113.10:443` to `10.30.20.10:8443`, can all external clients automatically connect?

*Hint:* Not necessarily. NAT creates a translation; security policies, routing, session state, and service protections still govern the outcome.

**Question 3.** Is it true that all firewalls require rules written with pre-DNAT IP addresses?

*Hint:* No. Evaluation semantics depend on product and enforcement stage. Check vendor docs, packet flow, and rule hits.

**Question 4.** Why can two clients sharing an SNAT IP still be distinguished?

*Hint:* Port mappings, protocol, destination IP/port, and timestamps link sessions back to the exact internal source if logs are complete.

**Question 5.** When an internal client fails to reach an internal server using its public domain name, what should be checked?

*Hint:* Hairpin NAT, supplemental SNAT if needed, split DNS, return routing, and policies across enforcement points.

**Question 6.** Once a NAT gateway handles egress, are allowlists, TLS, or app authorization still needed?

*Hint:* Yes. NAT does not block data sent to unapproved endpoints, does not encrypt, and does not authenticate users.

**Question 7.** In dual-stack IPv4/IPv6, is blocking an IPv4 DNAT mapping enough to protect a service?

*Hint:* No, if IPv6 provides another reachable path. Inspect A/AAAA records, IPv6 firewalls, and listening sockets.

## 15. Capstone design exercise

Design policies for an enterprise with **Internet, partner VPN, DMZ reverse proxy, internal API, database, DNS resolver, egress NAT gateway**, and **management network**. Use controlled lab ranges; never use real enterprise accounts or production addresses.

Deliverables:

1. **Network and trust-boundary diagram:** mark NAT gateways, firewalls, TLS termination points, VPN links, and proxy → API hops.
2. **Matrix of at least 10 flows:** source, destination, protocol/port, ingress/egress, allow/deny, and business justification.
3. **Three NAT translations:** at least one SNAT/PAT, one DNAT/port forwarding, and one hairpin or twice NAT case; show 5-tuples before and after.
4. **Policy per enforcement point:** state whether each rule is pre-NAT or post-NAT under your assumed platform, visible IP/port perspective, and return-traffic handling.
5. **Test suite:** at least 5 positive cases and 5 negative cases; explain how to verify logs/counters/mappings and HTTPS certificates.
6. **Threat model:** analyze risks of public exposure, source masking via shared SNAT, overlapping VPN ranges, SNAT port exhaustion, and overlooked IPv6 paths.
7. **Operations plan:** owners, rule reviews, exception expirations, backups, rollback, alerting, and investigative attribution.

**Evaluation criteria:** accurately models pre- and post-NAT addresses/ports; never equates NAT with access authorization; uses tight source/destination rules verified by testing; accounts for return paths, DNS, TLS, VPNs, IPv6, and logging.

## 16. Key takeaways

- **SNAT alters sources**, **DNAT alters destinations**; **PAT/NAPT** translates ports to distinguish concurrent flows sharing one IP.
- Evaluating firewall rules requires knowing **pre-NAT vs. post-NAT addresses/ports**, policy placement, processing order, and platform-specific semantics.
- **NAT mappings, routing, and security policies are three distinct functions**; NAT does not authenticate, encrypt, or replace default deny and app authorization.
- **Stateful sessions and return paths** determine whether translations succeed. With stateless ACLs, analyze both directions separately.
- **VPNs with overlapping IPs, hairpin NAT, cloud NAT gateways, container datapaths, and IPv6** alter source/destination visibility and require testing along real paths.
- Attributable NAT logs require **original and translated IP/port, protocol, timestamps, and enforcement point**, protected with proper access controls.
- Responsible engineering pairs **flow matrices, joint review of NAT and security rules, allow/deny tests, monitoring, owners, and rollback plans**.
