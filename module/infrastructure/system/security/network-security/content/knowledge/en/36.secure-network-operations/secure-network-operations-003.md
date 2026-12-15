# Network Policy Change Approval

## 1. Why Must Network Policy Changes Be Approved?

In an operational environment, a new firewall rule, router ACL, VPN access grant, cloud security group, DNS policy, or Kubernetes NetworkPolicy can alter **who is permitted to communicate with which asset, over which protocol, and under what conditions**. A seemingly minor change, such as opening TCP/5432 to troubleshoot a database connection, can accidentally expose sensitive data systems to a user VLAN. Conversely, an unverified deny rule can take down production services or lock out device management access.

**Network policy change approval** is the process of evaluating business need, access scope, security risk, operational impact, verification methods, and recovery plans before a change becomes active configuration. Approval also establishes **who is accountable for the decision**, the basis for that decision, and when it must be revisited.

This lesson belongs to the **Secure Network Operations Governance** chapter of the **SECURITY_NETWORK_SECURITY** module. Its concepts apply across network defense layers including segmentation, firewalls, VPN, IDS/IPS, connection authentication, DNS, Wi-Fi, and cloud. A secure network policy must be designed against a threat model, tested on real traffic, monitored post-deployment, and continuously governed.

### Learning Objectives

After this lesson, learners can:

1. Identify which changes require control and their corresponding approval tiers.
2. Write a *change request* containing enough detail for independent evaluation.
3. Assess impacts across access privileges, data sensitivity, segmentation, availability, and recoverability.
4. Distinguish the requester, business owner, security reviewer, approver, and implementer.
5. Design **allow** and **deny** tests, rollback plans, change-window controls, and emergency exception handling.
6. Maintain evidence, exception lifecycles, and *policy drift* detection after closing a change.

## 2. What Does Network Policy Encompass?

Here, **network policy** is the set of rules controlling traffic paths, access rights, or protective measures across the network. A policy may be enforced across multiple layers and platforms.

| Change Type | Example | Risk When Approval Is Inadequate |
|---|---|---|
| **Firewall / router ACL** | Allow subnet A to reach server B on TCP/443; reorder rules | Cross-segmentation bypass; shadowed rules; blocking critical flows |
| **Segmentation / microsegmentation** | Modify workload groups allowed to talk to databases | Enables lateral movement or breaks dependencies |
| **VPN / remote access** | Add routes, user groups, split tunneling, access rights | Expands remote access scope or bypasses required authentication |
| **NAC / 802.1X / Wi-Fi** | Assign VLANs or ACLs by device role or user group | Unauthenticated devices enter trusted zones |
| **Security group / NSG / NACL** | Modify cloud inbound/outbound rules | Exposes management ports; accidentally opens both IPv4/IPv6 |
| **DNS / proxy / egress** | Let clients use another resolver; allow new external domains | Internal query leakage; bypassing DNS filtering; uncontrolled egress |
| **IDS/IPS / WAF** | Enable/disable inspection rules; add a source exception | Misses real exploits; falsely blocks legitimate traffic |
| **Load balancer / ingress** | New public listener; alter mTLS/TLS and backend routing | Exposes unapproved services or routes to wrong backends |
| **Kubernetes NetworkPolicy** | Allow pod group A to call service B | Policy fails to take effect as expected, depending on CNI and namespace |
| **Routing / NAT / peering** | Shift next hop, add VPC routes, DNAT a service | Traffic bypasses enforcement points or breaks return paths |

**Existing network rules** and **proposed rule changes** are two separate datasets. Approvers must see the exact *before → after* delta: which policies are modified or deleted, which rules are added, priority ordering, blast radius, and expiration terms.

A request to “open port 443” is insufficient: TCP/443 could serve public web traffic, an administrative API, or internal HTTPS; scope, identity, and purpose determine the risk.

## 3. Approval Principles

### 3.1. Least Privilege and Owned Need

Every change must have a **valid purpose**, **business owner**, **technical owner**, specific enforcement point, and minimal required scope. Do not grant an entire `/16` subnet when only two application servers need access; do not permit all ports when only TCP/8443 is needed. Access should be specified precisely across:

- Source: host, IP/CIDR, identity group, service account, tag, or workload identity.
- Destination: asset/application, address, VLAN/zone, resource ID, or service.
- Direction, protocol, port, and SNI/FQDN or API/path where supported by the product.
- Environment: dev/staging/prod, region, VPC/VNet, namespace, VPN path, management zone.
- Duration: permanent or temporary, expiration date, renewal conditions.
- Additional safeguards: TLS/mTLS, MFA, bastion, logging, IDS/IPS, WAF, rate limiting.

Approving a **required business flow** does not authorize lowering authentication strength or disabling monitoring to make that flow work.

### 3.2. Default Deny and Bounded Exceptions

**Default deny** is usually the right starting point at sensitive boundaries: permit only explicitly approved flows. For legacy environments with different defaults, build a phased migration plan to avoid breaking unexpected dependencies.

Temporary exceptions must document purpose, owner, scope, expiration date, compensating controls, and re-evaluation date. An unbounded exception routinely turns into permanent access long after the original need ends.

### 3.3. Segregation of Duties and Risk-Based Governance

The requester should not be the sole approver of their own request. High-risk changes require at least an independent review by security and the service owner. In small teams where full role separation is impractical, use **independent peer review**, tamper-resistant logs, and post-implementation review.

Approving **risk acceptance** differs from **confirming technical readiness to deploy**. For example, a security reviewer confirms least-privilege scope; the business owner accepts maintenance disruption; the network engineer confirms routing/NAT; and the change authority authorizes production deployment.

### 3.4. Approval Must Bind to Exact Configuration Version

Approval for rule A does not carry over if the implementer changes it to A plus another rule. With IaC or candidate configurations, record the approved commit/revision/hash and diff. If the diff changes post-approval in source, destination, action, or impact, **re-assessment and re-approval** are required per organizational thresholds.

## 4. Categorizing Changes to Select Approval Flows

Change labels and thresholds are defined by each organization; the model below is a practical example.

| Change Type | Typical Conditions | Approval Method |
|---|---|---|
| **Standard (pre-approved)** | Repeatable, low-risk, proven pattern, fixed conditions and rollback | Pre-approved for the **exact template**; each execution still records a ticket and evidence |
| **Normal – low/medium** | New narrow-scope access, non-sensitive systems, well-understood impact | Application owner + technical/security reviewer per policy |
| **Normal – high** | Internet-facing, management plane, critical production, segmentation shifts, multi-system impact | Security owner, service owner, and change authority/CAB per governance rules |
| **Emergency** | Active exploitation or outage requiring urgent block/restoration | Delegated emergency authority; bounded scope, immediate logging, and post-review |
| **Exception / risk acceptance** | Request exceeding baselines (e.g., broader scope than standard) | Risk assessment, expiration, compensating controls, and sign-off from authorized risk owner |

A change can carry **low security risk** yet **high operational risk**. Blocking an abused subnet reduces intrusion risk, but could disrupt payment systems if they share that IP block. Both dimensions must be assessed separately.

Never assume a rollback is inherently harmless: restoring an old configuration can reopen a patched vulnerability or cause state divergence across HA nodes.

## 5. Minimum Information in a Change Request

### 5.1. Business and System Context

The request should answer: **Why is the change needed? Who needs which access? When? For how long?** Record:

1. Ticket ID, requester, service owner, environment, and deployment window.
2. Business objective and why a lower-privilege option cannot be used.
3. Source/destination assets and stable identifiers: IP/CIDR, hostname, CMDB ID, cloud resource ID, tag, namespace, privilege group.
4. Protocol, port, direction, network zone, IPv4/IPv6 address family.
5. Current policy/rules, proposed diff, insertion order, and target enforcement devices/zones.
6. Expected impact on applications, backups, monitoring, DNS, VPN, users, and partners.
7. Risk assessment, mitigations, security review, and owner accepting residual risk.
8. Implementation plan, functional and security tests, stop conditions, and rollback.
9. Approvers list, status, expiration date, execution evidence, and post-implementation review.

### 5.2. Structured Flow Table

| Field | Example | Considerations |
|---|---|---|
| Source | `app-prod-01`, `10.20.10.21/32` | Dynamic IPs, NAT, tags, and identities can alter observed sources |
| Destination | `db-prod-01`, `10.30.40.15/32` | Real backend assets behind VIPs, LBs, or DNAT |
| Protocol / port | TCP/5432 | TCP and UDP differ; ephemeral source ports are not destination ports |
| Direction | App → DB | Account for return traffic and firewall statefulness |
| Environment / zone | Production App → Production DB | Prevent accidental exposure to dev, guest, or Internet |
| Action | ALLOW | Check prior DENY/ALLOW rules and shadowing |
| Scope / identity | Two registered app instances | Broad groups may silently admit unintended members |
| Validity | 30 days or permanent with review | Temporary rules should have feasible auto-expiry |
| Evidence | Ticket, diagram, traffic logs, dependencies | Logs may hold sensitive details; store with proper access control |
| Rollback | Remove exact rule or revert commit | Do not overwrite independent subsequent changes |

With NAT, proxies, load balancers, IPv6, cloud tags, or Kubernetes, a bare IP address does not establish identity or enforcement placement. Document **pre-NAT and post-NAT** values and where rules execute. FQDN rules may not align with URL paths or mTLS identities.

## 6. Pre-Approval Risk Assessment

### 6.1. Evaluation Dimensions

| Risk Dimension | Question | Escalation Signals |
|---|---|---|
| **Asset sensitivity** | Is the target a database, IAM/AD, backup, control plane, or production system? | Privileged accounts, sensitive data, core services |
| **Access expansion** | Does access grow from one host to a `/24`, `/16`, or the Internet? | `0.0.0.0/0`, `::/0`, `any`, broad port ranges |
| **Trust boundaries** | Does it cross Internet ↔ internal, user ↔ server, dev ↔ prod, or guest ↔ management? | Bypassing firewalls/segmentation, exposing management plane |
| **Controls** | Are TLS, MFA, bastion, authorization, WAF/IPS, and logging present? | Requests to disable controls or reduce auditing |
| **Operational dependencies** | Which services could break from blocking or opening? | Shared infrastructure, HA, failover, DR, core routing |
| **Verifiability** | Are labs, traffic baselines, and positive/negative tests available? | Missing telemetry, unknown sources, no rollback |
| **Duration & exceptions** | Temporary or permanent; who closes it? | No expiration, no owner |
| **Abuse impact** | If the source host/account is compromised, what can an attacker reach? | Lateral movement into sensitive data or identity zones |

Security risk (e.g., low/medium/high) and disruption risk (low/medium/high) can be rated separately, then routed through the organization's approval matrix instead of using a pseudo-precise single numeric score as a substitute for engineering judgment.

### 6.2. Security Reviewer Checklist of Questions

- Can **service identity, private endpoints, bastions, or proxies** meet the need instead of opening broad IPs/ports?
- Are source and destination accurately identified by role, environment, and owner?
- Does the new rule violate any **deny boundary** protecting databases, management planes, or guest networks?
- Do HA/failover, VPN, NAT, IPv6, and cloud peering paths maintain equivalent policy?
- Are there shadowed, duplicate, or overly broad object groups, or unintended inherited permissions?
- Are logging, detection, and application-layer access controls sufficient?
- Are expiration and periodic review schedules established for long-lived grants?

### 6.3. Illustrating Review of a Proposal

Initial request: “Open TCP/5432 from all of `10.20.0.0/16` to production DB for easy connectivity.”

Review shows only `10.20.10.21` and `10.20.10.22` belong to the authorized application cluster. The proposal is narrowed to two `/32` sources, one DB destination, and TCP/5432, paired with a least-privilege database account and logging.

**Modifying the scope of granted access** is a vital output of approval. Agreeing to an overly broad request does **not** set precedent to deploy similar rules later.

## 7. Roles and Authority: Who Approves What?

| Role | Primary Responsibility | Authority Boundary |
|---|---|---|
| **Requester** | Describes need, provides details and business test results | Cannot self-approve own risk when policy requires independent review |
| **Application / Business Owner** | Validates business need, schedule, and business impact acceptance | Does not replace security control assessment |
| **Network / Platform Engineer** | Analyzes routing, NAT, ACLs, dependencies, feasibility, and rollback | Implements according to approved configuration |
| **Security Reviewer / Security Owner** | Verifies least privilege, segmentation, threat model, compensating controls, and logging | Grants security technical approval or recommends rejection/escalation |
| **Change Manager / CAB** | Coordinates timing, change conflicts, and tiered production authority | Not by default the sole acceptor of security risk |
| **Implementer** | Applies approved configuration, logs outcomes, rolls back if needed | Cannot expand scope beyond the change record |
| **Independent Validator** | Verifies positive/negative tests and actual policy post-deployment | Supplies evidence, reports defects, blocks closure if criteria fail |
| **Incident Commander / Emergency Authority** | Makes time-bounded decisions during urgent incidents | Records emergency rationale, compensating controls, and post-review |
| **Auditor / Governance** | Audits history, authorization, exceptions, evidence, and compliance metrics | Independent oversight; does not typically implement directly |

**RACI** can be tailored by environment; one person may hold multiple roles in a small team with compensating controls. Before deploying rules to production, establish who holds **business approval**, **security approval**, **execution authorization**, and **post-implementation sign-off**.

## 8. Standard Approval Workflow

~~~mermaid
flowchart TD
  A["Create change request and describe flow to open/block"] --> B["Verify owner, assets, current policy, and proposed diff"]
  B --> C{"Complete info and valid business need?"}
  C -->|No| D["Return request for clarification or cancel"]
  C -->|Yes| E["Assess security, operational impact, least-privilege options"]
  E --> F{"Exception or high risk?"}
  F -->|Yes| G["Security owner, business risk owner, change authority per policy"]
  F -->|No| H["Approve per standard/normal tier"]
  G --> I{"Approved at exact scope?"}
  H --> I
  I -->|No| J["Reject or revise diff and re-evaluate"]
  J --> B
  I -->|Yes| K["Lock config version, change window, rollback, and test plan"]
  K --> L["Monitored canary or maintenance-window deployment"]
  L --> M["Run allow + deny, identity, logging, failover tests"]
  M --> N{"Meets criteria and matches approved diff?"}
  N -->|No| O["Halt, roll back, or handle per runbook"]
  N -->|Yes| P["Archive evidence, update inventory, close change"]
  O --> Q["Log incident and re-evaluate before retrying"]
~~~

Detailed steps:

1. **Intake:** requester enters purpose, owner, flow, timeframe, and specifics. Assign a unique ID linked to assets, environment, and related tickets.
2. **Current-state verification:** network engineer inspects the active rulebase, routes/NAT, security groups, inherited policies, dependencies, and traffic baseline.
3. **Assessment:** security reviewer and application owner evaluate necessity, lower-privilege alternatives, abuse impact, and disruption risk.
4. **Approval:** authorized individuals/groups sign off on the **specific diff version** and conditions such as expiration, logging, test cases, and rollback. Rejections must record rationale.
5. **Scheduling and scope lock:** lock configuration version, target devices, sequence, backups, notifications, and stop conditions.
6. **Implementation:** apply per runbook, using canary/staging where appropriate. Any out-of-scope edits require re-evaluation.
7. **Verification:** reconcile live policy against the approved diff; test permitted flows, blocked flows, monitoring, service health, and backup paths.
8. **Closure:** archive approval records, actor logs, timestamps, test outcomes, any rollbacks, owner, and review/expiration dates.

Parts of each step can be automated, yet **decision evidence** and **authorization integrity** must always be preserved.

## 9. Technical Checks by Enforcement Layer

### 9.1. Firewall, ACL, NAT, and Routing

Reviewers must inspect **effective policy**, not just the new rule in isolation. Key questions:

- Are rules evaluated first-match, last-match, or via another product-specific mechanism?
- Is the new rule *shadowed* by a preceding rule, or does it alter the verdict of other flows?
- Does an object group reference more hosts, zones, or ports than intended?
- After DNAT/SNAT, which source/destination does the device actually inspect? Does the ACL apply pre-NAT or post-NAT?
- Do multi-firewall paths, asymmetric routing, HA, and failover paths maintain equivalent rules?
- Is return traffic handled statefully, or do stateless ACLs need reverse rules?
- Are corresponding IPv6 rules present, or is there an unintended IPv6 path leak?
- Are new policy decisions logged to the right destination with appropriate data sensitivity?

**“An Allow rule exists” does not prove traffic succeeds**, and **“a Deny rule exists” does not prove every path is blocked**. Inspect effective configuration, evaluation order, and routing paths.

### 9.2. VPN, IAM, and Administrative Policies

Opening a network path to sensitive systems must pair with appropriate authentication and authorization:

- Which VPN user groups get routed to which subnets? Do split tunneling, source NAT, DNS, or MFA change?
- Does administrative API/SSH access require a jump host/bastion, strong authentication, and auditing?
- Are previously authenticated sessions or session revocation policies affected?
- In identity-aware systems, can service identity replace dynamic IPs?
- If the IdP/RADIUS fails, do fail-closed or restricted-mode policies remain intact?

### 9.3. DNS, Proxy, WAF, and IDS/IPS

- **DNS:** does opening a resolver or changing DNS egress allow clients to bypass DNS filtering or leak internal domains? Manage TCP/UDP 53 and DoT/DoH per policy.
- **Proxy/egress:** does an FQDN allowlist rely on certificates/SNI, DNS, paths, or raw IPs? Do CDNs or shared IPs widen scope beyond intent?
- **WAF/IDS/IPS:** are false-positive exceptions scoped strictly by path, signature, host, source, and duration? Do they disable inspection across an entire application?
- **Load balancer:** are listeners, backend groups, mTLS/TLS, health checks, and backend permissions governed in the same change?

### 9.4. Cloud Security Groups and Kubernetes

- Security groups have platform-specific rule aggregation and statefulness; NACLs/NSGs or cloud firewalls differ in semantics, ordering, and defaults. Read **the actual platform's effective policy rules** before approving.
- `0.0.0.0/0` and `::/0` are distinct open scopes; never overlook IPv6.
- Cloud tags/resource groups can expand the set of matched workloads whenever new resources receive that tag; assign lifecycle ownership.
- Route tables, NAT gateways, load balancers, private endpoints, and peering can alter live paths beyond what a single security group shows.
- Kubernetes `NetworkPolicy` applies by pod/namespace selectors and relies on CNI enforcement. Multiple allow policies combine additively; deleting one allow rule does not necessarily create a deny if another allow rule remains.
- When modifying Ingress/Services, verify port exposure, TLS, authentication, and cross-zone access; `containerPort` metadata is not itself a firewall rule.

## 10. Approvals with Policy as Code and Git Workflows

Where Infrastructure as Code (IaC), firewall automation, or cloud APIs are used, manage policies as **versioned code** tied to tickets and pull requests.

### 10.1. Reference Workflow

1. Requester opens a ticket describing the need.
2. Engineer edits policy on a dedicated branch, producing a diff tied to the ticket.
3. CI validates syntax/schema, formatting, prohibited broad ranges, expiration, environment guardrails, and rule duplication where supported.
4. Reviewers inspect the actual diff, test plan, and impact, and approve the exact commit.
5. Pipeline applies candidate config to staging and runs access/segmentation tests or policy simulations.
6. After production approval, deploy with version pinning and concurrency control; log actor/automation, timestamp, and revision.
7. Post-deploy checks verify effective policy; if drift or test failures occur, halt or roll back per runbook.

**Static checks do not fully replace live network testing:** rule order, routing, identity, DNS, NAT, and distributed controls can alter actual outcomes.

### 10.2. Bounded Pseudopolicy Example

The snippet below is an **illustrative format for review**, not a configuration applied directly to a vendor device:

~~~yaml
change:
  id: "NET-CHG-2026-014"
  owner: "payments-application-team"
  environment: "production"
  rationale: "Two application nodes require PostgreSQL access"
  expires_at: null              # permanent with scheduled review
  review_due: "2027-02-28"
policy:
  action: "allow"
  direction: "app_to_database"
  sources:
    - "10.20.10.21/32"
    - "10.20.10.22/32"
  destinations:
    - "10.30.40.15/32"
  protocol: "tcp"
  destination_ports: [5432]
  logging: "enabled"
  enforcement_zone: "prod-app-to-db"
testing:
  positive:
    - "Authorized app nodes can reach PostgreSQL with approved credentials"
  negative:
    - "User VLAN cannot reach database TCP/5432"
    - "Guest network cannot reach production DB"
approval:
  business_owner: "pending"
  network_reviewer: "pending"
  security_reviewer: "pending"
  change_authority: "pending"
~~~

Prior to deployment, every relevant `pending` field must become a valid decision bound to an accountable party, timestamp, and version. `expires_at: null` does not exempt the rule from review; it simply denotes a long-lived grant subject to periodic re-certification.

### 10.3. Recommended Automated Guardrails

| Guardrail | Detection | Valid Exception |
|---|---|---|
| Reject inbound admin from Internet | Source `0.0.0.0/0` or `::/0` to SSH/RDP/admin APIs | Only if genuinely unavoidable under strict risk-acceptance governance |
| Warn on any-any permissions | Overbroad source/destination/ports | Special cases require expiration, analysis, and authority |
| Require owner/expiry | Ownerless rule or unbounded exception | Long-lived rules require `review_due` and clear owner |
| Check source/target environment | Dev permitted to prod contrary to design | Valid dependency reviewed independently |
| Check duplicates and shadowing | New rule has no effect or expands scope unintentionally | Accepted only with analysis and evidence |
| Policy drift | Live config differs from approved revision | Emergency changes must trigger post-review and update the source of truth |

Automated pipeline rejections must avoid blocking legitimate cases simply because vendor syntax varies. Ambiguous cases should route to **manual review**, never auto-approve.

## 11. Safe Deployment and Rollback Planning

### 11.1. Prerequisites

- Complete approval on the **exact diff**, with no out-of-scope edits remaining.
- Backup of relevant configurations/rules/objects and verified restore steps.
- Dependency map, traffic baseline, and application owner confirmation of the maintenance window.
- OOB/console access or alternate management path whenever the change could impact the management plane.
- Allow/deny test capabilities from real source networks, including IPv6 where applicable.
- Designated implementer, independent validator, and rollback coordinator.
- For HA, verify standby nodes hold equivalent policies and failover preserves segmentation.

### 11.2. Sample Execution Sequence

1. Capture current snapshots, config revisions, appliance health, and application health.
2. Confirm approval remains valid and matches the ticket, targets, sources/destinations, and ports.
3. Deploy zone-by-zone or to staging/canary first where feasible.
4. Watch logs and reachability, validating each step incrementally.
5. Run positive tests, negative tests, and confirm logs arrive at monitoring systems.
6. Compare effective config against the approved diff; record discrepancies or unintended privilege expansion.
7. Observe through a minimum soak period and verify dependent services remain stable.
8. Close the change with evidence, or roll back if stop conditions trigger.

### 11.3. Rollback Plans Cannot Just Say “Revert”

Rollback plans should specify:

- **Recovery point:** exact revision/rule ID, backup, and related objects/policies.
- **Trigger conditions:** loss of critical transactions, unauthorized access opened, loss of logging or management, latency exceeding thresholds.
- **Sequence:** rolling back a single rule versus multiple resources, ordering for HA/NAT/routes, limiting blast radius.
- **Preserving concurrent work:** do not overwrite independent changes approved after the snapshot.
- **Post-rollback verification:** re-run positive/negative tests, logging checks, HA checks, and related sources/destinations.
- **Decision-maker and timestamp:** who halted/restored, rationale, and execution time.

On platforms supporting **commit confirmed / auto-rollback**, short confirmation timers can reduce the risk of losing management connectivity. Features and syntax vary by vendor; test in a lab first.

## 12. Post-Change Verification: Both Allow and Deny

### 12.1. Verification Matrix

Assume application nodes `app-prod-01` and `app-prod-02` are authorized to reach database `db-prod-01` on TCP/5432.

| ID | Test | Expectation | Evidence Source |
|---|---|---|---|
| P1 | `app-prod-01` → DB TCP/5432 | Valid connection and non-destructive test query succeed | Client log + firewall + DB audit |
| P2 | `app-prod-02` → DB TCP/5432 | Succeeds with authorized identity | Client log + DB audit |
| N1 | Host on User VLAN → DB TCP/5432 | Blocked | Test output + enforcement log |
| N2 | Guest VLAN → DB TCP/5432 | Blocked | Test output + policy/log |
| N3 | App node → unrequested DB admin ports | Blocked unless covered by an approved flow | Firewall + service check |
| N4 | Unapproved IPv6 source → DB | Blocked if target has IPv6 | IPv6 policy/flow log |
| O1 | Check related dependencies | No abnormal errors | Health checks, app logs, metrics |
| H1 | Test on HA/backup path if in scope | Policy does not widen | Standby config + path probe |

**A successful TCP handshake does not mean the application account is authorized.** Verify at the database/application layer as well. Likewise, a timeout in N1 does not prove the firewall dropped it; reconcile rule hit counters or enforcement logs.

### 12.2. Workflow to Verify a New Rule

~~~text
1. Verify client source and identity over time (NAT, DHCP, VPN, workload ID).
2. Verify destination routes to the intended asset/port.
3. Generate authorized test traffic within approved scope.
4. Record network and application outcomes, timestamps, and observed source/destination.
5. Check rule hits/logs at the enforcement point.
6. Run negative tests from unauthorized zones.
7. Compare against pre-change baseline, including IPv4 and IPv6 where present.
8. Verify failover/standby parity, monitoring, and absence of drift.
9. Reconcile effective configuration against the approved diff.
~~~

Run connectivity or functional probes only from authorized hosts, and **never generate test traffic across networks outside approved test scope**. In production, design tests to avoid impacting data or service availability.

## 13. Emergency Changes and Break-Glass Access

During an active exploit, compromised VPN account, or service-disrupting DDoS, waiting for a full regular CAB meeting may be inappropriate. Still, **emergency never means abandoning process**.

An emergency workflow requires:

1. Identifying the incident ID, active threat, mitigation objective, and authorized incident commander.
2. Choosing the **narrowest control**: blocking specific IPs/identities, rate-limiting, or isolating a zone rather than opening sweeping permissions.
3. Obtaining emergency approval via designated channels; if acting under pre-authorized runbook authority, document the basis and accountable person.
4. Capturing pre-change config, deploying in a rollback-ready way, and monitoring continuously.
5. Verifying security posture and service impact immediately afterward.
6. Setting a tight expiration or near-term review date; completing a **post-implementation review** once stabilized.

**Example:** blocking connections from an abused subnet toward cloud administration. The security owner approves an emergency deny rule; the network team deploys it and verifies whether critical business tasks from that subnet were affected. Afterward, correlate IOCs, decide whether to keep or retire the block, and update segmentation architecture.

**Break-glass** accounts must have controlled privileges, monitoring, logging, secure secret storage, and post-event review. Never use emergency authority to grant unowned, unexpired “any-any” access.

## 14. Exception Management, Expirations, and Periodic Reviews

A change approved today may become invalid after a service migrates to the cloud, a host is decommissioned, a subnet changes purpose, or an account is revoked.

### Rule Lifecycle

~~~mermaid
flowchart LR
  A["Proposal"] --> B["Approval"]
  B --> C["Deploy and verify"]
  C --> D["Monitor and review"]
  D --> E{"Still needed?"}
  E -->|Yes| F["Confirm owner, scope, expiry/risk"]
  F --> D
  E -->|No| G["Remove rule via change and verify"]
  D --> H["Detect drift or expired exception"]
  H --> I["Investigate and remediate under control"]
  I --> D
~~~

Periodic reviews focus on:

- Rules with zero hits over a representative period (not automatic proof of deletion; check DR/backup/failover).
- Rules with wildcard sources/targets, wide port ranges, IDS/WAF exceptions, or Internet-facing grants.
- Departed/reassigned owners, retired assets, changed cloud tags, or decommissioned services.
- Expired exceptions or temporary rules renewed repeatedly.
- Rules mismatching IaC versions, live configuration, and tickets.
- New policies exposing management planes or creating firewall bypasses along backup routes.

Removing an obsolete rule still requires dependency verification and a rollback plan like any other change.

## 15. Case Study: Opening Application Connectivity to a Production Database

### Scenario

The payments application is moving to two new application servers. During staging tests, the app fails to open PostgreSQL sessions to the production database. The development team proposes:

> “Open all TCP from `10.20.0.0/16` to `10.30.40.0/24` so errors stop happening.”

The proposed scope is broad and risks exposing multiple DB systems to unrelated hosts.

### Step 1 — Clarify the Requirement

The app owner confirms only two new instances, `10.20.10.21` and `10.20.10.22`, need to reach DB `10.30.40.15` on TCP/5432. DB admin ports are excluded. The database enforces separate authentication, and the app requires TLS and auditing per policy.

### Step 2 — Inspect Existing Configuration

The network engineer inspects routes, NAT, app-to-db firewall rules, object groups, HA, and traffic logs. They confirm no proxy or SNAT alters the source IP seen by the firewall. Reviewers also check potential paths from dev or guest networks.

### Step 3 — Risk Classification and Approval

Because the target is a production database holding sensitive data, even the narrowed change requires security reviewer and application owner approval. Production deployment authority follows the change schedule.

The change is approved **strictly** for two `/32` sources, one `/32` destination, TCP/5432, mandatory logging, DB privilege checks, and scheduled review.

### Step 4 — Implementation and Verification

After taking a snapshot, the engineer applies the rule tagged with the ticket ID. They verify app connectivity from both sources with a read test query, and probe from User VLAN and Guest VLAN to verify both remain blocked. They check live logs/flows and verify HA standby policy parity.

### Step 5 — Closure

Reviewers reconcile the final diff, P1/P2/N1/N2 outcomes, apply timestamp, and active permissions; update dependency diagrams and the rule inventory. If a third source node is later added, that is a **new scope-expansion request** requiring review before adding.

### Sample Decision Record

~~~yaml
change_id: "NET-CHG-2026-014"
requested_at: "2026-11-28T09:00:00+07:00"
requester: "payments-app-owner"
business_reason: "New production app nodes require DB connectivity"
risk:
  security: "high"
  operational: "medium"
  rationale: "Production database boundary"
approved_scope:
  sources: ["10.20.10.21/32", "10.20.10.22/32"]
  destinations: ["10.30.40.15/32"]
  protocol: "tcp"
  ports: [5432]
  environment: "prod"
  action: "allow"
  logging: true
approval_records:
  business_owner: "approved in ticket"
  security_reviewer: "approved in ticket"
  network_reviewer: "approved in ticket"
  change_authority: "approved in ticket"
deployment:
  revision: "policy-rev-42"
  implemented_by: "network-oncall"
  rollback_revision: "policy-rev-41"
validation:
  - "Authorized app connections passed"
  - "User VLAN and guest network denied"
  - "Firewall logs and HA parity verified"
review_due: "2027-02-28"
~~~

This is a **hypothetical record** illustrating structure; never mark “approved” without real sign-off. Replace names, IDs, and timestamps with real backed evidence.

## 16. Tracking Effectiveness and Audit Evidence

An effective change control process lets auditors answer **who requested, who approved, what scope was approved, who deployed, what configuration took effect, and how it was verified**.

### Evidence to Retain

- Ticket, business context, assets, and owners.
- Pre/post configuration states, diffs, revision/hash, rule IDs, and affected objects.
- Approval records, authorized signers, timestamps, and attached conditions.
- Implementation plan, change window, actual results, alerts, and actor/automation logs.
- Positive/negative test results and evidence from enforcement points and target systems.
- Rollback plan and execution outcomes if triggered, CMDB/IaC sync timestamps, and expiry/review dates.
- Linked incident IDs, post-change reviews, and risk-acceptance records for exceptions.

Never paste passwords, tokens, private keys, or unnecessary personal data into widely shared tickets. Store evidence in an access-controlled repository subject to organizational retention policies.

### Sample Operational Metrics

| Metric | Meaning |
|---|---|
| Share of changes with valid pre-deployment approval | Measures adherence to authorization workflow |
| Share of changes with diff and rollback/test plans | Measures deployment and recovery readiness |
| Share of changes exceeding approved scope | Detects process bypass or automation defects |
| Share of ownerless or overdue expired rules | Measures access privilege debt |
| Positive/negative test failure rate | Detects availability and security regressions |
| Policy drift occurrences | Detects configurations outside the approval system |
| Change cycle time by risk tier | Measures responsiveness without incentivizing rushed reviews |
| Share of emergency changes receiving timely post-review | Measures discipline of the emergency track |

Optimizing approval speed **must never come at the expense** of skipping assessment, owner confirmation, or security boundary testing.

## 17. Common Pitfalls

| Pitfall | Impact | Prevention |
|---|---|---|
| Approving “open port” without source/destination/owner | Unclear who received access | Require flow matrix and business justification |
| Approving `any` source for temporary troubleshooting | Long-term attack surface expansion | Restrict scope, enforce expiration, and review |
| Reviewing rules in isolation while ignoring the rulebase | Duplicates/shadowing; effective access wider than intended | Review effective policy, NAT, routes, and rule order |
| Ignoring backup paths | Failover bypasses enforcement | Inspect HA/routing and run negative tests on backup paths |
| Testing only permitted connections | Guest/user networks might reach sensitive assets | Always include appropriate negative tests |
| Assessing security only while ignoring operations | Causes outages, lost OOB access, or broken backups | Include service owners and rollback/health plans |
| Requester self-approving and deploying unreviewed | Lacks independent verification | Separate authority, or use compensating controls in small teams |
| Editing configuration after approval | Approval no longer binds to the exact diff | Lock version/commit; re-assess when scope changes |
| Failing to manage expirations and owners | Stale rules accumulate with no accountability | Inventory, periodic review, controlled rule retirement |
| Managing IaC only while ignoring live state | Manual hotfixes and drift go unrecorded | Reconcile configuration sources against live appliances |
| Skipping all auditing for emergency changes | Emergency grants persist permanently without traceability | Record incident, approver, expiry, and post-review |
| Rolling back via full device snapshot | Overwrites unrelated changes or reopens risks | Roll back per controlled rule/commit and verify |

## 18. Change Approval Checklist

- [ ] Request clearly states purpose, business owner, technical owner, and target systems.
- [ ] Source/destination, protocol/port, direction, zone, IPv4/IPv6, identity, and duration are specified.
- [ ] Current effective policy, rule order, object groups, NAT, routing, cloud inheritance, and HA were inspected.
- [ ] Granted scope is minimal for the need; justification exists if broader scope is unavoidable.
- [ ] Security and disruption risk assessments, lower-risk alternatives, and compensating controls exist.
- [ ] Business, security, and change authorities approved the **exact version/diff**.
- [ ] Backup/config revision, OOB channel, change window, implementer, and rollback are clear.
- [ ] Positive tests, negative tests, log checks, IPv6, and HA/failover checks are planned where relevant.
- [ ] Stop conditions and decision-makers are defined if rollout deviates from expectations.
- [ ] Result evidence, live policy version, expiration/review date, and closure records are retained.
- [ ] For emergency or exception cases, emergency authority and post-review deadline are recorded.

## 19. Self-Check Questions

1. Why is a request to “open TCP/443 for the app” insufficient for approval? Which fields would you require?
2. Distinguish business-need approval, security assessment, and technical deployment readiness verification.
3. If a proposed rule grants `0.0.0.0/0` to a production management port, what lower-risk alternatives exist?
4. Why can a rule with source `10.20.0.0/16` carry significantly different risk from two `/32` hosts?
5. Give an example of a rule that looks safe on paper yet has its real effect altered by NAT, ACL order, or another rule.
6. After passing P1 (“app reaches DB”), why are N1/N2 (“user/guest cannot reach DB”) still required?
7. For a new cloud security group, what will you check regarding IPv6, outbound rules, route tables, private endpoints, and workload tags?
8. If an implementer adds one more subnet to a rule after the PR was approved, what is the proper procedure?
9. What minimum evidence must an emergency change retain so it does not become permanent unrestricted access?
10. Draft a change request for two applications calling an internal API over TCP/8443: specify owners, flow, risk tier, approvers, allow/deny tests, and rollback plan.

**Key takeaway:** network policy change approval must bind **the right need, the right flow, the right authorized decision-makers, and the exact configuration version**. Every new grant requires justification, minimal scope, tests proving security boundaries hold, a recovery plan, and lifecycle review accountability.
