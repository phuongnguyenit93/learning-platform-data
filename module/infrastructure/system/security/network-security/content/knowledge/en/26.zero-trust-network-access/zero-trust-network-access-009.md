# Microsegmentation in Zero Trust Architecture: Workload-Level Segmentation and Least-Privilege Access Control

Suppose an enterprise runs `frontend`, `orders-api`, `payment-api`, `customer-db`, `monitoring`, and `management` on its internal network. A perimeter firewall blocks most Internet access, and the servers use private addresses. However, if a vulnerability in `frontend` permits remote code execution, an attacker can attempt to connect to databases, administrative consoles, staging environments, or neighboring hosts in the same subnet. **An Internet-edge perimeter firewall does not stop internal lateral movement on its own.**

**Microsegmentation** is the practice of narrowing allowed connectivity scope—often down to the application, workload, virtual machine, container/Pod, or cohesive resource group. Rather than permitting an entire subnet to reach another subnet, systems explicitly define **which source workload may reach which destination resource, over which protocol/port, and under what conditions**, and enforce those rules at points traversing live traffic.

Within a **Zero Trust** architecture, microsegmentation enforces the principle *never implicitly trust a request simply because it originates on the internal network*. It does not replace identity, device authentication, TLS/mTLS, application authorization, or monitoring: it is **a layer that limits reachability and blast radius**, paired with identity- and context-driven access decisions.

This lesson belongs to the **Zero Trust Network Access** chapter of the **SECURITY_NETWORK_SECURITY** module. Concepts spanning subnets/VLANs, firewalls, VPNs, IDS/IPS, DNS, cloud security, Kubernetes, connection authentication, threat modeling, and intrusion monitoring apply directly to designing verifiable segmentation rather than merely drawing multi-zone diagrams.

After this lesson, you will be able to:

1. Distinguish **microsegmentation**, traditional segmentation, **ZTNA**, and authentication/authorization layers.
2. Trace a connection path across **source identity → destination identity → route → policy enforcement → TLS/authentication → authorization**.
3. Build inventories, dependency graphs, and **allow/deny flow matrices** for VM, bare-metal, cloud, Kubernetes, and hybrid environments.
4. Select enforcement points: host firewalls/agents, SDN/virtual firewalls, cloud SGs/NSGs/firewalls, CNI NetworkPolicies, service meshes, and proxies.
5. Design **default deny + minimal allows** keyed to workload roles, reducing static IP reliance and preventing label spoofing.
6. Evaluate bypass paths including co-located Pods/hosts, NAT, public endpoints, IPv6, peered routes, `hostNetwork`, service VIPs, and proxy bypasses.
7. Roll out in phases—observe → simulate → canary → enforce—testing **both positive and negative paths**.
8. Correlate flow logs, workload identities, IAM, and application audits to investigate lateral movement.
9. Analyze failure modes, author incident runbooks, and evaluate availability impacts when policies change.

> **Example scope:** Service names, IP addresses, namespaces, network labels, and policies in this lesson are illustrative only. Documentation ranges (e.g., `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`) are not Internet test targets. Never run scans, policy edits, or traffic injection in production without authorization, a change plan, and rollback readiness.

## 1. From Perimeter Security to Zero Trust and Microsegmentation

### 1.1. What Fails in the “Inside Means Trusted” Assumption?

A traditional model:

```mermaid
flowchart LR
    I["Internet"] --> F["Perimeter Firewall"]
    F --> W["Web tier"]
    subgraph LAN["Internal network / broad east-west reachability"]
        W --> A["App tier"]
        W -. "If internal rules lack" .-> D["Database"]
        A --> D
        A -. "May reach" .-> M["Management"]
    end
```

Even a well-configured perimeter firewall leaves real risks:

- A compromised workload already has network paths to other internal services.
- VPN users or on-prem hosts often receive whole internal IP ranges rather than only the target app.
- Multiple VMs/Pods in one subnet get grouped into a single broad CIDR allow rule.
- An entire subnet/peering/VPC is treated as one **trust domain** despite mixing environments and sensitivity tiers.
- Network topologies evolve faster than manually reviewed firewall rulesets.

Not every traditional design is weak: finely tuned internal firewalls can enforce strong segmentation. The difference lies in **granularity, identity/context awareness, and continuous control**.

### 1.2. Relevant Zero Trust Principles

Zero Trust is commonly framed around these ideas:

1. **Zero trust from network location:** private IPs, shared VLANs, VPNs, or VPCs do not prove authorization.
2. **Verify explicitly:** rely on workload/user identity, device posture, session state, and resource sensitivity signals where available.
3. **Least privilege:** permit only necessary operations/targets under bounded scope and lifetime.
4. **Assume breach:** architect so a compromised service cannot pivot unchecked to databases or management planes.
5. **Observe and adapt:** logs, tests, and policy lifecycles must catch shifts in workloads, routes, and risks.

**Zero Trust is not a single product**, nor does every packet call a remote policy server synchronously. Real architectures pair a policy decision/control plane with distributed enforcement points; caching, re-evaluation, and disconnect handling depend on implementation.

### 1.3. How Microsegmentation Differs from Segmentation and ZTNA

| Concept | Primary Target | Typical Granularity | Example |
|---|---|---|---|
| VLAN/subnet segmentation | Network segments, IP prefixes, routing domains | Subnet/tier/site | `USER VLAN` reaches `APP VLAN` only via firewall |
| **Microsegmentation** | Workloads, apps, services, resources | Workload-to-workload, port/protocol, identity | Only `orders-api` reaches `customer-db:5432` |
| **ZTNA** | Users/devices/clients accessing applications | Identity/device/session/app | Contractors access only the ticketing app |
| Service mesh authorization | Service-to-service identity and requests | mTLS principal, HTTP/gRPC method/path | `frontend` only calls `GET /orders` |
| Cloud IAM/app authorization | Principals and actions on resources/data | API/operation/data | Workload reads one storage object prefix |

Microsegmentation and ZTNA are **complementary**: ZTNA narrows how remote users/devices enter apps; microsegmentation narrows lateral paths once traffic is inside an environment or a workload is breached. Converged tools exist, yet the concepts must not be conflated.

### 1.4. North–South vs. East–West

- **North–south:** Internet/client → gateway/LB → app, or app → external SaaS.
- **East–west:** app → app, Pod → database, VM → VM, service → monitoring/control plane, including across clouds/VPCs.

Microsegmentation is vital for **east–west** traffic while still locking ingress/egress against bypasses. **An app protected by an edge WAF is unprotected if another Pod calls its Pod IP or private service endpoint directly.**

### 1.5. Before and After Illustration

```mermaid
flowchart TB
    subgraph Old["Broad segmentation: APP CIDR -> DATA CIDR"]
      O1["Frontend"] -->|"Broad TCP/5432 reach"| O3["Database"]
      O2["Orders API"] --> O3
    end
    subgraph New["Microsegmentation: by workload and function"]
      N1["Frontend"] -->|"TCP/8080"| N2["Orders API"]
      N2 -->|"TCP/5432"| N3["Database"]
      N1 -. "DENY" .-> N3
      N4["Dev Job"] -. "DENY" .-> N3
    end
```

Microsegmentation is not just replacing one CIDR rule with many IP rules. **Its strength is keeping permissions bound to workloads/apps as they scale or move**, provided identity/labels/asset inventories and enforcement remain trustworthy.

## 2. Decision Model: Policy Engine, Administrator, and Enforcement Point

NIST SP 800-207 models Zero Trust by separating **policy decisions** from **policy enforcement**. These names are conceptual and may map differently across vendor components.

### 2.1. Three Foundational Roles

| Role | Responsibility | Implementation Examples |
|---|---|---|
| **Policy Engine (PE)** | Computes allow/deny from policies and signals | Rule engines, IAM/context engines, service authZ |
| **Policy Administrator (PA)** | Provisions/revokes access paths per decision | Controllers pushing rules, creating/closing sessions/routes |
| **Policy Enforcement Point (PEP)** | Enforces decisions on connections/requests | Host agents, virtual firewalls, CNIs, sidecars, proxies, gateways |

**PDP (Policy Decision Point)** often refers collectively to the decision layer, while **PEP** denotes the enforcement point. Never assume every product runs PE, PA, and PEP as three separate OS processes.

### 2.2. Typical Access Flow

```mermaid
sequenceDiagram
    participant A as Source workload
    participant P as Enforcement Point
    participant D as Decision/Control Plane
    participant B as Destination workload
    A->>P: Request connection to B:5432
    P->>D: Get/evaluate effective policy (conceptual)
    D-->>P: Permit or deny by identity/context
    alt Permit
        P->>B: Forward permitted traffic
        B-->>A: Response via policy-controlled path
    else Deny
        P-->>A: Drop/reject by data-plane semantics
    end
```

**Warning:** This shows a **logical decision flow**. With Kubernetes NetworkPolicy or cloud SGs, controllers **push rules ahead of time** and data-plane PEPs match locally without querying PE/PA on every TCP SYN. Application proxies may check per request or session. What matters is **where enforcement happens and when policy updates take effect**.

### 2.3. Policy Decision Inputs

A decision can evaluate:

```text
Source workload identity:
  service account / machine certificate / host agent identity

Destination identity:
  app/service/resource classification

Requested access:
  protocol, destination port, action, method/path if L7

Context:
  environment, risk, device posture, session age, location if relevant

Policy:
  allowed workload-to-resource relation, constraints, expiration
```

Not every PEP sees all inputs. **Standard cloud SGs/NSGs cannot inspect JWT subjects or HTTP URLs**; **standard NetworkPolicy cannot evaluate FQDNs or L7 identities**; **L7 service meshes see workload principals and HTTP paths** yet cannot enforce database row-level rules.

### 2.4. Control Plane vs. Data Plane

The **control plane** computes and distributes desired state: policies, labels, identities, cert trusts, service discovery, routing, and enrollment.

The **data plane** forwards or drops packets/requests using received state: host firewalls, eBPF maps, virtual switches, SG fabrics, proxy filters, and service meshes.

If the control plane fails:

- The data plane may keep enforcing cached rules, or fail depending on implementation.
- Newly autoscaled workloads may miss policies/identities or cert rotations.
- Policy updates may diverge across nodes.
- Products differ in fail-open vs. fail-closed behavior; test and document ahead of time.

Never claim a design is **fail closed** until you verify failure modes and recovery paths in practice.

## 3. Granularity: Microsegment by App/Workload, Not Subnet Alone

### 3.1. Segmentation Tiers

| Tier | Example | Strengths | Limitations |
|---|---|---|---|
| Site/VPC/VNet | Separating Production and Dev | Cuts cross-environment trust | Many workloads still share one network |
| VLAN/subnet/tier | Web/App/Data tiers | Easy routing/firewall integration | CIDR rules remain overly broad |
| VM/host | Only VM role A → DB role B | Workload-aware inside one subnet | Demands solid identity/inventory and host controls |
| Kubernetes Pod/namespace | NetworkPolicy selecting exact Pods | Tracks Pod scaling/labels dynamically | CNI capabilities, selectors, host exceptions |
| Service mesh identity | mTLS principal / HTTP method | Fine L7 control and peer identity | Covers only mesh-routed L7 traffic |
| Resource/data | User views one specific order | True data-level boundaries | Lives in IAM/app authZ, beyond network layer |

Sound architectures layer **multiple tiers**. For instance, production DBs sit in private subnets behind host/cloud firewalls blocking broad CIDRs, CNI admits only `orders-api`, and the DB enforces TLS plus narrow SQL credentials.

### 3.2. Application Relationships Are the Core Question

A sample policy intent:

```text
orders-api → customer-db
  tcp/5432
  environment: production
  purpose: read/write own application data

frontend → customer-db
  prohibited
```

Data planes may compile this down to IPs/CIDRs, yet the design source of truth stays tied to **application, workload owner, environment, and identity**. When `orders-api` moves nodes or IPs, controllers must update rules cleanly without widening access to subnet neighbors.

### 3.3. Default Deny Is a Goal, Not a File Name

```text
Default state: connection denied unless explicitly permitted

Allow:
  Frontend → Orders TCP/8080
  Orders → DB TCP/5432
  Orders → approved DNS resolver UDP/TCP 53
  Monitoring → Orders metrics TCP/9090

Deny:
  Frontend → DB
  Dev → Prod DB
  Unknown → management
  Orders → arbitrary Internet egress
```

**A policy named `default-deny` means nothing if enforcement is missing, selectors fail to match, or broad allow rules exist elsewhere.** Define success via **live tests**, never by manifest existence alone.

## 4. Inventory and Dependency Mapping Before Writing Firewall Rules

Microsegmentation typically fails not from missing tools, but from **incomplete knowledge of legitimate communication flows**. Real networks hide month-end batch jobs, backups, health probes, monitoring, DNS, IAM/KMS, and DR links invisible in a single day's trace.

### 4.1. Asset and Workload Inventory

Every entry should capture at least:

| Field | Example | Why Needed |
|---|---|---|
| Workload/Service | `orders-api` | Identifies business function |
| Owner/On-call | Team Orders | Approvals and incident triage |
| Environment | `prod` | Blocks unintended Dev → Prod links |
| Classification | `internal`, `restricted` | Sets strictness tier |
| Workload identity | Kubernetes SA / VM instance ID | Avoids static IP dependence |
| Runtime/network | VM, bare metal, Pod, subnet/VPC | Selects the right PEP |
| Addresses/ports | Pod/VM IP, listener TCP/8080 | Validates exact paths |
| Dependencies | DB, DNS, queues, partner APIs | Drives allow rules |
| Authentication | mTLS, DB auth, OAuth | Separates network allow from app auth |
| Logs | Flow, proxy, application audit | Forensics and compliance |
| Lifecycle | Autoscale, schedules, DR | Prevents rollout outages |

### 4.2. Building a Dependency Graph

Valid evidence sources include:

- Observed network flows spanning full batch/backup cycles.
- Service mesh telemetry with **peer identities and request labels**.
- Kubernetes Services/EndpointSlices, Deployments/labels, VPC/VNet routes.
- Team-maintained IaC and policy definitions.
- Application traces, connection-pool configs, and service catalogs.
- Owner interviews and DR runbooks.

**Flow logs show only that traffic occurred**, not that traffic **should be permitted**. A compromised workload might scan ports; blindly “auto-allowing all observed flows” institutionalizes reconnaissance. Require **business justification and owner sign-off** per flow.

### 4.3. Classifying Dependencies

| Type | Example | Scoping Considerations |
|---|---|---|
| Sync API | Frontend → Orders HTTP/8080 | Client identity, TLS, timeouts |
| Database | Orders → PostgreSQL TCP/5432 | Source workload, DB roles, HA endpoints |
| Queue/cache | Orders → Broker TLS/5671; Redis TLS/6379 per setup | Service identity/ACLs, encryption |
| DNS | Pods → resolver UDP/TCP 53 | CoreDNS/NodeLocal/managed DNS paths |
| Identity | App → IdP/JWKS/KMS | Endpoints and token/cert rotation |
| Monitoring | Prometheus → metrics; app → OTel collector | Pull vs. push directions differ |
| Operations | Bastion/JIT admin → management endpoint | MFA/PAM, expiry, logging |
| Backup/DR | DB → backup system / standby region | Scheduled runs; needs failover tests |
| External APIs | Worker → payment provider HTTPS | Egress proxy/private egress, TLS checks |

### 4.4. Clarifying Sources/Destinations Behind NAT

Example:

```text
Pod Orders: 10.244.2.10
Node:       10.20.1.15
NAT egress: 198.51.100.10  (documentation address)
Partner observes: NAT egress address
```

From the partner's side, many Pods share one NAT IP. Correlate **Pod UID/service account + node + NAT/session timestamps + request IDs**, and never grant a whole NAT IP broad access to sensitive databases or services simply because “that's the app IP”.

### 4.5. Directional Flow Matrices

Document per flow:

```text
Source service / identity:
Destination service / identity:
Network source/destination actually observed:
Protocol / destination port:
Ingress and egress enforcement points:
Authentication (TLS/mTLS/IAM):
Authorization owner:
Business justification:
Expected ALLOW or DENY:
Failure/rollback impact:
Test evidence:
```

This matrix serves as the **contract among app, platform, network, and security teams**; YAML policies and SG rules merely implement parts of it.

## 5. Reference Architecture: Multiple Enforcement Points, One Security Strategy

Organizations span cloud-native apps, legacy VMs, Windows servers, Kubernetes, and on-prem. No single PEP covers every packet path. Place controls **where traffic actually travels**.

### 5.1. Cross-Tier Flows

```mermaid
flowchart TB
    USER["User / Device"] --> Z["ZTNA Gateway / Identity Proxy"]
    Z --> EDGE["Application Edge / LB"]
    subgraph PROD["Production workloads"]
       WEB["Frontend"]
       API["Orders API"]
       DB["Customer DB"]
       MET["Monitoring"]
       WEB -->|"HTTPS/mTLS + policy"| API
       API -->|"TLS/5432 + policy"| DB
       MET -->|"Metrics authorized"| API
       WEB -. "DENY direct database" .-> DB
    end
    EDGE --> WEB
    DEV["Development workloads"] -. "DENY Prod DB" .-> DB
    ADMIN["Privileged admin"] --> PAM["PAM / JIT / Bastion"]
    PAM -->|"Scoped management"| DB
```

Corresponding control layers:

- **Edge/Identity:** ZTNA or gateways verify user/device/session before app entry.
- **Segment:** VPC/VNet routing domains and firewalls separate tiers and environments.
- **Workload:** host agents/SGs/CNI rules constrain VM/Pod sources and destinations.
- **Service:** mTLS peer identity, mesh/service authorization, and JWT verification.
- **Resource:** DB credentials, IAM policies, application ABAC.
- **Observability:** correlates source identity, flow verdicts, policy versions, and action logs.

### 5.2. Place Enforcement Close to Protected Resources

If firewalls exist only at the Internet edge, VM A → VM B traffic **on the same subnet** skips them entirely. Options include:

- Host-level firewalls/agents on VM A and/or VM B.
- Hypervisor/SDN distributed virtual firewalls.
- Cloud security groups bound directly to ENIs/workloads.
- Kubernetes CNI NetworkPolicies on Pod datapaths.
- Application proxies/mesh gateways adjacent to services.

**More middlebox firewall appliances do not automatically mean better segmentation.** Hairpinning all east–west flows through NVAs adds latency, cost, and failure domains; distributed workload enforcement keeps controls local while demanding synchronized policy and identity governance.

### 5.3. Source, Destination, or Bilateral Enforcement?

| Placement | Benefits | Trade-Offs |
|---|---|---|
| Source egress | Stops compromised workloads reaching unauthorized targets | Gaps if source is tampered or lacks agents |
| Destination ingress | Protects sensitive targets even if callers are unconstrained | Does not block data exfiltration elsewhere |
| **Bilateral** | Defense in depth with clear directional accountability | Requires coordinating rules, DNS, telemetry, change control |
| Gateway/proxy | L7 identity, user policies, central auditing | Protects only proxy-traversed flows; bypass risks |

In Kubernetes NetworkPolicy, when sources are egress-isolated **and** destinations are ingress-isolated, traffic needs **both sides to ALLOW**. With stateful SGs/NSGs/host firewalls, return packets of permitted flows are tracked automatically; avoid manually mimicking stateless ACL pairs unnecessarily.

### 5.4. Distinguish Network, Identity, and Object Permissions

An authorized flow:

```text
Source: orders-api workload identity
Destination: customer-db TCP/5432
Network: ALLOW
Transport: TLS server identity verified
DB login: app service credential valid
SQL role: can read/update only approved tables
User context: app checks tenant/order ownership
```

**Microsegmentation solves only network reachability.** If the DB credential can read every tenant, compromising `orders-api` still exposes data over the allowed flow. Authorization and secrets hygiene bound the **blast radius inside ALLOW paths**.

## 6. Deriving Policies from a Flow Matrix: E-Commerce Example

### 6.1. Workloads and Identities

Illustrative system:

| Workload | Environment | Logical Identity | Listener |
|---|---|---|---|
| Web frontend | Prod | `prod/frontend` | HTTP/8080 |
| Orders API | Prod | `prod/orders-api` | HTTP/8080 |
| Payment worker | Prod | `prod/payment-worker` | HTTPS/8443 outbound |
| Customer DB | Prod | `prod/customer-db` | PostgreSQL/5432 |
| Collector | Ops | `ops/otel` | OTLP/4317 |
| Dev CI job | Dev | `dev/ci-runner` | No DB access |
| Bastion | Mgmt | `mgmt/bastion` | Workflow-gated SSH/RDP |
| DNS resolver | Shared | `shared/dns` | UDP/TCP 53 |

Logical names serve as **design-time sources of truth**. Enforcement engines map them onto service accounts, SG IDs, host tags, Pod labels, mTLS principals, or CIDRs backed by trusted source verification.

### 6.2. Allow/Deny Matrix

| Source | Destination | Port/Protocol | Verdict | Additional Controls |
|---|---|---|---|---|
| Ingress gateway | Frontend | TCP/8080 | **ALLOW** | Gateway identity, app auth |
| Frontend | Orders API | TCP/8080 | **ALLOW** | mTLS, request authorization |
| Orders API | Customer DB | TCP/5432 | **ALLOW** | TLS, least-privilege DB credentials |
| Orders API | OTel Collector | TCP/4317 | **ALLOW** | Collector identity, retention |
| Approved workloads | DNS resolver | UDP/TCP 53 | **ALLOW** | Designated resolver path |
| Payment worker | Approved payment endpoint | HTTPS/443 | **ALLOW** | Egress proxy/endpoint policy, tokens |
| Bastion | Approved management endpoints | Required ports | **ALLOW** | MFA/PAM/JIT, audit |
| Frontend | Customer DB | TCP/5432 | **DENY** | No direct business need |
| Dev CI | Customer DB | Any | **DENY** | Dev → Prod boundary |
| Unknown workloads | Management | Any | **DENY** | No owner or approval |
| Orders API | Arbitrary Internet | Any | **DENY** | Only approved external services |

### 6.3. Business-Intent Policy Pseudocode

```yaml
# CUSTOM PSEUDOCODE ONLY — NOT valid schema for Kubernetes,
# Istio, AWS, Azure, or any specific microsegmentation product.
policy_set: production-microsegmentation
default: deny

allow:
  - source: prod/frontend
    destination: prod/orders-api
    protocol: tcp
    destination_port: 8080
    purpose: orders-frontend-api
    require_peer_authentication: true
  - source: prod/orders-api
    destination: prod/customer-db
    protocol: tcp
    destination_port: 5432
    purpose: order-persistence
    require_db_authentication: true
  - source: prod/orders-api
    destination: ops/otel
    protocol: tcp
    destination_port: 4317
    purpose: traces-export

deny_expectations:
  - source: prod/frontend
    destination: prod/customer-db
  - source: dev/ci-runner
    destination: prod/customer-db
  - source: unknown
    destination: mgmt/*

audit:
  owner: platform-security
  negative_tests_required: true
  review_frequency: periodic
```

`default: deny` here states **intent**. Real enforcement requires translating into native PEP policies and proving matching scope and semantics.

### 6.4. Why Avoid Blanket “Prod → Prod Allow” Rules?

Allowing any `environment=prod` workload to reach any other `environment=prod` workload leaves massive blast radii upon breach. Environment is **one attribute to verify**, never sufficient justification for universal lateral connectivity.

Strong designs specify **source role, destination role, port, and business purpose**, with time-bounded monitored exceptions (e.g., incident response).

### 6.5. Network Permissions Adapt While Applications Keep Running

When deploying a `orders-api-v2` canary, Pod IPs change, VMs autoscale, or instances shift AZs. Binding policy to managed identity labels or service accounts keeps `orders-api-v2` reaching the DB without widening subnet CIDRs. Still watch out:

- Misapplied labels can drop valid traffic or bypass baseline isolation.
- Over-shared service accounts lump unrelated workloads into the same allow set.
- Controller/agent disconnects delay policy propagation.
- New public endpoints introduced by a deploy can bypass existing network locks.

Pair identity-based policy with **deployment-time tests** and coverage alerts rather than assuming label-based trust handles itself.

## 7. Implementing Microsegmentation on VMs and Bare Metal

Non-Kubernetes environments still need microsegmentation. VMs sharing a VLAN talk directly over L2; firewalls sitting solely on inter-VLAN routers never see intra-subnet east–west traffic.

### 7.1. Host Firewalls and Endpoint Agents

On Linux/Windows, host firewalls or microsegmentation agents enforce policy adjacent to processes:

- Allow `orders-api` hosts inbound TCP/8080 solely from approved callers.
- Allow DB hosts inbound TCP/5432 solely from `orders-api` hosts.
- Block inbound management ports from user endpoints and dev segments.
- Restrict egress solely to DNS, KMS, monitoring, and approved external targets.

**Limitation:** Sufficiently privileged root/admin compromises on the host can tamper with local firewalls or agents. Pair with **tamper protection, central policy management, OS hardening, EDR, and host IAM** rather than treating same-host agents as unbreakable against kernel compromise.

### 7.2. Virtual Distributed Firewalls

Hypervisor/SDN platforms frequently implement distributed firewalls directly on virtual NICs/switches for intra-subnet VM flows. Benefits and caveats:

- Eliminates hairpinning all VM-to-VM flows through physical firewalls.
- Matches VM tags/security groups/context rather than static CIDRs alone.
- Requires rule ordering, tag governance, vSwitch visibility, and controller HA.
- Must still verify **VM ↔ bare-metal** traffic and out-of-overlay paths.

**Never assume every VM is protected merely because “the fabric has a distributed firewall”** while unmanaged hypervisors, legacy VLANs, cross-cloud links, or exception rules exist.

### 7.3. Inspecting Linux Host Policies (Read-Only)

Check network/host firewall state in authorized environments:

```bash
# Read-only inspection in authorized labs/hosts.
ip -br address
ip route
ip -6 route
ss -ltnp

# Availability depends on OS packages:
sudo nft list ruleset
sudo iptables -S
```

`nft`/`iptables` may not reflect the sole source of truth when eBPF, dedicated host agents, or external firewalls run alongside them. Never install/flush rules mid-investigation, and **never run `iptables -F` or `nft flush ruleset`** “to see if traffic works” on live servers.

### 7.4. Windows Workloads

Windows Defender Firewall and endpoint controls filter inbound/outbound traffic by application, port, profile, or remote address via centralized management.

```powershell
# Read-only inspection on Windows hosts; modifies nothing.
Get-NetIPConfiguration
Get-NetTCPConnection -State Listen
Get-NetFirewallProfile
Get-NetFirewallRule -Enabled True
```

A host rule matching a `RemoteAddress` CIDR **does not verify the calling application**. Identity-aware workload enforcement requires trusted source binding at enforcement time—never treat shared NAT IPs as application identities.

### 7.5. Limitations of Agent-Based Segmentation

Evaluate gaps carefully:

- Bare-metal appliances incapable of running agents.
- Newly booted VMs/golden images before agent enrollment completes.
- Agent crashes, lost policy sync, or local tampering.
- Bootstrapping, patching, and log-shipping traffic before full readiness.
- Same-vSwitch or hardware-offloaded flows bypassing user-space hooks.
- Clustered services shifting dynamic ports or failover virtual IPs.

Where agents cannot run, enforce boundaries with **network firewalls, SDN, cloud SGs, or identity proxies** rather than creating permanent “unmanaged allow-all” rules.

## 8. Implementing on Cloud VPCs/VNets: SGs/NSGs, Private Endpoints, and Transit

Cloud microsegmentation builds on native primitives while requiring exact understanding of **provider semantics and enforcement boundaries**.

### 8.1. Common Building Blocks

| Layer | AWS | Azure | Google Cloud |
|---|---|---|---|
| Logical networks | VPCs/subnets | VNets/subnets | Global VPC networks/regional subnets |
| Workload/network firewalls | Security Groups / NACLs; managed firewalls | NSGs / Azure Firewall | VPC firewall rules / hierarchical policies |
| Private service access | VPC endpoints / PrivateLink | Private Endpoints / Private Link | Private Service Connect / Private Google Access |
| Inter-network transit | Peering, Transit Gateway | Peering, Virtual Hub/WAN | Peering, Network Connectivity Center |
| Identity/resource | IAM, service roles, resource policies | Managed identities / RBAC | IAM / service accounts, resource policies |

This summary is **high-level**; features are not strict one-to-one equivalents. Verify effective routes and actual policy evaluation per cloud.

### 8.2. AWS SG-to-SG: Security Group Membership Is Not User Identity

DB SGs can accept inbound TCP/5432 referencing source **`sg-orders`**, subject to network topology and SG-referencing support.

```text
orders instances/ENIs with SG=sg-orders
       |
       | TCP/5432 (source SG reference)
       v
DB instances/ENIs with SG=sg-database
```

As instances scale or change private IPs, SG membership keeps matching. Caveats:

- SG membership lives in cloud IAM/control plane; anyone allowed to attach ENIs to `sg-orders` changes reachability.
- SG-to-SG **neither verifies JWT users nor distinguishes processes inside a VM**.
- VPC peering/transit SG referencing carries topological limits; never assume universal cross-network support.
- Stateful SGs do not guarantee egress traverses central inspection or that public endpoints stay closed.

### 8.3. Azure NSGs and Google Cloud Firewalls

Azure NSGs match source/destination addresses, service tags, ports/protocols, and priorities. GCP firewalls target networks, tags, service accounts, and hierarchical policies.

**Never treat tags as cryptographic identities.** Principals authorized to change VM tags, attached service accounts, or firewall rules can open traffic the data plane meant to restrict. Lock control planes via RBAC/IAM, org guardrails, IaC reviews, and audit trails.

### 8.4. Routes Do Not Grant Permission, and Firewall Rules Do Not Create Routes

Having a route to `10.20.30.5` **never implies** security policy allows traffic. Conversely, adding an SG/NSG rule for TCP/5432 **creates zero connectivity** if peering, transit, endpoints, or return routes are missing.

Verification order:

```text
DNS → effective route → network policy → listener/TLS → IAM/app authorization
```

This matters doubly with hub-and-spoke, peering, hybrid VPN/BGP, or firewall NVAs where **more-specific routes** can bypass default firewall paths.

### 8.5. “Private Subnets” Do Not Hide Public Exposure

A private backend reached through a public LB or API Gateway remains **exposed via public ingress**. Managed storage and databases also expose public service endpoints independent of customer VPC NICs.

Microsegmentation inventories must capture:

- Public IPv4 **and global IPv6** addresses.
- Load Balancers, API Gateways, and serverless/function URLs.
- Storage/managed-DB firewall and public-access toggles.
- Alternate origin endpoints skipping WAFs.
- Private service endpoints, split-horizon DNS, and egress routes.
- IAM permissions allowing network/resource exposure changes.

**A private IP never equals a private service**, nor **“accessible solely to authorized users”**.

### 8.6. Transit Hubs Multiply Reachability

Spokes linked to one transit hub can reach each other whenever route propagation allows it—letting a Dev VM hit a Prod DB across the hub even without direct peering.

When segmenting:

1. Enforce separate route domains/prefix filters and segmentation at the hub.
2. Enforce policy directly at destination workloads/DBs, not solely at the hub.
3. Prevent bypasses via direct peering, service endpoints, VPNs, or managed paths.
4. Check return paths and stateful firewall/NVA high availability.
5. Audit which IAM principals can create attachments, edit routes, or alter SGs.

A cloud diagram with a “central firewall” icon **does not prove east–west traffic traverses it**. Verify live effective routes and flow logs from real sources.

## 9. Kubernetes Microsegmentation: Namespaces, Pods, CNIs, and NetworkPolicies

Kubernetes shifts constantly: Pods reschedule across IPs, replicas scale, and Services load-balance over DNS/VIPs. Anchor segmentation to **Pod selectors, namespaces, service account identities, and workload ownership** rather than hardcoded Pod IPs.

### 9.1. Distinguishing Kubernetes Namespaces from Network Isolation

Namespaces are **logical scopes for resources and RBAC**, not default firewalls. Pods across namespaces talk freely whenever CNI routing and policies allow. A `ClusterIP` Service likewise performs **no caller authentication**.

In standard NetworkPolicy:

- Policies live inside **one namespace**.
- `spec.podSelector` selects **Pods in that same namespace**.
- `Ingress` and `Egress` isolate **independently**.
- Unselected Pods/directions remain **unisolated by standard NetworkPolicy** (other layers may still filter).
- Allow rules across multiple NetworkPolicies are **additive (union)**, with no ordered explicit-deny rules in core API.
- The **CNI plugin must enforce NetworkPolicy**, not merely accept YAML objects.

### 9.2. Namespace-Wide Default Deny

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

`podSelector: {}` matches **all Pods in `commerce`**, including future Pods with any labels. Listing both `Ingress` and `Egress` with empty rules blocks traffic unless **another additive policy explicitly allows it**.

**Never deploy this directly into production before completing your allow matrix**, or DNS, telemetry, app calls, KMS/identity, mesh control planes, and probes will break.

### 9.3. Allow Frontend Egress to Orders

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-orders
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
```

This opens **egress** only from `frontend` Pods to `orders-api` Pods on TCP/8080 within the same namespace. Because both endpoints sit under default-deny, also add **Orders ingress**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-ingress-frontend
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

**Together, both policies** permit `frontend → orders-api`. Test against the real Service/port/CNI: if `frontend` calls Service port `80` mapped to Pod `targetPort=8080`, whether policy evaluates pre- or post-DNAT varies by CNI.

### 9.4. Bidirectional Orders → Database Policies

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-egress-database
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-ingress-orders
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
```

**Caveat:** This assumes the DB runs **inside a Pod** in the same namespace. Managed cloud databases live outside the cluster and cannot match `podSelector`. Use bounded `ipBlock` egress, cloud SGs/NSGs/private endpoints, egress proxies, and DB TLS/credentials instead—never assume Pod labels select managed DBs.

### 9.5. DNS Is an Explicit Dependency

Egress isolation can block CoreDNS / NodeLocal DNS. Sample rule when CoreDNS runs in `kube-system` labeled `k8s-app=kube-dns`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: commerce
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Do not copy verbatim if DNS does not target selected CoreDNS Pods.** Clusters running NodeLocal DNSCache, host proxies, or Service VIPs differ in DNAT and node-local handling across CNIs. Check `/etc/resolv.conf`, live DNS IPs/ports, CNI behavior, and labels first.

### 9.6. Combining `namespaceSelector` and `podSelector` Correctly

To let Prometheus Pods in `observability` scrape `orders-api:9090`:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: observability
        podSelector:
          matchLabels:
            app: prometheus
    ports:
      - protocol: TCP
        port: 9090
```

Placing `namespaceSelector` and `podSelector` in the **same peer item** creates an **AND** rule (right namespace **and** right Pod label). Splitting them into **two separate `from` list items** creates **OR** logic, exposing far more sources than intended.

The snippet above is an illustrative **`spec.ingress`** block belonging inside a target NetworkPolicy with the right destination `podSelector`. If Prometheus is egress-isolated too, add matching egress rules in `observability`.

### 9.7. What NetworkPolicy Does Not Block on Hosts/Pods

Evaluate scope limits carefully:

- Containers **inside the same Pod** share a network namespace; NetworkPolicy cannot isolate `localhost` between sidecars/containers.
- Pods with **`hostNetwork: true`** share the host namespace, where CNI Pod rules may not apply identically.
- Kubelet, node probes, and host-to-Pod traffic vary in exemption and support across CNIs.
- `hostPort`, `NodePort`, `LoadBalancer`, Ingress/Gateway, and SNAT follow distinct packet paths.
- eBPF/overlay CNIs evaluate Service VIPs differently from plain host iptables chains.
- Standard NetworkPolicy lacks FQDN allowlists, HTTP path/method filtering, and mTLS checks.

When strict guarantees matter, **test from exact sources along live paths** and layer host firewalls, cloud policies, and service mesh/app authorization.

### 9.8. Label Spoofing and ServiceAccounts

Any principal permitted to create/edit Pods or Deployments sets Pod labels. If an attacker launches a Pod labeled `app=orders-api`, label-only NetworkPolicies grant unintended network reachability.

Mitigations:

- Lock label and namespace mutations via RBAC and admission policies.
- Assign distinct ServiceAccounts per workload rather than sharing one namespace-wide SA.
- Use identity-verified CNI/microsegmentation where supported.
- Pair with mTLS/service mesh peer identity checks plus backend user/context validation.
- Enforce namespace-wide default deny so newly created Pods **never start unisolated**.

**Labels are useful metadata, not cryptographic signatures.**

## 10. Service Mesh: Identity- and Request-Level Segmentation

Kubernetes NetworkPolicy governs L3/L4 reachability. Service meshes like Istio add **mTLS peer authentication** and **L7 authorization**—strictly for traffic traversing supported mesh datapaths.

### 10.1. When L4 Permits Yet L7 Must Deny

```text
Frontend -- TCP/8080 allowed --> Orders API
                               |
                               +-- GET /orders -> allowed for valid identity
                               |
                               +-- POST /admin -> denied by service authorization
```

NetworkPolicy may let `frontend` connect to Orders TCP/8080 without letting `frontend` invoke all HTTP routes. Istio/Envoy or the application enforces **mTLS source principals, JWT request principals, and methods/paths** as configured.

### 10.2. PeerAuthentication Example

```yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: orders-strict-mtls
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  mtls:
    mode: STRICT
```

In a sidecar dataplane, this mandates inbound mTLS for `orders-api`; it **neither limits which peers may call which endpoints** nor validates end-user JWTs. Verify effective policies, mesh enrollment, and probe settings.

### 10.3. Service-Principal AuthorizationPolicy Example

```yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: orders-only-frontend-reads
  namespace: commerce
spec:
  selector:
    matchLabels:
      app: orders-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/commerce/sa/frontend"
      to:
        - operation:
            methods: ["GET"]
            paths: ["/orders", "/orders/*"]
            ports: ["8080"]
```

In an Istio sidecar enforcing HTTP L7:

- The peer mTLS principal must match `frontend`'s ServiceAccount.
- Only configured **`GET /orders*`** operations pass.
- Non-matching requests are denied whenever an ALLOW policy applies, **absent overlapping ALLOW or higher-precedence policies**.

**This does not enforce end-user JWTs.** Requiring user auth demands `RequestAuthentication`/JWT validation **plus** `AuthorizationPolicy` checking `requestPrincipals`, alongside backend authorization.

### 10.4. Peer Authentication Differs from User Authorization

A compromised `frontend` Pod retains its **valid mTLS identity** and can abuse permitted API routes. Therefore:

- Narrow network and service operations to the minimum required.
- Validate user JWT issuers/audiences where human context applies.
- Enforce ownership, tenant, and role rules inside the app—never trust `GET` + peer identity blindly.
- Apply rate limits and anomaly detection on permitted flows.

### 10.5. Sidecar, Ambient, and Gateways

**Not every Pod or packet traverses a sidecar or waypoint automatically.** In Istio ambient mode, ztunnel handles L4 identity/mTLS while waypoints handle L7 rules. Applying an L7 `AuthorizationPolicy` where traffic skips waypoints fails silently or drops unexpectedly depending on version and attachment (`selector`/`targetRefs`).

An accepted YAML policy **proves nothing** unless the datapath inspects HTTP/JWT. Verify explicitly:

1. Where is traffic intercepted?
2. Where is L4 mTLS verified?
3. Where is L7 authorization evaluated?
4. Do direct Pod IP, NodePort, `hostNetwork`, or alternate gateway bypasses exist?
5. Do NetworkPolicies and cloud firewalls block non-mesh paths?

### 10.6. Never Replace All Network Segmentation with a Service Mesh

Service mesh controls shine among enrolled services, yet:

- Databases and custom TCP protocols lack HTTP path semantics.
- Legacy VMs or bare-metal appliances sit outside the mesh.
- Node/control-plane traffic or unmeshed endpoints can bypass proxies.
- Compromised privileged/root containers can escape sidecar iptables redirection.

Combine **CNI/host/cloud firewalls + service mesh + application authorization** across layers.

## 11. ZTNA User Access and Backend Microsegmentation

Remote staff entering an app through a ZTNA gateway represent a strong start—yet **behind that app**, paths toward databases and internal APIs still need microsegmentation.

### 11.1. Contractor Access Flow

```mermaid
flowchart LR
    U["Contractor device"] --> ID["IdP + MFA + device posture"]
    ID --> Z["ZTNA application gateway"]
    Z -->|"Approved app"| W["Ticketing Service"]
    W -->|"Only necessary service calls"| D["Ticketing DB"]
    U -. "DENY direct DB" .-> D
    W -. "DENY payroll" .-> P["Payroll Service"]
```

**ZTNA** verifies user/device/session admission to Ticketing. **Microsegmentation** blocks Ticketing or remote clients from reaching Payroll or DB management. **App authorization** ensures contractors read only assigned tickets.

### 11.2. Broad-Network VPN vs. App-Specific Access

A VPN pushing `10.0.0.0/8` routes opens wide **network reachability** unless internal firewalls lock down destinations. App-specific ZTNA narrows exposed apps; for legacy protocols needing a VPN, pair tunnels with microsegmentation and PAM.

**Replacing a VPN with ZTNA does not complete Zero Trust.** Workload-to-workload traffic, device health, session lifetimes, service identities, and data permissions still need enforcement.

### 11.3. Context-Driven Session and Re-Evaluation Rules

Signals like identity, MFA, compliance, network risk, session age, and resource sensitivity shape user access without requiring checks on every packet. Policy must answer:

- When do re-authentication or re-evaluation run?
- How quickly are rights revoked if posture fails or a user offboards?
- How do gateways/proxies handle open connections on revocation?
- Do apps enforce short-lived credentials and data-level checks?

Maintain dedicated owners and observability for **workload microsegmentation** and **user ZTNA** aligned around least privilege.

## 12. DNS, Identity, Dynamic IPs, and Egress in Microsegmentation

### 12.1. DNS Resolution Is Not Authorization

Resolving `db.internal.example.test` to a private IP still allows failure—or exposure—at subsequent layers:

- Missing route to that IP.
- Block at firewall/NetworkPolicy.
- Wrong server TLS certificate.
- Rejected DB credentials/roles.
- Tampered DNS record steering toward an unexpected service.

Trace the full chain:

```text
DNS result
    ↓
Route and firewall/network policy
    ↓
Transport TLS/mTLS peer verification
    ↓
IAM/app/database authorization
    ↓
Audit and monitoring
```

**DNS aids discovery, never security identity.** FQDN-based firewall policies require checking resolver caches/TTLs, DNS rebinding, direct-IP bypasses, IPv6 `AAAA` records, and engine limits.

### 12.2. Egress Shifts Across Cloud and Network Paths

A private VM/Pod lacking public IPv4 can still exfiltrate data via NAT gateways, egress proxies, managed cloud gateways, or global IPv6 addresses. An egress-only gateway blocks unsolicited inbound connections yet **never restricts an app to a single approved SaaS**.

Zero-trust egress practices:

- Permit solely approved external destinations and protocols.
- Deploy egress gateways/proxies enforcing workload identity and hostname rules where appropriate.
- Block direct routes, IPv6 leaks, and unauthorized DoH/DoT per policy.
- Enforce TLS cert validation, scoped API tokens, and external authorization.
- Correlate NAT egress flow logs back to source workload identities.

### 12.3. Private Endpoints Still Require IAM

AWS PrivateLink, Azure Private Endpoints, and Google Cloud Private Service Connect provide private transport paths without **granting data read access**.

Verify:

1. Private DNS resolves accurately to the right resource endpoint.
2. Routes and security policies lock down both ends.
3. Public service endpoints are disabled or tightly restricted as intended.
4. TLS hostname/cert validation passes over private DNS names.
5. IAM/service policies and DB auth restrict callers and operations.
6. No unintended alternate public or cross-account private routes exist.

### 12.4. IPv6 and Dual-Stack Parity

Inspecting only `0.0.0.0/0` and IPv4 rules overlooks IPv6 `::/0`, global IPv6 addresses, dual-stack Services/LBs, and `AAAA` DNS lookups. Microsegmentation must:

- Inventory both address families.
- Verify host, CNI, cloud firewall, and route policies for IPv6.
- Preserve required ICMPv6 rather than breaking IPv6 neighbor discovery blindly.
- Test allow/deny over **both IPv4 and IPv6** whenever dual-stack runs.

Lacking public IPv4 does not prove a workload lacks public reachability.

## 13. Threat Modeling: How Microsegmentation Limits Lateral Movement

**Microsegmentation proves its worth under an “assume breach” posture.** Ask: if a workload is compromised, what else can it reach, what credentials can it abuse, can it alter network rules, and will defenders see it?

### 13.1. Compromise Scenario

Assume an attacker exploits an upload bug in `frontend`, gaining code execution inside the frontend process. Seeking customer data, the attacker attempts to:

1. Connect directly to the DB on TCP/5432.
2. Enumerate internal services via DNS/service discovery.
3. Invoke Orders API over a **legitimately permitted path**.
4. Query VM or Kubernetes node metadata/IAM credentials.
5. Attempt container escape, host privileges, or broad Kubernetes API actions.
6. Exfiltrate data via Internet egress.
7. Pivot into Dev/Prod across peering, transit, or hybrid links.

Effective microsegmentation **blocks unnecessary paths**, yet cannot block Step 3 where frontend legitimately needs Orders. There, API authorization and DB least privilege determine data safety.

### 13.2. Attack Paths and Choke Points

```mermaid
flowchart TB
    F["Compromised Frontend"]
    F -. "Network DENY" .-> DB["Customer DB"]
    F -->|"Network ALLOW"| A["Orders API"]
    A --> AU{"JWT / mTLS / Business Authorization"}
    AU -- Insufficient rights --> X["Request DENY"]
    AU -- Valid --> D["Limited Order Operation"]
    F -. "Egress DENY" .-> C["Unapproved external endpoint"]
    F -. "Host/node control" .-> M["Metadata / Management"]
    F -. "Segmentation DENY" .-> V["Dev / Other workloads"]
```

**Never treat drawn DENY arrows as unverified facts.** Map every boundary to an enforcement point, policy version, and live test. If node admins can overwrite CNI rules or IAM roles can edit SGs, attackers can dismantle boundaries via the control plane.

### 13.3. Threat Matrix

| Threat | Exploited Path | Countermeasures |
|---|---|---|
| Compromised frontend → DB | Broad allows or exposed DB | Workload ingress/egress deny + DB auth |
| Dev → Prod lateral pivot | Transit/peering routes + broad CIDRs | Env trust boundaries, firewall rules, workload IDs |
| Stolen service account/token | Authorized traffic on allowed flows | Least-privilege IAM, rotation, app authZ |
| Policy label spoofing | Pod/VM tag masquerades as allowed role | RBAC/admission, tag governance, identity binding |
| SSRF → metadata/cloud APIs | Outbound requests to internal/metadata endpoints | SSRF validation, metadata hardening, egress blocks |
| Direct Pod IP / `hostNetwork` bypass | Traffic skips gateway/mesh | CNI/host/cloud firewalls + bypass tests |
| NAT/egress proxy bypass | Direct IP/IPv6/private route skips proxy | Effective route audits, egress gateways, deny tests |
| Unauthorized policy edits | Broad IAM/RBAC editing SGs/NetworkPolicies | Guardrails, GitOps reviews, tamper-resistant audits |
| CNI/host agent failure | Policies exist without live enforcement | Agent health alerts, fail-mode tests, canaries |
| Over-broad microseg rules | `allow-all` or huge CIDRs | Policy linting, inventories, expiring exceptions |
| Exfiltration via allowed API | Abusing valid service calls | DLP/behavioral analytics, object authZ, auditing |
| BGP/hybrid route leaks | Broad prefix announcements across links | Prefix filters, routing domains, firewalls |
| Incomplete IPv6 locks | Unmonitored dual-stack path | Dual-stack inventory, IPv6 rules/tests |
| Control-plane compromise | Altering identities, policies, or enrollment | Least-privilege IAM, MFA/PAM, out-of-band audits |

### 13.4. Blast Radius Reduction Goes Beyond Packet Drops

To gauge impact qualitatively:

```text
Blast radius ≈ reachable targets
             × privileges available on those targets
             × ability to move or exfiltrate
             × detection/response delay
```

This is a **qualitative reasoning model**, not a formal probability formula. Segmentation cuts **reachable targets**; IAM/DB roles cut available privileges; egress controls cut exfiltration; monitoring and IR cut attacker dwell time.

### 13.5. Allowed Paths Remain Attack Surface

Microsegmentation cannot remove connections required for business operation. A compromised Orders API still holds its allowed DB connection. Pair segmentation with:

- Non-root execution, minimal Linux capabilities, and narrow secrets access.
- Input validation, authZ checks, and BOLA/IDOR/injection/SSRF defenses.
- DB roles limited strictly to required tables and verbs.
- API/DB audit logging paired with anomaly alerts.
- Short-lived workload credentials and secret rotation.
- Outbound restrictions blocking arbitrary admin APIs.

**Never take “frontend cannot reach DB directly” as proof your data is safe from all extraction paths.**

## 14. Common Bypass Paths and Blind Spots

### 14.1. Same Subnet/Host Traffic Misses Perimeter Firewalls

Two VMs on the same L2 segment communicate directly through local switches/vSwitches, invisible to edge firewalls. Enforce host/distributed firewalls or routed inspection rather than trusting perimeter rules.

### 14.2. Kubernetes Co-Located Containers and `hostNetwork`

Containers within one Pod share a network namespace and reach each other over `localhost`; NetworkPolicy isolates at **Pod** granularity only. `hostNetwork` Pods sit inside host netns and often bypass standard Pod CNI policies.

Mitigations:

- Split workloads into distinct Pods wherever network boundaries matter.
- Lock host/admin paths via host firewalls, CNI host policies, and RBAC.
- Restrict `privileged`, `CAP_NET_ADMIN`, containerd/Docker sockets, and `hostPath` mounts.
- Audit local loopback admin listeners inside Pods.

### 14.3. Public Ingress and Alternate Origins

An app behind a WAF/LB that keeps a public IP, debug port, or alternate API Gateway route stays exposed **around edge controls**. Inventory DNS aliases, public endpoints, IPv6 listeners, managed-service public settings, and host ports.

**A ZTNA gateway cannot protect a publicly exposed origin** when attackers call that origin directly.

### 14.4. NAT Masks Source Identity at Layer 3

Multiple Pods share node or NAT egress IPs. Allowing a whole “node subnet” at a DB firewall admits far more workloads than `orders-api`. Never equate shared IPs with identity; use SG/Pod identity mechanisms, mTLS, or strong DB authentication.

### 14.5. Overlay Encapsulation Is Not Encryption

VXLAN/Geneve tunnels move packets between nodes without encrypting payloads. Enforce TLS/mTLS or node-level IPsec/WireGuard where confidentiality requires it, accounting for MTU, latency, and health checks.

### 14.6. Service Mesh Bypasses

Requests skipping sidecars/waypoints evade L7 `AuthorizationPolicy` due to:

- Uninjected/unenrolled Pods.
- Excluded inbound/outbound ports.
- Direct Pod IP routes or tampered iptables redirection.
- `hostNetwork` or custom network paths.
- Ambient mode using L4 `ztunnel` without L7 `waypoint` proxies.

Close gaps with CNI/network segmentation and test **bypass paths** directly rather than hitting only Service DNS.

### 14.7. DNS and IPv6 Workarounds

Filtering DNS at one resolver still lets apps dial hardcoded IPs, DoH/DoT resolvers, or unmonitored IPv6 routes. Enforce controls along **actual transport paths**, not domain names alone.

### 14.8. Route Specificity Overriding Central Inspection

Default routes to a central firewall get overridden by more-specific peering or private-endpoint routes. Central appliances do not inspect traffic automatically just because diagrams put them in the middle—inspect **effective routes per source**.

### 14.9. Infrastructure Control and Support Traffic

Identity/KMS/JWKS, DNS, NTP, metrics, backups, DR, and cert rotation often use ports unseen in brief app tests. Blocking them breaks production and pressures teams into **emergency allow-all overrides** that linger indefinitely.

### 14.10. Policies Configured Yet Unenforced

Rules exist in APIs/consoles yet fail to enforce when:

- The CNI does not support NetworkPolicy.
- Agents failed enrollment or missed syncs.
- Rules bind only to selected interfaces/Pods.
- Selectors or CRD targets mismatch.
- Traffic bypasses proxy interception.

Base verification on **positive/negative traffic probes and enforcement telemetry**, never solely `kubectl get` or `terraform plan`.

## 15. Observability: Correlating Flows, Workload Identity, and Application Audits

Effective microsegmentation reveals **which policy permitted or blocked a flow, which principal sent it, who received it, and what the app executed**.

### 15.1. Telemetry Sources

| Source | Visibility | Limitations |
|---|---|---|
| Distributed/host firewall logs | IPs, ports, actions, rule IDs | Often blind to users/apps |
| Cloud VPC/VNet flow logs | Flow tuples, ENIs/VMs, verdicts | Sampling, aggregation, and NAT mask workloads |
| Kubernetes CNI telemetry | Pods/namespaces, verdicts, policy IDs | Varies by CNI; host/overlay blind spots |
| Service mesh access logs | Authenticated principals, HTTP paths/statuses | Misses traffic bypassing mesh |
| DNS logs | Domain lookups, resolver activity | Caching, direct IPs, and DoH bypass |
| IAM/control-plane audits | SG, route, identity, and policy edits | No data-plane packet visibility |
| Application/DB audits | Users, queries, resource authorization | Does not see packets blocked upstream |
| EDR/NDR | Process/socket context, lateral alerts | Agent gaps and false-positive management |

### 15.2. Logical Flow Record Example

```json
{
  "timestamp": "2026-11-28T09:10:00Z",
  "source_workload": "prod/frontend",
  "source_pod_uid": "pod-uid-example",
  "destination_workload": "prod/customer-db",
  "protocol": "TCP",
  "destination_port": 5432,
  "decision": "DENY",
  "policy_id": "prod-no-direct-web-to-db",
  "enforcement_point": "cni-workload-policy",
  "source_network_ip": "10.244.1.15"
}
```

This is an **illustrative schema**, not a universal CNI/cloud format. Many tools omit `policy_id`, workload identities, or Pod UIDs, especially behind host NAT.

### 15.3. Dynamic IPs Must Be Mapped Over Time

```text
08:00  Pod frontend-x UID=A uses 10.244.1.15
08:30  Pod frontend-x deleted
08:31  Pod batch-y UID=B reuses 10.244.1.15
```

A flow at 08:05 must never be attributed to `batch-y` simply because `batch-y` owns that IP later. Retain timestamped **Pod UID/IP lease/node/service account history** alongside VM autoscaling and NAT mappings.

### 15.4. Measure Both Coverage and Effectiveness

| Metric | Meaning |
|---|---|
| % critical workloads under verified enforcement | Exposes unprotected blind spots |
| % flows mapped to approved policy | Identifies unowned or undocumented dependencies |
| Count of overly broad allow rules | Tracks blast-radius creep |
| Unexpected east–west deny spikes | Flags scans, lateral pivots, or app misconfigs |
| Allowed unexpected destinations | Reveals over-permissive rules or new dependencies |
| Policy sync lag/drift | Ensures data planes converge with control planes |
| DNS/mTLS/DB errors and user SLIs | Quantifies availability impact |
| Privileged/`hostNetwork`/unmanaged assets | Flags top bypass candidates |
| Public exposure shifts | Catches accidental origin/gateway openings |
| Audit pipeline health | Ensures “zero alerts” is not broken telemetry |

Spikes in denies during canary drills confirm **controls are working**; deny spikes paired with 5xxs/DNS timeouts point to **missing dependencies**. Context prevents wrong conclusions.

### 15.5. Correlating Control Plane and Data Plane

```mermaid
flowchart LR
    A["Policy/IAM/Route changes"] --> S["Security analytics / SIEM"]
    F["Network/CNI/Firewall flows"] --> S
    P["Proxy / Service Mesh logs"] --> S
    D["DNS + App/DB audit"] --> S
    S --> T["Timeline: who changed what, who connected where"]
    T --> I["Incident response + policy review"]
```

Sound investigations verify:

1. Which policy version enforced at the exact flow timestamp?
2. What were the true workload/user identities across NAT, tokens, and certs?
3. Which PEP permitted or denied the connection?
4. Did the destination app accept the call and grant data access?
5. Did any IAM, label, or route edits happen nearby?

**Never log bearer tokens, private keys, Authorization headers, or unnecessary customer data** inside flow telemetry. Enforce least privilege, retention limits, and access audits on logs.

## 16. Phased Rollout: Avoiding “Deny-All Then Put Out Fires”

Microsegmentation causes outages whenever enforced against incomplete dependency maps. Mature rollouts start with discovery and design, stepping gradually toward strict enforcement.

### 16.1. Phase 0 — Governance and Ownership

Establish:

- Workloads and environments in scope.
- Designated policy owners and app owners.
- Default baseline rules and exception approval workflows.
- SLOs, maintenance windows, RTO/RPO, and rollback triggers.
- Exact PEP coverage across VMs, Pods, nodes, and cloud services.
- Out-of-band management paths independent of the PEP under test.

### 16.2. Phase 1 — Observe-Only / Discovery

Capture flows long enough to cover:

- Peak business load and periodic batch jobs.
- DNS, identity/KMS, and monitoring.
- HA failovers, backups, and DR drills.
- External dependencies and cert/key rotations.
- Autoscaling, rolling updates, and Pod rescheduling.

**Observe-only discovers baselines; it does not enforce security.** Observed traffic also **never justifies itself**—every flow still needs owner review.

### 16.3. Phase 2 — Approve Policy Intent

Deliver:

1. Inventory + dependency graph.
2. Allow/deny flow matrix.
3. Workload identity and label governance.
4. Mappings from business intent to SGs/NSGs/CNI/mesh/host rules.
5. Positive and negative test suites.
6. Exception list with owners, TTLs, and justifications.

Separate **business paths**, **operational management paths**, and **incident recovery paths** so break-glass mechanisms do not double as everyday backdoors.

### 16.4. Phase 3 — Simulate / Dry Run / Shadow Mode

Where products offer simulation/monitor modes, preview **would-be blocked flows** prior to enforcement. Note standard Kubernetes NetworkPolicy **lacks a built-in API data-plane dry-run mode**; use CNI audit/preview features or staging clusters instead.

Keep distinctions crisp:

- `kubectl apply --dry-run=server` validates API schema acceptance.
- `terraform plan` previews desired-state diffs.
- Policy simulators model rules within tool assumptions.
- **Live traffic tests** prove real data-plane and app behavior.

Only live traffic testing validates end-to-end execution within controlled test scope.

### 16.5. Phase 4 — Canary Enforcement

Start in a low-risk environment or canary namespace:

- Apply minimal baseline isolation while **opening approved dependencies**.
- Monitor DNS, 5xx errors, socket resets, readiness probes, and telemetry drops.
- Verify `frontend → Orders` **ALLOW** and `frontend → DB` **DENY**.
- Test alternate sources, public/secondary origins, and IPv4/IPv6 paths.
- Compare control-plane intent against **effective data-plane policy** across nodes/AZs.

When a test fails, fix the exact rule or path—**never slap on allow-all**.

### 16.6. Phase 5 — Gradual Expansion and Mandatory Change Testing

```mermaid
flowchart TD
    A["Inventory & dependencies"] --> B["Review ALLOW / DENY matrix"]
    B --> C["Preview in observe/simulate if supported"]
    C --> D["Canary enforcement"]
    D --> E{"Positive + negative tests pass?"}
    E -- No --> F["Targeted fix / controlled rollback"]
    E -- Yes --> G["Rollout by workload / namespace / zone"]
    G --> H{"SLO, flow verdict, policy coverage OK?"}
    H -- No --> F
    H -- Yes --> I["Audit, close exceptions, continuous monitoring"]
```

Going forward across autoscales, new services, and label edits:

- Re-verify expected positive flows.
- Re-run all **negative controls** (e.g., Dev → Prod DB).
- Track expiring exceptions and unused ALLOW rules.
- Alert on orphaned/unmanaged workloads.
- Verify CA/JWKS/IAM updates leave authenticated paths healthy.

### 16.7. Scoped Rollbacks

A policy-induced outage rarely warrants tearing down all segmentation. Instead:

- Fix the misconfigured selector or port on **one** workload.
- Restore a missed DNS/identity dependency.
- Roll back only the canary policy version.
- Add a narrow, time-bounded, audited ALLOW rule temporarily.
- Revert to the last known-good route/policy state per change plan.

**Never normalize `delete default-deny` or opening `0.0.0.0/0` as “safe recovery”.** It restores uptime at the price of uncontrolled blast radius.

### 16.8. Integrating CI/CD and Policy-as-Code

Automated checks should flag:

- Policies missing owners or expirations.
- `allow all` sources, destinations, or ports on sensitive workloads.
- Unapproved Dev → Prod openings.
- Overly broad or unstable namespace/Pod selectors.
- New public endpoints, LBs, or SGs bypassing gateways.
- Unenforced workloads missing CNI/agent protection.
- IAM edits granting apps rights to rewrite policies.
- Failed negative regression suites.

**Policy-as-code assists reviews; it never replaces live traffic tests or business sign-off.** Valid syntax can still block monthly backups or critical log shippers.

## 17. Troubleshooting Microsegmentation: Pinpointing the Faulty Layer

Timeouts post-segmentation do not automatically mean firewall drops. Bad DNS, missing Service endpoints, missing routes, NAT/conntrack state, TLS certs, IAM denials, or crashed listeners all fail connections.

### 17.1. Investigation Order

```mermaid
flowchart TD
    A["Workload A cannot reach B"] --> B{"B has listener/ready endpoint?"}
    B -- No --> C["App, service selector, health, port"]
    B -- Yes --> D{"DNS/Discovery returns right target?"}
    D -- No --> E["Resolver, private zone, Service VIP/EndpointSlice"]
    D -- Yes --> F{"Effective route/NAT reaches target?"}
    F -- No --> G["Routes, peering, overlay, VPN/BGP, IPv4/IPv6"]
    F -- Yes --> H{"Source egress + dest ingress allow?"}
    H -- No --> I["PEP verdict, SG/NSG/CNI/host policy, selectors"]
    H -- Yes --> J{"TCP/TLS/mTLS handshake clean?"}
    J -- No --> K["Listener, SNI/SAN, trust, MTU, return path"]
    J -- Yes --> L{"IAM/app/DB authorization valid?"}
    L -- No --> M["Tokens, roles, object ownership, service policy"]
    L -- Yes --> N["Observe latency, errors, SLO and denied path tests"]
```

This is a **logical diagnostic order**, not a fixed packet pipeline across every stack. A CNI can drop packets before host `tcpdump` sees them, and external APIs can return HTTP 403 after TCP/TLS succeed.

### 17.2. Read-Only Commands on Linux

In authorized labs/VMs:

```bash
# Inspect network identity in the current host/container.
ip -br address
ip route
ip -6 route
ip rule show
ss -ltn

# Check resolver and DNS lookups (tools vary by distro).
cat /etc/resolv.conf
getent ahosts db.internal.example.test

# Check local namespace routing; does not replace cloud effective routes.
ip route get 10.20.30.5

# Probe an authorized lab TLS endpoint while enforcing certificate validation.
curl -Iv --max-time 8 https://api.example.test/
```

Minimal containers often omit `getent`/`curl`. Never inject debug tools into production workloads or edit policies casually without change control. `ip route get` reflects only the **local network namespace**, hiding VPC/underlay hops.

### 17.3. Read-Only Kubernetes Inspection

```bash
# Verify context first.
kubectl config current-context
kubectl get pods -n commerce --show-labels -o wide
kubectl get svc -n commerce
kubectl get endpointslices -n commerce
kubectl get networkpolicies -n commerce
kubectl get events -n commerce --sort-by=.lastTimestamp

# Inspect policy scope, Pod labels, and allow rules.
kubectl describe networkpolicy default-deny-all -n commerce
kubectl describe service orders-api -n commerce
```

Seeing a `NetworkPolicy` object **proves nothing about CNI enforcement**. Pods may reside in different namespaces, labels may mismatch, or traffic may traverse host/gateway paths.

### 17.4. Windows Host Inspection

```powershell
# Read-only commands.
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-NetFirewallProfile
Get-NetFirewallRule -Enabled True
Resolve-DnsName db.internal.example.test
Test-NetConnection db.internal.example.test -Port 5432
```

TCP success from `Test-NetConnection` confirms **only L4 reachability**—neither TLS certs, database auth, nor object permissions.

### 17.5. Triaging by Symptom

| Symptom | Hypotheses to Check | Avoid Jumping To |
|---|---|---|
| Pod/VM fails hostname lookup | DNS egress, resolver path, private DNS zones | Blaming app firewall alone |
| DNS works, TCP times out | Route/NetworkPolicy/SG/NACL/listener/return path | Assuming every timeout is a policy deny |
| Direct Pod IP works, Service VIP fails | Service selector, EndpointSlice, NAT/CNI datapath | Claiming microseg broke everything |
| TCP connects, HTTPS cert fails | Trust root, hostname/SAN, mTLS config | Disabling TLS verification as a “fix” |
| App returns 401/403 | User tokens/roles or proxy authZ | Blaming NetworkPolicy packet drops |
| Source A → DB passes, Source B fails | Differing labels, principals, or SG attachments | Suspecting DB-wide outage |
| One node/AZ passes, another fails | Policy sync lag, node/CNI health, routes, overlay | Rebooting the entire cluster |
| Peered networks cannot communicate | Missing bidirectional routes, overlapping CIDRs, firewalls | Assuming peering failed solely because ICMP fails |
| NAT egress works yet audits miss Pod | Missing NAT/source identity correlation | Treating all traffic from one NAT IP as one app |
| IPv4 blocked, IPv6 succeeds | Missing dual-stack listeners, routes, or rules | Closing only public IPv4 |
| Existing TCP session survives policy change | Conntrack/session/agent update semantics | Thinking the new policy failed completely |
| CNI flow logs show zero denies | Scope, sampling, or tool limits | Assuming zero packets arrived |
| Public LB works and direct origin works | Alternate ingress bypasses edge | Assuming edge WAF guards everything |

### 17.6. Inspect at the Right Enforcement Point

Depending on stack, verify:

1. **Host firewall**: effective rules and active interface profiles.
2. **Cloud SG/NSG**: ENI attachments, route tables, effective evaluations.
3. **CNI**: Pod selectors, ingress/egress verdicts, agent sync health.
4. **Service mesh**: verified peer principals, TLS mode, HTTP authZ verdicts.
5. **External proxy/egress gateway**: source identities, destination rules, bypass checks.
6. **Application**: listener state, authN/authZ, DB/IAM errors.

Never inspect one gateway log and conclude **direct Pod-to-Pod traffic** traversed that gateway.

### 17.7. Negative Tests Need a Positive Control

Suppose `Frontend → DB TCP/5432` **must be denied**:

```text
Test 1: Frontend → DB = timeout
Test 2: Orders API → SAME DB = connection succeeds
Evidence: DB listener healthy, route known, CNI/host firewall verdict
```

If Test 1 times out because the DB crashed, segmentation remains unproven. Test 2 confirms the target is live, while policy verdicts and source identities prove **the intended control layer** blocked the forbidden path.

**Never run broad port scans or evade policies** during validation. Use authorized namespaces/workloads, named targets, and bounded probes.

## 18. Twelve Architecture and Incident Scenarios

### Scenario A — Frontend Shares DB Subnet and Connects Directly

**Context:** Firewalls between Web VLAN and Data VLAN look strict, yet Web and DB actually sit on the same overlay/subnet post-migration.

**Cause:** Policy enforced only at inter-VLAN routers; intra-subnet packets never reached that PEP.

**Fix:** Enforce host/distributed firewall/CNI rules directly beside the DB or split routing domains properly; verify `Frontend → DB DENY` even within the same subnet.

### Scenario B — Dev Routes to Prod DB via Transit Hub

**Context:** Dev and Prod VPCs connect to a shared transit hub; route propagation exposes Prod DB from Dev.

**Cause:** Default hub transit enabled across all spokes alongside an overly broad CIDR on the Prod DB SG.

**Fix:** Isolate routing domains/propagation, tighten DB SG/NSGs, require IAM/workload identity and app auth, and inspect all peering/private-service links.

### Scenario C — Default Deny Breaks App DNS

**Context:** Team enables default-deny egress; name-based Service calls immediately time out.

**Likely cause:** Missing UDP/TCP 53 egress to CoreDNS, or NodeLocal DNS follows a path excluded by rules.

**Fix:** Inspect live DNS IPs/ports from source Pods, check CNI verdicts, allow exact approved resolvers—never open arbitrary Internet DNS.

### Scenario D — Another NetworkPolicy Opens All Ingress

**Context:** `default-deny-all` exists, yet another manifest adds `ingress: - {}` to the namespace.

**Cause:** Core NetworkPolicy unions ALLOW rules; broad rules nullify isolation for overlapping Pods.

**Fix:** Inspect **all policies** matching those Pods, narrow or delete the broad rule, and re-run negative tests.

### Scenario E — `hostNetwork` Container Bypasses Pod Policies

**Context:** Standard app Pods stay blocked from metadata, yet a `hostNetwork` DaemonSet reaches it freely.

**Cause:** Host networking operates outside Pod CNI policy assumptions.

**Fix:** Restrict `privileged`/`hostNetwork`, apply host/cloud firewalls and metadata hardening, and test node-namespace paths directly.

### Scenario F — mTLS-Authenticated Service Abused via Valid API

**Context:** Compromised frontend can reach only `orders-api`, yet blasts unauthorized state-changing calls.

**Cause:** mTLS proved **valid frontend workload identity**, while mesh/app authorization remained overly permissive.

**Fix:** Constrain HTTP methods/paths, enforce JWT audiences/scopes, add object-level app authZ, rate limits, and behavioral alerts—never treat mTLS as complete authorization.

### Scenario G — Rolling Update Changes Pod Labels, Breaking or Exposing Policy

**Context:** Upgrading `app=orders-api` to `app=orders-v2` breaks legitimate DB access or leaves new Pods unisolated.

**Cause:** Deployment, Service, and NetworkPolicy selectors drifted out of sync.

**Fix:** Keep namespace-wide default deny active, govern labels tightly, run policy-as-code regression checks, and canary changes—never open the subnet to save a deploy.

### Scenario H — Egress NAT Hides True Source from DB

**Context:** DB firewall allowlists a shared NAT IP, letting unrelated workloads open TCP sockets to the DB.

**Cause:** Network boundaries see only the shared NAT IP, missing service identity.

**Fix:** Restrict traffic pre-NAT at CNI/host/SGs, enforce mTLS/DB auth, use identity-aware egress proxies, and retain NAT-to-workload logs.

### Scenario I — Private Endpoint Bypasses Central Inspection Firewall

**Context:** App default routes go through an egress NVA, yet a private service endpoint creates a direct specific route/DNS entry.

**Cause:** Data plane skips the NVA despite architecture diagrams showing it inline.

**Fix:** Inspect effective routes, DNS resolution, endpoint SGs, and IAM policies rather than trusting NVA logs alone.

### Scenario J — Public Origin Defeats ZTNA Gateway

**Context:** Contractors receive portal access solely through ZTNA, yet the backend retains a public IP / alternate API hostname skipping gateway auth.

**Cause:** Secondary public ingress lies outside the identity-aware PEP.

**Fix:** Lock down origin exposure, allow only trusted proxy identities, enforce backend auth, and test direct IPv4/IPv6 endpoints.

### Scenario K — Microsegmentation Agent Stops Enforcing on Scaled VMs

**Context:** The management console looks green, yet newly autoscaled VMs launched unenrolled or with crashed agents.

**Cause:** Unmonitored coverage gap lacking agent-health/fail-mode alerts.

**Fix:** Monitor enforcement coverage, gate autoscaling on enrollment, backstop with host/cloud firewalls, and test allow/deny on fresh VMs. Never mistake a “configured” UI for live enforcement.

### Scenario L — Post-Deploy Deny Surge May Be Misconfig or Attack

**Context:** Flow drops jump sharply post-deploy; SOC suspects lateral movement.

**Hypotheses:** Either a refactored app hits a newly added valid dependency omitted from policy, or active probing occurred.

**Investigation:** Correlate source process/workload, target, release timestamp, denied rule, retry cadence, EDR/IDS alerts, and app owners. Keep unauthorized traffic blocked while investigating—never open a broad CIDR just to clear alerts.

## 19. Lab: Verifying Whether Microsegmentation Actually Reduces Reachability

This lab **designs and tests** a small Zero Trust network rather than merely multiplying subnets. Use an authorized Kubernetes sandbox or test VMs with equivalent host/cloud firewalls.

### 19.1. Objectives

A lab succeeds when:

- Authorized workloads reach intended targets/ports.
- Unauthorized workloads **get blocked at the expected enforcement point**.
- DNS, health checks, and telemetry continue working.
- No bypasses exist via Service VIPs, Pod IPs, host/network routes, IPv6, or public endpoints within lab scope.
- Policies adapt properly when workloads scale or labels shift.
- Flow logs capture source identity, timestamps, and policy versions.

### 19.2. Lab Topology

```text
Namespace: commerce-lab

Pod frontend     app=frontend     HTTP client / optionally mock listener
Pod orders-api   app=orders-api   listens TCP/8080
Pod database     app=database     mock TCP/5432
Pod untrusted    app=untrusted    TCP test client only

Expected:
  frontend   → orders-api:8080     ALLOW
  orders-api → database:5432       ALLOW
  frontend   → database:5432       DENY
  untrusted  → orders-api:8080     DENY
  untrusted  → database:5432       DENY
  orders-api → arbitrary external  DENY

Separate dependencies:
  DNS resolver      UDP/TCP 53
  metrics collector TCP/9090 or configured target
```

This models **Pod-level microsegmentation** on a NetworkPolicy-capable CNI. For VMs/cloud, translate the exact matrix into host firewalls/SGs/NSGs—never apply Kubernetes YAML onto VMs.

### 19.3. Sample Policy Bundle (Lab Only)

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-default-deny
  namespace: commerce-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-frontend-egress-orders
  namespace: commerce-lab
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-orders-ingress-frontend
  namespace: commerce-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-orders-egress-database
  namespace: commerce-lab
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-database-ingress-orders
  namespace: commerce-lab
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders-api
      ports:
        - protocol: TCP
          port: 5432
```

**Strict limitations of this sample:**

- It creates no namespaces, Pods, listeners, Services, or DNS rules.
- It intentionally **omits DNS** to test direct Pod IP flows; add explicit resolver rules when using names.
- It validates neither mTLS, DB credentials, JWTs, nor business authorization.
- It does not guarantee node/host/Service NAT/overlay/IPv6 enforcement if the CNI has gaps.
- Intended solely for mock services on a policy-aware test CNI. **Do not apply directly to production.**

### 19.4. Verifying State Before Testing

```bash
# Read-only checks against the existing lab context/objects.
kubectl config current-context
kubectl get pods -n commerce-lab --show-labels -o wide
kubectl get svc -n commerce-lab
kubectl get endpointslices -n commerce-lab
kubectl get networkpolicies -n commerce-lab

# Inspect active policy scope and labels.
kubectl describe networkpolicy lab-default-deny -n commerce-lab
```

Verify the mock DB actively listens on Pod IP:5432 using the positive control (`Orders → DB`) before accepting a `Frontend → DB` timeout as proof of denial.

### 19.5. Sample Positive and Negative Connection Tests

In a lab equipped with `nc`:

```bash
# Replace placeholders with lab names/IPs; never copy blindly.

# Expected ALLOW:
kubectl exec -n commerce-lab <frontend-pod> -- \
  nc -vz -w 3 <orders-pod-ip> 8080

# Expected ALLOW:
kubectl exec -n commerce-lab <orders-pod> -- \
  nc -vz -w 3 <database-pod-ip> 5432

# Expected DENY:
kubectl exec -n commerce-lab <frontend-pod> -- \
  nc -vz -w 3 <database-pod-ip> 5432

# Expected DENY:
kubectl exec -n commerce-lab <untrusted-pod> -- \
  nc -vz -w 3 <orders-pod-ip> 8080
```

Minimal containers may lack `nc`. Never install debuggers into production workloads or launch unauthorized privileged Pods. A debug Pod with different labels or ServiceAccount from `frontend` **never represents `frontend`** under policy.

### 19.6. 24-Case Verification Matrix

| ID | Test | Expectation and Evidence |
|---|---|---|
| **MS-01** | Frontend → Orders Pod TCP/8080 | ALLOW; verified server listener + connection log |
| **MS-02** | Orders → DB Pod TCP/5432 | ALLOW; DB positive control |
| **MS-03** | Frontend → DB Pod TCP/5432 | DENY; CNI verdict + MS-02 positive control |
| **MS-04** | Untrusted → Orders TCP/8080 | DENY; source Pod labels/UID verified |
| **MS-05** | Untrusted → DB TCP/5432 | DENY; ingress/egress policy evidence |
| **MS-06** | Orders → unrelated Pod/port | DENY; absent from matrix |
| **MS-07** | Frontend DNS query before DNS allow rule | DENY/timeout per CNI isolation |
| **MS-08** | Add verified DNS allow rule | ALLOW; Service name resolves cleanly |
| **MS-09** | Frontend → Orders via Service VIP/DNS | ALLOW once Service/`targetPort`/CNI align |
| **MS-10** | Call Service with zero ready endpoints | Distinguish Service outage from policy deny |
| **MS-11** | Same flow from unapproved namespace | DENY; namespace selector verified |
| **MS-12** | Scale Orders replica with fresh Pod IP | ALLOW dynamically via labels/controller |
| **MS-13** | Alter Orders label in lab | Baseline deny holds; allow mismatch caught |
| **MS-14** | Inject broad ALLOW rule in monitored canary | Negative regression catches unintended exposure |
| **MS-15** | Proxy/App holds valid mTLS identity | TLS/peer verification passes |
| **MS-16** | Right port, wrong TLS peer identity | mTLS rejects or app AuthZ denies |
| **MS-17** | Valid peer invokes forbidden HTTP route/method | L7/app authorization returns DENY |
| **MS-18** | Approved external API via egress proxy | ALLOW with logged identity/target/audit |
| **MS-19** | Direct external IP bypassing egress proxy | DENY within egress policy scope |
| **MS-20** | Unintended public/NodePort/host access path | No bypass; cloud/host rules hold |
| **MS-21** | IPv6 target/route if dual-stack enabled | Policy parity with IPv4; zero shadow paths |
| **MS-22** | Peering/transit probe from Dev → Prod DB in sandbox | DENY despite existing route |
| **MS-23** | Simulated CNI/agent policy sync fault in lab | Gap detected; recorded FAIL/INCONCLUSIVE |
| **MS-24** | Drill: simulated compromised frontend | Reachable only to ALLOW paths; telemetry traces cleanly |

**MS-14 and MS-20–MS-24** demand elevated privileges and isolated lab topologies. Never run them against user-facing environments; mark `NOT RUN` if unsupported rather than fabricating evidence.

### 19.7. Validating Paths That Must Be Denied

Ask for every negative test:

1. Was the source verified by **Pod UID/workload identity**, not IP alone?
2. Does the target genuinely run a healthy listener/endpoint with valid routing?
3. Did a **positive control** succeed from an authorized caller to that exact port?
4. Which PEP enforced DENY—source egress or destination ingress?
5. Could another overlapping ALLOW policy override or widen access?
6. Are direct IPs, Service VIPs, public endpoints, IPv6, or host paths closed?
7. Do logs record timestamps and policy versions for independent audit?

**A timeout alone proves nothing about segmentation.** DNS typos, missing routes, or crashed apps also time out even over wide-open firewalls.

### 19.8. Evidence Record Template

```text
Test ID: MS-03
Environment: isolated Kubernetes sandbox
Source:
  namespace: commerce-lab
  pod_uid: <verified-source-uid>
  workload: frontend
  source_labels: app=frontend
Destination:
  namespace: commerce-lab
  pod_uid: <verified-destination-uid>
  workload: database
  tcp_port: 5432
Expected: DENY

Control:
  Orders API → same DB port = ALLOW

Enforcement:
  CNI supports NetworkPolicy: confirmed
  Effective policies: recorded
  Flow verdict: recorded if supported
  Route/Service endpoints: inspected

Result: PASS / FAIL / INCONCLUSIVE
Reviewer:
Evidence timestamp:
Rollback/Cleanup:
```

This is a **template**, not executed results. Mark PASS only when evidence separates intentional policy blocks from accidental connectivity faults.

### 19.9. Lab Cleanup

- Delete solely lab-owned resources per approved procedure.
- Leave zero public NodePorts/LoadBalancers, privileged debug Pods, or temporary allow-alls behind.
- Revoke test tokens/credentials and scrub secrets from shell history.
- Archive logs/test outputs per retention policy.
- Confirm production policies remain **completely untouched** by lab namespaces.

## 20. Incident Response: Detecting Lateral Movement or Policy Bypasses

### 20.1. Indicators

SOC alerts may include:

- A frontend process opening sockets to DB or management ports.
- Sharp spikes in CNI/firewall denies spanning multiple destination IPs.
- IAM audit trails showing `allow-all` edits on SGs or NetworkPolicies.
- Egress flows hitting external endpoints unrelated to business tasks.
- Newly launched VMs/Pods lacking enforcement agents or using `hostNetwork`.
- Users/clients using VPN/ZTNA credentials on apps outside their roles.

A single alert rarely proves compromise alone. Correlate **process/network identity, log context, change timelines, and business schedules**.

### 20.2. Investigation Workflow

```mermaid
flowchart TD
    A["Alert: unexpected east-west flow"] --> B["Verify source workload/identity at event time"]
    B --> C["Verify destination, route, policy/enforcement"]
    C --> D{"Unauthorized flow actually reachable?"}
    D -- No --> E["Policy DENY may be working; inspect attempt"]
    D -- Yes --> F["Contain offending path and identity"]
    F --> G["Check cloud/K8s/host control-plane changes"]
    E --> G
    G --> H["Investigate app/DB access and credentials"]
    H --> I["Remediate, validate negative & positive tests"]
    I --> J["Post-incident review and guardrail updates"]
```

### 20.3. Containment Requires More Than Firewall Edits

Upon workload compromise:

1. **Restrict network reachability** at trusted PEPs while preserving required management/forensic access.
2. **Revoke identities/credentials**: service account tokens, cloud IAM sessions, DB credentials, and mTLS certs if exposed.
3. **Protect the data plane and data**: audit app/DB authorization logs and unusual queries.
4. **Assess host/node compromise**: privileged Pods, Docker sockets, agent tampering.
5. **Audit alternate paths**: egress NAT/proxies, peering, public endpoints, IPv6, private service links.
6. **Preserve forensic evidence**: timestamped flow logs, Kubernetes/cloud audits, and policy revisions.

If attackers hold IAM/RBAC rights to rewrite SGs or NetworkPolicies, closing a rule **without revoking control-plane privileges** lets them re-open it. Conversely, revoking IAM tokens without blocking lateral network sockets leaves compromised processes talking over existing paths.

### 20.4. Playbook A — Out-of-Process Policy Widening

1. Identify the modified rule/policy, acting principal, timestamp, and affected scope.
2. Inspect effective data-plane state and check what traffic succeeded during the window.
3. Restore approved baseline rules while confirming legitimate dependencies stay healthy.
4. Revoke or investigate exposed credentials if tampering indicates compromise.
5. Re-test every newly exposed negative path, including IPv6 and alternate endpoints.
6. Tighten GitOps/CI guardrails and policy-drift alerts.

### 20.5. Playbook B — Enforcement Point Stops Enforcing

1. Identify affected hosts/Pods/interfaces/nodes, agent/CNI versions, and sync states.
2. Check whether sensitive data became illegally reachable.
3. Apply interim compensating rules on destination, host, or cloud firewalls within authority.
4. Restore trusted agent/CNI packages and verify policy distribution.
5. Run **ALLOW + DENY** checks across affected assets before closing.
6. Document observed fail-open/fail-closed behavior rather than relying on vendor brochures.

### 20.6. Playbook C — Overly Tight Policy Breaks Production Apps

1. Measure user-facing SLIs and identify blocked source/destination flows.
2. Distinguish intended security blocks from missed legitimate dependencies.
3. Inspect DNS, IdP, KMS, metrics, backups, DR, and certificate rotation traffic.
4. Add a tightly scoped, owner-approved allow rule—or roll back only the canary change.
5. Never flip `default-deny` to environment-wide `allow-all`.
6. Monitor recovery and verify negative security paths remain closed.

### 20.7. Playbook D — Suspected Exfiltration Over an Allowed Flow

An `orders-api` instance legitimately reaches its DB and an approved egress proxy. If attackers abuse those exact paths:

1. Correlate DB/app audits with egress proxy logs—not just network ALLOW counts.
2. Inspect workload processes, user/session context, queries, and access spikes.
3. Constrain accounts, roles, and egress destinations per incident scope.
4. Apply DLP, rate limiting, and stricter API authorization where warranted.
5. Root-cause the underlying app vulnerability or stolen credential.
6. Separate valid business transfers from unauthorized exfiltration.

**Microsegmentation shrinks attack paths, yet cannot alone separate legitimate from malicious payloads riding an authorized channel.**

### 20.8. Post-Incident Record

```text
Incident ID / timeline:
First signal / detection latency:
Affected services / owners:
Source workload identity at event time:
Destination and observed route:
Policy expected vs actual:
Enforcement point / version / health:
Control-plane changes:
Data access evidence:
Containment actions + credentials revoked:
Availability impact:
Negative tests after remediation:
Positive tests after remediation:
Permanent guardrail changes:
Open exceptions with expiry/owner:
Reviewer and closure:
```

Store investigation records under access control and retention policy—omitting raw JWTs, private keys, and unnecessary PII.

## 21. Design Trade-Offs: Finer Granularity Is Not Always Easier to Operate

Microsegmentation generates thousands of source → destination pairs. Managing them manually by IP breaks down under drift and incident recovery. Balance **least privilege, availability, explainability, and operational overhead**.

### 21.1. Matching Policy Granularity to Risk

| Approach | When Suitable | Trade-Offs |
|---|---|---|
| Subnet/tier segmentation only | Simple legacy estates with low churn | Broad blast radius; intra-subnet flows bypass |
| Workload/host-level L4 | Dynamic VMs/Pods needing lateral containment | Identity, agent, and selector governance overhead |
| Service identity + mTLS | Mature PKI/mesh microservice platforms | Cert/control-plane complexity, interoperability, coverage |
| L7 API authorization | Sensitive, multi-tenant APIs | Maintaining method/path/claim semantics and app ownership |
| DB/resource-level permissions | Sensitive regulated data | Does not replace network isolation; demands fine roles |

**Do not hairpin every packet through multiple proxy layers merely to stack policies.** Distributed PEPs enforce L4 near workloads while gateways/services handle L7 authZ. Prioritize **the right choke points and evidence** over sheer appliance count.

### 21.2. Policy Complexity and Change Risk

Warning signs requiring redesign:

- Hundreds of overlapping IP rules lacking workload owners.
- One shared service account or SG tag used across independent apps.
- Every deploy temporarily opens broad firewalls that never close.
- High DENY counts where SOC cannot separate noisy tests from real attacks.
- Uncertainty over which sources currently run ingress vs. egress isolation.
- Canaries pass while autoscaled nodes/Pods miss enforcement later.
- Policy-as-code repos lacking rollback runbooks or negative tests.

**Fewer, well-owned, verifiable policies outperform sprawling ultra-granular rules nobody can prove work.**

### 21.3. Latency and Failure Domain Trade-Offs

| Control | Potential Impact | How to Evaluate |
|---|---|---|
| Host/CNI distributed filtering | Packet overhead, CNI/agent CPU/memory | CPU, throughput, flow drops, p95/p99 latency |
| Service mesh mTLS/proxies | TLS/cert overhead, sidecar CPU/RAM/latency | Handshake rates, connection reuse, proxy metrics |
| Central firewalls/NVAs | Hairpinning, bandwidth saturation, choke points | Effective routes, HA failover, load saturation |
| ZTNA/identity proxies | AuthN/session evaluation latency | Login/error rates, revocation lag |
| Dynamic FQDN/egress rules | DNS resolution caching and policy sync | DNS TTL behavior, churn, failure modes |
| Central policy controllers | Control dependency, rollout convergence lag | Sync latency, offline survival, rollback |

**No universal overhead constant** fits all stacks—benchmark under realistic workloads, traffic paths, and scale.

### 21.4. Prioritizing by Sensitivity and Attack Paths

Under tight resources, prioritize:

1. **Management/control planes**: Kubernetes APIs, hypervisors, backup/identity stores, cloud APIs.
2. **Critical data**: production DBs, secrets, payment/personal records.
3. **Cross-environment boundaries**: Dev/staging → Prod, partner/on-prem → internal.
4. **Public-facing workloads**: internet Web/APIs exposed to RCE/SSRF.
5. **Unmanaged/legacy assets** with wide east–west reachability.
6. **Egress exfiltration channels** and source-identity correlation.

Adapt this **risk-based starting order** to your threat model, compliance mandates, asset inventory trust, and business criticality.

### 21.5. Target Outcomes Must Be Measurable

Instead of declaring “Zero Trust achieved”, measure:

```text
Critical workloads:
  coverage by actual PEP enforcement: measured

Approved flows:
  availability and SLO: measured

Unapproved flows:
  DENY outcomes and PEP evidence: tested

Identity:
  source/destination binding: verified

Drift:
  ownership, review and alerts: operational

Failure modes:
  policy sync outage and emergency rollback: rehearsed
```

These metrics demonstrate **verified connectivity limits and operational discipline**, rather than treating a tool purchase as security strategy.

## 22. Review Questions and Guided Answers

### Question 1. What is the core difference between microsegmentation and VLAN/subnet segmentation?

**Guidance:** Microsegmentation constrains connectivity cleanly down to workloads, services, and resources rather than broad network ranges or IP tiers. VLANs/subnets pair well underneath yet lack sufficient workload granularity alone.

### Question 2. Why does Zero Trust not mean “no private networks”?

**Guidance:** Private networking still cuts external exposure. Zero Trust simply removes **implicit trust** from private placement—still requiring identity, authorization, and enforcement.

### Question 3. Does user ZTNA replace backend microsegmentation?

**Guidance:** No. ZTNA governs user/device → app entry, whereas microsegmentation constrains east–west reachability among internal workloads once traffic enters.

### Question 4. How do a policy engine and an enforcement point differ?

**Guidance:** The engine/control plane computes policy decisions; the enforcement point passes or drops live traffic. Many PEPs enforce pre-pushed rules locally rather than querying controllers per packet.

### Question 5. Why build a dependency graph before enabling default deny?

**Guidance:** To prevent breaking DNS, identity/KMS, metrics, backups, batch jobs, and HA/DR links, and to construct an accurate ALLOW matrix.

### Question 6. If flow logs show `frontend → DB`, should you automatically allow it?

**Guidance:** No. Logs prove traffic happened—possibly from a scan, bug, or intrusion. Every allow rule needs owner approval and business rationale.

### Question 7. Is a NAT gateway's source IP a Pod's identity?

**Guidance:** No. Many Pods/VMs share one NAT IP; track Pod UIDs, service accounts, and timestamped node/NAT mappings instead.

### Question 8. Why do workload SGs and NetworkPolicies still need TLS and app authorization?

**Guidance:** Network rules control only L3/L4 reachability. TLS verifies peer/server identity, while app authZ validates user/service rights and object ownership.

### Question 9. Is a Kubernetes namespace automatically a network boundary?

**Guidance:** No. Namespaces organize resources/RBAC without isolating Pod traffic; CNI NetworkPolicies or external network locks must enforce isolation.

### Question 10. With KNP default-deny ingress/egress, do both sides need ALLOW rules?

**Guidance:** Whenever the source is egress-isolated and the target is ingress-isolated, yes—alongside valid routing and healthy listeners.

### Question 11. Why use `podSelector: {}` for namespace-wide default deny?

**Guidance:** It selects every Pod in the namespace—including new or relabeled Pods—preventing Pods from slipping outside baseline isolation.

### Question 12. Why do multiple NetworkPolicies behave differently from ordered deny firewall lists?

**Guidance:** Standard KNP unions all ALLOW rules. A broad allow policy silently overrides intended isolation even when `default-deny` remains present.

### Question 13. When can Pod-label segmentation be spoofed?

**Guidance:** Whenever a principal allowed to create/edit Pods can attach protected labels or rewrite namespace labels, granting unintended network permissions. Lock with RBAC, admission, and verified workload identities.

### Question 14. Does standard NetworkPolicy isolate two containers sharing one Pod over localhost?

**Guidance:** No. Containers inside one Pod share a network namespace; split them into separate Pods and add local app auth when isolation is required.

### Question 15. Does a `ClusterIP` Service guarantee only authorized callers connect?

**Guidance:** No. Service discovery/routing implies zero authorization; apply NetworkPolicies, service mesh policies, and app permissions.

### Question 16. How far does Istio mTLS protect a request?

**Guidance:** It authenticates peers and encrypts transport between mTLS endpoints. It does not check end users, HTTP routes, or object ownership—pair with `AuthorizationPolicy` and app authZ.

### Question 17. Why is a ZTNA-protected gateway insufficient if the backend keeps a second public origin?

**Guidance:** Attackers skip the gateway and hit the origin directly, bypassing ZTNA policy and identity enforcement. Close all alternate origins.

### Question 18. Can a VM without a public IPv4 address exfiltrate data?

**Guidance:** Yes—via NAT, egress proxies, private service links, or IPv6 routes. Govern outbound destinations and workload identities.

### Question 19. Do VPC peerings `A↔B` and `B↔C` automatically create `A↔C` reachability?

**Guidance:** Standard non-transitive VPC peering does not bridge them automatically; transit hubs or custom route propagation can. Always verify effective routes and firewalls.

### Question 20. Why does `ip route get` inside a Pod not prove the full cloud network path?

**Guidance:** It shows routing inside the Pod's local namespace only, omitting underlay fabrics, NVAs, SGs, host firewalls, Service NAT, and target controls.

### Question 21. Is a TCP timeout enough proof that a PEP denied traffic?

**Guidance:** No. DNS failures, missing routes, or stopped servers also time out; pair negative probes with healthy positive controls and PEP verdicts.

### Question 22. Why test IPv6 explicitly alongside IPv4 microsegmentation?

**Guidance:** Global IPv6 addresses, `::/0` routes, `AAAA` lookups, and missing IPv6 firewall rules frequently open shadow bypass paths.

### Question 23. What happens when NetworkPolicy objects exist yet the CNI lacks enforcement?

**Guidance:** The API accepts the YAML silently while packets pass unfiltered. Verify CNI support, agent health, and negative traffic probes.

### Question 24. If a source is breached while legitimately needing Orders API, does microsegmentation block all attacks?

**Guidance:** No. Abuse can ride the allowed connection; restrict HTTP methods/paths, IAM/DB scopes, and object-level app authZ alongside anomaly detection.

### Question 25. Why avoid deleting `default-deny` when one dependency breaks?

**Guidance:** It blows open lateral reachability for unrelated workloads. Identify the exact dependency and add a scoped, reviewed allow—or roll back the specific canary.

### Question 26. Why govern ownership and edit rights over policy tags?

**Guidance:** Changing tags, service accounts, or labels alters which workloads match allow rules—effectively redrawing security boundaries.

### Question 27. Which evidence groups prove microsegmentation is working?

**Guidance:** Inventory/flow matrices, effective policy coverage, positive + negative live traffic tests, workload identity proofs, route/alternate-path checks, correlated logs, and rollback/IR procedures.

### Question 28. If subnet traffic is blocked at the perimeter firewall, do you still need same-subnet tests?

**Guidance:** Yes, per threat model. Traffic between hosts on the same L2/vSwitch skips perimeter firewalls and requires host/distributed PEPs.

## 23. Zero Trust Microsegmentation Architecture Checklist

### 23.1. Asset Inventory and Policy Intent

- [ ] Cataloged workloads, owners, environments, data classifications, and business justifications per connection.
- [ ] Built dependency graphs covering sync APIs, DBs, queues/caches, DNS, IdP/KMS, monitoring, backups, and DR.
- [ ] Distinguished **north–south** and **east–west** paths instead of guarding public ingress alone.
- [ ] Documented ALLOW/DENY matrices listing source identity, target identity, protocol/port, and expected PEP.
- [ ] Reviewed observed flows with owners rather than blindly auto-allowing logged traffic.
- [ ] Tied workload identities, labels, and tags to real assets with lifecycle governance.
- [ ] Stopped relying on private IPs, VPN connections, or subnet membership as user/service authorization proof.

### 23.2. Segmentation and Enforcement

- [ ] Verified PEP coverage for every critical workload/data store via host, SDN, SG/NSG, CNI, or proxy controls.
- [ ] Narrowed workload-to-workload flows rather than granting whole CIDRs, tiers, or environments unnecessarily.
- [ ] Managed ingress and egress independently; enforced default deny cleanly with minimal scoped exceptions.
- [ ] Tested CNI NetworkPolicy enforcement with real traffic rather than trusting API resource creation.
- [ ] Audited additive NetworkPolicy ALLOW unions to ensure no broad rules undermine intended isolation.
- [ ] Verified AND/OR semantics on namespace/Pod selectors and restricted label edits via RBAC/admission.
- [ ] Evaluated same-Pod localhost, `hostNetwork`, `hostPort`, `NodePort`, `LoadBalancer`, and node-originated traffic against PEP scope.
- [ ] Covered agentless VMs/bare metal with network, SDN, or cloud controls.
- [ ] Configured alerts for agent/CNI/proxy health and policy sync drift; tested real fail-open/fail-closed behavior.
- [ ] Locked cloud IAM/RBAC/org guardrails around public IP creation, SG/NSG edits, peering/transit, NetworkPolicy, and log disabling.

### 23.3. Routing, DNS, and Multi-Environment

- [ ] Audited bidirectional effective routes for sources/destinations across peering, transit hubs, VPN/BGP, and NVAs.
- [ ] Eliminated or locked down Dev/Staging → Prod, partner → sensitive assets, and broad management reachability.
- [ ] Assessed private endpoints and public-access toggles independently without confusing private paths for IAM authZ.
- [ ] Inventoried all public origins, alternate DNS aliases, API Gateways, managed endpoints, and IPv4/IPv6 listeners.
- [ ] Permitted DNS egress strictly to approved resolvers while blocking unauthorized arbitrary DNS/DoH or Internet egress.
- [ ] Maintained timestamped NAT/egress correlation logs linking egress IPs back to source workloads.
- [ ] Tested IPv6 `::/0` routes, global IPv6 addresses, `AAAA` lookups, and IPv6 firewall/CNI parity.
- [ ] Enforced TLS/mTLS or approved encryption on confidential paths without mistaking overlay encapsulation for encryption.

### 23.4. Identity and Authorization

- [ ] Maintained distinct owners, scopes, and logs for user/device ZTNA and backend microsegmentation, aligned around identity.
- [ ] Verified workload identities via trusted mechanisms (mTLS/SPIFFE/managed IDs/enrolled agents) rather than bare Pod labels or shared IPs.
- [ ] Enforced TLS server validation, scoped credentials, and least-privilege IAM/DB roles inside allowed flows.
- [ ] Enforced user/tenant/object-level authorization inside apps—never equating valid mTLS/JWT sockets with blanket data access.
- [ ] Applied rotation and revocation lifecycles to secrets, tokens, CAs/private keys, and service accounts.
- [ ] Included SSRF/metadata services, privileged containers, and node/runtime compromise in threat models.
- [ ] Never trusted unauthenticated forwarded identity headers across untrusted segments.

### 23.5. Rollout and Verification

- [ ] Executed observe-only discovery and owner sign-off prior to enforcement.
- [ ] Kept dry-run/simulation scope distinct from live data-plane traffic verification.
- [ ] Enforced canary rollouts with SLO/latency monitoring, safe rollbacks, and out-of-band management paths.
- [ ] Executed **positive tests** on legitimate flows and **negative tests** on forbidden paths from authentic source workloads.
- [ ] Paired negative tests with positive controls against healthy targets and confirmed denials at intended PEPs.
- [ ] Tested alternate paths: direct IPs, Service VIPs, public endpoints, IPv6, egress bypasses, host paths, and private endpoints.
- [ ] Verified workload policies hold across autoscaling, Pod/VM IP churn, failovers, and rolling updates.
- [ ] Bound every exception to an owner, business reason, TTL, audit trail, and pre-expiry review.
- [ ] Used CI/CD policy-as-code checks to catch broad rules, label/identity drift, public openings, and coverage gaps.

### 23.6. Observability and Incident Response

- [ ] Correlated CNI/host/cloud flow logs with proxy, application, and DB audits by source identity and UTC timestamp.
- [ ] Retained Pod UID/IP leases, VM lifecycle, NAT mappings, and policy versions for forensic timelines.
- [ ] Alerted on unexpected east–west attempts, new public routes, unauthorized policy edits, sync failures, and telemetry gaps.
- [ ] Excluded bearer tokens, private keys, credentials, and excess PII from logs and packet captures.
- [ ] Prepared IR playbooks for lateral movement, PEP outages, control-plane privilege abuse, and exfiltration over allowed flows.
- [ ] Re-verified **both availability and negative security regressions** after every incident or policy edit.
- [ ] Periodically pruned unused allow rules, expired exceptions, and unmanaged resources.

### 23.7. Quick Reference Decision Table

| Objective | Primary Control | How to Verify |
|---|---|---|
| Frontend cannot hit DB directly | CNI/host/cloud firewall microsegmentation | `Frontend → DB DENY`, `Orders → DB ALLOW` |
| Dev cannot reach Prod | Routing domains + workload firewalls | `Dev → Prod DB DENY` despite any hub routes |
| Remote staff reach target app only | ZTNA/IAM/device/session policy | Unauthorized app probes denied |
| Only right workload A calls API B | mTLS + service authorization | Unlisted peers rejected; valid peers path-scoped |
| Apps cannot exfiltrate arbitrarily | Egress policies/proxies/firewalls | Approved APIs ALLOW; direct external IPs DENY |
| Policies survive Pod/VM scaling | Trusted identity/label bindings + controllers | Fresh IPs honor exact allow/deny matrix |
| Zero alternate origin bypasses | Origin locks, cloud firewalls, app authZ | Direct origin, IPv6, NodePort negatives pass |
| Lateral movement stays traceable | Correlated flow + identity + app audits | Accurate timeline of workload, timestamp, action |
| DNS and health probes stay up | Dependency inventory + scoped allows | Positive DNS, probe, and SLO checks pass |

**Remember:** **Microsegmentation enforces Zero Trust across workload-to-workload and service connections**, shrinking the paths available to a breached VM or Pod. It demands far more than writing a `deny` line: accurate inventories, trustworthy identities, clear policy intent, well-placed enforcement, minimal ALLOW paths, application-layer authorization, and live negative tests. A successful architecture constrains lateral reachability while keeping valid business traffic flowing, knowing exactly where policies enforce, and proving recovery when systems change.
