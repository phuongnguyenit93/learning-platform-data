# Rule Inventory by Owner

In network security infrastructure, a **rule** is a policy entry deciding which traffic is permitted, blocked, redirected, logged, or routed through a specific control layer. Rules exist across firewalls, router ACLs, security groups, network ACLs, VPN gateways, proxies, WAFs, DNS filtering, and network segmentation platforms. Over years of application rollouts, partner connections, incident responses, and upgrades, rulebases can grow to thousands of entries. Without knowing **who is accountable for each rule, why the rule is still needed, and who can authorize changes**, systems easily accumulate overly broad access, expired exceptions, and unowned network paths.

**Rule ownership inventory** is the process of creating and maintaining verifiable records linking every technical rule to **a business need, a service or control owner, an operational team, approval records, and a review cycle**. The goal is not merely filling a name into an owner column; the goal is ensuring a genuinely accountable person or team can answer: “Which flow does this rule serve? Who breaks if we close or narrow it? What evidence justifies keeping it?”

This lesson belongs to the **Secure Network Operations Governance** chapter of the **SECURITY_NETWORK_SECURITY** module. Ownership inventory keeps segmentation, firewalls, VPNs, IDS/IPS, DNS protection, wireless networks, and cloud infrastructure accountable and periodically reviewed.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the owner of an access need, the owner of a security control, the implementer, and the approver.
2. Design inventory fields sufficient to trace from a physical rule to a business flow and change record.
3. Collect rules read-only while normalizing objects, policy versions, and live enforcement state.
4. Assign ownership using evidence from CMDBs, application inventories, tickets, IaC, and direct attestation; handle unclear ownership.
5. Identify overly broad, unjustified, unused, duplicate, shadowed rules, and overdue exceptions.
6. Organize attestation cycles, controlled edits/retirements, metrics tracking, and positive/negative path retesting.

## 2. Why Is Owner-Based Rule Inventory Important?

A firewall may enforce 100% of its configured rules accurately, yet **that rulebase can still be wrong from a governance standpoint**. Examples:

- A rule opening TCP/443 from a partner network to internal systems remains long after the contract ended.
- Temporary SSH administrative access from a user VLAN stays active even though the ticket closed and nobody confirmed deletion.
- An application migrates to the cloud; the legacy datacenter rule remains while its IP addresses get reassigned.
- A firewall uses an object group named “Production-Servers,” to which unrelated servers were later added.
- An “any to any” rule created during an incident silently becomes a permanent exception.
- A Terraform-managed security group accumulates manual out-of-band console edits.

Without verified owners, every cleanup change stalls or relies on guesswork. Sound inventory simultaneously supports **least privilege, change control, risk assessment, incident investigation, auditing, and retiring obsolete access**.

### 2.1. Rule Owner Is Not the Most Recent Editor

The person who created or edited a rule in logs is usually the **implementing operator**. They may have no visibility into application dependencies, business value, or outage impact if blocked. Therefore:

| Concept | Primary Accountability | Example |
|---|---|---|
| Business / application owner | Confirms connectivity need, criticality, and duration | Payments Product team |
| Technical service owner | Understands technical flow, app dependencies, and testing | Payments App Operations team |
| Policy / control owner | Accountable for security policy standards and exceptions | Network Security team |
| Implementer / operator | Configures, monitors, and rolls back changes | Firewall or Cloud Platform engineer |
| Approver / risk owner | Approves within authority or accepts residual risk | System owner or security lead |
| Reviewer / auditor | Verifies evidence, validity, and review results | Security Governance team |

Small organizations may combine roles, yet must still record **which role an individual acted in for each decision**. An implementer does not automatically gain risk-acceptance authority over every rule they ever deployed.

### 2.2. Defining a “Verified Owner”

A valid owner requires:

1. **Active group or accountable role identity** in the organization; prefer teams/groups over a single individual who may move on.
2. **Evidence-backed link** to the application, service, segment, baseline, or exception served by the rule.
3. **Authority to decide** whether to keep, narrow, replace, or retire the rule.
4. **Backup/escalation contact** if a team reorganizes or fails to respond.
5. **Last attestation date**, attesting party, and next scheduled review date.

A free-text comment like “Owner: Team A” is **insufficient** if Team A disbanded or no longer runs the service. Owners must reconcile against authoritative organizational directories and undergo periodic attestation.

## 3. Scoping Rules for Inventory

Begin from **active network boundaries and access control enforcement points**, rather than a single central firewall.

| System | Rule Objects to Collect | Ownership Considerations |
|---|---|---|
| Network firewall / NGFW | Security policies, zone rules, related NAT, schedules, app/service objects | Separate business flows from policy baseline blocks |
| Router / switch ACL | Ingress/egress interface ACLs, control-plane ACLs, management ACLs | May govern both app connectivity and device protection |
| Cloud security group | Inbound/outbound permissions on VMs, workloads, or ENIs | Rules may be shared across multiple resources and service owners |
| Cloud network ACL | Subnet ingress/egress rules | NACLs are typically ordered and stateless unlike security groups |
| VPN / remote access | Source/destination policies, user groups, split/full tunnel, site-to-site selectors | Partner owner and target service owner may differ |
| WAF / proxy / SWG | Allow/deny, bypass, exceptions, URL/category, application policies | Attach owners to apps or exception justifications |
| DNS firewall/filtering | Domain/category allow/deny, exceptions, DNS policies | Assign owners for resolution needs or protection baselines |
| IDS/IPS | Rules/exclusions/bypasses, inspection policies | Many rules belong to security; exceptions need requester and expiry |
| SDN / microsegmentation | Workload label policies, segments, namespace policies | Tie to service identity and policy-as-code, not just IPs |
| Wi-Fi / NAC | VLAN/role ACLs, posture-based access, guest policies | Coordinate service owners and access-control owners |

**Do not treat all rule types identically.** Firewall policies may use ordered priority matching; cloud security groups often merge allow grants under platform-specific rules rather than first-match ordering. Record **platform semantics** so inventory tools do not falsely flag rules as shadowed or inactive.

### 3.1. Business Rules, Platform Rules, and Protective Baseline Rules

Classify by **purpose**, not by port:

- **Business access:** permits approved application communication; owned by the business service team.
- **Platform dependency:** DNS, NTP, monitoring, backups, identity, certificate services; owned by platform operations or shared-services teams.
- **Security baseline:** deny Internet to management, block insecure protocols, block lateral movement per policy; confirmed by the **security policy owner** rather than inventing an application owner.
- **Temporary exception:** scoped rule with expiration and risk approval; requires requester, accountable owner, and expiration date.
- **Emergency change:** opened urgently during an incident; requires mandatory post-review and transition to formal approval.
- **Generated/managed rule:** produced by a controller or IaC; needs an owner for the **generating source** plus relevant app/control owners.

## 4. Designing the Rule Identification Model

Every rule needs an **identifier stable enough to track across exports**, even when names, positions, or ordering change. No single universal ID exists across all vendors.

### 4.1. Two Identification Layers

- **Rule instance ID:** a concrete rule entry on a specific device/policy, such as the native firewall ID paired with tenant, domain, policy package, or context.
- **Logical flow / control ID:** an access requirement or control objective implemented across multiple physical rules—for example, one app flow enforced at an on-prem firewall, a cloud SG, and a VPN.

One logical flow can map to multiple instances. Conversely, one rule bundling multiple subnets/services can serve several applications. In that case, maintain a **many-to-many relationship table** or plan to split the rule rather than picking one owner arbitrarily and losing visibility into the rest.

### 4.2. Never Use Rule Position Numbers as Unique IDs

In ordered firewall policies, rule #17 becomes rule #18 as soon as a new rule is inserted above it. For generated rules, resource ID changes or redeployments mint new instances. Identifiers should record:

~~~text
inventory_id           : Stable internal inventory record ID
platform               : firewall / cloud security group / proxy / ...
management_domain      : tenant, organization, VDOM, device-group, subscription...
policy_package_id      : policy package or policy set
native_rule_id         : platform-provided ID if available
rule_fingerprint       : normalized hash of policy content (auxiliary)
logical_flow_id        : service requirement or control ID
configuration_version  : commit/revision being inventoried
snapshot_time          : timestamp when the rule was observed live
~~~

**Fingerprints do not replace IDs.** Editing a source object changes rule content and its hash even though the underlying access need remains the same. Similarly, two rules with identical content in different zones are not necessarily the same instance.

## 5. Minimum Inventory Schema

A standardized schema can group fields into six blocks:

| Group | Suggested Fields | Purpose |
|---|---|---|
| Identification | inventory_id, native_rule_id, platform, device, policy/package, tenant | Locate the exact source rule when changes are needed |
| Technical match | direction, source zone/address, destination zone/address, service/port, application, action, enabled, order | Describe governed traffic |
| Path context | NAT, VPN, IPv4/IPv6, object references, schedule, logging, failover path | Capture full effective network access |
| Ownership | application/service, business_owner, technical_owner, policy_owner, approver, escalation_contact | Identify who decides retention or modification |
| Business basis | business_justification, ticket/change_id, approval_id, created_at, expires_at, exception_reason | Explain why the rule exists |
| Evidence/review | last_hit, hit_count_window, last_reviewed_at, next_review_due, owner_confirmation, review_status, evidence_links | Support attestation and lifecycle decisions |

Also include data-quality tracking fields:

- **Observed_at / last_seen_at:** when the record was last present in active configuration.
- **Source_of_truth:** authoritative inventory/policy/IaC system; distinguish declared state from applied state.
- **Data_confidence:** confidence level in owner and purpose, noting reasons when uncertain.
- **Ownership_status:** VERIFIED, PENDING_CONFIRMATION, UNKNOWN, DISPUTED, or ORPHANED.
- **Review_decision:** KEEP, NARROW, REPLACE, RETIRE, INVESTIGATE, with evidence.
- **Rule_scope:** production, staging, DR, partner, management, or guest.
- **Change_link:** reference to executed changes and retest outcomes.

Mandatory fields vary by system, yet a **risk-bearing ALLOW rule** must never be considered complete without a purpose, verified owner, and approval basis.

## 6. Example Rule Record with Ownership

The JSON sample below merely illustrates exchange formatting; IP addresses use RFC 5737 documentation blocks, and team names and ticket IDs are fictional.

~~~json
{
  "inventory_id": "NET-RULE-0142",
  "logical_flow_id": "FLOW-PAYMENTS-API-01",
  "platform": "network-firewall",
  "device": "FW-DC-A",
  "policy_package": "PROD-SEGMENTATION",
  "native_rule_id": "142",
  "source_zone": "APP",
  "source": ["192.0.2.0/27"],
  "destination_zone": "PAYMENT",
  "destination": ["198.51.100.10/32"],
  "service": ["tcp/443"],
  "action": "ALLOW",
  "enabled": true,
  "application": "Payment API",
  "business_owner": "Payments Product Team",
  "technical_owner": "App Operations Team",
  "policy_owner": "Network Security",
  "approval_id": "CHG-DEMO-0142",
  "business_justification": "Application access to internal payment API",
  "created_at": "2026-10-01",
  "expires_at": null,
  "last_reviewed_at": "2026-11-15",
  "next_review_due": "2027-02-15",
  "ownership_status": "VERIFIED",
  "review_decision": "KEEP",
  "observed_at": "2026-11-28T07:00:00Z"
}
~~~

Production use also requires tenant/context identifiers, data source, snapshot version/signature, referenced object groups, and log/hit evidence where appropriate. Sensitive configuration data must be protected via access controls.

**Never infer from a manually entered JSON entry that a rule actually exists live.** Inventory records must link to configuration snapshots and reconcile against deployed state.

## 7. Controlled Rule Collection

### 7.1. Identifying Data Sources

Prefer officially supported **read-only APIs/exports** from firewall managers, cloud control planes, controllers, IaC repositories, or centralized management systems. The objective is observing **what is actually enforced**, not merely what someone intended to deploy.

Recommended collection sequence:

1. List target devices/tenants/policy packages and service accounts with least-privilege read access.
2. Record timestamps, system versions, policy revisions, and active configurations.
3. Export rules, object groups, schedules, zones, NAT, and related metadata strictly within authorized scope.
4. Gather change tickets, application inventories, CMDB/asset owners, and IaC state/commits where available.
5. Protect exported files, as they reveal network topology, partners, endpoints, and security controls.
6. Validate completeness: rule counts, policy packages, pagination, API throttling, failed calls, and unreachable devices.
7. Stamp the snapshot and store raw exports immutably in a controlled store; perform normalization on logical copies.

**Distinguish three states:**

| State | Meaning | Risk If Confused |
|---|---|---|
| Intended | Rule requested in a ticket or design | May not yet be approved or deployed |
| Declared | Rule defined in IaC or central manager | May not be pushed yet or may suffer drift |
| Enforced | Rule actually applied by device or cloud control plane | May differ from declared due to failed rollout or hotfix |

Every inventory must state which state it reflects. Concluding live security posture requires **enforced state** evidence or explicitly documented visibility limits.

### 7.2. Provenance and Data Quality Checks

Validate data before reconciling owners:

- How many devices exported cleanly out of total expected?
- Were pagination and hidden rules across nested policy layers handled?
- Were disabled rules exported?
- Are implicit/default rules and global rules visible?
- Were dynamic objects (FQDNs, tags, workload groups) captured with their snapshot membership?
- Are NAT, IPv6, VPN, and multi-tenant contexts complete?
- Did the API truncate comments holding tickets/owners or rule IDs?
- Were snapshot timestamps across firewalls close enough for coherent analysis?

If a source fails, mark it **INCOMPLETE** with reason and data owner; never silently treat missing data as “no rules exist.”

## 8. Normalizing Rules Without Losing Semantics

Different platforms name fields differently: a source may be an address, object ID, prefix list, workload identity, or tag. Normalization should build a **comparison model** while preserving original definitions and semantics.

### 8.1. Object Groups and Dynamic Membership

A rule referencing group “APP-SERVERS” silently expands in scope whenever new members are added. Store **both the group name and resolved members at snapshot time**, along with timestamps and membership source.

Never discard the link to the original object when generating “expanded rule” reports. If a group is shared across multiple rules, editing it impacts multiple owners. List all referencing rules before changing any group.

### 8.2. NAT and Traffic Paths

Traffic may be matched on pre-NAT or post-NAT addresses depending on vendor and policy type. When tracing flows, capture **logical flow → NAT mapping → policy rule → actual endpoint** so application owners can verify their true path.

For VPN/SD-WAN, inspect tunnel selectors, routes, DNS, and user-identity-bound policies. A rule may only take effect when a specific VPN or tunnel is active.

### 8.3. Cloud and Firewall Semantics

- Ordered firewalls may evaluate first-match; higher-priority rules shadow lower ones.
- Allow-aggregating cloud security groups lack rule ordering; never run ordered shadow detection blindly against them.
- Cloud network ACLs can be stateless, evaluating ingress and egress independently by rule priority.
- Kubernetes NetworkPolicy semantics depend on selectors, ingress/egress directions, and CNI plugins; do not assume explicit deny rules exist in every engine.
- WAF rules involve priorities, overrides, exceptions, and monitor/block actions per service; parse exact execution logic.

**Duplicate or shadowed analysis is only valid when the tool models the platform's exact execution semantics.** Simple string matching on source/destination does not justify retiring rules.

## 9. Evidence-Based Ownership Assignment

This step is usually harder than exporting configurations. Avoid guessing owners from hostnames or the last git committer.

### 9.1. Hierarchy of Evidence Sources

Combine sources in priority order:

1. **Service catalog / application inventory:** which service initiates or receives the flow, and who owns that capability?
2. **CMDB / asset inventory:** source/destination assets, roles, operating teams, ownership history.
3. **Change requests and approvals:** who requested the rule, for what purpose, and for how long?
4. **IaC and deployment pipelines:** module/project generating the rule, repository maintainers, policy-owning teams.
5. **Flow diagrams and segmentation architecture:** approved system relationships and dependencies.
6. **Logs and traffic analysis:** observed sources and destinations using the rule over a bounded window.
7. **Authoritative confirmation:** service owner or security policy owner attesting purpose and retention justification.

**Traffic hits (hit counts) do not prove ownership.** Traffic from team B hitting a rule does not mean team B requested or is authorized to own it, especially if the rule is overly broad or passing unintended flows.

### 9.2. Outreach and Attestation Process

- Generate candidate rule lists per service from mappings and evidence.
- Send concise summaries containing only necessary context: source/destination/service, purpose, ticket, last hit, risk, and expiration.
- Ask the owner to choose **KEEP / NARROW / RETIRE / INVESTIGATE**, providing justification and any test requirements.
- Record the attesting person, role, timestamp, comments, confirmed scope, and evidence links.
- For multi-owner rules, record all impacted parties and **one accountable decision-maker**, or plan to split the rule into cleaner single-owner grants.

Never treat “email sent” or “no response” as implicit confirmation. On timeout, escalate through service management or infrastructure owners per policy.

### 9.3. Handling Unclear Ownership

Distinguish statuses clearly:

| Status | Meaning | Action |
|---|---|---|
| VERIFIED | Owner confirmed with recent evidence | Enter periodic review cycle |
| PENDING_CONFIRMATION | Candidate identified but not yet attested by accountable party | Assign task and deadline |
| UNKNOWN | No reliable basis to assign an owner | Investigate CMDB/tickets/flows; escalate |
| DISPUTED | Multiple teams disagree on accountability | Hold resolution decision with appropriate authority |
| ORPHANED | Former owner no longer exists or service retired | Verify real usage, assess risk, plan retirement |
| EXEMPT_BASELINE | Platform protective rule owned by policy team | Review under baseline governance; do not force an app owner |

**An UNKNOWN rule does not mean immediate deletion is safe.** Before altering it, assess impact on apps, backup paths, scheduled jobs, and low-frequency services. Conversely, UNKNOWN is no excuse to keep it forever; assign an investigator, deadline, and interim risk mitigations.

## 10. RACI for the Rule Lifecycle

This sample RACI is illustrative; R = Responsible, A = Accountable, C = Consulted, I = Informed. Each row should have **one clear A**.

| Activity | Application Owner | Network Security | Firewall/Cloud Operator | Security Governance |
|---|---|---|---|---|
| Confirm business flow need | A/R | C | C | I |
| Evaluate rule alignment with policy | C | A/R | C | I |
| Implement approved rule | I | C | A/R | I |
| Maintain technical inventory and logs | C | A | R | I |
| Attest continuing validity | A/R | C | I | C |
| Propose narrowing/retiring rule | A/R for app need | A for policy/risk | R for execution | C |
| Accept risk exception | C or A if delegated | C | I | A per charter |
| Audit process and metrics | I | R | C | A |

Complex organizations may split service owner, business risk owner, and approver further. What matters is preventing one individual from requesting, assessing, approving, and modifying high-privilege rules where segregation of duties applies.

## 11. Risk-Based Review Prioritization

Not all rules carry equal risk. Prioritize using risk signals rather than raw port numbers alone:

| Signal | Example | Governance Implication |
|---|---|---|
| Overbroad source | `0.0.0.0/0` or `::/0` to management interfaces | May expose management surface to untrusted networks |
| Overbroad destination | Large subnet or continuously growing group | Access extends beyond initial application |
| Overbroad service | `ANY`, large port ranges lacking justification | Expands attack surface and lateral movement |
| Cross trust boundary | Guest → internal, partner → production, Internet → admin | Demands stricter owner/approval and segmentation testing |
| High-privilege protocol | SSH, RDP, WinRM, BMC, or admin APIs | System tampering or privilege takeover risk |
| Missing owner/ticket | Unclear who justifies existence | Cannot make accountable lifecycle decisions |
| Expired exception | Temporary rule still enabled past deadline | Temporary grant turned permanent |
| Missing/inconsistent logging | High-privilege rule lacks required logs | Hampers detection and forensics |
| Zero hits in observation window | Potentially obsolete | Needs investigation; never auto-delete |
| Shared object membership drift | Multiple rules widen silently at once | Potentially affects multiple application owners |
| Policy drift | Differs from IaC/central manager or HA peer | Enforced state deviates from approval |

A sample three-tier ranking:

- **Priority 1:** management access from untrusted sources, broad expired temporary rules, ownerless rules on sensitive boundaries, or suspected control bypasses.
- **Priority 2:** broad rules with owners, missing evidence, long-idle rules needing verification, or object-group expansions.
- **Priority 3:** low-risk, owner-attested rules on normal review cadences.

Actual tiers depend on data classification, architecture, threat models, and organizational standards. Never treat this sample as a rigid compliance score or equate `UNKNOWN` with a proven exploitable vulnerability.

## 12. Hit Counts, Stale Rules, and Shadowed Rules

### 12.1. Hit Counts Are Useful but Limited

Hit counters or logs indicate how many packets/sessions matched a rule under platform-measured conditions. They **do not prove a rule should stay**, nor does zero prove it is obsolete.

A rule can show zero hits because:

- Newly deployed or active only during failover/DR.
- Used solely by month-end, quarter-end, or seasonal batch jobs.
- Appliance rebooted or counters reset.
- Traffic traverses another HA node/path and snapshots did not aggregate across the cluster.
- Fast-path/offload/telemetry sampling caused counters to underreport sessions.
- Shadowed by an earlier rule or not yet pushed to live devices.
- Measurement missed IPv6 or secondary interfaces.

Therefore, every hit metric should record **window_start, window_end, data_source, node_scope, counter_reset, and completeness**—never just an integer `last_used = 0`.

### 12.2. Stale, Shadowed, and Duplicate Rules

- **Stale:** business need no longer exists or retirement is confirmed—not merely zero hits.
- **Shadowed:** in ordered policy, an upper rule matches all or part of the lower rule's traffic under the same context, preventing the lower rule from taking effect as intended.
- **Duplicate:** multiple rules with equivalent or heavily overlapping matches; never delete blindly as they may differ in zone, logging, schedule, order, or policy package.
- **Overly permissive:** grants broader access than required, even if hit daily.
- **Expired exception:** temporary exception past its deadline yet still enabled or lacking renewal approval.

Convert automated findings into **evidence-backed review candidates**; deletion or narrowing decisions must consider runtime semantics, dependent apps, and test plans.

## 13. Inventory and Attestation Cycle

A full cycle can follow this flow:

~~~mermaid
flowchart TD
    A["Collect snapshot of enforced rules"] --> B["Normalize and reconcile against source of truth"]
    B --> C["Map rules to flows, services, owners"]
    C --> D{"Owner and purpose verified?"}
    D -->|"No"| E["Investigate / time-bounded escalation"]
    E --> C
    D -->|"Yes"| F["Review risk, logs, hits, expiry"]
    F --> G{"Decision"}
    G -->|"KEEP"| H["Confirm owner and next review date"]
    G -->|"NARROW / REPLACE"| I["Create approved change"]
    G -->|"RETIRE"| I
    G -->|"INVESTIGATE"| E
    I --> J["Assess dependencies, staging, and rollback"]
    J --> K["Implement and retest"]
    K --> L["Update inventory + evidence"]
    H --> L
    L --> M["Monitor drift / upcoming review due"]
    M --> A
~~~

Run on **two cadences**:

1. **Continuous/event-driven:** rule additions, edits, removals, owner tag updates, CMDB team transfers, or ticket expirations trigger inventory updates.
2. **Periodic attestation:** service owners and policy owners review on a risk-based schedule.

Example cadences might be 30–90 days for sensitive admin/exception rules and 180 days for stable business rules. These are **illustrative scheduling examples**, not universal standards; adapt to internal policy, churn rate, and exposure.

### 13.1. Four Standardized Decisions

| Decision | Conditions | Next Step |
|---|---|---|
| KEEP | Rule still required, minimal scope, valid owner and approval | Record attestation and next review date |
| NARROW | Need persists, yet source/destination/service is overly broad | Design narrower rule, test application |
| REPLACE | Better path or control supersedes old rule | Deploy replacement, verify, then retire old rule |
| RETIRE | Owner confirms no longer needed and impact assessment passes | Change control, planned disable/remove, and retest |
| INVESTIGATE | Incomplete data or conflicting evidence | Assign owner to investigate with deadline and escalation |

Never use `KEEP` to paper over a non-responsive owner. Use `UNKNOWN/PENDING` with dedicated escalation timelines.

## 14. Managing Exceptions and Time-Bound Rules

Emergency incident rules, partner links, migrations, or pentest openings require **time-bound exceptions**.

A complete record should include:

- Requester, service owner group, and risk acceptor.
- Rule ID and minimal source/destination/protocol scope.
- Reason, affected systems, incident/change ticket.
- Start date, **expiration date**, re-evaluation date, and revocation criteria.
- Compensating controls: MFA/VPN, logging, monitoring, IP/port/time limits.
- Removal plan, implementer, test method, and rollback.

If a platform supports native auto-expiry, pair it with advance notifications and compatibility checks so a rule does not silently cut off an active critical migration. At expiration, generate tasks and alert owners—**never auto-renew indefinitely** merely because it was once approved.

An expired rule still passing traffic requires prompt action: either the need was never migrated to a formal baseline rule, or unapproved flows persist. Both need assessment rather than blind deletion in production.

## 15. Sample Inventory Table and Review Session

Suppose an organization holds the following illustrative rules. Names and IPs are simulated and do not reflect any real environment.

| Rule ID | Flow / Action | Owner | Reason | Status | Disposition |
|---|---|---|---|---|---|
| NET-101 | APP → PAYMENT TCP/443 ALLOW | Payments Team | Approved business API | VERIFIED, active | KEEP |
| NET-102 | BASTION → SWITCH TCP/22 ALLOW | Network Operations | Device administration | VERIFIED | KEEP, risk-based review |
| NET-103 | GUEST → MGMT ANY DENY | Network Security | Segmentation baseline | EXEMPT_BASELINE | Keep and policy-test |
| NET-104 | PARTNER → DB TCP/5432 ALLOW | Unconfirmed | Old comment: migration | UNKNOWN, expired ticket | Urgent INVESTIGATE |
| NET-105 | USER → APP ANY ALLOW | App A Team | App connectivity | VERIFIED but too broad | NARROW to exact ports |
| NET-106 | BATCH → REPORT TCP/443 ALLOW | Data Team | Quarterly job | Zero hits in 60 days | INVESTIGATE; do not assume stale |

### 15.1. Evidence-Based Decision Making

**NET-104:** Deletion cannot yet be declared safe because unknown jobs might rely on it. Trace the original change, query the DB owner, check long-window flow logs, and ask partner/business teams. Once confirmed dead and approved, open a change to disable and monitor before removal.

**NET-105:** Owner confirms only TCP/443 from two specific workloads is required. Build the narrowed rule, verify valid traffic, then remove the old `ANY` rule via a rollback-ready change. Avoid editing shared object groups without checking all referencing rules.

**NET-106:** Zero hits do not prove disuse because the job runs quarterly. Inspect job schedules, prior-quarter logs, and owner confirmation; adjust the observation window to match business cycles.

**NET-103:** Protective baseline DENY rules belong to the security policy owner—never force random app teams to adopt them. Run negative access tests from the guest VLAN to prove the block works as designed.

## 16. Offline Practice: Reconciling a Sample Inventory File

To validate inventory logic, the CSV below can be built **manually in a lab**. It is not an applicable firewall config. Group codes stand in for personal names.

~~~csv
inventory_id,action,source_zone,destination_zone,service,owner,status,expires_at
NET-101,ALLOW,APP,PAYMENT,tcp/443,Payment,VERIFIED,
NET-102,ALLOW,BASTION,MGMT,tcp/22,NetworkOps,VERIFIED,
NET-103,DENY,GUEST,MGMT,any,NetworkSecurity,EXEMPT_BASELINE,
NET-104,ALLOW,PARTNER,DATA,tcp/5432,,UNKNOWN,2026-10-31
NET-105,ALLOW,USER,APP,any,AppA,VERIFIED,
NET-106,ALLOW,BATCH,REPORT,tcp/443,DataTeam,PENDING_CONFIRMATION,
~~~

Check the logic procedurally:

~~~text
FOR each inventory record:
    VERIFY inventory_id is unique in the snapshot
    VERIFY technical rule fields are present

    IF status is UNKNOWN or PENDING_CONFIRMATION:
        OPEN ownership-review task with deadline and escalation

    IF action is ALLOW and source/destination/service is broad:
        REQUEST least-privilege review with documented owner

    IF expires_at exists and expires_at < review_date:
        FLAG expired-exception review

    IF baseline DENY:
        VERIFY policy owner and negative-access test evidence

    NEVER auto-delete rule based solely on these flags
~~~

This is **pseudocode** illustrating review logic. Production automation must handle schemas, date parsing, data sources, permissions, transactions, and approval governance.

A preliminary report on the CSV above might note:

| Finding | Sample Rule | Meaning |
|---|---|---|
| Unconfirmed owner | NET-104, NET-106 | Two records need investigation/attestation |
| Expired exception as of 2026-11-28 | NET-104 | Needs priority evaluation first |
| Overbroad ALLOW rule | NET-105 | Needs proof of minimal service scope |
| Baseline DENY | NET-103 | Control owner is Security; needs deny testing |
| Verified rule with clear purpose | NET-101, NET-102 | Continue periodic review |

Do not conclude NET-104 can be deleted merely because owner is blank or the date expired. Similarly, do not declare NET-105 an exploitable vulnerability solely from `service=any`; check trust boundaries, layered ACLs, and listening services.

## 17. Automating Inventory Sync and Drift Detection

Automation aims to **improve accuracy and change detection speed**, while access decisions remain governed by accountable humans and authorized workflows.

Reference pipeline:

~~~text
Firewall / cloud API / IaC repository
                |
          Read-only collector
                |
       Snapshot + schema validation
                |
       Vendor-specific normalization
                |
       Inventory rule instances
                |
       Join logical flow + CMDB + tickets
                |
       Owner attestation / risk review
                |
       Exceptions, drift alerts, dashboards
                |
       Approved change workflow
                |
       Recheck enforced state
~~~

### 17.1. Recommended Automated Checks

- Flag new ALLOW rules missing an owner or ticket.
- Flag rules whose source/destination/service changed without a matching change record.
- Flag departed owners, renamed teams, or decommissioned applications.
- Flag expired temporary rules, re-enabled rules, and repeatedly renewed exceptions.
- Compare policy parity across HA peers, regions, or production/DR environments where parity is required.
- Highlight object-group member additions, expanded management rights, or added `::/0` sources.
- Reconcile declared IaC against enforced state post-deploy and after manual edits.
- Track missing collection sources, pagination errors, stale snapshots, or unreachable managers.

### 17.2. Keeping Automation Safe

- Collectors run with **read-only service accounts**; store secrets in a vault and rotate per policy.
- Never grant inventory scripts or dashboards write access to modify firewalls during observation steps.
- Audit all owner/status edits; prevent users from assigning ownership to another team without confirmation.
- Distinguish **RECOMMENDED**, **APPROVED**, **DEPLOYED**, and **VERIFIED** states in workflows.
- Avoid inferring ownership from dynamic IPs, object names, or git committers alone.
- Before any revocation, require impact analysis, approval, maintenance windows, and prepared rollback.
- Restrict access to exports because rule inventories disclose segmentation topology, sensitive systems, and partners.

## 18. Change Control When Narrowing or Deleting Rules

Even a business-confirmed RETIRE decision requires technical change control to avoid outages.

### 18.1. Before the Change

1. Confirm the exact rule instance, policy package, environment, and deployed version.
2. Re-read the ticket/approvals and impacted owner sign-offs.
3. Inspect shared object groups, NAT, routing, VPNs, upstream/downstream firewalls, and HA paths.
4. Inspect logs/flows across an adequate window (including periodic batch or DR failover if applicable).
5. Build a **positive/negative flow matrix**: which apps must stay ALLOWED, which out-of-policy flows must DENY.
6. Prepare platform-appropriate backups/rollbacks, on-call responders, and maintenance windows if needed.
7. For sensitive rules, consider staging or canary rollout to limit blast radius.

### 18.2. During the Change

Prefer small, reversible, observable steps. A sample sequence:

1. Add the approved narrower rule.
2. Test legitimate flows through the new rule.
3. Disable the legacy rule during the change window if the platform and policy support disabling.
4. Observe logs and impact against acceptance criteria.
5. Delete the legacy rule after the soak period with confirmation; archive version evidence.

No single sequence suits every firewall: some enforce ordered first-match, while others use shared objects or atomic transactions; follow actual vendor semantics. **Never delete rules automatically on hit count or expiration** without change control and impact review.

### 18.3. After the Change

- Verify live deployed policy and hash/revision, not merely the management tool's success banner.
- Confirm essential applications and ALLOW flows still succeed.
- Run DENY probes to verify removed scope actually blocks unnecessary access.
- Check both IPv4/IPv6, HA peers, VPNs, and related DR environments.
- Record pre/post rule IDs, implementer, ticket, outcomes, and timestamps.
- Update inventory, flow/owner mappings, and review schedules; close the ticket with evidence.

## 19. When Rules Span Multiple Control Layers

An application flow crossing trust boundaries may depend on internal firewalls, cloud SGs, WAFs, DNS policies, and site-to-site VPNs.

Example partner → internal API flow:

~~~mermaid
flowchart LR
    P["Partner network"]
    V["Site-to-site VPN"]
    F["Edge firewall"]
    S["Cloud security group"]
    A["Internal API"]
    D["DNS / identity"]
    P --> V --> F --> S --> A
    A -.-> D
~~~

Service owners confirm **end-to-end need**, while each control owner maintains rules at their layer. When a partner stops using an API, removing a rule at only one firewall leaves leftover permissions across security groups, DNS exceptions, and VPN configs.

Conversely, never bulk-delete blindly. One logical rule may serve multiple workloads or partners; separate relationships before revoking so active consumers stay unaffected.

### 19.1. Connecting to Threat Modeling and Monitoring

- High-boundary flows (Internet, guest, partner, production data) require clear justification and owners.
- For IDS/IPS or WAF flows, govern **exception/bypass owners** separately from network allow owners.
- DNS filtering exceptions can impact many apps; never dump every domain exception onto DNS admins without requester/risk approval.
- During incident investigations, rule → owner → service mappings help SOC contact the right team and verify whether a rule belongs to an approved flow.
- In HA/failover setups, verify backup-path rules so policy owners do not validate only the primary path.

## 20. Reporting and Operational Metrics

Metrics must drive decisions and show **clear denominators**, avoiding flattering percentages that hide inventory gaps.

| Metric | Formula / Definition | How It Is Used |
|---|---|---|
| Inventory coverage | Collected rule instances / expected total in scope | Assesses snapshot completeness |
| Ownership verified rate | In-scope rules with VERIFIED owner / total in scope | Surfaces accountability gaps |
| Purpose/approval coverage | ALLOW rules with valid justification & approval / total ALLOW rules | Measures privilege accountability |
| Attestation on-time | Due rules reviewed on time / total rules due | Tracks review progress |
| Temporary exception overdue | Expired exceptions still active | Sets remediation priority |
| Orphan rule backlog | UNKNOWN/ORPHANED rules past investigation SLA | Highlights backlog needing escalation |
| High-risk broad rule count | Broad-scope rules in sensitive zones, with criteria | Tracks attack-surface reduction |
| Change drift rate | Rules diverging from SoT post-deploy / total reconciled rules | Evaluates change control |
| Retest completion | Changes with positive/negative tests / total testable changes | Proves technical verification |

If scope is incomplete or snapshots are stale, display **data freshness and coverage** right beside KPIs. Never report 100% verified ownership when only a fraction of devices were inventoried.

### 20.1. Dashboards and Cadence

An effective dashboard displays rule totals by platform/zone, ownership status, risk tier, review deadlines, overdue temporary rules, records lacking evidence, recent changes, and accountable teams. Dashboards must drill down to the **original rule ID**, owner, and ticket—not stop at summary charts.

Schedule reviews by risk tier with reminders and escalations; in large organizations, group work items by **team/service** so owners review with full context rather than receiving thousands of fragmented rule rows.

## 21. Common Inventory Pitfalls and Fixes

| Scenario | Misconclusion Risk | Resolution |
|---|---|---|
| Rule named after a departed employee | Wrong owner or nobody claims it | Check service catalog and tickets; mark ORPHANED for investigation |
| Multiple apps share one broad rule | One owner attests on behalf of all | Map multiple flows/owners; plan rule split |
| Rule shows zero hits for 90 days | Accidentally deleting quarterly jobs or DR | Extend window, consult owner, check HA/backup path logs |
| IaC rule missing from live devices | Falsely reporting protection/access exists | Separate declared vs. enforced; inspect deployment pipeline |
| Live rule absent from IaC | Missing manual out-of-band edits | File drift finding and check change logs |
| Object group membership changed | Privilege widens while rule ID stays fixed | Track membership diffs and list all referencing rules |
| Firewall fails over to peer | Hit counts and order differ from prior cycle | Collect from all nodes; account for config and counter resets |
| NAT masks service addresses | Cannot map to app owner | Trace NAT mappings to actual end-to-end flows |
| Cloud NACLs/SGs analyzed as ordered firewalls | False shadowed or duplicate flags | Use platform-semantic parsers/engines |
| Spreadsheet reviews never synced to SoT | Dashboard diverges from reality | Tie attestations to inventory IDs with audited sync |
| Owner “confirms” via silence | Need remains unproven | Mark PENDING, set deadlines and escalations |
| Automation auto-deletes expired rules | Causes outages for dependent services | Require approvals, tests, rollback, and post-change verification |

## 22. Sample Monthly Operational Cadence

A hypothetical monthly schedule for a Network Security team managing multiple appliances:

- **Week 1 – Collection:** pull firewall/cloud snapshots, reconcile against IaC, CMDB, and tickets; confirm coverage before analyzing.
- **Week 2 – Triage:** check owners, purposes, expirations, and object changes; prioritize broad rules, overdue exceptions, and management paths.
- **Week 3 – Attestation:** distribute per-service/team lists, collect evidence-backed decisions; escalate non-responses.
- **Week 4 – Remediation and retest:** execute changes for NARROW/RETIRE/REPLACE, run bounded tests, update inventory.
- **Continuous throughout month:** new or modified rules require an owner at request time; drift and expiration alerts follow dedicated SLAs.

This cadence is illustrative. High-churn or sensitive flows require continuous monitoring or tighter cycles. Scheduled reviews never replace immediate checks during urgent alerts or suspected unauthorized access.

## 23. Per-Rule Review Checklist

For each rule receiving a KEEP, NARROW, or RETIRE decision, reviewers should confirm:

- [ ] Exact rule instance, device/tenant, policy, and active snapshot are identified.
- [ ] Source/destination, zone, service, action, NAT, IPv4/IPv6, and object groups are understood.
- [ ] Logical flow or baseline control is clearly documented.
- [ ] Service owner or control team is verified and reachable.
- [ ] Business justification, ticket/approval, and active exception (if applicable) exist.
- [ ] Log/hit evidence records exact scope and observation window.
- [ ] Overbroad scope, overlapping rules, shared objects, and backup paths were checked.
- [ ] Decision, attesting party, review date, and next review date are recorded.
- [ ] If modification is needed, change plan, impact analysis, rollback, and tests exist.
- [ ] Post-change enforced state, positive/negative flows, and inventory updates are verified.

## 24. Practice Scenarios

### Scenario 1 – Firewall Policy Has 700 Rules, 15% Missing Owners

Infrastructure wants to assign all ownerless rules to the last person who edited them to hit a KPI target.

**Analysis:** the last editor is rarely the business need owner. Doing so fabricates “100%” metrics without real accountability. Classify by app, asset, change history, and rationale; keep unverified entries as PENDING/UNKNOWN and assign investigators with deadlines.

### Scenario 2 – Partner Rule Still Shows Traffic After Contract Ended

A rule permitting a partner network to an API still records daily hits. The business owner confirms the contract ended two months ago.

**Analysis:** hit counts prove traffic flows, **not that traffic is authorized**. Investigate source and users, assess risk, consider emergency isolation if anomalies exist, revoke access via monitored change, and archive evidence.

### Scenario 3 – Cloud Security Group Shared by Three Apps

One cloud security group holds allow rules serving three apps. When one app retires, the team wants to delete the entire group.

**Analysis:** the group is a shared object, so deleting it breaks the two remaining apps. Separate logical flows, owners, and members; revoke access only for the retired app after impact assessment.

### Scenario 4 – Dormant Rules at a DR Site

A DR firewall holds lightly used policies with many zero-hit rules. Following a datacenter outage, workloads fail over to DR and depend on those rules.

**Analysis:** zero hits during normal operations do not prove rules are redundant. Verify DR use cases, authorized flow sets, run approved failover tests, and review on the DR cadence.

### Scenario 5 – Rule Has an Owner, Yet Lacks Approval

A technical owner confirms a rule is needed for the app, yet it opens Internet access to an admin API without current risk approval.

**Analysis:** an owner confirming technical need **does not replace** risk acceptance or security standards. Re-architect access via VPN/bastion/identity-aware proxy where appropriate and obtain formal governance approval.

## 25. Self-Check Questions

1. Why is the last person who committed or configured a rule not automatically its business owner?
2. Which team should own a DENY rule protecting the management subnet, and what evidence validates it?
3. Why are zero hits over 90 days insufficient to conclude a rule is unnecessary?
4. Which metadata fields help relocate the exact rule after rule ordering shifts?
5. When an object group gains new members while the rule ID stays unchanged, what inventory control catches the expanded privilege?
6. How should ownership be represented for a logical flow traversing a firewall, a VPN, and a cloud SG?
7. How must an expired temporary rule that still sees live traffic be handled?
8. Why can the same shadowed-rule algorithm not apply blindly to both ordered firewalls and cloud security groups?
9. Which tests are needed after splitting an `ANY` rule into least-privilege entries?
10. A dashboard reports 100% of rules have owners, yet only 60% of devices were collected: is the inventory program complete?

**Key takeaway:** owner-based rule inventory is a **continuous access-governance process**. Every permission should trace to a business need or baseline, an accountable owner, approval evidence, live enforcement state, and a review schedule. Only with complete scope coverage, evidence-backed ownership, and controlled testing can an organization safely retire excess access while protecting reliable network operations.
