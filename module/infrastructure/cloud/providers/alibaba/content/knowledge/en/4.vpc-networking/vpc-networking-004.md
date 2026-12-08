# Security Groups, Network ACLs, and Network Segmentation Principles on Alibaba Cloud

## 1. Objectives and Context

In the **VPC Networking Fundamentals** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, learners design Alibaba Cloud infrastructure for applications using ECS, OSS, databases, containers, serverless, and event services. Creating a **Virtual Private Cloud (VPC)** and **vSwitches** only solves addressing and connectivity. To keep the infrastructure secure, you must explicitly specify **which traffic flows are permitted** from one component to another.

This lesson explains two key traffic-filtering mechanisms:

- **Security Group (SG):** controls inbound and outbound traffic for supported network resources/connection points, notably ECS instances and elastic network interfaces (ENIs).
- **Network Access Control List (network ACL / NACL):** a set of filtering rules at the associated **vSwitch** scope, providing an additional control layer for supported flows.

After studying this lesson, you will be able to:

1. Distinguish protection scope, connection statefulness, and return-traffic handling between Security Groups and network ACLs.
2. Build a **flow matrix** from business requirements instead of opening ports arbitrarily.
3. Design **edge / application / data / management** segmentation for VPCs and vSwitches across multiple Availability Zones.
4. Author inbound/outbound rule sets by source IP, destination IP, protocol, and port.
5. Explain why a connection fails when a Security Group allows it yet a network ACL, route, or another firewall still blocks it.
6. Test configurations in a staging/test environment, store evidence, and review network permissions periodically.

Examples use documentation-reserved IP ranges and hypothetical systems; **they are not configurations to apply verbatim in production**. Console screens, features of specific SG types, network ACLs, and supported protected resources may change; when deploying, always cross-reference official Alibaba Cloud documentation for the relevant region and services.

## 2. Big Picture: VPC, vSwitch, Routes, and Filters

A **VPC** creates a logical private network space on Alibaba Cloud. A **vSwitch** is a VPC subnet with its own CIDR range bound to one Availability Zone (AZ). Resources placed in a vSwitch use IP addresses and connect according to the VPC architecture.

However, **routing** and **access authorization/filtering** are two distinct concerns:

- **Route tables** determine which next hop or destination packets go to per effective routes.
- **Security Groups** control traffic at the applicable resource/ENI level.
- **Network ACLs** filter traffic at the vSwitch level according to supported rules.
- **OS firewalls**, application authentication mechanisms, database allowlists, load balancer policies, or other security products may further allow or deny traffic.

A connection succeeds only when **a route exists and every mandatory control layer permits it**. A Security Group opening TCP/443 does not create an EIP, add an Internet route, or ensure a service inside the VM is listening on port 443.

~~~mermaid
flowchart LR
    Client["Client / Caller"] --> Route["Path via VPC, routes, gateways"]
    Route --> ACL["Network ACL if applied at vSwitch"]
    ACL --> SG["Security Group if applied to ENI/resource"]
    SG --> Host["OS firewall and listening service"]
    Host --> Result["Application processes request"]
~~~

*This diagram illustrates logical inspection layers; physical processing order and actual paths depend on traffic direction, service type, resources, routing design, and policy enforcement points.*

### 2.1. Concepts to Distinguish

| Concept | Question It Addresses | Example |
| --- | --- | --- |
| VPC CIDR | What address space does the whole network have? | **10.40.0.0/16** |
| vSwitch CIDR | What address range does a group of hosts in a zone/AZ have? | **10.40.20.0/24** |
| Route table | Where are destinations routed through? | Route to internal network via gateway |
| Security Group | Which sources/destinations may an ENI/ECS talk to? | App ECS receives TCP/8080 from edge tier |
| Network ACL | Which flows does a vSwitch accept/drop by rule? | Block direct edge-to-data connections |
| EIP/NAT/load balancer | How is inbound/outbound traffic forwarded, exposed, or distributed? | ALB forwards HTTPS to backends |
| Service firewall/allowlist | Does the internal service accept the request? | PostgreSQL accepts only permitted clients |

**Note:** A VPC boundary does not mean vSwitches inside it are isolated from each other. Subnets in the same VPC can usually connect over internal routes if control layers permit. Network segmentation must be expressed through explicit rules.

## 3. Security Group: Filtering Close to the Workload

### 3.1. What Does a Security Group Protect?

In Alibaba Cloud, a Security Group manages **inbound** and **outbound** traffic for supported resources, notably ECS instances and elastic network interfaces. An ECS/ENI can be associated with Security Groups subject to service and SG-type limits. Rules can reference CIDR blocks or other Security Groups when features, account/VPC scope, and configurations support it.

**Inbound** is traffic entering the protected resource, such as an application server receiving TCP/8080. **Outbound** is traffic sent by the resource, such as an application server connecting to PostgreSQL/TCP 5432.

Security Groups are the primary layer for restricting **workload** communication permissions. When workloads move to another vSwitch or scale out with more replicas, role-based permission models are generally easier to manage than per-host IP rules, provided the SG and service support it.

Do not assume all Alibaba Cloud managed services directly use the exact same Security Group model. For managed databases, for example, you must also check service-specific mechanisms such as **IP whitelists**, connection policies, VPCs, and endpoints provided by that service.

### 3.2. Security Groups Are Stateful

A key characteristic of Security Groups is that they are **stateful**: once a connection is permitted and tracked, **return traffic belonging to that connection** is accepted via connection tracking without requiring a separate reciprocal rule just to receive reply packets.

For example, an application ECS initiates a connection:

~~~text
app-ecs       10.40.20.12:51824
        --TCP request--> db-ecs 10.40.30.15:5432
app-ecs       10.40.20.12:51824
        <--TCP reply---- db-ecs 10.40.30.15:5432
~~~

At the SG layer, verify **outbound** from app to TCP/5432 and **inbound** on db from the appropriate source. Once permitted, the reply flow is handled based on state. This does **not** make a Security Group allow arbitrary new connections initiated in the reverse direction.

Do not rely on statefulness to skip outbound authorization. Broad outbound rules can allow a compromised workload to exfiltrate data or talk to services outside its intended scope.

### 3.3. Components of a Security Group Rule

UI and configuration fields depend on the SG type, but a design table needs at minimum:

| Attribute | Meaning | Example |
| --- | --- | --- |
| Direction | Inbound or outbound | Inbound |
| Action | Allow or Deny if rule type and service support it | Allow |
| Protocol | TCP, UDP, ICMP, or supported protocol group | TCP |
| Port or port range | Destination port(s) to filter | 8080 |
| Source/destination | CIDR or supported SG reference | 10.40.10.0/24 |
| Priority | Evaluation order when rules overlap or conflict | Per Console-supported ordering |
| Purpose | Business rationale and owner | ALB/backend to app |

If traffic passes through NAT, a proxy, or a load balancer, identify **the IP address the destination actually sees**. Do not assume it is always the end user's browser IP.

### 3.4. Defaults Are Not an Operational Policy

A newly created Security Group may come with default rules or templates depending on group type and creation method. Group types can differ in internal connectivity, group references, quotas, and rule-priority behavior. Therefore, before using one:

1. Inspect the **actual inbound and outbound rules**.
2. Check implicit or default rules and intra-group communication behavior.
3. Identify all SGs attached to an ENI/ECS and how rules aggregate in that case.
4. Record the configuration version or IaC so it can be audited and restored.

Do not assume a group named **sg-private** necessarily permits only internal networks; names are for humans—**effective rules** determine actual access scope.

## 4. Network ACL: A Barrier at the vSwitch Scope

### 4.1. Network ACLs Attach to vSwitches

A **Network ACL** consists of inbound and outbound rules used to filter traffic for associated vSwitches in a VPC. The management unit of an ACL is the **subnet/vSwitch**, making it suitable for expressing broad boundaries between zones such as application and data.

Unlike Security Groups attached close to workloads, a network ACL affects resources and flows within the associated vSwitch's supported enforcement scope. You must verify **which services, resource types, and paths are supported by network ACLs**; do not assume every managed endpoint, service, or traffic type in the same vSwitch undergoes identical filtering.

If one ACL is shared across many vSwitches, editing a rule can impact multiple applications. Using separate ACLs per boundary or network tier usually keeps changes scoped with clearer ownership, though rule counts and operational simplicity must be balanced.

### 4.2. Network ACLs Are Stateless

Network ACLs are **stateless**: when a request packet is permitted, the reply packet is **not automatically permitted** merely because it belongs to the same connection. For bidirectional connectivity to succeed, appropriate rules must exist for each direction across ACL enforcement points.

Consider a connection from application to database:

~~~text
Application: 10.40.20.12:51824
Database:    10.40.30.15:5432

Request:  10.40.20.12:51824  -> 10.40.30.15:5432
Response: 10.40.30.15:5432   -> 10.40.20.12:51824
~~~

For the database vSwitch's ACL, reason about **inbound to database TCP/5432** and **outbound returning to client port 51824**. For the application vSwitch's ACL, reason about **outbound to TCP/5432** and **inbound returning to port 51824**. Whether those specific rules must be created depends on the ACL's actual enforcement scope along that path.

Port **51824** is an example of an *ephemeral port* (client temporary port). The actual ephemeral port range is determined by the OS/network configuration; do not assume all operating systems use one fixed range. If you must open a return port range, use a **verified range** for the relevant clients and account for NAT, proxies, and protocols.

### 4.3. Rule Structure and Priority

Each ACL rule typically specifies:

- **Direction:** inbound or outbound at the vSwitch.
- **Action:** allow or deny matching traffic.
- **Protocol** and **destination port/range:** e.g., TCP/5432.
- **Source or destination CIDR:** depending on rule direction.
- **Priority/order:** matching rules are evaluated in product-defined order.

Details such as **whether lower or higher priority numbers evaluate first**, supported value ranges, default rules, and unmatched-traffic actions must be verified in the Console and current Alibaba Cloud documentation. When operating ACLs, write narrow, intentional rules, review conflicts, and test actual results.

Do not author an ACL assuming Security Group behavior: missing return rules in an ACL can cause TCP timeouts even when Security Groups on both ends allow the connection.

## 5. Comparing Security Groups and Network ACLs

| Perspective | Security Group | Network ACL |
| --- | --- | --- |
| Primary attachment | Supported resources/ENIs, notably ECS | Associated vSwitches and traffic within supported scope |
| Design scope | Communication permissions for a workload or workload group | Segmentation by subnet/network boundary |
| Rule directions | Inbound and outbound | Inbound and outbound |
| Connection state | **Stateful** | **Stateless** |
| Return traffic | Tracked by state; does not always need a reciprocal rule solely for replies | Must be permitted by per-direction rules |
| Source/destination matching | CIDR, SG references where supported | Typically by supported addresses/networks and ports |
| Configuration risks | Overly broad permissions, exposing services directly, effective rules differing from assumptions | Forgetting ephemeral ports, wrong rule order, wide blast radius when shared across vSwitches |
| Suitable role | Primary control close to workloads | Additional guardrail and vSwitch boundary restriction |

**Defense-in-depth model:** narrow SGs per application role paired with ACLs expressing broad vSwitch boundaries form a useful combination. However, adding ACLs creates no security if rules are overly broad, misdirected, or miss flows that bypass the ACL enforcement point.

## 6. Network Segmentation Principles

**Network segmentation** divides a system into zones with distinct trust levels and responsibilities. The goal is to limit blast radius if a component is compromised and force traffic between zones along **explicitly permitted connection paths**.

Four principles:

1. **Separate by function and risk:** edge, application, data, management; separate dev/staging/production environments where appropriate.
2. **Open only proven-needed flows:** specify source–destination pair, connection direction, protocol, and port; every rule has an owner.
3. **Do not trust solely because it is in the same VPC:** an ECS in the VPC can still be a source of compromise; filter lateral movement (*east-west traffic*).
4. **Ensure auditability and safe changes:** manage rules as IaC where appropriate, document exceptions, test before/after changes, and periodically revoke unused permissions.

A network boundary only has value if services genuinely traverse it. If two workloads share the same vSwitch and you rely solely on a vSwitch ACL to block lateral movement, verify actual filtering scope; **workload Security Groups and host firewalls** still need to be applied.

### 6.1. Traffic Types to Model

| Traffic Type | Example | Primary Controls |
| --- | --- | --- |
| **North–south** (entering/leaving environment) | Internet to ALB; ECS to external API via NAT | Ingress/egress, EIP/NAT, SG, ACL, WAF/load balancer as appropriate |
| **East–west** (between internal components) | App calling database; service A calling service B | Workload-level SG, vSwitch-level ACL if applied |
| **Management** | Admins accessing hosts over an approved admin path | VPN/bastion/secure access mechanism, SG, and strong auth |
| **Platform dependencies** | DNS, NTP, registries, service endpoints, monitoring | Inventory dependencies and allow exact ports/addresses |
| **Data/backup flows** | Apps sending backups or logs | Network permissions plus IAM/RAM, encryption, and service policies |

Network segmentation **does not replace** application authentication or RAM authorization. Permitting a TCP connection to OSS/RDS does not mean permission to read objects or data; RAM policies and database privileges are checked separately.

## 7. Three-Tier Architecture Example on Alibaba Cloud

Suppose we deploy an API service and PostgreSQL running on ECS inside one VPC. Choose **VPC 10.40.0.0/16**. Each AZ has a set of vSwitches for scalability and availability.

| Zone / Tier | vSwitch in AZ-A | vSwitch in AZ-B | Assumed Components |
| --- | --- | --- | --- |
| Edge | 10.40.10.0/24 | 10.40.11.0/24 | Load balancer / approved entry points |
| Application | 10.40.20.0/24 | 10.40.21.0/24 | ECS running API |
| Data | 10.40.30.0/24 | 10.40.31.0/24 | ECS running PostgreSQL |
| Management | 10.40.40.0/24 | 10.40.41.0/24 | Policy-governed admin systems |

The network ranges and AZs above are illustrative. Actual vSwitches must use non-overlapping CIDRs, have enough addresses for growth, and match service AZ/region support. When connecting on-premises/VPN/CEN, also check for CIDR collisions with external networks.

~~~mermaid
flowchart TD
    Internet["Internet Client"] --> LB["Edge tier: HTTPS 443 / load balancer"]
    LB --> APPA["Application AZ-A: TCP 8080"]
    LB --> APPB["Application AZ-B: TCP 8080"]
    APPA --> DBA["Data AZ-A: PostgreSQL 5432"]
    APPB --> DBB["Data AZ-B: PostgreSQL 5432"]
    APPA -. "Cross-zone per HA design" .-> DBB
    APPB -. "Cross-zone per HA design" .-> DBA
    Admin["Admins via secure access path"] --> Mgmt["Management"]
    Mgmt --> APPA
    Mgmt --> APPB
    Mgmt --> DBA
    Mgmt --> DBB
~~~

*This diagram depicts connection permissions that may be needed for an HA architecture; it does not claim the database provides automatic sync/failover. For managed RDS, apply RDS-specific access controls rather than assuming an ECS database host.*

### 7.1. Define the Flow Matrix Before Creating Rules

| ID | Source | Destination | Protocol/Dst Port | Purpose | Decision |
| --- | --- | --- | --- | --- | --- |
| F01 | Served clients | Edge/load balancer | TCP/443 | HTTPS | Allow at appropriate entry point |
| F02 | Edge/backend LB | App ECS | TCP/8080 | Call backend API | Allow from verified LB source |
| F03 | App ECS | DB ECS | TCP/5432 | Data queries | Allow only from app group |
| F04 | Trusted admin path | ECS via bastion/VPN/agent | SSH/22 or approved mechanism | Administration | Restrict separately; avoid public SSH |
| F05 | App ECS | Required service endpoints | TCP/443 and actual ports | OSS, telemetry, or APIs | Allow as needed via appropriate route |
| F06 | Edge | DB ECS | TCP/5432 | No requirement | Deny |
| F07 | Internet | DB ECS | TCP/5432 | No requirement | Deny |
| F08 | App ECS | Arbitrary internal network | Any port | No requirement | Do not grant by default |

The table above is the **initiated traffic design**. A permitted TCP session also needs valid return flows, especially where stateless network ACLs apply. In addition, application load balancing may require separate **health check** flows; verify actual source addresses and requirements for the load balancer type.

### 7.2. Role-Based Security Groups

Create logical groups depending on product support and management style—for example **sg-edge**, **sg-app**, **sg-db**, **sg-admin**. In practice, managed LB resources may have their own control mechanisms; **sg-edge** in this model denotes a permission scope, **not** an assertion that every LB type attaches SGs just like ECS.

Sample rule set at the ECS workload level:

| Protected SG | Direction | Permit New Connection | Expected Source/Destination |
| --- | --- | --- | --- |
| sg-app | Inbound | TCP/8080 | Verified LB backend addresses, or source SG if supported |
| sg-app | Outbound | TCP/5432 | Database group or required data CIDR |
| sg-app | Outbound | TCP/443 | Genuinely required service endpoints; egress via valid route |
| sg-db | Inbound | TCP/5432 | App ECS / supported app SG |
| sg-admin | Inbound | Approved admin port | Only trusted VPN/bastion/admin endpoint |

For **sg-db**, never open TCP/5432 from **0.0.0.0/0**. Do not grant TCP/22 from the Internet to all ECS instances by default. When an organization uses management mechanisms that do not require direct SSH, SSH ports may not need to be opened on the application network at all.

Check **default outbound rules** on the actual group: if default outbound is wide open, an "allowed list" table is not proof that unwanted outbound connections are blocked. Multiple SGs attached simultaneously to an ECS/ENI can affect results; check aggregated permissions per product rules.

### 7.3. vSwitch-Boundary Network ACLs

At the vSwitch level, a network ACL can express perimeter rules:

- **Edge vSwitch:** allow flows needed for entry points and connectivity to application; restrict direct connections into the data range.
- **Application vSwitch:** allow traffic from edge on application ports and to data on database ports, plus valid operational dependencies.
- **Data vSwitch:** accept database connections only from approved app sources; allow corresponding return traffic and vetted backup/admin flows.
- **Management vSwitch:** restrict admin sources and targets to avoid becoming an overly broad bridge into the entire VPC.

This represents **control intent**, not yet a complete Console rule set. When translating to ACLs, specify **both directions**, **return ports**, health check/monitoring flows, and inspect default rules and affected services.

## 8. Detailed Walkthrough: How Does a Packet Traverse SG and ACL?

Pick a test connection from **app-ecs 10.40.20.12:51824** to **db-ecs 10.40.30.15:5432**.

### 8.1. Request Direction

~~~text
10.40.20.12:51824  -- TCP SYN -->  10.40.30.15:5432
~~~

Inspect sequentially:

1. **App OS:** the process actually opens the connection and the host firewall permits outbound traffic.
2. **App SG (outbound):** allows connecting to **10.40.30.15:5432** or the corresponding scope.
3. **App vSwitch ACL (outbound, if applied):** allows packets to database destination TCP/5432.
4. **Route/VPC:** a valid path exists to 10.40.30.15.
5. **DB vSwitch ACL (inbound, if applied):** allows packets from the app source IP to TCP/5432.
6. **DB SG (inbound):** allows the app source or app SG group on TCP/5432.
7. **DB host:** host firewall and PostgreSQL process are listening on the port, and DB authentication settings accept valid requests.

Physical ordering of filters is determined by infrastructure; the list above is a **logical inspection checklist** of all control gates.

### 8.2. Response Direction

~~~text
10.40.30.15:5432  -- TCP SYN/ACK -->  10.40.20.12:51824
~~~

Because SGs are stateful, replies belonging to a tracked connection do not require opening a reverse "new connection" rule in the SG solely to receive replies. However, ACLs are stateless, so:

- **DB vSwitch ACL (outbound, if applied):** must allow packets from db to the client's ephemeral port.
- **App vSwitch ACL (inbound, if applied):** must allow reply packets to the app's ephemeral port.
- **Reverse route, OS firewalls, and network path** must still be open.

This is a common failure mode: the app can send SYN yet never receives SYN/ACK, causing timeouts. Do not conclude the database is broken before checking the return path.

### 8.3. Bidirectional ACL Reasoning Table

| Check Point | Direction | Source | Destination | Packet Destination Port |
| --- | --- | --- | --- | --- |
| App vSwitch | Outbound | 10.40.20.12 | 10.40.30.15 | TCP/5432 |
| DB vSwitch | Inbound | 10.40.20.12 | 10.40.30.15 | TCP/5432 |
| DB vSwitch | Outbound | 10.40.30.15 | 10.40.20.12 | TCP/51824 |
| App vSwitch | Inbound | 10.40.30.15 | 10.40.20.12 | TCP/51824 |

**Important:** This is a *traffic model for one specific session*, not a recommendation to hard-code TCP/51824. In operations, clients pick various ephemeral ports, connections may traverse NAT, or platform policies may represent ranges differently. Base rules on actual traffic and network ACL documentation.

### 8.4. Lateral Traffic, Same vSwitch, and Multiple SGs

If two ECS instances share the same vSwitch, do not assume an ACL can always distinguish individual hosts. Verify clearly which paths the ACL filters and apply SGs by ENI/workload for lateral traffic. If two ECS instances have multiple SGs or multiple ENIs, inspect each interface and its effective rules.

A **private** subnet can still contain application hosts that need to call external APIs via NAT or PrivateLink/supported endpoints. The label **private** indicates how connectivity paths are designed; it does not automatically imply all outbound traffic is denied.

## 9. Factors Often Forgotten During Network Segmentation

### 9.1. Load Balancer Health Checks

If a load balancer checks backends over TCP/8080 or another health check endpoint, backends must accept traffic from the **health check source** that the load balancer type actually uses. The packet source may differ from the original client IP. If SGs/ACLs block health checks, backends can be marked unhealthy even when browsers appear to reach public ports.

Read the listener, backend server group, health check protocol/port, subnet, and product source ranges. Never open `0.0.0.0/0` to backends just to turn health checks "green."

### 9.2. DNS, NTP, Agents, and Monitoring

Workloads may require DNS, time synchronization, registry access, supported metadata mechanisms, logging/monitoring endpoints, or key management services. These flows may traverse internal infrastructure addresses or special endpoints rather than standard Internet ports.

When tightening SGs/ACLs, inventory dependent services and their actual paths. An outbound rule allowing "database only" can prevent an application from resolving DNS or pulling images even while DB queries keep working.

### 9.3. IPv6 and External CIDRs

If IPv6 is enabled, analyze IPv6 addresses and rules as well; **0.0.0.0/0** represents only IPv4, whereas **::/0** represents all IPv6 addresses. Do not assume locking down IPv4 blocks IPv6 access.

When connecting multiple VPCs or on-premises over VPN/Express Connect/CEN, avoid overlapping CIDRs, manage routes properly, and evaluate traffic from "internal yet differently trusted" networks. Do not blindly allow all of **10.0.0.0/8** just because those are private IPs.

### 9.4. Managed Services and Containers

Managed databases may use **IP whitelists**, VPC endpoints, service policies, and separate authentication. OSS is an object storage API service, so permissions also primarily involve RAM, bucket policies, and endpoint connectivity; do not model OSS as an ECS inside a data vSwitch.

For containers/Kubernetes, traffic controls can span multiple layers: node/ENI/SG, in-cluster network policies where supported, ingress controllers, and service meshes. Node-level Security Groups do not necessarily distinguish every pair of pods depending on network mode; add workload/container-level controls as needed.

### 9.5. Administration and Break-Glass Paths

Do not turn the management subnet into an unconditional source of trust. Admin paths need MFA, RAM/OS authorization, auditing, restricted operator lists, and a **break-glass** plan per organizational policy. If an SG or ACL is accidentally locked out, operators must know the approved recovery channel without opening the entire network for prolonged periods.

## 10. Safe Configuration and Change Workflow

The workflow below can be executed in the Console, IaC, or supported APIs. Since page and API names can change, it focuses on required outcomes and real verification.

### Step 1 — Inventory Scope

Record VPCs, CIDRs, vSwitches, AZs, route tables, ECS/ENIs, load balancers, NAT/EIPs, on-premises links, managed services, existing SGs, and existing network ACLs. Check active default rules, associations, and routes.

### Step 2 — Diagram Flows and Assign Owners

From business requirements, build a **flow matrix**: source, destination, protocol, port, initiation direction, environment, rationale, expiration if temporary, and approver. Every open port should answer "who needs it and why?"

### Step 3 — Design Role-Based Security Groups

Group ECS/ENIs by function: app, db, bastion, worker. Prefer narrow rules by genuine source/destination; use SG references if suited to product capabilities and requirements. Review both inbound and outbound rules and all SGs attached concurrently to a resource.

### Step 4 — Design Boundary Network ACLs

For each vSwitch to protect, define the associated ACL and traversing flows. Model **request and response**, especially ephemeral ports, DNS, and health checks. Understand rule priority, default rules, unmatched behavior, and service conditions before applying.

### Step 5 — Roll Out Small Scoped Changes

Apply first in a sandbox or non-production environment. Save IaC config versions or change records with a rollback plan whose feasibility has been tested. Avoid modifying multiple broad ACLs and multiple SGs simultaneously if doing so obscures root cause on failure.

### Step 6 — Test Bidirectionally

Test both allowed connections and denied connections, including the return path. For stateful services, test a **new connection** after changes, as established sessions may behave differently while connection state persists.

### Step 7 — Observe and Review

Use configuration change logs, flow logs if provided/configured for the resource type, health check status, metrics, and application logs to diagnose. Alibaba Cloud provides observability and audit services such as CloudMonitor, ActionTrail, and product-specific flow logging; each captures **different event types**, so determine scope, retention, and cost before relying on them.

### Step 8 — Finalize Documentation and Audit Periodically

Update diagrams, flow matrices, rule owners, and review dates. When applications are decommissioned, re-IP'd, moved to new ports, or change connectivity providers, revoke/update unneeded rules. Combine network rule management with RAM and change-review processes to curb drift.

## 11. Declarative Rule Specification Example

The template below illustrates **design data** only, not JSON/YAML that Alibaba Cloud Console or a specific Terraform version can import directly:

~~~yaml
vpc: training-vpc
cidr: 10.40.0.0/16

segments:
  application:
    cidr: 10.40.20.0/24
    purpose: ECS API
    security_group: sg-app
  data:
    cidr: 10.40.30.0/24
    purpose: PostgreSQL on ECS
    security_group: sg-db

allowed_new_connections:
  - id: app-to-db
    initiator: application
    target: data
    protocol: tcp
    destination_port: 5432
    reason: application database queries
    owner: platform-team

deny_by_design:
  - id: internet-to-db
    initiator: internet
    target: data
    protocol: tcp
    destination_port: 5432

verification:
  positive: app-to-db-connect
  negative: internet-to-db-connect
  acl_response_paths_checked: true
~~~

From this specification, engineers can translate into SG rules, ACLs, host firewalls, and appropriate route/endpoint configurations. **Deny-by-design** means the flow must be blocked by effective controls; it does not imply every SG or ACL shares this exact syntax.

### 11.1. Connectivity Test Command Examples

On a Linux ECS authorized to access the test system:

~~~bash
# Check whether the app is listening on TCP/8080
ss -lnt

# Check DNS for an environment-appropriate address/name
getent hosts db.internal.example

# Attempt to open TCP to the database in the test environment
nc -vz -w 3 10.40.30.15 5432

# If a test HTTPS endpoint exists, verify application response
curl --connect-timeout 3 -I https://service.example.invalid
~~~

Addresses/domains in examples are hypothetical. **Opening a TCP connection successfully** confirms only the TCP path and service listener at that level; it does not prove database login privileges, data access rights, or full API correctness. **nc** may not be pre-installed; use tools suited to the OS and access permissions.

In internal network practice, test one positive case and one negative case from **two distinct test sources**; always record timestamp, source/destination addresses, and tested ports.

## 12. Troubleshooting: Timed Out, Refused, or Out of Scope?

When a connection fails, start with **concrete data** rather than opening extra ports. Record: originating principal/host, source IP/source port, destination IP/destination port, protocol, timestamp, route, and error message.

### 12.1. Common Symptoms

| Symptom | Hypotheses to Check | Verification Steps |
| --- | --- | --- |
| **Connection timed out** | SG/ACL/route/firewall drop or blocked response | Check request **and** response paths, stateless ACLs, routes, packet captures/logs if available |
| **Connection refused** | Target reachable, yet no listener or host firewall actively rejects | Check process, listening ports, bind IP, and host firewall |
| **DNS resolution failed** | Name unresolvable or DNS unreachable | Check DNS resolver, network path, and name configuration |
| **Backend unhealthy** | Health check differs from user requests | Check health check source/port and backend receive permissions |
| **Only one AZ fails** | ACL/SG/route/vSwitch differs between AZs | Compare associations, CIDRs, rules, and paths per AZ |
| **App reaches DB, yet Internet can also reach DB** | EIP, SG, ACL, or overly broad exposure | Check public endpoints, SG inbound, and database permissions |
| **Old connections work, new connections fail** | State tracking / configuration changed | Test a controlled new connection and correlate rule change timestamps |
| **Random failures after tightening outbound** | Missing DNS, NTP, registry, telemetry, or external APIs | Trace dependencies and add exact required flows |

### 12.2. Isolation Workflow

~~~mermaid
flowchart TD
    Start["Connection fails expectations"] --> Listener{"Target listening on right IP/port?"}
    Listener -->|No| FixSvc["Check app and host firewall"]
    Listener -->|Yes| Route{"Valid bidirectional route/path?"}
    Route -->|No| FixRoute["Check CIDR, next hop, NAT, gateway"]
    Route -->|Yes| SG{"Source and target SGs allow new connection?"}
    SG -->|No| FixSG["Check effective rules, ENI, attached SGs"]
    SG -->|Yes| ACL{"vSwitch ACL allows request and response?"}
    ACL -->|No| FixACL["Check inbound/outbound, ephemeral ports, priority"]
    ACL -->|Yes| App["Check service policy, auth, TLS, and logs"]
~~~

*This diagram is a troubleshooting checklist, not the physical order of filters. A network can have multiple failure points simultaneously.*

Compare actual address and port pairs rather than glancing at rule UI screenshots. For example, if a backend receives packets from a load balancer's IP, a rule permitting only Internet user CIDRs will not match as originally assumed.

### 12.3. Why Is Ping Insufficient?

**Ping** uses ICMP, whereas applications typically use TCP or UDP. A system may reject ICMP by policy while still allowing TCP/443; or ping may succeed while TCP/5432 is blocked. Always test with the **exact business protocol/port and direction**.

## 13. Design Mistakes to Avoid

### 13.1. Opening Broad Inbound Rules as a "Quick Fix"

For example, opening **0.0.0.0/0:22**, **0.0.0.0/0:3389**, **0.0.0.0/0:3306**, or **0.0.0.0/0:5432** on every ECS. This creates a huge attack surface, especially if hosts have EIPs or corresponding public exposure. Identify actual legitimate sources and restrict to exact CIDRs/SGs alongside secure administration mechanisms.

### 13.2. Sharing One SG Across All Tiers

A single SG shared across edge, app, and db blurs access boundaries. Even if the application is currently small, one compromised host can move laterally to unrelated systems. Separate groups by role; inspect intra-SG and inter-SG rules.

### 13.3. Granting Permissions with Overly Broad CIDRs

Allowing the entire VPC **10.40.0.0/16** to connect to the database when only one app vSwitch needs TCP/5432 increases risk. CIDRs within a VPC do **not** imply equal trust levels. Choose specific workload groups or verified narrow source CIDRs.

### 13.4. Forgetting the Return Path in Network ACLs

Allowing inbound DB TCP/5432 without permitting outbound replies to ephemeral ports causes timeouts. SG statefulness does not "carry over" to ACLs; each mechanism evaluates independently.

### 13.5. Believing Naming a Subnet "Private" Is Enough

A vSwitch named **private-db** does not block any traffic on its own. Routes, public endpoints/EIPs, SGs, ACLs, and service controls must all align to enforce the design intent.

### 13.6. Ignoring Lifecycle and Change Control

Temporary debug rules left open, apps moving to new ports while old rules remain, or staging configs copied to production cause permissions to creep outward. Manage rules as code where appropriate, with owners and review schedules.

### 13.7. Testing Only Allowed Connections

A configuration might let app reach db **and** accidentally let edge reach db. Both **positive tests** and **negative tests** are required to catch excess permissions.

## 14. Guided Lab Exercise

**Context:** A team deploys an application at **app ECS 10.40.20.12** and a data service at **db ECS 10.40.30.15**. Users access the API through the edge tier. The objective is to allow only app to connect to PostgreSQL/TCP 5432; edge and the Internet must not connect directly to db.

**Prerequisites:** An authorized test account, VPC/vSwitch/ECS or network-flow simulation environment. Do not toggle admin access on production without a rollback plan. If real resources are unavailable, complete on paper with diagrams, rule tables, and hypothesis evaluations.

### 14.1. Part A — Diagram the System

1. Draw VPC **10.40.0.0/16**, edge/app/data vSwitches, and necessary routes.
2. Record source/destination IPs and protocol/ports for **edge → app TCP/8080** and **app → db TCP/5432**.
3. Identify prohibited connections: **Internet → db**, **edge → db**, **app → any unneeded host/port**.
4. Clearly indicate which layer enforces controls at the workload vs. at the vSwitch.

### 14.2. Part B — Design Security Groups

Fill out the planned rule table:

| Group | Required Rules by Need | Rules to Avoid by Default |
| --- | --- | --- |
| sg-app | Inbound TCP/8080 from verified edge source; outbound TCP/5432 to db | Inbound from Internet to any port |
| sg-db | Inbound TCP/5432 from permitted app | Inbound TCP/5432 from 0.0.0.0/0 |
| sg-admin (if present) | Admin access only from trusted sources | Public SSH/RDP, ownerless rules |

Explain in your own words why there is no need to open a rule for **new connections from db to app** solely to reply to a TCP session initiated by app when SGs track state.

### 14.3. Part C — Design Network ACLs

Complete the four-checkpoint table for **request and response** as in Section 8.3. Assume app picks source port **51824**. Explain:

- Why does the app ACL need to consider outbound TCP/5432 and inbound TCP/51824?
- Why does the db ACL need to consider inbound TCP/5432 and outbound TCP/51824?
- If the source port is **52780**, what happens if rules only allow **51824**?
- If app needs to call DNS or health checks, what additional details must the flow matrix include?

**Design assumption:** Assume relevant flows fall within network ACL enforcement scope. During deployment, verify actual associations, resource support, rule priorities, and default actions before configuring.

### 14.4. Part D — Testing

| Scenario | Expected Outcome |
| --- | --- |
| App ECS opens TCP to DB ECS:5432 | Connection succeeds if route, SG, ACL, and DB listener are all valid |
| Edge ECS opens TCP to DB ECS:5432 | Denied or fails to establish per policy |
| External source opens TCP directly to DB | Unreachable by design; no unintended public path exists |
| App ECS receives response from DB | Valid reply flow passes ACL |
| Modify ACL rule to block response in sandbox | New connections may time out, demonstrating stateless behavior |
| App ECS calls required DNS/HTTPS services | Succeeds if flow matrix properly modeled dependencies |

Use test data, recording source/destination/port, timestamp, health check status, and available logs. After completing the lab, restore sandbox settings to the approved design.

### 14.5. Completion Criteria

- Includes VPC/vSwitch segmentation diagram and flow diagram.
- Includes tables of permitted and prohibited connections based on business needs.
- Correctly distinguishes **stateful SG** from **stateless ACL**.
- Explains both request and response directions, including client ephemeral ports.
- Identifies enforcement points and limits of SG/ACL for ECS, managed services, and dependent paths.
- Includes positive and negative test results, or full reasoning tables if performed on paper.

## 15. Connections to Operations, Scaling, and Cost

How you segment a network dictates how cleanly an application grows on Alibaba Cloud. When scaling from one ECS to many ECS instances or multiple AZs, rules tied solely to individual host IPs quickly become hard to maintain; function-based groups and flow-based policies keep scaling manageable. When migrating workloads to containers/serverless or using managed RDS, re-verify SG attachment points, ACL support, and respective access mechanisms.

Secure design does not mean building the most complex network stack possible. Certain NAT gateways, VPNs, load balancers, endpoints, or logging services carry separate charges; a misconfigured rule can cause timeouts, fail health checks, or push traffic down unintended paths. Before every change, balance **flow correctness**, **isolation level**, **observability**, **recovery readiness**, **multi-AZ scaling**, and **cost control**.

Whenever inspecting any connection, ask sequentially: **who are source and destination, which route does it take, which Security Group applies, which network ACL applies, is the return path valid, and is the target service ready and authorized?** Being able to answer those questions forms the foundation for designing and operating secure VPC network segmentation on Alibaba Cloud.
