# Reviewing Unused Rules in Secure Network Operations

**Chapter:** Secure Network Operations Governance  
**Topic:** Reviewing Rules with No Traffic  
**Scope:** Firewall policies, ACLs, security groups, and equivalent network access controls across on-premises, VPN, and cloud environments.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why a rule recording no traffic is **not automatically** unnecessary.
2. Distinguish zero-hit, shadowed, redundant, expired, and overly broad rules.
3. Gather evidence from configurations, hit counters, flow logs, firewall logs, applications, CMDBs, and system owners.
4. Assess observation windows, log completeness, and effects of NAT, HA, IPv6, VPN, routing shifts, or policy changes.
5. Establish a change-control workflow to disable, monitor, and remove rules by risk tier with rollback readiness.
6. Produce auditable reports capturing evidence, owner sign-offs, test results, and disposition states.

Within the `SECURITY_NETWORK_SECURITY` module, this work connects directly to **least privilege**, network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, and intrusion monitoring: eliminating unneeded access paths while preserving business connectivity and emergency recovery paths.

> **Core principle:** “No traffic observed” is an observation within **a specific dataset and time window**, not absolute proof that a rule is useless. Never delete a rule solely because its hit counter reads 0.

## 2. Rules in Network Policy Context

A rule expresses a decision to allow, deny, or process traffic based on multiple attributes. On a stateful firewall, attributes typically include:

- Source/destination (CIDR, IP, address group, FQDN object, dynamic group, or tag).
- Source zone and destination zone; interface, VRF, or tenant where applicable.
- Service/protocol: TCP/UDP, ICMP, ports, application-ID, or L7 matching criteria.
- Action: allow/deny/drop/reject, log, inspect, redirect, or special handling.
- Precedence order, upstream rules, and implicit default rules.
- Active schedule, user/identity, device posture, conditions, or security profiles.
- NAT, VPN, routing, and stateful session state influencing how packets match.

A **rule with no remaining traffic** in this lesson means a rule for which, *within a clearly bounded observation set*, no matching new connections or sessions were recorded. Drawing the stronger conclusion—**the rule can be retired**—requires verifying business need and security impact.

### Commonly Confused States

| State | Practical Definition | Safe to Act Immediately? |
|---|---|---|
| **Zero-hit** | Rule counter on the observed device/VDOM/context equals 0 | Not yet; check counter reset time and scope |
| **No-log-match** | No matching records found in log stores for the queried window | Not yet; check logging config, sampling, retention, and filters |
| **Stale** | No observed usage across a sufficiently long window per policy | Queue for review; still requires owner confirmation |
| **Shadowed** | A higher-priority rule handles all traffic the lower rule could match in the same context | Cleanup candidate; requires rule-order and policy equivalence analysis |
| **Redundant** | Removing the rule does not alter the effective decision of the modeled policy | Verify semantic equivalence and logging impact |
| **Expired** | Rule expiration/exception deadline passed per approved change | Prioritize review; still check dependent systems |
| **Over-permissive** | Rule grants wider access than needed, possibly with heavy traffic | Narrow to intended scope; not an “unused” rule |
| **Unused security deny** | Deny rule showing zero hits during observation | Never auto-delete; may serve as proactive guard against rare threats |

A rule matched only a few times a year during disaster recovery drills can still be **vital**. Conversely, a rule with high hit counts driven by scans or unauthorized attempts is not automatically a valid business rule.

## 3. Why Review Unused Rules?

Accumulated legacy rules obscure the attack surface, increase mistakes during rule reordering, create permanent exceptions, and slow down operations. An allow rule from a user network to a management subnet might never record legitimate traffic yet still enable lateral movement if an attacker gains a foothold.

Benefits of review include:

1. **Reduced blast radius:** eliminates access paths no longer serving a function.
2. **Clearer segmentation:** allow rules accurately reflect approved inter-zone business flows.
3. **Fewer change errors:** reduces overlapping rules and cryptic exceptions.
4. **Stronger auditability:** ensures owners, review dates, evidence, and rationale exist.
5. **Cleaner operations:** makes logs, counters, and network documentation easier to reconcile.

Still, the goal is not “delete as many rules as possible”; the goal is **minimal, verifiable policy that preserves business continuity**.

## 4. Decision Model: From Evidence to Action

~~~mermaid
flowchart TD
    A["Inventory: rule + context + owner"]
    B{"Observation data trustworthy?"}
    C["Supplement logs/counters or mark UNKNOWN"]
    D{"Relevant hits in window?"}
    E["In use: check least privilege / scope"]
    F["No observed traffic: verify dependencies"]
    G{"Owner confirms? Rare schedule? Deny/DR rule?"}
    H["Keep + schedule next review"]
    I["Assess risk and propose change"]
    J["Backup config + approval + disable"]
    K{"Business / security checks PASS?"}
    L["Roll back, investigate root cause"]
    M["Monitor full period then remove"]
    A --> B
    B -- "No" --> C
    C --> B
    B -- "Yes" --> D
    D -- "Yes" --> E
    D -- "No" --> F
    F --> G
    G -- "Keep / unclear" --> H
    G -- "No longer needed" --> I
    I --> J
    J --> K
    K -- "No" --> L
    K -- "Yes" --> M
~~~

The decision path must preserve confidence levels for every determination. **UNKNOWN** is a valid outcome when logs are missing, counters reset, or owners have not confirmed. Never automatically convert `UNKNOWN` into `UNUSED`.

## 5. Preparing the Policy Inventory

Every rule needs enough context to pinpoint it in the installed policy:

| Field | Required Content |
|---|---|
| Device/context | Firewall name, cluster, virtual system/VDOM, tenant, or cloud account |
| Policy/rule ID | Stable rule identifier, policy package, configuration revision |
| Order / position | Evaluation order, priority, relationship to preceding rules |
| Source / destination | CIDR, address group, dynamic object, zone/interface |
| Service / app | Protocol, port, application-ID, URL/FQDN where applicable |
| Action / logging | Allow, deny, reject; logging enabled and log destination |
| NAT / route | Pre/post-NAT, route table, related VPN/overlay |
| Owner / purpose | Accountable team, ticket, flow diagram, creation date, expiration |
| Usage evidence | Hit count, last-hit timestamp, log/flow evidence, source and query window |
| Decision | KEEP / RESTRICT / CANDIDATE / UNKNOWN / DISABLE / REMOVE |

**Never rely on rule names alone.** For example, `allow-web-old` might still be referenced by objects or reused via templates. Reconcile against **enforced/installed policy**, not merely intended configuration in a management portal.

### Snapshot Capture and Time Standardization

Capture configurations and hit counters at the start of the window. Record timezone, NTP sync status, policy revision, active HA member, log retention, and query filters. Snapshots detect configuration changes occurring between measurements.

In multi-firewall environments, the same Rule ID or name is **not necessarily** the same rule; include at least `device/context/policy_version/rule_id`.

## 6. Evidence Sources and Their Limitations

### 6.1. Rule Hit Counters and Last-Hit

Hit counters are convenient yet **platform-dependent**:

- Some products count packets; others count sessions, connections, or policy evaluations.
- Some counters live in the dataplane, appear only on the active node, or record per device/member.
- Counters may reset on reboot, policy install, failover, firmware upgrade, or manual clear.
- Deny rule counters may increment from scans, retries, or unauthorized attempts, not legitimate demand.
- If a rule shows rising match counts without session logs, check logging settings and vendor counting rules.

If snapshot T1 shows counter 120 and T2 shows 125, **5 vendor-defined hit units** occurred in the window—not necessarily 5 application sessions. If T2 is smaller than T1, assume a **counter reset, overflow, or context switch**, and investigate rather than assuming negative traffic.

### 6.2. Firewall Traffic Logs and Session Logs

Logs provide source, destination, service, action, timestamp, bytes, user (if known), zone, and rule ID. When reviewing:

- Check whether logs fire at **session start or end**: long-lived sessions might not emit end logs yet.
- Logs may record only allows, only denies, only samples, or drop under pipeline congestion.
- Under centralized management, verify data from **all HA members** and all relevant policy contexts.
- Logs may be dropped by filters, wrong rule-ID mappings, retention shorter than the review window, or skewed clocks.
- A block logged on an upstream firewall does not mean a downstream rule is unneeded; traffic may simply have been stopped upstream during that window.

**Session tables** help spot active long-lived connections, especially when apps hold sessions open for hours/days and devices log only at session tear-down.

### 6.3. Flow Telemetry and Application Logs

NetFlow/IPFIX, VPC flow logs, NSG flow logs, proxy logs, VPN logs, DNS logs, load balancer logs, EDR, and application access logs provide corroboration. However, many flow logs **lack firewall rule IDs** and apply aggregation/sampling. Join using `5-tuple + timestamp + NAT mapping + context` or equivalent fields—never join blindly on destination IP.

| Source | Helps Answer | Cannot Prove Alone |
|---|---|---|
| Policy hit counter | Did the rule match according to displayed counters? | Which account/business app needed it; exact last-use time without history |
| Traffic/session log | Who connected where, when, and with what logged action? | Absolute completeness if sampling or drops occurred |
| Flow log | Did IP/port flows cross segments? | Exact permitting firewall rule if rule ID is absent |
| CMDB and service map | Which app/owner/operational pattern owns the flow? | Whether traffic actually occurred in the window |
| Change ticket | Why the rule was created and its expiration? | That the rule ceased being needed when the ticket closed |
| App logs/APM | Which feature connected or timed out? | That the firewall was the sole root cause |
| VPN/SD-WAN logs | Was the tunnel/backup path activated? | That a rule is unused outside tunnel-active windows |
| Firewall config/policy analysis | Is the rule shadowed, overlapping, or tied to shared objects? | That deletion is safe without verifying owners and rare flows |

### 6.4. Choosing an Appropriate Observation Window

For instance, an organization might use 30 days initially for ordinary systems, 90 days for infrequent links, and **one or more full business cycles** for quarterly/annual tasks; these are **illustrative thresholds**, not mandatory standards. Account for:

- Month-end, quarter-end, or year-end batch jobs, tax filings, and financial closes.
- Backups, restores, DR/failover drills, emergency tests, and OOB management paths.
- Maintenance windows, patching, certificate rotations, and vendor access.
- Backup network paths active only when a primary ISP, tunnel, or region fails.
- Seasonal traffic peaks, project launches, or marketing campaigns.
- Actual log retention and whether logging was previously disabled.

If logs retain only 7 days, never claim “zero traffic in 90 days” from that store. Scheduled counter snapshots, long-term archives, or drill records can supplement, provided the exact method is documented.

## 7. Technical Factors That Skew Conclusions

### 7.1. Rule Order, Shadowing, and Implicit Rules

A first-match firewall may evaluate an upper rule before reaching the rule under review:

~~~text
Rule 100: allow 10.20.0.0/16 -> 10.30.5.10 TCP 443
Rule 110: allow 10.20.8.0/24 -> 10.30.5.10 TCP 443
Rule 999: deny  any -> any
~~~

Suppose zone, user, schedule, application, NAT context, and security profiles of Rule 100 completely encompass Rule 110. Under **first-match** semantics, Rule 110 may be shadowed. Still, deleting Rule 110 requires checking audit intent, logging/inspection differences, planned policy changes, and policy-equivalence analysis. On platforms with different evaluation semantics, never apply first-match conclusions mechanically.

Do not confuse *zero hits* with *shadowed*: if both Rule 100 and Rule 110 have zero hits, no matching traffic occurred at all during the window.

### 7.2. NAT, Load Balancing, and Dynamic Addressing

Rules may match **pre-NAT** or **post-NAT** addresses depending on vendor and policy type. Always track both addresses when correlating flows. For example, clients see VIP `10.40.10.20` while the backend sits at `10.40.30.25`; querying logs for the backend IP can miss the rule matching the VIP.

FQDN objects, cloud tags, Kubernetes pod IPs, and DNS-backed lists shift over time. A rule showing “no traffic to an old IP” may still serve the current object.

### 7.3. HA, Standby Nodes, Failover, and Asymmetric Routing

Standby appliances normally carry no traffic, so zero hits is expected. Always check **counters/logs on the node actively forwarding traffic**, including across cluster failovers.

In active-active, ECMP, PBR, or SD-WAN setups, traffic may traverse another path and never touch the inspected firewall. Rarely used backup paths must be classified as **redundancy infrastructure**, not deleted for lack of hits.

### 7.4. IPv4, IPv6, ICMP, UDP, and Control Plane Flows

IPv6 often runs through separate policies; internal IPv4 and Internet IPv6 paths may diverge. TCP sessions are often easier to observe than some UDP or ICMP flows. DNS, NTP, DHCP relay, BGP/OSPF, VRRP, IPsec/IKE, and health checks may run infrequently yet carry severe outage impact if dropped.

Never rely on simple TCP probes to evaluate UDP/ICMP or control-plane rules. Pick protocol-appropriate diagnostics within authorized scope.

### 7.5. Deny Rules and Security Intent

A deny rule blocks **unwanted** behavior; zero hits in 90 days may simply mean blocked sources did not probe during that period. If the deny rule is deleted above a broader allow rule, effective protection changes. For deny rules, ask “does removing this rule alter the policy's security decision?” rather than “how high is the deny counter?”

Similarly, IDS/IPS signatures or WAF rules with zero triggers should not be deleted lightly: they may guard against rare yet severe attacks. Signature and threat-intel governance follows dedicated coverage, false-positive, and lifecycle criteria.

## 8. Recommended Operational Workflow

### Step 1 — Lock Scope and Timeframe

Define devices/contexts, installed policies, reviewable rule subsets, observation window, and data sources. Identify system owners, acceptable risk, freeze schedules, rollout windows, stop conditions, and recovery mechanisms.

Prioritize **allow rules between sensitive zones** (user → management, user → database, Internet → internal, application → data), where removing unneeded paths shrinks attack surface most—while preserving valid business flows and change compliance.

### Step 2 — Collect and Normalize Data

Export rules, object groups, rule order, hit counters, and last counter-reset timestamps (if known). Gather traffic/session logs across available retention; inspect for missing minutes/hours or dropped sources. Collect routing, NAT, VPN/HA context, and application dependency maps.

Where repeated counter snapshots are supported, store them cleanly:

~~~csv
observed_at_utc,device,context,policy_version,rule_id,counter_value,counter_unit
2026-11-01T00:00:00Z,fw-east,vsys1,rev21,120,125,sessions
2026-11-15T00:00:00Z,fw-east,vsys1,rev21,120,125,sessions
2026-11-01T00:00:00Z,fw-east,vsys1,rev21,135,0,sessions
2026-11-15T00:00:00Z,fw-east,vsys1,rev21,135,0,sessions
~~~

The data above is **fictional illustration**. Comparing counters requires the same device/instance, same policy revision, no reboots/resets, and the same counting unit. Never subtract counters if resets or calculation changes are suspected.

### Step 3 — Identify Candidates

A **review candidate** typically shows:

- Zero matching traffic across a business-appropriate window **with** verified, reasonably complete telemetry.
- No reliable recent last-hit, or evidence of shadowing/duplication in active policy.
- Expired tickets/exceptions, retired services, or owner closure requests.
- Dependency maps or inventory confirming the path no longer serves an active system.

Record confidence levels: **HIGH** (multiple independent sources + owner confirmation), **MEDIUM** (adequate logs/counters, lacking business tests), **LOW** (counters only or incomplete logs), **UNKNOWN** (conflicting or missing data). These levels reflect an **example team convention**, not a universal standard.

### Step 4 — Impact Assessment and Owner Sign-Off

Consult application, network, security, and DR/backup owners as relevant. Confirm:

1. Which business function does the rule permit or protect?
2. Does it run on rare schedules, seasonal cycles, or failover?
3. Do alternate paths, overlapping rules, or default policies alter the effect?
4. Does it affect compliance controls, data residency, vendor access, or audit obligations?
5. If disabled, will monitoring or test probes detect breakage immediately?

An unknown owner is a **governance risk**, not proof a rule is unneeded. Escalate and secure authorized decisions before modifying live rules.

### Step 5 — Classify and Approve

| Disposition | Typical Criteria | Action |
|---|---|---|
| `KEEP` | Valid traffic or approved DR/emergency path | Update owner, purpose, and review schedule |
| `RESTRICT` | Rule needed, yet source/destination/service is overly broad | Propose narrower rule; test in separate change |
| `CANDIDATE` | No observed usage, complete telemetry, owner confirms no dependency | Prepare change with trial disable and rollback |
| `UNKNOWN` | Missing logs, uncertain mapping, unconfirmed owner | Keep unchanged; gather evidence first |
| `DISABLED_MONITORING` | Disabled within approved monitoring window | Observe app/network/incidents before deletion |
| `REMOVED` | Monitored full cycle with zero issues and sign-off | Delete with archived config version and post-check |

### Step 6 — Execute Under Change Control

Safe sequence:

1. Capture/export running config, policy version, rule UUID, object references, and verified backup.
2. Confirm implementer, approvers, change window, and observers.
3. Define pre/post functional tests (connectivity, auth, transactions, DR if relevant).
4. Before disabling, analyze interactions with rule order, default deny, NAT, and adjacent zones.
5. **Disable** only the approved rule if the platform supports disabling with quick rollback; never disable unrelated rule groups simultaneously.
6. Run positive tests from authorized endpoints; watch deny logs, timeouts, retransmissions, app errors, VPN status, and alerts.
7. Wait through an observation window matching usage cycles; one quiet night is insufficient for month-end jobs.
8. Once confirmed safe and approved, delete the rule; verify policy **install/commit** in the right context and update inventory/tickets.

Some platforms lack a distinct disable state or treat disable differently from delete. Follow platform-supported change mechanics with snapshots and rollback; never flip action to `deny` or add blocks without impact analysis.

### Step 7 — Post-Check and Change Closure

Read back policy after commit to verify the target rule is disabled/removed, no unintended rule-order shifts occurred, policy installed across all nodes/regions, and monitoring stays clean. Archive evidence, change ID, owner, next review date, and application confirmations.

## 9. Scenario Example: Legacy SSH Allow Rule

Suppose a firewall between operations and server zones holds:

| Rule ID | Source | Destination | Service/Action | Observation History | Owner |
|---|---|---|---|---|---|
| 120 | `10.40.20.0/24` (jump subnet) | `10.40.30.10` (app server) | TCP 22/allow | Daily legitimate SSH | Ops |
| 135 | `10.40.10.0/24` (user subnet) | `10.40.30.10` | TCP 22/allow | Zero hits in 90 days (complete data) | Unknown |
| 150 | `10.40.20.0/24` | `10.40.30.20` (backup server) | TCP 22/allow | Zero hits in 90 days | Backup/DR |
| 190 | Any | `10.40.30.0/24` | TCP 22/deny | Zero hits in 90 days | Security |

**Rule-by-rule analysis:**

- **120:** actively used. Review privilege scope and admin protocols, not an unused rule.
- **135:** review candidate. Verify migration to the jump host, identify owner, check NAT/zone mapping, then disable via approved change.
- **150:** reserved for DR or infrequent backups. Zero hits alone prove nothing; verify backup/restore/DR tests and obtain backup team confirmation.
- **190:** protective deny rule establishing a security boundary. Never delete because counter = 0; evaluate policy equivalence and security intent.

Suppose Rule 135 originated when engineers SSHed directly from workstations; now all valid sessions traverse jump subnet Rule 120. Once the owner confirms the legacy workflow retired, operations may **disable Rule 135 and monitor across a maintenance cycle**. If error-free and approved tests pass, delete Rule 135 in a subsequent documented change. This example does not imply every environment shares the same policy.

## 10. Log Query Analysis: From No-Hit to Candidate

### 10.1. Assumed Schema

Assume a SIEM holds a normalized `FirewallTraffic` table:

| Field | Meaning |
|---|---|
| `TimeGenerated` | UTC event timestamp |
| `DeviceId` | Logging firewall |
| `ContextId` | Context/vsys/tenant |
| `PolicyVersion` | Policy revision if available |
| `RuleId` | Matched rule identifier |
| `Action` | Allow / Deny |
| `SourceIp`, `DestinationIp` | IPs formatted per unified NAT schema |
| `DestinationPort`, `Protocol` | Observed service |
| `LogType` | Session start/end, policy match, or other type |

This is an **example table**, not a default schema for Azure, Splunk, Elastic, Palo Alto, Fortinet, or any specific vendor. Map field names, actions, and semantics before running in a live SIEM.

### 10.2. Counting Observed Logs per Rule

Example KQL query over normalized data:

~~~kusto
let startTime = datetime(2026-08-01T00:00:00Z);
let endTime   = datetime(2026-11-01T00:00:00Z);
FirewallTraffic
| where TimeGenerated >= startTime and TimeGenerated < endTime
| where DeviceId == "fw-east" and ContextId == "vsys1"
| where Action == "Allow"
| summarize ObservedLogRecords = count(),
            LastObservedUtc = max(TimeGenerated),
            DistinctSources = dcount(SourceIp),
            DistinctDestinations = dcount(DestinationIp)
    by DeviceId, ContextId, PolicyVersion, RuleId
| order by ObservedLogRecords asc
~~~

This returns only rules with **at least one matching record** during the query window. To find rules with **0 records**, left-join against the full installed rule inventory; never interpret absence from query results as proof a rule is unused.

Note also: filtering `Action == "Allow"` excludes deny rules even if they recorded hits. Query filters and log semantics must match the analytical question.

### 10.3. Joining Inventory to Produce a Review List

~~~kusto
// RuleInventory: snapshot of installed rules with PolicyVersion
let startTime = datetime(2026-08-01T00:00:00Z);
let endTime   = datetime(2026-11-01T00:00:00Z);
let matches =
    FirewallTraffic
    | where TimeGenerated >= startTime and TimeGenerated < endTime
    | where DeviceId == "fw-east" and ContextId == "vsys1"
    | summarize ObservedLogRecords = count(),
                LastObservedUtc = max(TimeGenerated)
        by DeviceId, ContextId, PolicyVersion, RuleId;
RuleInventory
| where DeviceId == "fw-east" and ContextId == "vsys1"
| where Action == "Allow"
| join kind=leftouter matches on DeviceId, ContextId, PolicyVersion, RuleId
| extend ObservedLogRecords = coalesce(ObservedLogRecords, tolong(0))
| where ObservedLogRecords == 0
| project DeviceId, ContextId, PolicyVersion, RuleId,
          Source, Destination, Service, Owner, ObservedLogRecords
~~~

**Prerequisites:** `RuleInventory` accurately reflects installed rules in that policy/context, `PolicyVersion` is normalized, and logs suffered no drops. If policy changed mid-window, split intervals by version or use stable rule IDs with verified mapping. Queries produce only **no-log candidates**; business and security reviews remain mandatory.

### 10.4. Handling Incomplete Logs

Record the limitation explicitly:

~~~yaml
rule_id: "135"
device: fw-east
context: vsys1
observation:
  start_utc: "2026-08-01T00:00:00Z"
  end_utc: "2026-11-01T00:00:00Z"
  traffic_logs: 0
  hit_counter_delta: unknown
  logging_coverage: partial
  reason: "4 days of logs missing; one HA member unverified"
classification: UNKNOWN
next_action: "Backfill logs and confirm with owner"
~~~

This is far better than marking `unused = true` when evidence is incomplete.

## 11. Risk Classification and Remediation Prioritization

Build a prioritization matrix **for review**, never for automated deletion:

| Impact If Rule Abused | Certainty Unused | Priority | Approach |
|---|---|---|---|
| Very high: Internet/user → management, database, domain services | High | Early controlled review/change | Owner sign-off + path testing + observation |
| Very high | Low | Gather evidence early | Do not auto-disable due to service risk |
| Low: internal flow reading public service | High | Batch into periodic cleanup | Optimize via standard workflow |
| Low | Low | Backfill ownership/logging | Avoid unsubstantiated changes |
| Deny/DR/backup/security rule | Even with zero hits | Evaluate by specialized function | Exclude from automatic removal queues |

**The risk of keeping a rule** is unnecessary exposure to abuse. **The risk of removing a rule** is disrupting business, recovery, or security protection. Document both risks separately in every change.

Internal scoring across `Exposure`, `Criticality`, `EvidenceQuality`, and `ChangeRisk` can help triage, yet never multiply fields into one magic “risk score” to auto-delete high-scoring rules.

## 12. Change and Rollback Planning

### 12.1. Minimum Change Request Content

~~~text
Change: NET-FW-2026-041
Environment: lab / staging / production (state exact)
Device/context: fw-east / vsys1
Policy revision: rev21
Rule ID/UUID: 135 / [actual ID]
Action: Trial disable -> monitor -> consider removal

Reason: No valid sessions observed over sufficient window; owner confirmed
Evidence: Counter snapshots, query ID, log coverage, service map, ticket
Owner approval: [team / person / timestamp]
Security review: [person / timestamp]
Scheduled window: [UTC]

Pre-check: Export config, record order/NAT/object references, test app
Expected impact: No valid flows rely on this rule
Post-check: Test app, firewall denies, VPN, monitoring, tickets/incidents
Abort thresholds: Service errors, backup/DR failures, unexplained anomalies
Rollback: Re-enable exact UUID/rule + exact order/policy + verify install
Success criteria: Services and security controls stable across approved window
Evidence location: [authorized repo, link/ID without secrets]
~~~

### 12.2. Verifying Effective Rollback

Rollback is more than reverting one CLI command. Centralized managers may need commit/push to multiple devices; HA firewalls require config sync verification; cloud environments require confirming policy propagation across all regions. Re-verify connectivity, logs, and app behavior after rollback.

If a rule was deleted instead of disabled, restoration must preserve **exact rule order and object/NAT bindings**. A rule with identical fields placed at a different priority position can behave dangerously differently.

## 13. Useful Operational KPIs

Measure the **review process** with clear denominators:

| KPI | Formula / Interpretation | Caveats |
|---|---|---|
| `Inventory coverage` | Rules with owner, purpose, review date / total rules in scope | Measures metadata quality, not traffic |
| `Evidence coverage` | Rules with reliable window data / total rules evaluated | Report `UNKNOWN` separately |
| `Candidate rate` | Rules nominated for review / total rules evaluated | Never label as “confirmed useless rules” |
| `Validated removal rate` | Rules removed after sign-off & soak / eligible candidates | Break out deferred rules and reasons |
| `Rollback rate` | Changes rolled back / changes executed | Analyze causes; never suppress errors to lower rate |
| `Post-change incidents` | Incidents linked to rule changes during observation | Requires change timestamps and root-cause analysis |
| `Exception expiry compliance` | Expiring rules reviewed on time / total rules with expiry | Valuable for temporary grants |

Example: out of 500 reviewed rules, 80 showed no logs; 60/80 had adequate data and owners, 30 entered trial disable, 18 were removed post-soak, and 12 stayed for DR/rare schedules. Report **80 no-log**, **30 approved for trial disable**, and **18 successfully removed**—never “optimized 80 rules.”

## 14. Coordinating with SOC, Applications, and Network Teams

Firewall changes affect IDS/IPS, VPNs, DNS, and monitoring visibility:

- **Network operations:** confirms rule order, NAT, routing, HA, and policy install state.
- **Security/SOC:** assesses exposure/blocking risk, verifies logs and anomalies, prevents removing defensive controls.
- **Application owner:** confirms whether business flows remain active or retired; runs smoke tests.
- **Platform/cloud team:** checks cloud SGs/NSGs/NACLs, peering, transit gateways, service endpoints, and cloud policies.
- **Backup/DR owner:** verifies rarely used restore/failover paths, especially after segmentation edits.
- **Change manager/on-call:** approves, schedules windows, tracks incidents and rollbacks.

When multiple layers inspect a flow (cloud SG → internal firewall → host firewall), zero hits at one layer does not prove the rule is unneeded if an upstream layer dropped traffic or a temporary route hid it. Map the end-to-end path before changing anything.

## 15. Common Pitfalls and Remedies

| Pitfall | Consequence | Fix |
|---|---|---|
| “0 hits means useless” | Deletes rare DR, backup, or failover paths | Cover full business cycles; confirm owners and rare schedules |
| Reading logs from only one HA node | Misses traffic traversing the peer | Check active/standby members and failover timestamps |
| Querying one week of logs and claiming three months | Overclaims beyond evidence | State retention length and missing intervals explicitly |
| Forgetting NAT/FQDN or IPv6 | Mis-maps rules to flows | Check policy semantics, object expansion, and dual-stack |
| Using allow-only queries to judge deny rules | Deny rules look “unused” | Analyze by action and policy equivalence |
| Deleting batches of unrelated rules together | Cannot isolate which rule caused an outage | Use small batches with individual evidence and rollback |
| Keeping legacy rules with no owner | Accumulates overly broad access | Escalate, assign accountability, and enforce review deadlines |
| Deleting rules while leaving broken object references | Drift or deployment errors | Check object references pre/post |
| Treating every hit as valid business traffic | Keeps permissions alive due to scanners | Reconcile app, user, timing, and behavior |
| Pinging once after disabling | Misses long-interval jobs and dependencies | Run smoke tests, monitoring, and full soak windows |

## 16. Practice Exercise

**Scenario:** An enterprise segmentation firewall contains:

- `A10`: User VLAN → App server TCP/443; 150,000 valid session logs / 30 days.
- `A20`: User VLAN → App server TCP/22; 0 logs / 90 days, logging verified complete, owner unknown.
- `A30`: Management VLAN → backup server TCP/22; 0 logs / 90 days, used only during December DR drills.
- `D40`: Guest VLAN → internal database TCP/1433 deny; 0 hits / 90 days.
- `A50`: App server → DNS resolvers UDP/53; counter increments, yet zero traffic logs because logging is disabled.

**Questions:**

1. Which rules are genuine no-traffic review candidates? Which should be kept by function?
2. To disable `A20`, what evidence and approvals are still missing?
3. Why must `D40` not be deleted merely for zero hits?
4. For `A50`, is “no remaining traffic” true? What else must be collected?
5. Design a change covering pre-checks, smoke tests, observation duration, and rollback for `A20`.

**Suggested answers:**

- `A10` is active; `A20` is a *review* candidate lacking an owner; `A30` is a rare DR path; `D40` is a protective deny rule; `A50` shows signs of use, requiring counter-semantics checks and DNS/flow telemetry.
- `A20` lacks system owner confirmation, verification that administration migrated to a jump host, rule-order/NAT checks, and an approved change record.
- Deleting `D40` could expose the database to Guest traffic if a broader allow rule exists below it or another policy later changes.
- `A50`'s counter increases, so absence of logs does not mean absence of traffic; inspect logging policy, DNS query logs, flow logs, and app sources.
- Plan for `A20`: capture baseline/backup, obtain approvals, disable in an approved window, verify SSH still works via the authorized admin path and user subnets do not need direct SSH, monitor errors/deny logs over an appropriate soak period, and roll back on unexplained impact.

## 17. Practical Checklist

Before scheduling a rule for removal, verify:

- [ ] Exact `device/context/policy_version/rule_id` and action are identified.
- [ ] Running policy snapshot and hit counters with observation timestamps exist.
- [ ] Log retention, sampling, source completeness, and counter reset history are understood.
- [ ] NAT, rule order, object groups, HA, IPv4/IPv6, and flow direction are reconciled.
- [ ] Apps, seasonal batch jobs, VPN, backups, DR, and emergency admin paths are checked.
- [ ] Authorized owner confirmed purpose and zero remaining dependencies.
- [ ] Security impact of removing allow/deny rules alongside default policy is analyzed.
- [ ] Change ticket, disable plan, monitoring, stop criteria, and rollback exist.
- [ ] Post-checks ran, full soak period completed, and evidence archived.
- [ ] Post-removal policy install/commit and inventory updates are verified.

## 18. Summary

Reviewing unused rules is **evidence-based network access lifecycle management**. Combine hit counters, logs, topology, NAT/HA, business calendars, and owner confirmations to distinguish rarely used rules from obsolete ones. Follow **observe → validate → approve → disable → monitor → remove**, with controlled blast radius and rollback readiness. The outcome is a tighter, more auditable policy that safeguards both daily operations and incident recovery.
