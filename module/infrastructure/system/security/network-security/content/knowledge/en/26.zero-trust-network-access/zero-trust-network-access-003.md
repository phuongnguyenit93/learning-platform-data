# Device Posture and Device Conditions in Zero Trust Network Access

## Learning Objectives

After this lesson, you can:

1. Explain **device posture**, **device compliance**, **device trust**, **device identity**, and why these concepts are not synonymous.
2. Place device signals into the **Zero Trust Network Access (ZTNA)** model: user identity, resource, device, context, policy, decision point, and enforcement point.
3. Identify useful signals: MDM/UEM enrollment, EDR/antimalware, patches, disk encryption, screen lock, Secure Boot, firewall state, rooted/jailbroken status, certificates, hardware, and attestation.
4. Distinguish **self-asserted signals**, **signals collected from management systems**, and **cryptographically verified signals**; design mechanisms to evaluate freshness, trustworthiness, and missing data.
5. Build rules for **allow, deny, step-up authentication, limited access, remediation/quarantine, and session revocation** by application sensitivity.
6. Design policies for **managed, BYOD/unmanaged, mobile, kiosk, VDI, agentless devices**, and bounded exception groups.
7. Inspect application entry paths across **IdP, ZTNA connector/gateway, VPN, cloud firewall, DNS, IPv4/IPv6, and split-tunnel** to prevent posture bypasses.
8. Evaluate trade-offs across **privacy, availability, false positives, offline behavior, continuous checks, and resilience**, and build appropriate logging/telemetry.
9. Practice a decision model in **offline Python**, design a positive/negative test matrix, and build a runbook for handling devices that fail posture.

## 1. The problem: right user, wrong device

An employee may log in validly with SSO and MFA, yet the device they are using may:

- Not be enrolled in the device management system.
- Lack endpoint protection or have it disabled.
- Have an operating system overdue for critical vulnerability patches.
- Have an unencrypted disk or a screen lock failing policy.
- Be rooted/jailbroken or have an untrusted boot configuration.
- Not have reported health status for a long time.
- Be a personal or borrowed machine with no verified owner.
- Be quarantined due to a ransomware/phishing alert.

If the system checks only **username and password**, it may allow a risky machine to access source code, customer data, or admin consoles. If it checks only **internal IP address**, an uncontrolled device entering the corporate network or VPN may be overly trusted.

**Device posture** is the set of information describing a **device's security, management, and compliance state at a point in time**, used as an input to access decisions. In **Zero Trust Network Access**, access is not inferred automatically from network location: every session to a specific resource must be evaluated by **identity, device state, access context, and policy**.

Within the `SECURITY_NETWORK_SECURITY` module covering network segmentation, firewalls, VPN, IDS/IPS, connection authentication, DNS, and cloud infrastructure, posture bridges **endpoint security, identity, and network access control**. It complements segmentation, but **does not replace** authentication, authorization, or network enforcement.

> **Principle:** A "compliant" device does not guarantee it is malware-free; a "managed" device is not automatically permitted to access every application. Sound decisions require **trustworthy and fresh signals**, combined with identity, resource sensitivity, and access method.

### 1.1. Sample policies by resource

| Scenario | User identity | Posture | Resource | Illustrative decision |
|---|---|---|---|---|
| Employee on corporate machine | Valid SSO + MFA | Managed, healthy EDR, compliant patches | Internal portal | **ALLOW** |
| Employee on corporate machine | Valid SSO + MFA | EDR high-severity alert | Finance system | **DENY/QUARANTINE** |
| Employee on personal laptop | Valid SSO + MFA | Unmanaged/insufficient attestation | Public guidance site | **LIMITED ALLOW** if policy permits |
| Employee on personal laptop | Valid SSO + MFA | Unmanaged | Database admin console | **DENY** or via protected VDI only |
| Contractor with compliant device | Valid identity but lacks role | Source code repo | **DENY** even though posture passes |
| Admin on managed device | SSO + phishing-resistant MFA | Posture passes, but JIT grant expired | Production control plane | **DENY** |
| Employee on managed machine | Valid SSO + MFA | Telemetry too stale | Sensitive application | **INDETERMINATE → policy handling**, typically deny/limited |
| Quarantined endpoint | Valid identity | EDR isolation active | Remediation portal | **ALLOW remediation-only** |

This table shows **example policies**, not mandatory rules for every organization. Permitting unmanaged devices to access certain applications must be determined via risk assessment, data classification, and application-level protections.

## 2. Concepts that must be distinguished

| Term | Meaning | What cannot be inferred |
|---|---|---|
| **Device identity** | How the system identifies a device, e.g., managed key/credential/certificate | Does not prove the machine is healthy |
| **Managed device** | Device enrolled in MDM/UEM or management platform | Does not guarantee patches, EDR, or encryption pass |
| **Registered device** | Has a registration record linking user/device appropriately | Does not guarantee every session comes from that physical device |
| **Device posture** | Set of health/security signals at a point in time | Not an exact probability that the machine is malware-free |
| **Compliance** | Device satisfies a rule set defined by the organization | May not cover every attack class |
| **Risk score** | Numeric score or risk tier derived from signals | Not objective truth or an access permit |
| **Device certificate** | Credential proving possession of a corresponding private key when properly authenticated | Does not prove EDR/patching passes |
| **Attestation** | Verifiable evidence about specific platform states/elements | Does not verify all apps or the entire device |
| **Policy Decision Point (PDP)** | Component issuing access decisions based on policy/context | Cannot drop packets if PEP does not enforce |
| **Policy Enforcement Point (PEP)** | Gateway/agent/proxy/app enforcing allow/deny/conditional access | Cannot produce trustworthy posture signals without PIP |
| **Policy Information Point (PIP)** | Source of data/attributes supplied to the policy engine | Data quality is not high by default |
| **Continuous evaluation** | Re-evaluation on events/intervals/sessions | Does not mean every packet is verified instantaneously |
| **Remediation** | Actions fixing posture: updating, enabling encryption, checking EDR | Do not grant sensitive resources before passing |
| **Quarantine** | Restricting a device to an incident-handling zone/apps | Not proof the device is definitely compromised |

### 2.1. "Device posture" has no single universal attribute list

Organizations and vendors use different terms: compliance, device trust, endpoint risk, healthy device, device assurance, conditional access. **What a "compliant" label means depends on the check suite, signal source, and evaluation time**.

For instance, an MDM platform might mark a machine compliant because disk encryption and screen lock pass, while EDR still shows a malware alert. Conversely, EDR reporting "healthy" does not prove the OS has the latest patches or disk encryption is enabled.

When designing policies, **separate individual attributes** or use composite verdicts with explicit definitions and provenance, rather than treating one vendor-returned boolean flag as proof all risks are mitigated.

## 3. Where does device posture sit in Zero Trust architecture?

### 3.1. Components

```mermaid
flowchart LR
    U["User + device"] --> C["ZTNA client / browser"]
    C --> E["PEP: app gateway / connector"]
    I["IdP: user identity, MFA, role"] --> D["PDP: policy engine"]
    M["MDM/UEM: management + compliance"] --> D
    X["EDR: threat + sensor health"] --> D
    T["Device certificate / attestation verifier"] --> D
    R["Resource sensitivity + session context"] --> D
    D --> E
    E --> A["Protected application"]
    E -. "Deny / remediation" .-> H["Remediation portal"]
```

The flow in the diagram is logical. In real products, the IdP may evaluate conditional access before the gateway; EDR/MDM send signals via APIs or brokers; the PEP may be a cloud proxy, endpoint agent, gateway, application, or a combination of points.

### 3.2. Evaluation steps for a request

1. The user requests `finance.example.test` from their current device.
2. The IdP authenticates the **user** via an approved method (e.g., passkey/FIDO2 and MFA conditions).
3. The client/agent or login session provides a way to bind the request to a verified **device identity**.
4. The policy engine retrieves MDM, EDR, OS/patch, encryption, and relevant metadata from trusted sources.
5. Policy evaluates **user role, app classification, action, device posture, signal freshness, threat/risk events, and session conditions**.
6. The PDP returns a decision such as allow, deny, step-up, limited, or remediation; the PEP must enforce it.
7. On allow, the client opens an **authorized connection to the specific application**, without implicitly receiving routes to the entire subnet.
8. When posture changes or the grant ends, the system **re-evaluates** and performs revocation/step-up per PEP capabilities.
9. Telemetry logs policy version, signal age, decision, reason, and outcome without leaking sensitive endpoint data.

### 3.3. "Never trust, always verify" does not mean querying MDM on every packet

Calling MDM/EDR synchronously for every packet adds latency and unnecessary availability dependencies. Architectures commonly use **snapshots with TTLs**, event-driven updates, short-lived caching, policy decisions at session setup, and conditional re-evaluation.

What matters is specifying clearly:

- **When** posture is read and the decision is computed.
- **How old** data can be at most.
- **Which events** trigger re-evaluation: lost EDR heartbeat, malware alert, overdue patches, revoked enrollment, user role change.
- **Which sessions/connections** can actually be revoked; long-lived WebSocket/RDP/SSH sessions may need dedicated mechanisms.
- **How signal provider outages** are handled by risk tier.

## 4. Categorizing device posture sources

### 4.1. Device management signals

**Mobile Device Management (MDM)** or **Unified Endpoint Management (UEM)** can provide:

- Is the device enrolled, with an assigned owner and valid managed profile?
- Reported OS/version and update policy level.
- Is passcode/screen lock, disk encryption, and certain system configurations present?
- Is enrollment still active, or retired/wiped/blocked?
- When was the last MDM check-in?
- Which compliance rules pass/fail within the platform's scope?
- Is the device company-issued, BYOD, or shared/kiosk?

**Weaknesses:** MDM does not inherently provide malware detection or comprehensive integrity measurement; some signals depend on OS and admin privileges.

### 4.2. Endpoint Detection and Response (EDR)

EDR can provide:

- Is the agent installed, managed, and sending heartbeats?
- Is the sensor active or tampered/disabled?
- Are there high-severity alerts, active incidents, malware, or suspicious behaviors?
- Is the device isolated by EDR?
- Are signature/engine updates or agent versions within policy?
- Platform-computed device risk/risk disposition.

**Weaknesses:** "No alerts" **does not prove a device is clean of malware**; EDR has coverage gaps, latency, false negatives, and bypass risks. When a sensor stops reporting, never treat that silence as proof the device is healthy.

### 4.3. OS and configuration signals

Commonly evaluated attributes:

| Signal | Purpose | Limitations |
|---|---|---|
| OS version/build | Block unsupported or high-risk versions | Version may not reflect specific hotfixes |
| Patch compliance | Reduce exposure window to known vulnerabilities | "Latest" is not suitable for every deployment policy |
| Full disk encryption | Reduce data exposure if device is lost | Does not stop data theft while unlocked by an authorized/compromised user |
| Screen lock / idle lock | Reduce physical access when unattended | Does not replace MFA or session management |
| Host firewall | Reduce endpoint network exposure | A switch set to "on" does not guarantee the effective policy is right |
| Secure Boot | Helps verify signed boot chain within supported scope | Does not certify every running process |
| Root/jailbreak status | Helps detect OS protection tampering | Not an unbypassable signal |
| Endpoint agent health | Detect sensor/tamper/offline | Agent reporting "running" does not mean uncompromised |
| Local admin exposure | Reduce unnecessary privileges | May require exceptions on legitimate admin machines |
| Device age / lifecycle | Support unsupported/retired decisions | Device age is not the sole risk indicator |
| Disk health / backup state | Useful for certain resilience use cases | Not always an appropriate ZTNA condition |

### 4.4. Contextual signals distinct from posture

Some attributes help access decisions yet **are not device health**:

- User identity, roles, and MFA result.
- App sensitivity, tenant, and requested action.
- Network location, IP address, VPN status, or IP-inferred geolocation.
- Time of day and JIT windows.
- Failed login velocity, user behavioral risk.
- Session risk, impossible travel, phishing detections.
- App audience, route/method, and connection risk.

Do not lump everything into "device trust." A unified **policy context** is fine, provided the **source and meaning** of each attribute remain distinct for auditing.

## 5. Signal trustworthiness: not everything the client says is true

### 5.1. Reference trust scale

| Source tier | Example | Interpretation |
|---|---|---|
| Client self-asserted | JavaScript sending `osVersion=latest`, custom header `deviceManaged=true` | **Insufficient for sensitive access** |
| Managed client agent | Agent reporting patch/encryption/status over authenticated channel | Useful; needs tamper resistance and freshness checks |
| MDM/UEM backend | Server-side compliance of verified device enrollment | More trustworthy than client claims, still depends on agent/OS |
| EDR backend | Sensor heartbeat, active threat verdict, isolation state | Must correlate with device ID and timestamp |
| Certificate/key possession | mTLS challenge proving private key possession | Proves key, does not prove posture |
| Hardware-backed attestation | Verifiable evidence of certain hardware/boot/key properties | Stronger for specific properties; does not verify full runtime state |
| Trusted aggregation | Policy service unifying MDM/EDR/attestation into a signed decision | Only as strong as verification logic, provenance, and TTL |

**There is no "absolute trust"**: a compromised device can still present some valid certificates; MDM/EDR still depend on observation timing. Evaluate **signal provenance, anti-replay, binding, and coverage**.

### 5.2. Which device is emitting the signal?

One critical flaw is **device binding mismatch**:

```text
Session:
  user = employee-A
  agent reports device = laptop-001
  certificate presented by browser = laptop-002
  MDM lookup returns compliant for laptop-001
  token issuer binds session only to employee-A
```

If the PDP fetches compliance for `laptop-001` while the actual request comes from `laptop-002`, an allow decision can be wrong. Bind:

1. **Session** → device identity in the authentication method.
2. **Device identity** → MDM/EDR record and owner.
3. **Device key/certificate** → possession proof when supported by architecture.
4. **Policy decision** → exact session/resource/PEP and lifetime.
5. **Re-evaluation** → exact device when tokens refresh or sessions continue.

Never take a client-supplied hostname or serial number as sufficient evidence for sensitive resources; they can be altered or spoofed.

### 5.3. Signed signals still require time and audience checks

A signed posture assertion can be **replayed** if the verifier fails to check:

- Issuer/trust anchor of the assertion emitter.
- Audience/resource for which the assertion was issued.
- Expiry, not-before, timestamp, and maximum-age.
- Device/session binding.
- Nonce/challenge when required by the attestation mechanism.
- Signature and key rotation.
- Issuer's authority to issue that specific claim type.

A valid assertion saying **"machine compliant at 09:00"** does not prove the machine is compliant at 15:00.

## 6. Device identity: enrollment, certificates, and key protection

### 6.1. What does enrollment mean?

A typical device onboarding flow includes:

1. Determining device type and ownership (company-owned, BYOD, shared).
2. User/admin verifying permission to enroll the device.
3. MDM/UEM creating a management record and corresponding policies.
4. Issuing a device credential/certificate or setting up a trusted agent per platform.
5. Performing initial agent/OS health checks.
6. Placing the device into a compliance group; not automatically granting sensitive app access.
7. Tracking lifecycle: active, suspended, lost, retired, re-enrolled, wiped.

**Enrollment is the initialization of trust, not a permanent certificate.** A device enrolled months ago that has stopped checking in must be evaluated differently from a freshly verified device.

### 6.2. Device certificates and mutual TLS

An mTLS model helps prove the client holds the **private key** matching an issued certificate:

```mermaid
sequenceDiagram
    participant D as Managed device
    participant G as ZTNA gateway / IdP
    participant M as MDM/PKI verifier
    D->>G: Connect + client certificate / proof-of-possession
    G->>M: Validate chain, device identity and status
    M-->>G: Verified device binding + enrollment state
    G->>G: Combine user auth + fresh posture + app policy
    G-->>D: Scoped access or deny
```

**A valid certificate does not prove the device is malware-free.** Concluding that patches/EDR/encryption pass requires posture signals and (where required) verifiable attestation.

### 6.3. TPM, Secure Enclave, and hardware-backed keys

Hardware key protection like **TPM/Secure Enclave** helps protect private keys from export in certain designs and supports **key attestation or platform attestation**.

Distinguish:

- **Hardware-backed key**: private key generated/stored in hardware per platform capabilities.
- **Proof of possession**: endpoint proves it can use the key without exporting the private key.
- **Attestation**: verifier receives evidence of key/platform/boot properties with a trust chain/challenge.
- **Device posture**: still requires evaluation results from OS, EDR, patches, management, and other signals.

Do not infer "TPM present" equals "Secure Boot enabled," "EDR running," or "kernel uncompromised."

### 6.4. Certificate lifecycle

- Issue credentials only to devices with proper ownership/identity.
- Scope issuer, EKU/SAN/claims, and purpose by design.
- Never share one device certificate across multiple machines.
- Protect private keys from export/mounting/logging wherever possible.
- Maintain rotation/expiry/revocation and procedures for lost or sold devices.
- Check CRL/OCSP/status or corresponding PKI revocation mechanisms.
- Do not block all remediation traffic when a certificate needs renewal.
- Test a device with a valid certificate but failing posture: it must be **denied** sensitive apps.

## 7. Attestation: strong evidence with a bounded scope

### 7.1. Attestation differs from a heartbeat

An agent can send a heartbeat saying "I am running." Attestation can rely on **nonce/challenge, signed measurements, key binding, and verified boot/platform state** to raise confidence in certain claims.

Conceptual example:

```text
Verifier sends random challenge -> endpoint/TPM produces evidence.
Verifier checks signature/challenge, trust root, measurement policy.
Result: verified claim about specific device/key properties.
PDP combines that claim with MDM, EDR, user, and app risk.
```

Depending on OS/hardware and solution, scope varies widely. Do not assume every BYOD/mobile/VDI device can provide remote attestation identical to a corporate machine with a TPM.

### 7.2. Why attestation cannot replace all of EDR

Boot-chain attestation can show that boot components match a measurement policy, but **post-boot malware** or application risks may go undetected. EDR adds behavioral telemetry, while MDM manages policy and lifecycle.

To build strong posture:

- Know **which exact properties attestation proves**.
- Verify verifier trust anchor, nonce freshness, and measurement baseline/version.
- Check whether devices actually support the hardware and secure configuration.
- Decide which apps require attestation and which can use compensating controls.
- Handle unsupported devices with limited access/VDI instead of silently skipping checks.

## 8. MDM/UEM compliance: governance and enforcement

### 8.1. An illustrative baseline

```yaml
# PSEUDOCODE: this is not a policy that runs directly on an MDM.
profile: corporate-laptop-baseline-v1
required:
  enrolled_in_approved_uem: true
  device_assignment: known_active_owner
  os_support_status: supported
  security_updates_within_policy: true
  full_disk_encryption: enabled
  idle_screen_lock: configured
  local_firewall: managed
  secure_boot_if_supported: enabled
  endpoint_protection: healthy
  no_high_severity_unresolved_incident: true
freshness:
  uem_last_checkin_max_minutes: 240
  edr_last_heartbeat_max_minutes: 20
outcomes:
  compliant_and_fresh: eligible_for_app_policy
  stale_or_unknown: evaluate_by_resource_risk
  high_severity_active_incident: quarantine_for_sensitive_apps
```

All thresholds (20 minutes, 240 minutes) are illustrative only. Real thresholds depend on signal collection capabilities, connectivity patterns, MDM/EDR latency, app risk, VPN/offline mobility, and SLOs.

### 8.2. Compliance by device group

| Group | Viable baseline | Considerations |
|---|---|---|
| Corporate laptop | MDM + EDR + encryption + patches + device cert | Multiple signal sources, full admin control |
| Corporate smartphone | Mobile MDM posture + screen lock + OS + app protection | OS restricts agents; policy differs from laptops |
| BYOD phone | App-level protection or consented device registration | Privacy, limited management, personal data |
| BYOD laptop | Browser-isolated/VDI or minimum requirements | Avoid demanding excessive admin rights |
| Kiosk/shared device | Dedicated enrollment + restricted apps + physical controls | Avoid long-lived user identity binding if shared |
| VDI/remote desktop | Posture of both VDI host/session and client endpoint | Two-sided trust chain, screenshot/clipboard/data movement |
| OT/IoT/legacy | Segmentation + broker + protocol restrictions | Cannot install standard EDR/MDM |
| Contractor device | Risk-limited apps + strong identity + contractual controls | Not company-managed by default |

**A blanket policy "must run Vendor X's EDR" cannot be applied automatically to every device.** Tailor profiles to platform and resource sensitivity; provide safe alternative access paths for legitimate incompatible cases.

### 8.3. Prevent administrative glitches from creating "non-compliant forever"

A device may fall out of MDM sync due to:

- Network loss or captive portals.
- Tenant/identity certificate sync errors.
- Outdated agent after an OS upgrade.
- Newly enrolled machine still completing setup.
- Endpoint reassigned to a new owner.
- Service provider outage, API rate limits, or delayed events.
- Clock drift affecting token/certificate validation.

Organizations should provide **remediation UX**: display which conditions failed, auto-remediate simple errors when possible, support IT helpdesk workflows, and provide safe fallback access for essential work.

## 9. EDR posture: detecting dynamic risk

### 9.1. Distinguishing states

| EDR state | Interpretation | Reference decision |
|---|---|---|
| Healthy sensor + no active high-risk alert | Certain health conditions met at collection time | Eligible, still subject to user/app |
| Healthy sensor + active low-risk advisory | Advisory needs handling | May allow low-sensitivity apps, step-up/monitor |
| Active high-severity incident | Significant compromise risk | Deny sensitive apps, incident workflow |
| Device isolated by EDR | Under containment | Remediation-only, no broad internal tunnel |
| Sensor disabled/tampered | Insufficient confidence to conclude safe | Deny/limited depending on resource risk |
| No heartbeat/stale | Missing fresh signal | UNKNOWN; do not treat as healthy |
| Product outage/telemetry unavailable | Endpoint state undetermined | Apply app-specific degraded-mode policy |
| Device not enrolled | No EDR verification source | Unmanaged/unknown treatment |

A device may report "healthy" in MDM while reporting "high risk" in EDR. Policy must define **signal conflict resolution**: for sensitive apps, severe compromise states should normally take deny precedence over an MDM compliant label.

### 9.2. EDR isolation can sever the recovery path

If an agent isolates a host, the device might lose reachability to MDM/EDR cloud or the remediation portal depending on policy. Design a controlled **management/recovery allowlist** rather than reopening full application access.

Specifically avoid:

- Letting an isolated device connect to a full-network VPN to update the agent.
- Uninstalling EDR "to make the network work again."
- Manually marking a machine "healthy" without a ticket/expiry.
- Letting shared admin accounts grant overrides without audit.

## 10. OS version, patching, and vulnerability risk

### 10.1. "Latest" is not a precise enough policy

A rule like "OS must be the latest" creates operational pain due to rollout rings, vendor backports, enterprise LTS releases, and app dependencies. Instead define:

- Supported OS/channels per endpoint team.
- Minimum patch levels/deadlines by severity and exposure.
- Which critical vulnerabilities must be remediated before accessing sensitive apps.
- Device/app exemptions with time limits.
- How versions, patch IDs, or vulnerability management verdicts are reconciled.
- Whether post-reboot update signals have been received.

An older OS version receiving vendor support/backports may pass policy; a "newer" version missing a critical patch may still fail.

### 10.2. Vulnerabilities and exploitability

Do not use **raw CVE counts** as the sole metric. One actively exploited critical vulnerability on an exposed component can outweigh many low-severity advisories.

Posture policies can factor in:

- Severity and evidence of active exploitation.
- Relevance to the active OS, browser, VPN, EDR, or agent.
- Exposure duration and remediation availability.
- Which app/data risk tier the endpoint accesses.
- Whether trustworthy compensating controls exist.
- Threat intel/EDR signals from up-to-date sources.

**Never treat a risk score as a permanent pass:** vulnerability posture changes over time, and risk models need periodic review.

## 11. Disk encryption, screen lock, Secure Boot, and host firewall

### 11.1. Full-disk encryption

Disk encryption helps protect **data at rest when a device is powered off or lost** under appropriate conditions. Policy should check:

- Encryption is enabled and actually complete, not merely "requested."
- Recovery keys are stored in an appropriately managed location.
- The OS uses baseline-approved algorithms/modes.
- Device ownership and key escrow/auditing are controlled.
- Encryption status is freshly verified rather than read from an old cache.

**Disk encryption does not stop malware from reading files once the user is logged in and the volume is unlocked**; do not equate it with endpoint integrity.

### 11.2. Screen lock and inactivity timeout

Screen lock requirements help prevent unauthorized physical access. Define thresholds by usage form factor: laptop, mobile, kiosk, shared device.

An unlocked device during an active session does not mean it is compromised, yet a device lacking a passcode or lock may be ineligible for sensitive data. Even when screen lock passes, session/app authorization and phishing-resistant MFA remain required.

### 11.3. Secure Boot and platform

Secure Boot helps protect part of the boot chain per OS/firmware mechanisms, but does not certify all currently running software is trustworthy. If enforced, require **verified state** and appropriate exceptions for hardware without support.

### 11.4. Host firewall

Checking "firewall enabled" is only step one. Verify:

- Inbound/outbound policies applied across network profiles.
- Has the host firewall/agent been tampered with?
- Are debug/admin ports or overly broad exceptions open?
- Do VPN/ZTNA clients and EDR have their required rules?
- Are both IPv4 and IPv6 covered?
- Does effective policy remain consistent after OS updates/reboots?

Do not turn a single boolean toggle into proof that all traffic is controlled.

## 12. Freshness, TTL, caching, and UNKNOWN state

### 12.1. A verdict is valid only at evaluation time

Suppose:

```text
09:00   EDR reports healthy.
09:10   MDM reports disk encrypted.
09:15   ZTNA permits finance session.
10:05   EDR detects high-severity incident.
10:06   Endpoint is isolated; ZTNA has not received the update yet.
13:00   User still holds a long-lived application session.
```

If policy only checked at 09:15 without re-evaluation or incident signals, the session can survive despite changed posture.

Design needs **signal age/TTL and event-driven re-evaluation**. No single TTL is "right for every device": finance/production admin apps typically need tighter freshness than low-sensitivity internal news pages.

### 12.2. State concepts

| State | Meaning | Guidance |
|---|---|---|
| **PASS / COMPLIANT** | Signals met baseline at evaluation time | Still check user/app authorization |
| **FAIL / NON-COMPLIANT** | Conditions failed with evidence | Deny/limited/remediate by risk |
| **UNKNOWN** | Missing signals, provider error, or unverified | Never implicitly treat as PASS |
| **STALE** | Signals once existed but exceeded policy age | Recheck; handle by risk |
| **CONFLICT** | MDM/EDR/attestation disagree | Prefer safe precedence rule, investigate source |
| **EXEMPT** | Approved exception with scope and expiry | Does not cover unrelated risks |
| **QUARANTINED** | Access restricted due to incident/state | Allow specific remediation path |
| **RETIRED / REVOKED** | Device no longer trusted or revoked | Deny protected resources |

**UNKNOWN is not diagnostically identical to FAIL**, even though sensitive apps may handle UNKNOWN by denying access. Distinguishing them helps IT resolve outages without handing out careless exceptions.

### 12.3. Caches are only valid when properly bound

A cached posture decision should bind at minimum to:

- Verified device identity.
- User/session identity or appropriate context.
- Resource/app/action.
- Policy version/decision revision.
- Signal timestamps and expiry.
- Device/tenant/organization identity.
- Revocation markers or event subscriptions where supported.

Never reuse "device compliant=true" from another user or device, and never extend a permit from a low-risk app to a sensitive admin app.

### 12.4. Conditional grace periods

For low-sensitivity services, an organization may grant a short **grace period** during a temporary MDM outage if the device has verified enrollment, recent last-known-good status, and no active critical incident.

For production admin, cryptographic keys, or sensitive data, policy may **deny when fresh posture is missing**, relying on approved break-glass via bastion/VDI if business continuity demands it.

A valid grace period needs a **TTL, owner, restrictive conditions, audit, and explicit resource scope**—not "temporarily enable allow-all for every device."

## 13. Access conditions: more than just ALLOW and DENY buttons

### 13.1. Multi-level access decisions

| Decision | Meaning | Appropriate case |
|---|---|---|
| **ALLOW** | Permit session to the evaluated app/privileges | User, device, and policy pass |
| **DENY** | Refuse resource access | Revoked device, critical EDR alert, missing user role |
| **STEP_UP** | Require stronger authentication or extra check | Stale MFA, elevated session risk |
| **LIMITED** | Permit only a reduced set of apps/tasks | BYOD accessing low-sensitivity content |
| **REMEDIATION_ONLY** | Allow only approved update/MDM/EDR/helpdesk paths | Missing patch, broken agent, or quarantined device |
| **ISOLATE** | Request device/session isolation per incident process | High-confidence threat, suspected compromise |
| **RECHECK** | Wait for or request fresh signal collection | Stale/unknown device state |
| **REVIEW** | Requires authorized decision for exception | Legacy device/business-critical system |

A ZTNA product may natively implement only "allow/deny"; the remaining outcomes must be built using **complementary workflows** such as redirecting to a remediation portal, IdP step-up, VDI, ticketing/approvals, or session-limiting policies.

### 13.2. Conditions are intentional AND/OR expressions

A request to a sensitive admin system may require:

```text
User:
  authenticated = true
  role includes "prod-operator"
  phishing-resistant MFA = satisfied
  JIT approval = valid

Device:
  registered = true
  binding verified = true
  MDM compliance = pass and recent
  EDR active + no unresolved high-risk incident
  disk encryption = enabled
  OS patch baseline = pass

Context:
  resource = production-admin
  access path = approved ZTNA PEP
  allowed time window = true
  session risk = acceptable

Decision:
  ALLOW only when all mandatory conditions hold.
  Otherwise DENY / remediation / controlled break-glass.
```

**Having EDR does not compensate for a user lacking production rights**, and **having MFA does not compensate for an EDR-isolated device** if policy marks those conditions mandatory.

### 13.3. A "risk score" must not mask mandatory gates

A device with a good aggregate score yet **EDR reporting active ransomware** must not be allowed just because its average score remains high. Use a tiered model:

1. **Hard gates:** revoked device, active critical incident, untrusted identity, expired certificate, missing required MFA.
2. **Eligibility:** managed/enrolled, patch/encryption/EDR baseline, and freshness.
3. **Risk-adaptive:** step-up, limited access, or increased logging for lower-certainty signals.
4. **Resource authorization:** user role, app sensitivity, action/tenant, and time-bound grant.

If using scores, document calculation methods, data quality, false positives, and how results are explained to users/auditors.

## 14. Different apps need different posture levels

### 14.1. Resource tiers

| Resource tier | Examples | Illustrative device conditions |
|---|---|---|
| **Public** | Unauthenticated documentation pages | Managed device not necessarily required |
| **Low sensitivity** | Internal news portal | User auth, basic device posture or browser isolation |
| **Medium sensitivity** | Standard CRM | Verified enrollment/compliance, MFA, EDR, or compensating controls |
| **High sensitivity** | Finance, HR, source code, secrets | Managed + fresh EDR/patch/encryption + strong MFA |
| **Privileged admin** | Production cloud console, VPN policy, IAM | Strong identity + verified device + JIT/PAM + short session |
| **Regulated data** | Healthcare/personal or critical financial data | Data classification, audit, DLP, managed device or VDI |
| **Remediation** | MDM/EDR/OS update/helpdesk | Separate path for non-compliant devices |
| **Emergency continuity** | Emergency operations apps | Break-glass with owner/recording/scope/time limit |

These are **example tiers**, not a single mandatory standard across industries. Respect organizational legal, privacy, contractual, and operational risk requirements.

### 14.2. Device posture must be evaluated at the resource boundary

A device allowed into the **internal wiki** is not implicitly allowed into the **production SSH bastion**. If the gateway checks posture only at IdP login and then grants broad network routes, the user can leverage a valid session to enter other unverified systems.

Proper model:

```text
(device + user + app + action + time + risk)
                   |
                   v
              policy decision
                   |
                   v
             scoped app access
```

With network-level ZTNA, "app" may be an FQDN/port/protocol/connector; with a web gateway, it can reach down to HTTP route/action. **An L4 network connector does not control per-record read rights**; application authorization remains mandatory.

### 14.3. Example outcomes for the same device

Suppose a laptop has healthy MDM and healthy EDR, but **disk encryption is not yet enabled**:

- Public docs: allow.
- Internal wiki: may allow per risk policy.
- CRM: limited or remediation required.
- Finance data export: deny.
- Production admin: deny.

This is not contradictory. **Posture requirements must match resource risk** and provide clear remediation guidance to users.

## 15. Access sessions and continuous posture evaluation

### 15.1. Lifetime of a decision

A PDP may issue decisions for:

- An authentication event.
- A short-TTL app session or access token.
- A TCP/WebSocket/gRPC tunnel.
- A port- or resource-level authorization grant.
- A group of applications if policy allows.

Answer **exactly which grants expire or get revoked** when posture changes. Never infer "PDP saw a malware alert" means **all open TLS connections terminated immediately**.

### 15.2. Re-evaluation triggers

| Trigger | Example | Action |
|---|---|---|
| New app access | User opens finance | Recheck policy with app sensitivity |
| Session refresh | Token/ZTNA grant nearing expiry | Re-evaluate posture/role/risk |
| MDM non-compliant event | Encryption disabled | Restrict apps requiring encryption |
| EDR high-severity alert | Suspected credential theft | Revoke/high-priority isolate |
| EDR heartbeat missing | Sensor offline past TTL | Unknown → limited/deny |
| Device unenrolled/retired | Admin retires device | Deny protected resources |
| Certificate revoked | Device identity untrusted | Reject new auth; terminate sessions per PEP |
| User role removed | Employee changes teams | Re-evaluate entitlements |
| MFA assurance downgrade | Switched from passkey to weaker policy method | Step-up or deny |
| App sensitivity raised | Wiki now holds confidential exports | Re-evaluate future sessions and active grants |
| Network/IP change | Wi-Fi to cellular/VPN | Recheck context and anti-hijack as appropriate |
| Threat intelligence event | High-risk endpoint | Escalate appropriate containment |

### 15.3. Revocation must be measured by behavior, not just policy updates

Example: an admin initiates incident containment at 13:00. To prove enforcement:

1. Policy/MDM/EDR recorded the high-risk state.
2. PDP received the event and decided deny.
3. PEP received the policy update or grant/session revocation.
4. **New connections** to the app are denied.
5. **Active sessions** (SSH, RDP, web, tunnels) are terminated/quarantined per goal and product capabilities.
6. Logs show identity, session ID, policy, decision, and enforcement outcome.
7. Sensitive applications reject API operations from old credentials where required.

Revocation latency (signal→PDP→PEP→session closed) is a **measurable security SLO/SLA**, not merely the word "continuous" in documentation.

### 15.4. Preventing flapping

A machine oscillating between compliant and non-compliant due to flaky MDM signals can repeatedly drop sessions. Mitigations:

- Debounce/hysteresis for **non-critical, low-confidence signals**.
- Controlled grace periods for low-risk apps.
- Explicit retry and stale-data states.
- Overrides with approver/TTL for verified sensor bugs.
- **Never delay containment** on high-confidence critical threats.

Policies must distinguish **signal confidence** from **resource impact**, avoiding one blanket buffer for every incident type.

## 16. Managed, BYOD, and unmanaged devices

### 16.1. Why one policy does not fit all devices

Corporate laptops typically have MDM, EDR, device certificates, and enforced patching/encryption. BYOD may offer only a limited set of signals to respect privacy; partner machines sit outside your MDM tenant; smartphones have different OS security models than laptops.

Do not demand personal users share their **entire app inventory, GPS coordinates, or browsing history** just to open an internal wiki page if less intrusive signals satisfy the security goal.

### 16.2. Access paths

| Group | Preferred access path | Scope |
|---|---|---|
| Managed + fresh compliant | ZTNA agent or browser with verified device context | Apps permitted by user/app policy |
| Managed + stale | Recheck; possibly limited if low-risk app | Do not automatically open admin/finance |
| Managed + active EDR incident | Quarantine/remediation path | No sensitive apps |
| Accepted BYOD | Browser isolation, app-protection, managed browser, or VDI | Approved apps/data |
| Unmanaged without trusted signals | Public resources or limited portal | No production/secrets |
| Contractor-controlled device | Federation + trusted posture assertion + ZTNA | Access per contract/role/time |
| Shared kiosk | Session isolation, physical controls, dedicated management | Required kiosk apps only |
| Legacy/OT device | Broker/jump host, strict segmentation, compensating controls | No full network access |
| Emergency break-glass | Special managed bastion/VDI + approval/audit | Narrow time and resource scope |

**No single rule claims BYOD is always safe or must always be denied.** Decisions depend on data, contracts, privacy, and technical capabilities.

### 16.3. Browser-only ZTNA and posture limits

A pure browser web app cannot always obtain posture as strong as a native agent. `User-Agent` strings or JavaScript local storage **can be spoofed or altered** and are insufficient to certify baseline compliance.

If an app needs strong posture, consider:

- Device-bound certificate/credential verified by IdP/PEP.
- Managed browser with appropriate trust assertions.
- Native ZTNA/MDM integration.
- VDI/browser isolation to avoid transferring raw data to unmanaged endpoints.
- Clipboard, file download/upload, print/screen capture controls where data protection requires and platforms support.

Even though VDI limits data transfer to endpoints, **users can still view/photograph screens** in ways hard to prevent completely; never promise absolute security.

## 17. Mobile devices, kiosks, VDI, and agentless devices

### 17.1. Mobile posture

Available signals typically include: OS security patch level, passcode, enrollment, root/jailbreak detection, app protection state, and hardware-backed keys where supported. Mobile OSes restrict agent privileges and have dedicated APIs; never copy desktop EDR policies blindly to iOS/Android.

Prefer **platform attestation and managed app policies** where available, with dedicated tests for rooted/jailbroken devices, unsupported OSes, revoked MDM profiles, and cached tokens.

### 17.2. Shared kiosks

A kiosk may be used by multiple people, so avoid long-lived user sessions or treating a device certificate as user identity. Require:

- Dedicated SA/device enrollment and kiosk-only apps.
- User sign-in/out or session timeouts, isolating data across users.
- No OS/cloud administration from kiosks.
- Physical tamper protection and USB/port controls as appropriate.
- Auditing by both device and user/session, never conflating the two identities.

### 17.3. Virtual Desktop Infrastructure (VDI)

When a user logs into VDI from a personal laptop and accesses production from VDI:

- The **VDI** instance may be the actual endpoint opening connections to the app.
- The **BYOD client** remains a risk vector for credential phishing, session hijacking, keylogging, or screen capture.
- Policies should evaluate **VDI health + user/session/client controls** based on app risk, rather than trusting a single VDI compliant flag.
- Check clipboard, drive mapping, download, screen capture controls, and session recording per privacy policy.
- Never grant production network routes to the personal laptop merely because the user has a VDI session.

### 17.4. OT/IoT/legacy/headless

Some devices cannot run laptop-style EDR/MDM. Alternatives include:

- Device inventory and certificate authentication at gateways.
- Network segmentation/VRF/firewall allowlists.
- Brokers/proxies with protocol validation.
- Managed jump hosts with session recording.
- Asset owners, firmware lifecycles, and vulnerability management.
- Physical security, anomaly monitoring, and fixed-function operation.
- Restricting management and blocking direct paths to cloud admin.

**Never use an unlimited "exception=true" label** to bypass all posture controls. Access must remain bounded by resource, protocol, lifetime, and vetted compensating controls.

## 18. Traditional VPN vs. posture-aware ZTNA

### 18.1. Why "already on VPN" is not enough

A traditional VPN can grant **IP routes to multiple subnets** after user authentication. If an infected machine joins the VPN, it can try reaching any resource allowed by routes and firewalls.

ZTNA targets **per-application access** and contextual policy, including device posture. However, a vendor calling a product "ZTNA" **does not guarantee** per-app segmentation or posture enforcement is enabled by default; inspect actual PEP configurations.

### 18.2. Comparison

| Aspect | Full-tunnel/broad-network VPN | Intended per-app ZTNA |
|---|---|---|
| Initial decision | Typically at tunnel setup | Per app/resource/session |
| Network reachability | Can expose many IPs/subnets | Only approved apps/services |
| Device posture | NAC/posture plugins possible depending on solution | Typically integrated conditional posture; still requires configuration |
| User authorization | May require combining firewalls/ACLs | IdP + gateway/app policy |
| Re-evaluation | Depends on VPN/session/agent | Similar; real capability must be verified |
| BYOD | Broad VPN routes can be risky | Limited/browser/VDI/agent patterns |
| Bypass risk | Split tunnel, alternate VPN, flat network | Direct app IP, unprotected ingress, stale grants |
| Admin access | Needs supplemental PAM/bastion/segmentation | Still needs PAM/JIT and application auth |
| Availability | VPN concentrators and network controls | PDP/PEP/connectors/IdP/MDM/EDR dependencies |

**Zero Trust is an architectural principle, not a product name.** A VPN with strong posture validation and solid microsegmentation can meet many goals, while a loosely configured ZTNA still leaves gaps.

### 18.3. Tracing each flow

```text
User device
  -> network path / DNS
  -> ZTNA PEP / edge
  -> private connector
  -> application listener
  -> business authorization
```

Ask: **Is there any alternate path that bypasses the PEP and hits the same listener?** Examples: old public LoadBalancer, port-forward, network peering, IPv6 listener, broad VPN route, alternate DNS alias, or an application gateway missing conditional access.

## 19. Network bypasses and how to test them

### 19.1. Typical bypasses

| Bypass | Why posture ceases to be enforced | Control |
|---|---|---|
| Direct IP to backend | Client avoids ZTNA gateway | Cloud/host firewall, private-only backend |
| Old public alias/vhost | Another FQDN routes to the same app | Ingress inventory + default deny |
| Public IPv6 | PEP/firewall designed for IPv4 only | Dual-stack policy |
| VPN route to management VLAN | VPN grants broad network instead of per-app access | Segmentation/ZTNA/PAM |
| Alternate reverse proxy | Proxy lacks posture integration | Single standard ingress or PEP parity |
| Exposed SSH/RDP | L4 protocol outside HTTP gateway | Per-protocol controls + private bastion |
| Long-lived session | Grant from old posture persists | Re-evaluation/session kill |
| Spoofed trusted header | App trusts client-sent `deviceCompliant:true` | Signed/trusted context + strip headers |
| Reused device token | Token not properly bound to device/session | Audience/expiry/binding, proof of possession |
| MDM enrollment bypass | Fake client claims or stale records | Verify source, freshness, signed device identity |
| Cross-tenant device ID collision | Duplicate ID looks up wrong tenant | Bind tenant, issuer, device ID |
| Split tunnel/secondary NIC | Traffic leaves over uncontrolled path | Route/access path inventory, PEP coverage |
| Agent disabled yet VPN stays alive | Device health not re-evaluated | Critical events → revoke + test |
| Private link/peering | Partner has private route into app | Per-source network segmentation |
| SaaS direct origin | Public origin accepts non-proxy access | SaaS conditional access and direct-origin restrictions |

**Not every bypass is a ZTNA vendor bug**; many stem from **an app/route having a second entry path not governed by policy**.

### 19.2. IPv6 and UDP/QUIC

- If an app supports IPv6 while the PEP only protects IPv4, deny or integrate an equivalent IPv6 path.
- HTTP/3 runs over QUIC/UDP; a proxy controlling TCP/443 does not automatically cover every UDP/443 path.
- DNS A/AAAA and split-horizon resolution can lead clients to pick different endpoints.
- If blocking UDP/443 to force fallback, verify service availability and real protocol policies.
- Host firewalls and cloud SGs must include all active address families and protocols; do not treat "locking HTTPS" as blocking every protocol.

### 19.3. Testing authorized entry paths

In staging:

1. Positive test: user + managed compliant device through the proper PEP to an approved app.
2. Negative test: identical user with an **unmanaged/stale/high-risk** device to the same app.
3. Negative test: compliant device yet **user lacks role**.
4. Negative test to **backend IP/alternate FQDN** when authorized to test that path.
5. Check direct Internet/guest/VPN/IPv6 source zones per topology.
6. Check whether sessions opened before an EDR alert get revoked.
7. Collect PEP logs, firewall/flow logs, and app access logs; never conclude solely from a timeout.

Never scan infrastructure you do not own; negative tests must target approved lab/staging endpoints only.

## 20. Continuous decisions and state synchronization across systems

### 20.1. Auditable posture data model

A real system may use a logical record like:

```json
{
  "device_id": "dev-lab-017",
  "tenant_id": "example-org",
  "management_state": "managed",
  "device_binding_verified": true,
  "mdm": {
    "compliant": true,
    "reported_at": "2026-11-28T04:00:00Z"
  },
  "edr": {
    "sensor_healthy": true,
    "active_high_risk_incident": false,
    "reported_at": "2026-11-28T04:03:00Z"
  },
  "disk_encrypted": true,
  "patch_baseline": "pass",
  "attestation": {
    "status": "verified",
    "scope": ["hardware_backed_key"],
    "reported_at": "2026-11-28T04:02:00Z"
  },
  "verdict": "eligible_for_policy_check"
}
```

**This is an illustrative schema, not a standard MDM/ZTNA/EDR API.** `eligible_for_policy_check` is intentionally distinct from `ALLOW`: user/resource/session authorization is still required.

### 20.2. What data must be proven?

- Is `device_id` authenticated and bound to the matching tenant/credential?
- Was `management_state` supplied by the management platform or self-filled by the client?
- Is `reported_at` when the sensor collected the signal or when the aggregator ingested the record?
- Which exact properties does the attestation status prove?
- Is the EDR verdict updated after the most recent high-severity event?
- Could out-of-order messages let an old "healthy" report overwrite a newer "quarantined" state?
- Does policy check signal age per resource?
- Are any users/roles allowed to override, and do overrides expire?
- Which decision version is the PEP enforcing?

### 20.3. Preventing race conditions and out-of-order data

Example:

```text
13:00 EDR high-risk incident → QUARANTINE
13:01 MDM check-in success → COMPLIANT
13:02 Old EDR healthy event from 12:50 arrives late at aggregator
```

If the system overwrites the overall verdict with the **last-received event**, the incident could be ignored. Use:

- Event timestamps and source sequence/version numbers when available.
- Signal-specific state rather than one blanket flag overwriting everything.
- Decision policies giving precedence to critical active incidents until verified resolution.
- Watermarks/max-age and out-of-order event handling rules.
- Audited event timelines for post-incident analysis.

Never assume network delivery order matches the order events occurred on the device.

## 21. Remediation UX and safe recovery paths

### 21.1. Users need to know what to fix

A deny page reading only "Device posture failed" rarely helps users self-remediate. Good UX includes:

- Which device is affected, using a managed name without exposing unnecessary private data.
- Which condition failed: OS update needed, encryption off, EDR offline, stale MDM check-in, etc.
- Error code and request/correlation ID for the helpdesk.
- Platform-specific self-remediation steps.
- Where to contact IT/owners and how to report false positives.
- Retry/recheck window and expected refresh time.
- Notice that **successful login does not equate to passing posture**.

Do not expose sensitive security detection details/IOCs to users; provide safe messaging and route tickets to the SOC.

### 21.2. Remediation-only access

Non-compliant devices may need to reach:

- MDM enrollment/check-in services.
- EDR cloud/agent updates and trusted package repositories.
- OS update/certificate renewal endpoints.
- Helpdesk portal and approved remote support tools.
- IdP for authentication and notifications.
- DNS/time services and essential CA services.

However, **they do not need full VPN, production databases, or cloud admin consoles** just to apply patches. Configure PEP/host firewalls with appropriate **destination allowlists, protocols, and identities**.

### 21.3. Avoiding user lockout loops

A device missing a certificate must reach PKI to renew it, yet policy requires a valid certificate to access any endpoint—a **bootstrap deadlock**.

Prevention:

1. Separate public/bootstrap/remediation identity from sensitive app authorization.
2. Protect enrollment/recovery paths with user proofing/approval and narrow privileges.
3. Never let credential renewal paths immediately grant full application access.
4. Plan for partial IdP/MDM/EDR/PKI outages.
5. Test new devices, expired device certificates, and revoked enrollments.

## 22. Privacy, personal data, and proportionality

### 22.1. Device posture is not a license for unlimited surveillance

Some signals contain sensitive user or device data: app inventories, location, browsing history, tool-level health signals, serial numbers, personal attributes. BYOD users especially need to know **what is collected, why, and who can view it**.

Principles:

- **Data minimization**: collect only state needed for decisions; prefer boolean/derived compliance when suitable.
- **Purpose limitation**: do not repurpose posture telemetry to measure productivity or unrelated activity.
- **Transparency**: clearly disclose collected data types, policies, and lifecycles.
- **Access control**: security teams see only what they need; helpdesk may see a different subset.
- **Retention**: store for legal/investigative windows, not indefinitely.
- **Pseudonymization**: use managed/hashed device IDs in aggregate reporting.
- **Accuracy/challenge**: provide a channel to fix incorrect states and resolve false positives.
- **BYOD options**: browser isolation/VDI or lower-collection access paths.

### 22.2. Audits must not become secret stores

Never log raw:

- Device private keys/certificate private keys.
- Bearer access tokens/refresh tokens, session cookies.
- MDM enrollment secrets, EDR API tokens.
- Full file paths/lists containing unrelated personal data.
- Full process/app inventories in broadly readable logs.

Logs may record **policy ID, outcome, signal categories, timestamps, managed device IDs, and correlation IDs** under proper access controls.

### 22.3. Do not treat IP location as posture

IP-based geolocation can be skewed by VPNs, carrier NAT, roaming, proxies, and inaccurate databases. It is **risk context**, not evidence of a healthy device or the user's exact physical location.

Do not block all traveling employees simply because their IP changes unless policy requires it; use step-up/recheck commensurate with app sensitivity.

## 23. Threat modeling: where can posture signals be fooled?

| Threat | How it happens architecturally | Primary defense |
|---|---|---|
| **Self-asserted compliance** | Client sends `compliant=true` flag | Server-side trusted PIP, device binding |
| **Stale verdict** | Old healthy event used past TTL | Freshness checks, re-evaluation |
| **Token replay** | Bearer decision/token copied | Audience/TTL/device binding and session controls |
| **Key theft/export** | Device credential moved to another machine | Hardware-backed keys, proof-of-possession |
| **MDM record mismatch** | Posture looked up for device A, used for device B session | Verified enrollment/credential correlation |
| **EDR tampering** | Sensor stops reporting yet machine stays healthy | Missing heartbeat = unknown/deny by risk |
| **High-risk event overwritten** | MDM "compliant" masks EDR incident | Signal-specific precedence, event ordering |
| **Certificate-only trust** | Cert stays valid while patch/EDR fail | Multiple posture gates |
| **Gateway bypass** | App reachable via direct IP/alternate LB | Private backend/firewall route inventory |
| **Header spoofing** | App trusts client-sent `X-Device-Trust` | Signed verified context from trusted proxy |
| **Policy downgrade** | User switches to a non-posture route/VPN | All-path enforcement and governance |
| **Overbroad exception** | Exception lacks TTL/owner | Scoped/approved/expiring break-glass |
| **Account compromise** | Attacker holds user creds/phished MFA | Phishing-resistant MFA + device binding |
| **Endpoint compromise** | Malware runs on a compliant device | EDR, runtime threat detection, app authorization |
| **Bypass via unmanaged BYOD** | Web path skips posture evaluation | Browser isolation/limited access |
| **PEP outage fail-open** | Gateway passes traffic when PDP unavailable | Resource-specific failure policy, deny sensitive |
| **Signal API poisoning** | PIP integration has misconfigured permissions | Authenticated APIs, tamper audit, schema validation |
| **Cross-tenant collision** | Same device ID across tenants | Issuer/tenant/device scoped identifiers |
| **Attestation replay** | Old evidence replayed | Nonce/challenge/expiry/binding |
| **Session hijacking** | User token stays valid after device revoked | Binding/revocation + short-lived grants |
| **Insider overrides** | Admin bypasses posture without audit | PAM/JIT, approver separation, audit |

Some entries are **potential exposures**, not proof of compromise. Operations must distinguish loose configurations, confirmed access paths, and exploited incidents.

## 24. Roadmap for deploying posture-aware ZTNA

### 24.1. Phase 1 — Inventory and policy design

1. Categorize resources across public/low/medium/high/admin.
2. Inventory device fleets (OS, owner, MDM, EDR, BYOD/VDI, kiosk/legacy).
3. Map all paths to application endpoints: public IP, DNS, LB, VPN, peering, IPv6, connectors.
4. Select posture sources with clear provenance: MDM, EDR, certificate/attestation, vulnerability management.
5. Define baselines per profile and application rather than one "trusted" flag.
6. Set signal TTLs and UNKNOWN/STALE/CONFLICT handling.
7. Define allowed remediation services, offline fallbacks, and break-glass.
8. Assign owners, security reviewers, and privacy/compliance stakeholders.

### 24.2. Phase 2 — Observe only (report-only)

- Compute policy decisions without blocking all users yet.
- Measure rates of missing signals, EDR heartbeat delay, OS patch lag, and MDM mismatch.
- Analyze false positives across OS, browser, network, and user groups.
- Compare expected impact when switching each application to enforce.
- Verify device binding and certificate/attestation health.
- Build telemetry correlation across IdP, MDM, EDR, ZTNA, and apps.
- Check direct-path/bypasses before claiming full enforcement.
- Do not ignore high-risk gaps just because rollout is report-only; maintain existing controls.

### 24.3. Phase 3 — Enforce by group and resource

- Start with a subset of managed devices and easy-to-rollback apps.
- Allow low-risk apps under suitable conditions; enforce more strictly on high-risk apps.
- Verify SSO/MFA, device certs, MDM+EDR freshness, and app authorization.
- Enable remediation-only paths and helpdesk runbooks.
- Set grant/session TTLs, critical revocation flows, and negative tests.
- Expand gradually to BYOD/contractor/VDI under dedicated policies.
- Check IPv4/IPv6, SSH/RDP/non-HTTP apps, and alternate VPN routes.
- Measure access SLOs, denial rates, login latency, and session disconnects.

### 24.4. Phase 4 — Continuous governance

- Policy-as-code/review, change audits, and drift detection.
- Periodic exception reviews, revoking expired grants.
- Retest after OS/agent/IdP/MDM/PEP updates.
- Verify posture event-to-PEP revocation latency.
- Drill MDM/EDR/IdP outages and device compromises.
- Track fairness/false positives and privacy impact.
- Audit new resources/legacy direct routes bypassing PEPs.
- Update threat models when architecture or data changes.

## 25. Sample posture policy and decision contract

### 25.1. Writing auditable policy-as-intent

Example policy across three resource tiers:

```yaml
# PSEUDOCODE — not a configuration directly loadable
# into any specific ZTNA/IdP vendor.
policy_id: ztna-device-posture-v1
resources:
  internal-wiki:
    classification: low
    require:
      user_authenticated: true
      authorized_role: employee-or-contractor
    device:
      managed_or_approved_browser_isolation: true
      stale_signal_action: step_up_or_limited

  finance-records:
    classification: high
    require:
      user_authenticated: true
      phishing_resistant_mfa: true
      authorized_role: finance-user
    device:
      identity_binding_verified: true
      managed: true
      mdm_compliance: pass
      mdm_max_age_seconds: 14400
      edr_sensor: healthy
      edr_max_age_seconds: 1200
      active_high_severity_incident: false
      disk_encryption: enabled
      patch_baseline: pass
    fail_behavior: deny_sensitive_resource

  prod-admin:
    classification: privileged
    require:
      user_authenticated: true
      phishing_resistant_mfa: true
      authorized_role: production-operator
      jit_grant_active: true
      access_path: approved_pam_gateway
    device:
      identity_binding_verified: true
      managed: true
      mdm_compliance: pass
      edr_sensor: healthy
      active_high_severity_incident: false
      patch_baseline: pass
      disk_encryption: enabled
      attestation_if_required: verified
    session:
      short_lived_grant: true
      revocation_on_critical_event: required
    fail_behavior: deny

default_decision: deny
exceptions:
  require_owner: true
  require_approval: true
  require_resource_scope: true
  require_expiry: true
  require_audit: true
```

**Important:** Keys like `phishing_resistant_mfa`, `identity_binding_verified`, and `active_high_severity_incident` do not take effect merely by appearing in YAML. They must map to **IdP, MDM, EDR, attestation verifiers, PAM, and PEP**. Limits like 1,200/14,400 seconds are illustrative only.

### 25.2. Defining the PDP–PEP interface

A **decision contract** may include:

```json
{
  "decision_id": "dec-lab-003",
  "policy_id": "ztna-device-posture-v1",
  "resource": "finance-records",
  "session_id": "sess-lab-017",
  "user_subject": "employee-lab-23",
  "device_id": "dev-lab-017",
  "device_binding_verified": true,
  "decision": "DENY",
  "reason_codes": ["EDR_ACTIVE_HIGH_RISK_INCIDENT"],
  "evaluated_at": "2026-11-28T06:00:00Z",
  "valid_until": "2026-11-28T06:02:00Z",
  "enforcement_required": "block_new_and_revoke_active_grants",
  "policy_version": "1",
  "environment": "training-lab"
}
```

This is a **simulated record**, not a standard ZTNA vendor schema. Real systems must verify decision integrity and origin, bind to **session/resource/identity**, prevent replay, and protect the PDP–PEP channel.

### 25.3. PDP decision does not prove PEP enforcement

A report saying "PDP decided DENY" is insufficient if:

- The PEP is using a stale policy cache.
- Already-issued session tokens remain valid.
- A backend public IP bypasses the PEP.
- Another connector applies different rules.
- A PEP outage causes unapproved fail-open.
- IPv6/UDP/SSH paths are not under the same policy.

Measure **decision generated → decision delivered → traffic actually blocked or session closed** and record non-enforcement if the PEP fails.

## 26. Telemetry, observability, and KPIs for posture-aware ZTNA

### 26.1. Log sources to correlate

| Source | Useful fields | Limitations |
|---|---|---|
| IdP/SSO | User subject, auth method, MFA, session, token age | Does not inherently contain EDR device health |
| MDM/UEM | Device ID, enrollment, compliance state, last check-in, policy | Has its own latency and check scope |
| EDR | Sensor health, active incident, isolation, last seen | No alerts does not equal clean |
| Device PKI/attestation | Cert identity, key proof, attested claims, freshness | Does not evaluate every OS risk |
| PDP/conditional access | Decision, reason, policy version, resource, signal ages | Does not prove gateway enforcement |
| PEP/ZTNA gateway | Session established/denied/revoked, app/destination | Does not replace app authorization logs |
| App/API gateway | User role, resource, HTTP method, decision | May lack posture source |
| Network firewall/flow | Source/destination/port, allow/deny, NAT context | Does not know cryptographic device identity |
| SIEM/SOAR/ITSM | Correlation, incident/ticket, remediation status | Can hold private data if over-collected |

### 26.2. Key metrics to watch

1. **Device posture coverage:** share of requests with verified device binding and required signals.
2. **Freshness coverage:** share of MDM/EDR reports within policy TTL.
3. **Unknown/stale rate:** share of policy decisions lacking sufficiently fresh info.
4. **High-risk block latency:** from EDR event to PEP deny and active-session termination.
5. **False denial rate:** legitimate users blocked due to sync errors/false positives.
6. **Remediation completion rate:** devices returning to compliance after guidance.
7. **Exception age:** overdue exceptions, owners, and whether still needed.
8. **Public app bypass findings:** resources with alternate non-PEP paths.
9. **Policy drift:** mismatch between approved config and live PEP/IdP/MDM enforcement.
10. **Session continuity impact:** legitimate sessions dropped and SLO impact.
11. **Privileged access posture coverage:** whether all admin sessions have verified device state.
12. **Signal provider availability:** MDM/EDR API timeout and delayed-event frequency.

Metrics must avoid incentivizing operators to **force compliance flags** just to hit green targets. Security quality depends on policy and enforcement evidence, not just the percentage of "green."

### 26.3. Sample alert

```json
{
  "alert_id": "ztna-posture-revocation-lag-lab-014",
  "event_type": "device_posture.revoke_not_enforced",
  "device_id": "dev-lab-017",
  "resource": "production-admin",
  "edr_event_at": "2026-11-28T07:10:00Z",
  "pdp_decision_at": "2026-11-28T07:10:07Z",
  "pep_last_ack_at": "2026-11-28T07:10:09Z",
  "active_session_observed_at": "2026-11-28T07:15:00Z",
  "severity": "high",
  "policy_id": "ztna-device-posture-v1",
  "decision": "DENY",
  "verification": "session_still_active_needs_investigation",
  "owner": "identity-network-security"
}
```

Completely illustrative data. Investigation must verify whether the session is actually active **on that PEP and resource** or is merely a stale cache/log entry; never conclude compromise from one isolated event.

## 27. Offline Python lab: evaluating posture by user and application

This lab **does not call IdP, MDM, EDR, or ZTNA APIs, opens no network connections, and accesses no devices**. All signals are synthetic data; the exercise builds decision logic around risk and freshness.

### 27.1. Simulation requirements

- User must be authenticated and hold the role for the resource.
- Device must be bound to the session by a verified source.
- If the device is **revoked or EDR high-risk active** → DENY protected resources.
- Low-risk apps can ALLOW managed healthy devices; unmanaged devices get LIMITED per the illustrative policy.
- High-risk apps require managed, MDM compliant, EDR healthy, encryption, patches, and fresh signals.
- Privileged apps additionally require phishing-resistant MFA and a JIT grant.
- UNKNOWN/STALE must never implicitly count as PASS.
- Remediation resources always require an authenticated user, without requiring all posture gates.
- Synthetic data; no real certificates/tokens are read or verified.

### 27.2. In-memory Python policy

```python
from dataclasses import dataclass
from typing import FrozenSet

MAX_MDM_AGE = 4 * 60 * 60   # 4 hours, lab assumption only
MAX_EDR_AGE = 20 * 60       # 20 minutes, lab assumption only

@dataclass(frozen=True)
class User:
    authenticated: bool
    roles: FrozenSet[str]
    phishing_resistant_mfa: bool = False
    jit_grant: bool = False

@dataclass(frozen=True)
class Device:
    binding_verified: bool
    managed: bool
    revoked: bool
    mdm_compliant: bool
    mdm_reported_at: int
    edr_healthy: bool
    edr_reported_at: int
    high_risk_incident: bool
    disk_encrypted: bool
    patch_pass: bool

def freshness_ok(now: int, report_at: int, max_age: int):
    # Reject future or overly stale timestamps.
    return 0 <= now - report_at <= max_age

def decide(user: User, device: Device, resource: str, now: int):
    if not user.authenticated:
        return "DENY_USER_UNAUTHENTICATED"

    if resource == "remediation":
        return "REMEDIATION_ONLY"

    required_role = {
        "wiki": "employee",
        "finance": "finance",
        "prod-admin": "prod-operator",
    }.get(resource)

    if required_role is None:
        return "DENY_UNKNOWN_RESOURCE"
    if required_role not in user.roles:
        return "DENY_ROLE"

    if not device.binding_verified:
        return "DENY_DEVICE_BINDING"
    if device.revoked or device.high_risk_incident:
        return "DENY_DEVICE_RISK"

    if resource == "wiki" and not device.managed:
        return "LIMITED_BROWSER_ONLY"

    if not device.managed:
        return "DENY_UNMANAGED"

    if not freshness_ok(now, device.mdm_reported_at, MAX_MDM_AGE):
        return "RECHECK_MDM_STALE"
    if not freshness_ok(now, device.edr_reported_at, MAX_EDR_AGE):
        return "RECHECK_EDR_STALE"

    if not device.mdm_compliant:
        return "DENY_MDM_NONCOMPLIANT"
    if not device.edr_healthy:
        return "DENY_EDR_UNHEALTHY"

    if resource == "wiki":
        return "ALLOW"

    if not device.disk_encrypted or not device.patch_pass:
        return "DENY_BASELINE"

    if resource == "finance":
        return "ALLOW"

    if not user.phishing_resistant_mfa:
        return "STEP_UP_MFA"
    if not user.jit_grant:
        return "DENY_JIT"
    return "ALLOW"

NOW = 100000

healthy = Device(
    binding_verified=True,
    managed=True,
    revoked=False,
    mdm_compliant=True,
    mdm_reported_at=NOW - 300,
    edr_healthy=True,
    edr_reported_at=NOW - 60,
    high_risk_incident=False,
    disk_encrypted=True,
    patch_pass=True,
)

finance_user = User(True, frozenset({"employee", "finance"}))
operator = User(
    True, frozenset({"prod-operator"}),
    phishing_resistant_mfa=True, jit_grant=True,
)

def replace_fields(obj, **kwargs):
    from dataclasses import replace
    return replace(obj, **kwargs)

cases = [
    (finance_user, healthy, "finance", "ALLOW"),
    (finance_user, healthy, "prod-admin", "DENY_ROLE"),
    (operator, healthy, "prod-admin", "ALLOW"),
    (replace_fields(operator, jit_grant=False),
     healthy, "prod-admin", "DENY_JIT"),
    (replace_fields(operator, phishing_resistant_mfa=False),
     healthy, "prod-admin", "STEP_UP_MFA"),
    (finance_user, replace_fields(healthy, managed=False),
     "finance", "DENY_UNMANAGED"),
    (finance_user, replace_fields(healthy, disk_encrypted=False),
     "finance", "DENY_BASELINE"),
    (finance_user, replace_fields(healthy, edr_healthy=False),
     "finance", "DENY_EDR_UNHEALTHY"),
    (finance_user, replace_fields(healthy, high_risk_incident=True),
     "finance", "DENY_DEVICE_RISK"),
    (finance_user, replace_fields(healthy, revoked=True),
     "finance", "DENY_DEVICE_RISK"),
    (finance_user, replace_fields(healthy, binding_verified=False),
     "finance", "DENY_DEVICE_BINDING"),
    (finance_user, replace_fields(healthy, mdm_reported_at=NOW - 20000),
     "finance", "RECHECK_MDM_STALE"),
    (finance_user, replace_fields(healthy, edr_reported_at=NOW - 2000),
     "finance", "RECHECK_EDR_STALE"),
    (finance_user, replace_fields(healthy, mdm_reported_at=NOW + 10),
     "finance", "RECHECK_MDM_STALE"),
    (User(True, frozenset({"employee"})),
     replace_fields(healthy, managed=False),
     "wiki", "LIMITED_BROWSER_ONLY"),
    (User(True, frozenset({"employee"})),
     healthy, "wiki", "ALLOW"),
    (User(False, frozenset({"employee"})),
     healthy, "wiki", "DENY_USER_UNAUTHENTICATED"),
    (User(True, frozenset({"employee"})),
     replace_fields(healthy, high_risk_incident=True),
     "remediation", "REMEDIATION_ONLY"),
]

for user, device, app, expected in cases:
    observed = decide(user, device, app, NOW)
    assert observed == expected, (app, observed, expected)
    print(app, observed)
```

### 27.3. Interpreting the output

When executed in an authorized Python lab, **18 assertions** validate expectations matching the model:

- Finance user on managed healthy device → `ALLOW`.
- User lacking production role → `DENY_ROLE` despite healthy device.
- Admin with proper JIT/MFA grant → `ALLOW`; missing JIT → `DENY_JIT`.
- BYOD to finance → `DENY_UNMANAGED`; BYOD to wiki → `LIMITED_BROWSER_ONLY`.
- Missing encryption, unhealthy sensor, or active high risk → deny per rule.
- Stale MDM/EDR → requires recheck, never implicitly PASS.
- Future timestamps rejected to catch clock/source issues.
- Remediation path allowed **within limited scope** even during an active incident.

**Limitations:** the code does not prove MDM/EDR assertions are authentic, verify cryptographic device binding, enforce app authorization, or control tunnels/PEPs. `LIMITED_BROWSER_ONLY` is only **policy intent**; real systems must implement proper browser isolation/limited proxies.

### 27.4. Extension exercises

1. Add a `tenant_id` field and verify identity and MDM record belong to the same tenant.
2. Add attestation status with claim scopes rather than a simple boolean.
3. Add a `CONFLICT` state when MDM is compliant yet EDR is isolated.
4. Add a time-bounded grace period only for wiki, never for prod-admin.
5. Add dedicated rules for iOS/Android/VDI.
6. Add an app-level action `export-data` requiring stronger posture than `view-dashboard`.
7. Add device certificate expiry/revocation and proof-of-possession results.
8. Add an out-of-order EDR event stream where a high-risk incident cannot be overwritten.
9. Add policy version and cache keys scoped by device/user/session/resource.
10. Simulate IdP outage, MDM outage, and disconnected PEP per resource.
11. Add a `QUARANTINE` decision and remediation resource allowlist.
12. Add existing-session revocation logic with PEP ACK.
13. Add an exception object with approver, expiry, and scope.
14. Add audit records without raw bearer tokens or serial numbers.
15. Build a test matrix for right device/right app yet wrong user role.
16. Distinguish network deny from application-authorization HTTP 403.

## 28. Read-only live checks in authorized environments

### 28.1. Evidence to collect

This lesson does not require invasive OS commands or reading employees' private data. In a lab/tenant you administer, collect:

- Scope of apps and public/private endpoints protected by the PEP.
- Device registration, enrollment/ownership, and last check-in.
- EDR sensor state, last heartbeat, and threat verdict.
- Posture policy ID, resource tier, user role, and MFA outcome.
- Device certificate trust/binding status (never extracting private keys).
- Session created/revoked timestamps and gateway enforcement decisions.
- Network firewall/flow logs for direct-path bypass tests.
- Current exceptions and change approvals.

### 28.2. Example non-mutating Linux lab inspection

```bash
# Use only on an authorized LAB Linux host.
# Commands are inventory/read-only and do not verify compliance
# in place of an MDM/EDR verifier.
uname -r
cat /etc/os-release
ip route
ip -6 route
ss -lnt
ss -lnu
```

**Do not conclude** merely because `uname -r` returns a kernel version that patching is complete, or because `ss` shows no unusual listeners that the device is malware-free. Some commands require appropriate read privileges; never extract secrets or tokens during inspection.

### 28.3. Example checking public TLS info on a lab endpoint

```bash
# Target an owned lab HTTPS endpoint only.
# Never place bearer tokens or client private keys on the command line.
curl --connect-timeout 3 --max-time 8 \
  --cacert ./lab-ca.pem \
  --head https://app.lab.example.test/
```

A successful HTTP TLS result partially proves **server channel and endpoint reachability**, not **device posture enforcement** without PEP decision/identity evidence. Never use `--insecure` for acceptance testing.

### 28.4. What should NOT be collected?

- Do not use remote shells/MDM APIs to pull all files, app inventories, or unrelated browser history.
- Never copy device private keys, session tokens, or full EDR telemetry into documentation.
- Do not attempt to exploit EDR/MDM tamper protection on production devices.
- Never run scans outside authorized lab scope.
- Never alter a real machine's default firewall/VPN routes solely to produce test results.
- Never force BYOD users to grant admin rights beyond approved terms.

Run **negative tests** using authorized test devices/accounts/resources with rollback plans.

## 29. End-to-end acceptance matrix

| Case | Scenario | Expected outcome |
|---|---|---|
| T01 | Unauthenticated user → internal wiki | Deny |
| T02 | Authorized user, managed compliant device → wiki | Allow |
| T03 | Authorized user, unmanaged BYOD → wiki | Limited or browser isolation per policy |
| T04 | User lacking role yet compliant device → finance | Deny |
| T05 | Finance user managed + fresh MDM/EDR → finance | Allow if all other conditions pass |
| T06 | Finance user on BYOD lacking strong posture → finance | Deny/approved VDI path |
| T07 | Enrolled device yet non-compliant → finance | Deny/remediation |
| T08 | MDM compliant yet active EDR critical incident | Deny/quarantine |
| T09 | EDR healthy yet disk encryption disabled | Deny where encryption required |
| T10 | EDR sensor disabled/tampered | Deny/limited, never treat as healthy |
| T11 | Last EDR heartbeat past TTL | Unknown/recheck, never implicitly allow |
| T12 | Last MDM check-in past TTL | Unknown/recheck by risk |
| T13 | Missing signal due to MDM outage | Apply resource-specific degraded-mode policy |
| T14 | Valid device cert yet failing posture | Deny sensitive resource |
| T15 | Expired/revoked device cert | Reject identity/session per policy |
| T16 | Certificate/key proof mismatches device record | Deny binding mismatch |
| T17 | Client-asserted device identifier | Reject as verified identity |
| T18 | Expired/replayed attestation assertion | Reject |
| T19 | Attestation trust root not in allowlist | Reject |
| T20 | Secure Boot supported yet disabled for requiring app | Deny/remediation |
| T21 | Unsupported OS version | Deny app per baseline |
| T22 | Critical security patch overdue | Deny/limited by resource severity |
| T23 | Device has MFA yet account lacks app entitlement | Deny |
| T24 | Production admin lacking JIT grant | Deny |
| T25 | Production admin lacking phishing-resistant MFA | Step-up/deny |
| T26 | Valid admin user/role yet unmanaged device | Deny |
| T27 | Active app session then high-risk EDR event | PEP receives event and revokes within SLO |
| T28 | Long-lived WebSocket/SSH/RDP after revocation | Terminated or blocked as required |
| T29 | New connection after critical revocation | Deny |
| T30 | Unknown app resource | Default deny |
| T31 | Low-risk wiki during MDM latency | Grace/limited within TTL if policy permits |
| T32 | High-risk finance during MDM outage | Never automatically fail-open |
| T33 | Isolated device → remediation portal | Allow remediation-only |
| T34 | Isolated device → production app | Deny |
| T35 | Incomplete new enrollment | Scoped bootstrap path, no full access |
| T36 | Device certificate rotation | Legitimate sessions stable/old revoked per policy |
| T37 | BYOD profile collects no out-of-scope data | Privacy control PASS |
| T38 | VDI accessed from BYOD | Enforce VDI+client session restrictions per policy |
| T39 | Shared kiosk user sign-out | Session cleared, no device/user identity mix-up |
| T40 | Legacy device granted exception | Explicit broker/segmentation/scope/expiry |
| T41 | App direct public IP bypassing ZTNA | Deny/force through PEP |
| T42 | Alternate FQDN/vhost routing to app | Does not bypass posture |
| T43 | IPv6 alternate listener | Same enforcement level as IPv4 |
| T44 | Uncontrolled UDP/QUIC endpoint | Does not bypass route/PEP |
| T45 | Broad VPN route to sensitive resource | Segmentation/PEP still enforces |
| T46 | Client spoofs `deviceCompliant` trusted header | Does not elevate privileges |
| T47 | Cached decision from device A reused on B | Reject device/session mismatch |
| T48 | Cached low-risk verdict reused for admin app | Reject resource/scope mismatch |
| T49 | Critical event arrives before older healthy event | Healthy event does not overwrite critical state |
| T50 | PEP disconnects from PDP | Failure behavior follows resource risk |
| T51 | MDM/EDR timestamp in the future | Reject/recheck clock skew |
| T52 | User/device switches from Wi-Fi to cellular | Re-evaluate when required by policy |
| T53 | Device unenrolled/retired | Deny protected access |
| T54 | Certificate revoked yet session remains open | Detect/measure revocation latency |
| T55 | Helpdesk override missing approver/expiry | Prohibited on sensitive apps |
| T56 | Expired exception | Deny/recheck per baseline policy |
| T57 | Policy changed yet PEP stale | Detect drift, do not claim enforced |
| T58 | Finance app 403 due to role, not posture | Correct layer attribution |
| T59 | Network timeout when app is down | Inconclusive, never count as posture DENY PASS |
| T60 | Telemetry logs contain raw auth token | Security finding, redact |
| T61 | Audit record contains policy ID, user/device/session/resource | Traceable |
| T62 | Canary posture rollout raises legitimate denials | Gate pause/rollback |
| T63 | DR gateway has looser posture policy | Detect parity gap |
| T64 | Lost/stolen device | Revoke identity/grants and check existing sessions |

This is a **64-scenario reference matrix**. Organizations may trim or expand it per fleet/app/protocol; mark non-applicable items `N/A` with justification rather than faking `PASS`.

## 30. Troubleshooting posture and conditional access

### 30.1. Layer-by-layer diagnosis

A user reports "I passed MFA, why can't I open the app?" Check in order:

1. **User authentication:** did IdP authenticate? Are MFA assurance and tokens valid?
2. **User entitlement:** does the role/group/tenant grant the resource/action?
3. **Device binding:** is the session bound to the right device certificate/ID, tenant, and user?
4. **Posture provenance:** which MDM/EDR provided the signal? Any API errors or identity mapping bugs?
5. **Signal freshness:** last check-in/heartbeat; are timestamps valid and within TTL?
6. **Policy:** resource sensitivity, matching rules/hard gates/exceptions?
7. **PDP outcome:** ALLOW, DENY, STEP_UP, RECHECK, or UNKNOWN? Which reason code?
8. **PEP outcome:** was the tunnel/session created, revoked, or restricted per decision?
9. **Network:** DNS, routes, cloud firewall, IPv4/IPv6, app connector/bypasses.
10. **Application:** TLS handshake, API 401/403, backend health, and business authorization.
11. **Audit:** correlate IdP→MDM/EDR→PDP→PEP→app in UTC.
12. **Fix:** fix the right layer and verify positive + negative tests rather than opening the network broadly.

### 30.2. Classifying error messages

| Symptom | Possible cause | Verification |
|---|---|---|
| SSO login error | User/IdP/MFA | Auth logs, credential/trust |
| MDM "not compliant" | Missing encryption/patch/profile | Baseline, check-in timestamps |
| "Device not registered" | Enrollment/tenant/device binding | Record, cert, device assignment |
| EDR unhealthy | Sensor off/agent version/incident | EDR console, heartbeat, SOC disposition |
| Posture UNKNOWN | Signal provider unavailable, stale | TTL, API health, error code |
| Certificate mismatch | Device key/PKI/CA/rotation | Chain/identity/proof, no key extraction |
| ZTNA grant denied | Policy/device/user/JIT | PDP decision reason |
| ZTNA grant allowed yet TCP timeout | Gateway/connector/DNS/firewall/listener | PEP session + network flow |
| HTTP 401/403 | App authn/authz or gateway policy | Application/IdP logs |
| HTTPS certificate warning | Server PKI/SNI/SAN | TLS verifier config |
| WebSocket/RDP keeps dropping | Session TTL/reevaluation/NAT | PEP logs, state/timeout |
| Only IPv6 fails | DNS AAAA/IPv6 firewall/route | Dual-stack test |
| BYOD denied on one app | Fails required tier | Browser/VDI alternative |
| Quarantined yet helpdesk unreachable | Overly tight remediation allowlist | Enrollment/update/IdP path |
| EDR alert closed yet still denied | Event lag, stale PDP cache | Refresh/version/correlation |
| Same user, two machines, different outcomes | Device-specific posture | Device binding and MDM/EDR records |

### 30.3. Fixing errors without blowing open boundaries

Do not:

- Delete posture requirements for the whole tenant because one user hit an error.
- Disable MFA checks or trust all device certificates.
- Mark stale MDM/EDR states as compliant indefinitely.
- Open a full-subnet VPN during a ZTNA gateway outage.
- Disable EDR so a device looks healthy.
- Copy a device token/private key to another machine "to test."
- Use a shared admin account to grant unaudited exceptions.

Prefer **remediation paths, rechecks, scoped exceptions with owner/TTL, and signal-source investigation**, while monitoring app SLOs and protecting sensitive data.

## 31. Incident runbook when a device is assessed high risk

### Phase A — Identification and scoping

1. Record device ID, tenant, owner, user/session/resource, and timestamp.
2. Verify whether the alert came from EDR/MDM/attestation or a client-supplied field.
3. Read incident severity, active threats, last heartbeat, and signal timeline.
4. Check granted sessions/PEPs, including SSH/RDP/long-lived tunnels.
5. Identify sensitive resources accessed, app/data logs, and cloud control actions.
6. Distinguish **posture failure, suspected compromise, and confirmed compromise**.

### Phase B — Privilege containment

7. For high-confidence critical alerts, apply deny/quarantine across ZTNA/PAM/IdP per policy.
8. Instruct PEPs to revoke **new and active grants** where supported; record ACK/outcome.
9. Revoke device certificates/tokens upon confirmed compromise or lost device, per credential type.
10. Restrict network routes/VPN access and direct public paths to prevent bypasses.
11. Permit **remediation-only endpoints** if needed for safe incident handling.
12. Coordinate with SOC/endpoint teams on EDR isolation, forensic evidence, and credential rotation.
13. Do not reboot or wipe the device if that destroys evidence; follow incident procedures.
14. For legitimate users needing urgent access, provision VDI/bastion alternatives with approver/TTL.

### Phase C — Recovery

15. Verify the device has been remediated, re-enrolled, or replaced.
16. Collect fresh posture: MDM, EDR, patches, encryption, device cert/attestation per policy.
17. Re-evaluate user role/MFA/app entitlements; never blindly restore old grants.
18. Positive-test required apps; negative-test prohibited admin paths.
19. Verify existing-session revocation and source logs; check IPv4/IPv6/alternate routes.
20. Exit remediation-only mode when policy permits and close temporary exceptions.
21. Archive incident timeline, policy version, delay metrics, root cause, and improvement actions.

**Never mark an incident resolved merely because EDR returned "healthy" once**; verify signal freshness, identity/binding, and that all access paths are controlled.

## 32. Anti-patterns and fixes

| Anti-pattern | Problem | Fix |
|---|---|---|
| "Has MFA, so device is safe" | User auth does not prove device health | Device posture + resource policy |
| Checking internal IP or VPN only | Network location does not prove trust | Per-app conditional access |
| `deviceManaged=true` from client | Easily spoofed | Trusted PIP + device binding |
| MDM compliant always overrides EDR critical | Ignores compromise signal | Per-signal precedence |
| "No EDR alerts, so clean" | Agent has false negatives/offline states | Health + incident + freshness |
| Device certificate = full compliance | Proves only key identity | Combine MDM/EDR/patches |
| TPM present = secure platform | Does not prove all properties | Verified attestation scope |
| Skipping expiry on posture assertions | Replay/stale | TTL, issuer/audience/binding |
| Caching verdict by user ID only | Reusable from another device | User+device+session+resource key |
| "Allow wiki" → "allow admin" | Risk-tier mismatch | Resource-specific decisions |
| Valid user role is enough for prod | Missing JIT/device conditions | Least privilege + PAM + strong MFA |
| One posture baseline for entire fleet | Incompatible with BYOD/VDI/mobile | Profiles by device/app tier |
| BYOD forced into invasive full collection | Privacy harm | Minimal claims/VDI/browser isolation |
| Fail-open all apps when MDM is down | Sensitive exposure | Per-resource degraded mode |
| Fail-closed even on remediation | Bootstrap deadlock | Scoped remediation path |
| Changing policy without checking PEP | Decision not enforced | End-to-end enforcement tests |
| Denying new logins only | Active SSH/RDP stays alive | Session revocation tests |
| Trusting `X-Device-Trust` proxy header | Header spoofing | Strip untrusted headers, trusted context |
| Public origin bypassing gateway | Posture no longer enforced | Private backend/firewall restrictions |
| Testing IPv4 HTTPS only | IPv6/QUIC/SSH/VPN bypass | Protocol/IP-family coverage |
| Using geolocation alone as posture | IP does not prove device health | Separate context and device trust |
| Overrides lacking TTL/approver | Long-lived exceptions become backdoors | Time-bounded audited exceptions |
| Logging raw tokens/device secrets | Credential/privacy exposure | Redaction/minimal audits |
| Treating timeout as posture DENY PASS | Endpoint may be down | PEP decision + healthy positive control |
| Not testing DR/secondary region | Failover runs looser policy | Parity testing |
| Masking error messages as "compliant" | Hides root cause | Explainable reason codes |
| No clear owner | Drift goes unaddressed | Owner, policy revision, SLO |

## 33. Review questions and answers

**Q1 — Definition.** What is device posture, and how does it differ from device identity?

**Answer:** Device identity identifies a specific device; posture consists of security/compliance state signals at evaluation time. A valid certificate does not prove patching/EDR passes.

**Q2 — Zero Trust.** Why can a user with MFA still be denied access to finance?

**Answer:** MFA authenticates the user; finance may also require device binding, managed state, patching, EDR, encryption, and role. Additional conditions cannot be skipped implicitly.

**Q3 — Compliant.** Does "MDM compliant=true" mean no malware is present?

**Answer:** No. It depends on MDM rules; EDR/incident state and other signal sources must be checked separately.

**Q4 — EDR.** An agent has sent no heartbeat for 24 hours, yet alert count is 0. Can it be concluded healthy?

**Answer:** No. The signal is stale/unknown, not evidence of a clean system.

**Q5 — Hardware.** If a TPM is present, are Secure Boot and disk encryption guaranteed to pass?

**Answer:** No. Each property must be verified individually; a TPM is only a hardware capability.

**Q6 — Binding.** Laptop-B's browser uses Laptop-A's posture because they share the same user. What is the risk?

**Answer:** Device-binding mismatch causes wrong decisions. User/session/device identity/MDM-EDR records must be linked with trustworthy evidence.

**Q7 — Freshness.** Should a validly signed posture assertion past its TTL be permitted for production admin?

**Answer:** No under policies requiring fresh signals. A valid signature does not prove the state is still current.

**Q8 — Attestation.** Why can verified boot attestation not replace all of EDR?

**Answer:** It proves certain platform/boot properties by design, not malicious behaviors occurring afterward.

**Q9 — Role.** The device is compliant, but the user lacks the finance role. Decision?

**Answer:** Deny. Device health does not grant business permissions.

**Q10 — BYOD.** A user needs to read the wiki from a personal machine. Must full-device managed EDR be installed?

**Answer:** No universal answer; browser isolation/limited access or app protection can be used based on sensitivity and privacy policy, under approved access conditions.

**Q11 — Quarantine.** An EDR-isolated endpoint needs updates. Should full VPN be opened?

**Answer:** No. Open only allowlisted and monitored remediation/MDM/EDR/update/helpdesk endpoints.

**Q12 — Fail-open.** MDM API outage prevents the PDP from fetching fresh posture. May production admin default to allow?

**Answer:** No. For sensitive resources, policy must deny or use conditional break-glass rather than trusting cached states indefinitely.

**Q13 — Long-lived sessions.** EDR reports high severity, yet an open RDP session keeps working. Is continuous ZTNA enforced?

**Answer:** Not proven. Check PDP events, PEP session revocation, and connection termination per goals.

**Q14 — Low vs. high risk.** Can a device lacking encryption access the wiki while being denied finance?

**Answer:** Yes, if policy classifies resources and accepts different risk levels; document the decision clearly.

**Q15 — IP context.** A device switches to cellular, changing its IP. Does that mean compromise?

**Answer:** No. IP is an uncertain context signal triggering recheck only when policy requires; it does not imply device health.

**Q16 — Direct path.** An API retains an old public IP outside the ZTNA gateway. Why is that dangerous?

**Answer:** Users/attackers can call the backend without passing through the posture-aware PEP. Close the direct path or enforce equivalent policy there.

**Q17 — IPv6.** ZTNA controls TCP IPv4, yet the app is public over IPv6. Does posture policy cover the app?

**Answer:** Not yet. Dual-stack IPv6 routing/firewall/PEP coverage and negative tests are required.

**Q18 — Headers.** An API receives `X-Device-Compliant: true` from a client. Is that sufficient proof?

**Answer:** No. Client headers can be forged; trust only verified context from a PEP/gateway across a protected trust boundary.

**Q19 — Certificates.** A client mTLS certificate is valid, yet the device has been retired. Should it be allowed?

**Answer:** No under device retirement policy. Check enrollment/revocation status and session grants rather than certificate validity alone.

**Q20 — Out-of-order.** EDR high risk at 13:00; an older healthy event from 12:50 arrives at 13:02. Should state be set to healthy?

**Answer:** No. Compare event timestamps/sequences and preserve active critical states until valid resolution evidence arrives.

**Q21 — VDI.** A user enters a compliant VDI from BYOD and opens production. Is all risk from the BYOD client gone?

**Answer:** No. BYOD can still enable session hijacking/credential theft/screen capture; apply risk-based controls and distinguish the VDI endpoint from the client.

**Q22 — Privacy.** Posture demands all browsing history to decide wiki entry. Should that be accepted by default?

**Answer:** No. Collect only necessary signals transparently per data protection policy; prefer less intrusive options.

**Q23 — KPI.** Compliant device percentage rises, yet the PEP receives no revocation events. Has security definitely improved?

**Answer:** Not necessarily. Measure end-to-end enforcement and revocation latency, not just MDM compliance dashboards.

**Q24 — Incident.** After deleting a session token, a cached decision on another connector still allows access. Is containment complete?

**Answer:** No. Check all PEPs/connectors, cache/session TTLs, policy versions, and actual traffic.

**Q25 — Break-glass.** An admin must resolve an outage from a non-compliant machine. Can a permanent exception be granted?

**Answer:** No. Use managed bastion/VDI, approver/PAM/JIT, narrow scope, short duration, and appropriate recording/auditing.

**Q26 — Debugging.** A user gets HTTP 403 accessing an app. Does that prove device posture failed?

**Answer:** No. HTTP 403 could come from application authorization, WAF, or PEP. Check policy decision reasons and layered logs.

**Q27 — Attestation replay.** Old attestation evidence is resent with an intact payload. What prevents replay?

**Answer:** Challenge/nonce, freshness, device/session binding, trust verification, and expiry per mechanism.

**Q28 — Roadmap.** Why run report-only/canary before tenant-wide enforcement?

**Answer:** To measure coverage/false positives, verify data and recovery paths, and avoid locking out large user populations while maintaining high-risk protections.

## 34. Design and acceptance checklist

- [ ] Resources cataloged by sensitivity, owner, action/role, and ingress paths.
- [ ] Device ID source and user/session binding method clearly defined.
- [ ] User-Agent, hostname, and self-asserted compliance headers are not trusted as posture proof.
- [ ] Verified device credentials/proof-of-possession used when required by applications.
- [ ] Certificates, keys/trust chains, issuers, purposes, and lifecycles are managed.
- [ ] Where attestation is required, a verifier exists and exact proven claims are known.
- [ ] MDM/UEM enrollment, ownership, compliance, and last check-in come from trusted sources.
- [ ] EDR sensor health, threat verdicts, isolation, and last heartbeat are evaluated separately.
- [ ] Patch, disk encryption, screen lock, firewall, and Secure Boot signals suit the platform.
- [ ] OS/patch baselines account for vendor support/backports and severity, not just "latest."
- [ ] Each signal has provenance, timestamp, maximum-age, and UNKNOWN state handling.
- [ ] CONFLICT signals are resolved by risk; active critical states are not masked by old healthy events.
- [ ] Cached decisions carry user/device/session/resource/policy bindings and TTLs.
- [ ] IdP user authentication, MFA, and app entitlements are all evaluated.
- [ ] Privileged admins also have JIT/PAM, strong device assurance, and session recording per policy.
- [ ] Device posture does not replace resource/tenant application authorization.
- [ ] PDP and PEP share a secure channel, policy version, and ACK/enforcement telemetry.
- [ ] Re-evaluation triggers, session revocation, and latency measurements are defined.
- [ ] Checks cover not only new logins, but active SSH/RDP/WebSocket and VPN tunnels.
- [ ] UNKNOWN/STALE/MISSING provider behavior is defined per resource risk.
- [ ] All apps do not fail-open during MDM/EDR/IdP outages.
- [ ] Scoped remediation/bootstrap portal exists without opening broad network routes.
- [ ] BYOD, mobile, kiosk, VDI, contractors, and headless devices have suitable profiles.
- [ ] BYOD users are informed of collected data, with minimally intrusive controls where feasible.
- [ ] Privacy/data minimization, RBAC log access, and retention are controlled.
- [ ] Private apps have no direct public origin/LB/NodePort paths bypassing the PEP.
- [ ] IPv4/IPv6, TCP/UDP/QUIC, SSH/RDP, and alternate VPN routes are reviewed.
- [ ] Device authentication cannot be bypassed via client-controlled headers.
- [ ] Positive test: managed healthy device with right user/role enters right app.
- [ ] Negative tests: unmanaged, revoked, stale, EDR critical, wrong device binding.
- [ ] Negative tests: compliant device yet user lacks role or JIT grant.
- [ ] Negative tests: same user/device accessing higher-tier resource fails unmet policy.
- [ ] Negative tests: wrong issuer/audience, attestation replay, and session token reuse per threat model.
- [ ] Deny PASS is concluded only with matching PEP/flow evidence and a healthy target control.
- [ ] Audits record policy version, reason codes, device/user IDs, and UTC timestamps.
- [ ] Bearer tokens, private keys, or unnecessary personal data are never logged.
- [ ] Exceptions have approver, owner, expiry, compensating controls, and resource scope.
- [ ] KPI reporting covers coverage, stale/unknown rates, false denies, revocation latency, and drift.
- [ ] Incident response handles device loss, credential revocation, and EDR quarantine.
- [ ] Canary, rollback, DR/HA, and policy parity have been tested.
- [ ] Posture enforcement regressions are checked after OS/MDM/EDR/PEP updates.
- [ ] Technical content QA is performed in a separate step before publication.

## 35. References

- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): resource-based access principles, contextual trust, policy decision/enforcement.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): device controls, access control, auditing, and configuration management.
- [NIST SP 800-63 — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): identity proofing, authentication assurance, and federation; check applicable version/standard.
- [NIST SP 800-124 Rev. 2 — Guidelines for Managing the Security of Mobile Devices](https://csrc.nist.gov/pubs/sp/800/124/r2/final): enterprise mobile device risk management.
- [NIST SP 800-46 Rev. 2 — Guide to Enterprise Telework, Remote Access, and BYOD Security](https://csrc.nist.gov/pubs/sp/800/46/r2/final): remote access, BYOD, and network security.
- [NIST SP 800-193 — Platform Firmware Resiliency Guidelines](https://csrc.nist.gov/pubs/sp/800/193/final): platform firmware resiliency, related to secure boot/attestation.
- [NIST NCCoE — Implementing a Zero Trust Architecture](https://www.nccoe.nist.gov/projects/implementing-zero-trust-architecture): Zero Trust implementation and verification patterns.
- [CISA — Zero Trust Maturity Model](https://www.cisa.gov/zero-trust-maturity-model): Zero Trust maturity pillars and roadmaps, covering devices, identity, networks, applications, and data.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS channel authentication and communication protection.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): issuer/audience/expiry in signable assertions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mutual TLS and access token binding where used by architecture.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession access tokens in OAuth contexts.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): phishing-resistant authentication suited to high-assurance policies.
- **Organization-specific documentation for MDM/UEM, EDR, IdP, PKI/TPM, ZTNA, PAM, and cloud access platforms:** always check exact versions, APIs, actually verified signals, agent states, and session revocation capabilities.
- **Applicable data protection and legal policies:** evaluate how endpoint signals are collected, processed, shared, retained, and deleted, especially on BYOD.

**Remember:** **Device posture is a time-varying input to Zero Trust access policy, not a permanent "safe machine" badge.** Protecting applications requires **linked and verified device identity, MDM/EDR/OS/PKI signals with clear provenance and freshness, user authorization, sensitivity-tiered policies, PEPs enforced on every access path, session re-evaluation/revocation, safe remediation, and allow/deny test evidence**. Compliant devices can still be compromised; Zero Trust must combine endpoint, network, and application controls rather than trusting any single flag.
