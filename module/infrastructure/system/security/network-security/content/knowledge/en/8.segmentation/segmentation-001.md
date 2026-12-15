# What Is Network Segmentation?

**Network segmentation** is the practice of dividing a network into **segments with distinct traffic-control boundaries**, and then specifying which connections are allowed **within the same segment** and **between segments**. Each segment can represent a group of devices, a business system, a data sensitivity level, an administrative role, or a zone with a different trust level.

For example, guest computers visiting an office only need Internet access; application servers need to connect to databases; administrative staff need access to certain management interfaces. If all devices share a flat network and can connect to one another without restriction, a single compromised device can become a starting point for discovering and reaching many other assets. Network segmentation limits those paths according to the **actual needs of each system**.

Within the scope of **SECURITY_NETWORK_SECURITY**, this is the foundation for defense in depth: combining trust zone design, firewalls and ACLs, VPN controls, traffic analysis, IDS/IPS, connection authentication, wireless security, DNS, and cloud systems. Segmentation helps reduce the blast radius when an incident occurs, but it must still be paired with identity management, patching, and application protection.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain network segmentation, its benefits, and its limitations.
2. Distinguish between physical segmentation, VLAN/subnet segmentation, zone-based segmentation, and microsegmentation.
3. Explain the distinct roles of VLANs, routing, firewalls, ACLs, and identity-based access control.
4. Read trust zone diagrams, identify inter-zone traffic, and build an allow/deny matrix.
5. Design segmentation for a multi-tier web system, guest network, management, VPN, or cloud resources.
6. Test permitted paths, prohibited paths, and detect configurations that render segmentation ineffective.

## 2. Understanding the Segmentation Concept Accurately

### 2.1. Flat Networks vs. Segmented Networks

In a **flat network**, many devices reside in a broad communication domain with few policies restricting connections between them. This term describes the layout and level of control; a shared subnet does not necessarily mean every connection is allowed if host firewalls or other policies are applied.

In a **segmented network**, asset groups are separated by function or risk, and cross-boundary connections are governed by specific rules. For example:

| Asset Group | Purpose | Typical Connectivity Needs |
| --- | --- | --- |
| Internal users | Access applications and work tools | HTTPS to applications and certain infrastructure services |
| Guests / unmanaged devices | Basic Internet access | Must not connect directly to internal systems |
| DMZ | Receive external traffic | Only call declared internal APIs |
| Application | Business logic processing | To designated databases and backend services |
| Data | Store critical data | Only serve approved applications and administrative tasks |
| Management | Administration and monitoring | Privileged access paths, separated from regular users |

**Core point:** segmentation is not just placing groups on different IP ranges. The goal is to define and **enforce** which connections may cross each boundary, even when segments have routes to each other.

### 2.2. Segmentation, Isolation, and Access Control

Three related concepts that are not completely synonymous:

- **Segmentation:** dividing a network into domains and setting policies for connection paths between them.
- **Isolation:** restricting or eliminating communication capability between domains; this can be a desired outcome of a segmentation policy, e.g., the guest network cannot call the management network.
- **Access control:** deciding whether a source is permitted to establish a connection or perform an operation against a destination; this can be enforced at a firewall, gateway, host, service identity, or within the application.

A system typically needs **selective allowance** rather than complete isolation: an API must communicate with its database to serve customers, whereas a computer on the guest network must not.

## 3. Why Segment a Network?

### 3.1. Limiting Lateral Movement

**Lateral movement** is the process by which an attacker, after gaining a foothold at one point, attempts to reach other machines or accounts. When an environment permits broad connectivity, an attacker has many paths to try. Segmentation following the principle of **least privilege** shrinks the set of usable connection paths.

For example: a compromised printer or IoT device should not be allowed to open connections to a database server or switch management interface.

### 3.2. Reducing Incident Blast Radius

**Blast radius** is the scope of systems that can be impacted by an incident. When a public-facing service is compromised, a deny policy for DMZ → Data helps restrict direct access paths to data. Segmentation does not guarantee an incident is completely contained, because attackers can still abuse **permitted flows** or leaked credentials.

### 3.3. Protecting Assets by Risk Level

Servers holding sensitive data, management endpoints, user devices, and guest devices do not need to share the same policy. Segmentation allows stricter boundaries around critical data, privileged accounts, and services with minimal exposure requirements.

### 3.4. Improving Monitoring and Investigation

When inter-zone flows pass through known enforcement points, firewall logs, IDS/IPS, NetFlow, and application logs can help answer: who connected where, over which service, and whether it belongs to the access matrix. However, visibility depends on sensor placement; **intra-segment** traffic may never traverse a central firewall.

### 3.5. Change Governance and Security Compliance Requirements

A clear traffic flow matrix helps explain why a rule exists, who owns it, when it needs review, and when it can be retired. Some standards or regulations have requirements related to isolating specific systems; the exact level of compliance must be verified against the applicable document and actual design, and cannot be inferred merely from "having created VLANs."

## 4. Levels and Techniques of Segmentation

### 4.1. Physical Segmentation

**Physical segmentation** uses separate physical infrastructure or links, such as independent switches, cabling, and control devices for sensitive environments. This reduces certain unintended paths but is costly and still requires mechanisms to protect management interfaces, accounts, software updates, and inter-network connections.

### 4.2. VLANs – Layer 2 Domain Separation

A **VLAN** (*Virtual LAN*) divides a switching infrastructure into separate Layer 2 broadcast domains. For example, VLAN 10 for users and VLAN 20 for servers.

The benefit is that devices in different VLANs typically do not exchange Layer 2 frames directly without a bridging or routing mechanism. However:

- When a router or Layer 3 switch enables **inter-VLAN routing**, VLANs can communicate with each other if policy permits.
- VLANs **do not automatically encrypt** traffic and do not enforce per-user authorization on their own.
- Trunk configurations, native VLANs, switch ports, and multi-homed devices must be controlled to prevent unintended paths.
- Devices within the same VLAN still require mechanisms to restrict lateral connections if risk demands it.

**A VLAN is a Layer 2 network separation tool; inter-zone protection additionally depends on how routing and policy enforcement are configured.**

### 4.3. Subnets and Layer 3 Routing

A **subnet** is a structured IP address range. Separating subnets helps organize addressing, routing, and policy attachment across zones. However, two subnets can reach each other through a router; **being on different subnets does not inherently mean they cannot connect**.

**VRF** (*Virtual Routing and Forwarding*) creates separate routing tables on supported devices, helping divide routing domains. Connectivity between VRFs (*route leaking* or via an intermediary device) must be explicitly designed to avoid creating paths that break boundaries.

### 4.4. Firewalls, ACLs, and Policy Gateways

A **firewall** or **ACL** enforces policy on network flows, such as allowing only the application to connect to PostgreSQL on TCP 5432. A **stateful** firewall can permit return packets belonging to an established connection without opening permission to initiate new connections in the reverse direction. Simple ACLs typically evaluate fields such as source, destination, protocol, and port; session tracking capability depends on the device type and enforcement mechanism.

A good policy must specify **source, destination, service, initiation direction, rationale, and action**. A rule stating "User VLAN may access all Server VLANs" remains overly broad even though the two networks are in separate VLANs.

### 4.5. Microsegmentation

**Microsegmentation** creates policies at fine granularity—by workload, application, host group, deployment label, or service identity—rather than relying solely on subnets. For example:

- The orders API may only call the orders database.
- The payments API may only access the payments service and required destinations.
- Operations workstations may use only designated management services; other workstations cannot connect to the same destinations.

Microsegmentation can be implemented using host firewalls, workload agents, virtualization/SDN platforms, container cluster network policies, or distributed enforcement points.

Note: Kubernetes NetworkPolicy depends on whether the **CNI/network plugin supports enforcement**; creating policy objects does not guarantee effectiveness if the infrastructure does not enforce them. Standard NetworkPolicy primarily controls network connectivity and does not itself encrypt traffic or authorize business operations.

### 4.6. Identity-Based Segmentation and Application Access

In a **Zero Trust** model, network location is not sufficient proof to grant access. User identity, device, workload, risk posture, and resource permissions must be evaluated next. Mechanisms such as NAC/802.1X, role-scoped VPN, ZTNA, mTLS, and IAM can complement network segmentation.

**Microsegmentation and Zero Trust can work together**, but they are not synonyms: segmentation governs communication paths, while identity and application controls govern who can do what once they reach a service.

## 5. Trust-Zone-Based Segmentation

A **trust zone** is a region containing assets managed under relatively uniform security requirements and trust assumptions. A zone may span multiple subnets or resources across environments; conversely, a single subnet may be subdivided using workload policies.

| Zone | Example Assets | Access Principle |
| --- | --- | --- |
| Untrusted/Internet | External clients | Only reach intentionally exposed endpoints |
| DMZ | Reverse proxy, WAF, gateway | Receive from Internet; only call necessary internal services |
| Application | APIs, business-processing services | Only accept from authorized gateways and call designated dependencies |
| Data | Databases, sensitive data stores | Restrict sources, accounts, and query permissions |
| Management | Bastion, operations tools | Only for authenticated administrators and management systems |
| Guest/IoT | Guests, unmanaged devices, sensors | Restrict paths to business and management networks |

**Zone boundary crossings** are places where a connection moves from a zone under one policy to another. Permission to go from A to B, and from B to C, does not automatically allow A to connect directly to C.

Beyond **north–south** paths between the Internet and internal systems, **east–west** paths between internal servers, services, and workloads must be addressed. Many lateral movement attacks occur over east–west traffic, so placing a firewall only at the Internet perimeter is insufficient.

## 6. Multi-Tier Web Architecture Example

Suppose an enterprise deploys an ordering system with **illustrative private network addresses** that do not represent a real configuration:

| Segment | Illustrative IPv4 Range | Components |
| --- | --- | --- |
| DMZ | 10.10.10.0/24 | Reverse proxy: 10.10.10.10 |
| Application | 10.10.20.0/24 | Order API: 10.10.20.15 |
| Data | 10.10.30.0/24 | PostgreSQL: 10.10.30.5 |
| Guest | 10.10.50.0/24 | Guest computers and unmanaged devices |
| Management | 10.10.99.0/24 | Bastion: 10.10.99.10; monitoring and log collector |

~~~mermaid
flowchart LR
    I["Internet / clients"] -->|"HTTPS 443"| F0{"Edge policy"}
    F0 --> W["DMZ: Reverse proxy"]
    W -->|"HTTPS 8443"| F1{"DMZ → App policy"}
    F1 --> A["Application: Order API"]
    A -->|"TCP 5432"| F2{"App → Data policy"}
    F2 --> D[("Data: PostgreSQL")]
    M["Management: Bastion"] -->|"Authorized SSH 22"| F3{"Admin policy"}
    F3 --> A
    G["Guest / IoT"] -. "Blocked from App/Data/Admin" .-> X["Deny"]
~~~

The diamonds represent **logical policy enforcement points**. On an actual system, they may be physical firewalls, virtual firewalls, security groups, host firewalls, or multiple layers working together. The diagram does not imply each diamond requires a separate appliance.

Permitted flows:

1. Customers access the reverse proxy over HTTPS; the Internet has no direct path to the database.
2. The reverse proxy forwards requests to the Order API over the designated service; the API still authenticates, checks user authorization, and applies application protections.
3. The Order API uses a least-privilege database account to access PostgreSQL.
4. Operations staff access via a protected administrative channel and only use the bastion to reach authorized hosts.
5. Guest/IoT cannot initiate connections to business or management zones unless a specific approved need exists.

Even if the reverse proxy is compromised, the **DMZ → PostgreSQL** connection must be blocked. However, if the API accepts unauthorized requests from the proxy, an attacker can still abuse the **permitted DMZ → Application path**. This is why segmentation must be combined with application and data protection.

## 7. Traffic Flow Matrix: Defining Policy Clearly

Before configuring devices, build a **traffic flow matrix**. Each row must state the initiating source, destination, service, decision, and business rationale.

| Initiating Source | Destination | Service | Decision | Rationale and Conditions |
| --- | --- | --- | --- | --- |
| Internet | DMZ reverse proxy | TCP 443 | Allow | Public web entry point; HTTPS/API protection |
| DMZ reverse proxy | Order API | TCP 8443 | Conditional allow | Specific proxy only; service-to-service auth where appropriate |
| Order API | PostgreSQL | TCP 5432 | Conditional allow | Application service only, restricted DB account |
| Bastion | API servers | TCP 22 | Conditional allow | Approved admin identity; MFA on access channel, session logging |
| Declared services | Internal DNS resolver | UDP/TCP 53 | Conditional allow | Only to approved resolvers; do not open arbitrarily to all targets |
| Systems required to log | Log collector | e.g., syslog TLS TCP 6514 | Conditional allow | Specific collector and designated sources only |
| Guest/IoT | Internet | Approved services | Conditional allow | Limit risk and filter outbound traffic |
| Internet | PostgreSQL | Any port | Deny | Do not expose the data zone |
| DMZ | PostgreSQL | Any port | Deny | Must not bypass the application tier |
| Guest/IoT | Application/Data/Management | Any undeclared port | Deny | Prevent lateral connections and privileged access |
| Other source–destination pairs | Any | Any | Default deny | Only open approved needs |

**Connection initiation direction** is critical. For example, allowing the API to initiate connections to the database does not automatically allow the database to initiate new sessions to any machine in the application zone. With stateful firewalls, return traffic for permitted sessions can be handled via state; with stateless ACLs, return rules must be evaluated according to the device's mechanism.

Do not overlook legitimate operational dependencies such as DNS, time synchronization, software updates, identity systems, backups, and monitoring. These must also have **specific destinations and least privilege**, rather than opening an entire zone just because an application "needs access to shared services."

## 8. Vendor-Neutral Policy Example

The following YAML snippet illustrates how to express a flow matrix. This is a **modeling document**, not syntax that can be applied directly to a firewall appliance:

~~~yaml
networkSegmentation:
  defaultAction: deny
  zones:
    dmz: "10.10.10.0/24"
    application: "10.10.20.0/24"
    data: "10.10.30.0/24"
    guest: "10.10.50.0/24"
    management: "10.10.99.0/24"

  allowRules:
    - id: public-to-web
      source: internet
      destination: "dmz/reverse-proxy"
      protocol: tcp
      port: 443
      reason: "Ordering website"

    - id: web-to-api
      source: "dmz/reverse-proxy"
      destination: "application/order-api"
      protocol: tcp
      port: 8443
      requirements: [service-authentication, api-authorization]
      reason: "Forward business requests"

    - id: api-to-db
      source: "application/order-api"
      destination: "data/postgresql"
      protocol: tcp
      port: 5432
      requirements: [db-authentication, least-privilege-db-role]
      reason: "Query order data"

    - id: bastion-to-api-host
      source: "management/bastion"
      destination: "application/api-host"
      protocol: tcp
      port: 22
      requirements: [admin-authentication, session-audit]
      reason: "Approved server administration"
~~~

When translating policy into actual configurations, determine: which devices lie along the traffic path, how source/destination objects are mapped, ingress/egress rules, NAT behavior, IPv4/IPv6, stateful/stateless behavior, rule order, and return flows. **The `requirements` fields describe supplementary controls**; they do not mean a TCP/IP filtering firewall enforces API or database authorization on its own.

### 8.1. Avoiding Overly Broad Rules

For example, a rule "10.10.10.0/24 → 10.10.0.0/16, any" can inadvertently allow the DMZ to reach both the data and management zones. Instead, allow only the required reverse proxy to reach the specific Order API and designated port. Exception rules should have an owner, rationale, review date, and expiration time if temporary.

### 8.2. Blocking Unnecessary Outbound Paths

Segmentation does not protect only **inbound traffic**. Outbound (*egress*) traffic from the data zone and sensitive workloads must also be evaluated. If a database has no need for direct Internet connectivity, no route or broad egress permission should be granted. Services needing updates or log shipping can go through managed, logged endpoints/proxies.

## 9. Network Segmentation Design Process

### Step 1 – Inventory Assets, Data, and Ownership

Identify servers, containers, network devices, personal devices, IoT machines, management systems, sensitive data, and related third-party vendors. You need to know the **owner**, criticality, and communication requirements of each asset. A list of subnets without knowing the workloads inside makes rules hard to maintain.

### Step 2 – Group Assets by Function and Risk Level

Divide into zones such as public/DMZ, user, application, data, guest/IoT, and management. Avoid lumping assets with different trust levels together simply because they are in the same office or the same cloud account.

### Step 3 – Build a Business Dependency Matrix

List the **required** flows for the system to function: who initiates, protocol/port, destination, service identity, privilege level, and access conditions. Account for administrative paths, DNS, NTP, monitoring, backups, and flows traversing VPNs or cloud services.

### Step 4 – Choose Policy Enforcement Points

Decide whether to use VLANs, VRFs, router ACLs, firewalls, host firewalls, security groups, NetworkPolicies, ZTNA, or a combination. The critical point is that **every relevant path** must pass through the appropriate enforcement point; a central firewall cannot filter connections between two workloads if their traffic does not traverse that firewall.

### Step 5 – Apply Default Deny via a Staged Rollout

For existing systems, measure dependencies before tightening rules. You can deploy in phases: observe, build an allowlist, test in a representative environment, apply by group, monitor, and refine. **Default deny** is the target state for undeclared flows; avoid enabling major unplanned changes that suddenly break services.

### Step 6 – Test Both Permitted and Prohibited Flows

Do not only test that the API can still reach the DB—also test **DMZ → DB**, **Guest → Management**, and other prohibited paths. Verify backup routes, bidirectional behavior, IPv6, NAT, and multi-homed machines.

### Step 7 – Monitor, Manage Exceptions, and Review Periodically

Track allow/deny logs, inter-zone traffic, rule changes, and undeclared connections. Whenever adding an application, changing subnets, creating a partner link, or provisioning new cloud resources, re-verify segmentation assumptions.

## 10. Relationship to Other Network Defense Layers

### 10.1. Firewalls, IDS, and IPS

Firewalls enforce connection permissions; IDS/IPS can detect or block certain suspicious behaviors on flows visible to their sensors. A flow on the allowlist **can still be malicious**, such as an API request containing an exploit payload. Therefore, segmentation and intrusion detection address different slices of risk.

Placing IDS at key crossings helps observe north–south and east–west traffic; for encrypted traffic, network metadata is insufficient to understand every application action. Combine with application, authentication, and endpoint logs.

### 10.2. VPN and Remote Access

A VPN creates a protected communication channel, **not a guarantee that the remote device becomes a trusted member of every segment**. VPN users should only reach authorized applications or zones; contractor accounts should not gain administrative or data access paths merely because they connected to the VPN.

### 10.3. DNS Protection

DNS is a critical application dependency. Segments can be forced to use approved resolvers, restricted from querying arbitrary external destinations unnecessarily, and monitored via DNS for suspicious domains. DNS filtering does not replace IP/identity-based connection control; attackers can use direct IPs or alternative resolution methods if a design relies solely on domain blocking.

### 10.4. Wireless Networks

Wi-Fi networks for guests, employees, and IoT devices can use separate SSIDs, VLANs, or access policies. **Different SSIDs do not guarantee segmentation** if they ultimately bridge into the same unrestricted network. Verify SSID-to-VLAN mappings, inter-zone rules, client isolation where appropriate, and access point/controller administrative permissions.

### 10.5. Application Authentication and Authorization

A rule allowing TCP 443 or 5432 only governs network reachability. The API must still verify which orders the caller is authorized to read; the database must restrict the application account; connections must be encrypted and authenticated as required. Segmentation **does not automatically fix** weak passwords, authorization flaws, or unpatched software.

## 11. Segmentation in Virtualized and Cloud Environments

### 11.1. VPC/VNet, Subnets, and Security Policies

In the cloud, resources are typically organized using VPCs/VNets, subnets, route tables, security groups, and network ACLs or equivalent mechanisms. **Route tables determine whether a path exists**, while firewalls/security groups/ACLs and service policies determine which flows are permitted. Statefulness, evaluation order, and defaults vary by platform, so always consult the documentation for the specific service used.

For example, allow only application workloads to connect to a managed database via a private endpoint or appropriate private network path. However, using a private endpoint does not automatically control all data access permissions: database authentication and service-level IAM are still required.

### 11.2. Hubs, Peering, and Hybrid Environments

Peering, transit gateways, dedicated links, and site-to-site VPNs can create paths between multiple networks. Do not assume "separate VPCs" means no lateral traffic exists if routes and policies allow connectivity through a hub. Map the entire path, especially from partner networks to management/data zones.

### 11.3. Containers and Ephemeral Workloads

In container environments, IP addresses can change as workloads are created or replaced. Policies based on **labels, workload identities, or namespaces** can be easier to maintain than static IP lists, but they are only effective when the platform enforces policies properly. Check default namespaces, ingress/egress rules, DNS egress, and pod/service traffic.

### 11.4. Do Not Overlook the Cloud Management Plane

Cloud APIs and management consoles may use HTTPS over the Internet, sitting **outside packet-filtering paths between internal subnets**. Therefore, control IAM, MFA, privileged accounts, audit logs, and deployment permissions. Workload microsegmentation does not automatically protect the entire cloud control plane.

## 12. Mistakes That Defeat Segmentation

| Design / Configuration Mistake | Potential Impact | Remediation |
| --- | --- | --- |
| Creating VLANs but enabling unrestricted routing | Zones can still connect broadly | Add policy at router/firewall or workloads |
| An `any/any` rule between two zones | One compromised host has many reachable targets | Narrow source–destination–service to actual needs |
| Filtering ingress only, ignoring egress | Workloads can make overly broad outbound connections | Identify dependencies and control outbound paths too |
| Uninventoried secondary routes, VPNs, or peering | Bypasses intended enforcement points | Inventory routes, tunnels, gateways, and test paths |
| Dual-homed server bridging two zones with unintended forwarding | Creates an out-of-design network bridge | Remove the bridge or restrict and monitor forwarding |
| Perimeter firewall only, ignoring east–west | Hosts in the same zone/cluster can connect arbitrarily | Host firewalls, distributed firewalls, microsegmentation |
| Forgetting IPv6 | IPv6 flows may not undergo the same IPv4 policy | Synchronize dual-stack policies or manage IPv6 explicitly |
| Ignoring NAT or asymmetric routing | Rules mismatch or stateful firewalls erroneously drop traffic | Verify pre/post-NAT IPs, forward paths, and return paths |
| Allowing entire shared services broadly | DNS, backup, monitoring become wide cross-zone bridges | Restrict exact endpoints, connection directions, and identities |
| No logging, no exception reviews | Stale rules persist long-term and hinder investigation | Log, set exception expirations, enforce change management |
| Testing only permitted directions | Prohibited paths may remain open undetected | Write negative tests for every critical boundary |

Do not rely solely on testing "whether two machines can ping each other." ICMP may be blocked while TCP is allowed, or vice versa. To verify segmentation, test the **actual target service**, connection direction, and application state.

## 13. Testing and Monitoring Segmentation

### 13.1. Test Planning

Each test case should include: test ID, source host, destination address/identity, protocol/port, expected result, authorization to test, timestamp, observed result, and log evidence. Perform tests only in authorized environments; tests affecting production must follow approved plans and guardrails.

Example based on the architecture in Section 6:

| ID | Source | Destination | Test | Expected |
| --- | --- | --- | --- | --- |
| T-01 | Internet client | Reverse proxy 10.10.10.10 | HTTPS 443 via public entry point | Allowed, valid TLS |
| T-02 | Reverse proxy | Order API 10.10.20.15 | TCP 8443 and service authentication | Allowed when valid |
| T-03 | Order API | PostgreSQL 10.10.30.5 | TCP 5432 and granted query rights | Allowed per business logic |
| T-04 | Reverse proxy | PostgreSQL 10.10.30.5 | TCP 5432 | Denied |
| T-05 | Guest 10.10.50.0/24 | Bastion 10.10.99.10 | TCP 22 | Denied |
| T-06 | Non-application host | PostgreSQL 10.10.30.5 | TCP 5432 | Denied |
| T-07 | Bastion 10.10.99.10 | Authorized application server | TCP 22 | Allowed after authentication |

**Note on T-01:** `10.10.10.10` is an illustrative internal address; on the Internet, users typically connect via the corresponding public IP, domain name, NAT, or load balancer. Test the actual exposed entry point rather than inferring direct Internet reachability from a private address.

### 13.2. Illustrative Commands in an Authorized Lab Environment

On Windows, you can check TCP reachability to a test target:

~~~powershell
Test-NetConnection -ComputerName 10.10.20.15 -Port 8443
~~~

On Linux, if netcat is installed, you can test a TCP handshake:

~~~bash
nc -vz -w 3 10.10.20.15 8443
~~~

These commands **only test network-level connectivity** and may generate logs on the target system. A successful connection does not prove a user is authorized to call the API; a failed connection could also result from a stopped service, routing issue, or firewall. Always correlate with application state and enforcement-point logs.

### 13.3. Observing and Diagnosing Failures

If a connection is unexpectedly denied, check:

1. Are source/destination IPs and subnets correct, especially pre/post-NAT?
2. Do forward and return paths traverse the expected firewall or gateway?
3. Does the actual rule match protocol, port, initiation direction, and IPv4/IPv6 addresses?
4. Does a host firewall or security group have its own rules?
5. Is the destination listening on the service, and does the application require additional authentication?
6. Are there allow/deny events, resets, timeouts, or TLS errors in logs?

For a prohibited test case that **succeeds**, prioritize determining how the path bypassed controls; do not simply edit a firewall rule without confirming whether packets actually traverse that firewall.

### 13.4. Tracking Metrics

To evaluate segmentation progress, track the percentage of assets with owners, percentage of declared flows, count of overly broad rules, overdue exceptions, negative test pass rate, and number of out-of-matrix connections detected. Metrics must include verifiability and measurement scope rather than merely counting VLANs or firewall rules.

## 14. Scenario: A Compromised IoT Device

An office has numerous cameras, printers, and sensors. Suppose an IoT device in the guest/IoT zone is compromised and attempts to access the order storage system.

**If the network is flat or rules are overly broad:** the device can see many hosts, reach unrelated service ports, and attempt further exploitation, increasing lateral movement risk.

**If segmented properly:** the IoT device is only permitted to connect to an approved management gateway or cloud service. Flows such as IoT → Application, IoT → Data, and IoT → Management are blocked per the matrix. Blocked connection logs can provide indicators for investigation.

**Residual risk:** if a management gateway shared by both IoT and business systems is compromised, it can become a bridge. Therefore, inspect policies from the gateway to other zones, service-to-service authentication, and the gateway's own privileges.

**Lesson:** segmentation eliminates unnecessary paths and shrinks the blast radius; application protection, identity, and monitoring remain essential at permitted boundary crossings.

## 15. Self-Check Questions and Exercises

### Question 1

Why is creating VLAN 10 for users and VLAN 20 for databases insufficient to conclude the database is isolated?

**Hint:** VLANs separate Layer 2 domains; if inter-VLAN routing allows unrestricted connectivity, users still have a path to reach the database. Check L3/L4 policies and application authorization.

### Question 2

The API in the application zone is allowed to call PostgreSQL in the data zone. Does that grant the reverse proxy in the DMZ permission to call PostgreSQL directly?

**Hint:** No. Each boundary-crossing flow has its own policy; connection permissions are not transitive.

### Question 3

The Internet perimeter firewall blocks all external SSH. Why is it still necessary to control SSH between internal servers?

**Hint:** An internal machine can be compromised; east–west connections and administrative access are lateral movement paths that must be restricted.

### Question 4

Is an encrypted VPN with MFA enough to allow employees access to the entire management network?

**Hint:** No. VPN and MFA help protect the entry path; access to specific assets, device identity, roles, and administrative sessions must still be controlled.

### Question 5

A Kubernetes policy was created, yet all pods can still connect to each other. What needs to be checked?

**Hint:** Does the CNI enforce NetworkPolicy, do selectors match labels/namespaces, does the policy apply to ingress or egress, and are there other connection paths outside the policy's scope?

### Design Exercise

Design a network for an enterprise with **Web, API, Database, employees, guest Wi-Fi, IoT, and an administrative bastion**. Do the following:

1. Divide into at least five trust zones and list the asset groups in each zone.
2. Draw a path diagram from external users to business data.
3. Write at least **five allow rules with rationale** and **three critical deny rules**.
4. Identify three lateral movement attack paths if an IoT device or user machine is compromised.
5. Propose three negative tests and the log types to inspect to confirm policies are active.

Check your design against the principle: **every connection path must have a business need, an enforcement point, and test evidence**. If a flow lacks a clear reason, clarify with the system owner before opening access.

## 16. Key Takeaways

- **Network segmentation is dividing a network and controlling traffic between parts**, reducing unnecessary reachability and incident blast radius.
- **VLANs, subnets, or VPCs only create structure.** Actual isolation depends on routing, firewalls/ACLs, host policies, and other connectivity paths.
- **Allow strictly by business need, deny the rest by default.** Account for inbound, outbound, east–west connections, and administrative paths.
- **Microsegmentation** narrows policies down to workloads, application groups, or identities, which is especially useful when services share infrastructure.
- **Segmentation must be combined with authentication, authorization, DNS protection, VPN, IDS/IPS, and application security.** Even a permitted connection can be abused.
- **Always test both permitted and prohibited paths**, verifying IPv4/IPv6, VPN/cloud peering, NAT, backup routes, and points that might bypass the firewall.
- **The problem to solve is actual risk and connectivity paths**, not the number of VLANs created.
