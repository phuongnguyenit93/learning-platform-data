# Packet filtering firewall

A **packet filtering firewall** is a network security mechanism that permits or denies traffic by inspecting individual packet information and matching it against defined rules. Commonly used fields include source/destination IP addresses, TCP/UDP/ICMP protocols, source/destination ports, interfaces, and traffic direction. When a packet matches a policy, the firewall enforces the corresponding action.

For example, an ordering system has an API and a PostgreSQL database. The database should only accept connections from the API on TCP 5432; client machines, guest Wi-Fi networks, and the Internet must not access it directly. A packet filtering firewall is one way to enforce that connection boundary.

In the **SECURITY_NETWORK_SECURITY** module, understanding packet filtering properly is the foundation for designing network segmentation, firewall policies, VPN access paths, IDS/IPS monitoring, DNS protection, Wi-Fi, and cloud workloads. However, header-based filters do not authenticate users, evaluate per-API permissions, or inspect encrypted application content. They are **one layer of defense** that must be combined with other layers.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how packet filtering operates at the network and transport layers.
2. Identify the header fields that typically appear in a rule.
3. Distinguish between **stateless** packet filtering and **stateful** connection-inspection firewalls.
4. Read and design policies based on source, destination, protocol/port, direction, rule order, and default action.
5. Build an allow/deny matrix for a multi-trust-zone system and translate it into a vendor-neutral policy.
6. Explain practical considerations regarding NAT, IPv4/IPv6, fragmentation, DNS, ICMP, routing, and return traffic.
7. Design authorized tests and analyze logs to verify that the firewall actually operates as designed.

## 2. What information does a packet filtering firewall observe?

Traditional rules primarily apply to information at Layer 3 and Layer 4 of the OSI model:

| Field | Example | Role in policy |
| --- | --- | --- |
| Source IP | 10.20.20.15 | Identifies the initiating host or network group |
| Destination IP | 10.20.30.5 | Restricts the resource receiving the connection |
| IP protocol | TCP, UDP, ICMP, ICMPv6 | Distinguishes the traffic type to evaluate |
| Source port | TCP 52000 | Source endpoint of a TCP/UDP connection |
| Destination port | TCP 443, TCP 5432, UDP 53 | Requested network service |
| TCP flags | SYN, ACK, RST | Supports filtering conditions where supported, but does not by itself prove connection state |
| Interface/zone | WAN, DMZ, application, data | Defines the boundary and direction a packet traverses |
| ICMP type and code | Echo, Destination Unreachable, Packet Too Big | Controls network control or error messages where supported |

**ICMP has no concept of TCP/UDP ports.** This protocol uses message *types* and *codes*. IPv6 also requires certain ICMPv6 types for Neighbor Discovery and Path MTU Discovery. Blocking all ICMP or ICMPv6 can break connectivity even when TCP/UDP rules allow it.

A packet opening a TCP connection to an API can be represented as:

~~~text
Source IP:         10.20.10.10
Destination IP:    10.20.20.15
Protocol:          TCP
Source port:       52000
Destination port:  8443
TCP flags:         SYN
Direction:         DMZ -> Application
~~~

A packet filtering firewall can inspect these fields to decide **whether to allow the connection at the network level**. From this alone, it cannot infer whether the HTTP request is GET or POST, which orders a user is allowed to view, or whether the API is processing data according to business rules.

## 3. How a packet filtering firewall makes decisions

A simplified model consists of:

1. A packet arrives at a policy enforcement point such as a perimeter firewall, router ACL, or host firewall.
2. The system identifies the interface, zone, traffic direction, and relevant header fields.
3. The packet is evaluated against active rules according to the platform's evaluation mechanism.
4. The system allows, drops, rejects with a response, or processes the packet per the configured action.
5. If no rule matches, the default policy or end of chain determines the outcome.

~~~mermaid
flowchart TD
    A["Packet arrives at enforcement point"] --> B["Identify interface / direction / zone"]
    B --> C["Parse IP, protocol, and ports"]
    C --> D{"Matches an active rule?"}
    D -->|Yes| E{"Action"}
    E -->|Allow| F["Permit processing / forwarding"]
    E -->|Drop| G["Discard packet"]
    E -->|Reject| H["Deny with response if supported"]
    D -->|No| I["Apply default policy"]
    F --> L["Log / count traffic if configured"]
    G --> L
    H --> L
    I --> L
~~~

This is a **conceptual diagram**: real-world firewalls may handle NAT, stateful inspection, hardware forwarding, additional policies, and logging at different stages. The exact same order cannot be assumed across all products.

### 3.1. Actions

| Action | Meaning | Notes |
| --- | --- | --- |
| Allow / Accept | Permits the packet to proceed through network processing | Does not imply the service or application permissions are valid |
| Drop | Discards the packet, typically without sending a response from the rule | The client may time out, though timeouts are not caused solely by firewalls |
| Reject | Denies and may return an ICMP error or TCP reset | Response behavior depends on the protocol and platform |
| Log | Records information about the filtering outcome | Can be combined with an action or configured as a separate rule |
| Rate limiting / other actions | Throttles traffic or performs advanced handling | Available only when supported by the product; not all packet filters have this |

Silent drop should not be assumed to always be better than reject: choosing the response behavior should match security goals and troubleshooting needs.

## 4. Components of an effective rule

A rule should answer: **who initiates it, where is it going, what protocol/port does it use, which boundary does it cross, what action is taken, and why?**

~~~text
ALLOW source=10.20.20.15
      destination=10.20.30.5
      protocol=TCP
      destination-port=5432
      direction=Application-to-Data
      reason=Order-API-needs-PostgreSQL

DENY  source=10.20.50.0/24
      destination=10.20.99.0/24
      protocol=ANY
      direction=Guest-to-Management
      reason=Protect-administration-zone
~~~

This is **explanatory notation**, not actual firewall syntax. Depending on the device, a rule may also include priority, interface, source/destination objects, schedule, state, tags, and logging options.

### 4.1. Sources and destinations should be specific

A rule allowing the entire DMZ to the entire internal network creates broader access than necessary. It is better to allow only the specific reverse proxy to the specific API on the designated service port. That way, if another host in the DMZ is compromised, it does not automatically gain the same access path as the reverse proxy.

### 4.2. Distinguish source port from destination port

When a client connects to PostgreSQL:

~~~text
Request:  10.20.20.15:52000 -> 10.20.30.5:5432 TCP
Response: 10.20.30.5:5432 -> 10.20.20.15:52000 TCP
~~~

Port 5432 is the **destination port in the request direction** but the **source port in the response direction**. The client's port 52000 is an ephemeral port that changes per connection. Therefore, stateless filtering designs must carefully account for rules in both directions.

### 4.3. Rule naming and lifecycle management

Every production rule should have an owner, business justification, change ticket, priority level, review date, and expiration date if it is a temporary exception. Meaningful names such as `allow-order-api-to-postgres` are much easier to audit than an opaque numeric ID. Rules that are no longer needed must be reviewed for controlled removal.

## 5. Rule order and default policy

Many firewalls and ACLs use a **first-match** mechanism: a packet executes the action of the first rule whose conditions it matches. Other systems use chains, priorities, or distinct processing structures, so **you must check the platform documentation**.

Suppose a chain uses first match:

| Order | Condition | Action |
| --- | --- | --- |
| 1 | API 10.20.20.15 to DB 10.20.30.5, TCP 5432 | Allow |
| 2 | All other sources to DB 10.20.30.5, TCP 5432 | Deny |
| 3 | Guest to management zone | Deny |
| Last | Undeclared traffic | Default deny |

If a broad allow rule is placed before a specific deny rule, the blocking rule may never be evaluated. Conversely, a misplaced deny-all rule can render allow rules below it ineffective. That is why you must examine **evaluation order and logic**, not merely whether a rule exists.

**Default deny** means unapproved flows are rejected. This principle is generally appropriate for sensitive zones, but legitimate flows such as DNS, NTP, updates, backups, and administration must be inventoried before deployment to avoid outages. **Default allow** may be convenient during certain operational phases, but it leaves connection paths unreviewed.

## 6. Stateless packet filtering vs. stateful inspection

### 6.1. Stateless filtering

A **stateless packet filter** evaluates packets based on rules and currently visible fields **without using a session-tracking table built from previous packets**.

Its advantage is straightforward header-based filtering logic that can be deployed on simple ACLs, routers, or dedicated filtering points. However, a stateless filter does not inherently know whether a response packet belongs to a connection initiated by a client; return traffic conditions must be designed separately.

**Never treat the TCP ACK flag as definitive proof of an established session.** Flags in a header are single-packet data; a packet with ACK set does not prove the firewall ever observed a TCP handshake.

### 6.2. Stateful inspection

A **stateful firewall** tracks connection context and state, typically via *connection tracking*. When it sees an initiating request that matches policy, the firewall can record the flow and permit corresponding return packets based on state instead of opening new-connection initiation rights in the reverse direction.

~~~mermaid
sequenceDiagram
    participant C as Client 10.20.20.15
    participant F as Stateful firewall
    participant S as Database 10.20.30.5
    C->>F: SYN to TCP 5432
    Note over F: Check rule for initiating flow
    F->>S: SYN permitted
    S-->>F: SYN-ACK to client ephemeral port
    Note over F: Match state table entry
    F-->>C: Forward response packet
    C->>F: ACK and subsequent traffic
    F->>S: Process per policy/state
~~~

For UDP, there is no handshake equivalent to TCP. A firewall can use endpoint pair information and timers to track UDP flows by convention. ICMP messages related to a flow can also be handled statefully when supported by the platform.

| Criterion | Stateless | Stateful |
| --- | --- | --- |
| Decision basis | Current packet fields and rules | Packet fields, rules, and flow state |
| Return traffic handling | Requires explicit return-direction filter conditions | Can match connection state entries |
| State storage resources | Does not maintain a connection-tracking state table | Requires a state table and timeouts |
| Ability to understand API content | No | Still no, if only state tracking is added |
| Operational risks | Missing or overly broad return-direction rules | State expiration, asymmetric paths, state table exhaustion |

**Stateful firewalls also perform packet filtering.** The distinction here is between pure header-based filtering and adding connection-state awareness; not every packet filtering firewall should be equated with stateless filtering.

## 7. Example architecture: protecting an ordering system

Suppose an enterprise network is segmented into:

| Zone | Illustrative IPv4 range | Components |
| --- | --- | --- |
| DMZ | 10.20.10.0/24 | Reverse proxy 10.20.10.10 |
| Application | 10.20.20.0/24 | Order API 10.20.20.15 |
| Data | 10.20.30.0/24 | PostgreSQL 10.20.30.5 |
| Guest/IoT | 10.20.50.0/24 | Guest devices, lightly managed devices |
| Management | 10.20.99.0/24 | Bastion 10.20.99.10 and operational tools |

~~~mermaid
flowchart LR
    U["Internet / clients"] -->|"HTTPS 443"| E{"Edge filtering"}
    E --> W["DMZ / Reverse proxy"]
    W -->|"HTTPS 8443"| A{"DMZ-App filtering"}
    A --> API["Application / Order API"]
    API -->|"PostgreSQL TCP 5432"| D{"App-Data filtering"}
    D --> DB[("Data / PostgreSQL")]
    M["Management / Bastion"] -->|"Approved SSH 22"| F{"Admin filtering"}
    F --> API
    G["Guest / IoT"] -. "No access to Data/Admin" .-> X["Deny"]
~~~

The diamonds represent **logical policy enforcement points**, which may be multiple coordinated firewalls, ACLs, security groups, or host firewalls. The diagram does not imply each diamond requires a separate physical appliance.

### 7.1. Access flow matrix

| Initiating source | Destination | Service | Expected decision | Notes |
| --- | --- | --- | --- | --- |
| Internet | DMZ web publishing point | TCP 443 | Allow | Protect TLS and endpoints at the application layer |
| Reverse proxy 10.20.10.10 | API 10.20.20.15 | TCP 8443 | Conditional allow | Only approved proxy |
| API 10.20.20.15 | DB 10.20.30.5 | TCP 5432 | Conditional allow | Least-privilege DB account only |
| Bastion 10.20.99.10 | Managed API host | TCP 22 | Conditional allow | Controlled administrative accounts and sessions |
| Internal services needing resolution | Approved DNS resolver | UDP/TCP 53 | Conditional allow | Restrict DNS destinations; do not open arbitrarily |
| DMZ | Data zone | Any unapproved flow | Deny | Prevent API bypass |
| Guest/IoT | Management/Data | Any service | Deny | Reduce lateral movement paths |
| Internet | Database | Any service | Deny | Do not expose directly |
| All remaining flows | Any | Any | Default deny | Only open explicitly identified needs |

Allowing TCP 8443 does not replace **API authentication and authorization**. Likewise, opening TCP 5432 does not mean every database query is permitted.

### 7.2. Vendor-neutral policy description

~~~yaml
firewallPolicy:
  name: order-service-isolation
  defaultAction: deny
  rules:
    - name: public-to-proxy
      source: internet
      destination: dmz/reverse-proxy
      protocol: tcp
      destinationPort: 443
      action: allow
      purpose: public-https

    - name: proxy-to-api
      source: dmz/reverse-proxy
      destination: application/order-api
      protocol: tcp
      destinationPort: 8443
      action: allow
      purpose: order-requests

    - name: api-to-db
      source: application/order-api
      destination: data/postgresql
      protocol: tcp
      destinationPort: 5432
      action: allow
      purpose: order-data

    - name: bastion-to-api-host
      source: management/bastion
      destination: application/api-host
      protocol: tcp
      destinationPort: 22
      action: allow
      purpose: authorized-ssh

    - name: guest-to-management
      source: guest
      destination: management
      protocol: any
      action: deny
      purpose: guest-isolation
~~~

This is a **modeling document**, not syntax that can be loaded directly onto a device. During implementation, zones and objects must be mapped to actual addresses, accounting for interfaces, stateful/stateless behavior, rule order, NAT, and traffic paths.

## 8. Ingress, egress, and inter-zone connectivity

- **Ingress:** traffic entering an interface, zone, or workload from the perspective of the enforcement point.
- **Egress:** traffic leaving that interface, zone, or workload.
- **North–south:** traffic entering the system from outside and vice versa.
- **East–west:** traffic between internal servers, workloads, or segments.

The same packet can be **egress at the source zone** and **ingress at the destination zone**. When documenting rules, state the point of view explicitly rather than using vague phrases like "open port 443" without specifying direction.

Do not control only inbound connections from the Internet. If the data zone has no business need for direct Internet access, database egress should also be restricted. DNS, time synchronization, updates, and log collection systems must be declared as specific legitimate flows.

With stateless ACLs, return packets must match return-direction conditions by design. With stateful firewalls, return packets are typically evaluated via connection tracking, though routing, timeouts, and multi-firewall paths still must be verified.

## 9. NAT, fragmentation, IPv6, and routing

### 9.1. NAT: pre-translation and post-translation addresses

**NAT** can alter source or destination IP addresses or ports. A connection to a web gateway's public IP may be DNATed to a DMZ host; outbound traffic may undergo SNAT. Depending on the platform, firewall rules are evaluated against **pre-NAT or post-NAT** addresses at different stages.

To avoid misconfiguration, determine exactly where NAT is processed, which fields appear in logs, and which addresses packets carry at the filtering point. Never migrate rules between two firewall vendors by copying IPs while ignoring NAT/filter evaluation order.

### 9.2. IP fragmentation

In IPv4, fragments after the first fragment may not contain complete TCP/UDP headers. A device that only inspects ports faces limitations if it evaluates each fragment independently. Some firewalls handle fragmentation, reassembly, or fragment state tracking; capabilities and behaviors vary by product.

IPv6 handles fragmentation through dedicated extension headers. IPv6 rules must account for how the device parses extension header chains and processes fragmented packets. Never assume an IPv4 rule controls IPv6 traffic as well.

### 9.3. ICMP and ICMPv6

ICMP serves error reporting and network diagnostics, not just ping. A sensible policy is needed for messages supporting **Path MTU Discovery** and essential network functions. For IPv6, Neighbor Discovery relies on ICMPv6 and is critical on the link. Blocking all ICMPv6 can cause connectivity loss or hard-to-diagnose failures.

### 9.4. Routing and alternate paths

A policy is effective only when packets **actually traverse the enforcement point**. If two hosts in the same VLAN communicate directly at Layer 2, a firewall on the router may never see the traffic. A VPN tunnel, virtual network, multiple NICs, cloud peering, or backup route can create paths outside the expected diagram.

**Asymmetric routing** can cause a stateful firewall to receive return packets without a matching state entry. Connections then drop even when an allow rule exists. You must examine forward/return routes and state synchronization mechanisms rather than widening rules to mask architectural issues.

## 10. Packet filtering across platforms

| Enforcement point | Common technology | What to verify |
| --- | --- | --- |
| Router or L3 switch | Access control list (ACL) | Interface, direction applied, order, IPv4/IPv6 |
| Physical/virtual firewall | Zone policies, ACLs, stateful rules | Session state, NAT, default action, HA/failover |
| Host | Linux/Windows host firewall | Ingress/egress rules, profiles, applications, rule modification permissions |
| Cloud VPC/VNet | Network ACL, security group, managed firewall service | Whether rules are stateful, routes, scope, evaluation order |
| Container/Kubernetes | NetworkPolicy or supported CNI solution | Whether policy is enforced, selectors, ingress/egress |
| Wi-Fi/IoT | VLAN, gateway ACL, segmentation policy | SSID mapping, guest isolation, management access |
| VPN | Gateway ACL/firewall, per-user policy | Ensure tunnels do not grant network-wide access by default |

**Not all security groups and network ACLs share the same semantics.** Cloud platforms often have distinct mechanisms for stateful/stateless behavior, rule ordering, and default actions; read the documentation for the specific service in operation.

In Kubernetes, creating a NetworkPolicy does not guarantee packet filtering is active if the network plugin does not enforce policies. Network filtering also does not automatically encrypt traffic or authorize actions inside applications.

## 11. Advantages and limitations

### 11.1. Advantages

- **Simple and verifiable:** rules rely on clear network fields and translate easily from an access matrix.
- **Deployment flexibility:** can be enforced at routers, gateways, hosts, hypervisors, or in the cloud.
- **Reduces connection surface:** helps isolate data zones, management zones, and guest networks when configured properly.
- **Supports monitoring:** rule hit counters, allow/deny logs, and flow data provide signals on denied connections or anomalous access paths.

### 11.2. Limitations

- **Does not fully understand L7 business logic:** the same TCP 443 can carry legitimate requests or API abuse.
- **Does not inherently know user identity:** IPs may be behind NAT, proxies, VPNs, or dynamically reassigned.
- **Does not by itself guarantee encrypted content safety:** TLS protects data in transit, but IP/port rules do not verify application authorization.
- **Path-dependent:** packets bypassing the firewall are not subject to rules placed there.
- **Complex rulesets are error-prone:** rule order, exceptions, return paths, NAT, and IPv6 must be empirically tested.
- **Stateless requires return-path design:** opening return ports too broadly creates unnecessary risk.

## 12. Packet filtering policy design process

1. **Asset inventory:** identify servers, workloads, applications, DNS resolvers, bastions, VPN connections, cloud resources, and owners.
2. **Define trust zones:** Internet, DMZ, application, data, management, guest/IoT, or risk-appropriate groupings.
3. **Build the business access matrix:** initiating source, destination, port/protocol, justification, and identity requirements.
4. **Select enforcement points:** inline firewalls, router ACLs, host firewalls, security groups, or a combination to cover alternate paths.
5. **Design rule order and defaults:** place specific rules at appropriate priorities and apply default deny for undeclared connections where appropriate.
6. **Handle return traffic:** determine stateless/stateful behavior, NAT, timeouts, required ICMP, and DNS/NTP/monitoring dependencies.
7. **Planned testing:** validate both permitted and prohibited flows, IPv4/IPv6, and failover paths.
8. **Deploy and monitor:** back up configuration before changes, maintain a rollback plan, and check logs and system impact.
9. **Lifecycle review:** audit excessive permissions, zero-hit rules, owners, temporary exceptions, and architectural changes.

An **allow** rule should never be created solely because a process is generating traffic. You must verify that it is legitimate business traffic rather than a misconfiguration or abnormal behavior from a compromised asset.

### 12.1. Questions before approving a rule

| Question | Required information |
| --- | --- |
| Who requested it? | Service owner or approved change ticket |
| Why is it needed? | Specific business or administrative dependency |
| What are the source and destination? | Specific hosts/workloads or minimal CIDR ranges |
| Which service? | Protocol and port, or ICMP type |
| Which direction? | Initiating source, interface/zone direction |
| Stateless or stateful? | Return traffic handling and timeouts |
| Any NAT or alternate paths? | Addresses at the filter point, routes, and failover paths |
| Test evidence? | Allow/deny test results and relevant logs |
| When will it be reviewed? | Expiration date, owner, and decommission plan |

## 13. Testing firewalls with legitimate and prohibited flows

Merely checking that a rule exists in configuration **does not prove** packets will hit that rule. Verification must occur on the actual path using **authorized tests**.

| Case | Source | Destination and service | Expected outcome |
| --- | --- | --- | --- |
| T-01 | Reverse proxy 10.20.10.10 | API 10.20.20.15, TCP 8443 | Permitted by rule |
| T-02 | Order API 10.20.20.15 | DB 10.20.30.5, TCP 5432 | Permitted for authorized application |
| T-03 | Reverse proxy 10.20.10.10 | DB 10.20.30.5, TCP 5432 | Blocked |
| T-04 | Guest/IoT host | Bastion 10.20.99.10, TCP 22 | Blocked |
| T-05 | Bastion 10.20.99.10 | Approved API host, TCP 22 | Permitted after authentication |
| T-06 | Host outside API group | DB 10.20.30.5, TCP 5432 | Blocked |
| T-07 | Authorized DNS client | Declared resolver, UDP/TCP 53 | Works as required |
| T-08 | IPv6-enabled workload | Corresponding service over IPv6 | Matches approved IPv6 policy |

### 13.1. Connectivity check commands in a lab

On Windows:

~~~powershell
Test-NetConnection -ComputerName 10.20.20.15 -Port 8443
~~~

On Linux with netcat installed:

~~~bash
nc -vz -w 3 10.20.20.15 8443
~~~

These commands **initiate active connections** and may appear in logs; execute them only in a lab or authorized environment. A successful TCP connection does not prove the API authorizes operations. Conversely, a failed connection could result from a service not listening, wrong routes, a host firewall, or other network errors.

### 13.2. Reading firewall logs

Simulated event example:

~~~json
{
  "timestamp": "2026-11-28T09:12:30+07:00",
  "action": "deny",
  "source_zone": "dmz",
  "source_ip": "10.20.10.10",
  "destination_zone": "data",
  "destination_ip": "10.20.30.5",
  "protocol": "tcp",
  "destination_port": 5432,
  "rule_id": "deny-dmz-to-data",
  "description": "Illustrative example, not production data"
}
~~~

Logs confirm **a specific filtering event at the observation point**, but do not by themselves prove every path is blocked or that the sender has malicious intent. If no log appears, verify whether packets actually traverse the device, whether logging is enabled on the rule, and whether the firewall throttles or samples logs.

### 13.3. Isolating causes when results do not match expectations

1. Verify that source/destination IPs, ports, and protocol are correct.
2. Check DNS, routes, interfaces, and the possibility of traffic taking an alternate path.
3. Compare pre-NAT and post-NAT addresses and ports.
4. Review rule order, default action, hit counters, and IPv4/IPv6 policies.
5. Check the state table, timeouts, return paths, and HA if stateful.
6. Inspect the host firewall, listeners, TLS, authentication, and application logs.

Never widen a rule to allow-any to resolve an incident whose root cause is unknown. That may temporarily restore service while simultaneously opening paths across security boundaries.

## 14. Common design and configuration mistakes

| Mistake | Impact | Check/mitigation |
| --- | --- | --- |
| Broad allow rule placed before specific deny | Unwanted traffic is permitted | Review rule order/priority and hit counters |
| Perimeter firewall only, missing east–west controls | Hosts on the same subnet can communicate directly | Host firewalls, microsegmentation, intra-zone testing |
| Ignoring stateless return traffic | Valid connections hang or rules are opened too broadly | Design bidirectional rules for actual endpoint pairs |
| Configuring IPv4 only | IPv6 may follow a different policy | Inventory IPv6, DNS AAAA records, routes, and ICMPv6 |
| Blocking all ICMPv6 | Breaks Neighbor Discovery and Path MTU Discovery | Allow essential ICMPv6 types per topology |
| Omitting TCP 53 for DNS | Some DNS resolutions fail | Verify DNS needs and UDP/TCP rules |
| Confusing NAT addresses | Rules fail to match or logs are misleading | Verify NAT/filter order and addresses at the filtering point |
| Stateful firewall with asymmetric routing | Return packets fail to match state | Check routes, state synchronization, and HA |
| Multi-homed hosts or tunnels creating alternate paths | Can bypass the designed firewall | Inventory topology, routes, VPNs, and gateways |
| Rules without owners or expiration | Excessive permissions accumulate | Change management, expiry dates, and periodic reviews |
| Equating allow TCP 443 with web security | APIs can still be abused | Authentication, L7 authorization, logging, and application protection |

## 15. Combining packet filtering with defense in depth

### 15.1. IDS/IPS

Packet filtering decides **which network paths are permitted**; IDS/IPS helps detect or block certain anomalous activity patterns in traffic observed by sensors. A valid Layer 4 HTTPS flow can still carry malicious requests. When TLS encrypts payloads, header-based firewalls cannot read the content directly; combine with application logs and endpoint controls.

### 15.2. VPN and authentication

A VPN protects the transport channel; it does not automatically grant users access to every internal subnet. Even after VPN authentication, packet filtering policies must restrict resource groups. Administrative actions must also be controlled with MFA, authorization, and session recording.

### 15.3. DNS, Wi-Fi, and IoT

Guest and IoT devices may need only DNS, NTP, and specific approved service endpoints. Separating SSIDs/VLANs is effective when paired with inter-VLAN filtering rules and appropriate client isolation. Packet filtering does not replace protecting the DNS protocol itself or Wi-Fi authentication mechanisms.

### 15.4. Zero Trust, cloud, and workloads

In Zero Trust, access decisions also evaluate identity, device posture, and resource permissions. In the cloud, security groups and network ACLs enforce part of the network policy, while IAM, cloud API permissions, and audit logs remain essential separately. For containers, NetworkPolicy is effective only when the network platform supports and properly enforces selectors, ingress, and egress.

## 16. Scenario: compromised reverse proxy

Suppose a reverse proxy in the DMZ is compromised and attempts to connect directly to PostgreSQL:

**Overly broad configuration:** a rule allows the entire DMZ into the internal network on all ports, giving the compromised host many reachable targets and increasing lateral movement risk.

**Properly scoped filtering:** only reverse proxy → Order API on TCP 8443 is permitted. Connections from the reverse proxy to PostgreSQL on TCP 5432 are blocked by the firewall. Deny logs alert the monitoring team to investigate connections violating the matrix.

**Residual risk:** the proxy is still permitted to send requests to the API. If the API has authorization flaws, an attacker can abuse **the permitted path**. Therefore, inter-service authentication, per-API authorization, least-privilege database accounts, and anomaly monitoring remain necessary.

This scenario shows that packet filtering reduces reachable network paths, while application and data protections prevent abuse along permitted paths.

## 17. Self-check questions and exercises

1. Why does a rule permitting TCP 443 not prove an API is protected from unauthorized access?
2. Is a TCP packet with the ACK flag sufficient proof that it is a response to a legitimate connection on a stateless firewall? Why?
3. Two hosts in the same VLAN send data directly through a switch. Will a firewall at the perimeter router always observe this traffic?
4. If an allow-all rule precedes a deny-DB rule in a first-match chain, what happens?
5. An application supports IPv4 and IPv6, and only IPv4 rules are restricted. What risk may remain?
6. Why does ICMPv6 require a granular policy rather than deny-all?
7. In a network with DNAT, what information should be checked before concluding that a rule's IP does not match?
8. Why must both allow and deny traffic be verified when testing a firewall?

**Hints:** (1) L7 authorization is not enforced in port rules; (2) no, ACK is just a flag; (3) no, if packets do not traverse the router/firewall; (4) the deny rule may never be evaluated; (5) IPv6 may still provide an access path; (6) Neighbor Discovery and Path MTU Discovery depend on ICMPv6; (7) pre-/post-NAT addresses, processing order, and logs; (8) to ensure legitimate services work and unauthorized paths are blocked.

### Paper-based practical exercise

An enterprise has **User** (10.50.10.0/24), **Application** (10.50.20.0/24), and **Data** (10.50.30.0/24). Only API host 10.50.20.15 may call PostgreSQL 10.50.30.5:5432; users may access the API only over HTTPS 443.

Design a matrix containing two allow rules and at least three deny rules; identify the initiating and return directions if using stateless ACLs; explain how stateful inspection differs; propose three negative tests and the log sources to correlate. A satisfactory answer specifies **source, destination, service, justification, and expected test outcome** for each flow.

## 18. Key takeaways

- **Packet filtering firewalls inspect headers and network context to allow or block packets**; they are a foundational layer of network segmentation.
- **Good rules restrict source, destination, protocol/port, direction, and justification.** Avoid overly broad permissions.
- **Rule order and default policy determine actual behavior.** Do not assume all firewalls share the same semantics.
- **Stateless filters do not track sessions; stateful firewalls recognize return packets via connection tracking.** The TCP ACK flag does not replace state inspection.
- **NAT, IPv6, ICMPv6, fragmentation, DNS, and alternate routes require careful consideration** when writing and testing rules.
- **Permitting a TCP path does not equate to permitting application actions.** Always combine with authentication, authorization, TLS, and IDS/IPS.
- **Test both permitted and denied flows**, confirm packets traverse the enforcement point, inspect logs, and manage rule lifecycles.
