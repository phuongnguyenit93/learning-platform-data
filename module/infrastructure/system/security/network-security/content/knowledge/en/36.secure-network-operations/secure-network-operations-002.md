# Port Opening Request Process

## 1. Why Is Opening a Port a Security Change?

A request to “open port 443” sounds simple, yet it can alter trust boundaries across multiple network zones. A single firewall rule permitting an overly broad source, the wrong direction, or no expiration can create an unintended access path to a sensitive service. Conversely, rejecting every connectivity request disrupts business operations and encourages users to build hard-to-control workarounds.

In the **Secure Network Operations Governance** chapter of the **SECURITY_NETWORK_SECURITY** module, the port-opening process is part of secure network architecture governance: tying application needs to network segmentation, firewalls/ACLs, VPN/ZTNA, IDS/IPS, DNS, Wi-Fi, and cloud infrastructure. Every change must be assessed, approved, implemented, verified along the **actual traffic path**, monitored, and revoked when no longer needed.

**Core principle:** open only the exact flow from **specific source → specific destination → specific protocol/port**, within the necessary scope and duration; preserve evidence of who requested it, who decided, which configuration changed, and the post-change outcome.

After this lesson, learners can:

1. Convert a vague “open port” request into a verifiable connection flow record.
2. Assess risk based on source/destination zones, service sensitivity, authentication method, and duration.
3. Assign responsibilities across the service owner, network team, security team, and change management.
4. Prepare a change plan, pre/post-checks, rollback, and monitoring.
5. Handle variants such as NAT, IPv6, VPN, cloud security groups, Kubernetes, UDP, and proxied connections.
6. Automate expiration lifecycle management and *configuration drift* controls.

## 2. Understanding Port, Service, and Flow Accurately

A **port** is a field in transport protocols such as TCP or UDP used to distinguish communication endpoints. Port 443 commonly serves HTTPS, 22 commonly serves SSH, and 5432 commonly serves PostgreSQL; however, **a port number does not authenticate the application type**. Any service can listen on port 443, and HTTPS can run on other ports.

At the L3/L4 policy level, a flow is typically described by a **5-tuple**:

```text
(source_ip, source_port, destination_ip, destination_port, protocol)
```

When writing a change request, include context that a 5-tuple lacks: session initiator, zone/VRF/VPC, application and owner, device/user identity, duration, policy enforcement point, NAT, return path, and data risk.

### 2.1 Example of a Well-Defined Flow

The `order-api` application in the APP subnet `10.20.10.0/24` needs access to PostgreSQL `10.20.30.15` in the DATA zone during an application migration.

| Attribute | Example Value |
| --- | --- |
| Source asset | `order-api` application servers with actual IPs `10.20.10.21` and `10.20.10.22` |
| Source zone | APP-PROD |
| Destination asset | PostgreSQL `10.20.30.15` |
| Destination zone | DATA-PROD |
| Protocol / destination port | TCP/5432 |
| Initiation direction | APP → DATA; new TCP sessions initiated from APP |
| Purpose | Application DB connectivity during migration cutover |
| Duration | Approved window only; auto-expires after migration |
| Logging level | Log sessions/rule actions per approved logging policy |
| Control verification | APP is allowed; USER/GUEST must be denied to TCP/5432 |

`10.20.0.0/16` is an illustrative private address block in a lab model and does not identify any real system. If only two source hosts need access, specify those exact `/32` addresses or the corresponding resource identity group—**do not expand the rule to the entire APP subnet**.

### 2.2 Statefulness and Return Traffic

With a **stateful firewall**, a rule `APP → DATA TCP/5432` allowing new connections typically also permits return packets belonging to that same session. Do not add a separate “DATA → APP all ports” rule because of return traffic. With **stateless** ACLs or NACLs, the return path may require explicit rules for *ephemeral ports* used as source ports; the exact port range depends on the operating system, appliance, and platform.

Scenarios that must be stated explicitly:

- **Inbound**: from the Internet/VPN/external zones toward internal services; identify termination points at a WAF, reverse proxy, load balancer, or host.
- **Outbound/egress**: internal applications initiating outbound connections; never open the entire Internet merely to reach one target API.
- **East-west**: internal workloads communicating across subnets, VLANs, VRFs, or VPCs; these may bypass perimeter firewalls.
- **NAT/proxy**: IP/port values on each side of the device may differ; an accurate mapping table is required.
- **IPv4 and IPv6**: IPv4 rules do not automatically apply to IPv6; dual-stack hostnames may select a different path.

```mermaid
flowchart LR
    R["Requester: application owner"] --> P["Specify source, destination, port, duration"]
    P --> S["Security and impact assessment"]
    S --> A["Approval"]
    A --> C["Create change with rollback"]
    C --> T["Test ALLOW and DENY"]
    T --> M["Monitor / manage expiration"]
    M --> X["Approved renewal or revocation"]
```

This diagram shows the standard lifecycle; emergency cases may use an expedited path, yet must still preserve traceability and post-implementation review.

## 3. Mandatory Information in a Port Opening Request

A sentence like “open connectivity from server A to server B” is insufficient for implementation. Standardize the request form with the following fields:

| Category | Required Data | Why It Is Needed |
| --- | --- | --- |
| Identification | Ticket ID, requester, application/asset owner, environment (DEV/UAT/PROD) | Establishes accountability and links to change management |
| Business | Function requiring connectivity, impact if denied, related diagrams/docs | Confirms valid business need and priority |
| Source | Exact IP/CIDR/host/identity, zone, VRF, VPC, VLAN, VPN role | Prevents overly broad source scope or wrong placement |
| Destination | IP/CIDR/FQDN, service/VIP, subnet, zone, owner | Identifies where packets actually arrive after DNS/NAT |
| Protocol | TCP/UDP/ICMP or other protocol, destination port/range | Distinguishes control mechanisms and connection behavior |
| Direction & state | Session initiator, return path, stateful/stateless | Prevents unnecessary bidirectional openings |
| Application layer | Service name, TLS/mTLS, authentication method, authorized users/roles | Opening a port does not replace application authn/authz |
| Timeframe | Start time, end time, or periodic review schedule | Prevents temporary exceptions from becoming permanent |
| Data classification | Type of data traversing the connection, sensitivity, and risk | Guides compensating controls and extra logging |
| Path | Expected firewall/ACL/SG/NGFW/WAF, NAT, route/VPN/peering | Identifies the exact enforcement points to modify |
| Testing | ALLOW cases, DENY control checks, tester, and PASS criteria | Catches overly broad openings or broken flows |
| Operations | Change window, approvers, rollback, on-call, monitoring | Enables safe recovery if an incident occurs |

**Do not accept** requests such as “open all ports for convenience,” “allow the whole Internet to the database network,” “source IP unknown yet, just use `0.0.0.0/0`,” or “leave it permanent and figure it out later.” If dynamic IPs are a genuine requirement, adopt identity-based access, proxies, private endpoints, or supported resource groups.

### 3.1 Example of a Standardized Ticket

```yaml
ticket_id: NET-2026-042
environment: PROD
application: order-api
requester_role: application_owner
business_purpose: "PostgreSQL connectivity during application migration"
source:
  zone: APP-PROD
  addresses:
    - 10.20.10.21/32
    - 10.20.10.22/32
destination:
  zone: DATA-PROD
  address: 10.20.30.15/32
transport: TCP
destination_ports: [5432]
connection_initiator: APP
policy_expectation: allow_only_listed_sources
data_classification: internal_sensitive
network_controls:
  - inter_zone_firewall
application_controls:
  - database_authentication
  - tls_if_supported_and_required
validity:
  start_utc: "2026-12-01T02:00:00Z"
  end_utc: "2026-12-08T02:00:00Z"
verification:
  allowed_probe: "APP hosts -> DATA TCP/5432"
  denied_probe: "USER/GUEST -> DATA TCP/5432"
  expected_logging: "rule_id, timestamp_utc, src, dst, action"
change_id: "CHG-2026-042"
status: proposed
```

This is **request-description data**, not a configuration to apply directly to a firewall. All timestamps and addresses are examples. If the service sits behind NAT or a load balancer, document both the client-facing endpoint and the real backend so external and internal addresses are not confused.

## 4. Roles and Approval Authorities

Organizations may use different ITSM workflows, yet core accountabilities should remain clear:

| Role | Core Responsibilities |
| --- | --- |
| **Requester / Application Owner** | Explains business need, confirms IPs/ports, users, and application flows; validates post-change; maintains ownership |
| **Asset/Data Owner** | Confirms target systems and permitted data access; approves impact on sensitive assets |
| **Network/Platform Engineer** | Analyzes topology, routes/NAT, and existing policies; designs minimal rules; implements, tests, and rolls back |
| **Security Architect/Analyst** | Evaluates zones, risk, alternatives, rule scope, compensating controls, and telemetry |
| **Change Manager/CAB (where applicable)** | Coordinates change windows, operational dependencies, and tiered release approvals |
| **SOC / Operations** | Configures monitoring/alerts, handles anomalies, operates and reviews logs |
| **Post-Deployment Service Owner** | Renews or requests closure when no longer needed; participates in periodic reviews |

Separate the **requester**, the **risk assessor**, and the **person authorized to apply changes** according to system criticality. For minor changes matching pre-approved templates, certain steps may be automated; for Internet → management/PROD connections, stricter scrutiny is required.

Approval must never be reduced to “a ticket exists.” Record *who accepted which risk, for which path, and until what date*. If an owner changes roles or a service is retired, rules must have a handover or revocation mechanism.

## 5. Risk Assessment and Selecting Controls

### 5.1 Factors Determining Risk Level

| Factor | Lower-Risk Example | Requires Closer Scrutiny |
| --- | --- | --- |
| Source | Two identified workloads inside a trusted zone | Any Internet, GUEST, broad contractor networks |
| Destination | Canary/test service, hardened API | Databases, domain controllers, hypervisors, management planes |
| Port/service | Controlled application port | SSH/RDP/SMB/database exposed to untrusted zones; large contiguous port ranges |
| Authentication | mTLS, RBAC, MFA where appropriate, app policies | Legacy services, default passwords, unauthenticated endpoints |
| Segmentation | Single path through a clear control point | Multiple paths across VPN/peering/proxies, route leaking |
| Duration | Temporary, auto-expiring | No owner, no review date |
| Data | Non-sensitive health checks only | PII, financial data, trade secrets |
| Monitoring | Rule ID, flow logs, and appropriate alerts | Missing telemetry or uncorrelatable sessions |
| Availability | Isolated change, clear rollback | Affects HA, routing, or widely shared dependencies |

**A port number alone does not determine risk.** TCP/443 can carry highly sensitive administrative APIs; TCP/5432 in an internal application network still requires authentication, TLS, and proper authorization. Evaluate based on *usage and exposure*, not solely on well-known port tables.

### 5.2 Applying the Principle of Least Privilege

Prefer options that shrink the attack surface:

1. Permit only required sources; avoid whole subnets when specific hosts or identities can be specified.
2. Permit only required destinations; avoid selecting large server groups when only one service needs access.
3. Permit only the protocol and destination ports actually used; never use `any/any`.
4. Restrict **session initiation direction**, user/device groups, or conditional access where controls support it.
5. Attach an **expiration date** to testing, migration, and incident-response flows; long-lived flows still need a review schedule.
6. Layer authentication/authorization at the target service, transport encryption, monitoring, and rate limiting as appropriate.
7. Block unapproved alternate paths (IPv6, VPN, Wi-Fi, cloud peering, management interfaces).

Direct inbound exposure can often be avoided using **reverse proxies, API gateways, private endpoints, service meshes, ZTNA, or identity-aware brokers**. However, those components also require assessment of their own policies, latency, failure modes, and operational ownership.

### 5.3 Selecting Approval Tracks by Change Type

| Request Type | Suggested Handling |
| --- | --- |
| Narrow internal flow matching a pre-approved security pattern | Standard change via verified template, automated checks, and logging |
| New flow between two PROD zones or to sensitive data | Review by service owner, network, and security; test in an appropriate environment |
| Internet → public application via WAF/reverse proxy | Verify TLS, authentication, WAF, DDoS protection, backend target, and logging |
| Internet → SSH/RDP/database/management plane | Heightened scrutiny; prefer bastion/ZTNA/VPN with MFA or eliminate exposure |
| Temporary rule for migration/troubleshooting | Expiration date, alert thresholds, and automated removal after expiry |
| Emergency change during a critical incident | Authorized expedited path recording rationale/time, rollback, and post-implementation review |

Do not treat this table as a rigid universal approval scale: data sensitivity, resilience requirements, and internal regulations may mandate stricter thresholds.

## 6. Standard Workflow from Intake to Closure

### Step 1 — Intake and Input Validation

The ticket handler verifies mandatory fields: source/destination, protocol, destination port, network zone, purpose, owner, duration, environment boundaries, and test plan. If details are missing, request clarification; **never guess** addresses, ports, or rules from an application name.

**Example:** “APP needs database access” must be clarified into “`10.20.10.21/32` and `10.20.10.22/32` initiate TCP to `10.20.30.15/32:5432` during the migration window.”

### Step 2 — Reconcile Against Inventory and Current State

- Verify that assets exist and have accurate owners, current IPs/CIDRs, and zones; avoid reassigned IPs.
- Check DNS (if FQDN is used), load balancers/VIPs, NAT mappings, and the source-to-destination path.
- Inspect routes, VRFs, firewalls/ACLs, security groups, network policies, host firewalls, and IAM/ZTNA if applicable.
- Check whether an existing rule already permits the flow; avoid duplicates or rules shadowed by higher-priority rules.
- Confirm the service is actually listening at the destination and satisfies application security requirements.
- Review past incidents/violations and zone policies; consider cloud, VPN, and Wi-Fi dependencies.

**A connection currently failing does not automatically mean a firewall rule is missing.** The cause could be DNS, routing, a down listener, certificates, application auth, or the return path.

### Step 3 — Path and Enforcement-Point Analysis

```mermaid
flowchart LR
    A["APP / initiating source"] --> B["Gateway / VRF / route"]
    B --> C["Inter-zone firewall/ACL"]
    C --> D["NAT / LB / cloud fabric"]
    D --> E["Host firewall"]
    E --> F["Service / destination"]
    C -. "Rule, counter, log" .-> SOC["SOC / SIEM"]
    E -. "Host/app event" .-> SOC
```

This is a generalized model; actual paths vary, especially when source and destination share a subnet or traverse overlays/tunnels. Before opening a flow, confirm **where the rule takes effect**, both forward and return paths, which device translates addresses, and whether any bypass path exists.

**For stateful firewalls:** evaluate policy for *new* connections from the source. **For stateless ACLs/NACLs:** evaluate both ingress and egress, including ephemeral ports used as source ports on return traffic. **For NAT:** document pre-NAT and post-NAT tuples so rules bind to the address seen at that enforcement point. **For dual-stack:** evaluate IPv4 and IPv6 separately.

### Step 4 — Risk Assessment and Recorded Approval

Security and asset owners confirm legitimate need, least-privilege scope, and compensating controls. If a change breaches segmentation policy, record an exception decision stating *reason, conditions, accountability, expiration, detection method, and closure plan* instead of silently adding a rule.

An approval decision should capture complete details:

```text
Decision: APPROVED / REJECTED / NEEDS_REVISION
Ticket: NET-2026-042
Approved tuple: 10.20.10.21/32,10.20.10.22/32 -> 10.20.30.15/32 TCP/5432
Zones: APP-PROD -> DATA-PROD
Validity: 2026-12-01 02:00 UTC to 2026-12-08 02:00 UTC
Constraints: log connections; no alternate management exposure
Approvers: App Owner, Data Owner, Network Change, Security reviewer
Revalidation: positive APP probe + negative USER/GUEST probe
```

Approval data must be bound to a **specific ticket revision**. If the implementer widens the source, changes the destination, alters the protocol, or extends the duration relative to the approved version, re-evaluation is required.

### Step 5 — Prepare Implementation and Rollback Plan

The implementation plan should specify:

- Proposed configuration, rule order, object groups, tags/comments, ticket reference, and expiration; verify no existing policy is overwritten.
- Current configuration for comparison and a procedure to return to the pre-change state.
- Target devices and zones; maintenance window, HA pairs, and out-of-band management access.
- ALLOW/DENY test cases, application checks, counters/logs, and baseline metrics.
- Stop conditions: loss of management connectivity, spike in application errors, abnormal latency, policy bypass, or broken telemetry.
- Rollback steps (removing the exact new rule/object and restoring prior state), accountable person, and post-rollback verification.

For Infrastructure-as-Code policies, submit changes in version control, review the *diff*, run lint/policy-as-code checks, apply via an approved pipeline, and record the commit/change ID. Avoid manual edits across multiple consoles without syncing back to the source of truth.

### Step 6 — Implement Within Approved Scope

The implementer applies only the minimal designed policy, checks commit/sync status on the device or platform, and confirms no out-of-scope changes occurred. For HA firewall pairs, verify configuration and session-state sync between nodes; for cloud SGs or Kubernetes, observe control-plane and dataplane policy convergence across relevant interfaces/pods.

A **policy-intent** example:

```yaml
rule:
  id: NET-2026-042
  action: allow
  direction: new_connection_from_app_to_data
  source_zone: APP-PROD
  source_ips:
    - 10.20.10.21/32
    - 10.20.10.22/32
  destination_zone: DATA-PROD
  destination_ip: 10.20.30.15/32
  protocol: tcp
  destination_port: 5432
  log: true
  change_reference: CHG-2026-042
  owner: order-api
  expires_at_utc: "2026-12-08T02:00:00Z"
```

This sample expresses **desired intent**. Never assume every firewall natively supports `expires_at_utc`, application identity, or identical syntax. If a platform lacks native rule TTL, ITSM/automation must track and remove rules in a controlled manner.

### Step 7 — Test from Actual Sources and Verify Evidence

Minimum verification must include:

1. **In-scope ALLOW:** from an approved APP host, connect to DATA on TCP/5432 and complete the handshake/service check per granted privileges.
2. **Out-of-scope DENY:** from USER/GUEST or an unauthorized APP host, attempt the same destination/port and confirm the expected control blocks it.
3. **No protocol/port bleed:** verify adjacent ports, UDP/5432, or management ports were not inadvertently opened unless authorized.
4. **Application functionality:** L4 connectivity alone does not prove DB authentication, TLS, application ACLs, or business transactions work.
5. **Logging and monitoring:** rule ID, source/destination, UTC timestamp, action, NAT session, and required alerts appear at expected destinations.
6. **Related paths:** IPv6, VIPs/load balancers, VPN/remote roles, and DR/failover paths if within business scope.

**Example bounded verification commands in a lab or authorized host:**

```bash
# On the APP source host: check local route and expected IP/interface
ip route get 10.20.30.15

# On an approved APP host: test TCP/5432 with a 3-second timeout
nc -vz -w 3 10.20.30.15 5432

# On DATA: verify the service is actually listening
ss -lnt '( sport = :5432 )'
```

For the DENY control check, run a similar connection test **from an authorized USER/GUEST test host** and collect the corresponding policy log. A timeout alone does not prove the firewall blocked the flow; the target could be down, routing could be broken, or the server could be unresponsive.

Where packet capture is authorized, use a short, bounded capture without retaining sensitive payloads:

```bash
# On an authorized lab interface, stop automatically after 20 matching packets
sudo tcpdump -nni eth0 -c 20 'host 10.20.30.15 and tcp port 5432'
```

A capture at the source only proves packets left or arrived at that interface. To confirm **where a drop occurred**, correlate counters, rule hits, session/NAT tables, or logs at the firewall/destination. For UDP, there is no TCP handshake to observe; use safe protocol-specific probes and telemetry at both ends.

### Step 8 — Acceptance and Operational Notification

After testing, the implementer updates the ticket:

- **Post-change config:** rule ID/object, position, zones, ports, apply timestamp, commit/diff, HA status.
- **Evidence:** ALLOW/DENY test results, application check, control logs, and return-path data if needed.
- **Sign-offs:** application owner confirms business function, network confirms data plane, security reviews any exceptions or deviations.
- **Monitoring:** rule owner, review schedule, anomalous-usage alerts, and scheduled revocation date.
- **Limitations:** if a case could not be tested, mark it `INCONCLUSIVE` or `NOT_TESTED`; never mark everything PASS merely because the application works.

If a rule is found to be overly broad or protective checks fail, roll back or narrow scope per the approved plan before closing the ticket.

### Step 9 — Review, Renewal, and Revocation

Every rule needs an **owner and lifecycle**. At expiration, automation triggers a confirmation or controlled removal of the temporary rule; if still needed, the service owner must justify it and obtain a fresh renewal approval. When an application retires, IPs change, or a project ends, revoke the rule and verify dependencies.

For long-lived rules, schedule reviews according to risk tier. Seeing no traffic for several weeks **does not prove** a rule is unused: it could serve DR/failover or periodic batch jobs. Reconcile with the service owner, traffic history, and architecture before deletion.

## 7. Test Result Scoring Table

| Outcome | Criteria | Action |
| --- | --- | --- |
| **PASS — ALLOW** | Authorized source reaches exact service, logs exist, and application performs expected behavior | Archive evidence and proceed to DENY checks |
| **PASS — DENY** | Out-of-scope source is blocked at the expected control, with control check showing target is healthy | Save rule hit/log and source/destination/UTC |
| **FAIL — too broad** | Unauthorized source/port/direction still connects | Identify higher-priority rules, route/NAT, roll back or fix |
| **FAIL — broken** | Authorized flow fails; fault isolated and linked to the change | Check routing, listener, ACL/SG, return path, auth; remediate or roll back |
| **INCONCLUSIVE** | Timeout only or missing logs, wrong source zone probe, or target unavailable | Add measurement points; do not assert policy verdict |
| **NOT TESTED** | Required verification could not be performed | Record reason, risk acceptor, and retest plan |

In a **stateful** system, return packets of an ALLOW session do not imply a reverse-direction new-session rule is open. Test **new session** initiation explicitly in the reverse direction if segmentation requires verifying it.

## 8. Contexts Requiring Special Handling

### 8.1 Internet Ingress, DMZ, WAF, and Reverse Proxy

A request to “open TCP/443 from the Internet to web” must define exact termination points:

- Internet client → public load balancer/CDN/WAF on 443.
- WAF/reverse proxy → backend application over a controlled private path.
- Application → database under a separate policy if required.
- The web origin must reject direct Internet connections if the architecture mandates traversing the WAF.

Opening a firewall port alone does not guarantee proper TLS configuration, strong application authentication, or active WAF enforcement. Verify **services and policies at every hop**, including potential unintended direct origin exposure.

### 8.2 Egress to SaaS and Dynamic FQDNs

SaaS targets can rotate IPs across regions, CDNs, or cloud providers. An FQDN does not automatically become a safe firewall object: verify how the control resolves DNS, refreshes caches, handles CNAMEs, IPv6, wildcards, and TLS SNI where applicable. If stable application identification is unsupported, consider an explicit proxy or private endpoint.

Requests should state the *specific SaaS service, approved hostnames, account/role, protocol, port, data classification*, and how IP changes are handled. A rule `APP → 0.0.0.0/0 TCP/443` can be vastly broader than the goal of “calling one API.”

### 8.3 VPN/ZTNA, Wi-Fi, and Management Network Segmentation

User source IPs may be assigned dynamically after VPN or NAC authentication. Bind requests to **user groups, device posture, pool addresses, target zones, and authentication policies**, rather than opening an entire VPN pool when only one group needs access. Guest Wi-Fi and BYOD typically reside in different trust zones; tests from the corporate LAN do not represent VPN or guest SSID paths.

Administrative SSH/RDP/HTTPS should prefer **bastions, ZTNA, or MFA-enforced VPNs**, identity-aware policies, and session logging. Do not use a broad network rule as a substitute for administrative access controls.

### 8.4 Cloud: Security Groups, NACLs, Routes, and Private Endpoints

In cloud environments, a single flow can depend simultaneously on route tables, security groups, network ACLs, gateways, peering/transit gateways, cloud firewalls, and host policies. Some platforms pair stateful SGs with stateless NACLs; **verify exact provider semantics** before opening return traffic and ephemeral ports.

Bind rules to lifecycle-managed identities/resources where supported, retain IaC diffs, and check for drift. When using private endpoints, ensure DNS, routing, and policies steer clients to the private endpoint; opening a port to a public IP when the app uses a private endpoint will not fix the flow.

### 8.5 Kubernetes, Microservices, and Service Mesh

A pod A → service B request is not necessarily solved by external cluster firewalls. Check:

- Actual workload namespaces and labels, Services/VIPs, endpoints, and ingress/egress policies.
- Whether the CNI supports and enforces **NetworkPolicy** as expected.
- Whether egress gateways, NAT, ingress controllers, or a service mesh alter identities or paths.
- Whether service-mesh mTLS and authorization policies permit the request once L3/L4 connectivity passes.

Do not assume NetworkPolicy denies all traffic by default across every cluster; actual behavior depends on existing policies and the dataplane. Adding an allow rule while omitting DNS egress, backend target ports, or identity policies can still break the application.

### 8.6 UDP, ICMP, DNS, and Specialized Services

Services such as DNS, NTP, syslog, and IPsec VPN use UDP or multiple protocols/ports. For instance, DNS commonly uses UDP/TCP 53, though clients may use DoT/DoH per policy; NTP typically uses UDP 123; some tunnels use UDP 500/4500 or custom protocols depending on design. Never open auxiliary ports blindly: inspect service requirements and observed traffic.

ICMP has no TCP/UDP port; it uses types and codes relevant to diagnostics and **Path MTU Discovery**. Blocking ICMP indiscriminately can cause hard-to-diagnose failures. Procedures should specify exact protocol/type/code for ICMP rather than entering a bogus “port 0.”

## 9. Emergency Changes and Exception Handling

During an active incident or critical service restoration, organizations may permit an **emergency change** with an expedited approval chain. Even then, ensure:

1. Impact and duration are confirmed; open only the minimal flow needed for restoration.
2. Ticket, requester, authorizing decision-maker, and emergency rationale are recorded.
3. Pre-change snapshots/diffs and a rollback plan are captured beforehand whenever possible.
4. Continuous monitoring runs during the emergency window, alerting on unexpected traffic.
5. An **expiration** and an on-call person responsible for post-recovery removal are assigned immediately.
6. A **post-implementation review** verifies the rationale, impact, removal, and transition to a proper long-term design.

**Never use the “emergency” label to bypass authorization or change trails entirely.** If a temporarily broad rule must be accepted, document the added risk, time window, why a narrower option was impossible, and compensating controls. Afterward, a temporary broad rule must never silently become permanent.

## 10. Automating Controls and Preventing Configuration Drift

At high ticket volume, manual workflows easily miss TTLs, duplicate rules, or wrong zones. Structured steps can be automated while keeping risk-appropriate human approvals.

**Automation should support:**

- Input schema validation: valid IP/CIDR, ports, protocol, owner, and expiration; reject `any/any` without an approved exception.
- Reconciliation against inventory, service catalog, CMDB, zones, and environment tags.
- Comparing requested rules against active policies to detect duplicates, shadowed rules, overlaps, and scope expansion.
- Threat/policy guardrails: Internet → management, GUEST → DATA, PROD → nonprod, weak management protocols, unlogged paths.
- Generating a change plan and diff for reviewer sign-off; using version control, pipelines, and least-privilege deployment identities.
- **Idempotent** deployment where platforms support it: re-running the same request does not create duplicate rules.
- Running probes from real hosts in the source zone, archiving DENY control evidence, rule hits, and service confirmation.
- Tracking expirations, removing temporary rules, and flagging out-of-band changes.

```mermaid
flowchart TD
    I["Standardized request"] --> V["Validate schema, CMDB, zone"]
    V --> Q{"Passes guardrails and approved?"}
    Q -->|No| R["Reject / clarify / request exception"]
    Q -->|Yes| D["Generate policy diff + rollback"]
    D --> P["Controlled apply"]
    P --> T{"In-scope and out-of-scope tests pass?"}
    T -->|No| B["Rollback + open incident/change defect"]
    T -->|Yes| M["Monitor + expiry + owner review"]
    M --> E["Approved renewal or revocation"]
```

**Policy-as-code** should include **negative checks**. For example, the pipeline should verify not only that APP → DATA:5432 is allowed, but also that USER/GUEST → DATA:5432 remains denied. This catches new rules that inadvertently break active segmentation.

## 11. Sample Incidents and Investigation Approaches

### 11.1 Ticket Approved, Yet Connection Still Times Out

**Context:** Network added an allow rule APP → DATA TCP/5432; the application team still reports timeouts.

Investigation steps:

1. Confirm the application runs on the expected source IP and targets the expected destination IP (including DNS/VIP/NAT).
2. Check `ip route get` on APP, VRF, gateway routes/ACLs, and firewall counters.
3. Verify whether SYN packets leave APP, reach the firewall, and which rule action matches.
4. Inspect return paths, asymmetric routing, stateless NACLs, and host firewalls.
5. Check listeners on DATA and DB logs; do not open random extra ports just to “test.”
6. Document findings. If the network passes traffic and the DB rejects authentication, hand off to the app/DB owner.

**Key takeaway:** adding a rule might not address the root cause. Workflows should include pre/post-analysis to avoid “widening permissions bit by bit” until it works.

### 11.2 Application Works, Yet the Rule Is Overly Broad

**Context:** After opening APP → DATA, unauthorized USER machines can also connect to DATA:5432 over TCP.

This is **FAIL — too broad**, regardless of whether the primary application works. Inspect rule order, object groups, source NAT, alternate routes, other firewalls, and host/cloud policies. Collect client and control evidence, roll back or restrict the rule, rerun USER/GUEST → DATA negative tests, and record preventive lessons.

### 11.3 Service Changes IP After Failover

**Context:** Clients were permitted to the primary backend. After failover, DNS or a VIP points to the secondary backend and policy was not updated, breaking the application.

The fix requires identifying the destination address owner and adopting a more stable pattern: target pools/load balancers, private endpoints, identity-based resource groups, or controlled automated updates. Never open huge ranges merely to anticipate arbitrary future IPs.

## 12. Sample Final Ticket Closure Report

```yaml
ticket: NET-2026-042
change: CHG-2026-042
result: completed
applied_at_utc: "2026-12-01T02:08:00Z"
policy_ref: FW-APP-DATA-042
approved:
  sources: ["10.20.10.21/32", "10.20.10.22/32"]
  destination: "10.20.30.15/32"
  protocol: tcp
  destination_port: 5432
verification:
  allowed_flow:
    location: APP-PROD
    network: pass
    application: pass
  denied_flow:
    location: USER
    expected: deny
    observed: deny
    firewall_evidence: "flow-log-ref-123"
  reverse_session: observed_as_stateful_reply
  monitoring: enabled
expiry_utc: "2026-12-08T02:00:00Z"
owner: order-api
reviewer: security-reviewer
rollback_ref: "rollback-plan-CHG-2026-042"
notes: "Simulated outcome to illustrate evidence structure"
```

Identifiers in this template are simulated; in production, link tickets, commits, rule IDs, timestamps, and logs stored in an appropriately controlled repository. Avoid pasting passwords, tokens, or sensitive payloads into tickets.

### 12.1 Process Quality Metrics

| Metric | How to Interpret |
| --- | --- |
| **Time from complete request to decision** | Measures review speed without rewarding skipped assessments |
| **Incomplete request rate** | Reflects the need to standardize forms and guide app owners |
| **PASS ALLOW and PASS DENY rate** | Measures both enabling applications and preserving segmentation |
| **Overbroad / ownerless rule count** | Signals accumulating architectural risk |
| **On-time temporary rule revocation rate** | Measures lifecycle control effectiveness |
| **Out-of-process / drift change count** | Measures adherence to baseline configurations |
| **Rollbacks or post-port-open incidents** | Indicates quality of route, HA, and pre-change testing |
| **Time to close overdue exceptions** | Reflects capacity to retire risk debt |

Metrics must not be interpreted in isolation. For instance, “very fast approval times” paired with many overly broad rules and missing DENY evidence can indicate that critical security checks are being skipped.

## 13. Pre- and Post-Port-Opening Checklist

### Before Approval

- [ ] Valid business owner, asset/data owner, and ticket exist.
- [ ] Exact source, destination, zone, protocol, port, session direction, duration, and purpose are specified.
- [ ] Inventory, DNS, NAT/VIP, routes, VRFs, VLANs, VPCs, VPNs, and IPv6 have been reconciled.
- [ ] Existing rules were checked; no more least-privilege alternative is suitable.
- [ ] Data sensitivity, authentication, encryption, WAF/IDS/IPS, logging, and alternate paths were assessed.
- [ ] Risk-tiered approval decision exists, including any formal exception.
- [ ] Implementation, testing, and rollback plans, maintenance window, and on-call contacts are defined.

### After Implementation

- [ ] Deployed rule matches the approval exactly, with ID, owner, change ID, and expiry/review dates.
- [ ] Authorized ALLOW source connects to the right service; application-layer testing performed if needed.
- [ ] Out-of-scope DENY remains enforced; no unintended ports/zones were opened.
- [ ] Evidence exists at the firewall/SG/ACL or intended enforcement point, not merely a timeout.
- [ ] NAT, return paths, HA, IPv6, and failover within change scope were verified.
- [ ] Logging/monitoring receives events without unintentionally recording secrets.
- [ ] Ticket records outcomes, sign-offs, test limitations, and revocation schedule.
- [ ] Cleanup upon end-of-need, periodic reviews, and overdue alerts are in place.

## 14. Self-Assessment Questions

1. Why is a request to “open TCP 443 from the Internet to the server” insufficient for an engineer to configure a firewall safely?
2. Distinguish between destination port and ephemeral source port, and explain the impact on stateless ACLs.
3. With an APP → DATA TCP/5432 rule on a stateful firewall, is it necessary to open the entire DATA → APP direction? Why or why not?
4. Why is a connection timeout from USER to DATA insufficient evidence that the DENY policy works properly?
5. When a service uses an FQDN with changing IPs, what points must be checked before choosing a domain-based firewall object?
6. Does port 443 automatically guarantee TLS encryption and application authentication?
7. What audit trails, expiration limits, and post-implementation checks should a temporary emergency change have?
8. Why must both valid ALLOW connections and out-of-scope DENY connections be tested after every change?
9. When traffic crosses cloud security groups, NACLs, NAT, VPN, and host firewalls, where should evidence be collected to identify the enforcing control?
10. Should a rule with zero hits over the past month be deleted immediately? Who should be consulted and what must be verified?

**Reference guidance:** NIST SP 800-41 Rev. 1 (*Guidelines on Firewalls and Firewall Policy*), NIST SP 800-53 (access control, configuration, monitoring, and change control families), RFC 5737 (IPv4 documentation addresses), along with vendor documentation for firewalls, cloud platforms, Kubernetes CNI, and organizational ITSM processes. Approval policies, logging requirements, and retention must follow internal standards and applicable regulations at the time of deployment.
