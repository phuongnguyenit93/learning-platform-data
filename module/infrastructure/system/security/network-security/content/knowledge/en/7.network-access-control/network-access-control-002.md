# Network ACL: Controlling Access with Network Traffic Rules

A **Network Access Control List (Network ACL)** is a set of rules that determines which packets or connection flows are **permitted** (permit/allow) and which are **denied** (deny/drop/reject) at a network control point. Each rule is typically based on source and destination IP addresses, protocol, ports, traffic direction, and priority. ACLs restrict usable paths between networks, services, and security zones; they are a foundational tool for **network segmentation** and enforcing the principle of **least privilege**.

In the **Network access control** chapter of the **SECURITY_NETWORK_SECURITY** module, Network ACLs connect routing, firewalls, VPNs, IDS/IPS monitoring, connection authentication, DNS, Wi-Fi, and cloud infrastructure security. Designing secure network architectures requires understanding what ACLs can control, what falls outside their scope, and how to verify that communication paths are genuinely protected.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain how Network ACLs differ from routing, stateful firewalls, identity-based access control, and application authorization.
2. Read a rule by **source → destination, protocol, port, direction, action, and priority**; analyze rule matching order and default deny.
3. Distinguish **stateless ACLs** from **stateful filtering**, including how return packets are handled.
4. Design ACLs across multiple network zones so that only necessary business flows are opened.
5. Troubleshoot mistakenly blocked connections, overly broad rules, asymmetric paths, NAT, and IPv6.
6. Review ACLs, configure logging, manage changes, and combine layered defenses across on-premises and cloud environments.

## 2. Where Do ACLs Operate?

A device or system enforcing an ACL inspects packet attributes at a **policy enforcement point**, such as a router interface, Layer 3 switch, firewall, cloud subnet, or virtual workload network. Most commonly, ACLs operate at the **network layer (L3)** and **transport layer (L4)**; some platforms provide advanced filtering at other layers, so you must check the exact scope of the ACL type being deployed.

~~~mermaid
flowchart LR
    U["User network"] --> R["Router / Firewall\nACL enforcement point"]
    R -->|Approved flows only| D["DMZ / Web"]
    R -->|Approved flows only| A["Application network"]
    A -->|Dedicated policy| B[("Data network")]
    R -->|Conditional traffic| I["Internet"]
~~~

Conceptually, processing a packet passing through an enforcement point involves:

1. Identifying the **direction** and interface, subnet, or zone the packet is traversing.
2. Extracting relevant attributes: source/destination IP, IPv4 vs. IPv6, protocol (TCP/UDP/ICMP...), ports if the protocol uses ports, and connection state if supported.
3. Matching those attributes against the rule list according to the **device's priority model**.
4. Executing the action of the matching rule; if none matches, applying the **configured default behavior**.
5. Forwarding the packet to the next processing step or dropping it; recording logs/counters if enabled and supported.

**Key takeaway:** An ACL only decides whether a packet may cross an enforcement point. It **does not create routes**, does not guarantee the destination host is listening on the port, and does not authenticate users or encrypt data. A successful connection simultaneously requires valid routing, accurate name/address resolution, permitting policies at every intermediate hop, and a ready destination service.

### 2.1. Distinguishing Common Mechanisms

| Mechanism | Question Answered | Scope / Limitations |
|---|---|---|
| **Network ACL** | Is this packet or flow allowed through the control point? | Primarily based on IP, protocol, port, and direction; insufficient to conclude a user is authorized to view data |
| **Routing** | Which path/interface does the packet take to reach the destination? | Having a route does not mean the ACL allows the traffic |
| **Firewall** | Should traffic be allowed, tracked, and/or inspected? | Firewalls can use ACLs and state tracking; capabilities depend on the product |
| **Security group / network policy** | Which workload/instance/pod can send and receive which traffic? | Stateful semantics, attachment scope, and rule evaluation order vary by platform |
| **NAC / 802.1X** | Which device or user may join the network? | Controls network admission; may assign VLANs/policies but does not replace service-to-service ACLs |
| **IAM / RBAC / API permissions** | Which identity may perform an action on a resource? | Still requires network path protection and segmentation |
| **VPN / TLS** | Is traffic protected in transit? | Encryption does not grant access to every host or port |
| **IDS/IPS / WAF** | Are there attack signals or policy violations to detect/block? | Must be paired with connection limits and authorization; visibility depends on whether traffic is decrypted |

An engineer can combine **NAC to identify devices**, **ACLs to restrict connection paths**, **TLS/mTLS to protect and authenticate services**, **IAM to govern data permissions**, and **IDS/IPS to monitor anomalous activity**.

## 3. Structure of an ACL Rule

A rule typically includes the following components:

| Attribute | Example | Meaning |
|---|---|---|
| Priority / Sequence | 100 | Determines which rule is evaluated first if the platform uses ordered lists |
| Action | ALLOW, DENY | Permits or blocks matching traffic |
| Source | 10.20.10.0/24 | Source address range; `/24` contains 256 IPv4 addresses |
| Destination | 10.20.20.10/32 | Specific destination: a single IP |
| Protocol | TCP | L4/L3 protocol to match |
| Source port | ANY | Source port, typically an ephemeral port chosen by the client |
| Destination port | 443 | HTTPS service port on the destination |
| Direction | INGRESS / EGRESS | Inbound/outbound direction **relative to the enforcement point**, not necessarily the application's perspective |
| Logging / Counter | enabled | Records hit counts or events, depending on platform capability |
| Description / Owner | app-client-to-api | Purpose and owner for future review |

Vendor-neutral rule example, **illustrating logic rather than a specific vendor's syntax**:

~~~text
PRIORITY 100
ACTION   ALLOW
DIRECTION INGRESS_TO_APP
SOURCE   10.20.10.0/24
DEST     10.20.20.10/32
PROTOCOL TCP
SRC_PORT ANY
DST_PORT 443
COMMENT  "Employee network accessing HTTPS API"
~~~

This rule only permits packets matching the specified conditions **at the point and direction where it is applied**. It does not permit all return flows, does not mean all hosts in the source range can call every API, and does not decide which HTTP requests the application accepts.

### 3.1. CIDR and Address Scope

Network ACLs commonly use **CIDR (Classless Inter-Domain Routing)** to describe addresses:

| IPv4 CIDR | Example Range | Policy Scope |
|---|---|---|
| 10.20.20.10/32 | Only 10.20.20.10 | A single host |
| 10.20.20.0/24 | 10.20.20.0–10.20.20.255 | One subnet of 256 addresses; some may be reserved depending on environment |
| 10.20.0.0/16 | 10.20.0.0–10.20.255.255 | Multiple subnets; broader than `/24` |
| 0.0.0.0/0 | All IPv4 addresses | Any IPv4 source/destination, absent other restrictions |
| ::/0 | All IPv6 addresses | Any IPv6 source/destination; **not** equivalent to `0.0.0.0/0` |

**The shorter the prefix, the wider the IP range.** Changing `10.20.20.10/32` to `10.20.0.0/16` can expose tens of thousands of addresses. In cloud environments, subnet IP ranges may have infrastructure-reserved addresses, but the full CIDR breadth of the rule must still be evaluated.

Always check **both IPv4 and IPv6**. Blocking an administrative port on IPv4 is insufficient if the same service has an IPv6 address and a broader IPv6 policy.

### 3.2. Protocols and Ports

**TCP** and **UDP** have source/destination ports. For instance, destination `TCP/443` is typically HTTPS over TCP; HTTP/3 uses QUIC over **UDP/443**. A rule allowing only `TCP/443` does not automatically allow `UDP/443`.

**ICMP** does not have TCP/UDP ports; many ACLs use message **type/code** when filtering ICMP. Blocking all ICMP can hinder diagnostics and impair network functions such as Path MTU Discovery. In IPv6, **ICMPv6** is especially critical for Neighbor Discovery and network control functions; do not blindly block all ICMPv6.

Never infer a service name solely from the port number: an application can use non-standard ports, and a service running on port 443 does not mean its content is legitimate or authenticated.

### 3.3. Rule Order and Default Behavior

**Many ACL platforms use a “first match” principle**, evaluating entries in sequence or priority order and stopping at the first match:

| Order | Action | Source | Destination | Protocol/port | Intent |
| ---: | --- | --- | --- | --- | --- |
| 100 | ALLOW | 10.20.10.0/24 | 10.20.20.10/32 | TCP/443 | Open required HTTPS access |
| 200 | DENY | 10.20.10.0/24 | 10.20.20.0/24 | ALL | Block other connections to the app zone |
| 900 | DENY | ANY | ANY | ALL | Deny the rest (illustrative) |

If a **DENY ANY → ANY** rule is placed at the top, all ALLOW rules beneath it may become ineffective (*shadowed rules*). Similarly, a broad-source/broad-destination ALLOW placed before a specific DENY rule can nullify the DENY rule.

However, **do not mechanically apply first-match assumptions to every product**: some systems select rules by priority weight, have default rules, policy groups, or allow-only semantics. Always confirm the exact evaluation model of the platform before configuring it.

Many router-style ACLs have an **implicit deny** when no rule matches. Some platforms have different default rules or infrastructure exceptions. **Default deny** is a sound design principle, but you must always verify actual device behavior.

## 4. Ingress, Egress, and Connection State

### 4.1. Direction Always Depends on the Enforcement Point

- **Ingress (inbound):** traffic entering an interface, subnet, workload, or protected boundary.
- **Egress (outbound):** traffic leaving that point.

A packet from a user to an API is simultaneously **egress** from the user's side and **ingress** on the API's side. Therefore, saying “open inbound 443” is not enough to implement: you must specify **where to open it, on which interface/subnet, and for which source/destination**.

In multi-hop networks, the same packet may encounter multiple policies. Allowing it at one subnet does not override a deny rule on another firewall or host.

### 4.2. Stateless ACLs and Return Packets

A **stateless** ACL inspects each packet independently and typically does not remember which prior TCP connection a packet belongs to. Consequently, an ALLOW in one direction does not automatically permit return traffic.

Lab illustration:

~~~text
Client: 10.20.10.25:53000
Server: 10.20.20.10:443

Request:
10.20.10.25:53000 -- TCP --> 10.20.20.10:443

Response:
10.20.20.10:443 -- TCP --> 10.20.10.25:53000
~~~

If both directions are filtered at the stateless ACL enforcement point, you need **appropriate rules in each direction**. Opening the request path from client to server port 443 while blocking the entire response path can prevent the TCP handshake from completing even though the server is up.

Hypothetical example table where clients in `10.20.10.0/24` are configured to use **ephemeral ports 49152–65535**:

| Direction at Filter | Source | Source Port | Destination | Dest Port | Action |
| --- | --- | --- | --- | --- | --- |
| Client → API | 10.20.10.0/24 | 49152–65535 | 10.20.20.10/32 | TCP 443 | ALLOW |
| API → Client | 10.20.20.10/32 | TCP 443 | 10.20.10.0/24 | 49152–65535 | ALLOW |
| Remainder | ANY | ANY | ANY | ANY | DENY |

**The ephemeral port range here is only a lab assumption.** Many operating systems, applications, or NAT devices use different ranges. Always verify actual source/destination port ranges on real systems before deployment, and do not open wide ranges arbitrarily. For protocols with multiple sub-connections or special behaviors, the per-packet model can be more complex than this example.

### 4.3. Stateful Filtering

A **stateful** firewall or security group tracks connection state. When an initiated flow is accepted, return traffic matching the tracked connection is typically permitted automatically per product policy.

| Property | Stateless ACL | Stateful Firewall/Filter |
| --- | --- | --- |
| Evaluation method | Each packet independently | Packet plus tracked state/session |
| Return traffic | Usually requires an explicit rule | Usually allowed based on connection state |
| Management | Explicit, but easy to miss return rules | Simpler for standard client–server flows |
| Dependencies | Rules, order, interface, direction | Rules, state table, timeouts, protocol quirks |
| Operational risks | Opening ephemeral ports too broadly or blocking responses | State table exhaustion, timeouts, asymmetric paths |

**Stateful does not mean all data is guaranteed safe.** A TCP connection permitted by an ACL can still call an API lacking authorization checks; a valid TLS session can still transmit malicious payloads. These risks require additional application-layer controls and monitoring.

## 5. Architecture Example: Segmentation and API Protection

Consider a hypothetical system:

| Zone | Illustrative Range / Host | Role |
| --- | --- | --- |
| Internal users | 10.20.10.0/24 | Workstations accessing the application |
| DMZ / Reverse proxy | 10.20.20.10/32 | Receives user HTTPS traffic |
| Internal application | 10.20.30.10/32 | Business logic API |
| Data | 10.20.40.10/32 | Database, serving only the application |
| Internal DNS | 10.20.50.53/32 | Resolver serving internal domain names |
| Management network | 10.20.60.0/24 | Authenticated bastion and operational tools |

Flow diagram:

~~~mermaid
flowchart LR
    U["User VLAN\n10.20.10.0/24"] -->|"TCP/443"| P["Reverse proxy\n10.20.20.10"]
    P -->|"TCP/8443"| A["App API\n10.20.30.10"]
    A -->|"TCP/5432"| D[("Database\n10.20.40.10")]
    U -->|"DNS UDP/TCP 53"| N["DNS\n10.20.50.53"]
    M["Admin VLAN\n10.20.60.0/24"] -->|"SSH via authorized bastion"| B["Bastion"]
    B -->|"Required admin port"| A
~~~

Business assumptions:

- Users only need to call the **reverse proxy over TCP/443**, never the API or database directly.
- The reverse proxy communicates with the API over **TCP/8443**; the application communicates with the database over **TCP/5432**.
- Internal DNS accepts valid queries from authorized networks; DNS forwarding and logging must be controlled separately.
- Administrators go through a **bastion** with proper authentication/MFA and least privilege; SSH is not opened from the entire user network.
- Every zone enforces **default deny**. Permitted flows are reviewed at both ingress and egress relative to actual enforcement points.

### 5.1. Desired Flow Matrix

| ID | Source | Destination | Protocol, Dest Port | Expected Outcome | Rationale |
| --- | --- | --- | --- | --- | --- |
| F1 | User VLAN | Reverse proxy | TCP/443 | ALLOW | Users access the web app |
| F2 | Reverse proxy | App API | TCP/8443 | ALLOW | Proxy forwards valid requests |
| F3 | App API | Database | TCP/5432 | ALLOW | Application data processing |
| F4 | User VLAN | DNS | UDP/TCP 53 | ALLOW | Internal name resolution per policy |
| F5 | Bastion | App API | TCP/22 if SSH is truly needed | Conditional ALLOW | Administration through controlled chokepoint |
| F6 | User VLAN | Database | ANY | DENY | Prevent user machines from accessing data directly |
| F7 | Untrusted Internet | App API / Database | ANY | DENY | Do not expose backend directly |
| F8 | App API | Internet | ANY | Default DENY | Limit exfiltration; add controlled exceptions if required |

This table describes **permitted initiated flows**. To translate it into stateless ACLs, you must also account for return packets, ephemeral ports, interfaces, and direction; for stateful systems, verify the product's return-traffic semantics.

### 5.2. Translating the Matrix into a Neutral Policy

Example of a **policy expressing intent**, not runnable configuration code for a router, AWS, Azure, or Kubernetes:

~~~yaml
policy: internal-segmentation
default: deny
flows:
  - id: F1
    from: 10.20.10.0/24
    to: 10.20.20.10/32
    protocol: tcp
    destination_port: 443
    action: allow
    reason: user-to-web
  - id: F2
    from: 10.20.20.10/32
    to: 10.20.30.10/32
    protocol: tcp
    destination_port: 8443
    action: allow
    reason: web-to-api
  - id: F3
    from: 10.20.30.10/32
    to: 10.20.40.10/32
    protocol: tcp
    destination_port: 5432
    action: allow
    reason: api-to-db
  - id: F4
    from: 10.20.10.0/24
    to: 10.20.50.53/32
    protocol: udp,tcp
    destination_port: 53
    action: allow
    reason: managed-dns
~~~

Before translating this policy into vendor-specific syntax, clarify: enforcement direction, subnet/host scope, return path, rule precedence, how NAT alters visible addresses, IPv6 support, infrastructure flows (DHCP/DNS/health checks, monitoring...), and administrative requirements. In real environments, IP addresses may change dynamically as instances are replaced; in such cases, binding rules to identities/tags/security groups may be preferable to static CIDRs if supported by the platform.

### 5.3. Why Are Overly Broad Rules Dangerous?

Compare:

~~~text
HIGH RISK:
ALLOW 10.20.0.0/16 -> 10.20.40.0/24 TCP/5432

RESTRICTED TO NEED:
ALLOW 10.20.30.10/32 -> 10.20.40.10/32 TCP/5432
~~~

The first rule can allow many unrelated hosts to reach the database. If a machine on the user network is compromised, the reachability to sensitive data increases significantly. The second rule narrows access to the exact illustrative source and destination, yet still requires **database authentication, DB account permissions, and query monitoring**.

## 6. Network ACLs on Routers, Firewalls, and Cloud Platforms

The term ACL may look the same across platforms, but implementations are **not uniform**. Reading the documentation for your specific platform is mandatory before copying policies.

| Environment / Policy Type | Common Scope | Key Characteristics to Remember |
| --- | --- | --- |
| Router / Layer 3 switch | Interface and inbound/outbound direction | May have standard/extended ACLs, rule order, implicit deny; attachment point affects filtering scope |
| Stateful firewall | Interface, zone, source/dest network, app, or object | Can track connections, support NAT, and log; NAT/routing/policy order depends on product |
| **AWS VPC Network ACL** | Associated with a **subnet** | **Stateless**, independent inbound/outbound rules, evaluated in ascending rule number order until first match; has default rules |
| **AWS Security Group** | Associated with network interfaces/instances and supported resources | **Stateful**, allow rules per configured direction, no explicit DENY rules inside a security group |
| **Azure Network Security Group (NSG)** | Subnet or network interface as configured | **Stateful**, has allow/deny rules and priority; default rules must be reviewed |
| **Google Cloud VPC firewall rules** | VPC resources/traffic by target, tag, or service account depending on rule type | **Stateful**; priority, inheritance, and default rules differ from AWS subnet ACLs |
| **Kubernetes NetworkPolicy** | Traffic to/from selected pods within a namespace | Behavior depends on whether the CNI supports NetworkPolicy; primarily ingress/egress allow policies, not all L7 features are available |

**AWS example:** If an application subnet has a stateless NACL, both inbound and outbound rules must be configured so request and return flows are valid. The instance's Security Group can allow a connection and its stateful response. For traffic to pass, **the NACL, Security Group, route table, and destination host policy** must all permit it.

Do not call every cloud network policy an “AWS Network ACL.” Always verify the **attachment point**, **filtered target**, **rule matching logic**, and **return-packet handling** of each platform.

### 6.1. Placement Changes the Outcome

Two identical rules placed in two different locations do not necessarily protect the same scope:

- **Inbound ACL on the user network interface:** controls traffic *entering the router from the user network* before reaching other networks, depending on protocol and platform processing order.
- **Outbound ACL on the data network interface:** controls traffic *leaving the router to enter the data network*.
- **Cloud subnet ACL:** filters at the subnet boundary and may not behave identically to an ACL on a physical router interface.
- **Host firewall / pod network policy:** filters close to the workload, useful when multiple services share a subnet and microsegmentation is needed.

Many systems have **intra-subnet traffic** that never crosses the intended ACL point. For example, an inter-VLAN ACL on a router interface will not filter two machines communicating directly within the same VLAN. In that case, you need host-based filtering, appropriate switch controls, or tighter segmentation.

### 6.2. NAT, Load Balancers, and Visible Addresses

**NAT (Network Address Translation)** can alter source or destination addresses/ports. At some enforcement points, ACLs match addresses **pre-NAT**, while at others they see addresses **post-NAT**. Processing order among NAT, routing, and ACLs is product-specific, so verify via device documentation or observability tools.

For example, if `10.20.10.25` accesses the Internet through NAT and is translated to the egress gateway's public IP, rules on external systems will see the **public address**, not `10.20.10.25`. Likewise, a load balancer or proxy may open a new connection from its own IP to the backend; the backend ACL will see the proxy as the source, not the original user IP.

Never open wide CIDRs just to “quick-fix” an issue without knowing the exact source/destination address seen at the filter point.

## 7. Designing Least-Privilege Policies

An ACL can be technically functional while remaining **overly broad** relative to business needs. The design process should start from **required flows**, then move to writing rules:

1. **Inventory assets and zones:** users, public systems, APIs, databases, DNS, management networks, VPNs, and guest networks.
2. **Identify business flows:** who needs to talk to whom, which protocol, destination port, initiation direction, and usage frequency.
3. **Define trust boundaries:** Internet, VPN, guest Wi-Fi, DMZ, application network, and data zone have different requirements.
4. **Select enforcement points:** router, firewall, subnet ACL, security group, host firewall, network policy; ensure traffic actually traverses that point.
5. **Create tight allowlists:** smallest possible source/destination scope, minimal ports/protocols, explicit IPv4 and IPv6 policies.
6. **Handle responses:** distinguish stateless from stateful; add required rules for TCP/UDP and infrastructure traffic in actual directions.
7. **Block the remainder:** confirm default deny behavior or add explicit deny rules appropriate for the platform.
8. **Test and monitor:** verify allowed flows, denied flows, logs/counters, and service impact.
9. **Assign accountability:** record owner, business reason, review date, and expiration for exceptions—especially temporary rules.

### 7.1. Policies for Administration, VPN, and Wi-Fi

Commonly overlooked requirements:

- **Administration:** restrict SSH/RDP/HTTPS management access to a bastion or management network; require appropriate MFA/identity policies; do not rely on ACLs as a substitute for passwords/keys and host authorization.
- **VPN:** control **post-VPN addresses** (addresses assigned to clients or at the VPN gateway depending on design), authenticate users/devices, and grant access only to needed services.
- **Guest Wi-Fi:** block connections to data and management zones; if Internet access is required, allow only necessary flows through the gateway per policy.
- **DNS:** permit queries only to managed resolvers; remember both UDP and TCP/53 if using traditional DNS, and analyze DoT/DoH separately where present.
- **DHCP, NTP, ICMP/ICMPv6:** review foundational flows to avoid unintended network outages.
- **Egress:** allow workloads outbound only to required services, including patch servers, dependency repositories, registries, and approved cloud services. Use appropriate mechanisms to handle dynamic addresses or endpoints.

### 7.2. What Does an ACL Protect Against in Threat Modeling?

| Threat | How ACLs Help | Complementary Controls Needed |
| --- | --- | --- |
| Unauthorized access to admin ports | Blocks sources outside the management zone | Strong authentication, MFA, admin authorization, audit |
| Lateral movement after workstation compromise | Restricts connections to other subnets/resources | Microsegmentation, EDR, workload identity |
| Direct Internet access to databases | Blocks flows to DB ports | DB hardening, authentication, encryption, permission checks |
| Unneeded data egress to the Internet | Egress policies restrict outbound paths | DLP/application controls, monitoring, secret hygiene, SaaS controls |
| Eavesdropping | Limits reachability/observation points for certain flows | **TLS/VPN** to protect payload in transit; ACLs do not encrypt packets |
| Data exposure due to missing API authorization | Can reduce who can connect to the API | **Application authorization** decides which resources a user can access |
| Attacks over permitted connections | Can block certain addresses/ports | IDS/IPS, WAF, patching, and application security testing |

**Zero Trust** cannot be achieved with ACLs alone. It requires continuous/context-aware verification, least privilege, device checks, and monitoring. ACLs are one enforcement component within that architecture.

## 8. Common Network ACL Configuration Mistakes

| Mistake | Symptom | How to Avoid |
| --- | --- | --- |
| Broad deny placed before specific allow | Allow rule has no effect | Check rule order and rule shadowing |
| Opening only one direction on a stateless ACL | TCP handshake or response fails | Match request and response directions with actual ports |
| Opening `0.0.0.0/0` to internal services | Attack surface expands sharply | Restrict source and destination to actual need |
| Checking only IPv4 | Unrestricted IPv6 path may remain | Inventory dual-stack interfaces and IPv6 policies |
| Mismatched IP due to NAT or proxy | Rule looks right, but packets do not match | Verify addresses at the enforcement point and NAT order |
| Asymmetric routing through stateful firewalls | Return packets miss the state-holding device | Verify forward/return paths, HA design, and state synchronization |
| Port is open, yet application still fails | TCP connects, but TLS/HTTP fails | Check DNS, TLS, authentication, API authorization, app health |
| Omitting DNS/DHCP/NTP/ICMPv6 | Failures in name resolution, IP assignment, time sync, or IPv6 | List foundational flows before enabling default deny |
| Temporary rules without owner or expiry | Overly broad exceptions persist for years | Attach ticket, expiry/review date, and automated alerts |
| Logging every high-volume packet | Logs fill up, high cost, hard to triage incidents | Select critical rules, use sampling/rate limiting per platform |

Distinguish **DROP** (typically silent discard) from **REJECT** (may send a rejection response, depending on protocol/product). Thus, a **timeout** during testing could result from a drop, packet loss, or missing route; **connection refused** could result from no listening service or a reject action. Never conclude root cause from a single client error message.

### 8.1. Why Is Ping Insufficient to Verify an ACL?

`ping` typically sends ICMP Echo, whereas web access uses TCP/443 or HTTP/3 over UDP/443. A successful ping **does not prove** TCP/443 is permitted; a failed ping **does not prove** the HTTPS service is unreachable. When testing, always use the exact protocol, destination address, and port of the flow under protection.

### 8.2. A Rule Only Opens Connectivity, It Does Not Authenticate Users

Suppose a rule permits all of `10.20.10.0/24` to call an API on TCP/443. A compromised device or an unauthorized user inside that subnet can still **establish a connection to the API**. The application must authenticate and authorize every request; relying solely on source IP can be bypassed by compromised hosts, NAT, or topology changes.

## 9. Layered Verification and Troubleshooting

A sound test plan includes **testing flows that must be allowed** and **testing flows that must be denied**. Run tests from test machines and network segments **authorized for testing**, without scanning out-of-scope systems.

### 9.1. Appropriate Connectivity Tests

In Windows PowerShell, you can test TCP connectivity to a lab host:

~~~powershell
Test-NetConnection -ComputerName 10.20.20.10 -Port 443
Test-NetConnection -ComputerName 10.20.40.10 -Port 5432
~~~

Expected results if run **from the User VLAN**:

- TCP/443 to reverse proxy: **allowed** by network policy, assuming the service and route are operational.
- TCP/5432 to database: **blocked** by policy, unless an out-of-model path/rule exists.

To test HTTP/HTTPS and certificates from a client, you can use a lab hostname configured with a valid certificate resolving to the target address:

~~~bash
curl --resolve app.example.test:443:10.20.20.10 \
  --connect-timeout 5 --head https://app.example.test/health
~~~

This illustrative command succeeds only when a lab server, endpoint, and **valid certificate for `app.example.test`** exist. If the certificate is untrusted yet, configure the appropriate test CA/certificate; **do not disable TLS verification** just to make the test look successful. Testing HTTP/3 requires QUIC-capable tools and servers, as well as separately checking **UDP/443** policy.

### 9.2. Root Cause Analysis Workflow

~~~mermaid
flowchart TD
    A["Connection flow fails"] --> B{"Address and DNS correct?"}
    B -- "No" --> B1["Check resolver / destination address"]
    B -- "Yes" --> C{"Forward/return routes valid?"}
    C -- "No" --> C1["Check route, NAT, next hop"]
    C -- "Yes" --> D{"Rules at every enforcement point allow?"}
    D -- "No" --> D1["Check direction, priority, CIDR, protocol, port"]
    D -- "Yes" --> E{"Stateful/return path valid?"}
    E -- "No" --> E1["Check return direction and state table"]
    E -- "Yes" --> F{"Service / TLS / app permissions correct?"}
    F -- "No" --> F1["Check listener, certificate, HTTP status, auth"]
    F -- "Yes" --> G["Correlate logs and observed evidence"]
~~~

Useful diagnostic steps:

1. **Verify the actual 5-tuple**: source IP, source port, destination IP, destination port, protocol. For ICMP, note type/code instead of ports.
2. **Check routing and NAT**: routes in both directions, pre-/post-translation addresses, paths through firewalls or proxies.
3. **Inspect effective policy** at each filtering point: interface ACL, subnet ACL, security group, host firewall, Kubernetes policy if present; confirm rule precedence and defaults.
4. **Check hit counters, flow logs, and deny logs** if supported; counters not incrementing may mean traffic never reached the inspection point or matched another rule.
5. **Inspect sessions and TCP state**: SYN, SYN-ACK, ACK in authorized packet traces; state timeouts or asymmetric paths can cause failures.
6. **Check the service**: listening port, TLS certificate, mTLS, HTTP status, DNS, and application permissions.
7. **Compare expected vs. actual** and record the root cause; only modify rules after clearly identifying the flow and required scope change.

**Monitoring note:** traffic blocked at the network layer causes the application to have **no access log**. Conversely, seeing requests in an access log does not prove every network checkpoint is configured properly for other flows. Combine flow logs, firewall logs, IDS/IPS, application telemetry, and path diagrams.

### 9.3. Sample Test Result Matrix

| Test | Origin | Flow | Expected | What to Record |
| --- | --- | --- | --- | --- |
| T01 | User VLAN | TCP to proxy:443 | ALLOW | Connection succeeds; valid certificate/HTTP |
| T02 | User VLAN | TCP to DB:5432 | DENY | Connection fails to establish; deny rule/hit log if available |
| T03 | Proxy | TCP to API:8443 | ALLOW | TCP and TLS/mTLS check if required by design |
| T04 | User VLAN | TCP to API:8443 directly | DENY | No bypass path around reverse proxy |
| T05 | App API | TCP to DB:5432 | ALLOW | Application connects with proper account/permissions |
| T06 | Guest network | TCP to bastion/SSH | DENY | Administrative port unreachable |
| T07 | User VLAN | UDP/TCP to DNS:53 | ALLOW | Resolver operates and responds per policy |
| T08 | Simulated Internet in lab | TCP to API:8443 | DENY | Backend not publicly exposed |

These outcomes reflect **model expectations**. Always record **actual outcome, timestamp, rule placement, source/destination, tester, and evidence** so tests can be re-run after every change.

## 10. Operating ACLs Safely

### 10.1. Lifecycle of a Change

A rule should be treated as a managed configuration change:

1. **Request:** business description, owner, source, destination, protocol, port, environment, duration, and data sensitivity.
2. **Assessment:** evaluate breadth of access; verify trusted sources, trust boundaries, IPv4/IPv6, and existing rules.
3. **Design:** prefer small allowlists, named and documented rules, proper order, and expiration dates for exceptions.
4. **Approval per organizational process:** review security impact and outage risk.
5. **Controlled deployment:** syntax check, backup and rollback plan; use infrastructure as code and change review where supported.
6. **Verification:** test both permitted and blocked flows; monitor errors, rule hits, and operational impact.
7. **Periodic review:** remove unused rules, verify owners and business justification; examine overly broad scopes.

In production, **default deny** should be rolled out in phases if the network was previously permissive. Blocking all unknown flows immediately can break DNS, security updates, monitoring systems, databases, or administrative connections. Catalog necessary flows and prepare out-of-band management/rollback paths before tightening.

### 10.2. An Auditable Rule Record

| Field | Illustrative Value |
| --- | --- |
| Rule ID | ACL-APP-104 |
| Owner | Application operations team |
| Justification | Reverse proxy must call API |
| Source | 10.20.20.10/32 |
| Destination | 10.20.30.10/32 |
| Protocol/port | TCP/8443 |
| Direction/point | Inbound at API zone |
| Action | ALLOW |
| Approval / ticket | Internal change reference |
| Review date | Per policy review cycle |
| Evidence | Proxy → API flow succeeds; user → API denied |

Never store secrets such as passwords or private keys in ACL descriptions or tickets. When using automation, protect deployment tool credentials and validate configurations before applying changes.

## 11. Case Analysis and Exercises

### Scenario A: Website Works, but API Receives No Requests

Employees reach the web tier over TCP/443 successfully, but the reverse proxy reports a gateway error when contacting App API on TCP/8443. Assume the app is listening on the right port and DNS resolves accurately.

**Analysis direction:** trace packets from the proxy IP to the API IP, check effective ACLs on proxy egress and API ingress, port 8443 rules, return paths, and firewall state. If stateless ACLs are used, examine the API-to-proxy return direction as well. Only after confirming TCP connectivity succeeds should you move on to checking TLS between the proxy and API.

### Scenario B: Users Unexpectedly Reach the Database

Despite a DENY User VLAN → DB rule, a user workstation still connects to TCP/5432. A hypothetical cause is an `ALLOW 10.20.0.0/16 → 10.20.40.0/24` rule placed before the specific DENY rule on a first-match firewall.

**Remediation direction:** inspect rule order and actual matched rules; narrow or remove the broad ALLOW after identifying legitimate flows, then re-test that user → DB is blocked and app → DB is permitted. Also check host policies, address translation, and whether the network path actually traverses the firewall.

### Scenario C: After Tightening Egress, Server Cannot Reach Cloud Services

An order-processing workload stops downloading updates or sending alerts to cloud endpoints just after a default-deny egress policy is applied.

**Remediation direction:** check required flows, DNS, dynamic endpoint addresses, egress policies, and proxy/NAT requirements. Open only the endpoints, protocols, and ports needed for the goal; never default to fixing the issue with `ALLOW ANY → ANY`.

### Self-Check Questions

1. **Does an ACL prevent a user who can reach an API from reading another user's orders?**
   Not automatically. The API must authenticate and authorize access per resource; the ACL only restricts connection flows at the enforcement point.

2. **Is an ALLOW TCP/443 request rule on a stateless ACL sufficient for TCP responses?**
   Not necessarily. You must check return-direction rules, source/destination ports, ephemeral port ranges, and ACL placement.

3. **What happens if DENY ANY is placed before a specific ALLOW in a first-match ACL?**
   The DENY rule can match first, preventing the ALLOW rule from ever being evaluated.

4. **Does blocking `0.0.0.0/0` automatically block IPv6?**
   No. IPv6 requires its own policy using the platform's syntax and behavior, such as `::/0`.

5. **Why doesn't using a VPN replace Network ACLs?**
   A VPN secures/connects users into the network, but ACLs or equivalent policies are still needed to restrict which services and zones the VPN session can reach.

6. **Can you use `ping` to confirm the SSH port is open?**
   No. Standard `ping` uses ICMP, whereas SSH uses TCP/22; you must test the actual flow.

### Comprehensive Practical Exercise

Design ACLs for a system containing **User VLAN**, **Guest Wi-Fi**, **DMZ**, **App**, **Database**, **Admin VPN/Bastion**, and **DNS Resolver**. Requirements: users may only access HTTPS via the DMZ, App may only access DB on the proper port, the guest network has no access to internal networks, administration only goes through the bastion, and all zones deny unlisted connections by default.

Submit:

- A diagram showing all zones and ACL **enforcement points**.
- A matrix of at least eight flows (both allow and deny), listing source, destination, protocol, port, and direction.
- A description of how return traffic is handled for **stateless** vs. **stateful** enforcement.
- At least five test cases covering both permitted and blocked paths, with expected outcomes.
- Two remaining risks that ACLs **do not solve** and their complementary controls (e.g., application data exposure via broken API authorization, stolen credentials).

## 12. Key Principles to Remember

- **A Network ACL controls traffic at a specific location**: always identify attachment point, direction, source/destination IP, protocol, port, and rule priority.
- **Least privilege and default deny** are design goals; understand the matching semantics and defaults of the exact product in use.
- **Stateless** generally requires explicit request and response rules; **stateful** can automatically permit return traffic for tracked connections.
- **ACLs, routing, NAT, TLS, IAM, and application permissions** are distinct mechanisms working together to make paths both functional and secure.
- Always check **IPv4/IPv6, admin flows, DNS, ephemeral ports, QUIC/UDP, guest networks, egress, and logging** before declaring a policy complete.
- Rules require a **justification, owner, scope, expiry/review schedule, testing, and rollback plan**. Monitoring must detect misconfigurations and unexpected changes.
