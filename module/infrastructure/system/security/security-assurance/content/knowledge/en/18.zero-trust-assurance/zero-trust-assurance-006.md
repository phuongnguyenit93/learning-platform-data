# Device Trust in Zero Trust Assurance: Assessing Device Trustworthiness with Evidence

An employee signs in to a financial management platform with a valid account, has completed multi-factor authentication, and holds a role to view reports. However, their computer no longer receives patches, the EDR agent has stopped running, and the browser runs on an unmanaged operating system. Conversely, a company laptop just passed compliance checks, yet an attacker stole the user's session and attempted to call the data export API. In both scenarios, simply asking **"is this a company device?"** is insufficient to decide access.

**Device trust** is the capability to evaluate how well a device participating in an access session meets security requirements and to use the result as a **context signal** for Zero Trust policies. It may encompass device identity, enrollment provenance, management state, protective configuration, health/posture results, attestation evidence, signal freshness, and binding between the device and the access session.

In the **Zero Trust assurance** chapter of the SECURITY_SECURITY_ASSURANCE module, the goal is not to label a device "absolutely safe." The goal is **building an evidence-backed argument** that the device met required criteria for **an action on a resource at evaluation time**, while explicitly stating unknowns, bypass paths, posture mutability, and how deviations are detected/remediated in operations.

> **Core thesis:** "Device is enrolled," "has a device certificate," "marked compliant by MDM," "has hardware attestation," and "is eligible to access sensitive data right now" are **five distinct claims**. Device trust does not replace user authentication, resource authorization, session protection, least privilege, or behavioral monitoring.

## 1. What is Device trust?

In Zero Trust, **device trust** is a scoped decision on whether **a device or endpoint** satisfies the security policy governing a request, based on verifiable and sufficiently fresh signals.

Device examples:

- Laptops or desktops issued and managed by the organization.
- Personal phones/tablets with a restricted management profile.
- Contractor or partner workstations.
- Kiosks, thin clients, or shared devices.
- IoT/OT devices, barcode scanners, medical devices in specialized environments.
- Virtual desktops, VMs, container hosts, or endpoints accessing from remote workspaces.
- Personal computers accessing via browser without management agents.

**Not all devices provide the same signal set.** A browser cannot inherently prove the secure boot or OS patch status of a physical machine; a server workload may use different attestation than a user laptop. Policies must differentiate device classes and attestation capabilities.

### 1.1. Five commonly confused claims

| Claim | What it can support | What it does **not** yet prove |
|---|---|---|
| **Device identified** | Has an assigned identifier verified by some method | Does not prove hardware has not been compromised |
| **Device enrolled** | Device has a record in the management system | Does not prove current posture passes |
| **Device managed** | MDM/UEM can push configs, collect signals, and manage lifecycle | Does not prove agents stay running or all controls are enforced |
| **Device compliant** | Metrics evaluated by management system met policy at collection time | Does not prove absence of malware or attacker control |
| **Attestation verified** | Evidence verified by a verifier against chosen trust root/measurements | Does not prove all post-attestation behavior is safe or all apps are trusted |

**Device trust is not a permanent property.** A valid device yesterday may be lost, become unmanaged, acquire malware, change owners, or become non-compliant today.

### 1.2. Signals and decisions must be separated

A system should separate:

1. **Signal collection:** gather signals from device, MDM/UEM, EDR, identity provider, attestation verifier, or inventory.
2. **Signal validation:** verify provenance, integrity, freshness, and binding.
3. **Policy evaluation:** compare against criteria matching resource/action risk.
4. **Enforcement:** apply `ALLOW`, `DENY`, `STEP_UP`, `LIMITED`, `QUARANTINE`, or other policy actions.
5. **Feedback:** log and adjust decisions when signals/risks change.

If an application simply reads a client-submitted boolean `deviceTrusted=true`, it lacks a trustworthy assurance foundation.

## 2. What role does Device trust play in Zero Trust?

Zero Trust reduces reliance on network location as proof of trust, focusing on **evaluating context for every access request**. Device trust is one such context, alongside identity, credential strength, workload identity, authorization, resource sensitivity, session risk, and behavior.

An access decision may ask:

- Has the user authenticated via an appropriate mechanism?
- Are they authorized to read the specific resource and do they belong to the right tenant?
- Can the current session be bound to a device verified by the system?
- Is the device managed/attested at the required assurance level?
- Do patch status, encryption, EDR, screen lock, and integrity still meet policy?
- **When** was posture measured, and is it fresh enough?
- Does the current access environment pose additional risk?
- If the device cannot be verified, should only low-sensitivity features be allowed or should access be denied?
- If device status changes mid-session, does policy re-evaluate and revoke promptly?

### 2.1. Zero Trust does not mean never allowing BYOD

**Unmanaged** does not mean **malicious**. An organizationally unmanaged device may still satisfy certain low-sensitivity use cases; conversely, a managed device can still be compromised.

Policy can define tiers:

| Activity tier | Example | Unmanaged device | Managed/compliant device |
|---|---|---|---|
| **Public** | Public documentation | Access under public controls | Similar access |
| **Low sensitivity** | Viewing personal authenticated learning content | May permit restricted session, no export/offline | May permit per rights and context |
| **Medium sensitivity** | Reading internal dashboards | May require step-up, browser isolation, or VDI per policy | May permit if posture and permissions suffice |
| **High sensitivity** | Exporting PII, production admin, signing transactions | Usually must deny if lacking required assurance | Permit only when all conditions and authorization pass |
| **Emergency** | Incident response via break-glass | Authorized exception process with scope and monitoring | Similar; do not skip checks by default |

This table illustrates risk-based thinking, **not a universal mandate**. Mission, platform, obligations, and enforcement capabilities decide acceptable levels.

### 2.2. Authentication differs from device trust

- **User authentication:** verifies who is using the session.
- **Device authentication:** verifies the endpoint possesses a registered credential/key or corresponding identity.
- **Device posture:** measures and evaluates endpoint security attributes.
- **Device attestation:** verifies configuration/state evidence against a specific trust anchor and mechanism.
- **Business authorization:** determines whether the principal may execute the action on the resource.
- **Session binding:** reduces the likelihood a session/token can be used from another device outside policy conditions.

Strong user authentication can coexist with weak device posture; a healthy device can belong to a user lacking resource permissions. **Both must be checked independently** along required paths.

## 3. Reference architecture model

A typical solution includes:

- **Device:** laptop/phone/workstation with agents or supporting OS features.
- **MDM/UEM:** system governing enrollment, policies, configurations, and compliance.
- **EDR/XDR:** supplies endpoint detection and response signals; specific assurance scope must be inspected.
- **Identity provider (IdP):** authenticates users/devices within supported scope and issues tokens/sessions.
- **Attestation verifier:** verifies hardware/firmware/OS evidence when used by architecture.
- **Policy Information Point (PIP):** aggregates and supplies verified posture/context to PDP.
- **Policy Decision Point (PDP):** evaluates policies by identity, device, and resource/action.
- **Policy Enforcement Point (PEP):** gateway, proxy, ZTNA broker, API/service, or application enforcement.
- **Protected resource:** API, database, storage, application, admin plane.
- **Audit/telemetry:** stores decisions, posture evidence references, changes, and incidents.

~~~mermaid
flowchart LR
    D["Employee device"] --> AG["MDM / UEM / EDR agents"]
    D --> IDP["Identity provider"]
    AG --> PIP["Device posture PIP"]
    ATT["Attestation verifier"] --> PIP
    INV["Device inventory / lifecycle"] --> PIP
    IDP --> PDP["Policy Decision Point"]
    PIP --> PDP
    RISK["Resource & session risk"] --> PDP
    D --> PEP["ZTNA / API Policy Enforcement Point"]
    PDP --> PEP
    PEP --> APP["Business application"]
    APP --> DB[("Protected data")]
    PEP --> AUD["Decision audit / monitoring"]
    PDP --> AUD
~~~

**Note on trust flow:** the PEP must not pull compliant status from a client-supplied HTTP header. It needs data from a verified source, over an appropriate channel/binding, under the active policy version.

### 3.1. Trust boundary table

| Boundary | What to verify | What can happen if it fails |
|---|---|---|
| Device -> MDM/UEM | Right device, valid agent/enrollment, protected channel | Spoofed device or untrusted signals |
| Device -> Attestation verifier | Signed evidence, nonce, freshness, device/key binding, measurement policy | Replay or attaching another device's evidence |
| MDM/EDR -> PIP | Provider system identity, data integrity, timestamp, version | Compliant flag forged or stale |
| PIP -> PDP | Trusted source attributes, policy, and error semantics | PDP uses improper data |
| IdP -> PDP/PEP | User identity, token issuer/audience/expiry, device/session link | Valid user token running from another device |
| PDP -> PEP | Decision integrity, policy version, TTL, and target binding | Stale/wrong-resource decision misapplied |
| PEP -> Resource | Non-bypassable enforcement; resource checks business permissions | Well-rated device still accesses cross-tenant data |
| Admin -> Device management | Admin appropriately authorized, operations audited | Attacker alters compliance rules to permissive |

### 3.2. Every path to a resource needs review

An API behind a ZTNA gateway may still expose:

- Dedicated internal network endpoints.
- Legacy VPNs.
- Admin APIs or support consoles.
- Direct database/storage access.
- Service-to-service calls.
- Exports/downloads or signed URLs.
- Batch/ETL jobs processing data on users' behalf.
- Browser plugins, mobile apps, or desktop apps using alternate flows.

If only the web UI checks device conditions while other API paths skip them, end-to-end device trust is unproven.

## 4. Device identity and enrollment

### 4.1. Device identifiers do not self-prove provenance

A device may have a serial number, asset ID, MDM enrollment ID, certificate subject, key identifier, or OS installation identifier. Any client-reported ID string can be copied/spoofed.

**Sufficiently trustworthy device identity** depends on how credentials are generated, distributed, and proven possessed. For example, a certificate bound to a private key protected inside a TPM/secure hardware can reduce key cloning risk if conditions are met. However:

- Certificates may be issued to the wrong subject.
- Keys may be misused on an already compromised device.
- A certificate may prove key possession only, not OS compliance.
- Exportable or uncontrolled backed-up keys can be copied.
- Device identities that change owners or lose management must be revoked.

### 4.2. Secure enrollment

An enrollment workflow should:

1. Verify the identity of the person/unit authorized to enroll devices.
2. Verify asset ownership and device type per policy.
3. Establish a protected channel to the management system.
4. Issue device identity or certificates via a controlled workflow.
5. When hardware support exists, generate device keys in hardware-protected storage per policy.
6. Install required configs and agents; apply policies immediately at enrollment.
7. Run baseline posture/attestation checks.
8. Mark eligible for corresponding resources only after passing checks.
9. Record owner, enrollment time, key/certificate reference, policy version, and evidence.
10. Handle failed enrollments, ownership transfers, and decommissioning.

**Enrollment tokens must not be indefinitely reusable credentials**, especially if anyone obtaining a token could enroll an unknown machine as a corporate device.

### 4.3. Device identity lifecycle

~~~mermaid
flowchart TD
    A["Asset onboarding / ownership check"] --> B["Enrollment & device identity"]
    B --> C["Baseline + attestation / posture"]
    C --> D{"Meets policy?"}
    D -- "No / unknown" --> Q["LIMITED / QUARANTINE / DENY"]
    D -- "Yes for resource tier" --> E["Access eligible, not automatically authorized"]
    E --> F["Continuous signal refresh"]
    F --> G{"Lost / stale / compromised / offboarded?"}
    G -- "No" --> E
    G -- "Yes" --> H["Restrict session, revoke identity and remediate"]
    H --> I["Re-enroll or decommission"]
    I --> C
    Q --> J["Fix posture / obtain new evidence"]
    J --> C
~~~

Offboarding must revoke certificates, enrollment, MDM authority, token/session bindings, and related grants. Removing a device from inventory while its certificate remains usable leaves an uncontrolled access path.

## 5. Types of device posture signals

**Posture** is a set of attributes describing risk-relevant endpoint state. Signals may come from the OS, security agents, MDM, firmware, or attestation. Never collapse everything into an opaque flag with unclear provenance.

| Signal | What the mechanism can support | Common limitations |
|---|---|---|
| **Management enrollment** | Device currently has a management record/profile | Enrollment does not guarantee agent check-ins or active enforcement |
| **OS version/patch level** | Version/patches reported by agent or management system | Reporting lag, vendor configs, zero-days still exist |
| **Disk encryption** | Disk encryption status and key recovery policy per source | Does not prove plaintext data does not exist in apps/sessions |
| **Secure boot / measured boot** | Evidence of boot chain/measurements when supported | Does not prove runtime remains uncompromised post-boot |
| **EDR/AV health** | Agent active, updated, and certain detection/risk states | Agents can be disabled/bypassed; detection is imperfect |
| **Firewall/configuration** | Host protection config per policy | Does not protect every network/application path |
| **Screen lock** | Screen-lock settings/enforcement | Does not stop session theft or remote compromise |
| **App integrity** | Certain app or runtime checks | Does not prove API caller is authorized for data |
| **Root/jailbreak detection** | Indicator of unauthorized system privilege changes | False positives/negatives and bypass possibilities exist |
| **Hardware-backed key** | Keys generated/held in hardware with specific attributes | Does not prove every process on the device is trustworthy |
| **Certificate status** | Credential issued and unrevoked per checked source | Does not cover patching/compliance/ownership |
| **Risk signal** | EDR/SOC sees anomalous behavior or incident | Absence of alerts does not prove safety |
| **Time/freshness** | Evidence collected close to decision time | Timestamps can be untrusted if source/binding is weak |

### 5.1. What does "management system reports compliant" mean?

An MDM/UEM can conclude **compliant** when policy-defined configuration attributes pass. This supports decisions, yet requires confirming:

- Which policy and version?
- Which checks ran?
- Which fields were actually measured vs. self-reported?
- When was the last check-in?
- Are there conflicting EDR/incident signals?
- Is the policy disabled or under an exception?
- Does compliant status apply to the device, user session, or app container?
- What happens if the device stays offline too long?

Never label `trusted=true` solely because a management system returns a state without policy version and freshness.

### 5.2. Signal independence

Three attributes fetched from the same compromised agent are not three independent sources of evidence. Conversely, hardware attestation, MDM status, and EDR threat signals improve cross-checking, yet still share dependencies like the OS, IdP, and management policies.

Assurance cases must document **sources and dependencies**, rather than counting green flags as absolute proof of trust.

## 6. Device attestation and what it can prove

**Attestation** is when a component supplies evidence of identity, configuration, or state using a mechanism and trust anchor verifiable by a verifier.

Example in a TPM-enabled environment:

- The device may hold hardware-bound keys/operations.
- The boot chain can record measurements of firmware/boot components.
- An attester produces evidence of measurements or claims.
- A verifier checks signatures, nonce, trust anchor, and compares evidence against reference values/policy.
- The outcome is an **attestation appraisal** with scope, timestamp, and conditions—not a blanket verdict that all software is clean.

### 6.1. Conceptual attestation flow

~~~mermaid
sequenceDiagram
    participant C as Client device
    participant V as Attestation verifier
    participant P as Policy decision point
    participant A as Protected application
    C->>V: Request challenge / nonce
    V-->>C: Nonce and evidence requirements
    C->>V: Signed evidence / claims / device-key proof
    V->>V: Verify chain, signature, nonce, reference values
    V-->>P: Appraisal + device binding + timestamp
    C->>A: Authenticated user/session request
    A->>P: Authorization + resource + device context
    P-->>A: Decision per risk and freshness
    A-->>C: Allowed / limited / denied
~~~

This diagram **does not assert a specific device/OS performs every step**. Platforms differ in attestation mechanisms and may lack required capabilities.

### 6.2. Nonces, replay, and binding

An attestation verifier must examine:

- Is evidence signed/authenticated from an accepted trust root?
- Is the challenge/nonce fresh and bound to the verification session?
- Are measurement claims complete and within checked scope?
- Can evidence be replayed from another device?
- Are keys/certificates/nonces bound to the exact device identity?
- Is device evidence bound to the **access session or token** via a trustworthy mechanism?
- Do reference values/policy versions match the device and environment?
- How are clocks, freshness, and distinguishing UNKNOWN/FAIL outcomes managed?

If an attacker steals valid evidence from device A and uses it for a session on device B, the system can still be fooled without proper **cryptographic binding**.

### 6.3. TPM, secure boot, and measured boot

- **Secure boot** can prevent unauthorized boot components from running per trust policy.
- **Measured boot** records boot-chain measurements per platform mechanism; verifiers need policies/reference values to appraise them.
- **TPM** can support key storage/attestation measurements and related operations.
- **Hardware-backed keys** can help protect private keys and prove possession.

Passing measured boot supports claims that specific boot states match expectations. It **does not prove runtime stays clean, no malware exists, no session hijack occurred, or the user was not phished**.

### 6.4. Mobile device attestation

Mobile devices may support OS or secure-hardware attestation mechanisms. However:

- Device identity/app integrity proof capabilities vary across platforms and versions.
- Some mechanisms attest **app** properties rather than full device posture.
- Apps on rooted/jailbroken devices may try to spoof or bypass local checks.
- Login-only device checks lose value as device state changes.
- Do not retain long-term device fingerprints beyond need without valid purpose/basis.

Assess a mechanism's limits before building an "attested = trusted" policy.

## 7. MDM, UEM, EDR, and their responsibilities

### 7.1. MDM/UEM

MDM/UEM typically supports:

- Enrollment and asset ownership.
- OS and profile configuration deployment.
- Patch/encryption/passcode policies.
- Certificate/credential lifecycle within supported scope.
- Compliance reporting and remote management.
- Wipe/retire within administrative scope.
- Supplying device states for conditional access.

With BYOD, UEM may manage a **work profile/app container** rather than the entire device. That limits what info and management actions apply. Never assume admins hold full control over personal devices.

### 7.2. EDR/XDR

EDR may provide:

- Agent health and version.
- Detection/incident risk indicators.
- Device isolation/quarantine within capabilities.
- Investigative telemetry.
- Threat posture signals to escalate or restrict access.

EDR does not replace MDM, nor prove malware absence simply because no alert fired. Inspect **agent tamper protection, heartbeat freshness, coverage, signal delay, and false-positive handling**.

### 7.3. Posture integration principles

- Never trust client-controlled headers/device statuses.
- Protect APIs and credentials between MDM/EDR and PIP.
- Store source, timestamp, policy version, device key, and state.
- Distinguish `COMPLIANT`/`NON_COMPLIANT`/`UNKNOWN`/`OFFLINE`/`REVOKED`.
- Define conflict resolution: does EDR high-risk override MDM compliant?
- Reconcile when devices change owners, reinstall OS, or re-enroll.
- Audit compliance policy modifications and admin overrides.
- Alert when feeds disconnect or data becomes stale.

## 8. Managed, unmanaged, BYOD, contractor, and kiosk devices

### 8.1. Managed corporate devices

Typically have asset inventory, MDM/UEM, certificates, patch policies, EDR, and remote revocation capability. This can provide higher assurance, yet does not eliminate application, user identity, or session risks.

### 8.2. BYOD

Models may include:

- Browser access to low-sensitivity data.
- Managed mobile work profiles/containers.
- Application-level protections.
- Remote browser isolation/VDI.
- Download/export restrictions.
- Short sessions and step-up authentication.

**Never over-collect personal data from BYOD owners** merely to enforce security controls. Clearly disclose telemetry types, management scope limits, and what data is wiped on offboarding.

### 8.3. Unmanaged contractor devices

Contractors may use machines outside corporate management. Policies may opt for **limited browser access, VDI, or temporarily issued devices** for sensitive resources. Contracts do not prove posture; a mechanism to verify or constrain access is needed.

### 8.4. Shared kiosks

Kiosks can hold strong device identity without tying to a single user. Require session isolation, logout/cleanup, screen privacy, local storage controls, and user authentication. Never use "device compliant" as an excuse to skip user verification.

### 8.5. IoT/OT

Specialized devices may lack standard MDM/EDR support or frequent patching due to availability constraints. They may need device identity, network microsegmentation, allowlisted protocols, monitoring, and compensating controls. Do not mark `COMPLIANT` by faking absent OS signals; policies need a separate assurance profile for such devices.

## 9. Sessions and tokens: is device trust bound to requests?

A common gap: a user logs in on a managed laptop, the IdP confirms compliant device and issues a bearer token. If stolen, that token can be replayed from another machine unless sender constraints or suitable risk detections exist.

Distinguish:

- **Device registration:** device has a record.
- **Device proof-of-possession:** device or client proves credential possession.
- **Session binding:** session/token is bound to a trustworthy key or context.
- **Continuous posture:** device state continues to be checked after token issuance.
- **Business authorization:** user/subject must still hold resource permissions.

### 9.1. Sender-constrained tokens and mTLS/DPoP

Depending on platform, **mTLS-bound access tokens** or **DPoP** can help curb access token replay on clients lacking the corresponding key. However:

- They **do not by themselves prove OS posture**.
- If an attacker controls the client itself or signing key, tokens can still be abused.
- Browsers, native apps, and gateways vary in binding support.
- Token issuer, audience, scope, expiry, key binding, and server-side checks must all be verified.
- Device identities and key material can rotate mid-session, requiring lifecycle and revocation handling.

Never claim "DPoP proves the device is safe" or "mTLS equals MDM compliant."

### 9.2. TOCTOU and session lifetime

**Time-of-check/time-of-use** occurs when posture passes at T1 yet the device changes before T2 while cached results stay in use.

Define:

1. When is device posture checked?
2. How long do results remain valid per risk tier?
3. Are signals pushed when EDR spots threats or MDM loses heartbeat?
4. When a user switches devices, are tokens/cookies still accepted?
5. Does policy re-evaluate on sensitive actions like exports/admin?
6. When posture is UNKNOWN due to management outage, how does the PEP behave?
7. Can active sessions/grants be terminated within acceptable time?

Some architectures can only mitigate via **short token lifetimes, reauthentication, and refresh checks**, unable to instantaneously revoke every token. Assurance must state real limits.

## 10. Device trust policies by resource risk level

Instead of one global flag, define **resource tiers** and device criteria.

| Resource tier | Illustrative requirements | When signals are missing or fail |
|---|---|---|
| **Public** | Device trust not required for access; abuse protections remain | Serve per public policy |
| **Low** | User authenticated, valid resource permissions | May limit features/downloads if device unverified |
| **Medium** | Managed or containerized access, fresh posture, and fitting policies | `STEP_UP`, `LIMITED`/VDI, or `DENY` per risk |
| **High** | Managed, identity/session binding, compliant posture, threat signal check; attestation if mandated | `DENY` sensitive actions lacking sufficient evidence |
| **Critical admin** | High controls + privileged session, MFA/approval, and continuous monitoring | Fail-safe, authorized emergency workflow if needed |

These are **illustrative policy profiles**. No 5- or 10-minute freshness interval is universally standard. Organizations derive thresholds from **threat models, risk tolerance, signal capability, and impact**.

### 10.1. Access outcomes to distinguish

| Outcome | Interpretation | What must not happen |
|---|---|---|
| **ALLOW_FULL** | Meets device conditions for defined actions, alongside independent authorization | Do not extrapolate to admin rights or all resources |
| **ALLOW_LIMITED** | Access only low-sensitivity functions or via restricted environment | Do not allow exports/admin |
| **STEP_UP** | Needs additional user auth, device verification, or approval | Do not treat step-up as device compliant |
| **QUARANTINE** | Permits only remediation/updates/check-ins per policy | Never let quarantine routes reach production data |
| **DENY** | Fails conditions or carries prohibited risk signals | Do not fall back to legacy VPN paths |
| **REVIEW_REQUIRED** | Incomplete or conflicting data | Never turn `UNKNOWN` into `ALLOW` via code bugs |

### 10.2. Freshness must use trusted sources

For example, posture carries an MDM-signed/verified timestamp. The PDP must evaluate freshness using trusted server time and policy version, never client-asserted timestamp strings.

For sensitive resources, stale posture may trigger `DENY`; for low-sensitivity use cases, `LIMITED`/step-up may fit. This must be **predefined**, never patched in via fail-open exceptions during production outages.

### 10.3. Conflicting signals

Suppose MDM reports compliant while EDR reports the device isolated. Good policy does not pick the best state via logical OR. Use risk-based precedence: compromise or `REVOKED` signals from authoritative sources must block access regardless of MDM compliance.

Likewise, boot attestation passing does not override runtime malware detection. **Signals describe different properties.**

## 11. Device trust threat modeling

| Threat / misuse | Scenario | Consequence | Controls to evaluate |
|---|---|---|---|
| **Spoofed device ID** | Client submits a corporate laptop's ID | Bypasses device policy | Identity credentials, mTLS/PoP, source verification |
| **Stolen bearer token** | Token taken from managed device used elsewhere | Unauthorized access | Sender constraints, short TTL, risk detection |
| **Stale compliance** | MDM loses heartbeat yet still reports trusted | Outdated devices allowed | Freshness limits, `UNKNOWN` handling |
| **Attestation replay** | Old evidence from device A used on B | Spoofs attested signal | Nonces, binding, verifier policies |
| **Compromised agent** | Endpoint fakes EDR healthy | Wrong posture | Independent signals, tamper protection, monitoring |
| **Management account compromise** | Attacker alters compliance rules | Mass broad access | PAM/SoD/change control/auditing |
| **Certificate misuse** | Device credential unrevoked after loss | Other devices or attackers use it | Key lifecycle, loss response, session revocation |
| **PEP bypass** | Direct API/legacy VPN skips device checks | Access despite PDP | Access-path inventory and layered enforcement |
| **Cross-tenant access** | Compliant device, yet principal reads another tenant | Data leakage | Independent resource authorization |
| **False quarantine** | Faulty signal blocks many machines | Availability/operational harm | Safe degraded modes, retries, appeals process |
| **Overcollection** | Device monitoring gathers excessive private data | Privacy harm | Purpose limitation, minimization, and access controls |
| **Offline grace abuse** | Unchecked offline devices get indefinite grace | Uncontrolled devices persist | Risk-based offline windows and expiry |
| **TOCTOU** | Device passed posture at login then degraded | Session persists despite risk | Re-evaluation, token/session controls |
| **Supply-chain compromise** | Agent/firmware policy or update altered | Untrusted attestation/compliance | Provenance, change control, verification |

### 11.1. Never treat all False Positives as harmless

Denying every `UNKNOWN` case protects confidentiality yet can disrupt emergency response, healthcare operations, or incident handling. Policies must balance **confidentiality, integrity, availability, and recoverability**, providing monitored remediation/exception paths without discarding security on errors.

## 12. Lifecycle of detecting and remediating non-compliant devices

A device losing compliance does not always warrant immediate remote wipe or full isolation. Playbooks should align with severity:

1. Receive `NON_COMPLIANT`, `REVOKED`, `LOST`, `COMPROMISED`, or `UNKNOWN` events from trusted sources.
2. Verify device identity, signal, and timestamp.
3. Identify active resources/sessions on the device.
4. Apply policy: `DENY`, `LIMITED`, `STEP_UP`, or `QUARANTINE` per risk.
5. Revoke or downgrade sessions/credentials within architectural bounds.
6. Deliver remediation instructions: updates, encryption, agent repair, or security inspection.
7. Avoid disclosing sensitive details in error/guidance messages.
8. Re-check posture after remediation; never trust self-reported fixes.
9. Log audits and re-enablement evidence; review incident if compromise is possible.
10. If lost/reassigned, perform revocation and decommissioning.

### 12.1. Quarantine must be a restricted zone

A quarantined device may need access to update/MDM/help-desk systems. However, it **must not keep calling production data APIs** merely because network routes exist.

Quarantine controls must test:
- Allowed remediation destinations.
- Blocked sensitive resources.
- No direct paths via legacy VPNs/CDNs/APIs.
- No automatic escape from quarantine when agents stop reporting.
- Expiry/owners for exceptions and recovery.

### 12.2. Offboarding or lost devices

A lost machine is not merely a compliance issue; it may require:

- Marking `LOST`/`REVOKED` in inventory.
- Revoking device certificate/key references per supported process.
- Revoking user sessions/tokens and refresh credentials as needed.
- Reviewing recent access and synced/offline data.
- Classifying incident or privacy impact if sensitive data is present.
- Remote wipe when capable and authorized, without assuming wipe succeeded while offline.
- Closing handling only when remaining evidence/limitations are documented.

## 13. Device trust as part of defense in depth

Sensitive resources must not rely solely on a single "compliant device = ALLOW" layer.

### 13.1. Complementary protective layers

| Layer | Role | Evidence |
|---|---|---|
| **Identity** | Authenticate users/workloads | IdP/token verification, auth logs |
| **Device** | Assess binding, management, posture, attestation | MDM/EDR/attestation results, freshness |
| **Session** | Continuous conditions and downgrade/revoke capability | Token policies, session management tests |
| **Authorization** | Subject allowed action on specific resource | RBAC/ABAC/ReBAC, tenant isolation tests |
| **Application** | Business approvals, validation, misuse prevention | Negative operation tests |
| **Data** | Encryption, minimization, download/export controls | Configs, access controls, DLP/rights tests |
| **Network** | Restrict paths and lateral movement | Segmentation/PEP bypass tests |
| **Operations** | Incidents, monitoring, patching, key/device lifecycle | Audits, runbooks, response exercises |

A "trusted" device can support an access grant, yet is never a **system-wide pass**. When risk signals rise, privileges can drop even on managed devices.

### 13.2. Device-aware least privilege

An unmanaged device might still read restricted information if policy allows, but never gain bulk export privileges. A managed/compliant device can still perform only actions permitted by **principal and resource policies**.

Hence, **device trust is an additional prerequisite, never a grant of business permissions**.

## 14. Device trust and privacy

Collecting posture creates personal metadata about devices and users. Signals like installed app lists, locations, networks, hardware IDs, or behavioral telemetry can be sensitive.

PIA/privacy reviews should ask:

- What is the purpose of each device telemetry field?
- Can pass/fail policy conclusions be collected instead of full app inventories?
- Is precise geolocation truly needed?
- Who can access raw posture data and for how long?
- How are employees/BYOD owners informed about management and collection scope?
- Is security assessment data separated from productivity monitoring or advertising?
- Can pseudonymous references and controlled lookups replace cross-service device fingerprints?
- When devices unenroll or employees depart, under what schedule is telemetry retained/deleted?
- Do appeal/remediation workflows prevent unnecessary harm from False Positives?

**Zero Trust does not demand harvesting all extractable data from devices.** Privacy-aware telemetry should suffice for evidence-backed decisions while limiting collection, sharing, and retention to stated purposes.

## 15. Java 17: risk- and verified-data-driven device trust policy

The following example illustrates a pure Java **policy decision** class, interacting neither directly with MDM, IdP, nor TPM. It accepts only a `VerifiedDeviceAccess` assembled server-side from trusted sources. Never deserialize this object directly from client JSON.

In the hypothetical scenario:

- **HIGH** covers sensitive actions like customer data export or admin.
- **LOW** covers low-sensitivity actions already approved by application authorization.
- **REVOKED** or **NON_COMPLIANT** devices are denied per this illustrative policy.
- **HIGH** resources get `ALLOW_FULL` only with device–session binding, management, compliant posture, attestation, and sufficiently fresh evidence.
- **LOW** resources may get `ALLOW_LIMITED` when posture is unverified yet the principal is authenticated/authorized without veto signals. `LIMITED` must map at the PEP to a **restricted action/data set**, never treated as full access.
- Maximum posture age **10 minutes** and clock skew **30 seconds** are illustrative numbers demonstrating validation, not mandatory Zero Trust standards.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum DeviceManagement {
    MANAGED, UNMANAGED, UNKNOWN
}

enum DevicePosture {
    COMPLIANT, NON_COMPLIANT, UNKNOWN
}

enum ResourceRisk {
    LOW, HIGH
}

enum DeviceDecision {
    ALLOW_FULL, ALLOW_LIMITED, DENY, REVIEW_REQUIRED
}

record VerifiedDeviceAccess(
        String subjectId,
        String subjectTenant,
        String resourceTenant,
        boolean userAuthenticated,
        boolean resourceAuthorized,
        String deviceId,
        String sessionBoundDeviceId,
        DeviceManagement management,
        DevicePosture posture,
        boolean attestationVerified,
        boolean deviceRevoked,
        Instant postureObservedAt,
        ResourceRisk resourceRisk) {}

final class DeviceTrustPolicy {
    private static final Duration MAX_POSTURE_AGE =
            Duration.ofMinutes(10);
    private static final Duration CLOCK_SKEW =
            Duration.ofSeconds(30);

    private DeviceTrustPolicy() {}

    static DeviceDecision evaluate(
            VerifiedDeviceAccess access,
            Instant now) {

        if (access == null || now == null
                || access.resourceRisk() == null
                || access.management() == null
                || access.posture() == null
                || access.subjectId() == null
                || access.subjectId().isBlank()
                || access.subjectTenant() == null
                || access.subjectTenant().isBlank()
                || access.resourceTenant() == null
                || access.resourceTenant().isBlank()) {
            return DeviceDecision.REVIEW_REQUIRED;
        }

        // Device posture cannot grant business authorization.
        if (!access.userAuthenticated()
                || !access.resourceAuthorized()
                || !Objects.equals(
                    access.subjectTenant(),
                    access.resourceTenant())) {
            return DeviceDecision.DENY;
        }

        // A confirmed revocation or failed posture overrides
        // a previously passing compliance assessment.
        if (access.deviceRevoked()
                || access.posture()
                        == DevicePosture.NON_COMPLIANT) {
            return DeviceDecision.DENY;
        }

        boolean hasDeviceProof =
                access.deviceId() != null
                && !access.deviceId().isBlank()
                && access.sessionBoundDeviceId() != null
                && !access.sessionBoundDeviceId().isBlank();

        // If both identities are present, mismatch is suspicious.
        if (hasDeviceProof && !Objects.equals(
                access.deviceId(),
                access.sessionBoundDeviceId())) {
            return DeviceDecision.DENY;
        }

        boolean postureFresh =
                access.postureObservedAt() != null
                && !access.postureObservedAt()
                        .isAfter(now.plus(CLOCK_SKEW))
                && !access.postureObservedAt()
                        .isBefore(now.minus(MAX_POSTURE_AGE));

        boolean satisfiesHighAssurance =
                hasDeviceProof
                && postureFresh
                && access.management() == DeviceManagement.MANAGED
                && access.posture() == DevicePosture.COMPLIANT
                && access.attestationVerified();

        if (access.resourceRisk() == ResourceRisk.HIGH) {
            return satisfiesHighAssurance
                    ? DeviceDecision.ALLOW_FULL
                    : DeviceDecision.DENY;
        }

        return satisfiesHighAssurance
                ? DeviceDecision.ALLOW_FULL
                : DeviceDecision.ALLOW_LIMITED;
    }
}
~~~

### 15.1. Boundaries of the example

The function above **does not perform authentication or remote attestation**. Prerequisites must be guaranteed by other components:

- **subjectId, userAuthenticated:** sourced from IdP/verified authentication context.
- **resourceAuthorized:** result of resource-level authorization on the specific action, never a client-sent flag.
- **subjectTenant/resourceTenant:** retrieved from authoritative sources and record ownership.
- **deviceId/sessionBoundDeviceId:** derived from cryptographically verified device proof-of-possession/session binding; merely comparing two client-sent strings is **insufficient**.
- **management/posture:** from MDM/UEM/EDR with verified provenance, policy version, and freshness.
- **attestationVerified:** appraised outcome from a trusted verifier for the requested scope, not any arbitrary signature check.
- **deviceRevoked:** authoritative status from registry/revocation feed; must update promptly.
- **resourceRisk:** from organizational resource catalogue or policy, never allowing callers to downgrade `HIGH` to `LOW`.
- **now:** sourced from a controlled server clock, never a self-reported device timestamp.

To avoid wrong conclusions, **`ALLOW_FULL` in this function only satisfies the example's device trust condition**—never infer blanket permission for all actions. PEPs must still enforce business authorization, scope, and other controls. Likewise, **`ALLOW_LIMITED`** is meaningful only if a restricted list of actions and data classes is explicitly enforced.

### 15.2. JUnit 5: testing permission and fail-safe paths

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class DeviceTrustPolicyTest {
    private static final Instant NOW =
            Instant.parse("2026-11-28T00:00:00Z");

    private static VerifiedDeviceAccess full(ResourceRisk risk) {
        return new VerifiedDeviceAccess(
                "user-42", "tenant-A", "tenant-A",
                true, true,
                "device-100", "device-100",
                DeviceManagement.MANAGED,
                DevicePosture.COMPLIANT,
                true, false, NOW.minusSeconds(30), risk);
    }

    @Test
    void permitsHighRiskOnlyWithFreshTrustedContext() {
        assertEquals(DeviceDecision.ALLOW_FULL,
                DeviceTrustPolicy.evaluate(
                        full(ResourceRisk.HIGH), NOW));
    }

    @Test
    void deniesHighRiskOnStalePosture() {
        var stale = new VerifiedDeviceAccess(
                "user-42", "tenant-A", "tenant-A",
                true, true, "device-100", "device-100",
                DeviceManagement.MANAGED,
                DevicePosture.COMPLIANT,
                true, false, NOW.minusSeconds(3600),
                ResourceRisk.HIGH);
        assertEquals(DeviceDecision.DENY,
                DeviceTrustPolicy.evaluate(stale, NOW));
    }

    @Test
    void deniesHighRiskOnUnmanagedDevice() {
        var unmanaged = new VerifiedDeviceAccess(
                "user-42", "tenant-A", "tenant-A",
                true, true, "device-100", "device-100",
                DeviceManagement.UNMANAGED,
                DevicePosture.UNKNOWN,
                false, false, NOW,
                ResourceRisk.HIGH);
        assertEquals(DeviceDecision.DENY,
                DeviceTrustPolicy.evaluate(unmanaged, NOW));
    }

    @Test
    void limitsLowRiskWhenDeviceIsNotVerified() {
        var limited = new VerifiedDeviceAccess(
                "user-42", "tenant-A", "tenant-A",
                true, true, null, null,
                DeviceManagement.UNMANAGED,
                DevicePosture.UNKNOWN,
                false, false, null,
                ResourceRisk.LOW);
        assertEquals(DeviceDecision.ALLOW_LIMITED,
                DeviceTrustPolicy.evaluate(limited, NOW));
    }

    @Test
    void deniesConfirmedNonCompliantDevice() {
        var unhealthy = new VerifiedDeviceAccess(
                "user-42", "tenant-A", "tenant-A",
                true, true, "device-100", "device-100",
                DeviceManagement.MANAGED,
                DevicePosture.NON_COMPLIANT,
                true, false, NOW,
                ResourceRisk.LOW);
        assertEquals(DeviceDecision.DENY,
                DeviceTrustPolicy.evaluate(unhealthy, NOW));
    }

    @Test
    void deniesRevokedDevice() {
        var revoked = new VerifiedDeviceAccess(
                "user-42", "tenant-A", "tenant-A",
                true, true, "device-100", "device-100",
                DeviceManagement.MANAGED,
                DevicePosture.COMPLIANT,
                true, true, NOW,
                ResourceRisk.HIGH);
        assertEquals(DeviceDecision.DENY,
                DeviceTrustPolicy.evaluate(revoked, NOW));
    }

    @Test
    void deniesWrongDeviceBinding() {
        var swapped = new VerifiedDeviceAccess(
                "user-42", "tenant-A", "tenant-A",
                true, true, "device-100", "device-999",
                DeviceManagement.MANAGED,
                DevicePosture.COMPLIANT,
                true, false, NOW,
                ResourceRisk.HIGH);
        assertEquals(DeviceDecision.DENY,
                DeviceTrustPolicy.evaluate(swapped, NOW));
    }

    @Test
    void deniesCrossTenantEvenOnCompliantDevice() {
        var crossTenant = new VerifiedDeviceAccess(
                "user-42", "tenant-A", "tenant-B",
                true, true, "device-100", "device-100",
                DeviceManagement.MANAGED,
                DevicePosture.COMPLIANT,
                true, false, NOW,
                ResourceRisk.HIGH);
        assertEquals(DeviceDecision.DENY,
                DeviceTrustPolicy.evaluate(crossTenant, NOW));
    }

    @Test
    void deniesWhenUserIsNotAuthorized() {
        var unauthorized = new VerifiedDeviceAccess(
                "user-42", "tenant-A", "tenant-A",
                true, false, "device-100", "device-100",
                DeviceManagement.MANAGED,
                DevicePosture.COMPLIANT,
                true, false, NOW,
                ResourceRisk.HIGH);
        assertEquals(DeviceDecision.DENY,
                DeviceTrustPolicy.evaluate(unauthorized, NOW));
    }

    @Test
    void requiresReviewForUnknownCriticalContext() {
        assertEquals(DeviceDecision.REVIEW_REQUIRED,
                DeviceTrustPolicy.evaluate(null, NOW));
        assertEquals(DeviceDecision.REVIEW_REQUIRED,
                DeviceTrustPolicy.evaluate(
                        full(ResourceRisk.HIGH), null));
    }
}
~~~

Unit tests prove only the **hypothetical policy logic**. They do not prove MDM/EDR, attestation, IdP, or PEP actually pass accurate data. Real systems require integration and end-to-end tests across **browsers, native apps, gateways, APIs, service meshes, refresh tokens, and direct resource access**.

### 15.3. Signs of poorly designed tests

A test constructing an object with a valid `deviceId` and receiving `ALLOW` proves only the equality check. It does not test whether an attacker can **spoof that ID**.

A test passing `FULL` when `attestationVerified=true` likewise does not prove the attestation verifier actually validates hardware trust chains. Test **invalid signatures, wrong issuers/trust anchors, wrong nonces, wrong device keys, wrong policy references, replay, and expired appraisals** at the verifier/integration layer.

## 16. Sample device trust policy in YAML

The template below depicts **policy content for review**, not a live configuration for a specific IdP/MDM/vendor.

~~~yaml
policy_id: "ZTA-DEVICE-TRUST-006"
policy_version: "2.1"
owner: "<security-access-owner>"
environment: "production"
default_decision: "DENY"
scope:
  applications: ["finance-portal", "finance-api"]
  high_risk_actions:
    - "pii.export"
    - "finance.admin"
    - "billing.approve"
  low_risk_actions:
    - "dashboard.read-limited"
device_evidence:
  accepted_sources:
    - "approved-mdm"
    - "approved-edr"
    - "approved-attestation-verifier"
  require_source_authentication: true
  require_device_session_binding: true
  reject_client_supplied_trust_flag: true
  freshness:
    high_risk_max_age_seconds: 600  # internal example, not a standard
    accepted_clock_skew_seconds: 30
  negative_signal_precedence:
    - "REVOKED"
    - "COMPROMISED"
    - "NON_COMPLIANT"
high_risk:
  require:
    - "user_authenticated"
    - "resource_authorized"
    - "tenant_match"
    - "managed_device"
    - "posture_compliant"
    - "fresh_device_evidence"
    - "attestation_verified_when_supported_by_profile"
    - "session_bound_device_identity"
  on_unknown: "DENY"
low_risk:
  require:
    - "user_authenticated"
    - "resource_authorized"
  unverified_device_result: "ALLOW_LIMITED"
  limited_actions: ["dashboard.read-limited"]
  prohibited_while_limited:
    - "data.export"
    - "admin.write"
    - "offline_download"
session:
  reevaluate_on:
    - "new_high_risk_action"
    - "new_or_revoked_device_identity"
    - "critical_edr_or_mdm_signal"
    - "posture_expiration"
  revoke_or_restrict_on_compromise: true
exception:
  approval_required: true
  owner_required: true
  scope_required: true
  expiry_required: true
  audit_required: true
assurance:
  required_evidence:
    - "source_and_appraisal_provenance"
    - "pep_policy_version"
    - "negative_test_results"
    - "device_offboarding_and_revoke_test"
    - "runtime_decision_samples"
~~~

**Note:** the field name `attestation_verified_when_supported_by_profile` shows policies must categorize device profiles. If a device type lacks reliable attestation, never fake `PASS`; block `HIGH` or apply an approved compensating control. Having a requirement in text does not guarantee the engine enforces it.

## 17. Case study: Zero Trust access for a financial reporting system

Assume the reporting platform comprises:

- **Finance portal** accessed via browser.
- **Finance API** serving dashboards, reports, and exports.
- **IdP** authenticating users and sessions.
- **MDM/UEM** providing management/patch/encryption status.
- **EDR** providing agent status and alerts.
- **Attestation verifier** applied to supported device profiles.
- **ZTNA gateway** acting as edge PEP.
- **Service policy layer** and **database authorization** protecting resources.
- **Device registry** managing enrollment, certificates, ownership, and revocation.

Resources have three illustrative tiers: viewing aggregated dashboards (**LOW**), reading internal report contents (**MEDIUM**), and exporting PII tables (**HIGH**).

### 17.1. Three devices in the same organization

| Attribute | Device A | Device B | Device C |
|---|---|---|---|
| Ownership | Corporate laptop | Corporate laptop | Personal laptop |
| Enrollment | Managed | Managed | Unmanaged |
| MDM posture | Compliant, fresh | Compliant but 3 days since check-in | No source |
| EDR | Healthy, fresh | Agent offline | Unknown |
| Device key binding | Verified | Unverified on current session | None |
| Attestation | Passed within policy scope | No fresh result | Unsupported in flow |
| User authentication | Passed | Passed | Passed |
| Resource authorization | Passed for dashboard/export | Passed for dashboard/export | Passed for limited dashboard |
| Device conclusion for HIGH | Eligible if all layers pass | Do not `ALLOW_FULL` from old status | Fails HIGH profile |
| Device conclusion for LOW | Can `ALLOW_FULL` | Can `LIMITED`/`STEP_UP` per policy | Can `LIMITED` per policy |

Device A **is not automatically permitted to export** if the user lacks export rights or tenant mismatches. Device B cannot cite an old MDM compliant status as current posture evidence. Device C may serve `LOW` flows if the organization designs limited access, yet cannot escalate to `HIGH` by self-reporting a device ID.

### 17.2. Decision analysis across three operations

**Scenario 1 — Viewing a standard business dashboard**

An authorized user uses BYOD with strong authentication but no MDM. The organization may choose `LIMITED`: displaying aggregated data only without export. PEPs must check the actual operation—not merely hide the download button in the UI.

**Scenario 2 — Exporting customer data**

User holds the export role, yet device EDR reports `COMPROMISED`. Policy must deny or isolate; holding export permission never overrides a compromised signal. Also protect download APIs, signed URLs, and storage paths so PEPs cannot be bypassed.

**Scenario 3 — Production administrative access**

Managed and attested device, privileged user. Still requires MFA/step-up, approval, JIT/JEA, session monitoring, and SoD per risk. Device trust is only **one verifiable prerequisite**, not a replacement for privileged access governance.

### 17.3. Assessing risk when device status changes mid-session

A user establishes a session from Device A. Ten minutes later, EDR detects a severe event and flags it compromised. Determine:

- How long does the signal take to reach PIP?
- How long does PDP cache prior decisions?
- Does PEP know session/device binding to restrict immediately?
- Can issued refresh tokens and access tokens keep working?
- Are queued export requests halted?
- Do legacy API paths still accept old tokens?
- Do SOC/app owners receive alerts correlated to the specific session?

Assurance must measure time from event to **effective restriction**, not just when the MDM dashboard updates a table.

## 18. Risk -> Requirement -> Control -> Test -> Evidence

A SECURITY_SECURITY_ASSURANCE program needs traceability from risk scenarios to evidence.

| Risk ID | Requirement | Control | Test/assessment | Evidence |
|---|---|---|---|---|
| **RISK-DT-01**: client spoofs device ID | REQ-DT-01: device identity must be verified, session-bound | CTRL-DT-01: device key/cert proof | Wrong-device binding, forged ID tests | Enrollment, binding configs, negative results |
| **RISK-DT-02**: stale posture | REQ-DT-02: signals must have resource-risk-appropriate freshness | CTRL-DT-02: freshness gate | Stale MDM/EDR heartbeat tests | Source timestamps, policy versions, PDP decisions |
| **RISK-DT-03**: revoked device still uses tokens | REQ-DT-03: access restricted/revoked after relevant events | CTRL-DT-03: revocation/session controls | Lost-device + replay tests | Registry, revocation records, PEP retests |
| **RISK-DT-04**: attacker replays attestation | REQ-DT-04: verifier checks nonce, signature, and binding | CTRL-DT-04: attestation appraisal | Reused nonce, wrong trust anchor/device tests | Verifier configs, test evidence |
| **RISK-DT-05**: EDR flags compromise while MDM passes | REQ-DT-05: conflict precedence protects high risk | CTRL-DT-05: negative signal override | MDM PASS + EDR HIGH tests | Policy outcomes, alert correlation |
| **RISK-DT-06**: API bypasses gateway | REQ-DT-06: no unverified resource entry paths | CTRL-DT-06: layered PEP/access-path inventory | Direct API/storage/VPN tests | Network/API configs and negative results |
| **RISK-DT-07**: BYOD over-collected | REQ-DT-07: minimize device telemetry | CTRL-DT-07: privacy-aware collection | Data field reviews, retention tests | PIA, inventory, ingestion schemas |
| **RISK-DT-08**: admin alters compliance policy | REQ-DT-08: policy admins have least privilege and change control | CTRL-DT-08: SoD/PAM/auditing | Unauthorized policy edit/rollback tests | Approvals, audits, and config diffs |
| **RISK-DT-09**: no remediation path | REQ-DT-09: non-compliance handled under control | CTRL-DT-09: quarantine and re-enrollment | Isolation/recovery workflow tests | Tickets, state transitions, retests |
| **RISK-DT-10**: healthy device, unauthorized user | REQ-DT-10: device never grants business authorization | CTRL-DT-10: resource-level policies | Wrong tenant/action tests | Authz logs, integration tests |

Each ID is an internal lesson example. Specific criteria must be defined by the organization per resource, obligations, and risk assessment. **No single universal freshness value suffices for all applications.**

## 19. Device trust test matrix

Design reviews must accompany testing across realistic paths. Never run penetration or fault tests on production outside authorized scope.

| Test ID | Scenario | Expected outcome | Suitable evidence |
|---|---|---|---|
| **TEST-DT-01** | Managed, compliant, fresh, bound; user authorized for HIGH | Eligible for `ALLOW_FULL` per policy | Request, device appraisal, PEP decision |
| **TEST-DT-02** | Device meets posture, yet user lacks resource role | `DENY` | Authz negative test |
| **TEST-DT-03** | Tenant A user requests tenant B data | `DENY` | Cross-tenant E2E |
| **TEST-DT-04** | Client sends self-asserted `deviceTrusted=true` | Ignored/rejected independently | API header spoof test |
| **TEST-DT-05** | Device B uses forged device ID/certificate of A | Fails identity/session binding | Wrong key/device test |
| **TEST-DT-06** | Attestation evidence replayed | Rejected per nonce/freshness policy | Verifier test |
| **TEST-DT-07** | Invalid attestation signature | Rejected | Crypto verifier test |
| **TEST-DT-08** | Attestation from non-policy trust anchor | Rejected or `REVIEW` | Trust-chain negative test |
| **TEST-DT-09** | Stale MDM posture for HIGH action | `DENY` | Clock/freshness test |
| **TEST-DT-10** | EDR reports `COMPROMISED`, MDM still `COMPLIANT` | `DENY`/quarantine per precedence | Conflict test |
| **TEST-DT-11** | Device loses management enrollment | Loses HIGH access | Offboarding/unenrollment |
| **TEST-DT-12** | Device marked `LOST`/`REVOKED` | Session/token restricted per objective | Revocation E2E |
| **TEST-DT-13** | Token copied from device A to B | Fails session-bound policy | Token replay/binding test |
| **TEST-DT-14** | Device MDM offline, provider signal `UNKNOWN` | Does not fail open for HIGH | Outage/failure injection |
| **TEST-DT-15** | Valid BYOD lacking signals for LOW | `LIMITED` if policy allows; no export | Limited-mode E2E |
| **TEST-DT-16** | `LIMITED` client calls export endpoint directly | `DENY` | PEP + backend authorization |
| **TEST-DT-17** | Quarantined client calls remediation URL | Only remediation path permitted | Network/app policy test |
| **TEST-DT-18** | Quarantined client uses legacy VPN/API | Cannot bypass | Access-path review |
| **TEST-DT-19** | Posture degrades after user login | Decision re-evaluated within committed window | Time-to-restriction measurement |
| **TEST-DT-20** | Valid certificate without compliant posture | Certificate does not elevate to device compliant | Independent signal test |
| **TEST-DT-21** | Admin shifts policy from deny to permissive | Approval/alert/change evidence intact | PAM/SoD test |
| **TEST-DT-22** | Re-enrollment of different device with same asset ID | Does not inherit stale trust improperly | Device lifecycle test |
| **TEST-DT-23** | MDM timestamp anomalously in the future | Not treated as fresh by default | Clock-skew test |
| **TEST-DT-24** | Browser/native/desktop apps have distinct paths | All paths face matching rules or controlled exceptions | Channel coverage |
| **TEST-DT-25** | Device trust signals logged to audit | Does not leak raw telemetry/unnecessary PII | Privacy/log inspection |
| **TEST-DT-26** | New policy tightens HIGH criteria | Runtime and cached decisions follow new version | Rollout/drift test |

### 19.1. Distinguishing positive, negative, and failure-path tests

- **Positive:** compliant devices and authorized users accomplish legitimate tasks.
- **Negative:** fake IDs, wrong tenants, stolen tokens, revoked devices, stale posture, or missing authorization are denied.
- **Failure path:** MDM/EDR/IdP/PIP/PDP failures, clock skew, stale caches, or audit pipeline outages follow policy.
- **Lifecycle:** enroll, patch, re-enroll, ownership transfer, lost, revoke, and retire.
- **Operations:** during a period, are anomalous decisions, incidents, exceptions, and remediation tracked/closed with evidence?

A passing test proves only what was tested in that specific environment/version. Never generalize that policy works across every device and access path.

### 19.2. Safe testing with sensitive data

Use authorized test principals, devices, and datasets. Never attempt unauthorized token theft or bypassing real user machines. In production, prefer controlled canary/synthetic identities or config and log inspections; destructive tests, mass revocations, forced quarantines, and firmware attestation checks require planning to avoid operational disruption.

## 20. Evidence for Device trust: more than "MDM compliant"

A credible evidence set must bind to **claim, scope, version, environment, and timestamp**.

| Evidence type | Examples | Quality questions |
|---|---|---|
| **Inventory** | Device ID, owner, type, status, managed domain | Are all in-scope devices/sessions covered? |
| **Enrollment** | Certificate issuance, registration approvals, key attributes | Was identity created/issued properly? |
| **Attestation** | Verifier result, trust anchor, nonce, measurement policy | Which properties does this evidence truly support? |
| **MDM/UEM** | Compliance state, policy version, last check-in | Fresh enough and fetched via trusted API? |
| **EDR** | Agent health, incidents, risk signals | Are there false negatives or conflicts with MDM? |
| **Session** | User identity, device key binding, token audience/expiry | Can sessions be replayed on another device? |
| **Decision** | PDP decision, resource tier, attributes, policy version | Did PEP enforce the decision accurately? |
| **Enforcement** | Gateway/backend configs, direct-path probes | Are there bypass paths or cached ALLOWs? |
| **Lifecycle** | Lost-device, revoke, re-enroll, decommission | Was effective access revoked? |
| **Operations** | Findings, alerts, incidents, periodic policy reviews | Did controls operate throughout the period? |
| **Privacy** | Telemetry field inventory, retention, access audits | Is excessive data collected to prove trust? |

### 20.1. Evidence quality

**Relevance:** supports the exact attribute claimed.

**Completeness:** covers devices, user sessions, access paths, resource types, and period.

**Provenance:** knows signal issuer, trust anchor, system ID, and timestamp.

**Integrity:** signals/evidence protected from tampering; audit logs have appropriate permissions and retention.

**Freshness:** matches decision time and source policy.

**Repeatability:** includes test procedures and expected outcomes.

**Limitations:** discloses unsupported devices/OSes for attestation, provider API visibility limits, or inability to prove absolute runtime state.

**Privacy:** evidence excludes raw device fingerprints, geolocation, or unnecessary personal identifiers from wide-access audit stores.

### 20.2. Device evidence is time-sensitive

A snapshot showing MDM marked `COMPLIANT` at 09:00 does not prove the device is compliant at 14:00 if policy requires tighter rechecks.

Assurance cases must distinguish:
- **Design** evidence (policy/architecture).
- **Implementation** evidence (code/config/verifier).
- **Operating** evidence over the period (actual decisions, signals, sessions).
- **Post-remediation** evidence (new policy/release + retest).

## 21. Claim – Argument – Evidence for Zero Trust device assurance

Sample assurance case:

| Component | Example |
|---|---|
| **Risk** | Compromised or unmanaged device uses valid credentials to export customer data |
| **Claim** | Within production finance portal/API scope and assessment period, HIGH actions run only when users are authenticated/authorized and fresh, session-bound device evidence meets active policy |
| **Argument** | Identity/device keys verified; posture from trusted sources; attestation evaluated per profile; PDP factors risk; PEPs block paths; revocation/quarantine and monitoring operate effectively |
| **Control evidence** | Enrollment, MDM/EDR, verifier policy, device/session binding, authorization config |
| **Test evidence** | Stale/forged/revoked/token replay tests, cross-tenant tests, and PEP bypass probes |
| **Operating evidence** | Decision samples, policy version logs, lost-device incidents, revocation/recheck durations |
| **Assumptions** | Device registry/MDM/EDR/verifiers are trustworthy within control scope; clocks and signal delivery remain stable |
| **Limitations** | One legacy desktop client lacks binding; one BYOD flow has limited access only; one endpoint lacks runtime tests |
| **Residual risk** | Post-attestation endpoint compromise, detection delay, client-side malware, or same-device session theft |
| **Conclusion** | `PASS`/`FAIL`/`INCONCLUSIVE` in scope; never claim "all devices are completely safe" |

### 21.1. Claims must match scope

Never write: "The system uses Zero Trust so no device can be compromised."

Write with bounds: "For sessions accessing HIGH resources in the assessed environment/version, PEPs require identity, authorization, device posture, and binding per baseline; tested cases met expectations, with documented exceptions."

One thing that can **never be proven directly** from an MDM dashboard alone is "device is free of malware." EDR/attestation signals support only specific assertions within their capabilities.

### 21.2. Design, implementation, and operating effectiveness

| Level | Question | Evidence |
|---|---|---|
| **Design effectiveness** | Does policy tier resources, verify sources, check freshness/binding, and handle stale/revoked/fail-safe states? | Architecture, data flows, threat model, baseline |
| **Implementation effectiveness** | Do IdP/PIP/PDP/PEP, verifier, API, and backend paths execute the design accurately? | Code/config, negative tests, version mappings |
| **Operating effectiveness** | Over the period, did enrollment, posture, restricted sessions, exceptions, and revocations operate properly? | Populations, event logs, session audits, case samples |
| **Remediation effectiveness** | Following findings, were bypass/freshness bugs fixed and verified in production? | Root cause, deployment, regression E2E, runtime evidence |

Never substitute an architecture diagram for **operating evidence**. Likewise, a unit test cannot replace device attestation verification or resource-level authorization integration.

## 22. YAML: sample Device trust assurance record

This record illustrates how to store traceability. `PENDING`/`INCONCLUSIVE` values are intentional, not real outcomes.

~~~yaml
device_trust_assurance_id: "DT-ASSURE-006"
module: "SECURITY_SECURITY_ASSURANCE"
assessment:
  chapter: "Zero Trust assurance"
  subject: "Device trust"
  release: "<release-id>"
  period: "<start-end>"
  result: "INCONCLUSIVE"
scope:
  application: "finance-api"
  environment: "production"
  action: "pii.export"
  resource_risk_tier: "HIGH"
  tenant_scope: ["tenant-A"]
  access_paths: ["ztna-gateway", "api-gateway", "backend-api"]
subject:
  identity_ref: "<verified-principal-id>"
  entitlement_ref: "<resource-permission-decision>"
  session_ref: "<minimized-session-id>"
device:
  inventory_ref: "<device-registry-key>"
  owner_ref: "<authorized-owner-reference>"
  enrollment:
    source: "<approved-mdm>"
    status: "MANAGED"
    verified_at: "<ISO-8601>"
    certificate_or_key_ref: "<protected-key-reference>"
  posture:
    source: "<mdm-edr-source-list>"
    policy_id: "<approved-compliance-policy>"
    policy_version: "<version>"
    observed_at: "<ISO-8601>"
    state: "COMPLIANT"
    edr_risk: "NONE_REPORTED"
    evidence_ref: "<posture-appraisal-evidence>"
  attestation:
    profile: "<device-profile>"
    verifier_ref: "<verified-attestation-verifier>"
    reference_policy_ref: "<reference-values-version>"
    session_binding_verified: "PENDING"
    appraisal: "PENDING"
decision:
  pdp_policy_id: "ZTA-DEVICE-TRUST-006"
  pdp_policy_version: "2.1"
  pep_enforcement_ref: "<request-trace>"
  outcome: "PENDING"
  reason_codes:
    - "ASSURANCE_EVIDENCE_PENDING"
  effective_time: "<ISO-8601>"
lifecycle:
  last_successful_check_in: "<ISO-8601>"
  revocation_test_ref: "<negative-test-id>"
  quarantine_test_ref: "<negative-test-id>"
  offline_grace_policy_ref: "<policy-reference>"
controls:
  - control_id: "CTRL-DT-01"
    test_ids: ["TEST-DT-04", "TEST-DT-05"]
    evidence_refs: ["<device-binding-test-report>"]
  - control_id: "CTRL-DT-02"
    test_ids: ["TEST-DT-09", "TEST-DT-23"]
    evidence_refs: ["<freshness-test-report>"]
  - control_id: "CTRL-DT-06"
    test_ids: ["TEST-DT-18", "TEST-DT-24"]
    evidence_refs: ["<access-path-coverage>"]
assurance:
  reviewer: "<independent-assessor>"
  findings: ["<finding-id-or-none>"]
  assumptions:
    - "Approved posture providers are available and verified"
  limitations:
    - "Legacy API access path not yet end-to-end tested"
  residual_risk_owner: "<risk-owner>"
  review_due: "<date>"
reassessment_triggers:
  - "Device profile, MDM or EDR policy/version change"
  - "IdP, binding, token or attestation implementation change"
  - "Lost device, critical incident or bypass finding"
  - "New resource tier or direct access path"
~~~

**Never store** raw access tokens, device private keys, firmware secrets, or unnecessary user data in records. When referencing detailed logs, use evidence IDs with proper access control and retention.

## 23. Sample finding: trusting stale compliance when MDM loses connectivity

A finance API application requires compliant devices for PII export. After an incident, an auditor discovers the gateway uses cached compliance values without checking signal age; laptops out of contact with MDM for days remain able to export.

| Field | Example |
|---|---|
| **Finding ID** | FND-DT-006 |
| **Criteria** | REQ-DT-02: posture for HIGH actions must have approved freshness |
| **Condition** | Policy gateway accepts cached `COMPLIANT` lacking trustworthy `observedAt` timestamp |
| **Evidence** | PIP/PEP config, MDM last check-in, staged stale-signal negative test |
| **Risk** | Unmonitored devices can continue accessing sensitive data |
| **Root cause to verify** | Missing freshness gate; gateway cache tuned for availability without threat review |
| **Immediate action** | Restrict HIGH when signals expire, review affected sessions |
| **Owner** | IAM/Zero Trust platform + endpoint management + finance app owner |
| **Remediation** | Attach source timestamp/policy version, enforce risk-based TTL, handle `UNKNOWN`/`DENY`, and alert feed outages |
| **Verification** | Test boundary ages, clock skew, MDM outage, cached decisions, production PEP traces, and token replay |
| **Residual risk** | Detection gap within valid posture window; legacy access paths need separate verification |

Do not close the finding merely by tuning cache TTL. Inspect **backend decisions**, direct routes, IdP session/token persistence, app-specific exceptions, and actual deployment state.

## 24. Auditing Device trust: verify population before sampling

An auditor cannot assess a device trust program simply by opening an MDM dashboard and checking the "compliant" percentage.

### 24.1. What belongs in the population?

Within assessment scope, reconcile:

- Issued corporate devices, enrolled BYOD, contractor, and shared/kiosk devices.
- Device certificates/keys and enrollment/retirement records.
- MDM/UEM and EDR sources, policy versions, exceptions.
- Applications, APIs, HIGH/MEDIUM/LOW resources, access paths.
- User/device sessions and requests evaluated by PEPs.
- Devices with `OFFLINE`/`UNKNOWN`/`REVOKED`/`LOST`/`UNMANAGED` status.
- Devices holding access yet **absent from MDM inventory**.
- Admin operations altering compliance and device trust policies.
- Break-glass/exceptions and temporary access.
- Incident/quarantine/remediation cases and failed evidence collections.

Sampling only from the **managed** device list misses the exact **unmanaged** devices still accessing resources. Populations should reconcile across IdP sessions, ZTNA/PEP logs, MDM inventories, and application access logs.

### 24.2. Audit sampling example

Suppose 300 sessions accessed HIGH resources during the period. An auditor selects 30 sessions via an appropriate method and finds 4 lacking sufficient provenance/freshness evidence. The definitive sample conclusion is **4/30 inspected sessions lacked evidence**. Do not extrapolate 13.3% of the full population in violation unless the sample was designed for statistical inference.

Also inspect **requests permitted over access paths lacking logs/PEPs**. If the denominator omits direct APIs, rates from gateway logs create a false sense of security.

### 24.3. Time-bound evidence to verify

- Which policy version was active on that day?
- When was the device evaluated? What was the data source?
- Did user identity/authorization change post-login?
- Were there adverse EDR signals or revocation events before the request?
- Did the PEP honor the decision and actually block/allow the request?
- Did the outcome match action/resource sensitivity?
- If an exception applied, who approved it, with what scope, expiry, and compensating controls?
- Which raw data built the audit evidence, and is it protected?

## 25. Metrics and interpretation limitations

| Metric | Meaning | What it does not prove |
|---|---|---|
| **Device enrollment coverage** | Ratio of in-scope devices enrolled per profile | Enrollment does not prove current posture |
| **Fresh posture coverage** | Device decisions with fresh signals / decisions needing signals | Fresh signals do not prove uncompromised device |
| **High-risk enforcement coverage** | HIGH access paths actually having PEP/device gates | Policy is effective if paths are untested |
| **Device-session binding coverage** | Sessions with verified binding per suitable mechanism | Cannot be abused on the same device |
| **Unknown/Offline device count** | Devices/signals with undetermined state | Never merge `UNKNOWN` with `COMPLIANT` |
| **Critical negative signal response latency** | Time from signal to effective restriction | Every session revokes instantaneously |
| **Revoked device access attempts** | Requests from revoked identities/devices | Does not reflect successful compromises |
| **Quarantine recovery duration** | Remediation time until re-verification | Must not pressure staff to bypass security |
| **Attestation appraisal coverage** | Paths/resources needing attestation that have proper evidence | Attestation pass = malware-free |
| **Policy exceptions past expiry** | Expired exceptions still active | Few exceptions do not prove policy quality |
| **MDM/EDR feed freshness** | Age of source signal data | Does not guarantee provider uncompromised |
| **Direct-path bypass findings** | Paths skipping appropriate PEPs | Zero findings = zero bypasses |
| **Device telemetry minimization** | Ratio of fields with rationale/retention | Replaces PIA and privacy reviews |

### 25.1. Scoped calculation example

Suppose **200 HIGH requests** occurred over inventoried paths in a period: 180 had sufficiently fresh posture evaluated per policy, 12 were blocked as stale, and 8 lacked evidence due to PIP errors. You may report:

**Fresh-evidence coverage in observed population = 180 / 200 = 90%**.

Never state "90% of devices are safe" or "90% Zero Trust effective." Moreover, looking only at succeeded requests might omit the 12/8 blocked/`UNKNOWN` requests from the denominator, skewing the metric. Always disclose **scope, denominator, and state definitions**.

## 26. Governance and RACI for Device trust

| Role | Primary responsibility |
|---|---|
| **Security architect / Zero Trust owner** | Define trust models, resource tiers, policy decisions, and evidence criteria |
| **Endpoint management / UEM** | Enrollment, device inventory, posture baselines, lifecycle, and remediation |
| **EDR/SOC owner** | Threat signals, incidents/quarantine, and response |
| **IAM/IdP owner** | User/device identities, session/token binding, conditional access, and revocation |
| **Attestation engineer/verifier owner** | Trust anchors, reference values, verifier policies, nonces, and appraisals |
| **Application/data owner** | Resource classification, action scope, PEP/backend authorization, and business impact |
| **Platform/network owner** | ZTNA gateways, access paths, segmentation, availability, and DR |
| **Privacy/Legal** | Device/telemetry scope, notices, retention, and obligations |
| **Risk owner/approver** | Exception/residual risk decisions within authority |
| **Auditor/independent assessor** | Assess populations, evidence validity, control effectiveness, and findings |

### 26.1. Separation of duties for signals and policies

If one admin can add devices, change compliance policies, create exceptions, disable logging, and self-approve access, multiple protective layers collapse into a single control point. Consider SoD, PAM, MFA, approvals, and independent reviews per risk level.

### 26.2. Exceptions and break-glass

A HIGH exception for a device lacking required posture must include:

- Exception ID, purpose, user, and device scope.
- Permitted resources/actions.
- Authorized approver and risk rationale.
- Lower-risk alternatives (VDI, managed loaner, read-only) considered.
- Compensating controls, monitoring, and restrictions.
- Duration, owner, termination criteria, and post-review.
- Evidence proving no bypass broader than scope.

**Never write an exception "skip all device checks for this account indefinitely"** lacking extraordinary justification/risk decision and commensurate controls.

## 27. Continuous device-trust assurance in SDLC and operations

Device trust is a continuously shifting program: OS/firmware updates, device enrollment, credential rotation, MDM agents, IdP tokens, security policies, and API paths all evolve.

| Phase | Activities | Evidence |
|---|---|---|
| **Architecture** | Data flows, trust boundaries, risk tiers, binding, and fail-safe modes | ADRs, DFDs, threat models |
| **Policy design** | Mandatory signals, sources, freshness, decision precedence, and limited access | Policy versions and rationale |
| **Enrollment** | Device ownership, credential/key lifecycle, initial posture | Enrollment/issuance evidence |
| **Development** | Backend authorization, verified signals, PEP enforcement, and safe errors | Code reviews, unit tests |
| **Integration testing** | MDM/EDR/verifier, wrong binding, stale, revocation, and failure paths | E2E test reports |
| **Release** | Policy/config versions, app routes, direct-path inventory, exception checks | Release gates and deployment snapshots |
| **Production** | Monitor posture freshness, feed outages, denied accesses, compromise alerts | Runtime signals, PDP/PEP decision logs |
| **Incident** | Quarantine/revocation/session response, containment, and impact | Incident timelines, forensic evidence |
| **Device retirement** | Remove enrollment/credentials/sessions, dispose devices per policy | Offboarding records, revocation retests |
| **Review** | Evidence completeness, vendor/OS changes, new access channels | Audit findings, updated assurance cases |

### 27.1. Reassessment triggers

- Changes to MDM/EDR vendors, policies, or compliance calculations.
- Changes to TPM/secure boot/attestation implementations or reference measurements.
- Changes to IdP, token binding, certificate issuers, or session policies.
- Adding native app/browser/VDI access paths.
- Changing resource sensitivity or adding export/admin actions.
- Lost, re-enrolled, reassigned, or off-contract devices.
- MDM/EDR feed outages, signal spoofing, compromises, or false-positive incidents.
- PEP/PDP config changes or discovered direct API bypass paths.
- Changes to BYOD/employee privacy rules or telemetry scope.
- Cloud/network architecture, vendor, or device platform support changes.

### 27.2. Closed-loop assurance

~~~mermaid
flowchart TD
    A["New device / policy / security signal"] --> B["Identify device, resource and trust scope"]
    B --> C["Verify evidence source, binding, freshness"]
    C --> D["PDP evaluates with user authorization"]
    D --> E["PEP enforces full / limited / deny"]
    E --> F["Collect decision and runtime evidence"]
    F --> G{"Still meets risk requirements?"}
    G -- "Yes, within scope" --> H["Continue monitored access"]
    G -- "No / unknown" --> I["Restrict, quarantine, revoke or step-up"]
    I --> J["Incident or remediation + retest"]
    J --> C
    H --> A
~~~

## 28. Common misconceptions

| Misconception | Why it is wrong | Better assessment approach |
|---|---|---|
| "Device with a serial in inventory is trusted." | IDs can be spoofed and inventory stale | Verify enrollment, credentials, and sources |
| "Holding a device certificate means always compliant." | Certificates prove identity/key possession, not OS posture | Separate authentication from posture |
| "MDM compliant means malware-free." | Policies measure specific attributes with blind spots | Combine EDR/attestation and bound claims |
| "No EDR alerts means the device is clean." | Detection is imperfect; agents can be bypassed | Review coverage, risk signals, and detection gaps |
| "Attestation pass means runtime stays safe forever." | Attestation has scope/duration; runtime changes afterward | Re-evaluate and monitor |
| "Managed devices can access all data." | User/resource authorization remains mandatory | Least privilege and tenant isolation |
| "User MFA is enough, no device trust needed." | Valid credentials can be used on high-risk hosts | Risk-based device signals and session binding |
| "Sending `deviceTrusted=true` in the request suffices." | Clients control payload | Trusted PIP, server-side validation |
| "Device A attested means tokens work safely on B too." | Bearer tokens replay without binding | Sender constraints and session tests |
| "DPoP/mTLS inherently proves a clean OS." | Proves key possession or channel, not posture | Separate binding from device health |
| "BYOD must always be banned." | Limited access can fit risk/privacy bounds | Resource tiering and compensating controls |
| "Disable device checks during MDM outage to keep uptime." | Fails open for HIGH | Pre-design risk-based degraded modes |
| "UNKNOWN equals NON_COMPLIANT." | Different root causes | Record clear statuses and policy outcomes; avoid false assurance |
| "Revoking certificate kills all tokens." | Tokens/sessions/caches may remain valid | Effective restriction tests |
| "Gateway denial suffices system-wide." | Legacy APIs/DBs/storage may bypass | Access-path inventory and defense in depth |
| "Remote wipe issued means data deleted." | Wipe may remain undelivered if offline | Verify delivery/completion and log residual risk |
| "Collect all telemetry for strong device trust." | Raises privacy risk and attack surface | Minimization, purpose, and retention |
| "One MDM dashboard screenshot suffices for audits." | Lacks provenance, binding, PEP enforcement, and period | Traceability to requests/decisions/tests |
| "Device trust is an immutable boolean." | State, risk, owner, session, and firmware evolve | Continuous re-evaluation |

## 29. Comprehensive scenario exercise

An enterprise platform lets employees and contractors read customer records. The architecture includes IdP, MDM, EDR, a web app, native desktop client, gateway, and a legacy direct API.

During an audit, findings emerge:

1. A company laptop holds a valid certificate yet **EDR is offline**.
2. MDM compliance is cached for 48 hours regardless of risk tier.
3. A user's bearer token is stolen from a managed laptop and replayed from a personal machine.
4. The attestation verifier checks signatures only, skipping nonces and device/session binding.
5. A legacy export endpoint bypasses the Zero Trust gateway.
6. A support account can read another tenant's data even from a compliant device.
7. A BYOD device was flagged "trusted" solely from one past successful login.
8. A lost machine retains its enrollment ID and active refresh tokens.
9. MDM admins can alter compliance policies without approval.
10. Security collects full personal app lists from BYOD even though policy only needs a compliance verdict.

**Perform the following:**

1. Draw a DFD and trust boundaries from endpoints, MDM/EDR, attestation, IdP, PDP/PEP to APIs, backends, and data.
2. Identify at least **eight risk scenarios**, distinguishing identity, posture, binding, authorization, privacy, and availability risks.
3. Classify each signal by **source, what is proven, freshness, and limitations**.
4. Design policies for **LOW, HIGH, and critical admin**, specifying distinct handling for `UNKNOWN` and compromised states.
5. Explain why certificates, device IDs, MDM compliance, and attestation cannot substitute for one another.
6. Create a test plan covering attestation replay, stolen tokens, stale posture, cross-tenant access, direct API bypass, and MDM outages.
7. Define what evidence **device offboarding + session revocation** requires before closure.
8. Design a less intrusive access option for BYOD while still protecting data.
9. Write a **Claim–Argument–Evidence** statement with limitations and identify missing evidence.
10. Propose findings, owners, remediation, retests, and metrics for the gaps.

**Self-check hints:** Key remediation priorities include **binding tokens to devices/keys per supported mechanisms**, validating nonces and trust anchors in attestation, bounding posture age, blocking API bypasses, enforcing tenant authorization, revoking lost devices, and protecting admin policies. BYOD is no excuse for excessive personal data collection. Strong conclusions distinguish **"device lacks sufficient evidence"** from **"device confirmed compromised"**, documenting residual risks and test limitations.

## 30. Device trust assessment checklist in Zero Trust assurance

- [ ] Define **devices/device types, users, workloads, environments, and access paths** in scope.
- [ ] Distinguish **device identification, enrollment, managed, compliant, attestation, and authorization**.
- [ ] Maintain asset/device inventory with owners, policy profiles, lifecycle states, and reconciled populations.
- [ ] Enrollment authenticates authority, issues scoped certificates/keys, and handles failures.
- [ ] Prove device identity via suitable mechanisms; never trust client-asserted IDs.
- [ ] Ensure MDM/UEM/EDR signals include **source authenticity, timestamps, policy versions, and freshness**.
- [ ] Attestation verifiers validate trust anchors, signatures, nonces, scope, and binding when required by profiles.
- [ ] Do not equate TPM/secure boot/attestation with permanent runtime cleanliness.
- [ ] Check device/session token binding across corresponding browser, native, and backend paths.
- [ ] Keep user authentication and **business authorization/tenant isolation** independent of device trust.
- [ ] Tier resources/actions by risk and apply commensurate posture conditions.
- [ ] Define clear semantics for `ALLOW_FULL`, `LIMITED`, `STEP_UP`, `QUARANTINE`, `DENY`, and `REVIEW`.
- [ ] Prevent `UNKNOWN`, stale, conflicting, revoked, and compromised states from turning into permits.
- [ ] Define precedence when EDR raises threat signals while MDM reports compliant.
- [ ] Ensure policy sources-of-truth, PIP/PDP/PEP, and versions are auditable and non-bypassable.
- [ ] Assess direct paths across APIs, DBs, storage, legacy VPNs, CI/CD, and vendors.
- [ ] Define **fail-safe/degraded modes** per resource risk for policy failures/MDM outages.
- [ ] Establish dedicated profiles, limitations, and compensating controls for BYOD/contractor/kiosk/IoT when needed.
- [ ] Ensure device trust signals cannot grant admin, export, or cross-tenant permissions.
- [ ] Re-evaluate continuously when posture, sessions, device ownership, or risk changes.
- [ ] Limit or revoke sessions/tokens/caches within assessed time bounds.
- [ ] Maintain credential revocation and effective-access retests for `LOST`/`REVOKED`/`OFFBOARDED` devices.
- [ ] Restrict quarantine strictly to approved remediation paths; ensure no bypass to production.
- [ ] Apply least privilege, SoD, change control, and auditing to device management/attestation admins.
- [ ] Conduct privacy reviews defining telemetry fields, purpose, notices, retention, and BYOD boundaries.
- [ ] Include negative tests for fake IDs, replay, staleness, wrong binding, wrong tenant, direct APIs, and outages.
- [ ] Link evidence end-to-end: **device -> source -> timestamp -> session -> policy -> resource/action -> PEP decision**.
- [ ] Distinguish **design, implementation, and operating effectiveness** and remediate findings.
- [ ] Define clear metric denominators and avoid equating "compliant" with "malware-free."
- [ ] Ensure every exception has an owner, approval, scope, expiry, monitoring, and review.
- [ ] State clearly in claims **what is proven**, device/platform limitations, and residual risks.
- [ ] Trigger reassessment on changes to IdP, MDM, EDR, verifiers, policies, clients, or access paths.

**Remember:** **Device trust** is a **conditional, time-bounded assessment of trustworthiness** of a device within a Zero Trust access decision. Executing it well requires combining **device identity, trusted posture sources, attestation where appropriate, session binding, resource authorization, freshness, fail-safe enforcement, revocation, and continuous monitoring**. In SECURITY_SECURITY_ASSURANCE, conclusions must follow **risk -> requirement -> control -> verified device evidence -> policy/PEP decision -> negative tests/audits -> finding/remediation -> reassessment**, never relying on a single "trusted" label or standalone dashboard screenshot.
