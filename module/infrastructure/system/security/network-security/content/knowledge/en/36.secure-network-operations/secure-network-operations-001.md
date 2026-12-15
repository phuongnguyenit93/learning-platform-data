# Ownership of Firewall, DNS, and Routing in Secure Network Operations

A network system can have tightly configured firewalls, redundant DNS, and fast-converging routing, yet still operate insecurely if it is unclear **who owns the policy**, **who has authority to make changes**, **who is accountable when an incident occurs**, and **who confirms that the service has been restored**. A common situation is when a firewall rule is created by one team, a DNS record is managed by another, and network paths are altered by a third team; when an application goes down, each team sees only part of the failure.

**Ownership** in network operations is the set of accountability, decision-making authority, administrative scope, and obligation to maintain an object or service throughout its entire lifecycle. This content belongs to the **Secure Network Operations Governance** chapter in the `SECURITY_NETWORK_SECURITY` module: linking network segmentation, firewalls, VPN, IDS/IPS, DNS, cloud infrastructure, and monitoring for consistent, controlled, and recoverable operations.

For example, the `payment-api` application migrates from an old address to a new address. The application owner requests a DNS update, the network team updates the route, and the security team reviews the firewall. If only the DNS record is changed while the route is not yet ready, users may receive the new IP but fail to connect. If the firewall is opened too broadly just to “make the deadline,” security risk increases. Ownership makes it possible to decide **which changes must be coordinated**, the prerequisites for execution, and who is accountable at each step.

After this lesson, learners can:

- Distinguish between `service owner`, `policy owner`, `technical owner`, `operator`, and on-call duty roles.
- Build a RACI matrix and decision-rights catalog for firewall rules, DNS zones/records, routing policies, peering, VRFs, and cloud networking.
- Design ownership records in a configuration management system / *source of truth*.
- Establish workflows for change management, rollback, monitoring, incident handling, and periodic privilege/exception reviews.
- Identify dependencies across DNS, routing, NAT, firewalls, VPN, and the zero trust model to prevent errors during cross-team handoffs.

## 1. Ownership Is Accountability for Decisions and Outcomes

**Business ownership**, **policy ownership**, **technical operations**, and **operational access** must be kept distinct. The fact that a team has SSH access to a firewall does not mean that team can unilaterally approve every security exception. Likewise, a team managing DNS records does not automatically own the applications to which those domain names point.

| Role | Question to Answer | Example Responsibilities |
| --- | --- | --- |
| **Service owner / business owner** | Who does this service serve, what is its purpose, and what level of risk and disruption is acceptable? | Confirming that a payment endpoint is required; approving the business change window. |
| **Policy owner** | Which rules are permitted, which principles must be complied with, and which exceptions can be accepted? | A security architect or network security owner approving segmentation and egress policies. |
| **Technical owner / platform owner** | Who maintains the platform, baseline configuration, and technology lifecycle? | The network team managing firewall/router appliances; the DNS team managing authoritative resolvers. |
| **Operator / implementer** | Who executes the specific action, performs verification, and records logs? | An on-call engineer updating a rule or DNS record under an approved change. |
| **Accountable owner** | Who bears final accountability for outcomes within a specific decision scope? | The firewall service owner is accountable for availability; the policy owner is accountable for allow criteria. |
| **Incident commander / duty lead** | When an incident spans multiple teams, who coordinates, prioritizes, and decides escalation? | The incident duty lead coordinating DNS, network, SOC, and application teams. |
| **Auditor / reviewer** | Who confirms that records, permissions, and evidence remain appropriate? | An independent reviewer checking expired rules, audit logs, and retest results. |

One person or one team may hold multiple roles in a small organization. However, **the authority to approve exceptions and the ability to self-execute** should be separated whenever possible; where separation is not feasible, compensating controls such as prior approval, immutable logs, and post-change review are required.

### 1.1. Three Layers of Ownership to Record Separately

1. **Service ownership:** accountability for availability, service objectives, and maintenance planning. For example, internal DNS needs a service owner accountable for resolver operation and redundancy planning.
2. **Configuration/policy ownership:** accountability for the substance of a policy. For example, firewall rule `FW-R-104` must state the source, destination, risk, requester, and approver.
3. **Operational ownership:** accountability for on-call schedules, detection, changes, recovery, maintenance, and alert handling during a given shift.

Missing any layer causes distinct failures: “orphaned” configurations with no one reviewing them, servers with an administrator but no policy decision-maker, or a service with a business owner but no on-call contact when an incident strikes.

### 1.2. Which Assets Need an Owner?

Not only hardware needs an owner. A single router may have a platform owner, while **route policies**, **BGP peers**, **VRFs**, **VPN tunnels**, **advertised prefixes**, or **cloud peering** have separate policy owners.

| Domain | Ownership Objects | Responsibilities to Assign |
| --- | --- | --- |
| Firewall | Device/cluster, zone, policy, NAT, object, certificate, rule exception | Maintaining configuration, flow approval, logging, rule expiration, and rollback. |
| DNS | Authoritative zone, record, resolver, forwarder, DNSSEC key/DS, delegation | Zone authority, record accuracy, resolution, and key lifecycle. |
| Routing | Router, VRF, route table, prefix, BGP peer/policy, IGP adjacency, static route, cloud route | Reachability, path correctness, route leak prevention, and convergence. |
| Multi-layer integration | VPN pool, load balancer, proxy, NAT gateway, cloud endpoint | Alignment across service identity, IP, route, firewall, and security enforcement. |

## 2. Responsibility Boundaries: Do Not Confuse Devices with Policies

Physical or virtual appliances may be managed by the network team, whereas policies tied to a service span multiple teams.

```mermaid
flowchart LR
    A["Application / Service owner"] -->|Flow requirements, hostname, SLA| C["Change / Service record"]
    B["Security policy owner"] -->|Allow conditions, control criteria| C
    C -->|Approved request| N["Network / DNS / Cloud operators"]
    N --> F["Firewall & NAT"]
    N --> D["DNS authoritative / resolver"]
    N --> R["Routing / VPN / VRF"]
    F --> V["Verification: flow + log + security"]
    D --> V
    R --> V
    V --> O["Monitoring / CMDB / runbook"]
    O -->|Incident / lifecycle feedback| A
```

This diagram is a logical responsibility model, not a representation of cross-team configuration permissions. Changes may be executed via Infrastructure as Code, APIs, or device interfaces; the workflow must still identify the owner and verify the outcome.

**Clarity check:** If firewall rule `R-104` is suspected of being overly broad, who has the authority to decide to narrow it? Who has permission to apply it? Who confirms that the application still works? Who handles an incident caused by the change? If any of these answers is missing, ownership is incomplete.

## 3. RACI Matrix and Decision Rights

RACI describes roles in an activity:

- **R — Responsible:** the person/team executing the work.
- **A — Accountable:** the single focal point ultimately accountable for completion and decision outcomes.
- **C — Consulted:** the person/team that must be consulted before a decision is made.
- **I — Informed:** the person/team that must be updated on the outcome.

For each row of the matrix, **one clear A** should be designated to avoid a situation where no one is ultimately accountable. The A role may delegate execution to R, but accountability does not disappear.

The matrix below is a **reference example** and must be adapted to the organization's structure and approval authorities.

| Activity | Service Owner (APP) | Security (SEC) | Network (NET) | DNS Team (DNS) | SOC/NOC |
| --- | --- | --- | --- | --- | --- |
| Define a new connectivity requirement | **A/R** | C | C | C (if a domain name is needed) | I |
| Approve segmentation/firewall exception | C | **A/R** | C | I | I |
| Apply an approved firewall rule | I | C | **A/R** | I | I |
| Approve application DNS record content | **A/R** | C if sensitive | C | C | I |
| Apply a DNS record change | C | I | C if route/NAT changes | **A/R** | I |
| Define routes/peering within network scope | C | C | **A/R** | C if DNS is impacted | I |
| General monitoring and anomaly detection | I | C | C | C | **A/R** |
| Coordinate a multi-system incident | C | C | C | C | **A/R** per incident procedure |
| Confirm application operation after change | **A/R** | I | C | C | I |

In practice, **A for route publication** may sit with network architecture, while **A for egress exposure risk** sits with security; therefore, activities should be broken down granularly enough to avoid merging distinct decisions into a single row.

RACI **does not replace** ACLs, RBAC, MFA, or execution approvals. An engineer with a `network-admin` role may be able to modify configurations technically, yet still requires a change record and approval for controlled changes.

### 3.1. Decision Rights and Escalation

In addition to RACI, each team should publish its decision rights:

| Decision | Authorized Party | When Disagreement Arises |
| --- | --- | --- |
| Open a flow from guest to management | Security policy owner within delegated authority; exceptions require separate approval | Escalate through the risk owner; never open first and seek approval afterward. |
| Point an application DNS record to a different endpoint | Application owner approves content; DNS operator checks technical prerequisites | Escalate via the change owner and business owner. |
| Advertise a BGP prefix outside the organization | Confirmed routing policy owner and prefix/interconnect owner | Escalate to network architecture and the upstream operations team. |
| Temporarily block a flow during an active incident | Authorized incident/security on-call role per runbook | Record the decision, expiration, and post-incident review. |
| Accept residual risk after testing | Authorized risk owner | Record risk acceptance and review date; do not treat it as a remediated configuration. |

## 4. Source of Truth and Ownership Catalog

A **Source of Truth (SoT)** is the authoritative store of network objects and their relationships. It may combine a CMDB/IPAM, a Git repository for declarative configurations, a change management system, and cloud inventory. What matters is **defining which fields are managed in which system** and how they synchronize; never maintain three conflicting owner lists with no precedence rule.

### 4.1. Minimum Data Fields

| Attribute | Meaning |
| --- | --- |
| `object_id`, `object_type` | Stable ID for the rule/zone/record/route/peer, not just a display name. |
| `service_id`, `environment` | Affected service, team, and environment; for example, production or staging. |
| `technical_owner`, `policy_owner`, `accountable_owner` | Distinguishes the operator, the rule setter, and the finally accountable party. |
| `on_call_group`, `escalation_contact` | 24/7 on-call contact point if the service requires it; never use the email of an individual who has left. |
| `asset_scope` | Device, zone, VRF, VPC/VNet, subnet, hostname, or interface bound to the object. |
| `business_justification` | Business rationale, criticality level, and approval source. |
| `change_id`, `policy_version`, `last_verified_at` | Traceability for who approved, which configuration, and the last verification timestamp. |
| `expiry_at`, `review_due_at` | Expiration for temporary exceptions/rules and review milestone; distinguish a genuine `null` from a forgotten field. |
| `dependencies`, `rollback_ref` | Related components and how to return to a safe state. |
| `audit_evidence_refs` | Logs or documents reconciled against the SoT record. |

### 4.2. Vendor-Neutral Ownership Record Template

The YAML example below is a **data model**, not a configuration to apply directly to a firewall, DNS server, or router.

```yaml
object_id: "FW-R-104"
object_type: "firewall-policy-rule"
service_id: "payment-api"
environment: "production"
scope:
  device_group: "fw-dmz-cluster"
  source_zone: "APP"
  destination_zone: "PARTNER"
  protocol: "tcp"
  destination_port: 443
  destination_reference: "payment-partner-approved-endpoint"
ownership:
  accountable_owner: "network-security-policy-lead"
  policy_owner: "security-architecture"
  technical_owner: "network-platform-team"
  service_owner: "payments-team"
  on_call_group: "network-oncall"
change:
  change_id: "CHG-EXAMPLE-104"
  policy_version: "2026-11-example"
  last_verified_at_utc: "2026-11-20T03:00:00Z"
  expiry_at_utc: null
  review_due_at_utc: "2027-02-20T00:00:00Z"
dependencies:
  - "DNS-REC-PAYMENT-01"
  - "ROUTE-PARTNER-01"
verification:
  positive_test_id: "NET-ALLOW-01"
  negative_test_id: "NET-DENY-01"
  evidence_refs: ["EV-ALLOW-01", "EV-DENY-01"]
rollback_ref: "RUNBOOK-FW-ROLLBACK-104"
```

The IDs, teams, and timestamps are illustrative examples. A real record must be confirmed with the official owner; `payments-team` in this sample must not be treated as the owner of any real infrastructure.

### 4.3. SoT Quality Controls

- Prohibit creating “permanent” rules or routes without an owner and justification; emergency cases must have metadata backfilled post-event per procedure.
- Detect **orphan objects**: owners that no longer exist, disbanded teams, or decommissioned services whose rules/records/routes remain active.
- Compare **desired** state (Git/CMDB/change) against **observed** state (running config/API/actual export) to detect drift.
- Maintain links across change tickets, rule IDs, DNS records, routes, and acceptance evidence.
- Assign ownership to groups/roles so accountability survives staff turnover; still record individual actor identities in audit logs.
- Enforce read/write access controls on the SoT; mask secrets and never store credentials inside metadata fields.

## 5. Firewall Ownership: From Rules to Exception Lifecycles

Firewalls govern both **permitted flows** and **trust boundaries**. Ownership must exist at the **policy** level and at the **critical individual rule** level, not solely at the appliance level.

### 5.1. Typical Responsibilities

| Object | Decision Owner | Implementation / Monitoring Owner |
| --- | --- | --- |
| Baseline segmentation, default deny | Security policy owner; risk owner for exceptions | Firewall platform team applies; SOC/NOC monitors. |
| Application-specific rules | Service owner confirms need; security approves policy | Network operator implements; application team verifies connectivity. |
| Egress allowlist | Application owner requests destinations; security evaluates destination list | Firewall/proxy owner enforces; SOC monitors unexpected traffic. |
| NAT/VIP/load balancer relations | Service owner and network architecture confirm model | Network/load balancer operator verifies mapping and routing. |
| Temporary rules, emergency overrides | Authorized incident lead and policy owner per RoE | On-call implements, sets expiration, and reviews automatically/periodically. |
| Firmware, HA, firewall backups | Platform technical owner | Network platform, SOC, and change manager coordinate. |

**Example:** A rule `APP → DB:5432` may be approved by security, yet the DB owner must confirm that the service genuinely requires that connection. The firewall operator must verify the exact subnet, port, direction, and rule order; an approval does not substitute for technical verification.

### 5.2. Fields to Inspect When Reviewing a Rule

A rule should carry: `rule_id`, `source`, `destination`, `zone`, `service/protocol/port`, `action`, `logging`, `owner`, `justification`, `ticket`, `created_at`, `last_hit` when available, `review_due`, and `expiry_at` for temporary rules.

Do not automatically delete a rule solely because `last_hit=0`. A DR rule may only be used during failover; hit counters may reset after a reboot/upgrade or may not be logged completely. Combine dependency mapping, owner confirmation, monitoring, and change control with rollback.

### 5.3. Firewall Change Workflow

1. The application team describes the connection: actual source and destination, protocol, port, environment, required duration, and owner.
2. Network security determines trust zones, least-privilege scope, whether a proxy/identity control can be used, related rules, and risk.
3. The authorized owner approves the change and test plan; temporary exceptions must carry an expiration date.
4. The operator verifies the path through firewalls, NAT, routing, IPv4/IPv6, rule ordering, and HA behavior.
5. Apply through a controlled change; capture pre/post diffs/configurations, implementer ID, and UTC timestamp.
6. Run **positive controls** for permitted flows and **negative controls** for unauthorized flows; reconcile logs.
7. The service owner confirms availability; the policy owner confirms security outcomes; update the SoT, ticket, and review schedule.

## 6. DNS Ownership: Zones, Records, and Resolvers

DNS has at least two distinct groups of responsibilities:

- **Authoritative DNS:** serves records for zones under organizational control; requires managing record contents, delegations, hostname changes, DNSSEC, and domain lifecycles.
- **Recursive resolver / DNS forwarding:** answers client queries via resolution/caching; requires managing resolver access, DNS filtering policies, availability, logging, DNSSEC validation where deployed, and upstream channels.

Both may be operated by one team, yet authority to decide **“should this record point to endpoint X?”** differs from accountability for **“is the resolver operating accurately and securely?”**

### 6.1. Separation of DNS Ownership

| Object | Content Decision Authority | Technical / Operational Authority |
| --- | --- | --- |
| Internal zone `corp.example` | Namespace owner or DNS governance owner | DNS platform team controls zone, replication, and access. |
| `A/AAAA` for `api.corp.example` | Application owner confirms endpoint and cutover window | DNS operator verifies record, TTL, and resolution across views. |
| `CNAME`, `TXT` for service verification | Service/identity owner confirms purpose and duration | DNS team implements, checks limits, and cleans up expired records. |
| `MX` and email-related records | Email service owner approves | DNS team checks related records and side effects. |
| Delegation, `NS`, `DS`, DNSSEC keys | Zone/domain owner and security governance | DNS platform operates per key-rollover and verification runbook. |
| Resolver, forwarder, RPZ/DNS filtering | DNS service owner and DNS security policy owner | DNS/network operator implements; SOC monitors anomalous behavior. |
| Split-horizon DNS | Application owner and network architecture owner confirm views | DNS team verifies from each network location, VPN, and cloud. |

Domain names `*.example` are illustrative and do not represent real domains.

### 6.2. DNS Changes Require Pre- and Post-Conditions

When changing `api.corp.example` from `10.20.30.10` to `10.20.40.10`:

1. The application owner confirms the new endpoint is healthy, TLS certificates are valid, and the backend is ready.
2. The network team verifies routes, NAT, firewall/ACLs, VPN, or cloud connectivity to the new IP.
3. The DNS team verifies the zone/view, TTL, and change method; if lowering TTL for faster cutover, this must be done **far enough in advance for old caches to expire**.
4. The operator updates the approved record, recording the version, UTC timestamp, and logs.
5. Verify from **actual resolvers/locations** (LAN, VPN, cloud, branch), covering both IPv4 and IPv6 where present.
6. The application owner checks new request success, errors, and latency; network/SOC monitor flows and alerts.
7. Only decommission the old endpoint once dependencies are gone and rollback criteria have been evaluated.

**TTL does not guarantee every cache updates at the exact second TTL expires:** applications may maintain internal caches, negative caching may apply, non-compliant DNS implementations may exist, or proxies may intervene. Therefore, design a realistic observation window and fallback plan.

### 6.3. DNS Operational Risks That Ownership Must Manage

- **Orphaned records:** DNS names still pointing to decommissioned resources, creating access failures or takeover risks where a service could be re-registered by another party.
- **Overbroad update permissions:** too many teams holding write access to an entire zone, allowing a single mistake to affect multiple applications; enforce granular RBAC, review workflows, and audit logs.
- **Split-horizon/views:** a hostname returning different results across LAN/VPN/Internet; testing from a single resolver does not represent all clients.
- **DNSSEC:** modifying keys, DS records, delegations, or algorithms out of order can cause validating resolvers to reject legitimate data; maintain rollover runbooks, testing, and recovery procedures.
- **Upstream and filtering:** successful DNS resolution does not prove application connectivity succeeds; firewalls, proxies, or routing may block the resolved endpoint.
- **Domain registration:** renewals, registrar locks, MFA, registrar admin permissions, and recovery contacts need explicit owners; an expired domain can cause an outage even when authoritative servers remain healthy.

## 7. Routing Ownership: Reachability and Safe Paths

Routing is the **control plane** determining forwarding paths; routing policies together with the actual FIB directly influence where traffic flows, which firewalls can inspect it, and application responsiveness.

A route change can inadvertently send traffic along a path lacking intended controls, creating **asymmetric routing**, blackholes, route leaks, or loops. Router operational privileges must be tied to ownership of prefixes, VRFs, peering, and route import/export policies.

### 7.1. Objects Requiring an Owner

| Object | Who Must Be Accountable | What Must Be Confirmed |
| --- | --- | --- |
| Static route / default route | Network/site owner or cloud network owner | Target, next-hop, reachability, HA, and rollback. |
| IGP (OSPF/IS-IS) policy/adjacency | Routing domain owner | Authentication where supported, neighbors, route summarization, convergence, and propagation scope. |
| BGP peering | Edge/upstream or cloud connectivity owner | Neighbor, ASN, import/export policy, prefix filters, max-prefix, and incident handling. |
| Public / BGP-advertised prefix | Address resource owner and routing policy owner | Advertisement authority, IRR/RPKI/ROA where applicable, prefix filtering, and route leak controls. |
| VRF / route leaking | Network architecture and security policy owner | Trust boundaries; flows permitted across VRFs and corresponding firewalls. |
| VPN / SD-WAN routes | VPN/SD-WAN connectivity owner and service owner | Split/full tunnel, backup paths, route propagation, and consistency with ACLs. |
| Cloud route table / peering / transit gateway | Cloud network owner and subnet-using app/team | Region/account, security groups/firewalls, route propagation, and egress paths. |

**BGP does not inherently guarantee path security.** Controls such as prefix filters, RPKI origin validation (where appropriate), prefix limits, anomaly detection, controlled changes, and route monitoring must have owners and runbooks. An incorrect ROA can cause valid routes to be evaluated as invalid by networks enforcing validation; changes require coordination between the prefix owner and the BGP owner.

### 7.2. Pre- and Post-Route-Change Checklist

Before the change:

- Confirm the prefix/VRF, target, current path, and which firewall/ACL policies depend on the route.
- Analyze impacts on DNS resolvers, NAT gateways, IDS/IPS sensors, VPNs, and connected branches/clouds.
- Verify BGP/IGP adjacency prerequisites, import/export rules, prefix summarization, preferences, and backup paths.
- Capture a baseline of connectivity, latency, packet loss, route tables, and forwarding paths; do not rely solely on “neighbor up.”
- Prepare rollback, site/ISP/cloud on-call contacts, and the observation window.

After the change:

- Reconcile the control plane against the **actual forwarding path**; a route appearing in the routing table does not by itself prove the data plane is forwarding properly.
- Test from multiple appropriate sources/destinations, including the return path to detect asymmetric routing.
- Confirm traffic still traverses firewall/IDS/egress control points as designed.
- Monitor route churn, flaps, BGP session resets, latency, retransmissions, error rates, and business transactions.
- Update the SoT, network diagrams, and evidence; close the change only after the service owner confirms.

## 8. Cross-Dependencies: Why Handoffs Cannot Be Isolated

A single application flow depends on **DNS resolution, routing, NAT, firewall policy, and service health**. Different owners must share a common flow model to avoid “every layer looks right, yet the service is still broken.”

```mermaid
flowchart LR
    A["Client / Workload"] -->|DNS query| D["Resolver / DNS policy"]
    D -->|IP destination| A
    A -->|Route lookup| R["VRF / route / VPN"]
    R -->|Egress path| F["Firewall / NAT / proxy"]
    F -->|Allowed flow| T["Target application"]
    R -. "Telemetry" .-> L["NOC / SOC / SIEM"]
    F -. "Allow, deny, NAT log" .-> L
    D -. "DNS log" .-> L
    T -. "App logs" .-> L
```

### 8.1. Cross-Layer Change Dependency Matrix

| Primary Change | Potential Impact on Other Layers | Who Must Participate |
| --- | --- | --- |
| DNS record changes IP | Routing, NAT, IP-based firewall allowlists, TLS/certificates, health checks | App, DNS, Network, Security, Load Balancer if present. |
| Firewall rule changes source/destination | VPN pools, NAT mappings, VRFs, workload routes, DNS resolver egress | Security, Network, App/VPN owner. |
| BGP export or default route change | Path shifts away from firewall/IDS, NAT source IP changes, partner/ISP source filtering | Routing owner, Security, ISP/Partner, SOC. |
| VPN split-tunnel change | Internal DNS, segmentation, post-NAT source IP, egress security | VPN, DNS, Firewall, End-user/Endpoint security. |
| Application migration to cloud | Private DNS, SG/NACL, cloud routes/peering, firewalls, IAM | App, Cloud, DNS, Security, Network. |
| DNS resolver/forwarder migration | Firewall UDP/TCP 53, DoT/DoH, DHCP options, VPN policy, conditional forwarding | DNS, Network, Security, Client/Device team. |
| Network appliance HA failover | Route reconvergence, session/NAT state, logging, split brain | Network platform, Security, SOC, App owner. |

**Rule:** Every change request should declare **dependent objects** and cross-layer verification steps. An approval for a DNS change must never be treated as implicit authorization to open arbitrary new firewall ports.

## 9. Change Governance Workflow Across Firewall, DNS, and Routing

A secure operational workflow can use these states:

```mermaid
flowchart TD
    A["Requirement / Incident / Audit finding"] --> B["Verify owner and request authority"]
    B --> C["Analyze flow, dependencies, risk level"]
    C --> D["Design configuration + rollback plan + tests"]
    D --> E{"Approved by appropriate authority?"}
    E -- "No" --> B
    E -- "Yes" --> F["Pre-change baseline + notify on-call"]
    F --> G["Controlled implementation"]
    G --> H["Verify connectivity, security, logs"]
    H --> I{"Criteria met?"}
    I -- "No" --> J["Halt / rollback / incident per runbook"]
    J --> K["Record outcome and root cause"]
    I -- "Yes" --> L["Owners confirm service and policy"]
    L --> M["Update SoT, documentation, review due"]
    K --> M
```

### 9.1. Minimum Change Contract

| Field | Must Answer |
| --- | --- |
| Requester and service owner | Who needs the change, why, and who confirms the outcome? |
| Object ID and current state | Which rule/record/route, which environment, and what is its current state? |
| Proposed state | Exact target state; a diff or description detailed enough to review. |
| Policy/security approval | Who approved the risk and exceptions? Under what conditions and until when? |
| Blast radius | Affected zones, sites, tenants, VPN users, applications, IPs, and dependencies. |
| Change window & on-call | UTC window, contacts, stop conditions, and notification channels. |
| Preflight | Backups/snapshots, HA status, logs, system health, and OOB paths. |
| Rollback | Trigger conditions, authorized decision-maker, safe steps, and reverse impact. |
| Validation | Positive/negative flow test cases, DNS from the right views, actual routing, and logs. |
| Evidence/closure | Ticket ID, timestamps, implementer, results, owner sign-off, and final status. |

**Emergency changes** follow the organization's emergency change policy; they must record the cause, authorizing party, impact, expiration, and post-implementation review. An emergency does not exempt any change from accountability or logging.

### 9.2. Distinguishing Technical Acceptance from Business Acceptance

- **NET/DNS platform:** configuration applied cleanly, routes/records/policies match the SoT, HA is healthy, and telemetry works.
- **Security policy owner:** no unrequested paths opened, enforcement point is correct, and negative controls and log checks pass.
- **Service owner:** users/applications function, valid transactions succeed, and SLA/SLOs show no abnormal degradation.
- **Incident/change owner:** final decision, evidence, rollback if failed, and follow-up review date are recorded.

A configuration command returning success **does not prove** the change succeeded across all four perspectives.

## 10. A Realistic Coordination Scenario (Simulated)

The `orders-api.corp.example` service runs in `APP-VRF` and initially points to `10.20.30.10`. Due to a platform upgrade, the application team moves the endpoint to `10.20.40.10` in a different subnet. The example IPv4 addresses come from RFC1918 private space, and `.example` hostnames are illustrative only.

### 10.1. Who Does What?

| Item | Accountable / Responsible Owner | Prerequisites | Acceptance Evidence |
| --- | --- | --- | --- |
| Approve new endpoint | App/service owner | New backend healthy, TLS and health checks valid | App test/canary passes. |
| Route from `APP-VRF` to new subnet | Network routing owner | Next-hop, VRF leaking, path through firewall matches design | Route/forwarding table, path test results. |
| Firewall rule `APP → API:443` | Security policy owner + firewall operator | Only required sources/destinations; no `any-any` | Policy ID, allow/deny logs, negative/positive tests. |
| DNS record `orders-api.corp.example` | DNS team, content approved by app owner | Routes/firewall/endpoint ready, TTL/caching plan | Resolution from all DNS views; change logs. |
| Monitoring during window | NOC/SOC and App on-call | Correlation ID, dashboard, alerts, and rollback plan | Request success metrics, firewall denies, DNS errors, route health. |
| Completion decision | Change owner + app/service owner | Technical, security, and business checks all pass | Change closure and reconciled evidence. |

### 10.2. Cutover Sequence to Prevent Disruption

1. **Preparation:** App owner tests the new backend via an authorized path; network team configures and verifies constrained routes; firewall operator applies the approved rule; SOC readies monitoring.
2. **Pre-DNS-cutover verification:** from an authorized canary client, confirm the new endpoint is reachable through the intended firewall/route path; verify TLS against the hostname, logs, audit, and deny controls. Do not edit DNS early or bypass certificates for a “quick test.”
3. **Controlled DNS cutover:** DNS operator updates the record via the change; keep the old endpoint available during the transition window if the architecture permits.
4. **Observation:** test from relevant LAN/VPN/cloud views; reconcile DNS resolution, routing/NAT, firewall sessions, and application metrics.
5. **Decision:** if errors exceed approved thresholds, the change/incident lead triggers rollback per runbook; evaluate DNS caching as well as routing/firewall issues before reverting records.
6. **Closure:** update ownership records, dependency maps, on-call guides, old-rule review items, and schedule decommission of obsolete resources.

### 10.3. Three Hasty Misdiagnoses to Avoid

| Symptom | Hasty Conclusion | Evidence Required |
| --- | --- | --- |
| `nslookup` returns the new IP, but the client times out | “DNS is broken.” | Check routing, firewall denies, TLS, application health, and actual source IP. |
| Router has a route to the new subnet | “The network definitely works.” | Check FIB/forwarding, return path, NAT, ACLs, and destination health. |
| Firewall logs `ALLOW` | “The application succeeded.” | Check handshake, request/response, TLS cert, application logs, and user experience. |

## 11. Incident Ownership: Who Takes Action When the Network Breaks?

When an issue spans multiple layers, tickets must not bounce endlessly among DNS, network, and security teams. An **incident commander / duty lead** owns coordination until a resolution and clear action owners are established.

### 11.1. Triage Workflow Pattern

1. **Classify impact:** number of affected services/sites/users, start time, signs of attack versus operational misconfiguration; set priority per policy.
2. **Scope timeline and changes:** inspect recent DNS, firewall, routing, and VPN/cloud changes near the event; do not assume the most recent change is the root cause.
3. **Prove the bottleneck per layer:** name resolution, route table/data plane, firewall rules/NAT, target application, IDS/IPS logs, and telemetry.
4. **Assign action owners:** each hypothesis gets an investigator and a check-in deadline; the incident lead tracks findings and next steps.
5. **Controlled recovery:** roll back or fail over to redundant paths/endpoints if criteria are met; avoid granting open-ended broad network access.
6. **Reconcile and close:** service owner confirms recovery; policy owner confirms no dangerous exceptions remain; complete the incident timeline and postmortem.

### 11.2. Scenarios and Primary Points of Contact

| Symptom | First-Response Owner | Coordinating Teams | What to Confirm |
| --- | --- | --- | --- |
| Domain fails only for VPN users | DNS resolver/view owner | VPN/Network, App | Conditional forwarders, DNS suffixes, split DNS, DNS routing over the tunnel. |
| Only one subnet is blocked from an app | Network/firewall on-call at suspected hop | App, Security, Routing | Policy match, zone, NAT, route/return path, and live sessions. |
| BGP peer flap or prefix advertisement lost | Routing/BGP owner | ISP, Security, NOC | Neighbor state, filters/policies, prefixes, route propagation, and failover. |
| SERVFAIL after a DNSSEC update | DNS authoritative/resolver owner | Domain registrar, DNS security | Key/DS chain, validation, timing, and zone signing. |
| Firewall HA node failover breaks sessions | Firewall platform owner | Routing/NOC/App/SOC | HA health, state sync, route convergence, NAT, and application behavior. |
| Suspected anomalous outbound traffic | SOC/incident owner | Firewall, DNS, Proxy, App | Egress logs, resolver logs, process/workload identity, and emergency change authority. |
| Route shifts across another zone bypassing sensors | Routing architecture + Security policy | SOC, Firewall operator | Actual path, enforcement points, route propagation, VRF, and audit logs. |

**Ownership must not pause for business hours.** Critical services require on-call rotations, backup contacts, escalation paths, and shift handoff procedures. Where direct control over a provider's devices does not exist, maintain a contract/escalation path to report incidents and obtain vendor ETAs.

## 12. Runbooks and On-Call Handoffs

A runbook must give the on-call engineer **enough information to diagnose and recover** without relying on one individual's memory. A solid runbook typically includes:

- Target object, owner, priority tier, functional description, dependencies, and backup contacts.
- Boundary diagram: zones, VRFs/VLANs, IPs/prefixes, resolvers, VPNs, peering, and redundant paths.
- Health signals: metrics/alerts, dashboards, log locations, and action thresholds.
- Read-only diagnostics: checking DNS per view, routes, policies, NAT, HA state, and correlated logs.
- Execution/rollback procedures: stop conditions, authority, recovery order, and how to confirm security is preserved.
- Active changes, temporary exceptions, and residual risks.
- Post-recovery verification checklist, tickets, and postmortem links.

### 12.1. Shift Handoff Template

```text
Shift handover: Network Security Operations
Time (UTC): 2026-11-28T08:00:00Z
Current incident: INC-EXAMPLE-42 (DNS resolution intermittent via VPN)
Service owner: remote-access-service
Duty lead: network-incident-oncall
DNS owner: dns-platform-oncall
VPN owner: vpn-network-oncall

Current observations:
- LAN resolver responses are healthy.
- Selected VPN clients see intermittent SERVFAIL.
- Firewall deny count for resolver path not yet correlated.

Changes/risks:
- CHG-EXAMPLE-77: conditional forwarder updated.
- Rollback has been prepared but not authorized.
- No broad firewall bypass is approved.

Next actions:
- DNS owner: compare resolver views and timestamps.
- VPN owner: verify assigned DNS and route over tunnel.
- Incident lead: decide mitigation after new evidence.

Evidence refs: EV-DNS-01, EV-VPN-02, EV-FW-03
Next update: per incident communications plan
```

Avoid placing passwords, tokens, private keys, or sensitive data in handoff notes. When the incoming on-call engineer assumes duty, they should acknowledge ownership and confirm familiarity with escalation channels.

## 13. Change Privileges, Administrative Protection, and Auditing

Ownership on paper does not prevent unauthorized actions. Firewall, DNS, and router platforms must enforce **AAA/RBAC**, individual accounts or workload identities, MFA where supported, logging, and restricted administrative access paths.

| Layer | Recommended Controls |
| --- | --- |
| Management access | Administer only via approved VRFs/VLANs/OOB or bastions; secure SSH/HTTPS, never Telnet. |
| Identity / permission | Separate read/write/approve roles where feasible; least-privilege automation accounts with managed secrets. |
| Change traceability | Link every change to a ticket/PR, approver, implementer, version/diff, and UTC timestamp. |
| High-impact actions | DNSSEC/delegation admin, BGP exports, and global firewall policies require review and controls commensurate with blast radius. |
| Logging | Forward logs to a centralized store with integrity monitoring, retention, and restricted access. |
| Emergency access | Break-glass accounts must have secure storage, explicit usage conditions, and mandatory post-event review; revoke temporary access afterward. |
| Configuration drift | Compare actual configuration with the SoT; alert on out-of-band changes and avoid blind automated overwrites in production. |

Do not equate `write` access in Git with `deploy` access on devices. CI/CD pipelines applying configurations must verify approvals, run validations, isolate environments, and retain audit trails; locking or conflict detection is needed when concurrent changes target the same rule/zone/route.

## 14. Measuring Ownership Effectiveness with Operational Data

Ownership quality should not be judged solely by the count of “closed” tickets. Useful metrics reflect **completeness of accountability**, **change discipline**, **detection capability**, and **recovery outcomes**.

| Metric | How to Measure | Interpretation and Limits |
| --- | --- | --- |
| **Owner coverage** | In-scope objects with a valid owner / total managed objects | Break down by firewall rule, DNS record/zone, and route/peer; do not count only devices. |
| **Orphan object count** | Rules/records/routes lacking an owner or valid contact | Investigate before deleting; some backup objects rarely record hits. |
| **Policy review compliance** | Due objects reviewed / total objects due | Reviews must carry decisions/evidence, not merely updated timestamps. |
| **Unapproved change rate** | Detected unauthorized changes / total observed changes | Depends on drift detection and reliable logging. |
| **Change failure rate** | Changes causing incidents or rollbacks / eligible changes | Requires consistent definitions and slicing by complexity/time. |
| **Restore/ack latency** | Elapsed time from detection to acknowledgment/restoration per defined milestones | Do not average a single event; distinguish acknowledgment, mitigation, and full recovery. |
| **Exception age/expiry** | Overdue exceptions and median exception age | Unbounded exceptions linger silently. |
| **Validation coverage** | Changes with positive/negative tests and reconciled logs / total testable changes | Distinguish `PASS`, `FAIL`, `INCONCLUSIVE`, and `NOT RUN`. |
| **Cross-team escalation delay** | Time from detection until the right owner picks up the issue | Reveals gaps in responsibility maps and runbooks. |

Example: if 980 out of 1,000 in-scope objects have valid owners, `owner_coverage = 98%`. This figure measures metadata completeness only; it **does not prove** that 98% of policies are correct or that the network is secure. Pair it with drift checks, audits, and live verification results.

## 15. Auditing and Periodic Reviews

Ownership shifts when systems move to the cloud, organizations reorganize, staff change roles, or services retire. Therefore, ownership must have a **lifecycle**, never set once and forgotten.

### 15.1. Periodic Review Workflow

1. **Pull current inventory:** export rules, zones, records, resolvers, routes, neighbors, VRFs, and cloud policies within scope.
2. **Reconcile against the SoT:** identify objects missing owners, business purposes, expirations/reviews, or exhibiting drift.
3. **Consult the right owners:** owners confirm the object is still needed, scope remains minimal, and dependencies are active.
4. **Assess risks:** overly broad rules, route leaks, stale DNS records, TTL/caching risks, VPN bypasses, disabled logging, and lingering credentials.
5. **Create actions:** fix/narrow/remove via approved changes with testing and rollback.
6. **Record decisions:** ID, UTC date, approver, evidence, next review date, and accepted risks if any.

### 15.2. Priority Signals for Review

- `any-any allow` firewall rules or broad network objects lacking a clear service owner.
- DNS `CNAME` or `A/AAAA` records pointing to decommissioned services/addresses; delegations and registrars lacking owners.
- Static routes pointing to changed next-hops; BGP peers/prefixes with outdated filters or upstream contacts.
- VPN routes/ACLs permitting access to management subnets beyond requirements; routes suddenly bypassing inspection points.
- “Temporary” exceptions extended indefinitely without formal sign-off.
- Shared admin accounts or automation using credentials with no tracked lifecycle.
- Logs missing rule IDs, zone contexts, NAT mappings, or synchronized clocks, making attribution difficult.

**Do not delete objects immediately upon finding an issue:** determine operational intent, migration plans, and potential impact on DR/failover first.

## 16. Case Study: Determining Ownership When Three Systems Report Issues Simultaneously

**Simulated scenario:** After migrating `api.corp.example` to a new endpoint, VPN users cannot reach the application, while LAN users work normally. Three teams report:

- DNS team: “The domain already returns the new IP in our authoritative system.”
- Routing team: “There is a route to the new subnet in the core router.”
- Firewall team: “The `ALLOW APP-to-API 443` rule still exists.”

### 16.1. What to Ask First?

| Question | Who Must Answer | Why It Matters |
| --- | --- | --- |
| Which IP do VPN clients receive, and from which resolver? | DNS + VPN owner | Split DNS, forwarding, or caching may differ from LAN. |
| Which route and VRF are assigned to the VPN pool? | VPN + Routing owner | Core routes may not apply to the VPN context. |
| Which zone/firewall does traffic from the VPN pool to the new IP cross? | Network + Firewall owner | It may hit a different rule or lack policy/NAT. |
| Does the firewall log traffic from the VPN source IP, port, and timestamp? | Firewall operator + SOC | Confirms whether traffic actually reaches the enforcement point. |
| Does the new endpoint respond properly over TLS/HTTP and the return path? | App owner + Network | One-way reachability does not confirm a working transaction. |
| Which DNS/route/firewall changes were recently applied? | Change owner + operators | Establishes timeline, rollback basis, and risk. |

### 16.2. A Verifiable Conclusion

Suppose logs show that VPN clients resolve the new IP and the VPN pool route leads to the right gateway, yet the firewall logs `DENY` because the `VPN-REMOTE` source zone is not included in the new rule. Then:

- **Observation:** deny events with matching 5-tuple and timestamp for the test session.
- **Gap:** the firewall rule's source condition omits the approved VPN pool.
- **Ownership:** the service owner confirms VPN access is a legitimate flow; the security policy owner approves the expanded scope; the firewall operator implements it; the VPN/route owner verifies the path.
- **Verification:** VPN clients reach HTTPS properly while LAN continues working; flows from unapproved sources remain blocked; logs and tickets are archived.
- **Limitation:** do not generalize that all VPN failures are firewall issues; the evidence applies to the tested session and conditions.

### 16.3. Key Takeaway

Proper ownership enables teams to manage an **end-to-end flow** rather than closing tickets device by device. An owner need not execute the fix personally, but must ensure changes, tests, and evidence reach the right hands.

## 17. Practical Operations Checklist

- [ ] Every firewall rule/exception, critical DNS zone/record, and route/VRF/BGP peer has a defined owner and business purpose.
- [ ] Service owner, policy owner, technical owner, and on-call group are distinguished in the SoT.
- [ ] RACI specifies one accountable focal point, clear decision rights, and an escalation path.
- [ ] Administrative access enforces RBAC/AAA and MFA/identity per device capability and policy.
- [ ] Every change links to a ticket, approval, version, diff, implementer, UTC timestamp, and evidence.
- [ ] DNS changes are reviewed alongside routing, NAT, firewalls, VPN, TLS/application readiness, and relevant DNS views.
- [ ] Route/peering changes verify forward/return paths, security enforcement points, and backup links.
- [ ] Firewall rules enforce minimal source/destination/port scope, an owner, a review date, and exception expiration.
- [ ] Both positive and negative controls are tested; never equate “route exists,” “DNS answers,” or “ALLOW log” with application success.
- [ ] NOC/SOC receives logs from firewalls, DNS, routers, and VPN/cloud, and monitors drift/anomalies within platform capabilities.
- [ ] Critical services have on-call rotations and backup contacts; runbooks equip incoming shifts to act.
- [ ] Incident/change owners hold authority to halt or roll back under approved criteria; outcomes are recorded.
- [ ] Orphan objects, stale DNS, overdue exceptions, and routing policies are reviewed periodically.
- [ ] Dependency maps and the SoT are updated after every significant change or incident.
- [ ] Audit/review reports clearly capture findings, actions, owners, due dates, and retest results.

**Core principle:** Firewalls decide which flows are permitted, DNS maps names to addresses, and routing determines paths. These three layers must be governed through **clear ownership, authorized decisions, verified changes, and coordinated recovery**. A platform is truly operated securely only when it is clear who is accountable for both configuration and end-to-end outcomes.

## References

- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall architecture, policy governance, and operations.
- [NIST SP 800-81-2 — Secure Domain Name System (DNS) Deployment Guide](https://csrc.nist.gov/pubs/sp/800/81/2/final): DNS deployment and protection.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): CM, AC, AU, SC, IR, and CP control families relating to operations, privileges, and evidence.
- [RFC 1912 — Common DNS Operational and Configuration Errors](https://datatracker.ietf.org/doc/html/rfc1912): common DNS configuration and operational pitfalls.
- [RFC 4035 — Protocol Modifications for the DNS Security Extensions](https://datatracker.ietf.org/doc/html/rfc4035): DNSSEC mechanisms and data validation.
- [RFC 7454 — BGP Operations and Security](https://datatracker.ietf.org/doc/html/rfc7454): BGP operations and security hardening.
- [RFC 6811 — BGP Prefix Origin Validation](https://datatracker.ietf.org/doc/html/rfc6811): prefix origin validation when deploying RPKI.
- [RFC 1918 — Address Allocation for Private Internets](https://datatracker.ietf.org/doc/html/rfc1918): private address ranges used in illustrative examples.
