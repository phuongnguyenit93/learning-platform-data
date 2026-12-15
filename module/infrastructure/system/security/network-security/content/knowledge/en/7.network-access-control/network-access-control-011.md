# Temporary Access in Network Access Control

## Learning Objectives

After this lesson, you will be able to:

1. Explain **temporary access** in Network Access Control (NAC), distinguishing temporary grants from expiring accounts, network sessions, assigned IP addresses, and permanent access rights.
2. Design authorization policies with **start time, expiration time, resource scope, identity, device, justification, and approver**.
3. Analyze how temporary access is enforced across **802.1X/EAP, RADIUS, VLAN/dACL/SGT, VPN/ZTNA, firewalls, bastions, and IAM/PAM systems**.
4. Describe the flow **request → evaluation → approval → provisioning → monitoring → expiration/revocation → audit**, including active sessions and network outages.
5. Identify risks such as unrevoked expired grants, cached permissions, shared accounts, scope creep, non-compliant devices, and emergency access abuse.
6. Build test scenarios proving access is valid only within the permitted window, **genuinely revoked**, and backed by sufficient investigative trails.

## 1. What Is Temporary Access and Why Is It Needed?

In **Network Access Control**, *temporary access* is the ability for an identity or device to access **a specific set of network resources**, during **a time-bounded window**, under explicit verification conditions. Once expired, once the work ends, or when conditions fail, the access must be revoked.

Common scenarios:

- **Guests and contractors:** need guest Wi-Fi, a support service, or a project zone for a few hours or days.
- **Incident responders:** need to open a connection from a bastion to a production server to resolve an approved ticket.
- **Deployment teams:** need connectivity to a service or management port during a maintenance window.
- **New or non-compliant devices:** admitted only into an **onboarding/remediation zone** to enroll certificates, patch the OS, or install agents.
- **Emergency access (*break-glass*):** uses a dedicated workflow when primary authentication/policy infrastructure fails, with heightened monitoring and accountability.

For example, a contractor is permitted to reach `build.corp.example.test:443` from **09:00 to 17:00 Vietnam time** on a maintenance day. The grant must bind to the contractor's identity, verified device, target app/port, and ticket; staying connected to Wi-Fi after 17:00 **does not mean** they may keep using the application.

The goal of module `SECURITY_NETWORK_SECURITY` is building layered network defenses spanning segmentation, firewalls, VPNs, IDS/IPS, and connection authentication through DNS, wireless networks, cloud, traffic analysis, and threat modeling. Temporary access directly applies these layers to restrict **who can connect where and for how long**, across both internal and remote access.

### 1.1. Temporary Access Is More Than an Expiring Account

| Concept | What Is Bounded | What Is **Not** Guaranteed by That Mechanism Alone |
|---|---|---|
| **Account expiration** | Time an account can still perform new authentications | Previously authenticated sessions may remain active |
| **Access grant expiration** | Time a permission/group/role/policy stays valid | Enforcement points may cache older permissions |
| **Session timeout** | Maximum age of a connection/auth session | A new session may be reissued if underlying rights were not revoked |
| **Idle timeout** | Period of session inactivity | Continuously active sessions persist until another limit hits |
| **DHCP lease** | Duration an assigned IP address is held | Not an authorization window for accessing resources |
| **VPN tunnel lifetime** | Lifetime of a VPN connection or keys/tunnel | Does not replace per-resource authorization checks |
| **Token TTL** | Lifetime of a specific access token | Refresh tokens, cookies, or separate network sessions may survive |
| **Temporary firewall rule** | Window an allow rule is deployed | TCP sessions already tracked by a stateful firewall may need separate handling |

Thus, a sound policy defines **grant expiration**, **session lifetime**, **re-evaluation points**, and **revocation behavior** together.

## 2. Core Principles

1. **Least privilege:** grant minimal scope across resources, protocols, ports, actions, and network segments.
2. **Just-in-time (JIT):** activate access close to when work begins, then expire it automatically.
3. **Just-enough access (JEA):** grant only the actions required—e.g., log-read rights instead of full server admin.
4. **Identity-first:** rely on authenticated individual or workload identities; never treat IP/VLAN as user identity.
5. **Device trust:** check device status, certificates, endpoint posture, and management state when policy requires.
6. **Explicit expiry and revocation:** expiration timestamps are mandatory, never dependent on manual cleanup.
7. **Continuous/periodic evaluation:** re-evaluate when privileges, sessions, risk, or device posture change.
8. **Auditability:** every decision has evidence: who requested, who approved, conditions, start/expiry times, enforcement, and revocation.
9. **Defense in depth:** NAC, microsegmentation/firewalls, applications, and IAM each constrain access at their respective layers.

**Zero Trust** aligns with this mindset: never trust a request merely because a device sits on an “internal” network. Connectivity must be authenticated, authorized per resource, and re-evaluated within the system's capabilities.

### 2.1. Four Axes of Access Limitation

A temporary access grant can be modeled as:

```text
GRANT = {
  actor:        a specific identity,
  device:       permitted device / posture state,
  resource:     application, IP/hostname, segment, or service,
  action:       valid set of actions/ports/protocols,
  time_window:  [not_before, expires_at),
  conditions:   MFA, posture, location/policy, approval,
  ticket:       justification and request ID,
  controls:     logging, rate limiting, reauthentication, revocation
}
```

The half-open interval `[not_before, expires_at)` means access **becomes active at the start timestamp and ceases to be valid at the exact expiration timestamp**. Boundary-time interpretation must be consistent across management and enforcement services.

Access at any instant should be allowed only when **all mandatory conditions** hold. Absent an approved exception, **deny by default** takes precedence.

## 3. Architecture for Enforcing Temporary Access

Typical components:

- **Identity Provider (IdP):** verifies users or workloads, MFA, and identity claims.
- **Policy Decision Point (PDP):** decides whether access is allowed based on time, role, device, location, risk state, and ticket.
- **Policy Administration Point (PAP):** manages policies, approval workflows, and grant issuance.
- **Policy Enforcement Point (PEP):** blocks or allows traffic/sessions at switches, wireless controllers, VPN gateways, ZTNA connectors, proxies, firewalls, or applications.
- **NAC/RADIUS:** binds network-port auth to VLANs, downloadable ACLs (dACLs), Security Group Tags (SGTs), or vendor-specific equivalents.
- **PAM/bastion:** provides bounded, audited administrative sessions; fits commands needing sensitive privileges.
- **Logs/SIEM/asset inventory:** verifies grants, sessions, change history, and actual enforcement effectiveness.

```mermaid
flowchart TD
    U["User / device"] --> R["Request temporary access\nResource + reason + duration"]
    R --> A["Approval workflow\n+ IdP/MFA verification"]
    A --> P{"PDP: conditions\nsatisfied?"}
    P -- "No" --> D["Deny + audit"]
    P -- "Yes" --> G["Grant with grant_id,\nnot_before, expires_at"]
    G --> E["PEP: switch/WLC, VPN/ZTNA,\nfirewall, bastion"]
    E --> X["Permitted resource\nin narrow scope"]
    G --> T["Expiry monitor\n+ posture + risk"]
    T --> C["Re-evaluate / CoA /\nrevoke/disconnect"]
    C --> E
    A -.-> L["Central audit"]
    P -.-> L
    E -.-> L
    C -.-> L
```

Key point: **PDP decides, PEP enforces.** A grant marked expired in the PDP database **is not enough** if the PEP still holds an old ACL or live session.

### 3.1. Common Deployment Patterns

| Pattern | Enforcement Point | Suitable Scope | What Needs Verification |
|---|---|---|---|
| **802.1X with NAC** | Wired switch ports, wireless controller/AP | Users/devices joining LAN/Wi-Fi | RADIUS attributes, reauth, CoA, VLAN/dACL post-timeout |
| **Guest Wi-Fi** | Captive portal + WLC/NAC | Guests accessing Internet or approved portals | Time limits, isolation, sponsor/account, portal logout |
| **VPN** | VPN concentrator/gateway | Remote access to permitted subnets | Tunnel timeout, split tunnel, routes, policy, tokens, live sessions |
| **ZTNA / application proxy** | App-level connector/proxy | Access to one exact application service | Session policy, device posture, backend auth, apps bypassing proxy |
| **Firewall time-based rule** | Firewall/SDN policy | Window opening a path/protocol/port | Session table, rule cleanup, IPv6, alternate network paths |
| **PAM / bastion** | Administrative gateway | Controlled SSH/RDP/DB admin | JIT credentials, session recording, session kill, shared accounts |
| **Cloud IAM + security controls** | Cloud control plane + network policy | Temporary infrastructure changes | Role session expiry, API permissions, separate data-plane controls |

No single enforcement point covers every layer by default. For example, NAC on a switch can place a device in a VLAN, yet the application must still authenticate requests and check data permissions.

## 4. Relationship With IEEE 802.1X, EAP, and RADIUS

### 4.1. Network Port Authentication Flow

For wired networks or WPA-Enterprise, the typical model includes:

- **Supplicant:** client (user or device) performing authentication.
- **Authenticator:** switch or access point/wireless controller protecting the port/SSID.
- **Authentication server:** typically NAC/RADIUS coordinating EAP authentication and system policies.

```text
Client/Supplicant        Switch/AP (Authenticator)      NAC/RADIUS
       |                           |                         |
       | --- EAPoL / EAP --------> |                         |
       |                           | --- RADIUS/EAP -------> |
       |                           | <--- Access-Accept ---- |
       |                           |    + policy attributes  |
       | <--- link permitted ----- |                         |
       |                           |                         |
       |   ... expiry / posture change / revocation ...      |
       |                           | <--- CoA/Disconnect --- |
       |  reauth, change dACL/VLAN,|                         |
       |  or terminate session     |                         |
```

**EAP-TLS** verifies device/user certificates per system configuration; it does not itself decide VLAN group or access duration. **RADIUS Access-Accept** can carry enforcement attributes such as `Session-Timeout`, VLAN assignments, or vendor-specific attributes.

Important details:

- `Session-Timeout` can specify maximum seconds served before the session ends or triggers reauthentication, depending on device and accompanying conditions.
- `Idle-Timeout` limits inactivity on supporting devices; it does not replace an absolute grant expiration timestamp.
- **RADIUS Change of Authorization (CoA)** and **Disconnect-Request** (when supported and securely configured on devices) can modify or terminate active sessions.
- **Dynamic VLAN**, **downloadable ACL**, role, or **SGT** support depends on switch/WLC/NAC capabilities, firmware versions, and integration. Do not assume every device interprets the same attribute identically.
- RADIUS accounting (`Start`, `Interim-Update`, `Stop`) helps reconcile sessions; operations must still verify logs and live sessions if accounting records are lost.

If NAC places a guest into a **remediation VLAN** while firewall policies between that VLAN and production are overly permissive, the design still fails. Access controls must hold across segmentation layers.

### 4.2. MAB and Devices Without 802.1X Support

Devices such as legacy printers, cameras, or IoT gear may use **MAC Authentication Bypass (MAB)** in controlled environments. MAC addresses can be spoofed, so MAB is **not equivalent to certificate or strong identity authentication**.

When granting temporary access to such devices:

1. Place them in a tightly scoped segment matching device type/function.
2. Record asset ID, MAC, switch port or SSID, and sponsor.
3. Permit only required services to specific targets.
4. Enforce time limits, monitor for anomalous behavior, and revoke via NAC/port ACL.
5. Maintain a migration path to stronger identity mechanisms where feasible.

## 5. Lifecycle Workflow of a Temporary Grant

A well-designed system treats temporary access as a **lifecycle-managed object**, not “open a rule and remember to close it later.”

| State | Meaning | Typical Transitions |
|---|---|---|
| `REQUESTED` | Request submitted, undecided | `APPROVED` or `DENIED` |
| `APPROVED` | Approved, not yet active or not yet provisioned | `ACTIVE`, `CANCELLED` |
| `ACTIVE` | Confirmed enforced by PEP | `SUSPENDED`, `EXPIRED`, `REVOKED` |
| `SUSPENDED` | Paused due to posture/risk; may be re-checked | `ACTIVE` or `REVOKED` |
| `EXPIRED` | Past `expires_at` and confirmed deactivated | Terminal |
| `REVOKED` | Terminated early by command/decision | Terminal |
| `DENIED` / `CANCELLED` | Request rejected or withdrawn | Terminal |

In practice, an intermediate state **REVOKE_PENDING / ENFORCEMENT_FAILED** is often needed: the window expired, yet the PEP has not confirmed closure. **Never report “revoked successfully” solely because a revocation job was dispatched.**

### 5.1. Request → Approval

Requesters must provide at least:

- **Who:** user/principal ID, account type, work group, and device.
- **Why:** ticket, maintenance/incident reference, approving business unit.
- **What:** application or resource ID, protocol/port, read/write/admin level.
- **When:** start/expiration timestamps, timezone, and maximum duration.
- **Where/how:** access method (VPN, ZTNA, bastion, guest Wi-Fi), device requirements.
- **Risk:** data sensitivity, exposure, blast radius if abused.

Approvers should be accountable for the resource. Sensitive cases may require the **four-eyes principle** (requester and approver must be different people). Never allow self-approval for production admin privileges without compensating controls.

### 5.2. Activate → Monitor

When the active window begins, the policy engine re-checks:

1. Is the grant still valid and unrevoked?
2. Is the user authenticated by the right IdP with required MFA?
3. Is the device still managed/compliant with valid certificates?
4. Is the resource still in scope with unchanged ownership?
5. Are concurrency, location, risk, and approval limits still satisfied?
6. Did the enforcement point successfully apply the new policy?

Upon privilege escalation changes, lost device management, compromise indicators, or credential exposure, the system must **re-evaluate** and revoke early—never passively wait for expiration.

### 5.3. Expire → Revoke → Verify

At expiration, merely deleting a grant record or removing a user from a group is insufficient. Identify every PEP enforcing the grant and act accordingly:

- **NAC/802.1X:** update policy, trigger CoA, reauthentication, or disconnect per infrastructure; verify effective VLAN/dACL privileges.
- **VPN/ZTNA:** terminate app/tunnel session rights, invalidate tokens or sessions where supported, block re-authentication.
- **Firewall:** remove dynamic rule/object, and inspect **state table/conntrack** behavior for pre-existing connections.
- **Bastion/PAM:** close admin sessions, invalidate JIT credentials, inspect lingering child processes/connections.
- **Cloud/IAM:** expire role sessions or temporary credentials, revoke API rights; data-plane connections may need separate enforcement.
- **Application:** enforce per-request authorization or bounded sessions so an app session does not retain elevated rights.

Always require **confirmation evidence** that access closed: status from the PEP, session terminated / accounting Stop, verification that new sessions fail, and—when policy demands—confirmation existing sessions were severed.

## 6. Design Example: Contractor Accessing an Internal Application

Suppose an enterprise runs an internal app `reports.corp.example.test`. A contractor needs to view reports from 09:00 to 12:00 Vietnam time on a workday, strictly via ZTNA. The environment has an IdP, device posture checks, an application proxy, and centralized auditing.

| Component | Illustrative Policy Value |
|---|---|
| Actor | `contractor-024`, individual IdP identity |
| Device | `managed-device-218`, compliant posture state |
| Resource | `reports.corp.example.test`, HTTPS port |
| Permissions | Read-only in the application; no admin or bulk export rights |
| Start | `2026-11-30T02:00:00Z` (09:00 ICT) |
| End | `2026-11-30T05:00:00Z` (12:00 ICT) |
| Conditions | MFA, fresh session or reauth, posture check, no high-risk alerts |
| Approval | Application owner; record ticket and grant ID |
| Enforcement | ZTNA proxy + application authorization |
| Audit | Request/grant, decisions, sessions, denies, expiration/revocation |

**YAML pseudocode** config example (not syntax for a specific NAC or ZTNA vendor):

```yaml
grant_id: nac-temp-20261130-024
actor_id: contractor-024
device_id: managed-device-218
ticket_id: CHANGE-4821

resource:
  application_id: reports-app
  hostname: reports.corp.example.test
  protocol: tcp
  port: 443
  allowed_actions:
    - report.read

validity:
  not_before: "2026-11-30T02:00:00Z"
  expires_at: "2026-11-30T05:00:00Z"
  max_session_seconds: 1800

requirements:
  idp_authenticated: true
  mfa: true
  device_compliant: true
  access_via: ztna
  approval_id: approval-792

enforcement:
  default: deny
  on_expiry: disconnect_and_deny_new_sessions
  on_posture_failure: revoke
  audit_decisions: true
```

**Why also set `max_session_seconds`?** If a session starts at 11:55, the hard 12:00 ceiling still takes precedence: the session **cannot stay valid until 12:25** just because max session is 30 minutes. Enforce the minimum of **remaining session lifetime** and **remaining grant validity**, while ensuring the PEP disconnects or constrains active sessions per actual capabilities.

### 6.1. Conceptual Decision Logic

```python
def allow_temporary_access(grant, request, now_utc):
    if grant.status != "ACTIVE":
        return False
    if not (grant.not_before <= now_utc < grant.expires_at):
        return False
    if grant.actor_id != request.authenticated_actor_id:
        return False
    if grant.device_id != request.verified_device_id:
        return False
    if not request.mfa_ok or not request.device_compliant:
        return False
    if not request.resource_in_scope or not request.action_in_scope:
        return False
    if grant.revoked or request.risk_blocked:
        return False
    return True
```

This is a **conceptual illustration** at the PDP. In production, source identity and device claims from trusted authenticators, handle race conditions, use transactional storage, guard against clock issues, and account for PEP caching. A function returning `False` after expiry **does not by itself drop** all open connections.

## 7. Time Accuracy and Synchronization

Temporary access is especially bug-prone at time boundaries.

### 7.1. UTC, Timezones, and Expiration Boundaries

- Store timestamps as **explicit timezone-aware instants**, normalized to UTC.
- Render local times using the appropriate region/calendar rules (e.g., `Asia/Ho_Chi_Minh`), never stripping offsets on API payloads.
- Never use bare strings like `2026-11-30 12:00` lacking timezone info in decision logic.
- Define clearly whether expiration occurs **at `expires_at`** or at the end of a second/minute; use `now < expires_at`.
- Extensions must generate a new approval/audit event and re-evaluate access; never let clients extend TTLs themselves.

**Example:** `expires_at = 2026-11-30T05:00:00Z` corresponds to 12:00 ICT. An event at `05:00:00.001Z` must be denied under the half-open interval above.

### 7.2. Clock Drift and Policy Propagation Latency

Clocks across IdP, PDP, PEP, NAC, VPN, and SIEM can drift. Synchronize using reliable NTP/time services, monitor drift, and designate an **authoritative time source** for decisions.

Beyond clock skew, watch for:

- **Propagation delay:** access is revoked centrally, yet not all PEPs have received the update.
- **Policy cache:** PEP reuses a cached decision until re-evaluation.
- **Offline enforcement:** a device misses CoA/Disconnect requests.
- **Queue/worker lag:** expiration jobs fall behind in processing.
- **Clock rollback:** system clock steps backward, skewing lifetimes if code lacks monotonic guards.

Designs need a clear **target revocation latency threshold**, breach alerts, and policies for when a PEP loses contact with the PDP. Sensitive resources may require fail-closed behavior; critical infrastructure continuity plans must be defined and approved prior to an outage.

### 7.3. Commonly Confused TTLs

- **DNS TTL** controls DNS record caching only; it has no bearing on grant validity.
- **DHCP lease** is IP address assignment duration, not an authorization mechanism.
- **TLS certificate validity** marks when a certificate is cryptographically valid; it does not equal business access duration.
- **OAuth access-token expiry** bounds a token; refresh tokens or other sessions may mint fresh tokens unless source rights are revoked.
- **Stateful firewall idle timeout** can keep connections alive well after an allow rule is removed; handle actively if all traffic must halt at expiration.

## 8. Risks and Abuse Involving Temporary Access

| Risk | Possible Consequence | Recommended Control |
|---|---|---|
| **Overbroad grant** | Contractor moves laterally to unneeded networks/apps | Scope by app/resource, segment, and action; deny by default |
| **Expired on paper, session still live** | Access continues past approved hours | CoA/disconnect, session TTL, per-request authZ, conntrack checks |
| **Using permanent privilege groups** | “Temporary” access becomes permanent when forgotten | JIT membership, mandatory expiry, periodic reconciliation |
| **Lack of independent approval** | Requester self-grants sensitive privileges | Approval from resource owner or PAM policy, SoD checks |
| **Shared accounts / generic guest logins** | Poor attribution; revocation impacts others | Per-user identity/session, MFA, sponsor, and audit |
| **Insecure devices** | Data leak or malware pivots from endpoint into network | Posture, endpoint protection, quarantine/remediation zones |
| **Cache or network partition** | A PEP misses revocation updates | Bound policy cache age, health alerts, reconcile and verify enforcement |
| **Spoofed device details** | Relying on MAC/IP alone to bypass policy | EAP-TLS/managed device identity, trusted posture sources |
| **Forgotten alternate paths** | ZTNA blocks, yet direct SSH remains open | Control all ingress/egress, segmentation, firewalls, and apps |
| **Missing logs and correlation IDs** | Cannot reconstruct who held and used access when | Audit grant/decision/session/revoke, sync clocks, centralize logs |
| **Emergency process abuse** | Break-glass becomes a standing admin backdoor | Specific purpose, post-event review, real-time alerts, short TTL |
| **Unbounded repeated renewals** | Temporary access effectively becomes permanent | Limit renewal count/duration, fresh approval and risk review |

An attacker can also abuse a valid temporary grant if a user's account is compromised; MFA, device checks, and anomaly detection remain essential even with short TTL grants.

## 9. Two Scenarios Requiring Dedicated Design

### 9.1. Guest/BYOD Onboarding and Remediation

An office visitor needs Internet access without touching production; an employee's freshly re-imaged laptop needs profiles/certificates before entering the corporate network.

Suggested flow:

1. Connect to guest/onboarding SSID; switch/WLC places device in a restricted segment.
2. User registers with a sponsor or authenticates via SSO per policy, receiving a short-lived grant.
3. System checks device type, certificates, and required posture.
4. PEP allows only Internet, OS/agent updates, or allowlisted onboarding endpoints; avoid default internal access.
5. Once compliant and authorized, apply the new policy via reauthentication/CoA.
6. Upon expiration or sponsor revocation, lock privileges, terminate sessions, and log.

A captive portal **verifying only at the portal step** does not automatically secure every link-layer path. Ensure switch/WLC/firewall controls stay active post-auth, especially for IPv6 and client-to-client isolation.

### 9.2. Break-Glass for Incident Recovery

When the primary IdP or PAM system goes down, on-call staff may need emergency access to restore services. This mechanism must be designed **in advance**:

- Identify authorized on-call personnel, minimal target assets, purpose, and duration limits.
- Store emergency credentials in a controlled vault, with hardware MFA where feasible.
- Monitor usage via real-time alerts and bastion/device audit trails; ship logs to an independent sink if possible.
- Define activation criteria, out-of-band identity verification, and post-incident approval/audit.
- Post-incident: revoke grant, rotate credentials if needed, reconcile configs/sessions, close ticket, and conduct review.

**Break-glass does not mean bypassing all controls.** When an identity component fails, the organization must select specific compensating controls; using emergency accounts for routine daily work is a dangerous anti-pattern.

## 10. Auditing: Proving Access Was Enforced and Revoked

Good auditing answers two questions: **who held access** and **how access was actually used and enforced**.

### 10.1. Events to Log

| Event Type | Key Fields |
|---|---|
| `access.requested` | request ID, actor, resource, justification, requested duration, device |
| `access.approved` / `denied` | approver, decision, conditions, approval ID |
| `grant.created` | grant ID, scope, `not_before`, `expires_at`, policy version |
| `grant.activated` | timestamp, PEP ID, policy hash/version, confirmation status |
| `session.started` / `ended` | session ID, principal, device, VPN/NAC/bastion, timestamps, reason |
| `access.denied` | resource, action, reason code, policy ID, and authenticated source |
| `grant.expired` / `revoked` | cause, trigger actor/condition, revocation dispatch time |
| `enforcement.confirmed` | PEP device, final state, terminated session count, timestamp |
| `enforcement.failed` | enforcement point, error type, retry count, triage priority |
| `access.extended` | old/new grant, new expiry, new approval, and ticket |

Each record should carry `occurred_at` (UTC), `ingested_at`, verified source, `event_id`, and `correlation_id` to tie approval workflows to PEP logs. Logs holding IPs, devices, access history, and identities must be protected per privacy, access-control, and retention policies.

### 10.2. Illustrative Audit Event Example

```json
{
  "event_id": "evt-28744",
  "event_type": "grant.revoked",
  "occurred_at": "2026-11-30T05:00:00Z",
  "ingested_at": "2026-11-30T05:00:01Z",
  "grant_id": "nac-temp-20261130-024",
  "actor_id": "contractor-024",
  "resource_id": "reports-app",
  "reason_code": "EXPIRED",
  "requested_action": "disconnect_and_deny_new_sessions",
  "enforcement": {
    "pep_id": "ztna-gateway-01",
    "status": "confirmed",
    "confirmed_at": "2026-11-30T05:00:01Z",
    "terminated_sessions": 1
  },
  "correlation_id": "access-ticket-4821"
}
```

This is **simulated data**. In real systems, never infer `status=confirmed` solely because a job completed: require confirmation from the PEP and, for sensitive access, verify that new sessions fail and existing sessions ended. If unconfirmed, record `pending` or `failed` and alert.

### 10.3. Useful Operational Metrics

- **Time-bounded grants:** percentage of grants with valid `expires_at` within policy caps.
- **Over-privileged grants:** grants exceeding requested scope/resources or missing approvals.
- **Revocation latency:** gap between scheduled revocation time and PEP confirmation that access ceased.
- **Stale sessions:** sessions remaining active past `expires_at`.
- **Unknown owner:** grants/resources lacking clear accountability.
- **Failed enforcement:** count of CoA/disconnect/rule-removal failures and time to remediate.
- **Exception usage:** break-glass activations, renewal counts, and post-review compliance.

Metrics must clearly specify data sources and scope. “Expiration job succeeded” does not mean **access revocation succeeded across all PEPs**.

## 11. Hands-On Testing in an Authorized Lab

Suppose a lab includes:

- A client `client-A` enrolled with a test identity.
- Test NAC/IdP and a PEP (switch/WLC or ZTNA gateway).
- A test service `app.lab.example.test:443` and a control target `admin.lab.example.test:22`.
- A **10-minute** grant for `client-A` strictly to `app.lab.example.test:443`.

To avoid confusion, mark start time on a UTC clock and keep logs on both the PEP and application.

### 11.1. Test Matrix

| Time / Trigger | Expected Behavior | Evidence |
|---|---|---|
| **Before `not_before`** | App access denied | PDP deny, PEP drop/deny, connection fails |
| **Window opens** | Auth succeeds and PEP applies policy | Grant activated, session start, policy version |
| **Inside window, right resource** | HTTPS connection to app permitted | App access log, session ID, verified source |
| **Inside window, wrong resource/port** | SSH to admin host blocked | Firewall/PEP deny, no network path permitted |
| **Device loses posture** | Revoked or moved to quarantine per policy | Policy decision, CoA, session terminated |
| **At `expires_at`** | No new sessions granted; open sessions handled per design | Grant expired, enforcement confirmed, connection test fails |
| **Post-expiry reconnect** | Denied even if old DHCP lease/tunnel lingers | PEP logs and app authorization |
| **Early revocation by approver** | Access stops before expiry, no out-of-band reactivation | Revoked event, PEP enforcement result |
| **PEP loses contact with PDP** | Follows approved outage policy; does not ignore TTL | Failover/cache logs, alerts, and test evidence |
| **Valid renewal** | Effective only after new approval, expiry change audited | New approval/grant version, full audit trail |

**Do not use a `ping` result to prove application ACLs.** ICMP can be blocked or allowed independently of TCP/443. Test the exact protocol/port/application and correlate PEP logs.

### 11.2. Scoped Active Verification

In an authorized lab, run these commands on the client:

```bash
# Test HTTPS service within lab scope
curl --head --connect-timeout 3 --max-time 6 https://app.lab.example.test

# View UTC time on test machine (Linux)
date -u +'%Y-%m-%dT%H:%M:%SZ'

# If authorized to view host state, record IP and routes
ip addr show
ip route show
```

HTTP `200`, `302`, `401`, or `403` results must be interpreted against application policy. A successful TCP handshake **does not prove the user may read data**; a `401` usually shows the network path reached the app, yet the user is unauthenticated at the application layer.

Also test **sessions opened prior to expiration**, since terminating active sessions differs from denying new connections. If policy demands immediate cutoff, observe exact behavior and remaining session count on the gateway/firewall.

### 11.3. Troubleshooting When Access Persists Past Expiry

If access survives after expiration:

1. Verify timezones, PDP/PEP clocks, and the actual `expires_at` value.
2. Inspect grant status in the policy store; check `expired/revoked` audit logs.
3. Identify the exact PEP and inspect active rules/session tables or assigned roles.
4. Check for alternate paths, IPv6 stacks, session cookies, or still-valid policy caches.
5. Check CoA/Disconnect, job queues, and API responses; triage missing confirmations.
6. Block the path following authorized operational procedures; record timestamps and verification.
7. File an incident/bug with evidence and fix the revocation/reconciliation mechanism.

Never wipe logs or broadly reset configurations mid-investigation; preserve evidence for root-cause analysis.

## 12. Relationship With Firewalls, VPNs, Microsegmentation, and Cloud

Temporary access must fit the broader secure network architecture:

**Firewalls/ACLs:** rules should specify exact source → destination → protocol/port, direction, and time window. Allowing `TCP/443` differs from `UDP/443`; cover both IPv4/IPv6. When removing rules, check effects on stateful connections/NAT.

**VPN/ZTNA:** a VPN may admit a device onto a network; ZTNA typically restricts per application. In both cases, temporary access must bind to specific identities and sessions, with verified expiration and revocation behavior.

**Microsegmentation:** once a device joins the network, target workloads/apps still need restrictive east–west policies. Temporary access to one host does not imply access to the whole subnet.

**IDS/IPS/monitoring:** grant timing and scope give context to detection; anomalous traffic outside active windows or scope warrants investigation. A valid grant does not prove all behavior inside the session is benign.

**Cloud and containers:** cloud security groups, Kubernetes network policies, service meshes, or API gateways enforce restrictions at distinct layers. When workloads churn rapidly, bind access to **resource identities/service accounts** and trusted labels rather than ephemeral IPs; verify selector mechanics and policy versions.

**DNS:** hostnames are convenient yet can resolve to multiple IPs or change over time. If enforcement relies on IPs, define how DNS updates propagate and avoid accidentally opening unintended IPs. Never assume DNS TTL equals access duration.

## 13. Anti-Patterns and Fixes

| Anti-Pattern | Why It Is Dangerous | Fix |
|---|---|---|
| “Temporary” access without `expires_at` | No machine-enforced end boundary | Require UTC timestamp, max caps, and renewal flow |
| Adding contractor to `network-admin` group for weeks | Over-privileged, broad scope, easy to forget | Resource-scoped JIT roles, short timeouts, approvals |
| Removing user from group only | Granted sessions and PEP caches survive | Revoke at every PEP, disconnect/reauth, verify |
| Granting access by office public IP | Many users share one IP; does not prove identity | IdP + device identity + per-session policy |
| Guest Wi-Fi with long-lived shared password | Hard to revoke one guest and hard to trace | Sponsor/per-guest credentials or proper guest identity |
| Using DHCP lease as authorization duration | User can keep connecting with old lease | NAC policy and enforcement independent of DHCP |
| Setting session timeout yet allowing unlimited re-issue | Access extends past approved hours | Enforce absolute expiry during reauth/token refresh |
| Defaulting to permit-all on PDP outage | Any new session bypasses checks | Approved outage policy scoped by resource sensitivity |
| Opening firewall while app skips role checks | Users read/write excessively over valid network path | Enforce role/action authorization at application layer |
| Ignoring failed revocations | False confidence while old access stays live | Alerting, bounded retries, reconciliation, honest status reporting |
| Logging without grant/session IDs | Cannot link approvals to traffic and revocations | Propagate correlation IDs across IAM/NAC/PEP/SIEM |

## 14. Exercises and Answers

**Exercise 1 — Grant Expired, Tunnel Remains.** A contractor's grant expired at 12:00. IAM removed the contractor from the group, yet an earlier VPN tunnel still accesses an internal subnet at 12:15. Was temporary access properly revoked?

**Answer:** **No.** Group removal only updated the identity source; the VPN/firewall enforcement point did not block the existing session. Disconnect/re-evaluate and inspect live sessions/routes/firewalls, while recording revocation latency.

**Exercise 2 — MAB and IoT Devices.** A camera lacking 802.1X support is allowlisted by MAC for 24 hours. Can you be certain the traffic sender is the legitimate camera?

**Answer:** No. MAC addresses can be spoofed. Use an isolated segment, restrict destinations/protocols, lock switch ports and inventory, monitor behavior, and move to strong identity where feasible.

**Exercise 3 — Session Cap.** A grant runs 09:00 to 11:00, with a 60-minute max per session. A user logs in at 10:50; can the session continue until 11:50?

**Answer:** Under a policy with a hard 11:00 expiration, **no**. The one-hour session timeout is a secondary cap; the system must end access at 11:00 and confirm enforcement.

**Exercise 4 — Port Testing.** A contractor has TCP/443 access only to one app. `ping` succeeds, yet `curl` HTTPS fails to connect. What is the right conclusion?

**Answer:** `ping` uses ICMP and does not prove TCP/443 is permitted. Check DNS, routes, PEP, TCP/443 ACLs, TLS, application listener, and app policy during the grant window.

**Exercise 5 — Outage Duration.** When the IdP fails, a break-glass account is used to fix a firewall. Do audit logging and time limits still apply?

**Answer:** Yes. Enforce narrow scope and short duration, alternate verification, real-time monitoring, post-incident review, credential revocation/rotation afterward, and independent log storage if possible.

**Exercise 6 — Cloud Controls.** An engineer receives a temporary cloud IAM role for 30 minutes to modify a security group. After expiry, a TCP connection to the workload still works. Is that a contradiction?

**Answer:** Not necessarily. IAM role expiration controls **API/control-plane** rights, not active **data-plane** connections. Separate firewall/security-group/app policies are needed if the goal is cutting active traffic flows.

## 15. Design and Acceptance Checklist

- [ ] Verified **actor/owner**, device, or workload identity.
- [ ] Access scoped by **resource, protocol/port/action**—not entire subnets when one app suffices.
- [ ] Justification, ticket, approval, and duration caps aligned with risk level.
- [ ] UTC `not_before`, `expires_at`, and accurate boundary-time handling.
- [ ] Appropriate MFA/auth method; device posture evaluated per policy.
- [ ] Issuance, renewal, early revocation, and break-glass workflows clearly defined.
- [ ] PDP/PEP compatibility: reauthentication, CoA, disconnect, policy push, and confirmation receipts.
- [ ] Verified both **new sessions** and **existing sessions** post-expiration.
- [ ] Policy covers IPv4/IPv6, VPN routes, split tunneling, firewall states, and alternate paths.
- [ ] Handled caching, disconnects, clock drift, queue lag, retries, and reconciliation.
- [ ] Logs link grant ID, session ID, request/approval ID, PEP, timestamps, rationale, and outcome.
- [ ] Monitored expired grants, stale sessions, failed revocations, and ownerless grants.
- [ ] Tested in lab: pre-start, active window, post-expiry, posture loss, early revoke, PEP failure, renewal.
- [ ] DNS rules, segmentation, service management, and apps work together to block ungranted paths.

## 16. References

- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): model for deciding and enforcing access by resource, identity, and context.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): Access Control, Identification and Authentication, and Audit and Accountability families.
- **IEEE 802.1X**: port-based network access control, supplicant, authenticator, and EAP authentication.
- [RFC 5216 — The EAP-TLS Authentication Protocol](https://www.rfc-editor.org/rfc/rfc5216): foundations of certificate-based authentication in EAP-TLS (see also [RFC 9190 — EAP-TLS 1.3](https://www.rfc-editor.org/rfc/rfc9190)).
- [RFC 2865 — Remote Authentication Dial In User Service (RADIUS)](https://www.rfc-editor.org/rfc/rfc2865): RADIUS attributes and authentication/authorization exchange.
- [RFC 2866 — RADIUS Accounting](https://www.rfc-editor.org/rfc/rfc2866): Start/Stop records and accounting.
- [RFC 5176 — Dynamic Authorization Extensions to RADIUS](https://www.rfc-editor.org/rfc/rfc5176): CoA and Disconnect-Request for modifying authorized sessions.
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): timezone-explicit timestamp representation.

**Key takeaway:** Temporary access is genuinely “temporary” only when **granted to the right entity, for the right resource, for the right window, and revoked across every relevant enforcement point**. Expiring in a database or ticket is only one step; results must be proven via PEP state and live access tests.
