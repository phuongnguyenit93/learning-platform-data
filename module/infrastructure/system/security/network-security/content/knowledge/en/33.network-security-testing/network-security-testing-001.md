# Building a Network Security Testing Scope

**Network security testing scope** is the agreement that defines exactly which assets, connection paths, security controls, and techniques are permitted to be evaluated, within what time window, and under what operating conditions. In network security testing and verification activities, a clear scope helps the engineering team find real risks while protecting services, data, and systems outside the assessment authority.

For example, an organization wants to verify whether office network segmentation prevents direct access to databases. That objective is not enough to start scanning all addresses on the network. It is necessary to specify the source VLAN, destination VLAN, ports/protocols, test vantage points, permitted methods, maintenance window, accountable points of contact, and how to stop testing when impact occurs.

In the `SECURITY_NETWORK_SECURITY` module, scoping applies across multiple layers: network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless networks, network devices, and cloud infrastructure. This lesson guides turning security requirements into an **approved, verifiable, and safely bounded scope**.

After this lesson, learners can:
- Distinguish between assessment objectives, *scope*, *Rules of Engagement* (RoE), and an execution plan.
- Inventory assets along with trust boundaries, including IPs/CIDRs, FQDNs, VLANs/VRFs, VPNs, cloud accounts/VPCs/VNets, and third parties.
- Specify which tests are permitted, excluded, or require separate approval.
- Design a test matrix linked to hypotheses, evidence, risks, and completion criteria.
- Handle scope changes, operational incidents, and reporting without exceeding the collected evidence.

## 1. How Does Testing Scope Differ from Objectives and Plans?

Four concepts often appear together but answer different questions:

| Concept | Primary Question | Example |
| --- | --- | --- |
| **Objective** | What do we want to verify, and why? | Confirm that Guest workstations cannot access the management subnet. |
| **Scope** | Which components/boundaries are permitted to be tested? | From `VLAN-GUEST` to `10.20.30.0/24` through firewall `FW-EDGE-01`. |
| **Rules of Engagement (RoE)** | What may be done, when, and under what limits? | Only test TCP 22/443; low traffic rate; stop immediately on service outage alerts. |
| **Test plan** | Which step-by-step actions are performed, who is responsible, and what results are recorded? | Verify routes, perform bounded connectivity checks, correlate firewall logs, save evidence. |

A test can only begin after **authority to execute** is established. A service tenant may own a website yet not automatically have permission to test IP addresses belonging to a CDN, DNS provider, SaaS system, or partner network. Technical scope must accompany valid ownership/authorization.

### 1.1. Five Dimensions of a Complete Scope

| Dimension | Details to Finalize |
| --- | --- |
| **What — Assets/boundaries** | IP addresses, subnets, hostnames, DNS zones, VPN gateways, firewalls, devices, cloud projects, wireless SSIDs, service accounts. |
| **Where — Observation/initiation points** | Internet, guest network, DMZ, internal network, remote VPN, jump host, cloud agent, or a specific segment. |
| **How — Permitted activities** | Configuration reading, log inspection, passive capture, bounded service discovery, rule verification, authentication testing with assigned accounts. |
| **When — Time/resource limits** | Dates, timezone, maintenance window, rate, session count, stop thresholds, and on-call operators. |
| **Who — Authority/accountability** | Asset owner, approver, testers, NOC/SOC observers, incident contact, relevant providers. |

Scope should be described as the **intersection of conditions**: test only the assets *and* actions *and* times *and* initiation points that have been approved. An in-scope CIDR does not mean every technique on every port is permitted.

## 2. Starting from Security Questions and Risk Surfaces

Before selecting tools, align with the system owner on the controls to verify. Each objective should map to assets, boundaries, and expected evidence.

| Control Group | Testing Question | Surface to Include in Scope | Appropriate Evidence |
| --- | --- | --- | --- |
| Segmentation / ACL | Is Guest blocked from accessing the management network? | Source VLAN, destination subnet, firewall/ACL, route/VRF | Deny/allow logs, configuration, bounded connectivity test from the right VLAN. |
| Firewall | Do actual rules match policy? | Zone, interface, NAT, security policy, rule objects | Config export, hit counters, session logs, traffic path. |
| VPN / Zero Trust access | Are user roles restricted in routes and applications? | VPN gateway, IP pool, test groups, destination networks | Test session results, assigned routes, authentication and policy logs. |
| IDS/IPS | Are alerts generated and delivered to the SOC? | Sensor, SPAN/TAP, detection policy, SIEM pipeline | Approved test events, sensor/SIEM logs, and SOC acknowledgement. |
| DNS security | Does the resolver block out-of-policy queries? | Internal resolver, zones, forwarders, DNS policy | Query logs, responses, policy configuration, and resolution path. |
| Wireless | Is the guest SSID isolated from the management VLAN? | SSID, AP/controller, location/coverage area, VLAN | Connection results from an authorized client and NAC/controller logs. |
| Cloud networking | Do security groups/NACLs/firewalls block the right flows? | Account, region, VPC/VNet, subnet, peering, private endpoint | Config snapshot, flow logs, connectivity results over an approved path. |
| Management plane | Can only the management network reach router/switch SSH/HTTPS? | Management addresses, ACLs, jump host, AAA | Bounded connectivity test, admin logs, and ACL configuration. |

Avoid generic goals like “comprehensively test the corporate network.” Specify them as testable hypotheses: **source S cannot reach service D over protocol P via path R**, or **only identities in group G are permitted to open sessions to service D**.

## 3. Identifying Assets and Testing Authority

Gather asset data from sources provided by the system owner: network diagrams, CMDB, IPAM, device inventories, routing/VRFs, cloud inventories, firewall policies, SSID lists, VPN diagrams, and service contracts. These inputs must be **re-verified**, not assumed complete or accurate.

Minimum information for an asset:

| Field | Purpose |
| --- | --- |
| `asset_id`, name/role, environment | Consistent identification and separation of production/staging/lab. |
| IP/CIDR, IPv6 prefix, FQDN, MAC/SSID when needed | Technical identification and asset dynamism. |
| Site/region, VLAN, VRF, VPC/VNet, zone | Relative architectural placement and routing boundaries. |
| Asset owner, operational contact, provider | Confirm authority and coordination point. |
| Criticality and dependencies | Identify systems with high disruption risk. |
| Permitted methods, exclusions, time window | Ensure each test satisfies approved conditions. |
| Approval ID, effective dates, scope version | Trace changes and avoid using expired authorizations. |

### 3.1. IP/CIDR and DNS Alone Are Not Enough to Specify Assets

- **IPv4 CIDR:** `10.20.10.0/24` is an address range; confirm which site/VRF it belongs to and whether it contains shared subnets, sensitive devices, or excluded addresses. The same private range can appear in multiple isolated networks.
- **IPv6:** Specify target prefixes and explicit asset/protocol lists. Scanning an entire large IPv6 prefix is usually inappropriate and operationally meaningless; use inventory and explicit targets.
- **FQDN:** A domain name may resolve to multiple IPs that vary by region, time, CDN, or load balancer. Do not assume every returned IP is within testing authority.
- **NAT/load balancer:** A public IP may represent multiple services and tenants. Test by hostname, SNI, endpoint, and appropriate routing policy; do not infer authority to test an entire shared IP.
- **Cloud/SaaS:** Owning a cloud account does not grant authority to assess shared physical infrastructure or another tenant's services. Check provider policies and the approved tenant/project scope.
- **Third-party links:** Partner links may need to appear on diagrams to understand paths, but partner endpoints must remain **out of scope** unless separately authorized.

### 3.2. Classification by Trust Boundary

Locate assets by zone and inter-zone flows. Example:

```mermaid
flowchart LR
    EXT["Internet / partner (out of scope)"] --> FW["FW-EDGE-01 (config in-scope)"]
    G["VLAN-GUEST: 10.20.10.0/24"] --> FW
    FW --> D["DMZ web: 10.20.20.10"]
    FW -.-> M["MGMT: 10.20.30.0/24"]
    FW --> C["Internal apps"]
    C --> DB["Sensitive DB (active testing excluded)"]
```

The diagram represents **zones under review**; arrows do not imply that connectivity is permitted. A test objective might be to verify that the dashed path from Guest to MGMT is blocked, while Guest to DMZ web over TCP/443 is permitted.

## 4. Finalizing the In-Scope / Out-of-Scope / Conditional Matrix

Below is a **simulated scenario** using RFC 1918 private ranges and RFC 5737 documentation addresses. It is for planning illustration only, not authorization to test a live network.

| Component | Classification | Permitted Methods | Conditions/Exceptions |
| --- | --- | --- | --- |
| `VLAN-GUEST 10.20.10.0/24` | **In-scope** (test source) | From the designated test client, verify connectivity to DMZ and MGMT | Do not scan adjacent networks; do not test other user devices in the VLAN. |
| `FW-EDGE-01`, mgmt `10.20.30.1` | **In-scope** (config review) | Review rules, NAT, zones, logs, verify ACLs via read-only account | Do not modify production rules without a separate change. |
| `DMZ-WEB-01 10.20.20.10` | **In-scope** | Bounded TCP/443 network testing, TLS inspection, and connection rules | Avoid load testing; deep web application testing requires a separate scope. |
| `MGMT 10.20.30.0/24` | **Conditional** (target to verify block) | Verify connectivity only to `10.20.30.1` on approved ports | Do not discover the full range; stop if unexpected connectivity succeeds. |
| `DB-PROD 10.20.40.8` | **Out-of-scope** | Indirect configuration doc review only if asset owner permits | Generate no active traffic toward the DB. |
| Simulated public endpoint `203.0.113.20` | **Planning-only** | Used in documentation, diagrams, and scenarios | Documentation IP blocks must never be treated as real targets. |
| CDN/ISP/SaaS infrastructure | **Out-of-scope** | No active scanning/exploitation | Assess tenant configuration only if specifically authorized. |

These labels only work when backed by **explicit precedence rules**: “exclude” overrides “include”; “conditional” items only move to “in-scope” after conditions are met and approval is granted. If an IP appears in two conflicting lists, stop and clarify.

### Commonly Missed Exclusions

- Medical/OT/ICS equipment, cameras, legacy IoT, and operational control systems sensitive to probes.
- End-user devices, partner servers, CDNs, shared cloud services, and third-party payment systems.
- Production environments designated for passive inspection only, even when staging replicas undergo active testing.
- Real customer accounts, user data, traffic payloads, or outbound email operations outside permitted bounds.
- DoS/stress/load testing, brute-force attempts, destructive exploitation, configuration modification, pivoting/lateral movement, and physical/social engineering tests unless approved as separate items.

## 5. Selecting Methods by Impact Level

Do not equate “authorized to test” with “authorized to run any action.” Each method must have a purpose, risk assessment, and control limits.

| Activity | Expected Impact | How to Bound |
| --- | --- | --- |
| Read-only review of firewall, route, ACL, VPN, SG/NACL configs | Generally low, but carries sensitive-data exposure risk | Read-only accounts only, redact secrets, store exports under access control. |
| Correlating existing logs/flows/PCAPs | Generates no test traffic; carries personal-data risk | Approve sources, filter needed fields, restrict access and retention period. |
| Connectivity testing on specific ports/services | Generates real connections | Approved source points only; limit ports, timing, rate, and expected outcomes. |
| Authenticated discovery or vulnerability scan | Can raise load or crash legacy services | Limit targets, plugins, concurrency, timeouts; test staging first when appropriate. |
| Routing/segmentation/firewall testing | Can reach sensitive zones if policies are misconfigured | Specific test client, target, and protocol only; do not probe newly discovered assets deeper. |
| IDS/IPS alert testing | Can trigger alarms or block connections | Notify SOC/NOC beforehand, use approved traffic markers or test cases. |
| Disruptive testing, exploits, credential attacks, red teaming | High and potentially irreversible impact | Requires separate authorization, RoE, and approval workflow; excluded by default. |

In a scoping document, specifying “verify management port is open only from the management VLAN” is appropriate; there is no need to add SSH vulnerability exploitation by default. Expanding from control verification to penetration testing requires a new scope decision and risk assessment.

## 6. Rules of Engagement (RoE): Operating Conditions

The RoE governs how testing proceeds and how incidents are handled. The following items should be **recorded in writing**, not merely agreed verbally:

1. **Authorizing parties:** system owner name/role, approver, ownership, change ID, effective start and end dates.
2. **Execution team:** lead tester, authorized source hosts/IPs/VRFs/VPNs, how test traffic is identified, SOC/NOC points of contact.
3. **Testing window:** dates/times with explicit timezone (UTC paired with local time preferred), distinguishing read-only from active testing.
4. **Traffic budget:** limits on connections/second, concurrency, timeouts, and request sizes based on asset capacity; there is no single “safe” threshold for all devices.
5. **Permitted/prohibited actions:** scan modes, authentication, read/write operations, prohibited commands, techniques that may impact services.
6. **Sensitive-data handling:** rules for redacting account details, secrets, packet payloads; storage location and evidence retention period.
7. **Emergency stop (stop condition):** signs of latency degradation, service errors, CPU/memory spikes, operational alerts, or loss of contact with on-call staff.
8. **Communication and escalation channels:** hotline/internal chat, decision-maker for stop/resume, update cadence, and incident template.
9. **Scope changes:** mechanism to request adding targets, techniques, or windows; takes effect only after traceable approval.
10. **Recovery and closure:** clean up test accounts/agents, verify service health, hand over logs/evidence and reports.

**Example stop rule:** If a performance-degradation alert correlates with testing time or NOC requests a stop, the team halts new connections, preserves session state/identifiers, notifies contacts, coordinates recovery, and waits for a documented decision before resuming. Do not increase load on your own to “re-verify” an incident.

### Do Not Confuse Whitelisting with Bypassing Controls

To avoid false alerts, whitelisting the scanner IP on the firewall/IDS is sometimes proposed. Doing so can **defeat the very control being tested**. If the objective is to measure detection/blocking, agree on whether rules change or not; keep a baseline run under normal policy. If whitelisting is needed for a separate configuration check, document the impact and revert it afterward.

## 7. Building a Verifiable Test Matrix

Each test case should include: objective → source → destination → method → conditions → expected result → evidence → owner.

| ID | Control to Verify | Source / Destination | Bounded Test | Expected Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| `T01` | Guest isolated from management | Test client `VLAN-GUEST` → `10.20.30.1:22/TCP` | One controlled connection attempt in approved window | Connection blocked per policy; no SSH session established | UTC timestamp, client output, firewall policy/log/counter. |
| `T02` | Guest allowed to DMZ web | Test client `VLAN-GUEST` → `10.20.20.10:443/TCP` | Basic TLS/HTTPS setup with valid test request | Connection succeeds; log reflects correct rule | Client output, firewall log, web request ID if present. |
| `T03` | Only jump host manages firewall | Approved jump host → `FW-EDGE-01` | SSH login with assigned read-only account | Only permitted role logs in; actions audited | AAA session log, device syslog, ACL config. |
| `T04` | IPS detects test traffic type | Test endpoint → approved sensor/lab target | Send non-destructive test traffic agreed with SOC | Alert carries test tag, accurate timestamp, and SIEM path | Event ID, sensor log, SIEM event, SOC ACK. |

The key is to **measure what the control is meant to protect**. For example:
- A connection timeout does not by itself prove the firewall blocked it; it could be DNS, routing, a down host, or no listening service. Corroborate with logs/policy or additional checks.
- Testing from the wrong VLAN/VPN yields results unrepresentative of the path under evaluation.
- An “allow” log entry does not guarantee application data flows; distinguish TCP establishment, TLS handshake, and request handling.
- Absence of an IDS alert may stem from the sensor missing traffic, lack of rule coverage, or a broken log pipeline; verify observation points.

## 8. Approval and Scope Change Control

### 8.1. Required Stakeholders

| Role | Primary Responsibility |
| --- | --- |
| Asset / system owner | Confirms testing authority, acceptable risk level, and excluded assets. |
| Network team | Confirms topology, VRFs, ACLs, NAT, window, and recovery plan. |
| SOC / Blue Team | Identifies test traffic, ensures monitoring, handles alerts and stop conditions. |
| Application / Cloud owner | Confirms service impact, dependencies, and tenant/cloud policies. |
| Test lead | Manages scope version, RoE, evidence, reporting, and strict boundary adherence. |
| Change manager / Incident contact | Tracks approvals, coordinates testing windows, and decides on pauses. |

Depending on organization size, one person may hold multiple roles, yet **approval authority must remain clear**. If conditions involve outsourced equipment or partners, obtain appropriate approval from the authorizing organization.

### 8.2. Rules for Handling Out-of-Scope Discoveries

Suppose a test client discovers a domain resolves to a CDN provider IP, or a configuration check reveals a route to a partner network. That is an observation to document in the report, **not automatic scope expansion**.

Proper workflow:

1. Record the initial finding, timestamp, information source, and relevance.
2. Cease all active activity toward the unapproved target.
3. Verify ownership, risk, impact, and requirements for any new method.
4. Update the asset/RoE matrix and obtain formal approval.
5. Resume only after the new scope version takes effect and the execution team knows the change.

Address changes due to cloud autoscaling, DNS rotation, or failover also require updates tied to inventory and ownership; do not treat “same application name” as a license to scan any newly appearing IP.

## 9. Sample Testing Scope Record (Simulated Data)

This YAML document **illustrates a planning record**, not a scanner configuration and not real authorization to test:

```yaml
scope_id: NET-TEST-2026-EXAMPLE-01
version: 1
status: draft                 # Execute only after approval
objective: "Verify guest-to-management segmentation"
authorization:
  asset_owner: "Network Operations - example"
  approver: "Security Change Board - example"
  approval_reference: "CHG-EXAMPLE-001"
  valid_from_utc: "2026-12-01T01:00:00Z"
  valid_to_utc: "2026-12-01T03:00:00Z"
execution:
  testers: ["assigned-test-lead"]
  test_source: "guest-test-client-01 / VLAN-GUEST"
  allowed_methods: ["read-only-config-review", "bounded-connectivity-check"]
  maximum_rate: "defined-per-target-in-runbook"
  stop_condition: "NOC request or observed service degradation"
targets:
  - asset_id: FW-EDGE-01
    address: "10.20.30.1"
    permitted_ports: ["tcp/22"]
    target_use: "verify-deny-from-guest"
  - asset_id: DMZ-WEB-01
    address: "10.20.20.10"
    permitted_ports: ["tcp/443"]
    target_use: "verify-allow-from-guest"
exclusions:
  - "10.20.40.8 production database"
  - "all third-party CDN, ISP and SaaS infrastructure"
  - "any active exploit, denial-of-service or credential attack"
contacts:
  network_operator: "NOC duty channel"
  incident_contact: "IR duty channel"
evidence:
  timestamps: "UTC with synchronization checked"
  storage: "approved restricted repository"
  secret_handling: "redact passwords, tokens and private data"
```

Traceable signatures/approvals, actual asset owners, and measured rate-limit values must be added. `status: draft` must transition through the approval workflow before any test activity. Never treat a self-authored sample file as authorization evidence.

### 9.1. Execution Sequence on the Sample Record

1. Tester and network owner confirm `guest-test-client-01` actually resides in `VLAN-GUEST`; verify source IP and routes from the right vantage point.
2. Network team confirms `FW-EDGE-01` and `DMZ-WEB-01` are within testing authority; SOC/NOC know the test window and source.
3. Within the approved window, perform connectivity checks **only to the listed hosts/ports**; do not expand into port sweeps or subnet discovery.
4. Collect logs from the firewall and target host with UTC timestamps; compare against expected deny/allow.
5. If a sensitive target is unexpectedly reachable, stop at the minimal evidence needed to prove the deviation—do not attempt exploitation or data access.
6. Hand over records, update results, and coordinate remediation in a separate change if needed.

## 10. Evidence, Data Handling, and Reporting Boundaries

Test records are useful when others can reproduce the *testing conditions*, while evidence remains intact and sensitive data is protected.

A minimum evidence set typically includes:

| Component | Contents |
| --- | --- |
| Test case and scope version | `scope_id`, `version`, `test_id`, corresponding RoE clauses. |
| Time and source | UTC, known clock skew, source host, IP/VRF, test account. |
| Target and technique | Asset ID, IP/FQDN at test time, port, protocol, approved method. |
| Observed outcome | Success/failure/unknown; actual messages and attempt count. |
| Corroborating traces | Firewall/IDS logs, request ID, config snapshot, syslog, or related SIEM events. |
| Operational impact | Presence/absence of disruption, ticket, notified contacts, and any stop decision. |
| Integrity and data controls | File origin, hashes where appropriate, repository, permissions, retention period. |

**Distinguish three statuses:** *pass* (meets defined criteria), *fail* (evidenced deviation observed), *inconclusive* (unable to conclude due to DNS/route issues, missing sensor visibility, unresponsive device, or missing data). Never mark an untested case as *pass*.

### Example of a Properly Bounded Conclusion

> Within the approved window, test session `T01` from `guest-test-client-01` to `10.20.30.1:22/TCP` failed to establish. Logs on `FW-EDGE-01` show rule `GUEST-DENY-MGMT` blocked the connection with matching IP, port, timestamp, and traffic direction. Results support the conclusion that **this specific flow** was blocked per policy at the time of testing.

Do not overgeneralize this conclusion to “all connections from Guest to all MGMT assets are always blocked,” because the scope covered only one destination, one protocol, and one test window.

### Coverage Metrics Require Careful Interpretation

- **Asset coverage:** number of assets with executed test cases divided by total valid *in-scope* assets, broken down by method.
- **Control coverage:** number of target controls with corroborated evidence divided by total controls under evaluation.
- **Result distribution:** pass/fail/inconclusive/not run and reasons.
- **Change/exception coverage:** number of approved scope changes, recorded exceptions, and halted tests.

Finding no vulnerabilities after a scan does not prove a system is “completely secure.” Explicitly state exceptions, untested areas, and authority, technique, and time constraints.

## 11. Common Mistakes When Building Scope

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Writing only “test the entire subnet” | Hits sensitive devices, third-party systems, or unapproved targets | Attach asset owner, environment, methods, exclusions, and test source. |
| Treating DNS/FQDN as authority for all returned IPs | Drifts out of scope into CDN/shared hosting or new targets | Verify ownership and contracts before adding IPs; manage changes. |
| Defining only targets while ignoring source and VRF | Tests the wrong path; results do not reflect policy | Specify from-zone, to-zone, interface, and exact VPN/VRF. |
| Enabling all scanner plugins by default | Impacts services, writes data, or tests outside goals | Allowlist approved methods/plugins, safe configs, and proper windows. |
| Ignoring IPv6, NAT, overlays, cloud peering | Leaves gaps/alternate paths unassessed | Inventory and map traffic paths for IPv4/IPv6, VPN, SD-WAN, and cloud. |
| Not defining emergency stop conditions | Slow response during service errors | Set thresholds, on-call contacts, and authority to halt. |
| Altering firewall/IDS to “make scanning easy” unrecorded | Distorts evaluation conditions | Baseline first; record all exceptions and revert afterward. |
| Unversioned and unsigned scope | Scope disputes or use of expired authorizations | Track `scope_id`, version, validity window, approvals, and change log. |
| Reporting only successful tests | Hides untested areas and inconclusive outcomes | Explicitly document not-run and inconclusive tests with reasons. |

## 12. Scope Construction and Acceptance Workflow

```mermaid
flowchart TD
    A["Security requirements and objectives"] --> B["Inventory assets, owners, topology"]
    B --> C["Define in-scope / exclusions"]
    C --> D["Select methods, limits, RoE"]
    D --> E{"Sufficient authority and approval?"}
    E -- "No" --> F["Clarify / adjust / request approval"]
    F --> C
    E -- "Yes" --> G["Preflight: source, target, window, SOC/NOC, backup"]
    G --> H["Execute tests per matrix"]
    H --> I{"Stop condition or scope drift?"}
    I -- "Yes" --> J["Stop, preserve evidence, notify contacts"]
    J --> F
    I -- "No" --> K["Correlate logs, report coverage and limitations"]
```

### Pre-Run Approval Checklist

- [ ] Security objectives and verification criteria are expressed as specific flows and controls.
- [ ] Assets have verified owners, environments, IPs/FQDNs/prefixes, zones, and testing authority.
- [ ] Traffic source, path/VRF/VPN, ports, protocols, and test identity are defined.
- [ ] In-scope, out-of-scope, and conditional lists have no conflicts; all exclusions are recorded.
- [ ] Authority over third-party, cloud, CDN, and SaaS infrastructure is explicitly verified.
- [ ] High-risk methods and actions are explicitly authorized or excluded.
- [ ] Window, rate limits, stop conditions, NOC/SOC contacts, and incident channels are defined.
- [ ] Rules for handling data, secrets, logs, evidence, and retention are finalized.
- [ ] Scope, RoE, test matrix, version, and traceable signatures/approval evidence exist.
- [ ] Stop/recovery plans and an incremental approval workflow for out-of-scope findings exist.
- [ ] Every test case has an expected result, evidence source, and criteria for pass/fail/inconclusive.

**Core principle:** Network testing scope defines both the technical boundary and the legal/organizational authority for assessment. A well-crafted scope lets testers accurately verify defensive layers, measure coverage, and interpret exactly what was tested; any activity beyond that boundary requires prior approval.

## References

- [NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment](https://csrc.nist.gov/pubs/sp/800/115/final): planning, rules of engagement, execution, and security assessment reporting.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): control families for configuration management, network protection, monitoring, and assessment (CA).
- [PTES — Pre-engagement Interactions](http://www.pentest-standard.org/index.php/Pre-engagement): authority, scope, risk, and RoE alignment before penetration testing.
- [RFC 1918 — Address Allocation for Private Internets](https://datatracker.ietf.org/doc/html/rfc1918): private IPv4 addresses used in segmentation examples.
- [RFC 5737 — IPv4 Address Blocks Reserved for Documentation](https://datatracker.ietf.org/doc/html/rfc5737): IPv4 blocks reserved for documentation examples.
- [RFC 3849 — IPv6 Address Prefix Reserved for Documentation](https://datatracker.ietf.org/doc/html/rfc3849): documentation IPv6 prefix.
