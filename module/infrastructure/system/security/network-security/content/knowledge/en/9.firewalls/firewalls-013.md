# Rule sprawl in firewalls: identification, assessment, and control

## 1. What is rule sprawl?

**Rule sprawl** is the phenomenon where network access control rules are continually added, duplicated, or widened without mechanisms for review, consolidation, and decommissioning. Over time, a rulebase accumulates **duplicate**, **overlapping**, **shadowed**, **redundant**, **stale**, or **overly permissive** rules. Operators struggle to answer simple questions: *which sources can access which assets, over which protocols, and why does that permission exist?*

This issue can emerge across Internet perimeter firewalls, internal inter-VLAN firewalls, host firewalls, VPN policies, cloud firewalls, security groups, network ACLs, or microsegmentation policies. It is both a technical problem (rule evaluation, routing, NAT, connection state) and a governance problem (ownership, access-granting processes, exception expirations, auditing).

In the **SECURITY_NETWORK_SECURITY** module, curbing rule sprawl directly supports **network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, Wi-Fi, and cloud infrastructure**. An unmanageable rulebase can mean a "default deny" architecture on paper fails to reflect actual reachable paths, or a minor edit triggers a critical outage.

**Lesson objectives:**

- Accurately distinguish the forms of rule sprawl and their effects on effective access.
- Understand rule order, match conditions, and differences among first-match firewalls, security groups, and NetworkPolicies.
- Build a rule inventory tied to assets, business needs, owners, and evidence.
- Weigh the risks of keeping vs. retiring individual rules without relying solely on hit counts.
- Plan rule consolidation with **ALLOW/DENY** testing, monitoring, and rollback.
- Prevent sprawl from recurring via lifecycle governance, policy as code, and periodic reviews.

> **Key point:** a rulebase with fewer rules is not automatically safer; a single `ALLOW ANY → ANY` rule can be far riskier than dozens of tightly scoped rules. The goal of optimization is **effective privileges matched to real need**, explainable and verifiable.

## 2. What conditions does a firewall rule describe?

| Attribute | Example | Audit question |
|---|---|---|
| **ID / rule name** | FW-APP-014 | Does it have an identifier searchable across logs, tickets, and change history? |
| **Source** | App subnet, VPN group, workload identity | Is it narrowed to the exact principals needing access? |
| **Destination** | orders-db, DATA net, service group | Does the rule open unrelated sensitive assets? |
| **Protocol / port** | TCP/5432, UDP/TCP 53 | Is `any` used instead of the exact required protocol? |
| **Direction / security zone** | APP → DATA, egress | Does actual traffic traverse the right enforcement point? |
| **Action** | ALLOW, DENY, REJECT | When multiple rules match, which action actually executes? |
| **Order / priority** | Rule 10 before rule 20 | Does an earlier broad rule shadow a specific rule? |
| **NAT / routing** | Pre- and post-DNAT IPs | Which addresses does the appliance see at its match stage? |
| **Extended conditions** | User, app, schedule, tag | Do two rules with identical IP/port differ on other conditions? |
| **Observability** | Allow/deny logs, hit counters | Over what window were metrics collected, and were they throttled or reset? |
| **Lifecycle** | Owner, ticket, expiration date | Why does the rule exist and when must it be reviewed? |

You cannot evaluate security solely from **one** appliance's rule table. A connection also depends on routing, other firewalls along the path, NAT, load balancers, host policies, cloud security groups, and identity controls. An ALLOW on one firewall does not prove the target service is listening; a DENY on firewall A has no effect if packets take another path.

## 3. Six major manifestations of rule sprawl

### 3.1. Duplicate: exact duplication

Two rules share the same match scope, same action, and equivalent additional conditions. In ordered firewalls, the second rule may never be selected because the first handles the traffic. Still, compare **zones, identity, logging, schedules, NAT, and security profiles** completely before declaring an exact duplicate.

### 3.2. Overlap: intersecting traffic sets

~~~text
ALLOW  10.20.0.0/16  -> 10.30.0.0/16  TCP/5432
ALLOW  10.20.10.0/24 -> 10.30.10.15  TCP/5432
~~~

The lower rule describes a subset of the upper rule if all other conditions match. Overlap is not always a bug: it can be intentional during application migrations. Without clear rationale, however, operators cannot tell which policy is authoritative or when legacy rules can retire.

### 3.3. Shadowed: obscured by earlier rules

On **first-matching-rule** firewalls, an earlier rule can match **all** traffic targeted by a later rule, preventing the later rule from ever firing:

~~~text
10  ALLOW  10.10.0.0/16  -> 10.30.0.0/16  ANY
20  DENY   10.10.50.0/24 -> 10.30.10.15   TCP/5432
~~~

A connection from `10.10.50.21` to `10.30.10.15:5432` hits rule 10 first and is **ALLOWED** if zones, schedules, NAT, and identities match. Rule 20 is completely shadowed in this model. When only **part** of a later rule's traffic is covered, that is **partial shadowing**.

### 3.4. Redundant: superfluous to effective outcome

A rule is a redundancy candidate when deleting it **leaves allow/deny verdicts unchanged** for the evaluated traffic set. For example, a specific explicit DENY may be redundant with default deny. Even so, a specific rule may be kept deliberately for **logging, audit clarity, or a safeguard against future edits**. Behavioral equivalence on ALLOW/DENY alone is insufficient if the rule serves secondary functions.

### 3.5. Stale/orphaned: outdated or ownerless

Rules for expired partner contracts, migrated server IPs, closed pilot projects, overdue maintenance exceptions, or rules with no owner. **Zero hits in 30 days does not prove a rule is unneeded**: failover, backups, quarter-end jobs, or emergency recovery occur infrequently. Verify against business calendars and adequate observation windows.

### 3.6. Overly permissive: granting excess reach

Notable examples include **Internet → internal management**, **guest Wi-Fi → DATA**, **VPN → all subnets**, **APP → Internet ANY**, or opening all ports when one service suffices. A `source=any` rule for a public reverse proxy may be valid by design; evaluate against **destination, function, compensating controls, and business intent** rather than blindly flagging every `ANY`.

| Manifestation | Primary risk | How to verify |
|---|---|---|
| Duplicate | Harder maintenance, fragmented metadata | Compare every condition and side effect |
| Overlap | Unpredictable effective privileges | Compare source, dest, service, zone sets, and priority |
| Shadowed | Blocking rules can be neutralized | Simulate order and test live connectivity |
| Redundant | Unnecessary complexity | Check behavior change upon removal, including logs |
| Stale | Permissions outlive business need | Cross-check owner, tickets, batch/DR calendars, and logs |
| Overly permissive | Broad exposure, lateral movement | Audit against business matrix and protected assets |

## 4. Why rulebases bloat over time

Rule sprawl rarely comes from one single edit. It accumulates from hundreds of small decisions:

1. **Temporary openings never closed:** during an incident, operations opens a whole subnet without expiration dates or accountable owners.
2. **One-way provisioning:** tickets exist to open ports on deployment, with no decommissioning step when apps retire.
3. **Unverified config copying:** rules copied from staging to production carry mismatched addresses or scopes.
4. **Address and platform churn:** servers move to cloud, load balancers change, or services rename while old IPs/groups stay behind.
5. **Missing asset inventory:** nobody knows which service a rule supports, so nobody dares delete it.
6. **Ungoverned object groups:** proliferating near-duplicate address groups or bloated shared groups.
7. **Multiple enforcement points:** physical firewalls, cloud SGs, NACLs, host firewalls, and Kubernetes NetworkPolicies all control traffic without a unified view of effective access.
8. **Measuring the wrong goal:** checking only "the app connects" while skipping tests for prohibited paths.
9. **No version tracking or reviews:** missing diffs, owners, expirations, or positive/negative pre-deploy tests.

A sound process governs **the full lifecycle**: request → approval → deployment → verification → review → retirement.

## 5. Security, operational, and audit consequences

### 5.1. Risk to assets

If an employee workstation is compromised and USER is allowed into DATA on many ports, attackers can use those paths to discover additional targets. If a partner VPN account can reach the management network, credential compromise widens blast radius. **Segmentation and default deny** work only if exceptions do not quietly reopen intended boundaries.

In threat modeling, evaluate **target sensitivity**, **source trust**, **path abuse potential**, **dependencies**, and **detection/recovery capability**. A rule for critical DNS/IdP may be vital despite low volume; an Internet-to-admin rule warrants urgent review even as a single entry.

### 5.2. Operational risks

- Reading policies and tracing why a flow is permitted becomes slow and error-prone.
- New rules can accidentally shadow older denies or permit unintended hosts.
- Removing rules without verification can break backups, DR, logging, DNS, authentication, or core business apps.
- Change reviews, audits, and incident response drag out without clear owners and evidence.
- Overly complex rulebases **can** tax resources, commit times, or optimization tables depending on platform—though there is no universal law that "every extra rule drops throughput."

### 5.3. Impact on monitoring

IDS/IPS and SIEM tools can see anomalous traffic without inherently knowing **why the firewall permitted it**. Without rule IDs in logs, pre-/post-NAT context, and policy versions, investigators struggle to link packets to authorization decisions. Conversely, logging every deny without limits can overwhelm collectors: tune key events, counters, and retention carefully.

## 6. Case study: a broad allow rule shadowing a deny rule

### 6.1. Hypothetical network

| Zone | Illustrative range / IP | Purpose |
|---|---|---|
| USER | 10.10.0.0/16 | Employee workstations |
| GUEST | 10.10.50.0/24 | Guest devices, IP-wise inside USER range |
| APP | 10.20.10.0/24 | Business applications |
| DATA | 10.30.0.0/16; DB = 10.30.10.15 | Sensitive databases |
| MGMT | 10.40.0.0/24; bastion = 10.40.0.10 | Administrative access |
| VENDOR | 198.51.100.0/24 | Support partner in hypothetical model |

Business requirements: only APP calls **DB TCP/5432**; USER and GUEST must not reach DB directly. Partners reach the bastion only when approved and meeting identity conditions.

~~~mermaid
flowchart LR
    U["USER / GUEST"] -. "Must DENY to DATA" .-> DB["DATA: Database"]
    A["APP: API"] -->|"ALLOW TCP/5432"| DB
    V["VENDOR"] -. "Temporary access needing verification" .-> B["MGMT: Bastion"]
~~~

### 6.2. Existing rulebase

~~~text
# Pseudocode - FIRST MATCH firewall, top-down.
# Not a configuration directly runnable on an appliance.

ID  ACTION  SOURCE             DESTINATION        SERVICE     PURPOSE
10  ALLOW   10.10.0.0/16       10.30.0.0/16       ANY         Temporary opening from last year
20  DENY    10.10.50.0/24      10.30.10.15        TCP/5432    Block GUEST to DB
30  ALLOW   10.20.10.0/24      10.30.10.15        TCP/5432    APP connects to DB
35  ALLOW   10.20.10.0/24      10.30.10.15        TCP/5432    Duplicate from another ticket
40  ALLOW   198.51.100.0/24   10.40.0.10         TCP/22      VENDOR maintenance
99  DENY    ANY                ANY                ANY         Block remaining
~~~

**Analysis:**

1. Rule **10** lets USER reach all of DATA on any service, far exceeding requirements.
2. Rule **20** is shadowed because GUEST is a subset of USER, DB is a subset of DATA, and TCP/5432 falls inside ANY. Under first-match with equivalent other conditions, GUEST → DB **hits rule 10 first and is allowed**.
3. Rule **35** may duplicate/be shadowed by rule 30 if other attributes (zone, identity, logging, schedule, security profile) also match.
4. Rule **40** looks stale given its old project label, yet you must check with its owner, contract, and maintenance schedule before retiring.
5. Rule **99** cannot rescue a rulebase if traffic already matched a broad Allow higher up.

This shows why **seeing a DENY in configuration is insufficient proof that a path is blocked**.

### 6.3. Target rule set after review

~~~text
# Target illustration, not an immediate drop-in for production.

ALLOW  APP -> DB TCP/5432
ALLOW  explicit legitimate dependencies: DNS, IdP, telemetry, backups, approved admin
DENY   USER/GUEST -> DATA (explicit rule where dedicated logging is needed)
DENY   all remaining unapproved NEW connections per policy
~~~

Action steps:

- Confirm no valid flows still depend on rule 10, then **narrow or revoke the broad permission**.
- Consolidate rules 30/35 only after confirming all conditions and logging requirements match.
- Check owner and expiration of rule 40; if obsolete, retire via change management.
- Test APP → DB (ALLOW), USER → DB (DENY), GUEST → DB (DENY), plus business dependencies.
- Document new vs. existing session states, NAT, IPv4/IPv6, and live paths.

## 7. Differences across firewall models

Never apply one uniform "top rule shadows bottom rule" algorithm across all platforms.

| Platform | Typical behavior | Rule sprawl analysis approach |
|---|---|---|
| **First-match** firewall | First matching rule determines action | Analyze ordering, full/partial shadowing |
| **AWS Security Group** | ALLOW rules only, stateful; permissions across attached SGs merge additively | Look for broad allows and overlaps; no trailing explicit deny concept |
| **AWS Network ACL** | Ordered ALLOW/DENY, stateless | Audit rule numbers and return-direction ephemeral-port rules |
| **Azure NSG** | Priority-ordered ALLOW/DENY plus default rules; stateful | Inspect effective rules per subnet/NIC, direction, and priority |
| **Kubernetes NetworkPolicy** | ALLOW permissions across policies selecting a Pod merge additively when CNI enforces; isolation per ingress/egress | Inspect all selectors, directions, and policies matching workloads; naming a policy "deny" confers no block precedence |
| **nftables/iptables** | Depends on chains, hooks, jumps, priorities, rules, and state | Trace datapath across all relevant tables and chains |
| Firewalls with **identity/app/time conditions** | Conditions beyond IP and port | Avoid labeling rules duplicate solely because IPs/ports match |

Real firewalls may evaluate policies pre- or post-NAT/routing depending on hardware/software. Platforms may also use FQDN objects, dynamic address groups, multiple zones, and L7 inspection tiers. Overlap-detection tools must understand the **effective configuration** of that exact platform.

## 8. Metrics for spotting sprawl

### 8.1. Governance metrics

| Metric | Calculation / capture | Limitation |
|---|---|---|
| Active rule count | Count enabled rules per policy/device and environment | Complex networks may legitimately need many rules |
| Rules missing owner | Rules lacking an accountable team | Missing owner does not prove a rule is useless |
| Rules missing purpose/ticket | No business justification or approval record | May reflect an out-of-date CMDB |
| Overdue rules | Temporary exceptions past review date | Must verify before deleting |
| Duplicates / overlaps / shadows | Condition-set analysis per platform | May depend on dynamic groups, NAT, schedules, and order |
| Overly broad rules | Access exceeding approved flow matrix | Account for valid public-facing services |
| Low-hit rules | Hit stats and last-hit over observation window | Watch for counter resets, log sampling, and rare jobs |
| Test PASS rate | Positive/negative tests against matrix | Meaningless if sensitive flows are omitted |
| Change cycle time | Request to deployment and verification | Never speed up by skipping reviews |

**Quantitative example:** out of 240 active rules, 36 lack a clear owner:

~~~text
Missing-owner rate = 36 / 240 × 100 = 15%
Owned rate         = 204 / 240 × 100 = 85%
~~~

That 15% reveals a **governance accountability gap**, not that 15% of rules are dangerous or safe to delete. Prioritize remediation by asset sensitivity and exposure.

### 8.2. Why hit count alone is not enough

**0 hits over 30 days** is solely an investigative trigger. Some connections run only during DR tests, month/quarter-end backups, failovers, or emergency response. Counters reset on commits/failovers, logs may be sampled, shadowed rules show 0 hits, and existing stateful sessions may not increment NEW-session counters.

Treat hit counts only to nominate **review candidates**, then verify business need with owners, job calendars, effective configs, and supplemental telemetry. Never treat a single timeout or zero counter as proof of safe retirement.

## 9. Step-by-step rulebase review methodology

### Step 1 — Lock scope and policy version

Identify firewalls, cloud accounts, VPCs/VNets, segments, policy packages, environments, and snapshot timestamps. Mark enabled/disabled rules, policy attachments, uncommitted edits, address groups, and identity-based rules. Design docs and diagrams are starting points, yet must be reconciled against **running/effective configurations**.

### Step 2 — Export rules with objects and paths

Export configs with **ID, order, source, destination, service, action, zone, NAT, identity, logging, and hit count**, then join with CMDB/IPAM, firewall logs, flow logs, change tickets, and system owners. A rule table without knowing what addresses an object group holds cannot produce reliable overlap checks.

### Step 3 — Normalize before comparing

Expand IP/subnet ranges, IPv4/IPv6, port ranges, service aliases, schedules, object groups, and condition layers. Classify pairs as:

- Identical.
- One is a subset of the other.
- Partially intersecting.
- Disjoint.
- Similar-looking yet residing in different zones or policy tiers.

**Note:** expanding dynamic groups captures only the current state; membership can change later. Record object versions/sources to catch future permission creep.

### Step 4 — Classify candidates

Label **duplicate, shadowed, overlap, stale, overly permissive, orphaned** with supporting evidence. Rules absent from logs warrant deeper checks rather than hasty deletion. Rules touching DATA/MGMT or opening access from Internet/guest/partners merit top impact priority.

### Step 5 — Confirm with owners

Each rule must answer **who needs it, why, where, when, and with what privileges**. If owners are missing, trace change history, app owners, IaC configs, and vendors. For rare flows, schedule verification during the next appropriate window.

### Step 6 — Design target policy and evaluate change risk

Scope privileges **by application/resource pair**, eliminate unnecessary ANY, and preserve DNS, IdP, VPN, logging, backups, and admin paths. Weigh both risks: **keeping excess access** vs. **breaking active dependencies**. Prepare rollback plans and change approvers.

### Step 7 — Test, roll out, and verify

Run **positive tests** (valid flows) and **negative tests** (must-block flows) from exact sources/targets with logs/captures at the enforcement point. Roll out in small scopes, track app metrics, and monitor post-change. Update inventories, tickets, policy versions, owners, and review dates.

~~~mermaid
flowchart TD
    A["Export policies + objects + NAT/zones"] --> B["Normalize condition sets"]
    B --> C["Detect duplicates, overlaps, shadows"]
    C --> D["Link owners, logs, and purpose"]
    D --> E["Assess risks and dependencies"]
    E --> F{"Sufficient evidence to change?"}
    F -- "Not yet" --> G["Gather data and confirm with owner"]
    G --> E
    F -- "Yes" --> H["Design target policy + rollback"]
    H --> I["Test allow/deny and roll out incrementally"]
    I --> J["Regression test, monitor, update records"]
~~~

## 10. Sample auditable rule record

~~~yaml
rule_id: FW-APP-014
environment: production
enforcement_point: internal-segmentation-firewall
direction: APP-to-DATA
source: app-services
destination: orders-db
protocol: TCP
destination_port: 5432
action: ALLOW
business_purpose: orders-api accesses orders-db
owner: application-platform-team
change_reference: CHG-EXAMPLE-014
temporary_exception: false
review_due: "2027-02-28"
validation:
  positive_test: APP-to-DB-TCP-5432
  negative_test: USER-to-DB-TCP-5432
  result: pending
~~~

This is an **illustrative template**, not a live production config. You can extend it with schedules, user groups, app IDs, object versions, NAT context, test outputs, and links from rule IDs to audit logs. Avoid storing passwords or secrets in metadata.

## 11. Consolidating rules without causing outages

### 11.1. Weigh both risk sides simultaneously

**Risk of keeping a rule** rises with destination sensitivity, source exposure, privilege breadth, abuse likelihood, and weak monitoring. **Risk of removing a rule** depends on active jobs, DR/backup paths, fallback admin access, NAT/routing shifts, and established connection policies.

| Candidate | Risk of keeping | Risk of editing/deleting | Sound action |
|---|---|---|---|
| Unexpected broad Internet → admin port | Very high | High if ops relies on it | Confirm urgently, build secure admin path, then narrow |
| APP → DB rules with duplicate conditions but different logging | Low/medium | Low/medium | Compare logging and effective impact before merging |
| Backup rule with 0 hits in 30 days | Unclear | Potentially high during recovery | Confirm schedule, owner, and DR test per procedure |
| Expired partner rule | Potentially high | Must verify active jobs | Check contract and owner; retire once evidenced |
| DNS rule to approved resolver | Clear business need | High if removed accidentally | Keep least privilege; do not merge into ANY |

### 11.2. Test both ALLOW and DENY

Example after revoking USER → DATA access:

| Test ID | Source → Destination | Expected | Minimum evidence |
|---|---|---|---|
| ALLOW-01 | APP → DB TCP/5432 | Connection succeeds | TCP connect, app healthy, matching allow log |
| DENY-01 | USER → DB TCP/5432 | Blocked at boundary | Firewall deny/counter matching 5-tuple, no session |
| DENY-02 | GUEST → DB TCP/5432 | Blocked at boundary | Policy log and source confirmed in GUEST zone |
| DENY-03 | WEB → DB TCP/5432 | Direct connection blocked | Verified correct path and supporting log/capture |
| ALLOW-02 | APP → resolver UDP/TCP 53 | DNS works | Queries reach right resolver with valid responses |

**A timeout does not automatically prove DENY.** The target might be down, routes broken, or the firewall off-path. Use a **positive control** from an authorized source alongside logs/captures at the exact checkpoint. Conversely, HTTP 403 after successful TCP/TLS proves application refusal—**not** network segmentation blocking.

### 11.3. Existing sessions and return traffic

Stateful firewalls may retain sessions established before a rule edit, depending on device and config. Test with **NEW connections** post-change and inspect state tables when needed. Never flush conntrack in production solely to prove a new rule works.

With stateless ACLs, verify **both forward and return directions**, especially ephemeral source ports. NAT and asymmetric routing can make valid-looking rules fail. Include all of these in regression tests.

### 11.4. Rollback and operations

Snapshot policies before editing, verify out-of-band admin access, and align change windows and owners. Deploy in small, observable batches. Watch **DNS, IdP, VPN, health checks, logs, applications, backups**, and partner access. If unexpected issues arise, execute the prepared rollback plan and investigate root cause before re-applying.

## 12. Preventing rule sprawl from recurring

### 12.1. Standardize rule requests

Every request must specify **source, destination, protocol/port, direction, zone, environment, purpose, owner, duration, approver, test cases, and retirement plan**. Reject vague tickets saying "open port for app" without sources, destinations, or boundaries.

### 12.2. Prefer application- and identity-based segmentation

Instead of opening whole subnets to a zone, state **which application must call which service**. Object groups, tags, or service identities reduce manual IP edits, provided groups themselves have owners and membership controls. One giant shared group across all apps gradually inflates everyone's effective access.

### 12.3. Govern temporary rules

Maintenance, contractor, or incident rules require **expiration dates, review reminders, and authorized extenders**. At expiry, verify whether tasks still rely on the rule and retire it cleanly. Retain history so the same overly broad exception is not blindly repeated later.

### 12.4. Policy as code and automated checks

Where platforms support IaC / Policy as Code, review changes through version control and run automated checks for:

- Rules missing owner, purpose, expiration, or ticket.
- New rules opening ANY, wide CIDRs, or services into DATA/MGMT.
- Obvious duplicates or overlaps.
- Rules altering shared groups or referencing nonexistent objects.
- Policies omitting IPv6, egress, or mandatory matrix flows.

**Never auto-delete a rule solely because a linter flags it as redundant.** Static tools may mismodel NAT, schedules, identity, connection state, dynamic FQDNs, or logging needs. Owner review and real path testing remain essential.

### 12.5. Risk-tiered review cadence

Temporary exceptions and external access rules need earlier reviews; rules touching sensitive assets require strict verification criteria, while stable baseline rules follow appropriate periodic cycles. Specific schedules depend on the organization; crucially, **whenever an application changes, retires, switches environments, or ends a contract, processes must also revoke its permissions**.

## 13. Tools and evidence supporting reviews

| Evidence source | What it shows | Limitations |
|---|---|---|
| Running config / policy export | Enabled rules, order, object groups, NAT, zones | May omit other enforcement points along the path |
| Hit counters / last hit | Whether rules matched traffic during observation | Counter resets, rare jobs, log sampling |
| Firewall allow/deny logs | Which packets/sessions hit which rule and when | May be partial or lack NAT context |
| NetFlow/IPFIX/VPC flow logs | Actual flows between addresses | Does not prove application-layer authorization |
| DNS, IdP, VPN, application logs | Dependencies, accounts, and business actions | Must align timestamps, identities, and NAT addresses |
| CMDB, tickets, IaC history | Owners, intent, and approved changes | May be stale or incomplete |
| Positive/negative connectivity tests | Whether allowed paths work and prohibited paths block | Reflects tested path, context, and timestamp |

### 13.1. Read-only Linux commands (when administering suitable hosts)

~~~bash
# Read active nftables ruleset on the host
sudo nft list ruleset

# If using iptables-nft or legacy iptables
sudo iptables -S

# Inspect IPv6 rules when using ip6tables
sudo ip6tables -S

# Check routing path to a hypothetical DB
ip route get 10.30.10.15

# Observe active TCP connections
ss -tn
~~~

These commands **gather state**, without automatically detecting shadowing. Many environments use chains/hooks, eBPF, NAT, and intermediate appliances, so reading one command table never proves the entire path is secure.

### 13.2. Log sample for tracing an over-permissive rule

~~~text
# Simulated record, not real operational data
time=2026-11-28T04:00:00Z
rule=FW-LEGACY-010
src=10.10.50.21:51920
dst=10.30.10.15:5432
proto=tcp
action=allow
source_zone=USER
destination_zone=DATA

Findings to verify:
- Is this a new session, and was NAT or address translation involved?
- Does Rule 10 exceed the approved traffic matrix?
- Is a specific DENY rule shadowed by an earlier rule?
- Are there alternate paths policy must also cover?
~~~

Every piece of evidence should note **timestamp, rule ID, policy version, source/dest/port/protocol, zones, direction, NAT, session state**, and tester. Avoid relying on a single isolated log to declare a rule unneeded.

## 14. Rule sprawl in cloud, Kubernetes, VPNs, and wireless networks

### 14.1. Cloud security groups and resource groups

Attaching one group to many workloads means editing one rule affects all members. Attaching multiple security groups to one resource merges allow rules additively. Thus, reducing group count is not automatically better if it creates a "shared everything" group. Organize groups by role, monitor membership, and inspect effective permissions **per workload**.

### 14.2. Kubernetes NetworkPolicy

NetworkPolicies select pods by labels/namespaces and declare permitted traffic. When multiple policies match the same pod, allow rules typically add together. Naming a policy `default-deny` never negates another allow rule. If the CNI does not enforce NetworkPolicy, creating the resource does not mean traffic is blocked.

Read-only commands for initial inspection:

~~~bash
kubectl get networkpolicy -A
kubectl get pods -n orders --show-labels
kubectl describe networkpolicy -n orders
~~~

Check both ingress and egress, dynamic labels, Service/ClusterIP handling, CNI dataplanes, mesh traffic, and load balancers. Never transfer traditional first-match firewall algorithms onto NetworkPolicy.

### 14.3. VPN and Wi-Fi

After users authenticate to a VPN, policy should still restrict them to **only required applications**. A "all VPN groups → entire intranet" rule creates excess privilege. Similarly, guest/BYOD Wi-Fi must be segmented appropriately from management or DATA networks; never lump guests and staff into one group just to trim rule counts.

### 14.4. IPv6, DNS, and supporting protocols

Auditing only IPv4 can leave IPv6 access unchecked. DNS needs both UDP/TCP 53 where appropriate; QUIC uses UDP/443; ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big are critical for PMTUD, while IPv6 Neighbor Discovery requires appropriate handling. When pruning policies, do not delete necessary infrastructure flows just because they are not primary app traffic.

## 15. Complete governance workflow example

Suppose an enterprise notices many legacy rules across USER, APP, and DATA zones. Security wants to clean up policies before rolling out further microsegmentation.

**Phase 1 — Understand current state.** Export the rulebase and object groups, map packet paths, NAT, active policies, and owners. Link logs/counters to the CMDB and flow matrix. Flag undocumented rules rather than guessing owners.

**Phase 2 — Select candidates.** Prioritize rules from low-trust sources into DATA/MGMT, expired temporary exceptions, and first-match rules shadowing denies. Place zero-hit rules on an investigation queue rather than bulk-deleting them.

**Phase 3 — Model target policy.** Keep only APP → DB on required protocols; separate bastion, VPN, DNS, IdP, and infrastructure access; convert broad privileges into purposeful, owned exceptions.

**Phase 4 — Verify.** Before changes, test API → DB, USER → DB, GUEST → DB, plus DNS, logging, and backups. Post-deploy, repeat positive/negative tests, verify rule IDs and operational metrics, and mark PASS/FAIL/INCONCLUSIVE.

**Phase 5 — Sustain.** Attach results to the change ticket, archive diffs and rollback plans, set review deadlines on temporary rules, and integrate policy reviews into service onboarding and retirement workflows.

~~~text
# Example record; all data is hypothetical
Change: CHG-EXAMPLE-014
Scope: USER / APP / DATA
Candidate:
  - Legacy ALLOW USER -> DATA ANY
  - Duplicate APP -> DB TCP/5432
  - Expired VENDOR -> bastion TCP/22
Expected:
  APP -> DB TCP/5432       ALLOW
  USER -> DB TCP/5432      DENY
  GUEST -> DB TCP/5432     DENY
Evidence required:
  - Approved flow matrix and owner confirmation
  - Rulebase diff and effective configuration
  - Connection tests, deny logs, application health
  - Rollback plan and regression evidence
Status: PROPOSED, pending validation
~~~

## 16. Common misconceptions

| Misconception | Accurate explanation |
|---|---|
| "Fewer rules are always safer." | Effective privileges and verifiability are the true criteria. |
| "Rules with 0 hits can be deleted." | Check DR/backup schedules, owners, measurement window, and counter resets. |
| "Writing a DENY rule means traffic is blocked." | An earlier ALLOW can shadow a DENY on first-match firewalls. |
| "Rules with identical IP/port are duplicates." | Zones, identities, schedules, NAT, logging, or profiles may differ. |
| "Merging all objects into one big group improves hygiene." | Overbroad groups inflate access across every referencing rule. |
| "Implicit deny protects every path." | Preceding ALLOW rules and bypass paths must still be audited. |
| "Cloud SGs support deny priorities like traditional firewalls." | AWS SGs have allow rules only; inspect combined group permissions. |
| "No logs means no traffic." | Logging may be disabled, sampled, or captured on another device. |
| "Automated analyzers are always right." | NAT, identities, dynamic objects, and routing can skew static analysis. |
| "Delete a rule, test once, and you are done." | Verify multiple flows, new sessions, IPv6, and app dependencies. |

## 17. Applied exercises

**Exercise 1 — Identifying shadowing.** A first-match firewall contains:

~~~text
10 ALLOW 10.0.0.0/8   -> 10.30.0.0/16 TCP/443
20 DENY  10.10.0.0/16 -> 10.30.10.5  TCP/443
30 DENY  ANY          -> ANY         ANY
~~~

Which rule handles host `10.10.2.4` calling `10.30.10.5:443`? **Answer:** rule 10, yielding ALLOW if other conditions match, because rule 20's source and destination fall inside rule 10.

**Exercise 2 — Duplicate or not?** Two rules share the same IP/port, yet one applies only during maintenance windows while the other is always active with different logging. Can one be deleted as a duplicate? **Hint:** not yet; evaluate schedule, logging, security profiles, owner, and ordering.

**Exercise 3 — Reading metrics.** Out of 300 rules, 45 lack an owner. What is the percentage and conclusion? **Answer:** 15% lack owners. This signals a governance gap, not exactly how many rules are safe to remove.

**Exercise 4 — Zero hits.** A backup rule had no hits last month. List the evidence to collect. **Hint:** backup/DR schedules, system owner, access cadence, measurement window, source/target logs, and suitable test scenarios.

**Exercise 5 — AWS Security Groups.** A resource attaches two SGs: one allows only APP, and the other allows the entire USER subnet. Is effective allow restricted to APP? **Hint:** no. In AWS Security Groups, allows across attached SGs merge additively; tighten all attached groups.

**Exercise 6 — Negative test.** After revoking a rule, USER → DB times out, while the DB service is also stopped. Can you mark the block as PASS? **Hint:** not yet; you need a positive control from APP and logs/captures confirming the checkpoint denied it—otherwise mark INCONCLUSIVE.

**Exercise 7 — Temporary rule.** A partner needs VPN access for 14 days of maintenance. Design a rule record with owner, source/destination, port, identity conditions, expiration, verification, and retirement steps. **Hint:** specify minimal access scope, MFA/device checks if applicable, ticket, expiry date, and allow/deny checks before, during, and after maintenance.

## 18. Pre-completion review checklist

- [ ] Identified **enforcing devices, effective policies, zones, NAT, routing, ordering, and identities**.
- [ ] Classified **duplicate, overlap, shadowed, stale, and overly permissive** candidates per exact platform semantics.
- [ ] Confirmed **owner, purpose, dependency status, evidence, and approval** for rules slated for change.
- [ ] Never relied solely on **0 hits** or **timeouts** to delete rules or declare a DENY effective.
- [ ] Checked dependencies across **DNS, VPN, IdP, backups, logging, DR, cloud, and IPv4/IPv6**.
- [ ] Executed **positive and negative tests** for critical boundaries, recording PASS/FAIL/INCONCLUSIVE.
- [ ] Prepared **pre-change snapshots, rollback plans, secure admin channels**, and incident contacts.
- [ ] Verified **NEW connections**, accounted for existing stateful sessions, and ran regression checks.
- [ ] Assigned **review dates and owners** to remaining rules to prevent sprawl from returning.

**Key takeaway:** rule sprawl is the consequence of granting access without lifecycle governance. Sustainable hygiene means **opening only approved paths, documenting owners and intent, verifying before and after changes, and retiring access when needs end**. A rulebase is healthy when operators can explain and prove what access actually exists.

### References

- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall policy design, operations, and maintenance.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): least privilege, change control, and monitoring.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): resource-, identity-, and context-based access control.
- [NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment](https://csrc.nist.gov/pubs/sp/800/115/final): technical security testing and evaluation.
- [AWS VPC — Security group rules](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html): stateful model and additive permissions across security groups.
- [AWS VPC — Network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html): ordered and stateless rules.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): workload isolation and additive ALLOW rules.
- [Microsoft Learn — Azure Network Security Groups](https://learn.microsoft.com/en-us/azure/virtual-network/network-security-groups-overview): priorities, default rules, and effective policy.
