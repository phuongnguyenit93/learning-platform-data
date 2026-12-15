# Network Segmentation

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, this lesson belongs to the **Hardening controls** chapter. It guides how to divide network infrastructure into zones with distinct purposes and sensitivity levels, and then restrict connection flows between zones based on actual business needs. Network segmentation reduces lateral movement, limits the blast radius when a host or workload is compromised, and protects critical assets such as databases, identity systems, and control planes.

## 1. What Is Network Segmentation?

**Network segmentation** is the practice of dividing a network into separate zones or connectivity domains and enforcing control policies between them. A zone can be defined by subnets, VLANs, VRFs, security groups, network policies, firewall zones, or logical boundaries in a cloud platform.

Segmentation establishes control boundaries for traffic:

- **North-south:** traffic entering the system from outside or leaving the system to external destinations.
- **East-west:** traffic between systems, services, or workloads inside the environment.
- **Management:** administrative traffic for infrastructure, devices, clusters, and control planes.
- **Data access:** traffic to databases, object storage, message brokers, and sensitive data stores.

A flat network allows many devices or workloads to connect broadly with one another. When one host is compromised, an attacker can scan and attempt to access many other systems. Segmentation narrows available connection paths, making lateral movement harder and containing incident scope.

Segmentation does not authenticate users or workloads on its own. It controls connectivity at the network layer; applications and services must still verify identity, resource permissions, and data access at the appropriate layers.

## 2. Design Goals and Principles

A sound segmentation design should achieve the following goals:

1. Allow only flows with a clear business purpose.
2. Separate assets by sensitivity, role, owner, and exposure level.
3. Restrict connections from lower-trust zones to critical zones.
4. Reduce the chance that a compromised credential or workload can reach the entire network.
5. Make rules easy to inspect, monitor, modify, and revoke as the architecture evolves.

Core principles:

- **Default deny:** reject traffic lacking an explicit allow rule.
- **Least connectivity:** open only required sources, destinations, protocols, and ports.
- **Separation of duties:** separate network administration privileges from application operations where appropriate.
- **Defense in depth:** combine segmentation with identity, authorization, endpoint protection, and logging.
- **Explicit ownership:** every zone and rule has an owner, purpose, and review expiration.
- **Fail safely:** when policies cannot be verified or enforcement components fail, behavior must follow an approved safe design.

Do not segment solely to create many subnets. Every boundary must have a protective objective and an actively enforced policy.

## 3. Defining Network Zones by Asset and Trust Level

Start by inventorying workloads, data, users, shared services, and connection flows. Group assets by function and sensitivity. Reference model:

| Zone | Typical Components | Control Objective |
|---|---|---|
| Internet / Untrusted | Internet users, unverified partners | Prevent direct access to internal assets |
| Edge / DMZ | WAF, reverse proxy, public load balancer, API gateway | Accept and forward only defined public traffic |
| Application | Web services, APIs, workers | Permit inter-service flows based on business relationships |
| Data | Databases, caches, object storage, data warehouses | Allow data access only from required workloads |
| Management | Bastion, admin consoles, orchestration APIs, network controllers | Dedicated admin access, strong authentication, and auditing |
| Build / CI | Runners, registries, artifact repositories, signing services | Isolate pipelines from production and protect build credentials |
| Partner / Integration | VPN or private link with partners | Restrict subnets, endpoints, and exchanged data |

Boundaries should reflect both trust levels and control permissions. Two services running in the same cluster may still require separate policies if one handles public data while the other processes secrets. Conversely, creating a separate subnet for every service is unnecessary if policies can be accurately enforced at the workload layer.

## 4. Mapping Flows and Connectivity Matrices

Before writing rules, map out legitimate flows. Document source, destination, protocol, port, workload identity, purpose, and owner. Use connection logs, service discovery, architecture documentation, and discussions with owners to verify flows that are genuinely required.

Example connectivity matrix:

| Source | Destination | Required Flow | Decision |
|---|---|---|---|
| Internet | Edge load balancer | HTTPS 443 | Allow |
| Edge load balancer | Public API | HTTPS 8443 | Allow |
| Public API | Database | TCP 5432 | Only via service identity and dedicated rule |
| Worker | Message broker | Broker port | Allow per required workload |
| Internet | Database | No purpose | Deny |
| Developer workstation | Production database | No regular direct access | Deny; use approved admin workflow |
| Build runner | Production control plane | Approved release pipelines only | Conditional allow, audited, and restricted privileges |

Do not assume two services need connectivity just because they share a subnet or team. For flows with unclear purposes, assign an owner and investigation deadline before granting long-term access.

## 5. Reference Segmentation Architecture

```mermaid
flowchart TB
    U[Internet / External users]
    subgraph EDGE[Edge zone]
        W[WAF / Load balancer]
        G[API gateway]
    end
    subgraph APP[Application zone]
        A[Public API]
        S[Internal services]
        Q[(Message broker)]
    end
    subgraph DATA[Data zone]
        D[(Database)]
        O[(Object storage)]
    end
    subgraph MGMT[Management zone]
        B[Bastion / ZTNA]
        C[Control plane]
    end
    U -->|HTTPS 443| W --> G --> A
    A -->|Approved service flow| S
    S -->|Scoped broker access| Q
    S -->|Required DB access| D
    S -->|Required object access| O
    B -->|Admin access with MFA| C
    C -->|Approved management flow| A
```

The diagram illustrates the principle: Internet traffic enters at the edge; applications connect only to necessary services and data stores; administration goes through the management zone. Databases and object storage are never exposed directly to the Internet.

In practice, this can be implemented using VLANs and firewalls in data centers, subnets and security groups in the cloud, or namespaces and NetworkPolicies in Kubernetes. Many environments combine these layers to enforce controls from the network down to the workload.

## 6. Segmentation Implementation Mechanisms

### VLANs, subnets, and VRFs

VLANs divide broadcast domains at the data-link layer; subnets partition IP address ranges; VRFs separate routing tables. These mechanisms organize topology and reduce direct connectivity, but require firewalls or routing policies to control traffic crossing boundaries. Creating VLANs without restricting routing is insufficient to protect zones.

### Firewalls and security groups

Stateful firewalls control connections by source, destination, protocol, port, and session state. Cloud security groups typically attach to interfaces or workloads, allowing rules by address or resource group. Network ACLs typically apply at the subnet level and may be stateless depending on the platform. Understand platform semantics, rule ordering, and traffic direction thoroughly.

### Host firewalls and workload policies

Host firewalls restrict connections directly on the machine. Kubernetes NetworkPolicies can limit ingress/egress between pods by namespace, label, port, and selector when supported by the CNI. Policies must be tested against how the platform implements DNS, service routing, host networking, and traffic originating from nodes.

### Microsegmentation and service identity

Microsegmentation applies granular controls between workloads or workload groups rather than only dividing large networks. It can combine policies based on service identity, workload labels, and context. Service meshes support mTLS and service-layer policies, though they do not replace infrastructure-level routing and egress controls.

## 7. Protecting East-West Traffic

After a public endpoint is exploited, attackers typically search for internal services, credentials, or data stores to escalate access. East-west segmentation limits these paths.

Implementation steps:

1. Identify which services may communicate and the business justification.
2. Create rules per required flow, avoiding opening entire subnets when only one workload needs access.
3. Isolate databases, brokers, caches, and control planes from highly exposed application zones.
4. Restrict administrative access, remote shells, and control protocols between hosts.
5. Use service or workload identities to bind connections to a verified principal.
6. Monitor denied connections and new traffic to detect undocumented dependencies.

Do not broaden rules simply because a connection was denied. First identify the service owner, purpose, and transmitted data. If the flow is legitimate, grant the narrowest rule and document the reason.

## 8. Environment Isolation and Management Zones

Dev, test, staging, and production require clear boundaries. Do not share subnets, credentials, or broad administrative paths if doing so allows lower-trust environments to access production. Release pipelines should have access to the control plane only for the required duration and scope.

The management zone should have:

- Centralized access points via ZTNA, VPN, or bastions.
- MFA and individual identities, with no shared accounts.
- Temporary or just-in-time access for sensitive operations.
- Auditing of admin sessions and network policy changes.
- Separation of administrative traffic from normal application traffic.
- Offboarding processes to revoke access when personnel or contractors finish engagements.

For partners, use private links or VPNs where appropriate, routing only to required subnets and endpoints. Do not connect an entire partner network to the internal network if the business requires only a single API.

## 9. Controlling DNS, Shared Services, and Bypass Paths

DNS, NTP, identity providers, logging, update services, and artifact registries are shared services used across multiple zones. Clearly define which zones may access them, which ports are needed, and how authentication works. If a shared service holds broad permissions or is compromised, it can become a pivot point bypassing multiple boundaries.

Check for bypass paths that could defeat segmentation:

- Multi-homed hosts residing in multiple zones capable of forwarding traffic.
- Peering routes, transit gateways, or VPNs broader than intended.
- NATs or proxies allowing workloads to reach prohibited zones.
- IPv6 having different routes or policies than IPv4.
- Host networks, privileged pods, or node ports bypassing expected policies.
- Shared accounts or credentials permitting access across multiple zones.
- DNS rebinding or SSRF causing workloads to call internal addresses.

Segmentation must be evaluated across actual network paths—including routes, DNS, NAT, proxies, and workload interfaces—not merely a single firewall table.

## 10. Example: Segmenting an E-Commerce Application

An application includes a public web frontend, API, order worker, database, Redis cache, message broker, and admin portal. The initial design allows all workloads in the VPC to connect to each other.

Redesigned segmentation:

1. Edge zone accepts only HTTPS from the Internet and forwards to the public API.
2. Application zone hosts the API and worker; the API calls only required internal services.
3. Data zone hosts the database, Redis, and broker; only workloads with corresponding responsibilities can connect.
4. Management zone hosts the bastion and control plane; accessed via MFA and audited.
5. Build zone cannot access the production database; pipelines receive only necessary deployment permissions.
6. Worker egress is restricted to the broker, storage, and approved external services.

Conceptual policy example:

```text
ALLOW edge -> public-api : TCP/8443
ALLOW public-api -> order-service : TCP/9443
ALLOW order-service -> database : TCP/5432
ALLOW order-worker -> broker : approved broker port
ALLOW cache-client -> redis : TCP/6379
ALLOW admin-bastion -> management-api : approved admin port

DENY internet -> database
DENY internet -> redis
DENY build-runner -> production-database
DENY unapproved-workload -> management-api
DENY all-other-unmatched-flows
```

This list only illustrates how to express policies. In real systems, specify exact sources/destinations, identities, ports, return traffic, and business requirements. Never copy templates directly into production.

## 11. Deployment, Operations, and Change Management

Segmentation should be rolled out in phases to avoid disrupting legitimate flows:

1. Collect flow logs and establish a baseline over a period matching business cycles.
2. Identify owners and confirm flows to retain.
3. Create policies in observation mode or staging when supported by the platform.
4. Apply groups of rules incrementally, monitoring denies, latency, and application errors.
5. Remove temporary rules after confirming new policies work.
6. Document exceptions with owner, reason, scope, and expiration date.
7. Re-evaluate when services, subnets, identities, or architectures change.

Manage network policies using Infrastructure as Code or policy-as-code for review, versioning, and rollback. Detect configuration drift between desired and actual policies. Avoid manual edits on a single instance without updating the configuration source, as rules may be overwritten on the next deploy.

## 12. Testing and Monitoring Segmentation

Test from each zone and each principal type. Scenarios should include:

1. Connections from the Internet to databases, caches, brokers, and management endpoints must be denied.
2. Workloads outside the allowlist attempt to reach internal services; policies must block them.
3. Authorized services attempt an unauthorized port on a permitted host; connections must not be granted out of scope.
4. Workload A's credentials are used from workload B; identity policies must detect or deny this.
5. Test paths through NAT, proxies, peering, IPv6, and host networks to find bypasses.
6. Modify labels, namespaces, or security groups; policies must maintain intended scope.
7. Simulate a compromised workload and measure which zones, services, and assets it can reach.
8. Revoke an obsolete flow; confirm new connections are blocked without impacting other flows.
9. Check logs to confirm source, destination, port, principal, and policy decision are captured.
10. Attempt an IaC change creating an overly broad rule; the pipeline must detect or require approval.

Track counts of allowed flows, denied flows, overly broad rules, overdue exceptions, policy changes, anomalous cross-zone connections, and workloads able to reach the data zone. Combine firewall logs, flow logs, service mesh telemetry, cloud audits, and inventories for investigation.

## 13. Network Segmentation Checklist

- [ ] Network zones are defined by asset, owner, function, and sensitivity.
- [ ] Flow diagrams and source/destination/protocol/port matrices exist.
- [ ] Policies deny by default and allow only flows with clear business purposes.
- [ ] Edge, application, data, management, and build zones are appropriately separated.
- [ ] East-west traffic is restricted by workload and service identity.
- [ ] Databases, caches, brokers, and control planes are not unnecessarily exposed.
- [ ] DNS, NAT, proxies, peering, IPv6, and host networks do not create bypass paths.
- [ ] Dev/test/staging are isolated from production per risk requirements.
- [ ] Rules have an owner, reason, expiration, and revocation process.
- [ ] Policies are managed via IaC/policy-as-code with drift controls.
- [ ] Multi-zone testing verifies actual enforced policies.
- [ ] Logs and metrics are sufficient to detect lateral movement and investigate incidents.

## Conclusion

Network segmentation reduces lateral movement by restricting connection paths between zones and workloads. Design begins with assets and business flows, then applies default deny, least connectivity, east-west controls, and dedicated management zones. Combining network policies with workload identities, auditing, testing, and configuration management preserves boundaries as infrastructure evolves.
