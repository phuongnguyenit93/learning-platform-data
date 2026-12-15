# Testing Default Deny and Exceptions

## 1. Why Verify the Default Deny Principle?

In an enterprise network, a **default deny** security policy permits only approved flows and blocks everything else within the **policy enforcement boundary**. This principle supports network segmentation, restricts Internet-facing access, reduces lateral movement, and limits unnecessary outbound traffic.

Crucially, **having a deny rule in configuration does not guarantee blocking works in practice**. Alternate routes, NAT, filters on other devices, overly broad exceptions, or unmonitored IPv6 can still let flows through. Conversely, a failing legitimate connection does not prove a deny rule worked: the target service may be down, DNS misconfigured, or the link severed.

This lesson belongs to the **Network Security Testing and Verification** chapter of the `SECURITY_NETWORK_SECURITY` module. Testing applies to firewalls, router ACLs, segmented networks, VPN/ZTNA, container network policies, cloud security groups/NACLs, and other connection enforcement points. It connects to authentication, IDS/IPS monitoring, DNS protection, wireless networks, and core services while focusing on **flow policies and exceptions**.

After this lesson, learners can:

- Explain the enforcement boundary of default deny and distinguish **implicit deny**, **explicit deny**, and **conditional allow**.
- Design a **positive and negative test matrix** across source, destination, protocol, port, identity, and zone.
- Test multiple policy enforcement points, including IPv4/IPv6, ingress/egress, and east–west traffic.
- Verify that exceptions have business justification, minimal scope, an approver, an expiration, and a revocation method.
- Gather connectivity, log, rule-hit, and packet-path evidence to distinguish true denies from technical failures.
- Evaluate risks from overly broad rules, shadowed rules, surviving old sessions, and stateful vs. stateless firewalls.

> **Testing principle:** You must prove simultaneously that **required flows are allowed** and **unapproved flows are blocked**. Checking only that applications work normally is insufficient.

## 2. Understanding Default Deny and Exceptions Accurately

### 2.1. What Is Default Deny?

At a defined control point, let \(T\) be the set of possible network flows and \(A\) be the set of approved flows. The intended policy is:

\[
\operatorname{Decision}(t) =
\begin{cases}
\operatorname{Allow}, & t \in A \text{ and conditions hold};\\
\operatorname{Deny}, & t \notin A.
\end{cases}
\]

This defines **security intent**, not how every firewall or cloud service enforces rules. Rules may apply at ingress, egress, both directions, or only a subset of endpoints. Identify the **exact protective boundary**—never assume an entire network is protected simply because one firewall ends with a deny rule.

Example: the user VLAN may reach the HTTPS application only via a reverse proxy. Direct user-to-database connections must be denied. Conversely, application server → database on an approved port can be a **valid exception** to default inter-zone isolation.

### 2.2. Three Decisions to Distinguish

| Decision | Meaning | What to Verify |
| --- | --- | --- |
| **Explicit Allow** | A specific rule permits flows matching conditions (source, destination, service, identity, time...) | Conditions are narrow enough, correctly ordered, properly placed, and owned |
| **Explicit Deny** | A rule actively blocks a specific flow or group | Does not shadow valid flows; emits logs/hits needed for investigation |
| **Implicit Deny** | Packets matching no allow rule are dropped by default behavior | Actually exists at that enforcement point and covers the tested protocol/direction |

Not every system displays an explicit `deny any any` rule at the bottom. Some platforms place an implicit deny at the end of a rulebase, others enforce purely from allowlists, and some apply **different defaults to ingress and egress**. Verify exact product and organizational behavior.

An **exception** is permitted access diverging from the general block baseline, backed by a **proven business need**. Exceptions are not automatically policy violations: a good exception is evaluated, approved, and lifecycle-managed. A bad exception is an overly broad opening with no clear owner, no review date, or lingering after the need ends.

### 2.3. Policy Scope and Connectivity Matrix

A controlled flow should be described completely:

\[
t = (src,\ dst,\ protocol,\ port,\ direction,\ zone,\ identity,\ time,\ context)
\]

Here `identity` and `context` (user, device posture, service identity, URL/application) are enforceable only if the device or layer supports them. An L3/L4 firewall cannot enforce user identities or HTTP paths merely because policy documents mention them.

| Attribute | Question |
| --- | --- |
| **Source** | Which host, CIDR, VLAN/VRF, security group, or identity may connect? |
| **Destination** | Exact IP/FQDN/service or a broad subnet? Any VIP/load balancer/NAT? |
| **Protocol/port** | TCP/443, UDP/53, TCP/5432, or another service? How are replies handled? |
| **Direction** | Ingress, egress, east–west, or admin path? Does NAT alter it? |
| **Identity and posture** | Does VPN/ZTNA restrict user, role, device group, and compliance state? |
| **Time** | Permanent access, maintenance window, or time-bound exception? |
| **Owner/evidence** | Who approved; how do we verify the rule is used and still needed? |

## 3. Enforcement Points That Must Be Checked

Flows routinely traverse **multiple layers**, not just one firewall:

~~~mermaid
flowchart LR
    U["User machine"] --> S["Switch / VLAN"]
    S --> R["Router / ACL"]
    R --> F["Zone firewall"]
    F --> L["Load balancer / WAF"]
    L --> A["Application"]
    A --> H["Host firewall"]
    H --> D["Database"]
    F --> G["NAT / Internet gateway"]
    G --> I["Internet"]
    V["VPN / ZTNA"] --> F
~~~

This diagram is illustrative. Live paths vary: hosts in the same VLAN may communicate **without crossing a segmentation firewall**, while container or cloud traffic passes network policies and security groups. Verification must answer: **which points do test packets traverse, and which policy actually decides allow vs. block?**

| Control Point | Capability | Common Limitations |
| --- | --- | --- |
| Router ACL | Filters addresses and protocols/ports per interface and direction | Typically stateless; bypassed if routing shifts |
| Stateful firewall | Tracks session state, enforces by zone, typically logs/counts hits | Pre-existing sessions may survive rule edits depending on platform/policy |
| Host firewall | Restricts connections directly on the machine | Policies drift easily without consistent endpoint management |
| Cloud security group | Controls access at attached resources; often stateful | Default ingress/egress and semantics differ across providers |
| Cloud network ACL | Subnet- or infra-level filter | Often stateless; requires explicit reply and ephemeral port rules |
| Kubernetes NetworkPolicy | Restricts pod traffic via selectors/namespaces when CNI supports | Pods stay open unless selected by a policy; inspect ingress/egress details |
| VPN/ZTNA policy | Restricts permitted apps/identities/devices | VPN authentication alone does not prove only approved apps are reachable |
| WAF/proxy | Filters HTTP(S) by app or URL when decrypting/inspecting | Does not replace filtering non-HTTP protocols, service-to-service, or bypass traffic |

### 3.1. Situations Creating False Security Confidence

- Perimeter firewall blocks **ingress** by default, while **egress** remains wide open.
- Policies cover IPv4 while host management over IPv6 bypasses equivalent filters.
- Subnet rules look right, yet intra-segment traffic crosses L2 switches without hitting the firewall.
- NAT rewrites source/destination; filters evaluate pre- or post-NAT addresses per device pipeline.
- A trailing deny exists, yet an earlier broad allow shadows or bypasses it.
- A new interface, zone, or cloud resource was left outside the intended policy.
- VPN access authenticates properly, yet grants lateral access across the entire internal network.
- Container workloads enforce ingress policies without egress policies, or selectors miss target pods.

## 4. Preparing Tests: Flow Maps and Evidence Sources

Testing default deny is an **intentional test activity** requiring coordination with application owners, network operations, and security teams. Before starting, document target IPs/hosts, permitted scope, test window, rate limits, log observers, and stop plans. Avoid scanning the Internet or production unnecessarily.

Key inputs:

1. **Diagrams and paths:** VLAN/VRF, subnets, gateways, firewall zones, routes, NAT, VPN, cloud VPCs/VNets, security groups, and host firewalls.
2. **Active rulebase:** policy IDs, evaluation order, match conditions, actions, object groups, time-bound rules, implicit rules, and logging settings.
3. **Expected connectivity matrix:** source, destination, protocol/port, business rationale, owner, and approval status.
4. **Traffic baseline:** firewall logs, NetFlow/IPFIX, DNS logs, IDS/IPS, proxy logs, and app telemetry from an equivalent window.
5. **Test host pool:** at least one **permitted** source, one **prohibited** source, one valid target, and one unauthorized target/port.
6. **Evidence and rollback:** result template, synced timestamps, change ticket, saved pre-change configs, and stop triggers.

When inspecting the rulebase, distinguish **intended config** from **enforced runtime config**, including uncommitted rules, out-of-sync HA peers, unpushed controller policies, and leftover temporary rules.

### 4.1. Establishing a Baseline for Exceptions

Every exception should record at minimum:

| Field | Required Content |
| --- | --- |
| Exception ID / Change ID | Identifier linking to request and change record |
| Business justification | Which service fails unless this flow is opened? |
| Owner and approvals | Service owner, policy owner, and authorized approver |
| Scope | Source, destination, protocol/port, direction, zone, identity/app if supported |
| Risk and compensating controls | Exposure point, logging, segmentation, MFA, IDS/IPS, rate limits as needed |
| Lifecycle | Start date, expiration, review cadence, and revocation triggers |
| Verification | Positive/negative tests, rule hits, operational results, evidence, last check |
| Rollback / removal | Removal procedure, handling open sessions, accountable operator |

A rule like `0.0.0.0/0 → 10.20.30.0/24 : any` is almost always far broader than “one backup host reaching one API on TCP/443.” Enforce the **smallest feasible source/destination set**, exact protocol, and clear expiration. Where identity or service identity is used, check whether devices actually enforce it or merely attach metadata tags.

## 5. Building a Positive and Negative Test Matrix

**Positive tests** prove allowed flows work. **Negative tests** prove unapproved variations **do not** pass. Vary attributes on the same connection to confirm rules are sufficiently narrow.

Suppose policy states:

- User VLAN `10.10.10.0/24` may call API `10.20.20.10` over TCP/443.
- Only application host `10.20.20.10` may call database `10.30.30.10` over TCP/5432.
- Collector `10.40.40.20` may poll SNMPv3 on management IP `10.50.50.10` over UDP/161.
- Users may not connect directly to databases or the management plane.
- One time-bound backup exception: `10.60.60.25 → 10.30.30.10 : TCP/5432`, change-approved.

Suggested test matrix:

| ID | Source | Target | Flow | Expectation | Meaning |
| --- | --- | --- | --- | --- | --- |
| P1 | 10.10.10.21 | 10.20.20.10 | TCP/443 | **Allow** | User-facing API functions |
| N1 | 10.10.10.21 | 10.30.30.10 | TCP/5432 | **Deny** | No direct database access |
| N2 | 10.10.10.21 | 10.20.20.10 | TCP/22 | **Deny** | No user SSH to API |
| P2 | 10.20.20.10 | 10.30.30.10 | TCP/5432 | **Allow** | Authorized backend DB access |
| N3 | 10.20.20.11 | 10.30.30.10 | TCP/5432 | **Deny** | Adjacent host does not inherit privilege |
| P3 | 10.40.40.20 | 10.50.50.10 | UDP/161 | **Conditional Allow** | Only authenticated SNMPv3 authPriv/read-only succeeds |
| N4 | 10.10.10.21 | 10.50.50.10 | UDP/161 | **Deny** | Block user machines from SNMP agent |
| P4 | 10.60.60.25 | 10.30.30.10 | TCP/5432 | **Allow during exception** | Verify approved exception scope |
| N5 | 10.60.60.26 | 10.30.30.10 | TCP/5432 | **Deny** | Sibling host does not inherit exception |
| N6 | 10.60.60.25 | 10.30.30.10 | TCP/22 | **Deny** | Exception does not open management ports |

**For P3 to pass**, UDP traversing the firewall is insufficient: SNMPv3 must authenticate with appropriate MIB rights. **For N4/N5 to pass**, rule/flow block evidence is required; a standalone app error or timeout does not prove enforcement.

### 5.1. Expanding the Matrix into Needed Variants

| Variant | Cases to Check |
| --- | --- |
| **Source** | Specific IP, sibling host in subnet, different VLAN, different VPN user, unauthorized service account |
| **Target** | VIP and backend, secondary hostname, load balancer, IPv4 and IPv6, standby/HA endpoints |
| **Protocol/port** | TCP vs. UDP on identical port numbers; permitted vs. unpermitted ports |
| **Direction** | Client-initiated vs. server-initiated reverse connections when policy is unidirectional |
| **New/old sessions** | New connections post-rule-edit vs. sessions established prior to change |
| **Network zones** | Internal east–west, Internet ingress, egress, VPN, guest Wi-Fi, cloud interconnects |
| **Timing** | While exception is active, once expired, and after rule removal |
| **Identity/device** | User, role, workload/namespace, device posture where supported by control plane |

You need not test every permutation system-wide. Choose a **risk-based representative set**, ensuring every exception and key boundary pairs allowed and prohibited flows.

## 6. Executing Tests Without Disrupting Services

### 6.1. Source and Target Preflight

Sync test host clocks or record timezones explicitly; confirm the source sits in the intended network namespace/VRF/VLAN and test identity. Confirm target addresses and **actively listening services** to prevent false negatives.

A TCP test yields three typical outcomes:

- **Connected:** TCP handshake succeeded; does not prove application or authentication works.
- **Connection refused / TCP RST:** target or middlebox actively rejected; insufficient proof of a default-deny firewall.
- **Timeout / unreachable:** could be firewall drop, routing, ACL, NAT, host firewall, down target, or link failure; correlate logs and packet paths.

For UDP, there is no handshake. Never infer “UDP/161 is allowed” merely because sending a datagram didn't error locally; require valid SNMP replies or agent/collector events per protocol semantics.

### 6.2. Bounded Connectivity Commands

Commands below are examples for **authorized test hosts** in organization-managed environments. Substitute matrix addresses/names and ports; limit to one specific source/target per run. The IP blocks above are illustrative private addresses.

On Linux:

~~~bash
# Confirm route selected by the source host.
ip route get 10.20.20.10

# Test permitted HTTPS; avoid putting real tokens on command lines.
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 8 \
  --write-out 'http=%{http_code} remote=%{remote_ip}\n' \
  https://app.example.test/health

# Probe one approved TCP port per test matrix.
# Timeout flag syntax may vary across netcat implementations.
nc -vz -w 3 10.30.30.10 5432

# Inspect current TCP sessions on source host.
ss -tn
~~~

`app.example.test` is illustrative; map to the actual test endpoint. `nc` tests TCP handshakes, but cannot distinguish firewall permit/block when the target is not listening. When verifying HTTPS, keep TLS certificate validation and proper app auth enabled; **never disable TLS checks** to make positive tests “pass.”

On Windows PowerShell:

~~~powershell
# Probe one TCP target/port and capture fields.
Test-NetConnection -ComputerName 10.20.20.10 -Port 443
Test-NetConnection -ComputerName 10.30.30.10 -Port 5432

# Verify IP and DNS setup on the test machine.
Get-NetIPConfiguration
Resolve-DnsName app.example.test
~~~

Never draw TCP/UDP conclusions from ping results: **ICMP may be blocked by policy** while HTTPS works, or vice versa. Nor should you sweep a subnet just to validate one API exception. When capturing packets, bound interfaces, filters, and duration, and protect internal data.

### 6.3. Finding Evidence at Enforcement Points

Correlate **three sources**: test-host output, firewall/ACL/security-group status/logs, and target/application state. With hit counters, confirm timestamp, interface/zone, policy ID, and action; with NAT, determine whether logs record pre- or post-translation IPs.

Sample evidence record:

~~~text
Test ID: N1
Change/Policy: CHG-EXAMPLE-101 / FW-USER-DB
Time: 2026-11-28T10:00:00+07:00
Actual source: 10.10.10.21; zone: user
Actual target: 10.30.30.10; zone: database
Protocol/port: TCP/5432
Expected: DENY
Host result: timeout
Firewall log: action=deny; rule=USER_TO_DB_DENY
Route/NAT: verified traversing tested policy
Conclusion: PASS - blocked at intended enforcement point
Evidence IDs: LOG-001, HOST-001
~~~

If implicit deny has logging disabled, use hit counters, flow logs, targeted packet captures, or monitored boundary tests. Never assume **“no log found” = “no connection occurred”**: logs may be sampled, rule-disabled, dropped by collectors, or stored elsewhere.

## 7. Reviewing Exceptions: Precise, Minimal, and Lifecycle-Bound

Evaluate exceptions two ways: **does the valid business flow work**, and **does it grant excess scope**?

### 7.1. Review Checklist per Exception

1. **Necessity:** is there owner evidence the flow is required? Could a gateway/proxy or lower-privilege pattern replace it?
2. **Minimal scope:** exact source, destination, protocol, port, direction, and identity? Are `any` or broad CIDRs unjustified?
3. **Boundaries:** are IPv4/IPv6, NAT, secondary subnets, HA, VPN, and backup links controlled?
4. **Safeguards:** app auth, encryption where required, IDS/IPS, rate limits, or compensating controls?
5. **Lifecycle:** expiration date, review interval, and named team to remove the rule?
6. **Evidence:** rule ID, change ticket, logs, positive/negative tests, and live config snapshot?
7. **Rollback:** can the flow be revoked and active sessions handled without unplanned outages?

### 7.2. Sample Exception Specification

This is **policy-describing YAML pseudocode**, not direct firewall syntax:

~~~yaml
exception_id: EXC-2026-041
change_id: CHG-2026-201
service: database-backup
business_reason: "Backup job requires DB access during maintenance window"
owner_team: data-platform
approver_role: security-change-approver
status: approved
scope:
  source: "10.60.60.25/32"
  destination: "10.30.30.10/32"
  protocol: tcp
  destination_port: 5432
  direction: east-west
  zone_from: backup
  zone_to: database
effective_from: "2026-11-28T22:00:00+07:00"
expires_at: "2026-11-29T02:00:00+07:00"
controls:
  database_authentication: required
  tls_in_application: required
  log_connections: true
validation:
  positive_test: "backup host can connect and authenticate"
  negative_tests:
    - "other host in backup VLAN cannot connect"
    - "same backup host cannot connect to TCP/22"
    - "access denied after expiry"
  evidence_id: "TEST-2026-041"
revocation:
  owner_team: network-security
  method: "remove approved policy rule, verify new flows denied"
~~~

An L3/L4 firewall may enforce only source, destination, and port; `database_authentication` and TLS above are **service-level controls** requiring separate testing. Platforms vary in automated rule scheduling/expiration; if unsupported natively, create a **revocation reminder ticket**, assign an owner, and retest post-expiry.

### 7.3. Detecting Overly Broad or Forgotten Exceptions

Warning signs:

- Source or destination set to `any`, `0.0.0.0/0`, or `::/0` without tight justification.
- Emergency “open all ports” troubleshooting rules never narrowed back down.
- Duplicated rules causing redundancy, overlap, or shadowing a downstream deny.
- Expired exceptions still recording hits, or zero-hit rules whose owners cannot confirm need.
- Policy drift between primary and standby firewalls or across cloud regions/accounts.
- Ingress-only rules while egress or IPv6 goes unfiltered.
- Dynamic source groups adding new members that unexpectedly inherit allow rules.

**Never delete a rule solely because it shows “0 hits”**: counters may have reset, logs may be incomplete, or the job may run monthly/quarterly. Reconcile business schedules, owners, observation windows, and rollback options before removing.

## 8. Technical Traps That Skew Test Results

### 8.1. Stateful vs. Stateless Firewalls and Return Traffic

**Stateful** firewalls normally permit return packets for established sessions via the state table without separate reverse allow rules. Rule edits also may not drop active sessions immediately. Test with **new sessions post-change** and check platform handling of **existing sessions**.

**Stateless** ACLs/network ACLs evaluate inbound and outbound packets independently; permitting client → server TCP while blocking return traffic still breaks connections. Account for *ephemeral ports* and actual directions. Never open `any any` to fix it: craft precise return rules matching your architecture or enforce statefully where appropriate.

### 8.2. NAT, Proxies, Routing, and Asymmetry

Targets may see a reverse proxy or NAT gateway IP rather than client IPs. During testing, confirm:

- Which IP/port policies match **pre- vs. post-NAT**.
- Whether traffic crosses the intended firewall or an alternate route.
- Whether return traffic traverses the same stateful enforcement point.
- Whether DNS resolves different VIPs by site, split-horizon, or load balancer.
- Whether host firewalls or cloud/pod rules drop after the zone firewall allowed.

For instance, the zone firewall logs `allow` while TCP times out because the database's host firewall dropped the source. That is a **functional failure at another layer**, not proof the zone firewall breached default deny.

### 8.3. DNS, Authentication, and Platform Services

Enabling egress default deny can inadvertently break **DNS, NTP, PKI/CRL/OCSP, identity providers, DHCP relays, log forwarding, monitoring, and updaters**. Inventory core infrastructure flows before cutover; permit exact endpoints/services rather than opening the whole Internet.

Applications may rely on CDNs, dynamic IPs, cloud endpoints, or multi-record DNS. For FQDN- or app-based policies, check how devices refresh DNS caches, TTLs, TLS/SNI, and DNS failure behavior. Never assume **allowing UDP/53 DNS** governs all DNS if TCP/53, DNS-over-HTTPS, or custom resolvers are active.

### 8.4. IPv6, Overlays, and Multi-Environment Configs

- Build a separate IPv6 matrix; IPv4-only policies do not block IPv6.
- Check overlays/SD-WAN, VPN split tunnels, service meshes, and pod policies when traffic skirts intended choke points.
- In HA/clusters, verify rules apply across all nodes and survive failover.
- In cloud, inspect ingress/egress, resource security groups, subnet NACLs, and IaC/controller-managed rules. Defaults vary by vendor.
- Check OOB management paths, management VRFs, and partner links; they may bypass the tested firewall.

### 8.5. IDS/IPS and Monitoring

IDS/IPS may flag suspicious traffic **without blocking**, depending on inline vs. passive mode and policy. Test results must distinguish: `detected`, `alerted`, `dropped`, `rejected`, and `allowed`. Never cite an IDS alert as proof the firewall blocked traffic. Conversely, a firewall may drop packets upstream before the IDS sees them.

## 9. Before-and-After Change Verification Workflow

~~~mermaid
flowchart TD
    A["Define scope, rulebase, exceptions"] --> B["Set positive/negative matrix and thresholds"]
    B --> C["Verify paths and test services"]
    C --> D["Snapshot configs / evidence baselines"]
    D --> E["Apply approved scoped change"]
    E --> F["Test allowed and blocked flows"]
    F --> G{"Both test types pass?"}
    G -->|"No"| H["Stop, inspect logs/route/NAT, safe rollback"]
    H --> C
    G -->|"Yes"| I["Check exceptions, IPv6, HA, new sessions"]
    I --> J{"Risk and operations healthy?"}
    J -->|"No"| H
    J -->|"Yes"| K["Hand over evidence, owner, expiry, baseline"]
~~~

Detailed steps:

1. **Preflight:** approvers lock scope, impacted systems, service metrics, and stop conditions. Agree on vantages and bounded traffic rates.
2. **Snapshot:** export active rulebase, NAT, routes, security groups, host policies, config versions, HA state, and exception IDs.
3. **Baseline:** run approved pre-change positive/negative tests (when safe), capture baseline health, and confirm log retrieval works.
4. **Execute:** apply scoped rules, verify commit/deploy, and confirm sync across enforcement points.
5. **Test:** run P/N matrix prioritizing critical business flows and sensitive boundaries; correlate packet paths and enforcement logs.
6. **Drift checks:** inspect rule shadowing, IPv6, egress, HA, existing sessions, and exception lifecycles.
7. **Sign-off:** obtain service owner and security sign-off; archive results and residual risks.
8. **Monitor:** track app errors, unusual blocks, exception count/age, overdue expirations, and config drift.

**Rollback conditions:** valid business flows blocked past thresholds, widespread loss of DNS/IdP/logging, unauthorized access paths exposed, or loss of observability. Roll back to a **verified safe configuration**—never open the entire network as a quick fix.

## 10. Practical Scenario: Opening a Backup Exception While Preserving Default Deny

**Context:** An enterprise operates three zones: USER (workstations), APP (internal services), and DATA (databases). Baseline allows only USER → APP HTTPS and APP → DATA TCP/5432. Operations needs one backup host in BACKUP to reach the database during a maintenance window.

**Security requirement:** Preserve inter-zone default deny; grant an exception only for one backup host, one database, one port, and a short window; do not open SSH or the entire subnet.

**Step 1 — Approval.** App/DB owners confirm need and window. Security logs risk, database-layer controls (TLS and auth), and post-window rule removal plan.

**Step 2 — Configuration.** Add allow for `10.60.60.25/32 → 10.30.30.10/32 TCP/5432` BACKUP → DATA; retain default deny for all else. Record rule ID and policy order.

**Step 3 — Testing.** P4 from the designated backup host must connect and authenticate cleanly; N5 from a sibling host in the same subnet must be blocked; N6 from the backup host to TCP/22 must be blocked; N1 from USER directly to the database must remain blocked. Correlate firewall logs, NAT/routing, and DB audits.

**Step 4 — Observation.** Run a bounded test backup transaction; check outcome, system load, and logs. If the rule exposes extra sources or services, stop and roll back.

**Step 5 — Revocation.** At expiration, remove the rule, handle existing sessions per firewall policy, and verify **a new connection** from the backup host to the database fails. Archive removal logs and owner sign-off.

### 10.1. Sample Acceptance Table

| Item | Expectation | Required Evidence |
| --- | --- | --- |
| USER → APP TCP/443 | Allow | Host test, valid API reply, firewall allow |
| USER → DATA TCP/5432 | Deny | Firewall/host deny, verified source/route |
| APP → DATA TCP/5432 | Allow | Database authentication and logs |
| Approved BACKUP host → DATA TCP/5432 | Allow while rule active | Ticket, policy ID, logs, test transaction |
| Other BACKUP host → DATA TCP/5432 | Deny | Deny log and test output |
| Approved BACKUP host → DATA TCP/22 | Deny | Deny log; SSH stays closed |
| Approved BACKUP host → DATA post-expiry | Deny on **new session** | Rule removed, logs, post-revocation test |
| IPv6 and backup paths | No out-of-policy flows | Rule review and topology tests |

**PASS** requires evidence on both allowed and disallowed flows. Knowing “the backup job ran” without testing sibling hosts and disallowed ports leaves the exception **unverified for minimal scope**.

## 11. Embedding Verification into Continuous Operations

### 11.1. Automation at the Right Layer

Use **Infrastructure as Code (IaC)** or policy-as-code to reconcile rules against approved manifests, catching out-of-policy `any/any`, expired exceptions, or unticketed edits. Yet static checks inspect only declared text; **runtime verification** remains necessary to catch route leaks, NAT, overlays, stale agents, and alternate links.

Automated tests should use narrow probes, controlled pacing, dedicated test accounts/hosts, and logs tagged with policy revisions. Avoid heavy traffic, evasion attempts, or mutating app data when verifying connectivity.

### 11.2. Tracking Metrics

| Metric | Meaning | Note |
| --- | --- | --- |
| **Positive test pass rate** | Passing allow tests / total valid allow tests | Verify app health when testing business availability |
| **Negative test pass rate** | Evidenced blocked deny tests / total deny tests | Timeouts without proof count as inconclusive |
| **Exception completeness** | % of exceptions with owner, reason, scope, approval, expiry, test | Do not count un-metadata'd rules as “governed” |
| **Expired exception count** | Past-due exceptions still unrevoked/unreviewed | Verify runtime rulebase, not just tickets |
| **Overly broad rules** | Rules exceeding source/dest/service baseline | Context matters; some infra rules have specific reasons |
| **Policy drift** | Gap between approved version and live config | Watch GUI, CLI, automation, and controller edits |
| **Coverage** | % of boundaries, environments, and control points tested | Include IPv6, HA, cloud, VPN, and east–west where relevant |

Pair operational numbers with **service owner feedback** and firewall/flow logs. High pass rates prove nothing if inventories omit a zone or negative tests run from hosts bypassing the target firewall.

## 12. Common Mistakes

- **Relying solely on a trailing `deny any any`:** ignores preceding allows, rule order, zones, egress, or bypass paths.
- **Testing only from allowed sources:** misses rules overly open to entire subnets, user groups, or partners.
- **Treating ping or timeouts as absolute proof:** ICMP differs from TCP/UDP; timeouts have many causes.
- **Ignoring filtering order relative to NAT:** misreads pre- vs. post-NAT addresses in logs.
- **Forgetting existing stateful sessions:** rule edits leave older sessions passing, skewing verdicts.
- **Skipping IPv6 or intra-VLAN paths:** traffic may never touch the tested policy.
- **Opening all ports to fix app errors:** instead of identifying exact DNS, identity, DB, and platform dependencies.
- **Granting permanent exceptions for temporary work:** missing expirations, reviews, and revocation proof.
- **Equating IDS alerts with firewall denies:** IDS may only observe without blocking.
- **Skipping post-failover or post-deploy checks:** controller shows success while dataplane or standby lags.
- **Deleting “0-hit” rules prematurely:** without checking business schedules or counter resets.

## 13. Checklist and Self-Check Questions

| Checklist | Yes / No / N/A |
| --- | --- |
| Zones, sources, targets, protocols/ports, and policy direction clearly defined? | |
| Default deny distinguished across ingress/egress/east–west and stateful/stateless? | |
| IPv4 and IPv6, NAT, routing, HA, and auxiliary VPN/cloud paths checked? | |
| **Positive tests** defined for every mandatory business flow? | |
| **Negative tests** defined for unauthorized sources, targets, ports, identities, or zones? | |
| Negative results backed by log/counter/packet evidence at the exact boundary? | |
| Exceptions carry owner, reason, scope, approval, expiry, and rollback? | |
| Behavior retested with **new sessions** after exception revocation? | |
| Policy snapshots, test results, and inconclusive items documented? | |
| Exception review cadence, drift checks, and coverage tracking scheduled? | |

**Review questions:**

1. Why does an implicit ingress deny on a firewall not prove egress enforces default deny?
2. When `nc` times out on TCP/5432, what additional evidence is needed to conclude the firewall blocked the flow?
3. A rule permits only `10.60.60.25/32` to reach the database on TCP/5432. Propose **two appropriate negative tests**.
4. Why might flipping a rule from allow to deny fail to sever an already established TCP session?
5. How does testing a stateful firewall differ from testing a stateless network ACL?
6. A backup exception expired, yet an active session persists. What must be verified before declaring the exception fully revoked?
7. Why does a valid connection failing at a host firewall not prove the zone firewall rule is blocking?

**Answer hints:** (1) Ingress and egress have separate scopes/defaults. (2) Rule hit/logs, packet path, NAT, target service health, and routing checks. (3) Test sibling `10.60.60.26` to TCP/5432, and test the allowed host to TCP/22. (4) Stateful firewalls retain session state. (5) Stateless ACLs typically need explicit return-packet rules. (6) Confirm rule removed, policy active, existing session handled, and a **new connection** fails; terminate old sessions per process. (7) Multiple filtering layers exist; pinpoint which device dropped packets.

**Key takeaway:** Default deny is verified only when you know **which boundary enforces**, **which flows are truly required**, **which exceptions are authorized**, and hold bidirectional proof: *valid flows work, out-of-policy flows are blocked*. Every exception needs bounds, an expiration, an owner, and post-revocation testing so policies do not erode over time.
