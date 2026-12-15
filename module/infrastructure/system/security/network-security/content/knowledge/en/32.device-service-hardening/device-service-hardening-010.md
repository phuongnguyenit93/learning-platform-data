# Change Control on Routers and Firewalls

An enterprise needs to open connectivity from an application in an application VLAN to a database in the data zone. A network engineer receives a request to “let the API reach the database” and adds a rule **allowing the entire application VLAN to the whole database subnet** to resolve it quickly. Connectivity starts working and the ticket is closed. A few days later, security finds a host in the application VLAN scanning ports and reaching unrelated database management services. The new rule met the business request while simultaneously opening an **unauthorized lateral-movement path**.

Another case: an engineer changes the preferred route on an edge router to shift traffic to a new ISP. Once applied, the management SSH path traversing that same router also shifts, severing the engineer's session; critical services blackhole, yet no management channel remains to roll back. **A syntactically valid change can still break security or availability**.

**Change control on routers and firewalls** is the process governing the full lifecycle of a configuration change: **proposal → risk/dependency analysis → approval → preparation and backup → verification → controlled deployment → live testing → rollback if needed → evidence retention and review**. Not every change requires equally heavy bureaucracy, yet every change capable of affecting production must have commensurate **accountable owners, purpose, scope, success criteria, and recovery plans**.

This lesson belongs to the **Network Device and Service Hardening** chapter in the **SECURITY_NETWORK_SECURITY** module. Its content ties directly to network segmentation, firewalls, routing, VPNs, IDS/IPS, DNS, network access control, zero trust, cloud networking, monitoring, and incident response.

> **Overarching principle:** A change does not succeed simply because the device accepts the command or the application returns HTTP 200. It passes only when **flows that must work still work, paths that must stay blocked stay blocked, actual state matches design, and results can be proven or rolled back**.

## 1. Learning Objectives

After this lesson, you can:

1. Classify **standard/normal/emergency changes**, assessing impact and approval requirements by risk.
2. Distinguish **intended configuration, running configuration, committed configuration, effective policy, and forwarding behavior**.
3. Draft a **change request** specifying source, destination, application/protocol, identity/zone, owner, window, risk, and expected results.
4. Perform pre-change risk analysis across **ACLs/security policies, NAT, routes, BGP, OSPF, VPNs, HA, IPv4/IPv6, and the management plane**.
5. Apply **least privilege, separation of duties, MFA, RBAC, version control, peer review, config backups, and integrity/audit logs**.
6. Design a **pre-change baseline, canary, positive/negative test matrix, and rollback triggers**.
7. Explain vendor differences and limits around **commit-confirmed, candidate configurations, staging/commit, HA sync, and automation pipelines**.
8. Run **emergency changes** without turning emergency exceptions into permanent backdoors.
9. Detect **policy drift, shadowed/overlapping rules, route asymmetry, NAT mismatches, lost management paths, and service dependencies**.
10. Write an auditable playbook including timeline, owners, verification evidence, and post-change improvements.

## 2. Why Is a Router/Firewall Change a Security Boundary?

A router determines where traffic goes, preferred paths, NAT points, which networks are advertised, or which paths carry infrastructure management. A firewall governs communication between trust zones, yet **policy rules, object groups, NAT, zones, session state, and routing** jointly dictate real behavior.

~~~mermaid
flowchart LR
    U["User / workload zone"] --> FW["Firewall + NAT + state"]
    FW --> R["Router / routing decision"]
    R --> D["Application / data zone"]
    ADM["Management / control plane"] -.->|"Policy & route updates"| FW
    ADM -.-> R
    AUD["Change approval, versioning & audit"] -.-> ADM
    TEST["Traffic verification"] -.-> FW
    TEST -.-> R
~~~

**Different layers can veto or permit a flow.** A firewall allowing TCP/5432 does not mean the DB is reachable if routing is wrong, the service is down, or TLS/DB authorization fails. Conversely, network connectivity succeeding does not prove per-user or per-object database permissions are right.

### 2.1. Two Sometimes-Conflicting Goals

| Goal | Example | Risk of Optimizing One-Sidedly |
|---|---|---|
| **Confidentiality / Integrity** | Permit only API→DB TCP/5432 | Overly narrow denies break services |
| **Availability / Resilience** | Shift traffic to a healthy uplink | Overly broad routes/ACLs expose management/data zones |
| **Least privilege** | Restrict to one service identity or host | Legacy/DNS/NAT setups complicate mapping |
| **Change velocity** | Deploy configs rapidly | Skips peer review, tests, and backups |
| **Forensic integrity** | Retain logs/config diffs for investigations | Debugging/copying sensitive data beyond need |

**A good change** is engineered to satisfy the business requirement while preserving security invariants and keeping rescue options intact.

### 2.2. What Actually Changes?

It is never just `permit/deny` lines. Configuration objects affecting security boundaries include:

- **Firewall rules/ACLs:** sources/destinations, services, applications, users, zones, actions, logging.
- **Network objects:** address groups, FQDN objects, dynamic tags, port groups.
- **NAT/PAT:** source NAT, destination NAT, port translation, policy NAT, exemptions.
- **Routing:** static routes, default routes, PBR, VRFs, OSPF/BGP neighbors, filters, route redistribution.
- **VPN/remote access:** IPsec parameters, crypto identities, routing selectors, split/full tunnels.
- **HA/clustering:** active/standby roles, sync, session failover, routing advertisements.
- **Management plane:** admin accounts, TACACS+/RADIUS, MFA, SSH/API access, SNMP, syslog, NTP, backups.
- **Cloud equivalents:** virtual firewalls, cloud route tables, security groups, NACLs, transit gateways, VPC peering.
- **Policy automation:** IaC templates, GitOps controllers, secret/config stores, and API roles.

**One object-group edit can alter dozens of rules** even if a ticket says “update one address”. Reviews must inspect **references and effective scope**, not merely edited line counts.

## 3. Distinguishing Configuration States and Paths

| State | Meaning | Does Not Guarantee |
|---|---|---|
| **Desired state** | Designed config/path approved by owners | Actually deployed or matching all devices |
| **Candidate configuration** | Staged pending edits on certain platforms | Currently active; may still fail commit |
| **Running/effective config** | Config active on the device per platform rules | Real traffic matches the intended rule |
| **Saved/startup config** | Config loaded on reboot per platform | Matches current running config |
| **Control-plane state** | Routing neighbors, RIB, policy distribution, cluster sync | Installed accurately into FIB/hardware |
| **Data-plane state** | Forwarding tables/hardware ACLs, conntrack/session state | Correct app/tenant authorization |
| **Observed traffic** | Packets/flows/logs at one vantage point | All flows or all network paths match |

**On stateful firewalls**, connections created before a new rule deploys may persist in the session table. Thus, a **new effective policy** does not necessarily terminate all **open sessions** identically across vendors.

### 3.1. The “Command Succeeded” Trap

A platform CLI/API returning **success** may confirm only that the config was:

1. Parsed and accepted by the management service.
2. Committed to candidate/running config.
3. Synced to some nodes.
4. Not necessarily applied across all data-plane devices or gateways.

Verify **applied version, rule hits/verdicts, routes/FIB, HA sync, and test traffic**.

### 3.2. A Change Is Never Just One Command

~~~text
Change request:
  Allow Orders API zone to DB TCP/5432

Dependencies:
  DNS resolution → Service/host IP
  Source/Destination addresses after NAT
  Router/VRF routes in both directions
  Firewall zone/rule/order/object groups
  TLS/DB user authorization
  Logging, HA, monitoring, backups

Acceptance:
  Permitted source connects to DB cleanly
  Unapproved source is blocked by policy
  Monitoring and management paths remain intact
  Rollback has been verified
~~~

## 4. Change Classification and Risk Assessment

Organizations commonly use three change classes, though **exact names and workflows depend on internal ITSM and policy**:

| Type | Characteristics | Minimum Controls |
|---|---|---|
| **Standard change** | Repeatable, low risk, pre-approved template/playbook | Versioned scripts, validation, and audit logs |
| **Normal change** | Novel or medium/high risk, scheduled | Technical/security review, change window, tests, rollback |
| **Emergency change** | Rapid action required to contain severe incident | Delegated authority, narrow scope, rationale logged, retroactive review and expiry |

**Emergency does not mean exempt from auditing.** If executed ahead of the change board, it still requires a decision record, authorized approver, recorded config, and post-event review.

### 4.1. Suggested Risk Dimensions

| Axis | Questions |
|---|---|
| **Exposure** | Does it open Internet→management/DB or cross a trust boundary? |
| **Blast radius** | One host, subnet, region, tenant, entire datacenter, or full control plane? |
| **Availability** | Does it touch default routes, BGP neighbors, DNS/IdP/monitoring flows? |
| **Complexity** | Are NAT + routing + stateful policy + HA changing together? |
| **Rollbackability** | Are OOB access, versioned configs, commit-confirmed, or tested reverts ready? |
| **Observability** | Are logs, hit counters, or flow probes available on both sides? |
| **Timing** | Peak traffic, change freeze, concurrent rollouts, ongoing incident? |
| **Sensitivity** | Customer data, production secrets, OT/safety-critical workloads? |

Never assign low risk just because a change is “one line”: `0.0.0.0/0`, default routes, or management-plane ACLs can carry a **larger blast radius than hundreds of narrow rules**.

### 4.2. Decision Rules

Higher risk must trigger **higher approvals, deeper testing, narrower rollouts, tighter monitoring, and stronger rollback guarantees**. If OOB/recovery paths are missing or critical flows remain unmapped, **halt the change** until risks are mitigated, barring emergencies under delegated authority.

## 5. Roles and Responsibilities Across Stakeholders

| Role | Duties | Principle |
|---|---|---|
| **Requester / app owner** | State purpose, exact flows, business acceptance | Never request generic allow-all rules |
| **Network architect** | Analyze topology, routing, NAT, HA, and interdependencies | Think end-to-end |
| **Firewall/security engineer** | Review least privilege, trust boundaries, logging, and abuse cases | Look beyond mere connectivity |
| **Implementer** | Apply approved config, record versions and timestamps | Do not widen scope unilaterally |
| **Independent reviewer** | Inspect change plan/diffs, security invariants, tests/rollback | Four-eyes check when needed |
| **SRE/NOC** | Monitor SLOs, packet loss, routing convergence, failovers | Know health and blast radius |
| **SOC / IAM** | Audit trails, accounts, policy drift, emergency access | Verify changes were authorized |
| **Change approver / IC** | Decide based on risk or emergency conditions | Accountability and documented sign-off |
| **Evidence/audit owner** | Retain configs/diffs/hashes/logs per policy | Never expose secrets |

In small teams one person may hold multiple duties, yet **prevent the author of a high-risk change from self-approving, self-deploying, and self-certifying PASS** without proportionate independent checks.

### 5.1. RACI and Stop Gates

Example:

~~~text
Change: route + firewall policy for production DB
Requester:  App owner
Responsible: Network + Firewall engineers
Accountable: Change authority / incident commander if emergency
Consulted: SRE, DB owner, Security
Informed: SOC, NOC, affected users/stakeholders

STOP:
  - Missing proper authority and approvals
  - Missing feasible rollback/management access
  - Missing reliable source/destination/route diagram
  - Security negative or business positive tests undesigned
  - Config diff contains unexplained out-of-scope edits
~~~

No single universal RACI fits every company; the objective is **leaving no gaps in accountability**.

## 6. Change Request Form: Only Decision-Grade Data

~~~yaml
# PSEUDO-CHANGE-REQUEST: design illustration, NOT a deploy schema for firewalls/routers.
changeId: "NET-CHG-EXAMPLE-010"
environment: production
requester: orders-app-owner
businessReason: "Orders API needs PostgreSQL access"
requestedFlow:
  sourceZone: application
  sourcePrincipalOrAsset: orders-api-workloads
  destinationZone: data
  destinationAsset: orders-db
  protocol: TCP
  destinationPort: 5432
  direction: application-to-data
  duration: "per-approved-business-need"
trustBoundaryCrossed: true
assumptions:
  - "App and DB assets are registered in inventory"
  - "NAT/SNAT and return routes have been reviewed"
changeType: normal
riskLevel: high
approvers:
  - network-owner
  - security-owner
  - database-owner
implementation:
  platform: "vendor-specific; supply actual plan separately"
  changeWindow: "scheduled-and-approved"
  configVersionBefore: "recorded"
  configVersionAfter: "candidate-reviewed"
  rollbackArtifact: "encrypted-verified-config-backup"
  outOfBandAccess: "validated"
acceptance:
  positiveControl: "Orders API reaches DB via approved path"
  negativeControl: "Non-entitled source is denied by intended enforcement point"
  securityInvariants:
    - "No Internet ingress to DB"
    - "No unapproved management plane exposure"
  monitoring:
    - "App error rate and DB connection success"
    - "Route/HA health"
    - "Firewall rule hit and deny logs"
postChange:
  temporaryExceptionExpiry: "not-applicable"
  evidenceOwner: network-operations
  peerReview: required
~~~

**Example illustrates requirements only.** Real devices differ in NAT/policy evaluation order and syntax; never copy this YAML into production rules. Schedules and approvers must be populated in your real change-management system.

## 7. Pre-Change Baseline: What to Know Before Touching Configs

A useful baseline goes beyond config files. It captures **path and application flow states**, because reverting config lines does not immediately restore all **sessions, routing adjacencies, or HA states**.

### 7.1. Pre-Change Inventory

| Category | Required Evidence | Why |
|---|---|---|
| **Device & topology** | Device ID, firmware/software, serial (restricted), zones, VRFs, HA pair, upstream/downstream | Avoid touching the wrong device or tenant |
| **Config version** | Running/candidate/startup state, commit ID, policy package, object refs | Enable accurate diffing |
| **Management path** | OOB console/mgmt network, AAA dependencies, break-glass status | Avoid locking out recovery access |
| **Routing** | RIB/FIB, default route, BGP/OSPF neighbors, route filters, PBR | Know paths prior to change |
| **Firewall/NAT** | Effective rules/order, zones, object groups, SNAT/DNAT, session tables | Spot shadowing and asymmetric state |
| **Service health** | Request success, p95/p99 latency, DB connections, DNS/IdP/monitoring | Distinguish pre-existing faults from change impact |
| **HA health** | Active node, sync version, failover state, session synchronization | Avoid deploying into an unstable cluster |
| **Capacity** | Interfaces, CPU, memory, session table, route scale, drops | Predict load during failover |
| **Logs & clocks** | Syslog/SIEM reachability, audit ID, NTP/time, sampling/drop caveats | Reconstruct trustworthy timelines |
| **Recovery** | Verified backup, rollback owner, console/OOB, recovery deadline | Ensure recovery when in-band connectivity fails |

### 7.2. Backups Must Be Restorable, Not Merely Present

When exporting configuration backups:

1. Capture the **right version and exact device/cluster**; record timestamp/config commit ID.
2. Store files in an **encrypted, RBAC-restricted** repository with integrity digests and version history.
3. Never embed plaintext shared secrets, passwords, private keys, or VPN PSKs in tickets or chat.
4. Know whether the backup includes **certificates/keys, external objects, dynamic feeds, and policy packages** needed to restore.
5. Test **restore procedures in lab/staging or approved maintenance**, avoiding discovering firmware incompatibilities mid-outage.
6. Understand the difference between **config rollback** and **state rollback** (NAT sessions, BGP convergence, HA sync).
7. Keep a management channel **independent of the exact route/ACL being modified**.

**Secret-bearing backups are sensitive assets**: a full firewall config backup can reveal topology, peer identities, endpoints, admin access, and secrets.

### 7.3. Positive and Negative Baselines

~~~text
Before change (T-before):
  P1: Orders API → DB TCP/5432          DENY because rule not yet open
  P2: Orders API → DNS resolver UDP/TCP53 ALLOW
  P3: Monitoring → router/syslog endpoint ALLOW
  N1: Guest subnet → DB TCP/5432         DENY
  N2: Internet → DB TCP/5432             DENY
  N3: User subnet → management SSH       DENY

After change (T-after):
  P1: Orders API → DB TCP/5432           ALLOW
  P2/P3: Still ALLOW
  N1/N2/N3: Still DENY
~~~

A **DENY** result must have evidence at the **intended enforcement point** or a reliable control; timing out against a dead database does not prove the firewall blocked it.

## 8. Governing the Management Plane and Change Privileges

If any account able to use firewall/router SSH or APIs can edit rules or default routes, the **management plane** becomes an exceptionally sensitive target. Hardening extends beyond data-plane policy.

### 8.1. Required Controls

- **MFA/phishing-resistant authentication** and individual identities for interactive administration where supported.
- **Centralized AAA** (RADIUS/TACACS+/IdP/PAM as appropriate) with RBAC/command authorization on devices or management gateways.
- Restrict management networks, OOB, bastions, host allowlists, and VPN/ZTNA by identity.
- Disable/restrict unencrypted admin protocols; prefer secure SSH/HTTPS; manage TLS certificates and host keys.
- Scope API/service accounts and use **short-lived scoped credentials** where available.
- Audit every commit, login, privilege escalation, and policy change; sync clocks and protect syslog against tampering/deletion.
- Secure backup/config repos, CI credentials, SSH keys, cloud role credentials, and signing keys.
- Review orphaned accounts, vendor maintenance access, shared admin accounts, and break-glass readiness.

### 8.2. Do Not Let Break-Glass Become a Permanent Bypass

An emergency admin account may need **independence from a failing IdP/VPN**, yet must:

- Have a clear owner, scope, and usage justification.
- Be stored/protected per secrets policy with auditing and checkout controls.
- Be used only during approved incidents/drills; rotate/reseal after use.
- Undergo periodic checks confirming **the rescue path works** without exposing the management plane to the Internet.
- Never serve as a daily account to bypass MFA or peer review.

### 8.3. Separating Implementation and Approval Privileges

For high-risk changes, one engineer should not be able to **edit Git policy, self-approve, trigger deployment, and wipe audit logs** undetected. Enforce branch protections, signed/audited commits where available, independent change approvers, and scoped automation permissions.

**Separation of duties does not mandate two separate appliances**, yet the system must prove approvers and implementers are governed by policy, especially for emergency exceptions.

## 9. Peer Review: Inspect Semantics, Not Just Syntax

A config diff might show:

~~~diff
- rule_42: allow application-zone -> db-host tcp/5432
+ rule_42: allow application-zone -> db-subnet any
~~~

It is a single-line diff, yet scope expanded from **one host/one port** to **an entire subnet/all protocols**. Reviewers must ask:

1. Are source/destination **literal IPs, object groups, dynamic tags, or FQDNs**? What do they resolve to and when?
2. Does policy match by **zone, ingress interface, route, user identity, application-ID**, or just IP/port?
3. Does any **preceding rule** shadow/override the new rule? Vendors vary on first-match/last-match, implicit deny, and layers.
4. Does **NAT translation** occur before or after policy matching? Verify per product.
5. Is IPv6 overlooked or unintentionally opened?
6. Do logging and IDS/IPS inspection rules continue applying to the new flow?
7. Is existing behavior already governed by stateful sessions, HA sync, PBR, VPNs, or proxies?
8. After altering a source/destination object, **how many other policies** are also impacted?

### 9.1. Shadowing, Overlap, and Redundancy

| Phenomenon | Explanation | Risk |
|---|---|---|
| **Shadowed rule** | Rule is never reached because an earlier rule decides | Operators think access was newly opened/closed |
| **Overlapping allow** | Broad and narrow rules match identical traffic | Deleting narrow rule leaves broad access open |
| **Redundant rule** | Multiple rules produce the same effect | Increases complexity and drift |
| **Conflicting intents** | Two owners request opposites resolved by order/semantics | Unclear whether live policy reflects approvals |
| **Unused object** | Newly created object remains unreferenced | Change has zero effect despite ticket closure |
| **Orphan exception** | Temporary allow never revoked | Leaves a long-lived backdoor |

**A rule hit count of 0** does not prove uselessness: traffic may be rare, counters reset, stateless paths differ, or an HA node stayed standby. Cross-check conditions and validation data.

### 9.2. “Non-Firewall-Rule” Changes That Still Open Access

- Changing default routes to traverse a less restrictive firewall.
- Altering VRF leaks or route redistribution between management and application networks.
- Editing IPAM address groups or DNS-based objects, widening matchers.
- Reassigning cloud security group attachments or interface zones.
- Enabling NAT exemptions that alter source/destination identities relative to policy matching.
- Updating user/identity group memberships so more users inherit firewall rules.
- Disabling IPS/security profiles for an app “to cut latency”.

Therefore, reviews must evaluate **effective reachability**, not merely config filenames.

## 10. Firewall Policy Changes: Least Privilege per Flow

### 10.1. Designing a Minimal Rule

A policy can be specified as:

~~~yaml
# POLICY MODEL, not vendor firewall syntax.
policyId: "orders-api-to-orders-db"
source:
  zone: application
  assets:
    - orders-api-workloads
destination:
  zone: data
  assets:
    - orders-db
protocol: TCP
destinationPorts:
  - 5432
action: allow
logging: enabled-according-to-security-policy
identityOrTagVerification: required-if-platform-supports
owner: orders-platform-team
purpose: postgres-application-connection
reviewDate: "defined-by-change-governance"
denyByDefaultForNonMatching: required
~~~

Do not deploy this snippet directly. Across platforms, rules vary in application IDs, service objects, security profiles, schedules, ingress/egress zones, and logging.

### 10.2. Actual Sources and Destinations Must Be Normalized

Example of a Kubernetes workload:

- Source Pod IPs can **change upon rescheduling**.
- Post-SNAT sources may be node or NAT gateway IPs.
- Destinations may be **DB hostnames, Service VIPs, load balancer IPs, or private endpoints**.
- Firewall source/destination IDs may be **zones/tags/network objects** rather than static IPs.
- If the DB is a SaaS/cloud service, IPs may rotate by provider and suit static allowlists poorly.

Never copy an IP spotted in flow logs into a permanent rule without checking **ownership and lifecycle**.

### 10.3. Default Deny Does Not Block Everything

A deny policy on one firewall has no effect on:

- Paths **bypassing the firewall** via peering, alternate routes, or direct Internet links.
- Traffic inside **overlays/tunnels** not decrypted or inspected as designed.
- IPv6 if firewall paths or rules cover IPv4 only.
- Traffic bypassing policy via **hardware acceleration/offload** or misconfigured datapaths.
- Stateful sessions established before the rule change, depending on product behavior.

**Test from unauthorized sources** and verify verdicts at the exact policy enforcement point.

### 10.4. IDS/IPS/WAF and Firewalls Do Not Replace Each Other

Firewalls typically enforce L3/L4 or application-aware filtering per device capability. IDS/IPS inspect traffic/signatures/behaviors within observation scope. WAFs inspect HTTP requests along supported paths. Opening a new network path can cause traffic to **skip inspection layers** if routing shifts.

Change reviews must verify the **security inspection path** remains intact and assess false-positive risks to real traffic.

## 11. NAT Changes: Much Shifts Even When Target Names Stay Fixed

### 11.1. Relevant NAT Types

| Type | Meaning | Risks |
|---|---|---|
| **SNAT/PAT** | Rewrites outbound source IP or port | Shared egress IPs, attribution loss, return-path issues |
| **DNAT/port-forward** | Rewrites inbound destination IP/port | Exposes internal services, bypasses ingress controls |
| **Policy NAT** | Selects translation by source/dest/protocol/zone | Unexpected rule matching due to complex conditions |
| **NAT exemption/no-NAT** | Excludes a flow from translation | VPN selector issues, asymmetric routing, leaks |
| **Twice NAT** | Translates both source and destination in certain designs | Harder to trace pre/post-translation addresses |

### 11.2. NAT and Policy Order Must Be Checked per Platform

There is no universal rule that “firewalls always match post-NAT destinations”. The order of **route lookup, NAT, policy, zone selection, and connection tracking** varies by product, mode, and version.

During review:

1. Diagram **pre-NAT 5-tuples** and **post-NAT 5-tuples** in both directions.
2. Document which **ingress interface/zone** enforces the rule.
3. Check platform documentation/testing for **NAT/policy evaluation order**.
4. Verify return traffic, session creation, port translation collisions, and overlapping pools.
5. Test one allowed flow and one denied flow **using logs on both sides where permitted**.

~~~text
Before SNAT:
  10.2.1.7:51024 -> 198.51.100.20:443

After SNAT (illustrative):
  203.0.113.50:62001 -> 198.51.100.20:443

Firewall/proxy logs at different points may see different sources.
Do not attribute all of 203.0.113.50 to a single Pod.
~~~

### 11.3. NAT Is Not Authorization

Connections passing through a NAT gateway still need **outbound policies, identity/application authorization, and logging**. NAT conserves public IPs, but does not govern who may call a database or which hosts are reachable from the Internet.

## 12. Route Changes: Bidirectional Paths and Blast Radius

On routers, a seemingly minor edit can impact both **forwarding** and **management paths**. Fields to review:

- **Destination prefix and mask:** could it inadvertently cover unintended ranges?
- **Next hop and interface:** reachable, valid ARP/ND, right VRF?
- **Route preference / administrative distance / metric:** which route wins on this platform?
- **ECMP / PBR:** does traffic split across multiple paths, and do all paths share identical security controls?
- **Route propagation:** VRF leaks, static redistribution, BGP/OSPF advertisements, aggregate routes.
- **Return path:** do replies traverse the same stateful firewall or return asynchronously?
- **Convergence / failover:** after flaps, could blackholes, loops, or route churn occur?
- **Management access:** does altering the default route break SSH/API/NTP/SIEM/OOB?

### 12.1. RIB Differs from FIB

The **RIB** (Routing Information Base) holds candidate/selected routes in the control plane; the **FIB** (Forwarding Information Base) drives packet forwarding in the data plane, installed in ASICs/TCAM or kernel.

| Observation | Meaning | Follow-Up Check |
|---|---|---|
| BGP neighbor Established | BGP session is up | Are prefixes accepted/exported and forwarding accurately? |
| OSPF neighbor Full | Adjacency synced within area | Are LSDB/routes/FIB accurate for target prefixes? |
| Route present in RIB | Control plane holds the route | Is the route programmed into FIB/hardware? |
| Ping next hop succeeds | An IP answers ICMP | App TCP/UDP, NAT/firewalls/return paths may still fail |
| Traceroute shows hops | Some TTL/hop replies observed | Not the full path or policy; ECMP/tunnels alter output |

**Healthy BGP/OSPF does not prove healthy applications**; an app failure may stem from security policies, DNS, TLS, services, or return paths.

### 12.2. Static Route Change Example

~~~text
Proposal:
  10.40.0.0/16 via next-hop A → next-hop B

Review:
  - Is next-hop B reachable?
  - Does B have return routes to source subnets?
  - Does the security gateway on path B have equivalent policy/NAT?
  - Is the management subnet inside the affected prefix?
  - Which VPNs/VRFs/overlays depend on path A?
  - How to measure packet loss/convergence and which backout trigger applies?

Do not apply merely because "ping next-hop B" succeeded.
~~~

If a target route shifts onto another path skipping a mandatory firewall, you might **restore availability** while accidentally **opening a security inspection bypass**. Review traffic paths and policy enforcement in both directions.

## 13. BGP, OSPF, and Route Filtering: Changes Must Be Scoped

### 13.1. BGP: Critical Review Points

| Change | Risk | Verification Evidence |
|---|---|---|
| Add BGP neighbor | Unintended control-plane adjacency | Neighbor identity, ACL/MD5/TCP-AO per support, policy |
| Edit import/export policy | Accepting/advertising unauthorized prefixes | Effective prefix-lists/route-maps, advertised/received routes |
| Adjust local preference | Traffic reroutes, changing security controls/latency | Path selection, service flows |
| Edit AS-path/community policy | Unexpected route preference/filtering | Per-prefix selected path and policy simulation |
| Enable default-originate | Downstream may send excessive traffic through device | Scope, capacity, blackhole tests |
| Enable redistribution | Leaks across protocols/VRFs or routing loops | Explicit allowlists and route-feedback checks |
| Change maximum-prefix/limits | Session resets or route table overflow | Route counts, alarms, rollback |
| Withdraw/aggregate prefixes | Blackholes/loops/suboptimal paths | Per-prefix reachability, FIB, and owners |

**Never edit BGP by pasting generic commands from tutorials.** Route filtering, neighbor auth, and commit sequences vary by vendor/OS. Test in compatible labs/route policy simulators and keep out-of-band access ready.

### 13.2. OSPF/IGP: Stability and Segmentation

Review:

- Router IDs, area design, network types, adjacency authentication/segmentation.
- Interface costs, timers, and metric edits; avoid inducing churn.
- Stub/NSSA/summaries and redistribution across areas/VRFs.
- Default route injection, LSA flooding/load, and scale.
- Protection of management/control planes against unauthenticated neighbors where deployed.

A cost tweak can divert traffic so it **no longer traverses a stateful firewall in both directions**. Routing and security teams must jointly review forward and return paths.

### 13.3. Additional Controls at the Internet Edge

When changing BGP at public edges, review:

- Advertising/accepting only prefixes matching **ownership and routing policy**.
- Prefix-length bounds and anti-bogon filtering per requirements/upstreams.
- Resource Public Key Infrastructure (**RPKI**) origin validation where deployed by the org/provider.
- Max-prefix, peer policies, and community controls.
- Coordination with ISPs/upstreams/peers for leak/hijack mitigation.
- Archiving RIBs, advertised routes, and pre/post audits.

**RPKI origin validation** checks prefix-origin validity against ROAs; it **does not validate full AS-paths or guarantee routes cannot be manipulated**.

### 13.4. Changes That Should Be Staged Separately

Avoid doing all of these simultaneously:

1. Changing BGP neighbors.
2. Changing default routes.
3. Widening firewall allows.
4. Changing NAT pools.
5. Switching HA roles.

unless backed by clear orchestration and test plans. **Splitting changes isolates root causes and enables targeted rollback**. Some migrations require atomic coordination, which demands a dependency graph, rehearsals, and approved sequencing.

## 14. VPNs, Tunnels, and IPv6: Two Frequently Overlooked Paths

### 14.1. VPN/IPsec Changes

A VPN change may involve:

- Peer identity, PSKs/certificates, authentication, and key rotation.
- Phase-1/Phase-2/IKE proposals, lifetimes, PFS.
- Traffic selectors, encryption domains, route-based vs. policy-based designs.
- NAT traversal, MTU/MSS, DPD/rekey, and tunnel health.
- Routing over tunnels and security policies at both ends.
- Split/full tunneling for remote-access clients.

Editing selectors or routes and checking only **tunnel up** can miss that **business flows aren't traversing the tunnel**, or that an unintended subnet is being advertised.

### 14.2. IPv4/IPv6 Dual Stack

A requirement to “block Internet access to the management subnet” must examine:

- Public and private IPv4 and IPv6 addresses.
- Routes, neighbor discovery (ND), and required ICMPv6.
- IPv6-specific firewalls/ACLs, VPN policies, and cloud SGs/NACLs.
- DNS A/AAAA records and applications selecting IPv6 via Happy Eyeballs.
- NAT64/DNS64 in applicable environments.

**Blocking IPv4 does not block IPv6.** Conversely, blocking all ICMPv6 breaks Path MTU Discovery/ND and causes connectivity failures.

### 14.3. Management/VPN Rescue Paths

An engineer connected via VPN to a device while editing that VPN's firewall rules can **lock out their own management session**. Pre-change:

1. Test **out-of-band management** or an independent console path.
2. Confirm rollback authority if the admin session drops.
3. Assign a second person to monitor availability and approvals.
4. Use **commit confirmed** or timed rollback when genuinely supported and tested by the platform.
5. Avoid editing management-network default routes at the same time unless necessary.

## 15. High Availability (HA): A Cluster Isn't Safe Just Because Commit Passed

An HA firewall pair or router redundancy group may run:

- Active/standby or active/active packet forwarding.
- State/session sync, config sync, and health checks.
- Floating/virtual IPs, VRRP/HSRP, or cloud failover mechanisms.
- Per-node BGP advertisements/route tracking.

### 15.1. Pre-Change Verification

| Factor | Rationale |
|---|---|
| Both nodes' software/firmware compatibility | Mismatched versions may fail config sync |
| HA roles and session ownership | Know which node actively forwards traffic |
| Sync status and config version | Avoid drift or committing to the wrong node |
| Heartbeat/state link health | Prevent split-brain or unsynced failovers |
| Failover behavior | Session drops, NAT translations, route convergence may differ |
| Surviving node capacity | Can one node handle full throughput/session tables on failover? |
| Logging/telemetry on both nodes | Will evidence persist after failover? |
| Management access to both nodes | Can you roll back if the active node drops? |

### 15.2. HA Rollout Differs from App Canaries

Some platforms sync policies immediately from active to standby; others support staged rollouts or per-device commits. If a bad policy **syncs to both nodes**, failover will not restore the old policy.

**Never assume “standby is a configuration backup”.** Maintain independent config backups and a tested rollback plan aligned with vendor semantics.

### 15.3. Failover Testing Can Cause Outages

Do not force production HA failovers just to verify a routine rule without a change window and impact assessment. Check sync/health first, then test failover **during approved maintenance** or in a lab.

## 16. Commit, Commit-Confirmed, and Timed Rollback

Some platforms manage configs via **candidate + commit**, some edit running configs immediately, and others require saving startup configs or orchestrator APIs. **Commands and rollback semantics differ.**

### 16.1. Commit-Confirmed Mechanism (Conceptual)

~~~mermaid
flowchart TD
    REV["Reviewed candidate config"] --> STAGE["Stage / validate"]
    STAGE --> APPLY["Apply with timed rollback if supported"]
    APPLY --> OBS["Observe management + app + security tests"]
    OBS --> OK{"All acceptance gates PASS?"}
    OK -->|"Yes"| CONF["Confirm commit before deadline"]
    OK -->|"No"| RB["Rollback / timed rollback / restore"]
    CONF --> AUD["Audit exact committed version"]
    RB --> CHECK["Revalidate routing, sessions, HA and security"]
~~~

Concept: if the operator **does not confirm** within a timer window, the platform automatically reverts the candidate change per feature behavior. However:

- Not every router/firewall supports this feature.
- Some changes or routing side effects may **not revert immediately** when config reverts.
- External cloud resources, VPN peers, or off-box automation may not roll back together.
- Reboots, failovers, or sync events can alter timer behavior and semantics.
- Confirming too early removes protection against late-emerging faults.

**Read vendor/version docs and test rollback in an authorized environment.** Never assume one universal “commit confirmed” command exists across OSes.

### 16.2. Rollback vs. Redo

**Rollback** reverts to the state prior to a specific change ID after checking which concurrent edits landed. **Redo** applies a new forward edit; without knowing session states and dependent systems, redo may leave an unintended state.

Example:

~~~text
T0: Rule 40 = deny guest -> DB
T1: Change A edits object group "app-networks"
T2: Change B adds approved exception for batch job
T3: Change A is found faulty

Do NOT:
  Blindly restore the full T0 firewall snapshot,
  as that accidentally erases Change B if B was valid and approved.

Instead:
  Inventory concurrent changes, design a targeted revert,
  review dependencies, and verify effective policy and logs.
~~~

### 16.3. Management Disconnection Scenario

If SSH/API drops immediately after a route change:

1. Stop issuing blind config commands.
2. Check service/management status via an independent channel.
3. If commit-confirmed/timed revert is active, track its deadline and expected behavior.
4. Use approved OOB console/bastion rescue to restore/roll back.
5. Verify restored configs on **both active and standby** where applicable.
6. Validate routes, ACLs/NAT, sessions, business flows, and negative security controls.
7. Document root cause and update runbooks, not just “device came back up”.

**A syntactically successful rollback does not mean restoration is complete**: verify data plane and applications.

## 17. Infrastructure as Code (IaC) and GitOps: Automation Does Not Remove Accountability

Instead of manual per-device edits, teams can manage firewall/router policies as code with validation, review, and deployment pipelines. Automation cuts repetitive errors, yet **a bad change pushed fleet-wide accelerates blast radius**.

### 17.1. Reference Pipeline

~~~mermaid
flowchart LR
    REQ["Change request + owner"] --> PR["Versioned change / pull request"]
    PR --> LINT["Syntax, schema & policy lint"]
    LINT --> SIM["Route/policy reachability model + diff"]
    SIM --> REV["Independent approval"]
    REV --> CAN["Deploy canary / subset"]
    CAN --> TEST["Business + security tests"]
    TEST --> G{"Pass gates?"}
    G -->|"Yes"| ROLL["Phased rollout"]
    G -->|"No"| BACK["Rollback + incident escalation"]
    ROLL --> AUD["Effective config and audit evidence"]
~~~

**This pipeline is a generic design**, not a mandate for GitHub/GitLab/Terraform/Ansible. Platforms vary in transactions, eventual consistency, drift, and rollback semantics.

### 17.2. Controls Worth Automating

- **Schema/syntax validation:** config matches the exact target device version.
- **Semantic diff:** inspect changed objects, rules, routes, advertised prefixes, and **effective reachability delta**.
- **Policy guardrails:** flag public ingress to management/DB, wildcard allows, missing logging, uncovered IPv6.
- **Identity/authorization:** only authorized automation identities deploy to registered scopes/targets.
- **Approval gates:** independent peer reviews and security-owner sign-off for sensitive boundaries.
- **Secret scanning:** block committing admin passwords, PSKs, keys, SNMP communities, or unencrypted backups.
- **Drift detection:** compare desired state to running/effective configs and flag manual edits.
- **Artifact integrity:** versioned signed releases or integrity checks; audit pipeline provenance.
- **Canary/rollback automation:** strictly within vendor support; include human stops and OOB recovery.
- **Post-deploy verification:** check reachability/hit counters/logs/SLOs, not just “API 200”.

### 17.3. Never Treat Config Parser Tests as Sufficient

A rule can pass YAML schema checks while **opening Internet→database**; a route can be syntactically valid while **creating a blackhole**. Therefore:

\[
\text{Sufficient validation} =
\text{Syntax} + \text{Policy semantics} + \text{End-to-end observations}
\]

This expression is a **mental framework**, not a scoring formula. Missing any layer can cause a change to fail its objective.

### 17.4. State Drift and Emergency Edits

During incidents, engineers may edit firewalls directly using emergency rights. During reconciliation:

1. Export **running/effective state** with timestamp and actor.
2. Create a retroactive change record marking the emergency exception and expiration.
3. Reconcile against the Git/IaC source of truth; never let automation blindly overwrite live state without understanding it.
4. Decide whether to codify the change into baseline or roll it back.
5. Update source of truth and rerun pipeline checks.

**GitOps does not stop someone with device credentials from acting outside Git**; enforce AAA, auditing, drift alerts, and reconciliation workflows.

## 18. Pre-Deploy Tests: Test “Allow” and “Deny” Together

A change may satisfy the business request while breaking a security invariant. Run both **positive and negative tests** with **controls at the right layer**.

### 18.1. Application–Firewall Test Matrix

| ID | Flow | Expected | Verification Method |
|---|---|---|---|
| P01 | Orders API→DB TCP/5432 | ALLOW post-change | App/DB logs + firewall allow verdict |
| P02 | Orders API→DNS resolver UDP/TCP 53 | ALLOW unchanged | Resolver logs + network verdict |
| P03 | Monitoring→syslog/SIEM | ALLOW unchanged | Log ingestion heartbeat |
| P04 | SRE bastion→router SSH/HTTPS | ALLOW per RBAC | Login audit, management reachability |
| N01 | Guest subnet→DB TCP/5432 | DENY | Firewall deny verdict, healthy DB positive control |
| N02 | Internet→DB TCP/5432 | DENY | Approved external test + cloud/edge logs |
| N03 | Orders API→DB TCP/22 | DENY if no business need | Rule verdict, scoped test |
| N04 | Orders API→DB TCP/5433 | DENY | Rule verdict |
| N05 | Unapproved app host→DB/5432 | DENY | Asset identity/zone + policy verdict |
| N06 | User workstation→router management | DENY | Management ACL/AAA evidence |
| N07 | Out-of-scope IPv6 source→DB | DENY | Dual-stack policy verification |
| N08 | Alternate VPN/peering path→DB | DENY if bypassing PEP/zone | Route and firewall controls |

No need to **generate risky traffic or wide scans** to run negative tests. Use controlled test identities/sources, labs, or approved probes with **authorized targets**, rate/timeout caps, and logging.

### 18.2. Common Testing Mistakes

**“Connection refused”** may mean the server isn't listening, not that the firewall denied it. **TCP timeout** may stem from a down service, route blackhole, or ACL. **HTTP 403** may come from a WAF/app rather than a network firewall. A **successful ping** does not prove TCP/5432 or TLS/DB authorization works.

Good tests feature:

1. A positive control showing the destination/service itself is **healthy**.
2. A negative source truly in a distinct principal/zone, not the same host spoofing IPs.
3. Firewall/route/flow evidence naming the exact **rule/decision**.
4. Timestamps and correlation IDs.
5. Business/app-level results tracked separately from network-level results.

### 18.3. Route and Resiliency Tests

| Test | Purpose | Notes |
|---|---|---|
| Route lookup in exact VRF | Which next hop the target uses | Control plane may differ from data plane |
| Reverse route/return path | Stateful firewall sees both directions | NAT and ECMP can diverge paths |
| BGP advertised/received prefixes | No out-of-scope network leaks | Record exact policy/peer |
| Convergence after policy update | Services do not blackhole past SLO | May require waiting out platform timers |
| HA sync and health | Nodes hold matching configs | Do not force failover without approval |
| VPN routes/selectors | Required subnets traverse tunnel | Tunnel-up alone is insufficient |
| DNS A/AAAA | Clients pick right endpoints | Resolver views/caches vary |
| ICMP/ICMPv6 PMTUD | MTU/MSS avoids stalls | Do not block all ICMPv6 |

## 19. Phased Deployment: Canaries, Waves, and Observation Windows

### 19.1. Ways to Canary

| Canary Approach | Best Suited For | Risks |
|---|---|---|
| Non-production firewall/cluster | Testing syntax/capabilities | Does not fully mirror live traffic |
| One subnet/VRF/team | Segmentation, ACL, policy edits | Shared routes/objects may affect outside scope |
| One app/source group | Least-privilege allow edits | Dynamic IPs/labels may shift |
| One region/site | Cloud/hybrid rollouts | Cross-region dependencies, DNS geo-routing |
| Route preference on narrow prefix | Conditional BGP/route migrations | Policy leaks/convergence affect shared edges |
| Low-traffic backup path | HA/upstream changes | May not simulate peak failover load |

**Not every change can be cleanly canaried**, such as altering a shared edge's default route or a cluster-wide trust bundle. Those require stronger maintenance planning, prechecks, and OOB/rollback readiness.

### 19.2. A Structured Change Window

~~~text
T-30m:  Peer review, backups, HA/OOB/sensor health
T-15m:  Baseline traffic/routing/policy, freeze concurrent changes
T0:     Apply scoped change on candidate/canary
T+2m:   Verify management path + device/control-plane status
T+5m:   Positive business flows + negative security flows
T+10m:  Review service SLOs, drops, NAT sessions, route convergence
T+15m:  Decision: confirm / expand / rollback
T+30m:  Monitor, evidence capture, ownership handover

Timings are illustrative; adapt to platform capabilities and risk/SLO.
~~~

**Never confirm a commit just because the control plane looks OK before data-plane/business tests finish**, if early confirmation forfeits automatic rollback protection.

### 19.3. Rollout Gates

Before expanding from canary to the full fleet, require:

- Accurate policy diff and commit/config version.
- Management/OOB paths remain accessible.
- Routing neighbors stable; FIB and return paths accurate.
- Acceptable NAT translations and stateful session behavior.
- Positive tests PASS and negative tests PASS on representative segments.
- App latency/error rates within SLO; no IDS/IPS/WAF log regressions.
- Healthy HA sync/capacity and active telemetry ingestion.
- Explicit approval to expand, or pre-approved pipeline gates.

## 20. Post-Change Monitoring: Look Beyond “Link Up”

| Group | Metrics/Alerts to Watch | Limitations |
|---|---|---|
| **Link/physical** | Link state, CRC errors, discards, utilization | Link-up does not prove healthy routes/apps |
| **Routing** | BGP/OSPF state, prefix counts, RIB/FIB, next hop, convergence | Neighbor-up does not prove right forwarding |
| **Firewall** | Policy hits, allow/deny verdicts, session counts, resource load | Hit counts lack context with stateful sessions |
| **NAT** | Pool/port utilization, translation failures, session resets | One public IP represents many workloads |
| **VPN** | Tunnel negotiation, selectors, DPD/rekey, byte counters | Tunnel-up does not prove all protected flows |
| **HA** | Config sync, cluster state, heartbeat, session failover | Standby may mirror a bad active config |
| **App** | Success/error rates, p95/p99, retries, DB connection pools | App 200 does not prove security |
| **Security** | IDS/IPS/WAF verdicts, unexpected new flows, exposed mgmt | Sensor gaps or bypasses silence logs |
| **Audit** | Actor, approval, config version, exception expiry, out-of-window edits | Logging pipeline may drop events |

### 20.1. Before/After Comparisons Must Match Conditions

Compare:

- Traffic at matching hours/load where possible; account for seasonality.
- Same protected source/app/region/VRF and destination.
- Same vantage point (pre/post-NAT) and IP family.
- Metrics from the **exact active node** or full HA pair.
- Event time vs. ingest time and clock skew.

Never conclude a change cut drops from a post-change graph if system load dropped simultaneously.

### 20.2. Packet Captures Only When Needed

When logs fall short, a **bounded PCAP** can verify SYN/SYN-ACK/RST, ICMP PMTUD, or TLS handshakes. Keep in mind:

- BPF filters can drop return paths, NAT, or inner overlay packets.
- Short snaplens may clip needed headers yet still capture sensitive fields.
- Host PCAPs can differ from wire traffic due to offloading, and SPAN mirrors may drop packets.
- Full payloads may contain tokens, PII, and topology; require approval, encryption, and retention limits.

**Never enable unbounded network-wide captures** to verify one rule; prefer flow verdicts, counters, and app checks.

## 21. Rollback Triggers and Defining Success

A rollback trigger framework needs:

| Trigger | Illustrative Example | Decision |
|---|---|---|
| **Lost management access** | Cannot reach active node in-band post-change | Use OOB/timed rollback per runbook |
| **Critical service errors** | API 5xx exceeds owner-set threshold | Halt rollout, targeted rollback |
| **Security regression** | Guest subnet reaches DB | Roll back/isolate immediately per delegated authority |
| **Route leak** | Out-of-policy prefix advertised | Withdraw/revert per routing runbook |
| **NAT exhaustion** | New outbound sessions fail | Restore verified prior pool/policy |
| **HA drift** | Nodes out of sync with failover risk | Stop change, restore HA safety |
| **Telemetry outage** | SIEM/syslog stops receiving device logs | Do not declare acceptance complete |
| **Unexpected source impact** | Partner/VPN flows unexpectedly denied | Check scope/review/dependencies |

### 21.1. Rollback Decisions May Need to Outpace Full RCA

When security exposure or availability impact is clear and root cause remains unknown, the IC/change owner may need to **roll back to a safe last-known-good state first**, then investigate using preserved evidence. Blind rollback can erase valid changes made after T0; reconcile concurrent changes.

### 21.2. Post-Rollback Validation

Do not stop simply because CLI/automation says “revert success”. Verify:

1. Config/commit ID matches expected prior version.
2. RIB/FIB/VRFs, NAT, and session behavior are consistent.
3. HA nodes are synced and logs remain intact.
4. Business-critical flows operate normally.
5. Untrusted/unauthorized flows remain denied.
6. Management/OOB access and backups remain secure.
7. Incident ticket reflects impact, timeframe, and corrective actions.

## 22. Emergency Changes: Cut Harm Without Opening a Backdoor

DDoS attacks, malware lateral movement, or outage-causing route faults may force teams to alter firewalls/routers **outside normal maintenance schedules**. Waiting through every normal change approval step could worsen harm. Still, emergency authority must be **pre-defined** to prevent arbitrary changes.

### 22.1. Seven-Step Process

1. **Declare:** open an incident/change record noting severity and authorized decision-maker.
2. **Assess harm:** confirm active threat/availability impact; pick the narrowest change mitigating harm.
3. **Authorize:** IC or delegated change authority approves per policy; record scope/rationale.
4. **Preserve:** capture config snapshots, relevant logs, and volatile evidence unless doing so increases risk.
5. **Execute:** use approved access, with one implementer and an independent observer where possible.
6. **Verify:** test security denies and business allows; decide keep vs. revert, record effective change.
7. **Close exception:** enforce expiry, retroactive review, source-of-truth reconciliation, and corrective actions.

### 22.2. Emergency Isolation Example

~~~yaml
# PSEUDO-INCIDENT-CHANGE, DO NOT USE AS A FIREWALL MANIFEST.
incidentId: "NET-IR-EXAMPLE-77"
changeId: "NET-EMERG-EXAMPLE-7"
trigger: "Confirmed compromised workload with ongoing unauthorized egress"
decisionOwner: incident-commander
implementer: firewall-oncall
enforcementPoint: egress-firewall
ruleScope:
  source: affected-workload-group
  destination: confirmed-malicious-indicator
  protocol: TCP
  port: 443
expectedImpact:
  security: "Unauthorized egress flow denied"
  business: "Normal API-to-DB and DNS remain operational"
rollback:
  method: "revert-the-specific-change-by-approved-process"
  authority: incident-commander
expiry: "explicitly-reviewed-temporary-window"
evidence:
  - before-and-after-policy-version
  - source-specific-flow-verdicts
  - application-and-monitoring-health
~~~

**Do not blindly trust an IP IOC on a shared CDN**: blocking it can disrupt many legitimate tenants. When deploying temporary IP blocks, evaluate IOC age, sources/destinations, business dependencies, and alternate paths.

### 22.3. Avoid “Emergencifying” Routine Changes

If changes repeatedly invoke emergency paths due to poor planning, that is a **governance risk**. Track emergency change counts, retroactive review and expiry rates, and recurring causes. Once stabilized, move requirements into normal/standard changes with automated tests.

## 23. Change Collisions: Multiple Teams Acting During One Incident

During complex outages, SOC may block egress, NOC rolls back routes, SRE shifts load balancers, and app teams redeploy Pods. Concurrent edits can:

- Make it **hard to tell which change** fixed or worsened the fault.
- Overwrite another team's candidate config or rollback.
- Induce **policy drift** between active/standby firewalls or across regions.
- Change routes while someone else edits NAT rules tied to old routes.
- Wipe or fail to capture evidence needed for RCA.

### 23.1. Single Coordination Channel and Controlled Change Freeze

You need not ban every change during an incident, but should:

1. IC designates a **change coordinator** and assigns an owner per step.
2. Record **transaction/change IDs, artifact versions, and scope** before applying.
3. Pause unrelated changes touching the same failure domain.
4. For mandatory concurrent edits, document exact dependencies and sequencing.
5. Follow each step with a **baseline checkpoint** and acceptance gates.
6. Rollbacks must account for changes **applied after the snapshot**, avoiding blind full-snapshot reverts.

### 23.2. Example Timeline

~~~text
T0: NOC detects DB timeout and route anomaly.
T+3m: Firewall team proposes allow rule for temporary mitigation.
T+5m: SRE reports DB now reachable from a separate route.
T+7m: IC pauses firewall change pending route investigation.
T+10m: Routing team reverts wrong PBR entry.
T+12m: Positive DB test and negative guest-zone test pass.
T+15m: Firewall allow exception is no longer needed.

Assumption: shared business goal, while avoiding granting excess permissions.
~~~

## 24. Observing State with Read-Only Commands

There is no single CLI shared across all routers/firewalls. Cisco IOS/NX-OS, Junos, FortiOS, PAN-OS, VyOS, FRRouting, cloud platforms, and other appliances **differ in command names, RBAC, and config semantics**. Below are **conceptual read-only operations** and Linux/Windows host examples; no production device access is needed to learn them.

### 24.1. What to Inspect on Devices (Vendor-Specific)

| Goal | Equivalent Inspection per Device | Notes |
|---|---|---|
| Config state | Show running/candidate/committed config, config history | Never print secrets into tickets |
| Policy | Show effective rules, objects, shadowing, hit counters | Know session states and rule evaluation |
| NAT | Show translations/session tables, pre/post-NAT flows | Verify direction/VRF |
| Routing | Show route table, FIB, BGP/OSPF neighbors, prefix filters | RIB does not equal FIB |
| HA | Show sync state, roles, heartbeats, versions | Standby might lack or hold different version |
| Management | Show active admin sessions, RBAC, AAA/syslog health | Limit admin metadata exposure |
| Interfaces | Link, errors, discards, utilization, MTU | Link up ≠ app healthy |
| Logs | Audit commits, deny/allow verdicts, cluster events | Event time differs from ingest time |

**Never copy any “show” command verbatim across vendors.** Some management tools mix read and write subcommands; consult docs and enforce read-only roles.

### 24.2. Linux Host: Read-Only Routing Inspection

~~~bash
# Run only on hosts/labs authorized for observation; do not alter routes.
ip -br address
ip -4 route show
ip -6 route show
ip rule show
ip -s link show

# Kernel route resolution on current host using lab/documentation addresses:
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:20::20

# Read-only TCP socket state:
ss -tan
~~~

**Linux host outputs do not automatically represent downstream router/FIB/firewall policies.** Inside Pods/containers, host namespaces/routing tables may differ from workloads.

### 24.3. Windows Workstation: Read-Only Inspection

~~~powershell
# Observe addresses, routing, DNS, and connections under valid privileges.
Get-NetIPConfiguration
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
Get-DnsClientServerAddress
Get-NetTCPConnection | Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
Get-Date -Format o
~~~

### 24.4. Cloud/Kubernetes: Scoped Policy Inspection

In the cloud, use authorized **read/list/describe/audit** operations to retrieve:

- Route tables, next hops, peering/transit attachments.
- Security groups/NACLs/virtual firewall policies and effective attachments.
- NAT gateway allocations/logs and egress rules.
- VPC flow logs and cloud audit trails of policy actors/edits.
- Kubernetes NetworkPolicies, CNI policy verdicts, namespaces/workload identities.

Read-only example on an authorized cluster:

~~~bash
# Do not modify NetworkPolicies or Pods.
kubectl config current-context
kubectl get networkpolicy -n orders
kubectl get pods -n orders -o wide
kubectl get services -n orders
kubectl get endpointslices -n orders
kubectl get events -n orders --sort-by=.lastTimestamp
~~~

**Kubernetes NetworkPolicies** are normally additive allows when multiple policies select the same Pod; standard NetworkPolicy defines no priority-based explicit deny rules. API acceptance of a manifest **does not prove CNI enforcement**. Extended CNI policy CRDs follow product- and version-specific semantics.

### 24.5. Never Improvise Changes During Testing

Do not:

- Run `write memory`, `commit`, `configure terminal`, `route add/delete`, edit SGs/NACLs, or run `kubectl apply` just to gather evidence.
- Enable continuous high-verbosity debugging on production routers without assessing CPU/traffic overhead.
- Disable IDS/IPS/TLS checks to prove a flow “connects”.
- Export full configs containing passwords, VPN PSKs, or keys to public channels.
- Trigger live BGP/HA failovers without maintenance/risk approval.

If packet-level proof is required, use authorized sensor/flow logs and bounded captures rather than capturing multi-tenant full traffic.

## 25. Changes to Halt Immediately Even If “Connectivity Test Passed”

**A working connection** is insufficient if you also uncover:

1. **Internet or guest networks** can reach DB/management endpoints previously denied.
2. New policy disables IPS/inspection for sensitive traffic or routes bypass appliances.
3. A cloud public IP, NodePort, VPN peering, or IPv6 path creates a direct origin bypass.
4. Remote management lost MFA/AAA auditing or opened to a broad CIDR.
5. New NAT prevents tracing source attribution as required by logging rules.
6. BGP advertises an unapproved prefix, or a default route leaks between VRFs.
7. HA standby fails to sync or the platform lacks reliable rollback.
8. Security negative tests cannot run because test sources/control monitoring are missing.
9. Apps meet SLOs while logs/SIEM receive no new policy verdicts.
10. A temporary allow deployed without owner or expiration.

In these cases, **never declare the change “passed” just because P01 passed**. Escalate, mark failed/under review, and roll back/contain per delegated authority.

## 26. Threat Model: 28 Scenarios During Router/Firewall Changes

| ID | Risk | Consequence | Controls and Evidence |
|---|---|---|---|
| C01 | **Any-any rule** | Trust boundary erased, lateral movement | Narrow src/dst/service, review |
| C02 | **Overly broad object group** | One object edit widens many rules | Dependency map, effective diff |
| C03 | **Rule shadowing** | New allow/deny has no effect | Policy ordering, matching tests |
| C04 | **Misunderstood NAT evaluation** | Opens wrong post-translation src/dest | Vendor-specific flow simulation |
| C05 | **Bypass via new route** | Firewall no longer sits on path | End-to-end path, positive/negative tests |
| C06 | **Lost return route** | Stateful connections time out | Reverse path & RIB/FIB |
| C07 | **BGP prefix leak** | Public/private routes advertised out of scope | Export filters, prefix controls |
| C08 | **Bad OSPF redistribution** | Routing loops/blackholes across domains | LSDB and route import tests |
| C09 | **Wrong default route** | Outages or traffic taking unmonitored paths | Canary + OOB rollback |
| C10 | **PBR/ECMP asymmetry** | Sessions drop, incomplete visibility | Bidirectional path probes |
| C11 | **Uncontrolled IPv6** | Bypasses IPv4 rules | Dual-stack policies, A/AAAA tests |
| C12 | **Wrong VPN selector/NAT exemption** | Opens/leaks unintended tunnel subnets | VPN flow/route validation |
| C13 | **Self-locked management ACL** | Cannot roll back in-band | OOB, timed rollback |
| C14 | **Bypassed AAA/MFA** | Compromised admin creds easily alter policy | RBAC/MFA/bastion audit |
| C15 | **Over-privileged automation API token** | One CI breach alters entire fleet | Short-lived identity, scoped deployment |
| C16 | **Config backup leaks secrets** | Credential/topology compromise | Encryption, restricted vault |
| C17 | **Unrestorable config backup** | Prolonged outage | Lab restoration drills |
| C18 | **Concurrent changes** | Revert wipes another team's edits | Change freeze, transaction IDs |
| C19 | **HA sync fault** | Active/standby diverge in policy | Cluster version/health validation |
| C20 | **Failover exhausts capacity** | Outage upon node switch | Capacity and failover plans |
| C21 | **Lingering stateful sessions** | New deny fails to drop old connections | Session handling/revocation tests |
| C22 | **Allow works but skips IDS/IPS** | Weakened intrusion detection | Inspection path and alert tests |
| C23 | **Immortal emergency exception** | Long-lived backdoor | TTL/owner/cleanup audits |
| C24 | **Missing negative flow tests** | Unauthorized traffic stays reachable | Per-boundary deny tests |
| C25 | **Wrong device/tenant** | Policy changed in wrong environment | Inventory, context, and approval checks |
| C26 | **Lost logs / clock skew** | Untrustworthy RCA/audits | Syslog/NTP/collector health |
| C27 | **Rollback to overly old version** | Wipes valid recent changes | Versioned targeted revert/reconcile |
| C28 | **Success judged by CLI alone** | App/security failures go unnoticed | Runtime traffic, SLO, and audit gates |

### 26.1. Prioritizing by Blast Radius

A rule exposing a database to the Internet may require emergency rollback even if the API works normally. An Internet route leak can impact external organizations; an SNAT change can strip logging attribution and complicate future forensics. Assess by **exposure, active impact, affected flows, reversibility, and evidence quality** rather than changed line count.

## 27. Router/Firewall Change Test Matrix

Run the tests below strictly on **labs, canaries, or targets authorized by system owners**. Select test sources matching intended zones/identities with rate caps; never scan public IPs or third-party networks arbitrarily.

| ID | Type | Scenario | Expected | Evidence |
|---|---|---|---|---|
| P01 | Positive | Approved App A→DB B TCP/5432 | ALLOW | Application success + firewall verdict |
| P02 | Positive | App A→corporate DNS resolver | ALLOW per baseline | Resolver logs + connectivity |
| P03 | Positive | Monitoring→syslog/SIEM | Logs still ingest | Collector heartbeat |
| P04 | Positive | Admin bastion→mgmt port via MFA/RBAC | ALLOW right principal | AAA/management audit |
| P05 | Positive | BGP approved neighbor and prefix | Established, right import/export | Neighbor/route evidence |
| P06 | Positive | OSPF path for allowed subnet | Accurate route/FIB | LSDB, FIB, application flow |
| P07 | Positive | SNAT policy for permitted workload | Right translated IP/port | NAT + egress logs |
| P08 | Positive | VPN approved source→approved service | Connects per selector | VPN/session logs |
| P09 | Positive | Canary region/app | SLO and security tests PASS | Health + policy/flow |
| P10 | Positive | Device HA config sync | Matching effective config versions | Both nodes' HA status |
| P11 | Positive | Lab backup/restore | Restores cleanly with accurate data plane | Version/hash/functional tests |
| P12 | Positive | Roll back faulty change in staging | Returns to safe state | Version/RIB/FIB/flows |
| P13 | Positive | Temporary emergency rule with owner/TTL | Expires/reviewed per policy | Audit, expiry |
| P14 | Positive | Valid HTTP/3 or IPv6 app | Paths obey policy | UDP/443/IPv6 logs and tests |
| N01 | Negative | Guest subnet→DB TCP/5432 | DENY at right firewall | Deny verdict, healthy DB control |
| N02 | Negative | Internet→DB TCP/5432 | DENY | Approved external test + edge logs |
| N03 | Negative | Workstation→router management SSH | DENY | Management ACL + AAA |
| N04 | Negative | App A→DB TCP/22 | DENY if unentitled | Rule verdict |
| N05 | Negative | Unapproved workload→DB/5432 | DENY | Source identity/zone |
| N06 | Negative | Unauthorized IPv6→DB/5432 | DENY | IPv6 policy + route logs |
| N07 | Negative | Alternate peering/VPN→DB bypass path | Cannot bypass boundary | End-to-end path evidence |
| N08 | Negative | Object group adds out-of-scope subnet | Blocked by pipeline/review | Semantic diff |
| N09 | Negative | Rule shadowed by old allow/deny | Caught by review/tests | Effective rule matching |
| N10 | Negative | NAT exemption creates unintended path | Disallowed/not deployed | NAT simulation + flow tests |
| N11 | Negative | Wrong return route post-change | Canary catches before expansion | Reverse path/FIB |
| N12 | Negative | BGP exports unauthorized prefix | Gate halts, not advertised externally | Route policy simulation |
| N13 | Negative | OSPF cost creates asymmetry past stateful FW | Caught by tests | Bidirectional route/session logs |
| N14 | Negative | Management default route lost | Timed rollback/OOB triggers | OOB reachability/commit history |
| N15 | Negative | Out-of-scope automation token edits policy | Unauthorized action denied | API/IAM audit |
| N16 | Negative | Implementer self-approves high-risk change | Protected approval gate denies | PR/change audit |
| N17 | Negative | Candidate parser PASS yet broad allow | Semantic policy gate fails | Effective reachability analysis |
| N18 | Negative | Stale HA standby config | Rollout halted | HA version mismatch alert |
| N19 | Negative | Firewall denies yet old session lives | Gap flagged and handled | Active connection check |
| N20 | Negative | IDS/IPS inspection path bypassed | Change rejected/rolled back | Security sensor path check |
| N21 | Negative | Expired emergency exception | Detected and removed/reviewed | Owner/expiry audit |
| N22 | Negative | Concurrent unrelated change post-baseline | Targeted rollback preserves other change | Config diff/reconciliation |
| N23 | Negative | Log pipeline/NTP offline | Acceptance fails | SIEM heartbeat/time sync |
| N24 | Negative | IPv4-only rule on dual-stack app | Coverage gap caught | A/AAAA and IPv6 tests |
| N25 | Negative | Shared NAT source IP misattributed | Attribution check catches | NAT/CNI/flow mapping |
| N26 | Negative | Cert validation disabled to “fix” TLS | Security review rejects | Trust validation logs |
| N27 | Negative | Reverted yet DB still times out | Change stays open | App/FIB/flow tests |
| N28 | Negative | Security negative test times out due to dead DB | Do not mark policy DENY PASS | Healthy service positive control |

**42 test scenarios in the matrix**: 14 positive (P01–P14) and 28 negative (N01–N28). You need not run every test on every change; pick a subset from your **dependency/risk matrix** without dropping **critical invariants**.

### 27.1. A Negative Test Cannot Rely Solely on Timeouts

Suppose an unauthorized source tries reaching the DB and times out:

- **DB down:** all clients time out; does not prove firewall blocked it.
- **Wrong DNS:** client cannot find the real target; does not prove ACL.
- **Route blackhole:** packets never reach the firewall; does not prove firewall policy.
- **TLS/DB auth failure:** network path may still be ALLOW.
- **Firewall deny:** confirm via rule verdicts/counters/logs or solid evidence from the exact enforcement point.

Tests therefore require **a healthy destination + a permitted source succeeding + an unpermitted source denied by the intended control**.

### 27.2. Write Security Invariants as Clear Statements

~~~text
Invariant 1: Internet cannot access DB directly.
Invariant 2: Only Orders API workloads may reach DB TCP/5432.
Invariant 3: Management plane is usable only via approved bastion/MFA.
Invariant 4: Critical DNS/IdP/NTP/SIEM paths remain operational.
Invariant 5: Both IPv4 and IPv6 paths are governed.
Invariant 6: New routes never bypass stateful firewalls/inspection.
Invariant 7: Emergency exceptions carry owner, expiry, and audit.

Every invariant must have an owner and specific test evidence.
~~~

## 28. Three Scenario-Based Sample Runbooks

### 28.1. Runbook A — Opening API→Database Access

**Need:** the Orders app needs PostgreSQL connectivity, without SSH or access to the entire database subnet.

**Preflight:**

1. Confirm app identity/zone, post-SNAT IPs, DB asset, port 5432, and TLS/DB roles.
2. Inspect paths, firewall rule ordering, object groups, and return paths.
3. Prepare a narrow policy diff and snapshots; check OOB/HA.
4. Prepare positive/negative tests covering permitted source, guest/unapproved app, and IPv6.

**Deploy:**

1. Stage candidate with scoped rule and appropriate logging.
2. Peer-review impact on object groups/NAT.
3. Commit/canary per platform mechanism, recording change ID.
4. Measure app/DB connections, firewall verdicts, monitoring, and unauthorized sources.

**Rollback triggers:** rising DB errors, guest/public source reaches DB, lost log/inspection path, out-of-scope route shifts.

**Post-change:** archive config version, evidence, owner, rule review date, and confirm no temporary exception lingers.

### 28.2. Runbook B — Shifting Default Route or Upstream BGP

**Need:** move Internet egress or disaster recovery onto another uplink.

**Preflight:**

- Calculate capacity/HA/failover of the new uplink and gather provider escalation contacts.
- Inventory default/aggregate prefixes, BGP export/import, and RPKI origin validation where supported.
- Confirm management/OOB paths **do not traverse the uplink being modified**.
- Evaluate SNAT/public IP changes, partner outbound allowlists, DNS latency, and TLS/proxy behavior.
- Prepare prefix canaries/traffic steering if architecture permits; agree on a change freeze.

**Deploy/observe:**

- Capture RIB/FIB/BGP neighbor states before/after, policy matches, and advertised prefixes.
- Watch packet loss, jitter, ECMP, route flaps, SYN retransmits, and app SLOs.
- Verify return paths/symmetric stateful firewalls, NAT identities, and security inspection.
- Confirm commit only once acceptance gates and recovery paths pass.

**Rollback triggers:** prefix leaks, blackholes, route loops, lost management access, service SLO regression, unapproved path bypasses.

**Never** test BGP policy by deliberately leaking real public prefixes; use route simulation/labs or controlled policy checks.

### 28.3. Runbook C — Blocking Egress During Suspected Malware

**Need:** a workload is suspected of sending traffic to a C2 endpoint during an incident.

**Emergency preflight:**

- Have evidence pinning source identity/process and destination; check shared CDN/false-positive risk.
- Map business dependencies of the workload; choose the narrowest block reducing active harm.
- IC/delegated authority approves scope and duration.
- Preserve logs, config versions, and lawful forensic evidence.

**Execution:**

- Enforce deny by source/destination/port/identity at the right egress boundary.
- Verify malicious flows are denied and app-critical flows remain healthy.
- Pair with EDR/workload isolation and credential revocation if compromise is confirmed.
- Never treat an IP block as full malware eradication or incident closure.

**Post-event:** expire/revoke temporary rules, fix root cause, run post-recovery positive/negative tests, file incident report, and reconcile config source of truth.

## 29. Case Study: A New Rule Exposes the Database and Breaks Management Routing

### 29.1. Fictitious Context

An organization has this topology:

~~~mermaid
flowchart LR
    WEB["Internet users"] --> EDGE["Edge router"]
    EDGE --> FW["HA firewall"]
    APP["Orders API / VLAN 20"] --> FW
    GUEST["Guest / VLAN 50"] --> FW
    FW --> DB["Orders DB / VLAN 30 TCP/5432"]
    BASTION["Management bastion / isolated VRF"] -.-> EDGE
    BASTION -.-> FW
    SOC["SOC / NOC monitoring"] -.-> FW
~~~

Lacking dependency mapping, an engineer makes two changes in one maintenance window:

1. Expands the **address group** from `orders-api` to all of `VLAN 20` and adds `allow any` to `VLAN 30`.
2. Switches the edge router's preferred default route onto uplink B, inadvertently breaking the return path from management traffic back to the bastion.

Post-commit, Orders API reaches the DB, yet an unprivileged host also reaches DB/22; meanwhile, bastion management drops. A few endpoints still return HTTP 200, tempting someone to close the ticket.

### 29.2. Layered Failure Analysis

| Issue | Missing Control | Impact |
|---|---|---|
| Broad address group | Semantic diff and least-privilege review | More hosts gain access |
| `allow any` | Positive/negative port/source tests | DB/SSH exposed to app zone |
| Default route skipped return-path check | RIB/FIB, management dependency diagram | Lost SSH/API management |
| Missing OOB | Recovery readiness | Unable to roll back fast |
| Changing two systems simultaneously | Change sequencing and ownership | Complicates RCA/rollback |
| Checking only HTTP 200 | Business + security acceptance matrix | Falsely assumes change succeeded |

### 29.3. Appropriate Response

1. **Halt rollout** and notify change/incident authority; capture evidence and scope.
2. If real DB exposure exists, **contain/roll back** the broad rule under delegated authority while keeping critical apps running via a narrow option if available.
3. Use prepared OOB/timed rollback to restore routing without typing blind commands.
4. Inspect rules/ordering/object groups/NAT and routes in both directions.
5. Reapply a **narrow Orders API source → DB TCP/5432** rule matching exact intent.
6. Test from Orders API (positive) and guest/unapproved app/Internet (negative); verify firewall logs.
7. Test management bastion, syslog, DNS, and failover health.
8. Reconcile Git/IaC, tickets, config snapshots, and RCA; leave no broad emergency exception behind.

### 29.4. Recording Facts vs. Hypotheses

**Proven** in the scenario: the new rule permitted unintended flows and management routing dropped per evidence. **Unconfirmed**: whether an attacker exploited it or exfiltrated data, absent app/DB/audit evidence.

**Never equate potential unauthorized reachability with proof of confirmed breach.** Still, that exposure may require incident escalation and impact assessment.

## 30. KPIs for a Change Control Program

| KPI | Measures | Interpretation Caveats |
|---|---|---|
| **Change success rate** | Changes passing both business/security gates | Do not count API/CLI success alone |
| **Failed change / rollback rate** | Changes reverted due to faults | Low numbers do not rule out undetected regressions |
| **Security regression rate** | Changes opening out-of-policy paths | Requires negative tests with coverage |
| **Mean/p95 recovery time** | From fault detection to restoration | Define start/end timestamps clearly |
| **Unauthorized effective changes** | Config drift lacking approvals | Separate valid emergency edits |
| **Overdue emergency exceptions** | Expired rules unreviewed/unremoved | Track by owner and business dependencies |
| **Backup restore success** | Recoverability in drills | “File exists” ≠ “restore PASS” |
| **Coverage of critical flows** | % of flows with positive/negative tests | Watch zones lacking telemetry |
| **Peer review quality** | High-risk changes receiving semantic/policy review | Sign-off stamp does not prove reviewer saw impact |
| **OOB availability** | Rescue path operational during drills | Do not induce unapproved outages to test |
| **Audit completeness** | Actor/time/commit ID/config diff/logs intact | Pipeline logs may drop or skew clocks |
| **Customer/service impact** | Latency, errors, availability, lost transactions | Matters more than lines changed |

### 30.1. Analyzing Metrics That Can Be Gamed

If the sole target is **0 rollbacks**, teams may avoid rolling back security regressions or label broken changes “completed”. If the goal is “deploy as fast as possible”, teams may skip negative tests. Use a **balanced scorecard** combining SLOs, security invariants, evidence quality, and risk reduction.

### 30.2. Learning from Failed Changes

Post-change reviews should ask:

- Was the requirement specific on source/destination/protocol/identity?
- Was the topology/asset inventory wrong, or did NAT/return paths surprise us?
- Did peer review inspect **effective reachability**, not just syntax?
- Did pipeline tests cover IPv6, VPNs, shared objects, and HA/routing?
- Did rollback/OOB perform within SLO?
- Do any policy exceptions need expirations?
- What runbooks, route simulations, or monitoring checks must be updated to prevent recurrence?

Focus on **systemic causes and verifiable corrective actions** rather than blaming whoever hit commit.

## 31. Applied Exercises and Interview Questions

### 31.1. Self-Assessment Questions

1. Why can **a single allow line** introduce higher risk than a multi-dozen-rule change?
2. Distinguish **desired, candidate, running, saved/committed**, and **effective data-plane policy**.
3. Before opening Orders API→DB/5432, what details are needed on **SNAT and reverse routes**?
4. Why does **rule hit count = 0** not prove a rule is unused?
5. When a narrow rule is shadowed by a broad allow rule, which test exposes the policy error?
6. An unauthorized source receives a TCP timeout reaching the database. Why can't you declare “firewall deny PASS”?
7. Why are **BGP Established** or **OSPF Full** insufficient to sign off acceptance?
8. If a new default route cuts admin SSH, which mechanisms enable safer rollback?
9. Why does **commit-confirmed** not replace OOB access and config backups?
10. Contrast **config revert** with **forwarding/session-state restoration**.
11. Why is an HA standby not reliably a pre-change backup?
12. How does a source-translating NAT policy impact forensics and firewall logging?
13. When cloud deployments use IPv6, which negative tests must be added?
14. Why avoid bundling NAT+routing+BGP+ACLs into one unsequenced change?
15. How do you confirm a new route does not bypass an enforcing IDS/IPS or firewall?
16. Can an emergency change completely skip authorization and auditing?
17. When two teams modify policies concurrently, what must rolling back one change watch out for?
18. Propose a way to verify backups are **restorable** without disrupting production outside maintenance.
19. In a GitOps pipeline, why does a successful deploy command not prove security invariants still hold?
20. Name three cases where business connectivity ALLOWs work yet the change must roll back for security regression.
21. Which data must **never** be copied verbatim from a firewall backup into a ticket?
22. List steps to verify security policies right after upgrading a Kubernetes CNI.
23. When a firewall holds existing stateful sessions, does a new deny rule cut them immediately?
24. During a change window, who verifies **must-deny access** and who verifies **must-allow business flows**?
25. Write abort/rollback criteria when p95 latency spikes while routing neighbors stay healthy.

### 31.2. Answer Hints

- **Policy semantics:** editing one object group can affect many rules; inspect references and effective reachability.
- **NAT/routing:** verify pre/post-NAT 5-tuples, source zones, VRFs, rule matches, bidirectional routes, and platform NAT/policy order.
- **BGP/OSPF:** adjacency is control plane; verify RIB/FIB, prefixes, and application data plane.
- **Security negative test:** requires an unpermitted source, healthy destination control, and evidence at the exact enforcement point.
- **Commit-confirmed:** helps specific failures, yet does not roll back external states/HA/sessions/concurrent edits.
- **HA:** config sync can replicate bad rules too; keep backups independent of active/standby.
- **GitOps:** passing schema checks does not rule out public DB exposure, route bypasses, or auth regressions.
- **Incident emergency:** act under delegated authority, log scope/owner/expiry/validation, and reconcile post-stabilization.
- **Rollback:** use targeted reverts, reconcile edits made after baseline, then re-verify both allow and deny.

### 31.3. Narrow Policy Design Exercise

**Inputs:**

~~~text
Source app:
  10.20.5.0/24 (application VLAN hosting multiple workloads)
  Only service "orders-api" needs DB
Destination:
  orders-db 10.30.8.15
Service:
  PostgreSQL TCP/5432
Existing:
  Default deny between app and data zones
  Guest 10.50.0.0/16 has no DB access
  DB hostname resolves via private DNS
  Egress SNAT applies only when traversing a cloud gateway
~~~

**Tasks:**

1. Name two ways to represent the source more narrowly than **the whole VLAN** in firewall policies, and each method's limits when Pod IPs churn.
2. Diagram app→firewall→DB and return paths, noting whether NAT occurs at each hop.
3. Write a logical allow request by **resource/port** without opening SSH or the DB subnet.
4. Create **two positive tests and four negative tests**, noting the exact enforcement point.
5. Identify conditions that invalidate test trustworthiness: dead DB, wrong source zone, wrong DNS, firewall off-path.
6. Propose rollback steps and security invariants that must never break.

**Hint:** use managed firewall objects backed by VM tags/identities or automation-managed endpoint IP sets per platform; if identity-aware policies aren't supported, keep IP sets updated with clear ownership. Never pick “allow source VLAN /24” solely to avoid tracking Pod IPs when risk is material.

### 31.4. Tabletop: Lost Management Path After Route Change

~~~text
Inject 1: Router BGP session Established post-change.
Inject 2: Admin SSH to primary router times out.
Inject 3: Application HTTP 5xx spikes rapidly.
Inject 4: HA standby synced the new config.
Inject 5: OOB console remains available; config backup verified.

Participants:
  IC / Change Authority
  Network Engineer
  Firewall/Security Engineer
  SRE/NOC
  Evidence/Audit Owner

Expected:
  - Halt rollout expansion.
  - Do not confirm commit while acceptance fails.
  - Use OOB/timed rollback per design, no blind commands.
  - Inspect running/committed configs on both HA nodes.
  - Verify application flows + negative network access.
  - Record timeline, RCA, and corrective actions.
~~~

Practice via **simulation/lab or staging**. Never induce production routing outages to demonstrate a theoretical principle.

## 32. Router and Firewall Change Control Checklist

### 32.1. Pre-Approval — Scope and Risk

- [ ] Change ID, requester, business owner, device/zone/VRF/tenant scope defined.
- [ ] Classified as standard/normal/emergency and risk-scored per policy.
- [ ] Objective stated as **source → destination → protocol/port/action**, not “open network”.
- [ ] Data-flow diagram, asset inventory, NAT/route/HA/management dependencies ready.
- [ ] Policy matching verified for vendor/version; no generic NAT/policy ordering assumed.
- [ ] IPv4, IPv6, VPNs, peerings, overlays, cloud routes, and alternate paths inventoried.
- [ ] Security zones, management plane exposure, logging, and IDS/IPS inspection paths reviewed.
- [ ] If object groups/dynamic tags change, **all referencing rules** inspected.
- [ ] Shadowed/overlapping rules, default actions, and session-state behavior evaluated.
- [ ] For BGP/OSPF, import/export, prefix limits, redistribution, and return paths reviewed.
- [ ] For NAT, pre/post-translation and connection tracking documented.
- [ ] Approved by right owners; four-eyes review on sensitive trust boundaries.
- [ ] Authorized user/automation identities, MFA/RBAC, and auditing checked.
- [ ] No secrets/private keys or passwords embedded in tickets/Git.

### 32.2. Pre-Deployment — Baseline and Rollback

- [ ] Running/committed/startup config snapshots captured from exact devices.
- [ ] Backups stored encrypted with RBAC and integrity checks.
- [ ] Restore procedure verified in a platform-compatible lab/staging environment.
- [ ] Management OOB/bastion recovery path confirmed independent of routes being altered.
- [ ] Commit-confirmed/timed rollback genuinely supported and tested if used.
- [ ] Change freeze/coordination active with teams deploying to overlapping systems.
- [ ] Implementer, observer, rollback authority, and escalation contacts assigned.
- [ ] Baseline RIB/FIB/VRF, NAT, firewall policies, HA, metrics, and log pipeline recorded.
- [ ] Positive tests for critical flows and negative tests for security invariants prepared.
- [ ] Canary/phased rollout or maintenance window sized to blast radius.
- [ ] Rollback triggers and decision criteria agreed with SRE/SOC/DB/app owners.

### 32.3. During Change Window — Safe Execution

- [ ] Verified exact device/cluster/environment/tenant before every action.
- [ ] Executed no commands outside reviewed scope without updated approval.
- [ ] Used candidate/staging/commit transactions where platform supports.
- [ ] Recorded actor, time, change ID, before/after effective config versions.
- [ ] Checked management/OOB right after steps touching routes/ACLs/AAA.
- [ ] Verified routing adjacencies, prefix import/export, RIB/FIB, and reverse paths.
- [ ] Verified NAT, session tables, firewall rule verdicts, and security inspection.
- [ ] Verified HA sync/roles and capacity; did not treat standby as old backup.
- [ ] Positive tests PASS for apps, DNS, IdP, syslog, backups, and management.
- [ ] Negative tests PASS for guest/Internet/unauthorized workloads, including IPv6.
- [ ] Did not treat dead-service timeouts as proof of firewall deny.
- [ ] Monitored SLOs, drop rates, latency, config drift, and log ingestion.
- [ ] Halted/rolled back on security regression or unintended blast radius.
- [ ] Confirmed commit only after all acceptance gates passed within window.

### 32.4. Post-Deployment — Verification, Auditing, and Cleanup

- [ ] Verified running/effective config post-commit on exact devices/nodes.
- [ ] App/business owner confirmed functionality and SLOs from representative sources.
- [ ] Security reviewer confirmed negative tests, scope, and zero bypass paths.
- [ ] Reconciled NAT/RIB/FIB/HA/session state and telemetry across monitoring window.
- [ ] Updated backups/version control/source of truth and reconciled drift.
- [ ] Audit logs retain approvers, implementers, timestamps, change IDs, and evidence.
- [ ] No temporary broad allows/emergency rules missing owners, expirations, or cleanup.
- [ ] Documented caveats: untested regions, missing IPv6 sources, sensor gaps.
- [ ] Scheduled maintenance HA/failover testing if needed without forcing ad-hoc failovers.
- [ ] Closed or transitioned accepted risks with owners and due dates.
- [ ] If rolled back, verified both service health **and** security invariants post-rollback.
- [ ] Post-change review focused on root cause and verifiable corrective actions.

**Key takeaway:** **Change control on routers and firewalls is a trust-boundary protection discipline, not configuration typing.** Pre-change requires **inventory, risk review, least privilege, peer approval, restorable config backups, and OOB recovery**; deployment requires **exact targets, right policy semantics, canary/transactions, monitoring, and positive/negative tests**; afterward requires **verifying effective data plane, HA/routing/NAT/session states, auditing, and cleaning up exceptions**. A path that works operationally while opening unintended permissions **is not a successful change**, and a rollback is trustworthy only once **both services and security controls** are verified.
