# Device control for remote access over VPN and ZTNA

## Learning objectives

After this lesson, you can:

1. Distinguish **user authentication**, **device identification**, **device posture evaluation**, and **resource authorization** within a remote access session.
2. Explain why **successful MFA or a connected VPN does not mean the device is safe**, and why corporate devices must not receive full internal network access by default.
3. Design **pre-connect**, session-establishment, and **continuous in-session** checks using IdP, MDM/UEM, EDR, PKI, VPN/ZTNA gateways, NAC, and policy enforcement points.
4. Build differentiated policies for **managed devices, BYOD, contractors, temporary devices, and non-compliant devices**, with tightly bounded exceptions.
5. Handle risks involving **split tunneling, full tunneling, DNS/IPv6, local LAN, roaming, untrusted Wi-Fi, NAT, and posture-service outages**.
6. Propose mechanisms for **device certificate issuance, renewal, revocation, enrollment lifecycle**, privilege minimization, logging, and response when a device is lost or suspected compromised.
7. Complete a **fully offline access-decision lab** and create a test matrix covering allowed, denied, stale-state, outage, and session-revocation scenarios.

## 1. Problem: who is connecting, from which device, to do what?

An employee uses a home laptop to connect to internal applications. Authentication passes with valid credentials and MFA, yet the laptop might:

- Lack critical security patches or have its host firewall turned off.
- Be controlled by malware while the legitimate user still signs in.
- Be an unmanaged personal machine.
- Use a copied or leaked VPN certificate/profile.
- Sit on public Wi-Fi or a network with untrusted DNS/route configurations.
- Have stopped reporting health to EDR/MDM long ago while holding an active VPN session.

**Device control for remote access** is the process of determining **which device is requesting access, its level of trust and compliance at a given point in time, and precisely which resources it may reach for how long**.

In the `SECURITY_NETWORK_SECURITY` module, this defense layer integrates **VPN, connection authentication, segmentation, firewalls, IDS/IPS, DNS protection, wireless security, and cloud resources**. The goal is not just building an encrypted tunnel, but **maintaining security boundaries** when endpoints operate outside corporate networks.

> **Principle:** Never grant access solely because a connection originates from "a VPN IP" or "an MFA-authenticated account." Decisions must evaluate **user, device, session context, and target resource** together, then enforce and verify them at the right access point.

### 1.1. Concepts commonly conflated

| Concept | Question answered | What cannot be inferred |
|---|---|---|
| **User authentication** | Who is proving right to use the account? | Whether the device is safe enough |
| **Device identity** | Which device/key/certificate is identified? | That the OS is uncompromised |
| **Enrollment/management** | Is the device under MDM/UEM management? | That the device currently meets every requirement |
| **Device posture/compliance** | At a given timestamp, which signals pass? | That status stays valid for every minute of the session |
| **MFA** | Is there additional proof of user authentication? | That the user wasn't tricked or the session hijacked |
| **VPN tunnel established** | Did client/gateway establish a protected transport path? | That client may enter all internal subnets |
| **Authorization** | Who/which device may perform which actions on which resource? | IP/port reachability equals in-app permissions |
| **Segmentation** | Which flows may cross network boundaries? | That every application request is valid |
| **Continuous access evaluation** | Are conditions re-checked while the session stays open? | That every action halts instantly without enforcement |
| **ZTNA** | Identity- and resource-based access via enforcement point | That a device is automatically safe just for using ZTNA |

## 2. Trust model of remote access

### 2.1. Components

- **Endpoint:** laptop, phone, or access device; may be managed, BYOD, or partner-owned.
- **VPN client / ZTNA agent / browser:** software establishing sessions or requests to protected resources.
- **Identity Provider (IdP):** authenticates users and supports MFA, sign-in risk, and session conditions.
- **MDM/UEM:** manages devices, configurations, compliance checks, permissions, and enrollment lifecycle.
- **EDR/XDR or endpoint security:** monitors endpoint security, alerts, and can supply risk/quarantine state.
- **PKI/CA:** issues and manages certificates, keys, lifetimes, and revocation status for devices or services.
- **Policy Decision Point (PDP):** combines signals to allow, deny, require verification, or restrict rights.
- **Policy Enforcement Point (PEP):** VPN concentrator, ZTNA connector/gateway, firewall, proxy, or app gateway enforcing decisions.
- **AAA/RADIUS/TACACS+ per architecture:** handles authentication, authorization, and accounting for respective components; not all VPN products use the same protocol.
- **SIEM/SOC/asset inventory:** stores telemetry, correlates sessions, verifies enforcement, and supports investigation/response.

### 2.2. Trust flow diagram

```mermaid
flowchart LR
    E["Remote endpoint\nVPN/ZTNA client"] --> G["Access gateway / PEP"]
    E -. "Enrollment / posture" .-> M["MDM / UEM / EDR"]
    G <--> I["IdP / MFA"]
    G <--> P["Policy decision"]
    M --> P
    I --> P
    C["PKI / device certificates"] --> P
    P -- "Scoped access decision" --> G
    G --> F["Segmentation / app PEP"]
    F --> A["Approved application"]
    F --> B["Approved admin bastion"]
    F -. "Default deny" .-> S["Other internal systems"]
    G --> L["SIEM / session logs"]
    F --> L
    M --> L
```

The **policy decision** flow does not necessarily traverse every arrow on every packet. Platforms may use bounded tokens/claims, cached data, or asynchronous pushed signals. Know **who enforces and when**, rather than merely drawing a list of services.

### 2.3. Security invariants to preserve

For example, an enterprise sets these invariants:

1. **Only managed, compliant devices with valid certificates** may enter sensitive administrative paths; users must also hold assigned roles and appropriate MFA.
2. **BYOD must not route directly** to server/management networks; allowed only into approved apps via browser/ZTNA/VDI.
3. **Guests/contractors** receive access scoped by contract, resource, duration, and approver; never default employee rights.
4. **When essential conditions cannot be proven**, grant no elevated privileges; fallback cases must be time- and scope-limited.
5. **When a device loses trust**, revocation must act on active network and application sessions, not merely mark "blocked" in MDM.

## 3. Classifying devices before granting permissions

### 3.1. Common groups

| Device group | Example | Verification data | Control approach |
|---|---|---|---|
| **Corporate managed** | Company laptop with MDM/EDR | Asset ID, certificate, enrollment, posture | Access role-appropriate apps; never open all subnets |
| **Corporate managed but non-compliant** | Laptop missing patches or unhealthy EDR | MDM/EDR report, policy version, last check | Deny/limited remediation; restore only once compliant |
| **BYOD** | Personal laptop/phone | User identity, app session, optional device registration | Browser/ZTNA/VDI or tightly scoped app allowlist |
| **Contractor/vendor** | Partner-owned machine | Sponsor, certificate/contract terms, account expiry | JIT/least privilege, brokered access, audit logging |
| **Privileged admin** | Dedicated admin workstation | Managed + attestation/EDR + strong MFA + admin role | Bastion/PAM, strictly scoped targets only |
| **Temporary/incident device** | Replacement machine during outage | Exception approval, manual checks, expiry | Restricted network/zone or apps, heightened monitoring |
| **Unknown/unmanaged** | Endpoint lacking verifiable device identity | Missing enrollment/cert and owner | Deny internal access or direct to onboarding |
| **Headless/automation** | Service host needing remote support | Workload/device identity, service account, time limit | Dedicated support channel; no shared human VPN accounts |

Never dump all groups into one `vpn-users` group with default RFC1918 reachability. Permissions must bind to **resources**, not merely gateway connectivity.

### 3.2. Managed does not mean permanently trusted

An MDM-enrolled laptop can still be lost, run unwanted software, or have checked in days ago. Track:

- Admin-issued `device_id` or `asset_id`.
- `enrollment_status` and owner.
- `compliance_state` and **evaluation timestamp**.
- `edr_health/risk` and report timestamp.
- `certificate_status`, serial, and validity.
- Applied `policy_version`.
- `last_seen_at`, source, data quality, and currently granted access zone.

**"No signal received" must never translate to "compliant".** Systems need explicit states such as `UNKNOWN`, `STALE`, or `UNAVAILABLE`.

## 4. Device identity: knowing which device is connecting

### 4.1. Device identification cannot rely on IP or hostname alone

A VPN IP can be reassigned; one machine has multiple interfaces or tunnels. Hostnames are trivial to rename; Wi-Fi MAC addresses can randomize or be spoofed. Hence **IP/MAC/hostname help observation and correlation, yet are weak authentication proof**.

Stronger signals when properly implemented:

- **Dedicated client certificate** per device, issued by a trusted CA and verified by the gateway.
- **Hardware-protected private key** (TPM/Secure Enclave/secure element) where supported, reducing extraction risk.
- **MDM/UEM device ID** tied to an authoritative source and trusted enrollment workflow.
- **Hardware-backed key attestation** when required by threat model and supported, verifying full trust chains.
- **EDR/asset identity** linked to endpoint state and auth sessions.
- **Cloud instance/workload identity** for workloads instead of ephemeral MACs/IPs.

**A device certificate proves key possession per PKI policy**, not that the machine is free of malware. Attestation likewise reflects specific properties at a point in time, not permanent software cleanliness.

### 4.2. Device certificate lifecycle

1. **Enroll:** asset approved, linked to custodian and device class.
2. **Generate key:** keypair created on device or security module per workflow, restricting private key export.
3. **Issue:** CA issues certificate with appropriate identity, purpose, validity, and scope.
4. **Distribute/configure:** client configured to use certificate for the right gateway/SSID/app.
5. **Verify:** gateway checks cert chain, validity window, intended purpose, identity, and revocation status per policy.
6. **Rotate/renew:** renew prior to expiration; rotate keys periodically or after risk changes.
7. **Revoke:** on loss, transfer, compromise, or offboarding, revoke per playbook.
8. **Retire:** remove enrollment/permissions, clean old configs, update inventory, and retain needed audits.

**CRL/OCSP** mechanisms support revocation checking depending on the product. However, **revoking a certificate does not automatically drop all live sessions** if tunnels/tokens were already issued and the gateway does not revalidate. Incident procedures must include **terminating sessions at the PEP**, revoking tokens, and verifying results.

### 4.3. User certificates differ from device certificates

A system may require:

- User has a valid IdP account and MFA.
- Device holds an enterprise-PKI-issued certificate.
- Device posture is current and valid.
- User/role is authorized for the target resource.

If a single client certificate can be copied across people or machines, the system cannot distinguish devices. If using a **user certificate**, do not confuse it with identifying the physical device by asset ID. Define **subject/claims, mappings, and enrollment authority** separately for each type.

## 5. Posture signals commonly inspected

Posture is a **set of technical conditions aligned to risk**, not a single "antivirus installed" flag.

| Signal | Interpretation | Limitation |
|---|---|---|
| **OS version/build** | Within supported OS list | Version can be misreported without a trusted source |
| **Security patches** | Meets patch recency policy | Selected patches do not guarantee zero vulnerabilities |
| **EDR installed/healthy** | Agent runs with fresh heartbeat/telemetry | Agent presence does not prove host is uncompromised |
| **EDR risk state** | Current risk events/assessment | Has latency and false positives; needs tiered handling |
| **Disk encryption** | Protects data on lost/stolen device | Does not protect unlocked, compromised endpoints |
| **Local firewall** | Host firewall enabled with right policy | Can be overridden; does not replace segmentation |
| **Secure Boot / measured boot** | Boot integrity signals where supported | Platform-specific mechanisms and verification scope |
| **Screen lock / idle timeout** | Reduces walk-up physical risk | Does not stop malware or session hijacking |
| **MDM compliance/enrollment** | Managed device passing rule set | Must check result age and policy version |
| **Jailbreak/root/debug status** | Signs mobile trust boundary was altered | False negatives possible depending on agent capability |
| **Endpoint certificate validity** | Key/cert remains eligible for auth | Does not prove device is currently healthy |
| **Device risk/asset lifecycle** | Lost, retired, suspicious login, compromised | Depends on timely updates from authoritative sources |

Do not apply an identical posture table across all contexts. Privileged admin machines may need stricter rules than portal-only laptops; BYOD may need access paths **not requiring full personal-machine monitoring agents**.

### 5.1. Posture freshness

A `compliant=true` record from 14 days ago is insufficient to authorize a sensitive session today.

Hypothetical policy example:

```text
Device-managed access:
  MDM compliance evaluated within the past 8 hours.
  EDR heartbeat at most 30 minutes old.
  Certificate valid and not marked revoked.
  User sign-in risk within permitted threshold.

Privileged access:
  Requires fresher posture and revalidation when starting privileged tasks.
```

**8 hours / 30 minutes are illustrative figures**, not universal standards. Choose thresholds based on **risk, telemetry capability, network stability, and operational impact**.

### 5.2. Missing signals are a distinct state

```text
PASS       : trusted signal received, fresh enough, meets policy.
FAIL       : trusted signal received, fails policy.
UNKNOWN    : insufficient evidence.
STALE      : evidence too old.
UNAVAILABLE: signal service unreachable or connection failed.
```

**UNKNOWN/STALE/UNAVAILABLE must never auto-convert to PASS.** Define explicit fallback rules: deny sensitive resources, restrict to a remediation zone, or apply a tightly bounded grace period for already-authenticated sessions only when formally approved.

## 6. Pre-connect decision workflow

### 6.1. Proposed flow

```mermaid
sequenceDiagram
    participant U as User / Endpoint
    participant V as VPN / ZTNA Gateway
    participant I as IdP / MFA
    participant M as MDM / EDR / PKI
    participant P as Policy Engine
    participant A as Internal app PEP
    U->>V: Request resource access
    V->>I: Authenticate user and risk
    I-->>V: User claims / session
    V->>M: Check device identity + posture
    M-->>V: Signed/validated assertions + timestamps
    V->>P: User + device + resource + context
    P-->>V: Deny / Remediate / Scoped allow
    alt Eligible
        V-->>U: Grant time-bounded session
        U->>V: Application request
        V->>A: Forward per policy
        A-->>U: Result per app authorization
    else Not eligible
        V-->>U: Deny or redirect to remediation only
    end
```

The diagram shows **logical flow**; implementations do not necessarily execute live MDM/EDR API calls on every request. Cached claims/tokens must maintain **integrity, expirations, scopes, and revalidation rules**.

### 6.2. Non-skippable steps

1. Identify the **requested resource**, not just "connect to company."
2. Authenticate user with IdP and risk-appropriate MFA; prefer phishing-resistant methods where feasible.
3. Verify device identity via organization-issued certificates or trusted mechanisms.
4. Retrieve posture from authoritative sources and verify **timestamps/policy version**.
5. Combine user role, device class, session risk, target app, and context.
6. Decide **deny, scoped allow, remediation, or step-up authentication**.
7. Establish time-limited tunnel/token/session and enforce scoped routes/ACLs/app policies.
8. Log policy decision, PEP action, and correlation across user/device/session.
9. Monitor post-connect state, handle compliance loss, and revoke when needed.

**Note:** Standard OTP/push MFA can fall to real-time phishing or push fatigue; origin-bound phishing-resistant methods (like properly configured FIDO2/WebAuthn) mitigate certain threats. Yet **devices** and **application sessions** still require protection.

## 7. How do VPN and ZTNA control devices?

### 7.1. Network VPN vs. application access

| Attribute | Network VPN | Application-based ZTNA / app gateway |
|---|---|---|
| **Connection scope** | Can grant routes to selected network ranges/zones | Usually restricted to specific apps/resources |
| **Enforcement point** | VPN concentrator + firewall/ACL + applications | Gateway/connector/proxy + identity/app policies |
| **Authentication** | Client/cert, user IdP/AAA, MFA per product | IdP, device context, broker/session per platform |
| **Posture** | Pre-login/post-login checks or NAC integration | Evaluated at app access and continuously per policy |
| **Primary risk** | Misconfigured split routing/ACLs opening lateral movement | Connector bypass, excessive connector rights, or weak app AuthZ |
| **Session governance** | Tunnel timeouts, rekeys, disconnects, routes/NAT/state | Token/session TTL, reauthorization, application logout |
| **Does not guarantee** | VPN encryption ≠ healthy endpoint | ZTNA label ≠ enforced least privilege |

Either can satisfy secure architecture when properly designed. **No product or technology name automatically makes an endpoint trustworthy.**

### 7.2. VPN protocols encountered

- **IKEv2/IPsec:** negotiates and protects IP traffic; certificate, EAP, gateway/route, and endpoint behavior depend on implementation.
- **TLS-based remote access VPN:** typically uses TLS for control/transport per product; inspect server/client auth, ciphers, and session policies.
- **WireGuard-based VPN:** uses public-key peer configuration; user control, MDM/posture, MFA, and authorization usually sit in **an added orchestration/gateway layer**, not WireGuard alone.
- **Browser-based access / reverse proxy:** may avoid full network routes yet still demands user/device/session/app authorization controls.
- **VDI/remote desktop broker:** apps execute inside a managed environment with fewer files landing on BYOD; still needs clipboard, file transfer, printing, session recording, and broker security policies.

**Using an encrypted tunnel does not automatically solve client malware, session theft, app permissions, or internal network risks.**

### 7.3. Server certificates must be validated

Clients must trust **the exact right server/gateway**, not merely "TLS with a lock icon." Verify hostname, CA, validity, and protections against connecting to rogue endpoints; never encourage users to click past certificate warnings to proceed with VPN.

When VPN profiles are deployed via MDM, profiles should be **signed/managed**, stopping users from silently pointing to unknown gateways, while keeping change and rollback plans for server/CA cert rotations.

## 8. Access decisions by user, device, and resource

### 8.1. Sample matrix

| User/role | Device and posture | Requested resource | Suggested decision |
|---|---|---|---|
| Employee | Managed + compliant + valid cert | Internal portal | Allow with bounded session |
| Employee | Managed + compliant | Sensitive finance app | Allow when role authorized and MFA/step-up satisfied |
| Employee | Managed but EDR high-risk | Internal portal | Deny or remediation-only per policy |
| Employee | BYOD/unmanaged | BYOD-supported corporate SaaS | Conditional app/browser access |
| Employee | BYOD/unmanaged | Direct production database | Deny |
| Contractor | Approved managed + active sponsor | Contract-scoped app | Allow scoped by app and expiry |
| Contractor | Managed but expired sponsor | Contract app | Deny and terminate session |
| Admin | Privileged managed + compliant + strong MFA | Bastion/PAM | Allow per ticket/role/JIT |
| Admin | Privileged managed | Direct SSH to all servers | Deny; route through scoped bastion/PEP |
| Any | Revoked device certificate | Internal | Deny; terminate active sessions where possible |
| Any | Fresh posture unavailable | Sensitive app | Deny/step-up/remediation per trust tier |
| Incident responder | Approved emergency device | Designated recovery tools | Temporary narrow scope, heightened monitoring, auto-expiry |

This is a **business model**; the decision engine must translate it into enforceable policies. Never put all users into one `allow 10.0.0.0/8` rule simply because they passed MFA.

### 8.2. Policy rules in pseudocode

```yaml
# PSEUDOCODE - NOT direct configuration for a VPN appliance.
policy_id: remote-device-access-v1
default_action: DENY

device_states:
  - MANAGED_COMPLIANT
  - MANAGED_NONCOMPLIANT
  - UNMANAGED
  - UNKNOWN
  - STALE

rules:
  - id: employee-approved-app
    when:
      user_role: employee
      device_state: MANAGED_COMPLIANT
      certificate_status: valid
      user_mfa: verified
      resource: approved_employee_apps
    action: ALLOW_SCOPED
    session_max_minutes: 120

  - id: privileged-bastion
    when:
      user_role: privileged_admin
      device_state: MANAGED_COMPLIANT
      certificate_status: valid
      phishing_resistant_mfa: verified
      pam_grant: active
      resource: admin_bastion
    action: ALLOW_SCOPED
    session_max_minutes: 30

  - id: byod-saas
    when:
      user_role: employee
      device_state: UNMANAGED
      resource: approved_browser_saas
      user_mfa: verified
    action: ALLOW_APP_ONLY
    session_max_minutes: 60

  - id: remediation
    when:
      device_state: MANAGED_NONCOMPLIANT
      resource: remediation_portal
    action: ALLOW_REMEDIATION_ONLY

  - id: compromised-or-revoked
    when:
      any_device_risk_high: true
    action: DENY_AND_TERMINATE

logging:
  capture_user_device_session_resource: true
  record_policy_version: true
  record_decision_and_enforcement: true
```

Fields like `any_device_risk_high` or `pam_grant` represent **illustrative semantics**. Verify the actual VPN/ZTNA product receives genuine signals, prevents client-side spoofing, and re-enforces policies mid-session.

## 9. Pre-connect and continuous posture

### 9.1. Checking once is not enough

A VPN session can stay open for hours. During that window:

- EDR detects malware post-connect.
- A user disables local firewall or alters device settings.
- MDM flips from compliant to non-compliant.
- A certificate is revoked or the account is locked.
- The user moves to an untrusted network, changes IP, or loses the device.
- An admin grant expires or app access is revoked.

If posture is read only once at login, **access outlives its authorization conditions**.

### 9.2. Continuous evaluation model

```mermaid
stateDiagram-v2
    [*] --> NOT_CONNECTED
    NOT_CONNECTED --> EVALUATING: Access request
    EVALUATING --> ACTIVE: User + device + resource meet policy
    EVALUATING --> REMEDIATION: Device fails remediable conditions
    EVALUATING --> DENIED: Insufficient privileges / identity
    ACTIVE --> REEVALUATE: TTL / event / resource change
    REEVALUATE --> ACTIVE: Conditions still met
    REEVALUATE --> RESTRICTED: Risk rises / grant changes
    REEVALUATE --> TERMINATED: Compromise / revoked / deny
    REMEDIATION --> EVALUATING: Fresh posture verified
    RESTRICTED --> TERMINATED: Conditions not restored
    RESTRICTED --> ACTIVE: Re-evaluated and re-authorized
    ACTIVE --> TERMINATED: Logout / timeout / explicit revoke
    DENIED --> [*]
    TERMINATED --> [*]
```

Not every product supports changing permissions **immediately mid-session**. Some platforms re-evaluate only upon reauthentication, reconnect, or token expiry. Document **time to detect**, **time to decide**, and **time for the PEP to actually block the flow**.

### 9.3. Useful triggers

- **Periodic:** posture TTL, session TTL, token renewal, device check-in.
- **Security events:** high-severity EDR, lost device, credential compromise, cert revocation, disabled user.
- **Operational events:** MDM unenrolled, OS end-of-support, unhealthy agent, CA policy change.
- **Contextual:** anomalous source, device identity shift, sensitive data app access, JIT step-up.
- **Policy updates:** admin rule edits, sponsor revokes access, change ticket expires.

Set hysteresis to avoid flapping: one heartbeat delayed by a few seconds need not kill every low-risk session. Yet **confirmed compromised devices** must never retain elevated access under a grace period.

## 10. Full tunnel, split tunnel, and local traffic

### 10.1. Concepts

**Full tunnel:** most traffic is sent by the client through the VPN gateway per route/policy settings. Usually aims for centralized egress policies, at the cost of bandwidth/latency and potential bottlenecks.

**Split tunnel:** selected targets route over VPN while remaining destinations exit directly via the local network/Internet. Can improve performance, yet requires evaluating security of direct paths and potential **bridging** across network domains.

```text
Full tunnel (illustrative):
Endpoint ---> VPN tunnel ---> Corporate gateway ---> Apps / Internet

Split tunnel (illustrative):
Endpoint ---> VPN tunnel ---> Approved internal apps
         \-> Local Internet ---> Public services
```

**"Full" does not mean every byte is protected** across all OSes: pre-tunnel traffic, route exceptions, captive portals, local LAN, IPv6, or alternate DNS paths can exist. Test per client OS, VPN profile, and live routes.

### 10.2. Risk comparison

| Issue | Full tunnel | Split tunnel |
|---|---|---|
| **Corporate egress inspection** | More centralized if all traffic genuinely crosses gateway | Must add endpoint/web/DNS protection on direct path |
| **Gateway bandwidth** | Higher load, especially video/cloud SaaS | Reduces backhaul for selected traffic |
| **Latency** | Can increase if tromboning via HQ | Usually better for cloud services near client |
| **DNS policy** | Easier to centralize if resolvers enforced and bypass blocked | Needs split DNS, DoH/DoT, and resolver route control |
| **Lateral movement risk** | Persists if VPN grants broad subnets | Can rise if endpoint bridges local and internal simultaneously |
| **Availability** | Gateway outage disrupts broad traffic | Out-of-VPN services can keep working |
| **Privacy/BYOD** | May capture more personal traffic than necessary | Easier to scope work traffic by app/destination |

**Never declare split tunnel always unsafe or full tunnel always better.** Choose based on threat model, device class, endpoint security capability, resources, and corporate policy.

### 10.3. IPv6, DNS, and bypass routes

For dual-stack remote clients:

- Clients may get **IPv4 routes over VPN** while IPv6 exits straight to the Internet.
- DNS queries may hit **OS resolvers, browser DoH, in-tunnel DNS, or local resolvers** depending on config.
- **RFC1918 ranges do not cover all enterprise networks**, including IPv6 ULAs, cloud private networks, shared address space, or NATed addresses.
- Split-horizon DNS may return different answers for the same FQDN by resolver.
- Paths across **proxies, cloud tunnels, Wi-Fi, mobile hotspots, virtual adapters**, and home LANs must be checked.
- **Local LAN access** may be needed for printers or captive portals yet opens a path requiring control during active VPN sessions.

One device can hold **multiple interfaces/upstreams**. Check routing tables and active interfaces rather than trusting a "VPN connected" button.

### 10.4. Kill switch and tunnel loss handling

Some clients support **kill switches** or always-on VPN to restrict traffic if the tunnel drops. Behavior varies by OS and may include exceptions (captive portals, onboarding, DNS, management networks).

Key questions:

1. When VPN drops, do sensitive apps become directly reachable?
2. Switching Wi-Fi to cellular, which sessions auto-reconnect?
3. Does the kill switch cover **both IPv4 and IPv6**?
4. Are internal IP routes cleaned up or left stale?
5. Do DNS resolvers flip to local, leaking internal names or breaking resolution?
6. Upon VPN reconnect, does the client force **reauthentication/posture re-evaluation**?

Do not enable kill switches broadly across BYOD or emergency-response devices without impact testing. Provide recovery guides, minimal exceptions, and support channels if a device loses all network connectivity.

## 11. Post-connect segmentation

### 11.1. A VPN pool is not a single trust zone

Many VPN concentrators allocate IPs from shared pools. If all remote users share a pool allowed to reach the entire internal network, any authenticated device gains a **wide lateral movement surface**.

Segment by:

- User/device role: employee, contractor, admin, BYOD.
- Managed/compliance state and risk signals.
- Resource tier: SaaS, web apps, databases, bastions, management interfaces.
- Time windows and session grants.
- Site/project/tenant/VRF/VPN profile.
- Application context and workload identity.

**Each tier can use distinct pools, group policies, VLANs/VRFs, identity-aware firewalls, or ZTNA connectors**, without necessarily needing separate concentrators.

### 11.2. Sample connection matrix

Using **documentation-reserved IPs** in the lab:

```text
VPN managed clients:    192.0.2.0/26
VPN contractor clients: 192.0.2.64/26
VPN remediation clients:192.0.2.128/26
Approved web app:       198.51.100.20:443
Admin bastion:          198.51.100.30:443
Database service:       203.0.113.20:5432
Remediation portal:     203.0.113.30:443
```

| Source identity/zone | Destination | Service | Expected |
|---|---|---|---|
| Compliant managed employee | Approved web app | HTTPS/443 | Allow per user role |
| Compliant managed employee | Admin bastion | HTTPS/443 | Deny without admin/JIT role |
| Compliant managed employee | Direct database | TCP/5432 | Deny except service account/special path |
| Approved contractor | Assigned app | Approved target/port | Time-bounded Allow |
| Approved contractor | Other internal subnets | Any | Deny |
| BYOD | Approved browser SaaS | HTTPS per app policy | App-only Allow; no full LAN route |
| BYOD | Database and management | Any | Deny |
| Non-compliant managed | Remediation portal | HTTPS/443 | Remediation-only Allow |
| Non-compliant managed | Production app | Any | Deny |
| Compliant privileged admin | Bastion/PAM | HTTPS/443 | Allow with strong MFA + JIT grant |
| Privileged admin | Direct production hosts | SSH/RDP | Deny outside approved admin path |
| Revoked device | Any protected resource | Any | Deny; drop existing sessions |

**Actual PEP state** is what counts. If the gateway assigns group `noncompliant` while the firewall still lets that pool hit databases, the design fails its objective.

## 12. BYOD, contractors, and privileged access

### 12.1. BYOD: restrict permissions, avoid monitoring everything

For personal devices, organizations must balance **security and privacy**:

- Grant app access only via browser, ZTNA, or managed apps where suitable.
- Use short sessions/tokens and control downloads/copying when data protection requires.
- Enforce MFA and minimal conditions without installing agents collecting data beyond disclosed purposes.
- Offer **VDI/remote apps** for sensitive apps without exposing raw network access to the device.
- Scope logging, retention, and remote-wipe abilities under clear agreements.
- When a device fails eligibility, offer an approved alternative rather than bypassing security policy.

**A managed app on BYOD does not make the device corporate-managed**; verify exact data scopes and attested posture signals.

### 12.2. Contractor and third-party access

Design access by **partner, resource, time window, and sponsor**:

1. Individual named accounts; never share a generic `vendor` account.
2. Sponsor approves scope and timeframe, with scheduled reviews.
3. Appropriate MFA, device identity, or remote session broker based on sensitivity.
4. Access only designated hosts/apps; administer via bastion/PAM rather than routing entire subnets.
5. At contract end, auto-expire grants, close sessions, and revoke organization-issued tokens/certs.
6. Audit commands/access as authorized by policy without capturing excessive sensitive payloads.

### 12.3. Privileged access

For production systems and management planes, a **dedicated admin laptop** may require:

- Managed, patched, healthy EDR, valid certificate/attestation.
- Phishing-resistant MFA; admin account separate from daily work account.
- Ticketed bastion/PAM/JIT access with time limits.
- Host/app/port allowlists; no broad admin network routes.
- Session recording or command auditing per authority and law.
- Protected OOB/break-glass for VPN/IdP outages, never turned into an always-on backdoor.

**Break-glass** is an emergency procedure with owners, strong auth, alerting, and post-use audit—not a passwordless account or `allow all` VPN profile.

## 13. Failure conditions and fallback behavior

Good designs answer what happens when a dependency turns unhealthy.

| Failure mode | Risk | Fallback behavior to design |
|---|---|---|
| **IdP/MFA unavailable** | Cannot authenticate new users; outage | HA and controlled recovery paths; never disable MFA by default |
| **MDM API unavailable** | Cannot fetch fresh compliance | Stale/unknown policy, cache bounds, deny sensitive resources |
| **EDR agent offline** | Unknown if endpoint is healthy or tampered | Check last heartbeat and risk; remediation/deny per policy |
| **Cert validation/CRL/OCSP error** | Cannot verify cert revocation status | Explicit soft-fail/hard-fail rules by sensitivity; avoid silent bypass |
| **VPN gateway/node down** | Sessions drop or routes fail over | HA with policy parity, session/state handling, route validation |
| **PDP unreachable** | Cannot obtain new decision | Bounded-TTL local/last-known-good fallback; deny new high privileges |
| **Tunnel drops** | Client may leak direct traffic or DNS | Kill switch/route cleanup, reconnect/re-evaluate |
| **Policy drift across nodes** | Failover opens unintended permissions | Policy parity, version checks, avoid promoting stale nodes |
| **Logging collector down** | Traffic runs without evidence | Buffering, health alerts, independent telemetry sources |
| **Clock skew** | False cert/token expiry, broken correlation | Protected NTP, UTC, drift monitoring |
| **Device offline for days** | Posture too stale; revocations unapplied | Re-enrollment/revalidation before granting access |
| **MDM unenrollment** | Device leaves management with active session | Event-driven revocation, session teardown at PEP |

### 13.1. Grace periods are not default entitlements

A product may retain **last-known-good posture** briefly for active sessions during management-service outages. This aids availability but requires strict rules:

- Applies only to **previously granted permissions**, never new sensitive resources.
- Bounded TTL enforced at the PEP.
- Never grant grace to devices **confirmed compromised/revoked**.
- Audit cache usage and expiration times.
- Trigger health alerts so operators know stale posture is in play.
- Once TTL expires, mandate revalidation or revoke access.

A machine that **never proved compliance** must not become compliant merely because MDM is down.

### 13.2. Fail-open and fail-closed must be scoped to traffic

A gateway losing PDP connectivity yet preserving prior sessions within TTL while denying new sessions is a **hybrid fallback**, not absolute fail-open or fail-closed. Specify behavior separately for **new sessions, existing tunnels, sensitive apps, revoked users, and revoked certificates**.

## 14. Telemetry and session evidence

### 14.1. What should be logged?

| Source | Useful data |
|---|---|
| **VPN gateway/ZTNA PEP** | Session ID, user/device mapping, gateway, assigned IP, tunnel start/end, policy, routes/allowed apps |
| **IdP/MFA** | Principal, auth method, risk, sign-in time, step-up/challenge, token issuance |
| **MDM/UEM** | Device ID, enrollment, compliance state, evaluated-at, policy version |
| **EDR/XDR** | Agent health, risk, quarantine/containment, last heartbeat, event ID |
| **PKI/CA** | Certificate serial, validity, issuance, revocation event, device mapping |
| **Firewall/NetFlow/IPFIX** | Source/dest IP/port, route/zone, allow/deny, timing, session/NAT metadata |
| **DNS/proxy** | Queries, protected DNS actions, app targets within authorized scope |
| **PAM/bastion/app logs** | Target resource, user role, authorization, privileged session |
| **CMDB/asset inventory** | Owner, asset lifecycle, permitted access profile, ticket |
| **Gateway/control plane health** | Policy sync, IdP/PDP/MDM connectivity, cache age, HA state, logging gaps |

### 14.2. Sample alert

```json
{
  "event_type": "remote_access.device_posture_rejected",
  "alert_id": "ra-device-20261128-031",
  "observed_at": "2026-11-28T09:20:00Z",
  "session_id": "vpn-lab-sess-031",
  "user_id": "employee-demo",
  "device_id": "device-lab-024",
  "resource_id": "finance-app",
  "decision": "DENY",
  "reason_codes": [
    "EDR_HEARTBEAT_STALE",
    "DEVICE_COMPLIANCE_UNKNOWN"
  ],
  "posture": {
    "mdm_status": "UNKNOWN",
    "evaluated_at": "2026-11-28T07:00:00Z",
    "edr_last_seen_at": "2026-11-28T07:10:00Z"
  },
  "policy_id": "remote-device-access-v1",
  "enforcement": {
    "pep": "ztna-gateway-lab-01",
    "action_verified": true
  },
  "next_step": "Open approved remediation path and request fresh device check-in"
}
```

This is **synthetic data**. `action_verified=true` should only be logged once PEP enforcement is confirmed, not merely when the PDP sends a directive. Tokens/serials or client addresses should not be exposed publicly if reusable for access.

### 14.3. Correlating IPs by time window

A VPN pool can reuse `192.0.2.42` for two sessions at different times. When investigating flows:

```text
2026-11-28 09:00-09:30 UTC:
  192.0.2.42 -> session-A -> device-A -> user-A

2026-11-28 10:00-10:45 UTC:
  192.0.2.42 -> session-B -> device-B -> user-B
```

Never attribute both to one user solely from matching IPs. Rely on **VPN assigned-IP history, site/VRF, NAT mappings, session IDs, IdP, and device identity** per time window. For ZTNA browser proxies, backend logs may see the **connector/proxy address**, requiring identity-aware headers or correlation IDs.

### 14.4. Protecting privacy and device data

Posture and EDR records may capture installed software, approximate location, accounts, and user activity. Policies should:

- Limit **collected fields** strictly to security purposes.
- Separate personal BYOD data from work activity where feasible.
- Restrict access, encrypt logs, verify sources, and track edits.
- Set retention and access rules compliant with regulations.
- Avoid writing private keys, bearer tokens, session cookies, passwords, or recovery codes to SIEM.
- Audit log viewers and monitor UTC timestamps/clock skew.

## 15. Threat modeling: how device controls can fail

| Scenario | Threat | Defense layers |
|---|---|---|
| Account phished | Unauthorized user auth | Phishing-resistant MFA, IdP risk, token/session controls |
| Device certificate stolen | Device impersonation if private key exportable | Non-exportable keys, revocation, attestation where suitable |
| Managed endpoint malware | Valid tunnel used to access internal network | EDR, device risk, least privilege, app authorization |
| Stale MDM/EDR "healthy" flag | Decisions based on outdated condition | Freshness TTL, continuous evaluation, deny/limited fallback |
| BYOD routed to prod network | Lateral movement and data leaks | ZTNA/app-only, VDI, restricted networks |
| Misconfigured split tunnel | Route/DNS bypasses, dual-network bridging | Route/IPv6/DNS tests, endpoint firewalls, resource scopes |
| Firewall blindly trusts VPN pool | Single account accesses many servers | Identity-aware ACLs, segmentation, bastions |
| Gateway policy sync skew | Failover widens access | Version parity, failover tests, separate health alerts |
| Admin uses standard VPN profile | Elevated tokens/sessions exposed broadly | PAM/JIT, dedicated admin devices, privileged isolation |
| Revoked cert with active session | Lost/compromised device retains access | Terminate VPN/PEP session and revoke app tokens |
| Unknown device spoofs hostname/OS | Bypasses posture via client claims | Verify assertions from authoritative sources, signed/nonce-bound |
| Lost logs/clock drift | Hard to attribute incident to right user/device | UTC/NTP, centralized logs, pipeline health monitoring |
| Fake captive portal/public Wi-Fi | User tricked into wrong gateway or leaks data | Server validation, managed VPN profiles, user training |
| Contractor access never expires | Access lingers post-contract | Sponsor reviews, grant expiry, automated offboarding |

Sound policies stack **independent layers** so a single control failure does not open the entire network.

## 16. Onboarding, device replacement, and offboarding

### 16.1. Provisioning a new device

1. Identify device class and owner (managed laptop, BYOD, contractor, admin, automation).
2. Register asset and approve needed access tier by role/application.
3. Enroll in MDM/UEM if in scope; install EDR/endpoint controls and firewall profiles.
4. Issue device certificates/credentials via PKI; never send private keys via email or chat.
5. Configure VPN/ZTNA client, server validation, IdP/MFA, and trusted network policy.
6. Verify OS patches, disk encryption, agent health, certificates, and time sync.
7. Run **allow/deny tests** across scoped resources, including IPv4/IPv6.
8. Record baseline posture, session, policy version, owner, and revocation triggers.
9. Transition from onboarding/remediation to standard role only after real verification.

### 16.2. When a user replaces or loses a device

- User accounts may persist, yet **the old device identity must be handled independently**.
- Revoke certificates/profiles and delete or lock device enrollment per policy.
- Confirm open VPN/connector sessions are terminated and related app sessions/tokens revoked.
- Update IPAM/CMDB, asset owners, device history, and investigation logs.
- For lost devices, trigger MDM lock/wipe as authorized by policy and alert SOC.
- Never reuse old credentials on a replacement machine "to save re-issuance effort."

### 16.3. Exceptions/JIT access

Exceptions such as a **loaner device temporarily lacking EDR** require:

- **Justification and named approver**.
- Tight **resource allowlist**.
- Automatic **expiration**.
- **Compensating controls:** browser-only/VDI, read-only, session monitoring, strong MFA.
- **Revocation/rollback procedure** and impact review.
- **Post-review** so temporary exceptions never solidify into default policy.

## 17. When a device is compromised: response runbook

### Phase A — Verification and triage

1. Identify **device ID, user, session ID, gateway, posture timestamp, and accessed resources**.
2. Verify EDR/MDM/IdP alerts: true positive vs. false positive, lost device, or already revoked?
3. Assess sensitivity of target apps and currently active flows.
4. Collect evidence and UTC timestamps from gateway/PEP, IdP, EDR, firewalls, DNS, bastion/app logs.
5. Never conclude user/device identity solely from a VPN IP.

### Phase B — Containment

6. If risk is confirmed, **isolate the endpoint** via EDR/NAC/MDM per authority and runbook.
7. **Terminate VPN/ZTNA sessions** at the gateway/PEP; confirm sessions/state are gone.
8. Revoke or disable **device certificates, user tokens, refresh tokens, app sessions, and JIT grants** within scope.
9. Apply firewall/app PEP denies for lingering sessions or alternate paths with clear scope/expiry.
10. For critical assets, weigh **disconnecting forensic access** and coordinate with incident responders.

### Phase C — Verification and recovery

11. Test **new-session deny** for the revoked device using authorized lab/test steps; confirm existing sessions ceased.
12. Assess sessions, connections, or resources accessed during the exposure window.
13. Remediate/reimage as needed, patch, verify EDR/MDM, and rotate keys/certs.
14. Re-enable only once identity and posture are re-verified; never merely wait for a "compliant" flag.
15. Document timeline, changed rules/credentials, impact, rollback, and preventive lessons.

**Closing the VPN window does not automatically cancel application tokens.** For SaaS or open browser sessions, enforce IdP/app-level session and token revocation rules.

## 18. Safe lab: offline access decision simulation

This lab uses **synthetic data**. It connects to no real VPN, scans no networks, sends no requests to gateways, and uses no real credentials.

### 18.1. Defining the lab environment

Suppose the environment has:

```text
Users:
  alice     : employee
  bob       : contractor
  carol     : privileged_admin

Devices:
  corp-024  : managed, compliant, certificate valid
  corp-025  : managed, EDR stale
  byod-002  : unmanaged
  lost-003  : managed but certificate revoked

Resources:
  employee_portal
  contractor_app
  admin_bastion
  production_db
  remediation_portal
```

Goal: evaluate **user role**, **device state**, **MFA**, **posture freshness**, **requested resource**, and **session grant**.

### 18.2. Decision-only Python pseudocode

```python
from datetime import datetime, timedelta, timezone

NOW = datetime(2026, 11, 28, 10, 0, tzinfo=timezone.utc)
MAX_POSTURE_AGE = timedelta(minutes=30)

def decision(user_role, device, resource, mfa_ok, jit_ok=False):
    # Offline demo: assumes device identity and posture signals are already authenticated.
    if device["certificate"] != "VALID":
        return "DENY_CERTIFICATE"

    if not mfa_ok:
        return "DENY_MFA"

    if device["risk"] == "HIGH":
        return "DENY_DEVICE_RISK"

    checked_at = device.get("posture_checked_at")
    fresh = (
        checked_at is not None
        and timedelta(0) <= NOW - checked_at <= MAX_POSTURE_AGE
    )

    if resource == "remediation_portal":
        return "ALLOW_REMEDIATION_ONLY"

    if not device["managed"]:
        if resource == "employee_portal" and user_role == "employee":
            return "ALLOW_BROWSER_ONLY"
        return "DENY_UNMANAGED"

    if not fresh or not device["compliant"]:
        return "DENY_POSTURE"

    if resource == "admin_bastion":
        if user_role == "privileged_admin" and jit_ok:
            return "ALLOW_SCOPED"
        return "DENY_ADMIN_ROLE"

    if user_role == "employee" and resource == "employee_portal":
        return "ALLOW_SCOPED"

    if user_role == "contractor" and resource == "contractor_app":
        return "ALLOW_SCOPED"

    return "DENY_NO_MATCH"

healthy = {
    "certificate": "VALID",
    "risk": "LOW",
    "managed": True,
    "compliant": True,
    "posture_checked_at": NOW - timedelta(minutes=5),
}
stale = {
    "certificate": "VALID",
    "risk": "LOW",
    "managed": True,
    "compliant": True,
    "posture_checked_at": NOW - timedelta(hours=2),
}
byod = {
    "certificate": "VALID",
    "risk": "LOW",
    "managed": False,
    "compliant": False,
    "posture_checked_at": None,
}
revoked = dict(healthy, certificate="REVOKED")

cases = [
    ("employee", healthy, "employee_portal", True, False, "ALLOW_SCOPED"),
    ("employee", stale, "employee_portal", True, False, "DENY_POSTURE"),
    ("employee", byod, "employee_portal", True, False, "ALLOW_BROWSER_ONLY"),
    ("employee", byod, "production_db", True, False, "DENY_UNMANAGED"),
    ("employee", revoked, "employee_portal", True, False, "DENY_CERTIFICATE"),
    ("employee", healthy, "employee_portal", False, False, "DENY_MFA"),
    ("privileged_admin", healthy, "admin_bastion", True, True, "ALLOW_SCOPED"),
    ("privileged_admin", healthy, "admin_bastion", True, False, "DENY_ADMIN_ROLE"),
    ("employee", healthy, "production_db", True, False, "DENY_NO_MATCH"),
]

for role, device, resource, mfa, jit, expected in cases:
    observed = decision(role, device, resource, mfa, jit)
    assert observed == expected, (role, resource, observed, expected)
    print(role, resource, observed)
```

**Critical model limitation:** Here `device["certificate"]`, `managed`, and `posture_checked_at` are **assumed trustworthy**. In real systems, never trust client-supplied JSON/flags; verify certificates/tokens, authoritative APIs, anti-tampering, time sync, revocation, and real enforcement.

### 18.3. Lab extension exercises

1. Set `posture_checked_at` to a future timestamp: the detector should flag a **clock/data error**, not treat it as fresh.
2. Set `risk` to `HIGH`: test whether policy blocks even authorized users/apps.
3. Create a device with `managed=true` and `compliant=false`: verify only the remediation path works.
4. Add `contract_expired=true` and contractor expiration rules.
5. Add `device_lost=true`: must deny and state session-termination actions.
6. Replace `employee_portal` with a finance app: require managed + fresh + authorized role instead of browser-only.
7. Simulate PDP unavailable: should new grants be issued, or only cached sessions held within TTL?
8. Output `decision + reason + source timestamps + policy version`, rather than a bare boolean.

These changes can be analyzed on paper or in a dedicated authorized Python environment; **the lesson does not ask you to take down real VPNs or disable EDR on real machines**.

## 19. Acceptance matrix for VPN device control

| Scenario | Test condition | Expected result |
|---|---|---|
| Managed + compliant | Valid cert, MFA, fresh posture | Only permitted apps/roles; never open entire network |
| Managed non-compliant | Agent reports security failure | Deny sensitive apps; bounded remediation path |
| Unmanaged BYOD | Valid user and MFA | Only approved app/browser/VDI |
| Revoked cert | Lost/revoked device | Deny new connections and terminate existing per policy |
| Expired cert | Validity elapsed | Disallow VPN/new grants with that cert |
| Stale EDR | Heartbeat past TTL | Never assume healthy; apply explicit fallback |
| MDM API down | Cannot retrieve compliance | Deny sensitive new rights; alert telemetry gap |
| User MFA fail | Compliant device | Deny access; device does not replace user auth |
| User role denied | Compliant device + MFA OK | Deny unauthorized app |
| Contractor grant expired | Old session still active | Revoke/reauthorize and block resource |
| Admin lacking JIT | Privileged account, inactive grant | Deny bastion/privileged operations |
| Privileged device HIGH risk | Valid user/role | Deny, terminate, and alert SOC |
| VPN pool segmentation | Corp/contractor share gateway | Role-scoped routes/ACLs only; no lateral movement |
| IPv6 routing | VPN profile with IPv4 + IPv6 | No IPv6 path entering forbidden zones |
| Split tunnel | Direct Internet, corp via VPN | Correct DNS/route policies; no local-to-corp bridging |
| Full tunnel | Tunnel loss/Wi-Fi switch | Kill switch/fallback per profile; no sensitive bypass |
| Split-horizon DNS | Internal name from remote endpoint | Resolves via right zone resolver; no out-of-policy leaks |
| Gateway HA failover | Active node drops | Peer maintains equivalent policy; opens no new routes |
| App session post-VPN revoke | VPN cut, app token remains | Verify token/session revocation per threat model |
| Log collector outage | VPN and apps running | Telemetry loss alert; buffer/independent source if supported |
| Retired device reappears | Old enrollment disabled | Cannot automatically regain access |
| Policy rollback | New rule causes false positives | Audited revert; verify positive and negative cases |

**Successful tests require evidence at the PEP**, not just decision labels in IdP/MDM. A TCP timeout can also mean the server is down, DNS failed, or routing broke; test valid traffic to a healthy listener and inspect policy logs.

## 20. Checking configuration on clients and gateways

In an **authorized lab**, non-destructive checks on a Linux client include:

```bash
# Current addresses, interfaces, and routes:
ip -br addr
ip route
ip -6 route

# Check DNS resolvers on systems using systemd-resolved:
resolvectl status

# Test an authorized lab service:
curl --head --connect-timeout 3 --max-time 6 https://portal.lab.example.test

# Test reachability to a policy-denied lab host:
nc -vz -w 3 198.51.100.30 443

# Record UTC timestamp for event/log correlation:
date -u +'%Y-%m-%dT%H:%M:%SZ'
```

`portal.lab.example.test` and example IPs must be provisioned in **private lab DNS/routing**; they do not exist or route on the public Internet by default.

Interpreting results:

- `curl` returning `401/403` means traffic reached the **HTTP layer** and the app rejected it; it does not prove VPN/firewall denied packets at L3/L4.
- `nc` succeeding proves only basic TCP connectivity, **not application authorization**.
- `nc` timing out may stem from firewall, routing, listener, or upstream; check PEP logs and packet/flow counters.
- If `ip -6 route` shows a direct IPv6 route, assess real policy rather than assuming IPv6 enters VPN.
- Machine DNS resolvers may differ from browser/DoH or per-interface resolvers; inspect per product and policy.
- Avoid commands that **disable EDR/firewalls, dump credentials, scan subnets, or break production tunnels** to test policy.

### 20.1. Testing new and existing sessions

When revoking a device certificate, test at minimum:

1. Are **new VPN sessions** from the revoked device denied?
2. Are **already-open VPN sessions** terminated within the SLA?
3. Can **existing app tokens/sessions** still access protected resources?
4. Do **alternate proxy/connector paths** enforce the same revocation?
5. Have **routes and firewall state** updated without stale conntrack entries?
6. Can **other valid users/devices** still connect normally?

Testing only item 1 cannot prove complete revocation.

## 21. Troubleshooting common scenarios

### 21.1. User authenticates yet VPN is denied

Check in order:

- IdP/MFA success, account status, and entitlements.
- Device identity mapping, certificate chain/validity/revocation.
- MDM enrollment/compliance `evaluated-at` and posture policy version.
- EDR heartbeat/risk, time sync, and agent health.
- Gateway group policy, session limits, network reachability, and reason code logs.
- PDP/MDM/CA outage or expired cache TTL.

**Never fix by disabling device certificate checks or skipping posture for all users.** Any exception needs scope, approver, and expiry.

### 21.2. VPN connected yet applications unreachable

Possible causes:

- Missing destination/VRF routes or wrong split tunnel.
- DNS returning wrong IPs from resolver/view.
- Firewall/PEP blocking active role or misrouted IPv6.
- Application authorization rejecting user despite network reachability.
- MTU/PMTUD, NAT, proxy, certificate validation, or gateway failover.
- Device policy changed mid-session while app token remained unrefreshed.
- Target server offline or listener down.

Inspect **session role, route tables, firewall policy ID, app logs, DNS answers, and health**. Separate network-layer drops from HTTP `401/403` or TLS handshake errors.

### 21.3. Client connects yet traffic bypasses VPN

Inspect:

- Whether split/full tunnel profile is properly applied.
- Route metrics, VPN interface/virtual adapter, local LAN exceptions, and IPv6 routing.
- DNS policy and browser DoH/DoT.
- Per-app VPN routing, platform exclusions, or cloud SaaS breakouts.
- Whether another gateway/proxy carries the traffic.
- Verify via authorized gateway flow logs and observation points.

**An "up" VPN interface does not prove all sensitive traffic crosses it.**

### 21.4. Device blocked due to stale posture during network loss

Possibilities:

- MDM/EDR agent couldn't check in due to lost Internet/DNS/PKI.
- Clock skew caused invalid timestamps or cert checks.
- Endpoint proxy/captive portal blocked access to verification services.
- Posture token expired and gateway could not refresh.
- RADIUS/PDP/gateway HA nodes hold differing policies.

Recover via a tightly scoped **remediation path**, never opening production access to update agents. Re-evaluate afterward and confirm normal rules resume.

## 22. Common mistakes

| Mistake | Why it is dangerous | Remedy |
|---|---|---|
| **MFA success = safe device** | Real accounts can log in from compromised endpoints | Device identity + posture + least privilege |
| **Has client cert = compliant** | Cert proves key/identity, not patches/EDR | Combine PKI with MDM/EDR |
| **Managed = trusted forever** | Devices fall out of compliance | Freshness TTL, continuous evaluation |
| **VPN connected = reach any subnet** | Opens lateral movement | Resource/role-based policy, segmentation |
| **Trust client-reported hostname/MAC** | Trivial to spoof/change; IPs shift | Verified device ID/cert, session correlation |
| **Posture boolean without timestamp** | Stale evidence | Store evaluated-at, policy version, source |
| **MDM failure defaults to allow** | Lost decision point opens access | Fail-closed/bounded TTL fallback |
| **EDR installed = uncompromised host** | Agents can be bypassed or lag | Layered risk signals and response |
| **Failing to revoke existing sessions** | Lost device keeps working | Terminate VPN + revoke app tokens/sessions |
| **BYOD gets full network VPN** | Unmanaged devices enter LAN | Browser/VDI/ZTNA app-only |
| **Contractors share one VPN account** | No attribution; hard to revoke | Named identities, sponsors, JIT expiry |
| **Admins sign in via standard VPN profile** | High privileges exposed broadly | Dedicated privileged path, bastion/PAM |
| **Testing only IPv4** | IPv6/DNS/overlays bypass policy | Dual-stack/route/DNS negative tests |
| **Assuming split tunnel is always wrong** | Forces excessive backhaul or broad BYOD spying | Align with threat model and egress controls |
| **Assuming full tunnel protects everything** | Exceptions, local routes, pre-tunnel leaks exist | Inspect live routes and PEP enforcement |
| **Ignoring lost device/offboarding checks** | Old credentials survive departures | Lifecycle management, revoke certs/tokens/roles |
| **Quarantining on any delayed EDR heartbeat** | False positives trigger outages | Tiered grace and bounded remediation |
| **Logging tokens/private keys to SIEM** | Exposes access secrets | Redaction, RBAC, secure storage |
| **Assuming policy decision was enforced** | Gateway/firewall missed rule update | Read back PEP/sessions and verify traffic |
| **Opening management routes for convenience** | Exposes management plane to weak endpoints | Bastions, JIT, admin roles, direct deny |
| **No runbook for IdP/MDM outages** | Sparks ad-hoc unsafe bypasses | HA, protected break-glass, staged recovery |
| **Testing only allow flows** | Fails to catch unauthorized paths | Positive + negative + existing-session tests |

## 23. Review questions and answers

**Q1 — User passed MFA.** An employee uses a personal laptop lacking EDR and passes MFA. Should they receive access to the entire corporate VPN subnet?

**Answer:** **No**. MFA authenticates the user, not device posture. Use BYOD app-only/browser/VDI per policy; deny direct routes to sensitive networks.

**Q2 — Device certificate.** A laptop holds a valid client certificate yet EDR reports high-risk. Is allowing connection solely for the valid cert right?

**Answer:** **No** if policy requires low device risk. A cert proves one identity/key aspect; posture/risk is an independent gate. Deny/contain and investigate.

**Q3 — Stale posture.** MDM recorded compliant at 08:00; it is now 16:00 and policy permits max 2-hour-old data. Decision?

**Answer:** State is **STALE**, insufficient to grant new sensitive access; require check-in/revalidation or remediation per policy. Never assume true because the last check passed.

**Q4 — Device revocation.** CA revoked a lost laptop's cert, yet the existing tunnel stays active. Why, and what to do?

**Answer:** The gateway may have authenticated only at connect time without re-checking. **Terminate the existing VPN/ZTNA session at the PEP, revoke app tokens/JIT grants, enforce deny, and verify**.

**Q5 — Split tunnel.** A remote employee reaches SaaS directly over Internet and internal apps over VPN. Is this automatically a security flaw?

**Answer:** No. It can be valid if resource scope, endpoint controls, DNS/IPv6, local LAN, and egress policies are evaluated. Verify live paths.

**Q6 — IPv6.** VPN pushes IPv4 corporate routes, yet the laptop has a direct IPv6 route to an externally reachable IPv6 internal resource. Conclusion?

**Answer:** The security boundary may lack IPv6 policy. Check **IPv6 routing, firewalls/PEPs, and application authorization** instead of relying on IPv4 rules.

**Q7 — RADIUS Access-Accept.** VPN receives user roles from AAA, yet the firewall lets the VPN pool reach all zones. Is role-based access active?

**Answer:** Not yet. The PEP must enforce rules by role/device/resource. Check gateway ACLs, firewall group mappings, and test denied targets.

**Q8 — MDM downtime.** MDM API fails for 20 minutes. Should all unknown postures be flipped to compliant to cut tickets?

**Answer:** **No**. Use HA/telemetry, bounded cache for existing grants if appropriate, deny new sensitive privileges, and offer controlled remediation/break-glass.

**Q9 — Contractor.** A contractor needs one system for 3 days. Is a 6-month VPN profile covering the whole production subnet appropriate?

**Answer:** No. Scope permissions by **exact app/host, duration, sponsor, user identity, and device conditions**, with logging and auto-revocation.

**Q10 — Device ID.** Two VPN sessions use `192.0.2.42` at different times. Were they from the same laptop?

**Answer:** Cannot conclude that. VPN IPs are reused. Check session ID, assigned-IP history, device identity, user claims, and timestamps.

**Q11 — Browser access.** BYOD accesses web apps strictly through ZTNA. Is application authorization still needed?

**Answer:** Yes. The gateway restricts paths to the app, while the app must still verify user roles, data permissions, sessions, and actions. ZTNA does not replace in-app authorization.

**Q12 — Privileged access.** An admin uses a compliant laptop without a PAM/JIT grant and tries entering the bastion. Decision?

**Answer:** **Deny** per illustrative policy. Device compliance does not grant privilege; require admin role, strong auth, and active resource/time-scoped grant.

**Q13 — Kill switch.** A client enables kill switch, yet DNS still reaches external resolvers while the tunnel is down. Can we claim zero data leaks?

**Answer:** No. Test DNS/IPv4/IPv6 and exceptions before/during/after reconnects instead of trusting an option label.

**Q14 — Incident containment.** EDR isolates a laptop while a SaaS session remains active in another browser. Is containment complete?

**Answer:** Not necessarily. Scope all active identities/sessions and **revoke tokens, app sessions, and device credentials** as appropriate, then verify impact rather than stopping at one EDR action.

## 24. Design and acceptance checklist

- [ ] Clearly defined user and device classes: managed, BYOD, contractor, privileged, temporary, and automation.
- [ ] Cataloged resources/apps, owners, data sensitivity, and least-privilege access roles.
- [ ] Every device has a trusted-source identifier and explicit enrollment/asset record lifecycle.
- [ ] PKI/certificates cover enrollment, private-key protection, expiry, revocation, renewal, and gateway validation.
- [ ] User authentication/MFA matches risk level; clients authenticate the genuine server/gateway.
- [ ] MDM/UEM/EDR posture covers patches, OS support, encryption, firewall, agent health, risk, and `evaluated-at`.
- [ ] Never treat **UNKNOWN, STALE, or UNAVAILABLE** as compliant by default.
- [ ] Policies evaluate user + device + resource + context; PEPs enforce exact scope.
- [ ] BYOD/contractors use app-only/VDI or narrow policies; no broad default internal routes.
- [ ] Privileged access goes via bastion/PAM/JIT with strong MFA and admin device criteria.
- [ ] VPN pools/VRFs/ACLs/firewalls/identity-aware segmentation tested end-to-end.
- [ ] Split/full tunnel, DNS, IPv4/IPv6, local LAN, mobile roaming, and proxy/DoH tested properly.
- [ ] Session TTLs, reauthentication, continuous evaluation, or equivalent revocation mechanisms exist.
- [ ] Lost/compromised/revoked devices result in denying **new and existing sessions** per policy goals.
- [ ] Fallbacks during IdP/MDM/EDR/PDP/gateway outages have TTLs, scoped limits, and auditing.
- [ ] Remediation paths work without opening access to production.
- [ ] Logs span IdP, VPN, MDM, EDR, PKI, firewalls, and apps with UTC correlation IDs.
- [ ] Privacy/retention/RBAC protect device and user data; never log private keys or access tokens.
- [ ] Policy versions, change tickets, owners, exception expiries, and rollbacks are recorded.
- [ ] Full testing covers allow, deny, BYOD, non-compliance, stale posture, cert revocation, disabled users, and JIT expiry.
- [ ] Lab tests cover HA/failover, DNS/routes post-reconnect, and potential bypass paths.
- [ ] System verifies **enforcement at the PEP**, not merely decisions emitted by IdP/PDP.
- [ ] Playbooks exist for endpoint compromise, app session revocation, and safe recovery.
- [ ] Offboarding simultaneously handles user access, device certs, MDM enrollment, VPN profiles, and asset lifecycle.

## 25. References

- [NIST SP 800-46 Rev. 2 — Guide to Enterprise Telework, Remote Access, and Bring Your Own Device (BYOD) Security](https://csrc.nist.gov/pubs/sp/800/46/r2/final): managing security for remote access, personal devices, and telework environments.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): access decisions by user, device, resource, PDP/PEP, avoiding implicit network-location trust.
- [NIST SP 800-124 Rev. 2 — Guidelines for Managing the Security of Mobile Devices in the Enterprise](https://csrc.nist.gov/pubs/sp/800/124/r2/final): mobile device security management and MDM/UEM requirements.
- [NIST SP 800-77 Rev. 1 — Guide to IPsec VPNs](https://csrc.nist.gov/pubs/sp/800/77/r1/final): IPsec protocols, architecture, VPN security, and deployment.
- [NIST SP 800-113 — Guide to SSL VPNs](https://csrc.nist.gov/pubs/sp/800/113/final): SSL/TLS VPN models, gateway/client administration, and security considerations.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, identification, auditing, and system/communications protection families.
- [RFC 7296 — Internet Key Exchange Protocol Version 2 (IKEv2)](https://www.rfc-editor.org/rfc/rfc7296): IPsec VPN negotiation and authentication.
- [RFC 4301 — Security Architecture for the Internet Protocol](https://www.rfc-editor.org/rfc/rfc4301): mechanisms and policies protecting IP traffic.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS foundation for TLS-based access solutions.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): secure TLS/DTLS configuration.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): certificates and CRLs.
- [RFC 6960 — X.509 Internet PKI Online Certificate Status Protocol (OCSP)](https://www.rfc-editor.org/rfc/rfc6960): certificate status checking.
- [RFC 5176 — Dynamic Authorization Extensions to RADIUS](https://www.rfc-editor.org/rfc/rfc5176): authorization updates and session disconnect in supporting deployments.
- [RFC 9190 — EAP-TLS 1.3](https://www.rfc-editor.org/rfc/rfc9190): EAP-TLS foundation in related authentication models.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): reference for phishing-resistant authentication methods by deployment context.

**Remember:** **Remote access security does not end when the VPN connects.** A trustworthy decision verifies **the user, device identity and posture, requested resource, evidence freshness, and session state**, then enforces them at the **VPN/ZTNA gateway, firewalls, and applications**. Access must remain **minimal, time-bounded, observable, and genuinely revocable**, even when a device changes state or control services fail.
