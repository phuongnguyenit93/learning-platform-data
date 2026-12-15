# Device Signals in Risk-based Access and the IAM Identity Lifecycle

## 1. What is a device signal?

A **device signal** is an attribute, observation, or assertion related to **the device participating in an access request** that an IAM system can use to **evaluate risk and adjust access decisions**. Examples: whether the device is managed by the organization, whether it meets security policies, whether the OS has appropriate patches, whether EDR is running, whether private keys are hardware-protected, or whether the device has ever been flagged stolen.

Suppose employee Lan accesses the financial system using a passkey and MFA. A request from a corporate laptop enrolled in MDM, with disk encryption enabled, healthy EDR, and recently reported security posture can be treated differently from a request originating on an unidentified device. However, **device signals do not replace authenticating who Lan is or verifying whether Lan is authorized to perform that action**.

Within the **Risk-based access** chapter, device signals serve as inputs for **risk assessment, adaptive authentication, and conditional access**. In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, they must connect to **Joiner–Mover–Leaver (JML)** identity lifecycle management: from verification, account creation, and entitlement provisioning to review, role changes, and revocation; linking **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

### Learning objectives

After studying this lesson, you can:

1. Define device signals and distinguish **device identity, ownership, management, compliance, posture, attestation, and risk score**.
2. Identify common signals from **MDM/UEM, EDR, operating systems, PKI, TPM, and runtime**.
3. Evaluate signal **provenance, integrity, freshness, applicability scope, and certainty**.
4. Design **risk-based/conditional access** policies based on identity, device, action, resource, and context.
5. Distinguish **MFA/step-up, deny, quarantine, restricted session, and JIT** when handling risky devices.
6. Understand the limitations of **OIDC/SSO, tokens/sessions, SCIM, and effective access**.
7. Tie device lifecycles to **Joiner–Mover–Leaver, contractors, rejoiners, and shared accounts**.
8. Design **auditing, privacy protection, monitoring, reconciliation, testing, and incident runbooks**.

## 2. Why do devices affect access decisions?

Valid login credentials do not guarantee that **the environment using those credentials is safe**. An account protected by MFA can still be abused if the device is infected with malware, has its login session stolen, or is no longer managed.

Situations to distinguish:

- A legitimate user logging in from a **corporate laptop currently meeting policy**.
- The same user logging in from a **personal laptop lacking posture evidence**.
- A previously compliant device where **EDR just reported signs of intrusion**.
- A corporate device **reported lost** in the asset registry.
- A valid device requesting **access to resources belonging to a different tenant**.
- A compliant device whose user account is already a **Leaver**.
- A device presenting a valid certificate whose certificate **was copied or whose issuer is untrusted**.

Each case carries different trust levels and impacts. **A standalone "managed" state does not prove the device is completely safe**; conversely, a missing signal from a browser does not by itself prove the user is an attacker.

### General model

~~~mermaid
flowchart LR
    U[User authentication + IAM relationship] --> R[Risk / Policy Engine]
    D[Device signals: MDM, EDR, OS, attestation] --> R
    C[Context: action, resource, session, network] --> R
    R --> DEC{Policy decision}
    DEC -->|Permit| PEP[Resource enforcement]
    DEC -->|Step-up| MFA[Reauthentication / MFA]
    DEC -->|Restricted| LIM[Restricted access]
    DEC -->|Deny| DENY[Block + guidance]
    PEP --> AUD[Audit / Continuous evaluation]
    MFA --> AUD
    LIM --> AUD
    DENY --> AUD
~~~

**The risk engine outputs signals/decisions; the Policy Enforcement Point (PEP) must enforce that decision**. If an API ignores the condition and returns data anyway, checking device posture during IdP sign-in is insufficient to protect the action.

## 3. How do device signals differ from device identity and device trust?

| Concept | Question | Example | Limitation |
|---|---|---|---|
| **Device identity** | Which device is being referred to? | deviceId/assetId or bound certificate | Self-asserted IDs can be spoofed |
| **Device ownership** | Who/which organization owns the device? | Corporate-owned, BYOD, shared | Ownership does not guarantee posture |
| **Device management** | Is it managed by MDM/UEM? | Enrollment record and management channel | Managed devices can still be compromised |
| **Device compliance** | Does it meet defined policies? | MDM compliant=true | Depends on policy, data, and freshness |
| **Device posture** | Current or recent security state? | EDR healthy, disk encrypted | Can arrive late or be missing |
| **Device attestation** | Is there evidence protected by a trusted mechanism? | TPM-backed key attestation | Does not prove applications are bug-free |
| **Device signal** | Fact used in access evaluation? | OS version, enrollment, risk alert | Each signal has its own reliability |
| **Device trust decision** | Can the device be accepted for this use case? | Eligible for read-only | Depends on resource/action and timing |
| **User identity** | Who is the user and is the relationship valid? | personId + relationshipId | Cannot be inferred from deviceId |
| **Access entitlement** | What is that person permitted to do? | finance.report.read | Not automatically granted by MDM |

A device marked **COMPLIANT** may still be disallowed from accessing a production database; an employee with a compliant device but lacking entitlement must still be **Denied**.

## 4. Classifying device signals by source

| Group | Illustrative signals | Sources to consider |
|---|---|---|
| **Enrollment/ownership** | MDM enrollment, asset owner, managed state | MDM/UEM, asset/CMDB |
| **System posture** | OS build, patch level, secure configuration | Device management agent |
| **Endpoint protection** | EDR running, malware detection, isolation | EDR/XDR platform |
| **Data protection** | Full-disk encryption, screen-lock policy | UEM/OS attestation |
| **Boot integrity** | Secure Boot, TPM/secure element | Device attestation service |
| **Authentication binding** | Device-bound key, certificate, passkey property | IdP/PKI/platform |
| **Device lifecycle** | Lost, retired, reassigned, quarantined | Asset/MDM/Security |
| **Application health** | App protection policy, managed app status | MAM/EMM, mobile OS |
| **Connection context** | Network, IP reputation, client TLS | Gateway, network security |
| **Runtime threat** | EDR high-severity incident, tamper indication | EDR/SOC detection |
| **Signal freshness** | observedAt, validUntil, lastCheckIn | Signal producer/gateway |

**Do not conflate all signals**: IP/network context is a **connection** signal that can supplement device evaluation but does not prove machine identity. Browser fingerprinting is likewise not inherently trustworthy device evidence.

## 5. Thinking about provenance: who emits the signal?

A signal has value when **its producer and delivery path can be verified**.

For example, there is a major difference between:

- A browser self-sending **X-Device-Managed: true**.
- A backend receiving a **signed compliance assertion** from an authoritative component with a matching audience.
- IAM calling an MDM API using a privileged service identity to fetch **observed device posture**.
- EDR emitting an event that a device was isolated via an authenticated integration.
- A device presenting **attestation** bound to a hardware key, challenge, and verification policy.

Values from **self-asserted headers or JSON** can be useful for telemetry, but **must not be elevated into device management proof** when a client can arbitrarily modify them.

### Provenance verification questions

1. Is the producer MDM, EDR, gateway, app, or client self-assertion?
2. Which actors have authority to emit or modify the signal?
3. Are signatures, authenticated APIs, mTLS, nonces, or appropriate bindings present?
4. Which **device ID, instance, user, tenant, and timestamp** does the signal apply to?
5. Does it describe an observation, an assessment, or merely a declaration?
6. Does the gateway validate audience and prevent browsers from spoofing trusted headers?
7. Are evidence references and source versions recorded for auditing?

**A trusted producer does not mean every signal it emits is fresh or accurate**. Handle delayed delivery, mapping errors, and device ownership changes.

## 6. Managed devices: what MDM/UEM enrollment means

**Mobile Device Management (MDM)** and **Unified Endpoint Management (UEM)** can manage endpoints, push configurations, enforce policies, and report compliance states.

Commonly managed attributes:

- Device enrollment and management profiles.
- Operating system, model, platform, and version.
- Screen-lock configuration, disk encryption.
- Certificates or device-bound credentials.
- Compliance policy, last check-in, and remediation status.
- Device ownership and management scope.
- Lost/retired/wipe/quarantine events.
- Managed apps or mobile data-protection capabilities.

### Enrollment is not compliance

**ENROLLED** indicates the device is registered under management. **COMPLIANT** reflects a conclusion against an MDM-applied policy. A device can be enrolled yet non-compliant because encryption was disabled, patches are overdue, or the agent has not checked in.

### Compliance is not access permission

MDM can accurately evaluate endpoint policy, yet IAM/Resource Servers must still check **user status, action, resource, entitlement, session assurance, and conditional access rules**.

### MDM status must be interpreted over time

A compliant record from three days ago may be insufficient for **production privileged access** if policy requires fresh posture. Conversely, a missing signal might stem from an MDM outage; define risk-based handling rather than defaulting to **compliant**.

## 7. Endpoint protection: EDR/XDR signals

**Endpoint Detection and Response (EDR)** can supply signals regarding agent status and threat detections.

| Signal | Potential meaning | Required checks |
|---|---|---|
| **Agent present** | Endpoint has a recognized agent | Is the agent running and healthy? |
| **Agent lastSeen** | Last time producer saw the agent | Has it exceeded freshness limits? |
| **Threat severity** | Detection classified low/medium/high | Is the event active or remediated? |
| **Device isolated** | EDR isolated the endpoint | Is isolation actually enforced? |
| **Tampering detected** | Signs of disabling protection tools | Source/time/coverage |
| **Remediation status** | Threat handled via workflow | Has the system been re-evaluated? |

### Evaluation example

A device passes MDM compliance, yet EDR reports **active ransomware detection**. Policy for sensitive resources should consider **deny or quarantine** rather than Permitting merely because MDM reports compliant.

Conversely, an old EDR alert verified as resolved should not permanently ban a device by default. Establish **expiry/clearance semantics, workflows, and audits**.

**"EDR installed" is not equivalent to "EDR healthy"**. Signals also depend on engine quality, telemetry capability, and detection certainty.

## 8. Operating system, patching, and security configuration

Other common device signals include:

- OS family/version/build, supported/unsupported state.
- OS and critical component patch levels.
- Full-disk encryption and key escrow when required by policy.
- Screen lock, idle lock, and password/PIN policies.
- Local firewall, endpoint protection, and system hardening configurations.
- Secure Boot, code integrity, protection against unauthorized modifications.
- **Root/jailbreak** indicators on mobile per platform capabilities.
- Managed app/container policies on personal devices.

### Do not compare versions by string alone

For example, **OS version 12.3** does not by itself prove full patching across varying update channels, hotfixes, and security bulletins. Prefer **versioned platform compliance assessments** or appropriate security patch-level details.

### Separate hard deny conditions from risk-adjusting signals

An **end-of-support OS** machine may be blocked from sensitive data under hard policy. A device missing only a low-risk update might be granted **read-only access during remediation** if permitted by the risk owner.

Such thresholds **have no single set of numbers valid for every organization**. Base them on data classification, exposure, patch priority, and availability.

## 9. Hardware-backed trust: TPM, Secure Boot, and attestation

Components such as **TPM, Secure Element, Secure Enclave**, or **hardware-backed keys** can help protect keys and prove device attributes within platform capabilities.

### Concepts to distinguish

- **Secure Boot:** platform-level boot chain verification mechanism.
- **TPM-backed key:** key generated/held and used under TPM policies.
- **Attestation:** verifiable evidence regarding a device or environment attribute.
- **Device-bound credential:** credential difficult to reuse on another device when binding is properly enforced.
- **Measured Boot:** can provide measurements for verifiers to compare against policy.

### What can attestation support?

A verifier can confirm that **the challenge is fresh, the evidence is signed by a trusted key/certificate, and measured attributes satisfy policy**. This is stronger than a `secureBoot=true` field self-reported by a browser.

### What does attestation not guarantee?

- Does not prove all software on the machine is completely safe.
- Does not prove **the person using the machine** is the employee assigned the device.
- Does not automatically grant **read, write, or admin** permissions.
- Does not guarantee the endpoint is immune to phishing, session hijacking, or app bugs.
- Does not replace checking **attestation root, nonce/audience, expiry, and device binding**.

**Hardware-backed signals increase certainty, yet must still be placed inside a concrete threat model**.

## 10. Device certificates and identity binding

Devices may be issued **certificates** via PKI/MDM and used with mTLS or supported device authentication mechanisms.

### Primary lifecycle

~~~mermaid
flowchart TD
    ASSET[Device registered with asset/owner] --> BOOT[Bootstrap and enrollment]
    BOOT --> KEY[Generate/protect key]
    KEY --> CA[Certificate issued under CA policy]
    CA --> BIND[Bind device identity to policy]
    BIND --> USE[Present certificate / validate]
    USE --> ROT[Renew/rekey/rotate]
    ROT --> USE
    USE --> RET[Lost / reassigned / retired]
    RET --> REV[Revoke certificate, credentials and grants]
    REV --> VERIFY[Target deny / reconciliation]
~~~

### What must be checked?

- Certificate issued by a **trusted CA** with a valid chain.
- SAN/identity matches an authorized device, not just an arbitrary CN.
- Key Usage/Extended Key Usage fits the use case.
- Certificate is within validity period and satisfies the revocation strategy.
- Private key is kept/locked to the device where feasible.
- Binding to device registry, tenant, and owner **is not stale**.

A cryptographically valid certificate **does not prove current posture**. A device reported lost may still present an unexpired certificate; enforce **revocation/registry state/authorization controls** at enforcement points.

## 11. Browser fingerprints and client-asserted information

Browsers can expose **User-Agent, OS/browser hints, language, screen size, storage identifiers**, or other fingerprinting signals.

### Why exercise caution?

- Attributes can be **altered/spoofed**.
- Fingerprints can **shift upon browser upgrades, privacy settings, or device updates**.
- Two users may share identical values.
- VPNs, mobile networks, and browser privacy protections can omit or skew signals.
- Collecting fingerprints can carry significant **privacy impacts**.
- Fingerprints do not prove a device is managed by MDM.

### Appropriate role

Fingerprints can serve as **auxiliary signals for anomaly detection or risk scoring**, but should not be used as **sole evidence** to grant admin privileges or assert ownership. Where device assurance is required, prefer **verifiable attestation sources** via MDM, identity/certificate binding, managed apps, or attestation where appropriate.

## 12. BYOD, unmanaged devices, and restricted access

**Bring Your Own Device (BYOD)** occurs when employees or contractors use personal devices. It requires different policies than corporate laptops.

### Common options

| Signal level | Example decision | Conditions |
|---|---|---|
| **Corporate managed + fresh compliant** | May permit standard applications | Still verify user/entitlement |
| **BYOD with app protection** | Allow access via managed app or controlled browser | Block data exfiltration outside managed boundary where supported |
| **Unmanaged but strong user MFA** | May allow low-risk read-only | Never grant sensitive privileges |
| **Unknown device + high-risk action** | Step-up or Deny per policy | Do not bypass risk solely for MFA |
| **Compromised/lost device** | Block/quarantine, revoke sessions | Backed by trusted source evidence |
| **No signal due to outage** | Restricted/temporary exception or deny | Requires owner, expiry, and audit |

### BYOD does not necessarily require full MDM installation

Some organizations use **Mobile Application Management (MAM)**, containerized apps, or browser-isolated access to avoid collecting excessive personal device data. Balance **resource protection goals, privacy, and usability**.

### Users need to know why they were blocked

A good experience displays **"device does not meet security policy"** along with safe remediation steps, without disclosing sensitive detection details that help attackers evade checks.

## 13. Shared devices, kiosks, and multi-user equipment

One device may be used by multiple people:

- Kiosk/front-desk devices.
- Store POS terminals.
- Factory floor machines.
- Lab workstations.
- Shift-shared computers.

### Risk

**A compliant device does not prove who is operating it at any given moment**. If one user fails to log out completely, the next user could inherit old sessions or local permissions.

### Controls

1. Separate **device identity** from **human session identity**.
2. Every person must authenticate/authorize per policy.
3. Destroy user sessions and tokens between shifts or upon ownership change.
4. Restrict shared admin/local accounts.
5. Allow only actions fitting **device purpose/location/tenant**, when those attributes are trustworthy.
6. Audit **deviceId, actorId, sessionRef, and target action** together.
7. When a device is lost/retired, revoke device credentials and inspect active sessions.

**Good device posture never replaces proving which user is acting**.

## 14. From raw signals to posture assessment

Sources may send dozens of fields. Do not leave every application to reimplement arbitrary interpretation logic.

### High-level pipeline

~~~mermaid
flowchart LR
    MDM[MDM/UEM] --> IN[Trusted Signal Ingestion]
    EDR[EDR/XDR] --> IN
    AT[Hardware / OS Attestation] --> IN
    REG[Device Registry / Asset Lifecycle] --> IN
    IN --> VAL[Validate provenance and binding]
    VAL --> AGE[Freshness and conflict handling]
    AGE --> ASSESS[Normalized posture assessment]
    ASSESS --> PDP[Risk / Conditional Access Policy]
    PDP --> ENF[IdP / Gateway / API PEP]
    ENF --> AUD[Audit + Feedback]
~~~

### Distinguish three data types

- **Raw observation:** EDR reports agent last seen at 09:03.
- **Normalized signal:** edrHealth=HEALTHY, observedAt=09:03, source=edrA.
- **Assessment/decision:** devicePosture=ACCEPTABLE_FOR_STANDARD_ACCESS under policy v7 at 09:05.

An assessment carries a **policy version and scope**; do not reuse an assessment meant for low-risk apps to grant **root database access**.

### Do not interpret bare boolean fields blindly

For instance, **compliant=true** requires **issuer/source, policyRef, observedAt, validUntil**. Without these, the policy engine cannot evaluate reliability or freshness.

## 15. Illustrative schema of a device signal

~~~json
{
  "signalId": "sig-device-20261123-0237",
  "schemaVersion": "1.0",
  "deviceId": "device-laptop-718",
  "subjectBinding": {
    "personId": "person-2046",
    "relationshipId": "employment-2046-v2",
    "bindingStatus": "ACTIVE"
  },
  "producer": {
    "system": "enterprise-uem",
    "sourceTrustTier": "MANAGED_API",
    "policyVersion": "endpoint-compliance-v7"
  },
  "observations": {
    "managementState": "ENROLLED",
    "complianceState": "COMPLIANT",
    "diskEncryption": "ENABLED",
    "edrHealth": "HEALTHY",
    "secureBoot": "ENABLED"
  },
  "observedAt": "2026-11-23T09:05:00+07:00",
  "receivedAt": "2026-11-23T09:05:04+07:00",
  "validUntil": "2026-11-23T09:20:00+07:00",
  "integrityReference": "verified-provider-response-ref",
  "riskNotes": []
}
~~~

This is an **illustrative internal schema**, not a standard API of any specific MDM/IdP. **sourceTrustTier** is an organization-defined label; it is only useful if source verification is genuinely implemented.

### Fields recommended in real designs

- Stable Device ID and namespace/trust domain.
- Source producer and data verification method.
- Subject/owner binding if required by policy.
- observedAt, receivedAt, expiry, or TTL.
- Raw value and normalized value when storing both is justified.
- Assessment/policy version, decision, and confidence/quality.
- Error/unknown reasons, avoiding coercing everything into true/false.
- Provenance/correlation references sufficient for auditing.

**Never use device serial, MAC, or email as the sole cross-system identifier**; these fields can be missing, duplicated, spoofed, or varied by platform.

## 16. Freshness: is the signal valid at access time?

Device posture is volatile:

- 09:00 MDM reports encrypted.
- 09:02 EDR reports malware detected.
- 09:06 IAM receives MDM compliance still dated 09:00.
- 09:07 user requests Financial data download.

Taking the old **COMPLIANT=true** value while missing the fresh EDR incident yields a wrong decision.

### Timestamps to distinguish

| Timestamp | Meaning |
|---|---|
| **observedAt** | When the producer actually observed the state |
| **issuedAt** | When the assertion or attestation was issued |
| **receivedAt** | When IAM/gateway received the signal |
| **validUntil** | Deadline until which the signal may be used per policy |
| **evaluatedAt** | When the risk engine computed the assessment |
| **decisionAt** | When the PDP rendered the decision |
| **policyEffectiveAt** | When a policy/JML change takes effect |

### Freshness rules

- Set **max signal age** by source and risk tier.
- Never substitute **receivedAt** for **observedAt** to artificially freshen old data.
- Distinguish **expired** from **producer unavailable**.
- Use source sequence/version to handle out-of-order signals.
- For privileged operations, require **recheck right before action** where needed.
- Never accept a LOST/RETIRED device just because a compliant cache entry has not expired its TTL.

### TTL is a risk policy

No single fixed TTL fits all MDMs, EDRs, apps, and actions. Short TTLs narrow stale-state windows at the cost of higher API/telemetry dependency; long TTLs improve availability while increasing residual risk.

## 17. Signal quality: trust, confidence, scope, and unknown

A risk engine should distinguish:

1. **Provenance trust:** how strongly was the emitting source authenticated?
2. **Measurement confidence:** does the measurement reflect what is intended?
3. **Freshness:** is the data still current per policy?
4. **Binding confidence:** does the data belong to the exact accessing device/session/user?
5. **Coverage:** did the producer inspect all required components?
6. **Applicability:** is the signal relevant to this action/resource?
7. **Conflict state:** does another source report the opposite?

### Missing signal is not a safe state

At minimum, distinguish:

- **PASS:** satisfies policy with appropriate evidence.
- **FAIL:** evidence shows non-compliance.
- **UNKNOWN:** insufficient evidence to conclude.
- **STALE:** expired data.
- **NOT_APPLICABLE:** criterion does not apply to platform/use case.
- **PRODUCER_ERROR:** failed to fetch signal due to technical error.
- **QUARANTINED/RETIRED:** lifecycle state forbids access per policy.

A system conflating UNKNOWN and PASS is vulnerable to attacks that **block signals from reaching the engine**. Yet turning every UNKNOWN into permanent Deny even for public content is not always suitable; response severity must follow risk tier.

## 18. Device risk score: how signals combine

Some systems use a **risk score** or rule-based assessment.

### Illustrative model

~~~text
deviceRisk = weightedIndicators(
    managementState,
    compliance,
    edrThreatState,
    osSupportAndPatch,
    hardwareAttestation,
    deviceLifecycle,
    signalFreshness,
    deviceIdentityBinding
)

accessDecision = evaluate(
    authenticatedUser,
    currentRelationship,
    effectiveEntitlements,
    deviceRisk,
    action,
    resource,
    sessionAssurance,
    timeAndContext
)
~~~

This is **pseudocode**, not any vendor's scoring standard. **Never use total score to override a hard deny** such as a Leaver account or LOST device if policy mandates an absolute block.

### Scoring example for learning only

| Signal | Value | Hypothetical risk adjustment |
|---|---|---:|
| MDM compliant and fresh | Yes | -15 |
| EDR healthy and fresh | Yes | -10 |
| OS end-of-support | Yes | +35 |
| Active high-severity EDR alert | Yes | +50 |
| Missing attestation | Unknown | +10 |
| Device lost | Yes | **Hard Deny** |

**These numbers are purely illustrative**, not recommended thresholds or proof of attack probability. Production operation requires **calibration, false-positive/negative checks, explainability, risk owners, and policy versions**.

### Score addition pitfall

Signals can be **correlated**. MDM `compliant` and `diskEncryption=true` from the same MDM are not two independent proofs. Summing both with heavy weights can inflate certainty.

## 19. Risk-based access policy: action and resource at the center

A device may be trusted enough to read internal docs yet insufficient for privileged actions.

| Device state | Read internal guide | View financial report | Export customer data | IAM administration |
|---|---|---|---|---|
| **Managed, fresh compliant, no active threat** | May Permit | Permit if user entitled | May require step-up | Require elevated controls/JIT |
| **Managed, signal stale** | May allow limited | Re-evaluate/restricted | Step-up or Deny | Deny until fresh evidence |
| **Unmanaged BYOD** | Depends on policy | Browser isolation/read-only if supported | Typically restricted or Deny | Deny per high-risk policy |
| **Active high-severity EDR** | Block/quarantine per policy | Deny sensitive | Deny | Deny |
| **Lost/retired device** | Block corporate access per policy | Deny | Deny | Deny |

**This table illustrates rule patterns**, not mandatory rules for every enterprise. Every Permit branch must still check **human identity, entitlement, scope/tenant, and business authorization**.

### Decision options

- **Permit:** allow per policy.
- **Permit with restriction:** read-only, browser isolation, no download/copy where enforcement supports it.
- **Require step-up:** additional reauthentication/MFA for the action.
- **Require remediation:** direct user to a valid posture-fixing workflow.
- **Quarantine:** allow endpoint only to update EDR/MDM.
- **Deny:** block resource/action.
- **Escalate:** Security review if policy cannot auto-decide.

**Never claim a restricted session if the product cannot enforce it**; a "read-only" banner does not block API downloads.

## 20. Conditional Access flow: from login to API

~~~mermaid
sequenceDiagram
    participant U as User / Browser
    participant IDP as IdP / Conditional Access
    participant MDM as MDM / EDR Providers
    participant APP as App / Gateway
    participant PDP as Risk and Authorization PDP
    participant RS as Resource Server
    U->>IDP: Login request
    IDP->>IDP: Authenticate user / MFA baseline
    IDP->>MDM: Get trustworthy device signals
    MDM-->>IDP: Bound posture, observedAt, status
    IDP->>IDP: Evaluate device access policy
    alt Device not eligible
        IDP-->>U: Deny / remediation
    else Eligible
        IDP-->>APP: Federation result / session context
        U->>APP: Request sensitive action
        APP->>PDP: User, device context, action, resource
        PDP->>PDP: Check lifecycle, entitlements, posture freshness
        PDP-->>APP: Permit / Step-up / Deny
        APP->>RS: Authorized invocation only
        RS->>RS: Enforce target resource rules
        RS-->>U: Result
    end
~~~

This diagram is a **conceptual flow**. Some IdPs evaluate devices only at login or token issuance; some gateways/apps support subsequent re-evaluation. Always **verify actual product features and enforcement boundaries**, never assuming every IdP rechecks every API call continuously.

### Audit points

- Which **signals, producers, timestamps, and policy version** grounded the device posture decision?
- Are user/relationship and target resource valid?
- Did Conditional Access actually require step-up/deny?
- Does the API protect the action if the session was created earlier?
- When posture changes, are apps/tokens/sessions re-evaluated or revoked as required?

## 21. Device signals and adaptive MFA

**Adaptive authentication** adjusts authentication requirements by risk context. Device signals are one input, not the entirety of risk.

### Example

Lan signs in from a corporate laptop with a registered security key and fresh device posture. The system applies baseline MFA and grants access per entitlements.

Later, Lan signs in from a new device without trusted binding. The system may require **step-up** or restrict sensitive actions.

### Core principles

1. **Successful MFA does not make an infected device safe.**
2. **A compliant device never allows skipping user identity verification.**
3. Require step-up only if the stronger method meaningfully raises assurance for the risk.
4. Never trust an `mfaComplete=true` flag self-reported by app/browser.
5. Avoid turning step-up into an infinite loop when source signals fail.
6. For LOST/COMPROMISED devices, **hard deny** may be required even if the user completes MFA.
7. Recommend **phishing-resistant authentication** for sensitive use cases when appropriate, verified at the IdP/RP.

### Step-up differs from entitlement

A user lacking the `finance.payment.approve` role still cannot approve payments despite MFA and a compliant device. **Authentication assurance and authorization are two independent requirements**.

## 22. Device signals in the session and token lifecycle

In SSO/OIDC/OAuth, distinguish:

| Object | What device policy can affect | Limitations |
|---|---|---|
| **IdP login** | Allow/disallow creating a login session | Local app sessions may persist |
| **RP application session** | Session TTL, step-up, local revoke | Does not auto-sync when posture shifts |
| **OAuth access token** | Issuance, scope, expiry, or claims where supported | Old JWTs can stay valid until exp |
| **OAuth refresh token** | Can deny continued refreshing | Already-issued access tokens still need handling |
| **PAM privileged session** | Allow JIT if device posture suffices | Long-running open sessions may stay active |
| **mTLS device certificate** | Authenticate device key per certificate | Certificates do not auto-update EDR posture |
| **Browser cookie** | Link local session | Cookie presence does not prove risk remains low |

### State change example

09:00 laptop compliant; user receives SSO session and access token with 60-minute TTL. 09:10 EDR reports **high risk**. If the API only checks JWT signature and exp without runtime re-evaluation/revocation, the token remains accepted until 10:00.

Cutting access faster requires appropriate capabilities:

- **Shorter token TTL** based on sensitivity.
- **Session revocation** at RP/IdP with event propagation support.
- **Token introspection or centralized state checks** where used.
- **Continuous access evaluation / event-driven policy rechecks** if supported by the ecosystem.
- **Resource-side deny/PEP** based on current device/account state.
- Closing risky **WebSocket/SSH/PAM sessions**.

Never claim "all access blocked" solely because the device turned **NON_COMPLIANT** in the MDM dashboard.

## 23. Continuous evaluation and cache limitations

A system can evaluate devices:

- At **login**.
- At **token issuance**.
- At **token refresh**.
- When **opening a privileged session**.
- When **invoking a sensitive action**.
- Upon **events from EDR/MDM**, with or without polling.
- When **the device is marked LOST/RETIRED**.
- When **JML relationships** change.

### Common issues

- Posture cache has not expired its TTL and misses a new incident.
- Event producers deliver late or out of order.
- Apps hold long-lived sessions even after the IdP blocks new logins.
- APIs lack a way to query current device state.
- Sessions marked active prior to device ownership transfer.
- Another workload shares a device ID/path, corrupting binding.

### Long-lived sessions need dedicated measures

WebSockets, SSH/RDP, database connections, and PAM sessions outlive initial login. For sensitive actions, systems need **action-level reauthorization or connection termination** per policy, not just device checks at the initial handshake.

## 24. Device context in RBAC, ABAC, and PBAC

**RBAC** indicates which roles a user holds. **ABAC/PBAC** can add conditions for **device posture, session assurance, resource classification, time, and tenant**.

### Conceptual policy

~~~text
permit if
    identity.relationshipState == ACTIVE
    and identity.hasPermission(action, resource)
    and subject.tenantId == resource.tenantId
    and device.bindingVerified
    and device.lifecycleState == ACTIVE
    and device.signal.producerTrusted
    and device.signal.isFreshFor(resource.riskTier)
    and device.complianceState == COMPLIANT
    and device.activeCriticalThreat == false
    and session.assurance >= requiredAssurance(action)
    and not violatesSoD(subject, action, resource)
else
    denyOrStepUpByPolicy
~~~

This is **pseudocode**: attributes in this example must actually come from trusted sources. `device.signal.isFreshFor` is meaningful only when the system defines freshness by source/TTL/risk tier.

### Do not let device scores override hard denies

A **LEAVER** user must not gain access just by using a freshly updated company laptop. A role missing `payment.approve` cannot "make up points" with TPM attestation.

### Enforce object-level authorization

If an API checks device and role at `GET /reports/{id}` without checking whether the user has rights to that **specific report**, cross-tenant/BOLA risk remains. Device trust does not replace authorization.

## 25. Device signals and Zero Trust

**Zero Trust** emphasizes not trusting implicitly just because a request originates on the internal network. Device signals help evaluate **access context**, yet are not a "trusted badge" bypassing validation steps.

### What a decision requires

~~~text
Request:
  subject = Lan / relationship ACTIVE
  action = finance.report.export
  resource = report-tenantA-sensitive
  device = device-laptop-718
  deviceEvidence = trusted + fresh + policy compliant
  session = MFA assurance recent
  entitlement = REPORT_EXPORT approved + in scope

Decision:
  Permit only if all mandatory guards pass;
  otherwise Step-up, Restrict or Deny by policy.
~~~

### What not to do

- **Allow all from corporate VPN** because "already inside the company."
- **Allow all from MDM enrolled** because "corporate-owned device."
- Grant **admin roles** because a device has a TPM.
- Trust **User-Agent** to distinguish safe laptops.
- Keep sessions indefinitely because initial login once had good posture.

**No device signal proves zero risk**. Final decisions must be scoped by subject, resource, action, and context.

## 26. Joiner: enrolling devices alongside new user identities

A Joiner may have **account, authenticator, and device** prepared before `effectiveAt`. Audits must distinguish **machine issued** from **permitted to use production apps**.

### Reference flow

~~~mermaid
flowchart TD
    HR[HRIS: Joiner] --> ID[Create identity and relationship]
    ID --> PROOF[Identity proofing + authenticator enrollment]
    PROOF --> ASSET[Assign corporate device]
    ASSET --> MDM[UEM enrollment and compliance policy]
    MDM --> BIND[Bind device to person and scope]
    BIND --> ACCESS[IdP conditional access evaluation]
    ACCESS --> PEP[Resource authorization]
    PEP --> AUD[Audit evidence]
~~~

### Required evidence

1. HRIS/contract source and **effectiveAt**.
2. Immutable personId/relationshipId.
3. Asset/device record, owner/team, and management state.
4. Correct authenticator enrollment and person-to-device binding.
5. **Fresh** MDM/EDR compliance assessment.
6. Baseline permissions by job/department; sensitive permissions with approval.
7. IdP session and target app access at the proper time.
8. Audit/notification of device assignment and policy.

### Caution

An MDM-enrolled device not yet assigned to a valid Joiner must not unlock **Finance Portal** automatically. Meanwhile, Joiners can receive onboarding access via a restricted path without production rights.

## 27. Mover: changing roles, teams, or devices

A Mover can change **who uses a device**, **types of permitted data**, or **required security policy tier**.

### Example

Lan moves from Sales to Finance. Her existing laptop remains compliant, yet Finance requires **stricter controls** for data exports. Role transition requires:

- Removing Sales roles/entitlements no longer justified.
- Computing Finance baseline and approved special rights.
- Checking whether the device satisfies **Finance device policy**.
- Updating device ownership or asset assignment if changing teams.
- Re-evaluating/rotating session context per policy.
- Verifying target apps do not rely on stale roles or stale device decisions.
- Auditing both **old action Deny** and **new action Permit** within scope.

### Do not treat compliance as role-invariant

A laptop satisfying **Sales Standard** policy does not automatically satisfy **Finance Sensitive Data**. Compliance must accompany **policy reference, risk tier, and version**, avoiding one global boolean for all use cases.

### Risk of two permission domains coexisting

During a Mover, a user might briefly hold both Sales Export and Finance Payment Approver; **a compliant device does not resolve SoD conflicts**. IAM must still check toxic combinations and transition windows.

## 28. Leaver: revoking access even when the device is unreturned

**Leaver** is critical: a departed employee may still possess the company laptop, login cookies, and API tokens.

### Coordinated procedure

1. HRIS/contract confirms relationship **ENDED** and effectiveAt.
2. IdP blocks new logins and revokes sessions per policy.
3. IAM/IGA deprovisions permissions across SaaS/SCIM/cloud/PAM.
4. MDM/asset workflow updates device: **return required, lost, quarantine, or reassignment**.
5. Handle device certificates, managed app credentials, and keys usable by the former employee.
6. Revoke refresh tokens, local sessions, and PATs/API keys within scope.
7. Resource servers check lifecycle/authorization state, not just device compliance.
8. Reconciliation verifies **action Deny** post-effectiveAt within observed scope.
9. Log findings when devices remain unreturned or a SaaS lacks logout/revocation support.

### A common mistake

The device keeps reporting **MDM COMPLIANT** after the employee leaves. If the system checks **device compliant OR active employee**, this flawed logic can Permit. Ensure **active relationship AND entitlement AND device policy**, never OR.

### Wiping a machine differs from revoking permissions

**Remote wipe** or **device lock** helps where permitted by policy/consent/admin rights, yet does not invalidate already-copied tokens or off-device SaaS PATs. Revoke at **issuers/targets**.

## 29. Rejoiners, device transfers, and identity reuse

When a former employee returns or a device is reassigned:

- **Do not reuse sessions/tokens** from an ended relationship.
- Track which person/team the device registry maps to over time.
- Clear/revoke prior user credentials and profiles per policy.
- Execute device reset/reprovisioning procedures when needed.
- Re-enroll MDM, certificates, and posture binding for the new recipient if applicable.
- Grant entitlements from the **new relationship** and current approvals.
- Verify device certificates/keys do not retain the prior owner's access.
- Reconcile asset chain of custody and inventory.

### Time-bounded identity binding

A `deviceId` may persist across transfers, yet **device→person bindings** require validity intervals and provenance. Audits joining only `deviceId` to current owner may **misattribute historical actions** of the prior user.

## 30. Contractors, guests, and non-corporate devices

Guests and contractors often work from third-party devices:

- Enterprise MDM cannot always manage external endpoints.
- **Virtual desktops, browser isolation, app protection, or privileged access gateways** can be used.
- Access policies must bind to **contract status, sponsor, and expiry**.
- Device assessments must separate **NOT_MANAGED** from **UNSAFE**.
- Avoid over-collecting personal device data for IAM purposes.
- For highly sensitive data, policy may mandate organization-managed devices.

### Do not fake "corporate compliant"

Never let contractors set `compliant=true` headers to pass policies. Lacking trustworthy signals, apply **limited access or controlled alternative workflows** rather than fabricating compliance fields.

## 31. Non-human identities and device signals

Workloads, service accounts, and machine identities do not behave like browser users, yet can involve **machine/device posture**.

### Examples

- Cloud VMs have **instance identities** and hardening states.
- Container hosts have **node posture** and workload attestation.
- CI/CD runners have **runner trust, isolation, image integrity**.
- IoT gateways have **device certificates, TPM, and firmware versions**.
- Service mesh sidecars use **SPIFFE/SVID/mTLS**.

### Critical boundaries

**A compliant host does not prove every container on it is safe.** Each workload may need its own identity, deployment provenance, and resource/action policy.

**Workload identity is not a human device session**. Do not apply "browser MFA" requirements to machine-to-machine traffic; use **attestation, short-lived credentials, mTLS, token audience/scope, and owner governance** instead.

### Owner JML

When a workload's owner leaves, remove **human admin access**, transfer ownership, and rotate secrets if risk demands. Do not delete legitimate production workloads automatically, nor let old instances/roles continue minting credentials after **workload Retire**.

## 32. IdP, SSO, SCIM, and device posture integration

### IdP / Conditional Access

An IdP can check device posture at **authentication or token issuance** when integrated with MDM/EDR or trusted evidence. Verify actual product capabilities for **refresh, continuous re-evaluation, and session revocation**.

### SSO

A user may hold:

- IdP SSO session.
- Finance Portal local session.
- CRM local session.
- OAuth access/refresh tokens.
- PAM privileged session.

If MDM flips to **NON_COMPLIANT**, blocking only new IdP logins **does not terminate living sessions/credentials** across all RPs/SPs.

### SCIM

SCIM typically syncs **Users/Groups**. It is not a posture-collection or TPM-attestation protocol and **does not automatically revoke sessions across every SaaS**. Custom integrations may pass compliance data, but distinguish those from standard SCIM semantics.

### API enforcement

Sensitive apps may require **resource-side authorization** checking current device context, rather than relying on an old `deviceTrusted=true` claim minted long ago in a token.

## 33. Attacks, spoofing, and device signal bypasses

| Risk | How it manifests | Control |
|---|---|---|
| **Self-reported spoofing** | Browser sends `managed=true` | Trusted producer/authentication |
| **Header injection** | Client sends `X-Device-ID` | Gateway strips/overwrites; backend trust boundary |
| **Device ID cloning** | Identifier copied to another machine | Hardware keys/attestation/binding where feasible |
| **Stolen device certificate** | Private key extracted | Key protection, revoke/rotate |
| **Stale compliance** | Cache keeps compliant post-incident | TTL/invalidations/event re-evaluation |
| **EDR bypass/tamper** | Agent disabled or faking healthy | Tamper-protection, health freshness, separate telemetry |
| **Compromised managed device** | MDM-compliant machine running malware | EDR, runtime monitoring, least privilege |
| **Session hijacking** | Stolen cookie/token used from another machine | Session binding/revocation/step-up per capability |
| **Token replay** | Bearer token reused | Audience, TTL, sender constraints where supported |
| **Cross-tenant device binding** | Device A mapped to wrong tenant B | Immutable IDs, tenant-scoped binding |
| **JML stale event** | Old Mover event recreates access post-Leaver | SourceVersion/fencing |
| **Policy downgrade** | Attacker changes high-risk rule to low-risk | SoD, change approval, audit |
| **MDM outage fail-open** | Admin Permitted without posture | Risk-tier fallback policy |
| **Shared kiosk session leakage** | Next person uses prior session | Per-user auth/session termination |
| **Privacy abuse** | Device tracking outside purpose | Minimization, transparency, retention |
| **Attestation replay** | Old evidence re-presented | Nonce/challenge, expiry, key binding |
| **False compliant mapping** | Data belongs to different device | Producer deviceId correlation and verification |
| **Tampered connector** | Integration returns forged results | Connector IAM, independent audit, trust controls |

### There is no "perfect device signal"

Policies must assume **producers can fail, telemetry can lag, and endpoints can be compromised**. Defense-in-depth limits blast radius: **least privilege, resource authz, MFA, token/session controls, EDR, network egress, auditing, and response**.

## 34. Conflict resolution: when sources disagree

Example:

- MDM reports **COMPLIANT at 09:00**.
- EDR reports **ACTIVE_CRITICAL_THREAT at 09:05**.
- IdP cache holds `deviceTrusted` from 08:55.
- Device registry reports **LOST at 09:06**.

A sound engine must not take the most recent **COMPLIANT** value from one source and ignore high-risk events from another.

### Interpretation rules

1. **Lifecycle hard denies** (lost/retired/quarantined) can take precedence per policy.
2. Active critical threats require risk-appropriate response.
3. Compare **scope and observedAt** across sources.
4. **Never turn FAIL into PASS** just because another producer says healthy.
5. Distinguish **one signal recovered** from **overall device cleared**.
6. If two device IDs may point to the same machine, resolve identity mapping.
7. Provide review/exception workflows for conflicting evidence.
8. Record full **decision reasoning and referenced signals**.

### Conceptual rule example

~~~text
if device.lifecycle in {LOST, RETIRED, QUARANTINED}:
    return DENY
if edr.activeCriticalThreat == true and edr.provenanceValid:
    return DENY_SENSITIVE_ACTIONS
if requiredEvidence.isMissingOrStale:
    return RESTRICT_OR_DENY_BY_RESOURCE_RISK
if device.management == ENROLLED
   and compliance == COMPLIANT
   and edr == HEALTHY
   and bindingVerified:
    return ELIGIBLE_FOR_FURTHER_AUTHORIZATION
return EVALUATE_EXPLICIT_POLICY
~~~

This is pseudocode; **ELIGIBLE** still proceeds through **user/permission/SoD**. Missing EDR need not block every app, but sensitive actions must not default to Permit without mandatory evidence.

## 35. Outages, fallbacks, and exception workflows

When MDM/EDR/IdP or the risk engine is unavailable, plans must align with **sensitivity**.

| Incident | Do not | Appropriate direction |
|---|---|---|
| MDM API timeout | Assume all devices compliant | Use unexpired valid signals or Unknown policy |
| EDR producer outage | Drop all endpoint health requirements | Restrict/deny high-risk, alert |
| IdP Conditional Access failure | Use shared admin accounts | Approved recovery path |
| Device temporarily offline | Lock all apps permanently without remediation | Grace/limited access by risk if policy allows |
| Posture remediation needed | Grant full prod access to update EDR | Quarantine network/portal |
| Break-glass required | Allow unaudited/uncontrolled MFA bypass | JIT, dual control, owner, expiry, post-review |

### Required exception elements

- Specific identity/user and device scope.
- Business need and risk rationale.
- Resource/action/time window.
- Risk owner and independent approver when required by policy.
- Compensating controls: managed browser, read-only, session recording, strong MFA.
- Automatic expiration and revocation mechanism.
- Audit reason, policyVersion, and negative tests post-expiry.

**An unapproved or expired exception must never flip to Permit just because a producer is down**.

## 36. Auditing device signals and risk decisions

An audit event should reveal **which decision was made with which evidence**, without logging raw secrets or excessive device data.

### Illustrative schema

~~~json
{
  "eventId": "risk-access-20261123-0142",
  "eventType": "RiskBasedAccessEvaluated",
  "occurredAt": "2026-11-23T09:15:00+07:00",
  "subjectId": "person-2046",
  "relationshipId": "employment-2046-v2",
  "deviceId": "device-laptop-718",
  "deviceBindingVersion": 5,
  "resourceId": "finance-report-01",
  "action": "report.export",
  "deviceAssessment": {
    "management": "ENROLLED",
    "compliance": "COMPLIANT",
    "edrStatus": "HEALTHY",
    "producerRefs": ["uem-event-899", "edr-event-201"],
    "lastObservedAt": "2026-11-23T09:10:00+07:00",
    "assessmentVersion": "device-risk-v9"
  },
  "authAssurance": "MFA_PHISHING_RESISTANT",
  "policyVersion": "finance-export-conditional-v4",
  "decision": "STEP_UP_REQUIRED",
  "reasonCodes": ["SENSITIVE_ACTION"],
  "correlationId": "corr-risk-7c62"
}
~~~

This is an **illustrative schema**. Fields like **authAssurance** or **compliance** are meaningful only when mapped from verifiable producer data; they are not self-authenticating evidence.

### What audits should record

- **Subject, device, target, action, tenant, and session audit references**.
- Sources, signature/provenance references, observedAt/receivedAt, and statuses.
- Policy version, rules, risk tier, decision, and reason codes.
- Step-up challenge/outcome separate from authorization.
- Device lifecycle events and JML source version.
- Target action **Permit/Deny after decision**, when observable.
- Exceptions, remediation owners, and validity windows.

**Auditing signals differs from auditing enforcement**: a PDP returning DENY while the API ignores it remains a bug. Audit both **decisions and resource server outcomes** on sensitive paths.

## 37. Privacy and fairness in collecting device signals

Device telemetry can expose **approximate location, work habits, installed apps, health/security events, and personal device details**. Apply appropriate purpose limits and controls.

### Principles

1. Collect only **data genuinely necessary** for risk decisions.
2. Prefer **posture assessments** over transmitting full lists of personal apps when unnecessary.
3. Inform users of device management requirements and policy consequences.
4. Maintain distinct boundaries for **corporate devices, BYOD, contractors, and shared kiosks**.
5. Restrict read access to device metadata and logs.
6. Define retention, deletion, and legal holds per applicable obligations.
7. Limit using fingerprints for out-of-purpose tracking.
8. Check **false positives** blocking legitimate users, including users with hardware constraints or unsupported platforms.
9. Provide practical remediation/appeal paths and support.
10. Do not infer unrelated personal behavior from device risk data.

### Do not equate privacy with abandoning security

A solution may transmit only **"meets baseline security policy" with provenance and expiry** rather than exporting all endpoint telemetry, provided the risk engine retains enough evidence to decide.

## 38. Operational metrics and dashboards

| Metric | Meaning | Notes |
|---|---|---|
| **Managed device coverage** | Share of population devices managed | Does not measure security posture |
| **Fresh compliant posture rate** | Share with valid assessment per policy | Needs quality/observedAt |
| **Signal ingestion lag** | Latency from producer → IAM | High lag extends risk windows |
| **Stale/unknown signal share** | Rate of missing or expired data | Do not equate with compromised |
| **Active critical-threat devices** | Devices with unresolved incidents | Filter severity and dedup |
| **Policy deny/step-up rate** | Impact of conditional access | Contains false positives |
| **Remediation completion time** | Time from blocked to posture compliant | Depends on support and platforms |
| **Leaver bound-device backlog** | Unreturned/unreassigned devices post-Leaver | Does not mean sessions remain Permitted |
| **Lost-but-session-active** | LOST devices with usable sessions/tokens | High-risk investigation |
| **Mover stale device binding** | Unupdated device→person/team mapping | Requires asset readback |
| **Risk exception inventory** | Active/expired exceptions | Needs risk owner/expiry |
| **Target authorization bypass** | API Permits despite device Deny decision | Priority security response |
| **Device evidence source coverage** | Which producers support which apps | Legacy apps often missing |
| **Token/session revoke latency** | High-risk posture to actual Deny | Differs from MDM dashboard latency |
| **Reconciliation findings age** | Unresolved discrepancies | Do not close on ticket Done alone |
| **Privacy data minimization checks** | Do telemetry/logs hold only needed fields? | Prevents out-of-purpose collection |

### Avoid vanity metrics

**"100% of devices managed"** proves neither that they are patched, malware-free, nor that IAM blocked a Leaver's access. Prioritize **freshness, effective deny, ownership, incident response, and end-to-end coverage**.

## 39. Testing device signals and policies

| Test case | Condition | Expected outcome |
|---|---|---|
| **Trusted fresh managed device** | MDM compliant, EDR healthy | Passes device guard; permissions checked separately |
| **Self-reported managed header** | Browser self-asserts compliant | Not used as trusted evidence |
| **Unknown device** | No device identity binding | Restrict/step-up/deny per risk |
| **Stale signal** | observedAt exceeds max age | Not treated as COMPLIANT |
| **Producer error** | MDM timeout | Apply fallback per risk-tier policy |
| **High-severity EDR threat** | Trusted EDR reports active incident | Block sensitive actions per policy |
| **Conflicting signals** | MDM compliant, active EDR threat | Evaluate precedence; never drop threat |
| **OS unsupported** | OS fails baseline | Deny/restrict per policy |
| **Disk encryption missing** | Device fails data protection | Corresponding policy enforced |
| **Hardware attestation replay** | Old assertion/wrong challenge | Reject |
| **Device cert wrong issuer** | Wrong trust domain | Reject |
| **Device cert expired/revoked** | No longer valid | Reject per validation strategy |
| **Device ID copied** | Same ID on another machine | Binding/attestation detects where feasible |
| **Valid device, wrong user** | User lacks entitlement | Deny |
| **Valid device, Leaver user** | Relationship ENDED | Deny all disallowed actions |
| **Valid device, wrong tenant** | Tenant A user reads resource B | Deny |
| **MFA passed, device LOST** | Device lifecycle hard deny | Deny |
| **Compliant but insufficient role** | User lacks `payment.approve` | Deny |
| **Mover** | New sensitive role, old posture | Re-evaluate new policy |
| **Rejoiner** | Old relationship/device binding | Do not resurrect sessions/permissions |
| **Shared kiosk** | User A logs out, User B enters | Session A unusable |
| **BYOD limited path** | Unmanaged device reads low risk | Only policy-allowed scope |
| **CI runner trust** | Untrusted fork requests prod secrets | Deny |
| **Preexisting session** | High EDR risk post-login | Revoke/re-evaluate per capability |
| **JWT stale claims** | Token issued before posture change | Resource action Denied per target policy |
| **WebSocket open** | Device marked LOST mid-connection | Close/revalidate as required |
| **Event reordering** | Old compliant event after LOST | Version/fencing prevents resurrection |
| **Policy exception expired** | Temporary bypass expires | Deny/re-evaluate |
| **Audit** | Device decision Deny | Evidence present, no raw tokens logged |
| **Target bypass** | IdP Denies, API permits via alternate path | Detected; do not mark PASS |

### Testing layers

1. **Producer verification:** signatures, trust chains, API auth, and issuer mappings.
2. **Data quality:** schemas, missing/null, out-of-order, conflicts, freshness.
3. **Policy unit tests:** hard denies, risk thresholds, and step-up rules.
4. **Browser/mobile tests:** cookies/sessions/tokens and device bindings.
5. **End-to-end authorization tests:** roles, tenants, resources, target PEPs.
6. **JML tests:** Joiner, Mover, Leaver, Rejoiner.
7. **Non-human tests:** workloads/runners/device posture and permissions.
8. **Failure injection:** MDM/EDR outages, PDP unavailable, stale caches.
9. **Adversarial tests:** forged headers, attestation replay, stolen cookies/certificates.
10. **Audit/privacy tests:** correlation, retention, and secret redaction.

## 40. Runbook when device signals cause false blocks or leave bypass paths

### A. User has corporate device yet reported non-compliant

1. Identify deviceId/owner, target resource, and policy decision.
2. Check signals from **MDM/UEM and EDR**; do not rely solely on a "compliant" screenshot.
3. Check enrollment, last check-in, observedAt/validUntil, and policy version.
4. Check OS patches/encryption/agent health or required attestation.
5. Verify device binding matches the right user/tenant.
6. Guide remediation via organization-approved channels.
7. Once the producer updates, re-evaluate and verify actual action behavior.
8. Never resolve by granting a wildcard bypass for all users/devices.

### B. Device lost or suspected compromised

1. Obtain asset LOST evidence, EDR incident, or authoritative Security signal.
2. Prioritize blocking sensitive access at IdP/gateway/PEP.
3. Revoke device-bound credentials/certificates as supported.
4. Handle IdP/RP sessions, OAuth refresh/access tokens, and PAM/SSH connections.
5. Execute MDM lock/wipe per policy, admin authority, and technical readiness.
6. Check for tokens/credentials that may have been copied off-device.
7. Document incident scope, audit trail, and remediation.
8. Negative-test authenticated-scope actions before closing.

### C. MDM/EDR outage locks out many users

1. Identify unavailable sources, error rates, and freshness of last-known-good.
2. Classify applications by **risk tier**; keep hard denies active.
3. Apply only pre-approved exceptions/bounded caching.
4. Assign owner, expiry, scope, and enhanced auditing to exceptions.
5. Do not open all production admin access merely to reduce tickets.
6. When sources recover, revalidate devices and revoke exceptions.
7. Audit all actions/decisions during the outage window.

### D. Leaver still accesses systems from unreturned machine

1. Retrieve HRIS Leaver effectiveAt, relationshipId, and sourceVersion.
2. Check IdP disable/account state, local SaaS sessions, and token issuers.
3. Check whether the device remains MDM enrolled/compliant—**this does not decide the former employee's rights**.
4. Revoke refresh/PAT/API keys, PAM/JIT, VPN/SSH, and relevant sessions.
5. Verify backend policy blocks the old account/relationship.
6. Negative-test actions at critical APIs and resources.
7. Log owned findings if targets lack readback/logout APIs.
8. Conclude **Deny** only within verified coverage.

### E. Spoofed device signals or erroneous binding

1. Preserve event IDs, provenance, and timestamps.
2. Inspect issuer, signature/API authentication, deviceId mapping, and trust boundaries.
3. Stop clients from injecting/overwriting backend-trusted metadata.
4. Block compromised assertions/tokens; rotate keys if necessary.
5. Cross-check MDM/EDR/asset records against independent sources where feasible.
6. Fix mapping bugs and check cross-tenant isolation.
7. Run replay/forged-header negative tests.
8. Audit actions Permitted during the risk window.

## 41. End-to-end scenario: Risk-based Access at Finance Portal

Suppose an enterprise uses **HRIS, IdP with SSO/MFA, MDM, EDR, Finance Portal, CRM, SCIM, and PAM**.

### Phase 1 — Joiner and device assignment

Lan starts in Sales. HRIS emits Joiner; IAM creates personId/relationshipId and baseline roles. IT assigns laptop **device-laptop-718**, enrolls it in MDM, and enables EDR. On `effectiveAt`, Lan signs in with MFA; the IdP receives fresh MDM/EDR posture, and apps Permit only entitled actions.

### Phase 2 — Access from a personal device

Lan opens Finance Portal from an unmanaged personal tablet. No trusted management signal exists. For low-risk resources, policy may allow read-only inside a managed browser if supported; for **customer.export**, policy mandates a managed device with fresh compliance and thus Denies. MFA does not substitute for device requirements.

### Phase 3 — EDR incident detected

While the corporate laptop is compliant, EDR reports an active high-severity detection. The event reaches the risk engine; policy blocks sensitive Finance actions and demands remediation. A previously issued JWT may still be alive, so Finance APIs or gateways must enforce **resource-side deny/re-evaluation** per capability, not just block new logins.

### Phase 4 — Remediation

Security resolves the incident, verifies EDR health, and the producer emits a fresh assessment. IAM must not accept user-asserted "EDR healthy" as clearance. Following re-evaluation and valid current permissions, Finance Portal can restore scoped access.

### Phase 5 — Mover to Finance

Lan moves from Sales → Finance. Sales Export is removed; Finance Reader is computed per new policy. Finance Payment Approval requires approval and stricter device posture. A laptop compliant under **Sales policy** is not automatically sufficient for Finance. Audits record sourceVersion, assessmentVersion, and target action outcomes.

### Phase 6 — Leaver with unreturned device

HRIS marks Lan as an immediate Leaver, yet the laptop stays at Lan's home and continues reporting **COMPLIANT**. IdP blocks logins and revokes sessions; IAM revokes Finance rights via SCIM/APIs and handles tokens, vaults, and PAM. APIs must not Permit just because the device stays compliant. IT tracks asset return and device/key lifecycles separately.

### Phase 7 — Reassigning the laptop

After retrieving the device, IT resets/reprovisions it per policy, clears Lan's credentials, and updates device→person binding. The new employee needs their own identity/relationship, device enrollment, and authorization. Historical audit events remain attributed to Lan at their timestamps rather than rewritten to the new owner.

### Lesson

**Device signals have value when coming from trusted sources, bound to the right device, fresh, and combined with identity, entitlements, resources, and sessions.** A compliant device lowers part of the risk, yet neither prevents malware on its own, grants permissions, nor replaces access revocation across **Joiner–Mover–Leaver**.

## 42. Device signal design checklist for Risk-based Access

1. **Definitions:** distinguished device signal, identity, posture, compliance, and attestation?
2. **Data sources:** do MDM, EDR, hardware/OS, and asset registries have owners?
3. **Trust:** are producers authenticated, never trusting browser self-reports?
4. **Binding:** does `deviceId` map accurately to machine, user, tenant, and time range?
5. **Asset lifecycle:** are ACTIVE/LOST/RETIRED/REASSIGNED authoritative?
6. **Enrollment:** separated managed state from compliance state?
7. **EDR:** separated agent present from healthy/no active critical threat?
8. **OS/patch:** do policies rely on trusted versioned assessments?
9. **Encryption:** does disk encryption posture have evidence and freshness?
10. **Attestation:** are nonce/challenge, trust chain, and binding checked when used?
11. **Device certificate:** are SAN, issuer, EKU, and expiry/revocation appropriate?
12. **Browser fingerprint:** avoided treating as strong device attestation?
13. **BYOD:** are data-protection and privacy-preserving options available?
14. **Shared kiosk:** are user sessions prevented from carrying over across shifts?
15. **Signal schema:** includes source, observedAt, receivedAt, validUntil, and policy version?
16. **Unknown:** avoided auto-mapping UNKNOWN/STALE to PASS?
17. **Conflict:** prevents MDM compliant from overriding fresh EDR threats?
18. **Risk score:** calibrated, explainable, never overriding hard denies?
19. **Action/resource:** policy driven by sensitivity, not login alone?
20. **MFA:** does step-up raise assurance without granting entitlements?
21. **RBAC/ABAC/PBAC:** are resource/object/tenant checks still enforced?
22. **IdP/SSO:** are local sessions and OAuth tokens managed after posture shifts?
23. **Continuous evaluation:** clear on which products actually re-evaluate at runtime?
24. **Tokens/sessions:** plans for TTLs, revocation, and long-lived connections?
25. **Joiner:** device bound to right user post-proofing and effectiveAt?
26. **Mover:** roles, device policies, teams, and sessions reviewed?
27. **Leaver:** accounts/tokens/PAM blocked even while device stays compliant?
28. **Rejoiner:** old relationships prevented from resurrecting permissions?
29. **Owner transfer:** credentials/bindings reset per policy on user change?
30. **Contractor:** unmanaged devices governed by clear restricted policies?
31. **Workload:** machine posture not confused with human MFA?
32. **Adversarial:** tested spoofed headers, attestation replay, and ID cloning?
33. **Outage:** approved risk-tier fallbacks for MDM/EDR failures?
34. **Exceptions:** each bypass has scope, owner, expiry, and audit?
35. **Privacy:** only necessary device data collected, with clear retention and access control?
36. **Audit:** stores signal provenance, freshness, decision, and target effect?
37. **Monitoring:** metrics for stale signals, Leaver residuals, and revocation latency?
38. **Testing:** valid role with LOST device must Deny under hard policy?
39. **Reconciliation:** actual API behavior matches risk policy and JML?
40. **Closure:** conclusions never exceed verified coverage and evidence?

### Key takeaway

**A device signal is evidence or an observation of device state used to evaluate access risk**, typically coming from **MDM/UEM, EDR, operating systems, certificates, TPM/attestation, and device lifecycle registries**. Its value depends on **trusted producers, device binding, freshness, scope, UNKNOWN/CONFLICT handling, and decision enforcement**. **Managed does not mean compliant; compliant does not mean absolutely safe; device trust never replaces user authentication, MFA, or RBAC/ABAC authorization.** Within **IAM Identity Lifecycle**, risk-based access must integrate **Joiner–Mover–Leaver, IdP/SSO, SCIM, sessions/tokens, service/workload identities, auditing, and reconciliation**, specifically ensuring that **a still-compliant device cannot sustain residual access for a Leaver or revoked permissions**.
