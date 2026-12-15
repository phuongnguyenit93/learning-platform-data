# Physical and Logical Segmentation

**Network segmentation** is the practice of dividing infrastructure into zones with **clear connectivity boundaries and access policies**. The goal is to ensure devices communicate only with the systems they need, limit the blast radius when a component is compromised, and establish manageable traffic observation points. The two foundational approaches are **physical segmentation** and **logical segmentation**.

Within the **SECURITY_NETWORK_SECURITY** module, segmentation is a vital part of defense in depth, working alongside firewalls, VPNs, Network Access Control (NAC), IDS/IPS, DNS protection, wireless security, and cloud network controls. When analyzing traffic or threat modeling, the questions to answer are: **which zone is allowed to talk to which zone, over which path, using which protocol, and what enforces that decision?**

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Distinguish between physical and logical segmentation by **infrastructure, enforcement point, cost, and isolation level**.
2. Explain the roles of **VLANs, subnets, VRFs, ACLs, firewalls, overlays, and microsegmentation**.
3. Diagram **north–south** and **east–west** access flows, identifying trust boundaries and lateral movement risks.
4. Design a policy matrix structured by **source – destination – service – condition**, prioritizing least privilege.
5. Verify a segmentation design using configurations, routing tables, logs, and authorized connectivity tests.
6. Recognize pitfalls such as **treating a VLAN as a firewall**, routing that leaks across zones, or filtering only at the Internet perimeter.

## 2. Why Is Network Segmentation Necessary?

Suppose a company has user machines, internal APIs, databases, IoT devices, management systems, and a guest network. If every component can reach every other component, a malware-infected laptop can easily probe servers, management appliances, or cameras unrelated to its work.

Segmentation aims to eliminate **unnecessary** communication paths. A sound design supports:

- **Limiting lateral movement:** a compromised device cannot freely access other machines just because it sits on the corporate network.
- **Protecting critical data:** the database zone accepts access only from authorized applications rather than every employee machine.
- **Separating trust levels:** guests, personal devices (BYOD), IoT, management workstations, and production services have distinct policies.
- **Creating control and monitoring points:** firewalls, ACLs, IDS/IPS, or workload policies can log flows crossing boundaries.
- **Reducing operational blast radius:** broadcast issues, configuration errors, or misbehaving devices can be contained within a portion of the infrastructure depending on design.
- **Supporting operations and auditing:** explaining who may access which systems and why.

**Segmentation does not replace authentication or patching.** If a permitted service has a vulnerability, risk remains. Segmentation only reduces exploitable paths; it must be combined with host hardening, identity controls, encryption, and monitoring.

## 3. Physical Segmentation: Separating via Physical Infrastructure

**Physical segmentation** uses separate hardware or transmission links to create boundaries between network domains. Depending on requirements, this can isolate switches, cabling, routers, WAN links, security appliances, and even racks or physical locations.

Conceptual example:

~~~text
         BUSINESS NETWORK              SPECIALIZED DEVICE NETWORK

   [Employee Laptop]                   [OT Controller]
            │                                   │
     [Dedicated Switch A]                [Dedicated Switch B]
            │                                   │
     [Router/Firewall A]                 [Dedicated Gateway B]
            │                                   │
      Enterprise Network                Restricted Ops Network

        No direct cross-connection by design.
~~~

If no data path exists between the two domains, IP traffic cannot travel directly from one to the other via normal routing. However, **actual physical isolation depends on every existing connection**: a dual-homed machine, administrative access link, modem, secondary Wi-Fi, backup device, or USB drive can create an unintended bridge. Therefore, do not conclude an environment is "air-gapped" merely because two networks use separate switches.

### 3.1. Application Examples

- **Out-of-band (OOB) management network:** management ports of network devices or servers traverse a dedicated management switch/link with controlled accounts and access methods.
- **Industrial/OT systems or safety equipment:** may require separate physical networks due to compatibility, operational demands, or incident impact.
- **High-risk test environments:** test equipment and uplinks are separated to limit impact on production.
- **Infrastructure with special isolation requirements:** certain assets require dedicated transmission resources and appliances to reduce shared dependencies.

### 3.2. Advantages and Limitations

| Strengths | Limitations and Costs |
|---|---|
| Boundaries are easy to identify via specific devices, ports, and cables | Requires additional switches, cables, routers, space, power, and operational capacity |
| Reduces reliance on shared configurations like VLANs/VRFs on the same hardware | Scaling or moving assets may require physical changes |
| Can reduce the impact of certain misconfigurations or software bugs on shared hardware | Does not eliminate misconfigurations on devices within each domain |
| Well-suited for certain OOB network and sensitive system requirements | Must still inspect side connections, remote management, backups, and dual-network users |

**Separate switches do not guarantee separate security domains.** If two switches connect to a router allowing unrestricted routing, hosts on both sides can still communicate. Separate cabling creates a physical boundary, but **connectivity policies** at every interconnection determine what can cross it.

## 4. Logical Segmentation: Partitioning Shared Infrastructure

**Logical segmentation** uses configuration or virtualization mechanisms to divide shared physical infrastructure into distinct traffic and privilege domains. A separate physical switch is not required for every asset group.

Commonly combined mechanisms:

| Mechanism | Primary Function | Limitations to Understand |
|---|---|---|
| **VLAN (IEEE 802.1Q)** | Separates Layer 2 Ethernet broadcast domains on supported devices | **VLANs do not block inter-VLAN routing by themselves**; L3 controls are required |
| **IP subnet** | Defines address scope and Layer 3 routing rules | Different subnets do not guarantee blocked access if the router permits it |
| **VRF (Virtual Routing and Forwarding)** | Maintains independent routing tables on the same router/supported device | Route leaking, service connections, or misconfigurations can allow inter-VRF communication |
| **ACL (Access Control List)** | Permits/denies by source, destination, protocol, port, and device-supported attributes | Interface/direction scope, rule order, and default policy must be clear |
| **Stateful firewall** | Enforces policy and tracks session state at boundaries | May miss flows taking alternative paths or intra-zone traffic bypassing the firewall |
| **VXLAN / overlay networking** | Carries logical networks over IP, common in data centers/cloud | Overlays do not inherently create security policies; connectivity and routing must still be controlled |
| **Cloud security group / NSG / NACL** | Policy per network interface, subnet, or resource depending on platform | Differ in stateful/stateless behavior, traffic direction, and scope |
| **Microsegmentation** | Grants granular permissions between workloads, VMs, containers, or services | Requires inventory, consistent identity/labels, change control, and full path coverage |

Logical diagram on a shared switching infrastructure:

~~~text
                    [Shared Physical Switch]
                       │      │       │
                  VLAN 10  VLAN 20  VLAN 30
                  Employee  Server   Guest
                       │      │       │
                       └──────┴───────┘
                              │
                  [L3 Gateway / Firewall]
                              │
            Decides traffic between zones via
              ACLs, routes, state, and policy
~~~

**Do not equate VLANs, subnets, and security zones.** One VLAN often maps to one IPv4/IPv6 subnet in simple designs, but that is an **implementation convention**, not a mandatory rule. A **security zone** is a group of assets sharing the same trust policy; a zone may span multiple VLANs/subnets and be enforced at multiple points.

### 4.1. VLANs Separate Broadcast Domains, Not Create Firewalls

VLAN 10 and VLAN 20 normally do not exchange Layer 2 frames directly like hosts in the same VLAN. However, if a router or Layer 3 switch has interfaces in both VLANs and permits routing between them, hosts in VLAN 10 **can still send IP traffic to VLAN 20**.

~~~text
Host A (VLAN 10)                        Server B (VLAN 20)
        │                                      ▲
        ▼                                      │
    [Switch] ──> [Inter-VLAN Routing] ─────────┘
                        │
             ACL/firewall inspection?
                        │
                Yes: apply policy.
                No: routes normally.
~~~

The enforcement point may be an SVI on a Layer 3 switch, a router, a firewall, or a distributed network platform. Designs must specify **what inspects, in which direction, and what the default rule is**, rather than just listing VLANs.

### 4.2. VRFs, Routing Domains, and Cross-Connection Points

VRFs typically allow a single router to maintain multiple independent routing tables. For instance, routes to the management network do not appear in the guest VRF unless configured to connect or share routes.

However, **route leaking** between VRFs, connections via a centralized firewall, shared services, or tunnels can open cross-zone traffic paths. Reviewing routing tables and cross-connection points is mandatory during real-world assessments.

### 4.3. Microsegmentation Goes Down to the Workload

Traditional segmentation typically focuses **between VLANs, subnets, or zones**. Microsegmentation adds policies **between workloads**, even those sharing the same subnet.

Three-tier system example:

~~~text
       [Web/API workload] ── TLS :8443 ──> [Application workload]
                                                │
                                         DB TCP :5432
                                                ▼
                                          [Database]

       [Employee laptop] ── MUST NOT go directly ──> [Database]
       [Other workload]  ── MUST NOT go directly ──> [Database]
~~~

Policies can be enforced at host firewalls, hypervisors, virtual switches, compatible Kubernetes NetworkPolicies/CNIs, or service gateways. **Not all container policies restrict both ingress and egress by default**, and effectiveness depends on CNI/platform support. Verify that policy is enforced at the right point, covering both request and response directions.

## 5. Comparing Physical and Logical Segmentation

| Criterion | Physical Segmentation | Logical Segmentation |
|---|---|---|
| **How boundaries are created** | Dedicated hardware, links, or appliances | VLAN/VRF configs, routes, ACLs, firewalls, overlays, workload policies |
| **Resource usage** | Can separate switches/routers/cabling | Typically shares part of the physical infrastructure |
| **Scaling flexibility** | Changes may require provisioning hardware and cabling | Usually easier to scale via configuration management and automation |
| **Direct cost** | Often increases hardware, space, and operational overhead | Reduces dedicated hardware needs but increases policy management demands |
| **Notable misconfigurations** | Cross-connections, dual-homed hosts, uninventoried side links | Bad trunks, route leaking, overly broad ACLs, incomplete workload policy coverage |
| **Inspection points** | Cabling diagrams, interfaces, uplinks, gateways, and all links | VLANs/VRFs, route tables, policies, firewall rules, security groups, and actual flows |
| **Protection limits** | Risk remains from operators, intermediate devices, management paths | Still depends on device software, configuration quality, and proper enforcement placement |
| **Common use cases** | OOB management, sensitive OT, specialized environments | Campus, guest/employee Wi-Fi, data centers, cloud, microservices |

**Neither option is universally more secure in all situations.** Separate physical hardware with broad management access can be less secure than a strictly controlled logical system. Conversely, specialized systems may require hardware isolation to reduce shared dependencies. Many organizations use a **hybrid approach**: separating critical OOB/OT networks physically while dividing business networks into multiple logical zones.

## 6. North–South and East–West Traffic: Which Directions Need Segmentation?

Two concepts help identify where policies should be placed:

- **North–south traffic:** traffic entering or leaving a domain or data center, e.g., Internet ↔ public application, employee machine ↔ SaaS service. Boundary definitions depend on the architecture.
- **East–west traffic:** traffic between machines/workloads within the same infrastructure domain, e.g., API ↔ database, pod ↔ pod, host ↔ host.

~~~text
                     [Internet]
                         │
                 North–south traffic
                         │
                 [Perimeter Firewall]
                         │
         ┌───────────────┼────────────────┐
         │               │                │
      [API 1] <── east–west ──> [API 2]   [Logging]
         │               │                │
         └──────────────> [Database] <────┘
                 East–west policy
~~~

A perimeter firewall only inspects traffic that **passes through it**. If API 1 and API 2 can communicate directly internally without traversing an enforcement point, a perimeter firewall rule cannot control that flow. Therefore, consider host firewalls, microsegmentation, or routing designs that force traffic through an internal firewall.

**Permitted traffic does not equal application-level authentication.** TLS/mTLS, service identity management, and authorization remain necessary, especially for east–west traffic between workloads.

## 7. Designing Segmentation Around Assets and Business Flows

Instead of starting with "how many VLANs do we need?", start with **assets, data flows, and risk**.

### Step 1. Inventory and Group Assets

Document machine types, owners, environments, locations, and data sensitivity. For example:

| Asset Group | Data or Function | Protection Priority |
|---|---|---|
| Employee machines | Access business applications | Medium to high, depending on user privileges |
| Application APIs | Process user requests and backend logic | High |
| Databases | Store business data or sensitive information | High |
| Admin / jump hosts | Access operational systems | Very high |
| IoT, printers, cameras | Specialized device functions | Environment-dependent; usually need restricted communication |
| Guest network | External devices | Untrusted for internal access |

### Step 2. Map Required Paths

For each application, ask:

1. **Who initiates** the connection?
2. **To where**, by which DNS name, IP, port, and protocol?
3. Which VPN, gateway, load balancer, firewall, or NAT does the path traverse?
4. Which flows are **required for operations**, and which only exist due to legacy broad rules?
5. How is session return traffic handled by stateful devices?
6. Is there IPv6 traffic, backup paths, or management, backup, monitoring, or software update flows?

### Step 3. Identify Trust Boundaries

Examples: guest ↔ corporate, employee ↔ server, application ↔ database, production ↔ development, management ↔ production, on-premises ↔ cloud.

Boundaries need clear **inspection points**, such as switch ACLs, inter-VLAN firewalls, host firewalls, cloud security groups, or identity-aware proxies. If a path can bypass the inspection point, policy at that point is insufficient.

### Step 4. Build an Access Matrix

An access matrix represents **permitted and prohibited flows**, serving as the basis for configuration and testing.

| Source | Destination | Protocol/Port (example) | Decision | Rationale |
|---|---|---|---|---|
| Internet | Public reverse proxy | TCP/443 | Allow | Serve public HTTPS |
| Internet | Database | Any direct connection | Deny | DB is not a public service |
| Employee network | Internal API | TCP/443 | Policy-based allow | Authenticated business access |
| Employee network | Database | TCP/5432 | Deny | Only application workloads may connect to DB |
| Application workload | Database | TCP/5432 | Identity/source-based allow | App-to-data tier communication |
| Admin jump host | Managed servers | SSH TCP/22 or appropriate admin channel | Controlled allow | Administration via authenticated point |
| Guest network | Internal network | Any direct connection | Deny | No business need to reach internal resources |
| IoT cameras | Video recording server | Defined application port | Restricted allow | Transmit data only to management system |

**Ports in the table are examples**, not universal across all applications. Supporting connections like DHCP, DNS, NTP, monitoring, PKI/OCSP/CRL, updates, or backups may need to be added to the matrix after verifying actual needs.

### Step 5. Apply Default Deny and Document Exceptions

Policies should aim for **deny by default** between zones, then open only needed flows. Each rule should specify source, destination, service, direction, owner, rationale, exception expiration if applicable, and approval evidence. With stateful firewalls, return traffic for valid sessions is typically allowed automatically; avoid creating overly broad bidirectional rules when the platform does not require them.

## 8. Reference Segmentation Architecture for a Small Organization

Suppose a company designs the following zones on a logical system, along with a separate device management path:

~~~text
                      Internet
                         │
                 [Edge Firewall]
                         │
             +-----------+------------+
             |                        |
         [DMZ/Web]                [VPN Gateway]
             |                        |
             +------[Internal Firewall]+
                           │
            +--------------+------------------+
            |              |                  |
      [Employee]       [Application]     [Management]
      VLAN 10          VLAN 20           VLAN 40
                           │
                    [Database Zone]
                       VLAN 30

      [Guest VLAN 50] ──> Internet only (per policy)
      [IoT VLAN 60]   ──> Designated management devices

      [Dedicated OOB Switch] ──> Device management ports
      (With separate access policies and admin accounts)
~~~

**Lab addressing example** using RFC 1918 ranges, not real production information:

| Zone | Sample VLAN | Sample IPv4 Subnet | Purpose |
|---|---:|---|---|
| Employee | 10 | 10.20.10.0/24 | Employee laptops |
| Application | 20 | 10.20.20.0/24 | Application services |
| Database | 30 | 10.20.30.0/24 | Database management systems |
| Management | 40 | 10.20.40.0/24 | Admin machines and jump hosts |
| Guest | 50 | 10.20.50.0/24 | Guests and restricted BYOD |
| IoT | 60 | 10.20.60.0/24 | Cameras, printers, specialized devices |

Distinguish **link separation** from **enforcement placement**: VLANs may share a single physical trunk while a firewall controls inter-VLAN traffic. If inter-VLAN routing occurs directly on an L3 switch before reaching the firewall, equivalent ACLs or a design forcing traffic through the right inspection point must be in place.

### Example Policy Expression by Business Intent

~~~yaml
# Policy illustration example; not a directly usable config
# for a specific firewall or network appliance.
rules:
  - source_zone: employee
    destination_zone: application
    service: tcp/443
    action: allow
    reason: user-facing-api
  - source_zone: application
    destination_zone: database
    service: tcp/5432
    action: allow
    reason: application-database
  - source_zone: guest
    destination_zone: internal
    service: any
    action: deny
    reason: guest-isolation
  - source_zone: any
    destination_zone: database
    service: any
    action: deny
    reason: default-isolation
~~~

This is a **policy concept**, not a copy-pasteable configuration. Processing order, specific exceptions, rule priority, NAT, stateful behavior, and deployment syntax depend on each device. In particular, broad catch-all rules at the end must be checked so they do not inadvertently block legitimate application flows due to rule order or group handling.

## 9. Segmentation in Cloud and Container Environments

In the cloud, network zones typically use **VPCs/VNets, subnets, route tables, security groups/NSGs, NACLs, cloud firewalls, private endpoints, VPNs, and dedicated links**, depending on the platform. Separating subnets is an organizational structure, **not self-evident proof that resources cannot reach one another**.

Points to inspect:

- **Routing:** two subnets in the same VPC/VNet can have internal paths; peering, transit gateways, or VPNs can expand connectivity.
- **Network policy:** security groups and NACLs can apply at different scopes, with stateful/stateless behavior differing by platform.
- **Workload identity:** a VM/container with a permitted private IP still needs service authentication and application authorization.
- **Private service connectivity:** private endpoints restrict the network path but still require service-level permissions and proper DNS.
- **Egress:** blocking only inbound traffic does not stop a compromised workload from exfiltrating data over permitted egress paths.
- **Internal traffic:** traffic between VMs/pods may bypass perimeter firewalls if distributed controls are not designed.

### Containers and Kubernetes

In a Kubernetes cluster, a **namespace** is a mechanism for grouping resources and administrative permissions; it **does not isolate all pod-to-pod networking by default**. For microsegmentation, design **NetworkPolicies** or CNI platform policies and ensure the network plugin supports enforcement.

Conceptual illustration:

~~~text
Namespace: frontend   ── allowed ──> API service TCP/8443
Namespace: analytics  ── blocked ──> DB service TCP/5432
API workload          ── allowed ──> DB service TCP/5432
Others                ── default deny per policy
~~~

Some policies apply only to pod traffic and do not uniformly govern all traffic from hosts, nodes, or flows through external cluster services. Understand the actual implementation and verify both **ingress** and **egress**, DNS, health checks, and administrative components before claiming isolation.

## 10. Connecting Segmentation with NAC, Firewalls, VPN, and IDS/IPS

| Defense Layer | Role in Segmentation | Key Considerations |
|---|---|---|
| **Network Access Control (NAC), 802.1X** | Authenticates users/devices and can assign roles/VLANs/ACLs | VLAN assignment is only part of it; inter-VLAN permissions still need policies |
| **Firewall/ACL** | Decides which traffic may pass between zones or workloads | Ensure traffic actually traverses the enforcement point; control backup paths too |
| **VPN / branch links** | Provides authenticated/encrypted transport per configuration between sites | Tunnels may open routes into multiple zones; internal permissions must still be restricted |
| **IDS/IPS** | Monitors or blocks flows crossing observation points | Needs east–west visibility; out-of-path IDS misses unmirrored flows |
| **DNS security** | Controls resolvers, destination names, and some access indicators | DNS does not replace ACLs; check IP literals, IPv6, and alternative egress paths |
| **Wi-Fi isolation** | Separates employee, guest, and IoT networks by SSID/VLAN/role | Multiple SSIDs do not guarantee proper segmentation if the gateway allows cross-talk |
| **Cloud security policy** | Segments by subnet, interface, or workload label | Rules are platform-dependent; inspect routes, peering, and egress |

No single defense can replace all others. **Firewalls do not authenticate machines on their own**, **NAC does not govern every application permission**, **VPNs do not make endpoints secure**, and **IDS cannot see traffic outside sensor placement**.

## 11. Risks and Bypass Paths That Break Segmentation Boundaries

Risk modeling should evaluate both misconfigurations and abuse of legitimate paths:

| Scenario | Why It Poses Risk | Mitigation |
|---|---|---|
| **Broad inter-VLAN routing** | VLANs isolate L2, yet the router connects all subnets | Zone-based ACLs/firewalls; default deny unapproved flows |
| **Misconfigured trunk/native VLAN or switch** | Can place traffic in unintended VLANs or enable L2 attacks | Restrict allowed VLANs on trunks, disable trunking on access ports, avoid uncontrolled native VLANs |
| **Route leaking across VRFs/VPCs** | Cross-connections make isolated domains visible to each other | Inspect route tables, peering, transit, and source/destination policy rules |
| **Dual-homed host / jump host** | A machine connected to two zones can act as a relay | Hardening, disable unneeded IP forwarding, control and log admin sessions |
| **Any-to-any rules or stale exceptions** | Erodes segmentation goals over accumulated changes | Rule owners and exception expirations, periodic reviews, prune unused rules |
| **Overly broad VPN access** | A remote user can reach many subnets beyond need | Role-based access, restrict routes/services, MFA, and logging |
| **East–west traffic bypassing firewalls** | Central controls cannot see intra-zone traffic | Host firewalls, microsegmentation, or architectures forcing traffic through filters |
| **IPv4-only rules** | IPv6 may provide access outside IPv4 policies | Inventory dual-stack, check IPv6 firewalls/ACLs/ND/RA |
| **Overlooked management/backup/monitoring paths** | Operational services create channels outside application paths | Model all administrative and supporting service paths |
| **Over-privileged accounts/applications** | Attackers abuse legitimately permitted flows | mTLS, authorization, key management, EDR, application least privilege |

**Secure segmentation must also control "permitted" flows.** If an API is allowed to connect to a database, compromising the API can still endanger data. Limiting DB account privileges, filtering queries in the application, and monitoring behavior must be done in parallel.

## 12. Phased Rollout and Change Management

Splitting a network into segments without understanding business flows can cause severe outages. A controlled rollout process:

1. **Discovery:** identify assets, owners, applications, dependencies, Internet/VPN/backup paths, IPv4/IPv6, and administrative flows.
2. **Baseline collection:** flow logs, firewall logs, switch/router route tables, DNS, inventory data, and actual configs; distinguish active needs from obsolete legacy flows.
3. **Propose zones and policies:** define zones, paths, and enforcement points; build an access matrix including return traffic and exceptions.
4. **Pilot in lab or small scope:** verify both traffic that must pass and traffic that must be blocked.
5. **Incremental deployment:** use change control, schedule windows, monitor error rates, and maintain a rollback method in case of disruption.
6. **Post-change monitoring:** check drop/allow logs, DNS errors, application connectivity, health checks, latency, and failover paths.
7. **Periodic review:** tighten broad rules, retire old exceptions, update the matrix when applications change, and re-verify after network upgrades.

For OT systems and hard-to-patch devices, combine operational safety assessments with system owner input; do not abruptly deploy ACL changes or active scans that could disrupt production processes.

### When Services Must Be Shared Across Zones

Some services are used by multiple zones, such as DNS resolvers, NTP, software updates, identity providers, logging, PKI, backups, or configuration management. Place them in a **shared services zone** with specific rules per source group, rather than opening free communication across all zones.

For example, the guest network may use an approved resolver, but must not use DNS paths as a bridge to management systems. Consider both protocol and application rights: allowing TCP/443 to a shared service does not mean all APIs on that service should be accessible.

## 13. Verifying Segmentation Effectiveness

A design is only meaningful when you can verify that **permitted paths work** and **prohibited paths are blocked at the control point**.

### 13.1. Inspecting Configurations and Paths

In authorized administrative environments, read the following sources:

- **Switch:** VLAN membership, trunk allowed VLANs, access ports, MAC tables, SVIs, and interface ACLs.
- **Router/L3 switch:** interfaces, route tables, VRFs, route leaking, default routes, inter-zone policies.
- **Firewall:** security zones, source/destination, port/service, rule order, rule hit counts, sessions, and allow/deny logs.
- **Cloud:** subnets, route tables, peering/transit, security groups/NSGs, NACLs, firewalls, private endpoints.
- **Endpoint:** host firewall, listening service state, IPv4/IPv6 addresses, and local routes.

Examples of **read-only** commands on a Linux host you administer:

~~~bash
ip -br addr           # Interfaces and network addresses
ip route              # IPv4 routing table
ip -6 route           # IPv6 routing table
ss -lnt               # Listening TCP sockets
~~~

On Windows:

~~~text
ipconfig /all
route print
netstat -ano
~~~

These commands only show the perspective of the host being inspected; they **cannot verify the entire infrastructure's** VLAN/VRF/firewall policies on their own.

### 13.2. Testing the Access Matrix in an Authorized Lab

Suppose the lab uses test applications and hosts in sample subnets:

| Test Source | Test Destination | Expected | Evidence to Record |
|---|---|---|---|
| Employee | API TCP/443 | Allow | Successful connection, firewall log, and application auth |
| Employee | Database TCP/5432 | Deny | Blocked at expected rule, corresponding log |
| Guest | Internal API TCP/443 | Deny | Cannot connect, deny log or route/policy confirmation |
| Application | Database TCP/5432 | Allow | Connected from approved workload; DB requires authentication |
| IoT | Admin machine TCP/22 | Deny | ACL/firewall blocks; no exception path |
| Jump host | Managed server TCP/22 | Conditional allow | Valid admin account, session log, and matching ACL |

Note that **a timeout alone is not enough to prove a firewall blocked traffic per policy**. A missing route, powered-off host, or non-listening service also causes timeouts. Always check enforcement-point logs, actual routes, and service configuration to confirm the exact cause.

### 13.3. Recording a Test Result

~~~text
Test ID:      SEG-EMP-DB-01
Time:         [timestamp + timezone]
Source:       Employee VLAN / test IP
Destination:  Database IP / TCP 5432
Expected:     DENY
Observed:     [actual result]
Route:        [verified path]
Policy hit:   [rule/ACL ID, allow or deny]
Evidence:     [logs, packet capture, service check]
Result:       PASS / FAIL / INCONCLUSIVE
Owner:        [responsible person]
~~~

The **INCONCLUSIVE** status is critical when evidence is insufficient. Do not mark PASS simply because a connection attempt failed if you have not confirmed it reached the intended control point.

## 14. Real-World Scenario: Guest Network Reaching an Internal API

**Hypothetical scenario:** An organization places its guest network on VLAN 50 and an internal API on VLAN 20. Policy explicitly states **guest → internal = DENY**. During an approved periodic check, operations finds a guest machine successfully connecting to the API on TCP/443.

**Initial observed data:**

~~~text
Guest:        10.20.50.25/24
API:          10.20.20.10:443
Expected:     DENY
Observed:     TCP/TLS connection succeeded
Network:      Shared L3 switch and perimeter firewall
~~~

This event indicates the **intended policy may not be enforced on the actual path**, though the root cause is not yet confirmed. Investigation steps:

1. **Verify actual source and destination:** is the client truly in VLAN 50? Does the domain resolve to a reverse proxy rather than the internal IP?
2. **Inspect routes:** is the guest → API path routed directly on the L3 switch's SVIs, **bypassing the perimeter firewall**?
3. **Locate enforcement points:** which SVI ACL, VRF, internal firewall, or host firewall was intended to block the flow?
4. **Check policies:** is an allow rule overly broad, or is there NAT or an exception allowing this flow?
5. **Assess impact:** what assets exist in the internal zone, does the API enforce authentication and authorization, and is there evidence of unauthorized data access?
6. **Remediate under change control:** place rules on the actual path while preserving needed DHCP/DNS/Internet paths for guests; verify impact and rollback capability.
7. **Retest:** confirm guest → API is blocked, employee → API still works, and logs record the expected rule match.

If the cause is inter-VLAN routing bypassing the firewall, adding a rule solely to the **Internet perimeter firewall** will not fix the issue. Enforcement must occur on **the path traffic actually traverses**, or routing architecture must be changed to force traffic through the inspection point.

### Self-Check Questions

1. Why is splitting a network into two VLANs insufficient to guarantee they cannot access each other?
2. Can a router with two separate VRFs that have route leaking be considered completely isolated?
3. When should dedicated physical infrastructure be considered instead of logical segmentation alone?
4. Why can testing "blocked" connections solely via timeouts lead to false conclusions?
5. In a typical data center, is API ↔ database north–south or east–west traffic?
6. How do the roles of NAC, firewalls, and application authentication differ in protecting data?
7. Why must IPv6, VPN/backup paths, and failover routes be included in the segmentation matrix?

## 15. Core Takeaways

**Physical segmentation** builds boundaries via separate hardware and links; **logical segmentation** partitions shared infrastructure using VLANs, VRFs, subnets, firewalls, ACLs, overlays, or workload policies. **VLANs primarily separate Layer 2 domains; IP reachability still depends on routing and Layer 3+ policies.** Both approaches can be combined to fit risk levels and operational needs.

Effective network segmentation begins with **assets, data flows, trust boundaries, and a least-privilege matrix**, then places controls right where traffic passes. Inspect both **north–south** and **east–west** traffic, verify IPv4/IPv6, VPNs, shared services, cloud, and management paths. **Only declare segmentation successful after testing both permitted and denied paths, backed by evidence from active routing and enforced policies.**
